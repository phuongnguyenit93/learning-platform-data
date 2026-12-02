# OverlayFS, copy-up và ảnh hưởng của thao tác ghi lần đầu

## Bối cảnh và mục tiêu

Container image thường được tạo từ nhiều filesystem layer. Các layer của image được dùng chung giữa nhiều container và thường được giữ ở trạng thái chỉ đọc. Khi tạo container, container engine cần cung cấp một filesystem có thể ghi cho tiến trình ứng dụng mà không sửa nội dung image gốc. Trên Linux, một cách phổ biến để thực hiện việc này là **OverlayFS**.

OverlayFS là filesystem dạng hợp nhất (union filesystem) của Linux. Nó ghép một hoặc nhiều thư mục chỉ đọc với một thư mục có thể ghi để tạo ra một góc nhìn filesystem thống nhất. Khi container đọc file từ image, file có thể được lấy trực tiếp từ layer chỉ đọc. Khi container cần sửa một file đang nằm trong layer chỉ đọc, OverlayFS thường thực hiện thao tác **copy-up**: đưa file đó lên lớp ghi trước khi áp dụng thay đổi.

Cơ chế này giúp image layer có thể được tái sử dụng và giữ nguyên, đồng thời mỗi container có vùng ghi riêng. Tuy nhiên, lần ghi đầu tiên vào một file lớn có thể phát sinh chi phí sao chép đáng kể, dù ứng dụng chỉ thay đổi một phần nhỏ của file. Hiểu OverlayFS và copy-up giúp người học giải thích dung lượng writable layer, độ trễ khi ghi lần đầu, sự khác biệt giữa đọc và ghi, cũng như lựa chọn volume cho dữ liệu cần lưu trữ lâu dài.

Bài học thuộc chương **Cấu trúc image, layers và filesystem của container** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Mô tả vai trò của lowerdir, upperdir, workdir và merged trong OverlayFS.
- Giải thích thứ tự tra cứu file và cách OverlayFS hợp nhất thư mục.
- Mô tả copy-up khi một đối tượng ở lower layer cần thay đổi.
- Phân biệt copy-up dữ liệu với metadata-only copy-up.
- Giải thích tác động của lần ghi đầu tiên lên độ trễ, I/O và dung lượng writable layer.
- Phân biệt file mới, file đã ở upper layer và file chỉ có trong lower layer.
- Hiểu whiteout và opaque directory khi xóa hoặc che khuất nội dung lower layer.
- Thực hành quan sát thay đổi filesystem container bằng công cụ của engine.

## OverlayFS là gì?

OverlayFS là filesystem của Linux cho phép trình bày nhiều thư mục thành một cây thư mục hợp nhất. Thay vì sao chép toàn bộ nội dung các layer image vào một thư mục mới mỗi khi tạo container, hệ thống có thể ghép các layer chỉ đọc với một vùng ghi riêng.

Trong cách dùng phổ biến của container, các layer image tạo thành các lớp phía dưới (lower layers). Container có một lớp ghi (upper layer) riêng. OverlayFS hiển thị góc nhìn hợp nhất (merged view) cho tiến trình bên trong container.

Một mount OverlayFS có thể được hình dung như sau:

    lowerdir(s)  - các lớp filesystem chỉ đọc
         |
         +-------------------+
                             |
    upperdir    - lớp ghi    |
         |                   v
         +--------------> OverlayFS
    workdir     - vùng làm việc nội bộ
                             |
                             v
                         merged
                    filesystem hợp nhất
                             |
                             v
                    tiến trình container

Các thành phần chính:

- **lowerdir:** một hoặc nhiều thư mục chứa nội dung phía dưới. Trong container, đây thường là các layer image chỉ đọc. Có thể có nhiều lowerdir được xếp theo thứ tự ưu tiên.
- **upperdir:** thư mục chứa các thay đổi có thể ghi. Với container, đây thường là writable layer riêng của container.
- **workdir:** thư mục nội bộ OverlayFS dùng cho các thao tác như chuẩn bị và hoàn tất copy-up. workdir phải nằm trên cùng filesystem với upperdir.
- **merged:** điểm mount cung cấp cây thư mục hợp nhất cho ứng dụng. Tiến trình container nhìn thấy merged như filesystem của nó.

