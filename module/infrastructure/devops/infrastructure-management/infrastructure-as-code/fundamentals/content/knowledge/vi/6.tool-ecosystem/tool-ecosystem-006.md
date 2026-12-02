# Mô hình thực thi theo lần chạy và mô hình bộ điều khiển liên tục

Các công cụ Infrastructure as Code (IaC) có thể quản lý hạ tầng theo những cách vận hành khác nhau. Một số công cụ chờ người vận hành hoặc pipeline khởi chạy một lần thực thi, tính toán thay đổi rồi áp dụng sau khi được rà soát. Một số hệ thống khác duy trì bộ điều khiển liên tục: chúng thường xuyên quan sát tài nguyên và tự điều chỉnh khi trạng thái thực tế lệch khỏi trạng thái mong muốn.

Hai mô hình này thường được gọi là **run-based execution** (thực thi theo lần chạy) và **continuous controller** (bộ điều khiển liên tục). Chúng cùng có thể sử dụng cấu hình khai báo, nhưng khác nhau về thời điểm hoạt động, cách xử lý sai lệch, cơ chế phê duyệt, cách lặp lại và phạm vi trách nhiệm. Hiểu sự khác biệt giúp nhóm chọn công cụ phù hợp, tránh nhiều hệ thống cùng ghi đè một thuộc tính và thiết kế quy trình IaC an toàn.

## 1. Mô hình thực thi theo lần chạy là gì?

Trong mô hình thực thi theo lần chạy, công cụ chỉ bắt đầu một chu trình quản lý hạ tầng khi có tác nhân khởi chạy. Tác nhân đó có thể là kỹ sư vận hành, lệnh trong terminal, pipeline CI/CD, lịch chạy định kỳ hoặc một sự kiện đã được cấu hình.

Một chu trình phổ biến gồm:

1. Đọc mã cấu hình và các giá trị đầu vào.
2. Đọc state mà công cụ đang quản lý.
3. Truy vấn nền tảng đích để làm mới thông tin tài nguyên trong phạm vi công cụ hỗ trợ.
4. So sánh trạng thái quan sát được với trạng thái mong muốn.
5. Tạo kế hoạch thay đổi.
6. Rà soát, phê duyệt và áp dụng kế hoạch.
7. Kiểm tra kết quả và lưu state mới.

Ví dụ điển hình là một quy trình Terraform. Kỹ sư cập nhật mã, chạy plan để xem công cụ dự kiến tạo, cập nhật, thay thế hoặc xóa tài nguyên nào. Sau khi kiểm tra diff và kế hoạch, kỹ sư hoặc pipeline được phép chạy apply để thực hiện.

~~~mermaid
flowchart TD
    A["Thay đổi mã IaC hoặc đầu vào"] --> B["Người vận hành / pipeline khởi chạy"]
    B --> C["Đọc cấu hình và state"]
    C --> D["Quan sát tài nguyên trên nền tảng"]
    D --> E["Tính toán plan"]
    E --> F{"Rà soát và phê duyệt"}
    F -- "Từ chối / cần sửa" --> A
    F -- "Chấp thuận" --> G["Apply thay đổi"]
    G --> H["Xác minh kết quả và cập nhật state"]
    H --> I["Kết thúc lần chạy"]
~~~

Sau khi lần chạy kết thúc, công cụ thường không tiếp tục liên tục theo dõi và sửa mọi thay đổi ngoài mã. Một lần chạy mới cần được khởi động bằng thao tác khác, chẳng hạn một commit mới, một lịch kiểm tra drift hoặc một yêu cầu vận hành.

Điều này không có nghĩa mô hình theo lần chạy luôn phải được khởi động thủ công. Pipeline có thể tự động chạy khi có commit, lịch có thể chạy hằng ngày và nền tảng quản lý IaC có thể phát hiện drift theo lịch. Điểm đặc trưng là mỗi chu trình là một lần thực thi có điểm bắt đầu và kết thúc rõ ràng.

## 2. Mô hình bộ điều khiển liên tục là gì?

Bộ điều khiển liên tục là thành phần chạy lâu dài, lặp lại việc quan sát hệ thống và điều chỉnh tài nguyên để đưa trạng thái thực tế tiến gần trạng thái mong muốn. Nó thường hoạt động trong một control plane hoặc tiến trình nền.

