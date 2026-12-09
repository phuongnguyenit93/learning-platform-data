# Quyền sở hữu tài nguyên và xung đột giữa nhiều bộ điều khiển

Trong hệ thống khai báo, một tài nguyên thường được mô tả bằng trạng thái mong muốn (desired state). Bộ điều khiển (controller) quan sát trạng thái thực tế, so sánh với trạng thái mong muốn rồi thực hiện thay đổi để đưa hệ thống về trạng thái cần có. Cách làm này hoạt động tốt khi một controller có quyền điều khiển rõ ràng đối với phần trạng thái mà nó quản lý.

Vấn đề xuất hiện khi nhiều controller cùng tác động lên một tài nguyên. Nếu mỗi controller có một nguồn mong muốn khác nhau và đều cố ghi toàn bộ tài nguyên, chúng có thể liên tục ghi đè lẫn nhau. Hệ thống dao động, phát sinh reconciliation lặp, hoặc không đạt được trạng thái ổn định.

Để phối hợp đúng, cần xác định **ai sở hữu tài nguyên nào, ai sở hữu từng trường dữ liệu, controller nào được phép thay đổi phần nào và cách giải quyết khi hai yêu cầu mâu thuẫn**. Quyền sở hữu phải là một phần của thiết kế hệ thống khai báo, không nên chỉ dựa vào thứ tự chạy hoặc hành vi ghi cuối cùng.

## 1. Tài nguyên, trạng thái mong muốn và controller

Một tài nguyên (resource) là đối tượng mà hệ thống quản lý, ví dụ:

- Một workload cần chạy một số bản sao.
- Một dịch vụ có địa chỉ, cổng và cấu hình định tuyến.
- Một máy ảo có CPU, bộ nhớ và ổ đĩa.
- Một tài khoản có vai trò và quyền truy cập.
- Một tài nguyên dữ liệu có schema, chính sách lưu trữ và thời hạn.

Trạng thái mong muốn mô tả điều hệ thống cần đạt. Trạng thái thực tế (actual state) mô tả điều đang tồn tại. Controller liên tục quan sát chênh lệch giữa hai trạng thái và thực hiện hành động để hội tụ.

Một vòng reconciliation khái quát:

~~~text
Đọc desired state
       |
       v
Đọc actual state
       |
       v
Tính phần chênh lệch
       |
       v
Kiểm tra quyền sở hữu và chính sách
       |
       v
Áp dụng thay đổi được phép
       |
       v
Quan sát lại và lặp
~~~

Controller không nhất thiết thực hiện một chuỗi bước cố định từ đầu đến cuối. Nó liên tục đưa hệ thống về trạng thái mục tiêu dựa trên dữ liệu hiện tại. Vì vậy, một lần chạy có thể chưa hoàn tất toàn bộ công việc; lần reconcile tiếp theo tiếp tục từ trạng thái mới.

### Vì sao cần quyền sở hữu?

Giả sử một workload có các trường:

~~~yaml
spec:
  replicas: 4
  image: app:v2
  resources:
    limits:
      cpu: "2"
      memory: 2Gi
status:
  availableReplicas: 3
~~~

Có thể có nhiều thành phần quan tâm đến cùng tài nguyên:

- Nhóm triển khai quản lý image và cấu hình container.
- Bộ tự động co giãn quản lý số replicas.
- Bộ giám sát cập nhật trạng thái số replicas đang sẵn sàng.
- Bộ chính sách áp đặt giới hạn tài nguyên.

Nếu tất cả cùng ghi toàn bộ object, controller triển khai có thể đặt replicas = 4 trong khi autoscaler muốn 8; controller chính sách có thể sửa giới hạn CPU trong khi cấu hình triển khai lại khôi phục giá trị cũ. Những lần ghi liên tục làm hệ thống khó hội tụ.

Thiết kế cần xác định thành phần nào có quyền quyết định từng trường và cách các yêu cầu phối hợp với nhau.

## 2. Phân biệt quyền sở hữu tài nguyên và quyền sở hữu trường

