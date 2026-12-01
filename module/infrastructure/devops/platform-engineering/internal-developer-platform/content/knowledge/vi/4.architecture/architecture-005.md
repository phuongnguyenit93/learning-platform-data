# Chọn xử lý đồng bộ, công việc bất đồng bộ hoặc vòng lặp đối soát

## 1. Vì sao kiến trúc IDP cần chọn đúng mô hình xử lý?

Internal Developer Platform (IDP) nhận những yêu cầu có thời gian và tính chất rất khác nhau. Kiểm tra tên dịch vụ có thể hoàn tất trong vài mili giây; tạo repository thường mất vài giây; cấp database hoặc triển khai workload có thể mất nhiều phút; giữ cho cấu hình production luôn khớp với trạng thái mong muốn lại là công việc cần kiểm tra lặp đi lặp lại.

Nếu xử lý tất cả bằng một request đồng bộ, các thao tác dài sẽ giữ kết nối mở, dễ timeout và khiến người dùng không biết yêu cầu đã được thực hiện đến đâu. Nếu đẩy mọi thao tác vào hàng đợi, cả những kiểm tra đơn giản cũng trở nên phức tạp và chậm phản hồi. Nếu chỉ chạy workflow một lần, thay đổi ngoài hệ thống hoặc sự cố tạm thời có thể khiến trạng thái thực tế lệch khỏi cấu hình mong muốn.

Vì vậy, kiến trúc IDP thường kết hợp ba mô hình:

- **Xử lý đồng bộ (synchronous):** người gọi chờ kết quả của một thao tác ngắn, có giới hạn thời gian rõ ràng.
- **Công việc bất đồng bộ (asynchronous operation):** hệ thống tiếp nhận yêu cầu, trả mã theo dõi và thực hiện công việc dài ở nền.
- **Vòng lặp đối soát (reconciliation loop):** controller liên tục so sánh trạng thái mong muốn với trạng thái quan sát được và thực hiện hành động để đưa hệ thống về trạng thái phù hợp.

Ba mô hình giải quyết các vấn đề khác nhau và thường phối hợp trong cùng một lộ trình tự phục vụ.

## 2. Xử lý đồng bộ: dùng cho thao tác ngắn và có kết quả tức thời

Trong xử lý đồng bộ, client gửi request và chờ server trả response trong cùng một tương tác. Mô hình này phù hợp khi hệ thống có thể trả kết quả nhanh, không cần chờ một tài nguyên bên ngoài thực hiện công việc kéo dài và có thể xác định rõ thành công hoặc thất bại.

Các thao tác đồng bộ thường phù hợp trong IDP:

- Xác thực request và kiểm tra schema đầu vào.
- Kiểm tra người dùng có quyền chọn template hoặc yêu cầu loại tài nguyên hay không.
- Tra cứu service catalog, owner, template và profile tài nguyên.
- Kiểm tra tên dịch vụ có hợp lệ hoặc bị trùng trong phạm vi đã biết.
- Tính toán cấu hình mặc định, quota sơ bộ hoặc ước lượng chi phí.
- Tạo một bản ghi yêu cầu ban đầu nếu thao tác lưu bản ghi có thời gian phản hồi ngắn và có thể xác nhận chắc chắn.

Ví dụ, portal gửi yêu cầu kiểm tra metadata của dịch vụ:

```http
POST /api/services/validate
Content-Type: application/json

{
  "name": "order-status-api",
  "owner": "team-commerce",
  "runtime": "java"
}
```

Nếu dữ liệu hợp lệ, API có thể trả `200 OK` cùng kết quả kiểm tra. Nếu tên không hợp lệ hoặc owner không tồn tại, API trả lỗi có cấu trúc để người dùng sửa ngay.

Đồng bộ không có nghĩa là phải hoàn tất toàn bộ nghiệp vụ trong một request. Một API có thể đồng bộ tiếp nhận yêu cầu, xác thực, ghi nhận operation và trả về mã theo dõi; phần cấp phát thực tế tiếp tục bất đồng bộ. Cách kết hợp này thường tạo trải nghiệm tốt cho tác vụ dài.

### Giới hạn của mô hình đồng bộ

