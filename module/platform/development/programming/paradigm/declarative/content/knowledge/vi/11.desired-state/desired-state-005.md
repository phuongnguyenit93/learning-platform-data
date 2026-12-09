# Đồ thị phụ thuộc tài nguyên và thứ tự được suy ra khi thực thi

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao cấu hình desired-state có thể được thực thi theo thứ tự khác với thứ tự tài nguyên xuất hiện trong tệp.
- Mô hình hóa tài nguyên và quan hệ phụ thuộc bằng đồ thị có hướng không chu trình (DAG).
- Phân biệt phụ thuộc được suy ra từ tham chiếu dữ liệu với phụ thuộc hành vi cần khai báo tường minh.
- Hiểu cách engine xây dựng đồ thị, kiểm tra chu trình, suy ra thứ tự topo và thực thi các nhánh độc lập song song.
- Phân biệt thứ tự tạo, cập nhật, thay thế và xóa tài nguyên.
- Nhận ra khác biệt giữa phụ thuộc tài nguyên, trạng thái sẵn sàng và vòng lặp reconciliation.
- Thiết kế, kiểm thử và quan sát đồ thị để tránh race condition, phụ thuộc thừa và lỗi hội tụ.

## 1. Vì sao cấu hình cần một đồ thị phụ thuộc?

Trong mô hình desired-state, người vận hành mô tả trạng thái hệ thống cần đạt được: mạng nào phải tồn tại, máy chủ nào chạy ứng dụng, dịch vụ nào cần địa chỉ, chính sách nào phải được gắn với danh tính nào.

Một cấu hình có thể khai báo nhiều tài nguyên:

- Mạng ảo.
- Mạng con thuộc mạng ảo.
- Nhóm bảo mật áp dụng cho máy chủ.
- Máy chủ ứng dụng nằm trong mạng con.
- Cơ sở dữ liệu mà ứng dụng cần kết nối.
- Dịch vụ công khai ứng dụng.

Các tài nguyên này không độc lập. Máy chủ cần mạng con và nhóm bảo mật. Mạng con cần mạng ảo. Ứng dụng cần thông tin kết nối cơ sở dữ liệu. Nếu tạo máy chủ trước khi mạng con tồn tại, thao tác có thể thất bại.

Một cấu hình có thể liệt kê tài nguyên theo thứ tự bất kỳ. Engine cần suy ra quan hệ phụ thuộc để quyết định thao tác nào được thực hiện trước.

Ví dụ:

~~~text
VirtualNetwork
      |
      v
   Subnet
      |
      +------------------+
      |                  |
      v                  v
Application VM       Database
      |
      v
Application Service
~~~

Đồ thị mô tả quan hệ cần thiết giữa tài nguyên. Nó giúp engine xác định thứ tự hợp lệ, phát hiện vòng phụ thuộc và tìm các thao tác có thể chạy đồng thời.

**Thứ tự thực thi được suy ra từ quan hệ phụ thuộc và quy tắc vòng đời**, chứ không nhất thiết là thứ tự dòng khai báo trong tệp.

## 2. Đồ thị phụ thuộc là gì?

Đồ thị phụ thuộc (*dependency graph*) là một đồ thị có hướng. Mỗi đỉnh biểu diễn một tài nguyên, một thao tác hoặc một thành phần mà engine cần quản lý. Mỗi cạnh biểu diễn rằng một đỉnh cần đợi đỉnh khác hoàn thành một điều kiện nhất định.

Trong bài này, quy ước chiều cạnh là:

~~~text
A -> B
~~~

nghĩa là **B phụ thuộc vào A**; A là điều kiện tiên quyết và phải hoàn thành trước thao tác tương ứng của B.

Ví dụ:

~~~text
Network -> Subnet -> Instance
~~~

- Network phải được tạo trước Subnet.
- Subnet phải được tạo trước Instance.

Đồ thị thường được mô hình hóa thành DAG (*Directed Acyclic Graph*), tức đồ thị có hướng không chứa chu trình. DAG cho phép xác định một hoặc nhiều thứ tự topo hợp lệ.

### 2.1. Đỉnh và cạnh

Một đồ thị có thể gồm:

- **Đỉnh tài nguyên**: mạng, máy ảo, database, bucket, service, policy.
- **Đỉnh thao tác**: tạo, đọc, cập nhật, thay thế hoặc xóa một tài nguyên.
- **Cạnh phụ thuộc**: quan hệ dữ liệu hoặc điều kiện thứ tự giữa các đỉnh.

Tùy engine, đồ thị nội bộ có thể biểu diễn tài nguyên ở mức tổng quát hoặc tách thành nhiều thao tác nhỏ. Ví dụ, thay thế một máy ảo có thể được biểu diễn thành tạo máy mới, chuyển tham chiếu và xóa máy cũ.

