# Áp dụng quy tắc nhiều bản sao và bản sao tách khỏi máy nguồn

## Mục tiêu

Sau bài học, bạn có thể:

- Đếm đúng bản dữ liệu gốc và các bản sao lưu theo quy tắc 3–2–1.
- Nhận ra những bản sao vẫn có thể mất cùng máy Ubuntu nguồn.
- Phân biệt lưu ngoài máy, lưu ngoài địa điểm, ngoại tuyến và bất biến.
- Tạo một bộ dữ liệu thử, sao lưu thành hai gói giống nhau và phục hồi kiểm chứng vào thư mục riêng.
- Chuyển kết quả thực hành thành một phương án lưu trữ có các đích độc lập.

Bài này tập trung vào **bố trí và bảo vệ bản sao** cho máy trạm hoặc máy chủ Linux. Thực hành dùng Ubuntu, Bash và các công cụ thông dụng. Không thực hiện sao lưu toàn bộ hệ điều hành, thay đổi phân vùng hay phục hồi đè lên dữ liệu thật.

## 1. Nhiều tệp chưa chắc là nhiều lớp bảo vệ

Giả sử máy Ubuntu có:

~~~text
/home/linh/documents/
/home/linh/backup/documents.tar.gz
/home/linh/backup/documents-copy.tar.gz
~~~

Nếu cả ba nằm trên cùng SSD, hỏng SSD có thể làm mất tất cả. Chia SSD thành hai phân vùng cũng không loại bỏ rủi ro này. Đổi tên gói sao lưu hoặc đặt nó ở thư mục khác không tạo ra một thiết bị lưu trữ độc lập.

Hãy đặt câu hỏi theo sự cố, không chỉ theo số lượng tệp:

> Nếu máy nguồn hỏng hoàn toàn, bị mất hoặc tài khoản quản trị trên máy bị chiếm quyền, bản nào còn đọc được mà không cần chiếc máy đó?

Một bản sao chỉ có ích khi dữ liệu, quyền truy cập, khóa giải mã và cách phục hồi của nó vẫn còn dùng được trong tình huống cần cứu dữ liệu.

## 2. Hiểu và đếm quy tắc 3–2–1

