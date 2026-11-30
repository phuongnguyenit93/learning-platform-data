# Tiến trình là gì và hệ điều hành cần lưu những thông tin nào

Khi một máy tính chạy nhiều chương trình cùng lúc, hệ điều hành phải biết chương trình nào đang chạy, chương trình nào đang chờ, mỗi chương trình được phép dùng tài nguyên nào và cần tiếp tục thực thi từ đâu sau khi CPU chuyển sang công việc khác. Hệ điều hành giải quyết bài toán đó bằng cách quản lý **tiến trình** (*process*) cùng các luồng thực thi bên trong tiến trình.

Tiến trình là một trong những khái niệm trung tâm của hệ điều hành. Nó kết nối việc thực thi lệnh của CPU với bộ nhớ, thiết bị vào/ra, cơ chế bảo vệ và lập lịch. Hiểu tiến trình giúp giải thích vì sao nhiều ứng dụng có thể cùng hoạt động, vì sao một ứng dụng bị treo không nhất thiết làm dừng toàn bộ máy tính, và vì sao hệ điều hành cần lưu một lượng lớn trạng thái khi CPU đổi từ công việc này sang công việc khác.

## 1. Chương trình và tiến trình khác nhau như thế nào?

**Chương trình** (*program*) là tập hợp lệnh và dữ liệu được lưu dưới dạng tệp, chẳng hạn một ứng dụng soạn thảo văn bản trên ổ đĩa. Bản thân tệp chương trình chưa phải là một hoạt động đang diễn ra.

**Tiến trình** (*process*) là một thể hiện của chương trình đang được thực thi, cùng với trạng thái và các tài nguyên mà hệ điều hành cấp cho thể hiện đó. Khi người dùng mở ứng dụng, hệ điều hành tạo hoặc khởi chạy một tiến trình, thiết lập không gian địa chỉ, chuẩn bị tài nguyên cần thiết và đưa tiến trình vào hệ thống lập lịch.

Một chương trình có thể tạo ra nhiều tiến trình. Ví dụ, mở hai cửa sổ của một ứng dụng có thể tạo hai tiến trình riêng, tùy cách ứng dụng được thiết kế. Mỗi tiến trình có mã chương trình giống nhau nhưng có thể có dữ liệu, trạng thái thực thi và tài nguyên riêng. Vì vậy, lỗi dữ liệu trong một tiến trình không mặc nhiên làm thay đổi dữ liệu của tiến trình còn lại.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Chương trình | Tệp chứa mã lệnh và dữ liệu tĩnh | Tệp thực thi của trình duyệt |
| Tiến trình | Một lần thực thi chương trình với trạng thái và tài nguyên cụ thể | Trình duyệt đang chạy với một PID |
| Luồng (*thread*) | Một luồng điều khiển thực thi bên trong tiến trình | Luồng giao diện, luồng xử lý mạng |

Tiến trình thường là đơn vị mà hệ điều hành dùng để cô lập không gian địa chỉ và quản lý nhiều loại tài nguyên. Luồng là đơn vị thực thi mà bộ lập lịch có thể phân phối lên CPU. Một tiến trình có thể chỉ có một luồng hoặc có nhiều luồng.

### Tiến trình và luồng

Các luồng thuộc cùng một tiến trình thường chia sẻ mã chương trình, vùng dữ liệu, heap và các tài nguyên cấp tiến trình như tệp đang mở. Tuy nhiên, mỗi luồng có trạng thái thực thi riêng: bộ đếm chương trình, các thanh ghi CPU, ngăn xếp và trạng thái lập lịch.

Chia sẻ bộ nhớ giúp các luồng trao đổi dữ liệu nhanh, nhưng cũng tạo ra yêu cầu đồng bộ. Nếu hai luồng cùng cập nhật một biến mà không có cơ chế phối hợp phù hợp, kết quả có thể phụ thuộc vào thứ tự chạy của chúng. Đây là lý do quản lý tiến trình luôn gắn với quản lý luồng và đồng bộ.

