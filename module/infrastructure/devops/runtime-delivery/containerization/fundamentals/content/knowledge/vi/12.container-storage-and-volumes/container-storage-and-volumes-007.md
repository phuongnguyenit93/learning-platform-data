# Lưu trữ dữ liệu với volume, bind mount và tmpfs

## Dữ liệu image bị che khi mount vào một đường dẫn đã có nội dung

Một image có thể chứa sẵn file và thư mục tại các đường dẫn như `/app/config`, `/var/www/html` hoặc `/usr/share/nginx/html`. Khi khởi chạy container và gắn một volume, bind mount hoặc tmpfs vào đúng đường dẫn đó, mount sẽ trở thành filesystem được nhìn thấy tại điểm gắn. Nội dung vốn có trong image ở phía dưới mount vẫn còn trong image layer, nhưng tiến trình trong container không nhìn thấy nó trong thời gian mount đang phủ lên đường dẫn.

Hiện tượng này thường được gọi là *mount obscures existing data* (mount che khuất dữ liệu có sẵn). Nó không đồng nghĩa dữ liệu image bị xóa. Khi container được tạo lại mà không gắn mount đó, nội dung gốc của image lại xuất hiện. Hiểu rõ hành vi này giúp tránh nhầm lẫn khi ứng dụng báo thiếu file cấu hình, thư viện, web asset hoặc thư mục dữ liệu sau khi thêm volume.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hành vi mount che khuất là một phần quan trọng của mô hình filesystem container: image cung cấp nội dung ban đầu, còn mount thay thế góc nhìn filesystem tại một đường dẫn trong container.

### 1. Vì sao dữ liệu trong image bị che?

Container có một filesystem được tạo từ các layer của image và một writable layer riêng của container. Khi container chạy, runtime thiết lập các mount trong mount namespace của container. Nếu một filesystem khác được mount vào một thư mục đang có nội dung, tiến trình nhìn thấy nội dung của filesystem được mount tại đường dẫn đó.

Ví dụ image chứa:

```text
/app/
├── server
├── config/
│   ├── default.yml
│   └── logging.yml
└── static/
    ├── index.html
    └── app.js
```

Nếu chạy:

```bash
docker run --rm \
  --mount type=bind,src=/srv/empty-config,dst=/app/config \
  my-company/app:1.0
```

và thư mục host `/srv/empty-config` đang rỗng, bên trong container `/app/config` sẽ nhìn thấy thư mục host rỗng. Hai file `default.yml` và `logging.yml` vốn có trong image bị che khuất trong lúc mount hoạt động. Các file `/app/server` và `/app/static` không bị ảnh hưởng vì chúng nằm ngoài mount target.

Sơ đồ minh họa:

```mermaid
flowchart TB
    subgraph Image[Image filesystem]
      I1[/app/server]
      I2[/app/config/default.yml]
      I3[/app/config/logging.yml]
      I4[/app/static/index.html]
    end
    subgraph Mount[Filesystem được mount vào /app/config]
      M1[Host directory hoặc volume]
      M2[Nội dung hiện có của mount]
    end
    M1 -->|Mount tại /app/config| V[View của container]
    I1 --> V
    I4 --> V
    M2 --> V
    I2 -. bị che .-> V
    I3 -. bị che .-> V
```

Mount target là ranh giới quyết định nội dung nào bị che. Mount vào `/app/config` che nội dung bên dưới `/app/config`, nhưng không che `/app/server`. Mount vào `/app` có phạm vi rộng hơn và có thể che toàn bộ `server`, `config` và `static` của image.

### 2. Dữ liệu bị che không bị xóa khỏi image

Mount tạo ra một góc nhìn filesystem mới tại mount point. Các file image layer vẫn tồn tại trong image; chúng chỉ không được phân giải qua đường dẫn đã bị mount phủ lên.

Giả sử image có `/usr/share/nginx/html/index.html`. Nếu mount thư mục host rỗng vào `/usr/share/nginx/html`, Nginx nhìn thấy thư mục host rỗng và có thể trả về lỗi 403/404 hoặc trang trống tùy cấu hình. Nếu bỏ mount, nội dung mặc định của image lại xuất hiện.

Điều này khác với xóa file bằng `rm` trong container:

- **Mount che khuất:** nội dung phía dưới vẫn thuộc image hoặc filesystem gốc; thay đổi mount có thể làm nội dung đó xuất hiện trở lại.
- **Xóa file trong writable layer:** thao tác tạo thay đổi trong filesystem container, có thể được biểu diễn bằng whiteout trong overlay filesystem; nội dung gốc của image bị che theo cơ chế layer.
- **Xóa file trên bind mount:** thao tác tác động trực tiếp lên file ở host, không chỉ lên writable layer của container.
- **Xóa file trong volume:** thao tác tác động lên dữ liệu volume và có thể tồn tại sau khi container bị xóa.

Vì vậy, trước khi kết luận file đã mất, cần xác định file nằm trong image layer, writable layer, bind mount hay volume.

### 3. Phân biệt bind mount, named volume và tmpfs khi che dữ liệu

Cả ba loại mount đều có thể che nội dung có sẵn ở mount target, nhưng nguồn dữ liệu và vòng đời khác nhau.

| Loại mount | Nguồn filesystem tại mount target | Hành vi với nội dung image bên dưới | Vòng đời dữ liệu |
|---|---|---|---|
| Bind mount | Một file/thư mục cụ thể trên host | Che nội dung image tại target; container thấy nội dung host | Dữ liệu nằm trên host và tồn tại độc lập với container |
| Named volume mới, rỗng | Thư mục volume do Docker quản lý | Docker mặc định có thể sao chép nội dung có sẵn tại target vào volume trước khi mount | Dữ liệu volume tồn tại sau khi xóa container |
| Named volume đã có dữ liệu | Nội dung volume hiện có | Nội dung volume phủ nội dung image tại target | Dữ liệu volume tồn tại theo vòng đời volume |
| Anonymous volume | Volume do Docker tạo tự động | Có hành vi khởi tạo từ image tương tự volume rỗng nếu không tắt copy | Tồn tại độc lập; việc dọn dẹp phụ thuộc cách quản lý |
| tmpfs | Filesystem tạm trong bộ nhớ host | Che nội dung image tại target khi mount | Nội dung mất khi mount/container kết thúc |

Điểm cần nhớ: bind mount và tmpfs trực tiếp thay thế góc nhìn tại target bằng filesystem được mount. Với Docker volume rỗng, Docker thường thực hiện copy-up nội dung có sẵn ở target vào volume trước khi sử dụng, trừ khi tắt hành vi này bằng `volume-nocopy`. Sau đó, volume là nguồn nội dung được nhìn thấy tại target.

### 4. Bind mount: thư mục host che thư mục image

Bind mount gắn một đường dẫn có thật trên host vào container. Nếu đường dẫn host rỗng, nó vẫn che nội dung image tại target bằng một thư mục rỗng.

Ví dụ:

```bash
mkdir -p /srv/app-config

docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/app/config \
  my-company/app:1.0
```

Nếu image có `/app/config/default.yml`, ứng dụng sẽ không nhìn thấy file đó vì `/srv/app-config` đang rỗng. Muốn ứng dụng dùng file cấu hình từ host, hãy đặt file cần thiết vào `/srv/app-config` trước khi khởi chạy.

Có thể dùng short syntax:

```bash
docker run --rm \
  -v /srv/app-config:/app/config \
  my-company/app:1.0
```

Trên Linux, đường dẫn nguồn bind mount thường phải tồn tại hoặc được tạo theo hành vi của cú pháp sử dụng. `--mount` thường báo lỗi nếu source path không tồn tại; `-v` có thể tạo thư mục nguồn rỗng trong một số trường hợp. Hành vi path trên Docker Desktop/Windows cũng phụ thuộc môi trường. Nên tạo và kiểm tra đường dẫn host trước khi chạy để tránh mount nhầm thư mục rỗng.

Bind mount thường phù hợp khi cần chia sẻ source code trong development, cung cấp file cấu hình do host quản lý hoặc lưu dữ liệu vào vị trí host đã định. Không nên bind mount một thư mục host rỗng lên thư mục ứng dụng chỉ để “thêm volume” nếu thư mục đó chứa artifact cần chạy trong image.

### 5. Named volume rỗng có thể được khởi tạo từ nội dung image

Docker volume có hành vi khởi tạo đặc biệt. Khi mount một volume rỗng vào một thư mục không rỗng trong image, Docker mặc định sao chép nội dung sẵn có tại đường dẫn image đó vào volume trước khi gắn volume. Cơ chế này thường được gọi là *copy-up* hoặc volume population.

Ví dụ image có dữ liệu mặc định:

```dockerfile
FROM nginx:alpine
COPY ./site/ /usr/share/nginx/html/
```

Tạo named volume và mount:

```bash
docker volume create site-data

docker run -d \
  --name web \
  --mount type=volume,src=site-data,dst=/usr/share/nginx/html \
  nginx:alpine
```

Nếu `site-data` mới và rỗng, Docker mặc định có thể khởi tạo volume từ nội dung `/usr/share/nginx/html` của image. Sau khi volume được khởi tạo, container nhìn thấy dữ liệu trong volume. Các lần chạy sau tiếp tục dùng dữ liệu volume hiện có; nội dung image mới ở cùng đường dẫn không tự động ghi đè volume.

Điều này khác với bind mount rỗng. Một bind mount trỏ tới thư mục host rỗng sẽ che nội dung image mà không tự động copy dữ liệu image vào host directory.

Có thể tắt copy-up cho volume bằng tùy chọn `volume-nocopy`:

```bash
docker run --rm \
  --mount type=volume,src=site-data,dst=/usr/share/nginx/html,volume-nocopy \
  nginx:alpine
```

Khi đó Docker không sao chép dữ liệu sẵn có của image vào volume rỗng; volume rỗng sẽ che nội dung tại mount target. Tùy chọn này hữu ích khi muốn volume bắt đầu rỗng hoặc ứng dụng tự khởi tạo dữ liệu, nhưng cần hiểu rằng nội dung mặc định trong image sẽ không được nhìn thấy qua mount point.

### 6. Named volume đã có dữ liệu che nội dung image mới

Giả sử image phiên bản 1 chứa `/app/data/default.json`, và một volume đã được tạo từ image đó. Sau này image phiên bản 2 cập nhật file mặc định. Khi chạy image mới với cùng volume, volume vẫn chứa nội dung cũ và tiếp tục che file mới ở cùng đường dẫn.

```bash
docker run -d \
  --name app-v1 \
  --mount type=volume,src=app-data,dst=/app/data \
  my-company/app:1.0
```

Sau khi cập nhật image:

```bash
docker rm -f app-v1

docker run -d \
  --name app-v2 \
  --mount type=volume,src=app-data,dst=/app/data \
  my-company/app:2.0
```

Nếu volume `app-data` đã chứa file từ lần chạy trước, ứng dụng phiên bản 2 vẫn thấy dữ liệu volume đó. Docker không tự hợp nhất file mới trong image vào volume đã có dữ liệu. Đây là lý do phổ biến khiến người vận hành cập nhật image nhưng không thấy file mặc định hoặc cấu hình mới xuất hiện.

Không nên xóa volume ngay để “lấy file mới” nếu volume chứa dữ liệu người dùng hoặc dữ liệu production. Hãy xác định dữ liệu nào là persistent, sao lưu và thực hiện migration/copy có kiểm soát.

### 7. tmpfs cũng che nội dung image tại mount target

Tmpfs mount tạo filesystem tạm trong bộ nhớ host và gắn vào container. Khi mount tmpfs lên thư mục có sẵn trong image, tiến trình thấy filesystem tmpfs thay cho nội dung phía dưới. Dữ liệu ghi vào tmpfs không được lưu trong writable layer hoặc volume bền vững theo cách thông thường và sẽ mất khi container/mount kết thúc.

Ví dụ:

```bash
docker run -d \
  --name app \
  --tmpfs /app/cache:rw,noexec,nosuid,size=64m \
  my-company/app:1.0
```

Nếu image đã có file tại `/app/cache`, chúng bị che trong khi tmpfs được mount. Đây thường là điều mong muốn với cache hoặc dữ liệu tạm, nhưng không phù hợp nếu ứng dụng cần đọc file mặc định đã đóng gói tại chính thư mục đó.

Có thể dùng `--mount` dạng tmpfs:

```bash
docker run -d \
  --mount type=tmpfs,dst=/run/app-cache,tmpfs-size=67108864,tmpfs-mode=1770 \
  my-company/app:1.0
```

Tmpfs thường phù hợp cho file tạm, socket hoặc dữ liệu nhạy cảm cần tránh ghi xuống filesystem bền vững, nhưng nội dung vẫn có thể được truy cập bởi tiến trình có quyền trong container và có thể bị ảnh hưởng bởi swap tùy cấu hình host. Không xem tmpfs là secret manager hoặc ranh giới bảo mật tuyệt đối.

### 8. Mount target càng rộng thì càng che nhiều dữ liệu

Mount vào một thư mục cha có thể che toàn bộ cây thư mục image phía dưới. Ví dụ:

```bash
# Mount vào thư mục config: chỉ che /app/config
docker run --rm \
  -v /srv/config:/app/config \
  my-company/app:1.0

# Mount vào /app: che server, config và static trong image
docker run --rm \
  -v /srv/app:/app \
  my-company/app:1.0
```

Nếu `/srv/app` chỉ chứa một file `config.yml`, việc mount lên `/app` có thể khiến `/app/server` hoặc `/app/static` của image biến mất khỏi góc nhìn container. Ứng dụng có thể báo không tìm thấy executable hoặc asset dù các file vẫn có trong image.

Nên mount vào thư mục con cụ thể nhất có thể, ví dụ `/app/config/production.yml` nếu chỉ cần thay một file cấu hình và cách mount file được kiểm soát. Khi mount file lên một file đã có trong image, file image đó cũng bị che bởi file được mount. Cần kiểm tra chính xác source và target, đặc biệt khi target là thư mục cha chứa executable.

### 9. Mount lồng nhau và phạm vi che khuất

Một container có thể có nhiều mount ở các đường dẫn lồng nhau. Mount ở đường dẫn con có thể nằm bên trong mount ở đường dẫn cha, tạo nhiều lớp filesystem view. Ví dụ mount một volume vào `/app` rồi mount tmpfs vào `/app/cache`:

```bash
docker run -d \
  --name app \
  --mount type=volume,src=app-root,dst=/app \
  --mount type=tmpfs,dst=/app/cache \
  my-company/app:1.0
```

Khi đó `/app` được cung cấp từ volume `app-root`; riêng `/app/cache` được tmpfs mount phủ lên. Nội dung `cache` trong volume vẫn nằm dưới mount tmpfs nhưng không được nhìn thấy qua đường dẫn đó. Khi tmpfs được tháo bỏ cùng container, nội dung trong volume có thể xuất hiện trở lại.

Thứ tự và tính hợp lệ của các mount được runtime kiểm tra. Khi cấu hình mount lồng nhau, cần xem `docker inspect` để xác nhận mount thực tế và tránh để một mount cha che mất target mà ứng dụng mong đợi.

### 10. Quan sát mount thực tế trong container

Có thể kiểm tra các mount Docker đã áp dụng:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  app
```

Trường `.Mounts` cho biết type, source, destination, read/write và thông tin liên quan. Đây là cách nhanh để xác định thư mục nào đang bị volume hoặc bind mount phủ lên.

Trong Linux container, có thể quan sát mount table:

```bash
docker exec app sh -c 'cat /proc/self/mountinfo'
```

Nếu image có `findmnt`, có thể dùng:

```bash
docker exec app findmnt /app/config
```

Image tối giản có thể không có shell hoặc tiện ích `findmnt`. Khi đó, dùng `docker inspect` từ host hoặc chạy một container chẩn đoán trong môi trường phù hợp. Không cần thêm công cụ debug vào image production chỉ để kiểm tra mount.

### 11. Cách chẩn đoán file “biến mất” sau khi thêm mount

Khi file vốn có trong image không còn nhìn thấy, hãy kiểm tra theo trình tự:

1. Xác định đường dẫn file trong image và mount target có trùng hoặc có quan hệ cha/con không.
2. Dùng `docker inspect` xem container có mount tại đường dẫn đó hay không.
3. Xác định mount type: bind, volume hay tmpfs.
4. Kiểm tra source path/volume có nội dung gì.
5. Xác định volume là mới/rỗng hay đã có dữ liệu từ lần chạy trước.
6. Nếu là volume rỗng, kiểm tra có copy-up từ image hay tùy chọn `volume-nocopy`.
7. Nếu là bind mount, kiểm tra host directory có bị tạo rỗng hoặc trỏ nhầm path không.
8. Nếu là tmpfs, xác định ứng dụng có đang kỳ vọng file image nằm trong mount target hay không.
9. Kiểm tra mount cha và mount con có che khuất lẫn nhau không.
10. Thử chạy cùng image không mount trong một container kiểm tra riêng để xác nhận file vẫn có trong image.

Ví dụ xác minh image không mount:

```bash
docker run --rm \
  --entrypoint sh \
  my-company/app:1.0 \
  -c 'ls -la /app/config'
