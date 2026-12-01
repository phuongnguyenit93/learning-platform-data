# Tách ý định người dùng khỏi chi tiết triển khai của nhà cung cấp

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên yêu cầu dịch vụ và tài nguyên theo những lộ trình chuẩn. Để trải nghiệm self-service có thể phát triển lâu dài, người dùng cần mô tả **dịch vụ cần gì** bằng ngôn ngữ ổn định của nền tảng, còn nền tảng chịu trách nhiệm quyết định **tài nguyên đó được triển khai như thế nào** trên hạ tầng cụ thể.

Sự phân tách này tạo ra một hợp đồng giữa ý định của ứng dụng và cơ chế thực thi. Developer có thể yêu cầu một dịch vụ web nội bộ với profile compute tiêu chuẩn, một cơ sở dữ liệu được quản lý có backup và một phạm vi kết nối giới hạn. Nền tảng ánh xạ yêu cầu đó sang tài nguyên, module IaC, cấu hình mạng, lớp lưu trữ và dịch vụ của nhà cung cấp đang được tổ chức sử dụng.

Mục tiêu là để người dùng làm việc với các khái niệm phản ánh nhu cầu và cam kết vận hành. Các khác biệt triển khai được quản lý ở lớp nền tảng, có kiểm tra khả năng hỗ trợ, chính sách và vòng đời rõ ràng. Một hợp đồng tốt vẫn công khai những lựa chọn có ảnh hưởng đến chi phí, hiệu năng, khả năng phục hồi, vị trí dữ liệu và mức độ phụ thuộc vào nhà cung cấp.

## Ý định người dùng và chi tiết triển khai là hai lớp khác nhau

**Ý định người dùng (user intent)** mô tả kết quả mà người yêu cầu muốn đạt được. Ví dụ: “Tôi cần một dịch vụ nội bộ có hai bản sao, đủ CPU và bộ nhớ cho tải thông thường, có kết nối đến database, lưu dữ liệu bền vững và được backup mỗi ngày.” Ý định này nói về năng lực, chất lượng và ràng buộc mà dịch vụ cần.

**Chi tiết triển khai (provider-specific implementation)** mô tả cách một nền tảng hạ tầng cụ thể cung cấp kết quả đó. Ví dụ: loại instance, managed node pool, subnet, security group, load balancer, loại volume, storage class, database engine, vùng và API của nhà cung cấp. Những lựa chọn này thường thay đổi theo cloud, phiên bản dịch vụ, khu vực hoặc kiến trúc nội bộ.

Hai lớp có liên quan nhưng không nên bị trộn lẫn. Nếu biểu mẫu self-service yêu cầu developer nhập trực tiếp mã instance hoặc tên subnet của một cloud, hợp đồng đã rò rỉ chi tiết triển khai. Khi tổ chức đổi provider hoặc thay đổi cách cấu hình mạng, mọi template và ứng dụng phụ thuộc vào những giá trị đó có thể phải sửa.

| Khía cạnh | Ý định người dùng | Chi tiết triển khai |
| --- | --- | --- |
| Compute | Profile `standard`, số bản sao, mức CPU/bộ nhớ, khả năng mở rộng | Loại máy, node pool, instance family, autoscaling group hoặc cấu hình runtime cụ thể |
| Network | Phạm vi `internal`, `public`, các dịch vụ được phép kết nối | VPC/VNet, subnet, route, firewall/security group, ingress và load balancer cụ thể |
| Storage | Dữ liệu bền vững, dung lượng, hiệu năng, mã hóa, backup và thời gian lưu giữ | Loại disk/volume, storage class, bucket, filesystem, snapshot và backup policy của provider |
| Database | Engine và mức dịch vụ được hỗ trợ, dung lượng, HA, backup, RPO/RTO | SKU/instance class, subnet group, parameter group, replica topology và dịch vụ database cụ thể |
| Identity | Ứng dụng được phép truy cập tài nguyên nào | IAM role, service account, policy document, trust relationship và cơ chế token cụ thể |
| Quan sát | Metric, log, trace và cảnh báo cần có | Agent, collector, workspace, project, sink và cấu hình vendor-specific |

