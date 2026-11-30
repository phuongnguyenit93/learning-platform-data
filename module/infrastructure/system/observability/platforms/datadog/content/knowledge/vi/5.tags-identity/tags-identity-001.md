# Tags dạng key:value và vai trò trong lọc, tổng hợp, phân quyền

Một metric CPU, một log lỗi hoặc một span chỉ trở nên hữu ích khi biết nó thuộc hệ thống nào, chạy ở đâu và ai chịu trách nhiệm. Tags bổ sung ngữ cảnh đó bằng những nhãn có thể dùng để tìm, phân nhóm và quản lý dữ liệu.

Trong Datadog, dạng `key:value` là một quy ước quan trọng để biểu diễn các chiều phân loại. Chẳng hạn, `env:prod` cho biết môi trường, `service:checkout-api` cho biết dịch vụ và `team:checkout` giúp nhận diện nhóm phụ trách theo quy ước của tổ chức.

Tags cũng có thể tham gia một số cơ chế quản lý phạm vi truy cập khi sản phẩm và cấu hình hỗ trợ. Tuy nhiên, một tag hoặc bộ lọc truy vấn tự nó không tạo ra quyền. Muốn dùng tag trong phân quyền, cần một cơ chế thực thi rõ, dữ liệu đáng tin cậy và phép kiểm tra quyền truy cập thực tế.

## 1. Hiểu cấu trúc key:value

Một tag gồm một khóa mô tả chiều thông tin và một giá trị mô tả nhóm cụ thể:

```text
env:prod
service:checkout-api
region:ap-southeast-1
team:checkout
version:release-42
```

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Key | `env` | Tên của chiều phân loại |
| Dấu phân cách | `:` | Tách khóa và giá trị trong dạng biểu diễn này |
| Value | `prod` | Giá trị của chiều phân loại |

Cặp `env:prod` khác `env:staging` ở giá trị, nhưng cùng thuộc một chiều. Cặp `team:checkout` và `service:checkout-api` mô tả hai chiều khác nhau dù có thể liên quan trong tổ chức.

Datadog còn có những nguồn metadata và kiểu thuộc tính khác. Không nên suy ra rằng mọi trường trong một JSON log hay mọi thuộc tính span tự động trở thành cùng một loại tag ở mọi sản phẩm.

### 1.1. Tag là một phần của hợp đồng dữ liệu

Cần định nghĩa không chỉ tên khóa mà cả ý nghĩa của nó:

```text
Key: env
Ý nghĩa: mục đích vận hành của workload
Giá trị cho phép: lab, dev, test, staging, prod
Nguồn cấp chuẩn: cấu hình triển khai workload
```

Nếu `env` khi thì mang nghĩa môi trường, khi thì mang nghĩa tên cluster, các truy vấn dùng nó sẽ khó tin cậy. Tương tự, `team` cần thống nhất là nhóm vận hành, nhóm phát triển hay chủ sở hữu chi phí.

### 1.2. Chọn quy ước dễ duy trì

Một quy ước đơn giản có thể dùng khóa viết thường, tên rõ nghĩa và giá trị ổn định:

```text
Đồng nhất:
env:prod
service:checkout-api
team:checkout

Dễ gây phân mảnh:
env:Production
environment:prod
env:prd
```

Quy tắc ký tự, độ dài và chuẩn hóa phụ thuộc loại dữ liệu cùng phương thức đưa tag vào Datadog. Dùng quy ước bảo thủ, tránh khoảng trắng hoặc ký hiệu không cần thiết, rồi kiểm chứng giá trị thực tế nhận được.

Không dựa vào việc một đường thu thập tự chuẩn hóa để giải quyết một bộ từ vựng không thống nhất. Hai chuỗi có cùng ý định vẫn có thể trở thành hai nhóm dữ liệu khác nhau.

## 2. Tags tạo các lát cắt để quan sát

Giả sử có một metric về số công việc đang chờ:

```text
metric: shop.queue.depth
value: 12
unit: job
tags:
  service:checkout-api
  env:prod
  region:ap-southeast-1
  queue:payment
```

