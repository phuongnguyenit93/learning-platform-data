# Môi trường đích

## Nhận diện thay đổi thủ công và sai lệch giữa môi trường với cấu hình quản lý

Một môi trường triển khai thường được tạo và vận hành từ cấu hình đã khai báo trong mã nguồn, template hoặc hệ thống quản lý cấu hình. Theo thời gian, người vận hành có thể thay đổi trực tiếp tài nguyên qua giao diện quản trị, CLI hoặc API để xử lý sự cố, thử nghiệm hay đáp ứng yêu cầu khẩn cấp. Nếu thay đổi đó không được ghi lại vào cấu hình quản lý, trạng thái thực tế của môi trường sẽ khác với trạng thái mà nhóm dự kiến. Hiện tượng này được gọi là **configuration drift** (sai lệch cấu hình).

Drift không chỉ là khác biệt về một giá trị. Nó có thể làm môi trường staging khác production, khiến lần triển khai tiếp theo ghi đè một bản sửa nóng, tạo lỗ hổng bảo mật hoặc làm hệ thống khó tái tạo. Muốn quản lý triển khai đáng tin cậy, nhóm cần phát hiện được thay đổi thủ công, hiểu vì sao trạng thái thực tế khác cấu hình khai báo và quyết định cách đưa hai trạng thái về cùng một nguồn sự thật.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, môi trường đích là nơi artifact và cấu hình được áp dụng để phục vụ ứng dụng. Việc kiểm soát drift giúp bảo đảm môi trường có thể dự đoán, kiểm toán và khôi phục khi cần.

### 1. Desired state và actual state

Để nhận diện drift, cần phân biệt hai trạng thái:

- **Desired state (trạng thái mong muốn):** trạng thái được mô tả trong nguồn cấu hình có thẩm quyền, chẳng hạn Terraform, manifest Kubernetes, template cloud, file cấu hình hoặc hệ thống quản lý cấu hình.
- **Actual state (trạng thái thực tế):** tài nguyên và thiết lập hiện đang tồn tại trong môi trường đích, được quan sát qua API, control plane, agent hoặc công cụ kiểm tra.

Khi hai trạng thái khớp nhau theo các thuộc tính được quản lý, môi trường đang phù hợp với cấu hình khai báo. Khi có khác biệt không được giải thích hoặc chấp nhận, môi trường có drift.

Ví dụ, cấu hình khai báo một dịch vụ có hai instance và chỉ cho phép inbound HTTPS từ load balancer. Người vận hành có thể tăng số instance lên bốn để xử lý sự cố và mở thêm cổng quản trị từ một dải IP rộng. Trạng thái thực tế khi đó khác cấu hình khai báo ở cả số lượng instance và quy tắc mạng.

~~~text
Nguồn cấu hình có thẩm quyền
        |
        v
 Desired state -------------------+
                                  | So sánh
 Actual state  -------------------+
        ^
        |
 Tài nguyên đang chạy trong môi trường
        |
 Thay đổi qua console / CLI / API / controller
~~~

Không phải mọi khác biệt đều là drift cần sửa. Một số thuộc tính do nền tảng tự sinh hoặc thay đổi liên tục, ví dụ timestamp, địa chỉ IP động, số lượng replica do autoscaling hoặc trạng thái runtime. Công cụ so sánh cần bỏ qua hoặc chuẩn hóa các trường không thuộc quyền quản lý của cấu hình khai báo. Drift có ý nghĩa là khác biệt ở thuộc tính mà nhóm đã xác định có chủ sở hữu và quy tắc quản lý.

### 2. Thay đổi thủ công và configuration drift khác nhau thế nào?

**Thay đổi thủ công** mô tả cách một thay đổi được thực hiện: con người hoặc quy trình ngoài pipeline sửa trực tiếp tài nguyên đang chạy. **Configuration drift** mô tả kết quả: actual state khác desired state. Một thay đổi thủ công có thể tạo drift, nhưng không phải mọi thay đổi thủ công đều tạo drift. Nếu người vận hành cập nhật cấu hình nguồn ngay sau khi xử lý sự cố và quy trình quản lý đã ghi nhận thay đổi, trạng thái có thể được đồng bộ trở lại.

Ngược lại, drift cũng có thể xuất hiện mà không có thao tác thủ công rõ ràng:

- Một controller hoặc autoscaler thay đổi replica theo tải.
- Nhà cung cấp cloud cập nhật thuộc tính mặc định hoặc trạng thái tài nguyên.
- Một pipeline cũ triển khai cấu hình khác với phiên bản hiện tại trong Git.
- Một script tự động chạy ngoài quy trình quản lý cấu hình.
- Một thay đổi ở dịch vụ phụ thuộc làm phát sinh giá trị hoặc trạng thái mới.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Thay đổi thủ công | Con người sửa tài nguyên ngoài quy trình cấu hình chuẩn | Mở cổng firewall qua cloud console |
| Configuration drift | Trạng thái thực tế khác trạng thái được khai báo | Firewall đang mở cổng mà manifest không cho phép |
| Thay đổi có chủ đích | Khác biệt đã được review, ghi lại và cập nhật vào nguồn có thẩm quyền | Thêm rule firewall vào mã IaC sau khi được phê duyệt |
| Thay đổi do controller | Bộ điều khiển thay đổi trạng thái theo chính sách tự động | Autoscaler tăng số replica khi tải tăng |

Phân biệt này giúp điều tra đúng nguyên nhân. Nếu một controller được thiết kế để điều chỉnh replica, việc actual state thay đổi theo tải có thể là hành vi mong muốn. Nếu người vận hành sửa cấu hình firewall nhưng không cập nhật mã nguồn, đó có thể là drift cần xử lý.

### 3. Những nguyên nhân phổ biến tạo ra drift

Drift thường xuất hiện khi nhiều con đường cùng có thể thay đổi một tài nguyên hoặc khi nguồn cấu hình không được cập nhật sau một thay đổi có chủ đích.

**Sửa nóng để xử lý sự cố.** Người trực tăng tài nguyên, thay timeout, mở rule mạng hoặc tắt một tính năng để khôi phục dịch vụ. Nếu không có bước ghi lại thay đổi sau sự cố, bản sửa nóng trở thành trạng thái ngoài cấu hình.

**Thử nghiệm trực tiếp trên môi trường dùng chung.** Kỹ sư thay đổi biến môi trường, quyền IAM hoặc cấu hình load balancer để kiểm tra giả thuyết rồi quên hoàn nguyên.

**Nhiều nguồn quản lý cùng một tài nguyên.** Một phần được quản lý bằng Terraform, phần khác được chỉnh bằng console hoặc một công cụ tự động khác. Các hệ thống có thể ghi đè lẫn nhau hoặc không biết về thay đổi của bên còn lại.

**Pipeline triển khai cấu hình cũ.** Một branch cũ hoặc pipeline chưa được cập nhật áp dụng lại manifest cũ, làm actual state lệch khỏi cấu hình đang được xem là chuẩn.

**Khác biệt giữa các môi trường.** Staging được sửa để phục vụ kiểm thử, còn production nhận thay đổi theo cách khác. Sau nhiều lần phát hành, hai môi trường không còn có cùng baseline.

**Thay đổi mặc định của nền tảng.** Phiên bản dịch vụ, API hoặc module provider thay đổi cách diễn giải giá trị mặc định. Nếu cấu hình không khai báo tường minh thuộc tính quan trọng, actual state có thể thay đổi sau một lần refresh hoặc cập nhật.

**Quyền truy cập quá rộng.** Nhiều người hoặc automation có quyền sửa production trực tiếp. Khó xác định ai đã thay đổi gì và không có ranh giới rõ ràng giữa thay đổi khẩn cấp với thay đổi thường lệ.

### 4. Những dạng drift cần nhận diện

Drift có thể xuất hiện ở nhiều lớp của môi trường:

| Lớp | Ví dụ sai lệch | Tác động có thể có |
|---|---|---|
| Compute và scaling | Số instance, CPU hoặc memory limit khác khai báo | Thiếu năng lực, tăng chi phí hoặc mất ổn định |
| Mạng | Firewall, security group, route, DNS hoặc load balancer khác cấu hình | Mất kết nối, lộ endpoint hoặc traffic đi sai nơi |
| Identity và quyền | IAM role, service account hoặc quyền truy cập bị mở rộng | Tăng nguy cơ truy cập trái phép |
| Runtime và nền tảng | Phiên bản runtime, extension hoặc image base khác baseline | Hành vi ứng dụng không nhất quán |
| Cấu hình ứng dụng | Timeout, feature flag, endpoint hoặc biến môi trường bị sửa | Lỗi chức năng hoặc khác biệt giữa các môi trường |
| Lưu trữ và dữ liệu | Dung lượng, mount, retention hoặc policy backup khác khai báo | Mất dữ liệu, hết dung lượng hoặc không khôi phục được |
| Điều phối workload | Replica, resource request/limit, probe hoặc policy khác manifest | Rollout bất thường hoặc ứng dụng không được giám sát đúng |
| Bảo mật | TLS policy, secret reference hoặc audit setting bị thay đổi | Lộ dữ liệu hoặc giảm khả năng điều tra |