```text
Tiến trình A
├── Không gian địa chỉ chung
│   ├── Mã chương trình
│   ├── Dữ liệu và heap
│   └── Các vùng bộ nhớ được ánh xạ
├── Tài nguyên chung: tệp mở, socket, thư mục làm việc...
├── Luồng 1: bộ đếm lệnh, thanh ghi, stack riêng
└── Luồng 2: bộ đếm lệnh, thanh ghi, stack riêng
```

Sơ đồ trên mô tả mô hình khái niệm. Chi tiết tổ chức cấu trúc dữ liệu phụ thuộc hệ điều hành, nhưng sự phân biệt giữa tài nguyên chung của tiến trình và trạng thái riêng của từng luồng là nền tảng quan trọng.

## 2. Vì sao hệ điều hành cần quản lý tiến trình?

Hệ điều hành quản lý tiến trình để nhiều công việc có thể cùng tồn tại và sử dụng CPU, bộ nhớ, thiết bị một cách có kiểm soát.

- **Chia sẻ CPU:** CPU thường chỉ thực thi một luồng trên mỗi lõi tại một thời điểm. Bộ lập lịch luân phiên các luồng để tạo khả năng đáp ứng và khai thác CPU hiệu quả.
- **Cô lập và bảo vệ:** mỗi tiến trình có không gian địa chỉ ảo và quyền truy cập tài nguyên được kiểm soát. Một tiến trình thông thường không thể tùy ý đọc hoặc ghi bộ nhớ riêng của tiến trình khác.
- **Quản lý tài nguyên:** hệ điều hành theo dõi bộ nhớ, tệp, socket, thiết bị và các đối tượng mà tiến trình đang sử dụng để cấp phát, thu hồi và kiểm tra quyền truy cập.
- **Phối hợp công việc:** tiến trình có thể trao đổi thông tin qua cơ chế giao tiếp liên tiến trình (*IPC*) như pipe, socket, hàng đợi thông điệp hoặc bộ nhớ chia sẻ.
- **Theo dõi vòng đời:** hệ điều hành cần biết tiến trình được tạo khi nào, tiến trình nào là cha, tiến trình đã kết thúc hay chưa và mã kết thúc là gì.

Tiến trình vì thế là một ranh giới quản lý quan trọng, nhưng không phải mọi hệ điều hành đều tổ chức mọi tài nguyên theo cùng một cách. Một số tài nguyên được gắn trực tiếp với tiến trình; một số khác được quản lý bởi đối tượng kernel riêng rồi được tiến trình tham chiếu.

## 3. Vòng đời và trạng thái của tiến trình

Một tiến trình thay đổi trạng thái trong suốt vòng đời. Mô hình cơ bản thường gồm các trạng thái sau:

| Trạng thái | Ý nghĩa |
|---|---|
| Mới (*new*) | Tiến trình đang được tạo và khởi tạo tài nguyên |
| Sẵn sàng (*ready*) | Đã đủ điều kiện chạy và đang chờ được cấp CPU |
| Đang chạy (*running*) | Một luồng của tiến trình đang được CPU thực thi |
| Chờ (*waiting/blocked*) | Tiến trình hoặc luồng đang đợi sự kiện, chẳng hạn thao tác vào/ra hoàn tất |
| Kết thúc (*terminated*) | Tiến trình đã hoàn thành hoặc bị chấm dứt; hệ điều hành đang thu hồi hoặc hoàn tất việc thu hồi tài nguyên |

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: Khởi tạo xong
    Ready --> Running: Được cấp CPU
    Running --> Ready: Hết lát thời gian / bị thu hồi CPU
    Running --> Waiting: Chờ I/O hoặc sự kiện
    Waiting --> Ready: Sự kiện hoàn tất
    Running --> Terminated: Thoát hoặc bị kết thúc
    Terminated --> [*]
