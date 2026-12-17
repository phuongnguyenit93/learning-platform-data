# So sánh gói DEB, RPM, Snap, Flatpak và AppImage

Một ứng dụng Linux có thể được phát hành dưới dạng DEB, RPM, Snap, Flatpak hoặc AppImage. Chọn định dạng không chỉ quyết định lệnh cài: nó còn quyết định ai quản lý phụ thuộc, cách cập nhật, mức tích hợp với hệ thống và nơi cần kiểm tra khi ứng dụng gặp lỗi.

Trong chương Bản phân phối, bài này dùng Ubuntu làm môi trường đối chiếu. Mục tiêu là hiểu năm mô hình phân phối, chọn đúng nguồn cho công việc trên máy trạm hoặc máy chủ, và biết kiểm tra một ứng dụng đang được quản lý bằng cơ chế nào. Các bước thực hành chủ yếu chỉ đọc, không yêu cầu cài đủ năm công nghệ vào một máy.

## 1. Phân biệt định dạng, công cụ và nguồn phần mềm

Ba câu hỏi sau cần được tách riêng:

1. **Phần mềm được đóng gói theo mô hình nào?** DEB, RPM, Snap, Flatpak hay AppImage.
2. **Công cụ nào quản lý nó?** Ví dụ dpkg/APT, RPM/DNF/Zypper, snapd, Flatpak hoặc công cụ của nhà phát hành.
3. **Ai cung cấp và bảo trì bản cụ thể?** Kho Ubuntu, kho nhà cung cấp, người đóng gói cộng đồng hoặc trang tải của dự án.

Cùng một định dạng có thể đến từ các nguồn có mức tin cậy và chính sách bảo trì khác nhau. Một ứng dụng nổi tiếng được đóng gói lại bởi bên thứ ba không mặc nhiên có cùng hỗ trợ với bản do nhà phát triển cung cấp.

Đuôi tệp cũng chưa nói hết mô hình. DEB và RPM là định dạng gói hệ thống; Snap và Flatpak bao gồm cả cơ chế phân phối, runtime và quản lý; AppImage thường được giao dưới dạng một tệp ứng dụng có thể thực thi. Vì vậy, so sánh chúng cần dựa vào **vòng đời ứng dụng**, không chỉ xem tệp nào dễ tải nhất.

## 2. Bảng so sánh tổng quát

| Tiêu chí | DEB | RPM | Snap | Flatpak | AppImage |
| --- | --- | --- | --- | --- | --- |
| Môi trường phổ biến | Debian, Ubuntu và các hệ liên quan | RHEL/Fedora, SUSE và các hệ liên quan | Nhiều Linux có snapd và khả năng hỗ trợ phù hợp | Máy trạm Linux có Flatpak | Linux đáp ứng yêu cầu của từng AppImage |
| Công cụ thường dùng | APT, dpkg | DNF hoặc Zypper ở cấp cao; RPM ở lớp nền | `snap`, dịch vụ snapd | `flatpak` và phần tích hợp desktop | Tệp thực thi; có thể dùng công cụ tích hợp riêng |
| Phụ thuộc | Thường khai báo và chia sẻ qua gói hệ thống | Thường khai báo và chia sẻ qua gói hệ thống | Đóng kèm nhiều thành phần; có thể dùng base/content snap | Runtime dùng chung cùng thành phần đóng kèm ứng dụng | Đóng kèm nhiều thành phần nhưng vẫn có yêu cầu từ host |
| Phạm vi quản lý thường gặp | Tích hợp cấp hệ thống | Tích hợp cấp hệ thống | Ứng dụng và dịch vụ do snapd quản lý | Cài theo người dùng hoặc toàn hệ thống | Thường chạy trong quyền của người dùng |
| Cập nhật | Qua kho APT nếu nguồn có phiên bản mới; tệp tải riêng cần xét nguồn cập nhật | Qua kho phù hợp; tệp tải riêng cần xét nguồn cập nhật | Cơ chế refresh của snapd, theo kênh và chính sách | Qua remote và công cụ Flatpak hoặc frontend | Tùy ứng dụng và công cụ cập nhật, không có bảo đảm chung |
| Sandbox mặc định theo định dạng | Không có sandbox ứng dụng chỉ do là DEB | Không có sandbox ứng dụng chỉ do là RPM | Tùy confinement, cần phân biệt strict và classic | Có mô hình sandbox nhưng quyền cụ thể có thể rộng | Không tự có sandbox chỉ vì là AppImage |
| Tích hợp nền hệ điều hành | Phù hợp quản lý thành phần hệ thống của họ Debian | Phù hợp quản lý thành phần hệ thống của họ RPM tương ứng | Có mô hình cho ứng dụng và dịch vụ; phạm vi tùy loại snap | Tập trung ứng dụng desktop | Thường dùng cho ứng dụng tự chứa, không thay quản lý nền OS |
| Điểm cần kiểm tra | Đúng bản phát hành, kiến trúc, kho và phụ thuộc | Đúng bản phân phối, phiên bản, kiến trúc và kho | Nhà phát hành, kênh, confinement và interfaces | Remote, app ID, runtime và quyền | Nguồn tải, tương thích, quyền chạy và cơ chế cập nhật |

