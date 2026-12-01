# Cung cấp khả năng yêu cầu compute, mạng và lưu trữ theo hợp đồng nền tảng

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) được xem là một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một phần quan trọng của sản phẩm đó là khả năng yêu cầu năng lực tính toán (compute), mạng và lưu trữ bằng một hợp đồng nền tảng rõ ràng. Lập trình viên mô tả nhu cầu của dịch vụ; nền tảng kiểm tra yêu cầu, áp dụng chính sách, cấp phát tài nguyên qua các hệ thống hạ tầng và trả lại thông tin để dịch vụ sử dụng.

Chương **Cấp phát hạ tầng** tập trung vào cách biến yêu cầu tài nguyên thành một giao diện self-service có thể dự đoán, kiểm soát và vận hành được. Mục tiêu không phải là để mỗi nhóm tự học cách gọi từng API của nhà cung cấp cloud hay tự cấu hình từng cụm máy chủ. Mục tiêu là cung cấp một tập hợp năng lực đã được chuẩn hóa, có giới hạn và có vòng đời rõ ràng.

## Vì sao cần hợp đồng nền tảng?

Trong một tổ chức, các nhóm phát triển thường cần những tài nguyên giống nhau: CPU và bộ nhớ để chạy ứng dụng, mạng để kết nối các thành phần, lưu trữ để giữ dữ liệu. Nếu mỗi yêu cầu phải đi qua ticket và được xử lý thủ công, thời gian chờ tăng lên, cách cấu hình giữa các nhóm dễ khác nhau và đội vận hành phải lặp lại nhiều thao tác. Nếu trao toàn quyền truy cập hạ tầng cho từng nhóm, tốc độ có thể tăng nhưng rủi ro về bảo mật, chi phí, tuân thủ và độ tin cậy cũng tăng.

Hợp đồng nền tảng tạo ra một ranh giới có chủ đích giữa nhu cầu của ứng dụng và cách hạ tầng được triển khai. Người dùng yêu cầu một năng lực ở mức phù hợp với ứng dụng, chẳng hạn “một dịch vụ nội bộ có hai bản sao, mỗi bản sao có hai vCPU và bốn GiB bộ nhớ”, thay vì phải tự chọn máy ảo, subnet, route, volume, firewall rule và hàng loạt tham số của nhà cung cấp.

Hợp đồng này đem lại bốn lợi ích chính:

- **Dễ sử dụng:** người phát triển làm việc với những khái niệm quen thuộc như cấu hình dịch vụ, môi trường, dung lượng, mức hiệu năng và phạm vi truy cập.
- **Nhất quán:** các yêu cầu cùng loại nhận được cấu hình mặc định, quy tắc đặt tên, cách gắn nhãn và cách vận hành thống nhất.
- **Có kiểm soát:** nền tảng áp dụng quyền truy cập, quota, giới hạn chi phí, phân vùng mạng, mã hóa và các chính sách bắt buộc trước khi cấp tài nguyên.
- **Có thể vận hành:** tài nguyên được ghi nhận, theo dõi, cập nhật và thu hồi theo vòng đời có thể quan sát được.

Một hợp đồng tốt không che giấu mọi chi tiết. Nó che giấu những khác biệt triển khai không cần thiết đối với người dùng, đồng thời công khai những lựa chọn có ảnh hưởng đến bảo mật, chi phí, hiệu năng hoặc độ tin cậy.

## Hợp đồng nền tảng gồm những gì?

Hợp đồng nền tảng là thỏa thuận có cấu trúc giữa người yêu cầu và nền tảng. Nó có thể được thể hiện bằng biểu mẫu trong service catalog, manifest YAML, API hoặc template. Dù hình thức khác nhau, một hợp đồng đầy đủ thường mô tả các phần sau:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Ý định và loại tài nguyên | Người dùng đang yêu cầu năng lực nào? | Dịch vụ chạy liên tục, mạng nội bộ, volume dữ liệu |
| Đầu vào | Người dùng được phép chọn những gì? | Môi trường, số bản sao, CPU, bộ nhớ, dung lượng |
| Mặc định và giới hạn | Giá trị nào được tự điền và biên nào được chấp nhận? | Hai bản sao mặc định; tối đa theo quota của nhóm |
| Chính sách | Điều kiện nào phải được thỏa mãn? | Quyền sở hữu, vùng triển khai, mã hóa, phân loại dữ liệu |
| Kết quả | Nền tảng trả lại thông tin gì? | Endpoint, tên tài nguyên, trạng thái, thông tin tham chiếu |
| Vòng đời | Có thể tạo, cập nhật, mở rộng và xóa như thế nào? | Tăng dung lượng, đổi profile, thu hồi môi trường thử nghiệm |
| Cam kết vận hành | Năng lực được hỗ trợ ở mức nào? | Sao lưu, phục hồi, giám sát, thời gian lưu giữ |

