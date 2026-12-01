# Phân biệt tuyến dừng xử lý và tuyến tiếp tục khớp

Trong Alertmanager, một alert có thể khớp với nhiều route trong cây định tuyến. Nếu route đầu tiên khớp và dừng việc xét các route anh em, alert chỉ đi theo nhánh đó. Nếu route được cấu hình `continue: true`, Alertmanager tiếp tục xét các route anh em phía sau; cùng một alert có thể được gửi tới nhiều receiver. Hai hành vi này phục vụ những mục tiêu khác nhau: dừng để chọn một tuyến xử lý chính, tiếp tục để phân phối thêm tới các nhóm cần nhận cùng cảnh báo.

Hiểu sai `continue` dễ tạo ra hai loại lỗi. Đặt `continue: false` ở route quá sớm có thể khiến cảnh báo không tới được đội phối hợp hoặc escalation receiver. Đặt `continue: true` quá rộng có thể làm một alert được gửi tới nhiều receiver không cần thiết, tạo thông báo trùng và làm tăng tải cho ca trực.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả cách Alertmanager duyệt cây route theo thứ tự.
- Phân biệt hành vi mặc định dừng sau route khớp với `continue: true`.
- Xác định khi nào một alert nên tới một receiver chính và khi nào cần fan-out tới nhiều receiver.
- Sắp xếp route cụ thể trước route tổng quát và thiết kế fallback rõ ràng.
- Hiểu quan hệ kế thừa giữa route cha và route con.
- Kiểm thử route tree để phát hiện alert bị chặn sớm, gửi trùng hoặc rơi vào receiver mặc định ngoài dự kiến.

## 1. Route tree hoạt động như thế nào?

Alertmanager dùng một cây route. Route gốc nhận tất cả alert và thường định nghĩa receiver mặc định cùng các thiết lập chung như `group_by`, `group_wait`, `group_interval` và `repeat_interval`. Các route con có thể giới hạn alert theo labels như `service`, `team`, `environment` hoặc `severity`.

Các matcher trên cùng một route được kết hợp theo phép AND: alert phải thỏa tất cả matcher để route khớp. Các route anh em được xét theo thứ tự xuất hiện trong cấu hình. Khi một route con khớp, hành vi mặc định là dừng xét các route anh em tiếp theo ở cùng cấp. Nếu route đó đặt `continue: true`, Alertmanager tiếp tục xét các route anh em phía sau.

Có thể hình dung quy trình cơ bản:

```text
Alert đến route gốc
       |
       v
Xét route con theo thứ tự cấu hình
       |
       v
Route có khớp tất cả matcher?
       | Không
       +----------------------> Xét route anh em tiếp theo
       |
      Có
       |
       v
Chọn nhánh route khớp / xét route con của nó
       |
       v
continue = true?
   | Có                    | Không (mặc định)
   v                       v
Xét route anh em      Dừng xét route anh em
tiếp theo             tại cùng cấp
```

Sơ đồ mô tả quy tắc dừng/tiếp tục giữa các route anh em. Nếu route khớp có route con, Alertmanager còn xét các route con của nhánh đó; khi không có route con nào khớp, receiver của route cha được dùng theo cấu hình kế thừa.

## 2. `continue: false` — chọn một tuyến phù hợp rồi dừng

Nếu `continue` không được khai báo, giá trị mặc định là `false`. Khi một route con khớp, Alertmanager không tiếp tục xét các route anh em phía sau ở cùng cấp.

Ví dụ:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

    - matchers:
        - severity="page"
      receiver: incident-coordination
