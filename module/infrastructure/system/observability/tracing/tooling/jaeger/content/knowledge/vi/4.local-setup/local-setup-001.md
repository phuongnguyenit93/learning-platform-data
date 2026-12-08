# Chọn bản phát hành và cố định phiên bản chương trình hoặc container image

Khi cài Jaeger để học tập, thử nghiệm hoặc triển khai, cần chọn đúng bản phát hành và ghi rõ phiên bản của binary hoặc container image. Việc chạy cùng một phiên bản giúp kết quả thử nghiệm có thể lặp lại, cấu hình được kiểm tra trên đúng phần mềm dự kiến và quá trình nâng cấp hoặc quay lui có thể kiểm soát.

Jaeger v2 được phát hành dưới dạng một binary hoặc một container image. Binary đó có thể chạy theo các vai trò như all-in-one, collector, query hoặc ingester tùy cấu hình. Vì vậy, chọn đúng artifact Jaeger v2 là bước đầu tiên; vai trò cụ thể sẽ được xác định khi cấu hình và khởi chạy chương trình.

## Xác định dòng phát hành cần sử dụng

Trước khi tải chương trình, hãy kiểm tra trang Download và GitHub Releases chính thức của Jaeger. Hai nơi này cho biết phiên bản mới nhất, hệ điều hành và kiến trúc được hỗ trợ, các file binary, container image và ghi chú thay đổi.

Tại ngày **08-12-2026**, trang Download của Jaeger công bố **2.23.0** là bản phát hành mới nhất. Đây là ví dụ phiên bản được dùng trong các lệnh của bài này; khi thực hành ở thời điểm khác, hãy kiểm tra lại trang phát hành để xác nhận bản stable mới nhất và các ghi chú tương ứng. Jaeger v1 đã hết vòng đời hỗ trợ từ ngày **31-12-2025**, do đó môi trường mới nên bắt đầu với dòng Jaeger v2.

Nguồn chính thức:

- Trang tải xuống: https://www.jaegertracing.io/download/
- Các bản phát hành: https://github.com/jaegertracing/jaeger/releases
- Tài liệu Jaeger v2: https://www.jaegertracing.io/docs/2.23/

### Đọc số phiên bản

Jaeger dùng số phiên bản có dạng **MAJOR.MINOR.PATCH**, ví dụ **2.23.0**:

| Thành phần | Ý nghĩa khi chọn phiên bản |
| --- | --- |
| **MAJOR** – 2 | Dòng kiến trúc chính. Jaeger v2 được xây dựng trên OpenTelemetry Collector và có thay đổi lớn so với v1. |
| **MINOR** – 23 | Bản phát hành bổ sung tính năng, điều chỉnh hành vi và có thể có thay đổi cần đọc trong release notes. |
| **PATCH** – 0 | Bản sửa lỗi trong dòng minor tương ứng. Vẫn cần đọc ghi chú phát hành trước khi cập nhật. |

Không nên chỉ nhìn số lớn nhất rồi cập nhật ngay. Hãy chọn phiên bản thỏa mãn đồng thời các điều kiện:

1. Là bản phát hành chính thức, không phải snapshot từ nhánh phát triển.
2. Hỗ trợ hệ điều hành và kiến trúc CPU của máy hoặc node chạy Jaeger.
3. Tương thích với cấu hình Jaeger, backend lưu trữ và các thành phần liên quan đang sử dụng.
4. Có ghi chú phát hành rõ ràng, đặc biệt là mục breaking changes, deprecations, storage schema và yêu cầu nâng cấp.
5. Đã được thử trong môi trường tương ứng trước khi đưa vào môi trường dùng chung hoặc production.

Với một bài thực hành mới, có thể bắt đầu bằng bản stable mới nhất để sử dụng tài liệu và ví dụ hiện hành. Với hệ thống đã vận hành, hãy chọn bản đã qua kiểm thử của tổ chức và lập kế hoạch nâng cấp riêng; không tự động thay đổi phiên bản chỉ vì có tag mới.

### Phân biệt bản stable, snapshot và debug

Trang Download phân biệt các image phát hành chính thức với các biến thể phục vụ phát triển:

| Loại | Mục đích | Cách sử dụng |
| --- | --- | --- |
| Bản release có số phiên bản, ví dụ **2.23.0** | Bản phát hành chính thức | Dùng cho học tập, kiểm thử và triển khai sau khi kiểm tra release notes. |
| **latest** | Tag trỏ đến bản mới nhất theo registry tại thời điểm pull | Chỉ tiện cho thử nhanh; không dùng làm định danh phiên bản cố định. |
| **snapshot** | Image được tạo từ đầu nhánh main theo từng commit | Dùng để thử tính năng chưa phát hành hoặc tái hiện lỗi trên bản phát triển. |
| **debug** | Image bổ sung công cụ debugger như Delve | Dùng khi cần gỡ lỗi; không chọn làm image chạy production thông thường. |
| **debug-snapshot** | Snapshot có debugger | Chỉ dùng cho hoạt động phát triển và điều tra. |

Tag **latest** không ghi lại chính xác bản phát hành mà một lần triển khai đã sử dụng. Hai máy pull cùng tag ở hai thời điểm khác nhau có thể nhận các image khác nhau. Snapshot có thể thay đổi liên tục và chưa có cam kết ổn định như bản release. Vì thế, file cấu hình và hướng dẫn cài đặt nên ghi số phiên bản cụ thể.

## Chọn binary hay container image

Jaeger v2 cung cấp cả binary độc lập và container image. Hai cách này chạy cùng một sản phẩm nhưng phù hợp với cách quản lý môi trường khác nhau.

| Tiêu chí | Binary | Container image |
| --- | --- | --- |
| Cách phân phối | Archive theo hệ điều hành và kiến trúc CPU | Image theo registry và kiến trúc nền tảng |
| Cách chạy | Trực tiếp trên host hoặc trong môi trường quản lý tiến trình | Docker, Podman, Docker Compose hoặc Kubernetes |
| Cấu hình | Truyền file YAML qua tham số dòng lệnh | Mount file YAML vào container rồi truyền đường dẫn bằng tham số |
| Quản lý phụ thuộc | Phụ thuộc thư viện và môi trường của host ở mức cần thiết | Đóng gói runtime và thư viện trong image |
| Cố định nội dung | Ghi phiên bản archive và kiểm tra checksum/chữ ký | Ghi version tag và tốt hơn nữa là image digest |
| Phù hợp | Thử nghiệm trên máy cá nhân, cài như dịch vụ hệ điều hành hoặc môi trường không dùng container | Môi trường đồng nhất, CI/CD, Compose và Kubernetes |

Chọn một hình thức phù hợp với cách vận hành của môi trường. Nếu tổ chức triển khai bằng container, hãy dùng image chính thức để tránh tự đóng gói binary theo cách khác nhau giữa các máy. Nếu chạy trực tiếp trên máy cá nhân, chọn archive đúng OS/CPU và xác minh tính toàn vẹn trước khi giải nén.

## Chọn đúng binary theo hệ điều hành và kiến trúc CPU

Trang GitHub Releases cung cấp các archive cho macOS, Linux và Windows. Tên file thể hiện phiên bản, hệ điều hành và kiến trúc, ví dụ:

~~~text
jaeger-2.23.0-linux-amd64.tar.gz
jaeger-2.23.0-linux-arm64.tar.gz
jaeger-2.23.0-darwin-arm64.tar.gz
jaeger-2.23.0-windows-amd64.zip
~~~

Tên file trên minh họa cách đọc artifact; hãy chọn đúng file đang được liệt kê trong release mà bạn tải. Không lấy archive Linux để chạy trực tiếp trên Windows hoặc nhầm archive amd64 với arm64.

Có thể kiểm tra kiến trúc máy:

~~~bash
uname -s
uname -m
~~~

Một số giá trị phổ biến:

| Kết quả hệ điều hành | Kết quả kiến trúc | Artifact thường tương ứng |
| --- | --- | --- |
| Linux | **x86_64** | **linux-amd64** |
| Linux | **aarch64** | **linux-arm64** |
| Darwin | **x86_64** | **darwin-amd64** |
| Darwin | **arm64** | **darwin-arm64** |
| Windows | **AMD64** | **windows-amd64** |

Trên Windows PowerShell, có thể xem kiến trúc tiến trình bằng:

~~~powershell
$env:PROCESSOR_ARCHITECTURE
~~~

Nếu chạy trên máy ảo, container hoặc node Kubernetes, cần xác định kiến trúc của môi trường thực thi thực tế. Máy phát triển có thể là arm64 trong khi node triển khai là amd64. Với image đa kiến trúc, container runtime có thể chọn manifest phù hợp theo node; với binary, bạn phải tải đúng archive cho nền tảng đích.

## Xác minh binary trước khi sử dụng

