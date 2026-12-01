# Tương quan cảnh báo cùng sự cố mà vẫn giữ phạm vi tác động

Một sự cố ở database dùng chung có thể tạo ra hàng chục biểu hiện: API timeout, connection pool cạn, truy vấn chậm, hàng đợi tăng và nhiều request trả về 5xx. Nếu mỗi biểu hiện gửi một thông báo riêng, đội trực bị ngập trong những tín hiệu cùng nguyên nhân. Nhưng nếu gom tất cả thành một thông báo quá rộng, người nhận có thể không biết vùng nào, tenant nào hoặc chức năng nào thực sự bị ảnh hưởng.

Thiết kế tốt cần làm hai việc cùng lúc: **tương quan các cảnh báo có khả năng thuộc cùng một sự cố** để giảm thông báo lặp, và **giữ lại phạm vi tác động cần thiết** để điều tra, định tuyến và ưu tiên đúng. Grouping, deduplication, inhibition và tương quan incident hỗ trợ các phần khác nhau của bài toán. Chúng không thay thế lẫn nhau.

Trong **DEVOPS_ALERTING_STRATEGY**, bài học này tập trung vào cách chọn khóa nhóm, giữ nhãn thể hiện phạm vi, xử lý nhiều alert instance cùng nguyên nhân và kiểm tra để cơ chế giảm nhiễu không che khuất tác động độc lập.

## 1. Vì sao một sự cố tạo ra nhiều cảnh báo?

Một thay đổi hoặc lỗi ở thành phần dùng chung thường tạo ra nhiều triệu chứng ở các lớp khác nhau. Ví dụ, database chính bắt đầu từ chối kết nối:

- API checkout không lấy được connection và trả HTTP 503.
- Worker thanh toán không đọc được tác vụ từ database.
- Connection pool đạt giới hạn.
- Độ trễ truy vấn tăng.
- Hàng đợi tác vụ bắt đầu tích tụ.
- SLI của checkout và payments cùng suy giảm.

Đây có thể là nhiều alert instance nhưng chỉ một sự cố gốc. Người trực cần thấy mối liên hệ giữa chúng, xác định thành phần gốc và vẫn biết những dịch vụ nào bị ảnh hưởng.

Có ba kiểu trùng lặp thường gặp:

1. **Trùng cùng một tín hiệu:** cùng một rule firing liên tục hoặc được gửi lại nhiều lần.
2. **Nhiều instance cùng loại:** cùng một alert name phát ra cho nhiều pod, instance hoặc vùng.
3. **Nhiều triệu chứng cùng nguyên nhân:** các alert khác tên nhưng liên quan tới cùng một lỗi nền tảng hoặc cùng một đợt suy giảm.

Mỗi kiểu cần cách xử lý khác nhau. Deduplication giải quyết thông điệp lặp của cùng alert identity. Grouping gom các alert instance theo một tập nhãn. Tương quan incident liên kết những tín hiệu khác nhau dựa trên thời gian, phụ thuộc và bằng chứng nguyên nhân. Inhibition có thể ngăn cảnh báo phụ khi một cảnh báo nguyên nhân đã hoạt động.

## 2. Phân biệt identity, deduplication, grouping và correlation

Trước khi chọn cấu hình, hãy tách bốn khái niệm:

| Cơ chế | Đối tượng xử lý | Mục tiêu | Ví dụ |
|---|---|---|---|
| Alert identity | Một alert instance | Xác định duy nhất một trạng thái cảnh báo theo tên và labels | CheckoutHighErrorRatio của service checkout tại region A |
| Deduplication | Các lần gửi cùng alert identity hoặc cùng fingerprint | Tránh gửi lặp cùng một cảnh báo đang hoạt động | Cùng alert được đánh giá lại mỗi 30 giây nhưng không cần gửi lại mỗi lần |
| Grouping | Nhiều alert instance có chung nhãn nhóm | Gom các cảnh báo liên quan vào một thông báo | Nhiều pod checkout cùng lỗi trong một region |
| Correlation | Nhiều alert hoặc event có quan hệ theo thời gian, topology hay nguyên nhân | Nhận diện một sự cố có nhiều triệu chứng | Database down gây lỗi checkout, worker và API báo cáo |

