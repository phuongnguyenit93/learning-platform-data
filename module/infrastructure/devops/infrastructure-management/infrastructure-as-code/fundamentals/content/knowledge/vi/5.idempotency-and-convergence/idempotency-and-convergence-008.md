# Thay đổi ngoài hệ thống IaC ảnh hưởng đến khả năng hội tụ

Infrastructure as Code (IaC) mô tả trạng thái hạ tầng mong muốn và cung cấp quy trình để đưa môi trường thực tế về trạng thái đó. Khả năng hội tụ phụ thuộc vào việc công cụ có thể quan sát trạng thái thực tế, nhận biết thay đổi và áp dụng hành động phù hợp. Khi một người vận hành, script khác, controller hoặc nền tảng cloud thay đổi tài nguyên bên ngoài quy trình IaC, trạng thái thực tế có thể lệch khỏi mã nguồn. Hiện tượng này thường được gọi là **configuration drift**.

Thay đổi ngoài IaC không phải lúc nào cũng là lỗi. Có thay đổi là thao tác khẩn cấp cần được đưa trở lại mã nguồn; có thay đổi là hành vi runtime do autoscaler hoặc controller chịu trách nhiệm; cũng có thay đổi là cấu hình sai cần được khôi phục. Để hệ thống tiếp tục hội tụ ổn định, nhóm cần xác định nguồn gốc thay đổi, chủ sở hữu của thuộc tính và cách xử lý phù hợp.

## 1. Ba trạng thái cần phân biệt

Khi theo dõi một tài nguyên IaC, cần phân biệt ba trạng thái:

- **Desired state:** trạng thái được mô tả trong mã và biến đầu vào đã được phê duyệt.
- **Recorded state:** trạng thái công cụ IaC ghi nhận trong state hoặc cơ sở dữ liệu quản lý tương ứng.
- **Actual state:** trạng thái hiện đang tồn tại trên nền tảng hoặc hệ thống đích.

Trong điều kiện bình thường, công cụ dùng recorded state và dữ liệu đọc từ hệ thống đích để tính toán thay đổi từ actual state về desired state. Với Terraform, state ánh xạ địa chỉ tài nguyên trong cấu hình tới đối tượng thực và lưu các thuộc tính cần thiết cho lần lập kế hoạch tiếp theo.

Khi một tác nhân bên ngoài thay đổi tài nguyên, actual state có thể thay đổi ngay trong khi mã và recorded state chưa thay đổi. Ví dụ, một kỹ sư thêm quy tắc cho phép SSH trực tiếp trên cloud console. Mã IaC vẫn chỉ cho phép HTTPS, state vẫn ghi nhận cấu hình trước đó, còn security group thực tế đã có thêm quy tắc SSH.

~~~mermaid
flowchart TD
    A["Mã IaC: desired state"] --> D["Đối chiếu trạng thái"]
    B["State: recorded state"] --> D
    C["Nền tảng: actual state"] --> D
    E["Người vận hành hoặc hệ thống khác thay đổi tài nguyên"] --> C
    D --> F["Phát hiện drift"]
    F --> G["Xác định chủ sở hữu và ý định thay đổi"]
    G --> H["Khôi phục, cập nhật mã hoặc bàn giao quyền quản lý"]
~~~

Một điểm quan trọng là state có thể chưa phản ánh thay đổi bên ngoài. Khi công cụ refresh dữ liệu từ provider, recorded state được cập nhật theo thông tin đọc được từ nền tảng. Sau đó, kế hoạch thông thường mới so sánh trạng thái đã refresh với cấu hình mong muốn để đề xuất hành động hội tụ.

## 2. Thay đổi ngoài IaC đến từ đâu?

Có nhiều tác nhân có thể làm thay đổi tài nguyên mà không đi qua mã IaC:

