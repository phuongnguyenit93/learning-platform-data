# Nguyên tắc đặc quyền tối thiểu và thu hẹp bề mặt tấn công

## Vì sao cần giới hạn quyền và giảm bề mặt tấn công?

Một hệ thống máy tính thường có nhiều tài khoản người dùng, tiến trình, dịch vụ nền, cổng mạng, thư viện và giao diện quản trị. Mỗi thành phần cần một số quyền để hoàn thành công việc. Nếu mọi tài khoản và dịch vụ đều có quyền quản trị, hoặc máy chủ bật nhiều chức năng không sử dụng, một lỗi nhỏ cũng có thể tạo cơ hội cho kẻ tấn công chiếm quyền rộng hơn.

**Nguyên tắc đặc quyền tối thiểu (Principle of Least Privilege – PoLP)** yêu cầu mỗi người dùng, tiến trình, dịch vụ hoặc thành phần chỉ được cấp những quyền cần thiết để thực hiện nhiệm vụ đã xác định, trong phạm vi và khoảng thời gian cần thiết. Khi nhiệm vụ thay đổi, quyền phải được rà soát và điều chỉnh.

**Thu hẹp bề mặt tấn công (Attack Surface Reduction – ASR)** là quá trình giảm số lượng và phạm vi các điểm mà kẻ tấn công có thể tiếp cận hoặc khai thác. Các biện pháp thường gồm tắt dịch vụ không cần, đóng cổng mạng không sử dụng, gỡ phần mềm thừa, giới hạn giao diện quản trị, giảm quyền truy cập và cấu hình ứng dụng an toàn.

Hai nguyên tắc hỗ trợ lẫn nhau. Đặc quyền tối thiểu giới hạn thiệt hại khi một tài khoản hoặc tiến trình bị xâm nhập; thu hẹp bề mặt tấn công giảm số cơ hội để sự cố bắt đầu. Chúng là thành phần quan trọng của bảo vệ hệ thống, cùng với cập nhật phần mềm, phân vùng mạng, kiểm soát ứng dụng, giám sát và phản ứng sự cố.

Trong phạm vi COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS, chủ đề này kết nối hệ điều hành, tiến trình, bộ nhớ, mạng, lưu trữ và ảo hóa. Hệ điều hành quyết định tiến trình được đọc/ghi tài nguyên nào; mạng quyết định dịch vụ nào có thể được tiếp cận; hypervisor và container tạo các ranh giới cách ly; còn quản trị cấu hình xác định thành phần nào được bật và ai có quyền thay đổi chúng.

## Các khái niệm nền tảng

### Đặc quyền và quyền truy cập

**Đặc quyền (privilege)** là khả năng thực hiện một hành động được bảo vệ, chẳng hạn thay đổi cấu hình hệ thống, nạp driver, quản lý tài khoản, đọc dữ liệu nhạy cảm hoặc mở cổng mạng đặc quyền.

**Quyền truy cập (permission)** mô tả hành động cụ thể mà một chủ thể được phép thực hiện trên một đối tượng. Chủ thể (*subject*) có thể là người dùng, nhóm, tiến trình, dịch vụ hoặc workload. Đối tượng (*object*) có thể là tệp, thư mục, thiết bị, socket, khóa registry, cơ sở dữ liệu hoặc API.

Ví dụ, một tiến trình web có thể cần quyền đọc tệp cấu hình, ghi vào thư mục dữ liệu và lắng nghe trên cổng dịch vụ. Nó thường không cần quyền cài phần mềm, thay đổi tài khoản người dùng, đọc khóa SSH của quản trị viên hay sửa cấu hình tường lửa.

Cần phân biệt quyền của tài khoản với quyền thực tế của tiến trình. Tiến trình có thể kế thừa nhóm, token, capability, quyền trên đối tượng hoặc thông tin xác thực từ môi trường khởi chạy. Vì vậy, kiểm tra tài khoản chạy dịch vụ là bước đầu; cần xem cả quyền hiệu lực mà tiến trình thực sự có.

### Các mô hình kiểm soát truy cập

Hệ thống có thể dùng một hoặc kết hợp nhiều mô hình để quyết định chủ thể nào được thao tác trên đối tượng:

- **DAC (Discretionary Access Control):** chủ sở hữu đối tượng hoặc chủ thể được ủy quyền có thể cấp quyền cho người khác. Quyền Unix truyền thống và ACL trên tệp thường có đặc điểm DAC.
- **MAC (Mandatory Access Control):** hệ thống áp dụng chính sách tập trung dựa trên nhãn hoặc mức phân loại; người dùng không thể tự ý nới lỏng chính sách. SELinux là ví dụ về cơ chế thực thi chính sách kiểu MAC trên Linux.
- **RBAC (Role-Based Access Control):** quyền được gắn với vai trò công việc; người dùng nhận quyền thông qua vai trò. Ví dụ, vai trò vận hành có thể xem log nhưng không được thay đổi cấu hình bảo mật.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính của chủ thể, đối tượng, hành động và ngữ cảnh, chẳng hạn phòng ban, độ nhạy dữ liệu, thiết bị, thời gian hoặc vị trí truy cập.

