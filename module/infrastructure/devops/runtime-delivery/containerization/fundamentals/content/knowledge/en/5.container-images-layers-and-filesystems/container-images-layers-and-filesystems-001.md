# Image gồm cấu hình, manifest và các filesystem layer

Container image là tạo phẩm dùng để tạo ra container. Khi một image được phân phối qua registry, nó không phải là một tệp thực thi đơn lẻ: image được mô tả bằng manifest, manifest tham chiếu đến cấu hình và các filesystem layer, còn mỗi thành phần được định danh bằng digest và mô tả bằng descriptor. Khi runtime tạo container, nó kết hợp các layer của image thành một filesystem có thể đọc, sau đó thêm lớp ghi riêng cho container đang chạy.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu cấu trúc image giúp người học biết chính xác image chứa gì, vì sao một image có thể dùng chung layer với image khác, cách registry phân phối nội dung và vì sao dữ liệu ghi trong container có thể mất khi container bị xóa.

## 1. Image là một đồ thị nội dung bất biến

Một image thường được nhận diện qua repository và tag, chẳng hạn **orders-api:1.4.2**. Tag giúp con người chọn phiên bản thuận tiện, nhưng có thể được cập nhật để trỏ đến nội dung khác. Để định danh chính xác một image, hệ sinh thái OCI sử dụng digest được tính từ bytes của nội dung, thường theo SHA-256.

Về cấu trúc, một image nền tảng đơn giản có:

- **Manifest:** tài liệu mô tả image và liệt kê các thành phần cần thiết.
- **Config blob:** tài liệu JSON chứa thông tin cấu hình mặc định khi tạo container và metadata về root filesystem.
- **Layer blobs:** các gói filesystem biểu diễn những thay đổi của cây thư mục qua từng lớp.

Manifest không nhất thiết chứa trực tiếp bytes của config và layer. Nó chứa các descriptor trỏ đến nội dung đó bằng media type, digest và kích thước. Config cũng chứa danh sách các giá trị DiffID tương ứng với các layer ở dạng tar đã giải nén. Vì các tham chiếu dựa trên digest, image có thể được xem như một đồ thị nội dung liên kết với nhau.

Sơ đồ khái quát:

~~~text
Image reference
repository:tag hoặc repository@digest
              |
              v
        Image manifest
          /        \
         v          v
   Config blob   Layer descriptors
                    |
              +-----+-----+
              |     |     |
              v     v     v
           Layer 1 Layer 2 Layer 3
              |
       Filesystem changes
~~~

Với image đa nền tảng, reference có thể trỏ đến một **image index** thay vì manifest nền tảng đơn. Index chứa các descriptor của nhiều manifest con, ví dụ Linux/amd64 và Linux/arm64. Client chọn manifest phù hợp với nền tảng đích, sau đó tải config và layer mà manifest đó tham chiếu.

## 2. Manifest mô tả image như thế nào?

Manifest là tài liệu JSON kết nối config và các layer thành một image hoàn chỉnh. Một OCI image manifest thường có các trường chính:

| Trường | Vai trò |
|---|---|
| **schemaVersion** | Phiên bản cấu trúc manifest |
| **mediaType** | Loại tài liệu manifest |
| **config** | Descriptor của config blob |
| **layers** | Danh sách descriptor của các filesystem layer |
| **annotations** | Metadata bổ sung dạng key/value nếu có |

Ví dụ rút gọn về một OCI image manifest:

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:111111...",
    "size": 702
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:222222...",
      "size": 2810041
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:333333...",
      "size": 154832
    }
  ]
}
~~~

Các digest trong ví dụ chỉ là giá trị minh họa. Trong manifest thật, digest phải khớp với bytes của từng blob và kích thước phải khớp với số bytes được mô tả.

Manifest giữ thứ tự layer. Thứ tự này có ý nghĩa vì filesystem cuối cùng được tạo bằng cách áp dụng lần lượt các thay đổi. Nếu layer sau thêm, thay thế hoặc xóa một đường dẫn, kết quả filesystem sẽ khác so với chỉ giải nén riêng từng layer.

