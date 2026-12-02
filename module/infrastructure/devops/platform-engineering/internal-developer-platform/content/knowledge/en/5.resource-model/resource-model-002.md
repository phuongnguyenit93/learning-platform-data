# Thiết kế định danh ổn định và quan hệ giữa các đối tượng nền tảng

Trong một **Internal Developer Platform (IDP)**, lập trình viên có thể tự tạo dịch vụ từ template, yêu cầu cơ sở dữ liệu qua self-service API, triển khai lên các môi trường theo golden path và tìm mọi thông tin liên quan trong service catalog. Các thao tác đó chỉ liên kết được với nhau khi nền tảng biết **đối tượng nào là đối tượng nào**, **mối quan hệ giữa chúng mang ý nghĩa gì** và **điều gì phải tiếp tục đúng sau khi tên, repository, cluster hoặc cấu hình thay đổi**.

Bài học thuộc chương **Mô hình tài nguyên** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Trọng tâm là thiết kế **định danh ổn định** và **quan hệ có kiểu** giữa hệ thống, dịch vụ, thành phần phần mềm, tài nguyên và môi trường. Những quyết định này trực tiếp ảnh hưởng đến API, catalog, quy trình cấp phát, phân quyền, vận hành và cách đo trải nghiệm nhà phát triển. Đây là một thiết kế tham khảo cho IDP nội bộ, không phải định dạng bắt buộc của Backstage, Kubernetes hoặc một nhà cung cấp cloud.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác nhau giữa **ID bất biến**, **tên hiển thị**, **slug**, **alias**, **revision** và **ID thể hiện**.
2. Chọn phạm vi duy nhất, quy tắc cấp ID và cách tham chiếu để đối tượng không mất danh tính khi đổi tên hoặc chuyển nơi chạy.
3. Thiết kế các quan hệ **thuộc về**, **hiện thực bởi**, **phụ thuộc**, **triển khai tại**, **liên kết tới** với hướng và bội số rõ ràng.
4. Đề xuất ràng buộc chống tham chiếu sai, vòng lặp không hợp lệ, trùng lặp tài nguyên và kết nối chéo môi trường.
5. Thiết kế API, cơ chế đồng bộ trạng thái và quy trình đổi tên/xóa an toàn dựa trên các định danh, quan hệ đó.
6. Kiểm tra mô hình qua các tình huống cụ thể: tạo lại yêu cầu, chuyển repository, thay cluster, tách service và dừng tài nguyên.

## 2. Tại sao tên và vị trí không đủ để làm định danh?

Xét một nền tảng có dịch vụ đặt chỗ **booking**:

- Repository ban đầu là <code>rental-app/booking</code>, sau được chuyển thành <code>rental-platform/reservations</code>.
- Tên hiển thị trên portal đổi từ “Booking API” thành “Reservations API”.
- Workload staging chuyển từ cluster <code>dev-east-1</code> sang cluster <code>shared-staging</code>.
- Cơ sở dữ liệu được nâng cấp và cấp phát lại với tên instance mới.
- Nhiều pipeline, dashboard, cảnh báo và chính sách vẫn cần tìm đúng dịch vụ ấy.

Nếu hệ thống dùng URL repository, tên hiển thị hoặc tên cluster làm khóa chính, mỗi thay đổi sẽ kéo theo cập nhật dây chuyền; một vài liên kết dễ bị bỏ sót. Tệ hơn, việc tạo một đối tượng mới có tên cũ có thể khiến tham chiếu lịch sử trỏ nhầm.

**Nguyên tắc thiết kế:** danh tính của đối tượng được quyết định bởi **đối tượng logic mà nền tảng quản lý**, không phải vị trí hiện tại hay nhãn mà con người nhìn thấy.

Giả sử ID được cấp một lần:

~~~text
ID dịch vụ:         8e03b2d6-a452-4c5a-951b-b25a4b7e10af  (không đổi)
Tên hiển thị cũ:   Booking API
Tên hiển thị mới:  Reservations API
Slug cũ:           booking
Slug mới:          reservations
Repository cũ:     rental-app/booking
Repository mới:    rental-platform/reservations
~~~

Các bản ghi quan hệ vẫn trỏ đến **ID dịch vụ không đổi**. Slug cũ có thể được giữ như alias để chuyển hướng hoặc xử lý tương thích. Như vậy việc đổi tên không làm phát sinh một dịch vụ mới về mặt nghiệp vụ.

### 2.1. Bộ từ vựng định danh

| Thuật ngữ | Ý nghĩa | Có nên đổi? | Ví dụ |
| --- | --- | --- | --- |
| **ID chuẩn/canonical ID** | Khóa định danh thực thể do nền tảng cấp | Thường không; không tái sử dụng | <code>8e03b2d6-...</code> |
| **Slug** | Tên kỹ thuật ngắn, dễ đọc, dùng trong URL hoặc manifest | Có thể đổi theo quy trình | <code>booking</code> |
| **Display name** | Nhãn hiển thị cho người dùng | Có thể đổi tự do hơn | “Booking API” |
| **Namespace/tenant** | Phạm vi phân biệt và kiểm soát đối tượng | Phụ thuộc chiến lược chuyển quyền | <code>org-rental</code> |
| **Qualified reference** | Tham chiếu có đủ phạm vi và loại đối tượng | Phụ thuộc trường nào cấu thành ref | <code>service:org-rental/booking</code> |
| **Alias** | Tên tham chiếu trước đây được giữ để tra cứu | Thêm khi rename, rút theo chính sách | <code>booking → reservations</code> |
| **Revision** | Phiên bản đặc tả, mã nguồn hoặc tạo tác | Thay đổi khi nội dung thay đổi | commit SHA, artifact digest |
| **Instance ID** | Định danh một lần cấp phát/triển khai cụ thể | Giữ ổn định trong vòng đời instance | ID database instance trên staging |

Đừng nhầm **revision** với **identity**: một service có thể có hàng trăm phiên bản nhưng vẫn là một service. Ngược lại, cùng một image có thể được chạy trong nhiều deployment khác nhau, với danh tính và trạng thái vận hành khác nhau.

## 3. Chọn phạm vi duy nhất và chiến lược tạo ID

### 3.1. Một ID duy nhất phải duy nhất trong phạm vi nào?

Trong IDP, hãy định nghĩa rõ ba cấp:

- **Tenant/organization**: biên quản trị, cách ly và phân quyền. Hai tenant có thể cùng có slug <code>booking</code>.
- **Loại đối tượng (kind)**: <code>System</code>, <code>Service</code>, <code>Component</code>, <code>Resource</code>, <code>Environment</code>, cùng các loại thể hiện như <code>Deployment</code> hoặc <code>ResourceInstance</code>.
- **ID của đối tượng**: chuỗi/UUID ổn định được cấp tại thời điểm đăng ký.

