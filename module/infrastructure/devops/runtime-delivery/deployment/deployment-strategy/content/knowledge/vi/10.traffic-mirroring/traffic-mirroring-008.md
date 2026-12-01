# Phân biệt sao chép trực tiếp với phát lại lưu lượng đã ghi

**Chương: Sao chép lưu lượng**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Khi kiểm tra phiên bản mới trước khi chuyển traffic production, nhóm vận hành có thể đưa request thật đến phiên bản thử nghiệm theo hai cách: sao chép request ngay khi chúng đang đi qua hệ thống (live traffic mirroring/shadowing) hoặc lưu request rồi phát lại sau (recorded traffic replay).

Hai kỹ thuật đều giúp kiểm tra phiên bản mới bằng dữ liệu gần với hành vi thật, nhưng khác nhau về thời điểm, khả năng lặp lại, trạng thái phụ thuộc, mức độ đại diện và cách kiểm soát side effect. Sao chép trực tiếp cho thấy ứng dụng phản ứng với traffic đang diễn ra; replay giúp chạy lại một tập request có thể kiểm soát và lặp lại. Cần chọn đúng kỹ thuật theo câu hỏi kiểm thử và bảo vệ hệ thống production khỏi tải hoặc thao tác bị nhân đôi.

## 1. Hai kỹ thuật hoạt động như thế nào?

### Sao chép trực tiếp (live traffic mirroring)

Proxy, gateway hoặc service mesh tạo một bản sao của request đang đi qua hệ thống và gửi bản sao đó đến backend thử nghiệm. Request gốc vẫn đi đến backend đang phục vụ người dùng; response từ backend thử nghiệm thường bị bỏ qua và không được trả về client.

Luồng minh họa:

~~~mermaid
flowchart TD
    C["Client"] --> G["Gateway / Service Mesh"]
    G -->|Request gốc| S["Stable đang phục vụ"]
    G -.->|Bản sao gần thời gian thực| N["Shadow / Candidate"]
    S -->|Response chính thức| G
    G -->|Response chính thức| C
    N -.->|Kết quả chỉ dùng phân tích| O["Logs / Metrics / Traces"]
~~~

Điểm quan trọng: nếu mirror 20% request, hệ thống vẫn gửi request gốc đến Stable theo route bình thường và tạo thêm bản sao cho khoảng 20% request phù hợp. Đây không phải là chia traffic 80% Stable, 20% Candidate như Canary. Candidate nhận thêm bản sao, còn Stable vẫn nhận request gốc.

Nếu mirror 100%, Candidate có thể nhận gần bằng toàn bộ lưu lượng khớp route bên cạnh lưu lượng Stable đang xử lý. Tải backend tổng thể vì vậy có thể tăng đáng kể.

### Phát lại traffic đã ghi (recorded traffic replay)

Hệ thống ghi lại request hoặc event theo một định dạng có thể phát lại. Sau đó, một công cụ replay đọc tập dữ liệu đã lưu và gửi request đến môi trường đích theo tốc độ, thứ tự hoặc lịch đã chọn.

Luồng minh họa:

~~~mermaid
flowchart TD
    C["Client production"] --> G["Gateway / Capture"]
    G --> S["Stable phục vụ request gốc"]
    G --> R["Kho bản ghi đã lọc và bảo vệ dữ liệu"]
    R --> P["Replay controller / Load generator"]
    P --> N["Candidate / Test environment"]
    N --> O["Kết quả, logs, metrics và traces"]
~~~

Replay có thể chạy sau vài phút, vài giờ hoặc trong môi trường staging tách biệt. Người vận hành có thể phát lại cùng một tập request nhiều lần, thay đổi tốc độ, lọc theo route hoặc chọn một khoảng thời gian cụ thể.

Một bản ghi replay thường là dữ liệu ở tầng ứng dụng như method, path, header được cho phép, body đã xử lý và timestamp. Nó không nhất thiết là bản sao đầy đủ của gói tin TCP/IP, TLS session, trạng thái socket hoặc mọi lời gọi phụ thuộc phía server.

