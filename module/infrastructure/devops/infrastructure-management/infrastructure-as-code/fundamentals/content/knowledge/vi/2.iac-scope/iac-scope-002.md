# Phân biệt triển khai ứng dụng và cấp phát tài nguyên

Trong một hệ thống phần mềm, việc đưa một dịch vụ vào hoạt động thường cần hai nhóm công việc: chuẩn bị hạ tầng để dịch vụ có nơi chạy và đưa phiên bản ứng dụng lên môi trường đó. Hai công việc có liên quan chặt chẽ, nhưng quản lý những đối tượng khác nhau. Phân biệt chúng giúp xác định đúng phạm vi của Infrastructure as Code (IaC), chia trách nhiệm giữa các nhóm và thiết kế quy trình thay đổi an toàn.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, IaC tập trung mô tả trạng thái hạ tầng mong muốn, quản lý quan hệ phụ thuộc, state và sai lệch cấu hình để có thể tái tạo môi trường nhất quán. Vì vậy, cần nhận diện rõ phần nào là cấp phát tài nguyên hạ tầng và phần nào là triển khai phần mềm sử dụng hạ tầng ấy.

## Cấp phát tài nguyên là gì?

**Cấp phát tài nguyên (infrastructure provisioning)** là quá trình tạo mới, cập nhật hoặc hủy các tài nguyên mà ứng dụng cần để hoạt động. Những tài nguyên này thường thuộc nhà cung cấp đám mây, trung tâm dữ liệu hoặc nền tảng chạy workload.

Ví dụ về tài nguyên được cấp phát:

- Mạng ảo, subnet, bảng định tuyến, cổng kết nối và quy tắc tường lửa.
- Máy ảo, nhóm máy, cụm Kubernetes và nhóm node.
- Cơ sở dữ liệu được quản lý, bucket lưu trữ và volume.
- Tài khoản dịch vụ, role, policy và các quyền truy cập.
- Bộ cân bằng tải, DNS, địa chỉ IP và các thành phần nền tảng khác.

Kết quả của provisioning là một tập tài nguyên tồn tại với cấu hình và mối quan hệ xác định. Chẳng hạn, một môi trường có mạng riêng, subnet cho ứng dụng, cụm Kubernetes, cơ sở dữ liệu và danh tính dịch vụ. Ứng dụng có thể sử dụng các tài nguyên này sau khi chúng sẵn sàng.

Với IaC, người vận hành mô tả trạng thái mong muốn bằng mã hoặc cấu hình khai báo. Công cụ IaC so sánh mô tả đó với state và trạng thái thực tế, sau đó đề xuất các thao tác cần thiết. Một quy trình điển hình là xem kế hoạch thay đổi, rà soát tác động rồi mới áp dụng. Nhờ vậy, việc dựng môi trường mới hoặc tái tạo môi trường hiện có trở nên nhất quán và có thể kiểm tra.

## Triển khai ứng dụng là gì?

**Triển khai ứng dụng (application deployment)** là quá trình đưa một phiên bản phần mềm đã được xây dựng và đóng gói đến môi trường chạy, cấu hình cách phần mềm hoạt động, rồi xác nhận phiên bản đó phục vụ được yêu cầu.

Các hoạt động thường gặp gồm:

- Lấy artifact hoặc image đã được build và kiểm tra.
- Đưa image, package hoặc binary đến môi trường đích.
- Cập nhật phiên bản workload, cấu hình ứng dụng và biến môi trường.
- Thực hiện rollout, kiểm tra readiness/health và theo dõi lỗi sau phát hành.
- Rollback về phiên bản trước nếu bản phát hành không đạt yêu cầu.

Ví dụ, sau khi cụm Kubernetes và cơ sở dữ liệu đã sẵn sàng, nhóm phát triển triển khai image `orders-api:1.8.2`, đặt số replica, cấu hình kết nối cơ sở dữ liệu và theo dõi rollout. Đây là triển khai ứng dụng vì thay đổi chính là phiên bản và cách chạy của dịch vụ `orders-api`.

Triển khai ứng dụng thường gắn với vòng đời phát hành phần mềm: build, kiểm thử, phát hành, giám sát và rollback. Một bản phát hành có thể diễn ra nhiều lần trong khi hạ tầng nền tảng không thay đổi.

## So sánh hai hoạt động

