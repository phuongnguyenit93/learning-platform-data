# Giới hạn đồng thời, hạn mức và phạm vi ảnh hưởng của tự động hóa

Internal Developer Platform (IDP) thường thực hiện nhiều công việc bất đồng bộ: tạo repository, cấp database, dựng môi trường, chạy pipeline, triển khai workload, đồng bộ service catalog và thu hồi tài nguyên. Những tác vụ này có thể mất từ vài giây đến nhiều phút, đồng thời phụ thuộc vào API của hệ thống khác như cloud provider, source control, Kubernetes, secrets manager hoặc nền tảng quan sát.

Nếu nền tảng nhận mọi yêu cầu và chạy ngay mà không giới hạn, một đợt yêu cầu tăng đột biến có thể làm cạn worker, vượt quota của nhà cung cấp, gây quá tải hệ thống phụ thuộc hoặc khiến một nhóm chiếm hết năng lực của các nhóm khác. Một workflow lỗi cũng có thể tạo ra nhiều lần thử lại và mở rộng phạm vi sự cố.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, giới hạn đồng thời, hạn mức và phạm vi ảnh hưởng là các cơ chế thiết kế để tự động hóa hoạt động ổn định khi tải tăng hoặc một thành phần gặp lỗi. Chúng giúp nền tảng quyết định yêu cầu nào được nhận, yêu cầu nào được xếp hàng, mức tài nguyên nào được phép sử dụng và lỗi có thể lan tới đâu.

## 1. Vì sao tự động hóa bất đồng bộ cần giới hạn?

Một thao tác tự phục vụ thường kích hoạt nhiều bước ở các hệ thống khác nhau. Ví dụ, yêu cầu tạo môi trường có thể tạo namespace, cấp database, tạo secret, cấu hình mạng, đăng ký catalog và khởi chạy pipeline. Mỗi bước tiêu thụ tài nguyên và có giới hạn riêng.

Khi có nhiều yêu cầu đồng thời, các vấn đề sau có thể xuất hiện:

- **Cạn năng lực worker:** số job đang chạy vượt số worker hoặc CPU, bộ nhớ và kết nối mà worker có thể xử lý.
- **Vượt giới hạn hệ thống phụ thuộc:** API của cloud provider, source control hoặc secrets manager trả lỗi throttling do vượt rate limit.
- **Tranh chấp tài nguyên:** một nhóm gửi nhiều yêu cầu dài khiến các nhóm khác phải chờ.
- **Hàng đợi tăng không kiểm soát:** hệ thống nhận yêu cầu nhanh hơn tốc độ xử lý, làm thời gian chờ kéo dài và tiêu tốn bộ nhớ lưu job.
- **Retry storm:** nhiều workflow đồng thời thử lại một dịch vụ đang lỗi, khiến tải tăng đúng lúc hệ thống yếu nhất.
- **Phạm vi sự cố lan rộng:** một workflow lỗi hoặc một tenant tiêu thụ quá mức làm ảnh hưởng tới toàn bộ nền tảng.
- **Chi phí ngoài dự kiến:** các job tự động tạo tài nguyên lớn hoặc lặp lại thao tác provisioning.

Giới hạn giúp hệ thống duy trì tải trong phạm vi có thể xử lý, phân bổ năng lực công bằng và từ chối hoặc trì hoãn yêu cầu khi cần. Một giới hạn tốt cần được công bố, có lý do, có trạng thái dễ hiểu và có cách điều chỉnh theo quy trình.

## 2. Phân biệt concurrency, rate limit, quota và capacity

Các thuật ngữ này liên quan nhưng kiểm soát những khía cạnh khác nhau.

| Khái niệm | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| Concurrency limit | Số tác vụ đang chạy cùng lúc | Một tenant chỉ có tối đa 5 workflow provisioning đang hoạt động |
| Rate limit | Tốc độ yêu cầu trong một khoảng thời gian | Một API nhận tối đa 60 yêu cầu mỗi phút từ một client |
| Quota | Tổng mức sử dụng được cấp trong một phạm vi hoặc chu kỳ | Một nhóm có tối đa 20 database development hoặc 2.000 CPU-hours mỗi tháng |
| Capacity | Năng lực thực tế mà hệ thống có thể cung cấp | Worker pool có thể xử lý khoảng 40 job đồng thời ở mức tải hiện tại |
| Queue limit | Số job chờ được phép lưu | Hàng đợi provisioning giữ tối đa 5.000 job đang chờ |
| Budget | Ngưỡng chi phí được phân bổ hoặc phê duyệt | Một nhóm có ngân sách cloud ước tính 10.000 đơn vị tiền mỗi tháng |

