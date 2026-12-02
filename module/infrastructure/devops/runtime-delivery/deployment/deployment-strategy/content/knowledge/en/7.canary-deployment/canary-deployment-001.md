# Hiểu Canary là đưa phiên bản mới tới một phần lưu lượng hoặc nhóm người dùng

**Canary deployment** là cách phát hành trong đó phiên bản mới chỉ nhận một phần lưu lượng hoặc một nhóm người dùng được chọn, trong khi phiên bản ổn định tiếp tục phục vụ phần còn lại. Đội vận hành quan sát hành vi của phiên bản mới dưới điều kiện sử dụng thực tế, so sánh với phiên bản ổn định và chỉ mở rộng phạm vi khi các tín hiệu đạt yêu cầu. Nếu xuất hiện vấn đề, nhóm có thể đưa lưu lượng Canary về 0 để giới hạn phạm vi ảnh hưởng.

Bài học này thuộc chương **Triển khai Canary** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Mục tiêu là hiểu đúng cách phân phối lưu lượng và chọn người dùng, phân biệt Canary với các chiến lược phát hành khác, biết các điều kiện cần có để thử nghiệm có ý nghĩa và thực hành đưa một phiên bản mới qua từng giai đoạn trên Kubernetes hoặc nền tảng cloud.

## 1. Canary giải quyết vấn đề gì?

Một lần phát hành thông thường có thể đưa phiên bản mới tới toàn bộ người dùng ngay khi triển khai xong. Nếu phiên bản mới có lỗi, toàn bộ lưu lượng có thể chịu ảnh hưởng trước khi đội vận hành phát hiện và phản ứng. Canary thu hẹp phạm vi ban đầu: một phần nhỏ request hoặc một cohort người dùng được định tuyến tới bản mới, còn phần lớn tiếp tục dùng bản ổn định.

Ví dụ, `checkout-api:v1` đang phục vụ toàn bộ request. Nhóm triển khai `v2` và bắt đầu với 5% lưu lượng:

```text
                         Router / Gateway
                                |
                  +-------------+-------------+
                  |                           |
               95% traffic                 5% traffic
                  |                           |
                  v                           v
             Stable v1                    Canary v2
                  |                           |
                  +-------------+-------------+
                                |
                         Database / Queue
```

Nếu các chỉ số của `v2` ổn định và các luồng nghiệp vụ thành công, nhóm có thể tăng tỷ lệ theo từng bước, chẳng hạn 5% → 10% → 25% → 50% → 100%. Nếu lỗi tăng, nhóm dừng mở rộng hoặc chuyển tỷ lệ Canary về 0%. Các tỷ lệ và thời gian quan sát chỉ là ví dụ; chúng phải dựa trên lưu lượng, mức độ quan trọng của dịch vụ và khả năng phát hiện lỗi.

Canary giúp giảm số người có thể bị ảnh hưởng trong giai đoạn đầu, đồng thời cung cấp dữ liệu từ production. Nó không đảm bảo bản mới không có lỗi: nhóm người dùng thử có thể không đại diện cho toàn bộ hành vi, lỗi hiếm có thể chưa xuất hiện và một số tác động dữ liệu có thể tồn tại sau khi đã đưa traffic về phiên bản ổn định.

## 2. Hai cách chọn phạm vi Canary

Có hai cách chính để xác định ai hoặc request nào được đưa tới phiên bản mới. Chúng có thể kết hợp với nhau, nhưng cần hiểu rõ đơn vị đang được chia.

### Chia theo tỷ lệ request hoặc kết nối

Router, load balancer, ingress controller hoặc service mesh phân phối một tỷ lệ request tới Canary. Ví dụ, weight 5 cho Canary và 95 cho stable biểu thị tỷ lệ phân phối mục tiêu 5:95 theo cách triển khai của bộ định tuyến.

Cách này hữu ích khi muốn đánh giá phiên bản mới dưới lưu lượng thực từ nhiều người dùng. Tuy nhiên, tỷ lệ request không đồng nghĩa với tỷ lệ người dùng duy nhất. Một người dùng gửi 100 request có thể tạo ra nhiều mẫu; một người dùng khác chỉ gửi một request. Với HTTP/2, WebSocket, gRPC hoặc kết nối keep-alive, bộ định tuyến có thể gắn nhiều request với cùng kết nối/backend.

