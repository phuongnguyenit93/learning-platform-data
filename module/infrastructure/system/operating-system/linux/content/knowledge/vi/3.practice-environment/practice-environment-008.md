# Quản lý snapshot, bản sao máy ảo và quy trình hoàn tác bài thực hành

Sau vài bài quản trị Ubuntu, một VM có thể chứa nhiều thay đổi: gói mới, cấu hình mạng, nhân mới và dữ liệu thử. Nếu mọi bài đều làm trên cùng trạng thái mà không ghi mốc, lỗi của bài trước có thể làm sai kết quả bài sau. Quản lý snapshot và bản sao máy ảo giúp kiểm soát các trạng thái đó, nhưng cần một quy trình để biết đang giữ gì và sẽ mất gì khi hoàn tác.

Bài học thuộc chương Môi trường thực hành của module OPERATING_SYSTEM_LINUX. Giả định bạn đã có một VM Ubuntu hoạt động và truy cập được console. Trọng tâm ở đây là quản lý vòng đời các mốc, chọn snapshot hay clone, bảo toàn chứng cứ và xác minh trạng thái sau phục hồi cho các bài APT, Snap, Netplan hoặc nâng cấp LTS.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn đúng snapshot, full clone, linked clone hoặc bản sao lưu theo mục đích.
- Đặt tên và ghi mô tả mốc để không hoàn tác nhầm.
- Thực hiện chu trình trước bài–thử nghiệm–giữ chứng cứ–hoàn tác–xác minh.
- Quản lý dung lượng và quan hệ phụ thuộc của đĩa snapshot.
- Kiểm tra nhận dạng và mạng của bản sao trước khi chạy đồng thời với máy gốc.

## 1. Bốn cách giữ trạng thái phục vụ những nhu cầu khác nhau

| Cách giữ trạng thái | Mục đích phù hợp | Điểm cần nhớ |
| --- | --- | --- |
| Snapshot/checkpoint | Quay lại một mốc gần trước thay đổi | Có thể phụ thuộc các ảnh đĩa trước đó; không mặc nhiên độc lập |
| Full clone | Tạo một VM khác để thử nghiệm hoặc giữ một bản làm việc riêng | Tốn dung lượng hơn; kiểm tra cấu hình và nhận dạng trước khi chạy |
| Linked clone | Tạo nhiều môi trường thử dùng chung nền tảng | Phụ thuộc dữ liệu nền; không xem là bản sao lưu độc lập |
| Backup/export theo quy trình | Giữ khả năng phục hồi ngoài VM hiện hành | Phải biết nội dung được lưu, nơi lưu và đã thử phục hồi chưa |

Snapshot giúp trả lời “quay lại trước thao tác này được không?”. Clone giúp trả lời “tạo một nhánh thử riêng để không thay đổi máy gốc được không?”. Backup giúp trả lời “khi nơi lưu VM hỏng hoặc mất, tôi còn phục hồi được gì?”.

Trong VirtualBox, full clone có thể hoạt động không cần máy nguồn; linked clone sử dụng các ảnh đĩa chênh lệch dựa trên nguồn. Chọn loại clone là chọn quan hệ phụ thuộc thực tế. [Tài liệu clone của VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/working-with-vms.html).

Một full clone để ngay trên cùng ổ đĩa host vẫn cùng chịu rủi ro hỏng ổ với máy gốc. Tính độc lập với VM nguồn và tính độc lập với sự cố nơi lưu là hai điều kiện khác nhau.

## 2. Hiểu cây snapshot và trạng thái hiện tại

Có thể hình dung chuỗi trạng thái như sau:

```text
B0: nền Ubuntu đã xác minh
└── B1: trước bài APT
    ├── A1: kết quả thử cập nhật gói
    └── B2: nhánh khác bắt đầu lại từ B1
```

Mỗi nhánh phải có lý do tồn tại. “Current State” trong giao diện hypervisor là trạng thái hiện tại của VM; nó không tự trở thành một mốc đã lưu có tên và có thể gọi lại như mọi snapshot khác.

