# Phân biệt gọi shutdown endpoint với cấu hình graceful shutdown của web server

Gọi `POST /actuator/shutdown` và đặt `server.shutdown=graceful` giải quyết hai phần khác nhau của quá trình dừng một ứng dụng Spring Boot. Endpoint là một cách yêu cầu ứng dụng đóng application context. Cấu hình graceful shutdown quy định cách embedded web server xử lý request khi context đang đóng.

Nếu chỉ bật endpoint, chưa thể kết luận mọi request đang chạy sẽ hoàn tất. Nếu chỉ cấu hình graceful shutdown, ứng dụng cũng không tự dừng khi chưa có tác nhân yêu cầu dừng. Hiểu sự khác nhau này giúp thiết kế rollout, quản lý readiness và chẩn đoán request bị ngắt lúc thay replica.

Bài này lấy ứng dụng đóng gói JAR với embedded web server và Spring Boot 3.5 làm mốc. Cần đối chiếu phiên bản, loại server và môi trường chạy trước khi áp dụng cho WAR trong container ngoài hoặc một dòng Spring Boot khác.

## 1. Ba lớp cần phối hợp khi dừng ứng dụng

```text
Tác nhân yêu cầu dừng
  - shutdown endpoint
  - tín hiệu dừng tiến trình phù hợp
  - mã quản lý vòng đời đóng context
           |
           v
Spring application context bắt đầu đóng
           |
           v
Chính sách dừng từng thành phần
  - web server ngừng nhận request mới và chờ request đang chạy
  - consumer hoặc executor dừng theo cơ chế riêng
  - bean và tài nguyên được đóng
           |
           v
Tiến trình kết thúc trong ngân sách của nền tảng
```

Ba câu hỏi phải được trả lời riêng:

1. **Ai bắt đầu dừng?** Một lệnh quản trị, nền tảng triển khai hay mã ứng dụng?
2. **Ứng dụng dừng như thế nào?** Có giai đoạn drain, giới hạn chờ và quản lý công việc nền không?
3. **Bên ngoài chờ được bao lâu?** Runtime, service manager hoặc orchestrator sẽ cưỡng bức dừng khi nào?

Một cấu hình đúng ở lớp giữa không cứu được quy trình bên ngoài kết thúc tiến trình quá sớm. Ngược lại, cho tiến trình một phút trước khi kill không tự làm web server biết cách drain nếu chính sách bên trong không phù hợp.

## 2. Shutdown endpoint là một tác nhân dừng