```

Với alert có `service="checkout"` và `severity="page"`, route đầu tiên khớp và nhận alert tới `checkout-oncall`. Vì route đầu tiên mặc định dừng, route thứ hai không được xét cho alert này. Alert page của service khác không khớp route đầu nên có thể tiếp tục tới route thứ hai và được gửi tới `incident-coordination`.

Đây là lựa chọn phù hợp khi route đầu tiên đại diện cho tuyến xử lý chính và không cần gửi cùng alert tới các route anh em khác. Ví dụ, một cảnh báo được giao cho đúng đội sở hữu và không cần một receiver khác nhận bản sao.

## 3. `continue: true` — cho phép khớp thêm route anh em

Khi một route khớp và có `continue: true`, Alertmanager tiếp tục xét route anh em phía sau ở cùng cấp. Nếu alert cũng khớp một route sau đó, route sau có thể gửi notification tới receiver tương ứng.

Ví dụ:

```yaml
route:
  receiver: default-oncall
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
      continue: true

    - matchers:
        - severity="page"
      receiver: incident-coordination

    - matchers:
        - severity="warning"
      receiver: service-ticket
```

Alert checkout page khớp route thứ nhất và được gửi tới `checkout-oncall`. Do `continue: true`, Alertmanager xét tiếp route thứ hai; alert cũng có `severity="page"` nên được gửi tới `incident-coordination`. Route thứ hai không khai báo `continue`, vì vậy việc xét các route anh em dừng tại đó. Alert page của service khác không khớp route thứ nhất nhưng khớp route thứ hai, nên chỉ tới `incident-coordination`.

Đây là mẫu fan-out có chủ đích: đội sở hữu nhận cảnh báo để xử lý, đồng thời nhóm điều phối incident nhận bản thông báo để nắm tình hình. Chỉ dùng khi cả hai receiver có trách nhiệm rõ ràng và nội dung notification hữu ích với từng nhóm.

## 4. `continue` chỉ điều khiển việc xét route anh em

`continue: true` không có nghĩa là:

- Thử lại truy vấn PromQL hoặc đánh giá alert thêm lần nữa.
- Gửi lại notification theo chu kỳ `repeat_interval`.
- Bỏ qua matcher của route tiếp theo.
- Tự động đi vào mọi route con ở mọi nhánh khác trong cây.
- Bảo đảm gửi thành công tới receiver; nó chỉ cho phép quá trình định tuyến tiếp tục xét các route anh em.

`continue` tác động ở cấp route nơi nó được khai báo. Một route con trong nhánh lồng nhau có thể có `continue` riêng để điều khiển các route anh em của chính nó. Không nên suy luận rằng `continue: true` ở route cha tự động khiến mọi route con hoặc mọi route ở cấp khác tiếp tục khớp.

Ví dụ cây route lồng nhau:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - service="checkout"
      receiver: checkout-default
      routes:
        - matchers:
            - severity="page"
          receiver: checkout-oncall
        - matchers:
            - severity="warning"
          receiver: checkout-ticket

    - matchers:
        - severity="page"
      receiver: incident-coordination
```

Với alert checkout page, nhánh service checkout được chọn và route con severity page gửi tới `checkout-oncall`. Route con không khai báo `continue`, nên việc xét các route anh em bên trong nhánh checkout dừng sau khi khớp. Đồng thời, route cha `service="checkout"` ở cấp gốc cũng không khai báo `continue`, nên sau khi xử lý nhánh checkout, Alertmanager không xét route anh em cấp gốc `incident-coordination`. Nếu mục tiêu là gửi thêm tới nhóm điều phối, cần đặt `continue: true` trên route cha checkout ở cấp gốc; `continue` của route con chỉ điều khiển các route anh em bên trong nhánh checkout.

## 5. Sắp xếp route cụ thể trước route tổng quát

Route tree được xét theo thứ tự. Một route tổng quát đặt trước có thể khớp và dừng trước khi route cụ thể được xét.

Ví dụ cấu hình dễ gây lỗi:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - severity="page"
      receiver: general-page

    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
```

Alert checkout page khớp route đầu tiên `severity="page"`. Do `continue` mặc định là false, route checkout-specific phía sau không được xét. Alert đi tới `general-page` thay vì đội checkout.

Hãy đặt route cụ thể trước route tổng quát:

```yaml
route:
  receiver: default-oncall
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

    - matchers:
        - severity="page"
      receiver: general-page
