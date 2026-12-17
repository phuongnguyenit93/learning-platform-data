# Hiểu các thành phần kho Ubuntu và lựa chọn mirror

## 1. Mục tiêu và phạm vi

Trong chương Gói APT của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn đọc cấu trúc kho Ubuntu và chọn điểm tải phù hợp cho máy trạm hoặc máy chủ. Mục tiêu không chỉ là tải nhanh: nguồn còn phải đúng bản Ubuntu, đúng kiến trúc, có đủ dữ liệu và được APT xác thực.

Sau bài học, bạn có thể:

- Phân biệt component, pocket, series, architecture và mirror.
- Giải thích vai trò của main, restricted, universe và multiverse.
- Đọc nguồn APT dạng .sources hoặc .list.
- Đánh giá mirror bằng độ đầy đủ, độ mới, độ ổn định và hiệu năng từ chính máy sử dụng.
- Đổi một URI có kiểm soát, giữ nguyên các thông số khác và khôi phục khi cần.
- Chẩn đoán lỗi nguồn trước khi thêm component hoặc đổi mirror tùy tiện.

Dùng máy ảo Ubuntu cho thực hành. Nhánh sửa cấu hình minh họa cụ thể Ubuntu 24.04 LTS amd64 với file ubuntu.sources dạng deb822. Phần khái niệm áp dụng rộng hơn, nhưng không chép nguyên cấu hình mẫu sang một bản Ubuntu hoặc architecture khác.

Bài không yêu cầu nâng cấp LTS, thêm PPA, bật -proposed, đổi key xác thực hoặc cài phần mềm. Các lệnh Linux là nội dung hướng dẫn, không phải kết quả đã thực thi trong quá trình biên soạn.

## 2. Đọc một nguồn theo nhiều chiều

Một nguồn APT không chỉ có tên server. Cần đọc một tập thông tin:

```text
URI của nguồn
   + suite/pocket
   + component
   + architecture
   + kiểu dữ liệu
   + cấu hình xác thực
   → tập metadata mà APT có thể dùng
```

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Series/codename | Thuộc dòng phát hành Ubuntu nào? | noble |
| Pocket | Đợt xuất bản/cập nhật nào của series? | noble-updates, noble-security |
| Component | Nhóm phân loại package nào? | main, universe |
| Architecture | Gói nhắm tới nền tảng nào? | amd64, arm64 |
| Mirror/URI | Tải bản sao archive ở đâu? | Một archive mirror đã xác minh |
| Kiểu nguồn | Lấy metadata binary hay source package? | deb hoặc deb-src |

noble là codename của Ubuntu 24.04 LTS. Đổi noble thành codename khác không phải đổi mirror. Đó là thay series và có thể làm APT tính một tập gói không phù hợp với hệ điều hành hiện tại.

Tương tự, thêm universe là thay component; thêm noble-security là thay pocket. Hai việc này khác đổi địa chỉ mirror.

### 2.1. Cấu trúc logic của archive

```text
Ubuntu archive
└─ series, ví dụ noble
   ├─ release: được ghi bằng suite noble
   ├─ updates: noble-updates
   ├─ security: noble-security
   ├─ backports: noble-backports
   └─ proposed: noble-proposed
      └─ mỗi pocket được tổ chức theo các component và architecture
```