RBAC giúp quản lý quyền theo nhóm nhiệm vụ, còn ABAC hỗ trợ chính sách chi tiết theo ngữ cảnh. Dù dùng mô hình nào, vai trò và quy tắc vẫn cần được thiết kế theo nhu cầu thực tế, tránh cấp quyền rộng chỉ vì một người thuộc nhóm lớn.

### Bề mặt tấn công (attack surface)

Bề mặt tấn công là tổng hợp các điểm vào, thành phần và đường tương tác mà qua đó một tác nhân có thể tác động đến hệ thống. Có thể chia thành một số nhóm:

| Nhóm bề mặt | Ví dụ | Rủi ro thường gặp |
|---|---|---|
| Mạng | Cổng TCP/UDP, API công khai, dịch vụ từ xa, giao diện quản trị | Khai thác dịch vụ, dò mật khẩu, lỗi giao thức hoặc cấu hình |
| Phần mềm | Hệ điều hành, thư viện, plugin, ứng dụng, driver | Lỗ hổng chưa vá, thành phần lỗi thời hoặc phụ thuộc không an toàn |
| Danh tính và quyền | Tài khoản, khóa, token, mật khẩu, nhóm quản trị | Chiếm tài khoản, quyền thừa, thông tin xác thực bị lộ |
| Dữ liệu và lưu trữ | Tệp cấu hình, backup, cơ sở dữ liệu, bucket, thiết bị gắn ngoài | Đọc/ghi trái phép, rò rỉ dữ liệu, sửa hoặc xóa dữ liệu |
| Quản trị và vận hành | SSH/RDP, console hypervisor, CI/CD, công cụ quản lý | Chiếm quyền điều khiển, thay đổi cấu hình hoặc phát hành phần mềm |
| Vật lý và firmware | Cổng USB, boot firmware, thiết bị ngoại vi, truy cập console | Khởi động từ thiết bị lạ, can thiệp phần cứng hoặc truy cập trực tiếp |

**Điểm vào (entry point)** là nơi dữ liệu hoặc yêu cầu đi vào hệ thống, ví dụ cổng HTTPS hoặc tệp được tải lên. **Đường tấn công (attack path)** là chuỗi bước có thể dẫn từ một điểm vào đến tài sản hoặc quyền có giá trị. Một API công khai có thể là điểm vào; nếu API chạy bằng tài khoản quản trị và có quyền đọc mọi tệp, một lỗi trong API có thể mở rộng thành chiếm quyền toàn máy.

Bề mặt tấn công không chỉ là số cổng mạng. Một máy không mở cổng ra Internet vẫn có thể có bề mặt lớn qua tài khoản cục bộ, USB, tác vụ định kỳ, plugin, giao diện quản trị nội bộ hoặc phần mềm có quyền cao. Việc giảm số thành phần cũng cần đi cùng kiểm tra chức năng để không vô tình làm hỏng dịch vụ cần thiết.

### Phân biệt lỗ hổng, vector tấn công và bề mặt tấn công

- **Lỗ hổng (vulnerability):** điểm yếu trong thiết kế, mã, cấu hình hoặc vận hành có thể bị khai thác.
- **Vector tấn công (attack vector):** phương thức hoặc con đường được dùng để tiếp cận và khai thác điểm yếu, chẳng hạn email độc hại, API, dịch vụ từ xa hoặc thiết bị USB.
- **Bề mặt tấn công (attack surface):** tập hợp các điểm có thể tiếp cận và các đường tương tác tạo cơ hội cho tấn công.

Thu hẹp bề mặt tấn công không tự động sửa mọi lỗ hổng. Ví dụ, tắt một dịch vụ không dùng làm điểm vào đó biến mất; nhưng lỗ hổng trong dịch vụ HTTPS vẫn cần được vá và cấu hình an toàn nếu dịch vụ phải tiếp tục hoạt động.

## Nguyên tắc đặc quyền tối thiểu

### Chỉ cấp quyền đủ dùng

Mỗi chủ thể chỉ nên có các quyền cần thiết cho nhiệm vụ của nó. Khi thiết kế quyền, hãy xác định:

1. Chủ thể nào cần thực hiện công việc?
2. Chủ thể cần thao tác gì: đọc, ghi, thực thi, quản trị hay gọi API?
3. Đối tượng nào cần được truy cập?
4. Quyền cần tồn tại trong thời gian bao lâu?
5. Ai phê duyệt, theo dõi và thu hồi quyền?

Ví dụ, dịch vụ xử lý ảnh cần đọc ảnh đầu vào và ghi ảnh đã xử lý vào một thư mục riêng. Dịch vụ không cần quyền đọc thư mục home của mọi người dùng, sửa cấu hình mạng hay cài package. Cấp quyền toàn hệ thống chỉ vì tiện triển khai sẽ làm tăng phạm vi thiệt hại nếu dịch vụ bị xâm nhập.

### Mặc định từ chối, cho phép có chọn lọc

