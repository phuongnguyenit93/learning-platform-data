# Ức chế cảnh báo hệ quả khi đã có cảnh báo nguyên nhân phù hợp

Một sự cố ở tầng nền tảng có thể tạo ra nhiều triệu chứng ở các dịch vụ phụ thuộc. Ví dụ, database ngừng phục vụ có thể làm connection timeout tăng, request checkout thất bại, độ trễ tăng và hàng đợi tích tụ. Nếu mỗi triệu chứng đều gửi một page riêng, đội trực có thể nhận nhiều thông báo mô tả cùng một sự cố. Inhibition trong Alertmanager giúp tạm ức chế notification của cảnh báo hệ quả khi một cảnh báo nguyên nhân phù hợp đang firing trong cùng phạm vi.

Inhibition hữu ích để giảm nhiễu, nhưng một quy tắc quá rộng có thể che mất sự cố độc lập. Thiết kế đúng cần xác định rõ alert nguồn, alert đích và các nhãn bắt buộc phải giống nhau. Cần kiểm thử cả khi nguyên nhân xuất hiện, khi nguyên nhân được khắc phục, khi nhãn thiếu và khi hai sự cố xảy ra ở các vùng khác nhau.

Sau bài học này, bạn có thể:

- Giải thích vai trò source alert, target alert và equal labels trong inhibition.
- Phân biệt inhibition với grouping, deduplication và silence.
- Viết quy tắc ức chế có phạm vi giới hạn theo service, environment, region hoặc cluster.
- Nhận diện rủi ro khi nhãn dùng để so khớp bị thiếu hoặc có giá trị rỗng.
- Dự đoán hành vi notification khi source bắt đầu firing hoặc chuyển sang resolved.
- Kiểm thử để bảo đảm inhibition giảm thông báo trùng mà không che sự cố độc lập.

## 1. Khi nào cần inhibition?

Inhibition phù hợp khi một cảnh báo có độ tin cậy và mức độ nghiêm trọng cao đã mô tả nguyên nhân hoặc tình trạng gốc, còn một số cảnh báo khác chỉ là hệ quả có thể dự đoán trong cùng phạm vi.

Ví dụ:

~~~text
DatabaseUnavailable (page)
       |
       +--> CheckoutDatabaseTimeout (warning)
       |
       +--> OrdersQueryLatencyHigh (warning)
       |
       +--> WorkerRetryRateHigh (warning)
~~~

Khi database của một region thực sự không khả dụng, đội trực cần ưu tiên xử lý cảnh báo gốc. Các cảnh báo timeout, latency và retry vẫn có giá trị chẩn đoán, nhưng gửi từng notification có thể làm tăng nhiễu trong lúc nguyên nhân đã rõ.

Inhibition cho phép giữ các alert hệ quả ở trạng thái firing trong hệ thống quan sát, đồng thời ngăn notification của chúng được gửi khi điều kiện ức chế còn hiệu lực. Nhờ vậy, người vận hành vẫn có thể xem trạng thái và dữ liệu của các triệu chứng khi cần.

### Dấu hiệu cho thấy inhibition có thể phù hợp

- Một alert nguyên nhân đáng tin cậy xuất hiện trước hoặc cùng lúc với nhiều triệu chứng đã biết.
- Các alert hệ quả không yêu cầu hành động độc lập khi nguyên nhân gốc đang được xử lý.
- Source và target có thể được xác định bằng alertname, severity và labels ổn định.
- Có một phạm vi chung như environment, region, cluster hoặc dependency để tránh ức chế chéo.
- Khi source resolved, target cần được phép thông báo nếu vẫn firing.

Không dùng inhibition chỉ vì hai cảnh báo thường xuất hiện cùng lúc. Cần có quan hệ vận hành đủ rõ để giải thích vì sao xử lý source làm target bớt cần một notification riêng.

## 2. Source, target và equal labels

Một inhibition rule trong Alertmanager có ba phần chính:

| Thành phần | Ý nghĩa | Câu hỏi thiết kế |
|---|---|---|
| Source matchers | Chọn alert nguyên nhân có thể ức chế alert khác. | Alert nào đủ tin cậy và nghiêm trọng để làm source? |
| Target matchers | Chọn alert hệ quả có thể bị ức chế. | Những triệu chứng nào không cần notification riêng khi source đang hoạt động? |
| Equal labels | Các nhãn phải có cùng giá trị giữa source và target. | Hai alert phải thuộc cùng phạm vi nào mới được ức chế? |

Inhibition chỉ có hiệu lực khi có source alert phù hợp đang firing, target alert phù hợp cũng đang firing và các nhãn trong equal có giá trị khớp nhau. Source đã resolved hoặc hết thời gian hoạt động sẽ không còn ức chế target.

### Chọn source alert

Source nên là tín hiệu phản ánh tình trạng gốc hoặc phạm vi mất khả năng phục vụ đủ rõ. Ví dụ:

- DatabaseUnavailable.
- ClusterUnreachable.
- RegionNetworkPartition.
- QueueBrokerUnavailable.
- PaymentProviderUnavailable.

Một alert CPU cao đơn lẻ thường không phải source tốt để ức chế hàng loạt cảnh báo latency. CPU cao có thể chỉ là tải tăng bình thường và không chứng minh một nguyên nhân chung.

Source nên có:

- Điều kiện kích hoạt được kiểm thử và ít false positive.
- Severity phản ánh mức độ tác động.
- Nhãn phạm vi ổn định như env, region, cluster hoặc dependency.
- Ownership và runbook để người trực biết cần làm gì.

### Chọn target alert

Target là các cảnh báo hệ quả mà notification riêng có thể gây nhiễu khi source đang firing. Ví dụ:

- CheckoutDatabaseTimeout.
- OrdersQueryLatencyHigh.
- WorkerDatabaseRetryHigh.
- DatabaseConnectionPoolWaitHigh.

Chỉ đưa vào target những alert thực sự có quan hệ với source. Không dùng matcher chung kiểu severity=warning để ức chế mọi cảnh báo warning trong môi trường, vì các vấn đề độc lập cũng có thể bị che.

### Chọn equal labels

Equal xác định phạm vi mà source và target phải cùng thuộc về. Ví dụ:

- env: cùng production hoặc staging.
- region: cùng vùng triển khai.
- cluster: cùng cluster.
- dependency: cùng database hoặc broker.

Nếu source là database dùng chung cho nhiều service, label dependency có thể là khóa chung tốt hơn service. Service của source và target có thể khác nhau, vì vậy không nên bắt buộc equal service nếu hai alert mô tả hai thành phần khác nhau nhưng cùng phụ thuộc vào một database.

## 3. Ví dụ: database outage ức chế các cảnh báo hệ quả

Giả sử dịch vụ checkout và orders cùng phụ thuộc vào database orders-db. Khi database ngừng hoạt động, alert DatabaseUnavailable được phát ở mức page. Các alert timeout và query latency của hai dịch vụ là hệ quả trực tiếp.

Các alert cần có labels nhất quán:

~~~yaml
# Source alert
labels:
  dependency: orders-db
  env: production
  region: ap-southeast-1
  severity: page

# Target alert
labels:
  dependency: orders-db
  env: production
  region: ap-southeast-1
  severity: warning
~~~

Inhibition rule minh họa:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
      - severity="page"
    target_matchers:
      - alertname=~"CheckoutDatabaseTimeout|OrdersQueryLatencyHigh|WorkerDatabaseRetryHigh"
      - severity="warning"
    equal: ['dependency', 'env', 'region']
~~~

Khi DatabaseUnavailable firing với dependency=orders-db, env=production và region=ap-southeast-1, các target có cùng ba giá trị này sẽ bị ức chế notification. Target ở region khác hoặc phụ thuộc vào database khác vẫn có thể gửi notification.

Đây là ví dụ cấu hình; alertname, labels và matcher phải khớp chính xác với rule thực tế. Receiver và routing được cấu hình riêng trong phần route của Alertmanager.

### Vì sao không dùng equal service?

