# Tệp, thư mục, liên kết và quan hệ với đối tượng đang mở

Khi một chương trình mở một đường dẫn, hệ thống tệp phải giải quyết nhiều khái niệm khác nhau: tên trong thư mục, đối tượng lưu trữ thực tế, liên kết tới đối tượng, quyền truy cập và handle mà chương trình dùng sau khi mở. Những khái niệm này có liên quan nhưng không phải một. Một tên tệp có thể bị đổi hoặc xóa trong khi chương trình vẫn giữ đối tượng đang mở; nhiều tên có thể cùng trỏ tới một đối tượng; một symbolic link có thể dẫn tới một đường dẫn khác; và một thư mục chủ yếu quản lý quan hệ giữa tên với đối tượng.

Hiểu rõ các quan hệ này giúp giải thích những hành vi tưởng như bất ngờ: vì sao xóa tên tệp không nhất thiết làm dữ liệu biến mất ngay, vì sao hai đường dẫn có thể truy cập cùng một nội dung, vì sao symbolic link có thể bị hỏng, hoặc vì sao một tiến trình tiếp tục đọc được tệp sau khi tên của nó đã bị xóa khỏi thư mục.

Bài học thuộc chương **Hệ thống tệp** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ dùng mô hình filesystem phổ biến; tên cấu trúc như inode, file descriptor, handle, file object và semantics xóa/đổi tên khác nhau giữa hệ điều hành và loại filesystem.

## 1. Hệ thống tệp quản lý những gì?

**Filesystem (hệ thống tệp)** tổ chức dữ liệu bền vững thành các đối tượng có tên và cấu trúc phân cấp để chương trình có thể tạo, tìm, đọc, ghi, đổi tên và xóa.

Một filesystem thường quản lý:

- **File data:** nội dung của tệp, có thể là văn bản, ảnh, dữ liệu nhị phân hoặc nội dung tùy định dạng.
- **Metadata:** kích thước, thời điểm, quyền, chủ sở hữu, loại đối tượng và thông tin quản lý khác.
- **Directory:** cấu trúc ánh xạ tên sang đối tượng trong hệ thống tệp.
- **Links:** các tên hoặc đường dẫn dẫn tới đối tượng.
- **Open state:** trạng thái của đối tượng đang được tiến trình mở, bao gồm handle và thông tin truy cập.
- **Storage allocation:** cách dữ liệu và metadata được bố trí trên thiết bị hoặc tầng lưu trữ.

Không nên đồng nhất filesystem với thiết bị lưu trữ. Một filesystem có thể nằm trên SSD, đĩa cứng, vùng mạng, bộ nhớ ảo hoặc một lớp lưu trữ khác. Một số filesystem cũng tồn tại hoàn toàn trong RAM.

## 2. Tên tệp, directory entry và file object

Ba lớp cơ bản cần phân biệt:

1. **Tên (name):** chuỗi mà người dùng hoặc chương trình dùng để tìm một mục, chẳng hạn report.txt.
2. **Directory entry:** mục trong thư mục liên kết một tên với đối tượng được filesystem quản lý.
3. **File object:** đối tượng đại diện cho tệp hoặc loại đối tượng filesystem khác, chứa metadata và liên hệ tới nội dung dữ liệu.

Trong nhiều filesystem kiểu Unix, file object thường được đại diện bởi inode. Một số hệ điều hành dùng cấu trúc hoặc tên khác; vì vậy **inode là ví dụ triển khai**, không phải khái niệm bắt buộc của mọi filesystem.

~~~mermaid
flowchart TD
    D["Thư mục /data"] --> E1["Directory entry: report.txt"]
    E1 --> O["File object / inode"]
    O --> M["Metadata"]
    O --> B["Các block hoặc extent dữ liệu"]
~~~

Directory entry giúp tìm đối tượng bằng tên. File object giữ thông tin về đối tượng và dữ liệu. Việc tách hai lớp này cho phép một đối tượng có nhiều tên và cho phép tên bị thay đổi mà đối tượng vẫn tồn tại.

### 2.1. Tên không phải là nội dung tệp

Tên report.txt chỉ là một định danh trong một thư mục. Nội dung thực tế được filesystem quản lý ở nơi khác. Đổi tên thường thay đổi directory entry hoặc quan hệ tên, không nhất thiết phải di chuyển toàn bộ dữ liệu của tệp.

Hai tên khác nhau có thể trỏ tới cùng file object. Ngược lại, hai tệp có nội dung byte giống hệt nhau vẫn có thể là hai file object độc lập.

### 2.2. Metadata và dữ liệu

Metadata có thể bao gồm:

- Loại đối tượng: file thường, directory, symbolic link, device hoặc loại khác.
- Kích thước logic.
- Chủ sở hữu và nhóm.
- Quyền truy cập hoặc ACL.
- Thời điểm tạo, sửa đổi nội dung, thay đổi metadata hoặc truy cập.
- Số liên kết cứng trong filesystem hỗ trợ khái niệm này.
- Thông tin vị trí hoặc cách cấp phát dữ liệu.

Các trường cụ thể và ý nghĩa timestamp thay đổi theo filesystem và hệ điều hành. Không phải mọi filesystem đều lưu hoặc cập nhật cùng bộ metadata.

## 3. Thư mục là cấu trúc ánh xạ tên

**Directory (thư mục)** là một đối tượng filesystem chứa các mục tên và liên kết chúng với đối tượng khác. Có thể hình dung thư mục như một bảng tra cứu:

~~~text
Directory: /project

"readme.txt"  -> file object A
"images"      -> directory object B
"latest"      -> symbolic link object C
"archive"     -> file object D
~~~

Thư mục cho phép tổ chức không gian tên theo cấu trúc phân cấp. Một thư mục có thể chứa mục trỏ tới tệp, thư mục con hoặc liên kết, tùy quy tắc filesystem.

### 3.1. Đường dẫn

