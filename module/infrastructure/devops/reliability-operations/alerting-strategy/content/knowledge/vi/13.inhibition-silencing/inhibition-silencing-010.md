# Tránh chuỗi ức chế làm mất mọi tín hiệu của sự cố

Inhibition giúp giảm nhiễu bằng cách tạm ngừng gửi notification của một cảnh báo phụ khi cảnh báo nguyên nhân gốc đã firing. Nhưng nếu các quy tắc ức chế được nối thành chuỗi hoặc dùng matcher quá rộng, một cảnh báo có thể bị ức chế bởi cảnh báo khác, rồi các tín hiệu tiếp theo cũng bị che khuất. Người trực chỉ nhìn thấy một phần sự cố, hoặc tệ hơn, không nhận được cảnh báo nào có thể hành động.

Trong `DEVOPS_ALERTING_STRATEGY`, inhibition phải giảm thông báo trùng lặp mà vẫn giữ tín hiệu về tác động người dùng, SLO và các nguyên nhân độc lập. Bài học này tập trung vào cách thiết kế quan hệ source-target rõ ràng, tránh cascade và vòng ức chế, giới hạn phạm vi bằng các label chung, phân biệt inhibition với silence, và kiểm thử trước khi áp dụng.

## 1. Inhibition làm gì và không làm gì

Trong Alertmanager, một inhibition rule xác định:

- **Source alert:** cảnh báo đang firing và khớp `source_matchers`.
- **Target alert:** cảnh báo khớp `target_matchers` và có các label được khai báo trong `equal` giống với source.
- **Equal labels:** những label xác định source và target thuộc cùng một phạm vi sự cố, chẳng hạn cùng service, environment, region hoặc cluster.

Khi source phù hợp đang firing, notification của target phù hợp bị ức chế trong phạm vi rule. Inhibition không xóa target, không làm target chuyển sang `resolved`, và không thay đổi kết quả đánh giá alert rule trong Prometheus. Target vẫn có thể ở trạng thái firing và được xem trong giao diện hoặc API Alertmanager; chỉ việc gửi notification bị suppress.

Inhibition không phải là cơ chế xác định nguyên nhân gốc tự động. Người thiết kế phải chỉ rõ loại alert nào đại diện cho nguyên nhân, loại alert nào chỉ là triệu chứng phụ và phạm vi nào được phép ức chế. Nếu source matcher quá rộng hoặc `equal` không đủ chặt, một sự cố ở service/region này có thể che cảnh báo độc lập ở service/region khác.

## 2. Phân biệt inhibition, grouping và silence

Ba cơ chế có mục đích khác nhau:

| Cơ chế | Điều kiện áp dụng | Tác động | Ví dụ |
| --- | --- | --- | --- |
| Grouping | Các alert có cùng giá trị ở những label trong `group_by` | Gom nhiều alert vào một notification | Nhiều pod checkout lỗi được gửi chung một message theo service và region |
| Inhibition | Source alert đang firing, target khớp matcher và label `equal` | Suppress notification của target trong khi source phù hợp tồn tại | `CheckoutDependencyUnavailable` ức chế warning `CheckoutHighLatency` cùng region |
| Silence | Một người tạo silence với matcher và khoảng thời gian xác định | Tạm ngừng notification của mọi alert khớp silence trong thời hạn | Tạm tắt alert node trong cửa sổ bảo trì đã phê duyệt |

Grouping không có nghĩa là một cảnh báo đã bị ức chế. Inhibition không thay đổi trạng thái firing của target. Silence không cần một source alert; nó là một ngoại lệ do con người tạo ra, có thời hạn và lý do.

Không dùng silence dài hạn để thay thế một inhibition rule bị thiết kế sai. Cũng không dùng inhibition để che các cảnh báo trong lịch bảo trì nếu cần quản lý ngoại lệ theo thời gian và người phê duyệt.

## 3. Rủi ro khi tạo chuỗi ức chế

