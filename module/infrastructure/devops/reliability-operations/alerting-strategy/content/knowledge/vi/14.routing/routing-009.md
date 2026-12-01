# Kiểm thử định tuyến với tập nhãn đại diện

Một cây định tuyến có thể hợp lệ về cú pháp nhưng vẫn gửi cảnh báo tới sai đội. Ví dụ, alert production của checkout có thể rơi vào receiver mặc định vì thiếu label `team`; alert staging có thể khớp nhánh production do matcher đặt sai; hoặc một route tổng quát đứng trước route chuyên biệt khiến nhánh on-call không bao giờ được chọn. Những lỗi này thường chỉ lộ ra khi sự cố thật xảy ra, lúc người trực cần nhận thông báo đúng nơi ngay lập tức.

Trong module DEVOPS_ALERTING_STRATEGY, kiểm thử định tuyến xác nhận rằng tập labels thực tế của alert dẫn tới receiver và chính sách notification dự kiến. Thay vì chỉ đọc YAML và đoán kết quả, đội vận hành cần xây dựng các bộ nhãn đại diện cho dịch vụ, đội, môi trường, severity và phạm vi tác động; kiểm tra cả trường hợp bình thường lẫn dữ liệu thiếu, sai hoặc chồng lấn.

Bài học này trình bày cách chuẩn bị test cases, dùng `amtool` để kiểm tra cây route, xác minh hành vi của route cha/con và `continue`, kiểm tra fallback, và bổ sung thử nghiệm end-to-end để bảo đảm notification thực sự tới đúng người.

## 1. Kiểm thử route bảo vệ điều gì?

Routing là lớp chuyển alert tới receiver dựa trên labels. Một lỗi định tuyến có thể gây ra nhiều hậu quả:

- Page production bị gửi vào kênh staging nên không ai trực tiếp nhận.
- Alert thiếu owner đi vào receiver mặc định không có người theo dõi.
- Một alert khớp route tổng quát trước route chuyên biệt nên bỏ qua đội sở hữu dịch vụ.
- `continue: true` làm một alert gửi tới nhiều receiver ngoài dự kiến.
- Severity sai vocabulary khiến page bị gửi thành ticket hoặc ngược lại.
- Region hoặc environment thiếu khiến cảnh báo bị gom sai phạm vi.
- Cấu hình grouping ở route con khác với mong muốn, làm thông báo bị chia hoặc gom quá rộng.

Kiểm thử cần xác nhận không chỉ “file YAML parse được” mà còn “một alert với bộ labels cụ thể sẽ đi đâu”. Một route đúng cú pháp vẫn có thể sai nghiệp vụ nếu matcher không khớp, thứ tự route không đúng hoặc metadata đầu vào khác với giả định.

## 2. Phân biệt kiểm tra cấu hình, kiểm thử route và kiểm thử giao nhận

Có ba lớp xác minh cần thực hiện riêng:

| Lớp kiểm thử | Câu hỏi | Công cụ hoặc cách làm |
|---|---|---|
| Cấu hình | YAML và cấu trúc Alertmanager có hợp lệ không? | `amtool check-config` |
| Route matching | Bộ labels này khớp receiver/nhánh nào? | `amtool config routes test` |
| Giao nhận end-to-end | Receiver có thực sự nhận và xử lý notification không? | Alert thử nghiệm, receiver test, log và acknowledgement |

`amtool check-config` phát hiện lỗi cú pháp và một số lỗi cấu hình như receiver được tham chiếu nhưng chưa khai báo. Nó không chứng minh matcher chọn đúng receiver cho từng loại alert.

`amtool config routes test` giúp đánh giá route tree với các labels được cung cấp và cho biết receiver phù hợp theo cấu hình. Nó không gửi notification thật, không xác nhận webhook endpoint hoạt động, không kiểm tra người trực đã nhận page và không thay thế kiểm thử inhibition, silence hay retry ở receiver.

