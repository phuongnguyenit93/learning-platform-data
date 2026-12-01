# Kiểm tra manifest hoặc image index trước khi phân phối nhiều nền tảng

Một image được phát hành cho nhiều kiến trúc CPU cần cung cấp đúng biến thể cho từng nền tảng đích. Máy Linux AMD64 cần manifest chứa binary và thư viện phù hợp với AMD64; máy Linux ARM64 cần manifest của ARM64. Nếu registry chỉ lưu một manifest đơn, hoặc image index trỏ đến biến thể sai, container có thể không khởi động dù lệnh build và push đã thành công.

Trước khi phân phối image đa nền tảng, cần kiểm tra cấu trúc manifest ở registry, xác nhận các platform descriptor, đối chiếu digest của từng manifest con và thử pull đúng biến thể. Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nội dung này nối kiến thức image, OCI, runtime và kiến trúc CPU với quy trình phát hành image có thể chạy nhất quán trên nhiều host.

## 1. Manifest và image index giải quyết hai bài toán khác nhau

Một image manifest mô tả nội dung của một image cụ thể. Nó tham chiếu đến config blob và danh sách layer. Một image index (còn được Docker gọi là manifest list) mô tả một tập manifest con, mỗi manifest thường dành cho một nền tảng như Linux AMD64 hoặc Linux ARM64.

| Thành phần | Chức năng | Phạm vi |
|---|---|---|
| Image manifest | Mô tả config và các layer tạo nên image | Một biến thể image cụ thể |
| Image index | Liệt kê các manifest con và metadata platform của chúng | Nhiều biến thể trong một tham chiếu |
| Config blob | Chứa cấu hình image như OS, architecture, entrypoint, environment và history | Một image manifest |
| Layer blob | Chứa dữ liệu filesystem theo lớp | Được manifest tham chiếu |

Ví dụ, tag `payments-api:2.4.0` có thể trỏ đến một image index gồm hai manifest:

~~~mermaid
flowchart TD
    T[payments-api:2.4.0] --> I[OCI image index]
    I --> A[Manifest linux/amd64]
    I --> B[Manifest linux/arm64]
    A --> AC[Config amd64]
    A --> AL[Layers amd64]
    B --> BC[Config arm64]
    B --> BL[Layers arm64]
~~~

Khi client pull tag đó, registry trả về index. Docker Engine chọn manifest con phù hợp với OS và architecture của host, sau đó tải config và layers được manifest con tham chiếu. Người dùng có thể dùng cùng tên image ở nhiều kiến trúc mà không phải tự chọn tag riêng cho từng CPU.

Nếu tag chỉ trỏ đến một image manifest đơn, không có index chứa các biến thể, client trên nền tảng khác có thể báo sai kiến trúc hoặc không chạy được binary trong image.

## 2. Các định dạng manifest thường gặp

Hai định dạng phổ biến trong phân phối container image là:

| Định dạng | Media type | Ý nghĩa |
|---|---|---|
| OCI image manifest | `application/vnd.oci.image.manifest.v1+json` | Mô tả config và layers của một image theo OCI |
| OCI image index | `application/vnd.oci.image.index.v1+json` | Tập descriptor tham chiếu đến manifest hoặc index khác |
| Docker image manifest schema 2 | `application/vnd.docker.distribution.manifest.v2+json` | Manifest image theo định dạng Docker schema 2 |
| Docker manifest list schema 2 | `application/vnd.docker.distribution.manifest.list.v2+json` | Danh sách manifest con theo định dạng Docker |

OCI và Docker schema 2 có cấu trúc tương tự về vai trò nhưng khác media type và một số chi tiết định dạng. Registry, proxy hoặc công cụ phân phối có thể hỗ trợ các định dạng khác nhau. Vì vậy, hãy kiểm tra media type thực tế được trả về từ registry đích.

Một image index hoặc manifest list thường có `schemaVersion: 2` và trường `manifests`. Mỗi phần tử trong mảng là một descriptor chứa thông tin như:

- `mediaType`: loại nội dung mà descriptor tham chiếu.
- `digest`: digest của manifest con hoặc đối tượng được tham chiếu.
- `size`: kích thước nội dung.
- `platform.os`: hệ điều hành, ví dụ `linux`.
- `platform.architecture`: kiến trúc, ví dụ `amd64`, `arm64`, `arm`.
- `platform.variant`: biến thể kiến trúc khi cần, ví dụ `v7` hoặc `v8`.
- Các thuộc tính platform khác như `os.version` hoặc `os.features` trong những trường hợp cụ thể.

Platform descriptor là metadata để client chọn biến thể. Nó phải khớp với nội dung thật của manifest và config tương ứng; khai báo `linux/arm64` không thể biến một binary AMD64 thành binary ARM64.

## 3. Khi nào cần image index?

Image index hữu ích khi cùng một phiên bản ứng dụng cần chạy trên nhiều nền tảng:

- Máy chủ Linux dùng AMD64.
- Máy chủ ARM64 hoặc máy tính ARM.
- Thiết bị ARM có biến thể CPU cụ thể như ARMv7.
- Một số trường hợp cần phân phối image cho Windows với phiên bản hệ điều hành tương ứng.

Ví dụ tag dùng chung:

~~~text
registry.example.com/team/payments-api:2.4.0
~~~

Tag có thể trỏ đến index gồm:

| OS | Architecture | Variant | Môi trường ví dụ |
|---|---|---|---|
| linux | amd64 | — | Máy chủ x86-64 |
| linux | arm64 | v8 hoặc không khai báo tùy descriptor | Máy chủ ARM 64-bit |
| linux | arm | v7 | Thiết bị ARM 32-bit tương thích |

Không phải mọi dự án cần phát hành tất cả kiến trúc. Chỉ thêm platform mà ứng dụng, runtime, native dependency và quy trình kiểm thử thực sự hỗ trợ. Danh sách platform được công bố là một cam kết phân phối; một biến thể không được kiểm thử có thể khiến người dùng gặp lỗi khi pull hoặc chạy.

## 4. Xác định platform mục tiêu trước khi build

Trước khi build, lập danh sách platform cần hỗ trợ. Có thể lấy thông tin từ hạ tầng triển khai, thiết bị người dùng, runner CI và yêu cầu sản phẩm.

Ví dụ danh sách:

~~~text
linux/amd64
linux/arm64
~~~

Kiểm tra builder hiện tại:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Lệnh inspect cho biết driver và các platform builder công bố hỗ trợ. Builder có thể sử dụng máy native, QEMU emulation hoặc các node build khác nhau. Việc builder liệt kê một platform không tự chứng minh artifact của ứng dụng tương thích; vẫn cần kiểm thử image được tạo ra.

Đối với binary native, xác nhận target architecture của compiler và các thư viện liên kết. Với ứng dụng Java hoặc Node.js, runtime có thể đa kiến trúc nhưng native extension vẫn phải được build đúng platform. Với Go, Rust hoặc C/C++, kiểm tra target triple, cgo, libc và shared library.

## 5. Build và push image đa nền tảng

Buildx có thể build nhiều platform và push kết quả lên registry:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --tag registry.example.com/team/payments-api:2.4.0 --push .
~~~

Với BuildKit, lệnh này build các biến thể được yêu cầu và xuất kết quả lên registry. Registry tag sau khi push cần trỏ đến image index hoặc Docker manifest list chứa các manifest con tương ứng.

Có thể lưu metadata của lần build để ghi nhận digest:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --tag registry.example.com/team/payments-api:2.4.0 --push --metadata-file build-metadata.json .
~~~

File metadata giúp pipeline ghi nhận digest đầu ra, nhưng việc build thành công vẫn chưa thay thế bước kiểm tra nội dung đã được registry lưu. Hãy kiểm tra tag sau push, vì registry hoặc công cụ trung gian có thể ảnh hưởng định dạng hoặc nội dung được phân phối.

