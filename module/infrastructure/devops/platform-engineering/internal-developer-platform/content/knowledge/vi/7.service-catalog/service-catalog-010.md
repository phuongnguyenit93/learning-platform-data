# Quản lý vòng đời đăng ký, đổi chủ sở hữu, lưu trữ và xóa mục catalog

Service catalog là nơi Internal Developer Platform (IDP) ghi nhận các hệ thống, dịch vụ, thành phần và tài nguyên mà tổ chức đang xây dựng hoặc vận hành. Catalog giúp lập trình viên tìm đúng dịch vụ, hiểu dịch vụ cung cấp năng lực gì, biết ai chịu trách nhiệm và truy cập repository, API, tài liệu, dashboard hoặc runbook liên quan. Giá trị của catalog phụ thuộc vào độ chính xác của thông tin theo thời gian. Một bản ghi được tạo đúng lúc nhưng không được cập nhật khi dịch vụ đổi nhóm, ngừng hoạt động hoặc bị xóa sẽ dần trở thành nguồn thông tin sai.

Vì vậy, quản lý catalog không dừng ở việc đăng ký một dịch vụ. Mỗi mục cần có vòng đời rõ ràng từ lúc đề xuất, xác minh, công bố, cập nhật, bàn giao chủ sở hữu, lưu trữ cho đến khi xóa theo chính sách. Những thao tác này cần gắn với quyền hạn, trách nhiệm, quan hệ phụ thuộc và dấu vết kiểm toán. Khi vòng đời được tự động hóa và công khai, lập trình viên có thể tự quản lý thông tin dịch vụ, còn đội nền tảng duy trì được độ tin cậy của danh mục.

## 1. Vì sao mục catalog cần vòng đời?

Một dịch vụ có thể được tạo từ template, được nhập từ repository hiện hữu, được phát hiện từ cluster hoặc được đăng ký thủ công. Sau khi đi vào hoạt động, dịch vụ có thể đổi tên, chuyển nhóm sở hữu, thay đổi hệ thống liên quan, được hợp nhất với dịch vụ khác hoặc ngừng phục vụ. Catalog cần phản ánh các thay đổi này mà vẫn giữ được lịch sử và các liên kết cần thiết.

Nếu không quản lý vòng đời, tổ chức thường gặp:

- **Bản ghi mồ côi:** dịch vụ vẫn xuất hiện dù repository đã bị xóa hoặc nhóm sở hữu không còn tồn tại.
- **Sai chủ sở hữu:** ticket, cảnh báo và yêu cầu phê duyệt được gửi đến nhóm không còn chịu trách nhiệm.
- **Thông tin lỗi thời:** tài liệu, endpoint, dashboard hoặc môi trường không còn đúng với hệ thống thực tế.
- **Xóa nhầm đối tượng đang dùng:** mục catalog bị xóa trong khi dịch vụ khác vẫn phụ thuộc vào nó.
- **Mất lịch sử:** không thể biết dịch vụ đã từng thuộc nhóm nào, dùng tài nguyên gì hoặc vì sao bị ngừng.
- **Rủi ro bảo mật:** tài khoản, quyền truy cập hoặc metadata nhạy cảm còn tồn tại sau khi dịch vụ kết thúc.
- **Khó đo lường:** số lượng dịch vụ đang hoạt động bị phóng đại bởi bản ghi thử nghiệm, trùng lặp hoặc đã ngừng sử dụng.

Vòng đời tốt tạo ra nguồn dữ liệu đáng tin cậy cho self-service API, phân quyền, policy, quản lý tài nguyên, xử lý sự cố và đo trải nghiệm nhà phát triển.

## 2. Mục catalog đại diện cho điều gì?

Trước khi xác định vòng đời, cần xác định rõ loại đối tượng mà catalog quản lý:

- **System:** nhóm dịch vụ và thành phần phối hợp để cung cấp một năng lực đầu cuối.
- **Service:** năng lực được cung cấp cho người dùng hoặc hệ thống khác thông qua một hợp đồng.
- **Component:** bộ phận của dịch vụ, chẳng hạn API, worker, website hoặc tác vụ định kỳ.
- **Resource:** tài nguyên được cấp phát và quản lý như database, queue, namespace hoặc bucket.
- **API hoặc interface:** giao diện mà một dịch vụ công bố hoặc tiêu thụ.
- **Template:** mẫu chuẩn dùng để tạo dịch vụ hoặc tài nguyên.

Không phải mọi file mã nguồn, container hay tài nguyên vật lý đều cần trở thành mục catalog độc lập. Chỉ nên tạo bản ghi riêng khi đối tượng có ý nghĩa quản trị, quyền sở hữu, vòng đời hoặc nhu cầu khám phá riêng. Một database dùng chung có thể cần mục resource riêng vì có quota, policy, backup và nhóm vận hành riêng; một thư viện nhỏ có thể chỉ cần được mô tả như thành phần của service.

Mục catalog nên có định danh ổn định. Tên hiển thị, slug, repository hoặc nhóm sở hữu có thể thay đổi; ID nội bộ nên giữ nguyên trong suốt vòng đời của cùng một đối tượng logic. Khi một dịch vụ mới thực sự được tạo thay cho dịch vụ cũ, nên cấp ID mới và ghi quan hệ thay thế để giữ lịch sử.

### 2.1. Metadata cốt lõi

| Nhóm metadata | Ví dụ | Mục đích |
|---|---|---|
| Định danh | ID, tên kỹ thuật, tên hiển thị | Tham chiếu và tìm kiếm ổn định |
| Mô tả | Mục đích, năng lực, domain nghiệp vụ | Giúp người dùng hiểu dịch vụ |
| Quyền sở hữu | Nhóm owner, technical contact, support channel | Xác định trách nhiệm |
| Vị trí mã nguồn | Repository, đường dẫn manifest | Kết nối catalog với code |
| Giao diện | API, event, endpoint, tài liệu | Hướng dẫn cách sử dụng |
| Quan hệ | System, component, dependency, resource | Hiểu cấu trúc và tác động |
| Vận hành | Dashboard, alert, runbook, SLO | Hỗ trợ vận hành |
| Phân loại | Criticality, data classification, lifecycle | Áp dụng policy phù hợp |
| Trạng thái | Draft, Active, Deprecated, Archived | Thể hiện vòng đời |
| Lịch sử | Người tạo, thời điểm cập nhật, thay đổi owner | Kiểm toán và truy vết |

