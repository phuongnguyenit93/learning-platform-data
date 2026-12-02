# Anonymous volume và cách tránh mất dấu dữ liệu cần giữ

## Bối cảnh và mục tiêu

Container thường cần lưu dữ liệu thay đổi trong lúc chạy, chẳng hạn database files, upload, cache hoặc trạng thái xử lý. Nếu dữ liệu chỉ nằm trong writable layer của container, việc xóa container có thể làm mất dữ liệu cùng với container. Docker volume tách dữ liệu khỏi vòng đời của container và cho phép nhiều container cùng truy cập một vùng lưu trữ theo cấu hình.

**Anonymous volume** là volume do container engine tự tạo với tên định danh ngẫu nhiên khi người dùng yêu cầu mount một volume mà không cung cấp tên. Ví dụ thường gặp là khai báo VOLUME trong Dockerfile hoặc chạy container với mount volume chỉ định target mà không có source. Volume này vẫn có vòng đời độc lập với container, nhưng tên khó nhớ khiến người vận hành dễ mất dấu.

Anonymous volume không mặc định đồng nghĩa với dữ liệu tạm thời. Trong nhiều trường hợp, volume vẫn tồn tại sau khi container bị xóa. Tuy nhiên, một số tùy chọn như docker run --rm, docker rm -v hoặc docker compose down -v có thể xóa anonymous volume. Ngược lại, khi container bị recreate, một anonymous volume cũ có thể không được gắn lại như người vận hành mong đợi nếu không lưu lại định danh và cấu hình mount.

Bài học thuộc chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích anonymous volume được tạo như thế nào và khác named volume ra sao.
- Nhận biết anonymous volume sinh ra từ VOLUME trong Dockerfile hoặc lệnh run.
- Phân biệt volume với writable layer, bind mount và tmpfs.
- Xác định volume nào đang được gắn vào container qua inspect.
- Tìm lại anonymous volume bằng volume list, inspect và bộ lọc container.
- Hiểu tác động của docker rm, docker rm -v, docker run --rm và Compose down.
- Tránh mất dữ liệu khi recreate hoặc thay thế container.
- Sao lưu, khôi phục và chuyển dữ liệu từ anonymous volume sang named volume.
- Đặt quy ước đặt tên, ghi nhận và dọn dẹp volume an toàn.

## Anonymous volume là gì?

### Volume tách dữ liệu khỏi container

Container có writable layer riêng ở phía trên các layer bất biến của image. Khi container ghi vào filesystem, thay đổi thường nằm trong writable layer. Nếu xóa container, writable layer cũng bị xóa.

Volume cung cấp vùng lưu trữ do container engine quản lý và được mount vào một đường dẫn trong container. Dữ liệu trong volume tồn tại độc lập với writable layer và có thể được giữ lại khi container bị xóa.

Có hai loại volume thường gặp:

- **Named volume:** có tên do người dùng đặt, ví dụ app-data. Có thể tham chiếu lại tên này trong các lần tạo container sau.
- **Anonymous volume:** engine tự cấp tên định danh, thường là chuỗi dài ngẫu nhiên. Người dùng có thể truy cập nó qua ID/tên được hiển thị trong volume list hoặc thông tin mount.

Minh họa:

    Image layers
        |
        v
    Container filesystem
        |
        +-- writable layer
        |
        +-- /var/lib/app  <---- mount point
                  |
                  v
             Docker volume
             (anonymous ID)

Khi volume được mount tại /var/lib/app, thao tác đọc/ghi ở đường dẫn này đi vào volume. Dữ liệu được tách khỏi writable layer của container.

### Anonymous volume được tạo khi nào?

Một anonymous volume có thể được tạo theo các cách sau.

**Dockerfile khai báo VOLUME:**

    FROM alpine:3.20
    VOLUME ["/var/lib/app"]

Khi tạo container từ image, Docker tạo volume để mount vào /var/lib/app nếu người dùng không cung cấp một mount khác cho đường dẫn này. Tên volume được engine sinh tự động.

**Chỉ định target volume nhưng không có source:**

    docker run -d --name app alpine:3.20 sleep 3600
    docker run -d --name app-data alpine:3.20 sleep 3600

