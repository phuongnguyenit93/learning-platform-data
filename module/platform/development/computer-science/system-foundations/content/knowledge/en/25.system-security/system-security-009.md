# Quản lý bí mật, quyền đọc cấu hình và tránh rò rỉ qua nhật ký

Một chương trình thường cần đọc cấu hình để biết cổng lắng nghe, địa chỉ dịch vụ, giới hạn tài nguyên và chế độ vận hành. Nó cũng có thể cần bí mật như mật khẩu cơ sở dữ liệu, API token, khóa riêng hoặc thông tin xác thực để kết nối dịch vụ khác. Nếu tất cả dữ liệu này được đặt trong cùng một tệp dễ đọc hoặc được in vào log khi có lỗi, một lỗi cấu hình nhỏ có thể trở thành sự cố bảo mật.

Quản lý cấu hình an toàn cần trả lời ba câu hỏi: dữ liệu nào thực sự là bí mật, tiến trình nào được phép đọc dữ liệu đó và dữ liệu có thể xuất hiện ở đâu trong quá trình chạy. Bài học này trình bày cách phân loại cấu hình, giới hạn quyền đọc trên hệ điều hành, phân phối và xoay vòng bí mật, đồng thời thiết kế nhật ký để phục vụ điều tra mà không làm lộ thông tin xác thực.

## 1. Phân biệt cấu hình thông thường và bí mật

Cấu hình mô tả cách một thành phần hoạt động. Bí mật là dữ liệu mà người không được phép biết có thể dùng để truy cập tài nguyên, giả mạo danh tính hoặc giải mã thông tin.

Ví dụ:

| Dữ liệu | Phân loại thường gặp | Lý do |
|---|---|---|
| Cổng lắng nghe HTTP | Cấu hình | Không cấp quyền truy cập chỉ vì biết giá trị này |
| Số worker hoặc giới hạn bộ nhớ | Cấu hình | Điều khiển hành vi và tài nguyên |
| Địa chỉ endpoint nội bộ | Cấu hình nhạy cảm tùy môi trường | Có thể tiết lộ cấu trúc hạ tầng dù không phải thông tin xác thực |
| Mật khẩu cơ sở dữ liệu | Bí mật | Có thể cấp quyền truy cập dữ liệu |
| API token hoặc session signing key | Bí mật | Có thể cho phép gọi API hoặc giả mạo phiên |
| Khóa riêng TLS hoặc SSH | Bí mật | Có thể dùng để giả mạo máy chủ hoặc danh tính |
| Khóa mã hóa dữ liệu | Bí mật | Có thể giải mã dữ liệu được bảo vệ |

Không phải mọi giá trị trong tệp cấu hình đều cần bảo vệ như mật khẩu. Tuy nhiên, tệp cấu hình có thể chứa cả hai loại dữ liệu, vì vậy cần phân loại theo từng trường và xác định ai cần đọc mỗi trường.

Một quy tắc hữu ích là **cấu hình không bí mật có thể được quản lý cùng ứng dụng; bí mật cần có cơ chế cấp phát, truy cập, kiểm toán và xoay vòng riêng**. Nếu một tệp có cả cấu hình và bí mật, hãy cân nhắc tách chúng để quyền đọc có thể được giới hạn chính xác hơn.

### 1.1. Mô hình đe dọa

Trước khi chọn cách lưu bí mật, cần xác định điều gì cần bảo vệ và trước ai:

- Người dùng cục bộ không có quyền quản trị có được đọc bí mật không?
- Tiến trình khác chạy dưới tài khoản dịch vụ khác có được truy cập không?
- Người có quyền đọc log, bản sao lưu hoặc ảnh container có thể lấy được bí mật không?
- Kẻ tấn công đã chiếm quyền điều khiển chính tiến trình sử dụng bí mật có thể đọc được gì?
- Người vận hành có thể xem giá trị bí mật trong hệ thống triển khai hay chỉ xem trạng thái cấp phát?

Phân quyền tệp có thể ngăn một tài khoản không liên quan đọc nội dung. Nó không thể bảo vệ bí mật khỏi chính tiến trình được cấp quyền sử dụng bí mật nếu tiến trình đó đã bị xâm nhập. Cần kết hợp phân quyền, cô lập tiến trình, kiểm soát mạng, giám sát và quản lý vòng đời.

## 2. Quyền đọc cấu hình trên hệ điều hành

### 2.1. Quyền truy cập tệp trong Linux