Nếu build theo từng kiến trúc trên các runner native riêng, có thể push từng image theo tag tạm rồi tạo index kết hợp. Quy trình đó cần bảo đảm các manifest con được tham chiếu chính xác và tag phát hành cuối cùng trỏ đến index mong muốn. Không ghi đè tag phát hành bằng một manifest đơn sau khi đã tạo index.

## 6. Kiểm tra index từ registry bằng Buildx

Lệnh được khuyến nghị để xem thông tin image từ registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/payments-api:2.4.0
~~~

Kết quả thường hiển thị:

- Tên tham chiếu image.
- Media type của đối tượng gốc.
- Digest của index hoặc manifest.
- Danh sách manifest con.
- Digest, media type và platform của từng manifest.

Ví dụ rút gọn:

~~~text
Name:      registry.example.com/team/payments-api:2.4.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:INDEX_DIGEST

Manifests:
  Name: ...@sha256:AMD64_DIGEST
  Platform: linux/amd64

  Name: ...@sha256:ARM64_DIGEST
  Platform: linux/arm64
~~~

Tên và cách trình bày cụ thể có thể khác theo phiên bản Buildx. Hãy xác nhận media type, digest và platform thay vì chỉ nhìn thấy tag xuất hiện trong registry.

Nếu output chỉ hiển thị một platform, hãy kiểm tra xem tag đang trỏ đến manifest đơn hay index. Một tag tồn tại và pull được trên máy build chưa chứng minh nó hỗ trợ nhiều kiến trúc.

### 6.1. Đọc JSON thô của index

Để kiểm tra cấu trúc gốc, dùng tùy chọn `--raw`:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0
~~~

Nếu đối tượng là OCI index hoặc Docker manifest list, JSON sẽ có trường `manifests`. Có thể lưu output và dùng `jq` để xem platform descriptor:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq '{mediaType, schemaVersion, manifests: [.manifests[] | {mediaType, digest, size, platform}]}'
~~~

Nếu registry trả về manifest đơn, cấu trúc sẽ có `config` và `layers` thay vì danh sách platform. Đây là dấu hiệu cần kiểm tra lại tag hoặc quá trình publish.

### 6.2. Liệt kê platform và digest dạng bảng

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq -r '.manifests[] | [(.platform.os // "-"), (.platform.architecture // "-"), (.platform.variant // "-"), .digest, .mediaType] | @tsv'
~~~

Bảng này giúp phát hiện:

- Thiếu `linux/arm64` hoặc platform mục tiêu khác.
- Khai báo architecture không đúng.
- Variant bị thiếu hoặc không phù hợp với thiết bị đích.
- Hai descriptor trùng platform ngoài dự kiến.
- Media type không tương thích với registry hoặc runtime yêu cầu.

Một số index có thể chứa descriptor phục vụ attestation, chẳng hạn BuildKit provenance hoặc SBOM, với platform hiển thị là `unknown/unknown`. Đây không phải biến thể image chạy trực tiếp. Hãy xem annotation và media type của descriptor trước khi kết luận index có platform dư hoặc sai. Không loại bỏ attestation chỉ vì nó không phải runtime platform.

## 7. Kiểm tra platform descriptor có đầy đủ không

Đối chiếu từng platform với danh sách mục tiêu. Ví dụ kiểm tra index có đúng một descriptor `linux/amd64`:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "amd64")] | length == 1'
~~~

Kiểm tra `linux/arm64`:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api:2.4.0 | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "arm64")] | length == 1'
~~~

Nếu lệnh trả về `true`, điều đó chỉ xác nhận có đúng một descriptor khớp điều kiện. Nó chưa xác nhận manifest con tải được hoặc binary chạy đúng. Nếu lệnh trả về `false` hoặc exit code khác 0, kiểm tra output và descriptor thực tế.