**Path (đường dẫn)** mô tả cách đi qua các thành phần tên để tìm đối tượng:

- Đường dẫn tuyệt đối bắt đầu từ một gốc namespace, ví dụ /project/readme.txt.
- Đường dẫn tương đối được diễn giải từ thư mục hiện hành hoặc một thư mục gốc được chỉ định, ví dụ images/logo.png.
- Dấu phân cách thành phần đường dẫn và cách biểu diễn gốc phụ thuộc hệ điều hành.

Một path không nhất thiết là định danh ổn định của một đối tượng. Directory entry có thể bị đổi tên, xóa hoặc thay thế; symbolic link ở giữa đường dẫn cũng có thể được đổi đích.

### 3.2. Thư mục hiện hành

Tiến trình thường có khái niệm **current working directory (thư mục làm việc hiện hành)** để diễn giải đường dẫn tương đối. Thay đổi thư mục hiện hành làm thay đổi cách diễn giải các path tương đối trong ngữ cảnh tiến trình.

Đường dẫn tương đối vì thế phụ thuộc trạng thái tiến trình. Một thư viện hoặc thành phần xử lý path nên xác định rõ thư mục gốc dùng để phân giải, đặc biệt khi chạy trong dịch vụ hoặc môi trường đa luồng.

### 3.3. Dấu chấm và dấu chấm chấm

Trong nhiều hệ thống kiểu Unix, thành phần dấu chấm đại diện cho thư mục hiện tại và dấu chấm chấm đại diện cho thư mục cha. Đây là các thành phần tên đặc biệt theo quy ước filesystem. Với mount point, namespace hoặc một số loại filesystem, cách quan sát quan hệ cha có thể phức tạp hơn một cây thư mục đơn giản.

## 4. File thường, thư mục và các loại đối tượng khác

Tên tệp không cho biết chắc loại đối tượng. Phần mở rộng như .txt, .jpg hoặc .log thường là quy ước của ứng dụng, không phải bằng chứng đáng tin cậy về loại filesystem object.

Các loại thường gặp:

| Loại | Vai trò |
| --- | --- |
| **Regular file** | Lưu nội dung dữ liệu thông thường. |
| **Directory** | Ánh xạ tên tới các mục trong thư mục. |
| **Symbolic link** | Lưu một đường dẫn làm đích liên kết. |
| **Device object** | Đại diện cho giao diện thiết bị theo cơ chế hệ thống. |
| **Named pipe / FIFO** | Cung cấp kênh giao tiếp theo mô hình pipe. |
| **Socket object** | Đại diện cho điểm giao tiếp cục bộ hoặc tài nguyên socket tùy hệ thống. |

Một số loại đối tượng không lưu nội dung như tệp thông thường. Đọc hoặc ghi chúng có thể kích hoạt hành vi của kernel hoặc driver thay vì thao tác với các byte trên thiết bị lưu trữ.

## 5. Hard link là gì?

**Hard link (liên kết cứng)** là một directory entry khác cùng tham chiếu tới một file object trong cùng filesystem, theo mô hình filesystem hỗ trợ hard link.

Ví dụ:

~~~text
/project/report.txt  ----\
                         +----> File object X
/archive/report.bak  ----/
~~~

Hai tên cùng trỏ tới một đối tượng. Nếu ứng dụng mở một tên rồi ghi nội dung, khi mở tên còn lại nó sẽ thấy nội dung của cùng đối tượng (theo semantics truy cập và cache của filesystem).

### 5.1. Link count

Trong filesystem kiểu Unix, file object thường có **link count** cho biết số directory entry hard link đang tham chiếu tới nó. Tạo thêm hard link làm số này tăng; xóa một tên làm số này giảm.

Khi link count về 0, đối tượng không còn tên hard link trong namespace đó. Nhưng nếu vẫn còn handle/open reference hoặc cơ chế giữ đối tượng khác, dữ liệu chưa nhất thiết được thu hồi ngay.

Không phải mọi filesystem hoặc hệ điều hành đều trình bày link count theo cùng cách. Hard link cũng thường bị giới hạn trong cùng filesystem và thường không được phép tạo cho thư mục thông thường để tránh chu trình trong cây thư mục.

### 5.2. Xóa một hard link

Giả sử:

~~~text
report.txt  ----> File object X
backup.txt  ----> File object X
~~~

Xóa report.txt loại bỏ một directory entry. backup.txt vẫn tham chiếu tới X, nên nội dung vẫn có thể được truy cập qua tên còn lại.

Điều này cho thấy thao tác xóa tên và thu hồi file object là hai việc khác nhau.

## 6. Symbolic link là gì?

**Symbolic link (symlink, liên kết mềm)** là một filesystem object chứa đích dưới dạng đường dẫn. Khi phân giải path, hệ thống có thể đi theo symlink để tiếp tục tìm đối tượng ở đường dẫn được lưu.

Ví dụ:

~~~text
/project/current -> /releases/v3
/releases/v3/app.bin -> File object Y
~~~

current là một symlink có nội dung đích /releases/v3. Khi ứng dụng truy cập /project/current/app.bin, path resolver đi qua symlink rồi tiếp tục tìm app.bin.

### 6.1. Symlink khác hard link

| Đặc điểm | Hard link | Symbolic link |
| --- | --- | --- |
| Đối tượng được directory entry tham chiếu | Cùng file object đích | Một symlink object riêng |
| Nội dung lưu | Không lưu path đích | Lưu path đích |
| Đổi tên/xóa tên đích | Các hard link khác vẫn trỏ cùng object | Symlink có thể trở thành dangling |
| Qua filesystem khác | Thường không | Có thể trỏ tới path ở filesystem khác nếu namespace cho phép |
| Thư mục | Thường bị hạn chế | Có thể trỏ tới thư mục |
| Path resolution | Không cần đi theo một path mới | Resolver đi theo đích symlink |

### 6.2. Dangling symlink

