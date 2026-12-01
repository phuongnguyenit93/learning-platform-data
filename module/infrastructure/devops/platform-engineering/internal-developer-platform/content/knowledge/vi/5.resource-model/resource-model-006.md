# Xác định thuộc tính nào người dùng được chọn và thuộc tính do nền tảng quản lý

## 1. Vì sao cần phân định quyền lựa chọn tài nguyên?

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, yêu cầu tài nguyên và triển khai qua các lộ trình chuẩn. Khi người dùng tạo database, môi trường chạy hoặc một workload, họ cần cung cấp một số thông tin để mô tả nhu cầu. Tuy nhiên, nếu biểu mẫu yêu cầu họ chọn quá nhiều chi tiết hạ tầng, họ phải hiểu những quyết định vốn thuộc trách nhiệm của đội nền tảng. Ngược lại, nếu nền tảng khóa mọi lựa chọn, người dùng khó đáp ứng nhu cầu hợp lệ của ứng dụng.

Vì vậy, mô hình tài nguyên cần xác định rõ **thuộc tính nào người dùng được chọn**, **thuộc tính nào nền tảng tự quyết định và quản lý**, và **thuộc tính nào người dùng có thể yêu cầu trong giới hạn chính sách**. Phân định đúng giúp cân bằng khả năng tự phục vụ với bảo mật, độ tin cậy, chi phí và khả năng vận hành.

Trong phạm vi DEVOPS_INTERNAL_DEVELOPER_PLATFORM, tài nguyên có thể là compute, namespace, database, queue, bucket, network, domain, chứng chỉ hoặc một môi trường triển khai. Các tài nguyên này được cấp qua self-service API và workflow, thường dựa trên service catalog, template và các lộ trình chuẩn.

## 2. Ba nhóm thuộc tính trong mô hình tài nguyên

Một mô hình thực tế nên phân biệt ba nhóm thuộc tính thay vì xem mọi trường cấu hình là một lựa chọn tự do.

| Nhóm thuộc tính | Ai quyết định? | Cách thể hiện trong IDP | Ví dụ |
|---|---|---|---|
| Người dùng lựa chọn | Người dùng, trong danh sách được hỗ trợ | Form, API hoặc tham số của template | Tên dịch vụ, owner, môi trường đích, profile tài nguyên |
| Nền tảng quản lý | Đội nền tảng hoặc hệ thống chính sách | Giá trị mặc định, cấu hình ẩn, cấu hình được suy ra hoặc áp dụng tự động | Instance type cụ thể, subnet, encryption key, node pool, giới hạn hệ thống |
| Người dùng yêu cầu có điều kiện | Người dùng đề xuất; policy hoặc người có thẩm quyền quyết định | Tùy chọn có ràng buộc, yêu cầu phê duyệt hoặc quy trình ngoại lệ | Vùng triển khai đặc biệt, dung lượng lớn, backup retention dài, quyền truy cập bổ sung |

Nhóm thứ ba rất quan trọng. Có những quyết định người dùng hiểu rõ nhu cầu nhưng không thể tự ý áp dụng vì ảnh hưởng đến chi phí, bảo mật hoặc năng lực vận hành. Ví dụ, một nhóm có thể yêu cầu database dung lượng lớn hơn profile mặc định, nhưng yêu cầu cần được kiểm tra quota và ngân sách trước khi cấp.

Quyền lựa chọn cũng có thể thay đổi theo vai trò, nhóm, môi trường và phân loại dữ liệu. Một lập trình viên có thể chọn profile cho development, trong khi production chỉ cho phép service owner hoặc người được ủy quyền chọn một số thuộc tính.

## 3. Nguyên tắc quyết định thuộc tính nào người dùng được chọn

### 3.1. Cho người dùng chọn theo nhu cầu và kết quả

