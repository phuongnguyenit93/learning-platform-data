# Cài đặt, cài lại, gỡ bỏ và purge gói bằng apt

## 1. Mục tiêu và môi trường

Trong chương Gói APT của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn thay đổi trạng thái gói trên Ubuntu bằng apt. Trọng tâm là chọn đúng thao tác và hiểu dữ liệu nào còn lại, thay vì chỉ ghi nhớ bốn lệnh.

Sau bài học, bạn có thể:

- Cài một gói và đọc kế hoạch dependency trước khi chấp nhận.
- Dùng reinstall với mục đích rõ ràng và kiểm tra version được xử lý.
- Phân biệt remove với purge, nhất là đối với conffile.
- Giải thích vì sao reinstall hoặc remove rồi install không tự đặt lại mọi cấu hình.
- Kiểm tra trạng thái sau thao tác và dọn đúng phần do bài thực hành tạo.

Dùng máy ảo Ubuntu có snapshot, APT/dpkg hoạt động bình thường và tài khoản thường có quyền sudo. Phòng thực hành dùng nano trên một máy mà nano chưa có và /etc/nanorc chưa tồn tại. Nếu nano đã được sử dụng, không gỡ nó để làm bài; dùng máy ảo khác hoặc đọc phần phân tích.

Các lệnh Linux là hướng dẫn để người học thực hiện, không phải báo cáo rằng đã chạy trên một máy Ubuntu cụ thể trong quá trình biên soạn.

## 2. Bốn thao tác thay đổi những gì?

| Thao tác | Đối tượng chính | Kết quả mong đợi | Điều không nên suy ra |
| --- | --- | --- | --- |
| install | Gói chưa cài, hoặc version cần được chọn | Gói và dependency phù hợp được triển khai/cấu hình | Chỉ duy nhất tên gói trong lệnh có thể thay đổi |
| reinstall | Gói cần được cài lại từ archive | Các bước cài lại được thực hiện theo kế hoạch | Mọi cấu hình và dữ liệu sẽ trở về mặc định |
| remove | Gói không còn cần chạy | Payload được gỡ; cấu hình được giữ theo cơ chế gói | Dependency và mọi dữ liệu người dùng đều bị xóa |
| purge | Gói hoặc phần cấu hình còn lại | Gỡ cùng conffile và cleanup do gói thực hiện | Mọi tệp từng liên quan ở mọi nơi đều biến mất |

Cú pháp tương tác cơ bản:

```text
sudo apt install ten-goi
sudo apt reinstall ten-goi
sudo apt remove ten-goi
sudo apt purge ten-goi
```

ten-goi là chỗ giữ chỗ, phải thay bằng tên đã xác minh. install có thể kéo thêm dependency hoặc đổi version. remove/purge cũng có thể yêu cầu gỡ gói phụ thuộc vào đối tượng đang bỏ. Đọc toàn bộ tập thay đổi, không chỉ dòng có tên vừa gõ.

Ý nghĩa các thao tác được mô tả tại [apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html). Với script, ưu tiên giao diện và cách xử lý lỗi phù hợp như apt-get; bài dùng apt cho tương tác.

## 3. Đọc kế hoạch trước khi thay đổi

### 3.1. Xác nhận nguồn, candidate và trạng thái hiện tại

Ví dụ dưới đây dùng tên nano nhưng chưa yêu cầu cài:

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${db:Status-Abbrev}\n' nano

