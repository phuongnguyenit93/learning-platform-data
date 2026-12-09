# Phân biệt khai báo hạ tầng với chạy script khởi tạo một lần

Khi tạo máy chủ, mạng, cơ sở dữ liệu hoặc triển khai ứng dụng, có hai cách mô tả công việc thường gặp. Ta có thể viết một chuỗi lệnh để tạo và cấu hình từng thành phần theo thứ tự, hoặc khai báo trạng thái mà hệ thống cần đạt được rồi giao cho công cụ hạ tầng thực hiện. Cách thứ nhất mang tính mệnh lệnh (imperative); cách thứ hai mang tính khai báo (declarative).

Một script khởi tạo một lần thường thực hiện các bước bootstrap khi tài nguyên mới được tạo, chẳng hạn cài gói, tạo thư mục, ghi cấu hình hoặc đăng ký dịch vụ. Khai báo hạ tầng mô tả các tài nguyên và thuộc tính mong muốn trong suốt vòng đời của chúng, chẳng hạn có hai máy ứng dụng, dùng một mạng riêng, mở đúng cổng và gắn một chính sách truy cập. Công cụ khai báo có thể so sánh trạng thái thực tế với trạng thái mong muốn rồi tạo, cập nhật hoặc xóa tài nguyên để đưa hệ thống về trạng thái được mô tả.

Hai cách tiếp cận có thể phối hợp với nhau. Điều quan trọng là xác định ai sở hữu trạng thái của từng thành phần, khi nào một thao tác được chạy lại và cách hệ thống xử lý khi có thay đổi hoặc lỗi.

## 1. Hai cách mô tả cùng một mục tiêu

Giả sử cần triển khai một dịch vụ web với các yêu cầu:

- Có một mạng riêng cho ứng dụng.
- Có hai máy chủ ứng dụng.
- Dịch vụ lắng nghe cổng 8080.
- Dịch vụ tự khởi động khi máy khởi động lại.
- Ứng dụng chạy phiên bản 2.4.

Với cách mệnh lệnh, script có thể thực hiện lần lượt:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

create_network
create_vm app-1
create_vm app-2
install_runtime
write_service_config
enable_service
start_service
~~~

Script mô tả các hành động cần gọi theo một thứ tự. Người viết phải quyết định lệnh nào chạy trước, cách kiểm tra tài nguyên đã tồn tại, cách cập nhật cấu hình và cách xử lý khi một bước thất bại.

Với cách khai báo, cấu hình mô tả trạng thái:

~~~hcl
network "application" {
  private = true
}

service "web" {
  replicas = 2
  port     = 8080
  version  = "2.4"
  enabled  = true
}
~~~

Đây là ví dụ giả lập để minh họa ý tưởng, không phải cú pháp của một công cụ cụ thể. Công cụ hiểu rằng hệ thống cần một mạng riêng và một dịch vụ có hai bản sao ở phiên bản 2.4. Nó tự xác định hành động cần thiết theo trạng thái hiện tại và khả năng của provider.

| Khía cạnh | Script mệnh lệnh | Khai báo hạ tầng |
|---|---|---|
| Mô tả | Các bước cần thực hiện | Trạng thái cần đạt |
| Thứ tự | Thường được viết rõ trong script | Engine suy ra từ quan hệ phụ thuộc |
| Chạy lại | Phụ thuộc logic của script | So sánh trạng thái rồi áp dụng chênh lệch |
| Thay đổi | Người viết thường thêm bước cập nhật | Sửa mô tả mong muốn rồi lập kế hoạch thay đổi |
| Phát hiện drift | Phải tự kiểm tra hoặc bổ sung công cụ | Công cụ có thể đối chiếu trạng thái thực tế với khai báo |
| Xóa tài nguyên | Cần viết lệnh xóa tương ứng | Công cụ có thể suy ra tài nguyên không còn được khai báo cần xử lý thế nào |

Khai báo không có nghĩa engine không thực hiện các bước. Engine vẫn phải gọi API, chạy lệnh hoặc thao tác trên provider; khác biệt nằm ở chỗ người dùng mô tả kết quả, còn engine chịu trách nhiệm xác định chuỗi hành động để đạt kết quả đó.

## 2. Desired state là gì?

**Desired state** (trạng thái mong muốn) là mô tả về trạng thái mà một hệ thống hoặc tài nguyên cần có tại một thời điểm. Nó có thể bao gồm:

- Số lượng bản sao của dịch vụ.
- Phiên bản image hoặc gói phần mềm.
- Cấu hình mạng và quyền truy cập.
- Dung lượng lưu trữ.
- Trạng thái bật/tắt của một thành phần.
- Các quan hệ phụ thuộc giữa tài nguyên.
- Chính sách bảo mật và các giới hạn vận hành.

Desired state trả lời câu hỏi “hệ thống nên trông như thế nào?”. Trạng thái thực tế (actual state) trả lời câu hỏi “hệ thống đang ở trạng thái nào?”.

Ví dụ:

| Thuộc tính | Desired state | Actual state |
|---|---|---|
| Số bản sao | 3 | 2 |
| Phiên bản | 2.4 | 2.3 |
| Cổng dịch vụ | 8080 | 8080 |
| Trạng thái | Đang chạy | Đang chạy |

Hệ thống đang thiếu một bản sao và chạy sai phiên bản. Engine có thể đề xuất hoặc thực hiện các thay đổi để đưa actual state gần với desired state.

Desired state thường được lưu trong file cấu hình, manifest, cơ sở dữ liệu điều khiển hoặc một kho trạng thái có phiên bản. Nó cần được xem như một phần của cấu hình vận hành, được review và quản lý thay đổi giống mã nguồn.

## 3. Script khởi tạo một lần là gì?

Script khởi tạo (bootstrap hoặc initialization script) là chương trình thực hiện các thao tác cần thiết khi một môi trường, máy chủ hoặc ứng dụng được tạo lần đầu. Ví dụ:

- Cài runtime và các gói hệ thống.
- Tạo tài khoản dịch vụ.
- Tạo thư mục dữ liệu và đặt quyền truy cập.
- Sinh file cấu hình từ template.
- Đăng ký dịch vụ với hệ thống giám sát.
- Chạy tác vụ chuẩn bị dữ liệu ban đầu.

Một script đơn giản:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

apt-get update
apt-get install -y nginx
install -d -o www-data -g www-data /srv/web
cp /tmp/site.conf /etc/nginx/sites-available/site.conf
systemctl enable nginx
systemctl restart nginx
~~~

Script này giả định chạy trên máy Linux dùng apt và systemd, đồng thời file /tmp/site.conf đã được đưa lên máy từ một bước trước. Nó mô tả các bước bootstrap cụ thể. Nếu chạy lại, việc cài gói có thể an toàn, nhưng thao tác ghi file, thay quyền hoặc restart dịch vụ có thể tạo tác động phụ và cần được kiểm tra theo môi trường.

Từ “một lần” mô tả ý định chạy ở một mốc vòng đời, chẳng hạn lần khởi động đầu tiên của máy mới. Nó không có nghĩa script tự nhiên chỉ chạy đúng một lần. Cơ chế gọi script, metadata của máy, bộ điều phối hoặc người vận hành mới quyết định nó được gọi bao nhiêu lần.

Một script có thể được gọi lại do máy khởi động lại, triển khai lại, retry sau lỗi hoặc người vận hành chạy thủ công. Vì vậy, nếu việc chạy lặp có thể gây hại, cần có cơ chế bảo vệ rõ ràng.

## 4. Vòng lặp reconcile của hệ thống khai báo

Nhiều hệ thống desired-state dùng một bộ điều khiển (controller) để liên tục hoặc theo yêu cầu so sánh trạng thái thực tế với trạng thái mong muốn. Quá trình này thường gọi là **reconciliation** (đối soát và điều chỉnh).

Một vòng reconcile khái quát:

~~~text
Đọc desired state
       |
       v
Quan sát actual state
       |
       v
Tính chênh lệch (diff)
       |
       v
Lập kế hoạch thay đổi
       |
       v
Áp dụng thay đổi
       |
       v
Kiểm tra kết quả
       |
       +------> Đã đạt? ------ Có ------> Chờ sự kiện / lần kiểm tra tiếp
                  |
                 Chưa
                  |
                  v
             Retry / báo lỗi
~~~

Ví dụ, cấu hình yêu cầu ba bản sao nhưng thực tế chỉ có hai. Controller có thể yêu cầu nền tảng tạo thêm một bản sao. Khi một máy bị hỏng, actual state lại lệch khỏi desired state; lần reconcile tiếp theo có thể tạo máy thay thế.