Không phải tất cả khác biệt đều có cùng mức độ nghiêm trọng. Thay đổi một nhãn mô tả có thể ít rủi ro; mở rộng quyền IAM hoặc mở cổng quản trị ra Internet có thể tạo rủi ro cao ngay lập tức. Quy trình phát hiện nên phân loại theo tác động, độ nhạy cảm và khả năng gây gián đoạn.

### 5. Phát hiện drift bằng cách so sánh trạng thái

Phát hiện drift cần một nguồn desired state rõ ràng và một cách quan sát actual state. Các công cụ IaC, GitOps, config management và cloud inventory thường cung cấp một phần khả năng này.

**Với Infrastructure as Code (IaC).** Công cụ có thể đọc trạng thái hiện tại từ provider rồi so sánh với cấu hình khai báo để tạo kế hoạch thay đổi. Một kế hoạch cho biết tài nguyên nào sẽ được tạo, cập nhật, thay thế hoặc xóa nếu áp dụng. Kết quả này cần được review trước khi thực hiện.

Ví dụ với Terraform, lệnh `terraform plan` thường refresh thông tin tài nguyên từ provider rồi hiển thị khác biệt so với cấu hình và state. `terraform plan -refresh-only` giúp xem các thay đổi ngoài Terraform có thể được cập nhật vào state như thế nào mà không đề xuất sửa tài nguyên từ cấu hình. Đây là thao tác kiểm tra/kế hoạch; không nên tự động áp dụng một kế hoạch chưa được đánh giá.

**Với Kubernetes và GitOps.** Bộ điều khiển so sánh manifest trong Git với object đang chạy trong cluster. Công cụ có thể phát hiện thay đổi trực tiếp qua `kubectl edit`, `kubectl patch` hoặc API. Nếu Git là nguồn có thẩm quyền, controller có thể báo out-of-sync hoặc đưa object về manifest đã khai báo. Cần hiểu rõ trường nào do controller khác quản lý, ví dụ replica do HPA điều khiển, để tránh hai controller tranh quyền sở hữu.

**Với cloud configuration và inventory.** Dịch vụ quản lý cấu hình có thể chụp snapshot tài nguyên, so sánh với baseline hoặc đánh giá theo rule. Audit event từ API của nhà cung cấp giúp xác định danh tính, thời gian và thao tác đã làm thay đổi tài nguyên.

**Với cấu hình máy chủ.** Công cụ quản lý cấu hình có thể kiểm tra package, service, file, permission và phiên bản runtime trên máy so với trạng thái được mô tả. Kết quả có thể báo máy nào lệch, thuộc tính nào khác và mức độ cần xử lý.

Một báo cáo drift hữu ích cần chỉ ra:

- Tài nguyên và môi trường bị ảnh hưởng.
- Thuộc tính mong muốn và giá trị thực tế (ẩn hoặc làm mờ dữ liệu nhạy cảm).
- Thời điểm phát hiện và lần cuối trạng thái được xác minh.
- Nguồn dữ liệu và độ tin cậy của phép so sánh.
- Mức độ rủi ro, chủ sở hữu và hành động đề xuất.
- Trạng thái xử lý: mới phát hiện, đang điều tra, được chấp nhận tạm thời hoặc đã khắc phục.

### 6. Kết hợp audit log để tìm thay đổi thủ công

So sánh desired state và actual state cho biết **có gì khác**. Audit log giúp trả lời **ai đã làm gì, khi nào và qua kênh nào**.

Các nguồn log thường gặp:

- Audit log API của cloud provider, ghi nhận thao tác tạo, sửa hoặc xóa tài nguyên.
- Lịch sử hoạt động trên cloud console hoặc control plane.
- Kubernetes audit log cho request đến API server, bao gồm principal và verb nếu được bật.
- Lịch sử pipeline, job automation và commit trong repository cấu hình.
- Log từ hệ thống quản lý cấu hình hoặc công cụ điều phối.
- Hệ thống quản lý thay đổi và hồ sơ sự cố.

