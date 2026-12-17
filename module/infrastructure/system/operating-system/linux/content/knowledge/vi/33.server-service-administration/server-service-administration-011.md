# Tổ chức cấu hình, dữ liệu và quy trình bảo trì máy chủ

## 1. Mục tiêu và phạm vi

Một máy chủ dễ vận hành phải trả lời được bốn câu hỏi: cấu hình nào đang có hiệu lực, dữ liệu nào cần giữ, ai được sửa từng phần và làm sao quay về trạng thái tốt khi bảo trì thất bại.

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này dùng Ubuntu với systemd để xây dựng cách tổ chức đó. Sau bài học, bạn có thể:

- Phân biệt cấu hình, chương trình, trạng thái lâu dài, cache, nhật ký và dữ liệu tạm.
- Quy định chủ sở hữu, quyền truy cập và phạm vi sao lưu cho một dịch vụ.
- Lập quy trình thay đổi có kiểm tra trước, tiêu chí thành công và đường lui.
- Thực hành vòng tạo dịch vụ, sao lưu, thay đổi và khôi phục cấu hình trên một máy lab.

Ví dụ dùng Ubuntu Server 22.04/24.04 LTS và tài khoản có quyền `sudo`. Chỉ thực hiện trên máy bạn sở hữu hoặc được phép quản trị. Dịch vụ lab không mở cổng mạng, không quét máy khác và không sửa SSH, tường lửa hay cấu hình mạng. Không áp dụng nguyên xi các bước dừng dịch vụ cho máy đang phục vụ người dùng.

## 2. Tách các thành phần theo vòng đời

### 2.1. Bản đồ thư mục

| Thành phần | Vị trí thường gặp | Ý nghĩa |
|---|---|---|
| Cấu hình máy | `/etc/<dịch-vụ>/` | Tham số do quản trị viên quản lý |
| Chương trình cài thủ công | `/usr/local/bin/`, `/usr/local/sbin/` | Tách khỏi file thuộc gói hệ thống |
| Phần mềm bổ sung đóng thành cây riêng | `/opt/<ứng-dụng>/` | Theo cách đóng gói của nhà cung cấp |
| Trạng thái lâu dài | `/var/lib/<dịch-vụ>/` | Dữ liệu nội bộ cần tồn tại qua khởi động lại |
| Nội dung được phục vụ | `/srv/<dịch-vụ>/` | Nội dung đặc thù của hệ thống |
| Cache | `/var/cache/<dịch-vụ>/` | Có thể tái tạo theo thiết kế ứng dụng |
| Nhật ký dạng file | `/var/log/` | Bằng chứng vận hành |
| Trạng thái đang chạy | `/run/<dịch-vụ>/` | Socket, PID, dữ liệu không bền vững |
| File tạm | `/tmp/`, `/var/tmp/` | Không dùng làm nơi giữ dữ liệu chính |

