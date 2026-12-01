# Kiểm soát thứ tự quy tắc và điều kiện khớp chồng lấn

Một alert có thể thỏa mãn nhiều điều kiện định tuyến cùng lúc. Ví dụ, alert của dịch vụ thanh toán có thể đồng thời khớp route theo team="payments", route theo severity="page" và route chung cho mọi alert production. Nếu không kiểm soát thứ tự các route và cách xử lý khi nhiều matcher cùng đúng, thông báo có thể đi nhầm receiver, bỏ qua đội sở hữu hoặc được gửi lặp đến nhiều kênh.

Trong **DEVOPS_ALERTING_STRATEGY**, định tuyến cần đưa cảnh báo dựa trên sức khỏe dịch vụ, SLO và tác động người dùng đến đúng đội trực. Bài này giải thích cách Alertmanager duyệt route tree, cách các matcher kết hợp, thứ tự của các route cùng cấp, hành vi continue, kế thừa cấu hình và cách xây dựng fallback an toàn. Trọng tâm là phát hiện và xử lý các điều kiện khớp chồng lấn trước khi triển khai.

## 1. Phân biệt thứ tự alert rule và thứ tự routing

Có hai loại quy tắc thường bị nhầm lẫn:

- **Prometheus alerting rule:** đánh giá biểu thức PromQL và tạo alert instance khi điều kiện đúng.
- **Alertmanager route:** nhận alert đã được gửi tới Alertmanager, kiểm tra nhãn và chọn receiver, grouping policy cùng các hành vi thông báo.

Thứ tự các route trong Alertmanager quyết định nhánh định tuyến nào được xét trước khi có nhiều route cùng khớp. Thứ tự đó không thay đổi phép tính PromQL hoặc mức độ ưu tiên của alert rule trong Prometheus.

Ví dụ, hai alert rule HighErrorRate và HighLatency có thể cùng firing. Alertmanager nhận cả hai rồi áp dụng route tree cho từng alert. Nếu cả hai có team="payments" và severity="page", chúng có thể cùng đi vào route của đội payments và được gom nhóm tùy theo group_by.

Không nên cố giải quyết xung đột receiver bằng cách đổi thứ tự khai báo alert rule. Cần sửa route tree, matcher hoặc nhãn của alert.

## 2. Cấu trúc route tree

Alertmanager sử dụng cây route. Route gốc nhận tất cả alert và phải có receiver mặc định. Các route con có thể bổ sung điều kiện để chia alert đến receiver cụ thể hơn.

Một route có thể chứa:

- receiver: đích gửi thông báo.
- matchers: tập điều kiện nhãn cần khớp.
- routes: các route con.
- continue: có tiếp tục xét các route cùng cấp sau khi route này khớp hay không.
- group_by, group_wait, group_interval, repeat_interval: chính sách nhóm và thời gian gửi; route con có thể kế thừa hoặc ghi đè cấu hình cha.
- active_time_intervals và mute_time_intervals: giới hạn thời gian route hoạt động hoặc bị tạm ngừng gửi thông báo.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A[Root route] --> B{Child route 1 matches?}
    B -- Yes --> C[Evaluate route 1 and its children]
    C --> D{continue enabled?}
    D -- No --> Z[Stop sibling search]
    D -- Yes --> E[Check next sibling route]
    B -- No --> E
    E --> F{Next route matches?}
    F -- Yes --> G[Evaluate matched route]
    F -- No --> H[Continue to next sibling]
    G --> I[Receiver and grouping policy]
    H --> J[No further match]
~~~

Route gốc là phạm vi mặc định. Một alert phải khớp route cha mới có thể đi vào các route con của nó. Các điều kiện của route cha và route con cùng có hiệu lực; route con làm phạm vi khớp hẹp hơn.

## 3. Thứ tự các route cùng cấp quyết định kết quả

Alertmanager duyệt các route con theo thứ tự khai báo. Khi một route con khớp, hành vi mặc định là không xét tiếp các route cùng cấp sau nó. Nếu route khớp đặt continue: true, Alertmanager tiếp tục xét các route cùng cấp tiếp theo.

Do đó, route cụ thể nên được đặt trước route tổng quát khi route tổng quát có thể khớp cùng alert.

Ví dụ có hai route:

~~~yaml
routes:
  - receiver: all-production
    matchers:
      - environment="production"

  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"
~~~

Một alert có environment="production", team="payments" và severity="page" khớp route đầu tiên. Vì continue mặc định là false, route payments-oncall phía sau không được xét. Alert sẽ đến all-production, dù route payments có vẻ cụ thể hơn.

Cách sắp xếp phù hợp hơn:

~~~yaml
routes:
  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"

  - receiver: all-production
    matchers:
      - environment="production"
~~~

Bây giờ alert payments khớp route chuyên biệt trước và dừng tại đó. Alert production khác không khớp route payments sẽ tiếp tục được xét và có thể đi đến all-production.

Thứ tự không tự hiểu route nào “cụ thể hơn”. Alertmanager chỉ áp dụng thứ tự cấu hình và hành vi continue. Người thiết kế phải sắp xếp các route có khả năng chồng lấn theo ý định vận hành.

## 4. Các matcher trong một route kết hợp bằng AND

Trong một route, tất cả matcher được khai báo phải đúng để route khớp. Có thể hiểu đây là phép AND giữa các điều kiện.

Ví dụ:

~~~yaml
- receiver: payments-production-page
  matchers:
    - team="payments"
    - environment="production"
    - severity="page"
~~~

Alert chỉ khớp route khi đồng thời có:

- team bằng payments.
- environment bằng production.
- severity bằng page.

Nếu thiếu hoặc khác một điều kiện, route không khớp. Muốn biểu diễn các lựa chọn thay thế, có thể dùng regex trong một matcher hoặc tạo các route riêng theo mục tiêu routing.

Các toán tử matcher thường dùng:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| = | Nhãn bằng chính xác giá trị | severity="page" |
| != | Nhãn khác giá trị | environment!="staging" |
| =~ | Giá trị nhãn khớp regex | severity=~"page|ticket" |
| !~ | Giá trị nhãn không khớp regex | team!~"legacy|unknown" |

Regex matcher của Alertmanager được neo toàn bộ chuỗi, tương đương kiểm tra khớp từ đầu đến cuối. Ví dụ team=~"pay|catalog" khớp giá trị pay hoặc catalog, không phải một chuỗi tùy ý có chứa các từ đó. Có thể viết regex rõ ràng với ^(pay|catalog)$ để người đọc dễ nhận ra ý định.

## 5. Nhãn thiếu và giá trị rỗng có thể làm matcher khớp ngoài dự kiến

Trong Alertmanager, matcher đánh giá nhãn không tồn tại như một giá trị rỗng. Vì vậy, điều kiện team="" có thể khớp alert không có nhãn team hoặc có nhãn team rỗng.

Tương tự, matcher phủ định như team!="payments" hoặc team!~"payments" có thể khớp alert không có nhãn team, vì giá trị được xem là rỗng và rỗng không bằng payments.

Ví dụ:

~~~yaml
- receiver: non-payments
  matchers:
    - team!="payments"
~~~

Route này không chỉ bắt các team khác payments; nó cũng có thể bắt alert thiếu nhãn team. Nếu ý định là chỉ nhận các alert có team khác payments, cần bảo đảm nhãn team tồn tại và không rỗng, ví dụ:

~~~yaml
- receiver: non-payments
  matchers:
    - team=~".+"
    - team!="payments"
~~~

Một route riêng cho metadata thiếu có thể đặt trước:

~~~yaml
- receiver: metadata-triage
  matchers:
    - team=""
~~~

Như vậy alert thiếu team được đưa vào nơi xử lý metadata, thay vì vô tình bị coi là alert của một nhóm team khác.

## 6. Nhận diện điều kiện khớp chồng lấn

Hai route chồng lấn khi tồn tại ít nhất một tập nhãn có thể làm cả hai route cùng khớp. Chồng lấn không phải lúc nào cũng sai; vấn đề nằm ở hành vi sau khi nhiều route cùng đúng.

Ví dụ:

| Route | Matcher | Có thể chồng lấn với |
|---|---|---|
| Payments page | team="payments", severity="page" | Production, all-page |
| Production | environment="production" | Payments page, all-page |
| All page | severity="page" | Payments page, Production |
| Metadata missing | team="" | Route dùng matcher phủ định team |
| Non-staging | environment!="staging" | Hầu hết alert thiếu environment hoặc thuộc production |

