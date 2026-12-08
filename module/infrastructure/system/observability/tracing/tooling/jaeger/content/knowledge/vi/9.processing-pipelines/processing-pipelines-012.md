# Đánh giá thành phần có sẵn và xây dựng bản phân phối tùy chỉnh bằng OCB

Jaeger v2 được xây dựng trên nền tảng OpenTelemetry Collector. Binary Jaeger là một bản phân phối đã chọn sẵn các receiver, processor, exporter, connector và extension cần thiết cho truy vết phân tán. Khi triển khai, không phải hệ thống nào cũng cần toàn bộ component đi kèm. Có môi trường cần thêm receiver từ OpenTelemetry Collector Contrib, processor phát hiện tài nguyên hoặc exporter nội bộ; cũng có môi trường muốn loại component không sử dụng để giảm kích thước binary và bề mặt tấn công.

OpenTelemetry Collector Builder (`ocb`) cho phép tạo một binary Collector tùy chỉnh từ manifest YAML. Với Jaeger v2, có thể dùng OCB cùng các package công khai của Jaeger để tạo bản phân phối giữ lại chức năng Jaeger cần thiết, rồi thêm hoặc bỏ component theo yêu cầu. Công việc này cần bắt đầu bằng việc kiểm kê component và phụ thuộc của đúng phiên bản Jaeger, sau đó mới xây dựng manifest, biên dịch, kiểm tra cấu hình và xác minh trace end-to-end.

## 1. Vì sao cần đánh giá component trước khi build?

Một binary Collector chỉ có thể khởi tạo những component đã được biên dịch và đăng ký factory trong chương trình. Việc một component có cấu hình mẫu trên Internet hoặc có trong một bản Collector khác không chứng minh nó tồn tại trong Jaeger binary đang chạy.

Đánh giá component giúp trả lời:

- Jaeger release hiện tại đã có receiver, processor, exporter, connector và extension nào?
- Pipeline thực tế đang sử dụng component nào?
- Có component nào được khai báo trong cấu hình nhưng không được kích hoạt hoặc không được dùng?
- Có cần bổ sung component từ Collector Contrib hay từ một module Go khác không?
- Những Jaeger-specific component nào phải giữ để storage, query, sampling và UI tiếp tục hoạt động?
- Phiên bản Go module của các component có tương thích với Collector core mà Jaeger release đang dùng không?

Không nên xóa component chỉ vì chưa thấy nó trong một file cấu hình đơn lẻ. Một deployment có thể dùng nhiều file cấu hình, nhiều pipeline hoặc bật component qua cấu hình môi trường. Trước khi loại bỏ, cần kiểm tra toàn bộ cấu hình triển khai thuộc phạm vi bản phân phối đang xây dựng và các vai trò Jaeger cần duy trì.

## 2. Các nhóm component trong Jaeger v2

Jaeger v2 dùng các nhóm component tiêu chuẩn của OpenTelemetry Collector:

| Nhóm | Vai trò | Ví dụ trong hệ thống Jaeger |
|---|---|---|
| Receiver | Nhận telemetry từ ứng dụng hoặc hệ thống khác | OTLP receiver; có thể bổ sung receiver từ Contrib nếu cần |
| Processor | Lọc, biến đổi, lấy mẫu hoặc gom telemetry | Batch, memory limiter, filter, tail sampling, adaptive sampling |
| Exporter | Gửi telemetry đến backend hoặc hệ thống khác | Jaeger storage exporter, OTLP exporter |
| Connector | Nối pipeline và chuyển đổi/tổng hợp dữ liệu giữa các tín hiệu | Span metrics connector |
| Extension | Cung cấp dịch vụ dùng chung ngoài đường xử lý telemetry | Jaeger storage, Jaeger query, health check, remote sampling |
| Provider | Đọc cấu hình từ nguồn như file, environment hoặc HTTP | File provider, environment provider và các provider được build kèm |