Source mô tả database, còn target có thể mô tả checkout, orders hoặc worker. Nếu service khác nhau thì equal service không khớp và inhibition không xảy ra. Label dependency biểu diễn quan hệ chung rõ hơn.

Ngược lại, nếu source và target đều thuộc cùng một service và sự cố chỉ nên được ức chế trong service đó, có thể thêm service vào equal để thu hẹp phạm vi.

## 4. Chọn phạm vi ức chế an toàn

Phạm vi equal cần đủ hẹp để source chỉ ức chế target trong cùng một vùng ảnh hưởng.

| Tình huống | Labels nên cân nhắc trong equal |
|---|---|
| Database dùng chung trong một region | dependency, env, region |
| Broker được triển khai riêng theo cluster | dependency, env, cluster |
| Mất kết nối toàn bộ cluster | env, cluster |
| Lỗi một service trong một region | service, env, region |
| Dependency đa tenant nhưng cách ly theo tier | dependency, env, tenant_tier |

Không có bộ equal dùng chung cho mọi rule. Chọn các nhãn biểu diễn ranh giới mà một source alert thực sự bao phủ.

### Phạm vi quá rộng

Giả sử source DatabaseUnavailable chỉ firing tại region A nhưng inhibition rule chỉ dùng equal env. Nếu target CheckoutDatabaseTimeout ở region B cũng có env=production, target đó có thể bị ức chế dù database ở region B vẫn khỏe và timeout có nguyên nhân khác.

Đây là lỗi nguy hiểm vì một incident độc lập có thể mất notification. Bổ sung region hoặc cluster vào equal nếu đó là ranh giới của source.

### Phạm vi quá hẹp

Nếu source database và target checkout cùng phụ thuộc một database nhưng source không có label service giống target, dùng equal service khiến rule không bao giờ khớp. Tương tự, nếu source không có label cluster nhưng target có, việc so khớp có thể không đạt ý định.

Hãy thiết kế schema labels từ đầu cho cả source và target. Nếu cần một quan hệ chung, thêm label như dependency hoặc failure_domain vào cả hai loại alert.

## 5. Rủi ro khi labels bị thiếu hoặc rỗng

Đây là một điểm cần đặc biệt chú ý trong Alertmanager: khi một label được liệt kê trong equal không tồn tại ở cả source lẫn target, giá trị của nó được xem như chuỗi rỗng ở cả hai phía. Vì vậy, hai alert cùng thiếu label có thể được xem là bằng nhau cho nhãn đó.

Ví dụ, rule dùng:

~~~yaml
equal: ['env', 'region']
~~~

Nếu cả source và target đều thiếu region, chúng có thể thỏa điều kiện equal đối với region vì cả hai cùng có giá trị rỗng. Điều này có thể khiến source ở phạm vi không xác định ức chế target ở phạm vi không xác định ngoài dự kiến.

Biện pháp phòng ngừa:

- Bảo đảm source và target luôn có các nhãn phạm vi bắt buộc.
- Chuẩn hóa giá trị như production, staging và tên region.
- Không coi nhãn thiếu là một wildcard có chủ đích.
- Có rule hoặc kiểm tra chất lượng dữ liệu để phát hiện alert thiếu env, region, cluster hoặc dependency.
- Kiểm thử riêng trường hợp nhãn bị thiếu ở cả hai phía và chỉ thiếu ở một phía.

Không đưa vào equal những nhãn mà instrumentation không bảo đảm có mặt. Nếu một chiều không áp dụng cho loại alert đó, hãy thiết kế matcher và phạm vi khác thay vì dựa vào giá trị rỗng.

## 6. Hành vi theo vòng đời source và target

Inhibition phụ thuộc trạng thái hiện tại của alert, vì vậy cần hiểu điều gì xảy ra khi source bắt đầu firing, target đến muộn hoặc source resolved.

