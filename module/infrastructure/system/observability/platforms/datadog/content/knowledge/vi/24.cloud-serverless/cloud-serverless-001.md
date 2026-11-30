# Kết nối AWS, Azure và Google Cloud theo phạm vi cần quan sát

Một nền tảng có thể chạy máy ảo trên AWS, cơ sở dữ liệu trên Azure và một dịch vụ xử lý sự kiện trên Google Cloud. Kết nối cả ba cloud vào Datadog giúp đội vận hành xem dữ liệu trong cùng một nơi, nhưng giá trị của kết nối phụ thuộc vào việc chọn đúng tài nguyên và tín hiệu.

Ví dụ, câu hỏi “luồng thanh toán chậm vì đâu?” cần dữ liệu của những thành phần tham gia luồng thanh toán. Việc thu thêm toàn bộ môi trường thử nghiệm không tự làm câu trả lời rõ hơn. Ngược lại, nếu bỏ sót cơ sở dữ liệu phụ thuộc hoặc chọn sai subscription, dashboard vẫn có biểu đồ nhưng không đại diện cho hệ thống đang điều tra.

Bài học này thuộc phần **Cloud và serverless** của chương trình học Datadog. Mục tiêu là thiết kế và kiểm chứng một kết nối cloud có phạm vi rõ ràng, làm nền cho việc liên kết metrics, logs, APM traces, dashboard và cảnh báo.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Chuyển một nhu cầu vận hành thành danh sách account, subscription, project, vùng và dịch vụ cần quan sát.
- Phân biệt quyền truy cập cloud, bộ lọc thu thập và bộ lọc truy vấn trong Datadog.
- Mô tả đường kết nối phù hợp với AWS, Azure và Google Cloud.
- Tách quyết định lấy cloud metrics khỏi quyết định chuyển logs hoặc cài instrumentation.
- Kiểm tra tài nguyên cần có, tài nguyên cần loại trừ và độ trễ xuất hiện dữ liệu.
- Ghi lại người phụ trách, cách thay đổi phạm vi và các thành phần tạo chi phí.

Không cần có cả ba cloud để làm bài thực hành. Bạn có thể chọn một cloud đang sử dụng, sau đó áp dụng cùng phương pháp ra quyết định cho hai cloud còn lại.

## 2. Bắt đầu từ câu hỏi vận hành

Trước khi mở trang cấu hình integration, hãy viết một câu mô tả nhu cầu:

> Đội checkout cần phát hiện lỗi và độ trễ ở các thành phần production phục vụ thanh toán tại khu vực đang vận hành, đồng thời xác định được đội sở hữu từng thành phần.

Từ câu này, xây dựng một danh sách cụ thể:

| Câu hỏi | Ví dụ trả lời cho bài thực hành |
|---|---|
| Quan sát hệ thống nào? | API checkout, hàng đợi thanh toán, cơ sở dữ liệu giao dịch |
| Môi trường nào? | Production |
| Cloud và phạm vi quản lý nào? | Một AWS account, một Azure subscription và một Google Cloud project |
| Vùng nào? | Các vùng thực sự chạy tài nguyên của luồng thanh toán |
| Tín hiệu đầu tiên? | Metrics của dịch vụ cloud và thông tin nhận diện tài nguyên |
| Tín hiệu bổ sung? | Logs của thành phần cần điều tra; traces khi đã chọn phương án instrumentation |
| Ai xử lý khi thiếu dữ liệu? | Platform phụ trách integration; đội checkout xác nhận tài nguyên và hành vi ứng dụng |

Danh sách này là đầu vào cho cấu hình, đồng thời là tiêu chuẩn nghiệm thu. “Integration màu xanh” chỉ chứng minh được một phần đường kết nối. Nó chưa chứng minh mọi thành phần của luồng thanh toán đã có dữ liệu.

Một phạm vi tốt cần mô tả cả phần được chọn và phần bị loại. Chẳng hạn, “chọn project production A; loại project thử nghiệm B” có thể kiểm tra được. “Chỉ thu những thứ quan trọng” chưa đủ để cấu hình hoặc đánh giá kết quả.

## 3. Ba lớp phạm vi phải phân biệt

### 3.1. Phạm vi được phép truy cập

Đây là giới hạn do IAM, role assignment, quan hệ tin cậy và chính sách của cloud quyết định.

Ví dụ, một identity có thể được cấp quyền đọc thông tin giám sát trong một subscription. Nếu sau đó identity được cấp thêm quyền ở cấp quản lý cao hơn, tập tài nguyên có thể truy cập sẽ thay đổi, dù dashboard không được sửa.

Câu hỏi cần trả lời là:

> Identity nào của integration được phép thực hiện thao tác nào, trên phạm vi cloud nào?

### 3.2. Phạm vi được chọn để thu thập

Đây là các lựa chọn trong integration: account hoặc project được kết nối, vùng, nhóm dịch vụ, bộ lọc tài nguyên, loại metrics và các tính năng thu thập đang bật.