Symlink có thể tồn tại nhưng đường dẫn đích không còn tồn tại hoặc không thể truy cập. Trường hợp này thường gọi là **dangling symlink**.

Ví dụ:

~~~text
/project/current -> /releases/v2

/releases/v2 đã bị xóa hoặc đổi tên
~~~

Đường dẫn /project/current vẫn có thể được liệt kê như một symlink, nhưng thao tác đi theo nó để mở đích sẽ thất bại.

### 6.3. Symlink có thể tạo vòng

Một symlink có thể trỏ tới chính nó hoặc tạo chuỗi quay lại một thành phần trước đó:

~~~text
/a/link1 -> /b/link2
/b/link2 -> /a/link1
~~~

Path resolver cần giới hạn số lần đi theo symlink hoặc phát hiện chu trình để tránh lặp vô hạn. Ứng dụng nên xử lý lỗi phân giải đường dẫn thay vì giả định symlink luôn dẫn tới đích hợp lệ.

## 7. Path resolution: hệ thống tìm đối tượng như thế nào?

Khi ứng dụng yêu cầu mở một path, kernel hoặc filesystem resolver thường xử lý từng thành phần:

1. Xác định namespace/gốc bắt đầu: root, current directory hoặc directory handle được chỉ định.
2. Tìm directory entry cho thành phần tên tiếp theo.
3. Kiểm tra quyền tìm kiếm/traverse trên thư mục.
4. Nếu entry là symlink và chính sách cho phép đi theo, đọc path đích và tiếp tục phân giải.
5. Kiểm tra loại đối tượng ở các thành phần trung gian.
6. Xác định đối tượng cuối cùng và kiểm tra quyền thao tác.
7. Tạo hoặc trả handle/open reference theo API.

~~~mermaid
flowchart TD
    A["Ứng dụng gửi path"] --> B["Chọn root / current directory / directory handle"]
    B --> C["Tra cứu directory entry"]
    C --> D{"Entry là symlink?"}
    D -- "Có và được phép follow" --> E["Đọc path đích và tiếp tục resolve"]
    E --> C
    D -- "Không hoặc không follow" --> F["Xác định đối tượng cuối"]
    F --> G["Kiểm tra quyền và flags"]
    G --> H["Trả handle hoặc lỗi"]
~~~

Sơ đồ đơn giản hóa. Path resolver thực tế cần xử lý mount point, namespace, symbolic link tương đối, quyền, race condition và các quy tắc riêng của hệ điều hành.

### 7.1. Symlink tương đối

Đích symlink có thể là path tương đối. Path này thường được diễn giải tương đối với thư mục chứa symlink, không nhất thiết tương đối với current working directory của tiến trình.

Ví dụ:

~~~text
/opt/app/current -> ../releases/v4
~~~

Đích được phân giải từ thư mục chứa current, theo quy tắc của filesystem/OS. Khi di chuyển symlink sang thư mục khác, cùng chuỗi đích có thể dẫn tới nơi khác.

### 7.2. Quyền trên đường dẫn

Để đi qua một thư mục, tiến trình thường cần quyền traverse/search trên thư mục đó. Có quyền đọc nội dung một tệp không tự động có nghĩa có thể tìm tới tệp nếu một thư mục cha không cho phép traverse.

Tương tự, quyền liệt kê tên trong thư mục và quyền đi qua một thư mục là các khái niệm có thể tách biệt.

## 8. Mount point và namespace

Một filesystem có thể được gắn vào một vị trí trong cây thư mục thông qua **mount point**. Khi path resolver đi tới vị trí đó, nó tiếp tục tra cứu trong filesystem được gắn thay vì filesystem chứa thư mục mount ban đầu.

~~~mermaid
flowchart TD
    R["Root filesystem /"] --> H["/home"]
    R --> D["/data (mount point)"]
    D --> F["Filesystem B"]
    H --> U["/home/user"]
~~~

Sơ đồ thể hiện một filesystem được gắn tại /data. Tên đường dẫn vẫn có dạng cây thống nhất, trong khi dữ liệu phía sau mount point có thể thuộc thiết bị hoặc filesystem khác.

### 8.1. Mount không nhất thiết là thiết bị vật lý

Filesystem được mount có thể đến từ:

- Phân vùng hoặc thiết bị lưu trữ.
- Volume logic.
- Filesystem mạng.
- Filesystem trong RAM.
- Filesystem ảo do kernel hoặc runtime cung cấp.
- Một lớp filesystem khác.

Vì vậy, mount point là khái niệm tổ chức namespace và định tuyến truy cập, không chỉ là vị trí gắn một ổ đĩa vật lý.

### 8.2. Mount namespace

Một số hệ thống cho phép các tiến trình hoặc nhóm tiến trình nhìn thấy các cây mount khác nhau. Đây là cơ sở cho một phần cơ chế cách ly filesystem trong container.

Hai tiến trình có thể dùng cùng chuỗi path /data/config nhưng nhìn thấy đối tượng khác nhau do mount namespace khác nhau. Path vì thế cần được hiểu trong ngữ cảnh namespace, root và thư mục hiện hành của tiến trình.

## 9. Open handle và đối tượng đang mở

Khi ứng dụng mở một tệp, hệ thống thường tạo một **open handle** hoặc định danh trong ngữ cảnh tiến trình. Handle cho phép các thao tác tiếp theo tham chiếu đối tượng đang mở mà không phải phân giải lại path mỗi lần.

Các tên thường gặp:

- **File descriptor:** định danh số nguyên trong nhiều API kiểu Unix.
- **Handle:** định danh tài nguyên trong nhiều API/hệ điều hành khác.
- **Open file description / open instance:** trạng thái mở được kernel quản lý, có thể chứa offset và flags.
- **File object:** đối tượng filesystem được mở.

