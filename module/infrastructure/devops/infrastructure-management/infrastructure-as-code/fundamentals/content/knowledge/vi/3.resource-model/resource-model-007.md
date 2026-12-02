# Phân biệt thuộc tính có thể cập nhật với thuộc tính buộc tạo lại tài nguyên

Khi thay đổi mã Infrastructure as Code (IaC), một thuộc tính của tài nguyên có thể được cập nhật trực tiếp trên đối tượng đang tồn tại, hoặc thay đổi đó có thể buộc công cụ xóa tài nguyên cũ và tạo một tài nguyên mới. Hai hành vi này ảnh hưởng rất khác nhau đến thời gian triển khai, định danh tài nguyên, dữ liệu, các thành phần phụ thuộc và khả năng phục hồi.

Hiểu được thuộc tính nào có thể cập nhật và thuộc tính nào yêu cầu thay thế là kỹ năng quan trọng khi đọc kế hoạch thay đổi. Một dòng cấu hình chỉ sửa một giá trị vẫn có thể dẫn đến việc thay thế toàn bộ máy chủ, ổ đĩa hoặc tài nguyên mạng. Vì vậy, người vận hành cần hiểu hành vi của loại resource và provider đang sử dụng trước khi áp dụng thay đổi.

## 1. Thuộc tính tài nguyên và vòng đời của resource

Một resource trong IaC là đại diện có tên logic cho một đối tượng hạ tầng trên nền tảng đích. Resource có thể là máy ảo, mạng, subnet, ổ đĩa, database, bucket lưu trữ, quy tắc tường lửa hoặc bản ghi DNS.

Một resource thường có nhiều thuộc tính, chẳng hạn:

- **Thuộc tính định danh:** tên, ID, hoặc các giá trị dùng để xác định đối tượng.
- **Thuộc tính cấu hình:** kích thước máy, image, vùng triển khai, cổng mạng, nhãn, chính sách sao lưu.
- **Thuộc tính quan hệ:** subnet, network, security group, volume hoặc resource mà nó tham chiếu.
- **Thuộc tính do nền tảng sinh ra:** ID thực tế, địa chỉ IP được cấp, thời điểm tạo hoặc trạng thái vận hành.
- **Thuộc tính nhạy cảm:** mật khẩu, token hoặc dữ liệu xác thực được truyền cho resource.

Các thuộc tính không có cùng cách xử lý. Có thuộc tính nền tảng cho phép thay đổi khi tài nguyên đang tồn tại. Có thuộc tính chỉ được xác định lúc tạo. Có thuộc tính chỉ do nền tảng trả về và không thể đặt trực tiếp. Một thuộc tính chứa secret cũng không mặc nhiên là thuộc tính bất biến; độ nhạy cảm và khả năng cập nhật là hai đặc tính khác nhau.

Khi công cụ IaC tính toán kế hoạch, nó cần xác định thay đổi nào có thể được thực hiện bằng API cập nhật, thay đổi nào cần tạo lại đối tượng và thuộc tính nào chỉ được đọc từ nền tảng.

## 2. Ba nhóm thuộc tính cần phân biệt

### Thuộc tính có thể cập nhật tại chỗ

Đây là thuộc tính mà nền tảng và provider cho phép thay đổi trên resource đang tồn tại. Định danh của đối tượng thường được giữ nguyên, dù thao tác có thể gây khởi động lại, gián đoạn ngắn hoặc tác động đến hiệu năng.

Ví dụ thường gặp:

- Thay đổi nhãn hoặc tag dùng để phân loại và tính chi phí.
- Cập nhật mô tả hoặc metadata.
- Thay đổi một số quy tắc truy cập mà nền tảng hỗ trợ cập nhật trực tiếp.
- Điều chỉnh một tham số vận hành hoặc giới hạn tài nguyên có thể thay đổi khi chạy.

"Update tại chỗ" không có nghĩa là thay đổi hoàn toàn không gây gián đoạn. Một nền tảng có thể cho phép đổi kích thước máy nhưng yêu cầu dừng rồi khởi động lại máy. Một thay đổi chính sách mạng có thể được cập nhật ngay nhưng làm mất kết nối hiện tại. Người đọc plan cần xem cả hành động của công cụ lẫn tác động vận hành của API.

