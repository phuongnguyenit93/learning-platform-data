# Phân biệt sao lưu đầy đủ, tăng dần, đồng bộ và snapshot

## Mục tiêu

Sau bài này, bạn có thể chọn cách bảo vệ dữ liệu cho máy trạm hoặc máy chủ Ubuntu, giải thích cần những gì để phục hồi và nhận ra vì sao một bản đồng bộ hay snapshot cục bộ chưa đủ để đối phó với hỏng ổ đĩa.

Các ví dụ chỉ dùng dữ liệu giả trong thư mục tạm. Đây không phải quy trình sao lưu toàn bộ máy, phục hồi hệ điều hành đang chạy hoặc thao tác trên hệ thống sản xuất.

## 1. Bốn khái niệm không nằm trên cùng một trục

- **Sao lưu đầy đủ (full backup)** và **sao lưu tăng dần (incremental backup)** mô tả lượng dữ liệu được ghi ở từng lần sao lưu và quan hệ phụ thuộc khi phục hồi.
- **Đồng bộ (synchronization)** mô tả việc đưa dữ liệu ở một nơi về gần hoặc giống trạng thái ở nơi khác. Nó không tự quy định lịch sử phiên bản.
- **Snapshot** là trạng thái tại một thời điểm của một đối tượng lưu trữ, chẳng hạn subvolume hoặc logical volume. Cơ chế cụ thể phụ thuộc tầng lưu trữ.

Vì thế, một giải pháp có thể đồng thời chụp snapshot để cố định nguồn, sao lưu tăng dần từ snapshot và chuyển bản sao sang kho độc lập. Không cần chọn duy nhất một trong bốn.

Trước khi chọn công cụ, hãy trả lời hai câu hỏi:

1. **Muốn quay lại thời điểm nào?** Một bản dữ liệu mới nhất khác với một lịch sử gồm nhiều thời điểm.
2. **Cần sống sót sau sự cố nào?** Xóa nhầm tệp, nâng cấp lỗi, mất máy và mất cả địa điểm là những yêu cầu khác nhau.