### Chia theo cohort hoặc nhóm người dùng

Hệ thống chọn một nhóm người dùng theo tiêu chí ổn định, ví dụ:

- Một tập tenant hoặc tài khoản thử nghiệm được phê duyệt.
- Người dùng nội bộ hoặc nhóm beta tester.
- Một nhóm phần trăm được xác định bằng hash ổn định của user ID.
- Request có header, cookie hoặc thuộc tính được xác thực để chọn phiên bản.
- Một vùng, thiết bị hoặc loại client cụ thể nếu nhóm đó phù hợp với mục tiêu kiểm thử.

Ví dụ, 5% user ID được chọn bằng hashing ổn định sẽ tiếp tục vào Canary qua nhiều request, giúp quan sát cả một hành trình người dùng. Cần xử lý trường hợp người dùng chưa đăng nhập, thay đổi thiết bị, đổi tenant hoặc gửi request qua nhiều dịch vụ. Không nên dựa vào header do client tự đặt nếu header đó có thể bị giả mạo; việc chọn cohort phải dựa trên thuộc tính đã xác thực ở gateway hoặc ứng dụng.

### So sánh hai cách chọn

| Cách chọn | Đơn vị được chia | Điểm mạnh | Điểm cần chú ý |
| --- | --- | --- | --- |
| Tỷ lệ request | Request hoặc kết nối theo bộ định tuyến | Dễ điều chỉnh weight; tiếp cận lưu lượng production đa dạng | Không bảo đảm tỷ lệ người dùng; request liên quan có thể đi vào hai phiên bản khác nhau |
| Cohort người dùng | User, tenant hoặc nhóm đã xác định | Giữ hành trình của một nhóm nhất quán; dễ giới hạn beta | Cần identity đáng tin cậy; cohort có thể không đại diện traffic chung |
| Kết hợp | Cohort được chọn và giới hạn thêm tỷ lệ | Kiểm soát chặt phạm vi thử nghiệm | Cần hiểu rõ quy tắc ưu tiên và tránh phân phối khó dự đoán |

Khi mô tả một Canary, hãy nói rõ “5% request”, “5% kết nối” hay “5% người dùng được chọn”. Cách diễn đạt chỉ nói “5% traffic” có thể che giấu khác biệt quan trọng này.

## 3. Canary khác gì Rolling Update, Blue-Green và A/B testing?

Các kỹ thuật có thể được kết hợp, nhưng mục tiêu và cách điều khiển khác nhau.

| Kỹ thuật | Cách đưa phiên bản mới vào phục vụ | Mục tiêu chính | Phạm vi thử ban đầu |
| --- | --- | --- | --- |
| **Rolling Update** | Thay Pod cũ bằng Pod mới theo từng đợt | Cập nhật workload với số Pod được thay dần | Có thể đồng thời có Pod cũ và mới, nhưng không mặc định chia tỷ lệ request theo ý muốn |
| **Blue-Green** | Chuẩn bị hai môi trường, sau đó chuyển tuyến từ Blue sang Green | Kiểm tra môi trường mới rồi chuyển phần lớn/toàn bộ lưu lượng | Thường chuyển gần như toàn bộ traffic tại một thời điểm |
| **Canary** | Chuyển một phần request hoặc cohort tới bản mới rồi tăng dần theo tín hiệu | Giới hạn phạm vi ảnh hưởng và đánh giá bản mới trong production | Một tỷ lệ nhỏ hoặc nhóm người dùng được chọn |
| **A/B testing** | Chia người dùng vào các biến thể trải nghiệm | So sánh kết quả sản phẩm hoặc hành vi người dùng | Các nhóm được phân chia theo thiết kế thử nghiệm |