Hai lệnh trên chưa tạo volume chỉ vì container chạy; cần yêu cầu mount. Ví dụ với cú pháp -v:

    docker run -d --name app \
      -v /var/lib/app \
      my-app:1.0

Cú pháp volume ngắn chỉ nêu đường dẫn đích trong container sẽ yêu cầu Docker tạo anonymous volume cho target đó.

Với cú pháp --mount:

    docker run -d --name app \
      --mount type=volume,target=/var/lib/app \
      my-app:1.0

Không có source được đặt tên nên engine tạo anonymous volume và gắn vào target.

### Vì sao anonymous volume dễ bị mất dấu?

Tên của volume do engine sinh tự động, thường không mang ý nghĩa ứng dụng hoặc môi trường. Khi có nhiều container, volume có thể xuất hiện với các tên dài khó phân biệt. Người vận hành có thể không biết volume nào chứa dữ liệu cần giữ, volume nào thuộc container thử nghiệm và volume nào đã không còn được sử dụng.

Các tình huống thường gặp:

- Xóa container nhưng volume vẫn còn và không biết volume nào cần gắn lại.
- Tạo container mới từ cùng image và nhận một anonymous volume mới.
- Dùng Compose down rồi up và không còn gắn đúng anonymous volume cũ.
- Chạy lệnh prune làm xóa volume không còn container tham chiếu.
- Có nhiều volume cùng mount path nhưng không ghi nhận container, image và thời điểm tạo.

Vì vậy, anonymous volume phù hợp khi muốn engine tự quản lý một vùng lưu trữ gắn với container, nhưng không phải lựa chọn thuận tiện cho dữ liệu cần nhận diện, sao lưu và tái sử dụng lâu dài. Với dữ liệu quan trọng, named volume thường dễ vận hành hơn.

## Anonymous volume khác named volume như thế nào?

| Tiêu chí | Anonymous volume | Named volume |
|---|---|---|
| Tên | Engine tự sinh | Người dùng đặt |
| Khả năng nhận diện | Khó đọc, cần tra cứu ID và mount | Dễ nhận diện theo ứng dụng/môi trường |
| Tham chiếu lại | Phải lưu tên/ID hoặc tìm qua container cũ | Dùng lại bằng tên ổn định |
| Dùng khi recreate | Có thể tạo volume mới nếu không gắn lại volume cũ | Có thể khai báo lại cùng tên |
| Chia sẻ giữa container | Có thể, nếu biết và gắn đúng volume | Thuận tiện qua tên |
| Phù hợp | Dữ liệu phụ trợ hoặc volume do image yêu cầu, khi không cần tên ổn định | Dữ liệu cần giữ, sao lưu, di chuyển và vận hành lâu dài |
| Rủi ro chính | Khó truy vết và dễ bỏ quên hoặc gắn nhầm | Có thể bị xóa nếu người vận hành chủ động xóa volume |

Cả hai đều là volume do engine quản lý. Khác biệt chủ yếu là cách định danh và quản lý vòng đời, không phải anonymous volume tự động kém bền vững hơn named volume.

### Chuyển anonymous volume thành named volume

Docker không có thao tác đổi tên volume trực tiếp theo cách thông thường. Để chuyển sang tên ổn định, hãy tạo named volume mới, sao chép dữ liệu, kiểm tra kết quả rồi cập nhật container để mount named volume.

Ví dụ tạo volume:

    docker volume create app-data

Sao chép từ anonymous volume cũ sang named volume mới bằng một container tạm:

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/source,readonly \
      --mount type=volume,source=app-data,target=/destination \
      alpine:3.20 \
      sh -c 'cd /source && tar cf - . | tar xf - -C /destination'

Thay ANON_VOLUME_ID bằng tên volume thực tế tìm được từ docker volume ls hoặc docker inspect. Cần dừng ứng dụng hoặc đưa dữ liệu về trạng thái nhất quán trước khi sao chép, đặc biệt với database đang ghi.

Sau khi sao chép, kiểm tra file, quyền sở hữu, dung lượng và khả năng ứng dụng đọc dữ liệu. Chỉ chuyển container sang named volume sau khi xác minh bản sao. Giữ volume nguồn cho đến khi quá trình chuyển đổi được nghiệm thu.