## 2. So sánh trực tiếp và replay

| Tiêu chí | Sao chép trực tiếp | Phát lại traffic đã ghi |
|---|---|---|
| Thời điểm | Gần như đồng thời với request production | Sau khi request đã được ghi |
| Nguồn dữ liệu | Request đang đi qua proxy/gateway | Bản ghi request hoặc event đã lưu |
| Tính đại diện | Phản ánh traffic hiện tại và phân bố thực tế tại thời điểm chạy | Phản ánh tập dữ liệu đã thu thập; có thể cũ hoặc thiếu luồng |
| Khả năng lặp lại | Khó tái tạo chính xác cùng chuỗi request và trạng thái | Có thể phát lại cùng tập dữ liệu nhiều lần |
| Điều khiển tốc độ | Thường theo tốc độ traffic nguồn và tỷ lệ mirror | Có thể đặt tốc độ, concurrency, thứ tự và thời điểm |
| Trạng thái phụ thuộc | Dùng trạng thái production hiện tại nếu cấu hình trỏ vào đó | Phụ thuộc snapshot, dữ liệu và môi trường replay |
| Side effect | Có nguy cơ thực hiện thao tác ghi lần thứ hai ngay khi mirror | Có nguy cơ lặp side effect mỗi lần replay |
| Độ trễ | Quan sát hành vi gần thời gian thực; response shadow không đại diện response client | Đo theo môi trường replay, không phải latency production nguyên bản |
| Bảo mật dữ liệu | Bản sao có thể chứa dữ liệu thật đang truyền | Dữ liệu được lưu lâu hơn, cần quản lý, lọc và kiểm soát truy cập |
| Chi phí | Tăng tải Candidate trong lúc production đang chạy | Chi phí lưu trữ và tài nguyên replay; có thể chạy ngoài giờ |
| Phù hợp | Tương thích request, hành vi dưới traffic hiện tại, lỗi chỉ xuất hiện với dữ liệu thật | Regression, tái hiện lỗi, so sánh phiên bản trên cùng tập request, load test có kiểm soát |

Không kỹ thuật nào tự bảo đảm tính đúng đắn. Mirror có thể không nhận được toàn bộ request do sampling hoặc giới hạn proxy; replay có thể thiếu trạng thái database và chuỗi sự kiện xảy ra trước request. Kết quả phải được diễn giải theo phạm vi dữ liệu thực sự đã kiểm tra.

## 3. Live mirroring không phải Canary

Cả mirroring và Canary đều có thể gửi request đến phiên bản mới, nhưng mục đích và tác động đến người dùng khác nhau.

| Đặc điểm | Mirroring | Canary |
|---|---|---|
| Request gốc | Tiếp tục đến Stable | Một phần request gốc được gửi đến Candidate |
| Response Candidate | Thường bị bỏ qua | Được trả cho người dùng được chọn vào Canary |
| Người dùng chịu ảnh hưởng từ response mới | Không theo luồng mirror thông thường | Có |
| Tải Candidate | Nhận thêm bản sao ngoài tải Stable | Nhận phần traffic được phân bổ |
| Mục tiêu | Kiểm tra hành vi và so sánh mà không đổi response người dùng | Đánh giá phiên bản mới trên một phần người dùng thật |
| Quyết định sau thử nghiệm | Có thể dùng kết quả để quyết định có bắt đầu Canary hay không | Có thể tăng weight, giữ nguyên hoặc rollback |

Ví dụ: router đặt Canary weight 10% thì khoảng 10% request gốc được phục vụ bởi Candidate và response Candidate đi về client. Router mirror 10% thì request gốc vẫn được phục vụ bởi Stable; một bản sao bổ sung được gửi đến Candidate và response của bản sao không được dùng làm response chính thức.

Vì vậy, mirroring là một cách kiểm tra trước khi chuyển traffic, còn Canary là một chiến lược chuyển traffic tăng dần. Một hệ thống có thể dùng mirroring trước rồi mới bắt đầu Canary.

