# Gắn volume bằng --mount và cú pháp -v

Container Docker được tạo từ image và có **lớp filesystem có thể ghi riêng**. Khi container bị xóa rồi tạo lại, những file chỉ nằm trong lớp ghi này không tự đi theo container mới. Đối với dữ liệu cần tồn tại lâu hơn vòng đời container — chẳng hạn bản ghi nghiệp vụ, cơ sở dữ liệu, tệp người dùng tải lên hoặc dữ liệu ứng dụng — Docker cung cấp **volume**.

Có hai cách thông dụng để gắn volume khi tạo container: cú pháp tường minh **`--mount`** và cú pháp ngắn **`-v`/`--volume`**. Cả hai đều có thể gắn cùng một named volume vào thư mục trong container, nhưng có khác biệt quan trọng về cách khai báo, khả năng đọc cấu hình và hành vi khi dùng cho **bind mount**.

Bài này thuộc chương **Dữ liệu bền vững** của module Docker về Docker Engine, container, image, network, Dockerfile, BuildKit, Compose và vận hành. Mục tiêu là hiểu nơi dữ liệu nằm, cách dùng `--mount`/`-v` an toàn, sự khác nhau giữa named/anonymous volume và bind mount, hành vi copy dữ liệu ban đầu, quyền truy cập, vòng đời dữ liệu, sao lưu và kiểm tra sự cố mà không vô tình xóa dữ liệu đang cần.

## 1. Mô hình dữ liệu: filesystem container không phải volume

Khi Docker tạo container, filesystem mà tiến trình nhìn thấy thường là kết quả ghép **image layers chỉ đọc** với một **writable layer** riêng. Nếu ứng dụng ghi `/app/state.db` mà đường dẫn này không thuộc mount nào, dữ liệu sẽ nằm trong vùng writable layer của container đó.

Khi bạn tạo container mới từ cùng image, nó nhận writable layer mới. Vì vậy, **khởi động lại cùng container** khác với **xóa container rồi tạo lại**:

| Thao tác | Writable layer của container | Named volume gắn vào container |
|---|---|---|
| `docker stop` rồi `docker start` | Vẫn được giữ vì container còn tồn tại | Dữ liệu vẫn được giữ |
| `docker restart` | Vẫn là writable layer của container cũ | Dữ liệu vẫn được giữ |
| `docker rm` rồi `docker run` image lần nữa | Writable layer cũ bị xóa theo container | Có thể gắn lại **đúng named volume cũ** để lấy dữ liệu |
| Recreate service bằng Docker Compose | Writable layer của container được thay thế | Named volume được giữ nếu không yêu cầu xóa và tên/định nghĩa còn phù hợp |
| `docker image rm` | Không phải thao tác xóa named volume | Named volume không tự bị xóa theo image |

**Volume không biến một container thành bất biến**: ứng dụng vẫn có thể ghi vào vùng khác, chẳng hạn `/tmp` hoặc thư mục không mount. Muốn dữ liệu tồn tại, phải xác định **đúng đường dẫn mà ứng dụng thực sự ghi** rồi gắn volume vào đó.

### 1.1. Sơ đồ nơi lưu dữ liệu

~~~mermaid
flowchart TB
    I["Image layers<br/>chỉ đọc, có thể chia sẻ"] --> C1["Container A<br/>filesystem hợp nhất"]
    I --> C2["Container B<br/>filesystem hợp nhất"]
    W1["Writable layer A"] --> C1
    W2["Writable layer B"] --> C2
    V["Named volume: app-data<br/>Docker Engine quản lý"] <-->|"/data"| C1
    V <-->|"/data"| C2
    H["Host directory<br/>bind mount"] <-->|"/config"| C1
~~~

Hai container có thể cùng gắn một volume và thấy cùng dữ liệu, nhưng **được phép cùng truy cập không đồng nghĩa an toàn khi cùng ghi**. Một cơ sở dữ liệu hoặc ứng dụng không hỗ trợ concurrent writes có thể hỏng dữ liệu nếu hai tiến trình ghi vào cùng file. Cơ chế khóa, điều phối hoặc dịch vụ lưu trữ chuyên dụng là trách nhiệm của ứng dụng và kiến trúc vận hành.

## 2. Phân biệt named volume, anonymous volume, bind mount và tmpfs

Docker hỗ trợ nhiều loại mount. Trong chủ đề dữ liệu bền vững, hai nhóm quan trọng nhất là **Docker-managed volume** và **bind mount**.

| Loại mount | Ví dụ | Dữ liệu do ai quản lý? | Vòng đời / mục đích |
|---|---|---|---|
| **Named volume** | `app-data:/data` | Docker Engine, tên ổn định `app-data` | Phù hợp dữ liệu ứng dụng cần giữ khi thay container |
| **Anonymous volume** | `-v /data` | Docker Engine, tên sinh tự động | Có thể giữ dữ liệu nhưng khó gắn lại nếu không ghi nhận tên; một số cơ chế dọn tự động loại bỏ |
| **Bind mount** | `/host/config:/app/config` | Thư mục/tệp cụ thể trên host của Docker Engine | Phù hợp source code, cấu hình hoặc dữ liệu cần ánh xạ tới đường dẫn host |
| **tmpfs mount** (Linux) | `--mount type=tmpfs,target=/tmp/cache` | Bộ nhớ/runtime của host | Dữ liệu tạm, không bền vững sau khi container dừng; không phải volume |

**Named volume** là lựa chọn thường được ưu tiên để giữ dữ liệu do container tạo trên một Docker Engine, vì không buộc người dùng phụ thuộc vào đường dẫn nội bộ của Engine.

**Bind mount** phù hợp khi có lý do rõ ràng để trỏ tới một đường dẫn cụ thể của host: ví dụ bind source code khi phát triển, mount file cấu hình do vận hành quản lý hoặc truy cập vùng dữ liệu đã tồn tại. Nó phụ thuộc cấu trúc thư mục và cơ chế chia sẻ filesystem của host.