Từ “ownership” thường được dùng cho nhiều khái niệm khác nhau. Cần phân biệt ít nhất ba lớp:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Quyền sở hữu vòng đời (lifecycle ownership) | Ai tạo, quản lý vòng đời hoặc chịu trách nhiệm xóa tài nguyên? | Một controller tạo tài nguyên con và theo dõi owner |
| Quyền sở hữu trường (field ownership) | Ai có quyền quản lý giá trị của từng trường? | Autoscaler quản lý replicas, deployment controller quản lý image |
| Quyền điều phối (coordination authority) | Ai phân xử khi nhiều bên muốn thay đổi cùng một phần? | Chính sách ưu tiên, bộ điều phối hoặc người quản trị |

Ba lớp này có thể thuộc các thành phần khác nhau. Một controller có thể sở hữu vòng đời của một object nhưng chỉ quản lý một phần field; một policy engine có thể không tạo object nhưng có quyền áp đặt giới hạn trên một số field.

### Owner reference không phải field ownership

Trong Kubernetes, owner reference biểu diễn quan hệ chủ sở hữu giữa các object, thường được dùng cho garbage collection. Nó giúp hệ thống biết object con gắn với object cha nào và có thể được dọn dẹp khi owner bị xóa theo chính sách tương ứng.

Owner reference không tự động xác định controller nào được ghi spec.replicas, image hay các field khác. Đó là một vấn đề khác với field management trong Server-Side Apply.

Tương tự, một tên field manager trong managedFields không có nghĩa manager đó là chủ sở hữu vòng đời của object. Khi thiết kế hệ thống, không nên dùng lẫn hai khái niệm.

## 3. Các kiểu xung đột thường gặp

### Hai controller ghi cùng một trường với giá trị khác nhau

Ví dụ:

- Controller triển khai mong muốn replicas = 4.
- Autoscaler mong muốn replicas = 8.

Nếu cả hai cùng áp dụng giá trị, mỗi lần reconcile có thể đảo ngược thay đổi của bên kia. Hệ thống rơi vào vòng lặp ghi đè:

~~~text
Controller A: replicas = 4
        |
        v
Controller B: replicas = 8
        |
        v
Controller A phát hiện lệch và ghi replicas = 4
        |
        v
Controller B phát hiện lệch và ghi replicas = 8
        |
       ...
~~~

Đây không đơn thuần là lỗi đồng thời. Hai bộ điều khiển đang đưa ra hai mục tiêu không tương thích cho cùng một field.

### Hai controller ghi cùng giá trị

Hai controller có thể cùng áp dụng giá trị replicas = 4. Hệ thống có thể không xuất hiện dao động ngay, nhưng quyền sở hữu vẫn chưa rõ. Nếu sau đó một bên đổi thành 6, xung đột mới xuất hiện.

Một số cơ chế field ownership cho phép nhiều manager cùng sở hữu một field khi tất cả cùng khai báo một giá trị. Điều đó không có nghĩa hai nguồn mong muốn độc lập có thể tùy ý thay đổi field đó. Khi giá trị phân kỳ, hệ thống vẫn cần quy tắc phân xử.

### Ghi đè cả object dù chỉ cần đổi một phần

Controller có thể đọc object hiện tại, thay đổi một field trong bản sao cũ rồi ghi toàn bộ object trở lại. Nếu controller khác đã cập nhật field khác sau lần đọc, thao tác ghi toàn bộ có thể xóa hoặc ghi đè thay đổi mới.

Đây là vấn đề đặc biệt phổ biến khi dùng read-modify-write với object lớn mà không có cơ chế concurrency hoặc patch phù hợp.

### Xung đột giữa desired state và thay đổi thủ công

Người vận hành có thể sửa trực tiếp một field để khắc phục sự cố. Nếu GitOps controller vẫn coi repository là nguồn mong muốn duy nhất, lần reconcile sau có thể hoàn nguyên thay đổi thủ công.

Điều đó có thể là đúng theo chính sách, nhưng cần có quy trình rõ ràng: thay đổi tạm thời được phép trong bao lâu, ai phê duyệt, có cần cập nhật nguồn khai báo chính thức không và controller có được phép hoàn nguyên ngay hay không.

### Xung đột giữa cấu hình và chính sách