### Thuộc tính yêu cầu thay thế resource

Đây là thuộc tính mà API nền tảng hoặc cách triển khai của provider không cho phép sửa trên đối tượng hiện có. Khi giá trị mong muốn thay đổi, công cụ phải tạo resource mới mang giá trị mới và loại bỏ resource cũ theo trình tự được xác định.

Các ví dụ có thể gặp tùy loại resource và nền tảng:

- Image khởi tạo của một máy ảo nếu provider không hỗ trợ đổi image trên máy đã tạo.
- Vùng hoặc vị trí triển khai được cố định lúc tạo.
- Chế độ mã hóa hoặc một lựa chọn bảo mật chỉ được đặt khi khởi tạo.
- Quan hệ mạng hoặc thuộc tính định danh mà API không cho phép chuyển đổi sau khi tạo.
- Một trường cấu hình được provider đánh dấu rõ là cần thay thế.

Khi resource bị thay thế, ID trên nền tảng thường thay đổi. Địa chỉ logic trong mã IaC có thể vẫn giữ nguyên, nhưng công cụ phải cập nhật state để địa chỉ đó trỏ tới đối tượng mới.

### Thuộc tính chỉ đọc hoặc do nền tảng tính toán

Một số thuộc tính được nền tảng trả về sau khi tạo resource, ví dụ ID, địa chỉ IP động, thời điểm tạo hoặc trạng thái. Người viết không thể tùy ý gán giá trị cho chúng như một thuộc tính cấu hình thông thường.

Các thuộc tính này thường được dùng làm đầu vào cho resource khác. Ví dụ, địa chỉ IP của máy chủ có thể được tham chiếu trong bản ghi DNS hoặc trong cấu hình của một hệ thống giám sát. Nếu resource bị thay thế, giá trị đầu ra có thể đổi và các thành phần phụ thuộc cần nhận giá trị mới.

Thuộc tính chỉ đọc không đồng nghĩa với thuộc tính yêu cầu thay thế. Nó mô tả nguồn gốc và quyền điều khiển giá trị, trong khi hành vi thay thế mô tả cách xử lý khi cấu hình mong muốn thay đổi.

| Nhóm thuộc tính | Ai quyết định giá trị? | Hành vi khi thay đổi |
|---|---|---|
| Có thể cập nhật | Người vận hành khai báo; API/provider hỗ trợ cập nhật | Cập nhật resource hiện có |
| Yêu cầu thay thế | Người vận hành khai báo; API/provider yêu cầu tạo mới | Tạo resource mới và thu hồi resource cũ |
| Chỉ đọc / computed | Nền tảng đích trả về | Công cụ quan sát giá trị; thường không cho đặt trực tiếp |

## 3. Vì sao một thuộc tính lại buộc tạo lại tài nguyên?

Có một số nguyên nhân kỹ thuật phổ biến.

**Giới hạn của API nền tảng.** Dịch vụ đích chỉ cho phép truyền một thuộc tính khi tạo đối tượng. Sau khi resource tồn tại, API không cung cấp thao tác đổi thuộc tính đó.

**Ràng buộc định danh.** Một thuộc tính có thể tham gia vào danh tính hoặc vị trí của resource. Thay đổi nó về bản chất có nghĩa là yêu cầu một đối tượng khác.

**Ràng buộc kiến trúc.** Resource có thể gắn với một vùng, mạng, loại thiết bị hoặc chế độ lưu trữ mà nền tảng không thể chuyển đổi an toàn tại chỗ.

**Giới hạn của provider.** Provider có thể chọn thay thế resource vì API cập nhật không đủ tin cậy, không được hỗ trợ hoặc không thể bảo đảm kết quả nhất quán. Vì vậy, hành vi cần thay thế có thể phụ thuộc phiên bản provider, ngay cả khi nền tảng có một khả năng cập nhật tương tự ở một giao diện khác.

**Bảo đảm tính nhất quán.** Một số thuộc tính gắn với quá trình khởi tạo. Tạo resource mới từ cấu hình đầy đủ có thể là cách duy nhất để đảm bảo đối tượng có trạng thái ban đầu đúng như mong muốn.

