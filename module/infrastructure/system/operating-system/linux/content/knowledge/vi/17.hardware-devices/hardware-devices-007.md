# Kiểm tra sức khỏe ổ đĩa bằng SMART và đọc dấu hiệu lỗi

Một ổ đĩa vẫn nhận trong Ubuntu và mở được nhiều tệp chưa chắc hoàn toàn khỏe. Ngược lại, một bộ đếm lỗi khác 0 chưa tự chứng minh ổ phải được thay ngay. Để đánh giá có căn cứ, cần nhận diện đúng thiết bị, đọc báo cáo theo giao thức của nó và đối chiếu lịch sử, xu hướng cùng triệu chứng hệ thống.

SMART là Self-Monitoring, Analysis and Reporting Technology. Công cụ smartctl trong bộ smartmontools đọc dữ liệu theo dõi và các log mà thiết bị cung cấp. HDD SATA, SSD SATA, SAS/SCSI và NVMe có cách trình bày khác nhau; không áp một bảng thuộc tính SATA cho mọi SSD.

Bài học dùng Ubuntu 24.04 LTS làm môi trường thực hành. Các model, serial và số liệu dưới đây là ví dụ giả định. Bạn không cần tạo lỗi thật hoặc chạy mọi kiểu kiểm tra để hoàn thành bài.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Xác định node và danh tính của ổ cần khảo sát.
- Phân biệt ổ vật lý, partition, volume logic và namespace NVMe.
- Đọc báo cáo SMART, nhận biết các nhóm dấu hiệu cần điều tra.
- Phân biệt trạng thái tổng quát, thuộc tính, log lỗi và log self-test.
- Đối chiếu SMART với lỗi I/O, reset hoặc sự kiện từ kernel.
- Ghi kết luận theo mức bằng chứng và chọn bước xử lý phù hợp.

Phần thực hành chính chỉ đọc thông tin. Các truy vấn vẫn có thể tạo I/O hoặc đánh thức ổ đang nghỉ; “đọc” không đồng nghĩa không có tác động vận hành. Phần self-test là một nhánh tùy chọn riêng, chỉ dành cho ổ thử nghiệm phù hợp đã bảo vệ dữ liệu.

Nếu ổ có dữ liệu quan trọng chưa được bảo vệ, đồng thời đang phát tiếng bất thường, biến mất, đọc lỗi lặp lại hoặc không đáp ứng, ưu tiên kế hoạch bảo toàn dữ liệu theo mức quan trọng. Chưa chạy quét dài để “chứng minh hỏng” trước. Một ổ đang suy giảm không phải đối tượng thích hợp để thử mọi công cụ chẩn đoán.

Bài không sửa filesystem, ghi lại sector lỗi, format, xóa an toàn, cập nhật firmware hoặc thực hiện phục hồi dữ liệu. SMART không thay bản sao lưu và không sửa nội dung tệp.

## 2. Ba lớp câu hỏi cần tách biệt

| Câu hỏi | Nguồn phù hợp | Giới hạn |
|---|---|---|
| Ổ tự báo trạng thái và lịch sử gì? | SMART/health, error log, self-test log. | Thiết bị chỉ báo những gì nó hỗ trợ và ghi nhận. |
| Hệ điều hành có gặp lỗi khi dùng ổ không? | Log kernel, controller và hệ thống lưu trữ. | Lỗi có thể đến từ ổ, đường truyền, nguồn hoặc lớp khác. |
| Dữ liệu/filesystem có đúng và đọc được không? | Kiểm tra dữ liệu, ứng dụng, bản sao và quy trình filesystem. | SMART không kiểm chứng nội dung từng tệp. |

Một kết luận “chưa thấy cảnh báo SMART ở lần đọc này” khác với “không có nguy cơ mất dữ liệu”. Ổ có thể hỏng đột ngột; đường kết nối hoặc controller cũng có thể gây lỗi khi thuộc tính nội bộ ổ chưa bất thường.