**Default deny** nghĩa là một hành động bị từ chối nếu chưa có quy tắc cho phép rõ ràng. Cách này thường an toàn hơn việc cho phép tất cả rồi cố gắng liệt kê những gì cần chặn.

Ví dụ:

- tường lửa chỉ cho phép các cổng và nguồn mạng đã xác định;
- thư mục dữ liệu chỉ cho phép tài khoản dịch vụ cần thiết truy cập;
- API yêu cầu xác thực và kiểm tra quyền trên từng tài nguyên;
- tài khoản người dùng thông thường không có quyền quản trị mặc định.

Default deny phải được triển khai có chủ đích. Nếu chặn mọi thứ mà không hiểu luồng nghiệp vụ, hệ thống có thể ngừng hoạt động hoặc quản trị viên tự tạo ngoại lệ rộng để khắc phục. Cần xác định các luồng hợp lệ trước, áp dụng chính sách, sau đó kiểm thử cả trường hợp được phép và bị từ chối.

### Tách biệt nhiệm vụ và tài khoản

Không dùng một tài khoản có quyền cao cho mọi công việc. Tách tài khoản quản trị khỏi tài khoản làm việc hằng ngày, tách tài khoản dịch vụ theo ứng dụng và tách quyền triển khai khỏi quyền vận hành dữ liệu khi phù hợp.

Tách biệt nhiệm vụ (*separation of duties*) giảm khả năng một cá nhân hoặc một tài khoản tự thực hiện toàn bộ chuỗi hành động nhạy cảm. Ví dụ, người viết mã có thể tạo bản phát hành nhưng cần một quy trình phê duyệt riêng trước khi phát hành vào môi trường sản xuất.

Tài khoản dùng chung làm giảm khả năng truy vết và khiến việc thu hồi quyền khó hơn. Mỗi người nên dùng danh tính riêng; dịch vụ nên dùng danh tính dịch vụ riêng; khóa và token phải gắn với chủ thể, mục đích và thời hạn cụ thể.

### Quyền tạm thời và nâng quyền có kiểm soát

Một người dùng có thể cần quyền quản trị trong một thao tác ngắn. Thay vì luôn đăng nhập bằng tài khoản quản trị, có thể dùng cơ chế nâng quyền có kiểm soát như **sudo** trên Unix-like hoặc **User Account Control (UAC)** trên Windows.

Một quy trình nâng quyền tốt cần:

- xác thực lại khi cần;
- giới hạn lệnh hoặc phạm vi thao tác được phép;
- ghi nhật ký ai đã nâng quyền, lúc nào và thực hiện hành động gì;
- tự hết hạn quyền tạm thời;
- yêu cầu phê duyệt bổ sung cho thao tác có tác động lớn.

Trong môi trường doanh nghiệp, các mô hình **Just-in-Time (JIT) access** cấp quyền trong một khoảng thời gian ngắn theo yêu cầu đã được phê duyệt; **Just Enough Administration (JEA)** giới hạn người vận hành vào đúng nhóm lệnh cần dùng. Tên gọi và khả năng cụ thể tùy nền tảng quản lý danh tính.

### Rà soát và thu hồi quyền

Quyền cần được kiểm tra khi người dùng đổi vai trò, nhân viên rời tổ chức, dịch vụ ngừng hoạt động, hệ thống được chuyển giao hoặc khóa bị nghi ngờ lộ.

Một quy trình quản lý vòng đời quyền thường gồm:

1. Cấp quyền theo vai trò và nhu cầu đã được phê duyệt.
2. Ghi nhận chủ sở hữu, mục đích, phạm vi và thời hạn.
3. Rà soát định kỳ hoặc khi có thay đổi nhân sự/hệ thống.
4. Thu hồi tài khoản, nhóm, khóa, token và phiên truy cập không còn cần thiết.
5. Kiểm tra lại các quyền kế thừa và bản sao thông tin xác thực.

Không chỉ xóa tài khoản người dùng. Cần xem xét khóa API, token CI/CD, khóa SSH, tài khoản dịch vụ, quyền trên cloud, quyền truy cập backup và các phiên đang hoạt động.

## Áp dụng đặc quyền tối thiểu trong hệ điều hành

### Tài khoản người dùng và nhóm

Hệ điều hành Unix-like thường dùng UID để định danh người dùng và GID để định danh nhóm. Quyền trên tệp cơ bản phân biệt chủ sở hữu, nhóm và người khác với các quyền đọc, ghi, thực thi. ACL có thể bổ sung quyền chi tiết hơn cho các danh tính cụ thể.

Ví dụ, một thư mục dữ liệu của dịch vụ có thể thuộc về tài khoản riêng của dịch vụ và chỉ cho tài khoản đó ghi. Nhóm vận hành có thể được cấp quyền đọc để chẩn đoán, trong khi người dùng khác không có quyền truy cập.

Trên Windows, access token của tiến trình chứa SID và các nhóm liên quan; NTFS ACL quyết định chủ thể nào có quyền đọc, ghi, sửa hoặc thực thi trên đối tượng. Tài khoản thông thường nên được dùng cho công việc hằng ngày; quyền Local Administrator chỉ cấp cho người hoặc tác vụ thực sự cần.