Với ARM 32-bit, chỉ kiểm tra architecture là `arm` có thể chưa đủ; cần kiểm tra `variant`, chẳng hạn `v7`, và yêu cầu CPU/ABI của thiết bị. Với Windows container, cần xem cả `os.version` và yêu cầu tương thích kernel của host.

## 8. Kiểm tra từng manifest con

Sau khi lấy digest từ index, inspect trực tiếp manifest con:

~~~bash
docker buildx imagetools inspect registry.example.com/team/payments-api@sha256:AMD64_DIGEST
docker buildx imagetools inspect registry.example.com/team/payments-api@sha256:ARM64_DIGEST
~~~

Thay digest minh họa bằng giá trị thực trong index. Kiểm tra manifest con có:

- Media type phù hợp, ví dụ OCI image manifest hoặc Docker schema 2 image manifest.
- Config descriptor có digest và size hợp lệ.
- Danh sách layer có digest và size.
- Các layer được registry phân phối đầy đủ.

Để xem JSON thô của một manifest con:

~~~bash
docker buildx imagetools inspect --raw registry.example.com/team/payments-api@sha256:AMD64_DIGEST
~~~

Manifest đơn thường có các trường `config` và `layers`. Config descriptor trỏ đến config blob chứa OS và architecture của image. Cần xác nhận platform trong config phù hợp với platform được khai báo ở descriptor của index.

Manifest chỉ là metadata tham chiếu đến blob. Kiểm tra JSON không chứng minh tất cả blob đều tải được hoặc ứng dụng có thể khởi chạy. Bước pull và smoke test trên từng platform vẫn cần thiết.

## 9. Đối chiếu platform trong index với config của image

Index mô tả platform ở descriptor bên ngoài; config blob của manifest con cũng chứa thông tin OS và architecture. Hai nguồn cần nhất quán.

Với image đã pull cho một platform cụ thể:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/payments-api:2.4.0
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' registry.example.com/team/payments-api:2.4.0
~~~

Thử biến thể ARM64:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/payments-api:2.4.0
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' registry.example.com/team/payments-api:2.4.0
~~~

Hai lần pull trên cùng một máy có thể thay thế image local được tham chiếu bởi tag đó. Nếu cần lưu kết quả so sánh, ghi lại digest, image ID và platform sau mỗi lần pull trước khi thực hiện lần tiếp theo. Cách đáng tin cậy hơn là chạy kiểm tra trên runner/host riêng cho từng kiến trúc.

Nếu dùng image index đa nền tảng, Docker chọn manifest phù hợp với `--platform`. Nếu biến thể không tồn tại, pull có thể thất bại với thông báo không tìm thấy manifest phù hợp. Nếu descriptor khai báo sai platform, client có thể chọn biến thể không chạy được.

## 10. Kiểm tra media type và khả năng tương thích registry

Sau khi push, hãy kiểm tra media type mà registry thực sự trả về. Những điểm cần xác nhận:

- Tag phát hành trỏ đến OCI image index hoặc Docker manifest list nếu mục tiêu là multi-platform.
- Các descriptor trong index trỏ đến image manifest hợp lệ.
- Registry giữ được các digest con và blob được tham chiếu.
- Proxy, mirror hoặc công cụ promotion không chuyển index thành manifest đơn.
- Công cụ pull của môi trường đích hỗ trợ media type đang phát hành.

Một số hệ thống cũ hoặc proxy chỉ xử lý một số media type. Nếu registry chuyển đổi giữa Docker schema 2 và OCI, digest của đối tượng có thể thay đổi vì digest được tính từ nội dung bytes và media type thực tế. Vì vậy, hãy lấy digest sau khi publish tại registry đích thay vì giả định digest ở môi trường build luôn là digest cuối cùng.

Nếu phải chuyển image giữa hai registry, có thể dùng công cụ sao chép image hỗ trợ multi-platform và giữ nguyên manifest/index, ví dụ Skopeo hoặc quy trình copy tương ứng. Sau khi copy, inspect lại ở registry đích và so sánh digest/index cùng các manifest con. Không chỉ kiểm tra tag đã xuất hiện.

