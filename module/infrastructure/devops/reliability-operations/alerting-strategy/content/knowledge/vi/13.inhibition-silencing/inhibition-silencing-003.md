# Thiết kế điều kiện nhãn để tránh ức chế sai phạm vi

Inhibition trong Alertmanager giúp giảm nhiễu khi một sự cố gốc tạo ra nhiều cảnh báo thứ cấp. Ví dụ, khi một cluster mất kết nối, hàng loạt cảnh báo pod, endpoint và service có thể cùng firing. Một cảnh báo cấp cluster có thể làm các cảnh báo con trở nên dư thừa trong lúc đội trực xử lý nguyên nhân chung. Tuy nhiên, nếu điều kiện nhãn quá rộng hoặc thiếu ranh giới, cảnh báo của cluster khác, region khác hoặc dịch vụ độc lập cũng có thể bị ức chế. Sự cố thật khi đó bị che khỏi người trực.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, inhibition phải được thiết kế theo quan hệ nguyên nhân và phạm vi tác động. Source matcher xác định cảnh báo gốc; target matcher xác định cảnh báo có thể bị ức chế; danh sách equal xác định những nhãn phạm vi phải giống nhau giữa hai cảnh báo. Ba phần này cần được thiết kế cùng nhau và kiểm thử cả trường hợp phải ức chế lẫn trường hợp tuyệt đối không được ức chế.

Sau bài học này, bạn có thể:
- Giải thích cách Alertmanager xác định source alert và target alert.
- Thiết kế source_matchers, target_matchers và equal theo phạm vi dịch vụ hoặc hạ tầng.
- Nhận diện rủi ro khi thiếu nhãn, dùng nhãn quá rộng hoặc chọn equal không phù hợp.
- Ngăn một cảnh báo cha ức chế cảnh báo của cluster, region, environment hoặc service khác.
- Chuẩn hóa nhãn để các đội dùng chung một ranh giới định danh.
- Phân biệt inhibition với grouping, routing và silence.
- Xây dựng ma trận kiểm thử chứng minh cảnh báo đúng bị ức chế và cảnh báo ngoài phạm vi vẫn được gửi.

## 1. Inhibition hoạt động như thế nào?

Một inhibition rule trong Alertmanager mô tả quan hệ giữa hai nhóm alert:
- **Source alert:** cảnh báo nguồn, thường đại diện cho sự cố gốc hoặc nguyên nhân có phạm vi rộng.
- **Target alert:** cảnh báo đích, thường là tín hiệu thứ cấp có thể được giải thích bởi source alert.

Khi có source alert đang firing và một target alert thỏa các điều kiện, Alertmanager ức chế notification của target trong phạm vi tương ứng. Target alert vẫn tồn tại và vẫn có thể được Prometheus đánh giá; inhibition không xóa alert, không dừng rule và không sửa metric.

Ví dụ: ClusterUnavailable đang firing cho cluster prod-a. Các alert NodeNotReady và ServiceEndpointUnhealthy trong cùng cluster có thể là hệ quả của cluster outage. Đội trực cần tập trung vào cảnh báo cấp cluster thay vì nhận hàng trăm notification con.

Luồng khái niệm:

    Source alert đang firing
             |
             v
    Kiểm tra source_matchers
             |
             v
    Target alert có khớp target_matchers?
             |
             v
    Các nhãn trong equal có cùng giá trị?
          /          \
        Có            Không
        |               |
        v               v
    Ức chế thông báo   Gửi target theo
    target alert       routing bình thường

Một inhibition rule chỉ nên áp dụng khi source và target có quan hệ nguyên nhân hợp lý. Hai alert cùng xuất hiện tại một thời điểm chưa đủ để kết luận alert này nên ức chế alert kia.

## 2. Ba thành phần của điều kiện nhãn

Cấu hình inhibition hiện đại của Alertmanager dùng ba thành phần chính:
- source_matchers: các matcher mà alert nguồn phải thỏa.
- target_matchers: các matcher mà alert đích phải thỏa.
- equal: danh sách tên label mà source và target phải có cùng giá trị.

Ví dụ đơn giản:

    inhibit_rules:
      - source_matchers:
          - "alertname=\"ClusterUnavailable\""
          - "severity=\"critical\""
        target_matchers:
          - "alertname=\"NodeNotReady\""
          - "severity=\"warning\""
        equal:
          - cluster
          - environment