## Vòng đời anonymous volume

### Khi tạo container

Khi Docker tạo container và cần mount anonymous volume, engine tạo volume rồi gắn vào đường dẫn đích. Nếu image có sẵn dữ liệu trong thư mục mount point và volume mới rỗng, Docker thường sao chép dữ liệu ban đầu từ image vào volume. Hành vi này giúp image cung cấp cấu trúc dữ liệu hoặc nội dung khởi tạo.

Ví dụ:

    FROM alpine:3.20
    RUN mkdir -p /var/lib/app \
      && echo "initial" > /var/lib/app/state.txt
    VOLUME ["/var/lib/app"]

Khi tạo container từ image, volume mới rỗng được mount vào /var/lib/app. Theo hành vi copy-up mặc định của Docker volume, nội dung ban đầu trong thư mục image có thể được sao chép vào volume.

Có thể tắt hành vi copy-up bằng tùy chọn volume-nocopy trong cú pháp --mount khi phù hợp:

    docker run -d \
      --mount type=volume,target=/var/lib/app,volume-nocopy \
      my-app:1.0

Cần hiểu rõ nội dung image và mục tiêu mount trước khi dùng volume-nocopy; nếu ứng dụng trông đợi file khởi tạo có sẵn trong thư mục, tắt copy-up có thể khiến file không xuất hiện trong volume mới.

### Khi stop và start cùng container

Stop container không xóa container hay volume. Khi start lại chính container đó:

    docker stop app
    docker start app

Container tiếp tục sử dụng mount đã được cấu hình khi tạo. Anonymous volume vẫn được gắn vào container đó và dữ liệu tiếp tục tồn tại.

### Khi xóa container

Lệnh:

    docker rm app

xóa container nhưng thông thường không xóa anonymous volume được gắn vào container. Volume có thể trở thành volume không còn được container nào sử dụng, nhưng vẫn tồn tại trong local volume store.

Lệnh:

    docker rm -v app

yêu cầu xóa các anonymous volume được gắn với container. Named volume không bị xóa bởi tùy chọn này. Cần phân biệt hai loại volume trước khi thực hiện.

### Khi dùng docker run --rm

Lệnh:

    docker run --rm \
      --mount type=volume,target=/var/lib/app \
      my-app:1.0

yêu cầu Docker tự xóa container khi tiến trình kết thúc và đồng thời xóa anonymous volume được gắn với container. Đây là hành vi thuận tiện cho container dùng trong kiểm thử hoặc công việc tạm thời, nhưng nguy hiểm nếu anonymous volume chứa dữ liệu cần giữ.

Named volume không bị xóa chỉ vì container chạy với --rm. Tuy vậy, không nên dựa vào sự khác biệt này để thay thế việc xác định rõ loại mount trong cấu hình.

### Bảng hành vi cần nhớ

| Thao tác | Container | Anonymous volume |
|---|---|---|
| docker stop | Giữ container ở trạng thái stopped | Giữ nguyên và vẫn gắn với container |
| docker start | Khởi chạy lại cùng container | Dùng lại volume cũ |
| docker rm không có -v | Xóa container | Thường giữ volume lại |
| docker rm -v | Xóa container | Xóa anonymous volume gắn với container |
| docker run --rm kết thúc | Tự xóa container | Tự xóa anonymous volume gắn với container |
| docker volume rm ID | Không xóa container | Xóa volume nếu không còn được sử dụng |
| docker volume prune | Không xóa container | Có thể xóa volume không được container sử dụng theo phạm vi prune |

Hành vi chi tiết cần được kiểm tra theo engine và phiên bản đang sử dụng. Trước khi chạy lệnh xóa hoặc prune, hãy kiểm kê volume và xác định dữ liệu cần giữ.

## Tìm và nhận diện anonymous volume

### Liệt kê volume

Dùng:

    docker volume ls

Danh sách có thể chứa tên volume ngẫu nhiên, named volume và driver. Có thể lọc volume không còn được sử dụng:

    docker volume ls --filter dangling=true

