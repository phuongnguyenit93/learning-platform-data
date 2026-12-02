# Không gian địa chỉ riêng, tài nguyên riêng và tài nguyên dùng chung

Một hệ điều hành có thể chạy hàng chục hoặc hàng trăm tiến trình cùng lúc. Trình duyệt, trình soạn thảo, dịch vụ nền và terminal đều có thể hoạt động song song, nhưng một chương trình không được tùy ý đọc hoặc ghi biến nội bộ của chương trình khác. Nếu mọi tiến trình đều truy cập tự do cùng một vùng nhớ, lỗi trong một ứng dụng có thể làm hỏng dữ liệu của toàn hệ thống.

Để giải quyết vấn đề đó, hệ điều hành tổ chức **mỗi tiến trình trong một không gian địa chỉ ảo riêng**, quản lý tài nguyên gắn với tiến trình và cung cấp các cơ chế chia sẻ có kiểm soát. Tuy vậy, “riêng” không có nghĩa mọi byte hoặc mọi tài nguyên vật lý đều phải có bản sao độc lập; nhiều tiến trình có thể cùng dùng một trang mã thư viện, cùng mở một tệp hoặc cùng ánh xạ một vùng bộ nhớ được chia sẻ.

Bài học giải thích ranh giới giữa không gian địa chỉ riêng, trạng thái riêng và tài nguyên dùng chung; cách hệ điều hành tạo, kế thừa và thu hồi chúng; cũng như những hệ quả đối với bảo vệ bộ nhớ, hiệu năng, giao tiếp và độ tin cậy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích không gian địa chỉ ảo riêng và phân biệt địa chỉ ảo với địa chỉ vật lý.
2. Nhận diện trạng thái, bộ nhớ và tài nguyên thường gắn với một tiến trình.
3. Phân biệt bảng mô tả tệp của tiến trình với đối tượng tệp hoặc trạng thái mở được dùng chung.
4. Giải thích vì sao các tiến trình có thể dùng chung trang mã, tệp, bộ nhớ ánh xạ hoặc đối tượng kernel.
5. Mô tả hành vi cơ bản của fork, exec và copy-on-write trên hệ Unix/Linux.
6. Phân biệt tài nguyên dùng chung giữa các luồng trong một tiến trình với tài nguyên giữa nhiều tiến trình.
7. Đánh giá rủi ro khi chia sẻ dữ liệu và lựa chọn cơ chế bảo vệ, đồng bộ hoặc IPC phù hợp.

## 1. Tiến trình và ranh giới cô lập

### 1.1. Tiến trình là một môi trường thực thi được quản lý

**Tiến trình (process)** là một thực thể thực thi do hệ điều hành quản lý. Nó có trạng thái chạy, một hoặc nhiều luồng, không gian địa chỉ ảo, thông tin bảo mật và các tham chiếu đến tài nguyên hệ thống. Một chương trình là mã và dữ liệu được lưu trữ; tiến trình là một lần thực thi chương trình cùng trạng thái và tài nguyên cần cho lần thực thi đó.

Ví dụ, mở hai cửa sổ của một trình soạn thảo có thể tạo một hoặc nhiều tiến trình tùy kiến trúc ứng dụng. Mỗi tiến trình có thể có vùng nhớ riêng, trạng thái tài liệu riêng và các tệp đang mở riêng. Nếu hai tiến trình cần trao đổi nội dung, chúng phải dùng một cơ chế được thiết kế cho việc đó.

Một hệ điều hành thường quản lý các thông tin như:

- Mã định danh tiến trình (PID) và quan hệ cha/con.
- Trạng thái thực thi và thông tin lập lịch.
- Các luồng cùng trạng thái thanh ghi/ngăn xếp của từng luồng.
- Không gian địa chỉ ảo và các vùng nhớ được ánh xạ.
- Tham chiếu đến tệp, socket, pipe và các đối tượng kernel.
- Thông tin người dùng, nhóm, quyền truy cập và giới hạn tài nguyên.
- Thông tin thống kê, thời gian CPU và mức sử dụng tài nguyên.

Các chi tiết cấu trúc khác nhau giữa Linux, Windows, macOS và các hệ điều hành khác. Mô hình chung là hệ điều hành theo dõi trạng thái tiến trình, bảo vệ tài nguyên và quyết định tiến trình được sử dụng tài nguyên nào.

### 1.2. Vì sao cần không gian địa chỉ riêng?

**Không gian địa chỉ ảo (virtual address space)** là tập hợp các địa chỉ mà một tiến trình có thể sử dụng trong quá trình thực thi. CPU phát sinh địa chỉ ảo khi chạy lệnh; phần cứng quản lý bộ nhớ (MMU) phối hợp với bảng trang do hệ điều hành thiết lập để chuyển địa chỉ đó thành vị trí bộ nhớ vật lý hoặc phát sinh lỗi trang nếu ánh xạ không hợp lệ.

Mỗi tiến trình thường có một không gian địa chỉ ảo riêng. Vì vậy, cùng một địa chỉ ảo trong hai tiến trình không mặc nhiên trỏ đến cùng một vùng nhớ vật lý.

~~~text
Tiến trình A                         Tiến trình B
Không gian địa chỉ A                 Không gian địa chỉ B

0x1000 ──> trang A1                  0x1000 ──> trang B1
0x2000 ──> trang A2                  0x2000 ──> trang B2
0x3000 ──> thư viện dùng chung       0x7000 ──> thư viện dùng chung
             │                                  │
             └──────────┬───────────────────────┘
                        ▼
              Trang vật lý chứa mã thư viện
              được ánh xạ vào cả hai tiến trình
~~~