Không nên giả định mọi công cụ đều hiển thị cùng một dạng đồ thị. DAG là mô hình tư duy chung để hiểu cách các engine điều phối công việc.

### 2.2. Quan hệ dữ liệu và quan hệ thứ tự

Hai dạng phụ thuộc thường gặp:

**Phụ thuộc dữ liệu**: B cần một giá trị do A tạo ra.

Ví dụ, máy chủ cần ID của mạng con. Engine phải có kết quả từ A trước khi có thể hoàn tất cấu hình B.

**Phụ thuộc hành vi**: B cần đợi một thao tác của A hoàn tất dù B không sử dụng trực tiếp giá trị đầu ra của A.

Ví dụ, một dịch vụ chỉ nên được triển khai sau khi chính sách quyền truy cập đã được gắn vào danh tính thực thi. Nếu không có tham chiếu dữ liệu thể hiện quan hệ này, cấu hình có thể cần một khai báo phụ thuộc tường minh.

Phụ thuộc dữ liệu thường có thể được engine suy ra tự động. Phụ thuộc hành vi dễ bị bỏ sót vì nó nằm trong yêu cầu vận hành hoặc tác dụng phụ của provider.

## 3. Phụ thuộc ngầm được suy ra từ tham chiếu

Nhiều công cụ hạ tầng dưới dạng mã (*Infrastructure as Code*, IaC) phân tích tham chiếu giữa các tài nguyên để xây dựng cạnh phụ thuộc.

Ví dụ giả lập theo cú pháp kiểu Terraform:

~~~hcl
resource "network" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "subnet" "application" {
  network_id = network.main.id
  cidr_block = "10.20.1.0/24"
}

resource "instance" "application" {
  subnet_id = subnet.application.id
}
~~~

Tài nguyên subnet tham chiếu ID của network. Tài nguyên instance tham chiếu ID của subnet. Engine có thể suy ra đồ thị:

~~~text
network.main
    |
    v
subnet.application
    |
    v
instance.application
~~~

Người viết không cần sắp xếp các resource block theo thứ tự tạo. Tham chiếu dữ liệu thể hiện cả giá trị cần dùng lẫn quan hệ thực thi.

### 3.1. Vì sao tham chiếu tạo ra phụ thuộc?

Giả sử engine cần gửi yêu cầu tạo subnet với trường network_id. Giá trị này chỉ có sau khi network được tạo hoặc đã được đọc từ trạng thái hiện tại.

Vì vậy:

1. Engine nhận diện tham chiếu đến network.main.id.
2. Engine thêm cạnh từ network.main sang subnet.application.
3. Khi lập kế hoạch, engine biết subnet phụ thuộc network.
4. Khi áp dụng, thao tác tạo subnet chỉ sẵn sàng sau khi network đã cung cấp giá trị cần thiết.

Nếu network đã tồn tại và giá trị ID đã biết từ state hoặc data source, engine vẫn phải tôn trọng quan hệ dữ liệu, nhưng không nhất thiết phải tạo lại network.

### 3.2. Giá trị chưa biết trước khi thực thi

Một số giá trị chỉ được provider trả về trong lúc tạo tài nguyên, ví dụ địa chỉ IP động hoặc endpoint của database.

Khi lập kế hoạch, engine có thể đánh dấu giá trị là chưa biết (*unknown*) nhưng vẫn biết tài nguyên nào tạo ra giá trị đó. Cạnh phụ thuộc vì thế vẫn có thể được xây dựng trước khi có giá trị cuối cùng.

Điều này rất quan trọng: engine không cần biết trước mọi giá trị để biết thứ tự phụ thuộc.

### 3.3. Tham chiếu chỉ nên thể hiện quan hệ thật

Không nên tạo tham chiếu giả chỉ để ép thứ tự. Nếu B thực sự cần một thuộc tính của A, hãy tham chiếu thuộc tính đó. Nếu B chỉ cần đợi một hành động ẩn của A, dùng cơ chế phụ thuộc tường minh phù hợp.

Tham chiếu không có ý nghĩa nghiệp vụ có thể làm cấu hình khó hiểu và tạo cạnh không cần thiết, khiến các tài nguyên độc lập bị buộc phải chờ nhau.

## 4. Phụ thuộc tường minh khi không có tham chiếu dữ liệu

Có trường hợp B phải đợi A nhưng không dùng output của A. Ví dụ, thao tác triển khai ứng dụng cần đợi chính sách quyền được gắn vào service account.

Trong một công cụ hỗ trợ cú pháp kiểu Terraform, có thể khai báo:

~~~hcl
resource "policy_attachment" "application" {
  # Gắn policy vào identity
}

resource "application_service" "backend" {
  # Cấu hình triển khai ứng dụng

  depends_on = [
    policy_attachment.application
  ]
}
~~~