## 4. Khi nào nên dùng sao chép trực tiếp?

Live mirroring phù hợp khi cần quan sát Candidate dưới dạng request đang thực sự đến production:

- Kiểm tra ứng dụng mới có parse đúng request, header và payload thật không.
- Phát hiện khác biệt về response schema hoặc logic xử lý.
- Đánh giá Candidate khi traffic có phân bố tự nhiên theo giờ, route, tenant và vùng.
- Kiểm tra lỗi chỉ xuất hiện với dữ liệu hoặc tổ hợp tham số hiếm.
- Quan sát mức sử dụng CPU, memory, connection pool và dependency khi nhận traffic tương tự production.

Ví dụ, phiên bản mới của `catalog-api` thay đổi logic lọc sản phẩm. Nhóm vận hành route request gốc đến Stable, đồng thời mirror 10% request đọc đến Candidate. Candidate ghi response đã chuẩn hóa và các chỉ số xử lý để so sánh với Stable. Người dùng vẫn nhận response từ Stable.

Mirroring đặc biệt hữu ích với request đọc hoặc xử lý không có side effect. Với request ghi, cần có thiết kế cách ly trước khi bật mirror.

## 5. Khi nào nên dùng phát lại traffic đã ghi?

Replay phù hợp khi cần khả năng lặp lại và kiểm soát:

- Tái hiện một request hoặc chuỗi request gây lỗi.
- So sánh hai phiên bản trên cùng một tập request.
- Kiểm tra regression sau khi sửa bug.
- Thử các tốc độ hoặc mức concurrency khác nhau.
- Tạo tải trong staging mà không phụ thuộc traffic production đang diễn ra.
- Kiểm tra hành vi qua các khung thời gian hoặc nhóm route đã ghi nhận.

Ví dụ, một lỗi chỉ xuất hiện khi người dùng cập nhật giỏ hàng sau khi thay đổi địa chỉ giao hàng. Nhóm vận hành có thể chọn chuỗi request liên quan, loại bỏ thông tin nhạy cảm, chuẩn bị dữ liệu tương ứng trong staging và phát lại theo đúng thứ tự. Candidate có thể được kiểm tra lặp lại sau mỗi lần sửa mà không cần chờ người dùng tạo lại tình huống đó.

Replay cũng hữu ích cho kiểm thử hiệu năng, nhưng tốc độ phát lại phải được điều khiển. Phát lại toàn bộ request lịch sử quá nhanh có thể tạo tải cao hơn production và làm kết quả không còn đại diện.

## 6. Rủi ro side effect: điểm cần kiểm soát trước tiên

Một request không chỉ đọc dữ liệu. Nó có thể tạo đơn hàng, trừ tiền, gửi email, phát message, cập nhật tồn kho, tạo job hoặc gọi webhook. Nếu request được mirror hoặc replay mà Candidate dùng chung các dependency production, side effect có thể xảy ra hai lần.

Ví dụ:

~~~text
Request tạo đơn hàng
       |
       +--> Stable: tạo đơn hàng thật
       |
       +--> Candidate mirror: có thể tạo đơn hàng thứ hai
~~~

Response Candidate bị bỏ qua không có nghĩa các thao tác bên trong Candidate bị hoàn tác. Proxy chỉ bỏ response shadow; nó không tự rollback database, message hoặc dịch vụ bên ngoài.

Các biện pháp kiểm soát:

1. **Tách database:** Candidate ghi vào database riêng hoặc bản sao dữ liệu đã chuẩn bị cho thử nghiệm.
2. **Tách message broker:** Dùng topic/queue riêng và consumer thử nghiệm.
3. **Chặn external side effect:** Vô hiệu hóa email, SMS, thanh toán, webhook và API ghi ở bên ngoài; thay bằng stub hoặc sandbox.
4. **Dùng read-only identity:** Cấp quyền đọc cho Candidate nếu mục tiêu chỉ là so sánh xử lý request đọc.
5. **Idempotency:** Dùng khóa idempotency phù hợp ở hệ thống đích khi cần thử thao tác ghi.
6. **Cách ly scheduler và worker:** Không để Candidate chạy cron, consumer hoặc background worker trùng với Stable.
7. **Gắn nhãn request:** Đặt `shadow` hoặc `replay` trong metadata nội bộ để ứng dụng nhận biết và áp dụng chính sách an toàn.

