# Tiếp cận khai báo (declarative) và tiếp cận mệnh lệnh (imperative)

Infrastructure as Code (IaC) cho phép mô tả và thay đổi hạ tầng bằng mã để môi trường có thể được tạo lại, rà soát và quản lý qua thời gian. Khi viết mã IaC, có hai cách tiếp cận phổ biến: **khai báo (declarative)** và **mệnh lệnh (imperative)**. Chúng khác nhau ở cách người vận hành diễn đạt yêu cầu và cách công cụ xác định những hành động cần thực hiện.

Với cách khai báo, người viết mô tả trạng thái cuối cùng mong muốn; công cụ so sánh trạng thái đó với trạng thái hiện tại rồi tìm cách đưa hệ thống về đúng trạng thái. Với cách mệnh lệnh, người viết mô tả chuỗi bước cần thực hiện để thay đổi hệ thống. Cả hai cách đều hữu ích trong IaC. Việc chọn cách nào phụ thuộc vào mức độ cần kiểm soát từng bước, khả năng quan sát trạng thái, tính lặp lại và đặc điểm của thay đổi.

## 1. Tiếp cận khai báo là gì?

Tiếp cận khai báo tập trung vào **kết quả cần đạt**. Người viết chỉ ra tài nguyên nào cần tồn tại, thuộc tính của chúng là gì và các quan hệ phụ thuộc cần được duy trì. Công cụ chịu trách nhiệm xác định hành động cụ thể để đưa trạng thái thực tế về gần trạng thái mong muốn.

Ví dụ, yêu cầu có thể là:

- Một mạng ảo có CIDR 10.20.0.0/16.
- Có hai subnet nằm trong các vùng sẵn sàng khác nhau.
- Một nhóm máy ảo sử dụng loại máy đã quy định.
- Dịch vụ web phải được cài và đang chạy.
- Chỉ cho phép lưu lượng HTTPS từ các nguồn đã được phê duyệt.

Mô tả không nhất thiết chỉ ra thứ tự gọi từng API để tạo mạng, subnet hay máy ảo. Công cụ phân tích các khai báo và quan hệ phụ thuộc để lập kế hoạch.

### Ví dụ với Terraform

Đoạn HCL sau mô tả một mạng ảo trên AWS:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "application-network"
    Environment = var.environment
  }
}
~~~

Mã mô tả một tài nguyên VPC với các thuộc tính mong muốn. Khi chạy terraform plan, Terraform sử dụng cấu hình, state và dữ liệu đọc từ provider để tính toán thay đổi dự kiến. Nếu VPC chưa tồn tại, kế hoạch có thể đề xuất tạo mới. Nếu một thuộc tính được hỗ trợ thay đổi tại chỗ và giá trị thực tế khác cấu hình, kế hoạch có thể đề xuất cập nhật. Nếu thuộc tính yêu cầu thay thế tài nguyên, kế hoạch sẽ thể hiện hành động thay thế.

Người vận hành xem xét kế hoạch trước khi chạy terraform apply. Công cụ xử lý thứ tự dựa trên đồ thị phụ thuộc và thực hiện các thao tác cần thiết. Người viết tập trung vào trạng thái mong muốn thay vì tự duy trì toàn bộ chuỗi lệnh API.

### Đặc điểm chính

- Mô tả **what**: hệ thống cần có trạng thái nào.
- Công cụ quyết định **how**: cần tạo, cập nhật hay thay thế tài nguyên ra sao.
- Có thể lập kế hoạch thay đổi trước khi áp dụng nếu công cụ hỗ trợ.
- Có thể phát hiện sai lệch giữa cấu hình, state và tài nguyên thực tế.
- Phù hợp với tài nguyên có thuộc tính rõ, vòng đời xác định và API đọc/ghi ổn định.

## 2. Tiếp cận mệnh lệnh là gì?

Tiếp cận mệnh lệnh tập trung vào **các hành động cần thực hiện**. Người viết chỉ định thứ tự và nội dung của các bước để đưa hệ thống từ trạng thái hiện tại sang trạng thái mong muốn.

Ví dụ, để chuẩn bị một máy chủ web, một quy trình mệnh lệnh có thể yêu cầu:

1. Cập nhật danh sách gói phần mềm.
2. Cài Nginx.
3. Tạo thư mục chứa nội dung trang web.
4. Sao chép tệp cấu hình vào máy.
5. Kiểm tra cú pháp cấu hình.
6. Khởi động lại dịch vụ Nginx.

Mỗi bước có thể phụ thuộc vào kết quả của bước trước. Người viết quy định cách thực hiện, điều kiện, thứ tự và cách xử lý lỗi.

### Ví dụ bằng shell script

~~~bash
#!/usr/bin/env bash
set -euo pipefail

sudo apt-get update
sudo apt-get install -y nginx

sudo install -d -o root -g root -m 0755 /var/www/example
sudo install -m 0644 ./site.conf /etc/nginx/sites-available/example

sudo ln -sfn /etc/nginx/sites-available/example \
  /etc/nginx/sites-enabled/example

sudo nginx -t
sudo systemctl enable nginx
sudo systemctl restart nginx
~~~

Script mô tả tuần tự các lệnh. Cấu hình shell ở đầu script giúp một số lỗi được phát hiện sớm và khiến script dừng trong các trường hợp tương ứng. Tuy nhiên, việc dừng khi có lỗi không tự động khôi phục những thay đổi đã thực hiện ở các bước trước.

Nếu chạy lại script, các lệnh có thể tiếp tục thực hiện. Một số lệnh như cài gói hoặc tạo liên kết tượng trưng có thể cho kết quả ổn định khi chạy nhiều lần, nhưng điều đó không bảo đảm toàn bộ quy trình luôn an toàn khi lặp. Script cần kiểm tra trạng thái, xử lý trường hợp tài nguyên đã tồn tại và có chiến lược phục hồi phù hợp.

### Đặc điểm chính

- Mô tả **how**: thực hiện những bước nào và theo thứ tự nào.
- Người viết kiểm soát rõ chuỗi hành động và điều kiện rẽ nhánh.
- Linh hoạt với các tác vụ đặc thù, quy trình chuyển đổi hoặc thao tác cần tương tác với hệ thống khác.
- Có thể khó dự đoán trạng thái cuối nếu bước trước thất bại hoặc trạng thái ban đầu không như giả định.
- Cần chủ động thiết kế khả năng chạy lại, kiểm tra kết quả và xử lý lỗi.

## 3. So sánh hai cách tiếp cận

| Khía cạnh | Khai báo (declarative) | Mệnh lệnh (imperative) |
|---|---|---|
| Trọng tâm | Trạng thái cuối cùng mong muốn | Chuỗi hành động để thay đổi hệ thống |
| Câu hỏi chính | Hệ thống cần có gì và như thế nào? | Cần thực hiện những bước nào? |
| Người quyết định cách thực hiện | Công cụ dựa trên cấu hình, state và provider | Người viết quy trình hoặc script |
| Thứ tự thực thi | Công cụ thường suy ra từ quan hệ phụ thuộc | Được chỉ định rõ trong mã |
| Lập kế hoạch | Nhiều công cụ có thể tạo plan hoặc diff trước khi áp dụng | Thường cần tự xây dựng bước preview hoặc kiểm tra |
| Trạng thái hiện tại | Thường được đọc và so sánh với trạng thái mong muốn | Có thể được kiểm tra, nhưng người viết phải chủ động thiết kế |
| Chạy lại | Có thể hội tụ về trạng thái mong muốn nếu công cụ và tài nguyên hỗ trợ | Phụ thuộc vào từng lệnh và cách xử lý trường hợp đã thực hiện |
| Sai lệch cấu hình | Có thể phát hiện qua refresh, plan hoặc reconciliation | Cần bước kiểm tra và so sánh được viết trong quy trình |
| Xử lý nhánh phức tạp | Có thể biểu đạt qua biến, điều kiện và module nhưng có giới hạn theo công cụ | Linh hoạt với vòng lặp, điều kiện và logic tùy biến |
| Ví dụ thường gặp | Terraform, OpenTofu, Kubernetes manifests | Shell script, lệnh CLI tuần tự, playbook dạng command/script |