```

Nếu file xuất hiện khi chạy không mount nhưng biến mất khi thêm bind mount, nguyên nhân nằm ở mount view. Nếu file không xuất hiện ngay cả khi không mount, cần kiểm tra nội dung image/tag hoặc đường dẫn build.

### 12. Phục hồi nội dung bị che mà không xóa dữ liệu

Không nên lập tức xóa volume hoặc thư mục host khi gặp lỗi file bị che. Một quy trình an toàn hơn:

1. Dừng thao tác ghi mới nếu có nguy cơ ứng dụng đang làm hỏng dữ liệu.
2. Ghi nhận tên container, image digest, mount source và mount destination.
3. Sao lưu volume hoặc bind source trước khi thay đổi.
4. Chạy một container kiểm tra từ cùng image nhưng không gắn mount để xem nội dung gốc.
5. Nếu cần file mặc định, copy chúng vào volume/host directory bằng một bước migration có kiểm soát.
6. Khởi chạy lại ứng dụng và xác minh quyền sở hữu, permission, nội dung và log.

Ví dụ sao lưu named volume bằng container tạm (giả sử image `busybox` có sẵn hoặc đã được pull):

```bash
docker run --rm \
  --mount type=volume,src=app-data,dst=/data,readonly \
  --mount type=bind,src=/srv/backup,dst=/backup \
  busybox \
  tar -czf /backup/app-data-backup.tgz -C /data .
```

Sau khi sao lưu, có thể tạo container tạm không mount để lấy file mặc định từ image:

```bash
docker create --name app-image-inspect my-company/app:1.0
docker cp app-image-inspect:/app/config/default.yml /srv/recovered/default.yml
docker rm app-image-inspect
```

`docker create` tạo container mà không cần khởi chạy tiến trình; `docker cp` có thể sao chép file từ filesystem container. Nếu container được tạo với các mount thì đường dẫn vẫn có thể bị che, vì vậy container tạm ở ví dụ không khai báo mount. Không ghi đè volume production trước khi so sánh và xác nhận file cần phục hồi.

### 13. Cập nhật nội dung mặc định trong volume qua phiên bản image

Khi image mới có file mặc định mới nhưng named volume đã tồn tại, Docker không tự merge dữ liệu mới vào volume. Ứng dụng hoặc quy trình deploy phải quản lý migration dữ liệu.

Một số chiến lược:

- **Giữ dữ liệu volume độc lập:** chỉ lưu dữ liệu người dùng hoặc cấu hình cần tồn tại; không mount volume lên thư mục chứa toàn bộ asset ứng dụng.
- **Mount vào thư mục con chuyên biệt:** ví dụ `/app/data` thay vì `/app`, để code và asset của image không bị che.
- **Migration có version:** khi schema hoặc file mặc định thay đổi, chạy migration idempotent có backup và log.
- **Init container/job:** sao chép hoặc chuẩn hóa dữ liệu từ image vào volume theo phiên bản, có kiểm tra file đã tồn tại.
- **Tách read-only defaults và writable state:** giữ cấu hình mặc định trong image ở một đường dẫn, mount dữ liệu override ở đường dẫn khác rồi để ứng dụng kết hợp.

Ví dụ bố trí thư mục:

```text
/app/
├── bin/                 # executable từ image
├── defaults/            # cấu hình mặc định read-only từ image
├── config/              # cấu hình được mount nếu cần
└── data/                # volume chứa dữ liệu bền vững
```

Thiết kế này giảm nguy cơ mount volume lên toàn bộ thư mục ứng dụng. Ứng dụng có thể đọc default từ `/app/defaults`, nhận override từ `/app/config` và ghi dữ liệu vào `/app/data`.

### 14. Mount read-only vẫn che nội dung image

Read-only chỉ điều khiển khả năng ghi vào filesystem được mount; nó không thay đổi nguyên tắc che khuất. Ví dụ:

```bash
docker run --rm \
  --mount type=bind,src=/srv/config,dst=/app/config,readonly \
  my-company/app:1.0
```

Container nhìn thấy nội dung `/srv/config` tại `/app/config`, nhưng không được ghi vào mount đó. File gốc của image tại `/app/config` vẫn bị che. `readonly` không làm Docker hợp nhất hai cây thư mục và cũng không khiến file image trở thành fallback nếu source rỗng.

Read-only mount phù hợp với cấu hình hoặc dữ liệu tham chiếu không cần thay đổi trong container. Nếu ứng dụng cần ghi file, hãy mount một thư mục riêng có quyền ghi thay vì mở rộng quyền ghi trên toàn bộ config hoặc application directory.

### 15. Docker Compose: bind mount và volume target

Compose khai báo mount trong trường `volumes` của service. Ví dụ bind mount:

```yaml
services:
  api:
    image: my-company/api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Nếu thư mục `./config` trên host rỗng, nó che các file có sẵn trong `/app/config` của image. Compose không tự sao chép file từ image vào bind source.

