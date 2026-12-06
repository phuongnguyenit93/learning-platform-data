# Phân biệt phiên bản đặc tả với phiên bản thư viện hoặc bản phân phối

Khi nâng cấp OpenTelemetry trong ứng dụng Java/Spring Boot, một con số phiên bản không mô tả toàn bộ trạng thái của hệ thống. Phiên bản đặc tả OpenTelemetry, Java API/SDK, Java Agent, instrumentation libraries, semantic conventions, OTLP protocol, Collector distribution và backend được phát hành theo các nhịp riêng. Chúng có liên quan về khả năng tương thích nhưng không phải cùng một phiên bản và không tự động nâng cấp cùng nhau.

Ví dụ, một ứng dụng có thể dùng Java Agent phiên bản mới nhưng Collector vẫn ở bản cũ; API/SDK được quản lý bằng BOM nhưng Java Agent không nằm trong BOM đó; Collector contrib có component mà Collector core không có; semantic convention đã đổi tên attribute trong khi instrumentation vẫn phát schema cũ. Nếu chỉ nhìn số version hoặc tag latest, nhóm vận hành dễ kết luận sai rằng toàn bộ stack đã đồng bộ.

Bài này phân biệt các lớp phiên bản, giải thích ý nghĩa của specification version và schema URL, cách quản lý dependency Java bằng BOM, cách pin Java Agent và Collector distribution, cách đánh giá compatibility, cùng quy trình nâng cấp có kiểm soát cho ứng dụng Java/Spring Boot và pipeline telemetry.

## Các lớp phiên bản độc lập

Một triển khai OpenTelemetry thường có nhiều lớp cùng tồn tại:

| Lớp | Phiên bản mô tả điều gì? | Ví dụ thành phần |
|---|---|---|
| OpenTelemetry specification | Quy tắc và hợp đồng chuẩn cho API, SDK, data model và protocol | Traces, Metrics, Logs, Context, OTLP |
| Language API/SDK | Implementation API và SDK trong một ngôn ngữ | OpenTelemetry Java API, SDK |
| Instrumentation | Cách framework, thư viện hoặc ứng dụng được instrument | Spring, servlet, JDBC, Kafka instrumentation |
| Java Agent distribution | Gói agent, SDK/autoconfigure và tập instrumentation được đóng gói | OpenTelemetry Java Agent |
| Semantic conventions | Tên và cấu trúc attribute chuẩn cho operation/resource | HTTP, database, messaging conventions |
| Schema version / schema URL | Phiên bản schema mô tả cách diễn giải telemetry attributes | Schema URL trên Resource hoặc Instrumentation Scope |
| OTLP protocol | Hợp đồng truyền dữ liệu OTLP qua gRPC hoặc HTTP/protobuf | OTLP receiver/exporter |
| Collector distribution | Phiên bản binary/container và tập component đi kèm | Core, contrib, Kubernetes Collector |
| Backend | Khả năng nhận, lưu, truy vấn và hiển thị telemetry | Trace, metrics và logs backend |
| Runtime/framework | Nền tảng chạy ứng dụng và instrumentation | JDK, Spring Boot, servlet container |

~~~mermaid
flowchart TD
    A["OpenTelemetry specification"] --> B["Java API / SDK"]
    A --> C["OTLP protocol"]
    A --> D["Semantic conventions"]
    B --> E["Java Agent / instrumentation"]
    D --> E
    E --> F["Spring Boot application"]
    E --> G["OTLP exporter"]
    C --> G
    G --> H["Collector distribution + components"]
    C --> H
    H --> I["Backend"]
    D --> I
~~~

Các lớp có thể tương thích dù số phiên bản khác nhau. Ngược lại, hai thành phần có số version gần nhau vẫn có thể không tương thích nếu một bên dùng component, schema hoặc feature mà bên kia chưa hỗ trợ.

## Phiên bản đặc tả OpenTelemetry

OpenTelemetry specification là tài liệu chuẩn mô tả hành vi mà implementation cần tuân theo. Nó không phải Maven dependency, Java Agent JAR hay Collector image. Phiên bản của đặc tả cho biết bộ quy tắc chuẩn được phát hành tại một mốc; phiên bản Java SDK cho biết bản implementation cụ thể của các API/SDK đó.

Đặc tả có nhiều phần:

- Traces, Metrics và Logs data model/API.
- Context propagation và các khái niệm chung như Resource.
- SDK behavior, sampling, aggregation và export.
- OTLP protocol và các yêu cầu truyền dữ liệu.
- Yêu cầu về stability, compatibility và cách diễn giải dữ liệu.

Không giả định mọi implementation ở cùng số phiên bản với specification. Khi đánh giá một tính năng, cần kiểm tra implementation version có hỗ trợ phần spec đó hay không và mức độ ổn định của API/component tương ứng.

Ví dụ: một đặc tả có thể mô tả hành vi của Logs API, nhưng phiên bản Java SDK hoặc instrumentation mà ứng dụng đang dùng có thể chưa cung cấp đầy đủ tính năng cần thiết. Tài liệu spec là chuẩn để đối chiếu; release notes và tài liệu của implementation mới cho biết feature đã được triển khai trong phiên bản nào.

## Java API, SDK và BOM

OpenTelemetry Java có nhiều artifact Maven. API là hợp đồng để instrumentation tạo telemetry; SDK cung cấp implementation, processor, sampler, reader và exporter. Các artifact có liên hệ phiên bản và nên được quản lý thống nhất.

Ví dụ dùng OpenTelemetry BOM trong Maven:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>1.x.y</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

1.x.y là placeholder cần thay bằng version BOM đã chọn và kiểm thử. BOM giúp căn chỉnh các artifact thuộc release train Java tương ứng; nó không chứng minh Java Agent, Collector, semantic conventions hoặc backend cũng dùng cùng version.

Một số nguyên tắc:

- Dùng BOM để quản lý API, SDK và exporter artifacts cùng release train khi dự án tự quản lý SDK.
- Tránh khai báo version riêng lẻ gây lệch API/SDK/exporter ngoài chủ đích.
- Kiểm tra dependency tree để phát hiện một framework starter kéo vào version khác.
- Nếu dùng Spring Boot starter hoặc Micrometer bridge, kiểm tra BOM của Spring Boot và OpenTelemetry dependency management có xung đột hay override không.
- Không khởi tạo thêm SDK/provider nếu Java Agent hoặc auto-configuration đã sở hữu provider.

Gradle cũng cần một nguồn quản lý version tập trung, ví dụ platform/BOM. Dù dùng Maven hay Gradle, mục tiêu là có thể truy vết chính xác artifact nào được resolve trong runtime và test.

## Instrumentation library và Java Agent có vòng đời riêng

Instrumentation library không đồng nghĩa với API/SDK. Nó biết cách tạo span/metric cho một framework hoặc thư viện cụ thể. Một instrumentation có thể được dùng như dependency riêng, được tích hợp vào starter, hoặc được đóng gói trong Java Agent.

Java Agent là một distribution: nó thường đóng gói SDK/autoconfigure cùng nhiều instrumentation modules. Vì vậy:

- Version của Java Agent là version của gói agent đang triển khai.
- Không thể suy ra version Java API/SDK độc lập của ứng dụng chỉ từ version agent nếu không kiểm tra artifact contents/release notes.
- Instrumentation module trong agent có thể được cập nhật cùng agent release; không phải lúc nào cũng nâng cấp độc lập được.
- Nếu dùng instrumentation library riêng, quản lý version của nó theo compatibility matrix và dependency management của dự án.
- Không bật cùng lúc Java Agent và manual/starter instrumentation cho cùng một integration nếu điều đó tạo duplicate spans hoặc duplicate metrics.

Khi nâng Java Agent, cần kiểm tra JDK compatibility, Spring Boot/framework version, module instrumentation được bật, exporter configuration, semantic convention migration và các extension tùy chỉnh. Việc agent JAR tải thành công chỉ xác nhận JVM nạp được agent; không chứng minh mọi instrumentation hoạt động đúng.

## Semantic conventions là một phiên bản khác

Semantic conventions định nghĩa tên attribute, kiểu dữ liệu, giá trị và cách đặt tên operation cho các miền như HTTP, database, messaging, RPC và Resource. Chúng được phát triển độc lập với release Java SDK và Collector.