Kiểm thử end-to-end cần gửi một alert tổng hợp tới môi trường thử nghiệm hoặc receiver sandbox, sau đó xác nhận notification được nhận, định dạng đúng, đúng kênh và có thể acknowledgement. Không dùng test case production để vô tình đánh thức lịch trực thật.

## 3. Xác định tập labels thực tế trước khi viết test

Route chỉ nhìn thấy labels có trên alert khi Alertmanager nhận được. Những labels này có thể đến từ:

- Kết quả biểu thức PromQL, bao gồm các label còn lại sau `sum by`, `max by` hoặc phép tổng hợp khác.
- Trường `labels` trong alert rule.
- External labels của Prometheus khi gửi alert ra ngoài.
- Các label được thêm hoặc chuẩn hóa bởi thành phần trung gian nếu kiến trúc có sử dụng.

Vì vậy, bộ nhãn trong test cần phản ánh payload thực tế, không chỉ danh sách labels mà người viết rule nghĩ rằng sẽ có.

Ví dụ alert mẫu:

~~~yaml
labels:
  alertname: CheckoutHighErrorRatio
  service: checkout
  team: payments
  environment: production
  severity: page
  region: ap-southeast-1
~~~

Trước khi kiểm thử, hãy xác nhận:

1. `alertname` có đúng tên rule đang phát không?
2. `service`, `team` và `environment` có được gắn trên mọi alert cần định tuyến không?
3. `region` còn tồn tại sau phép tổng hợp PromQL không?
4. Giá trị severity có nằm trong vocabulary được route sử dụng không?
5. External labels có bổ sung hoặc xung đột với labels từ rule không?
6. Label key và value có đúng chữ hoa/thường, dấu gạch và quy ước không?

Không dùng annotation như summary hoặc description để test route. Alertmanager route matchers làm việc với labels; nội dung annotation không tham gia lựa chọn route.

## 4. Xây dựng cây route làm ví dụ kiểm thử

Giả sử hệ thống có ba chính sách:

- Production page của checkout đi tới `checkout-oncall`.
- Page của các service khác thuộc Payments đi tới `payments-oncall`.
- Warning của Payments đi tới `payments-ticket`.
- Alert staging đi tới `staging-chat`.
- Alert không khớp nhánh cụ thể được nhận bởi fallback hoặc receiver production mặc định theo cây.

Một cấu hình minh họa:

~~~yaml
route:
  receiver: routing-fallback
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

  routes:
    - matchers:
        - 'environment="production"'
      receiver: production-default
      routes:
        - matchers:
            - 'service="checkout"'
            - 'severity="page"'
          receiver: checkout-oncall
          group_by: ["alertname", "service", "region"]
          group_wait: 10s

        - matchers:
            - 'team="payments"'
            - 'severity="page"'
          receiver: payments-oncall
          group_by: ["alertname", "service", "region"]

        - matchers:
            - 'team="payments"'
            - 'severity="warning"'
          receiver: payments-ticket

    - matchers:
        - 'environment="staging"'
      receiver: staging-chat
      group_wait: 2m

    - matchers:
        - 'environment="development"'
      receiver: dev-notifications
~~~

Ví dụ giả định các receiver trên đã được khai báo trong phần `receivers`. Root route có fallback cho alert không khớp các nhánh con. Nhánh production có receiver riêng; nếu không có route con nào khớp, alert vẫn có thể dùng receiver của route production là `production-default`.

Thứ tự route con trong nhánh production có ý nghĩa. Alert checkout/page khớp route chuyên biệt đầu tiên và dừng xét các route anh em tiếp theo vì không đặt `continue: true`. Alert service khác thuộc Payments/page có thể khớp nhánh thứ hai.

Cấu hình này là dữ liệu thử nghiệm minh họa, không phải chính sách mặc định cho mọi tổ chức. Hãy thay receiver và vocabulary theo ownership thực tế.

## 5. Tạo ma trận test case trước khi chạy công cụ