Một controller điển hình thực hiện vòng lặp:

1. Đọc trạng thái mong muốn từ một nguồn đã xác định.
2. Quan sát trạng thái hiện tại của tài nguyên.
3. So sánh hai trạng thái.
4. Tính toán hành động cần thiết.
5. Thực hiện một hoặc nhiều thao tác.
6. Chờ sự kiện hoặc khoảng thời gian tiếp theo rồi lặp lại.

Trong Kubernetes, một Deployment khai báo số Pod mong muốn. Controller theo dõi số Pod đang tồn tại và tình trạng của chúng. Nếu một Pod bị xóa hoặc lỗi, controller nhận biết trạng thái không còn phù hợp và tạo Pod thay thế. Khi Pod mới sẵn sàng, trạng thái thực tế tiến gần mục tiêu đã khai báo.

~~~mermaid
flowchart TD
    A["Desired state trong API / nguồn cấu hình"] --> B["Controller đọc mục tiêu"]
    C["Quan sát trạng thái hiện tại"] --> D["So sánh và xác định sai lệch"]
    B --> D
    D --> E{"Đã đạt mục tiêu?"}
    E -- "Có" --> F["Chờ sự kiện / lần đồng bộ tiếp theo"]
    E -- "Chưa" --> G["Thực hiện điều chỉnh"]
    G --> H["Nền tảng xử lý thay đổi"]
    H --> C
    F --> B
~~~

Controller có thể được đánh thức bởi sự kiện, chẳng hạn một đối tượng thay đổi, một Pod biến mất hoặc một tài nguyên phụ thuộc cập nhật. Nhiều controller cũng có cơ chế đồng bộ định kỳ để phát hiện những thay đổi mà sự kiện chưa phản ánh đầy đủ.

Bộ điều khiển thường làm việc theo nguyên tắc **reconcile**: mỗi lần chạy ngắn của vòng lặp cố gắng đưa một đối tượng về trạng thái mong muốn. Nếu hành động thất bại, controller có thể ghi nhận lỗi, chờ một khoảng thời gian rồi thử lại. Do đó, trạng thái mong muốn thường được duy trì qua nhiều lần reconcile thay vì chỉ qua một lần apply.

## 3. So sánh hai mô hình

| Tiêu chí | Thực thi theo lần chạy | Bộ điều khiển liên tục |
|---|---|---|
| Thời điểm hoạt động | Khi người vận hành, pipeline, lịch hoặc sự kiện khởi chạy | Chạy lâu dài, phản ứng với sự kiện và/hoặc đồng bộ định kỳ |
| Vòng đời | Mỗi lần chạy có điểm bắt đầu và kết thúc | Lặp lại trong suốt thời gian controller hoạt động |
| Phát hiện sai lệch | Khi có lần chạy hoặc lần kiểm tra drift | Qua các vòng quan sát và reconcile |
| Thực hiện thay đổi | Thường qua plan rồi apply | Controller tự điều chỉnh trong phạm vi quyền được cấp |
| Rà soát trước thay đổi | Thường dễ tạo bước review/approval tách biệt | Thường dựa trên policy, quyền và kiểm soát thay đổi đã cấu hình |
| Khả năng phản ứng | Phụ thuộc tần suất chạy | Có thể phản ứng nhanh sau khi nhận biết thay đổi |
| Phạm vi thường gặp | Provisioning mạng, máy ảo, database, nền tảng cloud | Duy trì workload, replica, rollout và tài nguyên do controller sở hữu |
| Rủi ro nổi bật | Plan cũ, thay đổi đồng thời, apply một phần | Retry liên tục, dao động, nhiều controller tranh quyền |
| Cách kiểm tra | Xem plan, kết quả apply và lần chạy tiếp theo | Xem trạng thái đối tượng, sự kiện, log và kết quả reconcile |

Bảng trên mô tả khuynh hướng phổ biến. Một công cụ theo lần chạy có thể được tự động hóa rất cao; một controller liên tục cũng có thể bị giới hạn bởi policy, approval hoặc cửa sổ bảo trì. Cần đánh giá cơ chế thực tế của công cụ thay vì chỉ dựa vào tên gọi.

