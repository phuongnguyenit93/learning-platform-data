# Xác định phần việc nên quản lý bằng mã và phần việc cần quy trình khác

Infrastructure as Code (IaC) giúp mô tả trạng thái hạ tầng mong muốn bằng mã, theo dõi thay đổi qua version control và tái tạo môi trường một cách nhất quán. Tuy nhiên, không phải mọi hoạt động liên quan đến hạ tầng đều nên được thực hiện trực tiếp bằng một công cụ IaC. Một hệ thống vận hành tốt cần xác định rõ phần nào được khai báo và quản lý bằng mã, phần nào cần một quy trình chuyên biệt, sự phê duyệt của con người hoặc công cụ vận hành khác.

Quyết định này ảnh hưởng trực tiếp đến khả năng tái tạo môi trường, quản lý phụ thuộc, bảo vệ state và bí mật, kiểm soát sai lệch cấu hình cũng như độ an toàn của quy trình CI/CD. Mục tiêu là chọn đúng cách quản lý cho từng loại thay đổi, đồng thời giữ được khả năng kiểm tra và truy nguyên.

## 1. Nguyên tắc xác định phạm vi

Một công việc phù hợp để quản lý bằng mã khi trạng thái mong muốn có thể mô tả rõ, có thể kiểm tra bằng máy và cần được duy trì nhất quán qua nhiều lần triển khai hoặc nhiều môi trường.

Các dấu hiệu thường gặp:

- **Có trạng thái đích rõ ràng:** có thể nói chính xác tài nguyên hoặc cấu hình cần tồn tại như thế nào, chẳng hạn một mạng có CIDR xác định, một nhóm quyền có tập quyền cụ thể hoặc một dịch vụ phải được bật.
- **Có thể lặp lại:** áp dụng cùng một khai báo trong điều kiện đầu vào tương đương tạo ra kết quả nhất quán. Chạy lại không tạo tài nguyên trùng lặp hoặc gây thay đổi không cần thiết.
- **Có thể kiểm tra và rà soát:** thay đổi thể hiện được trong diff, plan, kết quả kiểm thử hoặc báo cáo chính sách trước khi áp dụng.
- **Có giao diện tự động hóa ổn định:** nền tảng cung cấp API, provider, module hoặc cơ chế thực thi có thể dự đoán được.
- **Có chủ sở hữu và vòng đời:** biết ai chịu trách nhiệm, ai được thay đổi và khi nào tài nguyên được cập nhật hoặc thu hồi.
- **Có thể quản lý rủi ro:** tác động của thay đổi có thể đánh giá trước, giới hạn phạm vi và đưa vào quy trình phê duyệt phù hợp.

Ví dụ, mạng ảo, subnet, quy tắc định tuyến, security group, máy ảo, role và policy thường phù hợp với IaC vì chúng có thuộc tính tương đối rõ và được quản lý qua API. Cấu hình hệ điều hành như gói phần mềm, người dùng, dịch vụ và tệp cấu hình cũng có thể được quản lý bằng mã, thường thông qua công cụ quản lý cấu hình.

Ngược lại, một thao tác cần phán đoán theo tình huống, thay đổi dữ liệu nghiệp vụ đang hoạt động hoặc có tác động khó đảo ngược có thể cần quy trình riêng. Điều đó không có nghĩa hoạt động ấy không được tự động hóa. Ta vẫn có thể mô tả quy trình, điều kiện, kiểm tra và bước phê duyệt bằng mã, trong khi giao việc thực thi cho công cụ chuyên dụng.

## 2. Bộ câu hỏi ra quyết định

Trước khi đưa một công việc vào IaC, hãy lần lượt trả lời các câu hỏi sau:

