# Sao lưu, khôi phục dữ liệu và quản lý snapshots của Snap

Một bản sao được tạo thành công chưa đủ chứng minh bạn có thể phục hồi ứng dụng. Bạn còn cần biết bản sao bao gồm dữ liệu nào, dữ liệu có nhất quán không, file được giữ ở đâu và phần mềm đích có đọc được dữ liệu đó không.

Snap cung cấp cơ chế data snapshot để lưu và khôi phục dữ liệu do snapd quản lý. Đây là một công cụ hữu ích trong kế hoạch sao lưu, nhưng không tự trở thành bản sao toàn bộ máy Ubuntu hoặc toàn bộ hệ thống ứng dụng.

Bài học dùng Ubuntu với snapd. Những snap mang tên lab-notes, lab-media, user an/binh, Set ID, revision và số liệu trong ví dụ đều giả định. Phần thực hành chỉ khảo sát danh sách, trợ giúp và lập kế hoạch. Các lệnh tạo, nhập, khôi phục hoặc xóa snapshot được giải thích theo điều kiện sử dụng, không yêu cầu chạy trên dữ liệu thật trong bài tập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt data snapshot, revision phần mềm và snapshot của toàn máy/volume.
- Xác định các vùng dữ liệu Snap thường được đưa vào snapshot và những phần cần sao lưu riêng.
- Đọc Set, Snap, Version, Rev, Size, Notes trong snap saved.
- Chọn phạm vi save/check/restore theo snap và user mà không hiểu nhầm --users.
- Tạo kế hoạch dừng writer, tạo snapshot và kiểm tra kết quả có căn cứ.
- Phân biệt check-snapshot thành công với ứng dụng phục hồi đúng chức năng.
- Export/import snapshot và giữ bản sao ngoài miền lỗi của máy nguồn.
- Đánh giá ghi đè, tương thích, dữ liệu ngoài Snap và dịch vụ trước restore.
- Quản lý snapshot tự động, retention và forget theo chính sách giữ bản.

## 1. Ba loại “quay lại” cần phân biệt

| Cơ chế | Đối tượng chính | Điều không tự được bảo đảm |
|---|---|---|
| Snap data snapshot | Dữ liệu user, system và cấu hình thuộc phạm vi snapshot | Có toàn bộ binary, dữ liệu ngoài phạm vi và hệ điều hành |
| Snap revert | Revision snap và trạng thái liên quan theo cơ chế revert | Toàn bộ dữ liệu dùng chung/ngoài snap quay về cùng mốc |
| Snapshot/backup máy hoặc volume | Những disk/volume/tài nguyên được công cụ ấy bao phủ | Ứng dụng nhiều thành phần nhất quán nếu writer chưa được điều phối |

Đừng dùng ba khái niệm thay nhau trong biên bản.

Nếu yêu cầu là phục hồi nội dung ghi chú lúc 08:00, chọn lại một revision ứng dụng cũ không tự tạo lại các ghi chú đã bị xóa. Ngược lại, restore data snapshot không tự cài lại binary đã tạo ra dữ liệu.

### Data snapshot tập trung vào dữ liệu

Snap mô tả snapshot là bản sao dữ liệu user, system và cấu hình do snapd quản lý cho một hoặc nhiều snap. Bạn có thể tạo thủ công bằng snap save; một số trường hợp remove cũng tạo snapshot tự động. [Snap — Create data snapshots](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/)

Trong bài, “system data” của snap không có nghĩa sao lưu mọi file hệ thống Ubuntu. Nó nói tới phần dữ liệu ở phạm vi system của các snap được chọn.

### Revision là bối cảnh của dữ liệu, không phải bản sao binary

Ví dụ một dòng snapshot ghi lab-notes Version 3.2.1, Rev 212. Nó giúp biết phần mềm ở mốc chụp, không có nghĩa file xuất snapshot đủ để cài lại revision 212 trong mọi hoàn cảnh.

Muốn phục hồi đầy đủ, phải biết cách có lại snap từ nguồn tin cậy và phiên bản phù hợp, cùng các phụ thuộc/dịch vụ ngoài phạm vi data snapshot.

Không đổi channel hoặc ép một revision tùy ý chỉ vì nhìn thấy số ấy trong bảng snapshot. Đường lấy phần mềm và tính tương thích phải được xác minh riêng.

### Một snapshot lưu cùng ổ đĩa chưa bảo vệ khỏi hỏng ổ đĩa

Snapshot cục bộ giúp xử lý một số tình huống thay đổi nhầm hoặc cần quay dữ liệu về mốc trước. Nếu cùng filesystem chứa dữ liệu và snapshot đều mất, bản sao cục bộ cũng mất.

Một kế hoạch sao lưu cần có nơi lưu độc lập thích hợp, quyền truy cập và bài thử phục hồi. Không gọi việc tạo thêm một file trên cùng disk là đã có bản sao ngoài máy.

## 2. Lập bản đồ dữ liệu trước khi chụp

Những vị trí mặc định thường gặp:

| Vùng | Đường dẫn thông dụng | Vai trò |
|---|---|---|
| SNAP_DATA | /var/snap/<snap>/<revision>/ | Dữ liệu system theo revision |
| SNAP_COMMON | /var/snap/<snap>/common/ | Dữ liệu system dùng chung qua revision |
| SNAP_USER_DATA | /home/<user>/snap/<snap>/<revision>/ | Dữ liệu user theo revision |
| SNAP_USER_COMMON | /home/<user>/snap/<snap>/common/ | Dữ liệu user dùng chung |

Các đường dẫn trên giải thích mô hình, không thay việc xác nhận vị trí thật. Home không phải lúc nào cũng dưới /home; môi trường cũng có thể dùng cấu hình vị trí dữ liệu khác.

