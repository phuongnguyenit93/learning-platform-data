# Luồng từ yêu cầu người dùng đến tài nguyên được tạo và xác minh

## Một yêu cầu tự phục vụ phải đi hết hành trình

Trong Internal Developer Platform (IDP), người dùng có thể chọn một template, yêu cầu môi trường staging, tạo cơ sở dữ liệu hoặc đăng ký một tài nguyên dùng chung. Thao tác trên giao diện thường chỉ mất vài giây, nhưng công việc phía sau có thể gồm nhiều bước: xác thực người gọi, kiểm tra quyền, áp dụng chính sách, tạo tài nguyên trên hạ tầng, cấu hình kết nối, cấp thông tin truy cập và xác minh tài nguyên đã sẵn sàng.

Vì vậy, một yêu cầu được gửi thành công chưa có nghĩa tài nguyên đã được tạo thành công. Nền tảng cần theo dõi toàn bộ hành trình từ lúc tiếp nhận yêu cầu tới khi kiểm tra được trạng thái thực tế và công bố kết quả cho người dùng.

Một luồng tự phục vụ hoàn chỉnh thường có các giai đoạn:

1. Tiếp nhận yêu cầu từ Portal, CLI, API hoặc luồng Git.
2. Xác thực danh tính, kiểm tra quyền và xác nhận dữ liệu đầu vào.
3. Đánh giá chính sách, quota, giới hạn và khả năng đáp ứng.
4. Tạo một operation để điều phối công việc và theo dõi trạng thái.
5. Cấp phát tài nguyên và cấu hình các phụ thuộc cần thiết.
6. Đọc lại trạng thái thực tế, chạy các bước kiểm tra và xác minh kết quả.
7. Cập nhật catalog, trả trạng thái và hướng dẫn bước tiếp theo.

Các giai đoạn này có thể được triển khai bằng nhiều dịch vụ hoặc trong một hệ thống điều phối. Dù kiến trúc cụ thể ra sao, mỗi bước cần có đầu vào, kết quả, trách nhiệm và cách xử lý lỗi rõ ràng.

## Bức tranh kiến trúc tổng thể

Một kiến trúc phổ biến tách phần tiếp nhận yêu cầu khỏi phần thực thi dài hạn. Lớp API xử lý các kiểm tra ban đầu và ghi nhận operation. Bộ điều phối workflow thực hiện công việc ở chế độ nền, gọi các adapter để tương tác với hệ thống hạ tầng. Trạng thái operation được lưu lại để Portal, CLI hoặc hệ thống tích hợp có thể truy vấn.

```mermaid
flowchart TD
    U[Người dùng hoặc hệ thống tự động] --> I[Portal / CLI / API / Git]
    I --> G[API Gateway hoặc lớp tiếp nhận]
    G --> A[Xác thực danh tính và phân quyền]
    A --> V[Kiểm tra đầu vào và chính sách]
    V --> R[Tạo request và operation]
    R --> Q[Hàng đợi hoặc bộ điều phối workflow]
    Q --> P[Cấp phát tài nguyên]
    P --> C[Cấu hình phụ thuộc và quyền truy cập]
    C --> H[Kiểm tra trạng thái thực tế và health check]
    H --> D[Cập nhật catalog và kết quả]
    D --> S[Thông báo hoặc truy vấn trạng thái]
    S --> U
    P --> E[Xử lý lỗi, retry hoặc bù trừ]
    C --> E
    H --> E
    E --> D
```

Các thành phần chính có thể được hiểu như sau:

| Thành phần | Trách nhiệm |
|---|---|
| Điểm tiếp nhận | Nhận yêu cầu từ giao diện, chuẩn hóa định dạng và giới hạn request |
| Identity và authorization | Xác định người hoặc workload gọi, kiểm tra quyền trên hành động và tài nguyên |
| Validation và policy | Kiểm tra schema, quy tắc nghiệp vụ, quota, vùng và guardrail |
| Request store | Lưu yêu cầu gốc, người yêu cầu, dữ liệu cần thiết và mã tương quan |
| Operation/workflow engine | Điều phối các bước, trạng thái, timeout, retry và xử lý lỗi |
| Queue hoặc event bus | Tách thời gian tiếp nhận khỏi công việc chạy nền và truyền sự kiện giữa các thành phần |
| Provisioning adapters | Gọi API cloud, Kubernetes, hệ thống mạng, database hoặc công cụ hạ tầng |
| Verification | Đối chiếu kết quả thực tế với trạng thái mong muốn và kiểm tra khả năng sử dụng |
| Catalog và notification | Công bố thông tin tài nguyên, cập nhật trạng thái và thông báo kết quả |
| Audit và observability | Ghi lại hành động, sự kiện, thời gian, lỗi và dấu vết phục vụ vận hành |