Trong ví dụ này, một ClusterUnavailable mức critical chỉ ức chế NodeNotReady mức warning khi cả hai alert có cùng cluster và environment.

| Thành phần | Chức năng | Câu hỏi |
|---|---|---|
| source_matchers | Chọn alert có quyền làm nguồn ức chế | Cảnh báo gốc nào được phép ức chế? |
| target_matchers | Chọn alert có thể bị ức chế | Những cảnh báo thứ cấp nào được phép bị ức chế? |
| equal | Ràng buộc phạm vi giữa source và target | Hai alert phải thuộc cùng cluster, service hay region nào? |

Matcher giới hạn từng phía; equal liên kết hai phía bằng giá trị nhãn giống nhau. Chỉ dùng matcher mà không có equal có thể tạo ức chế xuyên phạm vi. Chỉ dùng equal mà không giới hạn source và target có thể tạo quan hệ rộng hơn dự định.

## 3. Xác định phạm vi trước khi chọn label equal

Trước khi viết YAML, hãy xác định source alert và target alert đại diện cho phạm vi nào. Chọn các label theo ranh giới vận hành thực tế, không theo danh sách label có sẵn một cách máy móc.

| Phạm vi source | Phạm vi target | Label thường cần equal |
|---|---|---|
| Cluster outage | Node và workload trong cùng cluster | cluster, environment |
| Node mất kết nối | Alert của pod hoặc thiết bị nằm trên cùng node | cluster, node |
| Service unavailable | Latency hoặc dependency warning của cùng service | service, environment |
| Region mất kết nối | Alert của service trong cùng region | region, environment |
| Namespace bị lỗi | Alert workload trong cùng namespace | cluster, namespace |
| Database primary unavailable | Alert kết nối hoặc query warning của cùng database | environment, database |

Không có một danh sách equal dùng được cho mọi rule. Chẳng hạn, cluster phù hợp với source ở cấp cluster, nhưng có thể không phù hợp nếu source là sự cố toàn service trải qua nhiều cluster. Ngược lại, chỉ dùng environment cho source cấp cluster có thể làm alert ở tất cả cluster production bị ức chế cùng lúc.

### Chọn label theo ranh giới nguyên nhân

Hãy đặt câu hỏi: nếu source alert ở cluster A đang firing, target alert ở cluster B có thể được xem là hệ quả của cùng sự cố không? Nếu không, cluster phải nằm trong equal.

Nếu source là NodeUnavailable ở node N1, target PodNotReady trên node N2 không nên bị ức chế chỉ vì cả hai thuộc cùng cluster. Khi đó, cần equal theo cluster và node, nếu target có nhãn node ổn định.

Nếu source là ServiceUnavailable của service checkout, target HighLatency của service catalog không nên bị ức chế. Cần equal theo service và environment, hoặc giới hạn target matcher vào alert cụ thể thuộc checkout.

## 4. Nhãn phải tồn tại và có giá trị ở cả hai phía

Một rủi ro quan trọng của Alertmanager là: với các label được liệt kê trong equal, nếu label không tồn tại ở cả source và target thì chúng được xem như có giá trị rỗng giống nhau. Vì vậy, hai alert cùng thiếu cluster có thể thỏa điều kiện bằng nhau ở cluster, dù thực tế không có bằng chứng chúng thuộc cùng cluster.

Ví dụ nguy hiểm:

    inhibit_rules:
      - source_matchers:
          - "alertname=\"ClusterUnavailable\""
          - "severity=\"critical\""
        target_matchers:
          - "severity=\"warning\""
        equal:
          - cluster

Nếu source và target cùng thiếu label cluster, điều kiện equal vẫn có thể được thỏa. Điều này tạo nguy cơ ức chế sai phạm vi khi instrumentation hoặc alert rule quên gắn label.

Cách phòng tránh là yêu cầu label phạm vi có giá trị không rỗng ở cả source và target, đồng thời đưa label đó vào equal:

    inhibit_rules:
      - source_matchers:
          - "alertname=\"ClusterUnavailable\""
          - "severity=\"critical\""
          - "cluster=~\".+\""
          - "environment=~\".+\""
        target_matchers:
          - "severity=\"warning\""
          - "cluster=~\".+\""
          - "environment=~\".+\""
        equal:
          - cluster
          - environment