| Nguồn thay đổi | Ví dụ | Tác động có thể gặp |
|---|---|---|
| Thao tác thủ công | Sửa security group, đổi kích thước máy ảo trên console | Actual state khác mã và state |
| Script hoặc lệnh CLI độc lập | Script thêm route, sửa tag hoặc tạo tài nguyên | Thay đổi không được ghi nhận trong quy trình IaC |
| Một công cụ tự động hóa khác | Ansible, pipeline riêng hoặc công cụ cấu hình khác sửa thuộc tính cloud | Nhiều công cụ có thể cùng sở hữu một thuộc tính |
| Controller runtime | Kubernetes controller, autoscaler, operator | Thay đổi động là hành vi được thiết kế, nhưng có thể xung đột với khai báo tĩnh |
| Dịch vụ nền tảng | Dịch vụ cloud cập nhật thuộc tính mặc định hoặc thay đổi do bảo trì | Một số khác biệt không do người dùng chủ động |
| Quy trình khẩn cấp | Kỹ sư cô lập máy, thu hồi quyền hoặc chặn lưu lượng khi có sự cố | Cần xử lý nhanh, sau đó ghi nhận và hợp thức hóa thay đổi |
| Tạo tài nguyên ngoài IaC | Một nhóm tạo bucket hoặc database trực tiếp | Tài nguyên chưa có trong state và chưa có chủ sở hữu IaC |

Không phải tất cả các thay đổi này đều được phát hiện theo cùng một cách. Khả năng phát hiện phụ thuộc vào việc provider có đọc được thuộc tính đó hay không, API có trả về trạng thái nhất quán hay không và công cụ có quản lý thuộc tính đó hay không.

## 3. Drift ảnh hưởng đến khả năng hội tụ như thế nào?

Giả sử mã IaC yêu cầu security group chỉ mở cổng HTTPS từ một dải mạng được phê duyệt. Một kỹ sư thao tác thủ công để mở thêm SSH từ một địa chỉ IP. Khi đó:

1. Desired state vẫn chứa quy tắc HTTPS đã khai báo.
2. Actual state có thêm quy tắc SSH.
3. Recorded state có thể vẫn ghi nhận dữ liệu trước lần thay đổi.
4. Khi Terraform refresh và lập kế hoạch, provider có thể phát hiện khác biệt.
5. Plan có thể đề xuất xóa quy tắc ngoài mã để đưa tài nguyên về trạng thái mong muốn.

Nếu người vận hành tiếp tục sửa trực tiếp trên console sau mỗi lần apply, công cụ IaC và người vận hành sẽ liên tục ghi đè thay đổi của nhau. Hệ thống không đạt được trạng thái ổn định vì hai bên đang theo đuổi hai mục tiêu khác nhau.

Drift có thể gây ra nhiều hậu quả:

- **Sai lệch bảo mật:** cổng mạng, quyền IAM hoặc chính sách mã hóa thay đổi ngoài review.
- **Khó tái tạo:** môi trường mới được dựng từ mã không có những thay đổi thủ công đã tồn tại ở môi trường cũ.
- **Kế hoạch thay đổi khó dự đoán:** plan có thể đề xuất cập nhật, thay thế hoặc xóa tài nguyên mà người viết mã không chủ ý.
- **Mất ổn định do ghi đè:** công cụ khác nhau liên tục sửa cùng một thuộc tính.
- **Mất khả năng truy nguyên:** diff trong repository không phản ánh đầy đủ lịch sử thay đổi thực tế.
- **Rủi ro dữ liệu và gián đoạn:** một thao tác hội tụ có thể thay thế tài nguyên hoặc khôi phục thuộc tính ảnh hưởng đến dịch vụ đang chạy.

Vì vậy, phát hiện drift là bước đầu. Cần xác định thay đổi có chủ đích hay không trước khi chọn hành động sửa chữa.

## 4. Phân loại thay đổi trước khi xử lý

Trước khi chạy apply, hãy phân loại thay đổi ngoài IaC theo ý định và quyền sở hữu.

### Thay đổi vô tình hoặc không được phép