Một hệ thống có thể còn capacity nhưng tenant đã hết quota. Ngược lại, tenant còn quota nhưng worker pool đang bận và chưa thể nhận thêm công việc ngay. Rate limit kiểm soát tốc độ gửi yêu cầu, còn concurrency limit kiểm soát số công việc đang chiếm năng lực tại một thời điểm.

Không nên dùng một con số để thay thế tất cả các cơ chế. Ví dụ, giới hạn 10 job đang chạy không ngăn được một client gửi hàng nghìn yêu cầu mỗi giây vào API tiếp nhận. Rate limit bảo vệ điểm tiếp nhận; queue limit bảo vệ bộ nhớ và khả năng lưu job; concurrency limit bảo vệ worker và hệ thống phụ thuộc; quota kiểm soát mức sử dụng tổng thể.

## 3. Xác định phạm vi áp dụng của giới hạn

Giới hạn cần được đặt ở đúng phạm vi. Nếu chỉ có một giới hạn toàn cục, một nhóm có thể chiếm hết năng lực. Nếu chỉ có giới hạn theo tenant, tổng tải từ nhiều tenant vẫn có thể vượt capacity chung.

Các phạm vi thường gặp:

| Phạm vi | Đối tượng kiểm soát | Ví dụ giới hạn |
|---|---|---|
| Toàn nền tảng | Tổng năng lực của IDP hoặc worker pool | Tối đa 100 workflow provisioning đang chạy |
| Hệ thống phụ thuộc | API hoặc dịch vụ ngoài được gọi | Tối đa 20 yêu cầu đồng thời tới cloud API |
| Tổ chức / business unit | Nhóm thuộc một đơn vị | Tổng quota tài nguyên của khối sản phẩm |
| Team / tenant | Một nhóm người dùng hoặc tenant | Tối đa 5 job tạo môi trường đồng thời |
| Service | Một dịch vụ cụ thể | Tối đa 2 thao tác thay đổi cấu hình đang chạy |
| User / client | Một danh tính hoặc client | Tối đa 10 yêu cầu tạo job mỗi phút |
| Loại thao tác | Nhóm công việc có đặc tính tải giống nhau | Tối đa 15 job build cùng lúc |
| Resource pool | Một vùng hoặc nhóm tài nguyên | Tối đa 30 provisioning request trên một region |

Một yêu cầu có thể chịu nhiều giới hạn cùng lúc. Ví dụ, job provisioning cần có chỗ trong queue toàn cục, còn quota của team, concurrency của thao tác database và rate limit của cloud API. Hệ thống chỉ nên chuyển job sang bước tiếp theo khi tất cả điều kiện cần thiết đều đáp ứng.

```mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B[Authentication và authorization]
    B --> C[Rate limit theo user và tenant]
    C --> D[Quota và reservation]
    D --> E[Admission control và queue capacity]
    E --> F[Scheduler và fairness]
    F --> G[Concurrency limit của worker pool]
    G --> H[Concurrency / rate limit của dependency]
    H --> I[Thực thi workflow]
    I --> J[Giải phóng slot và cập nhật quota]
```

Sơ đồ thể hiện các lớp kiểm soát thường gặp. Thứ tự thực tế có thể thay đổi theo kiến trúc, nhưng nên kiểm tra những điều kiện rẻ và có thể từ chối sớm trước khi giữ tài nguyên thực thi đắt tiền.

### 3.1. Giới hạn phân cấp

Có thể tổ chức giới hạn theo cây: tổ chức cấp ngân sách cho business unit, business unit phân bổ quota cho team, team phân bổ mức sử dụng cho service. Giới hạn con không được vượt quyền sử dụng của giới hạn cha.

Nếu một team có quota 100 đơn vị nhưng business unit chỉ còn 20 đơn vị, team không thể tiêu thụ thêm 100. Bộ kiểm tra cần xác định giới hạn hiệu lực là mức thấp nhất còn khả dụng trong các phạm vi liên quan.

### 3.2. Giới hạn theo loại tài nguyên và thao tác

Không phải mọi job có chi phí như nhau. Tạo repository thường nhẹ hơn tạo cluster hoặc database lớn. Một pipeline build có thể tiêu thụ CPU trong vài phút; một thao tác đồng bộ catalog chủ yếu tiêu thụ API request. Nên tách queue hoặc concurrency pool theo đặc tính tải để một loại job không làm nghẽn tất cả loại còn lại.

## 4. Thiết kế concurrency limit

Concurrency limit giới hạn số tác vụ được thực thi đồng thời. Khi đạt ngưỡng, job mới có thể chờ trong queue, bị từ chối tạm thời hoặc được chuyển sang pool khác theo chính sách.