apt-cache policy nano
apt-cache depends nano
```

Cần trả lời:

1. Gói đang chưa cài, installed hay chỉ còn config-files?
2. Version installed và candidate là gì?
3. Candidate đến từ nguồn đúng bản Ubuntu đang dùng không?
4. Kế hoạch có cần thay dependency hoặc gỡ gói khác không?

apt update làm mới chỉ mục, không cài/nâng package. Nếu cần làm mới dữ liệu:

```bash
sudo apt update
```

Đọc các lỗi và cảnh báo. Không tiếp tục theo giả định mọi nguồn đã đồng bộ nếu lệnh báo đang giữ chỉ mục cũ, lỗi chữ ký hoặc tải thất bại.

### 3.2. Mô phỏng khác với xác nhận tự động

Dùng apt-get để xem kế hoạch:

```bash
apt-get --simulate install nano
apt-get --simulate remove nano
apt-get --simulate purge nano
```

Chỉ chọn lệnh phù hợp với trạng thái và mục đích đang xét; không cần chạy cả ba liên tiếp như một công thức sửa máy.

Mô phỏng không cài/gỡ package và không chạy maintainer script. Nó giúp đánh giá kế hoạch, nhưng không bảo đảm bước thật sẽ thành công: mạng, dung lượng, cấu hình, script hoặc trạng thái máy có thể khác.

Mô phỏng không đặc quyền cũng có thể thiếu quyền đọc một phần cấu hình. Cần đọc cảnh báo, và vẫn kiểm tra bản kế hoạch của lệnh thật trước khi trả lời xác nhận. Tùy chọn simulate được mô tả trong [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

-y không phải một phép mô phỏng; đó là lựa chọn tự trả lời đồng ý cho nhiều câu hỏi APT. Nó cũng không bảo đảm mọi câu hỏi cấu hình của các công cụ khác sẽ biến mất. Bài thực hành không dùng -y.

### 3.3. Các dấu hiệu phải dừng để giải thích

Dừng trước khi xác nhận nếu thấy kế hoạch:

- Gỡ nhiều package ngoài đối tượng đã chọn.
- Đổi các thành phần lõi như APT, dpkg, systemd, thư viện nền hoặc công cụ kết nối từ xa.
- Nâng/hạ version ngoài mục đích bài.
- Chọn nguồn hoặc suite không đúng bản Ubuntu.
- Bỏ qua xác thực hoặc yêu cầu ép vượt ràng buộc chưa hiểu.

Đây là cách kiểm soát phạm vi của thao tác đang làm. Không cần gỡ nhiều gói để chứng minh rằng một lệnh remove hoạt động.

## 4. Cài đặt bằng apt install

### 4.1. Cài theo tên gói

```bash
sudo apt install nano
```

APT dùng metadata và trạng thái máy để chọn một kế hoạch. Nếu được chấp nhận, nó lấy các archive cần thiết và điều phối dpkg thực hiện unpack/configure.

Các bước cài có thể chạy maintainer script, cập nhật alternatives, cache hoặc thao tác với dịch vụ tùy gói. Vì vậy, kế hoạch giải dependency không mô tả mọi tác động nghiệp vụ. Với máy chủ thật, cần thời điểm và kiểm tra phù hợp cho ứng dụng đó.

Nếu package đã ở version được chọn, install thông thường có thể báo không cần thay đổi. Nó không mặc định chép lại toàn bộ payload chỉ vì bạn gõ install lần nữa.

Cài trực tiếp một tên đã có cũng có thể ảnh hưởng việc APT coi package là được người dùng chủ động yêu cầu. Không dùng lệnh cài hàng loạt chỉ để “kiểm tra có chưa”; truy vấn trạng thái trước.

### 4.2. Chọn version cụ thể

Cú pháp:

```text
sudo apt install ten-goi=phien-ban-day-du
```

Version phải tồn tại trong dữ liệu/nguồn phù hợp hoặc được cung cấp qua một archive được xác minh. Version Debian có thể gồm epoch và revision; không rút gọn một phần rồi coi vẫn là cùng gói.

Chọn version không bảo đảm dependency tự tương thích. Nếu bản đã cài không còn được kho cung cấp, phải xác định cách khôi phục phù hợp; không trộn kho của bản Ubuntu khác để có đúng chuỗi version.

### 4.3. Cài DEB cục bộ

```text
sudo apt install ./tep-da-xac-minh.deb
```

Đường dẫn ./ phân biệt archive cục bộ với tên gói. APT có thể giải dependency từ nguồn khả dụng, nhưng không làm file của nhà phát hành bất kỳ tự trở nên đáng tin hoặc tương thích.

Không cần dùng dpkg -i rồi mới chạy một lệnh “sửa dependency” theo thói quen khi APT đã xử lý được yêu cầu file cục bộ. Trước hết đọc metadata, nguồn của file và kế hoạch.

### 4.4. Xác minh sau install

Cần có hai lớp:

```text
Trạng thái quản lý gói
    → package/version/state đúng, không còn bước cấu hình lỗi

Hoạt động thực tế
    → chương trình hoặc service làm được chức năng cần có
```

dpkg installed không thay thế phép kiểm tra ứng dụng. Với chương trình dòng lệnh có thể kiểm phiên bản và một tác vụ nhỏ; với daemon cần kiểm trạng thái, log và readiness phù hợp.

## 5. Cài lại bằng apt reinstall

### 5.1. Khi nào reinstall có ích?

Reinstall phù hợp khi cần triển khai lại payload do package quản lý hoặc chạy lại quy trình cài theo kế hoạch, chẳng hạn sau khi đã xác định một tệp chương trình bị hỏng.

```text
sudo apt reinstall ten-goi
```

Không dùng nó như bước đầu cho mọi lỗi. Nếu nguyên nhân là cấu hình ứng dụng, dữ liệu, quyền, thiếu dung lượng hay dependency không tương thích, cài lại payload có thể không xử lý được nguyên nhân đó.

reinstall là dạng tương đương install --reinstall trong APT. Không mặc định từ “cài lại” bảo đảm giữ nguyên version trong mọi trạng thái: hãy đọc version trong kế hoạch, đặc biệt khi candidate đã khác bản installed.

Nếu mục đích là cài lại đúng bản hiện có, ghi nhận version rồi yêu cầu rõ version đó, khi archive còn khả dụng:

```bash
lab_installed_version=$(dpkg-query -W -f='${Version}' nano)
apt-cache policy nano