Một alert có thể thỏa đồng thời ba route: payments page, production và all-page. Nếu tất cả route đều có continue: false, chỉ route đầu tiên khớp được xử lý. Nếu route đầu tiên có continue: true, các route cùng cấp phía sau tiếp tục được xét.

Nên tạo bảng kiểm tra overlap trước khi triển khai. Với mỗi route, liệt kê một số label set đại diện và xác định route nào phải thắng, route nào chỉ được áp dụng bổ sung và route nào là fallback.

## 7. Sắp xếp route cụ thể trước route tổng quát

Một thứ tự thường dễ kiểm soát là:

1. Route xử lý metadata thiếu hoặc không hợp lệ.
2. Route chuyên biệt theo team/service và severity.
3. Route theo môi trường hoặc vùng nếu chúng có receiver riêng.
4. Route chung theo severity.
5. Receiver gốc làm fallback cuối cùng.

Ví dụ:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: metadata-triage
      matchers:
        - team=""
      continue: false

    - receiver: metadata-triage
      matchers:
        - severity=""

    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"

    - receiver: payments-ticket
      matchers:
        - team="payments"
        - severity="ticket"

    - receiver: catalog-oncall
      matchers:
        - team="catalog"
        - severity="page"

    - receiver: policy-validation
      matchers:
        - severity!~"^(page|ticket|info)$"

    - receiver: general-page
      matchers:
        - severity="page"

    - receiver: general-ticket
      matchers:
        - severity="ticket"
~~~

Trong ví dụ, alert thiếu team đi vào metadata-triage trước và không tiếp tục sang route khác. Alert payments page đi vào payments-oncall. Alert page của team chưa có route riêng đi vào general-page. Alert có severity không thuộc tập đã quy ước đi vào policy-validation; matcher phủ định cũng khớp severity thiếu, nhưng route metadata có thể được đặt trước nếu cần xử lý riêng trường hợp đó.

Các receiver trong ví dụ chỉ là tên minh họa; phải được khai báo trong phần receivers của cấu hình thực tế. Route gốc central-triage vẫn là fallback nếu không route con nào khớp.

## 8. Khi nào dùng continue: true

Mặc định, một route khớp sẽ kết thúc việc xét các route cùng cấp tiếp theo. continue: true cho phép Alertmanager tiếp tục xét các sibling routes sau route vừa khớp. Đây là cách tạo fan-out có chủ đích khi một alert cần đến nhiều receiver.

Ví dụ, mọi alert production cần được gửi thêm vào kênh audit, đồng thời vẫn phải đến đội sở hữu:

~~~yaml
route:
  receiver: central-triage
  routes:
    - receiver: production-audit
      matchers:
        - environment="production"
      continue: true

    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"
~~~

Alert payments production page sẽ khớp production-audit, rồi tiếp tục xét route payments và đến payments-oncall. Alert payments staging page không khớp route audit nhưng vẫn có thể khớp route payments.

Chỉ bật continue: true khi có mục tiêu gửi nhiều nơi rõ ràng, chẳng hạn audit, security oversight hoặc một kênh incident coordination. Nếu dùng không chủ đích, một alert có thể tạo nhiều notification group hoặc gửi nhiều thông báo tới cùng một người.

Không dùng continue: true như cách sửa thứ tự route sai. Nếu chỉ cần một receiver cuối cùng, hãy sắp xếp route cụ thể trước route tổng quát và giữ hành vi dừng mặc định.

## 9. Route cha, route con và kế thừa cấu hình

Các route con chỉ được xét khi alert đã khớp route cha. Điều kiện của route cha và route con cùng phải đúng. Các thuộc tính không khai báo ở route con thường được kế thừa từ route cha, bao gồm receiver và các tham số grouping/thời gian gửi.

Ví dụ:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="production"
      receiver: production-triage
      routes:
        - matchers:
            - team="payments"
            - severity="page"
          receiver: payments-oncall
        - matchers:
            - team="catalog"
            - severity="page"
          receiver: catalog-oncall
~~~

Alert phải có environment="production" mới đi vào nhánh production. Trong nhánh này, alert payments page đến payments-oncall; alert production khác có thể đến receiver cha production-triage nếu không có route con phù hợp. Alert staging không đi vào nhánh production và dùng route gốc hoặc nhánh staging khác nếu được khai báo.