## 4. Hai mô hình cùng có thể dùng cấu hình khai báo

Cần phân biệt **cách mô tả cấu hình** với **cách thực thi cấu hình**.

- Declarative (khai báo) mô tả kết quả hoặc trạng thái mong muốn. Công cụ quyết định những thao tác cần thực hiện để đạt kết quả đó.
- Imperative (mệnh lệnh) mô tả chuỗi thao tác cụ thể và thứ tự thực hiện.
- Run-based và continuous controller mô tả thời điểm, cách khởi chạy và lặp lại quá trình điều chỉnh.

Vì vậy, một công cụ thực thi theo lần chạy vẫn có thể dùng cấu hình khai báo. Terraform là ví dụ: người viết mô tả resource và thuộc tính, sau đó công cụ tính toán plan trong một lần chạy.

Một controller liên tục cũng thường dùng cấu hình khai báo. Kubernetes Deployment mô tả số replica, image và chiến lược rollout; controller quyết định khi nào tạo hoặc thay thế Pod.

Không nên xem run-based là imperative hoặc continuous là declarative. Đây là hai trục phân loại khác nhau.

## 5. Ai khởi chạy, ai quyết định và ai thực hiện?

Mô hình theo lần chạy thường có ranh giới trách nhiệm dễ nhận biết:

- Người viết mã quyết định trạng thái mong muốn.
- Người vận hành hoặc pipeline khởi chạy lần thực thi.
- Công cụ IaC tính toán plan.
- Người có quyền rà soát và phê duyệt tác động.
- Provider gọi API nền tảng để thực hiện thay đổi.
- State ghi nhận mối liên hệ giữa cấu hình và tài nguyên được quản lý.

Trong mô hình controller liên tục, trách nhiệm được phân bố theo cách khác:

- Người vận hành hoặc pipeline cập nhật desired state.
- API server hoặc nguồn cấu hình lưu mục tiêu.
- Controller quan sát mục tiêu và actual state.
- Controller quyết định hành động reconcile theo logic của nó.
- Nền tảng thực hiện thao tác tạo, cập nhật hoặc xóa.
- Status, event và log phản ánh kết quả điều khiển.

Điều quan trọng là controller chỉ nên có quyền quản lý phạm vi tài nguyên và thuộc tính đã được giao. Nếu một controller có quyền sửa quá rộng, lỗi trong logic reconcile có thể tạo ra thay đổi liên tục hoặc ảnh hưởng nhiều tài nguyên.

## 6. Phê duyệt và kiểm soát thay đổi

Một ưu điểm thường gặp của mô hình theo lần chạy là có thể tách rõ việc **tính toán** khỏi việc **thực hiện**. Plan được tạo trước, lưu lại, đưa vào pull request hoặc pipeline artifact để người có trách nhiệm kiểm tra.

Người review có thể phát hiện:

- Resource production sắp bị xóa hoặc thay thế.
- Quy tắc mạng mở rộng nguồn truy cập.
- Database thay đổi thuộc tính lưu trữ hoặc sao lưu.
- Một thay đổi nhỏ trong mã làm nhiều resource phụ thuộc bị cập nhật.
- Chi phí hoặc quota có thể tăng do tạo tài nguyên song song.

Sau khi phê duyệt, pipeline mới thực hiện apply bằng danh tính và quyền hạn phù hợp.

Controller liên tục thường phải tự điều chỉnh trong runtime, vì vậy không thể yêu cầu con người phê duyệt từng lần reconcile. Thay vào đó, nhóm kiểm soát trước bằng cách:

- Review thay đổi đối với manifest, policy hoặc cấu hình nguồn.
- Giới hạn quyền của controller theo namespace, loại resource hoặc API.
- Dùng admission policy để từ chối cấu hình không hợp lệ.
- Đặt giới hạn tài nguyên, replica, phạm vi mạng và hành động được phép.
- Theo dõi event, log, metrics và cảnh báo.
- Thiết kế cửa sổ hoặc quy trình riêng cho thay đổi có rủi ro cao.

Ví dụ, controller có thể tự tạo Pod thay thế khi một Pod bị lỗi, nhưng thay đổi chính sách mạng cấp cluster hoặc nâng cấp phiên bản database có thể cần quy trình phê duyệt riêng. Mức kiểm soát phải phù hợp với tác động của hành động.

