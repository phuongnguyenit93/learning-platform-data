# Vai trò của software catalog trong tìm kiếm và hiểu hệ thống

Một Internal Developer Platform (IDP) cần giúp lập trình viên trả lời nhanh những câu hỏi rất thực tế: dịch vụ nào đang xử lý một nghiệp vụ, mã nguồn nằm ở đâu, nhóm nào chịu trách nhiệm, dịch vụ gọi đến những hệ thống nào, tài liệu vận hành ở đâu và có thể triển khai nó theo quy trình nào. Khi câu trả lời nằm rải rác trong repository, wiki, pipeline, dashboard, ticket và trí nhớ của từng nhóm, việc tìm hiểu hệ thống trở thành một công việc tốn thời gian và dễ sai.

**Software catalog** giải quyết vấn đề đó bằng cách tập hợp thông tin về các phần mềm và quan hệ giữa chúng thành một danh mục có cấu trúc, có thể tìm kiếm và được duy trì theo vòng đời. Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, catalog là một năng lực nền tảng: nó giúp lập trình viên tự khám phá dịch vụ, hiểu bối cảnh kỹ thuật và tìm đúng lối đi tiếp theo trong các quy trình self-service.

## 1. Software catalog là gì?

Software catalog là tập hợp các bản ghi có cấu trúc mô tả những thành phần phần mềm mà tổ chức phát triển, triển khai hoặc vận hành. Một bản ghi thường đại diện cho một service, ứng dụng, thư viện, API, hệ thống hoặc một thành phần kỹ thuật có thể nhận diện và quản lý độc lập.

Catalog không chỉ là một trang liệt kê tên dịch vụ. Mỗi mục cần trả lời được một số câu hỏi cơ bản:

- **Đây là gì?** Tên, mô tả, loại thành phần, miền nghiệp vụ và mục đích sử dụng.
- **Ai chịu trách nhiệm?** Nhóm sở hữu, kênh hỗ trợ và người hoặc vai trò chịu trách nhiệm về metadata.
- **Tìm ở đâu?** Repository, tài liệu thiết kế, API specification, dashboard và đường dẫn đến môi trường liên quan.
- **Liên quan đến gì?** Hệ thống cha, dịch vụ phụ thuộc, API được cung cấp hoặc được sử dụng.
- **Đang ở trạng thái nào?** Giai đoạn vòng đời, mức độ quan trọng, trạng thái hỗ trợ và thông tin vận hành phù hợp.

Nhờ có cấu trúc thống nhất, catalog cho phép tìm kiếm theo từ khóa, lọc theo thuộc tính và lần theo quan hệ. Một lập trình viên có thể bắt đầu từ tên nghiệp vụ, tìm ra service liên quan, mở repository, xem owner rồi tiếp tục đến tài liệu triển khai hoặc dashboard.

Catalog thường được trình bày qua giao diện web, nhưng bản chất của nó là một mô hình dữ liệu và các API truy vấn. Giao diện chỉ là một cách để người dùng khám phá dữ liệu đó. Các quy trình khác của IDP cũng có thể dùng cùng dữ liệu, chẳng hạn biểu mẫu tạo service, quy trình xin quyền, kiểm tra chính sách hay hướng dẫn xử lý sự cố.

## 2. Phân biệt catalog với danh sách dịch vụ và CMDB

Một danh sách dịch vụ thông thường có thể chỉ gồm tên và mô tả. Nó hữu ích để tra cứu sơ bộ nhưng khó trả lời câu hỏi về ownership, dependency, vòng đời hoặc cách vận hành.

CMDB (Configuration Management Database) thường tập trung vào các cấu hình và quan hệ của tài sản hạ tầng, thiết bị, phần mềm được quản lý trong hoạt động IT. Software catalog tập trung vào khả năng khám phá và hiểu các đơn vị phần mềm trong quá trình phát triển, phân phối và vận hành. Hai hệ thống có thể chia sẻ dữ liệu hoặc liên kết với nhau, nhưng mục tiêu và mức chi tiết không nhất thiết giống nhau.

Cũng cần phân biệt software catalog trong IDP với một **IT service catalog** dùng để công bố các dịch vụ mà người dùng có thể yêu cầu, ví dụ yêu cầu cấp máy ảo hoặc mở quyền truy cập. IT service catalog mô tả các lựa chọn dịch vụ và quy trình yêu cầu; software catalog mô tả các phần mềm, chủ sở hữu và quan hệ kỹ thuật. Một nền tảng có thể liên kết hai loại catalog: người dùng tìm thấy service trong software catalog rồi mở quy trình self-service tương ứng.

