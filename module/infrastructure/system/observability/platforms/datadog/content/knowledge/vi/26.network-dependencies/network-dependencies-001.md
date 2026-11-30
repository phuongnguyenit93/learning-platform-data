# Phân biệt Cloud Network Monitoring và Network Device Monitoring

Khi một API chậm, nhóm ứng dụng cần biết dịch vụ nào đang gọi dịch vụ nào, luồng nào tăng độ trễ và kết nối nào thất bại. Khi một đường uplink bất ổn, nhóm mạng cần biết thiết bị nào bị ảnh hưởng, interface nào tăng lỗi hoặc băng thông nào gần giới hạn. Hai góc nhìn có liên hệ nhưng cần nguồn dữ liệu khác nhau.

Trong Datadog, **Cloud Network Monitoring (CNM)** tập trung vào giao tiếp giữa các endpoint và workload; **Network Device Monitoring (NDM)** tập trung vào thiết bị mạng cùng interface và trạng thái của chúng. Bài học thuộc chương **Mạng và phụ thuộc**, hướng dẫn chọn đúng góc nhìn, hiểu giới hạn và kết hợp dữ liệu để điều tra. Các topology, tên dịch vụ và số liệu trong bài là ví dụ giả định, không phải dữ liệu đã thu từ một hệ thống thật.

## 1. Bắt đầu từ câu hỏi vận hành

Không chọn sản phẩm chỉ vì hệ thống đang ở cloud hay on-premises. Hãy chỉ rõ điều cần giải thích:

| Câu hỏi | Góc nhìn cần ưu tiên | Bằng chứng tiếp theo |
| --- | --- | --- |
| Dịch vụ orders đang giao tiếp với những endpoint nào? | CNM | Tag workload, hướng client/server và thời gian |
| Luồng từ một nhóm pod tới database có bất thường không? | CNM | TCP, lưu lượng, metadata và APM/DBM |
| Switch có interface lỗi hoặc gần đầy băng thông không? | NDM | Counter, tốc độ, trạng thái và profile |
| Router hoặc firewall có vấn đề phần cứng không? | NDM | Metrics thiết bị được hỗ trợ, traps/logs |
| Traffic nào chiếm đường uplink? | Flow records từ thiết bị nếu có | NetFlow Monitoring và metrics interface |
| Gói tin đi qua những hop nào, đường đi đổi ở đâu? | Network Path hoặc phép đo đường đi phù hợp | Góc nhìn nguồn, giao thức và giới hạn phản hồi |
| Vì sao một request trả HTTP 500? | APM, logs và dữ liệu ứng dụng | Mạng có thể là một thành phần nguyên nhân |

Câu hỏi tốt chứa đối tượng, phạm vi và thời gian. “Mạng có lỗi không?” quá rộng. “Các kết nối từ orders ở zone A tới database B tăng RTT sau 10:00 hay không?” có thể kiểm tra bằng dữ liệu cụ thể.

## 2. So sánh ngắn gọn hai góc nhìn

| Tiêu chí | Cloud Network Monitoring | Network Device Monitoring |
| --- | --- | --- |
| Đối tượng chính | Endpoint, host, container, service và giao tiếp | Router, switch, firewall, thiết bị vật lý hoặc ảo |
| Đơn vị phân tích | Cặp client–server và nhóm theo tag | Thiết bị, interface, thành phần hoặc đối tượng quản lý |
| Nguồn điển hình | Quan sát kết nối ở host và metadata | SNMP polling, API vendor cùng nguồn bổ sung |
| Agent thường đặt ở đâu? | Trên các host/workload được hỗ trợ cần quan sát | Collector có đường quản lý tới thiết bị |
| Câu hỏi mạnh | Ai giao tiếp với ai, traffic và kết nối biến động ra sao? | Thiết bị/cổng có khỏe và còn dung lượng không? |
| Bản đồ điển hình | Quan hệ giao tiếp được quan sát | Quan hệ thiết bị/interface được thu thập |
| Phần cần bổ sung | Logic request, đường hop và phần mạng không được quan sát | Ngữ cảnh ứng dụng và traffic chi tiết nếu chưa có flow data |

