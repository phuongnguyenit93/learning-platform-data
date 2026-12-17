# Xử lý kho bên thứ ba bị vô hiệu hóa và gói lỗi thời sau nâng cấp

Sau khi nâng cấp Ubuntu, một ứng dụng vẫn có thể chạy nhưng không còn nhận bản cập nhật từ kho đã cài nó. Ngược lại, một gói được APT đề nghị gỡ không nhất thiết là phần mềm đã hết hỗ trợ. Bài này hướng dẫn tách hai vấn đề đó để phục hồi nguồn cập nhật và dọn gói có kiểm soát.

Phạm vi là gói DEB do APT/dpkg quản lý trên máy trạm và máy chủ Linux, lấy Ubuntu làm môi trường thực hành. Ubuntu 24.04 LTS, mã `noble`, là nền lab hợp lệ; ví dụ hậu nâng cấp dùng tình huống 22.04 LTS (`jammy`) lên 24.04 LTS. Nếu thực hành với bản đích mới hơn, phải kiểm tra đường nâng cấp được Ubuntu hỗ trợ và hỗ trợ của từng nhà cung cấp, không suy ra rằng kho nào cũng đã sẵn sàng.

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định kho đang hoạt động, kho bị tắt và nguồn cung cấp phiên bản gói.
- Phân biệt gói không còn trong kho, phụ thuộc không dùng nữa và gói bị giữ phiên bản.
- Quyết định bật lại kho, thay thế ứng dụng, giữ tạm có thời hạn hoặc gỡ gói, với bước mô phỏng trước thay đổi.

## 1. Vì sao kho bị tắt nhưng ứng dụng vẫn còn?

