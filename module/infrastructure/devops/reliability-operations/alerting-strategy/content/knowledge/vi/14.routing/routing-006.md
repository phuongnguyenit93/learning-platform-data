# Xử lý dịch vụ dùng chung có nhiều đội cùng chịu trách nhiệm

Một nền tảng có thể có nhiều dịch vụ cùng phụ thuộc vào database, message broker, hệ thống định danh, DNS hoặc Kubernetes cluster dùng chung. Khi một thành phần như vậy gặp sự cố, nhiều đội ứng dụng có thể nhận cảnh báo cùng lúc. Nếu tất cả thông báo đều được gửi tới mọi đội, người trực bị quá tải và không rõ ai đang điều phối. Nếu chỉ gửi cho đội sở hữu hạ tầng, các đội ứng dụng có thể không biết chức năng của họ đang bị ảnh hưởng.

Định tuyến cho dịch vụ dùng chung cần phân biệt **đội chịu trách nhiệm khôi phục thành phần**, **đội sở hữu dịch vụ bị ảnh hưởng** và **đội điều phối sự cố**. Một cảnh báo cần có một owner chính để nhận trách nhiệm hành động đầu tiên; các đội hỗ trợ được thêm vào theo bằng chứng và phạm vi tác động. Cách tổ chức này giữ rõ quyền sở hữu mà vẫn giúp các bên phối hợp khi một lỗi lan qua nhiều dịch vụ.

Trong **DEVOPS_ALERTING_STRATEGY**, bài học này hướng dẫn thiết kế ownership, metadata và route cho những dịch vụ có nhiều đội phụ thuộc hoặc cùng tham gia xử lý.

## 1. Vì sao định tuyến dịch vụ dùng chung khó hơn?

Một dịch vụ dùng chung thường có hai loại trách nhiệm:

- **Trách nhiệm cung cấp nền tảng:** duy trì thành phần dùng chung, năng lực, tính sẵn sàng, bảo mật và khả năng khôi phục.
- **Trách nhiệm tiêu thụ dịch vụ:** bảo đảm ứng dụng của đội mình sử dụng phụ thuộc đúng cách, có timeout, retry, fallback và SLO phù hợp.

Ví dụ, đội Data Platform sở hữu database dùng chung. Đội Payments, Catalog và Identity đều có ứng dụng kết nối tới database đó. Khi database không nhận kết nối:

- Data Platform chịu trách nhiệm chính về database, failover, dung lượng và phục hồi.
- Payments chịu trách nhiệm đánh giá giao dịch thanh toán bị ảnh hưởng, xử lý retry và đối soát.
- Catalog chịu trách nhiệm đánh giá chức năng tra cứu hoặc cập nhật sản phẩm.
- Identity chịu trách nhiệm xác minh tác động tới đăng nhập hoặc phân quyền.
- Incident commander điều phối nếu phạm vi và mức ảnh hưởng cần một sự cố liên đội.

Nếu một cảnh báo database gửi đồng thời tới tất cả đội ứng dụng mà không nêu owner chính, nhiều người có thể cùng thực hiện thao tác rủi ro hoặc chờ nhau xử lý. Nếu cảnh báo chỉ tới Data Platform mà không có cơ chế thông báo tác động, các đội tiêu thụ có thể không chuẩn bị được phương án giảm thiểu.

## 2. Phân biệt owner của thành phần và owner của tác động

Không nên gán owner chỉ dựa trên nơi phát metric hoặc máy chủ đang chạy. Hãy xác định ai có quyền và khả năng thực hiện hành động đầu tiên.

| Loại trách nhiệm | Vai trò | Ví dụ |
|---|---|---|
| Component owner | Sở hữu và khôi phục thành phần dùng chung | Data Platform sở hữu database cluster |
| Service owner | Sở hữu hành vi và SLO của dịch vụ tiêu thụ | Payments sở hữu checkout và giao dịch |
| Dependency owner | Đội chịu trách nhiệm cho phụ thuộc liên quan | Network Platform sở hữu đường kết nối giữa vùng |
| Incident coordinator | Điều phối nhiều đội, cập nhật phạm vi và quyết định ưu tiên | Incident commander |
| Business/service stakeholder | Cung cấp thông tin tác động nghiệp vụ và khách hàng | Product hoặc customer operations |