Volume dangling thường là volume không được container nào tham chiếu. Dangling không có nghĩa là dữ liệu vô dụng; volume có thể chứa dữ liệu cần khôi phục từ container đã xóa.

### Kiểm tra chi tiết volume

Dùng:

    docker volume inspect VOLUME_NAME

Thông tin thường gồm:

- Name: tên volume hoặc ID do engine cấp.
- Driver: volume driver.
- Mountpoint: vị trí lưu trữ do engine quản lý trên host.
- CreatedAt: thời điểm tạo nếu driver cung cấp.
- Labels: nhãn metadata nếu được gắn.
- Options: tùy chọn của driver.

Không nên thao tác trực tiếp vào Mountpoint trong thư mục quản lý nội bộ của engine khi container đang sử dụng volume. Dùng lệnh volume hoặc một container tạm mount volume để sao lưu/khôi phục.

### Xác định volume đang gắn với container

Dùng:

    docker inspect app

Có thể lọc riêng mount:

    docker inspect --format '{{json .Mounts}}' app

Mỗi mount có thể chứa Type, Name, Source, Destination, Driver, Mode và RW. Với volume, Name giúp nhận diện volume thực tế; Destination cho biết đường dẫn trong container.

Nếu có nhiều volume, đừng dựa vào thứ tự hiển thị. Đối chiếu Destination với đường dẫn dữ liệu ứng dụng đang sử dụng.

### Tìm container đang tham chiếu volume

Có thể lọc container theo volume:

    docker ps -a --filter volume=VOLUME_NAME

Lệnh này giúp tìm container đang hoặc đã từng được cấu hình dùng volume theo khả năng filter của Docker CLI. Kiểm tra cả container đang chạy và container đã dừng để biết mount còn được khai báo ở đâu.

Một quy trình truy vết:

1. Liệt kê volume bằng docker volume ls.
2. Lấy tên volume từ docker inspect container cũ.
3. Inspect volume để xem metadata và thời điểm tạo.
4. Tìm container tham chiếu volume.
5. Đối chiếu mount destination, image, container name và ứng dụng.
6. Ghi nhận volume nào chứa dữ liệu cần giữ trước khi dọn dẹp.

## Tránh mất dấu dữ liệu khi recreate container

### Vì sao container mới có thể nhận volume mới?

Giả sử Dockerfile có:

    VOLUME ["/var/lib/app"]

Tạo container lần đầu:

    docker run -d --name app-v1 my-app:1.0

Docker tạo anonymous volume và gắn vào /var/lib/app. Container ghi dữ liệu vào volume này.

Nếu xóa container mà không xóa volume:

    docker rm app-v1

volume cũ vẫn có thể còn trong volume store. Nhưng khi tạo container mới:

    docker run -d --name app-v2 my-app:1.0

Docker có thể tạo một anonymous volume mới cho mount point. Container app-v2 không tự biết phải dùng lại anonymous volume cũ. Dữ liệu cũ vẫn có thể còn, nhưng ứng dụng mới ghi vào volume mới và người vận hành tưởng rằng dữ liệu đã mất.

Cần tìm và gắn lại volume cũ một cách rõ ràng nếu muốn tiếp tục sử dụng nó:

    docker run -d --name app-v2 \
      --mount type=volume,source=ANON_VOLUME_ID,target=/var/lib/app \
      my-app:1.0

Tuy nhiên, nếu dữ liệu có giá trị lâu dài, chuyển sang named volume giúp tránh phụ thuộc vào ID ngẫu nhiên.

### Gắn lại volume trong Compose

Docker Compose cho phép khai báo named volume rõ ràng:

    services:
      app:
        image: my-app:1.0
        volumes:
          - app-data:/var/lib/app

    volumes:
      app-data:

Compose tạo hoặc dùng lại volume có tên theo project và khai báo. Có thể dùng external volume nếu volume được quản lý bên ngoài project:

    volumes:
      app-data:
        external: true
        name: shared-app-data

Cần bảo đảm volume external đã tồn tại và tên được chọn đúng môi trường.

Nếu Compose dùng cú pháp mount target-only hoặc Dockerfile có VOLUME mà không có volume name ổn định, anonymous volume có thể được tạo. Việc recreate container và down/up có thể làm người vận hành khó xác định volume nào sẽ được gắn lại. Với dữ liệu cần giữ, hãy khai báo named volume trong Compose.