Việc dùng từ ngữ trừu tượng không có nghĩa là loại bỏ mọi tham số kỹ thuật. Nếu một lựa chọn ảnh hưởng trực tiếp đến kết quả, nền tảng cần cho người dùng chọn hoặc công bố nó dưới dạng capability có ý nghĩa. Ví dụ, “cần lưu trữ hiệu năng cao” phải được định nghĩa bằng đặc tính có thể kiểm chứng như throughput hoặc IOPS mục tiêu, thay vì chỉ là một tên profile không có cam kết.

## Vì sao IDP cần tách hai lớp?

**Giảm gánh nặng nhận thức.** Developer tập trung vào dịch vụ, dữ liệu và mức phục vụ cần đạt. Họ không phải hiểu cấu trúc mạng, loại instance hay cú pháp API của từng provider trước khi bắt đầu công việc.

**Giữ hợp đồng ổn định khi hạ tầng thay đổi.** Nền tảng có thể đổi loại máy, module IaC, cách gắn subnet hoặc dịch vụ lưu trữ bên dưới mà không buộc ứng dụng sửa manifest, miễn là cam kết của profile vẫn được đáp ứng.

**Chuẩn hóa chính sách.** Nền tảng có thể áp dụng owner, quota, vùng được phép, mã hóa, backup, tagging và quyền tối thiểu một cách nhất quán. Người dùng không cần tự nhớ từng bước bảo vệ ở mỗi provider.

**Tạo điều kiện quản lý nhiều môi trường.** Cùng một hợp đồng có thể được ánh xạ sang môi trường development, staging và production với các profile, quota hoặc mức bảo vệ khác nhau.

**Cải thiện khả năng vận hành.** Hệ thống có thể theo dõi yêu cầu theo ID ổn định, ánh xạ đến tài nguyên thực, giải thích lỗi và thu hồi tài nguyên theo vòng đời thống nhất.

**Hỗ trợ lựa chọn kiến trúc có chủ đích.** Nền tảng có thể cung cấp một số profile được kiểm thử, nêu rõ nơi chúng được hỗ trợ và khi nào người dùng cần chọn một capability chuyên biệt.

## Thiết kế hợp đồng biểu diễn ý định

Hợp đồng nên thể hiện các nhu cầu ở mức phù hợp với người sử dụng nền tảng. Một mô hình thường có các nhóm thông tin sau:

| Nhóm thông tin | Nội dung nên mô tả |
| --- | --- |
| Danh tính và ownership | Tên dịch vụ, nhóm sở hữu, môi trường, hệ thống hoặc sản phẩm liên quan |
| Loại năng lực | Web service, worker, database, object storage, network endpoint hoặc tài nguyên khác |
| Quy mô | Số bản sao, profile compute, dung lượng, giới hạn và ngưỡng mở rộng |
| Kết nối | Phạm vi truy cập, dịch vụ được phép gọi, giao thức và yêu cầu mã hóa |
| Dữ liệu | Loại dữ liệu, mức nhạy cảm, thời gian lưu giữ, backup và phục hồi |
| Mức dịch vụ | Availability, khả năng phục hồi, RPO/RTO, hiệu năng hoặc các giới hạn được hỗ trợ |
| Chính sách | Vùng triển khai, quota, budget, tier, nhãn chi phí và điều kiện phê duyệt |
| Vòng đời | Tạo, cập nhật, mở rộng, thay thế, gia hạn và thu hồi |

Hợp đồng cần phân biệt trường bắt buộc, giá trị mặc định, lựa chọn tùy chọn và trường chỉ đọc. Các trường do nền tảng quản lý như resource ID, provider ID, trạng thái provisioning và thông tin quan sát không nên bị người dùng sửa như đầu vào thông thường.