## 7. Drift và cách hai mô hình phản ứng

Drift là khác biệt giữa trạng thái được chấp nhận và trạng thái thực tế. Cách phát hiện và xử lý drift phụ thuộc mô hình vận hành.

### Với mô hình theo lần chạy

Giả sử mã IaC khai báo một rule chỉ cho phép HTTPS từ load balancer. Người vận hành sửa trực tiếp rule trên cloud để mở thêm một nguồn truy cập.

Lần plan tiếp theo có thể phát hiện khác biệt giữa cấu hình và tài nguyên thực tế. Người vận hành xem xét thay đổi đó có hợp lệ không, cập nhật mã nếu đây là quyết định mới hoặc apply để khôi phục cấu hình đã phê duyệt.

Nếu không có lần chạy hoặc kiểm tra drift định kỳ, sai lệch có thể tồn tại trong một khoảng thời gian dài.

### Với controller liên tục

Giả sử một người thay đổi trực tiếp số replica của Deployment từ ba xuống một. Controller tiếp tục quan sát số Pod thực tế và so sánh với số replica mong muốn. Nó có thể tạo thêm Pod để đưa số lượng trở về ba.

Khả năng tự sửa này hữu ích khi tài nguyên bị lỗi hoặc thay đổi ngoài ý muốn. Nhưng nếu thay đổi thủ công là một biện pháp ứng phó khẩn cấp có chủ đích, controller có thể hoàn nguyên nó trước khi nhóm vận hành kịp xử lý.

Vì vậy, không phải mọi drift đều nên tự động sửa. Cần xác định thay đổi nào được phép, ai sở hữu thuộc tính và cách tạm dừng hoặc thay đổi desired state trong trường hợp khẩn cấp.

## 8. Retry, lỗi một phần và trạng thái trung gian

Một lần thực thi IaC có thể tạo thành công mạng và subnet nhưng thất bại khi tạo máy chủ vì hết quota. Kết quả là hạ tầng ở trạng thái trung gian. Người vận hành cần quan sát state và actual state, xử lý nguyên nhân rồi tính lại plan trước khi tiếp tục.

Controller liên tục cũng có thể gặp lỗi. Ví dụ, controller yêu cầu tạo Pod nhưng scheduler không tìm được node đủ tài nguyên. Controller có thể tiếp tục thử lại hoặc chờ sự kiện tài nguyên thay đổi. Trong thời gian đó, desired state vẫn là ba replica nhưng actual state chỉ có hai Pod sẵn sàng.

Hai mô hình đều cần xử lý lỗi có kiểm soát:

- Phân biệt lỗi tạm thời với lỗi cấu hình hoặc quyền hạn.
- Giới hạn retry và sử dụng backoff để tránh tạo tải liên tục.
- Ghi log và trạng thái đủ rõ để người vận hành chẩn đoán.
- Tránh lặp lại tác dụng phụ như tạo tài nguyên trùng lặp hoặc gửi giao dịch nhiều lần.
- Xác minh kết quả sau khi khôi phục.
- Có cơ chế can thiệp khi hệ thống không thể tự hội tụ.

Controller liên tục không đồng nghĩa với luôn thành công hoặc tự sửa được mọi lỗi. Nó chỉ tiếp tục cố gắng trong phạm vi logic và quyền hạn được cấp.

## 9. Ví dụ: tạo hạ tầng và duy trì ứng dụng web

Một tổ chức triển khai ứng dụng web trên cloud và chạy workload trong Kubernetes. Có thể phân chia trách nhiệm như sau:

**Lớp hạ tầng cloud:** mạng, subnet, firewall, cluster, database và quyền truy cập được quản lý bằng IaC theo lần chạy. Khi nhóm thay đổi cấu hình mạng hoặc nâng cấp cluster, pipeline tạo plan để review rồi mới apply.