Tải archive và file checksum cùng release từ trang GitHub Releases chính thức. Jaeger công bố file checksum có hậu tố **.sha256sum.txt** cho các archive theo nền tảng. Hãy tính SHA-256 của file vừa tải rồi so sánh với giá trị trong file checksum.

Trên Linux:

~~~bash
sha256sum jaeger-2.23.0-linux-amd64.tar.gz
~~~

Trên macOS:

~~~bash
shasum -a 256 jaeger-2.23.0-darwin-arm64.tar.gz
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\jaeger-2.23.0-windows-amd64.zip -Algorithm SHA256
~~~

Giá trị tính được phải khớp hoàn toàn với checksum tương ứng trên trang release. Nếu khác nhau, không giải nén hoặc chạy file đó; tải lại artifact và kiểm tra nguồn tải.

Jaeger cũng công bố chữ ký mật mã cho các archive. Khi quy trình bảo mật yêu cầu xác minh nguồn phát hành, tải file chữ ký **.asc** tương ứng và xác minh bằng GPG với public key ký artifact được công bố trên trang Download chính thức:

~~~bash
gpg --verify jaeger-2.23.0-linux-amd64.tar.gz.asc jaeger-2.23.0-linux-amd64.tar.gz
~~~

Thông báo chữ ký hợp lệ chỉ có ý nghĩa khi public key đã được lấy và xác minh từ nguồn tin cậy. Checksum giúp phát hiện file bị thay đổi hoặc hỏng trong quá trình tải; chữ ký giúp xác minh archive được ký bởi khóa phát hành của dự án. Không tự chép checksum từ một trang không rõ nguồn rồi xem đó là bằng chứng xác thực.

Sau khi giải nén, chạy lệnh kiểm tra phiên bản:

~~~bash
./jaeger --version
~~~

Kết quả cần thể hiện phiên bản đã chọn, ví dụ **jaeger version v2.23.0**. Nếu binary được cài vào PATH, có thể gọi **jaeger --version**. Lệnh này xác nhận chương trình thực tế đang chạy; tên archive một mình không chứng minh file bên trong chưa bị thay thế.

## Chọn và cố định container image

Jaeger v2 cung cấp image chính thức tên **jaeger** trong tổ chức Jaeger. Registry được tài liệu Getting Started sử dụng là:

~~~text
cr.jaegertracing.io/jaegertracing/jaeger
~~~

Trang Download cũng liên kết các image của dự án trên Docker Hub và Quay.io. Dù chọn registry nào, cần dùng đúng image Jaeger v2 và tag phiên bản cụ thể. Ví dụ với bản 2.23.0:

~~~bash
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker run --rm cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --version
~~~

Kết quả phải cho thấy **v2.23.0**. Đây là bước kiểm tra image trước khi gắn vào Compose hoặc manifest Kubernetes.

### Version tag và digest khác nhau như thế nào

Version tag giúp con người đọc và nhận biết phiên bản:

~~~text
cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Tag cho biết ý định sử dụng bản 2.23.0, nhưng tag trong registry là tên tham chiếu và có thể bị di chuyển nếu nhà phát hành hoặc người có quyền thay đổi nó. Digest SHA-256 xác định nội dung manifest của image. Khi cần cố định chính xác image đã kiểm thử, hãy pin bằng digest:

~~~text
cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
~~~

Không tự điền một digest ví dụ hoặc sao chép digest của phiên bản khác. Lấy digest thực tế từ registry sau khi chọn đúng tag:

~~~bash
docker buildx imagetools inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Lệnh này hiển thị manifest và digest của image. Ghi lại digest tương ứng với manifest đa kiến trúc nếu triển khai trên nhiều loại node. Sau đó, dùng chính digest đó trong cấu hình triển khai. Nếu chỉ có một nền tảng, vẫn nên lưu digest của image thực tế đã kiểm thử.

Tag phiên bản giúp đọc cấu hình và release notes; digest giúp bảo đảm các lần triển khai sử dụng cùng nội dung. Trong hồ sơ phát hành, nên lưu cả hai cùng registry, kiến trúc, thời điểm pull và kết quả kiểm tra.

### Cố định image trong Docker Compose

Trong file Compose, ghi tag cụ thể:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
~~~

Khi đã lấy digest và muốn cố định nội dung, thay giá trị **image** bằng tham chiếu digest:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
~~~