Cách diễn đạt của CISA là: giữ **ba bản của dữ liệu quan trọng**, gồm bản chính và hai bản sao lưu; dùng **hai loại phương tiện lưu trữ**; giữ **một bản ngoài địa điểm**. Đây là hướng dẫn bố trí bản sao, không phải chứng nhận rằng hệ thống chắc chắn phục hồi được. [CISA: Data Backup Options](https://www.cisa.gov/sites/default/files/publications/data_backup_options.pdf)

| Thành phần | Cách hiểu | Lỗi đếm thường gặp |
|---|---|---|
| 3 bản | Một bản đang làm việc và ít nhất hai bản sao lưu còn dùng được | Hiểu thành chỉ cần ba tên tệp trên một ổ |
| 2 loại phương tiện | Đa dạng phương tiện, đồng thời tránh cùng điểm hỏng | Hai phân vùng của cùng SSD được coi là hai lớp độc lập |
| 1 bản ngoài địa điểm | Một bản nằm ngoài nơi có máy nguồn | NAS ở cùng phòng được coi là bảo vệ trước cháy cả phòng |

**Ba bản tổng cộng không đồng nghĩa ba bản sao lưu ngoài bản gốc.** Ngược lại, ba bản sao lưu ngoài bản gốc là bốn bản tổng cộng, có thể hợp lý nếu nhu cầu yêu cầu.

Trong triển khai, hãy ghi rõ thiết bị và dịch vụ thực tế. “Ổ mạng” hoặc “USB” là cách kết nối, không đủ để kết luận loại phương tiện hoặc mức độc lập. Hai ổ USB cùng cắm vào máy vẫn cùng chịu rủi ro từ nguồn điện, máy nguồn và quyền ghi của người dùng.

### Không nhầm các khái niệm tách biệt

| Khái niệm | Bảo vệ điều gì? | Chưa bảo đảm điều gì? |
|---|---|---|
| Ngoài máy nguồn | Giảm phụ thuộc vào ổ đĩa hoặc phần cứng của máy đó | Có thể vẫn cùng phòng, cùng tài khoản, cùng quyền ghi |
| Ngoài địa điểm, off-site | Giảm tác động của sự cố mất cả địa điểm | Có thể vẫn truy cập trực tuyến từ máy nguồn |
| Ngoại tuyến, offline | Không có đường truy cập trực tuyến tới bản đang được cất giữ | Chưa chắc ở ngoài địa điểm; ổ vẫn có thể mất hoặc hỏng |
| Bất biến, immutable | Không sửa/xóa bản đã khóa trong thời hạn và phạm vi cơ chế bảo vệ | Không tự bảo đảm dữ liệu đầu vào đúng hoặc khóa cấu hình không bị vô hiệu hóa |
| Mã hóa | Hạn chế đọc trộm nếu không có khóa | Không ngăn người có quyền xóa tệp đã mã hóa |

Một thư mục đã bỏ mount nhưng thiết bị vẫn gắn vào máy không nên được xem là cách ly mạnh trước kẻ có quyền quản trị. Với ổ rời, tách vật lý sau khi tháo an toàn là cách dễ quan sát hơn.

Lưu trên cloud thường giúp có bản ngoài địa điểm, nhưng không tự động thành ngoại tuyến. Nếu máy nguồn giữ thông tin xác thực có quyền xóa mọi phiên bản, sự cố trên máy có thể lan sang bản cloud.

CISA khuyến nghị giữ bản sao lưu dữ liệu quan trọng ở trạng thái ngoại tuyến, được mã hóa, và kiểm tra khả năng phục hồi thường xuyên. Vì vậy, ngoài việc đủ số lượng và vị trí, cần xét cách ly, bảo mật và khả năng đọc lại. [CISA: #StopRansomware Guide](https://www.cisa.gov/sites/default/files/2025-03/StopRansomware-Guide%20508.pdf)

## 3. Thiết kế một phương án cho máy Ubuntu

Ví dụ dưới đây là **phương án học tập**, không phải lịch sao lưu áp dụng cho mọi hệ thống:

| Mã | Nội dung và nơi lưu | Vai trò | Biện pháp tách biệt |
|---|---|---|---|
| A | Thư mục tài liệu đang làm việc trên SSD nội bộ Ubuntu | Bản chính | Không được coi là bản sao lưu |
| B | Các phiên bản sao lưu trên HDD USB riêng | Phục hồi gần và nhanh | Chỉ gắn khi cần, kiểm tra xong thì tháo an toàn và rút |
| C | Các phiên bản sao lưu được mã hóa trên dịch vụ ngoài địa điểm | Dự phòng mất máy và địa điểm | Tài khoản khôi phục riêng, MFA nếu có, hạn chế quyền xóa, chính sách giữ phiên bản phù hợp |

Trong ví dụ, SSD và HDD cung cấp hai loại phương tiện đã biết. Không cần phỏng đoán loại ổ nằm phía sau dịch vụ cloud để đếm điều đó. Vị trí C phải thực sự ngoài nơi đặt máy nguồn, không phải một thư mục đồng bộ khác trên cùng máy.

Có thể thay C bằng ổ rời thứ hai luân phiên cất ở địa điểm khác. Khi đó phải kiểm soát vận chuyển, tuổi của bản sao, mã hóa và người giữ khóa. Nếu mọi ổ luân phiên cùng nằm cạnh máy vào đúng lúc sự cố, lợi ích ngoài địa điểm không còn.

### Kiểm tra phương án theo sự cố

| Sự cố | Bản có thể giúp | Điều kiện cần kiểm tra |
|---|---|---|
| Xóa nhầm một tài liệu | B hoặc C | Còn phiên bản trước khi xóa |
| SSD nguồn hỏng | B hoặc C | Không phụ thuộc vào SSD để lấy khóa hoặc hướng dẫn |
| Mất cả máy và HDD USB đặt cạnh máy | C | Bản ngoài địa điểm đủ mới và truy cập được từ máy sạch |
| Tài khoản trên máy nguồn bị lạm dụng | B đang rút; C nếu được bảo vệ phù hợp | Thông tin xác thực trên nguồn không đủ để xóa mọi bản |
| Bản mới chứa dữ liệu đã hỏng | Phiên bản cũ trên B hoặc C | Giữ nhiều mốc, biết chọn mốc trước khi lỗi xuất hiện |

Đây là phép phân tích phương án, không phải cam kết rằng mọi dịch vụ cloud hoặc ổ ngoại tuyến đều chống được mọi sự cố.

### Đừng bỏ quên thời gian

- **RPO** là lượng mất dữ liệu theo thời gian có thể chấp nhận. Nếu chỉ có bản ngoài địa điểm từ ba ngày trước, khi mất cả địa điểm có thể phải quay lại mốc đó.
- **RTO** là mục tiêu thời gian khôi phục hoạt động. Tải dữ liệu, lấy khóa, chuẩn bị máy sạch và kiểm tra ứng dụng đều chiếm thời gian.
- **Giữ phiên bản** giúp quay lại trước lỗi âm thầm hoặc xóa nhầm. Không chỉ giữ đúng một gói luôn bị ghi đè.

Ví dụ tự đặt: tài liệu chỉ thay đổi trong ngày và chấp nhận mất tối đa một ngày làm việc. Bản C được cập nhật mỗi tuần không đáp ứng mục tiêu đó cho kịch bản mất cả địa điểm, dù sơ đồ đã đủ ba bản. Cần thay đổi lịch hoặc chấp nhận lại mục tiêu, không chỉ đổi nhãn sơ đồ.

## 4. Thực hành an toàn: tạo, nhân bản và phục hồi dữ liệu thử

### 4.1. Phạm vi và giới hạn

Thực hiện trong **một Terminal chạy Bash trên Ubuntu**, bằng tài khoản thường. Chỉ dùng hai tệp văn bản giả được tạo trong bài.

- Không dùng `sudo`.
- Không dùng thư mục dữ liệu thật, `/etc`, `/var/lib` hoặc toàn bộ `$HOME` làm nguồn.
- Không định dạng ổ, không ghi vào thiết bị dạng `/dev/sdX`, không xóa bản gốc.
- Không dùng gói tải từ bên ngoài để thực hành giải nén.
- Nếu một lệnh báo lỗi, dừng và đọc lỗi trước khi làm tiếp.

**Hai thư mục backup trong bài cùng nằm trên máy nguồn. Đây chỉ là mô phỏng luồng tạo và kiểm chứng, chưa phải triển khai 3–2–1 thật.** Bước đưa bản sao ra thiết bị và địa điểm khác nằm ở phần sau.

### 4.2. Chạy một lượt thực hành

Khối lệnh dùng một shell con để các thiết lập dừng khi lỗi không thay đổi shell đang làm việc của bạn. `mktemp -d` tạo thư mục riêng có tên duy nhất, tránh đè lên lần thực hành trước. [Ubuntu: mktemp](https://manpages.ubuntu.com/manpages/jammy/man1/mktemp.1.html)

~~~bash
(
    set -eu
    umask 077

    lab=$(mktemp -d "$HOME/backup-321-lab.XXXXXX")
    printf 'Thu muc thuc hanh: %s\n' "$lab"

    mkdir "$lab/source" "$lab/backup-B" "$lab/backup-C-demo" "$lab/restore"

    printf '%s\n' 'Tai lieu mau: phien ban 1.' > "$lab/source/ghi-chu.txt"
    printf '%s\n' 'ma,gia_tri' 'A01,100' 'A02,200' > "$lab/source/du-lieu.csv"

    tar -czf "$lab/backup-B/data-v1.tar.gz" -C "$lab/source" .

    (
        cd "$lab/backup-B"
        sha256sum data-v1.tar.gz > SHA256SUMS
    )

    cp -- "$lab/backup-B/data-v1.tar.gz" "$lab/backup-B/SHA256SUMS" "$lab/backup-C-demo/"

    (
        cd "$lab/backup-C-demo"
        sha256sum --check SHA256SUMS
    )

    tar -tzf "$lab/backup-C-demo/data-v1.tar.gz"
    tar -xzf "$lab/backup-C-demo/data-v1.tar.gz" -C "$lab/restore"

    diff -ru "$lab/source" "$lab/restore"

    printf 'PASS: da phuc hoi va doi chieu noi dung du lieu thu.\n'
    printf 'Giu lai duong dan nay de kiem tra: %s\n' "$lab"
)
~~~

Vai trò của các lệnh:

| Lệnh | Mục đích trong bài |
|---|---|
| `tar -czf` | Tạo archive và nén bằng gzip |
| `-C "$lab/source" .` | Lấy nội dung nguồn bằng tên tương đối |
| `cp` | Tạo gói thứ hai từ cùng mốc dữ liệu |
| `tar -tzf` | Xem danh sách thành viên archive |
| `tar -xzf ... -C ...` | Giải nén vào thư mục phục hồi riêng |
| `diff -ru` | Đối chiếu cây thư mục và nội dung tệp văn bản |

Gói archive đặt ngoài cây nguồn, nên không tự sao lưu chính nó. Các thao tác tạo, liệt kê và giải nén là những thao tác cơ bản của GNU tar; `-C` chọn thư mục làm việc cho thao tác. [Ubuntu: tar](https://manpages.ubuntu.com/manpages/noble/man1/tar.1.html)

### 4.3. Đọc kết quả

Kết quả mong đợi gồm:

~~~text
data-v1.tar.gz: OK
...
PASS: da phuc hoi va doi chieu noi dung du lieu thu.
~~~

Danh sách của `tar -t` có thể gồm `./`, `./ghi-chu.txt`, `./du-lieu.csv`; thứ tự không quan trọng. `diff` không in khác biệt khi hai cây dữ liệu mẫu giống nhau. Dòng PASS chỉ xuất hiện sau khi các lệnh trước thành công.

Đường dẫn in ra ở đầu là nơi kiểm tra bằng ứng dụng Files. Biến `lab` chỉ tồn tại trong shell con của khối lệnh; không giả định rằng nó còn dùng được sau khi khối kết thúc.

`sha256sum --check` đọc danh sách checksum và kiểm tra tệp theo tên ghi trong danh sách, nên bài chuyển vào đúng thư mục chứa gói trước khi kiểm tra. [Ubuntu: sha256sum](https://manpages.ubuntu.com/manpages/noble/man1/sha256sum.1.html)

### 4.4. Những gì lần kiểm tra này chưa chứng minh

- Checksum trùng xác nhận gói khớp với dấu kiểm tra đã tạo, **không xác nhận dữ liệu bên trong đúng về nghiệp vụ**.
- Nếu ai đó sửa cả archive lẫn tệp checksum, phép kiểm tra này không xác thực được người tạo. Khi cần chống sửa có chủ đích, phải bảo vệ dấu kiểm tra hoặc dùng cơ chế xác thực phù hợp.
- `tar -t` đọc được danh sách không thay thế việc giải nén và mở dữ liệu.
- `diff` trong bài kiểm tra nội dung hai tệp mẫu, không phải phép kiểm tra đầy đủ chủ sở hữu, ACL, extended attributes hoặc khả năng khởi động Linux.
- `backup-C-demo` vẫn ở cùng máy và ổ nguồn. Cùng có ba bộ dữ liệu không làm nó thành bản ngoài địa điểm.
- Bản giải nén trong `restore` là sản phẩm kiểm tra, không tự tạo thêm một lớp dự phòng độc lập.

Không cần xóa gì để chứng minh khả năng phục hồi. Sau bài, bạn có thể xóa riêng thư mục thực hành đã xác nhận trong Files; không dùng lệnh xóa đệ quy với biến đường dẫn chưa kiểm tra.

## 5. Đưa bản sao ra khỏi máy nguồn

Đây là phần triển khai có thiết bị hoặc dịch vụ thật. Nếu chưa có đích độc lập, hãy ghi nhận **“mô phỏng thành công, chưa đạt bố trí 3–2–1”**, không tự coi thư mục nội bộ là đích ngoài máy.

### 5.1. Bản B trên HDD USB riêng

Với dữ liệu giả của bài:

1. Gắn một ổ rời bạn được phép sử dụng. Trong Files, xác nhận đúng tên ổ, dung lượng và thư mục đích. Không chọn chức năng định dạng.
2. Tạo thư mục mới cho lần sao lưu, đặt tên có mốc thời gian; không ghi đè bộ trước.
3. Sao chép `data-v1.tar.gz` và `SHA256SUMS` từ `backup-B` vào thư mục mới đó. Chờ tác vụ sao chép hoàn tất.
4. Mở Terminal tại **thư mục mới trên ổ rời** và chạy:

~~~bash
sha256sum --check SHA256SUMS
~~~

5. Chỉ khi có `OK`, thử phục hồi từ chính archive trên ổ rời vào một thư mục kiểm tra mới, trống trên máy. Không phục hồi đè lên nguồn.
6. Đóng tệp và các Terminal đang đứng trong ổ. Dùng chức năng tháo an toàn/eject trong Files, chờ hoàn tất rồi mới rút cáp. Nếu báo thiết bị bận, đóng ứng dụng đang dùng nó rồi thử lại, không rút cưỡng bức. [Ubuntu: Safely remove an external drive](https://help.ubuntu.com/stable/ubuntu-help/files-removedrive.html.en)
7. Ghi lại mã ổ, thời điểm dữ liệu, kết quả kiểm tra và nơi cất.

Bản đã tháo an toàn nhưng còn để cạnh máy chỉ bổ sung cách ly khi đã rút; nó chưa giải quyết mất cả địa điểm. Gắn ổ suốt ngày làm mất lợi ích của việc tách vật lý trong phần lớn thời gian.

### 5.2. Bản C ngoài địa điểm

Chọn một trong hai hướng theo điều kiện thực tế:

- **Ổ rời luân phiên:** sao lưu, kiểm tra, tháo an toàn và cất một ổ ở địa điểm khác; không mang tất cả bản dự phòng về máy cùng lúc.
- **Dịch vụ sao lưu ngoài địa điểm:** dùng công cụ hỗ trợ mã hóa, giữ phiên bản và phục hồi; thử tải lại một bản để phục hồi, thay vì chỉ kiểm tra trạng thái upload.

Với dữ liệu thật, không tải archive chưa mã hóa lên tài khoản công cộng hoặc tạo liên kết chia sẻ để “cất tạm”. `.tar.gz` là định dạng đóng gói và nén, **không phải mã hóa**. [GNU tar: Tutorial Introduction](https://www.gnu.org/software/tar/manual/tar.pdf)

Khóa/mật khẩu khôi phục cần được cất theo cách vẫn lấy được khi máy nguồn mất. Không chỉ lưu khóa trong cùng chiếc máy hoặc cùng nơi với bản mã hóa duy nhất. Đồng thời, không đặt khóa ngay trong gói sao lưu để bất cứ ai lấy gói cũng giải mã được.

Tách quyền khi công cụ cho phép: máy nguồn có thể tạo bản sao mới nhưng không có quyền xóa mọi mốc khôi phục. Tài khoản quản trị kho sao lưu không nên là tài khoản dùng hằng ngày trên máy nguồn. Cơ chế bất biến cần được kiểm tra theo dịch vụ cụ thể, gồm thời hạn giữ và ai có quyền đổi chính sách.

## 6. Những cơ chế hữu ích nhưng không thay thế bố trí bản sao

| Cơ chế | Có ích ở đâu? | Vì sao chưa đủ một mình? |
|---|---|---|
| RAID | Tiếp tục hoạt động khi một số ổ lỗi trong thiết kế cho phép | Xóa nhầm hoặc ghi dữ liệu sai vẫn có thể áp dụng lên toàn bộ bộ dữ liệu |
| Snapshot trên ổ nguồn | Quay lại trạng thái trước đó nhanh | Có thể mất cùng ổ, máy hoặc kho lưu trữ |
| Đồng bộ hai chiều | Giữ nội dung giống nhau trên nhiều nơi | Xóa nhầm và dữ liệu bị sửa có thể lan sang đích |
| Git | Lưu lịch sử các tệp đã được đưa vào quản lý | Không bao gồm mọi dữ liệu hệ thống, cơ sở dữ liệu và tệp chưa commit |
| Gói nén trong `/home` | Tạo một mốc dữ liệu tiện chuyển đi | Chưa tách khỏi máy hoặc ổ nguồn |

Một hệ thống đồng bộ có lịch sử và thời hạn giữ phiên bản có thể góp phần vào phương án sao lưu, nhưng phải kiểm chứng cách khôi phục sau xóa và sau khi mất tài khoản. Không kết luận chỉ từ nhãn “đã đồng bộ”.

Đối với cơ sở dữ liệu đang chạy, chỉ sao chép thư mục dữ liệu bằng bài lệnh này có thể không tạo được mốc nhất quán. Cần cơ chế sao lưu được hệ quản trị cơ sở dữ liệu hỗ trợ. Tương tự, phục hồi toàn hệ thống Linux cần thêm kế hoạch cho quyền sở hữu, metadata, cấu hình, boot và môi trường phần cứng. Những việc đó không nằm trong phép thử hai tệp của bài.

## 7. Vận hành để bản sao không trở thành dữ liệu bỏ quên

Một phiếu kiểm tra ngắn nên có:

~~~text
Bộ dữ liệu:
Người chịu trách nhiệm:
Mốc dữ liệu của lần sao lưu:
Đích B / mã thiết bị:
Đích C / nơi lưu:
Phiên bản cũ nhất và mới nhất còn giữ:
Trạng thái ngoại tuyến hoặc chính sách bảo vệ:
Nơi lấy khóa khôi phục theo quy trình:
Lần phục hồi thử gần nhất / kết quả:
Thời gian phục hồi đo được:
Điểm chưa đáp ứng RPO hoặc RTO:
~~~

Phân biệt **giờ chạy tác vụ** với **mốc dữ liệu mới nhất khôi phục được**. Tác vụ kết thúc lúc 23:00 nhưng chỉ chứa bản xuất cơ sở dữ liệu từ hôm trước thì tuổi dữ liệu phải tính từ bản xuất đó.

Trước mỗi lần luân phiên:

- Kiểm tra đích thực sự có mặt; không để đường dẫn dự kiến của ổ rời trở thành một thư mục trên ổ nguồn khi ổ chưa được gắn.
- Đảm bảo còn dung lượng và số phiên bản cần giữ.
- Kiểm tra kết quả tác vụ, không chỉ sự tồn tại của tên tệp.
- Chỉ loại bỏ phiên bản cũ theo chính sách sau khi đã có bản thay thế được kiểm chứng.
- Thử phục hồi từ từng đích B và C theo lịch đã chọn; đo cả thời gian tìm bản, lấy khóa và đọc dữ liệu.

Nếu nghi máy nguồn đã bị xâm nhập, không cắm bản ngoại tuyến quý giá vào ngay máy đó để “xem còn không”. Dùng môi trường sạch và quy trình xử lý sự cố trước khi truy cập kho sao lưu.

## 8. Tự đánh giá

### Câu hỏi

1. Máy Ubuntu có bản gốc trên SSD và hai archive ở hai phân vùng khác của chính SSD. Đã đạt yêu cầu gì và còn thiếu gì?
2. NAS ở cùng văn phòng luôn được mount bằng tài khoản có quyền xóa. Nó có phải ngoài máy, ngoài địa điểm và ngoại tuyến không?
3. Trong thực hành, checksum báo OK nhưng không thể giải nén archive. Có được ghi nhận phục hồi thành công không?
4. Bản ngoài địa điểm mới nhất đã mười ngày tuổi, trong khi mục tiêu chỉ chấp nhận mất một ngày dữ liệu. Số lượng bản đúng có đủ không?
5. Bạn còn archive được mã hóa trên cloud nhưng mất laptop chứa mật khẩu duy nhất. Phương án đã hoàn chỉnh chưa?

### Gợi ý tự đối chiếu

1. Có nhiều bản logic, nhưng vẫn chung thiết bị; chưa có lớp bảo vệ trước hỏng SSD và chưa có bản ngoài địa điểm.
2. Ngoài máy nguồn về phần cứng, nhưng chưa ngoài địa điểm và chưa ngoại tuyến; quyền xóa từ nguồn là một rủi ro cần xử lý.
3. Không. Phải ghi nhận lỗi và điều tra; checksum không thay thế kiểm tra định dạng và phục hồi.
4. Không. Kịch bản mất địa điểm không đạt mục tiêu về tuổi dữ liệu.
5. Chưa. Cần khả năng lấy khóa khôi phục độc lập với laptop, đồng thời bảo vệ khóa khỏi người không có quyền.

## Kết luận

Đếm bản sao là bước đầu. Để có thể cứu dữ liệu khi máy Ubuntu không còn dùng được, hãy đặt các bản trên những đích có rủi ro độc lập, giữ một bản ngoài địa điểm, bảo vệ ít nhất một đường phục hồi khỏi sự cố trên máy nguồn và thử phục hồi từ chính từng đích đó. Bản sao chưa được đọc lại và kiểm chứng chỉ là một lời hứa.
