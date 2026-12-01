# Hiểu shadow traffic và cơ chế gửi bản sao yêu cầu tới phiên bản thử nghiệm

**Shadow traffic** (lưu lượng bóng) là kỹ thuật sao chép một phần request đang đi tới phiên bản production rồi gửi bản sao tới một phiên bản thử nghiệm. Phiên bản production tiếp tục xử lý request và trả response cho người dùng; response từ phiên bản shadow bị bỏ qua, không thay thế response thật. Nhờ vậy, đội vận hành có thể quan sát cách phiên bản mới xử lý dữ liệu và tải gần với production mà không đưa kết quả của nó vào luồng phục vụ người dùng.

Bài học này thuộc chương **Sao chép lưu lượng** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Nội dung giúp người học hiểu request mirroring, phân biệt shadow traffic với Canary và A/B testing, lựa chọn điểm sao chép, bảo vệ dữ liệu và ngăn side effect, triển khai trên Kubernetes/service mesh hoặc reverse proxy, rồi đánh giá kết quả trước khi quyết định phát hành.

## 1. Shadow traffic hoạt động như thế nào?

Trong request mirroring, router hoặc proxy tạo một bản sao của request và gửi bản sao đó tới backend shadow. Request gốc vẫn đi tới backend stable theo tuyến bình thường.

```text
                         Client
                           |
                           v
                      Gateway / Proxy
                           |
                 +---------+----------+
                 |                    |
             Request gốc          Bản sao request
                 |                    |
                 v                    v
             Stable v1             Shadow v2
                 |                    |
                 v                    v
          Response cho client    Response bị bỏ qua
                                      |
                                      v
                              Log / Metric / Compare
```

Ví dụ, `checkout-api:v1` nhận request xem phí vận chuyển. Gateway chuyển request gốc tới `v1` và đồng thời gửi bản sao tới `v2`. Người dùng vẫn nhận kết quả từ `v1`; `v2` xử lý bản sao và ghi metric hoặc kết quả so sánh vào một nơi quan sát riêng. Nếu `v2` lỗi hoặc chậm, response lỗi của nó không được trả về client qua luồng mirror.

Shadow traffic hữu ích để kiểm tra:

- Phiên bản mới có parse được payload production và xử lý các trường hợp dữ liệu thực tế không.
- Truy vấn, thuật toán hoặc logic mới có tạo kết quả khác biệt so với phiên bản hiện tại không.
- Hiệu năng, CPU, RAM, connection pool và độ trễ của bản mới dưới tải gần thực tế.
- Khả năng tương thích với API, message schema, dữ liệu cũ và các trường hợp biên.
- Hành vi của hệ thống với những request khó tái tạo bằng bộ dữ liệu kiểm thử thủ công.

Mirroring không chứng minh mọi hành vi production đều an toàn. Response shadow thường không được dùng để trả lời client; vì vậy cần một cơ chế riêng để thu thập và so sánh kết quả. Ngoài ra, bản sao request có thể tạo tác động phụ nếu ứng dụng shadow ghi database, gửi thông báo hoặc gọi dịch vụ bên ngoài.

## 2. Luồng request gốc và request shadow

Một triển khai thường có các bước sau:

1. Client gửi request tới địa chỉ production.
2. Gateway/proxy chuyển request gốc tới stable backend.
3. Thành phần mirror tạo một bản sao theo tỷ lệ hoặc điều kiện đã cấu hình.
4. Bản sao được chuyển tới shadow backend; có thể thêm metadata để nhận diện đây là request mirror.
5. Stable xử lý request và trả response cho client theo luồng bình thường.
6. Shadow xử lý bản sao; response của nó không được dùng làm response production.
7. Metric, log, trace hoặc kết quả tính toán được thu thập để so sánh hai phiên bản.

Điểm cần phân biệt là **bỏ qua response** không có nghĩa **bỏ qua xử lý**. Shadow backend vẫn tiêu thụ CPU, RAM, kết nối database và có thể thực hiện các thao tác ghi. Nếu request chứa lệnh tạo đơn, thanh toán hoặc gửi email, bản sao có thể thực hiện hành động lần thứ hai trừ khi đã được thiết kế để ngăn việc đó.