Không phải hệ thống nào cũng cần một dịch vụ riêng cho từng dòng. Ở giai đoạn đầu, một ứng dụng có thể đảm nhiệm nhiều vai trò. Việc phân tách nên dựa trên yêu cầu về độ tin cậy, khả năng mở rộng, quyền sở hữu và mức độ độc lập cần thiết.

## Giai đoạn 1: Tiếp nhận và chuẩn hóa yêu cầu

### Nhiều lối vào, một hợp đồng nghiệp vụ

Người dùng có thể bắt đầu công việc qua Portal, CLI, API hoặc Git. Mỗi giao diện phù hợp với một ngữ cảnh khác nhau:

- Portal hướng dẫn người dùng chọn dịch vụ, template và cấu hình.
- CLI hỗ trợ thao tác nhanh trong terminal và script phát triển.
- API cho phép pipeline hoặc hệ thống khác tích hợp.
- Git thể hiện trạng thái mong muốn qua file khai báo và quy trình review.

Dù yêu cầu đến từ đâu, nền tảng nên chuẩn hóa chúng thành cùng một mô hình nghiệp vụ. Ví dụ, yêu cầu tạo môi trường có thể có service ID, environment name, region, resource profile và owner. Portal không nên tạo một loại môi trường khác với API chỉ vì dùng một bộ trường dữ liệu khác.

Ví dụ một request tạo môi trường staging:

```http
POST /v1/environments
Authorization: Bearer <access-token>
Idempotency-Key: 6c9d4b2a-...
Content-Type: application/json

{
  "serviceId": "orders-api",
  "environment": "staging",
  "region": "ap-southeast-1",
  "resourceProfile": "standard"
}
```

Đây là ví dụ về hợp đồng API; tên endpoint và trường thực tế phụ thuộc thiết kế nền tảng. Người dùng chỉ khai báo thông tin cần thiết cho kết quả. Các chi tiết như tên cluster, namespace, subnet hoặc tài khoản cloud nên được quyết định bởi cấu hình và chính sách của Platform khi chúng không phải lựa chọn nghiệp vụ cần thiết.

### Kiểm tra cấu trúc và chuẩn hóa dữ liệu

Ngay khi nhận request, API cần kiểm tra định dạng và schema:

- Trường bắt buộc có được cung cấp không?
- Kiểu dữ liệu và định dạng có hợp lệ không?
- Giá trị có nằm trong tập lựa chọn được hỗ trợ không?
- Tên tài nguyên có tuân thủ quy ước và giới hạn độ dài không?
- Phiên bản API hoặc loại tài nguyên có được hỗ trợ không?

Sau khi kiểm tra, hệ thống có thể chuẩn hóa chữ hoa/thường, giá trị mặc định, đơn vị và cách biểu diễn định danh. Không nên tự ý thay đổi dữ liệu làm thay đổi ý nghĩa yêu cầu. Các giá trị mặc định quan trọng cần được công bố để người dùng hiểu cấu hình cuối cùng.

Kiểm tra schema chỉ xác nhận request có cấu trúc hợp lệ. Nó chưa chứng minh người gọi có quyền tạo tài nguyên hoặc hạ tầng có thể đáp ứng yêu cầu.

## Giai đoạn 2: Xác thực danh tính và kiểm tra quyền

### Xác định ai đang yêu cầu

Nền tảng cần biết request được gửi bởi người dùng hay workload tự động. Portal và CLI thường đại diện cho một người dùng đã đăng nhập; pipeline có thể dùng danh tính workload. Danh tính cần được truyền xuyên suốt các bước để nền tảng biết ai khởi tạo yêu cầu, ai sở hữu tài nguyên và hành động nào được phép.

Không nên chỉ tin vào trường `owner` do client gửi. Client có thể khai báo nhóm sở hữu mong muốn, nhưng backend phải kiểm tra người gọi có quyền tạo hoặc thay mặt nhóm đó hay không. Tương tự, một token hợp lệ không đồng nghĩa với quyền thực hiện mọi thao tác.

### Phân quyền theo hành động và tài nguyên

Kiểm tra quyền nên xét ít nhất:

- Danh tính người hoặc workload gọi API.
- Hành động đang yêu cầu, ví dụ `environment:create` hay `database:delete`.
- Tài nguyên hoặc phạm vi đích, chẳng hạn service, nhóm, dự án hoặc môi trường.
- Ngữ cảnh bổ sung như môi trường production, vùng triển khai hoặc mức độ nhạy cảm.

Ví dụ, một thành viên có thể tạo môi trường development cho dịch vụ của nhóm nhưng không có quyền xóa database production. Quyền đọc trạng thái cũng có thể khác quyền thay đổi tài nguyên.