Ví dụ: một người mở cổng quản trị cho toàn bộ Internet, thay đổi nhãn bắt buộc hoặc vô tình tắt mã hóa.

Cách xử lý thường là:

- Xác minh nguồn gốc và phạm vi ảnh hưởng.
- Kiểm tra log audit và yêu cầu thay đổi liên quan.
- Đánh giá xem có rủi ro bảo mật hoặc dữ liệu hay không.
- Tạo plan để xem công cụ sẽ khôi phục thuộc tính nào.
- Áp dụng sau khi người chịu trách nhiệm xác nhận tác động.

Không nên chỉ nhìn thấy drift rồi lập tức apply trên production. Một thay đổi ngoài luồng có thể đang là biện pháp giảm thiểu sự cố; cần hiểu lý do trước khi hoàn nguyên.

### Thay đổi có chủ đích và cần duy trì

Ví dụ: trong sự cố, nhóm vận hành tăng giới hạn kết nối hoặc bổ sung dải IP của đối tác để khôi phục dịch vụ. Sau khi sự cố được xử lý, nếu cấu hình mới cần tiếp tục tồn tại, hãy cập nhật mã nguồn, kiểm tra chính sách và review thay đổi như một pull request bình thường.

Sau khi mã được cập nhật, plan sẽ thể hiện trạng thái mong muốn mới. Nhóm có thể apply để đồng bộ state và nền tảng theo quy trình chuẩn.

### Thay đổi runtime do controller sở hữu

Ví dụ: autoscaler điều chỉnh số lượng instance theo tải, Kubernetes controller tạo Pod thay thế hoặc operator cập nhật một trường trạng thái.

Đây có thể là hành vi đúng thiết kế. Cần xác định rõ phần nào do IaC quản lý và phần nào do controller điều chỉnh. Mã IaC nên quản lý chính sách, giới hạn hoặc cấu hình nền tảng; controller quản lý giá trị runtime thuộc trách nhiệm của nó.

Nếu IaC liên tục ép giá trị runtime về một con số tĩnh, hai bộ điều khiển có thể tạo ra vòng lặp thay đổi và làm mất hiệu quả autoscaling.

### Tài nguyên được tạo ngoài IaC

Nếu một tài nguyên cần được đưa vào quản lý lâu dài, nhóm cần xác định cấu hình tương ứng và nhập tài nguyên vào state bằng quy trình import phù hợp. Chỉ import sau khi xác minh đúng tài khoản, môi trường, định danh và state đích. Không để hai state độc lập cùng quản lý một đối tượng.

## 5. Phát hiện drift bằng cách nào?

Phát hiện drift nên là hoạt động định kỳ và có thể thực hiện sau các sự kiện quan trọng. Các phương pháp phổ biến gồm:

**Lập kế hoạch IaC định kỳ.** Với Terraform, một lệnh plan thông thường refresh thông tin từ provider rồi tính toán thay đổi dự kiến. Plan có thể cho thấy thuộc tính nào đã thay đổi ngoài cấu hình. Trong quy trình phát hiện drift, nên tạo plan và lưu kết quả để review; không tự động apply nếu chưa phân loại thay đổi.

**Kiểm tra chỉ làm mới state.** Terraform hỗ trợ chế độ refresh-only để xem những thay đổi từ nền tảng sẽ cập nhật vào state như thế nào. Ví dụ:

~~~bash
terraform plan -refresh-only
~~~

Lệnh này tạo kế hoạch cập nhật state theo dữ liệu đọc được từ hệ thống từ xa, không đề xuất thay đổi hạ tầng để khớp cấu hình. Nếu nhóm quyết định chấp nhận thông tin mới vào state, có thể dùng:

~~~bash
terraform apply -refresh-only
~~~

Chế độ này cập nhật state và output theo trạng thái đọc được từ nền tảng; nó không sửa cấu hình IaC và cũng không khôi phục tài nguyên về desired state. Sau đó, chạy plan thông thường để xem phần cấu hình nào vẫn cần được hội tụ. Không dùng refresh-only như một cách che giấu drift hoặc thay thế bước cập nhật mã khi thay đổi mới là có chủ đích.