Một ma trận tốt bao gồm trường hợp dương, âm, biên và chồng lấn. Không chỉ kiểm thử alert phổ biến nhất; cần thử cả những bộ labels có thể xuất hiện do instrumentation lỗi hoặc service mới.

| ID | Bộ labels chính | Receiver mong đợi | Mục đích |
|---|---|---|---|
| R01 | production, checkout, payments, page | checkout-oncall | Route chuyên biệt cho checkout |
| R02 | production, orders, payments, page | payments-oncall | Route chung theo team |
| R03 | production, checkout, payments, warning | payments-ticket | Warning không đi vào page receiver |
| R04 | staging, checkout, payments, page | staging-chat | Tách staging khỏi lịch trực production |
| R05 | development, identity, identity, warning | dev-notifications | Định tuyến development |
| R06 | production, catalog, catalog-team, page | production-default hoặc route owner tương ứng | Fallback trong nhánh production |
| R07 | production, checkout, thiếu team, page | checkout-oncall theo service route trong ví dụ | Kiểm tra route chuyên biệt không phụ thuộc team |
| R08 | thiếu environment, checkout, payments, page | routing-fallback | Metadata môi trường không đầy đủ |
| R09 | production, service mới, team thiếu, page | production-default | Không tự suy đoán owner |
| R10 | production, orders, payments, severity sai | production-default | Vocabulary không hợp lệ phải có fallback |

Tên service, team và receiver là ví dụ. Với mỗi test case, ghi đầy đủ labels thực tế; cột “Bộ labels chính” chỉ tóm tắt các chiều quyết định route.

Nên lưu test matrix cùng cấu hình hoặc trong repository quản lý Alertmanager để mỗi lần sửa route có thể chạy lại. Test case phải được cập nhật khi thêm service, đổi owner, thêm môi trường hoặc thay severity vocabulary.

## 6. Kiểm tra cấu hình trước khi kiểm thử route

Chạy công cụ tương ứng với phiên bản Alertmanager đang triển khai:

~~~bash
amtool check-config alertmanager.yml
~~~

Lệnh này kiểm tra cấu hình. Nếu có lỗi, xử lý trước khi chạy route tests. Những lỗi thường gặp gồm:

- YAML sai indentation hoặc sai kiểu dữ liệu.
- Route tham chiếu receiver không tồn tại.
- Matcher viết sai cú pháp.
- Route con khai báo cấu trúc không hợp lệ.
- Template hoặc integration config không được parse.

Sau đó có thể xem cây route đã được nạp:

~~~bash
amtool config routes show --config.file=alertmanager.yml
~~~

Lệnh hiển thị cấu trúc route đã phân tích, hữu ích để review route cha/con và thứ tự. Đối chiếu cây hiển thị với thiết kế mong muốn, đặc biệt khi cấu hình được sinh từ template hoặc được ghép từ nhiều file.

Các flags và đầu ra có thể khác giữa phiên bản amtool. Dùng phiên bản amtool tương thích với Alertmanager đang chạy và kiểm tra trợ giúp của binary khi cần. Không coi việc `check-config` thành công là bằng chứng route đã đúng.

## 7. Chạy route test với bộ labels đại diện

Dùng `amtool config routes test` để kiểm tra receiver được chọn cho một bộ labels. Ví dụ:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=CheckoutHighErrorRatio service=checkout team=payments environment=production severity=page region=ap-southeast-1
~~~

Với bộ labels này, route chuyên biệt checkout/page trong ví dụ sẽ chọn receiver `checkout-oncall`.

Thử một service khác nhưng cùng team:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=OrdersHighErrorRatio service=orders team=payments environment=production severity=page region=ap-southeast-1
~~~

Kết quả mong đợi là `payments-oncall`.

Thử warning:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=OrdersQueueAgeHigh service=orders team=payments environment=production severity=warning region=ap-southeast-1
~~~

Kết quả mong đợi là `payments-ticket`.