Đây là cách phân loại theo [Filesystem Hierarchy Standard 3.0](https://www.debian.org/doc/packaging-manuals/fhs/fhs-3.0.html), không phải yêu cầu di chuyển mọi ứng dụng về cùng một mẫu. Với dịch vụ có sẵn, ưu tiên cấu trúc được gói và tài liệu của ứng dụng hỗ trợ.

Một hệ thống thực tế có thể dùng volume hoặc mount riêng cho dữ liệu. Đường dẫn đẹp chưa đủ: nếu volume không được gắn đúng lúc, ứng dụng có thể ghi nhầm vào thư mục trên ổ hệ thống. Runbook cần ghi cả điểm mount và cách xác minh nó.

### 2.2. Quyết định bằng câu hỏi

- **Có mất được không?** Bản ghi nghiệp vụ thường không thể tái tạo; thumbnail có thể tạo lại nếu còn ảnh gốc.
- **Có phải đầu vào do quản trị viên quyết định không?** Nếu có, quản lý như cấu hình, không để ứng dụng tự sửa tùy ý.
- **Có chỉ đúng trong một lần chạy không?** Socket và PID cũ không nên được phục hồi như dữ liệu nghiệp vụ.
- **Ai tạo lại nó?** Chỉ gọi một thư mục là cache khi đã biết ứng dụng tái tạo được và có đủ tài nguyên để làm việc đó.
- **Có chứa thông tin nhạy cảm không?** Cả file cấu hình, bản sao lưu và nhật ký đều có thể cần hạn chế quyền.

Ví dụ: thư mục upload của người dùng không phải cache dù tên thư mục là `cache-upload`. Quyết định sao lưu phải dựa trên nội dung và hợp đồng của ứng dụng, không dựa riêng vào tên.

### 2.3. Ghi một hồ sơ dịch vụ tối thiểu

Mẫu sau là quy ước vận hành đề xuất; lưu ở hệ thống tài liệu nội bộ được kiểm soát truy cập:

```text
Dịch vụ: lab-report
Chủ sở hữu vận hành: nhóm quản trị máy lab
Mục đích: tạo báo cáo văn bản cục bộ
Unit: lab-report.service; chạy thủ công
Chương trình: /usr/local/sbin/lab-report
Cấu hình: /etc/lab-report/lab-report.conf
Trạng thái: /var/lib/lab-report/latest.txt
Nhật ký: systemd journal
Tài khoản chạy: lab-report
Kiểm tra thành công: Result=success, ExecMainStatus=0, file có nhãn đúng
Đường lui: khôi phục file cấu hình đã sao lưu, chạy lại và kiểm tra đầu ra
```

Với máy sản xuất, bổ sung phiên bản ứng dụng, nguồn cài APT/Snap/thủ công, phụ thuộc, nơi giữ bí mật, người nhận cảnh báo, thời gian bảo trì và bằng chứng khôi phục gần nhất. Không ghi mật khẩu trực tiếp vào hồ sơ.

## 3. Quản lý cấu hình và quyền ghi

### 3.1. Tách cấu hình gói với thay đổi cục bộ

Unit do gói cung cấp có thể nằm dưới `/usr/lib/systemd/system/` hoặc `/lib/systemd/system/` tùy hệ thống. Không sửa trực tiếp file của gói để tùy biến lâu dài. Với unit có sẵn, thường dùng `systemctl edit <tên-unit>` để tạo drop-in dưới `/etc/systemd/system/<tên-unit>.d/`.

`/etc/systemd/system/` ưu tiên hơn `/run/systemd/system/`, rồi đến vị trí unit của nhà cung cấp trong trường hợp thông thường. Khi có nhiều drop-in, thứ tự và kiểu chỉ thị còn ảnh hưởng cách ghi đè hoặc cộng dồn; không suy đoán từ một file riêng lẻ. Xem [systemd.unit](https://www.freedesktop.org/software/systemd/man/254/systemd.unit.html).

Các lệnh đọc hữu ích, thay `lab-report.service` bằng đúng unit cần kiểm tra:

```bash
systemctl cat lab-report.service
systemctl show lab-report.service -p FragmentPath -p DropInPaths
systemctl show lab-report.service -p User -p Group -p ExecStart
```

Một bản unit đầy đủ đặt trong `/etc` có thể che bản của gói, kể cả thay đổi mới từ lần nâng cấp sau. Chọn drop-in nhỏ, có giải thích lý do, khi chỉ cần đổi vài tham số.

### 3.2. Quyền tối thiểu và cấu hình có phiên bản

Quy ước phù hợp cho một dịch vụ tự triển khai:

- Quản trị viên sở hữu chương trình và cấu hình. Tài khoản chạy dịch vụ chỉ đọc hoặc thực thi chúng.
- Tài khoản dịch vụ chỉ ghi vào vùng trạng thái cần thiết, không có quyền sửa unit hay chương trình của chính nó.
- Tách tài khoản giữa các dịch vụ không cần chia sẻ dữ liệu.
- Đặt quyền cụ thể cho từng file/thư mục. Không chữa lỗi bằng `chmod -R 777` hoặc `chown -R` cả cây `/etc`, `/var`.
- Kiểm tra quyền đi xuyên các thư mục cha, không chỉ quyền của file cuối.
- Quản lý cấu hình không chứa bí mật bằng lịch sử phiên bản hoặc công cụ triển khai. Bản triển khai phải gắn được với một thay đổi đã duyệt.
- Giữ bí mật trong cơ chế phù hợp với ứng dụng, tách khỏi kho cấu hình và log. Biến môi trường không phải kênh giữ bí mật an toàn; systemd có cơ chế credentials cho trường hợp được hỗ trợ. Xem [systemd.exec](https://www.freedesktop.org/software/systemd/man/249/systemd.exec.html).

Phân quyền Linux chỉ là một lớp. AppArmor, mount chỉ đọc và sandbox của unit cũng có thể chặn thao tác. Khi gặp `Permission denied`, tìm lớp nào từ chối trước khi nới quyền.

### 3.3. Phân biệt ba thao tác dễ nhầm

| Thay đổi | Thao tác cần cân nhắc |
|---|---|
| Sửa unit hoặc drop-in systemd | Kiểm tra unit, rồi `systemctl daemon-reload`; sau đó áp dụng lại cho dịch vụ khi cần |
| Sửa cấu hình của ứng dụng | Chạy công cụ kiểm tra của ứng dụng; reload nếu được hỗ trợ, nếu không thì restart theo kế hoạch |
| Sửa nội dung file `EnvironmentFile=` | Tiến trình mới đọc giá trị mới; tiến trình đang chạy không tự đổi môi trường |

`daemon-reload` chỉ nạp lại định nghĩa của systemd, không đồng nghĩa ứng dụng đã đọc cấu hình mới. `reload` phụ thuộc khả năng của dịch vụ; `restart` có thể làm gián đoạn công việc. `enable` điều khiển cách kích hoạt theo cấu hình cài đặt, không thay cho một phép thử chức năng. Đối chiếu [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## 4. Dữ liệu, sao lưu và khả năng phục hồi

### 4.1. Lập danh mục trước khi chọn công cụ

| Nhóm | Chính sách cần quyết định |
|---|---|
| Cấu hình, unit, script cục bộ | Có bản khôi phục và lịch sử thay đổi |
| Cơ sở dữ liệu, upload, hàng đợi cần giữ | Sao lưu nhất quán bằng cơ chế phù hợp ứng dụng |
| Khóa, chứng thư, thông tin xác thực | Bảo vệ riêng, giới hạn người đọc và quyền giải mã |
| Log | Thời gian lưu, dung lượng, nơi chuyển tiếp và quyền đọc |
| Cache, PID, socket | Thường không phục hồi; xác nhận cách tái tạo |
| Gói và phiên bản phần mềm | Ghi nguồn, phiên bản và cách dựng lại môi trường |

Chép file của một cơ sở dữ liệu đang ghi không tự tạo ra bản sao hợp lệ. Cần dump, cơ chế backup online, hoặc dừng/đóng băng ghi theo tài liệu của chính cơ sở dữ liệu. Snapshot ổ đĩa cũng cần xét tính nhất quán ứng dụng.

Quy định hai mục tiêu trước khi bảo trì:

- **RPO**: có thể chấp nhận mất tối đa bao nhiêu dữ liệu theo thời gian.
- **RTO**: cần đưa dịch vụ trở lại trong bao lâu.

Ví dụ đề xuất: một công cụ báo cáo có thể tái tạo toàn bộ sẽ có nhu cầu khác dịch vụ nhận giao dịch liên tục. Không lấy một lịch sao lưu chung để thay cho việc xác định mức mất dữ liệu chấp nhận được.

### 4.2. Kiểm chứng bản sao

Một file archive tồn tại chưa chứng minh phục hồi được. Hãy ghi nhận kết quả tạo archive, kiểm tra danh sách file, giải nén thử sang nơi cách ly và thử ứng dụng đọc dữ liệu phục hồi. Ubuntu minh họa cả tạo archive lẫn phục hồi sang thư mục khác trong [hướng dẫn sao lưu bằng shell](https://ubuntu.com/server/docs/how-to/backups/back-up-using-shell-scripts/).

Trong quy trình đề xuất cho máy sản xuất:

1. Có bản sao tách khỏi máy hoặc miền lỗi của ổ đang phục vụ.
2. Bảo vệ nội dung và khóa giải mã; hạn chế quyền xóa bản sao.
3. Có lịch giữ và luân phiên bản sao phù hợp RPO.
4. Thử phục hồi định kỳ, gồm quyền sở hữu, UID/GID, ACL, thuộc tính mở rộng và phiên bản ứng dụng.
5. Đo thời gian phục hồi, không chỉ thời gian sao lưu.

Bản sao trong `/var/backups` trên cùng máy thuận tiện cho lab và hoàn tác nhanh, nhưng không bảo vệ khi cả máy hoặc ổ đĩa mất.

## 5. Quy trình bảo trì có điểm dừng rõ ràng

Đây là runbook mẫu do bài học đề xuất. Điều chỉnh theo dịch vụ, mức độ ảnh hưởng và quyền được giao.

| Giai đoạn | Việc cần làm | Điều kiện để đi tiếp |
|---|---|---|
| Xác định phạm vi | Nêu lý do, file/gói sẽ đổi, người chịu trách nhiệm, ảnh hưởng | Không có thay đổi ngoài phạm vi đã được phép |
| Thu thập đường cơ sở | Ghi phiên bản, unit hiệu lực, dung lượng, trạng thái và phép thử chức năng | Phân biệt được lỗi có sẵn với lỗi mới |
| Chuẩn bị đường lui | Sao lưu, xác nhận nơi phục hồi, kiểm tra tương thích dữ liệu | Có cách quay về đã hiểu và đủ thời gian thực hiện |
| Thử trước | Kiểm tra cú pháp, chạy trên lab/staging khi phù hợp | Không còn lỗi chặn đã biết |
| Kiểm soát ghi | Đưa khỏi luồng phục vụ hoặc dừng ghi nếu dịch vụ yêu cầu | Dữ liệu ở trạng thái phù hợp cho thao tác |
| Áp dụng | Đổi từng nhóm nhỏ, ghi lại lệnh và kết quả | Nếu lỗi thì dừng, không tiếp tục chồng thay đổi |
| Xác minh | Trạng thái systemd, log mới, đầu ra thực, phụ thuộc | Phép thử đúng với mục đích dịch vụ đạt |
| Theo dõi và đóng việc | Quan sát một khoảng phù hợp, ghi thay đổi, cập nhật hồ sơ | Không còn dấu hiệu lỗi mới hoặc công việc treo |

Đặt trước điều kiện hoàn tác, chẳng hạn “phép thử đầu ra thất bại sau thay đổi cấu hình và không sửa được trong thời gian cho phép”. Hoàn tác bản chương trình không luôn hoàn tác được lược đồ dữ liệu. Khi có migration, cần đường lui hoặc kế hoạch tiến tới bản sửa tương thích.

Nếu đang quản trị từ xa, thay đổi mạng, SSH hoặc nâng cấp hệ điều hành còn cần đường truy cập cứu hộ đã kiểm chứng. Đó là các công việc riêng, không ghép tùy tiện vào một lần sửa cấu hình dịch vụ nhỏ.

## 6. Ví dụ xuyên suốt: tổ chức một dịch vụ báo cáo cục bộ

### 6.1. Đề bài và trạng thái đích

Dựng `lab-report.service` chạy một lần theo yêu cầu. Mỗi lần chạy, nó đọc nhãn từ cấu hình và cập nhật một file văn bản. Sau đó thực hiện bảo trì đổi nhãn từ `baseline` thành `after-maintenance`, rồi thử khôi phục cấu hình cũ.

Cấu trúc đích:

```text
/etc/lab-report/lab-report.conf          # root quản lý, dịch vụ chỉ đọc
/etc/systemd/system/lab-report.service # root quản lý
/usr/local/sbin/lab-report             # root quản lý, dịch vụ thực thi
/var/lib/lab-report/latest.txt         # lab-report tạo và cập nhật
systemd journal                       # thông báo vận hành
```

Các khối lệnh dưới đây dành cho Bash trên máy lab, chạy từng bước và dừng khi có lỗi. Giữ cùng phiên terminal ở phần sao lưu/khôi phục để các biến còn giá trị.

Trước khi tạo, dùng `getent passwd lab-report`, `getent group lab-report`, `systemctl cat lab-report.service` và kiểm tra các đường dẫn đích. Chỉ tiếp tục khi tên tài khoản, tên group, unit và các đường dẫn riêng của bài chưa được sử dụng. Nếu đã có, dừng để tránh ghi đè dịch vụ không thuộc bài lab.

### 6.2. Tạo tài khoản và cấu hình

```bash
sudo useradd --system --user-group --no-create-home \
  --shell /usr/sbin/nologin lab-report

sudo install -d -o root -g lab-report -m 0750 /etc/lab-report

sudo tee /etc/lab-report/lab-report.conf >/dev/null <<'EOF'
REPORT_LABEL=baseline
EOF

sudo chown root:lab-report /etc/lab-report/lab-report.conf
sudo chmod 0640 /etc/lab-report/lab-report.conf
```

Đây chỉ là một nhãn không bí mật. File dùng cú pháp gán biến của `EnvironmentFile=`, không phải một script để `source` tùy ý.

### 6.3. Tạo chương trình

```bash
sudo install -d -o root -g root -m 0755 /usr/local/sbin

sudo tee /usr/local/sbin/lab-report >/dev/null <<'EOF'
#!/bin/sh
set -eu
: "${STATE_DIRECTORY:?STATE_DIRECTORY is required}"
: "${REPORT_LABEL:?REPORT_LABEL is required}"

tmp=$(mktemp "$STATE_DIRECTORY/.latest.XXXXXX")
trap 'rm -f -- "$tmp"' 0

{
    printf 'label=%s\n' "$REPORT_LABEL"
    printf 'generated_at=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > "$tmp"

chmod 0640 "$tmp"
mv -f -- "$tmp" "$STATE_DIRECTORY/latest.txt"
printf 'report updated\n'
EOF

sudo chown root:root /usr/local/sbin/lab-report
sudo chmod 0755 /usr/local/sbin/lab-report
sudo sh -n /usr/local/sbin/lab-report
```

File tạm được tạo ngay trong thư mục đích, rồi đổi tên để người đọc không thấy bản ghi dở trong lúc thay thế trên cùng filesystem. Đây chưa phải cam kết chịu được mọi sự cố mất điện. Với dữ liệu nghiệp vụ cần bảo đảm bền vững, dùng cơ chế lưu trữ của ứng dụng thay vì xem mẫu shell này là cơ sở dữ liệu.

### 6.4. Khai báo unit và chạy thử

```bash
sudo tee /etc/systemd/system/lab-report.service >/dev/null <<'EOF'
[Unit]
Description=Local maintenance lab report

[Service]
Type=oneshot
User=lab-report
Group=lab-report
EnvironmentFile=/etc/lab-report/lab-report.conf
ExecStart=/usr/local/sbin/lab-report
StateDirectory=lab-report
StateDirectoryMode=0750
UMask=0027
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
StandardOutput=journal
StandardError=journal
EOF

sudo chown root:root /etc/systemd/system/lab-report.service
sudo chmod 0644 /etc/systemd/system/lab-report.service

sudo systemd-analyze verify /etc/systemd/system/lab-report.service
sudo systemctl daemon-reload
sudo systemctl start lab-report.service

systemctl show lab-report.service \
  -p ActiveState -p SubState -p Result -p ExecMainStatus
sudo cat /var/lib/lab-report/latest.txt
sudo journalctl -u lab-report.service -n 20 --no-pager
```

`systemd-analyze verify` giúp phát hiện lỗi unit nhưng không chứng minh chương trình đáp ứng nghiệp vụ. Xem phạm vi kiểm tra trong [systemd-analyze](https://www.freedesktop.org/software/systemd/man/249/systemd-analyze.html).

Ở ví dụ này, `StateDirectory=lab-report` tạo vùng trạng thái dưới `/var/lib`, cấp quyền sở hữu theo tài khoản dịch vụ và truyền đường dẫn qua `STATE_DIRECTORY`. Vùng đó vẫn ghi được khi dùng `ProtectSystem=strict`. Không tự thêm một thư mục dữ liệu cũ vào chỉ thị này nếu chưa xét tác động tới ownership. Cơ chế được mô tả trong [systemd.exec](https://www.freedesktop.org/software/systemd/man/249/systemd.exec.html).

Kết quả mong đợi:

```text
ActiveState=inactive
SubState=dead
Result=success
ExecMainStatus=0
```

Thứ tự các dòng có thể khác. File đầu ra có `label=baseline` và thời điểm UTC của lần chạy. `inactive (dead)` là bình thường với `Type=oneshot` không có `RemainAfterExit=yes`; tiến trình đã làm xong và thoát. Không dùng riêng `is-active` để kết luận lần chạy này thất bại. Xem [systemd.service](https://www.freedesktop.org/software/systemd/man/249/systemd.service.html).

Unit cố ý không có phần `[Install]`, không được `enable` và không kèm timer. Bài học chỉ chạy thủ công, không tạo tác vụ nền ngoài ý muốn.

### 6.5. Tạo và thử bản sao trước bảo trì

Xác nhận lần chạy trước đã xong và không có người khác đang kích hoạt dịch vụ. Với lab này, không có timer hay tiến trình ghi dài hạn.

```bash
sudo systemctl stop lab-report.service
sudo install -d -o root -g root -m 0700 /var/backups/lab-report

backup=$(sudo mktemp /var/backups/lab-report/snapshot.XXXXXX)

sudo tar --acls --xattrs --numeric-owner -cpf "$backup" -C / \
  etc/lab-report \
  etc/systemd/system/lab-report.service \
  usr/local/sbin/lab-report \
  var/lib/lab-report

sudo tar -tf "$backup"
printf 'Backup: %s\n' "$backup"
```

`mktemp` tạo file riêng với quyền hạn chế và tránh trùng tên. Nếu `tar` báo lỗi, dừng bảo trì; một archive dở không được tính là bản sao thành công.

Giải nén thử **archive vừa tự tạo** vào thư mục riêng, không giải nén đè lên `/`:

```bash
restore_dir=$(sudo mktemp -d /var/tmp/lab-report-restore.XXXXXX)

sudo tar --acls --xattrs --numeric-owner -xpf "$backup" -C "$restore_dir"

sudo cmp "$restore_dir/etc/lab-report/lab-report.conf" \
  /etc/lab-report/lab-report.conf

sudo cmp "$restore_dir/var/lib/lab-report/latest.txt" \
  /var/lib/lab-report/latest.txt
```

Hai lệnh `cmp` phải trả mã 0 và không có thông báo khác biệt. Đây là kiểm tra nội dung file của lab; dịch vụ có cơ sở dữ liệu còn cần thử mở và đọc dữ liệu bằng công cụ tương ứng. Khi phục hồi sang máy khác, phải đối chiếu lại UID/GID trước khi dùng ownership số từ archive.

### 6.6. Thay đổi có kiểm chứng

Mở file:

```bash
sudoedit /etc/lab-report/lab-report.conf
```

Thay duy nhất nội dung thành:

```ini
REPORT_LABEL=after-maintenance
```

Chạy lại và kiểm tra:

```bash
sudo systemctl start lab-report.service

systemctl show lab-report.service -p Result -p ExecMainStatus
sudo cat /var/lib/lab-report/latest.txt
sudo journalctl -u lab-report.service --since "5 minutes ago" --no-pager
```

Tiêu chí đạt: kết quả lần chạy thành công, nhãn là `after-maintenance`, timestamp được cập nhật và không có lỗi mới liên quan. Không cần `daemon-reload` ở bước này vì không sửa unit; systemd đọc lại `EnvironmentFile=` khi tạo tiến trình mới.

### 6.7. Thực hành đường lui chỉ cho cấu hình

Để kiểm chứng khả năng hoàn tác, lấy lại file cấu hình từ bản giải nén:

```bash
sudo install -o root -g lab-report -m 0640 \
  "$restore_dir/etc/lab-report/lab-report.conf" \
  /etc/lab-report/lab-report.conf

sudo systemctl start lab-report.service
systemctl show lab-report.service -p Result -p ExecMainStatus
sudo cat /var/lib/lab-report/latest.txt
```

Đầu ra phải trở về `label=baseline` với thời điểm của lần chạy mới. Không chép trả `latest.txt` cũ: mục tiêu ở đây là hoàn tác cấu hình rồi chứng minh chương trình tạo được đầu ra mới, không phải quay lùi toàn bộ dữ liệu.

Ghi lại đường dẫn archive, kết quả kiểm tra và điều đã khôi phục. Các file và tài khoản lab vẫn tồn tại để tiếp tục học; không xóa tự động bản sao hoặc tài khoản khi chưa kiểm tra có còn được dùng hay không.

## 7. Công việc bảo trì định kỳ

### 7.1. Quan sát đúng thứ cần giữ

```bash
systemctl --failed
df -h / /var
df -i / /var
sudo journalctl --disk-usage
sudo journalctl -u lab-report.service -b --no-pager
```

Dung lượng còn trống nhưng hết inode vẫn có thể làm tạo file thất bại. Lệnh `journalctl` có thể lọc theo unit, boot và khoảng thời gian; `--disk-usage` cho biết mức dùng đĩa của journal mà người gọi đọc được. Xem [journalctl](https://www.freedesktop.org/software/systemd/man/249/journalctl.html).

Đừng mặc định journal luôn tồn tại qua reboot. `Storage=` và điều kiện lưu trữ quyết định dùng `/run/log/journal` hay `/var/log/journal`; các tùy chọn như `SystemMaxUse=` kiểm soát dung lượng lưu bền vững. Xem [journald.conf](https://www.freedesktop.org/software/systemd/man/249/journald.conf.html).

Quy trình nội bộ nên quy định thời gian lưu theo nhu cầu chẩn đoán và bảo vệ dữ liệu. Không xóa log đang mở hoặc dọn sạch log để che một lỗi chưa điều tra. Với ứng dụng ghi file, dùng cơ chế xoay log được ứng dụng hỗ trợ và kiểm tra nó mở lại file đúng cách.

### 7.2. Đưa cập nhật vào lịch vận hành

Bảo trì dịch vụ cần xét cả cập nhật hệ điều hành, thư viện và việc khởi động lại. Với Ubuntu, kiểm tra cấu hình `unattended-upgrades` thay vì đoán rằng mọi máy đều có cùng chính sách. Có thể mô phỏng quyết định cập nhật bằng:

```bash
sudo unattended-upgrade -v --dry-run
```

Lệnh không cài các bản cập nhật nhưng có thể ghi log; chỉ dùng khi công cụ đã được cài và có quyền quản trị máy. Cách cấu hình nguồn được phép và kiểm thử được trình bày trong [Ubuntu Server: Automatic updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Trong kế hoạch của bạn, ghi rõ gói nào được cập nhật tự động, khi nào chấp nhận restart/reboot và ai theo dõi lỗi sau cập nhật. Mô phỏng không thay cho kiểm thử ứng dụng và không bảo đảm mọi thay đổi sẽ không gián đoạn. Nâng cấp từ một bản LTS sang LTS khác cần kế hoạch riêng, không xem là cùng thao tác với sửa một file cấu hình.

### 7.3. Không ép Snap theo bố cục của gói APT

Snap có vùng mã và dữ liệu riêng. Ví dụ, dữ liệu hệ thống có thể nằm dưới `/var/snap/<tên>/<revision>/` hoặc `/var/snap/<tên>/common/`; dữ liệu người dùng tương ứng nằm dưới `~/snap/`. Đường `current` là liên kết tới revision hiện hành, không phải toàn bộ dữ liệu cần sao lưu. Xem [Snap: Data locations](https://snapcraft.io/docs/reference/administration/data-locations/).

Vì vậy, hồ sơ dịch vụ phải ghi nguồn cài đặt thực tế. Không tự chuyển dữ liệu Snap vào `/var/lib`, hoặc chỉnh file trong vùng mã chỉ đọc để “chuẩn hóa” máy chủ. Cần dùng cơ chế cấu hình và sao lưu mà ứng dụng cùng cách đóng gói đó hỗ trợ.

## 8. Lỗi thường gặp và hướng xử lý

| Biểu hiện | Cần kiểm tra trước | Tránh làm |
|---|---|---|
| Sửa cấu hình nhưng hành vi không đổi | File thực sự được đọc, drop-in, thứ tự ưu tiên, tiến trình đã nạp lại chưa | Sửa nhiều bản cấu hình cùng lúc |
| `Permission denied` khi ghi dữ liệu | UID/GID, quyền thư mục cha, sandbox, AppArmor, mount | Mở quyền toàn cây |
| Chạy được từ terminal nhưng unit thất bại | Môi trường, đường dẫn tuyệt đối, tài khoản chạy, thư mục làm việc | Cấp root chỉ để thử cho qua |
| Oneshot báo `inactive` | `Result`, `ExecMainStatus`, đầu ra của lần chạy | Xem `inactive` luôn là lỗi |
| Sau reboot mất file | Có dùng nhầm `/run` hoặc thư mục tạm không | Phục hồi socket/PID cũ |
| Nâng cấp làm mất tùy biến | Có sửa file của gói, hoặc cấu hình cục bộ che bản gói không | Chép cả bản cũ đè lại mà không so sánh |
| Có backup nhưng không phục hồi được | Tính nhất quán, key, quyền, phiên bản và thử khôi phục | Chỉ kiểm tra kích thước archive |
| Dịch vụ chạy nhưng nghiệp vụ lỗi | Phép thử chức năng, dữ liệu và phụ thuộc | Chỉ dựa vào trạng thái xanh |

## 9. Tự kiểm tra

### Câu hỏi

1. Dịch vụ tự sửa được chương trình trong `/usr/local/sbin` vì quản trị viên đã `chown` cho tài khoản dịch vụ. Thiết kế này có vấn đề gì?
2. Sau khi đổi `REPORT_LABEL`, người vận hành chỉ chạy `daemon-reload`. Vì sao file báo cáo chưa đổi?
3. Bản sao lab nằm cùng ổ với dữ liệu gốc. Nó giúp tình huống nào và chưa giúp tình huống nào?
4. Cần quay lại nhãn cũ nhưng phải giữ dữ liệu mới. Có nên giải nén toàn archive đè lên `/` không?
5. Khi thấy `Result=success` nhưng file đầu ra mang nhãn sai, có được đóng việc bảo trì chưa?

### Tự đối chiếu

1. Một lỗi trong tiến trình có thể làm thay đổi chương trình sẽ chạy ở lần sau. Để root quản lý mã và cấu hình, chỉ cấp quyền ghi vùng dữ liệu cần thiết.
2. `daemon-reload` nạp định nghĩa unit. Với lab, cần chạy một tiến trình oneshot mới để đọc môi trường và tạo lại báo cáo.
3. Nó giúp hoàn tác thay đổi hoặc lấy lại file cục bộ. Nó chưa bảo vệ khỏi mất toàn bộ ổ/máy, và chưa thay thế bản sao cách ly.
4. Không. Khôi phục có chọn lọc file cấu hình, đặt đúng quyền và thử lại. Khôi phục dữ liệu phải là quyết định riêng.
5. Chưa. Phép thử chức năng chưa đạt; xem lại cấu hình hiệu lực và nội dung đầu ra trước khi kết luận.

## 10. Ghi nhớ

Tổ chức máy chủ bắt đầu từ vòng đời của từng loại file và quyền của từng vai trò. Một thay đổi tốt phải truy ra được nguồn cấu hình, bảo vệ được dữ liệu, kiểm chứng được kết quả và có đường lui phù hợp. Giữ hồ sơ dịch vụ cùng runbook cập nhật quan trọng không kém việc làm cho tiến trình khởi động thành công.