Sơ đồ minh họa hai ý:

- Địa chỉ ảo 0x1000 của A và B có thể ánh xạ đến các trang vật lý khác nhau.
- Một vùng mã thư viện có thể được ánh xạ tại các địa chỉ ảo khác nhau trong hai tiến trình nhưng cùng trỏ đến trang vật lý chứa mã thư viện.

**Địa chỉ ảo là góc nhìn của tiến trình; địa chỉ vật lý là vị trí trong bộ nhớ được phần cứng quản lý.** Không nên suy ra hai tiến trình dùng chung dữ liệu chỉ vì chúng in ra cùng một địa chỉ con trỏ, hoặc cho rằng địa chỉ ảo giống nhau đồng nghĩa dữ liệu giống nhau.

### 1.3. Lợi ích của cô lập bộ nhớ

Không gian địa chỉ riêng cung cấp một ranh giới bảo vệ quan trọng:

- **Ngăn truy cập tùy tiện:** tiến trình A không thể trực tiếp đọc/ghi trang riêng của B nếu không có ánh xạ hoặc quyền thích hợp.
- **Phát hiện truy cập sai:** truy cập đến địa chỉ không hợp lệ hoặc không có quyền có thể gây page fault và khiến hệ điều hành báo lỗi cho tiến trình.
- **Cho phép tái sử dụng địa chỉ:** nhiều tiến trình có thể dùng cùng dải địa chỉ ảo mà không xung đột.
- **Hỗ trợ quản lý bộ nhớ:** hệ điều hành có thể ánh xạ, bỏ ánh xạ, cấp phát và thu hồi trang theo vòng đời tiến trình.
- **Giảm phạm vi sự cố:** lỗi ghi ngoài vùng nhớ của một tiến trình thường không trực tiếp ghi đè dữ liệu riêng của tiến trình khác.

Cô lập bộ nhớ không có nghĩa ứng dụng được bảo vệ khỏi mọi lỗi. Tiến trình vẫn có thể làm hỏng dữ liệu của chính nó, làm cạn tài nguyên hệ thống, gửi dữ liệu độc hại qua IPC hoặc khai thác lỗ hổng của kernel. Ranh giới này là một lớp bảo vệ quan trọng trong kiến trúc nhiều lớp.

## 2. Những vùng thường có trong không gian địa chỉ

Một tiến trình có thể có nhiều vùng ánh xạ. Sơ đồ dưới đây là mô hình khái quát, không phải bố cục cố định cho mọi kiến trúc hay hệ điều hành.

~~~text
Không gian địa chỉ ảo của một tiến trình
┌──────────────────────────────────────┐
│ Vùng ánh xạ hệ thống / thư viện       │
├──────────────────────────────────────┤
│ Stack của luồng                       │
│ (mỗi luồng có stack riêng)            │
├──────────────────────────────────────┤
│                                      │
│ Heap                                 │
│ (cấp phát động)                       │
│                                      │
├──────────────────────────────────────┤
│ Vùng dữ liệu tĩnh                     │
│ (global, static)                      │
├──────────────────────────────────────┤
│ Vùng mã lệnh                          │
│ (text/code)                           │
└──────────────────────────────────────┘
Địa chỉ tăng/giảm và vị trí cụ thể tùy nền tảng
~~~

Các vùng thường được mô tả như sau:

| Vùng | Chứa gì? | Đặc điểm |
| --- | --- | --- |
| **Code/Text** | Lệnh máy của chương trình | Thường có quyền đọc/thực thi; có thể được ánh xạ dùng chung nếu không cần sửa |
| **Data/BSS** | Biến toàn cục, biến static và dữ liệu khởi tạo/không khởi tạo | Thường có thể đọc/ghi; trạng thái logic thuộc tiến trình |
| **Heap** | Đối tượng cấp phát động | Được runtime hoặc allocator quản lý; thường tăng/giảm theo nhu cầu |
| **Stack** | Khung gọi hàm, biến cục bộ và trạng thái gọi | Mỗi luồng thường có stack riêng |
| **Memory-mapped region** | Tệp ánh xạ, thư viện chia sẻ, shared memory và vùng ánh xạ khác | Có thể là riêng hoặc dùng chung tùy đối tượng và cờ ánh xạ |

Một tiến trình có nhiều luồng thường chia sẻ code, dữ liệu toàn cục, heap và các vùng ánh xạ của tiến trình; mỗi luồng có stack và trạng thái thanh ghi riêng. Đó là một khác biệt quan trọng giữa **tiến trình** và **luồng**.

### 2.1. Bộ nhớ riêng không nhất thiết là trang vật lý riêng ngay lập tức

Hệ điều hành có thể dùng các cơ chế tối ưu như:

- **Demand paging:** chỉ nạp hoặc tạo trang vật lý khi tiến trình thực sự truy cập.
- **Copy-on-write (COW):** nhiều ánh xạ có thể tạm thời cùng tham chiếu một trang cho đến khi một bên cần sửa.
- **Shared library mapping:** mã thư viện có thể được nhiều tiến trình ánh xạ dùng chung ở dạng chỉ đọc/thực thi.
- **Page cache:** dữ liệu tệp được lưu trong cache của kernel và có thể phục vụ nhiều tiến trình đọc cùng tệp.

Vì vậy, “không gian địa chỉ riêng” mô tả **quyền và cách nhìn logic của tiến trình**, không khẳng định mỗi vùng nhớ luôn có một bản sao vật lý độc lập.

## 3. Tài nguyên riêng của tiến trình

Ngoài bộ nhớ, một tiến trình còn có trạng thái và tham chiếu tài nguyên mà hệ điều hành quản lý. Một số tài nguyên thường được xem là riêng theo ngữ cảnh tiến trình.