Một alert về database replication lag nên được định tuyến chính tới Data Platform vì đội này có thể điều tra replication và failover. Một alert về tỷ lệ giao dịch checkout thất bại nên được định tuyến chính tới Payments, kể cả khi giả thuyết ban đầu là database chậm. Alert checkout mô tả tác động ở tầng dịch vụ; đội Payments cần xác minh SLI và bảo vệ giao dịch. Khi có bằng chứng database là nguyên nhân, Data Platform được mời tham gia theo quy trình phối hợp.

### Một alert nên có một owner chính

Trong metadata, dùng một nhãn owner có giá trị chuẩn hóa, ví dụ `owner_team: data-platform`. Tránh nhét nhiều tên đội vào cùng một label như `team: payments,data-platform,network`, vì route matcher khó kiểm tra, danh sách dễ sai chính tả và ownership không còn rõ.

Các đội hỗ trợ có thể được ghi trong annotation, service catalog hoặc hồ sơ incident. Nếu cần gửi tới nhiều receiver, hãy cấu hình rõ các route bổ sung và kiểm tra hành vi `continue`; không dựa vào chuỗi tên team trong một label.

## 3. Xây dựng ma trận ownership cho dịch vụ dùng chung

Trước khi cấu hình route, lập ma trận để xác định đội nhận đầu tiên và đội hỗ trợ theo từng loại tín hiệu.

| Thành phần / tín hiệu | Owner chính | Đội hỗ trợ thường gặp | Hành động đầu tiên |
|---|---|---|---|
| Database availability, replication, storage | Data Platform | Payments, Catalog, Identity | Xác minh primary, replication, kết nối và phương án failover |
| Message broker availability, partition health | Messaging Platform | Payments, Fulfillment, Notifications | Kiểm tra broker, partition, consumer lag và quota |
| Shared DNS hoặc service discovery | Network Platform | Tất cả service bị ảnh hưởng | Xác minh resolver, zone, propagation và đường truy cập |
| Kubernetes control plane hoặc node pool dùng chung | Platform Engineering | Các đội workload | Kiểm tra API server, node condition, capacity và scheduling |
| Tỷ lệ lỗi của checkout | Payments | Data Platform nếu có bằng chứng phụ thuộc | Xác định giao dịch, SLI, phạm vi và khả năng rollback |
| Đăng nhập thất bại ở Identity | Identity | Network hoặc Data Platform theo nguyên nhân | Xác minh authentication flow và phụ thuộc |

Ma trận phải phản ánh kiến trúc thực tế và lịch trực. Một thành phần có thể có owner khác nhau theo môi trường hoặc vùng. Hãy giữ nguồn dữ liệu ownership ở nơi các đội có thể cập nhật và dùng cùng quy ước trong labels, route và runbook.

## 4. Phân loại alert theo nơi phát hiện và nơi hành động

Để định tuyến chính xác, phân biệt hai nhóm alert:

**Alert sức khỏe của thành phần dùng chung** phát hiện trực tiếp vấn đề ở database, broker, DNS hoặc nền tảng. Owner chính thường là đội cung cấp thành phần.

**Alert tác động ở dịch vụ tiêu thụ** phát hiện người dùng không hoàn tất thao tác, tỷ lệ lỗi tăng hoặc SLO suy giảm. Owner chính là đội sở hữu dịch vụ đó.

Hai nhóm alert có thể xuất hiện cùng lúc và bổ sung cho nhau. Không nên tự động chuyển mọi alert ứng dụng sang đội nền tảng chỉ vì ứng dụng có phụ thuộc chung. Tương tự, không nên chuyển mọi alert thành phần dùng chung sang đội ứng dụng chỉ vì họ là người dùng của thành phần.