| Khái niệm | Trọng tâm | Câu hỏi thường gặp |
|---|---|---|
| Danh sách dịch vụ đơn giản | Tên và mô tả | Có những dịch vụ nào? |
| Software catalog | Thành phần phần mềm, ownership, metadata và quan hệ | Dịch vụ này là gì, ai sở hữu, phụ thuộc vào đâu? |
| CMDB | Tài sản cấu hình và quan hệ quản lý IT | Tài sản nào đang tồn tại và được cấu hình ra sao? |
| IT service catalog | Dịch vụ có thể yêu cầu và quy trình cung cấp | Tôi có thể yêu cầu loại tài nguyên hoặc hỗ trợ nào? |

Ranh giới giữa các hệ thống phụ thuộc vào cách tổ chức thiết kế. Điều quan trọng là xác định rõ mỗi hệ thống quản lý loại thông tin nào và nguồn nào được xem là có thẩm quyền cho từng trường dữ liệu.

## 3. Mô hình thông tin: catalog mô tả những gì?

Muốn catalog có ích, tổ chức cần thống nhất các loại thực thể và metadata tối thiểu. Không nên bắt đầu bằng cách yêu cầu mọi nhóm điền thật nhiều trường. Hãy bắt đầu từ những câu hỏi người dùng cần trả lời, sau đó chọn dữ liệu hỗ trợ trực tiếp cho các câu hỏi đó.

### 3.1. Các loại thực thể

Một mô hình thường gặp gồm:

- **System:** hệ thống hoặc sản phẩm lớn bao gồm nhiều thành phần phối hợp để phục vụ một mục tiêu nghiệp vụ.
- **Service:** đơn vị phần mềm có trách nhiệm tương đối độc lập, thường cung cấp chức năng qua API hoặc giao tiếp mạng.
- **Component:** thành phần nằm trong một service hoặc system, chẳng hạn worker, frontend, thư viện hay job xử lý nền.
- **API:** giao diện mà một thành phần cung cấp hoặc tiêu thụ.
- **Resource:** tài nguyên kỹ thuật gắn với phần mềm, chẳng hạn database, queue hoặc bucket, nếu tổ chức quyết định quản lý chúng trong catalog.

Không phải tổ chức nào cũng cần tất cả các loại trên. Cần chọn mô hình đủ diễn đạt kiến trúc thực tế mà vẫn dễ duy trì. Ví dụ, nếu một nhóm triển khai một ứng dụng nguyên khối, việc ép chia nó thành nhiều service chỉ để phù hợp catalog sẽ tạo ra dữ liệu giả tạo.

### 3.2. Các nhóm metadata

| Nhóm thông tin | Trường dữ liệu ví dụ | Giá trị đối với người dùng |
|---|---|---|
| Nhận diện | Tên định danh, tên hiển thị, mô tả, loại | Phân biệt và hiểu mục đích của mục catalog |
| Phân loại | Domain, system, tag, ngôn ngữ hoặc framework chính | Thu hẹp kết quả tìm kiếm |
| Ownership | Nhóm sở hữu, kênh hỗ trợ, người quản lý metadata | Biết liên hệ đúng nơi |
| Mã nguồn và tài liệu | Repository, tài liệu kiến trúc, runbook, API spec | Đi từ khám phá sang đọc và thay đổi phần mềm |
| Kiến trúc | API cung cấp, API sử dụng, dependency, system liên quan | Hiểu luồng phụ thuộc và phạm vi ảnh hưởng |
| Vận hành | Dashboard, log, trace, môi trường, mức độ quan trọng | Điều tra trạng thái và sự cố |
| Vòng đời | Experimental, development, production, deprecated hoặc retired | Biết mức độ sẵn sàng và kế hoạch hỗ trợ |
| Quản trị | Phân loại dữ liệu, yêu cầu kiểm soát, ngày cập nhật, nguồn dữ liệu | Đánh giá độ tin cậy và áp dụng chính sách |