### Tùy chọn --renew-anon-volumes

Docker Compose hỗ trợ:

    docker compose up -d --renew-anon-volumes

Tùy chọn này yêu cầu tạo anonymous volume mới thay vì lấy lại anonymous volume từ container trước đó khi recreate. Đây là hành vi cần hiểu trước khi chạy, vì ứng dụng sẽ thấy một volume rỗng hoặc được khởi tạo lại từ image thay vì dữ liệu volume cũ.

Nếu mục tiêu là giữ dữ liệu, không bật tùy chọn này tùy tiện. Hãy dùng named volume để có định danh ổn định và chỉ dùng renew khi thực sự muốn khởi tạo vùng lưu trữ mới.

### Cẩn trọng với docker compose down -v

Lệnh:

    docker compose down

thông thường xóa container và network do Compose quản lý nhưng giữ volume theo mặc định.

Lệnh:

    docker compose down -v

xóa named volume được khai báo trong cấu hình Compose và anonymous volume được gắn vào container thuộc project theo hành vi của Compose. Đây là thao tác có thể xóa dữ liệu. Không dùng -v nếu chưa có backup và chưa xác nhận volume nào cần giữ.

Với named volume external, Compose không quản lý vòng đời theo cách giống volume nội bộ project; hãy kiểm tra cấu hình external và tài liệu phiên bản Compose trước khi dọn.

## Sao lưu và khôi phục anonymous volume

### Xác định đúng volume trước khi backup

Lấy danh sách mount của container:

    docker inspect --format '{{json .Mounts}}' app

Tìm volume gắn vào đường dẫn dữ liệu, ví dụ /var/lib/app. Ghi lại Name chính xác. Không chọn volume chỉ dựa vào việc tên có vẻ mới hoặc cũ.

Nếu ứng dụng là database, nên dùng quy trình backup nhất quán của database, ví dụ dump logical hoặc snapshot theo hướng dẫn sản phẩm. Sao chép file trực tiếp khi database đang ghi có thể tạo bản backup không nhất quán.

### Backup bằng container tạm

Có thể mount volume ở chế độ chỉ đọc vào container backup và mount một thư mục host làm nơi nhận archive:

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/data,readonly \
      --mount type=bind,source=/absolute/path/backup,target=/backup \
      alpine:3.20 \
      tar -czf /backup/app-data.tar.gz -C /data .

Thay ANON_VOLUME_ID bằng volume name thực tế và thay source bind mount bằng đường dẫn tuyệt đối trên host. Đảm bảo thư mục backup tồn tại và user chạy Docker có quyền ghi.

Container backup dùng --rm để tự xóa container sau khi kết thúc. Mount nguồn là volume đã tồn tại và chỉ đọc; không dùng một anonymous volume mới làm nguồn backup.

### Khôi phục vào volume mới

Tạo named volume đích:

    docker volume create app-data

Giải nén archive vào volume:

    docker run --rm \
      --mount type=bind,source=/absolute/path/backup,target=/backup,readonly \
      --mount type=volume,source=app-data,target=/data \
      alpine:3.20 \
      tar -xzf /backup/app-data.tar.gz -C /data

Sau đó kiểm tra file và ownership:

    docker run --rm \
      --mount type=volume,source=app-data,target=/data,readonly \
      alpine:3.20 \
      ls -la /data

Nếu ứng dụng chạy non-root, kiểm tra UID/GID, mode, ACL và quyền traverse. Backup/restore bằng tar có thể cần giữ owner, group, mode và timestamp phù hợp; lựa chọn tùy chọn tar theo yêu cầu dữ liệu và quyền của môi trường.

Không xóa volume nguồn ngay sau khi giải nén. Trước hết, chạy kiểm tra ứng dụng trên volume đích, xác nhận dữ liệu đầy đủ và tạo backup độc lập.

## Dọn dẹp volume mà không xóa nhầm dữ liệu

### Phân biệt volume đang dùng và volume dangling