Ví dụ:

| Alert | Owner chính | Vì sao |
|---|---|---|
| `DatabaseConnectionsExhausted` | Data Platform | Cần khôi phục pool, capacity hoặc database configuration |
| `CheckoutHighErrorRatio` | Payments | Cần đánh giá tác động giao dịch và hành vi checkout |
| `BrokerConsumerLagHigh` | Messaging Platform hoặc owner consumer tùy metric | Xác định lag ở broker hay consumer và ai có thể khắc phục |
| `IdentityLoginFailureRatio` | Identity | Đo tác động ở hành trình đăng nhập |

Nếu metric không đủ để xác định owner, route tới hàng đợi vận hành mặc định để triage. Không tạo route giả định dựa trên tên alert hoặc tên máy chủ.

## 5. Chuẩn hóa labels và annotations cho routing

Một schema đơn giản giúp các route hoạt động nhất quán:

| Trường | Loại | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `service` | Label | Dịch vụ hoặc thành phần phát alert | `shared-database` |
| `owner_team` | Label | Đội nhận trách nhiệm đầu tiên | `data-platform` |
| `environment` | Label | Môi trường | `production` |
| `region` | Label | Phạm vi địa lý nếu có | `ap-southeast-1` |
| `severity` | Label | Mức phản ứng ban đầu | `page`, `ticket`, `warning` |
| `notify_scope` | Label | Phạm vi thông báo đặc biệt | `shared_dependency` |
| `affected_services` | Annotation | Dịch vụ tiêu thụ có thể bị ảnh hưởng | `payments,catalog,identity` |
| `support_teams` | Annotation | Đội có thể cần phối hợp | `payments,data-platform` |
| `runbook_url` | Annotation | Hướng dẫn xử lý | Liên kết runbook thành phần |

`owner_team` nên là một giá trị duy nhất, chuẩn hóa theo danh mục đội. `affected_services` và `support_teams` là nội dung hỗ trợ điều tra; không nên mặc định dùng chuỗi phân tách bằng dấu phẩy làm khóa route. Nếu cần định tuyến tới nhiều đội tự động, hãy biểu diễn bằng các route cụ thể hoặc dùng hệ thống điều phối incident có khả năng phân giải danh sách owner.

Không đưa request ID, trace ID, timestamp hoặc giá trị metric hiện tại vào labels. Những giá trị này làm identity thay đổi liên tục và có thể phá vỡ deduplication, grouping và routing.

## 6. Route chính theo owner và môi trường

Alertmanager chọn route dựa trên labels. Có thể tổ chức cây route theo môi trường, owner team và severity. Ví dụ:

~~~yaml
route:
  receiver: operations-default
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="production"
        - owner_team="data-platform"
      receiver: data-platform-oncall
      routes:
        - matchers:
            - severity="page"
          receiver: data-platform-pager
        - matchers:
            - severity="ticket"
          receiver: data-platform-work-queue
    - matchers:
        - environment="production"
        - owner_team="payments"
      receiver: payments-oncall
    - matchers:
        - environment="production"
        - owner_team="identity"
      receiver: identity-oncall
    - matchers:
        - environment="staging"
      receiver: staging-notifications
~~~

Đây là cấu hình minh họa; cần kiểm tra semantics route, kế thừa receiver và thứ tự nhánh theo phiên bản Alertmanager đang dùng. Route mặc định `operations-default` phải có người hoặc hàng đợi chịu trách nhiệm cho alert thiếu owner hoặc không khớp nhánh cụ thể.

### Không định tuyến chỉ theo service name

Một shared service có thể có nhiều instance, vùng và môi trường. Route chỉ theo `service` có thể gửi alert staging tới lịch trực production hoặc gom các vùng có owner khác nhau. Kết hợp owner với environment và các nhãn phạm vi cần thiết.

### Dùng fallback có chủ đích