Đây là cách chọn điểm bắt đầu, không phải danh sách tính năng đóng kín. Mỗi sản phẩm có các tích hợp và khả năng mở rộng; kiểm tra tính hỗ trợ của môi trường và phiên bản hiện hành trước khi thiết kế triển khai.

“Cloud” trong CNM không có nghĩa chỉ dùng được cho máy ở public cloud. “Device” trong NDM cũng không có nghĩa chỉ dành cho thiết bị vật lý trong trung tâm dữ liệu. Đối tượng và cơ chế thu thập mới quyết định mức phù hợp.

## 3. CNM tổ chức dữ liệu giao tiếp như thế nào?

CNM tổng hợp dữ liệu kết nối ở mức IP, port và process thành quan hệ giữa các endpoint có ý nghĩa như service, container, host hoặc availability zone. Các tag giúp người vận hành đọc traffic theo cấu trúc hệ thống thay vì chỉ theo địa chỉ IP. [Datadog: Cloud Network Monitoring](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/).

Ví dụ hạ tầng có ba nhóm workload:

```text
orders-api -> inventory-api
orders-api -> orders-db
orders-api -> dịch vụ thanh toán bên ngoài
```

Theo góc nhìn ứng dụng, chúng là phụ thuộc. Theo góc nhìn host, chúng được biểu hiện bằng các kết nối có địa chỉ và cổng cụ thể. Khi tag và metadata đầy đủ, người dùng có thể gom nhiều pod ngắn hạn thành một nhóm dễ theo dõi hơn.

Một cạnh giao tiếp chỉ cho biết có hoạt động quan sát được giữa hai đầu theo cách thu hiện tại. Nó không tự xác nhận một giao dịch nghiệp vụ đã thành công, một request đã được xử lý đúng hay hệ thống luôn phụ thuộc vào cạnh đó. Một tác vụ backup cũng có thể tạo traffic lớn nhưng không nằm trên đường xử lý API trực tiếp.

## 4. NDM tổ chức dữ liệu thiết bị như thế nào?