Linux dùng quyền sở hữu và mode bits để kiểm soát truy cập cơ bản. Mỗi tệp có:

- **Owner:** tài khoản sở hữu tệp.
- **Group:** nhóm sở hữu tệp.
- **Other:** các tài khoản còn lại.
- **Read (r):** đọc nội dung tệp.
- **Write (w):** cho phép thay đổi nội dung tệp; các thao tác metadata như đổi owner hoặc mode còn phụ thuộc quyền sở hữu và capabilities phù hợp.
- **Execute (x):** thực thi tệp; với thư mục, quyền này có nghĩa là search/traverse, cho phép đi qua thư mục để truy cập mục bên trong nếu các điều kiện quyền khác thỏa mãn.

Ba nhóm quyền thường được biểu diễn bằng ba chữ số bát phân:

| Giá trị | Quyền | Ý nghĩa |
|---|---|---|
| 7 | rwx | Đọc, ghi và thực thi/search |
| 6 | rw- | Đọc và ghi |
| 5 | r-x | Đọc và thực thi/search |
| 4 | r-- | Chỉ đọc |
| 0 | --- | Không có quyền |

Ví dụ:

    -rw-r-----  root  myapp  /etc/myapp/credentials/db-password
    drwxr-x---  root  myapp  /etc/myapp/credentials

Trong ví dụ, tệp thuộc **root:myapp** và có mode **0640**. Root có thể đọc và ghi; thành viên nhóm **myapp** có thể đọc; tài khoản khác không có quyền. Thư mục có mode **0750**, cho phép root quản lý và nhóm **myapp** đi qua để truy cập tệp. Nhóm cần quyền search trên mọi thư mục cha trong đường dẫn.

Quyền đọc tệp không đủ nếu người dùng không có quyền traverse một thư mục cha. Ngược lại, thư mục có thể cho phép traverse nhưng tệp bên trong vẫn từ chối đọc. Khi chẩn đoán lỗi permission, cần kiểm tra toàn bộ đường dẫn.

### 2.2. Nguyên tắc quyền tối thiểu

Một dịch vụ nên chạy dưới tài khoản riêng, chẳng hạn **myapp**, với nhóm và quyền chỉ đủ cho công việc. Không nên chạy mọi dịch vụ dưới **root** chỉ để tránh lỗi quyền đọc cấu hình.

Một cấu trúc ví dụ:

    /etc/myapp/
      app.conf
      credentials/
        db-password
        api-token

Có thể áp dụng chính sách:

- Thư mục cấu hình do root quản lý, chỉ tài khoản quản trị được sửa.
- Tệp cấu hình không bí mật chỉ cho những tài khoản cần thiết đọc.
- Thư mục credentials chỉ cho root và nhóm dịch vụ traverse.
- Tệp bí mật chỉ cho tài khoản dịch vụ hoặc nhóm dịch vụ đọc.
- Tài khoản ứng dụng không được ghi đè tệp bí mật nếu không cần thiết.
- Log và dữ liệu tạm có quyền riêng, không dùng chung thư mục chứa bí mật.

Ví dụ chuẩn bị thư mục và tệp trên Linux:

    sudo install -d -o root -g myapp -m 0750 /etc/myapp/credentials
    sudo install -o root -g myapp -m 0640 /dev/null /etc/myapp/credentials/db-password

Lệnh thứ hai chỉ tạo tệp rỗng với owner, group và mode được chỉ định. Một công cụ cấp phát bí mật cần ghi nội dung vào tệp bằng cơ chế phù hợp. Không đưa giá trị bí mật trực tiếp vào dòng lệnh hoặc lịch sử shell.

Nếu ứng dụng chạy bằng tài khoản **myapp** và tài khoản đó là thành viên nhóm **myapp**, ứng dụng có thể đọc tệp trong ví dụ. Nếu chỉ một tiến trình cần đọc bí mật, có thể dùng owner là tài khoản dịch vụ và mode 0600 để thu hẹp quyền hơn nữa.

### 2.3. Umask và quyền mặc định

Khi một tiến trình tạo tệp, mode cuối cùng phụ thuộc mode mà ứng dụng yêu cầu và **umask** của tiến trình. **umask** loại bỏ một số quyền khỏi mode được yêu cầu; nó không tự cấp quyền.

Ví dụ:

    umask 077