Khi phục hồi về B1 rồi tạo thay đổi mới, bạn đang bắt đầu một diễn biến khác từ B1. Không dùng vị trí hình học trong cây để suy rằng nhánh bên trên hoặc tên mới hơn chắc chắn là trạng thái tốt hơn.

### Quan hệ đĩa không giống một thư mục các bản sao rời

Cơ chế snapshot có thể giữ ảnh đĩa cha và ghi thay đổi vào ảnh chênh lệch. Một tệp nhỏ nằm trong chuỗi có thể là phần cần thiết để đọc trạng thái hiện tại. Không xóa, đổi tên hoặc di chuyển riêng một tệp snapshot bằng trình quản lý tệp. [Cơ chế ảnh đĩa và snapshot VirtualBox](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/storage.html).

Dung lượng guest báo còn trống không cho biết host còn đủ chỗ tạo hoặc hợp nhất snapshot. Theo dõi cả nơi host lưu VM và nơi lưu mốc, đặc biệt trước bài cập nhật nhiều gói hoặc nâng cấp bản phát hành.

## 3. Phân biệt các hành động dễ chọn nhầm

| Hành động | Ý định |
| --- | --- |
| Take/Create Snapshot | Tạo một mốc mới từ trạng thái đã chọn |
| Restore/Apply/Revert | Quay trạng thái thuộc phạm vi mốc về thời điểm đó |
| Delete Snapshot | Bỏ một mốc khỏi danh sách theo cơ chế quản lý của hypervisor |
| Clone | Tạo một VM khác từ trạng thái hoặc mốc được chọn |
| Remove VM | Gỡ VM khỏi danh sách quản lý, hoặc có thể xóa cả tệp tùy lựa chọn |

Restore có thể bỏ thay đổi hiện tại. Delete không có nghĩa là quay lại nội dung của mốc đó. Tên lệnh, hộp thoại và cơ chế hợp nhất khác nhau theo nền tảng; đọc hành động trước khi thực hiện.

Ví dụ trên Hyper-V, checkpoint chuẩn có thể giữ cả trạng thái bộ nhớ, còn production checkpoint sử dụng cơ chế nhất quán dữ liệu phù hợp thay vì giữ RAM. Vì vậy, không suy hành vi từ tên “snapshot” ở một sản phẩm sang sản phẩm khác. [Tài liệu checkpoint Hyper-V](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/checkpoints).

Trong lab nhập môn, tạo mốc khi guest đã shutdown sạch giúp giảm các yếu tố về RAM, chương trình đang mở và phiên mạng. Trạng thái Saved/Suspended không phải cùng một việc với shutdown sạch.

## 4. Phạm vi hoàn tác phải được ghi trước khi chụp

Một snapshot không hoàn tác mọi việc liên quan đến VM:

| Thành phần | Cần kiểm tra |
| --- | --- |
| Đĩa ảo chính | Có nằm trong phạm vi snapshot không? |
| Đĩa bổ sung | Có chế độ loại khỏi snapshot hoặc dùng chung không? |
| Shared folder | Dữ liệu thuộc host, không tự được hoàn tác theo đĩa guest |
| Cơ sở dữ liệu trên máy khác | Không tự quay lại theo snapshot guest |
| Yêu cầu API, thư gửi, cập nhật từ xa | Hành động đã xảy ra ngoài VM phải có cách xử lý riêng |
| Cấu hình mạng ảo dùng chung trên host | Không coi nó là cấu hình riêng luôn quay lại cùng một VM |

Trong bài lab, dùng dữ liệu giả và giữ kết nối trong phạm vi đã thiết kế. Nếu bài liên quan dịch vụ ngoài VM, liệt kê phần nào có thể quay lại và phần nào phải phục hồi riêng trước khi bắt đầu.

### Tính nhất quán khi nhiều VM cùng giữ dữ liệu

Nếu hai VM đang trao đổi hoặc sao chép dữ liệu, phục hồi riêng một VM về quá khứ có thể làm chúng nhìn thấy các trạng thái không khớp nhau. Một mốc của máy ứng dụng và một mốc của máy cơ sở dữ liệu chụp ở hai thời điểm tùy ý không tự tạo thành bộ phục hồi nhất quán.

