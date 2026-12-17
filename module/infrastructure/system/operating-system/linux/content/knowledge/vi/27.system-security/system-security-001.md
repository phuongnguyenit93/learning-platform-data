# Nguyên tắc đặc quyền tối thiểu và giảm bề mặt tấn công

Một dịch vụ Linux có thể chạy ổn định trong nhiều tháng nhưng vẫn có quyền rộng hơn công việc của nó cần. Ví dụ, chương trình chỉ đọc báo cáo lại chạy bằng root; tiến trình chỉ cần ghi vào một thư mục lại sửa được toàn bộ mã ứng dụng; một máy chủ nội bộ lại lắng nghe trên mọi địa chỉ mạng. Khi có lỗi hoặc lỗ hổng, những quyền và điểm tiếp cận thừa này làm sự cố lan xa hơn.

Bài học trình bày cách giảm quyền và giảm bề mặt tấn công trên Ubuntu bằng một quy trình có bằng chứng: xác định công việc, lập bản đồ quyền, quan sát hệ thống, thay đổi nhỏ, kiểm tra cả điều được phép lẫn điều cần bị từ chối, rồi chuẩn bị hoàn tác. Những lệnh trong bài là hướng dẫn cho môi trường thực hành đáp ứng điều kiện, không phải kết quả đã chạy trên máy người học.

## 1. Mục tiêu học tập

Sau bài học, bạn cần:

- Diễn đạt một nhu cầu quyền theo chủ thể, tài nguyên, thao tác, phạm vi và thời gian.
- Phân biệt tài khoản ít quyền với tiến trình ít quyền trong thực tế.
- Nhận diện bề mặt tấn công từ mạng, dữ liệu đầu vào, socket cục bộ, cơ chế tự chạy và đường quản trị.
- Giải thích vì sao nhóm đặc quyền, tệp có thể sửa và cấu hình do người dùng kiểm soát có thể tạo quyền gián tiếp.
- Dùng các lệnh quan sát để lập danh sách kiểm tra có giới hạn.
- Thiết kế thay đổi giữ được chức năng cần thiết và có tiêu chí hoàn tác rõ ràng.

Kiến thức nền cần có gồm tài khoản/nhóm Linux, quyền `rwx`, đường dẫn tuyệt đối, dịch vụ systemd và cổng TCP/UDP. Bài này không thay thế tài liệu chuyên sâu về sudoers, AppArmor, firewall, quản lý khóa SSH hoặc cập nhật bản LTS. Chúng được đưa vào đúng vị trí trong thiết kế bảo mật, thay vì cấu hình toàn bộ trong một lần.

## 2. Đặc quyền tối thiểu là cấp đủ cho một công việc cụ thể

### 2.1. Viết nhu cầu trước khi viết lệnh

Nguyên tắc đặc quyền tối thiểu yêu cầu một chủ thể chỉ có những quyền cần để hoàn thành nhiệm vụ được giao. “Chỉ cần” phải được giải thích theo một công việc và tài nguyên xác định; không thể đánh giá bằng cảm giác rằng một tài khoản “có vẻ không phải admin”.

Một mô tả quyền hữu ích có năm thành phần:

~~~text
Chủ thể: ai hoặc tiến trình nào?
Tài nguyên: tệp, thư mục, dịch vụ, socket, API hay máy nào?
Thao tác: đọc, ghi, thực thi, khởi động lại, cấp quyền hay xóa?
Phạm vi: tài nguyên cụ thể nào, trong môi trường nào?
Thời gian: luôn có, theo phiên hay trong cửa sổ công việc?
~~~

Ví dụ:

> Tiến trình tạo báo cáo cần đọc dữ liệu đã tổng hợp trong thư mục đầu vào và ghi tệp mới vào thư mục đầu ra của chính nó. Nó không cần sửa mã chương trình, đọc khóa SSH của quản trị viên, quản lý gói hay khởi động lại máy chủ.

Mô tả này có thể chuyển thành một ma trận quyền và các phép kiểm tra. Câu “ứng dụng cần quyền cho chạy được” thì chưa thể kiểm chứng.

### 2.2. Không chỉ có hai trạng thái root và không-root

Linux gắn danh tính, nhóm và các thuộc tính bảo mật với tiến trình. Quyền hiệu lực còn phụ thuộc tài nguyên, ACL, capabilities, chính sách bắt buộc và môi trường thực thi. Vì vậy:

- Chạy bằng UID khác 0 thường là bước quan trọng để giảm quyền.
- Tài khoản đó vẫn có thể đọc hoặc sửa dữ liệu quá rộng nếu nhóm, ACL hoặc mode cho phép.
- Một tiến trình không-root có thể giữ capabilities hoặc gọi một dịch vụ đặc quyền.
- Một tiến trình root có thể bị giới hạn bởi những cơ chế khác; tên root không mô tả mọi ranh giới trên mọi hệ thống.

