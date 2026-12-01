# OCI Image Specification và cấu trúc trao đổi image

OCI Image Specification định nghĩa cách biểu diễn một image container: image gồm những đối tượng nào, các đối tượng tham chiếu lẫn nhau ra sao, cách mô tả hệ điều hành và kiến trúc đích, cũng như cách định danh nội dung bằng digest. Nhờ có cấu trúc chung, công cụ build, registry và runtime từ nhiều nhà cung cấp có thể trao đổi image theo cùng một định dạng.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, ta học cách image, layers và runtime đóng gói, cô lập ứng dụng; đồng thời thực hành phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. OCI là nền tảng quan trọng cho chuỗi công việc này: nó giúp xác định chính xác gói phần mềm được build và chuyển giao giữa các môi trường.

## 1. OCI chuẩn hóa những phần nào?

Open Container Initiative (OCI) duy trì một nhóm đặc tả liên quan đến container. Ba đặc tả thường gặp có phạm vi khác nhau:

| Đặc tả | Phạm vi | Câu hỏi được trả lời |
|---|---|---|
| OCI Image Specification | Cấu trúc và nội dung image | Image được biểu diễn bằng manifest, config và layer như thế nào? |
| OCI Distribution Specification | Trao đổi image và artifact qua registry | Client push, pull và truy xuất nội dung theo tag hoặc digest ra sao? |
| OCI Runtime Specification | Cấu hình và vòng đời thực thi container | Runtime nhận root filesystem và cấu hình tiến trình để tạo container như thế nào? |

Ba đặc tả liên kết với nhau trong quy trình triển khai nhưng không thay thế nhau. Image Specification mô tả định dạng nội dung. Distribution Specification mô tả giao thức phân phối nội dung đó qua registry. Runtime Specification mô tả cách khởi chạy môi trường thực thi sau khi image được lấy về và chuẩn bị.

Ví dụ, công cụ build tạo image tương thích OCI; registry lưu và phân phối các blob của image; runtime giải nén các layer thành root filesystem, thiết lập môi trường chạy và khởi chạy tiến trình. Một công cụ có thể hỗ trợ nhiều định dạng hoặc giao thức, vì vậy không nên đồng nhất OCI với một sản phẩm container cụ thể.

## 2. Image OCI là một đồ thị các đối tượng có định danh nội dung

Image OCI không nhất thiết là một file đơn chứa toàn bộ ứng dụng. Nó là một tập hợp các đối tượng liên kết với nhau bằng descriptor. Những đối tượng chính gồm:

- **Image index:** tùy chọn, thường dùng để nhóm nhiều image manifest theo nền tảng như Linux/amd64, Linux/arm64 hoặc Windows/amd64.
- **Image manifest:** mô tả một image cụ thể, trỏ đến cấu hình image và danh sách layer.
- **Image configuration:** chứa thông tin hệ điều hành, kiến trúc, cấu hình mặc định khi chạy và danh sách DiffID của root filesystem.
- **Filesystem layers:** các thay đổi filesystem được đóng gói dưới dạng archive và có thể được nén.
- **Descriptor:** mô tả cách truy xuất một đối tượng, gồm media type, digest và kích thước; tùy ngữ cảnh còn có thể có platform, annotation hoặc thông tin liên quan.

Các đối tượng được nối với nhau bằng digest. Vì digest được tính từ nội dung byte của đối tượng, một đối tượng có thể được nhận diện và kiểm tra tính toàn vẹn mà không cần phụ thuộc vào tên file hoặc vị trí lưu trữ. Đây là mô hình content-addressable storage.

### 2.1. Descriptor: liên kết đến nội dung

Descriptor là cấu trúc tham chiếu cơ bản trong Image Specification. Một descriptor thông thường có các trường:

| Trường | Ý nghĩa |
|---|---|
| **mediaType** | Loại nội dung và định dạng của đối tượng được tham chiếu |
| **digest** | Định danh nội dung, thường dùng thuật toán SHA-256 |
| **size** | Kích thước đối tượng tính bằng byte |
| **urls** | Các URL thay thế để tải nội dung, nếu được cung cấp |
| **annotations** | Metadata dạng key-value gắn với descriptor |
| **platform** | Hệ điều hành, kiến trúc và thông tin nền tảng; thường xuất hiện trong descriptor của index |
| **artifactType** | Gợi ý loại artifact trong các trường hợp có liên quan |