NDM cung cấp góc nhìn về thiết bị mạng và interface: trạng thái, lưu lượng, mức sử dụng cùng metrics do thiết bị/profile hỗ trợ. Agent thường chạy trên một collector có đường truy cập tới thiết bị, thay vì được cài như phần mềm thông thường lên từng switch. [Datadog: Network Device Monitoring](https://docs.datadoghq.com/network_monitoring/devices/), [NDM Setup](https://docs.datadoghq.com/network_monitoring/devices/setup/).

Ví dụ nhóm mạng cần theo dõi:

```text
switch-rack-a
  uplink-1: trạng thái, byte rate, errors, discards
  access-ports: thiết bị kết nối và mức sử dụng

edge-firewall
  trạng thái thiết bị, tài nguyên, interface và sự kiện hỗ trợ
```

Không phải thiết bị nào cũng cung cấp cùng một bộ metric. Một profile nhận diện model và ánh xạ các đối tượng quản lý cần thiết; một số chỉ số chỉ tồn tại trên vendor, firmware hoặc cấu hình nhất định.

Thiết bị quản lý còn phản hồi không chứng minh mọi traffic đi qua nó đều tốt. Một interface mang dữ liệu có thể lỗi trong khi management plane vẫn khỏe. Ngược lại, collector không đọc được SNMP không tự chứng minh thiết bị đã ngừng chuyển tiếp lưu lượng.

## 5. Nguồn dữ liệu CNM và điều kiện triển khai

Trên Linux được hỗ trợ, CNM dùng cơ chế quan sát như eBPF; trên Windows dùng network driver phù hợp. Điều kiện kernel, Agent, runtime container và nền tảng quản lý có khác biệt. Một số môi trường có cách triển khai riêng, nên không lấy một công thức quyền từ host Linux áp cho mọi cluster. [Datadog: Cloud Network Monitoring Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Việc đã cài Agent cho metrics cơ bản không chứng minh system-probe hoặc thành phần mạng đã hoạt động. Cần kiểm tra cấu hình hiệu lực, trạng thái thu, quyền và một luồng thử có thể nhận diện.

Thu thập ở host tạo ranh giới quan sát rõ: nếu workload hoặc môi trường không được hỗ trợ, không có collector cần thiết hoặc đường đi không nằm trong phạm vi thu, dữ liệu có thể thiếu. Có thể nhìn thấy traffic tới endpoint không cài Agent từ phía được quan sát, nhưng mức metadata và thông tin hai phía có thể khác nhau.

Chuẩn bị collector đủ để quan sát đường giao tiếp quan trọng. Cài thử trên một máy không có workload đại diện thường chưa đủ để đánh giá giá trị của bản đồ phụ thuộc.

## 6. Nguồn dữ liệu NDM: polling, API và sự kiện

SNMP polling đọc các đối tượng quản lý theo chu kỳ. Agent cần đường tới địa chỉ quản lý, credential và profile phù hợp. NDM hỗ trợ SNMP v1/v2/v3; các metric có được còn phụ thuộc đối tượng thiết bị cung cấp. [Datadog: SNMP Metrics](https://docs.datadoghq.com/network_monitoring/devices/snmp_metrics/).

API integration của vendor có thể thu từ controller hoặc manager. Nguồn ấy có vòng đời xác thực, hạn mức API, độ trễ và phạm vi thiết bị riêng; không suy kết quả từ SNMP và API luôn giống nhau.

SNMP traps là thông báo do thiết bị gửi khi có sự kiện. Chúng có thể bổ sung biến động ngắn giữa hai lần polling, nhưng không thay toàn bộ chuỗi metric. Cần cấu hình phía gửi, phía nhận và đường mạng; bật polling không tự bật trap receiver. [Datadog: SNMP Traps](https://docs.datadoghq.com/network_monitoring/devices/snmp_traps/).

Syslog và dữ liệu cấu hình, nếu được thu bằng nhánh hỗ trợ, cũng giúp giải thích thay đổi. “NDM đã nhận thiết bị” không có nghĩa mọi nguồn bổ sung đã được bật. Nghiệm thu từng nguồn và ghi rõ phần nào chưa có.

## 7. Hai loại bản đồ không có cùng ý nghĩa

```mermaid
flowchart TB
    subgraph Goc_nhin_workload[CNM: giao tiếp được quan sát]
        A[orders-api] --> B[inventory-api]
        A --> C[orders-db]
    end
    subgraph Goc_nhin_thiet_bi[NDM: quan hệ thiết bị và interface]
        D[Switch rack] --- E[Switch aggregation]
        E --- F[Firewall hoặc router]
    end
```

Hai sơ đồ có thể liên quan cùng lưu lượng thực tế nhưng không tự ánh xạ một-một. Một cạnh orders→database có thể qua nhiều hop; một uplink có thể mang traffic của hàng trăm dịch vụ.

Device Topology Map dựa vào dữ liệu topology được thiết bị cung cấp; các điều kiện như LLDP/CDP và SNMP cần được đáp ứng theo hướng dẫn. Nó không phải bản ghi đường đi thực tế của từng packet. [Datadog: Device Topology Map](https://docs.datadoghq.com/network_monitoring/devices/topology/).

Tương tự, bản đồ CNM không tự vẽ chính xác chuỗi cổng vật lý giữa hai workload. Route bất đối xứng, overlay, NAT, load balancer hoặc firewall có thể làm việc ánh xạ cần thêm bằng chứng.

Khi bàn giao ảnh bản đồ, ghi rõ loại quan hệ mà cạnh đại diện. Tránh gọi mọi hình có node và cạnh là “toàn bộ topology mạng” mà không nêu nguồn và ranh giới.

## 8. Phân biệt metric mạng với metric ứng dụng

Trong CNM Network Analytics có các góc nhìn về volume, throughput, TCP retransmits và RTT theo cặp endpoint/nhóm dữ liệu được chọn. Metadata chưa phân giải có thể xuất hiện dưới dạng chưa xác định, không đồng nghĩa không có traffic. [Datadog: Network Analytics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/).

Đọc các đại lượng cùng phạm vi:

| Đại lượng | Có thể giúp biết | Không tự chứng minh |
| --- | --- | --- |
| Throughput/volume | Lượng dữ liệu quan sát trong thời gian | Số giao dịch nghiệp vụ thành công |
| TCP RTT | Đặc tính round trip ở tầng TCP theo cách đo | Tổng latency của API |
| Retransmissions | TCP có phát lại dữ liệu | Tỷ lệ packet loss chính xác ở một cổng cụ thể |
| Connection failures | Nhóm thất bại kết nối được thu | Mọi lỗi HTTP hoặc logic ứng dụng |
| DNS metrics | Đặc tính truy vấn DNS được quan sát | Mọi cơ chế phân giải tên của mọi workload |

RTT thấp vẫn có thể đi cùng một API rất chậm do database, CPU hoặc chờ pool. RTT tăng có thể củng cố giả thuyết liên quan đường mạng, nhưng chưa chỉ ra router nào có lỗi.

Retransmissions có nhiều ngữ cảnh như mất gói, tắc nghẽn hoặc hành vi đường truyền. Đối chiếu tốc độ gửi, thời gian, endpoint và dữ liệu thiết bị trước khi quy lỗi cho một hop.

## 9. Đọc metric interface cùng dung lượng thật

NDM thường cho góc nhìn theo interface, nhưng cần xác nhận counter và đơn vị của từng metric. Counter byte tích lũy khác tốc độ byte/giây. Tốc độ cổng vật lý khác băng thông circuit được cấp hoặc giới hạn shaping.

Ví dụ một cổng 1Gbps nối circuit chỉ được cấp 100Mbps. Nếu dashboard dùng 1Gbps làm mẫu số, traffic 90Mbps trông như 9%; so với circuit 100Mbps, nó đã là 90%. Chỉ số utilization cần mẫu số phù hợp mục tiêu vận hành.

Đơn vị cũng cần thống nhất: byte/giây nhân tám mới thành bit/giây, trước khi áp các tiền tố tương ứng. Không so một widget MB/s với một ngưỡng Mbps mà giữ nguyên số.

Các giá trị errors và discards là đầu mối theo định nghĩa của thiết bị. Không đồng nhất mọi discard với hỏng cáp; queue policy, congestion hoặc cơ chế nền tảng khác có thể liên quan. Phân biệt admin down, operational down và trạng thái dự kiến của cổng không dùng.

Counter có thể reset sau reboot hoặc thay đổi interface; định danh/ifIndex có thể đổi theo thiết bị. Kiểm tra nguồn và cách tính rate trước khi diễn giải một đỉnh bất thường thành sự cố traffic thật.

## 10. NetFlow Monitoring khác dữ liệu kết nối CNM

Datadog NetFlow Monitoring nhận flow records từ thiết bị có khả năng export, chẳng hạn NetFlow, IPFIX hoặc sFlow theo nhánh được hỗ trợ. Nó hữu ích để phân tích top talkers và traffic qua thiết bị/interface. Thu SNMP không phải điều kiện bắt buộc để nhận flow, dù metadata thiết bị có thể bổ sung giá trị. [Datadog: NetFlow Monitoring](https://docs.datadoghq.com/network_monitoring/netflow/).

Từ “flow” được dùng trong nhiều ngữ cảnh. CNM có dữ liệu kết nối từ góc nhìn host; NetFlow có record xuất từ thiết bị. Không giả định bật CNM là thiết bị đã gửi NetFlow, hoặc bật SNMP polling là traffic detail đã có.

Flow export có thể có sampling, thời gian timeout/flush và phạm vi interface khác nhau. Khi so volume với metric interface, cần hiểu bộ lọc, hướng ingress/egress và việc record đại diện phần lưu lượng nào.

Không cộng volume từ CNM, flow export và counter interface như ba tập độc lập. Cùng dữ liệu có thể được nhìn ở nhiều vị trí, thậm chí qua nhiều hop. Chọn nguồn phù hợp câu hỏi và đối chiếu có giải thích để tránh đếm lặp.

## 11. Network Path và APM bổ sung phần nào?

Network Path phục vụ phép đo đường đi từ một nguồn kiểm tra tới đích. Nó có thể bổ sung thông tin hop và đặc tính đường đo theo cấu hình, khác dữ liệu giao tiếp workload đã quan sát. Tính năng scheduled/dynamic tests cần được kiểm tra theo phiên bản và thiết lập thực tế. [Datadog: Network Path Setup](https://docs.datadoghq.com/network_monitoring/network_path/setup/).

Một hop không phản hồi phép đo không tự chứng minh nó làm rơi traffic ứng dụng. Thiết bị có thể giới hạn hoặc không trả loại phản hồi dùng trong phép kiểm tra. Đường đo cũng có thể khác theo giao thức, nguồn, thời điểm hoặc route.

APM giúp đọc request, span và dependency ở tầng ứng dụng khi được instrument. Nó trả lời câu hỏi như thời gian chờ SQL hay HTTP lỗi, nhưng không tự cung cấp toàn bộ counter cổng switch. CNM có thể thấy kết nối mà ứng dụng chưa được instrument, nhưng cũng không thay mọi ngữ nghĩa request của APM.

Giữ mỗi nguồn ở đúng vai trò: APM cho ngữ cảnh request, CNM cho giao tiếp workload, NDM cho sức khỏe thiết bị, NetFlow cho traffic xuất từ thiết bị và Network Path cho phép đo đường đi. Không cần bật tất cả nếu câu hỏi hiện tại đã có bằng chứng đủ.

## 12. Tags và identity quyết định khả năng nối dữ liệu

Với CNM, cần xác nhận endpoint được gắn đúng service, environment, cluster, namespace hoặc zone mà query sử dụng. Metadata thiếu có thể làm traffic hiện dưới IP hoặc nhóm chưa phân giải. Không xóa traffic đó khỏi điều tra chỉ vì nhãn chưa đẹp.

Với NDM, cần quản lý định danh thiết bị, site/location, role, vendor/model và interface. Địa chỉ quản lý trùng ở hai mạng tách biệt phải được phân biệt trong thiết kế namespace/identity phù hợp. Tên collector không nên được nhầm thành tên mọi thiết bị nó đọc.

Ví dụ danh mục tự thiết kế để phối hợp hai nhóm:

```text
workload group: orders-api / staging / cluster-a
network area:  staging-rack-a
uplink owner:  network-platform
collector:     collector-staging-01
```

Danh mục chỉ gợi điểm nối; nó không chứng minh mỗi packet orders đã đi qua một interface cụ thể. Muốn gán quan hệ đó cần topology, route, flow hoặc dữ liệu phù hợp khác.

Giữ số giá trị tag có kiểm soát. Không thêm request ID, session ID hoặc toàn bộ DNS name ngẫu nhiên vào custom metric tag. Định danh chi tiết nên ở nguồn tra cứu phù hợp và tuân theo phạm vi dữ liệu được phép gửi.

## 13. NAT, proxy, load balancer và service mesh tạo ranh giới

Traffic từ ứng dụng có thể đi qua proxy hoặc sidecar, đổi IP bởi NAT rồi tới load balancer. Một quan sát ở host có thể thấy peer gần nhất hoặc một identity được hệ thống phân giải, tùy khả năng thu và metadata.

Điều tra bằng cách vẽ từng đoạn:

```text
Ứng dụng -> sidecar/proxy -> load balancer -> backend
```

Xác nhận nguồn nào nhìn được đoạn nào. Không suy một endpoint proxy đại diện duy nhất cho mọi backend phía sau; cũng không gán IP công khai dùng chung cho một dịch vụ cụ thể khi chưa có dữ liệu nhận diện.

Mã hóa không xóa mọi thông tin kết nối như địa chỉ và lượng traffic có thể quan sát, nhưng cũng không bảo đảm nhìn thấy nội dung request. Giao thức, TLS termination và vị trí instrumentation quyết định ngữ nghĩa nào có được. Không coi CNM là hệ thống tự giải mã mọi payload.

Với UDP hoặc giao thức không mang đặc tính giống TCP, không áp nguyên cách đọc RTT/retransmission của TCP. Tính năng và metric có thể khác; kiểm tra dữ liệu thực của workload thay vì lấy một bảng TCP đại diện toàn mạng.

## 14. Tình huống chọn CNM làm điểm bắt đầu

Sau deploy, chỉ nhóm pod orders ở một zone gọi inventory chậm hơn. Nhóm mạng chưa thấy uplink nào bị báo lỗi. Câu hỏi đầu là nhóm workload nào bị ảnh hưởng và traffic đi tới đâu.

Quy trình có thể là lọc environment, client workload và đích trong CNM; tách theo zone/host nếu tag có thật. Đọc throughput, RTT, retransmits và thất bại kết nối được thu trong cùng cửa sổ. Nối trace lỗi để xác định tác động request.

Nếu chỉ một nhóm host có bất thường mạng, kiểm tra cấu hình, route, DNS, policy hoặc tài nguyên của nhóm ấy. Nếu RTT bình thường nhưng trace cho thấy phần xử lý inventory kéo dài, chuyển sang ứng dụng/database theo bằng chứng.

NDM chưa cần là nơi đầu tiên nếu không có vấn đề thiết bị cụ thể, nhưng có thể bổ sung khi luồng bị ảnh hưởng cùng đi qua một vùng mạng. “NDM chưa có alert” không loại trừ sự cố vì polling, phạm vi và loại metric có giới hạn.

## 15. Tình huống chọn NDM làm điểm bắt đầu

Nhiều ứng dụng cùng suy giảm khi đi qua một khu vực mạng. Dashboard cho thấy một thiết bị có interface flapping hoặc lỗi tăng. Câu hỏi đầu là sức khỏe thiết bị/cổng và phạm vi ảnh hưởng.

Mở đúng device/interface theo thời gian. Kiểm tra trạng thái, traffic, errors/discards, dung lượng đúng và sự kiện thay đổi nếu đã thu. Đối chiếu thiết bị bên kia, topology và sự kiện cấu hình được phép xem.

Sau đó dùng CNM để khoanh nhóm workload bị tác động và APM để xác định request/nghiệp vụ. Có thể bổ sung flow records để nhận diện traffic tăng đột ngột trên đường ấy. Một biểu đồ utilization cao chỉ là một phần bằng chứng; vẫn cần xem queue, policy và metric được thiết bị cung cấp.

Không sửa routing, reset interface hoặc reboot thiết bị chỉ từ một đường metric. Kết quả của bước quan sát là giả thuyết và phạm vi đủ rõ để hành động vận hành theo quy trình đã được giao.

## 16. Kết hợp hai góc nhìn trong một cuộc điều tra

Giả sử lúc 09:40, API từ site A tới dịch vụ ở site B bắt đầu timeout. CNM cho thấy các cặp endpoint liên quan tăng RTT/retransmits. NDM cho thấy discards trên uplink site A cùng tăng; flow records ghi nhận một job sao lưu chiếm thêm lưu lượng.

Chuỗi bằng chứng có thể hỗ trợ giả thuyết cạnh tranh băng thông trên đoạn mạng ấy. Tuy nhiên, cần kiểm tra phạm vi nguồn, hướng traffic, tốc độ circuit và thời gian trước khi kết luận. Cả ba đường cùng tăng không tự loại trừ một nguyên nhân chung khác.

Báo cáo nên nêu mức chắc chắn:

```text
Đã xác nhận: nhóm giao tiếp A->B và uplink được chỉ định
có bất thường cùng cửa sổ; job backup tăng traffic trong record đã thu.

Chưa xác nhận: mọi timeout đều đi qua uplink đó;
chưa có phép kiểm chứng tác động của giới hạn job backup.
```

Nếu được phép thử thay đổi, giữ phạm vi nhỏ và điều kiện dừng. Theo dõi cả metric mạng lẫn kết quả ứng dụng sau thay đổi. Một interface hết discards nhưng API vẫn timeout cho biết còn phần nguyên nhân cần điều tra.

## 17. Lập ma trận phủ trước khi triển khai rộng

| Thành phần | CNM quan sát ở đâu? | NDM/nguồn thiết bị ở đâu? | Khoảng trống cần ghi |
| --- | --- | --- | --- |
| VM ứng dụng | Host được hỗ trợ | Thiết bị vùng mạng nếu có | Host chưa bật thu mạng |
| Kubernetes | Node/workload theo nhánh hỗ trợ | Underlay qua thiết bị quản lý được | Overlay/metadata và node không phủ |
| Managed database | Thường từ phía client và metadata có được | API/cloud metrics phù hợp | Không cài Agent vào host do provider quản lý |
| Switch/router | Không suy có CNM workload Agent | SNMP/API/profile | Model hoặc metric chưa hỗ trợ |
| SaaS bên ngoài | Góc nhìn phía client nếu quan sát được | Thường không có quyền quản lý thiết bị đích | Nội bộ mạng nhà cung cấp ngoài phạm vi |

Đây là mẫu hoạch định, không phải cam kết hỗ trợ từng nền tảng. Điền theo phiên bản, quyền và cấu hình thật. Mỗi khoảng trống cần được ghi như giới hạn của cuộc điều tra, không phải giá trị zero.

Đặc biệt với môi trường được quản lý chặt hoặc serverless, đừng mặc định có quyền triển khai thành phần host cần thiết. Chọn đường được hỗ trợ hoặc nguồn thay thế và đánh giá lại câu hỏi có thể trả lời.

## 18. Phác thảo cấu hình thử tối thiểu

Ví dụ khái niệm cho CNM trên host Linux đã đáp ứng yêu cầu, trong cấu hình system-probe tương ứng:

```yaml
network_config:
  enabled: true
```

Ba dòng trên chỉ thể hiện cờ chức năng, không bao gồm cài Agent, quyền, tương thích kernel, cách restart hay đặc thù container. Đối chiếu hướng dẫn triển khai chính thức của môi trường trước khi áp dụng.

Với NDM, ví dụ một thiết bị lab SNMPv3 trong cấu hình SNMP check:

```yaml
init_config:
  loader: core
  use_device_id_as_hostname: true

instances:
  - ip_address: '192.0.2.10'
    snmp_version: 3
    user: 'dd_monitor_lab'
    authProtocol: 'SHA256'
    authKey: 'ENC[lab_snmp_auth]'
    privProtocol: 'AES'
    privKey: 'ENC[lab_snmp_priv]'
    tags:
      - env:lab
      - location:lab-a
```

IP thuộc dải minh họa, không phải thiết bị có thể truy cập. Credential, thuật toán và view đọc phải khớp thiết bị; secret backend phải được cấu hình để giải quyết `ENC[...]`. SNMPv3 cần thiết lập đúng chế độ xác thực/bảo vệ mà hai phía hỗ trợ, không phải chỉ đổi số phiên bản trong YAML.

Chỉ cấu hình một đích được phép trong bài thử đầu. Autodiscovery là một thao tác quét/thu chủ động theo phạm vi; không mở cả mạng chỉ vì công cụ có hỗ trợ phát hiện tự động.

## 19. Quyền và dữ liệu cần quản lý

CNM có thể cần thành phần hệ thống và quyền quan sát ở host. NDM cần đường quản lý, SNMP credential hoặc token API của vendor. Cả hai đều có đường gửi telemetry tới Datadog và quyền người dùng xem dữ liệu đã gửi.

Quyền cho read-only monitoring không đồng nghĩa dữ liệu vô hại. IP, hostname, quan hệ dịch vụ, tên thiết bị, vị trí và topology có thể mô tả kiến trúc nội bộ. Review phạm vi thu, nơi lưu secret và ai được xem trước khi mở rộng.

Giữ credential riêng cho giám sát, giới hạn nguồn mạng và đối tượng quản lý khi thiết bị cho phép. Với secrets, dùng cơ chế phù hợp của Agent; placeholder không tự bảo vệ một mật khẩu đã bị ghi vào log hoặc kho mã. [Datadog: Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

Chẩn đoán bằng dữ liệu vừa đủ. Packet capture hoặc debug chuyên sâu có thể cần thiết trong một cuộc điều tra riêng nhưng có chi phí, quyền và dữ liệu khác; không bật rộng như bước mặc định để phân biệt CNM với NDM.

## 20. Dashboard và monitor theo hành động cần làm

Chuẩn bị một nhóm widget về tác động ứng dụng, một nhóm giao tiếp workload và một nhóm thiết bị liên quan. Ghi rõ nguồn, đơn vị, cửa sổ và bộ lọc. Không đặt throughput từ host cạnh rate interface rồi coi chúng là hai số phải bằng tuyệt đối.

Monitor CNM có thể khoanh cặp endpoint/nhóm giao tiếp theo vấn đề cần phát hiện. Monitor NDM có thể theo thiết bị/interface, trạng thái và dung lượng. Ngưỡng phải gắn với vai trò: cổng dự phòng administratively down có thể là trạng thái dự kiến, khác uplink đang phục vụ tự rơi.

Tính đến chu kỳ polling, thời gian flow export và độ trễ telemetry. Một sự kiện ngắn có thể nằm giữa hai lần polling; trap hoặc nguồn khác chỉ hữu ích nếu đã được thu đúng. Không có dữ liệu cần cách xử lý riêng, tránh để collector ngừng chạy biến thành thiết bị khỏe.

Không tạo alert cho mọi cạnh mới mà chưa có ngữ cảnh. Deploy, autoscaling và batch hợp lệ có thể tạo quan hệ mới. Chọn cảnh báo có owner và bước kiểm tra rõ, đồng thời kiểm chứng nó trên dữ liệu đại diện trước khi dùng để gọi trực.

## 21. Thực hành phân biệt trong môi trường lab

Chuẩn bị hai host/workload được phép quan sát và, nếu có, một thiết bị lab hỗ trợ nguồn quản lý phù hợp. Không cần sở hữu switch thật để hoàn thành phần khái niệm; có thể dùng dữ liệu minh họa và ghi rõ phần NDM chưa nghiệm thu.

### Bước 1: Chọn câu hỏi và phạm vi

Ví dụ CNM: xác nhận workload A có giao tiếp với B và một đích ngoài. Ví dụ NDM: xác nhận collector đọc được đúng thiết bị/interface lab. Ghi owner, địa chỉ, nguồn, thời gian và số lượng đích cho phép.

### Bước 2: Kiểm tra điều kiện thu

Với CNM, xác nhận platform, Agent và thành phần mạng theo hướng dẫn phù hợp. Với NDM, xác nhận management route, SNMP/API, credential và profile. Không sửa một lỗi bằng cách mở rộng toàn bộ quyền hoặc phạm vi mạng.

### Bước 3: Tạo hoạt động nhỏ có thể nhận diện

Gửi số request giới hạn giữa A và B, ghi timestamp và tên workload. Không gây packet loss, làm đầy uplink hay flap interface trên hệ thống dùng chung để có một đường metric bất thường.

### Bước 4: Đọc hai màn hình theo câu hỏi

Trong CNM, tìm giao tiếp và tag đúng; ghi volume cùng các metric có thật. Trong NDM, kiểm tra identity thiết bị, interface, trạng thái và metric liên quan. Chú thích phần chưa có dữ liệu thay vì tự coi là zero.

### Bước 5: Giải thích một giới hạn

Chọn một điều chưa thể biết, chẳng hạn CNM không xác nhận cổng vật lý cụ thể, hoặc SNMP không cho biết service nào tạo traffic. Đề xuất đúng nguồn bổ sung cần thu mà chưa tự bật nếu ngoài phạm vi lab.

### Bước 6: Kết thúc

Dừng nguồn request thử, thu hồi debug/cấu hình không còn cần và kiểm tra collector chỉ còn các đích đã thống nhất. Lưu bảng bằng chứng và giới hạn. Kết quả học là chọn đúng góc nhìn, không phải cài càng nhiều chức năng càng tốt.

## 22. Mẫu ghi nhận để bàn giao

```text
Câu hỏi vận hành:
  Đối tượng, ảnh hưởng và cửa sổ thời gian:

Góc nhìn đã chọn:
  CNM / NDM / nguồn bổ sung và lý do:

Phạm vi thu:
  Host/workload hoặc device/interface:
  Agent/platform/profile/protocol:
  Tag và identity đã xác nhận:

Bằng chứng:
  Giao tiếp hoặc trạng thái được nhìn thấy:
  Metric, đơn vị, hướng và aggregation:
  Map thể hiện loại quan hệ nào:

Giới hạn:
  Endpoint chưa phân giải, thiết bị/đoạn đường chưa phủ:
  Polling/sampling/export delay và dữ liệu chưa có:

Bước tiếp:
  Giả thuyết cần kiểm chứng, nguồn bổ sung và owner:
  Điều kiện dừng/thu hồi cấu hình thử:
```

Phân biệt được CNM và NDM nghĩa là chọn nguồn theo câu hỏi: giao tiếp giữa workload hay sức khỏe thiết bị/interface. Khi kết hợp, giữ rõ nguồn, thời gian và phạm vi của từng bằng chứng để biến một triệu chứng mạng rộng thành một cuộc điều tra có thể kiểm tra và hành động.