Rolling Update mô tả cách Kubernetes thay Pod; nó không tự cung cấp bộ định tuyến theo trọng số. Blue-Green mô tả hai môi trường và một điểm cutover; có thể dùng Canary trước khi chuyển hoàn toàn nhưng lúc đó cần thêm cơ chế chia traffic. A/B testing đo tác động của biến thể trải nghiệm, thường cần giả thuyết và phân tích thống kê; Canary tập trung trước hết vào độ an toàn và chất lượng vận hành của bản phát hành.

Canary cũng khác **traffic mirroring/shadowing**. Mirroring sao chép request tới bản thử nghiệm để quan sát mà thường không dùng phản hồi của bản thử cho người dùng. Canary thực sự gửi một phần request tới bản mới và phản hồi của bản mới có thể được trả về client. Vì vậy Canary có thể tạo side effect như ghi database, gửi email hoặc phát event; cần kiểm soát các tác động này.

## 4. Các thành phần cần có để triển khai Canary

Một quy trình Canary cần ít nhất bốn năng lực:

1. **Hai backend có thể phục vụ:** phiên bản stable và phiên bản Canary được triển khai, định danh và quan sát riêng.
2. **Cơ chế chọn traffic:** gateway, load balancer, ingress controller, service mesh hoặc lớp ứng dụng có thể chọn backend theo weight hay cohort.
3. **Telemetry phân biệt phiên bản:** request, lỗi, độ trễ, tài nguyên và kết quả nghiệp vụ phải gắn nhãn stable/Canary hoặc release ID.
4. **Cơ chế dừng và quay lại:** có thể đưa tỷ lệ Canary về 0, ngừng cohort, drain kết nối và xử lý dữ liệu do Canary đã ghi.

Ngoài ra, cần có readiness/health check đáng tin cậy, capacity cho hai phiên bản cùng chạy, schema dữ liệu tương thích, quyền truy cập và runbook xử lý sự cố.

### Kubernetes cơ bản không tự chia traffic theo phần trăm

Kubernetes `Deployment` với `RollingUpdate` quản lý số Pod cũ/mới trong quá trình thay thế. Kubernetes `Service` thông thường chọn các endpoint khớp label selector; nó không cung cấp trường weight để gửi chính xác 5% request tới một nhóm Pod. Nếu một Service chọn cả Pod stable và Canary, phân phối cũng không mặc nhiên chính xác theo tỷ lệ mong muốn.

Để thực hiện Canary có trọng số, thường cần một thành phần định tuyến hỗ trợ như Gateway API controller, ingress controller có tính năng canary, cloud load balancer hoặc service mesh. Nếu chọn theo user/tenant, cần thêm cơ chế nhận diện cohort ổn định và đáng tin cậy.

## 5. Ví dụ định tuyến Canary bằng Gateway API