Khai báo depends_on thể hiện rằng application_service cần đợi policy_attachment hoàn tất theo ngữ nghĩa của engine.

### 4.1. Khi nào cần phụ thuộc tường minh?

Dùng khi có một điều kiện thứ tự thực sự nhưng không được biểu diễn bằng tham chiếu thuộc tính, chẳng hạn:

- Policy hoặc quyền cần được gắn trước khi thao tác tiếp theo sử dụng danh tính.
- Một thao tác cấu hình phụ trợ phải hoàn tất trước một thao tác triển khai.
- Provider có một phụ thuộc hành vi đã được tài liệu hóa.
- Một tài nguyên cần đợi thao tác khác dù không tiêu thụ output trực tiếp.

### 4.2. Phụ thuộc tường minh quá rộng gây hại

Nếu thêm depends_on cho nhiều tài nguyên không liên quan:

- Engine mất cơ hội chạy song song.
- Thời gian triển khai tăng.
- Một thay đổi ở A có thể làm B phải chờ dù B không bị ảnh hưởng về dữ liệu.
- Kế hoạch khó đọc vì đồ thị có nhiều cạnh không phản ánh quan hệ thực.

Chỉ khai báo phụ thuộc tường minh khi có lý do vận hành cụ thể. Trước khi thêm, hãy xác định điều gì sẽ sai nếu B chạy trước A.

## 5. Từ đồ thị đến thứ tự topo

Một DAG có thể có nhiều thứ tự thực thi hợp lệ. Engine thường dùng sắp xếp topo (*topological ordering*) để tìm một thứ tự trong đó mọi đỉnh đều đứng sau các điều kiện tiên quyết của nó.

Ví dụ:

~~~text
       Network
       /     \
      v       v
   Subnet   SecurityGroup
      \       /
       v     v
       Instance
           |
           v
       AppService
~~~

Một số thứ tự hợp lệ:

~~~text
Network
Subnet
SecurityGroup
Instance
AppService
~~~

Hoặc:

~~~text
Network
SecurityGroup
Subnet
Instance
AppService
~~~

Subnet và SecurityGroup đều phụ thuộc Network nhưng không phụ thuộc lẫn nhau. Vì vậy, chúng có thể được xử lý theo hai thứ tự khác nhau mà vẫn hợp lệ.

### 5.1. Đỉnh sẵn sàng để thực thi

Ở một thời điểm, một đỉnh có thể được thực thi nếu mọi điều kiện tiên quyết của nó đã hoàn tất theo trạng thái mà engine yêu cầu.

Ví dụ:

- Network hoàn tất.
- Subnet đã sẵn sàng.
- SecurityGroup đã sẵn sàng.
- Instance có thể bắt đầu tạo.

Engine không nhất thiết phải hoàn thành toàn bộ đồ thị theo một hàng đợi tuần tự. Nó có thể chọn nhiều đỉnh đã sẵn sàng cùng lúc.

### 5.2. Thứ tự topo không phải một thứ tự duy nhất

Nếu hai tài nguyên độc lập, có thể tồn tại nhiều thứ tự topo. Thứ tự thực tế có thể thay đổi theo:

- Cách engine duyệt đồ thị.
- Giới hạn song song.
- Thời gian phản hồi của provider.
- Tài nguyên đang có trong state.
- Kết quả của thao tác trước đó.
- Tải hệ thống và giới hạn API.

Do đó, kiểm thử nên xác nhận quan hệ trước-sau bắt buộc, thay vì luôn đòi hỏi một chuỗi thứ tự duy nhất cho mọi tài nguyên.

## 6. Thực thi song song các nhánh độc lập

Một lợi ích lớn của DAG là cho phép engine thực thi đồng thời các đỉnh không có quan hệ phụ thuộc với nhau.

Trong ví dụ trên, sau khi Network hoàn tất, Subnet và SecurityGroup có thể được tạo song song:

~~~text
              Network
                 |
          +------+------+
          |             |
          v             v
        Subnet     SecurityGroup
          |             |
          +------+------+
                 |
                 v
              Instance
                 |
                 v
             AppService
~~~

Nếu thực hiện tuần tự, thời gian có thể gần bằng tổng thời gian của Subnet và SecurityGroup. Nếu thực hiện song song, thời gian của hai nhánh có thể gần bằng nhánh chậm hơn, cộng với chi phí điều phối.

### 6.1. Giới hạn song song

Engine thường có giới hạn số thao tác đồng thời. Giới hạn này có thể nhằm:

- Tránh vượt quota của cloud provider.
- Giảm tải API hoặc database.
- Tránh tranh chấp tài nguyên.
- Bảo đảm ổn định khi triển khai nhiều tài nguyên.
- Tuân thủ giới hạn của công cụ hoặc môi trường.