apt-get --simulate --reinstall install "nano=$lab_installed_version"
```

Chỉ áp dụng ví dụ khi nano thực sự đang installed và biến chứa version hợp lệ. Lệnh thật trong phòng thực hành sẽ dùng chính giá trị đã xác nhận.

### 5.2. Reinstall không phải reset mọi cấu hình

Tách ba loại dữ liệu:

| Loại | Ví dụ | Kỳ vọng khi reinstall |
| --- | --- | --- |
| Payload thường do package quản lý | Executable, thư viện, tài liệu | Có thể được triển khai lại từ archive |
| Conffile được dpkg quản lý | Một số file dưới /etc | Tôn trọng cơ chế giữ thay đổi cục bộ |
| Dữ liệu/cấu hình ứng dụng và người dùng | Nội dung trong home, dữ liệu nghiệp vụ | Không tự biến thành trạng thái ban đầu |

Nếu bạn đã sửa một conffile, reinstall cùng version thông thường giữ thay đổi đó. Việc chủ động xóa conffile cũng có thể được coi là một thay đổi cần tôn trọng, nên reinstall không bảo đảm khôi phục mọi conffile bị thiếu.

dpkg có các lựa chọn đặc biệt cho conffile nhưng không nên bật hàng loạt để chữa một file chưa xác định. Trước khi xử lý, xác minh file thuộc package nào, có phải conffile không và đã sao lưu gì. Hành vi liên quan được mô tả trong [dpkg(1)](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

### 5.3. Reinstall có thể thất bại vì archive không còn

Máy có bản installed không có nghĩa máy vẫn giữ DEB của bản đó hoặc kho còn xuất bản nó. Nếu APT không tìm được archive, đọc policy và nguồn, thay vì lặp lại lệnh hoặc vô hiệu hóa kiểm tra.

Một kế hoạch khôi phục cần quan tâm cả version, dependency, archive và dữ liệu ứng dụng. Không coi tên package là toàn bộ thông tin cần cho phục hồi.

## 6. Conffile và câu hỏi cấu hình

### 6.1. Không phải mọi cấu hình đều là conffile

Conffile là file cấu hình được package khai báo để dpkg quản lý theo cơ chế riêng. Tệp do script sinh, cấu hình do ứng dụng tạo, hoặc cấu hình trong home có thể được quản lý khác.

Xem danh sách gói khai báo:

```bash
dpkg-query -W -f='${Conffiles}\n' nano
```

Đọc đúng file trong kết quả, không suy mọi đường dẫn dưới /etc đều là conffile của package đó. Chính sách bảo toàn cấu hình cục bộ được giải thích trong [Debian Policy về configuration files](https://www.debian.org/doc/debian-policy/ch-files.html#configuration-files).

### 6.2. Khi nào xuất hiện câu hỏi giữ hay thay?

Nếu cấu hình cục bộ đã thay và bản package đem tới cũng có thay đổi liên quan, dpkg có thể hỏi chọn phiên bản. Cần đọc nguyên văn câu hỏi trên máy.

Các lựa chọn thường gặp có ý nghĩa như:

- Giữ phiên bản đang dùng.
- Cài phiên bản do maintainer cung cấp.
- Xem khác biệt.
- Mở shell để kiểm tra trước khi quyết định.

Không nhấn đồng ý mọi câu hỏi chỉ vì muốn cài xong nhanh. Giữ cấu hình cũ có thể bảo toàn tùy biến, nhưng vẫn cần đối chiếu yêu cầu của version mới. Chọn cấu hình mới có thể bỏ tùy biến quan trọng. Quyết định đúng dựa trên diff, backup và nhu cầu ứng dụng.

Cũng không dùng biến môi trường noninteractive như bằng chứng rằng mọi quyết định cấu hình đều phù hợp. Một quy trình không có câu hỏi vẫn cần lựa chọn được thiết kế trước.

## 7. Gỡ bỏ bằng apt remove

### 7.1. Remove giữ khả năng bảo toàn cấu hình

```text
sudo apt remove ten-goi
```

Remove gỡ payload của package, trong khi các conffile và dữ liệu cần thiết cho quy trình cleanup sau có thể còn. Đây là lý do cài lại sau remove có thể nhận lại cấu hình đã chỉnh.

Một trạng thái thường gặp là config-files, được hiển thị dưới dạng rc trong dpkg -l khi lựa chọn là remove và trạng thái hiện tại còn cấu hình. Không phải mọi package sau remove đều bắt buộc còn rc: có gói không có conffile hoặc dữ liệu quản trị cần giữ.

Nếu package đang có service, việc remove có thể thực hiện quy trình dừng/gỡ tích hợp theo script của package. Không coi remove là thao tác chỉ ảnh hưởng file trên đĩa mà không ảnh hưởng người đang dùng dịch vụ.

### 7.2. Remove không tự gỡ tất cả dependency

Gói thư viện được cài tự động có thể vẫn ở lại sau khi package chính bị gỡ. Đây là vấn đề đánh dấu auto/manual và nhu cầu dependency, khác với việc giữ conffile.

APT có thể gợi ý autoremove, nhưng đó là một kế hoạch mới cần đọc. Không nối lệnh autoremove toàn hệ thống vào mọi lệnh remove để “dọn cho sạch”.

Tương tự, nếu gói khác đang cần package bạn gỡ, kế hoạch remove có thể kéo theo những package đó. apt-cache rdepends chỉ là thông tin tham khảo; bản kế hoạch resolver mới cho biết thay đổi dự kiến ở trạng thái hiện tại.

## 8. Purge gỡ cả phần cấu hình do gói quản lý

### 8.1. Có thể purge gói đang cài hoặc đã remove

```text
sudo apt purge ten-goi
```

Purge bao gồm gỡ nếu gói còn được cài và yêu cầu loại bỏ conffile/cleanup theo quy trình package. Có thể purge một tên đang ở config-files, không cần cài lại trước chỉ để gỡ cấu hình.

Sau purge thành công, package không còn installed hay chỉ còn config-files theo nghĩa thông thường. Truy vấn có thể không còn bản ghi, hoặc có thông tin lựa chọn/trạng thái chưa cài; không bắt buộc mọi máy trả đúng một dòng giống nhau.

### 8.2. Purge không đồng nghĩa xóa mọi dữ liệu

Purge không tự quét và xóa các file cá nhân của mọi người dùng trong home. Những tệp cấu hình do ứng dụng/script quản lý ngoài conffile còn phụ thuộc quy trình cleanup của package.

Với ứng dụng có database, volume hoặc nội dung nghiệp vụ, phải xác định cụ thể script và chính sách gỡ. Không hứa rằng purge sẽ giữ nguyên mọi dữ liệu nghiệp vụ; cũng không hứa rằng nó sẽ xóa hết mọi dấu vết.

Cần backup cấu hình và dữ liệu quan trọng trước thay đổi tương ứng, rồi xác minh khả năng phục hồi. Phạm vi conffile và cleanup trong purge được trình bày tại [dpkg --purge](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

### 8.3. Các thao tác dễ nhầm với purge

| Thao tác | Mục đích |
| --- | --- |
| remove | Bỏ package, giữ cấu hình theo cơ chế remove |
| purge | Bỏ package và cấu hình do quy trình purge quản lý |
| autoremove | Xét gói được đánh dấu tự động không còn cần |
| clean/autoclean | Dọn các archive tải về theo phạm vi lệnh |
| Xóa file trong home | Quản lý dữ liệu người dùng, không phải ý nghĩa mặc định của purge |

Dọn archive không gỡ phần mềm đã installed. Purge một package không tự dọn mọi dependency, còn autoremove --purge có phạm vi rộng hơn chỉ một tên bạn đang nghĩ tới. Bài này không dùng các lệnh dọn hàng loạt.

## 9. Chọn thao tác theo nguyên nhân

| Nhu cầu | Hướng bắt đầu |
| --- | --- |
| Cần phần mềm chưa cài | Xem candidate, mô phỏng, install |
| Gói đã cài nhưng nghi payload bị hỏng | Xác minh file, trạng thái, version rồi cân nhắc reinstall |
| Không muốn dùng chương trình nhưng muốn giữ cấu hình | Xem kế hoạch remove |
| Muốn bỏ cả cấu hình package sau khi đã backup | Xem kế hoạch purge |
| Lỗi do một giá trị cấu hình | Đọc và sửa cấu hình có bằng chứng; không mặc định reinstall |
| Cần khôi phục dữ liệu ứng dụng | Dùng quy trình backup/restore của ứng dụng |
| Thiếu dependency hoặc cấu hình gói chưa xong | Tìm lỗi đầu tiên, xem trạng thái và kế hoạch sửa phù hợp |

Không dùng purge rồi install như phép thử đầu tiên trên một dịch vụ có dữ liệu. Một thao tác xóa có thể làm mất chính bằng chứng hoặc cấu hình cần để sửa vấn đề.


## 10. Phòng thực hành có kiểm soát với nano

### 10.1. Vì sao dùng nano?

nano là tiện ích soạn thảo dòng lệnh, không phải một dịch vụ mạng. Trong bài, ta không mở phiên chỉnh sửa tương tác mà chỉ kiểm phiên bản và theo dõi /etc/nanorc.

Một số máy Ubuntu đã cài nano. Khi đó không dùng package đang có cho chu trình gỡ/purge. Chọn một máy ảo tối giản khác, nơi nano chưa được cài và /etc/nanorc chưa tồn tại.

Phạm vi của bài:

- Cài và xử lý đúng package nano.
- Thêm một dòng chú thích hợp lệ vào conffile đã xác nhận.
- Lưu một bản sao của cấu hình và một tệp ghi chú trong thư mục bài.
- Không gỡ package khác, không tự động autoremove và không sửa nguồn APT.

Cài/gỡ nano có thể cập nhật alternatives cho trình soạn thảo. Vì vậy vẫn dùng máy ảo thử nghiệm, không mượn một máy đang phục vụ công việc.

### 10.2. Preflight trước mọi thay đổi package

Có snapshot VM và không chạy đồng thời một trình quản lý gói khác. Sau đó kiểm tra:

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường với sudo cho bài thực hành.\n' >&2
    exit 1
fi

audit_output=$(dpkg --audit 2>&1)
audit_code=$?

if [ "$audit_code" -ne 0 ] || [ -n "$audit_output" ]; then
    printf 'STOP: cần hiểu trạng thái dpkg trước khi thực hành.\n%s\n' \
        "$audit_output" >&2
    exit 1
fi

package_state=$(dpkg-query -W -f='${db:Status-Status}' nano 2>/dev/null)
case "$package_state" in
    ""|not-installed)
        ;;
    *)
        printf 'STOP: nano đã có bản ghi trạng thái cần giữ: %s\n' \
            "$package_state" >&2
        exit 1
        ;;
esac

if sudo test -e /etc/nanorc || sudo test -L /etc/nanorc; then
    printf 'STOP: /etc/nanorc đã tồn tại, không dùng cho bài này.\n' >&2
    exit 1
fi

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PREFLIGHT PASS. Trạng thái config-files cũng là dữ liệu có sẵn cần bảo toàn, không phải lý do để purge cho qua kiểm tra.

Nếu dpkg --audit báo vấn đề, đây không còn là nền sạch của bài. Không chạy một lệnh sửa toàn hệ thống theo phản xạ rồi tiếp tục chu trình gỡ.

### 10.3. Cập nhật thông tin và kiểm tra kế hoạch install

```bash
sudo apt update