Với umask này, tệp mới được yêu cầu tạo theo mode 0666 thường có quyền hiệu dụng 0600; thư mục mới được yêu cầu mode 0777 thường có quyền hiệu dụng 0700. Ứng dụng có thể yêu cầu mode khác, vì vậy vẫn cần kiểm tra quyền sau khi tạo.

Không nên cho rằng mọi ứng dụng đều kế thừa umask mong muốn. Hãy đặt umask trong service manager hoặc môi trường khởi chạy phù hợp và xác minh mode thực tế.

### 2.4. ACL và quyền mở rộng

Mode bits chỉ phân biệt owner, group và other. POSIX Access Control List (ACL) cho phép cấp quyền cho người dùng hoặc nhóm cụ thể mà không cần thay đổi nhóm sở hữu chính.

Ví dụ kiểm tra:

    getfacl -p /etc/myapp/credentials/db-password

Ví dụ cấp quyền đọc cho một tài khoản vận hành cụ thể:

    sudo setfacl -m u:deploy-reader:r-- /etc/myapp/credentials/db-password

ACL giúp phân quyền chi tiết, nhưng làm việc kiểm toán phức tạp hơn. Cần kiểm tra cả ACL mask vì mask giới hạn quyền hiệu lực của các entry người dùng và nhóm được đặt tên. Khi thu hồi quyền, hãy xóa entry tương ứng và đọc lại ACL để xác nhận.

Không nên thêm nhiều ACL tạm thời mà không có người sở hữu và thời hạn thu hồi. Mỗi quyền bổ sung là một đường truy cập cần được quản lý.

### 2.5. Kiểm tra quyền hiệu lực

Các lệnh sau hỗ trợ kiểm tra metadata và đường dẫn mà không in nội dung bí mật:

    stat -c '%A %U:%G %n' /etc/myapp/credentials/db-password
    namei -l /etc/myapp/credentials/db-password
    getfacl -p /etc/myapp/credentials/db-password

- **stat** cho biết mode, owner, group và tên tệp.
- **namei -l** hiển thị quyền của từng thành phần trong đường dẫn.
- **getfacl** cho biết ACL và mask nếu có.

Có thể kiểm tra tài khoản dịch vụ thuộc nhóm nào bằng **id myapp**. Không dùng **cat**, **head**, **grep** hoặc lệnh debug in nội dung bí mật chỉ để xác nhận tệp có tồn tại. Nếu cần xác minh giá trị, hãy dùng một phép kiểm tra xác thực có kiểm soát, không hiển thị giá trị ra terminal hoặc log.

### 2.6. Quyền đọc trên Windows

Windows sử dụng Access Control Lists (ACL) gắn với security descriptor của đối tượng. Một ACL có thể cấp hoặc từ chối quyền cho user, group hoặc service identity cụ thể.

Với tệp bí mật, thường nên giới hạn quyền cho:

- Tài khoản dịch vụ thực sự cần đọc.
- **SYSTEM** nếu service manager hoặc hệ thống cần quyền quản lý.
- Nhóm quản trị được phê duyệt để vận hành và khôi phục.

Ví dụ kiểm tra ACL:

    icacls C:\ProgramData\MyApp\credentials\db-password

Khi triển khai, cần xem cả quyền kế thừa từ thư mục cha. Một tệp có ACL hẹp nhưng nằm trong thư mục mà nhiều người có thể thay thế hoặc đổi tên vẫn có thể bị tấn công thông qua việc thay thế đối tượng. Hãy bảo vệ cả thư mục và tệp, đồng thời kiểm tra service identity thực tế mà tiến trình sử dụng.

## 3. Lưu trữ và phân phối bí mật

### 3.1. Tránh đặt bí mật trực tiếp trong mã nguồn

Không nên ghi mật khẩu, API token hoặc private key vào mã nguồn. Dữ liệu này có thể tồn tại trong:

- Lịch sử Git và các bản commit cũ.
- Pull request, bản vá và bản sao repository.
- Ảnh container hoặc gói cài đặt.
- Log build, artifact và cache của hệ thống CI/CD.
- Bản sao lưu của máy phát triển.

Xóa một dòng bí mật trong commit mới không xóa giá trị khỏi lịch sử. Nếu bí mật đã được đưa vào repository hoặc artifact có khả năng bị người khác truy cập, hãy xem nó như đã bị lộ: thu hồi hoặc xoay vòng giá trị, rồi xử lý lịch sử và các bản sao theo quy trình của tổ chức.