Người dùng thường hiểu ứng dụng cần xử lý tải bao nhiêu, môi trường nào cần có, dữ liệu có nhạy cảm không và dịch vụ cần mức độ sẵn sàng nào. Họ không nhất thiết biết cấu hình máy ảo, storage class hay subnet cụ thể phù hợp.

Vì vậy, IDP nên đưa ra lựa chọn theo ý định (intent) hoặc profile có ý nghĩa với công việc:

- `small`, `standard`, `large` để diễn đạt quy mô tài nguyên.
- `development`, `staging`, `production` để diễn đạt mục đích môi trường.
- `internal`, `confidential` để diễn đạt phân loại dữ liệu theo taxonomy của tổ chức.
- `basic`, `high-availability` để diễn đạt mức độ sẵn sàng cần thiết.
- `short-lived`, `long-lived` để diễn đạt vòng đời môi trường.

Những tên này chỉ là ví dụ. Tổ chức cần định nghĩa profile và giải thích giới hạn, chi phí hoặc cam kết tương ứng. Không nên dùng tên có vẻ dễ hiểu nhưng không có hành vi hoặc cấu hình rõ ràng phía sau.

### 3.2. Giới hạn lựa chọn vào các phương án đã hỗ trợ

Một lựa chọn nên xuất hiện trong catalog khi đội nền tảng có thể cấp phát, bảo vệ, quan sát, hỗ trợ và thu hồi nó. Nếu người dùng được nhập tùy ý mọi giá trị, nền tảng khó dự đoán tác động đến quota, chi phí và vận hành.

Ví dụ, thay vì cho người dùng nhập bất kỳ số CPU và RAM nào, IDP có thể cung cấp ba resource profile. Mỗi profile ánh xạ tới cấu hình compute đã được kiểm tra và có quota. Nếu cần cấu hình khác, người dùng gửi yêu cầu ngoại lệ kèm lý do và thông tin workload.

### 3.3. Không yêu cầu người dùng chọn chi tiết không cần thiết

Mỗi trường trong biểu mẫu làm tăng thời gian và khả năng nhập sai. Nếu nền tảng có thể suy ra giá trị từ service metadata, môi trường hoặc policy, hãy tự động điền hoặc ẩn trường đó.

Ví dụ, người dùng chọn `production` và profile `high-availability`. IDP có thể tự chọn node pool phù hợp, topology triển khai, storage class, encryption và cấu hình backup theo policy. Người dùng chỉ cần xem kết quả và các cam kết liên quan.

### 3.4. Cho phép lựa chọn khi nó tạo ra khác biệt có ý nghĩa

Nếu hai lựa chọn tạo ra chi phí, hiệu năng hoặc hành vi vận hành khác nhau mà người dùng có thể đánh giá, việc cho phép lựa chọn có thể hợp lý. Ví dụ, người dùng có thể chọn profile database theo dung lượng hoặc mức tải dự kiến. Tuy nhiên, các tùy chọn phải có mô tả rõ, giới hạn và tác động.

### 3.5. Giữ các ràng buộc bảo vệ ở cấp nền tảng

Những thuộc tính ảnh hưởng đến ranh giới bảo mật, khả năng kiểm toán, tiêu chuẩn vận hành hoặc an toàn của nhiều workload cần được quản lý tập trung. Người dùng có thể xem các thuộc tính đó và biết chúng được áp dụng, nhưng không nhất thiết được sửa.

## 4. Thuộc tính người dùng thường được chọn

Các trường người dùng có thể chọn hoặc khai báo thường mô tả mục đích, quyền sở hữu và nhu cầu của workload.