Giữ tag phiên bản trong tài liệu triển khai, chú thích hoặc metadata quản lý release để người vận hành biết digest này tương ứng với bản Jaeger nào. Không dùng biến môi trường mặc định thành **latest** trong file Compose dùng chung.

### Cố định image trong Kubernetes

Trong Pod hoặc Deployment, có thể dùng tag cụ thể:

~~~yaml
spec:
  containers:
    - name: jaeger
      image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
      ports:
        - name: query
          containerPort: 16686
        - name: otlp-grpc
          containerPort: 4317
        - name: otlp-http
          containerPort: 4318
~~~

Với môi trường cần triển khai lặp lại chính xác, thay tag bằng digest đã xác minh:

~~~yaml
spec:
  containers:
    - name: jaeger
      image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
~~~

Nếu cluster có cả node amd64 và arm64, hãy kiểm tra image manifest có đủ platform cần thiết. Digest của manifest đa kiến trúc cho phép runtime chọn image con tương ứng với node. Nếu dùng digest của một manifest đơn kiến trúc, Pod có thể không khởi chạy trên node có kiến trúc khác.

Không đặt **imagePullPolicy: Always** để thay thế việc pin phiên bản. Chính sách pull điều khiển thời điểm kubelet kiểm tra registry; nó không làm tag trở nên bất biến. Một tham chiếu digest vẫn xác định cùng nội dung dù node phải tải image lại.

## Cố định phiên bản trong quy trình phát triển

Phiên bản nên được khai báo tại một nơi có thể kiểm soát và review. Nếu dùng biến môi trường trong Compose hoặc script, gán một số phiên bản cụ thể:

~~~bash
JAEGER_VERSION=2.23.0
docker pull cr.jaegertracing.io/jaegertracing/jaeger:$JAEGER_VERSION
~~~

Không đặt giá trị mặc định là **latest** trong file mẫu dùng chung. Với image digest, lưu biến riêng chứa digest đã xác minh và tạo image reference từ giá trị đó trong pipeline triển khai. Tránh để mỗi môi trường tự pull tag mới nhất vào thời điểm khởi động.

Một hồ sơ phiên bản có thể gồm:

| Trường | Ví dụ cần lưu |
| --- | --- |
| Sản phẩm | Jaeger |
| Dòng chính | v2 |
| Phiên bản release | 2.23.0 |
| Hình thức | Binary hoặc container image |
| Nền tảng | Linux amd64, Linux arm64, Windows amd64, v.v. |
| Nguồn tải | Jaeger Download hoặc GitHub Releases |
| Image registry | cr.jaegertracing.io, Docker Hub hoặc Quay.io |
| Image tag | 2.23.0 |
| Image digest | SHA-256 manifest đã kiểm tra |
| Kiểm tra toàn vẹn | SHA-256 hoặc chữ ký GPG đối với binary |
| Cấu hình đi kèm | Commit hoặc phiên bản của file YAML Jaeger |
| Kết quả kiểm thử | Lệnh version, khởi động, OTLP ingest và truy vấn UI |

Việc lưu file cấu hình cùng thông tin phiên bản đặc biệt quan trọng với Jaeger v2 vì binary sử dụng cấu hình YAML theo OpenTelemetry Collector. Một bản phát hành mới có thể thay đổi thành phần, feature gate hoặc tùy chọn cấu hình. Ghi lại cấu hình đã chạy cùng phiên bản giúp xác định lỗi do thay đổi chương trình hay do thay đổi cấu hình.

## Kiểm tra tương thích trước khi nâng cấp

Trước khi chuyển từ phiên bản đang dùng sang phiên bản mới, hãy đọc release notes của tất cả phiên bản liên quan, đặc biệt là các mục:

- **Breaking changes**: thay đổi có thể làm cấu hình, API hoặc hành vi hiện tại không còn hoạt động.
- **Deprecations**: tùy chọn đã bị đánh dấu ngừng dùng và thời điểm có thể bị loại bỏ.
- **Storage changes**: thay đổi schema hoặc thao tác cần thực hiện trước/sau nâng cấp.
- **OpenTelemetry Collector components**: receiver, processor, exporter, connector hoặc extension được thêm, bỏ hay đổi hành vi.
- **Security fixes**: bản sửa lỗi bảo mật cần ưu tiên triển khai.

Jaeger cố gắng duy trì khả năng tương thích cấu hình qua các bản phát hành, nhưng điều đó không có nghĩa mọi cấu hình cũ đều bất biến. Release notes là căn cứ để quyết định có cần sửa YAML, kiểm thử lại pipeline hoặc thực hiện bước chuẩn bị storage hay không.