Tăng mức song song không phải lúc nào cũng làm triển khai nhanh hơn. Nếu provider rate-limit hoặc nhiều thao tác cạnh tranh cùng một tài nguyên, số lỗi retry và thời gian chờ có thể tăng.

### 6.2. Phụ thuộc làm giảm mức song song

Một đồ thị có quá nhiều cạnh sẽ có ít đỉnh sẵn sàng hơn tại cùng thời điểm. Những phụ thuộc không cần thiết làm giảm khả năng chạy đồng thời.

Khi tối ưu tốc độ triển khai, hãy kiểm tra xem các cạnh có phản ánh điều kiện thật hay chỉ được thêm để tạo một thứ tự quen thuộc.

## 7. Chu trình phụ thuộc và cách xử lý

Một đồ thị có chu trình không phải DAG. Nếu A phụ thuộc B và B lại phụ thuộc A, không thể tìm thứ tự topo cho cả hai.

Ví dụ:

~~~text
Database -> Application
    ^           |
    |           v
    +---- Config
~~~

Giả sử:

- Database cần cấu hình do Application tạo ra.
- Application cần endpoint của Database.
- Config lại cần trạng thái Application.

Nếu các quan hệ này tạo thành vòng phụ thuộc thật, engine không thể chọn một tài nguyên để tạo trước mà không vi phạm một cạnh.

### 7.1. Dấu hiệu chu trình

- Engine báo cycle hoặc dependency cycle.
- Không có đỉnh nào trong một thành phần còn lại đủ điều kiện bắt đầu.
- Các tham chiếu giữa tài nguyên tạo thành vòng.
- Một nhóm tài nguyên luôn chờ nhau.

Một chu trình có thể được phát hiện ngay khi xây dựng graph hoặc trong giai đoạn lập kế hoạch, trước khi provider thực hiện thay đổi.

### 7.2. Cách phá chu trình đúng về mô hình

Không nên xóa cạnh tùy tiện chỉ để engine chấp nhận cấu hình. Hãy xem lại quan hệ nghiệp vụ:

1. **Tách tài nguyên**: chia một resource lớn thành các phần có vòng đời độc lập.
2. **Tách giai đoạn**: tạo hạ tầng nền trước, sau đó cấu hình ứng dụng ở một bước tiếp theo.
3. **Dùng giá trị đầu vào ổn định**: nếu một bên không thực sự cần output động của bên kia, dùng cấu hình hoặc định danh được quản lý độc lập.
4. **Dùng bước cập nhật sau khi tạo**: tạo tài nguyên với cấu hình tối thiểu, rồi cập nhật quan hệ còn lại sau khi cả hai tồn tại.
5. **Chuyển quan hệ thành reconciliation**: nếu hai controller có thể hội tụ dần, không ép một thứ tự tạo đồng bộ giả tạo.

Sau khi thay đổi, xác minh rằng hệ thống vẫn đạt trạng thái mong muốn và không tạo race condition mới.

## 8. Đồ thị phụ thuộc trong vòng đời tài nguyên

Đồ thị không chỉ áp dụng khi tạo tài nguyên. Engine còn cần điều phối cập nhật, thay thế và xóa.

### 8.1. Tạo tài nguyên

Nếu B cần A, thứ tự tạo thông thường là:

~~~text
Create A -> Create B
~~~

A phải tồn tại hoặc cung cấp giá trị cần thiết trước khi tạo B.

### 8.2. Xóa tài nguyên

Khi xóa, thứ tự thường đảo ngược:

~~~text
Delete B -> Delete A
~~~

Nếu B đang dùng A, cần xóa hoặc tháo B trước để tránh tài nguyên phụ thuộc còn tham chiếu tới tài nguyên nền đã bị xóa.

Ví dụ, xóa máy chủ trước khi xóa subnet mà máy chủ đang sử dụng.

### 8.3. Cập nhật tài nguyên

Một cập nhật có thể cần chờ tài nguyên khác thay đổi. Engine phải xác định cạnh nào ảnh hưởng đến thao tác cập nhật, không chỉ thao tác tạo.

Nếu endpoint của Database đổi, Application có thể cần cập nhật cấu hình kết nối sau khi endpoint mới đã có. Việc này phụ thuộc provider và cách ứng dụng nhận cấu hình.

### 8.4. Thay thế tài nguyên

Một số thay đổi không thể cập nhật tại chỗ mà yêu cầu thay thế tài nguyên.

Có hai chiến lược khái quát:

- **Destroy then create**: xóa tài nguyên cũ rồi tạo tài nguyên mới. Có thể gây gián đoạn.
- **Create before destroy**: tạo tài nguyên mới trước, chuyển các phụ thuộc sang tài nguyên mới, rồi xóa tài nguyên cũ. Có thể giảm gián đoạn nhưng cần đủ quota và tránh xung đột tên/địa chỉ.