1. **Có thể mô tả trạng thái mong muốn không?** Nếu chỉ có thể diễn đạt bằng các bước tùy hứng hoặc quyết định dựa trên tình huống, cần làm rõ yêu cầu trước khi viết mã.
2. **Có thể xác định trạng thái thực tế và phát hiện sai lệch không?** Nếu không có cách đọc trạng thái hiện tại, công cụ khó biết cần tạo, cập nhật hay giữ nguyên điều gì.
3. **Việc áp dụng có an toàn khi chạy lại không?** Xác định thao tác có tính lũy đẳng hay có thể tạo bản ghi, gửi thông báo, thu tiền hoặc kích hoạt hành động lặp lại.
4. **Có thể xem trước và kiểm thử thay đổi không?** Cần biết trước đối tượng nào sẽ bị tác động và có cách kiểm tra cú pháp, chính sách, phụ thuộc hoặc kết quả.
5. **Có cần con người quyết định theo ngữ cảnh không?** Nếu cần đánh giá ảnh hưởng nghiệp vụ, pháp lý, bảo mật hoặc mức độ nghiêm trọng, thiết kế điểm phê duyệt và bằng chứng cần xem.
6. **Có thể xử lý bí mật và dữ liệu nhạy cảm đúng cách không?** Giá trị bí mật không nên nằm trong mã nguồn hoặc log; state cũng có thể chứa dữ liệu nhạy cảm.
7. **Công cụ có đúng trách nhiệm không?** Xác định công cụ IaC, công cụ quản lý cấu hình, công cụ triển khai ứng dụng, công cụ migration hay runbook phù hợp hơn.
8. **Có phương án phục hồi không?** Với thay đổi không thể rollback đơn giản, cần kế hoạch backup, khôi phục, chuyển tiếp hoặc xử lý thủ công có kiểm soát.

Nếu câu trả lời cho các câu hỏi về trạng thái đích, khả năng kiểm tra và lặp lại đều rõ ràng, công việc thường phù hợp để quản lý bằng mã. Nếu cần quyết định theo tình huống hoặc tác động không thể đảo ngược, hãy tách nó thành một quy trình vận hành có kiểm soát. Nhiều công việc nằm giữa hai nhóm: phần khai báo có thể được quản lý bằng mã, còn bước thực thi cuối cần phê duyệt hoặc công cụ khác.

## 3. Ma trận: quản lý bằng mã hay dùng quy trình chuyên biệt?

| Loại công việc | Cách quản lý thường phù hợp | Lý do và lưu ý |
|---|---|---|
| Tạo VPC, mạng ảo, subnet, route table | IaC | Có thuộc tính rõ, phụ thuộc xác định và API quản lý |
| Tạo máy ảo, volume, load balancer | IaC | Quản lý được vòng đời và kế hoạch thay đổi; cần xem tác động thay thế |
| Security group, IAM role, policy | IaC và policy as code | Quyền có thể được review, kiểm thử và phát hiện thay đổi ngoài dự kiến |
| Cài gói, tạo người dùng, quản lý tệp cấu hình máy chủ | Configuration as Code | Trạng thái mong muốn có thể khai báo và áp dụng lặp lại |
| Tạo cluster Kubernetes và thành phần nền tảng | IaC kết hợp công cụ quản lý cluster | IaC cấp phát nền tảng; manifest hoặc Helm quản lý workload và tài nguyên trong cluster |
| Triển khai phiên bản ứng dụng | Pipeline triển khai ứng dụng | Cần kiểm soát artifact, thứ tự rollout, health check và khả năng quay về phiên bản trước |
| Migration schema cơ sở dữ liệu | Công cụ migration và quy trình phát hành | Cần thứ tự phiên bản, kiểm tra tương thích, backup và kế hoạch chuyển tiếp dữ liệu |
| Khôi phục dữ liệu từ backup | Quy trình recovery chuyên biệt | Phải xác nhận điểm khôi phục, phạm vi dữ liệu, quyền hạn và tính toàn vẹn |
| Xoay vòng mật khẩu, token, private key | Secrets manager và quy trình rotation | Giá trị bí mật cần được sinh, phân phối, thay thế và thu hồi an toàn |
| Phê duyệt mở rộng quyền production | Quy trình phê duyệt kết hợp policy as code | Máy có thể kiểm tra quy tắc; người có thẩm quyền quyết định ngoại lệ |
| Ứng phó sự cố đang diễn ra | Incident runbook và công cụ vận hành | Cần đánh giá tình hình thực tế, phối hợp người trực và kiểm soát hành động khẩn cấp |
| Mở rộng theo tải | Autoscaling policy và controller | Khai báo ngưỡng, giới hạn và chính sách bằng mã; controller xử lý quyết định runtime |
| Xóa tài nguyên hết hạn | IaC kết hợp quy trình decommission | Cần xác nhận phụ thuộc, lưu giữ dữ liệu và phê duyệt khi có rủi ro |
| Thao tác thử nghiệm một lần trong môi trường tạm | Script hoặc công cụ thử nghiệm có giới hạn | Có thể không cần đưa thành tài nguyên IaC lâu dài; vẫn cần quyền và dọn dẹp rõ ràng |