apt-cache policy nano
apt-get --simulate install nano
```

Xác nhận candidate đến từ nguồn Ubuntu phù hợp. Nếu update lỗi nguồn/chữ ký, giải thích trước khi tiếp tục. Nếu kế hoạch gỡ package hoặc đổi thành phần ngoài ý định, dừng phòng thực hành để xem nguyên nhân.

Không thêm PPA, không đổi codename và không nâng toàn hệ thống chỉ để cài nano.

## 11. Cài mới và xác minh

### 11.1. Thực thi install

```bash
sudo apt install nano
```

Không dùng -y. Đọc bản kế hoạch thật và chỉ chấp nhận tập thay đổi đã hiểu.

Sau khi lệnh hoàn tất:

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' nano

command -v nano
nano --version
dpkg-query -W -f='${Conffiles}\n' nano
```

Kỳ vọng nano ở installed và lệnh --version chạy được. Nếu command -v trỏ tới một executable tự tạo ngoài package, xác định lại chương trình đang kiểm thay vì dùng kết quả đó làm bằng chứng cho gói vừa cài.

Chỉ chuyển sang sửa cấu hình khi danh sách Conffiles thực sự có /etc/nanorc, file tồn tại và thuộc package vừa cài. Nếu bản package trên máy tổ chức khác, dừng phần sửa để xác minh; không đoán một tệp dưới /etc.