```

Khi không cần fan-out, route checkout-specific khớp và dừng; các alert page còn lại đi tới route tổng quát. Đây thường là mẫu dễ đọc và dễ kiểm thử hơn.

## 6. Dùng `continue: true` cho fan-out có chủ đích

Fan-out hữu ích khi một alert cần nhiều nhóm nhận vì vai trò khác nhau. Ví dụ:

- Đội sở hữu service nhận để điều tra và khắc phục.
- Nhóm incident coordination nhận để theo dõi sự cố lớn.
- Nhóm compliance hoặc business operations nhận bản thông tin khi có sự kiện thuộc phạm vi trách nhiệm của họ.

Trước khi bật `continue: true`, hãy trả lời:

1. Receiver bổ sung có hành động hoặc trách nhiệm cụ thể không?
2. Có cần nhận mọi alert khớp hay chỉ một số severity/service nhất định?
3. Notification có gây trùng với receiver chính hoặc route cha không?
4. Có thể dùng một receiver chung với routing nội bộ thay vì gửi nhiều bản độc lập không?
5. Làm sao kiểm tra và đo số notification phát sinh sau khi fan-out?

Không dùng `continue: true` chỉ để “chắc chắn mọi route đều được thử”. Mỗi route được thêm phải có mục đích và người nhận rõ ràng.

## 7. Route cha, route con và giá trị kế thừa

Route con thường kế thừa các thiết lập từ route cha nếu không ghi đè. Các cấu hình có thể kế thừa gồm receiver, grouping và các khoảng thời gian notification. Route con có thể ghi đè receiver hoặc một số thuộc tính để áp dụng cho một nhóm alert riêng.

Ví dụ:

```yaml
route:
  receiver: default-oncall
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - service="checkout"
      receiver: checkout-oncall
      group_by: [alertname, service, environment, region]
      routes:
        - matchers:
            - severity="page"
          receiver: checkout-page
        - matchers:
            - severity="warning"
          receiver: checkout-ticket
```

Route checkout kế thừa các thiết lập thời gian từ root nhưng ghi đè `receiver` và `group_by`. Các route severity bên trong có thể kế thừa các thiết lập từ route checkout nếu không ghi đè tiếp. Khi đọc một route, hãy lần ngược lên cha để hiểu cấu hình hiệu lực.

Đừng chỉ nhìn một route riêng lẻ rồi cho rằng receiver hoặc group settings được đặt trực tiếp ở đó. Cần kiểm tra toàn bộ nhánh từ root tới route đích.

## 8. Fallback receiver và route tổng quát

Route gốc nên có receiver mặc định để xử lý alert không khớp route con nào. Fallback không nên trở thành nơi nhận mọi alert do route cụ thể bị viết sai.

Một cấu trúc có thể gồm:

```yaml
route:
  receiver: default-triage
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

    - matchers:
        - service="search"
        - severity="page"
      receiver: search-oncall

    - matchers:
        - severity="warning"
      receiver: service-ticket
```

Hãy theo dõi alert đi vào fallback. Nếu nhiều alert production quan trọng rơi vào `default-triage`, có thể thiếu label `service`/`severity` hoặc route cụ thể chưa được khai báo. Fallback cần có owner và được rà soát định kỳ; không để receiver mặc định là một hộp thư không ai theo dõi.

## 9. Tránh gửi trùng và fan-out không kiểm soát

Một alert có thể được định tuyến tới nhiều receiver khi các route có `continue: true`. Đây là fan-out, không phải lỗi deduplication. Các receiver khác nhau có thể cần nhận notification độc lập; nhưng nếu hai route gửi tới cùng một kênh hoặc cùng nhóm người nhận, thông báo có thể bị lặp.

Để kiểm soát:

- Vẽ cây route và ghi rõ receiver cuối cùng cho từng loại alert.
- Xác định route nào dừng, route nào tiếp tục và lý do.
- Kiểm tra cùng một alert có thể tới receiver giống nhau qua nhiều nhánh không.
- Xem xét `group_by` và group settings để notification chứa đúng phạm vi.
- Dùng inhibition cho quan hệ alert nguồn/triệu chứng phụ khi phù hợp; không dùng fan-out để mô phỏng inhibition.
- Theo dõi số notification theo receiver và alertname sau khi triển khai.

Deduplication trong Alertmanager quản lý notification lặp của cùng group/receiver theo trạng thái và lịch gửi. Nó không tự quyết định rằng hai receiver khác nhau là trùng lặp, vì mỗi receiver có thể có mục đích riêng.

## 10. Ví dụ tổng hợp: đội sở hữu và điều phối incident cùng nhận

Giả sử mọi cảnh báo page cần tới đội sở hữu service. Các cảnh báo page của checkout còn cần gửi tới nhóm điều phối incident để theo dõi. Cảnh báo warning chỉ tạo ticket cho đội sở hữu.

```yaml
route:
  receiver: default-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
      continue: true

    - matchers:
        - severity="page"
      receiver: incident-coordination

    - matchers:
        - severity="warning"
      receiver: service-ticket