Ví dụ named volume:

```yaml
services:
  api:
    image: my-company/api:1.0
    volumes:
      - app-data:/app/data

volumes:
  app-data: {}
```

Nếu volume `app-data` mới và rỗng, Docker có thể khởi tạo nội dung từ `/app/data` của image theo hành vi volume copy-up mặc định. Nếu volume đã có dữ liệu, dữ liệu đó được nhìn thấy tại `/app/data` và che nội dung image ở target.

Với long syntax, có thể điều khiển copy-up bằng `volume.nocopy` nếu Compose implementation/version hỗ trợ:

```yaml
services:
  api:
    image: my-company/api:1.0
    volumes:
      - type: volume
        source: empty-data
        target: /app/data
        volume:
          nocopy: true

volumes:
  empty-data: {}
```

Kiểm tra Compose version và schema hỗ trợ `nocopy` trước khi dùng trong pipeline. Cấu hình không được hỗ trợ có thể bị từ chối hoặc không mang lại hành vi mong muốn.

### 16. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| File config trong image biến mất sau khi mount | Bind mount hoặc volume phủ lên thư mục chứa config | Kiểm tra `.Mounts`, mount target và source content |
| Web server trả trang trống sau khi bind mount | Host directory rỗng che static assets trong image | Copy assets vào host directory hoặc mount đúng thư mục con |
| Volume lần đầu có file mặc định nhưng lần sau không cập nhật | Volume đã được khởi tạo và giữ dữ liệu cũ | Dùng migration có version; không kỳ vọng copy-up chạy lại |
| Bind mount rỗng không nhận file từ image | Bind mount không tự copy-up | Chuẩn bị nội dung host hoặc dùng named volume nếu phù hợp |
| Ứng dụng không ghi được vào mount | Mount read-only hoặc permission/UID không phù hợp | Kiểm tra `RW`, owner, mode và user container |
| File biến mất sau khi container dừng | File được ghi vào tmpfs hoặc writable layer của container | Dùng volume/bind mount cho dữ liệu cần lưu bền vững |
| Executable không tìm thấy | Mount vào thư mục cha như `/app` che executable | Thu hẹp mount target hoặc đưa executable ra ngoài target |
| Không rõ source nào đang cung cấp file | Có nhiều mount lồng nhau | Xem `docker inspect .Mounts` và `/proc/self/mountinfo` |
| Xóa volume làm mất dữ liệu | Nhầm volume với nội dung image có thể tạo lại | Backup và xác minh trước mọi thao tác xóa volume |

### 17. Checklist trước khi mount vào thư mục có sẵn dữ liệu

- [ ] Xác định file/thư mục image có sẵn tại mount target.
- [ ] Chọn target hẹp nhất có thể, tránh mount lên thư mục gốc ứng dụng.
- [ ] Xác định mount type là bind, named volume, anonymous volume hay tmpfs.
- [ ] Kiểm tra source path có tồn tại và có nội dung phù hợp.
- [ ] Với named volume, xác định volume mới/rỗng hay đã có dữ liệu.
- [ ] Hiểu volume copy-up mặc định và tùy chọn `volume-nocopy`.
- [ ] Xác định dữ liệu cần tồn tại qua việc recreate container và chọn volume/bind phù hợp.
- [ ] Kiểm tra quyền đọc/ghi, UID/GID và chế độ read-only.
- [ ] Xem `docker inspect` để xác nhận mount thực tế.
- [ ] Sao lưu dữ liệu trước khi migration, thay source hoặc xóa volume.
- [ ] Kiểm thử image không mount và image có mount để so sánh góc nhìn filesystem.

Mount vào một đường dẫn đã có nội dung sẽ thay thế góc nhìn filesystem tại đường dẫn đó bằng nội dung của filesystem được mount. Dữ liệu gốc trong image vẫn còn nhưng bị che trong thời gian mount hoạt động. Bind mount rỗng và tmpfs không tự copy dữ liệu image; named volume mới/rỗng có thể được Docker khởi tạo từ nội dung image, còn volume đã có dữ liệu tiếp tục che nội dung image mới. Khi chọn mount target hẹp, hiểu rõ copy-up và sao lưu trước khi thay đổi, người vận hành có thể quản lý dữ liệu container mà không vô tình làm ứng dụng mất file cần thiết.