Các trường như owner, tên định danh, mô tả và loại thành phần thường là dữ liệu nền tảng. Những trường khác nên được bổ sung theo nhu cầu và khả năng tự động hóa. Nếu catalog bắt buộc quá nhiều dữ liệu khó xác minh, nhóm phát triển có xu hướng điền cho đủ biểu mẫu; kết quả là catalog đầy trường nhưng thiếu độ tin cậy.

### 3.3. Quan hệ quan trọng hơn một tập hợp thẻ rời rạc

Một service riêng lẻ cho biết nó tồn tại. Các quan hệ của service giúp người đọc hiểu nó nằm ở đâu trong hệ thống.

Ví dụ:

- Service A **thuộc về** System bán hàng.
- Service A **được sở hữu bởi** nhóm Commerce.
- Service A **cung cấp** API đặt hàng.
- Service B **sử dụng** API đặt hàng.
- Service A **phụ thuộc vào** database đơn hàng.
- Service A **được triển khai trên** một runtime hoặc nền tảng cụ thể.

Có thể biểu diễn catalog như một đồ thị: thực thể là các nút, quan hệ là các cạnh. Khi một API thay đổi, đồ thị giúp xác định các service tiêu thụ API đó. Khi một nhóm thay đổi ownership, các mục liên quan có thể được tìm thấy để cập nhật. Quan hệ cần có ngữ nghĩa rõ ràng; không nên lưu tất cả dưới dạng tag văn bản vì khi đó hệ thống khó phân biệt “cung cấp API” với “sử dụng API”.

## 4. Catalog hỗ trợ tìm kiếm và khám phá như thế nào?

Khả năng tìm kiếm tốt bắt đầu từ cách người dùng đặt câu hỏi. Lập trình viên có thể không biết tên service, nhưng biết tên nghiệp vụ, API, nhóm sở hữu hoặc một lỗi đang gặp. Catalog nên hỗ trợ nhiều điểm bắt đầu:

- **Tìm theo từ khóa:** tên service, mô tả, tên miền nghiệp vụ, từ đồng nghĩa và thuật ngữ thường dùng.
- **Lọc theo facet:** loại thành phần, domain, owner, lifecycle, mức độ quan trọng hoặc công nghệ.
- **Duyệt theo quan hệ:** đi từ system đến service, từ service đến API và từ API đến consumer.
- **Tìm theo ownership:** tra cứu tất cả thành phần do một nhóm phụ trách.
- **Tìm theo trạng thái:** phân biệt thành phần đang hoạt động, thử nghiệm, ngừng phát triển hoặc đã retired.

Một kết quả tìm kiếm hữu ích cần hiển thị đủ ngữ cảnh để người dùng chọn đúng mục. Chỉ hiển thị tên là chưa đủ khi hai service có tên gần giống nhau. Kết quả nên cho biết mô tả ngắn, loại thành phần, domain, owner và lifecycle; các liên kết đến repository hoặc tài liệu có thể giúp người dùng hành động ngay.

Ví dụ, một lập trình viên mới được giao sửa luồng thanh toán nhưng chưa biết kiến trúc. Họ có thể tìm “payment” hoặc “thanh toán”, lọc theo domain Commerce, mở system liên quan, xem service xử lý giao dịch, rồi kiểm tra API và dependency. Từ bản ghi service, họ tiếp tục đến repository, hướng dẫn phát triển và dashboard. Catalog rút ngắn chuỗi tra cứu vốn trước đây phụ thuộc vào việc hỏi nhiều người hoặc tìm trong nhiều công cụ.

Tìm kiếm cũng cần xử lý các trường hợp dữ liệu không hoàn hảo. Tên hiển thị, tên kỹ thuật, tên cũ và từ đồng nghĩa có thể khác nhau. Một service đã đổi tên vẫn nên có cách tìm bằng tên cũ trong thời gian chuyển tiếp. Kết quả phải tôn trọng quyền truy cập: catalog có thể công khai metadata cơ bản trong nội bộ nhưng không được làm lộ secret, thông tin nhạy cảm hoặc đường dẫn mà người dùng không có quyền truy cập.

## 5. Catalog giúp hiểu kiến trúc và phạm vi ảnh hưởng

Tìm được một service mới chỉ là bước đầu. Để hiểu hệ thống, người dùng cần biết service đó làm gì, giao tiếp với thành phần nào và được vận hành ra sao.

### 5.1. Hiểu vị trí của service