Không nên giữ kết nối HTTP mở trong lúc chờ provisioning, build hoặc deployment kéo dài. Các hệ thống nguồn có thể chậm, mất kết nối hoặc trả kết quả không xác định sau timeout. Client cũng có thể đóng trình duyệt hoặc mất mạng trong khi server vẫn đang thực hiện thao tác.

Nếu buộc phải xử lý đồng bộ, hãy đặt timeout ngắn và rõ, giới hạn tài nguyên xử lý, trả lỗi có thể hành động và đảm bảo client có thể thử lại an toàn. Không được giả định rằng timeout ở client đồng nghĩa với thao tác phía server đã bị hủy.

## 3. Công việc bất đồng bộ: dùng cho thao tác kéo dài hoặc phụ thuộc hệ thống khác

Trong mô hình bất đồng bộ, hệ thống tiếp nhận yêu cầu và trả lời rằng công việc đã được ghi nhận. Một worker hoặc workflow engine thực hiện các bước sau đó. Client theo dõi kết quả qua operation ID, endpoint trạng thái, webhook, event hoặc thông báo.

Các công việc phù hợp với mô hình này gồm:

- Tạo repository, cấu hình quyền và đăng ký service catalog.
- Cấp namespace, cluster, database, queue, bucket hoặc network.
- Build, scan, lưu artifact và triển khai ứng dụng.
- Chờ phê duyệt trước khi cấp tài nguyên nhạy cảm hoặc triển khai production.
- Chạy migration, backup, restore hoặc tác vụ bảo trì kéo dài.
- Thu hồi tài nguyên và dọn dẹp nhiều hệ thống liên quan.

### 3.1. Mẫu tiếp nhận yêu cầu và trả operation ID

Client gửi một yêu cầu tạo môi trường. API xác thực người dùng, kiểm tra các điều kiện có thể xác minh nhanh, ghi nhận operation và trả về mã theo dõi:

```http
POST /api/environments
Idempotency-Key: 7f83d1a0-creation-request
Content-Type: application/json

{
  "service": "order-status-api",
  "environment": "development",
  "profile": "small"
}
```

Response có thể là:

```http
202 Accepted
Location: /api/operations/op-8f31

{
  "operationId": "op-8f31",
  "status": "accepted",
  "statusUrl": "/api/operations/op-8f31"
}
```

`202 Accepted` chỉ xác nhận hệ thống đã tiếp nhận yêu cầu để xử lý. Nó không có nghĩa môi trường đã được tạo thành công. Client có thể truy vấn `GET /api/operations/op-8f31` để nhận trạng thái mới nhất.

### 3.2. Mô hình trạng thái của operation

Một operation nên có trạng thái và thông tin tiến độ rõ ràng. Mô hình đơn giản có thể gồm:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `accepted` | Request đã được xác thực cơ bản và ghi nhận | Đưa vào hàng đợi hoặc lịch xử lý |
| `pending` | Đang chờ worker hoặc điều kiện bắt đầu | Chờ xử lý |
| `running` | Một hoặc nhiều bước đang thực thi | Theo dõi tiến độ và timeout |
| `waiting_approval` | Cần người có thẩm quyền quyết định | Chờ phê duyệt hoặc từ chối |
| `succeeded` | Kết quả mong muốn của operation đã đạt | Trả kết quả và liên kết tài nguyên |
| `failed` | Operation không thể hoàn tất theo chính sách retry | Hiển thị nguyên nhân và cách khắc phục |
| `cancelled` | Operation đã được hủy theo quy tắc cho phép | Kiểm tra và hoàn tất việc dọn dẹp cần thiết |

Trạng thái cần được định nghĩa rõ ràng và chuyển đổi có kiểm soát. Ví dụ, một operation đã `succeeded` không nên quay lại `running` vì một event cũ đến muộn. Nếu người dùng yêu cầu chạy lại, hệ thống nên tạo operation mới hoặc một lần thử mới có liên kết với operation trước.

Ngoài trạng thái tổng thể, có thể lưu tiến độ theo bước: tên bước, thời điểm bắt đầu/kết thúc, kết quả, mã lỗi, số lần thử và liên kết tới log. Không nên đưa bí mật hoặc dữ liệu nhạy cảm vào thông tin trạng thái hiển thị cho người không có quyền.