Một ví dụ khai báo ý định:

```yaml
apiVersion: platform.example/v1
kind: ApplicationEnvironment
metadata:
  name: order-api
  owner: team-commerce
  environment: production
spec:
  compute:
    profile: standard
    replicas:
      min: 2
      max: 6
  network:
    exposure: internal
    allowedConsumers:
      - identity-api
      - checkout-api
  database:
    serviceClass: managed-relational
    availability: zone-resilient
    storage: 100Gi
    backup:
      frequency: daily
      retention: 14d
  data:
    classification: confidential
    encryption: required
```

Đây là schema minh họa để giải thích ý tưởng, không phải API đã triển khai. Tên `standard`, `zone-resilient` hay `managed-relational` phải được định nghĩa bằng capability và tiêu chí cụ thể trong catalog. Ví dụ, profile `standard` có thể quy định khoảng CPU/bộ nhớ, giới hạn scale, loại runtime được hỗ trợ và phạm vi availability.

Hợp đồng cũng cần mô tả các giá trị mà nền tảng sẽ trả lại. Ví dụ:

```yaml
status:
  phase: Ready
  requestId: req-82d1
  resources:
    compute:
      logicalId: order-api-runtime
      phase: Ready
    database:
      logicalId: order-api-db
      phase: Ready
  endpoints:
    internal: order-api.internal.example
  capabilities:
    backup: enabled
    encryptionAtRest: enabled
```

Phần `status` là dữ liệu quan sát được do nền tảng cập nhật. Thông tin endpoint, resource ID và capability thực tế chỉ được công bố sau khi hệ thống xác minh. Secret và credential được cấp qua hệ thống quản lý danh tính hoặc secret chuyên dụng; không đặt chúng trong manifest hoặc status.

## Ánh xạ ý định sang tài nguyên cụ thể

IDP hoặc control plane thường dùng một lớp ánh xạ để chuyển hợp đồng chung thành kế hoạch triển khai. Lớp này có thể gồm catalog capability, profile, policy engine, provider adapter, module IaC và controller quản lý vòng đời.

Một quy trình ánh xạ điển hình:

1. **Đọc hợp đồng:** xác định loại năng lực, owner, môi trường, profile, quy mô và ràng buộc.
2. **Kiểm tra schema:** xác thực kiểu dữ liệu, trường bắt buộc, giá trị hợp lệ và phiên bản API.
3. **Tra cứu capability:** tìm profile và dịch vụ hạ tầng có thể đáp ứng yêu cầu ở vùng hoặc môi trường đã chọn.
4. **Đánh giá chính sách:** kiểm tra quyền, quota, budget, phân loại dữ liệu, mã hóa, backup và vùng triển khai.
5. **Chọn implementation:** chọn provider adapter, module IaC hoặc dịch vụ được quản lý tương ứng.
6. **Tạo plan:** tính toán tài nguyên và phụ thuộc cần thay đổi; đưa ra phê duyệt nếu chính sách yêu cầu.
7. **Thực thi:** gọi API provider hoặc workflow IaC bằng danh tính máy có quyền giới hạn.
8. **Xác minh:** kiểm tra tài nguyên, cấu hình, kết nối và cam kết đã yêu cầu.
9. **Công bố kết quả:** lưu liên kết giữa logical resource và physical resource, cập nhật trạng thái và trả đầu ra cho người dùng.

Sơ đồ khái quát:

```mermaid
flowchart TD
    U[Developer khai báo ý định] --> C[Hợp đồng tài nguyên chuẩn]
    C --> V[Schema validation]
    V --> P[Policy, quota và budget]
    P --> R[Capability registry và profile]
    R --> M[Implementation mapping]
    M --> A[Provider adapter hoặc IaC module]
    A --> H[Cloud / hạ tầng cụ thể]
    H --> Q[Kiểm tra tài nguyên thực tế]
    Q --> S[Logical resource và status]
    S --> U
```