Không phải mọi công cụ hạ tầng khai báo đều chạy vòng lặp liên tục. Một số công cụ như Terraform thường được gọi theo các phiên lập kế hoạch và áp dụng (plan/apply). Các controller như Kubernetes controllers theo dõi trạng thái và liên tục reconcile khi có sự kiện hoặc đến chu kỳ kiểm tra. Cần hiểu mô hình vận hành của công cụ cụ thể trước khi kỳ vọng nó tự sửa drift.

### 4.1. Reconciliation không phải chạy lại nguyên script

Một controller tốt quan sát trạng thái rồi chỉ thực hiện những thay đổi cần thiết. Nếu tài nguyên đã đúng, vòng reconcile có thể không cần hành động.

Ví dụ:

- Desired replicas = 3, actual replicas = 3: không cần tạo thêm.
- Desired replicas = 3, actual replicas = 2: tạo một bản sao.
- Desired replicas = 3, actual replicas = 4: giảm về ba theo chính sách của controller.

Điều này giúp hệ thống phản ứng với drift và lỗi phát sinh sau bootstrap. Một script chạy lúc khởi tạo thường kết thúc sau khi hoàn thành các bước; nó không mặc nhiên tiếp tục giám sát và sửa đổi trạng thái khi hệ thống thay đổi về sau.

## 5. Drift: trạng thái thực tế lệch khỏi khai báo

**Configuration drift** (độ lệch cấu hình) xuất hiện khi trạng thái thực tế khác với trạng thái mong muốn hoặc cấu hình chuẩn đã được phê duyệt.

Ví dụ:

- Một người sửa thủ công firewall và mở thêm cổng.
- Máy chủ bị thay đổi phiên bản runtime.
- Số bản sao dịch vụ bị giảm ngoài hệ thống quản lý.
- Một tài nguyên bị xóa trực tiếp trên cloud console.
- Quyền truy cập được cấp thêm nhưng không cập nhật vào cấu hình.

Script bootstrap một lần thường không phát hiện các thay đổi này sau khi nó kết thúc. Muốn phát hiện, phải có một tác vụ kiểm tra khác, lịch chạy script định kỳ hoặc hệ thống quản lý cấu hình.

Một công cụ desired-state có thể phát hiện drift khi đối chiếu actual state với cấu hình. Tùy công cụ và chế độ vận hành, nó có thể:

- Chỉ báo cáo sự khác biệt.
- Tạo kế hoạch để người vận hành review.
- Tự sửa về desired state.
- Bỏ qua một số thuộc tính được cấu hình là do hệ thống khác quản lý.

Không phải mọi drift đều cần tự động sửa. Một thay đổi thủ công có thể là biện pháp khẩn cấp đang được điều tra. Chính sách xử lý drift cần xác định ai có quyền thay đổi trạng thái và cách hợp nhất thay đổi trở lại nguồn cấu hình chuẩn.

## 6. Idempotence và khả năng hội tụ

Hai khái niệm này thường được nhắc cùng nhau nhưng không đồng nghĩa.

### 6.1. Idempotence

Một thao tác là **idempotent** nếu áp dụng nhiều lần với cùng đầu vào không làm thay đổi kết quả sau lần đầu:

\[
f(f(s))=f(s)
\]

Ví dụ, thao tác “đảm bảo thư mục /srv/web tồn tại” có thể idempotent:

~~~bash
install -d /srv/web
~~~

Chạy nhiều lần vẫn bảo đảm thư mục tồn tại. Trong khi đó, lệnh “thêm một dòng vào cuối file” có thể không idempotent:

~~~bash
echo "worker_processes 4;" >> /etc/nginx/nginx.conf
~~~

Mỗi lần chạy lại có thể thêm một dòng trùng.

### 6.2. Convergence

**Convergence** (hội tụ) là khả năng hệ thống tiến đến trạng thái mong muốn qua một hoặc nhiều vòng điều chỉnh. Một controller có thể cần nhiều lần reconcile vì tài nguyên được tạo bất đồng bộ, dịch vụ chưa sẵn sàng hoặc phụ thuộc bên ngoài chưa hoàn tất.

Idempotence giúp retry an toàn, còn convergence nói về tiến trình toàn hệ thống tiến tới trạng thái đích. Một thao tác riêng lẻ có thể idempotent nhưng toàn bộ hệ thống vẫn không hội tụ nếu có hai controller liên tục ghi đè lẫn nhau hoặc một phụ thuộc luôn lỗi.

### 6.3. Script bootstrap cũng nên idempotent khi có thể