### Mirroring đồng bộ hay bất đồng bộ?

Nhiều proxy gửi mirror theo cơ chế không chờ response shadow trước khi trả response gốc. Điều này giảm ảnh hưởng trực tiếp tới latency của client, nhưng không bảo đảm shadow nhận đủ request: backend shadow quá tải, mạng lỗi hoặc giới hạn hàng đợi có thể làm mất bản sao. Một số cách triển khai có thể đọc hoặc buffer request body trước khi gửi tiếp, nên vẫn có thể ảnh hưởng bộ nhớ, I/O và thời gian xử lý ở proxy.

Không giả định mọi nền tảng có cùng semantics. Cần kiểm tra implementation về thời điểm sao chép, cách xử lý body, timeout, retry, sampling, giới hạn payload và hành vi khi shadow không healthy.

## 3. Phân biệt Shadow Traffic, Canary, Blue-Green và A/B Testing

Các kỹ thuật đều có thể chạy phiên bản mới bên cạnh phiên bản hiện tại, nhưng response và mục tiêu khác nhau.

| Kỹ thuật | Request tới phiên bản mới | Response dùng cho người dùng? | Mục tiêu |
| --- | --- | --- | --- |
| **Shadow traffic** | Bản sao request được gửi tới phiên bản thử nghiệm | Không; response shadow bị bỏ qua | Quan sát hành vi và so sánh mà không đổi response production |
| **Canary** | Một phần request thật được định tuyến tới phiên bản mới | Có; client nhận response từ phiên bản mới | Đánh giá bản phát hành trên một phần người dùng/traffic |
| **Blue-Green** | Traffic được chuyển từ môi trường Blue sang Green | Có; Green trả response production sau cutover | Chuyển môi trường sau khi kiểm tra Green |
| **A/B Testing** | Người dùng được chia vào các biến thể theo thiết kế thử nghiệm | Có; mỗi nhóm nhận trải nghiệm của biến thể được gán | Đo tác động tới hành vi hoặc kết quả sản phẩm |

Shadow traffic phù hợp khi nhóm muốn quan sát bản mới nhưng chưa muốn để response của nó ảnh hưởng tới người dùng. Canary phù hợp khi cần xác nhận cả response và hành trình thật của một nhóm người dùng. A/B testing thường cần giả thuyết, cách phân nhóm và phương pháp phân tích kết quả; shadowing không tự tạo ra một thử nghiệm A/B hợp lệ.

Một nhóm có thể dùng shadow traffic trước, sau đó Canary, rồi mới promote toàn bộ. Ví dụ, shadow kiểm tra khả năng xử lý payload và tải; Canary xác nhận response mới trong phạm vi nhỏ; cuối cùng rollout/Blue-Green đưa bản mới thành phiên bản chính.

## 4. Chọn điểm sao chép request

Điểm mirror nên nằm ở nơi có thể quan sát và kiểm soát request path, nhưng không làm tăng rủi ro cho luồng production.

| Điểm mirror | Cách hoạt động | Khi phù hợp | Điều cần kiểm tra |
| --- | --- | --- | --- |
| API Gateway / Cloud Load Balancer | Sao chép request trước khi gửi tới backend | Nhiều client đi qua một điểm vào tập trung | Hỗ trợ body, sampling, timeout và chính sách dữ liệu của provider |
| Ingress / Gateway API controller | Mirror request tại tầng vào cluster | Dịch vụ chạy Kubernetes và controller có hỗ trợ | API/feature support, trạng thái route và giới hạn implementation |
| Service mesh sidecar / waypoint | Proxy trong mesh sao chép request tới destination shadow | Microservices cần mirror theo service hoặc route | Control plane, data plane, mTLS, header và telemetry |
| Reverse proxy | Cấu hình mirror subrequest tới upstream riêng | Nhóm tự vận hành NGINX/Envoy/HAProxy hoặc proxy tương đương | Buffer body, reload, bảo mật upstream và hành vi khi shadow lỗi |
| Ứng dụng | Code chủ động gửi bản sao tới worker hoặc endpoint shadow | Cần lọc/biến đổi payload theo nghiệp vụ | Tránh ảnh hưởng latency, tránh lặp side effect và quản lý retry |

