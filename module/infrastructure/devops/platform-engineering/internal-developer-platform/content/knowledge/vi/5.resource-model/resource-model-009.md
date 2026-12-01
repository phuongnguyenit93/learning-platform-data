# Phiên bản hóa schema và bảo toàn tương thích khi mô hình phát triển

Internal Developer Platform (IDP) quản lý service catalog, thành phần, môi trường, tài nguyên, quan hệ phụ thuộc và các yêu cầu self-service. Khi nền tảng trưởng thành, mô hình dữ liệu ban đầu hiếm khi giữ nguyên: một dịch vụ cần thêm metadata về phân loại dữ liệu, một loại tài nguyên cần hỗ trợ thuộc tính mới, một API cần đổi cách biểu diễn trạng thái hoặc một sự kiện cần mang thêm thông tin để công cụ downstream xử lý.

Những thay đổi đó có thể ảnh hưởng đồng thời đến portal, CLI, pipeline, controller, integration, báo cáo, sự kiện và các bản ghi đã lưu. Nếu đổi schema tùy tiện, client cũ có thể không đọc được dữ liệu mới; controller cũ có thể ghi đè trường mà nó không hiểu; consumer có thể dừng xử lý event; hoặc một lần triển khai có thể khiến nhiều tài nguyên hiện hữu không còn hợp lệ.

Phiên bản hóa schema giúp nhận biết cấu trúc và ngữ nghĩa của dữ liệu theo thời gian. Quản lý tương thích giúp các thành phần khác nhau tiếp tục làm việc trong giai đoạn chuyển đổi. Mục tiêu là cho phép mô hình phát triển có kiểm soát, giảm gián đoạn cho người dùng IDP và giữ được khả năng đọc, ghi, đồng bộ và truy vết dữ liệu.

## 1. Schema là gì và vì sao cần phiên bản?

Schema là tập hợp quy tắc mô tả cấu trúc và ý nghĩa của dữ liệu. Tùy loại đối tượng, schema có thể quy định:

- Tên trường, kiểu dữ liệu và trường bắt buộc.
- Giá trị hợp lệ, enum, định dạng và giới hạn.
- Quan hệ giữa các trường và điều kiện kiểm tra.
- Cấu trúc lồng nhau, tham chiếu đến đối tượng khác và quy tắc định danh.
- Giá trị mặc định và ý nghĩa khi trường bị bỏ trống.
- Quyền được phép đọc hoặc ghi từng thuộc tính.
- Hành vi chuyển đổi khi đọc hoặc ghi giữa các phiên bản.

Ví dụ, một bản ghi service có thể ban đầu chỉ có tên và owner. Sau đó, IDP cần bổ sung phân loại dữ liệu, liên kết đến repository và danh sách môi trường được phép. Nếu không xác định phiên bản schema, một client khó biết cấu trúc nào đang được hỗ trợ và hệ thống lưu trữ khó phân biệt dữ liệu cũ với dữ liệu mới.

Phiên bản hóa làm rõ hợp đồng dữ liệu mà producer tạo ra và consumer dự kiến đọc. Nó cũng tạo cơ sở để kiểm tra thay đổi trước khi phát hành, lập kế hoạch chuyển đổi dữ liệu và thông báo thời hạn hỗ trợ cho các client.

### 1.1. Phân biệt các loại phiên bản

Trong IDP có nhiều thứ cùng mang số phiên bản nhưng không có cùng ý nghĩa:

| Loại phiên bản | Mô tả | Ví dụ |
|---|---|---|
| Schema version | Phiên bản cấu trúc và quy tắc dữ liệu | service schema v1, v2 |
| API version | Phiên bản hợp đồng endpoint hoặc thao tác mà client gọi | /platform/v1/services |
| Resource instance generation | Thế hệ hoặc lần cập nhật của một đối tượng cụ thể | generation 12 |
| Resource revision | Phiên bản cấu hình hoặc snapshot của một tài nguyên | revision 8 của database config |
| Template version | Phiên bản mẫu dùng để khởi tạo dịch vụ | web-service-template 3.2.0 |
| Event schema version | Phiên bản payload của một loại sự kiện | ResourceProvisioned.v2 |
| Application release | Phiên bản phần mềm đang chạy | order-service 2.4.1 |

Một API v2 không nhất thiết đồng nghĩa mọi resource đều có schema v2. Một template phiên bản 3.2 có thể tạo resource theo API v1 hoặc v1beta1. Một resource có thể giữ cùng ID nhưng tăng generation khi cấu hình mong muốn thay đổi. Tách các loại phiên bản giúp tránh nâng số phiên bản không cần thiết hoặc nhầm lẫn giữa thay đổi cấu trúc và thay đổi trạng thái của một instance.

## 2. Những lớp schema trong một Internal Developer Platform

Một IDP thường có nhiều hợp đồng dữ liệu ở các lớp khác nhau:

- **Resource model:** mô tả service, component, environment, resource, owner và relationship.
- **Platform API:** định nghĩa request, response, filter, thao tác và lỗi mà portal hoặc CLI sử dụng.
- **Provider adapter:** ánh xạ mô hình chung sang API của cloud, Kubernetes, hệ thống CI/CD hoặc công cụ bên ngoài.
- **Event contract:** định nghĩa payload được phát ra khi tài nguyên hoặc workflow thay đổi.
- **Persistence schema:** cấu trúc bảng, document hoặc record lưu trữ nội bộ.
- **Template input/output:** dữ liệu đầu vào và metadata được sinh khi tạo dịch vụ.