Ví dụ, nếu một worker pool có 20 worker và mỗi workflow provisioning có thể tạo nhiều lời gọi đồng thời, giới hạn 20 workflow không nhất thiết có nghĩa chỉ có 20 API call. Cần xem xét mức fan-out của từng job và giới hạn tại hệ thống phụ thuộc.

### 4.1. Semaphore và worker pool

Semaphore là cơ chế giới hạn số tác vụ được phép đi vào một vùng thực thi. Khi một tác vụ hoàn thành hoặc giải phóng slot, tác vụ đang chờ mới được nhận slot.

Worker pool có số worker hữu hạn giúp giới hạn số job xử lý song song. Tuy nhiên, cần thêm giới hạn theo tenant hoặc theo downstream nếu nhiều job cùng gọi một API có quota thấp hơn.

### 4.2. Concurrency theo tenant

Giới hạn riêng cho từng tenant giúp ngăn một nhóm chiếm hết worker. Ví dụ, nền tảng có thể cho phép tối đa 4 job provisioning đồng thời trên mỗi team và tối đa 40 job trên toàn hệ thống. Khi một team đã dùng 4 slot, job tiếp theo của team đó chờ, trong khi team khác vẫn có thể sử dụng phần capacity còn lại.

### 4.3. Concurrency theo dependency

Một workflow có thể gọi nhiều dịch vụ bên ngoài. Hãy giới hạn số request đồng thời tới từng dependency thay vì chỉ giới hạn workflow tổng thể. Nếu cloud API chỉ chịu được 10 thao tác tạo network cùng lúc, worker pool có 50 job vẫn cần semaphore riêng cho thao tác network.

### 4.4. Lease và giải phóng slot

Trong hệ thống phân tán, worker có thể chết hoặc mất kết nối khi đang giữ slot. Nếu slot không được giải phóng, năng lực bị khóa dù job không còn chạy. Có thể dùng lease có thời hạn, heartbeat hoặc cơ chế phục hồi trạng thái để giải phóng slot bị bỏ quên.

Không nên giải phóng slot chỉ vì hết timeout mà không kiểm tra job có còn chạy ở hệ thống đích hay không. Nếu thao tác tạo tài nguyên vẫn tiếp tục, cấp thêm slot có thể khiến concurrency thực tế vượt giới hạn. Lease cần gắn với trạng thái job và có cơ chế xác minh trước khi tái sử dụng.

## 5. Rate limit và thuật toán giới hạn tốc độ

Rate limit kiểm soát số yêu cầu được chấp nhận trong một khoảng thời gian. Nó thường được áp dụng ở API gateway, service API, worker gọi downstream hoặc client.

### 5.1. Fixed window

Fixed window chia thời gian thành các cửa sổ cố định, ví dụ mỗi phút cho phép 100 yêu cầu. Cách này đơn giản nhưng có thể tạo burst ở ranh giới cửa sổ: client gửi 100 yêu cầu ngay cuối phút và 100 yêu cầu ngay đầu phút kế tiếp.

### 5.2. Sliding window

Sliding window tính số yêu cầu trong khoảng thời gian trượt tính từ thời điểm hiện tại. Nó làm mượt ranh giới cửa sổ hơn nhưng cần lưu hoặc ước lượng lịch sử yêu cầu.

### 5.3. Token bucket

Token bucket cấp token theo tốc độ xác định. Mỗi yêu cầu tiêu thụ một hoặc nhiều token; token được tích lũy tới một mức tối đa. Cách này cho phép burst ngắn trong giới hạn bucket nhưng vẫn kiểm soát tốc độ trung bình.

Ví dụ, bucket có tốc độ nạp 10 token/giây và dung lượng 30 token cho phép một burst tối đa 30 yêu cầu nếu bucket đang đầy, sau đó yêu cầu được chấp nhận theo tốc độ token được nạp lại.

### 5.4. Leaky bucket

Leaky bucket xử lý yêu cầu theo tốc độ đầu ra ổn định. Yêu cầu đến nhanh được xếp hàng và rời hàng đợi theo nhịp đã định. Cách này giúp làm mượt tải nhưng cần giới hạn queue và chính sách khi queue đầy.

### 5.5. Chọn thuật toán

| Cơ chế | Điểm mạnh | Hạn chế | Phù hợp khi |
|---|---|---|---|
| Fixed window | Dễ triển khai và giải thích | Burst ở ranh giới cửa sổ | Giới hạn đơn giản theo phút hoặc giờ |
| Sliding window | Kiểm soát tốt hơn theo thời điểm | Tốn trạng thái hoặc tính toán hơn | Cần giới hạn chính xác trong cửa sổ trượt |
| Token bucket | Cho phép burst có kiểm soát | Cần chọn tốc độ nạp và dung lượng phù hợp | API cần chịu burst ngắn nhưng giữ tốc độ trung bình |
| Leaky bucket | Làm mượt tốc độ xử lý | Tạo độ trễ queue và cần xử lý hàng đợi đầy | Downstream cần tốc độ đầu ra ổn định |

