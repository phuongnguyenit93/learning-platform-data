# Quản lý lối tùy biến để tránh mỗi nhóm trở thành một nhánh sản phẩm riêng

Một Internal Developer Platform (IDP) cần phục vụ nhiều nhóm có kiến trúc, quy trình phát hành và yêu cầu vận hành khác nhau. Nhóm thanh toán có thể cần kiểm soát bảo mật nghiêm ngặt; nhóm phân tích dữ liệu cần batch workload; nhóm sản phẩm cần triển khai nhanh nhiều service nhỏ. Nếu nền tảng không có cách mở rộng phù hợp, các nhóm sẽ tự sửa template, sao chép pipeline, thêm script riêng hoặc fork thành phần nền tảng. Ban đầu những thay đổi này giải quyết nhu cầu cụ thể, nhưng theo thời gian chúng tạo ra nhiều biến thể khó nâng cấp và hỗ trợ.

**Lối tùy biến (customization path)** là cách có chủ đích để một nhóm điều chỉnh hoặc mở rộng năng lực nền tảng trong phạm vi được hỗ trợ. Một lối tùy biến tốt có hợp đồng, owner, giới hạn, khả năng kiểm thử và vòng đời rõ ràng. Nó cho phép đáp ứng nhu cầu khác biệt mà vẫn giữ được phần lõi dùng chung và khả năng tiến hóa của nền tảng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, quản lý lối tùy biến là một phần của quản trị sản phẩm nền tảng. Mục tiêu là cung cấp những điểm mở rộng có chủ đích, ưu tiên cấu hình và composition, tiếp nhận nhu cầu có giá trị cho nhiều nhóm, đồng thời kiểm soát fork và ngoại lệ riêng. Nền tảng cần biết đâu là cấu hình được hỗ trợ, đâu là extension có hợp đồng, đâu là thành phần do team tự sở hữu và đâu là thay đổi cần đưa ngược vào sản phẩm chung.

## Vì sao tùy biến dễ biến thành nhiều nhánh sản phẩm?

Nhu cầu khác biệt là bình thường. Vấn đề xuất hiện khi mỗi nhóm giải quyết khác biệt bằng cách sửa trực tiếp phần lõi hoặc sao chép toàn bộ quy trình của platform team.

Một số tình huống thường gặp:

- Team A sao chép project template rồi tự sửa pipeline.
- Team B fork module Terraform để thêm một tag hoặc một network rule.
- Team C tạo script riêng để triển khai workload vì portal chưa có một trường cấu hình.
- Team D duy trì một phiên bản service catalog riêng với metadata khác chuẩn.
- Team E thêm bước approval thủ công vào pipeline nhưng không chia sẻ với các nhóm khác.
- Team F sửa adapter nội bộ để gọi một API provider đặc thù rồi không cập nhật khi contract thay đổi.

Mỗi biến thể có thể hoạt động tốt trong phạm vi một nhóm, nhưng tạo ra chi phí chung:

- Platform team phải hỗ trợ nhiều phiên bản của cùng một capability.
- Bản vá bảo mật và cải tiến khó được áp dụng đồng đều.
- Developer chuyển nhóm phải học lại cách dùng.
- Tài liệu và runbook nhanh chóng lỗi thời.
- Compatibility test phải kiểm tra nhiều nhánh.
- Không rõ ai chịu trách nhiệm khi biến thể bị lỗi.
- Nền tảng mất dữ liệu về nhu cầu thật vì mỗi nhóm tự giải quyết bên ngoài catalog.

Fork không phải lúc nào cũng sai. Một fork có thể hợp lý khi có yêu cầu pháp lý, môi trường bị cô lập hoặc sản phẩm có vòng đời độc lập. Nhưng fork cần được coi là một sản phẩm riêng có owner và ngân sách bảo trì, thay vì một bản sao không chính thức được kỳ vọng sẽ tự động hưởng mọi nâng cấp của platform.

## Phân biệt các cách tùy biến

Không phải mọi khác biệt đều cần viết code. Nền tảng nên cung cấp một thang lựa chọn từ đơn giản đến phức tạp, để mỗi nhu cầu được giải quyết ở mức nhỏ nhất đủ đáp ứng.

