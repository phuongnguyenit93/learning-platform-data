# Liên kết catalog với APM, SLO, monitors và incidents

Một bản ghi Catalog có owner và runbook mới chỉ là điểm bắt đầu. Khi có sự cố, người trực cần đi từ service đến hiệu năng hiện tại, mục tiêu độ tin cậy, cảnh báo liên quan và quá trình phối hợp xử lý. Các đường đi này chỉ đáng tin khi cùng nói về đúng service, môi trường và khoảng thời gian.

Datadog tập hợp dữ liệu hiệu năng và ngữ cảnh vận hành quanh service. Trang service có các phần về monitor, SLO và incident; Catalog cũng giúp mở ra các tài nguyên điều tra và tìm owner của các dependency. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/), [Improve Incident Response](https://docs.datadoghq.com/internal_developer_portal/use_cases/incident_response/)

Bài này dùng service minh họa `checkout-api` ở `env:prod`. Mục tiêu là xây dựng một chuỗi liên kết có thể kiểm tra từ hai phía. Các tên metric, URL và giá trị cấu hình là ví dụ học tập, không phải tài nguyên đã tồn tại trong một tài khoản Datadog cụ thể.

## 1. Hiểu mỗi đối tượng trả lời câu hỏi nào

| Đối tượng | Vai trò trong chuỗi điều tra | Điều không thể suy ra chỉ từ việc nó xuất hiện |
|---|---|---|
| Catalog entity | Định danh, sở hữu, tài liệu và quan hệ kiến trúc | Dịch vụ đã gửi đủ telemetry hoặc đang phục vụ tốt |
| APM service | Hiệu năng và các request/resource được quan sát | Toàn bộ trải nghiệm người dùng đã được đo đầy đủ |
| SLO | Mức đạt của một SLI theo mục tiêu và cửa sổ | Mọi dependency đều khỏe ngay lúc này |
| Monitor | Đánh giá một điều kiện và quản lý trạng thái cảnh báo | Có incident hoặc người trực đã tham gia xử lý |
| Incident | Ghi nhận ảnh hưởng, phối hợp, timeline và việc khắc phục | Nguyên nhân đã được xác định chỉ vì một service được gắn vào |

Mối liên kết không làm các đối tượng trở thành một. SLO có thể dựa trên metric, trạng thái monitor hoặc các time slice tùy loại. Một monitor cũng có thể đo một chỉ dấu tài nguyên, trong khi SLO bảo vệ một kết quả của người dùng. Incident là nơi theo dõi quá trình ứng phó, không thay thế phép tính SLI.

```mermaid
flowchart LR
    C[Catalog: định danh và owner] --> A[APM: hiệu năng và request]
    C --> S[SLO: mức đạt và error budget]
    C --> M[Monitors: điều kiện đang báo]
    C --> I[Incidents: ảnh hưởng và phối hợp]
    M -->|bằng chứng phát hiện| I
    S -->|ngữ cảnh độ tin cậy| I
    A -->|trace và dependency để điều tra| I
```

Sơ đồ biểu thị đường điều hướng và nguồn bằng chứng. Nó không nói rằng mỗi monitor tự tạo incident, hoặc một incident tự sửa trạng thái của các monitor.

## 2. Chốt định danh chung trước khi thêm liên kết

Tạo một bảng quy ước nhỏ cho service:

| Vị trí | Giá trị minh họa |
|---|---|
| Tên entity Catalog | `checkout-api` |
| Tên hiển thị | `Checkout API` |
| Service tag trong telemetry | `service:checkout-api` |
| Môi trường đang bảo vệ | `env:prod` |
| Phiên bản triển khai để điều tra | `version:2026.11.29.1` |
| Team phụ trách | `checkout-team` |

`displayName` giúp người đọc nhận diện service, nhưng không thay định danh kỹ thuật. Đặt Catalog tên `checkout-service` trong khi APM phát `service:checkout-api` có thể làm hai phần dữ liệu không nối như mong muốn.

Datadog yêu cầu tên trong định nghĩa entity khớp định danh chính của telemetry để tự động tương quan; với phần lớn service, đó là giá trị tag `service`. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/)

### Dùng service, env và version đúng vai trò