Quan hệ giữa service, system và domain giúp trả lời service phục vụ năng lực nghiệp vụ nào. Điều này đặc biệt hữu ích trong tổ chức có nhiều nhóm và nhiều repository. Một tên kỹ thuật như **order-worker** có thể không nói rõ trách nhiệm, nhưng mô tả, domain và system liên quan sẽ đặt nó vào đúng bối cảnh.

### 5.2. Theo dõi dependency

Khi một service tiêu thụ API hoặc phụ thuộc vào database, catalog có thể hiển thị các quan hệ đó. Người đọc có thể lần theo dependency trực tiếp và, nếu mô hình hỗ trợ, dependency bắc cầu. Cần phân biệt quan hệ đã khai báo với quan hệ được quan sát từ runtime: hai loại dữ liệu có thể bổ sung cho nhau nhưng không nhất thiết giống nhau.

### 5.3. Hỗ trợ phân tích tác động

Trước khi thay đổi một API, nhóm phát triển có thể truy vấn danh sách consumer đã đăng ký. Trước khi ngừng một service, họ có thể xem các thành phần phụ thuộc, owner liên quan và dashboard cần theo dõi. Dữ liệu catalog giúp lập danh sách kiểm tra ban đầu; nhóm vẫn cần xác minh với hợp đồng API, cấu hình và quan sát runtime vì metadata có thể trễ hoặc thiếu.

### 5.4. Kết nối thông tin phát triển và vận hành

Một bản ghi service nên dẫn đến đúng repository, tài liệu kiến trúc, hướng dẫn chạy cục bộ, pipeline, dashboard và runbook. Nhờ vậy, catalog tạo ra một điểm vào nhất quán cho cả vòng đời phát triển và vận hành. Nó không cần sao chép nội dung của tất cả công cụ; thường nên lưu metadata ngắn gọn cùng liên kết đến nguồn chuyên trách.

## 6. Ví dụ về một bản ghi catalog

Ví dụ dưới đây minh họa một bản ghi service ở dạng YAML. Tên trường và cấu trúc là quy ước minh họa; một tổ chức cần định nghĩa schema chính thức, kiểu dữ liệu và quy tắc kiểm tra phù hợp với nền tảng của mình.

~~~yaml
apiVersion: platform.example.io/v1
kind: Service
metadata:
  name: checkout-api
  title: Checkout API
  description: Xử lý việc tạo đơn hàng và xác nhận thanh toán
  tags:
    - commerce
    - payment
    - http-api
  annotations:
    source-repository: https://git.example.io/commerce/checkout-api
    documentation: https://docs.example.io/commerce/checkout
spec:
  owner: group:commerce-platform
  system: system:commerce
  lifecycle: production
  criticality: high
  provides:
    - api:checkout-v1
  consumes:
    - api:inventory-v2
    - api:payment-v1
  dependsOn:
    - resource:orders-db
  links:
    dashboard: https://observe.example.io/d/checkout
    runbook: https://docs.example.io/runbooks/checkout
~~~

Bản ghi trên cung cấp các lối đi chính: người đọc biết service xử lý việc gì, nhóm nào sở hữu, thuộc system nào, cung cấp và tiêu thụ API nào, phụ thuộc vào tài nguyên nào, đồng thời có liên kết đến mã nguồn, tài liệu và công cụ vận hành.

Một schema tốt cần quy định rõ:

1. Tên định danh có duy nhất trong phạm vi catalog hay không.
2. owner, system, provides, consumes và dependsOn tham chiếu đến thực thể nào.
3. Trường nào bắt buộc theo từng loại thành phần.
4. Giá trị lifecycle và criticality được phép sử dụng.
5. URL phải thuộc miền được chấp nhận hay phải qua kiểm tra quyền truy cập.
6. Cách đánh dấu bản ghi đã ngừng hoạt động và cách xử lý tham chiếu đến bản ghi đó.

Nếu không có schema và quy tắc kiểm tra, các nhóm có thể dùng nhiều cách viết cho cùng một khái niệm, chẳng hạn Commerce, commerce và e-commerce. Dữ liệu vẫn hiển thị được nhưng việc lọc, tổng hợp và tự động hóa sẽ kém chính xác.

## 7. Dữ liệu catalog đến từ đâu và được duy trì ra sao?