**Đối chiếu audit log.** Log như CloudTrail hoặc nhật ký audit của nền tảng có thể cho biết ai đã gọi API, thời điểm và loại thao tác. Đây là nguồn quan trọng để phân biệt thay đổi thủ công, automation và hoạt động của dịch vụ nền tảng.

**Dùng công cụ quản lý cấu hình cloud.** Các dịch vụ như AWS Config hoặc giải pháp tương đương có thể ghi nhận lịch sử cấu hình, đánh giá quy tắc và phát hiện tài nguyên không tuân thủ. Chúng bổ sung góc nhìn kiểm soát liên tục cho plan IaC.

**Kiểm tra sau sự kiện.** Sau khi xử lý sự cố, chạy lệnh thủ công hoặc thay đổi từ pipeline khác, cần có bước đối chiếu để xác nhận thay đổi đã được phản ánh vào nguồn quản lý có thẩm quyền.

Cần lưu ý rằng plan chỉ phát hiện được những thuộc tính mà provider có thể đọc và công cụ quản lý. Một API có độ trễ nhất quán hoặc một trường không được provider biểu diễn có thể khiến drift chưa xuất hiện ngay trong kết quả.

## 6. Các chiến lược đưa hệ thống trở lại trạng thái ổn định

Không có một cách xử lý duy nhất cho mọi loại drift. Chọn chiến lược theo ý định thay đổi và chủ sở hữu của thuộc tính.

| Chiến lược | Khi nên dùng | Việc cần làm |
|---|---|---|
| Khôi phục theo mã hiện tại | Thay đổi ngoài luồng là không được phép hoặc không còn cần thiết | Review plan rồi apply để đưa tài nguyên về desired state |
| Cập nhật mã để chấp nhận thay đổi | Thay đổi có chủ đích và cần duy trì | Sửa cấu hình, review, plan và apply |
| Chuyển quyền sở hữu thuộc tính | Một controller hoặc hệ thống khác được thiết kế để điều khiển thuộc tính đó | Điều chỉnh ranh giới quản lý, cấu hình ignore phù hợp và ghi rõ chủ sở hữu |
| Import tài nguyên | Tài nguyên hiện hữu cần được đưa vào IaC | Viết resource tương ứng, import đúng định danh và xác minh plan |
| Thay thế tài nguyên | Tài nguyên không thể sửa an toàn hoặc không còn đáp ứng yêu cầu | Đánh giá dữ liệu, phụ thuộc, downtime và phương án chuyển đổi |
| Giữ nguyên và điều tra | Chưa rõ nguyên nhân hoặc tác động | Dừng apply, thu thập log và xác nhận với chủ sở hữu |

### Khôi phục theo cấu hình mong muốn

Nếu thay đổi là sai lệch không được phép, cấu hình IaC hiện tại vẫn là nguồn có thẩm quyền. Người vận hành xem plan để xác nhận hành động sửa chữa. Nếu plan đề xuất cập nhật thuộc tính tại chỗ, nhóm có thể áp dụng theo quy trình. Nếu plan đề xuất thay thế hoặc xóa tài nguyên, cần đánh giá phụ thuộc, backup và ảnh hưởng dịch vụ trước khi quyết định.

### Cập nhật mã để chấp nhận thay đổi

Nếu thay đổi bên ngoài là hợp lệ, hãy đưa nó vào mã nguồn. Ví dụ, nhóm thêm dải IP mới cho đối tác bằng thao tác khẩn cấp. Sau khi xác nhận yêu cầu và thời hạn, cập nhật biến hoặc khai báo tương ứng, bổ sung kiểm tra chính sách và review. Việc cập nhật mã giúp môi trường mới có thể được tạo lại với cùng cấu hình.

### Bàn giao một thuộc tính cho controller