Grouping không làm các alert instance biến thành một alert duy nhất. Nó tổ chức cách gửi thông báo. Các alert riêng vẫn có thể giữ trạng thái và nhãn riêng trong hệ thống. Tương tự, correlation có thể liên kết nhiều nhóm cảnh báo vào một incident mà không xóa thông tin nguồn.

Một thông báo nhóm tốt cho người trực biết có một nhóm cảnh báo đang hoạt động, có bao nhiêu alert instance, những dịch vụ hoặc vùng nào liên quan và đâu là liên kết để xem chi tiết từng tín hiệu.

## 3. Chọn khóa nhóm theo câu hỏi vận hành

Khóa nhóm là tập labels dùng để quyết định những alert instance nào nên xuất hiện trong cùng một thông báo. Chọn khóa nhóm bằng cách hỏi:

**Nếu các alert này cùng xuất hiện, một người hoặc một đội có thể xử lý chúng như một đơn vị công việc không?**

Các nhãn thường được cân nhắc:

- `alertname`: loại điều kiện cảnh báo.
- `service`: dịch vụ chịu ảnh hưởng.
- `environment`: production, staging hoặc môi trường khác.
- `region`: vùng triển khai hoặc vùng người dùng.
- `cluster`: cụm hạ tầng.
- `team`: đội sở hữu.
- `tenant`: khách hàng hoặc phân vùng khách hàng nếu cần giữ phạm vi.
- `severity`: mức phản ứng ban đầu.
- `instance` hoặc `pod`: thành phần cụ thể, chỉ giữ khi người trực cần xử lý riêng từng instance.

Không có một danh sách group_by đúng cho mọi hệ thống. Chọn quá ít nhãn có thể gộp các sự cố độc lập; chọn quá nhiều nhãn có thể tạo hàng trăm nhóm nhỏ và làm mất lợi ích gom thông báo.

### Ví dụ chọn mức nhóm

Giả sử checkout chạy trên ba vùng:

| Alert instance | Service | Region | Instance | Tác động |
|---|---|---|---|---|
| CheckoutHigh5xx / A1 | checkout | ap-southeast-1 | pod-01 | Lỗi tăng |
| CheckoutHigh5xx / A2 | checkout | ap-southeast-1 | pod-02 | Lỗi tăng |
| CheckoutHigh5xx / B1 | checkout | ap-southeast-2 | pod-07 | Bình thường |
| CheckoutHigh5xx / C1 | checkout | eu-west-1 | pod-11 | Lỗi tăng |

Nếu nhóm theo `alertname, service, environment`, các instance ở hai vùng bị lỗi có thể cùng vào một nhóm. Cách này hữu ích khi một đội payments xử lý chung và cần một thông báo tổng hợp.

Nếu cần phân biệt vùng bị ảnh hưởng để điều tra hoặc cập nhật khách hàng, hãy thêm `region` vào group_by. Khi đó vùng A và C có hai thông báo riêng. Đây thường là lựa chọn phù hợp khi hành động giảm thiểu, định tuyến hoặc tác động người dùng khác nhau theo vùng.

Nếu thêm `instance` vào group_by, mỗi pod có thể tạo một nhóm riêng. Chỉ nên làm vậy khi mỗi instance cần hành động độc lập hoặc việc xác định instance là điều kiện thiết yếu của runbook. Nếu không, có thể giữ instance trong chi tiết alert nhưng không dùng nó làm khóa nhóm.

## 4. Giữ phạm vi tác động trong metadata

Giảm số thông báo không có nghĩa là bỏ nhãn mô tả nơi vấn đề xảy ra. Hãy phân biệt:

- **Nhãn nhận diện và định tuyến:** service, team, environment, severity.
- **Nhãn phạm vi:** region, cluster, tenant, endpoint hoặc component.
- **Nhãn kỹ thuật chi tiết:** instance, pod, node, container.
- **Thông tin biến động theo từng lần đo:** giá trị hiện tại, timestamp, request ID hoặc trace ID.