Tệp **.env** có thể hữu ích trong phát triển cục bộ, nhưng không nên mặc định nó an toàn. Nếu dùng, hãy loại tệp chứa bí mật khỏi version control, giới hạn quyền đọc và tránh đưa nó vào image hoặc gói phát hành.

### 3.2. Secret manager và kho khóa

Một secret manager lưu trữ bí mật tập trung và kiểm soát việc cấp bí mật cho ứng dụng. Ví dụ, một hệ thống có thể dùng dịch vụ quản lý bí mật của nền tảng đám mây, Vault hoặc một kho khóa nội bộ.

Một secret manager thường hỗ trợ:

- Xác thực ứng dụng bằng workload identity hoặc danh tính máy.
- Cấp quyền đọc theo secret, môi trường hoặc nhóm ứng dụng.
- Lưu phiên bản và lịch sử thay đổi.
- Ghi audit event khi bí mật được đọc, tạo hoặc thu hồi.
- Xoay vòng bí mật và cập nhật consumer.
- Tích hợp với KMS hoặc HSM để bảo vệ khóa mã hóa.

Không phải mọi secret manager đều tự động bảo vệ toàn bộ vòng đời. Cần kiểm tra cách xác thực workload, quyền truy cập, mã hóa khi lưu và truyền, chính sách backup, khả năng audit và quy trình khôi phục.

### 3.3. Mã hóa khi lưu và khi truyền

Bí mật nên được bảo vệ khi truyền qua mạng và khi lưu trên thiết bị:

- **Encryption in transit:** dùng giao thức có xác thực và mã hóa, chẳng hạn TLS được cấu hình đúng, khi lấy bí mật từ dịch vụ từ xa.
- **Encryption at rest:** mã hóa dữ liệu lưu trên đĩa, backup hoặc kho bí mật.
- **Key separation:** khóa dùng để mã hóa bí mật cần được quản lý riêng với dữ liệu đã mã hóa. Nếu khóa và ciphertext cùng bị lộ, mã hóa có thể không còn tác dụng.
- **Access control:** chỉ mã hóa không thay thế quyền đọc. Một ứng dụng được phép giải mã vẫn có thể làm lộ plaintext qua log hoặc memory dump.

KMS (Key Management Service) giúp quản lý khóa mã hóa và kiểm soát thao tác cryptographic. HSM (Hardware Security Module) có thể giữ khóa trong phần cứng được bảo vệ và thực hiện thao tác mà không cần xuất khóa riêng ra ứng dụng. Lựa chọn phụ thuộc yêu cầu bảo mật, chi phí và nền tảng.

### 3.4. Cấp bí mật cho tiến trình

Có nhiều cách chuyển bí mật vào ứng dụng. Cần đánh giá bí mật có thể bị lộ qua giao diện nào.

**Biến môi trường** thuận tiện cho cấu hình, nhưng giá trị được kế thừa qua tiến trình con và có thể xuất hiện trong môi trường chẩn đoán hoặc crash dump. Trên Linux, khả năng đọc **/proc/<pid>/environ** phụ thuộc quyền, cấu hình procfs và kiểm soát truy cập của kernel. Vì vậy, không nên xem biến môi trường là kho bí mật có bảo đảm cô lập tuyệt đối.

**Đối số dòng lệnh** có thể xuất hiện trong danh sách tiến trình hoặc công cụ giám sát. Tránh truyền mật khẩu bằng **--password=...** hoặc đặt token trực tiếp sau tên lệnh.

**Tệp credentials riêng** cho phép áp dụng owner, group, ACL và mode. Ứng dụng đọc tệp khi khởi động hoặc khi cần, nhưng cần bảo vệ đường dẫn, thư mục cha và vòng đời tệp.

**File descriptor hoặc kênh IPC** có thể giảm việc để lộ bí mật qua tên tệp hoặc dòng lệnh. Cần bảo vệ tiến trình gửi/nhận, quyền truy cập descriptor và vòng đời dữ liệu.

Với systemd, một service có thể dùng **LoadCredential=** để cung cấp credential riêng cho service qua thư mục credentials do systemd quản lý. Service đọc tệp tương ứng dưới đường dẫn được chỉ ra bởi biến **CREDENTIALS_DIRECTORY**. Ví dụ cấu hình:

    [Service]
    User=myapp
    Group=myapp
    LoadCredential=db-password:/etc/credstore/db-password