Không nên yêu cầu mọi trường ở mọi giai đoạn. Khi đăng ký bản nháp, IDP có thể chỉ cần tên, repository và nhóm đề xuất. Trước khi công bố dịch vụ production, catalog có thể yêu cầu owner đã xác minh, mô tả, tài liệu vận hành, phân loại dữ liệu và liên kết giám sát.

## 3. Các trạng thái trong vòng đời catalog

Vòng đời cần phản ánh trạng thái thực tế và những hành động được phép ở từng giai đoạn. Tên trạng thái có thể khác nhau giữa các tổ chức, nhưng ý nghĩa và điều kiện chuyển trạng thái cần được công bố rõ.

| Trạng thái | Ý nghĩa | Hành động thường được phép |
|---|---|---|
| Proposed | Có đề xuất đăng ký nhưng chưa xác minh | Bổ sung metadata, xác nhận owner |
| Draft | Bản ghi đang được chuẩn bị | Chỉnh sửa, kiểm tra liên kết, gửi review |
| Active | Dịch vụ đang được quản lý và công bố | Cập nhật metadata, đổi owner, tạo quan hệ |
| Deprecated | Không khuyến nghị dùng mới, đang trong thời gian chuyển đổi | Thông báo, lập kế hoạch migration, cập nhật consumer |
| Retiring | Đang kết thúc hoạt động theo kế hoạch | Chặn đăng ký mới, chuyển traffic và phụ thuộc |
| Archived | Không còn hoạt động hoặc không còn được catalog vận hành, nhưng hồ sơ được giữ | Tra cứu lịch sử, khôi phục theo quyền |
| Deleted | Bản ghi đã bị xóa hoặc ẩn theo chính sách lưu giữ | Không còn thao tác thông thường; chỉ truy vết qua audit nếu được phép |

Không nhất thiết mọi mục phải đi qua tất cả trạng thái. Một bản ghi draft tạo nhầm có thể bị hủy trước khi công bố; một dịch vụ đã ngừng và không có consumer có thể chuyển sang archived mà không cần giai đoạn deprecation dài. Tuy nhiên, những bước bỏ qua cần có điều kiện và dấu vết.

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Draft: Xác nhận yêu cầu
    Draft --> Active: Review đạt
    Draft --> Archived: Hủy bản nháp
    Active --> Deprecated: Công bố ngừng khuyến nghị
    Deprecated --> Retiring: Bắt đầu kết thúc dịch vụ
    Active --> Retiring: Ngừng khẩn cấp
    Retiring --> Archived: Hoàn tất ngừng hoạt động
    Archived --> Active: Khôi phục có kiểm soát
    Archived --> Deleted: Đủ điều kiện xóa
    Deleted --> [*]
~~~

State machine cần xác định ai được chuyển trạng thái, điều kiện cần thỏa mãn, sự kiện phát ra và hành động tự động đi kèm. Chuyển từ Active sang Deprecated có thể yêu cầu ngày ngừng hỗ trợ, dịch vụ thay thế và danh sách consumer bị ảnh hưởng. Chuyển từ Archived sang Deleted cần kiểm tra retention, audit và các quan hệ còn tồn tại.

## 4. Đăng ký một mục catalog

Đăng ký (registration) là quá trình tạo bản ghi catalog và xác minh rằng đối tượng đủ thông tin để được quản lý. IDP nên hỗ trợ nhiều nguồn đăng ký nhưng đưa dữ liệu về cùng một schema và quy trình kiểm soát.

### 4.1. Các cách đăng ký

- **Tạo từ template:** khi lập trình viên khởi tạo dịch vụ mới, template tự tạo metadata và liên kết repository.
- **Đăng ký từ repository hiện hữu:** chủ dịch vụ cung cấp repository và manifest để catalog nhập thông tin.
- **Đăng ký qua API hoặc CLI:** pipeline hoặc hệ thống tự động tạo/cập nhật bản ghi bằng hợp đồng có version.
- **Phát hiện từ môi trường chạy:** bộ đồng bộ quan sát workload và gợi ý tạo mục catalog khi chưa tìm thấy đối tượng tương ứng.
- **Nhập từ hệ thống khác:** đồng bộ từ CMDB, hệ thống quản lý mã nguồn hoặc catalog cũ.

Phát hiện tự động không đồng nghĩa tự động công bố. Một workload có thể là job tạm thời, thử nghiệm hoặc thành phần nội bộ không cần mục catalog riêng. Nền tảng nên tạo đề xuất hoặc bản ghi draft để owner xác nhận trước khi đưa vào danh mục chính thức.

### 4.2. Thông tin tối thiểu khi đăng ký

Một form đăng ký service có thể thu thập:

- Tên kỹ thuật và tên hiển thị.
- Mô tả năng lực và mục đích sử dụng.
- Repository hoặc manifest nguồn.
- Nhóm sở hữu và kênh liên hệ.
- System hoặc domain mà dịch vụ thuộc về.
- Loại service/component và môi trường dự kiến.
- API hoặc giao diện được cung cấp nếu đã có.
- Phân loại dữ liệu và mức độ quan trọng khi cần áp dụng policy.

Các trường có thể được điền tự động từ repository metadata, file manifest hoặc danh tính người gửi. IDP cần hiển thị nguồn dữ liệu và cho phép owner sửa những trường họ có thẩm quyền quản lý.

### 4.3. Xác minh trước khi công bố

Trước khi chuyển Draft sang Active, quy trình có thể kiểm tra:

1. Định danh không trùng với một mục đang tồn tại.
2. Repository hoặc nguồn cấu hình có thể truy cập và thuộc tổ chức hợp lệ.
3. Owner là nhóm tồn tại và có người chịu trách nhiệm.
4. Metadata bắt buộc đã đầy đủ và đúng định dạng.
5. Các liên kết tới system, component, API và resource hợp lệ.
6. Policy về phân loại dữ liệu, môi trường và mức độ quan trọng đã được đáp ứng.
7. Tài liệu vận hành tối thiểu có sẵn nếu dịch vụ cần được hỗ trợ production.