Ví dụ descriptor rút gọn:

~~~json
{
  "mediaType": "application/vnd.oci.image.config.v1+json",
  "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "size": 702
}
~~~

Digest trong ví dụ chỉ là giá trị minh họa, không trỏ đến một config blob thực tế. Trong image thật, digest phải khớp chính xác với byte của đối tượng được tải về; size cũng phải khớp số byte nhận được. Client có thể dùng cả hai thông tin để phát hiện nội dung bị thiếu hoặc bị thay đổi.

**mediaType** cũng quan trọng. Nó cho biết client phải diễn giải byte nhận được theo cấu trúc nào. Một JSON manifest, JSON config và một tar layer là những loại nội dung khác nhau dù tất cả đều được tham chiếu bằng descriptor.

### 2.2. Image manifest: mô tả một image cho một nền tảng

Image manifest là điểm nối trung tâm của một image cụ thể. Manifest thường có **schemaVersion**, **mediaType**, descriptor của config, danh sách descriptor của layers và có thể có annotations hoặc subject.

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "size": 702
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 2819201
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "size": 184320
    }
  ]
}
~~~

Các digest trong ví dụ là placeholder có hình thức minh họa, không phải nội dung có thể pull. Manifest cho biết:

- Config blob nào cung cấp metadata và cấu hình mặc định của image.
- Những layer nào hợp thành filesystem.
- Media type và kích thước của từng blob.

Danh sách **layers** được sắp theo thứ tự áp dụng từ lớp nền đến lớp trên cùng. Runtime hoặc công cụ giải nén dùng thứ tự này để dựng filesystem cuối cùng. Manifest không chứa trực tiếp toàn bộ byte của config hay layer; nó tham chiếu đến các blob bằng descriptor.

Trường **subject** có thể liên kết một manifest với một đối tượng khác, chẳng hạn image mà một artifact liên quan đang mô tả. **annotations** cung cấp metadata mở rộng. Các trường này hữu ích trong hệ sinh thái artifact, chữ ký hoặc SBOM, nhưng không nên hiểu rằng manifest tự chứa toàn bộ cơ chế xác minh danh tính hay chính sách tin cậy.

### 2.3. Image configuration: metadata và cấu hình chạy mặc định

Config blob là một tài liệu JSON mô tả đặc tính của image. Các trường thường gặp gồm:

- **created** và **author**: thời điểm tạo và thông tin tác giả nếu được cung cấp.
- **architecture**, **os**, **os.version**, **os.features** và **variant**: nền tảng mà image hướng đến.
- **config**: cấu hình mặc định như **User**, **Env**, **Entrypoint**, **Cmd**, **WorkingDir**, **ExposedPorts**, **Volumes**, **Labels** và **StopSignal**.
- **rootfs**: loại filesystem và danh sách **diff_ids** tương ứng với các layer đã giải nén.
- **history**: thông tin lịch sử build; một số mục lịch sử có thể không tạo thêm filesystem layer.

Config blob không phải file cấu hình của một container đang chạy. Nó mô tả mặc định được đóng gói trong image. Khi tạo container, người triển khai hoặc nền tảng có thể truyền biến môi trường, thay lệnh, gắn volume, chọn user hay áp dụng các tùy chọn runtime khác theo chính sách.

Ví dụ cấu hình mặc định rút gọn:

~~~json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "User": "10001",
    "WorkingDir": "/app",
    "Entrypoint": ["java", "-jar"],
    "Cmd": ["/app/service.jar"],
    "Env": ["APP_PROFILE=production"],
    "Labels": {
      "org.opencontainers.image.title": "orders-service"
    }
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
    ]
  }
}
~~~

Các giá trị digest trong ví dụ chỉ để minh họa mối liên hệ giữa config và layer. Số lượng DiffID trong **rootfs.diff_ids** tương ứng với số layer được mô tả trong manifest.

### 2.4. Filesystem layer và sự khác nhau giữa digest với DiffID

