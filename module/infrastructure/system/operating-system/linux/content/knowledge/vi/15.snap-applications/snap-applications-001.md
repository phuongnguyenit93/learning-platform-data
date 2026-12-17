# Kiến trúc snapd, snap, base snap và Snap Store

## 1. Mục tiêu và phạm vi

Trong chương Ứng dụng Snap của module OPERATING_SYSTEM_LINUX, bài này giải thích các thành phần phối hợp để cài, chạy và cập nhật một snap trên Ubuntu. Khi hiểu kiến trúc, người quản trị có thể phân biệt lỗi của ứng dụng, lỗi môi trường chạy, lỗi daemon và lỗi kết nối Store.

Sau bài học, bạn có thể:

- Phân biệt tệp snap, lệnh snap, daemon snapd, base snap và Snap Store.
- Mô tả riêng luồng cài đặt và luồng thực thi ứng dụng.
- Đọc version, revision, channel, confinement và các kết nối interface.
- Nhận diện phần chỉ đọc, phần dữ liệu ghi được và các mount liên quan.
- Giải thích vì sao có nhiều base snap và vì sao không tự xóa chúng.
- Thu thập bằng chứng ban đầu trước khi sửa một sự cố.

Môi trường thực hành là máy ảo Ubuntu Desktop hoặc Server có systemd và snapd hoạt động, dùng Bash cùng tài khoản thường có sudo. Không mặc định container, WSL hoặc một bản phân phối thiếu tích hợp bảo mật sẽ có hành vi giống VM Ubuntu chuẩn.

Bài chủ yếu đọc trạng thái. Nhánh cài thử dùng đúng hello-world, có kiểm tra tên và dữ liệu cũ trước khi cài. Không gỡ snapd, base hoặc ứng dụng có sẵn để làm phòng thực hành.

Các lệnh là hướng dẫn cho người học; quá trình biên soạn không đồng nghĩa chúng đã được thực thi trên một máy Ubuntu cụ thể.

## 2. Năm tên gọi dễ bị nhầm

| Tên | Bản chất | Vai trò |
| --- | --- | --- |
| Một snap, tệp .snap | Gói phần mềm và metadata đóng trong ảnh filesystem | Mang ứng dụng hoặc một thành phần nền tảng |
| Lệnh snap | Công cụ dòng lệnh phía người quản trị/người dùng | Gửi yêu cầu quản lý và khởi chạy ứng dụng |
| snapd | Dịch vụ quản lý trên máy | Điều phối cài đặt, revision, cấu hình, cập nhật và tích hợp |
| Base snap | Snap cung cấp môi trường runtime nền | Cung cấp tập thư viện/thành phần chung theo base ứng dụng khai báo |
| Snap Store | Dịch vụ phân phối và quản lý thông tin xuất bản | Cung cấp snap, assertion và thông tin channel/publisher |

Từ “snap” có thể chỉ định dạng/gói, hoặc tên chương trình CLI. Khi đọc một câu như “snap không hoạt động”, hãy làm rõ là lệnh CLI lỗi, daemon không phản hồi hay một ứng dụng cụ thể không chạy.

Snapcraft là công cụ xây dựng và xuất bản snap cho nhà phát triển. Nó không phải daemon cần được cài trên mọi máy chỉ để chạy ứng dụng Snap.

### 2.1. Sơ đồ quản lý và thực thi

```text
Luồng quản lý:
Người dùng/quản trị viên
        │ lệnh snap
        ▼
Socket/API cục bộ ──► snapd ──► Snap Store khi cần dữ liệu từ xa
                         │
                         └─► trạng thái, mount, profile bảo mật, dịch vụ

Luồng thực thi:
Lệnh ứng dụng hoặc snap run
        │
        ▼
Môi trường chạy được chuẩn bị trên máy
        │
        ├─ payload ứng dụng
        ├─ base/runtime cần thiết
        ├─ dữ liệu ghi được
        └─ quyền/interface đang áp dụng
        ▼
Tiến trình ứng dụng trên kernel của máy
```

Hai luồng có liên hệ nhưng không đồng nhất. Một ứng dụng đã cài và có đủ điều kiện cục bộ không nhất thiết phải tải lại từ Store ở mỗi lần chạy. Ngược lại, ứng dụng có thể tự cần Internet cho chức năng của nó.