Capability registry cần lưu thông tin profile hỗ trợ ở đâu, các giới hạn, phiên bản implementation, đặc tính vận hành, chi phí tương đối và các phụ thuộc. Adapter chuyển những khái niệm của hợp đồng thành tham số provider. Module IaC thực hiện các thay đổi được quản lý bằng mã. Các thành phần này nên được kiểm thử và phát hành theo phiên bản để thay đổi mapping có thể được xem xét, thử nghiệm và rollback.

## Ví dụ ánh xạ cùng một ý định qua các môi trường

Giả sử developer yêu cầu một database quan hệ có backup hằng ngày và mã hóa khi lưu trữ. Hợp đồng có thể giữ nguyên giữa các môi trường, trong khi nền tảng áp dụng profile khác nhau:

| Thuộc tính ý định | Development | Staging | Production |
| --- | --- | --- | --- |
| Service class | `managed-relational` | `managed-relational` | `managed-relational` |
| Quy mô | Nhỏ, một instance | Gần với tải kiểm thử | Profile theo tải dự kiến và giới hạn đã duyệt |
| Availability | Theo khả năng môi trường | Có thể kiểm thử failover | Mức dự phòng đã cam kết |
| Backup | Theo chính sách dữ liệu thử nghiệm | Backup để diễn tập phục hồi | Lịch và retention theo phân loại dữ liệu |
| Network | Chỉ truy cập từ namespace dev | Chỉ truy cập từ ứng dụng kiểm thử | Private network và consumer được phê duyệt |
| Mã hóa | Bắt buộc theo baseline | Bắt buộc | Bắt buộc, có kiểm soát khóa theo policy |
| Quota và budget | Giới hạn thấp | Giới hạn theo kế hoạch kiểm thử | Hạn mức được duyệt và theo dõi chi phí |

Ở mỗi môi trường, implementation có thể sử dụng loại dịch vụ hoặc cấu hình khác nhau. Điều quan trọng là profile phải đáp ứng cùng các cam kết mà hợp đồng công bố. Nếu development không hỗ trợ một tính năng production, catalog phải nói rõ điều đó để người dùng không nhầm lẫn rằng hai môi trường có tính tương đương hoàn toàn.

## Capability, profile và giới hạn trừu tượng hóa

Một lớp trừu tượng tốt cần được xây dựng từ capability có thể kiểm chứng, không phải chỉ đổi tên các tham số của provider. Profile nên mô tả kết quả và giới hạn mà nền tảng có thể đảm bảo.

Ví dụ, `compute.standard` có thể công bố:

- Khoảng CPU và bộ nhớ được cấp hoặc được yêu cầu.
- Số bản sao tối thiểu/tối đa và cách scale.
- Loại workload, runtime và kiến trúc được hỗ trợ.
- Mức availability hoặc cơ chế phân tán instance.
- Giới hạn quota, vùng triển khai và chi phí tương đối.
- Thời gian provisioning mục tiêu nếu có dữ liệu và cam kết phù hợp.

Profile `storage.durable` có thể công bố dung lượng, lớp hiệu năng, mã hóa, backup, retention, khả năng snapshot và cách xử lý khi xóa. Những đặc tính không được hỗ trợ cần được nêu rõ. Không nên dùng cùng một tên profile cho hai implementation có cam kết khác nhau đáng kể.

Có ba mức di động cần phân biệt:

1. **Di động về giao diện:** cùng một hợp đồng hoặc API có thể được sử dụng ở nhiều provider.
2. **Di động về ngữ nghĩa:** cùng một lựa chọn có ý nghĩa và cam kết tương đương giữa các provider.
3. **Di động về vận hành:** vòng đời, backup, phục hồi, quan sát, hiệu năng và quy trình sự cố có thể được duy trì tương đương.

Một hệ thống có thể đạt mức di động về giao diện mà chưa đạt mức ngữ nghĩa hoặc vận hành. Ví dụ, hai provider đều có trường `availability: zone-resilient`, nhưng topology, cách xử lý sự cố và phạm vi vùng có thể khác nhau. Catalog cần giải thích khác biệt đó và không quảng cáo mức di động vượt quá khả năng thực tế.