Một thiết kế thường dùng: **ID chuẩn là UUID duy nhất toàn cục trong registry**, còn slug duy nhất theo cặp hoặc bộ khóa <code>(tenant, kind, scope, slug)</code>. <code>scope</code> có thể là system cha hoặc service cha, tùy loại đối tượng. Việc dùng UUID không thay thế kiểm tra quyền theo tenant; ID là cách nhận diện, không phải bằng chứng cho phép truy cập.

Ví dụ:

| Đối tượng | ID chuẩn (minh họa) | Khóa tra cứu dễ đọc |
| --- | --- | --- |
| System đặt chỗ | <code>71d6f5e0-589c-4d58-9283-61683922bb08</code> | <code>system:org-rental/rental-core</code> |
| Service booking | <code>8e03b2d6-a452-4c5a-951b-b25a4b7e10af</code> | <code>service:org-rental/booking</code> |
| Component booking-api | <code>f2470380-6416-4ff9-865a-a472b6e5a765</code> | <code>component:org-rental/booking-api</code> |
| Resource logic booking-db | <code>bcbe4ce7-4106-4cff-96ae-f5932f11faf3</code> | <code>resource:org-rental/booking-db</code> |
| Environment staging | <code>9d7bdb19-9687-4de8-bbd4-847d9d4a806e</code> | <code>environment:org-rental/staging</code> |

Các UUID trong bảng là dữ liệu giả định. Chúng thể hiện **sự tách biệt giữa khóa bất biến và tham chiếu dễ đọc**, không phải yêu cầu phải sử dụng chính xác định dạng này.

### 3.2. UUID, ULID, ID tuần tự hay khóa tổng hợp?

| Cách cấp ID | Điểm mạnh | Giới hạn cần cân nhắc |
| --- | --- | --- |
| **UUID ngẫu nhiên (thường là UUIDv4)** | Ít phụ thuộc một bộ cấp ID trung tâm; khó trùng khi sinh đúng cách | Khó đọc, có chi phí lưu trữ/index |
| **UUID có thành phần thời gian (ví dụ UUIDv7)** | Hỗ trợ sắp xếp tương đối theo thời gian tạo, thuận lợi hơn cho một số chỉ mục | Cần thư viện triển khai đúng tiêu chuẩn, không dùng ID thay cho thời gian nghiệp vụ |
| **ULID** | Có thể sắp xếp theo thời gian, biểu diễn gọn dễ dùng | Cần cơ chế sinh hợp lệ; không mặc định đảm bảo tính tăng đơn điệu giữa mọi máy |
| **Số tăng tuần tự** | Dễ đọc, tối ưu lưu trữ | Khó cấp độc lập trên nhiều vùng; có thể làm lộ số lượng đối tượng |
| **Khóa tổng hợp từ tên** | Dễ hiểu khi xem manifest | Dễ đứt tham chiếu khi rename, chuyển system hoặc tenant |

Với IDP có nhiều API, pipeline và bộ điều khiển bất đồng bộ, **ID mờ (opaque), bất biến, được tạo tại server** là lựa chọn mặc định hữu ích. UUIDv4, UUIDv7 hay một định dạng khác đều có thể chấp nhận nếu quy ước và công cụ hỗ trợ nhất quán.

Không nhúng các thuộc tính **có khả năng thay đổi** như tên team, repository, cloud region hay môi trường hiện tại vào ID chuẩn. Có thể dùng tiền tố để thuận tiện quan sát (ví dụ <code>svc_</code>), nhưng tiền tố chỉ giúp nhận biết loại, không thay thế trường <code>kind</code> và kiểm tra schema.

### 3.3. Các bất biến nên bảo vệ

Một **bất biến (invariant)** là điều kiện phải luôn đúng sau mọi thao tác hợp lệ.

1. **ID không đổi** trong toàn bộ vòng đời đối tượng; rename không tạo ID mới.
2. **ID đã xóa không được cấp lại** cho đối tượng khác, kể cả sau khi dọn dữ liệu chi tiết.
3. **Một ID trỏ đúng một loại đối tượng**; không thay <code>Service</code> thành <code>Environment</code> bằng cách sửa trường.
4. **Các tên dễ đọc chỉ là khóa tra cứu thứ cấp**, có cơ chế phát hiện trùng và lưu lịch sử đổi tên.
5. **Mỗi tham chiếu được phân giải tới thực thể cụ thể**, không tự đoán từ chuỗi trùng tên.
6. **Ranh giới tenant và quyền truy cập** được kiểm tra trước khi trả kết quả hoặc tạo quan hệ.
7. **Không coi ID là bí mật**; URL chứa ID không tự cấp quyền cho người truy cập.

Đối với instance, ID gắn với **lần tồn tại**: nếu một database bị xóa và tạo lại, instance mới cần ID mới, dù dùng cùng slug và cùng resource logic. Điều này giúp nhật ký sự cố và dữ liệu kiểm toán không vô tình gộp hai lần cấp phát.

## 4. Thiết kế reference để máy và người đều dùng được

Một bản ghi catalog cần hai cách tham chiếu phục vụ hai ngữ cảnh:

- **ID chuẩn** để lưu quan hệ, kiểm soát toàn vẹn và gọi API chính xác.
- **Tên có phạm vi** để developer khai báo ý định trong template hoặc manifest, khi đối tượng liên quan chưa có UUID hoặc manifest cần dễ đọc.

Ví dụ cấu hình mang tính minh họa:

~~~yaml
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af # ID do registry cap
  tenant: org-rental
  slug: booking
  displayName: Booking API
spec:
  systemRef:
    kind: System
    id: 71d6f5e0-589c-4d58-9283-61683922bb08
  ownerRef:
    kind: Team
    name: team-rentals
  componentRefs:
    - kind: Component
      id: f2470380-6416-4ff9-865a-a472b6e5a765
  resourceRefs:
    - kind: Resource
      id: bcbe4ce7-4106-4cff-96ae-f5932f11faf3
~~~

Schema trên chỉ là **hợp đồng tham khảo**. Trong hệ thống thật, registry có thể cấp <code>metadata.id</code> khi tạo bản ghi; template ban đầu chỉ gửi <code>slug</code>, tenant và parent reference. Hệ thống sẽ phân giải sang ID trước khi ghi quan hệ. Không nên để mỗi developer tự đặt tùy ý ID của thực thể được hệ thống sở hữu.

### 4.1. Quy trình phân giải tên có phạm vi

Giả sử self-service API nhận <code>service:org-rental/booking</code>. Việc phân giải nên tuần tự:

1. Xác thực người gọi và tenant mà họ được phép truy cập.
2. Phân tích kind, tenant, scope và slug theo grammar đã công bố.
3. Tra cứu bản ghi đang hoạt động; nếu là alias thì tìm đích hợp lệ và có thể báo tên chuẩn hiện tại.
4. Kiểm tra quyền đọc hoặc sử dụng đối tượng đích.
5. Trả về ID chuẩn để lưu quan hệ; nếu không tìm thấy hoặc có xung đột thì trả lỗi rõ ràng.

Không nên tự động “lấy kết quả đầu tiên” khi tên trùng. API cần phản hồi phân biệt được **không tồn tại**, **không đủ quyền**, **tham chiếu mơ hồ** và **đã ngừng sử dụng**, tùy chính sách tránh lộ thông tin qua thông báo lỗi.

### 4.2. Quan hệ với environment và instance

Cần giữ riêng:

- <code>Resource</code> logic: yêu cầu một loại năng lực hạ tầng, có ID ổn định ở cấp định nghĩa.
- <code>ResourceInstance</code>: lần cấp phát cụ thể, mang ID khác, được gắn với environment và provider.
- <code>Component</code>: định nghĩa đơn vị phần mềm.
- <code>Deployment</code>: lần/bản triển khai thực tế của component trong một environment.

Ví dụ, resource <code>booking-db</code> có thể có hai instance: một ở staging, một ở production. Hai instance này không nên được nhận diện duy nhất chỉ bằng chuỗi <code>booking-db</code>. Tương tự, thay image digest của deployment không làm thay đổi ID của component.

## 5. Quan hệ có kiểu: cấu trúc của mô hình tài nguyên

Một **quan hệ có kiểu (typed relationship)** là cạnh nối hai đối tượng, mang ý nghĩa rõ ràng:

~~~text
nguồn (source) --[loại quan hệ]--> đích (target)
~~~

Mỗi loại cần công bố **kiểu nguồn**, **kiểu đích**, **hướng**, **bội số** (một hay nhiều), **quy tắc vòng đời**, **ranh giới tenant** và **quyền tạo/sửa**. Một trường chung như <code>relatedTo: [...]</code> chỉ đủ để làm liên kết hiển thị; nó không nói được quan hệ nào có tác động khi triển khai hoặc xóa.

### 5.1. Bộ quan hệ đề xuất

| Quan hệ theo chiều nguồn → đích | Bội số thường dùng | Ý nghĩa và quy tắc |
| --- | --- | --- |
| <code>Service → belongsTo → System</code> | Mỗi service có một system chính | Dùng để xác định phạm vi sở hữu; phụ thuộc ngoài system là quan hệ khác |
| <code>Service → implementedBy → Component</code> | Một service có thể có nhiều component | Không suy ra “mỗi container là một service” |
| <code>Service → dependsOn → Service</code> | Nhiều–nhiều | Mô tả phụ thuộc chức năng, có thể khác system |
| <code>Service → requires → Resource</code> | Một–nhiều hoặc nhiều–nhiều | Diễn đạt nhu cầu hạ tầng logic; cần làm rõ tài nguyên dùng chung |
| <code>ResourceInstance → instanceOf → Resource</code> | Nhiều instance về một resource logic | Lưu nguồn gốc yêu cầu cấp phát |
| <code>ResourceInstance → provisionedIn → Environment</code> | Một instance thuộc phạm vi vận hành được quy ước | Với resource đa vùng hoặc dùng chung, mô hình phạm vi phức tạp hơn |
| <code>Deployment → instanceOf → Component</code> | Nhiều deployment về một component | Phân biệt phần mềm logic với bản đang chạy |
| <code>Deployment → deployedIn → Environment</code> | Một deployment thuộc một environment logic | Không suy ra cluster hay region từ tên environment |
| <code>Deployment → bindsTo → ResourceInstance</code> | Nhiều–nhiều có kiểm soát | Đánh dấu instance thực tế mà workload dùng |
| <code>Service → ownedBy → Team</code> | Một owner chính, có thể thêm vai trò hỗ trợ | Dùng trong phân quyền, vận hành và escalation |

Các bội số trên là **chính sách thiết kế khởi đầu**, không phải chân lý của mọi tổ chức. Nếu một service thực sự thuộc nhiều nhóm sản phẩm, hãy mô hình hóa **system chính** và quan hệ **đóng góp/được sử dụng bởi** riêng; không dùng nhiều “owner chính” để né quyết định về trách nhiệm.

### 5.2. Ví dụ đồ thị đầy đủ

~~~mermaid
flowchart TD
  SYS["System: rental-core"] -->|"contains"| SVC["Service: booking"]
  TEAM["Team: team-rentals"] -->|"owns"| SVC
  SVC -->|"implementedBy"| API["Component: booking-api"]
  SVC -->|"requires"| DB["Resource: booking-db"]
  API -->|"hasDeployment"| DEP["Deployment: booking-api@staging"]
  DEP -->|"deployedIn"| ENV["Environment: staging"]
  DBI["ResourceInstance: booking-db@staging"] -->|"instanceOf"| DB
  DBI -->|"provisionedIn"| ENV
  DEP -->|"bindsTo"| DBI
~~~

Các nhãn <code>contains</code> và <code>hasDeployment</code> ở sơ đồ là **hướng xem đảo** của <code>belongsTo</code> và <code>instanceOf</code>. Trong lớp lưu trữ, có thể chọn một cạnh chuẩn rồi dựng quan hệ ngược khi truy vấn. Không nhất thiết ghi cả hai hướng vì dễ lệch dữ liệu.

### 5.3. Phân loại quan hệ để tránh nhầm ý nghĩa

**Quan hệ cấu trúc (structural):** <code>belongsTo</code>, <code>implementedBy</code>, <code>instanceOf</code>. Chúng xác định thực thể ở cấp nào và thuộc phạm vi nào.

**Quan hệ phụ thuộc (dependency):** <code>dependsOn</code>, <code>requires</code>. Chúng cho biết tác động khi một đối tượng chậm, lỗi hoặc ngừng cung cấp năng lực.

**Quan hệ vận hành (runtime binding):** <code>deployedIn</code>, <code>provisionedIn</code>, <code>bindsTo</code>. Chúng cho biết những thể hiện đang chạy và kết nối nào đang được áp dụng.

**Quan hệ quản trị (governance):** <code>ownedBy</code>, <code>operatedBy</code>, <code>approvedBy</code> nếu hệ thống cần. Chúng phục vụ trách nhiệm, phê duyệt và bảo vệ chính sách.

Việc phân loại giúp API biết quan hệ nào do developer khai báo, quan hệ nào do bộ điều khiển xác nhận từ trạng thái thực tế và quan hệ nào chỉ được nhóm quản trị thay đổi.