### 11.2. Ghi version của lần thử

```bash
lab_nano_version=$(dpkg-query -W -f='${Version}' nano)
printf 'Version dùng trong chu trình: %s\n' "$lab_nano_version"

dpkg -S /etc/nanorc
ls -l -- /etc/nanorc
```

Giữ cùng phiên Bash để dùng các biến trong bài. Nếu mở phiên mới, đọc lại dữ kiện đã ghi; không truyền một biến rỗng vào thao tác chọn version.

Version này dùng để so sánh các bước, không bảo đảm repository giữ archive vĩnh viễn. Trước những lần cài lại, vẫn đọc kế hoạch và khả năng lấy đúng archive.

## 12. Tạo một thay đổi cấu hình đã sao lưu

Tạo thư mục mới dưới home, sao lưu file rồi mới thêm marker:

```bash
lab_nano_dir=$(mktemp -d "$HOME/lab-apt-nano.XXXXXX") &&
sudo cp -a -- /etc/nanorc "$lab_nano_dir/nanorc.before" &&
printf '%s\n' 'Ghi chú của bài; không phải payload do nano cài.' \
    > "$lab_nano_dir/user-note.txt" &&
printf '\n# LAB_APT_NANO_KEEP_CONFIG\n' |
    sudo tee -a /etc/nanorc >/dev/null
```

Các bước được nối để bước sau chỉ chạy khi bước trước thành công. Nếu có lỗi, dừng và xác minh bản sao lưu trước khi tiếp tục. Không giả định chỉ vì thư mục đã tồn tại là file đã được sao lưu đầy đủ.

Dòng bắt đầu bằng # là chú thích, không thay hành vi soạn thảo. Không dùng bài này để thử một cấu hình sai rồi gây lỗi ứng dụng.

Kiểm tra:

```bash
printf 'Thư mục bài: %s\n' "$lab_nano_dir"
sudo ls -l -- "$lab_nano_dir/nanorc.before"

grep -n -F 'LAB_APT_NANO_KEEP_CONFIG' /etc/nanorc
sha256sum /etc/nanorc
cat "$lab_nano_dir/user-note.txt"
```

Bản sao nằm trong thư mục bài riêng, không phải dữ liệu mà purge nano tự quản lý. Tệp user-note.txt giúp quan sát một dữ liệu trong home không do package cài.

## 13. Cài lại đúng version và quan sát cấu hình

### 13.1. Xem kế hoạch reinstall

```bash
apt-cache policy nano

apt-get --simulate --reinstall install "nano=$lab_nano_version"
```

Xác nhận đang cài lại đúng version, không có thay đổi khác. Nếu bản đó không còn tải được hoặc version hiện tại đã thay do một giao dịch khác, dừng để cập nhật nhận định; không chấp nhận một downgrade/upgrade ngoài bài.

Thực thi:

```bash
sudo apt reinstall "nano=$lab_nano_version"
```

Nếu xuất hiện câu hỏi cấu hình không như dự kiến của việc cài lại cùng archive, đọc thông tin và diff trước khi chọn. Đừng trả lời tự động để ép kết quả giống bài.