### 3.3. Cách client theo dõi công việc

Có ba cách phổ biến:

- **Polling:** client định kỳ gọi status endpoint. Cách này đơn giản và dễ triển khai, nhưng cần khoảng thời gian phù hợp, backoff và giới hạn số request.
- **Webhook hoặc event:** hệ thống gửi thông báo khi trạng thái thay đổi. Cách này giảm polling nhưng cần xác thực nguồn gửi, xử lý event trùng, đến sai thứ tự hoặc bị mất.
- **Server-sent events hoặc WebSocket:** server đẩy cập nhật tới giao diện đang mở. Cách này hữu ích cho trải nghiệm tiến độ trực tiếp, nhưng vẫn cần endpoint truy vấn trạng thái bền vững khi client ngắt kết nối.

Trong nhiều IDP, status endpoint là nguồn tra cứu chính; webhook hoặc push chỉ giúp cập nhật nhanh hơn. Nhờ vậy, người dùng có thể đóng portal rồi quay lại sau mà vẫn xem được kết quả.

## 4. Vòng lặp đối soát: duy trì trạng thái mong muốn theo thời gian

Một workflow bất đồng bộ thường bắt đầu từ một yêu cầu cụ thể và kết thúc khi operation thành công, thất bại hoặc bị hủy. Vòng lặp đối soát giải quyết một bài toán khác: hệ thống cần duy trì một trạng thái mong muốn trong khi trạng thái thực tế có thể thay đổi liên tục.

**Reconciliation loop** là chu trình controller đọc trạng thái mong muốn, quan sát trạng thái hiện tại, tính toán sai khác và thực hiện hành động để đưa hệ thống gần hơn tới trạng thái mong muốn. Controller lặp lại chu trình này cho đến khi hội tụ hoặc gặp điều kiện cần can thiệp.

Ví dụ, một service khai báo cần có ba replica trong môi trường production. Một node bị lỗi khiến chỉ còn hai replica hoạt động. Controller phát hiện sai khác và yêu cầu tạo replica thay thế. Khi trạng thái thực tế đã có đủ ba replica khỏe mạnh, controller không cần tiếp tục tạo thêm.

```mermaid
flowchart TD
    A[Đọc trạng thái mong muốn] --> B[Quan sát trạng thái thực tế]
    B --> C{Có sai khác?}
    C -->|Không| D[Chờ chu kỳ hoặc sự kiện tiếp theo]
    D --> A
    C -->|Có| E[Tính toán hành động cần thiết]
    E --> F[Thực hiện thay đổi có kiểm soát]
    F --> G[Ghi nhận kết quả và metric]
    G --> A
```

### 4.1. Trạng thái mong muốn và trạng thái quan sát

Controller thường cần phân biệt:

- **Desired state:** cấu hình mà người sở hữu hoặc hệ thống khai báo, ví dụ số replica, phiên bản image, quota, policy và môi trường đích.
- **Observed state:** trạng thái controller đọc được từ hệ thống thực thi, ví dụ replica đang chạy, phiên bản đã triển khai, tài nguyên đã cấp hoặc policy hiện hành.
- **Reconciliation result:** kết quả so sánh và hành động, chẳng hạn `in_sync`, `progressing`, `degraded` hoặc `blocked`.

Một khai báo minh họa:

```yaml
service: order-status-api
environment: production
desired:
  image: registry.example/order-status-api:v2.4.1
  replicas: 3
  resources:
    cpu: "1"
    memory: 1Gi
```

Controller đọc khai báo này và trạng thái từ hệ thống triển khai. Nếu image đang chạy là `v2.4.0`, nó có thể tạo hoặc cập nhật deployment để chuyển sang `v2.4.1`, tùy policy và quy tắc rollout. Nếu replica đã đủ và image đúng, kết quả là `in_sync`.

### 4.2. Tính hội tụ và tính lặp an toàn