Thử staging:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=CheckoutHighErrorRatio service=checkout team=payments environment=staging severity=page region=ap-southeast-1
~~~

Kết quả mong đợi là `staging-chat`, không phải receiver on-call production.

Các lệnh trên minh họa cách truyền labels dưới dạng `key=value`. Đối chiếu kết quả thực tế với ma trận test và cấu hình đang chạy. Nếu kết quả khác mong đợi, kiểm tra thứ tự route, matcher của route cha, label bị thiếu và thuộc tính `continue`.

## 8. Kiểm thử route cha và route con

Một route con chỉ được xét khi alert đã khớp route cha. Vì vậy, một route con có matcher đúng nhưng nằm dưới nhánh parent không khớp sẽ không bao giờ được chọn.

Ví dụ route checkout nằm dưới parent:

~~~yaml
routes:
  - matchers:
      - 'environment="production"'
    receiver: production-default
    routes:
      - matchers:
          - 'service="checkout"'
          - 'severity="page"'
        receiver: checkout-oncall
~~~

Bộ labels `environment="staging"`, `service="checkout"`, `severity="page"` không vào nhánh production. Nó phải được xử lý bởi route staging hoặc fallback phù hợp ở cấp khác.

Khi test route lồng nhau, hãy kiểm tra ít nhất:

- Parent khớp, child khớp.
- Parent khớp, không child nào khớp.
- Parent không khớp dù child matcher có vẻ khớp.
- Hai child cùng khớp.
- Child cụ thể đứng trước child tổng quát.
- Một child có `continue: true`.

Nếu alert không khớp child nào, receiver của parent có thể được dùng. Đây là lý do cần xác định rõ receiver ở mỗi cấp và không giả định mọi alert production đều phải khớp một route con cụ thể.

## 9. Kiểm thử thứ tự route và continue

Theo mặc định, Alertmanager dừng xét các route anh em sau khi tìm được một route khớp. Nếu route đặt `continue: true`, hệ thống tiếp tục xét các route anh em tiếp theo ở cùng cấp. Điều này có thể làm một alert được gửi tới nhiều receiver.

Ví dụ:

~~~yaml
routes:
  - matchers:
      - 'environment="production"'
      - 'severity="page"'
    receiver: service-oncall
    continue: true

  - matchers:
      - 'environment="production"'
      - 'severity="page"'
    receiver: incident-coordination
~~~

Một alert production/page khớp cả hai route. Nếu bỏ `continue: true` ở route đầu, route thứ hai không được xét sau khi route đầu đã khớp.

Test case cần xác định rõ có mong đợi một receiver hay nhiều receiver. Nếu có nhiều receiver, xác nhận đó là chủ đích và hệ thống nhận không tạo incident trùng. Nếu chỉ muốn một đội nhận, route chuyên biệt phải được đặt trước route tổng quát và không bật continue ngoài ý muốn.

Đừng nhầm `continue` với failover. Nó điều khiển việc xét route anh em, không có nghĩa Alertmanager sẽ thử receiver khác khi webhook hoặc integration đầu tiên bị lỗi.

## 10. Kiểm thử label thiếu, rỗng và giá trị không hợp lệ

Dữ liệu thiếu là một phần quan trọng của test matrix. Trong Alertmanager, matcher được đánh giá trên labels của alert; label không tồn tại được xử lý như giá trị rỗng khi so khớp. Do đó, một matcher kiểm tra giá trị rỗng có thể khớp cả label bị thiếu.

Ví dụ:

~~~yaml
- matchers:
    - 'team=""'
  receiver: metadata-error
~~~

Nhánh này có thể bắt alert không có team hoặc có team rỗng. Ngược lại, matcher:

~~~yaml
- matchers:
    - 'team=~".+"'
  receiver: owned-service
~~~

yêu cầu team có ít nhất một ký tự. Regex matcher trong Alertmanager được neo theo toàn bộ chuỗi; `.+` không khớp giá trị rỗng.

Hãy thử các trường hợp:

- Không có `team`.
- Có `team=""`.
- Có team hợp lệ.
- Có team sai chính tả, ví dụ `paymnets`.
- Không có `environment`.
- Region rỗng hoặc dùng mã vùng không nằm trong vocabulary.
- Severity không thuộc page/warning/info.

Mục tiêu là alert không bị gửi nhầm tới một đội chỉ vì thiếu metadata. Fallback cần nhận những alert không khớp và có người rà soát. Có thể có route riêng cho metadata-error, nhưng cần xác minh matcher với dữ liệu thật.

## 11. Kiểm thử regex, negative matcher và giá trị chính xác

Matcher có thể dùng so sánh chính xác hoặc regex. Cần kiểm tra cả trường hợp mong đợi khớp và trường hợp gần giống nhưng không được khớp.

Ví dụ:

~~~yaml
- matchers:
    - 'service=~"checkout|orders"'
    - 'environment="production"'
  receiver: commerce-oncall
~~~

Matcher này chỉ nhận service có giá trị checkout hoặc orders trong production. Nó không nên khớp `checkout-worker` nếu regex không bao gồm giá trị đó. Regex được neo toàn chuỗi nên không cần giả định rằng chuỗi con là đủ.

Với negative matcher như `!=` hoặc `!~`, hãy kiểm tra cả label thiếu và label có giá trị. Một điều kiện phủ định có thể khớp nhiều alert hơn dự kiến khi giá trị không tồn tại. Đừng dùng negative matcher làm ranh giới duy nhất để bảo vệ production/non-production nếu không có test cho label thiếu.

Giá trị label thường phân biệt chữ hoa/thường. `environment="Production"` không giống `environment="production"`. Chuẩn hóa ở nguồn phát alert và test các giá trị thực tế để tránh sai lệch.

## 12. Kiểm thử fallback và alert không có owner

Fallback là receiver ở root hoặc route cha được dùng khi không có route con nào khớp. Đây là lưới an toàn cho service mới, label thiếu hoặc vocabulary không hợp lệ.

Test fallback bằng các bộ labels như:

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=UnknownServiceAlert service=unknown environment=production severity=page
~~~

~~~bash
amtool config routes test --config.file=alertmanager.yml alertname=MissingEnvironment service=checkout team=payments severity=page
~~~

Kết quả mong đợi phụ thuộc cây route. Với ví dụ ở bài này, alert đầu tiên có thể đi tới `production-default` nếu đã khớp parent production nhưng không khớp child; alert thứ hai không khớp parent production hoặc staging nên đi tới `routing-fallback`.

Không phải mọi alert không khớp route con đều phải đi root fallback. Receiver của route cha có thể là fallback riêng cho môi trường hoặc nhóm dịch vụ. Khi thiết kế test, ghi receiver mong đợi theo đúng cây route, không dùng một giả định fallback chung cho mọi cấp.

Theo dõi số alert vào fallback trong vận hành. Nếu tăng đột biến sau deploy, có thể một label bị đổi tên, team mới chưa được thêm hoặc severity vocabulary đã thay đổi.

## 13. Kiểm thử route theo nhiều chiều cùng lúc

Một route thường kết hợp nhiều matcher. Mỗi matcher trong cùng route phải đúng để route khớp. Test từng chiều riêng lẻ có thể bỏ sót xung đột giữa các điều kiện.

Ví dụ route:

~~~yaml
- matchers:
    - 'environment="production"'
    - 'team="payments"'
    - 'severity="page"'
    - 'region=~"ap-southeast-.*"'
  receiver: payments-asia-oncall
~~~

Các test nên bao gồm:

| Test | Environment | Team | Severity | Region | Kết quả kỳ vọng |
|---|---|---|---|---|---|
| A | production | payments | page | ap-southeast-1 | payments-asia-oncall |
| B | staging | payments | page | ap-southeast-1 | Không khớp route production |
| C | production | identity | page | ap-southeast-1 | Không khớp team |
| D | production | payments | warning | ap-southeast-1 | Không khớp severity |
| E | production | payments | page | eu-west-1 | Không khớp regex region |
| F | production | payments | page | thiếu region | Không khớp regex yêu cầu region |