Terraform có thể dùng lifecycle meta-argument ignore_changes để bỏ qua thay đổi của một số thuộc tính do hệ thống khác quản lý. Ví dụ minh họa với nhóm Auto Scaling:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = "application-asg"
  min_size            = var.min_size
  max_size            = var.max_size
  desired_capacity    = var.initial_desired_capacity
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    # Autoscaling controller owns runtime desired capacity.
    ignore_changes = [desired_capacity]
  }
}
~~~

Trong ví dụ này, Terraform vẫn quản lý nhóm Auto Scaling và các thuộc tính khác, còn bộ điều khiển autoscaling được phép thay đổi desired capacity trong thời gian chạy. Cần hiểu rõ tác dụng của ignore_changes: Terraform bỏ qua khác biệt của thuộc tính được chỉ định trong quá trình lập kế hoạch cập nhật. Giá trị cấu hình ban đầu vẫn có tác dụng khi tạo tài nguyên, nhưng thay đổi sau đó của giá trị này sẽ không được dùng để điều chỉnh tài nguyên như bình thường.

Chỉ bỏ qua đúng thuộc tính do hệ thống khác sở hữu. Nếu dùng ignore_changes quá rộng, drift quan trọng có thể bị che khuất và cấu hình không còn phản ánh trạng thái mà nhóm thực sự muốn kiểm soát. Ghi lại lý do, chủ sở hữu và cách giám sát riêng cho thuộc tính được bỏ qua.

### Import tài nguyên đã tồn tại

Khi tài nguyên được tạo trực tiếp trên cloud và cần đưa vào Terraform, khai báo resource phù hợp rồi dùng import block hoặc lệnh import theo quy trình của phiên bản Terraform đang dùng. Ví dụ:

~~~hcl
import {
  to = aws_s3_bucket.logs
  id = "company-application-logs"
}

resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs"
}
~~~

Import liên kết đối tượng đang tồn tại với địa chỉ resource trong state. Nó không tự động tạo ra một cấu hình đầy đủ cho mọi thuộc tính và không có nghĩa tài nguyên đã khớp desired state. Sau khi import, cần chạy plan, hoàn thiện cấu hình và xử lý mọi khác biệt trước khi apply. Không import cùng một đối tượng vào nhiều state độc lập.

## 7. Tránh xung đột giữa nhiều bộ điều khiển

Một nguyên nhân phổ biến khiến hệ thống không hội tụ là có nhiều công cụ cùng ghi vào một thuộc tính.

Ví dụ, Terraform khai báo một nhóm máy chủ với desired capacity cố định là ba. Autoscaler quan sát tải và tăng lên năm. Lần apply tiếp theo của Terraform lại đưa số lượng về ba. Autoscaler tiếp tục tăng lên năm. Hai hệ thống lặp lại việc thay đổi và tạo ra dao động.

Có thể giải quyết bằng cách xác định ranh giới:

- Terraform quản lý min size, max size, mạng và cấu hình nền tảng của nhóm máy.
- Autoscaler quản lý desired capacity runtime trong phạm vi giới hạn.
- Dashboard và cảnh báo theo dõi số lượng thực tế, tải và lý do mở rộng.
- Thay đổi giới hạn min/max vẫn đi qua pull request và quy trình IaC.

Một ví dụ khác xuất hiện trong Kubernetes. Horizontal Pod Autoscaler điều chỉnh số replica của Deployment. Nếu một hệ thống GitOps liên tục áp dụng lại giá trị replicas tĩnh từ manifest, hai controller có thể tranh quyền sở hữu trường này. Nhóm cần cấu hình cơ chế bỏ qua khác biệt cho trường replicas trong công cụ GitOps hoặc để HPA sở hữu số lượng replica, đồng thời giữ các thuộc tính khác trong manifest.

Nguyên tắc quan trọng là **mỗi thuộc tính cần một nguồn quản lý có thẩm quyền**. Một tài nguyên có thể có nhiều công cụ tham gia, nhưng mỗi trường hoặc phần vòng đời phải có ranh giới rõ ràng.