Nếu không có upperdir, OverlayFS có thể được mount ở chế độ chỉ đọc. Trong trường hợp container cần ghi, engine cấu hình upperdir và workdir phù hợp.

### Thứ tự tra cứu

Khi một đường dẫn được truy cập, OverlayFS ưu tiên nội dung ở upperdir. Nếu đường dẫn không có trong upperdir, hệ thống tìm trong các lowerdir theo thứ tự ưu tiên của chúng.

Ví dụ:

    lowerdir (image layers)
      /etc/app.conf       phiên bản trong image
      /usr/bin/app        binary trong image
      /var/lib/app/       dữ liệu mặc định

    upperdir (container writable layer)
      /etc/app.conf       phiên bản đã chỉnh sửa
      /tmp/session        file mới do ứng dụng tạo

    merged (góc nhìn trong container)
      /etc/app.conf       lấy từ upperdir
      /usr/bin/app        lấy từ lowerdir
      /var/lib/app/       lấy từ lowerdir
      /tmp/session        lấy từ upperdir

Ứng dụng truy cập merged mà không cần biết file đến từ lớp nào. Nếu cùng một đường dẫn tồn tại ở upperdir và lowerdir, phiên bản ở upperdir được ưu tiên. Nếu chỉ có ở lowerdir, ứng dụng đọc nội dung từ lowerdir cho đến khi có thao tác cần tạo bản ở upperdir.

### Hợp nhất thư mục

OverlayFS có thể hợp nhất nội dung của các thư mục cùng đường dẫn ở upperdir và lowerdir. Một thư mục xuất hiện trong merged có thể chứa một số entry từ upperdir và các entry khác từ lowerdir.

Ví dụ, nếu lowerdir có:

    /etc/app/
      app.conf
      defaults.conf

và upperdir có:

    /etc/app/
      local.conf

thì merged có thể hiển thị cả app.conf, defaults.conf và local.conf. Việc tạo thư mục tương ứng ở upperdir không có nghĩa toàn bộ cây con ở lowerdir phải được sao chép lên.

Đây là điểm khác biệt quan trọng giữa copy-up của thư mục và copy-up của file. Khi một thư mục lower cần thay đổi metadata hoặc cần tạo entry mới bên dưới, OverlayFS có thể tạo thư mục tương ứng trong upperdir. Các file con vẫn có thể được đọc từ lowerdir cho đến khi chính chúng cần được copy-up.

## Copy-up là gì?

**Copy-up** là quá trình OverlayFS tạo một bản sao của đối tượng đang nằm ở lower layer vào upper layer để thao tác thay đổi có thể diễn ra ở lớp ghi. Cơ chế này bảo vệ nội dung layer chỉ đọc và cho phép mỗi container có trạng thái riêng.

Với file thông thường, khi thao tác yêu cầu thay đổi file ở lowerdir, OverlayFS thường sao chép file lên upperdir trước. Sau đó, thao tác ghi, truncate, thay đổi quyền hoặc cập nhật metadata được thực hiện trên bản ở upperdir.

Ví dụ, image có file /etc/app.conf trong lowerdir. Container khởi chạy và chỉ đọc file này. Khi ứng dụng sửa /etc/app.conf, OverlayFS tạo bản ở upperdir rồi áp dụng nội dung mới. Từ thời điểm đó, đường dẫn trong merged trỏ đến bản upperdir.

Luồng copy-up cơ bản:

    1. Ứng dụng mở file trong merged
                   |
                   v
    2. OverlayFS xác định file chỉ có trong lowerdir
                   |
                   v
    3. Thao tác cần thay đổi file
                   |
                   v
    4. OverlayFS tạo thư mục cha cần thiết ở upperdir
                   |
                   v
    5. Sao chép file và metadata lên upperdir
                   |
                   v
    6. Áp dụng thay đổi trên bản upperdir
                   |
                   v
    7. Các lần truy cập tiếp theo dùng bản upperdir

Copy-up diễn ra trong suốt với ứng dụng. Tiến trình vẫn thao tác trên đường dẫn trong merged; nó không cần gọi một lệnh copy riêng.

### Khi nào copy-up xảy ra?

Copy-up có thể được kích hoạt bởi thao tác làm thay đổi dữ liệu hoặc metadata của đối tượng lower. Ví dụ:

- Mở file để ghi và thực hiện thao tác sửa đổi.
- Ghi dữ liệu vào file.
- Truncate file.
- Thay đổi quyền hoặc ownership bằng chmod/chown.
- Cập nhật một số metadata cần lưu ở lớp ghi.

Một thao tác chỉ đọc file thường không cần copy-up. Đọc một file lớn từ lowerdir không làm toàn bộ file tự động được sao chép lên upperdir.

Chi tiết thời điểm copy-up có thể phụ thuộc loại thao tác, phiên bản kernel và các tính năng OverlayFS được bật. Với bài thực hành, nên phân biệt thao tác đọc thuần túy với thao tác yêu cầu ghi hoặc cập nhật metadata.

### File mới và file đã có ở upperdir

Không phải mọi lần ghi đều gây copy-up:

| Trạng thái trước khi ghi | Hành vi thường gặp |
|---|---|
| File chỉ tồn tại ở lowerdir | Copy-up file vào upperdir rồi mới thay đổi |
| File đã tồn tại ở upperdir | Ghi trực tiếp vào bản upperdir |
| File chưa tồn tại ở bất kỳ layer nào | Tạo file mới trực tiếp ở upperdir |
| Thư mục lower cần có entry mới | Tạo thư mục tương ứng ở upperdir; không nhất thiết sao chép toàn bộ nội dung thư mục |

Vì vậy, một ứng dụng ghi log vào file mới trong /var/log thường không cần copy-up file từ image. Ngược lại, nếu ứng dụng sửa một file cấu hình lớn đã được đóng gói trong image, lần ghi đầu có thể kích hoạt sao chép file đó.

## Ảnh hưởng của thao tác ghi lần đầu

### Chi phí có thể tỷ lệ với kích thước file

Trong chế độ copy-up dữ liệu thông thường, OverlayFS sao chép file lower sang upper trước khi áp dụng thay đổi. Việc ghi một byte ở đầu file 500 MiB có thể khiến hệ thống phải đọc và ghi một lượng dữ liệu gần bằng kích thước file, thay vì chỉ ghi một byte.

Ví dụ:

- File 4 KiB trong lowerdir được sửa lần đầu: chi phí sao chép thường nhỏ.
- File 100 MiB trong lowerdir được sửa lần đầu: có thể phát sinh lượng đọc/ghi đáng kể.
- File 2 GiB trong lowerdir được sửa lần đầu: có thể gây độ trễ và tăng dung lượng upperdir rõ rệt, dù thay đổi của ứng dụng rất nhỏ.

Đây là chi phí copy-on-write ở cấp file của OverlayFS trong trường hợp thông thường, không phải cơ chế chỉ sao chép các block đã thay đổi như một số người có thể hình dung.

### Độ trễ ở lần ghi đầu

Lần ghi đầu tiên có thể chậm hơn các lần sau vì hệ thống phải:

1. Tra cứu nguồn file ở lowerdir.
2. Tạo các thư mục cha tương ứng trong upperdir nếu cần.
3. Sao chép dữ liệu và metadata.
4. Cập nhật các cấu trúc nội bộ của OverlayFS.
5. Thực hiện thao tác ghi mà ứng dụng yêu cầu.

Sau khi copy-up hoàn tất, file nằm trong upperdir. Những lần ghi tiếp theo thường thao tác trực tiếp trên bản upperdir nên không lặp lại toàn bộ quá trình copy-up cho cùng file đó.

Độ trễ thực tế còn phụ thuộc tốc độ đọc lower filesystem, tốc độ ghi upper filesystem, kích thước file, cache page, tải I/O, loại storage và các tùy chọn OverlayFS.

### Tăng dung lượng writable layer

Copy-up tạo một bản trong upperdir. Vì vậy, writable layer có thể tăng đáng kể sau một thao tác ghi nhỏ vào file lớn.

Ví dụ, image chứa một file dữ liệu mặc định 700 MiB. Mỗi container tạo từ image có upperdir riêng. Nếu ba container đều sửa file đó, mỗi container có thể phải tạo một bản copy-up riêng trong writable layer của nó. Image layer gốc vẫn được dùng chung và không bị thay đổi.

Điều này giải thích vì sao:

- Dung lượng image có thể nhỏ và dùng chung giữa nhiều container.
- Dung lượng writable layer có thể tăng khi ứng dụng sửa file thuộc image.
- Nhiều container sửa cùng một file lớn có thể tạo nhiều bản sao riêng.
- Xóa container thường làm mất dữ liệu chỉ nằm trong writable layer của container đó.