Fallback không phải nơi để bỏ quên cảnh báo. Cần có:

- Người hoặc nhóm tiếp nhận.
- Quy trình xác minh metadata bị thiếu.
- Thời hạn chuyển tới owner đúng.
- Dashboard theo dõi alert rơi vào fallback.
- Cơ chế cảnh báo nếu fallback receiver không hoạt động.

Nếu fallback nhận quá nhiều alert, đó là dấu hiệu ownership hoặc schema labels chưa đầy đủ.

## 7. Phối hợp nhiều đội mà không gửi tràn lan

Không phải mọi alert của shared service đều cần paging tới tất cả đội tiêu thụ. Chọn mức thông báo theo bằng chứng và mức ảnh hưởng:

1. **Tín hiệu thành phần:** gửi owner của thành phần để điều tra và khôi phục.
2. **Tác động đã xác nhận ở một dịch vụ:** gửi owner dịch vụ bị ảnh hưởng.
3. **Nhiều dịch vụ cùng bị ảnh hưởng:** tạo hoặc nâng incident liên đội, mời các owner liên quan qua dependency map.
4. **Tác động diện rộng hoặc cần điều phối:** chỉ định incident commander và dùng kênh cập nhật chung.

Một cách triển khai là route alert của shared component tới on-call owner và đồng thời gửi một bản tới incident coordination khi `notify_scope="shared_dependency"` và severity yêu cầu. Hệ thống điều phối incident dùng service catalog để xác định đội tiêu thụ bị ảnh hưởng. Như vậy, Alertmanager không phải tự suy diễn một danh sách team từ chuỗi label.

Ví dụ route gửi tới owner và incident coordination:

~~~yaml
route:
  receiver: operations-default
  routes:
    - matchers:
        - owner_team="data-platform"
      receiver: data-platform-oncall
      continue: true
    - matchers:
        - notify_scope="shared_dependency"
        - severity="page"
      receiver: incident-coordination
~~~

Trong cấu hình này, `continue: true` ở nhánh đầu cho phép tiếp tục xét nhánh cùng cấp sau khi route owner đã khớp. Cần kiểm thử để xác nhận alert được gửi tới cả hai receiver đúng như mong muốn. Incident coordination chịu trách nhiệm xác định dịch vụ tiêu thụ và mời đúng đội; không mặc định broadcast tới mọi team.

Nếu các đội thực sự cần nhận thông báo độc lập, có thể tạo các alert hoặc route cụ thể cho từng nhóm hành động. Hãy tránh fan-out chỉ để “mọi người đều biết” vì nó làm tăng thông báo, giảm trách nhiệm owner và gây mệt mỏi cho người trực.

## 8. Ví dụ luồng xử lý: database dùng chung ảnh hưởng nhiều dịch vụ

Giả sử database production bắt đầu từ chối kết nối tại region `ap-southeast-1`. Trong vòng một phút:

- `DatabaseConnectionsExhausted` firing.
- `CheckoutHighErrorRatio` firing.
- `IdentityLoginFailureRatio` tăng.
- `CatalogQueryLatencyHigh` firing.

Luồng xử lý:

1. `DatabaseConnectionsExhausted` được định tuyến tới Data Platform vì đây là owner của database.
2. Các alert checkout, identity và catalog vẫn được định tuyến tới owner dịch vụ tương ứng để đánh giá tác động người dùng.
3. Khi có bằng chứng cùng phụ thuộc database ở cùng region, hệ thống correlation tạo incident chung hoặc liên kết các alert vào một incident.
4. Incident commander xác định phạm vi, mức độ và thứ tự ưu tiên; mời Data Platform cùng các service owner liên quan.
5. Data Platform thực hiện chẩn đoán và khôi phục database; các đội ứng dụng đánh giá retry, queue, giao dịch lỗi và dữ liệu cần đối soát.
6. Sau khi database phục hồi, mỗi service owner xác nhận SLI và backlog của dịch vụ mình đã ổn định.
7. Incident chỉ đóng khi các tác động liên quan được xác minh, không chỉ khi alert database đã resolved.