```

Ví dụ, khi một ứng dụng yêu cầu đọc dữ liệu từ đĩa, luồng thực hiện yêu cầu có thể chuyển sang trạng thái chờ. CPU được trao cho một luồng sẵn sàng khác. Khi dữ liệu đọc xong và hệ điều hành nhận được thông báo hoàn tất, luồng đang chờ có thể trở lại hàng đợi sẵn sàng.

Đây là mô hình khái quát để hiểu luồng điều khiển. Hệ điều hành thực tế có thể chia nhỏ hoặc đặt tên trạng thái khác nhau; một số hệ thống còn có trạng thái tạm dừng (*suspended*). Với tiến trình đa luồng, các luồng trong cùng một tiến trình có thể ở những trạng thái khác nhau tại cùng một thời điểm.

## 4. Hệ điều hành cần lưu những thông tin nào?

Để quản lý và khôi phục hoạt động của tiến trình, hệ điều hành phải duy trì một tập hợp thông tin quản lý. Trong giáo trình hệ điều hành, tập hợp này thường được mô tả bằng **khối điều khiển tiến trình** (*Process Control Block – PCB*).

PCB là mô hình khái niệm cho thông tin mà kernel cần để quản lý tiến trình. Không nên hiểu rằng mọi byte dữ liệu của tiến trình đều được chép vào một cấu trúc PCB duy nhất. Mã chương trình, dữ liệu trong RAM, bảng trang, đối tượng tệp và trạng thái từng luồng có thể nằm ở các vùng nhớ hoặc cấu trúc kernel khác nhau; PCB hoặc cấu trúc tương ứng lưu các trường cần thiết và tham chiếu đến những đối tượng đó.

| Nhóm thông tin | Dữ liệu hệ điều hành cần quản lý | Mục đích |
|---|---|---|
| Định danh và quan hệ | PID, PID của tiến trình cha (PPID), người dùng và nhóm sở hữu, quan hệ cha–con, nhóm tiến trình hoặc phiên | Phân biệt tiến trình, tra cứu, gửi tín hiệu và quản lý vòng đời |
| Trạng thái | Trạng thái hiện tại, lý do chờ hoặc sự kiện đang đợi | Quyết định tiến trình có đủ điều kiện chạy hay không |
| Ngữ cảnh CPU của luồng | Bộ đếm chương trình, con trỏ ngăn xếp, thanh ghi đa dụng, cờ trạng thái và các thanh ghi cần thiết khác | Tiếp tục thực thi đúng vị trí sau khi CPU chuyển sang luồng khác |
| Lập lịch | Độ ưu tiên, chính sách lập lịch, thông tin hàng đợi, thời điểm hoặc ngân sách CPU, mức độ phù hợp với lõi CPU | Chọn luồng nào được chạy tiếp và trong bao lâu |
| Bộ nhớ | Tham chiếu đến không gian địa chỉ, bảng trang, các vùng ánh xạ, quyền truy cập và thông tin bộ nhớ liên quan | Dịch địa chỉ ảo, bảo vệ vùng nhớ và quản lý cấp phát |
| Tài nguyên và vào/ra | Bảng mô tả tệp hoặc handle, socket, pipe, thư mục làm việc, thiết bị và các đối tượng kernel đang dùng | Theo dõi quyền sở hữu, chia sẻ và thu hồi tài nguyên |
| Giao tiếp và sự kiện | Tín hiệu, trạng thái IPC, thông tin đồng bộ và các sự kiện đang chờ xử lý | Hỗ trợ phối hợp giữa tiến trình và xử lý sự kiện bất đồng bộ |
| Bảo mật | Danh tính người dùng/nhóm, quyền, capability hoặc thông tin kiểm soát truy cập tương đương | Kiểm tra tiến trình được phép làm gì và truy cập tài nguyên nào |
| Thống kê và vòng đời | Thời điểm tạo, thời gian CPU đã dùng, giới hạn tài nguyên, trạng thái thoát và mã thoát | Giám sát, tính toán mức sử dụng và thông báo kết quả cho tiến trình cha |

Các trường cụ thể và cách tổ chức phụ thuộc hệ điều hành. Một số thông tin được lưu ở mức tiến trình, một số ở mức luồng, và một số nằm trong đối tượng kernel dùng chung. Bảng trên mô tả các nhóm thông tin về mặt chức năng.

### 4.1. Định danh và quan hệ giữa các tiến trình

Mỗi tiến trình cần một định danh để hệ điều hành và các công cụ quản trị có thể tham chiếu đến nó. Trên nhiều hệ điều hành kiểu Unix, định danh này được gọi là **PID** (*Process ID*). **PPID** (*Parent Process ID*) cho biết PID của tiến trình cha.

Quan hệ cha–con hình thành cây tiến trình. Chẳng hạn, một trình thông dịch lệnh có thể tạo tiến trình con để chạy chương trình người dùng. Tiến trình cha có thể chờ tiến trình con kết thúc và đọc mã thoát của nó. Một số hệ điều hành còn quản lý nhóm tiến trình, phiên đăng nhập hoặc không gian tên để tổ chức các tiến trình theo mục đích quản trị.

### 4.2. Ngữ cảnh thực thi của CPU

Khi một luồng đang chạy bị ngắt, hết lát thời gian hoặc phải chờ một sự kiện, hệ điều hành cần lưu đủ trạng thái CPU để có thể khôi phục luồng đó sau này. Trạng thái này thường bao gồm:

- **Bộ đếm chương trình** (*program counter*): địa chỉ lệnh sẽ được thực thi tiếp theo.
- **Con trỏ ngăn xếp** (*stack pointer*): vị trí hiện tại của ngăn xếp luồng.
- **Các thanh ghi CPU:** chứa toán hạng, địa chỉ và kết quả trung gian mà lệnh đang sử dụng.
- **Thanh ghi cờ và trạng thái:** phản ánh các điều kiện thực thi của CPU.
- **Trạng thái dấu phẩy động hoặc vector**, nếu luồng đã sử dụng và kiến trúc CPU yêu cầu lưu trạng thái đó.

Những thông tin này chủ yếu thuộc về **luồng**, vì mỗi luồng có vị trí thực thi và bộ thanh ghi riêng. Tiến trình chứa một hoặc nhiều luồng; vì vậy, nói chính xác hơn, hệ điều hành lưu ngữ cảnh CPU cho từng luồng và liên kết các luồng đó với tiến trình sở hữu chúng.

### 4.3. Thông tin lập lịch

Hệ điều hành cần biết luồng nào đang sẵn sàng, luồng nào đang chờ, độ ưu tiên của chúng và chính sách lập lịch đang áp dụng. Khi có CPU rảnh hoặc một luồng vừa bị chặn, bộ lập lịch sử dụng các thông tin này để chọn luồng tiếp theo.

Ví dụ, một hệ thống có thể ưu tiên luồng tương tác để giao diện phản hồi nhanh, đồng thời vẫn phân phối thời gian CPU cho các tác vụ nền. Độ ưu tiên chỉ là một yếu tố; bộ lập lịch còn có thể cân nhắc thời gian đã chạy, mức công bằng, hạn chót hoặc lõi CPU phù hợp.

### 4.4. Thông tin bộ nhớ

Mỗi tiến trình thông thường có một **không gian địa chỉ ảo** (*virtual address space*) riêng. Không gian này mô tả những địa chỉ mà mã đang chạy có thể sử dụng và cách chúng được ánh xạ đến bộ nhớ vật lý hoặc vùng lưu trữ hỗ trợ.

Hệ điều hành cần quản lý tham chiếu đến bảng trang, các vùng ánh xạ, kích thước và quyền của từng vùng. Một bố cục thường gặp gồm vùng mã, vùng dữ liệu, heap, stack và các vùng ánh xạ khác. Tùy kiến trúc và hệ điều hành, bố cục thực tế có thể khác.

Điểm quan trọng là thông tin quản lý bộ nhớ không đồng nghĩa với việc PCB chứa toàn bộ nội dung RAM của tiến trình. Kernel quản lý các trang và vùng nhớ bằng những cấu trúc chuyên biệt; thông tin tiến trình liên kết đến các cấu trúc đó để kiểm soát việc ánh xạ và bảo vệ.

### 4.5. Tài nguyên vào/ra và tệp đang mở

Một tiến trình có thể mở tệp, tạo socket mạng, sử dụng pipe hoặc giữ tham chiếu đến thiết bị. Hệ điều hành phải lưu bảng mô tả hoặc handle tương ứng để biết thao tác đọc/ghi tiếp theo liên quan đến đối tượng nào và tiến trình có quyền gì.

Trên hệ thống Unix, chương trình thường truy cập các tệp và socket thông qua **file descriptor**. Số descriptor là một chỉ mục trong bảng của tiến trình; bản thân dữ liệu tệp và trạng thái đối tượng mở được quản lý ở những cấu trúc khác của kernel. Khi tiến trình kết thúc, hệ điều hành đóng hoặc giải phóng các tham chiếu theo quy tắc của hệ thống.

### 4.6. Bảo mật, giao tiếp và thống kê

Thông tin định danh và quyền hạn cho phép kernel quyết định một tiến trình có thể đọc tệp, gửi tín hiệu, tạo socket hoặc thực hiện thao tác đặc quyền hay không. Cơ chế cụ thể có thể dùng UID/GID, access token, capability, nhãn bảo mật hoặc mô hình tương đương.

Hệ điều hành cũng theo dõi tín hiệu, yêu cầu IPC và trạng thái đồng bộ để các tiến trình có thể phối hợp. Các bộ đếm thời gian chạy, thời gian CPU, giới hạn tài nguyên và mã thoát phục vụ giám sát cũng như quản lý vòng đời.

## 5. Vì sao phải lưu và khôi phục ngữ cảnh?

Một lõi CPU chỉ thực thi một luồng tại một thời điểm, nhưng hệ điều hành có thể luân phiên nhiều luồng trên lõi đó. Khi chuyển từ luồng A sang luồng B, kernel thực hiện **chuyển ngữ cảnh** (*context switch*): lưu trạng thái cần thiết của luồng A, cập nhật trạng thái lập lịch, chọn luồng B rồi khôi phục trạng thái của B để CPU tiếp tục chạy.

```mermaid
sequenceDiagram
    participant CPU
    participant Kernel as Hệ điều hành
    participant A as Luồng A
    participant B as Luồng B
    CPU->>A: Thực thi lệnh
    CPU->>Kernel: Ngắt hoặc A phải chờ
    Kernel->>Kernel: Lưu ngữ cảnh A và cập nhật trạng thái
    Kernel->>Kernel: Chọn luồng B
    Kernel->>B: Khôi phục ngữ cảnh B
    B->>CPU: Tiếp tục thực thi