Không nên suy luận hành vi chỉ từ tên thuộc tính. Cùng một thuộc tính như kích thước máy, subnet hoặc chế độ mã hóa có thể có hành vi khác nhau giữa các loại resource, nhà cung cấp cloud và phiên bản provider. Hành vi thực tế phải được xác nhận bằng tài liệu resource, phiên bản provider đang khóa và plan do công cụ tạo ra.

## 4. Update tại chỗ và replace trong kế hoạch thay đổi

Plan cho biết công cụ dự kiến thực hiện thao tác gì. Khi đọc plan, hãy phân biệt ít nhất ba hành động:

- **Create:** tạo một resource mới.
- **Update in-place:** cập nhật thuộc tính của resource đang tồn tại.
- **Replace:** tạo resource thay thế và thu hồi resource cũ; thứ tự tạo/xóa phụ thuộc chiến lược và giới hạn nền tảng.

Trong Terraform, đầu ra plan thường dùng các ký hiệu:

| Ký hiệu | Ý nghĩa |
|---|---|
| + | Tạo resource |
| ~ | Cập nhật tại chỗ |
| - | Xóa resource |
| -/+ | Xóa trước rồi tạo lại |
| +/- | Tạo mới trước rồi xóa resource cũ |

Ký hiệu có thể xuất hiện ở cấp resource và thuộc tính. Khi thấy -/+ hoặc +/-, cần đọc phần giải thích thuộc tính nào buộc thay thế. Không nên chỉ nhìn dấu tổng quát của resource vì một thay đổi nhỏ có thể làm cả đối tượng bị tạo lại.

Ví dụ plan minh họa:

~~~text
# compute_instance.web will be updated in-place
~ resource "compute_instance" "web" {
    ~ labels = {
        "team" = "platform"
      }
  }

# compute_instance.worker must be replaced
-/+ resource "compute_instance" "worker" {
    ~ image_id = "image-v1" -> "image-v2" # forces replacement
  }
~~~

Đây là đầu ra giả lập để minh họa ý nghĩa. Cách hiển thị cụ thể phụ thuộc công cụ và provider. Trong ví dụ, cập nhật labels giữ nguyên máy chủ, còn đổi image_id buộc tạo máy chủ mới.

Một plan có thể chứa nhiều loại hành động cùng lúc. Chẳng hạn một thay đổi có thể cập nhật tag của mạng, thay thế máy chủ, tạo thêm rule và cập nhật DNS do địa chỉ máy chủ đổi. Cần xem toàn bộ đồ thị thay đổi và các resource phụ thuộc, không chỉ resource mà người viết vừa sửa.

## 5. Hệ quả khi resource bị thay thế

Thay thế resource có thể ảnh hưởng tới toàn bộ hệ thống xung quanh nó.

### Định danh và địa chỉ thay đổi

Resource mới thường có ID khác. Địa chỉ IP động, hostname mặc định hoặc endpoint do nền tảng cấp cũng có thể thay đổi. Thành phần khác tham chiếu trực tiếp giá trị cũ cần được cập nhật.

Nếu ứng dụng cần endpoint ổn định, hãy đặt một lớp định tuyến hoặc tên ổn định ở phía trước, ví dụ load balancer, DNS alias hoặc service discovery. Khi thay máy chủ, nhóm cập nhật đích phía sau lớp ổn định thay vì yêu cầu mọi client biết địa chỉ máy mới.

### Tác động tới dependency

Một resource có thể là đầu vào của nhiều resource khác. Ví dụ, máy chủ ứng dụng được tham chiếu bởi nhóm cân bằng tải, bản ghi DNS, rule giám sát và cấu hình quyền truy cập.

Khi máy chủ bị thay thế, công cụ cần cập nhật những tham chiếu này theo đồ thị phụ thuộc. Nếu một thành phần lưu ID cũ ở ngoài phạm vi IaC, nhóm phải cập nhật thủ công hoặc thiết kế lại tích hợp để lấy giá trị từ output ổn định.

### Dữ liệu và lưu trữ