| Cách tùy biến | Mô tả | Ví dụ | Chi phí tiến hóa |
|---|---|---|---|
| Configuration | Chọn giá trị trong schema được hỗ trợ | Resource profile, retention, replica count | Thấp |
| Composition | Kết hợp các capability có sẵn | API + worker + database + queue | Thấp đến vừa |
| Template parameter/overlay | Khởi tạo từ template chung với tham số hoặc overlay giới hạn | Thêm thư mục, dependency hoặc pipeline step được hỗ trợ | Vừa |
| Extension point | Gắn implementation riêng qua interface/versioned contract | Policy hook, adapter, notification provider | Vừa đến cao |
| Plugin | Đóng gói capability có manifest và lifecycle | Plugin tích hợp hệ thống hoặc kiểm tra release | Cao |
| Fork | Tạo nhánh code riêng từ thành phần nền tảng | Fork generator hoặc controller | Rất cao |

Thang này không phải thứ tự bắt buộc. Một plugin có thể là cách mở rộng đúng nếu nền tảng đã định nghĩa plugin contract và có hệ sinh thái hỗ trợ. Ngược lại, một template overlay nhỏ cũng có thể trở thành fork nếu nó sao chép và sửa toàn bộ file lõi.

Nguyên tắc thực tế là ưu tiên cấu hình, sau đó composition và extension point có hợp đồng. Chỉ dùng fork khi nhu cầu thực sự cần quyền kiểm soát độc lập và tổ chức chấp nhận chi phí dài hạn.

## Xác định variation points trước khi mở rộng

Variation point là phần được thiết kế để có thể thay đổi giữa các nhóm mà không làm thay đổi semantics của platform contract. Nếu mọi trường đều có thể bị ghi đè, nền tảng khó bảo đảm hành vi và khó hỗ trợ.

Một variation point tốt cần:

- Đại diện cho khác biệt thực sự có ý nghĩa với consumer.
- Có kiểu dữ liệu và miền giá trị rõ ràng.
- Có default an toàn.
- Có giới hạn theo environment, tier hoặc owner.
- Có semantics ổn định qua các phiên bản.
- Có tài liệu và ví dụ.
- Có thể kiểm thử tự động.
- Có owner chịu trách nhiệm thay đổi contract.

Ví dụ, template service có thể cho developer chọn runtime profile, port, health endpoint và số replica tối đa trong envelope được phép. Nó không nên cho phép nhập tùy ý cluster-admin role, tắt audit hoặc thay toàn bộ logic kiểm tra bảo mật.

### Phân loại variation point

| Nhóm | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Presentation | Tên hiển thị, nhóm menu, tài liệu | Metadata schema và review |
| Workload configuration | CPU, memory, port, health path | Typed schema, default, quota |
| Workflow | Bước kiểm thử hoặc notification bổ sung | Hook có thứ tự và timeout |
| Policy | Điều kiện approval theo service tier | Policy-as-code, owner và test |
| Integration | Provider, webhook, adapter | Interface và credential boundary |
| Runtime behavior | Scaling, rollout, retry | Capability contract và safety envelope |
| Security boundary | Identity, network, secret access | Policy bắt buộc, không cho override tùy tiện |

Không phải variation point nào cũng nên được mở cho mọi developer. Có điểm chỉ platform owner được thay đổi; có điểm service owner được chọn; có điểm cần security approval. Contract phải mô tả quyền chỉnh sửa bên cạnh schema.

## Cấu hình thay vì fork

Configuration-as-data giúp lưu khác biệt dưới dạng dữ liệu được kiểm tra và diễn giải bởi cùng một implementation. Cách này thường dễ review, validate, migrate và audit hơn việc sao chép code.

Ví dụ, thay vì fork template để đổi runtime profile, developer khai báo:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: invoice-api
  owner: team-finance
spec:
  template:
    ref: standard-http-service
    version: 3.2
  runtime:
    profile: web-high-availability
    replicas:
      min: 2
      max: 6
  delivery:
    strategy: rolling
    healthCheck:
      readinessPath: /health/ready
  extensions:
    notifications:
      channel: team-finance-releases
~~~

Đây là manifest khái niệm. Nền tảng cần định nghĩa schema, default, quyền và giới hạn cho từng field. Trường extensions chỉ nên nhận những extension đã được catalog công bố; không nên trở thành một túi key-value không có kiểm soát.

### Typed configuration

Một cấu hình được hỗ trợ cần khai báo:

- Kiểu dữ liệu: string, boolean, integer, duration, enum, list hoặc object.
- Giá trị mặc định.
- Miền giá trị và giới hạn.
- Trường bắt buộc hay tùy chọn.
- Quan hệ phụ thuộc giữa các trường.
- Có thể thay đổi sau khi tạo resource hay chỉ lúc khởi tạo.
- Tác động lên rollout, restart, cost và security.
- Phiên bản schema và quy tắc migration.