Khi điều tra, nên đối chiếu thời điểm drift xuất hiện với audit event, deployment history và thay đổi trong repository. Một thao tác API có thể được thực hiện bởi người dùng, service account hoặc automation; cần kiểm tra principal và nguồn gọi để xác định đúng chủ thể.

Audit log cần được bảo vệ khỏi sửa/xóa trái phép, đồng bộ thời gian và lưu giữ đủ lâu để phục vụ điều tra. Nếu chỉ lưu log trên máy hoặc cluster đang bị ảnh hưởng, kẻ tấn công có thể xóa dấu vết cùng tài nguyên. Nên chuyển log quan trọng đến hệ thống tập trung với quyền truy cập tách biệt.

Không phải audit log nào cũng ghi được mọi thay đổi. Một số thay đổi do hệ thống nội bộ hoặc nhà cung cấp thực hiện có thể chỉ xuất hiện trong sự kiện dịch vụ khác. Vì vậy, cần kết hợp nhiều nguồn thay vì dựa vào một log đơn lẻ.

### 7. Quy trình xử lý drift an toàn

Khi phát hiện sai lệch, không nên lập tức áp dụng cấu hình để ghi đè actual state. Một thay đổi thủ công có thể là bản sửa nóng đang giúp dịch vụ hoạt động; việc tự động hoàn nguyên có thể làm sự cố nghiêm trọng hơn. Hãy xử lý theo trình tự:

1. **Xác nhận phát hiện:** chạy lại phép so sánh hoặc kiểm tra nguồn dữ liệu để loại bỏ sai khác tạm thời, dữ liệu cũ và trường động.
2. **Đánh giá tác động:** xác định tài nguyên, ứng dụng, môi trường, mức độ rủi ro và khả năng gây gián đoạn nếu thay đổi bị hoàn nguyên.
3. **Tìm nguyên nhân và chủ thể:** đối chiếu audit log, pipeline history, commit, ticket và trao đổi sự cố để hiểu vì sao trạng thái thay đổi.
4. **Xác định trạng thái đúng:** quyết định actual state hiện tại có sai hay cấu hình khai báo đã lỗi thời. Kiểm tra yêu cầu bảo mật, năng lực và phụ thuộc trước khi kết luận.
5. **Chọn cách đồng bộ:** hoàn nguyên actual state, cập nhật desired state, import tài nguyên vào hệ thống quản lý hoặc giữ ngoại lệ có thời hạn.
6. **Review kế hoạch:** đọc diff/plan, kiểm tra tài nguyên sẽ bị thay đổi hoặc xóa, đánh giá ảnh hưởng và có phê duyệt theo chính sách.
7. **Áp dụng thay đổi có kiểm soát:** thực hiện qua pipeline hoặc công cụ chuẩn, theo dõi sức khỏe và giữ khả năng khôi phục.
8. **Xác minh và ghi nhận:** chạy lại drift detection, kiểm tra ứng dụng và cập nhật hồ sơ thay đổi.

~~~mermaid
flowchart TD
    A["Phát hiện khác biệt"] --> B["Xác minh desired state và actual state"]
    B --> C["Đánh giá rủi ro và ảnh hưởng"]
    C --> D["Đối chiếu audit log và lịch sử thay đổi"]
    D --> E{"Trạng thái nào đúng?"}
    E -->|Actual state sai| F["Lập kế hoạch hoàn nguyên"]
    E -->|Cấu hình khai báo cũ| G["Review và cập nhật nguồn cấu hình"]
    E -->|Chưa rõ / ngoại lệ| H["Giữ trạng thái, giới hạn rủi ro và điều tra"]
    F --> I["Review diff/plan và phê duyệt"]
    G --> I
    H --> D
    I --> J["Áp dụng qua quy trình kiểm soát"]
    J --> K["Kiểm tra ứng dụng và chạy drift detection"]
    K --> L["Ghi nhận kết quả, đóng hoặc theo dõi ngoại lệ"]
~~~

### 8. Các cách đưa actual state và desired state về đồng bộ

Sau khi hiểu nguyên nhân, có bốn hướng xử lý chính:

**Hoàn nguyên actual state về cấu hình chuẩn.** Dùng khi thay đổi thủ công không được chấp nhận hoặc tạo rủi ro. Ví dụ, xóa rule firewall mở tạm thời và khôi phục policy đã review. Trước khi hoàn nguyên, xác minh rule đó không còn là phụ thuộc của dịch vụ đang chạy.

**Cập nhật desired state để giữ thay đổi có chủ đích.** Dùng khi thay đổi thực tế là cần thiết và đã được phê duyệt. Nhóm phải sửa mã IaC, manifest hoặc cấu hình nguồn, review, kiểm thử và triển khai qua pipeline để nguồn sự thật phản ánh trạng thái mới.

**Import hoặc adopt tài nguyên vào hệ thống quản lý.** Dùng khi tài nguyên được tạo bên ngoài nhưng cần đưa vào quản lý bằng IaC hoặc công cụ cấu hình. Cần tạo cấu hình tương ứng, import resource vào state theo hướng dẫn công cụ và chạy plan để xác nhận công cụ không đề xuất thay thế hoặc xóa ngoài ý muốn.

**Ghi nhận ngoại lệ có thời hạn.** Một khác biệt có thể cần tồn tại tạm thời trong khi chờ cửa sổ bảo trì hoặc phụ thuộc bên ngoài. Ngoại lệ cần có lý do, chủ sở hữu, rủi ro, biện pháp giảm thiểu, thời hạn hết hiệu lực và điều kiện đóng. Không nên để ngoại lệ tồn tại vô thời hạn mà không có người chịu trách nhiệm.

Không phải lúc nào cũng có thể khôi phục ngay. Với thay đổi liên quan dữ liệu, quyền truy cập hoặc tài nguyên stateful, cần kế hoạch riêng để tránh mất dữ liệu hoặc làm gián đoạn dịch vụ.

### 9. Ngăn drift bằng quy trình và quyền truy cập

Phát hiện drift là cần thiết, nhưng giảm số con đường thay đổi ngoài kiểm soát sẽ giúp môi trường ổn định hơn.

- **Chọn một nguồn có thẩm quyền cho mỗi tài nguyên.** Xác định tài nguyên nào do Terraform, GitOps, config management hay một controller quản lý. Tránh để nhiều hệ thống cùng ghi một thuộc tính.
- **Quản lý thay đổi qua review.** Thay đổi cấu hình production cần có diff, người review, kiểm tra và lịch sử commit.
- **Giới hạn quyền sửa trực tiếp.** Người dùng thông thường nên có quyền đọc hoặc quan sát; quyền thay đổi production cấp theo vai trò và nhiệm vụ.
- **Dùng break-glass có kiểm soát.** Khi sự cố cần thay đổi khẩn cấp, dùng danh tính riêng, quyền có thời hạn, xác thực mạnh, ghi audit và thông báo cho người chịu trách nhiệm.
- **Đưa thay đổi khẩn cấp trở lại nguồn chuẩn.** Sau khi dịch vụ ổn định, tạo commit hoặc change record phản ánh bản sửa nóng, review và triển khai lại theo quy trình.
- **Tách quyền đọc và quyền ghi.** Công cụ drift detection nên ưu tiên quyền chỉ đọc; công cụ tự khắc phục cần quyền riêng, phạm vi hẹp và điều kiện phê duyệt rõ ràng.
- **Đặt lịch kiểm tra.** Chạy kiểm tra khi có thay đổi quan trọng, trước release, sau sự cố và theo chu kỳ phù hợp với mức độ rủi ro.
- **Chuẩn hóa cấu hình môi trường.** Dùng cùng module hoặc template cho các môi trường, chỉ thay các tham số được phép khác nhau như kích thước, endpoint hoặc policy có chủ đích.
- **Ghi nhận quyền sở hữu.** Mỗi tài nguyên quan trọng cần có nhóm chịu trách nhiệm và cách liên hệ khi phát hiện drift.

Việc hạn chế console không có nghĩa là loại bỏ hoàn toàn quyền thao tác khẩn cấp. Quyền break-glass là cần thiết trong một số tình huống, nhưng phải có thời hạn, audit và bước đồng bộ lại cấu hình sau sự cố.

### 10. Phân biệt drift với thay đổi do hệ thống tự điều chỉnh

Một số hệ thống liên tục điều chỉnh actual state theo tải hoặc trạng thái vận hành. Nếu không phân biệt quyền sở hữu thuộc tính, báo cáo drift có thể tạo cảnh báo giả hoặc khiến các controller tranh chấp.