Các lớp này liên quan nhưng có thể thay đổi độc lập. Ví dụ, thêm index vào database có thể chỉ là thay đổi persistence, không cần tăng API version. Thêm trường tùy chọn vào service model có thể cần cập nhật schema nhưng chưa cần tạo endpoint mới. Đổi tên một trường trong event payload có thể ảnh hưởng consumer dù resource model bên trong vẫn giữ nguyên.

Khi lập kế hoạch thay đổi, trước tiên hãy xác định hợp đồng nào thay đổi, thành phần nào tiêu thụ nó và dữ liệu đã tồn tại ở đâu. Không nên coi một con số phiên bản duy nhất là đại diện cho mọi lớp.

## 3. Nguyên tắc thiết kế schema có thể phát triển

Một schema bền vững cần hỗ trợ nhu cầu hiện tại nhưng tránh khóa chặt mô hình vào một cách triển khai duy nhất.

### Dùng tên trường rõ nghĩa và ổn định

Tên trường nên diễn đạt một khái niệm cụ thể, không phụ thuộc tên đội hoặc tên nhà cung cấp. Ví dụ, **ownerTeamId** có ý nghĩa ổn định hơn **squadBlue**; **resourceClass** có thể phù hợp hơn một trường mang tên riêng của một provider nếu mô hình cần hỗ trợ nhiều nhà cung cấp.

Nếu một trường chứa định danh, cần chỉ rõ đó là platform ID hay external ID. Nếu chứa thời gian, cần xác định timezone và định dạng. Nếu chứa dung lượng, cần xác định đơn vị hoặc dùng biểu diễn có đơn vị rõ ràng.

### Phân biệt trường bắt buộc và tùy chọn

Trường bắt buộc nên thực sự cần để xác định hoặc xử lý đối tượng. Trường có thể được bổ sung trong tương lai thường nên bắt đầu ở dạng tùy chọn hoặc có default được định nghĩa rõ. Việc chuyển trường tùy chọn thành bắt buộc có thể làm client cũ không tạo được resource mới.

### Định nghĩa ngữ nghĩa, không chỉ kiểu dữ liệu

Hai trường cùng kiểu string vẫn có thể có ý nghĩa rất khác nhau. Owner có thể là tên hiển thị, team slug hoặc ID ổn định. Schema cần mô tả chính xác ý nghĩa, phạm vi, cách xác thực và nguồn có thẩm quyền của trường.

### Có chiến lược xử lý trường chưa biết

Client có thể nhận dữ liệu chứa trường mới mà nó chưa biết. Với response hoặc event, client nên bỏ qua trường không sử dụng nếu hợp đồng cho phép. Với thao tác ghi, client cũ cần tránh gửi lại toàn bộ object cũ theo kiểu replace nếu điều đó có thể xóa các trường mới mà nó không hiểu.

### Giữ khả năng mở rộng có cấu trúc

Không nên gom mọi metadata chưa rõ vào một chuỗi tự do. Có thể dùng vùng extension có namespace hoặc metadata map với quy tắc ownership, nhưng cần giới hạn để tránh biến schema thành nơi chứa dữ liệu không kiểm soát.

### Tránh thay đổi ngữ nghĩa âm thầm

Nếu retentionDays trước đây có nghĩa số ngày lưu log, không nên đổi sang số ngày lưu dữ liệu backup mà vẫn giữ nguyên tên trường và kiểu dữ liệu. Thay đổi ngữ nghĩa thường nguy hiểm hơn thay đổi cấu trúc vì client có thể vẫn chạy nhưng đưa ra quyết định sai.

## 4. Đánh giá tương thích giữa các phiên bản

Tương thích (compatibility) mô tả khả năng các thành phần dùng những phiên bản schema khác nhau vẫn trao đổi dữ liệu đúng theo hợp đồng.

Ba cách nhìn thường gặp:

- **Backward compatibility:** phiên bản mới có thể đọc hoặc xử lý dữ liệu được tạo theo phiên bản cũ.
- **Forward compatibility:** consumer cũ có thể đọc dữ liệu do producer mới tạo, thường bằng cách bỏ qua trường mới mà nó không hiểu.
- **Full compatibility:** đáp ứng cả hai hướng trong phạm vi quy tắc đã xác định.

Các thuật ngữ này đôi khi được dùng khác nhau giữa công cụ hoặc tổ chức. Vì vậy, tài liệu nội bộ cần nói rõ đang kiểm tra reader hay writer, dữ liệu lưu trữ hay message, và tương thích với phiên bản nào.

Một ma trận đơn giản:

| Thay đổi | Reader mới đọc dữ liệu cũ | Reader cũ đọc dữ liệu mới | Nhận định |
|---|---|---|---|
| Thêm trường optional | Thường được | Thường được nếu bỏ qua trường lạ | Thường tương thích |
| Thêm trường required không có default | Có thể không, nếu dữ liệu cũ thiếu trường | Có thể không, nếu writer mới yêu cầu trường | Có nguy cơ breaking |
| Xóa trường đang dùng | Có thể đọc nếu có migration hoặc fallback | Không đọc được dữ liệu mới nếu trường bị bỏ hẳn | Breaking nếu chưa chuyển consumer |
| Đổi tên trường | Cần alias hoặc conversion | Client cũ không tìm thấy tên cũ | Breaking nếu không có giai đoạn chuyển tiếp |
| Đổi kiểu string sang object | Cần chuyển dữ liệu | Client cũ mong string sẽ lỗi | Breaking |
| Thêm giá trị enum | Reader mới thường xử lý được giá trị cũ | Reader cũ có thể từ chối giá trị mới | Có thể breaking |
| Thay đổi ý nghĩa của trường | Có thể đọc nhưng diễn giải sai | Có thể đọc nhưng diễn giải sai | Rủi ro ngữ nghĩa cao |
| Siết validation | Dữ liệu cũ có thể không còn hợp lệ | Request cũ có thể bị từ chối | Có thể breaking |

