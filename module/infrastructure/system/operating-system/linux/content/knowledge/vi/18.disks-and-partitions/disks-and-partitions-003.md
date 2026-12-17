# Lập kế hoạch phân vùng theo dữ liệu, hệ điều hành và nhu cầu mở rộng

Một kế hoạch phân vùng tốt bắt đầu từ dữ liệu và cách vận hành, không bắt đầu từ việc chia đĩa thành các phần bằng nhau. Hệ điều hành cần chỗ cài đặt và nâng cấp; dữ liệu cần chỗ tăng trưởng; ứng dụng cần chỗ cho log, cache, file tạm hoặc tác vụ bảo trì. Các nhu cầu này có tốc độ tăng và cách khôi phục khác nhau.

Bài học hướng dẫn lập một bản thiết kế lưu trữ cho Ubuntu, kiểm tra tổng dung lượng và đánh giá đường mở rộng. Phần thực hành chỉ đọc hiện trạng hoặc tính trên dữ liệu giả định; không tạo, xóa, format hay resize phân vùng.

## 1. Mục tiêu và sản phẩm

Sau bài học, bạn có thể:

- Phân biệt đĩa, phân vùng, lớp mã hóa, LVM, filesystem và mount point.
- Kiểm kê dữ liệu theo chủ sở hữu, tốc độ tăng, vòng đời và yêu cầu khôi phục.
- Tính nhu cầu theo một mốc thời gian, có tải đỉnh và phần trống vận hành.
- Chọn khi nào dùng một filesystem chung, khi nào tách vùng cho hệ điều hành hoặc dữ liệu.
- Phân biệt vùng trống trong filesystem, vùng trống trong volume group và vùng chưa phân vùng.
- Đánh giá đường mở rộng theo từng lớp, thay vì coi resize là một thao tác chung.
- Ghi rõ quyết định, giả định, dữ liệu còn thiếu và điểm cần xác minh trước triển khai.

Sản phẩm là một bảng phân bổ và sơ đồ có thể xem xét được, gồm cả kế hoạch mở rộng, sao lưu và khôi phục. Một bảng cộng đủ dung lượng mới là điều kiện cần; chưa đủ để xác nhận phương án phù hợp.

## 2. Xác định yêu cầu trước khi chia đĩa

Thu thập tối thiểu:

| Nhóm | Câu hỏi |
|---|---|
| Vai trò máy | Máy trạm, máy chủ, VM học tập hay máy nhiều hệ điều hành? |
| Hệ điều hành | Ubuntu bản nào, boot UEFI hay cách khác, có giữ hệ điều hành cũ không? |
| Phần mềm | Gói, Snap, container, VM, cơ sở dữ liệu hoặc bộ công cụ phát triển nào? |
| Dữ liệu | Ở đâu, hiện có bao nhiêu, ai quản lý, có được tái tạo không? |
| Tăng trưởng | Tăng bao nhiêu mỗi tháng, giữ trong bao lâu, có đợt nhập lớn không? |
| Bộ nhớ | Có nhu cầu swap, hibernation hoặc crash dump nào đã xác định? |
| Bảo mật | Cần mã hóa lớp nào, quản lý khóa và mở khóa lúc boot thế nào? |
| Vận hành | Có cửa sổ dừng dịch vụ, console và khả năng thêm đĩa không? |
| Khôi phục | Mất tối đa bao nhiêu dữ liệu, cần phục hồi trong bao lâu? |
| Ràng buộc | Installer, filesystem, nền tảng ảo hóa, hợp đồng hỗ trợ hoặc dung lượng? |

Không có một kích thước `/`, `/home` hay swap đúng cho mọi máy. Dùng số từ một máy khác chỉ làm điểm tham khảo; phải giải thích vì sao nó phù hợp tải của mình.

### 2.1. Phân biệt yêu cầu và lựa chọn

Ví dụ:

- “Dữ liệu khách hàng cần được phục hồi độc lập với hệ điều hành” là yêu cầu.
- “Tạo filesystem riêng cho `/srv`” là một lựa chọn đáp ứng một phần yêu cầu.
- “Có bản sao lưu kiểm thử ở hệ thống khác” là một phần khác của giải pháp.

Nếu chỉ ghi lựa chọn mà không có lý do, lần mở rộng sau sẽ khó biết điều gì được phép thay đổi.

### 2.2. Chọn một chân trời kế hoạch

Nêu rõ bạn thiết kế cho sáu tháng, một năm hay thời gian khác. Đừng dùng cùng một khoản dự phòng cho cả tăng trưởng đã biết và một “tương lai” không có mốc.

Một kế hoạch có thể gồm:

~~~text
Cấp phát ban đầu đủ cho 6 tháng
    + vùng dự trữ có thể cấp thêm
    + đánh giá lại mỗi tháng
    + điều kiện mua/thêm đĩa
~~~

Đây thường rõ ràng hơn việc cấp hết đĩa ngay rồi ghi “sẽ mở rộng khi cần”.

## 3. Các lớp trong sơ đồ lưu trữ

Một bố trí có thể là:

~~~text
Đĩa
└── Bảng phân vùng
    ├── Phân vùng phục vụ boot
    └── Phân vùng dữ liệu
        └── Lớp mã hóa nếu chọn
            └── LVM PV → VG → LV
                └── Filesystem
                    └── Mount point như / hoặc /srv
~~~

Không phải mọi máy đều cần mọi lớp. Filesystem có thể nằm trực tiếp trên phân vùng; một hệ thống khác có thể dùng cấu trúc khác theo installer và yêu cầu.

| Lớp | Điều nó cung cấp | Điều nó không tự cung cấp |
|---|---|---|
| Đĩa/block device | Dung lượng và đặc tính thiết bị nền | Không tự tổ chức dữ liệu người dùng |
| Phân vùng | Chia khoảng địa chỉ block của đĩa | Không tự là filesystem |
| Mã hóa block | Bảo vệ dữ liệu khi chưa mở khóa theo mô hình chọn | Không tự có backup hoặc tăng dung lượng |
| LVM | Quản lý dung lượng giữa các volume theo cấu hình | Không tự làm filesystem lớn hơn trong mọi đường thao tác |
| Filesystem | Tổ chức file/thư mục và không gian sử dụng | Không tự lớn hơn thiết bị chứa |
| Mount point | Gắn filesystem vào cây thư mục | Không phải kích thước riêng nếu không có filesystem riêng |

### 3.1. Thư mục riêng chưa phải phân vùng riêng

`/home`, `/var` và `/srv` luôn có thể là thư mục trong cây hệ thống. Chỉ khi có filesystem được mount riêng, chúng mới có giới hạn dung lượng riêng ở lớp đó.

Ví dụ `/home` là thư mục trong root filesystem thì dữ liệu tại đó tiêu thụ cùng không gian với `/`. Tạo thêm thư mục tên “data” không cô lập việc đầy đĩa.

Ngược lại, một LV chỉ mới được tạo chưa có nghĩa ứng dụng đang ghi vào nó. Còn phải có filesystem, mount và cấu hình đường dẫn theo kế hoạch.

### 3.2. Một vùng dữ liệu có thể phục vụ nhiều mount hoặc nhiều lớp

LVM, mã hóa, RAID hoặc filesystem nhiều thiết bị có thể khiến quan hệ không còn là một hàng “một partition = một mount”. Đọc sơ đồ phụ thuộc thay vì chỉ cộng tất cả dòng của một công cụ.

Không cộng cả kích thước partition LVM và các LV bên dưới như các dung lượng độc lập; đó là hai cách nhìn cùng vùng nền.

## 4. Kiểm kê hiện trạng bằng lệnh đọc

Trên máy bạn được phép quan sát:

~~~bash
lsblk -b -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS
df -B1 -T
df -i
swapon --show
~~~