Ví dụ, field replica count có thể có min/max phụ thuộc service tier. Field public exposure có thể chỉ được chọn nếu owner có quyền và policy của environment cho phép. Một default không an toàn không được biến thành tùy chọn chỉ vì một nhóm muốn tiện hơn.

### Configuration layering

Nền tảng thường có nhiều lớp cấu hình: platform default, environment policy, team setting, service setting và operation override. Cần quy định thứ tự ưu tiên và những trường không thể bị ghi đè.

Ví dụ:

1. Platform default cung cấp giá trị cơ bản.
2. Environment policy áp đặt giới hạn production.
3. Team profile đặt quota và convention của nhóm.
4. Service config chọn giá trị trong phạm vi được phép.
5. Operation override chỉ áp dụng tạm thời nếu policy cho phép.

Nếu team setting đặt max replicas là 20 nhưng production policy giới hạn 10, effective value phải là 10 hoặc request phải bị từ chối. Không nên để thứ tự merge không rõ ràng khiến một lớp ít tin cậy ghi đè policy bảo vệ.

## Composition: ghép capability thay vì sao chép implementation

Nhiều nhu cầu đặc thù có thể được giải quyết bằng cách kết hợp các capability có sẵn. Một ứng dụng có thể gồm service runtime, message queue, database, secret binding và deployment pipeline. Nếu IDP cho phép khai báo thành phần và quan hệ giữa chúng, nhóm không cần fork một template lớn chỉ để thêm một dependency.

Composition cần xác định:

- Các component type được phép kết hợp.
- Quan hệ dependency và thứ tự provision.
- Ownership và lifecycle của từng component.
- Cách truyền reference giữa các component.
- Điều kiện rollback và decommission.
- Policy được áp dụng ở cấp component và toàn application.
- Ai chịu trách nhiệm khi một component dùng chung cho nhiều workload.

Ví dụ, một service có thể yêu cầu database bằng offering ID và plan, sau đó binding reference được cấp cho workload. Manifest không cần nhúng script tạo database hoặc provider credentials.

Composition tốt giữ component độc lập và tái sử dụng được. Nếu một nhóm phải sao chép toàn bộ implementation chỉ để ghép hai capability, nền tảng có thể thiếu một composition primitive cần được phát triển.

## Extension points cần có hợp đồng rõ ràng

Extension point cho phép bổ sung hành vi tại một vị trí đã được nền tảng thiết kế. Nó cần interface, lifecycle, input/output, quyền và giới hạn thực thi rõ ràng.

Ví dụ extension point có thể gồm:

- Pre-provision validation hook.
- Post-provision notification hook.
- Custom policy evaluator.
- Provider adapter.
- Deployment analysis plugin.
- Catalog metadata provider.
- Secret delivery integration.
- Cost allocation exporter.

Một extension contract nên định nghĩa:

| Thành phần | Nội dung |
|---|---|
| Identifier | Tên ổn định và namespace của extension |
| Contract version | Phiên bản interface mà extension tuân theo |
| Input schema | Dữ liệu extension được nhận |
| Output schema | Kết quả và condition được phép trả về |
| Lifecycle | Load, initialize, execute, health check, shutdown |
| Permissions | API, resource và secret mà extension được truy cập |
| Execution limits | Timeout, CPU, memory, concurrency và retry |
| Failure semantics | Fail open, fail closed, retry hoặc manual intervention |
| Compatibility | Platform version và capability tương thích |
| Ownership | Team duy trì và kênh hỗ trợ |
| Observability | Log, metrics, trace và health signals |
| Deprecation | Quy tắc nâng cấp và thời hạn hỗ trợ |

Extension không được mặc nhiên có quyền của platform process. Nó cần identity riêng hoặc capability được giới hạn theo operation. Nếu extension xử lý dữ liệu nhạy cảm, policy phải xác định dữ liệu nào được gửi ra ngoài ranh giới của nó.

### Hook cần có semantics

Hook trước khi provision có thể từ chối yêu cầu hoặc bổ sung metadata. Hook sau provision có thể gửi notification hoặc đăng ký tài nguyên với một hệ thống khác. Hai hook này có mức ảnh hưởng khác nhau.

Cần quy định:

- Hook có chạy đồng bộ trong critical path không?
- Timeout thì operation bị chặn hay chỉ ghi warning?
- Hook có được retry không?
- Hook có thể tạo side effect không?
- Hook có idempotency key không?
- Kết quả hook có được lưu và audit không?
- Làm thế nào để dừng hoặc thay thế hook lỗi?