Một nguồn khai báo có thể yêu cầu memory limit thấp để tiết kiệm chi phí; policy controller có thể yêu cầu mức tối thiểu để bảo đảm chất lượng dịch vụ. Hai giá trị không thể cùng đúng. Nếu hệ thống chỉ ghi đè qua lại, nó đang thiếu một bước hợp nhất hoặc phân xử chính sách.

## 4. Nguyên tắc single-writer cho từng trường

Một nguyên tắc thiết kế đơn giản và dễ vận hành là **mỗi field có một nguồn quyết định chính**. Các thành phần khác có thể đọc field đó, đề xuất thay đổi hoặc áp đặt ràng buộc, nhưng không cùng ghi một giá trị mong muốn độc lập.

Ví dụ phân công:

| Field | Nguồn sở hữu | Thành phần khác có thể làm gì? |
|---|---|---|
| spec.image | Bộ triển khai | Giám sát và đọc; policy có thể xác thực |
| spec.replicas | Autoscaler | Bộ triển khai không đặt lại sau khi bàn giao |
| spec.template.resources | Bộ cấu hình workload | Policy kiểm tra giới hạn và từ chối giá trị không hợp lệ |
| status.availableReplicas | Workload controller | Thành phần khác chỉ đọc |
| metadata.annotations.audit | Bộ kiểm toán | Các controller khác không ghi đè |

Single-writer không có nghĩa chỉ một controller được nhìn thấy object. Nhiều controller vẫn có thể đọc và quản lý những field khác nhau của cùng một object. Điều quan trọng là ranh giới ghi phải rõ.

### Phân vùng quyền sở hữu theo field

Một object có thể được chia thành các phần:

~~~text
Workload
├── spec.image                 -> Deployment Manager
├── spec.replicas              -> Autoscaler
├── spec.template.resources    -> Resource Policy / Workload Manager
├── metadata.labels.team       -> Platform Team
└── status.*                   -> Workload Controller
~~~

Sự phân chia này cho phép mỗi controller chỉ gửi phần trạng thái mà nó chịu trách nhiệm. Controller không nên serialize lại toàn bộ object từ một snapshot cũ nếu nó chỉ sở hữu một vài field.

### Khi một field cần nhiều nguồn đóng góp

Có trường hợp một giá trị là kết quả của nhiều đầu vào. Ví dụ, số replicas có thể phụ thuộc tải thực tế, ngân sách chi phí và giới hạn năng lực. Thay vì để ba controller cùng ghi replicas, có thể:

1. Mỗi thành phần ghi đề xuất riêng vào một resource hoặc field đầu vào.
2. Một bộ điều phối tổng hợp các đề xuất theo chính sách.
3. Bộ điều phối là writer duy nhất của replicas.

Như vậy, nhiều nguồn cùng đóng góp dữ liệu, nhưng chỉ một thành phần quyết định giá trị cuối cùng.

## 5. Shared ownership và điều kiện để dùng an toàn

Không phải mọi hệ thống đều yêu cầu một writer tuyệt đối cho toàn bộ field. Một số cơ chế cho phép nhiều actor cùng sở hữu field nếu chúng thống nhất giá trị hoặc nếu có quy tắc hợp nhất xác định.

Ví dụ, hai controller cùng thêm các annotation độc lập:

~~~yaml
metadata:
  annotations:
    platform.example.com/cost-center: "team-a"
    security.example.com/scan-status: "passed"
~~~

Nếu mỗi controller quản lý một key riêng, chúng có thể cùng cập nhật metadata mà không ghi đè lẫn nhau. Nhưng nếu cả hai cùng quản lý key cost-center với hai giá trị khác nhau, xung đột lại xuất hiện.

Shared ownership chỉ an toàn khi:

- Các bên có cùng ngữ nghĩa đối với field được chia sẻ.
- Quy tắc hợp nhất hoặc điều kiện đồng sở hữu được định nghĩa rõ.
- Có cách phát hiện giá trị phân kỳ.
- Quy trình chuyển giao quyền sở hữu được xác định.
- Không có vòng reconcile khiến các actor liên tục sửa nhau.

Không nên dùng shared ownership như một cách né tránh việc xác định ai chịu trách nhiệm cuối cùng.

## 6. Kubernetes Server-Side Apply và managed fields

Kubernetes Server-Side Apply (SSA) cung cấp cơ chế khai báo để nhiều field manager quản lý các phần khác nhau của cùng một object. API server lưu thông tin quản lý field trong metadata.managedFields.

