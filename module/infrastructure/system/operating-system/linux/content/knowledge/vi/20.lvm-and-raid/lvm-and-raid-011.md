# Kết hợp LVM, RAID, mã hóa và sao lưu trong thiết kế lưu trữ

## 1. Bốn thành phần giải quyết bốn nhóm vấn đề

Một hệ thống có RAID, LVM và mã hóa vẫn có thể mất dữ liệu nếu không có bản sao phục hồi phù hợp. Ngược lại, một bản backup tốt không tự làm dịch vụ tiếp tục hoạt động khi đĩa đang chạy hỏng. Thiết kế cần kết hợp các cơ chế theo mục tiêu, không chỉ xếp nhiều lớp rồi coi đó là an toàn.

| Thành phần | Vai trò chính | Điều không tự cung cấp |
|---|---|---|
| RAID có dự phòng | Duy trì hoặc khôi phục dữ liệu trước một số lỗi thành viên theo layout | Lịch sử tệp, chống xóa nhầm, bảo vệ trước mất cả máy |
| LVM | Tổ chức dung lượng, cấp LV, hỗ trợ các chức năng theo loại LV | Dự phòng nếu LV chỉ linear; bảo mật nội dung |
| Mã hóa lưu trữ | Bảo vệ bí mật dữ liệu trong trạng thái/phạm vi đã thiết kế | Backup, quyền ứng dụng, tính sẵn sàng nếu mất khóa |
| Sao lưu | Giữ dữ liệu để phục hồi theo phiên bản/phạm vi/thời điểm | Tự động thay thế ổ hỏng hoặc luôn đáp ứng thời gian phục hồi |
| Giám sát và quy trình phục hồi | Phát hiện, phân công và kiểm chứng kết quả | Không thay các tài nguyên/bản sao còn thiếu |

Ví dụ một luồng dữ liệu:

~~~text
Ứng dụng
  → filesystem
    → LV do LVM cấp
      → thiết bị giải mã LUKS
        → RAID array
          → các thiết bị vật lý

Backup agent đọc dữ liệu của ứng dụng/filesystem
  → bảo vệ dữ liệu trong lúc truyền
    → kho backup có cơ chế mã hóa/giữ phiên bản riêng
      → miền lỗi và quyền quản trị được thiết kế riêng
~~~

Sơ đồ đặt RAID dưới một vùng LUKS và đặt LVM bên trong vùng đã giải mã. Đây chỉ là một lựa chọn, không phải thứ tự duy nhất đúng.

Sau bài này, bạn có thể xác định yêu cầu trước khi chọn stack, so sánh các cách đặt RAID/LVM/mã hóa, lập ngân sách dung lượng và recovery, đồng thời chỉ ra điều kiện còn thiếu để thiết kế có thể được vận hành và phục hồi.

Bài lấy Ubuntu làm môi trường quản trị. Phần thực hành là thiết kế, phân tích sự cố và quan sát trạng thái của môi trường thử được cấp. Không tạo array, định dạng LUKS, tạo/xóa LV, thay keyslot, sửa boot hoặc phục hồi ghi đè thiết bị trong bài tổng hợp này.

## 2. Viết yêu cầu trước khi vẽ stack

### 2.1. Bốn mục tiêu không đồng nghĩa

~~~text
Khả dụng:
  dịch vụ có tiếp tục hoạt động hoặc trở lại đúng hạn không?

Bí mật:
  người không được phép có đọc được nội dung trong các trạng thái đã nêu không?

Toàn vẹn:
  dữ liệu được đọc có đúng, nhất quán và có thể phát hiện sai hỏng theo yêu cầu không?

Khả năng phục hồi:
  có thể lấy lại dữ liệu/trạng thái cần thiết từ một mốc chấp nhận được không?
~~~

Một mirror có thể khỏe trong khi ứng dụng đã ghi dữ liệu sai lên cả hai bản. Một volume LUKS có thể còn nguyên ciphertext nhưng không truy cập được vì không còn phương thức mở khóa hợp lệ. Một kho backup mã hóa có thể có đủ dữ liệu nhưng không đạt RTO nếu tải về quá chậm.

Thiết kế cần nêu trạng thái và loại lỗi cụ thể thay vì chỉ yêu cầu “an toàn”.

### 2.2. Định nghĩa RPO và RTO bằng tình huống

**RPO** là mức mất dữ liệu theo thời gian mà nghiệp vụ chấp nhận trong tình huống phục hồi đã định. Nó liên quan tới mốc dữ liệu mới nhất thực sự có thể phục hồi, không chỉ lịch chạy job.

**RTO** là mục tiêu thời gian để khôi phục mức dịch vụ đã xác định sau sự cố. Nó có thể gồm chuẩn bị máy, truy cập khóa, tải dữ liệu, replay log, kiểm tra và đưa ứng dụng trở lại.

Ví dụ:

~~~text
RPO: không mất quá 4 giờ giao dịch đã ghi nhận.
RTO: trong 12 giờ sau khi tuyên bố sự cố,
     người dùng đọc/ghi được dịch vụ đã kiểm chứng.
~~~

Lịch “backup mỗi 4 giờ” chưa tự chứng minh RPO 4 giờ. Job có thời gian chạy, có thể lỗi và có thể tạo bản không nhất quán. Cần biết thời điểm dữ liệu được đại diện và thời điểm bản sao đã an toàn để dùng.

Một restore test chỉ đọc được một marker cũng chưa chứng minh dịch vụ đầy đủ đạt RTO.

### 2.3. Mô hình đe dọa và miền lỗi

| Tình huống cần xét | Điều phải làm rõ |
|---|---|
| Một đĩa vật lý hỏng | Layout RAID chịu gì; ai phát hiện/thay; thời gian degraded |
| Mất controller hoặc host | Backup có ở ngoài host/thiết bị chung không |
| Mất cả địa điểm | Có bản ở miền lỗi khác và có thể truy cập khóa không |
| Xóa nhầm hoặc malware | Có phiên bản chưa bị sửa/xóa và quyền đủ tách biệt không |
| Mất thiết bị đang tắt | Dữ liệu/keyfile/header/boot metadata nào còn nhìn thấy |
| Máy đang mở khóa bị chiếm quyền | Kẻ có quyền có thể đọc/sửa nội dung qua mapping không |
| Mất người giữ khóa | Có cơ chế escrow/recovery được thử không |
| Mất dịch vụ lấy khóa | Có fallback và dependency không phụ thuộc vòng không |
| Backup bị đầy hoặc hỏng | Có cảnh báo, retention và kiểm tra đọc/phục hồi không |

Hai partition cùng đĩa không là hai miền lỗi vật lý. Hai virtual disk cùng datastore cũng có thể mất cùng lúc. Hai repository khác đường dẫn nhưng cùng account có quyền xóa có thể cùng bị tác động bởi một credential lộ.

### 2.4. Khả năng hỗ trợ và năng lực vận hành

Chọn cấu trúc mà kernel, công cụ và đội vận hành có thể quan sát, thay thiết bị và phục hồi. Một stack phức tạp thêm nhiều bước dependency và nhiều metadata phải quản lý.

Cần ghi phiên bản Ubuntu/kernel, đường tích hợp initramfs, công cụ LVM/md/cryptsetup, phương pháp backup và môi trường recovery đã thử. Không lấy tài liệu upstream mới nhất làm bằng chứng tính năng có sẵn trong mọi bản Ubuntu LTS.

Các mục tiêu khác cần định lượng gồm dung lượng/tăng trưởng, IOPS/latency khi khỏe và degraded, cửa sổ bảo trì, loại filesystem, tính nhất quán ứng dụng và giới hạn nhân lực xử lý cảnh báo.

## 3. Ba sơ đồ phổ biến và cách đọc không mơ hồ

Trong các sơ đồ dưới đây, mũi tên đi từ thiết bị/lớp dưới lên lớp sử dụng nó. Chỉ nói “LVM trên mã hóa” hoặc “mã hóa trên RAID” mà không vẽ quan hệ dễ gây nhầm.

### 3.1. Phương án A — RAID trước, một LUKS, rồi LVM

~~~text
Đĩa A ─┐
       ├─ md RAID1 ─ LUKS ─ mapper đã giải mã ─ PV ─ VG
Đĩa B ─┘                                          ├─ LV app ─ ext4 ─ /srv/app
                                                  ├─ LV logs ─ ext4 ─ /srv/logs
                                                  └─ VFree
~~~

Tính chất:

- RAID quản lý các thành viên chứa ciphertext của thiết bị mã hóa phía trên.
- Một vùng LUKS bao phủ phần LVM bên trong.
- Sau một lần mở khóa vùng đó, các LV bên trong có thể sẵn sàng theo activation/mount.
- Khi vùng đóng, metadata LVM/filesystem nằm bên trong vùng mã hóa không lộ dưới dạng rõ ở thiết bị thô.
- Metadata RAID, header LUKS và các vùng nằm ngoài phạm vi LUKS vẫn có thể quan sát được theo định dạng của chúng.

Thứ tự mở:

~~~text
Có thành viên → assemble md → mở LUKS → thấy PV/VG → active LV → mount → ứng dụng
~~~

Thứ tự này giúp quản lý một vùng khóa chung, nhưng phạm vi mở cũng chung: khi mở, nhiều LV cùng nằm sau một ranh giới mã hóa. Quyền giữa các ứng dụng vẫn phải do hệ điều hành/filesystem bảo vệ.

### 3.2. Phương án B — RAID, LVM, rồi LUKS riêng từng LV

~~~text
Đĩa A ─┐
       ├─ md RAID1 ─ PV ─ VG