Khi route con không khai báo group_by hoặc thời gian gửi, nó dùng giá trị kế thừa. Nếu route con cần grouping riêng, hãy khai báo rõ. Cần đọc cấu hình theo cây thay vì chỉ nhìn một route riêng lẻ, vì receiver và chính sách thực tế phụ thuộc cả các cấp cha.

## 10. Tránh matcher rộng bắt mất route chuyên biệt

Một matcher rộng như severity=~".+" hoặc environment="production" có thể khớp phần lớn alert. Nếu đặt trước route chuyên biệt và không bật continue, nó sẽ bắt các alert trước khi route cụ thể được xét.

Ví dụ dễ gây lỗi:

~~~yaml
routes:
  - receiver: production-general
    matchers:
      - environment="production"

  - receiver: database-oncall
    matchers:
      - service="database"
      - severity="page"
~~~

Alert database production page sẽ đi vào production-general, không đến database-oncall.

Cách sửa có thể là đặt database route trước:

~~~yaml
routes:
  - receiver: database-oncall
    matchers:
      - service="database"
      - environment="production"
      - severity="page"

  - receiver: production-general
    matchers:
      - environment="production"
~~~

Hoặc dùng continue: true cho route tổng quát nếu thực sự cần gửi cả thông báo tổng quát lẫn chuyên biệt. Hãy chọn một chính sách rõ ràng thay vì để thứ tự ngẫu nhiên quyết định receiver.

## 11. Kiểm soát route theo severity và owner

Một cây route thường kết hợp nhiều chiều như team, service, severity, environment và region. Mỗi chiều cần có mục đích:

- team: xác định owner.
- severity: xác định mức phản hồi.
- environment: tách production khỏi staging/test.
- region hoặc cluster: phân biệt phạm vi hạ tầng nếu cần hành động riêng.
- service: phân biệt dịch vụ khi một team sở hữu nhiều hệ thống.

Ví dụ, route theo owner và severity:

~~~yaml
routes:
  - receiver: payments-page
    matchers:
      - team="payments"
      - severity="page"

  - receiver: payments-ticket
    matchers:
      - team="payments"
      - severity="ticket"

  - receiver: platform-page
    matchers:
      - severity="page"

  - receiver: platform-ticket
    matchers:
      - severity="ticket"
~~~

Hai route đầu chuyên biệt cho payments. Hai route sau là fallback theo severity cho các team khác. Nếu đặt platform-page trước payments-page, alert payments page sẽ bị route tổng quát bắt trước. Vì vậy thứ tự là một phần của chính sách routing, cần được review như code.

## 12. Fallback cho nhãn thiếu và giá trị không được hỗ trợ

Không phải mọi alert đều có đủ nhãn. Có thể do metric thiếu metadata, rule cũ chưa cập nhật hoặc một dịch vụ mới chưa được đăng ký. Cần thiết kế fallback rõ ràng để alert không bị gửi nhầm hoặc biến mất trong một route không được theo dõi.

Một chính sách fallback có thể gồm:

| Tình huống | Route gợi ý | Hành động |
|---|---|---|
| Thiếu team | metadata-triage | Xác minh owner từ catalog và sửa nguồn metadata |
| Thiếu severity | metadata-triage hoặc policy-validation | Không tự coi là mức thấp |
| team không có receiver chuyên biệt | Route fallback theo severity | Gửi đến triage chung có người trực |
| Severity không thuộc danh mục | policy-validation | Điều tra rule hoặc chuẩn hóa label |
| Không khớp route con nào | Receiver của route cha/gốc | Giữ đường nhận mặc định hoạt động |

Alertmanager route không tự kiểm tra service catalog. Việc xác minh team tồn tại, receiver được khai báo và metadata còn hiệu lực cần được thực hiện trong pipeline cấu hình hoặc dispatcher. Route fallback chỉ bảo đảm alert vẫn có một nơi tiếp nhận khi không khớp nhánh chuyên biệt.

## 13. Grouping và routing không phải cùng một việc

Một alert chỉ có một đường định tuyến theo route match, trừ khi cấu hình continue tạo fan-out qua nhiều route cùng cấp. Grouping sau đó quyết định alert nào được gom vào cùng notification group. Hai khái niệm có liên hệ nhưng không thay thế nhau.