Không nên để một notification hook không quan trọng làm toàn bộ provisioning thất bại. Ngược lại, một policy/security hook bắt buộc không được bỏ qua khi timeout. Failure semantics cần được phân loại theo mục đích và mức rủi ro.

## Template overlay và tránh sao chép toàn bộ template

Template là một trong những nơi dễ phát sinh fork. Khi một nhóm cần thêm file, biến môi trường hoặc bước pipeline, họ thường sao chép template gốc rồi sửa trực tiếp. Vài tháng sau, template nền tảng đã được cập nhật nhưng bản sao không nhận được bản vá.

Một template system tốt nên hỗ trợ:

- Parameters có schema.
- Conditional files hoặc fragments.
- Composition từ reusable components.
- Overlay nhỏ theo convention được hỗ trợ.
- Extension hooks có contract.
- Template version và migration guide.
- Ownership và deprecation policy.

### Overlay có giới hạn

Overlay nên mô tả khác biệt so với template gốc, không sao chép toàn bộ template. Ví dụ overlay có thể thêm file cấu hình team, một workflow step đã được hỗ trợ hoặc metadata bổ sung.

Một manifest minh họa:

~~~yaml
apiVersion: platform.example/v1
kind: TemplateInstance
metadata:
  name: risk-service
  owner: team-risk
spec:
  template:
    ref: standard-service
    version: 4.1
  parameters:
    language: go
    runtimeProfile: web-standard
  overlays:
    - ref: company-observability
      version: 2.0
    - ref: team-risk-metadata
      version: 1.3
~~~

Nền tảng cần kiểm tra overlay có tương thích template version hay không, hai overlay có ghi đè cùng file hoặc field không và overlay có sửa vùng được bảo vệ không. Nếu conflict, hệ thống phải báo rõ thay vì âm thầm áp dụng theo thứ tự không xác định.

### Generated repository và nguồn gốc template

Sau khi tạo repository, code được sinh ra có thể trở thành tài sản do team sở hữu. Cần giữ metadata nguồn gốc:

- Template ID và version.
- Generator version.
- Parameters và overlay IDs đã chọn.
- Ngày tạo và owner.
- Schema version.
- Link đến migration guide hoặc update mechanism.

Không nhất thiết mọi thay đổi trong repository phải tự động đồng bộ ngược từ template. Generated code thường được team chỉnh sửa sau khi tạo. Nền tảng cần phân biệt file được quản lý, file do team sở hữu và file có thể được cập nhật bằng patch. Cơ chế update cần tạo diff và cho phép review.

## Quyết định khi nào nhu cầu nên trở thành capability chung

Một yêu cầu tùy biến có thể chỉ phục vụ một nhóm hoặc phản ánh nhu cầu của nhiều nhóm. Platform team cần một quy trình đánh giá để quyết định nên thêm config field, composition primitive, extension point hay capability mới.

Có thể xem xét:

- Số nhóm gặp cùng vấn đề.
- Giá trị và mức độ thường xuyên của use case.
- Khả năng tái sử dụng qua nhiều service hoặc environment.
- Chi phí bảo trì nếu đưa vào core.
- Tác động tới security, reliability và support.
- Có thể giải quyết bằng cấu hình hiện có hay không.
- Có làm phức tạp contract cho mọi consumer không.
- Nhu cầu có ổn định hay chỉ là một yêu cầu ngắn hạn.
- Có owner sẵn sàng đóng góp và duy trì không.

| Dấu hiệu | Hướng xử lý thường phù hợp |
|---|---|
| Chỉ khác một giá trị hợp lệ | Thêm hoặc dùng configuration field |
| Nhiều component cần ghép lại | Composition primitive |
| Một hành vi lặp lại tại điểm đã xác định | Extension point có contract |
| Nhiều nhóm cần cùng capability | Đưa vào platform core/catalog |
| Chỉ một nhóm có yêu cầu đặc thù lâu dài | Team-owned extension với boundary rõ |
| Yêu cầu tạm thời hoặc chưa rõ giá trị | Time-bound exception |
| Cần thay đổi semantics lõi hoặc vòng đời độc lập | Đánh giá fork như sản phẩm riêng |

Không nên thêm mọi yêu cầu vào core. Mỗi variation point làm tăng bề mặt cần tài liệu, kiểm thử, compatibility và hỗ trợ. Nếu một tính năng chỉ có một consumer và tạo nhiều nhánh logic cho mọi người khác, extension riêng có thể là lựa chọn tốt hơn.