Cơ chế này giúp phân phối credential cho đúng unit mà không phải đặt giá trị trực tiếp trong unit file. **LoadCredential=** không có nghĩa là nội dung nguồn tự động được mã hóa khi lưu. Nếu cần lưu trữ mã hóa, có thể xem xét **LoadCredentialEncrypted=** trên phiên bản systemd và nền tảng hỗ trợ, đồng thời quản lý khóa giải mã đúng cách.

### 3.5. Không để bí mật xuất hiện trong công cụ triển khai

Pipeline CI/CD có thể cần bí mật để đăng nhập registry, triển khai ứng dụng hoặc chạy kiểm thử. Cần:

- Dùng secret store của CI/CD và quyền truy cập theo repository, environment hoặc job.
- Chỉ cấp bí mật cho job cần dùng, không cấp cho mọi bước.
- Không in biến bí mật trong script hoặc bật chế độ trace shell khi xử lý bí mật.
- Không truyền bí mật qua tham số dòng lệnh nếu công cụ có cơ chế stdin, file descriptor hoặc credential store an toàn hơn.
- Không lưu bí mật trong artifact, cache, log hoặc biến đầu ra của job.
- Thu hồi credential của runner hoặc job sau khi kết thúc nếu đó là credential tạm thời.

Masking của CI/CD có thể che một số chuỗi đã đăng ký, nhưng không phải hàng rào bảo mật hoàn chỉnh. Biến đổi, mã hóa hoặc chia nhỏ giá trị có thể làm masking thất bại. Thiết kế tốt nhất là không đưa bí mật vào output ngay từ đầu.

## 4. Vòng đời của bí mật

Bí mật cần được quản lý từ lúc tạo đến lúc thu hồi. Một vòng đời cơ bản gồm:

1. **Tạo (provision):** tạo credential bằng nguồn đáng tin cậy, với entropy và độ dài phù hợp.
2. **Lưu (store):** đưa vào secret manager, kho khóa hoặc tệp được phân quyền.
3. **Cấp (deliver):** xác thực workload và cấp đúng bí mật cần thiết cho đúng tiến trình.
4. **Sử dụng (use):** giới hạn phạm vi, thời gian và nơi bí mật tồn tại.
5. **Theo dõi (audit):** ghi nhận ai hoặc workload nào đã truy cập, khi nào và thao tác gì, không ghi giá trị.
6. **Xoay vòng (rotate):** thay bí mật theo lịch hoặc khi có dấu hiệu rủi ro.
7. **Thu hồi (revoke):** vô hiệu hóa credential cũ và các bản sao không còn cần thiết.
8. **Hủy (destroy):** xóa dữ liệu và phiên bản theo chính sách lưu giữ, backup và pháp lý.

### 4.1. Xoay vòng mà không gây gián đoạn

Một ứng dụng có thể không đọc lại bí mật ngay khi nó được thay đổi. Nếu thay credential ở server trước khi client được cập nhật, kết nối có thể thất bại. Quy trình xoay vòng cần phối hợp cả bên cấp và bên sử dụng.

Một cách triển khai thường gặp:

1. Tạo credential mới trong secret manager hoặc hệ thống xác thực.
2. Cho phép credential mới và cũ cùng hợp lệ trong một khoảng chuyển tiếp nếu dịch vụ hỗ trợ.
3. Cập nhật secret version hoặc phân phối credential mới đến ứng dụng.
4. Reload hoặc restart có kiểm soát để consumer bắt đầu dùng giá trị mới.
5. Kiểm tra xác thực và hoạt động của ứng dụng bằng metric, health check và audit event.
6. Thu hồi credential cũ sau khi xác nhận không còn consumer sử dụng.

Không phải giao thức nào cũng hỗ trợ hai credential cùng lúc. Nếu không thể có khoảng chuyển tiếp, cần thiết kế cửa sổ bảo trì, thứ tự triển khai hoặc cơ chế rollback rõ ràng.

### 4.2. Xử lý khi nghi ngờ bí mật bị lộ

Khi phát hiện bí mật xuất hiện trong log, repository, ticket hoặc artifact:

- Xác định loại bí mật, phạm vi quyền và tài nguyên mà nó truy cập được.
- Thu hồi hoặc xoay vòng bí mật; không chỉ xóa dòng log hay file chứa giá trị.
- Kiểm tra audit log để xác định các lần sử dụng bất thường.
- Tìm các bản sao trong log tập trung, backup, cache, CI artifact và máy phát triển.
- Xóa hoặc hạn chế truy cập bản sao theo quy trình lưu giữ dữ liệu.
- Kiểm tra nguyên nhân khiến giá trị được ghi ra và sửa đường đi dữ liệu để tránh tái diễn.