| Cơ chế | Câu hỏi |
|---|---|
| Matcher và route order | Alert đi đến receiver nào? |
| continue | Sau khi route này khớp, có xét tiếp sibling routes không? |
| group_by | Alert nào được gom vào cùng notification group? |
| group_wait | Chờ bao lâu trước thông báo đầu tiên? |
| Deduplication | Có cần gửi lại cùng thông báo/trạng thái không? |
| Inhibition | Alert thứ cấp có bị chặn thông báo bởi alert nguồn không? |

Nếu hai team khác nhau cần nhận cùng alert, hãy dùng route fan-out có chủ đích hoặc dispatcher. Không cố gom alert của hai team vào cùng group rồi kỳ vọng grouping sẽ tự gửi đến cả hai receiver.

## 14. Quy trình review một cây route

Trước khi triển khai, có thể review route tree theo trình tự:

1. **Xác định receiver gốc:** bảo đảm mọi alert đều có nơi tiếp nhận mặc định.
2. **Liệt kê route con theo thứ tự:** ghi lại matcher, receiver, parent và continue.
3. **Tìm matcher rộng:** nhận diện route theo environment, severity hoặc regex có thể bắt nhiều alert.
4. **Tìm cặp route chồng lấn:** tạo label set có thể khớp đồng thời nhiều route.
5. **Xác định route thắng:** quyết định route nào phải được xét trước và có cần fan-out hay không.
6. **Kiểm tra matcher thiếu nhãn:** thử cả trường hợp label không tồn tại, rỗng và có giá trị không hợp lệ.
7. **Kiểm tra kế thừa:** xác nhận receiver, group_by và thời gian gửi ở các cấp.
8. **Kiểm tra fallback:** bảo đảm unknown team/severity và alert thiếu metadata không bị bỏ rơi.
9. **Kiểm tra fan-out:** với continue: true, xác nhận các receiver nhận được đúng số thông báo dự kiến.
10. **Lưu test case:** giữ label set, route match dự kiến và receiver thực tế làm bằng chứng review.

Mỗi thay đổi route nên có ít nhất một test cho route mới, một test cho route tổng quát có thể chồng lấn và một test cho fallback. Khi đổi thứ tự, cần chạy lại test của các route phía sau vì hành vi của chúng có thể thay đổi dù matcher không đổi.

## 15. Kiểm thử route bằng cấu hình và alert mẫu

Kiểm thử nên diễn ra ở hai lớp:

- **Kiểm tra cú pháp:** cấu hình YAML hợp lệ, receiver được tham chiếu đã khai báo và các trường route được hỗ trợ bởi phiên bản Alertmanager.
- **Kiểm tra hành vi:** label set cụ thể đi qua đúng route tree, đúng receiver, đúng grouping và đúng số lần gửi.

Có thể dùng amtool check-config để kiểm tra cấu hình. Các phiên bản amtool có hỗ trợ route test có thể dùng amtool config routes test với label set mẫu; kiểm tra --help của phiên bản đang cài để xác nhận cú pháp và các tùy chọn. Sau đó nên gửi alert thử trong môi trường staging hoặc receiver test để xác nhận cả endpoint và delivery.

Bộ label set kiểm thử ví dụ:

~~~text
alertname=HighErrorRate
service=checkout
team=payments
environment=production
severity=page
region=ap-southeast-1
~~~

Bảng test:

| Label set/kịch bản | Route mong đợi | Receiver mong đợi |
|---|---|---|
| payments + production + page | payments-page | payments-oncall |
| payments + production + ticket | payments-ticket | payments-ticket |
| catalog + production + page | catalog-oncall | catalog-oncall |
| team thiếu + page | metadata-missing | metadata-triage |
| team lạ + page | general-page | platform-page |
| severity thiếu | metadata/policy fallback | metadata-triage |
| severity không hợp lệ | policy-validation | policy-triage |
| production + team payments + page khi audit route có continue: true | production-audit rồi payments-page | audit receiver và payments-oncall |
| production + team payments + page khi audit route không có continue và đứng trước | Chỉ production-general | production-general |

Trong test, ghi lại không chỉ receiver cuối cùng mà còn toàn bộ các route đã match khi dùng continue: true. Với mỗi test case, xác nhận group_by, group_wait và các thuộc tính kế thừa có đúng như dự kiến.

