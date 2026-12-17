# Kiểm tra khả năng giải mã, tính toàn vẹn và thời gian phục hồi định kỳ

Một tác vụ sao lưu kết thúc thành công mới chứng minh rằng phần mềm đã hoàn tất công việc theo cấu hình của nó. Khi xảy ra sự cố, người quản trị còn phải lấy được bản sao, mở được lớp mã hóa, dựng lại dữ liệu đúng và đưa dịch vụ trở lại trong thời gian cho phép.

Bài học này hướng dẫn tổ chức phép thử phục hồi trên Linux, lấy Ubuntu làm môi trường thực hành. Trọng tâm là bằng chứng phục hồi, không phải lựa chọn công cụ sao lưu mới.

## 1. Mục tiêu và phạm vi kiểm tra

Sau bài học, người học có thể:

- Phân biệt kiểm tra tệp sao lưu với kiểm tra khả năng phục hồi dịch vụ.
- Thử giải mã bằng đường lấy bí mật phục hồi đã được phê duyệt, tránh kết quả thuận lợi do bộ nhớ đệm.
- Đối chiếu dữ liệu phục hồi với mốc kiểm tra đáng tin cậy.
- Đo thời gian có ranh giới rõ ràng và ghi nhận kết quả định kỳ.

Một lần kiểm tra nên tách thành các lớp sau:

| Lớp | Câu hỏi phải trả lời | Bằng chứng cần giữ | Chưa chứng minh được |
|---|---|---|---|
| Truy xuất | Có lấy đúng bản sao từ đúng nơi lưu không? | Mã bản sao, vị trí, kích thước, thời điểm dữ liệu | Có khóa để mở |
| Giải mã | Có đọc hết dữ liệu mã hóa bằng bí mật phục hồi không? | Mã thoát và kết quả giải mã hoàn tất | Dữ liệu đủ và ứng dụng dùng được |
| Toàn vẹn | Nội dung khớp mốc được chấp nhận không? | Kết quả đối chiếu hash, kiểm tra cấu trúc và metadata | Dữ liệu hợp lệ về nghiệp vụ |
| Phục hồi | Hệ thống có đạt tiêu chí sử dụng lại không? | Kiểm tra chức năng, thời điểm sẵn sàng, người xác nhận | Những bản sao và tình huống chưa thử |

Không gộp các lớp này thành một cờ “backup OK”. Một bản sao có thể giải mã thành công nhưng thiếu cấu hình; một hệ thống có thể khởi động nhưng dữ liệu cũ hơn mức chấp nhận.

## 2. Đặt tiêu chí trước khi bắt đầu

### 2.1. RTO và RPO