Hợp đồng nên phân biệt rõ **ý định**, **cấu hình người dùng chọn** và **chi tiết do nền tảng quản lý**. Ví dụ, người dùng có thể chọn profile `standard`; nền tảng quyết định profile đó ánh xạ sang loại máy, vùng đặt tài nguyên và cấu hình hệ thống nào. Khi nhà cung cấp thay đổi cách triển khai, nền tảng có thể cập nhật phần ánh xạ mà không buộc mọi nhóm sửa ứng dụng.

Hợp đồng cũng cần định nghĩa cách xử lý đầu vào không hợp lệ. Một yêu cầu vượt quota, chọn vùng không được phép hoặc đòi hỏi dung lượng vượt giới hạn phải nhận được lỗi có thể hành động: trường nào sai, giới hạn hiện tại là gì và người dùng có thể làm gì tiếp theo. Thông báo chung chung như “provision failed” không đủ để tạo trải nghiệm self-service tốt.

## Ba nhóm năng lực hạ tầng

### Compute: năng lực tính toán

Compute cung cấp CPU, bộ nhớ và môi trường thực thi cho tiến trình của ứng dụng. Tùy kiến trúc nền tảng, compute có thể được cung cấp dưới dạng máy ảo, container, workload trên Kubernetes hoặc một dịch vụ runtime được quản lý. Hợp đồng nên mô tả nhu cầu ở mức ổn định qua các lựa chọn như:

- **Profile hoặc class:** chẳng hạn `small`, `standard`, `memory-optimized` hay `batch`. Profile biểu diễn một tập hợp cấu hình và đặc tính vận hành đã được nền tảng kiểm thử.
- **Quy mô:** số bản sao, số vCPU, giới hạn bộ nhớ, hoặc mức mở rộng tối thiểu và tối đa.
- **Môi trường chạy:** hệ điều hành hay runtime được hỗ trợ, kiến trúc CPU, image nền và yêu cầu tương thích.
- **Khả năng phục hồi:** cách phân tán bản sao, chính sách khởi động lại, health check và hành vi khi một instance lỗi.
- **Khả năng mở rộng:** người dùng có thể khai báo số lượng cố định hay ngưỡng tự động mở rộng dựa trên chỉ số được hỗ trợ.

Nền tảng cần phân biệt **request** và **limit** nếu runtime sử dụng hai khái niệm này. Request giúp bộ lập lịch dự trù tài nguyên; limit giới hạn mức sử dụng tối đa của workload. Cấp phát quá thấp có thể khiến ứng dụng thiếu tài nguyên, còn cấp phát quá cao có thể làm giảm mật độ sử dụng cụm và tăng chi phí. Profile chuẩn giúp người dùng bắt đầu nhanh, nhưng vẫn nên cho phép điều chỉnh có kiểm soát khi có dữ liệu tải thực tế.

### Network: năng lực kết nối

Network cho phép các thành phần giao tiếp với nhau và với người dùng hoặc hệ thống bên ngoài. Yêu cầu mạng thường bao gồm nhiều quyết định có ảnh hưởng trực tiếp đến an toàn hệ thống:

- **Phạm vi kết nối:** nội bộ trong một mạng, giữa các mạng, qua VPN hoặc công khai trên Internet.
- **Định danh và phân giải tên:** DNS name, service discovery và cách quản lý địa chỉ.
- **Điểm vào:** ingress, load balancer, cổng và giao thức được hỗ trợ.
- **Điểm ra:** các đích mà workload được phép kết nối, proxy hoặc chính sách egress.
- **Phân đoạn và lọc:** subnet, security group, firewall rule hoặc network policy.
- **Mã hóa đường truyền:** TLS, quản lý chứng chỉ và yêu cầu xác thực giữa các dịch vụ.