**Lớp workload:** Deployment, Service, cấu hình rollout và số replica được khai báo trong Kubernetes. Controller liên tục theo dõi Pod và duy trì số lượng, thay thế Pod lỗi, thực hiện rollout khi image thay đổi.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Mã IaC cho hạ tầng cloud"] --> B["Pipeline tạo plan"]
    B --> C["Review và phê duyệt"]
    C --> D["Apply: mạng, cluster, database, quyền"]
    D --> E["Cluster sẵn sàng"]
    F["Manifest workload"] --> G["API server lưu desired state"]
    G --> H["Controller reconcile liên tục"]
    H --> I["Pods, Services và rollout"]
    I --> J["Health check và quan sát"]
    J --> H
~~~

Ví dụ, nhóm cần phát hành phiên bản ứng dụng mới:

1. Pipeline build và kiểm tra container image, sau đó gắn tag hoặc digest cố định.
2. Thay đổi manifest để tham chiếu image mới.
3. Review thay đổi trong pull request.
4. Pipeline cập nhật desired state của Deployment.
5. Deployment controller tạo Pod phiên bản mới và điều phối rollout.
6. Readiness probe và các tín hiệu sức khỏe được dùng để xác định Pod có thể nhận lưu lượng hay chưa.
7. Nếu một Pod lỗi, controller tiếp tục reconcile theo chính sách đã khai báo.
8. Nhóm theo dõi metrics, log và tỷ lệ lỗi để xác nhận bản phát hành.

Trong quy trình này, IaC theo lần chạy quản lý hạ tầng nền tảng; controller liên tục quản lý trạng thái workload. Phân chia như vậy giúp mỗi lớp có phạm vi sở hữu rõ ràng.

## 10. Tránh nhiều công cụ cùng điều khiển một thuộc tính

Một trong những rủi ro lớn nhất khi kết hợp hai mô hình là nhiều bộ điều khiển cùng ghi một thuộc tính.

Ví dụ:

- Terraform khai báo số replica của Deployment là ba.
- Kubernetes controller quản lý số replica dựa trên cấu hình Deployment.
- Horizontal Pod Autoscaler (HPA) điều chỉnh số replica theo tải.

Nếu Terraform liên tục áp lại giá trị replica cố định trong khi HPA cần thay đổi số lượng, hai cơ chế có thể ghi đè nhau. Hệ thống sẽ dao động hoặc một bộ điều khiển không thể thực hiện mục tiêu của nó.

Cách thiết kế phù hợp là phân định quyền sở hữu. Nếu HPA quản lý số replica runtime, IaC nên quản lý cấu hình HPA, giới hạn min/max và các tham số liên quan. Có thể dùng cơ chế ignore hoặc loại trừ trường thuộc quyền sở hữu của controller nếu công cụ hỗ trợ và nếu nhóm đã hiểu hệ quả.

Quy tắc thực tế:

1. Xác định từng thuộc tính được quản lý bởi công cụ nào.
2. Chỉ định một nguồn sự thật cho mỗi thuộc tính có thể bị ghi.
3. Định nghĩa rõ các trường do nền tảng tự sinh hoặc controller chuyên trách điều khiển.
4. Kiểm tra diff và log để phát hiện ghi đè lặp lại.
5. Khi đổi quyền sở hữu, chuyển giao có kế hoạch để tránh khoảng thời gian hai bên cùng quản lý hoặc không bên nào quản lý.

## 11. Chọn mô hình theo loại công việc

Mô hình theo lần chạy thường phù hợp khi:

- Thay đổi hạ tầng cần được review và phê duyệt trước khi thực hiện.
- Resource có vòng đời dài như mạng, database, cluster hoặc quyền cloud.
- Nhóm cần một kế hoạch thay đổi rõ ràng, có thể lưu và truy vết.
- Tốc độ phản ứng trong vài giây không phải yêu cầu chính.
- Việc thay đổi cần phối hợp với cửa sổ bảo trì hoặc quy trình kiểm soát.

Mô hình controller liên tục thường phù hợp khi:

- Trạng thái cần được duy trì trong runtime.
- Tài nguyên có thể thường xuyên bị lỗi, bị xóa hoặc thay đổi.
- Hệ thống cần tự động thay thế instance hoặc duy trì số bản sao.
- Phản ứng nhanh với sự kiện và khả năng tự phục hồi là yêu cầu quan trọng.
- Desired state có thể được lưu trong một API hoặc nguồn cấu hình mà controller liên tục quan sát.