**RTO, Recovery Time Objective**, là mục tiêu về thời gian phục hồi. Nó liên quan đến khoảng thời gian các thành phần hệ thống có thể ở trong quá trình phục hồi trước khi ảnh hưởng không chấp nhận được đến hoạt động. Chủ dịch vụ và nhóm vận hành cần thống nhất mốc bắt đầu, kết thúc khi áp dụng vào phép thử. [Định nghĩa RTO của NIST](https://csrc.nist.gov/glossary/term/Recovery_Time_Objective).

**RPO, Recovery Point Objective**, xác định mốc dữ liệu cần phục hồi sau sự cố. Khi diễn tập, phải ghi thời điểm dữ liệu thực sự được bảo vệ, không chỉ giờ tệp sao lưu được tải lên. [Định nghĩa RPO của NIST](https://csrc.nist.gov/glossary/term/Recovery_Point_Objective).

Đối với kế hoạch vận hành, có thể quy ước:

```text
Thời gian phục hồi đo được = thời điểm được xác nhận sẵn sàng
                            - thời điểm bắt đầu đã thống nhất

Khoảng dữ liệu có thể mất = thời điểm sự cố giả định
                           - mốc dữ liệu mới nhất đã phục hồi hợp lệ
```

Công thức thứ hai chỉ có ý nghĩa khi mốc dữ liệu đã được xác nhận. Với cơ sở dữ liệu, thời điểm tệp backup không tự chứng minh đến giao dịch nào có thể phục hồi.

### 2.2. Tiêu chí đạt phải kiểm chứng được

Trước phép thử, ghi rõ:

1. **Đối tượng:** tập dữ liệu, cấu hình hay toàn bộ dịch vụ; mã bản sao và chuỗi bản sao cần thiết.
2. **Mốc dữ liệu:** thời điểm snapshot, bản dump hoặc giao dịch phục hồi được.
3. **Điều kiện bí mật:** ai được phép lấy khóa, lấy từ đâu, cần thiết bị hoặc người thứ hai nào.
4. **Tiêu chí nội dung:** danh sách tệp, hash, quyền truy cập, kiểm tra dữ liệu và chức năng cần đạt.
5. **Ngân sách thời gian:** mục tiêu cho toàn bộ phạm vi và từng công đoạn đáng chú ý.
6. **Quy tắc dừng:** sai bản sao, không xác minh được nguồn, lỗi toàn vẹn hoặc nguy cơ chạm môi trường thật.

Đừng sửa tiêu chí để vừa với kết quả sau khi chạy. Nếu chỉ thử phục hồi một thư mục, hãy ghi đúng phạm vi đó, không kết luận đã đạt RTO của máy chủ.

## 3. Chuẩn bị môi trường không ảnh hưởng hệ thống thật

Thực hiện trên máy ảo hoặc máy thử được phép sử dụng, với đích phục hồi mới. Đối với dữ liệu thật, áp dụng quyền truy cập và thời hạn lưu tương đương yêu cầu bảo vệ dữ liệu nguồn.

- Không phục hồi đè vào `/etc`, `/home`, phân vùng đang dùng hoặc cơ sở dữ liệu đang phục vụ.
- Tách mạng hoặc chặn kết nối không cần thiết. Bản ứng dụng phục hồi không được gửi email, chạy tác vụ định kỳ, thanh toán hay ghi vào dịch vụ thật.
- Dùng bản sao làm việc của backup; giữ bản gốc và bằng chứng để chẩn đoán nếu phép thử lỗi.
- Chuẩn bị dung lượng cho bản mã, dữ liệu đã giải mã và dữ liệu đã giải nén. Không ước tính chỉ từ kích thước tệp nén.
- Ghi Ubuntu LTS, kiến trúc, phiên bản phần mềm sao lưu và các phụ thuộc cần để đọc bản sao.
- Khi phục hồi hệ thống, kiểm tra thêm UID/GID, quyền, ACL, thuộc tính mở rộng, liên kết và cấu hình dịch vụ theo thiết kế backup.

Với bản sao tăng dần, phải có bản đầy đủ gốc cùng mọi thành phần cần thiết để tới mốc chọn. Thử một tệp tăng dần riêng lẻ không thay thế việc dựng lại cả chuỗi. Với dữ liệu ứng dụng đang thay đổi, cần phương pháp tạo bản sao nhất quán như snapshot được phối hợp với ứng dụng hoặc bản dump phù hợp; checksum không sửa được một bản sao vốn đã không nhất quán.

## 4. Kiểm tra khả năng giải mã thực sự

Khả năng mã hóa khi sao lưu và khả năng giải mã khi khôi phục có thể phụ thuộc vào hai bộ quyền khác nhau. Khi thiết kế phép thử, hãy giả định máy nguồn và phiên đăng nhập quen thuộc không còn sẵn.

Cần kiểm tra cả ba điều kiện:

- **Có vật liệu giải mã đúng:** passphrase, khóa bí mật, thiết bị bảo mật hoặc quyền sử dụng khóa trong hệ thống quản lý khóa.
- **Lấy được qua quy trình phục hồi:** người thay ca có hướng dẫn, tài khoản dự phòng hoạt động, các phụ thuộc cần thiết còn truy cập được.
- **Đọc hết bản sao thành công:** không chỉ nhìn thấy tên tệp, xem header hoặc kiểm tra sự tồn tại của khóa.

GnuPG có thể lưu đệm passphrase dùng cho mã hóa đối xứng. Tùy chọn `--no-symkey-cache` tắt loại bộ nhớ đệm đó. Phép thử có dùng cache sẵn có không chứng minh người vận hành còn lấy được passphrase khi máy nguồn mất. [GnuPG: các lệnh hoạt động](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html).

Không đưa passphrase vào tham số lệnh, lịch sử shell, biên bản hoặc tệp log. Không bỏ qua lỗi bảo vệ toàn vẹn để biến lần thử thành thành công; GnuPG cảnh báo rằng lỗi MDC có thể liên quan đến việc dữ liệu bị sửa đổi. [GnuPG: tùy chọn passphrase và kiểm tra toàn vẹn](https://www.gnupg.org/documentation/manuals/gnupg/GPG-Esoteric-Options.html).

Nếu tổ chức xoay khóa, phép thử cần bao phủ các bản còn thời hạn lưu được mã hóa bằng khóa cũ. Có khóa mới không chứng minh giải mã được bản cũ. Chỉ ghi mã tham chiếu khóa trong báo cáo, không chép khóa hoặc bí mật.

## 5. Kiểm tra toàn vẹn ở đúng lớp

### 5.1. Hash của bản mã và hash của nội dung

Hai phép so sánh phục vụ hai mục đích khác nhau:

- **Hash bản mã:** phát hiện tệp mã hóa đã khác so với mốc ghi nhận, chẳng hạn sau sao chép hoặc đọc lại từ kho.
- **Hash nội dung:** đối chiếu các tệp đã phục hồi với nội dung được ghi nhận tại lúc tạo bản sao nhất quán.

`sha256sum` tạo giá trị SHA-256 và `sha256sum --check` kiểm tra các giá trị đã lưu. Chạy kiểm tra từ đúng thư mục vì các tên tệp tương đối trong manifest được giải quyết theo thư mục làm việc. [Ubuntu: sha256sum](https://manpages.ubuntu.com/manpages/noble/man1/sha256sum.1.html).

Tệp manifest là danh sách hash và tên tệp. Nếu kẻ khác thay được cả dữ liệu lẫn manifest, kết quả hash khớp vẫn có thể đánh lừa người kiểm tra. Vì vậy, mốc đối chiếu cần được bảo vệ độc lập hoặc xác thực bằng cơ chế phù hợp, chẳng hạn chữ ký với khóa xác minh đã được tin cậy. Mã hóa đối xứng cũng không tự xác định người nào đã tạo bản sao.

### 5.2. Cấu trúc hợp lệ chưa đủ

Liệt kê được thành viên của archive không có nghĩa mọi byte dữ liệu đã được kiểm tra. Cần đọc hoặc phục hồi toàn bộ phần thuộc phạm vi thử, rồi kiểm tra kết quả.

Giải nén vào thư mục rỗng giúp tránh ghi đè dữ liệu có sẵn. Đây cũng là khuyến nghị an toàn của GNU tar đối với archive chưa được tin cậy. Thư mục rỗng không thay thế máy thử cách ly khi nguồn archive có nguy cơ độc hại. [GNU tar: tính toàn vẹn và an toàn khi giải nén](https://www.gnu.org/software/tar/manual/tar.pdf).

Sau khi nội dung khớp hash, vẫn cần kiểm tra ngữ nghĩa: ứng dụng mở được dữ liệu, các bản ghi cần thiết tồn tại và các cấu hình phụ thuộc phù hợp. Nếu backup có dữ liệu lỗi ngay từ nguồn, hash có thể khớp hoàn toàn với dữ liệu lỗi đó.

## 6. Một bài thực hành an toàn: phục hồi tệp được mã hóa

### 6.1. Đề bài và giới hạn

Tạo một tệp CSV giả gồm hai bản ghi, đóng gói và mã hóa bằng passphrase. Sau đó phục hồi vào thư mục khác, kiểm tra hai lớp hash, kiểm tra cấu trúc CSV đơn giản và đo thời gian của phần phục hồi cục bộ.

Điều kiện thực hành:

- Chạy bằng **Bash** trong terminal tương tác trên Ubuntu, với tài khoản thường.
- Có sẵn `gpg` và cơ chế nhập passphrase của GnuPG, cùng `tar`, `sha256sum` và các tiện ích shell cơ bản.
- Chỉ dùng passphrase riêng cho bài tập, không dùng bí mật của hệ thống thật.
- Không cần `sudo`, không thay cấu hình hệ thống và không đọc dữ liệu cá nhân.
- Toàn bộ dữ liệu nằm trong thư mục riêng do `mktemp` tạo. Không đổi đường dẫn sang dữ liệu thật.

Ví dụ này tạo và phục hồi backup trên cùng máy để học quy trình. Nó **không** kiểm chứng kho từ xa, đường lấy khóa dự phòng của tổ chức, phục hồi hệ điều hành hay RTO dịch vụ.

### 6.2. Chạy phép thử

Khối lệnh dùng subshell để các tùy chọn dừng khi lỗi chỉ áp dụng trong bài tập. Nếu một lệnh kiểm tra thất bại, quá trình dừng và không in kết luận đạt. Hai thư mục GnuPG riêng tránh dùng cấu hình GnuPG cá nhân; `--no-symkey-cache` được dùng ở cả hai lượt.

```bash
(
  set -euo pipefail
  umask 077

  lab="$(mktemp -d /tmp/linux-restore-drill.XXXXXX)"
  printf 'Thu muc bai tap: %s\n' "$lab"

  mkdir "$lab/source" "$lab/vault" "$lab/work" "$lab/restore"
  mkdir "$lab/gpg-create" "$lab/gpg-recover"
  chmod 700 "$lab/gpg-create" "$lab/gpg-recover"

  # Du lieu gia, khong phai du lieu dich vu.
  printf 'id,status\n1001,ready\n1002,queued\n' \
    > "$lab/source/report.csv"

  # Manifest noi dung: tao truoc khi dong goi.
  (
    cd "$lab/source"
    sha256sum report.csv > SHA256SUMS
  )
  tar -cf "$lab/work/backup.tar" -C "$lab/source" \
    report.csv SHA256SUMS

  # Nhap passphrase trong cua so/loi nhac cua GnuPG.
  gpg --homedir "$lab/gpg-create" --no-symkey-cache \
    --symmetric --output "$lab/vault/backup.tar.gpg" \
    "$lab/work/backup.tar"

  # Moc hash ban ma duoc giu tach kho ban ma trong bai tap.
  (
    cd "$lab/vault"
    sha256sum backup.tar.gpg
  ) > "$lab/ciphertext.sha256"

  # Tu day khong doc lai source hay work/backup.tar.
  # Thoi gian bao gom kiem tra hash va nhap lai passphrase.
  SECONDS=0

  (
    cd "$lab/vault"
    sha256sum --check "$lab/ciphertext.sha256"
  )

  gpg --homedir "$lab/gpg-recover" --no-symkey-cache \
    --output "$lab/work/restored.tar" \
    --decrypt "$lab/vault/backup.tar.gpg"

  tar -tf "$lab/work/restored.tar"
  tar -xf "$lab/work/restored.tar" -C "$lab/restore"

  (
    cd "$lab/restore"
    sha256sum --check SHA256SUMS
  )

  # Kiem tra yeu cau du lieu da biet cua bai tap.
  test "$(head -n 1 "$lab/restore/report.csv")" = 'id,status'
  test "$(wc -l < "$lab/restore/report.csv")" -eq 3
  grep -qx '1001,ready' "$lab/restore/report.csv"
  grep -qx '1002,queued' "$lab/restore/report.csv"

  elapsed="$SECONDS"
  printf 'PASS_FILE_RESTORE: %s giay\n' "$elapsed"
  printf 'Du lieu phuc hoi: %s\n' "$lab/restore/report.csv"
)
```

`gpg --symmetric` mã hóa bằng passphrase; `--decrypt` giải mã ra đích được chỉ định bởi `--output`. Không nối luồng giải mã trực tiếp vào giải nén trong bài tập: tệp trung gian giúp chỉ chuyển bước khi lệnh giải mã đã hoàn tất thành công. [GnuPG: mã hóa và giải mã](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html).

Không dùng câu lệnh này để giải nén một archive bất kỳ tải từ bên ngoài. Phạm vi của ví dụ là archive vừa tạo từ dữ liệu giả trong thư mục riêng.

### 6.3. Tự đối chiếu kết quả

Một lượt đạt có các dấu hiệu:

- Hash ngoài báo `backup.tar.gpg: OK`.
- GnuPG hoàn tất giải mã không lỗi và không cần dùng bí mật sẵn có trong cấu hình cá nhân.
- Danh sách archive chỉ gồm `report.csv` và `SHA256SUMS`.
- Hash nội dung báo `report.csv: OK`.
- Các phép kiểm tra CSV thành công và xuất hiện `PASS_FILE_RESTORE`.

Số giây in ra là thời gian của phần phục hồi cục bộ đã đánh dấu, có độ phân giải một giây của biến Bash `SECONDS`. Thời gian tạo backup không nằm trong số đo. Nó cũng không bao gồm dựng máy mới, tải kho từ xa, xin quyền lấy khóa hay khởi động ứng dụng. Không suy rộng kết quả của tệp CSV nhỏ thành hiệu năng của một máy chủ.

Nếu không có dòng kết luận, đọc lỗi đầu tiên và ghi phép thử là chưa đạt hoặc bị chặn. Không đổi tên tệp giải mã dở thành bản đã xác minh, không bỏ qua mã thoát và không dùng bản chưa kiểm tra để ghi đè dữ liệu khác.

Sau khi ghi nhận kết quả, đóng môi trường thử hoặc dọn đúng thư mục bài tập theo quy trình của bạn. Với dữ liệu thật, bản rõ tạm và bản phục hồi phải có kế hoạch xử lý riêng; không mặc định xóa tệp thông thường đồng nghĩa xóa an toàn trên mọi loại lưu trữ.

## 7. Đo thời gian phục hồi định kỳ có ý nghĩa

Đối với diễn tập dịch vụ, chia số đo thành các phần:

| Công đoạn | Cần ghi |
|---|---|
| Chuẩn bị | Lấy hướng dẫn, cấp quyền, dựng máy và mạng cần thiết |
| Truy xuất | Chờ kho lưu trữ sẵn sàng, tải đủ dữ liệu |
| Giải mã | Lấy vật liệu giải mã, đọc và xác minh bản sao |
| Khôi phục | Giải nén, dựng chuỗi tăng dần, nạp dữ liệu và cấu hình |
| Xác nhận | Khởi động, kiểm tra chức năng và chấp nhận sử dụng |

Các phần trên có thể chạy chồng lấp. Thời gian đầu-cuối là số đo chính; không cộng cơ học các số đo con nếu chúng diễn ra đồng thời.

Ghi cả dung lượng phục hồi, số lượng tệp, loại đĩa, đường truyền, tải hệ thống và việc dữ liệu đã nằm trong cache hay chưa. Lần đọc từ cache không đại diện cho truy xuất lần đầu sau sự cố. Nếu đo tự động trên môi trường thật, dùng cơ chế đo thời gian phù hợp để tránh ảnh hưởng của việc chỉnh đồng hồ.

So sánh kết quả với mục tiêu đã định cho **cùng phạm vi**. Khi vượt mục tiêu, xác định đoạn chiếm thời gian, giao người xử lý và diễn tập lại sau sửa đổi. Nếu chưa thử lấy khóa hoặc tải dữ liệu từ kho lạnh, báo rõ các phần đó chưa được đo, thay vì báo đạt toàn bộ.

## 8. Xây dựng lịch kiểm tra theo rủi ro

Bảng dưới là lịch khởi đầu gợi ý để điều chỉnh, không phải tần suất bắt buộc cho mọi hệ thống:

| Nhịp gợi ý | Việc thực hiện |
|---|---|
| Sau mỗi lần sao lưu | Xác nhận tác vụ, đối tượng đầu ra, dung lượng bất thường và kiểm tra do công cụ hỗ trợ |
| Hằng tuần | Luân phiên giải mã và phục hồi một tập dữ liệu đại diện |
| Hằng tháng | Phục hồi đầy đủ một dịch vụ quan trọng trong môi trường tách biệt |
| Hằng quý | Diễn tập đường phục hồi khi không còn máy nguồn và phiên làm việc cũ |
| Sau thay đổi liên quan | Thử lại phần bị ảnh hưởng ngay, không đợi kỳ tiếp theo |

Chọn mẫu có chủ đích: bản mới nhất, bản cũ nhất còn giữ, bản tại ranh giới xoay khóa, bản ở kho khác và chuỗi tăng dần dài. Ghi những phần chưa bao phủ; kiểm tra mẫu không chứng minh toàn bộ lịch sử đều tốt.

Những thay đổi đáng kích hoạt kiểm tra lại gồm: đổi khóa hoặc nơi giữ khóa, thay tài khoản kho, thay định dạng backup, nâng phiên bản phần mềm, đổi storage và nâng Ubuntu LTS. Với dịch vụ dùng gói APT hoặc Snap, cũng cần xác nhận phiên bản và dữ liệu ứng dụng phục hồi tương thích; đừng chỉ kiểm tra tệp cấu hình tồn tại.

## 9. Ghi nhận, xử lý lỗi và đóng phép thử

Biên bản nên có các trường sau, không chứa bí mật:

- Mã phép thử, thời gian và múi giờ, người thực hiện, người chấp nhận kết quả.
- Dịch vụ, mã backup, mốc dữ liệu, tập thành phần của chuỗi cần phục hồi.
- Mã tham chiếu khóa và kết quả lấy bí mật qua quy trình được phép.
- Môi trường thử, phiên bản công cụ, dung lượng và đích phục hồi.
- Kết quả truy xuất, giải mã, toàn vẹn, metadata và kiểm tra chức năng.
- Thời gian từng đoạn, đầu-cuối, mục tiêu đối chiếu và phần chưa đo.
- Kết luận, lỗi còn mở, người chịu trách nhiệm và hạn kiểm tra lại.

Phân biệt ba kết luận:

- **Đạt trong phạm vi:** mọi tiêu chí của phạm vi đã định đều có bằng chứng.
- **Không đạt:** đã thực hiện nhưng một hoặc nhiều tiêu chí thất bại.
- **Bị chặn:** chưa thể kiểm tra, chẳng hạn chưa được cấp quyền hoặc chưa có môi trường. Không đổi trạng thái này thành đạt chỉ vì backup được báo thành công.

Khi có lỗi:

| Hiện tượng | Hướng xử lý |
|---|---|
| Không lấy được bí mật | Kiểm tra đường phục hồi quyền truy cập; giữ nguyên bản mã |
| Hash bản mã khác mốc | Giữ bằng chứng, kiểm tra đúng phiên bản và bản sao ở vị trí khác |
| Giải mã báo lỗi | Kiểm tra đúng khóa/passphrase, tệp đủ và khả năng tương thích; không tắt kiểm tra bảo vệ |
| Hash nội dung không khớp | Kiểm tra manifest tin cậy, bản sao, chuỗi và tệp phục hồi; không đưa vào sử dụng |
| Hash đúng nhưng ứng dụng lỗi | Kiểm tra tính nhất quán, schema, quyền, cấu hình và phụ thuộc |
| Phục hồi đúng nhưng quá lâu | Tách điểm nghẽn, điều chỉnh kế hoạch rồi đo lại đầu-cuối |

Giữ lịch sử các lần thử để nhận ra thời gian tăng dần hoặc một nhóm backup lâu chưa được kiểm tra. Theo dõi cả lần kiểm tra thành công gần nhất và công việc sửa lỗi còn mở, không chỉ số lần tác vụ sao lưu thành công.

## 10. Checklist kết thúc

- [ ] Đúng bản sao, đúng mốc dữ liệu và đủ thành phần của chuỗi.
- [ ] Đã thử đường lấy bí mật phục hồi, không chỉ dùng phiên đã mở sẵn.
- [ ] Đã đọc hết và giải mã thành công phần thuộc phạm vi.
- [ ] Đã đối chiếu với mốc toàn vẹn đáng tin cậy.
- [ ] Đã kiểm tra dữ liệu, metadata và chức năng cần thiết.
- [ ] Có ranh giới đo thời gian, mục tiêu và các phần chưa bao phủ.
- [ ] Có kết luận trung thực cùng người xử lý lỗi và lần thử lại.
- [ ] Đã xử lý bản rõ, môi trường và quyền tạm theo kế hoạch.

Một quy trình sao lưu đáng tin cậy cần bằng chứng rằng dữ liệu còn mở được, còn đúng và phục hồi được trong điều kiện cần dùng đến nó. Phép thử định kỳ biến các giả định đó thành kết quả có thể kiểm chứng.