Chính sách lifecycle và khả năng hỗ trợ phụ thuộc engine/provider. Không phải mọi tài nguyên đều có thể tạo song song bản cũ và bản mới.

### 8.5. Đồ thị thao tác có thể khác đồ thị tài nguyên

Một resource-level graph chỉ cho biết quan hệ tổng quát. Khi lập kế hoạch thay thế, engine có thể tạo nhiều operation node:

~~~text
Create new A
     |
     v
Update B to use new A
     |
     v
Destroy old A
~~~

Đây là lý do không nên suy luận toàn bộ lifecycle chỉ từ thứ tự khai báo resource.

## 9. Phụ thuộc tài nguyên không đồng nghĩa với trạng thái sẵn sàng

Một trong những nhầm lẫn quan trọng nhất là cho rằng tài nguyên A đã được tạo thì dịch vụ A đã sẵn sàng để B sử dụng.

Ví dụ:

- Một database instance đã được API cloud xác nhận tạo thành công.
- Nhưng database engine bên trong vẫn đang khởi động.
- Schema chưa được migration.
- User hoặc role chưa được tạo.
- Ứng dụng chưa thể kết nối thành công.

Cạnh phụ thuộc tạo tài nguyên chỉ bảo đảm thao tác tạo A hoàn tất theo hợp đồng provider. Nó không tự bảo đảm mọi dịch vụ bên trong A đã healthy.

### 9.1. Phân biệt các mốc

| Mốc | Ý nghĩa |
|---|---|
| Được khai báo | Cấu hình mong muốn đã mô tả tài nguyên |
| Được chấp nhận | API hoặc engine nhận cấu hình |
| Đã tạo | Tài nguyên tồn tại theo trạng thái provider báo cáo |
| Đã sẵn sàng | Tài nguyên đáp ứng điều kiện readiness đã định nghĩa |
| Đã hội tụ | Trạng thái thực tế phù hợp với trạng thái mong muốn ở phạm vi theo dõi |

Nếu B cần A ở trạng thái ready, cần cơ chế kiểm tra readiness hoặc một điều kiện đồng bộ rõ ràng. Một cạnh create-order đơn thuần có thể chưa đủ.

### 9.2. Readiness gate

Một readiness gate có thể kiểm tra:

- Health endpoint trả về thành công.
- Database chấp nhận kết nối.
- Migration đã hoàn tất.
- Secret hoặc certificate đã được phát hành.
- Controller báo điều kiện Ready.
- Một tác vụ khởi tạo đã hoàn thành.

Cách triển khai tùy hệ thống. Có thể dùng health check, wait condition, init container, job khởi tạo hoặc controller chuyên trách.

Không nên dùng sleep cố định như một cách bảo đảm readiness nếu có thể kiểm tra điều kiện thực tế. Thời gian khởi động thay đổi theo tải, môi trường và trạng thái dịch vụ.

## 10. Desired state và reconciliation

Desired-state system thường duy trì hai góc nhìn:

- **Desired state**: trạng thái người dùng yêu cầu.
- **Observed/current state**: trạng thái hệ thống đang quan sát được.

Controller hoặc engine so sánh hai trạng thái và thực hiện các hành động để giảm chênh lệch (*drift*).

Vòng lặp khái quát:

~~~text
Desired state
     |
     v
Observe current state
     |
     v
Compare / calculate difference
     |
     v
Determine required actions
     |
     v
Execute or reconcile
     |
     v
Observe again
     |
     +------> tiếp tục nếu còn drift
~~~

Trong một IaC engine, graph có thể điều phối một lần apply theo kế hoạch. Trong hệ thống controller như Kubernetes, reconciliation thường lặp liên tục khi có sự kiện hoặc chu kỳ quan sát.

### 10.1. Đồ thị phụ thuộc trong controller

Một controller có thể cần chờ tài nguyên tham chiếu tồn tại hoặc kiểm tra điều kiện của tài nguyên khác trước khi tiến hành. Tuy nhiên, Kubernetes không có một thứ tự toàn cục đơn giản dựa trên thứ tự các object trong manifest.

Ví dụ, Service có thể được tạo trước Deployment. Service tồn tại dù chưa có Pod phù hợp; endpoint sẽ được cập nhật khi Pod xuất hiện và đáp ứng điều kiện. Việc tạo Service không nhất thiết phải chờ Deployment được tạo.

Đây là ví dụ cho thấy **quan hệ liên kết tài nguyên không luôn là quan hệ thứ tự tạo**.

### 10.2. Owner reference không phải readiness dependency

Trong Kubernetes, owner reference có thể dùng để thể hiện quan hệ sở hữu và hỗ trợ garbage collection. Nó không tự bảo đảm tài nguyên con chỉ được tạo sau khi owner đã Ready, cũng không thay thế readiness check.

Cần phân biệt:

- Quan hệ sở hữu.
- Quan hệ tham chiếu.
- Quan hệ phụ thuộc về thứ tự.
- Điều kiện sẵn sàng để sử dụng.

Các quan hệ này có thể trùng nhau trong một số thiết kế, nhưng không đồng nghĩa.

### 10.3. Hội tụ có thể diễn ra qua nhiều vòng

Một controller có thể tạo tài nguyên nền, quan sát kết quả, rồi mới tạo hoặc cập nhật tài nguyên tiếp theo. Hệ thống có thể tạm thời ở trạng thái chưa hoàn chỉnh nhưng vẫn đang hội tụ.

Ứng dụng cần xử lý trạng thái trung gian, retry và lỗi tạm thời. Không nên giả định một lần gửi manifest đồng nghĩa toàn bộ hệ thống đã sẵn sàng.

## 11. Drift và thay đổi ngoài đồ thị đã lập kế hoạch

Drift xảy ra khi trạng thái thực tế khác trạng thái mong muốn hoặc khác state mà engine đang theo dõi.

Ví dụ:

- Người vận hành sửa security group trực tiếp trên cloud console.
- Một máy ảo bị xóa ngoài hệ thống IaC.
- Một trường cấu hình của database bị thay đổi thủ công.
- Controller khác tạo hoặc sửa tài nguyên dùng chung.

Khi phát hiện drift, engine có thể đề xuất hoặc thực hiện hành động để đưa trạng thái về mong muốn. Hành động cụ thể phụ thuộc chính sách và chế độ chạy.

### 11.1. Drift có thể làm thay đổi kế hoạch

Một tài nguyên mà graph dự kiến đã tồn tại có thể thực tế đã bị xóa. Một output có thể đổi giá trị, khiến các tài nguyên phụ thuộc cần cập nhật.

Do đó, graph không thay thế bước quan sát state. Engine cần kết hợp cấu hình, state đã lưu và trạng thái provider để xác định operation hiện tại.

### 11.2. Thay đổi thủ công và quyền sở hữu

Nếu nhiều hệ thống cùng quản lý một tài nguyên, chúng có thể liên tục ghi đè cấu hình của nhau.

Cần xác định:

- Thành phần nào là chủ sở hữu trường cấu hình.
- Trường nào được phép thay đổi thủ công.
- Khi drift xuất hiện, hệ thống nào có quyền sửa.
- Có cần tách tài nguyên hoặc chia phạm vi quản lý không.

Một desired-state controller chỉ có thể hội tụ ổn định khi quyền sở hữu và quy tắc ghi nhận thay đổi được xác định.

## 12. Lỗi, retry và tính an toàn khi thực thi

Một đồ thị có thể được thực thi từng phần. Nếu một nhánh thất bại, các nhánh độc lập khác có thể đã hoàn tất. Không nên giả định toàn bộ quá trình apply là một transaction nguyên tử.

Ví dụ:

~~~text
Network --------> Subnet --------> Instance
   |
   +------------> SecurityGroup
   |
   +------------> LoggingBucket
~~~

Nếu Instance thất bại, Network, Subnet, SecurityGroup hoặc LoggingBucket có thể đã được tạo thành công.

Engine cần ghi nhận kết quả từng thao tác để lần chạy sau có thể tiếp tục, cập nhật hoặc khôi phục theo khả năng của công cụ.

### 12.1. Retry và idempotency

Provider API có thể timeout sau khi đã tạo tài nguyên nhưng trước khi ứng dụng nhận được phản hồi. Nếu retry không an toàn, hệ thống có thể tạo bản sao hoặc tài nguyên mồ côi.

Các thao tác nên có cơ chế nhận diện tài nguyên ổn định và an toàn khi lặp:

- Dùng định danh tài nguyên hoặc request token khi API hỗ trợ.
- Đọc lại trạng thái trước khi tạo lại.
- Kiểm tra trạng thái sau timeout không rõ kết quả.
- Không giả định lỗi timeout đồng nghĩa thao tác chưa xảy ra.
- Thiết kế controller để lặp reconciliation không tạo tác dụng phụ trùng.

### 12.2. Xử lý thất bại một phần

Khi một operation thất bại:

1. Ghi nhận lỗi và tài nguyên liên quan.
2. Xác định các đỉnh phụ thuộc trực tiếp hoặc gián tiếp cần dừng.
3. Cho phép các nhánh độc lập tiếp tục nếu engine và chính sách cho phép.
4. Lưu state của các thao tác đã hoàn tất.
5. Retry hoặc lập kế hoạch lại sau khi nguyên nhân được xử lý.
6. Kiểm tra tài nguyên mồ côi và drift.

Một engine có thể dừng toàn bộ apply khi gặp lỗi; engine khác có thể hoàn tất một số nhánh độc lập. Hành vi phụ thuộc sản phẩm và cấu hình, không nên giả định chung.