Dù được dự định chạy một lần, script bootstrap vẫn có thể bị gọi lại do retry hoặc phục hồi. Có thể viết theo hướng kiểm tra trước khi thay đổi:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v nginx >/dev/null 2>&1; then
  apt-get update
  apt-get install -y nginx
fi

install -d -o www-data -g www-data /srv/web

install -m 0644 /tmp/site.conf \
  /etc/nginx/sites-available/site.conf

systemctl enable nginx
systemctl reload-or-restart nginx
~~~

Ví dụ này giảm một số tác động lặp, nhưng chưa tự bảo đảm an toàn trong mọi tình huống. Nếu file cấu hình thay đổi, cần xác định khi nào reload; nếu package manager bị khóa hoặc cài đặt dở dang, cần chính sách retry; nếu script bị dừng giữa chừng, bước tiếp theo phải kiểm tra trạng thái thực tế trước khi tiếp tục.

Idempotence cần được thiết kế theo ngữ nghĩa của từng thao tác, không chỉ bằng cách kiểm tra một file marker.

## 7. So sánh vòng đời: bootstrap và quản lý liên tục

| Câu hỏi | Script khởi tạo một lần | Desired-state controller / IaC |
|---|---|---|
| Khi nào chạy? | Thường lúc tạo mới hoặc mốc bootstrap | Khi được gọi plan/apply hoặc khi controller nhận sự kiện/chu kỳ |
| Mục đích | Chuẩn bị môi trường ban đầu | Duy trì tài nguyên theo mô tả |
| Sau khi hoàn tất | Thường kết thúc | Có thể tiếp tục theo dõi hoặc được gọi lại ở lần thay đổi sau |
| Drift | Không tự phát hiện nếu không có bước kiểm tra riêng | Có thể phát hiện qua đối chiếu |
| Retry | Phải được thiết kế trong script hoặc hệ thống gọi | Engine/controller thường có cơ chế retry, nhưng vẫn cần xử lý lỗi |
| Thay đổi phiên bản | Cần thêm logic nâng cấp hoặc chạy script mới | Sửa desired state và áp dụng thay đổi |
| Xóa tài nguyên | Cần lệnh cleanup riêng | Có thể suy ra từ việc tài nguyên bị loại khỏi cấu hình, theo chính sách công cụ |
| Trạng thái | Có thể dựa vào log, marker hoặc metadata bên ngoài | Có thể có state/registry và thông tin vòng đời tài nguyên |

Script không nhất thiết chỉ dùng khi khởi tạo. Có thể có script định kỳ, script nâng cấp hoặc script kiểm tra. Bảng so sánh tập trung vào script bootstrap một lần và hệ thống khai báo duy trì trạng thái.

## 8. Quan hệ phụ thuộc và thứ tự thực hiện

Một ứng dụng có thể phụ thuộc vào mạng, ổ đĩa, tài khoản, database và secret. Trong script, người viết thường sắp xếp lệnh theo thứ tự:

~~~bash
create_network
create_database
create_service_account
deploy_application
~~~

Nếu thứ tự sai, ứng dụng có thể được triển khai trước khi database sẵn sàng.

Trong mô hình khai báo, các quan hệ phụ thuộc được biểu diễn thành đồ thị. Engine sắp xếp tài nguyên theo thứ tự phù hợp:

~~~text
Network
   |
   +------> Database
   |           |
   |           v
   +------> Application
               |
               v
             Service
~~~

Đồ thị phụ thuộc giúp engine biết tài nguyên nào cần tồn tại trước. Các tài nguyên độc lập có thể được xử lý song song nếu công cụ và provider cho phép.

Tuy nhiên, phụ thuộc tài nguyên không đồng nghĩa với sẵn sàng nghiệp vụ. Database resource được tạo không có nghĩa database đã nhận kết nối; process đang chạy không có nghĩa ứng dụng đã sẵn sàng nhận request. Cần health check, readiness probe hoặc bước kiểm tra có ý nghĩa phù hợp.

Không nên tạo phụ thuộc giả chỉ để ép thứ tự nếu quan hệ đó không thực sự tồn tại. Phụ thuộc quá mức làm giảm khả năng chạy song song và có thể che giấu vấn đề readiness.

## 9. Ví dụ: khai báo máy ảo và bootstrap ứng dụng

Trong thực tế, có thể dùng công cụ khai báo để tạo hạ tầng, sau đó dùng cloud-init hoặc script bootstrap để cài phần mềm ban đầu.

Ví dụ giả lập cấu hình hạ tầng:

~~~hcl
resource "example_instance" "web" {
  count         = 2
  image         = "linux-image-v3"
  instance_type = "small"

  network_id = example_network.app.id
}
~~~

Phần khai báo xác định cần hai instance theo image và loại máy đã chọn, gắn vào mạng ứng dụng. Ví dụ giả định tài nguyên example_network.app được khai báo ở một phần cấu hình khác. Công cụ IaC chịu trách nhiệm quản lý vòng đời của các instance theo cấu hình và state của nó.

Một script bootstrap được truyền cho máy mới:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

apt-get update
apt-get install -y openjdk-21-jre
install -d /opt/web
install -m 0644 /tmp/web-service.jar /opt/web/service.jar
systemctl enable web-service
systemctl start web-service
~~~

Script chuẩn bị runtime và cài ứng dụng trên từng máy mới. Khi đổi image, thay đổi số instance hoặc thay đổi loại máy, cấu hình hạ tầng thể hiện mong muốn mới. Khi đổi cách cài ứng dụng trên máy mới, script bootstrap cần được cập nhật hoặc chuyển sang công cụ quản lý cấu hình phù hợp.

Ví dụ giả định image hoặc một bước bootstrap khác đã cài unit file web-service.service để systemd biết cách chạy ứng dụng. Script chỉ cài runtime và artifact rồi bật dịch vụ. Nếu unit file chưa tồn tại, systemctl enable/start sẽ thất bại; cần tạo và cài unit file trước các lệnh này.

Ví dụ này cũng cho thấy giới hạn: nếu script chỉ chạy lúc tạo instance, việc cập nhật service.jar trên các máy hiện hữu có thể cần pipeline triển khai riêng. Thay đổi desired state của instance không tự động đồng nghĩa với chạy lại toàn bộ script bootstrap, trừ khi cơ chế tích hợp được thiết kế như vậy.

## 10. Khai báo hạ tầng không loại bỏ script

Một hệ thống khai báo vẫn có thể gọi script hoặc provisioner để thực hiện tác vụ mà provider không hỗ trợ trực tiếp. Tuy nhiên, nếu dùng script cho mọi thay đổi, mô hình có thể trở thành một chuỗi lệnh mệnh lệnh được bọc trong công cụ khai báo.

Khi đó, engine khó biết:

- Script đã thực hiện đến bước nào.
- Tác động nào đã xảy ra bên ngoài state.
- Có thể retry an toàn hay không.
- Cách đảo ngược thay đổi.
- Cách phát hiện drift do người khác tạo ra.

Vì vậy, nên ưu tiên resource/provider native cho các tài nguyên có vòng đời dài như mạng, máy ảo, firewall, database instance, quyền truy cập và storage. Script phù hợp hơn cho bước bootstrap hoặc tác vụ tùy biến có phạm vi rõ, có kiểm tra và có thể quan sát.

Đây là nguyên tắc thiết kế, không phải lệnh cấm tuyệt đối. Một số nền tảng cần script cho bước cài agent, đăng ký node hoặc chuẩn bị dữ liệu mà API khai báo không bao phủ.

## 11. State và nguồn sự thật

Các công cụ IaC thường lưu state để ánh xạ cấu hình logic với tài nguyên thật trong provider. State có thể chứa:

- Định danh tài nguyên từ provider.
- Thuộc tính đã quan sát hoặc giá trị được quản lý.
- Quan hệ giữa các tài nguyên.
- Metadata phục vụ việc lập kế hoạch thay đổi.

State không nhất thiết là toàn bộ sự thật hiện tại. Tài nguyên có thể thay đổi ngoài công cụ, dữ liệu provider có thể cập nhật chậm hoặc một số thuộc tính không được đọc lại đầy đủ. Công cụ cần refresh hoặc query provider để phát hiện khác biệt.

Với controller kiểu Kubernetes, API server lưu desired objects và controller quan sát trạng thái của các resource liên quan. Controller thường dùng metadata, status và quan sát từ các API khác để quyết định hành động tiếp theo.

Một tài nguyên nên có chủ sở hữu rõ ràng. Nếu Terraform, một controller và một script thủ công cùng quản lý một thuộc tính, chúng có thể liên tục ghi đè lẫn nhau. Hãy xác định:

- Hệ thống nào là nguồn khai báo chuẩn?
- Thành phần nào có quyền sửa thuộc tính?
- Thay đổi thủ công có được chấp nhận không?
- Làm thế nào đưa thay đổi hợp lệ trở lại cấu hình chuẩn?

