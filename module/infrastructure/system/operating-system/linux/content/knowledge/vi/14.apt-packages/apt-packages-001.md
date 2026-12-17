# Mối quan hệ giữa DEB, dpkg, APT và kho phần mềm

## 1. Mục tiêu và bối cảnh

Trong chương Gói APT của module OPERATING_SYSTEM_LINUX, bài này xây dựng nền tảng để cài đặt, quản trị và chẩn đoán phần mềm trên Ubuntu. Trước khi học các tùy chọn nâng cấp, gỡ bỏ hoặc sửa lỗi dependency, cần xác định đang làm việc với tệp gói, cơ sở dữ liệu cài đặt, bộ giải quyết phụ thuộc hay nguồn cung cấp phần mềm.

Sau bài học, bạn có thể:

- Phân biệt định dạng DEB, dpkg, APT và repository.
- Giải thích đường đi từ metadata trong kho tới một gói được cấu hình trên máy.
- Chọn công cụ để hỏi “có thể cài gì”, “đã cài gì” và “tệp DEB này chứa gì”.
- Đọc thông tin package, version, architecture, dependency và candidate.
- Phân biệt cập nhật chỉ mục, tải gói, mô phỏng và cài đặt thực sự.
- Nhận biết giới hạn của chữ ký kho, của cài DEB cục bộ và của việc chỉ giải nén gói.

Môi trường thực hành là máy ảo Ubuntu có APT/dpkg, một tài khoản thường và quyền sudo cho bước cập nhật chỉ mục hoặc cài tùy chọn. Dùng Bash. Không cần thay nguồn phần mềm, thêm PPA, tắt xác thực hoặc nâng cấp bản Ubuntu để hoàn thành bài.

Các dòng kết quả trong phần giải thích là minh họa. Phiên bản, kiến trúc, mirror và kế hoạch thực tế phải đọc trên máy của bạn.

## 2. Bốn thành phần giải quyết bốn nhóm việc

| Thành phần | Bản chất | Trả lời câu hỏi điển hình |
| --- | --- | --- |
| DEB, tệp .deb | Định dạng gói nhị phân chứa payload và thông tin điều khiển | Gói này có tên gì, phiên bản nào, chứa những tệp nào? |
| dpkg và công cụ liên quan | Quản lý gói ở mức máy cục bộ và cơ sở dữ liệu trạng thái | Gói đã được unpack/configure chưa, tệp nào thuộc gói nào? |
| APT | Bộ công cụ và thư viện làm việc với metadata, lựa chọn phiên bản và giải dependency | Nên cài phiên bản nào, cần thêm/bớt gói gì, tải từ đâu? |
| Kho phần mềm, repository | Nguồn xuất bản gói cùng metadata để máy khách tra cứu và xác thực | Những gói và phiên bản nào được nguồn này cung cấp? |

APT thường dùng dpkg để thực thi các bước cài đặt ở máy cục bộ. dpkg hiểu định dạng DEB và trạng thái gói, nhưng không tự tìm rồi tải toàn bộ dependency từ các kho như APT.

Quan hệ tổng quát:

```text
Kho phần mềm
  ├─ metadata mô tả các gói và phiên bản
  └─ các tệp .deb
          │
          │ APT lấy metadata, chọn kế hoạch và tải gói
          ▼
Các tệp .deb cần cho kế hoạch
          │
          │ dpkg unpack, configure, xử lý script/trigger
          ▼
Tệp trên hệ thống + trạng thái trong cơ sở dữ liệu dpkg
```

Đây là mô hình khái niệm, không phải mọi lệnh APT đều đi qua toàn bộ mũi tên. Lệnh tra cứu hoặc mô phỏng không cài gói; lệnh update chỉ làm mới thông tin nguồn.

Ubuntu khuyến nghị dùng APT cho việc cài và quản lý gói thông thường, với dpkg là lớp bên dưới để quản lý gói cục bộ. Xem [hướng dẫn quản lý gói của Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/).

## 3. DEB là một gói, không chỉ một tệp thực thi

### 3.1. Bên trong có dữ liệu và chỉ dẫn quản lý

Một tệp .deb có thể chứa chương trình, thư viện, tài liệu, file cấu hình hoặc định nghĩa dịch vụ. Nó cũng chứa metadata để hệ quản lý gói biết cách xử lý nội dung đó.

Cấu trúc khái quát của định dạng hiện hành:

```text
package.deb
├─ debian-binary       phiên bản định dạng
├─ control.tar.*       metadata, script và thông tin điều khiển
└─ data.tar.*          cây tệp sẽ được triển khai
```