Công cụ nâng cấp bản phát hành Ubuntu vô hiệu hóa các kho bên thứ ba, bao gồm PPA, nhằm hạn chế xung đột với hệ thống đích. Việc tắt nguồn không đồng nghĩa gỡ toàn bộ phần mềm từng lấy từ nguồn đó. Sau nâng cấp, người quản trị cần xem xét lại tính tương thích trước khi bật lại. Đây là hành vi dự kiến, không phải lý do để khôi phục tất cả cấu hình kho cũ. [Hướng dẫn nâng cấp Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

Có ba lớp cần kiểm tra riêng:

```text
Khai báo kho           → APT có được phép đọc nguồn này?
Chỉ mục của kho       → APT hiện biết những phiên bản nào?
Gói đã cài trong dpkg → Máy thực tế đang có phiên bản nào?
```

Ứng dụng khởi động thành công chỉ chứng minh được một phần của lớp cuối. Nó không chứng minh rằng bản vá bảo mật vẫn được cung cấp, rằng lần cài lại sau này sẽ thành công, hay rằng mọi chức năng đều tương thích với thư viện mới.

## 2. Đừng dùng một nhãn “gói cũ” cho mọi trường hợp

| Trạng thái | Ý nghĩa cần hiểu | Cách xử lý ban đầu |
|---|---|---|
| Có phiên bản mới trong nguồn đang bật | Gói có thể nâng cấp | Xem phiên bản ứng viên và tác động |
| Obsolete theo APT | Gói đã cài không còn hiện diện trong các kho mà APT biết | Kiểm tra nguồn bị tắt hoặc thiếu, không gỡ ngay |
| Tự động cài và không còn cần làm phụ thuộc | Ứng viên cho autoremove | Kiểm tra máy có dùng trực tiếp không |
| Hold | Có chính sách giữ gói, không cho thay đổi tự động | Tìm lý do trước khi bỏ hold |
| Chỉ còn cấu hình, thường hiện `rc` trong `dpkg -l` | Nội dung gói đã bị gỡ, còn cấu hình do dpkg quản lý | Không nhầm với ứng dụng đang cài |

APT có các mẫu tìm kiếm riêng: `?obsolete`/`~o`, `?garbage`/`~g`, `?upgradable`/`~U` và `?config-files`/`~c`. Chúng không đồng nghĩa với nhau. [Tài liệu apt-patterns(7)](https://manpages.debian.org/bookworm/apt/apt-patterns.7.en.html).

Dấu tự động/thủ công thể hiện quan hệ quản lý phụ thuộc. `manual` ngăn việc tự động gỡ vì không còn gói khác phụ thuộc; `hold` ngăn thay đổi tự động phiên bản/trạng thái. Không dùng hold như một giải pháp bảo mật lâu dài. [Tài liệu apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

> “Không còn trong chỉ mục hiện tại” không tự động có nghĩa “nhà cung cấp đã ngừng phát triển”. Kho bị tắt, chỉ mục chưa tải được hoặc một gói DEB nội bộ đều có thể tạo tình huống này.

## 3. Lập hồ sơ trước khi sửa

Quy trình dưới đây là đề xuất vận hành cho bài thực hành. Trên máy chủ đang phục vụ người dùng, hãy có bản sao lưu dữ liệu ứng dụng đã kiểm tra khôi phục, cửa sổ bảo trì và cách truy cập console nếu mạng/SSH bị ảnh hưởng. Snapshot VM không thay thế bản sao lưu độc lập.

### 3.1. Ghi nhận nền hệ thống

Các lệnh sau chỉ đọc thông tin:

```bash
cat /etc/os-release
dpkg --print-architecture
uname -r
apt-mark showhold
dpkg --audit
systemctl --failed
```

Ghi lại `VERSION_CODENAME`, kiến trúc và lỗi đang tồn tại. `dpkg --audit` kiểm tra tính nhất quán của trạng thái gói, ví dụ gói chỉ cài một phần; nó không chứng nhận ứng dụng chạy đúng hay đã có đủ bản vá. [Tài liệu dpkg(1)](https://manpages.ubuntu.com/manpages/noble/man1/dpkg.1.html).

Nếu nâng cấp trước đó chưa kết thúc hoặc audit báo lỗi, ưu tiên xử lý trạng thái chưa hoàn tất trước khi dọn gói. Không chạy nhiều trình quản lý gói đồng thời và không xóa tệp khóa APT/dpkg để “mở đường”.

### 3.2. Sao lưu cấu hình APT

Khối sau **có ghi dữ liệu**, nhưng chỉ tạo thư mục sao lưu, chưa thay đổi nguồn:

```bash
backup="/root/apt-before-repo-review-$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 0700 "$backup"
sudo cp -a /etc/apt "$backup/"
printf 'Ban sao cau hinh: %s\n' "$backup"
```

Đây không phải bản sao lưu toàn bộ máy hoặc các gói nhị phân. Khi hoàn tác một chỉnh sửa nguồn, đối chiếu đúng tệp đã sửa; không chép đè toàn bộ cấu hình APT của bản Ubuntu cũ lên hệ thống mới.

### 3.3. Kiểm kê tệp nguồn

```bash
find /etc/apt/sources.list.d -maxdepth 1 -type f -printf '%f\n'
if [ -f /etc/apt/sources.list ]; then
    sed -n '1,200p' /etc/apt/sources.list
fi
```

Đọc tiếp từng tệp nguồn liên quan bằng trình xem văn bản. Trên Ubuntu 24.04, cấu hình kho Ubuntu mặc định chuyển sang `/etc/apt/sources.list.d/ubuntu.sources`, dạng deb822. Máy đã nâng cấp hoặc tùy biến vẫn cần kiểm kê thực tế, không chỉ đọc một tệp quen thuộc. [Ghi chú phát hành Ubuntu 24.04 LTS](https://documentation.ubuntu.com/release-notes/24.04/).

Lập một bảng ngắn:

| Tệp/stanza | Nhà cung cấp | Suite hiện ghi | Bật/tắt | Gói cần dùng | Bằng chứng hỗ trợ bản đích |
|---|---|---|---|---|---|
| Tệp thực tế trên máy | Ubuntu/PPA/vendor/nội bộ | Giá trị thực tế | Theo nội dung và đuôi tệp | Tên gói | Liên kết tài liệu hoặc chưa rõ |

`universe` và `multiverse` là các thành phần của kho Ubuntu, không phải đồng nghĩa với PPA. Một mirror nội bộ cũng không tự động là kho phần mềm bên thứ ba; cần biết nó sao chép nội dung nào.

## 4. Đọc đúng trạng thái vô hiệu hóa

### 4.1. Hai kiểu định dạng

Với tệp `.list`, dấu `#` biến phần còn lại của dòng thành chú thích:

```text
# deb [signed-by=/etc/apt/keyrings/vendor.gpg] https://repo.vendor.example/ubuntu jammy main
```

Với tệp `.sources`, có thể tắt cả stanza bằng `Enabled: no`:

```text
Types: deb
URIs: https://repo.vendor.example/ubuntu
Suites: jammy
Components: main
Signed-By: /etc/apt/keyrings/vendor.gpg
Enabled: no
```

Đây là **cấu hình giả để đọc hiểu**, không phải kho để thêm vào máy. Miền `.example` không phải nhà cung cấp thật.

APT đọc định dạng tương ứng với đuôi `.list` và `.sources`. Các bản sao có hậu tố như `.distUpgrade` hoặc `.save` không phải nguồn hoạt động chỉ vì chứa nội dung `deb`. Trong deb822, mỗi stanza cách nhau bằng dòng trống; bật một stanza không bật các stanza còn lại. [Tài liệu sources.list(5)](https://manpages.debian.org/bookworm/apt/sources.list.5.en.html).

### 4.2. Điều kiện để bật lại một kho

Chỉ tiếp tục khi đã trả lời được cả năm câu hỏi:

1. **Còn cần phần mềm này không?** Ai sở hữu ứng dụng và dữ liệu của nó?
2. **Nhà cung cấp hỗ trợ chính xác bản Ubuntu và kiến trúc nào?** Có thể họ dùng codename Ubuntu hoặc suite riêng như `stable`; theo tài liệu của họ, không đoán.
3. **Nguồn cập nhật đúng là gì?** Kiểm tra URI, suite, component, kênh và hướng dẫn di chuyển chính thức. Không lấy một bài hướng dẫn cũ làm bằng chứng hỗ trợ bản đích.
4. **Khóa ký có đúng và còn hợp lệ không?** Dùng đường phân phối khóa của nhà cung cấp đã xác minh. Với khóa tách tệp, dùng `Signed-By` trỏ tới keyring phù hợp, không nhập một khóa lạ vào vùng tin cậy chung.
5. **Gói sẽ thay thế những gì?** Đặc biệt thận trọng nếu kho cung cấp phiên bản thay thế thư viện hệ thống hoặc gói cùng tên với Ubuntu.

Kho DEB bên ngoài có thể gây xung đột tệp và phụ thuộc với kho Ubuntu; sự tương thích trên bản cũ không bảo đảm tương thích sau nâng cấp. Một lựa chọn khác là chuyển sang gói Ubuntu hoặc bản Snap phù hợp, nhưng vẫn phải kiểm tra nhà phát hành, quyền truy cập và quy trình chuyển dữ liệu. Không coi đổi định dạng gói là thao tác không cần thử nghiệm. [Hướng dẫn về rủi ro kho bên thứ ba của Ubuntu](https://ubuntu.com/server/docs/explanation/software/third-party-repository-usage/).

### 4.3. Phục hồi từng nguồn, không sửa hàng loạt

Khi đủ bằng chứng, sửa **đúng tệp/stanza đã xác định** bằng trình soạn thảo có quyền quản trị:

- Áp dụng khai báo cho bản đích theo tài liệu nhà cung cấp.
- Bỏ chú thích đúng dòng `deb`, hoặc đổi `Enabled: no` thành `Enabled: yes`.
- Kiểm tra không có một khai báo hoạt động khác trùng URI/suite/component.
- Giữ bản sao trước sửa và ghi lại thay đổi.
- Bật một kho rồi kiểm tra, không bật tất cả cùng lúc.

Không tìm-thay toàn bộ `jammy` thành `noble`, không phục hồi hàng loạt `*.distUpgrade`. Việc máy dùng `noble` không buộc mọi kho vendor phải có suite mang tên đó.

Sau mỗi lần sửa:

```bash
sudo apt update
```

Lệnh cập nhật chỉ mục, **không nâng cấp các gói đã cài**. Đọc toàn bộ lỗi/cảnh báo; nếu có thông báo dùng chỉ mục cũ thì chưa thể tin kết quả kiểm kê. [Hướng dẫn quản lý gói của Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

Nếu APT báo lỗi chữ ký, kho không có Release file hoặc dữ liệu hết hạn, dừng dùng nguồn đó để chẩn đoán. Không “sửa” bằng `trusted=yes`, `allow-insecure=yes` hay tắt kiểm tra chữ ký. Chữ ký hợp lệ xác thực chuỗi phân phối, không chứng minh phần mềm vô hại hoặc tương thích. [Tài liệu apt-secure(8)](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

## 5. Chẩn đoán từng gói sau khi chỉ mục đã ổn định

### 5.1. Tạo danh sách để xem xét

```bash
apt list --installed '~o'
apt list --upgradable
```

Giữ nguyên dấu nháy quanh `~o`. Danh sách đầu giúp tìm gói đã cài không có trong các kho hiện biết; nó không phải danh sách được phép gỡ. Một kho đang bị tắt có thể khiến phần mềm cần thiết xuất hiện tại đây.

Đừng tự động nối đầu ra `apt list` vào `xargs apt remove`. Đầu ra phục vụ người đọc và, quan trọng hơn, việc không còn nguồn không nói lên nhu cầu sử dụng.

### 5.2. Xem gói, phiên bản và phụ thuộc ngược

Đặt `pkg` bằng **một tên gói thực tế đã chọn để kiểm tra**. Ví dụ dưới đây dùng `bash` làm đối chứng thường có sẵn, không phải đề nghị gỡ shell:

```bash
pkg='bash'
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' "$pkg"
apt-cache policy "$pkg"
apt-cache rdepends --installed "$pkg"
apt-mark showmanual "$pkg"
apt-mark showauto "$pkg"
```

`apt-cache policy` giúp đọc chính sách chọn phiên bản: phiên bản đang cài, ứng viên, bảng phiên bản và nguồn tương ứng. Nó dựa vào bộ nhớ đệm APT; truy vấn chạy được khi offline không bảo đảm thông tin còn mới. `rdepends` cho biết các gói phụ thuộc ngược theo metadata. [Tài liệu apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Cách suy luận:

- Có nguồn tải phù hợp trong bảng phiên bản: kiểm tra đó có đúng nguồn dự định hay không.
- Chỉ còn `/var/lib/dpkg/status`: APT biết bản đang cài từ cơ sở dữ liệu cục bộ; dòng này không phải máy chủ tải gói.
- `Candidate` bằng `Installed` **không đủ** để kết luận có nguồn cập nhật. Bản cục bộ cũng có thể vẫn là ứng viên.
- Bản Ubuntu trong kho thấp hơn bản vendor đang cài: việc tắt vendor không tự động hạ phiên bản về Ubuntu.
- Không có phụ thuộc ngược không chứng minh “không ai dùng”. Script, cron, ứng dụng tự chép vào `/opt` hoặc người dùng trực tiếp có thể không khai báo quan hệ trong dpkg.

Lưu hồ sơ thay đổi và đối chiếu lịch sử cài gói nếu cần tìm nguồn cũ. Đừng suy nguồn phát hành chỉ từ hậu tố trong chuỗi phiên bản.

## 6. Chọn hướng xử lý trước khi gỡ

| Tình huống đã xác minh | Quyết định hợp lý | Điều kiện trước khi áp dụng |
|---|---|---|
| Vendor hỗ trợ bản đích, phần mềm còn cần | Bật nguồn đúng rồi cập nhật có kiểm soát | Nguồn/khóa hợp lệ, ứng viên đúng, thử trên lab |
| Có gói thay thế trong Ubuntu | Chuyển sang gói được chọn | Kiểm tra phiên bản, cấu hình, plugin và định dạng dữ liệu |
| Có bản Snap phù hợp | Lập kế hoạch chuyển ứng dụng | Kiểm tra publisher, confinement/quyền và đường dẫn dữ liệu |
| Chưa có bản tương thích, ứng dụng quan trọng | Giữ nguồn tắt, đánh giá phương án di chuyển hoặc khôi phục | Ghi rủi ro thiếu bản vá, người chịu trách nhiệm và hạn xử lý |
| Phần mềm không còn dùng | Gỡ gói cụ thể sau kiểm tra | Đã sao lưu, biết dịch vụ bị ảnh hưởng, mô phỏng không gỡ ngoài ý muốn |
| Phụ thuộc tự động được đề nghị dọn | Xem xét autoremove riêng | Xác nhận không dùng trực tiếp và không mất khả năng boot/truy cập |

Giữ một gói không còn nhận bản vá chỉ là biện pháp tạm thời. Nếu không chấp nhận được rủi ro, chọn di chuyển ứng dụng hoặc khôi phục môi trường tương thích thay vì ghép kho Ubuntu cũ vào hệ thống mới.

### 6.1. Mô phỏng giao dịch

Sau khi đặt lại `pkg` thành đúng gói cần xử lý, chọn **một** giao dịch phù hợp:

```bash
# Xem việc cài/cập nhật gói sẽ kéo theo gì
sudo apt-get -s install "$pkg"

# Hoặc xem tác động nếu gỡ gói đã quyết định không dùng
sudo apt-get -s remove "$pkg"

# Xem riêng các phụ thuộc APT muốn tự động dọn
sudo apt-get -s autoremove
```

Đây là các phương án độc lập, không phải chuỗi bắt buộc chạy. `-s` là mô phỏng; các dòng `Inst`, `Conf`, `Remv` cho biết thao tác dự kiến. Mô phỏng không chạy đầy đủ kịch bản cài/gỡ và không khóa hệ thống; trạng thái có thể đổi sau đó. [Tài liệu apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Dừng nếu giao dịch đề nghị gỡ SSH, desktop, gói mạng, cơ sở dữ liệu, metapackage kernel hoặc nhiều gói không liên quan. Với kernel, đối chiếu `uname -r` và phương án boot dự phòng, không dùng mẫu ký tự đại diện để gỡ “mọi kernel cũ”.

Nếu xác nhận gói vẫn cần được dùng trực tiếp nhưng đang bị đánh dấu tự động, có thể chủ động đổi nó sang manual bằng `sudo apt-mark manual TEN_GOI`, với `TEN_GOI` là tên đã kiểm tra. Thao tác này thay đổi dấu quản lý phụ thuộc, không bổ sung nguồn vá lỗi.

### 6.2. Áp dụng nhỏ và kiểm tra lại

Chỉ bỏ `-s` khi đã xem giao dịch gần thời điểm thực hiện, có sao lưu và chấp nhận tác động. Không thêm `-y` vào quy trình hậu nâng cấp cần xem xét tương tác.

Ưu tiên gỡ gói cụ thể trước; chạy lại mô phỏng autoremove sau đó, vì tập phụ thuộc thừa có thể đã đổi. Không mặc định dùng purge: purge còn xóa cấu hình do gói quản lý, trong khi remove và purge đều có thể chạy kịch bản bảo trì. Cần hiểu quy trình dữ liệu của ứng dụng, không dựa vào giả định “gỡ gói thì dữ liệu chắc chắn nguyên vẹn”.

Nếu cần chuyển từ bản vendor cao hơn sang bản Ubuntu thấp hơn, lập một giao dịch hạ phiên bản có chủ đích trên lab. Không dùng `--allow-downgrades`, ép ghi đè tệp hay pin ưu tiên cao hàng loạt để làm biến mất thông báo. Dữ liệu đã được ứng dụng mới nâng định dạng có thể không đọc được bằng ứng dụng cũ.

## 7. Ví dụ tập trung: giữ kho tắt khi chưa có hỗ trợ

### Đề bài

Đây là dữ liệu mô phỏng để phân tích, **không thêm kho hoặc tải gói theo tên ví dụ**.

Một VM đã nâng cấp từ Ubuntu 22.04 LTS lên 24.04 LTS và khởi động lại thành công:

- `VERSION_CODENAME=noble`, kiến trúc `amd64`.
- Kho Ubuntu cho bản đích tải chỉ mục thành công.
- Tệp `vendor-monitor.sources` chứa stanza ở mục 4, suite `jammy`, `Enabled: no`.
- Gói giả định `vendor-monitor` vẫn đang cài; người vận hành dùng nó trong một script theo lịch.
- Tài liệu vendor trong tình huống chỉ xác nhận hỗ trợ `jammy`, chưa xác nhận `noble`.
- Không có gói thay thế cùng tên trong các kho đang bật.

Kết quả rút gọn giả định:

```text
$ apt list --installed '~o'
vendor-monitor/now 2.4-1 amd64 [installed,local]

$ apt-cache policy vendor-monitor
vendor-monitor:
  Installed: 2.4-1
  Candidate: 2.4-1
  Version table:
 *** 2.4-1 100
        100 /var/lib/dpkg/status
```

Hãy xác định:

1. Gói còn được cài hay đã bị gỡ?
2. Có bằng chứng về một kho đang cung cấp phiên bản này không?
3. Có nên sửa suite thành `noble` và bật lại ngay?
4. Cần thu thập gì trước khi chọn giữ tạm, chuyển ứng dụng hoặc gỡ?

### Tự đối chiếu

1. Gói còn cài. `[installed,local]` và bản ghi dpkg không phải thông báo gỡ gói.
2. Chưa có bằng chứng về nguồn tải trong bảng trên. `Candidate` bằng `Installed` ở đây không giải quyết khoảng trống cập nhật.
3. Không. Giữ nguồn tắt; không tự sáng tạo suite mà vendor chưa hỗ trợ, cũng không bật lại kho `jammy` trên máy `noble` để thử vận may.
4. Xác định script nào gọi chương trình, dữ liệu/cấu hình ở đâu, cách kiểm thử và khôi phục, nhu cầu bản vá, cùng phương án được vendor hỗ trợ. Ghi người phụ trách và hạn quyết định. Nếu quyết định gỡ sau di chuyển, mô phỏng đúng `vendor-monitor` trước và kiểm tra script đã chuyển thành công.

Kết luận đúng không nhất thiết là “xóa sạch danh sách obsolete”. Trong tình huống này, kết luận có trách nhiệm là **nhận diện khoảng trống cập nhật và chọn phương án xử lý có bằng chứng**.

Trên VM lab của bạn, có thể thực hiện riêng các bước chỉ đọc ở mục 3 và 5. Nếu danh sách obsolete rỗng, ghi nhận điều đó; không cần tạo gói lỗi để hoàn thành bài.

## 8. Những lỗi dễ mắc

| Dấu hiệu | Không nên làm | Hướng kiểm tra |
|---|---|---|
| Kho trả 404 hoặc không có Release file | Thử lần lượt nhiều codename | Đối chiếu URI/suite và danh sách bản được vendor hỗ trợ |
| `NO_PUBKEY`, khóa hết hạn hoặc chữ ký không hợp lệ | Tải khóa bất kỳ chỉ để hết báo lỗi | Kiểm tra nguồn phân phối khóa, fingerprint, ngày giờ hệ thống và cấu hình Signed-By |
| Cùng nguồn xuất hiện nhiều lần hoặc xung đột Signed-By | Xóa ngẫu nhiên một dòng | So sánh toàn bộ khai báo hoạt động của đúng nguồn, hợp nhất có sao lưu |
| Nhiều gói bỗng hiện local/obsolete | Gỡ toàn bộ | Xác nhận chỉ mục và các kho cần thiết, đặc biệt sau khi nguồn bị tắt |
| Gói không cập nhật dù kho đã bật | Ép full-upgrade ngay | Xem policy, hold, pinning và phụ thuộc; không phải mọi trường hợp giữ lại đều là gói lỗi thời |
| Autoremove đề nghị gỡ phần mềm cần dùng | Chấp nhận để “dọn cho sạch” | Kiểm tra dấu auto/manual, metapackage và nhu cầu thực tế |
| Ứng dụng chạy nhưng mất chức năng | Chỉ kiểm tra process còn sống | Thử quy trình thật, plugin, truy cập dữ liệu, log và tác vụ theo lịch |

`apt clean` chỉ dọn bộ nhớ đệm gói tải về; nó không phục hồi kho hay tạo nguồn vá lỗi. Tương tự, không nên dùng sửa phụ thuộc tự động như một cách thay thế việc xác định đúng nguyên nhân.

## 9. Điều kiện kết thúc xử lý

Không lấy số gói đã gỡ làm thước đo thành công. Hoàn tất một đợt xử lý khi:

- Hệ thống nhận đúng bản Ubuntu đích; chỉ mục từ các nguồn chủ động dùng tải thành công, không có cảnh báo phải dùng dữ liệu cũ.
- Mỗi nguồn bên ngoài có một quyết định rõ: bật lại đúng cấu hình, tiếp tục tắt có lý do, hoặc loại bỏ sau khi không còn nhu cầu.
- Các gói còn giữ có đường cập nhật phù hợp, hoặc có ngoại lệ rủi ro được ghi nhận cùng hạn xử lý.
- `dpkg --audit` không còn báo gói cài dở; giao dịch mô phỏng mới nhất không đề nghị thay đổi ngoài dự kiến.
- Đã kiểm thử chức năng ứng dụng, dịch vụ, kết nối quản trị và tác vụ định kỳ chịu ảnh hưởng.
- Đã ghi tệp nguồn sửa, gói/phiên bản thay đổi, kết quả thử và phương án khôi phục.

**Nguyên tắc chốt:** khôi phục nguồn theo bằng chứng hỗ trợ; dọn gói theo nhu cầu và tác động, không theo cảm giác “mọi thứ cũ đều phải xóa”.