## 12. Retry, lỗi giữa chừng và tính an toàn

Không có hệ thống triển khai nào bảo đảm mọi bước đều thành công ngay lần đầu. API có thể timeout, máy chủ chưa sẵn sàng, package repository tạm thời không truy cập được hoặc credential hết hạn.

Với script mệnh lệnh, cần xem xét:

- Lệnh nào có thể chạy lại an toàn?
- Nếu script dừng sau bước thứ ba, lần chạy tiếp theo bắt đầu từ đâu?
- Có cần lưu checkpoint không?
- Có bước nào không thể đảo ngược không?
- Làm sao biết trạng thái sau lỗi?

Với công cụ khai báo, engine thường giữ thông tin về tài nguyên và có thể lập kế hoạch lại. Nhưng không nên mặc định mọi thao tác đều tự động rollback. Một số thay đổi đã được provider thực hiện có thể không đảo ngược được; lần apply tiếp theo phải đọc lại actual state và tính kế hoạch mới.

Các biện pháp giúp an toàn hơn:

1. Dùng thao tác idempotent khi có thể.
2. Chia triển khai thành đơn vị nhỏ và có trạng thái quan sát được.
3. Đặt timeout, retry có giới hạn và backoff cho lỗi tạm thời.
4. Phân biệt lỗi tạm thời với lỗi cấu hình hoặc lỗi nghiệp vụ.
5. Xác minh trạng thái sau khi thao tác thay đổi.
6. Lưu log có correlation ID và thông tin tài nguyên.
7. Có quy trình phục hồi khi một phần triển khai đã thành công.

## 13. Xóa tài nguyên và vòng đời

Khai báo hạ tầng thường quản lý cả tạo, cập nhật và xóa tài nguyên. Nếu một tài nguyên không còn trong mô tả mong muốn, công cụ có thể đề xuất xóa nó nếu tài nguyên đó thuộc phạm vi quản lý và chính sách cho phép.

Đây là điểm cần cẩn trọng với tài nguyên có dữ liệu:

- Database có thể chứa dữ liệu không thể tái tạo.
- Storage volume có thể cần giữ lại sau khi xóa máy.
- IP hoặc DNS có thể đang được hệ thống khác sử dụng.
- Secret có thể cần được xoay vòng thay vì xóa ngay.

Các công cụ thường có chính sách bảo vệ, lifecycle rule hoặc tùy chọn retain/destroy. Người vận hành cần đọc kế hoạch trước khi áp dụng các thay đổi phá hủy.

Script bootstrap thường không quản lý toàn bộ vòng đời của tài nguyên cloud. Nếu cần dọn dẹp, phải có script hoặc quy trình teardown riêng. Việc xóa máy cũng không nhất thiết tự xóa database, volume hay DNS đã được tạo từ trước.

## 14. Bí mật và thông tin nhạy cảm

Desired-state file thường được lưu trong Git, vì vậy không nên ghi trực tiếp mật khẩu, private key, token hoặc credential vào file cấu hình.

Nên tham chiếu secret từ hệ thống quản lý bí mật hoặc dùng cơ chế secret reference của nền tảng. Đồng thời:

- Giới hạn quyền đọc state vì state có thể chứa giá trị nhạy cảm.
- Không in secret ra log khi script lỗi.
- Tránh truyền secret qua command-line nếu process list có thể hiển thị.
- Xoay vòng credential theo quy trình.
- Tách quyền triển khai hạ tầng khỏi quyền đọc dữ liệu ứng dụng khi có thể.

Script bootstrap cần nhận secret qua kênh được bảo vệ, ghi vào vị trí có quyền truy cập hạn chế và tránh để lại bản sao tạm không cần thiết.

## 15. Khi nào nên dùng cách nào?

| Nhu cầu | Cách tiếp cận thường phù hợp | Lý do |
|---|---|---|
| Tạo mạng, subnet, firewall, máy ảo | Khai báo hạ tầng | Có vòng đời dài, cần review và phát hiện drift |
| Duy trì số bản sao dịch vụ | Desired-state controller | Có thể tự điều chỉnh khi actual state lệch |
| Cài agent lần đầu trên máy mới | Bootstrap script hoặc image chuẩn | Là bước chuẩn bị ở mốc khởi tạo |
| Tạo cấu trúc thư mục ban đầu | Script idempotent hoặc config management | Tác vụ cụ thể trên hệ điều hành |
| Cập nhật phiên bản ứng dụng | Pipeline triển khai hoặc controller | Cần quản lý rollout, health và rollback |
| Chạy migration dữ liệu | Migration tool có version | Cần thứ tự, lịch sử và kiểm soát một lần theo phiên bản |
| Xoay vòng secret | Secret manager và quy trình triển khai | Cần quản lý vòng đời và quyền truy cập |
| Sửa drift firewall | Desired-state reconciliation | Cần đối chiếu cấu hình chuẩn với trạng thái hiện tại |

