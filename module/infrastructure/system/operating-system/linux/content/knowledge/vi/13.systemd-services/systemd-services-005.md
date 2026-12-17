# Cấu hình User, WorkingDirectory, EnvironmentFile và ExecStart

Một chương trình chạy được trong terminal chưa chắc chạy được khi chuyển thành service. Trong terminal, bạn có tài khoản đăng nhập, thư mục hiện tại, biến môi trường và cách phân tích lệnh của shell. Một service có môi trường riêng do systemd thiết lập.

Bốn cấu hình cần nối với nhau:

```text
User: chạy dưới danh tính nào?
WorkingDirectory: bắt đầu từ thư mục nào?
EnvironmentFile: nhận những giá trị cấu hình nào?
ExecStart: thực thi chương trình nào, với các đối số nào?
```

Bài học dùng Ubuntu và systemd. Các tên ứng dụng, tài khoản và đường dẫn triển khai trong ví dụ là giả định. Phần thực hành chỉ tạo một user unit và dữ liệu kiểm tra của chính người học, không triển khai một ứng dụng thật hoặc thay đổi dịch vụ hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Cấu hình một service chạy với danh tính phù hợp thay vì phụ thuộc tài khoản terminal.
- Xác định quyền cần có đối với binary, thư mục và tệp cấu hình.
- Dùng WorkingDirectory mà không nhầm nó với vị trí binary hoặc thư mục gốc.
- Viết EnvironmentFile theo cú pháp dữ liệu, không coi nó là shell script.
- Giải thích cách các giá trị môi trường đi vào đối số ExecStart.
- Tránh phụ thuộc alias, profile, đường dẫn tương đối và cú pháp shell không được gọi.
- Kiểm tra cấu hình, áp dụng đúng vòng đời và xác nhận ngữ cảnh thực tế.
- Chẩn đoán lỗi thiết lập user, cwd và thực thi chương trình.

## 1. Từ lệnh terminal đến môi trường service

Giả sử ở terminal bạn làm:

```bash
cd /srv/report
export APP_QUEUE=images
/opt/report/bin/report-worker --queue "$APP_QUEUE"
```

Trong ví dụ này, shell thực hiện nhiều việc:

1. Đổi thư mục của chính shell.
2. Đặt biến môi trường.
3. Mở rộng biến trong dòng lệnh.
4. Chạy chương trình với danh tính hiện tại của người gõ lệnh.

Đưa nguyên các dòng đó vào một trường ExecStart không tự tạo cùng môi trường.

Một biểu diễn service rõ hơn có thể là:

```ini
[Service]
Type=exec
User=svc-report
Group=svc-report
WorkingDirectory=/srv/report
EnvironmentFile=/etc/report/worker.env
ExecStart=/opt/report/bin/report-worker --queue ${APP_QUEUE}
```

Đây là mẫu minh họa, chỉ hoạt động khi tài khoản, chương trình và các tệp đã được chuẩn bị đúng.

### Bốn trường kết hợp, không thay thế nhau

| Cấu hình | Tác dụng chính | Không tự làm |
|---|---|---|
| `User=` | Chọn danh tính thực thi | Tạo tài khoản, cấp quyền mọi tệp hoặc nạp login profile |
| `WorkingDirectory=` | Chọn cwd khi thực thi | Chuyển binary, tạo thư mục hoặc chroot |
| `EnvironmentFile=` | Cung cấp biến từ tệp dữ liệu | Chạy shell script hoặc buộc ứng dụng hiểu mọi tên biến |
| `ExecStart=` | Chỉ định chương trình và đối số | Mặc nhiên chạy một shell tương tác |

Một giá trị đúng cú pháp vẫn có thể sai môi trường. Cần kiểm tra cả quyền, đường dẫn và giao diện ứng dụng.

## 2. Cấu hình User: danh tính của tiến trình

Với system service thông thường:

```ini
[Service]
User=svc-report
Group=svc-report
```

Các tiến trình được manager khởi tạo theo cấu hình liên quan sẽ dùng danh tính đã chỉ định, trừ những cơ chế đặc biệt có thể thay đổi quy tắc đó.

Nếu không đặt User trong system service thông thường, danh tính mặc định là root. Vì vậy, khi ứng dụng không cần đặc quyền đó, phải chọn danh tính có quyền phù hợp với công việc.

### Tài khoản phải tồn tại khi start

Trong ví dụ không dùng DynamicUser, tài khoản và nhóm phải đã có trong cơ sở dữ liệu người dùng trước lúc service được khởi động.

Có thể quan sát:

```bash
getent passwd svc-report
getent group svc-report
id svc-report
```

Tên tài khoản trong unit không phải một lệnh tạo tài khoản.

Không sửa thành User=root chỉ để vượt qua một lỗi chưa hiểu. Trước hết xác định tài khoản, group và quyền đang thiếu.

### Group và supplementary groups

Nếu không chỉ định Group, manager dùng nhóm mặc định của user theo cơ chế tương ứng. Danh sách supplementary groups được lấy từ thông tin tài khoản và có thể được bổ sung bằng cấu hình phù hợp.

Điều này ảnh hưởng quyền đọc tệp, truy cập socket hoặc đi qua thư mục. Khi thay đổi thông tin nhóm, tiến trình đang chạy không tự trở thành một lần thực thi mới với mọi thông tin group đã cập nhật.

Cần đối chiếu danh tính của tiến trình thật sau khi service được khởi động lại theo quy trình được phép.

### User không tạo một login shell

Đặt User không có nghĩa systemd sẽ đăng nhập tương tác rồi source toàn bộ:

```text
.profile
.bashrc
cấu hình alias của terminal
lệnh kích hoạt runtime bạn đã gõ thủ công
```

Một tài khoản dùng shell nologin vẫn có thể chạy service trực tiếp theo cấu hình phù hợp; manager không cần một phiên login shell để thực thi binary.

Đó là lý do lệnh phụ thuộc alias hoặc thao tác kích hoạt môi trường trong terminal thường cần được biểu diễn lại bằng đường dẫn thực thi và cấu hình rõ ràng.

### User không tự chọn cwd là home trong system service

Một system service đặt User=svc-report nhưng không có WorkingDirectory không mặc nhiên bắt đầu trong home của svc-report. Mặc định cwd của system manager và user manager khác nhau.

Hãy đặt thư mục làm việc có chủ đích nếu ứng dụng dùng đường dẫn tương đối.

### User service không được tự đổi sang tài khoản khác

Service chạy qua user manager của một tài khoản thường sử dụng danh tính tài khoản đó. Một user manager không đặc quyền không tự có khả năng chuyển sang một user tùy ý chỉ vì thêm User= vào tệp.

Vì vậy:

- Mẫu system service dùng svc-report minh họa việc system manager chọn danh tính.
- Phần thực hành user unit phía sau giữ danh tính của người học.
- Không chuyển sang sudo hoặc đổi manager chỉ để làm một dòng User tùy ý được chấp nhận.