## Quy trình tiếp nhận và quản trị yêu cầu tùy biến

Một quy trình rõ giúp tránh việc thay đổi bắt đầu bằng một bản fork rồi mới tìm owner sau đó.

1. **Submit need:** nhóm mô tả vấn đề, user journey và kết quả mong muốn.
2. **Classify:** xác định đây là configuration, composition, extension, plugin, exception hay fork.
3. **Check existing capability:** tìm capability hoặc extension đã có trong catalog.
4. **Assess reuse:** xác định nhóm khác có nhu cầu tương tự và giá trị dùng chung.
5. **Assess risk:** xem tác động security, reliability, cost, support và upgrade.
6. **Choose owner:** platform team, consumer team hay joint ownership.
7. **Design contract:** định nghĩa schema, API, version, permissions và failure semantics.
8. **Prototype and test:** kiểm tra use case, compatibility và giới hạn.
9. **Review and approve:** các owner liên quan review theo mức rủi ro.
10. **Publish:** đăng ký capability/extension trong catalog kèm tài liệu.
11. **Operate:** theo dõi adoption, lỗi, support và compatibility.
12. **Evolve or retire:** nâng cấp, hợp nhất, deprecate hoặc xóa khi không còn phù hợp.

~~~mermaid
flowchart TD
    A["Team submits customization need"] --> B["Classify the variation"]
    B --> C{"Existing supported option?"}
    C -->|Yes| D["Use configuration or composition"]
    C -->|No| E["Assess reuse, risk and ownership"]
    E --> F{"Reusable across teams?"}
    F -->|Yes| G["Design shared capability or extension point"]
    F -->|No| H["Team-owned extension or time-bound exception"]
    G --> I["Contract, security and compatibility review"]
    H --> I
    I --> J["Test and publish in catalog"]
    J --> K["Observe adoption and support cost"]
    K --> L["Evolve, upstream or retire"]
~~~

### Decision record

Với thay đổi ảnh hưởng nhiều nhóm, nên lưu decision record ngắn gồm vấn đề, phương án được chọn, phương án bị loại, lý do, owner, rủi ro, compatibility và thời điểm xem xét lại. Record này giúp người bảo trì sau hiểu vì sao một variation point tồn tại và giới hạn nào không nên bỏ.

## Ownership và trách nhiệm hỗ trợ

Một extension không có owner sẽ trở thành nợ vận hành của platform team. Catalog cần công bố ai chịu trách nhiệm cho code, policy, dependency, security patch và support.

| Thành phần | Owner chính | Trách nhiệm |
|---|---|---|
| Platform core | Platform team | Contract, compatibility, security baseline và release |
| Shared extension | Team được chỉ định hoặc joint owner | Code, test, support và migration |
| Team overlay | Consumer team | Dữ liệu cấu hình, update và lỗi riêng |
| Provider adapter | Integration/platform owner | API compatibility, credential và reconciliation |
| Policy pack | Policy owner/security | Rule, test, exception và review |
| Fork độc lập | Team sở hữu fork | Merge upstream, security patch và release riêng |

Ranh giới hỗ trợ cần nêu rõ platform team bảo đảm contract nào, team sở hữu extension chịu trách nhiệm gì và cách escalation khi lỗi nằm ở ranh giới. Không nên công bố một plugin là supported nếu không có owner trực và cam kết hỗ trợ tối thiểu.

## Versioning và compatibility cho lối tùy biến

Lối tùy biến có vòng đời độc lập với platform core nhưng vẫn phụ thuộc contract. Cần quản lý version cho:

- Platform API và schema.
- Template và generator.
- Overlay và extension package.
- Plugin interface.
- Policy pack.
- Provider adapter.
- Runtime capability.
- Dependency và SDK.

Một manifest extension có thể khai báo:

~~~yaml
apiVersion: platform.example/v1
kind: Extension
metadata:
  id: team-risk/deployment-check
  version: 2.3.0
spec:
  contract:
    name: deployment-policy-hook
    version: 1
  compatibility:
    platform:
      min: 4.2.0
      maxExclusive: 6.0.0
  permissions:
    - release.read
    - deployment.evaluate
  execution:
    timeout: 3s
    maxConcurrency: 20
  owner:
    team: team-risk
    support: "#team-risk-platform"
~~~

Ví dụ chỉ minh họa. Nền tảng cần định nghĩa versioning semantics và cách resolve dependency. Không nên chỉ khai báo range rộng rồi giả định extension tương thích với mọi bản platform nằm trong khoảng đó.