### 13.2. Đọc lại trạng thái và marker

```bash
dpkg-query -W \
    -f='${Version}\t${db:Status-Abbrev}\n' nano

nano --version
grep -n -F 'LAB_APT_NANO_KEEP_CONFIG' /etc/nanorc
sha256sum /etc/nanorc
```

Với cùng version, thay đổi chú thích trong conffile thông thường được giữ. Cài lại không tự đưa /etc/nanorc về nội dung trước marker.

Đây là hành vi có chủ đích để bảo toàn thay đổi của quản trị viên. Không coi marker còn lại là “reinstall không chạy”.

Bài không yêu cầu xóa hoặc làm hỏng executable để tạo cớ cài lại. Trên máy thật, xác minh nguyên nhân payload hỏng trước khi chọn thao tác phục hồi.

## 14. Remove rồi quan sát phần còn lại

### 14.1. Mô phỏng và gỡ đúng package

```bash
apt-get --simulate remove nano
```

Chỉ tiếp tục nếu kế hoạch có phạm vi đã hiểu:

```bash
sudo apt remove nano
```

Sau đó:

```bash
dpkg-query -W \
    -f='${binary:Package}\t${db:Status-Abbrev}\t${db:Status-Status}\n' nano

ls -l -- /etc/nanorc
grep -n -F 'LAB_APT_NANO_KEEP_CONFIG' /etc/nanorc
cat "$lab_nano_dir/user-note.txt"
```

Trong ca nano có conffile này, kết quả mong đợi là trạng thái config-files, thường có ký hiệu rc, và /etc/nanorc vẫn còn marker. Tệp ghi chú riêng trong home cũng còn.

Remove thành công không có nghĩa mọi dấu vết của package phải biến mất. Phần cấu hình được giữ chính là điểm cần chứng minh.

Không chạy nano để suy package còn installed chỉ vì shell hoặc PATH có một chương trình cùng tên từ nơi khác. Dùng bản ghi package và đường dẫn đã xác định.

### 14.2. Cài lại sau remove vẫn có thể dùng cấu hình cũ

Để kiểm tra ý tưởng “remove rồi install sẽ reset”:

```bash
apt-get --simulate install "nano=$lab_nano_version"
sudo apt install "nano=$lab_nano_version"

dpkg-query -W -f='${Version}\t${db:Status-Abbrev}\n' nano
grep -n -F 'LAB_APT_NANO_KEEP_CONFIG' /etc/nanorc
```

Chỉ thực thi lệnh cài sau khi đọc mô phỏng và bản kế hoạch thật. Nếu đúng archive và không có biến thể khác, marker vẫn được giữ theo cơ chế conffile.

Như vậy, remove rồi install không tự tạo một trạng thái cấu hình hoàn toàn mới. Nếu mục tiêu là sửa cấu hình, cần quyết định rõ file nào cần thay và backup nào dùng để phục hồi.

## 15. Purge và đối chiếu với dữ liệu trong home

### 15.1. Đọc kế hoạch rồi purge

Đến đây nano lại đang installed. Xem kế hoạch:

```bash
apt-get --simulate purge nano
```

Nếu phạm vi đúng:

```bash
sudo apt purge nano
```

Nếu chỉ muốn bỏ phần config-files ngay sau bước remove, cũng có thể purge trực tiếp lúc đó; không cần cài lại trước. Trong chu trình hiện tại, bước cài sau remove chỉ nhằm chứng minh cấu hình cũ được dùng lại.

### 15.2. Kiểm tra kết quả purge

```bash
dpkg-query -W \
    -f='${binary:Package}\t${db:Status-Abbrev}\t${db:Status-Status}\n' nano

if [ -e /etc/nanorc ] || [ -L /etc/nanorc ]; then
    printf '/etc/nanorc vẫn còn: cần xác minh nguyên nhân.\n'
else
    printf '/etc/nanorc đã được loại bỏ theo purge.\n'
fi

cat "$lab_nano_dir/user-note.txt"
sudo ls -l -- "$lab_nano_dir/nanorc.before"
dpkg --audit
```

Thông thường không còn nano installed hay config-files và conffile /etc/nanorc đã bị loại bỏ. dpkg-query có thể báo không có bản ghi; đó là kết quả dự kiến sau purge, không phải lý do cài lại để làm truy vấn hết lỗi.

Tệp ghi chú và bản sao lưu của bài vẫn ở home. Purge không biết chúng là “dữ liệu cần xóa” chỉ vì tên thư mục chứa chữ nano.

Nếu /etc/nanorc còn, đọc trạng thái, log và file thực tế. Không dùng rm để làm kết quả trông giống mong đợi rồi kết luận purge đã xử lý đúng.

### 15.3. Trạng thái kết thúc

Trong phòng thực hành này:

- Nano không còn được cài do chính bài đã purge.
- Conffile của lần cài thử không còn.
- Thư mục bài cùng ghi chú/bản sao lưu được giữ để xem lại.
- Không gỡ package khác và không chạy autoremove toàn máy.
- Dependency có thể còn; nếu cần dọn trong một công việc khác, phải xem kế hoạch riêng.