| Thuộc tính | Lý do người dùng cần khai báo | Cách giới hạn hợp lý |
|---|---|---|
| Tên và mô tả dịch vụ | Định danh và giúp các nhóm nhận biết workload | Quy tắc đặt tên, kiểm tra trùng và ký tự hợp lệ |
| Owner hoặc nhóm sở hữu | Xác định trách nhiệm phát triển và vận hành | Chọn từ directory hoặc nhóm đã đăng ký |
| Loại workload | Chọn lộ trình phù hợp, ví dụ API, worker hoặc scheduled job | Chỉ hiển thị loại workload được hỗ trợ |
| Runtime hoặc phiên bản runtime | Phù hợp với ứng dụng và dependency | Danh sách phiên bản được hỗ trợ, có chính sách deprecation |
| Môi trường đích | Xác định mục đích triển khai | Chỉ cho phép môi trường người dùng có quyền truy cập |
| Resource profile | Diễn đạt nhu cầu compute hoặc storage | Profile được định nghĩa sẵn và có quota |
| Phân loại dữ liệu | Chỉ ra mức độ nhạy cảm để áp dụng kiểm soát | Dùng taxonomy thống nhất, có hướng dẫn và kiểm tra |
| Mức độ quan trọng | Giúp chọn tiêu chuẩn vận hành phù hợp | Danh mục mức độ quan trọng và owner xác nhận |
| Dependency tùy chọn | Khai báo nhu cầu database, queue hoặc storage | Chọn dịch vụ đã được catalog và cho phép dùng |
| Thời hạn môi trường thử nghiệm | Giúp quản lý vòng đời và dọn dẹp | Giới hạn thời lượng, cảnh báo trước khi hết hạn |

Không phải mọi loại tài nguyên đều cần tất cả các trường trên. Ví dụ, một worker xử lý sự kiện có thể cần queue và mức tải dự kiến; một ứng dụng web có thể cần domain và chứng chỉ. Template hoặc lộ trình nên chỉ hỏi thông tin liên quan tới workload.

## 5. Thuộc tính nền tảng nên quản lý

Nền tảng thường quản lý các thuộc tính triển khai cụ thể, bảo mật, mạng, giới hạn hệ thống và vận hành.

| Thuộc tính | Vì sao nền tảng quản lý? | Ví dụ |
|---|---|---|
| Resource mapping | Đảm bảo profile ánh xạ tới cấu hình đã kiểm thử | `standard` được ánh xạ tới CPU, RAM và node pool phù hợp |
| Placement và topology | Duy trì khả năng sẵn sàng và quy tắc phân vùng | Availability zone, node pool, anti-affinity |
| Network boundary | Bảo vệ ranh giới mạng và luồng truy cập | VPC, subnet, route, firewall và network policy |
| Encryption | Thực thi tiêu chuẩn bảo vệ dữ liệu | KMS key, mã hóa at-rest và in-transit |
| Identity của workload | Giới hạn quyền truy cập giữa dịch vụ và tài nguyên | Service account, workload identity và role binding |
| Quota và rate limit | Ngăn sử dụng vượt năng lực hoặc ảnh hưởng nhóm khác | CPU quota, storage quota, API rate limit |
| Backup và recovery policy | Đảm bảo khả năng khôi phục theo mức dịch vụ | Backup schedule, retention và kiểm tra restore |
| Logging và telemetry nền | Cung cấp khả năng quan sát và kiểm toán | Log destination, audit trail, metric pipeline |
| Image và baseline runtime | Giảm rủi ro và duy trì phiên bản được hỗ trợ | Base image đã vá, runtime baseline, admission policy |
| Tagging và cost allocation | Theo dõi chi phí và quyền sở hữu | Cost center, environment tag, billing label |
| Vòng đời tài nguyên | Tránh tài nguyên mồ côi và cấu hình lỗi thời | Expiration, cleanup, deprecation và retirement |

Nền tảng nên công bố những thuộc tính quan trọng mà nó đang quản lý, đặc biệt khi chúng ảnh hưởng đến hiệu năng, chi phí, tính sẵn sàng hoặc quyền truy cập. Người dùng cần hiểu kết quả của lựa chọn profile mà họ đã đưa ra.