### Compatibility matrix

Catalog hoặc registry nên hiển thị extension version nào tương thích với platform version, runtime, template và provider adapter nào.

| Extension | Platform | Contract | Trạng thái |
|---|---|---|---|
| deployment-check 2.3 | 4.2–5.x | Hook v1 | Supported |
| deployment-check 3.0 | 5.x–6.x | Hook v2 | Preview |
| legacy-notifier 1.4 | 3.x–4.x | Hook v1 | Deprecated |

Ma trận này giúp developer chọn version có hỗ trợ và giúp platform team xác định phạm vi kiểm thử. Nếu extension chỉ tương thích với một phiên bản cũ, catalog cần cảnh báo và cung cấp hướng migration.

## Deprecation và migration

Một extension hoặc variation point có thể cần ngừng hỗ trợ khi contract cũ không còn an toàn, provider API bị loại bỏ hoặc chi phí bảo trì quá cao. Deprecation cần lộ trình và thời hạn, không nên xóa đột ngột.

Một quy trình thường gồm:

1. Công bố lý do và phiên bản bị deprecate.
2. Xác định consumer đang sử dụng qua inventory.
3. Đưa ra phiên bản thay thế hoặc migration guide.
4. Công bố thời hạn hỗ trợ và ngày sunset.
5. Cung cấp tool kiểm tra compatibility hoặc migration khi phù hợp.
6. Theo dõi consumer đã chuyển đổi.
7. Gửi cảnh báo cho owner còn dùng phiên bản cũ.
8. Chặn tạo mới nếu cần, sau đó ngừng hỗ trợ và retire.

Nên phân biệt:

- **Deprecated:** không khuyến nghị dùng cho workload mới, vẫn được hỗ trợ trong thời gian chuyển đổi.
- **Unsupported:** không còn nhận bản vá hoặc hỗ trợ theo cam kết.
- **Retired:** đã bị loại khỏi catalog hoặc registry và không được triển khai mới.
- **Removed:** implementation và đường tương thích đã được xóa theo quy trình.

Migration có thể yêu cầu thay đổi config, cập nhật API hoặc thay extension. Nếu thay đổi có breaking semantics, cần version major hoặc contract version mới và hướng dẫn kiểm thử.

## Quản lý exception và fork

Có những nhu cầu không thể giải quyết bằng variation point hiện có. Nền tảng có thể cho phép exception hoặc fork nhưng phải xác định chi phí và trách nhiệm.

### Exception có thời hạn

Exception phù hợp khi nhu cầu tạm thời hoặc có lý do đặc biệt, ví dụ tích hợp với hệ thống legacy trong thời gian migration. Exception cần:

- Scope cụ thể theo service, environment và capability.
- Lý do và rủi ro được chấp nhận.
- Owner chịu trách nhiệm.
- Approval phù hợp.
- Biện pháp giảm thiểu.
- Ngày hết hạn và điều kiện đóng.
- Kế hoạch chuyển sang capability được hỗ trợ.

Exception hết hạn cần tự động cảnh báo hoặc chặn thao tác mới theo policy. Không nên biến exception thành cấu hình vĩnh viễn không có review.

### Fork như một sản phẩm riêng

Nếu fork thực sự cần thiết, team sở hữu phải chấp nhận:

- Theo dõi upstream và merge bản vá.
- Duy trì build, test, release và artifact provenance.
- Kiểm tra compatibility với platform API.
- Xử lý CVE và dependency update.
- Có tài liệu, runbook và support channel.
- Định nghĩa thời hạn hoặc điều kiện kết thúc fork.
- Không yêu cầu platform team hỗ trợ mọi khác biệt không được công bố.

Fork nên giữ càng ít thay đổi càng tốt. Có thể dùng patch nhỏ hoặc extension package tách biệt thay vì sửa sâu core. Mỗi lần đồng bộ upstream cần có diff review và regression test.

## Security và isolation của extension

Extension có thể chạy trong process của platform, dưới dạng service riêng hoặc sandbox/plugin runtime. Mức cô lập phải tương xứng với quyền và dữ liệu mà extension cần.

Các nguyên tắc:

- Mỗi extension có workload identity riêng.
- Chỉ cấp API scope và resource permission cần thiết.
- Không chia sẻ platform admin credential.
- Giới hạn network egress và secret access.
- Xác minh package signature và provenance.
- Scan dependency và artifact.
- Chạy trong sandbox hoặc process boundary khi cần.
- Giới hạn CPU, memory, timeout và concurrency.
- Audit hành động và version đang chạy.
- Có cơ chế disable hoặc revoke extension khi phát hiện compromise.