Không nên trừu tượng hóa theo mẫu số chung thấp nhất nếu điều đó làm mất các năng lực quan trọng. Có thể cung cấp một profile chuẩn cho trường hợp phổ biến và capability mở rộng cho yêu cầu đặc thù. Khi ứng dụng phụ thuộc vào một tính năng chuyên biệt của provider, hợp đồng nên biểu diễn dependency đó rõ ràng để người dùng hiểu chi phí chuyển đổi và mức lock-in.

## Capability negotiation và xử lý trường hợp không hỗ trợ

Không phải provider hoặc vùng triển khai nào cũng có mọi capability. Trước khi nhận yêu cầu, nền tảng cần xác định implementation có đáp ứng được hợp đồng hay không.

Một cơ chế capability negotiation có thể kiểm tra:

- Loại tài nguyên và profile có sẵn trong provider/vùng đã chọn.
- Phiên bản API, module IaC hoặc runtime tương thích.
- Các tính năng bắt buộc như encryption, backup, multi-zone hoặc private endpoint.
- Giới hạn dung lượng, throughput, số bản sao, quota và số lượng kết nối.
- Điều kiện chính sách, phân loại dữ liệu và nơi dữ liệu được phép lưu.
- Các phụ thuộc cần tồn tại trước khi cấp phát.

Nếu capability bắt buộc không được hỗ trợ, nền tảng nên từ chối trước khi thực thi và trả về lý do cụ thể cùng lựa chọn khả thi. Ví dụ: “Vùng A không hỗ trợ profile `zone-resilient` cho database class này; chọn vùng B hoặc profile được hỗ trợ khác.”

Không được âm thầm hạ cấp một thuộc tính quan trọng. Nếu người dùng yêu cầu mã hóa hoặc backup bắt buộc, implementation không đáp ứng điều kiện đó phải bị từ chối. Với thuộc tính tùy chọn, nền tảng có thể đề xuất thay thế nhưng cần công bố khác biệt và yêu cầu xác nhận nếu nó làm thay đổi chi phí, hiệu năng hoặc mức bảo vệ.

## Chính sách, bảo mật và chi phí ở lớp ý định

Tách ý định khỏi provider tạo ra một điểm tốt để áp dụng guardrail trước khi triển khai. Policy engine có thể đánh giá hợp đồng dựa trên danh tính người dùng, owner, môi trường, loại dữ liệu, profile, vùng và budget.

**Identity và ownership.** Mọi yêu cầu phải có owner chịu trách nhiệm. Nền tảng xác thực người yêu cầu và kiểm tra quyền tạo, đọc, thay đổi hoặc xóa tài nguyên. Danh tính thực thi của provider adapter hoặc IaC runner cần được tách khỏi danh tính người dùng và chỉ có quyền tối thiểu.

**Phân loại dữ liệu và vùng.** Hợp đồng có thể khai báo `classification` hoặc residency requirement. Policy xác định vùng/provider được phép và cách mã hóa, truy cập, lưu giữ. Không nên để người dùng tự chọn một vùng ngoài phạm vi tuân thủ chỉ vì vùng đó xuất hiện trong danh sách provider.

**Quota và chi phí.** Profile nên có chi phí tương đối hoặc cách ước tính trước khi người dùng gửi yêu cầu. Quota có thể áp dụng theo owner, môi trường, loại tài nguyên và vùng. Tag hoặc metadata chuẩn về nhóm, dịch vụ, môi trường và cost center cần được gắn vào tài nguyên thực tế.

**Mã hóa và secret.** Yêu cầu mã hóa cần được ánh xạ đến cơ chế phù hợp của provider và được xác minh sau cấp phát. Secret không nên được đưa vào tham số manifest công khai hoặc log; hệ thống cấp quyền truy cập bằng danh tính workload hoặc secret reference.