Không dựa vào việc kiểm tra một header đơn giản do client có thể gửi. Proxy nội bộ nên xóa giá trị giả từ bên ngoài và tự gắn metadata đã xác thực. Backend cần kiểm tra nguồn request và áp dụng chính sách cách ly tương ứng.

## 7. Live mirroring trên Kubernetes với Istio

Istio VirtualService hỗ trợ route request gốc đến backend chính và mirror một tỷ lệ request đến subset khác. Ví dụ sau gửi toàn bộ request gốc đến Stable và mirror 20% request phù hợp đến Candidate:

~~~yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: catalog-api
  namespace: production
spec:
  host: catalog-api
  subsets:
    - name: stable
      labels:
        track: stable
    - name: candidate
      labels:
        track: candidate
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-api
  namespace: production
spec:
  hosts:
    - catalog.example.com
  http:
    - route:
        - destination:
            host: catalog-api
            subset: stable
          weight: 100
      mirror:
        host: catalog-api
        subset: candidate
      mirrorPercentage:
        value: 20
~~~

Các điểm cần hiểu:

- Route gốc có weight 100 đến Stable.
- Mirror percentage 20 có nghĩa khoảng 20% request phù hợp được sao chép đến Candidate theo chính sách của Istio.
- Candidate nhận bản sao bổ sung; cấu hình này không phải chia 80/20.
- Response của request mirror không được dùng để trả về client.
- Hành vi cụ thể còn phụ thuộc phiên bản Istio, gateway, retry và cấu hình routing; cần kiểm chứng trong môi trường staging trước.

Hai Deployment cần có label khớp subset:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api-candidate
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
      track: candidate
  template:
    metadata:
      labels:
        app: catalog-api
        track: candidate
        version: "3.2.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:3.2.0
          ports:
            - containerPort: 8080
~~~

Stable cần có Pod label `app: catalog-api` và `track: stable`. Service `catalog-api` phải chọn cả hai nhóm để Istio có thể phân giải subset; cách khai báo Service và port cần khớp cấu hình cluster hiện tại.

Áp dụng và kiểm tra trong staging:

~~~bash
kubectl apply -f catalog-api-mirror.yaml
kubectl get virtualservice catalog-api -n production -o yaml
kubectl get destinationrule catalog-api -n production -o yaml
kubectl get pods -n production -l app=catalog-api -L track,version
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api
~~~

Các lệnh kiểm tra cấu hình và endpoint; chúng không chứng minh số request mirror thực tế. Cần xác minh bằng access logs, metrics hoặc traces ở Candidate, có nhãn `traffic_type=shadow`.

## 8. Ghi và chuẩn bị dữ liệu để replay

Một tập replay nên lưu request ở tầng ứng dụng theo schema có version. Không nên mặc định ghi toàn bộ packet hoặc mọi header vì dữ liệu có thể chứa credential và thông tin cá nhân.

Ví dụ một record đã được làm sạch:

~~~json
{
  "schema_version": 1,
  "record_id": "capture-000184",
  "captured_at": "2026-11-30T10:15:20.125Z",
  "method": "POST",
  "path": "/v1/cart/preview",
  "headers": {
    "content-type": "application/json",
    "accept-language": "vi"
  },
  "body": {
    "items": [
      {"sku": "SKU-100", "quantity": 2}
    ],
    "region": "south"
  },
  "source_version": "3.1.0",
  "traffic_type": "user"
}
~~~

Các bước chuẩn bị:

1. Xác định mục tiêu kiểm thử và chọn route/request phù hợp.
2. Chỉ thu thập các trường cần thiết; loại bỏ Authorization, cookie, API key và secret.
3. Che hoặc giả danh thông tin cá nhân, địa chỉ, số điện thoại, email và dữ liệu nhạy cảm.
4. Kiểm tra dữ liệu được phép lưu theo chính sách tổ chức và thời hạn retention.
5. Lưu timestamp, thứ tự hoặc correlation ID nếu cần tái tạo chuỗi request.
6. Version hóa schema capture để công cụ replay hiểu được định dạng.
7. Chuẩn bị dữ liệu và dependency tương ứng ở môi trường replay.
8. Xác minh tập dữ liệu không chứa thao tác có thể gây side effect ngoài ý muốn.

Nếu một request phụ thuộc vào session, giỏ hàng hoặc trạng thái trước đó, chỉ lưu riêng request cuối cùng có thể không tái hiện được lỗi. Cần ghi lại chuỗi request liên quan hoặc dựng trạng thái đầu vào tương đương trong môi trường thử nghiệm.

## 9. Phát lại có kiểm soát

Replay controller nên có khả năng:

- Chọn tập record theo thời gian, route, loại request hoặc nhóm lỗi.
- Giới hạn request/giây và concurrency.
- Giữ thứ tự trong cùng một session khi logic phụ thuộc thứ tự.
- Giữ khoảng cách thời gian tương đối hoặc tăng tốc có chủ đích.
- Gắn replay run ID và record ID vào log/trace.
- Dừng hoặc tiếp tục từ checkpoint mà không tạo side effect ngoài dự kiến.
- Ghi nhận record thành công, lỗi, timeout hoặc bị bỏ qua.

Pseudocode minh họa:

~~~text
for record in selected_records:
    request = sanitize_and_transform(record)
    request.headers["X-Test-Traffic"] = "replay"
    request.headers["X-Replay-Run"] = replay_run_id

    wait_until_rate_limit_allows_send()
    response = send_to_candidate(request)

    save_result(
        replay_run_id,
        record.record_id,
        response.status,
        response.duration,
        compare_with_baseline(record)
    )
~~~

Đây là logic khái niệm; triển khai thực tế phải dùng công cụ replay/load test phù hợp và không gửi header nội bộ có thể bị client giả mạo vào production. Replay chỉ nên nhắm đến môi trường được chỉ định và có chính sách side effect rõ ràng.

### Các chế độ tốc độ

| Chế độ | Mô tả | Dùng khi |
|---|---|---|
| Original pacing | Giữ khoảng cách thời gian gần bản ghi gốc | Quan sát hành vi theo nhịp traffic lịch sử |
| Fixed rate | Gửi theo request/giây đặt trước | So sánh hai phiên bản ở cùng tốc độ |
| Accelerated | Tăng tốc theo hệ số, ví dụ 2x hoặc 5x | Kiểm tra capacity trong môi trường thử nghiệm |
| Burst | Gửi một lượng request đồng thời trong khoảng ngắn | Kiểm tra giới hạn concurrency và khả năng chịu đột biến |
| Sequential | Phát từng request sau khi request trước hoàn tất | Tái hiện luồng phụ thuộc thứ tự, không đại diện tải song song |

Không tăng tốc tùy tiện nếu Candidate dùng chung database hoặc dependency có capacity giới hạn. Theo dõi CPU, memory, connection pool, queue lag và latency downstream; dừng replay khi hệ thống thử nghiệm hoặc dependency vượt ngưỡng.

## 10. So sánh kết quả giữa Stable và Candidate

Mục tiêu không chỉ là biết request có trả HTTP 200 hay không. Cần so sánh kết quả ở cùng một đầu vào và hiểu những khác biệt hợp lệ.