Jaeger còn có các component riêng để quản lý storage, ghi span và phục vụ truy vấn. Khi tạo custom distribution, phải giữ đúng những package Jaeger-specific mà cấu hình cần. Một binary chỉ có OTLP receiver và batch processor sẽ không tự trở thành Jaeger đầy đủ nếu thiếu storage extension, storage exporter và query extension.

## 3. Kiểm kê component có sẵn trong bản Jaeger hiện tại

Nên lấy manifest tham chiếu của đúng release Jaeger làm cơ sở kiểm kê. Tài liệu Jaeger v2 công bố các package component dưới module Jaeger, gồm component riêng của Jaeger và các component OpenTelemetry được Jaeger tái xuất qua các package công khai. Manifest tham chiếu cho biết component nào được đưa vào bản phân phối mặc định của release đó.

Quy trình kiểm kê:

1. Ghi lại tag/image version hoặc phiên bản binary Jaeger đang triển khai.
2. Mở tài liệu custom distribution của cùng release và xem reference manifest tương ứng.
3. Liệt kê component theo loại: receiver, processor, exporter, connector, extension và provider.
4. Đối chiếu từng component với pipeline và cấu hình Jaeger thực tế của môi trường.
5. Đánh dấu component bắt buộc, component tùy chọn và component không được sử dụng.
6. Ghi nhận các component cần thêm cùng module Go và phiên bản tương thích.

Có thể dùng log khởi động để xác định component ID không được nhận diện khi cấu hình tham chiếu một component vắng mặt. Tuy nhiên, log lỗi không phải cách kiểm kê đầy đủ: nó chỉ cho biết component bị yêu cầu nhưng không có factory hoặc cấu hình không hợp lệ. Manifest tham chiếu của release mới là cơ sở tốt hơn để lập inventory.

### Phân biệt package Jaeger và package upstream

Jaeger công bố các package component trong repository của mình theo hai nhóm khái niệm:

- **Jaeger-specific components:** storage extension, query extension, storage exporter, adaptive sampling processor và các thành phần riêng khác.
- **Upstream components được Jaeger tái xuất:** receiver, processor, exporter hoặc extension từ OpenTelemetry Collector core/Contrib mà Jaeger release tích hợp.

Khi xây dựng bên ngoài repository Jaeger, nên dùng các import path công khai dưới `github.com/jaegertracing/jaeger/components/...`. Các package này giúp custom distribution dùng component và dependency đã được Jaeger release lựa chọn, thay vì tự ghép những phiên bản Collector không đồng nhất.

## 4. OCB làm gì?

OCB đọc một manifest YAML mô tả bản phân phối cần tạo. Từ manifest, builder sinh mã Go đăng ký factory của các component, tạo module Go cho distribution rồi gọi Go toolchain để biên dịch binary.

```text
builder.yaml
    |
    v
OpenTelemetry Collector Builder (ocb)
    |
    +-- Generate: sinh mã đăng ký component
    |
    +-- Resolve modules: tạo go.mod / go.sum
    |
    +-- Compile: biên dịch bằng Go toolchain
    |
    v
Thư mục output_path
    +-- mã nguồn distribution
    +-- go.mod / go.sum
    +-- binary Jaeger tùy chỉnh
```

OCB không tự đọc cấu hình runtime để suy ra mọi component cần thiết. Manifest build và file cấu hình runtime là hai đầu vào khác nhau:

- Manifest OCB xác định component được biên dịch vào binary.
- File cấu hình Jaeger runtime xác định component nào được khởi tạo và nối vào pipeline khi binary chạy.

Một component phải có mặt trong cả hai bước nếu cấu hình runtime cần sử dụng nó: được khai báo trong manifest để build, sau đó được khai báo và kích hoạt trong file cấu hình runtime.

## 5. Chuẩn bị môi trường build