```

Nếu hệ điều hành không lưu đủ ngữ cảnh, luồng có thể tiếp tục từ sai địa chỉ, dùng sai giá trị thanh ghi hoặc làm hỏng dữ liệu trên ngăn xếp. Lưu và khôi phục trạng thái giúp nhiều luồng chia sẻ CPU mà mỗi luồng vẫn có cảm giác như hoạt động liên tục.

Chuyển ngữ cảnh có chi phí: CPU phải thực hiện công việc trong kernel, và việc đổi không gian địa chỉ hoặc dữ liệu làm việc có thể ảnh hưởng đến cache và bộ đệm dịch địa chỉ. Vì vậy, chuyển ngữ cảnh là cần thiết cho đa nhiệm nhưng không miễn phí. Chuyển giữa hai luồng cùng tiến trình cũng có thể cần lưu và khôi phục thanh ghi, dù không nhất thiết phải đổi không gian địa chỉ.

## 6. Ví dụ: điều gì xảy ra khi chạy một lệnh từ cửa sổ dòng lệnh?

Giả sử người dùng nhập một lệnh trong cửa sổ dòng lệnh:

1. Trình thông dịch lệnh nhận chuỗi lệnh và yêu cầu hệ điều hành tạo một tiến trình con hoặc cơ chế thực thi tương đương.
2. Kernel cấp định danh, thiết lập trạng thái ban đầu, chuẩn bị không gian địa chỉ và liên kết các tài nguyên cần thiết.
3. Chương trình được nạp hoặc thay thế ảnh tiến trình hiện tại theo cơ chế của hệ điều hành. Các tham số dòng lệnh và môi trường được cung cấp cho chương trình.
4. Luồng của tiến trình được đưa vào hàng đợi sẵn sàng. Khi được bộ lập lịch chọn, CPU bắt đầu thực thi mã của chương trình.
5. Nếu chương trình đọc tệp hoặc chờ dữ liệu mạng, luồng có thể bị chặn. Hệ điều hành chuyển CPU sang một luồng khác trong lúc chờ.
6. Khi chương trình kết thúc, kernel ghi nhận trạng thái thoát, thu hồi các tài nguyên thuộc tiến trình và cho phép tiến trình cha nhận kết quả nếu nó đang chờ.

Các bước chi tiết như tạo tiến trình, nạp chương trình và kế thừa tệp đang mở khác nhau giữa các hệ điều hành. Ví dụ trên mô tả các trách nhiệm phổ biến mà hệ điều hành phải đảm nhận.

Trên hệ thống Linux, có thể quan sát một phần thông tin tiến trình bằng các lệnh sau:

```bash
# Xem PID, tiến trình cha, trạng thái, độ ưu tiên và tên lệnh
ps -o pid,ppid,stat,ni,comm -p <PID>

