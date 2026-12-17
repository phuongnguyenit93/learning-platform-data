# Cài đặt, liệt kê, cập nhật và gỡ bỏ ứng dụng Snap

Một ứng dụng trên Ubuntu có thể được cung cấp dưới dạng Snap, gói APT hoặc một cách cài khác. Muốn quản lý đúng, trước hết phải biết bạn đang thao tác với bản nào. Lệnh `snap install` cài một snap, `snap list` quan sát bản đã cài, `snap refresh` cập nhật và `snap remove` gỡ snap đó.

Các lệnh ngắn nhưng tác động không giống nhau: một truy vấn không đổi phần mềm, trong khi refresh có thể cập nhật ngay; remove có thể xóa dữ liệu nội bộ của ứng dụng. Bài học này hướng dẫn cách đọc trạng thái và xác minh kết quả ở từng bước.

## Mục tiêu và môi trường

Sau bài học, bạn có thể:

- Tìm và đọc thông tin một snap trước khi cài.
- Phân biệt tên snap, lệnh ứng dụng, Version, Revision và kênh theo dõi.
- Cài ứng dụng, kiểm tra danh sách và chạy đúng bản Snap.
- Kiểm tra cập nhật rồi refresh một snap hoặc toàn bộ snap theo phạm vi được chọn.
- Theo dõi thay đổi bằng `snap changes` và `snap tasks`.
- Gỡ ứng dụng và giải thích dữ liệu/snapshot còn lại.

Môi trường thực hành là máy Ubuntu thử nghiệm hoặc máy ảo có `snapd` hoạt động. Cần quyền quản trị cho thao tác thay đổi hệ thống và kết nối tới Store khi cài/cập nhật từ mạng. Các truy vấn cơ bản thường chạy bằng tài khoản thường.