OCB cần Go toolchain tương thích với phiên bản Collector/Jaeger đang chọn. Trước khi build, cần xác định:

- Jaeger release cụ thể sẽ làm nền tảng.
- Phiên bản Go được release đó hỗ trợ.
- Phiên bản OCB tương thích với OpenTelemetry Collector core mà Jaeger dùng.
- Hệ điều hành và kiến trúc đích, ví dụ Linux amd64 hoặc Linux arm64.
- Các package component bổ sung và phiên bản module của chúng.

Có thể cài OCB bằng binary phát hành chính thức hoặc qua Go toolchain. Ví dụ cài bằng `go install` cần chọn phiên bản builder đã được xác nhận tương thích:

```bash
go install go.opentelemetry.io/collector/cmd/builder@v0.123.0
```

Phiên bản `v0.123.0` ở đây chỉ là ví dụ gắn với một bộ phiên bản Collector cụ thể. Hãy dùng hướng dẫn của Jaeger release đã chọn để xác định OCB và Go version tương ứng; không mặc định `latest` là phù hợp cho một Jaeger release cũ hoặc một bản build cần tái lập.

Kiểm tra binary builder:

```bash
ocb --version
ocb --help
```

Tên binary sau khi cài có thể là `builder` hoặc `ocb` tùy cách đóng gói. Hãy dùng đúng tên thực tế trong PATH. Build nên chạy trong CI hoặc môi trường build có phiên bản Go, OCB và dependency được pin rõ ràng.

## 6. Cấu trúc manifest OCB

Manifest có phần `dist` mô tả binary đầu ra và các nhóm component ở cấp cao nhất. Mỗi component cần khai báo module Go (`gomod`) và có thể khai báo import path cụ thể (`import`). Jaeger khuyến nghị sử dụng cùng module Jaeger cho các package component Jaeger và component upstream đã được Jaeger tái xuất.

Ví dụ phần đầu manifest:

```yaml
dist:
  module: github.com/example/jaeger-custom
  name: jaeger
  description: Custom Jaeger v2 distribution
  output_path: ./build

telemetry:
  gomod: github.com/jaegertracing/jaeger v2.19.0
  import: github.com/jaegertracing/jaeger/components/telemetry
```

Các trường trong `dist`:

| Trường | Ý nghĩa |
|---|---|
| `module` | Tên Go module của distribution được sinh ra |
| `name` | Tên binary đầu ra |
| `description` | Mô tả bản phân phối |
| `output_path` | Thư mục chứa mã nguồn và binary được tạo |
| `version` | Phiên bản riêng của custom distribution nếu muốn quản lý |

`telemetry` chọn provider telemetry nội bộ cho Collector. Với Jaeger custom distribution, cần dùng package telemetry phù hợp của Jaeger release để cấu hình logging/metrics nội bộ nhất quán.

## 7. Giữ các component Jaeger cốt lõi

Một custom distribution có chức năng Jaeger cơ bản cần giữ các thành phần phù hợp với cấu hình runtime. Ví dụ manifest tối giản dựa trên package công khai của Jaeger:

```yaml
dist:
  module: github.com/example/jaeger-custom
  name: jaeger
  description: Custom Jaeger v2 distribution
  output_path: ./build

telemetry:
  gomod: github.com/jaegertracing/jaeger v2.19.0
  import: github.com/jaegertracing/jaeger/components/telemetry

extensions:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/extension/jaegerstorage
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/extension/jaegerquery
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/extension/healthcheckv2extension

receivers:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/receiver/otlpreceiver

exporters:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/exporter/storageexporter

processors:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/processor/batchprocessor
```

Manifest này minh họa cấu trúc và các package Jaeger công khai của một release cụ thể. Phiên bản `v2.19.0` không phải lời khuyên dùng mặc định; hãy thay toàn bộ phiên bản Jaeger bằng release đã chọn và dùng manifest tham chiếu của đúng release. Nếu cấu hình runtime cần thêm OTLP/HTTP, remote sampling, adaptive sampling, span metrics hoặc backend cụ thể, phải bổ sung các component tương ứng theo reference manifest và tài liệu phiên bản đó.