Không có tag, chỉ biết “một hàng đợi có giá trị 12”. Có tag, có thể hỏi:

- Hàng đợi này thuộc service nào?
- Đây là production hay thử nghiệm?
- Region nào đang tích tụ công việc?
- Queue thanh toán có khác queue khác không?

Một tag tốt tạo ra một lát cắt có ý nghĩa vận hành. Nó phải đủ ổn định để so sánh qua thời gian và đủ chính xác để không gom nhầm các nguồn không cùng phạm vi.

### 2.1. Danh tính logic và tài nguyên vật lý

`service:checkout-api` nhận diện một ứng dụng logic. Host, pod hoặc container có thể được thay thế trong khi service vẫn giữ nguyên.

Các tag về region, cluster hoặc tài nguyên giúp tìm nhóm triển khai cụ thể. Kết hợp hai lớp này cho phép vừa nhìn sức khỏe của service, vừa điều tra một instance.

Không đưa định danh tài nguyên thay đổi liên tục vào tên service chỉ để phân biệt instance. Điều đó làm mất góc nhìn ổn định qua các lần triển khai.

### 2.2. Ba tag thường dùng để tương quan

Datadog sử dụng `service`, `env` và `version` trong cách gắn tag thống nhất để hỗ trợ liên hệ dữ liệu:

| Tag | Câu hỏi |
| --- | --- |
| `service` | Ứng dụng hoặc dịch vụ nào? |
| `env` | Môi trường vận hành nào? |
| `version` | Phiên bản triển khai nào? |

Chúng có giá trị khi được cấp đúng ở từng tuyến metrics, logs và traces. Một metric hạ tầng phục vụ nhiều service không nên bị gắn một version ứng dụng không có cơ sở chỉ để đủ bộ tag.

## 3. Vai trò thứ nhất: lọc đúng phạm vi

Lọc là chọn phần dữ liệu thỏa điều kiện. Ví dụ, chỉ xem production của checkout thay vì mọi môi trường và service.

### 3.1. Lọc metrics

Giả sử `shop.queue.depth` là gauge đã được phát với các tag trong ví dụ. Truy vấn minh họa:

```text
avg:shop.queue.depth{env:prod,service:checkout-api}
```

Truy vấn chọn các chuỗi khớp môi trường và service, rồi dùng phép tổng hợp được chỉ định. Phần lọc không nói rằng `avg` là phép phù hợp cho mọi hàng đợi; cần tiếp tục kiểm tra ý nghĩa nguồn dữ liệu.

Nếu không có kết quả, các khả năng gồm metric chưa tồn tại, tag không có trên metric đó, giá trị khác quy ước, dữ liệu ngoài thời gian đang xem hoặc nguồn đang thiếu.

### 3.2. Lọc logs

Với các tag hoặc trường chuẩn được nhận diện đúng, một tìm kiếm logs có thể bắt đầu bằng:

```text
service:checkout-api env:prod
```

Nếu `order_state` là thuộc tính JSON tùy chỉnh đã được phân tích, cú pháp truy vấn có thể dùng dạng thuộc tính:

```text
service:checkout-api env:prod @order_state:failed
```

Điều này cho thấy khác biệt giữa tag, trường chuẩn và thuộc tính tùy chỉnh. Một chuỗi xuất hiện trong message không tự biến thành một tag có thể dùng theo cùng cú pháp.

### 3.3. Lọc traces

Trong APM hoặc chức năng tìm traces, service, môi trường và version giúp chọn nhóm công việc cần điều tra. Các thuộc tính khác có thể hỗ trợ thu hẹp route, trạng thái hoặc tài nguyên theo cách dữ liệu được instrument và lưu giữ.

Kiểm tra chi tiết span để xác nhận giá trị. Tên trang đang mở hoặc tên dashboard không bảo đảm mọi dữ liệu bên trong đã được lọc như mong muốn.

### 3.4. Phạm vi rộng cần có chủ đích