Đĩa B ─┘                ├─ LV app_raw ─ LUKS A ─ mapper A ─ ext4 ─ /srv/app
                        ├─ LV logs_raw ─ LUKS B ─ mapper B ─ ext4 ─ /srv/logs
                        └─ LV scratch ─ filesystem khác theo chính sách
~~~

Tính chất:

- Metadata LVM ở ngoài các vùng LUKS theo LV, nên tên/kích thước và bố cục LV có thể lộ.
- Có thể thiết kế phương thức mở khóa và vòng đời riêng cho từng LV mã hóa.
- Mỗi vùng có header/keyslot/recovery cần quản lý riêng.
- Một LV không được mã hóa trong cùng VG vẫn không tự được bảo vệ chỉ vì LV khác có LUKS.
- Thay kích thước cần đi qua đúng lớp LV, mapping mã hóa và filesystem tương ứng.

Thứ tự mở:

~~~text
Assemble md → PV/VG/LV sẵn sàng → mở LUKS trên LV cần dùng → mount → ứng dụng
~~~

Độc lập khóa không tự đồng nghĩa tách quyền quản trị. Root của hệ thống khi các vùng đã mở vẫn có khả năng truy cập theo phạm vi đặc quyền của nó.

### 3.3. Phương án C — mã hóa từng thành viên trước RAID

~~~text
Đĩa A ─ LUKS A ─ mapper A ─┐
                           ├─ md RAID1 ─ PV ─ VG ─ LV ─ filesystem ─ mount
Đĩa B ─ LUKS B ─ mapper B ─┘
~~~

Tính chất:

- RAID nhận các thiết bị đã giải mã làm thành viên.
- Cần mở đủ thành viên theo yêu cầu assembly trước khi array ở trạng thái mong muốn.
- Mỗi thiết bị vật lý có header và phương thức mở khóa riêng.
- Thiết bị thay thế phải được chuẩn bị đúng lớp trước khi tham gia rebuild.
- Vùng dữ liệu RAID nằm sau mã hóa từng thiết bị; các header LUKS vẫn ở lớp ngoài.

Mô hình có thể phù hợp một số ranh giới quản trị/thiết bị, nhưng tăng dependency và thao tác thay đĩa. Không trộn một raw disk mới vào vị trí trước đó dùng mapper đã giải mã vì “đều có cùng dung lượng”.

Nếu mất một phương thức mở khóa ở đây, từ góc nhìn RAID có thể giống một thành viên không xuất hiện, dù đĩa vật lý vẫn khỏe. Điều tra lớp khóa trước khi đánh dấu thiết bị hỏng.

### 3.4. LVM RAID là một nhánh quản lý khác

~~~text
Các PV
  → VG
    → LV kiểu raid1/raid6/raid10
      → LUKS nếu thiết kế đặt ở đây
        → filesystem
~~~

LVM RAID là loại LV có cách đặt dữ liệu/dự phòng trên PV, không phải mọi LV trong VG nhiều PV đều có RAID. Một LV linear vẫn không tự có bản sao.