```

Kết quả mong đợi:

| Alert | Receiver nhận |
|---|---|
| checkout + page | `checkout-oncall` và `incident-coordination` |
| search + page | `incident-coordination` |
| checkout + warning | `service-ticket` |
| search + warning | `service-ticket` |
| alert không khớp route con nào | `default-triage` |

Ví dụ giả định labels có giá trị chuẩn hóa và receiver tồn tại. Nếu muốn chỉ checkout page được gửi tới hai receiver, cấu hình trên đáp ứng mục tiêu đó. Nếu search page chỉ nên tới search-oncall, cần thêm route search-specific trước route page tổng quát và quyết định có fan-out tới incident coordination hay không.

## 11. Kiểm thử route tree

Không chỉ kiểm tra YAML có hợp lệ. Cần xác minh từng tổ hợp labels đi tới đúng receiver và dừng/tiếp tục ở đúng điểm.

Một ma trận kiểm thử hữu ích:

| Dữ liệu alert | Kết quả mong đợi |
|---|---|
| checkout / production / page | checkout-oncall; thêm receiver phối hợp nếu route có continue |
| checkout / production / warning | checkout-ticket hoặc service-ticket theo thiết kế |
| search / production / page | search-oncall hoặc general-page, không bị route checkout bắt |
| checkout / staging / page | Receiver staging hoặc fallback staging; không tự động vào production route |
| service không có route riêng / page | General-page hoặc default theo chính sách |
| Thiếu label `service` | Fallback/route dự kiến; phải được quan sát và xử lý |

Với mỗi trường hợp, kiểm tra:

1. Matcher nào khớp và matcher nào không khớp?
2. Route nào được chọn đầu tiên?
3. `continue` ở route đó là false hay true?
4. Những route anh em nào được xét tiếp?
5. Receiver cuối cùng nào được chọn và có bao nhiêu notification group?
6. Nội dung notification có service, severity, owner và liên kết phù hợp không?

Nên dùng công cụ kiểm tra cấu hình Alertmanager, môi trường staging hoặc receiver thử. Sau khi triển khai, theo dõi notification thực tế để phát hiện route bị fallback, fan-out quá rộng hoặc thông báo lặp.

## 12. Những lỗi thường gặp

- **Route tổng quát đặt trước route cụ thể:** route đầu tiên khớp và dừng, làm route service-specific không bao giờ được xét. Sắp xếp route cụ thể trước.
- **Không khai báo `continue` nhưng kỳ vọng fan-out:** route đầu tiên dừng mặc định. Đặt `continue: true` trên đúng route cần tiếp tục.
- **Đặt `continue: true` ở route quá rộng:** nhiều alert đi tới hàng loạt receiver. Giới hạn matcher và chỉ bật tiếp tục cho fan-out có mục đích.
- **Hiểu `continue` là tiếp tục trong toàn bộ cây:** flag chỉ điều khiển xét route anh em tại cấp tương ứng. Kiểm tra nhánh lồng nhau riêng.
- **Không có receiver mặc định:** alert không khớp route con có thể không tới nơi được theo dõi đúng. Định nghĩa fallback có owner.
- **Bỏ qua kế thừa từ route cha:** receiver hoặc group settings hiệu lực khác với dự kiến. Đọc toàn bộ nhánh từ root.
- **Nhiều route gửi cùng một receiver:** cùng alert có thể tạo notification trùng qua các nhánh. Kiểm tra receiver và group behavior.
- **Dùng fan-out thay cho inhibition:** triệu chứng phụ vẫn được gửi dù đã có alert nguồn. Dùng inhibition khi quan hệ nguyên nhân/phạm vi được xác định rõ.
- **Không thử alert thiếu label:** route có thể rơi vào fallback hoặc nhánh không mong muốn. Thêm trường hợp biên vào ma trận test.

## 13. Checklist trước khi đưa routing vào production

- [ ] Route root có receiver mặc định đang được theo dõi.
- [ ] Matcher trên mỗi route phản ánh đúng service, environment, severity và owner.
- [ ] Route cụ thể được đặt trước route tổng quát ở cùng cấp.
- [ ] Đã xác định route nào dừng mặc định và route nào cần `continue: true`.
- [ ] Fan-out có mục đích, receiver bổ sung có trách nhiệm rõ ràng.
- [ ] `continue` được đặt ở đúng cấp route; nhánh lồng nhau đã được xem xét.
- [ ] Đã hiểu receiver và group settings kế thừa từ route cha.
- [ ] Không có route rộng vô tình chặn route cụ thể phía sau.
- [ ] Không có fan-out gửi cùng alert tới cùng receiver qua nhiều nhánh ngoài ý muốn.
- [ ] Đã thử alert page, warning, nhiều service, nhiều environment và thiếu label.
- [ ] Đã kiểm tra receiver thực tế, notification group và nội dung thông báo.
- [ ] Có theo dõi alert rơi vào fallback và số notification theo receiver.

### Bài tập vận dụng

Một route tree có cấu hình:

```yaml
route:
  receiver: default
  routes:
    - matchers:
        - severity="page"
      receiver: general-oncall
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
    - matchers:
        - team="payments"
      receiver: payments-team
      continue: true