Các package Jaeger-specific nên được lấy từ một release Jaeger duy nhất. Tránh trộn package `jaegerstorage` từ một release với `jaegerquery` hoặc `storageexporter` từ release khác.

## 8. Thêm component từ OpenTelemetry Collector Contrib

Nếu bản Jaeger mặc định chưa có component cần thiết, có thể thêm package upstream từ Collector Contrib hoặc module bên thứ ba. Ví dụ thêm resource detection processor:

```yaml
processors:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/processor/batchprocessor
  - gomod: github.com/open-telemetry/opentelemetry-collector-contrib/processor/resourcedetectionprocessor v0.123.0
    import: github.com/open-telemetry/opentelemetry-collector-contrib/processor/resourcedetectionprocessor
```

Component bổ sung cần tương thích với phiên bản OpenTelemetry Collector core mà Jaeger release sử dụng. Không chọn phiên bản Contrib chỉ vì đó là phiên bản mới nhất. Hãy kiểm tra `go.mod` của Jaeger release để xác định phiên bản core và Contrib tương ứng; lệch phiên bản major/minor có thể gây lỗi API, xung đột dependency hoặc build thất bại.

Khi thêm component bên thứ ba:

1. Xác định module Go và import path chính xác.
2. Kiểm tra release component tương thích với Collector core.
3. Kiểm tra giấy phép, nguồn gốc và chuỗi phụ thuộc của module.
4. Thêm component vào đúng nhóm trong manifest.
5. Chạy OCB và đọc kỹ kết quả giải quyết module.
6. Xác minh component xuất hiện trong binary bằng cách chạy cấu hình runtime sử dụng nó.

Nếu module có nhiều component cùng tên, có thể cần khai báo `name` riêng để tránh xung đột ID. `import` có thể chỉ đến package con cụ thể bên trong module Go.

## 9. Phiên bản và strict versioning khi build Jaeger

OCB kiểm tra quan hệ phiên bản giữa builder, Collector core và module component. Với Jaeger, các package component công khai dùng cùng phiên bản module chính Jaeger, trong khi dependency OpenTelemetry bên trong Jaeger có phiên bản riêng. Vì vậy, so sánh trực tiếp phiên bản module Jaeger với phiên bản module Collector upstream có thể tạo cảnh báo không phản ánh xung đột thực tế.

Tài liệu custom distribution của Jaeger khuyến nghị chạy OCB với `--skip-strict-versioning` cho trường hợp này:

```bash
ocb --config builder.yaml --skip-strict-versioning
```

Tùy chọn này bỏ qua kiểm tra strict versioning của builder; nó không làm các dependency không tương thích trở nên tương thích. Vẫn phải dùng package Jaeger từ cùng release và chọn component Contrib theo phiên bản OpenTelemetry mà release đó sử dụng. Sau build, cần chạy kiểm tra cấu hình, smoke test và trace end-to-end.

Để tái lập build, pin:

- Jaeger release và checksum/image digest.
- OCB release.
- Go toolchain version.
- Phiên bản module của component bên thứ ba.
- Manifest OCB và file cấu hình runtime.
- Build flags và nền tảng đích.

Không dùng `latest` trong pipeline build cần tái lập. Khi nâng cấp Jaeger, xem lại reference manifest và dependency graph trước khi cập nhật OCB hoặc component Contrib.

## 10. Build binary tùy chỉnh

Sau khi hoàn thiện `builder.yaml`, chạy OCB từ thư mục dự án:

```bash
ocb --config builder.yaml --skip-strict-versioning
```

OCB thực hiện các bước tạo mã nguồn, giải quyết module Go và biên dịch. Nếu thành công, thư mục `output_path` chứa mã nguồn distribution được sinh và binary có tên trong `dist.name`.