Các nhãn phạm vi nên được giữ nếu chúng thay đổi quyết định vận hành. Ví dụ, hai vùng có thể cần hai đội khác nhau, có mức độ ảnh hưởng khác nhau hoặc có biện pháp failover khác nhau. Nếu grouping bỏ region, thông báo có thể che khuất một vùng đang lỗi riêng biệt.

Không nên đưa mọi nhãn kỹ thuật vào group_by. Có thể giữ `instance` trong từng alert instance để người trực xem chi tiết, nhưng nhóm thông báo theo service và region. Cách này giảm nhiễu mà vẫn bảo toàn dữ liệu điều tra.

Thông tin thay đổi liên tục như request ID, trace ID, timestamp chính xác hoặc giá trị metric nên nằm trong annotations, log hoặc trace link thay vì labels dùng cho identity và grouping. Các giá trị này có cardinality cao và có thể làm nhóm không ổn định.

## 5. Cấu hình grouping trong Alertmanager

Alertmanager hỗ trợ grouping và các khoảng thời gian điều khiển lúc gửi thông báo:

- `group_by`: các labels dùng để chia alert instance thành nhóm.
- `group_wait`: thời gian chờ trước thông báo đầu tiên để có cơ hội nhận thêm alert cùng nhóm.
- `group_interval`: khoảng chờ trước khi gửi cập nhật cho một nhóm đã được thông báo.
- `repeat_interval`: khoảng thời gian trước khi nhắc lại một nhóm vẫn còn firing.

Ví dụ:

~~~yaml
route:
  receiver: operations-default
  group_by:
    - alertname
    - service
    - environment
    - region
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
      receiver: payments-oncall
~~~

Các giá trị thời gian chỉ là ví dụ và phải được điều chỉnh theo phiên bản Alertmanager, chính sách paging và thời gian phản ứng cần thiết.

### Hiểu đúng các khoảng thời gian

**group_wait** tạo cơ hội gom các alert tới gần nhau trước thông báo đầu tiên. Nếu đặt quá ngắn, người trực có thể nhận nhiều thông báo riêng khi các triệu chứng tới lệch nhau vài giây. Nếu đặt quá dài, cảnh báo nghiêm trọng bị trì hoãn. Với page cần phản ứng nhanh, hãy chọn khoảng chờ ngắn và kiểm tra độ trễ đầu-cuối.

**group_interval** quyết định khi nào gửi thông tin cập nhật cho nhóm đã được gửi trước đó. Nếu có alert instance mới trong cùng nhóm, thông báo cập nhật có thể được gửi ở chu kỳ tiếp theo. Khoảng quá ngắn tạo nhiều cập nhật; khoảng quá dài khiến người trực chậm biết phạm vi tác động đã mở rộng.

**repeat_interval** kiểm soát việc nhắc lại nhóm vẫn đang hoạt động. Đây không phải thời gian chờ để xác nhận sự cố và cũng không thay thế escalation. Nếu người trực chưa acknowledgement, hệ thống paging có thể cần chính sách escalation riêng.

## 6. Deduplication: tránh gửi lặp cùng một alert

Deduplication thường dựa trên fingerprint hoặc identity được tạo từ tên cảnh báo và tập labels. Cùng một alert instance được đánh giá ở nhiều chu kỳ vẫn là cùng một trạng thái nếu identity không đổi. Hệ thống thông báo có thể nhận cập nhật trạng thái thay vì gửi một page mới mỗi lần đánh giá.

Các thay đổi label có thể làm fingerprint thay đổi và tạo alert instance mới. Ví dụ, nếu label chứa giá trị metric hiện tại hoặc timestamp, mỗi lần đánh giá có thể tạo identity khác. Hệ quả là deduplication không còn hiệu quả và người trực nhận nhiều thông báo tưởng như độc lập.

Để identity ổn định:

- Chỉ dùng labels có ý nghĩa ổn định cho service, team, environment, region hoặc component.
- Không đưa giá trị đo hiện tại, timestamp hay ID request vào labels.
- Không thay đổi label chỉ để cập nhật nội dung mô tả; dùng annotations.
- Kiểm tra identity trước và sau khi thay đổi rule hoặc relabeling.