| Trạng thái/tài nguyên | Ý nghĩa | Lý do cần riêng hoặc gắn với tiến trình |
| --- | --- | --- |
| **PID** | Định danh tiến trình | Cho phép hệ điều hành và công cụ quản lý xác định một lần thực thi |
| **Không gian địa chỉ** | Bản đồ vùng nhớ ảo của tiến trình | Cô lập dữ liệu và quyền truy cập bộ nhớ |
| **Thanh ghi và trạng thái luồng** | Bộ đếm chương trình, thanh ghi, stack và trạng thái lập lịch | Mỗi luồng cần tiếp tục thực thi từ đúng trạng thái của nó |
| **Thư mục làm việc hiện tại** | Cơ sở để diễn giải đường dẫn tương đối | Hai tiến trình có thể làm việc ở các thư mục khác nhau |
| **Biến môi trường** | Cấu hình mà tiến trình nhận khi khởi chạy | Cho phép mỗi lần chạy có cấu hình riêng |
| **Bảng file descriptor/handle** | Danh sách các số hiệu hoặc handle mà tiến trình dùng để tham chiếu đối tượng | Mỗi tiến trình có tập tham chiếu và quyền sử dụng riêng |
| **Trạng thái tín hiệu và xử lý lỗi** | Cách tiến trình nhận/ xử lý một số sự kiện theo hệ điều hành | Cần quản lý theo ngữ nghĩa của tiến trình/luồng |
| **Thông tin quyền và giới hạn** | Danh tính, quyền truy cập, giới hạn CPU/bộ nhớ/tệp | Hệ điều hành dùng để kiểm soát hành động và tài nguyên |

Cần hiểu “riêng” ở đây là **trạng thái quản lý theo tiến trình**. Một số trạng thái có thể được kế thừa khi tạo tiến trình con, được chia sẻ thông qua tham chiếu đến cùng đối tượng kernel, hoặc thay đổi khi thực thi chương trình mới. Không phải mọi trường đều được sao chép sâu hoặc tồn tại độc lập hoàn toàn.

### 3.1. PID và vòng đời

Mỗi tiến trình có một định danh để công cụ quản lý, giám sát hoặc gửi tín hiệu đến đúng đối tượng. PID có thể được tái sử dụng sau khi tiến trình kết thúc và hệ điều hành thu hồi trạng thái tương ứng; vì vậy không nên lưu PID lâu dài như một định danh bền vững của ứng dụng.

Tiến trình có thể được tạo bởi một tiến trình khác, kết thúc bình thường bằng mã thoát hoặc bị dừng bởi tín hiệu/lỗi. Hệ điều hành cần theo dõi trạng thái kết thúc để tiến trình cha có thể thu nhận kết quả hoặc xử lý tiến trình con.

### 3.2. Thư mục làm việc và biến môi trường

Hai tiến trình có thể chạy cùng một tệp thực thi nhưng có thư mục làm việc và cấu hình khác nhau:

~~~text
Tiến trình A
  working directory = /srv/app-a
  CONFIG_PATH = /srv/app-a/config.yml
  LOG_LEVEL = debug

Tiến trình B
  working directory = /srv/app-b
  CONFIG_PATH = /srv/app-b/config.yml
  LOG_LEVEL = info
~~~

Khi A mở đường dẫn tương đối logs/app.log, hệ điều hành diễn giải dựa trên thư mục làm việc của A. B mở cùng chuỗi đường dẫn tương đối có thể truy cập tệp khác. Tương tự, biến môi trường được thiết lập cho một tiến trình khi khởi chạy không tự động trở thành biến toàn cục dùng chung cho mọi tiến trình.

Đây là lý do một ứng dụng có thể chạy tốt ở terminal này nhưng không chạy ở terminal khác: thư mục hiện hành, biến môi trường, quyền truy cập hoặc cấu hình khởi chạy có thể khác nhau.

## 4. Tài nguyên dùng chung giữa các tiến trình

Một số tài nguyên có thể được nhiều tiến trình sử dụng cùng lúc. Việc dùng chung có thể được hệ điều hành hỗ trợ trực tiếp hoặc được ứng dụng xây dựng bằng IPC.

| Tài nguyên dùng chung | Cách nhiều tiến trình sử dụng | Điều cần quản lý |
| --- | --- | --- |
| **Trang mã thư viện** | Nhiều tiến trình ánh xạ cùng mã thư viện chỉ đọc/thực thi | Bản dữ liệu có được sửa hay không; quyền mapping |
| **Tệp và dữ liệu lưu trữ** | Nhiều tiến trình mở cùng một tệp hoặc đọc dữ liệu trong page cache | Khóa, cập nhật đồng thời, tính nhất quán và quyền |
| **Shared memory** | Nhiều tiến trình ánh xạ cùng một đối tượng bộ nhớ | Layout dữ liệu, quyền truy cập, mutex/semaphore/atomic |
| **Socket, pipe, queue** | Một tiến trình gửi, tiến trình khác nhận | Giao thức, thứ tự, timeout, backpressure và lỗi |
| **Đối tượng kernel** | Nhiều handle/descriptor tham chiếu cùng đối tượng | Vòng đời, quyền, đóng tham chiếu và trạng thái dùng chung |
| **Thiết bị và tài nguyên hệ thống** | Nhiều tiến trình cùng yêu cầu CPU, RAM, GPU, ổ đĩa, mạng | Lập lịch, phân bổ, giới hạn và tranh chấp |