Các ô mô tả mô hình phổ biến, không phải lời hứa cho mọi ứng dụng. Ví dụ một ứng dụng DEB có thể tự dùng sandbox bên trong, còn một Flatpak có thể được cấp quyền truy cập nhiều tài nguyên host.

## 3. DEB: tích hợp với hệ quản lý gói Debian/Ubuntu

### 3.1. Thành phần và trách nhiệm của công cụ

Một gói `.deb` chứa nội dung được cài cùng metadata và có thể có script phục vụ cài đặt, nâng cấp hoặc gỡ bỏ. Phụ thuộc được mô tả bằng quan hệ giữa các gói.

- **dpkg** thực hiện thao tác trên gói và duy trì cơ sở dữ liệu trạng thái cài đặt.
- **APT** làm việc với các nguồn gói, chọn phiên bản và giải quyết phụ thuộc ở cấp cao hơn.
- **Kho gói** cung cấp metadata và các phiên bản mà APT có thể sử dụng.

Trên Ubuntu, APT là công cụ phù hợp cho các thao tác quản lý DEB thông thường. [Hướng dẫn quản lý gói Ubuntu](https://ubuntu.com/server/docs/package-management/) mô tả vai trò này và cách cài gói cục bộ.

### 3.2. Ưu điểm và điều kiện đi kèm

DEB từ nguồn phù hợp tích hợp tốt với nền Ubuntu: tệp, thư viện, dịch vụ và cập nhật có thể được quản lý trong cùng hệ thống. Chia sẻ thư viện giúp tránh đóng nhiều bản sao trong mỗi ứng dụng, nhưng cũng tạo quan hệ phụ thuộc vào phiên bản thư viện của bản phát hành.

Vì vậy:

- Một DEB cho Debian không tự nhiên phù hợp mọi Ubuntu.
- Một DEB cho Ubuntu phiên bản mới có thể cần thư viện không có trong bản cũ.
- Cùng một ứng dụng có thể chia thành nhiều gói, như phần thực thi, thư viện và tài liệu.
- Script cài đặt có thể chạy với quyền cao; tệp DEB tải từ trang lạ không chỉ là một kho tệp vô hại.

### 3.3. Cài tệp cục bộ không đồng nghĩa có nguồn cập nhật lâu dài

Ví dụ cú pháp minh họa, chỉ dùng khi đã có tệp đáng tin và đúng hệ thống:

```bash
sudo apt install ./ten-ung-dung.deb
```

Dấu `./` chỉ rõ đây là đường dẫn tệp cục bộ. APT có thể tìm phụ thuộc từ các kho đã cấu hình, nhưng không thể tự giải quyết một phụ thuộc không tồn tại hoặc mâu thuẫn với nền hệ thống.

Sau cài đặt, cần biết phiên bản mới sẽ đến từ đâu. Một số gói bổ sung kho nhà phát hành, một số không. Không mặc định mọi DEB tải thủ công đều tự được cập nhật chỉ vì máy vẫn chạy `apt upgrade`.

## 4. RPM: cùng định dạng chưa chắc cùng hệ đích

RPM là định dạng và hệ công cụ được nhiều bản phân phối sử dụng. Gói chứa metadata, nội dung, quan hệ phụ thuộc và có thể có scriptlet. [Tài liệu RPM về spec](https://rpm.org/docs/latest/manual/spec.html) mô tả các trường phụ thuộc như `Requires` và các chặng xử lý liên quan.

DNF thường được dùng ở cấp quản lý kho trên Fedora/RHEL; Zypper thường được dùng trên SUSE/openSUSE. Lệnh RPM ở lớp nền không thay thế đầy đủ mọi chức năng giải quyết phụ thuộc từ kho của các công cụ đó.

### Điều không được suy từ `.rpm`

Một RPM được tạo cho Fedora có thể không phù hợp RHEL. Một RPM cho RHEL cũng không tự nhiên dùng được trên SUSE. Những khác biệt có thể gồm:

- Tên và phiên bản phụ thuộc.
- Cấu trúc hoặc kỳ vọng về đường dẫn.
- Script tích hợp dịch vụ và cấu hình.
- Chính sách bảo mật, tính năng nền và kiến trúc CPU.

Trên Ubuntu, không nên cài RPM hoặc chuyển đổi gói như lựa chọn mặc định chỉ vì không tìm thấy DEB. Chuyển đổi hình thức không chứng minh script, phụ thuộc và nội dung đã tương thích. Trước hết cần tìm phương thức được nhà phát hành hỗ trợ cho Ubuntu hoặc chọn môi trường đúng yêu cầu.

### DEB và RPM giống nhau ở điểm nào?

Cả hai thường là cách quản lý thành phần gắn với một bản phân phối, có cơ sở dữ liệu gói và quan hệ phụ thuộc. Cả hai cũng không tự tạo sandbox cho ứng dụng chỉ bởi định dạng của gói.

Ứng dụng thường chạy với quyền người gọi hoặc tài khoản dịch vụ được cấu hình; không phải mọi ứng dụng DEB/RPM đều chạy root. Tuy nhiên, thao tác cài ở cấp hệ thống có thể thực hiện thay đổi với quyền quản trị.

## 5. Snap: ứng dụng, kênh phát hành và confinement

### 5.1. Không chỉ là một tệp nén

Snap được snapd cài và quản lý, với khái niệm revision, channel cùng cơ chế cập nhật riêng. Một snap có thể đóng kèm nhiều phụ thuộc, dùng base snap hoặc thành phần nội dung dùng chung. Không nên nói snap “không có phụ thuộc”; đúng hơn là cách phân phối phụ thuộc khác gói truyền thống.

Kênh phát hành giúp chọn một dòng hoặc mức rủi ro phù hợp mà nhà phát hành cung cấp. Một ứng dụng ở kênh stable của chính nó cũng không đồng nghĩa với bản Ubuntu stable hoặc một cam kết rằng phần mềm không có lỗi.

### 5.2. Phải phân biệt strict, classic và chế độ phát triển

- **Strict:** giới hạn truy cập tài nguyên qua mô hình confinement; các interface và kết nối liên quan quyết định nhiều khả năng được phép.
- **Classic:** truy cập tài nguyên hệ thống rộng hơn, gần cách ứng dụng truyền thống hoạt động; không mang cùng ranh giới như strict.
- **Devmode:** phục vụ phát triển và chẩn đoán chính sách; không dùng nó như cấu hình mặc định để giải quyết mọi lỗi truy cập.

[Tài liệu Snap confinement](https://snapcraft.io/docs/explanation/security/snap-confinement/) giải thích các mức này. Khi một snap không nhìn thấy vị trí tệp hoặc thiết bị, cần kiểm tra interface phù hợp trước khi thay đổi quyền rộng.

Không giải thích lỗi mọi snap bằng “sandbox”: có thể còn lỗi ứng dụng, tệp cấu hình, phiên bản, mạng hoặc phụ thuộc. Confinement là một thành phần của chẩn đoán, không phải nguyên nhân mặc định.

### 5.3. Cập nhật tách khỏi APT

Snap dùng cơ chế refresh của snapd. Cập nhật gói APT không thay thế việc kiểm tra trạng thái snap; ngược lại, refresh snap không cập nhật toàn bộ nền Ubuntu.

Có thể cấu hình lịch và các cơ chế trì hoãn phù hợp phiên bản snapd. Khi vận hành dịch vụ, cần biết cập nhật ảnh hưởng thời điểm khởi động lại ra sao và kiểm tra chính sách thật thay vì dựa vào một lịch mặc định được ghi nhớ từ trước. Xem [hướng dẫn quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Khả năng quay lại revision không phải bản sao lưu đầy đủ của mọi dữ liệu bên ngoài ứng dụng. Với workload quan trọng, vẫn cần kế hoạch dữ liệu và khả năng tương thích khi đổi phiên bản.

## 6. Flatpak: ứng dụng desktop, runtime và portal

### 6.1. Runtime là một phần của mô hình

Flatpak tách ứng dụng khỏi nhiều thư viện của bản phân phối bằng runtime và các thành phần ứng dụng đóng kèm. Runtime dùng chung có thể phục vụ nhiều ứng dụng; nhiều phiên bản runtime có thể cùng tồn tại.

Do đó, lần cài ứng dụng đầu tiên có thể phải tải thêm runtime, còn một ứng dụng sau đó có thể dùng lại runtime đã có. Không thể so kích thước một ứng dụng bằng cách nhìn duy nhất dung lượng phần ứng dụng rồi bỏ qua nền runtime. Các khái niệm này được mô tả trong [Flatpak Basic concepts](https://docs.flatpak.org/en/latest/basic-concepts.html).

### 6.2. Sandbox không có nghĩa mọi quyền đều bị chặn

Flatpak cung cấp môi trường sandbox. Ứng dụng có thể được cấp quyền tĩnh hoặc dùng **portal** để yêu cầu truy cập một tài nguyên theo luồng tương tác với desktop, chẳng hạn chọn tệp.

Cần kiểm tra quyền cụ thể: filesystem, mạng, thiết bị, socket và các tích hợp khác. Một ứng dụng được cấp quyền rộng với thư mục cá nhân có rủi ro khác một ứng dụng chỉ truy cập tài liệu qua portal. Xem [tài liệu Sandbox Permissions](https://docs.flatpak.org/en/latest/sandbox-permissions.html).

Sandbox giúp giới hạn một số tác động theo cấu hình, nhưng không thay thế việc đánh giá nội dung ứng dụng và nhà phát hành. Một ứng dụng được người dùng trao tài liệu vẫn có thể sử dụng tài liệu trong phạm vi quyền được cấp.

### 6.3. Remote, app ID và phạm vi cài đặt

Flatpak có thể được cài theo người dùng hoặc cấp hệ thống. Remote là nguồn phân phối; app ID định danh ứng dụng trong mô hình đó. Flathub là một remote phổ biến, không đồng nghĩa với bản thân Flatpak hay mọi nguồn Flatpak.

Tệp `.flatpakref` thường chứa thông tin tham chiếu để cài ứng dụng từ nguồn liên quan; nó không phải bảo đảm rằng toàn bộ ứng dụng và runtime đã nằm trong một tệp. Cần đọc rõ yêu cầu khi muốn triển khai ngoại tuyến.

Flatpak phù hợp nhất để xem xét cho ứng dụng desktop. Không dùng nó như cách thay kernel hoặc các gói nền hệ điều hành Ubuntu.

## 7. AppImage: tệp chạy thuận tiện nhưng vẫn cần quản lý vòng đời

### 7.1. Mô hình sử dụng

AppImage thường được tải từ nhà phát hành và chạy như một tệp sau khi có quyền thực thi. Không bắt buộc đăng ký ứng dụng vào dpkg chỉ để chạy tệp đó. Tích hợp menu và cập nhật có thể do ứng dụng hoặc công cụ bổ sung xử lý. [Hướng dẫn người dùng AppImage](https://docs.appimage.org/user-guide/) trình bày cách chạy và các tùy chọn liên quan.

Cú pháp minh họa, chỉ áp dụng cho tệp đã xác minh nguồn và tương thích:

```bash
chmod u+x ./TenUngDung.AppImage
./TenUngDung.AppImage
```

`chmod` chỉ thay quyền thực thi, không xác minh tính an toàn và không biến chương trình thành ứng dụng được sandbox. Không chạy AppImage bằng `sudo` chỉ vì nó chưa mở được.

### 7.2. Tự chứa không đồng nghĩa độc lập hoàn toàn với host

AppImage có thể đóng kèm nhiều thư viện, nhưng vẫn phụ thuộc kiến trúc, kernel và các khả năng nền mà bản phát hành ứng dụng yêu cầu. Một số AppImage cần FUSE ở môi trường chạy; tình trạng thiếu thành phần này có hướng xử lý tùy phiên bản hệ điều hành. Xem [tài liệu AppImage về FUSE](https://docs.appimage.org/user-guide/troubleshooting/fuse.html).

Không nên cài một gói FUSE theo hướng dẫn cho bản Ubuntu khác hoặc vô hiệu hóa cơ chế bảo mật toàn hệ thống để giải quyết một AppImage. Trước hết phải đọc thông báo lỗi và yêu cầu của nhà phát hành, rồi chọn thay đổi phù hợp trên môi trường học tập.

### 7.3. Cập nhật và dữ liệu cần được theo dõi

Một số AppImage hỗ trợ cập nhật hoặc có công cụ cập nhật riêng; không có quy tắc rằng mọi AppImage đều tự cập nhật. Nếu tải một tệp rồi dùng nhiều tháng, cần chủ động biết phiên bản nào đang được duy trì.

Xóa AppImage thường chỉ xóa tệp ứng dụng đó. Cấu hình, cache và tài liệu mà ứng dụng đã ghi có thể còn ở nơi khác. “Một tệp để chạy” không đồng nghĩa “mọi dữ liệu đều nằm trong một tệp”.

Không có sandbox mặc định chỉ do định dạng AppImage. Ứng dụng thông thường có thể làm những việc mà quyền của tài khoản đang chạy cho phép, trừ khi có cơ chế giới hạn khác được áp dụng.

## 8. Những đánh đổi cần so bằng điều kiện thực tế

### 8.1. Dung lượng và phụ thuộc

DEB/RPM thường chia sẻ thư viện hệ thống. Snap và Flatpak có thể chia sẻ base/runtime, đồng thời đóng kèm thành phần riêng. AppImage thường mang theo nhiều thành phần trong từng tệp.

Không thể từ mô tả này kết luận một định dạng luôn nhỏ nhất. Kết quả còn phụ thuộc số ứng dụng đã cài, runtime sẵn có, revision được giữ, cache, dữ liệu người dùng và cách đóng gói. Khi đo, phải xác định muốn đo dung lượng tải, dung lượng cài hay dung lượng toàn bộ sau một thời gian sử dụng.

### 8.2. Hiệu năng

Thời gian khởi chạy, mức dùng RAM và tốc độ xử lý workload là các phép đo khác nhau. Cấu trúc gói, thư viện, cache và phiên bản ứng dụng đều có thể ảnh hưởng. Không dùng một lần khởi động lạnh của một ứng dụng để xếp hạng mọi ứng dụng ở cả năm mô hình.

Nếu hiệu năng là tiêu chí quyết định, thử đúng phiên bản và cùng dữ liệu, đo lặp lại theo điều kiện nhất quán. Định dạng chỉ là một đầu vào của phép đo.

### 8.3. Bảo mật và cập nhật

Không có định dạng nào tự làm nguồn phần mềm trở nên đáng tin. Cần xem nhà phát hành, kênh phân phối, quyền ứng dụng, trạng thái bảo trì và quy trình cập nhật.

Hash giúp phát hiện thay đổi nội dung khi so với giá trị tham chiếu đáng tin; nếu tải tệp và checksum từ cùng một nguồn không đáng tin, riêng việc khớp hash chưa xác nhận danh tính tác giả. Cơ chế chữ ký cũng chỉ có ý nghĩa khi gắn với khóa và nguồn tin cậy phù hợp.

Ứng dụng đóng kèm thư viện cần được nhà đóng gói cập nhật khi thư viện đó có bản vá. Cập nhật thư viện ở host không tự thay bản sao nằm trong gói ứng dụng. Ngược lại, cập nhật ứng dụng không thay mọi gói nền của hệ điều hành.

### 8.4. Tích hợp và quyền truy cập

Gói truyền thống thường tích hợp trực tiếp với đường dẫn và dịch vụ hệ thống; mô hình ứng dụng thu gọn hoặc sandbox có thể cần thêm cổng tích hợp. Điều này có thể ảnh hưởng plugin, theme, thiết bị ngoại vi hoặc truy cập tệp.

Cần chọn cơ chế đáp ứng công việc với phạm vi quyền hợp lý. Không giải quyết một lỗi mở tệp bằng cách cấp toàn bộ filesystem cho mọi ứng dụng cùng định dạng.

## 9. Chọn định dạng theo công việc trên Ubuntu

| Công việc | Điểm xuất phát phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Quản lý kernel, thư viện nền hoặc công cụ mạng của bản Ubuntu truyền thống | Gói hệ thống DEB từ nguồn Ubuntu phù hợp | Phiên bản phát hành, nguồn và quan hệ phụ thuộc |
| Cài một dịch vụ server | DEB hoặc hình thức được nhà cung cấp hỗ trợ, có thể là Snap cho sản phẩm phù hợp | Cách quản lý service, dữ liệu, cập nhật và backup |
| Cài ứng dụng desktop ngoài vòng gói hệ thống | So sánh Snap, Flatpak hoặc DEB của nhà phát hành | Nguồn, phiên bản, tích hợp, quyền và lịch cập nhật |
| Dùng thử một công cụ desktop không cần cài cấp hệ thống | AppImage đáng tin có thể phù hợp | Yêu cầu host, nguồn tải và cách nhận cập nhật |
| Nhà cung cấp chỉ có RPM cho một hệ Enterprise Linux | Xác định môi trường được hỗ trợ hoặc hỏi phương án Ubuntu | Không coi chuyển đổi gói là chứng minh tương thích |
| Máy hạn chế mạng hoặc triển khai ngoại tuyến | Thiết kế bộ cài cùng phụ thuộc/runtime và nguồn cập nhật | Không mặc định một tệp tham chiếu là đầy đủ cho offline |

Không cần cài một ứng dụng ở cả DEB, Snap và Flatpak để “có bản dự phòng”. Các bản cài song song có thể tạo nhiều launcher, khác phiên bản và khác thư mục cấu hình. Nếu cần thử song song, hãy ghi rõ bản nào dùng cho dữ liệu chính và cách phân biệt chúng.

## 10. Thực hành kiểm tra trên Ubuntu

### 10.1. Kiểm tra các công cụ đang có

```bash
command -v apt
command -v dpkg
command -v snap
command -v flatpak
command -v rpm
```

Không có đường dẫn của một lệnh có thể là trạng thái bình thường. Ubuntu không cần có Flatpak hoặc RPM chỉ để chứng minh khả năng chạy Linux. Bài này không yêu cầu cài thêm các công cụ còn thiếu.

### 10.2. Kiểm tra một chương trình do DEB quản lý

```bash
command -v bash
dpkg-query -W bash
dpkg-query -L bash
apt-cache policy bash
```

Ghi lại phiên bản đang cài và nguồn mà APT biết. `apt-cache policy` phản ánh metadata hiện có, không đảm bảo đã đồng bộ với kho mới nhất.

Có thể truy vấn gói sở hữu một tệp cụ thể bằng `dpkg-query -S`, nhưng cần hiểu giới hạn: cơ sở dữ liệu gói không nhất thiết liệt kê mọi tệp do chương trình hoặc script sinh ra lúc chạy.

### 10.3. Kiểm tra Snap nếu đã có

```bash
snap list
snap refresh --time
```

`snap list` thể hiện các snap do snapd quản lý. Chọn một tên từ kết quả rồi dùng cú pháp sau, thay `TEN_SNAP` bằng tên thật:

```bash
snap info TEN_SNAP
snap connections TEN_SNAP
```

Ghi kênh theo dõi, nhà phát hành và các kết nối được liệt kê. Không bật thêm interface trong bài này. `snap info` có thể cần truy cập mạng; nếu không truy cập được, ghi nhận giới hạn thay vì suy luận snap đã hỏng.

### 10.4. Kiểm tra Flatpak nếu đã có

```bash
flatpak list --app
flatpak remotes --show-details
```

Chọn app ID thực từ danh sách và đọc:

```bash
flatpak info APP_ID
flatpak info --show-permissions APP_ID
```

Thay `APP_ID` bằng định danh thật, không giữ nguyên chữ mẫu. Nếu ứng dụng tồn tại ở cả phạm vi user và system, dùng `--user` hoặc `--system` phù hợp để tránh mơ hồ. Chú ý quyền được khai báo và nguồn cài; không sửa override trong bước quan sát.

### 10.5. Kiểm tra một AppImage đã tải trước đó, nếu có

Không tải tệp bất kỳ chỉ để hoàn thành bài. Với một AppImage của môi trường học tập đã được người dùng lựa chọn, có thể quan sát mà không chạy ứng dụng:

```bash
file ./TenUngDung.AppImage
ls -l ./TenUngDung.AppImage
sha256sum ./TenUngDung.AppImage
```

Thay tên bằng đường dẫn thật. Ghi loại tệp, quyền thực thi và checksum. Đối chiếu checksum với nguồn phát hành đáng tin nếu nguồn có cung cấp. Không chạy tệp khi chưa xác định nguồn và yêu cầu tương thích.

### 10.6. Theo dõi một ứng dụng có nhiều bản phân phối

Điền bảng cho một ứng dụng có sẵn trên máy; không cần cài thêm:

| Mục | Thông tin cần ghi |
| --- | --- |
| Tên hiển thị | Tên ứng dụng trong menu hoặc tài liệu |
| Danh tính quản lý | Tên gói DEB, tên Snap, app ID Flatpak hoặc đường dẫn AppImage |
| Nguồn | Kho, remote, publisher hoặc trang phát hành |
| Phiên bản | Phiên bản được công cụ tương ứng báo cáo |
| Công cụ cập nhật | APT, snapd, Flatpak hoặc cơ chế của nhà phát hành |
| Phạm vi dữ liệu | Các vị trí ứng dụng dùng, theo tài liệu và cấu hình thật |
| Quyền đặc biệt | Confinement, interface hoặc quyền sandbox nếu áp dụng |

Cùng tên hiển thị chưa chắc cùng bản cài. `command -v` giúp xác định lệnh shell tìm thấy, nhưng một launcher đồ họa có thể trỏ tới bản khác. Muốn chẩn đoán lỗi cần xác định đúng bản đang được khởi chạy.

## 11. Gỡ ứng dụng và giữ dữ liệu

Không nên đồng nhất “gỡ phần mềm” với “xóa toàn bộ dữ liệu”:

- DEB/RPM có quy tắc xử lý gói và cấu hình; dữ liệu trong thư mục cá nhân hoặc do dịch vụ tạo có thể còn lại.
- Snap có hành vi quản lý dữ liệu và snapshot theo cơ chế của snapd; cần đọc đúng lệnh và tùy chọn trước khi gỡ.
- Flatpak thường giữ dữ liệu ứng dụng khi gỡ thông thường; tùy chọn xóa dữ liệu có phạm vi riêng và không xóa mọi tệp ứng dụng có thể đã ghi bên ngoài.
- Xóa tệp AppImage không tự xóa cấu hình hoặc tài liệu mà chương trình đã tạo.

[Tài liệu gỡ ứng dụng Flathub](https://docs.flathub.org/docs/for-users/uninstallation) minh họa rõ sự khác nhau giữa gỡ ứng dụng và gỡ kèm dữ liệu. Trong bài này, không cần chạy lệnh gỡ hoặc xóa dữ liệu.

Với dữ liệu quan trọng, xác định vị trí và có bản sao trước khi đổi định dạng hoặc quay lại phiên bản cũ. Hai bản ứng dụng có thể dùng schema dữ liệu khác nhau; khả năng chạy bản cũ không bảo đảm đọc được dữ liệu đã được bản mới chuyển đổi.

## 12. Các hiểu nhầm cần sửa

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| DEB và RPM chỉ khác đuôi tệp | Chúng thuộc hệ quản lý khác nhau, với metadata, công cụ và hệ sinh thái riêng |
| Dùng cùng định dạng thì gói tương thích mọi bản phân phối | Cần xét bản phát hành, kiến trúc, thư viện và cách tích hợp |
| Snap/Flatpak không cần phụ thuộc | Chúng vẫn có base/runtime hoặc thành phần đóng kèm và yêu cầu host |
| Mọi Snap đều có sandbox giống nhau | Phải phân biệt confinement và interface thực tế |
| Flatpak là tên khác của Flathub | Flatpak là công nghệ; Flathub là một nguồn ứng dụng |
| AppImage tự được sandbox | Không có bảo đảm đó chỉ từ định dạng |
| `apt upgrade` cập nhật mọi phần mềm trên máy | Nó quản lý phạm vi APT; Snap, Flatpak và tệp tải ngoài cần cơ chế riêng |
| Xóa ứng dụng là xóa mọi dữ liệu | Phải phân biệt gói, cấu hình, cache, dữ liệu và tệp người dùng |

## 13. Tự kiểm tra và tự đối chiếu

### Câu hỏi

1. Vì sao APT có thể tìm phụ thuộc cho DEB cục bộ nhưng vẫn không bảo đảm cài được DEB của bản Ubuntu khác?
2. Một ứng dụng đã được cài bằng Snap. Chạy cập nhật APT có đủ để xác nhận ứng dụng đó đã cập nhật chưa?
3. Một Flatpak được cấp quyền truy cập toàn thư mục home có cùng phạm vi truy cập với bản chỉ dùng portal chọn tệp không?
4. Một AppImage có quyền thực thi và checksum khớp tệp đi kèm trên cùng trang lạ. Có đủ để xác minh nhà phát hành không?
5. Vì sao không dùng dung lượng tải ứng dụng đầu tiên để kết luận mọi Flatpak đều tốn nhiều hơn mọi DEB?
6. Một người dùng thấy hai biểu tượng của cùng ứng dụng. Những thông tin nào cần xác định trước khi gỡ một bản?

### Gợi ý đối chiếu

1. Kho có thể không có phụ thuộc phù hợp; cấu trúc và kỳ vọng của bản phát hành khác cũng có thể không tương thích. APT giải quyết quan hệ gói trong phạm vi nguồn và ràng buộc có thật.
2. Chưa đủ. Cần kiểm tra snapd, kênh và trạng thái refresh của snap tương ứng.
3. Không. Phạm vi quyền thực tế khác nhau; cùng công nghệ sandbox không tạo cùng mức giới hạn.
4. Chưa đủ. Quyền thực thi không xác minh nguồn; hash khớp chỉ hữu ích khi giá trị tham chiếu và kênh cung cấp đáng tin.
5. Lần đầu có thể kéo runtime dùng chung. Cần xác định đại lượng đo và tổng môi trường với cùng điều kiện.
6. Cần biết định dạng, tên quản lý/app ID, phiên bản, nguồn, launcher và dữ liệu của từng bản. Không gỡ theo tên hiển thị chung.

Khi chọn cách cài một ứng dụng, hãy giải thích đủ bốn điểm: nguồn phần mềm, tương thích với máy, cơ chế cập nhật và phạm vi dữ liệu/quyền. Những điểm này giúp sử dụng APT, Snap và các hình thức phân phối khác có kiểm soát trên Ubuntu.