Một instrumentation mới có thể chuyển từ attribute cũ sang attribute mới trong một đợt migration. Ví dụ, HTTP attributes có thể chuyển từ http.method sang http.request.method, hoặc từ http.status_code sang http.response.status_code. Việc đổi tên làm dashboard, alert, query và processor rule cũ không còn khớp nếu chưa được cập nhật.

Khi xem xét semantic conventions, kiểm tra:

- Convention đang áp dụng cho signal và instrumentation nào.
- Attribute ở mức stable, development hay deprecated.
- Tên key, kiểu dữ liệu và value set đã thay đổi không.
- Instrumentation có phát song song key cũ và mới trong giai đoạn migration không.
- Dashboard, Collector transform/filter và backend mapping có phụ thuộc key cũ không.

Không suy ra semantic convention version từ Java SDK version. Hai Java Agent releases khác nhau có thể thay đổi conventions dù API/SDK version chỉ thay đổi nhỏ; ngược lại SDK mới có thể chạy với instrumentation vẫn phát convention cũ.

### Schema URL không phải version của SDK

Resource và Instrumentation Scope có thể mang schema_url để chỉ ra schema dùng để diễn giải attributes. Schema URL giúp consumer biết dữ liệu tuân theo schema nào và có thể hỗ trợ schema translation khi hệ thống có cơ chế tương ứng.

Schema URL:

- Không phải Java SDK version.
- Không phải Collector distribution version.
- Không phải OTLP protocol version.
- Không tự động bảo đảm mọi backend hoặc Collector sẽ đổi attribute cũ sang mới.

Khi schema thay đổi, cần kiểm tra instrumentation có gắn schema URL phù hợp không, Collector/backend có hỗ trợ translation hay không và dữ liệu được lưu với schema nào. Nếu pipeline chỉ chuyển tiếp raw attributes, việc thêm schema URL không tự sửa tên key trong dashboard.

## OTLP protocol version và transport

OTLP là protocol để truyền traces, metrics và logs. Nó có các cách vận chuyển như gRPC và HTTP/protobuf. Protocol version và transport không phải version của Java Agent hoặc Collector image.

Một tổ hợp cần kiểm tra gồm:

| Phía gửi | Phía nhận | Câu hỏi |
|---|---|---|
| Java OTLP exporter | Collector OTLP receiver | Receiver có hỗ trợ protocol/transport và signal cần dùng không? |
| Collector OTLP exporter | Backend OTLP endpoint | Backend có hỗ trợ encoding, signal và response semantics không? |
| Prometheus scrape exporter/endpoint | Prometheus-compatible backend | Metric exposition format và label mapping có phù hợp không? |
| Collector receiver | Gateway/proxy | HTTP/2, gRPC, TLS, path và timeout có được chuyển tiếp đúng không? |

Không giả định thay grpc thành http/protobuf chỉ là đổi port. Endpoint, path, TLS, proxy behavior và server capability có thể khác. Hãy test đúng protocol được cấu hình trong Java Agent/SDK và đúng receiver của Collector.

Khi protocol có thay đổi, dùng release notes/spec của OTLP để kiểm tra tương thích wire format và feature. Một client mới có thể vẫn gửi được dữ liệu cơ bản đến server cũ nhưng không dùng được capability mới; kết nối thành công không đồng nghĩa mọi semantics đã tương thích.

## Collector version và Collector distribution

Collector là một project riêng với release cadence và cách đóng gói riêng. Cần phân biệt:

- **Core distribution:** tập component cốt lõi được đóng gói.
- **Contrib distribution:** bổ sung nhiều receiver, processor, exporter và extension do cộng đồng duy trì.
- **Kubernetes distribution hoặc vendor distribution:** tập component và patch được chọn cho một môi trường cụ thể.

Hai distribution có thể cùng số version nhưng không chứa cùng component. Một cấu hình dùng receiver hoặc processor chỉ có trong contrib sẽ không chạy nếu chuyển sang image core tương ứng. Component maturity cũng khác nhau: stable, beta hoặc alpha có thể có mức độ tương thích và thay đổi khác nhau.

Khi nâng Collector:

- Pin image tag cụ thể, không dùng latest trong production.
- Ghi nhận distribution, version và component inventory.
- Kiểm tra release notes và deprecation/removal của từng component.
- Validate config bằng đúng binary/image sẽ triển khai.
- Kiểm tra schema của service.telemetry, receiver, processor, exporter và extension.
- Kiểm tra queue/storage behavior, memory limiter, tail sampling và exporter retry.
- Chạy canary trước khi rollout toàn bộ gateway/agent pool.