Trường **config** trỏ đến config blob; **layers** trỏ đến các blob filesystem. Descriptor cho phép client biết trước nội dung nào cần tải, media type nào cần giải mã và kích thước dự kiến là bao nhiêu. Registry có thể lưu blob dùng chung giữa nhiều manifest, nhờ đó không phải truyền lại cùng một layer nhiều lần.

## 3. Config blob chứa những thông tin nào?

Config blob là tài liệu JSON chứa metadata và các mặc định mà container runtime hoặc công cụ tạo container sử dụng. Một OCI image config thường có các phần:

- **architecture** và **os:** kiến trúc CPU và hệ điều hành mà image được xây dựng cho.
- **created:** thời điểm tạo image nếu có.
- **author:** thông tin tác giả nếu được cung cấp.
- **config:** cấu hình mặc định cho tiến trình và môi trường chạy.
- **rootfs:** loại filesystem và danh sách DiffID của các layer đã giải nén.
- **history:** lịch sử các bước tạo image, có thể có cả mục không tạo filesystem layer.

Một phần config minh họa:

~~~json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "User": "10001",
    "WorkingDir": "/app",
    "Entrypoint": ["java", "-jar"],
    "Cmd": ["/app/service.jar"],
    "Env": ["APP_MODE=production"],
    "ExposedPorts": {
      "8080/tcp": {}
    },
    "Labels": {
      "org.opencontainers.image.title": "orders-api"
    }
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:aaaaaa...",
      "sha256:bbbbbb..."
    ]
  }
}
~~~

Các giá trị trong ví dụ chỉ minh họa cách biểu diễn. Một số trường có thể không xuất hiện nếu image không khai báo.

Những trường trong phần config thường được dùng như sau:

| Trường | Ý nghĩa khi tạo container |
|---|---|
| **User** | Người dùng hoặc UID/GID mặc định để chạy tiến trình |
| **WorkingDir** | Thư mục làm việc của tiến trình |
| **Entrypoint** | Chương trình hoặc lệnh chính cần khởi chạy |
| **Cmd** | Lệnh hoặc tham số mặc định được kết hợp với Entrypoint theo quy tắc của engine |
| **Env** | Các biến môi trường mặc định |
| **ExposedPorts** | Metadata khai báo cổng mà ứng dụng dự kiến sử dụng |
| **Volumes** | Metadata khai báo các đường dẫn dự kiến là mount point |
| **Labels** | Metadata dạng key/value để công cụ và người vận hành nhận diện image |

Config mô tả mặc định của image. Khi tạo container, người dùng có thể ghi đè một số giá trị bằng tùy chọn của CLI hoặc cấu hình của nền tảng. Ví dụ, tùy chọn user có thể thay đổi người dùng chạy tiến trình, tùy chọn environment có thể bổ sung biến môi trường và tùy chọn command có thể thay lệnh mặc định.

Khai báo **ExposedPorts** không tự publish cổng ra host. Việc publish cần được cấu hình khi tạo container hoặc ở nền tảng điều phối. Tương tự, metadata **Volumes** không chứa dữ liệu người dùng; mount thực tế và vị trí lưu trữ được quyết định khi chạy.

## 4. Root filesystem và các layer

Filesystem của image là kết quả khi áp dụng tuần tự các thay đổi từ các layer. Mỗi layer thường được lưu như một archive chứa các tệp, thư mục, metadata và thông tin xóa theo quy ước của định dạng layer.

Ví dụ, một Dockerfile có thể tạo image qua các bước:

~~~dockerfile
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y ca-certificates
WORKDIR /app
COPY service.jar /app/service.jar
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Có thể hình dung các thay đổi filesystem như sau:

| Bước | Thay đổi chính | Kết quả trong image |
|---|---|---|
| Image nền | Cung cấp các thư mục và tệp hệ thống | Layer nền |
| Cài gói | Thêm binary, thư viện và metadata của package | Layer chứa thay đổi do lệnh cài đặt |
| WORKDIR | Thiết lập metadata thư mục làm việc | Thường không tạo filesystem layer riêng |
| COPY | Thêm service.jar vào /app | Layer chứa ứng dụng |
| ENTRYPOINT | Thiết lập lệnh mặc định | Metadata cấu hình image, không phải filesystem layer |