| Tình huống | Hành vi mong đợi |
|---|---|
| Source firing, target firing, equal khớp | Notification của target bị ức chế. |
| Source firing, target firing, equal không khớp | Target không bị rule này ức chế. |
| Source resolved, target vẫn firing | Target không còn bị source đó ức chế và có thể được thông báo. |
| Source firing trước, target xuất hiện sau | Target có thể bị ức chế ngay khi thỏa matcher và equal. |
| Target firing trước, source xuất hiện sau | Khi source phù hợp bắt đầu firing, target có thể chuyển sang trạng thái inhibited. |
| Source và target cùng thiếu một label equal | Có thể được xem là cùng giá trị rỗng; phải kiểm thử và ngăn bằng schema labels. |
| Một alert khớp cả source và target matcher | Alert đó không tự ức chế chính nó theo quy tắc inhibition. |

Khi source resolved, target có thể gửi notification nếu vẫn firing. Thời điểm gửi thực tế còn chịu ảnh hưởng của group_wait, group_interval, repeat_interval và trạng thái notification group. Đội trực cần biết có thể nhận một notification muộn cho triệu chứng vẫn còn tồn tại sau khi nguyên nhân gốc đã hết.

Inhibition không xóa target alert, không chuyển target sang resolved và không ngăn Prometheus đánh giá rule. Nó chỉ tác động đến notification của Alertmanager.

## 7. Inhibition khác grouping, deduplication và silence

Các cơ chế giảm nhiễu này có mục tiêu khác nhau:

| Cơ chế | Câu hỏi | Hành vi |
|---|---|---|
| Grouping | Những alert nào nên xuất hiện cùng một notification? | Gom alert instance theo group_by. |
| Deduplication | Có cần gửi lại cùng trạng thái notification không? | Hạn chế gửi lặp của group theo trạng thái và thời điểm. |
| Inhibition | Có source alert phù hợp đang firing khiến target ít cần notification riêng không? | Ức chế notification của target khi source và equal khớp. |
| Silence | Có cần tạm ngừng notification khớp matcher trong một thời gian không? | Bỏ qua notification theo matcher và thời hạn do người vận hành tạo. |

Ví dụ:

- Grouping gom 12 alert pod checkout vào một notification theo service và cluster.
- Deduplication không gửi lại notification giống hệt ngay sau lần gửi đầu nếu group không thay đổi.
- Inhibition ức chế alert CheckoutDatabaseTimeout khi DatabaseUnavailable cùng dependency và region đang firing.
- Silence tạm ngừng alert của một cluster trong cửa sổ bảo trì đã được phê duyệt.

Không dùng silence để thay thế inhibition khi quan hệ source-target có thể mô tả bằng rule. Không dùng grouping để giả định các alert cùng group có chung nguyên nhân.

## 8. Các mẫu inhibition thường gặp

### Cluster outage ức chế cảnh báo node và workload

Khi cluster control plane hoặc kết nối cluster mất hoàn toàn, hàng loạt node và workload có thể báo không scrape được. Một source ClusterUnreachable có thể ức chế các target NodeNotReady và WorkloadUnreachable trong cùng cluster.

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ClusterUnreachable"
      - severity="page"
    target_matchers:
      - alertname=~"NodeNotReady|WorkloadUnreachable"
    equal: ['env', 'cluster']
~~~

Chỉ dùng khi source thực sự bao phủ toàn cluster. Nếu chỉ mất một node, source không nên ức chế cảnh báo của các node khác.

### Broker outage ức chế cảnh báo consumer backlog

Broker không khả dụng có thể làm consumer retry và queue age tăng. Có thể ức chế các cảnh báo hệ quả nếu chúng cùng broker, cluster và environment:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="QueueBrokerUnavailable"
      - severity="page"
    target_matchers:
      - alertname=~"ConsumerLagHigh|QueueAgeHigh|ConsumerRetryHigh"
    equal: ['dependency', 'env', 'cluster']
~~~

Không ức chế mọi alert consumer. Một lỗi xử lý message riêng lẻ hoặc dead-letter queue tăng do dữ liệu không hợp lệ có thể là sự cố độc lập và vẫn cần notification.

### Network partition ức chế các cảnh báo reachability cùng vùng