Matcher cluster=~".+" và environment=~".+" yêu cầu các label tương ứng tồn tại với giá trị không rỗng. Cùng lúc, equal bảo đảm giá trị của chúng giống nhau giữa source và target.

Không coi equal là cơ chế kiểm tra label bắt buộc. Nếu một label là điều kiện an toàn để xác định phạm vi, hãy kiểm tra sự hiện diện và giá trị của nó rõ ràng trong cả hai matcher.

## 5. Ví dụ đầy đủ: cluster outage chỉ ức chế cảnh báo trong cùng cluster

Giả sử một cluster Kubernetes mất control plane hoặc đường kết nối chính. Source alert là ClusterUnavailable mức critical. Target là các cảnh báo thứ cấp thường xuất hiện khi cluster không hoạt động.

Cấu hình:

    inhibit_rules:
      - source_matchers:
          - "alertname=\"ClusterUnavailable\""
          - "severity=\"critical\""
          - "environment=~\".+\""
          - "cluster=~\".+\""
        target_matchers:
          - "alertname=~\"^(NodeNotReady|PodPending|ServiceEndpointUnhealthy)$\""
          - "severity=~\"^(warning|info)$\""
          - "environment=~\".+\""
          - "cluster=~\".+\""
        equal:
          - environment
          - cluster

Ý nghĩa:
1. Chỉ ClusterUnavailable mức critical được làm source.
2. Chỉ ba loại alert thứ cấp được chọn làm target.
3. Chỉ target mức warning hoặc info có thể bị ức chế.
4. Cả source và target phải có environment và cluster không rỗng.
5. Giá trị environment và cluster phải giống nhau.

| Source | Target | Kết quả |
|---|---|---|
| ClusterUnavailable, production, prod-a | NodeNotReady, production, prod-a | Bị ức chế |
| ClusterUnavailable, production, prod-a | PodPending, production, prod-a | Bị ức chế |
| ClusterUnavailable, production, prod-a | NodeNotReady, production, prod-b | Không bị ức chế |
| ClusterUnavailable, production, prod-a | NodeNotReady, staging, prod-a | Không bị ức chế |
| ClusterUnavailable, production, prod-a | DatabaseReplicationLag, production, prod-a | Không bị ức chế vì alertname không nằm trong target matcher |
| ClusterUnavailable, production, prod-a | NodeNotReady thiếu cluster | Không bị ức chế vì target matcher yêu cầu cluster không rỗng |
| ClusterUnavailable thiếu environment | NodeNotReady thiếu environment | Không bị ức chế vì source matcher không thỏa |

Cấu hình có chủ đích giới hạn target list. Nếu thêm một loại alert mới vào target matcher, hãy chứng minh nó thực sự là hệ quả có thể được giải thích bởi cluster outage. Không nên dùng matcher quá rộng như severity=warning để ức chế mọi cảnh báo warning trong cluster nếu có những tín hiệu độc lập cần người trực xử lý.

## 6. Ví dụ service-level: không ức chế service khác

Một service có thể phát alert ServiceUnavailable khi health check và SLI cho thấy không thể phục vụ yêu cầu. Các alert ServiceHighLatency hoặc ServiceDependencyErrors của chính service đó có thể trở nên dư thừa trong thời gian service outage được xử lý.

Cấu hình minh họa:

    inhibit_rules:
      - source_matchers:
          - "alertname=\"ServiceUnavailable\""
          - "severity=\"critical\""
          - "service=~\".+\""
          - "environment=~\".+\""
        target_matchers:
          - "alertname=~\"^(ServiceHighLatency|ServiceDependencyErrors)$\""
          - "severity=~\"^(warning|info)$\""
          - "service=~\".+\""
          - "environment=~\".+\""
        equal:
          - service
          - environment

Với rule này, source của service checkout chỉ có thể ức chế target của checkout trong cùng environment. Nó không ức chế cảnh báo của catalog hoặc identity dù chúng cùng môi trường.

Nếu một service chạy ở nhiều cluster và target alert được phân biệt theo cluster, cần quyết định source outage có phạm vi một cluster hay toàn service. Nếu source chỉ đại diện một cluster, thêm cluster vào matcher và equal. Nếu source đại diện toàn service, không thêm cluster vào equal nếu điều đó làm mất khả năng khớp; thay vào đó cần bảo đảm source thực sự có phạm vi toàn service và target được giới hạn theo service/environment.