## 6. Thiết lập ràng buộc về bội số, phạm vi và chu trình

### 6.1. Ràng buộc loại đối tượng

API phải từ chối cạnh sai loại, ví dụ:

- <code>Deployment → belongsTo → System</code> nếu loại <code>belongsTo</code> chỉ dành cho service–system.
- <code>Service → deployedIn → Environment</code> nếu mô hình yêu cầu ghi trạng thái deploy ở mức component/deployment.
- <code>Component → bindsTo → Resource</code> nếu <code>bindsTo</code> phải trỏ tới resource **instance**, không phải resource logic.

Các quan hệ sai loại có thể trông vô hại trong catalog nhưng làm sai phân quyền, truy vấn tác động hoặc quy trình xóa.

### 6.2. Ràng buộc bội số

Đặt câu hỏi rõ ràng:

- Một service có **đúng một system chính** hay có thể không có trong giai đoạn nhập catalog?
- Một component có thể hiện thực nhiều service không? Nếu có, chia sẻ kiểu thư viện hay workload?
- Một deployment có thể thuộc hai environment logic không? Nếu không, API phải cấm.
- Một resource instance dùng chung có thể được nhiều deployment sử dụng không? Nếu có, quy trình thu hồi phải kiểm tra tất cả binding.

Tính **tùy chọn** và **bắt buộc** cũng phải gắn với trạng thái vòng đời. Chẳng hạn, service nháp có thể chưa gắn owner; nhưng trước khi cho deploy lên production, policy bắt buộc đã có owner hợp lệ.

### 6.3. Kiểm soát chu trình đúng chỗ

Không áp dụng một quy tắc “mọi quan hệ phải tạo DAG” cho toàn bộ đồ thị:

- **Quan hệ chứa/cha–con** thường không được có chu trình. Một system không thể là tổ tiên của chính nó trong một cây phân cấp được định nghĩa như vậy.
- **Quan hệ phụ thuộc service–service** có thể có chu trình thực tế, chẳng hạn hai dịch vụ gọi nhau. Nền tảng nên **phát hiện và cảnh báo** vì nó làm tăng rủi ro khởi động, triển khai và sự cố; việc cấm hoàn toàn phụ thuộc chính sách kiến trúc.
- **Quan hệ runtime** cần ngăn self-binding vô nghĩa, trỏ instance đã xóa hoặc nối nhầm environment.

Nếu mô hình cho phép nhiều system nằm trong system khác, việc thêm cạnh cha–con phải kiểm tra chu trình trên **toàn bộ đồ thị liên quan**, không chỉ hai node vừa gửi.

### 6.4. Kiểm soát kết nối chéo môi trường

Giả sử deployment <code>booking-api@staging</code> yêu cầu binding tới <code>booking-db@production</code>. Dù cả hai bản ghi có ID hợp lệ, đây có thể là hành vi bị cấm.

Ràng buộc mẫu:

~~~text
bindTo(deployment, resourceInstance) chỉ hợp lệ nếu:
- deployment và resourceInstance tồn tại, caller có quyền sử dụng;
- resourceInstance có đúng loại resource mà workload khai báo cần;
- environment tương thích theo policy của tổ chức;
- resourceInstance ở trạng thái cho phép sử dụng;
- secret và quyền mạng được cấp qua cơ chế riêng;
- không có ràng buộc quota/data-classification bị vi phạm.
~~~

Có thể có tài nguyên toàn tổ chức, như một dịch vụ identity dùng chung. Khi đó cần mô hình hóa **phạm vi chia sẻ được phép**, không âm thầm bỏ qua kiểm tra môi trường.

## 7. Ví dụ biểu diễn quan hệ trong manifest

Một cách thiết kế là dùng **bản ghi cạnh riêng** để dễ quản lý lịch sử, truy vấn ngược, xác định nguồn khai báo và trạng thái phân giải.

~~~yaml
# Vi du schema tu thiet ke, khong phai CRD Kubernetes san co
apiVersion: idp.example/v1
kind: Relationship
metadata:
  id: 07478568-4525-48b0-894e-d7a6f701f8e8
  tenant: org-rental
spec:
  type: implementedBy
  from:
    kind: Service
    id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  to:
    kind: Component
    id: f2470380-6416-4ff9-865a-a472b6e5a765
  declaredBy: catalog-manifest
~~~

Đối với quan hệ từ deployment tới resource instance, nên có thêm **nguồn xác nhận** và thông tin quan sát:

~~~yaml
apiVersion: idp.example/v1
kind: ResourceBinding
metadata:
  id: 06bb27da-5708-4c92-adba-18b34b68a7c3
  tenant: org-rental
spec:
  deploymentRef:
    id: e0857eef-2df8-46e4-940a-5e26a1f83e1d
  resourceInstanceRef:
    id: 630b38ca-c28a-4b7c-a677-2d8b90385908
  purpose: primary-database
status:
  phase: Ready
  observedBy: platform-controller
  observedGeneration: 3
~~~

Ở ví dụ này, <code>status</code> là **dữ liệu do bộ điều khiển cập nhật**, không phải chỉ thị do developer tự sửa thành “Ready”. Đối tượng <code>Relationship</code> cho các quan hệ logic và <code>ResourceBinding</code> cho quan hệ runtime có thể là hai cách lưu khác nhau; điều quan trọng là chúng dùng ID thống nhất và có quy tắc rõ ai được ghi.

### 7.1. ID của cạnh có cần riêng không?

Có hai lựa chọn hợp lệ:

1. **Cạnh được nhận diện bởi bộ ba** <code>(fromId, type, toId)</code>. Phù hợp với quan hệ đơn giản, tránh trùng và không có vòng đời riêng.
2. **Cạnh có ID riêng**. Phù hợp khi binding cần approval, trạng thái, audit, lịch sử hay nhiều cạnh cùng nguồn/đích nhưng khác mục đích.

Nếu dùng ID riêng, vẫn nên có unique constraint phù hợp (ví dụ <code>tenant + from + type + to + purpose</code>) để không tạo hàng loạt binding trùng khi API bị retry. Không nên cho phép tạo hai cạnh hoàn toàn tương đương chỉ vì chúng có UUID khác nhau.

### 7.2. Liên kết không phải cùng nghĩa với điều khiển

Một cạnh <code>Service → requires → Resource</code> mô tả **nhu cầu**. Nó không chứng minh tài nguyên đã được tạo.

Một cạnh <code>Deployment → bindsTo → ResourceInstance</code> có thể phản ánh **yêu cầu binding** hoặc **binding đã áp dụng**. API phải phân biệt hai trạng thái đó, hoặc dùng hai trường như <code>desired</code>/<code>observed</code>. Đừng dùng một quan hệ đơn giản để ngầm suy ra cấp quyền kết nối đã thành công.