Không phải mọi điều kiện đều phải là gate cứng. Dịch vụ development có thể chưa có SLO chính thức; dịch vụ production có thể cần runbook và dashboard trước khi công bố. Rule cần phụ thuộc loại dịch vụ, môi trường và criticality.

### 4.4. Ví dụ manifest đăng ký

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  id: svc-order
  name: order-service
  displayName: Order Service
  lifecycle: active
spec:
  description: Quan ly vong doi don hang
  system: order-platform
  owner:
    teamId: team-commerce
    contact: team-commerce-channel
  source:
    repository: commerce/order-service
  interfaces:
    - type: http-api
      documentation: https://docs.example.internal/order-api
  operations:
    runbook: https://docs.example.internal/order-runbook
    dashboard: https://observe.example.internal/order-service
~~~

Manifest chỉ minh họa cách biểu diễn. Schema thực tế cần quy định trường bắt buộc, cách xác thực URL, quyền cập nhật, định danh owner và nguồn có thẩm quyền. Không nên đưa secret, token hoặc thông tin xác thực trực tiếp vào catalog.

## 5. Quản lý metadata trong thời gian Active

Sau khi công bố, mục catalog cần được cập nhật khi dịch vụ thay đổi. Metadata có thể đến từ repository, service owner, CI/CD, cloud provider, Kubernetes hoặc hệ thống tổ chức. Nếu nhiều nguồn cùng ghi một trường mà không có quy tắc, dữ liệu sẽ bị ghi đè hoặc mâu thuẫn.

Nên xác định nguồn có thẩm quyền theo từng loại trường:

| Trường | Nguồn có thể quản lý | Ghi chú |
|---|---|---|
| Platform ID | IDP | Không thay đổi trong vòng đời đối tượng |
| Tên và mô tả | Service owner hoặc manifest được chọn | Có thể đồng bộ từ repository |
| Repository | Hệ thống quản lý mã nguồn hoặc owner | Cần xác minh quyền truy cập |
| Owner team | Service owner qua quy trình catalog hoặc directory | Cần lưu lịch sử thay đổi |
| Runtime/deployment status | CI/CD hoặc cluster controller | Là dữ liệu quan sát, không phải trạng thái catalog |
| Dashboard và runbook | Service owner hoặc hệ thống tài liệu | Kiểm tra liên kết định kỳ |
| Lifecycle | Catalog workflow | Chỉ chuyển qua hành động được phép |

IDP có thể nhận tín hiệu từ hệ thống chạy để phát hiện dịch vụ đã mất workload, nhưng không nên tự động đổi lifecycle sang Archived chỉ vì một deployment tạm thời không tồn tại. Trạng thái vận hành và trạng thái vòng đời catalog là hai khái niệm khác nhau.

### 5.1. Kiểm tra chất lượng dữ liệu định kỳ

Catalog có thể chạy các kiểm tra định kỳ:

- Owner team còn tồn tại và có kênh liên hệ hoạt động.
- Repository còn tồn tại và quyền truy cập hợp lệ.
- Dashboard, runbook và tài liệu không bị hỏng liên kết.
- Service có quan hệ với system và dependency còn hợp lệ.
- Các trường bắt buộc theo criticality vẫn được điền.
- Metadata được cập nhật trong thời hạn đã quy định.
- Bản ghi không bị trùng hoặc không còn gắn với tài nguyên nào mà không có lý do.

Khi kiểm tra thất bại, nên tạo cảnh báo hoặc yêu cầu cập nhật cho owner. Chỉ những trường hợp có rủi ro rõ ràng mới nên tự động thay đổi trạng thái. Việc tự động lưu trữ một service chỉ vì link runbook lỗi có thể làm giảm khả năng khám phá.

## 6. Đổi chủ sở hữu (ownership transfer)

Owner là nhóm chịu trách nhiệm về mục đích, mã nguồn, hành vi và chất lượng dịch vụ. Operator có thể là nhóm nền tảng vận hành hạ tầng dùng chung; approver là người có quyền chấp thuận thay đổi; consumer là các dịch vụ sử dụng giao diện. Những vai trò này có thể khác nhau và cần được mô hình hóa riêng.

Đổi chủ sở hữu xảy ra khi nhóm được tổ chức lại, dịch vụ được chuyển sang domain khác, một nhóm tiếp nhận hệ thống cũ hoặc trách nhiệm vận hành được chuyển giao. Đây là thay đổi quan trọng vì nó ảnh hưởng đến cảnh báo, quyền truy cập, phê duyệt, chi phí và trách nhiệm xử lý sự cố.

### 6.1. Nguyên tắc chuyển giao

- Mỗi dịch vụ Active cần có owner hợp lệ hoặc có trạng thái ngoại lệ được phê duyệt.
- Chỉ người có quyền hiện tại hoặc vai trò quản trị được ủy quyền mới có thể đề xuất chuyển owner.
- Nhóm tiếp nhận phải xác nhận đồng ý và có khả năng chịu trách nhiệm.
- Chuyển giao cần rà soát repository, tài liệu, quyền truy cập, tài nguyên và phụ thuộc.
- Thời điểm hiệu lực và lịch sử owner cũ phải được lưu lại.
- Cảnh báo, ticket routing và quyền quản trị cần được cập nhật theo owner mới.
- Không xóa owner cũ khỏi audit trail.

Không nên chỉ sửa trường owner trong catalog rồi coi việc bàn giao đã hoàn tất. Nếu quyền trên repository, cloud, secret hoặc on-call chưa chuyển, catalog sẽ thể hiện một trách nhiệm chưa tồn tại trong thực tế.

### 6.2. Quy trình đổi owner

Một quy trình có kiểm soát có thể gồm:

1. **Đề xuất:** owner hiện tại hoặc quản trị viên gửi yêu cầu chuyển sang team mới, nêu lý do và ngày hiệu lực.
2. **Xác nhận bên nhận:** team mới xác nhận nhận trách nhiệm và chỉ định contact.
3. **Đánh giá phụ thuộc:** liệt kê resource, component, API, consumer, pipeline, alert và quyền liên quan.
4. **Lập kế hoạch chuyển giao:** xác định việc cần chuyển, người phụ trách, thời hạn và cách xử lý khi có sự cố trong thời gian chuyển tiếp.
5. **Phê duyệt:** các bên cần thiết xác nhận theo criticality và policy.
6. **Thực hiện:** cập nhật owner trong catalog, quyền truy cập, notification route, on-call và các hệ thống liên quan.
7. **Xác minh:** kiểm tra owner mới truy cập được công cụ, nhận được cảnh báo và có runbook cần thiết.
8. **Hoàn tất:** lưu audit event và thông báo các consumer hoặc nhóm liên quan.

~~~mermaid
flowchart TD
    A["Đề xuất đổi owner"] --> B["Kiểm tra quyền người đề xuất"]
    B --> C["Team mới xác nhận tiếp nhận"]
    C --> D["Rà soát tài nguyên, phụ thuộc và quyền"]
    D --> E{"Đủ điều kiện bàn giao?"}
    E -- "Không" --> F["Bổ sung kế hoạch hoặc từ chối có lý do"]
    F --> D
    E -- "Có" --> G["Phê duyệt theo policy"]
    G --> H["Cập nhật catalog và hệ thống liên quan"]
    H --> I["Xác minh quyền, cảnh báo và runbook"]
    I --> J["Ghi lịch sử và thông báo hoàn tất"]
~~~

### 6.3. Xử lý khi owner cũ không còn tồn tại

Trong một số trường hợp, nhóm cũ đã giải thể hoặc không thể xác nhận. Không nên để dịch vụ mất owner vô thời hạn. Tổ chức cần có quy tắc tiếp nhận:

- Quản trị viên catalog có thể mở quy trình ownership recovery.
- Manager của domain hoặc đơn vị chịu trách nhiệm có thể chỉ định nhóm tạm thời.
- Nhóm nền tảng có thể giữ vai trò custodian tạm thời cho metadata và điều phối, nhưng không tự nhận quyền sở hữu ứng dụng nếu không có ủy quyền.
- Dịch vụ critical cần được ưu tiên tìm owner mới trước khi kết thúc thời hạn chuyển tiếp.
- Mọi quyết định phải có người phê duyệt, lý do và thời điểm xem xét lại.

Có thể biểu diễn trạng thái tạm thời như OwnershipReviewRequired hoặc Unassigned với cảnh báo rõ. Không nên gán một team mặc định chỉ để làm cho trường owner không còn rỗng.

### 6.4. Lịch sử ownership

Catalog nên lưu lịch sử thay đổi owner với các trường:

- Owner cũ và owner mới.
- Người đề xuất và người phê duyệt.
- Lý do và mã yêu cầu chuyển giao.
- Thời điểm đề xuất, chấp thuận và hiệu lực.
- Trạng thái bàn giao quyền, tài liệu, alert và tài nguyên.

Lịch sử giúp xác định ai chịu trách nhiệm tại một thời điểm trong quá khứ và hỗ trợ kiểm toán. Nó cũng tránh việc cập nhật owner mới làm mất thông tin về nhóm từng vận hành dịch vụ.

## 7. Deprecation và ngừng cung cấp dịch vụ

Deprecation là thông báo một dịch vụ hoặc giao diện không còn được khuyến nghị sử dụng mới và sẽ được thay thế hoặc ngừng hỗ trợ theo lộ trình. Đây là bước quan trọng trước khi retire hoặc archive nếu dịch vụ có consumer đang hoạt động.

Một mục catalog chuyển sang Deprecated nên công bố:

- Lý do ngừng khuyến nghị.
- Dịch vụ hoặc API thay thế.
- Consumer và nhóm có thể bị ảnh hưởng.
- Mốc thời gian dự kiến ngừng hỗ trợ.
- Hướng dẫn di chuyển và kênh trợ giúp.
- Trạng thái hỗ trợ trong giai đoạn chuyển tiếp.

Không nên dùng Archived để thay cho Deprecated. Archived thường biểu thị dịch vụ đã ngừng hoạt động; Deprecated biểu thị dịch vụ vẫn có thể tồn tại và được sử dụng trong thời gian di chuyển.

### 7.1. Quy trình retiring

Khi bắt đầu retiring:

1. Xác nhận quyết định ngừng dịch vụ và người chịu trách nhiệm.
2. Kiểm kê consumer, API client, event subscriber, job và resource liên quan.
3. Thông báo thời hạn và hướng dẫn di chuyển.
4. Chặn tạo consumer hoặc dependency mới nếu phù hợp.
5. Chuyển traffic, dữ liệu và tích hợp sang dịch vụ thay thế.
6. Xác nhận không còn workload hoặc consumer hợp lệ.
7. Thu hồi credential, quyền và tài nguyên theo kế hoạch.
8. Cập nhật catalog sang Archived và lưu hồ sơ lịch sử.

Với API hoặc thư viện dùng chung, thời gian deprecation có thể dài hơn một ứng dụng nội bộ ít consumer. Thời hạn cần dựa trên criticality, khả năng di chuyển và cam kết hỗ trợ đã công bố.

## 8. Lưu trữ mục catalog (archive)

Archive là đưa một mục ra khỏi danh mục hoạt động hoặc khỏi kết quả tìm kiếm mặc định, đồng thời giữ hồ sơ để tra cứu lịch sử. Đây là lựa chọn phù hợp khi dịch vụ đã ngừng hoạt động, được thay thế hoặc không còn được vận hành nhưng thông tin vẫn có giá trị kiểm toán và tham chiếu.

Archive không nhất thiết xóa tài nguyên vật lý. Một service catalog entry có thể được archived trong khi dữ liệu backup, log hoặc hồ sơ pháp lý vẫn phải được lưu. Ngược lại, resource có thể đã được xóa khỏi cloud nhưng bản ghi catalog vẫn cần được giữ để thể hiện lịch sử.

### 8.1. Điều kiện trước khi archive