Layer là một tập hợp thay đổi filesystem, thường được biểu diễn bằng tar archive. Layer có thể ở dạng tar không nén hoặc được nén bằng một định dạng được media type cho phép, chẳng hạn gzip hoặc zstd.

Có hai loại digest cần phân biệt:

| Giá trị | Tính trên nội dung nào? | Nằm ở đâu? |
|---|---|---|
| Digest của layer descriptor | Byte của blob layer được lưu/truyền, bao gồm cả dữ liệu nén nếu layer nén | Manifest |
| DiffID | Byte của tar stream sau khi giải nén | Config, trong **rootfs.diff_ids** |

Vì digest của descriptor được tính trên blob truyền đi, còn DiffID được tính trên tar stream đã giải nén, hai giá trị có thể khác nhau dù chúng đại diện cho cùng một thay đổi filesystem. Nếu layer không nén, byte blob và tar stream có thể trùng nhau nên digest có thể bằng DiffID.

Sự phân biệt này hữu ích khi kiểm tra lỗi tải image. Một blob nén có thể tải thành công và có digest đúng nhưng vẫn cần được giải nén, kiểm tra DiffID và áp dụng theo đúng thứ tự. Client tương thích phải hiểu media type để giải mã layer phù hợp.

Layer cũng cần biểu diễn việc xóa file hoặc che nội dung ở lớp dưới. OCI dùng quy ước whiteout trong archive, ví dụ file dạng **.wh.ten-file** biểu thị xóa một đường dẫn ở lớp dưới; **.wh..wh..opq** biểu thị thư mục hiện tại trở thành opaque, không kế thừa các mục con từ lớp dưới theo quy tắc whiteout. Nhờ đó, layer chỉ cần mô tả thay đổi thay vì đóng gói lại toàn bộ filesystem sau mỗi bước.

## 3. Image index và image đa nền tảng

Một image index là tài liệu JSON trỏ đến một hoặc nhiều manifest. Mỗi descriptor trong danh sách **manifests** có thể mang thông tin platform như **os**, **architecture**, **variant** và các đặc tính liên quan.

Khi một tag đại diện cho image đa nền tảng, registry có thể trả về index thay vì một manifest đơn. Client đọc danh sách manifest, chọn descriptor phù hợp với host đích rồi tải manifest và các blob liên quan. Ví dụ cùng một tên image có thể chứa bản Linux/amd64 và Linux/arm64.

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:1111111111111111111111111111111111111111111111111111111111111111",
      "size": 920,
      "platform": {
        "architecture": "amd64",
        "os": "linux"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:2222222222222222222222222222222222222222222222222222222222222222",
      "size": 920,
      "platform": {
        "architecture": "arm64",
        "os": "linux",
        "variant": "v8"
      }
    }
  ]
}
~~~

Digest và size trong ví dụ là giá trị minh họa. Image index không nhất thiết chứa nhiều nền tảng; nó cũng có thể được dùng để nhóm các manifest theo cách khác mà định dạng cho phép. Nếu không tìm thấy manifest phù hợp với nền tảng đang chạy, client có thể báo lỗi hoặc cần người vận hành chỉ định nền tảng khác.

Không nên chỉ nhìn tag rồi kết luận mọi host sẽ chạy cùng một manifest. Với image đa nền tảng, tag có thể trỏ đến một index chung, còn manifest và layer thực tế được chọn phụ thuộc nền tảng đích. Khi cần truy vết triển khai, nên ghi nhận digest index và cả digest manifest nền tảng được chọn.

## 4. OCI Image Layout: cấu trúc lưu image trên filesystem

OCI Image Layout định nghĩa cách lưu một image hoặc image index trong một thư mục. Cấu trúc cơ bản gồm:

~~~text
orders-image/
├── oci-layout
├── index.json
└── blobs/
    └── sha256/
        ├── <digest-cua-index-hoac-manifest>
        ├── <digest-cua-config>
        ├── <digest-layer-1>
        └── <digest-layer-2>
~~~