## 8. Lưu trong cơ sở dữ liệu: tính toàn vẹn trước tốc độ truy vấn

Với registry lưu trên cơ sở dữ liệu quan hệ, có thể bắt đầu từ hai bảng: **entity** và **relationship**. Ví dụ PostgreSQL giản lược:

~~~sql
CREATE TABLE idp_entity (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    kind TEXT NOT NULL,
    slug TEXT NOT NULL,
    display_name TEXT NOT NULL,
    deleted_at TIMESTAMPTZ,
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, kind, slug)
);

CREATE TABLE idp_relation (
    tenant_id UUID NOT NULL,
    from_id UUID NOT NULL,
    relation_type TEXT NOT NULL,
    to_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, from_id, relation_type, to_id),
    FOREIGN KEY (tenant_id, from_id)
        REFERENCES idp_entity (tenant_id, id),
    FOREIGN KEY (tenant_id, to_id)
        REFERENCES idp_entity (tenant_id, id),
    CHECK (from_id <> to_id)
);
~~~

Đây là **phác thảo tối thiểu**, không phải migration production đầy đủ. Nó cho thấy hai ràng buộc có thể kiểm chứng:

- Tham chiếu nguồn và đích phải tồn tại trong cùng tenant. Nếu tổ chức cho phép quan hệ giữa các tenant, cần mô hình quyền truy cập liên tenant riêng.
- Một bộ cạnh giống hệt nhau không được ghi lặp. Các cạnh có vòng đời, thuộc tính hoặc mục đích khác có thể cần cấu trúc phức tạp hơn.

Những điều kiện khác **không được đoạn SQL này đảm bảo** và phải được bổ sung bằng constraint, transaction hoặc logic nghiệp vụ: loại nguồn/đích hợp lệ; bội số một-một hoặc một-nhiều; phát hiện chu trình; kiểm tra môi trường; kiểm soát quyền; lịch sử slug/alias; soft delete; và yêu cầu dùng chung tài nguyên.

Tùy lưu lượng, có thể thiết kế chỉ mục <code>(tenant_id, to_id, relation_type)</code> để truy vấn **đối tượng phụ thuộc vào X** nhanh, vì khóa chính đã thuận lợi cho chiều <code>from_id</code>. Khi hệ thống tăng quy mô, có thể xây projection đồ thị hoặc search index từ dữ liệu gốc; cần xử lý độ trễ đồng bộ và vẫn giữ nguồn chân lý cho mỗi trường.

### 8.1. Lưu cả cạnh ngược có cần thiết không?

Thường không. Nếu <code>Service A → dependsOn → Service B</code>, hệ thống có thể truy vấn ngược để tìm các dịch vụ bị ảnh hưởng khi B gặp sự cố. Ghi thêm <code>B → dependedOnBy → A</code> thành một cạnh độc lập khiến hai phía có nguy cơ lệch khi cập nhật.

Cạnh đảo nên là **quy ước truy vấn** hoặc projection được sinh tự động. Nếu sản phẩm thực sự cần lưu cạnh theo hai chiều, việc cập nhật phải nguyên tử hoặc có cơ chế đối soát rõ ràng.

## 9. API self-service: phân giải ID, tránh tạo trùng và bảo vệ thao tác

Định danh đúng phải đi xuyên suốt vòng đời API. Ví dụ luồng tạo service:

~~~mermaid
sequenceDiagram
  actor Dev as Developer
  participant API as Self-service API
  participant Registry as Entity Registry
  participant Policy as Policy Engine
  participant Worker as Platform Controller
  Dev->>API: Tạo service booking + request key
  API->>Policy: Kiểm tra tenant, owner, template
  Policy-->>API: Cho phép
  API->>Registry: Tạo entity và kiểm tra slug
  Registry-->>API: serviceId ổn định
  API-->>Dev: serviceId + operationId
  API->>Worker: Yêu cầu provisioning theo serviceId
  Worker-->>Registry: Ghi instance/binding và observed status
  Dev->>API: Tra cứu trạng thái theo ID
  API-->>Dev: Spec và tiến độ từ nguồn có thẩm quyền
~~~

### 9.1. Tạo đối tượng phải idempotent

Khi mạng lỗi, người dùng hoặc CI có thể gửi lại cùng một yêu cầu. Nếu mỗi lần server cấp một ID mới, portal có thể xuất hiện hai service logic hoặc hai database được cấp phát.

Một hợp đồng API tham khảo:

~~~http
POST /api/v1/services
Idempotency-Key: create-booking-team-rentals-001
Content-Type: application/json

{
  "tenant": "org-rental",
  "slug": "booking",
  "displayName": "Booking API",
  "systemRef": "system:org-rental/rental-core",
  "ownerRef": "team:org-rental/team-rentals",
  "template": "http-service"
}
~~~

Server nên:

1. Xác minh người gọi và quy tắc tạo service trong tenant.
2. Ghi nhận idempotency key theo **ngữ cảnh người gọi/phạm vi phù hợp** và fingerprint của nội dung yêu cầu.
3. Với cùng key và cùng nội dung, trả lại **cùng kết quả logic** hoặc cùng operation ID.
4. Với cùng key nhưng nội dung khác, báo lỗi xung đột; không âm thầm tạo đối tượng thứ hai.
5. Kiểm tra slug trùng bằng ràng buộc ở nguồn dữ liệu, không chỉ kiểm tra trước khi ghi.

ID/operation ID được trả về phải đủ để client tiếp tục theo dõi. Nếu công việc hạ tầng bất đồng bộ, phản hồi có thể là **202 Accepted** kèm operation ID; nếu chỉ tạo entity catalog đồng bộ, phản hồi thành công có thể là **201 Created**. Tránh hứa tài nguyên đã sẵn sàng ngay sau bước tiếp nhận.

### 9.2. Sửa và triển khai theo ID ổn định

API ví dụ:

~~~http
PATCH /api/v1/services/8e03b2d6-a452-4c5a-951b-b25a4b7e10af
If-Match: "generation-7"
Content-Type: application/json

{
  "displayName": "Reservations API",
  "slug": "reservations"
}
~~~

Điều kiện <code>If-Match</code> minh họa **optimistic concurrency** để ngăn hai người cùng sửa làm mất cập nhật. Khi rename, server giữ ID và quản lý alias. URL chứa ID tránh phụ thuộc slug, còn URL thân thiện có thể chuyển hướng đến đường dẫn chuẩn.

Đối với deployment, API nhận **component ID**, **environment ID**, **artifact digest** và cấu hình triển khai. Nó không nên phỏng đoán “production là cluster có tên prod”. Bộ điều khiển phân giải environment sang hạ tầng đã được cấu hình và chính sách tương ứng.