## 11. Kiểm thử pull trên từng nền tảng đích

Sau khi cấu trúc index đúng, kiểm tra khả năng phân phối thực tế. Trên runner hoặc host AMD64:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/payments-api:2.4.0
docker run --rm --platform linux/amd64 registry.example.com/team/payments-api:2.4.0 --version
~~~

Trên runner hoặc host ARM64:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/payments-api:2.4.0
docker run --rm --platform linux/arm64 registry.example.com/team/payments-api:2.4.0 --version
~~~

Thay `--version` bằng command kiểm tra thực tế của ứng dụng. Nếu ứng dụng không có command này, dùng health endpoint, smoke test hoặc lệnh khởi chạy trong môi trường test.

QEMU có thể hỗ trợ chạy binary khác kiến trúc trên một số builder/host, nhưng không thay thế hoàn toàn kiểm thử trên phần cứng thật. Các khác biệt về instruction set, hiệu năng, native library hoặc kernel có thể chỉ xuất hiện trên thiết bị đích.

Mỗi platform nên được kiểm tra tối thiểu:

1. Pull đúng tag hoặc digest.
2. Xác nhận OS/architecture/variant được chọn.
3. Tạo container và chạy entrypoint.
4. Xác nhận native dependency có thể được nạp.
5. Chạy smoke test và health check.
6. Dừng container và kiểm tra exit status/log.

## 12. Kiểm tra index trước khi promotion hoặc phát hành

Không promotion tag production chỉ vì build job báo thành công. Hãy đặt một bước kiểm tra registry giữa push và promotion.

Quy trình gợi ý:

1. Build các platform mục tiêu và push vào tag tạm hoặc tag theo commit.
2. Lấy digest index từ registry.
3. Inspect media type và danh sách descriptor.
4. Xác nhận mỗi platform mục tiêu có đúng manifest con.
5. Kiểm tra digest, config platform và layer descriptor của từng manifest con.
6. Pull và chạy smoke test trên runner tương ứng từng platform.
7. Kiểm tra provenance/SBOM/signature theo chính sách phát hành nếu pipeline có tạo các metadata này.
8. Promotion tag phát hành trỏ đến digest đã kiểm tra.
9. Lưu index digest, child manifest digest, platform và kết quả kiểm thử vào release record.

Digest giúp định danh nội dung bất biến, nhưng không tự chứng minh nguồn gốc đáng tin cậy. Nếu yêu cầu supply-chain security, cần xác minh chữ ký và attestation bằng công cụ/chính sách tương ứng. Kiểm tra manifest/index là một bước trong quy trình tin cậy, không thay thế xác minh provenance.

## 13. Lỗi thường gặp khi kiểm tra manifest hoặc image index

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `no matching manifest for linux/arm64` | Index không có descriptor ARM64 | Build và publish biến thể ARM64, sau đó inspect lại |
| Tag chỉ hiển thị một platform | Tag trỏ đến manifest đơn hoặc index thiếu biến thể | Kiểm tra media type và trường `manifests` bằng `--raw` |
| Descriptor ghi ARM64 nhưng container báo sai kiến trúc | Platform metadata không khớp binary/config thực tế | Pull child manifest, kiểm tra config và binary |
| Pull báo manifest unknown | Digest/tag không tồn tại hoặc registry không có đối tượng được tham chiếu | Kiểm tra digest, quyền truy cập và registry đích |
| Registry nhận tag nhưng runtime cũ không pull được | Media type hoặc schema không được client hỗ trợ | Kiểm tra phiên bản Engine và media type được registry trả về |
| Image AMD64 chạy nhưng ARM64 lỗi native library | Dependency hoặc binary chỉ được build cho AMD64 | Build native dependency theo từng target và test trên ARM64 |
| Có descriptor `unknown/unknown` | Có thể là attestation/provenance descriptor | Đọc annotation và media type; phân biệt với runtime image |
| Digest sau copy registry khác digest nguồn | Registry/tool chuyển đổi manifest hoặc nội dung index | Inspect lại index và manifest con ở registry đích |
| ARMv7 pull nhầm biến thể | Thiếu hoặc sai platform variant | Kiểm tra `architecture` và `variant` trong descriptor |

