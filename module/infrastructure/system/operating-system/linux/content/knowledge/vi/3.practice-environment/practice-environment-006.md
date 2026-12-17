# Sử dụng WSL để thực hành Linux và nhận biết giới hạn so với máy ảo

WSL giúp người dùng Windows mở một môi trường Ubuntu và sử dụng công cụ Linux mà không phải tự tạo một máy ảo theo quy trình truyền thống. Môi trường này rất thuận tiện để học shell, thao tác tệp, quản lý gói và phát triển phần mềm. Tuy nhiên, cách WSL khởi động, dùng nhân, lưu trữ và kết nối mạng có những đặc điểm cần nhận diện trước khi áp dụng bài quản trị máy chủ.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Môi trường thực hành**, giúp bạn dùng WSL đúng mục tiêu và chọn máy ảo khi bài học cần môi trường đầy đủ cho kernel, Netplan, cài đặt hoặc phục hồi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt WSL, bản Ubuntu bên trong WSL và ứng dụng terminal.
- Nhận diện khác biệt cơ bản giữa WSL 1 và WSL 2.
- Cài hoặc mở một bản Ubuntu trên WSL và kiểm tra môi trường thực tế.
- Đặt tệp thực hành vào hệ thống tệp phù hợp.
- Kiểm tra trạng thái systemd thay vì giả định mọi WSL đều giống nhau.
- Chọn bài có thể thực hành trên WSL và bài cần máy ảo độc lập.

Các tính năng WSL phụ thuộc phiên bản Windows, phiên bản WSL, chế độ WSL của bản phân phối và cấu hình. Khi màn hình hoặc lệnh không khớp ví dụ, kiểm tra những yếu tố đó trước khi thay cấu hình.

## 2. WSL không phải tên của một shell

**Windows Subsystem for Linux**, viết tắt WSL, cung cấp môi trường chạy các bản phân phối Linux trên Windows. Ubuntu là bản phân phối bên trong môi trường đó. Bash là một shell có thể chạy trong Ubuntu; Windows Terminal là một ứng dụng có thể hiển thị phiên Bash, PowerShell và các phiên khác.

```text
Windows
  |
  +-- Windows Terminal hoặc ứng dụng hiển thị khác
  |       |
  |       +-- PowerShell: lệnh quản lý WSL từ phía Windows
  |       |
  |       +-- Ubuntu: shell và chương trình Linux
  |
  +-- WSL: cơ chế tích hợp và quản lý môi trường Linux
```

Cùng một cửa sổ có tab PowerShell và tab Ubuntu không có nghĩa hai tab dùng cùng cú pháp. Lệnh `Get-ChildItem` thuộc PowerShell; `ls` trong Ubuntu được shell Linux phân giải theo môi trường của nó.

Khi thực hành, hãy ghi rõ lệnh chạy ở phía nào. Sự nhầm lẫn này gây ra nhiều lỗi dễ tránh: nhập lệnh Linux vào PowerShell, dùng đường dẫn Windows ở nơi chương trình cần đường dẫn Linux hoặc cho rằng cập nhật một phía sẽ tự cập nhật phía còn lại.

## 3. Phân biệt WSL 1 và WSL 2

