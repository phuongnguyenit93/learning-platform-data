# Phân tích lưu lượng theo service, pod, host và availability zone

Một biểu đồ tổng lưu lượng có thể cho biết hệ thống đang truyền nhiều dữ liệu hơn, nhưng chưa chỉ ra dịch vụ nào tạo traffic, nhóm pod nào lệch tải hay bao nhiêu dữ liệu đi qua availability zone khác. Phân tích theo các chiều service, pod, host và zone giúp thu hẹp phạm vi từ một triệu chứng chung xuống nhóm giao tiếp có thể kiểm tra.

Bài học thuộc chương **Mạng và phụ thuộc**, sử dụng Datadog Cloud Network Monitoring (CNM) để lọc, nhóm và đối chiếu traffic. Trọng tâm là cách đọc dữ liệu, giữ đúng hướng client/server và nối metadata. Những tên workload, zone, query và số liệu trong bài là ví dụ tự dựng; không phải kết quả đã thu từ hệ thống thật.

## 1. Bốn chiều trả lời bốn câu hỏi

| Chiều phân tích | Câu hỏi chính | Khi nào dùng |
| --- | --- | --- |
| Service | Chức năng nào đang giao tiếp với phụ thuộc nào? | Khoanh quan hệ nghiệp vụ và owner |
| Pod | Replica cụ thể nào tạo hoặc nhận traffic bất thường? | Điều tra rollout, lệch tải và pod ngắn hạn |
| Host/node | Bất thường có tập trung trên một máy không? | Kiểm tra nền tảng, tài nguyên và phạm vi node |
| Availability zone | Giao tiếp ở trong hay giữa các vùng sẵn sàng? | Phân bố, locality, khả năng chịu lỗi và chi phí |

Không cần group cả bốn chiều ngay từ đầu. Một bảng có quá nhiều tổ hợp sẽ khó đọc và tạo nhiều nhóm nhỏ. Chọn chiều trả lời giả thuyết hiện tại, giữ các chiều còn lại làm bộ lọc hoặc bước đi sâu tiếp theo.

Một quy trình dễ tái hiện là: xác định cặp service, tìm pod lệch, xem các pod đó thuộc host nào rồi kiểm tra phân bố zone. Thứ tự có thể đổi nếu triệu chứng ban đầu đã chỉ rõ một node hoặc một zone.

## 2. Kiểm tra điều kiện quan sát trước khi đọc số