Một truy vấn không có `env` có thể trộn dữ liệu production với kiểm thử. Điều đó có thể hợp lý khi muốn xem toàn hệ thống, nhưng dễ gây hiểu sai nếu mục tiêu là trải nghiệm người dùng thật.

Khi dùng điều kiện OR hoặc nhiều giá trị, đặt cấu trúc truy vấn rõ và xem lại kết quả. Cú pháp boolean cùng cách khớp có thể khác giữa sản phẩm; không sao chép một chuỗi truy vấn từ logs sang metrics rồi giả định nghĩa giữ nguyên.

### 3.5. Biến dashboard là tiện ích thao tác

Một biến môi trường hoặc service giúp người xem đổi phạm vi mà không sửa từng widget. Cần biết giá trị mặc định, lựa chọn “tất cả” và cách biến được áp dụng vào mỗi truy vấn.

Nếu một widget quên dùng biến, nó có thể vẫn hiển thị toàn bộ dữ liệu dù các widget khác đã đổi phạm vi. Kiểm chứng từng truy vấn quan trọng thay vì chỉ nhìn bộ chọn ở đầu trang.

## 4. Vai trò thứ hai: phân nhóm và tổng hợp

Lọc trả lời “lấy dữ liệu nào”. Phân nhóm trả lời “chia dữ liệu theo chiều nào”. Tổng hợp trả lời “gộp các giá trị bằng phép nào”. Ba việc này cần được đọc cùng nhau.

### 4.1. Phân nhóm theo region

Ví dụ:

```text
avg:shop.queue.depth{env:prod,service:checkout-api} by {region}
```

Thay vì một đường chung, truy vấn tạo các nhóm theo region khi dữ liệu có chiều đó. Nó giúp thấy một khu vực khác những khu vực còn lại.

Tương tự, có thể phân nhóm theo host, queue, version hoặc chiều phù hợp đã có trong dữ liệu. Chọn chiều theo giả thuyết cần kiểm tra, tránh mở hàng nghìn nhóm chi tiết mà chưa có câu hỏi cụ thể.

### 4.2. Chọn sum hay avg theo ý nghĩa nguồn

Giả sử có hai worker cùng đọc số công việc của một hàng đợi dùng chung. Mỗi worker gửi gauge bằng 12. Tổng hai chuỗi ra 24 sẽ đếm lặp cùng một backlog.

Nếu mỗi worker có một hàng đợi độc lập, một queue có 12 và queue khác có 8, tổng 20 có thể là đại lượng cần theo dõi. Trung bình 10 trả lời một câu hỏi khác: mức trung bình trên các nguồn.

Cú pháp không thể quyết định thay người thiết kế nguồn đo. Cần biết mỗi chuỗi đại diện cái gì và các chuỗi có chồng lấn không.

### 4.3. Tỷ lệ và percentile cần cách gộp phù hợp

Nếu hai nhóm có lưu lượng khác nhau, trung bình tỷ lệ lỗi không trọng số của chúng có thể làm sai tỷ lệ toàn hệ thống. Thông thường cần lấy tổng lỗi chia tổng request trong cùng khoảng và cùng phạm vi phù hợp.

Không lấy trung bình p95 của các instance để gọi đó là p95 tổng. Percentile cần được tính từ dữ liệu phân bố có khả năng tổng hợp phù hợp.

Tags giúp tạo nhóm, nhưng không làm mọi đại lượng trở nên cộng gộp được bằng các phép đơn giản.

### 4.4. Nhóm tag thiếu cũng là thông tin

Nếu một phần dữ liệu không có `region` hoặc `team`, kết quả phân nhóm có thể có hành vi khác theo sản phẩm và truy vấn. Cần kiểm tra dữ liệu thiếu thay vì chỉ nhìn các nhóm đã có tên.

Một báo cáo theo team chỉ bao phủ những dữ liệu có thể gán đúng team. Nó không chứng minh rằng các nguồn chưa có tag không tiêu thụ tài nguyên hoặc không phát sinh chi phí.

## 5. Vai trò thứ ba: hỗ trợ phân quyền khi có cơ chế thực thi