APT index đã được cập nhật và một số dependency/metadata có thể thay đổi trong phạm vi kế hoạch được chấp nhận. Không mô tả purge nano là khôi phục nguyên vẹn snapshot toàn máy. Nếu cần trở lại đúng ảnh máy ban đầu, dùng cơ chế snapshot VM đã chuẩn bị.

## 16. Đối chiếu toàn bộ chu trình

Giả định các bước đều dùng đúng version của bài và không có tiến trình khác thay đổi package:

| Mốc | Payload nano | /etc/nanorc | Ghi chú riêng trong home |
| --- | --- | --- | --- |
| Trước bài | Chưa có | Chưa có | Chưa tạo |
| Sau install | Có | Bản package cung cấp | Chưa tạo |
| Sau thêm marker | Có | Có marker | Có |
| Sau reinstall cùng version | Có | Thông thường giữ marker | Có |
| Sau remove | Đã gỡ | Giữ marker | Có |
| Sau install lại | Có | Dùng lại cấu hình đã giữ | Có |
| Sau purge | Đã gỡ | Conffile được loại bỏ | Có |

Bảng không phải lời hứa cho mọi application data hay mọi script gói. Nó mô tả ca nano đã xác nhận conffile. Với package khác, đọc metadata, script, tài liệu ứng dụng và log trước khi kết luận.

## 17. Các tình huống chẩn đoán

### 17.1. Reinstall xong nhưng một tùy chọn sai vẫn còn

Có thể tùy chọn nằm trong conffile đã được giữ, file do ứng dụng quản lý hoặc cấu hình trong home. Hãy tìm nguồn cấu hình có hiệu lực và sửa đúng giá trị sau backup.

Đừng lặp lại reinstall nhiều lần rồi chuyển sang purge khi chưa biết dữ liệu nào sẽ mất. Việc triển khai lại executable không tự sửa một địa chỉ database sai.

### 17.2. Đã xóa một conffile, reinstall vẫn không tạo lại

Việc xóa conffile có thể được xem là thay đổi cục bộ cần giữ. Phân biệt với payload thường bị thiếu. Xác nhận file còn thuộc danh sách Conffiles và xem cơ chế của package.

Có thể cần phục hồi có chủ đích từ backup hoặc archive đúng version, với owner/mode và kiểm tra ứng dụng tương ứng. Không bật lựa chọn ép thay mọi conffile như bước mặc định cho cả hệ thống.

### 17.3. Apt không tải được version cần reinstall

Đọc installed/candidate và version table. Kho có thể không còn bản archive đó, cache cũng có thể đã dọn.

Cần nguồn artifact phù hợp và kế hoạch dependency tương thích. Không đổi sang codename của Ubuntu khác hoặc bỏ xác thực để thỏa một chuỗi version.

### 17.4. Remove một package nhưng kế hoạch gỡ thêm nhiều gói

Package khác có thể phụ thuộc vào nó hoặc một lựa chọn resolver tạo ra tập gỡ rộng hơn. Dừng ở bước xác nhận, đọc quan hệ và đánh giá mục tiêu thật.

Một gói có ít dung lượng vẫn có thể là mắt xích của phần mềm quan trọng. Không suy phạm vi tác động từ kích thước archive.

### 17.5. Purge ứng dụng có database

Tên thao tác không đủ để biết database còn hay mất. Package có thể giữ data directory, hoặc có script/câu hỏi cleanup riêng.

Cần xác định dữ liệu, cấu hình, credential và cách phục hồi trước. Kiểm tra backup theo nhu cầu ứng dụng, không chỉ chép một file dưới /etc rồi gọi đó là đủ.

### 17.6. Lệnh bị lock hoặc cấu hình dang dở

Nếu một APT/dpkg khác hoặc cập nhật tự động đang chạy, đợi/quan sát tiến trình đúng cách. Không xóa lock đang được giữ.

Nếu bước cấu hình lỗi, ghi lỗi đầu tiên, package và thời điểm. Một lần cài có thể đã thay một phần máy trước lỗi; không cam kết rollback tự động. Không dùng remove/purge tùy tiện chỉ để dọn dòng failed trước khi hiểu nguyên nhân.

## 18. Theo dõi trạng thái và log

### 18.1. Trạng thái package

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${db:Status-Abbrev}\t${db:Status-Status}\n' ten-goi