Với bài nhiều máy, xác định quy trình dừng hoạt động ghi, ghi mốc của từng VM và xác minh sau khi phục hồi cả bộ. Nếu chưa có thiết kế đó, giữ bài thử trong một VM với dữ liệu cục bộ để học cơ chế trước.

## 5. Đặt tên mốc và ghi hồ sơ tối thiểu

Một quy ước tên dễ hiểu:

```text
baseline-ubuntu-lab
pre-apt-01
post-apt-verified
pre-netplan-01
failed-netplan-evidence
```

Không nhất thiết dùng đúng các tên này. Mục tiêu là tên cho thấy **trước/sau việc gì** và có trùng lặp gây nhầm không.

Với mỗi mốc, ghi:

| Trường | Ví dụ nội dung |
| --- | --- |
| VM | Tên VM trong hypervisor và hostname guest |
| Mốc | Tên và định danh mốc nếu công cụ cung cấp |
| Thời điểm | Ngày, giờ và múi giờ |
| Trạng thái guest | Đã shutdown sạch hoặc loại trạng thái thực tế |
| Nền tảng | Phiên bản Ubuntu và nhân đang chạy |
| Phạm vi | Đĩa được giữ; dữ liệu ngoài phạm vi |
| Mục đích | Trước bài đổi Netplan; trước nâng cấp gói |
| Kiểm tra đã đạt | Đăng nhập, IP/route, trạng thái dịch vụ hoặc hash tệp mẫu |
| Điều kiện dọn | Hoàn tất bài, đã giữ chứng cứ và không còn clone phụ thuộc |

Ghi hồ sơ ở nơi vẫn còn sau khi quay mốc. Một ghi chú duy nhất trong guest được tạo sau snapshot có thể mất cùng các thay đổi mà bạn định bỏ.

Không đưa mật khẩu, token hoặc khóa riêng vào tên và mô tả mốc. Các trường mô tả thường có thể được đọc từ host và đi theo bản xuất hoặc hồ sơ quản lý.

## 6. Quy trình chuẩn cho một bài thực hành

### Trước bài

1. Xác nhận đúng VM bằng tên trong hypervisor và `hostname` trong guest.
2. Xác định trạng thái khởi đầu mà đề bài yêu cầu.
3. Đối chiếu đĩa, card mạng và dữ liệu chia sẻ với phạm vi dự kiến.
4. Xác nhận host còn dung lượng cho thay đổi và hoạt động snapshot.
5. Chạy các phép kiểm tra nền, ghi kết quả và tạo mốc trước thay đổi.

Một số lệnh quan sát hữu ích trong Ubuntu:

```bash
hostname
cat /etc/os-release
uname -r
ip -brief address
ip route
df -h
```

Chúng không chứng minh toàn bộ máy đúng, nhưng cung cấp dấu vết nhận diện và các điều kiện nền để so sánh.

### Trong bài

Thực hiện thay đổi theo từng bước có thể giải thích. Ghi lệnh đã dùng, tệp đã sửa và kết quả kiểm tra quan trọng. Không dựa vào việc “có snapshot” để thay đổi nhiều thành phần ngoài đề bài cùng lúc.

Nếu xuất hiện lỗi, ghi nguyên thông báo và trạng thái trước khi chọn hoàn tác. Việc quay lại quá sớm có thể làm mất chứng cứ giúp hiểu bài học.

### Sau bài

Chọn một trong ba kết quả rõ ràng:

- **Giữ kết quả:** đã kiểm tra đạt và trạng thái mới sẽ là đầu vào của bài tiếp theo.
- **Quay nền:** bài đã hoàn thành; bỏ thay đổi để VM trở lại trạng thái chung.
- **Giữ nhánh điều tra:** lỗi còn cần phân tích, nên giữ chứng cứ hoặc clone riêng trước khi quay nền.

Nếu chưa biết trạng thái hiện tại có dùng tiếp được không, đừng đặt tên nó là “verified”. Tên mốc cần phản ánh điều đã kiểm tra, không thay thế việc kiểm tra.