## 8. Quy trình xử lý drift an toàn

Một quy trình xử lý thay đổi ngoài IaC có thể gồm các bước:

1. **Phát hiện:** plan định kỳ, cảnh báo cấu hình hoặc phản ánh từ người vận hành cho biết tài nguyên khác với cấu hình.
2. **Thu thập bằng chứng:** xác định tài nguyên, thuộc tính, thời điểm, người hoặc hệ thống đã thay đổi; lấy audit log và yêu cầu thay đổi liên quan.
3. **Phân loại:** xác định thay đổi là vô tình, khẩn cấp, hợp lệ cần duy trì, hành vi runtime hay tài nguyên chưa được quản lý.
4. **Xác định chủ sở hữu:** kiểm tra thuộc tính do IaC, controller, công cụ cấu hình hay quy trình khác quản lý.
5. **Đánh giá tác động:** xem plan, phụ thuộc, quyền truy cập, dữ liệu, khả năng thay thế và thời gian gián đoạn.
6. **Chọn phương án:** khôi phục theo mã, cập nhật mã, chuyển quyền sở hữu, import hoặc điều tra thêm.
7. **Review và phê duyệt:** yêu cầu người có thẩm quyền xác nhận với thay đổi production hoặc thao tác có rủi ro cao.
8. **Thực hiện:** chạy quy trình đúng chủ sở hữu, dùng state backend và locking phù hợp.
9. **Xác minh hội tụ:** chạy plan hoặc kiểm tra tương ứng, xác nhận tài nguyên đạt trạng thái mong muốn và dịch vụ vẫn hoạt động.
10. **Ghi nhận:** lưu nguyên nhân, cách xử lý, commit, người phê duyệt và kết quả để tránh lặp lại.

~~~mermaid
flowchart TD
    A["Phát hiện thay đổi ngoài IaC"] --> B["Thu thập audit log và trạng thái"]
    B --> C{"Thay đổi có chủ đích?"}
    C -->|Không| D["Review kế hoạch khôi phục"]
    D --> E["Phê duyệt nếu cần"]
    E --> F["Apply cấu hình có thẩm quyền"]
    C -->|Có| G{"Ai sở hữu thuộc tính?"}
    G -->|IaC| H["Cập nhật mã và review"]
    H --> I["Plan và apply"]
    G -->|Controller khác| J["Xác định ranh giới quản lý"]
    J --> K["Cập nhật policy hoặc ignore có kiểm soát"]
    G -->|Chưa có owner| L["Import hoặc giao owner"]
    F --> M["Xác minh trạng thái và dịch vụ"]
    I --> M
    K --> M
    L --> M
    M --> N["Lưu dấu và theo dõi drift"]
~~~

Quy trình có thể được tự động hóa phần phát hiện và phân loại sơ bộ. Những thay đổi có thể gây mất dữ liệu, mở rộng quyền hoặc thay thế tài nguyên production cần cơ chế phê duyệt phù hợp. Nếu chưa rõ ý định của thay đổi, giữ trạng thái điều tra và không áp dụng hành động có thể làm mất bằng chứng hoặc gây gián đoạn.

## 9. Tích hợp phát hiện drift vào CI/CD

Phát hiện drift không nên chỉ phụ thuộc vào một người chạy plan thủ công. Pipeline hoặc lịch kiểm tra định kỳ có thể thực hiện các bước:

- Lấy đúng phiên bản mã đã được phê duyệt và đúng workspace/environment.
- Khởi tạo provider và backend theo cấu hình chuẩn.
- Chạy plan với refresh để đọc trạng thái nền tảng.
- Lưu kết quả và phân biệt thay đổi dự kiến từ mã với thay đổi ngoài luồng.
- Gửi cảnh báo hoặc tạo yêu cầu review khi phát hiện drift.
- Chỉ apply sau khi xác định chủ sở hữu và có phê duyệt cần thiết.