Không phải mọi chỉ thị trong Dockerfile đều tạo một filesystem layer. Các chỉ thị làm thay đổi filesystem như RUN, COPY và ADD thường tạo layer hoặc thay đổi filesystem snapshot. Các chỉ thị cấu hình như WORKDIR, ENV, USER, EXPOSE, ENTRYPOINT và CMD thường cập nhật metadata/config. Công cụ build hiện đại có thể tối ưu cách biểu diễn và cache, nhưng ranh giới quan trọng vẫn là thay đổi filesystem so với metadata cấu hình.

Layer image thường được xem là bất biến sau khi build. Khi tạo image mới từ image nền, các layer cũ có thể được tham chiếu lại, còn layer mới chỉ mô tả phần thay đổi. Đây là lý do image có thể chia sẻ nội dung nền giữa nhiều phiên bản.

## 5. Cách layer biểu diễn việc thêm, thay thế và xóa tệp

Layer không phải là bản sao đầy đủ của toàn bộ filesystem ở mỗi bước. Một layer chỉ cần chứa những thay đổi mà nó đóng góp vào filesystem kết quả. Khi áp dụng layer theo thứ tự, runtime hoặc snapshotter dựng được cây thư mục cuối cùng.

Ba trường hợp thường gặp:

1. **Thêm tệp:** layer mới chứa đường dẫn và nội dung tệp mới.
2. **Thay thế tệp:** layer mới chứa phiên bản mới của đường dẫn; khi ghép filesystem, phiên bản mới che khuất nội dung cũ.
3. **Xóa tệp:** layer mới cần biểu diễn việc xóa để nội dung ở layer thấp hơn không còn xuất hiện trong filesystem kết quả.

Với các layer tar theo quy ước OCI, việc xóa có thể được biểu diễn bằng **whiteout file**. Whiteout là mục đặc biệt chỉ thị rằng một đường dẫn ở layer thấp hơn phải bị ẩn hoặc xóa khi các layer được ghép lại. Đây không phải là một tệp ứng dụng thông thường xuất hiện trong filesystem cuối cùng.

Ví dụ khái niệm:

~~~text
Layer nền:
  /app/config.yml
  /app/old.log

Layer tiếp theo:
  /app/config.yml        (phiên bản mới)
  /app/.wh.old.log       (whiteout xóa old.log)

Filesystem sau khi ghép:
  /app/config.yml        (phiên bản mới)
~~~

OCI có quy tắc whiteout cho việc xóa tệp và xóa thư mục. Khi giải nén hoặc tạo layer, công cụ cần tuân theo quy ước này để các implementation khác nhau dựng ra cùng một filesystem kết quả.

## 6. DiffID và digest của layer khác nhau như thế nào?

Một điểm quan trọng khi đọc metadata image là sự khác nhau giữa digest của blob layer và **DiffID**:

- **Digest trong manifest:** định danh bytes của blob được phân phối, thường là archive tar đã nén. Nếu cùng một layer được nén theo cách khác, bytes nén có thể khác và digest cũng khác.
- **DiffID trong config:** định danh nội dung tar của layer sau khi giải nén. DiffID phản ánh filesystem changes ở dạng không nén.

Ví dụ:

~~~text
Manifest descriptor:
  mediaType: application/vnd.oci.image.layer.v1.tar+gzip
  digest: sha256:<digest-of-compressed-blob>
  size: <compressed-size>

Image config rootfs:
  diff_ids:
    - sha256:<digest-of-uncompressed-tar>
~~~

Hai digest này có thể khác nhau vì chúng được tính trên các bytes khác nhau. Khi tải layer, client xác minh digest của blob theo descriptor trong manifest. Khi xử lý nội dung giải nén, công cụ có thể xác minh DiffID tương ứng với tar không nén. Không được so sánh digest của archive nén với DiffID rồi kết luận layer sai.