Hợp đồng nên cung cấp lựa chọn có ý nghĩa như `internal` và `public`, sau đó ánh xạ chúng sang cấu hình mạng cụ thể. Mặc định nên là phạm vi truy cập hẹp nhất đáp ứng nhu cầu. Một dịch vụ chỉ cần giao tiếp với các dịch vụ nội bộ không nên vô tình nhận endpoint công khai. Khi yêu cầu truy cập công khai, nền tảng có thể yêu cầu chủ sở hữu, phân loại dữ liệu, TLS và chính sách bảo vệ bổ sung.

Không nên coi việc “có địa chỉ IP” là toàn bộ hợp đồng mạng. Người dùng cần biết endpoint nào được cấp, ai có thể truy cập, giao thức nào được phép và cách yêu cầu thay đổi. Nền tảng cần theo dõi cả quan hệ phụ thuộc để khi dịch vụ bị xóa hoặc chuyển môi trường, các cấu hình DNS, route và rule liên quan được xử lý nhất quán.

### Storage: năng lực lưu trữ

Storage giữ dữ liệu trong thời gian dài hơn vòng đời của một tiến trình. Hợp đồng lưu trữ cần phân biệt mục đích sử dụng và đặc tính dữ liệu, bởi mỗi loại lưu trữ có cách truy cập và chi phí khác nhau:

- **Block storage:** cung cấp thiết bị khối cho máy ảo hoặc workload cần filesystem hay cơ chế quản lý dữ liệu riêng.
- **File storage:** cung cấp filesystem dùng chung qua một giao thức được hỗ trợ, phù hợp với nhiều workload cần truy cập cùng cây thư mục.
- **Object storage:** lưu đối tượng theo key hoặc bucket, phù hợp với tệp, bản sao lưu và dữ liệu phi cấu trúc có thể truy cập qua API.

Các tham số thường cần công khai gồm dung lượng, lớp hiệu năng, khả năng mở rộng, chính sách sao lưu, thời gian lưu giữ, mã hóa, quyền truy cập và hành vi khi xóa. Với dữ liệu quan trọng, hợp đồng cần làm rõ mục tiêu phục hồi: **RPO** là lượng dữ liệu tối đa có thể mất tính theo thời gian; **RTO** là thời gian mục tiêu để khôi phục dịch vụ. Có bật sao lưu không đồng nghĩa chắc chắn phục hồi được; quy trình khôi phục phải được kiểm thử và quyền thực hiện phải rõ ràng.

Hợp đồng cũng cần nói rõ vòng đời của dữ liệu khi tài nguyên compute bị xóa. Volume có thể được giữ lại, chuyển quyền sở hữu hoặc xóa cùng workload tùy loại dữ liệu và chính sách. Không nên để hành vi này phụ thuộc vào một mặc định mà người dùng không nhìn thấy.

## Từ yêu cầu đến tài nguyên sẵn sàng

Một quy trình self-service điển hình có thể được chia thành các bước sau:

1. **Chọn năng lực:** lập trình viên tìm trong service catalog hoặc gọi API để chọn loại compute, network và storage đã được nền tảng hỗ trợ.
2. **Khai báo ý định:** người dùng cung cấp tên dịch vụ, môi trường, profile, quy mô, phạm vi mạng và yêu cầu dữ liệu.
3. **Xác thực danh tính và quyền:** nền tảng xác định người yêu cầu, nhóm sở hữu và phạm vi tài nguyên mà danh tính đó được phép tạo hoặc thay đổi.
4. **Kiểm tra hợp đồng:** kiểm tra kiểu dữ liệu, trường bắt buộc, giá trị mặc định, giới hạn, tương thích giữa các lựa chọn và phiên bản schema.
5. **Đánh giá chính sách:** kiểm tra quota, ngân sách, vùng triển khai, quy tắc bảo mật, phân loại dữ liệu và các yêu cầu tuân thủ.
6. **Lập kế hoạch và cấp phát:** bộ điều phối tạo hoặc cập nhật tài nguyên qua adapter đến cloud, cụm máy, hệ thống mạng và hệ thống lưu trữ.
7. **Xác minh kết quả:** nền tảng kiểm tra các điều kiện sẵn sàng, ghi nhận trạng thái và phát hiện những phần cấp phát chưa hoàn tất.
8. **Trả thông tin sử dụng:** người dùng nhận endpoint, định danh tài nguyên, thông tin kết nối được phép chia sẻ và liên kết đến hướng dẫn vận hành.
9. **Quản lý vòng đời:** người dùng theo dõi, thay đổi quy mô, cập nhật cấu hình hoặc yêu cầu thu hồi theo cùng hợp đồng.