Một alert network partition đáng tin cậy có thể ức chế một số cảnh báo không thể kết nối đến dependency trong cùng failure domain. Hãy dùng region, availability zone hoặc network segment phù hợp với topology. Nếu source chỉ phản ánh một subnet, không dùng nó để ức chế target ở toàn region.

## 9. Thiết kế inhibition rule theo từng bước

1. **Chọn failure mode:** xác định nguyên nhân nào tạo ra nhiều cảnh báo hệ quả.
2. **Chọn source:** tìm alert có thể chứng minh nguyên nhân hoặc tình trạng gốc.
3. **Liệt kê target:** chỉ chọn các alert hệ quả không cần notification riêng trong lúc source đang hoạt động.
4. **Xác định failure domain:** region, cluster, dependency, service hoặc môi trường nào phải giống nhau.
5. **Kiểm tra labels:** bảo đảm cả source và target có đủ các nhãn equal, cùng tên và cùng giá trị chuẩn hóa.
6. **Viết matcher hẹp:** dùng alertname, severity và điều kiện cụ thể; tránh matcher quá rộng.
7. **Kiểm tra vòng đời:** source firing, target đến trước/sau, source resolved và alert kéo dài.
8. **Kiểm tra sự cố độc lập:** target ở region khác, dependency khác hoặc failure mode khác vẫn phải thông báo.
9. **Quan sát sau triển khai:** theo dõi alert bị inhibited và xác minh không có incident quan trọng bị che.

### Mẫu câu hỏi review

- Source có thật sự là nguyên nhân hoặc trạng thái gốc không?
- Source có thể firing do một tình trạng bình thường hoặc nhiễu không?
- Target nào là hệ quả trực tiếp, target nào có thể độc lập?
- Các nhãn equal có đại diện đúng failure domain không?
- Nếu label bị thiếu hoặc rỗng, rule có thể ức chế quá rộng không?
- Khi source resolved, target còn firing có được thông báo không?
- Có người sở hữu và runbook cho source alert không?

## 10. Kiểm thử inhibition

Không nên đưa inhibition vào production chỉ dựa trên việc YAML hợp lệ. Cần kiểm tra ma trận source, target và nhãn.

| Kịch bản | Source | Target | Labels equal | Kết quả mong đợi |
|---|---|---|---|---|
| Cùng database, cùng region | Firing | Firing | Khớp | Target bị ức chế. |
| Khác region | Firing | Firing | Không khớp region | Target vẫn được thông báo. |
| Khác dependency | Firing | Firing | Không khớp dependency | Target vẫn được thông báo. |
| Source đã resolved | Resolved | Firing | Khớp | Target không còn bị source ức chế. |
| Source chưa xuất hiện | Không có | Firing | Không áp dụng | Target được thông báo theo route. |
| Source và target cùng thiếu region | Firing | Firing | Cùng rỗng | Phải phát hiện rủi ro và ngăn bằng schema/validation. |
| Target là lỗi độc lập | Firing | Firing | Có thể khớp một số nhãn | Matcher phải bảo đảm target độc lập không bị chọn. |
| Alert khớp cả source và target | Firing | Cùng alert | Khớp | Alert không tự ức chế chính nó. |

### Quy trình kiểm tra thực tế

1. Dùng staging hoặc alert tổng hợp với labels giả lập.
2. Phát source alert và xác nhận source đang firing.
3. Phát target có cùng dependency, env và region.
4. Xác nhận target vẫn hiển thị trong danh sách alert nhưng notification bị ức chế.
5. Phát target ở region hoặc dependency khác và xác nhận notification vẫn được gửi.
6. Resolve source trong khi target tiếp tục firing; xác nhận target được phép thông báo trở lại theo timing của group.
7. Thử thiếu labels equal ở cả source và target.
8. Kiểm tra receiver, notification log và audit để xác nhận đúng alert nào bị inhibited.

Với Alertmanager, có thể kiểm tra cấu hình bằng amtool check-config theo phiên bản đang dùng. Việc kiểm tra cấu hình chỉ xác nhận cú pháp; cần thử trạng thái thực tế để chứng minh matcher và equal labels có hành vi đúng.

## 11. Theo dõi chất lượng inhibition sau triển khai

