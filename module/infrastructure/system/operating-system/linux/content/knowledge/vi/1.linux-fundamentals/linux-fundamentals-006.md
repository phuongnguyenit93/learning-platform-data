# Đặc điểm của Ubuntu Desktop, Ubuntu Server và Ubuntu Minimal

Cùng là Ubuntu, một laptop có màn hình đăng nhập đồ họa, một máy chủ chỉ có console và một máy ảo cloud gần như không có công cụ tương tác có thể phục vụ ba cách sử dụng rất khác nhau. Sự khác biệt quan trọng nằm ở **mục tiêu sử dụng, tập gói mặc định, cách triển khai và cách vận hành**, không chỉ ở việc có giao diện đồ họa hay không.

Bài học thuộc phần Tổng quan Linux. Sau bài này, người học cần chọn được nền cài đặt thích hợp cho máy trạm hoặc máy chủ, giải thích đúng từ “Minimal”, và kiểm tra trạng thái thực tế trước khi làm việc với APT, Snap, Netplan, kernel hay nâng cấp LTS.

## 1. Cùng nền Ubuntu, khác cách đóng gói cho công việc

Ubuntu Desktop và Ubuntu Server cùng thuộc hệ sinh thái Ubuntu, sử dụng hạ tầng gói của Ubuntu. Một máy Desktop có thể chạy dịch vụ web; một máy Server có thể được cài thêm môi trường đồ họa. Tên của ảnh cài đặt thể hiện điểm xuất phát và cách tích hợp mặc định, không phải rào cản tuyệt đối về loại ứng dụng được chạy. Tài liệu [quản lý phần mềm Ubuntu Server](https://ubuntu.com/server/docs/tutorial/managing-software/) giải thích sự khác nhau về tập phần mềm được chọn từ Ubuntu Archive.

Cần tách bốn câu hỏi khi so sánh:

1. **Phiên bản phát hành nào?** Ví dụ Ubuntu 24.04 LTS; phiên bản phát hành xác định nền gói và nhánh bảo trì.
2. **Dạng hệ thống nào?** Desktop cho tương tác đồ họa, Server cho dịch vụ, hoặc một ảnh cloud được tối giản.
3. **Ảnh nào và môi trường nào?** ISO cài đặt, ảnh đĩa máy ảo và root filesystem của container không có cùng cách khởi động.
4. **Máy hiện tại đã được thay đổi ra sao?** Sau nhiều lần cài và gỡ gói, hệ thống có thể khác đáng kể cấu hình ban đầu.

Không nên dùng một dấu hiệu duy nhất, chẳng hạn tên hostname, thiếu một lệnh, hoặc một dòng trong `/etc/os-release`, để kết luận đầy đủ máy thuộc loại nào và đã được cài những gì.

## 2. Ubuntu Desktop: ưu tiên người dùng tương tác trực tiếp

Ubuntu Desktop hướng tới máy tính cá nhân và máy trạm, với môi trường đồ họa và các tích hợp phục vụ sử dụng trực tiếp. Người dùng có thể làm việc với cửa sổ ứng dụng, trình duyệt, thiết lập màn hình, âm thanh, thiết bị ngoại vi và công cụ cài phần mềm. [Trang Ubuntu Desktop](https://ubuntu.com/download/desktop) là nơi đối chiếu các đặc điểm và yêu cầu của từng bản tải xuống.

### 2.1. Điểm mạnh thực tế

- Dễ bắt đầu đối với người cần vừa đọc tài liệu, dùng trình duyệt và thực hành terminal trên cùng máy.
- Phù hợp với công việc lập trình có IDE, ứng dụng văn phòng, họp trực tuyến hoặc phần mềm đồ họa.
- Có môi trường thuận tiện để kiểm tra tương tác phần cứng như nhiều màn hình, Wi-Fi, Bluetooth và âm thanh.
- Vẫn cung cấp công cụ dòng lệnh và cơ chế quản trị Linux; học Desktop không loại trừ việc học shell, systemd hoặc APT.

Một máy Desktop trong phòng học giúp người mới thao tác thuận lợi, nhưng việc học quản trị vẫn nên bao gồm terminal và khả năng giải thích cấu hình thực tế.

### 2.2. Tập ứng dụng phụ thuộc lựa chọn cài đặt

Không phải mọi lần cài Ubuntu Desktop đều có cùng bộ ứng dụng. Chẳng hạn, tài liệu cài Ubuntu Desktop 24.04 phân biệt **Default selection** với **Extended selection**; lựa chọn mở rộng bổ sung các công cụ văn phòng và tiện ích. Các tên lựa chọn có thể đổi theo phiên bản trình cài đặt. Xem [hướng dẫn cài Desktop 24.04](https://ubuntu.com/desktop/docs/en/24.04/tutorial/install-ubuntu-desktop/).

Vì vậy, “Desktop cài tối giản” vẫn có thể là một hệ thống với môi trường đồ họa. Việc không có ứng dụng văn phòng không làm nó trở thành ảnh Minimal Ubuntu dành cho cloud.

### 2.3. Chi phí vận hành cần tính

Môi trường đồ họa, ứng dụng và dịch vụ người dùng tạo thêm nhu cầu tài nguyên và thành phần cần bảo trì. Tuy nhiên, không thể suy ra một mức RAM cố định chỉ từ nhãn Desktop: tài nguyên thực tế phụ thuộc phiên bản, ứng dụng đang mở, driver và workload.

Trên laptop của lập trình viên, chi phí này thường hợp lý vì giao diện trực tiếp là yêu cầu công việc. Trên một máy ảo chỉ chạy API và không có ai dùng desktop, cần giải thích lợi ích của việc cài thêm đồ họa trước khi bổ sung tập gói đó.

## 3. Ubuntu Server: ưu tiên dịch vụ và quản trị hệ thống

Ubuntu Server cung cấp nền cho các hệ thống như máy chủ ứng dụng, lưu trữ, cơ sở dữ liệu và hạ tầng. Trong cách cài phổ biến từ ảnh Server, người quản trị làm việc qua console hoặc SSH và không có môi trường desktop được cài sẵn. [Hướng dẫn cài Ubuntu Server](https://ubuntu.com/tutorials/install-ubuntu-server) mô tả luồng cài đặt tương tác bằng giao diện dạng văn bản.

### 3.1. Những đặc điểm vận hành quan trọng

- Dịch vụ cần chạy ổn định mà không phụ thuộc một người dùng đang đăng nhập đồ họa.
- Quản trị từ xa, log, trạng thái service và cấu hình có thể tái tạo trở thành công cụ làm việc chính.
- Workload quyết định tài nguyên: một DNS thử nghiệm và một cơ sở dữ liệu lớn đều có thể chạy trên Server nhưng cần cấu hình máy hoàn toàn khác nhau.
- Cần chuẩn bị đường truy cập và khôi phục, nhất là khi máy không có màn hình hoặc nằm trong trung tâm dữ liệu.

“Server không có GUI” không có nghĩa hệ thống chỉ thực hiện được ít công việc. Nhiều ứng dụng máy chủ cung cấp giao diện web, trong khi bản thân hệ điều hành vẫn được quản trị bằng dòng lệnh.

### 3.2. Không đồng nghĩa đã có sẵn mọi dịch vụ

Một bản cài Server không tự động là web server, database server và file server cùng lúc. Dịch vụ cụ thể được cài, cấu hình và vận hành theo yêu cầu.

Cũng không nên mặc định SSH luôn sẵn dùng. Khả năng truy cập phụ thuộc việc có cài OpenSSH server, tài khoản và khóa đăng nhập, mạng, trạng thái dịch vụ cùng các lớp lọc truy cập. Ảnh cloud có thể chuẩn bị các yếu tố này theo quy trình riêng; ISO cài tương tác có lựa chọn khác.

### 3.3. Cài đặt tương tác và tự động

Với một máy học tập, có thể dùng trình cài Server tương tác. Với nhiều máy cần cấu hình nhất quán, có thể dùng quy trình tự động hóa phù hợp, chẳng hạn autoinstall khi triển khai từ trình cài đặt hoặc cloud-init với ảnh cloud. Cần phân biệt công cụ xử lý giai đoạn cài hệ điều hành với công cụ thiết lập một instance đã có ảnh hệ điều hành.

Trong bài này, người học chỉ cần nhận ra rằng **ảnh được chọn và cơ chế khởi tạo là một phần thiết kế triển khai**. Việc sao chép thủ công các thay đổi không được ghi lại trên nhiều máy sẽ khiến kết quả khó kiểm tra dù tất cả cùng mang tên Ubuntu Server.

## 4. Ubuntu Minimal: phải nói rõ “minimal” ở ngữ cảnh nào

“Minimal” là từ dễ gây hiểu nhầm vì có thể xuất hiện trong tên ảnh, lựa chọn cài đặt hoặc tên gói. Không nên coi mọi trường hợp là một phiên bản thứ ba có tập gói bất biến.

### 4.1. Minimal Ubuntu trong ngữ cảnh ảnh cloud

Trong ngữ cảnh này, Minimal Ubuntu là ảnh Ubuntu được thu gọn để phục vụ triển khai tự động, với ít tiện ích dành cho người đăng nhập tương tác. [Tài liệu chính thức về ảnh base và minimal](https://ubuntu.com/cloud/public-cloud/docs/all-clouds-explanation/ubuntu-base-and-minimal-images/) là nguồn đối chiếu mục đích và cơ chế sử dụng.

Ảnh nhỏ giúp giảm phần nền cần mang theo cho một workload. Đổi lại, người vận hành có thể không có sẵn tiện ích quen thuộc hoặc tài liệu cục bộ. Chương trình cần dùng vẫn có thể được bổ sung từ nguồn gói được hỗ trợ.

Không được biến lợi ích “thu gọn” thành khẳng định rằng mọi ứng dụng chạy nhanh hơn một tỷ lệ cố định. Khởi động ảnh, tốc độ tải ảnh và thời gian xử lý của ứng dụng là những phép đo khác nhau. Cần đo chúng trong môi trường cụ thể.

### 4.2. Các cách dùng từ cần phân biệt

| Cách dùng | Ý nghĩa cần kiểm tra | Điều không nên suy ra |
| --- | --- | --- |
| Minimal Ubuntu cloud image | Một ảnh cloud có tập gói được thu gọn, dành cho môi trường triển khai tương ứng | Không suy ra có cùng tập gói với mọi ảnh Ubuntu tối giản khác |
| Lựa chọn cài ít ứng dụng của Desktop | Vẫn là Desktop nhưng giảm ứng dụng được cài ban đầu | Không suy ra không có giao diện đồ họa |
| Lựa chọn giảm tập gói của trình cài Server, nếu bản đang dùng cung cấp | Một biến thể lựa chọn gói trong quy trình cài Server | Không suy ra đó là cùng artifact với cloud image |
| Gói `ubuntu-minimal` | Metapackage mô tả tập phụ thuộc cho phần nền tối thiểu | Không dùng sự có mặt của gói này làm chứng cứ duy nhất rằng máy được tạo từ Minimal cloud image |
| Container Ubuntu gọn | Một môi trường filesystem và gói chạy theo mô hình container | Không coi nó là máy ảo Ubuntu đầy đủ có kernel riêng |

Trang [gói ubuntu-minimal của Ubuntu 24.04 LTS](https://packages.ubuntu.com/en/noble/ubuntu-minimal) mô tả đây là “Minimal core of Ubuntu”. Metapackage chủ yếu biểu diễn quan hệ phụ thuộc; nó không phải một ảnh đĩa có thể boot.

Khi ai đó yêu cầu “cài Ubuntu Minimal”, cần xác định artifact đích: máy vật lý, máy ảo cloud, hệ thống Server giảm gói hay Desktop ít ứng dụng. Từ khóa này chưa đủ để quyết định đường triển khai.

### 4.3. Ít gói không đồng nghĩa ít trách nhiệm

Giảm thành phần có thể giảm số gói cần theo dõi, nhưng không thay thế việc cập nhật, phân quyền, bảo vệ thông tin đăng nhập, giám sát và sao lưu. Nếu thêm một ứng dụng lớn cùng nhiều phụ thuộc vào ảnh nhỏ, hệ thống sau triển khai có thể không còn nhỏ theo nghĩa ban đầu.

Mặt khác, không cần cài mọi công cụ chẩn đoán vào mọi instance chỉ vì chúng tiện dùng. Có thể định nghĩa rõ tập công cụ cần thiết, log phải thu thập và phương án điều tra của môi trường. Với người mới cần tra cứu trực tiếp trên máy, bản Server thông thường thường thuận tiện hơn một môi trường được tối giản mạnh.

## 5. So sánh theo tiêu chí lựa chọn

Bảng sau mô tả các điểm xuất phát phổ biến. Cấu hình thật phải được xác minh theo ảnh và phiên bản cụ thể.

| Tiêu chí | Ubuntu Desktop | Ubuntu Server thông thường | Minimal Ubuntu cloud image |
| --- | --- | --- | --- |
| Người dùng chính | Người làm việc trực tiếp trên máy | Người vận hành dịch vụ | Hệ thống tự động triển khai workload |
| Cách tương tác phổ biến | GUI kết hợp terminal | Console, SSH và công cụ quản trị | API cloud, cấu hình khởi tạo, SSH khi cần |
| Đồ họa desktop mặc định | Có | Thường không | Thường không |
| Công cụ tương tác | Thuận tiện cho công việc cá nhân | Có nền quản trị máy chủ | Giảm công cụ và tài liệu không cần thiết cho workload |
| Tập ứng dụng ban đầu | Theo lựa chọn của trình cài Desktop | Nền cho các vai trò máy chủ được bổ sung | Tập nền thu gọn theo ảnh |
| Cách triển khai phổ biến | ISO trên PC hoặc máy ảo | ISO, tự động cài hoặc ảnh máy ảo | Ảnh cloud/ảnh đĩa theo nền tảng |
| Điều cần chuẩn bị thêm | Ứng dụng và tích hợp thiết bị theo công việc | Dịch vụ, cấu hình vận hành, truy cập từ xa | Bootstrap, phụ thuộc workload và quy trình điều tra |
| Đánh đổi chính | Nhiều thành phần hỗ trợ trải nghiệm trực tiếp | Cần làm quen quản trị không có desktop | Cần tự động hóa tốt và chấp nhận môi trường tương tác ít tiện nghi |

### 5.1. Không dùng nhãn để suy ra kernel

Desktop, Server và cloud image có thể dùng các lựa chọn kernel khác nhau theo nền tảng, phần cứng và chính sách cập nhật. Cũng có trường hợp chúng dùng cùng dòng kernel. Vì vậy, cả hai khẳng định “Desktop và Server luôn có kernel khác nhau” và “mọi Ubuntu luôn dùng đúng một kernel” đều thiếu điều kiện.

Để quản trị, cần đọc phiên bản kernel đang chạy bằng `uname -r`, kiểm tra các gói kernel và biết loại máy. Đây là cơ sở tốt hơn để giải thích driver, hỗ trợ phần cứng hoặc nhu cầu reboot sau cập nhật.

### 5.2. Không so tài nguyên bằng các con số không cùng điều kiện

Dung lượng tệp ISO, dung lượng ảnh đĩa nén, dung lượng filesystem đã cài và RAM đang dùng là bốn đại lượng khác nhau. Không thể lấy ISO Desktop so với ảnh cloud nén rồi kết luận chênh lệch RAM.

Khi đo hai máy, cần giữ cùng phiên bản phát hành, kiến trúc, số CPU, RAM cấp phát, thời điểm cập nhật, ứng dụng và workload. Nếu không giữ được, hãy ghi rõ khác biệt thay vì biến kết quả thành đặc điểm cố định của một loại Ubuntu.

Yêu cầu phần cứng cũng thay đổi theo bản phát hành. Trước khi cài, đối chiếu trang tải và tài liệu của chính phiên bản được chọn; không dùng một bộ yêu cầu cũ cho mọi Ubuntu LTS.

## 6. Chọn nền theo bốn tình huống

### Tình huống A — Máy học tập và phát triển cá nhân

Một học viên cần mở trình duyệt, IDE, video bài giảng và terminal trên cùng laptop. **Desktop** là lựa chọn hợp lý vì giao diện đồ họa là nhu cầu công việc. Có thể tạo thêm máy ảo Server để thực hành quản trị từ xa mà không biến máy cá nhân thành môi trường thí nghiệm duy nhất.

### Tình huống B — Máy ảo chạy dịch vụ nội bộ

Một nhóm cần một máy ảo chạy ứng dụng API, quản trị qua SSH và có lịch sao lưu. **Server thông thường** là điểm xuất phát dễ vận hành. Nhóm cần định nghĩa gói ứng dụng, tài khoản, log và quy trình phục hồi; không cần cài desktop nếu công việc không dùng đến nó.

### Tình huống C — Nhiều instance được tạo lại tự động

Một hệ thống tạo nhiều máy ảo từ mẫu, dùng cấu hình khởi tạo và thay instance lỗi bằng instance mới. **Minimal cloud image** có thể phù hợp nếu đã biết gói nào cần cài và có kênh thu log. Phải xác minh ảnh đúng nhà phát hành, đúng nền tảng, phiên bản và kiến trúc.

### Tình huống D — “Máy yếu nên chọn Minimal”

Cần hỏi máy đó làm gì. Nếu công việc đòi hỏi desktop, chỉ chọn một ảnh server tối giản chưa đáp ứng yêu cầu. Nếu máy chỉ chạy một dịch vụ nhỏ, Server hoặc một nền thu gọn có thể phù hợp; tài nguyên cuối cùng vẫn phải tính theo dịch vụ.

Không nên nhầm tiết kiệm dung lượng ảnh với khả năng chạy tốt workload. Chạy trình duyệt nhiều tab trên một máy ít RAM vẫn có thể thiếu bộ nhớ dù hệ điều hành ban đầu rất gọn.

## 7. Thực hành nhận diện hệ thống đang dùng

Thực hiện trong terminal của một máy Ubuntu học tập. Các lệnh dưới đây chỉ đọc. Không cần chuyển loại hệ thống hoặc cài thêm gói để hoàn thành bài.

### 7.1. Nhận diện phiên bản, kiến trúc và kernel

```bash
cat /etc/os-release
uname -r
uname -m
```

Ghi tên bản phát hành, kernel và kiến trúc. `/etc/os-release` có thể không ghi rõ rằng hệ thống bắt đầu từ Desktop ISO hay Minimal cloud image. Nếu cần xác định nguồn gốc ảnh, phải đối chiếu hồ sơ triển khai hoặc metadata nền tảng, thay vì chỉ dựa vào tên hệ điều hành.

### 7.2. Quan sát metapackage

```bash
dpkg-query -W -f='${binary:Package}\t${Status}\n' ubuntu-desktop ubuntu-desktop-minimal ubuntu-server ubuntu-minimal
```

Một số tên có thể không tồn tại hoặc chưa được cài trên máy đang quan sát; thông báo đó là dữ kiện hợp lệ. Chú ý trạng thái có `install ok installed`, không coi mọi dòng có tên gói là gói đang cài đầy đủ.

Kết quả giúp hiểu tập gói được chọn nhưng không đủ để tái dựng toàn bộ lịch sử hệ thống. Có thể gỡ một metapackage trong khi nhiều gói phụ thuộc trước đây vẫn còn; cũng có thể cài bổ sung metapackage sau khi tạo máy.

### 7.3. Quan sát mục tiêu khởi động và dịch vụ đồ họa

Trên máy dùng systemd:

```bash
systemctl get-default
systemctl status display-manager.service --no-pager
```

`graphical.target` thường liên quan đến việc khởi động môi trường đồ họa; `multi-user.target` thường được dùng cho hệ thống không khởi động desktop. Nếu không có display manager, lệnh thứ hai có thể báo không tìm thấy unit.

Các kết quả này phản ánh cấu hình đang có, không phải giấy chứng nhận loại ảnh cài. Một máy Desktop có thể được đặt khởi động vào chế độ không đồ họa; một máy Server đã cài thêm GUI có thể khởi động đồ họa.

Nếu môi trường không chạy systemd, chẳng hạn một số container, ghi nhận điều đó và bỏ qua bước này. Không cần cố khởi chạy systemd để làm cho kết quả giống máy ảo.

### 7.4. Kiểm tra công cụ có sẵn

```bash
command -v man
command -v snap
command -v cloud-init
command -v unminimize
```

Có đường dẫn nghĩa là shell tìm thấy lệnh; không có đầu ra thường có nghĩa không tìm thấy lệnh trong phạm vi tìm kiếm hiện tại. Việc thiếu `man` hoặc có `cloud-init` không đủ để kết luận chắc chắn loại ảnh.

Nếu có `snap`, có thể quan sát các snap đã cài bằng:

```bash
snap list
```

Lệnh này có thể báo lỗi khi dịch vụ liên quan không hoạt động hoặc môi trường không hỗ trợ cách dùng đó. Hãy ghi kết quả và điều kiện môi trường, không đổi cấu hình chỉ để đạt một đầu ra mong muốn.

### 7.5. Quan sát tài nguyên và mạng

```bash
free -h
df -h /
systemctl is-active NetworkManager.service
systemctl is-active systemd-networkd.service
ip -brief address
```

Ghi cả trạng thái không active hoặc unit không tồn tại. Một trong các công cụ có thể chưa được cài trong môi trường cực gọn; ghi nhận sự thiếu vắng thay vì coi đây là lỗi hệ điều hành.

Các lệnh dịch vụ chỉ cho biết trạng thái của những bộ quản lý mạng đó. Cần phối hợp với cấu hình và interface để xác định ai đang quản lý kết nối. Không bật thêm một bộ quản lý mạng hoặc sửa Netplan trong bài quan sát này.

### Mẫu ghi chép

| Mục | Kết quả quan sát | Giới hạn của kết luận |
| --- | --- | --- |
| Phiên bản Ubuntu | Tự điền | Chưa xác định đầy đủ nguồn gốc ảnh |
| Kernel và kiến trúc | Tự điền | Chưa cho biết toàn bộ gói đã cài |
| Metapackage | Tự điền | Có thể đã đổi sau triển khai |
| Desktop/display manager | Tự điền | Thể hiện cấu hình hiện tại |
| Công cụ bị thiếu | Tự điền | Chưa đủ chứng minh ảnh Minimal |
| RAM và filesystem | Tự điền | Chỉ là ảnh chụp tại thời điểm quan sát |
| Môi trường triển khai | Máy vật lý, VM hoặc container | Ảnh hưởng cách diễn giải PID 1, kernel và thiết bị |

## 8. Liên hệ với các công việc quản trị tiếp theo

### APT và Snap

Trước khi cài ứng dụng, kiểm tra công cụ và dịch vụ sẵn có, nguồn phần mềm và nhu cầu thực tế. Học cách dùng APT trên Server cũng có giá trị trên Desktop; khác biệt chủ yếu nằm ở gói đã có và cách vận hành xung quanh.

Không dùng `apt autoremove` như một cách chung để “chuyển Desktop thành Server”. Lệnh gỡ gói phụ thuộc trạng thái quản lý gói cụ thể; có thể loại bỏ thành phần vẫn cần cho công việc. Thay đổi nền hệ thống cần danh sách mong muốn và phương án khôi phục rõ ràng.

### Netplan và dịch vụ mạng

Không sao chép cấu hình chỉ vì hai máy cùng chạy Ubuntu. Cần xác định phiên bản, interface, backend và nguồn tạo cấu hình; trên cloud, một số tệp có thể được sinh từ cơ chế khởi tạo. Trình cài Server sử dụng Netplan cho phần cấu hình mạng mà nó hỗ trợ; xem [màn hình Network trong tài liệu Subiquity](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/screen-by-screen.html#network).

Một cấu hình phù hợp với máy Server ở trung tâm dữ liệu chưa chắc phù hợp laptop thường xuyên đổi Wi-Fi. Bài toán sử dụng quyết định cách quản lý kết nối.

### Mở rộng một hệ thống tối giản

Nếu cần thêm vài tiện ích, xác định và cài những gói cần thiết theo quy trình quản lý gói. Với một số Minimal cloud image có lệnh `unminimize`, lệnh này phục vụ khôi phục môi trường tương tác gần bản Server thông thường hơn, không phải cài GUI Desktop. Đây là thay đổi tập gói và tài liệu, nên chỉ thực hiện có chủ đích trên môi trường phù hợp.

### Nâng cấp LTS

Desktop, Server và Minimal vẫn cần một kế hoạch nâng cấp phù hợp với workload. Cần kiểm tra phiên bản nguồn, đường nâng cấp được hỗ trợ, gói bên thứ ba, khả năng tương thích và cách khôi phục. Đổi từ bộ ứng dụng Desktop sang Server là thay đổi vai trò hoặc tập gói; nâng từ một bản Ubuntu LTS sang LTS khác là thay đổi bản phát hành. Hai việc này không đồng nghĩa.

Trong vận hành, có thể chọn nâng cấp tại chỗ hoặc triển khai máy mới từ ảnh đích rồi chuyển workload theo quy trình đã kiểm chứng. Loại ảnh là một đầu vào của quyết định, không thay thế đánh giá dữ liệu và thời gian gián đoạn.

## 9. Tự kiểm tra và tự đối chiếu

### Câu hỏi

1. Máy cài từ Desktop ISO nhưng đang chạy Nginx có trở thành Ubuntu Server chỉ vì dịch vụ đó không?
2. Một máy Ubuntu không có lệnh `man`. Có đủ bằng chứng kết luận đó là Minimal cloud image không?
3. Gói `ubuntu-minimal` đã được cài có chứng minh máy không có GUI không?
4. Vì sao không so dung lượng ISO Desktop với dung lượng ảnh cloud nén để kết luận mức RAM tiết kiệm?
5. Một nhóm mới học Linux muốn thực hành dịch vụ trên một VM, thường xuyên tra tài liệu cục bộ và kiểm tra trực tiếp. Server thông thường và Minimal cloud image có đánh đổi gì?
6. Hai máy cùng một Ubuntu LTS nhưng `uname -r` khác nhau có nhất thiết do một máy là Desktop, máy kia là Server không?

### Gợi ý đối chiếu

1. Không. Nó là hệ thống Ubuntu có thêm workload máy chủ; nhãn nguồn cài đặt và vai trò đang sử dụng là hai thông tin khác nhau.
2. Chưa đủ. Công cụ có thể bị gỡ hoặc môi trường được tùy biến. Cần xem hồ sơ ảnh và tập cấu hình liên quan.
3. Không. Đây là metapackage cho nền tối thiểu; môi trường đồ họa có thể được cài cùng nhiều gói khác.
4. Hai con số đo các artifact lưu trữ khác nhau, không đo bộ nhớ của cùng workload. Cần phép đo cùng điều kiện cho đại lượng muốn đánh giá.
5. Server thông thường thuận tiện hơn khi tương tác và học chẩn đoán. Minimal có thể giảm phần nền nhưng yêu cầu chuẩn bị thêm công cụ, tự động hóa và cách thu thập thông tin.
6. Không. Cần xét loại ảnh, phần cứng, lựa chọn dòng kernel và lịch sử cập nhật; kiểm tra dữ kiện thực tế thay vì suy từ nhãn.

Khi đề xuất lựa chọn Ubuntu cho một hệ thống, hãy nêu rõ workload, người sử dụng, cách triển khai, tập gói cần có và cách khôi phục. Một lựa chọn có căn cứ phải giải thích được cả lợi ích lẫn công việc vận hành đi kèm.