### Quyền trên tệp và thư mục

Quyền tệp cần theo đúng chức năng:

- tệp thực thi và thư viện ứng dụng thường không cần cho tiến trình dịch vụ tự sửa;
- tệp cấu hình chứa bí mật thường chỉ cho tài khoản dịch vụ và nhóm quản trị được đọc;
- thư mục dữ liệu chỉ cấp ghi cho thành phần tạo hoặc cập nhật dữ liệu;
- thư mục log có thể cho dịch vụ ghi và nhóm vận hành đọc;
- backup cần quyền truy cập riêng vì thường chứa bản sao dữ liệu nhạy cảm.

Không nên dùng quyền rộng như **777** cho thư mục ứng dụng chỉ để tránh lỗi permission. Cần xác định chủ sở hữu, nhóm, quyền cần thiết và đường dẫn mà tiến trình thực sự sử dụng.

### Tiến trình và dịch vụ

Dịch vụ nền nên chạy dưới tài khoản riêng, không đặc quyền, với quyền đọc/ghi được giới hạn vào các thư mục cần thiết. Nếu dịch vụ cần một thao tác đặc biệt, hãy tìm cơ chế cấp quyền hẹp hơn thay vì chạy toàn bộ dịch vụ với quyền root hoặc Administrator.

Trên Linux, **Linux capabilities** chia một số quyền vốn gắn với root thành các khả năng riêng, chẳng hạn quản lý một số thiết lập mạng hoặc bind vào cổng đặc quyền. Capability vẫn là quyền nhạy cảm; chỉ cấp capability cụ thể khi có nhu cầu và giới hạn phạm vi tiến trình. Trên Windows, service SID, service account và service hardening có thể giúp tách quyền giữa các dịch vụ.

Một dịch vụ chạy với quyền cao có thể làm tăng tác động của lỗi thực thi mã từ xa. Nếu một web server bị khai thác, kẻ tấn công có thể kế thừa quyền của tiến trình web. Tài khoản dịch vụ không đặc quyền và quyền trên tệp được giới hạn sẽ làm giảm khả năng đọc dữ liệu khác, cài mã độc hoặc chiếm quyền quản trị.

### Ví dụ cấu hình dịch vụ Linux

Giả sử một ứng dụng nội bộ tên là **image-worker** cần đọc cấu hình, xử lý tệp và ghi kết quả. Có thể tạo tài khoản hệ thống riêng, không cho đăng nhập tương tác, và cấp quyền ghi vào đúng thư mục dữ liệu.

~~~bash
# Tạo tài khoản hệ thống không dùng để đăng nhập tương tác
sudo useradd --system --no-create-home --shell /usr/sbin/nologin image-worker

# Tạo thư mục dữ liệu do dịch vụ sở hữu
sudo install -d -o image-worker -g image-worker -m 0750 /var/lib/image-worker

# Tạo thư mục cấu hình: root quản lý, dịch vụ chỉ đọc qua group
sudo install -d -o root -g image-worker -m 0750 /etc/image-worker
sudo chown root:image-worker /etc/image-worker/config.yml
sudo chmod 0640 /etc/image-worker/config.yml
~~~

Ví dụ này giả định tệp cấu hình đã tồn tại trước khi chạy lệnh chown và chmod. Trong triển khai thực tế, cần kiểm tra đường dẫn, nhóm, quyền kế thừa và nội dung cấu hình. Tài khoản dịch vụ có thể đọc cấu hình qua nhóm nhưng không thể tự sửa cấu hình do root sở hữu; nó có quyền ghi vào thư mục dữ liệu do chính nó sở hữu.

Một đơn vị systemd có thể khai báo danh tính và một số giới hạn bổ sung:

~~~ini
[Service]
User=image-worker
Group=image-worker
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/image-worker
~~~

Các tùy chọn hardening cần được kiểm tra theo phiên bản systemd và yêu cầu ứng dụng. Ví dụ, ứng dụng có thể cần ghi log vào một đường dẫn khác, dùng thư mục tạm, truy cập socket hoặc đọc chứng thư. Hãy thử trong môi trường kiểm thử, cấp quyền ghi đúng nơi cần và xác minh ứng dụng vẫn hoạt động. Không nên bật một cấu hình hardening mà chưa kiểm tra luồng I/O thực tế.

## Thu hẹp bề mặt tấn công ở cấp hệ thống

### Chỉ cài và bật thành phần cần thiết

Mỗi dịch vụ, package, plugin, driver và giao thức bổ sung đều có thể tạo thêm mã cần bảo trì và điểm tương tác. Một hệ thống tối thiểu thường dễ kiểm kê, cập nhật và giám sát hơn.

Các biện pháp:

- chọn bản cài đặt tối thiểu phù hợp vai trò máy;
- gỡ package, plugin và công cụ không còn dùng;
- tắt dịch vụ nền không cần thiết;
- loại bỏ tài khoản mặc định hoặc thay đổi cấu hình mặc định không an toàn;
- hạn chế giao diện quản trị và giao thức cũ;
- kiểm kê định kỳ các thành phần mới được cài thêm.