### 5.1. Tách ba câu hỏi về quyền

| Câu hỏi | Ví dụ |
| --- | --- |
| Ai là người truy cập? | Người dùng, nhóm hoặc danh tính tự động hóa |
| Được thực hiện hành động gì? | Xem dữ liệu, sửa monitor, quản lý tích hợp |
| Được tác động tới phạm vi nào? | Một đối tượng hoặc một tập dữ liệu theo cơ chế được hỗ trợ |

Tags có thể giúp diễn đạt phạm vi ở câu hỏi thứ ba, nhưng không thay thế danh tính hoặc quyền hành động.

Một tag `team:checkout` trên dữ liệu không tự cấp quyền cho mọi thành viên nhóm checkout. Một tag `env:prod` cũng không tự hạn chế ai được xem hoặc sửa cấu hình liên quan.

### 5.2. Bộ lọc hiển thị không phải hàng rào truy cập

Giả sử dashboard chỉ hiển thị:

```text
service:checkout-api env:prod
```

Người dùng có thể vẫn được phép truy vấn dữ liệu khác ở một giao diện khác nếu hệ thống quyền cho phép. Vì vậy, chia sẻ một dashboard đã lọc chưa chứng minh đã giới hạn dữ liệu được truy cập.

Tên thư mục, tên monitor hoặc nhãn môi trường cũng không tự tạo ra ràng buộc quyền. Cần kiểm tra cơ chế quyền thật sự áp dụng cho loại dữ liệu hoặc đối tượng đó.

### 5.3. Các cơ chế có phạm vi khác nhau

Datadog có những cơ chế quản lý quyền và hạn chế truy cập theo sản phẩm cùng tính năng tài khoản. Ví dụ, một cơ chế có thể kiểm soát hành động trên đối tượng, trong khi cơ chế khác hạn chế dữ liệu tìm kiếm theo điều kiện được hỗ trợ.

Không suy ra rằng một chính sách dùng được cho logs cũng có cùng hiệu lực với metrics, traces, dashboard và API. Trước khi dựa vào tag để phân quyền, cần xác định:

1. Loại dữ liệu hoặc đối tượng nào được bảo vệ.
2. Cơ chế quyền nào hỗ trợ phạm vi cần diễn đạt.
3. Chính sách có dùng truy vấn/tag theo cách mong muốn không.
4. Quyền từ các vai trò hoặc nhóm khác kết hợp thế nào.
5. Các đường truy cập qua giao diện, API hoặc liên kết có cùng giới hạn phù hợp không.
6. Dữ liệu thiếu hoặc sai tag được xử lý ra sao.

Kết quả phải được kiểm chứng bằng danh tính đại diện có quyền thực tế, không chỉ bằng tài khoản quản trị.

### 5.4. Ví dụ ý định chính sách

Ví dụ dưới đây là mô tả yêu cầu, không phải cấu hình Datadog có thể nạp trực tiếp:

```yaml
access_intent:
  principal_group: checkout-oncall
  action: read-supported-log-data
  intended_scope:
    service: checkout-api
    env: prod
  separate_change_permissions:
    - edit_monitors_requires_additional_permission
    - manage_integrations_requires_additional_permission
```

Để thực thi ý định này, người quản trị cần chọn đúng cơ chế được tài khoản và sản phẩm hỗ trợ. Nếu không có khả năng đáp ứng ranh giới yêu cầu trong một organization, phải xem xét cách tổ chức dữ liệu hoặc tài khoản phù hợp hơn.

Mẫu này cũng cho thấy quyền đọc dữ liệu và quyền thay đổi monitor là hai nhu cầu riêng. Người điều tra có thể cần đọc đầy đủ để xử lý sự cố nhưng không cần được sửa mọi cấu hình thu thập.

## 6. Tag dùng cho quyền phải đáng tin cậy

### 6.1. Xác định ai có thể cấp và sửa tag

Nếu phạm vi truy cập dựa vào `team` hoặc `env`, cần biết ai kiểm soát các giá trị đó. Một ứng dụng hoặc pipeline có thể gửi tag tùy ý; nếu không có kiểm soát phù hợp, dữ liệu có thể bị phân loại sai.