## 7. Bài thực hành: hoàn tác có chứng cứ

Bài này chỉ thay nội dung một tệp thử trong guest. Không cần làm hỏng mạng hoặc dữ liệu hệ thống.

### Điều kiện

- Có một VM Ubuntu lab và console truy cập được.
- Thư mục `$HOME/rollback-lab` dành riêng cho bài này; không chứa dữ liệu cần giữ.
- Mọi lệnh dưới đây chạy trong guest, trừ phần thao tác snapshot ở hypervisor.

### Bước 1: tạo trạng thái gốc và chứng cứ nền

```bash
hostname
mkdir -p -- "$HOME/rollback-lab"
printf 'mode=baseline\n' > "$HOME/rollback-lab/demo.conf"
cat -- "$HOME/rollback-lab/demo.conf"
sha256sum -- "$HOME/rollback-lab/demo.conf"
```

Ghi nội dung và chuỗi hash ra hồ sơ ngoài phạm vi snapshot. SHA-256 giúp so sánh nội dung tệp trước/sau; nó không tự chứng minh các phần khác của VM đúng. [Hướng dẫn sha256sum(1)](https://man7.org/linux/man-pages/man1/sha256sum.1.html).

Nếu đường dẫn đã chứa dữ liệu có giá trị, dừng và chọn một thư mục thử mới trước khi ghi đè.

Tắt guest sạch:

```bash
sudo systemctl poweroff
```

Chờ hypervisor báo Powered Off, sau đó tạo mốc `pre-rollback-demo`. Mô tả mốc phải ghi marker `mode=baseline` và những đĩa thuộc phạm vi hoàn tác.

### Bước 2: thực hiện thay đổi có chủ đích

Khởi động guest, xác nhận đúng máy rồi chạy:

```bash
printf 'mode=experiment\n' > "$HOME/rollback-lab/demo.conf"
printf 'created-after-checkpoint\n' > "$HOME/rollback-lab/new-file.txt"
cat -- "$HOME/rollback-lab/demo.conf"
sha256sum -- "$HOME/rollback-lab/demo.conf"
ls -l -- "$HOME/rollback-lab"
```

Nội dung và hash của `demo.conf` phải khác trạng thái nền; `new-file.txt` có mặt. Ghi cả hai quan sát bên ngoài guest.

Đây là kết quả thử đã biết, không phải lỗi cần sửa. Mục tiêu là chứng minh đầy đủ rằng restore sẽ ảnh hưởng cả việc sửa một tệp lẫn tạo một tệp sau mốc.

### Bước 3: chọn có cần giữ trạng thái hiện tại không

Nếu cần giữ nhánh để so sánh, tạo thêm mốc có mô tả hoặc một clone phù hợp trước khi phục hồi. Nếu chỉ có hai tệp thử đúng như trên và không cần giữ, ghi rõ “cho phép bỏ thay đổi sau `pre-rollback-demo`”.

Tắt guest sạch lần nữa. Trong hypervisor, chọn đúng VM, đúng mốc `pre-rollback-demo` và hành động Restore/Apply. Chờ hoàn tất rồi khởi động guest.

### Bước 4: xác minh phục hồi

```bash
hostname
cat -- "$HOME/rollback-lab/demo.conf"
sha256sum -- "$HOME/rollback-lab/demo.conf"
if [ -e "$HOME/rollback-lab/new-file.txt" ]; then
    printf 'FAIL: tep sau moc van con\n'
else
    printf 'PASS: tep tao sau moc khong con\n'
fi
```

Điều kiện đạt:

| Kiểm tra | Kết quả |
| --- | --- |
| `demo.conf` | Quay lại `mode=baseline` |
| Hash `demo.conf` | Khớp chuỗi đã ghi trước snapshot |
| `new-file.txt` | Không còn |
| Đúng guest | Hostname và VM khớp hồ sơ |
| Khả năng vận hành | Đăng nhập và các chức năng nền cần thiết hoạt động |

Một marker thành công chỉ xác minh phần thử này. Với bài Netplan, phải thêm địa chỉ và route; với bài dịch vụ, thêm kiểm tra dịch vụ; với bài nhân, thêm nhân đang chạy. Tiêu chí hậu kiểm cần bám vào mục tiêu thay đổi thật.

### Nếu không đạt

Kiểm tra có chọn nhầm VM hoặc mốc, restore chưa hoàn tất, tệp nằm trong shared folder/đĩa ngoài phạm vi, hoặc ghi chép nền bị nhầm không. Không tạo thêm hàng loạt mốc rồi tiếp tục khi quan hệ trạng thái chưa được giải thích.

## 8. Dùng clone để tách bài thử hoặc giữ nhánh lỗi

### Khi nên tạo một VM riêng

Clone có ích khi cần thử hai phương án trên cùng nền, giữ trạng thái lỗi để phân tích hoặc làm một bài dài mà vẫn dùng VM gốc cho công việc khác. Chọn nguồn từ một trạng thái đã xác minh, shutdown sạch và ghi rõ mốc nguồn.

Với VirtualBox, khi clone cần chọn loại và phạm vi muốn giữ: trạng thái hiện tại hay cả cây snapshot tùy lựa chọn hỗ trợ. Không giả định một bản export/clone chứa mọi mốc chỉ vì tệp đầu ra có dung lượng lớn. [Quy trình quản lý và clone VM](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/working-with-vms.html).

### Danh tính máy mới không chỉ là tên hiển thị

Đổi tên VM trong hypervisor chưa chắc đổi hostname, IP tĩnh, SSH host key hay danh tính ứng dụng trong guest. Trước khi cho máy gốc và clone chạy cùng mạng, lập bảng so sánh:

| Thành phần | Cần quyết định |
| --- | --- |
| Tên VM và hostname | Có phân biệt được hai máy không? |
| MAC | Có phù hợp để chạy đồng thời không? |
| IP tĩnh | Có nguy cơ trùng địa chỉ không? |
| SSH host key | Clone thay thế máy cũ hay là máy mới độc lập? |
| Machine ID | Có cần chuẩn bị như ảnh mẫu cho máy mới không? |
| Token/agent/ứng dụng | Có mang đăng ký hoặc quyền truy cập của máy gốc không? |

Machine ID được thiết kế để nhận diện hệ thống; ảnh dùng cho nhiều máy cần được chuẩn bị theo quy trình tạo ảnh phù hợp. Không xóa hoặc tạo lại tùy tiện trên máy đang hoạt động để “sửa clone”. [Tài liệu machine-id của systemd](https://www.freedesktop.org/software/systemd/man/latest/machine-id.html).

Khởi động clone lần đầu với mạng đã ngắt hoặc mạng lab cô lập khi chưa xử lý xong nhận dạng. Kiểm tra qua console, rồi chỉ kết nối mạng theo thiết kế. Việc khôi phục máy thay thế cùng danh tính và việc tạo một nút mới là hai mục tiêu cần quy trình khác nhau.

## 9. Dọn snapshot và quản lý dung lượng

### Dọn theo quan hệ phụ thuộc

Trước khi xóa mốc, xác định:

1. Bài đã hoàn tất và chứng cứ đã lưu độc lập chưa?
2. Mốc có còn là điểm xuất phát của bài hoặc nhánh điều tra khác không?
3. Có linked clone hoặc ảnh đĩa nào còn phụ thuộc vào nguồn liên quan không?
4. VM hiện tại đã được kiểm tra hoạt động chưa?
5. Host có đủ dung lượng và thời gian cho thao tác quản lý/hợp nhất không?

Dùng chức năng Delete/Manage của hypervisor. Không xóa tệp đĩa chênh lệch bằng tay để dọn dung lượng. Nếu công cụ từ chối vì phụ thuộc, giải quyết theo chức năng quản lý của nền tảng thay vì cưỡng ép xóa tệp.

Việc dọn mốc có thể cần I/O và dung lượng tạm. Chờ thao tác kết thúc, đọc lỗi nếu có, rồi kiểm tra VM khởi động được. Không tắt cưỡng bức host giữa quá trình chỉ vì giao diện chưa cập nhật nhanh.

### Giữ số mốc đủ cho mục đích

Một chính sách lab đơn giản có thể gồm một baseline được xác minh, một mốc ngay trước bài đang làm và một nhánh cần điều tra. Sau khi bài được kết luận, dọn những mốc không còn mục đích theo hồ sơ.

Đây là ví dụ quản lý, không phải giới hạn kỹ thuật. Số mốc phù hợp phụ thuộc bài học và dung lượng, nhưng mỗi mốc phải có lý do giữ và tiêu chí bỏ.

Baseline cũng cần được xem lại: mốc cũ có thể thiếu cập nhật cần thiết. Khi chủ động làm mới nền, kiểm thử rồi ghi một baseline mới; không âm thầm đổi ý nghĩa của mốc cũ trong ghi chép.

## 10. Bản sao lưu phải được thử phục hồi

Đối với trạng thái cần giữ lâu, ghi rõ những gì đã lưu: cấu hình VM, đĩa cần thiết, dữ liệu ngoài đĩa, phiên bản hypervisor và thông tin để mở bản sao. Kiểm tra bản sao được lưu độc lập ở nơi phù hợp với rủi ro muốn phòng tránh.

Một phép thử phục hồi có ích là mở bản sao dưới tên riêng, ngắt mạng, xác nhận khởi động/đăng nhập và kiểm tra dữ kiện nền. Không cho bản phục hồi mang danh tính giống máy đang chạy cùng truy cập môi trường thật trước khi đánh giá tác động.

File hash giúp kiểm tra tệp lưu trữ không đổi trong quá trình sao chép, nhưng không thay việc thử khởi động và kiểm tra dữ liệu ứng dụng. Một archive nguyên vẹn có thể vẫn thiếu đĩa ngoài hoặc tệp cấu hình mà quy trình sao lưu chưa đưa vào.

## 11. Tự luyện và tự đối chiếu

### Đề bài

Xét ba ca độc lập:

1. Một snapshot đang được dùng làm nền cho linked clone. Người học muốn xóa các tệp snapshot để lấy chỗ trống.
2. Một VM được phục hồi về mốc tuần trước. Ghi chú kết quả bài hôm nay, chỉ nằm trong guest, không còn.
3. Một full clone đã tạo thành công nhưng nằm cùng ổ với VM nguồn. Người học kết luận đã có bản bảo vệ trước hỏng ổ host.

Với mỗi ca, nêu sai lầm và một bước phòng ngừa. Sau đó viết quy trình hoàn tác cho một bài Netplan: trước bài phải lưu gì, sau phục hồi phải kiểm tra gì?

### Gợi ý tự đối chiếu

1. Linked clone còn phụ thuộc dữ liệu nền; xóa tệp bằng tay có thể phá quan hệ đó. Kiểm kê phụ thuộc và dọn qua chức năng hypervisor, hoặc tạo bản độc lập phù hợp trước khi bỏ nguồn.
2. Restore đã đưa đĩa guest về quá khứ; ghi chú sau mốc bị bỏ cùng dữ liệu khác. Cần giữ chứng cứ ở nơi ngoài phạm vi hoàn tác trước khi restore.
3. Full clone độc lập với VM nguồn chưa đồng nghĩa độc lập với hỏng nơi lưu. Cần bản sao ở nơi lưu phù hợp và thử phục hồi.

Với bài Netplan, hồ sơ trước bài cần tên VM, giao diện thật, cấu hình liên quan, IP/route/DNS nền và mốc nguồn. Sau phục hồi phải kiểm tra console, địa chỉ, route, DNS và kết nối dịch vụ quản trị cần có; thấy VM bật lên chưa đủ chứng minh mạng đã trở về trạng thái yêu cầu.

Quy trình hoàn tác đạt mục tiêu khi giữ được chứng cứ cần học, chọn đúng điểm quay lại và xác minh những chức năng liên quan sau phục hồi. Snapshot và clone là công cụ; hồ sơ trạng thái và phép kiểm tra mới giúp sử dụng chúng chính xác qua nhiều bài thực hành.