| Khía cạnh | Cấp phát tài nguyên | Triển khai ứng dụng |
| --- | --- | --- |
| Đối tượng chính | Tài nguyên hạ tầng và nền tảng | Phiên bản phần mềm và workload |
| Câu hỏi cần trả lời | Môi trường cần những tài nguyên nào và cấu hình ra sao? | Phiên bản nào sẽ chạy, với cấu hình và cách phát hành nào? |
| Kết quả | Mạng, máy tính, lưu trữ, quyền truy cập, cụm chạy và endpoint | Dịch vụ hoặc ứng dụng chạy một phiên bản cụ thể |
| Đầu vào thường gặp | Mô tả kiến trúc, kích thước, vùng triển khai, chính sách và tham số môi trường | Artifact/image, phiên bản, cấu hình ứng dụng và chiến lược rollout |
| Nhịp thay đổi | Thường ít thường xuyên hơn và có thể ảnh hưởng nhiều workload | Có thể diễn ra thường xuyên theo chu kỳ phát hành |
| Kiểm tra trọng tâm | Kế hoạch tạo/sửa/xóa, phụ thuộc, quyền, chi phí và sai lệch cấu hình | Tính sẵn sàng, lỗi khởi động, tương thích, health check và chất lượng bản phát hành |
| Cơ chế theo dõi | State của công cụ IaC và trạng thái tài nguyên từ nền tảng | Trạng thái rollout, revision hoặc trạng thái workload của nền tảng triển khai |

Hai nhóm công việc có thể dùng chung một nền tảng tự động hóa hoặc cùng xuất hiện trong một pipeline CI/CD. Tuy nhiên, mục tiêu quản lý vẫn khác nhau. Một pipeline có thể vừa áp dụng thay đổi hạ tầng vừa phát hành ứng dụng, nhưng nên thể hiện rõ từng giai đoạn và điều kiện chuyển tiếp.

## Ví dụ: đưa một dịch vụ lên Kubernetes

Giả sử nhóm cần đưa dịch vụ `orders-api` lên môi trường production. Công việc có thể được chia thành hai lớp.

**Lớp hạ tầng:** dùng IaC để tạo mạng, subnet, quyền truy cập, cụm Kubernetes, nhóm node, cơ sở dữ liệu và các thành phần nền tảng cần thiết. Mã IaC mô tả cấu hình mong muốn; kế hoạch thay đổi cho biết tài nguyên nào sẽ được tạo, cập nhật hoặc hủy.

Ví dụ rút gọn về một tài nguyên hạ tầng được mô tả bằng Terraform:

```hcl
resource "aws_s3_bucket" "order_uploads" {
  bucket_prefix = "order-uploads-"
}
```

Đoạn mã trên khai báo một bucket lưu trữ. Nó không build hay phát hành mã nguồn của `orders-api`; nó tạo một tài nguyên mà ứng dụng có thể được cấp quyền sử dụng.

**Lớp ứng dụng:** sau khi nền tảng sẵn sàng, nhóm phát hành image của dịch vụ lên cụm. Ví dụ, một Kubernetes Deployment mô tả image và số bản sao cần chạy:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.8.2
          ports:
            - containerPort: 8080