Không nên tắt dịch vụ chỉ dựa vào tên gọi. Một dịch vụ có thể là phụ thuộc của hệ thống hoặc ứng dụng. Trước khi tắt, xác định chủ sở hữu, quan hệ phụ thuộc, tác động vận hành và cách khôi phục.

### Giảm cổng và dịch vụ mạng được phơi bày

Mỗi dịch vụ lắng nghe trên một giao diện mạng có thể trở thành điểm vào. Hãy chỉ mở các cổng cần thiết, giới hạn địa chỉ nguồn có thể truy cập và đặt giao diện quản trị trong mạng riêng khi phù hợp.

| Dịch vụ | Chính sách tiếp cận hợp lý |
|---|---|
| HTTPS cho ứng dụng công khai | Chỉ mở cổng dịch vụ cần thiết; dùng TLS và cập nhật máy chủ ứng dụng |
| SSH quản trị | Chỉ cho phép từ mạng quản trị hoặc VPN; dùng xác thực mạnh và giới hạn danh tính |
| Cơ sở dữ liệu | Chỉ cho phép từ máy ứng dụng hoặc subnet cần thiết; không công khai trực tiếp nếu không có lý do |
| Giao diện quản trị hypervisor | Đặt trong mạng quản trị riêng, yêu cầu MFA nếu nền tảng hỗ trợ và giới hạn tài khoản |
| Dịch vụ khám phá/legacy không dùng | Tắt hoặc gỡ sau khi xác nhận không còn phụ thuộc |

Tường lửa host, firewall mạng, security group và network ACL có thể áp dụng chính sách theo hướng mặc định từ chối. Cần quản lý cả lưu lượng vào và ra: giới hạn kết nối đi có thể ngăn tiến trình bị xâm nhập tải payload hoặc gửi dữ liệu ra ngoài.

### Phân đoạn mạng

**Network segmentation** chia mạng thành các vùng có chính sách truy cập riêng. Ví dụ, mạng người dùng, mạng máy chủ ứng dụng, mạng cơ sở dữ liệu, mạng quản trị và mạng backup không nên mặc nhiên tin cậy lẫn nhau.

~~~mermaid
flowchart TB
    U["Người dùng / Internet"]
    FW["Firewall / Gateway"]
    WEB["Vùng ứng dụng<br/>Web service"]
    DB["Vùng dữ liệu<br/>Database"]
    MGMT["Vùng quản trị<br/>SSH / Console"]
    BACKUP["Vùng backup"]
    U --> FW
    FW -->|"HTTPS theo chính sách"| WEB
    WEB -->|"Cổng DB cần thiết"| DB
    MGMT -->|"Quản trị có xác thực"| WEB
    MGMT -->|"Quản trị có xác thực"| DB
    DB -->|"Sao lưu theo lịch"| BACKUP
~~~

Sơ đồ chỉ minh họa luồng được phép. Chính sách thật cần quy định nguồn, đích, giao thức, cổng, danh tính và chủ sở hữu. Không nên cho phép mọi máy trong mạng nội bộ truy cập mọi dịch vụ chỉ vì chúng nằm sau cùng một router.

Phân đoạn giúp giới hạn di chuyển ngang (*lateral movement*). Nếu máy web bị xâm nhập, kẻ tấn công sẽ khó truy cập trực tiếp máy quản trị hoặc kho backup nếu các luồng đó bị chặn và yêu cầu xác thực riêng.

### Cập nhật và quản lý cấu hình

Phần mềm lỗi thời có thể chứa lỗ hổng đã công bố. Quy trình vá lỗi cần có kiểm kê tài sản, phân loại mức độ ảnh hưởng, thử nghiệm, triển khai và xác minh.

Một quy trình cơ bản:

1. Kiểm kê hệ điều hành, ứng dụng, thư viện, firmware và thiết bị.
2. Theo dõi thông báo bảo mật từ nhà cung cấp và nguồn đáng tin cậy.
3. Ưu tiên bản vá theo mức độ nghiêm trọng, mức phơi bày và khả năng bị khai thác.
4. Kiểm thử tương thích trên môi trường phù hợp.
5. Triển khai theo đợt, có kế hoạch rollback và sao lưu cần thiết.
6. Xác minh phiên bản, trạng thái dịch vụ và nhật ký sau cập nhật.

Cấu hình an toàn nên được quản lý có phiên bản để phát hiện thay đổi ngoài dự kiến. Một thay đổi mở thêm cổng, cấp quyền quản trị hoặc bật dịch vụ mới cần có lý do, người chịu trách nhiệm và đánh giá tác động.

## Thu hẹp bề mặt tấn công ở cấp ứng dụng và dữ liệu

### Giới hạn API và chức năng

Một ứng dụng chỉ nên công bố các endpoint và chức năng cần thiết. API cần xác thực, kiểm tra quyền theo từng đối tượng, giới hạn kích thước đầu vào và áp dụng rate limiting phù hợp.