Nguồn cấp chuẩn có thể là cấu hình triển khai, hệ thống quản lý tài nguyên hoặc quy tắc xử lý được quản lý. Lựa chọn tùy kiến trúc, nhưng trách nhiệm phải rõ.

Không coi tên tag do nguồn tự khai là bằng chứng đủ về ranh giới tin cậy. Khi tag tham gia quyền hoặc báo cáo quan trọng, cần có cách phát hiện thiếu, xung đột và thay đổi bất thường.

### 6.2. Kiểm tra các trường hợp biên

Khi xác minh một chính sách có dùng tag, cần thử:

- Dữ liệu có tag đúng phạm vi.
- Dữ liệu ngoài phạm vi.
- Dữ liệu thiếu tag.
- Dữ liệu mang giá trị mâu thuẫn hoặc nhiều giá trị ngoài dự kiến.
- Danh tính có nhiều vai trò hoặc thuộc nhiều nhóm.
- Đường truy cập khác với giao diện đầu tiên đã thử.

Không giả định cách kết hợp quyền là AND hoặc OR theo trực giác. Cơ chế cụ thể cần được hiểu và kiểm tra theo cấu hình thực tế.

### 6.3. Cập nhật tag có thể thay đổi phạm vi vận hành

Đổi `team:checkout` thành `team:payments` có thể ảnh hưởng dashboard, định tuyến thông báo, báo cáo sử dụng và những chính sách dựa trên phạm vi đó. Không coi đây chỉ là sửa một nhãn hiển thị.

Khi đổi chuẩn tag, cần kiểm tra các đối tượng phụ thuộc, thời điểm áp dụng và cách đọc dữ liệu lịch sử. Một thay đổi tiếp nhận không nên được mặc định là tự viết lại toàn bộ dữ liệu cũ.

## 7. Cardinality: chi phí của việc tạo nhiều nhóm

Cardinality là số lượng giá trị phân biệt của một chiều. Với metrics, các tổ hợp tag và ngữ cảnh thực sự xuất hiện góp phần tạo ra các chuỗi thời gian.

Ví dụ có:

```text
3 môi trường
8 service
3 region
```

Nếu mọi tổ hợp đều xuất hiện, có thể có tối đa 72 tổ hợp của ba chiều này trước khi xét các chiều khác. Số thực tế phụ thuộc các tổ hợp phát sinh và cách nguồn dữ liệu được xử lý. Những chiều có quan hệ phụ thuộc không nên được nhân máy móc như thể mọi kết hợp đều tồn tại.

Thêm một tag có giá trị riêng cho từng request có thể tăng số tổ hợp rất mạnh. Nó cũng làm truy vấn phân nhóm khó đọc hơn.

### 7.1. Chọn vị trí phù hợp cho thông tin chi tiết

| Thông tin | Hướng sử dụng thường hợp lý |
| --- | --- |
| Môi trường, service, region | Chiều lọc/phân nhóm ổn định khi đúng với nguồn |
| Phiên bản triển khai | So sánh phát hành và tương quan khi có quan hệ rõ |
| Request ID hoặc trace ID | Định danh chi tiết trong logs/traces theo cơ chế hỗ trợ |
| Email, token hoặc dữ liệu cá nhân | Không đưa vào tag chỉ để tiện tìm; chỉ thu thập khi có mục đích và chính sách phù hợp |
| URL chứa mã riêng | Chuẩn hóa route khi mục tiêu là nhóm hành vi endpoint |

“Có thể gắn tag” không đồng nghĩa “nên gắn tag ở mọi loại tín hiệu”. Thiết kế cần cân bằng khả năng điều tra, độ ổn định truy vấn và lượng dữ liệu.

### 7.2. Đo cardinality bằng dữ liệu thực