Đừng bỏ một label khỏi equal chỉ để làm rule dễ khớp hơn. Mỗi label bị bỏ đi mở rộng phạm vi ức chế và cần có lý do vận hành rõ ràng.

## 7. Phạm vi khớp quá rộng và điều kiện khớp quá hẹp

Có hai lỗi thiết kế đối lập:
- **Phạm vi khớp quá rộng:** điều kiện equal thiếu một chiều quan trọng, khiến source ức chế target ngoài phạm vi dự kiến.
- **Điều kiện khớp quá hẹp:** equal chứa quá nhiều chiều hoặc giá trị không nhất quán, khiến target cần ức chế không được khớp.

| Cấu hình equal | Hành vi | Rủi ro |
|---|---|---|
| Không có equal | Source có thể ức chế mọi target thỏa matcher, bất kể cluster/service | Phạm vi quá rộng |
| equal: [environment] | Các cluster khác nhau trong cùng environment có thể bị gộp phạm vi | Ức chế xuyên cluster |
| equal: [environment, cluster] | Chỉ cùng environment và cluster | Phù hợp với source cấp cluster |
| equal: [environment, cluster, namespace] | Chỉ cùng namespace trong cùng cluster | Có thể quá hẹp nếu source ở cấp cluster |
| equal: [environment, cluster, pod] | Phải cùng pod | Thường không phù hợp khi source là cluster outage và target nằm trên nhiều pod |
| equal: [severity] | Source và target khác severity nên thường không khớp | Rule không thực hiện mục tiêu |
| equal: [alertname] | Source và target có tên alert khác nhau nên không khớp | Rule không thực hiện mục tiêu |

Một rule không hoạt động có thể khiến đội trực tiếp tục nhận nhiễu. Một rule quá rộng nguy hiểm hơn vì có thể che giấu cảnh báo độc lập. Khi chưa chắc chắn, hãy thu hẹp target matcher, yêu cầu label phạm vi không rỗng và kiểm thử trước khi mở rộng.

## 8. Những lỗi cấu hình nhãn thường gặp

### Thiếu label ở một phía

Source có cluster=prod-a nhưng target không có label cluster. Giá trị không giống nhau nên target không bị ức chế. Đây thường là lỗi tốt hơn so với ức chế nhầm, nhưng vẫn tạo nhiễu. Hãy chuẩn hóa label trong alert rule và kiểm tra dữ liệu thực tế.

### Thiếu label ở cả hai phía

Nếu cả source và target đều thiếu cluster, label được xem như rỗng ở cả hai phía và có thể thỏa equal. Dùng matcher không rỗng ở cả hai phía để ngăn trường hợp này.

### Dùng nhãn không cùng ngữ nghĩa

Một đội dùng region theo vùng cloud, đội khác dùng region theo vùng nghiệp vụ. Hai giá trị có thể giống nhau về chuỗi nhưng không biểu thị cùng phạm vi. Cần thống nhất định nghĩa label, nguồn giá trị và quy tắc chuẩn hóa.

### Dùng label quá chi tiết

Nếu equal gồm pod, target trên pod khác sẽ không khớp source, dù cùng một cluster outage. Chỉ thêm label chi tiết khi nguyên nhân và phạm vi thực sự được giới hạn ở chiều đó.

### Dùng label không ổn định

Tên pod, container hoặc instance có thể thay đổi khi rollout. Nếu source và target dùng cách đặt tên khác nhau, rule có thể không khớp. Hãy chọn label định danh ổn định phù hợp với phạm vi, chẳng hạn cluster, service, namespace hoặc node.

### Dùng matcher quá rộng

Source matcher chỉ chọn severity=critical có thể cho phép nhiều loại alert critical làm nguồn ức chế. Target matcher chỉ chọn severity=warning có thể che quá nhiều cảnh báo. Hãy giới hạn alertname và các nhãn cần thiết ở cả hai phía.

## 9. Thiết kế taxonomy label dùng chung

Inhibition an toàn phụ thuộc vào schema label nhất quán. Các đội nên thống nhất:

| Label | Ý nghĩa cần chuẩn hóa | Ví dụ |
|---|---|---|
| environment | Môi trường triển khai | production, staging |
| cluster | Định danh cluster ổn định | prod-a, prod-b |
| region | Vùng triển khai theo quy ước chung | ap-southeast-1 |
| namespace | Namespace workload trong cluster | payments |
| service | Tên service trong service registry | checkout |
| node | Định danh node phù hợp với exporter và orchestrator | node-17 |
| severity | Mức phản ứng của alert theo taxonomy nội bộ | critical, warning, info |
| team | Đội sở hữu hoặc nhận cảnh báo | checkout-oncall |

Không bắt buộc mọi alert phải có tất cả label. Nhưng các label được dùng làm ranh giới inhibition phải có mặt và có cùng ý nghĩa ở cả source và target.

Hãy xác định owner cho schema label. Khi một đội đổi tên service, thay đổi cluster ID hoặc chuẩn hóa environment, cần rà soát các inhibition rule phụ thuộc vào label đó. Một thay đổi schema có thể làm rule ngừng khớp hoặc mở rộng phạm vi ngoài ý muốn.

Không dùng label có cardinality cao như request_id, user_id hoặc trace_id trong equal. Những label này vừa không ổn định vừa khiến hai alert liên quan khó có cùng giá trị. Inhibition cần dùng chiều phạm vi có ý nghĩa vận hành, không dùng định danh từng request.

## 10. Inhibition khác grouping, routing và silence

| Cơ chế | Tác dụng | Có xóa alert không? | Phạm vi chính |
|---|---|---|---|
| Inhibition | Ngăn notification target khi source phù hợp đang firing | Không | Quan hệ source-target và equal labels |
| Grouping | Gom nhiều alert vào một notification | Không | Group labels |
| Routing | Chọn receiver theo label và cây route | Không | Team, severity, service, environment |
| Silence | Tạm ngừng notification cho alert khớp matcher trong khoảng thời gian | Không | Matcher, thời hạn, người tạo và lý do |
| Deduplication | Tránh gửi lặp notification tương đương | Không | Fingerprint và trạng thái notification |

Một sự cố cluster có thể dùng inhibition để ức chế cảnh báo con, grouping để gom những alert còn lại, routing để gửi tới đội platform và silence để tạm tắt một cảnh báo bảo trì đã được phê duyệt.

Không dùng silence thay cho inhibition lâu dài. Silence có thời hạn và cần người tạo, lý do, thời điểm hết hạn. Không dùng grouping thay cho inhibition nếu mục tiêu là không gửi target alert trong khi source alert đang firing.

Inhibition cũng không giảm số time series hoặc số alert instance đang được Prometheus đánh giá. Nó kiểm soát việc gửi notification. Muốn giảm cardinality, cần sửa metric và aggregation; muốn giảm số alert instance, cần thiết kế lại alert expression và label đầu ra.

## 11. Nhiều tầng inhibition và nguy cơ che giấu tín hiệu độc lập

Một hệ thống có thể có nhiều quan hệ cha-con:
- Region outage có thể ức chế cảnh báo cluster và service trong region.
- Cluster outage có thể ức chế node và workload alert trong cluster.
- Node outage có thể ức chế pod alert trên node đó.

Các tầng này cần có phạm vi rõ ràng và không tạo ra một source quá rộng có thể che giấu sự cố độc lập. Ví dụ region outage có thể giải thích các node unreachable trong region, nhưng không nhất thiết giải thích database corruption hoặc credential compromise.

Thiết kế theo tầng:
1. Xác định quan hệ nguyên nhân và cấp phạm vi.
2. Chỉ định alert nguồn đại diện cho sự cố gốc.
3. Liệt kê target alert thực sự dư thừa khi source đang firing.
4. Chọn equal theo phạm vi chung nhỏ nhất nhưng vẫn đủ chính xác.
5. Loại các alert có tín hiệu độc lập hoặc yêu cầu hành động riêng khỏi target matcher.
6. Kiểm thử tương tác khi nhiều source alert cùng firing.

Không nên đưa tất cả severity thấp vào target matcher chỉ vì muốn giảm notification. Một cảnh báo warning có thể là tín hiệu độc lập quan trọng, chẳng hạn backup failure hoặc certificate sắp hết hạn, dù cluster cũng đang có sự cố.

## 12. Quy trình thiết kế và review inhibition rule