Giả sử đã có Gateway tên `edge-gateway` và hai Service riêng: `checkout-stable` phục vụ `v1`, `checkout-canary` phục vụ `v2`. `HTTPRoute` có thể đặt trọng số backend như sau:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
```

Trong ví dụ này, tỷ lệ mục tiêu là 95 phần stable và 5 phần Canary. Cần có Gateway, listener, controller hỗ trợ `HTTPRoute`, hai Service và các Pod tương ứng. Gateway API định nghĩa API chuẩn, nhưng khả năng và chi tiết phân phối phụ thuộc controller; hãy kiểm tra tài liệu implementation và trạng thái route trước khi dùng trong production.

Trọng số là tỷ lệ tương đối, không phải cam kết rằng chính xác 5% người dùng duy nhất sẽ vào Canary. Với lượng request nhỏ, tỷ lệ quan sát được có thể dao động. Với kết nối dài hoặc thuật toán phân phối theo connection, tỷ lệ request có thể khác tỷ lệ weight. Cần đo traffic thực tế theo backend để xác nhận hành vi.

Sau khi thay đổi route, kiểm tra trạng thái và lưu lượng:

```bash
kubectl get httproute checkout-route -n checkout -o yaml
kubectl describe httproute checkout-route -n checkout
kubectl get pods -n checkout -l app=checkout-api -L release
```

Tên label, namespace và resource phải khớp môi trường. Nếu controller không hỗ trợ Gateway API hoặc tính năng weighted backend, cần dùng cơ chế phù hợp với nền tảng đang triển khai.

## 6. Lộ trình tăng tỷ lệ Canary

Một đợt Canary nên chia thành các chặng. Mỗi chặng có tỷ lệ, thời gian quan sát, số mẫu tối thiểu và điều kiện quyết định rõ ràng.

| Giai đoạn minh họa | Stable | Canary | Mục đích |
| --- | ---: | ---: | --- |
| Kiểm tra ban đầu | 99% | 1% | Xác nhận route, startup và lỗi nghiêm trọng |
| Mở rộng nhỏ | 95% | 5% | Thu thập tín hiệu trên lưu lượng thật đa dạng hơn |
| Đánh giá giữa chặng | 90% | 10% | Kiểm tra latency, lỗi và nghiệp vụ với nhiều mẫu hơn |
| Mở rộng | 75% | 25% | Xác minh tải cao hơn và các nhóm request khác nhau |
| Gần hoàn tất | 50% | 50% | Đánh giá năng lực và tính ổn định ở quy mô lớn |
| Hoàn tất | 0% | 100% | Chuyển toàn bộ lưu lượng sang release mới |

Không bắt buộc phải đi qua mọi mức. Một dịch vụ có lưu lượng lớn có thể thu đủ mẫu ở 1% trong thời gian ngắn; dịch vụ ít request có thể cần thời gian dài hoặc một cohort cố định. Không nên tăng tỷ lệ chỉ vì đã hết một khoảng thời gian nếu số mẫu chưa đủ hoặc các luồng quan trọng chưa được kiểm tra.

Quy trình quyết định:

```text
Deploy Canary
     |
     v
Route một tỷ lệ nhỏ / cohort
     |
     v
Đủ thời gian và số mẫu tối thiểu?
     |                 \
    Chưa                Rồi
     |                   |
     v                   v
Tiếp tục quan sát    So sánh với baseline và stable
                         |
                         v
                Các ngưỡng đều đạt?
                    /          \
                  Không         Có
                   |             |
                   v             v
             Dừng / route 0   Tăng tỷ lệ
             Điều tra         và đánh giá lại