**Anonymous volume** vẫn là volume do Docker quản lý, nhưng không có tên do người dùng chủ động chọn. Nếu cần dữ liệu lâu dài và có kế hoạch backup/restore, named volume thường dễ vận hành hơn.

### 2.1. Docker Desktop khác Engine Linux trực tiếp

Trên Linux cài Docker Engine trực tiếp, named volume mặc định dùng local driver và thường được lưu trong **vùng dữ liệu của Docker Engine**. Trên Docker Desktop cho Windows/macOS, Docker Engine cho Linux containers thường hoạt động bên trong **VM hoặc môi trường WSL 2**; đường dẫn mountpoint của volume có thể ở bên trong môi trường đó, không phải một thư mục dễ truy cập trực tiếp qua File Explorer/Finder.

Vì thế:

- Dùng `docker volume inspect` để xem thông tin volume và mountpoint Docker báo.
- Không tự chỉnh sửa hoặc xóa thư mục volume dưới data-root của Docker Engine.
- Với bind mount trên Docker Desktop, Docker Desktop có cơ chế chia sẻ/ánh xạ đường dẫn từ host sang Linux Engine; cần kiểm tra quyền chia sẻ, hiệu năng và đường dẫn theo backend đang dùng.
- Named volume dùng local driver **không tự đồng bộ giữa các Docker Engine khác nhau**. Để chuyển dữ liệu giữa máy, cần backup/restore hoặc storage driver/hạ tầng phân tán có chủ đích.

## 3. Cú pháp `--mount`: tường minh tên trường

Cấu trúc tổng quát để gắn một **named volume**:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 \
  sh -c 'echo hello > /data/message.txt'
~~~

Phần `--mount` gồm các cặp trường phân tách bởi dấu phẩy:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `type=volume` | Chọn loại mount là Docker volume | `type=volume` |
| `source=app-data` hoặc `src=app-data` | Tên volume muốn gắn; có thể để trống để tạo anonymous volume | `source=app-data` |
| `target=/data` hoặc `dst=/data` | Đường dẫn **bên trong container** | `target=/data` |
| `readonly` hoặc `ro` | Gắn mount chỉ đọc | `readonly` |
| `volume-nocopy` | Không tự sao chép nội dung thư mục image vào **volume rỗng** khi gắn | `volume-nocopy` |
| `volume-opt=...` | Tùy chọn cho volume driver khi cần cấu hình nâng cao | Tùy driver, cần hiểu rủi ro lưu trữ |

Nếu named volume `app-data` chưa tồn tại, Docker thường **tự tạo volume** với driver mặc định khi tạo container. Không cần `docker volume create` trước cho mọi tình huống, nhưng tạo trước giúp rõ owner, driver và thông số trong hạ tầng vận hành.

Có thể viết tường minh:

~~~bash
docker volume create app-data
docker run --rm \
  --mount type=volume,src=app-data,dst=/data \
  alpine:3.21 \
  sh -c 'cat /data/message.txt'
~~~

Lệnh `cat` ở ví dụ thứ hai chỉ thành công nếu volume đã có file `message.txt`. Đây là hành vi dự kiến sau khi đã chạy ví dụ ghi dữ liệu trước đó.

### 3.1. Gắn volume chỉ đọc bằng `--mount`

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

Tùy chọn `readonly` chỉ áp dụng **cho mount này ở container này**. Nó không biến toàn bộ root filesystem của container thành chỉ đọc và không ngăn container khác đang có mount ghi vào cùng volume.

### 3.2. Ưu điểm của `--mount`

- Tên trường rõ ràng, tránh nhầm **source trên host/volume name** với **target bên trong container**.
- Dễ mở rộng các tham số như `readonly` và `volume-nocopy`.
- Phân biệt minh bạch `type=volume`, `type=bind`, `type=tmpfs`.
- Khi dùng **bind mount**, `--mount type=bind` có hành vi kiểm tra nguồn cụ thể hơn so với cú pháp `-v` mặc định.

Nhược điểm chủ yếu là lệnh dài hơn. Với câu lệnh vận hành, tài liệu và quy trình có nhiều tùy chọn, độ rõ ràng thường đáng giá.

## 4. Cú pháp `-v`: ngắn gọn nhưng dễ nhầm nguồn

Cú pháp:

~~~text
-v [SOURCE:]TARGET[:OPTIONS]
~~~

Đối với named volume:

~~~bash
docker run --rm -v app-data:/data alpine:3.21 \
  sh -c 'echo hello-from-v > /data/second.txt'
~~~

Docker hiểu `app-data` là **volume name**, còn `/data` là đường dẫn **bên trong container**. Đây là mount tương đương về loại với:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sh -c 'echo hello-from-mount > /data/third.txt'
~~~

Bạn có thể ghi bằng `-v` trong một container và đọc bằng `--mount` ở container khác vì **cả hai tham chiếu cùng named volume**.

### 4.1. Ba dạng thường gặp

| `-v` | Ý nghĩa | Tương ứng với `--mount` |
|---|---|---|
| `-v app-data:/data` | Named volume `app-data`, quyền ghi mặc định | `--mount type=volume,source=app-data,target=/data` |
| `-v app-data:/data:ro` | Named volume gắn chỉ đọc | `--mount type=volume,source=app-data,target=/data,readonly` |
| `-v /data` | **Anonymous volume** tại `/data` | `--mount type=volume,target=/data` |
| `-v /abs/host/dir:/work` | **Bind mount** từ một đường dẫn host | `--mount type=bind,source=/abs/host/dir,target=/work` |

Trong câu lệnh `-v`, một nguồn **là tên volume** hay **là đường dẫn host** có thể được suy ra từ hình thức của chuỗi nguồn. Vì thế, tránh đặt tên volume gây nhầm với đường dẫn và dùng `--mount type=...` khi cần minh bạch ý định.

Cú pháp `--volume` là dạng dài của `-v`, không phải một loại storage mới.

### 4.2. Read-only và các tùy chọn

~~~bash
docker run --rm -v app-data:/data:ro alpine:3.21 \
  sh -c 'cat /data/message.txt'
~~~