Trước khi đưa rule vào production, hãy thực hiện:
1. **Mô tả nguyên nhân:** source alert đại diện cho sự cố gốc nào?
2. **Chọn source cụ thể:** giới hạn theo alertname, severity và các label bắt buộc.
3. **Liệt kê target:** chỉ chọn các alert thực sự bị giải thích bởi source.
4. **Vẽ ranh giới:** xác định cluster, region, environment, service hoặc namespace nào phải trùng.
5. **Kiểm tra label presence:** xác nhận label equal không rỗng ở cả source và target.
6. **Kiểm tra ngữ nghĩa:** bảo đảm các đội dùng cùng định nghĩa cho từng label.
7. **Viết negative case:** chỉ rõ alert nào không được phép bị ức chế.
8. **Kiểm tra cấu hình:** dùng công cụ kiểm tra cấu hình Alertmanager tương thích với phiên bản đang chạy.
9. **Diễn tập trong môi trường thử:** kích hoạt source và target theo từng tổ hợp nhãn.
10. **Theo dõi sau triển khai:** kiểm tra target notification, source notification và các alert độc lập vẫn đến đúng receiver.

Một rule chỉ được chấp nhận khi cả positive case và negative case đều đạt. “Alert con đã bị ức chế” không đủ chứng minh cấu hình an toàn; cần chứng minh alert ngoài phạm vi vẫn được gửi.

## 13. Ma trận kiểm thử phạm vi

Với rule cluster-level ở phần 5, có thể dùng ma trận sau:

| Source | Target | Mong đợi | Lý do |
|---|---|---|---|
| ClusterUnavailable prod-a | NodeNotReady prod-a | Inhibited | Cùng environment và cluster |
| ClusterUnavailable prod-a | PodPending prod-a | Inhibited | Target nằm trong allowlist |
| ClusterUnavailable prod-a | NodeNotReady prod-b | Not inhibited | Khác cluster |
| ClusterUnavailable prod-a | NodeNotReady staging-a | Not inhibited | Khác environment |
| ClusterUnavailable prod-a | DatabaseReplicationLag prod-a | Not inhibited | Target không thuộc nhóm được chọn |
| ClusterUnavailable prod-a | NodeNotReady thiếu cluster | Not inhibited | Target thiếu label bắt buộc |
| Source thiếu cluster | NodeNotReady prod-a | Not inhibited | Source matcher yêu cầu cluster không rỗng |
| ClusterUnavailable prod-a | NodeNotReady prod-a, severity critical | Not inhibited | Target matcher chỉ cho warning/info |
| ClusterUnavailable prod-a | CertificateExpiring prod-a | Not inhibited | Tín hiệu độc lập không nằm trong target matcher |

Ngoài ma trận trên, hãy kiểm tra:
- Source không firing: target phải được gửi bình thường.
- Source resolved: inhibition không còn được áp dụng sau khi trạng thái nguồn kết thúc theo Alertmanager.
- Hai source cùng phạm vi firing: target vẫn được ức chế theo rule, nhưng source notifications vẫn phải đến đúng đội.
- Hai source ở hai cluster khác nhau: mỗi source chỉ tác động target trong phạm vi của mình.
- Label value sai chính tả hoặc khác chữ hoa/thường: rule không được khớp ngoài dự kiến.
- Một target alert thỏa nhiều inhibition rule: kiểm tra hành vi tổng thể để không che mất tín hiệu độc lập.

## 14. Kiểm tra cấu hình và quan sát sau triển khai

Có thể kiểm tra cú pháp và cấu trúc Alertmanager configuration bằng:

    amtool check-config alertmanager.yml

Lệnh này giúp phát hiện lỗi cấu hình, nhưng không chứng minh các label matcher phản ánh đúng ý định vận hành. Ma trận kiểm thử source-target vẫn cần được chạy trong môi trường thử hoặc bằng harness kiểm thử phù hợp.

Sau triển khai, theo dõi:
- Source alert có firing đúng khi sự cố gốc xảy ra không?
- Target alert nào đang bị inhibition?
- Target alert ngoài phạm vi có tiếp tục được gửi không?
- Source và target có đủ label equal và giá trị có chuẩn hóa không?
- Thay đổi schema label hoặc rollout có làm matcher mất hiệu lực không?
- Khi source resolved, các target còn firing có được thông báo theo chính sách không?
- Có target nào bị ức chế quá lâu hoặc lặp lại trong nhiều rule không?