**Backup và phục hồi.** Một trường `backup: daily` chỉ có ý nghĩa khi được ánh xạ thành lịch backup, retention, nơi lưu bản sao, quyền phục hồi và quy trình kiểm thử. RPO/RTO cần được định nghĩa theo capability và xác minh bằng hoạt động vận hành thực tế.

Policy cần được kiểm tra cả ở điểm vào và điểm thực thi. Hợp đồng hợp lệ khi gửi chưa bảo đảm provider vẫn có quota hoặc capability tại thời điểm apply. Lớp thực thi phải kiểm tra lại các điều kiện có thể thay đổi và trả lỗi có cấu trúc.

## Vòng đời của logical resource và physical resource

Nền tảng cần phân biệt định danh logic mà người dùng tham chiếu với định danh vật lý của provider.

- **Logical resource ID:** định danh ổn định trong IDP, dùng để tra cứu owner, hợp đồng, trạng thái và lịch sử.
- **Physical resource ID:** định danh tài nguyên thực tế như ARN, resource URI, volume ID, database instance ID hoặc ID của hệ thống đích.
- **Mapping record:** liên kết logical ID với một hoặc nhiều physical ID, provider, vùng, phiên bản implementation và thời điểm thay đổi.

Một logical database có thể được thay thế bằng một physical database mới khi nâng cấp hoặc di chuyển. Nếu người dùng chỉ phụ thuộc vào logical ID và endpoint hợp đồng, nền tảng có thể quản lý quá trình chuyển đổi mà không yêu cầu ứng dụng lưu provider ID. Tuy nhiên, việc thay thế phải tuân thủ tương thích dữ liệu, downtime, backup, replication và kế hoạch rollback.

Vòng đời nên hỗ trợ:

1. **Create:** kiểm tra hợp đồng, tạo logical ID, ánh xạ implementation và cấp phát tài nguyên.
2. **Read/observe:** trả trạng thái mong muốn, trạng thái thực tế, endpoint, capability và thông tin owner.
3. **Update:** phân loại thay đổi có thể áp dụng tại chỗ và thay đổi cần thay thế tài nguyên.
4. **Scale:** thay đổi quy mô theo giới hạn profile, quota và policy.
5. **Migrate:** chuyển provider, vùng hoặc implementation có kiểm soát, giữ mapping và lịch sử.
6. **Delete/decommission:** kiểm tra phụ thuộc, backup, retention và quyền trước khi thu hồi tài nguyên.

Không phải mọi thay đổi provider đều trong suốt. Nếu đổi implementation làm thay đổi endpoint, hiệu năng, tính sẵn sàng hoặc cách phục hồi, nền tảng phải công bố tác động và điều kiện chuyển đổi. Với dữ liệu quan trọng, cần có kế hoạch migration và kiểm thử phục hồi trước khi xóa tài nguyên cũ.

## Desired state, observed state và drift

Hợp đồng mô tả desired state: người dùng yêu cầu năng lực và cấu hình nào. Provider API, controller và hệ thống quan sát cung cấp observed state: tài nguyên hiện tại thực sự ra sao. Nền tảng cần so sánh hai trạng thái và xác định cách xử lý khác biệt.

Ví dụ, hợp đồng yêu cầu mã hóa khi lưu trữ và backup hằng ngày. Sau provisioning, controller phải kiểm tra cấu hình thực tế có bật mã hóa và backup policy đã được gắn. Nếu một thao tác ngoài quy trình tắt backup, nền tảng phát hiện drift và quyết định cảnh báo, tự khôi phục hoặc yêu cầu owner xác nhận tùy mức rủi ro.

Không phải drift nào cũng nên tự sửa. Thay đổi do sự cố hoặc can thiệp khẩn cấp có thể cần được đánh giá trước khi reconcile. Cần ghi lại nguồn thay đổi, người thực hiện, thời gian, tác động và quyết định cuối cùng. IDP nên hiển thị trạng thái tổng hợp cùng liên kết đến controller hoặc công cụ IaC có thẩm quyền.

