# Thu thập thiết bị mạng qua SNMP khi cần

Một ứng dụng có thể giao tiếp chậm dù các host vẫn khỏe. Điểm cần điều tra đôi khi nằm ở switch, router, firewall hoặc đường uplink mà ứng dụng đi qua. Metrics trong tiến trình không trực tiếp cho biết một cổng mạng vật lý có lỗi, đang gần giới hạn hay thiết bị gặp vấn đề phần cứng.

SNMP là một đường thu dữ liệu phù hợp khi thiết bị cung cấp các đối tượng quản lý cần thiết. Trong Datadog, **Network Device Monitoring**, viết tắt là **NDM**, giúp đưa dữ liệu thiết bị vào cùng ngữ cảnh vận hành với hạ tầng và ứng dụng.

Bài học thuộc phần **Mạng và phụ thuộc** của chương trình học Datadog. Bạn sẽ chọn phạm vi thu SNMP, đặt collector, cấu hình xác thực, kiểm tra profile và đọc dữ liệu interface đúng ý nghĩa. Mục tiêu là bổ sung bằng chứng khi cần điều tra thiết bị mạng, thay vì thu mọi OID chỉ vì có thể đọc được.

Các chi tiết sản phẩm được đối chiếu tại mốc **29/11/2026**. Trước triển khai, kiểm tra lại Agent, firmware và hướng dẫn tương ứng với thiết bị thực tế.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Xác định khi nào cần SNMP và khi nào cần tín hiệu khác.
- Phân biệt SNMP agent trên thiết bị với Datadog Agent làm collector.
- Lập đường kết nối polling từ collector đến thiết bị.
- Chọn SNMP version, credential và quyền đọc phù hợp.
- Hiểu OID, MIB, sysObjectID và vai trò của device profile.
- Cấu hình một thiết bị trước khi mở rộng Autodiscovery.
- Kiểm chứng interface identity, trạng thái, counters và rate.
- Phân biệt thiết bị không phản hồi, sai xác thực, thiếu OID và lỗi profile.
- Thiết kế monitor có chủ sở hữu cùng phạm vi thiết bị rõ ràng.

Không cần có thiết bị của mọi hãng. Một thiết bị thử nghiệm hoặc dữ liệu mô phỏng đủ để thực hành cách đọc và lập kế hoạch; kết quả chưa chạy trên thiết bị thật phải được ghi là chưa kiểm chứng.

## 2. Khi nào SNMP là đường dữ liệu phù hợp?

Bắt đầu bằng câu hỏi:

> Tôi cần biết trạng thái hoặc phép đo nào của thiết bị, và thiết bị có cung cấp nó qua SNMP không?

| Nhu cầu | SNMP có thể giúp theo hỗ trợ | Tín hiệu khác có thể cần |
|---|---|---|
| Biết trạng thái cổng uplink | Đọc trạng thái interface | Logs/traps cho thay đổi giữa hai lần polling |
| Theo dõi lượng dữ liệu qua cổng | Đọc counters và rate tương ứng | Flow data để phân tích nguồn/đích đóng góp |
| Xem lỗi hoặc discards | Đọc các counters interface | Logs và kiểm tra thiết bị để tìm nguyên nhân |
| Theo dõi CPU, nhiệt độ hoặc nguồn điện thiết bị | OID vendor hỗ trợ và profile phù hợp | API hoặc công cụ quản lý của hãng |
| Biết một request ứng dụng chậm ở đâu | SNMP bổ sung ngữ cảnh thiết bị | APM, logs, CNM hoặc network path |
| Xem cấu hình thiết bị thay đổi thế nào | Không suy ra từ metrics polling | Cơ chế configuration management được hỗ trợ |