### 9.3. Quyền truy cập bám vào quan hệ

Một chính sách khả thi: developer thuộc nhóm sở hữu service có thể yêu cầu deployment lên staging, nhưng production cần một vai trò bổ sung hoặc quy trình phê duyệt.

Để đánh giá, platform phải giải được:

~~~text
User -> belongsTo Team
Service -> ownedBy Team
Component -> implementedBy (Service theo chiều đảo)
Deployment -> instanceOf Component
Deployment -> deployedIn Environment
Environment -> policyProfile
~~~

Sự tồn tại của quan hệ **không tự động cấp quyền**. Chính sách phải kết hợp danh tính người gọi, vai trò, tenant, hành động, môi trường và thuộc tính đối tượng. Đặc biệt, caller biết ID của resource người khác không có nghĩa được quyền đọc secret hoặc tạo binding tới resource đó.

## 10. Rename, chuyển chủ sở hữu và thay hạ tầng mà vẫn giữ lịch sử

### 10.1. Rename có kiểm soát

Giả sử <code>booking</code> đổi slug thành <code>reservations</code>:

1. Người dùng yêu cầu rename trên ID dịch vụ.
2. Registry kiểm tra quyền, slug mới và mọi tên/alias đã được giữ chỗ.
3. Registry cập nhật slug nhưng giữ nguyên ID, các foreign key và quan hệ theo ID.
4. Tên cũ có thể trở thành alias kèm thời điểm tạo, trạng thái sử dụng và chính sách hết hạn.
5. Portal, API và công cụ tìm kiếm trả về tên chuẩn hiện tại; log có thể lưu tên tại thời điểm sự kiện để dễ đối chiếu.

**Rủi ro:** nếu dùng slug cũ cho đối tượng mới quá sớm, liên kết từ tài liệu hoặc script cũ sẽ trỏ nhầm. Vì vậy cần chính sách **không tái sử dụng alias** hoặc thời gian giữ chỗ phù hợp, và quy tắc rõ ràng về redirect.

### 10.2. Chuyển team hoặc system

Thay owner là cập nhật **quan hệ quản trị** trên cùng service ID. Thay system chính là thay **quan hệ cấu trúc** trên cùng service ID. Cả hai có thể cần phê duyệt và nhật ký để xác định trách nhiệm trước/sau.

Không nên coi mỗi lần chuyển owner là một lần tạo service mới, vì điều đó làm đứt lịch sử triển khai, số liệu vận hành và dữ liệu chi phí. Trường hợp thật sự **tách một service thành hai năng lực riêng** mới cần tạo thêm ID logic cho service mới và biểu diễn quan hệ tiền nhiệm/chuyển tiếp nếu muốn truy vết.

### 10.3. Thay cluster hoặc cấp lại resource instance

Nếu môi trường staging chuyển cluster, **environment ID** vẫn giữ nguyên khi mục đích/chính sách của môi trường không đổi. Các deployment được chuyển nơi chạy sẽ có thông tin runtime và instance mới tùy mô hình, nhưng component ID vẫn giữ.

Nếu database được tạo lại từ backup sau khi instance cũ bị hủy:

- **Resource logic ID** có thể giữ nguyên vì nhu cầu nghiệp vụ không đổi.
- **ResourceInstance ID** phải mới vì đây là một lần cấp phát khác.
- Binding cần chuyển từ instance cũ sang instance mới qua workflow có kiểm soát.
- Audit giữ được quan hệ lịch sử, thời điểm chuyển và tình trạng cả hai instance.

Điều này đặc biệt quan trọng khi điều tra sự cố hoặc đo MTTR, vì dashboard phải phân biệt “cùng dịch vụ” với “cùng database instance”.

## 11. Xóa an toàn và quản lý vòng đời

Xóa đối tượng khỏi catalog có thể kéo theo tác động lớn hơn việc xóa một bản ghi. Hãy định nghĩa rõ từng hành động:

- **Archive/retire**: đối tượng không nhận thao tác mới, nhưng giữ ID, quan hệ lịch sử và tài liệu cần thiết.
- **Deprecate**: đối tượng còn hoạt động nhưng có thông báo chuyển đổi và ngày dự kiến ngừng hỗ trợ.
- **Delete logical entity**: ngừng quản lý định nghĩa; phải kiểm tra phụ thuộc, binding và dữ liệu cần giữ.
- **Deprovision runtime instance**: thao tác hủy tài nguyên thực tế; cần chính sách backup, retention và chấp thuận phù hợp.

Một luồng xóa resource instance nên kiểm tra **reverse dependencies**:

~~~mermaid
flowchart TD
    REQ["Yêu cầu xóa database instance"] --> FETCH["Tra các binding trỏ tới instance"]
    FETCH --> HAS{"Còn consumer hoạt động?"}
    HAS -->|"Có"| BLOCK["Chặn hoặc yêu cầu migration các consumer"]
    HAS -->|"Không"| POLICY["Kiểm tra retention, backup, quyền"]
    POLICY --> OK{"Đủ điều kiện?"}
    OK -->|"Không"| REJECT["Trả lý do và bước cần thực hiện"]
    OK -->|"Có"| DELETE["Deprovision bất đồng bộ"]
    DELETE --> AUDIT["Lưu tombstone, audit và trạng thái cuối"]
~~~

Không nên áp dụng **cascade delete** vô điều kiện từ service xuống database: resource có thể dùng chung, chứa dữ liệu cần giữ hoặc phục vụ workload khác. Với một quan hệ phụ thuộc còn hoạt động, API phải yêu cầu giải quyết trước hoặc tạo kế hoạch chuyển đổi minh bạch.

**Tombstone** là bản ghi tối thiểu đánh dấu ID đã từng tồn tại và hiện không còn hoạt động, giúp ngăn tái sử dụng, hỗ trợ audit và trả lỗi dễ hiểu cho tham chiếu cũ. Dữ liệu giữ bao lâu phải tuân thủ chính sách lưu trữ và quyền riêng tư của tổ chức; không đồng nghĩa giữ mọi trường dữ liệu vô thời hạn.

## 12. Đồng bộ dữ liệu giữa catalog và hệ thống thực tế

IDP thường tích hợp Git, CI/CD, Kubernetes, cloud, IAM, quan sát và quản trị chi phí. Mỗi hệ thống có ID riêng. Tạo một **bảng ánh xạ** giúp nối ID nội bộ với ID ngoài:

| ID trong IDP | Hệ thống nguồn | ID bên ngoài | Ý nghĩa |
| --- | --- | --- | --- |
| <code>componentId</code> | Git provider | Repository ID + đường dẫn component | Tìm mã nguồn và pipeline |
| <code>deploymentId</code> | Delivery controller | Workload UID/rollout ID | Nhận trạng thái triển khai |
| <code>resourceInstanceId</code> | Cloud provider | Provider resource ID | Kiểm tra cấp phát và chi phí |
| <code>environmentId</code> | Platform config | Cluster/namespace/account mapping | Chọn nơi chạy theo policy |

Những ánh xạ này có thể là quan hệ một-nhiều và thay đổi theo thời gian. Chẳng hạn, một environment có nhiều cluster; một component có nhiều pipeline; một deployment logic có nhiều replica hoặc rollout revision.

### 12.1. Trạng thái mong muốn và trạng thái quan sát

Nên tách:

- **Desired state**: khai báo được chấp nhận, ví dụ resource logic cần PostgreSQL, retention 14 ngày và environment staging.
- **Observed state**: controller báo instance nào đã tồn tại, trong phạm vi nào, cấu hình nào đang có và đã sẵn sàng hay chưa.
- **Condition**: lý do chưa đồng bộ, ví dụ <code>PendingQuota</code>, <code>Provisioning</code>, <code>Ready</code>, <code>Failed</code>.

Đừng lấy sự tồn tại của một cạnh trong catalog làm bằng chứng chắc chắn rằng một kết nối runtime đang hoạt động. Các hệ thống tích hợp có độ trễ; cần ghi **nguồn quan sát**, **thời gian kiểm tra**, **generation/revision** và dấu hiệu dữ liệu đã cũ.

### 12.2. Đồng bộ bất đồng bộ mà không làm đứt tham chiếu

Một yêu cầu tự phục vụ có thể đi qua nhiều bước: registry lưu entity, workflow cấp hạ tầng nhận lệnh, provider trả instance ID, controller ghi binding, delivery triển khai workload. Nếu service bị mất mạng giữa các bước, hệ thống cần xử lý retry.

Các biện pháp điển hình:

1. **ID/operation ID được cấp một lần** và truyền xuyên suốt workflow.
2. **Idempotency key** ngăn lặp yêu cầu tạo cùng thực thể logic.
3. **Outbox hoặc cơ chế chuyển giao sự kiện tin cậy** hỗ trợ gửi tác vụ sau khi transaction lưu dữ liệu thành công.
4. **Controller đối soát** desired với observed; chạy lại an toàn khi gặp lỗi tạm thời.
5. **Phiên bản đối tượng/generation** giúp bỏ qua kết quả quan sát cũ hoặc không thuộc yêu cầu hiện tại.
6. **Event có ID, timestamp và correlation ID** giúp nối audit, trạng thái và lịch sử thao tác.

Không nhất thiết triển khai hết cùng lúc. Tuy nhiên, mô hình ID và quan hệ nên đủ ổn định để bổ sung những cơ chế này mà không phải đổi toàn bộ tên đối tượng.

## 13. Kiểm tra chất lượng mô hình qua các truy vấn

Một thiết kế tốt phải trả lời được cả truy vấn xuôi lẫn ngược:

| Câu hỏi thực tế | Truy vấn quan hệ cần hỗ trợ | Hành động mở ra |
| --- | --- | --- |
| “Service này thuộc system nào?” | <code>Service → belongsTo → System</code> | Điều hướng catalog và xác định phạm vi |
| “Những component nào tạo nên service?” | <code>Service → implementedBy → Component</code> | Tìm repository, build và pipeline |
| “Nếu queue lỗi, service nào bị ảnh hưởng?” | Truy vấn ngược <code>requires</code> và các binding | Đánh giá tác động sự cố |
| “Staging chạy revision nào?” | <code>Environment ← deployedIn ← Deployment → instanceOf → Component</code> | Theo dõi triển khai |
| “Database này có thể xóa chưa?” | Truy vấn ngược <code>bindsTo</code> và owner/policy | Ngăn xóa gây gián đoạn |
| “Đổi tên service có phá liên kết không?” | Quan hệ tham chiếu theo ID chuẩn | Rename an toàn |
| “Ai được tự tạo tài nguyên trên production?” | Owner/Team + Environment policy + action | Phân quyền và phê duyệt |

Nếu catalog chỉ chứa trường mô tả rời rạc và không có ID/quan hệ chuẩn, câu trả lời có thể chỉ đúng tại một thời điểm, sau đó sai khi đổi tên hoặc di chuyển hạ tầng.

### 13.1. Checklist kỹ thuật trước khi mở API cho developer

- [ ] ID chuẩn được cấp một lần, bất biến và không tái sử dụng.
- [ ] Có ranh giới tenant/scope và quy tắc slug duy nhất.
- [ ] Mỗi quan hệ có source/target kind, hướng, bội số và quyền ghi được công bố.
- [ ] API phân giải ref dễ đọc thành ID và từ chối ref mơ hồ.
- [ ] Có kiểm soát vòng lặp ở quan hệ cấu trúc, kiểm soát kết nối chéo môi trường ở runtime.
- [ ] Có cơ chế ngăn request retry tạo trùng đối tượng.
- [ ] Rename không đổi ID; tên cũ có chính sách alias.
- [ ] Xóa kiểm tra mọi quan hệ ngược và retention.
- [ ] Trạng thái thực tế có nguồn và thời điểm quan sát; không tự đánh dấu Ready.
- [ ] Các truy vấn phục vụ vận hành, phân quyền và cost attribution hoạt động theo cả hai chiều.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng tên hiển thị làm primary key | Đổi tên làm đứt pipeline, dashboard và link | ID bất biến; displayName là metadata |
| Dùng URL repository làm service ID | Chuyển Git organization khiến service “biến mất” | Repository là một liên kết tới component |
| Gộp resource logic và instance | Không phân biệt database staging, production hay lần cấp phát lại | ID riêng cho định nghĩa và thể hiện |
| Giả định environment là namespace | Thay cluster hoặc trải nhiều region làm sai danh tính | Environment là đối tượng logic, có mapping tới hạ tầng |
| Dùng cạnh <code>relatedTo</code> cho mọi quan hệ | Không thể đánh giá phụ thuộc, quyền hoặc tác động xóa | Quan hệ có kiểu và quy tắc cụ thể |
| Lưu cả cạnh thuận và ngược do người dùng tự sửa | Hai chiều dễ lệch sau cập nhật | Một cạnh chuẩn, chiều ngược sinh khi truy vấn |
| Cho phép caller tự đặt <code>Ready</code> | Trạng thái catalog lệch hạ tầng | Controller ghi observed state |
| Không ràng buộc tenant cho foreign key | Có nguy cơ tham chiếu sai phạm vi | Kiểm tra tenant trong dữ liệu, API và policy |
| Cấp ID mới mỗi khi yêu cầu được retry | Tạo service/database trùng | Idempotency key và unique constraint |
| Xóa theo cascade mọi tài nguyên phụ thuộc | Có thể xóa resource dùng chung hoặc dữ liệu cần giữ | Kiểm tra reverse dependency, retention và approval |
| Tái sử dụng slug cũ ngay sau rename | Script cũ có thể trỏ nhầm đối tượng khác | Alias, tombstone và chính sách giữ chỗ |