## 13. Quan sát đồ thị và thứ tự thực thi

Khi triển khai chậm hoặc thất bại, hãy quan sát cả đồ thị lẫn operation log.

Các thông tin hữu ích:

- Đỉnh nào phụ thuộc vào đỉnh nào?
- Cạnh nào được suy ra từ tham chiếu, cạnh nào được khai báo tường minh?
- Đỉnh nào đang chờ điều kiện tiên quyết?
- Những đỉnh nào đang chạy song song?
- Thời gian mỗi operation và thời gian chờ provider.
- Có chu trình hoặc phụ thuộc quá rộng không?
- Operation nào thất bại và các đỉnh nào bị ảnh hưởng?
- Tài nguyên nào đã tạo nhưng chưa Ready?

### 13.1. Đọc đồ thị theo các đường quan trọng

Một đường đi dài qua nhiều tài nguyên có thể quyết định thời gian hoàn thành tối thiểu. Đường dài nhất theo thời gian operation thường được gọi là critical path.

Ví dụ:

~~~text
Network (2s) -> Subnet (3s) -> Instance (8s) -> Service (4s)
       \
        +-> LoggingBucket (2s)
~~~

LoggingBucket có thể chạy song song sau Network. Nhưng Service phải chờ chuỗi Network → Subnet → Instance.

Nếu tổng thời gian chuỗi phụ thuộc là 17 giây, tối ưu LoggingBucket từ 2 giây xuống 1 giây có thể không thay đổi đáng kể thời gian hoàn thành. Tối ưu trên critical path có tác động lớn hơn.

Đây là cách phân tích hữu ích khi cần rút ngắn thời gian triển khai.

### 13.2. Phân biệt chờ dependency và chờ readiness

Một operation có thể đang chờ:

- Dependency chưa hoàn tất.
- Provider đang xử lý.
- Readiness condition chưa đạt.
- Rate limit hoặc retry delay.
- Tài nguyên bên ngoài chưa hội tụ.

Log cần phân biệt các nguyên nhân này để tránh sửa nhầm đồ thị khi vấn đề thực tế là dịch vụ chưa Ready.

## 14. Kiểm thử đồ thị phụ thuộc

Kiểm thử cần xác nhận cả cấu trúc graph và hành vi thực thi.

### 14.1. Kiểm thử cạnh bắt buộc

Với mỗi quan hệ B phụ thuộc A, xác nhận:

- Đồ thị có cạnh A → B.
- Operation B không bắt đầu trước khi điều kiện A hoàn tất.
- Tham chiếu dữ liệu của B nhận đúng output từ A.

Không cần kiểm tra thứ tự của hai tài nguyên độc lập nếu hợp đồng không quy định.

### 14.2. Kiểm thử song song

Tạo hai nhánh không phụ thuộc nhau và xác minh engine có thể chạy đồng thời trong giới hạn cấu hình. Không nên yêu cầu thời gian chính xác tuyệt đối vì tải hệ thống và provider có thể biến động.

### 14.3. Kiểm thử chu trình

Tạo mô hình có phụ thuộc A → B → A. Xác nhận engine báo chu trình hoặc từ chối kế hoạch trước khi thực hiện thay đổi không an toàn.

Sau khi sửa mô hình, kiểm tra lại rằng các quan hệ dữ liệu và readiness vẫn được bảo toàn.

### 14.4. Kiểm thử lifecycle

Kiểm tra riêng:

- Tạo theo thứ tự prerequisite trước dependent.
- Xóa theo thứ tự dependent trước prerequisite.
- Thay thế với create-before-destroy nếu được hỗ trợ.
- Cập nhật output làm tài nguyên phụ thuộc phải cập nhật.
- Xử lý một operation thất bại giữa chừng.

### 14.5. Kiểm thử reconciliation và drift

Với hệ thống controller:

- Tạo tài nguyên thủ công để tạo drift.
- Xóa hoặc sửa một thuộc tính ngoài controller.
- Xác nhận controller phát hiện và xử lý drift theo chính sách.
- Gọi reconciliation lặp lại và kiểm tra không tạo tác dụng phụ trùng.
- Kiểm tra trạng thái Ready và điều kiện hội tụ.

### 14.6. Kiểm thử readiness riêng với dependency

Tạo tình huống tài nguyên A đã được tạo nhưng chưa Ready. Xác minh B chỉ bắt đầu khi điều kiện readiness thực sự đạt nếu nghiệp vụ yêu cầu.

Đây là bài kiểm thử quan trọng vì graph tạo tài nguyên đúng thứ tự vẫn có thể chưa đủ để bảo đảm ứng dụng hoạt động.

## 15. Những hiểu lầm thường gặp

**“Tài nguyên viết trước sẽ được tạo trước.”** Không nhất thiết. Engine thường suy ra thứ tự từ dependency graph và lifecycle.