Theo dõi khóa nào có nhiều giá trị mới, nguồn nào tạo tổ hợp không dự kiến và thay đổi triển khai nào làm tăng số chuỗi. Nếu một tag trước đây chỉ có vài giá trị bỗng tăng liên tục, kiểm tra liệu nó đã bị thay bằng định danh mỗi lần chạy.

Chi phí cụ thể phụ thuộc sản phẩm và cấu hình sử dụng. Không đồng nhất số tag, số datagram, số log và số metric được ghi nhận sử dụng; chúng là những đại lượng khác nhau.

## 8. Thiết kế một schema tag nhỏ

Một schema ban đầu có thể gồm:

| Key | Ý nghĩa | Nguồn cấp chuẩn | Lưu ý |
| --- | --- | --- | --- |
| `env` | Môi trường của workload | Cấu hình triển khai | Tập giá trị thống nhất |
| `service` | Danh tính ứng dụng | Cấu hình ứng dụng/instrumentation | Giữ ổn định qua các môi trường khi phù hợp |
| `version` | Phiên bản triển khai | Pipeline phát hành | Không gán tùy tiện cho hạ tầng dùng chung |
| `team` | Nhóm chịu trách nhiệm theo quy ước | Danh mục service hoặc nguồn quản lý | Định nghĩa rõ vai trò của nhóm |
| `region` | Phạm vi khu vực của nguồn | Metadata nền tảng hoặc cấu hình | Không suy ra từ tên tùy ý |
| `component` | Thành phần kỹ thuật cần phân biệt | Cấu hình nguồn | Tránh trùng nghĩa với service |

Không cần áp mọi key cho mọi dữ liệu. Một host dùng chung có thể thuộc nhóm nền tảng nhưng các workload trên đó thuộc nhiều nhóm khác nhau. Cần dùng các chiều có nghĩa đúng với phạm vi dữ liệu, có thể phân biệt nhóm quản lý hạ tầng và nhóm sở hữu ứng dụng bằng khóa rõ ràng nếu cần.

### 8.1. Tránh hai khóa cùng một ý nghĩa không có quy tắc

Nếu cùng dùng `team`, `owner` và `squad` để chỉ nhóm chịu trách nhiệm mà không có ánh xạ, người dùng phải viết nhiều truy vấn hoặc dễ bỏ sót nguồn.

Có thể tồn tại nhiều vai trò sở hữu thật sự, nhưng mỗi khóa cần một nghĩa riêng. Ví dụ chủ hệ thống hạ tầng khác chủ service; không gộp hai khái niệm chỉ để giảm số khóa.

### 8.2. Tránh nhiều giá trị mâu thuẫn

Một workload bị gắn cả `env:lab` và `env:prod` có thể xuất hiện ở những bộ lọc không mong muốn tùy cách dữ liệu được xử lý. Tình huống này ảnh hưởng cả quan sát và những cấu hình dựa trên tag.

Kiểm tra nơi cấp tag ở Agent, ứng dụng, container, cloud và pipeline. Xác định nguồn chuẩn thay vì cố xóa giá trị ở một nơi rồi để lớp khác thêm lại.

## 9. Ví dụ xuyên suốt: điều tra một region chậm

Giả sử checkout có độ trễ tăng trong production.

### Bước 1: lọc service và môi trường

Chọn dữ liệu của `service:checkout-api` cùng `env:prod`. Điều này tránh traffic kiểm thử xuất hiện trong đánh giá tác động.

### Bước 2: phân nhóm theo region

Biểu đồ cho thấy một region khác các region còn lại. Kiểm tra lưu lượng và số nguồn ở từng nhóm, không chỉ một giá trị trung bình chung.

### Bước 3: lọc logs và traces cùng phạm vi

Dùng service, môi trường, region và cùng thời gian khi những thuộc tính đó có trên dữ liệu. Traces giúp tìm thao tác chậm; logs bổ sung lỗi và ngữ cảnh.

Tags chung tạo phạm vi điều tra. Để nối đúng log với trace, vẫn cần ngữ cảnh trace/span được truyền phù hợp.

### Bước 4: xác định người xử lý

