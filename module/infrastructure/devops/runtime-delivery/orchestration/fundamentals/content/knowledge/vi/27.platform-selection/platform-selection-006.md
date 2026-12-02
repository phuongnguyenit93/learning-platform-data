# So sánh mức độ tự quản, khả năng quan sát và yêu cầu đội ngũ

## Mục tiêu bài học

Trong một hệ thống điều phối container, lựa chọn nền tảng quyết định đội ngũ có thể kiểm soát đến đâu, phải trực vận hành những thành phần nào và có đủ dữ liệu để giải thích sự cố hay không. Một nền tảng phù hợp cần đáp ứng yêu cầu của workload, đồng thời khớp với năng lực vận hành thực tế của tổ chức.

Sau bài học, người học có thể:

- Phân biệt nền tảng Kubernetes tự quản, Kubernetes được quản lý, nền tảng container dạng serverless và internal developer platform.
- Xác định trách nhiệm vận hành còn lại ở phía đội ngũ khi dùng từng loại nền tảng.
- Đánh giá khả năng quan sát qua metrics, logs, traces, events và quyền truy cập vào các lớp của hệ thống.
- Đối chiếu yêu cầu workload với kỹ năng, quy trình trực vận hành và nguồn lực của đội ngũ.
- Lập luận lựa chọn nền tảng dựa trên tổng chi phí, rủi ro, mức kiểm soát và khả năng phát triển lâu dài.

## 1. Ba trục cần đánh giá

### Mức độ tự quản

Mức độ tự quản thể hiện phần công việc mà tổ chức phải tự thiết kế, triển khai, cập nhật, bảo vệ và khôi phục. Mức kiểm soát cao thường đi cùng trách nhiệm vận hành lớn. Ngược lại, dịch vụ được quản lý có thể giảm công việc với control plane hoặc máy chủ, nhưng đội ngũ vẫn phải chịu trách nhiệm về ứng dụng, dữ liệu, cấu hình truy cập, giới hạn tài nguyên và cách workload tương tác với nền tảng.

Vì vậy, không nên chỉ hỏi “có dùng Kubernetes hay không”. Cần hỏi cụ thể ai quản lý API server, etcd, node, mạng, lưu trữ, phiên bản, chứng chỉ, bản sao lưu và thành phần mở rộng. Phạm vi dịch vụ của nhà cung cấp có thể khác nhau giữa các sản phẩm và gói dịch vụ.

### Khả năng quan sát

Khả năng quan sát (observability) là khả năng suy ra trạng thái bên trong của hệ thống từ dữ liệu mà hệ thống phát ra. Một bảng điều khiển có nhiều biểu đồ chưa chắc đã đủ. Khi một request chậm hoặc một Pod liên tục khởi động lại, đội ngũ cần lần theo được vấn đề qua ứng dụng, workload, node, mạng, lưu trữ và các thành phần điều phối liên quan.

Khả năng quan sát phụ thuộc vào ít nhất bốn yếu tố:

- **Độ phủ dữ liệu:** có metrics, logs, traces và events ở các lớp cần thiết hay không.
- **Độ chi tiết:** dữ liệu có đủ nhãn, thời điểm, mã định danh và ngữ cảnh để khoanh vùng hay không.
- **Quyền truy cập:** đội ngũ có xem được dữ liệu control plane, node, audit và nền tảng hay chỉ thấy số liệu ở cấp ứng dụng.
- **Khả năng hành động:** cảnh báo có gắn với SLO, runbook và người chịu trách nhiệm hay chỉ tạo thêm thông báo.

### Yêu cầu đối với đội ngũ

Năng lực vận hành không chỉ là số lượng kỹ sư. Cần tính đến kỹ năng Kubernetes và Linux, mạng, lưu trữ, bảo mật, tự động hóa, quan sát hệ thống, quản lý thay đổi, trực on-call và khả năng xử lý sự cố ngoài giờ. Một nền tảng đòi hỏi nhiều quyền kiểm soát nhưng không có người chịu trách nhiệm có thể tạo ra rủi ro lớn hơn lợi ích kỹ thuật.

## 2. Các mô hình nền tảng phổ biến

### Kubernetes tự quản