Sự khác biệt nằm ở cách mô tả và phân công trách nhiệm. Công cụ khai báo vẫn thực thi các lệnh cụ thể bên dưới; script mệnh lệnh vẫn có thể kiểm tra trạng thái và chạy theo hướng idempotent. Không nên đánh giá chỉ dựa trên tên công cụ: cần xem cách một cấu hình hoặc một tác vụ cụ thể được viết và thực thi.

## 4. Desired state, actual state và quá trình hội tụ

Cách tiếp cận khai báo thường gắn với ba khái niệm:

- **Desired state:** trạng thái mà mã yêu cầu hệ thống đạt được.
- **Actual state:** trạng thái đang tồn tại trên nền tảng hoặc trong máy chủ.
- **Reconciliation (đối soát/hội tụ):** quá trình so sánh hai trạng thái và thực hiện thay đổi để actual state tiến gần desired state.

Ví dụ, cấu hình khai báo yêu cầu ba instance web. Nếu hiện tại chỉ có hai instance, công cụ hoặc controller có thể tạo thêm một instance. Nếu có bốn instance và công cụ sở hữu số lượng đó, nó có thể giảm về ba. Cách xử lý cụ thể tùy công cụ, phạm vi quản lý và chính sách bảo vệ tài nguyên.

Với Terraform, state lưu thông tin ánh xạ giữa địa chỉ tài nguyên trong cấu hình và đối tượng thực trên nền tảng. Khi lập kế hoạch, Terraform kết hợp cấu hình, state và dữ liệu từ provider để xác định các thay đổi cần thiết. State không phải lúc nào cũng phản ánh mọi thuộc tính mới nhất của nền tảng; terraform plan có thể refresh thông tin từ provider trong quá trình lập kế hoạch, tùy cấu hình và phiên bản.

Với Kubernetes, manifest khai báo số replica mong muốn của một Deployment. Controller liên tục quan sát trạng thái cluster và tạo hoặc xóa Pod để điều chỉnh số lượng thực tế. Đây là ví dụ rõ về mô hình reconciliation: người dùng khai báo trạng thái đích, controller theo dõi và thực hiện các hành động cần thiết khi có sai lệch.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
~~~

Khai báo này yêu cầu Deployment quản lý ba Pod chạy image đã chỉ định. Người vận hành không cần viết riêng một lệnh tạo từng Pod. Nếu một Pod bị xóa hoặc node gặp sự cố, controller có thể tạo Pod thay thế để duy trì số lượng mong muốn, trong phạm vi cluster có đủ tài nguyên và các điều kiện scheduling được đáp ứng.

## 5. Idempotency và khả năng chạy lại

**Idempotency (tính lũy đẳng)** là thuộc tính mà việc áp dụng cùng một thao tác nhiều lần tạo ra cùng kết quả cuối như khi áp dụng một lần, trong điều kiện thích hợp. Đây là yếu tố quan trọng với cả hai cách tiếp cận.

Trong cấu hình khai báo, một resource được mô tả là phải tồn tại với một số thuộc tính cụ thể. Nếu trạng thái hiện tại đã đúng, công cụ thường không cần tạo lại tài nguyên. Ví dụ, Ansible có thể bảo đảm một gói phần mềm ở trạng thái present:

~~~yaml
- name: Ensure Nginx is installed
  ansible.builtin.package:
    name: nginx
    state: present
~~~

Task này diễn đạt trạng thái cần đạt, không yêu cầu chạy một lệnh cài đặt vô điều kiện ở mọi lần thực thi. Ansible kiểm tra trạng thái gói và chỉ thay đổi khi cần.

Với cách mệnh lệnh, người viết phải thiết kế tính lũy đẳng. Thay vì luôn tạo người dùng mới, script nên kiểm tra người dùng đã tồn tại hay chưa. Thay vì luôn thêm một dòng vào tệp cấu hình, script nên quản lý nội dung theo một cách không tạo ra các dòng trùng lặp.

Ví dụ minh họa:

~~~bash
if ! id deploy >/dev/null 2>&1; then
  sudo useradd --create-home --shell /bin/bash deploy
fi
~~~

Đoạn script kiểm tra người dùng trước khi tạo. Tuy nhiên, đây mới là một bước nhỏ; để cả quy trình có thể chạy lại an toàn, cần xem xét tất cả tác vụ, trạng thái lỗi giữa chừng và các tác động phụ như gửi thông báo, migration hoặc xóa dữ liệu.