CNM cần được bật trên các host/nền tảng được hỗ trợ, cùng metadata liên quan. Cài Agent cho metrics hạ tầng chưa chứng minh thành phần thu mạng đã hoạt động. Kernel, Agent, container platform và môi trường được quản lý có yêu cầu khác nhau. [Datadog: CNM Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Lập một danh sách phạm vi ngắn:

```text
Workload/host đã bật thu mạng:
Cluster, account, region và môi trường:
Traffic quan trọng nào được quan sát từ phía nào:
Tag service/pod/host/zone nào có dữ liệu thực:
Khoảng thời gian và khoảng trống đã biết:
```

Một phía không cài Agent vẫn có thể được nhìn từ phía được quan sát, nhưng mức phân giải metadata có thể khác. Không suy một row chỉ có IP nghĩa là traffic ngoài hệ thống hoặc lưu lượng không quan trọng.

Dùng một giao tiếp bình thường đã biết để kiểm tra pipeline. Nếu không thấy, phân biệt chưa tạo traffic, sai bộ lọc, chưa tới chu kỳ dữ liệu, thiếu quyền thành phần thu hoặc thiếu tag. Đừng bắt đầu bằng kết luận “dịch vụ không gọi nhau”.

## 3. Client/server khác hướng byte truyền

Trong CNM, vai trò client/server gắn với bên khởi tạo và bên đáp ứng kết nối. Một kết nối do A mở tới B vẫn có thể truyền phần lớn byte từ B về A. Đảo bộ lọc thành B làm client không tương đương việc xem phản hồi của kết nối A đã mở. [Datadog: Network Analytics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/).

Ví dụ API gọi kho dữ liệu: request có 2KB, response có 800KB. Client vẫn là API. Khi đọc Volume Sent/Received hoặc Throughput Sent/Received, xác nhận góc nhìn của nguồn trong giao diện và ghi rõ metric đã chọn.

Mỗi bảng kết quả cần trả lời được ba việc: ai khởi tạo kết nối, nhóm đích là gì và đang đo byte theo chiều nào. Không viết “traffic A→B là 20GB” nếu chưa rõ đó là sent, received hay tổng hai hướng của tập kết nối ấy.

Đối với proxy, streaming hoặc giao thức không giống một request–response đơn giản, giữ ngữ nghĩa ở tầng kết nối. Vai trò client không tự có nghĩa là người dùng cuối, và số connection không tự bằng số request ứng dụng.

## 4. Phân biệt service ứng dụng với Kubernetes Service

`service` mô tả một định danh dịch vụ trong tagging/observability. Kubernetes Service là tài nguyên cung cấp cách truy cập một nhóm endpoint. Hai tên có thể giống nhau theo quy ước của tổ chức nhưng không mặc nhiên là một đối tượng.

Một app có thể dùng nhiều Kubernetes Service; một pod có thể chứa app và sidecar; một workload có thể giao tiếp trực tiếp tới IP hoặc qua proxy. Vì vậy cần xác nhận service tag xuất phát từ đâu và đang đại diện app, container hay nhóm khác.

CNM có các tag phía client/server cho service, pod, namespace, cluster và những chiều hạ tầng khác. Sử dụng facet thực tế thay vì đoán tên field từ một sản phẩm khác. [Datadog: CNM Tags Reference](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/).

Không lấy tên pod có suffix rollout làm service ổn định dài hạn. Khi đặt tên nhất quán cho service, có thể theo xu hướng qua nhiều lần tạo lại pod; khi cần điều tra một bản lỗi, đi sâu tới pod và thời gian cụ thể.

## 5. Chuẩn bị bảng ánh xạ metadata

Ví dụ giả định dùng trong bài:

| Service | Pod | Host/node | Zone |
| --- | --- | --- | --- |
| orders-api | orders-a1 | node-a1 | zone-a |
| orders-api | orders-b1 | node-b1 | zone-b |
| orders-api | orders-b2 | node-b2 | zone-b |
| inventory-api | inventory-a1 | node-a2 | zone-a |
| inventory-api | inventory-b1 | node-b3 | zone-b |

Bảng chỉ là cách nghĩ về quan hệ tại một thời điểm. Một pod có thể bị tạo lại, đổi node hoặc IP được tái sử dụng. Khi điều tra lịch sử, đối chiếu metadata của giai đoạn ấy, không chỉ trạng thái cluster hiện tại.

Host trong dữ liệu CNM cần được đối chiếu với node hoặc instance thực. Tên hiển thị không luôn trùng tên node mà người vận hành Kubernetes quen dùng. Ghi identity cần thiết khi bàn giao để người khác tìm đúng tài nguyên.

Nếu service hoặc zone của một endpoint chưa được phân giải, giữ nó thành nhóm chưa xác định riêng. Không gán zone của collector cho mọi endpoint mà collector quan sát, và không gán một IP dùng chung cho một app duy nhất khi chưa có bằng chứng.

## 6. Khóa một cửa sổ và bộ lọc nền

Chọn khoảng thời gian tuyệt đối khi điều tra một sự cố. Ghi múi giờ, thời điểm deploy/autoscale và phạm vi account/region/cluster. Đừng so bảng service ở 30 phút với bảng pod ở 5 phút rồi suy một phần trăm phân bố.

Một bộ lọc nền nên chứa environment và phạm vi cần phân biệt. Nhưng mỗi điều kiện đều có thể loại dữ liệu thiếu tag. Ví dụ yêu cầu cả `client_env:staging` và `server_env:staging` sẽ bỏ endpoint đích không có tag env, dù client staging thực sự gọi nó.

Vì vậy làm hai lượt khi cần: một lượt giữ phạm vi client chắc chắn, sau đó xem các nhóm server đã phân giải và chưa phân giải. Chỉ lọc phía server khi đó là chủ ý của câu hỏi.

Lưu query, Group By, metric, hướng byte, thời gian và các tùy chọn ẩn/hiện traffic. Một link dashboard chỉ có ích nếu giữ được đủ ngữ cảnh để người nhận tái hiện cùng tập dữ liệu.

## 7. Bắt đầu theo service để chọn phụ thuộc

Trong Network Analytics, chọn cách xem client và server theo service. Lọc một client cụ thể để xem nhóm đích; sau đó khóa một cặp nếu cần phân tích sâu. Ví dụ query CNM minh họa:

```text
client_service:orders-api server_service:inventory-api
```

Đây là cú pháp tìm kiếm trong CNM, không phải metrics query dùng trực tiếp ở mọi widget hoặc monitor. Service phải thực sự tồn tại trong dữ liệu. Chọn các giá trị từ facet để tránh nhầm tên.

Một bảng giả định trong cùng 15 phút, theo **volume gửi từ client**:

| Client | Server | Volume quan sát | Câu hỏi tiếp theo |
| --- | --- | --- | --- |
| orders-api | inventory-api | 12GiB | Có tăng số lần gọi, payload hay retry? |
| orders-api | orders-db | 3GiB | Tải/query mix có đổi không? |
| orders-api | external endpoint | 1GiB | Metadata đích và owner là gì? |

Đọc thêm volume nhận nếu phản hồi có thể chiếm phần lớn. Một phụ thuộc có volume thấp vẫn có thể quan trọng với latency hoặc tính đúng. Ưu tiên điều tra theo tác động, không chỉ xếp hạng byte.

## 8. Tách volume, throughput và mức sử dụng link

Volume là lượng byte trong giai đoạn, throughput là tốc độ theo thời gian. Hai cửa sổ dài khác nhau có thể có volume khác chỉ vì thời gian quan sát, dù tốc độ tương đương.

Nếu đo 600MB truyền đều trong 60 giây theo hệ thập phân, tốc độ trung bình là 10MB/s, tương đương 80Mb/s. Ví dụ toán học này chưa nói đường link bận bao nhiêu phần trăm: còn cần dung lượng đúng và phạm vi traffic thực sự đi qua link.

Đừng đồng nhất volume CNM của một service với tổng traffic interface vật lý. Overlay, proxy, vị trí quan sát, protocol và traffic khác có thể làm phạm vi khác nhau. Muốn đánh giá link utilization cần dữ liệu interface/circuit phù hợp.

Mức traffic giảm cũng không tự chứng minh đã tối ưu. Có thể request bị từ chối sớm, job ngừng hoặc nguồn thu mất dữ liệu. Đối chiếu request, lỗi, throughput nghiệp vụ và sức khỏe collector để diễn giải.

## 9. Chuẩn hóa theo workload khi so sánh

Một service tăng từ 10GiB lên 20GiB trong cửa sổ bằng nhau có thể do nhu cầu tăng gấp đôi. Để đánh giá hiệu quả, cần xem byte trên đơn vị công việc phù hợp và cùng phạm vi.

```text
Trước:  10GiB / 100.000 tác vụ = mức byte/tác vụ cơ sở
Sau:    20GiB / 200.000 tác vụ = mức byte/tác vụ tương đương
```

Nếu sau vẫn 100.000 tác vụ, mới có cơ sở đặt giả thuyết payload, số lần gọi, retry hoặc đường đi đã thay đổi. Không dùng request từ toàn API làm mẫu số cho traffic chỉ thuộc một endpoint nhỏ mà không ghi rõ.

Với nhiều loại tác vụ, tách nhóm có ý nghĩa như xử lý batch và gọi đồng bộ. Một tỷ lệ trung bình chung có thể đổi vì mix workload. Nếu không có dữ liệu ghép được, báo giới hạn thay vì tự gán tỷ lệ cho từng pod.

Byte/tác vụ từ dữ liệu đã tổng hợp là chỉ số phân tích, không phải phép nối chính xác từng packet vào mỗi request. Để hiểu một yêu cầu cụ thể, cần trace/log hoặc dữ liệu tương quan được hỗ trợ.

## 10. Đi sâu theo pod để tìm lệch tải

Giữ bộ lọc cặp service và cửa sổ, chuyển chiều client sang pod. Các field như `client_pod_name` hoặc `server_pod_name` cần được chọn từ dữ liệu thực; dùng namespace/cluster để phân biệt tên trùng.

Ví dụ volume gửi tới inventory của orders:

| Pod client | Volume | Số tác vụ giả định cùng phạm vi |
| --- | --- | --- |
| orders-a1 | 2GiB | 20.000 |
| orders-b1 | 2GiB | 20.000 |
| orders-b2 | 8GiB | 80.000 |

Pod b2 có nhiều byte nhưng byte/tác vụ chưa chắc cao hơn; nó đang nhận nhiều công việc hơn. Cần kiểm tra phân phối traffic, shard, leader, queue partition hoặc routing trước khi quy lỗi cho ứng dụng.

Nếu b2 có 8GiB nhưng chỉ 20.000 tác vụ tương đương, tìm payload lớn, retry, kết nối khác hoặc metadata gán sai. Xem volume nhận và connections để hình thành giả thuyết; không dùng một cột volume để kết luận rò rỉ dữ liệu hay lỗi network.

Đừng mở group pod cho toàn hạ tầng và cả tháng ngay từ đầu. Khoanh service, thời gian và cụm trước để kết quả có thể đọc và tái hiện.

## 11. Pod đổi vòng đời cần giữ thời gian và owner

Sau rollout, tên pod mới không chứng minh phụ thuộc mới. Có thể cùng service đang tiếp tục giao tiếp với cùng đích bằng một identity ngắn hạn khác. So service/deployment để đọc xu hướng dài hạn, pod để điều tra trường hợp cụ thể.

Ghi thời điểm pod bắt đầu phục vụ, restart, node và version khi nguồn có. Nếu một pod chỉ tồn tại vài phút trong cửa sổ 30 phút, không so trực tiếp tổng byte của nó với pod sống đủ cửa sổ rồi gọi là tải thấp.

Một pod có sidecar có thể có nhiều đoạn giao tiếp. Cùng request đi qua app→proxy và proxy→server có thể được quan sát thành các đoạn khác nhau. Không cộng tất cả như các giao dịch nghiệp vụ độc lập.

Nếu traffic bị gán vào container/proxy thay vì app service mong muốn, kiểm tra metadata và topology trước. Tạo custom facet chỉ giúp tìm/nhóm một tag đã có, không tự thu bổ sung metadata còn thiếu hoặc sửa attribution.

## 12. Chuyển sang host/node để tìm phạm vi chung

Giữ pod hoặc nhóm service đáng chú ý rồi xem host tương ứng. Ví dụ nhiều pod khác nhau cùng trên node-b2 có tăng retransmits, trong khi cùng workload trên node khác bình thường. Đây là đầu mối cho giả thuyết phạm vi host hoặc đường mạng liên quan node.

Cần bổ sung CPU, memory, network interface, DNS, connection tracking hoặc dữ liệu nền tảng phù hợp môi trường. Danh sách ấy là các hướng kiểm tra, không phải kết luận node đã hết tài nguyên. Một thay đổi ở upstream cũng có thể tác động nhóm pod cùng nhận một loại workload.

Phân biệt hai câu: “một host phát nhiều byte” và “một host có chất lượng giao tiếp kém”. Host có nhiều pod hoặc nhận shard lớn có thể hợp lệ tạo nhiều byte. Khi so lỗi/retransmits, cần đọc cùng lượng traffic và ý nghĩa metric, không biến count thành tỷ lệ packet loss bằng một mẫu số không tương thích.

Nếu nghi vấn theo server host, đổi đúng phía server để khoanh. Chuyển client host sang server host mà không ghi nhận có thể làm người đọc hiểu sai phía gây triệu chứng.

## 13. Phân tích theo availability zone bằng ma trận có hướng

Sau khi khóa phạm vi, nhóm client và server theo zone. Ví dụ ma trận tự dựng, cùng một metric **volume gửi từ client** và cùng cửa sổ:

| Client zone / Server zone | zone-a | zone-b | Chưa rõ |
| --- | --- | --- | --- |
| zone-a | 300GiB | 180GiB | 20GiB |
| zone-b | 320GiB | 300GiB | 30GiB |

Ô a→b và b→a đại diện các tập kết nối theo vai trò đã chọn; không mặc định chúng là request và response đối xứng của nhau. Phần phản hồi có metric nhận tương ứng trong phạm vi kết nối cần đọc riêng.

Ma trận giúp nhìn tập trung: client zone-b gửi nhiều sang zone-a, nhưng cần biết dịch vụ nào và vì sao. Đi sâu bằng cách lọc cặp zone rồi group service, hoặc giữ client service và group server zone.

Một ví dụ query với tên zone thực phải thay theo dữ liệu:

```text
client_availability-zone:zone-a server_availability-zone:zone-b
```

Không sử dụng tên `zone-a` trong ví dụ như giá trị mặc định của provider. Nó chỉ là nhãn giả để giữ bài học độc lập với một account cụ thể.

## 14. Tính tỷ trọng cross-AZ cùng phần chưa biết

Đừng bỏ các endpoint thiếu zone khỏi mẫu số mà không chú thích. Ví dụ theo cùng hướng byte và phạm vi:

```text
Trong cùng zone đã xác định: 300GiB
Giữa hai zone đã xác định:   500GiB
Chưa xác định zone:          200GiB
Tổng quan sát:              1000GiB
```

Tỷ trọng cross-AZ trong phần đã biết là 500/800 = 62,5%. So với toàn bộ volume quan sát, phần cross-AZ đã xác nhận là 50%. Hai con số trả lời hai câu hỏi khác nhau; cần báo thêm 20% chưa phân loại.

Nếu 200GiB chưa biết dần được phân giải sau cải thiện metadata, tỷ trọng hiển thị có thể đổi dù traffic thật không đổi. Theo dõi chất lượng metadata cùng chỉ số locality để tránh kết luận sai một thay đổi vận hành.

Trong phạm vi được hỗ trợ, CNM có neutral tag `intra_availability_zone` với giá trị phân biệt cùng zone, khác zone hoặc chưa biết; khả năng áp dụng có ngoại lệ theo provider. Kiểm tra trước khi dùng làm bộ lọc, nhất là với Azure. [Datadog: neutral tags](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/#neutral-tags).

## 15. Zone phải được đọc cùng provider, account và region

Tên zone không phải định danh toàn cầu. Nếu cùng nhãn ngắn xuất hiện ở hai region/provider, không thể xem chúng là cùng địa điểm. Với nhiều account, cần kiểm tra quy tắc ánh xạ của nhà cung cấp.

Trên AWS, AZ ID là định danh nhất quán để đối chiếu vị trí giữa account. Một số mapping AZ name có thể khác theo account/điều kiện lịch sử; không dựa duy nhất vào hậu tố tên để kết luận locality xuyên account. [AWS: AZ IDs](https://docs.aws.amazon.com/global-infrastructure/latest/regions/az-ids.html).

Ghi account, region và identity zone cần thiết trong hồ sơ. Nếu tag zone của managed endpoint chưa có hoặc chỉ mô tả load balancer/gateway, không tự suy đó là zone backend thực sự xử lý.

Cross-AZ không mặc nhiên là thiết kế sai. Replication, quorum, cân bằng tải và khả năng chịu lỗi có thể yêu cầu giao tiếp giữa zone. Mục tiêu là giải thích và tối ưu phần không cần thiết trong khi giữ yêu cầu độ sẵn sàng và tính đúng.

## 16. Từ cross-AZ volume tới giả thuyết chi phí

CNM giúp tìm service/zone tạo nhiều traffic để ưu tiên điều tra chi phí. Đối chiếu theo region, zone và phụ thuộc có thể tìm ra các đường giao tiếp cần xem lại. [Datadog: Manage Cloud Traffic Costs with CNM](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/guide/manage_traffic_costs_with_cnm/).

Nhưng volume quan sát không tự bằng đơn vị tính phí. Hóa đơn còn tùy dịch vụ, hướng tính phí, loại đường đi, gateway/load balancer, biểu giá, ngoại lệ và cách nguồn đo đếm. Cần billing data và định nghĩa nguồn tương ứng trước khi đưa ra con số tiền.

Một cách ghi đề xuất phù hợp:

```text
Đã xác nhận traffic orders-api tới dữ liệu ở zone khác tăng
trong phạm vi quan sát. Cần đối chiếu billing và đường đi
để định lượng chi phí, rồi thử giảm byte/tác vụ hoặc cải thiện locality.
```

Không gom mọi service vào một zone chỉ để giảm traffic. Thay đổi locality cần đánh giá failover, phân phối tải, tính nhất quán và năng lực từng zone. Có thể giảm payload, batch, cache hoặc retry trước khi đổi kiến trúc đặt workload, tùy bằng chứng thực tế.

## 17. Giữ nguyên ý nghĩa khi dùng Network Map

Sau khi đọc bảng, dùng Network Map để xem nhóm quan hệ. Chọn node theo service, pod, host hoặc zone theo giả thuyết; chọn metric cạnh rõ ràng như throughput, rồi giữ cùng bộ lọc và cửa sổ.

Map có thể dùng grouping/clustering và bộ lọc hiển thị để xử lý nhiều node/cạnh. Một cạnh không xuất hiện trên view hiện tại không tự chứng minh không có giao tiếp; nó có thể nằm ngoài thời gian, bị lọc, gom nhóm hoặc chưa được quan sát. [Datadog: Network Map](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_map/).

Ví dụ hình khái niệm, không phải hop vật lý:

```mermaid
flowchart LR
    A[orders-api tại zone-a] --> C[inventory tại zone-a]
    B[orders-api tại zone-b] --> C
    B --> D[inventory tại zone-b]
```

Sơ đồ cho thấy những quan hệ muốn kiểm tra. Nó không mô tả switch/router mà packet đi qua. Dùng nguồn topology/Network Path hoặc telemetry thiết bị nếu cần điều tra đường hop hay cổng vật lý.

Khi đính kèm map, kèm mô tả metric cạnh, node đại diện gì và có ẩn nhóm unresolved không. Ảnh đẹp nhưng thiếu các thông tin ấy khó dùng làm bằng chứng.

## 18. Xử lý traffic chưa phân giải và địa chỉ dùng chung

Một row `N/A`, untagged hoặc IP chưa gắn service có thể do endpoint ngoài phạm vi Agent, metadata thiếu, dịch vụ quản lý hoặc cấu trúc proxy/NAT. Không quy mọi nhóm này thành internet egress.

Khoanh bằng IP/port/domain nếu nguồn hỗ trợ, rồi đối chiếu inventory và cấu hình được phép xem. DNS resolution hoặc cloud metadata có thể bổ sung nhận diện, nhưng không phải mọi IP/domain đều ánh xạ duy nhất một service.

Với private IP trùng giữa các mạng tách biệt, cần đúng network/account/cluster context. Một địa chỉ `10.x.x.x` không đủ làm định danh lâu dài xuyên toàn tổ chức.

Theo dõi tỷ lệ traffic chưa phân giải như một giới hạn chất lượng phân tích. Nếu chỉ group service đã biết, bảng có thể bỏ phần lớn volume khỏi câu chuyện. Giữ một lượt xem phần chưa phân giải trước khi chốt “đây là các phụ thuộc chính”.

## 19. NAT, proxy và load balancer cần đọc từng đoạn

Một đường request có thể gồm nhiều kết nối:

```text
App pod -> sidecar hoặc proxy -> load balancer -> backend
```

Ở từng đoạn, client/server, địa chỉ và tag có thể khác. Một endpoint load balancer ở một zone chưa chứng minh backend xử lý ở cùng zone. Một NAT IP dùng chung cũng không tự cho biết service nguồn nếu attribution chưa đủ.

Khi kết quả zone bất ngờ, kiểm tra xem đang nhóm theo zone của app, node, gateway hay endpoint đã phân giải. Ghi tên field thực tế, không rút tất cả thành một chữ “zone”.

Không tự cộng volume của các đoạn thành số byte nghiệp vụ. Cùng nội dung có thể được truyền qua nhiều kết nối, cộng thêm protocol và retry. Muốn định lượng overhead cần thiết kế phép so cùng ranh giới quan sát.

Nếu có khả năng xem pre/post-NAT trong nguồn đang dùng, đó là dữ liệu bổ sung để kiểm tra mapping, không phải bằng chứng hệ thống nhìn thấy mọi kiểu NAT ở mọi môi trường. Kiểm chứng một luồng mẫu có kiểm soát trước khi áp kết luận rộng.

## 20. Đọc chất lượng giao tiếp cùng lượng traffic

Tách hai câu hỏi: ai truyền nhiều, và nhóm giao tiếp nào bất thường. Một service ít byte có thể đang thất bại kết nối; một service nhiều byte có thể hoạt động bình thường theo nhu cầu.

Sau khi khoanh nhóm, xem các metric TCP và kết nối có thật trong nguồn. RTT là đặc tính round trip TCP theo cách đo, không phải thời gian thực hiện handler. Retransmits không tự là tỷ lệ loss chính xác của một cổng. Trên giao thức không phải TCP, không áp nguyên cách đọc ấy.

Đối chiếu request errors/latency ở APM hoặc tín hiệu ứng dụng để biết tác động nghiệp vụ. Một connection tồn tại lâu có thể mang nhiều request; lượng kết nối mới tăng có thể liên quan pool, keepalive hoặc churn, nhưng cần dữ liệu ứng dụng để xác nhận.

Không lấy tổng retransmits chia byte để đặt nhãn “packet loss %”. Tử và mẫu phải có đơn vị/ngữ nghĩa tương thích, theo chỉ số được nguồn hỗ trợ. Nếu chỉ có count và volume, báo chúng như hai đại lượng riêng.

## 21. Tình huống: traffic cross-AZ tăng sau rollout

Giả sử tổng volume từ orders tới inventory tăng sau rollout, đồng thời phần cross-AZ tăng. Một quy trình kiểm tra theo tầng:

1. Xác nhận cửa sổ trước/sau bằng nhau, cùng hướng byte và collector vẫn thu đủ.
2. Theo service, kiểm tra chỉ một phụ thuộc tăng hay mọi đích đều tăng.
3. Theo workload, so số tác vụ và byte/tác vụ khi có mẫu số phù hợp.
4. Theo pod, tìm rollout có làm thay đổi phân bố tải hoặc replica không.
5. Theo host/zone, xác định pod mới được đặt ở đâu và đích phục vụ nằm ở đâu.
6. Kiểm tra retry, payload, routing và metadata thay đổi cùng thời gian.

Có thể workload tổng tăng hợp lệ, pod mới tập trung ở zone-b còn inventory chủ yếu ở zone-a. Cũng có thể volume tăng vì retry chứ không chỉ vì placement. Cần tách giả thuyết bằng số lượt, lỗi và cấu hình thực.

Nếu sau đó thử thay routing/locality trong lab hoặc canary được phép, giữ đo latency, lỗi và khả năng failover cùng volume. Traffic cross-AZ giảm nhưng tỷ lệ thành công giảm không phải kết quả có thể chấp nhận chỉ dựa trên chỉ số mạng.

## 22. Thực hành theo bốn chiều trong lab

Chuẩn bị workload A gọi B trên host/nền tảng được hỗ trợ, tags đã xác nhận và một cửa sổ thử có hạn mức. Nếu không có nhiều zone thật, dùng dữ liệu minh họa cho phần ma trận, không tự gán tag zone giả lên production để tạo kết quả mong muốn.

### Bước 1: Lập câu hỏi

Ghi cặp giao tiếp, environment, cluster và metric sent/received muốn đo. Xác định workload nào được quan sát, chỗ nào thiếu. Chọn cửa sổ tuyệt đối và ghi mốc bắt đầu/kết thúc.

### Bước 2: Tạo hoạt động nhỏ

Gửi số request giới hạn với dữ liệu giả. Ghi số công việc và kích thước payload đại diện. Không tạo burst gây nghẽn, packet loss hoặc đổi routing trên mạng dùng chung chỉ để có đồ thị rõ.

### Bước 3: Xem service

Lọc client service, xem tất cả đích gồm nhóm chưa phân giải. Sau đó khóa cặp service. Ghi volume, throughput và metric chất lượng có được; chụp/lưu query cùng settings nếu cần báo cáo.

### Bước 4: Xem pod và host

Giữ nguyên phạm vi, đổi chiều group đang điều tra sang pod rồi host. Xác nhận mapping theo cùng thời gian. Nếu không có pod ở môi trường host thuần, ghi không áp dụng và thực hiện phần host đầy đủ.

### Bước 5: Xem zone

Nhóm theo cặp zone hoặc chiều service→zone phù hợp. Tách cùng zone, khác zone và chưa rõ. Tính một tỷ trọng có mẫu số được chú thích; không chuyển trực tiếp thành chi phí tiền.

### Bước 6: Viết kết luận có giới hạn

Nêu điều đã xác nhận, giả thuyết còn lại và nguồn cần thêm. Dừng nguồn tạo tải, thu hồi debug/cấu hình thử không cần, kiểm tra không mở rộng phạm vi thu ngoài dự kiến. Không có đủ metadata là một kết quả cần xử lý, không phải lý do điền các ô bằng suy đoán.

## 23. Lưu view và monitor có phạm vi hợp lý

Một view vận hành hữu ích có thể gồm service pairs quan trọng, pod/host bất thường trong cửa sổ ngắn và ma trận zone có phần chưa rõ. Tách view khám phá chi tiết khỏi dashboard dài hạn cần identity ổn định.

Khi tạo monitor, chọn điều kiện gắn với hành động: traffic tăng bất thường so workload, failures ở nhóm giao tiếp trọng yếu hoặc chất lượng thu bị mất. Kiểm tra loại metric, group và cú pháp của monitor; query trên CNM Analytics không nhất thiết dán nguyên vào mọi loại monitor được.

Tính đến vòng đời pod và số lượng nhóm. Một monitor group theo pod ngắn hạn có hành vi no data khác view theo service. Đừng để pod cũ biến mất liên tục tạo thông báo không có owner. Chọn chiều cảnh báo ổn định nếu hành động thực tế thuộc cả deployment/service.

Với chỉ số locality, theo dõi phần chưa biết và độ đầy đủ trước khi dùng phần trăm làm điều kiện tự động. Thiếu zone của server không được coi là cùng zone, và việc metadata được sửa không nên bị hiểu thành routing vừa đổi.

## 24. Mẫu bàn giao một phân tích traffic

```text
Câu hỏi và thời gian:
  Tác động, cửa sổ tuyệt đối và múi giờ:

Phạm vi:
  Provider/account/region/cluster/environment:
  Host/workload đã phủ và phần chưa quan sát:

Query:
  Client filters / server filters / neutral filters:
  Client group / server group:
  Metric sent/received, đơn vị và aggregation:
  Map filters, unresolved traffic và giới hạn hiển thị:

Kết quả theo tầng:
  Service pair chính:
  Pod hoặc host khác biệt:
  Zone, tỷ trọng cùng/khác/chưa biết và mẫu số:
  Workload normalization nếu có:

Bằng chứng bổ sung:
  APM/logs, deployment, topology, device hoặc billing:

Kết luận:
  Điều xác nhận, giả thuyết và giới hạn:
  Bước kiểm chứng tiếp, owner và phạm vi được phép:
```

Phân tích đạt yêu cầu khi người khác có thể dựng lại cùng tập dữ liệu và hiểu mỗi con số đại diện hướng nào, nhóm nào, thời gian nào. Service giúp khoanh phụ thuộc, pod và host giúp tìm nơi tập trung bất thường, còn zone giúp kiểm tra phân bố và locality. Giữ metadata chưa biết và ranh giới quan sát trong kết luận để các quyết định vận hành dựa trên bằng chứng đủ rõ.