Không nên đánh giá tương thích chỉ bằng cách so sánh tên và kiểu trường. Cần xem cả default, validation, quyền ghi, thứ tự xử lý, semantics, kích thước payload và hành vi khi gặp giá trị chưa biết.

## 5. Thay đổi tương thích và thay đổi phá vỡ

Một thay đổi được coi là tương thích khi consumer hợp lệ hiện tại tiếp tục hoạt động theo hành vi đã công bố. Một thay đổi phá vỡ (breaking change) khiến một hoặc nhiều consumer cần sửa code, thay đổi cấu hình hoặc chuyển dữ liệu để tiếp tục hoạt động.

### 5.1. Những thay đổi thường ít rủi ro

- Thêm trường tùy chọn với ngữ nghĩa rõ ràng.
- Thêm endpoint mới mà không đổi endpoint hiện tại.
- Thêm metadata chỉ đọc mà client cũ có thể bỏ qua.
- Mở rộng tài liệu, thêm ví dụ hoặc bổ sung giá trị mặc định tương thích.
- Thêm quan hệ mới không làm thay đổi ý nghĩa các quan hệ cũ.

Tuy vậy, thêm enum value hoặc trường response vẫn có thể phá client được sinh code với cấu hình strict. Vì vậy, cần biết cách các client hiện tại parse dữ liệu trước khi kết luận một thay đổi là an toàn.

### 5.2. Những thay đổi thường phá vỡ tương thích

- Xóa hoặc đổi tên trường đang được sử dụng.
- Đổi kiểu dữ liệu hoặc định dạng.
- Chuyển trường optional thành required mà không có default hoặc thời gian chuyển tiếp.
- Thu hẹp enum hoặc phạm vi giá trị hợp lệ.
- Đổi cách diễn giải giá trị hoặc đơn vị đo.
- Thay đổi quy tắc phân quyền khiến client hiện tại mất quyền.
- Đổi cấu trúc resource trong response hoặc event mà không hỗ trợ phiên bản cũ.
- Đổi hành vi mặc định khiến cùng request tạo ra kết quả khác trước.

Ví dụ, nếu **cpu** trước đây được hiểu là số millicore nhưng phiên bản mới coi là số core, cùng payload **cpu: 500** có thể mang ý nghĩa khác nhau một nghìn lần. Schema phải biểu diễn đơn vị rõ ràng hoặc tạo trường mới và chuyển đổi có kiểm soát.

## 6. Chiến lược phiên bản hóa schema

Có nhiều cách gắn phiên bản vào schema. Lựa chọn nên phù hợp với cách IDP quản lý tài nguyên và API.

### 6.1. Phiên bản trong trường apiVersion

Một mô hình resource có thể khai báo group và version:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  id: svc-01J8M7K4Q2
  name: order-service
spec:
  ownerTeamId: team-commerce
  description: Service quan ly don hang
~~~

Khi schema phát triển theo hướng không tương thích, nền tảng có thể hỗ trợ phiên bản mới:

~~~yaml
apiVersion: platform.example/v2
kind: Service
metadata:
  id: svc-01J8M7K4Q2
  name: order-service
spec:
  ownership:
    teamId: team-commerce
    serviceTier: critical
  description: Service quan ly don hang
~~~

Trường apiVersion cho biết schema mà payload tuân theo. Cùng một resource logic có thể được biểu diễn ở nhiều version trong giai đoạn chuyển đổi. Nền tảng cần định nghĩa phiên bản nào được nhận khi ghi, phiên bản nào được trả về khi đọc và cách chuyển đổi giữa chúng.

### 6.2. Phiên bản major/minor/patch

Với schema hoặc package được phát hành độc lập, có thể dùng Semantic Versioning:

- **Major:** thay đổi không tương thích.
- **Minor:** bổ sung chức năng theo cách tương thích.
- **Patch:** sửa lỗi hoặc làm rõ định nghĩa mà không đổi hợp đồng.

Ví dụ 2.3.1 biểu thị major 2, minor 3, patch 1. Tuy nhiên, Semantic Versioning chỉ có ý nghĩa khi tổ chức định nghĩa rõ thế nào là breaking change cho schema. Một minor version không nên âm thầm đổi semantics hoặc bắt client phải gửi trường mới.

Với resource API dùng dạng v1, v2, nhiều tổ chức chỉ công khai major version trong URL hoặc apiVersion và quản lý thay đổi tương thích bên trong. Điều quan trọng là chính sách phát hành nhất quán, không phải bắt buộc dùng một định dạng số cụ thể.

### 6.3. Schema registry hoặc kho hợp đồng

Với event và API có nhiều producer/consumer, một schema registry hoặc kho hợp đồng có thể lưu:

- Tên schema và loại payload.
- Phiên bản, trạng thái và chủ sở hữu.
- Schema đầy đủ và tài liệu semantics.
- Chính sách compatibility được áp dụng.
- Các consumer hoặc producer đã đăng ký.
- Lịch sử thay đổi, kiểm tra và thời hạn deprecation.

Registry giúp pipeline kiểm tra schema mới trước khi phát hành và giúp nhóm tích hợp tìm phiên bản được hỗ trợ. Nó không tự giải quyết compatibility; quy tắc và test vẫn cần được thiết kế đúng.

## 7. Chiến lược tương thích cho reader và writer

Một trong những nguồn gây lỗi phổ biến là nhiều phiên bản client cùng hoạt động trong một thời gian. Ví dụ, portal đã nâng cấp nhưng CLI cũ vẫn được sử dụng; controller mới đã triển khai ở một cluster nhưng worker cũ còn xử lý queue; một integration bên ngoài chỉ nâng cấp theo lịch riêng.