Một field manager đại diện cho một actor áp dụng cấu hình. Manager nên có tên ổn định, phản ánh vai trò của controller hoặc công cụ triển khai, chẳng hạn deployment-controller hay platform-policy. Không nên tạo tên manager mới cho mỗi request, vì lịch sử ownership sẽ khó đọc và khó quản lý.

### Ví dụ hai manager quản lý hai phần khác nhau

Giả sử manager deployment áp dụng image:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  template:
    spec:
      containers:
        - name: app
          image: example/web:v2
~~~

Autoscaler quản lý replicas bằng một apply configuration riêng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 6
~~~

Nếu mỗi manager chỉ áp dụng các field mà nó sở hữu, chúng có thể cùng quản lý object mà không phải ghi lại toàn bộ cấu hình của nhau. API server theo dõi field ownership và có thể phát hiện khi một manager cố thay đổi field đang được manager khác sở hữu.

Trong thực tế, cần dùng đúng API, content type và phiên bản client hỗ trợ Server-Side Apply; ví dụ minh họa trên chỉ thể hiện phần cấu hình liên quan.

### managedFields ghi nhận điều gì?

managedFields là metadata do API server quản lý để ghi nhận field manager, operation, API version, thời điểm và tập field mà manager quản lý. Nó hữu ích khi điều tra:

- Manager nào đang sở hữu một field?
- Một lần apply đã quản lý những field nào?
- Có manager nào đang tranh chấp cùng một phần cấu hình?
- Vì sao một apply request phát sinh conflict?

managedFields là dữ liệu kỹ thuật về field management. Nó không thay thế tài liệu kiến trúc về quyền quyết định nghiệp vụ và không nên được chỉnh sửa thủ công như nguồn cấu hình chính.

### Xung đột khi thay đổi field do manager khác sở hữu

Giả sử deployment manager đã sở hữu spec.template.spec.containers[app].image. Một manager khác apply image khác. Nếu giá trị khác với giá trị đang được sở hữu, API server có thể trả conflict thay vì âm thầm ghi đè.

Conflict giúp phát hiện rằng hai actor đang bất đồng về quyền quản lý field. Controller cần xử lý conflict theo chính sách: sửa ranh giới field, phối hợp với manager hiện tại hoặc thực hiện chuyển quyền sở hữu có chủ đích.

### Force ownership không phải cách xử lý mặc định

Server-Side Apply có cơ chế force để một manager giành quyền sở hữu field đang xung đột. Đây là thao tác chuyển giao quyền quản lý và có thể thay đổi cấu hình mà manager khác đang dựa vào.

Chỉ nên dùng force khi:

- Có chủ sở hữu mới được xác nhận.
- Phạm vi field chuyển giao đã rõ.
- Chủ sở hữu cũ đã ngừng quản lý hoặc có quy trình bàn giao.
- Có kiểm tra tác động và khả năng khôi phục.

Không nên tự động force mọi conflict. Làm như vậy có thể che giấu lỗi kiến trúc và tạo vòng giành quyền sở hữu giữa các controller.

## 7. Chuyển giao quyền sở hữu field

Quyền sở hữu cần có quy trình chuyển giao, đặc biệt khi thay controller hoặc thay đổi kiến trúc.

Ví dụ, trước đây deployment manager quản lý replicas. Sau khi bật autoscaler, autoscaler cần trở thành writer của field này.

Một quy trình chuyển giao có thể gồm:

1. Xác định field sẽ bàn giao và giá trị mong muốn tại thời điểm chuyển.
2. Cập nhật deployment manager để ngừng áp dụng field replicas.
3. Xác nhận manager cũ không còn tranh chấp hoặc ghi lại field.
4. Cho autoscaler nhận quyền sở hữu và áp dụng giá trị hợp lệ.
5. Kiểm tra managedFields hoặc metadata tương đương.
6. Theo dõi các vòng reconcile tiếp theo để xác nhận không có controller cũ ghi ngược.