LVM quản lý các thành phần RAID LV qua device-mapper và cơ chế nhân liên quan; công cụ quan sát/thay thành phần thuộc họ LVM. Xem [lvmraid(7)](https://man7.org/linux/man-pages/man7/lvmraid.7.html). Không dùng mdadm để sửa các LV nội bộ chỉ vì tên chức năng đều là RAID.

Cũng có thể đặt PV trên các thiết bị đã giải mã rồi tạo RAID LV, nhưng phải vẽ rõ từng mapping. Không chồng md RAID và LVM RAID chỉ để có thêm chữ “RAID”; mỗi lớp cần một mục tiêu, miền lỗi và quy trình quản lý đã giải thích được.

## 4. So sánh vị trí lớp theo yêu cầu

### 4.1. Bảng quyết định

| Câu hỏi | A: md → LUKS → LVM | B: md → LVM → LUKS từng LV | C: LUKS từng thiết bị → md → LVM |
|---|---|---|---|
| Phạm vi khóa thường gặp | Một vùng chung | Nhiều vùng theo LV | Theo từng thiết bị |
| LVM metadata khi vùng đóng | Bên trong LUKS | Nằm ngoài LUKS của LV | Bên trong tập thiết bị giải mã |
| Lớp cần trước khi mở LUKS | md | md và LV chứa LUKS | Thiết bị vật lý |
| Lớp cần trước khi assemble md | Thiết bị vật lý | Thiết bị vật lý | Các mapper LUKS cần thiết |
| Header/recovery phải quản lý | Một vùng mã hóa trong mô hình | Theo số LV mã hóa | Theo số thành viên mã hóa |
| Thay đĩa/rebuild | md thao tác dưới vùng LUKS chung | md thao tác dưới các LV | Chuẩn bị lớp mã hóa thành viên trước md |
| Tách mở/đóng từng workload | Cần cơ chế khác nếu chung vùng | Có thể theo LV | Không tự theo workload |

Bảng là mô hình các sơ đồ đã nêu, không bao gồm boot partition, swap, dump, cache, detached header hoặc tính năng khác chưa vẽ. Một thiết kế hoàn chỉnh phải liệt kê những vùng đó để tránh để dữ liệu nhạy cảm ra ngoài phạm vi.

### 4.2. Lớp dưới còn đọc được gì?

Mã hóa không giấu tất cả sự tồn tại của thiết bị:

- Header LUKS có metadata cần để nhận diện/mở vùng, không phải toàn bộ nội dung được giấu.
- RAID/controller có metadata quản lý riêng.
- Nếu LVM ở ngoài vùng mã hóa theo LV, cấu trúc LV có thể quan sát được.
- Boot partition hoặc EFI system partition có thể nằm ngoài vùng mã hóa tùy thiết kế.
- Kích thước, thời điểm truy cập hoặc mẫu cấp phát có thể lộ ở những mức khác nhau.
- Cho phép discard có đánh đổi về thông tin sử dụng; không bật mặc định chỉ vì có SSD.

Từ “full-disk encryption” trong một mô tả sản phẩm phải được đối chiếu với sơ đồ thực. Nêu rõ phần nào không mã hóa và lý do, thay vì dựa vào một nhãn chung.

### 4.3. Mã hóa nội dung không tự có authenticated integrity

Các chế độ mã hóa đĩa thông thường có thể bảo vệ bí mật nội dung nhưng không tự cung cấp bảo vệ toàn vẹn mật mã của mọi sector. Khả năng integrity/authenticated encryption là thiết kế riêng với metadata, công cụ và giới hạn hỗ trợ tương ứng.

Tài liệu [cryptsetup(8)](https://man7.org/linux/man-pages/man8/cryptsetup.8.html) phân biệt chế độ mã hóa thông thường và các cơ chế có integrity. Không suy ra một vùng LUKS bất kỳ sẽ phát hiện mọi sửa đổi ciphertext hoặc sửa sai dữ liệu.

RAID parity, filesystem checksum, cơ chế mã hóa có authentication và backup xác minh được giải quyết các câu hỏi khác nhau. Cần chọn đúng tầng theo loại lỗi/đối thủ trong mô hình yêu cầu.

## 5. Khởi động và quản lý khóa là một phần của thiết kế

### 5.1. Thứ tự xuất hiện phải khớp topology

Với phương án A:

~~~text
Thiết bị thành viên có mặt
  → md được assemble đúng UUID
    → nguồn LUKS xuất hiện
      → có phương thức mở khóa
        → mapper giải mã xuất hiện
          → PV/VG được nhận diện, LV được activate
            → filesystem mount
              → ứng dụng được phép chạy
~~~

Với phương án B, LV chứa LUKS phải xuất hiện trước bước mở khóa. Với C, các mapper thành viên cần có trước khi array được assemble ở trạng thái dự kiến.

Sơ đồ là dependency, không nhất thiết là các lệnh thủ công phải chạy nối tiếp trong boot. Initramfs, udev, systemd và công cụ lưu trữ có thể phối hợp, nhưng cấu hình cuối vẫn phải đáp ứng quan hệ ấy.

Không kết luận “boot sẽ hoạt động” từ việc đã mở/mount được từng lớp trong phiên đang chạy. Phiên hiện tại có công cụ, khóa và mạng mà môi trường sớm có thể chưa có.

### 5.2. Root khác volume dữ liệu mở sau-root

Root mã hóa cần mở trước khi hệ thống chính sử dụng được công cụ/tệp trong root. Đĩa dữ liệu thứ cấp có thể mở muộn hơn sau khi root và các dịch vụ cần thiết sẵn sàng.

Trên Ubuntu, đường tích hợp có thể dùng initramfs-tools, dracut hoặc cơ chế đã được sản phẩm cài đặt chọn. Không chạy cả hai trình tạo initramfs theo thói quen.

Một hướng dẫn TPM/Clevis của Ubuntu nêu rõ nó nhắm hệ thống dùng dracut và phân biệt root với secondary disks mở muộn. Xem [TPM-based LUKS decryption with Clevis](https://ubuntu.com/server/docs/how-to/security/tpm-backed-luks-decryption-with-clevis/). Đây là ví dụ về yêu cầu xác định cơ chế thực, không phải chỉ dẫn chuyển mọi máy sang Clevis.

`systemctl daemon-reload` không xây lại initramfs. Xây lại initramfs cũng không tự mở một volume trong phiên hiện tại hoặc kiểm chứng recovery key.

### 5.3. crypttab mở mapping, fstab mount filesystem

Ở phương án A, nguồn crypttab là LUKS trên md; fstab trỏ filesystem bên trong LV. Ở B, nguồn crypttab là LV chứa LUKS, còn fstab trỏ filesystem trong mapper giải mã.

| Lớp | Định danh cần ghi |
|---|---|
| Thành viên/array RAID | Serial/WWN/slot và array UUID/vai trò |
| LUKS | UUID vùng chứa, mapping name và tham chiếu phương thức mở |
| LVM | PV/VG/LV UUID, tên và kiểu LV |
| Filesystem | UUID/type và điểm gắn |
| Backup | Repository, snapshot/archive ID, thời điểm và phiên bản công cụ |

Không hoán đổi UUID giữa các lớp. Mã hóa mở được không có nghĩa filesystem đã mount; mountpoint tồn tại không có nghĩa mount đúng.

Cú pháp và cách lấy khóa phụ thuộc consumer. Systemd có triển khai crypttab riêng; một giá trị `none` không phải cam kết mỗi lần đều hỏi mật khẩu, vì còn có keyfile theo quy ước, cache hoặc token theo cấu hình. Xem [crypttab của systemd](https://www.freedesktop.org/software/systemd/man/latest/crypttab.html).

### 5.4. Tránh phụ thuộc vòng của khóa

Một ví dụ sai:

~~~text
Muốn mở volume dữ liệu
  → cần keyfile ở /srv/data/keys/data.key
  → /srv/data chỉ mount được sau khi mở chính volume ấy
  → không có bước mở đầu
~~~

Một ví dụ recovery sai khác:

~~~text
Muốn mở repository backup
  → cần mật khẩu trong password manager của máy đã mất
  → backup của password manager nằm trong repository ấy
  → không có đường lấy khóa độc lập
~~~

Khóa cần sẵn sàng trước tài nguyên mà nó mở. Phải có một đường recovery độc lập khỏi sự cố đang xét, đồng thời kiểm soát quyền truy cập.

Một keyfile lưu rõ ở vùng không mã hóa trên cùng đĩa làm thay đổi mô hình chống mất cắp. Mode 0600 bảo vệ trước một số user trên máy đang chạy, không che tệp khỏi người đọc đĩa offline có đủ khả năng.

### 5.5. Tự mở khóa cần một mô hình đe dọa cụ thể

TPM, token hoặc dịch vụ mạng có thể giúp tự động mở, nhưng phải xác định điều kiện nào cho phép lấy khóa. Tự mở khi có đúng máy không tự nghĩa có xác thực người dùng, cũng không bảo vệ mọi tình huống máy đang mở bị chiếm quyền.

Cần có:

- Một phương thức khôi phục đã thử khi cơ chế tự động không hoạt động.
- Quy trình sau thay firmware, boot state, phần cứng hoặc dịch vụ khóa.
- Danh sách người/role được dùng recovery và nơi lưu bằng chứng quản trị.
- Cách thu hồi/quay vòng phương thức cũ.
- Khả năng vào console và môi trường recovery không phụ thuộc chính volume bị khóa.

Không nhập passphrase, recovery key hoặc nội dung keyfile vào báo cáo. Sơ đồ chỉ ghi nơi quản lý và quyền, không chứa bí mật thật.

### 5.6. Header LUKS và vòng đời thông tin xác thực

Header backup giúp bảo vệ metadata/keyslot của một vùng LUKS, không chứa bản sao đầy đủ vùng dữ liệu. Nó phải được gắn với đúng volume, bảo vệ riêng và quản lý phiên bản.

Một header cũ kết hợp với passphrase hợp lệ tại thời điểm backup có thể còn cho phép giải mã vùng dữ liệu, dù passphrase ấy đã bị xóa ở header hiện tại. Vì vậy, “đã xóa keyslot hiện tại” chưa đủ để kết luận mọi đường mở cũ từ các bản sao đã hết hiệu lực. Xem [cryptsetup-luksHeaderBackup](https://man7.org/linux/man-pages/man8/cryptsetup-luksHeaderBackup.8.html).

Không khôi phục header lên một thiết bị đoán từ tên/size. Bài không tạo hoặc phục hồi header; kế hoạch chỉ ghi nơi lưu, định danh, quyền và quy trình kiểm chứng.

## 6. Snapshot nằm ở lớp nào thì giữ trạng thái của lớp đó

### 6.1. Snapshot LVM không mặc nhiên là backup độc lập

Snapshot có thể giữ một góc nhìn theo thời điểm để đọc dữ liệu hoặc quay lại trong phạm vi hỗ trợ. Nó thường còn phụ thuộc pool/VG/thiết bị hoặc dữ liệu chung với nguồn.

Mất cả array, xóa nhầm cả VG hoặc cạn metadata pool có thể ảnh hưởng đồng thời nguồn và snapshot. Snapshot cùng máy không tự đáp ứng mục tiêu mất máy, mất địa điểm hoặc kẻ tấn công có quyền quản trị storage.

Nếu dùng snapshot để backup, luồng cần tiếp tục:

~~~text
Tạo trạng thái nhất quán
  → snapshot
    → đọc snapshot bằng phương thức được hỗ trợ
      → gửi ra repository độc lập
        → xác nhận bản sao và thử restore
          → thu hồi snapshot theo kế hoạch
~~~

Snapshot chỉ là một khâu, không phải điểm kết thúc của backup.

### 6.2. Snapshot phía rõ và phía mã hóa khác nhau

Với A, LVM nằm trong mapper đã giải mã. Snapshot LV của một LV filesystem là góc nhìn block rõ ở lớp logic; các byte đó vẫn được mã hóa khi đi xuống thiết bị vật lý qua LUKS chung.

Nếu export/read snapshot rồi gửi ra nơi khác, dữ liệu có thể là plaintext trừ khi công cụ/transport/repository mã hóa riêng.

Với B, snapshot của LV chứa LUKS là snapshot của cả vùng mã hóa theo LV. Nó thường bao gồm header cùng ciphertext trong phạm vi LV. Muốn đọc tệp từ snapshot cần xử lý mapping/UUID trùng và khóa tương ứng theo quy trình riêng.

Không mount source và bản snapshot/clone có định danh trùng theo phỏng đoán. Việc một snapshot giữ ciphertext cũng không tự bảo đảm tính nhất quán ứng dụng hoặc có thể khôi phục nếu mất khóa.

### 6.3. Crash-consistent khác application-consistent

Một block snapshot nhất thời có thể tương tự trạng thái sau mất điện. Filesystem có thể replay journal, nhưng ứng dụng còn có buffer và giao dịch giữa nhiều tệp/volume.

Database có thể cần native backup, WAL/log liên quan, checkpoint hoặc cơ chế snapshot được ứng dụng hỗ trợ. Chỉ khóa truy cập người dùng hoặc gọi sync không bảo đảm mọi cấu trúc nghiệp vụ nhất quán.

Ví dụ tài liệu PostgreSQL nêu rõ hạn chế của copy filesystem thông thường khi server đang chạy và điều kiện của consistent snapshot. Xem [File System Level Backup](https://www.postgresql.org/docs/current/backup-file.html). Quy trình của database khác phải tra đúng sản phẩm/phiên bản; không lấy nguyên ví dụ một hệ làm quy tắc cho mọi ứng dụng.

Nếu data và log nằm trên nhiều LV, cần bảo đảm snapshot/copy đại diện cùng một trạng thái hợp lệ hoặc dùng cơ chế ứng dụng biết phục hồi qua các mốc ấy.

### 6.4. Snapshot và thin pool có ngân sách riêng

Thin LV có virtual size không đồng nghĩa đã có đủ physical space. Source và snapshot có thể chia sẻ block; khi dữ liệu thay đổi, pool data/metadata tăng theo cách riêng.

Các chỉ số filesystem như df không thay Data%/Meta% của thin pool. Autoextend còn cần dung lượng VG tự do, monitoring hoạt động và đủ thời gian phản ứng. Pool đầy có thể làm ghi chờ/lỗi và gây ảnh hưởng filesystem/ứng dụng.

Các điều kiện data/metadata exhaustion được mô tả trong [lvmthin(7)](https://man7.org/linux/man-pages/man7/lvmthin.7.html). Bài không tạo thin pool; thiết kế dùng LV thường khi không có lý do và năng lực quản trị rõ cho thin provisioning.

Không giữ snapshot vô hạn chỉ vì chi phí ban đầu nhỏ. Cần retention, cảnh báo, thời hạn dùng và xác nhận backup đã hoàn tất trước khi bỏ snapshot.

## 7. Thiết kế sao lưu theo điều cần phục hồi

### 7.1. Tách dữ liệu, metadata và khóa

| Nhóm | Nội dung cần xét | Vai trò |
|---|---|---|
| Dữ liệu ứng dụng | Tệp, database dump/base backup/log cần thiết | Khôi phục nội dung nghiệp vụ |
| Metadata filesystem | Ownership, mode, ACL, xattr, hard link nếu cần | Khôi phục ngữ nghĩa và quyền |
| Cấu hình storage/boot | Topology, UUID, fstab, crypttab, md/LVM config cần thiết | Dựng lại đường tới dữ liệu |
| Metadata LVM/RAID | Cấu trúc/ánh xạ và thông tin nhận diện | Hỗ trợ quản trị/phục hồi cấu trúc |
| LUKS header/keyslot | Metadata để mở vùng mã hóa tương ứng | Hỗ trợ recovery vùng mã hóa |
| Bí mật recovery | Phương thức mở LUKS, khóa/password repository, credential cần thiết | Cho phép truy cập các bản sao khi mất hệ thống chính |
| Quy trình/bằng chứng | Runbook, phiên bản, restore test, người phụ trách | Biến bản sao thành khả năng phục hồi thực |

Không đưa tất cả bí mật vào một thư mục backup mà ai đọc log cũng lấy được. Cũng không tách bí mật đến mức khi mất một người/máy thì không ai khôi phục được.

Thông tin định danh và cấu hình có thể nhạy cảm dù không phải khóa. Quyền đọc, nơi lưu và bản sao cần được xác định theo vai trò.

### 7.2. File-level backup và block-level backup

**File-level backup** đọc qua filesystem/mapping đã mở, có thể giữ nội dung và metadata mà công cụ hỗ trợ. Nó thuận lợi khi phục hồi sang stack khác hoặc chỉ lấy một phần dữ liệu. Nó không tự bao gồm cấu trúc RAID/LVM/LUKS của máy nguồn.

**Block-level backup** giữ byte của một thiết bị được chọn. Đọc ở lớp LV đã giải mã cho plaintext block image; đọc ở lớp chứa LUKS cho ciphertext và các metadata nằm trong phạm vi đó. Đọc md member riêng khác với đọc array đã assemble.

Cần ghi rõ nguồn được sao lưu:

~~~text
Sai: "backup ổ dữ liệu"
Đủ cụ thể hơn:
  "backup tệp từ filesystem /srv/app đã mount đúng UUID"
hoặc:
  "raw image của LV chứa LUKS, kèm hồ sơ kích thước và khóa recovery"
~~~

Block backup phải có trạng thái nguồn nhất quán theo phương pháp hỗ trợ, đích đủ chỗ và quy trình phục hồi đúng lớp. Không dùng dd trên một stack đang thay đổi như một công thức backup chung.

### 7.3. Mã hóa nguồn không tự mã hóa backup tệp

Backup agent đọc `/srv/app` sau khi LUKS mở nhận nội dung rõ theo quyền của nó. Khi gửi các tệp đó ra repository, sự bảo vệ LUKS của đĩa nguồn không đi cùng tự động.

Cần thiết kế:

- Mã hóa trong lúc truyền với nhận diện server phù hợp.
- Mã hóa repository theo cơ chế và khóa đã chọn.
- Quyền đọc, tạo, xóa và quản trị repository.
- Khả năng lấy khóa phục hồi khi máy nguồn mất.
- Bảo vệ cache, staging area, temp và log của backup.

Một repository mã hóa có thể vẫn bị xóa bằng credential có quyền xóa. Encryption không thay retention/immutability hoặc quyền quản trị tách biệt.

### 7.4. Độc lập bản sao cần nhiều chiều

Một mục tiêu thường dùng là nhiều bản dữ liệu, trên các hệ thống/media phù hợp, có một bản ngoài địa điểm và một bản khó bị sửa/xóa bởi chính credential của máy nguồn. Con số bản sao chỉ hữu ích khi nêu rõ miền lỗi và cách truy cập.

Ví dụ hai repository:

~~~text
Repo 1: storage khác máy, phục hồi nhanh
Repo 2: miền địa điểm/quyền riêng, có cơ chế offline hoặc retention bất biến
~~~

“Immutable” phải được kiểm tra theo quyền administrator, thời hạn giữ và sản phẩm thực. Nếu cùng credential có thể đổi retention rồi xóa mọi bản, thiết kế chưa có ranh giới như mô tả.

Kết nối một ổ USB chỉ trong cửa sổ backup có thể tạo một miền offline theo quy trình, nhưng phải xác nhận đúng thiết bị và tháo/ngắt sau job. Không coi “USB” tự là độc lập khi nó luôn gắn và writable.

### 7.5. Retention, prune và bản còn phục hồi được

Cần phân biệt:

~~~text
Job chạy thành công
  ≠ có đủ mọi dữ liệu mong muốn
  ≠ có đủ chuỗi backup/log để phục hồi mốc yêu cầu
  ≠ mọi bản cũ chưa hết retention
  ≠ khóa còn dùng được
  ≠ restore đã được thử
~~~

Retention phải bao phủ thời gian có thể phát hiện xóa/sai dữ liệu. Nếu sự cố được phát hiện sau 20 ngày nhưng mọi bản chỉ giữ 7 ngày, repository khỏe vẫn có thể không còn mốc tốt.

Prune/garbage collection là thao tác thay đổi có thể giải phóng/xóa dữ liệu lịch sử. Phân quyền và lịch chạy cần tránh việc máy nguồn bị chiếm quyền kéo theo mất mọi bản. Bài không thực hiện prune hay xóa snapshot backup.

### 7.6. Check repository khác restore

Một công cụ kiểm tra có thể xác minh cấu trúc, index hoặc dữ liệu theo tùy chọn và phạm vi. Nó chưa thử toàn bộ đường lấy khóa, tải dữ liệu, dựng quyền, khởi động database và đưa dịch vụ lên.

Ví dụ tài liệu restic phân biệt hoạt động với repository và phục hồi snapshot. Xem [Working with repositories](https://restic.readthedocs.io/en/stable/045_working_with_repos.html) và [Restoring from backup](https://restic.readthedocs.io/en/stable/050_restore.html).

Restore nên thực hiện vào đích mới, cách ly và được xác minh trước. Không khôi phục đè lên dữ liệu production chỉ để chứng minh backup đọc được.

## 8. Ca thiết kế có số liệu: máy chủ ứng dụng Ubuntu

Các dữ kiện trong ca này là giả định học tập, không phải thông số của một hệ thống được triển khai. Chúng đủ để tính và đánh giá thiết kế, nhưng quyết định cuối vẫn cần phép đo/kiểm thử.

### 8.1. Yêu cầu

~~~text
Thiết bị:
  4 đĩa vật lý, mỗi đĩa 2 TiB, miền lỗi thành viên được xác minh
  không có hot spare trong bốn đĩa này

Dữ liệu:
  dữ liệu ứng dụng hiện tại 1,4 TiB
  tăng ròng dự kiến 0,1 TiB/tháng trong 6 tháng
  log và scratch được cấp vùng riêng

Khả dụng:
  cần tiếp tục hoạt động khi bất kỳ một thành viên mất
  có thể lên lịch thay đĩa, vẫn phải đạt ngưỡng dịch vụ khi rebuild

Bí mật:
  dữ liệu chính phải được bảo vệ khi lấy thiết bị lúc máy tắt/chưa mở
  không coi root của máy đang mở là đối tượng đã bị loại khỏi quyền đọc

Phục hồi:
  RPO không quá 4 giờ
  RTO 12 giờ cho mất toàn bộ máy trong kịch bản thử đã xác định
  cần phục hồi tệp bị xóa tới mốc còn trong retention

Sao lưu:
  có repository ở máy/storage khác và bản ở miền địa điểm/quyền riêng
  khóa phục hồi không chỉ nằm trên máy nguồn
~~~

Cần tách khả dụng một lỗi đĩa với sự cố mất toàn bộ máy. RAID phục vụ mục tiêu đầu; backup/recovery phục vụ mục tiêu sau.

### 8.2. Chọn một stack để đánh giá

Một ứng viên:

~~~text
4 đĩa → md RAID10 hai bản theo cặp
        → một vùng LUKS
          → PV/VG
            ├─ LV app → ext4 → /srv/app
            ├─ LV logs → ext4 → /srv/logs
            ├─ LV scratch → ext4 → /srv/scratch
            └─ phần VG chưa cấp
~~~

Lý do xem xét:

- RAID10 theo cặp bảo đảm một lỗi thành viên theo giả định.
- Nhiều ghi nhỏ có thể là lý do kiểm thử mirror thay parity, nhưng chưa cam kết hiệu năng.
- Một LUKS chung phù hợp yêu cầu bảo vệ các LV dữ liệu trong cùng phạm vi khóa.
- LV riêng giúp lập dung lượng/vòng đời khác nhau cho app, logs và scratch.
- Backup đọc dữ liệu ứng dụng hoặc bản xuất nhất quán, gửi sang kho có bảo vệ riêng.

RAID6 bốn thành viên cũng có 4 TiB lý thuyết và chịu hai lỗi theo mô hình. Nó là phương án khác cần so workload và vận hành; không được loại chỉ vì ca chọn RAID10 làm ứng viên.

Nếu yêu cầu đổi thành “bất kỳ hai đĩa mất”, RAID10 hai bản theo cặp không tự đạt. Phải xem lại phương án thay vì chỉ viết một câu “có thể chịu hai”.

### 8.3. Capacity theo lớp

RAID10 bốn đĩa 2 TiB:

~~~text
4 × 2 / 2 = 4 TiB lý thuyết ở lớp array
~~~

Giả sử sau khi thiết kế các vùng và đọc geometry thật, phiếu capacity dành **3,9 TiB** làm ngân sách VG sử dụng cho bài tính. Đây là số đầu vào làm tròn có chủ đích, không phải công thức rằng overhead luôn bằng 0,1 TiB.

Phân bổ dự kiến:

| Phần | Ngân sách |
|---|---:|
| LV app | 2,5 TiB |
| LV logs | 0,25 TiB |
| LV scratch | 0,25 TiB |
| VG chưa cấp | 0,9 TiB |
| Tổng | 3,9 TiB |

Dữ liệu app sau sáu tháng theo mô hình tăng đều:

~~~text
1,4 + 6 × 0,1 = 2,0 TiB
~~~

So với LV app 2,5 TiB, có 0,5 TiB chênh danh nghĩa trước chi phí/chính sách filesystem. Không gọi toàn bộ 0,5 TiB là Avail thực; phải xem metadata, reserved space, số inode và nhu cầu tạm.

VFree 0,9 TiB là chỗ chưa cấp cho LV, không phải chỗ app tự ghi được. Nó còn có thể cần cho mở rộng, snapshot hoặc thay đổi kế hoạch; không phân bổ hết chỉ vì đang trống.

RAID đang còn đủ capacity không nghĩa snapshot/thin pool, inode hoặc repository backup cũng còn tài nguyên. Mỗi lớp cần chỉ số/cảnh báo riêng.

### 8.4. Ngân sách backup không lấy dung lượng RAID làm mẫu

Giả định riêng để lập một ước tính đơn giản:

~~~text
Một baseline dữ liệu app: 1,4 TiB
13 bộ thay đổi tiếp theo: mỗi bộ đóng góp 50 GiB dữ liệu mới cần giữ
Không tính nén/dedup giúp giảm thêm
Không có dữ liệu mới ngoài phạm vi giả định
~~~

Tính:

~~~text
13 × 50 GiB = 650 GiB
650 / 1024 = 0,634765625 TiB
1,4 + 0,634765625 = 2,034765625 TiB
~~~

Nếu cộng thêm ngân sách 20% của con số ước tính đó:

~~~text
2,034765625 × 1,2 = 2,44171875 TiB
~~~

Kho có 3 TiB khả dụng là một ứng viên để thử trong mô hình, không phải cam kết giữ được mọi dữ liệu của một workload bất kỳ. Số phiên bản, file thay đổi/xóa, log database, metadata repository, thao tác prune/repack và tăng trưởng thực có thể khác.

Không dùng tỷ lệ dedup của dữ liệu cũ để bảo đảm tương lai. Backup raw ciphertext hoặc tệp đã nén/mã hóa có thể có đặc tính nén/dedup khác backup tệp rõ. Cần đo bằng dữ liệu đại diện và giữ biên theo chính sách repository.

### 8.5. Kiểm tra RPO theo mốc bản sao hoàn tất

Giả sử ứng dụng tạo một mốc nhất quán ở đầu job, job chạy mỗi 3 giờ và mất tối đa 20 phút để bản ấy hoàn tất ở repository đang xét:

~~~text
00:00 mốc A  → 00:20 A hoàn tất
03:00 mốc B  → 03:20 B hoàn tất
06:00 mốc C  → 06:20 C hoàn tất
~~~

Ngay trước 03:20, mốc mới nhất phục hồi được vẫn có thể là A từ 00:00. Tuổi dữ liệu khoảng 3 giờ 20 phút, nhỏ hơn RPO 4 giờ trong giả định không có job lỗi và mốc ứng dụng hợp lệ.

Nếu B thất bại và chỉ C hoàn tất lúc 06:20, có khoảng thời gian tuổi bản tốt vượt 4 giờ. Lịch chạy đều không giữ RPO khi các lần chạy lỗi.

Cần cảnh báo tuổi của mốc phục hồi tốt theo từng repository và có người/quy trình xử lý trước khi vượt ngưỡng. Ví dụ cảnh báo 3 giờ 30 phút để còn khoảng phản ứng là một thiết kế cần kiểm thử; nó không tự khắc phục thất bại trong 30 phút.

Nếu repo ngoài địa điểm nhận dữ liệu trễ hơn repo gần, phải tính RPO cho tình huống mất địa điểm theo bản ở ngoài địa điểm. Không dùng trạng thái job local để chứng nhận bản remote đã an toàn.

### 8.6. RTO gồm cả lấy khóa và kiểm tra dịch vụ

Giả sử restore test đo được 80 MiB/s hữu hiệu khi phục hồi 1,4 TiB app từ kho được chọn:

~~~text
1,4 × 1.048.576 MiB / 80 MiB/giây
  = 18.350,08 giây
  ≈ 5,10 giờ
~~~

Đây là tốc độ hữu hiệu đã giả định, không chỉ băng thông đường mạng quảng cáo.

Một ngân sách kịch bản:

| Giai đoạn | Thời gian giả định |
|---|---:|
| Chuẩn bị máy và stack đích | 1 giờ |
| Lấy quyền/khóa và truy cập backup | 0,25 giờ |
| Restore dữ liệu app | 5,10 giờ |
| Phục hồi trạng thái ứng dụng/log | 1 giờ |
| Kiểm tra và đưa dịch vụ trở lại | 0,75 giờ |
| Tổng mô hình tuần tự | 8,10 giờ |

8,10 giờ thấp hơn mục tiêu 12 giờ, còn khoảng 3,90 giờ trước khi chạm ngân sách. Kết luận chỉ phù hợp kịch bản có nguồn lực, dữ liệu và đo lường đã nêu. Phải tính lại khi dataset tăng, key service không sẵn, storage đích chậm hoặc nhân lực chờ ngoài giờ.

Tốc độ restore ở trạng thái RAID đích đang rebuild có thể khác. Nếu recovery phải thực hiện trong trạng thái đó, thử và tính theo trạng thái ấy.

## 9. Runbook phục hồi theo loại sự cố

### 9.1. Một thành viên RAID mất

Mục tiêu là khôi phục dự phòng mà không chọn nhầm thiết bị hoặc phá lớp trên:

~~~text
Xác nhận cảnh báo và trạng thái array
  → đối chiếu UUID/vai trò/serial/slot
    → xem dữ liệu/backup gần nhất và lỗi khác
      → thay theo quy trình đúng lớp
        → theo dõi recovery và tải dịch vụ
          → kiểm chứng array cùng dữ liệu/ứng dụng theo phạm vi
~~~

Ở A/B, RAID được quản lý dưới vùng LUKS/LV theo sơ đồ. Ở C, một thành viên mới có lớp mã hóa trước RAID; thao tác chuẩn bị và nguồn member khác.

Không rút đĩa dựa vào thứ tự `sdX` hoặc dấu gạch dưới trong một output rút gọn. Không dùng force assemble khi chỉ chưa thấy mapper khóa.

### 9.2. Xóa nhầm hoặc dữ liệu ứng dụng sai

Array healthy không giúp quay lại trạng thái cũ. Cần xác định mốc tốt trước sự cố, bản sao/chuỗi log liên quan và phạm vi dữ liệu phải phục hồi.

Trình tự ưu tiên:

1. Hạn chế thay đổi tiếp theo nếu cần bảo vệ bằng chứng và nhất quán.
2. Chọn đúng repository, host, dataset và snapshot/archive ID.
3. Restore vào đích mới cách ly.
4. Kiểm tra nội dung, metadata và ứng dụng.
5. Chuyển dữ liệu đã kiểm chứng theo kế hoạch tránh ghi đè nhầm.
6. Ghi mốc mất dữ liệu thực và thời gian khôi phục.

Không chọn `latest` theo thói quen khi snapshot mới nhất đã chứa lỗi. Không đồng bộ nguồn bị xóa lên mọi bản đích rồi gọi đó là phục hồi.

### 9.3. Mất toàn bộ máy hoặc địa điểm

Cần khôi phục được khi không có file cấu hình/key cache của máy cũ:

~~~text
Có quyền lấy tài liệu/khóa độc lập
  → chuẩn bị phần cứng/VM và công cụ phù hợp
    → dựng stack đích hoặc chọn stack mới được hỗ trợ
      → truy cập repository bằng bí mật recovery
        → restore dữ liệu và metadata
          → phục hồi dịch vụ, boot và quyền
            → kiểm tra RPO/RTO thực
~~~

File-level backup có thể khôi phục lên một stack khác nếu công cụ/ứng dụng và yêu cầu cho phép. Không bắt buộc tái tạo mọi UUID cũ để đọc được tệp từ repository.

Raw ciphertext image có yêu cầu khác: cần đủ cấu trúc và khóa của vùng mã hóa tương ứng. Backup image của một member md không được hiểu như image filesystem hoàn chỉnh mà mount thẳng.

### 9.4. Mất phương thức mở LUKS

Cần phân biệt:

| Tình huống | Câu hỏi |
|---|---|
| Token/TPM tự mở không hoạt động | Có passphrase/recovery được thử và đúng volume không? |
| Header hỏng nhưng còn bản bảo vệ | Bản header đúng định danh/phiên bản và còn phương thức mở hợp lệ không? |
| Không còn phương thức mở volume nguồn | Có backup dữ liệu rõ được mã hóa riêng bằng khóa repository độc lập không? |
| Chỉ còn ciphertext source/backup | Có khóa và metadata cần thiết không? |
| Khóa repository cũng chỉ ở máy mất | Đường escrow độc lập còn dùng được không? |

Không phải mọi trường hợp đều cần đọc lại volume nguồn để phục hồi nghiệp vụ. Một file-level repository độc lập có thể đủ cho mục tiêu nếu dữ liệu/metadata cần thiết có trong đó và khóa repository lấy được. Ngược lại, còn mọi đĩa ciphertext mà không có khóa hợp lệ không tự tạo được khả năng đọc.

Bài không hướng dẫn thử sửa header hoặc keyslot trên nguồn. Khi không xác định được, giữ bản sao và chuyển sang quy trình recovery đúng phạm vi.

### 9.5. Máy đang mở bị chiếm quyền

Mã hóa at rest không chặn một tiến trình có đủ quyền đọc dữ liệu qua filesystem đang mở. Kẻ có quyền phù hợp cũng có thể sửa dữ liệu và tìm credential backup trên máy.

Thiết kế cần giới hạn quyền của backup client, cách xóa/prune, vùng staging và khả năng khôi phục qua bản không bị cùng credential sửa. Không tuyên bố một repository mã hóa luôn chống ransomware nếu credential của máy nguồn vẫn xóa được repository.

Khôi phục cần thực hiện từ môi trường được tin cậy trở lại, không chỉ mount backup vào máy còn bị kiểm soát.

## 10. Giám sát và thay đổi theo toàn stack

### 10.1. Mỗi lớp có chỉ số riêng

| Lớp | Chỉ số/sự kiện cần theo dõi |
|---|---|
| Thiết bị/controller | Lỗi I/O, kết nối, sức khỏe và ánh xạ vật lý |
| RAID | Degraded, failed/spare/in-sync, recovery/resync, consistency theo khả năng |
| LUKS/khóa | Mapping không xuất hiện, mở lỗi, recovery method được kiểm chứng, thay đổi khóa |
| VG/LV | VFree, loại LV, missing PV, trạng thái và dependency |
| Thin/snapshot nếu dùng | Data%, Meta%, snapshot growth, autoextend và dung lượng còn để mở rộng |
| Filesystem | Available block, inode, lỗi/quota và trạng thái mount |
| Backup | Mốc dữ liệu tốt mới nhất, lỗi/partial, retention, repository capacity và kiểm tra đọc |
| Recovery | Tuổi lần restore test, thời gian thực, dữ liệu/khóa/ứng dụng chưa thử |

Một dashboard chỉ có `df` không phát hiện hết rủi ro. Một email job “success” cũng chưa thể thay chỉ số tuổi của mốc dữ liệu phục hồi được ở đúng repository.

### 10.2. Mở rộng hoặc thu nhỏ phải đi qua đúng lớp

Với A, mở rộng có thể đi qua RAID, mapping mã hóa, PV/LV và filesystem theo thiết kế cụ thể. Với B, phần LUKS nằm trên LV cần xử lý ở vị trí khác. Thứ tự shrink không phải đảo đơn giản mọi lệnh grow; nó còn phụ thuộc hỗ trợ filesystem và topology.

Bài không cung cấp lệnh resize một stack thật. Phiếu thay đổi phải ghi kích thước/đơn vị ở từng lớp, backup, điểm dừng và cách xác minh. Không thu nhỏ thiết bị chứa trước khi mọi cấu trúc phía trên đã được xử lý phù hợp.

### 10.3. Thay đổi khóa và thay đổi capacity nên tách

Thay firmware, cơ chế auto-unlock, keyslot, filesystem feature, RAID layout và kích thước trong cùng một lần bảo trì làm khó xác định nguyên nhân khi boot lỗi.

Tách các thay đổi khi có thể, ghi baseline và thử từng mục tiêu. Quy trình rollback phải dựa trên trạng thái đã biết và bản sao đúng thời điểm, không chỉ một danh sách lệnh ngược.

### 10.4. Sơ đồ phải theo kịp hệ thống thật

Tài liệu cần cập nhật sau khi đổi LV, thêm PV, thay đĩa, xoay khóa, đổi repository hoặc phục hồi sang máy khác. Một sơ đồ rất đẹp nhưng trỏ UUID hoặc nơi lấy khóa cũ có thể làm recovery chậm hoặc sai nguồn.

Bản tài liệu nên truy cập được từ môi trường recovery, có quyền phù hợp và không chứa bí mật trực tiếp. Lưu “khóa ở nơi quản lý X, role Y được yêu cầu theo quy trình Z”, không chép mật khẩu vào sơ đồ.

## 11. Thực hành thiết kế và kiểm chứng có phạm vi

### 11.1. Phần bắt buộc — lập hồ sơ từ ca học tập

Không cần thiết bị thật. Dùng ca ở phần 8 và nộp:

1. Sơ đồ từ đĩa vật lý tới ứng dụng, ghi rõ vị trí LUKS và LVM.
2. Bảng capacity trước/sau từng lớp, phân biệt số lý thuyết với ngân sách được cấp.
3. Danh sách định danh cần ghi, nơi giữ metadata và nơi quản lý khóa.
4. Sơ đồ backup: nguồn ở lớp nào, đường truyền, repository và miền lỗi.
5. Hai runbook: mất một thành viên và mất toàn bộ máy.
6. Phép tính RPO/RTO cùng các giả định và ngưỡng cảnh báo.
7. Danh sách dữ kiện còn cần kiểm thử trước production.

Sản phẩm phải nói rõ backup tệp có được mã hóa ở repository hay không, ai có quyền xóa và cách lấy khóa nếu máy nguồn không còn. Không đưa khóa hoặc mật khẩu thật vào hồ sơ.

### 11.2. Nhánh quan sát trên VM được cấp

Chỉ làm khi người chuẩn bị cung cấp đúng stack thử, UUID, tên mapping, VG/LV và điểm gắn. Nếu không có, giữ ở phần thiết kế; không tự tạo stack.

Các lệnh đọc định vị:

~~~bash
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
cat /proc/mdstat
findmnt --target /srv/app -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --mountpoint /srv/app -o SOURCE,TARGET,FSTYPE,OPTIONS
~~~

Đường dẫn `/srv/app` phải được thay nếu fixture dùng điểm khác. `--target` có thể trả filesystem bao chứa khi mount mong đợi không có; `--mountpoint` hỏi đúng điểm gắn.

Tùy đúng implementation đã được cấp, xem các đối tượng được chỉ định:

~~~text
mdadm --detail ARRAY_DA_XAC_MINH
cryptsetup status TEN_MAPPING_DA_XAC_MINH
pvs với các cột pv_name,pv_uuid,vg_name,pv_size,pv_free
vgs với các cột vg_name,vg_uuid,vg_size,vg_free
lvs -a với các cột vg_name,lv_name,lv_path,lv_size,segtype,devices
~~~

Đây là danh sách cấu trúc quan sát, không phải lệnh chứa placeholder để chạy nguyên văn. Dùng quyền phù hợp và phạm vi do người chuẩn bị cho phép. `cryptsetup status` báo trạng thái mapping, không in khóa; xem [cryptsetup-status(8)](https://man7.org/linux/man-pages/man8/cryptsetup-status.8.html).

Đối chiếu câu hỏi:

- Array có đúng level, thành viên và trạng thái dự kiến không?
- Nguồn LUKS là md hay LV hay từng thiết bị?
- PV xuất hiện trước hay sau mapper giải mã?
- LV là linear hay RAID/thin theo cấu hình?
- Filesystem UUID nào đang gắn tại điểm ứng dụng?
- Backup agent đọc từ lớp nào và có kiểm tra source mount trước job không?

Không chạy create, format, fail, assemble, repair, resize, keyslot mutation hoặc sửa crypttab/fstab để làm output giống sơ đồ. Nếu khác dự kiến, ghi sự khác biệt và dừng thay đổi.

### 11.3. Nhánh restore mẫu — điều kiện repository

Nhánh này chỉ chứng minh một luồng file-level restore nhỏ; không dựng lại RAID/boot và không cần truy cập dữ liệu nguồn production.

Người chuẩn bị cung cấp:

~~~text
Một repository restic thử đã được khởi tạo và mã hóa
Địa chỉ/đường dẫn repository đã được xác minh
Quyền được phép đọc snapshot và restore theo cơ chế repository
Mật khẩu/khóa repository lấy qua kênh riêng, không nằm trong bài
Một snapshot ID đầy đủ được chỉ định
Trong snapshot có thư mục /srv/storage-design-fixture gồm đúng:
  LAB-MARKER.txt
  payload.txt
Hai tệp đều nhỏ, tổng không quá 1 MiB, không có symlink
Một manifest SHA-256 bên ngoài từ dữ liệu mẫu gốc được người chuẩn bị cấp
Một thư mục cha cục bộ cho đích restore, ngoài repository và nguồn
User thường có quyền tạo đích, đủ chỗ và có công cụ restic phù hợp
~~~

Công cụ cần hỗ trợ cú pháp restore một subfolder như trong tài liệu phiên bản đang dùng. Không tự sửa repository production, không init lại kho, không prune và không mở rộng quyền để làm bài.

Nếu chỉ có backup ciphertext của LV/LUKS, đó không phải fixture file-level restic này. Không mount raw image hoặc thử LUKS key từ hướng dẫn của nhánh khác.

### 11.4. Xác minh repository và snapshot trước khi nhập bí mật

Gán thông tin đã được cấp; các dòng dưới chứa placeholder:

~~~bash
lab_repo='REPOSITORY_THU_DA_DUOC_CAP'
snapshot_id='SNAPSHOT_ID_DAY_DU_DA_DUOC_CAP'
restore_parent='/THU_MUC_CHA_CUC_BO_DA_XAC_MINH'
expected_manifest='/DUONG_DAN_MANIFEST_MAU_DUOC_CAP'
~~~

Trước khi kết nối, xác nhận repository là đúng nơi được phép; với remote repository, dùng cơ chế nhận diện máy chủ/transport đã được môi trường chuẩn bị. Không bỏ kiểm tra máy chủ để gửi credential tới một endpoint chưa biết.

Kiểm tra:

~~~bash
restic version
restic restore --help
findmnt --target "$restore_parent" -o SOURCE,TARGET,FSTYPE,OPTIONS
df -h -- "$restore_parent"
restic -r "$lab_repo" snapshots
restic -r "$lab_repo" ls "$snapshot_id"
~~~

Nhập mật khẩu repository khi công cụ yêu cầu qua cơ chế được phê duyệt. Không truyền bí mật trong command line, không bật shell tracing và không in biến môi trường chứa credential.

Đối chiếu snapshot ID, host/path và hai tên tệp. Nếu sai snapshot, không có subfolder dự kiến hoặc tài khoản chỉ tới kho khác, dừng. Danh sách snapshot không tự chứng minh nội dung đọc được; bước restore còn cần thiết.

Tài liệu [Backing up của restic](https://restic.readthedocs.io/en/stable/040_backup.html) dùng từ snapshot cho phiên bản dữ liệu trong repository. Nó khác snapshot LV sống trong cùng VG; không đánh đồng hai khái niệm chỉ vì cùng tên.

### 11.5. Restore vào thư mục mới

Chỉ tiếp tục khi restore_parent là thư mục thử cục bộ đã xác minh, ngoài source và repository:

~~~bash
restore_dir=$(mktemp -d -- "$restore_parent/storage-restore.XXXXXX")
printf '%s\n' "$restore_dir"
ls -ld -- "$restore_dir"
~~~

Thư mục phải mới, rỗng và là đích do lab sở hữu. Không thay bằng `/srv/app`, root hoặc một cây có dữ liệu sẵn.

Khôi phục subfolder đã biết:

~~~bash
restore_start=$(date +%s)
restic -r "$lab_repo" restore "$snapshot_id:/srv/storage-design-fixture" --target "$restore_dir"
restore_rc=$?
restore_end=$(date +%s)
printf 'restore_exit=%s elapsed_seconds=%s\n' "$restore_rc" "$((restore_end - restore_start))"
~~~

Cần mã 0 và không có lỗi đọc/khôi phục. Nếu lỗi, giữ nguyên thông báo và trạng thái đích; không báo thành công vì một tệp đã xuất hiện. Không đổi snapshot hoặc mật khẩu liên tục để thử mù.

Đích mới giúp tránh overwrite dữ liệu đang dùng. Cú pháp subfolder làm hai tệp nằm ngay trong restore_dir theo fixture. Nếu phiên bản công cụ/đường snapshot khác, dừng để đọc hướng dẫn thay vì chạy restore tổng thể sang đích chưa đủ chỗ.

### 11.6. Kiểm chứng nội dung và giới hạn kết luận

Manifest ngoài gồm đúng hai tên tương đối `LAB-MARKER.txt` và `payload.txt` cùng hash từ dữ liệu gốc. Đọc danh sách/metadata và kiểm checksum:

~~~bash
ls -la -- "$restore_dir"
stat -c '%n %F %s %a %u:%g' -- "$restore_dir/LAB-MARKER.txt" "$restore_dir/payload.txt"
(
  cd "$restore_dir" || exit 1
  sha256sum -c "$expected_manifest"
)
cat -- "$restore_dir/LAB-MARKER.txt"
~~~

Đối chiếu hai tệp thường, kích thước phù hợp, hash OK và marker đúng nội dung được cấp. Không tạo một manifest mới từ dữ liệu vừa restore rồi dùng nó để chứng minh khớp nguồn.

Kết luận được phép:

> Repository thử đã mở bằng phương thức recovery được cấp; đúng snapshot/subfolder khôi phục được vào đích mới và hai tệp mẫu khớp manifest.

Chưa chứng minh:

- Tất cả dữ liệu production có trong backup.
- ACL/xattr/ownership đặc quyền của một hệ thống thật đã được tái lập.
- Database có thể khởi chạy nhất quán.
- Boot, RAID rebuild hoặc LUKS source recovery đã được thử.
- Tốc độ của hai tệp nhỏ đại diện RTO cho hàng TiB.

Phép restore này không cần khóa LUKS của máy nguồn nếu repository file-level và khóa repository đã độc lập đúng như điều kiện. Điều đó minh họa ranh giới recovery, không chứng minh mọi thiết kế repository đều có tính độc lập ấy.

### 11.7. Thu hồi đúng phạm vi

Giữ báo cáo và kết quả theo quy trình lớp học. Nếu cần xóa dữ liệu mẫu, đối chiếu restore_dir đúng đường dẫn vừa tạo và xác nhận bên trong chỉ có hai tệp dự kiến:

~~~bash
printf '%s\n' "$restore_dir"
ls -la -- "$restore_dir"
rm -- "$restore_dir/LAB-MARKER.txt" "$restore_dir/payload.txt"
rmdir -- "$restore_dir"
~~~

Nếu rmdir báo còn nội dung, dừng xem trạng thái; không dùng xóa đệ quy. Không xóa repository, snapshot, manifest được cấp hoặc credential của môi trường.

Các lệnh restic có thể cần cơ chế lock/credential theo repository, nhưng bài không thay retention, format, khóa hoặc dữ liệu nguồn. Không báo restore PASS nếu bỏ qua lỗi để chuyển sang cleanup.

### 11.8. Diễn tập bàn khi không có repository

Dùng ca mất toàn bộ máy ở phần 8. Giả sử lần lượt:

1. Máy nguồn không còn; tài liệu và credential ở nơi nào?
2. Repo gần mất; bản ngoài địa điểm mới nhất là mốc nào?
3. Người giữ khóa chính không có mặt; role nào dùng recovery?
4. Mất một đĩa khi restore chưa xong; throughput nào áp dụng?
5. Database khởi động nhưng truy vấn kiểm chứng sai; có cho dịch vụ lên không?

Mỗi bước ghi “đã có bằng chứng”, “giả định” hoặc “chưa đủ”. Diễn tập bàn phát hiện dependency thiếu, nhưng không được ghi thành phép restore thực đã PASS.

## 12. Bài tập tự luyện

Các ca sau độc lập. Không thực hiện thay đổi trên máy thật từ dữ kiện trong đề.

### Bài 1 — Vai trò của bốn thành phần

Một máy có RAID1, LV linear, LUKS và snapshot trong cùng VG. Người quản trị nói không cần backup vì đã có bốn lớp bảo vệ.

Với các tình huống xóa nhầm, mất cả máy, mất khóa và một đĩa hỏng, chỉ ra cơ chế nào có thể giúp và phần nào chưa được bảo đảm.

### Bài 2 — Đọc thứ tự stack

Viết thứ tự xuất hiện để ứng dụng dùng dữ liệu cho:

~~~text
Đĩa → md → LUKS → PV/VG → LV → filesystem
Đĩa → md → PV/VG → LV → LUKS → filesystem
~~~

Nguồn crypttab ở mỗi mô hình thuộc lớp nào? UUID nào dùng cho dòng mount filesystem?

### Bài 3 — Metadata nào còn lộ?

So sánh phương án A và B trong bài khi các vùng LUKS đều đóng. Ở phương án nào metadata LVM của mô hình nằm bên trong vùng mã hóa? Có được kết luận mọi metadata máy đều bị giấu không?

### Bài 4 — Key dependency vòng

Khóa mở volume dữ liệu chỉ nằm trong filesystem của chính volume ấy. Mật khẩu backup repository chỉ nằm trong password manager trên máy nguồn, còn bản backup password manager ở repository đó.

Vẽ hai vòng phụ thuộc và nêu nguyên tắc sửa thiết kế, không cung cấp bí mật cụ thể.

### Bài 5 — Backup tệp và mã hóa nguồn

Backup agent chạy khi LUKS đã mở, đọc `/srv/app` và gửi file sang server không có mã hóa repository. Người học cho rằng backup vẫn tự mã hóa vì đĩa nguồn dùng LUKS.

Giải thích dữ liệu được agent nhận ở lớp nào, còn phải thiết kế những lớp bảo vệ nào.

### Bài 6 — Snapshot và nhất quán ứng dụng

Database đang chạy, data và transaction log nằm trên hai LV. Hai snapshot được tạo khác thời điểm rồi copy ra backup.

Vì sao mỗi snapshot đọc được vẫn chưa chứng minh database có thể phục hồi đúng? Cần xác minh điều gì theo tài liệu ứng dụng?

### Bài 7 — Capacity và biên

Trong ca phần 8, ngân sách VG 3,9 TiB được chia app 2,5; logs 0,25; scratch 0,25.

1. VFree còn bao nhiêu?
2. App 1,4 TiB tăng 0,1 TiB/tháng trong sáu tháng thành bao nhiêu?
3. Chênh danh nghĩa với LV app là bao nhiêu?
4. Vì sao không gọi toàn bộ chênh ấy là Avail thực hoặc dùng ngay VFree để ghi?

### Bài 8 — RPO và job lỗi

Job tạo mốc nhất quán mỗi ba giờ, bản sao hoàn tất sau tối đa 20 phút. Mốc 00:00 hoàn tất 00:20; job 03:00 thất bại; mốc 06:00 hoàn tất 06:20.

Ngay trước 06:20, mốc phục hồi mới nhất còn từ thời điểm nào trong giả định? RPO 4 giờ có bị vượt trong khoảng đó không? Chỉ theo dõi scheduler đã chạy có đủ không?

### Bài 9 — RTO theo dữ liệu tăng

Giữ tốc độ restore 80 MiB/s và các thời gian ngoài truyền dữ liệu của ca phần 8. Giả sử app đã tăng thành 2 TiB.

Tính thời gian truyền lý tưởng theo tốc độ hữu hiệu được giả định, rồi cộng 1 + 0,25 + 1 + 0,75 giờ cho các bước khác. Có còn dưới 12 giờ theo mô hình không? Kết luận nào vẫn cần thử thật?

### Bài 10 — Backup metadata và nội dung

Có vgcfgbackup, md inventory và header backup LUKS, nhưng không có bản sao nội dung app. Các đĩa dữ liệu bị ghi đè.

Những tệp metadata có tự phục hồi mọi nội dung không? Header backup cũ còn liên quan gì tới một passphrase đã bị thu hồi trên nguồn hiện tại?

### Bài 11 — Phạm vi snapshot

Ở A, snapshot một LV ext4 bên trong LUKS chung rồi đọc tệp qua mapper mở. Ở B, snapshot LV chứa LUKS.

Hai snapshot đại diện lớp nào? Nếu export ra nơi khác, cần hỏi gì về plaintext/ciphertext và khóa phục hồi?

### Bài 12 — RAID10 và backup độc lập

Bốn đĩa chia hai cặp mirror A1/A2, B1/B2. Chọn RAID10 cho mục tiêu bất kỳ một đĩa mất. Sau đó yêu cầu đổi thành bất kỳ hai đĩa mất và backup repo lại đặt ở một LV khác trong cùng VG/array.

Nêu hai vấn đề độc lập cần sửa trong thiết kế. Backup mã hóa có tự tạo miền lỗi mới không?

### Bài 13 — Mất source key nhưng còn repo file-level

Không còn phương thức mở LUKS nguồn, nhưng repository file-level độc lập có đủ dữ liệu/metadata ứng dụng và khóa repo lấy được từ escrow đã thử.

Có bắt buộc giải mã lại volume nguồn để phục hồi ứng dụng lên một stack mới không? Điều kiện nào cần kiểm chứng trước khi nói đạt RPO/RTO?

### Bài 14 — Restore mẫu và kết luận quá mức

Khôi phục hai tệp mẫu restic vào thư mục mới, checksum khớp. Người học báo toàn hệ thống đã đạt RTO 12 giờ và mọi database phục hồi được.

Viết kết luận đúng phạm vi. Nêu ít nhất bốn phép thử/điều kiện chưa được chứng minh và điều không được làm khi cleanup.

## 13. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

RAID1 có thể duy trì dữ liệu trước một lỗi thành viên theo giả định đồng bộ/không có lỗi khác. LVM linear cấp dung lượng, không thêm redundancy. LUKS bảo vệ bí mật trong trạng thái chưa mở theo mô hình, nhưng mất mọi phương thức mở có thể làm dữ liệu không truy cập được.

Snapshot có thể hỗ trợ một số tình huống quay lại nếu còn hợp lệ, nhưng cùng VG/thiết bị nên không độc lập trước mất cả máy. Xóa nhầm hoặc dữ liệu sai cần mốc tốt; mất máy cần bản ngoài miền lỗi; mất khóa cần đường recovery/backup phù hợp. Bốn lớp chưa thay backup.

### Bài 2

Mô hình đầu cần md trước LUKS, mapper mở trước PV/VG/LV, rồi filesystem/mount và ứng dụng. Nguồn crypttab là vùng LUKS trên md.

Mô hình thứ hai cần md rồi PV/VG/LV chứa LUKS trước khi mở mapping, sau đó filesystem/mount. Nguồn crypttab là LV chứa vùng mã hóa.

Fstab dùng UUID của filesystem trong lớp giải mã hoặc đường thiết bị chứa đúng filesystem. PV/VG/array/LUKS UUID không đổi vai với filesystem UUID.

### Bài 3

Ở A, metadata LVM trong mô hình nằm bên trong một LUKS chung. Ở B, nó ở ngoài các vùng LUKS theo LV nên có thể quan sát khi các vùng ấy đóng.

Không được suy ra mọi metadata máy bị giấu: RAID metadata, LUKS header, boot/EFI hoặc vùng ngoài phạm vi vẫn cần xét. Luôn nêu rõ phạm vi mã hóa.

### Bài 4

Vòng một: đọc keyfile → cần mount dữ liệu → cần mở volume → cần keyfile.

Vòng hai: mở repo → cần password manager → cần phục hồi password manager từ repo → cần mở repo.

Cần nguồn khóa/recovery có thể truy cập độc lập trước tài nguyên bị khóa và trong sự cố đã xét, với quyền và quản lý phù hợp. Không chuyển mọi bí mật sang một chỗ công khai hoặc cùng đĩa không mã hóa chỉ để phá vòng.

### Bài 5

Agent đọc nội dung rõ qua filesystem đã mở. LUKS bảo vệ đường tới đĩa nguồn, không tự bọc các tệp sau khi agent đọc.

Cần bảo vệ transport/nhận diện server, mã hóa repository, quản lý khóa, quyền đọc/xóa, staging/temp/log và khả năng lấy khóa khi nguồn mất. Encryption của repo cũng không ngăn credential có quyền xóa phá hủy kho.

### Bài 6

Hai snapshot có thể không cùng một trạng thái ứng dụng hợp lệ; buffer/giao dịch có thể trải trên data và log. Đọc được từng filesystem chưa chứng minh database phục hồi được.

Cần quy trình backup/snapshot được ứng dụng hỗ trợ, phạm vi data/log đầy đủ, mốc phối hợp và thử restore/replay. Không dùng sync hoặc khóa kết nối như thay thế chung cho hướng dẫn của database.

### Bài 7

~~~text
VFree = 3,9 - 2,5 - 0,25 - 0,25 = 0,9 TiB
App sau sáu tháng = 1,4 + 6 × 0,1 = 2,0 TiB
Chênh danh nghĩa = 2,5 - 2,0 = 0,5 TiB
~~~

Chênh này chưa trừ chi phí/chính sách filesystem và nhu cầu tạm. VFree nằm ngoài LV, chưa là tài nguyên filesystem app có thể ghi. Cần cấp/mở rộng đúng lớp nếu có kế hoạch sử dụng.

### Bài 8

Ngay trước 06:20, nếu không có bản tốt khác, mốc mới nhất vẫn là 00:00, tuổi gần 6 giờ 20 phút. Có khoảng thời gian vượt RPO 4 giờ.

Phải theo dõi mốc phục hồi tốt và hoàn tất thực ở đúng repository, lỗi/partial/nhất quán cùng phản ứng vận hành. Scheduler chạy không phải bằng chứng dữ liệu đã được bảo vệ.

### Bài 9

~~~text
2 TiB = 2 × 1.048.576 MiB = 2.097.152 MiB
2.097.152 / 80 = 26.214,4 giây
26.214,4 / 3600 ≈ 7,28 giờ
Các bước khác = 3 giờ
Tổng ≈ 10,28 giờ
~~~

Theo mô hình còn dưới 12 giờ khoảng 1,72 giờ. Cần thử tốc độ hữu hiệu, truy cập khóa, provisioning, database replay, validation và trạng thái lỗi thực. Dữ liệu tăng còn làm giảm biên; không coi kết quả phép chia là SLA đã chứng minh.

### Bài 10

Không. Metadata mô tả cấu trúc/đường truy cập, không chứa mọi byte ứng dụng đã bị ghi đè. Vgcfgbackup không phải backup dữ liệu LV; header LUKS cũng không là bản sao vùng dữ liệu.

Header cũ kết hợp với passphrase hợp lệ khi nó được tạo có thể còn cho phép giải mã ciphertext tương ứng. Phải quản lý vòng đời và bảo vệ bản header, không chỉ keyslot ở nguồn hiện tại.

### Bài 11

Ở A, LV snapshot là lớp logical block rõ nhìn từ phía trên LUKS, dù byte trên thiết bị vật lý vẫn đi qua mã hóa chung. Export tệp qua mapping mở nhận plaintext.

Ở B, snapshot LV chứa header/ciphertext của vùng LUKS theo phạm vi LV. Cần khóa/metadata và xử lý mapping/định danh khi đọc. Cả hai cần cơ chế bảo vệ bản sao ở nơi đích và quy trình nhất quán ứng dụng; nhãn snapshot không tự giải quyết các mục tiêu đó.

### Bài 12

RAID10 hai bản theo cặp không bảo đảm bất kỳ hai lỗi: mất cả A1/A2 làm thiếu bản của nhóm A. Yêu cầu chịu lỗi cần xem lại level/layout hoặc nguồn lực.

Repository trong cùng array/VG không độc lập trước mất toàn bộ array/máy hay thao tác xóa chung. Mã hóa repo không tạo thiết bị/miền lỗi vật lý mới và không tự tách quyền xóa. Cần bản ở miền lỗi/quyền phù hợp mục tiêu backup.

### Bài 13

Không nhất thiết phải mở lại nguồn nếu repository file-level có đủ nội dung, metadata, trạng thái ứng dụng cần thiết và phương thức truy cập độc lập. Có thể dựng stack đích phù hợp rồi restore.

Cần xác định snapshot/mốc nhất quán mới nhất, dữ liệu/log đầy đủ, khả năng lấy khóa, restore/validation ứng dụng và thời gian thực so với RPO/RTO. Có repository mở được chưa đủ.

### Bài 14

Kết luận đúng: đúng repository/snapshot/subfolder mẫu đã được restore vào đích mới; hai tệp mẫu khớp manifest ngoài và marker được xác nhận.

Chưa chứng minh phục hồi toàn dataset, ACL/xattr/ownership đặc quyền, database/replay, boot/storage rebuild, khả năng lấy khóa trong mất máy hoặc throughput hàng TiB. Không suy RTO của hệ thống từ thời gian hai tệp nhỏ.

Cleanup chỉ nhắm đúng hai tệp và thư mục mới do lab tạo. Không xóa repository/snapshot/manifest được cấp, không prune, không restore đè production và không xóa đệ quy để che nội dung bất ngờ.

## 14. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi vẽ được stack không mơ hồ, nêu rõ mục tiêu của từng lớp và chỉ ra các dependency về thiết bị, khóa, boot và ứng dụng. Capacity phải có đơn vị, overhead/biên và ngân sách snapshot/backup riêng.

Khả năng phục hồi cần có đường truy cập dữ liệu và khóa ngoài sự cố đang xét, mốc dữ liệu đạt yêu cầu và phép thử vào đích cách ly. Ghi rõ điều đã đo, điều chỉ là giả định và điều chưa kiểm chứng.

Một thiết kế lưu trữ hoàn chỉnh nối được từ dữ liệu đang chạy tới dữ liệu có thể phục hồi. RAID, LVM và mã hóa chỉ phát huy đúng vai trò khi đi cùng backup, giám sát và quy trình được thử.