Sự phân biệt này cũng giải thích vì sao thay đổi thuật toán hoặc mức nén có thể làm digest blob thay đổi dù filesystem changes sau giải nén vẫn giống nhau.

## 7. Image index và image đa nền tảng

Một image có thể hỗ trợ nhiều kiến trúc CPU và hệ điều hành. Thay vì gộp tất cả filesystem vào một manifest, OCI dùng image index để liệt kê các manifest nền tảng.

Ví dụ rút gọn:

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:amd64...",
      "size": 1200,
      "platform": {
        "os": "linux",
        "architecture": "amd64"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:arm64...",
      "size": 1200,
      "platform": {
        "os": "linux",
        "architecture": "arm64"
      }
    }
  ]
}
~~~

Khi client pull image theo tag hoặc digest của index, nó chọn descriptor phù hợp với nền tảng chạy. Sau đó client lấy manifest con, config và các layer của nền tảng đó. Nếu index không có descriptor tương thích, engine có thể báo lỗi không tìm thấy manifest phù hợp.

Vì vậy, cùng một tag có thể dẫn đến các manifest và layer khác nhau trên máy amd64 và arm64. Để kiểm tra hoặc phát hành image đa nền tảng, cần xác nhận index có đủ nền tảng mục tiêu và các manifest con đều có nội dung hợp lệ.

## 8. Layer được ghép thành filesystem khi chạy như thế nào?

Container runtime cần cung cấp cho tiến trình một filesystem nhìn như một cây thư mục thống nhất. Trên Linux, một cách triển khai phổ biến là dùng filesystem dạng union như OverlayFS hoặc snapshotter tương đương.

Với OverlayFS, có thể hình dung các thành phần:

- **Lower layers:** các layer image chỉ đọc, xếp theo thứ tự.
- **Upper layer:** lớp ghi dành cho container.
- **Work directory:** thư mục hỗ trợ các thao tác nội bộ của OverlayFS.
- **Merged view:** cây thư mục hợp nhất mà tiến trình container nhìn thấy.

Sơ đồ:

~~~text
              Tiến trình trong container
                         |
                         v
                 Merged filesystem
                         |
              +----------+----------+
              |                     |
              v                     v
         Upper layer           Lower layers
         (read/write)          (image, read-only)
              |                     |
              +----------+----------+
                         |
                    Work directory
~~~

Khi tiến trình đọc tệp, filesystem hợp nhất tìm nội dung ở lớp trên trước rồi đến các lớp dưới theo quy tắc của driver. Khi tiến trình ghi vào một tệp vốn nằm trong lower layer, OverlayFS có thể thực hiện **copy-up**: sao chép tệp lên upper layer rồi áp dụng thay đổi ở đó. Layer gốc của image vẫn không bị sửa.

Khi xóa một đường dẫn thuộc lower layer, upper layer có thể tạo whiteout để che đường dẫn đó trong merged view. Khi tạo thư mục hoặc tệp mới, nội dung mới được ghi vào upper layer.

Các container được tạo từ cùng một image có thể dùng chung các lower layer chỉ đọc nhưng có upper layer riêng. Vì vậy, thay đổi filesystem của container này không tự xuất hiện trong container khác.

Không phải mọi container engine hoặc hệ điều hành đều sử dụng OverlayFS. Windows container và các runtime khác có thể dùng cơ chế lưu trữ khác. Ý tưởng chung vẫn là image cung cấp các lớp nội dung dùng chung, còn mỗi container có trạng thái ghi riêng theo cách triển khai của engine.

## 9. Writable layer, volume và dữ liệu bền vững

Writable layer thuộc về vòng đời của container. Khi container bị xóa, các thay đổi chỉ tồn tại trong lớp ghi đó thường bị loại bỏ. Tạo container mới từ cùng image sẽ nhận lại filesystem ban đầu của image, không tự khôi phục các thay đổi đã ghi trong container cũ.

Ví dụ:

~~~bash
docker run --name demo alpine:3.20 sh -c "echo hello > /tmp/message.txt"
docker rm demo
docker run --rm alpine:3.20 cat /tmp/message.txt
~~~

Trong ví dụ, tệp được ghi vào writable layer của container đầu tiên. Sau khi container bị xóa, container thứ hai được tạo từ image mới nên không có tệp đó. Lệnh cuối có thể báo không tìm thấy tệp.

Nếu dữ liệu cần tồn tại sau khi container bị xóa hoặc thay thế, hãy đặt dữ liệu trên volume hoặc bind mount:

~~~bash
docker volume create app-data
docker run --rm -v app-data:/data alpine:3.20 sh -c "echo hello > /data/message.txt"
docker run --rm -v app-data:/data alpine:3.20 cat /data/message.txt
~~~

Ở đây, tệp nằm trong volume có vòng đời độc lập với container. Volume cần được sao lưu, phân quyền và quản lý dung lượng theo yêu cầu ứng dụng. Bind mount phù hợp khi cần gắn một đường dẫn cụ thể từ host, nhưng cần chú ý quyền truy cập và sự khác biệt filesystem giữa host với container.

Không nên dùng writable layer làm nơi lưu database, upload của người dùng hoặc dữ liệu cần giữ lâu dài. Ngoài nguy cơ mất dữ liệu khi xóa container, các thao tác ghi nhiều có thể làm tăng chi phí copy-up và khiến việc quản lý trạng thái khó dự đoán.

## 10. Layer cache và ảnh hưởng đến quá trình build

Build engine có thể tái sử dụng layer hoặc cache record nếu đầu vào của một bước build không thay đổi. Cache giúp giảm thời gian build và hạn chế truyền tải các layer đã có. Tuy nhiên, thay đổi ở một bước có thể làm mất khả năng tái sử dụng cache của bước đó và các bước phụ thuộc phía sau.

Ví dụ Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY dependencies/ /app/dependencies/
COPY service.jar /app/service.jar
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Nếu dependency thay đổi ít nhưng file ứng dụng thay đổi thường xuyên, việc đặt các bước dependency trước bước copy ứng dụng có thể giúp cache được tái sử dụng. Nếu copy toàn bộ source code trước khi cài dependency, một thay đổi nhỏ trong source có thể làm mất cache của bước cài dependency.

Các nguyên tắc hữu ích:

- Đặt các bước ít thay đổi trước các bước thay đổi thường xuyên.
- Tách dependency khỏi mã ứng dụng khi quy trình build cho phép.
- Dùng base image có phiên bản rõ ràng và cập nhật có kiểm soát.
- Không đưa tệp tạm, secret hoặc nội dung không cần thiết vào build context.
- Sử dụng .dockerignore để loại bỏ thư mục và tệp không cần gửi cho build engine.
- Đo thời gian build và kích thước image để biết thay đổi có cải thiện thực tế hay không.

Cache là tối ưu hóa của công cụ build; không nên nhầm cache với bằng chứng rằng image đã được kiểm thử hoặc an toàn. Image vẫn cần kiểm tra dependency, lỗ hổng, cấu hình và nguồn gốc trước khi phát hành.

## 11. Quan sát cấu trúc image bằng công cụ

Docker CLI cung cấp một số lệnh để xem image và metadata:

~~~bash
docker pull alpine:3.20
docker image inspect alpine:3.20
docker image history alpine:3.20
docker image ls --digests
~~~

- **docker image inspect** hiển thị ID, kiến trúc, hệ điều hành, cấu hình mặc định, tag và digest liên quan.
- **docker image history** hiển thị lịch sử các bước tạo image theo thông tin mà image lưu giữ. Một số mục có thể không tạo filesystem layer.
- **docker image ls --digests** hiển thị digest mà engine ghi nhận cho image trong kho cục bộ.

Với các công cụ OCI, có thể xuất hoặc kiểm tra manifest, config và layer để quan sát cấu trúc trực tiếp. Khi dùng **skopeo inspect** hoặc **crane manifest**, cần nhớ kết quả có thể phản ánh manifest được registry trả về cho nền tảng hoặc reference đang yêu cầu.