Ví dụ, một người dùng có quyền xem hồ sơ của mình không nên mặc nhiên được đổi ID trong URL để đọc hồ sơ người khác. Đây là lỗi kiểm soát truy cập ở cấp đối tượng. Kiểm tra quyền ở giao diện người dùng là chưa đủ; server phải xác minh quyền trên từng yêu cầu.

Các biện pháp khác:

- tắt endpoint debug, admin hoặc test trong môi trường sản xuất nếu không cần;
- không để thông tin phiên bản, stack trace hoặc bí mật trong phản hồi lỗi;
- giới hạn phương thức HTTP và định dạng đầu vào được hỗ trợ;
- xác thực dữ liệu ở server và xử lý lỗi an toàn;
- dùng rate limit, timeout và giới hạn tài nguyên để giảm lạm dụng.

### Quản lý bí mật và thông tin xác thực

Mật khẩu, khóa API, token, chứng thư và khóa riêng là tài sản có giá trị. Không lưu bí mật trong mã nguồn, log hoặc tệp cấu hình mà mọi người dùng đều đọc được.

Nên:

- dùng secret manager hoặc kho lưu trữ được bảo vệ khi phù hợp;
- cấp token có scope nhỏ và thời hạn ngắn;
- xoay vòng khóa theo chính sách và khi có dấu hiệu lộ;
- giới hạn quyền đọc bí mật cho đúng tiến trình và người vận hành;
- tránh dùng chung một khóa giữa nhiều ứng dụng;
- không đưa bí mật vào tham số dòng lệnh hoặc log nếu có nguy cơ bị lộ.

Khi một token bị lộ, khả năng thiệt hại phụ thuộc phạm vi quyền, thời hạn và nơi token được chấp nhận. Token chỉ đọc một API trong vài phút có phạm vi rủi ro nhỏ hơn khóa quản trị dài hạn có quyền trên toàn hệ thống.

### Kiểm soát ứng dụng và sandbox

**Application allowlisting** chỉ cho phép phần mềm đã được phê duyệt chạy trong môi trường cần kiểm soát chặt. Cơ chế này có thể dùng chữ ký, hash, publisher hoặc chính sách theo đường dẫn tùy nền tảng. Allowlisting giảm khả năng chạy mã lạ nhưng cần quy trình cập nhật và ngoại lệ rõ ràng.

**Sandboxing** giới hạn những tài nguyên mà ứng dụng có thể truy cập. Ví dụ, trình duyệt có thể chạy nội dung web trong sandbox; Linux có thể dùng namespaces, seccomp, SELinux hoặc AppArmor; Windows có các cơ chế kiểm soát ứng dụng và sandbox riêng.

Sandbox cần được cấu hình theo nguyên tắc tối thiểu. Nếu tiến trình trong sandbox vẫn có quyền truy cập thư mục nhạy cảm, socket quản trị hoặc thiết bị không cần thiết, hiệu quả cách ly sẽ giảm. Sandbox cũng không thay thế cập nhật phần mềm và kiểm soát quyền ở lớp hệ điều hành.

## Đặc quyền tối thiểu trong VM và container

Ảo hóa cung cấp thêm ranh giới cách ly, nhưng mỗi VM hoặc container vẫn cần được cấp quyền hợp lý.

### Máy ảo

Trong môi trường VM:

- chỉ cấp vCPU, RAM, thiết bị và quyền quản trị cần thiết;
- dùng tài khoản riêng cho quản trị hypervisor và guest OS;
- hạn chế console, clipboard, thư mục chia sẻ và thiết bị passthrough;
- phân đoạn mạng giữa các VM theo vai trò;
- bảo vệ ảnh đĩa, snapshot và backup;
- cập nhật hypervisor, guest tools và guest OS.

Một guest bị xâm nhập không nên có đường mặc định để truy cập API quản trị hypervisor hoặc VM khác. Tài khoản quản trị guest cũng không đồng nghĩa với quyền quản trị host.

### Container

Container thường chia sẻ kernel host, vì vậy đặc quyền trong container cần được giới hạn cẩn thận:

- tránh chạy container bằng root nếu ứng dụng không cần;
- dùng user ID không đặc quyền trong image;
- không cấp privileged hoặc toàn bộ Linux capabilities nếu không có yêu cầu cụ thể;
- giới hạn filesystem ghi được và mount thư mục host ở chế độ chỉ đọc khi phù hợp;
- dùng seccomp, AppArmor hoặc SELinux profile phù hợp;
- giới hạn CPU, RAM, số tiến trình và quyền truy cập thiết bị;
- quét image, cập nhật base image và loại bỏ package không cần.

Không nên mount socket quản trị container engine vào một workload không tin cậy. Ví dụ, quyền truy cập Docker daemon thường tương đương quyền rất cao trên host vì client có thể yêu cầu daemon tạo container với mount hoặc cấu hình đặc quyền. Hãy xem quyền với socket quản trị như quyền quản trị hệ thống.

## Quy trình thực tế để giảm bề mặt tấn công

Có thể áp dụng một chu trình cải tiến liên tục:

~~~mermaid
flowchart TD
    A["Kiểm kê tài sản và luồng dữ liệu"] --> B["Xác định điểm vào và quyền hiện có"]
    B --> C["Đánh giá rủi ro và chức năng cần giữ"]
    C --> D["Loại bỏ thành phần / quyền không cần"]
    D --> E["Áp dụng chính sách và cấu hình an toàn"]
    E --> F["Kiểm thử chức năng và kiểm thử truy cập"]
    F --> G["Giám sát, ghi log và rà soát định kỳ"]
    G --> B
~~~

### Bước 1: Kiểm kê

Ghi nhận máy chủ, VM, container, ứng dụng, tài khoản, dịch vụ, cổng, thư viện, thiết bị và luồng dữ liệu. Nếu không biết hệ thống có gì, rất khó xác định thành phần nào không cần thiết.

### Bước 2: Lập bản đồ quyền và điểm vào

Với mỗi dịch vụ, ghi lại:

- tài khoản hoặc danh tính chạy dịch vụ;
- quyền trên tệp, thư mục, socket và API;
- cổng lắng nghe và địa chỉ mạng;
- các hệ thống mà dịch vụ có thể gọi;
- bí mật mà dịch vụ có thể đọc;
- quyền quản trị mà tài khoản hoặc pipeline triển khai đang có.

Bản đồ này giúp tìm quyền rộng bất thường và đường tấn công có thể đi từ một điểm vào đến tài sản quan trọng.

### Bước 3: Xác định yêu cầu thực sự

Trao đổi với chủ sở hữu ứng dụng để phân biệt chức năng cần thiết và chức năng cũ. Kiểm tra log, luồng nghiệp vụ và phụ thuộc trước khi tắt dịch vụ hoặc thu hồi quyền. Không dựa duy nhất vào việc một cổng không có lưu lượng trong một khoảng thời gian ngắn.

### Bước 4: Áp dụng thay đổi nhỏ, có kiểm soát

Ưu tiên thu hẹp từng nhóm quyền hoặc từng điểm vào. Ghi nhận cấu hình trước thay đổi, áp dụng trong môi trường thử nghiệm, xác minh chức năng, rồi triển khai theo đợt. Chuẩn bị cách khôi phục nếu một phụ thuộc hợp lệ bị bỏ sót.

### Bước 5: Kiểm thử cả cho phép và từ chối

Không chỉ kiểm tra ứng dụng còn hoạt động. Cần xác nhận:

- tài khoản đúng vẫn thực hiện được tác vụ;
- tài khoản không đúng bị từ chối;
- tiến trình không thể đọc hoặc sửa dữ liệu ngoài phạm vi;
- cổng không cần thiết không còn lắng nghe;
- dịch vụ quản trị chỉ truy cập từ mạng và danh tính được phép;
- container/VM không thể truy cập tài nguyên host ngoài cấu hình.

### Bước 6: Giám sát và rà soát

Theo dõi thay đổi tài khoản, quyền, dịch vụ, cổng, package và cấu hình. Rà soát lại sau khi phát hành tính năng, thay đổi nhân sự, di chuyển workload hoặc nâng cấp nền tảng. Đặc quyền tối thiểu là trạng thái cần duy trì, không phải một lần cấu hình rồi kết thúc.

## Ví dụ tình huống: máy chủ web bị khai thác

Giả sử máy chủ chạy một ứng dụng web và cơ sở dữ liệu trên cùng mạng.

**Cấu hình rủi ro cao:**

- ứng dụng web chạy bằng tài khoản root hoặc Administrator;
- tiến trình web có quyền đọc mọi tệp cấu hình;
- cơ sở dữ liệu mở cổng cho toàn bộ mạng;
- SSH quản trị được mở công khai;
- máy chủ cài nhiều dịch vụ và plugin không dùng;
- tài khoản triển khai dùng khóa có quyền quản trị dài hạn.

Nếu kẻ tấn công khai thác lỗi trong ứng dụng web, tiến trình bị chiếm có thể kế thừa quyền cao, đọc bí mật, sửa tệp hệ thống, truy cập cơ sở dữ liệu và tìm cách di chuyển sang máy khác.

**Cấu hình được thu hẹp:**

- web service chạy bằng tài khoản riêng không có shell đăng nhập;
- tài khoản chỉ đọc mã và cấu hình cần thiết, chỉ ghi vào thư mục upload/cache được chỉ định;
- database chỉ chấp nhận kết nối từ máy ứng dụng hoặc subnet cần thiết;
- SSH chỉ truy cập từ VPN/mạng quản trị, dùng xác thực mạnh;
- gỡ hoặc tắt dịch vụ không cần sau khi kiểm tra phụ thuộc;
- pipeline triển khai dùng token có scope giới hạn, thời hạn ngắn và quyền phát hành được phê duyệt;
- log và cảnh báo ghi nhận hành động quản trị, lỗi xác thực và thay đổi cấu hình.