Không nên sửa descriptor thủ công để làm cho platform hiển thị đúng. Hãy build lại artifact đúng target hoặc sửa quy trình publish để index tham chiếu manifest con chính xác.

## 14. Ví dụ checklist kiểm tra bằng lệnh

Giả sử image vừa được push:

~~~bash
IMAGE=registry.example.com/team/payments-api:2.4.0
~~~

Xem tổng quan:

~~~bash
docker buildx imagetools inspect "$IMAGE"
~~~

Đọc media type và digest của đối tượng gốc:

~~~bash
docker buildx imagetools inspect --raw "$IMAGE" | jq '{mediaType, schemaVersion, manifestCount: (.manifests | length)}'
~~~

Liệt kê các platform descriptor:

~~~bash
docker buildx imagetools inspect --raw "$IMAGE" | jq -r '.manifests[] | [(.platform.os // "-"), (.platform.architecture // "-"), (.platform.variant // "-"), .digest] | @tsv'
~~~

Kiểm tra đủ AMD64 và ARM64:

~~~bash
docker buildx imagetools inspect --raw "$IMAGE" | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "amd64")] | length >= 1'
docker buildx imagetools inspect --raw "$IMAGE" | jq -e '[.manifests[] | select(.platform.os == "linux" and .platform.architecture == "arm64")] | length >= 1'
~~~

Pull thử từng platform:

~~~bash
docker pull --platform linux/amd64 "$IMAGE"
docker pull --platform linux/arm64 "$IMAGE"
~~~

Sau các bước trên, chạy smoke test trên host hoặc runner tương ứng. Lệnh kiểm tra descriptor không thay thế việc thực thi ứng dụng.

## 15. Lưu thông tin phát hành để truy vết

Release record cho image đa nền tảng nên ghi nhận:

- Repository và tag dùng để phát hành.
- Index digest hoặc manifest-list digest.
- Media type của index.
- Danh sách OS/architecture/variant.
- Digest và media type của từng manifest con.
- Image config digest và thông tin platform trong config.
- Build source revision và thông tin builder.
- Kết quả pull/smoke test cho từng platform.
- Provenance, SBOM và chữ ký nếu có.

Thông tin này giúp xác định host nào đã chọn manifest con nào, hỗ trợ điều tra khi chỉ một kiến trúc gặp lỗi và giúp promotion/rollback theo digest chính xác.

## 16. Ghi nhớ

- Image manifest mô tả config và layers của một biến thể image; image index hoặc Docker manifest list tập hợp các manifest con cho nhiều platform.
- Tag multi-platform nên trỏ đến index/list có descriptor cho từng OS, architecture và variant cần hỗ trợ.
- Dùng `docker buildx imagetools inspect` để xem registry và `--raw` để đọc JSON gốc.
- Kiểm tra media type, digest, size, platform descriptor, config và layer descriptor.
- Đối chiếu platform khai báo trong index với OS/architecture trong config và binary thật.
- Phân biệt runtime manifest với attestation descriptor như `unknown/unknown`.
- Kiểm tra lại sau khi copy hoặc promotion vì registry/proxy có thể chuyển đổi manifest.
- Pull và smoke test từng platform trên runner/host tương ứng; QEMU không thay thế hoàn toàn phần cứng thật.
- Lưu index digest và digest manifest con để truy vết chính xác biến thể đã được triển khai.

Kiểm tra manifest hoặc image index trước khi phát hành giúp xác nhận registry thực sự cung cấp đúng biến thể cho từng nền tảng, giảm lỗi sai kiến trúc và tạo bằng chứng rõ ràng cho quy trình phân phối image đa nền tảng.