Vai trò các vùng dữ liệu được mô tả trong [Snap — Data locations](https://snapcraft.io/docs/reference/administration/data-locations/).

### Snapshot không chụp mọi revision được giữ trên máy

Phần dữ liệu theo revision trong một snapshot thuộc revision đang cài tại mốc chụp, cộng các vùng common thuộc phạm vi được lưu.

Một máy giữ hai revision qua snap list --all không có nghĩa một lần save tự đóng gói toàn bộ lịch sử dữ liệu của cả hai revision.

Khi restore, dữ liệu theo revision của snapshot được đưa vào vùng dữ liệu của revision **đang cài tại đích**; dữ liệu common trong phạm vi được khôi phục cũng bị thay thế. Đây là lý do cần kiểm tra tương thích giữa phần mềm hiện tại và dữ liệu cũ. [Snap — What a snapshot stores](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/#what-a-snapshot-stores)

### Dữ liệu ứng dụng có thể nằm ngoài vùng Snap

Ví dụ lab-media đọc video ở /srv/media; lab-notes kết nối database trên một máy khác; một app desktop sửa tài liệu trong thư mục Documents của người dùng.

Việc snap có quyền dùng các tài nguyên ấy không chứng minh snap save đã chứa toàn bộ chúng.

Lập bảng riêng:

| Tài nguyên của ví dụ | Có thể coi đã được bao phủ chỉ từ tên snap không? | Cần làm rõ |
|---|---|---|
| Cấu hình trong vùng dữ liệu Snap | Chưa đủ nếu chưa xét phạm vi/exclusion | Thuộc revision/common nào, user nào |
| File video tại /srv/media | Không | Cơ chế backup volume/file tương ứng |
| Database từ xa | Không | Dump/backup và mốc nhất quán của database |
| Secret trong hệ quản lý bí mật | Không | Cách cấp lại và quyền truy cập khi phục hồi |
| Dịch vụ DNS/proxy/bộ cân bằng tải | Không | Cấu hình và kế hoạch nối lại hệ thống |
| File ở mount con dưới vùng dữ liệu Snap | Không được mặc định bao phủ | Phiên bản snapd, mount và cơ chế loại trừ |

### Exclusion có thể làm phạm vi hẹp hơn

Publisher có thể khai báo những đường dẫn bị loại khỏi snapshot qua metadata của snap. Một snapshot tạo qua API cũng có thể có loại trừ theo yêu cầu tạo.

Từ snapd 2.77, dữ liệu nằm trong mount point dưới các thư mục dữ liệu Snap được loại khỏi snapshot theo cơ chế được tài liệu nêu. Khi restore, các mount point mount-control hiện có được xử lý để giữ mount theo khả năng phiên bản đó.

Vì vậy, nhìn thấy một thư mục nằm dưới /var/snap chưa đủ kết luận toàn bộ nội dung bên trong đã được lưu. Xác minh phiên bản, mount và metadata loại trừ. [Snap — Excluding data and mount points](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/)

Không sửa exclusion của package đã cài chỉ để làm snapshot “đầy hơn”. Nếu dữ liệu cần phục hồi nằm ngoài phạm vi, dùng cơ chế backup thích hợp và ghi nó vào kế hoạch.

### Bản đồ phục hồi phải đủ các thành phần liên quan

Một bản sao file ứng dụng và một bản database đều có thể đúng riêng lẻ nhưng không thuộc cùng mốc logic.

Ví dụ file upload lúc 08:05 tham chiếu bản ghi database lúc 08:06. Khôi phục file của 08:00 cùng database của 08:10 có thể tạo liên kết thiếu.

Đừng gộp các bản sao thành “một bộ nhất quán” chỉ vì được đặt chung trong một thư mục. Cần điều phối writer và mốc của từng thành phần.

## 3. Nhất quán dữ liệu: chuẩn bị trước save và restore

Lệnh tạo snapshot đọc dữ liệu. Nếu một process đang đổi nhiều file liên quan trong lúc đọc, bản sao có thể chứa các phần ở những mốc khác nhau.

Tài liệu Snap yêu cầu dừng service của các snap được đưa vào snapshot và đóng ứng dụng đang chạy trước khi save; chuẩn bị tương tự trước restore. [Snap — Generating and restoring snapshots](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/)

Đừng coi một file archive kiểm tra checksum đạt là bằng chứng mọi transaction bên trong ứng dụng nhất quán.

### “Dừng writer” bao gồm nhiều hơn một daemon

Cần xét:

- Service hệ thống và service người dùng của snap.
- App desktop hoặc CLI vẫn mở ở phiên khác.
- Job theo timer, socket activation hoặc công việc nền.
- Thành phần ngoài snap ghi vào cùng dữ liệu.
- Đợt import, migration hoặc đồng bộ đang diễn ra.

Không chỉ đóng cửa sổ của user hiện tại rồi mặc định tất cả writer đã dừng.

### Database cần quy trình của database

Với dữ liệu có transaction, dùng hướng dẫn backup/quiesce của ứng dụng hoặc database. Một bản dump nhất quán có thể cần được phối hợp với dữ liệu file.

Nếu chỉ dừng một frontend nhưng database ngoài máy vẫn nhận ghi từ nguồn khác, việc chụp frontend chưa tạo điểm phục hồi chung cho hệ thống.

Không tự kill process hoặc copy file database đang mở để thay thế quy trình backup đã được sản phẩm hỗ trợ.

### Ghi trạng thái ban đầu để khởi động lại đúng phạm vi

Trước khi dừng, đọc:

```bash
snap services lab-notes
```

lab-notes là tên giả định. Ghi service nào active/inactive, Startup enabled/disabled và activation liên quan.

Sau khi save hoàn tất, chỉ đưa những thành phần cần trở lại trạng thái phục vụ theo kế hoạch. Không start cả snap một cách máy móc nếu trước đó có service cố ý dừng.

Một service đang chạy nhưng Startup disabled có thể là chủ đích hợp lệ. Đừng thêm --enable vào bước khởi động lại chỉ để “cho chắc”.

### Chọn thời điểm và khả năng gián đoạn

Dừng ứng dụng trước save/restore là thay đổi vận hành có thể ngắt người dùng. Chọn cửa sổ phù hợp, điều phối yêu cầu đang xử lý và biết thời gian dữ liệu ngừng ghi.

Với yêu cầu liên tục phục vụ, cần phương án backup/replication được ứng dụng hỗ trợ. Không bỏ bước nhất quán rồi gọi snapshot đang chạy là bản backup tương đương.

## 4. Đọc danh sách: Set ID khác revision và change ID

Truy vấn danh sách snapshot đã lưu:

```bash
snap saved --abs-time
```

Nếu quyền môi trường yêu cầu, dùng quyền quản trị được cấp để đọc. Không đổi quyền thư mục dữ liệu snapd để làm truy vấn chạy.

Ví dụ **giả định, rút gọn** với Age tương đối để dễ đọc:

```text
Set  Snap       Age   Version  Rev  Size    Notes
42   lab-notes  2h    3.2.1    212  180MB   -
42   lab-media  2h    5.0.2    605  2.4GB   -
43   lab-notes  20m   3.2.1    212  181MB   auto
```

### Cách đọc các cột

| Cột | Ý nghĩa trong ví dụ |
|---|---|
| Set | Mã bộ snapshot; 42 chứa dữ liệu của hai snap |
| Snap | Thành phần dữ liệu thuộc snap nào |
| Age hoặc mốc thời gian | Thời điểm tạo tương đối/tuyệt đối theo cách hiển thị |
| Version | Nhãn version phần mềm tại mốc save |
| Rev | Revision snap tại mốc save |
| Size | Dung lượng snapshot được công cụ báo |
| Notes | auto cho biết bản tự động; các ghi chú khác nếu có |

Hai dòng Set 42 không phải lỗi trùng ID. Một lần save có thể đưa nhiều snap vào cùng set.

Nếu chỉ định Set 42 mà không chọn tên snap trong thao tác mặc định, phạm vi có thể là cả hai. Luôn đọc hết các dòng thuộc set trước khi restore hoặc forget.

### Ba loại số không được tráo nhau

| Giá trị giả định | Đối tượng |
|---|---|
| Set ID 42 | Bộ data snapshot |
| Rev 212 | Artifact/revision của lab-notes |
| Change ID 318 | Công việc snapd đang hoặc đã thực hiện |

`snap restore 212` không có nghĩa “khôi phục snapshot của revision 212”. Nó chọn set mang ID 212 nếu set đó tồn tại, có thể hoàn toàn khác mục tiêu.

Một change ID trả về khi dùng --no-wait cũng không tự trở thành Set ID. Cần theo công việc và đọc snap saved để xác nhận bộ dữ liệu đã tạo.

### Thu hẹp một set

```bash
snap saved --id=42 --abs-time
```

42 là ID minh họa. Thay bằng ID thật đã xác minh trên máy đang thao tác; không lấy số từ máy nguồn rồi mặc định có cùng ý nghĩa trên máy đích.

Các tùy chọn liệt kê và ID được quy định trong [snap(8) — saved](https://manpages.debian.org/unstable/snapd/snap.8.en.html).

### Mốc thời gian cần gắn với mục tiêu phục hồi

“Bản mới nhất” chưa chắc là bản cần dùng. Nếu lỗi dữ liệu xuất hiện lúc 09:00, một snapshot lúc 09:15 có thể đã chứa lỗi ấy.

Chọn mốc trước thay đổi cần loại bỏ, rồi xác định lượng dữ liệu hợp lệ tạo sau mốc đó có thể bị thay thế.

Ví dụ restore dữ liệu 08:00 lúc 10:00 có thể mất những thay đổi 08:00–10:00 trong phạm vi bị ghi đè. Snapshot không tự hợp nhất nội dung mới với nội dung cũ theo ý người dùng.

## 5. Tạo snapshot có phạm vi rõ

Các lệnh trong mục này ghi thêm dữ liệu và có thể cần dừng ứng dụng trước. Chúng là hướng dẫn vận hành khi đã có kế hoạch, không thuộc bài thực hành chỉ đọc.

### Kiểm tra trước khi save

Xác nhận:

- Tên snap/instance thật và người dùng cần bao phủ.
- Vùng dữ liệu, exclusion và tài nguyên bên ngoài.
- Phiên bản snapd và những tính năng snapshot được hỗ trợ.
- Không có refresh/migration hoặc change khác đang xử lý cùng dữ liệu.
- Writer đã dừng theo quy trình ứng dụng.
- Dung lượng/inode và nơi lưu đủ cho tác vụ.
- Trạng thái service trước khi dừng đã được ghi lại.

Các truy vấn tham khảo:

```bash
snap version
snap list lab-notes
snap services lab-notes
snap changes --abs-time
df -h /var/lib/snapd /var/snap
df -i /var/lib/snapd /var/snap
```

Tên giả định phải thay. Những đường dẫn có thể cùng filesystem; không cộng các dòng df như dung lượng độc lập.

Kích thước snapshot chưa chắc bằng chính xác dung lượng biểu kiến của thư mục nguồn. Nén, dữ liệu thưa, metadata và phạm vi loại trừ có thể ảnh hưởng. Chừa dung lượng vận hành, không nhắm vừa đủ đến byte cuối.

### Một snap

Sau khi đã dừng service và đóng app của đúng phạm vi:

```bash
sudo snap save lab-notes
```

Đọc kết quả, ghi Set ID thật và từng dòng thành phần. Không lấy số lớn nhất bất kỳ trong đầu ra làm Set ID.

Nếu save thất bại, xem lỗi hoặc tasks phù hợp. Không đánh dấu có backup chỉ vì công cụ đã bắt đầu đọc dữ liệu.

Khi save thành công và đã ghi nhận kết quả cần thiết, đưa các service/app trở lại trạng thái phục vụ theo kế hoạch đã lập; không tự mở mọi phiên app của người dùng.

### Nhiều snap trong một set

```bash
sudo snap save lab-notes lab-media
```

Phạm vi gồm cả hai snap. Cần chuẩn bị writer và dữ liệu của cả hai.

Một Set ID chung là đơn vị quản lý tiện lợi, **không phải bằng chứng một transaction nguyên tử bao trùm mọi snap và database bên ngoài**. Nếu hai ứng dụng liên hệ nhau, mốc quiesce phải được điều phối.

Không bỏ tên snap nếu chỉ cần sao lưu một app. Snap save không có tên mặc định mở rộng tới dữ liệu các snap đã cài, có thể mất nhiều thời gian, dung lượng và bao gồm nhiều thông tin người dùng hơn dự định. [snap(8) — save](https://manpages.debian.org/unstable/snapd/snap.8.en.html)

### Chọn user không loại bỏ system/configuration data

Ví dụ:

```bash
sudo snap save lab-notes --users=an
```

Ý nghĩa là chọn phần dữ liệu user an cho snap trong thao tác, cùng phần system/configuration thuộc snap được bao phủ theo cơ chế save.

Nó không có nghĩa “chỉ sao lưu vài file của an và chắc chắn không có dữ liệu chung”. Đặc biệt, một database trong SNAP_COMMON vẫn có thể chứa nội dung của nhiều người dùng.

Khi mặc định lưu mọi user, cũng cần xác minh những home/vùng dữ liệu cần thiết thực có thể truy cập. Một home đang không mount không được phép tự coi đã được sao lưu đầy đủ.

Tùy chọn --users chọn user, không chọn vài bản ghi ứng dụng mang tên user đó.

### Nếu dùng --no-wait

Lệnh có thể trả về trước khi tác vụ hoàn tất. Theo dõi Change ID thật:

```bash
snap changes --abs-time
snap tasks 318 --abs-time
```

318 là ví dụ. Khi công việc kết thúc, xác nhận set bằng snap saved, rồi kiểm tra theo kế hoạch.

Không đem một snapshot chưa hoàn tất đi export để báo “đã sao lưu xong”. Không dùng terminal đã rảnh làm bằng chứng tác vụ đã thành công.

## 6. Kiểm tra tính toàn vẹn và khả năng phục hồi

Với set thật đã xác minh:

```bash
sudo snap check-snapshot 42
```

Có thể thu hẹp vào snap trong set và user theo trợ giúp phiên bản:

```bash
sudo snap check-snapshot 42 lab-notes --users=an
```

Lệnh kiểm tra dữ liệu snapshot theo cơ chế kiểm tra toàn vẹn của snapd. Nó không thay thế dữ liệu ứng dụng hiện tại, nhưng vẫn đọc archive, dùng CPU/I/O và có thể được theo dõi như một change.

Một kết quả chỉ kiểm tra phần đã chọn không tự xác nhận toàn bộ set. Ghi chính xác phạm vi kiểm tra. [snap(8) — check-snapshot](https://manpages.debian.org/unstable/snapd/snap.8.en.html)

### Ba mức kiểm chứng

| Mức | Chứng minh được | Chưa chứng minh được |
|---|---|---|
| Có trong snap saved | Snapd có mục snapshot được liệt kê | Dữ liệu archive không hỏng |
| Check-snapshot đạt | Tính toàn vẹn theo phép kiểm tra và phạm vi đó | App đọc được, dữ liệu nghiệp vụ đúng |
| Thử restore và kiểm tra app ở môi trường phù hợp | Quy trình phục hồi cụ thể đã hoạt động ở điều kiện thử | Mọi môi trường/mọi lần tương lai đều thành công |

Một archive hoàn toàn nguyên vẹn vẫn có thể chứa database được chụp giữa hai lần ghi không nhất quán. Checksum đúng cũng không chứng minh không bị thiếu dữ liệu do exclusion đã được cấu hình.

### Thử phục hồi cần có mục tiêu rõ

Trong môi trường thử được phép, nên kiểm tra:

- Có chuẩn bị được snap và version tương thích không.
- Import có được công cụ chấp nhận không.
- Restore có ghi đúng phạm vi cần thử không.
- App có mở được dữ liệu không.
- Những mẫu dữ liệu quan trọng có đúng mốc không.
- Tài nguyên ngoài snapshot có nối được một cách thích hợp không.
- Tổng thời gian phục hồi có đáp ứng yêu cầu không.

Không thử restore bằng cách ghi đè dữ liệu sản xuất chỉ để có một kết quả test.

Một phép thử trên máy clone cũng phải xét kết nối ra hệ thống thật: tránh gửi email, chạy job hoặc ghi vào database sản xuất ngoài ý định trong lúc bạn đang kiểm tra dữ liệu cũ.

## 7. Export để có bản sao độc lập

Snapshot được snapd lưu cục bộ, thông thường dưới /var/lib/snapd/snapshots trên Ubuntu. Cách quản lý được hỗ trợ là dùng lệnh Snap, không tự đổi tên hoặc xóa các archive bên trong vùng quản trị.

Export đưa một set snapshot đã có ra file để lưu theo kế hoạch backup. Nó không chụp thêm trạng thái sống tại thời điểm export: nội dung là mốc đã được save.

Ví dụ đã xác nhận Set 42 đúng và hoàn tất:

```bash
sudo snap export-snapshot 42 /mnt/backup/lab-set42.snapshot
```

Tên file và đường dẫn minh họa; dùng tên mới trong nơi lưu thực đã xác minh. Xem `snap help export-snapshot` của máy để kiểm tra giao diện hỗ trợ.

### Kiểm tra nơi nhận thật sự

Một thư mục mang tên backup không chứng minh nó nằm trên ổ/host độc lập. Nếu bạn mong đợi một volume được mount, xác nhận mount đó trước khi ghi.

Ví dụ truy vấn cho đường dẫn đã có:

```bash
findmnt --target /mnt/backup
df -h /mnt/backup
```

Nếu volume chưa mount mà thư mục còn trên root filesystem, file có thể được ghi về cùng disk với dữ liệu nguồn, làm sai giả định backup.

Không ghi đè một bản đã được giữ chỉ vì tên file giống nhau. Dùng tên mới có mốc nhận diện và quản lý vòng đời theo policy.

### Export set nào thì kiểm tra đủ thành phần set đó

Nếu Set 42 chứa lab-notes và lab-media, file export có phạm vi của set. Không mặc định lệnh export sẽ tự chỉ chọn snap bạn đang nghĩ tới.

Trước khi chuyển file, kiểm tra các thành phần/user được lưu và yêu cầu bảo mật. Một bản dùng --users=an vẫn có thể bao gồm system/common data có nội dung chung.

Không gửi archive vào kênh hỗ trợ công khai để minh họa một lỗi nhỏ. Khi cần hỗ trợ, thường chỉ chia sẻ metadata/log tối thiểu phù hợp.

### Bảo vệ file backup như dữ liệu gốc

Archive có thể chứa ghi chú riêng, database, cấu hình, token hoặc thông tin đăng nhập của ứng dụng.

Kiểm tra quyền truy cập nơi export; nếu công cụ tạo file bằng root, đừng giải quyết khó đọc bằng chmod cho mọi người. Dùng quy trình cấp quyền/di chuyển file thích hợp.

Bảo vệ khi lưu và truyền theo yêu cầu dữ liệu. Một checksum kiểm tra toàn vẹn không phải mã hóa; không suy có checksum nghĩa là người cầm file không đọc được nội dung.

### Xác minh sau khi truyền

Ghi kích thước và một digest phù hợp, rồi đối chiếu bản nhận với giá trị kỳ vọng từ nguồn tin cậy. Ví dụ nếu có công cụ:

```bash
sha256sum /mnt/backup/lab-set42.snapshot
```

Lệnh chỉ đọc file, không biến nó thành một snapshot được snapd chấp nhận trên máy khác. Cũng không chứng minh ứng dụng phục hồi tốt.

Nếu file archive và digest đều bị thay từ cùng một nguồn không đáng tin, phép so có thể vẫn đạt. Giữ nguồn tham chiếu và quyền truy cập phù hợp.

Một bản export nằm ngoài máy, có thể đọc và đã thử phục hồi đem lại bằng chứng hữu ích hơn nhiều bản sao chưa từng mở trên cùng ổ đĩa.

## 8. Import không đồng nghĩa restore

Lệnh minh họa trên môi trường đích đã chuẩn bị:

```bash
sudo snap import-snapshot /mnt/backup/lab-set42.snapshot
```

Import đưa bộ snapshot vào kho quản lý của snapd. Nó không tự ghi đè dữ liệu ứng dụng đang dùng như restore.

Ghi ID mà công cụ **thực tế trả về**, rồi kiểm tra:

```bash
snap saved --abs-time
snap saved --id=57 --abs-time
```

57 là ID đích giả định, không phải kết quả bắt buộc.

Không giả định ID 42 ở máy nguồn sẽ được giữ nguyên hoặc trỏ cùng dữ liệu trên máy đích. Cách công cụ tiếp nhận bản đã có cũng phải theo phiên bản/kết quả thực tế; tránh viết script phụ thuộc một ID cố định chép từ nguồn.

Giao diện import và việc dùng ID nhập để restore được mô tả trong [snap(8) — import-snapshot](https://manpages.debian.org/unstable/snapd/snap.8.en.html).

### Import cũng là thao tác ghi dữ liệu

Import dùng dung lượng cục bộ và có thể bị từ chối vì file hỏng, định dạng không hỗ trợ hoặc lỗi lưu trữ.

Nếu import thất bại, giữ thông báo và xác định nguyên nhân. Không tự giải nén file vào /var/lib/snapd/snapshots để làm snapd “thấy” nó.

Cũng không chỉnh metadata/checksum trong archive để bỏ qua kiểm tra. Nếu bản nhận không nguyên vẹn, lấy lại bản hợp lệ hoặc dùng nguồn backup khác đã xác minh.

### Máy đích cần chuẩn bị riêng

Import không thay bước chuẩn bị:

- Snap đúng tên/định danh và nguồn tin cậy.
- Version/revision phù hợp đường phục hồi.
- Kiến trúc và môi trường mà phần mềm hỗ trợ.
- Tài khoản, home và quyền liên quan.
- Tài nguyên ngoài snapshot.
- Kế hoạch không cho ứng dụng thử nghiệm tác động hệ thống thật.

Nếu cài mới một snap có daemon, quá trình cài có thể làm service bắt đầu hoạt động và khởi tạo dữ liệu. Phải tính điều đó vào kế hoạch đích, không đợi đến sau khi daemon đã kết nối ra hệ thống sản xuất mới nghĩ tới cách cô lập thử nghiệm.

Import thành công là một mốc, chưa phải ứng dụng đã được khôi phục.

## 9. Restore: ghi đè có phạm vi, không tự hợp nhất dữ liệu

Lệnh restore thay thế dữ liệu hiện tại trong phạm vi đã chọn bằng dữ liệu từ snapshot. Đây là hành động có thể làm mất những thay đổi hợp lệ tạo sau mốc save.

Ví dụ chỉ khôi phục lab-notes từ Set 42:

```bash
sudo snap restore 42 lab-notes
```

Nếu bỏ tên snap và dùng chỉ Set ID, mặc định có thể restore mọi snap trong set. Đừng chạy lệnh phạm vi rộng vì chỉ nhìn một dòng bảng.

### Trước restore phải trả lời được sáu câu hỏi

1. Set nào thật sự chứa mốc dữ liệu cần lấy lại?
2. Những snap/user/system/common data nào sẽ bị thay?
3. Dữ liệu hiện tại có cần được giữ thành một bản khác trước không?
4. Snap đang cài có tương thích với dữ liệu cũ không?
5. Writer đã được dừng, app đã đóng và tài nguyên ngoài Snap đã phối hợp chưa?
6. Sau thao tác sẽ kiểm tra dữ liệu/chức năng gì và cho mở lại phục vụ theo điều kiện nào?

Nếu một câu chưa rõ, chưa đủ cơ sở cho thao tác ghi đè. Tiếp tục điều tra hoặc thử trên đích thích hợp trước.

### Giữ trạng thái hiện tại trước khi ghi đè

Nếu dữ liệu hiện tại có phần cần giữ, tạo bản bảo toàn phù hợp sau khi đã điều phối writer. Dữ liệu hỏng cũng có thể chứa thay đổi mới cần phục hồi thủ công về sau.

Đặt tên/nhãn hai mốc rõ ràng:

```text
Mốc muốn phục hồi: trước lỗi
Mốc hiện tại bảo toàn: trước khi ghi đè
```

Không quên rằng snapshot mới chỉ bảo toàn đúng phạm vi nó bao phủ; phần ngoài Snap vẫn cần cách giữ riêng.

Có một bản “trước restore” không tự làm mọi rủi ro biến mất. Vẫn cần biết bản ấy đọc được và quy trình quay lại có thể thực hiện.

### Snap phải được cài và writer phải dừng

Chuẩn bị snap đúng yêu cầu, dừng các service liên quan và đóng app ở các phiên đang dùng trước restore. Không restore chồng lên process đang giữ database/cache trong bộ nhớ rồi mong chúng tự đồng bộ.

Sau restore, chỉ khởi động lại theo kế hoạch đã ghi. Với nhiều service/user, cần đủ phạm vi dừng; stop một daemon system không tự đóng app desktop ở tài khoản khác.

Không thêm --disable để dừng tạm trừ khi thật sự cần đổi chính sách tương lai. Ghi lại trạng thái trước để khôi phục đúng.

### --users là bộ chọn, không phải chế độ chỉ-user

Ví dụ:

```bash
sudo snap restore 42 lab-notes --users=an
```

Lệnh chọn phần user an, nhưng **system/configuration data của lab-notes vẫn thuộc phạm vi restore** theo cơ chế hiện có. Nó không bảo đảm dữ liệu của binh ở database dùng chung sẽ giữ nguyên.

Tùy chọn này cũng không phải ánh xạ đổi user an của nguồn thành một user khác trên đích. Xác định đúng tài khoản và cách dữ liệu được ứng dụng sử dụng.

Ý nghĩa ghi đè và giới hạn không loại system/configuration data được quy định trong [snap(8) — restore](https://manpages.debian.org/unstable/snapd/snap.8.en.html).

### Restore không tự đổi phần mềm về Rev trong snapshot

Nếu snapshot chụp khi app ở revision 212 còn đích đang cài 220, data restore không tự cài lại 212.

Dữ liệu cũ có thể cần migration khi 220 mở nó. Ngược lại, dữ liệu đã được tạo bởi bản mới có thể không đọc được ở bản cũ.

Đừng tự coi revision khác là luôn lỗi hoặc luôn tương thích. Xem đường phục hồi/migration được publisher hỗ trợ và thử trong điều kiện đại diện.

Một khi app mới đã mở và ghi dữ liệu sau restore, bạn lại có một mốc mới. Không chạy đi chạy lại các bản khác nhau trên cùng database mà không theo dõi thay đổi.

### Lỗi giữa chừng cần được đọc, không được che

Nếu restore bị từ chối hoặc task lỗi, ghi ID/lỗi, đọc kết quả và trạng thái hiện tại. Không start app rồi thông báo dữ liệu đã phục hồi khi chưa biết thao tác đạt phạm vi nào.

Không chỉnh state.json, xóa thư mục revision hoặc chép archive thủ công đè lên dữ liệu để vượt kiểm tra.

Khi cần điều tra change thật:

```bash
snap changes --abs-time
snap tasks 318 --abs-time
```

Dùng ID thật, không dùng 318 từ ví dụ nếu nó không liên quan.

## 10. Kiểm chứng sau restore

### Mức quản lý và cấu trúc

Xác nhận thao tác hoàn tất, đọc lại snap/version/revision và trạng thái service. Nếu còn lỗi task, xử lý trước khi mở lại phục vụ.

Kiểm tra cấu hình hoặc cơ chế đọc dữ liệu mà ứng dụng cung cấp; không chỉ kiểm tra file tồn tại.

### Mức dữ liệu

Chọn tiêu chí đã định trước, ví dụ:

- Một số ghi chú/tài liệu đại diện ở đúng mốc.
- Số lượng bản ghi hoặc checksum nghiệp vụ nếu có.
- File upload tham chiếu đúng bản ghi database.
- Quyền sở hữu và truy cập của user đúng.
- Phần bị loại trừ/ngoài Snap đã phục hồi bằng cơ chế riêng.
- Các thay đổi sau mốc snapshot được giữ/loại bỏ đúng quyết định.

Không dùng duy nhất “service active” để kết luận dữ liệu đúng. Một ứng dụng có thể hoạt động trên một database rỗng.

### Mức chức năng và kết nối

Thử chức năng cần thiết trong phạm vi được phép. Theo dõi log của lần mở dữ liệu mới để tìm migration, lỗi schema, thiếu file hoặc lỗi quyền.

Cấu hình cũ có thể trỏ tới endpoint, chứng thư hoặc credential đã hết hiệu lực. Cần kiểm tra chúng mà không vô tình đẩy dữ liệu cũ vào dịch vụ thật ngoài kế hoạch.

Chỉ mở lại phục vụ khi các tiêu chí đã thống nhất đạt. Báo rõ phần chưa kiểm tra; không đổi một phép kiểm tra hẹp thành cam kết “mọi dữ liệu đã phục hồi”.

## 11. Snapshot tự động khi remove

Trên Ubuntu thông thường, snapd có thể tạo data snapshot khi remove một snap, nếu cơ chế tự động được bật và thao tác không dùng --purge. Các bản đó được đánh dấu auto trong Notes.

Đừng biến câu này thành “mỗi refresh đều có một snapshot độc lập trong snap saved”. Dữ liệu theo revision được quản lý cho refresh/revert và data snapshot được liệt kê là những khái niệm cần phân biệt.

Tài liệu Snap nêu mặc định snapshot tự động do remove được giữ 31 ngày; Ubuntu Core là trường hợp cơ chế này bị tắt theo mặc định. Chính sách và phiên bản máy thật phải được kiểm tra. [Snap — Automatic snapshots](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/#automatic-snapshots)

### Remove không phải cách tạo backup có chủ đích

Nếu cần sao lưu trước bảo trì, dùng kế hoạch save/export/check phù hợp, không gỡ app để mong có snapshot.

Remove có thể dừng dịch vụ và xóa dữ liệu cài đặt theo cơ chế gỡ. Việc tạo auto snapshot có thể thất bại hoặc không xảy ra theo policy/--purge; không dựa vào một giả định chưa kiểm chứng.

Nếu đã lỡ remove, đọc snap saved để biết bản tự động có thật, rồi xác định điều kiện cài lại/restore. Không tiếp tục xóa dữ liệu quản trị vì nghĩ mọi thứ đã được lưu.

### --purge và policy có ảnh hưởng tương lai

Dùng --purge khi remove bỏ qua việc tạo auto snapshot cho thao tác đó. Nó không nên được hiểu là lệnh chung xóa mọi snapshot đã có trước đó.

Tương tự, thay policy tự động không tự xóa mọi bản auto đang tồn tại. Các bản cũ vẫn cần được quản lý theo trạng thái và thời hạn của chúng.

Đọc policy:

```bash
snap get system snapshots.automatic.retention
```

Nếu khóa chưa đặt, truy vấn có thể không trả một giá trị tường minh; điều đó khác với policy chắc chắn đã tắt. Đọc trợ giúp/tài liệu phiên bản để hiểu mặc định.

### Thay retention là thay đổi chính sách, không phải dọn tức thời

Ví dụ minh họa trong một công việc quản trị đã chấp nhận giữ 14 ngày:

```bash
sudo snap set system snapshots.automatic.retention=336h
```

336 giờ bằng 14 ngày. Cần chọn thời hạn theo nhu cầu phục hồi, dung lượng và policy dữ liệu, không theo con số ví dụ.

Tài liệu yêu cầu thời hạn giữ tự động lớn hơn 24 giờ. Giá trị no dùng để tắt việc tạo snapshot tự động về sau; bài không yêu cầu thực hiện thay đổi ấy. [Snap — System options, snapshots.automatic.retention](https://snapcraft.io/docs/reference/administration/system-options/#system-snapshots-automatic-retention)

Retention tự động này không phải chính sách xóa mọi snapshot thủ công theo cùng tuổi. Không dùng nó thay cho kế hoạch giữ các bản manual/export.

### Auto không có nghĩa đã đủ cho backup

Một bản tự động có thể vẫn:

- Chỉ nằm trên disk nguồn.
- Đã gần hết hạn.
- Không bao phủ tài nguyên ngoài Snap.
- Chưa được check hoặc thử restore.
- Chứa dữ liệu hiện tại đã sai trước remove.

Đọc Notes auto giúp hiểu nguồn tạo và vòng đời, không phải nhãn chứng nhận có thể phục hồi mọi thứ.

## 12. Quản lý dung lượng và xóa snapshot đúng đối tượng

Liệt kê trước:

```bash
snap saved --abs-time
```

Một set có nhiều dòng thì phải xem đầy đủ. Size giúp ưu tiên xem xét, nhưng quyết định xóa cần biết bản đó có còn thuộc chính sách giữ hoặc là bản duy nhất đã được kiểm chứng không.

### Forget xóa bản snapshot cục bộ

Ví dụ **hành động xóa**, không thuộc thực hành:

```bash
sudo snap forget 42
```

Lệnh xóa dữ liệu snapshot thuộc Set 42 theo phạm vi mặc định. Thao tác không hoàn tác được bằng một lệnh “undo forget”.

Nếu chỉ muốn bỏ thành phần của một snap trong set và phiên bản hỗ trợ:

```bash
sudo snap forget 42 lab-media
```

Thao tác này khác xóa toàn bộ set. Sau khi hoàn tất, đọc lại snap saved --id=42 để biết phần còn lại.

Forget không phải remove snap và không phải restore. Nó xóa điểm phục hồi cục bộ, không đưa dữ liệu app hiện tại về mốc nào. [snap(8) — forget](https://manpages.debian.org/unstable/snapd/snap.8.en.html)

### Kiểm tra trước khi xóa

Cần trả lời:

- Đúng Set ID trên đúng máy chưa?
- Set chứa những snap nào?
- Có cần giữ vì sự cố, kiểm định hoặc yêu cầu dữ liệu không?
- Nếu dựa vào bản export, file đó có tồn tại độc lập và đã xác minh không?
- Có bản thay thế phù hợp mốc phục hồi không?
- Xóa cả set hay chỉ một thành phần?

Không xóa theo vòng lặp “mọi ID nhỏ hơn số X” nếu chưa có policy/mapping đúng. Số ID không tự biểu diễn mức quan trọng.

Đừng xóa trực tiếp file trong /var/lib/snapd/snapshots bằng một pattern đoán. Dùng cơ chế được hỗ trợ để kho quản lý và nội dung đồng bộ.

### Local forget và file export có vòng đời riêng

Nếu đã export Set 42 ra một file độc lập, forget bản cục bộ không tự xóa file export ấy. Ngược lại, mất file export không được bù bởi một bản cục bộ bạn đã forget.

Quản lý cả hai danh mục: snapshot trong snapd và file backup ngoài máy. Ghi mapping Set nguồn, ID import nếu có, tên file, digest, mốc dữ liệu và nơi lưu.

Không cần giữ mọi file mãi. Nhưng việc xóa phải theo thời hạn và điểm phục hồi mong muốn, không chỉ vì thấy nhiều snapshot.

### Dung lượng đầy cần giải quyết có căn cứ

Nếu save/export bị lỗi vì thiếu chỗ, xác định filesystem nào đầy và các mục đang chiếm chỗ. Không xóa dữ liệu ứng dụng hoặc snapshot duy nhất chưa có bản khác chỉ để lệnh tiếp theo chạy.

Trong tình huống dung lượng nghiêm trọng, ưu tiên mở rộng/chuyển nơi lưu phù hợp hoặc bảo toàn bản cần giữ trước khi dọn. Không disable mọi snapshot tương lai mà không có phương án backup thay thế.

## 13. Một kế hoạch sao lưu và khôi phục có thể vận hành

Một luồng tổng thể:

```text
Xác định dữ liệu và mục tiêu phục hồi
                 |
Điều phối writer + mốc dữ liệu ngoài Snap
                 |
Save đúng snap/user → xác nhận Set và thành phần
                 |
Check phạm vi cần giữ
                 |
Export → bản lưu độc lập → kiểm tra sau truyền
                 |
Thử import/restore trong môi trường phù hợp
                 |
Kiểm chứng dữ liệu, chức năng và thời gian phục hồi
                 |
Giữ/xóa theo policy đã xác định
```

Không phải mọi bước đều chạy mỗi lần bằng tay. Điểm cần giữ là mỗi kết luận có bằng chứng và không bỏ sót miền dữ liệu.

### Chọn mốc mất dữ liệu có thể chấp nhận

Nếu tạo bản sao mỗi 24 giờ, sự cố trước lần chụp kế tiếp có thể làm mất gần 24 giờ thay đổi chưa có ở nơi khác.

Một lịch backup dày hơn có thể giảm khoảng mất dữ liệu, nhưng tăng I/O, thời gian dừng writer hoặc dung lượng. Cần cân đối với cơ chế ứng dụng thực hỗ trợ, không chỉ tăng tần suất snap save trong khi dữ liệu vẫn đang ghi.

### Chọn thời gian phục hồi mong muốn

Thời gian phục hồi có thể gồm:

- Chuẩn bị máy và tài khoản.
- Lấy lại phần mềm phù hợp.
- Tải/kiểm tra file export.
- Import và restore.
- Khôi phục dữ liệu ngoài Snap.
- Migration/kiểm tra dữ liệu.
- Khởi động và kiểm tra chức năng.
- Chuyển đường truy cập trở lại phục vụ.

Đo thử toàn quy trình mới cho thấy mất bao lâu. Thời gian một lệnh restore chạy không đại diện cho toàn bộ thời gian dịch vụ gián đoạn.

### Ghi bối cảnh tối thiểu cùng bản sao

Biên bản nên có:

```text
Mục tiêu và mốc dữ liệu:
Máy nguồn, phiên bản snapd và kiến trúc:
Snap/instance, snap-id/publisher khi cần:
Version/Rev/Tracking tại save:
Set ID nguồn và các thành phần:
Phạm vi user, system/common, exclusion/mount:
Cách bảo đảm writer dừng và dữ liệu nhất quán:
Backup ngoài Snap liên quan và mốc tương ứng:
Kết quả check:
File export, kích thước/digest, nơi lưu:
ID trên đích khi import:
Điều kiện tương thích và kết quả thử restore:
Thời hạn giữ/xóa:
```

Không ghi secret thật vào biên bản. Bản ghi mô tả cách cấp lại quyền/credential theo quy trình, không chứa token sao chép từ dữ liệu backup.

## 14. Thực hành khảo sát và lập kế hoạch, không ghi đè dữ liệu

Dùng máy Ubuntu có Snap mà bạn được phép đọc trạng thái. Bài không yêu cầu save, import, restore, forget, remove hoặc sửa retention trên máy thật.

Nếu không có snapshot, đó là kết quả hợp lệ. Không tạo/xóa dữ liệu để làm bài phong phú hơn; dùng tình huống ở phần sau để tập ra quyết định.

### Bước 1: Ghi môi trường

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
snap version
snap list
snap saved --abs-time
```

Ghi thông báo quyền hoặc trạng thái daemon nếu có. Chỉ dùng quyền quản trị đã được cấp; không sửa quyền các thư mục Snap.

Trả lời:

1. Máy đang có snapshot được liệt kê không?
2. Một Set có bao nhiêu dòng thành phần?
3. Có Notes auto không?
4. Version và Rev trong danh sách đang mô tả mốc nào?
5. Danh sách này chứng minh archive nguyên vẹn chưa?

### Bước 2: Chọn một set thật chỉ để đọc

Nếu có set thích hợp, thay đúng ID:

```bash
snap saved --id=42 --abs-time
```

Không dùng ID 42 nếu máy thật không có hoặc set ấy không phải đối tượng bạn được giao xem.

Ghi đủ tên snap, thời gian, Version, Rev và Size. Không restore để “xem trong đó có gì”.

Nếu chưa biết user/exclusion trong một set, ghi điều chưa biết. Không tự điền “mọi user, mọi dữ liệu” từ dòng tên snap.

### Bước 3: Xem trợ giúp của từng thao tác

```bash
snap help save
snap help saved
snap help check-snapshot
snap help export-snapshot
snap help import-snapshot
snap help restore
snap help forget
```

Các lệnh help chỉ đọc trợ giúp. Phân loại:

| Lệnh | Nhóm tác động |
|---|---|
| saved | Liệt kê snapshot |
| save | Tạo thêm dữ liệu snapshot cục bộ |
| check-snapshot | Đọc và kiểm tra tính toàn vẹn snapshot theo phạm vi |
| export-snapshot | Ghi file xuất từ snapshot đã có |
| import-snapshot | Đưa bộ snapshot vào kho cục bộ |
| restore | Thay thế dữ liệu hiện tại bằng dữ liệu snapshot |
| forget | Xóa điểm phục hồi cục bộ |

Không thực thi những lệnh mutation chỉ để xác nhận bảng này.

Trợ giúp theo phiên bản máy là nguồn xác định cú pháp cụ thể. Nếu một tài liệu mới có tùy chọn mà máy không hỗ trợ, ghi giới hạn thay vì nâng snapd trong bài thực hành.

### Bước 4: Lập bản đồ một snap đang có

Chọn snap thật từ snap list, rồi đọc các truy vấn liên quan:

```bash
snap list ten-snap
snap services ten-snap
snap info ten-snap
```

ten-snap là chỗ thay bằng tên thật. Snap info có thể cần Store; nếu không truy cập được, giữ giới hạn ấy trong báo cáo.

Dựa trên tài liệu/cấu hình ứng dụng mà môi trường cho phép đọc, lập bảng:

```text
Dữ liệu system theo revision:
Dữ liệu system common:
Dữ liệu user và user cần bao phủ:
Database/tài liệu/volume ngoài phạm vi Snap:
Mount con hoặc exclusion cần xác minh:
Writer cần dừng:
Cách kiểm tra dữ liệu sau restore:
Phần mềm/version cần chuẩn bị:
```

Không quét đệ quy toàn bộ home hoặc giải nén archive của user khác để điền bảng khi chưa có quyền và nhu cầu.

### Bước 5: Kiểm tra giả định nơi lưu backup

Nếu môi trường đã có nơi lưu backup được giao, chỉ quan sát mount/dung lượng đúng đường dẫn đó. Không tạo file export vào một vị trí tùy ý.

Nếu chưa có nơi lưu độc lập, ghi “chưa xác định nơi nhận backup ngoài máy”. Một thư mục dự kiến chưa mount không được tính là có bản sao độc lập.

### Bước 6: Viết đề xuất và điều chưa kiểm chứng

Ví dụ báo cáo đạt:

```text
Máy có hai set; một set gồm nhiều snap.
Đã đọc metadata nhưng chưa chạy check-snapshot.
Chưa xác minh phạm vi user/exclusion của bản cũ.
Ứng dụng còn dùng database ngoài Snap nên chưa đủ một bộ phục hồi.
Đề xuất xác định mốc database, cửa sổ dừng writer và nơi export độc lập,
sau đó mới lập thao tác save/restore cụ thể.
Trong bài thực hành chưa ghi thêm hoặc thay thế dữ liệu.
```

Hoặc:

```text
Không có snapshot được liệt kê.
Chưa có bằng chứng backup Snap cục bộ; điều này không cho biết
tổ chức có hay không một cơ chế backup ngoài Snap.
Đã lập danh sách dữ liệu và điều kiện cần cho một bản save có kiểm chứng.
```

Kết quả đạt nằm ở phạm vi và giả định rõ ràng, không nằm ở số snapshot được tạo.

## 15. Tình huống tổng hợp: phục hồi dữ liệu một người dùng

Các dữ kiện sau giả định và độc lập với các ví dụ trước.

### Bối cảnh dữ liệu

Snap lab-notes phục vụ hai user an và binh:

| Nhóm dữ liệu | Vị trí trong mô hình ca | Nội dung |
|---|---|---|
| Dữ liệu riêng của an | SNAP_USER_DATA và SNAP_USER_COMMON của an | Tùy chọn và bản nháp riêng |
| Dữ liệu riêng của binh | SNAP_USER_DATA và SNAP_USER_COMMON của binh | Tùy chọn và bản nháp riêng |
| Database chung | SNAP_COMMON | Ghi chú đã đồng bộ của cả an và binh |
| Tệp đính kèm | /srv/notes-files | File liên quan bản ghi database |
| Audit ngoài máy | Một dịch vụ riêng | Nhật ký nghiệp vụ của ứng dụng |

Trong ca này không có exclusion/mount con trong vùng dữ liệu Snap và các user home đều sẵn sàng tại thời điểm save. Dữ liệu /srv/notes-files không nằm trong vùng Snap.

### Điểm phục hồi đã có

Lúc 08:00 UTC, nhóm dừng các writer theo quy trình ứng dụng, đóng app của cả hai user và tạo một Set 51.

Danh sách rút gọn:

```text
Set  Snap       Age  Version  Rev  Size   Notes
51   lab-notes  ...  3.2.1    212  120MB  -
51   lab-media  ...  5.0.2    605  600MB  -
```

Cả hai snap được đưa vào cùng set bởi công việc bảo trì đã có trước đó. Size hiển thị được giả định là 120 MB và 600 MB; không dùng chúng làm dự đoán chính xác kích thước file export.

Check-snapshot toàn Set 51 đạt. File export đã được lưu ngoài máy, đối chiếu digest sau truyền và còn giữ được.

Cùng mốc 08:00, /srv/notes-files có bản backup riêng đã được điều phối nhất quán với database. Dịch vụ audit không thuộc mục tiêu quay về mốc cũ và cần được giữ theo chính sách hiện tại.

### Sự cố và trạng thái hiện tại

- Từ 08:00 đến 09:30, cả an và binh đều tạo thêm dữ liệu hợp lệ.
- Lúc 09:30, an xóa nhầm một nhóm ghi chú đã đồng bộ trong database chung.
- Nhóm muốn lấy lại ghi chú của an nhưng giữ các thay đổi hợp lệ của binh.
- Lúc 10:00, máy đang cài lab-notes revision 220; chưa xác minh nó có hỗ trợ restore dữ liệu của version/revision tại 08:00 hay không.
- Không có yêu cầu tác động lab-media.
- Một người đề xuất: `snap restore 51 lab-notes --users=an`, vì tin rằng chỉ dữ liệu an sẽ quay lại và phần của binh sẽ không bị đổi.

### Câu hỏi cần giải trước khi đọc đáp án

1. Set 51 và Rev 212 đang nhận diện hai đối tượng nào?
2. Restore chỉ nêu 51 có phạm vi rộng hơn mục tiêu ở điểm nào?
3. --users=an có bảo đảm database chung không bị ghi đè không?
4. Nếu restore lab-notes về 08:00, thay đổi hợp lệ của binh sau 08:00 có thể chịu ảnh hưởng ở đâu?
5. Snapshot Snap có chứa /srv/notes-files trong ca này không?
6. Check-snapshot đạt đã chứng minh revision 220 mở được dữ liệu cũ chưa?
7. Có nên thực hiện ngay đề xuất restore trên máy đang phục vụ không?
8. Cách tiếp cận nào giúp lấy lại một phần ghi chú mà giảm nguy cơ ghi đè phần hợp lệ?
9. Nếu nhóm chọn phục hồi toàn bộ lab-notes về 08:00, cần quyết định những điểm nào về dữ liệu sau mốc ấy?
10. Khoảng thời gian từ điểm phục hồi 08:00 đến sự cố 09:30 là bao lâu?

## 16. Tự đối chiếu tình huống tổng hợp

### ID bộ dữ liệu khác ID artifact

51 là Set ID chứa hai thành phần snapshot. 212 là revision lab-notes ở mốc chụp. Không dùng 212 vào vị trí Set ID chỉ vì đang nói tới dữ liệu của revision 212.

Lệnh chỉ nêu 51 theo phạm vi mặc định có thể tác động cả lab-notes và lab-media. Ca không có mục tiêu khôi phục lab-media, nên không dùng phạm vi rộng ấy.

### --users không tách dữ liệu nghiệp vụ trong common

Dữ liệu riêng trong home của binh không được chọn bằng --users=an, nhưng database chung thuộc system/common data của lab-notes vẫn nằm trong phạm vi restore.

Trong ca đã cho, database chung chứa ghi chú đã đồng bộ của cả hai user. Ghi đè nó bằng bản 08:00 có thể loại bỏ cả thay đổi hợp lệ của binh sau 08:00.

Vì vậy đề xuất “chỉ an quay lại” là sai theo bố cục dữ liệu cụ thể. Bộ chọn user của snapd không phân tích từng bản ghi của database để hợp nhất theo người dùng.

### Phần ngoài Snap vẫn cần bộ phục hồi riêng

/srv/notes-files không có trong data snapshot Snap của ca. Bản backup riêng đã nhất quán ở 08:00 là một thành phần cần phối hợp nếu chọn phục hồi toàn bộ ứng dụng về mốc đó.

Không restore database cũ rồi để file đính kèm ở một mốc tùy ý mà không kiểm tra tham chiếu. Dịch vụ audit cũng không nên bị quay về chỉ vì ứng dụng chính quay về; đó là quyết định giữ lịch sử riêng đã nêu.

### Check đạt chưa giải quyết tương thích

Check-snapshot xác nhận phần archive được kiểm tra theo cơ chế của snapd. Nó không chứng minh revision 220 có thể mở/migrate dữ liệu của mốc revision 212.

Cần đọc hướng dẫn publisher và thử trong môi trường thích hợp. Restore dữ liệu không tự biến revision 220 thành 212.

### Không ghi đè ngay trên máy phục vụ để lấy một phần dữ liệu

Mục tiêu là lấy lại một nhóm ghi chú mà giữ các thay đổi hợp lệ khác. Một hướng đánh giá phù hợp là:

1. Bảo toàn trạng thái hiện tại bằng quy trình nhất quán.
2. Chuẩn bị môi trường phục hồi được phép, tránh kết nối/ghi vào hệ thống thật ngoài ý định.
3. Chuẩn bị phần mềm tương thích và import bản đã xác minh.
4. Restore dữ liệu cũ ở môi trường ấy cùng phần ngoài Snap cần cho việc đọc.
5. Dùng chức năng export/recovery/hợp nhất do ứng dụng hỗ trợ để lấy phần cần thiết.
6. Kiểm tra dữ liệu được đưa lại vào hệ thống hiện tại theo quy trình có thể đối chiếu.

Không có đủ dữ kiện để viết một lệnh SQL hoặc chép file thủ công cho ca. Database schema và cơ chế hợp nhất thuộc ứng dụng; không sáng tạo thao tác trực tiếp lên bản sản xuất.

Nếu ứng dụng không hỗ trợ lấy lại riêng, nhóm phải đánh giá phương án khác và chấp nhận phạm vi mất thay đổi rõ ràng trước khi restore toàn bộ.

### Nếu quyết định phục hồi toàn bộ về 08:00

Cần có quyết định rõ về:

- Dữ liệu hợp lệ từ 08:00 đến lúc dừng writer: giữ riêng, hợp nhất lại hay chấp nhận loại bỏ.
- Phần database và tệp đính kèm cùng mốc.
- Tương thích revision phần mềm.
- Phạm vi user và tài nguyên ngoài Snap.
- Mốc mở lại phục vụ, phép kiểm tra và thời gian gián đoạn.
- Biên bản để phân biệt trạng thái trước/sau restore.

Từ 08:00 đến 09:30 là 1 giờ 30 phút. Đây là khoảng từ điểm phục hồi đến sự cố trong ca, không tự bao gồm mọi thay đổi tiếp tục phát sinh từ 09:30 đến khi writer thật sự dừng.

Một báo cáo không nên ghi “chỉ mất tối đa 90 phút” nếu ứng dụng vẫn tiếp tục nhận dữ liệu sau 09:30 mà bạn chưa bảo toàn.

## 17. Các ca ngắn độc lập

### Ca A: Có snapshot nhưng cùng disk đã hỏng

Một snapshot còn nằm trong /var/lib/snapd/snapshots trên disk nguồn. Disk đó hỏng hoàn toàn; không có bản export độc lập hay backup tầng khác.

**Câu hỏi:** Có thể coi snapshot cục bộ đã bảo vệ tình huống mất disk không?

**Tự đối chiếu:** Không. Cùng miền lỗi làm cả dữ liệu và bản sao mất cùng nhau. Cần bản lưu độc lập thích hợp và quy trình lấy lại.

### Ca B: Import trả ID khác

Máy nguồn có Set 42. Máy đích import file và công cụ trả ID 77.

**Câu hỏi:** Restore trên máy đích phải căn cứ số nào?

**Tự đối chiếu:** Dùng ID thật ở đích đã đối chiếu metadata, ở đây là 77. Không giả định ID nguồn được bảo toàn. Đọc đủ thành phần trước thao tác.

### Ca C: Save thành công trong khi database đang ghi

Archive check đạt nhưng app không đọc được một nhóm file transaction liên quan sau thử restore.

**Câu hỏi:** Hai kết quả có mâu thuẫn không?

**Tự đối chiếu:** Không. Archive có thể nguyên vẹn nhưng nội dung đã được chụp ở một trạng thái ứng dụng không nhất quán. Cần quy trình dừng/quiesce hoặc backup database phù hợp trước save.

### Ca D: Snapshot tự động sắp hết hạn

Một set auto là bản duy nhất có dữ liệu trước sự cố, đã gần hết thời hạn giữ.

**Câu hỏi:** Có nên đợi đến đợt dọn định kỳ rồi mới đánh giá không?

**Tự đối chiếu:** Cần bảo toàn điểm phục hồi cần thiết theo quy trình thích hợp trước khi hết hạn. Xác minh, export và giữ độc lập nếu thuộc mục tiêu phục hồi; không coi auto là giữ vô thời hạn.

### Ca E: Chỉ muốn trả lại dữ liệu nhưng chọn revert

Người dùng xóa tài liệu trong common data rồi chọn quay revision phần mềm cũ với hy vọng lấy lại tài liệu.

**Câu hỏi:** Có cơ sở bảo đảm tài liệu quay lại không?

**Tự đối chiếu:** Không. Revision phần mềm và data snapshot có phạm vi khác; dữ liệu dùng chung không được coi tự quay về toàn bộ bằng revert. Cần điểm sao lưu thực có tài liệu.

### Ca F: Restore khác revision

Snapshot ghi Rev 212 nhưng máy đang cài Rev 220. Người học tin restore sẽ tải và cài 212.

**Câu hỏi:** Điều nào cần sửa trong cách hiểu?

**Tự đối chiếu:** Restore data không phải lệnh cài revision. Cần chuẩn bị phần mềm tương thích riêng và kiểm tra cách dữ liệu cũ được dùng ở revision đích.

### Ca G: Dữ liệu nằm trong mount con

Một volume được mount dưới SNAP_COMMON. Máy có phiên bản snapd áp dụng việc loại trừ mount point trong snapshot. Người quản trị chỉ nhìn đường dẫn rồi báo toàn bộ volume đã được backup.

**Câu hỏi:** Kết luận đó có đủ căn cứ không?

**Tự đối chiếu:** Không. Cần xác minh phạm vi loại trừ và backup volume riêng. Vị trí hiển thị trong cây thư mục không đủ quyết định nội dung được sao lưu.

### Ca H: Forget set nhiều thành phần

Set 42 có lab-notes và lab-media. Nhóm chỉ muốn dọn snapshot lab-media nhưng dự định forget toàn bộ 42.

**Câu hỏi:** Phạm vi nào vượt mục tiêu?

**Tự đối chiếu:** Toàn bộ set có thể làm mất cả điểm phục hồi lab-notes. Đọc đủ dòng set, chọn thành phần đúng khi hỗ trợ và kiểm tra phần còn lại sau thao tác.

### Ca I: Tắt auto rồi tưởng bản cũ đã biến mất

Nhóm đổi retention thành no rồi cho rằng không còn snapshot cũ chứa dữ liệu nhạy cảm.

**Câu hỏi:** Vì sao cần kiểm tra lại danh mục?

**Tự đối chiếu:** Chính sách đó ảnh hưởng việc tạo auto snapshot về sau, không tự dọn mọi bản đã có. Còn phải quản lý cả snapshot cục bộ và file export.

### Ca J: Export đọc được nhưng chưa thử app

File đã truyền có digest đúng, import đạt và check-snapshot đạt. Chưa từng restore hoặc mở dữ liệu bằng ứng dụng.

**Câu hỏi:** Có thể báo “đã thử phục hồi chức năng” không?

**Tự đối chiếu:** Chưa. Những mốc đạt mới kiểm tra luồng file và toàn vẹn. Cần một phép thử restore/chức năng phù hợp để có kết luận ấy.

## 18. Câu hỏi tự kiểm tra

1. Vì sao data snapshot của Snap không phải bản sao đầy đủ hệ điều hành?
2. Vì sao Set ID, revision và change ID không dùng thay nhau?
3. Snapshot lưu dữ liệu theo revision nào và những vùng common nào?
4. Những điều kiện nào có thể làm thư mục nhìn thấy dưới /var/snap không được bao phủ đầy đủ?
5. --users=an khi restore có loại system/common data khỏi phạm vi không?
6. Vì sao cần dừng cả service và app tương tác trước save/restore?
7. Check-snapshot thành công chứng minh được gì và chưa chứng minh được gì?
8. Vì sao import và restore là hai bước khác nhau?
9. Sau import, vì sao phải đọc ID và metadata ở máy đích?
10. Vì sao restore dữ liệu cũ cần xét revision phần mềm hiện tại?
11. Snapshot auto do remove có những giới hạn nào về policy và thời hạn?
12. Trước forget một set, cần xác minh phạm vi và điểm phục hồi thay thế ra sao?

Một bản sao hữu ích cần **đúng phạm vi, nhất quán, còn truy cập được và đã có đường phục hồi kiểm chứng**. Snap snapshot giúp quản lý phần dữ liệu của snap; kế hoạch vận hành phải nối phần ấy với phần mềm, người dùng và tài nguyên ngoài Snap để đạt mục tiêu phục hồi thực tế.