Kiểm tra kết quả:

```bash
ls -la ./build
./build/jaeger --help
```

Tên binary và đường dẫn phụ thuộc `dist.name` cùng `dist.output_path`. Với Windows, tên binary có thể có hậu tố `.exe`; lệnh kiểm tra phải phù hợp hệ điều hành build. Nếu OCB thất bại, phân loại lỗi trước khi sửa:

- Không tìm thấy module hoặc version: kiểm tra module path, tag và quyền truy cập repository.
- Không tương thích Go: kiểm tra Go version mà Jaeger/Collector release yêu cầu.
- Không tương thích Collector API: kiểm tra phiên bản Contrib hoặc component bên thứ ba.
- Import path sai: xác nhận package công khai và đường dẫn `import`.
- Trùng tên component: gán tên instance duy nhất bằng trường `name` nếu cần.

## 11. Cấu hình runtime phải khớp với binary đã build

Sau khi tạo binary, file cấu hình Jaeger runtime chỉ được tham chiếu component có trong custom distribution. Nếu manifest đã loại `zipkin` receiver nhưng cấu hình runtime vẫn khai báo `receivers.zipkin`, tiến trình sẽ không thể tạo receiver. Ngược lại, component được build vào binary nhưng không được khai báo/kích hoạt trong `service` sẽ không tham gia pipeline.

Kiểm tra theo từng nhóm:

| Runtime config | Điều kiện trong custom binary |
|---|---|
| `receivers.otlp` | Manifest có OTLP receiver |
| `processors.batch` | Manifest có batch processor |
| `exporters.jaeger_storage_exporter` | Manifest có Jaeger storage exporter |
| `extensions.jaeger_storage` | Manifest có Jaeger storage extension và backend cần thiết |
| `extensions.jaeger_query` | Manifest có Jaeger query extension |
| `extensions.remote_sampling` | Manifest có remote sampling extension nếu client cần lấy chiến lược |
| `processors.adaptive_sampling` | Manifest có adaptive sampling processor và sampling store được cấu hình |
| `connectors.spanmetrics` | Manifest có span metrics connector nếu pipeline metrics dùng nó |

Không phải mọi bản phân phối đều cần tất cả các component trong bảng. Chỉ giữ component phục vụ cấu hình và tính năng mà môi trường cần. Tuy nhiên, storage extension, storage exporter và query extension là các thành phần cốt lõi nếu mục tiêu là chạy Jaeger với trace storage và UI/API truy vấn.

## 12. Đóng gói custom binary vào container

Trong production, custom binary thường được đóng gói vào image riêng cùng file cấu hình runtime và các tài nguyên cần thiết. Dùng multi-stage Docker build để tách giai đoạn build Go khỏi image chạy cuối:

```dockerfile
FROM golang:<compatible-version> AS build
WORKDIR /src
COPY builder.yaml .
RUN go install go.opentelemetry.io/collector/cmd/builder@<ocb-version>
RUN ocb --config builder.yaml --skip-strict-versioning

FROM gcr.io/distroless/base-debian12:nonroot
COPY --from=build /src/build/jaeger /usr/local/bin/jaeger
COPY config.yaml /etc/jaeger/config.yaml
USER nonroot:nonroot
ENTRYPOINT ["/usr/local/bin/jaeger"]
CMD ["--config", "/etc/jaeger/config.yaml"]
```

Đây là khung minh họa, không phải Dockerfile production hoàn chỉnh. Cần thay `<compatible-version>` và `<ocb-version>` bằng phiên bản cụ thể, bảo đảm OCB được gọi đúng PATH, `output_path` nằm ở vị trí dự kiến, image runtime có CA certificates nếu cần TLS và user có quyền đọc cấu hình/chứng thư. Nếu backend cần file cấu hình hoặc plugin bổ sung, phải copy/mount đúng tài nguyên. Không đưa credential trực tiếp vào image.