Giới hạn cần áp dụng ở phía server. Client-side throttling giúp giảm tải nhưng không thể thay thế kiểm soát phía server vì client có thể lỗi, bị sửa đổi hoặc không tuân thủ.

## 6. Quota và reservation

Quota quy định mức sử dụng tối đa mà một chủ thể được phép tiêu thụ. Trong IDP, quota có thể giới hạn số tài nguyên, dung lượng, thời gian chạy, số workflow, chi phí hoặc mức sử dụng API.

### 6.1. Các loại quota

| Loại quota | Ví dụ | Cách tính |
|---|---|---|
| Số lượng tài nguyên | 10 database, 20 namespace | Đếm tài nguyên đang hoạt động hoặc đã đặt trước |
| Dung lượng | 2 TiB storage, 64 GiB RAM | Tổng mức cấp phát hoặc mức sử dụng theo quy định |
| Thời gian xử lý | 500 worker-hours/tháng | Tổng thời gian worker thực thi |
| Số yêu cầu | 1.000 provisioning request/ngày | Đếm yêu cầu hợp lệ theo chu kỳ |
| Đồng thời | 5 workflow đang chạy | Số slot đang được giữ |
| Chi phí | Ngân sách theo team hoặc service | Ước tính hoặc chi phí ghi nhận trong kỳ |

### 6.2. Kiểm tra quota khi nhận yêu cầu

Trước khi tạo tài nguyên, hệ thống cần xác định quota hiệu lực và mức tiêu thụ hiện tại. Nếu hai yêu cầu đồng thời cùng đọc thấy còn một slot rồi cùng tạo tài nguyên, quota có thể bị vượt. Vì vậy, kiểm tra và đặt trước quota cần có thao tác nguyên tử hoặc cơ chế reservation nhất quán.

### 6.3. Reservation và release

Reservation giữ trước một phần quota khi workflow được nhận. Khi provisioning thành công, reservation có thể chuyển thành mức sử dụng thực tế. Nếu yêu cầu bị hủy trước khi tài nguyên được tạo, reservation được giải phóng. Nếu workflow thất bại nhưng tài nguyên đã được tạo, không được giải phóng quota cho tới khi trạng thái thực tế được xác minh và tài nguyên đã được thu hồi hoặc chuyển sang trạng thái được quản lý.

Reservation cần có thời hạn hoặc lease để tránh giữ quota vô thời hạn khi workflow bị lỗi. Tuy nhiên, khi lease hết hạn, hệ thống phải kiểm tra side effect ở hệ thống đích trước khi giải phóng quota.

### 6.4. Quota cứng và quota mềm

Quota cứng chặn yêu cầu khi đạt ngưỡng. Quota mềm có thể cho phép vượt ngưỡng trong điều kiện nhất định nhưng phát cảnh báo, ghi nhận chi phí hoặc yêu cầu phê duyệt. Cần nêu rõ loại quota nào đang áp dụng để người dùng không nhầm cảnh báo với giới hạn thực thi.

## 7. Admission control và giới hạn hàng đợi

Admission control quyết định yêu cầu có được nhận vào hệ thống hay không. Kiểm soát này nên diễn ra sớm, trước khi hệ thống tiêu tốn nhiều tài nguyên xử lý một yêu cầu không thể thực hiện.

Một quy trình admission có thể kiểm tra:

1. Danh tính và quyền gửi yêu cầu.
2. Tính hợp lệ của dữ liệu và loại workflow.
3. Quota và reservation cần thiết.
4. Rate limit của người dùng, tenant và API.
5. Queue capacity và mức tải của worker pool.
6. Khả năng sẵn sàng của dependency quan trọng.
7. Policy và các điều kiện phê duyệt.

Nếu hệ thống chưa thể xử lý, nó có thể từ chối tạm thời với thông tin retry phù hợp hoặc nhận yêu cầu vào queue có giới hạn. Không nên nhận vô hạn chỉ để trả về trạng thái “đã tiếp nhận”, vì queue không giới hạn chỉ chuyển tình trạng quá tải từ worker sang bộ nhớ và thời gian chờ.

### 7.1. Bounded queue

Queue nên có giới hạn số lượng job hoặc tổng dung lượng payload. Khi queue đầy, hệ thống cần một hành vi rõ: trả lỗi tạm thời, yêu cầu client thử lại sau, chuyển sang queue khác nếu có năng lực hoặc từ chối loại job ít ưu tiên.