Các thành phần CLI, daemon, socket và confinement được trình bày trong [Snap system architecture](https://snapcraft.io/docs/reference/system-architecture/).

## 3. Một snap chứa gì?

### 3.1. Payload và metadata

Tệp .snap là ảnh SquashFS chỉ đọc, chứa nội dung cùng metadata. Metadata cài đặt thường nằm ở meta/snap.yaml của revision đã mount.

```text
Một revision của snap
├─ meta/snap.yaml
├─ executable, thư viện, dữ liệu hoặc tài nguyên ứng dụng
└─ các thành phần khác do nhà đóng gói cung cấp
```

Một snap có thể cung cấp nhiều command, dịch vụ nền hoặc tài nguyên dùng chung. Không phải mỗi snap tương ứng đúng một cửa sổ GUI, một executable hay một daemon.

Mô hình gói và metadata được mô tả trong [kiến trúc mã nguồn snapd](https://github.com/canonical/snapd/blob/master/ARCHITECTURE.md).

### 3.2. “Tự chứa” không có nghĩa không còn phụ thuộc

Snap thường đóng kèm nhiều dependency đặc thù, giúp giảm việc phải dùng chính bộ thư viện ứng dụng của host. Tuy vậy, nó còn có thể cần:

- Base snap được khai báo.
- Content/runtime snap cung cấp tài nguyên dùng chung.
- Kernel và cơ chế bảo mật của host.
- Thiết bị, display server hoặc dịch vụ host qua interface phù hợp.
- Kết nối mạng hoặc dữ liệu nghiệp vụ của chính ứng dụng.

Vì vậy, tải một tệp .snap chưa chắc đủ cho một máy offline. “Chạy trên nhiều bản phân phối” cũng không có nghĩa mọi snap hỗ trợ mọi CPU, kernel hoặc môi trường.

### 3.3. Phân biệt artifact với dữ liệu đang sống

Payload trong ảnh .snap không phải nơi ứng dụng ghi cấu hình hoặc database lâu dài. Phần ghi được nằm ở các vị trí dữ liệu phù hợp.

Không sửa file trực tiếp dưới /snap để “cấu hình ứng dụng”. Tính chỉ đọc ở đây là thiết kế; không remount ghi để vượt nó.

Nếu ứng dụng cần thay giá trị cấu hình, dùng cơ chế được ứng dụng hoặc snap cung cấp, và xác định dữ liệu nào là cấu hình, cache hay dữ liệu nghiệp vụ.

## 4. snapd là lớp điều phối trên máy

### 4.1. Những việc daemon quản lý

snapd giữ trạng thái quản lý để biết revision nào có trên máy, snap đang theo channel nào, các task thay đổi đã đi tới đâu và các tích hợp cần áp dụng.

Nó phối hợp với hệ điều hành cho những phần như mount và dịch vụ. Với strict confinement, cơ chế giới hạn truy cập còn dựa trên khả năng kernel và các profile tương ứng.

Đừng hiểu một lệnh snap install chỉ là tải file rồi chép một executable vào /usr/bin. Có nhiều bước phụ thuộc trạng thái và điều kiện của host.

### 4.2. CLI và socket cục bộ

Trên Ubuntu, snap CLI trao đổi các yêu cầu quản lý với daemon qua socket cục bộ, thường là /run/snapd.socket. snapctl là công cụ dùng bên trong ngữ cảnh snap cho các chức năng được snapd cung cấp, không phải bản thay thế chung cho CLI quản trị.

Lỗi kết nối tới socket cục bộ khác với lỗi HTTPS tới Store. Nếu daemon chưa phản hồi, đổi DNS Internet không tự giải quyết được lớp lỗi đó.

Đọc tình trạng nền:

```bash
snap version
systemctl status snapd.socket snapd.service --no-pager
```

snap version giúp thấy phần client/daemon và nền tảng mà môi trường báo cáo. Đừng chỉ ghi một dòng phiên bản rồi suy mọi tích hợp đều hoạt động.

### 4.3. Socket activation và trạng thái dịch vụ

Trong một số thời điểm, socket có thể đang chờ nhận yêu cầu trong khi service chưa có trạng thái chạy như bạn dự đoán. Phải đọc cả service, socket, kết quả CLI và log.

Không restart daemon ngay khi một lệnh chậm. Một thay đổi đang chạy, tải mạng hoặc task lỗi có thể cần được quan sát trước.

```bash
snap changes
```

Lệnh cho biết các change được daemon ghi nhận. Muốn xem chi tiết, lấy đúng ID từ kết quả rồi dùng snap tasks ID. Không đoán ID, không dùng ID của máy khác.

### 4.4. Gói DEB snapd và snap tên snapd

Trên Ubuntu thông thường, APT có thể quản lý package snapd làm phần tích hợp/khởi đầu ở host. Một số môi trường còn có snap tên snapd và cơ chế sử dụng phần daemon từ đó.

Vì vậy:

```bash
dpkg-query -W snapd
snap version
snap list
```

Ba phép đọc trả lời các câu hỏi khác nhau. dpkg-query về package host không phải danh sách ứng dụng Snap đã cài và không thay thông tin daemon đang báo.

Không tự gỡ một thành phần tên snapd chỉ vì thấy dường như có hai phiên bản. Cần hiểu cách phân phối và cập nhật của môi trường cụ thể trước.

## 5. Base snap là môi trường runtime

### 5.1. Base cung cấp gì?

Base là một loại snap đặc biệt, cung cấp môi trường nền với các thư viện chung. Ứng dụng khai báo base khi đóng gói; người dùng thông thường không chọn lại base bằng cách đổi thư viện APT trên host.

Những tên như core20, core22 hoặc core24 gắn với thế hệ môi trường Ubuntu tương ứng. Tên này không nói rằng hệ điều hành host đã được nâng sang bản đó.

Một ứng dụng dùng core22 trên host Ubuntu 24.04 không biến host thành Ubuntu 22.04. Host vẫn cung cấp kernel và các tài nguyên hệ thống liên quan.

Vai trò base tại build và runtime được mô tả trong [About bases](https://ubuntu.com/docs/snapcraft/latest/explanation/bases/).

### 5.2. Không phải một VM riêng

Base không khởi chạy một kernel riêng cho từng ứng dụng. Nó cũng không phải snapshot đầy đủ của máy người dùng.

Đừng dùng sự hiện diện của base để suy ứng dụng hoàn toàn độc lập với host. Yêu cầu kernel, thiết bị, kiến trúc và confinement vẫn tồn tại.

Trong phát triển, build-base còn liên quan môi trường build. Với quản trị ứng dụng đã cài, câu hỏi trước mắt là revision đang dùng base nào và các prerequisite trên máy có đầy đủ không.

### 5.3. Vì sao có nhiều base cùng lúc?

Hai ứng dụng có thể được xây cho hai thế hệ base. Giữ đồng thời nhiều base là kết quả có thể bình thường của tập snap đang dùng.

Một base được chia sẻ có thể phục vụ nhiều ứng dụng. Việc nó không có command người dùng hoặc không mở cửa sổ không có nghĩa nó vô ích.

Không xóa core* theo wildcard, không unmount thủ công và không dọn file base trong /var/lib/snapd/snaps. Nếu cần tối ưu dung lượng, phải xét dependency và cơ chế quản lý của snapd trong một công việc riêng.

### 5.4. Base khác content snap

Base cung cấp runtime nền. Content snap có thể chia sẻ thư viện, theme hoặc tài nguyên khác qua content interface.

Ví dụ tên gói runtime đồ họa có thể xuất hiện cùng ứng dụng desktop. Không cần kết luận đó là một ứng dụng dư chỉ vì bạn chưa chủ động cài tên đó.

Base và content cùng giúp chia sẻ thành phần nhưng có vai trò khác. Xem kết nối và metadata cụ thể thay vì gọi mọi snap nền là “core”.

## 6. Snap Store, publisher và thông tin xuất bản

### 6.1. Store là dịch vụ từ xa

Snap Store cung cấp catalog, package và metadata/assertion phục vụ phân phối. Người dùng có thể tìm snap từ CLI hoặc xem trang snapcraft.io.

Store từ xa không đồng nghĩa ứng dụng GUI tên Snap Store, snap-store hoặc App Center trên desktop. GUI là một giao diện sử dụng; đóng GUI không có nghĩa daemon snapd hoặc dịch vụ Store từ xa ngừng tồn tại.

Trong môi trường thiết bị/doanh nghiệp còn có các cách phân phối qua dedicated store. Bài này dùng mô hình Store công khai thông thường; không yêu cầu đăng nhập tài khoản để xuất bản hay thay Store.

Vai trò Store mặc định và dedicated store được giải thích trong [tài liệu store/brand accounts](https://snapcraft.io/docs/store-brand-accounts/).

### 6.2. Publisher và căn cứ lựa chọn

```bash
snap info hello-world
```

Đọc tên, mô tả, publisher, Store URL, license nếu có, command, channel và confinement. Không cài chỉ dựa trên việc tên gần giống phần mềm bạn biết.

Dấu verified gắn với xác minh publisher theo cơ chế Store. Nó không phải cam kết ứng dụng không có lỗi, luôn phù hợp với mọi dữ liệu hoặc không cần đánh giá quyền truy cập.

Nhà xuất bản snap có thể khác tác giả upstream. Khi triển khai ứng dụng thật, xác định ai đang duy trì gói và kênh hỗ trợ phù hợp.

### 6.3. Assertions hỗ trợ định danh và chính sách

Assertion là tài liệu có chữ ký dùng cho định danh, xác thực hoặc chính sách trong hệ sinh thái Snap. Các loại assertion có thể liên kết tài khoản, snap, revision và quy tắc liên quan.

Không gọi một file .assert là toàn bộ ứng dụng. Ngược lại, một .snap cục bộ không tự mang đầy đủ căn cứ xác thực chỉ vì nó có đúng hậu tố.

Tài liệu [Assertions](https://snapcraft.io/docs/assertions/) mô tả các loại và vai trò. Bài này không yêu cầu cài file ngoài Store hay bỏ kiểm tra assertion.

## 7. Version, revision và channel

### 7.1. Ba thông tin không thay thế nhau

| Thông tin | Ý nghĩa |
| --- | --- |
| Version | Chuỗi phiên bản do publisher đưa vào metadata |
| Revision | Định danh một bản artifact trong cơ chế phân phối Snap |
| Channel/tracking | Luồng phát hành mà cài đặt đang theo dõi |

Hai revision có thể có cùng version hiển thị. Một thay đổi đóng gói vẫn có thể tạo artifact mới dù version upstream không đổi.

Revision không phải số Ubuntu release và không phải thước đo để so hai ứng dụng khác nhau. Ghi cả tên snap, revision và architecture/ngữ cảnh khi cần tái hiện một lỗi.

### 7.2. Track và risk

Channel thường được diễn đạt theo track/risk, có thể có branch. Các risk quen thuộc là stable, candidate, beta và edge.

Track là luồng do dự án quy định; nó có thể phản ánh một dòng phiên bản, nhưng không nên đoán quy ước chỉ từ tên. stable phản ánh lựa chọn phát hành của publisher trong track, không tự là phép kiểm định chức năng của môi trường bạn.

Để đọc trạng thái:

```bash
snap list
snap info ten-snap
```

ten-snap là chỗ giữ chỗ. Cột Tracking và bản installed cần được đọc riêng với các bản Store đang công bố. Tổng quan nằm tại [Channels and tracks](https://snapcraft.io/docs/channels/).

### 7.3. Kênh cập nhật là một chính sách vận hành

Theo dõi một channel không có nghĩa version sẽ giữ nguyên. snapd có cơ chế refresh và chính sách thời gian/các điều kiện ảnh hưởng lúc cập nhật.

Bài kiến trúc chỉ đọc chính sách, không đổi lịch, hold refresh hoặc chuyển sang edge để thử. Một việc thay channel cần kiểm tra ứng dụng và dữ liệu tương ứng.

## 8. Confinement và interface

### 8.1. Strict, classic và devmode

| Chế độ | Ý nghĩa quản trị cần nhớ |
| --- | --- |
| strict | Truy cập bị giới hạn theo sandbox và các interface áp dụng |
| classic | Quyền tiếp cận host rộng hơn, tương tự cách phần mềm truyền thống dùng tài nguyên theo quyền tiến trình |
| devmode | Chế độ phục vụ phát triển/chẩn đoán với giới hạn được nới, không đại diện bảo vệ strict |

Classic không tự biến tiến trình người dùng thành root; quyền Unix của tiến trình vẫn có ý nghĩa. Tuy vậy, không được suy mọi snap đều có cùng mức cô lập chỉ vì cùng dùng định dạng .snap.

Không thêm --classic hoặc --devmode để chữa một lỗi truy cập mà chưa hiểu yêu cầu. Hành vi được mô tả trong [Snap confinement](https://snapcraft.io/docs/explanation/security/snap-confinement/).

### 8.2. Interface cấp quyền theo kiểu tài nguyên

Interface nối nhu cầu của snap với tài nguyên được cung cấp bởi host hoặc snap khác. Cách diễn đạt thường dùng là plug và slot.

```bash
snap connections ten-snap
```

Cần đọc cả interface và trạng thái kết nối, không chỉ thấy một tên như network rồi cho rằng nó đã được kết nối.

Một số kết nối tự động theo chính sách; một số cần người quản trị thực hiện rõ. Việc ứng dụng không đọc được một đường dẫn có thể là confinement, quyền Unix hoặc logic ứng dụng; phải phân biệt.

Bài không yêu cầu connect/disconnect. Không cấp thêm quyền chỉ để làm một thông báo lỗi biến mất.

### 8.3. Không phải máy ảo bảo mật tuyệt đối

Strict confinement dùng các khả năng của host. Tính năng và mức hỗ trợ có thể khác trên kernel/phân phối khác.

Một permission được cấp cho snap vẫn cho phép ứng dụng sử dụng tài nguyên đó trong phạm vi tương ứng. Không diễn giải “sandbox” thành ứng dụng không thể làm điều ngoài mong muốn với dữ liệu đã được cấp quyền.

## 9. Payload chỉ đọc và dữ liệu ghi được

Các đường dẫn điển hình trên Ubuntu:

| Vị trí | Vai trò |
| --- | --- |
| /var/lib/snapd/snaps/ | Archive các revision do snapd quản lý |
| /snap/<tên>/<revision>/ | Nội dung revision được mount chỉ đọc |
| /snap/<tên>/current | Liên kết tới revision hiện hành trên host |
| /var/snap/<tên>/<revision>/ | Dữ liệu hệ thống gắn revision |
| /var/snap/<tên>/common/ | Dữ liệu hệ thống dùng chung qua các revision |
| ~/snap/<tên>/<revision>/ | Dữ liệu người dùng gắn revision |
| ~/snap/<tên>/common/ | Dữ liệu người dùng dùng chung |
| /var/lib/snapd/snapshots/ | Snapshot do snapd quản lý |

Trong môi trường chạy, các biến như SNAP, SNAP_DATA, SNAP_COMMON, SNAP_USER_DATA và SNAP_USER_COMMON giúp ứng dụng tham chiếu đúng vị trí. Không ép mọi snap phải tạo đủ mọi thư mục ngay khi chưa dùng dữ liệu đó.

Đường dẫn và quy tắc dữ liệu được mô tả trong [Data locations](https://snapcraft.io/docs/reference/administration/data-locations/).

Một mount SquashFS hiện 100% dung lượng trong df có thể là bình thường với ảnh chỉ đọc. Nó khác với việc filesystem chứa /var hết chỗ.

Revision cũ, snapshot và cache có mục đích khác nhau. Không xóa file hoặc thư mục quản trị trực tiếp để dọn dung lượng; dùng thao tác quản lý phù hợp sau khi xác định dữ liệu nào cần giữ.


## 10. Luồng cài đặt và cập nhật dưới góc nhìn vận hành

### 10.1. Khi yêu cầu cài một snap từ Store

Một chuỗi khái quát:

```text
Yêu cầu tên snap và channel
        ↓
snapd xác định bản phù hợp và các prerequisite
        ↓
Lấy artifact cùng dữ liệu xác thực cần thiết
        ↓
Chuẩn bị nội dung mount, môi trường và profile
        ↓
Thực hiện các bước hook/tích hợp theo package
        ↓
Công bố trạng thái đã cài, command và dịch vụ tương ứng
```

Các bước được ghi nhận qua change/task. Tùy snap và trạng thái nền, có thể cần tải thêm base hoặc content snap.

Không áp một thứ tự chi tiết cố định cho mọi phiên bản snapd chỉ từ sơ đồ khái quát. Khi lỗi, task thực tế cho biết bước nào thất bại.

### 10.2. Khi một ứng dụng chạy

Lệnh ứng dụng hoặc snap run sử dụng môi trường thực thi đã được chuẩn bị, gồm payload/base, profile và dữ liệu thích hợp. Ứng dụng là tiến trình trên host, không phải một lần tải/cài mới ở mỗi lần chạy.

Không nhầm command do snap cung cấp với daemon snapd. Một command có thể kết thúc nhanh, trong khi snapd tiếp tục quản lý nhiều snap khác.

Với snap có dịch vụ, đọc:

```bash
snap services ten-snap
```

Unit dịch vụ do snapd tích hợp với systemd cần được quản lý theo cơ chế Snap tương ứng. Không chỉnh file unit sinh ra để tránh một lỗi cấu hình ứng dụng chưa xác định. Tham khảo [Control services](https://snapcraft.io/docs/how-to-guides/manage-snaps/control-services/).

### 10.3. Khi refresh

Refresh có thể đưa một revision mới vào sử dụng và xử lý các bước dữ liệu/dịch vụ theo cơ chế snap cùng hooks của ứng dụng.

Do dữ liệu còn tồn tại ngoài payload chỉ đọc, đổi revision không đồng nghĩa mọi trạng thái nghiệp vụ được đặt lại. Revert cũng không phải cam kết rollback database hay mọi tài nguyên bên ngoài.

Trong vận hành, cần kiểm tra compatibility và cách phục hồi của ứng dụng, thay vì chỉ dựa vào việc snapd giữ revision trước. Cơ chế thời gian và điều khiển refresh được mô tả trong [Manage updates](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Bài này không yêu cầu refresh thủ công toàn máy. Tự động cập nhật có thể khiến dữ liệu quan sát ở hai thời điểm khác nhau; ghi timestamp và revision để đối chiếu.

## 11. So sánh phạm vi quản lý với APT

| Câu hỏi | APT/dpkg | Snap |
| --- | --- | --- |
| Phần mềm được ghi nhận ở đâu? | Cơ sở dữ liệu package DEB | Trạng thái do snapd quản lý |
| Artifact điển hình | .deb | .snap và dữ liệu xác thực liên quan |
| Lựa chọn bản phát hành | Version, nguồn, priority, hold/pin | Revision và luồng channel/các chính sách Snap |
| Thư viện | Nhiều dependency dùng chung ở host | Đóng kèm cùng base/content/runtime theo cách gói |
| Payload | Thường triển khai vào cây filesystem host theo package | Ảnh revision được mount chỉ đọc |
| Công cụ đọc ban đầu | dpkg-query, apt-cache policy | snap list, snap info |
| Cập nhật ứng dụng | Giao dịch qua hệ APT/dpkg | Refresh do snapd quản lý |

Đây là bảng định hướng, không phải tuyên bố một cơ chế luôn phù hợp hơn cơ chế kia. Quyết định triển khai còn tùy nhà phát hành, yêu cầu ứng dụng, dữ liệu và chính sách vận hành.

apt-mark hold trên một package DEB không phải cách giữ revision của ứng dụng Snap. Ngược lại, thay channel của snap không đổi pin của thư viện host.

Một tên ứng dụng có thể xuất hiện ở nhiều cơ chế. Hỏi “đang chạy bản nào?” bằng đường dẫn thực, metadata và công cụ quản lý tương ứng, không chỉ bằng tên quen thuộc.

## 12. Thực hành phần đọc: kiểm kê nền

### 12.1. Xác nhận môi trường

Chạy trong VM Ubuntu:

```bash
cat /etc/os-release
uname -r
command -v snap
snap version

systemctl status snapd.socket snapd.service --no-pager
snap debug confinement
```

Nếu snap chưa có hoặc daemon không truy cập được, dừng nhánh cài thử. Không cài/gỡ snapd ngẫu nhiên để làm mọi dòng giống bài.

snap debug confinement là dữ kiện hỗ trợ về nền tảng. Nếu môi trường báo partial hoặc có lỗi, ghi lại và tìm nguyên nhân; đừng tự hiểu nó là nền strict hoàn chỉnh để suy các kết luận bảo mật của VM chuẩn.

systemctl status có thể trả khác 0 ở một số trạng thái. Đọc lỗi và kết quả CLI cùng socket, không dùng riêng exit code để kết luận toàn bộ hệ thống Snap hỏng.

### 12.2. Kiểm kê snaps, change và dịch vụ

```bash
snap list
snap list --all
snap changes
snap services
```

Đọc các câu hỏi khác nhau:

- list: bản cài được báo ở thời điểm quan sát.
- list --all: có thêm các revision được giữ, gồm bản không hiện hành.
- changes: lịch sử/thay đổi được snapd ghi nhận.
- services: các dịch vụ do snap cung cấp, không phải mọi tiến trình Linux.

Một dòng disabled trong list --all có thể là revision không còn hiện hành, không đồng nghĩa cả ứng dụng đã bị gỡ khỏi máy.

Một snap CLI không có daemon có thể không có dòng dịch vụ. Đây không phải bằng chứng install thất bại.

### 12.3. Chọn một dòng để giải thích

Lấy một snap đã có, đọc theo tên đúng từ list:

```text
snap info --verbose <tên-đã-xác-minh>
snap connections <tên-đã-xác-minh>
```

Dấu <...> là chỗ giữ chỗ, cần thay trước khi chạy. Ghi installed revision, version, tracking, publisher và thông tin confinement.

Trường base nếu được hiển thị là đầu mối runtime. Khi không thấy, không suy ngay “snap này không có bất kỳ prerequisite nào”. Metadata lịch sử, loại snap và bản công cụ có thể khác; xem revision thực đang cài.

Không connect/disconnect hay đổi channel trong phần đọc này.

## 13. Nhánh cài thử hello-world trên VM

### 13.1. Điều kiện trước cài

hello-world là snap mẫu để quan sát các lớp, không phải ứng dụng nghiệp vụ. Đối chiếu listing hiện tại tại [Hello World trên Snap Store](https://snapcraft.io/hello-world) và output snap info trước khi cài.

Chỉ làm khi:

- snapd đã phản hồi bình thường và nền VM phù hợp.
- hello-world chưa cài và không còn dữ liệu cùng tên cần bảo toàn.
- Có dung lượng cho snap cùng base/prerequisite nếu thiếu.
- Không có change đang chạy cần được xử lý trước.
- Có snapshot VM nếu cần quay lại đúng ảnh ban đầu.

Không thay ứng dụng mẫu bằng snap có service hoặc dữ liệu sản xuất.

### 13.2. Preflight không ghi đè trạng thái cũ

```bash
sudo -v

bash <<'CHECK'
if [ "$(id -u)" -eq 0 ]; then
    printf 'STOP: dùng tài khoản thường cho phần quan sát ứng dụng.\n' >&2
    exit 1
fi

if ! command -v snap >/dev/null; then
    printf 'STOP: chưa có snap CLI trong môi trường này.\n' >&2
    exit 1
fi

if ! snap list >/dev/null; then
    printf 'STOP: chưa đọc được trạng thái snapd.\n' >&2
    exit 1
fi

if snap list hello-world >/dev/null 2>&1; then
    printf 'STOP: hello-world đã cài từ trước, không dùng cho chu trình bài.\n' >&2
    exit 1
fi

for path in \
    "$HOME/snap/hello-world" \
    /var/snap/hello-world \
    /snap/hello-world
do
    if sudo test -e "$path" || sudo test -L "$path"; then
        printf 'STOP: còn đường dẫn cùng tên cần xác minh: %s\n' \
            "$path" >&2
        exit 1
    fi
done

printf 'PREFLIGHT PASS\n'
CHECK
```

Chỉ tiếp tục khi có PASS. Không xóa các đường dẫn trùng để ép qua kiểm tra; chúng có thể thuộc lần sử dụng trước cần được giữ.

Preflight không thay việc đọc changes và dữ liệu VM. Nếu có thao tác quản trị khác đồng thời, chờ trạng thái phù hợp trước khi cài.

### 13.3. Ghi baseline

```bash
lab_snap_notes=$(mktemp -d "$HOME/lab-snap-architecture.XXXXXX")
```

Xác nhận thư mục được tạo thành công, biến không rỗng, rồi lưu:

```bash
snap version > "$lab_snap_notes/snap-version.txt"
snap list --all > "$lab_snap_notes/list.before.txt"
snap changes > "$lab_snap_notes/changes.before.txt"
snap saved > "$lab_snap_notes/snapshots.before.txt"

printf 'Thư mục ghi chép: %s\n' "$lab_snap_notes"
```

Đọc nội dung hoặc lỗi từng lệnh. Ghi chép không phải backup dữ liệu toàn bộ snaps và không thay snapshot VM.

Không lưu env toàn bộ để chẩn đoán: môi trường shell có thể chứa token hoặc thông tin riêng không cần cho kiến trúc.

### 13.4. Đọc thông tin Store trước cài

```bash
snap info --verbose hello-world
```

Xác nhận đúng snap mẫu, publisher dự định, channel stable cần dùng và thông tin confinement phù hợp. Nếu listing hiện tại khác dữ liệu mong đợi, hoặc yêu cầu classic/devmode xuất hiện ngoài dự tính, dừng để xác minh.

Không thêm cờ nới quyền khi chưa rõ. Không cố định version/revision từ một ảnh chụp cũ của bài; Store có thể thay đổi theo thời gian.

### 13.5. Cài đúng snap mẫu

```bash
sudo snap install hello-world --channel=latest/stable
```

Lệnh có thể cần tải thêm prerequisite. Đọc output thay vì đoán mọi dòng mới trong snap list đều là một ứng dụng do bạn chủ động chọn.

Nếu channel hoặc architecture không có bản phù hợp, ghi nguyên lỗi và dừng. Không chuyển sang edge hoặc file ngoài Store chỉ để đạt kết quả cài thành công.

Sau khi hoàn tất:

```bash
snap list hello-world
snap info --verbose hello-world
snap connections hello-world
snap services hello-world
snap changes
```

Với change cài vừa quan sát, lấy đúng ID từ changes:

```text
snap tasks <ID-change-vừa-cài>
```

Đọc trạng thái từng task và bước liên quan tới prerequisite/mount/security theo output thực. Các task có thể khác tên hoặc số lượng giữa các phiên bản.

Nếu install lỗi giữa chừng, không tuyên bố thành công chỉ vì list có một dòng liên quan. Đọc task và trạng thái cuối.

## 14. Quan sát mount, metadata và base

### 14.1. Xác định revision mount trên host

Trên Ubuntu của bài:

```bash
ls -ld -- /snap/hello-world/current
lab_snap_mount=$(readlink -f -- /snap/hello-world/current)
printf 'Mount revision: %s\n' "$lab_snap_mount"
```

Chỉ dùng biến ở bước sau khi đường dẫn tồn tại và trỏ đúng cây /snap/hello-world/ của lần thử. Nếu môi trường dùng bố trí khác, dừng để xác định thực tế; không tạo symlink mới để giả lập kết quả.

```bash
findmnt -T "$lab_snap_mount" -o TARGET,SOURCE,FSTYPE,OPTIONS
sed -n '1,200p' "$lab_snap_mount/meta/snap.yaml"
```

Cần nhận diện filesystem/payload chỉ đọc và metadata của revision đang mount. Metadata này phù hợp để trả lời “revision cục bộ khai báo gì”, khác catalog hiện tại của Store.

Không chỉnh file, chmod hoặc thử ghi vào payload để chứng minh nó chỉ đọc. Các cờ mount cùng thiết kế đã đủ cho mục tiêu quan sát.

### 14.2. Đọc quan hệ runtime từ metadata thật

Tìm các field như name, version, type, base, confinement và apps nếu revision cung cấp chúng. Đừng mặc định mọi field đều xuất hiện hoặc cùng bố trí ở mọi snap.

Nếu có base rõ ràng, lấy đúng tên đó và xem bằng lệnh đọc:

```text
snap list <base-đọc-được>
snap info --verbose <base-đọc-được>
```

Không gõ nguyên dấu <...>. Nếu field base vắng mặt, ghi “không có field base tường minh trong metadata đã đọc” và xác minh cơ chế tương thích/loại snap; không kết luận ứng dụng không cần runtime.

Bài không bắt buộc hello-world hiện tại phải dùng một base cố định. Giá trị cần quan sát ở revision được Store thực sự cung cấp.

### 14.3. Đối chiếu trước và sau

```bash
snap list --all > "$lab_snap_notes/list.after-install.txt"
diff -u -- \
    "$lab_snap_notes/list.before.txt" \
    "$lab_snap_notes/list.after-install.txt"
```

diff trả 1 khi có khác biệt là bình thường. Dòng mới có thể là hello-world, base hoặc prerequisite liên quan. Một refresh đồng thời cũng có thể làm revision của snap khác đổi; dùng changes và thời điểm để phân biệt.

Không gọi mọi dòng thay đổi là dependency do bài cài nếu chưa có bằng chứng.

## 15. Quan sát môi trường thực thi

### 15.1. Chạy qua snap

Dùng tài khoản thường:

```bash
snap run hello-world
```

Kỳ vọng chương trình mẫu thực thi và kết thúc. Câu chữ hoặc command phụ có thể khác theo revision; đọc commands trong snap info.

Không thêm sudo chỉ vì ứng dụng không chạy. Một lỗi quyền, runtime hoặc confinement cần được phân tích trước; đổi danh tính có thể làm dữ liệu đi vào ngữ cảnh khác.

### 15.2. Vào shell quan sát của snap mẫu

```bash
snap run --shell hello-world
```

Trong shell vừa mở, chỉ in các biến cần cho bài:

```bash
printf 'SNAP_NAME=%s\n' "$SNAP_NAME"
printf 'SNAP_REVISION=%s\n' "$SNAP_REVISION"
printf 'SNAP_VERSION=%s\n' "$SNAP_VERSION"
printf 'SNAP=%s\n' "$SNAP"
printf 'SNAP_DATA=%s\n' "$SNAP_DATA"
printf 'SNAP_COMMON=%s\n' "$SNAP_COMMON"
printf 'SNAP_USER_DATA=%s\n' "$SNAP_USER_DATA"
printf 'SNAP_USER_COMMON=%s\n' "$SNAP_USER_COMMON"
```

Sau khi ghi nhận, thoát shell:

```bash
exit
```

exit ở đây chỉ rời shell quan sát, không gỡ snap hoặc kết thúc daemon snapd.

Cơ chế shell và biến môi trường được mô tả trong [Environment variables](https://snapcraft.io/docs/reference/development/environment-variables/).

Đối chiếu revision cùng đường dẫn với lần đọc host. Nếu auto-refresh vừa diễn ra, dữ liệu có thể thuộc hai thời điểm; ghi đúng timeline thay vì ép mọi giá trị phải khớp một ảnh chụp cũ.

### 15.3. Không biến quan sát thành phép thử quyền rộng

Bài không yêu cầu đọc credential, ghi vào /etc, kết nối interface mới hoặc thử truy cập thiết bị. Mục tiêu là nhận ra môi trường ứng dụng khác một shell host thông thường.

Không suy quyền truy cập chỉ từ việc biến chứa một đường dẫn. Đường dẫn có thể chưa có dữ liệu, và quyền Unix/confinement vẫn được áp dụng khi truy cập.

Một chương trình đơn giản chạy được không chứng minh mọi ứng dụng Snap đều có đủ display, âm thanh, GPU hoặc mạng. Những ứng dụng đó cần điều kiện riêng.

## 16. Kết thúc nhánh thực hành

Chỉ gỡ hello-world nếu chính bài đã cài mới, không dùng nó cho việc khác và đã thoát shell quan sát:

```bash
sudo snap remove hello-world
```

Trên Ubuntu thông thường, thao tác remove có thể tạo snapshot dữ liệu tự động theo chính sách hệ thống. Bài giữ cơ chế mặc định, không dùng --purge để bỏ qua lưu dữ liệu.

Đọc lại:

```bash
snap list hello-world
snap changes
snap saved

snap list --all > "$lab_snap_notes/list.after-remove.txt"
```

list báo hello-world không còn cài có thể đi kèm mã trả về khác 0, đây là kết quả dự kiến. Kiểm tra change remove đã hoàn tất.

Nếu snapshot xuất hiện, đọc ID/tên thực và phân biệt với snapshot có từ trước. Không dùng forget hàng loạt và không xóa thư mục snapshot bằng tay để làm máy trông sạch.

Giữ ghi chép trong home. Base hoặc prerequisite được thêm có thể còn, không tự gỡ vì không thấy command người dùng. Muốn quay lại đúng ảnh máy trước bài có thể dùng snapshot VM đã chuẩn bị.

Nếu hello-world đã có từ trước, toàn bộ nhánh cài/gỡ phải được bỏ qua; chỉ đọc dữ liệu hiện có và không gọi remove.

## 17. Chẩn đoán theo lớp kiến trúc

| Triệu chứng | Lớp nên xác minh trước | Bằng chứng hữu ích |
| --- | --- | --- |
| Không có lệnh snap | Môi trường host/PATH và phần client | command -v, trạng thái package host |
| CLI không liên lạc được daemon | Socket/service cục bộ | snap version, systemctl status, log snapd |
| Tìm snap hoặc cài báo lỗi từ Store | Mạng, catalog, channel/architecture hoặc tài khoản theo tình huống | snap info và lỗi nguyên văn |
| Cài kẹt ở một bước | Change/task cụ thể | snap changes, snap tasks ID |
| Base/prerequisite chưa sẵn sàng | Quan hệ runtime và bước tải/cài liên quan | Metadata revision, list, task |
| Ứng dụng không đọc được file | Quyền Unix, confinement, interface và đường dẫn | connections, log lỗi ứng dụng |
| Chương trình không xuất hiện trong services | Có thể không cung cấp daemon | commands/apps và metadata |
| Có nhiều core*/base | Tập ứng dụng dùng nhiều runtime | Metadata/kết nối, không xóa theo tên |
| Mount SquashFS báo đầy | Có thể là ảnh chỉ đọc bình thường | findmnt, filesystem chứa /var và dung lượng thật |
| Version ứng dụng không đổi sau apt upgrade | Hai cơ chế quản lý khác nhau | dpkg versus snap list/tracking |
| Store không truy cập được nhưng app vẫn chạy | Payload/runtime cục bộ còn đủ cho chức năng đó | Lần chạy cụ thể và yêu cầu mạng của app |
| Cài thành công nhưng chức năng lỗi | Lớp ứng dụng, dữ liệu, thiết bị và môi trường | Kiểm tra nghiệp vụ riêng |

Một quy trình ngắn:

1. Ghi tên snap/command, revision, thời điểm và lỗi nguyên văn.
2. Hỏi daemon có phản hồi không, rồi mới tách lỗi Store khỏi lỗi cục bộ.
3. Nếu là thao tác quản lý, đọc change và task của đúng yêu cầu.
4. Nếu là thực thi, xem payload/runtime, quyền và dữ liệu.
5. Chỉ thay cấu hình hay quyền khi đã có nguyên nhân.
6. Kiểm tra lại đúng chức năng đã lỗi.

Không xóa state của snapd, unmount revision, chép đè base hoặc gỡ daemon làm bước chẩn đoán đầu tiên.

Nếu cần log daemon trên Ubuntu:

```bash
journalctl -u snapd.service --since '-10 min' --no-pager
```

Quyền đọc log phụ thuộc máy. Chỉ dùng sudo khi cần cho phạm vi chẩn đoán được phép; không mở rộng quyền đọc toàn hệ thống chỉ để làm ví dụ.

## 18. Tình huống tự đối chiếu

### 18.1. “Tôi có Ubuntu 24.04, tại sao lại có core22?”

Có thể một snap được đóng gói cho base core22. Base là môi trường runtime của snap, không phải bản phát hành host đang boot.

Cần đọc snap nào dùng base đó và metadata tương ứng. Không nâng/xóa base tùy ý để mọi tên trên máy cùng có số 24.

### 18.2. “Tắt App Center rồi, vì sao vẫn có refresh?”

App Center là giao diện người dùng. snapd và cơ chế quản lý cập nhật tồn tại ở lớp khác.

Quan sát trạng thái refresh và daemon. Không suy đóng một cửa sổ GUI là đã dừng mọi cập nhật của hệ thống.

### 18.3. “Strict snap không thấy một file, vậy chmod 777 sẽ sửa?”

Có thể vấn đề không nằm ở quyền Unix mà ở đường dẫn/confinement hoặc interface. Đổi quyền rộng có thể không giải được và làm dữ liệu bị truy cập ngoài ý định ở host.

Đọc lỗi, xác định vị trí dữ liệu và quyền thực cần. Không dùng chế độ classic/devmode như cách sửa mặc định.

### 18.4. “Ứng dụng tự chứa, sao lần cài đầu tải nhiều hơn một snap?”

snapd có thể cần base hoặc thành phần runtime dùng chung. Tính tự chứa của package ứng dụng không loại bỏ mọi prerequisite.

Đọc task và list trước/sau. Đừng gán mọi download nền cho ứng dụng mẫu nếu một refresh khác đang chạy cùng lúc.

### 18.5. “Revert revision là phục hồi toàn bộ dữ liệu?”

Payload và dữ liệu có vòng đời khác nhau; ứng dụng còn có thể dùng database, dịch vụ hoặc file bên ngoài.

Cần quy trình backup/restore của ứng dụng và tài liệu snapshot/revert tương ứng. Một revision cũ còn trên đĩa chưa đủ chứng minh dữ liệu từ bản mới đọc được bởi bản cũ.

## 19. Bài tập tự kiểm tra

### 19.1. Câu hỏi

1. Lệnh snap, daemon snapd và một tệp .snap có phải cùng một thứ không?
2. Snapcraft có bắt buộc có trên máy chỉ để chạy một snap đã được xuất bản không?
3. Base core22 có nghĩa host phải boot kernel Ubuntu 22.04 riêng cho ứng dụng đó không?
4. Vì sao nhiều base cùng tồn tại chưa đủ chứng minh máy có package dư?
5. Một snap “tự chứa” có chắc không cần base, content hoặc dịch vụ host không?
6. Version hiển thị giống nhau có chứng minh hai revision là cùng một artifact không?
7. stable có nghĩa ứng dụng chắc chắn phù hợp với mọi môi trường sản xuất không?
8. Dấu verified của publisher có thay việc đánh giá ứng dụng/quyền cần dùng không?
9. Mọi snap đều có một daemon phải hiện trong snap services không?
10. Có nên sửa file dưới /snap/<tên>/<revision> để cấu hình bền vững không?
11. apt-mark hold một DEB cùng tên có giữ revision của ứng dụng Snap không?
12. Store tạm không truy cập được có chắc mọi snap đã cài đều không thể chạy không?
13. chmod rộng có bảo đảm vượt được một lỗi do confinement không?
14. Một mount ảnh SquashFS hiện 100% có tự chứng minh filesystem chứa dữ liệu người dùng đã hết chỗ không?

### 19.2. Gợi ý đối chiếu

1. Không. CLI gửi yêu cầu/khởi chạy, daemon quản lý, artifact mang nội dung cùng metadata.
2. Không. Snapcraft phục vụ xây dựng/xuất bản; môi trường chạy dùng các thành phần tương ứng của Snap.
3. Không. Base cung cấp runtime, không phải một kernel VM riêng.
4. Ứng dụng khác nhau có thể khai báo runtime khác nhau hoặc dùng chung base.
5. Không. Nó vẫn có các điều kiện runtime và tài nguyên ngoài payload riêng.
6. Không. Revision có thể thay artifact dù version hiển thị giữ nguyên.
7. Không. Đó là luồng phát hành theo chính sách publisher, còn cần kiểm thử theo mục đích.
8. Không. Nó là dữ kiện về publisher, không phải bảo đảm mọi hành vi ứng dụng.
9. Không. Nhiều snap chỉ cung cấp command hoặc tài nguyên.
10. Không. Payload được quản lý chỉ đọc; dùng cấu hình/dữ liệu đúng vị trí.
11. Không. Hai cơ chế quản lý có trạng thái và chính sách riêng.
12. Không. App có đủ điều kiện cục bộ có thể chạy; chức năng tự cần Internet vẫn có thể lỗi.
13. Không. Cần phân biệt DAC, confinement, interface và đường dẫn; không đổi quyền tùy tiện.
14. Không. Ảnh chỉ đọc khác filesystem ghi được chứa archive/dữ liệu.

### 19.3. Bài tập vẽ luồng

Xét tình huống giả định độc lập:

```text
Ứng dụng sample-app chưa cài.
Revision được chọn cần base-runtime, máy chưa có base-runtime.
Store truy cập được; host hỗ trợ confinement phù hợp.
Ứng dụng cung cấp một command và không có daemon.
```

Hãy vẽ luồng từ lệnh cài tới lần chạy đầu, rồi nêu ba bằng chứng cần đọc trên máy.

Tự đối chiếu: CLI gửi yêu cầu quản lý tới snapd; daemon xác định bản và prerequisite, lấy artifact/dữ liệu xác thực, chuẩn bị runtime/profile/tích hợp; sau thành công command chạy trong môi trường tương ứng. Cần list/info cho bản cài, change/task cho tiến trình cài, cùng metadata/mount hoặc biến môi trường cho runtime. Không yêu cầu phải có service sample-app trong services.

Biến thể riêng: nếu Store không truy cập được trước khi tải prerequisite, lần cài có thể không hoàn tất. Đây khác tình huống Store lỗi sau khi ứng dụng và runtime đã được cài đủ. Không trộn hai thời điểm thành một kết luận “Snap luôn cần Store cho mỗi lần chạy”.

## 20. Tiêu chí hoàn thành

Bạn hoàn thành khi mô tả được vai trò từng lớp và chọn đúng dữ liệu để chẩn đoán một lỗi cài hoặc chạy.

Trong nhánh thực hành, cần có baseline, thông tin publisher/channel, trạng thái cài cùng task, metadata/mount của revision và các đường dẫn môi trường chạy. Nếu base không hiện tường minh, ghi đúng giới hạn quan sát thay vì bịa giá trị cố định.

Kết thúc bằng việc chỉ gỡ snap mẫu do bài đã cài mới, giữ dữ liệu ghi chép/snapshot theo cơ chế quản lý và không tự dọn base. Kiến trúc được hiểu đúng khi bạn phân biệt được artifact, runtime, daemon, nguồn phân phối và dữ liệu ứng dụng.