Image tùy chỉnh nên được gắn tag bất biến và lưu digest. Khi triển khai Kubernetes, dùng image digest đã kiểm thử, ConfigMap cho cấu hình không bí mật và Secret/secret manager cho credential, certificate hoặc key.

## 13. Giảm bề mặt tấn công và kích thước binary

Chỉ đưa component cần thiết vào custom distribution có thể giảm kích thước binary và số dependency. Điều này cũng giảm số component có thể được kích hoạt ngoài dự kiến. Tuy nhiên, giảm binary không thay thế kiểm soát bảo mật runtime.

Khi loại component:

- Xác nhận không file cấu hình hoặc môi trường triển khai nào còn tham chiếu component đó.
- Xác nhận không có pipeline phụ hoặc extension tùy chọn cần component.
- Giữ lại provider và telemetry component mà tiến trình cần để đọc cấu hình và xuất log/metric.
- Kiểm tra license và dependency còn lại sau khi loại bỏ.
- Tạo SBOM và quét image/binary theo quy trình của tổ chức.
- Ghi lại lý do thêm/bớt component để lần nâng cấp sau có thể đánh giá lại.

Một custom distribution quá tối giản có thể làm mất khả năng chẩn đoán hoặc một tính năng vận hành cần thiết. Ví dụ, bỏ health check extension có thể khiến probe Kubernetes không còn endpoint phù hợp; bỏ remote sampling extension sẽ khiến SDK không lấy được chiến lược remote từ Jaeger. Quyết định loại bỏ phải dựa trên yêu cầu vận hành chứ không chỉ số lượng component.

## 14. Kiểm thử custom distribution trước khi triển khai

Build thành công chỉ chứng minh Go compiler tạo được binary. Cần kiểm tra cả cấu hình runtime và đường dữ liệu:

1. Chạy `--help` để xác nhận binary khởi động và nhận tham số.
2. Khởi chạy với cấu hình Jaeger runtime tối thiểu có receiver, pipeline, storage và query.
3. Xác nhận log không báo component không tồn tại hoặc khóa cấu hình không hợp lệ.
4. Gửi một trace thử nghiệm qua OTLP.
5. Kiểm tra receiver accepted và storage exporter sent/failed metrics nếu được expose.
6. Tìm trace bằng Jaeger Query/UI và mở span.
7. Kiểm tra các component bổ sung riêng, ví dụ resource detection, Kafka receiver hoặc connector, bằng một bài thử có dữ liệu thực.
8. Kiểm tra shutdown, restart và backend storage theo mục tiêu độ bền.
9. So sánh binary/image với manifest và dependency lock đã lưu.

Nếu build chứa component nhưng runtime báo không nhận diện, kiểm tra import/factory và ID trong manifest. Nếu runtime khởi động nhưng không có trace, lần theo receiver → processor → exporter → storage → Query. Nếu chỉ component bổ sung lỗi, cô lập nó trong pipeline thử nghiệm trước khi đưa vào cấu hình production.

## 15. Chẩn đoán lỗi OCB và custom distribution

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| OCB không đọc được manifest | YAML sai cú pháp hoặc cấu trúc không đúng schema builder | Kiểm tra indentation, nhóm component và trường `gomod`/`import` |
| Không tìm thấy package Jaeger | Module path hoặc release tag sai; package không được công khai ở release đó | Dùng reference manifest và import path của đúng Jaeger release |
| Strict versioning báo lệch | Jaeger module version khác version dependency Collector được giải quyết | Theo hướng dẫn custom distribution Jaeger và dùng `--skip-strict-versioning`; vẫn kiểm tra tương thích thực tế |
| Build lỗi do API Collector | Component Contrib hoặc bên thứ ba dùng core API khác | Chọn phiên bản component khớp Collector core trong Jaeger release |
| Binary không có component khi chạy | Component bị bỏ khỏi manifest hoặc import không đăng ký factory | Bổ sung đúng package, build lại và kiểm tra runtime config |
| Jaeger khởi động nhưng Query không có trace | Thiếu storage exporter/extension, backend sai hoặc Query đọc storage khác | Kiểm tra manifest, runtime config và backend ghi/đọc |
| Image chạy được ở local nhưng lỗi trên Kubernetes | Thiếu file cấu hình, CA, quyền file hoặc biến môi trường | Kiểm tra image contents, mount, securityContext và Secret |
| Build không tái lập | Dùng `latest`, Go version hoặc dependency không pin | Pin Jaeger, OCB, Go, module và image digest |