Deduplication không nên gộp hai sự cố độc lập chỉ vì chúng có cùng tên alert. Nếu region hoặc tenant làm thay đổi phạm vi xử lý, cần giữ nhãn đó trong identity hoặc khóa nhóm phù hợp.

## 7. Correlation: liên kết các triệu chứng thành một sự cố

Correlation đi xa hơn grouping. Nó tìm quan hệ giữa nhiều alert hoặc event dựa trên một hay nhiều tín hiệu:

- **Thời gian:** các alert bắt đầu trong một khoảng gần nhau.
- **Topology/phụ thuộc:** các dịch vụ cùng phụ thuộc vào database, queue, DNS hoặc gateway.
- **Phạm vi:** cùng region, cluster, tenant hoặc network segment.
- **Nguyên nhân gốc:** một cảnh báo nền tảng có thể giải thích nhiều cảnh báo ở tầng ứng dụng.
- **Dấu vết thay đổi:** nhiều triệu chứng xuất hiện sau cùng một lần triển khai hoặc thay đổi cấu hình.

Ví dụ, database chính mất kết nối lúc 10:02. Trong 30 giây tiếp theo, checkout, billing và reporting đều phát cảnh báo timeout. Hệ thống correlation có thể tạo một incident database connectivity và liên kết ba nhóm cảnh báo vào đó.

Một incident nên lưu:

- Alert nguồn và fingerprint của từng alert instance.
- Thời điểm bắt đầu và cập nhật trạng thái.
- Service, region, tenant và component bị ảnh hưởng.
- Bằng chứng về quan hệ phụ thuộc hoặc thay đổi gần thời điểm đó.
- Mức độ tin cậy của tương quan và giả thuyết nguyên nhân.
- Owner điều phối và các runbook liên quan.

Correlation là giả thuyết vận hành cần được xác minh. Hai alert xuất hiện cùng lúc không tự chứng minh chúng có cùng nguyên nhân. Nếu không có bằng chứng phụ thuộc hoặc phạm vi chung, hãy giữ chúng là các nhóm riêng cho tới khi điều tra xác nhận.

## 8. Inhibition: ngăn cảnh báo phụ khi nguyên nhân đã được biết

Inhibition là cơ chế tạm ngăn thông báo của một alert target khi một alert source phù hợp đang firing và các nhãn quy định bằng nhau. Ví dụ, khi có cảnh báo database unavailable ở một region, các cảnh báo phụ về query timeout của các service trong cùng region có thể được inhibition.

Ví dụ cấu hình minh họa:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
    target_matchers:
      - alertname=~"CheckoutQueryTimeout|BillingQueryTimeout|ReportingQueryTimeout"
    equal:
      - environment
      - region
~~~

Quy tắc này chỉ áp dụng khi source và target có cùng environment và region. Một cảnh báo database ở ap-southeast-1 không được ngăn cảnh báo query timeout ở ap-southeast-2.

Inhibition cần được dùng có chủ đích:

- Chỉ ngăn cảnh báo phụ khi source có quan hệ nguyên nhân hợp lý.
- Dùng nhãn equal để giới hạn phạm vi.
- Không ngăn cảnh báo độc lập có thể chỉ ra một sự cố khác.
- Xác minh source alert thực sự được phát ra trong mọi tình huống cần inhibition.
- Kiểm tra hành vi khi source resolved để target có thể được gửi lại nếu vẫn còn firing.

Nếu source alert không có nhãn region nhưng target có, cách cấu hình equal có thể không tạo phạm vi như mong đợi. Cần kiểm tra semantics của nhãn thiếu trong phiên bản Alertmanager đang sử dụng và thử tình huống cụ thể. Không dựa vào cấu hình trên giấy mà bỏ qua kiểm thử thực tế.

## 9. Giữ cảnh báo độc lập không bị che khuất

Giảm nhiễu có thể gây hại nếu che mất tác động riêng. Hãy kiểm tra những trường hợp sau:

### Một vùng lỗi, vùng khác bình thường

Nếu grouping chỉ theo service và environment, các cảnh báo của nhiều region có thể vào cùng một nhóm. Thông báo tổng hợp cần thể hiện rõ các region đang firing. Nếu vùng khác nhau cần hành động riêng, thêm region vào group_by hoặc tạo các nhóm incident riêng.