Không phải yêu cầu nào cũng hoàn thành đồng bộ trong một lần gọi API. Cấp phát một mạng, một volume và nhiều instance có thể mất thời gian khác nhau. Vì vậy, API thường trả về mã yêu cầu hoặc định danh operation cùng trạng thái ban đầu; người dùng truy vấn trạng thái hoặc nhận sự kiện khi tiến trình hoàn tất. Giao diện phải phân biệt rõ “đã nhận yêu cầu”, “đang cấp phát” và “đã sẵn sàng”.

## Ví dụ về một yêu cầu hạ tầng

Ví dụ dưới đây minh họa cách một nhóm yêu cầu tài nguyên cho dịch vụ nội bộ. Đây là schema minh họa để giải thích cấu trúc hợp đồng; tên trường và giá trị thực tế phải tuân theo API hoặc catalog mà tổ chức triển khai.

```yaml
apiVersion: platform.example/v1
kind: ServiceInfrastructure
metadata:
  name: order-api
  owner: team-commerce
  environment: production
spec:
  compute:
    profile: standard
    replicas: 2
    cpu: "2"
    memory: 4Gi
  network:
    exposure: internal
    allowServices:
      - identity-api
      - inventory-api
  storage:
    - name: order-data
      type: block
      size: 20Gi
      encrypted: true
      backupPolicy: daily
```

Trong ví dụ này, nhóm khai báo hai bản sao của dịch vụ với profile compute `standard`, yêu cầu kết nối nội bộ đến hai dịch vụ khác và một volume block được mã hóa có chính sách sao lưu hằng ngày. Nền tảng cần xác minh nhóm `team-commerce` có quyền quản lý dịch vụ, các dịch vụ được phép kết nối tồn tại và thuộc phạm vi được chấp nhận, quota còn đủ, lớp lưu trữ hỗ trợ chính sách yêu cầu.

Sau khi cấp phát, kết quả có thể được biểu diễn như sau:

```yaml
status:
  phase: Ready
  operationId: op-7f31a
  compute:
    replicasReady: 2
  network:
    endpoint: order-api.internal.example
  storage:
    - name: order-data
      resourceId: storage-42
      phase: Bound
```

Phần `status` là thông tin do nền tảng cập nhật. Người dùng không nên tự sửa trạng thái này để giả lập tài nguyên đã sẵn sàng. Endpoint hoặc `resourceId` chỉ là kết quả minh họa; thông tin xác thực và bí mật kết nối cần được cấp qua cơ chế quản lý secret phù hợp, không nhúng trực tiếp vào manifest hoặc log.

## Kiến trúc phía sau hợp đồng

Để cung cấp trải nghiệm thống nhất, IDP thường có một control plane điều phối các hệ thống hạ tầng bên dưới. Một kiến trúc khái quát gồm:

- **Service catalog và template:** công bố những năng lực được hỗ trợ, mô tả trường đầu vào, mặc định, giới hạn và hướng dẫn sử dụng.
- **API hoặc cổng self-service:** tiếp nhận yêu cầu từ giao diện, CLI, pipeline CI/CD hoặc công cụ tự động hóa.
- **Identity và authorization:** xác thực danh tính, nhóm sở hữu và quyền trên từng tài nguyên.
- **Schema validator và policy engine:** xác thực cấu trúc yêu cầu, kiểm tra quy tắc bảo mật, quota và các điều kiện tổ chức.
- **Orchestrator/controller:** lập kế hoạch, theo dõi trạng thái mong muốn và phối hợp các bước cấp phát có phụ thuộc.
- **Provider adapter:** chuyển hợp đồng chung thành thao tác phù hợp với cloud provider, Kubernetes, hệ thống mạng hoặc nền tảng lưu trữ.
- **State store và audit log:** lưu trạng thái, quan hệ phụ thuộc, lịch sử thay đổi và dấu vết ai đã thực hiện hành động nào.
- **Telemetry:** thu thập sự kiện, log, metric và thời gian xử lý để đội nền tảng theo dõi chất lượng dịch vụ.