Trước khi archive, cần xác minh:

- Dịch vụ đã ngừng phục vụ hoặc được thay thế.
- Consumer đang hoạt động đã được chuyển hoặc có quyết định chấp nhận rủi ro.
- API, DNS, event subscription và tích hợp đã được xử lý.
- Tài nguyên đã được chuyển giao, thu hồi hoặc có owner giữ lại.
- Quyền truy cập và credential đã được thu hồi phù hợp.
- Hồ sơ cần lưu giữ đã được xác định.
- Owner hoặc người có thẩm quyền đã xác nhận hoàn tất.

Không nên archive một mục chỉ vì không thấy traffic trong thời gian ngắn. Một dịch vụ có thể chạy theo mùa vụ, batch hoặc chỉ được gọi khi có sự kiện hiếm. Cần kết hợp tín hiệu vận hành với xác nhận của owner và dependency graph.

### 8.2. Hành vi sau khi archive

Một mục Archived nên:

- Không xuất hiện trong danh sách dịch vụ hoạt động mặc định.
- Vẫn có thể tìm thấy qua bộ lọc lịch sử hoặc truy vấn theo ID.
- Hiển thị trạng thái, thời điểm archive và lý do.
- Giữ owner cuối cùng, system liên quan và các liên kết lịch sử cần thiết.
- Không cho tạo consumer mới hoặc cấp tài nguyên mới thông qua mục đó.
- Cho phép khôi phục theo quyền và quy trình được công bố.

Việc archive nên là thao tác có thể truy vết và, trong trường hợp phù hợp, có thể khôi phục. Khôi phục cần xác minh repository, owner, tài nguyên và policy vẫn hợp lệ; không nên tự động chuyển Archived sang Active chỉ vì một workload cũ xuất hiện trở lại.

### 8.3. Ví dụ metadata archive

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  id: svc-order-v1
  name: order-service-v1
  lifecycle: archived
  archivedAt: "2026-11-30T10:00:00Z"
  archiveReason: replaced-by-successor
spec:
  owner:
    teamId: team-commerce
  successor:
    serviceId: svc-order-v2
  history:
    finalRunbook: https://docs.example.internal/archive/order-v1
~~~

Ví dụ chỉ minh họa. Schema thực tế cần bảo vệ thông tin nhạy cảm, xác định metadata nào được giữ và áp dụng retention phù hợp.

## 9. Xóa mục catalog và xóa tài nguyên

Xóa mục catalog là thao tác loại bỏ bản ghi hoặc dữ liệu catalog theo chính sách. Xóa tài nguyên là thao tác thu hồi đối tượng ở cloud, cluster hoặc hệ thống bên ngoài. Hai thao tác có thể liên quan nhưng không đồng nghĩa.

Ví dụ, database có thể đã bị xóa ở cloud nhưng bản ghi resource vẫn được giữ ở trạng thái Deleted để kiểm toán. Một service có thể được archived trong catalog dù repository còn tồn tại để lưu mã nguồn. Vì vậy, quy trình xóa phải nói rõ đang xóa dữ liệu nào và hệ thống nào chịu trách nhiệm.

### 9.1. Phân biệt archive, soft delete và hard delete

| Hành động | Hành vi | Khi phù hợp |
|---|---|---|
| Archive | Giữ bản ghi và lịch sử, bỏ khỏi danh mục hoạt động | Dịch vụ đã ngừng nhưng cần tra cứu |
| Soft delete | Đánh dấu xóa, ẩn khỏi thao tác thông thường nhưng giữ dữ liệu trong thời hạn | Cần cửa sổ khôi phục hoặc chờ retention |
| Hard delete | Xóa dữ liệu theo chính sách, có thể không khôi phục được | Đã hết thời hạn lưu giữ và được phép xóa |

Soft delete thường hữu ích để tránh xóa nhầm và hỗ trợ khôi phục. Hard delete cần được kiểm soát bởi retention, legal hold, chính sách bảo mật và quyền xóa. Không phải mọi metadata đều có thể xóa cùng thời điểm; audit record có thể cần giữ lâu hơn dữ liệu hiển thị.

### 9.2. Kiểm tra dependency trước khi xóa

Trước khi xóa một mục, IDP cần kiểm tra:

1. Có dịch vụ, component hoặc resource nào đang tham chiếu đến mục này không?
2. Có API consumer, event subscriber hoặc pipeline nào còn sử dụng không?
3. Có alert, dashboard, runbook hoặc ticket đang liên kết không?
4. Có tài nguyên dùng chung hoặc dữ liệu cần giữ không?
5. Có yêu cầu legal hold, backup hoặc retention nào áp dụng không?
6. Ai có quyền phê duyệt và ai chịu trách nhiệm xác nhận?

Nếu còn dependency, hệ thống nên chặn thao tác hoặc yêu cầu giải quyết từng liên kết. Không nên tự động cascade delete qua các resource dùng chung hoặc dịch vụ khác.

### 9.3. Quy trình xóa có kiểm soát

Một luồng xóa có thể gồm:

1. Người có quyền gửi yêu cầu xóa, nêu mục tiêu, lý do và phạm vi.
2. IDP kiểm tra trạng thái, owner và dependency.
3. Policy đánh giá quyền xóa, retention, legal hold và mức độ quan trọng.
4. Nếu cần, gửi yêu cầu phê duyệt tới owner, security hoặc data custodian.
5. Đưa mục vào trạng thái DeletionPending và ngừng các thao tác tạo mới.
6. Thu hồi hoặc chuyển giao tài nguyên theo từng hệ thống đích.
7. Xác minh kết quả, ghi nhận các phần thất bại hoặc còn tồn tại.
8. Thực hiện soft delete hoặc hard delete theo chính sách.
9. Lưu audit event và thông báo kết quả cho người yêu cầu.

Nếu một bước thu hồi tài nguyên thất bại, catalog không nên báo Deleted hoàn toàn. Trạng thái cần thể hiện phần nào đã hoàn tất, phần nào đang chờ xử lý để đội vận hành không nhầm lẫn.