### Một tenant bị ảnh hưởng riêng

Một tenant lớn có thể không truy cập được dịch vụ trong khi tổng traffic toàn hệ thống vẫn bình thường. Nếu tenant là phạm vi tác động và định tuyến quan trọng, giữ tenant trong alert identity hoặc nhóm tương ứng. Không gom tenant-specific alert vào một thông báo toàn service mà không giữ chi tiết phạm vi.

### Hai lỗi độc lập cùng service

Một service có thể đồng thời gặp lỗi database và lỗi certificate. Grouping theo service có thể đưa hai alert vào cùng một thông báo; điều này chấp nhận được nếu thông báo hiển thị rõ hai alert và hai nguyên nhân khác nhau. Không dùng inhibition rộng theo service để ngăn một lỗi chỉ vì một cảnh báo khác cùng service đang firing.

### Source alert sai hoặc tới muộn

Nếu inhibition phụ thuộc vào source nhưng source bị thiếu do query error, scrape failure hoặc ngưỡng quá chặt, target có thể không được ngăn. Ngược lại, source firing quá rộng có thể che nhiều target không liên quan. Cần kiểm tra cả false source và missing source.

## 10. Ví dụ thiết kế từ alert instance tới incident

Giả sử database payments gặp vấn đề ở region ap-southeast-1. Hệ thống phát ra:

| Alert | Service | Region | Component | Triệu chứng |
|---|---|---|---|---|
| DatabaseUnavailable | database | ap-southeast-1 | primary | Không nhận kết nối |
| CheckoutQueryTimeout | checkout | ap-southeast-1 | api | Request timeout |
| BillingQueryTimeout | billing | ap-southeast-1 | worker | Tác vụ timeout |
| ReportingQueryTimeout | reporting | ap-southeast-1 | api | Truy vấn chậm |
| CheckoutHigh5xx | checkout | ap-southeast-2 | api | Lỗi tăng độc lập |

Có thể tổ chức như sau:

1. Deduplicate mỗi alert instance theo identity ổn định.
2. Group các alert theo alertname, service, environment và region để tránh lặp theo pod.
3. Tương quan ba nhóm timeout ở ap-southeast-1 với DatabaseUnavailable thành một incident giả thuyết về database.
4. Inhibition có thể ngăn thông báo phụ ở cùng region nếu database alert đã firing.
5. Giữ CheckoutHigh5xx ở ap-southeast-2 như một cảnh báo độc lập vì khác region và có thể là sự cố khác.
6. Incident ghi rõ database, checkout, billing và reporting bị ảnh hưởng ở ap-southeast-1; alert checkout ở ap-southeast-2 tiếp tục được xử lý riêng.

Thông báo cho đội trực có thể là một nhóm về database incident với danh sách các alert nguồn và phạm vi dịch vụ. Dashboard vẫn cần hiển thị từng alert instance, region, component và thời điểm để người điều tra xác định tác động.

## 11. Checklist thiết kế grouping và correlation

Trước khi đưa cấu hình vào vận hành, hãy kiểm tra:

- [ ] Mỗi alert instance có identity ổn định và labels cần thiết.
- [ ] Group_by phản ánh đơn vị công việc mà một đội có thể xử lý cùng nhau.
- [ ] Region, tenant hoặc component được giữ nếu chúng làm thay đổi phạm vi hoặc hành động.
- [ ] Các labels có cardinality cao như request ID và trace ID không được dùng làm group key.
- [ ] Thông báo nhóm vẫn hiển thị số lượng và danh sách alert instance liên quan.
- [ ] group_wait không làm trễ cảnh báo nghiêm trọng vượt giới hạn phản ứng.
- [ ] group_interval và repeat_interval phù hợp với nhu cầu cập nhật và nhắc lại.
- [ ] Deduplication giữ ổn định khi rule được đánh giá lặp.
- [ ] Correlation có bằng chứng thời gian, topology, phạm vi hoặc nguyên nhân.
- [ ] Inhibition được giới hạn bằng labels equal và không che cảnh báo độc lập.
- [ ] Có route dự phòng và escalation nếu không ai nhận thông báo.
- [ ] Có dashboard hoặc incident view để xem chi tiết từng alert nguồn.