Tên và cách tách cấu trúc không giống nhau ở mọi hệ điều hành. Mô hình quan trọng là: **path dùng để tìm đối tượng; handle dùng để thao tác với đối tượng đã mở**.

~~~mermaid
flowchart TD
    P["Path: /docs/report.txt"] --> R["Path resolution"]
    R --> E["Directory entry"]
    E --> O["File object"]
    O --> H["Open handle trong tiến trình"]
    H --> S["Read / write / seek / query"]
~~~

Sau khi mở thành công, thao tác qua handle thường tiếp tục tham chiếu open instance đã được tạo. Nếu tên đường dẫn thay đổi sau đó, handle không nhất thiết bị ảnh hưởng.

## 10. Open file description và trạng thái mở

Trong một mô hình phổ biến, kernel giữ một cấu trúc trạng thái cho mỗi lần mở. Cấu trúc này có thể chứa:

- Vị trí đọc/ghi hiện tại (file offset).
- Chế độ truy cập.
- Trạng thái append hoặc các flags khác.
- Tham chiếu tới file object.
- Trạng thái khóa hoặc I/O liên quan.

File descriptor hoặc handle của tiến trình có thể trỏ tới open instance đó. Một số thao tác nhân bản handle có thể tạo định danh mới nhưng vẫn chia sẻ cùng open instance; một thao tác mở path lần nữa thường tạo open instance khác. Chi tiết phụ thuộc API và hệ điều hành.

### 10.1. File offset

Với tệp có thể truy cập theo vị trí, open instance có thể duy trì offset cho lần đọc/ghi tuần tự tiếp theo.

~~~text
open file -> offset = 0
read 100 bytes -> offset = 100
read 50 bytes  -> offset = 150
seek to 20     -> offset = 20
~~~

Nếu hai handle chia sẻ cùng open instance, chúng có thể cùng ảnh hưởng một offset. Nếu mỗi lần mở tạo open instance riêng, offset thường độc lập. Không nên suy ra quan hệ offset chỉ từ việc hai handle có cùng path; cần biết chúng được tạo hoặc nhân bản theo cách nào.

### 10.2. Hai lần mở cùng path

Hai lần gọi open trên cùng path có thể:

- Tạo hai open instance độc lập.
- Có offset độc lập.
- Vẫn tham chiếu cùng file object nếu path resolve tới cùng đối tượng.

Điều này cho thấy file object và open instance là hai lớp khác nhau. Hai open instance có thể cùng thao tác một đối tượng nhưng mang trạng thái mở riêng.

## 11. Xóa tên tệp và đối tượng đang mở

Một trong những hành vi quan trọng là **xóa directory entry không nhất thiết hủy ngay file object đang mở**.

Trong mô hình Unix-like:

1. Tiến trình mở report.txt, nhận handle H tới file object X.
2. Một tiến trình xóa tên report.txt khỏi thư mục.
3. Directory entry bị loại bỏ; link count giảm.
4. Handle H vẫn giữ tham chiếu tới X.
5. Tiến trình tiếp tục đọc/ghi qua H theo quyền và trạng thái mở.
6. Khi không còn hard link và không còn open reference cần giữ đối tượng, filesystem có thể thu hồi dữ liệu và metadata.

~~~mermaid
flowchart TD
    A["report.txt -> File object X"] --> B["Ứng dụng mở tệp"]
    B --> C["Handle H giữ open reference tới X"]
    C --> D["Xóa directory entry report.txt"]
    D --> E["Tên không còn trong thư mục"]
    C --> F["Handle H vẫn truy cập X"]
    F --> G["Đóng handle cuối / hết reference"]
    G --> H["Filesystem có thể thu hồi storage"]
~~~

Đây là semantics phổ biến trên hệ thống Unix-like. Một số hệ điều hành có chính sách chia sẻ/xóa khác: việc xóa có thể bị từ chối khi tệp đang mở, hoặc được đánh dấu delete-pending cho đến khi các handle đóng. Cần xem hợp đồng của nền tảng.

### 11.1. Unlink và close là hai thao tác khác nhau

- **Unlink/remove:** loại bỏ một tên hoặc liên kết khỏi namespace.
- **Close:** giải phóng handle/open reference của tiến trình.

Unlink không nhất thiết đóng các handle đang tồn tại. Close không nhất thiết xóa tên tệp khỏi thư mục.

### 11.2. Vì sao dung lượng chưa giảm ngay?

Nếu tệp đã bị unlink nhưng vẫn đang được mở, dữ liệu có thể tiếp tục chiếm storage. Một công cụ liệt kê thư mục không còn thấy tên tệp, nhưng dung lượng sử dụng vẫn chưa được thu hồi.

Khi handle cuối cùng đóng và không còn hard link hoặc reference khác giữ đối tượng, filesystem mới có thể thu hồi vùng dữ liệu. Thời điểm giải phóng vật lý có thể còn phụ thuộc journal, snapshot, copy-on-write, delayed allocation và cơ chế lưu trữ.

## 12. Rename và replace

**Rename** thay đổi tên hoặc vị trí của một directory entry. Trong cùng filesystem, thao tác đổi tên thường có thể cập nhật metadata mà không cần copy toàn bộ nội dung file.

Ví dụ:

~~~text
/tmp/new-config -> File object B
rename("/tmp/new-config", "/etc/app/config")
~~~

Sau khi rename thành công, path đích có thể tham chiếu tới B theo semantics của API. Các handle đã mở trước đó tiếp tục tham chiếu open instance cũ.

### 12.1. Rename trong cùng filesystem

Nhiều filesystem cung cấp thao tác rename nguyên tử đối với thay đổi tên trong cùng filesystem theo hợp đồng của hệ điều hành. Quan sát path thường thấy tên cũ hoặc tên mới, không thấy trạng thái trung gian do thao tác rename được công bố.

Tuy nhiên, "atomic rename" không đồng nghĩa dữ liệu đã bền vững sau mất điện. Durability có thể cần đồng bộ file và thư mục theo hợp đồng của filesystem/OS.

