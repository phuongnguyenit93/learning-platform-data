# So sánh lựa chọn APT và Snap cho cùng một ứng dụng

Một ứng dụng có mặt dưới cả dạng gói APT và Snap không có nghĩa hai bản giống nhau về người phát hành, tính năng, tích hợp hay dữ liệu. Cách chọn phù hợp bắt đầu từ nhu cầu của máy và hai bản đóng gói thực sự đang được cung cấp.

Bài học này hướng dẫn cách thu thập bằng chứng, kiểm thử những chức năng quan trọng và đưa ra quyết định có thể giải thích. Không có quy tắc “APT luôn tốt hơn” hoặc “Snap luôn mới và an toàn hơn” áp dụng cho mọi ứng dụng.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Xác định đúng hai bản ứng dụng, nguồn và phiên bản đang so sánh.
- Phân biệt mô hình phụ thuộc, cập nhật và quyền truy cập của hai cách phân phối.
- Kiểm tra bản thực thi để tránh đo nhầm một bản cài khác.
- Đánh giá chức năng, tích hợp desktop/dịch vụ, hiệu năng, dung lượng và dữ liệu.
- Lập bảng quyết định theo yêu cầu bắt buộc và bằng chứng thử nghiệm.
- Lập kế hoạch chuyển bản mà không làm mất dữ liệu hoặc gỡ nhầm bản đang dùng.

Môi trường là Ubuntu với Bash. Phần thực hành chính dùng truy vấn thông tin, mô phỏng APT và thiết kế phép thử; không bắt buộc cài đồng thời hai bản hoặc chuyển bản trên máy đang làm việc.