Control plane quản lý **trạng thái mong muốn**: người dùng yêu cầu tài nguyên nào và cấu hình ra sao. Các hệ thống hạ tầng thực thi trạng thái đó. Controller có thể định kỳ đối chiếu trạng thái thực tế với trạng thái mong muốn rồi điều chỉnh sai lệch. Cách tiếp cận này giúp xử lý trường hợp một bước cấp phát bị gián đoạn hoặc tài nguyên bị thay đổi ngoài nền tảng.

Provider adapter giúp hợp đồng không phụ thuộc trực tiếp vào một nhà cung cấp. Tuy nhiên, trừu tượng hóa không nên xóa đi khác biệt có ý nghĩa. Nếu một loại storage không hỗ trợ snapshot hoặc một vùng không có loại compute nhất định, nền tảng phải thể hiện giới hạn đó trong catalog và thông báo lỗi. Một lớp API chung chỉ có giá trị khi các cam kết của nó đúng với năng lực thực tế.

## Trạng thái, lỗi và tính lặp an toàn

Cấp phát hạ tầng là quy trình có nhiều bước và có thể gặp lỗi giữa chừng. Hợp đồng cần mô tả cách người dùng quan sát và tiếp tục xử lý:

- **Trạng thái rõ ràng:** ví dụ `Pending`, `Validating`, `Provisioning`, `Ready`, `Updating`, `Deleting` và `Failed`. Tên trạng thái có thể khác nhau, nhưng ý nghĩa và điều kiện chuyển trạng thái phải được định nghĩa.
- **Lỗi có nguyên nhân:** lỗi nên chỉ ra bước thất bại, mã lỗi ổn định, thông tin có thể chia sẻ an toàn và hành động khắc phục phù hợp.
- **Idempotency:** gửi lại cùng một yêu cầu tạo do timeout không nên vô tình tạo thêm tài nguyên trùng lặp. API có thể dùng idempotency key hoặc định danh tài nguyên ổn định để nhận diện lần thử lại.
- **Retry có kiểm soát:** chỉ tự thử lại các lỗi tạm thời; lỗi do quyền, schema hoặc chính sách cần được sửa ở đầu vào. Backoff giúp tránh tạo tải đột biến lên hệ thống phụ thuộc.
- **Xử lý cấp phát một phần:** nếu compute đã được tạo nhưng storage thất bại, orchestrator cần tiếp tục từ trạng thái đã ghi nhận, thực hiện thao tác bù hoặc đưa tài nguyên về trạng thái an toàn theo chính sách.
- **Phát hiện drift:** khi cấu hình thực tế khác trạng thái mong muốn, nền tảng cần xác định có nên tự sửa, cảnh báo hay yêu cầu chủ sở hữu xác nhận.

Người dùng cần có cách truy vấn một operation lâu dài và biết khi nào an toàn để tiếp tục triển khai ứng dụng. Nếu nền tảng trả `202 Accepted`, điều đó chỉ có nghĩa là yêu cầu đã được tiếp nhận; nó không có nghĩa tài nguyên đã sẵn sàng. Tài liệu API và giao diện cần giải thích rõ sự khác biệt này.

## Chính sách bảo vệ và kiểm soát chi phí

Self-service chỉ bền vững khi quyền tự chủ đi cùng các guardrail được thực thi tự động. Những kiểm soát thường gặp gồm:

**Danh tính và quyền sở hữu.** Mỗi tài nguyên cần gắn với một nhóm hoặc chủ sở hữu có trách nhiệm. Quyền tạo, đọc, thay đổi và xóa nên được phân tách theo vai trò và phạm vi môi trường. Quyền quản trị production thường cần điều kiện chặt chẽ hơn môi trường thử nghiệm.

**Quota và giới hạn.** Quota có thể áp dụng theo nhóm, môi trường, vùng hoặc loại tài nguyên. Nền tảng cần cho biết mức sử dụng hiện tại, giới hạn và cách yêu cầu tăng quota. Giới hạn bảo vệ năng lực chung của nền tảng và ngăn một nhóm vô tình chiếm hết tài nguyên.