~~~mermaid
flowchart TD
    A["Yêu cầu xóa mục catalog"] --> B["Kiểm tra owner và quyền"]
    B --> C["Kiểm tra dependency và retention"]
    C --> D{"Có phụ thuộc hoặc legal hold?"}
    D -- "Có" --> E["Chặn hoặc yêu cầu giải quyết/ngoại lệ"]
    D -- "Không" --> F{"Cần phê duyệt?"}
    F -- "Có" --> G["Xin phê duyệt"]
    G --> H{"Được chấp thuận?"}
    H -- "Không" --> I["Từ chối và lưu lý do"]
    H -- "Có" --> J["Đánh dấu DeletionPending"]
    F -- "Không" --> J
    J --> K["Thu hồi hoặc chuyển giao tài nguyên"]
    K --> L{"Đã xác minh hoàn tất?"}
    L -- "Chưa" --> M["Giữ trạng thái xử lý và mở tác vụ khắc phục"]
    L -- "Rồi" --> N["Soft delete hoặc hard delete theo policy"]
    N --> O["Lưu audit và thông báo kết quả"]
~~~

## 10. Chính sách lưu giữ và bảo vệ dữ liệu

Catalog có thể chứa thông tin nội bộ như repository riêng tư, sơ đồ phụ thuộc, endpoint, nhóm owner, phân loại dữ liệu và liên kết công cụ. Một số trường có thể nhạy cảm dù bản thân chúng không phải secret. Cần áp dụng quyền đọc theo vai trò và phạm vi tổ chức.

Chính sách retention nên phân biệt:

- Metadata catalog đang hoạt động.
- Hồ sơ dịch vụ đã archived.
- Lịch sử owner và relationship.
- Audit event về thay đổi và xóa.
- Log, trace, metric và dữ liệu vận hành.
- Backup hoặc snapshot tài nguyên.
- Dữ liệu cá nhân hoặc thông tin cần xóa theo yêu cầu hợp lệ.

Mỗi loại dữ liệu có mục đích, thời hạn và quyền truy cập riêng. Không nên giữ mọi thứ vô thời hạn chỉ vì storage rẻ; cũng không nên xóa audit record cần thiết chỉ vì mục catalog đã bị xóa.

Trước hard delete, cần kiểm tra legal hold và các yêu cầu lưu giữ có liên quan. Khi cần xóa dữ liệu nhạy cảm, có thể phải xóa hoặc ẩn dữ liệu ở nhiều hệ thống: catalog, search index, cache, event store, backup và công cụ bên ngoài. Quy trình cần chỉ rõ hệ thống nào đã hoàn tất và phần nào còn nằm trong thời hạn retention.

## 11. API và tự động hóa vòng đời catalog

Các thao tác vòng đời nên được cung cấp qua API để portal, CLI, template và automation dùng cùng một hợp đồng. API cần xác thực người gọi, phân quyền theo đối tượng, kiểm tra trạng thái hiện tại và ghi audit.

| Thao tác | Mục đích | Kiểm soát quan trọng |
|---|---|---|
| Register | Tạo bản ghi mới | Trùng ID/slug, owner, schema validation |
| Update | Cập nhật metadata | Field ownership, optimistic concurrency |
| Transfer owner | Chuyển trách nhiệm | Xác nhận bên nhận và phê duyệt |
| Deprecate | Công bố ngừng khuyến nghị | Successor, thời hạn và consumer |
| Retire | Bắt đầu kết thúc dịch vụ | Dependency, traffic, resource và quyền |
| Archive | Giữ lịch sử, bỏ khỏi danh mục hoạt động | Điều kiện ngừng hoạt động và retention |
| Restore | Khôi phục mục đã archive hoặc soft delete | Owner, repository và policy còn hợp lệ |
| Delete | Xóa bản ghi theo chính sách | Dependency, approval, legal hold, audit |

Ví dụ request chuyển owner:

~~~http
POST /platform/v1/catalog/services/svc-order/ownership-transfers
Content-Type: application/json
~~~

~~~json
{
  "targetTeamId": "team-commerce-platform",
  "reason": "Reorganization of service ownership",
  "effectiveAt": "2026-12-15T00:00:00Z",
  "handoverRequestId": "req-ownership-1042"
}
~~~

API có thể trả về mã yêu cầu và trạng thái workflow. Chuyển owner có thể là thao tác kéo dài vì cần xác nhận, phê duyệt và cập nhật nhiều hệ thống. Không nên trả thành công cuối cùng ngay khi mới tiếp nhận request.

Ví dụ yêu cầu archive:

~~~json
{
  "reason": "Service replaced by svc-order-v2",
  "successorServiceId": "svc-order-v2",
  "ownerConfirmation": true,
  "dependencyReviewId": "review-archive-208"
}
~~~

Với thao tác có tác động lớn như xóa, API nên hỗ trợ dry-run hoặc preflight để trả về dependency, policy và bước cần làm trước khi thực hiện. Yêu cầu cần có idempotency key để retry an toàn nếu client mất kết nối sau khi gửi.

## 12. Đồng bộ catalog với hệ thống khác

Service catalog hiếm khi là nơi duy nhất lưu thông tin dịch vụ. Repository có thể chứa manifest; CI/CD biết lần triển khai gần nhất; Kubernetes phản ánh workload; cloud provider quản lý tài nguyên; hệ thống danh tính quản lý team; công cụ quan sát lưu dashboard và alert.

Để giữ dữ liệu nhất quán, cần:

- Chỉ định nguồn có thẩm quyền cho từng trường.
- Dùng ID ổn định để ghép bản ghi giữa các hệ thống.
- Phân biệt metadata do owner khai báo với trạng thái được phát hiện tự động.
- Xử lý event lặp, đến trễ và sai thứ tự.
- Đồng bộ theo sự kiện kết hợp đối soát định kỳ.
- Ghi nhận nguồn và thời điểm cập nhật.
- Không tự động xóa mục catalog chỉ vì một nguồn dữ liệu tạm thời không truy cập được.

Ví dụ, repository bị xóa có thể là dấu hiệu dịch vụ đã nghỉ, nhưng cũng có thể do repository được chuyển sang tổ chức mới. IDP nên đưa bản ghi vào trạng thái cần xác minh thay vì tự động archive hoặc delete.