Catalog chỉ hữu ích khi dữ liệu phản ánh tương đối sát thực tế. Việc nhập dữ liệu thủ công một lần thường tạo ra danh mục nhanh chóng lỗi thời. IDP nên kết hợp nhiều nguồn và chỉ định rõ nguồn có thẩm quyền cho từng loại thông tin.

| Nguồn | Dữ liệu có thể cung cấp | Lưu ý |
|---|---|---|
| Repository | Tên, mô tả, owner khai báo, loại thành phần, quan hệ và liên kết tài liệu | Có thể quản lý metadata cùng mã nguồn và review bằng pull request |
| CI/CD | Repository, pipeline, lần build hoặc deploy gần nhất | Phân biệt trạng thái pipeline với trạng thái vận hành thực tế |
| Nền tảng runtime hoặc cloud | Workload, namespace, môi trường, tài nguyên đang tồn tại | Cần ánh xạ tài nguyên runtime về service logic |
| Hệ thống identity hoặc nhóm | Nhóm, thành viên, kênh liên hệ | Tránh lưu danh sách cá nhân dễ lỗi thời nếu có thể tham chiếu nhóm |
| Hệ thống quan sát | Dashboard, service đang phát sinh telemetry, dependency quan sát được | Dữ liệu quan sát không thay thế hợp đồng dependency đã khai báo |
| Tài liệu và hệ thống quản lý thay đổi | Thiết kế, runbook, trạng thái deprecation và quyết định kiến trúc | Nên liên kết đến nguồn gốc thay vì sao chép toàn bộ |

Một luồng cập nhật điển hình có thể gồm:

~~~mermaid
flowchart TD
    A[Repository metadata] --> V[Ingest and validate]
    B[CI/CD events] --> V
    C[Runtime and cloud inventory] --> V
    D[Ownership and documentation] --> V
    V --> N[Normalize identifiers and relations]
    N --> I[Catalog index and relationship graph]
    I --> UI[Catalog UI and API]
    UI --> S[Search and discovery]
    UI --> W[Self-service workflows]
    UI --> O[Operational navigation]
~~~

Trong luồng này, bước kiểm tra và chuẩn hóa rất quan trọng. Tên repository có thể khác tên service; một nhóm có thể đổi tên; một tài nguyên runtime có thể được tạo lại với định danh mới. Catalog cần quy tắc ánh xạ để tránh tạo bản ghi trùng hoặc quan hệ mồ côi.

Một cách tiếp cận thực tế là để nhóm sở hữu khai báo metadata gần mã nguồn, sau đó pipeline xác thực và đồng bộ vào catalog. Nền tảng có thể tự bổ sung một số trường từ CI/CD hoặc runtime. Nhóm sở hữu chịu trách nhiệm về ý nghĩa và độ đúng của metadata; nhóm nền tảng chịu trách nhiệm về schema, API, trải nghiệm tìm kiếm, cơ chế đồng bộ và chính sách chung.

Không phải trường nào cũng nên lấy từ cùng một nguồn. Ví dụ, repository có thể là nguồn phù hợp cho mô tả và quan hệ API đã khai báo; hệ thống identity phù hợp hơn cho thông tin nhóm; runtime là nguồn tốt cho workload đang tồn tại. Cần xác định nguồn ưu tiên khi hai hệ thống cung cấp giá trị mâu thuẫn.

## 8. Chất lượng dữ liệu và quản trị catalog

Catalog tập trung tạo ra giá trị khi người dùng tin rằng thông tin đủ đúng để hành động. Vì vậy, chất lượng cần được quản lý liên tục.

### 8.1. Các lỗi dữ liệu thường gặp

- **Thiếu owner:** người dùng tìm được service nhưng không biết liên hệ ai.
- **Metadata cũ:** repository đã chuyển, nhóm đã đổi hoặc service đã retired nhưng bản ghi chưa cập nhật.
- **Trùng định danh:** cùng một service xuất hiện dưới nhiều tên hoặc nhiều bản ghi.
- **Quan hệ không hợp lệ:** consumer trỏ đến API không tồn tại hoặc dependency trỏ đến một tài nguyên đã bị xóa.
- **Mô tả quá chung:** nhiều bản ghi đều có mô tả như “backend service”, không giúp phân biệt chức năng.
- **Liên kết hỏng:** đường dẫn đến tài liệu, dashboard hoặc runbook không còn truy cập được.
- **Lẫn trạng thái:** pipeline thành công bị hiểu nhầm là service đang khỏe mạnh, hoặc workload còn tồn tại bị hiểu nhầm là service vẫn được hỗ trợ.