## 6. Dùng profile và preset để che giấu độ phức tạp hạ tầng

**Resource profile** là một tập hợp các giá trị mặc định và ràng buộc được đóng gói thành lựa chọn dễ hiểu. Profile giúp người dùng chọn mức nhu cầu mà không phải điều chỉnh hàng chục thuộc tính hạ tầng.

Ví dụ về profile compute:

| Profile | Mục đích | Tài nguyên tham chiếu | Giới hạn gợi ý |
|---|---|---|---|
| `small` | Dịch vụ nhẹ, development hoặc tải thấp | 0,5 vCPU, 1 GiB RAM | Quota thấp, phù hợp thử nghiệm |
| `standard` | Dịch vụ thông thường | 1 vCPU, 2 GiB RAM | Mức mặc định cho workload phổ biến |
| `large` | Dịch vụ cần nhiều tài nguyên hơn | 2 vCPU, 4 GiB RAM | Có thể cần owner xác nhận hoặc quota cao hơn |

Các con số trên chỉ minh họa cách diễn đạt profile; giá trị thật phải được đội nền tảng xác định theo hạ tầng, workload, chi phí và chính sách của tổ chức.

Một profile có thể bao gồm nhiều thuộc tính do nền tảng quản lý:

```yaml
resourceProfile:
  name: standard
  workloadType: http-service
  userInputs:
    owner: team-commerce
    environment: development
    dataClassification: internal
  platformResolved:
    cpu: "1"
    memory: 2Gi
    nodePool: general-purpose
    networkPolicy: application-default
    encryption: enabled
    telemetry: standard
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Điểm quan trọng là tách đầu vào thể hiện nhu cầu của người dùng khỏi cấu hình thực thi do nền tảng suy ra. Khi profile thay đổi, đội nền tảng có thể quản lý phiên bản và thông báo tác động.

## 7. Thuộc tính có điều kiện và quy trình ngoại lệ

Một số thuộc tính không thể mở hoàn toàn cho mọi người dùng nhưng cũng không nên bị khóa trong mọi trường hợp. Hãy thiết kế chúng thành lựa chọn có điều kiện.

Ví dụ:

- **Vùng triển khai:** người dùng chọn vùng trong danh sách được phép; vùng chứa dữ liệu nhạy cảm có thể bị giới hạn theo policy.
- **Dung lượng database:** người dùng chọn profile; yêu cầu vượt quota cần owner và người quản lý chi phí phê duyệt.
- **Backup retention:** profile tiêu chuẩn được áp dụng tự động; thời hạn dài hơn có thể yêu cầu lý do và xác nhận chi phí.
- **Network access:** kết nối nội bộ có thể được tạo theo mẫu; truy cập ra ngoài hoặc giữa vùng tin cậy cần policy kiểm tra.
- **Quyền production:** service owner có thể gửi yêu cầu triển khai, nhưng một số workload cần phê duyệt hoặc kiểm tra bổ sung.

Quy trình ngoại lệ nên yêu cầu thông tin đủ để đánh giá:

1. Thuộc tính hoặc giới hạn cần thay đổi.
2. Lý do nghiệp vụ hoặc kỹ thuật và workload bị ảnh hưởng.
3. Phạm vi, thời hạn và mức tác động dự kiến.
4. Rủi ro về bảo mật, chi phí, dữ liệu và vận hành.
5. Người chịu trách nhiệm, người phê duyệt và kế hoạch quay về cấu hình chuẩn.

Ngoại lệ nên có thời hạn xem xét hoặc hết hiệu lực khi không còn cần thiết. Nếu nhiều nhóm liên tục yêu cầu cùng một ngoại lệ, đội nền tảng cần đánh giá liệu profile hoặc capability chuẩn có cần mở rộng hay không.

## 8. Kiểm tra và áp dụng policy

Việc phân định thuộc tính cần được thực thi ở nhiều điểm trong vòng đời tài nguyên, không chỉ dựa vào biểu mẫu giao diện.

### Khi tiếp nhận yêu cầu

API kiểm tra schema, kiểu dữ liệu, trường bắt buộc, giá trị trong danh sách và quyền của người yêu cầu. Không tin rằng dữ liệu gửi từ portal đã hợp lệ; CLI và API bên ngoài cũng có thể gọi trực tiếp.

### Khi tính toán cấu hình

Policy engine kết hợp đầu vào của người dùng với metadata, môi trường, phân loại dữ liệu, quota và profile. Nền tảng suy ra các thuộc tính được quản lý và kiểm tra xem tổ hợp cấu hình có được phép hay không.

### Trước khi cấp phát hoặc triển khai

Workflow kiểm tra lại quyền và các điều kiện có thể thay đổi theo thời gian, chẳng hạn quota còn lại, phê duyệt production hoặc trạng thái policy. Adapter chỉ nhận cấu hình đã được xác thực và quyền tối thiểu cần thiết.

### Trong khi vận hành

Controller và hệ thống quan sát theo dõi drift, mức sử dụng, quota và thay đổi cấu hình. Nếu phát hiện thuộc tính nền tảng bị thay đổi ngoài luồng, hệ thống áp dụng chính sách đã công bố: tự khôi phục, cảnh báo, chặn hoặc yêu cầu phê duyệt.

Thông báo policy cần nêu trường nào không hợp lệ, giá trị nào được chấp nhận, vì sao bị chặn và cách người dùng tiếp tục. Thông báo như “request denied” mà không có ngữ cảnh sẽ làm giảm khả năng tự phục vụ.

## 9. Ví dụ xuyên suốt: yêu cầu database cho dịch vụ API

Nhóm Commerce tạo dịch vụ `order-status-api` và cần database để lưu trạng thái xử lý.

**Đầu vào do người dùng cung cấp:** service owner, môi trường, phân loại dữ liệu, profile database và dung lượng dự kiến. Nhóm chọn profile `standard`, môi trường `production` và khai báo dữ liệu nội bộ theo taxonomy tổ chức.

**Thuộc tính nền tảng suy ra:** IDP xác định loại database được hỗ trợ, instance class, storage class, subnet riêng, encryption key, backup schedule, monitoring, credential binding và quota. Người dùng không phải chọn từng thông số này.

**Kiểm tra policy:** API xác thực owner và quyền yêu cầu production. Policy engine kiểm tra phân loại dữ liệu, profile, quota và yêu cầu backup. Nếu dung lượng vượt hạn mức, workflow yêu cầu phê duyệt trước khi provisioning.

**Provisioning:** adapter gọi hệ thống database để tạo tài nguyên theo cấu hình đã được resolve. Secrets capability tạo thông tin truy cập hoặc tham chiếu bí mật; network policy giới hạn kết nối từ dịch vụ được phép.

**Đăng ký và vận hành:** IDP ghi nhận dependency, owner, môi trường, profile và liên kết dashboard. Controller theo dõi cấu hình backup, encryption và quota; service owner theo dõi sức khỏe database và chi phí.

| Thuộc tính | Quyết định trong ví dụ | Lý do |
|---|---|---|
| Owner | Người dùng chọn từ danh sách nhóm hợp lệ | Nhóm chịu trách nhiệm dịch vụ |
| Environment | Người dùng chọn `production` nếu có quyền | Xác định mục đích và mức kiểm soát |
| Data classification | Người dùng khai báo theo taxonomy | Cần biết độ nhạy cảm của dữ liệu |
| Database profile | Người dùng chọn `standard` | Diễn đạt nhu cầu mà không phải chọn instance cụ thể |
| Instance class | Nền tảng suy ra từ profile và policy | Chuẩn hóa hiệu năng, chi phí và khả năng hỗ trợ |
| Subnet và network rules | Nền tảng quản lý | Bảo vệ ranh giới mạng |
| Encryption key | Nền tảng quản lý theo policy | Duy trì tiêu chuẩn mã hóa và kiểm toán |
| Backup schedule | Nền tảng áp dụng theo tier; ngoại lệ cần phê duyệt | Cân bằng khả năng khôi phục và chi phí |
| Credential | Hệ thống secrets cấp và xoay vòng | Tránh lộ bí mật và quyền truy cập quá rộng |

## 10. Mô hình dữ liệu: tách request, resolved configuration và observed state

Một mô hình tài nguyên rõ ràng nên phân biệt ba góc nhìn:

- **Request hoặc intent:** những gì người dùng yêu cầu, gồm các lựa chọn và thông tin nghiệp vụ.
- **Resolved configuration:** cấu hình thực thi sau khi IDP áp dụng profile, defaults, policy và quyền.
- **Observed state:** trạng thái tài nguyên thực tế do hệ thống nguồn trả về.

Ví dụ minh họa:

```yaml
resourceRequest:
  service: order-status-api
  owner: team-commerce
  environment: production
  databaseProfile: standard
  requestedStorage: 100Gi