**“Có tham chiếu là lúc nào cũng phải tạo tài nguyên nguồn.”** Không đúng. Nguồn có thể đã tồn tại trong state hoặc được đọc từ data source; điều quan trọng là giá trị và điều kiện phụ thuộc phải được đáp ứng.

**“depends_on càng nhiều càng an toàn.”** Không đúng. Cạnh thừa làm giảm song song, kéo dài thời gian và che khuất mô hình phụ thuộc thực.

**“Mọi tài nguyên độc lập sẽ luôn chạy song song.”** Không bảo đảm. Engine có giới hạn concurrency, quota, rate limit và ràng buộc provider.

**“Không có chu trình thì triển khai chắc chắn thành công.”** Không đúng. Provider có thể lỗi, quota có thể thiếu, tài nguyên có thể chưa Ready hoặc cấu hình có thể không hợp lệ.

**“A đã tạo xong nghĩa là A đã sẵn sàng.”** Không đúng. Resource creation và service readiness là hai điều kiện khác nhau.

**“Kubernetes áp dụng manifest theo thứ tự dòng.”** Không nên dựa vào giả định này. API server và các controller xử lý tài nguyên bất đồng bộ; quan hệ giữa object không tự tạo readiness ordering toàn cục.

**“Owner reference đồng nghĩa dependency.”** Không đúng. Owner reference phục vụ quan hệ sở hữu và garbage collection; nó không bảo đảm thứ tự readiness.

**“Apply thất bại thì mọi thay đổi được rollback.”** Không đúng. Quá trình thường có thể hoàn tất một phần; cần state, retry và quy trình khôi phục.

**“Một thứ tự topo là thứ tự duy nhất đúng.”** Không đúng. Nhiều thứ tự có thể hợp lệ nếu tất cả cạnh phụ thuộc đều được tôn trọng.

## 16. Quy trình thiết kế và rà soát dependency graph

Khi xây dựng một cấu hình desired-state, hãy đi theo các bước:

1. **Liệt kê tài nguyên và thao tác**: xác định thành phần nào được tạo, cập nhật, thay thế hoặc xóa.
2. **Xác định dữ liệu đầu vào**: tài nguyên nào cần output hoặc định danh từ tài nguyên khác?
3. **Vẽ cạnh phụ thuộc**: dùng chiều A → B khi B cần A hoàn tất.
4. **Tách quan hệ hành vi**: xác định điều kiện thứ tự không thể suy ra từ tham chiếu dữ liệu.
5. **Chỉ thêm phụ thuộc tường minh có lý do**: tránh tạo cạnh để ép thứ tự tùy tiện.
6. **Kiểm tra DAG**: phát hiện chu trình và xác minh mỗi cạnh phản ánh điều kiện thật.
7. **Đánh giá song song**: tìm các nhánh độc lập và xem concurrency có phù hợp quota.
8. **Rà soát readiness**: xác định tài nguyên cần tồn tại hay cần thực sự healthy trước khi dùng.
9. **Xem lifecycle**: kiểm tra thứ tự create, update, replace và destroy.
10. **Thiết kế retry và xử lý lỗi một phần**: bảo đảm thao tác an toàn khi lặp và có thể quan sát.
11. **Kiểm thử graph và hội tụ**: xác minh dependency ordering, readiness, drift và trạng thái cuối.
12. **Quan sát critical path**: tối ưu các nhánh quyết định thời gian hoàn thành thay vì chỉ giảm số thao tác.

## Kết luận

Đồ thị phụ thuộc biểu diễn những điều kiện cần có giữa tài nguyên và thao tác trong một hệ thống desired-state. Engine phân tích tham chiếu dữ liệu, phụ thuộc tường minh và quy tắc vòng đời để xây dựng đồ thị, kiểm tra chu trình rồi suy ra thứ tự topo. Các nhánh độc lập có thể chạy song song trong giới hạn tài nguyên.

Thứ tự tạo tài nguyên không đồng nghĩa với trạng thái sẵn sàng của dịch vụ. Trong hệ thống controller, reconciliation có thể diễn ra qua nhiều vòng và trạng thái thực tế có thể hội tụ dần. Vì vậy, thiết kế tốt cần phân biệt dependency, ownership, readiness và quan hệ dữ liệu; đồng thời kiểm thử cả thứ tự, song song, lỗi một phần, retry và drift.

Khi rà soát một cấu hình, hãy hỏi mỗi cạnh tồn tại vì dữ liệu nào hoặc điều kiện vận hành nào, có thể bỏ cạnh mà vẫn đúng không, và B thực sự cần A được tạo hay cần A đã Ready. Những câu hỏi này giúp đồ thị phản ánh đúng nghiệp vụ, tận dụng được song song và tạo ra quá trình triển khai có thể dự đoán.