Một extension được tải từ registry nội bộ vẫn cần xác minh nguồn gốc. Quyền publish package không tự động đồng nghĩa quyền truy cập production resource. Review code, security test và approval cần dựa trên capability được cấp.

## Testing và chất lượng extension

Extension contract cần có bộ test chung để platform có thể kiểm tra implementation khác nhau theo cùng một cách.

Các lớp test có thể gồm:

| Loại test | Nội dung |
|---|---|
| Schema validation | Input/output, required field, default và boundary |
| Contract test | Extension tuân thủ hook/interface và state semantics |
| Compatibility test | Tương thích platform, template và runtime versions |
| Security test | Scope, identity, secret access và cross-tenant isolation |
| Failure test | Timeout, crash, duplicate invocation và unavailable dependency |
| Performance test | Latency, concurrency và resource consumption |
| Upgrade test | Upgrade extension, rollback và migration config |
| End-to-end test | Portal/CLI tới extension và provider thực tế |

Test cần kiểm tra cả tình huống lỗi. Ví dụ extension timeout ở bước notification không được làm hỏng provisioning nếu contract quy định hook đó là advisory. Ngược lại, policy hook bắt buộc phải fail closed nếu không thể đánh giá.

Nên có conformance suite được chạy khi extension publish và khi platform contract thay đổi. Kết quả cần lưu cùng package version để có thể truy vết.

## Quan sát mức độ tùy biến và chi phí phân mảnh

Nếu chỉ đo số lượng extension, platform team không biết hệ sinh thái đang khỏe hay đang phân mảnh. Cần đo adoption, độ lệch khỏi chuẩn và chi phí bảo trì.

| Chỉ số | Ý nghĩa |
|---|---|
| Configuration adoption | Tỷ lệ nhóm dùng cấu hình chuẩn thay vì fork |
| Extension adoption | Số consumer và workload dùng mỗi extension |
| Fork count | Số fork còn hoạt động và owner tương ứng |
| Custom code ratio | Tỷ lệ code hoặc pipeline riêng so với phần chuẩn |
| Version skew | Mức phân tán version của template, plugin và adapter |
| Upgrade lag | Thời gian consumer chậm nâng cấp sau bản stable |
| Unsupported variation count | Số tùy biến không có contract hoặc owner |
| Exception age | Thời gian exception còn tồn tại |
| Maintenance effort | Giờ công hỗ trợ, merge upstream và xử lý compatibility |
| Failure rate | Tỷ lệ operation lỗi theo extension/version |
| Reuse rate | Số nhóm dùng lại capability đã có |
| Time to adopt | Thời gian một nhóm tích hợp capability chuẩn |

Fork count cao không tự động là xấu nếu các fork có lý do và owner rõ. Nhưng fork tăng nhanh cùng version skew, exception lâu hết hạn và support effort tăng là tín hiệu platform contract chưa đáp ứng nhu cầu hoặc governance chưa hiệu quả.

## Ví dụ: nhóm muốn thêm bước kiểm tra release riêng

Giả sử team-risk cần kiểm tra một policy nội bộ trước khi triển khai service. Ban đầu nhóm định fork pipeline template để thêm script. Platform team đánh giá thấy nhiều nhóm khác cũng có thể cần policy hook nhưng mỗi nhóm có quy tắc khác nhau.

Một lối tùy biến được quản lý:

1. Team-risk gửi yêu cầu mô tả policy, dữ liệu cần đọc và hành động khi vi phạm.
2. Platform team xác nhận nhu cầu phù hợp với một extension point trước deployment.
3. Hai bên định nghĩa hook contract: input là release metadata và artifact digest; output là allow, deny hoặc warning cùng reason code.
4. Extension được cấp identity riêng, chỉ đọc release metadata và không có quyền deploy.
5. Policy pack có version, owner, timeout và compatibility range.
6. Platform orchestrator gọi hook trong release gate.
7. Nếu hook bắt buộc và timeout, release bị giữ ở trạng thái cần đánh giá; nếu chỉ là advisory, release có thể tiếp tục theo policy.
8. Extension được contract test, security test và publish trong catalog.
9. Team-risk duy trì rule riêng; platform team duy trì hook contract và execution runtime.
10. Nếu nhiều nhóm dùng cùng rule, rule được đề xuất upstream thành policy pack dùng chung.