Đây là mount chỉ đọc. Trong cú pháp ngắn, các tùy chọn nằm ở phần thứ ba phân tách bằng dấu hai chấm. Trên Windows, đường dẫn host như `C:\projects\app` cũng có dấu hai chấm, nên quoting và cách Docker Desktop phân giải đường dẫn cần được kiểm tra theo shell/OS. Nếu chỉ làm việc với named volume, có thể dùng cú pháp tên volume để giảm khác biệt giữa Windows/macOS/Linux.

### 4.3. Câu hỏi quan trọng: `--mount` và `-v` có khác dữ liệu lưu không?

Với **cùng named volume, cùng target và cùng quyền**, cả hai cú pháp tạo mount có mục đích tương đương. Chúng không tạo ra hai định dạng volume khác nhau, không tự chọn chiến lược backup khác nhau, và không thay đổi ranh giới vòng đời dữ liệu.

Sự khác biệt bạn phải quan tâm là **cách biểu đạt tham số và một số hành vi kiểm tra/khởi tạo khi mount nguồn dạng host path**, không phải một cơ chế persistence hoàn toàn mới.

## 5. Bind mount: điểm khác biệt dễ gây sự cố giữa hai cú pháp

Mặc dù bài này tập trung vào **volume**, cần hiểu bind mount để không vô tình làm Docker tạo thư mục host sai.

Giả sử trên Linux host có thư mục `/srv/app/config`. Bind mount qua cú pháp tường minh:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app/config,target=/app/config,readonly \
  alpine:3.21 ls -la /app/config
~~~

Dạng ngắn:

~~~bash
docker run --rm \
  -v /srv/app/config:/app/config:ro \
  alpine:3.21 ls -la /app/config
~~~

Hai ví dụ giả định **thư mục host đã tồn tại** và Engine có quyền truy cập. Không chạy nguyên văn nếu máy của bạn không có `/srv/app/config`; hãy chọn một thư mục thực đã chuẩn bị và được phép chia sẻ.

### 5.1. Nếu source bind mount không tồn tại?

Một khác biệt quan trọng:

- Với **`--mount type=bind`**, Docker thường **báo lỗi nếu đường dẫn nguồn không tồn tại**, thay vì tự tạo nó (trừ khi bạn chủ động dùng các tùy chọn/khả năng tạo nguồn được hỗ trợ trong môi trường tương ứng).
- Với **`-v /host/path:/container/path`**, Docker có thể **tự tạo thư mục nguồn trên host khi đường dẫn chưa tồn tại**. Điều này rất dễ làm ứng dụng tưởng đã mount file cấu hình nhưng thực tế có **thư mục rỗng** ở nguồn.

Ví dụ lỗi thiết kế: bạn định mount một file `/srv/app/config.yaml` nhưng gõ nhầm `/srv/app/confg.yaml`. Với một số trường hợp `-v`, Docker sẽ tạo đường dẫn thiếu như **thư mục**, sau đó báo lỗi kiểu “not a directory” khi cố gắn vào target file. Ngay cả khi lệnh lỗi, đường dẫn sai đã có thể xuất hiện trên host.

**Khuyến nghị:** dùng `--mount type=bind` và kiểm tra nguồn trước khi tạo container, nhất là khi source phải là một file cấu hình hoặc thư mục dữ liệu đã tồn tại. Không suy rằng một lệnh `-v` chạy thành công đồng nghĩa dữ liệu ở host là nguồn đã dự định.

### 5.2. Bind mount có phụ thuộc đường dẫn host

Tại máy phát triển, đường dẫn host có thể tồn tại; trên CI runner, máy đồng nghiệp hoặc node production, đường dẫn tương ứng **có thể không tồn tại** hoặc có permission khác. Khi triển khai bằng Docker Desktop, đường dẫn được chuyển qua cơ chế file sharing của Desktop/WSL. Nếu kết nối đến **remote Docker Engine**, bind source phải tồn tại và được Engine ở **máy từ xa** nhìn thấy; nó không tự lấy file từ laptop đang chạy Docker CLI.

Named volume giúp giảm phụ thuộc vào đường dẫn cụ thể ở host, nhưng vẫn có tính **cục bộ theo Engine** khi dùng local driver. Cả hai không tự tạo bản sao lưu hoặc cơ chế chuyển dữ liệu giữa máy.

### 5.3. Đừng nhầm tùy chọn chỉ đọc với bảo mật tuyệt đối

Gắn bind mount `:ro` giúp tiến trình container không sửa nội dung qua mount đó. Nhưng:

- Dữ liệu vẫn có thể bị đọc nếu tiến trình có quyền đọc.
- User root/capability và cấu hình bảo mật host có thể mang lại rủi ro rộng hơn mount option.
- Các mount **khác** hoặc tiến trình host có thể vẫn sửa dữ liệu ở nguồn.
- Đừng mount cả thư mục nhạy cảm của host khi container chỉ cần một file con.

Với SELinux trên Linux, những tùy chọn relabel như `:z`/`:Z` của cú pháp `-v` có thể liên quan đến **bind mount** trong môi trường hỗ trợ; không dùng tùy tiện vì có thể thay đổi nhãn bảo mật của filesystem host. Đối với **named volume**, áp dụng quyền sở hữu/ACL/mode và chính sách của driver phù hợp thay vì chép nguyên tùy chọn của bind mount.

## 6. Mount vào thư mục đã có dữ liệu: copy ban đầu và che nội dung

Đây là chi tiết rất quan trọng khi gắn volume vào thư mục được Dockerfile chuẩn bị sẵn.

### 6.1. Named volume mới, rỗng: thường có bước sao chép dữ liệu

Giả sử image đã có:

~~~text
/app/defaults/config.json
/app/defaults/schema.sql
~~~

Nếu bạn gắn một **volume mới và rỗng** vào `/app/defaults`, Docker thường **sao chép nội dung đang có ở thư mục image đó vào volume** trước khi container dùng mount, trừ khi vô hiệu hóa bằng `volume-nocopy`.

Cơ chế này hữu ích cho “seed data” hoặc dữ liệu mặc định, nhưng cũng có thể làm bạn bất ngờ: volume không trống nữa ngay sau khi container được tạo.