Một identity có quyền rộng hơn tập dữ liệu được chọn không có nghĩa integration đang lấy mọi dữ liệu trong quyền đó. Tuy nhiên, phạm vi quyền rộng vẫn tồn tại. Bộ lọc thu thập không thay thế việc thiết kế quyền truy cập.

Câu hỏi tương ứng là:

> Trong những gì identity có thể đọc, integration đang được cấu hình thu phần nào?

### 3.3. Phạm vi được hiển thị khi truy vấn

Một dashboard có bộ lọc `env:production` chỉ thay đổi dữ liệu được hiển thị theo truy vấn. Nó không tự dừng việc thu thập dữ liệu staging hoặc thu hồi quyền cloud.

| Thao tác | Lớp chủ yếu bị thay đổi |
|---|---|
| Sửa role assignment hoặc IAM policy | Quyền truy cập |
| Chọn lại vùng hoặc dịch vụ trong integration | Thu thập |
| Sửa bộ lọc log ở pipeline chuyển tiếp | Thu thập logs |
| Chọn một giá trị biến môi trường trên dashboard | Truy vấn |
| Thêm một tag vào tài nguyên đang dùng bộ lọc theo tag | Có thể thay đổi kết quả chọn tài nguyên để thu |

Khi điều tra thiếu dữ liệu, xác định đúng lớp trước khi sửa. Nếu lỗi nằm ở quyền, mở rộng thời gian dashboard không giải quyết được. Nếu lỗi nằm ở truy vấn, cấp thêm quyền cloud có thể tạo thay đổi không cần thiết.

## 4. Cloud integration, logs và APM là các quyết định riêng

Cloud integration thường cung cấp dữ liệu do nền tảng cloud công bố qua API và thông tin về tài nguyên. Dữ liệu này hữu ích để xem tình trạng dịch vụ được quản lý, nhưng không thay thế mọi dữ liệu bên trong ứng dụng.