- **oci-layout** là file JSON nhận diện layout và phiên bản layout.
- **index.json** là điểm vào của layout, chứa một image index và các descriptor liên quan.
- **blobs/<algorithm>/<encoded>** chứa byte của từng đối tượng được định danh bằng digest. Với thuật toán SHA-256, thư mục thường là **blobs/sha256/**.

Ví dụ nội dung file **oci-layout**:

~~~json
{
  "imageLayoutVersion": "1.0.0"
}
~~~

**index.json** có cấu trúc tương tự một image index. Nó có thể tham chiếu đến manifest, index hoặc đối tượng gốc phù hợp. Các blob được lưu theo digest nên có thể dùng chung khi nhiều descriptor tham chiếu cùng nội dung. Một OCI layout có thể được đóng gói thành archive để chuyển giữa máy hoặc lưu làm artifact build.

Cần phân biệt OCI Image Layout với một thư mục tùy ý chứa Dockerfile, file JAR và các file cấu hình. Layout là kho nội dung theo quy ước OCI, có điểm vào, descriptor và blob được tổ chức theo digest. Nó cũng khác định dạng archive riêng của một công cụ nếu archive đó không tuân theo OCI layout.

## 5. Trao đổi image qua registry

Image Specification định nghĩa nội dung được trao đổi; OCI Distribution Specification định nghĩa các thao tác trao đổi với registry. Registry thường lưu manifest/index và các blob, cho phép client tìm kiếm theo repository cùng tag hoặc digest.

Trong giao thức phân phối, client thường thực hiện các thao tác sau:

1. Truy cập endpoint registry và xử lý cơ chế xác thực nếu registry yêu cầu.
2. Yêu cầu manifest theo tag hoặc digest, đồng thời gửi danh sách media type mà client hỗ trợ.
3. Nếu nhận image index, chọn manifest phù hợp với hệ điều hành và kiến trúc đích.
4. Đọc descriptor của config và layers, sau đó tải từng blob theo digest.
5. Kiểm tra kích thước và digest của nội dung nhận được trước khi sử dụng.
6. Giải nén layer theo media type, xác minh DiffID khi áp dụng và dựng root filesystem theo đúng thứ tự.

Khi push, client thực hiện quy trình ngược lại: chuẩn bị manifest và blob, kiểm tra blob đã có trong repository hay chưa, tải lên những blob còn thiếu rồi publish manifest dưới tag hoặc digest. Cách tổ chức này cho phép nhiều image dùng chung layer mà không cần tải lên cùng một nội dung nhiều lần trong cùng phạm vi registry hỗ trợ.

### 5.1. Tag và digest trong registry

Tag là tên dễ đọc do registry quản lý, ví dụ **orders:2.3.0**. Tag có thể được cập nhật để trỏ đến manifest hoặc index khác. Digest là định danh theo nội dung của manifest hoặc index. Khi cần triển khai đúng nội dung đã kiểm thử, nên cố định bằng digest.

Một luồng pull khái quát qua Registry HTTP API V2 có thể gồm:

- Lấy manifest tại đường dẫn dạng **/v2/<repository>/manifests/<reference>**, trong đó reference là tag hoặc digest.
- Gửi header **Accept** phù hợp để registry chọn trả về OCI image manifest, OCI image index hoặc media type tương thích khác.
- Tải config và layer tại đường dẫn dạng **/v2/<repository>/blobs/<digest>**.

Khi push, client có thể kiểm tra blob bằng HEAD, khởi tạo upload, gửi dữ liệu theo một hoặc nhiều phần rồi hoàn tất upload với digest; cuối cùng PUT manifest theo tag hoặc digest. Chi tiết request, phản hồi, upload session và xác thực thuộc Distribution Specification. Không nên tự xây client registry bằng cách giả định mọi registry đều chấp nhận cùng một biến thể ngoài đặc tả.

### 5.2. Media type và khả năng tương thích

Media type giúp client và registry xác định loại tài liệu hoặc blob. Một số media type OCI thường gặp:

| Đối tượng | Media type |
|---|---|
| Image manifest | application/vnd.oci.image.manifest.v1+json |
| Image index | application/vnd.oci.image.index.v1+json |
| Image config | application/vnd.oci.image.config.v1+json |
| Layer tar không nén | application/vnd.oci.image.layer.v1.tar |
| Layer tar gzip | application/vnd.oci.image.layer.v1.tar+gzip |
| Layer tar zstd | application/vnd.oci.image.layer.v1.tar+zstd |