### I/O amplification và hiệu năng

Nếu ứng dụng thường xuyên sửa các file lớn được đóng gói trong image, chi phí copy-up có thể làm tăng I/O và độ trễ khởi động hoặc xử lý yêu cầu đầu tiên. Tác động rõ hơn với workload có nhiều file lớn, storage chậm hoặc nhiều container cùng thực hiện copy-up.

Sau khi file đã ở upperdir, các lần ghi tiếp theo không cần copy-up lại, nhưng vẫn phải thực hiện I/O thông thường của filesystem. Copy-up cũng không đồng nghĩa với việc mọi ghi đều bị chậm; chi phí đặc biệt tập trung ở lần chuyển file từ lower sang upper.

## Metadata-only copy-up và tính năng metacopy

OverlayFS có tùy chọn metacopy trên các kernel hỗ trợ. Khi tính năng này được bật, một số thao tác chỉ thay đổi metadata của file lower có thể tạo một bản metadata trong upperdir mà chưa sao chép toàn bộ dữ liệu file.

Ví dụ, nếu chỉ thay đổi mode hoặc ownership, metacopy có thể ghi metadata cần thiết vào upperdir và giữ dữ liệu file ở lowerdir. Khi có thao tác cần sửa nội dung file, dữ liệu mới được copy-up theo cơ chế tương ứng.

Cần phân biệt:

- **Data copy-up:** dữ liệu file cùng metadata được đưa lên upperdir.
- **Metadata-only copy-up:** metadata được đưa lên upperdir, còn dữ liệu có thể tiếp tục được đọc từ lowerdir cho đến khi cần thay đổi nội dung.

Metacopy không phải chế độ mặc định có thể giả định trên mọi hệ thống. Nó phụ thuộc kernel, cấu hình mount và container storage driver. Tính tương thích giữa các phiên bản kernel và cách lưu trữ metadata cũng cần được xem xét khi quản lý image hoặc upperdir.

Không nên kết luận rằng bật metacopy sẽ loại bỏ mọi chi phí ghi lần đầu. Nó có thể tránh sao chép dữ liệu khi chỉ thay đổi metadata; khi ứng dụng thực sự sửa nội dung file, việc copy-up dữ liệu vẫn có thể xảy ra.

## Xóa file và whiteout

OverlayFS phải biểu diễn được thao tác xóa file đang nằm ở lowerdir mà không sửa lowerdir. Để làm điều đó, OverlayFS sử dụng **whiteout**.

Nếu ứng dụng xóa /etc/app.conf nhưng file chỉ tồn tại ở lowerdir, OverlayFS không thể xóa file gốc. Thay vào đó, nó tạo một whiteout ở upperdir để đánh dấu rằng entry lower tương ứng phải bị che khuất trong merged view.

Kết quả:

    lowerdir:
      /etc/app.conf
      /etc/defaults.conf

    upperdir:
      whiteout cho /etc/app.conf

    merged:
      /etc/defaults.conf

Whiteout là metadata nội bộ của OverlayFS, không phải file nội dung thông thường mà ứng dụng nhìn thấy. Cách biểu diễn trên filesystem bên dưới có thể dùng character device đặc biệt hoặc extended attribute tùy cấu hình và định dạng.

### Opaque directory

Khi một thư mục ở upperdir được đánh dấu opaque, các entry cùng tên trong lowerdir bị ẩn khỏi merged view. Điều này hữu ích khi cần biểu diễn trạng thái thư mục đã được thay thế mà không phải tạo whiteout riêng cho mọi file con.

Ví dụ, lowerdir có:

    /var/lib/app/
      old.db
      cache/
      state.json

upperdir có thư mục /var/lib/app được đánh dấu opaque và chứa:

    /var/lib/app/
      new.db

merged có thể chỉ hiển thị new.db trong thư mục đó. Các entry lower như old.db, cache và state.json bị che khuất.

Whiteout và opaque directory là các cơ chế để ghi nhận xóa hoặc che khuất nội dung lower trong một filesystem hợp nhất. Chúng không thay đổi image layer gốc.

## OverlayFS trong container image và writable layer