resolvedConfiguration:
  engine: postgres
  instanceClass: db-standard-2
  storageClass: encrypted-general
  network: private-app-network
  backupRetentionDays: 14
  encryption: enabled

observedState:
  status: available
  endpointRef: secret://commerce/order-status-db/endpoint
  backupStatus: healthy
```

Đây là ví dụ khái niệm. Trong triển khai thực tế, endpoint hoặc thông tin nhạy cảm phải được bảo vệ bằng cơ chế secrets và quyền truy cập; không nên lưu giá trị bí mật trực tiếp trong catalog hoặc trạng thái hiển thị rộng rãi.

Việc tách ba lớp giúp trả lời các câu hỏi khác nhau: người dùng đã yêu cầu gì, nền tảng đã quyết định cấu hình nào và hệ thống thực tế đang chạy ra sao. Khi có sai khác, đội nền tảng có thể xác định đó là lỗi trong request, lỗi resolve policy hay drift ở hệ thống nguồn.

## 11. Quản lý thay đổi và vòng đời profile

Profile và thuộc tính do nền tảng quản lý sẽ thay đổi theo công nghệ, giá, yêu cầu bảo mật và năng lực vận hành. Vì vậy, chúng cần có owner, phiên bản và quy trình nâng cấp.

- **Phiên bản hóa:** ghi rõ phiên bản profile hoặc schema mà tài nguyên đã sử dụng.
- **Tương thích:** xác định thay đổi nào không phá vỡ cấu hình cũ và thay đổi nào cần migration.
- **Thông báo:** cho owner biết thay đổi ảnh hưởng đến hiệu năng, chi phí, quyền hoặc thời hạn hỗ trợ.
- **Migration:** cung cấp hướng dẫn hoặc workflow cập nhật tài nguyên cũ.
- **Deprecation:** công bố thời điểm ngừng tạo mới và thời điểm ngừng hỗ trợ profile cũ.
- **Retirement:** khi dịch vụ hoặc môi trường không còn sử dụng, thu hồi tài nguyên, quyền, secrets và metadata theo quy trình an toàn.

Không nên tự động đổi cấu hình tài nguyên đang chạy chỉ vì profile mới có giá trị mặc định khác. Thay đổi có thể ảnh hưởng hiệu năng, dữ liệu hoặc chi phí; cần xác định phạm vi, kiểm thử và kế hoạch rollback.

## 12. Đo lường chất lượng mô hình tài nguyên

Đánh giá mô hình bằng cả trải nghiệm người dùng và khả năng kiểm soát của nền tảng.

| Nhóm đo lường | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Trải nghiệm | Thời gian hoàn tất yêu cầu, số trường phải nhập, tỷ lệ bỏ dở | Người dùng có thể chọn đúng mà không cần hiểu chi tiết hạ tầng không? |
| Tự phục vụ | Tỷ lệ request hoàn tất không cần can thiệp, số yêu cầu hỗ trợ | Profile và mặc định có đáp ứng nhu cầu phổ biến không? |
| Chính sách | Tỷ lệ request bị từ chối, số ngoại lệ, thời gian phê duyệt | Ràng buộc có phù hợp và dễ hiểu không? |
| Tài nguyên | Mức sử dụng CPU/RAM/storage, tỷ lệ overprovisioning | Profile có phù hợp workload thực tế không? |
| Chi phí | Chi phí theo service, owner, environment và profile | Người dùng và đội nền tảng có thấy được chi phí không? |
| Vận hành | Drift, lỗi provisioning, thời gian hội tụ, tài nguyên mồ côi | Nền tảng có duy trì được cấu hình đã cam kết không? |
| Vòng đời | Profile lỗi thời, thời gian migration, tài nguyên chưa retire | Mô hình có được cập nhật và dọn dẹp đều đặn không? |

Nếu người dùng liên tục chọn profile lớn nhất, hãy kiểm tra liệu profile nhỏ hơn có thiếu hiệu năng hay tên gọi và mô tả chưa rõ. Nếu tỷ lệ ngoại lệ cao, có thể catalog đang thiếu một lựa chọn phổ biến. Nếu nhiều tài nguyên bị overprovisioning, hãy xem lại default, giới hạn và khả năng tự động điều chỉnh.

## 13. Những sai lầm thường gặp

- **Cho người dùng nhập mọi thông số hạ tầng:** làm biểu mẫu khó dùng và tăng nguy cơ cấu hình không được hỗ trợ. Hãy cung cấp profile theo nhu cầu.
- **Ẩn mọi thuộc tính nền tảng:** người dùng không hiểu chi phí, giới hạn hoặc hành vi của tài nguyên. Hãy công bố kết quả và các cam kết quan trọng.
- **Dùng profile nhưng không có định nghĩa:** tên `standard` không có ý nghĩa nếu không mô tả tài nguyên, giới hạn và mức hỗ trợ.
- **Cho phép lựa chọn vượt quyền:** giao diện có thể bị bỏ qua bằng API trực tiếp. Hãy kiểm tra quyền và policy ở server side.
- **Không có luồng ngoại lệ:** nhu cầu hợp lệ bị chặn hoặc người dùng tìm cách đi vòng. Hãy có quy trình yêu cầu, phê duyệt và thời hạn rõ.
- **Không phân biệt request với cấu hình thực thi:** khó giải thích nền tảng đã thay đổi hoặc suy ra thuộc tính nào.
- **Không quản lý phiên bản profile:** thay đổi mặc định có thể làm tài nguyên hiện hữu biến đổi ngoài dự kiến.
- **Không theo dõi chi phí và drift:** profile ban đầu có thể không còn phù hợp sau khi workload thay đổi.

## 14. Kết luận

Mô hình tài nguyên của IDP cần trao cho người dùng quyền khai báo nhu cầu, lựa chọn những profile có ý nghĩa và xem kết quả họ nhận được. Nền tảng quản lý các chi tiết triển khai, ranh giới bảo mật, quota, network, encryption, telemetry và vòng đời. Những lựa chọn có ảnh hưởng lớn hoặc vượt giới hạn được xử lý qua policy và quy trình ngoại lệ.

Khi thiết kế một trường trong catalog hoặc self-service API, hãy xác định ai có đủ ngữ cảnh để quyết định, lựa chọn đó tạo ra khác biệt gì, giới hạn nào cần áp dụng, giá trị nào có thể suy ra và ai chịu trách nhiệm duy trì. Tách request, resolved configuration và observed state giúp IDP vừa dễ dùng vừa kiểm soát được tài nguyên trong suốt vòng đời dịch vụ.