Actuator có endpoint `shutdown`, gọi bằng phương thức POST. Mục tiêu của nó là yêu cầu dừng ứng dụng, không phải chỉ đổi một health status hoặc tạm rút instance khỏi load balancer. [Spring Boot Actuator: Shutdown API](https://docs.spring.io/spring-boot/api/rest/actuator/shutdown.html).

```http
POST /actuator/shutdown
```

Một phản hồi có thể có thông báo:

```json
{
  "message": "Shutting down, bye..."
}
```

Phản hồi này không chứng minh tại thời điểm client đọc được nó rằng mọi request, thread và tài nguyên đã hoàn tất đóng. Quá trình dừng tiếp tục theo vòng đời của ứng dụng. Cũng không dùng việc client bị ngắt kết nối để khẳng định yêu cầu dừng chắc chắn chưa được thực hiện.

Endpoint chỉ tác động tới ứng dụng nhận lời gọi. Nó không tự xóa Deployment, giảm số replica mong muốn hoặc dừng các instance khác của service. Nếu nền tảng có chính sách khởi động lại, tiến trình vừa dừng có thể được chạy lại.

### Endpoint được tắt theo mặc định

Với Spring Boot 3.5, việc cho phép operation của endpoint và expose qua HTTP là hai lớp cấu hình. Ví dụ trong một môi trường quản trị có kiểm soát:

```yaml
management:
  endpoint:
    shutdown:
      access: unrestricted
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

`access: unrestricted` cho phép operation ở lớp Actuator; nó không có nghĩa bất kỳ người dùng mạng nào cũng nên được cấp quyền gọi. Spring Security, chính sách mạng và quyền quản trị vẫn cần được cấu hình riêng. Tài liệu Spring Boot cũng giới hạn shutdown endpoint cho kiểu đóng gói JAR. [Spring Boot: Endpoint Access](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.controlling-access).

Các phiên bản cũ có mô hình thuộc tính enablement khác. Không sao chép `management.endpoint.shutdown.enabled` từ một tài liệu khác rồi trộn với cấu hình access mà chưa đối chiếu phiên bản.

Nếu có giới hạn access toàn cục hoặc quy tắc exclude, việc thêm endpoint vào `include` có thể vẫn chưa đủ. Lỗi 401/403 còn có thể đến từ xác thực, phân quyền hoặc CSRF, không phải chính sách graceful shutdown.

## 3. Graceful shutdown là chính sách của web server

Cấu hình minh họa:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

Trong Spring Boot 3.5, graceful shutdown đã được bật mặc định cho các embedded server được hỗ trợ. Việc khai báo rõ trong ví dụ làm ý định cấu hình dễ thấy và tránh suy mặc định từ phiên bản khác. [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

Khi context đóng theo luồng lifecycle phù hợp, web server bước vào pha dừng có kiểm soát:

- Ngừng cho request mới được phục vụ theo cơ chế server.
- Cho request đã nằm trong phạm vi đang xử lý cơ hội hoàn tất trong khoảng chờ.
- Sau giới hạn chờ, tiếp tục tiến trình dừng; không chờ vô hạn cho mọi công việc.

Điều này không đồng nghĩa một request bất kỳ được bảo đảm trả thành công. Request vẫn có thể lỗi do database, timeout client, lỗi ứng dụng hoặc các ràng buộc khác trong lúc drain.

Để chọn dừng ngay ở lớp web server, có thể cấu hình:

```yaml
server:
  shutdown: immediate
```

`immediate` không có nghĩa xóa toàn bộ cơ chế đóng bean của Spring. Nó thay đổi chính sách dừng web server; vòng đời application context và các callback đóng tài nguyên vẫn là một phần cần xem xét.

## 4. Hai cấu hình độc lập kết hợp như thế nào?

| Shutdown endpoint | Chính sách web server | Ý nghĩa khi dừng |
|---|---|---|
| Không expose hoặc không cho phép | Graceful | Không gọi endpoint qua HTTP; vẫn có thể dừng có kiểm soát bằng tác nhân lifecycle phù hợp khác. |
| Cho phép và expose | Graceful | Lời gọi endpoint có thể bắt đầu đóng context; web server áp dụng drain theo cấu hình. |
| Cho phép và expose | Immediate | Lời gọi endpoint vẫn yêu cầu dừng ứng dụng; web server không áp dụng cùng giai đoạn chờ request như graceful. |
| Không expose hoặc không cho phép | Immediate | Cần tác nhân khác để dừng; chính sách web server vẫn là immediate. |

Từ bảng này có hai kết luận thực hành:

- Không cần mở shutdown endpoint chỉ để hưởng graceful shutdown khi triển khai bằng tín hiệu dừng được xử lý đúng.
- Không dùng kết quả gọi endpoint thành công như một bài kiểm tra đầy đủ của drain web server.

Ứng dụng không tự chờ cho đến khi không có traffic mới bắt đầu đóng chỉ vì có một endpoint mang tên shutdown. Nếu cần giai đoạn rút khỏi định tuyến trước khi đóng, đó là một phần quy trình vận hành phải được thiết kế.

## 5. Dừng bằng tín hiệu khác gọi endpoint ở điểm nào?

Một service manager hoặc orchestrator thường gửi tín hiệu dừng tới tiến trình. Với luồng dừng được runtime và Spring xử lý phù hợp, shutdown hook có thể dẫn tới đóng application context, rồi áp dụng cùng chính sách graceful của server.

Cần kiểm tra đường truyền tín hiệu thực tế:

- Tiến trình Java có nhận tín hiệu không?
- Có shell wrapper giữ tín hiệu mà không chuyển cho Java không?
- Công cụ IDE có đóng mềm hay kết thúc cưỡng bức không?
- Shutdown hook hoặc cơ chế lifecycle có bị tùy biến không?
- Nền tảng có chờ đủ lâu trước khi cưỡng bức kết thúc không?

Một tín hiệu kết thúc cưỡng bức không cho ứng dụng cơ hội chạy toàn bộ quy trình dừng. Vì vậy, cùng một bản build có thể drain đúng khi chạy JAR dưới một service manager nhưng bị ngắt ngay khi dùng nút stop của một công cụ khác.

Endpoint bổ sung một đường điều khiển HTTP có xác thực và quyền riêng. Nó không tự thay thế việc cấu hình tín hiệu, grace period hoặc chính sách restart của nền tảng.

## 6. Timeline minh họa với request đang chạy

Giả sử một request đã được server nhận và cần thêm tám giây để hoàn tất. Graceful shutdown có ngân sách chờ 20 giây:

```text
t = 0 s   Request A đang chạy
          Có tác nhân yêu cầu đóng context
                |
                v
          Web server bắt đầu graceful shutdown
          Không cho request mới tiếp tục được phục vụ như lúc chạy bình thường
                |
t = 8 s   Request A hoàn tất nếu những điều kiện còn lại cho phép
                |
                v
          Quá trình đóng tiếp tục
```

Ở ví dụ này, drain tạo cơ hội cho A hoàn tất. Nếu A cần 35 giây nhưng pha chỉ được chờ 20 giây, không được giả định Spring sẽ tự kéo dài ngân sách tới 35 giây.

Cũng không được diễn giải 20 giây như thời gian tối thiểu mà ứng dụng luôn phải ngủ trước khi dừng. Khi không còn request cần chờ và các điều kiện hoàn tất đã đạt, pha dừng có thể kết thúc sớm hơn.

Đối với request mới sau lúc bắt đầu drain, biểu hiện phía client phụ thuộc server và đường mạng. Có thể là từ chối ở tầng kết nối, phản hồi không phục vụ hoặc hành vi liên quan kết nối persistent. Không đặt tiêu chí chung rằng mọi server đều phải trả đúng HTTP 503 cho mọi request mới.

Cần kiểm tra riêng các dạng kết nối kéo dài như streaming, SSE hoặc WebSocket theo server và framework thực tế. Không suy hành vi của chúng từ một ví dụ HTTP request ngắn.

## 7. Readiness và loại instance khỏi đường nhận traffic

Graceful shutdown tập trung vào dừng server và request trong ứng dụng. Load balancer, ingress và service discovery nằm ngoài tiến trình, có lịch cập nhật riêng.

Một quy trình có thể cần phối hợp:

```text
Ngừng chọn instance cho request mới ở lớp định tuyến
                    |
                    v
Cho thay đổi định tuyến lan truyền theo cơ chế môi trường
                    |
                    v
Yêu cầu ứng dụng đóng
                    |
                    v
Drain request đã được nhận
                    |
                    v
Kết thúc tiến trình
```

Đây là mô hình phối hợp, không phải lời khẳng định mọi nền tảng thực hiện tuần tự giống sơ đồ. Một số thao tác có thể diễn ra đồng thời, và đường định tuyến có thể còn kết nối cũ.

Readiness giúp thông báo khả năng nhận traffic theo hợp đồng của ứng dụng. Nó không tự hủy tất cả request đang chạy. Ngược lại, đổi readiness sang không nhận traffic không tự đóng context hoặc dừng tiến trình.

Cần phân biệt:

| Tín hiệu hoặc thao tác | Điều nó nói hoặc làm |
|---|---|
| Readiness không sẵn sàng | Instance không nên được chọn để nhận traffic mới theo cơ chế nền tảng. |
| Graceful web shutdown | Server đang dừng nhận mới và chờ phần đang xử lý theo chính sách. |
| Liveness không khỏe | Nền tảng có thể cân nhắc restart theo chính sách; đây không phải công tắc drain mặc định. |
| POST shutdown | Yêu cầu ứng dụng nhận lời gọi bắt đầu dừng. |

Không làm liveness thất bại có chủ đích chỉ để rút traffic nếu mục tiêu thực sự là một quy trình drain. Việc đó có thể kích hoạt đường restart với thời hạn và tác động không như mong muốn.

## 8. Timeout theo phase không phải deadline của toàn bộ tiến trình

Tên `spring.lifecycle.timeout-per-shutdown-phase` rất quan trọng: cấu hình liên quan thời gian chờ theo phase của lifecycle. Nó không tự đặt một trần cứng cho mọi callback, mọi phase và toàn bộ thời gian tiến trình tồn tại.

Ví dụ, ứng dụng có thể cần:

```text
Giai đoạn web server drain
+ các phase dừng component khác
+ callback destroy hoặc đóng tài nguyên
+ phần cleanup bổ sung của tiến trình
```

Nếu có nhiều phase phải chờ, tổng thời gian có thể lớn hơn giá trị của một phase. Một callback đóng tùy biến bị block cũng không nhất thiết được giới hạn theo cách người vận hành mong đợi chỉ nhờ thuộc tính này.

Trong `SmartLifecycle`, callback của `stop(Runnable)` cần được gọi khi thành phần đã dừng thật để lifecycle processor biết có thể tiếp tục. Quản lý callback sai có thể gây chờ đến timeout hoặc báo hoàn tất sớm trong khi công việc còn chạy. [Spring Framework: SmartLifecycle](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html).

Vì vậy, xác định deadline toàn tiến trình ở lớp nền tảng, rồi dành ngân sách có khoảng dự phòng cho từng phần bên trong. Không đặt cùng một giá trị ở mọi lớp rồi mặc định chúng bắt đầu và kết thúc cùng thời điểm.

## 9. Phối hợp với Kubernetes hoặc runtime tương tự

Kubernetes thường yêu cầu runtime dừng container bằng TERM theo hợp đồng tín hiệu hiện có, rồi cưỡng bức kết thúc nếu quá grace period. Một `preStop` hook, nếu được cấu hình, dùng chung ngân sách thời gian chấm dứt với phần dừng container; nó không được cộng miễn phí bên ngoài ngân sách. [Kubernetes: Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/), [Kubernetes: Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

Một ví dụ ngân sách minh họa:

```text
Ngân sách dừng tổng:                60 giây
Khoảng điều phối trước lúc TERM:     5 giây dự kiến
Khoảng chờ web drain:               20 giây
Các phase và cleanup còn lại:       cần đo thực tế
Phần dự phòng:                      phải còn đủ
```

Không dùng ví dụ này như một cấu hình tối ưu cho mọi dịch vụ. Nếu các phase khác cộng dồn đáng kể, 60 giây có thể vẫn không đủ. Nếu hệ thống chỉ có request ngắn và cleanup nhẹ, cần tránh giữ một cửa sổ dài vô ích.

Một mẫu cấu hình Pod chỉ biểu thị deadline tổng:

```yaml
spec:
  terminationGracePeriodSeconds: 60
```

Thuộc tính này không bật graceful shutdown của Spring Boot và không tự quy định cách web server xử lý request. Nó cần được phối hợp với cấu hình ứng dụng cùng đường tín hiệu.

Không cần thêm `preStop` gọi shutdown endpoint nếu nền tảng đã gửi tín hiệu đúng và quy trình không cần đường HTTP này. Nếu có lý do dùng hook, phải xác định nó gọi đúng instance, có quyền, có timeout và không vô tình làm phần chờ trước TERM tiêu hết ngân sách.

Tránh gọi qua một service cân bằng tải khi mục tiêu là dừng chính pod hiện tại: lời gọi có thể đến một replica khác. Đường điều khiển instance phải có danh tính rõ ràng.

## 10. Công việc nền không tự được bảo vệ bởi web drain

Một request có thể gửi tác vụ vào executor rồi trả HTTP 202. Khi response đã hoàn tất, công việc nền còn lại không tự trở thành request đang được web server drain.

Tương tự, ứng dụng có thể có:

- Message consumer đang xử lý bản tin.
- Scheduler đang chạy job.
- Executor có tác vụ đang chờ và đang chạy.
- Lô dữ liệu chưa flush.
- Transaction hoặc tài nguyên ngoài đang được sử dụng.

Những thành phần này cần hợp đồng dừng riêng: ngừng nhận công việc mới, chờ hoặc trả lại phần chưa hoàn tất, giới hạn thời gian và đóng dependency đúng thứ tự. Có thể dùng cơ chế lifecycle của framework và thư viện tương ứng thay vì một vòng chờ tùy tiện trong callback đóng.

`@PreDestroy` không phải callback được gọi cho từng request đang chạy. Nó gắn với vòng đời bean. Chờ quá lâu hoặc đóng tài nguyên dùng chung quá sớm trong callback có thể ảnh hưởng những thành phần khác đang cố hoàn tất.

Graceful shutdown cũng không tự tạo bảo đảm exactly-once. Một client không nhận được response sau khi giao dịch đã commit có thể thử lại. Tính idempotent, cơ chế ack và lưu trạng thái nghiệp vụ vẫn cần được thiết kế theo use case.

## 11. Kiểm tra quy trình dừng có kiểm soát

Thực hiện trên môi trường phát triển hoặc staging có thể dừng và khởi động lại. Mục tiêu là kiểm tra hành vi, không chỉ kiểm tra một lời gọi trả JSON.

### Kịch bản A: không mở shutdown endpoint

1. Cấu hình web graceful và timeout rõ ràng.
2. Tạo một request có thời gian xử lý đã biết, nhỏ hơn khoảng chờ.
3. Khi request đang chạy, dùng cơ chế dừng mềm của môi trường.
4. Quan sát request có hoàn tất, server xử lý request mới ra sao và tiến trình kết thúc lúc nào.

Kịch bản này chứng minh đường tín hiệu và chính sách web có thể hoạt động mà không cần endpoint HTTP shutdown.

### Kịch bản B: dùng shutdown endpoint có quyền

1. Chỉ bật và expose endpoint trên môi trường kiểm tra có bảo vệ.
2. Tạo request dài vừa phải ở cổng ứng dụng.
3. Gửi POST tới đúng instance qua đường quản trị đã định.
4. Quan sát cả phản hồi của lệnh, request đang chạy, log lifecycle và thời điểm tiến trình kết thúc.

Nếu quản trị chạy trên port khác, không suy rằng kết quả ở port quản trị tự mô tả đầy đủ admission và drain của cổng ứng dụng. Cần kiểm tra đúng luồng người dùng.

### Kịch bản C: vượt ngân sách

Tạo một công việc dài hơn khoảng chờ trong điều kiện có kiểm soát. Quan sát hệ thống tiến tới dừng sau timeout thế nào, client nhận gì và trạng thái công việc có được xử lý theo hợp đồng không.

Không đặt kỳ vọng chung rằng mọi tác vụ Java đều bị ngắt ngay đúng giây timeout. Điều cần kiểm tra là hành vi thực tế của server, component và deadline bên ngoài.

### Kịch bản D: đường dừng cưỡng bức

So sánh với một tình huống tiến trình không có cơ hội cleanup trong môi trường cô lập. Kết quả giúp xác định giới hạn của graceful, nhưng không dùng đường cưỡng bức làm thao tác rollout thường lệ khi mục tiêu là drain.

Với mỗi kịch bản, ghi lại thời điểm bắt đầu dừng, số request đang chạy, kết quả response, thời gian kết thúc và lý do exit do nền tảng báo.

## 12. Dữ liệu cần quan sát khi request bị ngắt lúc deploy

| Dữ liệu | Câu hỏi cần trả lời |
|---|---|
| Log bắt đầu và kết thúc graceful | Pha dừng đã được thực hiện chưa, có hết thời gian chờ không? |
| Thời điểm tín hiệu và tiến trình exit | Java được chờ bao lâu, có dấu hiệu bị cưỡng bức không? |
| Request đang hoạt động và độ trễ | Còn công việc nào tại thời điểm dừng? |
| Log client, proxy hoặc ingress | Lỗi đến từ server, kết nối bị đóng hay timeout ở lớp khác? |
| Trạng thái readiness và định tuyến | Traffic mới có còn được gửi tới instance đang dừng không? |
| Executor hoặc consumer | Công việc ngoài HTTP đã dừng theo hợp đồng chưa? |
| Database hoặc hệ thống đích | Giao dịch đã commit, rollback hay còn chưa xác định? |

Scrape metrics cũng có thể ngừng khi ứng dụng đóng. Không có sample cuối không tự chứng minh số request đang hoạt động đã về 0. Kết hợp log, thông tin client và dữ liệu nền tảng khi điều tra phần cuối vòng đời.

Nếu shutdown kéo dài, thread dump trong lúc tiến trình còn sống có thể giúp tìm callback, lock hoặc I/O đang giữ quá trình đóng. Thu thập qua đường quản trị được phép; đừng giả định endpoint còn phục vụ xuyên suốt mọi phase.

## 13. Những lỗi diễn giải thường gặp

| Kết luận vội | Cách hiểu phù hợp |
|---|---|
| “POST shutdown trả thành công nên mọi request đã xong.” | Lệnh đã nhận không chứng minh toàn bộ quá trình đóng đã hoàn tất. |
| “Có server.shutdown=graceful nên không bao giờ mất request.” | Đây là cơ hội hoàn tất có thời hạn; còn timeout, lỗi và deadline bên ngoài. |
| “Muốn graceful bắt buộc phải mở endpoint shutdown.” | Một tác nhân lifecycle khác có thể bắt đầu cùng quá trình đóng context. |
| “Không cần cấu hình tín hiệu vì đã đặt timeout.” | Không nhận được luồng dừng mềm thì chính sách bên trong có thể không chạy. |
| “Timeout 20 giây là tiến trình chắc chắn kết thúc sau 20 giây.” | Đây là timeout theo phase; các phần khác có vòng đời và thời gian riêng. |
| “Đổi readiness là đã dừng ứng dụng.” | Đó là tín hiệu nhận traffic; context và tiến trình có thể vẫn chạy. |
| “Graceful HTTP sẽ chờ cả queue nền.” | Queue và tác vụ không còn nằm trong request cần cơ chế dừng riêng. |
| “Endpoint dừng pod nên Kubernetes sẽ giảm replica.” | Chính sách điều phối có thể chạy lại tiến trình hoặc tạo replica thay thế. |
| “Mọi server trả 503 khi drain.” | Hành vi nhận kết nối và request mới phụ thuộc server, giao thức và kết nối. |

## 14. Tự kiểm tra cách hiểu

**Ứng dụng không expose shutdown endpoint nhưng đặt graceful. Khi dừng bằng tín hiệu được xử lý đúng, nó có thể drain request không?**

Có. Endpoint không phải điều kiện bắt buộc của chính sách graceful web server.

**Ứng dụng expose shutdown endpoint nhưng đặt immediate. POST có tự chuyển chính sách sang graceful không?**

Không. Endpoint yêu cầu đóng ứng dụng; chính sách web server vẫn phải được đánh giá theo cấu hình thực tế.

**Khoảng chờ là 20 giây nhưng runtime kill sau 10 giây. Có thể dựa vào 20 giây để bảo đảm request 15 giây hoàn tất không?**

Không. Deadline bên ngoài có thể kết thúc tiến trình trước khi ngân sách nội bộ được sử dụng hết.

**Vì sao không nên dùng endpoint service cân bằng tải để dừng một replica cụ thể?**

Vì request quản trị có thể được chuyển tới replica khác. Cần một đường điều khiển xác định đúng instance muốn dừng.

**Request đã trả 202 và còn tác vụ nền. Web graceful có mặc định chờ tác vụ đó không?**

Không. Cần quản lý vòng đời executor hoặc hệ thống công việc, bao gồm ngừng nhận mới, chờ, hủy hoặc bàn giao theo hợp đồng.

**Điều gì cho thấy một quy trình dừng đáng tin cậy?**

Tác nhân dừng đến đúng tiến trình, traffic mới được điều phối phù hợp, công việc đang chạy được xử lý trong ngân sách, tài nguyên đóng đúng và kết quả cuối có thể quan sát. Một phản hồi từ endpoint chỉ là một phần bằng chứng.

Trong Spring Boot Actuator, hãy xem shutdown endpoint là đường điều khiển và graceful shutdown là chính sách xử lý lúc đóng. Phối hợp hai phần này với readiness, công việc nền và deadline của nền tảng giúp quy trình deploy có hành vi rõ ràng thay vì dựa vào tên của một endpoint.