Khi thiết kế schema, cần xem xét cả reader và writer:

- Reader mới phải đọc được bản ghi cũ hoặc có bước chuyển đổi trước khi đọc.
- Reader cũ có thể gặp trường mới và cần bỏ qua trường lạ nếu hợp đồng cho phép.
- Writer cũ không nên xóa trường mới khi cập nhật object.
- Writer mới không nên gửi giá trị mà server cũ không hiểu trong giai đoạn rolling deployment.
- Event consumer phải chịu được event trùng, trường mới và các phiên bản được hỗ trợ.

### 7.1. Partial update thay vì replace toàn bộ object

Giả sử client cũ đọc một resource có các trường name, owner và dataClassification. Client cũ chỉ hiểu name và owner. Nếu nó gửi lại toàn bộ object với thao tác replace, trường dataClassification có thể bị xóa.

Một số cách giảm rủi ro:

- Dùng PATCH hoặc thao tác cập nhật trường cụ thể.
- Hỗ trợ field mask để client khai báo chính xác trường muốn thay đổi.
- Dùng optimistic concurrency với resource version hoặc ETag.
- Từ chối replace từ client cũ nếu payload có thể làm mất trường không biết.
- Giữ nguyên trường không được gửi theo quy tắc merge được công bố.

Ví dụ một request có field mask:

~~~json
{
  "resourceId": "svc-01J8M7K4Q2",
  "updateMask": ["spec.description"],
  "resource": {
    "spec": {
      "description": "Order processing API"
    }
  }
}
~~~

Request này biểu thị ý định thay đổi description. API cần quy định rõ hành vi với trường bị bỏ qua, trường null và trường có giá trị rỗng; ba trạng thái này không phải lúc nào cũng tương đương.

### 7.2. Optimistic concurrency

Hai client có thể đọc cùng một resource rồi cập nhật gần như đồng thời. Nếu client thứ hai ghi đè snapshot cũ, thay đổi của client thứ nhất có thể bị mất.

Một trường resourceVersion, ETag hoặc revision có thể giúp phát hiện xung đột:

~~~http
PATCH /platform/v1/resources/res-order-db
If-Match: "revision-17"
Content-Type: application/merge-patch+json
~~~

Nếu resource đã chuyển sang revision khác, server có thể trả 409 Conflict hoặc 412 Precondition Failed để client đọc lại, hợp nhất thay đổi và gửi lại. Không nên tự động retry vô hạn với snapshot cũ.

## 8. Migration schema theo mô hình expand-contract

Khi thay đổi không thể thực hiện chỉ bằng cách thêm trường tương thích, mô hình expand-contract giúp chuyển đổi dần mà không buộc mọi consumer nâng cấp cùng lúc.

Quy trình gồm hai pha lớn:

- **Expand:** mở rộng schema và hệ thống để cùng hỗ trợ cấu trúc cũ lẫn mới.
- **Contract:** sau khi consumer và dữ liệu đã chuyển xong, loại bỏ cấu trúc cũ.

Ví dụ, resource hiện lưu owner dạng chuỗi. Mô hình mới muốn dùng object ownership chứa team ID và service tier.

### 8.1. Giai đoạn expand

1. Thêm trường ownership dạng tùy chọn.
2. Cho phép server đọc cả owner cũ và ownership mới.
3. Khi ghi, có thể tạm thời cập nhật cả hai trường theo một quy tắc thống nhất.
4. Cập nhật API, portal và controller để ưu tiên đọc ownership, nhưng vẫn có fallback sang owner.
5. Backfill dữ liệu cũ sang cấu trúc mới.
6. Theo dõi tỷ lệ bản ghi đã chuyển và các client còn gửi trường cũ.

Ví dụ trong giai đoạn chuyển tiếp:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  id: svc-order
  name: order-service
spec:
  owner: team-commerce
  ownership:
    teamId: team-commerce
    serviceTier: standard
~~~

### 8.2. Giai đoạn chuyển đổi consumer

Các client được nâng cấp theo thứ tự phù hợp. Client mới đọc ownership; server vẫn nhận owner cũ trong thời hạn đã công bố. Consumer được đo lường để biết ai còn dùng trường cũ. Các nhóm cần có hướng dẫn sửa và môi trường thử nghiệm.

Không nên xóa trường cũ chỉ vì client chính đã nâng cấp. Cần kiểm tra CLI, automation, integration, báo cáo và script nội bộ có thể không xuất hiện trong telemetry của API.

### 8.3. Giai đoạn contract

Khi đã xác nhận không còn consumer hợp lệ dùng trường cũ:

1. Ngừng ghi trường owner cũ.
2. Công bố thời hạn ngừng đọc trường cũ.
3. Chuyển các bản ghi còn sót hoặc đánh dấu cần xử lý.
4. Loại bỏ fallback và validation cũ trong phiên bản API mới hoặc sau mốc deprecation.
5. Theo dõi lỗi sau khi ngừng hỗ trợ và duy trì phương án khôi phục trong thời gian phù hợp.

Contract không nên diễn ra khi vẫn còn consumer quan trọng phụ thuộc schema cũ hoặc khi dữ liệu chưa được kiểm tra đầy đủ.

~~~mermaid
flowchart TD
    A["Schema cũ: owner"] --> B["Expand: thêm ownership"]
    B --> C["Server đọc cả cũ và mới"]
    C --> D["Backfill dữ liệu và dual-write có kiểm soát"]
    D --> E["Nâng cấp portal, CLI, controller và integrations"]
    E --> F{"Còn consumer dùng owner cũ?"}
    F -- "Có" --> E
    F -- "Không" --> G["Thông báo deprecation và ngừng ghi owner"]
    G --> H["Contract: loại bỏ fallback và trường cũ"]
    H --> I["Theo dõi và xác nhận schema mới"]