Đội ngũ tự triển khai và vận hành phần lớn hoặc toàn bộ cụm Kubernetes, thường trên máy chủ vật lý hoặc máy ảo do tổ chức quản lý. Đội ngũ có thể lựa chọn phiên bản, cấu hình control plane, CNI, CSI, chính sách mạng, cơ chế lưu trữ và công cụ quan sát theo nhu cầu.

Đổi lại, tổ chức phải chịu trách nhiệm về tính sẵn sàng của control plane, etcd, chứng chỉ, nâng cấp, bản vá, bảo mật node, sao lưu và phục hồi, cũng như tích hợp mạng và lưu trữ. Mô hình này phù hợp khi cần kiểm soát sâu, có ràng buộc về hạ tầng hoặc chủ quyền dữ liệu, và có đội ngũ đủ năng lực vận hành liên tục.

### Kubernetes được quản lý

Nhà cung cấp dịch vụ đám mây quản lý một phần cụm, thường bao gồm control plane và tính sẵn sàng của một số thành phần nền tảng. Đội ngũ vẫn quản lý workload, quyền truy cập, cấu hình mạng và lưu trữ, chính sách bảo mật, giới hạn tài nguyên, add-on và quy trình nâng cấp theo phạm vi dịch vụ đã chọn.

Các sản phẩm khác nhau có thể quản lý node theo cách khác nhau. Một số cung cấp node group do khách hàng cấu hình; một số có chế độ tự động quản lý phần lớn hạ tầng chạy workload. Do đó, cần đọc rõ ma trận trách nhiệm và điều kiện dịch vụ thay vì suy ra rằng “managed” có nghĩa là nhà cung cấp chịu trách nhiệm cho toàn bộ cluster.

Mô hình này thường cân bằng giữa quyền dùng API và hệ sinh thái Kubernetes với việc giảm gánh nặng vận hành control plane. Nó phù hợp với đội ngũ cần Kubernetes nhưng không muốn tự xây dựng toàn bộ lớp hạ tầng điều phối.

### Nền tảng container được quản lý hoặc serverless

Người dùng triển khai container hoặc ứng dụng thông qua một giao diện trừu tượng cao hơn. Nhà cung cấp thường quản lý máy chủ, bộ lập lịch và phần lớn vòng đời hạ tầng. Đội ngũ tập trung vào image, cấu hình ứng dụng, tài nguyên, kết nối dịch vụ, danh tính và chính sách triển khai.

Mô hình này giảm số thành phần phải trực tiếp vận hành và có thể phù hợp với dịch vụ stateless, tải biến động hoặc workload không cần quyền truy cập sâu vào node. Đổi lại, người dùng ít quyền điều chỉnh cấu hình cấp thấp hơn. Một số khả năng như chạy daemon trên mọi node, tùy biến CNI, truy cập host, dùng một số kiểu volume hoặc triển khai workload đặc thù có thể bị giới hạn.

Khả năng quan sát thường tập trung vào log, metrics và trạng thái ở cấp dịch vụ. Nếu cần chẩn đoán sâu ở cấp node hoặc control plane, phải xác nhận nền tảng có cung cấp dữ liệu đó hay không.

### Internal developer platform

Internal developer platform (IDP) là lớp công cụ và quy trình nội bộ giúp các nhóm phát triển tạo, triển khai và vận hành dịch vụ theo những đường đi đã được chuẩn hóa. IDP có thể cung cấp mẫu dự án, catalog dịch vụ, quy trình cấp môi trường, triển khai, phân quyền, quan sát và quản lý chi phí.

IDP không nhất thiết thay thế Kubernetes hay một nền tảng container. Nó có thể nằm trên Kubernetes tự quản, Kubernetes được quản lý hoặc nhiều môi trường khác nhau. Giá trị của IDP nằm ở việc giảm khác biệt giữa các nhóm và giúp nhà phát triển tự phục vụ trong những giới hạn an toàn. Tuy nhiên, xây dựng và duy trì IDP cần một nhóm platform engineering có trách nhiệm rõ ràng; nếu quy trình nội bộ quá phức tạp, IDP có thể trở thành một lớp vận hành mới.

### So sánh tổng quan