### 6.2. Volume đã có dữ liệu: nội dung của mount che nội dung image

Nếu `app-data` đã chứa `config.json` từ lần chạy trước, khi gắn nó vào `/app/defaults`, tiến trình nhìn thấy nội dung của **volume**, không thấy các file của image bị che ở cùng vị trí. Build image mới có `config.json` mặc định mới **không tự ghi đè volume cũ**.

Đây là nguyên nhân phổ biến của câu hỏi “đã cập nhật Dockerfile nhưng cấu hình trong container vẫn là bản cũ”. Nguồn thực của file có thể là volume được tái sử dụng.

### 6.3. `volume-nocopy` dùng khi nào?

Khi muốn đảm bảo volume mới **không nhận sẵn dữ liệu từ image**, dùng:

~~~bash
docker run --rm \
  --mount type=volume,source=empty-data,target=/app/defaults,volume-nocopy \
  IMAGE_NAME
~~~

Thay `IMAGE_NAME` bằng image thật. Nếu thư mục image có file, nó vẫn bị **che** khi mount nhưng không được copy vào volume rỗng. Cần tránh dùng `volume-nocopy` khi ứng dụng phụ thuộc vào việc sao chép dữ liệu khởi tạo từ image.

Với cú pháp `-v`, bạn có thể thấy tùy chọn `nocopy` khi Docker hỗ trợ; cú pháp `--mount ... volume-nocopy` thường rõ ràng hơn cho thí nghiệm này.

### 6.4. Bind mount thì sao?

Bind mount **không tự copy dữ liệu image vào host directory**. Nó sử dụng nội dung đang có ở source host để che cây thư mục tương ứng trong container. Nếu thư mục host rỗng, tiến trình có thể thấy thư mục đích rỗng dù image có file ở đó.

Vì thế, copy ban đầu là hành vi cần hiểu riêng của **empty Docker volume** trong tình huống phù hợp; không được suy nó cũng đúng với bind mount hay các loại mount khác.

## 7. Lab A — Ghi bằng `--mount`, đọc bằng `-v`, xóa container vẫn giữ dữ liệu

Lab này hoàn toàn dùng image `alpine:3.21` và một named volume do người học tạo. Không cần ứng dụng hay thư viện bên ngoài; chỉ cần Docker Engine Linux containers. Các lệnh dùng cú pháp Bash/WSL/macOS, nhưng lệnh Docker đơn dòng cũng áp dụng được trong PowerShell.

**Điều kiện an toàn:** kiểm tra các tên `ps-mount-lab-data` và `ps-mount-lab-writer` chưa được dự án khác dùng. Nếu đã tồn tại, chọn tên khác trước khi chạy; không xóa volume của người khác chỉ vì tên bị trùng.

### 7.1. Tạo volume và kiểm tra

~~~bash
docker volume create ps-mount-lab-data
docker volume ls
docker volume inspect ps-mount-lab-data
~~~

Bạn có thể thấy các trường như `Name`, `Driver`, `Mountpoint`, `Labels` hoặc `Options`. `Mountpoint` cho biết đường dẫn được Engine quản lý và **không phải lời mời** chỉnh sửa nó trực tiếp.

### 7.2. Tạo container, ghi file bằng `--mount`

~~~bash
docker run --name ps-mount-lab-writer \
  --mount type=volume,source=ps-mount-lab-data,target=/data \
  alpine:3.21 \
  sh -c 'printf "hello-persistent-storage\n" > /data/message.txt'
~~~

Container này tạo file trong **volume**. Tiến trình ghi xong sẽ kết thúc; container vẫn còn ở trạng thái Exited vì không dùng `--rm`.

Kiểm tra kết quả và thông tin mount:

~~~bash
docker logs ps-mount-lab-writer
docker inspect ps-mount-lab-writer --format '{{json .Mounts}}'
docker ps -a --filter name=ps-mount-lab-writer
~~~

Lệnh `docker logs` có thể trống vì script chỉ ghi vào file, không in stdout. Điều đó không có nghĩa không có dữ liệu trong volume.

### 7.3. Xóa container cũ rồi đọc bằng cú pháp `-v`

~~~bash
docker rm ps-mount-lab-writer

docker run --rm \
  -v ps-mount-lab-data:/data:ro \
  alpine:3.21 \
  cat /data/message.txt
~~~

Kết quả dự kiến:

~~~text
hello-persistent-storage
~~~

Thông điệp còn tồn tại dù container ghi ban đầu đã bị xóa. Đây là minh chứng trực tiếp rằng **named volume có vòng đời độc lập** với writable layer của một container.

### 7.4. Thử ghi khi mount read-only

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/data,readonly \
  alpine:3.21 \
  sh -c 'echo should-fail > /data/blocked.txt'
~~~

**Lệnh này được kỳ vọng thất bại**, thường báo `Read-only file system`. Nó không chứng minh volume đã mất dữ liệu; mount chỉ đọc chặn tạo file từ container này.

Kiểm tra lại:

~~~bash
docker run --rm -v ps-mount-lab-data:/data:ro alpine:3.21 \
  sh -c 'cat /data/message.txt; test ! -e /data/blocked.txt'
~~~

### 7.5. Kiểm chứng hai cú pháp chia sẻ cùng volume

Tạo một file khác bằng `-v`:

~~~bash
docker run --rm -v ps-mount-lab-data:/data alpine:3.21 \
  sh -c 'printf "written-using-short-form\n" > /data/second.txt'
~~~

Đọc bằng `--mount`:

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/data \
  alpine:3.21 \
  sh -c 'cat /data/message.txt /data/second.txt'
~~~

Dự kiến hiển thị cả hai dòng. Điều này xác nhận `--mount` và `-v` **không tạo vùng lưu khác nhau** khi cùng tham chiếu named volume.

### 7.6. Dọn lab sau khi kiểm tra xong

Chỉ khi không cần giữ dữ liệu của bài thực hành:

~~~bash
docker volume rm ps-mount-lab-data
~~~