Giả sử có ba cảnh báo:

- `NetworkUnavailable`: mạng của một vùng bị gián đoạn.
- `ServiceUnreachable`: dịch vụ không thể kết nối tới dependency.
- `CheckoutHighLatency`: checkout chậm do dependency không phản hồi.

Một thiết kế dạng chuỗi có thể được viết thành:

```text
NetworkUnavailable  --inhibits-->  ServiceUnreachable
ServiceUnreachable  --inhibits-->  CheckoutHighLatency
```

Thiết kế này khó kiểm tra và khó giải thích khi nhiều rule cùng khớp. Người vận hành có thể nhầm rằng inhibition là quan hệ cha-con có khả năng truyền tiếp qua các alert. Inhibition chỉ thực hiện các phép so khớp source-target đã cấu hình; không nên dựa vào một chuỗi nhiều tầng để suy ra rằng mọi triệu chứng phía sau sẽ được xử lý đúng.

Một thiết kế dễ kiểm soát hơn là để nguyên nhân gốc ức chế trực tiếp từng cảnh báo phụ:

```mermaid
flowchart TD
    R["NetworkUnavailable<br/>source: root cause"]
    B["ServiceUnreachable<br/>target: symptom warning"]
    C["CheckoutHighLatency<br/>target: symptom warning"]
    D["CheckoutSLOBurnCritical<br/>critical user impact"]
    R -. "inhibits" .-> B
    R -. "inhibits" .-> C
    R --> D
```

Trong mô hình này, source gốc ức chế trực tiếp các warning được xác định là triệu chứng phụ. Cảnh báo SLO critical vẫn được phát để giữ tín hiệu về tác động tới người dùng. Tùy sự cố, `CheckoutSLOBurnCritical` có thể là bằng chứng quan trọng nhất cho người trực và không nên bị ức chế chỉ vì một dependency alert đang firing.

Không phải mọi cảnh báo downstream đều là nhiễu. Nếu một target phản ánh tác động người dùng độc lập, yêu cầu hành động riêng hoặc giúp xác nhận mức độ sự cố, hãy để nó tiếp tục gửi notification.

## 4. Nguyên tắc thiết kế source và target

Một inhibition rule tốt cần có source rõ nghĩa và target được giới hạn:

1. Source phải biểu thị một nguyên nhân gốc hoặc trạng thái cấp cao đã được xác nhận bằng tín hiệu đáng tin cậy.
2. Target phải là các cảnh báo phụ mà notification riêng không còn giúp người trực đưa ra quyết định mới khi source đang firing.
3. Source và target nên có các loại alert khác nhau; tránh để một alert có thể vô tình tự ức chế chính nó.
4. `equal` phải chứa các label xác định cùng phạm vi sự cố, thường là `service`, `environment`, `region` và/hoặc `cluster`.
5. Không ức chế alert critical chỉ vì nó cùng service với source; phải xác nhận target thật sự là triệu chứng có thể bỏ notification.
6. Mỗi rule cần có owner, lý do, ví dụ matcher và kịch bản kiểm thử.

Trước khi viết rule, hãy mô tả bằng câu: “Khi alert X firing trong service S, environment E và region R, chỉ suppress notification của alert Y và Z trong đúng cùng phạm vi vì chúng là triệu chứng phụ của X.” Nếu không thể nói rõ câu này, phạm vi inhibition có thể đang quá rộng.

## 5. Giới hạn phạm vi bằng `equal`

Ví dụ, một sự cố dependency của checkout ở `ap-southeast-1` có thể làm tăng latency và lỗi ở checkout cùng vùng. Không nên để source ở region đó ức chế cảnh báo của checkout ở `ap-northeast-1` hoặc của service khác.

Một inhibition rule Alertmanager minh họa:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="CheckoutDependencyUnavailable"
      - severity="critical"
    target_matchers:
      - alertname=~"CheckoutHighLatency|CheckoutRetrySpike"
      - severity="warning"
    equal:
      - service
      - environment
      - region