Tài liệu Ubuntu khuyến nghị có bản sao quan trọng ở địa điểm khác để phòng thảm họa; một thư mục khác trên cùng ổ đĩa không đáp ứng mục tiêu đó. [Ubuntu Server: Backups and version control](https://ubuntu.com/server/docs/how-to/backups/)

## 2. Bảng so sánh nhanh

| Tiêu chí | Full backup | Incremental backup | Đồng bộ một chiều, không lưu phiên bản | Snapshot cục bộ dùng chia sẻ khối |
|---|---|---|---|---|
| Mục tiêu trực tiếp | Lưu toàn bộ phạm vi đã chọn | Lưu thay đổi so với mốc trước theo công cụ | Cập nhật đích theo nguồn | Giữ trạng thái tại một thời điểm |
| Mỗi lần thường ghi gì? | Toàn bộ dữ liệu được chọn | Dữ liệu mới/đổi và thông tin cần dựng lại trạng thái | Tệp/khối cần cập nhật; có thể truyền cả thao tác xóa | Metadata ban đầu, rồi giữ các khối cần cho lịch sử |
| Giữ được bản cũ? | Có, nếu không ghi đè/xóa bản cũ | Có, khi giữ đủ dữ liệu và quan hệ phụ thuộc | Không mặc nhiên | Có trong giới hạn snapshot được giữ |
| Phục hồi về mốc mong muốn | Chọn bản full tương ứng | Dùng full nền và các phần phụ thuộc | Thường chỉ lấy trạng thái đích hiện tại | Đọc hoặc rollback theo cơ chế của nền tảng |
| Khi ổ chứa nguồn hỏng | Phụ thuộc nơi đặt bản sao | Phụ thuộc nơi đặt chuỗi/kho sao lưu | Có thể hữu ích nếu đích độc lập | Thường không cứu được nếu cùng ổ/pool đã mất |

“Thường” không phải bảo đảm về tốc độ hay dung lượng. Nén, chống trùng lặp, số lượng tệp, tốc độ thiết bị và thiết kế kho sao lưu có thể thay đổi kết quả.

## 3. Sao lưu đầy đủ và tăng dần: khác nhau ở đường phục hồi

### 3.1. Full là đầy đủ trong phạm vi đã chọn

Nếu chỉ chọn một thư mục dự án, full backup chứa toàn bộ dữ liệu thuộc thư mục đó, không tự bao gồm phân vùng khởi động, cấu hình mạng, tài khoản hay dữ liệu cơ sở dữ liệu nằm ngoài nó.

Một archive mới chứa toàn bộ phạm vi dễ hình dung và dễ phục hồi. Đổi lại, tạo nhiều bản full độc lập thường đọc và lưu nhiều dữ liệu lặp lại. Đừng nhầm “đầy đủ” với “ảnh đĩa có thể khởi động”.

Ubuntu minh họa cách đóng gói nhiều tệp bằng `tar`, lưu archive tại đích riêng và thử giải nén sang thư mục khác. [Ubuntu Server: Backup with shell scripts](https://ubuntu.com/server/docs/how-to/backups/back-up-using-shell-scripts/)

### 3.2. Incremental giảm dữ liệu ghi mới nhưng tạo phụ thuộc

Với chuỗi tăng dần đơn giản:

~~~text
F0 ── I1 ── I2 ── I3
│
└─ F0: bản nền đầy đủ
   I1: thay đổi sau F0
   I2: thay đổi sau I1
   I3: thay đổi sau I2

Muốn dựng trạng thái ở I3: F0 → I1 → I2 → I3
~~~

Không được chỉ giải nén I3 rồi cho rằng đã có toàn bộ dữ liệu. Trong mô hình chuỗi này, mất I1 làm việc dựng lại đầy đủ các mốc phía sau không còn được bảo đảm.

Công cụ hiện đại có thể trình bày mỗi mốc như một bản đầy đủ, dù bên trong dùng khối chống trùng lặp. Khi đó phần mềm quản lý phụ thuộc, không nhất thiết bắt người vận hành áp dụng từng archive thủ công.

**Incremental không đồng nghĩa “chỉ lưu vài byte vừa sửa”.** Công cụ theo tệp có thể phải lưu lại cả một tệp lớn khi tệp đó đổi. Công cụ theo khối có đơn vị thay đổi khác.

GNU `tar --listed-incremental` lưu thêm metadata để phục hồi trạng thái, bao gồm xử lý tệp đã bị xóa. Nó dùng tệp trạng thái để quyết định lần tạo archive sau cần ghi gì. [GNU tar Manual, §5.2](https://www.gnu.org/software/tar/manual/tar.pdf#page=98)

### 3.3. Phân biệt thêm với differential

**Sao lưu vi sai (differential)** lưu thay đổi kể từ bản full nền, không phải kể từ lần incremental gần nhất. Ví dụ khái niệm:

~~~text
Incremental: F0 + I1 + I2 + I3
Differential: F0 + D3
~~~

D3 tích lũy thay đổi sau F0 nên thường lớn dần trong một chu kỳ. Cần hiểu mốc tham chiếu của công cụ, không chỉ nhìn nhãn “tăng dần”. GNU tar còn có khái niệm cấp sao lưu; việc dùng lại hay sao chép tệp trạng thái ảnh hưởng mốc tham chiếu. [GNU tar Manual, §5.2–5.3](https://www.gnu.org/software/tar/manual/tar.pdf#page=99)

## 4. Đồng bộ: trạng thái mới nhất không phải lịch sử

Xét `rsync` một chiều từ nguồn sang đích:

- Tệp cùng tên có thể được cập nhật, làm mất nội dung cũ ở đích.
- Mặc định, tệp chỉ có ở đích không tự bị xóa.
- Khi thêm `--delete`, tệp dư ở các thư mục đích được đồng bộ có thể bị xóa.
- `--dry-run` chỉ xem trước, không thực hiện thay đổi.
- Dấu `/` cuối đường dẫn nguồn có ý nghĩa: `source/` là đồng bộ **nội dung** thư mục.

`rsync` có thể tối ưu truyền phần khác biệt, nhưng tối ưu truyền dữ liệu không tự tạo lịch sử sao lưu. Tùy chọn `-a` cũng không có nghĩa “giữ mọi metadata”; chẳng hạn ACL, extended attributes và hard link cần lựa chọn phù hợp. [Tài liệu rsync chính thức](https://download.samba.org/pub/rsync/rsync.1)

Ví dụ, bạn sửa nhầm một cấu hình nhưng chưa phát hiện. Nếu lần đồng bộ tiếp theo thay cấu hình đúng ở đích bằng bản sai, hai nơi cùng sai. Đặt đích trên máy khác giúp tách thiết bị, nhưng vẫn không tự giải quyết mất phiên bản cũ.

Đồng bộ phù hợp để phân phối dữ liệu hoặc chuẩn bị bản sao mới nhất. Muốn dùng nó trong hệ thống sao lưu, cần thêm cơ chế phiên bản, thời hạn giữ bản và kiểm tra phục hồi.

## 5. Snapshot: quay lại nhanh nhưng phải hiểu phạm vi

### 5.1. Cơ chế và giới hạn

Với Btrfs, snapshot và subvolume nguồn ban đầu chia sẻ các khối dữ liệu. Ghi mới theo cơ chế copy-on-write giúp giữ trạng thái cũ mà không sao chép toàn bộ dữ liệu ngay khi chụp.

Nếu khối dùng chung bị hỏng hoặc cả thiết bị bị mất, snapshot cùng nơi cũng bị ảnh hưởng. Snapshot Btrfs còn không tự chụp đệ quy nội dung các subvolume lồng bên trong. [Btrfs: btrfs-subvolume](https://btrfs.readthedocs.io/en/stable/btrfs-subvolume.html)

Dung lượng lúc tạo thường nhỏ, không có nghĩa snapshot miễn phí mãi mãi. Khi nguồn thay đổi, các khối cũ vẫn phải được giữ nếu snapshot còn tham chiếu. Giữ nhiều mốc có thể gây áp lực dung lượng.

Snapshot lưu trạng thái filesystem, không tự hiểu giao dịch của ứng dụng. Với cơ sở dữ liệu hay máy ảo, cần cơ chế sao lưu nhất quán do ứng dụng hỗ trợ hoặc quy trình phối hợp ghi dữ liệu. [Oracle Linux: Managing Subvolumes and Snapshots](https://docs.oracle.com/en/operating-systems/oracle-linux/8/btrfs/btrfs-ManagingSubvolumesandSnapshots.html)

### 5.2. Trên Ubuntu, không suy từ tên hệ điều hành

Snapshot có thể nằm ở filesystem như Btrfs, ở tầng logical volume như LVM hoặc ở nền tảng máy ảo. Không phải cứ có một thư mục trên Ubuntu là có thể chụp snapshot cho nó. Cần xác định đối tượng và tầng lưu trữ thật; Btrfs subvolume snapshot không giống LVM block-level snapshot. [Btrfs: phạm vi subvolume và LVM](https://btrfs.readthedocs.io/en/stable/btrfs-subvolume.html)

Đừng coi rollback snapshot là phục hồi toàn bộ dịch vụ. Quay lại filesystem gốc nhưng không quay lại dữ liệu ở volume khác có thể tạo trạng thái lệch nhau. Đây là lý do phải xác định ranh giới phục hồi trước khi nâng cấp gói hoặc bản LTS.

## 6. Ví dụ tính toán đã giải: chọn cách giữ ba mốc

### Dữ kiện giả định

Một thư mục dữ liệu có tổng kích thước **100 GiB** ở cả ba mốc:

- T0: trạng thái ban đầu.
- T1: một nhóm tệp có tổng kích thước **5 GiB** được thay nội dung, không đổi kích thước.
- T2: nhóm tệp khác, không trùng nhóm T1, tổng kích thước **2 GiB** được thay nội dung, không đổi kích thước.
- Không thêm hoặc xóa tệp trong ví dụ tính toán này.
- Công cụ tăng dần theo tệp lưu toàn bộ các tệp thay đổi. Bỏ qua metadata, nén và chống trùng lặp.

### Lời giải

| Cách giữ dữ liệu | Phần lưu ở T0 | Phần mới ở T1 | Phần mới ở T2 | Dữ liệu được giữ sau T2 |
|---|---:|---:|---:|---:|
| Full ở mỗi mốc, giữ cả ba | 100 GiB | 100 GiB | 100 GiB | 300 GiB |
| Full rồi incremental nối tiếp | 100 GiB | 5 GiB | 2 GiB | 107 GiB |
| Full rồi differential, giữ cả D1 và D2 | 100 GiB | 5 GiB | 7 GiB | 112 GiB |
| Một mirror chỉ giữ hiện tại | 100 GiB | Cập nhật đích | Cập nhật đích | 100 GiB, không giữ ba phiên bản |

Incremental tiết kiệm so với ba full trong giả định này:

~~~text
300 − (100 + 5 + 2) = 193 GiB
~~~

Để phục hồi T2:

- Full: cần F2.
- Incremental nối tiếp: cần F0, I1 và I2 theo thứ tự.
- Differential: cần F0 và D2; không cần D1.
- Mirror hiện tại: có thể lấy trạng thái T2, nhưng không đủ dữ liệu để dựng lại T0 hoặc T1.

Không thể suy dung lượng snapshot từ bảng trên: cần biết số khối thực sự thay đổi, cơ chế chia sẻ và các mốc còn tham chiếu. Cũng không thể suy thời gian phục hồi chỉ từ tổng GiB; còn phải đo tốc độ đọc, áp dụng metadata và khởi động ứng dụng.

## 7. Thực hành minh họa: archive tăng dần và mirror

### 7.1. Điều kiện và ranh giới an toàn

Dùng Bash trên Ubuntu với GNU `tar`, `rsync` và các tiện ích dòng lệnh thông thường đã có sẵn. Nếu thiếu công cụ, dừng bài lab để chuẩn bị môi trường riêng.

Toàn bộ dữ liệu dưới đây được tạo mới trong `/tmp/linux-backup-compare.XXXXXX`. Không dùng `sudo`, không chọn `/`, `/etc`, `/home` hoặc dữ liệu thật làm nguồn/đích. Không thay đường dẫn phục hồi bằng thư mục đang có dữ liệu quan trọng.

`tar` khi giải nén incremental có thể loại bỏ tệp để dựng lại trạng thái cũ. Chỉ dùng các thư mục phục hồi mới của lab. GNU tar mô tả cách dùng `--listed-incremental=/dev/null` lúc giải nén vì metadata phục hồi đã nằm trong archive. [GNU tar Manual, §5.2: extraction](https://www.gnu.org/software/tar/manual/tar.pdf#page=100)

### 7.2. Tạo F0, thay đổi nguồn rồi tạo I1

Chạy các khối của lab trong cùng một phiên Bash. Đây là ví dụ để người học tự thực hiện, không phải kết quả đã chạy trên máy của bạn.

~~~bash
command -v tar
command -v rsync

lab=$(mktemp -d /tmp/linux-backup-compare.XXXXXX) || exit 1
printf 'Thu muc lab: %s\n' "$lab"

mkdir -p "$lab"/{source,archives,mirror,restore-t0,restore-t1,removed}
printf 'mode=demo-v1\n' > "$lab/source/app.conf"
printf 'noi dung cu\n' > "$lab/source/old.txt"

# state.snar chua ton tai: lan nay tao ban nen day du.
tar --create --listed-incremental="$lab/state.snar" \
    --file="$lab/archives/F0.tar" --directory="$lab/source" .
rsync -a "$lab/source/" "$lab/mirror/"

# Tach moc thoi gian, sau do sua, them va loai mot tep khoi nguon.
sleep 1
printf 'mode=demo-v2\nextra=yes\n' > "$lab/source/app.conf"
printf 'tep moi\n' > "$lab/source/new.txt"
mv "$lab/source/old.txt" "$lab/removed/old.txt"

# Dung lai cung state.snar de tao incremental ke tiep.
tar --create --listed-incremental="$lab/state.snar" \
    --file="$lab/archives/I1.tar" --directory="$lab/source" .
~~~

Kiểm tra mã thoát của từng lệnh; nếu có lỗi, dừng và không coi archive đó là thành công.

`state.snar` là **tệp trạng thái của GNU tar**, không phải snapshot filesystem. Giữ nó ngoài cây nguồn; lần tạo archive thành công sẽ cập nhật nó. Không dùng chung tệp trạng thái cho những chuỗi độc lập. Mất tệp này ảnh hưởng việc tiếp tục chuỗi, còn phục hồi các archive đã có dùng metadata bên trong archive. [GNU tar Manual, §5.2](https://www.gnu.org/software/tar/manual/tar.pdf#page=98)

### 7.3. Dựng lại hai thời điểm để tự đối chiếu

~~~bash
tar --extract --listed-incremental=/dev/null \
    --file="$lab/archives/F0.tar" --directory="$lab/restore-t0"

tar --extract --listed-incremental=/dev/null \
    --file="$lab/archives/F0.tar" --directory="$lab/restore-t1"
tar --extract --listed-incremental=/dev/null \
    --file="$lab/archives/I1.tar" --directory="$lab/restore-t1"

cat "$lab/restore-t0/app.conf"
cat "$lab/restore-t1/app.conf"

test -f "$lab/restore-t0/old.txt" && printf 'T0 con old.txt\n'
test ! -e "$lab/restore-t1/old.txt" && printf 'T1 khong con old.txt\n'
diff -r "$lab/source" "$lab/restore-t1"
~~~

Kết quả kỳ vọng:

- `restore-t0/app.conf` chứa `mode=demo-v1`; `old.txt` vẫn có ở T0.
- `restore-t1/app.conf` chứa `mode=demo-v2` và `extra=yes`.
- `restore-t1` có `new.txt`, không còn `old.txt`.
- `diff -r` không in khác biệt và trả mã 0.

`diff` ở đây kiểm tra tên và nội dung trong bộ dữ liệu đơn giản; nó không chứng minh đã phục hồi đúng ACL, chủ sở hữu hay mọi thuộc tính của hệ thống thật.

### 7.4. Quan sát vì sao mirror mất lịch sử

Trước hết chỉ xem trước:

~~~bash
rsync -a --dry-run --itemize-changes --delete \
    "$lab/source/" "$lab/mirror/"
~~~

Đầu ra cần thể hiện cập nhật `app.conf`, thêm `new.txt` và dự kiến xóa `old.txt` ở mirror. Chỉ trong thư mục lab vừa tạo, sau khi đối chiếu đúng hai đường dẫn, mới thực hiện:

~~~bash
rsync -a --itemize-changes --delete "$lab/source/" "$lab/mirror/"
diff -r "$lab/source" "$lab/mirror"
~~~

Mirror bây giờ giống nguồn T1 về nội dung trong lab; bản `app.conf` cũ và `old.txt` không còn ở mirror. F0 vẫn cho phép đọc trạng thái T0. Nếu bỏ `--delete`, `old.txt` có thể còn sót ở đích, nhưng đó cũng không phải một lịch sử phiên bản có quản lý.

Giữ thư mục tạm để kiểm tra nếu cần. Lab này không tạo bản sao độc lập về thiết bị và dữ liệu trong `/tmp` có thể bị dọn tự động; không dùng nó làm nơi lưu bản sao lâu dài.

## 8. Chọn phối hợp theo yêu cầu phục hồi

| Nhu cầu | Cách tiếp cận hợp lý |
|---|---|
| Lấy lại một tài liệu bị sửa nhầm vài ngày trước | Sao lưu có lịch sử và thời hạn giữ đủ dài |
| Dựng bản dữ liệu mới nhất trên máy khác | Đồng bộ, kèm cơ chế phiên bản nếu cần quay lui |
| Quay lại trước một thay đổi hệ thống | Snapshot đúng phạm vi, cùng bản sao lưu độc lập |
| Phục hồi khi mất máy hoặc ổ đĩa | Kho sao lưu trên thiết bị/địa điểm độc lập |
| Dữ liệu lớn, thay đổi ít, cửa sổ sao lưu ngắn | Xem xét incremental, nhưng đo cả đường phục hồi |

Hai mục tiêu cần định nghĩa trước:

- **RPO**: khoảng mất dữ liệu tối đa chấp nhận được, tính lùi từ sự cố đến mốc dữ liệu phục hồi.
- **RTO**: thời gian tối đa chấp nhận được để đưa dịch vụ hoạt động trở lại.

Ví dụ tự đặt yêu cầu: nếu chỉ chấp nhận mất tối đa một giờ dữ liệu, một bản sao mỗi đêm không đáp ứng được. Nếu cần hoạt động lại trong 30 phút, chuỗi incremental dài phải được thử phục hồi và đo thời gian, không chỉ đo thời gian chạy backup.

## 9. Checklist trước khi tin rằng có thể phục hồi

1. **Phạm vi:** dữ liệu, cấu hình và thành phần liên quan nào đã được đưa vào? Có phần nằm ngoài volume/subvolume được chọn không?
2. **Nhất quán:** dữ liệu đang ghi có được ứng dụng phối hợp để chụp/sao lưu đúng trạng thái không?
3. **Phụ thuộc:** có đủ full nền, incremental, catalog, khóa giải mã và công cụ phục hồi không?
4. **Lịch sử:** bản cũ được giữ bao lâu, và người dùng có đủ thời gian phát hiện lỗi trước khi bản đúng hết hạn không?
5. **Độc lập:** sự cố thiết bị, tài khoản hoặc địa điểm có thể xóa cả nguồn lẫn bản sao không?
6. **Kiểm chứng:** đã phục hồi thử vào đích riêng, mở được dữ liệu và đo thời gian chưa?

Việc liệt kê được archive hoặc thấy dung lượng khác 0 không thay thế được thử phục hồi. Ubuntu nhấn mạnh phục hồi một tệp là phép thử tốt hơn chỉ xem danh sách archive. [Ubuntu Server: Restoring from the archive](https://ubuntu.com/server/docs/how-to/backups/back-up-using-shell-scripts/#restoring-from-the-archive)

## Kết luận

Full đơn giản hóa việc lấy lại một mốc; incremental giảm phần dữ liệu sao lưu mới nhưng phải quản lý phụ thuộc. Đồng bộ giúp giữ đích cập nhật, không tự giữ lịch sử. Snapshot giúp giữ trạng thái cục bộ nhanh, không tự tạo bản sao độc lập. Thiết kế tốt bắt đầu từ sự cố cần vượt qua và kết thúc bằng một lần phục hồi thử thành công.