Trong SSA, manager có thể ngừng quản lý field bằng cách bỏ field khỏi cấu hình apply của mình. Nếu manager khác cũng sở hữu field, quyền của manager đó vẫn được giữ. Nếu không còn manager nào quản lý field, hành vi với giá trị field còn lại phụ thuộc cấu trúc, defaulting và ngữ nghĩa API; cần kiểm tra trước khi chuyển giao.

Chuyển giao không chỉ là đổi tên manager. Controller cũ phải thực sự ngừng đưa ra desired state cho field đó, nếu không nó sẽ tiếp tục tranh chấp sau bàn giao.

## 8. Optimistic concurrency và field ownership là hai vấn đề khác nhau

Một hệ thống API thường dùng optimistic concurrency để ngăn ghi đè dữ liệu dựa trên snapshot cũ. Ví dụ, Kubernetes dùng resourceVersion để nhận diện phiên bản object. Client đọc version V1, một client khác cập nhật thành V2, rồi client đầu cố ghi dựa trên V1. API server có thể từ chối vì version đã cũ.

Đây là xung đột phiên bản dữ liệu (stale write). Nó khác với xung đột field ownership:

| Loại xung đột | Câu hỏi | Cách xử lý |
|---|---|---|
| Stale version / optimistic concurrency | Object đã thay đổi kể từ lúc client đọc chưa? | Đọc lại trạng thái mới, tính lại thay đổi và thử lại có giới hạn |
| Field ownership conflict | Manager khác có quyền quản lý field mà request muốn thay đổi không? | Phối hợp, sửa phạm vi field hoặc chuyển quyền sở hữu có chủ đích |
| Business policy conflict | Hai yêu cầu nghiệp vụ có mâu thuẫn không? | Áp dụng quy tắc ưu tiên, từ chối hoặc yêu cầu quyết định |

Một request có thể gặp cả vấn đề version lẫn ownership. Retry với version mới không tự giải quyết một xung đột quyền sở hữu. Ngược lại, force ownership không phải cách sửa một lỗi do dữ liệu đọc đã cũ.

### Retry đúng cách

Khi gặp lỗi stale version:

1. Đọc lại object mới nhất.
2. Tính lại phần thay đổi từ desired state và actual state mới.
3. Chỉ cập nhật field mà controller sở hữu.
4. Thử lại với backoff và giới hạn số lần.
5. Nếu vẫn thất bại, ghi nhận conflict và để vòng reconcile tiếp theo xử lý.

Không nên retry cùng một payload cũ liên tục. Payload cũ có thể ghi đè dữ liệu vừa được cập nhật hoặc lặp lại cùng một lỗi.

## 9. Các chiến lược phối hợp nhiều controller

Không có một chiến lược ownership phù hợp với mọi hệ thống. Có thể chọn một trong các cách sau.

### Single-writer theo field

Mỗi field có một writer chính. Các controller khác đọc hoặc cung cấp đầu vào ở field riêng. Đây là lựa chọn dễ hiểu, dễ kiểm thử và thường nên ưu tiên.

### Phân chia theo vùng cấu hình

Một object được chia thành các vùng field không giao nhau. Ví dụ, controller mạng quản lý ingress rules; controller chứng chỉ quản lý certificate status; controller ứng dụng quản lý image và cấu hình chạy.

Phân vùng cần ổn định và được ghi thành hợp đồng. Nếu cấu trúc object thay đổi, cần xem lại ranh giới.

### Parent-child delegation

Controller cha quyết định chính sách hoặc giới hạn, controller con quyết định giá trị cụ thể trong giới hạn đó.

Ví dụ:

- Policy controller quy định replicas trong khoảng 2 đến 10.
- Autoscaler chọn giá trị hiện tại là 6.
- Workload controller quan sát replicas và tạo pod tương ứng.

Policy không ghi đè replicas liên tục; nó xác thực hoặc áp đặt constraint. Autoscaler sở hữu giá trị điều khiển trong miền được phép.

### Central arbitration

Khi nhiều nguồn thực sự cần đề xuất cùng một field, có thể tạo một bộ phân xử trung tâm. Các nguồn gửi đề xuất; bộ phân xử áp dụng chính sách ưu tiên, giới hạn, trọng số hoặc trạng thái nghiệp vụ để tạo ra một desired value duy nhất.

Ví dụ:

~~~text
Đề xuất từ autoscaler ----\
Đề xuất từ ngân sách ------> Policy / Arbitration Engine
Đề xuất từ vận hành -------/             |
                                         v
                                Desired replicas cuối
                                         |
                                         v
                                   Workload API
~~~

Chính sách phân xử cần xác định rõ điều xảy ra khi:

- Hai đề xuất có cùng mức ưu tiên.
- Không có đề xuất nào hợp lệ.
- Một nguồn bị mất kết nối.
- Đề xuất đã hết hạn.
- Giá trị cuối vượt giới hạn tài nguyên.

### Leader election

Leader election bảo đảm trong một nhóm replica của cùng một controller chỉ có một instance hoạt động với vai trò leader tại một thời điểm. Nó giúp tránh nhiều bản sao của cùng controller cùng reconcile và ghi đồng thời.

Tuy nhiên, leader election không giải quyết xung đột giữa hai loại controller khác nhau. Một deployment controller đang là leader và một autoscaler đang là leader của nhóm riêng vẫn có thể tranh chấp field replicas. Cần kết hợp leader election với field ownership và chính sách phối hợp.

### Last-write-wins

Last-write-wins chọn giá trị được ghi sau cùng. Cách này đơn giản nhưng phụ thuộc thứ tự thời gian, độ trễ mạng và lịch chạy. Một controller chậm có thể ghi một desired state cũ sau một controller mới hơn.

Chỉ nên dùng khi ngữ nghĩa nghiệp vụ thật sự chấp nhận quy tắc mới nhất thắng, có timestamp hoặc version đáng tin cậy và có cách xử lý bản ghi đến muộn. Không nên coi thứ tự request đến API là quy tắc ưu tiên nghiệp vụ.

## 10. Reconciliation loop cần tôn trọng ownership

Một controller tốt chỉ sửa phần trạng thái mà nó được giao quản lý. Vòng reconcile nên có cấu trúc:

1. Đọc object và trạng thái liên quan.
2. Xác định desired state của chính controller.
3. Xác định tập field controller sở hữu.
4. So sánh actual và desired trong phạm vi đó.
5. Tạo patch/apply chỉ chứa các field cần quản lý.
6. Xử lý conflict theo chính sách.
7. Quan sát lại kết quả và phát sự kiện nếu cần.

Controller cần có tính idempotent: áp dụng cùng một desired state nhiều lần không tạo ra thay đổi ngoài ý muốn. Nếu trạng thái đã đúng, lần reconcile nên không làm gì hoặc chỉ cập nhật thông tin quan sát cần thiết.

### Không lấy toàn bộ object cũ làm desired state

Một anti-pattern là đọc object hiện tại, thay một field rồi serialize toàn bộ object trở lại. Cách làm này có thể mang theo các field mà controller không sở hữu, gồm cả giá trị cũ và metadata do thành phần khác quản lý.

Nên tạo cấu hình apply nhỏ chỉ chứa các field thuộc quyền của controller. Với patch, chọn loại patch và precondition phù hợp; tránh merge mù quáng một object lớn.

### Tránh vòng lặp tự kích hoạt

Controller thường theo dõi sự kiện thay đổi object. Nếu mỗi lần reconcile đều ghi lại cùng một giá trị hoặc cập nhật annotation không cần thiết, nó có thể tự kích hoạt liên tục.

Các biện pháp:

- Chỉ ghi khi có thay đổi thực sự.
- Chuẩn hóa giá trị trước khi so sánh.
- Bỏ qua sự kiện do chính controller tạo nếu không cần xử lý lại, nhưng vẫn bảo đảm không bỏ sót thay đổi có ý nghĩa.
- Dùng retry/backoff khi gặp lỗi tạm thời.
- Đặt metric cho số lần reconcile, conflict, retry và thời gian hội tụ.

## 11. Ví dụ thiết kế nhiều controller cho một workload

Giả sử một dịch vụ web có ba nhu cầu:

- Nhóm phát hành muốn chọn image.
- Autoscaler muốn thay đổi replicas theo tải.
- Policy controller quy định giới hạn CPU và memory.

Một thiết kế ownership có thể là:

| Thành phần | Desired state do nó quyết định | Cách phối hợp |
|---|---|---|
| Release controller | Image, biến môi trường, cấu hình ứng dụng | Chỉ apply các field trong template mà release sở hữu |
| Autoscaler | Số replicas | Sở hữu replicas; dùng metric để tính giá trị |
| Policy controller | Giới hạn tài nguyên được phép | Validate/admit hoặc áp đặt constraint; không liên tục ghi đè field do release sở hữu nếu chưa có hợp đồng |
| Workload controller | Pod thực tế và trạng thái sẵn sàng | Quan sát spec, tạo pod và cập nhật status |

Một cấu hình minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 6
  template:
    spec:
      containers:
        - name: app
          image: example/web:v2
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Trong mô hình này, image và resources có thể thuộc release controller; replicas thuộc autoscaler. Policy controller kiểm tra rằng requests/limits nằm trong khoảng cho phép. Workload controller chịu trách nhiệm hiện thực hóa spec thành pod và cập nhật status.

Nếu policy muốn tăng memory limit, cần một trong các cách:

- Từ chối cấu hình không đạt policy để release controller sửa nguồn khai báo.
- Tạo đề xuất hoặc sự kiện để release controller cập nhật.
- Có một bước admission mutation với quy tắc rõ ràng và được phản ánh lại trong trạng thái mong muốn.

Policy controller không nên lặng lẽ ghi đè giá trị rồi để release controller khôi phục ở lần reconcile sau.

## 12. Quyền sở hữu, drift và nguồn sự thật

Drift là sự khác biệt giữa trạng thái mong muốn được công bố và trạng thái thực tế. Không phải mọi khác biệt đều là conflict:

- Drift do thay đổi ngoài ý muốn: cần reconcile để đưa về desired state.
- Thay đổi do controller khác sở hữu: không phải drift trong phạm vi controller hiện tại.
- Thay đổi thủ công được phê duyệt: có thể là một nguồn mong muốn mới hoặc ngoại lệ có thời hạn.
- Thay đổi do policy: cần được phản ánh trong mô hình hoặc xử lý bằng cơ chế admission/arbitration.

Mỗi field nên có nguồn sự thật (source of truth) rõ ràng. Nguồn đó có thể là Git, một API quản trị, một controller tự động hoặc một bộ điều phối. Nếu có nhiều nguồn, phải định nghĩa cách hợp nhất:

- Nguồn nào có ưu tiên?
- Giá trị nào được kế thừa?
- Field nào có thể override?
- Khi hai nguồn cùng khai báo field, lỗi hay chọn một nguồn?
- Một thay đổi tạm thời hết hạn thì khôi phục theo nguồn nào?

Một cấu hình nhiều lớp có thể dùng quy tắc precedence như:

~~~text
Organization policy
        >
Environment policy
        >
Application defaults
        >
Runtime suggestions
~~~

Nhưng thứ tự ưu tiên chỉ có ý nghĩa khi được thực thi nhất quán và có giải thích. Nếu các lớp ghi trực tiếp cùng một object mà không có bước merge, precedence trên giấy sẽ không ngăn được write conflict.

## 13. Quan sát và chẩn đoán xung đột

Khi nhiều controller cùng quản lý một hệ thống, cần quan sát được ai đã thay đổi điều gì và tại sao.

Các thông tin nên ghi nhận:

- Tên controller/field manager.
- Resource ID và field path liên quan.
- Giá trị mong muốn và giá trị thực tế tại thời điểm reconcile.
- Version/resourceVersion đã đọc và version được ghi.
- Loại conflict: stale version, field ownership hay policy conflict.
- Lý do retry, force transfer hoặc từ chối thay đổi.
- Thời gian từ khi desired state thay đổi đến khi hệ thống hội tụ.
- Số lần reconcile và số lần ghi không tạo thay đổi.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Reconcile duration | Thời gian một vòng điều khiển |
| Reconcile retries | Số lần thử lại |
| Ownership conflicts | Số conflict do field manager |
| Stale write conflicts | Số lần ghi dựa trên version cũ |
| Drift age | Thời gian một sai lệch tồn tại |
| Convergence time | Thời gian từ thay đổi desired đến khi actual đạt mục tiêu |
| Reconcile churn | Tần suất controller ghi hoặc kích hoạt mà không tiến gần trạng thái ổn định |