Các quy tắc danh tính được mô tả trong [systemd.exec — User/Group Identity](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#User/Group%20Identity).

## 3. Quyền cần thiết phụ thuộc loại tài nguyên

Với ứng dụng giả định, phân chia vai trò:

| Tài nguyên | Ai quản lý | Tiến trình ứng dụng cần gì? |
|---|---|---|
| Binary dưới `/opt/report/bin` | Quản trị hoặc hệ thống triển khai | Quyền đi qua đường dẫn và thực thi phù hợp |
| Cấu hình ứng dụng | Người quản lý cấu hình | Quyền đọc những phần thực sự cần |
| Thư mục dữ liệu | Theo thiết kế ứng dụng | Quyền đọc/ghi cần thiết |
| EnvironmentFile của system unit | Manager phải đọc được | Không nhất thiết ứng dụng phải mở lại chính tệp này |
| Unit file và drop-in | Người quản lý dịch vụ | Không nên cho ứng dụng tự sửa nếu không có lý do thiết kế |

Không cần cho user dịch vụ quyền ghi toàn bộ cây triển khai để nó thực thi được binary.

### Thư mục cần quyền đi qua

Một tệp binary có bit executable chưa đủ nếu user không thể đi qua một thư mục cha.

Khi công cụ có sẵn, có thể xem các thành phần đường dẫn:

```bash
namei -l /opt/report/bin/report-worker
namei -l /srv/report
```

Các quyền ACL, mount noexec, AppArmor hoặc sandbox của unit còn có thể tác động. Không coi chỉ một dòng `ls -l` là toàn bộ mô hình truy cập.

### Kiểm tra quyền đọc không đồng nghĩa chạy được toàn service

Ví dụ kiểm tra dưới đúng tài khoản khi nhiệm vụ cho phép:

```bash
sudo -u svc-report test -r /etc/report/worker.toml
sudo -u svc-report test -x /opt/report/bin/report-worker
```

Các phép test giúp kiểm tra một phần quyền. Chúng không tái tạo toàn bộ namespace, cgroup, policy và môi trường của service.

Không dùng một lần chạy thủ công có tác động dữ liệu làm “kiểm tra quyền” khi chỉ cần truy vấn metadata hoặc điều kiện truy cập.

### EnvironmentFile được manager đọc

Trong system service thông thường, system manager có thể đọc một EnvironmentFile do root quản lý, sau đó truyền các biến cho tiến trình chạy dưới svc-report.

Vì thế, ứng dụng không nhất thiết cần quyền đọc trực tiếp tệp env. Ngược lại, một tệp cấu hình mà ứng dụng tự mở qua đối số phải được đọc được trong góc nhìn và danh tính của ứng dụng.

Đừng làm mọi tệp world-readable chỉ để tránh phân biệt hai luồng truy cập này.

## 4. WorkingDirectory: chọn điểm bắt đầu cho đường dẫn tương đối

Ví dụ:

```ini
WorkingDirectory=/srv/report
```

Khi thực thi chương trình, cwd được thiết lập là thư mục đó theo góc nhìn filesystem của service.

Nếu ứng dụng mở:

```text
data/input.csv
```

bằng cách phân giải tương đối thông thường và chưa đổi cwd, đường dẫn được hiểu từ `/srv/report`.

### Cwd không phải thư mục chứa binary

Trong ví dụ:

```text
Binary: /opt/report/bin/report-worker
Cwd:    /srv/report
```

Đây là hai dữ kiện hợp lệ, độc lập.

Đặt WorkingDirectory không làm một ExecStart dạng `./report-worker` trở thành đường dẫn thực thi hợp lệ theo cách parser service yêu cầu. Quy tắc chọn chương trình của ExecStart vẫn phải được tuân thủ.

### Mặc định khác nhau theo manager

Theo giao diện systemd:

- System service không đặt WorkingDirectory thường bắt đầu từ gốc filesystem tương ứng.
- User service thường có mặc định liên quan home của người dùng.

Không dựa vào việc bạn vừa `cd` ở terminal trước khi chạy `systemctl start`. Thư mục của SSH shell không tự trở thành WorkingDirectory của service.

### Thư mục phải tồn tại và truy cập được

WorkingDirectory không phải một lệnh mkdir. Nếu thư mục cần thiết không có hoặc không thể truy cập, service có thể lỗi trước khi chương trình chính bắt đầu.

Có thể dùng dạng có tiền tố `-` để không coi việc thiếu thư mục là lỗi theo quy tắc hỗ trợ, nhưng không dùng tùy chọn đó cho một cwd mà ứng dụng bắt buộc phải có. Bỏ qua điều kiện cần có thể khiến chương trình chạy từ nơi khác với dự kiến.

Tùy chọn `WorkingDirectory=~` có ý nghĩa dùng home của user liên quan theo giao diện. Với dịch vụ triển khai ổn định, một đường dẫn rõ ràng thường dễ đối chiếu hơn một giả định về home.

### WorkingDirectory không phải RootDirectory

`WorkingDirectory` chỉ thay cwd. Nó không làm các đường dẫn tuyệt đối của ứng dụng bị giới hạn dưới cwd.

Nếu service còn có RootDirectory, RootImage hoặc mount namespace, cần hiểu góc nhìn đường dẫn trong đó. Bài minh họa chính giả định không có những thay đổi gốc filesystem này.

Quy tắc cwd và những mặc định được mô tả trong [systemd.exec — WorkingDirectory](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#WorkingDirectory=).

## 5. EnvironmentFile là dữ liệu cấu hình, không phải shell script

Ví dụ:

```ini
EnvironmentFile=/etc/report/worker.env
```

Tệp env giả định:

```dotenv
APP_QUEUE=images
APP_LABEL="Report worker"
APP_CONFIG=/etc/report/worker.toml
```

Các biến được đưa vào môi trường của những chương trình được thực thi theo cấu hình unit.

Tên biến phải là tên hợp lệ, chẳng hạn dùng chữ cái, chữ số và dấu gạch dưới theo quy tắc được hỗ trợ; không bắt đầu bằng chữ số.

### Không dùng export hoặc lệnh shell

Trong tệp env, viết:

```dotenv
APP_QUEUE=images
```

Không viết nó như một đoạn shell cần được thực thi:

```bash
export APP_QUEUE=images
APP_HOST=$(hostname)
source /some/other/file
```

Khối thứ hai minh họa những thao tác không được EnvironmentFile diễn giải thành shell script. Không có lệnh hostname hay source nào tự được chạy chỉ vì xuất hiện trong tệp env.

Nếu một giá trị cần được tính toán, thực hiện việc tính toán ở bước chuẩn bị phù hợp và ghi ra dữ liệu có chủ đích, hoặc để ứng dụng quản lý theo giao diện của nó.

### Không mở rộng biến như khi source một tệp shell

Tệp:

```dotenv
APP_BASE=/srv/report
APP_CACHE=$APP_BASE/cache
```

không tự biến APP_CACHE thành `/srv/report/cache` bằng quy tắc mở rộng biến của shell.

Giá trị có dấu dollar được giữ theo cú pháp dữ liệu tương ứng. Viết rõ giá trị đầy đủ nếu đó là ý định:

```dotenv
APP_BASE=/srv/report
APP_CACHE=/srv/report/cache
```

Cũng không source một EnvironmentFile chưa tin cậy trong shell để “xem systemd sẽ đọc gì”. Source sẽ thực thi cú pháp shell, là một hành vi khác.

### Quoting và comment

Những dạng dễ đối chiếu:

```dotenv
APP_QUEUE=images
APP_LABEL="Report worker"
APP_EMPTY=
# Ghi chu rieng mot dong
```

Cú pháp EnvironmentFile có quy tắc riêng cho khoảng trắng, dấu nháy, backslash và dòng nối. Đừng coi nó là hoàn toàn giống mọi tệp “.env” của các thư viện ứng dụng.

Đặt comment trên dòng riêng để tránh vô tình đưa ký tự comment vào giá trị. Với cấu hình thông thường, giữ mỗi biến trên một dòng, dùng giá trị đơn giản và quote rõ phần cần khoảng trắng.

Tệp phải dùng encoding phù hợp, theo giao diện hiện hành là UTF-8 và không có BOM.

### Đường dẫn EnvironmentFile không dựa vào cwd

Dùng một tên tệp tuyệt đối trong unit, chẳng hạn:

```ini
EnvironmentFile=/etc/report/worker.env
```

Không dựa vào WorkingDirectory để diễn giải một đường dẫn env tương đối, và không cho rằng shell sẽ mở rộng `$HOME` trong đường dẫn này.

Đường dẫn EnvironmentFile và nội dung biến được xử lý theo giao diện riêng của systemd.

## 6. Thứ tự và vòng đời của EnvironmentFile

### Tệp bắt buộc và tệp tùy chọn

Dạng thông thường:

```ini
EnvironmentFile=/etc/report/worker.env
```

cho biết tệp là một phần cần có của môi trường thực thi.

Dạng có tiền tố `-`:

```ini
EnvironmentFile=-/etc/report/worker-local.env
```

cho phép bỏ qua lỗi liên quan tệp theo giao diện được hỗ trợ. Dùng nó cho một nguồn cấu hình thực sự tùy chọn, không dùng để che việc thiếu cấu hình bắt buộc.

Nếu ứng dụng cần APP_CONFIG hoặc APP_QUEUE nhưng tệp tùy chọn không có, manager có thể đi tiếp mà ứng dụng vẫn nhận môi trường thiếu. Hành vi sau đó phụ thuộc ứng dụng.

### EnvironmentFile có thể ghi đè Environment

Ví dụ:

```ini
Environment=APP_MODE=production
EnvironmentFile=/etc/report/worker.env
```

Nếu tệp env có:

```dotenv
APP_MODE=staging
```

thì nguồn EnvironmentFile có thể ghi đè giá trị cùng tên từ Environment.

Khi có nhiều EnvironmentFile, chúng được đọc theo thứ tự cấu hình; giá trị đến sau có thể ghi đè giá trị trước.

Ví dụ:

```ini
EnvironmentFile=/etc/report/common.env
EnvironmentFile=/etc/report/worker.env
```

Không chỉ nhìn vị trí một dòng Environment ở cuối unit rồi suy rằng nó chắc chắn thắng mọi giá trị từ tệp. Các loại nguồn có quy tắc ưu tiên riêng.

Gán EnvironmentFile rỗng có tác dụng reset danh sách tệp trước đó khi dùng theo giao diện, hữu ích khi cần thay cả danh sách trong drop-in.

### Nội dung được đọc gần lúc thực thi

Manager đọc các tệp env gần lúc tạo môi trường cho chương trình mới, theo quy trình được tài liệu quy định. Nội dung không tự được biến thành một liên kết sống vào môi trường của tiến trình đã chạy.

Phân biệt hai loại thay đổi:

| Thay đổi | Điều cần hiểu |
|---|---|
| Sửa chính dòng EnvironmentFile hoặc ExecStart trong unit/drop-in | Manager cần đọc lại định nghĩa trước lần thực thi phù hợp |
| Sửa nội dung tệp env tại cùng đường dẫn | Tiến trình mới sẽ đọc nguồn mới qua manager; tiến trình cũ không tự được thay môi trường |

`daemon-reload` không viết lại môi trường của main process đang sống. Một reload ứng dụng cũng không tự tương đương thay toàn bộ môi trường của main process.

Muốn áp dụng môi trường mới cho một lần thực thi, chọn cách dừng/khởi động phù hợp với vòng đời ứng dụng và kiểm chứng lại. Đừng restart một tác vụ có ảnh hưởng dữ liệu mà chưa biết hậu quả chạy lại.

### Không dùng biến môi trường như một kho secret chung

EnvironmentFile tiện cho những cấu hình như queue, mức log hoặc đường dẫn. Việc tệp có quyền chặt không tự biến mọi giá trị môi trường được truyền đi thành dữ liệu chỉ tồn tại trong tệp đó.

Biến có thể được thừa kế xuống tiến trình con hoặc lộ qua những cách quan sát và ghi log. Với mật khẩu, khóa hoặc token, xem cơ chế credentials hay giao diện bảo vệ dữ liệu mà ứng dụng và systemd hỗ trợ.

Trong bài thực hành chỉ in những biến giả định không nhạy cảm. Không dump toàn bộ environment của dịch vụ thật vào journal để “xem có nhận biến không”.

Quy tắc tệp env, thứ tự nguồn và khuyến nghị về dữ liệu nhạy cảm có trong [systemd.exec — Environment](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Environment).

## 7. ExecStart: một chương trình và một danh sách đối số

Dạng cơ bản:

```ini
ExecStart=/opt/report/bin/report-worker --queue images
```

Manager phân tích thành:

```text
Chương trình:
    /opt/report/bin/report-worker

Đối số:
    --queue
    images
```

Chương trình thật phải có giao diện chấp nhận những đối số đó. systemd không biết ý nghĩa nghiệp vụ của queue hay kiểm tra mọi cờ ứng dụng giúp bạn.

### Đường dẫn thực thi phải đúng quy tắc

Ở dạng thông thường, chương trình phải được chỉ định bằng đường dẫn tuyệt đối hoặc một tên đơn không chứa slash theo cơ chế tìm binary được hỗ trợ.

Với chương trình riêng ngoài các vị trí tiêu chuẩn, dùng đường dẫn tuyệt đối rõ ràng:

```ini
ExecStart=/opt/report/bin/report-worker
```

Không dùng:

```ini
ExecStart=./report-worker
```

rồi trông chờ WorkingDirectory biến nó thành cùng cách shell chạy một đường dẫn tương đối.

Cũng không dùng một biến môi trường làm token chương trình đầu tiên:

```ini
ExecStart=${APP_BINARY} --queue images
```

Mẫu trên không phải cách hợp lệ để chọn executable bằng mở rộng biến của ExecStart. Giữ executable rõ ràng, dùng biến ở các đối số được hỗ trợ.

### WorkingDirectory và ExecStart phối hợp thế nào?

```ini
WorkingDirectory=/srv/report
ExecStart=/opt/report/bin/report-worker --input data/input.csv
```

Trong giả định ứng dụng mở đường dẫn tương đối thông thường:

- Binary nằm dưới `/opt/report/bin`.
- Cwd là `/srv/report`.
- `data/input.csv` được ứng dụng tra từ cwd nếu nó không dùng một cơ chế phân giải khác.

Nếu ứng dụng có cờ base directory riêng hoặc tự đổi cwd, hành vi tiếp theo phải được đọc theo tài liệu ứng dụng.

### Dùng interpreter tường minh khi cần

Với script:

```ini
ExecStart=/usr/bin/bash /opt/report/bin/worker-wrapper.sh
```

manager thực thi Bash, rồi Bash đọc script. Trong cách này, script cần đọc được bởi danh tính liên quan; bit executable trên chính script không phải cùng điều kiện với việc chạy script trực tiếp.

Nếu ExecStart gọi trực tiếp script, cần kiểm tra quyền thực thi, shebang và interpreter mà shebang yêu cầu. Một script có mặt vẫn có thể không exec được vì interpreter thiếu hoặc đầu dòng có định dạng không phù hợp.

Không giả định một bước “activate” runtime ở terminal đã được giữ cho service. Nếu ứng dụng cần một interpreter cụ thể, cấu hình đúng đường dẫn interpreter hoặc binary đã triển khai.

## 8. ExecStart không mặc nhiên là một dòng shell

Với ExecStart thông thường, đừng dựa vào:

```text
cd
export
&&
|
>
>>
&
$(...)
alias
hàm shell trong terminal
```

như những thao tác điều khiển shell tự hoạt động. Manager có parser và tập mở rộng riêng; nó không tự mở một shell tương tác cho mọi dòng.

Ví dụ ý định sai:

```ini
ExecStart=/opt/report/bin/report-worker > /var/log/report/worker.log
```

Dấu `>` không tự được hiểu là chuyển hướng stdout như khi bạn nhập trong Bash. Chương trình có thể nhận những token không mong muốn hoặc lỗi đối số.

Nếu cần log, chọn cơ chế log ứng dụng hoặc các cấu hình output phù hợp; không thêm redirection theo trí nhớ của shell.

### Trường cấu hình thay nhiều thao tác shell đơn giản

Thay vì cố nhét:

```text
đổi cwd -> export biến -> chạy binary
```

vào một chuỗi shell, dùng:

```ini
WorkingDirectory=/srv/report
EnvironmentFile=/etc/report/worker.env
ExecStart=/opt/report/bin/report-worker --queue ${APP_QUEUE}
```

Cách này giúp từng phần được kiểm tra độc lập.

### Khi thật sự cần shell

Có thể gọi một shell hoặc wrapper một cách tường minh nếu công việc thực sự cần logic shell. Khi đó có thêm một tầng phân tích cú pháp cần quản lý.

Ví dụ minh họa:

```ini
ExecStart=/bin/sh -c 'exec /opt/report/bin/report-worker --queue "$$APP_QUEUE"'
```

Trong dòng này:

1. systemd xử lý dòng ExecStart.
2. `$$` được dùng để chuyển dollar literal qua lớp mở rộng của systemd.
3. Shell được gọi với `-c` và thực hiện mở rộng biến của chính nó.
4. `exec` thay shell bằng chương trình theo ý định wrapper.

Không cần thêm shell chỉ để sử dụng một biến đơn giản mà ExecStart đã hỗ trợ. Với logic dài, một wrapper được quản lý rõ ràng thường dễ đọc hơn nhiều lớp quote trong unit.

Các phiên bản systemd có thể có những prefix thực thi nâng cao. Bài dùng cách gọi shell tường minh để ý định rõ và không giả định mọi hệ thống đều hỗ trợ cùng tính năng mới.

### Một dòng ExecStart thông thường, ngoại lệ oneshot

Service thông thường có một lệnh ExecStart phù hợp với kiểu của nó. Các service oneshot có thể có nhiều lệnh theo quy tắc được hỗ trợ.

Không thêm nhiều ExecStart vào service kiểu daemon chỉ để giả lập một script nhiều bước. Cần xác định Type và vòng đời mong muốn.

Trong drop-in, khi thay lệnh đã được định nghĩa, thường cần reset danh sách trước:

```ini
[Service]
ExecStart=
ExecStart=/opt/report/bin/report-worker --queue ${APP_QUEUE}
```

Dòng rỗng ở đây có ý nghĩa cấu hình; nó không phải một lệnh rỗng mà shell thực thi.

## 9. Biến trong ExecStart: một đối số hay nhiều đối số?

Giả sử môi trường có:

```dotenv
APP_LABEL="Report worker"
APP_QUEUE=images
```

Dùng dạng có ngoặc:

```ini
ExecStart=/opt/report/bin/report-worker --label ${APP_LABEL} --queue ${APP_QUEUE}
```

Mỗi phép mở rộng có ngoặc thay bằng đúng giá trị trong một đối số, kể cả khi có khoảng trắng.

Danh sách ý định:

```text
argv[1] = --label
argv[2] = Report worker
argv[3] = --queue
argv[4] = images
```

### Dạng không ngoặc có quy tắc khác

```ini
ExecStart=/opt/report/bin/report-worker --label $APP_LABEL
```

Khi `$APP_LABEL` là một từ riêng, systemd có thể tách giá trị theo quy tắc khoảng trắng và quoting của cơ chế mở rộng đó, tạo không hoặc nhiều đối số.

Với giá trị đơn giản `Report worker`, nó có thể thành hai đối số `Report` và `worker`. Điều này không còn tương đương một label có khoảng trắng.

| Dạng | Ý định nên giữ |
|---|---|
| `${APP_LABEL}` | Một giá trị thành một đối số |
| `$APP_LABEL` đứng riêng | Có cơ chế tách thành không hoặc nhiều đối số |
| `--label=${APP_LABEL}` | Phần giá trị được ghép trong một đối số |
| `${APP_BINARY}` ở vị trí chương trình | Không dùng để chọn executable |

### Biến thiếu không tự tạo một lỗi cấu hình bắt buộc rõ ràng

Biến không có ở thời điểm mở rộng có thể được xử lý như chuỗi rỗng theo quy tắc của giao diện. Với dạng có ngoặc, đối số rỗng vẫn có thể tồn tại; với dạng tách, danh sách đối số có thể khác.

Ứng dụng phải kiểm tra cấu hình bắt buộc và báo lỗi có ý nghĩa. Đừng coi một EnvironmentFile tùy chọn và một ExecStart đúng cú pháp là bảo đảm mọi biến đã có.

### Không có mở rộng đệ quy như một shell đang thực thi dữ liệu

Nếu APP_LITERAL chứa chuỗi `$APP_BASE/cache` do tệp env cung cấp, đưa `${APP_LITERAL}` vào đối số không tự chạy lại một vòng shell expansion để thay APP_BASE.

Việc quote và mở rộng của EnvironmentFile, parser ExecStart và một shell tường minh là những tầng riêng. Giữ rõ tầng nào đang xử lý ký tự nào.

Quy tắc đối số và các dạng dollar được mô tả trong [systemd.service — Command lines](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#Command%20lines). Cú pháp quote chung có trong [systemd.syntax](https://www.freedesktop.org/software/systemd/man/latest/systemd.syntax.html).

## 10. Một mẫu system service đầy đủ để phân tích

Giả định của ứng dụng minh họa:

- Binary `report-worker` chạy foreground.
- Nó chấp nhận cờ `--config` và `--queue`.
- Cấu hình ứng dụng là tệp TOML được chương trình tự đọc.
- Queue và đường dẫn config được cấp qua EnvironmentFile.
- Tài khoản svc-report và group tương ứng đã tồn tại.
- Không có RootDirectory hoặc sandbox bổ sung làm thay đổi góc nhìn trong ví dụ.

Unit giả định:

```ini
[Unit]
Description=Report queue worker

[Service]
Type=exec
User=svc-report
Group=svc-report
WorkingDirectory=/srv/report
Environment=APP_MODE=production
EnvironmentFile=/etc/report/worker.env
ExecStart=/opt/report/bin/report-worker --config ${APP_CONFIG} --queue ${APP_QUEUE}

[Install]
WantedBy=multi-user.target
```

Tệp `/etc/report/worker.env`:

```dotenv
APP_CONFIG=/etc/report/worker.toml
APP_QUEUE=images
APP_LABEL="Report worker"
```

### Đi theo luồng cấu hình

```text
Manager đọc unit và các drop-in
       |
Manager chuẩn bị môi trường từ các nguồn được cấu hình
       |
Thiết lập danh tính, cwd và ngữ cảnh thực thi theo quy trình
       |
Thực thi /opt/report/bin/report-worker
       |
Ứng dụng nhận môi trường và các đối số
       |
Ứng dụng tự mở worker.toml và xử lý queue
```

Sơ đồ mô tả quan hệ trách nhiệm, không yêu cầu bạn dựa vào một thứ tự nội bộ giản lược để chẩn đoán mọi tính năng namespace.

Các câu hỏi kiểm tra:

1. Manager có đọc được worker.env không?
2. User dịch vụ có đi qua và sử dụng cwd không?
3. Binary có thực thi được trong ngữ cảnh service không?
4. APP_CONFIG và APP_QUEUE có giá trị đúng không?
5. Ứng dụng có đọc được worker.toml không?
6. Các đối số có đúng giao diện binary đang triển khai không?
7. Chương trình có chạy foreground phù hợp Type không?

### Phân chia quyền minh họa

Một cách phân vai có thể là:

- Binary và unit do root hoặc hệ thống triển khai quản lý; svc-report không sửa chúng.
- Worker config cho svc-report quyền đọc cần thiết.
- Thư mục dữ liệu cho svc-report quyền ghi ở phạm vi thiết kế.
- EnvironmentFile do người quản lý cấu hình kiểm soát; system manager có quyền đọc.

Đây là nguyên tắc phân vai, không phải yêu cầu áp một bộ chmod cố định vào mọi cây thư mục. Quyền cần dựa trên cách ứng dụng thật sử dụng dữ liệu.

## 11. Kiểm tra và áp dụng thay đổi

### Đọc định nghĩa hợp nhất

```bash
systemctl cat report-worker.service
systemctl show report-worker.service \
  -p User -p Group -p WorkingDirectory \
  -p EnvironmentFiles -p ExecStart \
  -p FragmentPath -p DropInPaths
```

Đối chiếu định nghĩa chính với drop-in. Property có thể khác cách trình bày trong tệp; đọc tài liệu phiên bản khi cần.

`EnvironmentFiles` cho biết các nguồn tệp được cấu hình. Không coi riêng giá trị `Environment=` được show ra là bản liệt kê chắc chắn toàn bộ giá trị mà mọi EnvironmentFile đã cấp.

### Kiểm tra cú pháp trước khi chạy

Với một unit file đã chuẩn bị trong phạm vi phù hợp:

```bash
systemd-analyze verify /etc/systemd/system/report-worker.service
```

Công cụ giúp phát hiện một số lỗi cú pháp, dependency hoặc đường dẫn chương trình. Nó không chạy thử đầy đủ ứng dụng dưới mọi quyền và không chứng minh cấu hình nghiệp vụ đúng. [systemd-analyze — verify](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html#systemd-analyze%20verify%20FILE%E2%80%A6)

### Đọc lại unit trước lần thực thi mới

Sau khi thay unit hoặc drop-in và trong phạm vi quản trị đã được phép:

```bash
sudo systemctl daemon-reload
```

Sau đó thực hiện start hoặc restart phù hợp với công việc. Restart là thay đổi vòng đời; nó có thể ngắt công việc đang xử lý, nên phải hiểu cách shutdown và phục hồi của ứng dụng.

Không cần enable chỉ để thử một lần start. Enablement là một quyết định khác với việc cấu hình môi trường của lần thực thi.

### Kiểm chứng ngữ cảnh thực tế

Sau khi start thành công, lấy PID thực tế:

```bash
systemctl show report-worker.service \
  -p ActiveState -p SubState -p MainPID -p InvocationID
```

Với PID dương đã xác minh:

```bash
ps -p "$target_pid" -o pid,ppid,euser,egroup,lstart,args
readlink "/proc/$target_pid/cwd"
readlink "/proc/$target_pid/exe"
```

Nếu ExecStart là interpreter đọc script, exe có thể trỏ đến interpreter. Đó không tự là lỗi nếu đúng cấu hình.

Để kiểm chứng biến, ưu tiên ứng dụng báo những giá trị không nhạy cảm cần thiết hoặc một bài thử riêng như phần tiếp theo. Không in toàn bộ environment của một service thật vào log.

## 12. Thực hành bằng một user unit chỉ quan sát môi trường

Mục tiêu là kiểm chứng cwd, biến môi trường và danh sách đối số thực tế. Unit sẽ in dữ kiện rồi kết thúc, không mở cổng hoặc ghi dữ liệu nghiệp vụ.

Phần này dùng user manager, nên **không đặt User để chuyển sang svc-report**. Danh tính thực tế là tài khoản sở hữu user manager và sẽ được script in ra. Quy tắc chọn tài khoản riêng cho system service được thực hành bằng phần phân tích cấu hình, không cần tạo một tài khoản hệ thống mới cho bài thử này.

Điều kiện:

- Ubuntu có user manager đang dùng được.
- Có `/usr/bin/bash` và các công cụ cơ bản được dùng.
- Tên unit thực hành chưa thuộc một unit sẵn có.
- Tất cả thao tác ở cùng tài khoản người học, không cần sudo.

Nếu thiếu các điều kiện này, dùng các tình huống tự chứa phía sau để luyện cách phân tích.

### Bước A: kiểm tra tên và chuẩn bị đường dẫn

Chọn `exec-context-lab.service` nếu chưa được dùng:

```bash
systemctl --user show exec-context-lab.service \
  -p LoadState -p FragmentPath -p ActiveState
```

Chỉ tiếp tục khi đã xác nhận unit chưa tồn tại trong phạm vi đang dùng. Nếu có unit sẵn, chọn tên khác và thay nhất quán; không sửa unit đó.

Trong Bash:

```bash
lab_unit='exec-context-lab.service'
lab_unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
lab_unit_path="$lab_unit_dir/$lab_unit"
lab_dir=$(mktemp -d /tmp/exec-context.XXXXXX)
```

Nếu mktemp thất bại hoặc lab_dir rỗng, dừng trước khi ghi bất kỳ tệp bài nào.

In và đối chiếu:

```bash
printf 'Thu muc bai: %s\nUnit file: %s\n' \
    "$lab_dir" "$lab_unit_path"
```

Thư mục tạm có tên riêng và không chứa dữ liệu cũ. Mọi tệp tiếp theo phải nằm đúng trong vùng bài hoặc đúng unit file mới đã chọn.

### Bước B: tạo script quan sát

```bash
mkdir -- "$lab_dir/work"

cat > "$lab_dir/inspect.sh" <<'EOF'
#!/usr/bin/bash
set -eu

printf 'effective_user=%s\n' "$(id -un)"
printf 'effective_group=%s\n' "$(id -gn)"
printf 'cwd=%s\n' "$PWD"
printf 'APP_LABEL=<%s>\n' "${APP_LABEL-UNSET}"
printf 'APP_QUEUE=<%s>\n' "${APP_QUEUE-UNSET}"
printf 'APP_LITERAL=<%s>\n' "${APP_LITERAL-UNSET}"

lab_index=0
for lab_arg in "$@"; do
    lab_index=$((lab_index + 1))
    printf 'argv[%d]=<%s>\n' "$lab_index" "$lab_arg"
done
EOF
```

Dấu nháy ở `<<'EOF'` giữ nguyên các dollar trong script khi bạn tạo tệp. Chúng sẽ được Bash thực thi script xử lý sau, không phải shell đang tạo tệp xử lý ngay.

Script chỉ in những biến riêng của bài, không dump toàn bộ environment.

### Bước C: tạo EnvironmentFile

```bash
cat > "$lab_dir/worker.env" <<'EOF'
APP_LABEL="Report worker"
APP_QUEUE=images
APP_BASE=/srv/report
APP_LITERAL=$APP_BASE/cache
EOF

chmod 600 -- "$lab_dir/inspect.sh" "$lab_dir/worker.env"
```

APP_LITERAL cố ý chứa một tham chiếu nhìn giống biến. Bài sẽ dùng nó để quan sát việc EnvironmentFile không thực hiện mở rộng biến như shell.

Script được gọi thông qua interpreter tuyệt đối, nên trong cách dùng này không cần đặt bit executable trên inspect.sh. Nếu bạn đổi sang gọi script trực tiếp, các điều kiện thực thi cũng thay đổi.

### Bước D: tạo unit file mới

Sau khi đã xác nhận tên và đường dẫn không thuộc unit cũ:

```bash
mkdir -p -- "$lab_unit_dir"

(
    set -o noclobber
    cat > "$lab_unit_path" <<EOF
[Unit]
Description=Inspect execution context for practice

[Service]
Type=oneshot
WorkingDirectory=$lab_dir/work
EnvironmentFile=$lab_dir/worker.env
ExecStart=/usr/bin/bash $lab_dir/inspect.sh --label \${APP_LABEL} --queue \${APP_QUEUE}
EOF
)
```

Ở khối tạo unit này, heredoc không đặt trong dấu nháy để shell chèn đường dẫn lab_dir. Vì vậy, các dollar dành cho systemd được bảo vệ bằng backslash.

Tệp unit cuối phải chứa:

```text
--label ${APP_LABEL} --queue ${APP_QUEUE}
```

chứ không phải giá trị đã bị shell của bạn chèn vào lúc tạo tệp.

Đường dẫn mktemp của bài không có khoảng trắng. Khi tự chuyển mẫu sang đường dẫn khác, phải xử lý quoting theo đúng parser unit.

Nếu ghi tệp bị từ chối vì đã tồn tại, dừng lại; không bỏ noclobber để ghi đè.

Không có `[Install]` trong unit thực hành này vì chỉ cần start thủ công. Nó có thể được báo là static, không phải lỗi của bài.

### Bước E: kiểm tra và chạy một lần

Kiểm tra cấu hình ở user scope:

```bash
systemd-analyze --user verify "$lab_unit_path"
systemctl --user daemon-reload
systemctl --user cat "$lab_unit"
```

Nếu có lỗi, đọc và xử lý nguyên nhân trước khi start. Verify không thay cho việc quan sát kết quả chạy.

Khi định nghĩa đã đúng:

```bash
systemctl --user start "$lab_unit"
systemctl --user show "$lab_unit" \
  -p ActiveState -p SubState -p Result -p ExecMainStatus
journalctl --user -u "$lab_unit" -b -n 50 --no-pager
```

Với oneshot không giữ trạng thái sau thoát, inactive sau khi hoàn tất thành công có thể là kết quả đúng.

### Kết quả cần đối chiếu

Những phần log quan trọng có dạng:

```text
effective_user=<tai khoan cua user manager>
effective_group=<nhom thuc te>
cwd=/tmp/exec-context.<ten-rieng>/work
APP_LABEL=<Report worker>
APP_QUEUE=<images>
APP_LITERAL=<$APP_BASE/cache>
argv[1]=<--label>
argv[2]=<Report worker>
argv[3]=<--queue>
argv[4]=<images>
```

Các dấu ngoặc nhọn mô tả phần thay đổi của môi trường; không phải chữ phải xuất hiện y hệt.

Kiểm chứng:

1. Danh tính đúng user manager.
2. Cwd là thư mục work của bài.
3. APP_LABEL có khoảng trắng nhưng vẫn là một giá trị môi trường.
4. Label được đưa vào đúng một đối số.
5. APP_LITERAL vẫn chứa ký tự dollar và tên APP_BASE như dữ liệu.

Nếu log không xuất hiện, kiểm tra trạng thái, khoảng journal và khả năng truy cập log của môi trường. Không thay script bằng việc in mọi biến để tìm lỗi.

### Bước F: tùy chọn quan sát một giá trị mới

Bạn có thể chỉnh riêng APP_LABEL trong tệp env thành một giá trị không nhạy cảm khác, rồi start lại đúng oneshot của bài.

Vì đây là một lần thực thi mới và đường dẫn EnvironmentFile không đổi, giá trị mới có thể được manager đọc cho lần chạy mới mà không cần đổi định nghĩa unit. Ghi nhận timestamp hoặc định danh lần chạy để không đọc nhầm các dòng log cũ.

Điều này không chứng minh một main process đang sống có thể tự đổi environment. Trong bài, mỗi lần start oneshot là một lần thực thi mới.

### Bước G: kết thúc và dọn đúng tài nguyên

Xác nhận đúng tên unit và các đường dẫn đã tạo. Dừng unit nếu cần:

```bash
systemctl --user stop "$lab_unit"
```

Gỡ đúng unit file của bài và đọc lại cấu hình manager:

```bash
rm -- "$lab_unit_path"
systemctl --user daemon-reload
```

Dọn những tệp tạm đã tạo:

```bash
rm -- "$lab_dir/inspect.sh" "$lab_dir/worker.env"
rmdir -- "$lab_dir/work"
rmdir -- "$lab_dir"
unset lab_unit lab_unit_dir lab_unit_path lab_dir
```

Các lệnh rmdir chỉ xử lý thư mục rỗng. Nếu có nội dung ngoài dự kiến, xem lại trước khi quyết định dọn; không mở rộng thành xóa cả cây user unit hoặc một đường dẫn chưa đối chiếu.

## 13. Chẩn đoán lỗi theo bước thiết lập

Lấy trạng thái và log đúng lần chạy:

```bash
systemctl status report-worker.service --no-pager --full
journalctl -u report-worker.service -b -n 80 --no-pager
```

Một số mã mà systemd dùng khi không thiết lập được môi trường:

| Mã hiển thị thường gặp | Hướng kiểm tra |
|---|---|
| `200/CHDIR` | Không đổi được sang cwd yêu cầu |
| `203/EXEC` | Không thực hiện được exec của chương trình |
| `216/GROUP` | Không xác định hoặc thiết lập được group credentials |
| `217/USER` | Không xác định/thay được user credentials hoặc có vấn đề liên quan thiết lập user namespace |

Các mã là manh mối. Đọc thông báo “failed at step” và ngữ cảnh, không kết luận một mã luôn chỉ có đúng một nguyên nhân. [systemd.exec — Process Exit Codes](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Process%20Exit%20Codes)

### Với CHDIR

Kiểm tra:

- Đường dẫn có tồn tại không?
- Danh tính service có đi qua được các thư mục cha không?
- Mount liên quan đã sẵn sàng chưa?
- Unit có RootDirectory hoặc namespace làm thay đổi đường dẫn không?
- Có policy bổ sung cản truy cập không?

Chưa vào được cwd có thể khiến chương trình chính chưa hề chạy. Sửa cờ queue của ứng dụng không giải quyết đúng bước lỗi đó.

### Với EXEC

Kiểm tra:

- Binary đúng đường dẫn và có mặt không?
- Quyền thực thi và các thư mục cha có phù hợp không?
- Mount có ràng buộc thực thi không?
- Nếu là script, shebang và interpreter có đúng không?
- Binary có loader hoặc thư viện cần thiết trong góc nhìn thực thi không?
- Định dạng tệp và kiến trúc có phù hợp không?

Chạy được bằng Bash đọc script không tự chứng minh script có thể được exec trực tiếp bằng cùng cách.

### Với USER hoặc GROUP

Kiểm tra cơ sở dữ liệu danh tính, group được chỉ định và khả năng thiết lập credentials. Nếu unit còn có user namespace hoặc thiết lập đặc biệt, đọc cả phần liên quan.

Không mặc định đổi sang root hoặc bỏ hết cấu hình quyền. Mục tiêu là tìm sai lệch cụ thể.

### Nếu ứng dụng thực sự đã chạy rồi trả lỗi

Nếu log cho thấy binary đã bắt đầu và chính ứng dụng báo “unknown option” hoặc “missing queue”, tập trung vào argv và cấu hình ứng dụng.

Phân biệt:

```text
Lỗi thiết lập trước exec
        |
        khác
        |
Ứng dụng nhận lệnh và tự trả lỗi
```

Việc phân biệt này giúp tránh sửa User để giải quyết một đối số sai, hoặc sửa EnvironmentFile khi vấn đề thật là không truy cập được cwd.

## 14. Tình huống tự giải

Các tình huống sau độc lập, không cộng dồn cấu hình hoặc giả định giữa chúng.

### A. Quyền đọc tệp env khác quyền mở cấu hình ứng dụng

Dữ kiện:

- System manager chạy trên host, không có RootDirectory trong tình huống.
- Service có User=svc-report.
- Manager đọc được `/etc/report/worker.env`.
- Svc-report không được mở trực tiếp tệp env.
- Tệp env chứa APP_CONFIG trỏ đến `/etc/report/worker.toml`.
- Ứng dụng tự mở worker.toml nhưng svc-report không có quyền đọc nó.

**Đề bài**

1. Việc svc-report không đọc trực tiếp worker.env có tự chứng minh manager không thể truyền biến không?
2. Vì sao ứng dụng vẫn có thể lỗi khi đã nhận đúng APP_CONFIG?
3. Nên kiểm tra và cấp quyền ở đâu?
4. Có cần làm toàn bộ `/etc/report` world-writable không?

**Tự đối chiếu**

1. Không. Manager là chủ thể đọc EnvironmentFile trong tình huống.
2. Có đường dẫn trong environment không tự cấp quyền mở đối tượng tại đường dẫn đó.
3. Kiểm tra quyền đi qua đường dẫn và đọc worker.toml trong danh tính, góc nhìn và policy của ứng dụng. Chỉ cấp phạm vi cần thiết.
4. Không. Đó là mở rộng quyền không được dữ kiện yêu cầu và có thể làm mất kiểm soát cấu hình.

### B. Biến nhìn giống shell nhưng vẫn là dữ liệu

EnvironmentFile:

```dotenv
APP_BASE=/srv/report
APP_CACHE=$APP_BASE/cache
```

ExecStart giả định:

```ini
ExecStart=/opt/report/bin/report-worker --cache ${APP_CACHE}
```

**Đề bài**

1. Giá trị cache có tự trở thành `/srv/report/cache` không?
2. Dạng có ngoặc tạo bao nhiêu đối số cho giá trị này?
3. Nếu muốn đường dẫn đầy đủ, sửa dữ liệu như thế nào?
4. Có nên source tệp chưa tin cậy để mô phỏng parser systemd không?

**Tự đối chiếu**

1. Không. EnvironmentFile không thực hiện shell variable expansion theo cách đó.
2. Một đối số chứa giá trị literal theo dữ liệu đã đọc.
3. Ghi rõ APP_CACHE=/srv/report/cache hoặc dùng cơ chế tính toán có chủ đích phù hợp.
4. Không. Source là thực thi shell, khác hành vi đọc dữ liệu của manager.

### C. Khoảng trắng làm đổi argv

Dữ liệu:

```dotenv
APP_LABEL="Night report"
APP_QUEUE=images
```

Hai mẫu riêng:

```ini
ExecStart=/opt/report/bin/report-worker --label ${APP_LABEL} --queue ${APP_QUEUE}
```

```ini
ExecStart=/opt/report/bin/report-worker --label $APP_LABEL --queue $APP_QUEUE
```

**Đề bài**

1. Mẫu đầu đưa label vào mấy đối số?
2. Trong giá trị đơn giản này, mẫu thứ hai có thể tách label ra sao?
3. Vì sao lỗi “unexpected argument report” có thể xuất hiện ở mẫu thứ hai?
4. Cách nào biểu diễn một label có khoảng trắng rõ ràng hơn?

**Tự đối chiếu**

1. Một đối số có nội dung `Night report`.
2. Thành hai đối số `Night` và `report` theo quy tắc tách của dạng đứng riêng.
3. Chương trình có thể coi `Night` là giá trị của --label, rồi không biết xử lý đối số `report` dư ra.
4. Dạng có ngoặc với biến cấu hình riêng cho một giá trị, kết hợp kiểm tra argv của ứng dụng.

### D. Binary đúng nhưng cwd không dùng được

Dữ kiện:

```text
User=svc-report
WorkingDirectory=/srv/report
ExecStart=/opt/report/bin/report-worker --queue images

Log:
Failed at step CHDIR
status=200/CHDIR
```

Binary có tồn tại, nhưng tình huống chưa cung cấp đầy đủ quyền và mount của `/srv/report`.

**Đề bài**

1. Có đủ lý do sửa ngay đường dẫn binary không?
2. Những dữ kiện nào còn thiếu?
3. Nếu đổi WorkingDirectory sang một thư mục ngẫu nhiên để service start được, có chắc đúng nghiệp vụ không?

**Tự đối chiếu**

1. Chưa. Log chỉ rõ lỗi ở bước đổi cwd; binary có thể chưa được thực thi.
2. Sự tồn tại của cwd, quyền đi qua từng thành phần, mount, góc nhìn root/namespace và policy liên quan.
3. Không. Các đường dẫn tương đối có thể trỏ sang nơi khác. Phải dùng cwd đúng thiết kế thay vì chỉ làm lỗi biến mất.

### E. Sửa env rồi chỉ daemon-reload

Dữ kiện:

- Main process đã chạy và nhận APP_QUEUE=images.
- Người vận hành đổi nội dung tệp env thành APP_QUEUE=reports.
- Đường dẫn EnvironmentFile không đổi.
- Chỉ thực hiện daemon-reload, không tạo lần thực thi mới.
- Ứng dụng trong tình huống không có cơ chế tự đọc lại tệp env.

**Đề bài**

1. Main process có tự được thay environment thành reports không?
2. Daemon-reload đã làm phần việc nào?
3. Cần chọn bước áp dụng nào và phải xét điều gì?
4. Kiểm tra kết quả bằng cách nào mà không dump secret?

**Tự đối chiếu**

1. Không.
2. Manager đọc lại định nghĩa unit; nó không viết lại khối môi trường của tiến trình đang sống.
3. Chọn cách tạo lần thực thi mới phù hợp, chẳng hạn restart khi đã hiểu shutdown, dữ liệu và khả năng phục hồi.
4. Dùng trạng thái, PID hoặc định danh lần chạy mới và log chọn lọc những giá trị không nhạy cảm cần xác nhận.

## 15. Quy trình cấu hình có thể đối chiếu

Một trình tự ngắn cho bốn trường:

1. Xác định chương trình chạy foreground, giao diện đối số và điều kiện thành công.
2. Chọn danh tính và xác nhận tài khoản/group có sẵn.
3. Phân vai quyền binary, cấu hình, cwd và dữ liệu.
4. Đặt WorkingDirectory theo cách ứng dụng dùng đường dẫn.
5. Viết EnvironmentFile bằng dữ liệu đơn giản, đúng nguồn và đúng phạm vi.
6. Dùng executable rõ ràng và đối số có cấu trúc; tránh một chuỗi tùy chọn khó tách.
7. Đọc định nghĩa hợp nhất và kiểm tra cú pháp.
8. Áp dụng ở vòng đời phù hợp rồi kiểm chứng ngữ cảnh thật.
9. Đọc kết quả chức năng và log sau start.

Một bản ghi cấu hình hữu ích:

```text
Unit và manager:
Binary/interpreter:
User, Group và các quyền cần:
WorkingDirectory:
EnvironmentFile bắt buộc/tùy chọn:
Các biến cấu hình không nhạy cảm cần có:
Danh sách đối số dự kiến:
Nguồn cấu hình chính và drop-in:
Lần thực thi được kiểm chứng:
Danh tính, cwd và argv thực tế:
Kết quả ứng dụng:
Điểm chưa xác minh:
```

## 16. Tự kiểm tra kiến thức

1. Vì sao User không tương đương mở một login shell?
2. System service đặt User nhưng không đặt WorkingDirectory có mặc nhiên ở home không?
3. Vì sao chỉ có bit executable ở binary chưa đủ để chứng minh service chạy được?
4. Ai đọc EnvironmentFile và ai mở tệp cấu hình mà ứng dụng nhận qua đối số?
5. Vì sao không dùng export, source hoặc command substitution như một script trong EnvironmentFile?
6. Môi trường của tiến trình cũ có tự đổi sau daemon-reload không?
7. ExecStart thông thường có tự hiểu pipe và redirection của Bash không?
8. Dạng biến có ngoặc khác dạng đứng riêng ở cách tạo đối số như thế nào?
9. Vì sao một script tồn tại vẫn có thể gặp lỗi EXEC?
10. Những bằng chứng nào xác nhận cấu hình đã trở thành đúng môi trường chạy?

Kỹ năng cốt lõi là mô tả được **danh tính, cwd, môi trường và argv của lần thực thi thật**. Khi bốn phần này được cấu hình và kiểm chứng rõ, bạn có thể giải thích khác biệt giữa “chạy được trong terminal” và “chạy đúng như một service”.