Controller có thể chạy nhiều lần trên cùng dữ liệu, vì vậy thao tác reconcile cần có tính lặp an toàn (idempotent). Nếu tài nguyên đã đúng, lần chạy tiếp theo không được tạo thêm tài nguyên hoặc gây thay đổi không cần thiết.

Mục tiêu là hội tụ: qua các lần quan sát và điều chỉnh, trạng thái thực tế tiến tới trạng thái mong muốn. Tuy nhiên, hội tụ có thể bị chặn bởi thiếu quota, lỗi quyền, dependency chưa sẵn sàng hoặc policy không cho phép. Controller cần ghi nhận điều kiện chặn và tránh lặp vô hạn một thao tác chắc chắn thất bại.

### 4.3. Phát hiện drift và xử lý thay đổi ngoài luồng

Drift là sai khác giữa cấu hình được khai báo và trạng thái thực tế. Nó có thể xuất hiện khi ai đó chỉnh sửa tài nguyên trực tiếp, một hệ thống khác thay đổi cấu hình hoặc một tài nguyên bị xóa ngoài workflow của IDP.

Tùy loại tài nguyên, controller có thể:

- Tự khôi phục cấu hình theo desired state.
- Đánh dấu `drift_detected` và yêu cầu owner xác nhận trước khi sửa.
- Chỉ cảnh báo để tránh ghi đè thay đổi có chủ đích.
- Từ chối hành động nếu thay đổi có nguy cơ ảnh hưởng dữ liệu hoặc production.

Không phải drift nào cũng nên tự động sửa. Cần xác định nguồn có thẩm quyền, quyền sở hữu tài nguyên và mức độ rủi ro. Với dữ liệu có tính lâu dài, thao tác phá hủy hoặc thay đổi schema, việc tự động đưa trạng thái về cấu hình cũ có thể gây mất dữ liệu.

## 5. So sánh ba mô hình và tiêu chí lựa chọn

| Tiêu chí | Đồng bộ | Bất đồng bộ | Vòng lặp đối soát |
|---|---|---|---|
| Mục đích | Trả kết quả tức thời cho thao tác ngắn | Hoàn thành một operation kéo dài | Duy trì trạng thái mong muốn theo thời gian |
| Thời gian | Ngắn, có giới hạn rõ | Có thể kéo dài từ giây đến phút hoặc lâu hơn | Liên tục hoặc theo chu kỳ |
| Cách tương tác | Request/response | Submit rồi theo dõi operation | Khai báo desired state và theo dõi reconciliation |
| Cơ chế thực thi | Trong request handler | Worker hoặc workflow engine | Controller/reconciler |
| Xử lý lỗi | Trả lỗi ngay trong response | Ghi trạng thái, retry hoặc yêu cầu can thiệp | Quan sát lại, retry có giới hạn và tiếp tục hội tụ |
| Ví dụ IDP | Validate metadata, tra catalog | Provision database, build, deploy | Duy trì replica, quota, policy và cấu hình runtime |

Có thể dùng quy tắc lựa chọn sau:

- Chọn **đồng bộ** khi người dùng cần câu trả lời ngay, công việc ngắn, giới hạn thời gian rõ và kết quả có thể xác định trong một lần gọi.
- Chọn **bất đồng bộ** khi công việc kéo dài, phụ thuộc nhiều hệ thống, cần chờ phê duyệt hoặc có thể tiếp tục sau khi client ngắt kết nối.
- Chọn **reconciliation loop** khi trạng thái cần được duy trì liên tục, có thể drift và hệ thống phải tự phát hiện cũng như điều chỉnh sai khác.

Một quy trình hoàn chỉnh có thể dùng cả ba. API đồng bộ kiểm tra request và tạo operation; worker bất đồng bộ tạo tài nguyên; controller đối soát để giữ cấu hình tài nguyên ổn định sau khi tạo.

## 6. Thiết kế retry, idempotency và xử lý lỗi

Các mô hình bất đồng bộ và đối soát đều phải xử lý tình huống request hoặc event được gửi nhiều lần, hệ thống nguồn tạm thời không sẵn sàng và kết quả của một thao tác chưa rõ sau timeout.