Không nên để một alert database duy nhất thay thế các alert tác động ở tầng ứng dụng. Database có thể khỏe lại nhưng ứng dụng vẫn còn backlog, giao dịch chưa hoàn tất hoặc lỗi do connection pool chưa phục hồi.

## 9. Handoff và escalation giữa các đội

Khi chuyển trách nhiệm, thông báo cần có đủ thông tin để đội nhận không phải điều tra lại từ đầu:

- Alert hoặc incident ID và thời điểm bắt đầu.
- Service, environment, region, component bị ảnh hưởng.
- Tác động đã xác nhận tới người dùng hoặc SLO.
- Bằng chứng kỹ thuật: dashboard, query, log, trace hoặc thay đổi gần thời điểm xảy ra.
- Các bước đã thử và kết quả.
- Giả thuyết nguyên nhân cùng mức độ tin cậy.
- Hành động cần đội nhận thực hiện.
- Người điều phối và kênh cập nhật chung.

Escalation nên dựa trên điều kiện cụ thể:

- Owner chính không acknowledgement trong thời hạn.
- Alert tiếp tục firing hoặc phạm vi ảnh hưởng mở rộng.
- Có thêm service hoặc region bị ảnh hưởng.
- Cần quyền truy cập hoặc chuyên môn thuộc đội khác.
- Biện pháp khôi phục hiện tại không hiệu quả hoặc tăng rủi ro.

Không chuyển ticket qua lại chỉ vì một đội nghĩ lỗi nằm ở phụ thuộc. Đội nhận đầu tiên cần xác minh, cung cấp bằng chứng và phối hợp owner phụ thuộc. Khi chưa xác định nguyên nhân, incident commander giữ trách nhiệm điều phối cho tới khi có owner hành động rõ ràng.

## 10. Những lỗi định tuyến thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Một alert có nhiều owner chính trong cùng label | Không rõ ai chịu trách nhiệm và route khó kiểm soát | Một owner chính; ghi support team riêng |
| Shared component alert gửi tất cả đội tiêu thụ | Fan-out, paging trùng và khó triage | Gửi owner thành phần trước, dùng dependency map khi xác nhận tác động |
| Alert ứng dụng luôn route về đội nền tảng | Đội sở hữu dịch vụ không theo dõi SLI và tác động | Route theo service owner; mời dependency owner theo bằng chứng |
| Thiếu environment hoặc region | Alert staging có thể tới production on-call; phạm vi vùng bị mất | Bổ sung labels và kiểm tra schema |
| Route không có fallback | Alert không khớp nhánh có thể bị bỏ sót | Cấu hình default receiver có owner |
| Dùng chuỗi `support_teams` để match route | Regex phức tạp, tên đội dễ sai và khó bảo trì | Dùng route cụ thể hoặc incident orchestration |
| Không có incident coordinator | Nhiều đội hành động không đồng bộ | Chỉ định người điều phối khi vượt ngưỡng liên đội |
| Đóng incident khi component alert resolved | Backlog hoặc tác động ứng dụng còn tồn tại | Yêu cầu service owner xác nhận phục hồi |

## 11. Kiểm thử routing cho dịch vụ nhiều owner

Trước khi triển khai, kiểm thử ít nhất các tình huống:

1. Alert database production có `owner_team=data-platform` đi tới đúng lịch trực Data Platform.
2. Alert checkout production đi tới Payments dù có annotation về database dependency.
3. Alert identity ở staging không đi tới production on-call.
4. Alert thiếu owner đi tới fallback và được ghi nhận để sửa metadata.
5. Alert shared dependency có `notify_scope=shared_dependency` và severity phù hợp đi tới incident coordination.
6. Alert shared dependency mức warning không tự động paging tất cả đội.
7. Hai region cùng service bị lỗi được giữ phạm vi riêng nếu hành động khác nhau.
8. Alert mới có owner hợp lệ không bị route mặc định ngoài ý muốn.
9. Không có vòng lặp hoặc fan-out ngoài dự kiến khi dùng `continue`.
10. Escalation hoạt động khi owner chính không acknowledgement.