Ghi lại lý do của từng inhibition rule, owner, target allowlist và các negative case quan trọng. Khi có thay đổi service, cluster hoặc label schema, review lại rule cùng các alert rule liên quan.

## 15. Những sai lầm thường gặp

- **Không khai báo equal.** Source có thể ức chế target ở phạm vi rộng hơn dự định.
- **Chỉ equal theo environment.** Một sự cố ở một cluster có thể che cảnh báo của cluster khác trong cùng môi trường.
- **Không kiểm tra label thiếu.** Hai alert cùng thiếu label equal có thể được xem như có giá trị rỗng giống nhau.
- **Dùng source matcher quá rộng.** Mọi alert critical có thể trở thành source ngoài ý muốn.
- **Dùng target matcher quá rộng.** Nhiều cảnh báo độc lập có thể bị ức chế chỉ vì cùng severity.
- **Equal theo severity hoặc alertname.** Source và target thường có giá trị khác nhau ở các nhãn này nên rule có thể không khớp.
- **Equal quá chi tiết.** Pod hoặc instance khác nhau làm target hợp lệ không được ức chế.
- **Không chuẩn hóa label giữa các đội.** Cùng tên label nhưng khác ngữ nghĩa hoặc định dạng giá trị.
- **Dùng label động.** Request ID, user ID hoặc trace ID không tạo ranh giới ổn định.
- **Nhầm inhibition với grouping.** Grouping gom notification nhưng không thể thay thế điều kiện source-target.
- **Ức chế mọi warning để giảm nhiễu.** Có thể che giấu tín hiệu cần hành động độc lập.
- **Chỉ kiểm thử positive case.** Không chứng minh được alert ngoài phạm vi vẫn được gửi.

## 16. Tự kiểm tra

1. Source matcher, target matcher và equal khác nhau ở điểm nào?
2. Vì sao một cluster-level source cần equal theo cluster?
3. Điều gì có thể xảy ra khi cả source và target đều thiếu label được liệt kê trong equal?
4. Vì sao target matcher nên giới hạn alertname thay vì chỉ chọn mọi warning?
5. Khi nào equal theo namespace là phù hợp, và khi nào nó quá hẹp?
6. Vì sao không nên đưa severity hoặc alertname vào equal trong ví dụ source và target khác nhau?
7. Inhibition khác grouping và silence như thế nào?
8. Những negative case nào phải có trong ma trận kiểm thử?
9. Tại sao grouping không giải quyết cardinality của metric hoặc alert instance?
10. Khi nào cần review inhibition rule sau thay đổi hệ thống?

**Gợi ý trả lời:** Source matcher chọn cảnh báo gốc; target matcher chọn cảnh báo có thể bị ức chế; equal buộc các giá trị nhãn phạm vi giống nhau. Cluster-level source cần equal theo cluster để không tác động cluster khác. Nếu cả hai phía cùng thiếu label equal, giá trị rỗng có thể được xem là bằng nhau; cần matcher yêu cầu label không rỗng. Target allowlist ngăn cảnh báo độc lập bị ức chế. Equal theo namespace phù hợp khi nguyên nhân chỉ giới hạn trong namespace, nhưng quá hẹp với outage toàn cluster. Severity và alertname thường khác giữa source và target nên không phù hợp làm nhãn equal. Inhibition ngăn notification target theo quan hệ source-target; grouping gom notification; silence tạm ngừng alert khớp matcher trong thời hạn. Negative case phải bao gồm khác cluster, khác environment, thiếu label và target độc lập. Grouping chỉ thay đổi cách gửi notification, không giảm số series hoặc alert instance. Review khi thay đổi label schema, service ownership, cluster topology hoặc danh sách alert.

Một inhibition rule an toàn phải giải thích được vì sao source có thể làm target trở nên dư thừa và chứng minh rằng ranh giới nhãn ngăn nó ảnh hưởng tới cảnh báo độc lập. Khi giới hạn source và target rõ ràng, yêu cầu label phạm vi không rỗng, chọn equal đúng cấp và kiểm thử cả trường hợp không được ức chế, đội vận hành có thể giảm nhiễu mà vẫn giữ những tín hiệu quan trọng đến đúng người trực.