WSL 1 dùng một lớp tương thích chuyển các lời gọi hệ thống Linux sang môi trường Windows. WSL 2 chạy một nhân Linux trong máy ảo nhẹ do WSL quản lý. Khác biệt kiến trúc dẫn đến khác biệt về khả năng và hành vi, nên không thể đánh giá một bài thực hành chỉ từ chữ “WSL”. [So sánh WSL 1 và WSL 2 của Microsoft](https://learn.microsoft.com/en-us/windows/wsl/compare-versions).

| Nội dung | WSL 1 | WSL 2 |
|---|---|---|
| Mô hình nền tảng | Lớp tương thích | Nhân Linux trong môi trường ảo hóa được quản lý |
| systemd | Không có hỗ trợ như WSL 2 | Có hỗ trợ trên phiên bản và cấu hình phù hợp |
| Snap trên Ubuntu | Không phù hợp cho tuyến thực hành Snap | Có thể dùng khi các điều kiện hỗ trợ đã được đáp ứng |
| Cách kiểm tra | Đọc cột VERSION trong danh sách WSL | Đọc cùng cột, phải là 2 cho bài dùng WSL 2 |

Ubuntu khuyến nghị WSL 2 cho phần lớn trường hợp sử dụng hiện tại và mô tả hỗ trợ systemd, Snap theo phiên bản này. WSL 1 vẫn có những bối cảnh riêng, nhưng không phải môi trường chuẩn cho mọi bài quản trị của module. [So sánh WSL dành cho Ubuntu](https://ubuntu.com/wsl/docs/stable/explanation/compare-wsl-versions/).

Một máy ảo nhẹ được quản lý bên dưới không đồng nghĩa trải nghiệm quản trị của WSL giống một máy Ubuntu khởi động từ ISO. Bạn không tự chọn mọi thiết bị ảo, firmware và chuỗi boot theo cùng cách như VirtualBox hoặc KVM.

## 4. Chuẩn bị và cài Ubuntu trên WSL

### 4.1. Kiểm tra phía Windows trước

Trên máy Windows mà bạn được phép cài công cụ học tập, mở PowerShell và đọc trạng thái:

```powershell
wsl --status
wsl --version
wsl --list --verbose
```

Các lệnh có thể cho biết phiên bản WSL, cấu hình chung và những bản phân phối đã cài. Trên bản WSL cũ, một số tùy chọn có thể chưa tồn tại. Hãy đọc `wsl --help` và hướng dẫn chính thức theo phiên bản trước khi kết luận hệ thống bị lỗi. [Các lệnh WSL cơ bản](https://learn.microsoft.com/en-us/windows/wsl/basic-commands).

Kiểm tra thêm phiên bản Windows và khả năng ảo hóa của máy. Nếu Windows hiện đang chạy trong máy ảo, WSL 2 còn phụ thuộc điều kiện ảo hóa lồng nhau do môi trường bên ngoài cung cấp. Máy tổ chức quản lý có thể có chính sách riêng cho tính năng ảo hóa và nguồn cài phần mềm.

### 4.2. Cài khi chưa có WSL

Theo tuyến cài đặt được Microsoft hỗ trợ trên Windows phù hợp, mở PowerShell với quyền quản trị khi cần và chạy:

```powershell
wsl --install
```

Lệnh cài các thành phần cần thiết và mặc định cài Ubuntu trong điều kiện được tài liệu mô tả. Nếu được yêu cầu khởi động lại Windows, lưu công việc rồi thực hiện. Không tắt các tính năng bảo vệ chỉ để cố vượt qua một lỗi chưa xác định. [Cài WSL trên Windows](https://learn.microsoft.com/en-us/windows/wsl/install).

Nếu WSL đã có và bạn muốn chọn dòng Ubuntu cụ thể, trước hết đọc danh sách:

```powershell
wsl --list --online
```

Ví dụ, nếu danh sách thực tế có `Ubuntu-24.04` và đây là dòng LTS bạn chọn cho lab:

```powershell
wsl --install -d Ubuntu-24.04
```

Tên trong lệnh phải là tên được danh sách công bố. Không cài thêm một bản trùng mục đích nếu môi trường học đã có sẵn. Ubuntu cung cấp các cách cài và các dòng phát hành dành cho WSL; cần phân biệt tên đăng ký môi trường với chuỗi phiên bản hệ điều hành bên trong nó. [Cài Ubuntu trên WSL 2](https://ubuntu.com/wsl/docs/stable/howto/install-ubuntu-wsl2/).

### 4.3. Khởi tạo người dùng Linux

Mở bản Ubuntu vừa cài và làm theo hướng dẫn tạo tài khoản Linux. Tài khoản và mật khẩu này thuộc môi trường Ubuntu, không bắt buộc cùng tên hoặc cùng mật khẩu với tài khoản Windows.

Khi nhập mật khẩu trong terminal Linux, màn hình có thể không hiển thị ký tự; đây là hành vi thông thường. Tạo mật khẩu bạn có thể quản lý, không đưa nó vào báo cáo bài tập.

Sau khi hoàn tất, quay về PowerShell và kiểm tra:

```powershell
wsl --list --verbose
```

Ghi đúng tên môi trường và cột `VERSION`. Số `2` ở đây là chế độ WSL, không phải Ubuntu phiên bản 2 và cũng không phải số phiên bản của ứng dụng WSL.

## 5. Mở đúng bản Ubuntu và khảo sát môi trường

Ví dụ với tên đã kiểm tra là `Ubuntu-24.04`, từ PowerShell:

```powershell
wsl --distribution Ubuntu-24.04
```

Trong Ubuntu, chạy:

```bash
cd ~
pwd
whoami
cat /etc/os-release
uname -r
dpkg --print-architecture
ps -p 1 -o comm=
```

Các kết quả trả lời những câu hỏi khác nhau:

- `pwd`: thư mục đang làm việc.
- `whoami`: người dùng Linux hiện tại.
- `os-release`: bản phân phối và bản phát hành trong môi trường Ubuntu.
- `uname -r`: nhân mà môi trường đang dùng.
- dpkg: kiến trúc gói chính của môi trường Ubuntu.
- `ps`: tên chương trình tại PID 1, có ích khi kiểm tra init.

Trong WSL 2, nhân không được chọn theo quy trình cài một gói kernel Ubuntu rồi boot bằng GRUB như máy Ubuntu độc lập. Ubuntu ghi nhận nhân dùng trong WSL do Microsoft duy trì. [Các bản Ubuntu và nhân trong WSL](https://ubuntu.com/wsl/docs/stable/reference/distributions/).

Vì vậy, chuỗi nhân có dấu hiệu WSL không mâu thuẫn với việc `os-release` nhận diện Ubuntu. Hai nguồn mô tả hai lớp của môi trường.

## 6. Đặt tệp Linux vào đúng nơi

Khi làm việc bằng công cụ Linux, nên đặt dự án và tệp thực hành trong hệ thống tệp Linux, chẳng hạn dưới thư mục home. Ổ Windows thường được gắn qua các đường dẫn như `/mnt/c`; việc đi qua ranh giới hệ thống tệp có thể ảnh hưởng hiệu năng và ngữ nghĩa. [Làm việc giữa hệ thống tệp Windows và Linux](https://learn.microsoft.com/en-us/windows/wsl/filesystems).

Ví dụ trong Ubuntu:

```bash
mkdir -p ~/linux-lab/wsl-basics
cd ~/linux-lab/wsl-basics
printf '%s\n' 'Hello from Ubuntu on WSL' > hello.txt
ls -l hello.txt
cat hello.txt
```

Đây là thay đổi nhỏ trong thư mục lab của người dùng. Tệp sẽ được tạo mới hoặc nội dung cũ của `hello.txt` bị thay thế nếu bạn đã dùng cùng đường dẫn trước đó; chọn tên khác nếu muốn giữ phiên bản cũ.

### Truy cập tệp từ Windows

Có thể mở thư mục hiện tại bằng:

```bash
explorer.exe .
```

Hoặc dùng đường truy cập WSL được Windows cung cấp. Dùng cách tích hợp đã được hỗ trợ để làm việc với tệp; không sửa trực tiếp những tệp lưu trữ nội bộ của bản phân phối trong các thư mục quản lý ứng dụng của Windows.

### Những bài về quyền cần môi trường tệp phù hợp

Khi học owner, group, quyền và liên kết, hãy thực hành trong thư mục Linux của bản Ubuntu. Tệp nằm trên một ổ Windows được gắn có thể chịu quy tắc quyền, metadata và phân biệt chữ hoa chữ thường khác với hệ thống tệp Linux thông thường.

Nếu `chmod` trên một đường dẫn `/mnt/c/...` cho kết quả khác bài mẫu, kiểm tra loại hệ thống tệp và tùy chọn mount trước. Không dùng thay đổi quyền hàng loạt trên thư mục Windows để cố làm kết quả giống một ví dụ Linux.

## 7. systemd và dịch vụ: kiểm tra thay vì đoán

WSL 2 trên các phiên bản phù hợp có hỗ trợ systemd. Một số ảnh Ubuntu hiện dùng systemd mặc định, nhưng một môi trường cũ, được nhập từ tệp hoặc có cấu hình khác có thể không giống vậy. Kiểm tra PID 1 trước:

```bash
ps -p 1 -o comm=
```

Nếu kết quả là `systemd`, có thể khảo sát:

```bash
systemctl list-units --type=service --state=running --no-pager
```

Nếu báo hệ thống không khởi động bằng systemd, không cần thêm `sudo` để lặp cùng câu hỏi. Hãy kiểm tra chế độ WSL, phiên bản WSL và cấu hình khởi động. [Dùng systemd với WSL](https://learn.microsoft.com/en-us/windows/wsl/systemd).

### Khi cần bật systemd trong môi trường lab tương thích

Trước hết xác minh bản WSL 2 và các gói cần thiết theo tài liệu. Nếu cấu hình hiện chưa bật, mở `/etc/wsl.conf` bằng trình soạn thảo có quyền phù hợp, giữ các thiết lập đã có và thêm hoặc điều chỉnh đúng section:

```ini
[boot]
systemd=true
```

Không ghi đè toàn bộ tệp chỉ để thêm hai dòng này, và không tạo nhiều section trùng nhau theo thói quen sao chép. Để cấu hình được áp dụng cần kết thúc rồi khởi động lại môi trường WSL theo hướng dẫn.

Có thể dùng lệnh sau từ PowerShell sau khi đã lưu công việc của **mọi bản WSL đang chạy**:

```powershell
wsl --shutdown
```

Lệnh dừng tất cả bản phân phối đang chạy và máy ảo tiện ích WSL 2; nó có thể ngắt công việc Linux khác đang diễn ra. Mở lại đúng Ubuntu rồi kiểm tra PID 1 và dịch vụ. `/etc/wsl.conf` là cấu hình theo bản phân phối, còn `.wslconfig` ở phía hồ sơ Windows có phạm vi cấu hình khác. [Cấu hình nâng cao WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config).

Việc có systemd không biến WSL thành một máy chủ độc lập luôn hoạt động. Vòng đời WSL vẫn chịu ảnh hưởng của Windows và các thao tác quản lý WSL. Khi thực hành dịch vụ, ghi lại điều kiện môi trường thay vì suy tính sẵn sàng như máy chủ riêng.

## 8. Quản lý gói và tách các lớp cập nhật

Trong Ubuntu trên WSL, APT vẫn quản lý các gói Ubuntu. Có thể làm mới chỉ mục và đọc thông tin gói:

```bash
sudo apt update
apt-cache policy bash
```

Cần tách những công việc sau:

| Công việc | Lớp liên quan |
|---|---|
| Cập nhật gói bằng APT | Phần mềm trong bản Ubuntu |
| Cập nhật WSL từ phía Windows | Công cụ và thành phần WSL theo cơ chế cài đặt |
| Chuyển một bản phân phối từ WSL 1 sang WSL 2 | Kiến trúc chạy môi trường đó |
| Nâng cấp Ubuntu LTS | Chuyển dòng bản phát hành của Ubuntu |

Không có một thao tác đơn lẻ tự thực hiện cả bốn việc. Ví dụ, `wsl --update` không đồng nghĩa Ubuntu đã chuyển sang LTS kế tiếp. Việc chuyển WSL 1 thành WSL 2 cũng không phải cách nâng cấp phiên bản Ubuntu.

Với Snap, trước hết xác nhận WSL 2, systemd và môi trường snapd phù hợp. Không dùng kết luận cũ rằng “WSL không chạy được Snap” cho mọi máy hiện tại; cũng không mặc định cài một gói Snap trên bất kỳ WSL nào đều thành công.

Nâng cấp Ubuntu trên WSL cần tài liệu dành cho môi trường đó, bản sao dữ liệu và kiểm tra tương thích ứng dụng. Bài này chỉ khảo sát; không yêu cầu bắt đầu một nâng cấp LTS hoặc chuyển kiến trúc WSL để làm cho báo cáo giống máy khác. [Nâng cấp Ubuntu trên WSL](https://ubuntu.com/wsl/docs/stable/howto/upgrade-ubuntu/).

## 9. Mạng WSL cần được đọc theo chế độ

WSL 2 có thể dùng các mô hình mạng khác nhau tùy phiên bản và cấu hình, gồm NAT và mirrored networking trên những môi trường hỗ trợ. Quan hệ truy cập giữa Windows, Ubuntu và LAN vì vậy cần được xác định trước khi áp dụng một địa chỉ hoặc cách chuyển tiếp cổng. [Mạng trong WSL](https://learn.microsoft.com/en-us/windows/wsl/networking).

Trong Ubuntu, có thể đọc:

```bash
ip -brief address
ip route
cat /etc/resolv.conf
```

Đây là bằng chứng về mạng hiện tại, không phải chỉ dẫn sửa tệp. Cấu hình DNS và một số thông tin mạng có thể được môi trường WSL tạo hoặc quản lý. Không sửa Netplan hoặc xóa tệp DNS chỉ vì bạn nhớ một cách làm từ máy Ubuntu độc lập.

Khi chẩn đoán kết nối, phân biệt:

1. Ứng dụng có chạy và đang lắng nghe đúng địa chỉ không?
2. Bạn kết nối từ Ubuntu, từ Windows hay từ một máy khác trong LAN?
3. Chế độ mạng WSL và lớp tường lửa liên quan cho phép đường đó không?
4. Lỗi nằm ở DNS, tuyến mạng hay dịch vụ đích?

Truy cập được ứng dụng Linux qua localhost từ Windows không chứng minh máy khác trong LAN cũng truy cập được. Tương tự, một địa chỉ IP ghi lại ở phiên trước không bảo đảm vẫn phù hợp sau khi WSL được khởi động lại.

Với bài cần tạo nhiều card mạng, thử Netplan, cố tình làm mất SSH hoặc mô phỏng một máy chủ trên subnet riêng, hãy dùng máy ảo có console và mạng ảo được cấu hình rõ. Bạn sẽ quan sát được phạm vi tác động đúng với bài quản trị máy chủ.

## 10. Chọn WSL hay máy ảo cho từng mục tiêu

| Mục tiêu học | WSL phù hợp đến đâu? | Khi nên dùng máy ảo độc lập |
|---|---|---|
| Shell, đường dẫn, xử lý văn bản | Phù hợp | Khi bài đòi hỏi bối cảnh hệ thống khác cụ thể |
| Quyền tệp và liên kết | Phù hợp trong hệ thống tệp Linux của môi trường | Khi cần phân vùng, nhiều hệ thống tệp hoặc cấu hình lưu trữ riêng |
| APT và tra gói | Phù hợp cho phần lớn thao tác theo phạm vi gói | Khi thử thay đổi nền tảng có nguy cơ làm hỏng hệ thống lab |
| systemd, nhật ký và dịch vụ | Phù hợp có điều kiện với WSL 2 và cấu hình tương ứng | Khi cần mô phỏng đầy đủ vòng khởi động và phục hồi dịch vụ |
| Snap | Có thể thực hành khi điều kiện hỗ trợ đáp ứng | Khi bài yêu cầu hành vi máy Ubuntu chuẩn để so sánh |
| Cài từ ISO, chọn đĩa và phân vùng | Không đại diện cho quy trình máy độc lập | Dùng máy ảo với đĩa ảo mới |
| GRUB, chọn nhân Ubuntu lúc boot | Không tương đương | Dùng máy ảo có chuỗi boot phù hợp |
| Netplan và nhiều giao diện | Mạng do WSL quản lý tạo khác biệt đáng kể | Dùng máy ảo có mạng và console riêng |
| Nâng cấp LTS | Có quy trình riêng dành cho WSL | Dùng máy ảo khi mục tiêu là nâng cấp, boot và phục hồi máy chủ đầy đủ |

Máy ảo cũng có giới hạn so với phần cứng thật: guest nhìn thấy thiết bị ảo và tài nguyên được cấp. Điểm chọn lựa là môi trường nào cung cấp được các điều kiện mà bài tập đang muốn bạn quan sát.

WSL không phải một vùng tách biệt hoàn toàn khỏi dữ liệu Windows. Theo cấu hình, môi trường có thể truy cập ổ Windows và gọi chương trình Windows. Vì vậy, hãy thực hành trong thư mục lab và xác nhận đường dẫn trước các lệnh thay đổi tệp.

## 11. Vòng đời và lưu giữ dữ liệu

Đóng một cửa sổ terminal thường chỉ kết thúc phiên tương tác đó; không nên từ đó suy rằng mọi tiến trình của bản WSL đã dừng. Ngược lại, một thao tác dừng WSL hoặc khởi động lại Windows có thể ngắt các công việc đang chạy trong Linux.

Khi cần ghi nhận trạng thái nền, lưu trước dữ liệu ứng dụng và xác nhận đường dẫn tệp. WSL có khả năng export bản phân phối; tuy nhiên, cần phân biệt phạm vi hệ thống tệp Ubuntu được xuất với dữ liệu nằm trên các ổ Windows được gắn bên ngoài.

Một bản export không tự thay thế kế hoạch sao lưu cơ sở dữ liệu đang chạy. Cần bảo đảm ứng dụng đã ghi dữ liệu nhất quán hoặc đã dùng cơ chế sao lưu thích hợp trước khi tạo bản lưu môi trường.

Không dùng việc hủy đăng ký bản phân phối như một thao tác “khởi động lại”. Hủy đăng ký có thể xóa dữ liệu của bản đó; bài này không yêu cầu thực hiện. Khi cần khôi phục một lab, dùng một phương án đã được chuẩn bị và kiểm tra trước.

## 12. Bài thực hành nhận diện môi trường

### Đề bài

Trên một máy Windows có Ubuntu trên WSL, thực hiện các phần sau:

1. Từ PowerShell, đọc danh sách bản phân phối, chế độ WSL của bản đang dùng và phiên bản công cụ WSL nếu được hỗ trợ.
2. Mở đúng bản Ubuntu; đọc hệ điều hành, nhân, kiến trúc gói và PID 1.
3. Tạo một tệp văn bản trong `~/linux-lab/wsl-basics` và đọc lại nội dung.
4. Xác định thư mục thực hành đang thuộc hệ thống tệp Linux hay một ổ Windows được gắn.
5. Nếu systemd đang chạy, liệt kê dịch vụ đang hoạt động. Nếu chưa, ghi nguyên nhân cần kiểm tra; không bắt buộc đổi cấu hình để hoàn thành phần nhận diện.
6. Chọn một bài kernel hoặc Netplan của module và giải thích phần nào cần chuyển sang máy ảo.

### Mẫu kết quả

| Trường | Kết quả do người học điền |
|---|---|
| Phiên bản Windows và WSL | ... |
| Tên bản phân phối được đăng ký | ... |
| Chế độ WSL 1 hoặc 2 | ... |
| Ubuntu bên trong | ... |
| Nhân đang dùng | ... |
| Kiến trúc gói | ... |
| PID 1 | ... |
| Thư mục lab và loại vị trí lưu | ... |
| Bài có thể tiếp tục trong WSL | ... |
| Bài cần máy ảo và lý do | ... |

### Tự đối chiếu

Không có một chuỗi phiên bản cố định làm đáp án cho mọi máy. Kết quả đúng cần nhất quán với môi trường thực tế và bạn giải thích được mỗi field.

Ví dụ, Ubuntu nhận diện một dòng LTS còn `uname` cho thấy nhân WSL là kết quả có thể hợp lý. Cột `VERSION` bằng `2` trong danh sách Windows không thay thế `VERSION_ID` của Ubuntu. PID 1 không phải systemd cần được xem trong bối cảnh cấu hình WSL, không tự kết luận rằng Linux không hỗ trợ dịch vụ.

Một quyết định phù hợp cho bài thay kernel và chọn nhân ở GRUB là chuyển sang máy ảo Ubuntu. Một bài đọc man, dùng đường ống hoặc tìm gói bằng APT có thể tiếp tục trong WSL với các điều kiện của nó đã được ghi nhận.

## 13. Các nhầm lẫn cần tránh

- Coi Windows Terminal là WSL hoặc là Bash.
- Nhầm phiên bản ứng dụng WSL, chế độ WSL 1/2 và phiên bản Ubuntu.
- Kết luận mọi WSL đều không có systemd hoặc mọi WSL đều đã bật systemd.
- Coi nhân của WSL là nhân Ubuntu được quản lý qua cùng quy trình GRUB và APT của một máy độc lập.
- Áp dụng kết quả quyền tệp trên ổ Windows cho mọi hệ thống tệp Linux.
- Sửa Netplan trong WSL rồi suy kết quả cho mạng của máy chủ Ubuntu.
- Coi việc đóng terminal là bảo đảm dừng toàn bộ môi trường.
- Coi WSL là ranh giới ngăn mọi thao tác ảnh hưởng tệp Windows.

WSL giúp giảm công sức khởi đầu để học và dùng nhiều công cụ Linux. Mỗi khi bài tập chuyển từ sử dụng công cụ sang thay đổi boot, kernel, phân vùng hoặc kiến trúc mạng của một máy chủ, hãy kiểm tra lại môi trường cần thiết và chuyển sang máy ảo khi đó là cách quan sát đúng mục tiêu.