Ví dụ, Kubernetes Horizontal Pod Autoscaler (HPA) điều chỉnh số replica theo metric. Nếu manifest Git cố định `replicas: 3` và một controller khác đặt replica thành 6, hai nguồn có thể liên tục ghi đè lẫn nhau. Trong trường hợp này, HPA nên là chủ sở hữu thuộc tính số replica; cấu hình khai báo cần được thiết kế để không cạnh tranh với controller đó.

Tương tự, cloud provider có thể tự gán địa chỉ IP, timestamp hoặc identifier. Nếu cấu hình khai báo không có ý định kiểm soát các giá trị này, không nên xem mọi khác biệt là lỗi cần khắc phục.

Để giảm cảnh báo giả:

- Xác định rõ chủ sở hữu từng thuộc tính, đặc biệt với autoscaler và controller.
- Bỏ qua trường runtime hoặc trường do provider sinh nếu chúng không phải cấu hình cần quản lý.
- Chuẩn hóa thứ tự, định dạng và giá trị mặc định trước khi so sánh.
- Phân biệt thay đổi mong đợi theo chính sách với thay đổi không được giải thích.
- Không để một công cụ reconciliation ghi đè trạng thái mà controller khác đang quản lý.

### 11. Ví dụ: phát hiện rule firewall bị mở thủ công

Giả sử môi trường production của `orders-api` được quản lý bằng IaC. Cấu hình chuẩn chỉ cho phép HTTPS từ load balancer đến application subnet. Trong một lần điều tra lỗi, kỹ sư trực tiếp thêm rule cho phép truy cập cổng quản trị từ một dải IP rộng để kiểm tra.

Sau khi sự cố kết thúc, rule vẫn còn trên cloud firewall. Lần drift detection tiếp theo cho thấy actual state có thêm một rule không xuất hiện trong cấu hình khai báo.

Quy trình xử lý:

1. Xác minh rule thực tế, nguồn IP, cổng và thời điểm tạo.
2. Đọc audit log để xác định principal đã tạo rule và đối chiếu ticket sự cố.
3. Xác nhận ứng dụng không còn cần rule đó và đánh giá nguy cơ truy cập trái phép.
4. Tạo kế hoạch chỉ xóa rule ngoài cấu hình, kiểm tra diff để chắc chắn không thay đổi các rule hợp lệ.
5. Review và áp dụng kế hoạch qua pipeline hoặc quy trình vận hành chuẩn.
6. Chạy lại drift detection, kiểm tra luồng HTTPS từ load balancer và xác nhận cổng quản trị không còn mở ngoài ý muốn.
7. Cập nhật hồ sơ sự cố, ghi nhận bài học và điều chỉnh quy trình break-glass nếu cần.

Nếu rule được mở có chủ đích và cần giữ lại, nhóm phải cập nhật policy vào nguồn cấu hình sau khi review. Việc để rule tồn tại chỉ trong actual state sẽ khiến lần triển khai hoặc reconciliation sau này có thể xóa nó mà không có cảnh báo phù hợp.

### 12. Đưa drift detection vào vòng đời triển khai

Drift detection nên xuất hiện ở các điểm có giá trị trong vòng đời triển khai:

| Thời điểm | Mục tiêu | Hành động phù hợp |
|---|---|---|
| Trước khi tạo kế hoạch triển khai | Biết môi trường hiện tại có lệch baseline không | Chạy plan hoặc diff chỉ đọc, điều tra khác biệt có tác động |
| Trước release production | Tránh triển khai lên môi trường có trạng thái không rõ | Xác minh drift quan trọng đã được xử lý hoặc có ngoại lệ được chấp nhận |
| Sau thay đổi khẩn cấp | Bảo đảm bản sửa nóng được ghi nhận | Đối chiếu audit log, cập nhật cấu hình nguồn và kiểm tra lại |
| Sau khi áp dụng cấu hình | Xác nhận trạng thái đạt desired state | Chạy diff/readback và kiểm tra sức khỏe ứng dụng |
| Theo chu kỳ | Phát hiện thay đổi ngoài quy trình giữa các lần release | Chạy inventory hoặc drift scan định kỳ, tạo cảnh báo theo mức độ |