Với kiến trúc tách riêng các vai trò, Jaeger collector và query là stateless; trạng thái trace nằm trong backend lưu trữ. Khi release có breaking change giữa các thành phần, tài liệu triển khai khuyến nghị nâng cấp theo hướng từ cuối pipeline về đầu: **query trước, ingester tiếp theo nếu có Kafka, rồi collector**. Cách này giúp thành phần nhận dữ liệu đã chạy phiên bản mới trước thành phần gửi dữ liệu đến nó. Nếu release có thay đổi schema storage, phải làm theo hướng dẫn riêng trong release notes trước khi nâng cấp các tiến trình.

Đối với all-in-one local dùng memory storage, dữ liệu trace tạm thời sẽ mất khi tiến trình dừng. Với backend bền vững, cần có kế hoạch backup, tương thích schema và rollback riêng; quay lại image cũ không tự động đảo ngược thay đổi schema đã áp dụng.

## Quy trình chọn và khóa phiên bản đề xuất

Thực hiện theo thứ tự sau khi chuẩn bị một môi trường local:

1. Mở trang Download và GitHub Releases của Jaeger; xác định bản v2 stable mới nhất hoặc bản đã được tổ chức phê duyệt.
2. Đọc release notes, kiểm tra breaking changes, deprecations và yêu cầu storage/configuration.
3. Chọn binary theo OS/CPU hoặc image chính thức theo registry và platform.
4. Với binary, tải checksum và chữ ký tương ứng; xác minh trước khi giải nén hoặc chạy.
5. Với image, pull version tag cụ thể, kiểm tra phiên bản bên trong và lấy digest của manifest.
6. Ghi version, digest hoặc checksum, nền tảng, registry và cấu hình đi kèm vào hồ sơ triển khai.
7. Chạy smoke test trong môi trường local: khởi động Jaeger, xác nhận tiến trình báo đúng phiên bản, gửi một trace OTLP và kiểm tra trace xuất hiện trong Jaeger UI.
8. Chỉ sau khi kiểm thử đạt yêu cầu mới cập nhật tham chiếu phiên bản trong cấu hình dùng chung hoặc pipeline triển khai.

Khi cần quay lui, khôi phục chính xác tag/digest hoặc archive đã lưu trong hồ sơ trước đó. Không dùng lại **latest** để rollback vì tag đó có thể đã trỏ sang bản phát hành khác.

## Những lỗi thường gặp khi chọn phiên bản

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng **latest** trong Compose hoặc Kubernetes | Mỗi lần pull có thể nhận một bản khác nhau | Chọn tag cụ thể và lưu digest. |
| Dùng image Jaeger v1 như **jaeger-collector** hoặc **jaeger-query** cho hướng dẫn v2 | Triển khai sai dòng sản phẩm và cách cấu hình | Chọn image Jaeger v2 **jaeger** theo trang Download. |
| Chọn sai kiến trúc CPU | Binary không chạy hoặc image không khởi động trên node | Kiểm tra OS/architecture trước khi tải; kiểm tra manifest image đa kiến trúc. |
| Dùng snapshot cho môi trường ổn định | Có thể gặp thay đổi chưa phát hành và khó tái hiện | Dùng bản release có số phiên bản. |
| Chỉ ghi tag, không ghi digest | Không chứng minh được image cụ thể đã chạy | Lưu digest cùng tag và registry. |
| Bỏ qua checksum/chữ ký binary | Không phát hiện archive hỏng hoặc không đúng nguồn | Xác minh checksum và chữ ký theo hướng dẫn chính thức. |
| Nâng cấp mà không đọc release notes | Cấu hình hoặc storage có thể không tương thích | Kiểm tra breaking changes và kế hoạch nâng cấp trước khi thay phiên bản. |
| Quay lui binary nhưng giữ schema storage đã thay đổi | Phiên bản cũ có thể không đọc được dữ liệu mới | Kiểm tra yêu cầu schema và chuẩn bị backup/rollback trước khi nâng cấp. |

## Tài liệu tham khảo

- [Jaeger – Download và artifact checksums](https://www.jaegertracing.io/download/)
- [Jaeger – GitHub Releases](https://github.com/jaegertracing/jaeger/releases)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 – Deployment và upgrades](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger – Version compatibility guarantees](https://github.com/jaegertracing/jaeger#version-compatibility-guarantees)