| Mô hình | Mức tự quản của tổ chức | Khả năng quan sát thường gặp | Năng lực đội ngũ cần có |
|---|---|---|---|
| Kubernetes tự quản | Cao; tổ chức chịu trách nhiệm gần như toàn bộ cluster và tích hợp hạ tầng | Có thể quan sát sâu nếu tự triển khai và duy trì đầy đủ telemetry; cũng dễ có khoảng trống nếu thiếu đầu tư | Cần kỹ năng Kubernetes, Linux, mạng, lưu trữ, bảo mật, tự động hóa và trực vận hành |
| Kubernetes được quản lý | Trung bình; nhà cung cấp quản lý một phần control plane hoặc node tùy dịch vụ | Thường có telemetry nền tảng tích hợp; quyền xem control plane và node phụ thuộc nhà cung cấp | Cần năng lực vận hành workload, IAM, mạng, lưu trữ, nâng cấp và xử lý sự cố trên Kubernetes |
| Container/serverless được quản lý | Thấp hơn ở lớp hạ tầng; nhà cung cấp xử lý phần lớn máy chủ và điều phối | Thường tốt ở cấp dịch vụ và ứng dụng; dữ liệu cấp thấp có thể hạn chế | Cần kỹ năng đóng gói ứng dụng, cấu hình, bảo mật, kết nối dịch vụ và quan sát ứng dụng |
| IDP nội bộ | Phụ thuộc nền tảng bên dưới; tổ chức tự định nghĩa trải nghiệm và quy tắc cho nhà phát triển | Có thể hợp nhất dữ liệu nhiều hệ thống nếu được thiết kế và tích hợp đúng | Cần nhóm platform engineering, sản phẩm nội bộ, tự động hóa và hỗ trợ các nhóm sử dụng |

Bảng này mô tả xu hướng chung. Một dịch vụ cụ thể có thể khác đáng kể tùy cấu hình, cấp dịch vụ, quyền truy cập và cách tổ chức triển khai.

## 3. Phân định trách nhiệm vận hành

Khi so sánh nền tảng, hãy lập danh sách thành phần và ghi rõ ai chịu trách nhiệm thiết kế, thay đổi, theo dõi và khôi phục. Ví dụ:

| Hạng mục | Kubernetes tự quản | Kubernetes được quản lý | Container/serverless được quản lý |
|---|---|---|---|
| Control plane và kho trạng thái cụm | Tổ chức triển khai, giám sát, sao lưu và phục hồi | Nhà cung cấp thường quản lý một phần hoặc toàn bộ control plane theo dịch vụ | Nhà cung cấp thường quản lý; khách hàng ít hoặc không truy cập trực tiếp |
| Node và runtime container | Tổ chức cấp phát, vá lỗi, nâng cấp và thay thế | Có thể do khách hàng, nhà cung cấp hoặc hai bên cùng quản lý | Thường do nhà cung cấp quản lý |
| Mạng và lưu trữ | Tổ chức chọn, tích hợp và vận hành CNI, CSI, hạ tầng liên quan | Nhà cung cấp cung cấp dịch vụ nền; khách hàng vẫn cấu hình và quản lý cách workload sử dụng | Dùng giao diện mạng/lưu trữ được nền tảng hỗ trợ; khả năng tùy biến thường thấp hơn |
| Workload và dữ liệu ứng dụng | Đội ngũ ứng dụng chịu trách nhiệm | Đội ngũ ứng dụng chịu trách nhiệm | Đội ngũ ứng dụng chịu trách nhiệm |
| Danh tính, phân quyền và chính sách | Tổ chức thiết kế và vận hành xuyên suốt | Chia sẻ giữa IAM của nhà cung cấp và quyền trong cluster | Dùng cơ chế danh tính và chính sách mà dịch vụ cung cấp |
| Telemetry và xử lý sự cố | Tổ chức xây dựng pipeline và trực xử lý toàn stack | Chia sẻ dữ liệu và trách nhiệm theo ranh giới dịch vụ | Tập trung vào ứng dụng và giao diện quan sát do dịch vụ cung cấp |

Ma trận thực tế phải dựa trên tài liệu của nhà cung cấp và hợp đồng dịch vụ. Với mỗi hạng mục, nên ghi rõ người thực hiện, người phê duyệt, nơi phát cảnh báo, thời gian hỗ trợ và cách khôi phục. Nếu không xác định được chủ sở hữu của một thành phần, đó là một khoảng trống vận hành cần xử lý trước khi đưa workload quan trọng lên nền tảng.

## 4. Đánh giá khả năng quan sát

Một hệ thống điều phối container có nhiều lớp. Telemetry cần nối được các lớp này để nhóm vận hành tìm ra nguyên nhân thay vì chỉ thấy biểu hiện cuối cùng.