~~~

## 9. Chuyển đổi dữ liệu và bảo toàn lịch sử

Migration không chỉ là đổi định nghĩa schema. Dữ liệu hiện có cần được chuyển đổi sao cho không mất thông tin, không tạo trạng thái sai và có thể truy vết.

Một migration an toàn cần:

- **Có kế hoạch mapping:** xác định trường cũ tương ứng với trường mới và cách xử lý giá trị thiếu.
- **Idempotent:** chạy lại không tạo bản ghi trùng hoặc làm dữ liệu sai thêm.
- **Có checkpoint:** lưu tiến độ để tiếp tục sau lỗi.
- **Có log và metrics:** ghi số bản ghi đã đọc, chuyển, bỏ qua và thất bại.
- **Có kiểm tra sau chuyển đổi:** so sánh số lượng, checksum hoặc quy tắc nghiệp vụ.
- **Có xử lý dữ liệu không hợp lệ:** đưa vào hàng đợi cần xem xét, không tự đoán giá trị.
- **Có phương án rollback hoặc roll-forward:** hiểu rõ điều gì có thể khôi phục và điều gì không.

Ví dụ migration:

~~~sql
UPDATE service_resource
SET ownership_team_id = owner
WHERE ownership_team_id IS NULL
  AND owner IS NOT NULL;
~~~

Đây chỉ là ví dụ cho mapping đơn giản. Trong thực tế, cần xác minh owner có đúng là team ID hay có thể là email, slug cũ hoặc tên hiển thị. Nếu dữ liệu có nhiều dạng, migration cần bảng mapping được xác nhận và báo cáo những bản ghi không thể chuyển tự động.

### 9.1. Giữ lại lịch sử schema và dữ liệu

Với đối tượng nền tảng có giá trị kiểm toán, không nên chỉ giữ snapshot mới nhất. Lịch sử có thể cần cho:

- Điều tra vì sao một resource được cấp phát theo cấu hình cũ.
- Xác định client nào đã thay đổi owner hoặc policy.
- Khôi phục trạng thái trước một lần cập nhật lỗi.
- Đối chiếu sự kiện với dữ liệu tại thời điểm phát sinh.
- Chứng minh một quyết định phê duyệt đã dựa trên thông tin nào.

Có thể lưu audit event, revision history hoặc snapshot tùy nhu cầu. Cần xác định thời gian lưu, quyền truy cập và dữ liệu nhạy cảm nào phải loại bỏ hoặc che giấu.

### 9.2. Rollback không phải lúc nào cũng đơn giản

Sau khi client mới bắt đầu ghi dữ liệu chỉ schema mới hiểu, rollback ứng dụng về phiên bản cũ có thể khiến client cũ không đọc được dữ liệu vừa tạo. Vì vậy, trước khi contract, cần giữ khả năng đọc dữ liệu cũ và mới trong thời gian triển khai.

Nếu migration đã xóa hoặc biến đổi thông tin không thể đảo ngược, rollback có thể không khả thi. Khi đó, cần backup, kiểm tra khôi phục và phương án roll-forward đã chuẩn bị trước.

## 10. Phiên bản hóa API và thời gian deprecation

Schema và API thường cần chính sách vòng đời phiên bản rõ ràng:

1. **Experimental:** dùng thử để xác nhận thiết kế; có thể thay đổi nhanh, không cam kết tương thích dài hạn.
2. **Beta:** hợp đồng đã tương đối ổn định, nhưng còn giới hạn phạm vi và có thể cần điều chỉnh.
3. **Stable:** phiên bản được hỗ trợ theo chính sách tương thích đã công bố.
4. **Deprecated:** vẫn hoạt động trong thời gian chuyển đổi nhưng không khuyến nghị dùng mới.
5. **Retired:** đã ngừng phục vụ sau mốc thông báo.

Mỗi phiên bản nên có ngày phát hành, chủ sở hữu, trạng thái, tài liệu, thay đổi tương thích và đường dẫn nâng cấp. Nếu hỗ trợ nhiều major version, cần công bố thời gian duy trì song song và tiêu chí ngừng phiên bản cũ.

### 10.1. Chính sách deprecation

Khi ngừng một trường hoặc API:

- Công bố lý do và vấn đề được giải quyết.
- Nêu phiên bản thay thế và hướng dẫn chuyển đổi.
- Ghi rõ ngày bắt đầu deprecation và ngày dự kiến retirement.
- Đánh dấu trường/API cũ trong schema và tài liệu.
- Thêm warning hoặc telemetry để nhận diện consumer còn sử dụng.
- Gửi thông báo tới owner của các consumer đã biết.
- Có kênh hỗ trợ migration và cách xin gia hạn ngoại lệ.

Không nên chỉ xóa endpoint vì đã phát hành phiên bản mới. Nhiều tích hợp nội bộ có chu kỳ nâng cấp chậm và có thể không thuộc quyền triển khai của đội IDP.

## 11. Phiên bản hóa event và message

Event là hợp đồng giữa producer và consumer không nhất thiết được triển khai cùng lúc. Một event ResourceProvisioned có thể được tiêu thụ bởi inventory service, audit pipeline, notification service và hệ thống chi phí. Thêm trường hoặc đổi semantics có thể ảnh hưởng từng consumer theo cách khác nhau.

Một event envelope nên phân biệt metadata chung với payload nghiệp vụ:

~~~json
{
  "eventId": "evt-01J9A2B3",
  "eventType": "platform.resource.provisioned",
  "schemaVersion": "2",
  "occurredAt": "2026-11-15T08:30:00Z",
  "producer": "resource-controller",
  "subject": "res-order-db",
  "data": {
    "resourceId": "res-order-db",
    "resourceType": "managed-postgresql",
    "environmentId": "env-production",
    "providerReference": "cloud-a/instance/order-db"
  }
}
~~~

schemaVersion ở đây là phiên bản payload của event type. Nó không phải version của resource instance hay API endpoint. Consumer cần biết phiên bản nào được hỗ trợ và xử lý event không nhận diện theo chính sách.

### 11.1. Quy tắc tương thích cho event

- Thêm trường optional thường ít rủi ro nếu consumer bỏ qua trường lạ.
- Thêm enum value có thể làm consumer strict fail; cần kiểm tra cách parse.
- Xóa hoặc đổi tên trường cần event version mới hoặc giai đoạn dual-field.
- Đổi ngữ nghĩa event nên dùng event type hoặc version mới.
- Consumer phải xử lý duplicate event bằng event ID hoặc idempotency key.
- Consumer cần chấp nhận event đến trễ hoặc sai thứ tự nếu hệ thống phân tán có thể tạo ra tình huống đó.

Nếu cần hỗ trợ nhiều schema, producer có thể phát event theo phiên bản cũ trong thời gian chuyển đổi hoặc phát một event mới cùng event cũ với quy tắc tránh xử lý trùng. Cách làm cụ thể cần cân nhắc chi phí, thứ tự và tính nhất quán.

### 11.2. Upcasting và downcasting

**Upcasting** chuyển dữ liệu cũ sang biểu diễn mới khi đọc. Ví dụ, resource v1 có owner dạng chuỗi được chuyển thành ownership.teamId trong bộ đọc mới.

**Downcasting** chuyển biểu diễn mới sang dạng cũ để phục vụ consumer cũ. Downcast có thể mất thông tin nếu schema mới có trường mà schema cũ không thể biểu diễn. Vì vậy, cần xác định trường nào có thể bỏ qua, trường nào bắt buộc giữ và khi nào từ chối downcast.

Không nên coi conversion là phép biến đổi luôn đảo ngược được. Nếu schema v2 chứa serviceTier nhưng v1 không có khái niệm tương ứng, chuyển v2 về v1 có thể phải bỏ trường đó. Client đọc v1 sau đó ghi lại object có thể làm mất giá trị. Đây là lý do cần kiểm soát writer và tránh replace toàn bộ object.

## 12. Hỗ trợ nhiều phiên bản trong API và storage

IDP có thể chọn một trong một số cách triển khai:

| Cách tiếp cận | Mô tả | Ưu điểm | Cân nhắc |
|---|---|---|---|
| Lưu mỗi phiên bản riêng | Mỗi object được lưu theo schema version đã tạo | Giữ nguyên payload gốc | Truy vấn và logic nghiệp vụ phải xử lý nhiều dạng |
| Lưu canonical model | Chuyển dữ liệu đầu vào về một mô hình nội bộ chuẩn | Logic lõi đơn giản hơn | Cần conversion và có thể mất thông tin không biểu diễn được |
| Versioned API với adapter | API version khác nhau chuyển về cùng domain model | Client nâng cấp độc lập | Adapter cần test và có vòng đời hỗ trợ |
| Migration đồng loạt | Chuyển toàn bộ dữ liệu sang schema mới tại một thời điểm | Giảm số dạng dữ liệu sau migration | Khó triển khai khi dữ liệu lớn hoặc hệ thống không thể dừng |
| Lazy migration | Chuyển từng bản ghi khi đọc hoặc cập nhật | Tránh một đợt migration lớn | Cần hỗ trợ song song và theo dõi tiến độ |

Một mô hình thường dùng là API versioned ở biên, canonical domain model bên trong và storage migration theo từng bước. Tuy nhiên, canonical model phải giữ đủ thông tin cần thiết để không làm mất ý nghĩa của phiên bản gốc.

~~~mermaid
flowchart LR
    C1["Client v1"] --> A1["Adapter v1"]
    C2["Client v2"] --> A2["Adapter v2"]
    A1 --> D["Canonical domain model"]
    A2 --> D
    D --> P["Persistence layer"]
    D --> E["Event mapper"]
    E --> R1["Event schema v1"]
    E --> R2["Event schema v2"]
~~~

Sơ đồ thể hiện một lựa chọn kiến trúc. Nếu các phiên bản không thể biểu diễn cùng một domain model mà không mất dữ liệu, có thể cần lưu phiên bản gốc hoặc giữ phần mở rộng có namespace.

## 13. Kiểm thử tương thích trước khi phát hành

Kiểm thử schema cần được đưa vào pipeline phát triển. Mục tiêu là phát hiện breaking change trước khi thay đổi tới người dùng hoặc consumer.

Các lớp kiểm thử thường gồm:

- **Schema validation:** dữ liệu mẫu hợp lệ phải qua; dữ liệu sai kiểu hoặc thiếu trường bắt buộc phải bị từ chối.
- **Compatibility check:** so sánh schema mới với phiên bản đã phát hành theo policy backward/forward/full.
- **Golden fixtures:** giữ các payload thực tế đã ẩn dữ liệu nhạy cảm để kiểm tra reader mới.
- **Consumer-driven contract tests:** consumer công bố cách nó dùng API/event; producer kiểm tra thay đổi có phá các hợp đồng đó không.
- **Migration tests:** chạy migration trên dữ liệu đại diện, đo số bản ghi chuyển thành công và xác minh kết quả.
- **Round-trip tests:** chuyển đổi v1 sang canonical rồi trở lại v1 để kiểm tra phần dữ liệu có thể bảo toàn.
- **Concurrency tests:** xác minh update conflict, field mask và resource revision.
- **Event replay tests:** phát lại event cũ qua consumer mới và kiểm tra xử lý duplicate, out-of-order.