Không nhất thiết phải chạy remediation tự động mỗi khi phát hiện khác biệt. Với tài nguyên production quan trọng, chế độ phát hiện và lập kế hoạch trước thường an toàn hơn. Tự động reconciliation phù hợp khi quyền sở hữu rõ ràng, thay đổi có thể dự đoán, có cơ chế kiểm soát và đã đánh giá tác động.

### 13. Những nhầm lẫn thường gặp

**Cho rằng mọi khác biệt giữa cấu hình và thực tế đều là lỗi.** Một số giá trị do autoscaler hoặc nền tảng tự điều chỉnh. Cần xác định thuộc tính nào được quản lý và ai là chủ sở hữu trước khi sửa.

**Cho rằng chỉ cần chạy apply để xóa drift.** Apply có thể thay đổi hoặc xóa tài nguyên, làm mất một bản sửa nóng cần thiết hoặc gây gián đoạn. Cần hiểu diff/plan, kiểm tra tác động và xác định trạng thái đúng trước khi áp dụng.

**Cho rằng thay đổi thủ công luôn sai.** Trong sự cố, thao tác khẩn cấp có thể cần thiết để khôi phục dịch vụ. Vấn đề nằm ở việc không có kiểm soát, không ghi nhận hoặc không đồng bộ lại cấu hình sau đó.

**Cho rằng audit log một mình đủ để phát hiện drift.** Audit log cho biết các thao tác đã ghi nhận, nhưng có thể không phản ánh đầy đủ trạng thái hiện tại hoặc mọi thay đổi nội bộ. Cần so sánh desired state với actual state và dùng log để điều tra nguyên nhân.

**Cho rằng một lần kiểm tra thành công bảo đảm môi trường luôn đồng bộ.** Drift có thể xuất hiện ngay sau lần scan. Cần kết hợp kiểm tra theo sự kiện, trước release và theo chu kỳ.

**Cho rằng mọi môi trường phải giống hệt nhau.** Development, staging và production có thể cần kích thước, endpoint hoặc quyền khác nhau. Điều cần nhất quán là các khác biệt phải được khai báo, có lý do và được kiểm soát.

### 14. Danh sách kiểm tra quản lý drift

Khi vận hành môi trường đích, nhóm nên xác nhận:

- [ ] Có nguồn cấu hình có thẩm quyền cho mỗi tài nguyên quan trọng.
- [ ] Xác định thuộc tính nào được quản lý và thuộc tính nào do controller hoặc provider tự điều chỉnh.
- [ ] Có thể đọc và so sánh desired state với actual state bằng công cụ phù hợp.
- [ ] Drift report chỉ rõ tài nguyên, thuộc tính, môi trường, mức rủi ro và thời điểm phát hiện.
- [ ] Audit log được bật, lưu tập trung và bảo vệ khỏi sửa/xóa trái phép.
- [ ] Quyền sửa production được giới hạn; thao tác break-glass có thời hạn và được ghi nhận.
- [ ] Mỗi drift có người sở hữu, nguyên nhân và hướng xử lý.
- [ ] Kế hoạch hoàn nguyên hoặc cập nhật cấu hình được review trước khi áp dụng.
- [ ] Thay đổi khẩn cấp được đưa trở lại nguồn cấu hình sau khi sự cố ổn định.
- [ ] Ngoại lệ có lý do, biện pháp giảm thiểu, chủ sở hữu và ngày hết hạn.
- [ ] Drift được kiểm tra trước release, sau thay đổi quan trọng và theo chu kỳ.
- [ ] Sau khắc phục, chạy lại kiểm tra và xác minh sức khỏe ứng dụng.

### Kết luận

Configuration drift xuất hiện khi trạng thái thực tế của môi trường khác với cấu hình có thẩm quyền. Thay đổi thủ công là một nguyên nhân phổ biến, nhưng controller, pipeline cũ và thay đổi nền tảng cũng có thể tạo sai lệch. Để quản lý tốt, nhóm cần xác định desired state, quan sát actual state, kết hợp drift detection với audit log và xử lý từng khác biệt theo nguyên nhân. Hoàn nguyên, cập nhật cấu hình, import tài nguyên hoặc giữ ngoại lệ đều cần review và xác minh sau khi áp dụng. Khi mọi thay đổi production được ghi nhận và đưa về nguồn cấu hình chuẩn, môi trường sẽ dễ tái tạo, kiểm toán và triển khai an toàn hơn.