```

Manifest này mô tả workload ứng dụng cần chạy. Kubernetes sẽ tạo và duy trì các Pod theo trạng thái mong muốn. Thay image từ `1.8.2` sang `1.8.3` là một thay đổi phát hành ứng dụng; thay kích thước node hoặc tạo thêm subnet là thay đổi hạ tầng.

Trong thực tế, ranh giới có thể phụ thuộc cách tổ chức hệ thống. Kubernetes Deployment và Service là các đối tượng tài nguyên của Kubernetes theo nghĩa API, nhưng trong quy trình vận hành chúng thường thuộc lớp triển khai workload ứng dụng. Ngược lại, cụm Kubernetes, node, mạng và quyền nền tảng thường thuộc lớp provisioning hạ tầng. Hãy phân loại theo mục đích quản lý, chủ sở hữu vòng đời và tác động của thay đổi, thay vì chỉ dựa vào tên loại đối tượng.

## Công cụ có thể chồng lấn, nhưng mục đích vẫn cần rõ ràng

Một số công cụ có thể thực hiện nhiều loại thao tác:

- Terraform, OpenTofu hoặc CloudFormation thường được dùng để mô tả và cấp phát tài nguyên hạ tầng.
- Ansible có thể cấu hình máy chủ, cài đặt phần mềm hoặc thực hiện một số bước triển khai.
- Helm và Kubernetes manifest thường được dùng để cài đặt hoặc cập nhật workload trên cụm Kubernetes.
- Công cụ CI/CD điều phối build, kiểm thử, provisioning và deployment theo các giai đoạn của quy trình.

Không nên phân loại một hoạt động chỉ theo tên công cụ. Ví dụ, một pipeline chạy Terraform rồi chạy Helm đang thực hiện cả hai nhóm công việc. Tương tự, Helm có thể tạo Kubernetes Service hoặc Ingress để ứng dụng được truy cập; điều đó không làm cho việc phát hành image ứng dụng trở thành provisioning cụm hạ tầng.

Khi chọn công cụ và phân chia trách nhiệm, hãy xác định:

1. Đối tượng nào được quản lý và ai chịu trách nhiệm về vòng đời của đối tượng đó?
2. Thay đổi có ảnh hưởng đến nền tảng dùng chung hay chỉ đến một ứng dụng?
3. Trạng thái mong muốn được lưu và kiểm tra ở đâu? Ví dụ, state của Terraform khác với revision của một bản phát hành Helm.
4. Có thể xem trước, phê duyệt và khôi phục thay đổi bằng cơ chế nào?

Việc phân định rõ giúp tránh để nhiều công cụ cùng quản lý một tài nguyên theo những mô tả xung đột. Chẳng hạn, nếu Terraform và một quy trình khác cùng thay đổi thủ công cấu hình của một security group, state và cấu hình thực tế có thể không còn đồng nhất. Cần xác định một nơi sở hữu cấu hình mong muốn và quy định cách các quy trình khác tương tác với nó.

## Tổ chức quy trình CI/CD an toàn

Một quy trình thường có thể tổ chức theo thứ tự sau:

1. **Kiểm tra thay đổi IaC:** định dạng và kiểm tra mã, chạy kiểm thử phù hợp, tạo kế hoạch thay đổi.
2. **Rà soát và cấp phát:** xem các thao tác tạo, sửa, xóa; đánh giá phụ thuộc, quyền truy cập và tác động; phê duyệt rồi áp dụng khi cần.
3. **Chuẩn bị phát hành:** build artifact/image, chạy kiểm thử và lưu phiên bản có thể truy xuất.
4. **Triển khai ứng dụng:** phát hành phiên bản lên môi trường, kiểm tra rollout và health check.
5. **Theo dõi và xử lý:** quan sát lỗi, tải và tính sẵn sàng; rollback ứng dụng hoặc thực hiện thay đổi hạ tầng theo quy trình tương ứng.

Thông tin đầu ra từ provisioning, chẳng hạn endpoint cơ sở dữ liệu hoặc tên cụm, có thể được chuyển cho bước triển khai ứng dụng thông qua cơ chế cấu hình và quản lý bí mật phù hợp. Không ghi mật khẩu, token hay khóa truy cập trực tiếp vào mã IaC, manifest hoặc log pipeline. Dùng secret manager hoặc cơ chế cấp phát danh tính của nền tảng, giới hạn quyền theo đúng nhu cầu của từng giai đoạn.

Hai loại thay đổi cũng cần cách đánh giá rủi ro khác nhau. Thay đổi hạ tầng có thể tác động đến nhiều dịch vụ hoặc làm mất dữ liệu nếu xóa nhầm tài nguyên lưu trữ. Thay đổi ứng dụng có thể gây lỗi chức năng hoặc gián đoạn trong quá trình rollout. Vì vậy, kế hoạch IaC cần được rà soát trước khi áp dụng; bản phát hành ứng dụng cần có kiểm thử, kiểm tra sức khỏe và phương án rollback.

## Những nhầm lẫn thường gặp

- **Cài ứng dụng lên máy ảo không đồng nghĩa với cấp phát máy ảo.** Tạo máy ảo, mạng và ổ đĩa là provisioning; cài package, cập nhật binary và khởi động dịch vụ là triển khai hoặc cấu hình ứng dụng.
- **Tạo Kubernetes Deployment không đồng nghĩa với tạo cụm Kubernetes.** Deployment quản lý workload bên trong cụm; cụm, node và mạng nền tảng là phần hạ tầng.
- **Chạy chung một pipeline không làm hai hoạt động trở thành một.** Pipeline là cơ chế điều phối. Nó có thể chứa nhiều giai đoạn với mục tiêu, quyền hạn và bước phê duyệt riêng.
- **Một công cụ có thể phục vụ nhiều mục đích.** Hãy nhìn vào đối tượng và vòng đời được quản lý để phân loại công việc.
- **Provisioning xong chưa có nghĩa ứng dụng đã sẵn sàng.** Hạ tầng có thể đã tồn tại nhưng ứng dụng chưa được phát hành, chưa có cấu hình hoặc chưa vượt qua health check.

## Tự kiểm tra

Với mỗi hoạt động dưới đây, hãy xác định đó là cấp phát tài nguyên hay triển khai ứng dụng:

| Hoạt động | Phân loại | Lý do |
| --- | --- | --- |
| Tạo subnet riêng cho production | Cấp phát tài nguyên | Tạo thành phần mạng của môi trường |
| Tăng số replica của `orders-api` từ 3 lên 5 | Triển khai ứng dụng | Thay đổi số workload instance của dịch vụ |
| Tạo cơ sở dữ liệu được quản lý | Cấp phát tài nguyên | Tạo dịch vụ nền tảng để ứng dụng sử dụng |
| Phát hành image `orders-api:1.8.3` | Triển khai ứng dụng | Đưa phiên bản phần mềm mới vào môi trường chạy |
| Cấp role cho workload truy cập bucket | Cấp phát tài nguyên | Thay đổi danh tính và quyền trên nền tảng |
| Rollback Helm release về revision trước | Triển khai ứng dụng | Khôi phục phiên bản phát hành của workload |

Khi gặp một thao tác chưa rõ, hãy hỏi: **thao tác này đang tạo hoặc thay đổi nền tảng mà ứng dụng sử dụng, hay đang đưa một phiên bản phần mềm vào chạy trên nền tảng đó?** Câu trả lời giúp xác định phạm vi IaC, nơi lưu trạng thái, người phê duyệt và cách kiểm tra kết quả phù hợp.