Idempotency cũng không đồng nghĩa với an toàn tuyệt đối. Một khai báo có thể hợp lệ nhưng khiến công cụ thay thế máy ảo, xóa tài nguyên hoặc khởi động lại dịch vụ. Luôn xem xét plan, tác động vòng đời và khả năng phục hồi trước khi áp dụng.

## 6. Khi nào nên chọn cách khai báo?

Cách khai báo thường phù hợp khi quản lý tài nguyên có trạng thái rõ và cần duy trì nhất quán qua nhiều lần chạy.

Các trường hợp tiêu biểu:

- **Mạng và tài nguyên cloud:** VPC, subnet, route, security group, máy ảo, load balancer, storage và database service.
- **Quyền và chính sách:** IAM role, policy, mã hóa, giới hạn vùng triển khai và nhãn tài nguyên.
- **Cluster và workload:** namespace, Deployment, Service, ConfigMap và các tài nguyên Kubernetes có trạng thái mong muốn rõ.
- **Cấu hình máy chủ:** gói phần mềm, tài khoản, tệp cấu hình và trạng thái service qua module quản lý cấu hình khai báo.
- **Môi trường nhiều tầng:** dev, staging và production cần cấu trúc tương tự nhưng có tham số khác nhau.
- **Kiểm soát thay đổi:** cần xem diff hoặc plan, review mã và theo dõi drift.

Ví dụ, một nhóm muốn tạo ba môi trường có cùng kiến trúc mạng nhưng khác CIDR và kích thước máy. Dùng module IaC với biến đầu vào giúp tái sử dụng mô tả và giữ các môi trường nhất quán. Mỗi môi trường có state riêng theo thiết kế, quyền truy cập phù hợp và quy trình apply được kiểm soát.

## 7. Khi nào nên chọn cách mệnh lệnh?

Cách mệnh lệnh thường phù hợp khi thứ tự bước thực hiện là một phần thiết yếu của yêu cầu, hoặc khi cần điều phối logic đặc thù mà công cụ khai báo không mô hình hóa tốt.

Các trường hợp tiêu biểu:

- **Bootstrap một lần:** chuẩn bị công cụ ban đầu trên máy mới, thiết lập kết nối hoặc cài thành phần cần thiết để công cụ quản lý cấu hình tiếp tục làm việc.
- **Quy trình chuyển đổi:** di chuyển dữ liệu, chuyển traffic theo từng giai đoạn hoặc cập nhật hệ thống theo một thứ tự bắt buộc.
- **Tác vụ chẩn đoán:** thu thập log, kiểm tra kết nối, đối chiếu phiên bản hoặc tạo gói thông tin phục vụ điều tra.
- **Thao tác vận hành đặc thù:** gọi API của hệ thống cũ, phối hợp nhiều dịch vụ hoặc xử lý trường hợp chưa có provider/module phù hợp.
- **Quy trình có điều kiện:** chỉ thực hiện bước tiếp theo khi một kiểm tra nghiệp vụ hoặc kỹ thuật đã đạt.

Ví dụ, chuyển dữ liệu từ database cũ sang database mới có thể cần một chuỗi bước: kiểm tra dung lượng, tạo bản sao, chạy đồng bộ, xác minh số lượng bản ghi, chuyển luồng ghi, theo dõi và chỉ sau đó mới ngừng hệ thống cũ. Một script điều phối có thể phù hợp để thực hiện thứ tự này, nhưng từng bước cần cơ chế kiểm tra, checkpoint, phê duyệt và khôi phục rõ ràng.

Với tác vụ ảnh hưởng dữ liệu, không nên dùng một chuỗi lệnh thiếu kiểm soát chỉ vì nó dễ viết. Hãy xác định trước điều kiện dừng, cách chạy lại sau lỗi, cách xác nhận kết quả và cách xử lý khi không thể rollback.

## 8. Kết hợp declarative và imperative trong cùng hệ thống

Trong thực tế, một nền tảng IaC thường kết hợp cả hai cách tiếp cận. Cấu hình khai báo mô tả tài nguyên và trạng thái đích; các bước mệnh lệnh điều phối công việc, gọi công cụ hoặc xử lý tác vụ có thứ tự.