Không cần chọn một mô hình duy nhất cho toàn bộ hệ thống. Một kiến trúc có thể dùng IaC theo lần chạy để tạo hạ tầng nền, GitOps/controller để duy trì workload và autoscaler để điều chỉnh năng lực theo tải. Điều quan trọng là mỗi lớp có ranh giới và trách nhiệm rõ ràng.

## 12. Những câu hỏi cần đặt ra khi tích hợp hai mô hình

Trước khi đưa công cụ IaC và controller vào cùng một môi trường, hãy trả lời:

- Công cụ nào tạo resource ban đầu?
- Công cụ nào có quyền cập nhật hoặc xóa resource sau khi tạo?
- Thuộc tính nào được controller điều chỉnh trong runtime?
- Nếu có drift, bên nào sẽ phát hiện và bên nào được phép sửa?
- Một lần apply có thể ghi đè kết quả reconcile không?
- Controller có quyền đủ hẹp để chỉ quản lý tài nguyên được giao không?
- Lỗi tạm thời được retry thế nào và khi nào cần dừng?
- Thay đổi nào cần review trước, thay đổi nào được phép tự động?
- Log, event, metrics và state được dùng ra sao để xác minh kết quả?
- Khi đổi quyền sở hữu một thuộc tính, quy trình chuyển giao là gì?

Nếu không trả lời được các câu hỏi này, nhóm có nguy cơ tạo ra vòng lặp ghi đè hoặc khoảng trống quản lý.

## 13. Những hiểu lầm thường gặp

**“Thực thi theo lần chạy nghĩa là phải chạy bằng tay.”** Pipeline, lịch hoặc sự kiện có thể tự khởi chạy từng lần thực thi. Đặc trưng là mỗi chu trình có điểm bắt đầu và kết thúc.

**“Controller liên tục sẽ tự sửa mọi thứ.”** Controller chỉ xử lý các loại tài nguyên và thuộc tính trong phạm vi logic và quyền hạn của nó. Lỗi quyền, quota, dependency hoặc cấu hình vẫn cần được xử lý.

**“Run-based là imperative, continuous là declarative.”** Đây là hai cách phân loại khác nhau. Cả hai mô hình thực thi đều có thể dùng cấu hình khai báo.

**“Controller liên tục không cần review.”** Không thể review từng lần reconcile, nhưng vẫn cần review cấu hình, policy và quyền hạn trước khi controller thực thi.

**“Có thể để Terraform và controller cùng quản lý một trường.”** Nếu không có cơ chế phối hợp rõ ràng, hai bên có thể ghi đè nhau và gây dao động.

**“Một lần apply hoặc reconcile thành công chứng minh ứng dụng hoạt động tốt.”** Cần kiểm tra sức khỏe, dependency, log, metrics và hành vi nghiệp vụ ở mức phù hợp.

## 14. Câu hỏi tự kiểm tra

- Một lần chạy IaC bắt đầu và kết thúc ở những bước nào?
- Controller liên tục quan sát và điều chỉnh tài nguyên ra sao?
- Điểm khác nhau giữa desired state, actual state và state của công cụ là gì?
- Khi nào drift được phát hiện trong mỗi mô hình?
- Vì sao plan và approval hữu ích với thay đổi hạ tầng có rủi ro cao?
- Controller dùng cơ chế nào để retry khi tài nguyên chưa đạt trạng thái mong muốn?
- Declarative/imperative khác run-based/continuous ở điểm nào?
- Có thể phân chia IaC và Kubernetes controllers trong cùng một kiến trúc như thế nào?
- Vì sao hai công cụ cùng ghi một thuộc tính có thể khiến hệ thống dao động?
- Cần quan sát những tín hiệu nào để biết hệ thống đã đạt trạng thái mong muốn?

Nắm vững hai mô hình giúp người học hiểu cách các công cụ IaC phối hợp trong một hệ sinh thái. Thực thi theo lần chạy hỗ trợ thay đổi có kế hoạch và rà soát rõ ràng; bộ điều khiển liên tục duy trì trạng thái runtime qua các vòng reconcile. Khi ranh giới sở hữu, quyền hạn và cơ chế quan sát được thiết kế tốt, hai mô hình có thể bổ sung cho nhau để hạ tầng nhất quán và dịch vụ có khả năng tự phục hồi.