### 8.2. Cơ chế kiểm soát

Có thể áp dụng các kiểm tra tự động sau:

- Kiểm tra trường bắt buộc và kiểu dữ liệu theo loại thực thể.
- Kiểm tra định danh duy nhất và tham chiếu đến thực thể đã tồn tại.
- Kiểm tra owner có thể được phân giải thành nhóm hợp lệ.
- Kiểm tra URL và liên kết đến repository hoặc tài liệu.
- Ghi nhận nguồn, thời điểm đồng bộ và trạng thái xác thực của metadata.
- Phát hiện bản ghi lâu không cập nhật để yêu cầu owner xác nhận.
- Đánh dấu rõ trạng thái deprecated hoặc retired và xử lý dependency còn trỏ đến bản ghi đó.

Nên ưu tiên sửa lỗi ảnh hưởng trực tiếp đến việc khám phá và vận hành, chẳng hạn owner bị thiếu hoặc dependency sai. Không nên biến mọi trường metadata thành điều kiện chặn mọi hoạt động phát triển nếu trường đó chưa có nguồn đáng tin cậy.

### 8.3. Phân quyền và dữ liệu nhạy cảm

Catalog có thể được nhiều nhóm sử dụng, nhưng không phải mọi metadata đều phù hợp để hiển thị cho tất cả người dùng. Không lưu secret, token, mật khẩu hoặc dữ liệu nhạy cảm trong mô tả và annotation. Liên kết đến hệ thống hạn chế quyền phải tuân theo cơ chế phân quyền của hệ thống đích. Nếu catalog hỗ trợ lọc theo quyền, việc tìm kiếm và API cũng phải áp dụng cùng chính sách để tránh làm lộ tên hoặc quan hệ nhạy cảm qua kết quả truy vấn.

### 8.4. Trách nhiệm sở hữu

Một mô hình quản trị rõ ràng thường phân chia trách nhiệm như sau:

- **Nhóm phát triển sở hữu service:** khai báo và duy trì mô tả, owner, quan hệ, vòng đời và liên kết mà nhóm chịu trách nhiệm.
- **Nhóm nền tảng:** duy trì schema, quy tắc xác thực, cơ chế ingest, giao diện, API và khả năng tìm kiếm.
- **Nhóm kiến trúc hoặc quản trị kỹ thuật:** thống nhất quy ước phân loại và quan hệ ở phạm vi tổ chức khi cần.
- **Các hệ thống nguồn:** cung cấp dữ liệu vận hành hoặc tổ chức theo hợp đồng đã xác định.

Catalog nên làm rõ ai có quyền sửa từng trường. Nếu nhiều hệ thống cùng ghi một trường mà không có quy tắc ưu tiên, dữ liệu có thể liên tục bị ghi đè hoặc dao động giữa các giá trị.

## 9. Đo lường giá trị của software catalog

Số lượng bản ghi không đủ để kết luận catalog thành công. Một catalog có hàng nghìn mục nhưng thiếu owner, thiếu liên kết hoặc khó tìm vẫn tạo ra ít giá trị. Nên đo cả độ phủ dữ liệu, độ tin cậy và kết quả người dùng đạt được.

| Chỉ số | Cách diễn giải |
|---|---|
| Tỷ lệ service production có owner hợp lệ | Đánh giá khả năng tìm đúng nhóm chịu trách nhiệm |
| Tỷ lệ bản ghi còn mới theo ngưỡng đã định | Đánh giá độ tươi của metadata |
| Tỷ lệ dependency có tham chiếu hợp lệ | Đánh giá khả năng hiểu quan hệ giữa các thành phần |
| Tỷ lệ liên kết quan trọng còn hoạt động | Đánh giá khả năng đi từ catalog đến công cụ làm việc |
| Tỷ lệ truy vấn tìm được kết quả phù hợp | Đánh giá chất lượng tìm kiếm |
| Thời gian từ lúc bắt đầu tìm đến khi xác định được owner hoặc repository | Đo mức giảm ma sát khi khám phá |
| Tỷ lệ người dùng hoàn tất hành động tiếp theo từ catalog | Đo việc catalog có kết nối được với workflow thực tế hay không |