```

Rule này chỉ nhắm tới hai loại warning cụ thể và yêu cầu source/target có cùng service, environment, region. Cần bảo đảm các alert thực tế có đầy đủ các label đó với giá trị chuẩn. Không xem `equal` như một phép xác thực schema: hãy kiểm tra riêng trường hợp label thiếu hoặc rỗng, và bảo đảm matcher source/target cùng các quy ước label không tạo ra sự trùng khớp ngoài dự kiến.

Nếu sự cố chỉ cô lập ở một cluster, thêm `cluster` vào `equal`. Nếu source là alert cấp vùng không mang `service`, còn target là alert cấp service, cần thiết kế một khóa phạm vi chung phù hợp, chẳng hạn `environment`, `region` và `cluster`; không thêm một label mà source không thể cung cấp.

Tránh dùng `equal: []` hoặc bỏ các label phạm vi quan trọng nếu mục tiêu là ức chế cục bộ. Một source toàn cục có thể suppress warning của nhiều service và region cùng lúc. Chỉ áp dụng phạm vi toàn cục khi source thật sự biểu thị một sự cố toàn cục và các target bị suppress đều là triệu chứng phụ đã được xác định.

## 6. Không để root cause alert bị ức chế

Một lỗi nguy hiểm là cấu hình để alert nguyên nhân gốc cũng khớp target matcher của một rule khác. Ví dụ, một rule rộng `severity="warning"` hoặc `alertname=~".*"` có thể vô tình suppress một source alert nếu label hoặc matcher thay đổi.

Để giảm rủi ro:

- Source và target matcher nên dùng danh sách alert name cụ thể hoặc nhóm tên có quy ước rõ.
- Không dùng matcher tổng quát chỉ dựa trên severity nếu nó có thể khớp root cause alert.
- Không để source alert nằm trong tập target của chính rule đó.
- Tránh tạo hai rule ngược chiều, ví dụ A ức chế B và B ức chế A.
- Không để một cảnh báo SLO critical hoặc watchdog/telemetry-health bị suppress bởi rule triệu chứng chung.
- Khi đổi `alertname`, `severity` hoặc label schema, rà soát lại tất cả source/target matcher liên quan.

Nếu nhiều nguyên nhân gốc có thể gây cùng triệu chứng, có thể định nghĩa nhiều source rule trực tiếp tới target warning, nhưng cần kiểm tra source nào được phép suppress target nào. Đừng nối các source qua một cảnh báo trung gian chỉ để tái sử dụng cấu hình.

## 7. Ví dụ thiết kế tốt và thiết kế rủi ro

| Thiết kế | Rủi ro hoặc lợi ích | Đánh giá |
| --- | --- | --- |
| `DatabaseUnavailable` trực tiếp ức chế `DatabaseConnectionPoolWarning` cùng service/env/region | Source rõ, target cụ thể, phạm vi hẹp | Tốt nếu pool warning thực sự là triệu chứng phụ |
| `NetworkDown` trực tiếp ức chế hai warning ứng dụng cùng cluster/region | Một root cause có thể suppress nhiều triệu chứng đã biết | Tốt khi các target đều phụ thuộc vào cùng network path |
| `ServiceUnreachable` ức chế `DatabaseUnavailable`, rồi `DatabaseUnavailable` ức chế `CheckoutErrors` | Nhiều tầng source-target khó kiểm toán; kết quả phụ thuộc nhiều matcher và quan hệ alert | Tránh; viết rule trực tiếp từ root cause tới từng target phù hợp |
| Mọi `severity="critical"` ức chế mọi `severity="warning"` trên toàn hệ thống | Một critical ở service này có thể che warning độc lập của service khác | Không an toàn nếu thiếu scope labels |
| `MaintenanceMode` ức chế mọi alert trong production vô thời hạn | Có thể che cả sự cố phát sinh trong hoặc sau bảo trì | Dùng silence có thời hạn, matcher hẹp và quy trình phê duyệt |
| Source và target đều dùng matcher rộng `alertname=~".*"` | Có thể tạo quan hệ tự khớp hoặc suppress không dự kiến | Không dùng; chỉ định danh sách alert cụ thể |

## 8. Giữ lại tín hiệu quan trọng của người dùng và hệ thống giám sát

Không nên suppress notification của một alert chỉ vì nó xuất hiện cùng lúc với root cause. Hãy phân loại target theo giá trị hành động:

- **Có thể suppress:** warning cấp pod hoặc dependency lặp lại, không yêu cầu hành động riêng khi root cause đã được xác nhận.
- **Nên giữ:** SLO burn critical, availability mất trên diện rộng, giao dịch quan trọng thất bại, data loss hoặc backlog có deadline độc lập.
- **Cần quy tắc riêng:** telemetry missing, Alertmanager/receiver không hoạt động, watchdog và các tín hiệu cho biết chính hệ thống cảnh báo đang mất khả năng quan sát.

Ví dụ, khi database không khả dụng, cảnh báo connection pool warning ở nhiều pod có thể bị suppress. Nhưng cảnh báo `CheckoutSLOBurnCritical` vẫn nên tới người trực vì nó định lượng tác động thực tế tới người dùng. Nếu cảnh báo SLO cũng bị suppress, người trực có thể chỉ biết database gặp vấn đề mà không thấy mức độ ảnh hưởng tới hành trình checkout.

Không nên ức chế watchdog hoặc cảnh báo kiểm tra đường truyền notification chỉ vì một sự cố ứng dụng đang diễn ra. Các tín hiệu này giúp xác nhận hệ thống cảnh báo còn hoạt động và người trực có thể nhận được page.

## 9. Silence cần có phạm vi và thời hạn

Silence phù hợp cho bảo trì đã lên lịch, thử nghiệm có kiểm soát hoặc một ngoại lệ tạm thời đã được phê duyệt. Mỗi silence nên có:

- Matcher cụ thể, ví dụ đúng service, environment, region và loại alert.
- Thời điểm bắt đầu và kết thúc rõ ràng.
- Người tạo hoặc người chịu trách nhiệm.
- Lý do và mã thay đổi/bảo trì nếu có.
- Thời điểm xem lại nếu công việc kéo dài.

Tránh silence kiểu `environment="production"` áp dụng cho mọi alert trong nhiều giờ nếu chỉ bảo trì một service. Một silence quá rộng có thể che một sự cố độc lập phát sinh trong cửa sổ đó. Nếu cần suppress một số warning do một root cause đang firing, dùng inhibition; nếu cần ngoại lệ thủ công có thời hạn, dùng silence.

Silence và inhibition đều suppress notification chứ không làm alert chuyển sang resolved. Khi hết silence hoặc source inhibition ngừng firing, một alert vẫn đang firing có thể được gửi notification theo trạng thái group và chính sách thông báo. Cần kiểm thử hành vi này để người trực biết liệu một cảnh báo có thể xuất hiện muộn sau khi ngoại lệ kết thúc hay không.

## 10. Kiểm thử các trường hợp source-target

Trước khi bật inhibition rule, hãy tạo bộ kiểm thử bao gồm ít nhất:

1. Source firing và target cùng service/environment/region: target warning bị suppress, source vẫn được gửi.
2. Source không firing: target được gửi bình thường.
3. Source ở region A, target ở region B: target không bị suppress.
4. Source ở service A, target ở service B: target không bị suppress.
5. Source và target thiếu một label trong `equal`: xác nhận hành vi theo cấu hình thực tế và bảo đảm không tạo match ngoài dự kiến.
6. Hai nguyên nhân độc lập cùng tồn tại trong một service: alert của nguyên nhân thứ hai và các tín hiệu SLO quan trọng vẫn được gửi.
7. Source resolved trong khi target vẫn firing: xác nhận target có thể được thông báo trở lại theo chính sách notification.
8. Source và target cùng khớp matcher do thay đổi label: xác nhận không có tự ức chế hoặc vòng ức chế.
9. Silence chỉ áp dụng cho service/region được chỉ định và tự hết hạn đúng lúc.
10. Watchdog, telemetry missing và alert đường truyền notification vẫn hoạt động khi có inhibition.

Nên kiểm thử cả trường hợp target xuất hiện trước source và source xuất hiện trước target. Một root cause alert có thể tới trễ hơn triệu chứng; cần xác nhận notification target đã gửi trước đó có được xử lý đúng khi source xuất hiện, và người trực có hiểu rằng target đang được suppress sau thời điểm đó hay không.

## 11. Quy trình thay đổi inhibition an toàn

Một thay đổi matcher có thể làm tăng hoặc giảm mạnh số notification. Thực hiện theo các bước:

1. **Ghi mục tiêu:** mô tả source, target, phạm vi `equal` và lý do suppress.
2. **Kiểm tra label schema:** xác nhận các label dùng trong matcher và `equal` tồn tại, ổn định, có cùng nghĩa ở source/target.
3. **Rà soát quan hệ:** lập danh sách tất cả rule có alert name nằm trong source hoặc target; phát hiện chuỗi, vòng và matcher chồng lấn.
4. **Mô phỏng:** dùng alert fixtures đại diện để dự đoán target nào bị suppress trong từng tình huống.
5. **Kiểm tra ngoại lệ:** xác nhận SLO critical, watchdog, telemetry-health và các cảnh báo độc lập không bị suppress.
6. **Thử trong staging:** gửi alert thử qua Alertmanager và quan sát trạng thái inhibited, notification và resolved.
7. **Triển khai có kiểm soát:** áp dụng trước cho một service/route ít rủi ro hoặc một canary phù hợp.
8. **Theo dõi:** so sánh số notification, số target bị inhibited, page bị bỏ lỡ và phản hồi của người trực.
9. **Rollback:** khôi phục cấu hình trước nếu source không tới đúng receiver, target độc lập bị suppress hoặc tín hiệu critical bị mất.

Không đánh giá thành công chỉ bằng việc số notification giảm. Cần chứng minh số page không cần thiết giảm trong khi mọi tín hiệu cần hành động vẫn tới đúng người.

## 12. Đọc trạng thái inhibited và điều tra khi mất thông báo

Khi một alert không gửi notification, hãy kiểm tra theo thứ tự:

- Alert có thực sự firing và có label set nào?
- Alert có đang bị silence bởi matcher nào không?
- Có source alert nào đang firing và khớp inhibition rule không?
- Các label trong `equal` có giống nhau giữa source và target không?
- Target có bị route sang receiver khác hoặc bị group theo cách khác không?
- Template notification có bỏ qua alert bị inhibited hoặc hiển thị trạng thái không rõ không?
- Receiver có nhận notification nhưng bị lỗi gửi, giới hạn tốc độ hoặc từ chối không?

Phân biệt “không có alert”, “alert đã resolved”, “alert đang inhibited”, “alert đang silenced” và “notification gửi thất bại”. Đây là các trạng thái khác nhau và cần cách xử lý khác nhau. Nếu chỉ nhìn thấy kênh chat không có message, không thể kết luận rằng Prometheus không phát hiện sự cố.

Nên có dashboard hoặc quy trình tra cứu cho số alert đang firing, số alert inhibited, số alert silenced và lỗi notification theo receiver. Khi một target quan trọng bị inhibit, người trực phải có cách xem source alert và lý do suppress.

## 13. Ví dụ tổng hợp: database lỗi nhưng vẫn giữ cảnh báo SLO

Giả sử checkout dùng database orders. Khi database không khả dụng tại `production`, `ap-southeast-1`, Prometheus phát các alert:

- `OrdersDatabaseUnavailable` với `severity=critical`.
- `CheckoutConnectionPoolWarning` từ nhiều pod.
- `CheckoutHighLatency`.
- `CheckoutSLOBurnCritical`.

Đội vận hành xác định hai warning về connection pool và latency là triệu chứng trực tiếp của cùng lỗi database, không yêu cầu hành động độc lập. `CheckoutSLOBurnCritical` phản ánh tác động tới người dùng và cần giữ notification.

Inhibition rule:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="OrdersDatabaseUnavailable"
      - severity="critical"
    target_matchers:
      - alertname=~"CheckoutConnectionPoolWarning|CheckoutHighLatency"
      - severity="warning"
    equal:
      - service
      - environment
      - region
```