**Dùng chung không đồng nghĩa mọi bên đều có quyền ghi.** Ví dụ, nhiều tiến trình có thể cùng ánh xạ một trang mã thư viện ở chế độ chỉ đọc. Nhiều tiến trình có thể cùng đọc tệp nhưng chỉ một tiến trình được quyền cập nhật theo chính sách ứng dụng. Một socket có thể được chia sẻ qua các handle nhưng vẫn có quy tắc đọc/ghi và trạng thái riêng của kết nối.

### 4.1. Trang mã thư viện có thể dùng chung

Giả sử nhiều tiến trình cùng sử dụng một thư viện hệ thống. Nếu mỗi tiến trình phải nạp một bản sao vật lý riêng của các trang mã giống hệt nhau, RAM sẽ bị lãng phí. Hệ điều hành có thể ánh xạ cùng các trang chứa mã thư viện vào không gian địa chỉ của nhiều tiến trình.

Phần dữ liệu có thể ghi của thư viện thường được tổ chức sao cho mỗi tiến trình có trạng thái riêng phù hợp. Ví dụ, mã hàm có thể dùng chung, còn biến toàn cục có thể cần bản sao riêng cho mỗi tiến trình. Các vùng có thể được ánh xạ với quyền đọc/ghi/thực thi khác nhau theo chính sách bảo vệ bộ nhớ.

### 4.2. Cùng mở một tệp

Hai tiến trình có thể mở cùng một đường dẫn tệp. Chúng cùng tham chiếu dữ liệu lưu trữ trên thiết bị và có thể cùng hưởng lợi từ page cache của hệ điều hành. Nhưng trạng thái của thao tác mở không phải lúc nào cũng giống nhau.

Trên Unix/Linux, cần phân biệt:

- **File descriptor:** số nguyên trong bảng descriptor của một tiến trình, ví dụ 3 hoặc 4. Bảng này thuộc tiến trình.
- **Open file description:** trạng thái mở do kernel quản lý, có thể chứa offset hiện tại và cờ trạng thái tệp.
- **Inode/vnode và dữ liệu tệp:** đối tượng biểu diễn tệp và nội dung lưu trữ.

Hai lần gọi open độc lập thường tạo hai open file description riêng, nên offset đọc có thể độc lập. Ngược lại, sau fork, descriptor được kế thừa có thể tham chiếu cùng open file description với tiến trình cha; khi một bên đọc và thay đổi offset, bên kia có thể quan sát offset đã thay đổi.

~~~text
Sau fork trên Unix/Linux (mô hình khái quát):

Bảng descriptor của Parent         Bảng descriptor của Child
fd 3 ───────────────┐               fd 3 ───────────────┐
                    │                                   │
                    └──────────────┬────────────────────┘
                                   ▼
                         Open file description
                         - file offset chung
                         - file status flags
                                   │
                                   ▼
                             Tệp trên filesystem
~~~

Điểm này thường gây bất ngờ: **bảng descriptor của hai tiến trình riêng biệt, nhưng một descriptor kế thừa có thể trỏ đến cùng trạng thái mở ở kernel**. Muốn hai tiến trình có offset độc lập, mỗi bên có thể mở tệp riêng thay vì dùng descriptor được kế thừa, tùy nhu cầu.

Các quy tắc cụ thể phụ thuộc hệ điều hành và API. Khi nhiều tiến trình cùng ghi một tệp, cần thiết kế định dạng bản ghi, khóa hoặc cơ chế ghi phù hợp để tránh dữ liệu xen kẽ/hỏng.

## 5. Tạo tiến trình và kế thừa tài nguyên

### 5.1. fork: tạo tiến trình con trên Unix/Linux

Trên hệ Unix/Linux, fork tạo một tiến trình con dựa trên trạng thái của tiến trình cha. Sau fork, cha và con có PID khác nhau và thực thi độc lập. Về mặt ngữ nghĩa, không gian địa chỉ của chúng được cô lập; hệ điều hành thường tối ưu bằng **copy-on-write** thay vì sao chép ngay mọi trang nhớ.

Các thuộc tính có thể được kế thừa gồm:

- Nội dung bộ nhớ theo ngữ nghĩa fork, thường được triển khai bằng COW.
- Thư mục làm việc và biến môi trường.
- Các descriptor mở, với quy tắc tham chiếu đối tượng mở ở kernel.
- Một số thông tin quyền, giới hạn và trạng thái tiến trình.
- Quan hệ cha/con và thông tin tạo tiến trình.

Không phải mọi thứ đều được kế thừa y hệt. Một số thuộc tính được đặt lại hoặc có quy tắc riêng; ví dụ PID của con là mới, một số bộ đếm/timer hoặc trạng thái xử lý có thể khác. Cần tham khảo tài liệu hệ điều hành khi dựa vào một thuộc tính cụ thể.

### 5.2. Copy-on-write (COW)

Khi fork, cha và con cần có góc nhìn bộ nhớ độc lập theo ngữ nghĩa tiến trình. Nếu kernel sao chép ngay toàn bộ RAM, thao tác tạo tiến trình sẽ tốn thời gian và bộ nhớ, kể cả khi con chỉ đọc dữ liệu hoặc sớm gọi exec.

**Copy-on-write** tối ưu bằng cách ban đầu cho hai tiến trình cùng tham chiếu các trang vật lý hiện có với quyền phù hợp, thường đánh dấu trang cần bảo vệ khỏi ghi trực tiếp. Khi một tiến trình ghi vào trang, kernel xử lý lỗi bảo vệ, tạo bản sao trang cần thiết và cập nhật ánh xạ của bên ghi. Bên còn lại tiếp tục nhìn thấy dữ liệu cũ.

~~~text
Trước khi fork:
Parent ──> Trang vật lý P (value = 10)