### 12.1. Xử lý xung đột metadata

Nếu owner sửa tên dịch vụ trong catalog trong khi pipeline đồng bộ manifest ghi lại tên cũ, nền tảng cần có quy tắc giải quyết. Một số cách:

- Quy định manifest là nguồn chính cho tên kỹ thuật, còn catalog là nguồn chính cho display name.
- Dùng field-level ownership để chỉ nguồn được ủy quyền mới có thể cập nhật trường tương ứng.
- Phát hiện drift và yêu cầu owner xác nhận thay vì âm thầm ghi đè.
- Ghi lịch sử giá trị cũ, giá trị mới và nguồn thay đổi.

Đồng bộ không nên biến thành cuộc đua giữa nhiều hệ thống ghi cùng một trường. Nguồn có thẩm quyền cần được công bố và thực thi trong API.

## 13. Phân quyền và kiểm toán

Các hành động trong vòng đời có mức độ tác động khác nhau. Đăng ký bản nháp có thể cho phép mọi developer; công bố service production có thể cần owner review; chuyển owner cần xác nhận của nhóm nhận; hard delete có thể cần quyền quản trị và phê duyệt riêng.

| Vai trò | Đăng ký/draft | Cập nhật metadata | Chuyển owner | Archive | Hard delete |
|---|---|---|---|---|---|
| Developer | Có thể đề xuất | Trường được phép | Có thể đề xuất | Không mặc định | Không |
| Service owner | Có | Trong phạm vi service | Có thể khởi tạo/xác nhận | Có thể yêu cầu | Theo policy |
| Receiving owner | Không | Sau khi nhận bàn giao | Xác nhận tiếp nhận | Theo quyền owner | Theo policy |
| Catalog administrator | Có | Có | Điều phối hoặc xử lý ngoại lệ | Có | Chỉ khi được ủy quyền |
| Security/data custodian | Theo phạm vi | Trường thuộc trách nhiệm | Review khi cần | Review khi cần | Phê duyệt theo retention |

Quyền cụ thể phụ thuộc chính sách tổ chức. Nên dùng least privilege, kiểm tra cả quyền trên đối tượng và quyền thực hiện hành động. Người dùng có quyền cập nhật mô tả không mặc nhiên có quyền đổi owner hoặc xóa service.

Audit record nên ghi:

- Đối tượng và hành động.
- Người hoặc workload thực hiện.
- Giá trị trước và sau khi thay đổi ở phạm vi cần thiết.
- Lý do, request ID và approval ID.
- Thời điểm, nguồn và kết quả.
- Các hệ thống đích đã được cập nhật.

Audit cần chống sửa đổi trái phép và có retention phù hợp. Không nên ghi secret hoặc dữ liệu nhạy cảm vào audit payload; chỉ lưu tham chiếu an toàn nếu cần.

## 14. Khôi phục mục catalog

Khôi phục (restore) hữu ích khi archive hoặc soft delete được thực hiện nhầm, hoặc một dịch vụ quay lại hoạt động. Khôi phục không chỉ đổi trạng thái thành Active.

Trước khi restore, cần kiểm tra:

- Repository và mã nguồn còn hợp lệ.
- Owner hiện tại đã được xác nhận.
- API, tài liệu và dashboard còn chính xác.
- Tài nguyên cần thiết đã tồn tại hoặc có kế hoạch cấp phát lại.
- Quan hệ phụ thuộc không còn trỏ đến đối tượng đã bị xóa.
- Policy hiện tại vẫn được đáp ứng.
- Các consumer có cần thông báo rằng dịch vụ đã hoạt động trở lại hay không.

Nếu dịch vụ đã bị hard delete theo chính sách, restore có thể không khả thi. Trong trường hợp đó, nên tạo mục mới với ID mới và liên kết lịch sử tới mục cũ bằng quan hệ successor hoặc restored-from.

## 15. Ví dụ end-to-end: bàn giao và ngừng một dịch vụ

Giả sử đội Commerce đang sở hữu order-service. Tổ chức tái cấu trúc và chuyển dịch vụ sang team Commerce Platform. Sau đó, phiên bản cũ được thay bằng một service mới.

**Bước 1: Đăng ký và công bố.** Dịch vụ hiện tại đã có ID, repository, owner, system, API, runbook và dashboard trong catalog. Metadata đã được xác minh và trạng thái là Active.

**Bước 2: Chuyển owner.** Team Commerce tạo yêu cầu bàn giao. Team Commerce Platform xác nhận tiếp nhận. Workflow kiểm tra quyền trên repository, pipeline, cloud resource, secret, alert và tài liệu. Các bên thống nhất ngày hiệu lực và kế hoạch chuyển on-call.

**Bước 3: Xác minh.** Catalog cập nhật owner mới; quyền truy cập và notification route được chuyển; team mới xác nhận truy cập được dashboard và runbook. Lịch sử owner cũ được giữ lại.

**Bước 4: Công bố deprecation.** Một service mới được phát hành thay thế. Catalog đánh dấu service cũ Deprecated, chỉ rõ successor và thời hạn chuyển consumer.

**Bước 5: Retire.** Consumer được chuyển sang service mới; traffic, event subscription và tài nguyên được xử lý. Workflow xác nhận không còn dependency đang hoạt động.

**Bước 6: Archive.** Mục cũ chuyển sang Archived. Catalog giữ ID, owner cuối cùng, thời điểm archive, lý do và liên kết tới service thay thế.

**Bước 7: Xóa theo retention.** Sau khi hết thời hạn lưu giữ và không còn legal hold, quản trị viên có thẩm quyền có thể yêu cầu xóa dữ liệu catalog theo policy. Audit record được giữ theo thời hạn riêng.

Luồng này cho thấy ownership transfer, deprecation, archive và delete là các bước khác nhau. Mỗi bước giải quyết một mục tiêu quản trị riêng và cần bằng chứng hoàn tất trước khi chuyển tiếp.

## 16. Đo lường chất lượng vòng đời catalog