Nếu bí mật có thể truy cập dữ liệu hoặc dịch vụ quan trọng, ưu tiên vô hiệu hóa quyền truy cập và xác minh phạm vi ảnh hưởng trước khi xử lý việc dọn dẹp bản sao.

## 5. Tránh rò rỉ bí mật qua nhật ký

### 5.1. Vì sao log dễ làm lộ bí mật?

Log thường được gửi đến hệ thống tập trung, lưu lâu hơn vòng đời tiến trình và được chia sẻ với nhiều nhóm vận hành. Một dòng debug tưởng như vô hại có thể được sao chép sang dashboard, hệ thống cảnh báo, ticket hoặc dịch vụ phân tích.

Những dữ liệu không nên ghi trực tiếp:

- Mật khẩu, API token, access token và refresh token.
- HTTP **Authorization**, cookie và session identifier.
- Private key, seed, recovery code và nội dung credential.
- Connection string có username/password.
- Nội dung request/response có dữ liệu nhạy cảm.
- Query parameter chứa token hoặc mã truy cập.
- Header hoặc payload chứa dữ liệu xác thực.

Log stack trace cũng có thể làm lộ bí mật nếu exception message chứa URL có credential, câu truy vấn có dữ liệu nhạy cảm hoặc đối tượng được serialize toàn bộ.

### 5.2. Allowlist trường log

Cách an toàn hơn là xác định trước những trường được phép ghi. Ví dụ:

    {
      "timestamp": "2026-11-29T10:15:30Z",
      "level": "ERROR",
      "service": "payment-api",
      "request_id": "req-7f21",
      "operation": "database_authentication",
      "result": "failed",
      "error_code": "AUTH_REJECTED"
    }

Log này cho biết dịch vụ nào gặp lỗi, thao tác nào thất bại và request nào cần điều tra. Nó không cần chứa username/password, token hoặc toàn bộ connection string.

Một số nguyên tắc:

- Ưu tiên allowlist trường log thay vì ghi toàn bộ object rồi cố gắng xóa trường nhạy cảm.
- Dùng ID tương quan không chứa credential để nối log giữa các thành phần.
- Ghi mã lỗi đã chuẩn hóa thay vì toàn bộ payload đầu vào.
- Không ghi raw request/response trong môi trường sản xuất nếu không có nhu cầu và kiểm soát đặc biệt.
- Giới hạn quyền đọc log, thời gian lưu và khả năng xuất dữ liệu.
- Áp dụng redaction trước khi dữ liệu rời khỏi tiến trình hoặc trước khi ghi vào sink.

### 5.3. Redaction và masking

Redaction loại bỏ trường nhạy cảm; masking thay giá trị bằng ký hiệu che một phần. Ví dụ, thay header Authorization bằng **[REDACTED]** trước khi log.

Không nên chỉ dựa vào regex tìm chuỗi như **password=** vì bí mật có thể xuất hiện trong JSON, URL, exception, header, nested object hoặc định dạng khác. Bộ lọc cần dựa trên schema và phân loại trường.

Masking một phần cũng có thể làm lộ thông tin nếu giá trị có entropy thấp hoặc cấu trúc dễ đoán. Với token và private key, tốt nhất không ghi bất kỳ phần nào của giá trị. Với dữ liệu cần đối chiếu, dùng ID ngẫu nhiên hoặc HMAC có khóa riêng được quản lý an toàn thay vì ghi bản băm không khóa của một giá trị dễ đoán.

### 5.4. Log, trace và metric đều có thể rò rỉ

OpenTelemetry attributes, span events, baggage, metric labels và thông tin exception có thể đi vào cùng hệ thống quan sát như log. Vì vậy, quy tắc chống rò rỉ phải áp dụng cho cả ba loại telemetry:

- **Logs:** sự kiện có nội dung và ngữ cảnh.
- **Traces:** chuỗi span của request, có thể chứa URL, header hoặc thuộc tính tùy biến.
- **Metrics:** nhãn có thể vô tình chứa user ID, email, token hoặc dữ liệu đầu vào.

Không đưa secret, session ID hoặc dữ liệu cá nhân vào metric label. Giá trị có cardinality cao còn làm tăng chi phí lưu trữ và truy vấn. Hãy dùng nhãn có tập giá trị hữu hạn như **operation**, **status** hoặc **error_code**.