# Xem thông tin tổng quát của tiến trình
cat /proc/<PID>/status

# Xem các vùng địa chỉ ảo được ánh xạ
cat /proc/<PID>/maps

# Xem các descriptor mà tiến trình đang giữ
ls -l /proc/<PID>/fd
```

`/proc` là giao diện hệ thống tệp ảo do Linux cung cấp để hiển thị thông tin kernel. Các lệnh trên chỉ minh họa một phần trạng thái có thể quan sát; chúng không hiển thị toàn bộ cấu trúc nội bộ của kernel và không phải giao diện dùng chung cho mọi hệ điều hành.

## 7. Những điểm dễ nhầm lẫn

- **Tiến trình không phải tệp chương trình.** Tệp chương trình chứa mã; tiến trình là một lần thực thi với trạng thái và tài nguyên cụ thể.
- **Tiến trình không đồng nghĩa với luồng.** Tiến trình cung cấp môi trường tài nguyên và cô lập; luồng có trạng thái thực thi riêng và được lập lịch lên CPU.
- **PCB không chứa toàn bộ bộ nhớ của tiến trình.** Nó đại diện cho thông tin quản lý và các tham chiếu cần thiết; nội dung bộ nhớ được quản lý ở các cấu trúc riêng.
- **Trạng thái tiến trình và trạng thái luồng có thể khác nhau.** Trong tiến trình đa luồng, một luồng có thể đang chạy trong khi luồng khác chờ I/O.
- **Chờ không có nghĩa là CPU đang chờ thay tiến trình.** Khi một luồng bị chặn, CPU có thể chạy luồng khác trong thời gian sự kiện được xử lý.
- **Chuyển ngữ cảnh không phải lúc nào cũng đổi tiến trình.** Kernel cũng có thể chuyển giữa hai luồng thuộc cùng một tiến trình.

## 8. Tự kiểm tra

1. Vì sao hai tiến trình được tạo từ cùng một chương trình vẫn có thể có trạng thái và dữ liệu khác nhau?
2. Những thông tin nào cần được lưu theo từng luồng để luồng có thể tiếp tục chạy sau khi mất CPU?
3. Vì sao hệ điều hành cần tham chiếu đến bảng trang và các vùng ánh xạ thay vì chỉ lưu tên tệp thực thi?
4. Khi một luồng chờ thao tác đọc đĩa, bộ lập lịch có thể làm gì để CPU tiếp tục có việc?
5. Hãy phân loại PID, bộ đếm chương trình, bảng mô tả tệp và độ ưu tiên vào nhóm thông tin phù hợp trong bảng PCB.

Khi trả lời được các câu hỏi này, người học đã nắm được mối liên hệ cốt lõi: tiến trình là thực thể thực thi mà hệ điều hành quản lý; các cấu trúc điều khiển lưu định danh, trạng thái, ngữ cảnh CPU, thông tin bộ nhớ, tài nguyên, quyền hạn và dữ liệu lập lịch để hệ thống có thể chia sẻ CPU an toàn và tiếp tục công việc đúng chỗ.