Khi điều tra, cần xem cả lịch sử thay đổi và ranh giới ownership. Chỉ nhìn giá trị hiện tại có thể không cho biết controller nào đang liên tục ghi đè.

## 14. Kiểm thử ownership và nhiều controller

Kiểm thử từng controller riêng lẻ chưa đủ. Cần kiểm tra cách chúng tương tác trên cùng một tài nguyên.

### Các tình huống cần kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Hai controller quản lý field khác nhau | Cả hai thay đổi được giữ |
| Hai manager cùng apply một giá trị | Hành vi ownership đúng theo cơ chế được chọn |
| Hai manager đổi cùng field sang giá trị khác | Conflict được phát hiện và xử lý theo chính sách |
| Manager cũ ngừng quản lý field | Manager mới nhận quyền sau quy trình bàn giao |
| Ghi dựa trên resourceVersion cũ | Stale write bị phát hiện; controller đọc lại và tính lại |
| Controller bị restart | Reconcile lại từ actual state mà không làm mất ownership |
| Người vận hành sửa thủ công | Hành vi theo chính sách drift/override đã định nghĩa |
| Object bị xóa hoặc thay thế | Lifecycle ownership và cleanup đúng |
| Một nguồn đề xuất bị mất kết nối | Bộ phân xử áp dụng fallback hoặc giữ trạng thái an toàn |
| Nhiều controller reconcile đồng thời | Không có vòng ghi đè hoặc trạng thái dao động kéo dài |

### Kiểm thử hội tụ

Một bài kiểm thử quan trọng là chạy nhiều vòng reconcile với các controller cùng hoạt động:

1. Khởi tạo object với trạng thái ban đầu.
2. Gửi desired state từ từng controller.
3. Cho các controller reconcile theo lịch hoặc đồng thời.
4. Quan sát object sau mỗi vòng.
5. Xác nhận trạng thái hội tụ về một kết quả thỏa mọi chính sách.
6. Tiếp tục chạy thêm vòng để kiểm tra trạng thái không dao động.

Không chỉ kiểm tra kết quả cuối; nên kiểm tra số lần ghi, conflict và thời gian hội tụ. Một hệ thống cuối cùng có giá trị đúng nhưng phải ghi đè hàng trăm lần vẫn là thiết kế có vấn đề.

## 15. Checklist thiết kế quyền sở hữu

Trước khi triển khai nhiều controller trên cùng tài nguyên, hãy trả lời:

1. Tài nguyên có những field nào và field nào cần được điều khiển?
2. Nguồn sự thật của từng field là gì?
3. Ai là writer chính của từng field?
4. Field nào được chia sẻ và quy tắc đồng sở hữu là gì?
5. Khi hai nguồn mâu thuẫn, hệ thống từ chối, phân xử hay chuyển quyền?
6. Owner reference, field ownership và quyền điều phối đã được phân biệt chưa?
7. Controller có chỉ apply phần field mình sở hữu không?
8. Có optimistic concurrency và retry dựa trên trạng thái mới không?
9. Quy trình chuyển giao ownership có thể kiểm tra và khôi phục không?
10. Có metric để phát hiện conflict, drift và reconcile churn không?
11. Integration test có chạy nhiều controller đồng thời không?
12. Thay đổi thủ công được xử lý như drift, override hay một nguồn desired state mới?

## Kết luận

Nhiều controller có thể cùng quản lý một tài nguyên nếu ranh giới quyền sở hữu được xác định rõ. Quyền sở hữu vòng đời, quyền sở hữu field và quyền phân xử là những khái niệm khác nhau. Thiết kế single-writer theo field thường dễ vận hành; khi cần nhiều nguồn đóng góp, hãy dùng phân vùng, delegation hoặc một bộ arbitration tạo ra giá trị mong muốn duy nhất. Kubernetes Server-Side Apply và managedFields giúp theo dõi field manager và phát hiện conflict, còn optimistic concurrency bảo vệ khỏi stale write. Controller cần chỉ thay đổi phần mình sở hữu, xử lý conflict có chủ đích và được kiểm thử về khả năng hội tụ. Khi đó, reconciliation loop sẽ đưa hệ thống về trạng thái ổn định thay vì tạo ra cuộc giằng co giữa các bộ điều khiển.