## 16. Quy trình xây dựng bản phân phối tùy chỉnh

Một quy trình có thể lặp lại:

1. Chọn Jaeger release làm nền tảng và xác định Go/Collector/OCB version tương thích.
2. Lấy reference manifest của release và kiểm kê component đang có.
3. Xác định component cần thêm hoặc loại bỏ theo pipeline runtime thực tế.
4. Tạo `builder.yaml` với Jaeger-specific packages và upstream packages phù hợp.
5. Pin phiên bản module; tránh trộn Jaeger release hoặc Collector API không tương thích.
6. Chạy OCB với cờ phù hợp cho Jaeger custom distribution.
7. Kiểm tra binary và khởi chạy bằng cấu hình runtime đã được rà soát.
8. Gửi trace OTLP, tìm trace qua Query/UI và kiểm tra component bổ sung.
9. Đóng gói image, tạo SBOM, quét bảo mật và lưu digest.
10. Triển khai staging, quan sát metric/log rồi mới promote theo quy trình phát hành.

## 17. Checklist review manifest và binary

- [ ] Jaeger release và OCB/Go version đã được pin.
- [ ] Reference manifest được lấy từ đúng release.
- [ ] Storage extension, storage exporter và query extension cần thiết được giữ.
- [ ] Các receiver, processor, exporter, connector và provider phù hợp cấu hình runtime.
- [ ] Component bên thứ ba tương thích với Collector core mà Jaeger release sử dụng.
- [ ] Import path là package công khai, không phụ thuộc internal package không ổn định.
- [ ] Strict versioning được xử lý theo hướng dẫn Jaeger; dependency vẫn được kiểm tra.
- [ ] OCB build thành công và binary có tên/đường dẫn đúng.
- [ ] Cấu hình runtime chỉ tham chiếu component có trong binary.
- [ ] Smoke test xác nhận OTLP receive, storage write và Query read.
- [ ] Component bổ sung đã được kiểm thử riêng.
- [ ] Image không chứa credential và có CA/config/permission cần thiết.
- [ ] SBOM, scan kết quả và image digest được lưu.
- [ ] Có quy trình nâng cấp, rollback và tái tạo binary từ manifest.

OCB biến việc tùy chỉnh Jaeger v2 thành một quy trình build có thể khai báo và tái lập. Chất lượng của bản phân phối phụ thuộc vào inventory chính xác, việc giữ các Jaeger-specific component cần thiết, lựa chọn module tương thích và kiểm thử runtime sau khi biên dịch. Hãy xem manifest OCB như danh sách component được phép tồn tại trong binary, còn file cấu hình Jaeger như bản nối dây các component đó thành pipeline đang hoạt động.

## Tài liệu tham khảo

- [Jaeger v2 - Custom Distribution](https://www.jaegertracing.io/docs/2.22/deployment/custom-distribution/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.22/architecture/)
- [OpenTelemetry - Build a custom Collector with OCB](https://opentelemetry.io/docs/collector/extend/ocb/)
- [OpenTelemetry Collector Builder - Go package documentation](https://pkg.go.dev/go.opentelemetry.io/collector/cmd/builder)