Ưu tiên mirror ở một điểm có thể kiểm soát phạm vi và quan sát được cả request gốc lẫn bản sao. Nếu có nhiều ingress hoặc đường gọi nội bộ đi vòng qua gateway, một điểm mirror duy nhất có thể không bao phủ toàn bộ lưu lượng. Ngược lại, mirror ở nhiều lớp có thể sao chép trùng một request; cần xác định rõ request nào đã được mirror và dùng correlation ID để phát hiện bản sao lặp.

## 5. Sao chép một phần lưu lượng

Không nhất thiết gửi 100% request production tới shadow. Tỷ lệ mirror cần dựa trên mục tiêu kiểm tra, tải của phiên bản thử nghiệm và chi phí hạ tầng.

| Tỷ lệ mirror minh họa | Mục tiêu | Khi cần thận trọng |
| ---: | --- | --- |
| 1% | Kiểm tra kết nối, parse payload và luồng cơ bản | Lưu lượng thấp có thể chưa đủ mẫu |
| 5–10% | Quan sát nhiều loại request và dữ liệu hơn | Cần đo capacity và side effect trước khi tăng |
| 25–50% | Kiểm tra tải đáng kể hoặc luồng ít xuất hiện | Tài nguyên shadow có thể tăng gần tương ứng với lượng request sao chép |
| 100% | Đánh giá gần toàn bộ phân bố traffic | Có thể gần như nhân đôi một phần tải xử lý và tạo rủi ro dữ liệu nếu chưa cô lập |

Tỷ lệ mirror thường là sampling theo request hoặc cơ chế cụ thể của proxy, không phải cam kết mọi loại request đều được lấy mẫu đồng đều. Cần kiểm tra phân bố theo method, path, tenant, khu vực, kích thước body và loại giao dịch. Nếu chỉ mirror 5% tổng request nhưng toàn bộ request thanh toán hiếm khi được chọn, nhóm có thể bỏ sót luồng quan trọng.

Có thể kết hợp tỷ lệ với điều kiện lọc, ví dụ chỉ mirror `GET /checkout/quote` hoặc chỉ lấy request có tenant thuộc nhóm thử nghiệm. Với request ghi, chỉ mirror khi đã có cơ chế ngăn tác động phụ hoặc dùng môi trường dữ liệu tách biệt.

## 6. Ngăn side effect khi replay request

Đây là điều kiện quan trọng nhất khi đưa bản sao production tới một ứng dụng thử nghiệm. Request mirror thường giữ method, path, header và có thể cả body. Nếu shadow thực hiện hành vi giống production, một request có thể gây ra hai lần ghi hoặc hai lần gọi hệ thống ngoài.

Ví dụ rủi ro:

- `POST /orders` tạo thêm một đơn hàng thứ hai.
- Endpoint thanh toán gọi nhà cung cấp và charge tiền lần nữa.
- Service gửi hai email hoặc hai SMS cho cùng một người.
- Worker phát event mới khiến consumer thực hiện thao tác trùng.
- Webhook bị gửi lại tới đối tác.
- Shadow ghi vào database production, làm sai dữ liệu hoặc ảnh hưởng truy vấn thật.

Các biện pháp giảm rủi ro:

1. **Read-only mode:** cấu hình ứng dụng shadow chỉ đọc hoặc chặn các thao tác ghi ở tầng ứng dụng/database.
2. **Tách dữ liệu:** dùng database, cache, queue, object storage và search index riêng cho shadow.
3. **Chặn egress:** ngăn shadow gọi payment gateway, email/SMS provider, webhook hoặc API đối tác production.
4. **Giả lập dependency:** dùng sandbox hoặc mock cho các dịch vụ có side effect.
5. **Idempotency:** nếu cần thử luồng ghi, dùng khóa idempotency và namespace riêng; không dựa vào đó như biện pháp duy nhất khi hai môi trường dùng chung dữ liệu.
6. **Loại request nguy hiểm:** lọc method/path hoặc nhóm giao dịch không phù hợp trước khi mirror.
7. **Metadata shadow:** gắn cờ nội bộ để ứng dụng biết request là bản sao và chuyển sang chế độ không phát sinh side effect.