### 12.2. Rename qua filesystem khác

Một thao tác rename không phải lúc nào cũng có thể di chuyển đối tượng qua hai filesystem khác nhau. API có thể trả lỗi cross-device; ứng dụng thường phải copy dữ liệu sang đích rồi xóa nguồn theo một quy trình riêng.

Copy rồi xóa không có cùng semantics nguyên tử như rename trong cùng filesystem. Trong lúc thực hiện có thể tồn tại hai bản, hoặc chỉ có bản đích chưa hoàn chỉnh nếu lỗi xảy ra.

### 12.3. Thay thế một tên đang được mở

Một chương trình có thể ghi file mới ở path tạm rồi rename để thay thế path cấu hình hiện hành. Handle đang mở của tiến trình khác có thể tiếp tục tham chiếu đối tượng cũ, trong khi lần mở path mới nhận đối tượng mới.

Mẫu này hữu ích để cập nhật cấu hình an toàn, nhưng cần hiểu:

- Quy tắc atomicity của rename.
- Quyền và metadata của file mới.
- Handle cũ còn sống đến khi nào.
- Cần flush/sync dữ liệu và directory entry khi nào.
- Hành vi khi filesystem khác hoặc nền tảng có semantics khác.

## 13. Path và handle có tính ổn định khác nhau

Path là cách định vị qua namespace. Handle là tham chiếu tới tài nguyên đã được mở. Hai loại định danh có vòng đời và rủi ro khác nhau:

| Tình huống | Path | Handle đã mở |
| --- | --- | --- |
| Tệp bị đổi tên | Path cũ có thể không còn resolve | Handle thường vẫn tham chiếu đối tượng đã mở |
| Tệp bị unlink | Không còn tên đó trong thư mục | Handle có thể tiếp tục hoạt động theo semantics nền tảng |
| Symlink bị đổi đích | Path có thể resolve tới đối tượng khác | Handle cũ vẫn tham chiếu open instance cũ |
| Thư mục bị mount lại | Path có thể nhìn thấy filesystem khác | Handle cũ có thể vẫn giữ đối tượng/mount cũ tùy OS |
| Handle bị đóng | Path vẫn có thể resolve | Handle không còn hợp lệ để dùng |

Điều này quan trọng khi thiết kế chương trình lâu dài. Nếu cần tiếp tục thao tác với đối tượng đã xác định, handle thường ổn định hơn việc lặp lại path resolution; nhưng handle cũng có lifetime, quyền và giới hạn riêng.

## 14. Hard link, symlink và open handle trong cùng ví dụ

Giả sử:

~~~text
/docs/report.txt  ---- hard link ----\
                                      +--> File object X
/backup/report    ---- hard link ----/

/docs/latest      ---- symlink ------> /docs/report.txt

Application A opens /docs/latest -> Handle H -> Open instance -> X
~~~

Nếu xóa /docs/report.txt:

- Hard link /backup/report vẫn giữ X.
- Symlink /docs/latest vẫn chứa path /docs/report.txt, nhưng path đích có thể không còn tồn tại nên symlink trở thành dangling.
- Handle H đã mở trước đó vẫn có thể tham chiếu X theo semantics của nền tảng.

Một tên bị xóa không có nghĩa mọi đường dẫn hoặc handle liên quan đều có cùng kết quả. Cần xét từng lớp liên kết và trạng thái mở.

## 15. Quyền truy cập: quyền trên thư mục và tệp

Filesystem có thể kiểm tra quyền ở nhiều mức:

- Quyền trên directory entry/đối tượng thư mục.
- Quyền traverse/search để đi qua thư mục.
- Quyền đọc nội dung file.
- Quyền ghi nội dung file.
- Quyền tạo, xóa hoặc đổi tên mục trong thư mục.
- ACL, capability hoặc chính sách bảo mật bổ sung.

Trên hệ thống kiểu Unix, quyền xóa hoặc đổi tên một tên thường phụ thuộc quyền trên thư mục chứa entry và các quy tắc bảo vệ bổ sung, không đơn giản chỉ dựa vào quyền ghi của file đích.

Ví dụ, một người có thể không được ghi nội dung tệp nhưng vẫn có thể xóa tên tệp nếu có quyền phù hợp trên thư mục chứa nó và không bị policy khác ngăn cản. Ngược lại, có quyền ghi file không tự động cho phép xóa directory entry.

### 15.1. Symlink và quyền

Khi mở path qua symlink, hệ thống có thể kiểm tra quyền trên các thư mục trong đường dẫn và trên đối tượng đích. Quyền của symlink object và cách áp dụng quyền của đích phụ thuộc OS/filesystem.

Không nên chỉ kiểm tra chuỗi path hoặc metadata của symlink rồi kết luận quyền truy cập đích. Cần thực hiện thao tác qua API và xử lý kết quả kernel trả về.

## 16. Path traversal và TOCTOU

Một lỗi bảo mật thường gặp là kiểm tra path trước rồi mở path sau, trong khi namespace có thể bị thay đổi giữa hai thời điểm.

Ví dụ:

1. Ứng dụng kiểm tra /uploads/user/file.txt nằm trong thư mục cho phép.
2. Một tiến trình khác thay một thư mục trung gian bằng symlink trỏ ra ngoài.
3. Ứng dụng mở lại path đã kiểm tra.
4. Path resolver đi theo symlink mới và truy cập đối tượng ngoài vùng dự kiến.

Đây là một dạng **TOCTOU (time-of-check to time-of-use)** kết hợp path traversal.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant N as Filesystem namespace
    participant X as Tiến trình khác
    A->>N: Kiểm tra path trong thư mục cho phép
    N-->>A: Path hiện tại có vẻ hợp lệ
    X->>N: Thay thành phần thư mục bằng symlink
    A->>N: Mở lại cùng chuỗi path
    N-->>A: Resolve theo symlink mới tới vị trí khác