Unified Service Tagging nối telemetry bằng ba tag dành riêng: `service`, `env`, `version`. Chúng hỗ trợ đi giữa traces, metrics, logs và phân tích theo môi trường hoặc bản triển khai. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Ở ứng dụng sử dụng Datadog SDK phù hợp, cấu hình runtime có thể bao gồm:

```text
DD_SERVICE=checkout-api
DD_ENV=prod
DD_VERSION=2026.11.29.1
```

Đây là các giá trị minh họa để đưa vào cơ chế triển khai phù hợp, không phải lệnh cần chạy nguyên khối. Cách truyền biến, label và tag phụ thuộc môi trường và SDK. Sau khi cấu hình, phải xem dữ liệu thực sự đã đến với giá trị nào; việc một biến có trong manifest chưa chứng minh mọi nguồn log, metric và trace đều đã dùng nó.

Giữ tên service ổn định qua các bản phát hành nếu trách nhiệm của service không đổi. Dùng `version` để phân tích thay đổi phiên bản. Nếu đưa mỗi version vào tên service, owner, SLO, monitor và incident dễ bị chia thành nhiều định danh cần duy trì.

Cũng cần thống nhất `prod` và `production`; chúng là hai giá trị khác nhau trong bộ lọc. Khi chuyển từ một panel sang APM, kiểm tra môi trường và khoảng thời gian được giữ lại hay cần chọn lại, thay vì chỉ nhìn tên service ở tiêu đề.

## 3. Từ Catalog đến APM: nối đúng dịch vụ và ngữ cảnh

Định nghĩa Catalog cho ví dụ có thể chứa metadata như sau:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Tiếp nhận yêu cầu đặt hàng và trả trạng thái xử lý.
  owner: checkout-team
  links:
    - name: Runbook checkout
      type: runbook
      url: https://docs.example.com/runbooks/checkout
spec:
  lifecycle: production
  type: http