dpkg -s ten-goi
```

Thay ten-goi bằng tên đã xác minh. Nếu package không còn bản ghi sau purge, ghi nhận điều đó thay vì coi mọi mã trả về khác 0 là lỗi hệ thống.

Một số ký hiệu hữu ích:

| Ký hiệu | Ý nghĩa cần đọc |
| --- | --- |
| ii | Lựa chọn cài, trạng thái installed |
| rc | Lựa chọn gỡ, còn config-files |
| iU | Được chọn cài, mới unpacked |
| iF | Được chọn cài, cấu hình chưa hoàn tất |

Trạng thái chữ hoa cần xem xét nguyên nhân, không giải quyết bằng cách sửa tay bản ghi.

### 18.2. Log của giao dịch và dpkg

Các vị trí thường dùng:

- /var/log/apt/history.log: lịch sử yêu cầu và tập thay đổi.
- /var/log/apt/term.log: đầu ra trong quá trình xử lý.
- /var/log/dpkg.log: các bước trạng thái ở tầng dpkg.

Chúng có thể được rotate hoặc không được lưu giống nhau giữa các môi trường. Xem thời gian của lần thao tác và lỗi đầu tiên, không chỉ dòng cuối cùng “returned an error code”.

Không xóa journal/log hoặc cơ sở dữ liệu package để làm máy trông sạch sau bài. Với vấn đề liên quan dịch vụ, tiếp tục kiểm tra trạng thái systemd và log ứng dụng theo đúng phạm vi.

## 19. Bài tập tự kiểm tra

### 19.1. Câu hỏi

1. Một gói đã ở đúng version candidate. Gõ apt install lần nữa có chắc triển khai lại mọi payload không?
2. Muốn cài lại đúng version đang có, vì sao cần ghi version và đọc kế hoạch thay vì chỉ tin từ reinstall?
3. Reinstall có bảo đảm xóa các tùy biến trong /etc và home không?
4. Một conffile đã được người quản trị xóa. Vì sao reinstall có thể không tạo lại nó?
5. Sau remove, dpkg báo rc. Có nghĩa chương trình vẫn installed đầy đủ không?
6. Có thể purge một package đang chỉ còn config-files mà không install lại trước không?
7. Purge có nghĩa xóa mọi dữ liệu nghiệp vụ và mọi cấu hình trong home không?
8. Vì sao remove package A có thể đề nghị gỡ thêm package B?
9. Remove xong APT gợi ý autoremove. Có nên chạy luôn để kết thúc bài không?
10. Một mô phỏng không báo lỗi. Có đủ chứng minh maintainer script và ứng dụng sẽ chạy thành công không?
11. -y có phải cách xem trước mọi thay đổi mà chưa thực thi không?
12. Một gói có database đang lỗi cấu hình. Có nên purge rồi install để thử trước khi xác định dữ liệu và backup không?

### 19.2. Gợi ý đối chiếu

1. Không. Install có thể kết luận không cần thay đổi; reinstall mới thể hiện mục đích triển khai lại.
2. Chính sách/version khả dụng có thể đã thay. Cần xác nhận archive và tập version thực sự được xử lý.
3. Không. Conffile tôn trọng thay đổi cục bộ; cấu hình/dữ liệu khác có cơ chế riêng.
4. Việc xóa có thể được coi là thay đổi có chủ đích cần bảo toàn. Cần phục hồi file có mục tiêu.
5. Không. rc là còn config-files sau lựa chọn gỡ, khác installed.
6. Có. Purge xử lý cả package đã remove và phần cấu hình còn lại.
7. Không. Phạm vi cleanup phụ thuộc package; dữ liệu home không tự được quét xóa. Với dữ liệu nghiệp vụ phải xác minh cụ thể.
8. B có thể phụ thuộc A hoặc bị ảnh hưởng bởi ràng buộc. Đọc kế hoạch và lý do trước khi xác nhận.
9. Không mặc định. Autoremove là tập thay đổi riêng theo auto/manual và dependency, cần đọc lại.
10. Không. Mô phỏng không chạy script, không kiểm mọi điều kiện runtime và có thể khác trạng thái lúc cài thật.
11. Không. -y chấp nhận nhiều câu hỏi để thực thi; simulate mới là công cụ xem kế hoạch.
12. Không. Cần hiểu dữ liệu, cấu hình và cách phục hồi trước một thao tác có thể xóa.

### 19.3. Bài tập chọn thao tác

Xét ba ca độc lập:

- Ca A: executable do package quản lý bị hỏng, cấu hình hiện tại đã xác nhận đúng và có backup.
- Ca B: không dùng chương trình nữa nhưng muốn giữ cấu hình để có thể cài lại.
- Ca C: không dùng chương trình nữa, đã kiểm tra dữ liệu và muốn bỏ cả conffile do gói quản lý.

Hãy chọn thao tác khởi đầu và nêu một kiểm tra bắt buộc.

Tự đối chiếu: A có thể cân nhắc reinstall đúng version sau khi xác minh payload và kế hoạch; B xem remove và các package bị kéo theo; C xem purge sau backup và xác minh cleanup. Cả ba đều cần đọc kế hoạch, kiểm tra trạng thái và xác nhận kết quả theo mục tiêu riêng. Không cộng dữ liệu của ba ca thành một chu trình bắt buộc trên cùng máy.

## 20. Tiêu chí hoàn thành

Bạn hoàn thành khi giải thích được khác biệt giữa install, reinstall, remove và purge bằng trạng thái package cùng dữ liệu còn lại.

Trong ca thực hành, cần chứng minh marker conffile được giữ qua reinstall và remove/install, rồi được loại bỏ bởi purge của package; ghi chú/bản sao riêng trong home vẫn còn. Không làm chu trình này trên một package đã được dùng từ trước.

Trước khi xác nhận một lệnh, cần biết toàn bộ tập package sẽ thay đổi. Sau khi lệnh xong, đọc trạng thái và kiểm tra chức năng hoặc dữ liệu đúng mục đích. Không dùng reinstall như nút reset, và không dùng purge như lời hứa xóa sạch hoặc bảo toàn mọi dữ liệu.