Ví dụ, triển khai một dịch vụ web có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    A["Commit mã IaC"] --> B["Format, validate và kiểm thử"]
    B --> C["Tạo plan"]
    C --> D{"Review và phê duyệt"}
    D -->|Đạt| E["Apply tài nguyên khai báo"]
    D -->|Không đạt| X["Điều chỉnh cấu hình"]
    E --> F["Kiểm tra máy chủ sẵn sàng"]
    F --> G["Chạy cấu hình máy chủ"]
    G --> H["Triển khai artifact ứng dụng"]
    H --> I["Health check và smoke test"]
    I --> J["Theo dõi drift và trạng thái dịch vụ"]
~~~

Trong luồng này:

- Terraform quản lý mạng, máy ảo, security group và load balancer theo khai báo.
- Một bước điều phối chờ máy chủ sẵn sàng và cung cấp thông tin kết nối cho inventory.
- Ansible quản lý gói phần mềm, tài khoản, tệp cấu hình và trạng thái dịch vụ.
- Pipeline triển khai ứng dụng phát hành artifact theo phiên bản.
- Các lệnh kiểm tra hoặc script chỉ thực hiện tác vụ chuyên biệt có thứ tự.

### Một nguyên tắc quan trọng: xác định nguồn quản lý có thẩm quyền

Khi kết hợp nhiều công cụ, cần xác định công cụ nào sở hữu từng tài nguyên hoặc thuộc tính. Ví dụ, nếu Terraform và một script cùng sửa một security group, hai quy trình có thể ghi đè lẫn nhau. Nếu cloud-init và Ansible cùng quản lý một tệp cấu hình, kết quả có thể thay đổi theo thứ tự chạy.

Hãy ghi rõ ranh giới:

| Đối tượng hoặc thuộc tính | Nguồn quản lý đề xuất |
|---|---|
| VPC, subnet, route table | Terraform/OpenTofu |
| Số replica mong muốn của Deployment | Kubernetes manifest hoặc Helm |
| Số lượng instance theo tải | Autoscaling controller trong giới hạn được khai báo |
| Gói phần mềm và tệp cấu hình máy chủ | Ansible hoặc công cụ configuration management |
| Phiên bản artifact ứng dụng | Deployment pipeline |
| Schema database | Công cụ migration |
| Mật khẩu và token | Secrets manager |
| Quyết định phê duyệt ngoại lệ production | Quy trình phê duyệt có lưu vết |

Nếu một thuộc tính được điều khiển động bởi controller, không nên liên tục ép nó về một giá trị tĩnh khác với chính sách runtime. Mã nên khai báo chính sách hoặc giới hạn; controller chịu trách nhiệm điều chỉnh trong phạm vi đã cho phép.

## 9. State, drift và kiểm soát thay đổi

Cách khai báo thường phụ thuộc vào khả năng đối chiếu trạng thái. Với Terraform, state giúp ghi nhận tài nguyên mà cấu hình quản lý. State cần được bảo vệ, lưu trữ tập trung khi làm việc nhóm và khóa phù hợp để tránh các lần apply đồng thời làm hỏng dữ liệu trạng thái.

Drift xuất hiện khi tài nguyên thực tế khác với cấu hình hoặc state mà công cụ mong đợi. Có thể do người vận hành sửa thủ công, công cụ khác thay đổi hoặc controller runtime điều chỉnh tài nguyên. Khi phát hiện drift, hãy xác định nguyên nhân và chủ sở hữu trước khi áp dụng kế hoạch khôi phục.

Cách mệnh lệnh cũng có thể phát hiện drift, nhưng người viết phải thêm các bước đọc trạng thái và so sánh. Ví dụ, script có thể truy vấn API để kiểm tra security group hiện tại, so sánh với danh sách nguồn được phê duyệt và chỉ thực hiện cập nhật khi cần. Nếu bỏ qua bước kiểm tra, script có thể áp dụng lại thay đổi không phù hợp với trạng thái thực tế.

Quy trình CI/CD an toàn nên có:

1. Kiểm tra cú pháp, format, validate và kiểm thử module.
2. Kiểm tra chính sách và quét bí mật.
3. Tạo plan hoặc báo cáo diff gắn với đúng commit.
4. Review các thao tác tạo, cập nhật, thay thế và xóa.
5. Yêu cầu phê duyệt theo mức độ rủi ro.
6. Áp dụng với state backend, quyền và locking phù hợp.
7. Kiểm tra readiness và kết quả sau triển khai.
8. Lưu dấu commit, người phê duyệt, đầu ra kiểm tra và trạng thái thực tế.

Với script mệnh lệnh, cần bổ sung log từng bước, mã thoát rõ ràng, timeout, retry có giới hạn và checkpoint nếu quy trình dài. Retry chỉ an toàn khi thao tác có thể chạy lại hoặc đã có cơ chế nhận biết bước hoàn thành. Không tự động retry một lệnh có thể tạo dữ liệu trùng, gửi giao dịch hoặc xóa dữ liệu nếu chưa hiểu tác động.

## 10. Những lỗi thường gặp

**Cho rằng khai báo có nghĩa là không có thứ tự thực thi.** Công cụ khai báo vẫn phải thực hiện thao tác theo một thứ tự. Thứ tự đó thường được suy ra từ dependency graph và có thể chạy song song ở những phần độc lập. Nếu khai báo thiếu quan hệ phụ thuộc, công cụ có thể không biết một tài nguyên cần chờ tài nguyên khác.

**Cho rằng script chạy nhiều lần luôn an toàn.** Các lệnh tạo tài nguyên, thêm dòng cấu hình, migration hoặc gửi yêu cầu có thể lặp lại tác động. Cần kiểm tra trạng thái, lưu checkpoint hoặc dùng công cụ có cơ chế idempotent.

**Dùng cách mệnh lệnh cho mọi tài nguyên dài hạn.** Chuỗi lệnh tạo mạng, máy ảo và quyền truy cập có thể khó theo dõi khi môi trường thay đổi qua thời gian. Nếu công cụ khai báo có thể quản lý vòng đời tài nguyên, nên mô tả desired state và dùng plan để review.

**Dùng cách khai báo cho một quy trình nghiệp vụ cần checkpoint.** Migration dữ liệu hoặc chuyển traffic có thể cần xác nhận sau từng bước. Một khai báo trạng thái đơn lẻ không nhất thiết thể hiện được toàn bộ quy trình chuyển tiếp. Hãy dùng công cụ chuyên biệt hoặc workflow điều phối.

**Không quản lý state và quyền thực thi.** State có thể chứa dữ liệu nhạy cảm và cần được bảo vệ. Script hoặc pipeline có quyền quá rộng cũng có thể gây tác động ngoài dự kiến. Cần cấp quyền tối thiểu và tách quyền plan với quyền apply khi phù hợp.

**Đồng thời để nhiều công cụ sở hữu cùng một thuộc tính.** Khi Terraform, script bootstrap và công cụ cấu hình cùng sửa một thuộc tính, drift và ghi đè sẽ khó xử lý. Cần xác định một nguồn có thẩm quyền và quy định cách bàn giao giữa các bước.

## 11. Ghi nhớ

Declarative mô tả trạng thái cuối cùng mà hạ tầng cần đạt; công cụ xác định các hành động để hội tụ về trạng thái đó. Imperative mô tả các bước cần thực hiện; người viết kiểm soát thứ tự, điều kiện và cách xử lý kết quả.

Dùng cách khai báo cho tài nguyên và cấu hình có trạng thái đích rõ ràng, cần tái tạo, kiểm tra và duy trì nhất quán. Dùng cách mệnh lệnh cho bootstrap, điều phối, chuyển đổi và tác vụ đặc thù cần kiểm soát trình tự. Trong nhiều hệ thống, hai cách được phối hợp: khai báo quản lý trạng thái dài hạn, còn workflow mệnh lệnh điều phối các bước triển khai và vận hành.

Dù chọn cách nào, hãy kiểm tra khả năng chạy lại, quản lý phụ thuộc, bảo vệ state và bí mật, ghi nhận sai lệch, rà soát tác động và chuẩn bị phương án phục hồi. Đó là nền tảng để IaC giúp môi trường có thể tái tạo và thay đổi an toàn.