### 5.5. Không để log trở thành bản sao của tệp cấu hình

Các thao tác debug như in toàn bộ cấu hình lúc khởi động rất tiện, nhưng có thể làm lộ bí mật trong tệp. Thay vào đó, log trạng thái đã được chọn lọc:

- Tên profile hoặc môi trường đang dùng.
- Phiên bản cấu hình.
- Tên secret reference hoặc version ID, không phải secret value.
- Trạng thái credential đã được nạp hay chưa.
- Kết quả kết nối hoặc xác thực.
- Thời điểm cập nhật và kết quả reload.

Nếu cần kiểm tra cấu hình, tạo một hàm hiển thị bản đã loại bỏ trường nhạy cảm và kiểm thử hàm đó như một phần của ứng dụng.

## 6. Bí mật trong bộ nhớ và vòng đời tiến trình

Khi ứng dụng cần xác thực, bí mật cuối cùng thường phải xuất hiện ở dạng có thể sử dụng trong bộ nhớ của tiến trình. Phân quyền tệp và mã hóa khi lưu không ngăn được một tiến trình đã có quyền đọc bí mật truy cập giá trị đó.

Một số nguyên tắc giảm rủi ro:

- Chỉ đọc bí mật khi cần, tránh sao chép qua nhiều object hoặc biến toàn cục.
- Giới hạn thời gian bí mật tồn tại trong bộ nhớ nếu kiến trúc cho phép.
- Không đưa giá trị vào exception, assertion message, debug dump hoặc crash report.
- Giới hạn quyền truy cập debugger và core dump trên máy chạy dịch vụ.
- Không dùng chung tài khoản dịch vụ giữa nhiều ứng dụng không liên quan.
- Khi có thể, dùng API ký hoặc giải mã từ KMS/HSM để ứng dụng không cần xuất khóa riêng.
- Thiết kế reload credential có kiểm soát để thay bí mật mà không ghi nó vào log.

Trong một số runtime, chuỗi là immutable hoặc garbage collector quản lý bộ nhớ, nên ứng dụng không thể bảo đảm xóa sạch mọi bản sao ngay lập tức. Ghi đè một buffer có thể giảm thời gian tồn tại của bản sao do ứng dụng kiểm soát, nhưng không phải bảo đảm tuyệt đối nếu runtime hoặc thư viện đã tạo thêm bản sao.

## 7. Kiểm soát truy cập log và cấu hình vận hành

Bảo vệ nội dung lúc ghi là chưa đủ. Hệ thống cần quản lý ai có thể đọc, sửa, xuất và xóa log hoặc cấu hình.

Với log:

- Tách nhóm vận hành cần xem log khỏi nhóm có quyền quản trị secret store.
- Dùng role-based access control theo service, môi trường và mức độ nhạy cảm.
- Bảo vệ log tập trung bằng mã hóa và audit truy cập.
- Giới hạn thời gian lưu theo mục đích và yêu cầu tuân thủ.
- Kiểm soát quyền tải xuống, chia sẻ và xuất log sang ticket hoặc công cụ bên ngoài.

Với cấu hình:

- Chỉ pipeline hoặc tài khoản quản trị được phép thay đổi cấu hình sản xuất.
- Ứng dụng chỉ cần quyền đọc cấu hình trong runtime nếu không có nhu cầu cập nhật.
- Phân biệt quyền đọc cấu hình thường và quyền đọc secret.
- Kiểm tra quyền kế thừa, ACL, symlink và thư mục cha.
- Ghi nhận phiên bản cấu hình và người thay đổi để hỗ trợ rollback và điều tra.

Một tệp có mode 0640 vẫn có thể bị lộ nếu nhóm sở hữu chứa quá nhiều người hoặc thư mục cha cho phép người khác thay thế tệp. Cần xem quyền theo toàn bộ đường đi và danh tính tiến trình thực tế.

## 8. Tình huống thực tế: dịch vụ kết nối cơ sở dữ liệu

Giả sử dịch vụ **orders-api** cần kết nối PostgreSQL. Cấu hình gồm hostname, port, database name, username và password.

Một cách triển khai rủi ro là đặt toàn bộ connection string vào biến môi trường, truyền nó qua tham số khởi chạy và in toàn bộ cấu hình khi ứng dụng khởi động. Khi xác thực thất bại, exception có thể đưa connection string vào log. Giá trị có thể xuất hiện ở process listing, crash dump, CI log và hệ thống quan sát.