- `lsblk -b` giúp lấy kích thước thiết bị bằng byte.
- `findmnt` nối filesystem và nguồn với cây mount.
- `df` cho dữ liệu sử dụng của filesystem đang mount.
- `df -i` bổ sung tình trạng inode khi phù hợp.
- `swapon --show` đọc vùng swap đang hoạt động.

Danh sách cột có thể khác theo phiên bản. Nếu lệnh không nhận một cột, xem trợ giúp của bản cài trên máy; đừng tự suy ra lớp lưu trữ từ lỗi cú pháp. Tham khảo [lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html), [findmnt(8)](https://man7.org/linux/man-pages/man8/findmnt.8.html) và [df(1)](https://man7.org/linux/man-pages/man1/df.1.html).

Các lệnh này không chia lại đĩa. Không thêm một lệnh ghi phân vùng để “kiểm tra xem có dùng được không”.

### 4.1. Đọc đúng con số

| Con số | Câu hỏi được trả lời |
|---|---|
| Kích thước block device | Thiết bị nền cung cấp bao nhiêu địa chỉ block? |
| Kích thước filesystem | Filesystem đã tổ chức bao nhiêu không gian? |
| Used/Available | Trong phạm vi và chính sách filesystem, đang dùng/còn cấp cho đối tượng tương ứng bao nhiêu? |
| Inode | Còn khả năng tạo thêm đối tượng file theo cách filesystem quản lý không? |
| Vùng chưa cấp ở LVM | Có thể cấp thêm cho LV nào trong VG không? |

`df` không cho biết mọi khoảng chưa phân vùng của đĩa. `lsblk` không thay thế đo dữ liệu sử dụng trong từng thư mục.

Used và Available có thể không cộng đúng thành Size vì metadata, vùng dành riêng hoặc cách công cụ báo. Không gọi chênh lệch đó là “mất dung lượng” trước khi hiểu lớp đang đọc.

### 4.2. Kiểm kê theo đường dữ liệu

Nếu cần khảo sát một cây dữ liệu cụ thể, có thể dùng lệnh đọc giới hạn phạm vi:

~~~text
du -x -h --max-depth=1 DUONG_DAN_DA_XAC_DINH
~~~

Chỉ chạy với đường đã chọn, vào thời điểm phù hợp vì quét cây lớn có thể tạo tải I/O. Quyền đọc, sparse file, hard link, file bị xóa nhưng vẫn mở, snapshot và cách tính block có thể làm `du` khác `df`.

Không dùng một tổng `du` để tự xác định kích thước phân vùng mới mà bỏ qua tăng trưởng và tải đỉnh.

### 4.3. Theo dõi theo thời gian

Một ảnh chụp hiện tại không cho tốc độ tăng. Lưu các mốc theo cùng đơn vị và cùng phạm vi.

Ví dụ:

~~~text
Dữ liệu dịch vụ:
- Ngày 1: 200 GiB
- Ngày 31: 220 GiB
- Có đợt nhập một lần 10 GiB trong tháng
~~~

Không suy “tăng đều 20 GiB/tháng” nếu 10 GiB là sự kiện một lần. Ghi rõ thành phần tăng lặp và sự kiện bất thường.

## 5. Chuẩn hóa đơn vị trước khi tính

- `1 GB = 1.000.000.000 byte`.
- `1 GiB = 1.073.741.824 byte`.

Một thiết bị quảng cáo `500 GB` có khoảng `465,66 GiB` trước khi xét các lớp metadata. Nó không phải thiết bị `500 GiB`.

Bài tập dưới đây ghi rõ dung lượng theo **GiB** và dùng thiết bị giả định có đúng ngân sách đó. Không áp các bảng trực tiếp lên ổ thương mại cùng số nhưng ghi GB.

Trong kế hoạch, dùng một đơn vị xuyên suốt. Có thể lấy byte làm nguồn đo rồi quy đổi để trình bày. Tránh vừa ghi “G” của một công cụ vừa mặc định nó là GB thập phân.

### 5.1. Không cấp hết theo tổng lý thuyết

Cần dự toán hoặc chừa khoảng cho:

- căn chỉnh và bảng phân vùng;
- metadata của lớp mã hóa/quản lý volume;
- metadata và chính sách trống của filesystem;
- thay đổi theo installer hoặc công cụ;
- làm tròn khi chuyển thành sector/extent;
- không gian vận hành trong filesystem;
- vùng dự trữ có thể cấp sau.

Các khoản này không phải cùng một thứ. Một khoản trống ngoài filesystem không thay thế khoảng mà ứng dụng cần ngay trong filesystem đang ghi.

## 6. Tính nhu cầu theo dữ liệu, tăng trưởng và tải đỉnh

Một mô hình đơn giản cho một nhóm dữ liệu:

~~~text
P = D0 + g × t + E

C >= P / u
~~~

Trong đó:

| Ký hiệu | Ý nghĩa |
|---|---|
| `D0` | Dữ liệu nền hiện tại đã xác định phạm vi |
| `g` | Mức tăng ròng dự kiến mỗi kỳ |
| `t` | Số kỳ trong chân trời kế hoạch |
| `E` | Nhu cầu đỉnh đồng thời chưa tính trong D0/g |
| `P` | Lượng sử dụng cần đáp ứng tại đỉnh dự kiến |
| `u` | Tỷ lệ sử dụng tối đa do kế hoạch chọn, giữa 0 và 1 |
| `C` | Ngân sách dung lượng cần cấp cho vùng đó, còn phải đối chiếu overhead thực |

Ví dụ `u = 0,75` là một giả định vận hành của bài, không phải chuẩn bắt buộc cho mọi filesystem. Tỷ lệ phù hợp phụ thuộc workload, yêu cầu hiệu năng, cửa sổ mở rộng và cách công cụ đo.

Nếu `P = 72 GiB` và muốn đỉnh đó không vượt `75%`:

~~~text
C >= 72 / 0,75 = 96 GiB
~~~

Chỉ cộng `25%` vào `72` sẽ được `90 GiB`, không đạt cùng mục tiêu: `72/90 = 80%`. Phân biệt “thêm 25% của dữ liệu” với “giữ 25% của dung lượng đã cấp ở trạng thái trống”.

### 6.1. Không tính trùng các khoản

Nếu `D0` đã gồm database và log hiện tại, không cộng lại toàn bộ database/log vào `E`. `E` là phần đồng thời bổ sung: bản xuất tạm, thao tác xây chỉ mục, staging hoặc nhu cầu khác chưa nằm trong số nền.

Nếu log được giới hạn retention và có mức đỉnh ổn định, không vừa tính toàn bộ retention vừa dùng tốc độ tăng không giới hạn cho cùng dữ liệu.

Nếu dùng swapfile trong root filesystem, dung lượng file đó phải nằm trong ngân sách root. Không đồng thời cộng cùng khoản như một swap LV riêng. Các bài tính sau chọn swap LV để trình bày rõ lớp cấp phát, không phải yêu cầu mọi máy làm vậy.

### 6.2. Loại dữ liệu quyết định cách tính

| Loại | Nhu cầu dễ bị bỏ sót |
|---|---|
| Hệ điều hành | Gói mới, cache cập nhật, nhiều kernel, initramfs và rollback |
| Dữ liệu người dùng | Tải xuống, đồng bộ offline, VM và dự án lớn |
| Log | Retention, đợt lỗi ghi nhiều, journal và log ứng dụng |
| Database | Index, transaction log, bảo trì, bản xuất và tăng trưởng dữ liệu |
| Container | Image, layer, writable data và log; xóa container không tự giải quyết mọi dữ liệu |
| Máy ảo | Dung lượng cấp logic, tăng thực của image, snapshot và bản sao |
| Build/cache | Tệp tạm có thể lớn hơn sản phẩm cuối |
| Sao lưu tạm | Khoảng staging cần đồng thời với dữ liệu gốc |

Không có đường dẫn duy nhất cho mọi ứng dụng. Ví dụ dữ liệu container thường nằm dưới `/var` nếu dùng mặc định, nhưng có thể đã được cấu hình khác. Kế hoạch phải theo đường ghi thật.

### 6.3. Dùng kịch bản thay vì một tốc độ duy nhất

Có thể lập ba mức:

~~~text
Cơ sở: tăng theo xu hướng đã đo
Cao: thêm đợt nhập dữ liệu hoặc tăng tải đã biết
Sự cố: log tăng hoặc phải tạo bản xuất tạm khi xử lý
~~~

Không cộng mọi sự kiện không bao giờ xảy ra đồng thời thành một đỉnh giả. Cũng không bỏ qua hai thao tác có thể trùng nhau chỉ vì chưa gặp.

Nếu dữ liệu quá ít để dự báo, ghi độ không chắc chắn và mốc xem lại sớm hơn. Một con số dự báo có nhiều chữ số thập phân không làm giả định chính xác hơn.

## 7. Quyết định ranh giới filesystem

### 7.1. Một filesystem chung

Ưu điểm là phần trống được chia sẻ và ít vùng nhỏ phải theo dõi. Phù hợp khi dữ liệu không có yêu cầu cô lập riêng và người vận hành muốn đơn giản.

Đổi lại, log, dữ liệu người dùng hoặc workload lớn có thể làm đầy cùng filesystem với hệ điều hành. Cần giám sát, retention/quota khi phù hợp và kế hoạch xử lý.

Không gọi một root filesystem chung là thiết kế sai chỉ vì ít phân vùng. Mức độ phù hợp dựa trên nhu cầu và cách vận hành.

### 7.2. Tách /home hoặc vùng dữ liệu

Một filesystem riêng có thể giúp áp dụng ngân sách, sao lưu hoặc quy trình thay hệ điều hành theo nhóm dữ liệu. Nó cũng tạo giới hạn cứng: `/home` đầy không tự dùng được phần trống của `/`.

Giữ riêng `/home` không có nghĩa có thể cài lại tùy ý mà không backup. Cấu hình người dùng có thể không tương thích phiên bản mới; sai lựa chọn format/mount vẫn có thể mất dữ liệu.

Với dữ liệu dịch vụ, chọn mount như `/srv` hoặc đường ứng dụng theo chính sách. Không chuyển một database đang hoạt động chỉ bằng kéo thư mục sang phân vùng khác.

### 7.3. Tách /var hoặc đường workload cụ thể

Tách vùng tăng nhanh có thể giảm việc nó tiêu hết không gian của root. Nhưng nếu vùng đó đầy, dịch vụ cần nó vẫn lỗi; có thể gây ảnh hưởng rộng tùy thành phần.

Không tách `/var` thành một vùng rất nhỏ chỉ vì “hệ điều hành không ghi nhiều”. Package manager, log, spool, cache, container hoặc database có thể liên quan.

Một lựa chọn khác là tách đúng đường workload đã xác định, thay vì toàn bộ `/var`. Cần cân nhắc mount dependencies, quyền, metadata và quy trình phục hồi của ứng dụng.

### 7.4. Không tách mọi thư mục theo thói quen

Mỗi filesystem thêm vào tạo thêm:

- một ngân sách cần dự báo;
- một điểm mount và chính sách boot;
- một đối tượng giám sát/sao lưu;
- một đường khôi phục;
- một giới hạn có thể đầy trong khi vùng khác còn trống.

Chỉ tách khi có lý do cụ thể như tăng trưởng, quyền/chính sách, hiệu năng, khôi phục hoặc quản lý vòng đời. Không có số lượng phân vùng thể hiện “mức chuyên nghiệp”.

## 8. Bốn loại “để trống” cần gọi đúng

| Loại vùng trống | Dùng được ngay cho file hiện tại? | Có thể phục vụ việc gì? |
|---|---|---|
| Trống trong filesystem | Thường có, theo quyền/chính sách của filesystem | Tải tăng và thao tác của ứng dụng tại vùng đó |
| Extent chưa cấp trong VG | Chưa; cần mở rộng LV/filesystem theo quy trình | Cấp thêm cho LV cần thiết trong VG |
| Khoảng chưa phân vùng trên đĩa | Chưa; cần thiết kế lớp phân vùng/volume | Tạo vùng mới hoặc mở rộng vùng phù hợp |
| Dung lượng nền chưa cấp của VM/storage pool | Chưa chắc; phụ thuộc lớp ảo hóa/storage | Mở rộng block device khi nền có khả năng và chính sách |

Không cộng trùng một khoản vào nhiều tầng. Nếu 100 GiB đã là phần trống trong filesystem root, nó không đồng thời là 100 GiB chưa cấp của VG.

### 8.1. Phân vùng thường và tính liền kề

Một phân vùng thông thường là một khoảng block. Để nới phần cuối tại chỗ, cần khoảng phù hợp ngay sau nó và điều kiện công cụ/hệ thống cho phép.

Một khoảng trống ở cuối đĩa không tự giúp phân vùng đầu đĩa lớn lên khi giữa chúng có phân vùng khác. Di chuyển phân vùng là một công việc có tác động và thời gian riêng; không dùng nó làm giả định mặc định trong kế hoạch.

### 8.2. LVM và vùng dự trữ

LVM tổ chức physical volume, volume group và logical volume. Vùng chưa cấp trong VG có thể giúp cấp thêm dung lượng cho LV mà không bị ràng buộc giống việc phải có khoảng trống ngay sau một phân vùng thông thường.

Tuy vậy, cần mở rộng filesystem phù hợp và hiểu cấu trúc nền. LVM không thay backup và không bảo đảm một filesystem luôn thu nhỏ được. Tổng quan: [About LVM — Ubuntu](https://ubuntu.com/server/docs/explanation/storage/about-lvm/).

Nếu cấp toàn bộ VG cho root ngay từ đầu, bạn không còn khoản dự trữ ở lớp VG để linh hoạt cấp cho dữ liệu khác. Chỉ ghi “có dùng LVM” chưa chứng minh kế hoạch mở rộng đã tốt.

### 8.3. Thin provisioning và snapshot

Thin provisioning có thể cho dung lượng logic lớn hơn dung lượng vật lý đang có. Điều này không tạo thêm block vật lý. Cần theo dõi cả data và metadata pool, điều kiện tự mở rộng và dung lượng nền thực.

Snapshot cũng tiêu thụ dung lượng khi dữ liệu thay đổi; không dự trù bằng cách cho rằng snapshot luôn “miễn phí”. Bài này dùng LV cấp phát thông thường trong các ví dụ, chưa thiết kế thin pool.

Nếu chọn thin trong một nhiệm vụ khác, phải thêm kế hoạch giám sát, xử lý đầy pool và khôi phục. Tham khảo [lvmthin(7)](https://man7.org/linux/man-pages/man7/lvmthin.7.html).

## 9. Hệ điều hành, boot, mã hóa và swap

### 9.1. Boot phải phù hợp kiến trúc và installer

UEFI thường liên quan một EFI System Partition, nhưng dung lượng và nội dung phụ thuộc cấu trúc boot. Một số bố trí cần `/boot` riêng, một số không theo cùng mô hình.

Không áp kích thước ESP hoặc `/boot` từ một hướng dẫn cũ cho mọi bản Ubuntu. Cần biết kernel/initramfs, số bản giữ lại, UKI nếu dùng, nhiều hệ điều hành và yêu cầu của installer.

Trong các ví dụ, ESP 1 GiB và `/boot` 2 GiB là **ngân sách giả định của bố trí minh họa**, không phải tối thiểu hoặc khuyến nghị chung. Trước triển khai phải xác nhận đúng cách boot và installer mục tiêu.

### 9.2. Mã hóa ảnh hưởng cả bố trí lẫn vận hành

Ghi rõ:

- dữ liệu nào được mã hóa;
- các vùng boot nào nằm ngoài/khác phạm vi đó;
- swap và dữ liệu tạm có cùng mức bảo vệ không;
- ai giữ khóa/passphrase và bản khôi phục;
- máy không người trực tiếp sẽ mở khóa khi reboot thế nào;
- cách khôi phục khi thay đĩa, thay nền tảng hoặc mất trạng thái.

Không ghi một nhãn “full disk” rồi bỏ qua cách hệ thống thực sự boot và các phần ngoại lệ. Các tùy chọn Ubuntu và yêu cầu thay đổi theo bản cài. Xem [Advanced disk setup features](https://ubuntu.com/desktop/docs/en/latest/reference/advanced-disk-setup-features/) và [Full disk encryption](https://documentation.ubuntu.com/security/security-features/storage/encryption-full-disk/).

LVM và mã hóa là hai chức năng khác nhau. Dùng LVM không tự mã hóa dữ liệu; mã hóa không tự làm vùng dữ liệu linh hoạt hơn.

### 9.3. Swap và hibernation là yêu cầu riêng

Không dùng quy tắc “swap luôn bằng hai lần RAM” cho mọi máy. Cần xem workload, áp lực bộ nhớ, chính sách OOM, dump khi liên quan và nhu cầu hibernation.

Swapfile nằm trong filesystem tiêu thụ ngân sách của filesystem đó. Swap partition hoặc swap LV là khoản riêng. zram dùng RAM, không thay thế cùng cách cho không gian lưu ảnh hibernation trên đĩa.

Nếu cần hibernation, dung lượng mới là một phần: còn cần hỗ trợ kernel/phần cứng, đường resume, cấu hình và tương thích với mã hóa/chính sách. Chỉ có swap lớn không chứng minh hibernate/resume hoạt động. Tham khảo cơ chế trong [Swap suspend](https://docs.kernel.org/power/swsusp.html).

Bài tập chọn một ngân sách swap đã được giả định và **không hibernation** để tránh biến bài phân bổ thành cấu hình quản lý nguồn. Với máy thật, phải ghi căn cứ riêng.

### 9.4. Dual boot hoặc đĩa có dữ liệu

Kế hoạch cần đánh dấu rõ những vùng giữ nguyên, những vùng được dùng lại mà không format và vùng định tạo mới. Không dựa vào tên `sda` để nhận diện ổ qua các môi trường.

Cần biết chính sách mã hóa và khôi phục của hệ điều hành còn lại, trạng thái filesystem và chuỗi boot. Đọc màn hình tổng kết của installer như một bản thay đổi cụ thể, không coi tùy chọn “manual” là tự động giữ mọi dữ liệu.

Khi đề bài chưa cho thông tin đĩa hiện hữu, không tự thiết kế lệnh thu nhỏ hoặc di chuyển partition. Ghi dữ kiện còn thiếu và dừng trước bước triển khai.

## 10. Ví dụ A — máy trạm Ubuntu, kế hoạch sáu tháng

Đây là **tình huống giả định độc lập**, không phải kết quả khảo sát máy người học.

### 10.1. Dữ kiện và giả định

- Một đĩa ảo có đúng ngân sách kế hoạch **500 GiB**.
- Cài mới một Ubuntu, boot UEFI; không có hệ điều hành/dữ liệu cũ phải giữ trên đĩa này.
- Chọn bố trí truyền thống minh họa: ESP, `/boot` và vùng dữ liệu dùng LVM.
- Yêu cầu mã hóa vùng chứa các LV; phải xác nhận installer cụ thể hỗ trợ bố trí dự kiến.
- Không dùng hibernation.
- Swap LV 16 GiB là ngân sách đã chọn cho workload minh họa; chưa phải công thức từ RAM.
- Dữ liệu người dùng cần sao lưu độc lập với hệ điều hành.
- Cấp phát ban đầu cho sáu tháng; phần dư ở VG dùng cho thay đổi sau.
- Mức đỉnh dự báo của mỗi filesystem không quá 75% ngân sách dung lượng của nó.
- Các giá trị là kế hoạch làm tròn, chưa phải sector/extent để nhập công cụ.

### 10.2. Tính từng vùng

| Vùng | Dữ liệu nền D0 | Tăng ròng 6 tháng | Đỉnh bổ sung E | P | C tối thiểu theo u=0,75 |
|---|---:|---:|---:|---:|---:|
| Root `/`, chưa gồm swap LV và home riêng | 48 | 12 | 12 | 72 | 96 |
| `/home` | 140 | 8 × 6 = 48 | 22 | 210 | 280 |

Tất cả số trong bảng là GiB.

~~~text
Root: (48 + 12 + 12) / 0,75 = 96 GiB
Home: (140 + 48 + 22) / 0,75 = 280 GiB
~~~

Đỉnh bổ sung chỉ tính phần phát sinh đồng thời chưa nằm trong nền/tăng trưởng. Nếu thực tế swapfile nằm trong root thì phải sửa lại phạm vi bảng; ở ca này swap là LV riêng nên không cộng vào root lần nữa.

### 10.3. Ngân sách toàn đĩa

| Khoản | GiB | Ghi chú |
|---|---:|---|
| ESP | 1 | Ngân sách giả định, xác minh với chuỗi boot thật |
| `/boot` | 2 | Ngân sách giả định cho bố trí chọn |
| Vùng chứa lớp mã hóa và LVM | 496 | Là vùng bao cho các khoản bên dưới |
| Dự trù ngoài vùng chứa | 1 | Căn chỉnh, sai số thiết kế và khoảng chưa phân bổ |
| **Tổng ngoài** | **500** | Không cộng thêm các LV lần nữa |

Bên trong vùng bao 496 GiB:

| Khoản | GiB |
|---|---:|
| LV root | 96 |
| LV home | 280 |
| LV swap | 16 |
| Mục tiêu vùng VG chưa cấp | 100 |
| Khoản dự trù kỹ thuật trong vùng bao | 4 |
| **Tổng kế hoạch trong vùng bao** | **496** |

Khoản 4 GiB là **ngân sách dự trù**, không phải khẳng định metadata LUKS/LVM luôn chiếm đúng 4 GiB. Khi triển khai, PV/VG thực còn bao nhiêu phải đọc từ công cụ. Không ép bảng thành đúng 100 GiB free bằng cách bỏ qua metadata hoặc làm tròn.

Ngân sách cấp cho các LV là `96 + 280 + 16 = 392 GiB`. Khoản root/home không được cộng thêm vào tổng 500 một lần nữa vì đã nằm trong 496.

Sơ đồ:

~~~text
Đĩa 500 GiB
├── ESP: ngân sách 1
├── /boot: ngân sách 2
├── Vùng mã hóa + LVM: ngân sách 496
│   ├── root LV 96 → /
│   ├── home LV 280 → /home
│   ├── swap LV 16
│   ├── mục tiêu VG free 100
│   └── dự trù kỹ thuật 4
└── dự trù ngoài 1
~~~

### 10.4. Đánh giá tăng trưởng thay đổi

Sau khảo sát mới, dữ liệu home tăng **14 GiB/tháng**, thay cho 8. Giữ các dữ kiện khác:

~~~text
P_home_mới = 140 + 14 × 6 + 22 = 246 GiB
C_home_mới >= 246 / 0,75 = 328 GiB
Cần tăng so với 280: 48 GiB
~~~

Về ngân sách, mục tiêu VG free 100 đủ cấp thêm 48 cho home, còn khoảng 52 theo kế hoạch, trước sai số/thực trạng cần xác minh.

Điều này không có nghĩa cứ gọi một lệnh là xong. Còn phải biết LV/filesystem, trạng thái, cách backup và quy trình mở rộng được hỗ trợ. Tuy nhiên, khoản dự trữ ở VG làm phương án có đường cấp thêm mà không mặc định thu nhỏ root.

Không lấy 24 GiB trống dự kiến bên trong root làm nguồn “chuyển” sang home. Đó là khoảng vận hành của filesystem root, không phải extent chưa cấp.

### 10.5. Tại sao chọn /home riêng trong ca này?

Ca này có mục tiêu quản lý vòng đời dữ liệu người dùng độc lập. Tách vùng giúp ghi ngân sách và chính sách sao lưu rõ.

Một filesystem root chung 376 GiB cho root+home, kèm swap riêng và dự trữ khác, cũng có thể được cân nhắc nếu ưu tiên chia sẻ không gian trống. Nó giảm tình trạng một vùng đầy khi vùng kia còn dư nhưng giảm mức cô lập của giới hạn dung lượng.

Không có một đáp án duy nhất chỉ từ tổng 500 GiB. Lựa chọn cuối dựa vào yêu cầu dữ liệu, sao lưu và năng lực quản trị đã nêu.

## 11. Ví dụ B — máy chủ dịch vụ, kế hoạch mười hai tháng

Đây là **tình huống giả định khác**, không cộng ngân sách hoặc dữ liệu với ví dụ A.

### 11.1. Dữ kiện

- Đĩa ảo có đúng ngân sách kế hoạch **1.000 GiB**.
- Một Ubuntu Server, UEFI, không có dữ liệu cũ phải giữ trong bài tính.
- LVM cấp phát thông thường.
- Root tách khỏi `/var` và dữ liệu dịch vụ tại `/srv`.
- Ứng dụng của ca này đã được thiết kế ghi dữ liệu dịch vụ vào `/srv`.
- Không hibernation; swap LV 16 GiB là giả định riêng.
- Chân trời mười hai tháng; mục tiêu đỉnh không quá 75%.
- Bản backup ở hệ thống khác, không tính như một bản sao an toàn trên cùng đĩa.
- Yêu cầu mã hóa và cách mở khóa khi vận hành từ xa phải được quyết định trước triển khai; bài tính chưa cho phép ghi dữ liệu thật.

### 11.2. Nhu cầu dự báo

| Vùng | D0 | g × 12 | E | P | C theo 75% |
|---|---:|---:|---:|---:|---:|
| `/` | 36 | 12 | 12 | 60 | 80 |
| `/var`, gồm workload đã phân loại ở đây | 40 | 4 × 12 = 48 | 32 | 120 | 160 |
| `/srv` | 240 | 12 × 12 = 144 | 36 | 420 | 560 |

Đơn vị GiB. Dữ liệu `/var` không tính lại phần service đã thuộc `/srv`.

Phần `E` của `/srv` là yêu cầu staging/hoạt động đồng thời của ca. Nếu ứng dụng thật cần bản xuất toàn bộ dữ liệu tại chỗ, 36 GiB có thể không đủ; phải thay dữ kiện và tính lại thay vì giữ bảng đẹp.

### 11.3. Bảng phân bổ

Bên ngoài:

| Khoản | GiB |
|---|---:|
| ESP giả định | 1 |
| `/boot` giả định | 2 |
| Vùng bao cho LVM và lớp liên quan nếu chọn | 996 |
| Dự trù ngoài | 1 |
| **Tổng** | **1.000** |

Bên trong vùng bao:

| Khoản | GiB |
|---|---:|
| Root LV | 80 |
| Var LV | 160 |
| Srv LV | 560 |
| Swap LV | 16 |
| Mục tiêu VG chưa cấp | 176 |
| Dự trù kỹ thuật trong vùng bao | 4 |
| **Tổng** | **996** |

LV tổng là `80 + 160 + 560 + 16 = 816 GiB`. Tương tự ca A, phần dự trù kỹ thuật không phải một khẳng định kích thước metadata cố định.

Vì sao tách `/var`? Ca yêu cầu giới hạn nhóm log/cache/workload đã đặt ở đó để không trực tiếp tiêu hết root. Khi `/var` đầy, dịch vụ liên quan vẫn có thể lỗi; việc tách không loại bỏ yêu cầu retention và cảnh báo.

Vì sao chừa 176 ở VG? Ca có nhiều vùng tăng khác nhau và muốn quyết định cấp thêm dựa trên đo thực tế. Không cấp hết vào `/srv` chỉ vì đây là vùng lớn nhất lúc đầu.

### 11.4. Kịch bản cao

Nếu tăng `/srv` thành **18 GiB/tháng**:

~~~text
P_srv_cao = 240 + 18 × 12 + 36 = 492 GiB
C_srv_cao >= 492 / 0,75 = 656 GiB
Tăng so với 560: 96 GiB
Dự trữ VG theo bảng còn: 176 - 96 = 80 GiB
~~~

Nếu cùng lúc đỉnh `/var` tăng thêm 30 GiB:

~~~text
P_var_mới = 120 + 30 = 150 GiB
C_var_mới >= 150 / 0,75 = 200 GiB
Tăng so với 160: 40 GiB

Tổng cần thêm = 96 + 40 = 136 GiB
VG dự trữ theo bảng còn = 176 - 136 = 40 GiB
~~~

Đây là đánh giá ngân sách, chưa phải quyết định chắc chắn đủ triển khai. Cần xác minh overhead, dung lượng thực, ngưỡng vận hành và các đỉnh có đồng thời không. Khoản dự trữ còn 40 cũng cần chính sách giám sát và thời gian thêm đĩa.

### 11.5. Một biến cố khiến phương án chưa đủ

Nếu `/srv` còn phải giữ một bản xuất đầy đủ 420 GiB đồng thời với đỉnh 420 GiB đã tính, thì không thể coi 36 GiB staging trong dữ kiện cũ đủ.

Phải cập nhật mô hình, có thể chuyển staging sang nơi khác, thay quy trình backup/bảo trì hoặc tăng dung lượng nền. Không “vay” ngầm vùng backup hay gọi đó là sự cố hiếm để bỏ qua.

## 12. Lập đường mở rộng theo từng lớp

Một kế hoạch mở rộng phải nêu nguồn dung lượng và lớp nào cần tăng:

~~~text
Nguồn dung lượng nền có thật
    → đĩa/block device
    → phân vùng nếu có
    → lớp mã hóa nếu có
    → PV/VG nếu có
    → LV
    → filesystem
    → ứng dụng xác nhận dùng được
~~~

Chuỗi cụ thể và thao tác phụ thuộc bố trí; không phải mọi phương án đều có mọi bước hoặc cùng cách xử lý. Tăng một tầng không bảo đảm các tầng trên đã sử dụng thêm dung lượng.

Ví dụ, hypervisor tăng kích thước virtual disk chưa chứng minh `df` đã có thêm không gian. LV lớn hơn chưa chứng minh filesystem đã mở rộng.

### 12.1. Tăng và thu nhỏ không đối xứng

Không lập kế hoạch theo giả định “cấp lớn trước, cần thì thu nhỏ sau”.

Đối với ext4, khả năng mở rộng online phụ thuộc điều kiện hỗ trợ; thu nhỏ thường là công việc offline với quy trình và kiểm tra riêng. Công cụ filesystem không tự sửa kích thước partition. Xem [resize2fs(8)](https://man7.org/linux/man-pages/man8/resize2fs.8.html).

Với XFS và các filesystem khác, khả năng resize, nhất là thu nhỏ, phụ thuộc kernel/công cụ/định dạng và giới hạn bản cài. Không suy từ tên một target rằng có thể giảm tùy ý một filesystem production. Xem tài liệu đúng phiên bản, ví dụ [xfs_growfs(8)](https://man7.org/linux/man-pages/man8/xfs_growfs.8.html).

Trong kế hoạch tổng quát, coi thu nhỏ hoặc di chuyển dữ liệu là một công việc migration cần đánh giá riêng. Một phương án tạo vùng mới và khôi phục dữ liệu có thể phù hợp hơn tùy trường hợp; phải có backup và kiểm thử.

### 12.2. Thêm đĩa không luôn cô lập được rủi ro

LVM có thể dùng nhiều PV theo cấu hình. Một LV trải qua nhiều đĩa không tự có dự phòng; hỏng một đĩa có thể ảnh hưởng dữ liệu trên LV đó.

RAID hoặc lớp lưu trữ có dự phòng đáp ứng mục tiêu khác với “có nhiều phân vùng”. Phân vùng cùng một đĩa không tách failure domain phần cứng.

Khi thêm đĩa, ghi cả ảnh hưởng tới backup, khôi phục, redundancy và hiệu năng. Đừng chỉ cộng dung lượng quảng cáo của mọi đĩa thành dung lượng sử dụng an toàn.

### 12.3. Định danh cho triển khai và mount

Bản kế hoạch cần cách nhận diện đĩa thật bằng thuộc tính phù hợp, không chỉ `/dev/sda` hoặc `/dev/nvme0n1` trong một lần boot.

Với mount, chọn định danh filesystem/partition theo thiết kế, đồng thời nhận biết bản clone có thể tạo trùng định danh. Chưa viết `fstab` khi chưa có filesystem thật và dữ liệu xác nhận.

Bài này không tạo UUID giả hoặc lệnh ghi mount. Tài liệu bàn giao chỉ ghi “sẽ điền từ kết quả triển khai đã xác minh”, tránh để placeholder được chạy như cấu hình thật.

## 13. Sao lưu và khôi phục là một phần của kế hoạch

Tách hệ điều hành và dữ liệu giúp tổ chức vòng đời, nhưng các phân vùng trên cùng một đĩa vẫn có thể mất cùng lúc khi đĩa hỏng.

Cần phân biệt:

| Cơ chế | Mục tiêu chính | Không thay thế |
|---|---|---|
| Phân vùng/filesystem riêng | Ranh giới dung lượng và chính sách | Backup ngoài failure domain |
| LVM linh hoạt | Cấp phát theo nhu cầu | Redundancy và backup |
| RAID/dự phòng lưu trữ | Khả năng chịu một số lỗi phần cứng theo thiết kế | Bản khôi phục khi xóa nhầm/mã hóa độc hại/lỗi ứng dụng |
| Snapshot | Ảnh trạng thái theo cơ chế snapshot | Bản sao độc lập khi lớp nền mất |
| Backup có kiểm thử | Khôi phục dữ liệu theo phạm vi và thời điểm | Mọi mục tiêu uptime hoặc redundancy |

Không ghi “backup ở phân vùng riêng trên cùng đĩa” như phương án duy nhất cho lỗi đĩa. Nó có thể là bản sao thuận tiện cho một mục đích, nhưng vẫn chia sẻ failure domain.

### 13.1. Dữ liệu ứng dụng cần tính nhất quán

Sao chép file database đang chạy không tự bảo đảm phục hồi được. Kế hoạch cần cách tạo bản nhất quán theo ứng dụng, retention và kiểm thử restore.

Nếu quy trình tạo backup cần staging trên đĩa nguồn, ngân sách staging phải vào `E`. Nếu ghi trực tiếp ra kho khác, vẫn cần xem tải, cửa sổ thực hiện và khả năng gián đoạn.

Không đếm các bản snapshot chung block như nhiều bản sao đầy đủ về mặt dung lượng; cũng không coi chúng không tiêu tốn gì. Ghi đúng cơ chế.

### 13.2. RPO và RTO bằng ngôn ngữ vận hành

Có thể diễn đạt:

~~~text
Mất dữ liệu chấp nhận: tối đa 4 giờ thay đổi
Thời gian phục hồi mong muốn: trong 2 giờ
Cách kiểm tra: khôi phục một bản đại diện vào môi trường thử
~~~

Dung lượng lớn hơn có thể làm thời gian restore dài hơn. Một bố trí tách dữ liệu có ích khi nó phục vụ quy trình restore cụ thể, không chỉ vì sơ đồ đẹp.

### 13.3. Mã hóa cần đường khôi phục khóa

Bản backup không có khóa phù hợp có thể không dùng được. Khóa chỉ nằm trên chính đĩa bị mất cũng không đáp ứng tình huống cần khôi phục.

Ghi nơi quản lý và người có trách nhiệm, không ghi bí mật vào sơ đồ chia sẻ. Với thay đổi boot hoặc nền tảng, cần kiểm tra yêu cầu recovery trước khi triển khai.

## 14. Giám sát để mở rộng trước khi đầy

Ngưỡng cảnh báo cần gắn với thời gian xử lý, không chỉ một tỷ lệ giống nhau cho mọi volume.

Mô hình đơn giản:

~~~text
Số kỳ còn trước ngưỡng
    ≈ (Ngân sách sử dụng tại ngưỡng - lượng dùng hiện tại)
       / tốc độ tăng ròng mỗi kỳ
~~~

Chỉ dùng khi tốc độ tăng tương đối ổn định và tử số còn dương. Nếu có đỉnh hoặc tăng theo đợt, phải đưa vào mô hình.

Ví dụ giả định: filesystem cấp 200 GiB, ngưỡng đánh giá ở 75% tức 150 GiB, hiện dùng 120 GiB, tăng 10 GiB/tháng:

~~~text
(150 - 120) / 10 = 3 tháng tới ngưỡng đánh giá
~~~

Nếu cần hai tháng để mua/thêm lưu trữ và kiểm thử, không chờ tới khi chỉ còn vài ngày dung lượng. Cần thêm thời gian cho sai số dự báo và tải đỉnh.

### 14.1. Không chỉ theo dõi phần trăm dung lượng

Theo bố trí có thể cần:

- byte trống và inode;
- tốc độ tăng/retention;
- VG free hoặc thin pool data/metadata;
- dung lượng vật lý của backing store VM;
- số lượng snapshot và mức thay đổi;
- dung lượng ESP/boot khi cập nhật kernel;
- trạng thái backup và thời gian restore.

Một filesystem 10 GiB dùng 90% chỉ còn khoảng 1 GiB, còn filesystem 10 TiB ở cùng phần trăm có ý nghĩa về thời gian lấp đầy khác. Tỷ lệ và tốc độ cần đọc cùng nhau.

### 14.2. Quy trình phản ứng được ghi trước

~~~text
Điều kiện:
- Chạm ngưỡng dự báo hoặc có đỉnh ngoài mô hình

Đọc lại:
- Dữ liệu, retention, nguyên nhân tăng
- Dung lượng thật ở từng lớp
- Backup và điều kiện mở rộng

Quyết định:
- Giảm dữ liệu theo chính sách đã cho phép?
- Cấp thêm từ dự trữ?
- Thêm lưu trữ hoặc đổi quy trình?

Kiểm chứng:
- Filesystem và ứng dụng dùng được
- Sơ đồ/giám sát/backup được cập nhật
~~~

Không xóa log hoặc dữ liệu tùy ý chỉ để giảm phần trăm. Đó là quyết định về dữ liệu và retention cần chủ sở hữu.

## 15. Thực hành — lập kế hoạch mà không sửa đĩa

### 15.1. Chọn một nhánh

**Nhánh đọc hiện trạng:** khảo sát máy Ubuntu được phép quan sát, chỉ dùng các lệnh đọc ở phần 4 và dữ liệu theo workload.

**Nhánh trên giấy:** chọn riêng ví dụ A hoặc B rồi thay đúng một giả định theo bài tập. Không cần có ổ đĩa thật đúng kích thước.

Không dùng trình cài đặt hoặc công cụ phân vùng ở chế độ ghi để hoàn thành bài. Một bản kế hoạch có thể xem xét được là mục tiêu của thực hành.

### 15.2. Bước 1 — ghi phạm vi và dữ liệu cần giữ

Đối với hệ thống hiện hữu, lập bảng:

| Đối tượng | Giữ nguyên? | Được format? | Người/chứng cứ xác nhận |
|---|---|---|---|
| Hệ điều hành hiện tại | Chưa quyết định hoặc giá trị thật | Chưa quyết định hoặc giá trị thật | Ghi nguồn |
| Dữ liệu người dùng | ... | ... | ... |
| Dữ liệu dịch vụ | ... | ... | ... |
| Phân vùng boot/recovery của hệ khác | ... | ... | ... |

“Chưa quyết định” là trạng thái cần làm rõ, không phải quyền cho phép xóa. Bài chỉ quan sát nên không phụ thuộc việc có quyền format.

### 15.3. Bước 2 — vẽ sơ đồ lớp hiện tại hoặc dự kiến

Dùng các đối tượng thật đã đọc, hoặc sơ đồ giả định có nhãn rõ. Mỗi mũi tên thể hiện quan hệ chứa/cung cấp dung lượng.

Đánh dấu đâu là:

- dung lượng nền;
- vùng chứa của LVM/mã hóa;
- LV;
- filesystem và mount;
- các khoản trống theo tầng.

Nếu không biết một lớp, ghi chưa xác định. Không bỏ lớp mã hóa khỏi sơ đồ chỉ vì `df` không hiện nó.

### 15.4. Bước 3 — tạo bảng workload

~~~text
Đường dữ liệu:
Chủ sở hữu:
Dữ liệu nền:
Tăng ròng/kỳ:
Retention:
Đỉnh đồng thời:
Có thể tái tạo hay cần bảo vệ:
Nguồn đo/giả định:
~~~

Tách dữ liệu thành nhóm đủ để tránh đếm trùng. Ví dụ, một VM image đã nằm trong `/home` không được cộng thêm như một mount riêng nếu vẫn là cùng tệp.

### 15.5. Bước 4 — tính ba ngân sách

1. Ngân sách sử dụng dự kiến và đỉnh `P`.
2. Dung lượng cấp `C` và phần trống vận hành của filesystem.
3. Dự trữ chưa cấp hoặc nguồn mở rộng ở tầng dưới.

Ghi rõ tỷ lệ dùng, đơn vị và phép làm tròn. Nếu bảng vượt đĩa, đừng giảm số tới khi vừa; hãy đổi yêu cầu, thời gian, quy trình hoặc dung lượng nền với lý do.

### 15.6. Bước 5 — so sánh ít nhất hai cách chia

Ví dụ:

| Phương án | Điểm có lợi | Cái giá phải quản lý |
|---|---|---|
| Root chung với dữ liệu | Chia sẻ vùng trống đơn giản | Dữ liệu tăng có thể lấp không gian chung |
| Tách dữ liệu riêng | Ranh giới và vòng đời rõ | Có thể đầy cục bộ, cần dự trữ hoặc mở rộng |
| LVM với free extents | Linh hoạt cấp thêm theo đo thực | Thêm lớp quản trị, chưa tự backup |
| Phân vùng cố định | Ít lớp | Cần xét liền kề và đường resize/migration |

Không cần chọn cấu trúc phức tạp nhất. Chọn phương án bạn có thể vận hành và khôi phục trong điều kiện đã nêu.

### 15.7. Bước 6 — thử một kịch bản thay đổi

Chọn một thay đổi cụ thể, chẳng hạn tăng tốc độ dữ liệu, thêm một VM hoặc phát sinh export tạm. Tính lại và ghi nguồn cấp thêm.

Không trả lời chỉ bằng “LVM mở rộng được”. Cần biết bao nhiêu, lấy từ đâu, còn dư gì và có thể dùng đường mở rộng nào với filesystem thật.

### 15.8. Bước 7 — bàn giao điểm chưa đủ dữ liệu

Một kế hoạch có thể chưa sẵn sàng triển khai vì chưa biết:

- installer có hỗ trợ bố trí/mã hóa dự kiến;
- boot mode hoặc dung lượng ESP hiện có;
- dung lượng thực sau metadata;
- tốc độ tăng/đỉnh của ứng dụng;
- quyền thay đổi đĩa đang chứa dữ liệu;
- khả năng thêm đĩa hoặc downtime;
- cách restore đã được thử.

Ghi blocker thiết kế ở đúng lớp. Không biến giả định thành xác nhận chỉ để hoàn tất biểu mẫu.

## 16. Bài tập tự giải

Các dữ kiện là giả định độc lập. Đơn vị GiB trừ khi đề ghi khác. Không chạy lệnh ghi đĩa để giải.

### Bài 1 — đơn vị

Một ổ quảng cáo 500 GB. Người học dùng nguyên bảng của ví dụ A 500 GiB và kết luận vừa đủ.

1. Vấn đề gì nằm ở phép so sánh?
2. 500 GB xấp xỉ bao nhiêu GiB trước metadata?
3. Cần sửa bước nào trước khi chọn dung lượng volume?

### Bài 2 — công thức headroom

Một vùng cần đáp ứng đỉnh 90 GiB. Mục tiêu là không quá 75% dung lượng cấp.

1. Cần ít nhất bao nhiêu GiB theo mô hình?
2. Nếu chỉ cộng 25% của 90 thì được bao nhiêu?
3. Phương án cộng đó có đạt cùng mục tiêu không?

### Bài 3 — dữ liệu bị tính trùng

`/home` hiện dùng 150 GiB, trong đó đã có một VM image 50 GiB. Người học cộng `150 + 50` trước khi tính tăng trưởng.

1. Khi nào phép cộng này sai?
2. Cần ghi phạm vi dữ liệu thế nào?
3. Nếu sắp tạo thêm VM mới 50 GiB, cách đưa vào mô hình khác ra sao?

### Bài 4 — ba nơi còn trống

Root filesystem còn 40 GiB available. VG còn 60 GiB chưa cấp. Đĩa có thêm 20 GiB chưa phân vùng.

1. Có thể nói home lập tức ghi thêm 120 GiB không?
2. Từng khoản thuộc lớp nào?
3. Nếu home đầy, bước nào còn phải xem trước khi cấp thêm?

### Bài 5 — liền kề

Bố trí tuyến tính giả định:

~~~text
Root partition | Home partition | Unallocated
~~~

Root cần lớn hơn.

1. Khoảng unallocated có nằm ngay sau root không?
2. Vì sao không coi việc mở rộng root là một thao tác trực tiếp chắc chắn?
3. Những loại phương án nào cần đánh giá riêng?

### Bài 6 — ca A tăng nhanh

Dùng riêng ca A, thay home tăng thành 14 GiB/tháng, các dữ kiện khác giữ nguyên.

1. Tính P và C mới.
2. Cần thêm bao nhiêu so với 280?
3. Dự trữ kế hoạch 100 còn bao nhiêu?
4. Kết quả số học đã cho phép chạy resize chưa?

### Bài 7 — ca B hai thay đổi

Dùng riêng ca B. `/srv` tăng 18 GiB/tháng và đỉnh `/var` bổ sung thêm 30 GiB.

1. C mới của srv và var là bao nhiêu?
2. Tổng cần thêm so với bảng ban đầu?
3. Dự trữ 176 còn bao nhiêu?
4. Nêu một điều còn phải kiểm tra ngoài số học.

### Bài 8 — cấp hết VG

Một người dùng LVM nhưng cấp toàn bộ extent cho root. Sau đó muốn tạo LV dữ liệu riêng, không còn free extent.

1. Vì sao “đã dùng LVM” chưa đủ?
2. Có thể dùng ngay phần trống trong root để tạo LV mới không?
3. Nên xem các phương án nào thay vì mặc định thu nhỏ dễ dàng?

### Bài 9 — boot và mã hóa

Một bảng ghi ESP 1, boot 2, vùng mã hóa còn lại nhưng chưa biết Ubuntu/installer, cách boot và cách mở khóa máy chủ remote.

1. Bảng đã sẵn sàng triển khai chưa?
2. Các số boot đó có phải quy chuẩn mọi Ubuntu không?
3. Cần xác nhận thêm gì?

### Bài 10 — snapshot và backup

Dữ liệu và snapshot cùng nằm trên một đĩa. Kế hoạch ghi không cần backup khác vì đã tách partition và có snapshot.

1. Failure domain nào còn chung?
2. Snapshot giúp điều gì mà vẫn không thay bản sao độc lập?
3. Cần kiểm tra dữ liệu ứng dụng thế nào khi backup?

### Bài 11 — thời gian tới ngưỡng

Filesystem 300 GiB, ngưỡng đánh giá 80%, hiện dùng 180 GiB, tăng đều 15 GiB/tháng. Bỏ qua đỉnh khác trong phép tính này.

1. Ngân sách tại ngưỡng là bao nhiêu?
2. Còn bao nhiêu tháng tới ngưỡng?
3. Nếu cần ba tháng để bổ sung lưu trữ, có nên chờ đến ngưỡng mới bắt đầu không?

### Bài 12 — swap và đường mở rộng

Ca thứ nhất: máy có swap lớn nhưng chưa cấu hình hoặc thử resume; người học nói đã đáp ứng hibernation.

Ca thứ hai: virtual disk đã được hypervisor tăng, `df` vẫn cũ; người học nói hệ điều hành không nhận dung lượng nên muốn format.

Hãy giải thích sai lệch của mỗi kết luận và bước cần xác định tiếp theo.

## 17. Hướng dẫn trả lời

### Bài 1

GB và GiB khác cơ sở. `500.000.000.000 / 1.073.741.824 ≈ 465,66 GiB`.

Phải dùng dung lượng thực theo cùng đơn vị rồi lập lại ngân sách ngoài và trong. Chưa xét metadata mà đã vượt nền thì không thể giữ nguyên các volume như ca 500 GiB.

### Bài 2

`C >= 90/0,75 = 120 GiB`.

Cộng 25% của 90 cho `112,5 GiB`. Khi đó `90/112,5 = 80%`, chưa đạt mục tiêu 75%. Cần phân biệt mẫu số của tỷ lệ trống.

### Bài 3

Sai nếu VM image đã nằm trong tổng 150 và không có bản thứ hai đồng thời. Ghi rõ nội dung được bao gồm trong D0.

VM mới thực sự thêm 50 có thể vào khoản sự kiện hoặc tăng trưởng theo thời điểm, cùng nhu cầu đỉnh liên quan. Không cộng một cách mơ hồ vào hai nhóm.

### Bài 4

Không. Root available thuộc filesystem root; 60 là free của VG; 20 là khoảng ở lớp phân vùng.

Home muốn dùng thêm cần đúng LV/partition và filesystem, nguồn cấp có thể sử dụng, trạng thái hỗ trợ, backup và quy trình. Phần available trong root không tự chuyển thành free extent.

### Bài 5

Home nằm giữa nên khoảng chưa phân vùng không liền ngay sau root. Có thể cần di chuyển/migration, bố trí khác hoặc một lớp quản lý dung lượng phù hợp.

Không xóa rồi tạo lại partition để “thử”. Cần đánh giá nguồn dữ liệu, backup, thời gian, công cụ và rủi ro theo phương án cụ thể.

### Bài 6

`P = 140 + 14×6 + 22 = 246`; `C = 246/0,75 = 328`.

Cần thêm `328 - 280 = 48`. Dự trữ kế hoạch còn `100 - 48 = 52`. Đây là ngân sách; vẫn phải kiểm tra thực trạng các lớp, dung lượng thực, filesystem và điều kiện thao tác.

### Bài 7

Srv cần `656` thay vì `560`, thêm `96`. Var cần `200` thay vì `160`, thêm `40`. Tổng thêm `136`, dự trữ còn `40` theo bảng.

Còn phải kiểm tra overhead, mức dùng thực, tính đồng thời của đỉnh, thời gian bổ sung nền hoặc khả năng mở rộng của filesystem. Không tính con số dự trữ như phần available hiện tại.

### Bài 8

LVM giúp quản lý cấp phát nhưng không giữ free khi người quản trị đã cấp hết. Khoảng trống trong filesystem không phải extent chưa cấp.

Xem thêm PV/dung lượng nền nếu phù hợp, migration sang volume mới hoặc quy trình thu nhỏ được hỗ trợ cho bố trí cụ thể. Không hứa thu nhỏ online mọi filesystem.

### Bài 9

Chưa. Các kích thước là giả định ngân sách, không phải chuẩn chung.

Cần xác nhận boot mode, kiến trúc, installer, nơi chứa kernel/initramfs/UKI nếu có, số bản giữ, phạm vi mã hóa, cách mở khóa và recovery. Máy chủ remote còn cần đường vận hành khi reboot.

### Bài 10

Các vùng cùng mất theo lỗi đĩa. Snapshot hỗ trợ quay lại trạng thái theo cơ chế của nó nhưng chia sẻ nền và có thể bị ảnh hưởng khi lớp nền/hệ thống mất.

Cần backup ở failure domain phù hợp, retention và kiểm thử restore. Dữ liệu đang hoạt động như database cần cách tạo bản nhất quán, không chỉ copy file bất kỳ.

### Bài 11

Ngưỡng là `300×0,8 = 240 GiB`. Khoảng tăng tới ngưỡng là `60 GiB`, tương ứng `60/15 = 4 tháng`.

Nếu cần ba tháng để bổ sung, phải hành động trước và dành thêm biên cho sai số/đỉnh. Không chờ chạm ngưỡng mới bắt đầu một công việc kéo dài ba tháng.

### Bài 12

Swap lớn chưa chứng minh hỗ trợ và cấu hình hibernation/resume. Cần đúng đường lưu ảnh, khóa/mã hóa, chính sách, phần cứng và kiểm thử phù hợp.

Virtual disk lớn hơn chưa đồng nghĩa mọi tầng đã mở rộng. Cần đọc block device, partition, mã hóa/LVM/LV và filesystem để biết tầng nào chưa dùng phần thêm. Format không phải phản ứng phù hợp từ một số `df` chưa đổi.

## 18. Mẫu kế hoạch để bàn giao

~~~text
Mục tiêu và phạm vi:
- Vai trò máy:
- Ubuntu/kiến trúc/boot:
- Cài mới hay có vùng phải giữ:
- Chân trời kế hoạch:
- Điều kiện vận hành và khôi phục:

Nguồn dữ liệu:
- Dung lượng nền theo byte/GiB:
- Thiết bị và nhận diện:
- Mount/lớp lưu trữ hiện tại:
- D0, g, t, E theo từng workload:
- Nguồn đo và độ không chắc chắn:

Phương án:
- Lý do chọn ranh giới filesystem:
- Bảng ngân sách ngoài:
- Bảng ngân sách trong LVM/lớp liên quan:
- Phần trống vận hành:
- Dự trữ chưa cấp:
- Dự trù metadata/căn chỉnh/làm tròn:
- Swap/hibernation:
- Boot và mã hóa:

Mở rộng:
- Kịch bản cao:
- Cần thêm bao nhiêu:
- Nguồn cấp thêm:
- Các lớp phải xử lý:
- Điều kiện filesystem và downtime:
- Ngưỡng cảnh báo và thời gian phản ứng:

Dữ liệu và khôi phục:
- Backup ở đâu:
- Tính nhất quán ứng dụng:
- Khóa/recovery do ai quản lý:
- Bài kiểm tra restore:
- Failure domain còn chung:

Trạng thái:
- Đã kiểm tra tổng ngân sách:
- Giả định còn phải xác nhận:
- Chưa sẵn sàng triển khai ở điểm nào:
- Thay đổi đĩa đã thực hiện trong bài: không
~~~

Một kết luận phù hợp:

> Phương án đủ ngân sách theo các giả định sáu tháng và có nguồn cấp thêm ở VG cho kịch bản cao. Chưa xác nhận overhead thực, installer và chuỗi mã hóa/boot nên chưa dùng làm chỉ thị triển khai. Không có thao tác ghi phân vùng trong bài.

Kế hoạch phân vùng hoàn chỉnh phải cho người đọc thấy dữ liệu sẽ đi đâu, vì sao dung lượng đó hợp lý, điều gì xảy ra khi tăng trưởng khác dự báo và có thể khôi phục bằng cách nào. Bảng chia đĩa là kết quả của các câu hỏi đó, không thay thế chúng.