Kiểm thử kết hợp giúp phát hiện route quá rộng hoặc quá hẹp. Nếu một alert cần được định tuyến theo service trước team, hãy thêm test cho trường hợp service-specific và team-general cùng khớp để xác minh route order.

## 14. Kiểm thử receiver và notification ngoài route matching

Route test chỉ cho biết receiver được chọn theo cấu hình. Nó không xác nhận receiver có hoạt động. Một bài kiểm thử end-to-end nên sử dụng môi trường hoặc endpoint thử nghiệm:

1. Dùng alert tổng hợp có labels đại diện và thời gian hiệu lực ngắn.
2. Gửi alert tới Alertmanager thử nghiệm hoặc một instance staging.
3. Xác nhận alert xuất hiện với labels dự kiến.
4. Kiểm tra route đã chọn đúng receiver.
5. Xác nhận receiver nhận notification.
6. Kiểm tra tiêu đề, nội dung, service, environment, severity và runbook link.
7. Xác nhận acknowledgement hoặc ticket được tạo đúng nơi.
8. Gửi trạng thái resolved hoặc kết thúc alert thử nghiệm.
9. Xác nhận receiver nhận cập nhật resolved theo cấu hình.
10. Dọn test data theo quy trình môi trường thử nghiệm.

Không gửi test alert tới receiver on-call production nếu chưa có kế hoạch và sự chấp thuận của người chịu trách nhiệm. Một alert test có severity page vẫn có thể đánh thức người trực nếu route trỏ tới lịch production.

Nếu receiver là webhook, kiểm tra status code, retry, timeout và log của hệ thống nhận. Nếu receiver là chat hoặc ticket integration, xác nhận notification hiển thị đúng trong kênh và không tạo bản ghi trùng. Routing đúng không đồng nghĩa giao nhận thành công.

## 15. Kiểm thử grouping và thời gian sau khi route đúng

Sau khi xác nhận receiver, kiểm tra chính sách grouping mà route áp dụng:

- Alert cùng alertname/service/region có vào cùng group như mong đợi không?
- Alert khác region có được tách khi region nằm trong group_by không?
- Route con có ghi đè group_by của route cha không?
- group_wait có cho đủ thời gian gom các alert đến gần nhau không?
- group_interval có gửi cập nhật khi thành viên group thay đổi không?
- repeat_interval có nhắc lại theo chính sách không?

Các tham số này không quyết định receiver nhưng có ảnh hưởng đến notification mà người nhận thấy. Một route đúng receiver nhưng group_by sai vẫn có thể làm thông báo thiếu vùng hoặc tạo quá nhiều thông báo.

Kiểm tra cả alert firing và resolved. Nếu receiver được cấu hình không gửi resolved, người nhận có thể không thấy cập nhật kết thúc. Điều đó phải là quyết định chính sách rõ ràng, không phải hệ quả ngoài ý muốn của template hoặc receiver config.

## 16. Tổ chức test matrix trong CI

Để tránh route regressions, hãy lưu test matrix cùng repository cấu hình. Mỗi thay đổi cây route cần chạy:

1. Parse và validate cấu hình bằng phiên bản amtool tương thích.
2. Hiển thị route tree để review cấu trúc cha/con và thứ tự.
3. Chạy từng bộ labels đại diện bằng `amtool config routes test`.
4. So sánh receiver thực tế với receiver mong đợi.
5. Chạy test receiver sandbox khi thay đổi integration hoặc template.
6. Lưu log test và phiên bản Alertmanager/amtool đã dùng.

Có thể tổ chức test case dưới dạng danh sách trong tài liệu hoặc script của pipeline. Nếu dùng script, mỗi case cần chứa labels đầu vào và receiver mong đợi; script phải kiểm tra exit code và kết quả thực tế, không chỉ in lệnh ra màn hình.