Một số hệ sinh thái còn hỗ trợ media type tương thích với định dạng Docker. Công cụ có thể chuyển đổi hoặc chọn media type dựa trên khả năng của registry và client. Khi di chuyển image giữa các hệ thống, hãy xác nhận cả manifest/index và loại layer mà công cụ đích hỗ trợ; việc hai bên cùng nói “hỗ trợ container image” chưa bảo đảm mọi media type, artifact hoặc tính năng mở rộng đều được hỗ trợ như nhau.

## 6. Theo dõi một image từ build đến runtime

Giả sử nhóm phát triển build dịch vụ **orders** cho cả Linux/amd64 và Linux/arm64. Quy trình khái quát như sau:

~~~mermaid
flowchart TD
    A[Build artifact ứng dụng] --> B[Tạo filesystem layers]
    B --> C[Tạo image config và manifest cho từng platform]
    C --> D[Tạo image index đa nền tảng]
    D --> E[Push index, manifest và blobs lên registry]
    E --> F[Host pull image theo tag hoặc digest]
    F --> G{Chọn manifest theo platform}
    G --> H[Tải config và layers]
    H --> I[Kiểm tra digest, size và DiffID]
    I --> J[Dựng root filesystem]
    J --> K[Runtime áp dụng cấu hình và khởi chạy container]
~~~

Trong ví dụ này, tag của dịch vụ có thể trỏ đến index. Host amd64 chọn manifest amd64; host arm64 chọn manifest arm64. Mỗi manifest tham chiếu config và layer tương ứng. Runtime sau đó dùng nội dung root filesystem cùng cấu hình triển khai để tạo container.

Đường đi này cho thấy vai trò riêng của từng lớp:

- Build tool tạo ra các đối tượng image.
- Image Specification quy định cách các đối tượng được biểu diễn và liên kết.
- Distribution Specification quy định cách registry và client trao đổi đối tượng.
- Runtime dùng filesystem và cấu hình để khởi chạy tiến trình trong môi trường được cô lập.

## 7. Quan sát và thao tác với image OCI

Có thể dùng các công cụ phổ biến để quan sát manifest và chuyển image giữa registry với OCI layout. Các lệnh dưới đây minh họa; cần thay registry, repository, tag và đường dẫn theo môi trường thực tế.

~~~bash
# Xem các manifest/platform mà một image tag đại diện
docker buildx imagetools inspect registry.example.com/team/orders:2.3.0

# Xem manifest hoặc index JSON thô
docker buildx imagetools inspect --raw registry.example.com/team/orders:2.3.0

# Dùng Skopeo đọc manifest thô từ registry
skopeo inspect --raw docker://registry.example.com/team/orders:2.3.0

# Sao chép image từ registry sang OCI Image Layout
skopeo copy docker://registry.example.com/team/orders:2.3.0 oci:/tmp/orders-layout:2.3.0
~~~

Kết quả inspect thô giúp nhận diện media type và cấu trúc manifest/index. Khi chuyển sang OCI layout, có thể kiểm tra thư mục đích có **oci-layout**, **index.json** và các blob theo digest. Công cụ hiển thị có thể trình bày dữ liệu theo cách riêng; khi điều tra tính tương thích, hãy xem cả media type và digest thay vì chỉ dựa vào tên image.

Một quy trình kiểm tra có ích trước khi phát hành:

1. Xác định tag và digest của index hoặc manifest sau khi push.
2. Kiểm tra danh sách platform được công bố và xác nhận có nền tảng đích.
3. Đọc manifest để kiểm tra config descriptor, layer descriptor, media type và size.
4. Đảm bảo client đích có thể tải và giải mã các loại layer.
5. Pull image bằng digest trong môi trường kiểm thử, xác nhận ứng dụng khởi chạy đúng.
6. Lưu digest và thông tin build cùng bản phát hành để phục vụ truy vết hoặc rollback.

## 8. Tính toàn vẹn, tính xác thực và chuỗi cung ứng