Đối với workflow chạy nền, cần xác định rõ danh tính nào được dùng khi thực thi. Nền tảng có thể lưu chủ thể khởi tạo và dùng một service identity có phạm vi quyền hẹp để thực hiện các bước hạ tầng. Không nên biến worker thành một tài khoản có quyền quản trị rộng chỉ để tránh xử lý phân quyền. Mọi thao tác thay mặt người dùng cần giữ được thông tin nguồn gốc trong audit.

Quyền cũng có thể thay đổi trong lúc workflow đang chạy. Với thao tác nhạy cảm hoặc kéo dài, nền tảng cần xác định thời điểm kiểm tra lại quyền, đặc biệt trước bước không thể đảo ngược như cấp quyền truy cập rộng hoặc thay đổi production.

## Giai đoạn 3: Validation, policy và kiểm tra khả năng đáp ứng

Sau khi xác thực người gọi, nền tảng kiểm tra yêu cầu có được phép và có thể thực hiện hay không. Các lớp kiểm tra thường gồm:

| Lớp kiểm tra | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Schema | Thiếu service ID hoặc resource profile sai kiểu | Trả lỗi đầu vào rõ trường liên quan |
| Nghiệp vụ | Service chưa đăng ký hoặc tên môi trường không hợp lệ | Yêu cầu không được chấp nhận cho tới khi dữ liệu được sửa |
| Quyền | Người gọi không thuộc nhóm sở hữu hoặc không có quyền trên tài nguyên | Từ chối với lý do phù hợp, không để lộ thông tin nhạy cảm |
| Policy | Vùng không được phép, cấu hình mạng vi phạm guardrail | Từ chối hoặc yêu cầu bước phê duyệt theo chính sách |
| Quota và capacity | Nhóm đã hết quota hoặc vùng đích không còn năng lực | Từ chối, yêu cầu chọn profile khác hoặc xếp hàng nếu có cơ chế hỗ trợ |
| Phụ thuộc | Template đã ngừng hỗ trợ hoặc hệ thống phụ thuộc đang bảo trì | Thông báo điều kiện chưa đáp ứng và hướng xử lý |

Nên phân biệt **validation** với **admission/policy**. Validation kiểm tra dữ liệu có hợp lệ theo cấu trúc và quy tắc nghiệp vụ không. Admission hoặc policy quyết định yêu cầu có được phép đi tiếp trong bối cảnh hiện tại không. Một request hợp lệ về mặt schema vẫn có thể bị từ chối do thiếu quyền, vượt quota hoặc vi phạm quy tắc bảo vệ.

Một số kiểm tra có thể chạy ở giao diện để phản hồi sớm, nhưng quyết định có thẩm quyền phải được thực thi ở backend. Ví dụ, Portal có thể ẩn vùng không được hỗ trợ để người dùng dễ chọn; API vẫn phải kiểm tra vùng đó khi request được gửi trực tiếp.

Với điều kiện phụ thuộc thay đổi theo thời gian như capacity, cần lưu ý rằng kết quả kiểm tra trước không đảm bảo tài nguyên vẫn còn khi workflow thực hiện. Nền tảng nên kiểm tra lại ở bước cấp phát hoặc xử lý xung đột một cách có kiểm soát.

## Giai đoạn 4: Tạo request và operation để theo dõi

### Phân biệt request với operation

**Request** mô tả điều người dùng yêu cầu và ngữ cảnh gửi yêu cầu. **Operation** biểu diễn tiến trình thực hiện yêu cầu đó. Một request có thể tạo một operation chính, và operation có thể gồm nhiều bước hoặc operation con.

Ví dụ, request tạo môi trường staging có thể tạo operation gồm các bước: cấp namespace, cấu hình quota, tạo secret, thiết lập quyền, đăng ký đích triển khai và chạy kiểm tra kết nối.

Việc tách request khỏi operation giúp nền tảng lưu được ý định ban đầu và theo dõi quá trình thực thi độc lập với kết nối HTTP của client.

### Xử lý yêu cầu dài bằng cơ chế bất đồng bộ

Nếu thao tác có thể hoàn tất trong thời gian ngắn và kết quả sẵn sàng ngay, API có thể trả kết quả đồng bộ. Với thao tác cần nhiều bước hoặc phụ thuộc hệ thống ngoài, cách phổ biến là trả `202 Accepted` cùng mã operation và đường dẫn truy vấn trạng thái.

Ví dụ phản hồi:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-8f31a
Content-Type: application/json