~~~mermaid
flowchart LR
    A["Kẻ tấn công khai thác web"] --> B["Tiến trình web bị xâm nhập"]
    B --> C["Tài khoản dịch vụ ít quyền"]
    C --> D["Chỉ truy cập dữ liệu ứng dụng được cấp"]
    C -. "bị chặn bởi quyền và phân đoạn" .-> E["Hệ điều hành / mạng quản trị"]
    C -. "bị chặn bởi firewall" .-> F["Database ngoài phạm vi"]
~~~

Các biện pháp không bảo đảm ứng dụng không thể bị khai thác. Chúng làm giảm khả năng một lỗi đơn lẻ biến thành sự cố toàn máy hoặc toàn mạng. Ứng dụng vẫn cần vá lỗi, kiểm tra đầu vào, bảo vệ phiên đăng nhập, mã hóa và giám sát.

## Đo lường hiệu quả

Không có một con số duy nhất phản ánh đầy đủ mức độ thu hẹp bề mặt tấn công. Có thể theo dõi các chỉ số hỗ trợ như:

| Chỉ số | Điều cần quan sát |
|---|---|
| Dịch vụ và cổng đang mở | Số lượng, mục đích, chủ sở hữu, địa chỉ lắng nghe và nguồn được phép |
| Tài khoản đặc quyền | Số tài khoản quản trị, tài khoản không dùng, tài khoản dùng chung và quyền tạm thời |
| Quyền trên dữ liệu | Tài khoản có thể đọc/ghi dữ liệu nhạy cảm, quyền kế thừa và chia sẻ rộng |
| Phần mềm và bản vá | Thành phần lỗi thời, package không dùng, thời gian xử lý bản vá quan trọng |
| Bí mật và token | Phạm vi quyền, thời hạn, vị trí lưu, tình trạng xoay vòng và thu hồi |
| Ngoại lệ chính sách | Số ngoại lệ, lý do, người phê duyệt và ngày hết hạn |
| Kiểm thử truy cập | Tỷ lệ trường hợp hợp lệ được cho phép và trường hợp trái phép bị từ chối |

Số lượng cổng hoặc package giảm không tự động chứng minh hệ thống an toàn hơn. Một cổng duy nhất có thể phơi bày API quản trị rất nhạy cảm; một tài khoản đặc quyền duy nhất có thể tạo rủi ro lớn hơn hàng chục tài khoản chỉ đọc. Cần đánh giá mức độ phơi bày, giá trị tài sản, khả năng khai thác và tác động khi quyền bị lạm dụng.

## Những lỗi thường gặp khi triển khai

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Cấp quyền quản trị để tránh lỗi permission | Một tiến trình bị xâm nhập có thể kiểm soát nhiều tài nguyên | Xác định đúng tệp, thao tác và quyền cần thiết |
| Dùng chung tài khoản dịch vụ | Khó truy vết và thu hồi quyền theo từng ứng dụng | Tách danh tính và bí mật theo dịch vụ |
| Mở toàn bộ mạng nội bộ cho database | Máy bị xâm nhập có thể di chuyển ngang | Giới hạn nguồn, cổng và danh tính kết nối |
| Tắt dịch vụ mà không kiểm tra phụ thuộc | Ứng dụng hoặc chức năng quản trị có thể ngừng hoạt động | Kiểm kê, thử nghiệm và có phương án khôi phục |
| Dùng snapshot như backup duy nhất | Lỗi host hoặc kho lưu trữ có thể làm mất cả snapshot | Lưu backup độc lập và kiểm tra khôi phục |
| Tạo ngoại lệ quyền vĩnh viễn | Quyền thừa tích tụ theo thời gian | Gắn chủ sở hữu, thời hạn và lịch rà soát |
| Chỉ bảo vệ ở firewall biên | Tấn công từ nội bộ hoặc sau khi xâm nhập vẫn có thể di chuyển ngang | Kết hợp host firewall, phân đoạn và kiểm soát danh tính |
| Chỉ kiểm tra chức năng được phép | Không phát hiện quyền truy cập trái phép vẫn hoạt động | Kiểm thử cả trường hợp bị từ chối |

## Ghi nhớ

Nguyên tắc đặc quyền tối thiểu yêu cầu mỗi người dùng, tiến trình và dịch vụ chỉ có quyền cần thiết cho nhiệm vụ, phạm vi và thời gian xác định. Thu hẹp bề mặt tấn công giảm các điểm vào và thành phần có thể bị khai thác bằng cách tối giản dịch vụ, giới hạn cổng, cập nhật phần mềm, phân đoạn mạng, kiểm soát ứng dụng và bảo vệ thông tin xác thực.

Triển khai hiệu quả cần kiểm kê tài sản, lập bản đồ quyền, xác định luồng hợp lệ, áp dụng chính sách mặc định từ chối, kiểm thử cả quyền cho phép lẫn quyền bị từ chối, sau đó giám sát và rà soát định kỳ. Khi một thành phần bị xâm nhập, quyền hạn hẹp và ranh giới cách ly tốt giúp giới hạn phạm vi thiệt hại, bảo vệ dữ liệu và duy trì độ tin cậy của hệ thống.