## 15. Thực hành: thiết kế registry cho chức năng đặt chỗ

**Tình huống:** nhóm phát triển quản lý một system tên <code>rental-core</code>. Service <code>booking</code> có hai component <code>booking-api</code> và <code>booking-worker</code>; cả hai dùng queue, riêng API dùng PostgreSQL. Nhóm muốn tự tạo database ở staging, triển khai API, sau đó đổi tên service thành <code>reservations</code>. Một tháng sau, môi trường staging được chuyển cluster, còn database production vẫn giữ nguyên.

### 15.1. Yêu cầu thực hiện

1. Chọn **ID chuẩn** cho system, service, hai component, resource PostgreSQL, resource queue và environment staging. Nêu rõ slug và scope.
2. Khai báo các cạnh có kiểu giữa system, service, component và resource logic. Cho biết bội số nào cần kiểm tra.
3. Thêm một deployment của <code>booking-api</code> ở staging và một instance PostgreSQL staging. Nối các cạnh <code>instanceOf</code>, <code>deployedIn</code>, <code>provisionedIn</code>, <code>bindsTo</code>.
4. Viết điều kiện kiểm tra để deployment staging **không được** dùng nhầm database production.
5. Mô tả những ID/quan hệ được giữ nguyên khi rename service và chuyển staging sang cluster mới; những instance nào cần ID mới nếu phải cấp phát lại?
6. Đưa ra cách xử lý nếu client gửi lặp yêu cầu tạo database do mất kết nối.
7. Nêu các truy vấn ngược phải thực hiện trước khi một operator xóa queue dùng chung.

### 15.2. Hướng giải tham khảo

- **Danh tính logic:** cấp ID cho <code>rental-core</code>, <code>booking</code>, từng component, từng resource và <code>staging</code>. Dùng ID cho quan hệ nội bộ, giữ slug phục vụ manifest và tìm kiếm.
- **Quan hệ cấu trúc:** <code>booking belongsTo rental-core</code>; <code>booking implementedBy booking-api</code> và <code>booking-worker</code>. Component thuộc service phải được xác định nhất quán theo quy ước quản lý.
- **Phụ thuộc:** <code>booking requires booking-db</code> và <code>booking requires booking-queue</code>. Nếu chỉ API dùng database, có thể bổ sung quan hệ phụ thuộc ở cấp component; cần chọn một mô hình truy vấn rõ ràng thay vì ghi hai nơi không đồng bộ.
- **Runtime:** deployment API staging có ID riêng và quan hệ tới component, environment; resource instance staging có ID khác resource logic, quan hệ tới resource và environment; binding nối hai instance phù hợp.
- **Bảo vệ:** policy kiểm tra tenant, owner, resource type, environment, classification và quyền trước khi chấp nhận binding.
- **Rename:** đổi slug <code>booking</code> thành <code>reservations</code> nhưng giữ service ID; giữ alias cũ và mọi quan hệ theo ID. Chuyển cluster cập nhật mapping/runtime của environment, không đổi environment ID khi phạm vi logic không đổi.
- **Reprovision:** instance PostgreSQL mới có ID mới; resource logic <code>booking-db</code> giữ ID; binding cập nhật qua workflow an toàn và giữ lịch sử.
- **Retry:** trả cùng operation ID hoặc đối tượng đã tạo với cùng idempotency key; không cấp database thứ hai.
- **Xóa queue:** tìm tất cả deployment/service đang sử dụng, kiểm tra chính sách retention, owner và kế hoạch cắt chuyển trước khi deprovision.

### 15.3. Câu hỏi tự kiểm tra

**Câu 1.** Service đổi tên nhưng API vẫn trả cùng ID. Điều này giúp ích gì?  
**Trả lời:** Quan hệ, audit, số liệu và tham chiếu không bị mất danh tính sau rename.

**Câu 2.** Có thể dùng một ID cho resource logic và hai database instance dev/production không?  
**Trả lời:** Không nên. Resource logic mô tả nhu cầu; mỗi instance cần ID riêng để phân biệt hạ tầng, trạng thái và lịch sử.

**Câu 3.** Quan hệ <code>A dependsOn B</code> có đồng nghĩa B thuộc cùng system với A?  
**Trả lời:** Không. Phụ thuộc và quan hệ sở hữu/thuộc về là hai khái niệm khác nhau.

**Câu 4.** Vì sao biết resource instance ID không đủ để tạo binding?  
**Trả lời:** Phải kiểm tra quyền, tenant, loại tài nguyên, môi trường, trạng thái và policy.

**Câu 5.** Khi mất kết nối sau lệnh tạo service, điều gì giúp client retry an toàn?  
**Trả lời:** Idempotency key gắn với nội dung yêu cầu, unique constraint và operation ID có thể truy vấn lại.

**Câu 6.** Một service phụ thuộc hai service khác theo chu trình. Có bắt buộc từ chối lưu catalog không?  
**Trả lời:** Không mặc định. Phải phân biệt loại quan hệ; cấu trúc sở hữu thường cấm chu trình, còn phụ thuộc vận hành cần cảnh báo và chính sách kiến trúc phù hợp.

## 16. Tổng kết

**Định danh ổn định** đảm bảo mỗi đối tượng IDP giữ đúng danh tính khi tên, repository, môi trường triển khai hoặc hạ tầng thay đổi. **Quan hệ có kiểu** biến catalog thành mô hình có thể truy vấn và kiểm tra: biết ai sở hữu dịch vụ, thành phần nào hiện thực năng lực, service cần tài nguyên gì, workload đang chạy ở đâu và instance nào thực sự được sử dụng.

Khi kết hợp ID bất biến, ref có phạm vi, ràng buộc bội số, kiểm tra quyền, idempotency, đồng bộ desired/observed và vòng đời xóa an toàn, platform có cơ sở để cung cấp **service catalog**, **template**, **self-service API** và **golden path** nhất quán. Developer không cần hiểu toàn bộ sơ đồ hạ tầng mới có thể tạo dịch vụ, xin tài nguyên và triển khai; đội platform vẫn giữ được chính sách bảo vệ, khả năng vận hành và dữ liệu đáng tin cậy để đo trải nghiệm nhà phát triển.