Một pipeline phát hiện drift nên có quyền đọc đủ để truy vấn tài nguyên nhưng không nhất thiết có quyền ghi hoặc xóa. Tách quyền phát hiện khỏi quyền khắc phục giúp tránh việc một lịch kiểm tra tự động vô tình thay đổi production.

Với nhiều môi trường, chạy kiểm tra theo từng state và từng phạm vi tài nguyên. Không dùng chung state chỉ để giảm số pipeline; cần giữ ranh giới môi trường, locking và quyền truy cập rõ ràng. Bảo vệ plan artifact và log vì chúng có thể chứa giá trị nhạy cảm.

## 10. Những lỗi thường gặp

**Apply ngay khi thấy drift.** Một thay đổi thủ công có thể đang giảm thiểu sự cố. Hãy tìm nguyên nhân, đánh giá tác động và xác định chủ sở hữu trước khi khôi phục.

**Cập nhật state rồi cho rằng drift đã được sửa.** Refresh-only chỉ cập nhật state theo dữ liệu đọc từ nền tảng. Nó không sửa mã và không đưa tài nguyên về desired state. Sau khi chấp nhận state mới, vẫn cần plan thông thường để xác định khác biệt còn lại.

**Bỏ qua quá nhiều thuộc tính.** ignore_changes rộng có thể che mất thay đổi bảo mật hoặc cấu hình quan trọng. Chỉ dùng cho thuộc tính có chủ sở hữu bên ngoài đã xác định và có cơ chế giám sát riêng.

**Để nhiều công cụ quản lý cùng một trường.** Terraform, script và controller có thể liên tục ghi đè lẫn nhau. Hãy phân công một nguồn có thẩm quyền cho mỗi thuộc tính.

**Không ghi lại thay đổi khẩn cấp vào mã.** Nếu thay đổi được thực hiện ngoài IaC tiếp tục tồn tại nhưng repository không cập nhật, môi trường mới sẽ không tái tạo được cấu hình đó và lần apply sau có thể hoàn nguyên nó.

**Import tài nguyên mà chưa hiểu state.** Import sai workspace hoặc để hai state cùng quản lý một đối tượng có thể gây thay đổi ngoài dự kiến. Xác minh định danh, phạm vi và plan sau import.

**Không xét đến độ trễ của nền tảng.** API có thể chưa phản ánh ngay thay đổi vừa thực hiện. Kiểm tra quá sớm có thể tạo cảnh báo giả hoặc kế hoạch sai. Dùng retry có giới hạn và xác minh lại trạng thái sau khoảng thời gian phù hợp.

**Không có audit log và bằng chứng.** Không biết ai đã thay đổi, thay đổi khi nào và vì sao khiến việc phân loại drift khó khăn. Bật nhật ký audit, giữ thời gian và liên kết thay đổi với yêu cầu hoặc incident.

## 11. Ghi nhớ

Thay đổi ngoài hệ thống IaC làm actual state khác với desired state và có thể khiến state của công cụ trở nên lỗi thời. Khả năng hội tụ phụ thuộc vào việc phát hiện được thay đổi, hiểu ý định và xác định đúng nguồn quản lý có thẩm quyền.

Khi drift xuất hiện, hãy phân biệt thay đổi sai cần khôi phục, thay đổi hợp lệ cần đưa vào mã, hành vi runtime do controller sở hữu và tài nguyên cần import. Dùng plan, audit log, công cụ kiểm tra cấu hình và quy trình phê duyệt để lựa chọn hành động. Bảo vệ state, giới hạn quyền và kiểm tra kết quả sau khi xử lý.

Khi mỗi thuộc tính có chủ sở hữu rõ ràng và mọi thay đổi dài hạn được phản ánh vào nguồn quản lý phù hợp, IaC có thể tiếp tục đưa môi trường về trạng thái ổn định mà không xung đột với các bộ điều khiển runtime.