Payload trong queue nên chứa tham chiếu và dữ liệu tối thiểu, không nhúng secret hoặc tệp lớn không cần thiết. Lưu trữ job cần có retention và chính sách xóa sau khi hoàn tất.

### 7.2. Backpressure

Backpressure là cơ chế truyền tín hiệu rằng thành phần phía sau không thể nhận thêm tải ở tốc độ hiện tại. Thay vì tiếp tục đẩy job vào hệ thống đang quá tải, producer có thể giảm tốc độ, dừng gửi tạm thời hoặc nhận phản hồi để thử lại sau.

Backpressure có thể được thể hiện qua queue depth, thời gian chờ, worker utilization, downstream latency hoặc tín hiệu trực tiếp từ consumer. Cần kết hợp nhiều tín hiệu vì queue ngắn không nhất thiết có nghĩa hệ thống khỏe nếu mỗi job mất rất lâu để xử lý.

### 7.3. Load shedding

Khi quá tải, hệ thống có thể từ chối hoặc loại bỏ một phần công việc không thiết yếu để bảo vệ các chức năng quan trọng. Ví dụ, trì hoãn đồng bộ metadata không khẩn cấp để ưu tiên workflow khôi phục production. Load shedding cần dựa trên ưu tiên và hợp đồng dịch vụ, không nên loại bỏ job ngẫu nhiên mà không ghi nhận.

## 8. Công bằng và ưu tiên giữa các tenant

Trong nền tảng nhiều nhóm, một tenant không nên chiếm toàn bộ worker hoặc quota dùng chung chỉ vì gửi nhiều yêu cầu hơn. Cơ chế fairness giúp phân phối năng lực theo quy tắc đã công bố.

### 8.1. Round robin

Scheduler lần lượt lấy job từ các queue tenant theo vòng. Cách này dễ hiểu và giảm nguy cơ một tenant có queue lớn luôn được chạy trước. Tuy nhiên, nếu job có thời gian xử lý rất khác nhau, chia lượt theo số job có thể không công bằng về thời gian hoặc tài nguyên thực tế.

### 8.2. Weighted fairness

Có thể cấp trọng số cho nhóm hoặc loại workload. Nhóm có trọng số cao được nhận phần năng lực lớn hơn nhưng vẫn không được vượt giới hạn toàn cục và các quota khác. Trọng số cần có owner, lý do và lịch rà soát để tránh ưu tiên không minh bạch.

### 8.3. Priority queue

Job có mức ưu tiên khác nhau, chẳng hạn thao tác khôi phục production, provisioning thông thường và đồng bộ nền. Priority giúp xử lý công việc quan trọng trước nhưng có thể khiến job ưu tiên thấp bị đói tài nguyên (starvation). Cần giới hạn tỷ lệ năng lực dành cho từng lớp, aging hoặc cơ chế bảo đảm tối thiểu.

### 8.4. Fairness theo chi phí tài nguyên

Một job build ngắn và một job tạo cluster dài không tiêu thụ cùng lượng CPU, thời gian và API call. Chỉ chia lượt theo số job có thể không công bằng. Có thể tính theo worker time, resource units hoặc mức tiêu thụ ước tính, tùy khả năng đo và độ phức tạp mà tổ chức chấp nhận.

## 9. Giảm phạm vi ảnh hưởng bằng bulkhead

Bulkhead là nguyên tắc chia hệ thống thành các vùng độc lập để lỗi hoặc tải quá mức ở một vùng không làm sụp toàn bộ hệ thống. Tên gọi xuất phát từ các vách ngăn trên tàu: một khoang bị ngập không nhất thiết làm chìm tất cả khoang còn lại.

Trong IDP, có thể tạo bulkhead bằng cách:

- Tách worker pool cho provisioning, CI orchestration, catalog sync và tác vụ nền.
- Tách queue theo loại job hoặc mức ưu tiên.
- Giới hạn concurrency tới từng dependency.
- Tách credential và service account theo loại workflow.
- Phân vùng theo tenant hoặc môi trường khi rủi ro yêu cầu.
- Giới hạn số workflow fan-out hoặc số tài nguyên có thể tạo trong một yêu cầu.
- Tách control plane khỏi workload hoặc data plane khi kiến trúc yêu cầu.

Ví dụ, nếu API của nhà cung cấp cloud bị throttling, chỉ các job cần API đó nên bị chậm. Job cập nhật tài liệu catalog hoặc kiểm tra trạng thái nội bộ vẫn có thể tiếp tục nếu không phụ thuộc cùng hệ thống. Bulkhead không loại bỏ mọi lỗi nhưng giới hạn vùng chịu ảnh hưởng.

### 9.1. Bulkhead theo dependency