Cần kết hợp số liệu định lượng với phản hồi của lập trình viên. Ví dụ, nếu người dùng thường xuyên tìm “dịch vụ thanh toán” nhưng không tìm thấy checkout-api, vấn đề có thể nằm ở mô tả, từ đồng nghĩa hoặc cách phân loại. Nếu kết quả có đúng service nhưng người dùng vẫn phải hỏi trong chat để biết owner, metadata ownership chưa đủ rõ hoặc chưa đáng tin cậy.

## 10. Triển khai catalog theo từng bước

Một tổ chức có thể xây dựng catalog theo trình tự sau:

1. **Chọn tình huống sử dụng đầu tiên.** Ví dụ: tìm owner, tìm repository hoặc hiểu dependency của service production. Mục tiêu cụ thể giúp giới hạn metadata cần thiết.
2. **Xác định mô hình và schema tối thiểu.** Thống nhất loại thực thể, định danh, owner, lifecycle và các quan hệ cần hỗ trợ.
3. **Chọn nguồn dữ liệu có thẩm quyền.** Ghi rõ trường nào do repository, identity, CI/CD hay runtime cung cấp.
4. **Nhập dữ liệu và chuẩn hóa.** Bắt đầu từ một nhóm domain hoặc tập service có owner rõ ràng; xử lý trùng lặp và tham chiếu không hợp lệ.
5. **Tạo trải nghiệm tìm kiếm.** Hỗ trợ từ khóa, facet, trang chi tiết, quan hệ và liên kết đến công cụ liên quan.
6. **Tích hợp vào quy trình phát triển.** Dùng catalog trong onboarding, tạo service, review thay đổi, hỗ trợ sự cố và các workflow self-service.
7. **Đo lường và cải thiện.** Theo dõi truy vấn không có kết quả, bản ghi thiếu dữ liệu, liên kết hỏng và thời gian hoàn tất tác vụ.

Không nhất thiết phải nhập toàn bộ hệ thống cùng lúc. Một phạm vi nhỏ nhưng có dữ liệu đáng tin cậy giúp kiểm chứng mô hình và trải nghiệm trước khi mở rộng. Khi mở rộng, cần giữ quy tắc định danh và ownership nhất quán để catalog không biến thành tập hợp nhiều danh sách độc lập.

## 11. Những nguyên tắc thiết kế cần ghi nhớ

- **Thiết kế từ câu hỏi của lập trình viên:** mỗi trường dữ liệu nên phục vụ một nhu cầu khám phá, hiểu hệ thống hoặc hành động cụ thể.
- **Định danh ổn định:** tên hiển thị có thể thay đổi, nhưng định danh dùng trong quan hệ cần có quy tắc ổn định và quản lý đổi tên.
- **Ownership rõ ràng:** mỗi mục quan trọng cần có nhóm chịu trách nhiệm và cơ chế liên hệ.
- **Ưu tiên tự động hóa có kiểm soát:** lấy dữ liệu từ nguồn phù hợp, xác thực trước khi đồng bộ và ghi nhận nguồn gốc.
- **Mô hình quan hệ có ngữ nghĩa:** phân biệt cung cấp, tiêu thụ, sở hữu và phụ thuộc.
- **Liên kết đến nguồn chuyên trách:** catalog đóng vai trò điểm vào, còn repository, tài liệu, dashboard và runbook tiếp tục là nơi làm việc chuyên sâu.
- **Metadata tối thiểu nhưng hữu ích:** chỉ yêu cầu bắt buộc những trường có mục đích rõ và có cách duy trì.
- **Độ tin cậy là một phần của sản phẩm:** theo dõi dữ liệu cũ, tham chiếu hỏng và phản hồi tìm kiếm như các vấn đề cần xử lý thường xuyên.

Software catalog giúp biến tri thức phân tán về phần mềm thành một bản đồ có thể tìm kiếm và lần theo. Khi mỗi mục có định danh, mô tả, owner, vòng đời, quan hệ và liên kết đáng tin cậy, lập trình viên có thể nhanh chóng hiểu một service nằm ở đâu trong hệ thống và tìm đúng bước tiếp theo. Đó là nền tảng để IDP cung cấp trải nghiệm self-service nhất quán, giảm phụ thuộc vào tri thức truyền miệng và hỗ trợ các nhóm phát triển vận hành phần mềm có trách nhiệm hơn.