Việc xóa volume là thao tác **xóa dữ liệu có chủ đích**. Với hệ thống thật, chỉ xóa sau khi xác minh dữ liệu không còn cần hoặc đã có backup/được duyệt. Không chạy lệnh dọn phạm vi rộng như `docker volume prune`/`docker system prune --volumes` để xóa một volume duy nhất.

## 8. Lab B — Minh họa seed data và `volume-nocopy`

Lab này phân biệt **copy nội dung image sang volume rỗng** với **không copy**.

### 8.1. Tạo image có file trong thư mục đích

Tạo thư mục `ps-mount-seed-demo` với `Dockerfile`:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /defaults \
    && printf 'from-image\n' > /defaults/config.txt
CMD ["sh", "-c", "ls -la /defaults && cat /defaults/config.txt"]
~~~

Build:

~~~bash
docker build -t ps-mount-seed:lab .
~~~

Image chứa file `/defaults/config.txt`. Không cần bind mount mã nguồn hay tạo volume lúc build.

### 8.2. Mount volume mới, không dùng `volume-nocopy`

~~~bash
docker volume create ps-mount-seeded
docker run --rm \
  --mount type=volume,source=ps-mount-seeded,target=/defaults \
  ps-mount-seed:lab
~~~

Kết quả mong đợi có dòng:

~~~text
from-image
~~~

Với một volume **mới, rỗng**, Docker đã đưa file mặc định từ filesystem image vào volume. Xem trực tiếp qua container khác:

~~~bash
docker run --rm -v ps-mount-seeded:/data:ro \
  alpine:3.21 cat /data/config.txt
~~~

Bây giờ, ngay cả sau khi xóa container, volume vẫn có `config.txt`.

### 8.3. Mount volume mới với `volume-nocopy`

~~~bash
docker volume create ps-mount-nocopy
docker run --rm \
  --mount type=volume,source=ps-mount-nocopy,target=/defaults,volume-nocopy \
  ps-mount-seed:lab \
  sh -c 'ls -la /defaults; test ! -e /defaults/config.txt'
~~~

**Lưu ý:** Dockerfile của image ví dụ có **CMD** mặc định nhưng không có ENTRYPOINT. Các đối số `sh -c ...` sau tên image thay CMD, nên đoạn kiểm tra trên chạy script thay vì lệnh `cat` mặc định.

Dự kiến thư mục mount không có `config.txt`. Dữ liệu có trong image ở đường dẫn đó đã bị **che bởi mount**, nhưng vì `volume-nocopy` nên không được sao chép sang volume mới.

Đối chiếu:

~~~bash
docker run --rm -v ps-mount-seeded:/data:ro alpine:3.21 ls -la /data
docker run --rm -v ps-mount-nocopy:/data:ro alpine:3.21 ls -la /data
~~~

Hai volume có nguồn gốc tạo giống nhau nhưng khác chính sách copy-up ban đầu.

### 8.4. Dọn đúng đối tượng thí nghiệm

~~~bash
docker volume rm ps-mount-seeded ps-mount-nocopy
docker image rm ps-mount-seed:lab
~~~

Không dùng lại những tên này cho dữ liệu thật. Nếu một volume còn bị container tham chiếu, Docker có thể từ chối xóa; hãy xem `docker ps -a` và `docker inspect ... .Mounts` để xác định container của **lab** còn tồn tại trước khi xóa, tránh động tới container khác.

## 9. Anonymous volume: vì sao dễ mất dấu dữ liệu?

Có thể tạo anonymous volume bằng:

~~~bash
docker run --name ps-mount-anon-demo \
  -v /data \
  alpine:3.21 \
  sh -c 'echo temporary-but-stored > /data/message.txt'
~~~

Docker sinh một tên volume ngẫu nhiên. Kiểm tra:

~~~bash
docker inspect ps-mount-anon-demo --format '{{json .Mounts}}'
docker volume ls
~~~

Dù volume không có tên do người dùng đặt, nó vẫn tồn tại như một volume do Docker quản lý. Tuy nhiên, nếu bạn không ghi lại tên, việc gắn lại một cách rõ ràng ở container khác sẽ khó khăn hơn.

Một số hành vi cần nhớ:

- **`docker rm CONTAINER`** mặc định không chủ động xóa named volume và không nên được xem là quy trình backup anonymous volume.
- **`docker rm -v CONTAINER`** hoặc **`docker run --rm`** có thể loại bỏ **anonymous volumes do container sử dụng** theo cơ chế vòng đời tương ứng; **named volume không bị xóa chỉ vì dùng các lệnh này**.
- **`docker compose down`** mặc định không xóa named volumes của dự án. Anonymous volumes còn có thể tồn tại nhưng không có tên ổn định để Compose tự gắn lại trong lần `up` tiếp theo.
- **`docker compose down --volumes`** có phạm vi rộng hơn, có thể xóa cả named volumes trong khai báo Compose và anonymous volumes của các container dự án; không dùng nếu dữ liệu cần giữ.

Dọn container/anonymous volume của lab:

~~~bash
docker rm -v ps-mount-anon-demo
~~~

Nếu yêu cầu dữ liệu bền vững, hãy chọn **named volume với tên ổn định** và chính sách backup, không dựa vào việc nhớ một chuỗi ID ngẫu nhiên do Engine sinh.

## 10. Compose: dùng named volume có tên ổn định ở cấp dự án

Docker Compose cho phép khai báo volume cho service dưới dạng **short syntax** gần với `-v` hoặc **long syntax** tường minh như `--mount`.

Ví dụ `compose.yaml` cho một dự án thực hành:

~~~yaml
services:
  writer:
    image: alpine:3.21
    command:
      - sh
      - -c
      - 'printf "write-from-compose\n" >> /data/events.log; cat /data/events.log'
    volumes:
      - type: volume
        source: app_state
        target: /data

  reader:
    image: alpine:3.21
    command:
      - cat
      - /data/events.log
    volumes:
      - app_state:/data:ro

volumes:
  app_state:
~~~

Trong ví dụ:

- Service `writer` dùng **long syntax**: `type: volume`, `source: app_state`, `target: /data`.
- Service `reader` dùng **short syntax**: `app_state:/data:ro`, tức cùng volume nhưng chỉ đọc.
- Top-level `volumes: app_state:` định nghĩa một **named volume do Compose quản lý**. Tên thật trong Docker Engine thường có tiền tố tên dự án Compose để tránh trùng, trừ khi cấu hình `name` hoặc `external` thay đổi.
- Vì cả hai service chia sẻ volume, reader có thể đọc file mà writer đã ghi, miễn **writer chạy trước**.

### 10.1. Thực hành tránh race condition

Đứng trong thư mục chứa `compose.yaml` và chạy tuần tự:

~~~bash
docker compose config --quiet
docker compose run --rm writer
docker compose run --rm reader
docker compose down
~~~

Kết quả của `reader` dự kiến có dòng `write-from-compose`. Dùng `docker compose run --rm` tuần tự để không gặp trường hợp reader khởi động trước khi writer tạo file.

Sau `docker compose down`, named volume **thường vẫn được giữ**. Có thể chạy lại:

~~~bash
docker compose run --rm reader
~~~

Nếu còn cùng project name và volume chưa bị xóa, file vẫn tồn tại. Kiểm tra tên volume cụ thể bằng:

~~~bash
docker volume ls
~~~

**Không dựa hoàn toàn vào tên thư mục khi đổi tên dự án Compose.** Nếu chuyển project directory hoặc dùng `-p` khác, Compose có thể dùng một named volume khác vì project scope thay đổi. Trong triển khai cần tên volume ổn định giữa các lần release, có thể khai báo `name` hoặc `external` với quy trình quản trị tương ứng.

### 10.2. External volume trong Compose

Khi volume được tạo và quản lý độc lập với lifecycle của Compose:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "ls -la /data"]
    volumes:
      - app_existing:/data

volumes:
  app_existing:
    external: true
    name: organization-app-data
~~~

Volume `organization-app-data` phải được tạo sẵn bởi quy trình vận hành trước khi chạy Compose. `external: true` thông báo Compose **không sở hữu vòng đời tạo/xóa** của volume này như volume nội bộ dự án; tên được lấy trực tiếp thay vì thêm tiền tố project.

Với môi trường thật, cần quản lý quyền truy cập, backup, di chuyển dữ liệu và cách nhiều deployment sử dụng volume cùng tên. `external: true` không biến local Docker volume thành storage có thể dùng từ mọi máy.

### 10.3. Dọn dẹp Compose một cách có chủ đích

- `docker compose down`: thường xóa container và mạng do dự án tạo, **giữ named volume**.
- `docker compose down --volumes`: **xóa cả dữ liệu volume** trong phạm vi lệnh theo chính sách Docker Compose; chỉ dùng khi đã kiểm tra và xác nhận dữ liệu không cần nữa.
- Để dọn đúng volume lab, kiểm tra `docker volume ls`/`inspect`, bảo đảm không có container còn sử dụng, rồi xóa đúng tên volume của lab hoặc dùng `down --volumes` **trên đúng dự án lab**.

Không dùng `docker volume prune` hoặc `docker system prune --volumes` trên Docker Engine dùng chung để dọn một bài thực hành.

## 11. Quyền truy cập, dữ liệu đồng thời và bảo mật

### 11.1. Tùy chọn readonly không thay thế quyền UNIX

Ví dụ:

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/data,readonly \
  alpine:3.21 ls -la /data
~~~

Quyền đọc thành công phụ thuộc vào mode/owner/ACL và user bên trong container. Mount `readonly` chỉ hạn chế **việc ghi qua mount đó**, không cho phép user thiếu quyền tự động đọc file.

Ngược lại, một mount quyền ghi **không đảm bảo** ứng dụng chạy bằng UID không phải root sẽ ghi được. Cần kiểm tra owner và permission phù hợp với user runtime, ví dụ `USER 10001:10001` trong Dockerfile. Không đặt `chmod 777` cho mọi volume chỉ để bỏ qua lỗi quyền.

Với Docker Desktop, UID/GID và cơ chế chia sẻ file host có thể khác Linux chạy trực tiếp; việc xử lý permission của **bind mount** còn chịu ảnh hưởng backend và hệ điều hành host.

### 11.2. Volume có thể chứa dữ liệu nhạy cảm

Dữ liệu trong volume có thể gồm mật khẩu, token, thông tin người dùng hoặc file database. Volume **không mặc định là hệ thống quản lý secrets** và Docker local volume không tự đảm bảo mã hóa, backup, kiểm toán hoặc phân quyền ở mức ứng dụng.

Cần xác định:

1. Dữ liệu nào được phép lưu; dữ liệu nhạy cảm cần được bảo vệ ở lớp nào?
2. Ai có quyền dùng Docker API/daemon? Quyền điều khiển Docker Engine thường có tác động bảo mật rất rộng.
3. Ai có quyền đọc/ghi volume qua các container được tạo?
4. Có mã hóa ở tầng storage/host hoặc bên ứng dụng khi yêu cầu không?
5. Khi xóa volume, dữ liệu có cần giữ lại theo chính sách pháp lý/kiểm toán hay không?

**Gắn Docker socket hoặc chạy container privileged để “sửa quyền volume”** thường mở rộng quyền quá mức. Hãy thiết kế UID/GID, mount options và quyền storage phù hợp.

### 11.3. Nhiều container dùng chung một volume

Có thể gắn cùng named volume vào nhiều container, nhưng cần xét hành vi ứng dụng:

- Nếu chỉ đọc cùng một tập file bất biến, nhiều reader thường dễ quản lý hơn.
- Nếu một writer và nhiều reader, cần cơ chế đồng bộ để reader không nhận file đang ghi dở.
- Nếu nhiều writer, phải có file locking/transaction/synchronization phù hợp.
- Với cơ sở dữ liệu dạng file hoặc công cụ không hỗ trợ multi-writer trên cùng storage, chia sẻ volume không biến nó thành hệ thống database phân tán.