Một cấu hình hợp lệ với Collector contrib không nhất thiết hợp lệ với core. Tương tự, một component tồn tại ở bản cũ có thể đổi tên, chuyển maturity hoặc bị loại bỏ trong bản mới.

## Backend cũng là một phần của compatibility

Backend có thể hỗ trợ một phần OTLP signals hoặc semantic conventions nhưng chưa hỗ trợ tính năng khác. Các khác biệt thường gặp:

- Chỉ nhận traces và metrics, chưa nhận logs theo đường OTLP đã cấu hình.
- Hỗ trợ OTLP HTTP nhưng không hỗ trợ gRPC ở endpoint cụ thể.
- Có giới hạn attribute, event, link, histogram hoặc temporality.
- Map Resource attributes thành labels theo quy tắc riêng.
- Hỗ trợ exemplars hoặc schema translation ở mức khác nhau.
- Có giới hạn cardinality, payload size, rate và retention.

Không kết luận backend tương thích chỉ từ việc Collector exporter trả thành công. Kiểm tra backend ingest/rejected counters, query dữ liệu mẫu và xác minh semantic attributes sau khi lưu.

## Compatibility matrix

Trước khi nâng cấp, lập bảng cho stack đang chạy:

| Thành phần | Phiên bản hiện tại | Phiên bản mục tiêu | Bằng chứng cần có |
|---|---|---|---|
| OpenTelemetry specification | Release/tag đang đối chiếu | Spec release cần dùng | Feature requirement và stability |
| Java API/SDK | Dependency tree thực tế | BOM mục tiêu | API/SDK compatibility và JDK |
| Java Agent | Agent JAR/image hiện tại | Agent release mục tiêu | Release notes, framework matrix |
| Instrumentation | Agent modules/starter/libs | Module versions mục tiêu | Framework/driver support |
| Semantic conventions | Attribute/schema hiện tại | Convention mục tiêu | Attribute migration và dashboard impact |
| OTLP protocol | gRPC hoặc HTTP/protobuf | Protocol/feature mục tiêu | Exporter/receiver/backend support |
| Collector | Distribution và version | Distribution/version mục tiêu | Component inventory và config validation |
| Backend | Product/version/endpoint | Backend capability mục tiêu | Signal, protocol, limits và query test |
| JDK/Spring Boot | Runtime/framework hiện tại | Runtime/framework mục tiêu | Supported versions và regression tests |

Không để trống cột bằng chứng bằng một dấu tick chung. Ghi rõ tài liệu release, test kết nối, test payload hoặc kết quả canary đã xác nhận khả năng tương thích.

## Đọc version number đúng cách

Version number có thể theo SemVer hoặc quy ước riêng của repository/distribution. Không áp dụng máy móc quy tắc major/minor/patch cho mọi thành phần.

- Với artifact tuân thủ SemVer, major thường báo thay đổi không tương thích trong phạm vi API được cam kết; minor/patch có ý nghĩa theo policy dự án.
- Với dự án đang ở 0.x, hoặc component alpha/beta, không mặc định minor update luôn an toàn.
- Collector distribution có thể phát hành theo lịch riêng; một component alpha có thể thay đổi cấu hình dù Collector version chỉ tăng một bước.
- Semantic conventions có lifecycle riêng; attribute deprecated có thể còn tồn tại trong một thời gian trước khi bị loại bỏ.
- Backend có thể thay đổi support theo release của sản phẩm, độc lập với OpenTelemetry.

Luôn đọc versioning policy và release notes của chính component. Số phiên bản giống nhau giữa hai repository không tạo ra quan hệ đồng bộ.

## Quản lý deprecation và migration

Deprecation là tín hiệu cho biết một API, attribute hoặc component không còn được khuyến nghị và có thể bị loại bỏ trong tương lai. Nó không đồng nghĩa đã bị xóa ngay trong release hiện tại.

Khi gặp deprecated item:

1. Xác định phạm vi: Java API, instrumentation, semantic attribute, Collector component hay config field.
2. Ghi lại replacement được khuyến nghị và version bắt đầu deprecate.
3. Kiểm tra thời gian hỗ trợ/loại bỏ theo policy của component.
4. Tìm mọi nơi sử dụng: code, YAML, dashboards, alerts, runbooks và backend queries.
5. Tạo giai đoạn migration có thể quan sát được, ví dụ dual-read hoặc dual-write nếu instrumentation hỗ trợ.
6. Xác minh dữ liệu mới và cũ không bị đếm trùng.
7. Loại bỏ legacy key/config sau khi consumer đã chuyển đổi.

Ví dụ đổi HTTP attribute key:

~~~text
Trước: http.method
Sau:   http.request.method

Trước: http.status_code
Sau:   http.response.status_code
~~~

Không thay key trong dashboard trước khi xác minh instrumentation thực tế đã phát key mới. Trong giai đoạn chuyển đổi, có thể cần query hỗ trợ cả hai key; sau khi hết thời gian lưu dữ liệu cũ và tất cả producer đã nâng cấp, mới bỏ nhánh legacy.

## Ví dụ chiến lược pin version

Một ứng dụng có thể quản lý các lớp độc lập trong manifest triển khai:

~~~yaml
observability:
  java:
    bom: "1.x.y"
    agent: "2.x.y"
    instrumentation:
      mode: "java-agent"
  collector:
    distribution: "contrib"
    image: "otel/opentelemetry-collector-contrib:0.x.y"
    protocol: "http/protobuf"
  semantic-conventions:
    migration-policy: "review-before-upgrade"
  backend:
    endpoint-profile: "staging-otlp"
~~~

Đây là cấu trúc minh họa, không phải bộ version tương thích đã xác nhận. Thay placeholder bằng version đã chọn; lưu image digest hoặc checksum artifact theo quy trình supply-chain của tổ chức. Ghi nhận endpoint profile và protocol để biết test nào đã được thực hiện.

Không dùng một biến OTEL_VERSION duy nhất cho BOM, agent, Collector và semantic conventions. Nếu cần một release manifest, hãy có field riêng cho từng lớp.

## Quy trình nâng cấp có kiểm soát

~~~mermaid
flowchart TD
    A["Inventory versions and components"] --> B["Read release notes and deprecations"]
    B --> C["Build compatibility matrix"]
    C --> D["Pin target versions"]
    D --> E["Validate config and dependencies"]
    E --> F["Run unit and integration tests"]
    F --> G["Canary one service / Collector pool"]
    G --> H{"Telemetry semantics and delivery pass?"}
    H -- "No" --> I["Rollback and investigate"]
    H -- "Yes" --> J["Progressive rollout"]
    J --> K["Remove legacy config after migration window"]
~~~

Các bước thực hiện:

1. **Inventory:** lấy dependency tree, Java Agent JAR/version, Collector image/digest, component list, protocol và backend capability hiện tại.
2. **Chọn mục tiêu:** xác định feature hoặc security fix cần nâng; tránh nâng nhiều lớp không liên quan trong cùng một thay đổi nếu khó khoanh vùng lỗi.
3. **Đọc release notes:** xem breaking changes, deprecations, default changes, schema migration và runtime requirements.
4. **Lập compatibility matrix:** xác minh JDK/Spring Boot, Java API/SDK, Agent, instrumentation, Collector và backend.
5. **Pin versions:** cố định BOM, agent artifact, Collector image và config revision.
6. **Validate cấu hình:** resolve dependencies; validate Collector config bằng đúng distribution/version đích.
7. **Kiểm thử:** unit tests cho span/metric/log semantics; integration tests cho OTLP protocol, propagation, retry, queue và backend ingest.
8. **Canary:** nâng một service hoặc một Collector pool nhỏ, so sánh telemetry trước/sau.
9. **Rollout:** mở rộng theo từng nhóm sau khi kiểm tra lỗi, volume, latency, cardinality và backend acceptance.
10. **Cleanup:** bỏ config/key cũ khi đã hết migration window và không còn consumer phụ thuộc.

## Tiêu chí canary và rollback

Không chỉ kiểm tra ứng dụng có khởi động sau nâng cấp. So sánh các chỉ số và dữ liệu trước/sau:

| Tiêu chí | Dấu hiệu pass |
|---|---|
| Application startup | Java Agent/SDK khởi tạo không có lỗi mới |
| Span semantics | Name, kind, parent, status và attributes đúng hợp đồng |
| Metrics | Instrument names, temporality, dimensions và series count hợp lý |
| Logs | Severity, trace context và redaction vẫn đúng |
| OTLP delivery | Receiver accepted, exporter sent và backend ingest ổn định |
| Collector runtime | Không tăng bất thường memory, CPU, queue hoặc restart |
| Backend | Không tăng rejected records, duplicate hoặc query failures |
| Cost | Ingest volume, active series và storage nằm trong ngân sách |

Định nghĩa trước điều kiện rollback, ví dụ exporter failures tăng kéo dài, queue không drain, span parent bị đứt, metric attributes mất, duplicate tăng hoặc backend từ chối payload. Rollback phải bao gồm cả agent/config và Collector image nếu hai thay đổi phụ thuộc nhau. Giữ lại manifest version trước đó để khôi phục chính xác.

## Những lỗi quản trị version thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Coi spec version là SDK version | Chọn nhầm dependency hoặc kỳ vọng feature chưa được triển khai | Tra implementation release notes |
| Nghĩ BOM quản lý Java Agent | Agent vẫn ở version cũ hoặc bị nâng độc lập ngoài kiểm soát | Pin agent JAR riêng |
| Dùng cùng số version cho Collector core và contrib | Thiếu receiver/processor/exporter trong binary | Ghi rõ distribution và component inventory |
| Nâng Collector nhưng giữ config cũ | Field/component bị đổi hoặc xóa | Validate config với đúng binary |
| Coi schema URL là lệnh migration | Attribute cũ vẫn đi vào backend | Kiểm tra schema translation và actual payload |
| Chỉ nâng SDK, không kiểm tra instrumentation | Span name/attributes thay đổi ngoài dự kiến | Test agent/modules và semantic conventions |
| Dùng tag latest | Deploy không tái lập được | Pin version và digest |
| Nâng tất cả thành phần cùng lúc | Khó xác định nguồn gây regression | Chia đợt và dùng canary |
| Bỏ qua backend capability | Export thành công nhưng query/semantics không đúng | Kiểm tra ingest và truy vấn thực tế |
| Coi minor update luôn an toàn | Có thể gặp thay đổi ở alpha/beta/config | Đọc stability và versioning policy |

## Checklist quản trị

- Ghi version riêng cho specification, Java API/SDK, Agent, instrumentation, semantic conventions, OTLP, Collector và backend.
- Dùng BOM để căn chỉnh Java artifacts, nhưng pin Java Agent độc lập.
- Ghi rõ Collector distribution và component inventory.
- Theo dõi schema URL và semantic convention migration riêng với SDK version.
- Kiểm tra OTLP transport, signal support và backend capability.
- Đối chiếu JDK/Spring Boot/framework compatibility.
- Đọc release notes, deprecation, removal và default changes.
- Validate Collector config bằng đúng binary/version đích.
- Pin image tag/digest và artifact checksum.
- Test span/metric/log semantics cùng end-to-end delivery.
- Canary trước rollout và theo dõi volume, cardinality, queue, failures và backend rejection.
- Có manifest version trước đó và điều kiện rollback rõ ràng.
- Chỉ xóa legacy attributes/config khi consumer đã được chuyển đổi.

Quản trị nâng cấp OpenTelemetry cần xem từng lớp theo vòng đời riêng. Specification mô tả hợp đồng chuẩn; Java API/SDK, Agent và instrumentation là các implementation/distribution; semantic conventions và schema URL mô tả cách diễn giải dữ liệu; OTLP quy định đường truyền; Collector distribution quyết định component và config thực tế; backend quyết định khả năng ingest/query. Khi lập compatibility matrix, pin từng lớp, kiểm thử semantics lẫn delivery và rollout theo canary, nhóm vận hành có thể nâng cấp có thể tái lập mà không nhầm một version mới ở một thành phần với việc toàn bộ hệ thống đã tương thích.

## Tài liệu tham khảo

- OpenTelemetry specification: https://opentelemetry.io/docs/specs/otel/
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- OpenTelemetry semantic conventions: https://opentelemetry.io/docs/specs/semconv/
- OpenTelemetry Collector distributions: https://opentelemetry.io/docs/collector/
- OpenTelemetry Protocol: https://opentelemetry.io/docs/specs/otlp/