Trong AWS, chẳng hạn, Datadog có thể lấy CloudWatch metrics mà chưa cài Agent lên EC2. Instrumentation bên trong workload bổ sung mức quan sát mà dữ liệu CloudWatch bên ngoài không cung cấp. Các lựa chọn vùng và dịch vụ cũng được quản lý trong cấu hình AWS integration. [Tài liệu AWS integration của Datadog](https://docs.datadoghq.com/integrations/amazon_web_services/).

Sử dụng bảng sau để lập kế hoạch:

| Nhu cầu | Đường dữ liệu cần xem xét | Bằng chứng mong đợi |
|---|---|---|
| Theo dõi tài nguyên cloud | Integration lấy metrics và metadata theo cấu hình | Có metric gắn với đúng resource ID |
| Tìm thông báo lỗi của dịch vụ | Đường chuyển tiếp logs được cấu hình riêng | Có một log kiểm chứng từ đúng nguồn |
| Xem một request đi qua nhiều dịch vụ | Instrumentation và đường gửi traces phù hợp runtime | Có trace với các span của luồng kiểm chứng |
| Xem tiến trình hoặc tài nguyên bên trong máy ảo | Agent và các khả năng tương ứng | Có dữ liệu bên trong host cần theo dõi |
| Xem chi phí cloud | Thiết lập sản phẩm và nguồn billing tương ứng | Có dữ liệu chi phí đúng tài khoản và kỳ |
| Thu cấu hình tài nguyên phục vụ chức năng khác | Tùy chọn resource collection và quyền tương ứng | Có loại tài nguyên, trường dữ liệu và mục đích đã chọn |

Bảng là cách phân chia trách nhiệm khi thiết kế. Không phải mọi dòng đều cần bật ngay trong lần kết nối đầu tiên.

Một bài thử hợp lý có thể bắt đầu với metrics của một dịch vụ cloud và một nhóm tài nguyên. Sau khi kiểm chứng, đội vận hành bổ sung logs hoặc instrumentation theo câu hỏi điều tra còn thiếu.

## 5. Nhận diện đúng đơn vị quản lý ở từng cloud

| Nội dung | AWS | Azure | Google Cloud |
|---|---|---|---|
| Đơn vị cần định danh rõ | AWS account | Tenant và subscription | Project, có thể nằm trong folder và organization |
| Phân vùng bổ sung | Region và các dịch vụ có phạm vi toàn cục | Region, resource group và loại tài nguyên | Region, zone và loại tài nguyên |
| Identity dùng trong phương án tích hợp phổ biến | IAM role có quan hệ tin cậy phù hợp | App registration và service principal | Service account cùng quan hệ cho phép Datadog sử dụng identity |
| Điểm dễ nhầm | Role ở đúng account nhưng chọn sai vùng | Đăng ký app đúng tenant nhưng thiếu assignment ở subscription cần đọc | Service account nằm ở project A nhưng cần quyền đọc project B |
| Nguy cơ mở rộng ngoài dự kiến | Kết nối thêm account hoặc bật thêm tính năng | Quyền kế thừa từ management group | Khám phá project theo folder hoặc organization |

Không nên dùng tên hiển thị làm định danh duy nhất. Hai subscription có thể có tên gần giống nhau; một project có cả tên, project ID và project number. Trong biên bản kết nối, ghi định danh ổn định mà bước cấu hình yêu cầu.

Tương tự, Datadog **organization** và Datadog **site** phải được xác định trước. Người triển khai cần chắc chắn mình đang cấu hình vào organization đích, sử dụng các tham số và hướng dẫn dành cho site đó. Sao chép thông tin từ một organization khác có thể làm kết nối thất bại hoặc đưa dữ liệu sang nơi khác với dự định.

## 6. Chuẩn bị một bản khai phạm vi trước khi kết nối

Ví dụ dưới đây là **tài liệu lập kế hoạch**, không phải cấu hình hợp lệ để đưa trực tiếp vào Datadog, Terraform hay cloud CLI:

```yaml
purpose: Theo dõi các phụ thuộc cloud của luồng checkout
owner_team: platform-observability
application_team: checkout
datadog_target:
  organization: production-operations
  site: site đã xác nhận trong tài khoản Datadog
signals:
  cloud_metrics: enabled
  log_forwarding: chưa triển khai trong đợt đầu
  application_traces: kế hoạch riêng
  installation_management: không chọn trong đợt đầu
scope:
  aws:
    account_id: "<AWS_ACCOUNT_ID>"
    regions:
      - ap-southeast-1
    services:
      - dịch vụ được chọn trong bài thử
  azure:
    tenant_id: "<TENANT_ID>"
    subscription_ids:
      - "<PRODUCTION_SUBSCRIPTION_ID>"
  google_cloud:
    project_ids:
      - "<CHECKOUT_PRODUCTION_PROJECT_ID>"
acceptance:
  included_resource: có metric kiểm chứng đúng định danh
  excluded_resource: không phát sinh dữ liệu theo đường thu đang kiểm tra
  identity_owner: có người phụ trách quyền và vòng đời credential
```

Các giá trị trong dấu `<...>` là chỗ trống cần thay bằng thông tin của môi trường thực hành. Không đưa secret, private key hay token vào bản khai này.

Bản khai giúp tách quyết định “muốn quan sát gì” khỏi cú pháp của công cụ triển khai. Khi chuyển sang IaC, ánh xạ từng lựa chọn sang thuộc tính được hỗ trợ bởi phiên bản provider hoặc API đang dùng; không giả định tên trường của bản khai chính là tên trường của sản phẩm.

## 7. Kết nối AWS theo account, vùng và dịch vụ

### 7.1. Chọn phương án thiết lập

Với AWS thương mại, role delegation là một đường thiết lập phổ biến: IAM role và policy được tạo trong account cần quan sát; trust policy dùng principal phù hợp cùng External ID được cấp từ Datadog. External ID không phải Datadog API key. Các partition và site có điều kiện hỗ trợ khác nhau, vì vậy phải chọn đúng đường thiết lập trong hướng dẫn hiện hành. [AWS Manual Setup Guide](https://docs.datadoghq.com/integrations/guide/aws-manual-setup/).

Trong bài thử, ghi lại:

1. Account ID đang kết nối.
2. Role được sử dụng và ai quản lý role.
3. Các vùng cần thu.
4. Những dịch vụ cloud đang được chọn.
5. Một tài nguyên nằm trong phạm vi và một tài nguyên ngoài phạm vi.
6. Những tùy chọn bổ sung được bật có chủ đích.

Thông tin này cho phép đối chiếu một biểu đồ với nguồn của nó. Chỉ ghi “đã kết nối AWS” không đủ khi có nhiều account production.

### 7.2. Phân biệt kết nối với quản lý cài đặt

Luồng CloudFormation hiện hành có tùy chọn cho Datadog quản lý việc cài instrumentation trên tài nguyên AWS. Khi tùy chọn **Grant Datadog permission to manage installations** xuất hiện, nó có thể được bật sẵn và bổ sung quyền ghi. Nếu đợt triển khai chỉ lấy cloud metrics, hãy chủ động bỏ chọn quyền quản lý cài đặt. Không chọn **Install on all resources** khi chưa dự định thay đổi workload. [Getting Started with AWS](https://docs.datadoghq.com/getting_started/integrations/aws/).

Điểm cần hiểu là có hai loại identity hoặc quyền phục vụ hai thời điểm:

- Người hoặc pipeline triển khai cần quyền tạo các thành phần của integration.
- Identity dùng khi vận hành cần các quyền tương ứng với chức năng đã chọn.

Không suy luận rằng toàn bộ quyền người triển khai sử dụng sẽ cần tồn tại trong identity vận hành. Cũng không mô tả một stack có chức năng cài đặt phần mềm là “chỉ đọc” chỉ vì mục tiêu ban đầu của người dùng là lấy metrics.

### 7.3. Kiểm tra phạm vi AWS bằng một cặp tài nguyên

Giả sử bài thử chọn một account production và một region. Chuẩn bị:

| Tài nguyên | Trạng thái mong đợi |
|---|---|
| Tài nguyên A thuộc dịch vụ đã chọn, ở region đã chọn | Có dữ liệu phù hợp sau thời gian chờ |
| Tài nguyên B ngoài region đã chọn, cùng account | Bị loại theo phạm vi region của đường thu đang thử |
| Tài nguyên C ở account chưa kết nối | Không thuộc kết nối này |

Với dịch vụ có phạm vi toàn cục, đừng áp dụng máy móc quy tắc region giống tài nguyên chạy theo region. Hãy xác định cách biểu diễn của dịch vụ đó trong integration trước khi dùng nó làm mẫu đối chứng.

Nếu tài nguyên B vẫn xuất hiện, xác định đó là metrics mới, metadata, dữ liệu lịch sử hay dữ liệu từ Agent hoặc một integration khác. Sự hiện diện của tên tài nguyên trên một màn hình chưa đủ chứng minh bộ lọc metrics đang bị bỏ qua.

## 8. Kết nối Azure theo tenant và subscription

### 8.1. Chọn identity và phạm vi subscription

Phương án app registration cho phép tích hợp Azure trên các Datadog site. Datadog hiện khuyến nghị Secretless Auth khi môi trường hỗ trợ; một số site và sovereign cloud cần dùng Client Secret. Với Client Secret, phải quản lý thời hạn và giá trị secret; secret ID không thay thế giá trị secret khi bước cấu hình yêu cầu credential. [Getting Started with Azure](https://docs.datadoghq.com/getting_started/integrations/azure/).

Trong bản khai của nhóm, phân biệt:

| Định danh | Mục đích ghi lại |
|---|---|
| Tenant ID | Xác định thư mục identity |
| Application/client ID | Xác định app được cấu hình |
| Subscription ID | Xác định phạm vi tài nguyên cần quan sát |
| Service principal và role assignment | Xác định quyền thực tế trong Azure |
| Người quản lý credential hoặc quan hệ federation | Phụ trách vòng đời xác thực |

Tên app “datadog-production” tự nó không chứng minh app chỉ có quyền trên production. Phạm vi thực tế phải được xác nhận từ assignment và cấu hình tích hợp.

Với quyền cấp ở management group, cần xét cả subscription được kế thừa trong hiện tại và subscription được bổ sung về sau. Đội quản lý identity và đội sở hữu cloud nên thống nhất rõ việc kế thừa đó có nằm trong thiết kế hay không.

### 8.2. Xem quyền và thu thập như hai cấu hình liên quan

Azure integration khám phá tài nguyên trong phạm vi subscription mà identity được phép truy cập và lấy dữ liệu Azure Monitor cùng metadata tương ứng. Việc triển khai qua phương án chuẩn hay Azure Native không làm thay đổi các Azure API nền tảng được dùng để lấy dữ liệu. [Azure Advanced Configuration](https://docs.datadoghq.com/integrations/guide/azure-advanced-configuration/).

Vì vậy, nghiệm thu nên có hai bằng chứng riêng:

- Identity có quyền tại đúng subscription đích.
- Tài nguyên được chọn thực sự tạo metric nhìn thấy trong Datadog.

Nếu nhóm chỉ muốn quan sát subscription checkout, đừng xem việc đăng nhập thành công vào tenant là bằng chứng đã hoàn tất cả hai điều kiện.

### 8.3. Không mặc định mọi bộ lọc theo tag dùng phép AND

Một chuỗi nhiều tag có thể được một sản phẩm hiểu theo OR, theo AND hoặc theo quy tắc riêng cho phần loại trừ. Khi cấu hình, đọc đúng mô tả của ô nhập đang sử dụng.

Ví dụ dưới đây minh họa lỗi tư duy, không phải cú pháp triển khai:

```text
Ý định:
  observe = enabled VÀ env = production

Biểu thức được nhập vào một ô dùng OR:
  observe:enabled,env:production

Kết quả logic:
  Chọn tài nguyên có một trong hai điều kiện.
```

Tài nguyên production không có tag cho phép thu cũng có thể bị chọn nếu ô nhập đó áp dụng OR. Do đó, hãy kiểm tra bằng ít nhất một tài nguyên chỉ khớp điều kiện thứ nhất và một tài nguyên chỉ khớp điều kiện thứ hai.

Không dùng kết quả kiểm tra bộ lọc metrics để kết luận bộ lọc logs đã đúng. Logs cần đường chuyển tiếp và quy tắc chọn nguồn riêng. Từ trang Azure integration, sử dụng hướng dẫn thiết lập logs phù hợp thay vì giả định việc kết nối app đã tự tạo mọi tuyến logs. [Azure integration và các hướng dẫn thiết lập liên quan](https://docs.datadoghq.com/integrations/azure/).

## 9. Kết nối Google Cloud theo project và cấp kế thừa

### 9.1. Tách nơi đặt service account khỏi nơi được quan sát

Một service account có thể được tạo trong project dành cho công cụ vận hành, còn tài nguyên cần quan sát nằm trong project checkout. Không suy ra phạm vi giám sát từ phần project trong địa chỉ email của service account.

Có hai quyết định thiết kế:

- Chọn từng project khi cần kiểm soát danh sách nhỏ, rõ ràng.
- Chọn phạm vi folder hoặc organization khi muốn quản lý khám phá project theo cấu trúc tổ chức, đồng thời chấp nhận tác động đến các project mới trong phạm vi đó.

Hướng dẫn hiện hành yêu cầu các API cần thiết được bật ở từng project muốn theo dõi. Việc API đã được bật trong project chứa service account không tự đáp ứng yêu cầu cho mọi project đích. Cấu hình identity và phạm vi được thực hiện theo luồng thiết lập mà Datadog cung cấp. [Getting Started with Google Cloud](https://docs.datadoghq.com/getting_started/integrations/google_cloud/).

Một bảng kê nên có dạng:

| Thành phần | Ví dụ vai trò trong bài thử |
|---|---|
| Project `ops-tools` | Nơi đặt service account |
| Project `checkout-prod` | Nơi có tài nguyên được quan sát |
| Project `checkout-sandbox` | Tài nguyên đối chứng ngoài phạm vi |
| Folder production | Chỉ chọn khi muốn áp dụng phạm vi theo folder |
| Datadog principal và binding | Cho phép đường xác thực sử dụng identity theo hướng dẫn |

Các tên ở đây chỉ phục vụ minh họa. Không cần tạo thêm project riêng nếu kiến trúc hiện tại đã có cách quản lý identity phù hợp.

### 9.2. Thiết lập và xác minh theo hai nhóm lỗi

Tách kiểm tra thành hai nhóm:

1. **Xác thực:** Datadog có sử dụng được identity đã cấu hình không?
2. **Ủy quyền và nguồn dữ liệu:** Identity có đọc được project đích, các API có sẵn và tài nguyên có phát sinh dữ liệu không?

Việc cấp thêm quyền rộng không phải bước mặc định để chữa mọi lỗi. Chẳng hạn, dữ liệu có thể thiếu vì project chưa được chọn hoặc bị chính sách tổ chức chặn đường truy cập. Nhật ký lỗi của integration cần chỉ ra bước thất bại trước khi thay đổi quyền.

Đối với phạm vi project, tránh kết nối trùng những đường tổng hợp đã kéo dữ liệu từ cùng một nguồn. Ghi lại mỗi project nguồn đang đi vào Datadog qua đường nào, đặc biệt khi môi trường có cấu hình Cloud Monitoring metrics scope. Kiểm tra kiến trúc nguồn trước khi diễn giải số chuỗi hoặc tổng số tài nguyên tăng lên.

### 9.3. Metrics và logs đi theo hai đường

Google Cloud integration lấy metrics từ Cloud Monitoring. Đường logs được cấu hình riêng; hướng dẫn hiện hành sử dụng Cloud Logging, Pub/Sub và Dataflow để đưa dữ liệu vào Datadog. Các bộ lọc bao gồm hoặc loại trừ logs được đặt trên đường chuyển tiếp đó. [Google Cloud Log Forwarding Setup](https://docs.datadoghq.com/logs/guide/google-cloud-log-forwarding/).

Hệ quả cho bài thực hành: kết nối project lấy metrics thành công không phải bằng chứng đã có logs. Nếu mục tiêu chỉ là cloud metrics, chưa cần tạo thêm pipeline logs. Nếu mục tiêu có logs, cần một phép kiểm tra riêng từ log nguồn đến sự kiện nhận được ở Datadog.

Khi chọn metrics của một dịch vụ Google Cloud, đối chiếu loại tài nguyên và metric được hỗ trợ thay vì chỉ tìm một dashboard có sẵn. Danh mục tích hợp có thể phát triển theo dịch vụ cloud; metric và resource ID cụ thể mới là cơ sở kiểm chứng bài thử. [Google Cloud integration của Datadog](https://docs.datadoghq.com/integrations/google_cloud_platform/).

## 10. Phân biệt các giá trị xác thực

Một lỗi triển khai phổ biến là thấy nhiều trường có tên “key”, “ID” hoặc “account” rồi điền một giá trị quen thuộc vào sai chỗ.

| Giá trị | Cách hiểu |
|---|---|
| Datadog API key | Credential phục vụ những đường nhập dữ liệu hoặc thao tác thiết lập yêu cầu nó |
| Datadog application key | Credential cho những thao tác API quản lý được phép; khác API key |
| AWS External ID | Giá trị tham gia điều kiện tin cậy của role delegation |
| AWS role ARN | Định danh role trong AWS |
| Azure tenant ID | Định danh tenant, không phải secret |
| Azure client ID | Định danh application, không phải giá trị client secret |
| Google Cloud service account email | Định danh service account, không phải private key |

Trong biên bản, ghi tham chiếu đến nơi quản lý credential thay vì chép giá trị credential. Tên người phụ trách cũng phải rõ: đội nào xử lý khi secret hết hạn, trust bị sửa, service account bị vô hiệu hóa hoặc quyền bị thu hồi?

Với phương án federation hoặc quan hệ tin cậy không cần lưu một secret dài hạn trong Datadog, vẫn phải quản lý vòng đời identity và binding. “Không phải xoay client secret” không đồng nghĩa “không còn cấu hình xác thực cần vận hành”.

## 11. Quy trình kiểm chứng sau kết nối

### Bước 1: Chọn một tài nguyên có hoạt động biết trước

Dùng tài nguyên bạn có thể xem trực tiếp trong cloud console. Xác nhận định danh, môi trường, vùng và một metric đang thực sự có dữ liệu tại nguồn.

Không dùng tài nguyên vừa tạo nhưng chưa có workload làm bằng chứng duy nhất. Khi chưa có dữ liệu nguồn, không thể phân biệt “integration bỏ sót” với “nguồn chưa phát sinh điểm dữ liệu”.

### Bước 2: Tìm metric và đối chiếu danh tính

Trong Datadog, tìm metric của dịch vụ tương ứng. Ban đầu, lọc bằng định danh tài nguyên ổn định hoặc các tag đã xác minh xuất hiện; sau đó mới thêm những tag nghiệp vụ mong đợi.

Trình tự này giúp phát hiện trường hợp dữ liệu đã đến nhưng tag `service` hoặc `env` chưa được ánh xạ như dự định.

Đối chiếu:

- Account, subscription hoặc project.
- Resource ID, tên tài nguyên và vùng.
- Tên metric, đơn vị và loại thống kê.
- Khoảng thời gian và múi giờ đang xem.
- Chiều dữ liệu được nhóm trong truy vấn.

Nếu console hiển thị trung bình CPU trong một khoảng còn Datadog hiển thị cực đại ở khoảng khác, hai biểu đồ khác nhau chưa chứng minh một bên sai.

### Bước 3: Chờ phù hợp với đường cloud metrics

Theo tài liệu về cloud metric delay, chu kỳ crawler mặc định được mô tả khoảng 10 phút cho AWS, riêng RDS khoảng 3 phút; Azure khoảng 2 phút và Google Cloud khoảng 5 phút. Đây là chu kỳ lấy dữ liệu, không phải cam kết độ trễ đầu cuối. Việc nhà cung cấp công bố dữ liệu, hàng đợi và giới hạn API có thể làm thời gian dài hơn. [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

Do đó, ghi cả thời gian mẫu dữ liệu và thời điểm bạn quan sát nó xuất hiện. Không đặt một kết luận “mất dữ liệu” chỉ vì vài giây sau khi lưu integration chưa có điểm mới.

Thời gian chờ cũng phải phù hợp với metric cụ thể. Một metric chỉ cập nhật khi có sự kiện hoặc theo chu kỳ dài không phải mẫu tốt để kiểm tra nhanh kết nối.

### Bước 4: Kiểm tra tài nguyên bị loại

Chọn một tài nguyên đối chứng đang hoạt động và có dữ liệu tại cloud nhưng nằm ngoài phạm vi đã thiết kế.

Đặt câu hỏi rõ ràng:

> Trong cửa sổ thời gian kiểm tra, đường thu metrics vừa cấu hình có phát sinh dữ liệu mới cho tài nguyên đối chứng hay không?

Cách hỏi này tránh nhầm dữ liệu cũ với dữ liệu mới, hoặc nhầm logs được chuyển qua pipeline khác với metrics từ integration.

### Bước 5: Kiểm tra tín hiệu bổ sung riêng

Nếu bài triển khai có logs, phát một sự kiện kiểm chứng chứa mã nhận diện không nhạy cảm rồi tìm đúng sự kiện đó ở Datadog.

Nếu có traces, thực hiện request kiểm chứng và tìm trace của request. Không dùng số lượng invocation cloud để xác nhận rằng các span bên trong ứng dụng đã được thu.

### Bước 6: Lưu bằng chứng đủ để người khác lặp lại

| Bằng chứng | Nội dung nên lưu |
|---|---|
| Kết nối | Organization, site và định danh integration |
| Phạm vi | Account/subscription/project, vùng, dịch vụ, bộ lọc |
| Tài nguyên dương tính | Resource ID và metric tìm thấy |
| Tài nguyên đối chứng | Resource ID, lý do bị loại và kết quả |
| Thời gian | Cửa sổ kiểm tra, thời điểm dữ liệu nguồn và thời điểm thấy dữ liệu |
| Trách nhiệm | Đội quản lý integration và đội xác nhận tài nguyên |
| Tín hiệu chưa triển khai | Logs, traces hoặc sản phẩm khác còn nằm ngoài đợt này |

Bằng chứng nên đủ để một đồng nghiệp kiểm tra lại mà không cần hỏi “lúc đó anh đang ở account nào?”.

## 12. Tag giúp chọn và liên kết dữ liệu như thế nào?

Một bộ tag phục vụ vận hành nên trả lời được các câu hỏi: tài nguyên thuộc môi trường nào, phục vụ hệ thống nào và do đội nào quản lý.

Ví dụ:

```text
env:production
service:checkout
team:payments
cost_center:commerce
observe:enabled
```

Đây là bộ từ vựng minh họa của tổ chức. Không phải tài nguyên cloud nào cũng tự động xuất hiện trong Datadog với nguyên vẹn mọi tag như trên. Cần xác minh tên tag, cách chuẩn hóa, loại dữ liệu nhận được và giới hạn của integration.

Đặc biệt, `service:checkout` gắn trên một tài nguyên cloud không tự chứng minh rằng mọi span của ứng dụng cũng có cùng service name. Việc liên kết metrics, logs và traces cần nhất quán ở các điểm cấu hình tương ứng.

Khi tag được dùng để chọn tài nguyên thu thập, thay đổi tag trở thành một thay đổi có tác động đến đường dữ liệu. Một quy trình vận hành hợp lý gồm:

1. Đội ứng dụng nêu tài nguyên và mục đích muốn thêm.
2. Đội quản lý cloud xác nhận tag được gắn đúng đối tượng.
3. Đội observability kiểm tra kết quả chọn và lượng dữ liệu.
4. Ghi nhận thay đổi trong bản khai phạm vi.

Không dùng tag chứa secret hoặc nội dung người dùng. Với các giá trị biến đổi theo từng request, trước hết cần xác định chúng có phù hợp với loại tín hiệu đang lưu hay không; không biến mọi chi tiết giao dịch thành tag của cloud metrics.

## 13. Chi phí phải theo cả đường đi của dữ liệu

Khi thêm một cloud integration, cân nhắc ít nhất ba nơi có thể tạo chi phí:

| Nơi phát sinh | Điều cần đánh giá |
|---|---|
| Nhà cung cấp cloud | API, dịch vụ nguồn, tài nguyên chuyển tiếp, lưu trữ và truyền dữ liệu theo kiến trúc đã chọn |
| Pipeline trung gian | Compute, hàng đợi, batch, retry và nơi giữ dữ liệu khi đường ra gặp lỗi |
| Datadog | Sản phẩm được bật, loại dữ liệu được nhập và chính sách sử dụng tương ứng |

Không suy ra rằng “giảm 50% số tài nguyên” luôn làm tổng chi phí giảm 50%. Hai tài nguyên có thể tạo lượng logs hoặc số chuỗi metrics rất khác nhau. Một đường logs mới cũng có thể tạo thêm tài nguyên chuyển tiếp trong cloud.

Trong bài thử, quan sát các số sau trước và sau thay đổi:

- Số tài nguyên và nhóm dịch vụ thực sự được thu.
- Lượng dữ liệu theo từng tín hiệu.
- Mức tăng ở pipeline chuyển tiếp nếu có.
- Lỗi, retry hoặc khoảng trống trong dữ liệu.
- Chỉ số sử dụng và hóa đơn liên quan theo nguồn quản lý của tổ chức.

Chỉ so sánh các khoảng thời gian có hoạt động tương đương. Một tuần ít lưu lượng hơn không đủ chứng minh bộ lọc vừa sửa là nguyên nhân duy nhất làm giảm dữ liệu.

Các lựa chọn Cloud Cost Management, security, resource collection hoặc quản lý cài đặt cần có mục tiêu riêng. Không coi chúng là những ô bắt buộc phải bật để có một bài thử metrics thành công.

## 14. Chẩn đoán khi dữ liệu thiếu hoặc vượt phạm vi

| Hiện tượng | Kiểm tra đầu tiên | Bước tiếp theo theo bằng chứng |
|---|---|---|
| Kết nối báo lỗi xác thực | Organization/site, identity, trust hoặc credential | Sửa đúng tham số hoặc quan hệ xác thực bị lỗi |
| Kết nối hoạt động nhưng thiếu một project/subscription | Danh sách được chọn và quyền ở phạm vi đích | Bổ sung đúng phạm vi nếu đó là mục tiêu đã thống nhất |
| Chỉ thiếu một vùng | Cấu hình vùng và vùng thực của tài nguyên | Sửa lựa chọn vùng hoặc mẫu kiểm chứng |
| Có metric nhưng không tìm thấy khi lọc `service` | Tag thực tế của chuỗi dữ liệu | Sửa mapping hoặc truy vấn dựa trên tag đã xác minh |
| Metrics có, logs không có | Đường logs đã được thiết lập chưa | Kiểm tra từng chặng chuyển tiếp logs |
| Logs có, traces không có | Runtime đã có instrumentation và đường gửi traces chưa | Kiểm tra trace bằng một request cụ thể |
| Nhiều tài nguyên hơn dự kiến | Kế thừa scope, logic bộ lọc và các đường thu khác | Xác định nguồn trước khi thu hẹp |
| Dữ liệu chậm | Dữ liệu nguồn, thời điểm công bố, lỗi hoặc giới hạn API | Phân biệt chậm tại nguồn với lỗi thu thập |
| Mất dữ liệu sau thời gian chạy ổn định | Credential, identity, policy và lịch thay đổi | Khôi phục đúng thành phần có bằng chứng bị thay đổi |

Khi điều tra, giữ nguyên một tài nguyên mẫu và một cửa sổ thời gian để so sánh. Nếu đồng thời đổi identity, thêm project và sửa bộ lọc dashboard, bạn sẽ khó biết thay đổi nào giải quyết vấn đề.

Đừng mở rộng tất cả quyền và mọi bộ lọc chỉ để làm một biểu đồ xuất hiện. Chọn giả thuyết cụ thể, thay đổi một lớp liên quan rồi đo lại kết quả.

## 15. Tình huống tổng hợp: checkout chạy trên ba cloud

Giả sử checkout có ba phụ thuộc:

- Một nhóm tài nguyên AWS phục vụ API và hàng đợi.
- Một cơ sở dữ liệu Azure trong subscription production.
- Một dịch vụ Google Cloud xử lý sự kiện sau giao dịch.

Nhóm cũng có tài nguyên sandbox ở mỗi cloud.

### 15.1. Thiết kế đợt đầu

| Cloud | Đưa vào bài thử | Đối chứng ngoài phạm vi |
|---|---|---|
| AWS | Account production, vùng triển khai và dịch vụ đã liệt kê | Tài nguyên ở account hoặc vùng không được chọn |
| Azure | Subscription production được xác nhận bằng ID | Tài nguyên trong subscription sandbox chưa kết nối |
| Google Cloud | Project production được chọn rõ ràng | Project sandbox không thuộc danh sách hoặc phạm vi kế thừa |

Đợt đầu thu cloud metrics và thông tin nhận diện. Chưa có yêu cầu triển khai instrumentation tự động hay chuyển toàn bộ logs.

Nhóm chọn một metric có dữ liệu nguồn ở mỗi cloud. Sau khi đối chiếu danh tính, đơn vị, thời gian và tài nguyên đối chứng, nhóm mới tạo dashboard tổng hợp theo luồng checkout.

### 15.2. Phát hiện một kết quả sai phạm vi

Một tài nguyên Azure sandbox xuất hiện trong truy vấn mới. Các giả thuyết gồm:

1. Subscription sandbox cũng đang được kết nối.
2. Identity có phạm vi kế thừa và integration đang khám phá rộng hơn bản khai.
3. Bộ lọc chọn tài nguyên dùng logic khác điều nhóm nghĩ.
4. Dữ liệu đến từ một đường thu khác.
5. Truy vấn đang hiển thị lịch sử thay vì chỉ khoảng thử nghiệm.

Nhóm lần lượt kiểm tra định danh nguồn và cấu hình, thay vì chỉ thêm `env:production` vào dashboard. Bộ lọc dashboard có thể làm tài nguyên biến mất khỏi màn hình nhưng chưa giải quyết câu hỏi về phạm vi thu thập.

### 15.3. Bổ sung dữ liệu phục vụ điều tra

Sau khi có metrics, đội ứng dụng vẫn cần biết thông báo lỗi trong một dịch vụ và thời gian request dành cho cơ sở dữ liệu.

Đây là hai yêu cầu mới cho đường logs và traces. Nhóm lập phạm vi nguồn logs, chọn phương án instrumentation phù hợp runtime rồi kiểm chứng từng tín hiệu. Nhờ vậy, mỗi phần mở rộng có lý do, người phụ trách và bằng chứng riêng.

## 16. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Chọn một cloud mà bạn có quyền sử dụng trong môi trường thực hành. Hoàn thành các bước sau:

1. Viết một câu hỏi vận hành và xác định tài nguyên liên quan.
2. Lập bản khai phạm vi, nêu rõ organization/site Datadog, định danh cloud và tín hiệu.
3. Chọn phương án identity theo hướng dẫn hiện hành của cloud integration.
4. Xác nhận quyền của người triển khai và quyền identity vận hành.
5. Thiết lập phạm vi nhỏ với một tài nguyên cần có và một tài nguyên đối chứng.
6. Tìm metric tại nguồn, rồi kiểm chứng trong Datadog sau thời gian phù hợp.
7. Ghi lại các tag thực tế, đơn vị, thống kê và cửa sổ thời gian.
8. Ghi rõ logs, traces và các tính năng khác đã được triển khai đến đâu.
9. Xác định đội phụ trách thay đổi scope và vòng đời xác thực.
10. Đề xuất bước mở rộng tiếp theo dựa trên một câu hỏi còn chưa trả lời được.

Nếu chưa có môi trường, làm các bước thiết kế và tạo bảng bằng chứng với cột “chưa kiểm chứng”. Không ghi “đã kết nối” khi chỉ mới hoàn thành bản kế hoạch.

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi người khác có thể đọc tài liệu của bạn và xác định:

- Vì sao cần kết nối các tài nguyên đã chọn.
- Những định danh cloud nào nằm trong phạm vi.
- Identity vận hành có vai trò gì và được quản lý bởi ai.
- Bộ lọc nằm ở lớp quyền, thu thập hay truy vấn.
- Tài nguyên nào đã chứng minh có dữ liệu và tài nguyên nào được dùng để kiểm tra loại trừ.
- Những tín hiệu nào đã được kiểm chứng độc lập.
- Các thay đổi tương lai ở account, subscription, folder, project hoặc tag sẽ được xem xét như thế nào.

Kết quả cần lưu là một kết nối có phạm vi và bằng chứng rõ ràng. Đây là cơ sở để xây dựng dashboard, monitor và quy trình điều tra cloud/serverless phản ánh đúng hệ thống đang vận hành.