Thông tin nhóm chịu trách nhiệm hỗ trợ điều hướng vấn đề theo quy trình. Nếu có định tuyến thông báo hoặc chính sách dựa trên nhóm, kiểm tra cấu hình thực thi đó.

Một tag `team` trong dữ liệu không tự gửi thông báo hay cấp quyền cho nhóm. Những hành động này phải được thiết lập bằng cơ chế tương ứng.

### Bước 5: kiểm tra quyền bằng danh tính phù hợp

Người trực cần đọc được dữ liệu cần điều tra. Nếu quyền bị giới hạn theo phạm vi, xác nhận họ có thể xem đúng nhóm và không thấy ngoài phạm vi được cho phép theo thiết kế.

Không mở quyền rộng chỉ vì một dashboard đang trống trước khi kiểm tra thiếu tag hoặc sai truy vấn.

## 10. Những lỗi sử dụng tag thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng nhiều giá trị cho cùng môi trường | Truy vấn bỏ sót hoặc trộn dữ liệu | Tập giá trị chuẩn và kiểm tra nguồn |
| Quên env trong truy vấn production | Traffic thử ảnh hưởng kết luận | Phạm vi rõ trong truy vấn và tên đối tượng |
| Tag không có trên metric nhưng vẫn dùng để lọc | Kết quả rỗng hoặc thiếu nguồn | Kiểm tra tag của chính metric đang dùng |
| Chọn sum cho dữ liệu đo lặp cùng tài nguyên | Đếm trùng | Hiểu nguồn và phạm vi mỗi chuỗi |
| Lấy trung bình tỷ lệ hoặc percentile tùy ý | Kết luận tổng thể sai | Dùng phép tổng hợp phù hợp đại lượng |
| Coi bộ lọc dashboard là phân quyền | Ranh giới truy cập không được thực thi | Chọn và kiểm chứng cơ chế quyền thực tế |
| Dùng tag tự khai mà không kiểm soát cho chính sách quan trọng | Dữ liệu bị phân loại sai | Nguồn cấp đáng tin cậy và kiểm tra thiếu/xung đột |
| Gắn request ID vào mọi metric | Cardinality tăng mạnh | Giữ ID ở tín hiệu chi tiết phù hợp |
| Đổi tag mà không kiểm tra đối tượng phụ thuộc | Monitor, báo cáo hoặc phạm vi bị lệch | Quản lý thay đổi cùng danh sách phụ thuộc |

## 11. Bài thực hành kiểm tra schema và vai trò của tag

Chọn một service thử nghiệm có dữ liệu được phép quan sát.

1. Liệt kê các tag hiện có và định nghĩa ý nghĩa của từng khóa quan trọng.
2. Chọn một metric, một log và một trace; kiểm tra service/env/version có nhất quán không.
3. Viết một truy vấn lọc đúng service và môi trường cho mỗi loại dữ liệu.
4. Phân nhóm một metric theo một chiều có ý nghĩa, rồi giải thích vì sao chọn chiều đó.
5. Chỉ ra phép tổng hợp đang dùng và một cách tổng hợp có thể gây hiểu sai.
6. Tìm một trường cardinality cao và quyết định loại tín hiệu nào nên giữ nó.
7. Chọn một dashboard có biến service hoặc env, kiểm tra các widget quan trọng có áp đúng phạm vi không.
8. Viết một ý định phân quyền gồm danh tính, hành động và phạm vi.
9. Xác định cơ chế thực tế có thể thực thi ý định đó trong tài khoản; nếu chưa xác nhận, ghi rõ khoảng trống.
10. Mô tả cách thử quyền bằng danh tính đại diện với dữ liệu trong phạm vi, ngoài phạm vi và thiếu tag.

Bài học đạt yêu cầu khi người học dùng tag để tìm đúng dữ liệu, giải thích được cách nhóm và tổng hợp, đồng thời phân biệt được ngữ cảnh hiển thị với ràng buộc truy cập. Một schema tag nhỏ, nhất quán và có chủ sở hữu giúp Datadog trở thành nơi quan sát có cấu trúc khi số service và môi trường tăng.