```

Tại mỗi chặng, quyết định phải được ghi lại: ai xác nhận, dữ liệu nào được xem, ngưỡng nào được áp dụng và thời điểm mở rộng hoặc dừng.

## 7. Chọn chỉ số và ngưỡng quyết định

Canary chỉ có ý nghĩa khi nhóm biết điều gì được xem là tốt hoặc xấu. Trước phát hành, xác định baseline từ phiên bản stable và chọn các chỉ số phản ánh trải nghiệm người dùng lẫn sức khỏe hệ thống.

| Nhóm chỉ số | Ví dụ | Điều cần phát hiện |
| --- | --- | --- |
| Tỷ lệ lỗi | HTTP 5xx, timeout, exception, lỗi nghiệp vụ | Bản mới làm tăng lỗi so với stable hoặc ngưỡng SLO |
| Độ trễ | p50, p95, p99, thời gian end-to-end | Request thành công nhưng chậm hơn đáng kể |
| Lưu lượng | Request/s, request theo route, số mẫu theo release | Canary có nhận traffic đủ để đánh giá không |
| Tài nguyên | CPU, RAM, restart, throttling, connection pool | Bản mới tiêu thụ tài nguyên bất thường |
| Dữ liệu | Tỷ lệ ghi thành công, bản ghi trùng/mất, lỗi constraint | Tác động tới tính đúng đắn nghiệp vụ |
| Tác vụ nền | Queue lag, retry, dead-letter, job thất bại | Worker hoặc event flow bị ảnh hưởng |
| Kết quả sản phẩm | Tạo đơn thành công, thanh toán hoàn tất, tỷ lệ hoàn tất luồng | Chất lượng thực tế của hành trình người dùng |

Metric phải được phân tách theo `release`, `version`, `backend` hoặc `cohort`. Nếu chỉ nhìn tỷ lệ lỗi toàn hệ thống, lỗi ở 5% Canary có thể bị che bởi 95% stable. Với từng chỉ số, xác định cửa sổ đo, số mẫu tối thiểu, mức chênh lệch cho phép và thời gian liên tiếp vi phạm trước khi dừng.

Ví dụ ngưỡng trong bài thực hành có thể là:

- Tỷ lệ 5xx của Canary không vượt baseline stable quá một mức đã thống nhất.
- p95 của Canary không tăng quá ngưỡng so với stable.
- Không có lỗi thanh toán, mất đơn hoặc ghi trùng trong các luồng được kiểm tra.
- Queue lag và số job thất bại không tăng bất thường.
- Không có OOM/restart lặp lại hoặc thiếu capacity khi tăng tỷ lệ.

Các ngưỡng phải được định nghĩa theo SLO và mức độ quan trọng của dịch vụ. Không dùng các con số ví dụ làm tiêu chuẩn chung. Với lỗi nghiêm trọng như sai số tiền, lộ dữ liệu hoặc mất giao dịch, một mẫu xác nhận cũng có thể đủ để dừng ngay; không cần chờ đủ cửa sổ thống kê.

### Vì sao số mẫu quan trọng?

Nếu Canary chỉ nhận 20 request và không có lỗi, điều đó không chứng minh xác suất lỗi thấp. Một lỗi chỉ xuất hiện ở luồng thanh toán hoặc tenant đặc biệt có thể chưa được kích hoạt. Nhóm cần xem xét:

- Số request thực sự đã tới Canary và phân bố theo endpoint.
- Số người dùng/tenant duy nhất nếu mục tiêu là cohort.
- Các luồng hiếm nhưng quan trọng như thanh toán, hoàn tiền, upload hoặc xử lý webhook.
- Mức độ đại diện của thời gian trong ngày, khu vực, thiết bị và kiểu dữ liệu.
- Tỷ lệ lỗi nền và độ biến động tự nhiên của stable.

Nếu lưu lượng thấp, có thể tăng thời gian quan sát, chọn một cohort có hành vi phù hợp hoặc bổ sung synthetic test. Synthetic test hỗ trợ kiểm tra luồng quan trọng nhưng không thay thế hoàn toàn traffic thật.

## 8. Giữ session và hành trình người dùng nhất quán

Khi chia theo request, các request liên tiếp của cùng một người dùng có thể vào hai phiên bản. Điều này có thể gây lỗi nếu session nằm trong memory của Pod, giỏ hàng lưu cục bộ hoặc một bước của quy trình tạo trạng thái mà bước sau cần đọc từ cùng phiên bản.

Để giảm rủi ro:

- Dùng session store dùng chung hoặc token có thể xác minh bởi cả hai phiên bản.
- Dùng consistent hashing hoặc cookie affinity nếu cần giữ người dùng ở một backend; xác minh cơ chế affinity có hoạt động cùng weight như mong muốn.
- Chọn cohort theo user/tenant ổn định khi cần quan sát toàn bộ hành trình.
- Gắn correlation ID và release ID vào log/trace để theo dõi request qua nhiều dịch vụ.
- Kiểm tra các request callback, webhook, queue consumer và job nền có tuân theo lựa chọn phiên bản hay không.

Sticky session có thể làm tỷ lệ request thực tế khác với tỷ lệ weight và gây khó khăn khi đưa người dùng ra khỏi Canary. Nếu Canary lỗi, cần có cách bỏ affinity, làm mới session hoặc định tuyến lại mà không làm mất trạng thái. Không nên bật sticky session chỉ để đạt tỷ lệ người dùng nếu chưa hiểu tác động tới rollback.

## 9. Tương thích dữ liệu và side effect trong Canary

Canary thường chạy song song với stable và có thể ghi vào cùng database hoặc queue. Vì vậy, mọi thay đổi phải tương thích trong cửa sổ hai phiên bản cùng tồn tại.

- Dùng expand–migrate–contract cho thay đổi schema; giữ cấu trúc cũ cho tới khi hết cửa sổ rollback.
- Bản mới phải đọc được dữ liệu cũ và tránh ghi giá trị mà stable không hiểu nếu vẫn có khả năng rollback.
- Message mới cần tương thích với consumer cũ; cân nhắc nâng consumer trước producer.
- Các thao tác tạo đơn, thanh toán, gửi thông báo và phát event cần idempotency hoặc cơ chế chống xử lý lặp.
- Không để Canary gửi email, charge tiền, gọi webhook hoặc phát hành hành động bên ngoài chỉ vì synthetic test gửi request.

Nếu cần kiểm tra code mà không muốn tạo side effect production, có thể dùng traffic mirroring với bản sao dữ liệu đã khử nhạy cảm hoặc chế độ chỉ đọc. Cần phân biệt rõ shadow traffic với Canary thật: phản hồi của shadow không đi tới người dùng, trong khi Canary phục vụ một phần request thật.

Đưa tỷ lệ Canary về 0 chỉ ngăn request mới được định tuyến tới bản đó theo cơ chế đang dùng. Nó không xóa dữ liệu đã ghi, thu hồi message đã phát, hủy tác vụ đang chạy hoặc tự đóng kết nối dài. Runbook phải nêu cách xử lý các tác động còn tồn tại.

## 10. Dừng Canary và rollback

Khi có tín hiệu không đạt, phản ứng cần nhanh và rõ. Thông thường, bước đầu là ngừng tăng tỷ lệ và đưa weight Canary về 0 hoặc loại cohort khỏi bản mới. Sau đó kiểm tra kết nối đang mở và tác vụ nền.

Một trình tự xử lý có thể gồm:

1. Xác nhận tín hiệu vi phạm và phạm vi ảnh hưởng; với lỗi nghiêm trọng, dừng ngay theo tiêu chí đã định.
2. Đưa weight Canary về 0 hoặc tắt rule/cohort chọn bản mới.
3. Xác minh request mới không còn được gửi tới Canary từ các điểm vào và zone liên quan.
4. Drain kết nối, request dài và job đang chạy theo timeout đã cấu hình.
5. Giữ lại log, metric, trace, release ID và mẫu request để điều tra.
6. Kiểm tra dữ liệu, queue, giao dịch và side effect mà Canary đã tạo.
7. Chỉ gỡ Pod hoặc môi trường Canary sau khi đã xử lý các kết nối và tác vụ còn tồn tại.

Ví dụ với Gateway API, đưa trọng số Canary về 0 và stable về 100:

```yaml
backendRefs:
  - name: checkout-stable
    port: 80
    weight: 100
  - name: checkout-canary
    port: 80
    weight: 0
