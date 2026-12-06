# Bản phân phối core, contrib và thành phần thực sự có trong binary

OpenTelemetry Collector được lắp ghép từ nhiều thành phần như receivers, processors, exporters, connectors và extensions. Cấu hình YAML chỉ khai báo cách sử dụng các thành phần; nó không tự tải hoặc cài thêm component vào Collector. Một component chỉ hoạt động nếu binary đang chạy đã được biên dịch kèm component đó.

Vì vậy, khi cấu hình Collector, cần phân biệt ba khái niệm: **repository chứa mã nguồn component**, **distribution đóng gói một tập component**, và **binary thực tế được triển khai**. Tên `core`, `contrib` hoặc tên vendor giúp nhận biết nguồn gốc/phạm vi đóng gói, nhưng điều quyết định cấu hình có chạy được hay không là danh sách component có trong binary cùng phiên bản cụ thể.

## 1. Repository, distribution và binary là ba lớp khác nhau

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Repository | Nơi phát triển mã nguồn Collector và các component | Component được phát triển, duy trì ở đâu? |
| Distribution | Một sản phẩm Collector được lắp ghép từ một tập component | Nhà phát hành đã chọn những component nào? |
| Binary | File thực thi cụ thể được cài trong image hoặc máy chủ | Chính binary đang chạy có component cần dùng không? |

Repository `opentelemetry-collector` chứa core framework và các component cốt lõi. Repository `opentelemetry-collector-contrib` tập hợp nhiều component đóng góp thêm để tích hợp với hệ thống, nguồn dữ liệu và nền tảng đa dạng. Các distribution có thể lấy component từ một hoặc nhiều repository, thêm component riêng của nhà cung cấp và chọn phiên bản cụ thể.

Không nên suy luận rằng một component có trong repository thì mọi distribution đều chứa nó. Cũng không nên suy luận rằng mọi binary mang tên “contrib” luôn có cùng một tập component: tập hợp có thể thay đổi theo release hoặc cách nhà phát hành build.

## 2. Core và Contrib khác nhau ở phạm vi component

Core tập trung vào framework và những component nền tảng của Collector. Contrib mở rộng khả năng tích hợp với nhiều nguồn, định dạng và nền tảng khác nhau. Những component thường gặp trong hệ sinh thái Contrib có thể gồm:

- `filelog` receiver để đọc log từ file.
- `hostmetrics` receiver để thu thập chỉ số hệ điều hành và host.
- `k8sattributes` processor để bổ sung metadata Kubernetes.
- Các receiver/exporter dành cho sản phẩm, giao thức hoặc nền tảng cụ thể.

Đây là các ví dụ phổ biến, không phải cam kết rằng mọi bản Contrib hoặc bản vendor đều chứa cùng phiên bản của chúng. Component có thể được thêm, bỏ, đổi trạng thái ổn định hoặc thay đổi cấu hình theo release.

Các component nền tảng như OTLP receiver/exporter, batch processor hoặc memory limiter thường có mặt trong những distribution phổ biến. Tuy nhiên, khi triển khai thực tế vẫn cần kiểm tra binary và tài liệu release; không dùng tên component hoặc một ví dụ YAML trên mạng làm bằng chứng duy nhất.

## 3. Những loại component Collector

Collector tổ chức pipeline theo các loại component sau:

| Loại | Vai trò | Ví dụ |
|---|---|---|
| Receiver | Nhận telemetry từ ứng dụng hoặc nguồn dữ liệu | `otlp`, `filelog`, `hostmetrics` |
| Processor | Biến đổi, lọc, làm giàu hoặc điều tiết telemetry | `batch`, `memory_limiter`, `attributes`, `k8sattributes` |
| Exporter | Gửi telemetry đến backend hoặc hệ thống khác | `otlp`, `debug`, exporter của vendor |
| Connector | Nối một pipeline với pipeline khác, có thể chuyển đổi hoặc tạo luồng dữ liệu mới | `forward`, các connector theo chức năng |
| Extension | Cung cấp chức năng bổ trợ cho Collector, không phải bước xử lý dữ liệu thông thường trong pipeline | `health_check`, `pprof`, `zpages` |

Một Collector pipeline thường có dạng receiver → processors → exporter. Connector có thể đóng vai trò exporter ở pipeline nguồn và receiver ở pipeline đích. Extension được khai báo ở phần extensions và phải được bật trong `service.extensions` nếu muốn sử dụng.