NDM dành cho quan sát thiết bị vật lý hoặc ảo như routers, switches và firewalls. Nó không đồng nghĩa đã có dữ liệu chi tiết của mọi request chạy qua thiết bị. [Network Device Monitoring](https://docs.datadoghq.com/network_monitoring/devices/).

Một switch có thể chuyển rất nhiều loại traffic. Tổng byte trên interface giúp thấy tải chung, nhưng không tự chỉ ra service checkout đã tạo bao nhiêu byte trong tập đó.

### 2.1. Không thay mọi khả năng mạng bằng một giao thức

Phân biệt:

- **SNMP polling:** collector hỏi và đọc giá trị theo chu kỳ.
- **SNMP traps:** thiết bị chủ động gửi thông báo.
- **Flow data:** cung cấp góc nhìn traffic theo khả năng exporter và pipeline.
- **Syslog:** chứa bản ghi thiết bị theo cấu hình.
- **CNM/APM:** giúp quan sát kết nối hoặc hoạt động ứng dụng trong phạm vi hỗ trợ.

Những đường này có thể bổ sung nhau. Thiết lập polling thành công không chứng minh traps, flow hoặc syslog đã đến.

## 3. Kiến trúc thu: collector nằm gần mạng quản lý

```mermaid
flowchart LR
    C[Datadog Agent làm collector] -->|SNMP request| D[SNMP agent trên thiết bị]
    D -->|SNMP response| C
    C -->|Dữ liệu theo profile| O[Datadog NDM]

    D -->|Traps nếu cấu hình riêng| T[Trap listener]
    T --> O

    A[Metrics và traces ứng dụng] --> I[Điều tra chung theo thời gian]
    O --> I
```

Trong sơ đồ, từ “agent” xuất hiện với hai nghĩa:

| Thành phần | Vai trò |
|---|---|
| SNMP agent của thiết bị | Phần trên thiết bị cung cấp dữ liệu quản lý |
| Datadog Agent | Collector đọc dữ liệu và gửi vào Datadog |

Thông thường, bạn không cài Datadog Agent trực tiếp lên switch hoặc router chỉ để dùng SNMP. Bạn đặt collector ở nơi có đường kết nối tới địa chỉ quản lý của thiết bị.

Datadog mô tả SNMP polling trên cổng mặc định 161; collector gửi dữ liệu tới Datadog qua HTTPS. Có thể khai báo thiết bị riêng lẻ hoặc chọn discovery theo subnet. [SNMP Metrics](https://docs.datadoghq.com/network_monitoring/devices/snmp_metrics/).

### 3.1. Vị trí collector quyết định điểm nhìn

Một collector tại trung tâm dữ liệu A và một collector ở cloud B có thể có khả năng truy cập khác nhau tới cùng thiết bị.

Ghi:

- Collector thuộc site hoặc vùng nào.
- IP nguồn thực tế mà thiết bị nhìn thấy.
- Đường routing hoặc VPN cần thiết.
- NAT nếu có.
- Access control trên thiết bị.
- Đường gửi từ collector tới Datadog.

Một lỗi polling có thể do đường quản lý bị gián đoạn, dù data plane của thiết bị vẫn chuyển traffic bình thường.

Do đó, “collector không đọc được SNMP” chưa đủ để kết luận thiết bị đã ngừng chuyển tiếp dữ liệu.

### 3.2. Ba chiều kết nối khác nhau

| Đường | Chiều cần xem |
|---|---|
| Polling | Collector khởi tạo tới thiết bị và nhận response |
| Traps | Thiết bị gửi tới listener được chọn |
| Gửi Datadog | Collector chủ động gửi tới site/intake phù hợp |

Ping thành công không chứng minh UDP SNMP hoạt động. Kiểm tra TCP port cũng không chứng minh cổng UDP tương ứng phản hồi.

Khi container hóa collector, xác nhận source IP và network path thực tế của container/host. Không chỉ thử từ laptop quản trị rồi suy ra collector có cùng quyền truy cập.

## 4. Lập inventory và phạm vi đầu tiên

Chọn một nhóm nhỏ có mục đích vận hành rõ ràng.

Ví dụ:

> Thu switch phân phối và uplink WAN của site A để theo dõi trạng thái cổng, tải và lỗi liên quan các ứng dụng nội bộ.

Bảng inventory:

| Thuộc tính | Ví dụ nội dung cần ghi |
|---|---|
| Thiết bị | Tên quản lý, model, serial nếu có |
| Địa chỉ | IP quản lý và mạng chứa địa chỉ |
| Firmware | Phiên bản thực tế |
| Vai trò | Router biên, switch phân phối hoặc firewall |
| Chủ sở hữu | Đội quản lý thiết bị |
| SNMP | Version, user hoặc credential reference |
| Collector | Instance phụ trách và điểm đặt |
| Interfaces quan trọng | Tên cổng, alias, vai trò và băng thông |
| Tín hiệu cần thu | Trạng thái, counters, CPU hoặc phần cứng theo nhu cầu |
| Đối chứng | Thiết bị hoặc interface chưa đưa vào phạm vi |

Không dùng IP làm định danh nghiệp vụ duy nhất. Địa chỉ có thể thay đổi hoặc bị trùng giữa các mạng độc lập.

Cũng không dùng sysName làm khóa duy nhất nếu tổ chức có thiết bị cùng tên. Giữ cả ngữ cảnh site, identity thiết bị và thông tin quản lý.

### 4.1. Giới hạn discovery là một quyết định vận hành

Trước khi chọn CIDR, xác nhận:

- Dải đó thực sự thuộc phạm vi được giao.
- Collector có thể route tới đúng mạng.
- Credential dùng cho nhóm thiết bị nào.
- Có thiết bị nhạy với số lượng truy vấn hay không.
- Ai phụ trách kết quả được phát hiện thêm.

Một subnet lớn hơn không tự tạo coverage tốt hơn. Nó có thể tăng thời gian quét, số lần thử tới IP không cần thiết và độ khó tìm lỗi.

Bài thực hành nên đi từ một IP đã biết tới subnet nhỏ đã xác nhận, sau đó mới mở rộng.

## 5. OID, MIB và sysObjectID

| Khái niệm | Ý nghĩa |
|---|---|
| OID | Địa chỉ phân cấp của một đối tượng quản lý |
| MIB | Định nghĩa tên, kiểu, ý nghĩa và cấu trúc của các đối tượng |
| Scalar | Một đối tượng đơn với instance cụ thể |
| Table | Tập hàng/cột, chẳng hạn dữ liệu nhiều interfaces |
| sysObjectID | Định danh loại hệ thống do thiết bị công bố |
| Profile | Cấu hình Datadog chọn dữ liệu, cách chuyển và tags |

Các đối tượng hệ thống như sysObjectID và sysName được mô tả trong SNMP MIB chuẩn. sysObjectID giúp nhận diện loại hệ thống, không phải serial duy nhất của từng thiết bị. [RFC 3418](https://www.rfc-editor.org/rfc/rfc3418).

### 5.1. Đọc được một OID chưa có nghĩa đọc được tất cả

Một user/view có thể cho đọc thông tin hệ thống nhưng hạn chế những nhánh khác. Firmware hoặc model cũng có thể không cung cấp cùng bảng dữ liệu.

Nếu sysName đọc được còn interface counters thiếu, kiểm tra:

- OID đó có trên thiết bị không?
- View có cho phép đọc không?
- Cần đúng context hay instance không?
- Profile đang hỏi đúng bảng/cột không?
- Kiểu trả về có đúng kỳ vọng không?

Không coi mọi lỗi thiếu metric là lỗi network.

### 5.2. Table index phải gắn với interface đúng

Một counter trong bảng interface cần liên kết với hàng tương ứng. Tên cột thôi chưa đủ.

Ví dụ khái niệm:

```text
ifIndex = 12
ifName  = uplink-1
ifAlias = WAN site A
counter = dữ liệu của hàng interface 12
```

Khi firmware, reboot hoặc cấu hình thay đổi, xác nhận cách thiết bị duy trì interface identity. Không giả định một số index luôn đại diện cùng cổng trong mọi tình huống.

Giữ tên/alias có ý nghĩa để người trực nhận ra cổng, đồng thời giữ index và device identity cho điều tra.

## 6. Chọn xác thực và quyền đọc

### 6.1. SNMP version không chỉ là một con số

SNMPv2c thường sử dụng community string. Với SNMPv3, cấu hình user có thể có xác thực và bảo vệ nội dung theo security level được chọn.

SNMPv3 không tự có nghĩa traffic luôn được mã hóa. Phải xác nhận chế độ xác thực, privacy và thuật toán đã được hai phía cấu hình. User-based Security Model mô tả các khả năng bảo vệ thông điệp của SNMPv3. [RFC 3414](https://www.rfc-editor.org/rfc/rfc3414).

Một bảng thiết kế:

| Nội dung | Điều cần thống nhất |
|---|---|
| User/community | Tham chiếu credential đúng nhóm thiết bị |
| Quyền | Các OID/view chỉ đọc cần cho mục tiêu |
| Authentication | Có dùng, thuật toán và key tương ứng |
| Privacy | Có dùng, thuật toán và key tương ứng |
| Context | Giá trị yêu cầu bởi thiết bị nếu có |
| IP nguồn | Collector nào được thiết bị cho phép |
| Vòng đời | Người phụ trách thay đổi credential |

Không dùng ví dụ community mặc định như một credential cho triển khai thực. Không cần quyền ghi SNMP SET để hoàn thành bài thu metrics.

### 6.2. Thuật toán phải khớp cả thiết bị và collector

Một chuỗi key đúng nhưng chọn sai authProtocol hoặc privProtocol vẫn có thể thất bại.

Đừng xem các biến thể tên AES là tương đương chỉ vì cùng chứa “AES”. Đối chiếu tên và cách hỗ trợ trong firmware cùng Agent.

Cấu hình nên ghi lựa chọn rõ ràng thay vì dựa vào default không được người triển khai biết.

### 6.3. Credential không thuộc inventory công khai

Trong biên bản, ghi:

```text
Credential reference:
  kho bí mật / mục quản lý do đội mạng phụ trách

Không ghi:
  community string hoặc auth/privacy keys thực tế
```

Nếu sử dụng secret backend của Agent, xác nhận backend đã được cấu hình và user chạy Agent đọc được. Một chuỗi `ENC[...]` trong YAML chỉ hoạt động khi cơ chế giải quyết secret tương ứng đã có.

## 7. Cấu hình một thiết bị trước

Một ví dụ SNMPv3 trong `conf.d/snmp.d/conf.yaml`:

```yaml
init_config:
  loader: core
  use_device_id_as_hostname: true

instances:
  - ip_address: '192.0.2.10'
    port: 161
    snmp_version: 3
    user: 'observability-reader'
    authProtocol: 'SHA256'
    authKey: 'ENC[snmp_site_a_auth]'
    privProtocol: 'AES'
    privKey: 'ENC[snmp_site_a_priv]'
    tags:
      - 'site:site-a'
      - 'team:network'
      - 'env:staging'
```

Địa chỉ và tên secret chỉ minh họa. Thay bằng thiết bị được phép dùng, thuật toán được hai phía hỗ trợ và cơ chế credential đã chuẩn bị.

Schema và các tham số của check cần được đối chiếu theo phiên bản Agent. Cấu hình mẫu chính thức cũng mô tả lựa chọn loader, identity, timeout, retries và các tùy chọn liên quan. [SNMP Check Configuration Example](https://github.com/DataDog/integrations-core/blob/master/snmp/datadog_checks/snmp/data/conf.yaml.example).

### 7.1. Cấu hình trên collector chưa đủ

Thiết bị cần có:

- SNMP được bật trên đúng đường quản lý.
- User hoặc community đúng.
- View cho các đối tượng cần đọc.
- Access control phù hợp IP nguồn.
- Context hoặc các yêu cầu riêng nếu model cần.

Collector cần có:

- Đường mạng tới thiết bị.
- Cấu hình check hợp lệ.
- Credential có hiệu lực.
- Profile phù hợp.
- Đường gửi Datadog hoạt động.

Đối chiếu từng phần để tránh chỉ chỉnh file collector khi lỗi nằm ở thiết bị.

### 7.2. Không nhầm device hostname với collector hostname

`use_device_id_as_hostname` giúp báo metrics/check theo identity thiết bị. Cấu hình chính thức mô tả device ID gồm namespace và IP trong mô hình tương ứng.

Với các mạng có IP chồng lấn, thiết kế namespace/identity có ngữ cảnh trước khi mở rộng. Không đổi namespace tùy tiện sau khi dashboard và monitor đã phụ thuộc identity.

Việc đổi identity không làm thiết bị vật lý thay đổi, nhưng có thể làm dữ liệu xuất hiện như một đối tượng khác trong công cụ.

## 8. Profile quyết định dữ liệu được thu

Datadog dùng profiles để mô tả metrics, metadata và tags cần thu, thường chọn dựa trên sysObjectID của thiết bị. Một profile phù hợp giúp lấy dữ liệu có ý nghĩa mà không cần tự nhập mọi OID. [NDM Profiles](https://docs.datadoghq.com/network_monitoring/devices/profiles/).

### 8.1. Ba bước kiểm tra profile

1. Xác nhận thiết bị được nhận diện đúng vendor/model hoặc nhóm tương ứng.
2. Xem profile đang được dùng.
3. Đối chiếu ít nhất một metric và một interface với dữ liệu thiết bị.

Generic profile có thể cung cấp một tập cơ bản. Nó không bảo đảm mọi chỉ số phần cứng riêng của hãng đều có.

Nếu cần một OID vendor chưa được thu, xác định mục đích vận hành trước khi thêm.

### 8.2. MIB không phải file luôn phải biên dịch trên collector

Profile có thể tham chiếu numeric OIDs cùng định nghĩa chuyển đổi. Việc thu không đồng nghĩa mọi MIB vendor phải được cài và biên dịch vào Agent.

Tài liệu xây profile khuyến nghị nghiên cứu model, phiên bản và OID của thiết bị; MIB giúp hiểu đối tượng nhưng không phải lúc nào cũng cần mang theo như một artifact thu thập. [Advanced Profiles](https://docs.datadoghq.com/network_monitoring/devices/profiles/advanced_profiles/).

Khi làm custom profile, giữ:

- Nguồn định nghĩa OID của vendor.
- Kiểu dữ liệu.
- Đơn vị và scale.
- Scalar/table và index.
- Tags liên kết.
- Những model/firmware đã thử.

Tham chiếu chính thức về định dạng profile mô tả các trường metrics, table tagging và modifiers. [Profile Format Reference](https://datadoghq.dev/integrations-core/tutorials/snmp/profile-format/).

### 8.3. Profile Manager là một phương án có điều kiện

Datadog có SNMP Profile Manager với yêu cầu Agent, Remote Configuration và quyền quản lý tương ứng. Device scanning và triển khai profile qua UI là các khả năng riêng cần được chuẩn bị. [Getting Started with Device Profiles](https://docs.datadoghq.com/network_monitoring/devices/profiles/device_profiles/).

Không cần bật full device scan để chỉ chứng minh polling một thiết bị đã khai báo hoạt động.

Khi muốn dùng scanning hoặc thay đổi profile hàng loạt:

1. Xem điều kiện và giới hạn firmware hiện hành.
2. Chọn phạm vi thử.
3. Xem danh sách thiết bị chịu tác động.
4. Lưu và triển khai thay đổi.
5. Kiểm tra collection cùng mức tải thiết bị.

Một thay đổi profile dùng chung có thể ảnh hưởng nhiều thiết bị. Đừng xem nó là thay đổi giao diện của một thiết bị duy nhất.

## 9. Mở rộng bằng Autodiscovery có kiểm soát

Sau khi thiết bị đầu tiên đã được kiểm chứng, có thể chọn subnet nhỏ trong phạm vi đã xác nhận.

Ví dụ cho cú pháp Agent hiện hành phù hợp:

```yaml
network_devices:
  autodiscovery:
    workers: 4
    discovery_interval: 3600
    loader: core
    use_device_id_as_hostname: true
    configs:
      - network_address: '192.0.2.0/29'
        snmp_version: 3
        user: 'observability-reader'
        authProtocol: 'SHA256'
        authKey: 'ENC[snmp_site_a_auth]'
        privProtocol: 'AES'
        privKey: 'ENC[snmp_site_a_priv]'
        tags:
          - 'site:site-a'
          - 'team:network'
```

Đây là dải địa chỉ tài liệu minh họa. Cần thay CIDR, credential và lựa chọn concurrency theo môi trường.

Phần Autodiscovery được đặt trong `datadog.yaml`, khác vị trí cấu hình thiết bị thủ công ở check. Cú pháp trong tài liệu có yêu cầu phiên bản; không dùng nguyên mẫu mới cho một Agent cũ chưa được đối chiếu. [SNMP Autodiscovery](https://docs.datadoghq.com/network_monitoring/devices/snmp_metrics/#configuration).

### 9.1. Discovery interval khác polling interval

- Discovery interval quyết định lúc tìm lại thiết bị trong phạm vi.
- Polling/collection interval quyết định nhịp đọc dữ liệu của check cho thiết bị.
- Device scan/profile exploration là một hoạt động khác theo khả năng đang dùng.

Giảm discovery interval không đồng nghĩa mọi interface metric sẽ cập nhật theo nhịp đó.

Khi chỉnh tần suất, ghi rõ bạn đang tác động tới hoạt động nào và vì sao.

### 9.2. Tránh thu trùng giữa manual và discovery

Nếu thiết bị A vừa có instance thủ công vừa nằm trong discovery, xác nhận cơ chế và cấu hình hiện tại có tránh trùng đúng ý định không.

Khi nhiều collector cùng truy cập một subnet, cũng cần thiết kế ownership. Không mặc định chúng tự phân chia thiết bị chỉ vì cùng dùng Datadog.

Để có khả năng dự phòng, Datadog hỗ trợ các phương án active/standby cho SNMP theo điều kiện của tính năng HA. Dùng thiết kế được hỗ trợ thay vì vô tình để hai collectors cùng hoạt động như một cặp HA. [High Availability Support](https://docs.datadoghq.com/integrations/guide/high_availability/).

## 10. Đọc interface counters đúng cách

### 10.1. Counter khác gauge và trạng thái

| Loại | Ví dụ khái niệm | Cách hiểu |
|---|---|---|
| Counter | Tổng octets đã nhận | Tích lũy trong vòng đời được định nghĩa |
| Gauge | Nhiệt độ hoặc mức dùng hiện tại | Giá trị tại lúc quan sát |
| Enum/status | Trạng thái interface | Mã trạng thái cần mapping |
| Rate | Lượng tăng theo thời gian | Phải biết đơn vị và cách tính |

Đừng lấy counter octets cộng qua từng điểm thời gian rồi gọi là tổng traffic trong khoảng. Đó là cộng nhiều lần các giá trị tích lũy.

Một số metrics Datadog đã có dạng rate. Trước khi thêm hàm rate nữa, kiểm tra metadata và ý nghĩa của metric.

Tài liệu NDM liệt kê các metrics như `snmp.ifHCInOctets`, `snmp.ifHCOutOctets`, các biến thể `.rate`, interface status và bandwidth usage theo profile. Không phải thiết bị nào cũng có mọi metric trong danh mục. [SNMP Metrics Reference](https://docs.datadoghq.com/network_monitoring/devices/data/).

### 10.2. Ví dụ tính từ raw counter

Giả sử hai lần đọc cùng interface, counter liên tục và không có discontinuity:

```text
10:00:00: 1.000.000 octets
10:01:00: 61.000.000 octets

Chênh lệch:
  60.000.000 octets trong 60 giây

Tốc độ trung bình:
  1.000.000 octets/giây
  = 8.000.000 bits/giây
  ≈ 8 Mbps theo đơn vị thập phân
```

Đây là ví dụ số học để hiểu ý nghĩa. Trong Datadog, profile/check có thể đã tạo metric rate; không nhân hoặc lấy rate thêm khi chưa biết giá trị đang hiển thị.

Nếu một đường truyền có capacity phù hợp mẫu số là 100 Mbps, tốc độ 8 Mbps tương ứng 8% theo phép tính minh họa.

### 10.3. Counter reset và wrap

Counters có thể bị gián đoạn khi thiết bị hoặc thành phần quản lý khởi tạo lại. Counter có độ rộng giới hạn cũng có thể wrap.

IF-MIB có thông tin về counter discontinuity; khi tính chênh lệch cần xét điều kiện đó cùng trạng thái nguồn. Counters 64-bit giúp mở rộng phạm vi so với loại 32-bit, nhưng không loại bỏ nhu cầu xử lý reset. [RFC 2863: Interfaces Group MIB](https://www.rfc-editor.org/rfc/rfc2863).

Nếu giá trị sau nhỏ hơn trước, không tự xem đó là traffic âm. Kiểm tra reboot, counter reset, wrap và cách check xử lý nguồn.

### 10.4. Link speed khác băng thông được cung cấp

Một cổng vật lý 1 Gbps có thể nối đường dịch vụ chỉ được cấp 100 Mbps. Nếu lấy mẫu số 1 Gbps, biểu đồ utilization có thể trông thấp dù đường dịch vụ gần đầy.

Ghi rõ:

- Tốc độ port.
- Băng thông dịch vụ hoặc giới hạn thực sự cần theo dõi.
- Chiều in/out theo góc nhìn interface.
- Đơn vị và cách cấu hình override nếu dùng.

Không sao chép một giá trị speed từ ví dụ mà bỏ qua đơn vị của schema.

Với full duplex, không mặc định cộng in và out rồi chia một lần cho tốc độ port là cách đánh giá đúng. Hai chiều cần được hiểu theo capacity và câu hỏi vận hành.

## 11. Trạng thái interface và lỗi phải có ý định quản trị

Một cổng administratively down theo kế hoạch khác cổng dự kiến hoạt động nhưng operational down.

Khi thiết kế cảnh báo, ghi:

| Thông tin | Mục đích |
|---|---|
| Trạng thái mong muốn | Có được phép down không? |
| Vai trò cổng | Uplink quan trọng hay cổng chưa sử dụng? |
| Trạng thái quan sát | Thiết bị hiện báo gì? |
| Flapping | Có nhiều lần thay đổi trong khoảng không? |
| Nhóm redundancy | Còn đường dự phòng nào hoạt động? |

Không báo khẩn cho mọi interface down, kể cả cổng chưa cắm.

### 11.1. Errors và discards khác nhau

Errors và discards được MIB định nghĩa với ý nghĩa riêng. Không tự gọi mọi discard là lỗi cáp hoặc mọi error là do cùng một nguyên nhân.

Đối chiếu:

- Interface và chiều.
- Rate hoặc chênh lệch counters.
- Tổng traffic trong cùng khoảng.
- Queue/congestion và dữ liệu vendor nếu có.
- Logs hoặc trạng thái vật lý liên quan.
- Thay đổi cấu hình hoặc firmware.

Một tỷ lệ nhỏ trên traffic rất cao và một counter tăng ít trên cổng nhàn rỗi có thể cần cách đánh giá khác.

### 11.2. Không suy ra packet loss của request từ một counter chung

Discard counter của một interface cho biết thiết bị báo theo định nghĩa OID đó. Nó không trực tiếp chứng minh request checkout cụ thể đã mất packet ở đó.

Muốn nối với tác động ứng dụng, cần topology, thời gian, đường traffic và các tín hiệu bổ sung phù hợp.

SNMP giúp thu hẹp vùng điều tra, không tự cung cấp nội dung mọi packet.

## 12. Traps bổ sung khi polling có thể bỏ lỡ thay đổi ngắn

Giả sử cổng thay đổi trạng thái rồi trở lại giữa hai lần polling. Metrics được đọc theo chu kỳ có thể không thể hiện toàn bộ diễn biến.

Traps là thông báo do thiết bị gửi, cần listener và cấu hình riêng. Datadog chuyển SNMP traps thành logs, có thể tìm với `source:snmp-traps`. Không mặc định chúng là metric polling hoặc tự xuất hiện như mọi event chung của Datadog. [SNMP Traps](https://docs.datadoghq.com/network_monitoring/devices/snmp_traps/).

### 12.1. Thiết lập traps là một đợt riêng

Cần xác nhận:

- Thiết bị được cấu hình gửi tới địa chỉ nào.
- Port nhận thực tế.
- Version, community hoặc user theo đường trap.
- Firewall từ thiết bị tới listener.
- Quyền bind port nếu cần.
- Identity/namespace liên hệ với thiết bị.
- Log kiểm chứng nhận được.

Cổng SNMP polling 161 không phải cổng trap listener. Ví dụ Datadog có thể dùng listener 9162; nếu chọn cổng chuẩn dưới 1024 trên Linux, cần giải quyết quyền bind theo deployment. Không đổi toàn bộ collector sang root chỉ vì một lỗi bind chưa được phân tích.

### 12.2. Không có trap không luôn có nghĩa không có sự kiện

Có thể thiết bị chưa gửi loại trap đó, cấu hình nguồn sai, đường mạng lỗi hoặc listener không nhận.

Traps cũng không thay polling để có xu hướng liên tục. Thiết kế hai đường theo mục tiêu và kiểm chứng độc lập.

Khi thu traps/logs, xem xét lượng dữ liệu và chính sách lưu phù hợp. Một đợt flapping có thể tạo nhiều thông báo.

## 13. Nghiệm thu từ nguồn đến Datadog

### Bước 1: Xác nhận tại thiết bị

Đội mạng xác nhận:

- IP quản lý.
- Model/firmware.
- SNMP version và quyền đọc.
- Một OID hoặc nhóm dữ liệu cần kiểm tra.
- Interface đang được chọn.
- Trạng thái hoặc số liệu tại thời điểm kiểm chứng.

Giữ bằng chứng không chứa credential.

### Bước 2: Kiểm tra từ collector thật

Dùng công cụ Agent tại đúng nơi collector chạy:

```bash
sudo -u dd-agent datadog-agent status

sudo -u dd-agent datadog-agent snmp walk 192.0.2.10
```

Địa chỉ chỉ minh họa. Lệnh walk cần credential phù hợp; khi không truyền trực tiếp, Agent có thể tìm cấu hình đang chạy theo cách công cụ hỗ trợ. Xác nhận không vô tình dùng credential khác lần polling cần kiểm tra.

Hướng dẫn troubleshooting của Datadog có ví dụ theo OS/version cùng các tham số xác thực. Không chép key thực vào lịch sử lệnh hoặc báo cáo chia sẻ. [NDM Troubleshooting](https://docs.datadoghq.com/network_monitoring/devices/troubleshooting/).

Không cần full walk lặp liên tục. Chọn phạm vi đọc và tần suất đủ để xác định lỗi.

### Bước 3: Xem check và profile

Trong status, tìm check SNMP, instance, nguồn cấu hình và lỗi.

`snmp.can_check` phân biệt trạng thái thu được, lỗi và trường hợp chỉ hoạt động một phần theo cấu hình. Đây là trạng thái collection từ collector, chưa phải chứng minh thiết bị khỏe theo mọi khía cạnh. [SNMP Service Checks](https://docs.datadoghq.com/network_monitoring/devices/data/#service-checks).

Nếu check hoạt động một phần, xác định OID/metric nào thiếu thay vì đánh dấu toàn bộ bài thử thành công.

### Bước 4: Đối chiếu thiết bị và interface trong NDM

Xác nhận:

- Thiết bị đúng site và model.
- Không có đối tượng trùng ngoài dự kiến.
- Interface name/alias/index đúng.
- Có điểm dữ liệu mới.
- Profile được nhận diện phù hợp.
- Trạng thái và phép đo phù hợp nguồn.

Không dùng việc thiết bị xuất hiện trong inventory làm bằng chứng tất cả interfaces và metrics đã đúng.

### Bước 5: So số liệu có cùng phạm vi

Khi so với công cụ của thiết bị:

- Cùng interface và chiều.
- Cùng khoảng thời gian.
- Cùng đơn vị.
- Cùng cách tổng hợp.
- Cùng mẫu số bandwidth.
- Có xét độ trễ và chu kỳ polling.

Hai biểu đồ rate theo khoảng khác nhau không bắt buộc trùng từng điểm.

### Bước 6: Kiểm tra phần bị loại

Chọn một thiết bị hoặc interface ngoài phạm vi đã thiết kế. Xác nhận nó không được thu qua đường mới.

Nếu vẫn thấy tên thiết bị, phân biệt dữ liệu cũ, thiết bị lân cận được phát hiện qua topology hoặc đường thu khác.

NDM topology có thể sử dụng thông tin LLDP/CDP; một thiết bị lân cận được biết tới không tự chứng minh nó đang được polling trực tiếp. [Device Topology Map](https://docs.datadoghq.com/network_monitoring/devices/topology/).

## 14. Phân loại lỗi trước khi thay đổi cấu hình

| Triệu chứng | Nhóm nguyên nhân cần xem |
|---|---|
| Timeout, không có response | SNMP chưa bật, routing/ACL, version/credential, thiết bị quá tải |
| Ping được nhưng SNMP không phản hồi | Đường UDP và quyền SNMP vẫn cần kiểm tra |
| Wrong digest hoặc decryption error | User, auth/privacy protocol và keys không khớp |
| Đọc hệ thống được nhưng thiếu một bảng | View, context, firmware, OID hoặc profile |
| Không nhận đúng model | sysObjectID và profile matching |
| Check OK nhưng interface lạ | Index/name mapping hoặc nguồn metadata |
| Rate có spike bất thường | Reset/wrap, sample gap, đơn vị hoặc xử lý counter |
| Utilization thấp hơn thực tế | Sai capacity mẫu số hoặc sai interface |
| Hai đối tượng cho cùng thiết bị | Namespace/identity, manual và discovery hoặc nhiều collectors |
| Polling có nhưng traps không có | Đường trap riêng chưa đạt |
| Mọi thiết bị cùng mất dữ liệu | Collector, credential chung hoặc đường gửi là giả thuyết đáng kiểm tra |

Một timeout không đủ để kết luận thiết bị đã down. Một profile mismatch không nên được giải quyết bằng cách mở rộng mọi quyền SNMP.

### 14.1. Thay đổi một lớp theo bằng chứng

Một quy trình ngắn:

1. Xác nhận đúng IP và collector.
2. Đọc lỗi check.
3. Kiểm tra network path.
4. Đối chiếu xác thực.
5. Thử một đối tượng đã biết.
6. Kiểm tra profile và mapping.
7. Kiểm tra dữ liệu mới tại Datadog.

Không đồng thời đổi credential, CIDR, polling interval và profile. Nếu kết quả thay đổi, sẽ khó biết nguyên nhân.

### 14.2. Collector cũng cần được giám sát

Theo dõi:

- Agent/check còn chạy.
- Thời gian collection.
- Lỗi hoặc số request tăng ngoài dự kiến.
- CPU/memory của collector.
- Chu kỳ có bị kéo dài không.
- Đường gửi tới Datadog.
- Phạm vi devices được giao.

Check duration gần hoặc vượt nhịp kỳ vọng là đầu mối cần xem workload và cấu hình. Tăng concurrency có thể tăng áp lực lên collector hoặc thiết bị, không phải lời giải mặc định.

## 15. Quản lý chi phí và tải thu thập

SNMP thường là các phép đọc, nhưng số lượng OID, interfaces, thiết bị và tần suất có thể tạo tải đáng kể.

Một kế hoạch thu tốt gồm:

| Quyết định | Lý do |
|---|---|
| Thiết bị ưu tiên | Bảo vệ những điểm có tác động vận hành |
| Interface cần theo dõi | Tránh cảnh báo trên cổng không dùng |
| Bộ metrics | Đủ trả lời câu hỏi |
| Chu kỳ | Cân bằng độ mới và tải |
| Discovery | Phạm vi và nhịp phù hợp |
| Profile changes | Có kiểm chứng trước khi áp dụng rộng |
| Collector ownership | Tránh thu trùng và khoảng trống |
| Traps/logs | Có mục đích và chính sách dữ liệu riêng |

Không giảm tần suất quá mức rồi mặc định vẫn phát hiện được sự cố ngắn. Cũng không polling cực nhanh để thay cho traps hoặc tín hiệu phù hợp hơn.

Đánh giá mức sử dụng Datadog và tài nguyên collector theo scope thực tế. Không suy ra chi phí chỉ từ một phép đếm IP trong CIDR; phải biết thiết bị nào được phát hiện, dữ liệu nào đang thu và sản phẩm nào đang dùng.

### 15.1. Thay đổi profile cần vòng đời

Khi bổ sung metric vendor:

1. Ghi câu hỏi cần trả lời.
2. Xác nhận OID, unit và type.
3. Kiểm tra một thiết bị đại diện.
4. Xem mapping interface/tags.
5. Đo thời gian check và tải.
6. Áp dụng tới đúng nhóm thiết bị.
7. Giữ cách hoàn nguyên cấu hình nếu có vấn đề.

Không sửa trực tiếp các default profile có thể bị reset khi nâng Agent. Với phương án file, dùng vị trí custom profiles được hướng dẫn. [NDM Profile Configuration](https://docs.datadoghq.com/network_monitoring/devices/profiles/).

## 16. Dashboard và monitor có hành động cụ thể

Một dashboard tối thiểu cho site có thể gồm:

- Trạng thái collection theo thiết bị.
- Những interfaces quan trọng và trạng thái mong muốn.
- In/out rate cùng capacity đúng.
- Errors/discards theo hướng và interface.
- Sức khỏe phần cứng theo khả năng thiết bị.
- Traps/logs liên quan nếu đã cấu hình.
- Link tới inventory và chủ sở hữu.

Không dùng một tổng bandwidth toàn site để thay cho mọi uplink. Traffic có thể được đếm trên nhiều interface dọc đường, nên cộng không đúng topology có thể lặp cùng dữ liệu.

### 16.1. Các monitor cần phân biệt

| Monitor | Ý nghĩa cần ghi |
|---|---|
| SNMP collection thất bại | Collector không đọc được từ thiết bị |
| Interface quan trọng không hoạt động | Trạng thái quan sát lệch ý định quản trị |
| Utilization cao kéo dài | Capacity có thể cần kiểm tra |
| Error/discard bất thường | Cần điều tra interface cùng workload |
| Phần cứng báo tình trạng xấu | Kiểm tra sensor/component và thiết bị |
| Mất dữ liệu collector | Không đủ bằng chứng để đánh giá thiết bị |

Ngưỡng phải dựa vào baseline, vai trò interface và khả năng phản ứng. Đừng paging cho mọi port down hoặc mọi lần counter lỗi tăng một đơn vị.

### 16.2. Mất SNMP khác mất dịch vụ

Nếu management ACL sai sau thay đổi, SNMP có thể mất trong khi traffic ứng dụng vẫn đi qua.

Ngược lại, một thiết bị vẫn trả SNMP không chứng minh mọi đường chuyển tiếp và ứng dụng đều khỏe.

Thông báo nên mô tả chính xác:

> Collector site A không thu được SNMP từ thiết bị X trong cửa sổ kiểm tra.

Sau đó yêu cầu kiểm tra đường quản lý, thiết bị và tác động ứng dụng tương ứng.

Không thêm thao tác reset hoặc thay đổi cấu hình thiết bị tự động vào cảnh báo chỉ vì collection thất bại.

## 17. Tình huống: đường WAN gần đầy nhưng dashboard trông thấp

Giả sử người dùng site A phản ánh ứng dụng chậm. CNM/APM cho thấy giao tiếp ra ngoài có vấn đề cần điều tra, nhưng chưa giải thích được trạng thái uplink.

Nhóm bổ sung SNMP cho router biên.

### 17.1. Kiểm tra identity và dữ liệu

Nhóm xác nhận:

- Đúng thiết bị và interface WAN.
- Counter rate được lấy đúng chiều.
- Không bị reset trong cửa sổ.
- Unit đã được hiểu.
- Profile và timestamp đúng.

Tốc độ quan sát khoảng 80 Mbps. Port vật lý được báo 1 Gbps, nhưng đường dịch vụ chỉ được cấp 100 Mbps.

### 17.2. Phân tích capacity đúng

Với mẫu số port:

```text
80 Mbps / 1.000 Mbps = 8%
```

Với mẫu số dịch vụ đang đánh giá:

```text
80 Mbps / 100 Mbps = 80%
```

Hai phép tính không mâu thuẫn; chúng trả lời hai câu hỏi khác nhau.

Nhóm ghi capacity và cấu hình hiển thị theo cách được hỗ trợ, rồi đối chiếu discards, queue hoặc dữ liệu vendor có sẵn. Họ không kết luận mọi lỗi đều do băng thông chỉ từ 80%.

### 17.3. Kết hợp tín hiệu

| Nguồn | Vai trò |
|---|---|
| SNMP | Tải và trạng thái interface thiết bị |
| Traps/logs | Thay đổi ngắn hoặc thông báo của thiết bị |
| Flow data nếu có | Những luồng góp phần vào traffic |
| CNM | Giao tiếp và phụ thuộc được quan sát |
| APM/logs ứng dụng | Tác động request và dependency |

Sau điều chỉnh, nhóm kiểm tra request latency và kết quả nghiệp vụ, cùng tải interface. Một biểu đồ utilization đẹp hơn chưa tự chứng minh người dùng đã hết vấn đề.

## 18. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Chọn một thiết bị mạng trong môi trường được phép dùng.

1. Viết câu hỏi vận hành cần SNMP trả lời.
2. Ghi IP quản lý, model, firmware và chủ sở hữu.
3. Chọn collector cùng đường mạng thực tế.
4. Xác nhận version, user/view và credential reference.
5. Cấu hình một instance thủ công.
6. Kiểm tra check, profile và dữ liệu hệ thống.
7. Chọn một interface, đối chiếu identity và trạng thái.
8. Xem counters/rate với đúng đơn vị và khoảng.
9. Ghi capacity dùng khi đánh giá utilization.
10. Chỉ mở rộng discovery sau khi bài thử nhỏ đạt yêu cầu.
11. Nếu cần traps, kiểm chứng đường riêng.
12. Thiết kế dashboard/monitor và ghi những giới hạn còn lại.

Không phát tải lớn hoặc bật/tắt cổng sản xuất để tạo dữ liệu. Dùng trạng thái hiện có, thiết bị lab hoặc phép thử được môi trường cho phép.

### Mẫu biên bản

```text
Câu hỏi vận hành:
Site và phạm vi:
Thiết bị/model/firmware:
Địa chỉ quản lý:
Collector và IP nguồn:
SNMP version:
User/view và credential reference:
Profile:
Device identity/namespace:
Interface index/name/alias:
Metric/OID đã kiểm chứng:
Type và unit:
Chu kỳ và khoảng thời gian:
Capacity mẫu số:
Counter reset/discontinuity đã xem:
Traps nếu có:
Nguồn đối chứng:
Monitor và owner:
Giới hạn/chưa kiểm chứng:
Bước tiếp theo:
```

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- Có lý do rõ ràng để bổ sung SNMP.
- Không nhầm collector với SNMP agent trên thiết bị.
- Scope và IP nguồn được xác nhận từ collector thực tế.
- Xác thực và quyền đọc được mô tả đúng.
- Profile và OID được kiểm tra trên model/firmware đã ghi.
- Một interface được đối chiếu đầy đủ identity, trạng thái và metric.
- Không nhầm counter với rate hoặc byte với bit.
- Capacity mẫu số phản ánh câu hỏi đang đánh giá.
- Polling, traps và những đường khác có trạng thái nghiệm thu riêng.
- Cảnh báo chỉ ra tác động cần kiểm tra cùng đội chịu trách nhiệm.

Kết quả là một đường thu thiết bị mạng có thể vận hành: đúng thiết bị, đúng phép đo, đúng phạm vi và đủ ngữ cảnh để kết nối với điều tra hạ tầng cùng ứng dụng.