Một hệ thống trưởng thành thường kết hợp nhiều công cụ. IaC tạo tài nguyên, bootstrap chuẩn bị máy mới, pipeline triển khai phiên bản ứng dụng, controller duy trì số bản sao và công cụ migration quản lý thay đổi schema dữ liệu.

## 16. Migration dữ liệu là một trường hợp cần xử lý riêng

Migration cơ sở dữ liệu thường không giống việc bảo đảm một thuộc tính cấu hình đang có giá trị mong muốn. Một migration có thể thay đổi cấu trúc hoặc dữ liệu theo phiên bản:

- Tạo cột mới.
- Chuyển đổi dữ liệu cũ.
- Tạo chỉ mục.
- Đổi tên bảng.
- Xóa cột đã ngừng sử dụng.

Migration thường cần lịch sử phiên bản để biết bước nào đã được áp dụng. Chạy lại migration một cách mù quáng có thể gây lỗi hoặc làm thay đổi dữ liệu ngoài ý muốn.

Một công cụ migration có thể bảo đảm mỗi phiên bản được đánh dấu và áp dụng theo thứ tự. Đây là cách quản lý các chuyển đổi có tính lịch sử, khác với việc liên tục ép một thuộc tính hạ tầng về một giá trị hiện tại.

Không nên dùng một script bootstrap không có version tracking để quản lý các thay đổi schema lâu dài. Hãy dùng migration tool, transaction và chiến lược tương thích giữa phiên bản ứng dụng cũ/mới.

## 17. Kubernetes và Terraform minh họa hai kiểu vận hành khai báo

### 17.1. Kubernetes controller

Một manifest có thể khai báo số bản sao mong muốn:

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
          image: example/web:2.4
~~~

Manifest mô tả Deployment cần ba Pod chạy image đã chọn. Deployment controller quản lý ReplicaSet tương ứng với template; ReplicaSet controller duy trì số lượng Pod theo replicas. Nếu một Pod bị xóa, ReplicaSet controller có thể tạo Pod thay thế.

Controller không nhất thiết sửa Pod cũ tại chỗ. Nó có thể tạo Pod mới theo template rồi thay thế Pod cũ theo chiến lược rollout.

### 17.2. Terraform

Terraform dùng cấu hình khai báo để mô tả tài nguyên. Khi chạy plan, công cụ so sánh cấu hình, state và thông tin provider để đề xuất thay đổi. Khi chạy apply, nó thực hiện kế hoạch đã chọn.

Terraform không mặc định là controller chạy liên tục trên nền để tự sửa mọi drift. Người vận hành hoặc pipeline cần chạy lại quy trình plan/apply theo lịch hoặc khi có thay đổi. State backend và locking giúp phối hợp các lần chạy, đặc biệt khi nhiều người cùng làm việc.

Hai ví dụ đều khai báo trạng thái, nhưng mô hình điều khiển khác nhau: Kubernetes controllers liên tục reconcile theo vòng đời controller; Terraform thường thực hiện theo phiên plan/apply có chủ đích.

## 18. Thiết kế một ranh giới rõ giữa hạ tầng và bootstrap

Để tránh nhiều hệ thống cùng quản lý một trạng thái, có thể phân chia trách nhiệm:

~~~text
Repository cấu hình
       |
       v
IaC / Infrastructure Controller
       |
       +--> Network, VM, Storage, Firewall
       |
       v
Bootstrap / Image Build
       |
       +--> Runtime, Agent, thư mục, cấu hình máy
       |
       v
Application Deployment
       |
       +--> Artifact, version, rollout
       |
       v
Runtime Controller / Monitoring
       |
       +--> Desired replicas, health, alert
~~~

Một cách phân chia hợp lý:

- IaC quản lý tài nguyên hạ tầng và các thuộc tính vòng đời dài.
- Image build hoặc bootstrap quản lý phần chuẩn bị hệ điều hành.
- Pipeline hoặc bộ triển khai ứng dụng quản lý artifact và phiên bản.
- Controller quản lý trạng thái runtime mà nó sở hữu.
- Migration tool quản lý lịch sử thay đổi schema.