Trong các cấu hình container engine sử dụng OverlayFS, các layer của image được ghép thành lowerdir. Khi container được tạo, engine chuẩn bị upperdir và workdir riêng cho container, sau đó mount merged view để tiến trình sử dụng.

Mô hình đơn giản:

    Image
    +-------------------------+
    | Layer 3 (read-only)     |
    | Layer 2 (read-only)     |  lowerdir
    | Layer 1 (read-only)     |
    +-------------------------+
                |
                v
    Container writable layer   upperdir
                |
                v
          OverlayFS merged
                |
                v
         Container process

Nhiều container có thể dùng chung các layer image chỉ đọc. Mỗi container có writable layer riêng. Vì thế, thay đổi trong container A không làm thay đổi file mà container B nhìn thấy từ image gốc.

Không phải mọi container engine hay mọi hệ điều hành đều sử dụng OverlayFS. Engine có thể dùng snapshotter hoặc storage driver khác tùy nền tảng và cấu hình. Khi phân tích hiệu năng hoặc đường dẫn lưu trữ, cần xác định storage driver thực tế của môi trường.

### Writable layer không phải nơi lưu dữ liệu lâu dài

Writable layer phù hợp cho thay đổi tạm thời trong vòng đời container, chẳng hạn file tạm hoặc một số trạng thái runtime. Nếu dữ liệu cần tồn tại sau khi xóa và tạo lại container, hãy dùng volume hoặc bind mount.

Ví dụ:

    # Dữ liệu chỉ nằm trong writable layer
    docker run -d --name app-temp nginx:alpine

    # Dữ liệu nằm trong volume được quản lý riêng
    docker volume create app-data
    docker run -d --name app-persistent -v app-data:/var/lib/app nginx:alpine

Khi container bị xóa, writable layer của container bị loại bỏ theo vòng đời container. Volume có vòng đời riêng và có thể được gắn vào container khác. Bind mount sử dụng thư mục do host quản lý.

## Những yếu tố cần lưu ý khi triển khai OverlayFS

### Yêu cầu đối với upperdir và workdir

OverlayFS có các yêu cầu về filesystem bên dưới. Trong cấu hình thông thường, upperdir và workdir phải nằm trên cùng filesystem. Filesystem được dùng làm upper cần hỗ trợ các thuộc tính mà OverlayFS yêu cầu, bao gồm extended attributes và các đặc điểm directory entry phù hợp với kernel.

Nếu cấu hình storage không đáp ứng yêu cầu, mount OverlayFS có thể thất bại hoặc một số tính năng không hoạt động như mong đợi. Không nên đặt upperdir trên một filesystem chỉ vì nó có thể lưu file thông thường; hãy kiểm tra tài liệu kernel và yêu cầu của container engine.

### Quyền sở hữu và extended attributes

Copy-up cần bảo toàn các metadata liên quan như mode, ownership, timestamps và extended attributes trong phạm vi được hỗ trợ. Các thuộc tính nội bộ của OverlayFS cũng được dùng để đánh dấu whiteout, opaque directory hoặc trạng thái metacopy.

Quyền sở hữu file trong container còn liên quan đến user namespace và cách engine ánh xạ UID/GID. Nếu file trong upperdir hiển thị với UID khác trên host, điều đó có thể là kết quả của user namespace mapping, không nhất thiết là lỗi copy-up.

### Nhiều lower layers

Image có thể có nhiều lower layers. OverlayFS ghép chúng theo thứ tự ưu tiên; các entry ở lớp trên che khuất entry cùng đường dẫn ở lớp dưới. Số lượng lowerdir được hỗ trợ và cách engine nhóm layer phụ thuộc kernel cùng storage driver.

Việc thêm quá nhiều layer hoặc dùng layer không hợp lý có thể làm tăng chi phí quản lý metadata và độ phức tạp khi tra cứu. Build image nên sắp xếp các bước hợp lý, loại bỏ file không cần thiết và tránh tạo ra các layer chứa dữ liệu tạm lớn.

### Các tùy chọn nâng cao

OverlayFS có một số mount option ảnh hưởng cách xử lý dữ liệu và metadata, ví dụ:

- **metacopy:** hỗ trợ metadata-only copy-up trong những trường hợp phù hợp.
- **redirect_dir:** hỗ trợ cách biểu diễn một số thao tác rename directory.
- **index:** hỗ trợ nhận diện và quản lý một số quan hệ file/hard link giữa các layer.
- **xino:** hỗ trợ xử lý inode number trong filesystem hợp nhất.
- **volatile:** thay đổi một số bảo đảm về đồng bộ dữ liệu, chỉ phù hợp với tình huống được thiết kế rõ ràng.