| Hạng mục | Cách so sánh | Lưu ý |
|---|---|---|
| HTTP status | So status code giữa Stable và Candidate | Một số endpoint có thể thay đổi status theo contract mới |
| Response schema | So field bắt buộc, kiểu dữ liệu và cấu trúc | Bỏ qua field biến động hợp lệ như timestamp |
| Business result | So tổng tiền, trạng thái, danh sách hoặc kết quả tính toán | Cần quy tắc so sánh theo nghiệp vụ |
| Error | So lỗi mới, lỗi mất đi và loại exception | Phân biệt lỗi đầu vào với lỗi phiên bản |
| Latency | So p50/p95/p99 trong cùng điều kiện tải | Mirror bất đồng bộ không cho latency client của Candidate |
| Resource | So CPU, memory, connection và queue | Tải mirror làm Candidate nhận thêm request |
| Side effect | Kiểm tra không có giao dịch hoặc event production bị tạo trùng | Đối chiếu database và message sandbox |

Với live mirroring, response Candidate thường không quay lại gateway như response người dùng. Để so sánh, Candidate cần ghi kết quả đã chuẩn hóa hoặc phát metric/log có liên kết với request ID. Không thể suy ra latency người dùng từ thời gian xử lý shadow nếu proxy không đo hoặc ghi riêng.

Với replay, cùng một record có thể chạy trên Stable và Candidate trong hai lượt riêng biệt. Cần giữ dữ liệu đầu vào và trạng thái môi trường tương đương; nếu lượt đầu làm thay đổi database mà lượt sau dùng dữ liệu đã thay đổi, kết quả so sánh không công bằng. Dùng snapshot/reset, fixture hoặc môi trường cô lập để giữ điều kiện đầu vào.

Có thể chuẩn hóa các trường không ổn định trước khi diff:

- Timestamp tạo mới.
- ID ngẫu nhiên.
- Trace ID hoặc request ID.
- Thứ tự phần tử không có ý nghĩa nghiệp vụ.
- Trường được phép khác theo môi trường.

Không loại bỏ khác biệt có ý nghĩa như giá trị tính toán, quyền truy cập, trạng thái giao dịch hoặc dữ liệu bị thiếu chỉ để làm kết quả diff trông giống nhau.

## 11. Bảo vệ dữ liệu và quyền riêng tư

Traffic mirroring và replay có thể sao chép payload chứa thông tin nhạy cảm. Replay làm tăng rủi ro vì dữ liệu được lưu lại và có thể tồn tại lâu hơn request gốc.

Các yêu cầu cần có:

- Thu thập tối thiểu trường dữ liệu cần thiết.
- Redact hoặc tokenize credential, cookie, token và dữ liệu cá nhân trước khi lưu.
- Mã hóa dữ liệu capture khi truyền và khi lưu.
- Hạn chế quyền đọc/ghi theo vai trò và ghi audit access.
- Đặt retention và quy trình xóa theo chính sách dữ liệu.
- Không dùng dữ liệu production cho staging nếu chưa được phép.
- Không ghi body hoặc header nhạy cảm vào logs chỉ để thuận tiện debug.
- Dùng dữ liệu giả lập khi có thể tái hiện tình huống mà không cần dữ liệu thật.

Với live mirroring, Candidate cũng phải được bảo vệ như một hệ thống có thể tiếp xúc dữ liệu production. Nếu Candidate nằm trong network hoặc account kém tin cậy hơn, cần giới hạn payload, quyền truy cập và đường đi đến dependency.

## 12. Giới hạn và nguyên nhân kết quả có thể sai lệch

### Live mirroring

- Proxy có thể không mirror mọi request nếu cấu hình sampling hoặc giới hạn tài nguyên.
- Request copy có thể đến Candidate chậm hơn request gốc.
- Proxy có thể thay đổi một số header hoặc metadata theo implementation.
- Candidate không nhất thiết nhận được cùng trạng thái session hoặc transaction.
- Request mirror có thể làm tăng tải backend và downstream.
- Side effect có thể bị nhân đôi nếu không cách ly.
- Response shadow bị bỏ qua nên không đại diện trải nghiệm client.

### Recorded replay

- Capture có thể bỏ thiếu header, body, sequence hoặc context.
- Dữ liệu lịch sử có thể không còn khớp schema, database hoặc dependency hiện tại.
- Replay nhanh có thể làm thay đổi concurrency và thứ tự.
- Dữ liệu đã ẩn danh có thể làm mất một số đặc tính gây ra lỗi.
- Một request riêng lẻ có thể không tái hiện được trạng thái trước đó.
- Replay có thể tạo lại side effect mỗi lần chạy.
- Latency trong staging không thể thay thế số đo production.