Có thể dùng `amtool check-config` để kiểm tra cấu hình Alertmanager và `amtool config routes test` để thử nhãn mẫu với route tree. Cú pháp và khả năng của công cụ phụ thuộc phiên bản; hãy dùng đúng phiên bản đang triển khai. Ngoài kiểm tra tĩnh, cần gửi alert thử tới receiver kiểm thử để xác minh webhook, lịch trực, nội dung và acknowledgement.

## 12. Checklist vận hành

- [ ] Mỗi shared component có một owner chính được công bố.
- [ ] Mỗi dịch vụ tiêu thụ có owner và SLO riêng.
- [ ] Có ma trận component owner, service owner và đội hỗ trợ.
- [ ] Labels `owner_team`, `service`, `environment` và phạm vi cần thiết được chuẩn hóa.
- [ ] Support teams không bị nhét vào một owner label nhiều giá trị.
- [ ] Alert thành phần route tới owner thành phần.
- [ ] Alert tác động người dùng route tới service owner.
- [ ] Có cơ chế correlation và incident coordination khi nhiều service cùng bị ảnh hưởng.
- [ ] Default receiver có người tiếp nhận và quy trình xử lý.
- [ ] Có acknowledgement, escalation và handoff rõ ràng.
- [ ] Kiểm thử route, continue, fallback và multi-team notification.
- [ ] Xác nhận phục hồi ở cả component lẫn dịch vụ tiêu thụ trước khi đóng incident.

## 13. Bài tập tự kiểm tra

Một message broker dùng chung do Messaging Platform sở hữu đang có consumer lag tăng. Payments, Notifications và Fulfillment đều sử dụng broker. Ban đầu chỉ consumer của Payments bị lag; 10 phút sau, Notifications cũng không gửi được thông báo. Broker vẫn nhận message mới.

**Câu hỏi 1:** Alert về broker partition health nên route tới đội nào?

**Đáp án:** Messaging Platform, vì đội này sở hữu broker và có thể xử lý partition, broker capacity hoặc cấu hình nền tảng.

**Câu hỏi 2:** Alert về giao dịch thanh toán bị xử lý trễ nên route tới đội nào?

**Đáp án:** Payments, vì đây là tác động ở dịch vụ và SLO do Payments sở hữu. Messaging Platform được mời hỗ trợ khi có bằng chứng broker là nguyên nhân.

**Câu hỏi 3:** Khi Notifications cũng bị ảnh hưởng, có nên broadcast mọi alert tới tất cả đội không?

**Đáp án:** Không. Tạo hoặc cập nhật incident liên đội, giữ từng alert theo service owner và mời đúng owner bị ảnh hưởng qua dependency map. Incident commander điều phối cập nhật chung.

**Câu hỏi 4:** Broker đã khỏe lại nhưng Payments còn backlog giao dịch thì incident đã hoàn tất chưa?

**Đáp án:** Chưa. Payments cần xác nhận backlog được xử lý, giao dịch nhất quán và SLI phục hồi. Trạng thái của thành phần dùng chung không đại diện đầy đủ cho trạng thái của mọi dịch vụ tiêu thụ.

## Ghi nhớ

Với dịch vụ dùng chung, hãy tách owner của thành phần khỏi owner của tác động ở dịch vụ tiêu thụ. Mỗi alert có một owner chính để nhận trách nhiệm đầu tiên; các đội hỗ trợ được mời theo dependency map và bằng chứng. Route theo owner, service, environment và phạm vi; dùng incident coordination cho sự cố liên đội; giữ fallback, acknowledgement, escalation và handoff rõ ràng. Chỉ đóng incident khi cả thành phần dùng chung lẫn các dịch vụ bị ảnh hưởng đã xác nhận phục hồi.