Không chỉ thêm header `X-Shadow-Request: true` rồi coi như đã an toàn. Ứng dụng phải kiểm tra header đó qua một đường vào tin cậy, header client không được phép giả mạo và mọi đường ghi/call-out phải thực sự tuân theo chế độ shadow. Nếu shadow có quyền ghi vào cùng database production, một lỗi trong code có thể vẫn gây hỏng dữ liệu.

## 7. Bảo vệ dữ liệu và thông tin xác thực

Request production có thể chứa thông tin cá nhân, token, cookie, địa chỉ, dữ liệu thanh toán hoặc thông tin kinh doanh nhạy cảm. Sao chép request cũng là sao chép dữ liệu; nhóm phải xác định dữ liệu nào được phép đưa sang môi trường thử nghiệm.

Trước khi bật mirror:

- Chỉ lấy các field cần cho mục tiêu kiểm tra; loại bỏ hoặc mask dữ liệu không cần thiết.
- Thay token/cookie production bằng credential dành riêng cho shadow hoặc xóa chúng nếu không cần xác thực downstream.
- Tokenize hoặc tạo dữ liệu tổng hợp cho email, số điện thoại, địa chỉ, mã khách hàng và thông tin định danh.
- Dùng kênh mã hóa và xác thực giữa proxy với shadow backend.
- Hạn chế quyền đọc log, trace, payload và kho dữ liệu shadow.
- Đặt retention ngắn phù hợp, có cơ chế xóa và audit.
- Không ghi body, Authorization header hoặc cookie thô vào log nếu không có lý do và quyền phù hợp.

Không chuyển tiếp nguyên trạng header `Authorization`, cookie phiên hoặc credential của đối tác tới shadow theo mặc định. Nếu phiên bản thử nghiệm cần xác thực dependency, cấp credential riêng có quyền tối thiểu và chỉ truy cập sandbox. Đảm bảo request mirror không vượt qua network boundary hoặc policy của môi trường thử nghiệm.

## 8. So sánh kết quả giữa stable và shadow

Vì response shadow không được trả về client, nhóm cần cách thu thập kết quả để đánh giá. Có thể dùng log có cấu trúc, metric, trace, bảng so sánh hoặc một comparison worker.

Một quy trình so sánh có thể là:

1. Gắn `trace_id` hoặc `correlation_id` chung cho request gốc và bản sao.
2. Gắn `release_id`, `backend_role=stable|shadow` và `mirror_sample` vào telemetry.
3. Thu thập status, latency, exception và các kết quả nghiệp vụ đã được chuẩn hóa.
4. Chuẩn hóa những khác biệt không có ý nghĩa như timestamp, request ID nội bộ hoặc thứ tự field không ổn định.
5. So sánh các giá trị quan trọng, ví dụ phí vận chuyển, thuế, trạng thái eligibility hoặc quyết định định tuyến.
6. Phân loại chênh lệch: khác biệt dự kiến, khác biệt do dữ liệu, lỗi thực thi hoặc lỗi logic.
7. Lưu kết quả theo phiên bản và nhóm request để có thể tái hiện điều kiện gây lỗi.

Ví dụ bảng so sánh:

| Request ID | Kết quả stable | Kết quả shadow | Đánh giá |
| --- | --- | --- | --- |
| `req-001` | Phí 25.000 VND | Phí 25.000 VND | Khớp |
| `req-002` | Phí 0 VND do miễn phí | Phí 15.000 VND | Cần điều tra rule miễn phí |
| `req-003` | HTTP 200 | HTTP 500 | Shadow lỗi xử lý |
| `req-004` | Thời gian 80 ms | Thời gian 145 ms | Chênh lệch hiệu năng cần đánh giá |