Khi không tái hiện được lỗi, cần kiểm tra tính đầy đủ của capture, trạng thái ban đầu, thứ tự request, clock, dependency, feature flag và dữ liệu người dùng đã được giả danh.

## 13. Quy trình lựa chọn và vận hành

| Câu hỏi | Chọn live mirroring khi… | Chọn replay khi… |
|---|---|---|
| Cần kiểm tra traffic đang diễn ra? | Có | Không bắt buộc |
| Cần tái hiện chính xác cùng tập input nhiều lần? | Khó | Có |
| Cần kiểm tra luồng hiếm đã xảy ra trong quá khứ? | Chờ luồng xuất hiện lại | Có thể chọn record đã lưu |
| Cần kiểm tra dưới tải tự nhiên? | Có | Chỉ khi replay được pacing phù hợp |
| Cần kiểm soát tốc độ và concurrency? | Bị giới hạn bởi traffic nguồn và mirror policy | Có thể điều khiển trực tiếp |
| Cần chạy trong staging tách biệt? | Có thể, nếu mirror route đến staging | Phù hợp |
| Có request ghi dữ liệu? | Phải cách ly side effect | Phải cách ly side effect và reset dữ liệu |

Runbook đề xuất:

**Bước 1 – Xác định câu hỏi kiểm thử**

- Cần kiểm tra request production đang đến hay tái hiện một lỗi đã ghi?
- Đang kiểm tra tương thích, regression, capacity hay correctness?
- Định nghĩa metric và tiêu chí pass/fail trước khi chạy.

**Bước 2 – Phân loại request và side effect**

- Tách request đọc, request ghi và tác vụ nền.
- Xác định database, queue, payment, email, webhook và dependency bên ngoài.
- Chọn cách ly hoặc giả lập cho Candidate.

**Bước 3 – Chuẩn bị Candidate**

- Dùng image digest và release ID rõ ràng.
- Đồng bộ cấu hình cần thiết.
- Giới hạn quyền và network access.
- Tách metrics, logs và traces theo traffic type.

**Bước 4 – Chọn kỹ thuật**

- Dùng live mirroring nếu muốn quan sát request hiện tại.
- Dùng replay nếu cần cùng input, lặp lại và kiểm soát tốc độ.
- Có thể kết hợp: mirror để phát hiện tình huống thực tế, capture có chọn lọc rồi replay để tái hiện và sửa lỗi.

**Bước 5 – Chạy thử với giới hạn**

- Bắt đầu bằng tỷ lệ mirror hoặc replay rate thấp.
- Theo dõi tải Candidate và dependency.
- Kiểm tra request không tạo side effect production.
- Dừng ngay khi phát hiện route sai, dữ liệu rò rỉ hoặc hệ thống vượt ngưỡng.

**Bước 6 – Đánh giá và dọn dẹp**

- So sánh response, business result, errors và latency.
- Xác nhận mọi request được gắn đúng traffic type.
- Lưu kết quả theo release ID và replay run ID.
- Tắt mirror/replay, thu hồi credential thử nghiệm và dọn tài nguyên tạm.
- Chỉ dùng kết quả đạt yêu cầu làm một phần bằng chứng trước khi Canary hoặc cutover.

## 14. Bài thực hành: so sánh live mirroring với replay

Thực hiện trong lab hoặc staging có Candidate riêng, database thử nghiệm và telemetry theo version. Không mirror request ghi vào production hoặc replay dữ liệu có side effect trực tiếp.

**Bước 1 – Chuẩn bị hai phiên bản**

- Triển khai Stable và Candidate với image digest khác nhau.
- Gắn `service_version`, `release_id` và `traffic_type`.
- Tạo Candidate database hoặc fixture riêng.
- Vô hiệu hóa payment, email, webhook và worker thật.

**Bước 2 – Thử live mirroring**