Đây là các tính năng cấp kernel. Container engine có thể bật hoặc cấu hình chúng tùy phiên bản và chính sách storage. Không nên tự thay đổi mount option của storage đang chứa container hoạt động khi chưa hiểu yêu cầu tương thích và hậu quả dữ liệu.

## Thực hành quan sát copy-up

Bài thực hành dưới đây tạo một image chứa file lớn trong layer chỉ đọc, sau đó chạy hai container: một container chỉ đọc file, container còn lại sửa một byte. Mục tiêu là quan sát thay đổi của writable layer.

### Bước 1: Tạo image có file dữ liệu lớn

Tạo Dockerfile:

    FROM alpine:3.20
    RUN dd if=/dev/zero of=/large.bin bs=1M count=128
    CMD ["sh", "-c", "sleep 3600"]

Build image:

    docker build -t overlay-lab:local .

File /large.bin được tạo trong quá trình build nên nằm trong image layer. Khi container chạy từ image này, file ban đầu được lấy từ lowerdir.

### Bước 2: Chạy container chỉ đọc

    docker run -d --name overlay-read overlay-lab:local
    docker exec overlay-read sh -c 'dd if=/large.bin of=/dev/null bs=1M'
    docker diff overlay-read

Lệnh dd đọc toàn bộ file nhưng không thay đổi nội dung. Trong điều kiện không có tiến trình khác ghi vào filesystem, file /large.bin không cần copy-up chỉ vì thao tác đọc.

Xóa container thử nghiệm:

    docker rm -f overlay-read

### Bước 3: Chạy container và ghi lần đầu

    docker run -d --name overlay-write overlay-lab:local
    docker exec overlay-write sh -c 'printf X | dd of=/large.bin bs=1 seek=0 conv=notrunc'
    docker diff overlay-write

Lệnh dd ghi một byte ở đầu file và giữ nguyên phần còn lại. Khi file ban đầu chỉ có trong lowerdir, thao tác sửa nội dung thường kích hoạt copy-up sang upperdir trước khi thay đổi byte đó. Kết quả docker diff có thể hiển thị /large.bin là file đã thay đổi.

Dọn dẹp:

    docker rm -f overlay-write

### Bước 4: Quan sát và diễn giải

So sánh hai trường hợp:

| Thao tác | Kết quả dự kiến |
|---|---|
| Đọc /large.bin trong container overlay-read | Không cần copy-up chỉ do đọc; file vẫn lấy từ lowerdir |
| Ghi một byte vào /large.bin trong container overlay-write | Copy-up file từ lowerdir sang upperdir theo chế độ thông thường, sau đó sửa byte |
| Tạo file mới trong /tmp | File được tạo trực tiếp trong upperdir |
| Ghi lại file đã được copy-up | Ghi trực tiếp vào upperdir, không copy-up toàn bộ file thêm lần nữa |

Có thể dùng docker diff để quan sát thay đổi filesystem ở mức container. Lệnh này không đo chính xác số byte copy-up hay thời gian I/O, nhưng giúp xác nhận đường dẫn đã thay đổi.

Nếu dùng Podman, có thể thực hiện tương tự bằng podman run, podman exec và podman diff. Kết quả phụ thuộc storage driver mà Podman đang sử dụng.

### Bước 5: Đo tác động hiệu năng

Để quan sát chi phí lần ghi đầu, chạy thử nhiều lần trên cùng loại storage và so sánh:

- Thời gian đọc file lớn mà không ghi.
- Thời gian ghi lần đầu vào file chỉ có trong lowerdir.
- Thời gian ghi tiếp vào file đã ở upperdir.
- Dung lượng writable layer trước và sau copy-up.

Cần dùng các container mới từ cùng image để so sánh công bằng. Nếu thử ghi lần thứ hai trên cùng container, file có thể đã được copy-up nên kết quả không còn đại diện cho lần ghi đầu.

Kết quả đo phụ thuộc cache của kernel, tốc độ storage, kích thước file, tải hệ thống và tùy chọn OverlayFS. Không nên dùng một lần đo duy nhất để kết luận hiệu năng của mọi môi trường.