| Loại dữ liệu | Câu hỏi có thể trả lời | Ví dụ trong môi trường container |
|---|---|---|
| Metrics | Tài nguyên hoặc dịch vụ đang thay đổi như thế nào? | CPU và memory của node/Pod, số lần restart, độ trễ request, tỷ lệ lỗi, hàng đợi, dung lượng volume |
| Logs | Thành phần đã ghi nhận điều gì tại một thời điểm? | Log ứng dụng, log runtime, log thành phần hệ thống, audit log nếu được cung cấp |
| Traces | Một request đi qua những thành phần nào và chậm ở đâu? | Thời gian tại gateway, service, database hoặc lời gọi dịch vụ phụ thuộc |
| Events | Bộ điều phối đã thực hiện hoặc ghi nhận sự kiện gì? | Pod không được schedule, image pull thất bại, probe thất bại, volume không mount được |

Với Kubernetes, cần xem xét tối thiểu các lớp sau:

1. **Ứng dụng:** request rate, error rate, latency, trạng thái dependency và trace theo request.
2. **Workload:** trạng thái Deployment/StatefulSet, số replica mong muốn và thực tế, rollout, restart, probe và autoscaling.
3. **Node và runtime:** mức sử dụng CPU, memory, disk, tình trạng node, áp lực tài nguyên và lỗi runtime.
4. **Mạng và lưu trữ:** lỗi DNS, kết nối, độ trễ, packet loss nếu có dữ liệu, tình trạng volume, dung lượng và lỗi mount.
5. **Control plane và bảo mật:** tình trạng API, lỗi scheduling, audit, thay đổi cấu hình và quyền truy cập; mức độ dữ liệu nhìn thấy phụ thuộc mô hình dịch vụ.

OpenTelemetry có thể chuẩn hóa việc phát và truyền telemetry từ ứng dụng; Prometheus và Grafana là những ví dụ phổ biến cho thu thập metrics và trực quan hóa. Đây là các lựa chọn triển khai, không phải điều kiện bắt buộc. Cần chọn công cụ theo khả năng tích hợp, chi phí lưu trữ, quyền truy cập, yêu cầu bảo mật và năng lực duy trì của đội ngũ.

Trước khi chấp nhận một nền tảng, hãy diễn tập các câu hỏi sau:

- Khi độ trễ tăng, có thể xác định request bị chậm ở ứng dụng, mạng, lưu trữ hay dịch vụ phụ thuộc không?
- Khi Pod không chạy, có thể tìm được nguyên nhân từ events, scheduling, image, tài nguyên hoặc volume không?
- Khi node mất kết nối, đội ngũ có nhận được cảnh báo và xác định được workload bị ảnh hưởng không?
- Có thể liên kết một lần triển khai với thay đổi về lỗi, độ trễ và mức sử dụng tài nguyên không?
- Ai nhận cảnh báo, runbook ở đâu và dữ liệu cần thiết có sẵn trong thời gian xử lý sự cố không?

Nếu chỉ có dashboard ở cấp ứng dụng nhưng không có dữ liệu đủ để phân biệt lỗi ứng dụng với lỗi nền tảng, khả năng quan sát chưa đáp ứng yêu cầu vận hành.

## 5. Đối chiếu với năng lực đội ngũ

Hãy đánh giá năng lực hiện có theo công việc phải làm, thay vì chọn nền tảng dựa trên tên gọi hoặc mức độ phổ biến.

| Năng lực | Khi tự quản Kubernetes | Khi dùng Kubernetes được quản lý | Khi dùng container/serverless được quản lý |
|---|---|---|---|
| Quản trị Linux, runtime và node | Cần sâu và thường xuyên | Cần đủ để chẩn đoán workload/node theo phạm vi quyền được cấp | Chủ yếu cần hiểu giới hạn runtime và cấu hình ứng dụng |
| Mạng và lưu trữ | Cần khả năng thiết kế, tích hợp và xử lý lỗi ở nhiều lớp | Cần cấu hình mạng, volume và xử lý phần trách nhiệm của khách hàng | Cần hiểu mô hình kết nối, lưu trữ và giới hạn của dịch vụ |
| Kubernetes và scheduling | Cần hiểu sâu control plane, scheduler và add-on | Cần hiểu API, workload, scheduling và cách dịch vụ quản lý cluster | Có thể không cần Kubernetes trực tiếp; cần hiểu mô hình triển khai của nền tảng |
| Bảo mật và phân quyền | Tổ chức chịu trách nhiệm thiết kế xuyên suốt | Cần kết hợp IAM của nhà cung cấp với quyền trong cluster | Cần quản lý danh tính, secrets, cấu hình và chính sách của dịch vụ |
| Quan sát và trực sự cố | Cần xây dựng pipeline và runbook cho toàn stack | Cần quan sát cả ranh giới nhà cung cấp và workload | Cần telemetry ứng dụng, kiểm tra giới hạn dịch vụ và quy trình hỗ trợ nhà cung cấp |