Ví dụ quan sát có thể dùng VLC nếu nó có trong các nguồn phù hợp của máy và Snap Store. VLC có bản gói trong các bản Ubuntu cụ thể và một mục Snap do nhà phát hành được hiển thị tại Store; người học vẫn phải đọc dữ liệu hiện hành theo đúng bản Ubuntu/kiến trúc. Không dùng một số phiên bản cố định trong bài làm tiêu chuẩn. [Ví dụ gói VLC trên Ubuntu Noble](https://packages.ubuntu.com/noble/vlc), [mục VLC tại Snap Store](https://snapcraft.io/vlc).

Các tên `demo-editor`, `demo-viewer` và các bảng số giả định là dữ liệu học tập. Không tìm/cài chúng từ Internet.

## 1. Trước hết, xác định bạn đang so sánh điều gì

“APT” là công cụ/hệ sinh thái quản lý các gói Debian được dpkg ghi nhận. “Snap” là mô hình gói và quản lý qua snapd. Hai từ này không nói đầy đủ về nguồn phát hành cụ thể.

| Ứng viên | Những thông tin còn phải xác định |
|---|---|
| Gói từ kho Ubuntu hiện có | Bản Ubuntu, component, pocket, kiến trúc, phiên bản và phạm vi bảo trì |
| Gói từ kho riêng/PPA dùng qua APT | Chủ thể duy trì, suite, khóa/nguồn, quan hệ phụ thuộc và chính sách hỗ trợ |
| Snap từ Store | Publisher, track/risk, revision, confinement và interfaces |
| Tệp `.deb` hoặc `.snap` tải riêng | Nguồn gốc, cách xác thực và đường cập nhật sau cài |

Không gộp gói từ một PPA bất kỳ vào cùng kết luận với gói từ kho Ubuntu chỉ vì đều cài bằng `apt`. Tương tự, không gộp mọi snap vào cùng một mức tin cậy chỉ vì được liệt kê trên Store.

### 1.1. “Cùng ứng dụng” cần được kiểm tra

Hai bản có thể dùng cùng mã nguồn nền nhưng khác:

- Phiên bản upstream hoặc nhánh duy trì.
- Tùy chọn biên dịch, codec, plugin hoặc thư viện đi kèm.
- Patch do nhà đóng gói áp dụng.
- Tích hợp desktop, dịch vụ hoặc đường dẫn cấu hình.
- Quyền truy cập thiết bị, mount, tệp ẩn hoặc thư mục ngoài home.
- Cách phân phối bản vá và điều kiện cập nhật.

Đừng thử một tính năng chỉ có trong phiên bản mới rồi quy mọi khác biệt cho định dạng đóng gói. Nếu hai ứng viên khác phiên bản, ghi khác biệt đó vào phạm vi so sánh.

### 1.2. Có thật là hai bản khác nhau không?

Một gói APT có thể là gói chuyển tiếp hoặc wrapper dẫn sang cách phân phối khác. Nó có tên quen thuộc nhưng không nhất thiết chứa toàn bộ chương trình mà bạn tưởng.

Đọc mô tả, phụ thuộc, danh sách tệp và đường chạy thật. Nếu gói APT chỉ dẫn tới Snap, chưa có hai bản nhị phân độc lập để đo. Không gọi thử nghiệm như vậy là “so sánh bản APT với bản Snap”.

Một launcher desktop cũng có thể mở một bản khác với lệnh shell. Cần giữ riêng “đã cài”, “đường dẫn đã chọn” và “tiến trình thực sự phục vụ phép thử”.

## 2. Bắt đầu bằng nhu cầu, không bắt đầu bằng định dạng

Viết các yêu cầu cụ thể trước khi xem ứng viên.

| Nhóm | Ví dụ yêu cầu có thể kiểm tra |
|---|---|
| Tính năng | Mở được một loại tệp, dùng được plugin phiên bản X |
| Tệp/dữ liệu | Đọc dữ liệu trên ổ gắn ngoài hoặc thư mục làm việc xác định |
| Thiết bị | Ghi âm, camera, GPU hoặc thiết bị chuyên dụng |
| Tích hợp | Được ứng dụng khác gọi qua CLI, dùng đúng file association |
| Cập nhật | Có lịch/quy trình kiểm thử đáp ứng công việc |
| Quản trị | Phù hợp công cụ triển khai và người chịu trách nhiệm bảo trì |
| Khôi phục | Dữ liệu/cấu hình có phương án quay lui đã kiểm chứng |
| Tài nguyên | Đạt ngưỡng dung lượng và thời gian khởi động trên máy mục tiêu |
| Nguồn | Đúng nhà phát hành và chính sách tin cậy chấp nhận được |

Phân biệt hai loại tiêu chí:

1. **Bắt buộc:** không đạt thì loại hoặc chưa chấp nhận, dù tổng điểm khác cao.
2. **Ưu tiên:** dùng để so giữa những ứng viên đã đáp ứng yêu cầu bắt buộc.

Ví dụ “phải dùng plugin phục vụ công việc” là điều kiện bắt buộc. “Cửa sổ mở nhanh hơn một ít” có thể chỉ là ưu tiên. Không để một điểm tốc độ cộng bù việc plugin không hoạt động.

Ghi “chưa biết” khi chưa kiểm thử. Chưa biết không phải “đạt”, cũng không nhất thiết “không đạt”.

## 3. Nguồn phát hành và trách nhiệm bảo trì

### 3.1. Với bản APT

~~~bash
apt-cache policy TEN_GOI
apt-cache show TEN_GOI
~~~

`TEN_GOI` là chỗ giữ chỗ. `policy` giúp xem Installed, Candidate, các phiên bản, nguồn và ưu tiên; `show` cung cấp metadata mô tả/phụ thuộc theo dữ liệu hiện có.

APT dùng chỉ mục local, có thể cũ hoặc chỉ làm mới một phần nếu nguồn lỗi. Vì vậy ghi thời điểm và chất lượng lần update liên quan. Không coi một truy vấn offline thành công là xác nhận kho vừa được kiểm tra. [Hành vi apt-cache](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Đọc đúng phiên bản định dùng, nhất là khi nhiều nguồn cung cấp cùng tên gói. Nguồn thêm sau không mặc nhiên là nguồn APT chọn; cần bảng policy và kế hoạch giao dịch.

### 3.2. Với bản Snap

~~~bash
snap info TEN_SNAP
snap info --verbose TEN_SNAP
~~~

Ghi Publisher, liên kết dự án, các kênh, confinement và revision liên quan. Dấu xác minh publisher là một đầu mối danh tính, không phải phép kiểm toán mọi hành vi ứng dụng.

Tên ứng dụng giống tên dự án chưa chứng minh snap do chính dự án duy trì. Nếu yêu cầu dùng bản upstream chính thức, cần đối chiếu từ kênh chính thức của dự án tới bản phân phối cụ thể.

### 3.3. Xác thực nguồn khác với bảo đảm không có lỗi

APT có cơ chế xác thực metadata kho và chuỗi checksum. Snap cũng có hệ thống phân phối/xác thực riêng. Trong cả hai trường hợp, xác thực dữ liệu không biến việc tin nhà phát hành thành bảo đảm phần mềm không có lỗi.

Không bỏ xác thực kho, cài từ tệp không rõ nguồn hoặc giảm confinement để làm hai ứng viên “cài được bằng nhau”. Điều kiện tin cậy là một phần của quyết định, không phải chướng ngại được lược khỏi phép thử. [Giới hạn của apt-secure](https://manpages.debian.org/bookworm/apt/apt-secure.8.en.html).

### 3.4. Nhìn bản vá, không chỉ nhìn số upstream

Một gói Ubuntu có thể giữ nhánh upstream và nhận patch backport. Vì vậy chuỗi phiên bản upstream thấp hơn không tự chứng minh thiếu bản vá.

Ngược lại, không được suy rằng mọi gói trong mọi nguồn đều được bảo trì đầy đủ. Cần xem đúng bản phát hành, gói, component, trạng thái hỗ trợ và thông báo bảo mật/changelog liên quan. [Cách Ubuntu cung cấp bản vá bảo mật](https://documentation.ubuntu.com/security/security-updates/).

Đối với Snap, base và thư viện đóng kèm có đường bảo trì khác nhau; cần biết publisher theo dõi những thành phần nào. Không mặc định bản Snap mới hơn về số upstream thì mọi thành phần phụ đều mới hơn bản APT.

## 4. Mô hình phụ thuộc và tích hợp

### 4.1. Gói APT thường tham gia tập phụ thuộc của bản phân phối

Một ứng dụng có thể dùng thư viện được gói riêng quản lý. Cài/nâng ứng dụng có thể kéo phụ thuộc mới hoặc thay phiên bản các gói dùng chung theo chính sách.

Ưu điểm tiềm năng là tích hợp với môi trường gói và quy trình quản trị hiện có. Điều cần đánh giá là phiên bản ứng dụng/phụ thuộc phù hợp, nguồn không bị trộn sai và phạm vi giao dịch không vượt mục tiêu.

Không phải mọi gói `.deb` đều dùng hoàn toàn thư viện hệ thống; nhà đóng gói có thể nhúng thành phần riêng. Vì vậy dùng “thường” để mô tả mô hình, còn ứng dụng cụ thể cần kiểm tra.

### 4.2. Snap đóng gói ứng dụng cùng nhiều thành phần cần thiết

Snap có thể mang các thư viện riêng và dùng base/content snap chia sẻ. Cách này giúp nhà phát hành kiểm soát môi trường ứng dụng qua nhiều bản Linux được hỗ trợ.

Điều đó không có nghĩa snap không cần kernel, snapd, base, drivers hoặc tích hợp với hệ thống. Nó cũng không chứng minh mọi Snap có cùng dung lượng hay mọi thư viện đều bị nhân bản riêng trong từng ứng dụng. [Kiến trúc hệ thống Snap](https://snapcraft.io/docs/reference/system-architecture/).

Nếu cài ứng dụng đầu tiên khiến thêm base, lần cài thứ hai có thể tận dụng base đã có. So dung lượng phải nêu rõ đang đo lần triển khai đầu hay phần tăng thêm khi hạ tầng đã có.

### 4.3. Tích hợp phải thử theo tác vụ

| Tác vụ | Điều cần kiểm chứng ở cả hai bản |
|---|---|
| Mở bằng launcher | Đúng bản ứng dụng và profile |
| File association | Nhấp tệp có gọi bản mong muốn không? |
| CLI từ script | Đường lệnh, tùy chọn, mã thoát và môi trường |
| Plugin | Tìm/nạp plugin đúng định dạng và phiên bản |
| Chia sẻ cấu hình | Đọc/ghi đúng vùng, không vô tình migration profile thật |
| Thiết bị/GPU | Chức năng thực tế trên phần cứng đang dùng |
| Dịch vụ | Đường quản trị, log, restart và ảnh hưởng công việc |

Không kết luận “APT tích hợp tốt hơn” hay “Snap độc lập nên không cần tích hợp” nếu chưa thử tác vụ cần dùng. Những khác biệt cụ thể mới giúp người khác đánh giá lựa chọn.

## 5. Quyền truy cập: xem mức cô lập và tài nguyên cần dùng

### 5.1. Strict, classic và quyền của tiến trình

Strict Snap dùng các cơ chế confinement và interfaces để kiểm soát tài nguyên. Classic cho phạm vi truy cập gần với gói truyền thống hơn; không được mặc định mọi snap đều có cùng mức cô lập.

Một chương trình cài bằng APT không tự trở thành ứng dụng có sandbox kiểu strict chỉ vì được quản lý bằng gói. Tuy nhiên nó vẫn chịu quyền Unix, các chính sách hệ thống và có thể có AppArmor hoặc cơ chế cô lập riêng. Không mô tả mọi ứng dụng APT là luôn chạy toàn quyền root.

Cài bằng `sudo` khác chạy ứng dụng bằng `sudo`. Ứng dụng người dùng thông thường nên được thử dưới tài khoản người dùng cho cả hai bản. Nếu một bản được chạy bằng root còn bản kia bằng tài khoản thường, phép so sánh quyền và dữ liệu đã không còn tương đương.

### 5.2. Đọc quyền Snap cụ thể

~~~bash
snap info --verbose TEN_SNAP
snap connections TEN_SNAP
~~~

Giữ tên plug/slot liên quan tới nhu cầu. Một interface hiện trong danh sách nhưng chưa kết nối khác với đã được cấp kết nối.

Strict không có nghĩa ứng dụng không dùng được mạng, microphone hoặc dữ liệu người dùng. Quyền phụ thuộc interfaces, tích hợp portal và cách ứng dụng được đóng gói. [Confinement và interfaces](https://snapcraft.io/docs/explanation/security/snap-confinement/).

Nếu một chức năng không hoạt động, tìm đúng quyền/tích hợp cần thiết. Không kết nối mọi interface hoặc dùng devmode chỉ để biến “không đạt” thành “đạt”. Nếu phải mở rộng quyền vượt mức chấp nhận, đó là dữ kiện để đánh giá ứng viên.

### 5.3. Dữ liệu ngoài vị trí thông thường

Một ứng dụng có thể cần mở tệp trên `/mnt`, `/media`, thư mục home tùy biến hoặc một cây dữ liệu dùng chung. Đường dẫn truy cập được trong shell không bảo đảm strict snap có cùng quyền nhìn thấy nó.

Thiết kế phép thử với một tệp mẫu ở đúng vị trí nghiệp vụ, dưới quyền tài khoản thật cần dùng. Không chép mọi dữ liệu sang nơi khác chỉ để tuyên bố ứng dụng tương thích, trừ khi chuyển vị trí dữ liệu là một phần chấp nhận được của giải pháp.

Ngược lại, không kết luận Snap không dùng được ổ ngoài chỉ vì lần đầu chưa cấu hình/tích hợp đúng. Ghi trạng thái và yêu cầu quyền cụ thể, rồi đánh giá theo hướng dẫn của ứng dụng.

## 6. Cập nhật: nội dung và thời điểm là hai câu hỏi

| Khía cạnh | Ứng viên APT | Ứng viên Snap |
|---|---|---|
| Đường nhận bản | Các nguồn/ưu tiên APT đã cấu hình | Kênh Tracking và điều kiện Snap |
| Đơn vị nhận diện | Tên, phiên bản gói, kiến trúc | Tên/instance, Version, Rev, Tracking |
| Thao tác hỏi | `apt-cache policy`, danh sách có thể nâng | `snap info`, `snap refresh --list` |
| Thao tác thay đổi | Install/upgrade theo yêu cầu và chính sách | Refresh theo yêu cầu hoặc cơ chế tự động |
| Cơ chế nền | Phụ thuộc cấu hình công cụ cập nhật của máy | Snapd thông thường có auto-refresh |
| Hoãn/kiểm soát | Hold, pin, quy trình quản lý gói tương ứng | Timer, hold, kênh và cơ chế quản lý tương ứng |
| Kiểm tra kết quả | Trạng thái dpkg, log và chức năng | List, changes/tasks và chức năng |

Bảng giúp đặt câu hỏi, không khẳng định một bên không thể tự động hóa hoặc bên kia không thể kiểm soát thời điểm. Phải đọc cấu hình của môi trường thật.

### 6.1. Đừng trộn lệnh của hai hệ

~~~bash
sudo apt update
~~~

làm mới chỉ mục APT; nó không refresh ứng dụng Snap. Tương tự:

~~~bash
sudo snap refresh
~~~

không nâng các gói APT của hệ thống.

Hai lệnh cũng không cùng mức thay đổi: update APT chủ yếu làm mới metadata, trong khi refresh Snap có thể áp dụng revision mới. Không đặt chúng vào cùng một phép đo “tốc độ cập nhật” nếu chưa xác định đối tượng đang đo.

### 6.2. Cần nhánh ổn định hay tính năng mới?

Nhánh ứng dụng trong bản Ubuntu có thể phù hợp plugin/quy trình đã kiểm thử. Snap có thể cung cấp track riêng hoặc kênh khác đáp ứng nhu cầu mới hơn. Điều đó phải được xác nhận cho ứng dụng cụ thể, không suy từ định dạng.

`stable` trong một track không có nghĩa mọi track đều cùng major version. Một nhánh mới có thể có thay đổi dữ liệu dù risk vẫn là stable. [Kênh và track](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/).

Nếu ứng viên duy nhất đạt tính năng nằm ở beta/edge, ghi đó là một thay đổi điều kiện chấp nhận. Không gọi nó tương đương ứng viên stable chỉ vì cài được.

### 6.3. Thời điểm và người chịu trách nhiệm

Với APT, máy có thể được cấu hình cập nhật tự động hoặc dùng cửa sổ quản trị. Với Snap, đọc auto-refresh:

~~~bash
snap refresh --time
snap list
~~~

Nếu có hold hoặc chính sách tập trung, không ghi đè trong lúc thử. Snap cho phép kiểm soát lịch và hoãn trong phạm vi cụ thể; một targeted refresh có thể khác auto-refresh trước hold. [Quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Câu hỏi lựa chọn là: đội vận hành có thể theo dõi, kiểm thử và xác minh bản vá của ứng viên này không? “Tự cập nhật” không tự là ưu điểm hoặc nhược điểm trong mọi ngữ cảnh; nó phải phù hợp công việc và trách nhiệm quản trị.

### 6.4. Phạm vi thay đổi và quay lui

Nâng một gói APT có thể đổi các gói phụ thuộc dùng chung. Refresh một snap có thể đổi revision, dữ liệu theo revision, hooks và dịch vụ liên quan; base/content snap cũng là đối tượng cần theo dõi.

Snap có cơ chế giữ revision/revert trong điều kiện phù hợp, nhưng không là nút hoàn tác mọi dữ liệu. APT có thể cài phiên bản khác khi các điều kiện cho phép, nhưng hạ binary cũng không hoàn tác migration dữ liệu.

Đánh giá đường quay lui cho đúng ứng dụng, gồm dữ liệu, cấu hình, plugin và phụ thuộc. Không chọn một bên chỉ dựa trên sự tồn tại của một tên lệnh revert hoặc install phiên bản cũ.

## 7. Dữ liệu, profile và chuyển giữa hai bản

### 7.1. Không giả định hai bản dùng cùng profile

Bản gói truyền thống thường dùng các vị trí do ứng dụng quy định dưới home, `/etc` hoặc `/var`. Snap có các vùng dữ liệu do snapd quản lý, chẳng hạn:

~~~text
/home/<user>/snap/<snap>/<revision>
/home/<user>/snap/<snap>/common
/var/snap/<snap>/<revision>
/var/snap/<snap>/common
~~~

Đây là vị trí tiêu biểu, không phải danh sách mọi nơi một ứng dụng có thể lưu. Cấu hình ứng dụng, classic confinement hoặc cơ chế tích hợp có thể tạo đường khác. [Vị trí dữ liệu Snap](https://snapcraft.io/docs/reference/administration/data-locations/).

Hai bản cùng mở được một tài liệu không có nghĩa cùng đọc toàn bộ cấu hình. Nếu một bản tự nhập profile, phải biết nguồn nhập và dữ liệu nào đã được sao chép.

### 7.2. Thử trên bản sao dữ liệu

Để tránh sửa dữ liệu thật:

1. Chọn tài liệu/profile mẫu không chứa dữ liệu nhạy cảm.
2. Tạo bản sao riêng cho từng ứng viên theo cơ chế ứng dụng hỗ trợ.
3. Đóng ứng dụng trước khi sao chép profile nếu hướng dẫn yêu cầu.
4. Không mở đồng thời cùng một cơ sở dữ liệu/profile có khóa bằng hai bản.
5. Kiểm tra mở, sửa, lưu, đóng và mở lại.

Không chép nguyên một profile đang dùng sang đường dẫn đoán của Snap rồi kết luận lỗi của định dạng khi ứng dụng không hỗ trợ thao tác đó.

### 7.3. Gỡ bản không được chọn là bước sau cùng

Các cú pháp dưới đây chỉ nhắc phạm vi, không phải chuỗi dọn phải chạy:

~~~text
APT: apt remove TEN_GOI
APT: apt purge TEN_GOI
Snap: snap remove TEN_SNAP
Snap: snap remove TEN_SNAP --purge
~~~

Remove/purge giữa hai hệ không có cùng mọi chi tiết. Với Snap, remove thông thường có thể tạo snapshot dữ liệu theo chính sách, còn `--purge` bỏ tạo snapshot tự động của lần đó. Snapshot đã có và dữ liệu ngoài phạm vi cần được xem riêng. [Snapshot dữ liệu Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Với gói APT, remove/purge và các script của gói tác động cấu hình theo cách quản lý tương ứng; không suy rằng purge xóa hoặc giữ mọi dữ liệu ngoài phạm vi. Đọc hành vi ứng dụng trước khi chuyển.

Không gỡ bản cũ trước khi biết bản mới đáp ứng yêu cầu, dữ liệu đã được bảo vệ và người dùng đang gọi đúng bản. Một migration thất bại khó xử lý hơn khi mất cả môi trường trước đó.

## 8. Hiệu năng và dung lượng: đo có điều kiện

### 8.1. Tránh kết luận từ một lần mở cửa sổ

Thời gian mở có thể bị ảnh hưởng bởi:

- Lần chạy đầu tạo profile/cache.
- Cache bộ nhớ và trạng thái filesystem.
- Số plugin, font, codec hoặc thiết bị được dò.
- Phiên bản ứng dụng và thư viện.
- Tác vụ nền, CPU, bộ nhớ, I/O và đồ họa.
- Cách bản đóng gói khởi động hoặc tái dùng một tiến trình có sẵn.

Nếu ứng dụng chuyển yêu cầu tới một instance đã chạy, thời gian lệnh trả về không còn đo việc tạo tiến trình mới như bạn tưởng. Với ứng dụng GUI, một phép `time` tới khi lệnh kết thúc có thể đo cả thời gian bạn giữ cửa sổ, không phải thời gian tới khi dùng được.

Chọn một mốc rõ, ví dụ “tới khi mở xong tài liệu mẫu và có thể thao tác”. Ghi cách đo và giới hạn của nó.

### 8.2. Tách lần đầu và các lần tiếp theo

Một phương pháp đơn giản:

| Nhóm đo | Điều kiện |
|---|---|
| Khởi tạo | Profile thử mới, lần chạy đầu; báo riêng |
| Lặp lại | Cùng tác vụ, đóng đúng ứng dụng, giữ điều kiện tương tự |
| Tải công việc | Mở/sửa/lưu cùng một bản sao dữ liệu mẫu |
| Tài nguyên | Ghi công cụ và mốc đo RAM/CPU/I/O nếu cần |

Không yêu cầu xóa cache hệ thống hoặc khởi động lại máy người dùng để làm phép đo “cold”. Những thay đổi đó có thể ảnh hưởng công việc khác. Nếu không kiểm soát được điều kiện, ghi rõ thay vì gán khác biệt cho APT/Snap.

Một kết quả trên một máy/phiên bản/tác vụ không chứng minh mọi ứng dụng ở định dạng đó nhanh hoặc chậm hơn.

### 8.3. Dung lượng tải khác dung lượng tăng thêm

Cần phân biệt:

- Kích thước archive tải xuống.
- Tệp gói sau cài hoặc tệp snap nén được mount.
- Base/content snap hay thư viện dùng chung đã có trước.
- Các revision cũ còn giữ.
- Dữ liệu, cache ứng dụng và snapshot.

Không cộng kích thước mount hiển thị vào kích thước tệp backing như thể đó là hai bản dữ liệu độc lập. Không so `Installed-Size` của một gói APT duy nhất với tổng toàn bộ hệ thống Snap rồi gọi đó là chi phí của ứng dụng.

Cách đo dễ kiểm chứng là dùng hai môi trường thử có trạng thái nền đã ghi, cùng phạm vi và cùng điểm trước/sau. Đo cả phần tăng thêm và những thành phần chung đã có. Không đưa dữ liệu sản xuất vào phép đo để làm số lớn hơn.

## 9. Xác định đúng bản ứng dụng đang chạy

### 9.1. Bắt đầu từ cách shell hiểu tên

~~~bash
type -a vlc
~~~

Chỉ dùng VLC như ví dụ; nếu chưa cài, kết quả không tìm thấy lệnh là hợp lệ. Nếu có nhiều vị trí, ghi từng đường dẫn trước khi chọn cái sẽ chạy.

Đối với một đường dẫn đã biết thuộc gói truyền thống, tra:

~~~bash
dpkg-query -S /usr/bin/vlc
~~~

Đường dẫn này chỉ dùng nếu thật sự tồn tại/phù hợp với máy. Không suy tên gói từ vị trí trong `PATH` mà chưa kiểm tra. Bản ghi dpkg cũng không tự chứng minh nội dung tệp hiện tại còn nguyên vẹn.

Với Snap, có thể đọc:

~~~bash
snap list vlc
snap aliases vlc
~~~

Một snap có thể cung cấp nhiều app với tên khác nhau. `snap run` nhận tên app, không phải mọi lúc đều suy được từ tên snap. [Lệnh và aliases của Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/apps-and-aliases/).

### 9.2. Chọn đường chạy rõ trong phép thử được phép

Nếu hai bản đã được cài trong môi trường thử và đã xác nhận bản APT thật ở đường dẫn đó:

~~~text
Bản gói truyền thống: /usr/bin/vlc
Bản Snap: snap run vlc
~~~

Đây là cách phân biệt đối tượng, chưa bảo đảm một tiến trình đang mở sẽ không tiếp nhận yêu cầu mới. Một ứng dụng có cơ chế single-instance hoặc điều phối nội bộ có thể chuyển lệnh tới tiến trình cũ.

Đóng đúng bản đang thử theo quy trình ứng dụng giữa các lượt, kiểm tra tùy chọn profile/instance được hỗ trợ nếu cần, và ghi cách xác minh. Không kill tiến trình người dùng khác hoặc xóa lock profile để làm bài.

### 9.3. Launcher và file association là phép thử riêng

Biểu tượng giống nhau trong menu không bảo đảm cùng bản. Đọc thông tin launcher phù hợp hoặc quan sát đường thực thi bằng phương pháp quản trị sẵn có.

Sau khi chọn bản dùng lâu dài, kiểm tra nhấp đúp tệp và gọi từ script có đúng bản không. Đừng chỉ chạy một lần `snap run` thành công rồi cho rằng mặc định desktop đã đổi theo.

## 10. Bảng đánh giá để ra quyết định

Không cần chấm điểm định dạng. Điền dữ liệu của ứng viên và yêu cầu của môi trường:

| Tiêu chí | Bắt buộc hay ưu tiên? | Bản APT cụ thể | Bản Snap cụ thể | Bằng chứng/điều còn thiếu |
|---|---|---|---|---|
| Nguồn/nhà phát hành được chấp nhận | Bắt buộc | ... | ... | ... |
| Nhánh/tính năng cần dùng | ... | ... | ... | ... |
| Plugin hoặc dữ liệu nghiệp vụ | ... | ... | ... | ... |
| Quyền tới tệp/thiết bị | ... | ... | ... | ... |
| Tích hợp desktop/CLI/dịch vụ | ... | ... | ... | ... |
| Cập nhật và bảo trì | ... | ... | ... | ... |
| Khôi phục dữ liệu | ... | ... | ... | ... |
| Thời gian đáp ứng | ... | ... | ... | ... |
| Dung lượng tăng thêm | ... | ... | ... | ... |
| Công sức quản trị | ... | ... | ... | ... |

Dùng ba trạng thái “đạt”, “không đạt”, “chưa biết” cho điều kiện bắt buộc. Nếu một điều kiện chưa biết, bước tiếp theo là thu thập bằng chứng, không cộng điểm tùy ý.

### 10.1. Một quyết định thiên về bản APT có thể hợp lý

Ví dụ giả định: ứng dụng đã được kiểm thử trên bản Ubuntu đang dùng, plugin bắt buộc đạt ở bản gói, nguồn/phạm vi bảo trì được chấp nhận và đội vận hành đã có quy trình APT. Bản Snap chưa đáp ứng plugin trong điều kiện quyền chấp nhận được.

Kết luận có thể chọn bản APT **cho môi trường đó**, với dữ kiện plugin và quản trị đã xác minh. Không cần suy rằng mọi Snap đều kém tương thích plugin.

### 10.2. Một quyết định thiên về Snap có thể hợp lý

Ví dụ độc lập: chỉ bản Snap từ nhà phát hành được chấp nhận có tính năng bắt buộc, strict/interfaces đáp ứng tác vụ, dữ liệu mẫu đã kiểm thử và lịch cập nhật phù hợp. Bản APT sẵn có trong nguồn hiện tại chưa có tính năng.

Kết luận có thể chọn Snap **với track/revision và điều kiện đã kiểm tra**. Không cần thêm một PPA chưa đánh giá chỉ để buộc APT có cùng số phiên bản.

### 10.3. Chưa chọn là kết quả có giá trị

Nếu hai bên đều có thông tin chưa rõ về dữ liệu hoặc quyền thiết bị bắt buộc, quyết định hợp lý là chưa triển khai và thiết kế thêm một phép thử.

Nếu một bên không có bản hỗ trợ cho kiến trúc/bản hệ điều hành, ghi rằng ứng viên không sẵn có trong phạm vi đang xét. Không chuyển suite hoặc giảm kiểm tra để duy trì một cuộc so sánh đối xứng trên giấy.

## 11. Thực hành phần A: thu thập hai hồ sơ ứng viên

### 11.1. Điều kiện và kết quả cần nộp

Dùng Ubuntu có APT và, nếu có, snapd. Phần này không cài/gỡ/refresh ứng dụng. Dùng VLC để minh họa cách đọc; có thể thay bằng ứng dụng khác khi bạn đã biết tên gói và snap chính xác.

Nộp:

- Ngữ cảnh máy và chất lượng dữ liệu.
- Hồ sơ nguồn/phiên bản của ứng viên APT.
- Hồ sơ publisher/kênh/revision/confinement của ứng viên Snap.
- Ba yêu cầu bắt buộc và ít nhất hai ưu tiên.
- Bảng “đạt/không đạt/chưa biết” và phép thử tiếp theo.

Không cần đăng nhập Store hoặc thêm kho mới chỉ để làm bài. Nếu công cụ/nguồn không sẵn có, ghi giới hạn.

### 11.2. Bước 1 — Ghi ngữ cảnh

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
dpkg --print-architecture
apt --version
snap version
~~~

Nếu `snap` không có hoặc snapd chưa hoạt động, giữ lỗi. Không gọi đó là bằng chứng bản Snap của ứng dụng kém hơn; môi trường chưa đáp ứng điều kiện để quan sát.

Ghi lần cập nhật chỉ mục APT đã biết. Nếu không được phép làm mới, truy vấn metadata hiện có và nêu hạn chế về độ mới.

### 11.3. Bước 2 — Xem ứng viên APT

~~~bash
apt-cache policy vlc
apt-cache show vlc
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' vlc
~~~

Lệnh cuối có thể báo không tìm thấy nếu chưa cài; đó là một quan sát, không phải lý do chạy install.

`apt-cache show` có thể in nhiều bản ghi. Gắn mô tả/phụ thuộc với đúng phiên bản bạn đang đánh giá; không chép Version từ bản ghi thứ nhất rồi lấy nguồn của bản khác.

Điền:

~~~text
Tên gói/kiến trúc:
Installed/trạng thái:
Candidate:
Nguồn/suite/component liên quan:
Có phải gói chương trình hay chuyển tiếp/wrapper:
Phụ thuộc đáng chú ý:
Nguồn dữ liệu được làm mới khi nào:
Điều chưa xác minh:
~~~

Nếu Candidate không có trong nguồn của máy, không thêm PPA hoặc đổi bản Ubuntu để làm bảng có một giá trị.

### 11.4. Bước 3 — Mô phỏng APT khi có ứng viên hợp lệ

Nếu được phép mô phỏng với quyền quản trị:

~~~bash
sudo apt-get -s install vlc
~~~

Đọc danh sách thêm/nâng/gỡ và dung lượng dự kiến. Không bỏ `-s`. Nếu không có quyền, mô phỏng tài khoản thường có thể thiếu quyền đọc cấu hình; ghi cảnh báo tương ứng.

Mô phỏng không giữ khóa trạng thái và chưa kiểm thử tải gói/script/công việc ứng dụng. Nó hỗ trợ đánh giá phạm vi giao dịch, không phải kết quả cài thật. [Mô phỏng apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Nếu kế hoạch đề xuất thay nhiều gói quan trọng ngoài mục tiêu, ghi để điều tra; không xác nhận một giao dịch thật trong phần thực hành này.

### 11.5. Bước 4 — Xem ứng viên Snap

~~~bash
snap info vlc
snap info --verbose vlc
snap list vlc
~~~

`list` có thể báo chưa cài. `info` có thể cần Store; nếu lỗi mạng, chưa có dữ kiện hiện hành từ Store, không điền phiên bản nhớ từ một bài cũ.

Điền:

~~~text
Tên snap:
Publisher và nguồn xác minh:
Track/risk đang đánh giá:
Version/Rev được công bố:
Installed Version/Rev nếu có:
Tracking hiện tại nếu đã cài:
Confinement:
Base/thành phần đáng chú ý nếu được hiển thị:
Điều chưa xác minh:
~~~

Nếu đã cài và có quyền đọc, bổ sung:

~~~bash
snap connections vlc
snap refresh --time
snap list --all vlc
~~~

Không connect interfaces, đổi kênh hoặc refresh chỉ để có kết quả đẹp.

### 11.6. Bước 5 — Kiểm tra việc gọi tên nếu đã có bản cài

~~~bash
type -a vlc
~~~

Nếu bản gói đã cài, đọc danh sách tệp phù hợp:

~~~bash
dpkg-query -L vlc
~~~

Nếu snap đã cài, đọc aliases:

~~~bash
snap aliases vlc
~~~

Không cần mở ứng dụng trong phần A. Việc chạy có thể tạo/sửa profile và liên quan người dùng đang làm việc; ghi dự định đường chạy cho phần thử riêng.

Nếu chỉ có một bản, ghi một bản. Nếu gói APT là chuyển tiếp, nêu rõ chưa có cặp binary độc lập để so.

### 11.7. Bước 6 — Viết nhận định có giới hạn

Ví dụ:

> Đã thu thập policy của gói trên bản Ubuntu/kiến trúc M và thông tin snap từ Store lúc T. Hai ứng viên khác phiên bản hoặc có cùng phiên bản theo dữ liệu đã đọc. Chưa kiểm thử plugin và dữ liệu trên ổ ngoài, nên chưa xác nhận lựa chọn triển khai. Bước tiếp theo là thử hai yêu cầu bắt buộc đó trong môi trường tách biệt.

Không kết luận về tốc độ, chất lượng bản vá hay dung lượng thực tế nếu mới có metadata.

## 12. Thực hành phần B tùy chọn: kiểm thử tác vụ trên môi trường tách biệt

### 12.1. Chọn môi trường có thể chấp nhận thay đổi

Dùng hai VM/checkout môi trường thử có cấu hình nền được ghi, hoặc một cách cô lập phù hợp với ứng dụng. Nếu chỉ có một máy đang dùng, giữ phần thiết kế thử trên giấy; không cần cài hai bản để hoàn thành bài.

Không dùng một container không có tích hợp desktop/GPU cần thiết rồi so với desktop thật mà gọi đó là điều kiện tương đương. Ghi cấu hình CPU/RAM/đĩa, đồ họa, bản Ubuntu và những khác biệt chưa kiểm soát được.

Trong môi trường được phép, cài đúng ứng viên đã chọn theo hướng dẫn hiện hành. Các lệnh cơ bản có thể là:

~~~text
APT: sudo apt install TEN_GOI
Snap: sudo snap install TEN_SNAP --channel=KENH_DA_CHON
~~~

Các chuỗi giữ chỗ phải được thay bằng dữ liệu đã xác minh. Không thêm `--classic` hoặc nguồn ngoài chỉ để “cài cho xong”.

### 12.2. Xác định và giữ phiên bản thử

Ghi sau cài:

- APT: tên gói, phiên bản, kiến trúc và nguồn.
- Snap: tên/instance, Version, Rev, Tracking và confinement.
- Đường chạy ứng dụng trong từng môi trường.
- Phiên bản plugin/tài liệu mẫu.

Nếu có cập nhật giữa các lượt, ghi lại và đánh giá có cần tách nhóm kết quả không. Không tự đặt hold vô thời hạn trên máy chỉ để có một số đo ổn định.

### 12.3. Chọn một kịch bản có đầu ra rõ

Ví dụ cho ứng dụng xử lý tài liệu giả:

~~~text
1. Mở bản sao tài liệu mẫu.
2. Xác nhận trang/ký tự/hình ảnh cần kiểm tra.
3. Thực hiện chức năng plugin bắt buộc.
4. Lưu sang tên kết quả riêng.
5. Đóng rồi mở lại kết quả.
6. Xác nhận ứng dụng khác cần trao đổi dữ liệu vẫn đọc được.
~~~

Với VLC, kịch bản có thể là mở một tệp media hợp pháp sẵn có, kiểm tra hình/âm thanh/phụ đề và đường dẫn chứa tệp. Không cần tải media mới hoặc dùng dữ liệu nhạy cảm.

Đầu ra cần là “đạt tiêu chí nào bằng tác vụ nào”, không chỉ “mở được cửa sổ”.

### 12.4. Đo và ghi tài nguyên có phạm vi

Đo thời gian khởi tạo riêng; lặp các lượt cùng điều kiện khi có thể. Ghi mọi lượt, mốc kết thúc và cách tổng hợp, không chỉ chọn lượt nhanh nhất của bên mình thích.

Nếu đo dung lượng, ghi phần nền có sẵn và các phần tăng thêm. Nếu đo RAM, ghi công cụ, tiến trình/phạm vi được tính và trạng thái ứng dụng. Không trộn tổng bộ nhớ một nhóm tiến trình với một tiến trình đơn lẻ mà không giải thích.

Không cần biến bài thành benchmark đầy đủ. Chỉ đo đủ để xác nhận một yêu cầu có ý nghĩa của máy mục tiêu.

### 12.5. Kết thúc thử

Đóng ứng dụng, giữ hồ sơ và kết quả mẫu cần thiết. Với VM dùng riêng cho thử, xử lý môi trường theo quy trình của bạn.

Nếu dọn một bản cài trên máy dùng chung, cần phạm vi gỡ và dữ liệu rõ; không xóa profile/nhóm thư viện/base theo mẫu rộng. Quyết định chọn bản dùng lâu dài và quyết định dọn bản thử là hai bước cần được ghi riêng.

## 13. Mẫu báo cáo lựa chọn

~~~text
Ứng dụng / mục đích:
Máy / bản Ubuntu / kiến trúc:
Thời điểm thu thập:
Phạm vi: metadata / mô phỏng / đã kiểm thử thực tế

Ứng viên APT:
- Tên gói / phiên bản / nguồn:
- Trạng thái cài:
- Gói thực hay chuyển tiếp:
- Phạm vi phụ thuộc theo mô phỏng:
- Đường chạy đã xác minh:

Ứng viên Snap:
- Tên / Publisher:
- Version / Rev / Tracking:
- Confinement / interfaces liên quan:
- Trạng thái cài:
- Base/content/revision giữ lại nếu ảnh hưởng đánh giá:
- Đường chạy đã xác minh:

Yêu cầu bắt buộc:
1. ...
2. ...
3. ...

Ưu tiên:
1. ...
2. ...

Kết quả:
- Chức năng / plugin:
- Tệp / thiết bị:
- Tích hợp:
- Cập nhật / bảo trì:
- Dữ liệu / khôi phục:
- Hiệu năng / dung lượng, điều kiện đo:

Điều chưa biết:
Khác biệt phiên bản hoặc môi trường gây hạn chế:

Quyết định:
- Chọn ứng viên nào, hoặc chưa chọn:
- Bằng chứng quyết định:
- Điều kiện duy trì lựa chọn:
- Bước kiểm thử / theo dõi tiếp:

Chuyển bản nếu có:
- Bảo vệ dữ liệu:
- Profile/đường mặc định:
- Cách kiểm thử trước khi gỡ bản cũ:
- Phạm vi dọn và khôi phục:
~~~

Kết luận nên có đối tượng cụ thể, chẳng hạn:

> Chọn gói G phiên bản V từ nguồn R cho nhóm máy M vì đã đạt plugin và tích hợp bắt buộc; tiếp tục theo quy trình cập nhật đã xác định. Kết quả tốc độ chỉ áp dụng tác vụ mẫu trên cấu hình đã ghi.

Hoặc:

> Chọn snap S từ Publisher P, track T vì tính năng bắt buộc chỉ có ở ứng viên này và tác vụ quyền/dữ liệu đã đạt. Cần theo dõi revision, lịch refresh và kiểm thử plugin khi có thay đổi.

Đừng viết “APT nhanh hơn Snap” hoặc “Snap an toàn hơn APT” như kết luận của một bài thử đơn. Định dạng là một yếu tố trong tập điều kiện đã quan sát.

## 14. Bài tập tình huống

Các ca độc lập. Tên gói, phiên bản, số đo và tiêu chí dưới đây là giả định của đề, không phải kết quả thật của VLC hay một ứng dụng đang được khuyến nghị. Không cài/gỡ phần mềm để tái tạo.

### Bài 1 — Số phiên bản và bản vá

Ứng viên APT hiển thị upstream 2.4 kèm phần phiên bản gói của bản phân phối. Hồ sơ bảo mật đã xác minh cho đúng bản Ubuntu/gói cho biết bản vá lỗi đang xét đã được backport vào phiên bản này. Ứng viên Snap có upstream 2.6.

Một người nói: “APT có số nhỏ hơn nên chắc chắn vẫn thiếu bản vá đó”.

a. Kết luận đúng không theo dữ kiện?

b. Muốn so bản vá cần dùng thông tin nào?

c. Có thể suy từ trường hợp này rằng mọi gói APT đều được vá đầy đủ không?

### Bài 2 — Điều kiện bắt buộc không được bù điểm

Máy cần plugin P để xử lý công việc. Kết quả thử độc lập:

| Tiêu chí | APT | Snap |
|---|---|---|
| Plugin P, bắt buộc | Đạt | Không đạt trong điều kiện chấp nhận |
| Mở tài liệu mẫu | Đạt | Đạt |
| Giao diện người dùng thích hơn | Không ưu tiên | Ưu tiên hơn |
| Thời gian mở | Đạt ngưỡng | Đạt ngưỡng |

a. Có nên chọn Snap chỉ vì giao diện được thích hơn không?

b. Quyết định phù hợp theo dữ kiện hiện tại là gì?

c. Kết luận có áp dụng cho mọi ứng dụng Snap không?

### Bài 3 — Tính năng chỉ có ở ứng viên Snap

Một máy thử cần tính năng F. Hai nguồn đều đã được tổ chức chấp nhận.

| Tiêu chí | APT hiện có | Snap stable ở track đã chọn |
|---|---|---|
| Tính năng F, bắt buộc | Chưa có | Đạt |
| Đọc/lưu dữ liệu mẫu | Đạt | Đạt |
| Quyền tài nguyên cần dùng | Đạt | Đạt |
| Cập nhật/quản trị | Có quy trình | Có quy trình |
| Khôi phục dữ liệu | Đã kiểm thử | Đã kiểm thử |

a. Có cơ sở chọn Snap cho nhu cầu này không?

b. Có cần thêm một PPA chưa được đánh giá để buộc APT có F trước khi ra quyết định không?

c. Cần ghi những thông tin Snap nào để kết quả có thể kiểm chứng lại?

### Bài 4 — Classic không phải strict

Một snap được cài theo classic. Người hỗ trợ chọn nó với lý do duy nhất “mọi Snap đều có strict sandbox nên ứng dụng không truy cập được tài nguyên ngoài interfaces”.

a. Nhận định về snap cụ thể đó có đúng không?

b. Cần ghi lại điều gì trong phần quyền?

c. Gói APT có tự chạy quyền root chỉ vì dùng sudo để cài không?

### Bài 5 — Đường chạy nhầm

Máy có cả hai bản. `type -a demo-editor` cho:

~~~text
demo-editor is /usr/bin/demo-editor
demo-editor is /snap/bin/demo-editor
~~~

Hai lần thử đều gọi `demo-editor` trong cùng shell, không kiểm tra tiến trình. Người đo ghi một lần là APT, một lần là Snap.

a. Có đủ bằng chứng đã thử hai bản không?

b. Cần làm rõ những bước nào?

c. Vì sao chỉ mở hai biểu tượng giống nhau cũng có thể chưa đủ?

### Bài 6 — Gói chuyển tiếp

Metadata gói APT nói nó là gói chuyển tiếp tới cách phân phối Snap. Sau cài, đường thực thi cuối cùng dẫn tới ứng dụng do Snap quản lý.

a. Có hai bản nhị phân độc lập chỉ vì dùng hai lệnh cài khác nhau không?

b. Muốn so cách đóng gói APT với Snap phải xác định lại điều gì?

c. Kết quả tốc độ từ cùng một binary có chứng minh khác biệt hai định dạng không?

### Bài 7 — Quyền tới dữ liệu trên ổ ngoài

Bản APT đọc được tệp mẫu trên ổ ngoài. Strict snap chưa đọc được; chưa kiểm tra interfaces hoặc hướng dẫn của ứng dụng.

a. Có thể kết luận mọi Snap không hỗ trợ ổ ngoài không?

b. Phép kiểm tra tiếp theo là gì?

c. Có nên kết nối mọi interface để làm bài đạt nhanh không?

### Bài 8 — Tách khởi tạo và chạy lặp

Giả định đo cùng một tác vụ với đường chạy đã xác minh, các lượt lặp có điều kiện tương tự. Đây chỉ là dữ liệu của một máy thử:

| Ứng viên | Lần khởi tạo đầu | Ba lượt sau, giây |
|---|---:|---|
| APT | 3,1 giây | 1,1; 1,0; 1,2 |
| Snap | 4,0 giây | 1,4; 1,2; 1,3 |

a. Trung vị ba lượt sau của mỗi ứng viên là bao nhiêu?

b. Chênh trung vị là bao nhiêu?

c. Có nên gộp lần khởi tạo vào nhóm lặp mà không nêu khác biệt không?

d. Dữ kiện có chứng minh mọi Snap chậm hơn mọi gói APT không?

### Bài 9 — Dung lượng không cùng phạm vi

Người đo so `Installed-Size` của một gói APT với tổng dung lượng ứng dụng Snap, base, ba revision và snapshot dữ liệu. Họ kết luận “Snap tốn chính xác gấp bốn lần cho ứng dụng”.

a. Hai phép đo có cùng phạm vi không?

b. Cần tách những thành phần nào?

c. Nếu base đã dùng chung với ứng dụng khác, có nên tính nguyên base là phần tăng thêm riêng của lần cài này không?

### Bài 10 — Tự cập nhật không phải không quản lý được

Một đội dùng APT có cập nhật tự động đã cấu hình. Máy Snap có timer và hold theo quy trình. Một người viết “APT chỉ cập nhật thủ công, Snap hoàn toàn không kiểm soát được giờ”.

a. Câu đó phù hợp dữ kiện không?

b. Cần so những điều gì về vận hành cập nhật?

c. Có nên đổi lịch/hold trên máy đang làm việc chỉ để thử ý kiến đó không?

### Bài 11 — Migration profile

Hai bản cùng mở được tệp văn bản mẫu. Người dùng định chuyển sang Snap và gỡ ngay bản APT, dù chưa thử plugin, profile và tệp cơ sở dữ liệu thật.

a. Phép thử hiện có đã bao phủ yêu cầu chuyển chưa?

b. Nêu ba việc cần làm trước khi gỡ bản cũ.

c. Revert hoặc cài lại bản cũ có tự hoàn tác mọi migration không?

### Bài 12 — Không có ứng viên

APT trên máy không có Candidate cho ứng dụng; Snap Store có một snap nhưng chưa xác minh Publisher. Người học được yêu cầu lập lựa chọn có căn cứ.

a. Có bắt buộc thêm PPA hoặc cài snap ngay không?

b. Kết luận nào phù hợp hiện tại?

c. Thiếu bằng chứng nào cần bổ sung?

### Bài 13 — Publisher và nguồn

Bản APT đến từ một kho bên thứ ba mới được thêm, không phải kho Ubuntu mặc định. Snap có Publisher đã được đối chiếu với dự án. Chưa có thử nghiệm tính năng.

a. Có thể dùng câu “APT từ Ubuntu nên tin cậy hơn” cho ứng viên đã nêu không?

b. Thông tin tin cậy đã xác minh cho Snap có đủ để kết luận ứng dụng đáp ứng mọi yêu cầu không?

c. Hai lớp quyết định nào cần giữ riêng?

### Bài 14 — Sửa câu nhớ sai

Đánh dấu đúng/sai và sửa câu sai:

1. Cùng tên ứng dụng nghĩa là hai bản có cùng tùy chọn build và plugin.
2. Rev Snap là số phiên bản gói Debian có thể so trực tiếp.
3. Metadata giúp chọn phép thử, chưa thay kết quả thử chức năng.
4. Thư viện đóng kèm không cần ai theo dõi bản vá.
5. Strict có thể giới hạn truy cập, nhưng phải xem interfaces thực tế.
6. `apt update` refresh mọi ứng dụng Snap trên máy.
7. Gỡ bản không được chọn nên thực hiện sau khi bảo vệ dữ liệu và xác minh bản thay thế.
8. Chưa chọn được là kết quả hợp lệ nếu điều kiện bắt buộc còn chưa biết.
9. Một ứng dụng từ APT luôn chạy với toàn quyền root.
10. Snap snapshot là bản sao toàn bộ mọi dữ liệu của hệ thống.
11. Hai ứng viên khác phiên bản cần được ghi là một giới hạn khi so tác động định dạng.
12. Kết luận cần nêu ứng dụng, phiên bản, môi trường và tác vụ được kiểm tra.

## 15. Hướng dẫn đáp án

### Bài 1

a. Không. Đề đã cho bằng chứng backport đúng gói/bản phát hành.

b. Phiên bản gói đầy đủ, đúng bản Ubuntu, thông báo/changelog hoặc trạng thái vá liên quan. Không chỉ so chuỗi upstream.

c. Không. Cần kiểm tra phạm vi hỗ trợ của từng gói/nguồn và bản vá cụ thể.

### Bài 2

a. Không. Điều kiện bắt buộc không được bù bằng một ưu tiên khác.

b. Chọn ứng viên APT theo dữ kiện đã thử, hoặc tiếp tục điều tra Snap nếu có một phương án thay plugin/điều kiện được chấp nhận. Chưa có dữ kiện để bỏ nhu cầu P.

c. Không. Kết luận chỉ nói về ứng viên, phiên bản và điều kiện của đề.

### Bài 3

a. Có. Các điều kiện bắt buộc đã được xác minh cho ứng viên Snap, còn APT hiện có chưa đáp ứng F.

b. Không bắt buộc. Một nguồn mới cần đánh giá riêng; không thêm chỉ để giữ cuộc so sánh có hai bên bằng phiên bản.

c. Tên/instance, Publisher, Version, Rev, Tracking, confinement/interfaces liên quan, môi trường, thời điểm và kết quả thử. Ghi cả chính sách cập nhật được dùng.

### Bài 4

a. Không. Classic khác strict; không lấy nhãn Snap chung thay cho confinement cụ thể.

b. Mức confinement thật, quyền/tài nguyên cần dùng, interfaces nếu phù hợp và điều kiện tin cậy đã chấp nhận.

c. Không. Quyền cài đặt và quyền chạy là hai việc khác nhau. Ứng dụng chạy theo tài khoản và chính sách thực tế của tiến trình.

### Bài 5

a. Chưa đủ. Hai lần gọi cùng tên có thể cùng chọn một bản theo môi trường shell.

b. Xác minh đường chạy, alias/function nếu có, phiên bản/revision và cách ứng dụng xử lý instance đang mở. Dùng đường gọi rõ cho từng ứng viên trong môi trường thử.

c. Launcher có thể trỏ cùng bản hoặc mở/tái sử dụng tiến trình cũ. Cần xác minh đối tượng thực thi, không chỉ biểu tượng.

### Bài 6

a. Không. Lệnh cài khác nhau chưa tạo hai binary độc lập khi có cơ chế chuyển tiếp.

b. Xác định có một gói chương trình APT thực sự phù hợp hay không và đường thực thi của nó.

c. Không. Đo cùng binary không cô lập tác động của hai cách đóng gói như đã tuyên bố.

### Bài 7

a. Không. Đang có một lỗi chức năng trên một ứng viên trong trạng thái chưa điều tra đủ.

b. Xem confinement, kết nối interface liên quan, vị trí/mount/quyền tệp, tài liệu ứng dụng và phép thử với cấu hình được chấp nhận.

c. Không. Chỉ cân nhắc quyền cần thiết và kiểm tra tác động. Nếu cần quyền vượt chính sách chấp nhận, đó là lý do không chọn trong môi trường này.

### Bài 8

a. APT: trung vị 1,1 giây; Snap: trung vị 1,3 giây.

b. 0,2 giây trong nhóm lượt lặp đã cho.

c. Không nên gộp mà không giải thích. Khởi tạo profile/cache là một điều kiện khác, cần báo riêng.

d. Không. Dữ liệu chỉ mô tả hai ứng viên trên một cấu hình/tác vụ với số lượt nhỏ. Cần ngưỡng sử dụng và điều kiện đo để đánh giá ý nghĩa thực tế.

### Bài 9

a. Không. Một bên là metadata của một gói, bên kia là nhiều lớp nội dung và dữ liệu.

b. Tải xuống, phần sau cài, phụ thuộc/base/content dùng chung, revision giữ lại, dữ liệu/cache và snapshot. Ghi nền trước cài để đo phần tăng thêm.

c. Không trong phép đo tăng thêm nếu nó đã có trước và không đổi do lần cài. Có thể báo riêng tổng hạ tầng cần nếu mục tiêu là triển khai từ nền chưa có, nhưng phải đặt cùng một phạm vi cho cả hai.

### Bài 10

a. Không. Đề đã có cơ chế tự động/quản lý ở cả hai môi trường.

b. Lịch, phạm vi hold, nguồn/kênh, quyền kích hoạt thay đổi, kiểm thử, theo dõi bản vá và xác minh sau cập nhật.

c. Không cần. Trước hết đọc cấu hình hiện tại và dùng môi trường thử cho thay đổi nếu có mục đích được phép.

### Bài 11

a. Chưa. Mở một tệp đơn giản không kiểm tra plugin, profile hoặc migration cơ sở dữ liệu.

b. Ví dụ: bảo vệ dữ liệu/profile theo hướng dẫn, thử trên bản sao riêng, kiểm tra plugin và mở/lưu/mở lại, xác định đúng đường chạy/mặc định, lập phương án khôi phục.

c. Không. Binary và dữ liệu có phạm vi thay đổi khác nhau. Cần đường khôi phục ứng dụng cụ thể.

### Bài 12

a. Không. Thêm nguồn hoặc cài là thay đổi riêng, chưa có căn cứ chỉ từ nhu cầu điền bảng.

b. “Chưa chọn: APT chưa có ứng viên trong nguồn hiện tại; Publisher Snap chưa xác minh.”

c. Xác định đường phân phối được hỗ trợ và chấp nhận, đúng bản Ubuntu/kiến trúc, danh tính publisher và các phép thử bắt buộc. Không bịa Candidate hoặc danh tính từ tên quen thuộc.

### Bài 13

a. Không. Ứng viên APT đang đến từ nguồn bên thứ ba, nên phải đánh giá chính nguồn đó.

b. Chưa. Danh tính phát hành không thay kết quả chức năng/tích hợp/dữ liệu.

c. Tin cậy/bảo trì của nguồn và khả năng đáp ứng yêu cầu kỹ thuật/nghiệp vụ. Cả hai đều cần, không dùng cái này thay cái kia.

### Bài 14

| Câu | Đáp án | Giải thích |
|---|---|---|
| 1 | Sai | Phải kiểm tra phiên bản, build và thành phần thực tế |
| 2 | Sai | Rev và phiên bản Debian không cùng hệ định danh |
| 3 | Đúng | Thử nghiệm cung cấp bằng chứng ở mức khác metadata |
| 4 | Sai | Thành phần đóng kèm vẫn cần được bảo trì |
| 5 | Đúng | Quyền cần được đọc trong cấu hình cụ thể |
| 6 | Sai | Hai hệ quản lý có đường cập nhật riêng |
| 7 | Đúng | Dọn sau khi đã kiểm chứng phương án thay thế |
| 8 | Đúng | Chưa biết cần được ghi và xử lý bằng bước kiểm tra tiếp |
| 9 | Sai | Quyền chạy tùy tài khoản và chính sách, không tự là root |
| 10 | Sai | Snapshot Snap có phạm vi dữ liệu cụ thể |
| 11 | Đúng | Không quy mọi khác biệt phiên bản thành khác biệt định dạng |
| 12 | Đúng | Kết luận có phạm vi giúp người khác kiểm chứng |

## 16. Tự đánh giá kết quả

Bạn hoàn thành bài khi có thể trả lời rõ:

- Hai ứng viên thật là gì và có phải hai bản độc lập không?
- Ai phát hành/bảo trì mỗi ứng viên, dữ liệu nguồn mới đến mức nào?
- Các yêu cầu bắt buộc đã đạt, không đạt hay chưa biết?
- Phép thử có gọi đúng bản và dùng dữ liệu tách biệt không?
- Chính sách cập nhật, quyền và đường dữ liệu có phù hợp môi trường không?
- Số đo có cùng phạm vi và điều kiện không?
- Quyết định chọn/chưa chọn dựa trên bằng chứng nào?
- Nếu chuyển bản, dữ liệu và bản cài trước được xử lý như thế nào?

Lựa chọn có chất lượng là lựa chọn gắn với ứng dụng và công việc cụ thể. Khi phiên bản, nguồn, yêu cầu hoặc chính sách thay đổi, bảng bằng chứng cho biết điều gì cần đánh giá lại, thay vì biến một sở thích định dạng thành quy tắc cho mọi máy.