Một thiết kế chặt chẽ hơn có thể thực hiện như sau:

1. Lưu hostname, port và database name trong cấu hình thông thường.
2. Lưu password dưới dạng secret trong secret manager hoặc credential file được giới hạn quyền.
3. Chạy **orders-api** bằng tài khoản dịch vụ riêng.
4. Cấp quyền đọc đúng secret cho workload identity hoặc tài khoản dịch vụ đó.
5. Đọc credential qua secret API, systemd credential hoặc tệp được phân quyền.
6. Tạo kết nối mà không ghi password hoặc connection string ra log.
7. Khi xác thực thất bại, log **operation=database_authentication**, **result=failed** và error code đã chuẩn hóa.
8. Theo dõi secret version và thực hiện rotation có khoảng chuyển tiếp phù hợp.
9. Thu hồi credential cũ sau khi xác nhận mọi instance đã dùng giá trị mới.

Ví dụ log an toàn:

    {
      "service": "orders-api",
      "operation": "database_authentication",
      "result": "failed",
      "error_code": "AUTH_REJECTED",
      "secret_version": "db-password-v12"
    }

**secret_version** là định danh phiên bản, không phải nội dung bí mật. Tuy nhiên, chỉ ghi metadata này nếu nó không tiết lộ thông tin nhạy cảm về hạ tầng theo chính sách của tổ chức.

## 9. Checklist triển khai

Trước khi đưa một dịch vụ vào vận hành, hãy kiểm tra:

1. Đã phân loại trường cấu hình nào là bí mật và trường nào chỉ là cấu hình thông thường chưa?
2. Bí mật có bị commit vào repository, image, artifact hoặc lịch sử shell không?
3. Mỗi dịch vụ có tài khoản hoặc workload identity riêng không?
4. Tệp bí mật có owner, group, mode và ACL giới hạn đúng không?
5. Các thư mục cha có quyền traverse và sửa đổi phù hợp không?
6. Ứng dụng có thực sự cần quyền ghi bí mật hay chỉ cần quyền đọc?
7. Bí mật có xuất hiện trong argv, environment, exception, debug output hoặc crash dump không?
8. Log, trace và metric có allowlist hoặc redaction cho trường nhạy cảm không?
9. Quyền đọc log có được giới hạn và audit không?
10. Có quy trình rotation, revoke và xử lý khi bí mật bị lộ không?
11. Có kiểm thử để xác nhận secret value không xuất hiện trong log hoặc artifact không?
12. Có kế hoạch backup và khôi phục secret store mà vẫn bảo vệ khóa mã hóa không?

## 10. Câu hỏi tự kiểm tra

1. Vì sao mật khẩu cơ sở dữ liệu cần được quản lý khác với số cổng lắng nghe?
2. Mode 0640 cho phép owner, group và other làm gì?
3. Vì sao quyền execute trên thư mục có ý nghĩa khác với quyền execute trên tệp?
4. Umask ảnh hưởng đến quyền tệp mới được tạo như thế nào?
5. Vì sao biến môi trường và tham số dòng lệnh có thể làm lộ bí mật?
6. Secret manager cần kiểm soát những bước nào trong vòng đời bí mật?
7. Vì sao mã hóa khi lưu không thay thế kiểm soát quyền đọc?
8. Khi xoay vòng mật khẩu, vì sao cần phối hợp thứ tự cập nhật giữa server và consumer?
9. Vì sao không nên log toàn bộ request hoặc connection string khi xác thực thất bại?
10. Log, trace và metric có thể rò rỉ dữ liệu theo những cách nào?
11. Khi nghi ngờ token bị lộ, vì sao xóa log không đủ để xử lý sự cố?
12. Làm thế nào để xác minh quyền đọc một tệp bí mật mà không in nội dung của nó?

Quản lý bí mật tốt là kết quả của nhiều lớp kiểm soát cùng hoạt động: phân loại đúng dữ liệu, cấp quyền tối thiểu, phân phối có kiểm soát, giới hạn thời gian sử dụng, xoay vòng và thu hồi, đồng thời ngăn giá trị nhạy cảm đi vào log và telemetry. Khi các lớp này được thiết kế cùng nhau, ứng dụng vẫn có thể được chẩn đoán và vận hành mà không biến hệ thống quan sát thành một nguồn rò rỉ bí mật.