Docker volume giải quyết **cấp đường dẫn lưu trữ**, không tự đảm bảo tính nhất quán dữ liệu của ứng dụng.

## 12. Backup và khôi phục: volume bền vững không có nghĩa đã an toàn

**Persistence** có nghĩa dữ liệu không mất chỉ vì container bị thay thế. **Backup** có nghĩa có bản sao có thể khôi phục khi dữ liệu bị xóa, lỗi đĩa, mã độc hoặc thao tác nhầm. Hai khái niệm khác nhau.

### 12.1. Ví dụ backup named volume của lab

Giả sử named volume `ps-mount-lab-data` đã có dữ liệu; đứng trong thư mục **được phép tạo file backup** trên Linux/WSL/macOS:

~~~bash
docker run --rm \
  --mount type=volume,source=ps-mount-lab-data,target=/source,readonly \
  --mount type=bind,source="$PWD",target=/backup \
  alpine:3.21 \
  sh -c 'tar -czf /backup/ps-mount-lab-data.tgz -C /source .'
~~~

Ở ví dụ, `$PWD` là **đường dẫn thư mục hiện tại của shell Bash**, không phải cú pháp bắt buộc hoạt động giống hệt trong PowerShell. Trên Windows, hãy dùng đường dẫn bind mount hợp lệ được Docker Desktop chia sẻ hoặc công cụ backup phù hợp của môi trường.

Tarball sẽ được ghi ở thư mục host đã bind vào `/backup`. Đối với dữ liệu thật, không để file backup lẫn với log hoặc thư mục công khai; bảo vệ quyền đọc, mã hóa và lưu trữ ngoài node khi có yêu cầu.

**Cảnh báo nhất quán:** nếu ứng dụng đang ghi database/file trong lúc backup, file tar có thể **không đại diện cho một trạng thái nhất quán**. Với database, ưu tiên cơ chế backup/snapshot do DBMS hoặc storage hỗ trợ, có checkpoint/quiesce/transaction semantics; không chỉ tar dữ liệu đang ghi rồi giả định có thể restore.

### 12.2. Ví dụ khôi phục vào volume mới

Tạo volume đích riêng, **không khôi phục đè lên volume production đang chạy**:

~~~bash
docker volume create ps-mount-restored

docker run --rm \
  --mount type=volume,source=ps-mount-restored,target=/restore \
  --mount type=bind,source="$PWD",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar -xzf /backup/ps-mount-lab-data.tgz -C /restore'
~~~

Kiểm tra dữ liệu sau khôi phục:

~~~bash
docker run --rm -v ps-mount-restored:/data:ro \
  alpine:3.21 ls -la /data
~~~

Nếu backup được tạo từ lab ở mục 7, có thể kiểm tra `cat /data/message.txt`. Trong production, cần test khả năng khôi phục bằng quy trình riêng, đảm bảo backup đủ dữ liệu và version của ứng dụng/schema tương thích.

Sau lab và khi chắc chắn không cần volume đích:

~~~bash
docker volume rm ps-mount-restored
~~~

Lệnh trên xóa **volume đích lab**. File tar backup được lưu trên host không tự bị xóa khi container kết thúc; chỉ xóa nó khi bạn xác nhận không còn cần dữ liệu này.

## 13. Khắc phục sự cố khi gắn volume

| Triệu chứng | Khả năng thường gặp | Hướng kiểm tra |
|---|---|---|
| Container tạo lại bị “mất dữ liệu” | Đã dùng writable layer/anonymous volume, hoặc gắn **volume khác tên** | `docker inspect ... .Mounts`, `docker volume ls`, Compose project name |
| `docker run -v ...` chạy nhưng target trống | Bind source bị gõ sai và Docker tạo thư mục rỗng; mount che nội dung image | Xem source/type qua `docker inspect`, kiểm tra host path có đúng không |
| `--mount type=bind` báo source không tồn tại | Đường dẫn host sai, thiếu quyền, hoặc Engine ở máy khác | Kiểm tra nguồn từ **phía Docker Engine**, không chỉ phía CLI |
| File mặc định trong image không còn thấy | Mount che thư mục image bằng dữ liệu volume/bind source | Xem `.Mounts`, so sánh container không mount |
| Volume mới tự có file từ image | Docker tự copy nội dung thư mục image vào empty volume | Kiểm tra quy trình seed; dùng `volume-nocopy` nếu không muốn |
| `readonly` mà ứng dụng cố ghi | Mount được cấu hình chỉ đọc | Kiểm tra `RW` trong inspect, bỏ readonly nếu thật sự cần ghi |
| `permission denied` dù mount có RW | UID/GID/mode, ACL, user namespace hoặc policy của host | `id` trong container, `ls -ln` của mount, SELinux/AppArmor nếu liên quan |
| `docker compose down` rồi dùng volume không đúng | Đổi project name hoặc nguồn volume; anonymous volume không được gắn lại | `docker compose config`, top-level volume name/external, `docker volume ls` |
| `docker volume rm` báo volume đang được sử dụng | Có container đang giữ tham chiếu, kể cả container đã dừng | `docker ps -a`, inspect Mounts; không ép xóa container khác |
| Docker Desktop không tìm thấy folder Mountpoint trên Windows | Volume lưu trong Engine VM/WSL chứ không ở đường dẫn Windows tương ứng | Dùng Docker volume API/container helper/backup, không sửa file VM trực tiếp |
| Bind mount trên Windows hiển thị sai nội dung | Path translation, quyền chia sẻ file, khác biệt shell, CRLF/case-sensitivity | Kiểm tra absolute path, Docker context/backend và file sharing |
| Database lỗi khi hai service dùng chung volume | Concurrent writes không được DB/file format hỗ trợ | Xem cơ chế lock/transaction, dùng kiến trúc DB phù hợp |
| Backup tar không khôi phục được DB nhất quán | Copy file trong lúc DB ghi, hoặc thiếu file/WAL | Dùng công cụ backup của DBMS/snapshot nhất quán, test restore |
| Đĩa đầy dù image gọn | Volume, log hoặc build cache tăng, không phải image layer | `docker system df -v`, đánh giá volume/log/cache và filesystem thực |