## 16. Runbook khi alert đi sai receiver

Khi người trực báo alert đến sai đội hoặc không đến receiver mong đợi:

1. Lấy payload alert thực tế và ghi lại toàn bộ label set.
2. Xác nhận team, severity, environment, service và các nhãn bắt buộc có tồn tại.
3. Tìm route đầu tiên có thể khớp theo đúng thứ tự khai báo.
4. Kiểm tra tất cả matcher trong route có cùng đúng hay không.
5. Kiểm tra route cha có khớp để alert đi vào nhánh con không.
6. Kiểm tra continue; xác định route sau có được xét hay đã bị dừng.
7. Kiểm tra receiver kế thừa hoặc receiver được khai báo tại route khớp.
8. Kiểm tra route fallback và cấu hình grouping/time intervals.
9. Xác minh receiver endpoint, credential và log delivery.
10. Sửa cấu hình trong quy trình review, kiểm tra cú pháp và chạy lại toàn bộ test overlap trước khi triển khai.

Không nên sửa một matcher riêng lẻ chỉ để làm một alert mẫu đi đúng receiver nếu thay đổi đó khiến các label set khác bị route sai. Cần kiểm tra lại toàn bộ nhóm điều kiện có thể chồng lấn.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Đặt route tổng quát trước route chuyên biệt | Route chuyên biệt không được xét do continue mặc định false | Đặt route cụ thể trước fallback |
| Nghĩ Alertmanager tự chọn route cụ thể nhất | Receiver phụ thuộc thứ tự cấu hình, không phụ thuộc độ cụ thể | Review sibling route order rõ ràng |
| Bật continue: true trên route rộng mà không có chủ đích | Một alert có thể gửi đến nhiều receiver | Chỉ bật khi cần fan-out |
| Dùng matcher phủ định mà không kiểm tra nhãn thiếu | Alert thiếu nhãn bị bắt vào route ngoài dự kiến | Tạo route metadata-missing và kiểm tra label presence |
| Matcher regex quá rộng | Bắt nhiều alert ngoài phạm vi | Dùng tập giá trị rõ ràng và regex được kiểm thử |
| Không xét route cha | Alert không thể đi vào route con dù matcher con đúng | Kiểm tra toàn bộ đường từ root đến leaf |
| Dùng thứ tự alert rule để sửa routing | Không thay đổi hành vi route tree | Sửa Alertmanager route |
| Không có root fallback | Alert không khớp nhánh cụ thể có thể không đến đội triage phù hợp | Khai báo receiver gốc có người theo dõi |
| Không test khi đổi thứ tự | Route khác bị bắt trước hoặc mất receiver | Chạy lại toàn bộ bộ test overlap |

## 18. Checklist trước khi triển khai route tree

- [ ] Receiver gốc có người chịu trách nhiệm và hoạt động.
- [ ] Các route con được sắp xếp từ điều kiện chuyên biệt đến fallback tổng quát.
- [ ] Mọi matcher trong một route đã được hiểu là điều kiện AND.
- [ ] Regex matcher đã được kiểm tra theo hành vi khớp toàn chuỗi.
- [ ] Trường hợp nhãn thiếu hoặc rỗng đã được kiểm thử.
- [ ] Các cặp route có khả năng chồng lấn đã có label set test.
- [ ] continue: true chỉ dùng cho fan-out có chủ đích.
- [ ] Route cha, route con và cấu hình kế thừa đã được xác minh.
- [ ] Unknown team/severity và metadata thiếu có fallback.
- [ ] Grouping và routing được kiểm tra như hai cơ chế riêng.
- [ ] Đã phân biệt thứ tự Prometheus alert rules với thứ tự Alertmanager routes.
- [ ] Cấu hình qua amtool hoặc validator tương thích đã được kiểm tra.
- [ ] Đã gửi alert thử và xác nhận receiver thực tế nhận đúng thông báo.

Một cây route đáng tin cậy có thứ tự rõ ràng, matcher đủ chặt và fallback có người theo dõi. Khi hiểu hành vi dừng mặc định, dùng continue có chủ đích và kiểm thử các label set chồng lấn, alert sẽ đến đúng receiver mà không bị bỏ sót hoặc gửi trùng ngoài ý muốn.