Ví dụ dùng Skopeo để xem metadata từ registry:

~~~bash
skopeo inspect docker://docker.io/library/alpine:3.20
~~~

Để xem raw manifest:

~~~bash
skopeo inspect --raw docker://docker.io/library/alpine:3.20
~~~

Các công cụ và phiên bản khác nhau có thể trình bày metadata theo định dạng khác nhau. Khi cần đối chiếu chính xác, hãy lưu digest của manifest và kiểm tra descriptor cùng config blob được tham chiếu.

## 12. Những lỗi thường gặp khi đọc hoặc tạo image

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Image lớn bất thường | Đưa build tool, cache package hoặc tệp tạm vào image | Xem history, layer size và build context |
| Thay đổi một tệp làm build lại nhiều bước | Thứ tự chỉ thị khiến cache bị vô hiệu hóa | Tách dependency và mã ứng dụng, xem lại cache key |
| Container không chạy đúng lệnh | Entrypoint, Cmd, User hoặc WorkingDir không như dự kiến | Kiểm tra config bằng inspect |
| Image không chạy trên máy đích | Thiếu manifest cho kiến trúc hoặc hệ điều hành đích | Kiểm tra image index và platform |
| Tệp đã xóa vẫn làm image tăng kích thước | Tệp được thêm ở layer trước rồi mới xóa ở layer sau | Tránh đưa tệp không cần thiết vào layer đầu; dùng multi-stage build |
| Dữ liệu biến mất sau khi thay container | Dữ liệu chỉ nằm trong writable layer | Dùng volume hoặc bind mount |
| Digest khác sau khi build lại | Bytes manifest, config hoặc layer thay đổi | So sánh input, timestamp, dependency, compression và build process |
| Image pull được nhưng runtime báo lỗi | Metadata hoặc binary không phù hợp với môi trường chạy | Kiểm tra config, architecture, library và log tiến trình |

Một lưu ý khi tối ưu image: xóa tệp trong một layer sau khi chúng đã được ghi ở layer trước không nhất thiết làm giảm tổng kích thước image, vì bytes của layer trước vẫn tồn tại. Nếu cần giảm kích thước, hãy tránh đưa tệp không cần thiết vào layer được lưu hoặc sử dụng multi-stage build để chỉ sao chép tạo phẩm cuối cùng sang image runtime.

## 13. Checklist đọc và đánh giá một image

Khi tiếp nhận một image để triển khai, hãy xác nhận:

- Repository, tag và digest xác định đúng image cần dùng.
- Manifest có media type hợp lệ và tham chiếu đến config cùng các layer cần thiết.
- Image index có manifest cho các nền tảng mục tiêu nếu là image đa nền tảng.
- Descriptor có digest và kích thước phù hợp với nội dung blob.
- Config khai báo đúng OS, architecture, User, WorkingDir, Entrypoint, Cmd và Env.
- Rootfs DiffID khớp với nội dung layer sau giải nén theo quy ước.
- Layer không chứa secret, dữ liệu người dùng hoặc tệp build không cần thiết.
- Các thao tác thêm, thay thế và xóa tệp tạo ra filesystem cuối cùng như dự kiến.
- Dữ liệu cần bền vững được mount qua volume hoặc storage phù hợp.
- Image có thể được truy vết, quét và cập nhật theo quy trình phát hành.

## Kết luận

Container image là tập hợp nội dung được liên kết bằng manifest và descriptor. Manifest tham chiếu đến config blob cùng các filesystem layer; config mô tả nền tảng, rootfs và mặc định khi tạo container. Các layer ghi lại thay đổi của filesystem, có thể thêm, thay thế hoặc xóa đường dẫn bằng quy ước whiteout. Khi chạy, runtime ghép các layer chỉ đọc với writable layer riêng của container. Hiểu sự khác nhau giữa manifest digest, blob digest, DiffID, config và writable layer giúp nhóm phát triển xây dựng image nhỏ gọn, phân phối chính xác và quản lý dữ liệu container đúng vòng đời.