{
  "operationId": "op-8f31a",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op-8f31a"
}
```

`202 Accepted` có nghĩa request đã được tiếp nhận để xử lý. Nó không khẳng định tài nguyên đã sẵn sàng. Client có thể truy vấn `statusUrl`, nhận webhook hoặc dùng cơ chế thông báo khác nếu nền tảng hỗ trợ.

### Bảo đảm không tạo trùng khi gửi lại

Client có thể timeout sau khi server đã ghi nhận request. Nếu người dùng bấm gửi lại hoặc pipeline retry, nền tảng có nguy cơ tạo hai môi trường giống nhau. Khóa idempotency giúp nhận diện các lần gửi lại cùng một ý định trong phạm vi và thời hạn được quy định.

Nền tảng cần lưu mối liên hệ giữa khóa idempotency, chủ thể gọi và request đã tiếp nhận. Nếu khóa được dùng lại với nội dung khác, hệ thống cần trả lỗi phù hợp. Cơ chế này khác với việc chỉ kiểm tra tên tài nguyên đã tồn tại: một tài nguyên có thể đã tồn tại từ trước vì lý do khác, còn idempotency nhận diện lần thực thi của một yêu cầu cụ thể.

## Giai đoạn 5: Điều phối workflow và cấp phát tài nguyên

### Điều phối theo bước có thể quan sát

Workflow engine quản lý thứ tự, phụ thuộc và kết quả của từng bước. Với môi trường staging, một workflow có thể gồm:

1. Đọc cấu hình và xác định target theo service ID, region và resource profile.
2. Tạo hoặc xác nhận namespace hay môi trường tương ứng.
3. Áp dụng quota, network policy và cấu hình truy cập.
4. Tạo hoặc liên kết secret trong hệ thống quản lý bí mật.
5. Cấu hình quyền của workload và nhóm phát triển.
6. Đăng ký môi trường với pipeline hoặc hệ thống triển khai.
7. Ghi nhận tài nguyên trong catalog và lưu thông tin liên kết.

Mỗi bước cần có trạng thái, thời điểm bắt đầu/kết thúc, đầu ra cần thiết và thông tin lỗi. Không nên ghi toàn bộ bí mật hoặc dữ liệu nhạy cảm vào log của workflow. Những dữ liệu cần cho bước sau nên được lưu ở nơi phù hợp và chỉ truyền định danh hoặc tham chiếu an toàn.

### Tách điều phối khỏi adapter hạ tầng

Workflow nên mô tả công việc ở mức nghiệp vụ, còn adapter chịu trách nhiệm gọi hệ thống cụ thể. Ví dụ, bước “Tạo môi trường” có thể được thực hiện bằng Kubernetes API ở một nền tảng, hoặc bằng API của một nhà cung cấp cloud ở nền tảng khác.

Sự tách biệt này giúp thay đổi công cụ hoặc cách triển khai mà không buộc người dùng phải học lại hợp đồng nghiệp vụ. Adapter cần chuẩn hóa lỗi, timeout và kết quả để workflow không phụ thuộc vào cách từng hệ thống ngoài biểu diễn trạng thái.

### Quản lý trạng thái mong muốn và trạng thái thực tế

Một số tài nguyên được quản lý theo mô hình khai báo. Nền tảng lưu trạng thái mong muốn, sau đó controller hoặc reconciler liên tục quan sát trạng thái thực tế và đưa nó về gần trạng thái mong muốn. Trong mô hình này, một lần gọi API thành công có thể chỉ có nghĩa trạng thái mong muốn đã được ghi nhận; quá trình hội tụ còn tiếp tục sau đó.

Ví dụ, cấu hình yêu cầu môi trường có ba replica. Controller đọc cấu hình, tạo workload, quan sát số replica thực tế và tiếp tục điều chỉnh khi có sai lệch. Portal cần phân biệt “đã lưu cấu hình” với “môi trường đã sẵn sàng”.

Không phải mọi workflow đều cần controller liên tục. Một thao tác tạo repository hoặc cấp một tài nguyên một lần có thể dùng workflow tuần tự. Hãy chọn mô hình thực thi phù hợp với vòng đời và cách quản lý tài nguyên.

## Giai đoạn 6: Xử lý lỗi, retry và bù trừ

Trong một workflow nhiều bước, lỗi có thể xảy ra sau khi một số tài nguyên đã được tạo. Ví dụ, namespace và quota đã được tạo nhưng việc thiết lập quyền truy cập thất bại. Nếu chỉ trả trạng thái thất bại mà không ghi nhận tài nguyên đã tồn tại, người dùng sẽ không biết hệ thống đang ở trạng thái nào và lần thử tiếp theo có thể tạo ra tài nguyên trùng.

### Phân loại lỗi trước khi retry

- **Lỗi tạm thời**: timeout, lỗi mạng ngắn hạn, rate limit hoặc dịch vụ phụ thuộc tạm thời không khả dụng. Có thể retry với backoff và jitter theo giới hạn.
- **Lỗi đầu vào hoặc chính sách**: thiếu trường, sai cấu hình, không đủ quyền, vượt quota. Cần người dùng hoặc quản trị viên sửa điều kiện; retry tự động không giải quyết được.
- **Lỗi không rõ kết quả**: request tới hệ thống ngoài timeout nhưng không biết thao tác đã hoàn tất hay chưa. Cần truy vấn trạng thái hoặc dùng khóa idempotency trước khi gửi lại.
- **Lỗi không thể phục hồi tự động**: phụ thuộc bị xóa, cấu hình xung đột hoặc bước thủ công bắt buộc chưa hoàn tất. Cần dừng và cung cấp hướng xử lý.

Retry nên có giới hạn số lần, khoảng chờ tăng dần và điều kiện dừng. Retry vô hạn có thể làm quá tải hệ thống phụ thuộc hoặc kéo dài một operation không còn khả năng thành công.

### Bù trừ khi không thể rollback nguyên tử

Các hệ thống hạ tầng và dịch vụ ngoài thường không hỗ trợ một giao dịch nguyên tử bao trùm toàn bộ workflow. Nếu bước sau thất bại, nền tảng có thể cần thực hiện hành động bù trừ (*compensation*) để thu hồi những tài nguyên đã tạo, xóa quyền tạm hoặc đánh dấu trạng thái cần can thiệp.

Ví dụ:

| Bước đã hoàn tất | Bước sau thất bại | Hành động bù trừ có thể cân nhắc |
|---|---|---|
| Tạo namespace | Không áp dụng được network policy | Xóa namespace nếu an toàn, hoặc giữ lại ở trạng thái lỗi để điều tra |
| Tạo database | Không cấp được secret | Thu hồi database nếu chưa có dữ liệu cần giữ; nếu không, dừng và yêu cầu xử lý |
| Tạo repository | Không cấu hình được pipeline | Giữ repository ở trạng thái khởi tạo chưa hoàn tất và cung cấp đường dẫn xử lý |
| Cấp quyền tạm | Workflow bị hủy | Thu hồi quyền tạm và ghi audit |

Không phải lúc nào cũng nên xóa tất cả những gì đã tạo. Một repository đã có mã nguồn hoặc database đã nhận dữ liệu không thể bị xóa tùy tiện. Chính sách bù trừ phải xét khả năng đảo ngược, tác động dữ liệu và yêu cầu lưu giữ. Khi không thể tự động phục hồi an toàn, hãy đánh dấu operation cần can thiệp và cung cấp thông tin để người vận hành xử lý.

## Giai đoạn 7: Xác minh tài nguyên đã thực sự sẵn sàng

### Vì sao cần bước xác minh riêng?

API của hệ thống hạ tầng trả về thành công thường chỉ xác nhận một thao tác đã được chấp nhận hoặc một đối tượng đã được tạo. Điều đó chưa chứng minh tài nguyên có thể sử dụng. Một môi trường có thể đã tồn tại nhưng chưa có địa chỉ mạng, chưa gắn quyền, chưa nhận secret hoặc workload chưa sẵn sàng.

Do đó, Platform cần có bước xác minh sau cấp phát. Bước này kiểm tra trạng thái thực tế và những điều kiện tối thiểu để người dùng bắt đầu công việc.

### Các lớp xác minh

| Lớp xác minh | Ví dụ kiểm tra | Câu hỏi được trả lời |
|---|---|---|
| Tồn tại | Đọc lại resource ID từ hệ thống đích | Tài nguyên đã được tạo chưa? |
| Cấu hình | Đối chiếu region, profile, quota và tag với yêu cầu | Tài nguyên có đúng cấu hình mong muốn không? |
| Quyền truy cập | Kiểm tra role binding, service account hoặc quyền mạng | Đúng chủ thể có thể truy cập tài nguyên không? |
| Sẵn sàng | Kiểm tra trạng thái Ready, endpoint hoặc điều kiện phụ thuộc | Tài nguyên đã sẵn sàng để sử dụng chưa? |
| Khả năng sử dụng | Chạy smoke test hoặc kết nối thử có kiểm soát | Người dùng có thể thực hiện công việc cần thiết không? |
| Chính sách sau cấp phát | Kiểm tra cấu hình thực tế so với guardrail | Tài nguyên sau khi tạo vẫn đáp ứng chính sách không? |

Mức xác minh cần phù hợp với loại tài nguyên. Với repository, có thể kiểm tra repository tồn tại, quyền nhóm và pipeline khởi tạo. Với database, có thể kiểm tra trạng thái instance, kết nối từ workload được phép và việc secret đã được tạo. Với môi trường chạy ứng dụng, có thể kiểm tra workload Ready, endpoint phản hồi và health check đạt.

Không nên chạy kiểm tra xâm lấn hoặc tạo tải lớn chỉ để xác minh. Smoke test cần có giới hạn, tránh làm thay đổi dữ liệu production và dùng danh tính thử nghiệm có quyền tối thiểu.

### Xác minh theo trạng thái hội tụ

Với tài nguyên được quản lý khai báo, trạng thái có thể chuyển qua các giai đoạn như `Pending`, `Provisioning`, `Configuring`, `Verifying`, `Ready` hoặc `Failed`. Một controller có thể tiếp tục reconcile sau lần cấp phát ban đầu. Chỉ nên công bố `Ready` khi các điều kiện sẵn sàng đã được thỏa mãn theo định nghĩa của khả năng.

Nếu tài nguyên tồn tại nhưng một kiểm tra chưa đạt, hãy biểu diễn trạng thái cụ thể như `Degraded` hoặc `VerificationFailed` nếu mô hình trạng thái hỗ trợ. Người dùng cần biết phần nào đã hoàn tất, phần nào còn thiếu và liệu có thể sử dụng an toàn hay không.

## Giai đoạn 8: Công bố kết quả và đóng vòng phản hồi

Sau khi xác minh, Platform cập nhật catalog hoặc hệ thống quản lý tài nguyên với các thông tin cần thiết: resource ID, owner, environment, trạng thái, thời điểm tạo, liên kết tới dashboard và tài liệu. Thông tin nhạy cảm như mật khẩu hoặc token không nên xuất hiện trong catalog; chỉ lưu tham chiếu tới secret store nếu cần.

Người dùng cần nhận được một kết quả có thể hành động:

- Trạng thái cuối cùng và mã operation.
- Tên hoặc định danh tài nguyên đã tạo.
- Vùng hoặc môi trường tương ứng.
- Liên kết tới repository, pipeline, dashboard hoặc tài liệu.
- Điều kiện còn thiếu nếu tài nguyên chưa sẵn sàng.
- Hướng xử lý và mã tương quan nếu workflow thất bại.

Portal có thể hiển thị tiến độ và kết quả trên trang yêu cầu. CLI có thể cung cấp lệnh `operation status` để tra cứu. API có thể trả về resource representation hoặc trạng thái operation. Với Git, pipeline hoặc controller có thể ghi nhận kết quả áp dụng commit và báo trạng thái về nơi người dùng review.

Thông báo cần phân biệt ba thời điểm:

1. **Đã tiếp nhận**: nền tảng ghi nhận yêu cầu và tạo mã theo dõi.
2. **Đã thực hiện**: các bước cấp phát và cấu hình đã chạy.
3. **Đã xác minh**: tài nguyên đáp ứng điều kiện sẵn sàng đã công bố.

Sự phân biệt này giúp người dùng không nhầm việc gửi yêu cầu thành kết quả cuối cùng.

## Thiết kế mô hình trạng thái operation

Một operation cần có trạng thái dễ hiểu và chuyển đổi có quy tắc. Ví dụ:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `PENDING` | Request đã được ghi nhận, đang chờ worker | Theo dõi trạng thái |
| `VALIDATING` | Kiểm tra nghiệp vụ, quyền và policy | Chờ kết quả kiểm tra |
| `PROVISIONING` | Đang tạo tài nguyên | Chờ workflow tiếp tục |
| `CONFIGURING` | Đang cấu hình quyền, mạng hoặc phụ thuộc | Theo dõi bước hiện tại |
| `VERIFYING` | Đang kiểm tra trạng thái và khả năng sử dụng | Chờ kết quả xác minh |
| `SUCCEEDED` | Tài nguyên đã đáp ứng điều kiện hoàn tất | Truy cập tài nguyên |
| `FAILED` | Operation dừng do lỗi | Xem nguyên nhân và hướng xử lý |
| `CANCELLED` | Operation đã bị hủy theo quy tắc cho phép | Kiểm tra tài nguyên đã được tạo trước khi hủy |
| `REQUIRES_ATTENTION` | Cần người vận hành hoặc người dùng xử lý thủ công | Thực hiện bước được chỉ rõ |

Đây là tập trạng thái tham khảo. Nền tảng có thể chọn trạng thái ít hơn hoặc nhiều hơn, nhưng cần xác định rõ chuyển trạng thái nào hợp lệ. Trạng thái cuối cùng cũng không nên được thay đổi tùy tiện. Nếu tài nguyên đã `SUCCEEDED` nhưng sau đó bị lỗi vận hành, đó có thể là trạng thái sức khỏe của resource thay vì viết lại lịch sử operation.

Operation nên lưu:

- ID duy nhất, loại hành động và tài nguyên mục tiêu.
- Chủ thể khởi tạo và nhóm sở hữu.
- Thời điểm tiếp nhận, bắt đầu, cập nhật và kết thúc.
- Trạng thái tổng thể và bước hiện tại.
- Kết quả đã tạo hoặc định danh tài nguyên.
- Lỗi đã phân loại, số lần retry và correlation ID.
- Liên kết tới audit và log phù hợp với quyền truy cập.

Không nên đưa dữ liệu bí mật hoặc thông tin cá nhân không cần thiết vào bản ghi operation. Thời hạn lưu giữ cần phù hợp với yêu cầu kiểm toán, vận hành và quyền riêng tư.

## Quan sát và truy vết toàn bộ luồng

Một workflow có thể đi qua nhiều dịch vụ và hệ thống bên ngoài. Nếu mỗi thành phần ghi log bằng một mã khác nhau, đội vận hành khó kết nối sự kiện khi có lỗi. Nền tảng nên tạo request ID hoặc correlation ID ở điểm tiếp nhận và truyền nó qua workflow, adapter và hệ thống phụ thuộc khi có thể.

Các dữ liệu vận hành nên bao gồm:

- **Log**: sự kiện có cấu trúc, bước thực hiện, kết quả và thông tin lỗi đã được làm sạch.
- **Metric**: số request, tỷ lệ thành công, thời gian ở từng bước, số retry, hàng đợi và lỗi phụ thuộc.
- **Trace**: quan hệ giữa các lời gọi qua API, workflow và adapter để xác định nơi phát sinh độ trễ.
- **Audit**: chủ thể, hành động, tài nguyên, quyết định policy, thời điểm và kết quả.

Không ghi access token, mật khẩu, private key hoặc giá trị secret vào log, trace hay thông báo lỗi. Khi cần tham chiếu bí mật, sử dụng ID hoặc đường dẫn tới secret store với quyền truy cập phù hợp.

Các chỉ số hữu ích cho toàn bộ hành trình gồm:

| Chỉ số | Cách đo | Dùng để tìm vấn đề gì |
|---|---|---|
| Thời gian tiếp nhận | Từ lúc gửi tới lúc tạo operation | Điểm nghẽn ở API hoặc lưu request |
| Thời gian cấp phát | Thời gian của các bước provision | Hạ tầng hoặc adapter chậm |
| Thời gian xác minh | Từ lúc cấu hình xong tới lúc đạt điều kiện Ready | Health check, phụ thuộc hoặc controller chưa hội tụ |
| Tỷ lệ thành công | Operation đạt trạng thái cuối thành công trên tổng request hợp lệ | Chất lượng tổng thể của khả năng |
| Tỷ lệ cần can thiệp | Operation cần xử lý thủ công trên tổng operation | Mức tự động hóa và chất lượng phục hồi |
| Tỷ lệ retry | Số bước phải thử lại và nguyên nhân | Độ ổn định của phụ thuộc và chính sách retry |

Phân tích theo loại khả năng, vùng, template và bước workflow giúp xác định chính xác phần cần cải thiện. Một con số thời gian tổng thể có thể che khuất việc 90% thời gian nằm ở khâu chờ phê duyệt hoặc chờ cấp quota.

## Bảo vệ luồng từ đầu đến cuối

Một luồng tự phục vụ cần bảo vệ cả API, workflow, adapter và tài nguyên đích. Một số nguyên tắc quan trọng:

- Xác thực và phân quyền ở backend cho mọi lối vào; không dựa vào việc ẩn nút trên Portal.
- Dùng service identity riêng cho worker, giới hạn quyền theo hành động và phạm vi tài nguyên.
- Kiểm tra lại điều kiện quan trọng trước thao tác nhạy cảm hoặc không thể đảo ngược.
- Tách secret khỏi request, log, event payload và catalog; dùng secret manager để lưu và phân phối.
- Áp dụng quota, rate limit, giới hạn concurrency và timeout để bảo vệ hệ thống phụ thuộc.
- Ghi audit cho quyết định policy, thao tác cấp phát, thay đổi quyền và hành động bù trừ.
- Giới hạn quyền truy cập operation và log theo chủ thể, nhóm sở hữu và vai trò vận hành.
- Dùng allowlist hoặc policy cho vùng, loại tài nguyên và cấu hình được hỗ trợ.

Đối với event bus hoặc queue, cần bảo vệ quyền publish/consume, xác thực nguồn sự kiện và kiểm tra nội dung trước khi worker thực thi. Hệ thống cũng cần xử lý sự kiện trùng hoặc đến sai thứ tự nếu cơ chế truyền tin có thể xảy ra các trường hợp đó.

## Các tình huống lỗi cần thiết kế trước

### Người dùng gửi lại do timeout

API đã tạo operation nhưng phản hồi bị mất trên đường truyền. Client gửi lại request. Nền tảng dùng idempotency key để trả về operation cũ thay vì tạo một operation cấp phát mới.

### Hạ tầng tạo tài nguyên nhưng phản hồi bị mất

Adapter gọi hệ thống ngoài và bị timeout. Trước khi retry lệnh tạo, adapter truy vấn theo resource ID hoặc idempotency token để xác định tài nguyên đã tồn tại chưa. Nếu không thể xác định, operation chuyển sang trạng thái cần điều tra thay vì lặp vô hạn.

### Policy thay đổi khi workflow đang chạy

Một quy tắc bảo vệ mới có hiệu lực sau khi request được tiếp nhận. Với bước có tác động lớn, workflow đánh giá lại policy theo thời điểm thực thi hoặc theo phiên bản policy được quy định. Quyết định và phiên bản policy cần được ghi nhận để có thể giải thích kết quả.

### Tài nguyên đã tạo nhưng health check thất bại

Workflow không công bố `Ready`. Nó ghi rõ bước xác minh thất bại, giữ hoặc thu hồi tài nguyên theo chính sách bù trừ, rồi đưa ra hướng xử lý. Nếu tài nguyên có thể được sửa mà không tạo lại, operation có thể tiếp tục sau khi điều kiện được khắc phục.

### Người dùng hủy yêu cầu giữa chừng

Hủy operation không có nghĩa mọi thao tác đã thực hiện đều tự biến mất. Nền tảng cần xác định bước nào có thể dừng, bước nào cần hoàn tất an toàn và tài nguyên nào cần bù trừ. Kết quả hủy phải phản ánh trạng thái thực tế của tài nguyên.

## Ví dụ xuyên suốt: tạo và xác minh môi trường staging

Một lập trình viên muốn có môi trường staging cho `orders-api`. Họ chọn `standard` và vùng `ap-southeast-1` trên Portal rồi gửi yêu cầu.

**Tiếp nhận:** Portal gửi request tới API. API kiểm tra schema, xác thực người dùng và ghi nhận chủ thể, service ID cùng idempotency key. Nếu request đã được gửi trước đó với cùng khóa, API trả lại operation hiện có.

**Kiểm tra:** Platform xác minh người dùng thuộc nhóm có quyền quản lý `orders-api`, dịch vụ đã được đăng ký, vùng được hỗ trợ và nhóm còn quota. Policy kiểm tra profile tài nguyên, cấu hình mạng và các yêu cầu bảo vệ. Nếu thiếu quyền, request bị từ chối trước khi tạo tài nguyên.

**Điều phối:** API tạo operation `op-8f31a`, lưu trạng thái `PENDING` và trả `202 Accepted`. Worker nhận operation từ queue, chuyển sang `PROVISIONING` và gọi adapter hạ tầng.

**Cấp phát và cấu hình:** Adapter tạo môi trường, áp dụng quota và network policy. Workflow tạo hoặc liên kết secret, cấu hình service account và đăng ký môi trường làm đích triển khai cho pipeline. Mỗi bước ghi trạng thái và correlation ID.

**Xác minh:** Worker đọc lại resource từ hệ thống đích, kiểm tra profile, quyền truy cập, trạng thái Ready và kết nối thử từ workload được phép. Nếu tất cả điều kiện đạt, operation chuyển qua `VERIFYING` rồi `SUCCEEDED`.

**Công bố:** Catalog cập nhật môi trường staging với owner, resource ID và trạng thái. Portal hiển thị liên kết tới pipeline, dashboard và hướng dẫn sử dụng. Người dùng có thể bắt đầu triển khai.

Nếu kiểm tra kết nối thất bại, operation không được đánh dấu thành công. Nền tảng ghi rõ lỗi, giữ tài nguyên để sửa hoặc thực hiện bù trừ theo chính sách, rồi hiển thị bước tiếp theo. Người dùng có thể tra cứu cùng operation ID mà không phải đoán xem request ban đầu đã tạo tài nguyên hay chưa.

## Checklist thiết kế cho một luồng tự phục vụ

Trước khi công bố một khả năng, đội nền tảng nên kiểm tra:

- [ ] Request có schema và hợp đồng nghiệp vụ rõ ràng.
- [ ] Danh tính người dùng hoặc workload được xác định và lưu lại.
- [ ] Quyền, quota và policy được kiểm tra ở backend.
- [ ] Request và operation có định danh để truy vết.
- [ ] Client có thể retry an toàn khi timeout.
- [ ] Workflow có trạng thái, timeout, retry và điều kiện dừng rõ ràng.
- [ ] Adapter xử lý được kết quả không chắc chắn từ hệ thống ngoài.
- [ ] Có kế hoạch bù trừ hoặc can thiệp khi lỗi giữa chừng.
- [ ] Tài nguyên được xác minh theo điều kiện sẵn sàng thực tế.
- [ ] Catalog và giao diện chỉ công bố trạng thái đúng với kết quả đã xác minh.
- [ ] Log, metric, trace và audit có correlation ID và không làm lộ bí mật.
- [ ] Người dùng nhận được hướng xử lý khi request bị từ chối hoặc workflow thất bại.

Một luồng tự phục vụ đáng tin cậy đưa yêu cầu qua các bước có thể quan sát, áp dụng chính sách nhất quán và chỉ công bố kết quả khi tài nguyên đáp ứng điều kiện đã định. Khi thiết kế theo hành trình đó, Platform giúp lập trình viên tự hoàn thành công việc và giúp đội nền tảng kiểm soát, vận hành cũng như cải tiến dịch vụ một cách có hệ thống.