Digest giúp phát hiện byte nhận được không khớp với descriptor. Nó cung cấp tính toàn vẹn nội dung: nếu blob thay đổi, digest tính lại sẽ khác. Tuy nhiên, digest tự nó không chứng minh ai đã tạo image, image có an toàn hay được tổ chức tin cậy phê duyệt.

Tính xác thực và chính sách tin cậy cần các cơ chế bổ sung như chữ ký, danh tính người phát hành, xác minh provenance, SBOM và chính sách admission hoặc triển khai. Các thông tin này có thể được phân phối dưới dạng artifact liên quan và liên kết với image bằng cơ chế tương ứng trong hệ sinh thái OCI. Cần xác minh chữ ký và nguồn gốc theo chính sách của tổ chức; việc chỉ pull thành công hoặc digest khớp không thay thế bước đó.

Khi xử lý image trong CI/CD, nên:

- Pin image nền và image triển khai bằng digest ở những nơi cần tái lập chính xác.
- Giữ thông tin build, commit, phiên bản công cụ và dependency.
- Quét image và lưu kết quả theo digest cụ thể.
- Phát hành SBOM hoặc provenance gắn với đúng image digest.
- Bảo vệ thông tin xác thực registry và giới hạn quyền push/pull theo repository.
- Tránh đưa bí mật vào layer hoặc metadata image; cung cấp secret ở thời điểm chạy qua cơ chế quản lý phù hợp.

## 9. Những nhầm lẫn thường gặp

**“OCI Image Specification chính là giao thức registry.”** Image Specification mô tả cấu trúc nội dung. Distribution Specification mô tả cách trao đổi nội dung qua registry.

**“Một image luôn có đúng một manifest.”** Một image có thể được tham chiếu qua image index chứa nhiều manifest, thường để hỗ trợ nhiều nền tảng.

**“Tag là định danh bất biến.”** Tag là tên tham chiếu do registry quản lý và có thể được cập nhật. Digest mới là định danh theo nội dung.

**“Digest layer luôn bằng DiffID.”** Digest descriptor tính trên blob được lưu/truyền; DiffID tính trên tar stream sau giải nén. Với layer nén, hai giá trị thường khác nhau.

**“Config blob là cấu hình đầy đủ của container đang chạy.”** Config mô tả metadata và mặc định của image. Runtime còn nhận cấu hình triển khai như mount, network, giới hạn tài nguyên, biến môi trường ghi đè và các tùy chọn bảo mật.

**“Digest đúng đồng nghĩa image đáng tin cậy.”** Digest xác minh nội dung khớp định danh. Muốn xác minh nguồn phát hành và mức độ tin cậy cần chữ ký, provenance và chính sách kiểm soát riêng.

**“OCI tương thích có nghĩa mọi công cụ hỗ trợ mọi tính năng.”** Các công cụ có thể hỗ trợ những phiên bản, media type hoặc phần mở rộng khác nhau. Cần kiểm tra khả năng tương thích thực tế trong đường đi build, registry, copy và runtime.

## 10. Vận dụng vào quy trình triển khai

Khi thiết kế quy trình container hóa, hãy coi OCI image là một gói phát hành có cấu trúc và định danh rõ ràng. Build tool tạo manifest, config, layer và có thể tạo index đa nền tảng. Registry phân phối các đối tượng đó qua giao thức tương thích. Host đích chọn manifest phù hợp, tải và xác minh blob, dựng root filesystem rồi giao cho runtime khởi chạy container.

Một quy trình có thể truy vết cần ghi nhận tag dễ đọc, digest index hoặc manifest, digest manifest theo nền tảng đã chọn, thông tin commit/build, kết quả kiểm tra và cấu hình triển khai. Cách ghi nhận này giúp nhóm xác định chính xác nội dung nào đang chạy, phát hiện khác biệt giữa các môi trường và khôi phục một bản phát hành đã biết khi cần.

Khi hiểu cấu trúc OCI, người vận hành có thể chẩn đoán lỗi pull, lỗi platform, lỗi media type và lỗi kiểm tra digest có hệ thống hơn. Quan trọng hơn, nhóm có thể chuyển image giữa công cụ và registry khác nhau mà vẫn giữ được cách nhận diện nội dung nhất quán, tạo nền tảng cho triển khai container an toàn và lặp lại được.