- Cấu hình mirror một tỷ lệ nhỏ request đọc đến Candidate.
- Giữ route gốc 100% đến Stable.
- Gửi traffic đại diện qua gateway.
- Xác nhận Stable trả response cho client.
- Xác nhận Candidate nhận bản sao và response shadow không quay về client.
- Đo request count, error, latency và resource của Candidate.

**Bước 3 – Capture tập request**

- Chọn một khoảng thời gian hoặc route cụ thể.
- Lưu method, path, trường header được phép, body đã làm sạch và timestamp.
- Loại bỏ token, cookie và dữ liệu cá nhân.
- Gắn record ID và schema version.
- Kiểm tra chuỗi request có đủ context để tái hiện luồng.

**Bước 4 – Replay cùng tập dữ liệu**

- Chuẩn bị fixture hoặc snapshot ban đầu.
- Phát lại ở tốc độ gốc, sau đó thử một tốc độ cố định cao hơn trong giới hạn lab.
- Lưu replay run ID và kết quả từng record.
- Reset dữ liệu giữa các lượt nếu request có thay đổi state.
- So sánh output Stable và Candidate trên cùng input.

**Bước 5 – Tạo lỗi có kiểm soát**

- Chọn một request gây khác biệt có thể tái hiện.
- Xác nhận live mirror phát hiện khác biệt khi request xuất hiện.
- Lưu record đã làm sạch.
- Replay record để tái hiện lỗi sau khi sửa Candidate.
- Xác nhận kết quả mới đã đạt tiêu chí.

**Bước 6 – Kết thúc**

- Tắt mirror rule hoặc replay job.
- Kiểm tra Candidate không còn nhận request thử.
- Xác nhận không có side effect hoặc dữ liệu thử lọt sang production.
- Lưu báo cáo và bằng chứng theo release ID.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Kỹ thuật | Live mirroring / Recorded replay |
| Nguồn | Route, capture window hoặc record set |
| Candidate | Version, image digest, release ID |
| Tỷ lệ / tốc độ | Mirror percentage, replay rate và concurrency |
| Tính đầy đủ | Header/body/context và thứ tự request |
| Side effect | Dependency được cách ly và kết quả xác minh |
| Bảo mật | Trường đã redact, quyền truy cập và retention |
| Kết quả | Status, response diff, business diff, errors |
| Hiệu năng | Latency, CPU, memory, queue và downstream load |
| Giới hạn | Request hoặc trạng thái không tái hiện được |
| Kết luận | Pass / Fail / Inconclusive và bước tiếp theo |

## 15. Tiêu chí hoàn thành

Một thử nghiệm traffic mirroring hoặc replay có thể kiểm chứng khi nhóm vận hành chứng minh được:

- Đã chọn kỹ thuật phù hợp với mục tiêu và hiểu rõ request gốc được xử lý như thế nào.
- Live mirror không làm response Candidate thay đổi response chính thức của người dùng.
- Replay sử dụng tập dữ liệu có schema, nguồn gốc và thời gian rõ ràng.
- Request được gắn nhãn để tách user, shadow và replay traffic.
- Side effect và dependency production được cách ly hoặc kiểm soát.
- Candidate có đủ cấu hình và trạng thái đầu vào cần thiết cho mục tiêu thử nghiệm.
- Tỷ lệ mirror hoặc tốc độ replay nằm trong giới hạn tài nguyên.
- Response và business result được so sánh theo quy tắc rõ ràng.
- Dữ liệu capture được làm sạch, bảo vệ và xóa theo retention.
- Có thể dừng thử nghiệm, xác minh không còn traffic thử và lưu bằng chứng theo release ID.

Live mirroring cung cấp request gần với thực tế đang diễn ra; replay cung cấp cùng một tập input để kiểm tra có kiểm soát và lặp lại. Khi hiểu rõ sự khác biệt về trạng thái, thời gian, side effect và dữ liệu, nhóm vận hành có thể dùng cả hai để đánh giá Candidate trước khi quyết định chuyển traffic production.