### 13.1. Quy trình chẩn đoán từng bước

Trước khi sửa hoặc xóa dữ liệu:

~~~bash
docker context show
docker ps -a
docker volume ls
docker volume inspect VOLUME_NAME
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'
docker system df -v
~~~

Thay `VOLUME_NAME`/`CONTAINER_NAME` bằng đối tượng thực tế và chỉ chạy inspect khi đối tượng tồn tại.

Đọc từng trường trong kết quả `.Mounts`:

| Trường | Ý nghĩa |
|---|---|
| `Type` | `volume`, `bind` hoặc loại mount khác |
| `Name` | Tên volume nếu là Docker-managed volume |
| `Source` | Đường dẫn nguồn của Engine/host, không nhất thiết truy cập được trực tiếp từ máy chạy CLI |
| `Destination` | Đường dẫn mount **bên trong container** |
| `RW` | Docker báo mount có thể ghi hay không |
| `Driver` | Volume driver áp dụng (khi có) |

Tiếp đó xác minh: ứng dụng ghi **đường dẫn nào**, mount đó được tạo từ source gì, user chạy có quyền không, và Docker Engine hiện có phải Engine đã tạo volume ban đầu không. Tránh xử lý bằng `chmod -R 777`, `docker system prune --volumes` hoặc xóa trực tiếp thư mục nội bộ Docker, vì chúng che lỗi thiết kế và có thể gây mất dữ liệu.

## 14. Bài tập tổng hợp và câu hỏi tự đánh giá

**Tình huống:** một nhóm vận hành ứng dụng tải file lên `/srv/uploads`. Docker Compose thay container sau mỗi lần cập nhật image và người dùng báo tệp cũ biến mất. Một thành viên muốn bind mount `/var/company/uploads` bằng `-v`, nhưng đường dẫn host chưa có. Nhóm khác đề xuất named volume, trong khi một service cần đọc nội dung mà không được sửa. Hãy chọn giải pháp và chứng minh hành vi bằng CLI.

### 14.1. Tiêu chí thực hành

| Bước | Minh chứng | Điều cần giải thích |
|---|---|---|
| 1 | Xác định đường dẫn `/srv/uploads` mà ứng dụng ghi | Tại sao chỉ lưu trong writable layer không bền sau recreate? |
| 2 | Tạo named volume và gắn bằng `--mount` | `source` khác `target` thế nào và volume do ai quản lý? |
| 3 | Ghi file, xóa container, gắn cùng volume qua `-v` để đọc | Vì sao file còn tồn tại sau khi xóa container? |
| 4 | Gắn volume với `readonly`/`:ro` | Read-only của mount có khác quyền toàn bộ filesystem không? |
| 5 | Dự đoán kết quả bind mount path chưa tồn tại | Vì sao `-v` có thể tạo host directory nhưng `--mount type=bind` thường báo lỗi? |
| 6 | Chạy Lab B và so sánh hai volume | `volume-nocopy` tác động gì khi thư mục image có file? |
| 7 | Chuyển cấu hình sang Compose named volume | Long syntax và short syntax có trỏ cùng dữ liệu không? |
| 8 | Kiểm tra `docker inspect ... .Mounts` | `Type`, `Source`, `Destination`, `RW` và `Name` nói gì? |
| 9 | Tạo backup và restore vào volume mới | Vì sao dữ liệu tồn tại chưa đồng nghĩa có backup? |
| 10 | Thiết kế quyền và vòng đời dữ liệu | UID/GID, nhiều writer, mã hóa, xóa volume và rollback cần chú ý gì? |

### 14.2. Tự kiểm tra nhanh

- **`--mount type=volume,source=demo,target=/data` và `-v demo:/data` có ghi vào hai vùng khác nhau không?** Không. Khi cùng tham chiếu named volume `demo` trên cùng Engine, chúng gắn cùng dữ liệu theo điều kiện quyền tương ứng.
- **Nếu xóa container nhưng giữ named volume thì file còn không?** Có, nếu dữ liệu đã thật sự được ghi vào volume và volume không bị xóa.
- **Nếu chỉ dùng `docker restart`, writable layer cũ có bị xóa không?** Không; đây vẫn là container cũ. Mất dữ liệu thường xảy ra khi thay/xóa container hoặc lưu dữ liệu ở nơi tạm không được giữ.
- **`-v /data` là named volume hay anonymous volume?** Anonymous volume vì không chỉ định nguồn có tên.
- **Vì sao nên thận trọng với `-v /host/missing:/data`?** Docker có thể tự tạo thư mục nguồn host không tồn tại, che lỗi gõ sai đường dẫn.
- **Named volume mới, rỗng có nhận dữ liệu có sẵn trong thư mục image không?** Thông thường có bước copy mặc định; `volume-nocopy` bỏ bước copy đó.
- **Mount read-only có đảm bảo không ai sửa dữ liệu volume không?** Không. Nó giới hạn việc ghi qua mount cụ thể; container/mount khác hoặc tác nhân host vẫn có thể có quyền ghi.
- **Volume có tự đồng bộ giữa hai Docker Engine độc lập không?** Không đối với local driver mặc định; cần storage/backup/migration thích hợp.
- **`docker compose down --volumes` có vô hại không?** Không. Nó có thể xóa các volume chứa dữ liệu thuộc phạm vi dự án.
- **Dùng named volume có thay thế backup không?** Không; cần bản sao có thể kiểm chứng phục hồi, đặc biệt với DB đang ghi.

Khi hiểu được **loại mount, source, target, quyền đọc/ghi và vòng đời dữ liệu**, bạn có thể dùng `--mount` hoặc `-v` để gắn volume đúng mục đích, tránh mất dữ liệu lúc recreate container và kiểm soát việc triển khai bằng Docker Compose. Kết hợp volume với backup, bảo vệ quyền truy cập, giám sát dung lượng và chiến lược khôi phục sẽ giúp hệ thống Docker vận hành ổn định hơn mà không phụ thuộc vào writable layer ngắn hạn của container.