Không nên viết test chỉ kiểm tra một bộ labels của service lớn nhất. Cần có ít nhất một case cho mỗi nhánh route quan trọng, mỗi môi trường, mỗi severity, fallback và các route có `continue`.

Khi service hoặc team mới được thêm, test case tương ứng phải được bổ sung cùng thay đổi ownership. Điều này biến routing thành một hợp đồng có thể kiểm tra thay vì một cấu hình chỉ được review bằng mắt.

## 17. Điều tra khi kết quả test khác mong đợi

Nếu receiver được chọn không đúng, kiểm tra theo thứ tự:

1. **Labels đầu vào:** test có dùng đúng labels mà Alertmanager thực sự nhận không?
2. **Parent route:** alert có khớp tất cả matcher của route cha không?
3. **Matcher:** key/value, regex, negative matcher và giá trị rỗng có đúng không?
4. **Thứ tự route:** có route anh em tổng quát đứng trước route chuyên biệt không?
5. **continue:** route trước có dừng việc xét sibling hay cho phép tiếp tục?
6. **Receiver kế thừa:** route hiện tại có receiver riêng hay dùng receiver từ cha?
7. **External labels:** có label được thêm hoặc thay đổi trước khi Alertmanager nhận không?
8. **Phiên bản công cụ:** amtool test có tương thích với phiên bản Alertmanager và cú pháp cấu hình không?

Nếu route test đúng nhưng notification không tới, chuyển sang kiểm tra receiver, network, credentials, retry, log và trạng thái của hệ thống nhận. Đừng sửa matcher khi vấn đề thực tế là webhook endpoint lỗi.

Nếu test case trước đây pass nhưng sau deploy fail, so sánh route tree và labels trước/sau. Thay đổi label schema, service ownership hoặc severity vocabulary có thể làm nhiều route cùng lúc không còn khớp.

## 18. Checklist kiểm thử định tuyến trước khi triển khai

**Dữ liệu đầu vào**

- Labels trong test phản ánh payload thực tế gửi tới Alertmanager?
- Có kiểm tra label từ PromQL, alert rule và external labels?
- Có test cả label thiếu, rỗng, sai chính tả và giá trị mới?
- Annotation có bị nhầm là label dùng để route không?

**Cấu trúc cây**

- Root route có receiver mặc định?
- Parent và child matcher được kiểm tra?
- Route chuyên biệt được đặt trước route tổng quát?
- continue được kiểm tra với alert khớp nhiều sibling?
- Receiver kế thừa và fallback đúng theo từng cấp?

**Phạm vi chính sách**

- Production, staging và development được tách đúng?
- Service, team và severity đi tới đúng receiver?
- Region và cluster được giữ khi cần xử lý độc lập?
- Grouping và thời gian notification phù hợp với từng route?

**Giao nhận**

- Receiver test nhận notification?
- Nội dung hiển thị đúng và có runbook/dashboard?
- Acknowledgement hoặc ticket được ghi nhận?
- Firing/resolved được xử lý đúng?
- Test không đánh thức lịch trực production ngoài kế hoạch?

**Duy trì**

- Test matrix được lưu cùng cấu hình?
- CI dùng amtool tương thích?
- Có người sở hữu mỗi route và receiver?
- Có theo dõi fallback và notification failures?
- Có rollback nếu route mới gửi sai nơi?

Kiểm thử định tuyến với tập nhãn đại diện giúp phát hiện sai lệch trước khi sự cố thật xảy ra. Khi labels đầu vào phản ánh đúng alert thực tế, ma trận bao phủ cả đường đi dự kiến lẫn trường hợp biên, và route test được bổ sung bằng kiểm thử giao nhận, đội vận hành có thể tin cậy hơn rằng cảnh báo sẽ đến đúng đội, đúng môi trường và đúng mức phản ứng.