### 6.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Lỗi đầu vào | Tên service sai định dạng, profile không tồn tại | Trả lỗi rõ ràng; yêu cầu người dùng sửa |
| Lỗi quyền hoặc policy | Không có quyền tạo production resource | Chặn hành động; hướng dẫn xin quyền hoặc phê duyệt |
| Lỗi tạm thời | API cloud trả 503, network timeout | Retry có giới hạn với backoff và jitter |
| Lỗi giới hạn tải | Rate limit hoặc quota tạm thời | Tôn trọng `Retry-After`, giảm tốc độ hoặc chờ quota |
| Lỗi không xác định kết quả | Request timeout sau khi hệ thống nguồn có thể đã tạo tài nguyên | Tra cứu theo idempotency key hoặc resource reference trước khi thử lại |
| Lỗi cần can thiệp | Policy xung đột, tài nguyên không thể khôi phục tự động | Đánh dấu blocked/failed, cung cấp thông tin cho owner |

Không retry tất cả lỗi theo cùng một cách. Retry lỗi đầu vào hoặc policy chỉ lặp lại thất bại và có thể làm tăng tải. Với lỗi tạm thời, backoff theo cấp số nhân và jitter giúp giảm tình trạng nhiều worker đồng loạt gọi lại cùng lúc.

### 6.2. Idempotency và chống tạo trùng

Một client có thể gửi lại request khi không nhận được response. Nếu request đầu tiên đã tạo tài nguyên, lần gọi lại có thể tạo thêm tài nguyên trùng nếu API không hỗ trợ idempotency.

IDP nên dùng idempotency key gắn với ý định nghiệp vụ, lưu kết quả tiếp nhận và trả lại operation tương ứng khi nhận request trùng. Ở bước gọi hệ thống nguồn, adapter cũng cần dùng resource key hoặc cơ chế tra cứu để tránh tạo trùng khi kết quả lần gọi trước chưa rõ.

Đối với event, cần lưu event ID đã xử lý hoặc dùng cập nhật trạng thái có điều kiện để event lặp không gây tác dụng phụ. Không giả định hệ thống event luôn giao đúng một lần hoặc đúng thứ tự.

### 6.3. Retry có giới hạn và dead-letter

Đặt số lần retry tối đa, thời gian chờ, deadline tổng và điều kiện dừng. Nếu một operation không thể tiếp tục, ghi lại nguyên nhân cùng dữ liệu đủ để điều tra. Hệ thống có thể chuyển thông điệp lỗi sang dead-letter queue để phân tích hoặc xử lý lại có kiểm soát.

Không đưa secret, token hoặc payload nhạy cảm vào dead-letter record nếu không có cơ chế bảo vệ phù hợp. Việc phát lại thông điệp phải kiểm tra xem thao tác trước đó đã có tác dụng hay chưa.

## 7. Điều phối nhiều bước và bù trừ giao dịch

Một workflow tạo dịch vụ thường gồm nhiều hệ thống không cùng tham gia một giao dịch cơ sở dữ liệu. Ví dụ, repository đã được tạo nhưng provisioning database thất bại. Không thể giả định toàn bộ chuỗi thao tác tự động rollback như một transaction ACID.

Có thể dùng mô hình **Saga**: chia quy trình thành các bước độc lập, mỗi bước có hành động bù trừ (compensation) nếu cần. Ví dụ:

| Bước | Hành động chính | Hành động bù trừ có thể có |
|---|---|---|
| Tạo repository | Khởi tạo repository và quyền | Đánh dấu repository chưa hoàn tất hoặc archive theo policy |
| Đăng ký catalog | Ghi metadata và owner | Gỡ bản ghi nếu chưa có tài nguyên phụ thuộc |
| Cấp database | Tạo database hoặc schema | Thu hồi tài nguyên nếu chưa chứa dữ liệu cần giữ |
| Thiết lập pipeline | Tạo pipeline và secret reference | Vô hiệu hóa pipeline hoặc thu hồi tham chiếu |
| Triển khai | Đưa artifact vào môi trường | Rollback phiên bản hoặc dừng rollout theo policy |

Không phải bước nào cũng có thể bù trừ hoàn toàn. Xóa repository hoặc database có thể làm mất dữ liệu, còn rollback deployment có thể không đảo ngược được migration. Workflow cần phân loại bước có thể hoàn tác, bước cần giữ lại để điều tra và bước cần phê duyệt khi bù trừ.