Không so sánh response thô một cách máy móc. Một số field thay đổi theo thời gian, random ID, thứ tự kết quả hoặc dữ liệu không đồng bộ. Cần định nghĩa trước trường nào phải khớp chính xác, trường nào có tolerance và trường nào được bỏ qua. Không lưu payload nhạy cảm chỉ để phục vụ so sánh; ưu tiên lưu giá trị đã chuẩn hóa hoặc fingerprint an toàn.

## 9. Cấu hình mirroring trên service mesh với Istio

Istio `VirtualService` hỗ trợ mirror request tới một destination. Ví dụ dưới đây định tuyến request gốc tới stable và mirror 10% request tới Service shadow:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout
  namespace: checkout
spec:
  hosts:
    - checkout.example.com
  http:
    - route:
        - destination:
            host: checkout-stable
            port:
              number: 80
          weight: 100
      mirror:
        host: checkout-shadow
      mirrorPercentage:
        value: 10.0
```

Đây là cấu hình minh họa cho cluster đã cài Istio và có các Service tương ứng. Cần xác minh phiên bản Istio, API resource, host/port, namespace, gateway và policy thực tế. `mirrorPercentage` giới hạn tỷ lệ request được mirror; response từ destination mirror không được dùng thay response của route chính. Hành vi cụ thể về header, body và sampling cần kiểm tra theo phiên bản đang chạy.

Trước khi áp dụng, cấu hình `checkout-shadow` ở chế độ an toàn: không ghi vào dữ liệu production, không gọi hệ thống thanh toán/email/webhook thật và chỉ nhận request từ proxy/mesh được phép. Dùng metric phân biệt `checkout-stable` và `checkout-shadow` để xác nhận tỷ lệ mirror thực tế.

Kiểm tra tài nguyên và telemetry trong cluster:

```bash
kubectl get virtualservice checkout -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api -L version
kubectl get service checkout-stable checkout-shadow -n checkout
```

Tên label và tài nguyên phải khớp cấu hình của cluster. `kubectl get` xác nhận resource tồn tại; nó không chứng minh proxy đã nhận cấu hình hoặc request đã được mirror. Cần xem trạng thái proxy/config của Istio và metric request tại shadow backend.

## 10. Cấu hình mirroring bằng NGINX

NGINX có module `ngx_http_mirror_module` để tạo subrequest mirror. Ví dụ đơn giản:

```nginx
location / {
    mirror /mirror;
    mirror_request_body on;

    proxy_pass http://checkout_stable;
}