~~~mermaid
sequenceDiagram
    participant Team as Team Risk
    participant Catalog as Extension Catalog
    participant IDP as Release Orchestrator
    participant Hook as Policy Extension
    participant Runtime as Deployment Runtime

    Team->>Catalog: Publish policy extension v2.3
    IDP->>Catalog: Resolve compatible extension
    Catalog-->>IDP: Contract v1, permissions and owner
    IDP->>Hook: Evaluate release metadata
    Hook-->>IDP: Allow / Deny / Warning + reason
    alt Policy allows
        IDP->>Runtime: Continue deployment gate
    else Policy denies
        IDP-->>Team: Block with actionable reason
    end
~~~

Nhóm có thể thay đổi rule trong phạm vi được giao mà không phải fork release pipeline. Platform team có thể nâng cấp runtime và contract với compatibility policy, còn extension owner chịu trách nhiệm nội dung rule.

## Những sai lầm thường gặp

- **Cho phép tùy biến mọi thứ:** contract mất ý nghĩa và không thể bảo đảm hành vi.
- **Fork template để đổi một vài giá trị:** tạo bản sao khó nhận cập nhật.
- **Không có variation point:** developer phải dùng patch hoặc script không chính thức.
- **Extension không có contract:** platform không biết input, output, timeout và failure semantics.
- **Plugin dùng quyền của platform:** một extension lỗi có thể tác động toàn hệ thống.
- **Overlay ghi đè tùy ý:** thay đổi có thể vượt qua security baseline hoặc gây conflict khó hiểu.
- **Không có owner:** lỗi và CVE không có nhóm xử lý.
- **Không version hóa extension:** nâng cấp platform làm integration hỏng ngoài dự kiến.
- **Exception không hết hạn:** đường tạm thời trở thành nhánh riêng vĩnh viễn.
- **Không theo dõi fork và version skew:** chi phí phân mảnh chỉ được phát hiện khi upgrade thất bại.
- **Đưa mọi yêu cầu vào core:** platform trở nên phức tạp và khó sử dụng.
- **Không upstream nhu cầu lặp lại:** nhiều nhóm tự xây cùng một capability.
- **Không có migration path:** deprecation buộc consumer tự tìm cách chuyển đổi.
- **Đánh giá extension chỉ qua happy path:** timeout hoặc crash có thể làm hỏng operation chính.
- **Không phân biệt owner platform và owner extension:** support expectation không rõ ràng.

## Checklist quản lý lối tùy biến

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Need | Vấn đề và kết quả mong muốn có được mô tả rõ không? |
| Classification | Nhu cầu phù hợp với config, composition, overlay, extension, plugin, exception hay fork? |
| Variation point | Điểm mở rộng có ý nghĩa, schema và default an toàn không? |
| Contract | Input/output, version, permission, timeout và failure semantics có rõ không? |
| Configuration | Có thể dùng typed config thay cho sửa code không? |
| Composition | Có thể ghép capability hiện có thay vì sao chép implementation không? |
| Template | Overlay có nhỏ, tương thích và tránh ghi đè vùng bảo vệ không? |
| Ownership | Có owner code, policy, security patch và support không? |
| Governance | Có review reuse, risk, cost và compatibility không? |
| Security | Extension có identity, scope và isolation riêng không? |
| Versioning | Có compatibility matrix, deprecation và migration guide không? |
| Exception | Có scope, approver, mitigation và expiry không? |
| Fork | Có upstream tracking, patch strategy, test và ngân sách bảo trì không? |
| Testing | Có contract, compatibility, security, failure và performance tests không? |
| Observability | Có adoption, fork count, version skew, exception age và support effort không? |
| Evolution | Có quy trình upstream capability dùng chung và retire extension cũ không? |

## Kết luận

Quản lý lối tùy biến giúp IDP đáp ứng nhu cầu khác nhau mà không biến mỗi nhóm thành một nhánh sản phẩm độc lập. Nền tảng cần cung cấp variation points có chủ đích, typed configuration, composition và extension contract rõ ràng. Những khác biệt đặc thù cần có owner, quyền, version, test, observability và vòng đời hỗ trợ.

Đội platform engineering nên xem mỗi yêu cầu tùy biến là một quyết định sản phẩm: dùng capability hiện có, mở rộng contract chung, duy trì extension riêng hay chấp nhận fork với chi phí được xác định. Khi nhu cầu lặp lại được đưa ngược vào capability dùng chung, exception có thời hạn và fork có trách nhiệm, nền tảng có thể tiến hóa cùng các nhóm mà vẫn giữ được khả năng nâng cấp, hỗ trợ và vận hành nhất quán.