Một số kiểm tra cần được tự động chặn merge hoặc release nếu phát hiện breaking change không có kế hoạch migration. Với thay đổi có chủ đích, ngoại lệ cần có owner, danh sách consumer ảnh hưởng, phiên bản thay thế và thời hạn chuyển đổi.

### 13.1. Ma trận kiểm thử reader-writer

Giả sử IDP hỗ trợ schema v1 và v2 trong một giai đoạn:

| Writer | Reader | Kết quả cần xác minh |
|---|---|---|
| v1 | v1 | Hành vi hiện tại giữ nguyên |
| v1 | v2 | Reader mới chuyển đổi hoặc đọc được dữ liệu cũ |
| v2 | v2 | Hành vi mới hoạt động |
| v2 | v1 | Chỉ hỗ trợ nếu có downcast an toàn và không mất dữ liệu cần thiết |
| v1 writer cập nhật object v2 | storage v2 | Trường mới không bị xóa ngoài ý muốn |
| Event producer v2 | consumer v1 | Consumer cũ bỏ qua trường mới hoặc nhận event tương thích |

Không phải mọi tổ hợp đều phải được hỗ trợ. Nhưng tổ hợp nào không hỗ trợ cần được ngăn bằng version negotiation, routing hoặc kiểm tra phía server thay vì để lỗi xảy ra âm thầm.

## 14. Quản lý version trong resource model của IDP

Với resource model, ngoài schema version, một số trường runtime giúp kiểm soát cập nhật:

- **apiVersion:** phiên bản schema mà object được biểu diễn.
- **generation:** số thế hệ của cấu hình mong muốn, tăng khi spec thay đổi.
- **resourceVersion hoặc ETag:** token dùng phát hiện cập nhật đồng thời.
- **observedGeneration:** thế hệ mà controller đã quan sát và xử lý.
- **status:** trạng thái thực tế hoặc kết quả xử lý.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: Resource
metadata:
  id: res-order-db
  name: order-db-production
  generation: 8
  resourceVersion: "rev-42"
spec:
  engine: postgresql
  engineVersion: "16"
  backupPolicy: standard
status:
  observedGeneration: 8
  phase: Ready
~~~

generation cho biết cấu hình mong muốn đã thay đổi đến thế hệ nào; observedGeneration cho biết controller đã xử lý tới đâu. resourceVersion giúp kiểm soát cập nhật đồng thời. Các trường này không thay thế schema version.

Nếu apiVersion thay đổi từ v1 sang v2 nhưng nội dung mong muốn không đổi, generation không nhất thiết phải tăng. Nếu spec thay đổi trong cùng schema version, generation thường tăng. Quy tắc cụ thể cần nhất quán trong API và controller.

## 15. Ví dụ: thay đổi schema resource database

Giả sử ban đầu database resource có cấu trúc:

~~~yaml
apiVersion: platform.example/v1
kind: Database
metadata:
  id: db-order
spec:
  engine: postgresql
  version: "15"
  owner: team-commerce
~~~

IDP cần bổ sung thông tin backup và phân loại dữ liệu. Một thay đổi tương thích có thể thêm trường optional:

~~~yaml
apiVersion: platform.example/v1
kind: Database
metadata:
  id: db-order
spec:
  engine: postgresql
  version: "15"
  owner: team-commerce
  backup:
    enabled: true
    retentionDays: 14
  dataClassification: internal
~~~

Nếu client cũ chỉ đọc engine, version và owner, nó vẫn có thể hoạt động nếu bỏ qua trường lạ và không replace object làm mất trường mới. Server có thể áp dụng default backup policy cho bản ghi cũ, nhưng phải công bố rõ default và kiểm tra dữ liệu trước khi áp dụng.

Sau đó, đội nền tảng muốn thay owner bằng object ownership để hỗ trợ nhiều vai trò:

~~~yaml
apiVersion: platform.example/v2
kind: Database
metadata:
  id: db-order
spec:
  engine: postgresql
  engineVersion: "15"
  ownership:
    teamId: team-commerce
    operationalTeamId: team-data-platform
  backup:
    enabled: true
    retentionDays: 14
  dataClassification: internal
~~~

Đây là thay đổi cấu trúc có thể phá vỡ client v1. Quy trình an toàn là phát hành v2 cùng conversion, giữ v1 trong giai đoạn deprecation, chuyển consumer và dữ liệu, theo dõi usage, rồi mới ngừng v1. Nếu v1 vẫn cần được hỗ trợ, adapter có thể ánh xạ ownership.teamId về owner; tuy nhiên, vai trò operationalTeamId không có trường tương ứng trong v1 và không thể được bảo toàn khi downcast.

Ví dụ cho thấy việc thêm trường có thể tương thích, còn thay đổi cấu trúc và ngữ nghĩa cần có phiên bản mới hoặc một lộ trình chuyển đổi.

## 16. Quản trị phiên bản và trách nhiệm

Mỗi schema hoặc API version cần một chủ sở hữu chịu trách nhiệm về hợp đồng, compatibility policy, migration và thông báo. Các vai trò có thể gồm:

| Vai trò | Trách nhiệm |
|---|---|
| Schema owner | Duy trì định nghĩa, semantics, validation và lịch sử phiên bản |
| API owner | Quản lý endpoint, versioning, authentication và thời hạn hỗ trợ |
| Producer owner | Đảm bảo dữ liệu hoặc event phát ra tuân thủ schema |
| Consumer owner | Nâng cấp client, kiểm tra tương thích và theo dõi deprecation |
| Data/platform operator | Chạy migration, backup, monitoring và phục hồi |
| Security/governance | Đánh giá tác động tới dữ liệu, quyền truy cập và audit |