**Bảo mật mặc định.** Mạng nội bộ, nguyên tắc quyền tối thiểu, mã hóa khi lưu trữ và truyền tải, image đã được phê duyệt, quản lý secret tập trung và audit log là những lựa chọn thường được đưa vào profile chuẩn. Các ngoại lệ nên có chủ sở hữu, lý do và thời hạn xem xét.

**Dữ liệu và khôi phục.** Loại dữ liệu quyết định vùng lưu trữ, mã hóa, thời gian lưu giữ, backup và quyền truy cập. Nền tảng phải nêu rõ phạm vi bảo vệ dữ liệu của từng lớp dịch vụ và không được ngụ ý rằng backup đã được kiểm thử phục hồi nếu chưa có bằng chứng.

**Chi phí và vòng đời.** Hợp đồng nên công bố các thuộc tính ảnh hưởng lớn đến chi phí, chẳng hạn profile compute, dung lượng, lớp hiệu năng, lưu lượng ra ngoài và thời gian tồn tại. Tag hoặc metadata về nhóm, ứng dụng, môi trường và trung tâm chi phí giúp phân bổ chi phí. Với môi trường tạm thời, có thể áp dụng thời hạn tự hết hiệu lực hoặc nhắc chủ sở hữu xác nhận tiếp tục sử dụng.

Guardrail hiệu quả là guardrail có thông điệp dễ hiểu và được đặt ngay trong luồng yêu cầu. Nếu người dùng chỉ biết một yêu cầu bị từ chối sau nhiều phút cấp phát, họ khó tự khắc phục và đội nền tảng lại trở thành nơi nhận ticket.

## Quản lý vòng đời và thay đổi hợp đồng

Tài nguyên hạ tầng thường sống lâu hơn một lần triển khai ứng dụng. Hợp đồng vì thế cần quy định các thao tác sau khi tạo:

- **Cập nhật tại chỗ:** thay đổi cấu hình không cần thay tài nguyên, ví dụ một số metadata hoặc rule được hỗ trợ.
- **Thay thế tài nguyên:** thay đổi có thể yêu cầu tạo tài nguyên mới rồi chuyển workload hoặc dữ liệu sang tài nguyên đó.
- **Mở rộng và thu hẹp:** tăng hoặc giảm replica, CPU, bộ nhớ, dung lượng hay giới hạn kết nối trong phạm vi cho phép.
- **Gia hạn:** xác nhận tiếp tục sử dụng tài nguyên tạm thời hoặc môi trường có thời hạn.
- **Thu hồi:** xóa tài nguyên và xử lý các phụ thuộc, backup, DNS, địa chỉ IP hoặc dữ liệu còn lại theo chính sách.

Không phải mọi thay đổi đều an toàn hoặc không gián đoạn. Hợp đồng nên chỉ ra thay đổi nào được áp dụng trực tiếp, thay đổi nào cần khởi động lại, thay thế tài nguyên hay có nguy cơ mất dữ liệu. Với thao tác phá hủy như xóa volume, cần yêu cầu xác nhận phù hợp và kiểm tra quyền sở hữu.

Schema và profile cũng có vòng đời phiên bản. Khi thay đổi tên trường, ý nghĩa tham số hoặc mặc định, nền tảng cần có quy tắc tương thích, thời gian chuyển đổi và thông báo ngừng hỗ trợ. Một manifest hợp lệ hôm nay không nên âm thầm mang ý nghĩa khác sau khi nền tảng cập nhật. Có thể duy trì nhiều phiên bản API trong một giai đoạn, cung cấp công cụ kiểm tra tương thích và hướng dẫn chuyển đổi.

## Đo chất lượng trải nghiệm cấp phát

Đội nền tảng cần đo cả chất lượng kỹ thuật lẫn trải nghiệm của lập trình viên. Một số chỉ số hữu ích là:

- Thời gian từ lúc gửi yêu cầu đến khi tài nguyên sẵn sàng, phân theo loại tài nguyên và môi trường.
- Tỷ lệ yêu cầu thành công ngay lần đầu và tỷ lệ thất bại theo mã nguyên nhân.
- Tỷ lệ yêu cầu cần can thiệp thủ công hoặc phải mở ticket.
- Số lần thử lại, thời gian chờ ở từng bước và tỷ lệ cấp phát một phần.
- Mức sử dụng quota, tài nguyên nhàn rỗi, chi phí theo nhóm và tài nguyên quá hạn chưa thu hồi.
- Mức độ hài lòng của lập trình viên, khả năng tự tìm tài liệu và thời gian để một nhóm mới có được môi trường hoạt động.

Các chỉ số cần được phân đoạn theo năng lực và loại yêu cầu để xác định nút thắt. Ví dụ, thời gian chờ compute có thể thấp nhưng yêu cầu network thường kéo dài vì cần phê duyệt thủ công. Khi đó, cải thiện chỉ riêng tốc độ API compute sẽ không làm toàn bộ hành trình nhanh hơn. Cần xem xét toàn bộ luồng từ lúc người dùng bắt đầu yêu cầu đến khi họ có thể triển khai và vận hành dịch vụ.

## Nguyên tắc thiết kế một năng lực self-service tốt

Khi thiết kế hoặc đánh giá một hợp đồng cấp phát, hãy kiểm tra các câu hỏi sau:

1. **Người dùng có hiểu lựa chọn không?** Tên profile, phạm vi mạng và lớp lưu trữ cần gắn với đặc tính có thể giải thích, không chỉ là mã nội bộ.
2. **Mặc định có an toàn và hợp lý không?** Giá trị mặc định nên đáp ứng trường hợp phổ biến, đồng thời giảm rủi ro về bảo mật và chi phí.
3. **Giới hạn có thể dự đoán không?** Quota, vùng hỗ trợ, kích thước tối đa và điều kiện phê duyệt phải được công bố trước khi gửi yêu cầu.
4. **Kết quả có thể sử dụng ngay không?** Người dùng cần nhận endpoint, định danh và hướng dẫn kết nối cần thiết mà không phải dò tìm thủ công.
5. **Lỗi có thể tự khắc phục không?** Thông báo lỗi cần chỉ ra nguyên nhân và bước tiếp theo.
6. **Vòng đời có đầy đủ không?** Tạo tài nguyên chỉ là bước đầu; cập nhật, mở rộng, backup, phục hồi và thu hồi cũng phải có quy trình.
7. **Nền tảng có đo được chất lượng không?** Mỗi yêu cầu cần có định danh để truy vết từ API qua orchestrator đến hệ thống hạ tầng.

Một số dấu hiệu cho thấy hợp đồng chưa tốt là: người dùng phải biết tên máy hoặc subnet nội bộ để gửi yêu cầu; mỗi nhóm tự tạo quy tắc bảo mật riêng; không thể biết ai sở hữu tài nguyên; retry có thể tạo tài nguyên trùng; trạng thái `Ready` không phản ánh khả năng sử dụng; hoặc xóa dịch vụ để lại volume và địa chỉ IP không có chủ sở hữu. Những vấn đề này làm tăng gánh nặng vận hành và khiến IDP mất vai trò là sản phẩm self-service.

## Kết luận

Khả năng yêu cầu compute, mạng và lưu trữ theo hợp đồng nền tảng là nền móng của một Internal Developer Platform hữu ích. Hợp đồng chuyển nhu cầu của ứng dụng thành đầu vào có cấu trúc; catalog giúp người dùng khám phá năng lực; policy engine bảo vệ các giới hạn của tổ chức; orchestrator và provider adapter biến yêu cầu thành tài nguyên; còn trạng thái, telemetry và quy trình vòng đời giúp mọi bên biết tài nguyên đang ở đâu và cần làm gì tiếp theo.

Khi ba nhóm năng lực được cung cấp theo cùng một cách nhất quán, lập trình viên có thể tự phục vụ nhanh hơn, còn đội nền tảng giữ được quyền kiểm soát đối với bảo mật, độ tin cậy và chi phí. Chất lượng của năng lực này được đánh giá bằng việc người dùng có thể yêu cầu đúng tài nguyên, hiểu rõ cam kết, sử dụng an toàn và quản lý trọn vòng đời mà không cần hiểu mọi chi tiết của hạ tầng bên dưới.