## 4. Cấu hình YAML không cài component

Ví dụ dưới đây khai báo OTLP receiver, batch processor và OTLP exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

YAML này chỉ chạy nếu binary có các component `otlp` receiver, `batch` processor và `otlp` exporter tương ứng. Nếu binary thiếu một component, Collector thường báo lỗi không nhận diện được component type khi đọc cấu hình hoặc khởi động.

Đặt tên instance khác nhau bằng cú pháp `type/name`, ví dụ `otlp/internal` hoặc `otlp/edge`. Phần trước dấu `/` là component type cần có trong binary; phần sau là tên instance để cấu hình nhiều bản cùng loại. Đổi tên instance không cài thêm component mới.

## 5. Ví dụ component Contrib và lỗi thiếu component

Giả sử cấu hình dùng filelog receiver:

```yaml
receivers:
  filelog/app:
    include:
      - /var/log/app/*.log

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    logs:
      receivers: [filelog/app]
      processors: [batch]
      exporters: [otlp]
```

Nếu binary đang chạy không được build kèm `filelog` receiver, việc thêm block `receivers.filelog/app` vào YAML không làm component xuất hiện. Collector sẽ báo component type không được hỗ trợ hoặc không tìm thấy factory tương ứng. Cách xử lý là dùng distribution có chứa `filelog`, hoặc build distribution riêng có component này.

Tương tự, cấu hình `k8sattributes` processor cần binary có processor đó; cấu hình `hostmetrics` receiver cần binary có receiver đó. Việc cài Kubernetes manifests, mount file cấu hình hoặc thêm tên component vào YAML không thay thế bước build binary.

## 6. Kiểm tra chính binary đang được triển khai

Không chỉ kiểm tra file cấu hình. Hãy kiểm tra executable thực tế trong container hoặc máy chủ, vì image có thể dùng một binary khác với binary trên máy phát triển.

Các bước thường dùng:

```bash
otelcol --version
otelcol components
```

Nếu dùng binary Contrib hoặc vendor, thay `otelcol` bằng đúng tên executable, ví dụ `otelcol-contrib`. Lệnh `components` trên các phiên bản hỗ trợ sẽ liệt kê receivers, processors, exporters, connectors và extensions có trong binary đó.

Thông tin cần đối chiếu:

1. Đường dẫn executable thực sự trong entrypoint/container command.
2. Tên distribution và version được in ra bởi binary.
3. Component type cần dùng có xuất hiện trong danh sách không.
4. Component có đúng loại không: receiver, processor, exporter, connector hay extension.
5. Phiên bản component có hỗ trợ các trường cấu hình đang dùng không.

Nếu image có nhiều executable, việc kiểm tra một binary không chứng minh binary còn lại có cùng component. Hãy chạy lệnh bằng đúng executable mà service khởi động.

## 7. Kiểm tra cấu hình bằng binary mục tiêu

Sau khi xác nhận component có trong binary, dùng chính binary đó để kiểm tra cấu hình. Các phiên bản Collector có hỗ trợ subcommand validate có thể dùng:

```bash
otelcol validate --config=/etc/otelcol/config.yaml
```

Với distribution khác, dùng đúng tên executable:

```bash
otelcol-contrib validate --config=/etc/otelcol-contrib/config.yaml
```

Subcommand và cờ dòng lệnh có thể thay đổi theo phiên bản hoặc bản phân phối. Kiểm tra `--help` của binary đang triển khai nếu lệnh không được hỗ trợ. Validate giúp phát hiện lỗi cấu trúc, component type không tồn tại hoặc trường cấu hình không hợp lệ; nó không chứng minh endpoint backend có thể kết nối hay pipeline xử lý đúng dữ liệu production.

Sau validate, chạy Collector trong môi trường thử nghiệm bằng đúng image và config dự kiến. Kiểm tra startup logs, health check, receiver ingestion và exporter output trước khi rollout.

## 8. Thành phần có trong binary chưa chắc đã được bật

Một component có thể được biên dịch vào binary nhưng không hoạt động nếu không được khai báo và tham chiếu đúng trong cấu hình.

Ví dụ:

- Receiver phải được khai báo trong `receivers` và được tham chiếu trong một pipeline.
- Processor phải được khai báo trong `processors` và được tham chiếu đúng thứ tự trong pipeline.
- Exporter phải được khai báo trong `exporters` và được tham chiếu ở pipeline.
- Extension phải được khai báo trong `extensions` và bật trong `service.extensions`.
- Connector cần được cấu hình ở hai phía pipeline theo loại connector và chức năng của nó.

Vì vậy, cần phân biệt “binary có component” với “component được cấu hình và đang hoạt động”. Danh sách `components` chỉ trả lời câu hỏi đầu tiên.

## 9. Trạng thái ổn định và vòng đời component

Các component có thể có trạng thái maturity khác nhau, chẳng hạn alpha, beta hoặc stable. Trạng thái có thể khác giữa traces, metrics và logs của cùng một component. Một component có thể ổn định cho một signal nhưng còn thử nghiệm ở signal khác.

Trước khi dùng component, cần xem:

- Trạng thái stability của đúng signal và component trong release.
- Các thay đổi cấu hình hoặc breaking changes giữa các phiên bản.
- Chính sách deprecation và component thay thế nếu có.
- Tần suất phát hành và khả năng bảo trì của module.
- Vấn đề bảo mật, dependency và nguồn gốc mã nguồn.

Không coi nhãn Contrib là dấu hiệu component kém chất lượng; cũng không coi component có trong một distribution phổ biến là mặc nhiên stable. Đánh giá theo trạng thái và tài liệu của component cụ thể.

## 10. Chọn Core, Contrib hay distribution riêng

| Nhu cầu | Lựa chọn phù hợp để đánh giá |
|---|---|
| Chỉ nhận OTLP và chuyển tiếp đến backend | Distribution gọn có các OTLP và pipeline components cần thiết |
| Đọc log file, thu thập host metrics hoặc enrich Kubernetes metadata | Distribution có các receiver/processor tương ứng, thường tìm trong Contrib |
| Tích hợp backend hoặc nền tảng vendor cụ thể | Distribution do vendor cung cấp hoặc custom distribution có exporter cần thiết |
| Muốn giảm kích thước image và bề mặt dependency | Custom distribution chỉ gồm component cần dùng |
| Cần component chưa có trong binary hiện tại | Build distribution riêng hoặc chọn binary khác có component đó |

Không nên chọn Contrib chỉ vì nó có nhiều component. Một binary lớn hơn có thể kéo theo nhiều dependency, bề mặt cập nhật và thành phần không cần thiết. Ngược lại, Core không phù hợp nếu pipeline thực sự cần một receiver/processor chỉ có trong Contrib.

## 11. Build custom distribution bằng OpenTelemetry Collector Builder

Khi các distribution có sẵn không khớp nhu cầu, có thể dùng OpenTelemetry Collector Builder (OCB) để tạo binary riêng. Manifest builder liệt kê các module và phiên bản component muốn đóng gói. Ví dụ minh họa:

```yaml
dist:
  name: otelcol-acme
  description: Collector cho telemetry của nền tảng Acme
  output_path: ./_build
  otelcol_version: 0.x.y

receivers:
  - gomod: go.opentelemetry.io/collector/receiver/otlpreceiver v0.x.y
  - gomod: github.com/open-telemetry/opentelemetry-collector-contrib/receiver/filelogreceiver v0.x.y

processors:
  - gomod: go.opentelemetry.io/collector/processor/batchprocessor v0.x.y
  - gomod: go.opentelemetry.io/collector/processor/memorylimiterprocessor v0.x.y

exporters:
  - gomod: go.opentelemetry.io/collector/exporter/otlpexporter v0.x.y

extensions:
  - gomod: go.opentelemetry.io/collector/extension/healthcheckextension v0.x.y
```

`0.x.y` là placeholder: phải thay bằng phiên bản Collector và module thực tế tương thích. Các module trong một distribution cần được căn chỉnh theo cùng release line; không trộn tùy tiện component từ các phiên bản khác nhau. Cấu trúc manifest và trường được hỗ trợ phụ thuộc phiên bản OCB; hãy dùng schema tương ứng với builder version.

Sau khi build:

1. Lưu manifest trong source control.
2. Build binary trong pipeline có thể tái lập.
3. Ghi lại phiên bản OCB, Go toolchain và module versions.
4. Chạy `--version` và `components` trên binary vừa tạo.
5. Validate config bằng chính binary đó.
6. Scan dependencies và image, ký/đính kèm provenance theo quy trình phát hành.
7. Kiểm thử pipeline trước khi rollout.

Custom distribution giúp giảm footprint và chỉ đóng gói component cần thiết, nhưng tổ chức phải sở hữu việc cập nhật, build, kiểm thử và phát hành binary đó.

## 12. Quản trị dependency và bảo mật

Mỗi component được build vào Collector có thể kéo theo dependency riêng. Vì vậy, danh sách component là một phần của bề mặt phần mềm cần quản lý.

- Chỉ thêm component thực sự được dùng trong pipeline.
- Theo dõi release notes và security advisories của Collector cùng module component.
- Nâng cấp theo release line được kiểm thử; tránh trộn các module không tương thích.
- Pin version và checksum/artifact theo quy trình build của tổ chức.
- Scan binary/container image và quản lý SBOM nếu quy trình yêu cầu.
- Giới hạn receiver exposure, authentication và TLS ở ranh giới mạng phù hợp.
- Không bật debug exporter hoặc verbose logging lâu dài trong production nếu không có nhu cầu và kiểm soát dữ liệu.
- Xác minh component có thể đọc file, socket, metadata hoặc credential nào trong runtime.

Receiver hoặc processor có thể cần quyền đọc file log, metadata host hoặc Kubernetes API. Cấp quyền tối thiểu cần thiết; không chạy Collector với quyền cao hơn chỉ để một component truy cập được dữ liệu.

## 13. Troubleshooting lỗi component

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `unknown type` hoặc không tìm thấy component factory | Component không được build vào binary | Kiểm tra `components`; chọn distribution khác hoặc build custom |
| Config chạy trên máy dev nhưng lỗi trong container | Hai môi trường dùng binary/distribution khác nhau | Kiểm tra executable, image tag, version và component list trong container |
| Component xuất hiện trong danh sách nhưng không có dữ liệu | Chưa được tham chiếu trong pipeline hoặc receiver không nhận input | Kiểm tra `service.pipelines`, endpoint và receiver logs |
| `unknown field` hoặc lỗi decode config | Schema của component khác phiên bản hoặc component type bị nhầm | Đối chiếu tài liệu đúng release và validate bằng binary mục tiêu |
| Extension không khởi động | Đã khai báo nhưng chưa bật trong `service.extensions`, hoặc config sai | Kiểm tra cả block extension và service section |
| Custom build lỗi dependency | Module versions không tương thích hoặc manifest sai schema | Căn chỉnh release, OCB version và Go modules |
| Image tăng kích thước bất thường | Đóng gói quá nhiều component hoặc dependency | Rà manifest và loại component không dùng |
| Component Contrib thay đổi hành vi sau nâng cấp | Thay đổi maturity, config hoặc dependency | Đọc release notes, chạy config validation và integration tests |

## Checklist trước khi triển khai

- [ ] Xác định đúng binary và distribution được chạy trong môi trường đích.
- [ ] Kiểm tra version và danh sách component bằng chính executable đó.
- [ ] Xác nhận từng receiver, processor, exporter, connector và extension cần thiết đều có trong binary.
- [ ] Phân biệt component có trong binary với component đã được cấu hình/bật.
- [ ] Kiểm tra stability level và release notes của từng component.
- [ ] Không suy luận khả năng của binary chỉ từ tên Core hoặc Contrib.
- [ ] Validate YAML bằng binary/version mục tiêu.
- [ ] Kiểm thử receiver, processor, exporter và pipeline trong image thực tế.
- [ ] Nếu custom build, lưu manifest và pin phiên bản module tương thích.
- [ ] Quản lý dependency, SBOM, quyền truy cập và cập nhật bảo mật.

Core và Contrib mô tả nguồn gốc/phạm vi component; distribution là tập component được đóng gói; binary mới là thứ quyết định cấu hình nào có thể chạy. Hãy kiểm tra component list và version của đúng executable, validate cấu hình bằng chính binary đó, rồi kiểm thử pipeline trong image triển khai. Khi cần, custom distribution bằng OCB cho phép đóng gói đúng receiver, processor, exporter, connector và extension mà hệ thống thực sự sử dụng.