Khi source firing tại đúng service, environment và region, hai warning có thể bị suppress notification. Alert database root cause và `CheckoutSLOBurnCritical` vẫn được gửi. Nếu database ở `ap-southeast-1` nhưng target thuộc `ap-northeast-1`, label `region` khác nhau nên target không bị suppress. Nếu database phục hồi và source resolved nhưng warning vẫn firing, notification của warning có thể được gửi trở lại theo trạng thái group và chính sách notification.

Thiết kế này giữ một thông báo về nguyên nhân gốc, loại bỏ hai thông báo phụ lặp lại và vẫn bảo toàn tín hiệu về tác động người dùng. Đội trực có thể điều tra database trong khi vẫn theo dõi mức độ checkout đang tiêu thụ error budget.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nối nhiều tầng inhibition | Khó dự đoán và kiểm thử quan hệ source-target | Root cause ức chế trực tiếp từng target phù hợp |
| Matcher source quá rộng | Một alert không phải nguyên nhân gốc có thể suppress nhiều target | Dùng alert name và điều kiện source cụ thể |
| `equal` thiếu service/region | Sự cố ở phạm vi này che cảnh báo ở phạm vi khác | Chọn đủ label xác định cùng phạm vi |
| Suppress mọi warning khi có critical | Cảnh báo độc lập và tín hiệu điều tra bị mất | Chỉ suppress target được xác định là triệu chứng phụ |
| Cho phép source cũng khớp target | Có thể tự ức chế hoặc tạo quan hệ khó hiểu | Tách rõ source/target matcher và kiểm tra overlap |
| Dùng silence dài hạn thay cho policy | Ngoại lệ tồn tại lâu và che sự cố mới | Silence hẹp, có hạn; dùng inhibition cho quan hệ phụ thuộc động |
| Cho rằng inhibited nghĩa là resolved | Người trực bỏ qua alert vẫn đang firing | Hiển thị rõ trạng thái inhibited và source liên quan |
| Chỉ đo số notification giảm | Có thể đã suppress nhầm tín hiệu quan trọng | Đo cả page bị bỏ lỡ, target critical và phản hồi của on-call |

## 15. Nguyên tắc cần ghi nhớ

- Inhibition suppress notification của target; không xóa alert và không làm target resolved.
- Phân biệt rõ source, target và label `equal` trước khi viết rule.
- Dùng root-cause alert ức chế trực tiếp từng symptom warning; tránh phụ thuộc vào chuỗi nhiều tầng hoặc vòng inhibition.
- Giới hạn phạm vi bằng `service`, `environment`, `region`, `cluster` theo ranh giới sự cố thực tế.
- Không suppress SLO critical, watchdog, telemetry-health hoặc cảnh báo độc lập nếu chúng vẫn yêu cầu hành động.
- Kiểm tra matcher chồng lấn và label thiếu/rỗng; không xem `equal` là cơ chế xác thực schema.
- Dùng silence cho ngoại lệ thủ công có thời hạn và lý do; không dùng thay cho inhibition policy.
- Kiểm thử source/target cùng phạm vi, khác phạm vi, missing labels, source resolved và nhiều nguyên nhân độc lập.
- Đo cả giảm notification lẫn khả năng giữ nguyên tín hiệu quan trọng trước khi triển khai.