```

Alert đầu vào có labels `service="checkout"`, `severity="page"`, `team="payments"`.

Hãy trả lời:

1. Alert đi tới receiver nào với cấu hình hiện tại?
2. Vì sao route checkout-specific không được xét?
3. Nếu muốn alert đi tới cả `checkout-oncall` và `payments-team`, cần thay đổi thứ tự và `continue` như thế nào?
4. Có cần gửi alert tới `general-oncall` không? Hãy giải thích theo mục tiêu vận hành.

**Gợi ý đáp án:** Hiện tại alert khớp route đầu tiên `severity="page"`, đi tới `general-oncall` rồi dừng vì `continue` mặc định là false. Route checkout-specific và payments-team không được xét. Để gửi tới checkout và payments, đặt route checkout-specific trước và cấu hình `continue: true`; route payments-team phía sau cũng cần được xét. Có thể bỏ route general-page khỏi nhánh này hoặc đặt sau theo chính sách; chỉ thêm general-oncall nếu nhóm đó có vai trò nhận thông báo thực sự, tránh fan-out không cần thiết.

## Kết luận

Route mặc định dừng xét các route anh em sau khi một route khớp; `continue: true` cho phép alert tiếp tục khớp các route anh em phía sau ở cùng cấp. Dùng dừng để chọn tuyến xử lý chính và dùng tiếp tục cho fan-out có mục đích tới các nhóm cần nhận cùng cảnh báo. Sắp xếp route cụ thể trước route tổng quát, hiểu cấu hình kế thừa từ route cha và giữ fallback có owner. Cuối cùng, kiểm thử từng tổ hợp labels để xác nhận alert tới đúng receiver, không bị chặn sớm và không bị gửi trùng ngoài ý muốn.