## 12. Kiểm thử các tình huống quan trọng

Không chỉ kiểm thử trường hợp mọi cảnh báo cùng nguyên nhân. Cần kiểm tra cả trường hợp gần giống nhưng phải được tách riêng:

1. Nhiều pod cùng service, cùng region phát cùng alert: chúng có được gom đúng không?
2. Cùng service nhưng hai region lỗi độc lập: grouping có giữ region không?
3. Nhiều service phụ thuộc cùng database bị lỗi: correlation có liên kết đúng và giữ từng service không?
4. Một service có hai lỗi độc lập: inhibition có tránh che lẫn nhau không?
5. Source alert biến mất hoặc query lỗi: target có được gửi nếu vẫn cần xử lý không?
6. Một tenant bị ảnh hưởng riêng: thông báo có giữ tenant scope và định tuyến đúng không?
7. Alert mới xuất hiện trong lúc group_wait: thông báo đầu tiên có chứa nó không?
8. Alert mới xuất hiện sau thông báo đầu tiên: group_interval có gửi cập nhật đúng không?
9. Nhóm vẫn firing lâu: repeat_interval có nhắc lại theo chính sách không?
10. Alert resolved: thông báo phục hồi và trạng thái incident có cập nhật đúng không?

Đo số thông báo trước và sau grouping, thời gian từ alert firing tới notification, số alert bị inhibition, số lần suppression sai và thời gian người trực xác định được phạm vi. Giảm số thông báo không phải mục tiêu duy nhất; cần bảo đảm người trực vẫn nhận đủ thông tin để hành động.

## 13. Bài tập tự kiểm tra

Một database dùng chung bị mất kết nối ở region A. Trong vòng một phút, các cảnh báo sau xuất hiện:

- CheckoutTimeout tại region A, ba pod khác nhau.
- BillingWorkerFailure tại region A.
- ReportingQuerySlow tại region A.
- CheckoutHigh5xx tại region B.

**Câu hỏi 1:** Có nên gửi một thông báo riêng cho từng pod checkout ở region A không?

**Đáp án:** Thường không nếu cùng một đội xử lý và cùng một nguyên nhân. Có thể group theo alertname, service, environment và region; vẫn giữ pod trong chi tiết để điều tra.

**Câu hỏi 2:** Có nên inhibition tất cả cảnh báo checkout ở mọi region khi DatabaseUnavailable tại region A firing không?

**Đáp án:** Không. Inhibition cần giới hạn theo environment và region. Cảnh báo checkout ở region B phải tiếp tục được xử lý độc lập.

**Câu hỏi 3:** Có thể tương quan BillingWorkerFailure và ReportingQuerySlow vào cùng incident database không?

**Đáp án:** Có thể nếu có bằng chứng chúng cùng phụ thuộc database A và thời điểm phù hợp. Hãy ghi nhận chúng là triệu chứng liên quan, đồng thời giữ alert nguồn và component cụ thể.

**Câu hỏi 4:** Nếu DatabaseUnavailable resolved nhưng CheckoutTimeout vẫn firing thì sao?

**Đáp án:** Cần gửi hoặc khôi phục thông báo target theo hành vi inhibition của hệ thống, điều tra xem timeout còn tồn tại do backlog hoặc nguyên nhân khác, và cập nhật incident. Không đóng incident chỉ vì source alert đã resolved.

## Ghi nhớ

Deduplication tránh gửi lặp cùng alert identity; grouping gom nhiều alert instance vào một thông báo; correlation liên kết các triệu chứng có khả năng thuộc cùng incident; inhibition tạm ngăn cảnh báo phụ khi cảnh báo nguyên nhân đã hoạt động. Chọn group key theo đơn vị công việc, giữ service, region, tenant hoặc component khi chúng làm thay đổi phạm vi tác động, và kiểm thử cả trường hợp cần gom lẫn trường hợp phải tách. Mục tiêu là giảm nhiễu nhưng vẫn bảo toàn bằng chứng và phạm vi để đội trực xử lý chính xác.