Sơ đồ biểu diễn logic, không có nghĩa mỗi pocket phải chứa mọi package hoặc mỗi package đều có mọi architecture. Quan hệ series/pocket/component được mô tả trong [Ubuntu package archive](https://ubuntu.com/project/docs/how-ubuntu-is-made/concepts/package-archive/).

### 2.2. Mirror không phải một bản Ubuntu khác

Mirror là điểm phân phối bản sao nội dung archive theo phạm vi mà bên vận hành cung cấp. Nếu hai mirror đồng bộ cùng suite/component/architecture, nội dung logic cần tương ứng.

Đổi mirror đúng phạm vi chỉ đổi nơi lấy dữ liệu, không chủ ý đổi dòng phát hành, quyền dùng license hay nhóm package được bật. Tuy vậy, mirror lệch đồng bộ có thể tạm thời cung cấp version khác hoặc thiếu file.

## 3. Bốn component của Ubuntu

### 3.1. Bảng phân biệt

| Component | Đặc điểm phân loại điển hình | Cần xét khi vận hành |
| --- | --- | --- |
| main | Phần mềm nguồn mở trong phạm vi bảo trì chuẩn chính của Ubuntu | Vòng đời bản phát hành và tình trạng package cụ thể |
| restricted | Phần mềm có hạn chế về tính tự do của license, thường liên quan driver/firmware, trong phạm vi hỗ trợ tương ứng | Giới hạn từ nhà cung cấp, phần cứng và license cụ thể |
| universe | Danh mục nguồn mở rộng, theo truyền thống do cộng đồng duy trì | Mức bảo trì của package và phạm vi bảo mật/ESM nếu áp dụng |
| multiverse | Phần mềm không đáp ứng đầy đủ chính sách tự do của main/universe hoặc có hạn chế phân phối/sử dụng | Điều kiện license và phạm vi bảo trì cụ thể |

Không dùng bảng để kết luận mọi package trong một ô có cùng chất lượng hoặc cùng thời hạn bảo trì. Một tên package có thể thay phân loại giữa các series.

Tổng quan component được trình bày trong [tài liệu quản lý phần mềm Ubuntu](https://ubuntu.com/os/docs/latest/tutorial/learn-the-command-line/managing-software/).

### 3.2. Main không có nghĩa mọi thứ đã được cài

Main là một component của archive, không phải danh sách chỉ gồm các package đang có trên máy. Máy có thể chỉ cài một phần nhỏ trong đó.

Bật main cho phép APT tra metadata của phần đó theo suite/architecture đã chọn. Nó không tự install toàn bộ main.

Tương tự, bật universe không làm hàng nghìn ứng dụng xuất hiện dưới dạng installed. Thay đổi nguồn chỉ thay tập thông tin và ứng viên mà các thao tác sau có thể sử dụng.

### 3.3. Restricted không có nghĩa bị khóa bởi tài khoản

Restricted không phải một nhãn quyền truy cập kiểu “chỉ root mới xem được package”. Tên component liên quan chính sách phần mềm/license và hỗ trợ, khác với quyền quản trị khi cài gói.

Một package driver phù hợp còn phụ thuộc GPU, kernel, secure boot và bản Ubuntu. Không bật component rồi cài một driver bất kỳ chỉ vì tên gần giống phần cứng.

### 3.4. Universe không có nghĩa hoàn toàn không nhận bản vá

Universe có thể nhận bản sửa do cộng đồng chuẩn bị. Ubuntu Pro/ESM có thể bổ sung phạm vi bảo mật cho các package và bản phát hành tương ứng.

Không nói “Universe luôn không có bản vá”, cũng không suy mọi gói Universe đều có cùng cam kết như Main trên mọi máy. Cần xét package, series, tuổi của bản Ubuntu và dịch vụ bảo trì đang áp dụng.

### 3.5. Multiverse không phải tên gọi chung của kho ngoài

Multiverse là một component của Ubuntu archive. PPA hoặc kho của nhà cung cấp bên ngoài là nguồn khác, có URI, metadata và căn cứ tin cậy riêng.

Không dùng sự tồn tại của một package trong Multiverse làm kết luận về quyền sử dụng trong mọi bối cảnh. Khi triển khai, đọc license của package cụ thể và chính sách của môi trường sử dụng.

## 4. Mức bảo trì phụ thuộc nhiều hơn tên component

Mức bảo mật cần được đánh giá theo ít nhất:

- Bản Ubuntu và giai đoạn vòng đời hiện tại.
- Component và package cụ thể.
- Architecture có được hỗ trợ trong bản đó không.
- Phạm vi standard maintenance, ESM hoặc dịch vụ khác đang có.
- Nguồn cập nhật thực tế có được cấu hình, truy cập và áp dụng không.

Tài liệu bảo mật Ubuntu phân biệt hỗ trợ chuẩn với cộng đồng và các giai đoạn ESM. Xem [Ubuntu security updates](https://documentation.ubuntu.com/security/security-updates/) để kiểm tra phạm vi hiện hành.

Không dùng một con số “số năm hỗ trợ” duy nhất cho mọi gói trên mọi LTS. Bài này không yêu cầu đăng ký dịch vụ hoặc thay cấu hình Ubuntu Pro.

Một mirror nhanh không kéo dài vòng đời bản phát hành. Một package đã hết phạm vi bảo trì cũng không trở nên được hỗ trợ chỉ vì tải được từ một server khác.

## 5. Pocket khác component

| Pocket | Ý nghĩa tổng quát | Cách dùng trong quản trị |
| --- | --- | --- |
| Release, ví dụ noble | Tập xuất bản nền của series | Gắn với bản Ubuntu đang dùng |
| -updates | Các cập nhật ổn định được công bố sau release | Theo dõi cùng bản phát hành |
| -security | Luồng công bố cập nhật bảo mật tương ứng | Giữ đường cập nhật và tính kịp thời |
| -backports | Package được backport theo quy trình của Ubuntu | Chọn theo nhu cầu và chính sách, không mặc định tương đương updates |
| -proposed | Nơi kiểm thử các bản cập nhật trước khi phát hành rộng | Không bật để chữa lỗi mirror trên máy dùng thường ngày |

Release pocket thường dùng tên suite là codename, không cần thêm hậu tố -release trong cấu hình APT thông thường.

-security không phải component thứ năm. Có thể gặp noble-security/main và noble-security/universe: pocket và component là hai chiều khác nhau.

Bản vá bảo mật thường được backport vào version ổn định. Không nhìn số upstream còn thấp rồi kết luận chưa có bản vá; cần đối chiếu bản đóng gói và thông tin bảo mật của Ubuntu.

Không đổi -updates sang -proposed để tải nhanh hơn hoặc để “thấy bản mới”. Đó là thay nội dung và mức kiểm thử, không phải một lựa chọn hiệu năng mirror.

## 6. Kiến trúc và loại archive

### 6.1. Dùng kiến trúc gói, không đoán từ tên CPU

```bash
dpkg --print-architecture
dpkg --print-foreign-architectures
```

Tên package architecture có thể khác tên uname -m. Ví dụ một máy x86-64 thường dùng tên architecture gói amd64.

Foreign architecture là một cấu hình thêm của hệ thống. Đừng thêm nó chỉ để tải được một package đang thiếu mà chưa có nhu cầu đa kiến trúc.

### 6.2. Primary archive và ports

Ubuntu có các điểm archive cho những nhóm architecture khác nhau. Các cấu hình thường gặp gồm archive.ubuntu.com/ubuntu và ports.ubuntu.com/ubuntu-ports, nhưng phải đối chiếu bản phát hành và kiến trúc thực tế.

Không thay một nguồn ubuntu-ports bằng mirror chỉ có archive cho amd64 vì server đó gần hơn. Một mirror còn có thể chỉ sao chép một phần architecture hoặc một số series.

Danh sách nền tảng cần được kiểm tra theo bản Ubuntu trong [Supported architectures](https://ubuntu.com/project/docs/how-ubuntu-is-made/concepts/supported-architectures/).

Một package Architecture=all không có nghĩa nó khiến một mirror thiếu toàn bộ binary index của architecture máy trở nên hợp lệ. APT vẫn cần metadata đúng cho nguồn đã cấu hình.

## 7. Đọc cấu hình APT thực tế

### 7.1. Dạng deb822 trong .sources

Đoạn minh họa cho Ubuntu 24.04 amd64, không phải yêu cầu thay toàn bộ cấu hình máy:

```text
Types: deb
URIs: http://archive.ubuntu.com/ubuntu
Suites: noble noble-updates noble-backports
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: http://security.ubuntu.com/ubuntu
Suites: noble-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Đọc từng field:

- Types chọn kiểu metadata; deb là gói nhị phân.
- URIs chọn điểm phân phối.
- Suites chọn các pocket thuộc series.
- Components chọn phần danh mục.
- Signed-By giới hạn key dùng xác thực nguồn.

Có thể còn field Architectures, Enabled hoặc tùy chọn khác. Khi chỉ đổi mirror, không xóa các field chưa hiểu.

### 7.2. Dạng một dòng trong .list

Cùng ý nghĩa cơ bản có thể được diễn đạt như:

```text
deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://archive.ubuntu.com/ubuntu noble main restricted universe multiverse
```

Đây chỉ là một dòng minh họa cho một suite. Nó chưa thay thế các dòng security/updates của một máy.

APT hỗ trợ cả định dạng một dòng và deb822, với quy tắc khác nhau về field và danh sách giá trị. Xem [sources.list(5)](https://manpages.debian.org/bookworm/apt/sources.list.5.en.html).

Trên cài đặt mặc định Ubuntu mới từ 24.04 thường gặp /etc/apt/sources.list.d/ubuntu.sources. Máy cũ hoặc đã tùy biến có thể dùng /etc/apt/sources.list và nhiều file .list/.sources khác. Đừng sửa một file mẫu rồi bỏ qua nguồn trùng đang nằm nơi khác.

### 7.3. Kiểm kê nguồn trước khi sửa

```bash
cat /etc/os-release
apt-cache policy
apt-cache policy bash

if [ -f /etc/apt/sources.list ]; then
    sed -n '1,200p' /etc/apt/sources.list
fi

find /etc/apt/sources.list.d -maxdepth 1 -type f \
    \( -name '*.list' -o -name '*.sources' \) -print
```

Mở đúng những file nguồn vừa nhận diện để đọc stanza. Không dùng thay thế chuỗi trên toàn bộ /etc/apt.

Output có thể chứa URI của hạ tầng nội bộ. Khi chia sẻ chẩn đoán, chỉ đưa phần cần thiết và loại thông tin riêng như credential trong URL nếu có.

## 8. Tiêu chí chọn mirror

### 8.1. Đủ và mới trước, nhanh sau

| Tiêu chí | Cần xác minh |
| --- | --- |
| Đúng loại mirror | Archive package, không phải nơi chỉ chứa ISO |
| Đúng phạm vi | Có series, pocket, component và architecture cần dùng |
| Đồng bộ | Metadata và DEB nhất quán, dữ liệu không bị tụt dài |
| Xác thực | APT kiểm được chữ ký/hash theo key đúng |
| Ổn định | Ít lỗi, độ sẵn sàng phù hợp với lịch cập nhật |
| Hiệu năng | Thời gian tải thực từ chính mạng của máy |
| Vận hành | Có đường khôi phục và thay đổi dễ theo dõi |

Một country mirror có thể là ứng viên tốt, nhưng khoảng cách địa lý không tự chứng minh đường mạng nhanh hơn. Peering, tải server, giới hạn băng thông, IPv4/IPv6 và thời điểm đều ảnh hưởng.

Bắt đầu từ danh sách archive mirror được Ubuntu công bố, rồi kiểm tra tình trạng hiện tại. Ubuntu phân biệt archive mirror với CD image mirror trong [tài liệu mirrors](https://ubuntu.com/project/docs/release-team/mirrors/); danh sách đăng ký nằm tại [Launchpad archive mirrors](https://launchpad.net/ubuntu/+archivemirrors).

### 8.2. Ping thấp không đủ

Ping chỉ quan sát một dạng độ trễ nếu ICMP được cho phép. Nó không đo băng thông tải package, tốc độ TLS, thời gian trả metadata hay độ đồng bộ.

HEAD request thành công cũng không chứng minh toàn bộ file mà APT cần có thể tải. Một số server xử lý HEAD khác GET; cần thử đúng giao thức và đường dẫn.

Đừng chạy tải đồng thời hàng loạt để tìm “nhanh nhất”. Một vài phép đo có giới hạn, cùng dữ liệu và điều kiện gần nhau hữu ích hơn việc tạo tải lớn.

### 8.3. Security có yêu cầu kịp thời riêng

Trong cấu hình phổ biến, có thể đổi archive mirror cho release/updates/backports và giữ nguồn security đang hợp lệ.

Không mặc định mọi mirror đều đáp ứng luồng security kịp thời. Nếu muốn đổi cả security, phải xác minh phạm vi và độ đồng bộ tương ứng như một thay đổi riêng.

Không bỏ stanza -security chỉ để hết một thông báo lỗi hoặc để apt update chạy nhanh hơn. Nguồn tải thuận tiện nhưng mất đường cập nhật bảo mật là kết quả không đạt mục tiêu.

## 9. Xác thực vẫn bắt buộc sau khi đổi mirror

APT dùng chữ ký metadata Release/InRelease và chuỗi hash tới chỉ mục/gói. Việc mirror không thuộc tên miền ubuntu.com không tự làm dữ liệu vô hiệu nếu đó là bản sao đúng và được xác thực bằng key đúng; ngược lại, một URL nhìn quen không đủ thay việc kiểm tra.

HTTPS bảo vệ kết nối, còn chữ ký archive giải quyết tính xác thực nội dung. Chọn HTTPS khi mirror thực sự hỗ trợ và kiểm tra được; không tự đổi scheme rồi bỏ qua lỗi chứng chỉ.

Đổi mirror không phải lý do thêm một key lạ hoặc dùng Trusted để bỏ xác thực. Nếu cần key khác, bạn có thể đã chuyển sang một archive khác chứ không chỉ một bản sao Ubuntu. Cơ chế được mô tả tại [apt-secure(8)](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

Khi gặp hash mismatch, Release thiếu hoặc hết hạn, giữ kiểm tra hoạt động và điều tra nguyên nhân. Tắt kiểm tra chỉ làm mất dấu hiệu về tính nhất quán của nguồn.


## 10. Thực hành nhận diện nguồn trước khi chọn mirror

### 10.1. Ghi dữ kiện của máy

```bash
cat /etc/os-release
dpkg --print-architecture
dpkg --print-foreign-architectures
apt-cache policy
apt-cache policy bash
```

Lập bảng từ dữ liệu thật:

| Trường | Giá trị cần ghi |
| --- | --- |
| Ubuntu version/codename | Từ /etc/os-release |
| Package architecture | Từ dpkg |
| File chứa nguồn Ubuntu | Đường dẫn thực tế |
| URI archive hiện tại | URI của release/updates/backports nếu có |
| URI security hiện tại | Nguồn của pocket -security |
| Suites | Toàn bộ suite đang bật |
| Components | Toàn bộ component đang bật |
| Signed-By và field phụ | Giữ nguyên khi chỉ đổi mirror |

Nếu có nguồn Pro, PPA, OEM, nhà cung cấp hoặc hạ tầng nội bộ, phân loại riêng. Không đổi URI của chúng thành một Ubuntu mirror: mirror Ubuntu không tự chứa những archive đó.

### 10.2. Đọc component từ bằng chứng

Chọn một package đã biết trên máy, ví dụ bash:

```bash
apt-cache policy bash
apt-cache show bash
```

Trong policy, đường nguồn có thể thể hiện dạng suite/component và architecture. Kết hợp với stanza nguồn để biết component nào được bật.

Không chỉ đọc Section của một package rồi coi đó là bằng chứng đầy đủ về mọi version/nguồn đang được chọn. Khi nhiều archive cung cấp tên giống nhau, cần đọc version table và candidate.

Bật một component không tự chuyển mọi package cùng tên về Ubuntu. Nếu đã có kho ngoài và ưu tiên khác, việc chọn version còn chịu chính sách APT.

### 10.3. Chọn một ứng viên mirror để đánh giá

Từ danh sách mirror Ubuntu, ghi lại:

- Tên miền và URI đầy đủ, gồm đường dẫn archive.
- Nó là archive mirror hay chỉ CD image mirror.
- Các architecture và series được cung cấp.
- Tình trạng đồng bộ được công bố tại thời điểm kiểm tra.
- Giao thức thực sự hỗ trợ.
- Lý do thử: đường mạng ổn định hơn, lỗi nguồn hiện tại hay tải chậm đã quan sát.

Đăng ký trong danh sách là điểm bắt đầu để xác minh, không phải phép đo trực tiếp từ mạng của bạn. Đừng cố định một tên mirror là nhanh nhất cho mọi người học hoặc mọi thời điểm.

## 11. Kiểm tra kết nối có giới hạn trước khi sửa nguồn

Nếu máy đã có curl, có thể thử một yêu cầu nhỏ tới InRelease của suite cần dùng. Đây là kiểm tra kết nối ban đầu, chưa thay APT xác thực archive.

Ví dụ trong phiên Bash:

```bash
read -r -p 'URI archive mirror đã xác minh: ' lab_candidate_uri
lab_mirror_base=${lab_candidate_uri%/}
```

Nhập một URI HTTP/HTTPS công khai đã kiểm tra từ danh sách mirror, không nhập lệnh shell hoặc chỉ hostname thiếu đường dẫn. Với nhánh Ubuntu 24.04 của bài, đường dẫn thử là:

```bash
curl --fail --location --max-time 30 \
    --output /dev/null \
    --write-out 'http=%{http_code} bytes=%{size_download} total_s=%{time_total}\n' \
    "$lab_mirror_base/dists/noble/InRelease"
```

Chỉ chạy ví dụ khi đã xác nhận codename thực sự là noble. Với bản khác, phải dùng suite của bản đó; không đổi hệ thống sang noble để khớp URL.

Nếu curl chưa có, bỏ qua phép thử này; không cần cài thêm một công cụ chỉ để hoàn thành phần nhận diện nguồn. Có thể dùng trình duyệt kiểm tra đường dẫn, rồi vẫn phải kiểm chứng bằng APT.

Giới hạn của phép thử:

- HTTP 200 có thể là trang HTML hoặc trang đăng nhập proxy, không tự chứng minh đó là InRelease hợp lệ.
- Tải được một file không chứng minh mọi pocket/component/architecture đều đủ.
- Thời gian của metadata nhỏ không đại diện tốc độ tải package lớn.
- curl có thể dùng cấu hình proxy khác APT.
- Không dùng -k để bỏ kiểm chứng TLS khi thấy lỗi chứng chỉ.

Một lỗi 404 ở bước này có thể là đường dẫn gốc sai hoặc suite không có, không nhất thiết do mirror quá chậm. Xác minh trước khi chỉnh nguồn thật.

## 12. Nhánh đổi mirror có sao lưu trên VM Ubuntu 24.04 amd64

### 12.1. Điều kiện áp dụng đúng ví dụ

Nhánh này dành cho:

- Máy ảo Ubuntu 24.04 LTS, codename noble.
- Package architecture amd64.
- Nguồn Ubuntu mặc định trong /etc/apt/sources.list.d/ubuntu.sources.
- File có stanza archive riêng và stanza security riêng, đã đọc và hiểu.
- Không có nguồn Ubuntu trùng hoặc cấu hình do công cụ khác đang ghi lại đồng thời.

Nếu một điều kiện không đúng, vẫn có thể học quy trình nhưng không thực hiện nguyên khối lệnh sửa của ví dụ. Máy ARM, cloud image, mirror nội bộ hoặc cấu hình nguồn tùy biến cần phương án theo dữ kiện riêng.

Kiểm tra phần máy/file:

```bash
bash <<'CHECK'
. /etc/os-release

if [ "${ID:-}" != ubuntu ] ||
   [ "${VERSION_CODENAME:-}" != noble ] ||
   [ "$(dpkg --print-architecture)" != amd64 ]; then
    printf 'STOP: nhánh mẫu dành cho Ubuntu noble amd64.\n' >&2
    exit 1
fi

source_file=/etc/apt/sources.list.d/ubuntu.sources
if [ ! -f "$source_file" ] || [ -L "$source_file" ]; then
    printf 'STOP: chưa xác nhận được file nguồn thường của nhánh mẫu.\n' >&2
    exit 1
fi

printf 'MACHINE/FILE CHECK PASS; còn phải kiểm tra nội dung nguồn.\n'
CHECK
```

Tiếp tục đọc stanza và danh sách các file nguồn để xác nhận phần nội dung. Một phép kiểm tra máy/file PASS không tự xác nhận không có duplicate hoặc mọi field đều phù hợp.

Có snapshot VM và không thực hiện giao dịch cài/gỡ/nâng package trong suốt lần thử mirror.

### 12.2. Ghi nền và sao lưu đúng một file

```bash
lab_source_file=/etc/apt/sources.list.d/ubuntu.sources

lab_bash_before=$(dpkg-query -W -f='${Version}' bash)
printf 'bash installed trước: %s\n' "$lab_bash_before"

sudo apt update
apt-cache policy bash
```

Nếu nguồn ban đầu đang lỗi, ghi nguyên lỗi và nhận biết bản nền chưa hoàn chỉnh; không coi kết quả candidate từ cache là chứng minh baseline đang mới.

Tạo bản sao trước khi sửa:

```bash
lab_mirror_dir=$(mktemp -d "$HOME/lab-apt-mirror.XXXXXX") &&
sudo cp -a -- "$lab_source_file" "$lab_mirror_dir/ubuntu.sources.before"
```

Chỉ tiếp tục khi bản sao được tạo thành công:

```bash
printf 'Thư mục lưu bản sao: %s\n' "$lab_mirror_dir"
sudo ls -l -- "$lab_mirror_dir/ubuntu.sources.before"
sudo sha256sum -- "$lab_mirror_dir/ubuntu.sources.before" "$lab_source_file"
```

Hai hash trước sửa cần khớp. Giữ biến và đường dẫn đã ghi; nếu đổi phiên shell, phải xác định lại đúng bản sao chứ không chọn một thư mục có tên gần giống.

### 12.3. Chỉ sửa URI archive

```bash
sudoedit "$lab_source_file"
```

Trong stanza archive đã xác định, thay giá trị URIs bằng URI ứng viên đã kiểm tra. Ví dụ thay:

```text
URIs: http://archive.ubuntu.com/ubuntu
```

bằng URI archive mirror được chọn. Không có một URI cố định trong bài vì danh sách, độ đồng bộ và hiệu năng cần được xác minh ở thời điểm làm.

Giữ nguyên:

- Suites của stanza.
- Components.
- Signed-By.
- Architectures hoặc các field khác nếu có.
- Toàn bộ stanza security đang hợp lệ.
- Các stanza ngoài phạm vi thay đổi.

Nếu nguồn hiện tại có nhiều URI hoặc các pocket được gộp khác ví dụ, không suy chỉ cần thay mọi chuỗi cùng tên. Dừng để lập ánh xạ chính xác trước khi sửa.

Sau khi lưu:

```bash
sudo diff -u -- \
    "$lab_mirror_dir/ubuntu.sources.before" \
    "$lab_source_file"
```

diff trả mã 1 khi có khác biệt là bình thường. Cần thấy đúng thay đổi URI dự tính. Nếu có thay đổi codename, component, key hoặc stanza security ngoài mục tiêu, sửa lại trước khi update.

Không dùng sed thay hàng loạt mọi domain trong /etc/apt. Cách đó dễ thay cả security hoặc archive của nhà cung cấp khác.

### 12.4. Cho APT kiểm tra nguồn mới

```bash
sudo apt update
apt-cache policy
apt-cache policy bash
```

Cần kiểm tra:

1. APT đang tải/kiểm metadata của đúng mirror.
2. Không có lỗi chữ ký, hash, Release hoặc index thiếu cho phạm vi cần dùng.
3. Không còn warning dùng index cũ do một nguồn thất bại.
4. Suite/component/architecture vẫn giữ đúng.
5. Luồng security vẫn tồn tại và update được.
6. Không xuất hiện cảnh báo nguồn bị cấu hình trùng.

Candidate có thể khác nếu nguồn trước bị cũ hoặc mirror đang ở thời điểm đồng bộ khác. Điều đó cần được giải thích bằng metadata/version table, không kết luận mọi thay đổi candidate đều là nâng bản Ubuntu.

Đối chiếu một package installed:

```bash
lab_bash_after=$(dpkg-query -W -f='${Version}' bash)

printf 'bash installed trước: %s\n' "$lab_bash_before"
printf 'bash installed sau:   %s\n' "$lab_bash_after"
```

apt update không tự nâng bash. Nếu installed đổi trong lúc thử, kiểm tra giao dịch khác hoặc cập nhật tự động. Đây là đối chiếu mẫu, không phải bản kiểm kê toàn bộ máy.

Không chạy apt upgrade để “áp dụng mirror”. Mirror có hiệu lực cho các lần lấy dữ liệu phù hợp; nâng package là một công việc khác.

## 13. Đánh giá hiệu năng mà không nhầm nguồn tải

### 13.1. Update chủ yếu dùng để xác minh tính đúng

Một lần update có nhiều dòng Hit không thể so thẳng với lần khác phải Get nhiều metadata mới. Cache, conditional request và việc mirror vừa đồng bộ làm lượng dữ liệu khác nhau.

Vì vậy, trong phòng thực hành trên, update là bước kiểm tra nguồn hoạt động. Đừng lấy tổng thời gian của hai lần không tương đương rồi kết luận mirror mới nhanh gấp nhiều lần.

### 13.2. Nếu cần thử tải DEB

Có thể chọn một package/version sẵn có trong archive mirror và tải một archive vào thư mục mới mà không install:

```text
apt-get download ten-goi=version-da-xac-nhan
```

Đây là cú pháp minh họa; thay bằng tên/version thật đã đọc từ policy. Lệnh download ghi DEB vào thư mục hiện tại, không cài chương trình và không tự tải toàn bộ chuỗi dependency.

Để phép đo có ý nghĩa:

- Dùng cùng package, version và architecture.
- Dùng thư mục trống riêng cho mỗi lần, tránh ghi đè file đã có.
- Đọc URI tải thực trong output để biết server nào được dùng.
- Chọn version thật sự đến từ archive mirror đang so sánh.
- Thử số lần ít, gần nhau về thời điểm, không tải song song tạo nghẽn.
- Ghi cả lỗi và lượng dữ liệu, không chỉ tốc độ cao nhất.

Nếu candidate được tải từ security.ubuntu.com trong khi bạn chỉ đổi archive mirror, kết quả đó đang đo nguồn security, chưa đo mirror mới. Tương tự, proxy/cache nội bộ có thể làm phần lớn lưu lượng không đi thẳng tới mirror.

Không cần tải ISO hoặc hàng gigabyte để hoàn thành bài. Nếu thử thêm làm tốn lưu lượng mà chưa giải quyết một câu hỏi cụ thể, dừng ở phép kiểm tra cần thiết.

### 13.3. So sánh theo tình huống có đủ dữ kiện

Dữ kiện giả định, độc lập với mirror thật:

| Ứng viên | Thời gian tải cùng một DEB ở 3 lần | Kiểm tra APT đầy đủ | Nhận xét |
| --- | --- | --- | --- |
| A | 6s, 7s, 6s | Không lỗi | Ổn định |
| B | 4s, 4s, 5s | Không lỗi | Nhanh hơn trong lần thử này |
| C | 2s, 2s, 3s | Có index/package khác bị thiếu | Chưa đủ điều kiện dù file đo tải nhanh |

Với dữ kiện này, B là ứng viên hợp lý để thử dùng và theo dõi. Không chọn C chỉ vì cột tốc độ tốt nhất. Một file tải nhanh không bù được việc APT không lấy đủ nội dung cần thiết.

Kết luận chỉ có giá trị trong phạm vi dữ liệu đo. Khi đổi ISP, vị trí máy, proxy hoặc thời điểm, cần đánh giá lại nếu hiệu năng trở thành vấn đề.

## 14. Khôi phục sau phòng thực hành

Bài thực hành mặc định khôi phục file nguồn để kết thúc trong trạng thái cấu hình ban đầu. Nếu đang có người/công cụ khác sửa file trong cùng khoảng thời gian, không chép đè bản sao mù quáng; đối chiếu thay đổi trước.

Với máy ảo độc lập của bài:

```bash
sudo cp -a -- \
    "$lab_mirror_dir/ubuntu.sources.before" \
    "$lab_source_file"

sudo cmp -- \
    "$lab_mirror_dir/ubuntu.sources.before" \
    "$lab_source_file"

sudo apt update
apt-cache policy bash
```

cmp không in gì và trả 0 khi nội dung trùng. Sau khôi phục vẫn cần update để metadata phản ánh các nguồn vừa khôi phục; chép file không tự đưa cache cũ về một ảnh chụp trước đó.

Không cài/gỡ/nâng package trong bài, nên rollback ở đây là cấu hình nguồn, không phải rollback toàn bộ trạng thái hệ thống.

Giữ thư mục bản sao và ghi chép để xem lại. Không cần xóa /var/lib/apt/lists, dọn mọi cache hoặc sửa cơ sở dữ liệu dpkg để kết thúc bài.

Nếu trong công việc thật quyết định giữ mirror mới, lưu lý do, phạm vi và bằng chứng xác minh. Không coi một lần nhanh là bảo đảm mirror sẽ luôn tốt hơn.

## 15. Chẩn đoán theo đúng chiều của nguồn

| Triệu chứng | Khả năng cần phân biệt | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm thấy package | Chỉ mục cũ, thiếu component, sai tên, package không có cho series/architecture | Đọc update, stanza nguồn và policy |
| 404 ở dists/... | Sai đường gốc hoặc suite, mirror thiếu series, bản phát hành đã rời archive thông thường | Xác nhận URI và vòng đời release |
| 404 khi tải DEB | Index và payload lệch thời điểm, cache cũ hoặc đồng bộ chưa xong | Làm rõ nguồn/index trước khi thử lại hoặc đổi mirror |
| Hash mismatch | Dữ liệu không nhất quán, proxy/cache hoặc lỗi đồng bộ | Giữ xác thực, kiểm tra từng lớp và thời điểm |
| Release chưa có hiệu lực/hết hạn | Đồng hồ máy sai, nguồn cũ hoặc metadata không phù hợp | Kiểm thời gian và nguồn; không tắt kiểm tra hạn |
| NO_PUBKEY hoặc chữ ký không hợp lệ | Key/Signed-By sai, đã chuyển sang archive khác hoặc dữ liệu lỗi | Đối chiếu file nguồn và key đúng |
| Chậm trong một mạng | DNS, proxy, IPv4/IPv6, peering, tải server hoặc hạn mức | Đo từ máy thật và giữ cùng điều kiện |
| Cảnh báo cùng target nhiều lần | Duplicate giữa .list/.sources hoặc các stanza | Kiểm kê nguồn, không thêm bản sao mới |
| Sau đổi mirror thấy nhiều version lạ | Lỡ đổi suite/component, nguồn ngoài/pin hoặc metadata trước bị cũ | Đọc diff và version table |
| Máy ARM không lấy được index ở mirror amd64 | Sai loại/phạm vi archive | Đối chiếu architecture và archive ports |

Thứ tự điều tra có thể dùng:

1. Ghi nguyên thông báo, URL, suite và thời điểm.
2. Xác nhận codename/architecture của máy.
3. Đọc stanza tạo ra URL đó.
4. Phân loại lỗi kết nối, thiếu dữ liệu, xác thực hay lựa chọn package.
5. Chỉ sửa chiều có căn cứ: URI, suite, component hoặc cấu hình khác.
6. Update lại và kiểm tra toàn bộ nguồn liên quan trước thao tác package.

Không thêm universe để chữa lỗi DNS. Không đổi mirror để giải một package không được build cho architecture đó. Không đổi codename để chữa một mirror đang chậm.

Với bản Ubuntu đã hết vòng đời, việc tìm được một archive cũ không khôi phục bảo trì bảo mật. Cần lập kế hoạch nâng bản theo quy trình riêng, không mô tả mirror như giải pháp thay cho vòng đời hệ điều hành.

## 16. Các nhầm lẫn thường gặp

### 16.1. “Đổi tên server là đủ, đường dẫn không quan trọng”

Một server có thể xuất bản archive ở /ubuntu, /ubuntu-ports hoặc đường dẫn khác. Thay hostname nhưng giữ một path không tồn tại sẽ tạo lỗi 404.

Sử dụng URI đầy đủ đã công bố. Không đoán đường dẫn từ trang chủ của đơn vị vận hành.

### 16.2. “Mirror ISO cũng dùng làm nguồn apt được”

CD image mirror phục vụ ảnh cài đặt. Archive mirror phục vụ metadata/package cho APT. Một tổ chức có thể vận hành cả hai nhưng đường dẫn/phạm vi không tự giống nhau.

Phải chọn đúng loại, không chỉ chọn một trang có chữ Ubuntu và tải file nhanh.

### 16.3. “Tắt component sẽ gỡ các gói đã cài từ component đó”

Thay nguồn không tự gỡ package installed. Nó có thể làm các version không còn được cung cấp cho lần nâng/cài lại sau.

Trước khi bỏ component, cần xét package đang dùng và đường cập nhật. Đừng dùng việc package vẫn chạy ngay sau tắt nguồn làm bằng chứng không có tác động về sau.

### 16.4. “Có nhiều mirror giống nhau thì APT tự chọn nhanh nhất”

Thêm nhiều stanza trùng không phải một chiến lược đo tốc độ. Nó có thể tạo duplicate, khiến việc giải thích nguồn tải khó hơn và không đem lại hành vi chọn tối ưu như mong đợi.

Một cấu hình rõ, có căn cứ và có đường khôi phục dễ vận hành hơn việc thêm nguồn liên tục mỗi khi một lần tải chậm.

## 17. Bài tập tự kiểm tra

### 17.1. Câu hỏi

1. Trong noble-security/universe, đâu là pocket và đâu là component?
2. Đổi noble sang codename của một bản khác có phải chỉ đổi mirror không?
3. Bật universe có tự cài toàn bộ phần mềm của component đó không?
4. Restricted có nghĩa chỉ một tài khoản đặc biệt được đọc kho không?
5. Universe có tuyệt đối không bao giờ nhận bản vá bảo mật không?
6. Multiverse có phải mọi kho PPA và kho bên ngoài cộng lại không?
7. Một mirror ping thấp nhất nhưng update báo thiếu index. Có nên chọn vì ping tốt không?
8. Máy arm64 có nên chuyển từ nguồn ports sang mirror chỉ cung cấp amd64 để tăng tốc?
9. Giữ security URI mà đổi archive URI, rồi đo một DEB tải từ security: đã đủ so tốc độ archive mirror mới chưa?
10. HTTP 200 khi tải InRelease bằng curl có thay thế việc APT kiểm chữ ký/hash không?
11. Chỉ thay URIs có cần đổi Signed-By sang key do mirror tự đưa ra không?
12. Sau sửa nguồn, chỉ chép file backup trở lại đã đủ để cache phản ánh lại nguồn ban đầu chưa?

### 17.2. Gợi ý đối chiếu

1. noble-security là suite của pocket security thuộc series noble; universe là component.
2. Không. Đó là đổi series, có thể dẫn tới tập package khác release của máy.
3. Không. Nó thay phạm vi metadata có thể dùng; cài đặt là thao tác riêng.
4. Không. Tên liên quan phân loại phần mềm/license và hỗ trợ, không phải quyền đọc kiểu tài khoản.
5. Không. Có bản vá cộng đồng và phạm vi ESM tương ứng; cần kiểm tra package, series và dịch vụ thực có.
6. Không. Multiverse là component của Ubuntu archive; nguồn ngoài có archive và căn cứ tin cậy riêng.
7. Không. Đủ dữ liệu và xác thực hợp lệ là điều kiện trước tốc độ.
8. Không. Mirror phải cung cấp đúng loại archive/architecture.
9. Chưa. Đó là đo đường tải security; cần biết URI thực của dữ liệu đo.
10. Không. Nó chỉ là kiểm tra kết nối/nội dung ban đầu, chưa xác thực archive.
11. Không cho một mirror Ubuntu đúng nghĩa chỉ phân phối bản sao. Giữ key archive phù hợp; key khác cần giải thích như thay đổi căn cứ tin cậy.
12. Chưa. Cần update lại và kiểm tra nguồn hiệu lực; rollback file không tự rollback mọi metadata đã tải.

### 17.3. Bài tập lựa chọn có ràng buộc

Một máy Ubuntu 24.04 amd64 cần main và universe, sử dụng release, updates và security. Có ba lựa chọn giả định:

- M1 gần địa lý, chỉ cung cấp ảnh ISO.
- M2 là archive mirror, đủ noble/noble-updates cho amd64, đồng bộ tốt; security hiện tại vẫn hoạt động.
- M3 tải một file nhanh hơn nhưng chưa xác nhận có noble-updates và binary index amd64.

Hãy chọn bước thử tiếp theo, nêu thông số được phép thay và điều kiện hoàn tác.

Tự đối chiếu: M2 phù hợp để thử đổi riêng URI archive sau backup; giữ suite/component/key và security hiện tại. Xác minh bằng APT, đọc policy và hoàn tác khi update lỗi, thiếu dữ liệu hoặc có thay đổi ngoài dự tính. M1 sai loại; M3 chưa đủ bằng chứng để chọn chỉ vì một lần tải nhanh.

Các lựa chọn là dữ kiện học tập, không phải xếp hạng mirror thật.

## 18. Tiêu chí hoàn thành

Bạn hoàn thành khi đọc được một nguồn APT thành các chiều riêng và biết thay chiều nào cho một nhu cầu cụ thể.

Trong thực hành, cần có bản ghi codename/architecture, ánh xạ file nguồn, đánh giá ứng viên, bản sao trước sửa, diff chỉ đổi URI dự tính và bằng chứng APT vẫn xác thực đầy đủ. Nếu dùng nhánh đổi mirror của bài, kết thúc bằng khôi phục đúng file và update lại.

Không nâng/cài/gỡ package để chứng minh việc đổi mirror. Một lựa chọn đạt yêu cầu phải có dữ liệu đúng, đủ, kịp thời và ổn định; tốc độ chỉ được so sánh khi các điều kiện đó đã đạt.