Ma trận chỉ đưa ra lựa chọn thường gặp. Cùng một công việc có thể được tổ chức khác nhau tùy nền tảng, mức độ rủi ro và khả năng của công cụ. Ví dụ, một pipeline có thể gọi Terraform để tạo hạ tầng, Ansible để cấu hình máy chủ và công cụ migration để cập nhật schema. Điều quan trọng là mỗi phần có một nguồn quản lý và một quy trình chịu trách nhiệm rõ ràng.

## 4. Phân biệt các lớp tự động hóa

Một hệ thống có thể dùng nhiều công cụ trong cùng một quy trình. Cần phân biệt nhiệm vụ của chúng để tránh chồng lấn quyền sở hữu.

### Cấp phát hạ tầng

IaC như Terraform hoặc OpenTofu thường quản lý tài nguyên của nền tảng: mạng, subnet, máy ảo, storage, load balancer, database service và quyền truy cập cloud. Mã mô tả tài nguyên và quan hệ phụ thuộc; state giúp công cụ ánh xạ khai báo với tài nguyên đã quản lý.

Ví dụ:

~~~hcl
resource "aws_security_group" "web" {
  name        = "web-access"
  description = "Allow HTTPS to web tier"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.approved_https_sources
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
~~~

Khai báo này phù hợp với IaC vì chính sách mạng có thể biểu diễn thành thuộc tính, kiểm tra trong plan và review qua pull request. Giá trị nguồn truy cập nên được quản lý theo môi trường và chính sách bảo mật; không nên tùy tiện mở rộng phạm vi mạng để làm cho triển khai chạy được.

### Quản lý cấu hình máy chủ

Công cụ như Ansible có thể quản lý trạng thái bên trong hệ điều hành. Ví dụ, bảo đảm một dịch vụ đã được cài và đang chạy:

~~~yaml
- name: Configure application hosts
  hosts: app
  become: true

  tasks:
    - name: Ensure the application package is installed
      ansible.builtin.package:
        name: example-app
        state: present

    - name: Ensure the application service is running
      ansible.builtin.service:
        name: example-app
        state: started
        enabled: true
~~~

Các tác vụ mô tả trạng thái cần đạt được. Khi chạy lại, module phù hợp sẽ kiểm tra trạng thái trước khi thay đổi. Cần lưu ý một số thao tác như chạy script tùy ý có thể không lũy đẳng; khi dùng chúng, phải thiết kế điều kiện kiểm tra và cơ chế chống chạy lặp.

### Triển khai ứng dụng

Artifact ứng dụng có phiên bản, quy trình kiểm thử, rollout và health check riêng. Vì vậy, việc tạo máy chủ bằng IaC không đồng nghĩa với việc IaC phải chịu trách nhiệm triển khai mọi phiên bản ứng dụng.

Pipeline có thể lấy artifact đã được build và kiểm thử, triển khai lên môi trường, kiểm tra sức khỏe rồi chuyển lưu lượng theo chiến lược rolling, canary hoặc blue/green. Hạ tầng cung cấp nền tảng và các điểm tích hợp; pipeline phát hành quản lý vòng đời phiên bản ứng dụng.

### Vận hành dữ liệu và sự cố

Thay đổi schema, chuyển đổi dữ liệu, khôi phục backup, xử lý hàng đợi bị kẹt hoặc cô lập một máy chủ trong sự cố có thể làm thay đổi trạng thái nghiệp vụ đang hoạt động. Những việc này thường cần công cụ và quy trình hiểu ngữ nghĩa dữ liệu, có kiểm tra trước/sau và kế hoạch phục hồi.

Ta vẫn có thể lưu migration script, runbook và chính sách dưới dạng mã trong repository. Nhưng việc thực thi cần tuân theo quy trình chuyên biệt, ví dụ chỉ chạy sau backup, kiểm tra tương thích và phê duyệt của người chịu trách nhiệm.

## 5. Những ranh giới cần đặc biệt chú ý

### Mã nguồn, state và bí mật là ba loại dữ liệu khác nhau

Mã nguồn chứa khai báo có thể review và quản lý phiên bản. State ghi nhận liên kết giữa cấu hình và tài nguyên thực tế; state có thể chứa địa chỉ, thuộc tính nhạy cảm hoặc giá trị bí mật tùy provider và cách cấu hình. Bí mật như mật khẩu, token, private key và credential cần được lưu trong hệ thống quản lý bí mật.

Không commit state hoặc bí mật vào repository chỉ vì chúng được tạo ra trong quy trình IaC. Hãy dùng backend state có kiểm soát truy cập, mã hóa và locking khi phù hợp; giới hạn quyền đọc/ghi; bảo vệ bản sao lưu. Mã IaC nên tham chiếu bí mật từ secrets manager hoặc cơ chế cấp phát phù hợp. Cần kiểm tra cả plan, log CI và output để tránh vô tình in giá trị nhạy cảm.

### Chính sách có thể khai báo, ngoại lệ cần phê duyệt

Các quy tắc như vùng triển khai được phép, loại tài nguyên được chấp nhận, yêu cầu mã hóa hoặc giới hạn kích thước có thể được thể hiện bằng policy as code. Công cụ tự động kiểm tra và từ chối thay đổi vi phạm.

Một ngoại lệ production có thể cần người có thẩm quyền xem lý do, phạm vi, thời hạn và bằng chứng. Có thể ghi nhận yêu cầu ngoại lệ bằng ticket hoặc quy trình phê duyệt, rồi để pipeline kiểm tra quyết định đã được cấp trước khi tiếp tục. Không nên biến một ngoại lệ tạm thời thành cấu hình mặc định lâu dài.

### Desired state và quyết định runtime

IaC thường khai báo cấu trúc và giới hạn mong muốn. Controller hoặc dịch vụ runtime có thể điều chỉnh số lượng replica, vị trí workload hoặc kích thước nhóm tài nguyên dựa trên tải thực tế.

Ví dụ, mã khai báo autoscaling với số lượng tối thiểu, tối đa và ngưỡng sử dụng CPU. Bộ điều khiển tự tăng hoặc giảm số lượng instance khi quan sát tải. Việc mỗi lần tăng giảm instance không cần tạo một commit IaC mới; mã sở hữu chính sách và giới hạn, còn controller sở hữu hành động điều chỉnh runtime trong phạm vi đó.

### Tài nguyên và dữ liệu có vòng đời khác nhau

Xóa một database instance, volume hoặc bucket có thể ảnh hưởng đến dữ liệu lâu dài. Một lệnh destroy có thể hợp lệ về mặt cấu trúc hạ tầng nhưng không phù hợp với chính sách lưu trữ dữ liệu.

Với tài nguyên có dữ liệu, cần xác định rõ backup, retention, snapshot, quyền xóa, điều kiện bảo vệ và bước xác nhận trước khi thu hồi. Có thể tách quy trình decommission thành: ngừng nhận ghi, xác minh bản sao lưu, chờ thời hạn lưu giữ, phê duyệt xóa và cuối cùng mới thu hồi tài nguyên. Không nên giả định việc tạo lại hạ tầng sẽ khôi phục được dữ liệu đã mất.

## 6. Đưa quyết định vào quy trình CI/CD

Một quy trình CI/CD có thể thực hiện nhiều bước kiểm tra tự động và dừng ở những điểm cần phê duyệt. Ví dụ:

~~~mermaid
flowchart TD
    A["Pull request thay đổi IaC"] --> B["Format, validate và kiểm thử"]
    B --> C["Kiểm tra policy và bí mật"]
    C --> D["Tạo plan và review diff"]
    D --> E{"Có cần phê duyệt?"}
    E -->|Có| F["Người có thẩm quyền xem tác động"]
    E -->|Không| G["Cho phép áp dụng theo policy"]
    F --> H{"Được phê duyệt?"}
    H -->|Không| X["Dừng và cập nhật đề xuất"]
    H -->|Có| G
    G --> I["Apply hạ tầng"]
    I --> J["Kiểm tra readiness"]
    J --> K["Cấu hình hoặc triển khai ứng dụng"]
    K --> L["Smoke test và quan sát"]
    L --> M["Ghi nhận kết quả và sai lệch"]
~~~

Các bước có thể được phân chia giữa nhiều pipeline. Một số kiểm tra nên chạy ở mọi pull request; thao tác apply production có thể yêu cầu quyền triển khai riêng và phê duyệt theo mức độ rủi ro.

Một quy trình thực tế nên có các điểm kiểm soát sau:

1. **Kiểm tra mã:** format, validate, lint, kiểm thử module và kiểm tra dependency.
2. **Kiểm tra chính sách:** xác minh vùng, nhãn, mã hóa, quyền truy cập, giới hạn chi phí và loại tài nguyên được phép.
3. **Quét bí mật:** phát hiện credential vô tình được thêm vào diff; bảo đảm log và artifact không lộ dữ liệu nhạy cảm.
4. **Tạo plan:** hiển thị tài nguyên được tạo, cập nhật, thay thế hoặc xóa. Plan cần gắn với đúng commit và đầu vào đã kiểm tra.
5. **Review và phê duyệt:** yêu cầu người có thẩm quyền xem những thay đổi có ảnh hưởng lớn, chẳng hạn thay thế database, mở rộng quyền hoặc xóa storage.
6. **Áp dụng có kiểm soát:** dùng state backend và locking thích hợp, giới hạn quyền của runner, tránh nhiều pipeline đồng thời sửa cùng một state.
7. **Kiểm tra sau áp dụng:** xác minh tài nguyên sẵn sàng, cấu hình đúng và dịch vụ hoạt động. Không coi apply thành công là bằng chứng duy nhất cho tính đúng đắn.
8. **Ghi nhận và theo dõi:** lưu log triển khai, người phê duyệt, commit, plan và kết quả kiểm tra; theo dõi drift và cảnh báo khi phát hiện thay đổi ngoài quy trình.

Đối với công việc được giao cho quy trình chuyên biệt, pipeline IaC có thể dừng sau khi xuất thông tin cần thiết hoặc phát tín hiệu cho pipeline tiếp theo. Ví dụ, sau khi tạo database service, quy trình migration sẽ kiểm tra backup và phiên bản schema trước khi chạy migration. Sau khi tạo máy chủ, quy trình cấu hình mới cài gói và triển khai dịch vụ.

## 7. Xử lý sai lệch và thay đổi ngoài quy trình

Drift xảy ra khi trạng thái thực tế khác với trạng thái được khai báo hoặc trạng thái công cụ ghi nhận. Nguyên nhân có thể là thao tác thủ công, thay đổi từ một công cụ khác, controller runtime hoặc thay đổi do nhà cung cấp nền tảng thực hiện.

Khi phát hiện drift:

- Xác định thuộc tính nào thay đổi, thời điểm thay đổi và danh tính hoặc hệ thống đã thực hiện.
- Kiểm tra thay đổi có chủ đích hay là sự cố. Không tự động ghi đè nếu chưa hiểu tác động, đặc biệt với dữ liệu và quyền truy cập.
- Nếu thay đổi hợp lệ và cần duy trì, cập nhật mã nguồn hoặc chính sách sở hữu tương ứng rồi review như một thay đổi bình thường.
- Nếu thay đổi không được phép, lập kế hoạch đưa tài nguyên về trạng thái mong muốn sau khi xác nhận khả năng phục hồi và tác động.
- Nếu thuộc tính do controller runtime quản lý, điều chỉnh chính sách hoặc nguồn khai báo có thẩm quyền thay vì liên tục sửa trực tiếp giá trị runtime.

Một thuộc tính cần có một nguồn quản lý có thẩm quyền. Nếu Terraform, Ansible, script bootstrap và người vận hành cùng ghi lên một tệp hoặc thuộc tính, các lần chạy có thể ghi đè lẫn nhau và tạo drift liên tục.

## 8. Ví dụ tổng hợp: thay đổi một môi trường ứng dụng

Giả sử nhóm cần mở rộng môi trường production để phục vụ phiên bản ứng dụng mới. Có thể phân chia trách nhiệm như sau:

| Công việc | Chủ sở hữu đề xuất | Kiểm soát cần có |
|---|---|---|
| Tạo subnet và security group mới | IaC | Plan, policy check, review |
| Mở rộng nhóm máy ảo | IaC hoặc autoscaling controller theo thiết kế | Giới hạn min/max, capacity check |
| Cài agent giám sát trên máy | Configuration as Code | Kiểm tra phiên bản, trạng thái service |
| Phát hành phiên bản ứng dụng | Deployment pipeline | Artifact đã kiểm thử, health check, rollout |
| Thay đổi schema database | Migration pipeline | Backup, tương thích phiên bản, phê duyệt |
| Cập nhật credential kết nối | Secrets manager | Rotation, phân phối và thu hồi credential cũ |
| Tăng quyền truy cập tạm thời | Quy trình cấp quyền có thời hạn | Người phê duyệt, phạm vi tối thiểu, tự động thu hồi |
| Kiểm tra sau phát hành | Test và observability workflow | Smoke test, metrics, logs, alert |

Quy trình bắt đầu bằng pull request mô tả thay đổi hạ tầng và cấu hình. CI kiểm tra mã, chính sách và plan. Sau khi được phê duyệt, pipeline cấp phát áp dụng thay đổi và xác nhận tài nguyên sẵn sàng. Pipeline triển khai phát hành artifact; migration pipeline xử lý schema theo kế hoạch đã duyệt. Secrets manager cung cấp credential cho workload. Cuối cùng, smoke test và hệ thống quan sát xác nhận dịch vụ hoạt động.

Nếu kiểm tra sau triển khai thất bại, nhóm vận hành dùng quy trình phát hành để quay lại phiên bản ứng dụng hoặc runbook để xử lý sự cố. Không nên mặc định rằng chạy lại Terraform sẽ khôi phục được phiên bản ứng dụng hoặc dữ liệu đã thay đổi.

## 9. Các sai lầm thường gặp

**Đưa mọi thao tác vào một cấu hình IaC duy nhất.** Một công cụ có thể gọi nhiều loại API nhưng không nhất thiết là nơi phù hợp để quản lý mọi vòng đời. Việc gom cấp phát, migration dữ liệu và phát hành ứng dụng vào một state lớn làm tăng phụ thuộc và khiến thao tác lỗi khó cô lập. Hãy chia theo trách nhiệm và giao diện rõ ràng.

**Đưa bí mật trực tiếp vào biến hoặc mã nguồn.** Biến đầu vào không tự động trở thành nơi lưu bí mật an toàn. Giá trị có thể xuất hiện trong state, plan hoặc log. Cần dùng secrets manager, giới hạn quyền và kiểm tra output.

**Tự động áp dụng mọi thay đổi mà không xem xét tác động.** Plan có thể cho thấy một thay đổi nhỏ dẫn đến thay thế tài nguyên hoặc xóa dữ liệu. Cần phân loại rủi ro và yêu cầu phê duyệt khi cần.

**Dùng script không lũy đẳng trong quy trình có thể chạy lại.** Một script tạo người dùng hoặc gửi lệnh migration có thể thực hiện hành động lặp lại ngoài ý muốn. Hãy kiểm tra trạng thái trước, lưu dấu phiên bản hoặc dùng công cụ chuyên biệt có cơ chế quản lý lần chạy.

**Nhầm lẫn giữa khai báo chính sách và quyết định ngoại lệ.** Policy as code giúp thực thi quy tắc nhất quán. Ngoại lệ vẫn cần lý do, phạm vi, thời hạn và người chịu trách nhiệm; không nên sửa policy chung để bỏ qua một trường hợp đơn lẻ.

**Xóa tài nguyên mà chưa xác nhận dữ liệu.** Tạo lại volume hoặc database không có nghĩa dữ liệu cũ tự phục hồi. Cần quy trình backup, retention, xác nhận và phục hồi trước khi thu hồi tài nguyên có trạng thái lâu dài.

**Không ghi nhận nguồn quản lý có thẩm quyền.** Khi nhiều công cụ cùng sở hữu một thuộc tính, drift và ghi đè sẽ xuất hiện. Hãy xác định rõ mã nguồn, state hoặc controller nào có quyền quyết định trạng thái cuối cùng.

## 10. Ghi nhớ

Hãy quản lý bằng mã những phần việc có trạng thái mong muốn rõ ràng, có thể kiểm tra, lặp lại và theo dõi vòng đời. Hạ tầng, quyền truy cập, chính sách, cấu hình hệ điều hành và các giới hạn runtime thường phù hợp với cách tiếp cận này.

Hãy dùng quy trình chuyên biệt khi công việc liên quan đến dữ liệu đang hoạt động, phát hành artifact, bí mật, phê duyệt ngoại lệ, khôi phục hoặc ứng phó sự cố. Những quy trình này vẫn có thể được mô tả, kiểm thử và tự động hóa; chúng cần công cụ đúng trách nhiệm và các điểm kiểm soát tương ứng.

Khi thiết kế ranh giới, hãy xác định trạng thái đích, nguồn quản lý có thẩm quyền, phụ thuộc, quyền thực thi, cách review, cách xử lý drift và phương án phục hồi. Nhờ đó, mã IaC giúp tái tạo môi trường nhất quán trong khi các thay đổi vận hành vẫn được kiểm soát và truy nguyên.