Sau fork:
Parent ──┐
         ├──> Trang vật lý P (value = 10, dùng chung tạm thời)
Child ───┘

Sau khi Child ghi:
Parent ─────> Trang vật lý P (value = 10)
Child  ─────> Trang vật lý C (value = 99)
~~~

COW giúp giảm chi phí tạo tiến trình khi nhiều trang không bị sửa. Tuy nhiên, nó không có nghĩa mọi trang đều luôn dùng chung, và ghi vào nhiều trang có thể kích hoạt nhiều lần sao chép. Những thay đổi ở một tiến trình không tự động xuất hiện trong tiến trình kia.

### 5.3. Ví dụ C minh họa fork và bộ nhớ riêng

Ví dụ sau dành cho môi trường Unix/Linux có hỗ trợ fork. Biến value ban đầu có giá trị 10. Tiến trình con đổi biến thành 99; tiến trình cha đợi con kết thúc rồi in giá trị của mình.

Lưu thành fork_memory.c:

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int value = 10;

    /* Đảm bảo không còn dữ liệu stdout chưa flush trước fork. */
    fflush(stdout);

    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        value = 99;
        printf("Child: value = %d\n", value);
        fflush(stdout);
        _exit(0);
    }

    if (waitpid(pid, NULL, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    printf("Parent: value = %d\n", value);
    return 0;
}
~~~

Biên dịch và chạy trên Unix/Linux:

~~~sh
cc -Wall -Wextra fork_memory.c -o fork_memory
./fork_memory
~~~

Kết quả mong đợi:

~~~text
Child: value = 99
Parent: value = 10
~~~

Con đã thay đổi góc nhìn bộ nhớ của chính nó; cha vẫn thấy giá trị 10. Đây là biểu hiện của ngữ nghĩa không gian địa chỉ riêng. COW là tối ưu triển khai phổ biến cho fork, còn điểm cốt lõi cần hiểu là hai tiến trình không chia sẻ biến cục bộ đó theo cách đọc/ghi thông thường.

### 5.4. exec: thay chương trình trong tiến trình

Sau khi fork, tiến trình con thường gọi exec để thay thế chương trình đang chạy bằng một chương trình khác. PID của tiến trình thường được giữ nguyên, nhưng nội dung không gian địa chỉ được thay bằng chương trình mới: mã, dữ liệu, stack và các vùng ánh xạ được thiết lập lại theo executable mới.

Một số descriptor có thể vẫn mở qua exec nếu không được đánh dấu close-on-exec; những descriptor có cờ close-on-exec sẽ được đóng khi exec thành công. Điều này cho phép shell tạo pipe, sắp xếp đầu vào/đầu ra rồi khởi chạy chương trình con với những descriptor được chuẩn bị trước.

Chuỗi thao tác thường gặp:

~~~text
Shell (Parent)
    │
    ├── fork()
    │      │
    │      └── Child process
    │              │
    │              ├── thiết lập descriptor / môi trường
    │              └── exec(program)
    │                     │
    │                     ▼
    │               Chương trình mới
    │               trong cùng tiến trình con
    │
    └── wait() / tiếp tục công việc
~~~

fork tạo tiến trình mới; exec thay chương trình trong tiến trình gọi nó. Hai khái niệm này không giống nhau.

### 5.5. Không phải hệ điều hành nào cũng tạo tiến trình theo fork

Windows thường tạo tiến trình mới bằng API như CreateProcess, nhận đường dẫn executable và tham số khởi chạy. Mô hình này không giống fork rồi exec của Unix. Các cơ chế kế thừa handle, môi trường, thư mục làm việc và bộ nhớ được cấu hình theo API và cờ tương ứng.

Python multiprocessing cũng có các phương thức khởi tạo như spawn và fork (tùy nền tảng/cấu hình). Với spawn, tiến trình con khởi tạo interpreter mới và nhận dữ liệu cần thiết qua cơ chế tuần tự hóa; với fork trên nền tảng hỗ trợ, trạng thái tiến trình cha được kế thừa theo ngữ nghĩa fork. Vì thế, không nên giả định mọi hệ điều hành hoặc runtime đều có cùng hành vi kế thừa bộ nhớ.

## 6. Luồng trong cùng tiến trình: những gì dùng chung?

Một tiến trình có thể chứa nhiều luồng. Các luồng trong cùng tiến trình thường chia sẻ:

- Không gian địa chỉ, bao gồm code, heap, dữ liệu toàn cục và các vùng ánh xạ.
- Bảng descriptor/handle và nhiều tài nguyên tiến trình.
- Thư mục làm việc, biến môi trường và một số trạng thái tiến trình.
- Các đối tượng đồng bộ được tạo để dùng chung trong tiến trình.

Mỗi luồng có trạng thái thực thi riêng:

- Bộ đếm chương trình và các thanh ghi CPU tại thời điểm chạy.
- Stack riêng cho lời gọi hàm và biến cục bộ.
- Thread-local storage (TLS) nếu chương trình sử dụng.
- Trạng thái lập lịch và định danh luồng.

~~~text
Tiến trình A
┌─────────────────────────────────────────────┐
│ Không gian địa chỉ dùng chung               │
│  Code | Global data | Heap | Mapped regions │
│                                             │
│  ┌───────────┐  ┌───────────┐  ┌──────────┐ │
│  │ Thread 1  │  │ Thread 2  │  │ Thread 3 │ │
│  │ Registers │  │ Registers │  │ Registers│ │
│  │ Stack 1   │  │ Stack 2   │  │ Stack 3  │ │
│  └───────────┘  └───────────┘  └──────────┘ │
│                                             │
│  File descriptors / handles                 │
└─────────────────────────────────────────────┘
~~~

Do chia sẻ heap và dữ liệu toàn cục, luồng có thể trao đổi dữ liệu dễ dàng nhưng cũng dễ gặp race condition. Ví dụ, hai luồng cùng tăng một biến đếm mà không đồng bộ có thể làm mất cập nhật. Với hai tiến trình riêng, biến thông thường không tự chia sẻ; cần IPC hoặc shared memory.

| Thuộc tính | Hai luồng trong cùng tiến trình | Hai tiến trình riêng |
| --- | --- | --- |
| Không gian địa chỉ | Thường dùng chung | Riêng biệt theo mặc định |
| Heap/global variables | Chia sẻ | Không tự chia sẻ |
| Stack | Riêng cho mỗi luồng | Mỗi luồng của từng tiến trình có stack riêng |
| Tệp/descriptor | Nằm trong trạng thái tiến trình và được các luồng dùng chung | Bảng descriptor riêng, nhưng có thể cùng tham chiếu đối tượng kernel |
| Giao tiếp dữ liệu | Có thể dùng biến/đối tượng chung, cần đồng bộ | Cần IPC hoặc tài nguyên được chia sẻ rõ ràng |
| Cô lập lỗi bộ nhớ | Lỗi bộ nhớ của một luồng có thể làm hỏng tiến trình chung | Lỗi trong không gian người dùng thường được cô lập trong tiến trình đó |

## 7. Các cơ chế chia sẻ bộ nhớ và đối tượng

### 7.1. Shared memory

Hệ điều hành có thể tạo một vùng nhớ để nhiều tiến trình ánh xạ. Trên Unix/Linux có POSIX shared memory, System V shared memory hoặc ánh xạ tệp bằng mmap với chế độ chia sẻ phù hợp. Trên Windows có file mapping object.

~~~text
Tiến trình A                       Tiến trình B
Virtual address A                  Virtual address B
      │                                  │
      ▼                                  ▼
  Mapping A                          Mapping B
      │                                  │
      └──────────────┬───────────────────┘
                     ▼
             Cùng vùng nhớ vật lý
             do OS quản lý ánh xạ
~~~

Shared memory hữu ích khi cần chia sẻ khối dữ liệu lớn trên cùng máy, vì các tiến trình có thể truy cập vùng dữ liệu chung thay vì gửi lại toàn bộ nội dung qua từng thông điệp. Nhưng chia sẻ vùng nhớ không tự động đồng bộ thao tác đọc/ghi. Cần thiết kế layout, quyền sở hữu, phiên bản dữ liệu và cơ chế như mutex/semaphore/atomic.

### 7.2. Memory-mapped file

Một tệp có thể được ánh xạ vào không gian địa chỉ của tiến trình. Thay vì gọi read/write cho từng đoạn, chương trình có thể truy cập nội dung qua vùng nhớ được ánh xạ. Tùy chế độ ánh xạ, các tiến trình có thể nhìn thấy thay đổi của nhau theo quy tắc của hệ điều hành.

Cần phân biệt:

- Ánh xạ riêng (private mapping): thay đổi thường không được chia sẻ như cập nhật tệp với các mapping khác; trên một số nền tảng, COW được dùng để tạo hành vi riêng.
- Ánh xạ chia sẻ (shared mapping): thay đổi được chia sẻ qua đối tượng ánh xạ và có thể được ghi lại vào tệp theo semantics của hệ điều hành.
- Bộ nhớ ánh xạ tệp không tự thay thế mọi yêu cầu về khóa, đồng bộ, flush và tính toàn vẹn dữ liệu.

### 7.3. Socket, pipe và message queue

Không phải mọi chia sẻ đều là cùng truy cập một vùng nhớ. Một tiến trình có thể gửi dữ liệu qua pipe, socket hoặc message queue; tiến trình kia nhận dữ liệu qua đầu còn lại. Đây là **message passing**, trong đó mỗi bên vẫn có thể giữ bản sao dữ liệu trong bộ nhớ riêng.

Cách này giúp phân chia quyền sở hữu và trạng thái rõ hơn, đặc biệt khi tiến trình nằm trên các máy khác nhau (socket mạng). Đổi lại, dữ liệu cần đóng gói, truyền, nhận, kiểm tra và có thể phải sao chép qua nhiều lớp.

### 7.4. Tài nguyên kernel được tham chiếu chung

Một file descriptor hoặc handle là một tham chiếu mà tiến trình dùng để thao tác với đối tượng kernel. Bảng tham chiếu thuộc tiến trình, nhưng đối tượng được tham chiếu có thể tồn tại độc lập và được nhiều tiến trình cùng nắm giữ.

Ví dụ:

- Hai tiến trình có descriptor khác nhau cùng tham chiếu một socket đã được kế thừa.
- Nhiều tiến trình mở cùng một tệp.
- Một tiến trình cha tạo pipe, sau đó fork để cha và con giữ hai đầu pipe.
- Các tiến trình cùng tham chiếu một đối tượng đồng bộ hoặc đối tượng chia sẻ do hệ điều hành quản lý.

Việc đóng một descriptor thường chỉ đóng tham chiếu trong bảng của tiến trình đó; đối tượng kernel chỉ được thu hồi khi không còn tham chiếu và các quy tắc vòng đời khác cho phép. Đây là mô hình tham chiếu, không đơn giản là “mỗi tiến trình sở hữu một bản sao của đối tượng”.

## 8. Phân biệt quyền sở hữu, tham chiếu và dữ liệu vật lý

Khi hỏi một tài nguyên là riêng hay dùng chung, hãy tách ba câu hỏi:

1. **Ai có tham chiếu?** Tiến trình nào có thể truy cập đối tượng thông qua địa chỉ, descriptor hoặc handle?
2. **Đối tượng thực sự nằm ở đâu?** Trong không gian người dùng của tiến trình, trong kernel, trên thiết bị lưu trữ hay trên máy khác?
3. **Ai có quyền thay đổi?** Một bên chỉ đọc, nhiều bên cùng ghi, hay phải có khóa/ủy quyền?

Ví dụ:

| Trường hợp | Tham chiếu | Dữ liệu/đối tượng | Quyền và trạng thái |
| --- | --- | --- | --- |
| Biến cục bộ trong tiến trình A | Chỉ A (trong ngữ cảnh bình thường) | Trang nhớ thuộc mapping của A | A đọc/ghi theo quyền trang |
| Mã thư viện dùng chung | A và B có mapping | Có thể cùng trang vật lý | Thường chỉ đọc/thực thi |
| Hai lần open cùng tệp | Mỗi tiến trình có descriptor riêng | Cùng nội dung tệp | Offset thường độc lập nếu là hai open description riêng |
| Descriptor kế thừa qua fork | Mỗi tiến trình có một descriptor | Có thể cùng open file description | Offset có thể được chia sẻ |
| Shared memory | Nhiều tiến trình có mapping | Cùng vùng dữ liệu | Cần quy tắc đồng bộ và quyền ghi |
| Hai socket kết nối đến cùng dịch vụ | Mỗi tiến trình có socket/connection riêng | Dịch vụ ở đầu kia có thể giống nhau | Trạng thái kết nối thường độc lập |

Bảng này giúp tránh hai nhầm lẫn phổ biến: cùng truy cập một đối tượng không có nghĩa mọi trạng thái mở đều giống nhau; và có hai handle khác nhau không có nghĩa đối tượng kernel phía sau là hai bản sao độc lập.

## 9. Rủi ro khi dùng chung tài nguyên

Chia sẻ tài nguyên giúp tiết kiệm bộ nhớ, giảm sao chép hoặc phối hợp công việc, nhưng tạo ra những rủi ro cần kiểm soát.

### 9.1. Race condition và dữ liệu không nhất quán

Nếu nhiều tiến trình cùng sửa một vùng dữ liệu mà không có quy tắc đồng bộ, một tiến trình có thể đọc trạng thái đang được cập nhật dở. Các thao tác đọc–sửa–ghi có thể xen kẽ làm mất cập nhật.

Cách kiểm soát:

- Dùng mutex/semaphore liên tiến trình hoặc thao tác atomic thích hợp.
- Xác định bên sở hữu dữ liệu và thời điểm chuyển quyền.
- Dùng bản ghi có version, trạng thái commit hoặc giao thức công bố dữ liệu.
- Hạn chế số bên cùng ghi; ưu tiên mô hình một writer, nhiều reader khi phù hợp.

### 9.2. Deadlock và tiến trình dừng bất thường

Một tiến trình có thể dừng khi đang giữ khóa, ghi dở cấu trúc dữ liệu hoặc giữ một tài nguyên. Các tiến trình khác có thể chờ vô hạn hoặc nhìn thấy trạng thái không hoàn chỉnh.

Thiết kế cần cân nhắc timeout, khả năng phát hiện tiến trình chết, cơ chế khôi phục khóa, nhật ký hoặc cách tái tạo vùng dữ liệu. Không phải mọi mutex đều tự khôi phục an toàn khi chủ sở hữu bị dừng.

### 9.3. Quyền truy cập và rò rỉ dữ liệu

Nếu vùng shared memory hoặc socket có quyền quá rộng, tiến trình không đáng tin có thể đọc hoặc sửa dữ liệu. Cần:

- Cấp quyền tối thiểu cho người dùng/nhóm/tiến trình cần truy cập.
- Xác thực phía gửi khi dùng kênh giao tiếp.
- Kiểm tra kích thước, định dạng và nội dung thông điệp.
- Dọn dẹp đối tượng chia sẻ và descriptor khi không còn dùng.
- Tránh để dữ liệu nhạy cảm tồn tại lâu hơn vòng đời cần thiết.

### 9.4. Tranh chấp tài nguyên

Nhiều tiến trình cùng dùng CPU, RAM, I/O, GPU hoặc mạng có thể làm tăng thời gian chờ. Một tiến trình dùng quá nhiều bộ nhớ có thể khiến hệ thống phải reclaim hoặc swap, ảnh hưởng các tiến trình khác. Hệ điều hành và nền tảng triển khai thường cung cấp giới hạn/quota để quản lý.

Cần phân biệt **cô lập địa chỉ** với **cô lập hiệu năng**. Hai tiến trình có không gian địa chỉ riêng vẫn có thể cạnh tranh cùng CPU, băng thông bộ nhớ, cache, thiết bị lưu trữ hoặc kết nối mạng.

## 10. Ví dụ tình huống: trình duyệt nhiều tiến trình

Một trình duyệt hiện đại có thể chia công việc thành tiến trình giao diện, tiến trình render trang, tiến trình GPU và các tiến trình dịch vụ. Cách tổ chức cụ thể tùy trình duyệt và nền tảng.

- Tiến trình giao diện giữ trạng thái cửa sổ, tab và điều phối.
- Tiến trình render có không gian địa chỉ riêng để xử lý nội dung trang.
- Tiến trình GPU giao tiếp với driver/thiết bị đồ họa.
- Các tiến trình có thể dùng chung mã thư viện và trao đổi thông điệp qua IPC.
- Tệp cache, dữ liệu profile hoặc cơ sở dữ liệu có thể được nhiều thành phần truy cập theo quy tắc khóa và quyền.

Nếu một trang web gây lỗi bộ nhớ trong tiến trình render, trình duyệt có thể cô lập sự cố ở phạm vi tiến trình đó. Tuy nhiên, lỗi kernel, driver hoặc tài nguyên dùng chung vẫn có thể ảnh hưởng rộng hơn. Cô lập tiến trình là một lớp giảm phạm vi tác động, không phải bảo đảm mọi lỗi đều chỉ ảnh hưởng một tab.

## 11. Bài tập tự kiểm tra

### Bài 1: cùng địa chỉ ảo có phải cùng dữ liệu?

Tiến trình A và B đều in ra địa chỉ con trỏ 0x1000. Có thể kết luận chúng đang truy cập cùng ô RAM không?

**Gợi ý:** Không. Địa chỉ ảo được diễn giải trong không gian địa chỉ của từng tiến trình. Hai địa chỉ có thể ánh xạ đến hai trang vật lý khác nhau. Chỉ khi có cơ chế ánh xạ chung hoặc đối tượng dùng chung phù hợp mới có thể cùng tham chiếu dữ liệu.

### Bài 2: thư viện dùng chung có làm mất cô lập?

Hai tiến trình cùng nạp một thư viện. Chúng có thể dùng chung trang mã mà vẫn có dữ liệu riêng không?

**Gợi ý:** Có. Mã thư viện thường có thể được ánh xạ chỉ đọc/thực thi dùng chung; dữ liệu có thể ghi được tổ chức riêng theo tiến trình hoặc dùng COW tùy cách nạp và nền tảng.

### Bài 3: descriptor riêng hay đối tượng mở chung?

Trên Unix/Linux, tiến trình cha mở tệp rồi fork. Cha và con có descriptor số 3. Hai descriptor này có nhất thiết có offset độc lập không?

**Gợi ý:** Không. Descriptor được kế thừa có thể tham chiếu cùng open file description, vì vậy offset hiện tại được chia sẻ. Nếu mỗi bên open tệp độc lập, chúng thường có open file description và offset riêng.

### Bài 4: khi nào nên dùng shared memory?

Một tiến trình camera tạo khung hình vài megabyte và tiến trình xử lý cần đọc khung hình trên cùng máy. Vì sao shared memory có thể hữu ích? Cần bổ sung gì?

**Gợi ý:** Shared memory có thể tránh sao chép toàn bộ payload qua một kênh cho mỗi lần trao đổi. Nhưng phải thống nhất layout, quyền sở hữu buffer, kích thước/phiên bản và đồng bộ để consumer không đọc khi producer đang ghi.

### Bài 5: tiến trình và luồng

Hai luồng cùng tiến trình cập nhật một biến toàn cục; hai tiến trình riêng cũng có biến toàn cục cùng tên. Trường hợp nào cùng truy cập một biến theo mặc định?

**Gợi ý:** Hai luồng cùng tiến trình chia sẻ không gian địa chỉ nên có thể truy cập cùng biến toàn cục; cần đồng bộ nếu cập nhật đồng thời. Hai tiến trình riêng có vùng dữ liệu riêng theo mặc định; biến cùng tên không tự dùng chung.

### Bài 6: phân biệt fork và exec

Một shell gọi fork, sau đó tiến trình con gọi exec để chạy lệnh. PID có đổi khi exec thành công không? Điều gì thay đổi?

**Gợi ý:** Thông thường PID của tiến trình gọi exec được giữ nguyên; chương trình và không gian địa chỉ được thay bằng executable mới. Các descriptor không có cờ close-on-exec có thể vẫn mở theo quy tắc hệ điều hành.

## 12. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Process** | Thực thể thực thi được hệ điều hành quản lý |
| **Virtual address space** | Không gian địa chỉ ảo mà tiến trình sử dụng |
| **Physical memory** | Bộ nhớ vật lý được phần cứng quản lý |
| **Memory mapping** | Ánh xạ vùng địa chỉ ảo tới đối tượng/trang bộ nhớ |
| **Isolation** | Cơ chế giới hạn truy cập và phạm vi tác động giữa các tiến trình |
| **Copy-on-write (COW)** | Chia sẻ trang tạm thời và sao chép khi một bên cần ghi |
| **File descriptor / handle** | Tham chiếu trong bảng của tiến trình tới đối tượng hệ thống |
| **Open file description** | Trạng thái mở do kernel quản lý, có thể chứa offset và cờ |
| **Shared memory** | Vùng bộ nhớ được nhiều tiến trình ánh xạ |
| **IPC** | Cơ chế giao tiếp và phối hợp giữa tiến trình |
| **Page cache** | Cache của kernel chứa dữ liệu tệp trong bộ nhớ |
| **fork / exec** | Tạo tiến trình con / thay chương trình đang chạy trong tiến trình |
| **Race condition** | Kết quả phụ thuộc thứ tự truy cập đồng thời |
| **Resource contention** | Nhiều tiến trình cạnh tranh cùng tài nguyên |

Khi phân tích một tiến trình, hãy tự hỏi **trạng thái nào thuộc riêng tiến trình, đối tượng nào chỉ được tham chiếu, và dữ liệu nào thực sự được chia sẻ**. Không gian địa chỉ riêng giúp bảo vệ bộ nhớ và giảm sự cố lan truyền; tài nguyên dùng chung giúp tiết kiệm chi phí và cho phép phối hợp. Thiết kế hệ thống tốt cần xác định rõ quyền sở hữu, vòng đời, quyền truy cập và cơ chế đồng bộ cho từng loại tài nguyên.