Giảm số notification chưa đủ để kết luận rule tốt. Hãy theo dõi:

- Số target alert bị inhibited theo source alert.
- Tỷ lệ source alert bị đánh giá là false positive sau incident.
- Số incident có target quan trọng bị ức chế ngoài dự kiến.
- Số notification target được gửi sau khi source resolved.
- Thời gian từ source firing đến khi target bị ức chế.
- Số target không được ức chế dù cùng sự cố vì labels không khớp.
- Tỷ lệ alert thiếu nhãn env, region, cluster hoặc dependency.
- Phản hồi của đội trực về mức giảm nhiễu và khả năng chẩn đoán.

Nếu target thường xuyên được gửi ngay sau khi source resolved dù sự cố đã kết thúc, hãy xem target có tự resolve đúng hay không. Nếu target vẫn firing sau khi nguyên nhân đã hết, cần kiểm tra ngưỡng, cửa sổ và độ trễ phục hồi của metric.

Nếu một incident bị bỏ sót do inhibition, ưu tiên thu hẹp source/target matchers hoặc bổ sung nhãn failure domain. Không mở rộng inhibition chỉ để giảm thêm notification mà chưa chứng minh quan hệ nhân quả.

## 12. Lỗi thường gặp

- Chọn source quá yếu, chẳng hạn CPU cao, để ức chế nhiều triệu chứng không liên quan.
- Chọn target quá rộng như mọi alert severity=warning.
- Bỏ region hoặc cluster khỏi equal khiến source ở nơi này ức chế target ở nơi khác.
- Dùng equal service dù source và target mô tả hai service khác nhau nhưng cùng dependency.
- Dựa vào nhãn equal có thể thiếu hoặc rỗng.
- Không chuẩn hóa tên label hoặc giá trị giữa các rule.
- Nghĩ rằng inhibition xóa alert hoặc chuyển target sang resolved.
- Nghĩ rằng target sẽ không bao giờ được gửi sau khi source đã resolved.
- Dùng inhibition thay cho sửa ngưỡng, sửa telemetry hoặc xử lý alert không có owner.
- Không kiểm thử target độc lập và trường hợp source firing giả.

## 13. Checklist trước khi đưa rule vào production

- [ ] Source là alert nguyên nhân đáng tin cậy và có severity phù hợp.
- [ ] Target chỉ gồm các alert hệ quả thực sự có thể ức chế.
- [ ] Source và target có labels chung biểu diễn failure domain.
- [ ] Equal gồm đủ env, region, cluster hoặc dependency theo phạm vi.
- [ ] Các labels equal luôn tồn tại và có giá trị chuẩn hóa.
- [ ] Matcher không quá rộng và không chọn nhầm alert độc lập.
- [ ] Source và target không vô tình tự ức chế theo cấu hình.
- [ ] Đã kiểm thử source firing, source resolved và target đến trước/sau.
- [ ] Đã kiểm thử region/dependency khác nhau và labels bị thiếu.
- [ ] Đã xác nhận target vẫn hiển thị trong hệ thống alert khi notification bị ức chế.
- [ ] Đã xác nhận target được thông báo trở lại nếu vẫn firing sau khi source resolved.
- [ ] Có owner, runbook và quy trình review rule inhibition.
- [ ] Có theo dõi số alert bị inhibited và sự cố bị che ngoài dự kiến.

## Kết luận

Inhibition giúp giảm notification của các cảnh báo hệ quả khi một source alert phù hợp đang firing trong cùng failure domain. Thiết kế an toàn cần source đáng tin cậy, target cụ thể và equal labels phản ánh đúng environment, region, cluster hoặc dependency. Hãy đặc biệt kiểm tra nhãn thiếu hoặc rỗng, vì hai alert cùng thiếu một nhãn equal có thể được xem là khớp. Inhibition chỉ điều khiển notification; alert đích vẫn tồn tại và có thể được thông báo khi source resolved. Kiểm thử cả sự cố chung lẫn sự cố độc lập giúp giảm nhiễu mà không che mất vấn đề cần xử lý.