Capabilities tách một số đặc quyền truyền thống thành các quyền cụ thể của Linux; chẳng hạn quyền liên quan mạng hoặc bỏ qua kiểm tra truy cập tệp. Mỗi capability vẫn phải có lý do cấp và được kiểm tra theo phạm vi. [Tổng quan capabilities](https://man7.org/linux/man-pages/man7/capabilities.7.html)

Điều cần đánh giá là khả năng thực hiện thao tác, không chỉ chuỗi tên tài khoản.

### 2.3. Quyền con người và quyền dịch vụ nên có mục đích riêng

| Loại chủ thể | Nhu cầu điển hình | Quyền dễ bị cấp thừa |
|---|---|---|
| Người dùng thông thường | Làm việc với dữ liệu của mình | Toàn quyền quản trị chỉ để đọc một log |
| Người vận hành ứng dụng | Theo dõi, thao tác một dịch vụ được giao | Sửa mọi unit, mở shell root |
| Người triển khai | Cập nhật mã theo quy trình | Giữ khóa toàn hệ thống hoặc đọc mọi dữ liệu nghiệp vụ |
| Tiến trình ứng dụng | Xử lý yêu cầu và dữ liệu trong phạm vi | Chạy root, ghi mã của chính mình, truy cập socket quản trị |
| Tiến trình sao lưu | Đọc dữ liệu cần sao lưu và ghi kho đích | Được dùng khóa sản xuất cho mọi môi trường |
| Công cụ giám sát | Đọc chỉ số và trạng thái cần thiết | Ghi cấu hình, nạp mã hoặc điều khiển daemon không liên quan |

Không dùng một tài khoản chung cho mọi dịch vụ chỉ vì thuận tiện. Khi nhiều thành phần dùng cùng danh tính và tài nguyên dùng chung, lỗi ở một thành phần có thể ảnh hưởng những thành phần khác trong cùng phạm vi quyền.

Ngược lại, tạo thật nhiều tên tài khoản mà vẫn cho tất cả vào một nhóm có toàn quyền ghi cũng không đạt mục tiêu. Sự tách biệt phải thể hiện trong tài nguyên và hành động được phép.

### 2.4. Giảm thời gian giữ quyền

Một người có quyền triển khai không nhất thiết cần dùng quyền đó trong mọi phiên làm việc. Có thể tách công việc thông thường và thao tác đặc quyền, cấp quyền theo nhiệm vụ, thu hồi sau cửa sổ đã định và giữ dấu vết thao tác.

Ubuntu sử dụng cơ chế nâng quyền có kiểm soát để thực hiện tác vụ quản trị. Khi áp dụng, hãy kiểm tra chính sách và công cụ thực tế của phiên bản Ubuntu đang dùng; không coi mọi cài đặt là cùng một cấu hình sudo. [Quản lý người dùng Ubuntu](https://ubuntu.com/server/docs/how-to/security/user-management/)

Một phiên shell root kéo dài làm nhiều lệnh sau đó chạy với quyền cao mà người thực hiện có thể quên. Dùng thao tác nâng quyền có mục tiêu giúp thu hẹp công việc đang được thực hiện, nhưng tính đúng của phạm vi còn phụ thuộc chính sách cho phép.

## 3. Bề mặt tấn công rộng hơn số cổng mở

### 3.1. Khái niệm qua một đường xử lý

Bề mặt tấn công gồm những điểm mà dữ liệu hoặc hành động có thể tác động tới hệ thống qua một ranh giới tin cậy. Một ứng dụng không mở cổng vẫn có thể xử lý tệp nhập khẩu, chạy job định kỳ hoặc nhận lệnh qua Unix socket.

~~~text
Nguồn ít tin cậy hơn
  |        |          |             |
  |        |          |             +--> kho gói / mã triển khai
  |        |          +----------------> tệp hoặc hàng đợi đầu vào
  |        +---------------------------> API / Unix socket
  +------------------------------------> cổng mạng
                                         |
                                         v
                               Thành phần xử lý đầu vào
                                         |
                                         v
                          Quyền, dữ liệu và dịch vụ có thể tác động
~~~

Sơ đồ đặt ra hai câu hỏi khác nhau:

1. Đầu vào có thể đi vào thành phần nào?
2. Nếu thành phần đó làm sai, nó có thể thực hiện hành động gì?

Giảm điểm vào giải quyết một phần câu hỏi thứ nhất. Giảm quyền giúp thu hẹp hậu quả ở câu hỏi thứ hai.

### 3.2. Các nhóm bề mặt cần kiểm kê

| Nhóm | Ví dụ trên máy Linux | Câu hỏi cần trả lời |
|---|---|---|
| Mạng | Cổng TCP/UDP, giao diện quản trị, IPv6 | Ai có thể tới, qua đường nào? |
| IPC cục bộ | Unix socket, D-Bus, socket daemon | Ai có quyền gọi và thao tác đó làm được gì? |
| Tệp và bộ phân tích | Tệp tải lên, báo cáo nhập, cấu hình, plugin | Dữ liệu có thể trở thành mã hoặc thay đổi hành vi không? |
| Cơ chế tự chạy | Service, socket activation, timer, cron | Ai có thể sửa đầu vào của tiến trình đặc quyền? |
| Danh tính và bí mật | Nhóm admin, khóa, token, thông tin kết nối | Danh tính này có thể đi tới hệ thống nào khác? |
| Chuỗi cung ứng | Kho gói, bản cài, script triển khai | Ai có thể đưa mã vào máy và bằng cơ chế tin cậy nào? |
| Phần cứng và console | Thiết bị, đĩa, console máy ảo | Quyền quản trị ngoài hệ điều hành thuộc về ai? |

Danh sách này là cách tổ chức kiểm kê, không phải công thức tính một điểm rủi ro duy nhất. Mỗi máy có vai trò và đường tin cậy khác nhau.

### 3.3. Đang cài, đang chạy, đang lắng nghe và có thể truy cập

Bốn trạng thái này không đồng nghĩa:

- Một gói đang cài có thể chưa có tiến trình chạy.
- Một dịch vụ đang chạy có thể không có cổng mạng.
- Một socket lắng nghe có thể chỉ gắn loopback hoặc được lọc từ xa.
- Một cổng đã đóng trên một đường kiểm tra vẫn có thể được tiếp cận qua đường khác.

Với systemd, cần xét cả cơ chế kích hoạt. Một service chưa chạy có thể được kích hoạt khi có truy cập vào socket hoặc khi timer đến hạn. Dừng riêng service không tự chứng minh chức năng đã bị loại bỏ.

Ngược lại, gỡ một gói chỉ để giảm số lượng gói có thể ảnh hưởng phụ thuộc và chức năng phục hồi. Mục tiêu là loại bỏ khả năng không cần thiết sau khi xác định chủ sở hữu và phụ thuộc, không phải làm danh sách ngắn bằng mọi giá.

### 3.4. Không nhìn thấy từ Internet vẫn chưa hết rủi ro

Một giao diện quản trị chỉ nghe trên `127.0.0.1` thường thu hẹp đường truy cập từ mạng ngoài, nhưng tiến trình cục bộ, proxy hoặc cơ chế chuyển tiếp vẫn có thể tiếp cận nó. Một Unix socket có quyền rộng còn có thể cho tài khoản cục bộ thao tác đặc quyền.

Quyền điều khiển Docker daemon là ví dụ về quyền gián tiếp có sức mạnh lớn. Với daemon chạy root, cho phép một ứng dụng điều khiển daemon có thể mở đường tác động tới host thông qua các khả năng như gắn thư mục. [Bề mặt của Docker daemon](https://docs.docker.com/engine/security/#docker-daemon-attack-surface)

Không cần khai thác thử để nhận diện vấn đề. Khi kiểm kê thấy socket điều khiển đặc quyền được cấp cho ứng dụng, hãy ghi thành một quyền cần giải thích và đánh giá theo cấu hình thực tế. Rootless, cơ chế ủy quyền hoặc môi trường tách biệt có thể thay đổi phạm vi, nên không suy ra mọi triển khai Docker đều giống nhau.

## 4. Chuyển nguyên tắc thành một ma trận quyền

### 4.1. Ví dụ dịch vụ xuất báo cáo

Xét một dịch vụ giả định tên `report-worker`:

- Nhận dữ liệu tổng hợp đã chuẩn bị trong `/srv/report-input`.
- Đọc mã từ `/opt/report-worker`.
- Ghi báo cáo trong `/var/lib/report-worker/output`.
- Ghi thông báo vận hành qua cơ chế log được cung cấp.
- Không tiếp nhận kết nối từ Internet.
- Không cần quản lý gói, tạo tài khoản hay điều khiển container.

Ma trận mong muốn:

| Tài nguyên / hành động | Tiến trình report-worker | Người triển khai được giao | Quản trị hệ thống |
|---|---|---|---|
| Đọc mã đã triển khai | Có | Có | Theo nhiệm vụ quản trị |
| Sửa mã chương trình | Không | Theo quy trình triển khai | Theo quy trình quản trị |
| Đọc đầu vào được giao | Có | Chỉ khi có nhu cầu riêng | Theo nhiệm vụ được cho phép |
| Ghi đầu ra của dịch vụ | Có | Không mặc định | Theo nhiệm vụ được cho phép |
| Đọc home quản trị | Không | Không mặc định | Theo quyền cần thiết |
| Sửa unit hệ thống | Không | Không mặc định | Theo quy trình thay đổi |
| Cài gói hệ điều hành | Không | Không mặc định | Theo quy trình thay đổi |
| Gọi socket container đặc quyền | Không | Không mặc định | Chỉ khi công việc yêu cầu |

Bảng là thiết kế của tình huống, không phải mode mặc định của Ubuntu. Để triển khai cần ánh xạ vào owner, group, mode, ACL và chính sách dịch vụ thật.

### 4.2. Vì sao mã không nên do tiến trình ứng dụng tự sửa?

Nếu ứng dụng có quyền ghi mã hoặc thư mục chứa mã, một lỗi thực thi trong ứng dụng có thể biến thành thay đổi được giữ lại cho lần khởi động sau. Tách mã chỉ đọc và dữ liệu ghi giúp thu hẹp loại thay đổi mà tiến trình đang chạy có thể thực hiện.

Quyền ghi thư mục cha cũng quan trọng. Một tệp có mode chỉ đọc không đủ nếu chủ thể có thể thay thế tên tệp trong thư mục chứa nó. Khi xem xét khả năng sửa mã, kiểm tra cả đường dẫn, thư mục cha và các liên kết liên quan.

Việc đi qua đường dẫn cần quyền tìm kiếm trên các thư mục thành phần. Vì vậy một lỗi đọc tệp không được giải thích chỉ bằng mode của tệp cuối. [Phân giải đường dẫn Linux](https://man7.org/linux/man-pages/man7/path_resolution.7.html)

### 4.3. Một tiến trình ít quyền vẫn làm hỏng dữ liệu của chính nó

Nếu nhiệm vụ cho phép ứng dụng xóa hoặc sửa đầu ra, lỗi trong ứng dụng có thể phá đầu ra đó. Đặc quyền tối thiểu thu hẹp phạm vi tác động; nó không biến quyền ghi hợp lệ thành không thể bị lạm dụng.

Do đó vẫn cần sao lưu, kiểm soát phiên bản dữ liệu khi phù hợp, giám sát và phục hồi. Không dùng “chạy non-root” làm lý do bỏ các cơ chế này.

## 5. Các lớp quyền bổ sung cho nhau như thế nào?

### 5.1. Owner, group, mode và ACL

Quyền truy cập tệp cần bắt đầu từ chủ thể thực hiện thao tác. Hãy kiểm tra UID, nhóm và quyền trên toàn đường dẫn, rồi mới kết luận cần thay đổi ở đâu.

Ví dụ quan sát, dùng đường dẫn thực tế đã được xác định trong phạm vi công việc:

~~~bash
id
id report-worker
namei -l /opt/report-worker
stat -c '%A %a %U:%G %n' /opt/report-worker
getfacl -p /opt/report-worker
~~~

Các tên và đường dẫn ở đây thuộc ví dụ thiết kế, không phải tài nguyên bắt buộc có sẵn. Nếu không tồn tại, ghi nhận điều đó thay vì tạo một cây thư mục khác để khớp lệnh.

ACL cho phép mô tả quyền chi tiết hơn các nhóm owner/group/other thông thường. Khi có ACL, cần xét cả mask và quyền hiệu lực; chỉ nhìn một mode hoặc một mục ACL riêng có thể thiếu ngữ cảnh. [Quyền truy cập với ACL](https://manpages.debian.org/bookworm/acl/acl.5.en.html)

Những cách xử lý sau thường phá thiết kế:

- `chmod -R 777` để bỏ lỗi truy cập.
- `chown -R` một cây dữ liệu dùng chung cho ứng dụng chỉ vì một tệp báo lỗi.
- Thêm mọi tài khoản vào nhóm có quyền ghi rồi gọi đó là chia sẻ có kiểm soát.
- Sửa quyền tệp do gói hệ điều hành quản lý mà không xét lần cập nhật tiếp theo.

Khi có lỗi quyền, thu thập lỗi, danh tính hiệu lực, đường dẫn và thao tác. Sau đó đề xuất thay đổi nhỏ nhất giải quyết đúng nhu cầu. Đừng coi mọi thông báo “Permission denied” là lý do cấp thêm quyền.

### 5.2. Quyền ghi có thể mạnh hơn tên thao tác được cấp

Một người chỉ được phép “khởi động lại dịch vụ” có vẻ ít quyền. Nhưng nếu người đó cũng sửa được unit, chương trình chạy bởi unit hoặc cấu hình có khả năng nạp mã, lần khởi động lại có thể thực thi nội dung do họ kiểm soát.

Quyền cần được đánh giá theo chuỗi:

~~~text
Có thể sửa tệp A
      |
      v
Tiến trình đặc quyền đọc hoặc thực thi A
      |
      v
Thao tác được thực hiện với quyền của tiến trình đó
~~~

Không cần tệp mang phần mở rộng `.sh`. Plugin, hook, cấu hình có lệnh, đường dẫn chương trình hoặc nội dung được diễn giải đều có thể liên quan.

Khi thiết kế ủy quyền, xác minh cả chương trình, tham số, tài nguyên đầu vào và các đường dẫn do người được cấp quyền kiểm soát. Cho phép một editor, shell hoặc trình thông dịch chạy bằng root có phạm vi khác rất nhiều so với cho phép một thao tác cố định.

Tài liệu sudoers mô tả việc khớp lệnh, tham số và các lựa chọn chính sách. Các triển khai và phiên bản có thể khác nhau, nên không sao chép một dòng sudoers chưa đối chiếu rồi coi đó là quyền hẹp. [Chính sách sudoers](https://man7.org/linux/man-pages/man5/sudoers.5.html)

Bài này chỉ quan sát chính sách được cấp bằng `sudo -l`. Không chỉnh sudoers, đổi nhóm quản trị hoặc thay quyền của người đang dùng để thực hành.

### 5.3. Capabilities cũng cần được thu hẹp

Một capability không phải nhãn “an toàn vì ít hơn root”. Có capability cho phạm vi thao tác rộng hoặc tác động tới cơ chế cách ly. Khi một ứng dụng yêu cầu capability, hãy hỏi:

1. Tính năng nào thực sự cần quyền này?
2. Có thể giao phần việc đó cho thành phần nhỏ hơn không?
3. Quyền tồn tại trong bao lâu?
4. Ai sửa được chương trình được cấp?
5. Cách kiểm tra quyền hiệu lực và thu hồi là gì?

Không tự cấp capabilities cho một trình thông dịch dùng chung. Nếu mọi người đều chạy được trình thông dịch đó với thuộc tính mới, phạm vi không còn chỉ là một ứng dụng.

Trong bài lab, dịch vụ chỉ ngủ và tạo một dấu mốc trong thư mục runtime riêng nên không cần capabilities. Điều này là kết quả của nhiệm vụ đã chọn, không phải quy tắc áp dụng cho mọi dịch vụ hệ thống.

### 5.4. Không nâng quyền qua exec không có nghĩa đã bỏ mọi quyền

`NoNewPrivileges` ngăn việc có thêm đặc quyền qua `execve` theo cơ chế tương ứng, chẳng hạn từ setuid hoặc file capabilities. Nó được kế thừa qua các tiến trình con và có thể quan sát ở trường `NoNewPrivs` trong `/proc/PID/status`. [Thuộc tính no_new_privs](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html)

Cơ chế này không tự thu hồi quyền đã có và không tự cấm mọi thao tác nguy hiểm. Một tiến trình có quyền ghi dữ liệu vẫn ghi được dữ liệu ấy. Một tiến trình có quyền gọi API quản trị vẫn cần chính sách của API để hạn chế hành động.

Vì thế hãy kết hợp danh tính, tài nguyên, capabilities và cách ly thay vì bật một tùy chọn rồi coi toàn bộ nhiệm vụ đã xong.

### 5.5. AppArmor và giới hạn của từng lớp

AppArmor bổ sung chính sách kiểm soát truy cập cho các chương trình theo profile. Cần kiểm tra chương trình thực tế có profile áp dụng hay không và profile đang ở chế độ nào. `Complain` phục vụ quan sát vi phạm theo ngữ nghĩa của profile; không được coi là tương đương một profile đang enforce đầy đủ. [AppArmor trên Ubuntu](https://ubuntu.com/server/docs/how-to/security/apparmor/)

Một máy có AppArmor active không có nghĩa mọi tiến trình đều được ràng buộc bởi một profile phù hợp. Ngược lại, thiếu một cơ chế trong một công cụ đánh giá không chứng minh không có lớp bảo vệ khác.

Khi cần điều tra, đọc trạng thái và nhật ký liên quan. Không vô hiệu hóa AppArmor toàn hệ thống để chữa một lỗi ứng dụng chưa được xác định.

### 5.6. Giới hạn tài nguyên và giới hạn quyền có mục tiêu khác nhau

Hạn mức bộ nhớ, CPU, số tiến trình hoặc dung lượng giúp giảm tác động của hành vi tiêu thụ tài nguyên. Chúng bổ sung cho kiểm soát truy cập nhưng không thay thế nó.

Một dịch vụ chỉ có 100 MiB RAM vẫn có thể sửa một tệp nhạy cảm nhỏ nếu được cấp quyền. Ngược lại, dịch vụ không-root vẫn có thể làm cạn tài nguyên trong phạm vi chưa bị giới hạn.

Thiết kế cần cân bằng khả dụng và hạn chế tác động. Một mức trần quá thấp làm chức năng hợp lệ thất bại cũng là một vấn đề vận hành, không phải thành tích bảo mật.

## 6. Quy trình giảm bề mặt tấn công có kiểm soát

### 6.1. Bắt đầu từ vai trò máy

Một máy trạm phát triển, máy chủ cơ sở dữ liệu và máy xử lý job có nhu cầu khác nhau. Không dùng một danh sách “tắt hết dịch vụ X, Y, Z” cho mọi vai trò.

Trước mỗi thay đổi, viết:

~~~text
Vai trò máy:
Chủ sở hữu chức năng:
Chức năng cần giữ:
Đường quản trị và phục hồi:
Đầu vào ít tin cậy hơn:
Tài nguyên nhạy cảm:
Dịch vụ hoặc quyền đang xét:
Phép kiểm tra trước/sau:
Điều kiện hoàn tác:
~~~

Nếu chưa biết dịch vụ phục vụ ai hoặc có phụ thuộc nào, nhiệm vụ tiếp theo là tìm bằng chứng, không phải tắt thử trên máy sản xuất.

### 6.2. Tạo danh sách quan sát chỉ đọc

Các lệnh sau giúp đặt câu hỏi, không tự đưa ra quyết định thay đổi:

~~~bash
date --iso-8601=seconds
cat /etc/os-release
uname -r
id
sudo -l
ps -eo pid,ppid,user,group,comm
systemctl list-units --type=service --state=running --no-pager
systemctl list-unit-files --type=service --no-pager
systemctl list-sockets --all --no-pager
systemctl list-timers --all --no-pager
sudo ss -lntup
sudo ss -lxnp
~~~

Không đưa mật khẩu hay token vào câu lệnh để “kiểm tra nhanh”. Đầu ra có thể chứa cấu trúc nội bộ; lưu trong nơi có quyền phù hợp và chỉ chia sẻ phần cần thiết.

`ps` ở ví dụ hiển thị tên lệnh thay vì toàn bộ tham số để giảm việc vô tình thu thập bí mật. Dù vậy, một ảnh chụp vẫn có thể bỏ sót job ngắn hoặc hoạt động xảy ra vào thời điểm khác.

`ss` hỗ trợ quan sát socket mạng và Unix socket. Địa chỉ lắng nghe, họ giao thức và tiến trình liên quan cần được đọc cùng nhau. [Tài liệu ss](https://manpages.debian.org/bookworm/iproute2/ss.8.en.html)

Một đầu ra `0.0.0.0:PORT` thường chỉ ra socket IPv4 gắn mọi địa chỉ cục bộ tương ứng; nó không tự chứng minh có thể đi từ Internet qua router, firewall và các lớp phía trước. Với IPv6 và cơ chế dual-stack, cần xem cấu hình thực tế, không suy diễn chỉ từ một dòng IPv4.

### 6.3. Xác định cơ chế kích hoạt và nguồn cấu hình

Với một unit đã biết, đọc cấu hình hiệu lực và thuộc tính liên quan:

~~~bash
systemctl cat report-worker.service
systemctl show report-worker.service \
  -p FragmentPath -p DropInPaths \
  -p User -p Group -p SupplementaryGroups \
  -p ExecStart -p MainPID -p ActiveState
~~~

`report-worker.service` là ví dụ; thay bằng unit được giao kiểm tra. Kiểm tra cả tệp gốc, drop-in và các thành phần kích hoạt phù hợp. Unit có thể được nạp từ nhiều đường dẫn và nhận phần cấu hình bổ sung. [Cấu trúc unit systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)

Không sửa tệp vendor trong `/usr/lib` theo thói quen. Nếu thực hiện thay đổi thật sau khi được giao, cần chọn phương pháp quản lý cấu hình đúng với hệ thống và bảo toàn khả năng cập nhật.

Phân biệt các thao tác:

| Thao tác khái niệm | Điều có thể thay đổi | Điều chưa được chứng minh |
|---|---|---|
| Dừng service | Trạng thái chạy hiện tại | Không còn cơ chế kích hoạt lại |
| Bỏ enable | Liên kết khởi động theo cấu hình tương ứng | Service không thể được khởi động bởi cách khác |
| Mask | Chặn khởi động unit theo cơ chế systemd tương ứng | Không ảnh hưởng phụ thuộc hoặc nhu cầu phục hồi |
| Gỡ gói | Nội dung gói và phụ thuộc theo kế hoạch gỡ | Đã xóa mọi dữ liệu hoặc mã ngoài gói |
| Chặn một đường mạng | Khả năng đi qua đường đã xét | Mọi đầu vào cục bộ hoặc đường mạng khác đã đóng |

Đừng chạy cả chuỗi này như một “công thức hardening”. Chọn hành động theo nhu cầu và kiểm tra phụ thuộc.

### 6.4. Kiểm kê phần mềm mà không gỡ theo phỏng đoán

Có thể xem gói hệ điều hành bằng:

~~~bash
dpkg-query -W -f='${binary:Package}\t${db:Status-Abbrev}\t${Version}\n'
~~~

Lệnh chỉ truy vấn cơ sở dữ liệu dpkg. Đọc trạng thái để phân biệt gói thực sự cài với trạng thái khác. Nó không bao quát mọi binary chép tay, môi trường ngôn ngữ, image container hay ứng dụng Snap. [Truy vấn dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html)

Nếu máy dùng Snap, có thể đọc thêm:

~~~bash
snap list
snap connections <tên-snap-đang-xét>
~~~

Thay chỗ giữ tên trước khi chạy. Mục tiêu là biết ứng dụng và kết nối giao diện thực tế, không mặc định mọi Snap có cùng kiểu cách ly. [Cách ly Snap](https://snapcraft.io/docs/explanation/security/snap-confinement/), [giao diện Snap](https://snapcraft.io/docs/explanation/interfaces/all-about-interfaces/).

Giảm phần mềm không cần thiết có thể giảm việc bảo trì và mã có thể được tiếp cận. Tuy nhiên, “có bản vá”, “đang được hỗ trợ”, “không cần chức năng” và “có lỗ hổng đã biết” là các câu hỏi riêng. Gói ít hơn không tự thay thế việc cập nhật phù hợp.

Không chạy remove, purge, autoremove hoặc đổi kênh Snap trong chuỗi kiểm kê này. Đó là thay đổi cần kế hoạch, kiểm tra phụ thuộc và phục hồi riêng.

### 6.5. Chọn thay đổi theo đường tác động

Thay vì xếp ưu tiên theo số lượng đối tượng, hãy xét một chuỗi cụ thể:

~~~text
Một nguồn có thể tiếp cận đầu vào
        |
        v
Thành phần xử lý có thể bị lỗi hoặc bị điều khiển
        |
        v
Danh tính có quyền trên tài nguyên
        |
        v
Hậu quả đối với dữ liệu, tính toàn vẹn hoặc khả dụng
~~~

Ví dụ, một cổng quản trị không cần thiết đang mở cho mạng rộng có thể cần thu hẹp trước một gói công cụ không chạy và chỉ người quản trị dùng trong phục hồi. Không có bảng điểm tổng quát nào thay thế dữ kiện này.

Một phương án tốt thường gồm:

1. Nêu đường tác động đang giảm.
2. Chỉ ra quyền hoặc điểm vào được giữ vì chức năng.
3. Giới hạn thay đổi vào thành phần có chủ sở hữu rõ.
4. Có phép thử chứng minh chức năng còn dùng được.
5. Có phép thử chứng minh một thao tác không cần thiết bị từ chối.
6. Có điều kiện hoàn tác theo quan sát.

## 7. Đánh giá sandbox của dịch vụ đúng cách

### 7.1. Chính sách mong muốn và trạng thái chạy

Một tệp cấu hình đã sửa chưa đồng nghĩa tiến trình đang chạy đã nhận thay đổi. Cần biết manager đã nạp cấu hình nào, dịch vụ đã được khởi động với cấu hình đó chưa và tiến trình đang xét có đúng là tiến trình hiện tại không.

Với một dịch vụ lab riêng, các lựa chọn có thể bao gồm danh tính riêng, nơi ghi riêng, không có capabilities, và giới hạn truy cập hệ thống tệp. Từng lựa chọn cần phù hợp công việc; không sao chép nguyên một unit “cứng nhất” sang cơ sở dữ liệu hay dịch vụ quản trị.

`ProtectSystem=strict` thay đổi góc nhìn khả năng ghi của dịch vụ, nhưng không biến toàn bộ host thành chỉ đọc. `PrivateTmp` cũng không mã hóa tệp tạm hoặc tự hạn chế dung lượng. Các ngoại lệ và hạn chế phải được đọc theo phiên bản cài đặt. [Môi trường thực thi systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

### 7.2. Điểm exposure dùng để gợi ý điều tra

Có thể đọc đánh giá bằng:

~~~bash
systemd-analyze security --no-pager report-worker.service
~~~

Đây là phân tích các cơ chế do systemd đánh giá. Điểm exposure không phải xác suất bị khai thác, không chứng minh mã ứng dụng không có lỗi và không bao quát mọi chính sách ở bên ngoài unit. [Cách diễn giải systemd-analyze security](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html)

Không so điểm giữa hai phiên bản công cụ như thể chúng dùng cùng tiêu chí tuyệt đối. Nếu so trước/sau, giữ cùng môi trường và đọc sự thay đổi của từng thuộc tính.

Một dịch vụ cần tác vụ quản trị thật có thể không phù hợp với nhiều giới hạn vốn hợp lý cho một worker đơn giản. Không làm hỏng chức năng để đạt điểm đẹp rồi gọi đó là đặc quyền tối thiểu.

## 8. Thực hành: một dịch vụ ít quyền do chính phòng lab sở hữu

### 8.1. Nhiệm vụ và phạm vi

Dịch vụ thử có tên `lab-minpriv.service`. Nhiệm vụ của nó rất nhỏ:

1. Kiểm tra thư mục runtime riêng có thể ghi.
2. Kiểm tra rằng phép kiểm tra truy cập không coi `/etc` là nơi có thể ghi.
3. Tạo tệp dấu mốc rỗng trong thư mục runtime riêng.
4. Giữ một tiến trình ngủ để người học đọc các thuộc tính đang chạy.

Dịch vụ không có chức năng mạng, không dùng dữ liệu thật và không cần sửa cấu hình hệ điều hành. Đây là một bài minh họa môi trường thực thi, không phải cấu hình mẫu áp dụng nguyên vẹn cho mọi ứng dụng.

Điều kiện:

- Máy ảo Ubuntu dành riêng cho thực hành, có snapshot và console truy cập được.
- systemd là system manager hoạt động của máy.
- Người học có quyền quản trị cần thiết để tạo và quản lý đúng unit lab.
- Không có thay đổi đồng thời vào systemd trong cửa sổ thực hành.
- Các công cụ `/usr/bin/test`, `/usr/bin/touch` và `/usr/bin/sleep` có sẵn.
- Tên unit, tên danh tính `lab-minpriv` và đường dẫn `/run/lab-minpriv` chưa thuộc tài nguyên khác.
- Không có drop-in hoặc chính sách chung làm thay đổi ý nghĩa unit mà chưa được giải thích.

Không thực hiện trên máy sản xuất hoặc dùng chung. Không đổi sudoers, tài khoản quản trị, SSH, firewall, Netplan hoặc profile AppArmor của hệ thống để phục vụ bài này.

Nếu môi trường không hỗ trợ các tùy chọn cần thiết, làm bài phân tích ở mục 9 thay vì bỏ từng giới hạn cho tới khi dịch vụ chạy.

### 8.2. Bước 1 — Xác minh chưa có tài nguyên trùng tên

Quan sát trên console:

~~~bash
date --iso-8601=seconds
cat /etc/os-release
systemctl --version
command -v systemctl systemd-analyze
ls -l /usr/bin/test /usr/bin/touch /usr/bin/sleep
systemctl show lab-minpriv.service -p LoadState -p FragmentPath -p DropInPaths
getent passwd lab-minpriv
getent group lab-minpriv
sudo ls -ld /run/lab-minpriv
sudo ls -ld /etc/systemd/system/lab-minpriv.service
~~~

Trước khi tạo, kết quả mong muốn là unit chưa được tìm thấy, không có danh tính đã cấp sẵn và các đường dẫn lab chưa tồn tại. Một số lệnh sẽ có mã thoát khác 0 vì đối tượng không tồn tại; đọc nguyên nhân chứ không coi mọi lỗi là cùng một tình huống.

Nếu unit đã tồn tại, kể cả masked, hoặc một đường dẫn là symlink, dừng phần tạo. Không “dọn sạch” tài nguyên ấy. Không đổi tên ngẫu nhiên rồi tiếp tục mà bỏ qua việc cập nhật phạm vi và điều kiện lab.

Với tài nguyên chưa tồn tại, không cần tạo tài khoản tĩnh bằng `adduser`. `DynamicUser` sẽ được dùng cho tuổi đời dịch vụ. Danh tính động không phải nơi để gắn dữ liệu lâu dài tùy tiện theo một UID số có thể tái sử dụng.

### 8.3. Bước 2 — Tạo nơi giữ bằng chứng

Trong Bash của người học:

~~~bash
LAB_EVIDENCE=$(mktemp -d /var/tmp/least-privilege-evidence.XXXXXX)
printf '%s\n' "$LAB_EVIDENCE"
ls -ld -- "$LAB_EVIDENCE"
~~~

Chỉ tiếp tục khi đó là thư mục mới, thuộc người học và có quyền truy cập phù hợp, thông thường `700`. Ghi lại đường dẫn, giữ biến trong terminal và không thay bằng một đường dẫn dùng chung.

Ghi baseline tối thiểu vào biên bản:

~~~text
UNIT_BEFORE=not-found
ACCOUNT_BEFORE=absent
GROUP_BEFORE=absent
RUNTIME_PATH_BEFORE=absent
SYSTEMD_VERSION=<giá trị đã quan sát>
LAB_OWNER=<người thực hành>
START_TIME=<thời điểm thực tế>
EVIDENCE_PATH=<thư mục vừa tạo>
MANAGEMENT_BASELINE=<console và đường quản trị đã kiểm tra>
~~~

Danh sách này là mẫu điền, không phải lời khẳng định máy đã đạt điều kiện. Nếu chưa biết một giá trị, chưa nên thực hiện bước ghi.

### 8.4. Bước 3 — Tạo duy nhất unit của lab

Lệnh sau dùng một shell đặc quyền cho thao tác tạo tệp cố định. `set -C` yêu cầu shell tránh ghi đè tệp đã tồn tại; không bỏ lỗi nếu có va chạm. Nội dung here-document được đặt trong dấu nháy để shell gọi không mở rộng nó.

~~~bash
sudo sh -c 'umask 022; set -C; cat > /etc/systemd/system/lab-minpriv.service' <<'UNIT'
[Unit]
Description=Disposable least privilege lab

[Service]
Type=simple
DynamicUser=yes
User=lab-minpriv
Group=lab-minpriv
RuntimeDirectory=lab-minpriv
RuntimeDirectoryMode=0700
UMask=0077
NoNewPrivileges=yes
CapabilityBoundingSet=
AmbientCapabilities=
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
RestrictAddressFamilies=AF_UNIX
ExecStartPre=/usr/bin/test -w /run/lab-minpriv
ExecStartPre=/usr/bin/test ! -w /etc
ExecStartPre=/usr/bin/touch /run/lab-minpriv/ready
ExecStart=/usr/bin/sleep 3600
RuntimeMaxSec=15min
Restart=no
UNIT
~~~

Kiểm tra mã thoát ngay. Nếu tạo thất bại, không tiếp tục với một tệp cũ hoặc chỉ được ghi một phần. Kiểm tra trên đúng đường dẫn và xử lý nguyên nhân.

Đọc lại và lưu dấu vết:

~~~bash
sudo stat -c '%A %a %U:%G %n' /etc/systemd/system/lab-minpriv.service
sudo cat /etc/systemd/system/lab-minpriv.service
sudo sha256sum /etc/systemd/system/lab-minpriv.service
~~~

Tệp cần do root quản lý, không cho chủ thể dịch vụ sửa. Lưu nội dung và checksum vào biên bản hoặc thư mục bằng chứng. Checksum giúp nhận ra tệp đã đổi sau đó; nó không chứng minh nội dung ban đầu đúng hoặc có nguồn đáng tin cậy.

Bảng mục đích của thiết kế:

| Thành phần | Điều muốn đạt |
|---|---|
| Danh tính động riêng | Tiến trình không cần chạy root hoặc dùng tài khoản cá nhân |
| Runtime directory riêng | Có một nơi ghi gắn với tuổi đời dịch vụ |
| Mode `0700` và umask `0077` | Thu hẹp quyền mặc định của tài nguyên lab |
| Không cấp capabilities | Nhiệm vụ này không có nhu cầu dùng chúng |
| Không nâng quyền qua exec | Chặn thêm đặc quyền theo cơ chế tương ứng |
| Hệ thống tệp được bảo vệ | Giảm khả năng ghi bên ngoài vùng cần thiết |
| Home được bảo vệ | Nhiệm vụ không cần dữ liệu cá nhân |
| Tệp tạm riêng | Giảm việc chia sẻ không cần thiết qua vùng tạm |
| Chỉ AF_UNIX cho socket mới theo cơ chế hỗ trợ | Không có nhu cầu tạo socket IP trong nhiệm vụ này |

Các lựa chọn phụ thuộc hỗ trợ kernel và phiên bản systemd. Một số giá trị còn có quan hệ ngầm với `DynamicUser`; việc ghi rõ trong lab giúp người học nhìn thấy ý định. Đọc `man systemd.exec` của máy để kiểm chứng, không suy ra toàn bộ tác dụng chỉ từ tên tùy chọn.

Unit không có phần `[Install]` và bài không dùng `enable`. Chỉ khởi động theo yêu cầu trong cửa sổ học. `RuntimeMaxSec` giới hạn thời gian chạy tối đa; khi chạm hạn, systemd có thể kết thúc dịch vụ và ghi trạng thái lỗi tương ứng. Không cần chờ đủ 15 phút để kiểm tra. [Thời gian và quá trình chạy service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

### 8.5. Bước 4 — Kiểm tra cú pháp và cấu hình được nạp

~~~bash
sudo systemd-analyze verify /etc/systemd/system/lab-minpriv.service
~~~

Đọc cả thông báo, không chỉ mã thoát. Nếu có khóa không nhận diện, lệnh thực thi không tồn tại hoặc cảnh báo có thể làm thay đổi chính sách, chưa khởi động.

Không tự bỏ `NoNewPrivileges`, `ProtectSystem` hoặc chuyển `User=root` để làm cho lệnh thành công. Xác định sự khác nhau của môi trường trước. Phần thực hành chấp nhận dừng có bằng chứng khi môi trường không phù hợp.

Sau khi kiểm tra đạt yêu cầu:

~~~bash
sudo systemctl daemon-reload
systemctl cat lab-minpriv.service
systemctl show lab-minpriv.service \
  -p LoadState -p FragmentPath -p DropInPaths \
  -p User -p Group -p DynamicUser \
  -p NoNewPrivileges -p ProtectSystem -p ProtectHome \
  -p PrivateTmp -p RestrictAddressFamilies \
  -p CapabilityBoundingSet -p AmbientCapabilities
~~~

Xác nhận đúng tệp vừa tạo và không có drop-in ngoài dự kiến. Nếu có cấu hình bổ sung chung, phải đọc và giải thích tác động trước khi chạy.

`daemon-reload` nạp lại cấu hình manager; nó không phải cùng thao tác với bảo ứng dụng reload cấu hình nghiệp vụ và không tự khởi động lại tất cả ứng dụng. [Các thao tác systemctl](https://man7.org/linux/man-pages/man1/systemctl.1.html)

### 8.6. Bước 5 — Khởi động một lần và quan sát

~~~bash
date --iso-8601=seconds
sudo systemctl start lab-minpriv.service
systemctl status lab-minpriv.service --no-pager
sudo journalctl -u lab-minpriv.service -b \
  --since "-5 min" --no-pager
~~~

Nếu khởi động lỗi, đọc nguyên nhân ở đây rồi dừng. Không lặp vô hạn, không tắt các cơ chế bảo vệ của host và không thêm quyền chỉ vì dịch vụ chưa chạy.

Các lệnh `ExecStartPre` không có tiền tố bỏ qua lỗi. Vì vậy nếu một phép kiểm tra trước thất bại, dịch vụ không đạt điều kiện để chạy bước chính theo chuỗi này. Xem trạng thái thực tế từng bước trước khi kết luận.

Phân biệt ý nghĩa các phép thử:

| Phép thử | Điều trực tiếp được kiểm tra |
|---|---|
| `test -w /run/lab-minpriv` | Phép kiểm tra quyền báo vùng runtime có thể ghi |
| `test ! -w /etc` | Phép kiểm tra quyền không báo `/etc` có thể ghi trong ngữ cảnh đó |
| `touch /run/lab-minpriv/ready` | Thực sự tạo/cập nhật dấu mốc riêng, không có dữ liệu thật |
| Tiến trình `sleep` chạy | Các bước trước hoàn tất và tiến trình chính tồn tại tại thời điểm đọc |

`test` trả trạng thái theo biểu thức và tùy chọn truy cập được dùng. Phép kiểm tra không ghi `/etc` không phải một lần thử sửa tệp hệ thống, và cũng không phân lập được lớp nào đã từ chối. [Cú pháp test](https://manpages.debian.org/bookworm/coreutils/test.1.en.html)

Bài chủ ý không viết vào `/etc` để tạo một lỗi phủ định. Với dịch vụ thật, cần thiết kế các phép thử tài nguyên riêng, có dữ kiện cụ thể và tác động chấp nhận được; không thử xóa hoặc sửa dữ liệu nhạy cảm để chứng minh ranh giới.

### 8.7. Bước 6 — Đọc danh tính và quyền của tiến trình đang chạy

Trong Bash:

~~~bash
LAB_PID=$(systemctl show lab-minpriv.service -p MainPID --value)
printf 'MainPID=%s\n' "$LAB_PID"
~~~

Chỉ tiếp tục khi giá trị là số nguyên dương khác `0` và dịch vụ vẫn active. Nếu đã hết thời gian hoặc dừng, lấy lại trạng thái; không đưa chuỗi rỗng vào đường dẫn `/proc` và không tái sử dụng PID cũ sau một lần restart.

~~~bash
ps -p "$LAB_PID" -o pid,ppid,user,group,comm
sudo cat "/proc/$LAB_PID/status"
systemctl show lab-minpriv.service -p MainPID -p ActiveState -p SubState
~~~

Xác nhận PID trước/sau vẫn thuộc cùng dịch vụ. Nếu tiến trình đã đổi trong lúc đọc, loại ảnh chụp không còn cùng đối tượng và ghi nhận sự thay đổi, thay vì ghép dữ kiện của hai tiến trình.

Trong `/proc/PID/status`, tập trung vào:

- `Uid`, `Gid` và `Groups` để nhận diện danh tính.
- `CapEff` để xem capability hiệu lực.
- `CapBnd` và `CapAmb` để đối chiếu giới hạn đã thiết kế.
- `NoNewPrivs` để đối chiếu thuộc tính không nâng quyền qua exec.
- `Umask` nếu kernel cung cấp trường này.

Các trường capability biểu diễn bằng mask hexadecimal, không phải số lượng quyền tính theo thập phân. [Thông tin trong proc_pid_status](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)

Với lab đáp ứng đúng điều kiện, kỳ vọng UID hiệu lực khác `0`, `NoNewPrivs: 1` và các tập capability đã bỏ không chứa bit quyền. Đây là kỳ vọng phải đối chiếu với đầu ra thật, không chép vào báo cáo như kết quả đã quan sát.

Đọc dấu mốc và vùng runtime:

~~~bash
sudo stat -c '%A %a %U:%G %n' /run/lab-minpriv
sudo stat -c '%A %a %U:%G %n' /run/lab-minpriv/ready
~~~

Mode mong đợi của thư mục là `700`; tệp dấu mốc mới thường là `600` theo cách tạo và umask này. Cách hiện owner trên host có thể chịu ảnh hưởng của UID động hoặc cơ chế ánh xạ mount ở phiên bản mới; không thay owner chỉ để làm đầu ra hiển thị một tên mong muốn.

Không dùng `sudo -u lab-minpriv` mở shell rồi xem đó là cùng sandbox. Một tiến trình tạo bên ngoài unit không tự có các namespace và giới hạn của unit. Phép kiểm tra quan trọng là hành động trong chính dịch vụ và thuộc tính của đúng PID.

### 8.8. Bước 7 — Đối chiếu công cụ đánh giá với nhiệm vụ

~~~bash
systemd-analyze security --no-pager lab-minpriv.service
~~~

Ghi lại phiên bản công cụ, phần cấu hình được đọc và các mục liên quan. Không cần đạt một điểm exposure cố định để qua bài, vì tiêu chí và trọng số có thể thay đổi.

Bản báo cáo lab nên có dạng:

~~~text
Nhiệm vụ: tạo dấu mốc runtime rồi giữ tiến trình quan sát.
Chủ thể chạy thực tế: <UID/GID đã đọc>.
Vùng ghi đã thử thành công: /run/lab-minpriv/ready.
Phép kiểm tra quyền phủ định: <kết quả ExecStartPre đối với /etc>.
NoNewPrivs và capability: <giá trị đã đọc của đúng PID>.
Cấu hình nạp: <FragmentPath và DropInPaths>.
Giới hạn bằng chứng: chưa thử mọi API, IPC, syscall hoặc dữ liệu đầu vào.
~~~

Không viết “đã chứng minh không thể truy cập mạng” chỉ vì `sleep` không mở cổng. Bạn mới có cấu hình giới hạn họ địa chỉ và hành vi của chương trình thử; chưa có phép thử phủ định tạo socket IP trong bài.

Cũng không viết “mọi thư mục ngoài runtime đều không thể ghi”. Ví dụ, vùng tạm riêng có thể vẫn ghi được theo cấu hình. Kết luận phải gắn với từng thuộc tính và phép thử cụ thể.

### 8.9. Bước 8 — Gỡ đúng tài nguyên do lab tạo

Trước khi gỡ, lưu bằng chứng cần giữ và so checksum/nội dung với bản vừa tạo. Nếu tệp bị người khác thay đổi, dừng và xác định quyền sở hữu mới; không xóa bằng tên cho tiện.

Dừng đúng dịch vụ:

~~~bash
sudo systemctl stop lab-minpriv.service
systemctl show lab-minpriv.service \
  -p ActiveState -p SubState -p MainPID
sudo ls -ld /run/lab-minpriv
~~~

Kỳ vọng tiến trình lab đã dừng và runtime directory được systemd thu hồi theo cấu hình. Nếu thư mục còn tồn tại, không `rm -rf` để che khác biệt. Kiểm tra nguyên nhân và tài nguyên đang sử dụng.

Nếu dịch vụ có trạng thái failed do trước đó đã chạm giới hạn hoặc có lần start lỗi, giữ thông báo cần thiết rồi chỉ làm sạch trạng thái lỗi của riêng unit:

~~~bash
sudo systemctl reset-failed lab-minpriv.service
~~~

Điều này không thay thế việc giải thích lỗi và không xóa các bản ghi journal đã có.

Sau khi xác minh tệp là regular file do lab tạo, nội dung không đổi và không còn tiến trình dùng unit, xóa đúng một tệp:

~~~bash
sudo rm -- /etc/systemd/system/lab-minpriv.service
sudo systemctl daemon-reload
~~~

Không dùng wildcard, không xóa thư mục systemd, không chạy `revert` trên unit khác. Bài không tạo drop-in hay liên kết enable nên không có tài nguyên loại đó để tự suy đoán rồi xóa.

Đọc lại:

~~~bash
systemctl show lab-minpriv.service -p LoadState -p MainPID
sudo ls -ld /etc/systemd/system/lab-minpriv.service
sudo ls -ld /run/lab-minpriv
~~~

Kết thúc khi unit không còn nguồn cấu hình lab, không còn tiến trình lab và đường quản trị đạt baseline. Giữ thư mục bằng chứng theo quy định phòng học. Không xóa nhật ký để làm máy “giống trước”.

Bài dùng tài khoản động nên không có bước `deluser` cho một tài khoản tĩnh. Không xóa tài khoản có tên giống ví dụ nếu danh tính đó xuất hiện từ một nguồn khác.

## 9. Tình huống phân tích độc lập

Các ca dưới đây là dữ liệu giả định để học. Không suy ra chúng đang tồn tại trên máy người học và không cộng các ca thành một sự cố chung.

### 9.1. Ca A — Worker không-root nhưng có quyền gián tiếp

Một hệ thống xử lý báo cáo có các dữ kiện:

| Mã | Dữ kiện được cung cấp |
|---|---|
| A1 | Worker chạy bằng tài khoản `report-worker`, không phải UID 0 |
| A2 | Worker chỉ cần đọc `/srv/report-input` và ghi `/var/lib/report-worker/output` |
| A3 | Tài khoản worker có quyền ghi `/opt/report-worker`, nơi chứa mã chạy ở lần khởi động sau |
| A4 | Worker được truy cập socket của Docker daemon đang chạy root, không có lớp ủy quyền thu hẹp được chứng minh |
| A5 | Người vận hành có quyền khởi động lại worker |
| A6 | Chưa có dữ liệu về profile AppArmor, capabilities, khóa ứng dụng hoặc chính sách mạng của worker |

Một báo cáo ban đầu viết: “Worker không phải root nên không thể thay đổi host; chỉ cần thêm firewall là đủ”.

Nhiệm vụ là đánh giá kết luận và chỉ ra dữ kiện nào cần xử lý hoặc thu thập. Không yêu cầu thử khai thác Docker hoặc thực thi mã.

### 9.2. Ca B — Nhầm dừng với loại bỏ điểm vào

Một dịch vụ hỗ trợ cũ có các quan sát:

| Thời điểm | Quan sát |
|---|---|
| 09:00 | `legacy-helper.service` đang chạy; một socket của chức năng này đang nghe trên mọi địa chỉ IPv4 |
| 09:05 | Người vận hành dừng riêng service |
| 09:06 | Service inactive; `legacy-helper.socket` vẫn active và socket lắng nghe vẫn xuất hiện |
| 09:08 | Chưa có phép kiểm tra từ máy khách, chưa đánh giá IPv6 và chưa có quyết định về việc bỏ chức năng |

Một người đề xuất ghi: “Đã xóa bề mặt tấn công của legacy-helper”. Đề không cung cấp bằng chứng cho kết luận này.

### 9.3. Ca C — Bộ quyền đọc và bộ quyền ghi

Một ứng dụng cần đọc cấu hình và ghi kết quả. Thiết kế dự kiến:

| Tài nguyên | Quyền cần của ứng dụng |
|---|---|
| `/etc/example-app/settings.conf` | Đọc |
| `/opt/example-app` | Đọc và thực thi theo nhu cầu, không sửa |
| `/var/lib/example-app/results` | Tạo và sửa dữ liệu thuộc ứng dụng |
| `/home/admin` | Không có nhu cầu |
| Socket quản trị host | Không có nhu cầu |

Sau khi thu hẹp quyền, ứng dụng khởi động được nhưng một đường xử lý ghi kết quả thất bại. Lỗi cho biết nó đang ghi vào `/opt/example-app/tmp`, khác với thiết kế.

Nhiệm vụ là đề xuất cách điều tra và sửa theo nhu cầu thật. Không có yêu cầu cấp quyền ghi toàn bộ `/opt`.

### 9.4. Ca D — Một chỉ số kiểm kê không phải điểm rủi ro

Trước thay đổi có 10 mục trong một danh sách điểm vào do nhóm tự kiểm kê; sau thay đổi còn 6 mục, trong cùng phạm vi và cùng cách đếm.

Trong sáu mục còn lại có một giao diện quản trị với quyền rộng; đề chưa cho biết nó có thể tiếp cận từ đâu, có xác thực gì hay phục vụ chức năng nào.

Các số 10 và 6 chỉ mô tả số mục kiểm kê. Chúng không mang trọng số rủi ro và không đại diện cho toàn bộ hệ thống.

## 10. Bài tập tự làm

Làm các câu hỏi trước khi đọc mục 11. Với dữ kiện chưa biết, viết rõ điều cần xác minh thay vì điền một cấu hình “thường là như vậy”.

### Bài 1 — Viết một nhu cầu quyền

Một job lấy dữ liệu đã tổng hợp để xuất báo cáo PDF. Nó không quản lý người dùng và không triển khai mã. Viết nhu cầu bằng năm thành phần: chủ thể, tài nguyên, thao tác, phạm vi, thời gian.

### Bài 2 — Tài khoản khác nhau có đủ không?

Ba dịch vụ dùng ba tài khoản khác nhau, nhưng đều có quyền ghi toàn bộ thư mục mã và dữ liệu của cả ba. Đã đạt mục tiêu tách quyền chưa? Nêu một thay đổi thiết kế và một cách kiểm tra.

### Bài 3 — Phân biệt điểm vào và hậu quả

Một API không cần thiết đã bị gỡ, còn worker vẫn chạy root. Thay đổi này giảm loại vấn đề nào? Điều gì chưa được xử lý nếu worker nhận tệp từ một hàng đợi?

### Bài 4 — Đánh giá ca A

Chỉ ra hai quyền hoặc khả năng trong ca A làm kết luận “không-root nên không thể tác động host” thiếu cơ sở. Có được giả định AppArmor đã xử lý chúng không?

### Bài 5 — Quyền khởi động lại

Một người chỉ được phép restart một service root, nhưng cũng sửa được script mà service thực thi. Hãy vẽ hoặc mô tả chuỗi quyền gián tiếp. Vì sao tên thao tác “restart” chưa đủ để gọi quyền này là hẹp?

### Bài 6 — Quan sát quyền tệp

Ứng dụng không đọc được một tệp có mode `644`. Nêu ít nhất bốn nhóm dữ kiện cần kiểm tra trước khi đổi mode. Không dùng `chmod 777` như một bước chẩn đoán.

### Bài 7 — Gói, tiến trình và socket

Giải thích vì sao mỗi kết luận sau chưa đủ:

1. “Gói đang cài nên chắc đang có cổng mở.”
2. “Service inactive nên chức năng không thể bị gọi.”
3. “Không thấy TCP listener nên không còn đầu vào.”

### Bài 8 — Phân tích ca B

Kết luận nào hiện được dữ liệu hỗ trợ? Cần kiểm tra điều gì trước khi đề xuất bỏ hẳn chức năng? Vì sao không tự mask cả service và socket ngay?

### Bài 9 — Loopback và Unix socket

Một API quản trị chỉ nghe loopback và một socket quản trị cục bộ cho phép một nhóm truy cập. Có thể kết luận mọi ứng dụng trên host đều không tiếp cận được không? Nêu những quyền và đường gọi cần xem.

### Bài 10 — Khả năng và giới hạn của NoNewPrivileges

Tùy chọn này có tự biến một tiến trình root thành non-root không? Có tự thu hồi quyền ghi vào thư mục đầu ra đã được cấp không? Nó trực tiếp giải quyết cơ chế nào?

### Bài 11 — Hiểu bài lab

Vì sao lab dùng tài khoản động, runtime directory riêng và không enable unit? Nêu một điều không nên làm với UID động.

### Bài 12 — Chính sách nạp và tiến trình hiện có

Bạn sửa một tệp unit rồi chạy `systemctl cat` thấy nội dung mới. Đã chứng minh tiến trình cũ dùng chính sách mới chưa? Cần phân biệt những bước nào?

### Bài 13 — Kiểm tra phủ định đúng cách

Trong lab, `test ! -w /etc` thành công. Có chứng minh riêng `ProtectSystem` là lớp duy nhất tạo kết quả đó không? Có chứng minh mọi ghi ngoài runtime đều bị chặn không?

### Bài 14 — Tiến trình tạo bên ngoài unit

Một người dùng `sudo -u lab-minpriv` để mở chương trình rồi đọc kết quả, gọi đó là kiểm tra sandbox của unit. Điều gì còn thiếu? Cần quan sát đối tượng nào để có kết luận phù hợp?

### Bài 15 — Xử lý lỗi trong ca C

Hãy đề xuất trình tự điều tra và một hướng sửa phù hợp thiết kế. Nêu phép thử chức năng sau sửa và một điều cần tiếp tục bị từ chối.

### Bài 16 — Diễn giải điểm exposure

Hai dịch vụ có điểm exposure khác nhau trong `systemd-analyze security`. Có thể kết luận dịch vụ điểm thấp chắc chắn không có lỗ hổng và dịch vụ điểm cao chắc chắn bị khai thác không? Vì sao?

### Bài 17 — Tính và giới hạn chỉ số trong ca D

Tính số mục giảm và tỷ lệ giảm theo danh sách đã cho. Có thể nói rủi ro hệ thống giảm đúng tỷ lệ đó không? Cần bổ sung điều gì về giao diện quản trị còn lại?

### Bài 18 — Hoàn tác có trách nhiệm

Trước khi gỡ unit lab, checksum khác bản đã lưu. Bạn nên làm gì? Nếu runtime directory còn sau khi stop, có nên dùng `rm -rf` để hoàn tất cho nhanh không?

### Bài 19 — Thiết kế kiểm tra trước/sau

Một dịch vụ thật cần đọc cấu hình và ghi đúng một thư mục dữ liệu. Đề xuất bốn tiêu chí kiểm tra sau thay đổi quyền: hai tiêu chí về chức năng và hai tiêu chí về ranh giới. Nêu dữ liệu nào không nên dùng để thử phá.

### Bài 20 — Viết báo cáo ngắn

Viết bốn đến sáu câu cho một lần đánh giá quyền dịch vụ. Báo cáo phải có nhiệm vụ, danh tính thực tế, tài nguyên được phép, một quyền chưa cần thiết, bằng chứng và giới hạn. Không dùng kết luận chung “máy đã an toàn”.

## 11. Hướng dẫn đối chiếu đáp án

### Đáp án 1 — Gắn quyền với đúng công việc

Một cách viết:

~~~text
Chủ thể: tiến trình job xuất báo cáo, dùng danh tính dịch vụ riêng.
Tài nguyên: đầu vào tổng hợp đã được giao và thư mục đầu ra của job.
Thao tác: đọc đầu vào, tạo báo cáo đầu ra, ghi thông báo vận hành cần thiết.
Phạm vi: bộ dữ liệu và môi trường được giao; không sửa mã hoặc quản lý host.
Thời gian: trong thời gian job thực hiện nhiệm vụ, không cấp quyền quản trị thường trực.
~~~

Cần bổ sung đường dẫn hoặc tài nguyên cụ thể khi chuyển thành cấu hình thật. Nếu job cần font, thư viện hoặc tệp tạm, liệt kê những nhu cầu đó thay vì giả định chỉ có hai tệp duy nhất.

### Đáp án 2 — Tách tên chưa tách khả năng

Chưa đạt mục tiêu vì mỗi tiến trình vẫn có khả năng sửa tài nguyên của dịch vụ khác. Cần giới hạn vùng ghi và quyền trên mã theo nhiệm vụ từng dịch vụ; giữ mã triển khai ngoài quyền ghi của tiến trình nếu nhiệm vụ không cần sửa mã.

Kiểm tra bằng danh tính hiệu lực, nhóm/ACL trên đường dẫn và các phép thử trên tài nguyên lab đại diện. Chỉ so sánh ba tên tài khoản không chứng minh ranh giới truy cập.

### Đáp án 3 — Giảm điểm vào chưa giảm mọi hậu quả

Gỡ API không cần thiết giảm một điểm tiếp cận. Worker root vẫn cần được đánh giá về quyền và các đầu vào còn lại.

Tệp từ hàng đợi vẫn có thể kích hoạt bộ phân tích hoặc đường xử lý lỗi. Cần biết ai ghi được hàng đợi, dữ liệu được kiểm tra thế nào và tiến trình có thể tác động tới tài nguyên nào. Không có cổng API không đồng nghĩa không còn bề mặt đầu vào.

### Đáp án 4 — Mã tự sửa và quyền điều khiển daemon

A3 cho phép thay đổi mã được dùng sau đó, tạo khả năng duy trì thay đổi hoặc ảnh hưởng chức năng. A4 là quyền gián tiếp tới daemon root, cần đánh giá theo cấu hình và cơ chế ủy quyền thật.

A6 nói rõ chưa có dữ liệu về AppArmor và các lớp khác. Không được tự điền rằng profile đang enforce và đã cấm mọi đường liên quan. Firewall cũng không tự giải quyết quyền ghi mã hoặc quyền gọi socket cục bộ.

### Đáp án 5 — Chuỗi thực thi mới là phạm vi quyền

Có thể mô tả:

~~~text
Người vận hành sửa script
        |
        v
Service root được restart
        |
        v
Service chạy nội dung script đã sửa bằng quyền của nó
~~~

Quyền khởi động lại phải được đánh giá cùng khả năng sửa chương trình và đầu vào. Một tên lệnh được phép không bảo đảm tác động chỉ nằm trong tên đó.

Thiết kế hẹp cần bảo vệ tệp thực thi và cấu hình có thể thay đổi mã, giới hạn tham số và kiểm tra cơ chế ủy quyền thực tế. Không yêu cầu dựng một phương án khai thác để chứng minh chuỗi thiết kế này.

### Đáp án 6 — Mode tệp cuối chưa đủ

Có thể cần kiểm tra:

- Tiến trình nào, UID/GID và nhóm bổ sung nào thực hiện thao tác.
- Quyền tìm kiếm trên từng thư mục cha và đích liên kết.
- ACL, mask và quyền hiệu lực.
- Đường dẫn ứng dụng thực sự dùng, namespace/mount và tính chỉ đọc của tài nguyên.
- Chính sách bắt buộc như profile áp dụng, cùng lỗi và log tương ứng.
- Tệp có tồn tại, đúng loại và đúng phiên bản tại thời điểm truy cập không.

Không phải mọi mục đều là nguyên nhân; chúng là các giả thuyết cần đối chiếu. Đổi thành `777` làm mất ranh giới mà chưa chỉ ra nguyên nhân.

### Đáp án 7 — Ba kết luận đều gộp trạng thái khác nhau

1. Cài gói không đồng nghĩa chạy tiến trình hoặc mở cổng.
2. Service inactive chưa loại bỏ socket activation, timer hoặc tác nhân khởi động khác.
3. Không có TCP listener chưa loại trừ UDP, Unix socket, tệp nhập, job và các đầu vào khác.

Câu trả lời tốt nêu được một phép quan sát bổ sung cho từng nhận định, đồng thời giữ phạm vi thời gian của ảnh chụp.

### Đáp án 8 — Chỉ mới dừng tiến trình service

Dữ liệu hỗ trợ rằng service đã inactive tại 09:06, còn socket vẫn active và lắng nghe. Chưa có căn cứ nói điểm vào đã bị xóa.

Cần xác định chủ sở hữu, nhu cầu chức năng, đường kích hoạt, phụ thuộc, phạm vi mạng IPv4/IPv6, phép kiểm tra từ client và kế hoạch phục hồi. Mask có thể ảnh hưởng ứng dụng phụ thuộc; đó là thay đổi cần đánh giá, không phải bước quan sát vô hại.

### Đáp án 9 — Phải xét chủ thể cục bộ và cơ chế ủy quyền

Không thể kết luận mọi ứng dụng đều không tiếp cận. Cần xem quyền socket, thành viên nhóm, chính sách của API, chuyển tiếp/proxy và khả năng của tiến trình cục bộ.

Loopback thu hẹp phạm vi mạng trực tiếp theo cấu hình, nhưng không tự ngăn một tiến trình đã ở host gọi API. Socket cục bộ cần được xem như một đường cấp khả năng thực hiện thao tác.

### Đáp án 10 — Ngăn thêm quyền qua exec, không tự bỏ quyền hiện có

Không tự chuyển root thành non-root và không tự thu hồi quyền ghi đã có. Cần cấu hình danh tính và quyền tài nguyên riêng.

Cơ chế trực tiếp là hạn chế việc nhận thêm đặc quyền qua `execve` theo ngữ nghĩa tương ứng. Nó là một lớp trong thiết kế, không là mô tả đầy đủ mọi việc tiến trình có thể làm.

### Đáp án 11 — Phù hợp tuổi đời và nhiệm vụ nhỏ

Danh tính động tránh tạo một tài khoản tĩnh cho bài thử ngắn. Runtime directory cung cấp nơi ghi riêng gắn với vòng đời dịch vụ. Không enable giúp bài chỉ dùng khởi động có chủ đích trong cửa sổ thực hành, thay vì thêm nhu cầu tự chạy lúc boot.

Không gắn dữ liệu lâu dài tùy ý vào một UID số động rồi giả định UID ấy mãi thuộc cùng dịch vụ. Khi có nhu cầu lưu trạng thái thật, dùng thiết kế quản lý danh tính và thư mục được hỗ trợ, có chủ sở hữu và vòng đời rõ.

### Đáp án 12 — Tệp trên đĩa, cấu hình manager và tiến trình là ba đối tượng

`systemctl cat` giúp đọc tệp nguồn hiện trên đĩa; nó chưa chứng minh manager hoặc tiến trình cũ đã dùng thay đổi. Cần xác định việc nạp cấu hình và cách áp dụng vào lần chạy phù hợp của dịch vụ.

Với dịch vụ thật, restart hay reload phải theo hướng dẫn của ứng dụng và kế hoạch ảnh hưởng. Không restart đại trà để làm các lớp “đồng bộ” khi chưa biết tác động.

### Đáp án 13 — Kết quả có phạm vi hẹp

Không chứng minh riêng ProtectSystem, vì UID, DAC và các cơ chế khác có thể cùng ảnh hưởng phép kiểm tra. Nó cũng không chứng minh mọi đường ghi bên ngoài runtime đều bị chặn.

Lab có vùng tạm riêng và các ngữ nghĩa cụ thể của hệ thống tệp. Báo cáo nên nói phép kiểm tra quyền đối với `/etc` cho kết quả phủ định trong ngữ cảnh dịch vụ, rồi tách việc đọc chính sách khỏi phép thử hành vi.

### Đáp án 14 — Cùng tên người dùng chưa cùng môi trường thực thi

Tiến trình bên ngoài unit không tự kế thừa namespace, giới hạn capabilities, seccomp hoặc các lựa chọn khác của unit. Nó có thể cho kết quả khác mà không chứng minh unit lỗi.

Cần quan sát đúng tiến trình do unit tạo và hành động thực hiện trong môi trường của unit. Kiểm tra PID, trạng thái, cấu hình đã nạp và thời điểm để tránh nhầm tiến trình cũ hoặc PID đã tái sử dụng.

### Đáp án 15 — Sửa đường dữ liệu theo nhu cầu thật

Đọc lỗi chính xác, xác định đường dẫn đang dùng, danh tính tiến trình, quyền đường dẫn và cấu hình chọn thư mục tạm/kết quả. Xác minh đó là dữ liệu ghi hợp lệ hay hành vi không cần thiết.

Nếu thiết kế yêu cầu ghi trong vùng dữ liệu riêng, hướng sửa phù hợp là cấu hình hoặc điều chỉnh ứng dụng dùng vùng đó, sau khi kiểm tra các yêu cầu như dung lượng và tuổi đời. Không cấp ghi toàn `/opt` chỉ để đường cũ hoạt động.

Sau sửa, thử đường tạo kết quả và đọc lại kết quả hợp lệ. Đồng thời giữ việc tiến trình không sửa được mã; chỉ dùng tài nguyên thử đại diện, không thử phá mã sản xuất.

### Đáp án 16 — Công cụ chỉ đo một tập thuộc tính

Không thể suy ra hai kết luận tuyệt đối. Điểm là cách công cụ tổng hợp một số tính năng bảo vệ của systemd; nó không là kết quả đánh giá toàn bộ mã, nghiệp vụ, IPC và đường truy cập bên ngoài.

Cần đọc các mục cụ thể, nhu cầu dịch vụ, phiên bản công cụ và bằng chứng khác. Một quyền cần thiết cho nhiệm vụ có thể làm điểm khác một worker đơn giản mà không tự chứng minh hệ thống đang bị khai thác.

### Đáp án 17 — Giảm bốn mục, không phải giảm rủi ro đúng 40%

~~~text
Số mục giảm = 10 - 6 = 4
Tỷ lệ giảm theo danh sách = 4 / 10 × 100% = 40%
~~~

Con số chỉ đúng cho cách kiểm kê đã nêu. Không có trọng số hậu quả, khả năng tiếp cận và cơ chế bảo vệ nên không thể chuyển thành “rủi ro giảm 40%”.

Cần biết giao diện quản trị còn lại làm được gì, ai tiếp cận, xác thực/ủy quyền ra sao, có nhu cầu hoạt động không và ảnh hưởng nếu bị điều khiển. Một điểm vào mạnh có thể quan trọng hơn nhiều mục ít tác động khác.

### Đáp án 18 — Khác biệt là dữ kiện cần giữ

Nếu checksum khác, đọc và xác định ai đã thay đổi; không xóa tài nguyên khi quyền sở hữu không còn rõ. Checksum không tự cho biết thay đổi tốt hay xấu.

Nếu runtime directory còn sau stop, xác minh trạng thái unit, tài nguyên đang dùng và chính sách hiệu lực. Không dùng xóa đệ quy để che kết quả khác kỳ vọng. Hoàn tác phải chứng minh đúng phần của mình đã được thu hồi, không chỉ làm lệnh cuối trả thành công.

### Đáp án 19 — Kiểm tra chức năng và ranh giới

Hai tiêu chí chức năng có thể là: ứng dụng đọc được cấu hình đúng phiên bản và tạo/đọc lại được kết quả trong thư mục được giao.

Hai tiêu chí ranh giới có thể là: tiến trình không sửa được bản mã thử chỉ đọc tương ứng thiết kế và không tiếp cận được tài nguyên quản trị mẫu không thuộc nhiệm vụ. Các phép thử cần thực hiện trong đúng ngữ cảnh tiến trình và trên tài nguyên lab có kiểm soát.

Không dùng khóa cá nhân, cơ sở dữ liệu sản xuất, tệp cấu hình hệ thống thật hoặc lệnh phá dữ liệu để tạo một bằng chứng “đã bị chặn”. Chọn cách kiểm tra có tác động chấp nhận được và nêu giới hạn khi chỉ dùng phép kiểm tra quyền thay vì thao tác thực.

### Đáp án 20 — Báo cáo mẫu có phạm vi

“Dịch vụ được giao đọc đầu vào tổng hợp và tạo báo cáo trong thư mục dữ liệu riêng. Ảnh chụp tiến trình lúc 14:00 cho thấy UID hiệu lực khác 0; cấu hình và phép thử xác nhận đường ghi đầu ra hoạt động trong cửa sổ kiểm tra. Tài khoản dịch vụ vẫn có quyền ghi thư mục mã, trong khi nhiệm vụ được cung cấp không cần quyền đó. Nhóm đề xuất tách quyền triển khai khỏi quyền chạy và kiểm tra lại chức năng tạo báo cáo sau thay đổi. Chưa có dữ liệu về mọi đường IPC, khóa ứng dụng hoặc profile bắt buộc nên báo cáo chưa bao quát các đường ấy.”

Mẫu này phân biệt thiết kế, quan sát và đề xuất. Không biến một UID khác 0 hoặc một điểm đánh giá thành kết luận toàn máy đã an toàn.

## 12. Duy trì nguyên tắc sau lần cấu hình đầu tiên

Quyền có thể rộng dần khi thêm tính năng, xử lý sự cố hoặc chuyển người phụ trách. Mỗi ngoại lệ cần có lý do, chủ sở hữu, phạm vi và thời điểm đánh giá lại. Nếu không có dữ liệu về nhu cầu, đừng để quyền tạm thời trở thành cấu hình lâu dài chỉ vì nó vẫn đang hoạt động.

Sau cập nhật gói, thay đổi unit, nâng cấp Ubuntu hoặc đổi cách triển khai, cần kiểm tra lại những giả định liên quan: đường dẫn mã, danh tính, thư mục ghi, các lựa chọn được hỗ trợ và cơ chế kích hoạt. Không giữ nguyên kết luận cũ khi môi trường đã thay đổi.

Những câu hỏi nên dùng khi bàn giao một dịch vụ:

- Công việc tối thiểu của tiến trình là gì?
- Những đầu vào nào đi qua ranh giới tin cậy?
- Tiến trình có thể đọc, ghi hoặc điều khiển tài nguyên nào?
- Ai sửa được mã, unit và cấu hình có ảnh hưởng tới lần chạy tiếp theo?
- Có quyền gián tiếp qua socket, khóa, nhóm hoặc API nào không?
- Điều gì đã được kiểm tra thành công và điều gì cần tiếp tục bị từ chối?
- Bằng chứng nào đang thiếu và ai chịu trách nhiệm xác minh?
- Có thể thu hồi thay đổi mà giữ được chức năng và đường phục hồi không?

Đặc quyền tối thiểu và giảm bề mặt tấn công là công việc gắn với vai trò của hệ thống. Một thiết kế tốt giữ được chức năng cần thiết, làm rõ quyền được cấp và cho phép người quản trị giải thích giới hạn của từng kết luận bằng dữ kiện.