Ngoài kỹ năng, hãy kiểm tra mô hình sở hữu công việc:

- Có người chịu trách nhiệm cho nền tảng và có người chịu trách nhiệm cho từng dịch vụ không?
- Có lịch trực, kênh tiếp nhận sự cố, runbook và quy trình chuyển cấp không?
- Có thời gian và ngân sách cho nâng cấp, vá lỗi, diễn tập khôi phục và xử lý cảnh báo không?
- Khi một kỹ sư chủ chốt nghỉ phép hoặc rời nhóm, người khác có thể tiếp quản không?
- Nhóm phát triển có thể tự triển khai theo quy trình chuẩn mà không cần yêu cầu thủ công cho mọi thay đổi không?

Một đội ngũ nhỏ vẫn có thể vận hành workload quan trọng trên Kubernetes được quản lý nếu trách nhiệm được giới hạn rõ, dịch vụ có hỗ trợ phù hợp và quy trình trực vận hành thực tế. Ngược lại, dịch vụ serverless cũng không tự giải quyết các vấn đề về thiết kế ứng dụng, bảo mật, dữ liệu và xử lý sự cố.

## 6. Khung ra quyết định

Nên bắt đầu từ yêu cầu workload, sau đó đánh giá các nền tảng theo cùng một bộ tiêu chí. Những tiêu chí thường cần xem xét gồm:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Mức kiểm soát | Có cần quyền truy cập node, tùy biến mạng, storage driver, scheduler, CRD hoặc daemon chạy trên node không? |
| Ràng buộc hạ tầng và dữ liệu | Workload có phải chạy tại chỗ, trong vùng mạng riêng, môi trường air-gapped hoặc khu vực dữ liệu cụ thể không? |
| Khả năng quan sát | Có xem được dữ liệu ở các lớp cần thiết, xuất telemetry ra hệ thống hiện có và lưu dữ liệu đủ lâu không? |
| Độ tin cậy | Có đáp ứng yêu cầu sẵn sàng, phục hồi, backup, khôi phục thảm họa và thời gian hỗ trợ không? |
| Năng lực đội ngũ | Có đủ kỹ năng, người trực, quy trình và thời gian vận hành phần trách nhiệm còn lại không? |
| Tốc độ phát triển | Nhà phát triển có thể tạo môi trường, triển khai và rollback theo cách lặp lại được không? |
| Chi phí tổng thể | Tổng chi phí gồm hạ tầng, license, telemetry, hỗ trợ, nhân lực, trực vận hành và chi phí cơ hội là bao nhiêu? |
| Khả năng thay đổi | Có thể di chuyển workload và dữ liệu khi nhu cầu hoặc nhà cung cấp thay đổi không? |

Có thể chấm từng lựa chọn theo thang điểm 1–5, trong đó 1 là đáp ứng kém và 5 là đáp ứng tốt. Gán trọng số cho tiêu chí theo mức quan trọng của workload, rồi tính:

`Điểm lựa chọn = tổng (trọng số tiêu chí × điểm đáp ứng của nền tảng)`

Điểm số giúp làm rõ giả định và so sánh nhất quán, nhưng không thay thế điều kiện bắt buộc. Ví dụ, nếu dữ liệu phải ở một vùng cụ thể thì nền tảng không đáp ứng yêu cầu đó cần bị loại, dù tổng điểm ở các tiêu chí khác cao. Cũng cần ghi lại nguồn bằng chứng cho từng điểm: tài liệu dịch vụ, thử nghiệm, báo giá, kết quả diễn tập hoặc năng lực đã được xác nhận của đội ngũ.

Một quy trình lựa chọn thực tế có thể thực hiện theo các bước:

1. **Mô tả workload:** loại ứng dụng, trạng thái dữ liệu, mức tải, mô hình tăng tải, yêu cầu độ trễ, tính sẵn sàng và phụ thuộc bên ngoài.
2. **Xác định điều kiện bắt buộc:** nơi lưu dữ liệu, yêu cầu bảo mật, quyền truy cập hạ tầng, khả năng chạy workload đặc thù và giới hạn ngân sách.
3. **Lập ma trận trách nhiệm:** xác định ai quản lý từng thành phần và ai xử lý khi thành phần đó gặp sự cố.
4. **Kiểm chứng observability:** triển khai thử một dịch vụ đại diện, tạo lỗi có kiểm soát và xác nhận nhóm có thể tìm nguyên nhân bằng telemetry thực tế.
5. **Diễn tập vận hành:** thử rollout, rollback, autoscaling, mất node, lỗi volume, hết quota và khôi phục sau sự cố theo phạm vi nền tảng hỗ trợ.
6. **Tính tổng chi phí:** cộng cả công sức xây dựng, duy trì, trực vận hành, hỗ trợ, lưu trữ telemetry và chi phí chuyển đổi.
7. **Ghi quyết định:** nêu lựa chọn, phương án bị loại, giả định, rủi ro, người sở hữu và thời điểm đánh giá lại.

## 7. Chọn nền tảng theo tình huống

### Nhóm nhỏ, workload stateless và ít nhu cầu tùy biến

Một nhóm chủ yếu xây dựng API và worker, không có nhóm vận hành nền tảng riêng, có thể ưu tiên dịch vụ container được quản lý hoặc Kubernetes được quản lý với phạm vi vận hành đơn giản. Nhóm dành thời gian cho chất lượng ứng dụng, bảo mật, telemetry và quy trình phát hành. Trước khi chọn, cần xác nhận giới hạn về thời gian chạy, kết nối mạng, lưu trữ, autoscaling và cách xử lý tác vụ nền.

### Workload cần API Kubernetes và khả năng tùy biến

Nếu hệ thống cần CRD, operator, DaemonSet, chính sách mạng chi tiết hoặc tích hợp sâu với hệ sinh thái Kubernetes, Kubernetes được quản lý thường là điểm bắt đầu hợp lý. Kubernetes tự quản có thể phù hợp khi cần kiểm soát hạ tầng sâu, môi trường không được nhà cung cấp hỗ trợ hoặc có yêu cầu đặc biệt về mạng và dữ liệu. Lựa chọn tự quản chỉ bền vững khi có người sở hữu control plane, node, backup, nâng cấp và trực sự cố.

### Nhiều nhóm phát triển cùng triển khai dịch vụ

Khi nhiều nhóm dùng chung một hoặc nhiều cluster, chi phí phối hợp và khác biệt quy trình có thể tăng nhanh. Tổ chức có thể xây dựng IDP để chuẩn hóa catalog, mẫu triển khai, phân quyền, chính sách, logging, metrics, quy trình cấp môi trường và theo dõi chi phí. Nên bắt đầu từ những luồng công việc lặp lại và có nhu cầu rõ ràng; sau đó đo thời gian từ lúc yêu cầu đến lúc có môi trường, tỷ lệ triển khai thành công và số thao tác thủ công được loại bỏ.

### Môi trường tại chỗ hoặc bị giới hạn kết nối

Nếu workload phải chạy trong trung tâm dữ liệu riêng, vùng mạng cô lập hoặc môi trường air-gapped, tổ chức có thể cần nền tảng Kubernetes tự quản hoặc một giải pháp được hỗ trợ triển khai tại chỗ. Cần đánh giá khả năng cung cấp bản vá, registry image, backup, giám sát, hỗ trợ kỹ thuật và phục hồi khi không thể truy cập dịch vụ bên ngoài. Khả năng kiểm soát cao phải đi cùng kế hoạch nhân lực và vận hành dài hạn.

## 8. Ví dụ ra quyết định

Giả sử một nhóm có năm kỹ sư phát triển, chưa có nhóm SRE riêng, vận hành một API và một worker xử lý tác vụ. Tải thay đổi theo thời điểm, ứng dụng không cần truy cập trực tiếp vào node và nhóm cần log, metrics cùng cảnh báo độ trễ.

Nhóm có thể so sánh ba lựa chọn:

| Lựa chọn | Lợi ích trong tình huống này | Câu hỏi/rủi ro cần kiểm tra |
|---|---|---|
| Kubernetes tự quản | Kiểm soát cao, có thể tùy chỉnh sâu | Nhóm có đủ thời gian quản lý control plane, node, mạng, lưu trữ, nâng cấp và trực sự cố không? |
| Kubernetes được quản lý | Giữ được mô hình Kubernetes, giảm phần việc control plane | Phần node nào còn do nhóm quản lý? Có đủ người vận hành cluster và add-on không? |
| Container/serverless được quản lý | Giảm công việc hạ tầng, phù hợp với API và worker nếu dịch vụ hỗ trợ | Giới hạn thời gian chạy, tác vụ nền, scale-to-zero, kết nối, lưu trữ và telemetry có phù hợp không? |

Với các giả định đã nêu, nhóm nên thử nghiệm dịch vụ container được quản lý trước vì workload chưa cần quyền kiểm soát cấp node và đội ngũ chưa có người chuyên trách cluster. Đây là giả thuyết cần kiểm chứng: chạy thử API và worker, tạo tải tăng đột biến, kiểm tra thời gian scale, theo dõi lỗi và độ trễ, thử rollback, xác nhận cách lấy log/metrics và tính chi phí theo tải thực tế. Nếu thử nghiệm cho thấy giới hạn của nền tảng ảnh hưởng đến yêu cầu workload, nhóm có thể chuyển sang Kubernetes được quản lý.

Nếu sau này tổ chức có nhiều nhóm, yêu cầu chuẩn hóa triển khai và có nhóm platform engineering, có thể bổ sung IDP trên nền tảng đã chọn. Quyết định này không bắt buộc phải thực hiện ngay từ đầu; cần dựa trên mức độ lặp lại của nhu cầu và chi phí phối hợp quan sát được.

## 9. Những sai lầm thường gặp

- **Đồng nhất managed với không cần vận hành:** nhà cung cấp quản lý một số lớp, còn workload, danh tính, cấu hình, quota, bảo mật và quy trình khôi phục vẫn cần chủ sở hữu.
- **So sánh chỉ bằng giá hạ tầng:** bỏ qua thời gian kỹ sư, trực on-call, chi phí telemetry, hỗ trợ và công sức nâng cấp sẽ làm sai lệch tổng chi phí.
- **Coi dashboard là đủ:** biểu đồ không có ngữ cảnh, cảnh báo và runbook không giúp đội ngũ xác định nguyên nhân hoặc phục hồi nhanh.
- **Chọn tự quản chỉ vì muốn tránh khóa nhà cung cấp:** tự vận hành cũng tạo ra phụ thuộc vào kiến thức nội bộ, quy trình và công cụ riêng.
- **Xây IDP quá sớm:** nếu chỉ có ít dịch vụ và quy trình chưa lặp lại, lớp nền tảng nội bộ có thể làm tăng thời gian phát triển.
- **Không diễn tập lỗi:** một nền tảng chỉ được thử ở đường đi thành công chưa chứng minh được khả năng xử lý khi node, mạng, volume hoặc dịch vụ phụ thuộc gặp lỗi.

## 10. Tự kiểm tra

1. Một dịch vụ Kubernetes được quản lý có luôn đồng nghĩa nhà cung cấp chịu trách nhiệm về worker node và add-on không? Vì sao cần kiểm tra ma trận trách nhiệm?
2. Khi Pod liên tục restart nhưng metrics CPU và memory vẫn bình thường, những loại telemetry nào có thể giúp tìm nguyên nhân?
3. Một nhóm không có người trực vận hành cluster nhưng cần dùng CRD và operator nên đánh giá những phương án nào?
4. Vì sao chi phí nhân lực, trực sự cố và lưu trữ telemetry phải được tính vào tổng chi phí nền tảng?
5. Trong trường hợp nào IDP có thể tạo giá trị rõ rệt cho nhiều nhóm phát triển?

Khi trả lời, hãy liên hệ từng lựa chọn với workload cụ thể, trách nhiệm vận hành, dữ liệu cần quan sát và người sẽ xử lý khi có sự cố. Một quyết định tốt phải giải thích được cả lý do chọn nền tảng lẫn những công việc mà tổ chức cam kết đảm nhận sau khi triển khai.