```

URL dùng miền ví dụ, cần được thay bằng tài liệu thật khi áp dụng. Liên kết runbook là đường điều hướng. Liên kết telemetry lại dựa vào định danh và dữ liệu sản phẩm; thêm một URL APM vào metadata không sửa được sai lệch service tag.

Khi mở APM từ service, đối chiếu:

1. Service được chọn là `checkout-api`, không phải tên hiển thị tương tự của service khác.
2. Môi trường là `prod` và khoảng thời gian chứa hoạt động cần xem.
3. Request rate, error rate và duration có dữ liệu phù hợp với hoạt động thực tế.
4. Resource hoặc operation đang xem có đúng tuyến xử lý liên quan không.
5. Dependency và trace giúp đi tiếp tới thành phần liên quan, không chỉ dừng ở biểu đồ tổng.

Nếu không thấy dữ liệu APM, kiểm tra tại nguồn: service có được instrument, còn phát dữ liệu trong phạm vi đang chọn và có định danh đúng không? Catalog có metadata không đồng nghĩa service bắt buộc đã có APM. Tài liệu troubleshooting của Datadog cũng yêu cầu kiểm tra môi trường, primary tags và hoạt động hiệu năng gần đây khi service instrumented không xuất hiện như dự kiến. [Troubleshooting Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/troubleshooting/)

Service Map sử dụng service tag để nối APM với các phần khác của Datadog. Tuy vậy, cạnh phụ thuộc và lưu lượng trên bản đồ là ngữ cảnh quan sát, không tự chứng minh thành phần bên phải của sơ đồ là nguyên nhân của mọi sự cố. [Service Map](https://docs.datadoghq.com/tracing/services/services_map/)

## 4. Liên kết SLO bằng service tag và kiểm tra riêng SLI

Một SLO cần được nối với service để người đọc tìm được mục tiêu độ tin cậy từ ngữ cảnh vận hành. Theo hướng dẫn troubleshooting Catalog, phần Setup Guidance đếm các SLO có tag `service`; giá trị tag phải khớp tên service trong các sản phẩm như APM hoặc USM. [Troubleshooting Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/troubleshooting/)

Với SLO availability của `checkout-api`, danh sách tag tổ chức có thể là:

```text
service:checkout-api
env:prod
team:checkout-team
journey:submit-order
sli:availability
```

Danh sách này thuộc tài nguyên SLO. Nó không phải một document Catalog đầy đủ và không có nghĩa tự tạo field `spec.slos` trong định nghĩa service.

### Tag liên kết không sửa query của SLO

Có hai quyết định cần kiểm tra riêng:

| Quyết định | Câu hỏi |
|---|---|
| Liên kết tài nguyên | SLO này có được nhận diện là liên quan đến `checkout-api` không? |
| Phạm vi phép đo | Good/bad events hoặc điều kiện thời gian của SLO có thực sự đo đúng `checkout-api` ở production không? |

Giả sử team có metric sự kiện riêng cho kết quả gửi đơn. Đặc tả minh họa có thể là:

```text
Good = số sự kiện kết quả tốt, scope env:prod và service:checkout-api
Bad  = số sự kiện kết quả không tốt, cùng scope
SLI  = Good / (Good + Bad)
```

Đây là ký hiệu mô tả phép đo, không phải query API có thể gửi nguyên khối. Nguồn metric phải thực sự có các tag và phân loại sự kiện tương ứng.

Nếu SLO được gắn tag `service:checkout-api` nhưng query chỉ lọc `env:prod` trên một metric chung toàn hệ thống, nó có thể xuất hiện cạnh checkout trong khi tính cả các service khác. Thêm tag liên kết không làm mẫu số tự thu hẹp. Ngược lại, SLO có query đúng nhưng thiếu tag liên kết có thể khó tìm từ Catalog dù giá trị SLI vẫn được tính theo query đã khai báo.

### SLO của service và SLO của hành trình

Một hành trình đặt hàng có thể đi qua frontend, checkout, thanh toán và xử lý bất đồng bộ. SLO hành trình có thể liên quan đến `checkout-api`, nhưng điều đó chưa có nghĩa nó là availability riêng của mọi request checkout.

Đặt tên và mô tả để người đọc nhận ra:

- Đang đo service hay kết quả của cả hành trình.
- Đơn vị là request, lần thử logic hoặc thời gian.
- Môi trường, nhóm người dùng và phần bị loại trừ.
- Mục tiêu và cửa sổ đánh giá.
- Owner của phép đo và người xử lý khi nó suy giảm.

Nếu cùng một SLO được dùng làm ngữ cảnh cho nhiều thành phần, tránh diễn giải giá trị tổng hợp thành phép đo độc lập của từng thành phần. Các liên kết runbook hoặc dashboard có thể bổ sung giải thích phạm vi này.

Danh sách SLO của Datadog hỗ trợ tìm và nhóm theo service, team và các tag khác. Với SLO có service tag, burn-rate indicator còn có đường đi tới service page để điều tra. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

### Liên kết SLO chưa tạo ra cảnh báo vận hành

Một SLO hiện trên service page không tự chứng minh đã có monitor error budget hoặc burn rate phù hợp. Cần kiểm tra tài nguyên alert, điều kiện đánh giá và cách thông báo. Ngược lại, một SLO alert monitor tham chiếu SLO ID không được đổi đối tượng đo chỉ bằng cách sửa tag `service` của monitor.

Do đó, nên kiểm tra một chuỗi đầy đủ: service → SLO → monitor cảnh báo của SLO, rồi từ monitor quay lại đúng SLO. Mỗi bước cần giữ được định danh và giải thích được phạm vi, thay vì chỉ mở ra một trang có tên gần giống.

## 5. Liên kết monitor: association, query và notification

Datadog gắn monitor với APM service khi `service:<SERVICE_NAME>` có trong metadata tag của monitor, có trong query, hoặc query được group theo service. Synthetic test cũng có thể gắn service tag để liên kết. Đây là các cách nối được tài liệu Service Page mô tả, không phải yêu cầu phải có đồng thời mọi cách. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/)

Tuy nhiên, với một monitor cụ thể, cần tách ba lớp:

| Lớp | Ví dụ | Tác dụng |
|---|---|---|
| Query dữ liệu | Lọc `service:checkout-api,env:prod` | Chọn dữ liệu để đánh giá |
| Monitor tags | `service:checkout-api`, `team:checkout-team` | Liên kết, tổ chức và hỗ trợ định tuyến theo cấu hình |
| Notification | Người nhận, kênh hoặc policy của monitor | Quyết định ai được thông báo khi có chuyển trạng thái |

Tài liệu tagging của Datadog nhấn mạnh monitor tags tách biệt với metric tags. Tag dùng để lọc metric phải nằm trong phần scope của query; tag gán cho tài nguyên monitor không tự biến thành bộ lọc dữ liệu. [Using Tags](https://docs.datadoghq.com/getting_started/tagging/using_tags/)

### Một query có scope rõ ràng

Giả sử ứng dụng phát metric COUNT tùy biến `learning.checkout.failures`, mỗi sự kiện là một kết quả không tốt theo quy ước đã thống nhất. Query monitor minh họa đếm trong năm phút:

```text
sum(last_5m):sum:learning.checkout.failures{env:prod,service:checkout-api}.as_count() > 20
```

Ngưỡng 20 chỉ minh họa cấu trúc. Đây là số sự kiện không tốt, không phải 20% lỗi và không phải burn rate. Metric phải được phát đúng kiểu, đúng đơn vị và có tag được dùng trong query. Với dịch vụ có traffic thay đổi lớn, team cần xem số đếm tuyệt đối có phản ánh đúng điều muốn cảnh báo không.

Monitor này có thể được gắn thêm:

```text
service:checkout-api
env:prod
team:checkout-team
signal:checkout-failures
```

Một cấu hình dễ gây hiểu nhầm là giữ các monitor tags trên nhưng bỏ `service:checkout-api` khỏi query dùng metric chung. Khi ấy nhãn nói checkout nhưng query có thể đo mọi service production. Lỗi nằm ở phạm vi dữ liệu, không phải ở việc Catalog chưa hiển thị đúng nhãn.

### Khi query có nhiều nhóm service

Một monitor group theo service có thể tạo nhiều nhóm trạng thái. Khi đi từ Catalog đến monitor, mở đúng nhóm và khoảng thời gian liên quan trước khi đọc số liệu. Không dùng trạng thái của một nhóm khác để kết luận cho checkout.

Tổng số monitor trong Setup Guidance cũng không nhất thiết bằng mọi monitor tìm được trong tài khoản. Datadog nêu phần đếm này không bao gồm muted monitors và groups. Khi số đếm không khớp kỳ vọng, cần xem điều kiện hiển thị, trạng thái mute và cách liên kết thay vì tạo thêm monitor trùng. [Troubleshooting Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/troubleshooting/)

Có thể tìm monitor theo tag tài nguyên bằng cú pháp search riêng, ví dụ:

```text
tag:"service:checkout-api" tag:"env:prod"
```

Đây là tìm kiếm monitor, khác với filter bên trong một metric query. Dùng đúng ngôn ngữ tìm kiếm cho đúng sản phẩm. [Search Monitors](https://docs.datadoghq.com/monitors/manage/search/)

### Owner không thay cấu hình gọi trực

Owner trong Catalog giúp biết ai chịu trách nhiệm; tag team trên monitor giúp tổ chức tài nguyên. Để bảo đảm khi có alert sẽ đến đúng người, vẫn cần kiểm tra notification hoặc quy tắc định tuyến đang áp dụng. Một runbook link hoặc tên team trên entity không tự chứng minh đã có ca trực và kênh thông báo hoạt động.

Khi bàn giao, người nhận cần mở được monitor từ service và đi tiếp tới runbook, hiểu rõ metric, threshold và scope đang đo. Mục tiêu là giảm thời gian tìm ngữ cảnh, không chỉ tăng số tài nguyên được gắn cùng một tag.

## 6. Liên kết incident bằng dịch vụ bị ảnh hưởng và bằng chứng

Catalog tích hợp với Datadog Incident Management để xem các incident liên quan trong phần Reliability của service details. Tài liệu cũng yêu cầu gắn đúng thông tin service cho incident để dữ liệu theo service chính xác; dữ liệu incident từ PagerDuty cần tích hợp được thiết lập riêng. [Improve Incident Response](https://docs.datadoghq.com/internal_developer_portal/use_cases/incident_response/)

Trong Incident Management, **Services** là một property mặc định. Khi APM được cấu hình, danh sách giá trị của field này dùng tên APM service; **Teams** là một field khác, lấy từ các team của tổ chức. [Property Fields](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/)

Với sự cố checkout production, cần giữ được các thông tin:

| Thông tin | Nội dung minh họa |
|---|---|
| Services | `checkout-api` là dịch vụ có ảnh hưởng đã được xác nhận |
| Teams | Team tham gia hoặc chịu trách nhiệm theo quy trình tổ chức |
| Môi trường | Production, ghi ở mô tả hoặc property môi trường đã thống nhất |
| Tác động người dùng | Một phần lần gửi đơn chậm hoặc không có kết luận đúng hạn |
| Khoảng ảnh hưởng | Thời điểm bắt đầu và kết thúc theo bằng chứng |
| Nguồn phát hiện | Monitor hoặc báo cáo người dùng liên quan |
| Bằng chứng điều tra | Đồ thị, trace, log, SLO và các mốc thay đổi |

Bảng này là mẫu nội dung, không phải JSON payload của Incident API. Field `Services` không được thay bằng một tag team hoặc tên hiển thị tùy ý chỉ để thông tin trông đồng nhất.

### Dịch vụ bị ảnh hưởng khác với nguyên nhân gốc

Nếu người dùng không đặt được hàng ở `checkout-api`, có thể ghi nhận checkout là service bị ảnh hưởng ngay khi có bằng chứng. Việc thấy latency cao ở dependency `payments-api` mới là hướng điều tra; chưa đủ để khẳng định mọi lỗi thuộc team thanh toán.

Chỉ thêm các service khác vào phạm vi ảnh hưởng khi có cơ sở phù hợp với cách tổ chức định nghĩa field. Không gắn tất cả service trên dependency map vào incident theo thói quen. Việc đó có thể làm lịch sử incident của các service ít liên quan trở nên khó đọc và khiến báo cáo theo service sai ý nghĩa.

Một incident ảnh hưởng nhiều service có thể có nhiều giá trị Services, nhưng cùng tên service không tự nói rõ môi trường. Nếu service dùng định danh chung cho prod và staging, ghi môi trường và scope tác động đủ rõ. Khi mở service page ở prod, cũng cần đọc lại phạm vi incident thay vì suy luận mọi trường trên incident đã tự lọc theo dropdown môi trường của APM.

### Monitor alert không tự đồng nghĩa đã có incident

Datadog cho phép khai báo incident từ monitor, graph, event và các nguồn khác; cũng có thể cấu hình monitor tạo incident tự động. Việc tự động chỉ xảy ra khi luồng đó đã được thiết lập, không phải hệ quả mặc định của tag `service`. [Incident Management](https://docs.datadoghq.com/incident_response/incident_management/)

Trong quy trình khai báo thực tế, mở monitor và thêm các bằng chứng liên quan để incident giữ được điểm xuất phát điều tra. Sau đó kiểm tra Services, Teams, mô tả ảnh hưởng và mốc thời gian; không cho rằng mọi field đều được điền đúng chỉ vì đã khởi tạo từ một trang có ngữ cảnh service.

Incident investigation có các property, phần ảnh hưởng và timeline để duy trì ngữ cảnh khi điều tra tiến triển. Cần cập nhật điều đã biết và giả thuyết đang kiểm tra, tránh viết một nghi vấn ban đầu như kết luận cuối. [Incident Investigation](https://docs.datadoghq.com/incident_response/incident_management/investigate/)

Có thể tìm các incident chưa resolved của service bằng cú pháp như:

```text
services:checkout-api AND -state:resolved
```

`services` ở đây là thuộc tính tìm incident; nó không phải tên field filter metric hoặc cú pháp monitor tag. [Incident Management](https://docs.datadoghq.com/incident_response/incident_management/)

## 7. Đọc các trạng thái mà không ép chúng phải cùng màu

Service health tổng hợp các tín hiệu được sản phẩm lựa chọn từ monitor, incident và Watchdog. Nó có quy tắc riêng về tín hiệu được tính, trạng thái và phạm vi liên quan. Vì vậy, trạng thái health không phải bản sao của mọi monitor hoặc của tỷ lệ SLO dài hạn. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/)

Ví dụ một thời điểm có thể đồng thời thấy:

| Nơi xem | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| APM, 5 phút gần nhất | Error rate tăng mạnh | Đang có mức không tốt gần đây trong tập request được đo |
| SLO 30 ngày | 99,95%, cao hơn target 99,9% | Cửa sổ dài vẫn đạt mục tiêu hiện tại |
| Monitor ngắn hạn | Alert | Điều kiện monitor đang bị vi phạm |
| Incident | Active | Đang có quá trình xử lý ảnh hưởng được ghi nhận |

Các trạng thái này có thể nhất quán: sự cố vừa bắt đầu chưa làm tỷ lệ 30 ngày xuống dưới target. Nếu chỉ nhìn SLO xanh rồi bỏ qua monitor và incident, ta đang dùng cửa sổ lịch sử dài để trả lời câu hỏi về hiện tại.

Sau khi khắc phục, tình huống ngược lại cũng có thể xảy ra: monitor đã hết điều kiện, APM gần đây tốt lên, nhưng error budget của SLO vẫn thấp do lỗi cũ còn trong cửa sổ. Incident cũng cần được cập nhật theo tiêu chí điều tra và ảnh hưởng của tổ chức; monitor recover không tự chứng minh mọi tác động hoặc việc khắc phục đã hoàn tất.

Khi so sánh, ghi rõ:

- Loại đối tượng và ý nghĩa trạng thái.
- Môi trường, service hoặc nhóm đang xem.
- Khoảng thời gian và độ mới dữ liệu.
- Phần không có dữ liệu hoặc bị loại khỏi phép tính.
- Nguồn bằng chứng về tác động người dùng.

Số lượng monitor hoặc SLO xuất hiện cạnh service là chỉ báo về độ phủ cấu hình, không phải chứng nhận chất lượng phép đo. Có nhiều tài nguyên sai scope vẫn có thể tạo một trang Catalog đầy đủ nhưng gây nhầm lẫn khi điều tra.

## 8. Kiểm tra chuỗi liên kết theo hai chiều

Một đường liên kết tốt cần đưa người dùng tới đúng tài nguyên và đúng ngữ cảnh. Có thể đối chiếu từng cạnh trong chuỗi cho `checkout-api`:

| Đường đi | Bằng chứng cần đọc ở điểm đến |
|---|---|
| Catalog → APM | Service, env, thời gian và request/resource thực tế |
| Catalog → SLO | SLO tag liên kết đúng; SLI, target và cửa sổ đúng phạm vi |
| Catalog → Monitor | Monitor liên quan; query, group và notification phù hợp |
| Catalog → Incident | Services chứa đúng tên; tác động và thời gian được mô tả |
| SLO → Service | Mở lại đúng service, không rơi vào định danh cũ |
| Monitor → Service | Thông tin service giúp quay lại nguồn điều tra liên quan |
| Incident → Bằng chứng | Các graph, monitor, trace hoặc log mở được trong ngữ cảnh sự cố |

Không cần tất cả đường đều là một nút native giống nhau ở mọi giao diện. Một số có thể đi qua panel service hoặc liên kết tài liệu; điều quan trọng là người nhận tìm được đúng đối tượng và hiểu giới hạn của liên kết đó. Khả năng hiển thị còn phụ thuộc dữ liệu, quyền xem và sản phẩm đã được thiết lập trong tài khoản.

### Kiểm tra tại nguồn thay vì suy từ tiêu đề

Khi điều tra một liên kết không đúng, lần lượt đối chiếu:

```text
1. Tên service thực sự trong telemetry
2. Tên entity và tên hiển thị trong Catalog
3. Service/env tags của SLO hoặc monitor
4. Filter dữ liệu và group trong query
5. Services và scope ảnh hưởng trên incident
6. Môi trường, time range và quyền của người đang xem
```

Nếu query SLO sai, sửa query tại nguồn quản lý SLO; sửa mô tả Catalog không thay phép tính. Nếu monitor tag sai, sửa tài nguyên monitor và xem lại association. Nếu service tag được phát sai từ ứng dụng, sửa đường cấu hình telemetry theo quy trình triển khai rồi kiểm tra dữ liệu mới; thêm một link tĩnh không làm dữ liệu cũ và mới tự thống nhất.

Với mỗi thay đổi, lưu đối tượng hoặc ID liên quan và thời điểm kiểm tra. Tên tài nguyên có thể trùng; SLO ID, monitor ID và incident ID giúp xác định đúng đối tượng trong trao đổi, trong khi service tag giữ ngữ nghĩa liên kết giữa các sản phẩm.

## 9. Xử lý liên kết thiếu hoặc sai theo triệu chứng

Khi một tài nguyên không xuất hiện cạnh service, cần tìm nguyên nhân ở đúng lớp trước khi tạo thêm tài nguyên mới.

| Triệu chứng | Điểm cần đối chiếu | Hành động phù hợp với nguyên nhân |
|---|---|---|
| Có entity nhưng không có APM | Instrumentation, tên service, env, thời gian và độ mới telemetry | Sửa đường thu thập hoặc phạm vi xem; giữ metadata theo đúng vai trò |
| Có SLO đúng phép tính nhưng Catalog không liệt kê | Service tag trên chính SLO và tên service thực tế | Bổ sung hoặc sửa association rồi kiểm tra lại |
| SLO hiện ở checkout nhưng đo cả hệ thống | Query và mẫu số SLI | Thu hẹp hoặc mô tả lại phạm vi phép đo tại nguồn quản lý SLO |
| Monitor hiện ở service nhưng cảnh báo từ service khác | Query, group và monitor tags | Làm các lớp nhất quán; không chỉ đổi tên monitor |
| Monitor tìm được trong danh sách nhưng số đếm Setup Guidance khác | Muted state, groups và quy tắc hiển thị | Đọc đúng phạm vi của chỉ báo độ phủ |
| Incident không hiện trong ngữ cảnh service mong muốn | Services field, tên APM service và thông tin liên kết incident | Chỉnh phạm vi dịch vụ theo bằng chứng, giữ mô tả tác động rõ |
| Người trực mở được Catalog nhưng không mở được tài nguyên đích | Quyền xem và tài khoản/site của đường liên kết | Cấp quyền theo chính sách hoặc sửa link tới đúng tài nguyên |
| Entity đổi tên nhưng một số panel còn dùng tên cũ | Các nguồn telemetry và tài nguyên tham chiếu | Lập danh sách nguồn cần chuyển, rồi đọc lại dữ liệu mới |

Đừng dùng một URL cố định để che lỗi định danh. URL có thể là lối tắt hữu ích, nhưng người trực vẫn cần biết tại sao các dữ liệu có liên quan. Nếu bản ghi Catalog tên mới mở tới APM service tên cũ, ghi rõ đó là giai đoạn chuyển đổi và xác định nguồn nào còn cần được cập nhật.

Cũng không nên gắn service tag lên mọi tài nguyên của hạ tầng dùng chung chỉ để chúng xuất hiện trong trang của service. Một database hoặc cluster có thể phục vụ nhiều dịch vụ. Cần phân biệt tài nguyên thuộc riêng service với dependency dùng chung, và giữ query đo đúng phần có thể quy thuộc. Việc thêm tag không phân chia chính xác CPU hoặc lỗi database cho từng caller nếu dữ liệu nguồn chưa có cách phân chia đó.

## 10. Tình huống: đi từ cảnh báo checkout đến incident có đủ ngữ cảnh

Xét một tình huống minh họa. Sau một thay đổi triển khai, một phần yêu cầu gửi đơn production chậm lên. Team đã có entity `checkout-api`, một SLO thời gian hoàn tất gửi đơn, monitor cảnh báo phù hợp và runbook.

**09:02 — Monitor cảnh báo.** Người trực mở tài nguyên monitor từ thông báo và xác nhận query hoặc nhóm đang nói về `checkout-api`, `env:prod`. Lưu lượng vẫn có, metric tiếp tục đến, phần không tốt tăng trong khoảng liên quan. Đây là bước xác nhận tín hiệu, chưa phải kết luận về nguyên nhân.

**09:04 — Mở ngữ cảnh service.** Từ Catalog hoặc service page, người trực tìm owner và runbook, rồi xem APM trong cùng khoảng thời gian. Nếu APM đang ở staging hoặc một giờ khác, sửa ngữ cảnh trước khi so sánh các đồ thị.

**09:06 — Đọc SLO.** SLO 30 ngày vẫn trên target nhưng burn rate gần đây tăng. Người trực xác minh SLI đo đúng hành trình gửi đơn production, không chỉ đọc tag liên kết. Trạng thái dài hạn còn tốt không phủ nhận ảnh hưởng đang diễn ra.

**09:08 — Mở trace đại diện.** Trace cho thấy thời gian chờ ở một lời gọi downstream tăng. Người trực kiểm tra thêm lỗi, log và phạm vi phiên bản. Việc có dependency trên bản đồ giúp tìm hướng điều tra; cần bằng chứng để phân biệt lỗi ở caller, ở dependency hoặc ở mạng giữa hai thành phần.

**09:10 — Khai báo incident theo chính sách team.** Services ghi nhận `checkout-api` là dịch vụ có ảnh hưởng đã xác nhận. Mô tả chỉ rõ production, loại thao tác, phạm vi người dùng và thời điểm bắt đầu theo bằng chứng. Monitor, SLO, graph và các trace liên quan được giữ làm tài nguyên điều tra. Chưa gắn một dependency thành nguyên nhân gốc chỉ vì nó xuất hiện trong một trace chậm.

**09:20 — Có biện pháp giảm ảnh hưởng.** Team ghi thời điểm hành động và xem dữ liệu mới. Monitor có thể recover trước khi ngân sách SLO phục hồi; incident được cập nhật theo tình trạng ảnh hưởng và tiến trình điều tra. Các thời điểm này được giữ riêng để tránh đồng nhất thời gian cảnh báo với toàn bộ thời gian người dùng bị ảnh hưởng.

**Sau xử lý — Hoàn thiện quan hệ và tài liệu.** Nếu phát hiện runbook trỏ sai, SLO thiếu tag hoặc owner đã đổi, cập nhật đúng nguồn quản lý và kiểm tra lại đường đi. Các sửa đổi này giải quyết khoảng trống điều hướng; chúng không viết lại dữ liệu SLI của sự cố đã xảy ra.

Giá trị của Catalog trong tình huống này là đưa người trực đến đúng dữ liệu và đúng người. Nó không thay thế việc kiểm tra scope, đánh giá tác động hoặc chứng minh nguyên nhân.

## 11. Duy trì chuỗi liên kết khi có thay đổi

Thay đổi tên service, tách service, chuyển owner hoặc chuyển công cụ quản lý cấu hình đều có thể làm chuỗi liên kết bị đứt. Trước mỗi thay đổi định danh, ghi lại những đối tượng cần xem lại:

```text
Entity Catalog và tên định danh
Service/env trong telemetry đang được phát
SLO tags và query hoặc monitor nguồn của SLI
Monitor tags, query, group và cấu hình notification
Runbook, dashboard và các liên kết điều tra
Quy ước Services dùng cho incident mới
```

Không chỉ thay `displayName` rồi kỳ vọng mọi định danh kỹ thuật đổi theo. Ngược lại, nếu chỉ cần cải thiện cách hiển thị, cân nhắc giữ nguyên định danh để các mối nối ổn định.

Với tài nguyên được quản lý qua repository hoặc công cụ tự động, sửa tại nguồn có thẩm quyền. Một thay đổi thủ công ở UI có thể bị lần đồng bộ sau thay lại nếu nguồn quản lý vẫn chứa giá trị cũ. Ghi rõ ai sở hữu định nghĩa Catalog, ai duy trì SLO và ai duy trì monitor; các nhóm này có thể hợp tác nhưng không nhất thiết là cùng một người.

Bàn giao cho người vận hành bằng một bảng ngắn, có các ID và URL thực tế được kiểm tra trong tài khoản của tổ chức:

| Thành phần bàn giao | Thông tin cần có |
|---|---|
| Service | Tên chuẩn, môi trường, owner và điểm mở Catalog/APM |
| SLO | ID, mục đích, phạm vi SLI, target và cửa sổ |
| Monitor | ID, tín hiệu, query scope, group và kênh xử lý |
| Incident | Quy ước chọn Services, nơi giữ bằng chứng và tiêu chí cập nhật |
| Tài liệu | Runbook, dashboard và giới hạn bao phủ đã biết |

Một chuỗi liên kết được duy trì tốt cho phép người khác bắt đầu ở bất kỳ đối tượng nào, tìm về đúng service và hiểu mỗi dữ liệu đang nói gì. Khi scope phép đo, định danh và trách nhiệm đều rõ, Catalog trở thành điểm vào hữu ích cho việc điều tra và phối hợp xử lý dựa trên metrics, logs và traces.