Phần thực hành vòng đời dùng snap `hello-world` mà tài liệu Snap dùng để kiểm tra cài đặt. Phiên bản, revision, kích thước và kết quả Store có thể thay đổi; luôn đọc dữ liệu thực tế của máy. [Hướng dẫn kiểm tra Snap trên Ubuntu](https://snapcraft.io/docs/tutorials/install-the-daemon/ubuntu/).

Các tên `demo-editor` và `demo-viewer` trong tình huống là giả. Không tìm/cài chúng. Bài không yêu cầu đổi kênh thử nghiệm, chế độ confinement, lịch tự cập nhật hay gỡ các snap nền tảng của máy.

## 1. Snap, snapd và ứng dụng là các đối tượng liên quan

| Khái niệm | Vai trò |
|---|---|
| `snap` | Công cụ dòng lệnh để yêu cầu và quan sát thao tác |
| `snapd` | Dịch vụ quản lý việc cài, mount, cập nhật và trạng thái snap |
| Một snap | Đơn vị đóng gói có thể cung cấp một hoặc nhiều ứng dụng/dịch vụ |
| Snap Store | Nguồn phân phối và thông tin snap được dùng trong quy trình thông thường |
| Ứng dụng/lệnh | Chức năng được snap cung cấp để người dùng chạy |

Một snap có thể cần base hoặc snap nội dung dùng chung. Vì vậy cài một ứng dụng không có nghĩa máy chỉ xuất hiện thêm đúng một dòng trong mọi danh sách. Đừng gọi mọi snap lạ xuất hiện sau cài là phần mềm thừa cần gỡ.

APT và Snap có trạng thái/công cụ riêng. `sudo apt update` làm mới metadata của APT; nó không thay thế `snap refresh` cho ứng dụng Snap. Ngược lại, refresh Snap không nâng các gói APT của hệ thống.

Một số bản Ubuntu có gói APT đóng vai trò chuyển tiếp sang Snap cho một ứng dụng. Vì vậy không chỉ nhìn lệnh cài trước đây để đoán mã đang chạy; xác minh bản cài thực tế.

### 1.1. Có thể cùng tồn tại nhiều bản của một ứng dụng

Máy có thể có một bản APT, một bản Snap hoặc một bản do người dùng tự cài. Để biết Bash đang hiểu một tên lệnh như thế nào:

~~~bash
type -a TEN_LENH
~~~

`TEN_LENH` là chỗ giữ chỗ. Lệnh có thể là alias, function hoặc tệp trong một thư mục thuộc `PATH`. Tên giống nhau chưa chứng minh đó là cùng một bản cài.

Để chạy ứng dụng do Snap cung cấp một cách rõ ràng, dùng `snap run` với đúng tên lệnh ứng dụng. Không chạy chương trình desktop bằng `sudo` chỉ vì thao tác cài trước đó dùng `sudo`.

## 2. Kiểm tra Snap trên môi trường hiện tại

~~~bash
snap version
snap list
~~~

`snap version` cho ngữ cảnh phiên bản công cụ/dịch vụ và hệ thống được hiển thị. `snap list` hỏi các snap đã cài trong môi trường này, không liệt kê mọi ứng dụng có trong Store.

Nếu báo `snap: command not found`, chưa thể thực hiện vòng đời Snap trong môi trường đó. Dùng hướng dẫn cài `snapd` phù hợp với đúng bản phân phối khi có mục đích và quyền thay đổi; không tự coi mọi máy Ubuntu tối giản/container đều đã có Snap hoạt động.

Nếu có lệnh nhưng không kết nối được snapd, ghi thông báo chính xác. Đó là vấn đề khác với “không tìm thấy ứng dụng trên Store”.

Có thể đọc trợ giúp cục bộ:

~~~bash
snap help install
snap help list
snap help refresh
snap help remove
~~~

Tùy chọn thay đổi theo phiên bản. Trợ giúp của máy giúp bạn tránh bê một cờ của bản mới vào môi trường cũ rồi hiểu lỗi tùy chọn thành lỗi ứng dụng.

### 2.1. Không cần mặc định phải đăng nhập Store

Tương tác thông thường với snapd không bắt buộc đăng nhập tài khoản Store; nhiều snap công khai có thể cài bằng quyền hệ thống phù hợp. Snap riêng hoặc tác vụ đặc biệt có thể có yêu cầu xác thực riêng.

Không tạo tài khoản hoặc nhập thông tin đăng nhập chỉ vì một lần cài công khai gặp lỗi mạng. Cần phân loại đúng lỗi trước. [Lệnh và xác thực snap(8)](https://manpages.debian.org/bookworm/snapd/snap.8.en.html).

## 3. Tìm và đánh giá thông tin trước khi cài

### 3.1. Tìm theo nhu cầu, rồi xác minh đúng tên

~~~bash
snap find 'text editor'
~~~

Danh sách tìm kiếm là các ứng viên. Không cài ngay một tên có vẻ giống phần mềm bạn cần; đọc thông tin gói cụ thể:

~~~bash
snap info hello-world
snap info --verbose hello-world
~~~

Các truy vấn Store có thể cần mạng. Một lỗi Store không cho phép kết luận snap đã cài trên máy bị hỏng.

Ghi những thông tin cần cho quyết định:

| Mục | Câu hỏi |
|---|---|
| Tên chính xác | Có đúng snap định cài không? |
| Nhà phát hành | Có đúng chủ thể bạn muốn dùng không? |
| Mô tả, liên kết | Có phù hợp chức năng và nguồn gốc cần xác minh không? |
| Confinement | Strict hay classic; có yêu cầu đặc biệt không? |
| Các kênh | Bản stable trong track mong muốn có sẵn không? |
| Lệnh/dịch vụ | Sau cài sẽ chạy tên nào và có dịch vụ nền không? |
| Dung lượng | Máy có đủ chỗ và kết nối cho tải/prerequisite không? |

Dấu xác minh bên cạnh nhà phát hành là thông tin về nhà phát hành được xác minh, không phải cam kết ứng dụng không có lỗi hoặc phù hợp mọi công việc. Tên hiển thị và biểu tượng không thay thế bước đối chiếu với dự án bạn thực sự cần.

### 3.2. Version và Revision không cùng ý nghĩa

Ví dụ giả định:

~~~text
Name         Version  Rev  Tracking       Publisher      Notes
demo-editor  4.2      120  latest/stable  example-owner  -
~~~

- `Version` là chuỗi phiên bản do nhà phát hành gán.
- `Rev` là định danh revision của bản snap trong hệ phân phối.
- `Tracking` cho biết kênh snap đang theo dõi.

Hai revision có thể mang cùng chuỗi Version, chẳng hạn khi đóng gói lại hoặc sửa phần tích hợp. Không lấy việc Version không đổi làm bằng chứng không có thay đổi revision.

Cũng không so Rev của hai snap khác nhau như cùng một thang phiên bản. `120` của ứng dụng A không có nghĩa mới hơn `90` của ứng dụng B.

### 3.3. Kênh có thể gồm track, risk và branch

Dạng đầy đủ của tên kênh:

~~~text
<track>/<risk>/<branch>
~~~

Không phải lúc nào cũng hiển thị đủ cả ba phần. Các risk thường gặp là `stable`, `candidate`, `beta` và `edge`. Track có thể giúp duy trì một nhánh phiên bản theo cách nhà phát hành thiết kế.

Cài không chỉ định kênh thông thường chọn stable trong track mặc định. Đừng khẳng định track mặc định luôn là `latest` với mọi snap: nhà phát hành có thể cung cấp/cấu hình track khác.

Ví dụ giả định `2/stable` và `3/stable` cùng có risk stable nhưng có thể thuộc hai nhánh lớn khác nhau. Chọn đúng track là một phần của quyết định triển khai. Không chuyển sang beta/edge chỉ để có số Version cao hơn. [Kênh và track của Snap](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/).

### 3.4. Hiểu confinement trước khi chấp nhận tùy chọn

Strict confinement dùng các cơ chế cô lập và interfaces để kiểm soát truy cập. Nó không thay bước đánh giá nhà phát hành hoặc yêu cầu ứng dụng.

Classic cho ứng dụng mức truy cập hệ thống gần với gói truyền thống hơn. Nếu snap yêu cầu `--classic`, đó là một điều kiện cần hiểu và chấp nhận trong phạm vi dùng thật, không phải cờ thêm cho mọi lần cài bị lỗi.

Devmode dành cho quá trình phát triển và làm thay đổi cách áp dụng giới hạn. Bài thực hành không cần `--classic`, `--devmode`, `--dangerous` hoặc cài một tệp snap không được xác minh để vượt lỗi. [Mô hình confinement](https://snapcraft.io/docs/explanation/security/snap-confinement/).

## 4. Cài một snap và xác minh sau cài

### 4.1. Lệnh cài là thay đổi thật

~~~bash
sudo snap install hello-world
~~~

Hoặc khi đã kiểm tra kênh phù hợp:

~~~bash
sudo snap install hello-world --channel=stable
~~~

Đây là hai cách minh họa lựa chọn; không cần chạy cả hai. `--channel=stable` chọn risk stable trong track tương ứng theo cách công cụ xử lý; sau cài phải đọc Tracking thật.

Lệnh cài có thể bắt đầu tải và thay đổi ngay. Không mặc định sẽ có bảng kế hoạch/xác nhận giống APT trước khi tiếp tục. Bài này không dùng một cờ mô phỏng `-s` như với `apt-get`; đó không phải quy tắc dùng chung giữa hai công cụ.

Chỉ cài khi đúng tên/nhà phát hành/kênh, đúng môi trường được phép và không có nhu cầu giữ nguyên một cài đặt có trước.

### 4.2. Có thể cài thêm thành phần nền tảng

Trong quá trình cài, snapd có thể lấy base hoặc nội dung cần thiết cho ứng dụng. Đọc đầu ra và ghi những thay đổi có liên quan.

Không dừng giữa chừng chỉ vì thấy tên khác ứng dụng đích. Nếu có lỗi hoặc mất kết nối terminal, dùng `snap changes` để xác định trạng thái trước khi gọi lại nhiều lệnh.

Không tự xóa tệp mount hoặc dữ liệu quản lý trong `/var/lib/snapd` để “làm sạch” một lần cài đang xử lý.

### 4.3. Xác nhận bản đã cài bằng dữ liệu cục bộ

~~~bash
snap list hello-world
snap info hello-world
snap changes
~~~

Từ `list`, ghi Version, Rev, Tracking, Publisher và Notes. Từ `changes`, tìm giao dịch cài tương ứng; cần thêm chi tiết thì xem tasks theo ID ở phần sau.

Kết quả Store cho thấy một bản stable có sẵn không thay thế bằng chứng bản đó đã được cài. `snap list` là một phép đối chiếu cục bộ quan trọng sau lệnh cài.

### 4.4. Chạy ứng dụng bằng quyền người dùng

~~~bash
snap run hello-world
~~~

Với snap này, mục tiêu là thấy chương trình chào hoạt động. Không yêu cầu một Version/Rev cố định theo bài.

Một snap có thể có nhiều lệnh. Tên app có thể là `ten-snap.ten-app`, hoặc được cung cấp bằng alias; không suy rằng mọi lệnh đều trùng tên snap. Đọc phần commands và trợ giúp ứng dụng. [Ứng dụng và aliases](https://snapcraft.io/docs/how-to-guides/manage-snaps/apps-and-aliases/).

Nếu chạy tên lệnh trực tiếp không được nhưng `snap run` hoạt động, kiểm tra `PATH`/phiên đăng nhập và cách shell phân giải tên. Đừng cài lại hoặc dùng `sudo` chạy ứng dụng chỉ để vượt một vấn đề đường dẫn.

## 5. Liệt kê đúng thứ cần quan sát

### 5.1. Danh sách snap đã cài

~~~bash
snap list
snap list hello-world
~~~

Lệnh không có tên hỏi toàn bộ snap đã cài. Lệnh có tên giúp tập trung vào đối tượng cần kiểm tra. Không có snap khớp tên khác với không có kết nối Store.

`snap list` không phải danh sách mọi chương trình desktop của Ubuntu. Nó có thể gồm ứng dụng, base, content snap và thành phần hệ thống Snap. Vì thế không đếm mọi dòng rồi gọi đó là số ứng dụng người dùng cài.

### 5.2. Xem các revision đang được giữ

~~~bash
snap list --all hello-world
~~~

Ví dụ giả định của một ứng dụng khác:

~~~text
Name         Version  Rev  Tracking       Publisher      Notes
demo-editor  4.1      110  latest/stable  example-owner  disabled
demo-editor  4.2      120  latest/stable  example-owner  -
~~~

Có hai revision được lưu nhưng không phải hai bản đều là bản active của cùng instance. Ghi rõ revision có Notes `disabled` và revision đang dùng theo dữ liệu được hiển thị.

`disabled` trong một dòng revision không tự có nghĩa ứng dụng bị hỏng. Bản trước có thể được giữ phục vụ cơ chế quay lại. Không tự gỡ mọi revision cũ bằng một pipeline để làm danh sách ngắn.

Phiên bản snapd và cấu hình giữ revision ảnh hưởng tập bản còn lại. Bài không yêu cầu chỉnh `refresh.retain` hoặc xóa thủ công các tệp `.snap`.

### 5.3. Phân biệt “đã cài” với “đang chạy”

Có trong `snap list` là bằng chứng trạng thái cài được ghi nhận, chưa chứng minh một cửa sổ đang mở hoặc mọi dịch vụ hoạt động đúng.

Với snap có dịch vụ, có thể đọc:

~~~bash
snap services TEN_SNAP
~~~

`TEN_SNAP` là chỗ giữ chỗ. Không có dịch vụ trong một ứng dụng dòng lệnh đơn giản có thể là bình thường. Không cần tạo hoặc khởi động một dịch vụ để hoàn thành bài về vòng đời cơ bản.

Nếu ứng dụng báo thiếu quyền tới thiết bị hoặc đường dẫn, xem interfaces:

~~~bash
snap connections TEN_SNAP
~~~

Lệnh đọc này khác với kết nối/tháo interfaces. Không cấp thêm mọi quyền để làm một phép thử qua được; xác định tài nguyên thực sự cần dùng.

## 6. Cập nhật Snap: phân biệt hỏi và thực hiện

| Lệnh | Mục đích | Có yêu cầu refresh ứng dụng ngay không? |
|---|---|---|
| `snap refresh --time` | Xem thông tin lịch refresh | Không |
| `snap refresh --list` | Hỏi các cập nhật được công cụ báo cho lần refresh | Không cài cập nhật chỉ vì gọi truy vấn |
| `sudo snap refresh hello-world` | Yêu cầu refresh một snap cụ thể | Có thể thay revision ngay |
| `sudo snap refresh` | Yêu cầu refresh toàn bộ snap thuộc phạm vi được xử lý | Có thể đổi nhiều snap |
| `sudo snap refresh TEN_SNAP --channel=...` | Đổi kênh và refresh theo yêu cầu | Có thể đổi cả kênh lẫn revision |

`--list` là truy vấn cập nhật, không phải phép mô phỏng đầy đủ tất cả hooks, dữ liệu và tác động runtime. Kết quả có thể thay đổi trước lúc thao tác thật vì Store hoặc máy thay đổi.

### 6.1. Snap có cập nhật tự động

Snapd thông thường tự kiểm tra/cập nhật theo lịch và chính sách. Không cần người dùng chạy lệnh refresh mỗi ngày để cơ chế nền tồn tại.

Kiểm tra máy:

~~~bash
snap refresh --time
snap refresh --list
~~~

Đọc timer, lần trước/lần dự kiến được hiển thị và danh sách, nếu có. Không hứa một revision mới sẽ tới mọi máy sau một số giờ tuyệt đối: lịch, kết nối, hold, validation và trạng thái ứng dụng có thể ảnh hưởng.

Thông tin từ Store hoặc lỗi mạng phải được ghi cùng lần quan sát. Một truy vấn không thành công khác với một truy vấn thành công báo không có bản cần cập nhật. [Quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

### 6.2. Refresh một snap cụ thể

Khi đã có nhu cầu và điều kiện phù hợp:

~~~bash
sudo snap refresh hello-world
~~~

Lệnh có thể tải/cài revision mới trong kênh đang theo dõi; nếu không có thay đổi, đầu ra có thể báo đã cập nhật. Cả hai kết quả đều hợp lệ.

Sau đó:

~~~bash
snap list hello-world
snap changes
snap run hello-world
~~~

Đối chiếu Rev trước/sau và kiểm tra chức năng. Chuỗi Version có thể giữ nguyên dù Rev đổi. Không gọi refresh thất bại chỉ vì số Version không tăng.

Cũng không mặc định revision phải tăng trong mọi thao tác được người quản trị yêu cầu: đổi kênh hoặc quay về một nhánh có thể chọn một bản khác. Với refresh thông thường cùng kênh, cần đọc đầu ra thật thay vì dự đoán từ tên lệnh.

### 6.3. Refresh tất cả có phạm vi rộng hơn

~~~bash
sudo snap refresh
~~~

Đây là lệnh thay đổi thật có phạm vi toàn bộ snap mà yêu cầu đó xử lý, không phải “kiểm tra có bản mới không”. Nó có thể tác động ứng dụng và dịch vụ ngoài đối tượng bạn đang học.

Trong bài thực hành vòng đời, chỉ refresh `hello-world` nếu được phép. Không dùng lệnh không tên trên một máy đang phục vụ công việc chỉ để tạo nhiều dòng lịch sử.

### 6.4. Hold và ứng dụng đang mở cần được đọc đúng

Máy có thể có chính sách hoãn refresh. Một yêu cầu chỉ định tên snap có thể có cách xử lý khác với auto-refresh hoặc refresh chung; theo tài liệu, hold đặt cho snap cụ thể không ngăn yêu cầu refresh tường minh nhắm chính snap đó.

Vì vậy nếu `snap list` cho dấu `held` hoặc hồ sơ bảo trì có chính sách giữ, đừng chạy targeted refresh rồi cho rằng “đã có hold nên sẽ không đổi”. Cần hiểu mục đích giữ trước khi yêu cầu thay đổi.

Một số ứng dụng đang mở có thể được cơ chế refresh awareness trì hoãn/nhắc đóng tùy môi trường và phiên bản. Đọc thông báo, lưu công việc và đóng ứng dụng theo quy trình phù hợp. Không dừng tiến trình tùy tiện để ép cập nhật.

Bài này không đổi hold, lịch hoặc các tùy chọn hệ thống. Mục tiêu là hiểu refresh có thể tương tác với trạng thái và chính sách, không vô hiệu hóa các cơ chế đó.

### 6.5. Đổi kênh là một quyết định riêng

Ví dụ cú pháp, với tên giả:

~~~bash
sudo snap refresh demo-editor --channel=2/stable
~~~

Yêu cầu có thể đổi Tracking và revision hiện tại. Nó không phải chỉ tải “bản mới nhất cùng nhánh” nếu bạn vừa chỉ định nhánh khác.

Muốn tiếp tục cùng nhánh đã triển khai, đọc Tracking trước. Chọn stable không tự bảo đảm chuyển giữa hai major track không có migration cấu hình/dữ liệu.

Trong bài không dùng beta/edge để bắt buộc xuất hiện một bản cập nhật. Nếu snap thực hành đã mới, ghi kết quả đó và tiếp tục phần gỡ theo phạm vi cho phép.

### 6.6. Revert không phải hoàn tác mọi dữ liệu

Snap hỗ trợ `revert` trong các điều kiện phù hợp, nhưng bản revision trước và dữ liệu của ứng dụng có các phạm vi riêng. Dữ liệu dùng chung hoặc dữ liệu ngoài vùng quản lý có thể không quay về chỉ vì đổi revision.

Vì vậy nếu một refresh thật gây lỗi, đọc change/tasks, xác định revision và tham khảo quy trình ứng dụng trước khi chọn hướng khôi phục. Không dùng “Snap có revert” làm lý do bỏ bản sao dữ liệu quan trọng.

Bài này chỉ giới thiệu ranh giới đó; không yêu cầu revert một snap đang dùng.

## 7. Theo dõi thao tác bằng changes và tasks

### 7.1. Tìm ID của đúng giao dịch

~~~bash
snap changes
~~~

Ví dụ giả định:

~~~text
ID  Status  Spawn                 Ready                 Summary
41  Done    today at 10:00        today at 10:01        Install "demo-editor" snap
42  Doing   today at 10:05        -                     Refresh "demo-editor" snap
~~~

`ID` nhận diện một change, không phải revision ứng dụng. Đừng truyền `Rev=120` vào `snap tasks` chỉ vì bạn vừa thấy số đó trong `snap list`.

`Done` cho biết change được ghi đã hoàn tất; `Doing` cho biết nó còn xử lý. Nếu báo `Error` hoặc trạng thái khác, đọc các task trước khi suy luận.

Có thể yêu cầu mốc tuyệt đối nếu phiên bản hỗ trợ:

~~~bash
snap changes --abs-time
~~~

Ghi tên môi trường và thời điểm để đối chiếu. Danh sách là các thay đổi gần đây được snapd giữ, không phải hệ thống kiểm toán bất biến toàn bộ vòng đời máy.

### 7.2. Đọc các bước của change

~~~bash
snap tasks 42
~~~

`42` là ID giả định; thay bằng đúng ID bạn quan sát. Các task có thể liên quan kiểm tra prerequisite, tải snap, xác thực, xử lý dữ liệu, liên kết revision, dịch vụ và hooks.

Đọc task lỗi cùng các dòng thông báo liên quan. Một change có thể gồm nhiều task nên việc một task đầu tiên Done chưa chứng minh cả change đã hoàn tất.

`snap tasks` là thao tác đọc. Không dùng lệnh abort hoặc kết thúc snapd chỉ vì giao dịch tải lâu. Nếu phiên terminal bị ngắt, trạng thái tác vụ phải được kiểm tra lại; không suy “terminal đã đóng” đồng nghĩa “máy không đổi gì”.

### 7.3. Xác minh ba lớp sau thao tác

Sau cài/refresh/gỡ, đối chiếu:

1. **Change:** thao tác nào được ghi và kết thúc ở trạng thái nào?
2. **Danh sách:** snap/revision/Tracking hiện tại là gì?
3. **Chức năng hoặc dữ liệu:** điều mong muốn đã được kiểm chứng trong phạm vi nào?

Một change Done không tự kiểm thử mọi nghiệp vụ. Một ứng dụng mở được cũng không tự xác nhận đang dùng đúng bản Snap nếu bạn chỉ mở một tên launcher có nhiều bản cài; hãy dùng đường chạy rõ ràng và ghi bản cài.

## 8. Gỡ bỏ Snap và dữ liệu đi kèm

### 8.1. Kiểm tra đúng instance trước khi remove

~~~bash
snap list hello-world
snap list --all hello-world
snap services hello-world
snap changes
~~~

Không chạy remove nếu tên không khớp snap thử nghiệm hoặc nếu đó là một snap nền tảng bạn chưa hiểu. Các snap có thể có instance song song với tên hậu tố; gỡ một tên cụ thể không nên được mở rộng thành gỡ mọi tên gần giống.

Nếu snap không có trong list, lưu thông báo và dừng thao tác gỡ. Không gọi remove chỉ vì bạn nhớ tên từ một bài hướng dẫn cũ.

### 8.2. remove mặc định có snapshot dữ liệu

~~~bash
sudo snap remove hello-world
~~~

Theo tài liệu Snap, remove gỡ instance, các revision liên quan và dữ liệu nội bộ theo phạm vi của snap; snapd thường tạo snapshot dữ liệu trước khi remove, trừ khi dùng `--purge` hoặc tính năng snapshot bị tắt. Snapshot tự động có thời gian lưu mặc định theo chính sách snapd, thường là 31 ngày trên snapd hỗ trợ tính năng đó. [Hướng dẫn remove Snap](https://snapcraft.io/docs/tutorials/get-started/), [snapshot dữ liệu Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/create-data-snapshots/).

Đầu ra remove có thể trả về sau một change; theo dõi:

~~~bash
snap changes
snap saved
~~~

Nếu remove đang làm nền hoặc terminal mất kết nối, trạng thái cuối phải được kiểm tra bằng change/list. Không xóa thư mục dữ liệu thủ công để “hoàn thành” thao tác.

### 8.3. `--purge` bỏ snapshot tự động trong lần gỡ

~~~bash
sudo snap remove hello-world --purge
~~~

`--purge` yêu cầu remove không tạo snapshot tự động cho dữ liệu snap trong lần đó; nó không tự xóa các snapshot đã có từ trước. Nếu chưa có bản sao hoặc snapshot phù hợp khác, không thể trông cậy vào `snap restore` để lấy lại dữ liệu vừa bỏ.

Chỉ cân nhắc purge khi đã hiểu dữ liệu và quy trình lưu trữ. Trong bài thực hành, dùng remove mặc định cho snap thử nghiệm để quan sát snapshot; không dùng purge trừ khi đề bài yêu cầu thử riêng và bạn đã chấp nhận mất dữ liệu thử.

Nếu snapshot đã được tạo:

~~~bash
snap saved
snap saved --id=ID
sudo snap check-snapshot ID
~~~

`ID` thay bằng số thật. `check-snapshot` đọc/kiểm tra dữ liệu snapshot; không restore chỉ để xem danh sách.

### 8.4. Restore snapshot không cài lại mọi thứ theo cách bạn nghĩ

~~~bash
sudo snap restore ID
~~~

Trước khi restore dữ liệu của một snap đã bị gỡ, cần cài lại snap phù hợp và đánh giá tính tương thích của dữ liệu; restore không tự thay thế bước cài ứng dụng. Lệnh restore thay dữ liệu người dùng, hệ thống và cấu hình nằm trong snapshot. Nó không phải một lệnh tổng quát để khôi phục mọi file trong home hoặc mọi trạng thái ngoài Snap. Không chạy restore trên máy có dữ liệu cần giữ nếu chưa xác định rõ phạm vi.

Snapshot không phải bản sao lưu độc lập cho dữ liệu ứng dụng nằm ngoài vùng Snap. Tài liệu Snap phân biệt dữ liệu dùng chung, dữ liệu theo revision và dữ liệu người dùng. [Vị trí dữ liệu Snap](https://snapcraft.io/docs/reference/administration/data-locations/).

### 8.5. Gỡ snapshot bằng forget là không hoàn tác

~~~bash
sudo snap forget ID
~~~

`forget` xóa snapshot khỏi lưu trữ local và không thể đảo ngược bằng một lệnh restore sau đó. Không dùng trong phần thực hành cơ bản nếu mục tiêu là quan sát cơ chế snapshot.

Nếu đang dọn dung lượng, đo snapshot trước:

~~~bash
snap saved
du -sh /var/lib/snapd/snapshots
~~~

Nếu có lỗi quyền hoặc đường dẫn, giữ thông báo và ghi rằng phép đo chưa đầy đủ. Quyền đọc, tên đường dẫn và cấu hình có thể khác. Không xóa zip trong thư mục snapshot bằng `rm`; dùng lệnh quản lý Snap khi đã xác định đúng ID.

## 9. Dữ liệu ở đâu và remove tác động gì?

Các vùng dữ liệu tiêu biểu:

| Vùng | Mục đích |
|---|---|
| `/var/snap/<snap>/common` | Dữ liệu hệ thống dùng chung giữa revision |
| `/var/snap/<snap>/<revision>` | Dữ liệu hệ thống theo revision |
| `/home/<user>/snap/<snap>/common` | Dữ liệu người dùng dùng chung giữa revision |
| `/home/<user>/snap/<snap>/<revision>` | Dữ liệu người dùng theo revision |
| `/var/lib/snapd/snapshots` | Archive snapshot do snapd quản lý |

Các đường dẫn này là khung tiêu biểu; ứng dụng có thể có dữ liệu ngoài đó hoặc dùng cơ chế riêng. Không giả định remove xóa mọi dữ liệu người dùng ở bất cứ nơi nào.

Khi refresh/revert, snapshot và liên kết dữ liệu theo revision có quy tắc riêng. Dữ liệu common thường sống qua các revision; dữ liệu theo revision có thể được snapshot/khôi phục theo cách khác. Điều này giải thích vì sao “đã quay lại Rev cũ” không luôn có nghĩa ứng dụng trở lại mọi trạng thái nghiệp vụ cũ.

Nếu cần bảo toàn dữ liệu, dùng quy trình backup ứng dụng và kiểm tra snapshot trước remove. Không chỉ nhìn kích thước snap để quyết định dữ liệu có quan trọng hay không.

## 10. Confinement và interfaces sau cài

### 10.1. Đọc mức confinement

~~~bash
snap info --verbose hello-world
snap list hello-world
~~~

`snap info --verbose` có thể hiển thị confinement; `snap list` có thể ghi `classic` trong Notes. Strict, classic và devmode có ý nghĩa truy cập khác nhau.

Strict không có nghĩa ứng dụng không bao giờ truy cập mạng, home hoặc thiết bị; interfaces có thể cấp quyền cụ thể. Classic không nên được coi là một lỗi cài; đó là lựa chọn tin cậy/phạm vi truy cập cần hiểu.

### 10.2. Đọc interfaces

~~~bash
snap connections hello-world
~~~

Kết quả có thể có plug/slot đang kết nối hoặc chưa kết nối. Không tự kết nối tất cả interfaces. Một ứng dụng thử đơn giản không cần camera, removable-media hay system-observe chỉ vì các tên đó xuất hiện trong danh sách interfaces.

Nếu một tính năng cần quyền, xác định tài nguyên và interface đúng, đọc hướng dẫn nhà phát hành rồi mới cân nhắc thay đổi. Kết quả một lần connect không thay thế kiểm thử tính năng và đánh giá rủi ro.

### 10.3. Chạy dưới quyền người dùng

Confinement áp dụng cho tiến trình Snap; chạy lệnh ứng dụng bằng `sudo` có thể tạo file dưới tài khoản root hoặc làm sai môi trường người dùng. Dùng tài khoản người dùng để chạy ứng dụng, và chỉ dùng `sudo` cho lệnh quản trị đã nêu.

Không gán lỗi quyền dữ liệu cho Snap một cách máy móc nếu trước đó ứng dụng đã được chạy bằng tài khoản khác hoặc file được tạo thủ công.

## 11. Thực hành chính: cài, quan sát, refresh và remove một snap thử nghiệm

### 11.1. Điều kiện và phạm vi

Dùng máy Ubuntu thử nghiệm/VM có mạng và snapd hoạt động. Nếu không có snapd, quyền quản trị hoặc mạng, hoàn thành phần truy vấn cục bộ và ghi giới hạn; không thay máy production để đạt đủ bước.

Snap `hello-world` là đối tượng thực hành. Trước khi cài, kiểm tra nó chưa có hoặc xác định rõ nếu đã có từ trước:

~~~bash
snap list hello-world
~~~

Nếu đã cài trước:

- Không gỡ bản cài của người khác chỉ vì bài học dùng cùng tên.
- Chỉ làm phần quan sát (`snap info`, `snap list`, `snap refresh --list`, `snap changes`) hoặc dùng một snap thử nghiệm khác đã được người quản trị cho phép.
- Ghi “không có quyền sở hữu đối tượng thực hành”.

Không yêu cầu đăng nhập Store cho snap công khai. Không cài snap classic/devmode/dangerous.

### 11.2. Bước 1 — Ghi ngữ cảnh

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
snap version
snap list
~~~

Ghi phiên bản snapd, bản Ubuntu, danh sách snap trước bài và có lỗi dịch vụ/mạng không. Đầu ra list có thể chứa base/system snap; không cần liệt kê lại mọi dòng trong báo cáo nếu đã lưu bản đầy đủ.

### 11.3. Bước 2 — Đọc thông tin đối tượng

~~~bash
snap info hello-world
snap info --verbose hello-world
~~~

Ghi tên nhà phát hành, kênh stable mặc định/tracking có thể chọn, Version/Rev được công bố, confinement và lệnh. Không coi số trong ví dụ tài liệu là kết quả máy của bạn.

Nếu Store không truy cập được, giữ lỗi và chuyển sang truy vấn trạng thái cục bộ nếu snap đã có. Không đổi sang edge để né lỗi mạng.

### 11.4. Bước 3 — Cài và theo dõi change

Chỉ chạy nếu `hello-world` chưa có và môi trường cho phép:

~~~bash
sudo snap install hello-world
~~~

Ngay sau đó:

~~~bash
snap changes
~~~

Chọn ID có Summary liên quan cài `hello-world`:

~~~bash
snap tasks ID
~~~

Ghi trạng thái Done/Error/Doing, thời điểm và task đáng chú ý. Không chạy abort để làm bài gọn. Nếu change lỗi, giữ lỗi và không gọi lại install liên tục trước khi hiểu trạng thái.

### 11.5. Bước 4 — Xác minh list, lệnh và revision

~~~bash
snap list hello-world
snap list --all hello-world
snap run hello-world
~~~

Điền:

| Mục | Trước | Sau cài |
|---|---|---|
| Có snap/instance không? | ... | ... |
| Version | ... | ... |
| Rev | ... | ... |
| Tracking | ... | ... |
| Publisher/Notes | ... | ... |
| Lệnh chạy được không? | ... | ... |

Đọc Tracking trong `snap list`. Nếu phiên bản hỗ trợ, `snap refresh --tracking hello-world` cũng là một truy vấn kênh; nếu báo không có tùy chọn, dùng `list`/`info` thay vì đổi hệ thống.

Nếu lệnh in chào hỏi thành công, đó là kiểm thử chức năng hẹp của snap hello-world. Không dùng nó để kết luận snapd của máy không có vấn đề nào khác.

### 11.6. Bước 5 — Kiểm tra rồi refresh trong phạm vi snap thử

~~~bash
snap refresh --time
snap refresh --list
~~~

Ghi thông tin timer và có revision mới được liệt kê không. `--list` không refresh.

Chỉ khi môi trường cho phép và bạn muốn hoàn thành thao tác cập nhật đối tượng thử nghiệm:

~~~bash
sudo snap refresh hello-world
~~~

Sau đó xem:

~~~bash
snap changes
snap tasks ID
snap list hello-world
snap run hello-world
~~~

`ID` ở đây phải là change thật liên quan lần refresh. Nếu lệnh chỉ báo không có cập nhật và không tạo change mới, ghi điều đó; không lấy một ID cũ làm bằng chứng cho lần refresh hiện tại.

Nếu không có bản mới, ghi đúng “không có thay đổi revision trong lần refresh”. Không đổi kênh để buộc bài có bản nâng.

### 11.7. Bước 6 — Remove mặc định và kiểm tra snapshot

Chỉ gỡ snap do bạn vừa cài trong môi trường thử nghiệm, không gỡ bản cài có trước:

~~~bash
sudo snap remove hello-world
~~~

Theo dõi:

~~~bash
snap changes
snap list hello-world
snap saved
~~~

Ghi:

- Change remove có Done không?
- Snap còn trong list không?
- Có snapshot auto cho hello-world không?
- Snapshot có ID, tuổi, Rev và kích thước nào?
- Dữ liệu thử có cần restore/forget không?

Không gọi `snap forget` trong bài chính. Dữ liệu snapshot là bằng chứng để giải thích remove mặc định khác purge.

### 11.8. Bước 7 — Nếu không thể cài hoặc remove

Báo cáo vẫn hợp lệ nếu ghi:

~~~text
snapd:
Quyền:
Mạng/Store:
hello-world đã có trước hay chưa:
Bước thực hiện được:
Bước không thực hiện vì:
Dữ liệu quan sát thay thế:
~~~

Dùng `snap list`, `snap version`, `snap info` và `snap refresh --time` nếu chúng chạy được. Không bịa Version/Rev hoặc trạng thái change.

### 11.9. Mẫu báo cáo vòng đời

~~~text
Môi trường / thời điểm:
Phiên bản snap và snapd:
Đối tượng đã cài trước bài hay do bài tạo:

Thông tin trước cài:
- Tên / Publisher:
- Kênh / confinement:
- Lệnh ứng dụng:
- Điều kiện quyền / mạng:

Cài:
- Lệnh:
- Change ID / trạng thái / task liên quan:
- Version / Rev / Tracking sau cài:
- Kiểm thử lệnh và kết quả:

Refresh:
- Kết quả --time / --list:
- Có yêu cầu refresh thật không:
- Change mới nếu có:
- Version / Rev / Tracking trước và sau:
- Kiểm thử sau refresh:

Remove:
- Có quyền gỡ đối tượng này không:
- Lệnh và trạng thái change:
- Kết quả list sau gỡ:
- Snapshot quan sát được:
- Đã dùng purge hoặc forget không:

Lỗi / giới hạn:
- Thông báo chính xác:
- Bước chưa thực hiện và lý do:
- Dữ liệu nào chưa xác nhận:
~~~

Nếu gặp lỗi, phân biệt thiếu lệnh `snap`, không kết nối snapd, không truy cập Store, thiếu quyền, không có snap/kênh phù hợp và một change đang xử lý. Những tình huống này không dùng cùng một cách sửa.

Ghi lỗi và trạng thái trước; không thêm cờ giảm confinement, đổi kênh hay xóa dữ liệu quản lý để làm mất thông báo. Với vấn đề mạng, một lần truy vấn thất bại không chứng minh ứng dụng đã cài bị hỏng. Với change đang chạy, xem task thay vì tạo hàng loạt yêu cầu mới.

## 12. Bài tập tình huống

Các ca độc lập; không gộp Version/Rev hoặc trạng thái từ máy thật vào dữ kiện giả.

### Bài 1 — Version và Rev

~~~text
Name: demo-editor
Version: 4.2
Rev: 120
Tracking: latest/stable
~~~

a. 4.2 và 120 đại diện cho điều gì?

b. Có thể so Rev 120 với Rev 90 của một snap khác để nói bản nào mới hơn không?

c. Tracking cho biết điều gì?

### Bài 2 — Cài mặc định và lệnh chạy

`snap install demo-viewer` thành công. `snap list` có tên snap nhưng gõ `demo-viewer` báo không tìm thấy lệnh.

a. Có thể kết luận cài thất bại không?

b. Nên xem thông tin nào?

c. Thử `snap run demo-viewer` có phải một cách điều tra hợp lý không?

### Bài 3 — Auto-refresh và refresh --list

`snap refresh --list` liệt kê một bản mới. Người dùng nói “lệnh này đã cập nhật ứng dụng”.

a. Đúng hay sai?

b. Lệnh nào yêu cầu refresh tường minh một snap?

c. Vì sao revision có thể thay đổi giữa --list và lệnh thật?

### Bài 4 — Changes và tasks

~~~text
snap changes:
ID 51  Doing  Refresh "demo-editor" snap
~~~

`snap tasks 51` có một task tải dữ liệu đang Error.

a. Có thể gọi refresh hoàn tất không?

b. Cần ghi những gì?

c. Có nên gọi lại refresh liên tục hoặc xóa dữ liệu snapd thủ công không?

### Bài 5 — Remove và purge

Một người chạy `snap remove demo-editor`, sau đó thấy một snapshot tự động.

a. Snapshot nói gì về thao tác remove?

b. `remove --purge` khác gì về snapshot tự động?

c. Có thể gọi snapshot là backup toàn bộ hệ điều hành không?

### Bài 6 — Dữ liệu dùng chung

Sau `snap revert demo-editor`, ứng dụng chạy bản cũ nhưng dữ liệu trong cơ sở dữ liệu vẫn có bản ghi mới.

a. Có mâu thuẫn không?

b. Vùng dữ liệu nào có thể tồn tại giữa các revision?

c. Cần kiểm tra gì trước khi kết luận revert không hoạt động?

### Bài 7 — Kênh beta

Một snap đang theo dõi `latest/stable`. Người dùng muốn có tính năng chỉ xuất hiện ở `latest/beta` và chạy:

~~~bash
sudo snap refresh demo-editor --channel=latest/beta
~~~

a. Lệnh có thể đổi những gì?

b. Có nên làm trên máy production chỉ vì Version beta cao hơn không?

c. Cần ghi gì để quay lại kênh stable nếu được chấp nhận?

### Bài 8 — Confinement

Một snap yêu cầu `--classic`. Người hỗ trợ nói “Snap luôn bị cô lập nên cờ này không quan trọng”.

a. Câu đó đúng không?

b. Classic khác strict ở điểm nào?

c. Có nên đổi sang `--devmode` nếu cài classic không phù hợp không?

### Bài 9 — Hold

`snap list` ghi `held` trong Notes. Người dùng chạy refresh chung và snap không đổi, nhưng refresh nhắm đích snap lại có thể tiến hành theo tài liệu.

a. Có mâu thuẫn không?

b. Cần biết phạm vi hold nào?

c. Có nên bỏ hold mà không hỏi lý do vận hành không?

### Bài 10 — Lẫn APT và Snap

`apt list --upgradable` có bản APT mới của một ứng dụng, còn `snap list` có snap cùng tên.

a. Có đủ để nói Snap đã được cập nhật không?

b. Cần xác định bản đang chạy bằng cách nào?

c. Vì sao chạy `apt upgrade` không phải cách refresh Snap?

### Bài 11 — Snap đã có trước

`snap list hello-world` cho thấy snap đã cài trước bài. Người học muốn chạy `sudo snap remove hello-world` rồi cài lại để “đo từ đầu”.

a. Có nên làm nếu không có quyền sở hữu snap không?

b. Có thể hoàn thành bài thế nào?

c. Vì sao không được coi việc gỡ bản của người khác là dọn môi trường?

### Bài 12 — Sửa câu nhớ sai

Đánh dấu đúng/sai và sửa câu sai:

1. `snap list` liệt kê mọi ứng dụng có thể cài trên Store.
2. Version và Rev của một snap có cùng ý nghĩa.
3. `snap refresh --list` là truy vấn dự kiến cập nhật.
4. `snap changes` cho ID giao dịch, không phải Rev ứng dụng.
5. `remove --purge` tạo snapshot tự động trước khi gỡ.
6. Strict confinement làm ứng dụng không bao giờ dùng được mạng.
7. Có thể đăng nhập Store tùy mục đích, không phải mọi tương tác snapd đều bắt buộc.
8. Remove mặc định có thể giữ snapshot dữ liệu theo chính sách snapd.
9. `snap run` luôn phải chạy bằng sudo.
10. Không có bản refresh mới là một kết quả hợp lệ.

## 13. Hướng dẫn đáp án

### Bài 1

a. Version là chuỗi phiên bản do nhà phát triển gán; Rev là số định danh revision do Store cấp.

b. Không. Rev chỉ có ý nghĩa trong phạm vi snap/revision tương ứng, không phải thang chung giữa các ứng dụng.

c. Nó cho biết kênh mà snap đang theo dõi để nhận cập nhật.

### Bài 2

a. Không. Snap có thể cài nhưng tên lệnh ứng dụng khác hoặc cần alias.

b. Xem `snap info demo-viewer`, phần commands/aliases và `snap list demo-viewer`.

c. Có, nếu đúng tên ứng dụng mà snap cung cấp. Nó giúp phân biệt vấn đề PATH/tên lệnh với trạng thái cài.

### Bài 3

a. Sai. `--list` chỉ hiển thị bản sẽ được cập nhật theo lần refresh; chưa thực hiện refresh.

b. `sudo snap refresh demo-editor`.

c. Store, kênh, hold, lịch hoặc trạng thái máy có thể đổi giữa hai thời điểm; bản kế hoạch không giữ chỗ cho thao tác sau.

### Bài 4

a. Không. Change còn Doing và task tải Error, nên chưa hoàn tất thành công.

b. Ghi ID, trạng thái, task lỗi, thông báo, thời điểm và kết quả `snap list`/`snap info` hiện tại.

c. Không. Hiểu lỗi và trạng thái trước; không xóa dữ liệu quản lý hoặc gọi lại mù quáng.

### Bài 5

a. Remove mặc định đã tạo snapshot dữ liệu trước/quanh thao tác theo chính sách hỗ trợ; còn phải xem change đã Done chưa.

b. `--purge` tắt việc tạo snapshot tự động cho lần remove đó.

c. Không. Snapshot chỉ bao phủ dữ liệu Snap trong phạm vi được lưu, không phải bản sao toàn bộ hệ điều hành hay mọi dữ liệu người dùng.

### Bài 6

a. Không. Revert revision/configuration và dữ liệu dùng chung có thể có phạm vi khác.

b. `SNAP_COMMON` và `SNAP_USER_COMMON` dùng chung giữa revision; dữ liệu theo revision nằm ở các vùng riêng.

c. Đọc revision active, tracking, vùng dữ liệu, snapshot/restore và hành vi migration của ứng dụng. Không kết luận chỉ từ Version hiển thị.

### Bài 7

a. Có thể đổi kênh Tracking và revision được cài.

b. Không nên mặc định. Beta có rủi ro/phạm vi kiểm thử khác stable; cần mục đích, môi trường và tiêu chí quay lại.

c. Ghi kênh trước, phiên bản/revision, lệnh chuyển lại stable và kế hoạch kiểm thử dữ liệu/cấu hình.

### Bài 8

a. Sai.

b. Strict dùng confinement và interfaces để giới hạn truy cập; classic cho phép truy cập hệ thống gần với ứng dụng truyền thống hơn và cần được hiểu/chấp nhận riêng.

c. Không. Devmode là chế độ phát triển với giới hạn khác và không phải bản thay thế an toàn cho classic.

### Bài 9

a. Không nhất thiết. Phạm vi hold cho refresh chung/auto và refresh tường minh theo đích có thể khác.

b. Xác định snap cụ thể hay toàn hệ thống, thời hạn, ai đặt và lý do vận hành.

c. Không. Giữ nguyên cho tới khi có quyết định phù hợp và hiểu tác động.

### Bài 10

a. Không. Hai hệ quản lý gói khác nhau.

b. Dùng `type -a`/đường dẫn lệnh, `snap list`, `snap info` và kiểm tra bản thực thi phù hợp.

c. `apt upgrade` chỉ làm việc với gói APT; Snap do snapd quản lý qua `snap refresh`.

### Bài 11

a. Không. Gỡ bản cài của người khác là thay đổi không được ủy quyền.

b. Chỉ quan sát, dùng một snap thử nghiệm được cho phép hoặc ghi giới hạn “đã cài trước”.

c. Nó có thể ảnh hưởng môi trường, xóa dữ liệu nội bộ ứng dụng và làm mất trạng thái cài đặt ban đầu. Snapshot nếu có vẫn cần được xác nhận riêng.

### Bài 12

| Câu | Đáp án | Giải thích |
|---|---|---|
| 1 | Sai | `snap list` chỉ liệt kê snap đã cài |
| 2 | Sai | Version do nhà phát triển gán; Rev là định danh Store |
| 3 | Đúng | Không tự refresh |
| 4 | Đúng | Change ID khác Revision |
| 5 | Sai | `--purge` bỏ snapshot tự động |
| 6 | Sai | Interfaces có thể cấp quyền mạng theo snap |
| 7 | Đúng | Đăng nhập không bắt buộc cho mọi tương tác |
| 8 | Đúng | Remove mặc định có thể tạo snapshot |
| 9 | Sai | Chạy ứng dụng thường bằng tài khoản người dùng |
| 10 | Đúng | Có thể không có revision mới trong kênh đang theo dõi |

## 14. Tự đánh giá trước khi kết thúc

Bạn đạt mục tiêu khi có thể:

- Xác định đúng snap/instance và không nhầm với bản APT.
- Đọc Version, Rev, Tracking, Publisher, Notes và confinement.
- Phân biệt truy vấn (`list`, `info`, `refresh --list`, `changes`) với thao tác thay đổi (`install`, `refresh`, `remove`).
- Theo dõi change/tasks thay vì dựa vào việc terminal đã trả về.
- Hiểu snapshot mặc định, `--purge`, vùng dữ liệu dùng chung và giới hạn restore.
- Ghi rõ môi trường, quyền, mạng, kênh và điều chưa xác nhận.

Vòng đời Snap được quản trị an toàn khi mỗi bước có đối tượng rõ, phạm vi thay đổi được đọc trước và trạng thái sau được xác minh. Một bài thực hành không tạo revision mới hoặc không thể cài do môi trường vẫn có thể hoàn thành nếu báo cáo trung thực dữ liệu quan sát và giới hạn của nó.