Đây chỉ là một cách tổ chức. Ranh giới thật phụ thuộc nền tảng, nhưng mỗi thuộc tính cần có một nguồn quản lý chính để tránh xung đột.

## 19. Checklist trước khi chọn script hay desired state

Trước khi triển khai, hãy trả lời:

1. Đây là tài nguyên có vòng đời dài hay tác vụ chỉ xảy ra tại thời điểm khởi tạo?
2. Ai là nguồn sự thật cho trạng thái hiện tại?
3. Nếu có người sửa thủ công, hệ thống có cần phát hiện hoặc hoàn tác thay đổi đó không?
4. Thao tác có an toàn khi retry hoặc chạy lặp không?
5. Nếu tiến trình dừng giữa chừng, làm sao xác định bước đã hoàn thành?
6. Có phụ thuộc về thứ tự hay readiness giữa các tài nguyên không?
7. Thay đổi có thể gây mất dữ liệu hoặc downtime không?
8. Có cần review plan trước khi áp dụng không?
9. Secret và state được bảo vệ thế nào?
10. Ai chịu trách nhiệm xử lý drift và sự cố sau triển khai?

Nếu câu hỏi trọng tâm là “môi trường phải luôn có những tài nguyên nào và thuộc tính ra sao?”, mô hình desired-state thường phù hợp. Nếu câu hỏi là “khi tạo mới, cần thực hiện những bước chuẩn bị nào?”, bootstrap script có thể phù hợp. Nếu tác vụ cần chạy đúng một lần theo phiên bản, như migration dữ liệu, nên dùng cơ chế theo dõi lịch sử chuyên biệt.

## 20. Những hiểu lầm thường gặp

**Cho rằng khai báo hạ tầng không thực hiện hành động.** Engine vẫn gọi API hoặc thực hiện thao tác; người dùng chỉ không phải tự mô tả toàn bộ thứ tự lệnh.

**Cho rằng mọi công cụ khai báo đều tự sửa drift liên tục.** Một số công cụ chỉ đối chiếu và thay đổi khi được gọi plan/apply; controller khác mới reconcile liên tục.

**Cho rằng script khởi tạo chỉ chạy đúng một lần.** Nó có thể bị retry, chạy lại khi máy khởi động hoặc được gọi thủ công. Cần thiết kế guard và idempotence phù hợp.

**Cho rằng idempotent đồng nghĩa với hội tụ.** Idempotence nói về việc lặp một thao tác; convergence nói về khả năng toàn hệ thống tiến đến trạng thái đích.

**Cho rằng bootstrap script thay thế được quản lý cấu hình lâu dài.** Script kết thúc sau khi chạy thường không theo dõi và sửa drift về sau.

**Cho rằng bỏ tài nguyên khỏi file khai báo luôn an toàn.** Công cụ có thể đề xuất destroy; cần kiểm tra dữ liệu, phụ thuộc và lifecycle policy.

**Cho rằng thứ tự tạo tài nguyên bảo đảm dịch vụ sẵn sàng.** Tạo xong database không đồng nghĩa database đã sẵn sàng nhận kết nối; cần kiểm tra readiness.

**Cho rằng script được gọi từ IaC làm cho mọi tác động của nó được quản lý trong state.** Công cụ có thể không biết đầy đủ những thay đổi bên ngoài provider mà script thực hiện.

## 21. Kết luận

Khai báo hạ tầng mô tả tài nguyên và trạng thái mong muốn để engine đối chiếu với trạng thái thực tế, lập kế hoạch và thực hiện các thay đổi cần thiết. Một controller có thể tiếp tục reconcile để sửa drift; một công cụ IaC theo phiên plan/apply có thể yêu cầu chạy lại khi cần. Script bootstrap mô tả các bước chuẩn bị tại một mốc vòng đời và thường kết thúc sau khi hoàn thành.

Script vẫn hữu ích cho cài đặt ban đầu, tác vụ tùy biến và các bước không được provider bao phủ. Tuy nhiên, cần tính đến retry, trạng thái dở dang, tác dụng phụ và khả năng chạy lặp. Idempotence giúp thao tác an toàn hơn; convergence giúp hệ thống tiến đến trạng thái mong muốn. Khi phân chia rõ quyền sở hữu giữa IaC, bootstrap, pipeline ứng dụng, controller và migration tool, hệ thống dễ review, phục hồi và vận hành hơn.