```

Đây là đoạn cấu hình minh họa; phải cập nhật đúng `HTTPRoute` và kiểm tra controller đã áp dụng route. Không kết luận rollback hoàn tất chỉ vì API server chấp nhận manifest. Xác minh traffic theo backend và request thực.

Nếu dữ liệu do Canary ghi không tương thích với stable, không chuyển traffic về stable một cách máy móc. Có thể cần tắt feature flag, phát hành bản sửa tương thích (roll forward), chạy migration sửa dữ liệu hoặc phục hồi có kiểm soát. Rollback route và rollback dữ liệu là hai công việc khác nhau.

## 11. Thực hành: phát hành Canary cho checkout API

**Bối cảnh:** `checkout-api:v1` đang phục vụ production. Nhóm chuẩn bị `v2` với thay đổi cách tính phí vận chuyển. Hệ thống có Kubernetes, Gateway API controller hỗ trợ weighted backend, dashboard metric và database dùng chung. Mục tiêu là đưa `v2` tới một phần nhỏ request, kiểm tra kết quả tính phí rồi mới mở rộng.

### Phần A — Chuẩn bị

1. Tạo Deployment/Service riêng cho stable và Canary, gắn label/release ID dễ phân biệt.
2. Xác nhận Canary Ready, có đủ capacity và có thể kết nối các dependency cần thiết.
3. Kiểm tra thay đổi schema và dữ liệu tương thích với `v1`; bảo đảm không ghi giá trị mới khiến `v1` không đọc được.
4. Xác định luồng quan trọng: xem phí, tạo đơn, áp dụng mã giảm giá và xác nhận đơn.
5. Ghi baseline của stable: request rate, 5xx, p95, lỗi nghiệp vụ và tài nguyên.
6. Đặt tỷ lệ ban đầu, cửa sổ quan sát, số mẫu tối thiểu và ngưỡng dừng.

### Phần B — Mở Canary ở tỷ lệ nhỏ

1. Cập nhật route để chuyển một tỷ lệ nhỏ, ví dụ 5%, tới Service Canary.
2. Xác minh route đã được controller áp dụng và request thực sự tới `v2`.
3. Kiểm tra metric tách theo release; chạy các luồng nghiệp vụ đại diện.
4. So sánh phí vận chuyển giữa stable và Canary trên cùng bộ dữ liệu thử; kiểm tra sai lệch làm tròn và điều kiện biên.
5. Chờ đủ mẫu và ghi lại kết quả quyết định.

### Phần C — Tăng tỷ lệ theo từng chặng

1. Nếu tất cả ngưỡng đạt, tăng tỷ lệ theo kế hoạch đã duyệt.
2. Sau mỗi lần thay đổi, xác minh traffic distribution, error rate, p95, tài nguyên và kết quả tạo đơn.
3. Nếu thiếu số mẫu, giữ nguyên tỷ lệ và tiếp tục quan sát.
4. Nếu có vi phạm, dừng mở rộng và thực hiện quy trình route Canary về 0.

### Phần D — Rollback và đối soát

Trong môi trường thực hành, tạo một lỗi có kiểm soát ở `v2`, chẳng hạn làm sai kết quả tính phí vượt ngưỡng đã đặt. Đưa tỷ lệ Canary về 0, xác minh request mới quay lại stable, kiểm tra kết nối/job còn chạy và đối soát các đơn đã được tạo bởi Canary. Ghi thời gian phát hiện, thời gian dừng traffic và thời gian hệ thống trở lại trạng thái ổn định.

### Phiếu ghi kết quả

| Hạng mục | Kết quả cần ghi |
| --- | --- |
| Đơn vị phân phối | Request, connection hay cohort user/tenant |
| Tỷ lệ từng chặng | Stable/Canary và thời điểm thay đổi |
| Số mẫu | Request, user/tenant và phân bố endpoint |
| Chỉ số vận hành | 5xx, timeout, p95/p99, CPU/RAM, restart |
| Chỉ số nghiệp vụ | Phí tính đúng, đơn tạo thành công, dữ liệu trùng/mất |
| Quyết định | Giữ, tăng tỷ lệ, dừng hoặc rollback; người xác nhận và lý do |
| Thời gian phục hồi | Từ lúc phát hiện tới khi traffic ổn định trên stable |
| Side effect | Message, job hoặc giao dịch do Canary tạo và cách đối soát |

## 12. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích Canary và mục tiêu giới hạn phạm vi ảnh hưởng của bản phát hành mới.
2. Phân biệt tỷ lệ request/kết nối với tỷ lệ người dùng hoặc cohort.
3. So sánh Canary với Rolling Update, Blue-Green, A/B testing và traffic mirroring.
4. Xác định các thành phần cần có để chia traffic, quan sát theo phiên bản và dừng phát hành.
5. Thiết kế lộ trình tăng tỷ lệ có thời gian, số mẫu và ngưỡng quyết định rõ ràng.
6. Kiểm tra lỗi, latency, tài nguyên, dữ liệu và kết quả nghiệp vụ theo từng phiên bản.
7. Giải thích ảnh hưởng của session, kết nối dài, queue và side effect khi đưa traffic về 0.
8. Thực hành dừng Canary, xác minh stable nhận traffic và đối soát dữ liệu phát sinh.

Canary là một quy trình phát hành dựa trên bằng chứng: bắt đầu với phạm vi nhỏ, quan sát đúng phiên bản và đúng hành trình, rồi mới mở rộng. Tỷ lệ traffic chỉ là nút điều khiển; quyết định an toàn phải dựa trên số mẫu đủ tin cậy, tín hiệu vận hành và kết quả nghiệp vụ.