## Xử lý lỗi ánh xạ và provisioning

Các lỗi có thể xuất hiện ở nhiều giai đoạn:

| Giai đoạn | Ví dụ lỗi | Phản hồi nên có |
| --- | --- | --- |
| Schema validation | Trường profile sai kiểu hoặc thiếu owner | Tên trường, giá trị hợp lệ và cách sửa |
| Capability lookup | Provider/vùng không hỗ trợ tính năng bắt buộc | Capability thiếu, phạm vi không hỗ trợ và lựa chọn khả thi |
| Policy evaluation | Vượt quota, sai vùng hoặc vi phạm phân loại dữ liệu | Policy ID, lý do từ chối và quy trình xin ngoại lệ nếu có |
| Plan | Phụ thuộc không tồn tại hoặc thay đổi phá hủy | Kế hoạch thay đổi, tác động và yêu cầu phê duyệt |
| Provider execution | Timeout, throttling, quota provider hoặc lỗi API | Operation ID, mã lỗi ổn định, retryability và trạng thái tài nguyên |
| Verification | Cấu hình thực tế không đáp ứng cam kết | Thuộc tính chưa đạt, bằng chứng kiểm tra và hành động khắc phục |
| Lifecycle | Không thể xóa do phụ thuộc hoặc retention | Tài nguyên phụ thuộc, owner và điều kiện thu hồi |

Provisioning thường là thao tác bất đồng bộ. API có thể trả `202 Accepted` cùng operation ID, sau đó cập nhật trạng thái `Validating`, `Planning`, `Provisioning`, `Verifying`, `Ready` hoặc `Failed`. Gửi lại yêu cầu sau timeout cần có idempotency key hoặc logical ID ổn định để tránh tạo tài nguyên trùng.

Nếu cấp phát một phần, mapping record và state của công cụ thực thi phải cho biết tài nguyên nào đã được tạo. Workflow cần tiếp tục an toàn, thực hiện thao tác bù hoặc đánh dấu cần can thiệp theo chính sách. Không nên xóa tùy tiện tài nguyên đã tạo nếu có thể chứa dữ liệu hoặc được workload khác sử dụng.

## Tránh rò rỉ chi tiết provider vào hợp đồng

Một số dấu hiệu cho thấy lớp ý định đang bị phụ thuộc quá nhiều vào implementation:

- Developer phải chọn instance family, subnet ID, security group ID hoặc tên volume class cụ thể để gửi yêu cầu thông thường.
- Template chứa account ID, project ID, resource ARN hoặc tên vùng được hard-code mà không có lý do nghiệp vụ.
- Tên profile giống nhau nhưng có ý nghĩa khác nhau giữa các provider và không có mô tả capability.
- Module IaC được công bố trực tiếp với hàng chục tham số provider mà không có lớp mặc định hoặc giới hạn.
- Đổi provider làm thay đổi manifest của mọi dịch vụ dù nhu cầu và cam kết không thay đổi.
- Nền tảng tuyên bố portable nhưng không kiểm tra sự khác nhau về backup, networking, availability hoặc hiệu năng.

Không phải mọi chi tiết provider đều cần che giấu. Người dùng chuyên sâu có thể cần lựa chọn chuyên biệt hoặc khả năng mở rộng. Hãy đưa những lựa chọn này vào phần cấu hình nâng cao, yêu cầu quyền phù hợp, ghi rõ phạm vi hỗ trợ và thể hiện rõ dependency vào provider. Điều quan trọng là đường self-service phổ biến vẫn dễ hiểu, có mặc định an toàn và không buộc mọi developer trở thành chuyên gia hạ tầng.

## Cách xây dựng và duy trì lớp ánh xạ

Lớp ánh xạ là sản phẩm kỹ thuật của đội nền tảng và cần được quản lý như mã nguồn quan trọng:

1. **Bắt đầu từ nhu cầu phổ biến:** phỏng vấn nhóm phát triển, xem hành trình thực tế và xác định capability có giá trị cao.
2. **Định nghĩa hợp đồng:** đặt tên theo mục đích, mô tả đầu vào, đầu ra, mặc định, giới hạn, cam kết và vòng đời.
3. **Xác định capability:** ghi rõ provider/vùng hỗ trợ, tính năng bắt buộc, giới hạn, chi phí và các khác biệt.
4. **Viết adapter/module:** chuyển hợp đồng sang implementation, quản lý phiên bản, quyền thực thi và state.
5. **Kiểm thử mapping:** kiểm tra schema, policy, plan, apply, verification, failure path và delete trong môi trường thử nghiệm.
6. **Công bố trong catalog:** hiển thị profile, mức hỗ trợ, ví dụ, điều kiện sử dụng và người sở hữu.
7. **Theo dõi sau phát hành:** đo tỷ lệ thành công, lỗi theo provider, drift, thời gian cấp phát, chi phí và phản hồi developer.
8. **Nâng cấp có tương thích:** version hóa schema và implementation, thông báo thay đổi, hỗ trợ migration và loại bỏ phiên bản cũ theo lộ trình.

Thay đổi mapping cần có kiểm thử hồi quy để bảo đảm các hợp đồng đang sử dụng vẫn đáp ứng cam kết. Khi thay đổi có thể ảnh hưởng dữ liệu, mạng hoặc tính sẵn sàng, cần kiểm tra migration và kế hoạch rollback trước khi áp dụng cho production.

## Đo chất lượng của lớp trừu tượng hóa

Đội nền tảng cần đo xem lớp hợp đồng có giúp developer hoàn thành công việc và giữ được cam kết hay không. Một số chỉ số hữu ích:

- Tỷ lệ yêu cầu được xử lý qua hợp đồng chuẩn mà không cần tham số provider-specific.
- Tỷ lệ provisioning thành công ngay lần đầu theo profile, provider và vùng.
- Thời gian từ khi gửi yêu cầu đến khi tài nguyên được xác minh sẵn sàng.
- Tỷ lệ yêu cầu bị từ chối vì capability không hỗ trợ hoặc policy không đạt.
- Số lượng ngoại lệ và thao tác thủ công cần thiết cho từng profile.
- Tỷ lệ drift và thời gian phát hiện/khắc phục drift.
- Chi phí thực tế theo logical resource, profile, owner và môi trường.
- Tỷ lệ thay đổi implementation không cần sửa hợp đồng hoặc ứng dụng.
- Mức độ hài lòng và khả năng tự phục vụ của developer.

Không nên xem số lượng provider được hỗ trợ là thước đo duy nhất. Hỗ trợ nhiều provider nhưng không bảo đảm ngữ nghĩa, vận hành hoặc khả năng phục hồi có thể làm tăng độ phức tạp và giảm độ tin cậy. Nên ưu tiên số capability có cam kết rõ, được kiểm thử và được sử dụng thực tế.

## Kết luận

Tách ý định người dùng khỏi chi tiết triển khai của nhà cung cấp là nền tảng để IDP cung cấp self-service nhất quán. Developer mô tả nhu cầu và cam kết cần đạt; catalog và hợp đồng xác định capability, mặc định và giới hạn; policy engine kiểm tra quyền và guardrail; lớp ánh xạ chọn provider adapter hoặc module IaC; hệ thống thực thi cấp phát và trả trạng thái để nền tảng xác minh.

Lớp trừu tượng hóa chỉ có giá trị khi các profile phản ánh năng lực thật, khác biệt giữa provider được công bố và vòng đời được quản lý. Khi logical resource ID, mapping record, desired state và observed state được liên kết rõ ràng, nền tảng có thể thay đổi implementation có kiểm soát trong khi developer tiếp tục làm việc với hợp đồng ổn định và dễ hiểu.