location = /mirror {
    internal;
    proxy_pass http://checkout_shadow$request_uri;
    proxy_set_header Host $host;
    proxy_set_header X-Shadow-Request "true";
    proxy_set_header X-Original-URI $request_uri;
}
```

Ví dụ giả định các upstream `checkout_stable` và `checkout_shadow` đã được định nghĩa trong ngữ cảnh `http`. `mirror /mirror` tạo subrequest nội bộ; response subrequest không được dùng làm response của request chính. `mirror_request_body on` cho phép đưa body vào subrequest, nhưng có thể khiến NGINX đọc/buffer request body trước khi chuyển tiếp, ảnh hưởng bộ nhớ, I/O và latency.

Trước khi dùng production, kiểm tra module có được build/load, cấu hình `proxy_pass` có giữ đúng URI, timeout và buffering phù hợp, đồng thời xác minh shadow không thực hiện side effect. Chạy `nginx -t` trước reload và quan sát log/metric ở cả hai upstream. Cấu hình thực tế có thể cần điều chỉnh URI, header và phương thức mirror theo phiên bản NGINX và topology.

## 11. Giới hạn của Kubernetes Gateway API và Service

Kubernetes Service thông thường chọn endpoint theo selector; nó không tự sao chép một request tới hai Service. Gateway API có các filter và tính năng phụ thuộc phiên bản/controller; không phải mọi implementation đều hỗ trợ request mirroring giống nhau.

Khi chọn Gateway API hoặc ingress controller, cần kiểm tra:

- Controller có hỗ trợ request mirror/filter tương ứng không.
- API version và feature support ở cluster hiện tại.
- Tỷ lệ mirror, body size, method/path filter và timeout.
- Response mirror có bị loại khỏi response client theo đúng semantics không.
- Cấu hình được controller chấp nhận và data plane đã nhận chưa.
- Cách đo số request gốc và số bản sao đã tới shadow.

Nếu controller không hỗ trợ, có thể dùng service mesh hoặc reverse proxy có tính năng mirror. Không cố mô phỏng mirroring bằng cách thêm cả stable và shadow vào selector của một Service; cách đó sẽ phân phối request gốc giữa hai backend thay vì gửi một bản sao, làm thay đổi response production và biến hành vi thành load balancing/Canary.

## 12. Quản lý tải và độ trung thực của phép thử

Shadow traffic tiêu thụ tài nguyên bổ sung. Nếu mirror 100% request, hệ thống có thể gần như tăng gấp đôi số lần xử lý ở tầng ứng dụng, nhưng mức tăng thực tế phụ thuộc body, cache, database, tác vụ nền và tỷ lệ request được lọc.

Để giữ phép thử an toàn và có ý nghĩa:

- Bắt đầu ở tỷ lệ thấp và tăng theo năng lực đã đo.
- Đặt CPU/memory requests/limits và quota cho shadow workload.
- Theo dõi queue, connection pool, database load và egress riêng.
- Giới hạn concurrency hoặc rate ở shadow backend nếu có thể.
- Dùng sampling theo route/tenant để ưu tiên các luồng cần đánh giá.
- Không để shadow tranh chấp tài nguyên production đến mức làm giảm SLO của stable.
- Kiểm tra request body lớn, upload, streaming và timeout vì chúng có thể làm tăng chi phí sao chép.

Shadow traffic cũng không phải lúc nào tái tạo được điều kiện thật. Nếu shadow dùng database khác, cache lạnh, dependency giả lập hoặc dữ liệu đã mask, kết quả hiệu năng và logic có thể khác production. Hãy ghi rõ phần nào được tái tạo, phần nào bị thay thế và những kết luận nào bị giới hạn bởi môi trường shadow.

## 13. Quan sát và tiêu chí đánh giá shadow

Một dashboard shadow nên có các nhóm chỉ số riêng:

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Độ phủ mirror | Số request gốc, số bản sao, tỷ lệ theo route/method | Shadow đã nhận đúng loại request cần đánh giá chưa? |
| Chất lượng xử lý | Status, exception, parse error, timeout | Phiên bản mới xử lý payload production thành công không? |
| Tương đương logic | Tỷ lệ kết quả khớp, loại và mức chênh lệch | Khác biệt nào là dự kiến, khác biệt nào là bug? |
| Hiệu năng | p50/p95/p99, CPU, RAM, queue lag | Shadow có xử lý được tải mục tiêu không? |
| Tài nguyên production | Latency/error của stable, proxy CPU/memory | Việc mirror có làm ảnh hưởng dịch vụ chính không? |
| Side effect | Số lần ghi, event, call-out bị chặn | Chế độ shadow có thực sự không gây tác động ngoài ý muốn không? |
| Bảo vệ dữ liệu | Payload bị mask, access log, retention | Dữ liệu được xử lý theo chính sách đã duyệt không? |

Trước khi bật mirror, xác định thời gian chạy, số mẫu tối thiểu, luồng quan trọng và điều kiện dừng. Dừng hoặc giảm tỷ lệ ngay nếu proxy quá tải, stable bị tăng latency, shadow gây side effect hoặc dữ liệu nhạy cảm bị chuyển sai phạm vi.

## 14. Thực hành: mirror request tới phiên bản thử nghiệm

**Bối cảnh:** `checkout-api:v1` đang phục vụ production. Nhóm chuẩn bị `v2` với thuật toán tính phí mới. Môi trường có Kubernetes và Istio; nhóm muốn gửi 10% request xem phí tới `v2` để so sánh kết quả, trong khi người dùng tiếp tục nhận response từ `v1`.

### Phần A — Chuẩn bị shadow backend

1. Tạo Deployment/Service riêng cho `checkout-shadow` và gắn nhãn release `v2-shadow`.
2. Cấu hình chế độ read-only hoặc database riêng; chặn payment, email, SMS, webhook và egress tới hệ thống bên ngoài.
3. Xóa hoặc thay credential production; dùng sandbox credential nếu cần gọi dependency.
4. Thiết lập log/metric riêng, correlation ID và nơi lưu kết quả đã chuẩn hóa.
5. Kiểm tra readiness và capacity của shadow backend.

### Phần B — Bật mirror ở tỷ lệ thấp

1. Cấu hình route chính vẫn gửi 100% request tới `checkout-stable`.
2. Cấu hình mirror một tỷ lệ nhỏ request phù hợp tới `checkout-shadow`.
3. Gửi request thử và xác nhận client chỉ nhận response từ stable.
4. Xác minh shadow nhận đúng bản sao, có metadata nhận diện và không tạo side effect.
5. Theo dõi proxy, stable và shadow để bảo đảm mirror không ảnh hưởng SLO.

### Phần C — So sánh kết quả

1. Thu thập response/result đã chuẩn hóa của stable và shadow theo cùng correlation ID.
2. So sánh phí, rule áp dụng, trạng thái và lỗi xử lý.
3. Phân loại chênh lệch dự kiến và chênh lệch cần điều tra.
4. Tăng tỷ lệ mirror chỉ khi đủ capacity và kết quả bước trước đạt yêu cầu.
5. Kiểm tra các request body lớn, trường hợp biên và luồng ít xuất hiện.

### Phần D — Dừng mirror và kết luận

1. Tắt filter/mirror rule hoặc đặt tỷ lệ mirror về 0.
2. Xác minh stable vẫn nhận request bình thường và shadow không còn nhận bản sao mới.
3. Chờ request mirror đang xử lý kết thúc; kiểm tra queue và tác vụ còn lại.
4. Đối soát dữ liệu và xác nhận không có side effect.
5. Lưu báo cáo kết quả, phạm vi dữ liệu, tỷ lệ mirror, số mẫu và giới hạn của phép thử.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Điểm mirror | Gateway, mesh, proxy hay ứng dụng; lý do lựa chọn |
| Tỷ lệ và bộ lọc | Sampling, method/path, cohort và thời gian chạy |
| Độ phủ | Request gốc, bản sao tới shadow, lỗi gửi mirror |
| Response | Xác nhận response client đến từ stable; response shadow được lưu/so sánh riêng |
| Side effect | Read-only, database riêng, egress policy và số lần ghi/call-out |
| Dữ liệu | Field mask/tokenize, credential, quyền truy cập và retention |
| Kết quả | Tỷ lệ khớp, lỗi, latency, tài nguyên và chênh lệch nghiệp vụ |
| Ảnh hưởng production | SLO stable và tải proxy trước/sau khi bật mirror |
| Dừng mirror | Thời điểm, xác nhận không còn bản sao mới và tác vụ đã drain |

## 15. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích shadow traffic và phân biệt request gốc với bản sao.
2. Phân biệt mirroring với Canary, Blue-Green và A/B testing theo response trả về người dùng.
3. Chọn điểm mirror phù hợp ở gateway, service mesh, reverse proxy hoặc ứng dụng.
4. Cấu hình tỷ lệ/bộ lọc mirror và xác minh bản sao thực sự tới backend thử nghiệm.
5. Ngăn ghi dữ liệu, thanh toán, gửi thông báo và gọi webhook ngoài ý muốn.
6. Bảo vệ token, cookie và dữ liệu nhạy cảm trong request mirror và telemetry.
7. So sánh kết quả stable/shadow bằng correlation ID và quy tắc chuẩn hóa.
8. Đánh giá chi phí tài nguyên, độ phủ mẫu và giới hạn của môi trường shadow.
9. Tắt mirror, xác minh stable tiếp tục phục vụ và lưu bằng chứng kết quả.

Shadow traffic cho phép quan sát phiên bản thử nghiệm bằng request có nguồn gốc từ production trong khi người dùng vẫn nhận response của phiên bản ổn định. Giá trị của kỹ thuật này phụ thuộc vào việc kiểm soát side effect, bảo vệ dữ liệu, đo đúng độ phủ và so sánh kết quả theo cùng một request.