Mỗi dependency quan trọng nên có giới hạn kết nối, timeout, concurrency và queue riêng. Nếu mọi workflow dùng chung một connection pool, một dependency chậm có thể giữ hết kết nối và làm nghẽn các tác vụ không liên quan.

### 9.2. Bulkhead theo tenant

Tenant có thể có queue hoặc logical partition riêng cùng với giới hạn tiêu thụ. Một tenant bị lỗi hoặc gửi nhiều job không nên làm mất khả năng xử lý của tenant khác. Cần cân bằng giữa cách ly mạnh và chi phí duy trì nhiều pool riêng.

### 9.3. Bulkhead theo môi trường

Production, staging và development có thể có worker pool, quota hoặc priority khác nhau. Công việc thử nghiệm không nên làm cạn năng lực cần cho thao tác production quan trọng. Tuy vậy, ưu tiên production cần được xác định minh bạch và không tạo quyền vượt policy.

## 10. Retry, timeout và circuit breaker

Retry giúp vượt qua lỗi tạm thời, nhưng retry không giới hạn có thể làm quá tải nặng hơn. Một workflow nên phân loại lỗi trước khi thử lại.

### 10.1. Retry có backoff và jitter

Exponential backoff tăng khoảng chờ giữa các lần thử. Jitter thêm độ ngẫu nhiên để nhiều client không đồng loạt retry cùng thời điểm.

Ví dụ minh họa:

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
```

Giới hạn tổng số lần retry và tổng thời gian workflow. Không retry lỗi đầu vào, lỗi quyền hoặc vi phạm policy vì những lỗi đó không tự biến mất khi thử lại.

### 10.2. Retry budget

Retry budget giới hạn phần tải bổ sung do retry tạo ra trong một khoảng thời gian. Khi budget cạn, workflow có thể dừng retry tự động, chuyển sang trạng thái chờ hoặc yêu cầu can thiệp. Cơ chế này giúp retry không chiếm toàn bộ capacity trong lúc dependency gặp sự cố.

### 10.3. Timeout theo từng bước

Mỗi bước cần timeout phù hợp với đặc tính thao tác. Timeout quá ngắn tạo retry không cần thiết; timeout quá dài giữ worker và concurrency slot quá lâu. Nên có timeout cho kết nối, request và toàn workflow, đồng thời theo dõi thời gian thực tế để điều chỉnh.

### 10.4. Circuit breaker

Circuit breaker theo dõi lỗi của dependency và tạm ngừng gọi khi lỗi vượt ngưỡng. Sau thời gian chờ, hệ thống thử một số request ở trạng thái half-open để xác định dependency đã phục hồi chưa.

Khi circuit mở, workflow có thể được xếp hàng, trì hoãn hoặc trả trạng thái tạm thời. Circuit breaker giúp bảo vệ dependency và worker, nhưng cần giới hạn queue và thời gian chờ để tránh tích tụ job vô hạn.

### 10.5. Idempotency

Khi retry hoặc worker xử lý lại message, thao tác không được tạo side effect trùng. Mỗi yêu cầu nên có request ID hoặc idempotency key; bước tạo tài nguyên cần lưu resource ID đã tạo và kiểm tra trạng thái thực tế trước khi thử lại.

## 11. Ví dụ cấu hình giới hạn

Một policy minh họa cho workflow provisioning có thể được mô tả như sau:

```yaml
workflow: resource-provisioning
admission:
  max_queued_global: 2000
  max_queued_per_team: 100
concurrency:
  max_running_global: 40
  max_running_per_team: 4
  max_cloud_api_calls: 10
rate_limit:
  requests_per_minute_per_user: 20
  requests_per_minute_per_team: 120
quota:
  active_databases_per_team: 10
  monthly_resource_units_per_team: 500
retry:
  max_attempts: 5
  base_delay_seconds: 2
  max_delay_seconds: 120
  jitter: true