Volume đang được container tham chiếu thường không thể bị xóa trực tiếp. Volume không còn container tham chiếu có thể xuất hiện như dangling. Tuy nhiên, anonymous volume cũ có thể vẫn là bản dữ liệu duy nhất sau khi container đã bị xóa.

Trước khi dọn:

    docker volume ls
    docker volume ls --filter dangling=true

Inspect từng volume cần điều tra:

    docker volume inspect VOLUME_NAME

Tìm container tham chiếu:

    docker ps -a --filter volume=VOLUME_NAME

Nếu volume chứa dữ liệu cần giữ, gắn lại hoặc backup trước khi xóa.

### docker volume prune

Lệnh:

    docker volume prune

xóa các local volume không được container nào sử dụng theo phạm vi mặc định của Docker; mặc định thường tập trung vào anonymous volume. Tùy chọn --all có thể mở rộng việc prune sang cả named volume không được sử dụng.

Đây là lệnh dọn dẹp có khả năng xóa dữ liệu. Không chạy prune như bước định kỳ vô điều kiện trên host có dữ liệu quan trọng. Hãy kiểm kê volume dangling, xác định owner và retention trước.

### Xóa một volume cụ thể

Khi đã xác nhận volume không còn cần:

    docker volume rm VOLUME_NAME

Nếu volume vẫn đang được sử dụng, engine từ chối xóa. Không dùng force hoặc xóa trực tiếp dữ liệu trong Mountpoint để né kiểm tra này.

### Quy ước quản lý volume

Với dữ liệu cần giữ, hãy:

- Ưu tiên named volume thay vì anonymous volume.
- Đặt tên theo ứng dụng, môi trường và mục đích, ví dụ billing-prod-db.
- Ghi nhận container/service và đường dẫn mount.
- Dùng labels khi tạo named volume nếu quy trình quản trị cần owner hoặc môi trường.
- Backup theo lịch và kiểm tra khả năng restore.
- Quy định thời gian giữ volume sau khi container bị xóa.
- Dùng prune có kiểm soát và xác nhận danh sách trước khi xóa.
- Không để volume quan trọng chỉ được nhận diện bằng ID ngẫu nhiên.

## Podman và anonymous volume

Podman cũng hỗ trợ volume do engine quản lý và cú pháp mount tương tự. Ví dụ:

    podman run -d --name app \
      -v /var/lib/app \
      alpine:3.20 sleep 3600

Liệt kê và inspect:

    podman volume ls
    podman inspect app
    podman volume inspect VOLUME_NAME

Kết quả volume storage có thể khác theo rootless/rootful user và backend. Volume tạo trong Podman rootless của một user không nhất thiết xuất hiện trong storage của Podman rootful.

Podman hỗ trợ named volume:

    podman volume create app-data
    podman run -d --name app \
      --mount type=volume,source=app-data,target=/var/lib/app \
      my-app:1.0

Cần kiểm tra hành vi của --rm, volume cleanup và lệnh prune theo phiên bản Podman đang dùng. Không giả định mọi chi tiết vòng đời hoàn toàn giống Docker chỉ vì cú pháp gần nhau.

## Bài thực hành: tìm lại anonymous volume và chuyển sang named volume

Mục tiêu là tạo anonymous volume, ghi dữ liệu, xóa container nhưng giữ volume, nhận diện volume còn lại, rồi chuyển dữ liệu sang named volume.

### Bước 1: Tạo container với anonymous volume

    docker run -d --name anon-lab \
      --mount type=volume,target=/data \
      alpine:3.20 sleep 3600

Lệnh tạo anonymous volume cho target /data vì không cung cấp source volume name.

### Bước 2: Ghi dữ liệu và xác định volume ID

    docker exec anon-lab sh -c 'echo important-data > /data/record.txt'
    docker inspect --format '{{json .Mounts}}' anon-lab

Ghi lại giá trị Name của mount có Destination là /data. Có thể dùng:

    docker volume ls

để đối chiếu tên volume.

### Bước 3: Xóa container nhưng giữ volume

    docker rm anon-lab

Không thêm tùy chọn -v. Volume không còn được container tham chiếu nhưng thường vẫn tồn tại trong local volume store.

Kiểm tra:

    docker volume ls --filter dangling=true
    docker volume inspect ANON_VOLUME_ID