Lớp ngoài dùng định dạng ar; phần control/data là tar với kiểu nén được hỗ trợ. Không mặc định mọi DEB đều dùng cùng một hậu tố nén hoặc chỉ có đúng ba member. Cấu trúc chuẩn được mô tả trong [deb(5)](https://manpages.debian.org/bookworm/dpkg-dev/deb.5.en.html).

Một vài trường cần đọc:

| Trường | Ý nghĩa |
| --- | --- |
| Package | Tên gói dùng trong dependency và lệnh quản lý |
| Version | Phiên bản theo quy tắc Debian |
| Architecture | Kiến trúc đích hoặc all nếu nội dung độc lập kiến trúc |
| Depends | Các điều kiện phụ thuộc cần được đáp ứng |
| Pre-Depends | Điều kiện phụ thuộc có yêu cầu thứ tự chặt hơn |
| Recommends | Các gói được khuyến nghị; có thể ảnh hưởng kế hoạch mặc định |
| Description | Mô tả gói |

Tên tệp thường theo mẫu package_version_arch.deb nhưng không phải nguồn sự thật duy nhất. Người ta có thể đổi tên file. Hãy đọc control metadata để xác định tên, phiên bản và architecture.

“Gói nhị phân” ở đây phân biệt với source package. Một DEB vẫn có thể chứa script, tài liệu hoặc dữ liệu chứ không bắt buộc toàn bộ payload là mã máy.

### 3.2. Một sản phẩm có thể trải trên nhiều gói

Ứng dụng có thể được chia thành gói chương trình, thư viện, dữ liệu, tài liệu, plugin và gói phát triển. Vì vậy, cài một tên gói có thể cần nhiều DEB.

Ngược lại, một metapackage có thể có rất ít payload và chủ yếu khai báo dependency. Transitional package có thể dẫn người dùng từ tên cũ sang tên mới. Không suy kích thước hay cấu trúc ứng dụng chỉ từ tên gói chính.

Một tệp DEB cũng không đồng nghĩa một dịch vụ systemd. Nhiều gói không có daemon; gói có daemon có thể khởi động hoặc thay đổi dịch vụ qua quy trình cài đặt.

### 3.3. Kiểm tra DEB không đồng nghĩa cài DEB

Với một tệp đã có và đã xác định đường dẫn:

```bash
dpkg-deb --info ./goi-da-xac-dinh.deb
dpkg-deb --field ./goi-da-xac-dinh.deb Package Version Architecture Depends
dpkg-deb --contents ./goi-da-xac-dinh.deb
```

Tên file trên là chỗ giữ chỗ. Các lệnh đọc thông tin archive, không đưa gói vào trạng thái installed. Không cần sudo cho tệp bạn có quyền đọc.

dpkg-deb --extract chỉ trích payload ra thư mục chỉ định. Nó không làm đầy đủ công việc cài đặt, không cập nhật cơ sở dữ liệu dpkg và không chạy quy trình configure như khi cài. Không giải nén thẳng vào / để thay cho cài gói. Các thao tác archive được mô tả trong [dpkg-deb(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-deb.1.en.html).

## 4. dpkg quản lý trạng thái cài đặt cục bộ

### 4.1. Từ unpack tới configure

Khi cài một gói, quá trình không chỉ là chép tệp. Có các bước kiểm tra, unpack, cấu hình, chạy maintainer script và xử lý trigger tùy gói.

```text
chưa cài
   → unpacked
   → configured/installed

Nếu có lỗi giữa chừng:
   → có thể còn unpacked, half-configured hoặc trạng thái cần xử lý
```

Maintainer script có thể làm các việc như tạo tài khoản hệ thống, cập nhật cache hoặc yêu cầu thao tác với dịch vụ. Khi cài ở mức hệ thống, các bước này có thể chạy với quyền quản trị.

Do đó, một lần cài lỗi không bảo đảm máy trở về nguyên trạng tự động. Cần đọc trạng thái và log; không coi đây là giao dịch có rollback toàn bộ mọi tác động.

Các trạng thái cài đặt được mô tả trong [dpkg(1)](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

### 4.2. Hỏi cơ sở dữ liệu dpkg

Ví dụ với bash đã có trên môi trường thực hành:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' bash
dpkg -s bash
dpkg -L bash
dpkg -S /bin/bash
```

Trên hệ thống có usr-merge hoặc đường dẫn/alternative đặc biệt, phép tra cứu theo một đường dẫn tương đương có thể cần điều chỉnh theo dữ liệu package. Đừng kết luận ngay tệp “không do gói nào quản lý” chỉ từ một alias đường dẫn.

| Lệnh | Nguồn thông tin chính |
| --- | --- |
| dpkg-query -W, dpkg -s | Bản ghi trạng thái gói trong cơ sở dữ liệu cục bộ |
| dpkg -L | Danh sách tệp gói được cơ sở dữ liệu ghi nhận |
| dpkg -S | Tra cứu chủ sở hữu đường dẫn theo cơ sở dữ liệu gói |
| dpkg-deb --contents | Cây payload trong một tệp DEB cụ thể |

dpkg -L hoặc -S không liệt kê đầy đủ mọi dữ liệu sinh ra sau này, mọi tệp do maintainer script tạo hoặc dữ liệu người dùng. Chúng cũng không chứng minh tệp đang có trên đĩa chưa từng bị sửa.

Dấu nháy đơn quanh mẫu -f giữ nguyên các biểu thức ${...} cho dpkg-query, tránh để shell diễn giải chúng. Các truy vấn và định dạng trạng thái có trong [dpkg-query(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

### 4.3. Đọc ký hiệu trạng thái

Trong kết quả dpkg -l, các cột đầu thể hiện lựa chọn mong muốn, trạng thái hiện tại và cờ lỗi. Một vài ví dụ:

| Ký hiệu thường thấy | Cách đọc |
| --- | --- |
| ii | Được chọn cài và hiện đã installed |
| iU | Được chọn cài nhưng mới unpacked |
| rc | Được chọn gỡ; còn trạng thái config-files |
| Cờ R ở cột lỗi | Cần chú ý tình trạng yêu cầu cài lại |

Không dùng việc tên gói xuất hiện trong dpkg -l để kết luận nó đang hoạt động đầy đủ. rc không tương đương ii, còn installed cũng không thay phép kiểm tra nghiệp vụ của ứng dụng.

Các tệp quản trị dưới /var/lib/dpkg là dữ liệu do công cụ quản lý. Không sửa tay bản ghi hoặc xóa lock để ép một kế hoạch đi tiếp khi chưa biết tiến trình nào đang chạy.

## 5. APT lập kế hoạch trên metadata và trạng thái máy

### 5.1. APT là họ công cụ

Trong thực hành tương tác, bạn thường dùng apt. apt-get và apt-cache là các công cụ chuyên biệt trong cùng hệ APT:

| Công cụ | Công dụng điển hình |
| --- | --- |
| apt | Giao diện tương tác: tìm, xem, cập nhật chỉ mục, cài/gỡ |
| apt-get | Thao tác quản lý gói, thường phù hợp hơn cho script |
| apt-cache | Tra cứu metadata và chính sách lựa chọn |
| dpkg | Thực hiện/quản lý gói ở mức máy cục bộ |
| dpkg-deb | Đọc, tạo hoặc trích archive DEB |

Không phân tích output hiển thị tương tác của apt như một API ổn định cho automation. Khi viết script thực sự, chọn công cụ, mã trả về và định dạng phù hợp. Phạm vi của apt được mô tả trong [apt(8)](https://manpages.debian.org/bookworm/apt/apt.8.en.html).

### 5.2. Bộ giải quyết phụ thuộc cần cả kho lẫn trạng thái cài

Giả sử dữ liệu giả định:

```text
viewer 2.0 phụ thuộc libdemo >= 2.0
máy hiện có libdemo 1.5
kho được cấu hình có libdemo 2.1
```

APT có thể lập kế hoạch cài viewer và nâng libdemo lên phiên bản đáp ứng, nếu không có ràng buộc khác cản trở. Nếu một gói khác xung đột hoặc không có libdemo phù hợp, kế hoạch có thể không giải được như mong muốn.

APT cần kết hợp:

- Metadata các phiên bản đang biết từ nguồn đã cấu hình.
- Trạng thái gói cục bộ do dpkg ghi nhận.
- Architecture, điều kiện version, dependency và conflict.
- Chính sách ưu tiên, gói được giữ và các ràng buộc liên quan.

Một dependency có thể có lựa chọn thay thế hoặc dùng tên virtual package do gói khác cung cấp. Không hiểu mọi dòng Depends là “tải đúng một file có cùng chuỗi tên”.

### 5.3. Candidate không đồng nghĩa mới nhất trên Internet

Dùng:

```bash
apt-cache policy bash
```

Cần tách:

- Installed: phiên bản cơ sở dữ liệu máy đang ghi nhận.
- Candidate: phiên bản APT đang chọn làm ứng viên theo dữ liệu và chính sách hiện tại.
- Version table: các phiên bản/nguồn và mức ưu tiên liên quan.

Candidate có thể bằng installed, mới hơn hoặc không có ứng viên cài phù hợp. Nó không phải phép tra cứu mọi trang tải phần mềm trên Internet.

Chính sách ưu tiên và pinning ảnh hưởng việc chọn version; không phải lúc nào chuỗi version có vẻ lớn nhất cũng được chọn. Không đổi pin để “lấy bản mới” khi chưa hiểu tác động tới toàn bộ dependency. Tham khảo [apt_preferences(5)](https://manpages.debian.org/bookworm/apt/apt_preferences.5.en.html).

Phiên bản Debian có quy tắc so sánh riêng, có thể gồm epoch, upstream version và revision đóng gói. Đừng dùng so sánh chuỗi thông thường hoặc giả định mọi version là semantic version.

## 6. Kho phần mềm có metadata, không chỉ các DEB

### 6.1. Metadata giúp máy khách tìm đúng gói

Một kho APT cung cấp các chỉ mục mô tả gói: tên, version, architecture, dependency, đường dẫn tải, kích thước và hash. Nhờ đó APT biết có gì trước khi tải toàn bộ payload.

```text
Cấu hình nguồn trên máy
       │
       ▼
Release/InRelease và các chỉ mục của nguồn
       │
       ▼
Bản sao metadata cục bộ mà APT tra cứu
       │
       ▼
Chọn phiên bản và kế hoạch
       │
       ▼
Tải các DEB cần thiết
```

Một thư mục có vài tệp .deb chưa tự trở thành kho APT được xuất bản đúng cách. Ngược lại, một mirror có thể cung cấp cùng nội dung logic của kho ở một địa chỉ khác; vẫn phải đúng suite, architecture và metadata hợp lệ.

### 6.2. Các thành phần của một nguồn Ubuntu

| Khái niệm | Ví dụ và ý nghĩa |
| --- | --- |
| URI | Địa chỉ archive hoặc mirror |
| Suite/pocket | Ví dụ noble, noble-updates, noble-security |
| Component | main, restricted, universe, multiverse |
| Architecture | Ví dụ amd64, arm64 hoặc gói all |
| Kiểu nguồn | deb cho gói nhị phân; deb-src cho metadata source package |
| Signed-By | Giới hạn key dùng xác thực nguồn theo cấu hình |

noble là ví dụ codename của Ubuntu 24.04 LTS. Không thay codename trên máy bằng giá trị ví dụ chỉ để tìm thấy một gói. Các pocket -updates hoặc -security không phải yêu cầu nâng sang bản Ubuntu kế tiếp.

Component là cách tổ chức danh mục và chính sách liên quan, không phải bằng chứng một package phù hợp cho mọi máy. Trước khi triển khai cần xét hỗ trợ của bản Ubuntu, nguồn cung cấp và nhu cầu cụ thể.

### 6.3. Hai kiểu tệp cấu hình thường gặp

APT hỗ trợ định dạng một dòng trong .list và dạng stanza deb822 trong .sources. Một stanza minh họa, không phải cấu hình đầy đủ để thay nguồn đang dùng:

```text
Types: deb
URIs: http://archive.ubuntu.com/ubuntu
Suites: noble noble-updates
Components: main universe
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Ví dụ cố ý chỉ giúp nhận diện các field. Nó chưa mô tả đầy đủ mọi nguồn của một máy, không áp dụng nguyên xi cho mọi architecture và không thay thế nguồn security hiện có.

Trên các cài đặt Ubuntu mới theo mặc định từ 24.04, thường gặp /etc/apt/sources.list.d/ubuntu.sources. Máy cũ hoặc đã tùy biến có thể dùng /etc/apt/sources.list và các file .list khác. Phải xem cấu hình thực tế thay vì khẳng định một đường dẫn duy nhất luôn tồn tại.

Định dạng và ý nghĩa field được mô tả trong [sources.list(5)](https://manpages.debian.org/bookworm/apt/sources.list.5.en.html). Bài này không yêu cầu thêm, xóa hoặc sửa nguồn.

## 7. Xác thực kho và giới hạn tin cậy

Trong luồng mặc định của kho đã cấu hình đúng, APT kiểm tra chữ ký của metadata Release, được cung cấp dưới dạng InRelease hoặc Release kèm chữ ký rời. Các hash trong metadata liên kết tới chỉ mục và tiếp tới các tệp gói.

```text
Key được tin cho nguồn
       ↓ xác thực
Metadata Release có chữ ký
       ↓ hash
Chỉ mục Packages
       ↓ hash
Tệp DEB tải về
```

Cơ chế này không đồng nghĩa APT đang kiểm một chữ ký riêng bên trong từng DEB. Nó cũng không chứng minh phần mềm không có lỗi hoặc không có hành vi nguy hiểm. Xem chuỗi tin cậy tại [apt-secure(8)](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

HTTPS bảo vệ kết nối; xác thực archive bằng chữ ký giải quyết một lớp khác. Không coi việc URL dùng HTTPS là lý do bỏ kiểm tra chữ ký.

Với DEB tải thủ công từ một trang bất kỳ, dùng apt install ./file.deb không tự đưa chính file đó vào chuỗi xác thực của kho Ubuntu. Cần có căn cứ tin nguồn của file và tính phù hợp với máy trước khi cài. Các dependency tải từ kho vẫn được xử lý theo cơ chế của những kho đó.

Nếu gặp lỗi chữ ký, thiếu Release hoặc hash không khớp, dừng để xác định nguyên nhân: nguồn sai, khóa, thời gian hệ thống, proxy hay mirror. Không tắt xác thực để đổi một lỗi có thể quan sát thành một lần cài không còn căn cứ tin cậy.

## 8. Bốn loại thao tác thường bị nhầm

| Thao tác | Chỉ mục APT có thể đổi? | Tải DEB? | Cài/configure gói? |
| --- | --- | --- | --- |
| apt update | Có | Không phải mục đích của lệnh | Không |
| apt-cache policy/show | Tra cứu metadata đang có | Không | Không |
| apt download hoặc apt-get download | Dùng metadata đang có | Có | Không |
| apt-get --simulate install | Dùng dữ liệu để tính kế hoạch | Không cài payload | Không thực thi kế hoạch |
| apt install | Dùng dữ liệu để lập kế hoạch | Khi cần | Có, theo kế hoạch được chấp nhận |

update không có nghĩa upgrade. Một máy có thể vừa update chỉ mục thành công nhưng phiên bản đang installed vẫn hoàn toàn giữ nguyên.

Thông tin tra cứu có thể dùng được khi offline vì lấy từ bản sao metadata cục bộ; nó cũng có thể đã cũ. apt-cache không hỏi trực tiếp mọi repository ở mỗi lần gọi. Hành vi cache được mô tả trong [apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Sau update, phải đọc lỗi và cảnh báo cho từng nguồn. Không chỉ nhìn dòng cuối rồi cho rằng mọi chỉ mục đã được làm mới đầy đủ. Tải metadata không thay phiên bản cài, nhưng metadata cũ hoặc cập nhật dở có thể khiến kế hoạch khác mong đợi.

## 9. Cài theo tên, cài DEB cục bộ và dùng dpkg trực tiếp

Ba yêu cầu có ý nghĩa khác nhau:

```text
apt install ten-goi
    → chọn gói theo tên từ dữ liệu và chính sách APT

apt install ./tep-cu-the.deb
    → đưa archive cục bộ vào yêu cầu, giải dependency nếu có thể

dpkg -i ./tep-cu-the.deb
    → yêu cầu dpkg xử lý archive cục bộ; không tự tải dependency từ kho
```

Đây là mô tả cú pháp, chưa phải lệnh thực hành để chạy nguyên văn. Dấu ./ hoặc một đường dẫn rõ giúp phân biệt file cục bộ với tên package.

dpkg vẫn kiểm các điều kiện gói; “không tự tải dependency” không có nghĩa dpkg bỏ qua mọi phụ thuộc. Nếu điều kiện chưa đủ, gói có thể còn trạng thái chưa cấu hình hoặc thao tác thất bại. Ngược lại, nếu máy đã đáp ứng hết, một lần dpkg -i có thể thành công.

APT không tạo được một dependency không tồn tại ở nguồn khả dụng. Nó cũng không làm DEB dành cho bản phân phối khác trở nên tương thích. Cùng hậu tố .deb không bảo đảm gói Debian bất kỳ chạy đúng trên Ubuntu hay ngược lại.

Trong vận hành thông thường, ưu tiên APT để được nhìn kế hoạch dependency. Dùng dpkg-query/dpkg-deb cho câu hỏi ở đúng lớp, và chỉ dùng thay đổi cấp thấp khi có mục đích cụ thể.


## 10. Thực hành quan sát đường đi của một gói

### 10.1. Chuẩn bị và nguyên tắc

Phần chính của bài thực hành chỉ cập nhật chỉ mục, đọc thông tin, tải một DEB và mô phỏng. Nó không cài hoặc gỡ ứng dụng. Phần cài hello là nhánh tùy chọn riêng.

Dùng máy ảo Ubuntu có nguồn Ubuntu phù hợp với bản cài, mạng hoạt động và còn dung lượng. Không thêm kho ngoài chỉ để làm bài. Gói mẫu là GNU hello, một tiện ích dòng lệnh nhỏ; nếu nguồn hiện tại không cung cấp nó, đọc nguyên nhân thay vì sửa nguồn tùy tiện.

Các lệnh là hướng dẫn thực hành, không phải báo cáo rằng đã được chạy trên một Ubuntu cụ thể khi biên soạn bài.

Đọc môi trường và trạng thái ban đầu:

```bash
cat /etc/os-release
dpkg --print-architecture
dpkg --print-foreign-architectures

dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${db:Status-Abbrev}\n' hello

apt-cache policy hello
```

Không có foreign architecture là một kết quả bình thường. Nếu dpkg-query báo không tìm thấy hello, đó là dữ kiện “không có bản ghi phù hợp”, không phải lỗi cần cài ngay để che đi.

Ghi lại ba việc:

1. Hello đã có trên máy chưa, trạng thái gì và phiên bản nào?
2. APT đang có candidate nào từ metadata hiện tại?
3. Candidate thuộc nguồn và bản Ubuntu nào?

Có thể lưu trạng thái hello vào biến của phiên Bash để đối chiếu trong phần chính:

```bash
lab_before=$(dpkg-query -W \
    -f='${db:Status-Status}|${Version}\n' hello 2>/dev/null)

printf 'dpkg trước: %s\n' "${lab_before:-<không có bản ghi>}"
```

Biến này chỉ phục vụ so sánh trong phiên, không thay cho bản sao lưu hay hồ sơ vận hành. Nếu trạng thái là unpacked/half-configured hoặc đang có một giao dịch cài đặt khác, giải quyết và hiểu tình trạng máy trước khi thử cài tùy chọn.

### 10.2. Làm mới chỉ mục, không nâng gói

```bash
sudo apt update
```

Đọc toàn bộ thông báo kết thúc, đặc biệt lỗi tải, chữ ký và chỉ mục bị giữ lại. Nếu có nguồn lỗi, dừng để xác định việc tra cứu sau đó có đang dùng metadata cũ hay không. Không dùng tùy chọn bỏ xác thực để tiếp tục bài.

Sau khi chỉ mục đã được làm mới phù hợp:

```bash
LC_ALL=C apt-cache policy hello
apt-cache show hello
apt-cache depends hello
```

Cần nhận diện tên, version, architecture và dependency. apt-cache show có thể hiển thị nhiều bản ghi; không đọc lướt một version bất kỳ rồi coi đó chắc chắn là candidate.

Để lấy candidate cho một lần tải cụ thể trong bài:

```bash
lab_candidate=$(LC_ALL=C apt-cache policy hello |
    awk '/^[[:space:]]*Candidate:/ {print $2; exit}')

printf 'Candidate dùng trong bài: %s\n' "$lab_candidate"
```

Chỉ tiếp tục nếu biến có một version thực, không rỗng và không phải (none). Đối chiếu lại bằng policy và nguồn trước đó. Việc dùng LC_ALL=C ở đây làm nhãn Candidate nhất quán cho ví dụ trích giá trị; không phải hướng dẫn biến output hiển thị thành một API tổng quát.

Nếu không có candidate, kiểm tra tên gói, suite, component, architecture và kết quả update. Không thay codename sang một bản Ubuntu khác để làm candidate xuất hiện.

### 10.3. Tạo thư mục mới và tải DEB

Dùng tài khoản thường, không sudo, cho bước tải vào home:

```bash
lab_dir=$(mktemp -d "$HOME/lab-apt-relations.XXXXXX") &&
cd -- "$lab_dir" &&
apt-get download "hello=$lab_candidate"
```

Dấu && chỉ cho bước sau chạy nếu bước trước thành công. Nếu có lỗi, dừng khối thực hành để đọc lỗi; không tiếp tục giả định đã có file.

Thư mục do mktemp tạo mới giúp tránh ghi đè một DEB đã có. Lệnh download tải gói được chỉ định vào thư mục hiện tại, không cài gói và không tự tải toàn bộ chuỗi dependency như một yêu cầu install.

```bash
printf 'Thư mục bài: %s\n' "$PWD"
ls -lh -- ./*.deb
```

Tên file thực tế phụ thuộc version và architecture. Không sao chép một tên cố định từ bài vào lần chạy sau.

### 10.4. Đọc archive, không chạy script cài

Trong chính thư mục mới vừa tải, kiểm tra có đúng một tệp hello:

```bash
lab_files=(./hello_*.deb)

if [ "${#lab_files[@]}" -eq 1 ] && [ -f "${lab_files[0]}" ]; then
    lab_deb="${lab_files[0]}"
    printf 'DEB đang đọc: %s\n' "$lab_deb"

    dpkg-deb --info "$lab_deb"
    dpkg-deb --field "$lab_deb" Package Version Architecture Depends
    dpkg-deb --contents "$lab_deb"
else
    printf 'STOP: chưa có đúng một DEB hello trong thư mục mới.\n' >&2
fi
```

Chỉ dùng biến lab_deb ở phần sau nếu nhánh đọc file đã thành công. Nếu có nhiều file do bạn tự tải thêm, xác định lại chính xác file đang phân tích trước khi chạy tiếp.

Đối chiếu:

- Package trong control phải là hello, không chỉ suy từ tên file.
- Version phải là version yêu cầu tải.
- Architecture phải phù hợp với gói đã chọn; all mang ý nghĩa khác một kiến trúc CPU cụ thể.
- Payload cho biết các tệp archive mang theo; nó không phải danh sách đầy đủ mọi tệp có thể sinh sau configure.

Các lệnh này đọc archive. Chúng không chạy postinst và không đưa hello vào installed.

### 10.5. Mô phỏng kế hoạch

```bash
apt-get --simulate install "hello=$lab_candidate"
```

Nếu biến lab_deb đã xác nhận hợp lệ, có thể so sánh với yêu cầu xuất phát từ archive:

```bash
apt-get --simulate install "$lab_deb"
```

Cần đọc:

- Có gói nào sẽ được thêm?
- Có version nào sẽ nâng hoặc đổi?
- Có gói nào sẽ bị gỡ?
- Có dependency nào không giải được?
- Nếu hello đã ở đúng version, có thể kế hoạch không cần thay đổi gì?

Mô phỏng không cài gói, không chạy maintainer script và không chứng minh ứng dụng chắc chắn hoạt động. Kế hoạch còn phụ thuộc trạng thái và metadata ở thời điểm tính; giao dịch khác có thể làm nó thay đổi trước lần cài thật.

Chạy mô phỏng không đặc quyền có thể có cảnh báo nếu không đọc được một phần cấu hình. Không xem kết quả thiếu cấu hình là bản dự báo hoàn hảo cho lần cài bằng root. Các tùy chọn download và simulate được mô tả trong [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 10.6. Chứng minh tải và mô phỏng không cài gói

```bash
lab_after=$(dpkg-query -W \
    -f='${db:Status-Status}|${Version}\n' hello 2>/dev/null)

printf 'dpkg trước: %s\n' "${lab_before:-<không có bản ghi>}"
printf 'dpkg sau:   %s\n' "${lab_after:-<không có bản ghi>}"
```

Trong phòng thực hành không có giao dịch khác, trạng thái/version hello phải giữ nguyên sau update, download, đọc archive và simulate. Tệp .deb đã xuất hiện trên đĩa nhưng điều đó không tương đương installed.

Nếu hai giá trị khác, kiểm tra hoạt động cài đặt song song và log. Không suy ngay “download đã cài phần mềm” chỉ vì một thay đổi xảy ra cùng khoảng thời gian.

Bảng kết quả phần chính:

| Quan sát | Lớp đang được hỏi |
| --- | --- |
| Candidate và các nguồn phiên bản | APT cùng metadata kho |
| File .deb mới trong thư mục bài | Artifact đã tải |
| Control/payload của file | Nội dung DEB do dpkg-deb đọc |
| Kế hoạch dependency | Bộ giải quyết của APT |
| Trạng thái hello trước và sau | Cơ sở dữ liệu dpkg |

## 11. Nhánh tùy chọn: đi hết tới cài đặt

### 11.1. Điều kiện để làm

Chỉ làm trên máy ảo thử nghiệm, với hello chưa cài và không có trạng thái tồn đọng từ trước. Nếu gói đã có hoặc bạn không muốn thay đổi máy, bỏ nhánh này; phần chính đã đủ để phân biệt các lớp.

Trước khi cài, xác nhận lại candidate cùng nguồn, xem mô phỏng mới và bảo đảm kế hoạch không gỡ gói hay thay đổi các thành phần hệ thống ngoài ý định. Trong môi trường của bài, một kế hoạch bất ngờ cần được giải thích trước, không chấp nhận bằng -y.

Không thực hiện lệnh upgrade hoặc full-upgrade toàn máy để chuẩn bị cho tiện ích mẫu.

### 11.2. Cài bằng APT và đọc lại bằng dpkg

```bash
sudo apt install "hello=$lab_candidate"
```

Đọc bản kế hoạch mà lệnh thật trình bày. Nếu khác với phạm vi đã dự tính, trả lời không ở bước xác nhận và xác định nguyên nhân.

Sau khi cài thành công:

```bash
dpkg-query -W \
    -f='${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n' hello

dpkg -L hello
dpkg -S /usr/bin/hello
/usr/bin/hello
```

Kỳ vọng dpkg ghi nhận installed, danh sách tệp có chương trình và lệnh chạy in lời chào theo locale của máy. Không bắt buộc câu chữ lời chào giống một bản chụp tiếng Anh.

Từ các quan sát, kể lại chuỗi:

1. Nguồn cung cấp metadata và DEB.
2. APT chọn version cùng các điều kiện cần thỏa.
3. Các DEB cần thiết được lấy về nếu chưa có.
4. dpkg triển khai và cấu hình theo kế hoạch.
5. Cơ sở dữ liệu cục bộ ghi nhận trạng thái mới.
6. Người quản trị kiểm tra chương trình thực tế, không chỉ dựa vào mã trả về của trình cài.

### 11.3. Gỡ riêng thay đổi của bài

Chỉ gỡ nếu chính bài đã cài hello mới, gói chưa có trước và hiện không cần giữ. Đọc kế hoạch trước:

```bash
apt-get --simulate remove hello
```

Nếu kế hoạch chỉ có thay đổi đã hiểu:

```bash
sudo apt remove hello
```

Không dùng purge để xóa cấu hình đã có từ trước; không chạy autoremove toàn máy chỉ để dọn một bài nhập môn. Nếu trước bài hello đã được dùng, giữ nguyên nó và không thực hiện nhánh cài/gỡ.

Sau remove, đọc lại dpkg-query. Tùy dữ liệu quản lý còn lại, có thể có bản ghi config-files hoặc không còn bản ghi; không bắt buộc mọi package đều còn rc.

Giữ thư mục tải trong home để xem lại. Không cần xóa cache APT, sửa cơ sở dữ liệu dpkg hay xóa thư mục hệ thống.

## 12. Ba tình huống để phân loại lỗi

### 12.1. “Tôi vừa update, tại sao ứng dụng chưa đổi version?”

Dữ kiện: apt update tải chỉ mục mới; dpkg-query vẫn báo version cũ.

Giải thích: chỉ mục là thông tin về những gì có thể cài. Nó khác tập gói đã cài. Cần xem policy và một kế hoạch nâng/cài riêng nếu muốn thay phiên bản, đồng thời đánh giá tác động.

Không kết luận update thất bại chỉ vì installed không đổi. Cũng không mặc định phải nâng tất cả ngay khi chỉ mục có version mới.

### 12.2. “Tôi có DEB rồi, vì sao dpkg không cấu hình xong?”

Dữ kiện giả định: app-demo phụ thuộc lib-demo >= 2.0; máy có lib-demo 1.5. Bạn chỉ đưa một DEB app-demo cho dpkg.

Giải thích: archive không chứa sẵn toàn bộ dependency chỉ vì file có thể mở được. dpkg không tự tìm rồi tải lib-demo từ Internet. Tùy bước đang chạy, gói có thể chưa cấu hình xong.

Cần hỏi tiếp: APT có một lib-demo phù hợp ở nguồn đúng không, còn gói nào xung đột không, DEB có dành cho bản Ubuntu này không? Nếu không có tập phiên bản tương thích, ép bỏ kiểm tra không tạo ra thư viện tương thích.

Không cố ý tái tạo tình trạng broken trên máy đang dùng chỉ để quan sát ví dụ. Đây là tình huống phân tích, không phải yêu cầu cài một DEB không tương thích.

### 12.3. “File tải bằng trình duyệt có đuôi .deb, vậy APT sẽ bảo đảm nó đúng?”

Dữ kiện: một trang ngoài cung cấp DEB; người dùng định cài bằng đường dẫn cục bộ.

Giải thích: đuôi file nói về định dạng, không chứng minh nguồn tin cậy hoặc tương thích. APT có thể giải một số dependency nhưng không bảo đảm nhà phát hành đáng tin, script không gây tác động ngoài ý muốn hoặc gói dành cho đúng release.

Cần xác minh nhà phát hành, kênh phân phối, bằng chứng toàn vẹn phù hợp, architecture và bản phân phối được hỗ trợ. Không bổ sung một kho lạ rồi cho nó quyền thay thế hàng loạt package chỉ để giải một dependency của file chưa rõ nguồn.

## 13. Chẩn đoán theo đúng lớp

| Triệu chứng | Lớp nên xem trước | Câu hỏi cần trả lời |
| --- | --- | --- |
| Unable to locate package | Metadata/cấu hình nguồn APT | Tên đúng chưa, chỉ mục có mới và đủ không, component/architecture có cung cấp không? |
| Candidate là (none) | Dữ liệu và chính sách APT | Có phiên bản phù hợp trong nguồn khả dụng không? |
| 404 khi tải một version | Tính nhất quán giữa cache và mirror | Chỉ mục còn trỏ bản đã bị thay, mirror đang đồng bộ hay URI sai? |
| Hash mismatch hoặc lỗi chữ ký | Xác thực và đường phân phối | Metadata/payload có nhất quán, nguồn/key/thời gian/proxy có đúng không? |
| Dependency không giải được | Bộ ràng buộc APT và trạng thái dpkg | Version yêu cầu có tồn tại, có hold/pin/conflict hay trộn release không? |
| DEB sai architecture | Metadata archive và nền tảng máy | Package architecture là gì, máy dùng kiến trúc gói nào? |
| Gói còn unpacked/half-configured | Quy trình dpkg và script của gói | Script/bước nào lỗi đầu tiên, có thiếu điều kiện cấu hình không? |
| Không lấy được lock | Tiến trình quản lý gói đang hoạt động | Có APT/dpkg hoặc cập nhật tự động đang chạy không? |
| Cài xong nhưng ứng dụng lỗi | Môi trường chạy và nghiệp vụ | Cấu hình, service, cổng, quyền hoặc dữ liệu ứng dụng có đúng không? |

Một quy trình tối thiểu:

1. Ghi lệnh đã chạy, thời gian, package và thông báo lỗi đầu tiên.
2. Xem trạng thái cục bộ bằng dpkg-query/dpkg -s.
3. Xem candidate và nguồn bằng apt-cache policy.
4. Nếu có DEB cục bộ, đọc control bằng dpkg-deb.
5. Mô phỏng kế hoạch trước thay đổi lớn hoặc thao tác sửa dependency.
6. Chỉ thực thi khi hiểu tập gói sẽ được thêm, nâng hoặc gỡ.
7. Đọc lại trạng thái và kiểm tra chức năng sau thao tác.

Các log thường hữu ích là /var/log/apt/history.log, /var/log/apt/term.log và /var/log/dpkg.log, nếu hệ thống đang lưu chúng. Chúng trả lời những phần khác nhau của lịch sử/kết quả; không coi một file luôn có mọi chi tiết.

Không xóa lock khi một tiến trình còn giữ nó, không sửa tay /var/lib/dpkg/status và không dùng force để làm biến mất kiểm tra dependency. Các cách đó có thể làm mất dấu nguyên nhân hoặc để hệ thống không nhất quán.

## 14. Những ranh giới cần nhớ khi quản trị Ubuntu

### 14.1. Cùng định dạng không có nghĩa cùng hệ sinh thái

Ubuntu và Debian dùng DEB/dpkg/APT nhưng không phải mọi binary package đều thay thế được cho nhau. Dependency, ABI, patch đóng gói, version thư viện và chính sách release có thể khác.

Trộn kho của hai bản Ubuntu khác nhau cũng không phải cách nâng LTS có kiểm soát. Việc nâng bản phát hành có quy trình riêng, rộng hơn đổi một suite trong file nguồn.

### 14.2. Package không phải mọi phần mềm trên máy

Tệp do bạn tự chép vào /usr/local, dữ liệu trong home, phần mềm Snap hoặc phần mềm được triển khai theo cách khác không tự trở thành bản ghi dpkg.

Vì vậy, dpkg -S không tìm thấy một tệp có thể có nhiều nguyên nhân hợp lệ. Ngược lại, tên ứng dụng trùng giữa hai cơ chế cài cũng không có nghĩa chúng là cùng một instance hoặc cùng một lịch cập nhật.

Một package chuyển tiếp có thể dẫn tới cách phân phối khác; đọc mô tả và kế hoạch thay vì suy rằng mọi ứng dụng cài bằng một tên APT đều có toàn bộ payload trong một DEB duy nhất.

### 14.3. Cài đúng gói chưa đủ để vận hành đúng dịch vụ

dpkg installed cho biết trạng thái quản lý gói đã đi tới bước cài/cấu hình tương ứng. Với daemon, còn cần xem systemd, cấu hình ứng dụng, log và phép kiểm tra readiness.

Ngược lại, một chương trình chạy được từ một thư mục giải nén không chứng minh nó đã được quản lý đúng bởi dpkg. Khi nâng cấp/gỡ, sự thiếu bản ghi và quy trình cấu hình có thể trở thành vấn đề.

## 15. Bài tập tự kiểm tra

### 15.1. Câu hỏi

1. Kho phần mềm và tệp DEB khác nhau ở điểm nào? Một thư mục chứa năm DEB có tự trở thành kho APT đầy đủ không?
2. Muốn biết bash đang được máy ghi nhận ở version nào, nên dùng dpkg-query hay chỉ đọc một DEB vừa tải?
3. Muốn biết một DEB chứa những đường dẫn nào mà chưa cài, dùng công cụ gì?
4. apt update đã thành công. Có thể kết luận các gói installed vừa được nâng không?
5. apt-get download hello có tự cài hello và toàn bộ dependency không?
6. Vì sao dpkg -i có thể báo dependency chưa thỏa, còn APT có thể lập kế hoạch bổ sung gói?
7. Nếu nguồn không có dependency tương thích, APT có bảo đảm cài được DEB của bất kỳ bản phân phối nào không?
8. Candidate có phải luôn là version mới nhất mà nhà phát triển đăng ở mọi nơi trên Internet không?
9. Chuỗi xác thực kho có đồng nghĩa từng DEB phải chứa một chữ ký riêng mà APT mặc định kiểm không?
10. Một tệp DEB có package Architecture=arm64. Máy báo dpkg architecture=amd64. Có nên chỉ đổi tên file thành amd64 rồi cài?
11. dpkg -l thấy rc và tên package. Có đủ để kết luận chương trình vẫn installed đầy đủ không?
12. Gói đã installed nhưng web service không đáp ứng. Cần dừng ở kết luận “APT báo thành công” hay kiểm tra thêm những gì?

### 15.2. Gợi ý đối chiếu

1. DEB là artifact của một gói; kho là nguồn công bố package cùng metadata để tra cứu/phân phối/xác thực. Chỉ có vài DEB trong một thư mục chưa tạo đầy đủ quy trình repository.
2. Dùng cơ sở dữ liệu cục bộ, ví dụ dpkg-query -W. DEB mới tải có thể là version khác và chưa hề được cài.
3. dpkg-deb --contents; dùng --info/--field để đọc control metadata.
4. Không. update làm mới chỉ mục; thay phiên bản installed là thao tác khác.
5. Không. Nó tải archive được yêu cầu vào thư mục hiện tại, không cài và không tự hoàn tất toàn bộ dependency.
6. dpkg xử lý archive/trạng thái cục bộ và kiểm điều kiện; APT dùng metadata nguồn cùng trạng thái máy để giải và lấy các gói cần thiết.
7. Không. Phải tồn tại tập version/architecture/ràng buộc phù hợp; cùng đuôi .deb không đủ.
8. Không. Candidate phụ thuộc nguồn, metadata và chính sách hiện tại của máy.
9. Không. Luồng kho dùng chữ ký metadata Release và chuỗi hash tới chỉ mục/gói, khác kiểm chữ ký riêng trên từng archive.
10. Không. Tên file không đổi metadata hoặc mã máy. Chọn gói đúng nền tảng và chỉ dùng cơ chế đa kiến trúc khi thật sự hiểu yêu cầu.
11. Không. rc thể hiện còn trạng thái cấu hình sau lựa chọn gỡ, khác installed đầy đủ.
12. Kiểm tra service, log, cấu hình, quyền, mạng và readiness/nghiệp vụ. Thành công của quản lý gói không thay kiểm tra ứng dụng.

### 15.3. Bài tập kể lại chuỗi xử lý

Với dữ kiện giả định độc lập:

```text
Máy: app-demo chưa cài; lib-demo 1.0 đã installed.
Metadata: app-demo 2.0 yêu cầu lib-demo >= 2.0.
Kho được cấu hình: app-demo 2.0, lib-demo 2.1.
Giả định: architecture đúng, không có hold/pin/conflict khác.
```

Hãy mô tả từ lúc gõ yêu cầu cài app-demo đến lúc cơ sở dữ liệu dpkg đổi trạng thái. Nêu bước nào thuộc APT, bước nào thuộc dpkg và artifact nào đi qua giữa hai lớp.

Tự đối chiếu: APT đọc dữ liệu nguồn và trạng thái máy, chọn app-demo 2.0 cùng lib-demo 2.1, lập kế hoạch và lấy các DEB cần thiết. dpkg thực hiện các bước cục bộ theo điều kiện/thứ tự cần thiết, gồm unpack và configure; sau thành công, bản ghi cài đặt phản ánh tập gói mới. Người quản trị tiếp tục kiểm tra ứng dụng. Không mô tả apt update đơn độc như bước đã cài hai gói.

Nếu đổi dữ kiện kho thành chỉ có lib-demo 1.5, kế hoạch tương thích ở trên không còn tồn tại. Đây là một biến thể riêng, không cộng hai dữ kiện kho thành một nguồn tưởng tượng.

## 16. Tiêu chí hoàn thành

Bạn hoàn thành bài khi chọn đúng công cụ cho ba câu hỏi: metadata kho đang cho phép cài gì, cơ sở dữ liệu cục bộ ghi nhận gì và một DEB cụ thể chứa gì.

Trong thực hành, cần có bằng chứng về candidate/nguồn, một archive đã tải và được đọc, kế hoạch mô phỏng cùng trạng thái dpkg trước/sau. Phần chính phải cho thấy tải DEB không tự cài. Nếu chọn nhánh cài thật, chỉ thay đổi hello trong phạm vi đã hiểu và không gỡ phần mềm đã có từ trước.

Trước một thao tác APT, bạn cần giải thích được nó chỉ đọc thông tin, tải dữ liệu hay thay đổi cài đặt. Sau thao tác, kiểm tra đúng lớp và đúng chức năng thay vì chỉ dựa vào một thông báo thành công.