```

Các giá trị trên chỉ nhằm minh họa cấu trúc policy, không phải ngưỡng khuyến nghị cho mọi nền tảng. Khi áp dụng, cần đo thời gian xử lý, mức tiêu thụ, quota của nhà cung cấp, số tenant và SLO để chọn giá trị phù hợp.

Một policy thực tế cần bổ sung owner, phiên bản, phạm vi áp dụng, thời gian hiệu lực, cách xử lý khi vượt giới hạn và quy trình yêu cầu điều chỉnh. Nên lưu cấu hình dưới dạng có thể review và kiểm thử thay vì để các con số quan trọng nằm rải rác trong code.

## 12. Ví dụ xuyên suốt: đợt tạo môi trường hàng loạt

Giả sử nhiều nhóm cùng tạo môi trường thử nghiệm trước một đợt kiểm thử tích hợp. Mỗi yêu cầu tạo namespace, database, secret và pipeline. Nếu IDP chạy mọi job ngay lập tức, cloud API có thể bị throttling, worker pool cạn và một số nhóm không nhận được phản hồi.

Một thiết kế có kiểm soát có thể hoạt động như sau:

1. API admission xác thực danh tính, quyền và schema.
2. Rate limit giới hạn số yêu cầu mỗi phút theo user và team.
3. Quota kiểm tra số môi trường và tài nguyên mà team còn được phép tạo.
4. Queue có giới hạn nhận các job hợp lệ và trả request ID.
5. Scheduler phân phối job theo tenant để không nhóm nào chiếm hết worker.
6. Worker pool provisioning chỉ chạy số job tối đa đã cấu hình.
7. Semaphore riêng giới hạn số lời gọi đồng thời tới cloud API và secrets manager.
8. Khi downstream chậm, backpressure làm giảm tốc độ nhận hoặc thực thi job.
9. Retry có backoff và budget; circuit breaker tạm ngừng gọi dependency đang lỗi.
10. Dashboard hiển thị queue depth, thời gian chờ, job đang chạy, lỗi và quota còn lại.

Nhờ các giới hạn nhiều lớp, nền tảng có thể tiếp tục xử lý yêu cầu trong phạm vi capacity thay vì để toàn bộ hệ thống bị quá tải. Một nhóm có thể phải chờ lâu hơn nếu đã đạt concurrency limit của mình, nhưng các nhóm khác vẫn có cơ hội sử dụng năng lực chung.

## 13. Quan sát và điều chỉnh giới hạn

Giới hạn không nên được chọn một lần rồi bỏ quên. Đội nền tảng cần theo dõi tải thực tế, xu hướng sử dụng và tác động tới người dùng.

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| Queue depth | Số job đang chờ | Tăng liên tục hoặc thường xuyên chạm giới hạn |
| Queue wait time | Thời gian từ lúc nhận đến lúc worker bắt đầu | P95/P99 tăng dù job processing time ổn định |
| Active concurrency | Số job đang chạy | Thường xuyên chạm trần hoặc vượt giới hạn downstream |
| Worker utilization | Mức sử dụng worker/CPU/memory | Worker bận tối đa nhưng throughput không tăng |
| Rate-limit rejection | Số yêu cầu bị giới hạn tốc độ | Tăng đột biến hoặc tập trung ở một tenant |
| Quota utilization | Mức dùng so với quota | Tenant thường xuyên chạm ngưỡng hoặc quota dư thừa lớn |
| Retry rate | Tỷ lệ job phải thử lại | Tăng cùng lúc với lỗi dependency hoặc timeout |
| Circuit-open duration | Thời gian circuit breaker ở trạng thái mở | Dependency suy giảm kéo dài |
| Fairness by tenant | Phân bố thời gian chờ và năng lực giữa tenant | Một nhóm luôn bị đói tài nguyên hoặc chiếm phần lớn capacity |
| Downstream latency / throttling | Độ trễ và lỗi giới hạn từ hệ thống phụ thuộc | Worker bị giữ lâu hoặc API trả lỗi throttling |
| Cost per workflow | Chi phí ước tính cho mỗi loại workflow | Tăng do retry, tài nguyên dư hoặc job lặp |

Nên theo dõi phân vị P50, P95 và P99 thay vì chỉ trung bình. Thời gian trung bình có thể ổn định trong khi một nhóm người dùng phải chờ rất lâu. Phân tích theo tenant, loại workflow, môi trường và dependency giúp xác định đúng nơi nghẽn.

### 13.1. Chọn giới hạn ban đầu

Có thể bắt đầu bằng cách đo thời gian xử lý và mức tiêu thụ của một job điển hình, xác định giới hạn của dependency, đặt concurrency thận trọng và tăng dần trong môi trường có kiểm soát. Cần giữ headroom cho biến động tải và các tác vụ quan trọng.

### 13.2. Điều chỉnh động

Một số hệ thống điều chỉnh worker hoặc concurrency theo queue depth, latency và lỗi. Autoscaling worker không thay thế rate limit và quota. Nếu tăng worker nhanh hơn capacity của downstream, hệ thống chỉ chuyển điểm nghẽn sang dependency và có thể làm lỗi nặng hơn.

Điều chỉnh động cần có trần, tốc độ tăng/giảm hợp lý và tín hiệu bảo vệ. Khi downstream bị throttling, có thể cần giảm concurrency thay vì tiếp tục scale out.

## 14. Những sai lầm thường gặp

**Chỉ có giới hạn toàn cục.** Một tenant có thể chiếm hết worker. Hãy bổ sung giới hạn theo tenant và cơ chế fairness.

**Chỉ có giới hạn theo tenant.** Tổng tải từ nhiều tenant vẫn có thể vượt capacity. Cần giới hạn toàn cục và theo dependency.

**Nhầm rate limit với concurrency limit.** Giới hạn số yêu cầu mỗi phút không ngăn nhiều job dài chạy cùng lúc; giới hạn concurrency không ngăn API bị gọi với tốc độ quá cao.

**Queue không giới hạn.** Hệ thống tiếp nhận nhiều hơn khả năng xử lý và tích tụ job vô thời hạn. Hãy đặt queue capacity và backpressure.

**Retry không giới hạn.** Nhiều job cùng retry làm dependency quá tải hơn. Hãy dùng backoff, jitter, retry budget và circuit breaker.

**Không tính fan-out.** Một workflow có thể tạo hàng chục lời gọi downstream. Giới hạn số workflow không đủ để bảo vệ API đích; cần concurrency và rate limit riêng cho dependency.

**Giải phóng quota khi chưa xác minh side effect.** Workflow timeout nhưng tài nguyên có thể đã được tạo. Hãy kiểm tra trạng thái thực tế trước khi trả quota.

**Ưu tiên không có bảo đảm tối thiểu.** Job ưu tiên thấp có thể bị đói vô thời hạn. Hãy dùng fairness, aging hoặc phần capacity tối thiểu.

**Autoscaling không giới hạn.** Worker tăng nhanh có thể làm downstream sập hoặc chi phí tăng đột biến. Hãy đặt trần và scale theo sức khỏe dependency.

**Không giải thích khi bị giới hạn.** Người dùng không biết yêu cầu đang chờ, bị từ chối hay đã hết quota. Hãy trả lý do, phạm vi giới hạn và thời điểm có thể thử lại nếu xác định được.

## 15. Danh sách kiểm tra thiết kế

- [ ] Đã phân biệt concurrency, rate limit, quota, capacity, queue limit và budget.
- [ ] Có giới hạn toàn cục và giới hạn theo tenant hoặc loại thao tác khi cần.
- [ ] Đã xác định dependency nào có rate limit hoặc concurrency thấp hơn worker pool.
- [ ] Queue có giới hạn và hành vi rõ khi đầy.
- [ ] Admission control kiểm tra quyền, policy, quota và capacity trước khi nhận job.
- [ ] Có backpressure và load shedding phù hợp khi quá tải.
- [ ] Có cơ chế fairness và tránh starvation giữa tenant hoặc mức ưu tiên.
- [ ] Có bulkhead để giới hạn lỗi và tải theo dependency, tenant hoặc môi trường.
- [ ] Slot concurrency và reservation được giải phóng an toàn sau lỗi hoặc restart.
- [ ] Retry có backoff, jitter, giới hạn lần thử và retry budget.
- [ ] Có timeout, circuit breaker và idempotency cho side effect.
- [ ] Quota reservation được xác minh với trạng thái tài nguyên thực tế.
- [ ] Autoscaling có trần và xét sức khỏe của downstream.
- [ ] Dashboard theo dõi queue, latency, concurrency, quota, retry và fairness.
- [ ] Phản hồi API giải thích rõ yêu cầu bị giới hạn hoặc phải chờ.

## 16. Bài tập áp dụng

Thiết kế giới hạn cho một workflow cấp phát môi trường có các bước tạo namespace, database, secret và pipeline. Xác định capacity toàn cục, concurrency theo team, rate limit API, quota tài nguyên và giới hạn lời gọi tới từng dependency. Giải thích cách hệ thống xử lý khi queue đầy, cloud API bị throttling hoặc một team gửi số lượng yêu cầu tăng đột biến.

Sau đó mô phỏng một đợt tải lớn từ ba team với mức ưu tiên khác nhau. Chỉ ra scheduler phân phối worker ra sao, job nào được chờ, khi nào circuit breaker mở và cách tránh starvation. Chọn ba chỉ số để đánh giá fairness, hai chỉ số để đánh giá sức khỏe dependency và một chỉ số để phát hiện chi phí retry.

## Kết luận

Giới hạn đồng thời, rate limit, quota và capacity giải quyết các khía cạnh khác nhau của tải bất đồng bộ. IDP cần kết hợp chúng ở phạm vi toàn nền tảng, tenant, loại thao tác và dependency để bảo vệ worker, hệ thống phụ thuộc và trải nghiệm giữa các nhóm. Queue có giới hạn, admission control, backpressure, fairness, bulkhead và retry có kiểm soát giúp tự động hóa tiếp tục hoạt động khi tải tăng hoặc một thành phần suy giảm. Các giới hạn cần được quan sát, giải thích và điều chỉnh dựa trên dữ liệu thực tế để giữ phạm vi ảnh hưởng của sự cố ở mức có thể quản lý.