### Bước 4: Tạo container mới và gắn lại volume cũ

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/data,readonly \
      alpine:3.20 \
      cat /data/record.txt

Thay placeholder bằng tên volume thực tế. Kết quả cần hiển thị important-data. Tùy chọn --rm ở đây chỉ dọn container kiểm tra; mount volume đã có không trở thành anonymous volume mới và được mount readonly.

### Bước 5: Chuyển dữ liệu sang named volume

Tạo volume:

    docker volume create app-data-lab

Sao chép dữ liệu:

    docker run --rm \
      --mount type=volume,source=ANON_VOLUME_ID,target=/source,readonly \
      --mount type=volume,source=app-data-lab,target=/destination \
      alpine:3.20 \
      sh -c 'cd /source && tar cf - . | tar xf - -C /destination'

Kiểm tra:

    docker run --rm \
      --mount type=volume,source=app-data-lab,target=/data,readonly \
      alpine:3.20 \
      cat /data/record.txt

### Bước 6: Dọn lab

Sau khi xác nhận dữ liệu trong app-data-lab, có thể xóa anonymous volume nguồn:

    docker volume rm ANON_VOLUME_ID

Chỉ thực hiện nếu đã thay placeholder bằng đúng ID và không còn cần nguồn. Xóa named volume lab khi hoàn tất và chắc chắn dữ liệu không cần giữ:

    docker volume rm app-data-lab

Nếu muốn giữ lại kết quả để thực hành tiếp, không chạy hai lệnh xóa volume trên.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Anonymous volume luôn bị xóa khi container bị xóa | docker rm không có -v thường giữ anonymous volume |
| Anonymous volume là dữ liệu tạm như tmpfs | Anonymous volume là volume lưu trữ do engine quản lý và có thể tồn tại sau container |
| Tạo container mới từ cùng image tự dùng volume cũ | Engine có thể tạo anonymous volume mới; cần gắn lại volume cũ hoặc dùng named volume |
| docker run --rm chỉ xóa container | --rm cũng xóa anonymous volume gắn với container khi container kết thúc |
| docker rm -v xóa mọi volume | Tùy chọn này xóa anonymous volume gắn với container; named volume không bị xóa bởi nó |
| docker compose down luôn xóa volume | down mặc định giữ volume; down -v có thể xóa volume thuộc project |
| docker volume ls --filter dangling=true chỉ hiện rác | Volume dangling có thể chứa dữ liệu cần phục hồi |
| docker volume prune là thao tác vô hại | Prune xóa volume không được sử dụng; có thể mất dữ liệu không còn container tham chiếu |
| Image VOLUME là named volume | VOLUME khai báo mount point; khi tạo container engine có thể tạo anonymous volume nếu không có mount khác |
| Có thể nhận diện volume bằng Mountpoint trên host rồi sửa trực tiếp | Mountpoint do engine quản lý; dùng volume command hoặc container tạm để thao tác |

## Ghi nhớ

Anonymous volume là volume do engine tự cấp tên khi mount một target mà không có tên volume rõ ràng. Nó tách dữ liệu khỏi writable layer và có thể tồn tại sau khi container bị xóa bằng docker rm thông thường. Vì tên ngẫu nhiên khó nhận diện, người vận hành cần ghi lại volume ID, container, mount destination và mục đích dữ liệu.

Các lệnh có hành vi vòng đời khác nhau: stop/start giữ volume cùng container; docker rm thường giữ anonymous volume; docker rm -v và docker run --rm có thể xóa anonymous volume; docker compose down mặc định giữ volume, còn down -v có thể xóa volume của project. Prune có thể xóa volume không còn được container tham chiếu, nên dangling không đồng nghĩa dữ liệu vô dụng.

Với dữ liệu quan trọng, hãy ưu tiên named volume được khai báo rõ trong Docker run hoặc Compose. Nếu đang có anonymous volume cần giữ, inspect để xác định đúng ID, backup hoặc sao chép sang named volume, xác minh dữ liệu và quyền truy cập rồi mới dọn volume nguồn. Không dùng lệnh xóa hoặc prune trước khi biết chính xác volume nào đang chứa dữ liệu cần bảo toàn.