## Cách giảm chi phí copy-up trong ứng dụng container

Có thể hạn chế tác động của copy-up bằng cách thiết kế image và nơi lưu dữ liệu phù hợp:

1. **Không sửa file lớn đã đóng gói trong image nếu không cần.** Nếu ứng dụng cần cập nhật file dữ liệu, hãy đặt file đó trong volume hoặc bind mount.
2. **Tách cấu hình có thể thay đổi khỏi image.** Dùng biến môi trường, file cấu hình mount hoặc secret/config mechanism phù hợp.
3. **Đặt dữ liệu ghi thường xuyên vào volume.** Database, upload, log và cache có vòng đời riêng nên được thiết kế với storage phù hợp.
4. **Tạo file mới trong thư mục ghi thay vì sửa file mẫu lớn.** Nếu ứng dụng cần dữ liệu ban đầu, có thể dùng file mẫu trong image rồi tạo dữ liệu runtime ở volume, tùy yêu cầu ứng dụng.
5. **Giữ image layer gọn.** Không đóng gói cache build, log, file tạm hoặc dữ liệu runtime lớn vào image phát hành.
6. **Đánh giá workload có nhiều file lớn.** Đo copy-up và I/O trên storage thực tế trước khi tối ưu cấu hình.

Không phải lúc nào cũng cần tránh copy-up. Đối với file cấu hình nhỏ hoặc file trạng thái tạm, chi phí thường không đáng kể. Điều quan trọng là nhận diện những file lớn, được sửa ngay sau khi container khởi chạy hoặc được nhiều container sửa độc lập.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| OverlayFS sao chép toàn bộ image khi tạo container | OverlayFS hợp nhất lower layers với upper layer; không cần sao chép toàn bộ nội dung image |
| Mỗi lần ghi đều copy-up lại file | Copy-up thường diễn ra khi đối tượng lower cần thay đổi; sau khi ở upperdir, các lần ghi sau dùng bản upper |
| Ghi một byte chỉ sao chép một byte | Trong chế độ data copy-up thông thường, file lower có thể được sao chép toàn bộ trước khi sửa |
| Đọc file lower cũng gây copy-up | Đọc thuần túy thường không cần copy-up |
| Sửa file trong container làm thay đổi image | Thay đổi được ghi vào upperdir của container; lower image layer vẫn chỉ đọc |
| Xóa file lower sẽ xóa dữ liệu image | OverlayFS ghi whiteout để che file lower trong merged view |
| Tạo thư mục upper đồng nghĩa sao chép toàn bộ cây thư mục lower | Thư mục có thể được hợp nhất; các file con chỉ copy-up khi cần |
| Writable layer là nơi lưu dữ liệu lâu dài | Writable layer gắn với vòng đời container; dữ liệu cần tồn tại nên đặt trong volume hoặc bind mount |
| metacopy loại bỏ mọi chi phí copy-up | metacopy có thể trì hoãn data copy khi chỉ đổi metadata; sửa nội dung vẫn có thể cần copy-up dữ liệu |

## Ghi nhớ

OverlayFS ghép các lowerdir chỉ đọc với upperdir có thể ghi, sử dụng workdir cho thao tác nội bộ và cung cấp merged view cho tiến trình. Trong container, image layers thường là lowerdir và writable layer riêng của container là upperdir.

Khi file chỉ tồn tại trong lowerdir cần được sửa, OverlayFS thường copy-up file lên upperdir rồi áp dụng thay đổi. Vì vậy, lần ghi đầu tiên vào file lớn có thể gây độ trễ, I/O và tăng dung lượng writable layer tương ứng với kích thước file. Những lần ghi sau dùng bản upperdir nên không lặp lại copy-up. Thao tác chỉ đọc không tự gây copy-up; file mới được tạo trực tiếp ở upperdir. Whiteout và opaque directory giúp biểu diễn xóa hoặc che khuất nội dung lower mà không sửa image layer gốc.

Để giảm chi phí và bảo toàn dữ liệu, hãy đưa dữ liệu thay đổi thường xuyên vào volume hoặc bind mount, giữ image layer chỉ đọc và quan sát storage driver thực tế của engine. Khi phân tích hiệu năng, luôn phân biệt lần ghi đầu vào file lower với các lần ghi tiếp theo trên file đã ở upperdir.