Một quy trình thay đổi schema nên có đề xuất, đánh giá tác động, compatibility check, kế hoạch migration, thông báo, rollout và xác nhận sau phát hành. Các thay đổi khẩn cấp vì lỗ hổng hoặc lỗi dữ liệu vẫn cần được ghi lại và có kế hoạch xử lý consumer bị ảnh hưởng.

## 17. Chỉ số theo dõi sức khỏe schema

Đội nền tảng có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Số API/schema version đang được sử dụng | Đo mức độ phân mảnh và chi phí duy trì |
| Số consumer còn dùng version deprecated | Xác định tiến độ migration |
| Tỷ lệ consumer đã xác nhận tương thích | Đánh giá mức sẵn sàng cho contract |
| Tỷ lệ bản ghi đã được backfill | Theo dõi tiến độ chuyển dữ liệu |
| Số lỗi validation theo version | Phát hiện thay đổi gây lỗi hoặc dữ liệu không chuẩn |
| Số lần compatibility check thất bại | Phát hiện breaking change trước release |
| Tỷ lệ event bị dead-letter theo schema version | Theo dõi lỗi tương thích giữa producer và consumer |
| Số trường legacy còn được ghi | Xác định có thể ngừng dual-write hay chưa |
| Thời gian từ deprecation đến retirement | Đánh giá khả năng nâng cấp của hệ sinh thái |

Các chỉ số nên được phân tách theo consumer và loại dữ liệu. Một API version có thể ít request nhưng vẫn được dùng bởi một integration quan trọng; số lượt gọi thấp không tự động chứng minh có thể ngừng hỗ trợ.

## 18. Những lỗi thường gặp khi phát triển schema

- **Đổi tên trường ngay trong một lần release:** client cũ không tìm thấy trường. Dùng alias, dual-read/dual-write hoặc phiên bản mới.
- **Thêm trường required mà không có default:** bản ghi cũ và client cũ không đáp ứng được validation mới.
- **Coi enum là tập giá trị đóng trong mọi consumer:** giá trị mới có thể làm parser strict dừng hoạt động.
- **Thay đổi ngữ nghĩa nhưng giữ nguyên tên:** client vẫn chạy nhưng diễn giải dữ liệu sai.
- **Dùng replace toàn bộ object từ client cũ:** trường mới bị xóa khi client gửi snapshot không biết các trường đó.
- **Nâng cấp producer trước khi consumer sẵn sàng:** event mới hoặc payload mới làm consumer cũ lỗi.
- **Migration không idempotent:** chạy lại sau lỗi tạo dữ liệu trùng hoặc chuyển đổi nhiều lần.
- **Không có kế hoạch rollback:** ứng dụng được rollback nhưng dữ liệu đã chuyển sang dạng cũ không đọc được.
- **Giữ quá nhiều version vô thời hạn:** tăng chi phí test, vận hành, tài liệu và hỗ trợ.
- **Xóa version mà không đo consumer:** tích hợp ít hoạt động có thể vẫn phụ thuộc vào hợp đồng cũ.

## 19. Quy trình thực hành cho một thay đổi schema

Trước khi phát hành một thay đổi mô hình, đội IDP có thể thực hiện:

1. Xác định lớp hợp đồng bị thay đổi: resource schema, API, event, template hay persistence.
2. Mô tả vấn đề và lý do thay đổi, bao gồm ngữ nghĩa trường mới.
3. Liệt kê producer, reader, writer, consumer và dữ liệu hiện có bị ảnh hưởng.
4. Phân loại thay đổi: additive, compatible, behavior change hoặc breaking.
5. Chọn versioning strategy và xác định các tổ hợp version cần hỗ trợ.
6. Viết migration, conversion và quy tắc xử lý dữ liệu thiếu hoặc không hợp lệ.
7. Thêm schema validation, compatibility tests, fixtures và consumer contract tests.
8. Triển khai expand trước, nâng cấp consumer theo từng nhóm và quan sát lỗi.
9. Backfill, xác minh dữ liệu và theo dõi consumer còn dùng trường cũ.
10. Công bố deprecation, thời hạn retirement và hướng dẫn nâng cấp.
11. Thực hiện contract khi đủ điều kiện, sau đó xác nhận metrics và khả năng phục hồi.

Một thay đổi chỉ nên được coi là hoàn tất khi schema mới được triển khai, dữ liệu đã được chuyển hoặc có chiến lược đọc tương thích, consumer cần thiết đã nâng cấp và tài liệu đã phản ánh trạng thái hỗ trợ thực tế.

## 20. Kết luận

Phiên bản hóa schema giúp IDP quản lý cấu trúc và ngữ nghĩa dữ liệu qua thời gian. Để bảo toàn tương thích, cần phân biệt schema, API, resource generation, template và event version; đánh giá cả reader lẫn writer; hiểu rõ backward, forward và full compatibility; và nhận diện thay đổi phá vỡ trước khi phát hành.

Với các thay đổi có ảnh hưởng rộng, chiến lược expand-contract, migration idempotent, conversion có kiểm soát, deprecation minh bạch và kiểm thử hợp đồng giúp nhiều phiên bản client cùng tồn tại trong giai đoạn chuyển đổi. Khi có chủ sở hữu, metrics và quy trình release rõ ràng, resource model có thể phát triển theo nhu cầu của nền tảng mà vẫn giữ dữ liệu nhất quán và trải nghiệm self-service đáng tin cậy.