~~~

### 16.1. Giảm rủi ro

Các cách giảm rủi ro tùy nền tảng:

- Mở thư mục gốc một lần rồi dùng directory handle tương đối cho thao tác con.
- Dùng API có tùy chọn không follow symlink hoặc giới hạn path resolution.
- Kiểm tra đối tượng sau khi mở thông qua handle/metadata của đối tượng đã mở.
- Tránh ghép chuỗi path từ dữ liệu không đáng tin cậy.
- Dùng sandbox, namespace hoặc quyền filesystem phù hợp.
- Giữ directory handle và thực hiện thao tác tương đối với nó để giảm việc resolve lại từ namespace toàn cục.

Chỉ gọi stat(path) rồi sau đó open(path) không tự loại bỏ TOCTOU vì hai thao tác có thể resolve tới hai đối tượng khác nhau. Một số hệ điều hành cung cấp API kiểu open-relative hoặc resolve-with-restrictions để thực hiện an toàn hơn.

## 17. Thư mục đang mở và thay đổi namespace

Một tiến trình có thể mở thư mục và giữ directory handle. Handle này cho phép liệt kê mục hoặc làm cơ sở cho thao tác tương đối, tùy API.

Nếu thư mục bị đổi tên sau khi mở, handle có thể vẫn tham chiếu tới đối tượng thư mục đã mở. Các thao tác tương đối qua handle có thể tiếp tục hoạt động theo semantics nền tảng, ngay cả khi path cũ không còn đúng.

Đây là một lý do directory handle hữu ích trong chương trình cần thao tác an toàn trên một cây thư mục đang có khả năng bị thay đổi.

### 17.1. Xóa hoặc đổi tên thư mục

Filesystem thường áp dụng quy tắc riêng khi xóa thư mục:

- Thư mục thường phải rỗng hoặc chỉ chứa các mục đặc biệt theo API.
- Thư mục đang được dùng làm current working directory hoặc mount point có thể bị hạn chế tùy hệ thống.
- Handle đang mở có thể giữ đối tượng thư mục sống dù tên bị đổi hoặc xóa, tùy semantics.

Không nên giả định mọi hệ điều hành cho phép unlink thư mục hoặc xóa thư mục đang được mở theo cùng cách.

## 18. File locking và chia sẻ nội dung qua nhiều handle

Hai tiến trình có thể mở cùng file object qua các path hoặc hard link khác nhau. Điều đó không tự bảo đảm các thao tác ghi được tuần tự hóa theo ý ứng dụng.

Hệ thống có thể cung cấp:

- Advisory lock: ứng dụng hợp tác tuân thủ khóa.
- Mandatory lock: hệ thống có thể áp đặt kiểm tra truy cập theo cơ chế nền tảng.
- Byte-range lock: khóa một vùng byte.
- Handle-level sharing modes: quy định các kiểu truy cập tương thích giữa các lần mở.

Các loại khóa và semantics khác nhau giữa OS/filesystem. Một file lock cũng không nhất thiết bảo vệ mọi thao tác truy cập nếu các chương trình khác không dùng hoặc không bị ràng buộc bởi cùng cơ chế.

### 18.1. Offset dùng chung và ghi đồng thời

Nếu nhiều luồng chia sẻ cùng open instance, chúng có thể chia sẻ file offset. Các thao tác đọc/ghi đồng thời có thể ảnh hưởng vị trí tiếp theo theo semantics của API.

Nếu mỗi luồng mở tệp độc lập, chúng có thể có offset riêng nhưng vẫn ghi vào cùng file object. Offset độc lập không giải quyết xung đột khi ghi vào cùng vùng byte.

Với thao tác ghi song song, cần xác định:

- Vùng byte mỗi worker sở hữu.
- Có dùng append hay offset tường minh.
- API có bảo đảm atomicity cho kích thước ghi cụ thể không.
- Có cần file lock, record lock hoặc cơ chế điều phối khác không.
- Thứ tự và durability được yêu cầu ở mức nào.

## 19. Xóa, thu hồi và lưu trữ vật lý

Việc một tên không còn xuất hiện trong thư mục chưa nói hết vòng đời dữ liệu. Có nhiều mốc:

1. **Namespace removal:** directory entry bị xóa hoặc thay đổi.
2. **Last link removal:** không còn hard link giữ file object.
3. **Last open reference release:** không còn handle/open instance giữ đối tượng.
4. **Logical reclamation:** filesystem đánh dấu metadata/data block có thể tái sử dụng.
5. **Physical reclamation or discard:** thiết bị hoặc tầng lưu trữ xử lý vùng đã giải phóng theo cơ chế riêng.

Các mốc này có thể không diễn ra cùng lúc. Snapshot, copy-on-write, journaling, delayed allocation, deduplication hoặc filesystem mạng có thể làm việc thu hồi phức tạp hơn.

### 19.1. Xóa không đồng nghĩa xóa an toàn dữ liệu

Xóa một directory entry thường không bảo đảm các byte cũ bị ghi đè vật lý ngay. Storage có thể chỉ đánh dấu block có thể tái sử dụng; SSD, snapshot hoặc copy-on-write có thể giữ bản dữ liệu cũ ở nơi khác.

Nếu yêu cầu là xóa dữ liệu nhạy cảm, cần chính sách và cơ chế phù hợp với loại thiết bị, filesystem, snapshot, backup và encryption. Thao tác remove thông thường không nên được xem là bảo đảm secure erase.

## 20. Tính nhất quán và durability khi cập nhật tệp

Một ứng dụng có thể ghi file mới rồi rename để thay thế file cũ. Mẫu này thường giúp tránh để người đọc thấy nội dung được ghi dở, nếu filesystem và API bảo đảm rename nguyên tử trong phạm vi áp dụng.

Một quy trình khái quát:

~~~text
create temporary file in destination filesystem
write complete new content
flush/sync file data and required metadata
rename temporary name over destination name
sync containing directory if durability contract requires it
~~~

Các bước đồng bộ và thứ tự cần thiết phụ thuộc OS/filesystem. Atomic namespace update và durability sau sự cố nguồn điện là hai thuộc tính khác nhau.

Nếu chỉ rename mà không bảo đảm dữ liệu file mới đã được ghi bền vững, sau crash có thể không đạt kết quả mong muốn. Nếu cần bảo đảm mạnh, phải theo hướng dẫn của filesystem và API cụ thể.

## 21. Ví dụ: cập nhật cấu hình trong khi dịch vụ đang chạy

Giả sử dịch vụ đã mở /etc/app/config.json và giữ handle H tới file object A.

Một tiến trình triển khai tạo file mới B rồi rename đè lên path:

~~~text
/etc/app/config.json -> A

deployment:
    create /etc/app/config.new -> B
    write B completely
    rename config.new over config.json

After rename:
/etc/app/config.json -> B
service's existing handle H -> A
~~~

Kết quả:

- Lần mở mới path /etc/app/config.json có thể nhận B.
- Dịch vụ đang dùng H có thể tiếp tục đọc A.
- Khi dịch vụ đóng H và không còn reference nào khác tới A, A có thể được thu hồi theo semantics filesystem.

Nếu muốn dịch vụ nhận cấu hình mới, nó cần chủ động mở lại path hoặc nhận tín hiệu reload. Rename không tự thay đổi handle đang mở.

## 22. Ví dụ: hard link và symlink trong bản phát hành phần mềm

Một hệ thống triển khai có thể dùng symlink current để trỏ tới phiên bản hiện hành:

~~~text
/opt/app/releases/v1
/opt/app/releases/v2
/opt/app/current -> /opt/app/releases/v2
~~~

Khi triển khai v3, hệ thống tạo release directory mới rồi thay symlink:

~~~text
/opt/app/current -> /opt/app/releases/v3
~~~

Path current là một symlink object được thay hoặc cập nhật theo quy trình triển khai. Các tiến trình đã mở tệp từ v2 có thể tiếp tục giữ handle tới đối tượng cũ; các lần resolve mới qua current có thể tới v3.

Hard link có semantics khác: nếu hai tên hard link cùng trỏ tới file object, đổi một tên symlink không làm thay đổi quan hệ hard link đó. Cần chọn loại link theo mục tiêu triển khai và vòng đời dữ liệu.

## 23. Chẩn đoán các vấn đề thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Path tồn tại nhưng mở thất bại | Quyền traverse, quyền file, symlink hỏng hoặc namespace khác | Kiểm tra từng thành phần path, loại entry và quyền hiệu lực. |
| Symlink xuất hiện nhưng không mở được | Dangling symlink, vòng symlink hoặc đích không có quyền truy cập | Đọc đích link và kiểm tra quá trình resolve. |
| Xóa tệp nhưng dung lượng chưa giảm | Hard link khác hoặc open handle còn giữ đối tượng | Kiểm tra link count và tiến trình đang giữ handle nếu hệ thống hỗ trợ. |
| Đổi tên tệp nhưng ứng dụng vẫn thấy nội dung cũ | Ứng dụng đang dùng open handle tới đối tượng cũ | Xem handle lifetime và quy trình reload/reopen. |
| Hai tên thay đổi cùng nội dung | Có thể là hard link tới cùng file object | So sánh file identity theo API/filesystem. |
| Hai lần mở cùng path có offset khác nhau | Hai open instance độc lập | Kiểm tra cách tạo/nhân bản handle và semantics offset. |
| Tệp bị ghi đè ngoài ý muốn | Path resolve tới đối tượng khác do symlink/race | Dùng directory handle, restricted resolution và kiểm tra sau open. |
| Rename qua thư mục khác filesystem thất bại | Cross-filesystem rename không được hỗ trợ | Xác định filesystem nguồn/đích; dùng copy-then-replace theo quy trình phù hợp. |
| File mới xuất hiện nhưng dữ liệu không bền sau crash | Chưa đồng bộ file/directory theo durability contract | Kiểm tra flush/sync và tài liệu filesystem. |
| Dữ liệu cũ vẫn chiếm storage sau unlink | Open reference, snapshot hoặc copy-on-write | Kiểm tra handle, snapshot và cơ chế reclaim. |
| Hành vi khác giữa hai hệ điều hành | Khác biệt semantics xóa, share mode, link hoặc handle | Đối chiếu hợp đồng API của từng nền tảng. |

### 23.1. Kiểm tra danh tính đối tượng

So sánh path string không đủ để biết hai đường dẫn có cùng đối tượng hay không. Khi cần, dùng API metadata/identity của filesystem để so sánh file identity theo semantics nền tảng.

Ngay cả identity cũng cần được diễn giải trong ngữ cảnh filesystem và thời gian: đối tượng có thể bị xóa rồi metadata identifier được tái sử dụng sau này.

### 23.2. Kiểm tra handle đang mở

Nếu một tệp đã bị unlink hoặc đổi tên nhưng dung lượng chưa được thu hồi, cần tìm tiến trình/handle còn giữ đối tượng. Một số hệ thống cung cấp công cụ liệt kê open files hoặc handle table; quyền quan sát và mức chi tiết phụ thuộc OS.

## 24. Quy trình thiết kế thao tác filesystem an toàn

Khi chương trình cần thao tác với tệp và thư mục, hãy xác định:

1. **Định danh cần dùng là path hay handle?** Nếu đã mở và cần tiếp tục dùng cùng đối tượng, ưu tiên thao tác qua handle.
2. **Path được resolve trong namespace nào?** Xác định root, current directory, mount namespace và directory handle.
3. **Có symlink ở thành phần nào không?** Xác định có follow hay phải từ chối.
4. **Quyền nào cần thiết?** Phân biệt quyền traverse thư mục, đọc/ghi file và tạo/xóa entry.
5. **Đối tượng có thể bị đổi tên/xóa đồng thời không?** Xem xét TOCTOU và dùng API relative/restricted.
6. **Có nhiều hard link không?** Xóa một tên không đồng nghĩa đối tượng không còn tên khác.
7. **Có handle đang mở không?** Unlink, close và storage reclamation là các mốc khác nhau.
8. **Có chia sẻ file giữa nhiều luồng/tiến trình không?** Xác định offset, vùng byte, lock và thứ tự cập nhật.
9. **Cần atomicity hay durability?** Rename nguyên tử và dữ liệu bền vững là hai yêu cầu khác nhau.
10. **Có khác biệt nền tảng không?** Xác minh semantics của API và filesystem thực tế.

## 25. Những ngộ nhận thường gặp

**“Tên tệp chính là đối tượng tệp.”** Không. Tên là thành phần namespace; directory entry liên kết tên với file object.

**“Hai path khác nhau luôn là hai tệp khác nhau.”** Không. Hai hard link có thể cùng trỏ tới một file object; symlink có thể dẫn tới cùng đích.

**“Hai tệp có nội dung giống nhau là cùng một file object.”** Không. Nội dung giống nhau không chứng minh chúng dùng chung metadata hoặc identity.

**“Hard link lưu path tới tệp gốc.”** Không. Hard link là một directory entry khác tham chiếu tới cùng file object theo mô hình hỗ trợ hard link.

**“Symlink và hard link có cùng semantics.”** Không. Symlink là đối tượng chứa path đích; hard link là tên khác cho cùng file object.

**“Xóa path luôn giải phóng dữ liệu ngay.”** Không. Hard link khác hoặc open handle có thể tiếp tục giữ đối tượng.

**“Close handle sẽ xóa tệp.”** Không. Close giải phóng trạng thái mở; directory entry vẫn có thể tồn tại.

**“Đổi tên tệp làm handle đang mở chuyển sang một đối tượng mới.”** Không. Handle thường tiếp tục tham chiếu open instance đã tạo.

**“Kiểm tra path rồi mở path là an toàn.”** Không nhất thiết. Namespace có thể thay đổi giữa check và use, tạo TOCTOU.

**“Rename thành công nghĩa dữ liệu đã bền vững.”** Không. Atomic namespace update và durability sau crash là các thuộc tính khác nhau.

**“Xóa tệp là xóa an toàn mọi bản dữ liệu vật lý.”** Không. Snapshot, copy-on-write, backup và thiết bị có thể giữ dữ liệu cũ.

## 26. Câu hỏi tự kiểm tra

**Tình huống 1.** Hai tên report.txt và backup.txt cùng là hard link tới một file object. Khi ghi nội dung qua report.txt, mở backup.txt sẽ thấy gì?

Cả hai tên tham chiếu cùng file object nên nội dung được quan sát qua tên còn lại cũng thuộc cùng đối tượng, theo cache và semantics truy cập của filesystem.

**Tình huống 2.** Một symlink vẫn tồn tại nhưng tệp đích bị xóa. Điều gì xảy ra?

Symlink trở thành dangling. Directory entry của symlink vẫn có thể được liệt kê, nhưng thao tác follow nó để mở đích sẽ thất bại.

**Tình huống 3.** Ứng dụng mở tệp rồi một tiến trình khác unlink tên tệp. Ứng dụng đang mở có thể tiếp tục đọc không?

Trên hệ thống Unix-like, thường có thể vì open handle vẫn giữ tham chiếu tới file object. Trên nền tảng khác, thao tác xóa có thể bị từ chối hoặc dùng delete-pending semantics.

**Tình huống 4.** Một tiến trình mở cùng path hai lần. Hai handle có chắc chia sẻ file offset không?

Không. Hai lần mở thường tạo open instance riêng với offset riêng; nhân bản một handle có thể chia sẻ cùng open instance tùy API.

**Tình huống 5.** Vì sao kiểm tra path bằng metadata rồi mở lại path có thể không an toàn?

Directory entry hoặc symlink có thể bị thay đổi giữa hai thao tác. Lần open có thể resolve tới đối tượng khác với đối tượng đã kiểm tra, tạo TOCTOU.

**Tình huống 6.** Dịch vụ đã mở file cấu hình. Một tiến trình triển khai rename file mới đè lên path cấu hình. Dịch vụ có tự động đọc nội dung mới qua handle cũ không?

Thông thường không. Handle cũ tiếp tục tham chiếu đối tượng đã mở; muốn nhận file mới, dịch vụ cần mở lại path hoặc reload theo thiết kế.

**Tình huống 7.** Rename file từ filesystem A sang filesystem B thất bại. Vì sao?

Nhiều API chỉ hỗ trợ rename trong cùng filesystem. Qua ranh giới filesystem, ứng dụng thường cần copy dữ liệu sang đích rồi thay thế/xóa nguồn theo quy trình riêng.

## Tổng kết

Hệ thống tệp tách **tên, directory entry, file object và open handle** thành các lớp có quan hệ nhưng có vòng đời khác nhau. Hard link tạo thêm tên cho cùng file object; symbolic link lưu một path để resolver đi theo; thư mục quản lý ánh xạ tên; path được phân giải trong namespace và quyền của tiến trình; handle giữ trạng thái mở để thao tác tiếp với đối tượng đã xác định.

Vì vậy, unlink không nhất thiết thu hồi dữ liệu ngay, close không nhất thiết xóa tên, rename không tự thay đổi handle đang mở và symlink có thể trở thành dangling khi đích thay đổi. Khi thiết kế I/O, cần hiểu path resolution, quyền, namespace, lifetime của handle, atomicity, durability và TOCTOU. **Tách biệt namespace với đối tượng đang mở** là nền tảng để giải thích hành vi filesystem và xây dựng thao tác tệp an toàn.