Nếu resource chứa dữ liệu cục bộ, xóa resource có thể làm mất dữ liệu. Cần xác định rõ volume có vòng đời độc lập hay bị xóa cùng máy chủ, snapshot được giữ trong bao lâu và ai chịu trách nhiệm phục hồi.

Không được giả định rằng việc thay thế máy chủ sẽ tự động giữ lại ổ đĩa. Hành vi phụ thuộc cấu hình resource, API và chính sách xóa của nền tảng.

### Chi phí và quota

Chiến lược tạo mới trước khi xóa cũ có thể tạm thời nhân đôi tài nguyên. Điều này cần quota đủ lớn và có thể phát sinh chi phí. Một số tài nguyên có tên duy nhất hoặc địa chỉ cố định không thể tồn tại song song, khiến chiến lược này không khả thi.

### Gián đoạn dịch vụ

Thay thế không đồng nghĩa với zero downtime. Nếu phải xóa cũ trước khi tạo mới, dịch vụ có thể gián đoạn. Nếu tạo mới trước, vẫn cần kiểm tra sức khỏe, chuyển lưu lượng, xử lý kết nối cũ và xác minh tính tương thích.

## 6. Tạo mới trước hay xóa cũ trước?

Khi một resource buộc phải thay thế, công cụ hoặc nền tảng có thể thực hiện theo hai trình tự chính.

### Destroy then create

Trình tự:

1. Ngừng hoặc xóa resource cũ.
2. Tạo resource mới với cấu hình mong muốn.
3. Cập nhật các tham chiếu và xác minh kết quả.

Cách này phù hợp khi nền tảng không cho phép hai resource cùng tồn tại, tên resource phải duy nhất hoặc quota không đủ để giữ cả hai. Nhược điểm là có thể gây gián đoạn trong khoảng thời gian resource mới chưa sẵn sàng.

### Create before destroy

Trình tự:

1. Tạo resource mới trong khi resource cũ vẫn tồn tại.
2. Kiểm tra resource mới và các dependency.
3. Chuyển lưu lượng hoặc quan hệ sử dụng sang resource mới.
4. Xóa resource cũ sau khi xác nhận không còn phụ thuộc.

Cách này có thể giảm gián đoạn và giữ khả năng quay lui trong giai đoạn chuyển đổi. Tuy nhiên, nó chỉ khả thi khi nền tảng cho phép hai đối tượng cùng tồn tại, có đủ quota, tên hoặc địa chỉ không xung đột và dữ liệu được xử lý đúng cách.

Trong Terraform, có thể yêu cầu hành vi tạo mới trước khi xóa cũ bằng lifecycle meta-argument:

~~~hcl
resource "compute_instance" "web" {
  name     = "web-app"
  image_id = var.image_id

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Ví dụ này minh họa cú pháp Terraform; resource và provider cụ thể phải hỗ trợ các điều kiện cần thiết. create_before_destroy không tự động chuyển dữ liệu, kiểm tra ứng dụng, chuyển lưu lượng hoặc bảo đảm không downtime. Nếu nền tảng không cho phép hai resource có cùng tên, thao tác tạo mới có thể thất bại. Khi đó cần thiết kế tên theo phiên bản hoặc dùng một lớp định tuyến ổn định.

## 7. Bảo vệ resource quan trọng khỏi thao tác xóa

Một số resource có dữ liệu hoặc giá trị vận hành cao, ví dụ database production, bucket chứa dữ liệu khách hàng hoặc volume lưu trữ quan trọng. Nhóm có thể dùng cơ chế bảo vệ để ngăn một plan vô tình xóa chúng.

Trong Terraform, prevent_destroy có thể chặn một kế hoạch yêu cầu hủy resource khi lifecycle rule này vẫn còn được áp dụng:

~~~hcl
resource "managed_database" "primary" {
  name = "orders-production"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Cơ chế bảo vệ giúp phát hiện thao tác phá hủy ngoài dự kiến. Nó không thay thế backup, quyền hạn phù hợp, review plan hoặc quy trình phục hồi. Nó cũng có thể khiến một thay đổi hợp lệ nhưng cần thay thế bị chặn; nhóm phải xử lý theo quy trình thay đổi có kiểm soát và hiểu rõ hậu quả trước khi điều chỉnh guard.

Cần phân biệt các cơ chế sau:

- **Backup/snapshot:** giúp khôi phục dữ liệu hoặc trạng thái đã lưu.
- **Deletion protection / prevent_destroy:** ngăn hoặc chặn một số thao tác xóa.
- **Retention policy:** quy định tài nguyên hoặc bản sao lưu được giữ trong bao lâu.
- **Access control:** giới hạn ai có thể sửa hoặc xóa resource.

Mỗi cơ chế giải quyết một loại rủi ro khác nhau. Có deletion protection mà không có backup vẫn có thể gặp sự cố dữ liệu; có backup nhưng quyền xóa quá rộng vẫn có thể dẫn đến mất resource trước khi kịp phục hồi.

## 8. Quy trình đánh giá một thay đổi có thể buộc thay thế

Trước khi apply, hãy thực hiện một quy trình có thể lặp lại:

1. **Xác định resource và provider.** Ghi rõ loại resource, phiên bản provider và môi trường đang thay đổi.
2. **Tìm thuộc tính thay đổi.** Đối chiếu tài liệu resource để biết thuộc tính có hỗ trợ update hay yêu cầu replacement.
3. **Tạo plan mới nhất.** Tính toán lại sau khi mã và đầu vào đã ổn định.
4. **Đọc hành động ở cấp resource.** Xác định resource nào update, create, delete hoặc replace; đọc lý do thay thế ở từng thuộc tính.
5. **Đánh giá dependency.** Tìm resource nào tham chiếu ID, IP, endpoint hoặc output của resource bị thay thế.
6. **Kiểm tra dữ liệu.** Xác định volume, snapshot, database và dữ liệu cục bộ có thể bị ảnh hưởng; xác minh backup có thể phục hồi.
7. **Chọn trình tự thay thế.** Quyết định create-before-destroy hay destroy-before-create dựa trên giới hạn tên, quota, địa chỉ và mức sẵn sàng.
8. **Thử ở môi trường phù hợp.** Kiểm tra quy trình và thời gian gián đoạn trong môi trường thử nghiệm hoặc staging.
9. **Rà soát và phê duyệt.** Người có trách nhiệm xem xét phạm vi tác động và kế hoạch phục hồi.
10. **Apply và xác minh.** Kiểm tra resource mới, output, dependency, log, metrics và state sau khi thực hiện.

Nếu plan bất ngờ chuyển từ update sang replace sau khi nâng cấp provider, cần tìm hiểu thay đổi schema hoặc hành vi provider trước khi áp dụng. Không nên chấp nhận thay thế chỉ vì plan vẫn chạy được về mặt kỹ thuật.

## 9. Ví dụ: thay đổi cấu hình máy chủ ứng dụng

Giả sử nhóm quản lý một máy chủ web bằng IaC. Provider giả định trong ví dụ cho phép cập nhật labels tại chỗ nhưng yêu cầu thay thế khi image_id thay đổi.

Cấu hình minh họa:

~~~hcl
resource "compute_instance" "web" {
  name     = "web-production"
  image_id = "image-v1"
  size     = "small"

  labels = {
    team        = "platform"
    environment = "production"
  }
}
~~~

### Trường hợp A: đổi nhãn

Nhóm cập nhật:

~~~hcl
labels = {
  team        = "platform"
  environment = "production"
  cost_center = "CC-042"
}
~~~

Provider hỗ trợ cập nhật labels trên resource đang tồn tại. Plan cho biết một thuộc tính được cập nhật tại chỗ. ID máy chủ không đổi, các dependency thường không cần tạo lại, nhưng nhóm vẫn nên xác minh thay đổi đã xuất hiện trên nền tảng.

### Trường hợp B: đổi image

Nhóm cập nhật:

~~~hcl
image_id = "image-v2"
~~~

Theo giả định của ví dụ, provider đánh dấu image_id là thuộc tính yêu cầu thay thế. Plan cho biết máy chủ sẽ được tạo lại. Nhóm phải kiểm tra:

- Máy chủ mới có thể khởi động từ image-v2 và truy cập được các dịch vụ cần thiết không?
- Máy chủ có lưu dữ liệu cục bộ không?
- Địa chỉ IP hoặc ID máy chủ có được hệ thống khác tham chiếu trực tiếp không?
- Bộ cân bằng tải có thể nhận máy mới trước khi bỏ máy cũ không?
- Có đủ quota để giữ hai máy trong thời gian chuyển đổi không?
- Có thể quay lại image-v1 nếu health check thất bại không?

Nếu máy chủ stateless, dữ liệu được lưu ở database và endpoint được cung cấp qua load balancer, quá trình thay thế thường dễ kiểm soát hơn. Nếu máy chủ chứa dữ liệu hoặc được tham chiếu trực tiếp bằng địa chỉ cố định, nhóm cần một kế hoạch chuyển đổi chi tiết hơn.

### Trường hợp C: đổi kích thước máy

Việc đổi size có thể được cập nhật trực tiếp, yêu cầu dừng/khởi động lại hoặc buộc thay thế, tùy nền tảng và provider. Không thể kết luận chỉ từ tên thuộc tính. Cần kiểm tra tài liệu và plan của đúng resource đang dùng.

Ví dụ này cho thấy cùng một resource có thể có nhiều thuộc tính với hành vi vòng đời khác nhau.

## 10. Những sai lầm thường gặp

**Cho rằng mọi thay đổi nhỏ đều là update tại chỗ.** Một thuộc tính chỉ chiếm một dòng trong mã vẫn có thể là thuộc tính khởi tạo và buộc thay thế cả resource.

**Chỉ nhìn vào giá trị trước và sau.** Cần đọc hành động của resource trong plan và lý do provider yêu cầu replacement.

**Cho rằng replacement luôn an toàn vì mã IaC sẽ tạo lại resource.** Công cụ có thể tạo lại máy chủ nhưng không thể tự suy ra cách di chuyển dữ liệu nghiệp vụ, cập nhật hệ thống ngoài phạm vi hoặc duy trì endpoint.

**Bật create-before-destroy mà không kiểm tra giới hạn.** Tên duy nhất, địa chỉ IP, quota, attachment và dependency có thể khiến tạo mới trước bị lỗi.

**Nhầm ID logic với ID trên nền tảng.** Địa chỉ resource trong mã có thể giữ nguyên sau replacement, trong khi ID thật của đối tượng đã thay đổi. State phải phản ánh mối liên hệ mới.

**Xem prevent_destroy là cơ chế backup.** Cơ chế này chỉ giúp chặn một số thao tác hủy; nó không bảo vệ dữ liệu trước mọi sự cố.

**Bỏ qua thay đổi hành vi sau khi nâng cấp provider.** Phiên bản provider mới có thể thay đổi cách phân loại thuộc tính hoặc cách thực hiện update. Cần rà soát plan sau nâng cấp.

## 11. Câu hỏi tự kiểm tra

Khi xem một plan IaC, hãy thử trả lời:

- Thuộc tính nào trong thay đổi được cập nhật tại chỗ?
- Thuộc tính nào buộc tạo lại resource và vì sao?
- Có thuộc tính nào chỉ đọc hoặc do nền tảng tính toán không?
- ID, IP, endpoint hoặc output nào có thể đổi sau replacement?
- Những resource nào phụ thuộc vào resource đang bị thay thế?
- Có dữ liệu bền vững nào bị ảnh hưởng bởi thao tác xóa không?
- Nền tảng có cho phép tạo resource mới trước khi xóa resource cũ không?
- Có đủ quota và tên/địa chỉ để hai resource cùng tồn tại không?
- Cần backup, snapshot, health check hoặc chuyển lưu lượng ở bước nào?
- Provider vừa nâng cấp có làm thay đổi hành vi plan không?
- Sau apply, cần xác minh state và các dependency nào?

Khi có thể giải thích rõ hành vi của từng thuộc tính, người học sẽ đọc plan chính xác hơn và dự đoán được tác động của thay đổi. Đây là nền tảng để tổ chức IaC an toàn: biết khi nào có thể cập nhật resource hiện có, khi nào phải tạo mới, dữ liệu nào cần bảo vệ và các thành phần phụ thuộc cần được chuyển đổi ra sao.