Một SMART alert đáng chú ý cần được xử lý dù ổ vẫn phục vụ được. Nhà sản xuất cũng đặt việc bảo vệ dữ liệu ở bước đầu khi ổ báo SMART error; xem [hướng dẫn xử lý SMART error của Seagate](https://www.seagate.com/support/kb/my-system-reported-a-smart-error-on-the-drive-184619en/).

## 3. Xác định đúng ổ trước khi đọc SMART

### 3.1. Ghi bối cảnh và danh sách thiết bị

```bash
date -Is
uname -r
lsblk -o NAME,PATH,TYPE,SIZE,MODEL,SERIAL,TRAN,MOUNTPOINTS
```

Đọc đồng thời tên, kiểu, dung lượng, model, serial, giao tiếp và quan hệ trong cây. Một tên như sda là tên hiện tại, không phải danh tính bất biến qua mọi lần boot. Serial giúp đối chiếu nội bộ; hạn chế đưa serial đầy đủ vào báo cáo công khai khi không cần.

lsblk tổng hợp từ sysfs và cơ sở dữ liệu udev; quan hệ block device có thể nhiều lớp. Xem [tài liệu lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Ví dụ cấu trúc:

```text
sda             /dev/sda              disk   931.5G
├─sda1          /dev/sda1             part     512M
└─sda2          /dev/sda2             part     931G
  └─vg-data     /dev/mapper/vg-data   lvm      900G
```

Với ổ SATA trực tiếp trong ví dụ, đối tượng SMART là ổ `/dev/sda`, không phải partition sda1 hoặc logical volume vg-data. Nếu volume dùng nhiều ổ, phải lập ánh xạ tới từng ổ; báo cáo một ổ không đại diện mọi thành viên.

### 3.2. NVMe có controller và namespace

Tên thường gặp:

| Đường dẫn | Vai trò thường gặp |
|---|---|
| `/dev/nvme0` | Node controller NVMe. |
| `/dev/nvme0n1` | Block device của namespace 1 trên controller tương ứng. |
| `/dev/nvme0n1p1` | Partition trong namespace đó. |

Không mặc định mỗi namespace là một SSD vật lý riêng hoặc mọi chỉ số sức khỏe đều riêng cho namespace. Nguồn SMART NVMe có thể là thông tin toàn controller; thông tin từng namespace phụ thuộc khả năng thiết bị và truy vấn. Tài liệu [nvme smart-log](https://manpages.debian.org/bookworm/nvme-cli/nvme-smart-log.1.en.html) mô tả phạm vi này.

### 3.3. VM, RAID, USB và SAN cần cách diễn giải riêng

| Môi trường | Điều cần xác nhận |
|---|---|
| Máy ảo | Virtual disk có thể không chuyển SMART của ổ host vào khách. |
| RAID phần cứng | Node hệ điều hành có thể là logical drive; ổ thành viên cần giao diện controller đúng. |
| RAID phần mềm/LVM/device mapper | Truy lại ổ vật lý liên quan, không xem một volume là một ổ có SMART độc lập. |
| USB enclosure | Bridge có thể hỗ trợ, hạn chế hoặc chặn lệnh health tới ổ bên trong. |
| SAN hoặc lưu trữ mạng | Tình trạng vật lý thường cần nguồn quản trị của hệ thống lưu trữ. |

“Không đọc được SMART” và “ổ khỏe” là hai kết quả khác nhau. Cũng không suy ra ổ hỏng chỉ vì một bridge không cho truy vấn.

Không thử ngẫu nhiên hàng loạt tùy chọn device type hoặc slot controller. Tham số phải theo đúng controller, bridge và ổ đã xác định. Đặc biệt, một số giao diện đặc thù có cách gửi lệnh riêng; chỉ dùng khi có tài liệu phù hợp.

## 4. Thu thập báo cáo bằng smartctl

### 4.1. Kiểm tra công cụ và quyền

```bash
command -v smartctl
smartctl --version
```

Nếu chưa có công cụ, ghi phần chưa thu thập được. Trên máy thực hành cần cài mới và được phép thay gói, gói Ubuntu tương ứng là smartmontools; việc cài gói thuộc bước chuẩn bị riêng. Không cài thêm vào máy đang có sự cố lưu trữ chỉ để tái hiện bài.

Các truy vấn tới thiết bị thường cần quyền quản trị. Dùng sudo cho thiết bị đã xác định, không thay quyền rộng cho node dưới /dev.

### 4.2. Xác nhận nhận diện trước báo cáo sức khỏe

Ví dụ chỉ áp dụng khi node thật đã được xác nhận:

```bash
disk='/dev/sda'
sudo smartctl -i "$disk"
```

Đối chiếu model, serial, dung lượng và giao thức với danh sách thiết bị. Nếu không đúng, dừng và sửa ánh xạ trước. Với NVMe, thay disk bằng node controller hoặc namespace phù hợp đã xác định, không dùng partition.

Có thể dùng `smartctl --scan` để xem ứng viên và loại thiết bị do công cụ phát hiện; nó không thay bước đối chiếu danh tính. `--scan-open` còn mở các thiết bị, nên không phải lựa chọn mặc định để chỉ khảo sát một ổ.

### 4.3. Lấy bản đọc đầy đủ trước khi lọc

```bash
sudo smartctl -x "$disk"
smart_rc=$?
printf 'smartctl exit status: %s\n' "$smart_rc"
```

Ghi mã thoát ngay sau lệnh, trước khi chạy lệnh khác. Trên Bash, $? luôn là trạng thái của lệnh vừa xong; nếu dùng pipeline qua grep/tee, không mặc định nó vẫn là mã của smartctl.

Các lựa chọn truy vấn chính:

| Tùy chọn | Mục đích |
|---|---|
| -i | Nhận diện và khả năng được thiết bị báo. |
| -H | Trạng thái sức khỏe tổng quát theo giao thức. |
| -A | Thuộc tính hoặc số liệu health được hỗ trợ. |
| -l error | Đọc log lỗi tương ứng. |
| -l selftest | Đọc lịch sử self-test khi hỗ trợ. |
| -x | Báo cáo mở rộng, giữ nhiều ngữ cảnh hơn một dòng trạng thái. |

Một tùy chọn có thể không được thiết bị hỗ trợ. Giữ thông báo đó trong bản đọc; không diễn giải phần bị thiếu là giá trị bằng 0. Cú pháp và trạng thái thực thi cần đối chiếu [tài liệu smartctl](https://manpages.debian.org/bookworm/smartmontools/smartctl.8.en.html).

### 4.4. Khi có USB bridge hoặc controller

Nếu công cụ đã xác định đúng SATA qua lớp SAT và tài liệu bridge cho phép, truy vấn có thể cần dạng:

```bash
sudo smartctl -i -d sat /dev/sdX
```

sdX là chỗ cần thay, không phải tên để chạy nguyên văn. Không coi sat là tùy chọn đúng cho mọi enclosure, nhất là USB–NVMe. Nếu cần tham số RAID, phải ánh xạ đúng controller/slot tới serial trước khi lấy mẫu hoặc đề xuất xử lý.

Nếu lệnh báo SMART disabled, unsupported hoặc không đọc được một log, báo nguyên trạng thái. Bài chính không yêu cầu bật tính năng, đổi power management, tăng mức tolerance hay bỏ kiểm tra để làm mất thông báo lỗi.

Muốn tránh đánh thức ổ cần chính sách và tham số phù hợp từng giao thức; việc autodetect tự nó cũng có thể đánh thức thiết bị. Với ổ đang nghỉ trong hệ thống vận hành, thống nhất thời điểm kiểm tra thay vì mặc định truy vấn không tạo ảnh hưởng.

## 5. Đọc trạng thái tổng quát mà không kết luận quá mức

Các báo cáo có thể hiển thị dạng:

```text
SMART overall-health self-assessment test result: PASSED
```

Hoặc một thông điệp tương đương của SCSI/NVMe. Ý nghĩa là thiết bị chưa đưa ra trạng thái thất bại tổng quát theo cơ chế đang được hỏi ở lần đọc đó. Nó không phải phép kiểm tra toàn bộ đường dữ liệu và không dự báo chắc ổ còn hoạt động bao lâu.

Đọc theo thứ tự:

1. Truy vấn có thành công và đúng ổ không?
2. Có cảnh báo tổng quát hoặc trạng thái nghiêm trọng không?
3. Thuộc tính và bộ đếm đáng chú ý là gì?
4. Log lỗi và self-test nói gì, ở thời điểm nào?
5. Kernel và ứng dụng có triệu chứng phù hợp không?
6. So với mẫu trước trên cùng ổ, có gì thay đổi?

Một công cụ in PASSED vẫn có thể kèm bản ghi lỗi cũ, sector cần theo dõi hoặc self-test lỗi. Ngược lại, lỗi truy vấn không phải kết quả thiết bị tự báo sức khỏe kém. Báo cáo cần phân biệt hai lớp này.

## 6. Đọc bảng thuộc tính ATA/SATA

### 6.1. Phân biệt giá trị chuẩn hóa với dữ liệu thô

Ví dụ rút gọn, chỉ để luyện đọc:

```text
ID# ATTRIBUTE_NAME          VALUE WORST THRESH TYPE      WHEN_FAILED RAW_VALUE
  5 Reallocated_Sector_Ct    100   100    010   Pre-fail  -           8
197 Current_Pending_Sector  100   100    000   Old_age   -           2
198 Offline_Uncorrectable   100   100    000   Old_age   -           2
199 UDMA_CRC_Error_Count    200   200    000   Old_age   -           17
```

| Cột | Cách đọc |
|---|---|
| ID/ATTRIBUTE_NAME | Mã và tên thuộc tính được công cụ giải nghĩa theo thiết bị/cơ sở dữ liệu. |
| VALUE | Giá trị chuẩn hóa hiện tại theo cách nhà sản xuất định nghĩa. |
| WORST | Giá trị chuẩn hóa xấu nhất được báo theo cơ chế thuộc tính. |
| THRESH | Ngưỡng của giá trị chuẩn hóa, không phải ngưỡng trực tiếp cho RAW_VALUE. |
| TYPE | Nhóm thuộc tính như Pre-fail hoặc Old_age. |
| WHEN_FAILED | Dấu hiệu vượt ngưỡng hiện tại hoặc trong quá khứ, khi được hỗ trợ. |
| RAW_VALUE | Dữ liệu thô có cách mã hóa và đơn vị phụ thuộc thuộc tính/model. |

Không so RAW_VALUE=8 với THRESH=10 rồi gọi thuộc tính “chưa chạm ngưỡng”: đó là hai thang đo khác nhau. Tương tự, VALUE=100 không có nghĩa còn đúng 100% tuổi thọ cho mọi thuộc tính.

Nhãn Pre-fail là phân loại thuộc tính, không phải thông báo rằng ổ chắc chắn sắp hỏng trong vài giờ. THRESH=0 hoặc dấu “-” ở WHEN_FAILED cũng không tự phủ nhận sự tồn tại của vấn đề cần xử lý.

Tên, cách mã hóa và raw value có thể phụ thuộc nhà sản xuất, dòng ổ và firmware. Đặc biệt không đọc một số Raw_Read_Error_Rate hoặc Seek_Error_Rate rất lớn như tổng số sector hỏng khi chưa có định nghĩa model. Seagate nêu rõ giới hạn khi diễn giải dữ liệu thuộc tính bằng công cụ bên thứ ba trong [hướng dẫn đọc kết quả SMART](https://www.seagate.com/ca/en/support/kb/how-do-i-interpret-smart-diagnostic-utilities-results-203971en/).

### 6.2. Nhóm dấu hiệu trên nhiều HDD SATA

Các tên sau thường gặp, nhưng cần xác nhận cách thiết bị cụ thể định nghĩa:

| Thuộc tính | Dấu hiệu thường cần xem |
|---|---|
| Reallocated_Sector_Ct | Firmware đã thay thế vùng lỗi bằng vùng dự phòng theo cách ổ báo. |
| Current_Pending_Sector | Có vùng đang chờ được đánh giá/xử lý lại sau vấn đề đọc. |
| Offline_Uncorrectable | Có lỗi không sửa được phát hiện qua cơ chế kiểm tra tương ứng. |
| Reported_Uncorrect | Lỗi không sửa được được báo về phía host theo bộ đếm của ổ. |
| UDMA_CRC_Error_Count | Lỗi kiểm tra truyền dữ liệu ở giao diện ATA; cần phân biệt với lỗi bề mặt. |
| Temperature | Trạng thái nhiệt theo cảm biến và cách giải nghĩa của model. |
| Power_On_Hours/Power_Cycle_Count | Bối cảnh thời gian sử dụng và chu kỳ nguồn, không phải hạn bảo đảm còn lại. |

Pending có thể thay đổi sau những thao tác nội bộ hoặc khi vùng đó được xử lý. Việc nó về 0 không chứng minh nội dung đã được khôi phục từ lỗi trước đó. Không ghi dữ liệu lên vùng đang lỗi để ép bộ đếm giảm.

Một số reallocated ổn định trong lịch sử và một số tăng nhanh gần đây không có cùng bối cảnh. Tuy vậy, không đưa ra một số “được phép” áp dụng cho mọi ổ. Dữ liệu có giá trị nhất khi đi cùng tốc độ thay đổi, self-test, triệu chứng và chính sách bảo vệ dữ liệu.

Cách phân biệt các bộ đếm media, pending và interface được mô tả trong [tài liệu Drive Health and SMART của Seagate](https://github.com/Seagate/openSeaChest/wiki/Drive-Health-and-SMART). Dùng định nghĩa của đúng model để quyết định chi tiết.

### 6.3. Lỗi đường truyền không đồng nghĩa lỗi media

Ví dụ hai mẫu của cùng serial:

```text
Mẫu A: UDMA_CRC_Error_Count=17
Mẫu B: UDMA_CRC_Error_Count=17
```

Hai số bằng nhau cho biết chưa thấy tăng ở bộ đếm này giữa các mẫu, nếu định nghĩa và bộ đếm không thay đổi. Chúng chưa giải thích 17 lỗi đã xảy ra khi nào.

Nếu bộ đếm tăng cùng log link reset, một hướng điều tra là đường kết nối: cáp, connector, backplane, controller, nguồn hoặc điều kiện tín hiệu. Nó chưa phân biệt chính xác linh kiện nào gây lỗi.

Không rút cáp hoặc đổi ổ đang phục vụ theo suy đoán. Ghi bằng chứng, xác định mapping tới đúng bay/cáp và thực hiện kiểm tra trong quy trình bảo trì phù hợp. Sau khi xử lý, bộ đếm lịch sử có thể vẫn còn; xu hướng mới quan trọng hơn kỳ vọng nó tự về 0.

### 6.4. SSD SATA cần hiểu thêm chỉ số hao mòn

SSD có thể báo các tên như Wear_Leveling_Count, Percentage Used, Media Wearout Indicator hoặc Life Left. Chiều tăng/giảm, đơn vị và ngưỡng khác nhau theo model.

Không lấy cùng ID hoặc cùng số raw từ hai hãng rồi so sánh trực tiếp. “Life Left” thường mang ý nghĩa ngược với “Percentage Used”; phải đọc tên và định nghĩa thật, không suy ra từ một con số nằm trong khoảng 0–100.

Host writes và NAND writes cũng là hai khái niệm khác nhau. Không đổi một raw counter sang TB bằng hệ số đoán, hoặc dùng một chỉ số hao mòn để dự báo chính xác ngày hỏng. Báo cáo nên giữ giá trị gốc và nguồn giải nghĩa.

## 7. Đọc SMART/Health của NVMe

### 7.1. NVMe không dùng bảng thuộc tính SATA như trên

Ví dụ minh họa:

```text
Critical Warning:                   0x00
Temperature:                        43 Celsius
Available Spare:                    100%
Available Spare Threshold:          10%
Percentage Used:                    7%
Media and Data Integrity Errors:    0
Error Information Log Entries:      12
Unsafe Shutdowns:                   4
```

Đây là các lớp thông tin khác nhau, không phải các “phần trăm sức khỏe” có thể cộng hoặc trừ lẫn nhau.

- Critical Warning là trường bit cho cảnh báo hiện tại, không phải số lỗi đã xảy ra.
- Available Spare liên quan dung lượng dự phòng, không phải dung lượng filesystem còn trống.
- Percentage Used là ước lượng hao mòn đã dùng; 100% không tự đồng nghĩa ổ dừng ngay và giá trị có thể vượt 100.
- Media and Data Integrity Errors cần được xem riêng với tổng Error Information Log Entries.
- Unsafe Shutdowns cần đối chiếu lịch sử nguồn; không tự chứng minh dữ liệu đã mất.

Những định nghĩa này được minh họa trong [tài liệu SMART NVMe của Kingston](https://media.kingston.com/support/pdf/ssd-smart-attribute.pdf).

### 7.2. Đọc cảnh báo theo bit và bối cảnh

Ví dụ một vài mặt nạ cảnh báo thông dụng:

| Mặt nạ | Hướng kiểm tra tương ứng |
|---|---|
| 0x01 | Dung lượng dự phòng đã xuống dưới ngưỡng. |
| 0x02 | Trạng thái nhiệt vượt giới hạn được áp dụng. |
| 0x04 | Độ tin cậy bị suy giảm do media hoặc lỗi nội bộ. |
| 0x08 | Thiết bị chuyển sang trạng thái chỉ đọc. |

Nhiều bit có thể cùng bật; không đọc 0x05 như “cảnh báo số 5” độc lập. Xem định nghĩa từ phiên bản giao thức và thiết bị nếu gặp bit khác.

Thiếu spare, suy giảm độ tin cậy hoặc chuyển read-only đều là các dấu hiệu cần ưu tiên bảo vệ dữ liệu và kế hoạch xử lý, dù thiết bị vẫn có thể đọc. Các trạng thái health này cũng được giải thích ở [hướng dẫn cảnh báo lưu trữ của Microsoft](https://support.microsoft.com/en-us/windows/experience/storage-filemanagement/what-to-do-about-a-critical-warning-for-a-storage-device).

Critical Warning=0x00 chỉ nói không có bit tương ứng đang được đặt ở lần đọc, không xóa lịch sử lỗi và không bảo đảm không có triệu chứng từ host.

### 7.3. Nhiệt độ và mức hao mòn cần ngữ cảnh

Đọc đơn vị công cụ đang in. Một cấu trúc dữ liệu có thể dùng Kelvin nhưng công cụ đã chuyển sang Celsius; không chuyển thêm một lần nữa chỉ vì bạn biết trường giao thức dùng Kelvin.

Không đặt một ngưỡng nhiệt duy nhất cho mọi HDD, SSD và sensor. Đối chiếu giới hạn model, nhiệt hiện tại, thời gian từng ở vùng cảnh báo và tải hoạt động. Một mẫu 43 °C trong ví dụ không nói gì chắc chắn về nhiệt ở lúc ứng dụng bị lỗi trước đó.

Percentage Used=7% không có nghĩa ổ trống 93%, cũng không chứng minh còn đúng 93% số năm sử dụng. Mức dự phòng và mức hao mòn có thể đi theo các cơ chế khác nhau. Ví dụ spare xuống dưới ngưỡng dù Percentage Used thấp vẫn cần xử lý cảnh báo, không được bỏ qua vì chỉ mới dùng vài phần trăm độ bền ước tính.

### 7.4. Có error log entries chưa đồng nghĩa có từng ấy sector hỏng

Một error log có thể chứa lỗi lệnh hoặc trạng thái khác với lỗi media không sửa được. Muốn hiểu tổng số bản ghi, phải đọc nội dung/status và đối chiếu thời điểm có thể xác định.

Nếu nvme-cli đã có, có thể dùng các truy vấn bổ sung:

```bash
sudo nvme smart-log /dev/nvme0
sudo nvme error-log /dev/nvme0 --log-entries=8
```

Chỉ dùng controller thật đã đối chiếu. Lệnh thứ hai yêu cầu một số bản ghi gần đây trong khả năng hỗ trợ, không bảo đảm toàn bộ lịch sử controller còn lưu. Xem [tài liệu nvme error-log](https://manpages.debian.org/bookworm/nvme-cli/nvme-error-log.1.en.html).

Trong ví dụ, 12 Error Information Log Entries đi cùng 0 Media and Data Integrity Errors chưa đủ chứng minh đã có 12 lỗi media. Cũng chưa đủ để bỏ qua mọi lỗi: cần đọc các bản ghi, log host và xu hướng.

Nếu không có nvme-cli nhưng báo cáo smartctl đủ thông tin, không cần cài thêm chỉ để tạo một bản in thứ hai của cùng nguồn health.

## 8. Đọc lịch sử self-test và log lỗi

### 8.1. Đọc lịch sử khác với bắt đầu kiểm tra mới

Với thiết bị hỗ trợ log tương ứng:

```bash
sudo smartctl -l selftest "$disk"
sudo smartctl -l error "$disk"
```

Hai lệnh này hỏi lịch sử đã ghi; chúng không có nghĩa một bài test mới vừa chạy.

Ví dụ log ATA giả định:

```text
Num  Test_Description  Status                    Remaining  LifeTime(hours)  LBA_of_first_error
# 1  Extended offline Completed: read failure    90%        12000            12345678
# 2  Short offline    Completed without error    00%        11800            -
```

Cách đọc:

- Dòng lỗi extended mới hơn không bị phủ nhận bởi một short test cũ đã đạt.
- Remaining=90% là phần còn lại tại lúc test kết thúc theo cách báo này, không phải “90% bề mặt đã tốt”.
- LifeTime(hours) gắn với đồng hồ giờ hoạt động của ổ, không phải ngày giờ lịch của máy.
- LBA_of_first_error là vị trí lỗi được test báo, không trực tiếp là tên tệp bị hỏng.

Không ánh xạ LBA sang tệp bằng cách đoán block size hoặc bỏ qua lớp mã hóa, RAID, filesystem. Nếu dữ liệu cần phục hồi, việc phân tích vị trí thuộc quy trình riêng.

### 8.2. Phân biệt đạt, lỗi và bị gián đoạn

| Trạng thái log | Kết luận phù hợp |
|---|---|
| Completed without error | Bài test đó hoàn tất mà không báo lỗi trong phạm vi nó kiểm tra. |
| Completed: read failure | Có lỗi đọc được test báo; ưu tiên đối chiếu media và bảo vệ dữ liệu. |
| Interrupted/Aborted | Test chưa hoàn tất; tìm nguyên nhân gián đoạn, không gọi là đã đạt. |
| In progress | Test đang chạy; chưa có kết quả cuối cùng. |
| Không có bản ghi | Có thể chưa có test hoặc không hỗ trợ/không giữ log cần đọc. |

Một short test đạt không thay kết quả extended của toàn ổ. Một extended đạt cũng không chứng nhận mọi dữ liệu ứng dụng đúng hoặc không còn lỗi đường truyền ở host.

Với NVMe hỗ trợ Device Self-test, nếu công cụ đã có:

```bash
sudo nvme self-test-log /dev/nvme0
```

Đây là đọc log của tính năng NVMe tương ứng, không dùng ý nghĩa cột ATA để suy sang mọi trường NVMe. Xem [tài liệu nvme self-test-log](https://manpages.debian.org/bookworm/nvme-cli/nvme-self-test-log.1.en.html).

### 8.3. Log lỗi cần nguồn và ngữ cảnh

Trong log ATA, một dòng UNC thường hướng tới lỗi dữ liệu không sửa được, trong khi các dấu hiệu truyền lệnh hoặc giao diện cần được đọc cùng thông tin controller. Không diễn giải chỉ từ một từ viết tắt đơn lẻ.

Log có thể chỉ giữ một số bản ghi gần nhất. Một lỗi cũ vẫn hiện dù điều kiện gây lỗi đã được xử lý; một lỗi mới có thể không có trong phần log công cụ đọc được. Hãy giữ bản báo cáo đầy đủ, đừng chỉ giữ dòng “error count”.

## 9. Đối chiếu với thông báo của Ubuntu

### 9.1. Đọc log kernel của đúng lần boot

```bash
journalctl -k -b --no-pager
```

Để tìm vị trí cần đọc:

```bash
journalctl -k -b --no-pager |
  grep -iE -C 4 'I/O error|medium error|uncorrect|nvme|ata[0-9]|reset|timeout'
```

Từ khóa giúp tìm, không tự xác định nguyên nhân. Đọc các dòng trước/sau và đối chiếu đúng tên thiết bị, địa chỉ controller hoặc serial nếu có. Các tên hiện tại như sda không bảo đảm trùng đối tượng của một lần boot cũ.

Nếu dùng dmesg:

```bash
sudo dmesg --color=never
```

Bộ đệm kernel có giới hạn; không thấy thông báo chưa có nghĩa lỗi chưa xảy ra. Không xóa log để “làm sạch” trước khi kiểm tra.

### 9.2. Dấu hiệu và mức kết luận

| Quan sát phía host | Điều có thể cần xem | Chưa được kết luận ngay |
|---|---|---|
| I/O error hoặc medium error lặp lại | Ổ, đường dữ liệu và lớp lưu trữ liên quan. | Mọi tệp trên ổ đều hỏng hoặc lỗi chắc chắn chỉ ở ổ. |
| Link reset, timeout | Cáp/backplane, nguồn, bridge, controller, firmware, thiết bị. | Chỉ cần đổi cáp là giải quyết mọi lỗi. |
| NVMe reset hoặc controller không đáp ứng | Controller, nguồn, nhiệt, firmware, PCIe và trạng thái thiết bị. | Percentage Used thấp chứng minh controller không lỗi. |
| Filesystem chuyển read-only | Lý do filesystem ghi trong log và lỗi bên dưới. | Chỉ do hết dung lượng hoặc chỉ do SSD tự chuyển read-only. |
| Thiết bị biến mất | Sự kiện disconnect, nguồn/controller và đường kết nối. | SMART trước đó PASSED nghĩa phần cứng không liên quan. |

Trạng thái filesystem read-only và bit NVMe báo media read-only là hai nguồn khác nhau. Chúng có thể liên quan nhưng không dùng thay nhau trong báo cáo.

Khi điều tra sự cố đã qua reboot, dùng `journalctl --list-boots` để chọn đúng lần. Nếu lịch sử không được giữ, ghi thiếu nguồn; không dùng log hiện tại để khẳng định trạng thái của hôm trước.

## 10. Hiểu mã thoát smartctl

smartctl dùng mã thoát dạng bitmask. Một số bit nói về lỗi gọi lệnh/truy cập, một số nói về dữ liệu sức khỏe hoặc log. Vì vậy “mã khác 0” không đồng nghĩa chương trình hoàn toàn không đọc được, và cũng không đồng nghĩa ổ chắc chắn đã hỏng.

Với ATA, ví dụ mã 64 có thể biểu thị log lỗi có bản ghi; mã 128 liên quan log self-test có lỗi theo quy tắc công cụ. Chúng cần được đọc cùng nội dung log. Không áp diễn giải của mọi bit ATA sang mọi giao thức mà không đối chiếu phiên bản.

Nếu lưu bằng tee trong Bash, giữ riêng trạng thái smartctl ngay sau pipeline:

```bash
sudo smartctl -x "$disk" | tee "$report_path"
smart_rc=${PIPESTATUS[0]}
printf 'smartctl exit status: %s\n' "$smart_rc"
```

`report_path` phải được đặt thành tệp mới trong thư mục ghi nhận trước khi dùng. Đọc báo cáo và mã thoát; không dùng `|| true` rồi coi lệnh đã đạt, cũng không chỉ dựa vào một điều kiện thành công/thất bại chung để quyết định thay ổ.

## 11. Khi nào cân nhắc self-test mới?

### 11.1. Nhánh tùy chọn có điều kiện

Self-test nội bộ được thiết kế để chẩn đoán mà không ghi đè dữ liệu người dùng theo cách một phép kiểm tra ghi có thể làm. Tuy nhiên, nó tạo hoạt động trên thiết bị và có thể ảnh hưởng thời gian đáp ứng. Ổ đang đọc lỗi nặng hoặc có dữ liệu chưa được bảo vệ cần chiến lược khác trước.

Chỉ thực hiện nhánh này khi:

- Đúng ổ và giao thức đã được xác nhận.
- Dữ liệu cần thiết đã được bảo vệ theo quy trình.
- Ổ không đang có dấu hiệu khiến việc đọc thêm gây rủi ro không chấp nhận được.
- Có thời gian và điều kiện vận hành phù hợp, không trùng rebuild/resilver hay tải quan trọng.
- Tính năng được thiết bị/controller hỗ trợ và log có thể đọc lại.

Hướng dẫn kiểm tra của [Seagate openSeaChest](https://github.com/Seagate/openSeaChest/wiki/How-To-Check-Drive-Health) cũng phân biệt kiểm tra ban đầu với chẩn đoán sâu, có xét thời gian và tác động hiệu năng.

### 11.2. Ví dụ ATA/SCSI trên ổ thực hành phù hợp

Đọc khả năng và trạng thái:

```bash
sudo smartctl -c "$disk"
```

Nếu đã chọn short test và đủ điều kiện:

```bash
sudo smartctl -t short "$disk"
```

Đọc thời gian dự kiến và thông báo thực tế. Lệnh khởi chạy test có thể kết thúc nhanh trong khi kiểm tra vẫn chạy ở thiết bị. Mã thoát của lệnh khởi chạy không phải kết quả test cuối cùng.

Sau thời gian thiết bị thông báo, đọc lại trạng thái và log:

```bash
sudo smartctl -c "$disk"
sudo smartctl -l selftest "$disk"
```

Nếu short test đạt và vẫn có nhu cầu kiểm tra sâu hơn được lên kế hoạch, extended/long là một lựa chọn khác:

```bash
sudo smartctl -t long "$disk"
```

Không chạy liên tiếp short và long chỉ vì chúng cùng xuất hiện trong bài. Không khởi chạy test mới khi chưa hiểu test đang chạy. Thời gian long có thể kéo dài theo dung lượng, thiết bị và tải; dùng ước lượng thật, không hứa một thời lượng chung.

Không dùng captive/foreground hoặc lệnh vendor đặc thù trong bài. Với NVMe, hỗ trợ và công cụ Device Self-test phụ thuộc phiên bản; phần thực hành chính chỉ đọc health và log, chưa yêu cầu khởi chạy một test NVMe mới.

### 11.3. Self-test không phải thao tác sửa lỗi

Không dùng test để làm giảm một bộ đếm rồi kết luận dữ liệu đã được sửa. Không lặp nhiều lần chỉ để tạo một dòng đạt mới thay cho lịch sử lỗi.

Một test bị gián đoạn do nguồn hoặc thay đổi trạng thái không nên được coi là lỗi media nếu chưa có dữ kiện tương ứng. Ngược lại, một test báo read failure cần được ghi nhận dù dòng health tổng quát còn PASSED.

## 12. Theo dõi xu hướng và chọn bước xử lý

### 12.1. Giữ mẫu có thể so sánh

Mỗi mẫu cần tối thiểu:

```text
Thời điểm và múi giờ:
Node, model, serial nội bộ:
Firmware và giao thức:
Bridge/controller và phạm vi:
Phiên bản công cụ, tham số:
Truy vấn thành công hay phần nào không đọc được:
Trạng thái tổng quát:
Thuộc tính/bộ đếm liên quan:
Log lỗi/self-test:
Triệu chứng host:
```

Không so sánh hai node chỉ vì cùng tên /dev/sda; xác nhận serial và nguồn thiết bị. Nếu thay ổ, cập nhật firmware hoặc bộ đếm reset, phải đánh dấu ranh giới; phép trừ giữa hai mẫu có thể không còn hợp lệ.

Một số bộ đếm tích lũy không giảm sau khi sửa đường truyền. Một số chỉ số như pending có thể tăng hoặc giảm. Không áp một quy tắc “mọi giá trị phải luôn bằng 0” cho mọi trường.

### 12.2. Kết luận theo bằng chứng

| Mức ghi nhận | Bước xử lý hợp lý |
|---|---|
| Chưa đọc được health | Xác định quyền, giao thức và đường truy cập; chưa kết luận ổ khỏe. |
| Chưa thấy cảnh báo, không triệu chứng, mẫu phù hợp | Lưu mốc nền và theo dõi theo chính sách; tiếp tục bảo vệ dữ liệu. |
| Lịch sử bất thường nhưng chưa thấy tăng | Xác minh lịch sử và nguồn; không gọi ổ “như mới”. |
| Pending/uncorrectable tăng hoặc self-test read failure | Ưu tiên dữ liệu và đánh giá thay thế/kiểm tra chuyên sâu theo quy trình. |
| Health fail, NVMe reliability/read-only hoặc ổ mất liên tục | Xử lý như tình huống cần hành động sớm, hạn chế thử lặp và lập phương án phục hồi. |
| CRC/reset tăng, media chưa báo lỗi | Điều tra đường kết nối/controller đồng thời giữ kế hoạch dữ liệu. |

Đây là cách phân loại hành động học tập, không phải ngưỡng bảo hành cho mọi nhà sản xuất. Quyết định sản xuất còn phụ thuộc giá trị dữ liệu, mức dự phòng, SLA và hướng dẫn model.

Không cần chờ đến lúc thiết bị chính thức FAIL mới xử lý dấu hiệu lỗi lặp lại. Cũng không thay ổ chỉ từ một raw number chưa được giải nghĩa.

## 13. Thực hành chính: khảo sát một ổ mà không khởi chạy test mới

### 13.1. Tình huống

Bạn được giao đọc tình trạng một ổ trên máy Ubuntu. Mục tiêu hiện tại là lập mốc nền hoặc ghi nhận dấu hiệu cần xử lý, chưa sửa cấu hình và chưa tạo thêm tải chẩn đoán.

Nếu đang trong VM hoặc hệ thống có controller không lộ ổ vật lý, vẫn làm phần xác định phạm vi. Một báo cáo “chưa thu thập được SMART của ổ vật lý từ môi trường này” có bằng chứng tốt hơn một kết luận khỏe/hỏng dựa trên virtual disk.

### 13.2. Bước 1 — Chọn và đối chiếu đúng đối tượng

1. Ghi thời điểm, môi trường và kernel.
2. Liệt kê block device với các cột nhận diện ở mục 3.
3. Xác định ổ vật lý/controller, quan hệ với volume đang dùng và serial nội bộ.
4. Xác định có USB bridge, RAID hoặc lớp ảo hóa hay không.
5. Gán disk chỉ sau khi đã biết node đúng.

Không chọn ổ theo mẫu “máy nào cũng là /dev/sda”. Trước mỗi buổi kiểm tra, xác nhận lại ánh xạ nếu topology đã thay đổi.

### 13.3. Bước 2 — Đọc nhận diện và bản đầy đủ

Đọc thông tin -i, rồi -x khi đường truy cập đúng. Giữ nguyên thông báo không hỗ trợ, cảnh báo giải mã và mã thoát. Không lọc chỉ dòng PASSED trước khi xem các phần còn lại.

Nếu muốn lưu báo cáo, chọn một tệp mới trên nơi lưu phù hợp, không ghi thêm lên ổ nghi lỗi để phục vụ việc ghi chú. Đặt report_path trước khi dùng ví dụ tee ở mục 10. Bản lưu có thể chứa serial và thông tin topology; quản lý theo phạm vi người nhận.

Không cần đưa toàn bộ log nội bộ vào bản chia sẻ. Bản chẩn đoán đầy đủ để đối chiếu và phần báo cáo tóm tắt là hai mục đích khác nhau.

### 13.4. Bước 3 — Chọn nhánh ATA/SCSI hoặc NVMe

Với ATA/SATA:

- Ghi health tổng quát.
- Đọc các cột normalized/raw theo model.
- Chọn các dấu hiệu media, pending và interface có ý nghĩa.
- Đọc error log và self-test log sẵn có.

Với SAS/SCSI, dùng health, error counters, defect và log mà thiết bị hỗ trợ; không ép theo các ID thuộc tính ATA.

Với NVMe:

- Ghi Critical Warning và các bit đang bật.
- Ghi nhiệt, spare/threshold và Percentage Used.
- Đọc media errors, error entries và lịch sử nguồn có liên quan.
- Xác định dữ liệu là toàn controller hay phạm vi khác nếu công cụ cho biết.

Nhánh nào chưa đọc được thì ghi nguyên giới hạn, không điền các giá trị mặc định của ví dụ.

### 13.5. Bước 4 — Đối chiếu triệu chứng và lịch sử

Tìm log đúng thiết bị trong lần boot liên quan. Ghi thời điểm sự cố do người vận hành cung cấp và phần log còn truy cập được.

Nếu có mẫu trước, kiểm tra cùng serial, firmware, giao thức và cách giải nghĩa. Tính chênh lệch chỉ cho những trường có định nghĩa phù hợp; không trừ một giá trị “life left” theo cùng logic với số lỗi tích lũy mà không giải thích.

Nếu chưa có mẫu trước, đó là mốc nền đầu tiên, không phải bằng chứng rằng chỉ số đã ổn định trong nhiều tháng.

### 13.6. Bước 5 — Viết kết luận ngắn có giới hạn

Mẫu:

```text
Thời điểm:
Môi trường/phạm vi:
Thiết bị đã xác nhận:
Node và giao thức:
Controller/bridge:
Công cụ và kết quả truy vấn:

Trạng thái tổng quát:
Dấu hiệu media:
Dấu hiệu đường truyền/controller:
Hao mòn/nhiệt nếu phù hợp:
Log lỗi và self-test:
Triệu chứng kernel/ứng dụng:
So sánh mẫu trước hoặc chưa có mẫu:

Kết luận:
  Điều đã có bằng chứng:
  Điều chưa thể khẳng định:
  Bước xử lý/xác minh tiếp:
```

Một kết luận phù hợp khi chưa thấy dấu hiệu lỗi có thể là: “Ở mẫu hiện tại chưa thấy cảnh báo health và các bộ đếm được đọc chưa báo dấu hiệu bất thường theo định nghĩa đã đối chiếu; chưa có dữ liệu xu hướng. Kết quả không thay thế bản sao lưu hoặc kiểm chứng nội dung.”

Nếu có dấu hiệu lỗi rõ, nêu bằng chứng cụ thể thay vì viết chung chung “ổ hơi yếu”.

## 14. Ba ca độc lập để luyện phân loại

Các ca dưới đây thuộc ba ổ khác nhau. Không cộng bộ đếm giữa các ca và không coi chúng là ba thời điểm của cùng một ổ.

### Ca A — HDD có dấu hiệu media

```text
Ổ A, SATA HDD, cùng serial qua hai mẫu
Health: PASSED ở cả hai lần

Mẫu trước:
  Reallocated = 8
  Current Pending = 0
  Offline Uncorrectable = 0

Mẫu sau:
  Reallocated = 24
  Current Pending = 6
  Offline Uncorrectable = 6

Self-test gần nhất:
  Extended: Completed: read failure

Kernel:
  Có lỗi đọc được ánh xạ tới ổ A trong khoảng sự cố
```

Hướng kết luận: PASSED không phủ nhận chuỗi bằng chứng media. Có thay đổi theo chiều cần chú ý, test đọc lỗi và triệu chứng host phù hợp. Ưu tiên bảo vệ dữ liệu và kế hoạch xử lý thiết bị; không chạy test lặp để chờ một dòng đạt.

Chưa thể từ dữ kiện này suy ra chính xác tệp nào hỏng hoặc thời điểm ổ sẽ ngừng hoạt động.

### Ca B — Đường truyền cần điều tra

```text
Ổ B, SATA, chưa thấy pending hoặc uncorrectable trong các mẫu
UDMA_CRC_Error_Count: 20 -> 47
Kernel: link reset cùng đường ATA trong khoảng lỗi
Self-test lịch sử: không có lỗi được đọc
```

Hướng kết luận: có bằng chứng lỗi giao tiếp tăng và sự kiện reset cần đối chiếu. Điều tra cáp, backplane, nguồn và controller theo mapping; chưa có cơ sở quy chính xác lỗi bề mặt ổ hoặc khẳng định chỉ do cáp.

Một self-test nội bộ đạt có thể không kiểm tra toàn bộ đường truyền host, nên không dùng nó để phủ nhận ca này.

### Ca C — NVMe hao mòn cao nhưng dữ kiện chưa giống ca A

```text
Critical Warning: 0x00
Available Spare: 100%
Available Spare Threshold: 10%
Percentage Used: 103%
Media and Data Integrity Errors: 0
Chưa có log I/O error được cung cấp
```

Hướng kết luận: thiết bị đã vượt mức độ bền ước tính mà trường Percentage Used biểu diễn, nhưng chưa báo cảnh báo hiện tại hoặc media errors trong dữ liệu đề. Cần kế hoạch vòng đời, mức dự phòng và đối chiếu tài liệu model; không khẳng định nó đã chết, cũng không kết luận còn bảo đảm hoạt động vì spare vẫn 100%.

Percentage Used và spare là hai trường khác nhau; chúng không buộc phải cộng thành 100%.

## 15. Các lỗi thao tác và suy luận thường gặp

| Sai sót | Cách sửa cách làm |
|---|---|
| Truy vấn partition hoặc LVM rồi kết luận ổ không hỗ trợ SMART | Truy mapping tới ổ/controller phù hợp trước. |
| Chỉ giữ PASSED/FAILED | Giữ bản đầy đủ và đọc thuộc tính, log, triệu chứng. |
| So RAW_VALUE với THRESH | Phân biệt thang raw và normalized của đúng model. |
| So raw counters giữa hai hãng | Dùng định nghĩa và đơn vị tương ứng, không giả định cùng mã là cùng phép đo. |
| Coi CRC count là số sector lỗi | Phân biệt lỗi giao diện và media. |
| Coi NVMe error entries là số tệp hỏng | Đọc status/log chi tiết và media counters riêng. |
| Coi số giờ self-test là ngày giờ lịch | Ghi đúng đơn vị và nguồn thời gian. |
| Thấy test được khởi chạy thành công rồi báo đạt | Đọc kết quả cuối cùng trong log sau thời gian phù hợp. |
| Có lỗi đọc nhưng chạy long test ngay trước khi bảo vệ dữ liệu | Chọn thứ tự theo giá trị dữ liệu và tình trạng thiết bị. |
| Ghi lên sector pending để “chữa SMART” | Không dùng biến đổi bộ đếm làm mục tiêu thay cho bảo toàn dữ liệu. |
| Lệnh không hỗ trợ nhưng báo “0 lỗi” | Ghi chưa đọc được nguồn đó, không thay bằng 0. |
| Xóa log/reset counters để dễ theo dõi | Giữ lịch sử và tạo mốc thời gian mới trong báo cáo. |
| Dùng một mẫu nhiệt để kết luận mọi lúc đều mát | Đối chiếu tải, giới hạn model và lịch sử nhiệt. |
| Dùng node trùng tên sau thay ổ để tính xu hướng | Xác minh danh tính và đánh dấu thay đổi thiết bị. |

Bài không yêu cầu badblocks, phép ghi thử, fsck sửa chữa hay lệnh erase. Chúng trả lời câu hỏi khác hoặc có tác động khác; không thêm vào chuỗi lệnh SMART theo thói quen.

## 16. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Chọn đích**

lsblk có sdb, sdb1 và một logical volume nằm trên sdb1. Muốn đọc SMART ổ SATA trực tiếp, đối tượng nào phù hợp trước tiên? Nếu sdb là logical drive của RAID phần cứng thì cần thêm gì?

**Bài 2 — Raw và threshold**

Một thuộc tính giả định có VALUE=100, THRESH=10, RAW_VALUE=12. Người học so 12 > 10 và nói thuộc tính đã vượt ngưỡng SMART. Lập luận sai ở đâu?

**Bài 3 — PASSED và self-test**

Health hiện tại là PASSED, log extended mới nhất báo read failure, log short từ tuần trước đạt. Có thể kết luận ổ khỏe vì hai trong ba dòng “tốt” không?

**Bài 4 — Mã thoát**

Lệnh đã in báo cáo ATA, smartctl trả 64, error log có bản ghi cũ. Có thể nói công cụ không chạy được vì mã khác 0 không? Cần làm gì với mã đó?

**Bài 5 — NVMe**

Ổ báo Critical Warning=0x01, Available Spare=4%, Threshold=10%, Percentage Used=3%. Vì mới hao mòn 3%, có thể bỏ qua cảnh báo spare không?

**Bài 6 — Error log entries**

NVMe có Media and Data Integrity Errors=0 và Error Information Log Entries=32. Có thể nói đã có 32 sector hỏng không? Cần đọc gì tiếp?

**Bài 7 — Self-test chưa hoàn tất**

Lệnh -t short báo đã nhận yêu cầu, nhưng log sau đó là Interrupted. Báo cáo nên ghi kết quả gì? Có cần mặc định coi đó là lỗi bề mặt không?

**Bài 8 — SMART không lộ trong VM**

Ubuntu trong VM không đọc được SMART của virtual disk, nhưng ứng dụng đang chạy bình thường. Viết một kết luận đủ bằng chứng và một bước kiểm tra tiếp theo nếu nhiệm vụ yêu cầu sức khỏe ổ vật lý.

**Bài 9 — CRC cũ**

Sau một đợt bảo trì đường truyền, CRC count vẫn là 47 nhưng không tăng qua các mẫu mới. Một người yêu cầu thay ổ vì count chưa về 0. Cần giải thích điều gì?

**Bài 10 — Dữ liệu quan trọng đang đọc lỗi**

Ổ chứa bản dữ liệu duy nhất liên tục timeout và tự mất kết nối. Người học muốn chạy long test đầu tiên để quyết định có sao lưu không. Thứ tự nào phù hợp hơn?

### Gợi ý đáp án

**Bài 1:** Với SATA trực tiếp, đọc cả ổ sdb sau khi đối chiếu model/serial; partition và logical volume không có một bộ SMART vật lý riêng. Với RAID phần cứng, xác định controller, slot và cơ chế truy vấn thành viên được hỗ trợ; không suy ra từ logical drive rồi đoán tham số.

**Bài 2:** THRESH thuộc thang chuẩn hóa, không phải ngưỡng raw. Cần dùng định nghĩa VALUE/THRESH của model, đồng thời đọc raw với đơn vị được xác nhận. RAW_VALUE=12 vẫn có thể là dấu hiệu cần xem, nhưng phép so sánh đó không chứng minh vượt ngưỡng SMART.

**Bài 3:** Không đếm số dòng tốt/xấu theo biểu quyết. Extended mới báo lỗi đọc là bằng chứng quan trọng; short cũ đạt không phủ nhận nó. Đối chiếu thuộc tính, dữ liệu và log host, ưu tiên bảo vệ dữ liệu.

**Bài 4:** Không. smartctl có bitmask báo cả tình trạng log/sức khỏe. Lưu mã ngay sau lệnh, đối chiếu tài liệu đúng phiên bản/giao thức và đọc bản ghi lỗi. Mã này không tự chỉ ra một lỗi hiện tại hoặc nhu cầu thay ổ.

**Bài 5:** Không. Spare và hao mòn ước tính không phải cùng thước đo. Cảnh báo spare cùng số 4% dưới 10% là dữ kiện cần hành động theo chính sách dữ liệu và thiết bị, dù Percentage Used thấp.

**Bài 6:** Không. Tổng error entries không trực tiếp là số sector lỗi. Đọc error log/status, đối chiếu media counter, thời điểm và log host. Cũng không gọi mọi lỗi đó là vô hại chỉ vì media counter bằng 0.

**Bài 7:** Ghi “test đã được khởi chạy nhưng bị gián đoạn, chưa có kết quả hoàn tất”. Tìm nguyên nhân như nguồn, reset hoặc action liên quan; không tự gọi là đã đạt hay chắc media lỗi. Quyết định thử lại phải theo điều kiện thiết bị và nhu cầu thật.

**Bài 8:** “Chưa có dữ liệu SMART của ổ vật lý từ môi trường khách này; ứng dụng hiện hoạt động không thay thế dữ liệu health vật lý.” Nếu cần, lấy báo cáo từ host/controller hoặc nền tảng lưu trữ được quản lý với mapping đúng volume của VM.

**Bài 9:** CRC count có thể là bộ đếm lịch sử tích lũy, không reset khi xử lý cáp/đường truyền. Xu hướng không tăng là dữ kiện tích cực trong khoảng quan sát, nhưng cần giữ mốc, cùng ổ và triệu chứng. Không yêu cầu về 0 như điều kiện duy nhất.

**Bài 10:** Ưu tiên bảo toàn dữ liệu và đánh giá phục hồi theo mức quan trọng, hạn chế thử lặp không cần thiết. Không dùng long test làm điều kiện quyết định có bảo vệ bản dữ liệu duy nhất hay không. Nếu việc sao chép thông thường cũng lỗi nặng, cần phương án phục hồi phù hợp thay vì tăng tải chẩn đoán.

## 17. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Đối chiếu đúng node, serial, giao thức và lớp lưu trữ.
- Phân biệt kết quả truy vấn thất bại với thiết bị tự báo lỗi.
- Đọc trạng thái tổng quát cùng thuộc tính và log.
- Giải thích raw/normalized và giới hạn phụ thuộc model.
- Tách lỗi media, đường truyền, nhiệt và hao mòn.
- Đọc trường NVMe mà không nhầm spare, Percentage Used và error counters.
- Đọc self-test theo thứ tự, thời gian và trạng thái cuối cùng.
- Giữ mã thoát và không coi mọi mã khác 0 là cùng một lỗi.
- Đối chiếu log kernel và mẫu lịch sử của cùng thiết bị.
- Nêu rõ mức bằng chứng, phần chưa xác định và bước xử lý tiếp theo.
- Giữ thực hành chính ở phạm vi đọc; chỉ chạy self-test khi nhánh điều kiện riêng đã phù hợp.