Một catalog tốt cần được đánh giá theo độ chính xác, khả năng tìm kiếm và mức độ cập nhật, không chỉ theo tổng số mục đã đăng ký.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ mục Active có owner hợp lệ | Số mục Active có owner được xác minh / tổng mục Active | Đo khả năng xác định trách nhiệm |
| Tỷ lệ metadata đầy đủ | Số mục đạt trường bắt buộc theo loại / tổng mục cần quản lý | Đo chất lượng catalog |
| Thời gian đăng ký đến Active | Từ lúc gửi đề xuất đến khi công bố | Đo độ thuận tiện của onboarding |
| Thời gian hoàn tất ownership transfer | Từ lúc yêu cầu đến khi xác minh bàn giao | Phát hiện điểm nghẽn chuyển giao |
| Tỷ lệ owner xác nhận định kỳ | Mục được owner xác nhận trong kỳ / mục cần xác nhận | Đo độ tươi của dữ liệu |
| Số bản ghi không có owner | Đếm mục thiếu hoặc owner không còn hợp lệ | Phát hiện orphan |
| Tỷ lệ dependency hợp lệ | Quan hệ còn đúng / tổng quan hệ cần kiểm tra | Đo độ tin cậy của graph |
| Thời gian từ retire đến archive | Đo khoảng thời gian kết thúc dịch vụ | Theo dõi tồn đọng trong vòng đời |
| Số yêu cầu xóa bị chặn vì dependency | Đếm theo loại dependency | Phát hiện liên kết chưa được xử lý |
| Tỷ lệ khôi phục sau archive | Số mục được restore / số mục archived | Có thể chỉ ra archive quá sớm hoặc phân loại chưa đúng |

Chỉ số cần được phân tách theo criticality và loại dịch vụ. Một service batch chạy theo tháng không nên bị đánh giá là stale chỉ vì không có traffic hằng ngày. Tỷ lệ restore cao không nhất thiết là xấu nếu có quy trình lưu trữ nhằm hỗ trợ dịch vụ theo mùa, nhưng có thể cho thấy tiêu chí archive chưa đủ chính xác.

## 17. Những sai lầm thường gặp

- **Coi catalog là danh sách tĩnh:** dữ liệu nhanh chóng lỗi thời khi owner, repository và dependency thay đổi.
- **Cho phép đăng ký không có owner:** không ai chịu trách nhiệm cập nhật hoặc xử lý sự cố.
- **Đổi owner chỉ trong một trường metadata:** quyền, on-call, tài liệu và tài nguyên vẫn thuộc nhóm cũ.
- **Nhầm trạng thái deployment với lifecycle:** workload tạm thời không tồn tại không có nghĩa service đã archived.
- **Archive thay cho deprecation:** consumer không có thời gian hoặc hướng dẫn di chuyển.
- **Xóa catalog cùng lúc với xóa tài nguyên:** mất audit và lịch sử phụ thuộc cần thiết.
- **Cascade delete không kiểm tra consumer:** có thể xóa nhầm tài nguyên dùng chung.
- **Không có soft delete hoặc preflight:** một thao tác nhầm khó khôi phục.
- **Không giữ lịch sử ownership:** khó xác định trách nhiệm ở thời điểm xảy ra sự cố.
- **Đồng bộ hai chiều không có nguồn chuẩn:** metadata liên tục bị ghi đè và khó giải thích.
- **Giữ bản ghi archived trong kết quả mặc định:** làm người dùng khó phân biệt dịch vụ đang hoạt động.
- **Hard delete không xét retention và legal hold:** có thể vi phạm chính sách lưu giữ hoặc xóa dữ liệu cần thiết.

## 18. Lộ trình xây dựng quản lý vòng đời catalog

Đội nền tảng có thể triển khai theo từng giai đoạn:

1. **Chuẩn hóa resource model:** định nghĩa loại đối tượng, ID ổn định, owner, lifecycle state và relationship.
2. **Thiết lập đăng ký:** tạo template, manifest hoặc API để đăng ký; kiểm tra trùng lặp và owner.
3. **Xác minh và công bố:** áp dụng metadata requirements theo loại dịch vụ và criticality.
4. **Quản lý owner:** xây dựng quy trình chuyển giao, xác nhận team nhận và cập nhật quyền liên quan.
5. **Công bố deprecation:** hỗ trợ successor, thời hạn và dependency review.
6. **Triển khai archive và restore:** giữ lịch sử, bộ lọc tìm kiếm và điều kiện khôi phục.
7. **Thiết kế delete workflow:** preflight, approval, retention, legal hold, soft delete và hard delete.
8. **Tích hợp hệ thống:** đồng bộ repository, directory, CI/CD, cloud và observability theo nguồn có thẩm quyền.
9. **Đo lường chất lượng:** theo dõi owner validity, metadata completeness, stale records và thời gian xử lý.
10. **Cải tiến định kỳ:** dùng dữ liệu và phản hồi để giảm thao tác thủ công, làm rõ policy và tối ưu trải nghiệm.

Nên bắt đầu từ một nhóm dịch vụ có owner rõ ràng, thử nghiệm đăng ký và ownership transfer trước, sau đó mở rộng sang archive/delete khi đã có dependency graph, audit và retention policy đủ tin cậy.

## 19. Kết luận

Quản lý vòng đời service catalog bao gồm đăng ký và xác minh metadata, cập nhật trong thời gian hoạt động, chuyển giao chủ sở hữu, deprecation, retiring, archive, restore và delete. Mỗi bước cần có trạng thái, điều kiện, quyền thực hiện, người chịu trách nhiệm và dấu vết kiểm toán rõ ràng.

Phân biệt archive với delete và phân biệt mục catalog với tài nguyên vật lý giúp tránh mất lịch sử hoặc xóa nhầm đối tượng đang được sử dụng. Khi IDP liên kết catalog với dependency graph, repository, hệ thống danh tính, CI/CD và công cụ vận hành, các thay đổi vòng đời có thể được thực hiện nhất quán và có thể truy vết. Điều đó giữ cho service catalog phản ánh đúng hệ thống đang tồn tại và hỗ trợ lập trình viên tìm đúng dịch vụ, đúng chủ sở hữu và đúng hướng dẫn tại mọi thời điểm.