Khi có lỗi giữa chừng, operation nên hiển thị bước cuối cùng thành công, bước thất bại, các tài nguyên đã tạo và trạng thái bù trừ. Người dùng cần biết dịch vụ đang ở trạng thái một phần để tránh hiểu nhầm là chưa có gì được tạo.

## 8. Ví dụ kết hợp ba mô hình trong lộ trình tạo dịch vụ

Giả sử lập trình viên tạo `order-status-api` từ catalog và muốn triển khai vào development.

**Giai đoạn 1 — Đồng bộ:** portal gửi metadata. API kiểm tra schema, owner, quyền và tên service; ghi operation cùng idempotency key; trả `202 Accepted` và `operationId`. Nếu request sai hoặc không đủ quyền, API trả lỗi ngay để người dùng sửa.

**Giai đoạn 2 — Bất đồng bộ:** workflow worker tạo repository, đăng ký catalog, cấp namespace và database, thiết lập pipeline rồi triển khai artifact. Mỗi bước cập nhật trạng thái operation. Nếu API cloud tạm thời lỗi, worker retry theo chính sách; nếu cần phê duyệt, operation chuyển sang `waiting_approval`.

**Giai đoạn 3 — Đối soát:** sau khi triển khai, controller theo dõi cấu hình mong muốn như image version, replica count, quota và policy. Nếu replica bị giảm hoặc tài nguyên drift, controller tính toán hành động điều chỉnh theo quyền và mức rủi ro đã cấu hình.

```mermaid
flowchart TD
    A[Developer gửi yêu cầu] --> B[API đồng bộ: validate và authorize]
    B -->|Request không hợp lệ| X[Trả lỗi để người dùng sửa]
    B -->|Hợp lệ| C[Ghi operation và trả operation ID]
    C --> D[Worker / workflow bất đồng bộ]
    D --> E[Tạo repository và cấp tài nguyên]
    E --> F[Build, policy check và deploy]
    F --> G[Operation succeeded]
    G --> H[Controller đối soát desired state]
    H --> I{Thực tế có drift?}
    I -->|Có| J[Điều chỉnh theo policy]
    J --> H
    I -->|Không| K[Tiếp tục quan sát]
    K --> H
```

Người dùng nhận được phản hồi nhanh khi gửi yêu cầu, có thể theo dõi tiến độ của công việc dài và biết rằng trạng thái dịch vụ sẽ tiếp tục được giám sát sau khi workflow khởi tạo kết thúc.

## 9. Bảo mật và quyền trong từng mô hình

Quyền cần được kiểm tra tại thời điểm tiếp nhận và tại thời điểm thực thi. Một người dùng có thể có quyền tạo yêu cầu nhưng không có quyền phê duyệt production. Trong thời gian operation chờ, membership hoặc policy cũng có thể thay đổi.

Các nguyên tắc cần áp dụng:

- Gắn operation với danh tính người yêu cầu, nhóm, service và phạm vi tài nguyên.
- Xác thực quyền trước khi tiếp nhận và kiểm tra lại trước thao tác nhạy cảm.
- Tách quyền của worker/controller theo chức năng; tránh dùng credential quản trị chung.
- Ghi audit cho yêu cầu, phê duyệt, thay đổi desired state và hành động reconcile.
- Kiểm soát ai được sửa desired state, ai được yêu cầu override và override tồn tại trong bao lâu.
- Bảo vệ status endpoint và event payload theo quyền của người xem.
- Có giới hạn tốc độ, quota và cơ chế ngắt hoặc tạm dừng controller khi phát hiện hành vi bất thường.

Đối với production, controller tự động sửa drift có thể ảnh hưởng lớn. Policy nên xác định thay đổi nào được tự động áp dụng, thay đổi nào chỉ cảnh báo và thay đổi nào cần phê duyệt.

## 10. Vận hành và quan sát các mô hình xử lý

Đội nền tảng cần đo cả thời gian xử lý và chất lượng hội tụ. Các chỉ số có thể gồm:

| Thành phần | Chỉ số | Điều cần phát hiện |
|---|---|---|
| API đồng bộ | Latency p50/p95/p99, tỷ lệ timeout và lỗi validation | Request chậm hoặc lỗi đầu vào tăng |
| Hàng đợi và worker | Queue depth, tuổi thông điệp lâu nhất, thời gian xử lý, retry count | Worker thiếu năng lực hoặc operation bị kẹt |
| Workflow | Tỷ lệ thành công, thời gian từng bước, operation ở trạng thái chờ | Dependency chậm hoặc phê duyệt tồn đọng |
| Reconciler | Số đối tượng cần reconcile, thời gian hội tụ, số lần thử, số đối tượng blocked | Controller không theo kịp hoặc liên tục thất bại |
| Tích hợp hệ thống nguồn | API error, rate limit, webhook delay và event lag | Sự cố ở connector hoặc hệ thống chuyên dụng |
| Trải nghiệm người dùng | Thời gian từ submit đến outcome, tỷ lệ tự phục vụ, số lần cần hỗ trợ | Người dùng không hoàn thành được công việc |

Log cần có correlation ID, operation ID, service ID và environment ID khi phù hợp. Tránh ghi dữ liệu nhạy cảm. Dashboard nên phân biệt lỗi do request, lỗi workflow, lỗi hệ thống nguồn và sai khác desired state để người trực có thể xác định đúng nơi cần xử lý.

## 11. Những sai lầm thường gặp

- **Giữ request mở cho tác vụ kéo dài:** dễ timeout và chiếm tài nguyên. Hãy tiếp nhận nhanh, trả operation ID và xử lý ở nền.
- **Coi `202 Accepted` là thành công cuối cùng:** người dùng hiểu nhầm tài nguyên đã sẵn sàng. Hãy mô tả rõ trạng thái tiếp nhận và cung cấp status endpoint.
- **Retry mọi lỗi:** lỗi policy hoặc đầu vào không tự hết khi thử lại. Hãy phân loại lỗi và đặt giới hạn retry.
- **Không chống request trùng:** client retry có thể tạo nhiều tài nguyên. Hãy dùng idempotency key và tra cứu trạng thái hệ thống nguồn.
- **Chỉ dùng event mà không có trạng thái bền vững:** event có thể mất hoặc đến sai thứ tự. Hãy duy trì operation record và status endpoint.
- **Reconcile bằng cách luôn ghi đè:** controller có thể phá hủy thay đổi hợp lệ hoặc dữ liệu. Hãy xác định nguồn có thẩm quyền và mức tự động hóa theo rủi ro.
- **Không giới hạn controller:** một lỗi logic có thể tạo vòng lặp gọi API liên tục. Hãy dùng backoff, rate limit, circuit breaker và điều kiện dừng.
- **Không có kế hoạch cho trạng thái một phần:** workflow thất bại giữa chừng để lại tài nguyên mồ côi. Hãy theo dõi từng bước và thiết kế compensation hoặc quy trình khắc phục.
- **Không kiểm tra lại quyền:** quyền có thể thay đổi khi operation đang chờ. Hãy kiểm tra lại trước hành động nhạy cảm.

## 12. Kết luận

Xử lý đồng bộ phù hợp với kiểm tra và thao tác ngắn cần phản hồi ngay. Công việc bất đồng bộ phù hợp với provisioning, build, deployment và các quy trình kéo dài cần operation ID cùng trạng thái theo dõi. Vòng lặp đối soát phù hợp với việc duy trì desired state và xử lý drift theo thời gian.

Một IDP trưởng thành thường kết hợp cả ba: API đồng bộ tiếp nhận và xác thực, workflow bất đồng bộ thực hiện thay đổi, controller đối soát để duy trì trạng thái sau đó. Để các mô hình hoạt động tin cậy, cần thiết kế trạng thái rõ ràng, idempotency, retry có giới hạn, xử lý lỗi từng bước, kiểm soát quyền và observability xuyên suốt. Việc lựa chọn nên dựa trên thời gian xử lý, tính chất công việc, mức độ thay đổi của trạng thái và rủi ro khi tự động điều chỉnh.
