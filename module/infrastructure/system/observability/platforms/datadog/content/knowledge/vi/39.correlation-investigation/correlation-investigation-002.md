# Đi từ triệu chứng người dùng đến service bị ảnh hưởng

“Bấm đặt hàng nhưng màn hình cứ quay” là một mô tả đúng về trải nghiệm, nhưng chưa phải tên lỗi kỹ thuật. Người dùng có thể đang chờ trình duyệt xử lý, một request mạng, API gateway, service nghiệp vụ hoặc một dependency. Bắt đầu bằng việc mở dashboard của service quen thuộc dễ khiến người điều tra bỏ qua phần đường đi thực sự có vấn đề.

Mục tiêu của bước điều tra này là chuyển phản ánh của người dùng thành một chuỗi bằng chứng: thao tác nào, trong thời gian nào, request nào liên quan và service nào chịu ảnh hưởng. Trong Datadog, có thể kết nối RUM với APM, rồi dùng logs, metrics và bản đồ phụ thuộc để kiểm tra phạm vi. Chỉ ra service cần điều tra trước chưa có nghĩa đã xác nhận nguyên nhân gốc.

Ví dụ xuyên suốt là ứng dụng mua hàng `shop-web` gọi `checkout-api`, sau đó gọi `inventory-api` để giữ hàng. Các tên, thời điểm và số liệu dưới đây là minh họa tự xây; không mô tả sự cố thật.

## 1. Định nghĩa đầu ra của bước điều tra

Một kết quả đủ để chuyển tiếp nên trả lời được:

| Câu hỏi | Ví dụ đầu ra có thể kiểm chứng |
| --- | --- |
| Người dùng không làm được gì? | Không hoàn tất thao tác đặt hàng ở trang checkout |
| Khi nào và ở đâu? | Khoảng 14:05–14:15, môi trường production, phiên bản web cụ thể |
| Bằng chứng phía người dùng là gì? | Một view/session có request đặt hàng lỗi hoặc chậm |
| Service nào liên quan trực tiếp? | Request đã liên kết tới entry span của `checkout-api` |
| Phạm vi ảnh hưởng đã biết? | Tập request đặt hàng ở một version/region, chưa kết luận toàn hệ thống |
| Cần điều tra tiếp ở đâu? | Span giữ hàng và log liên quan trong `inventory-api` |
| Điều gì còn chưa rõ? | Chưa xác nhận vì sao dependency xử lý chậm |

Phân biệt ba khái niệm:

- **Triệu chứng người dùng:** điều họ thấy hoặc tác vụ họ không hoàn tất được.
- **Service bị ảnh hưởng:** service có chức năng, độ trễ hoặc kết quả bị tác động trong luồng đó.
- **Vị trí nghi phát sinh vấn đề:** thành phần được bằng chứng hiện tại gợi ý cần điều tra sâu hơn.

Một dependency lỗi có thể làm nhiều service phía trên cùng chậm. Ngược lại, service đầu vào có thể tạo request sai khiến dependency trả lỗi hợp lệ. Cần giữ cả chuỗi gọi và ý nghĩa nghiệp vụ trước khi gán trách nhiệm.

## 2. Chuyển lời phản ánh thành phạm vi tìm kiếm

Từ một thông báo ngắn, ghi lại những gì đã biết và những gì còn thiếu. Không cần chờ đủ mọi thông tin mới bắt đầu kiểm tra dữ liệu hiện có.

| Thông tin | Vì sao có ích | Khi chưa có |
| --- | --- | --- |
| Thời điểm và múi giờ | Khoanh đúng cửa sổ sự cố | Dùng khoảng ước lượng, ghi rõ độ bất định |
| Trang hoặc màn hình | Thu hẹp hành trình | Bắt đầu từ chức năng nghiệp vụ được mô tả |
| Thao tác | Phân biệt lỗi tải trang với lỗi gửi yêu cầu | Kiểm tra các thao tác gần thời điểm phản ánh |
| Kết quả mong đợi và thực tế | Xác định điều gì được coi là thất bại | Tránh đồng nhất mọi HTTP 4xx với sự cố |
| Thiết bị, trình duyệt, app version | Tìm nhóm bị ảnh hưởng | So sánh theo dữ liệu thu thập được |
| Session, request ID hoặc mã hỗ trợ đã có | Tìm một thực thi cụ thể | Dùng phạm vi thời gian và các thuộc tính không nhạy cảm |

Ví dụ phiếu điều tra ban đầu:

```text
Phản ánh: bấm Đặt hàng, chờ khoảng 10 giây rồi thấy thông báo thử lại
Khoảng thời gian: 14:05–14:15, UTC+07:00
Ứng dụng: shop-web
Môi trường: production
Trang: /checkout
Chưa biết: trình duyệt, request cụ thể, service trả lỗi
```

Múi giờ cần được chuẩn hóa khi đối chiếu. 14:10 UTC+07:00 tương ứng 07:10 UTC. Một biểu đồ lệch bảy giờ có thể trông như không có sự cố dù dữ liệu đã được nhận đầy đủ.

Mở một cửa sổ đủ bao phủ trước và sau thời điểm phản ánh để thấy điểm bắt đầu, rồi thu hẹp dần. Không mở cả tháng và chọn sự kiện lỗi bất kỳ chỉ vì có tên tương tự. Giữ nguyên khoảng thời gian khi chuyển giữa RUM, APM và logs; nếu mở rộng cần ghi rõ lý do.

## 3. Bắt đầu từ trải nghiệm đã được quan sát

Nếu ứng dụng đã có RUM, chọn đúng application và môi trường rồi tìm session hoặc view phù hợp. RUM phân biệt session, view, action, error và resource; các sự kiện trong cùng trang được liên kết với view qua `view.id`. Chọn đúng loại sự kiện trước khi dùng thuộc tính của loại đó để tìm. [Tìm kiếm RUM events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

Với ví dụ, đường đi có thể là:

```text
Session có phản ánh
  → View /checkout
    → Action Đặt hàng
      → Resource POST /orders
        → Trace backend liên quan, nếu đã được thu thập và liên kết
```

Đây là hướng lần theo bằng chứng trong cùng hành trình, không phải khẳng định mọi action tự động chứa tất cả error hoặc request xảy ra gần nó. Cần xem timeline và dữ liệu thực tế để xác định thao tác nào đã dẫn tới request nào.

### 3.1. Tìm view hoặc session cụ thể

Một truy vấn minh họa khi tên view đã được ứng dụng đặt là `/checkout`:

```text
env:prod service:shop-web @view.name:"/checkout"
```

Tên môi trường và service phải thay bằng giá trị thực tế; ví dụ dùng `prod`, không giả định mọi tổ chức đều đặt tên như vậy. Chọn loại View để điều tra trang hoặc mở session liên quan từ một event đã tìm thấy.

Nếu đã có session ID do quy trình hỗ trợ cung cấp, dùng nó để tìm đúng hành trình thay vì tìm toàn bộ người dùng bằng thông tin cá nhân. Nếu có nhiều session phù hợp, đối chiếu thời gian, version và hành vi trước khi chọn một session làm mẫu.

### 3.2. Đọc timeline trước khi nhảy sang backend

RUM event side panel có Waterfall thể hiện các sự kiện liên quan của view. Có thể lọc theo thời gian hoặc thuộc tính; resource có thể dẫn tới backend trace đã được liên kết. [RUM Events Side Panel](https://docs.datadoghq.com/real_user_monitoring/explorer/events/).

Trong view mẫu, xác định:

1. Người dùng đã thực hiện thao tác đặt hàng chưa?
2. Có request liên quan được phát ra không?
3. Request bắt đầu và kết thúc khi nào, có phản hồi gì?
4. Có lỗi JavaScript hoặc hoạt động phía trình duyệt xảy ra trước khi request được gửi không?
5. Sau phản hồi, giao diện có chuyển sang bước tiếp theo hay tiếp tục treo?

Một timeline minh họa:

| Mốc tương đối | Sự kiện | Ý nghĩa ban đầu |
| --- | --- | --- |
| 0 ms | Action Đặt hàng | Người dùng đã thao tác |
| 60 ms | Bắt đầu `POST /orders` | Có request cần kiểm tra |
| 8.100 ms | Nhận HTTP 504 | Có phản hồi lỗi ở đường gọi |
| 8.150 ms | Hiện thông báo thử lại | Phù hợp triệu chứng được phản ánh |

Chuỗi này xác định một request ứng viên. Nó chưa cho biết gateway tự timeout, service giữ hàng chậm hay mạng giữa các thành phần gặp vấn đề.

### 3.3. Phân nhánh theo bằng chứng frontend

| Quan sát | Hướng điều tra hợp lý | Điều chưa nên kết luận |
| --- | --- | --- |
| Không có request, có JavaScript error trước thao tác xử lý | Kiểm tra frontend version và lỗi script | Backend chắc chắn gây ra lỗi |
| Có request và HTTP 5xx | Mở request/trace tương ứng, xác định nơi phát sinh phản hồi | Service cuối cùng trong sơ đồ là nguyên nhân gốc |
| Request mạng không có phản hồi đọc được | Kiểm tra network, CORS, edge và dữ liệu backend hiện có | Service chưa bao giờ nhận request |
| Request trả 2xx nhưng UI vẫn báo thất bại | Kiểm tra payload, kết quả nghiệp vụ và xử lý frontend | Giao dịch chắc chắn thành công vì HTTP 200 |
| Chậm trước khi request bắt đầu | Kiểm tra xử lý ở trình duyệt và hành trình | Thời gian đó đều là latency API |

RUM resource có các thuộc tính như method, URL/path và status code của fetch/XHR. Chúng giúp phân biệt một API nghiệp vụ với ảnh, script hoặc request phân tích hành vi cùng xuất hiện trong view. [Dữ liệu resource của RUM Browser](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

## 4. Từ resource của người dùng sang service backend

Chọn đúng request nghiệp vụ trước khi mở trace. Trong view checkout có thể có request kiểm tra tồn kho, gửi đơn hàng, analytics và tải ảnh. Request chậm nhất của cả trang không nhất thiết là request đang chặn thao tác đặt hàng.

Nếu cần tìm một nhóm request đặt hàng trong RUM, chọn loại Resource và dùng truy vấn minh họa:

```text
env:prod service:shop-web @resource.method:POST @resource.url_path:"/orders"
```

Có thể thêm điều kiện status khi câu hỏi là tập request HTTP lỗi:

```text
@resource.status_code:[500 TO 599]
```

Không giữ bộ lọc 5xx nếu đang điều tra HTTP 200 nhưng nghiệp vụ thất bại, hoặc request không có phản hồi đọc được. Bộ lọc là cách đặt câu hỏi lên dữ liệu; chọn điều kiện sai có thể loại chính các sự kiện cần tìm.

### 4.1. Điều kiện để có liên kết RUM–APM

Datadog liên kết request frontend với trace backend qua distributed tracing. Với browser, cần backend được instrument, các URL first-party phù hợp nằm trong `allowedTracingUrls` và có trace tương ứng được nhận. Cấu hình truyền context phải phù hợp backend. [Kết nối RUM và traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

Khi đã có liên kết, mở trace từ resource thay vì tự tìm một trace gần thời điểm đó. Trace ID cung cấp liên hệ mạnh hơn việc hai biểu đồ cùng tăng vào lúc 14:10. Sau khi mở vẫn cần đối chiếu endpoint, thời gian và môi trường để bảo đảm đang đọc request mong muốn.

Một hostname public như `api.shop.example` có thể trỏ tới gateway phục vụ nhiều service. Không lấy hostname làm tên service backend một cách máy móc. Service thực tế cần được xác nhận từ span, route của gateway hoặc nguồn định tuyến đã biết.

### 4.2. Nếu không có trace để mở

Không thấy trace không đồng nghĩa request không đến backend. Cần kiểm tra các lớp riêng:

| Lớp | Câu hỏi kiểm tra |
| --- | --- |
| Phạm vi tìm kiếm | Đúng application, env, thời gian và request chưa? |
| Browser instrumentation | Request có thuộc loại được theo dõi và URL được cấu hình phù hợp không? |
| Truyền context | Gateway/proxy có chuyển context theo cơ chế backend hỗ trợ không? |
| Backend instrumentation | Service tiếp nhận có phát span cho request đó không? |
| Sampling và retention | Dữ liệu chi tiết tương ứng có được nhận và còn được giữ không? |

Đối với request khác origin, các tracing header làm phát sinh yêu cầu CORS phù hợp; server cần cho phép các header và xử lý preflight theo cấu hình. Việc thiếu cấu hình ở đây cần được xử lý theo phạm vi origin cụ thể, không mở rộng tracing tới mọi bên thứ ba để thử. [Tracing headers và CORS của RUM–APM](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

Nếu chưa thể dùng trace ID, có thể tìm theo request ID sẵn có trong quy trình hỗ trợ hoặc log gateway, rồi đối chiếu route, trạng thái và thời gian. Đây là hướng nối bằng chứng thay thế, cần ghi mức chắc chắn; chỉ trùng thời điểm chưa đủ khẳng định hai record là cùng một request.

Không tăng tỷ lệ thu thập toàn hệ thống ngay khi thiếu một trace. Hãy xác định lớp thiếu trước, sau đó nếu cần thu thập bổ sung thì chọn phạm vi và thời gian phù hợp với câu hỏi điều tra.

## 5. Đọc trace để xác định service chịu ảnh hưởng

Trace View cho phép xem một trace qua flame graph, span list, waterfall hoặc map, cùng metadata của các span. Header cho biết service/resource ở gốc, trace ID và thời gian; trục thời gian của các span giúp đọc đường gọi cụ thể. [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Luồng minh họa:

```mermaid
flowchart LR
    U["Người dùng: Đặt hàng"] --> W["shop-web"]
    W --> G["api-gateway"]
    G --> C["checkout-api"]
    C --> I["inventory-api"]
    I --> D["Database giữ hàng"]
```

Đây là sơ đồ kiến trúc của ví dụ. Trace thực tế chỉ xác nhận các thành phần và quan hệ mà dữ liệu đã quan sát được; đừng điền những span còn thiếu bằng cách đoán theo sơ đồ.

### 5.1. Phân biệt span gọi ra với service nhận cuộc gọi

Một client span trong `checkout-api` có thể đo việc gọi `inventory-api`. Nếu trace còn có server span thuộc `inventory-api`, bằng chứng cho đường đi và thời gian xử lý ở service nhận rõ hơn. Nếu chỉ có client span, ta biết caller đang chờ hoặc nhận lỗi khi gọi dependency, nhưng chưa biết đầy đủ diễn biến trong dependency.

Tương tự, một span truy vấn SQL do ứng dụng tạo không tự chứng minh đã instrument process database. Cần đọc loại span, service/base service và metadata thay vì coi mọi hàng trên trace là một service độc lập có owner riêng.

### 5.2. Đọc thời gian mà không cộng lặp

Các span thường lồng nhau. Ví dụ tự xây cho một request:

| Phần được đo | Duration minh họa | Cách đọc |
| --- | --- | --- |
| Entry span của gateway | 8.050 ms | Khoảng xử lý tổng ở gateway |
| Entry span của `checkout-api` | 7.850 ms | Nằm trong khoảng chờ của gateway |
| Lời gọi từ checkout sang inventory | 7.700 ms | Một phần của thời gian checkout |
| Server span ở `inventory-api` | 7.600 ms | Có bằng chứng service nhận xử lý lâu |
| SQL client span trong inventory | 7.400 ms | Một phần thời gian inventory dành cho lời gọi database |

Không cộng các duration này để ra tổng thời gian người dùng. Chúng có thể bao gồm nhau. Cũng không gọi 7.400 ms là thời gian CPU của database; đó là khoảng đo ở một client span, cần điều tra sâu thêm để phân biệt thực thi, chờ, mạng và các yếu tố khác.

Từ bảng này có thể nói: `checkout-api` chịu độ trễ của đường gọi giữ hàng; `inventory-api` là một service có bằng chứng thời gian xử lý cao trong request mẫu. Có thể ưu tiên xem hoạt động truy vấn tại inventory, nhưng chưa đủ để khẳng định nguyên nhân là thiếu index, khóa dữ liệu hay tài nguyên.

### 5.3. Đọc lỗi theo tầng

Một HTTP 504 ở gateway chỉ cho biết một phản hồi trên đường vào; service phía sau có thể trả lỗi, còn đang xử lý hoặc đã bị timeout ở một biên khác. Khi có dữ liệu, đối chiếu:

- Span nào kết thúc với lỗi và thông điệp gì?
- Các span cha có chờ lời gọi đó trước khi kết thúc không?
- Service nhận có ghi nhận request và kết luận riêng không?
- Có retry khiến một thao tác người dùng tạo nhiều lời gọi không?
- Lỗi ở dependency là lỗi hệ thống hay phản hồi nghiệp vụ dự kiến?

Một lần hết hàng trả 409 theo hợp đồng có thể là kết quả nghiệp vụ hợp lệ, trong khi lỗi frontend không xử lý được phản hồi đó vẫn khiến người dùng mắc kẹt. Service cần sửa hành vi có thể khác nơi phát ra status code. Vì vậy, giữ kết quả mong đợi của người dùng trong suốt đường điều tra.

## 6. Từ một request mẫu sang phạm vi service

Một trace xác nhận chuyện gì đã xảy ra với request đó. Để xác định sự cố rộng đến đâu, mở service và resource liên quan trong cùng khoảng thời gian, kiểm tra số request, lỗi và latency, rồi so sánh với thời gian trước đó.

Service Page tổng hợp dữ liệu về sức khỏe service, resource, dependencies, deployments và các phần điều tra liên quan. Dùng đây làm điểm tập hợp bằng chứng sau khi đã xác định được service ứng viên. [Service Page](https://docs.datadoghq.com/tracing/services/service_page/).

Với `checkout-api`, ưu tiên resource thực tế phục vụ `POST /orders`, không chỉ đồ thị chung của mọi endpoint. Có thể tìm các span liên quan bằng query minh họa:

```text
env:prod service:checkout-api resource_name:"POST /orders"
```

`resource_name` là thuộc tính dành riêng trong Trace Explorer; các span attribute khác thường dùng tiền tố `@`. Chọn giá trị resource mà dữ liệu thực tế ghi nhận, vì framework có thể đặt tên khác ví dụ. [Cú pháp Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/).

### 6.1. Tránh bị che bởi dữ liệu tổng hợp

Giả sử cùng cửa sổ có 10.000 request cho cả service, nhưng chỉ 80 request đặt hàng, trong đó 32 lỗi:

```text
Tỷ lệ lỗi toàn service: 32 / 10.000 = 0,32%
Tỷ lệ lỗi ở phạm vi đặt hàng: 32 / 80 = 40%
```

Cả hai con số đều đúng trong ví dụ. Con số toàn service có thể che một chức năng quan trọng đang gặp lỗi nặng. Đồng thời, 40% request đặt hàng lỗi chưa có nghĩa 40% người dùng bị ảnh hưởng: một người có thể gửi lại nhiều request.

Khi phân tích, ghi rõ mẫu số là request, session, người dùng quan sát được hay lần thực hiện tác vụ. Không thay đổi mẫu số giữa hai biểu đồ rồi xem chúng như cùng một tỷ lệ.

### 6.2. So sánh những lát cắt có ý nghĩa

| Lát cắt | Câu hỏi điều tra |
| --- | --- |
| Endpoint/resource | Chỉ luồng đặt hàng hay nhiều chức năng cùng bị ảnh hưởng? |
| Backend version | Có tập trung ở bản triển khai mới không? |
| Region/zone | Chỉ một vùng hay nhiều vùng? |
| Pod/host | Có tập trung vào một nhóm instance không? |
| Web version, browser, device | Có liên quan một bản frontend hoặc môi trường người dùng không? |
| Trước và trong khoảng lỗi | Có thay đổi rõ ràng đúng thời gian triệu chứng không? |

Không tự động mang filter version của frontend sang backend. `shop-web` và `checkout-api` có thể có lịch phát hành khác nhau. Khi chuyển sản phẩm, giữ thời gian và môi trường, rồi xác nhận service/version đích theo dữ liệu của nó.

APM trace metrics đo request, lỗi và latency, có cơ chế tính khác với tập span được lưu để tìm kiếm. Với OpenTelemetry, sampling trước nơi tạo metrics có thể ảnh hưởng phạm vi tính toán. Vì vậy, không dùng số trace tìm thấy làm mẫu số đại diện cho toàn bộ lưu lượng nếu chưa biết đường thu thập. [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

## 7. Dùng Service Map để mở rộng đúng hướng

Service Map hiển thị các service và quan hệ phụ thuộc quan sát được từ dữ liệu APM/RUM. Có thể inspect một service để xem phía gọi vào và phía nó gọi ra, rồi đi tiếp từng dependency. Bản đồ cũng hỗ trợ phạm vi thời gian và môi trường. [Service Map](https://docs.datadoghq.com/tracing/services/services_map/).

Trong ví dụ, bắt đầu từ `checkout-api` đã được nối với triệu chứng, sau đó kiểm tra `inventory-api`. Không tìm node có màu nổi bật nhất trên bản đồ rồi tuyên bố đó là nguyên nhân của phản ánh người dùng. Một node khác có thể đang có vấn đề nhưng không nằm trong request đặt hàng đang xét.

Hai câu hỏi hữu ích khi mở rộng:

1. Những service nào gọi cùng dependency nghi vấn và có dấu hiệu tương tự?
2. Có service cùng đường nghiệp vụ nhưng vẫn hoạt động bình thường để làm nhóm so sánh không?

Ví dụ `checkout-api` và một luồng cập nhật giỏ hàng đều gọi inventory. Nếu cả hai cùng chậm ở lời gọi giữ hàng trong khoảng sự cố, phạm vi có thể rộng hơn một endpoint của checkout. Nếu chỉ checkout chậm trong khi lời gọi inventory từ luồng khác bình thường, cần kiểm tra khác biệt về operation, payload, version hoặc nhóm dữ liệu.

Một cạnh trên Service Map cho biết quan hệ đã được quan sát, không chứng minh mọi request của caller đều dùng cạnh đó. Khi có filter hoặc độ bao phủ instrument chưa đầy đủ, bản đồ nhìn thấy cũng không thay thế bản mô tả toàn bộ kiến trúc. Dùng nó để chọn bước kiểm tra tiếp, rồi quay về trace và số liệu của phạm vi phù hợp.

## 8. Đối chiếu logs và hạ tầng mà không mất ngữ cảnh

Khi đã có service ứng viên, cần tìm bằng chứng hỗ trợ trong cùng request hoặc cùng tập thực thi. Logs có thể giải thích timeout, retry, validation hay lỗi kết nối mà span tổng quát chưa thể hiện đầy đủ.

Datadog hỗ trợ liên kết logs–traces qua trace ID, span ID cùng `env`, `service`, `version`. Các giá trị cần được thu thập thành attributes qua JSON hoặc parsing phù hợp. [Liên kết logs và traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Ưu tiên mở log từ trace hoặc span khi đã có correlation. Nếu tìm thủ công, bắt đầu bằng service/env/thời gian, sau đó đối chiếu trace ID hay request ID. Một log “timeout” gần thời điểm lỗi nhưng thuộc request khác chỉ là gợi ý.

Ví dụ bản ghi đã được xác nhận liên quan có thể nói:

```text
service: inventory-api
env: prod
operation: reserve_stock
outcome: timeout
trace: cùng trace với request đặt hàng mẫu
```

Đây là bản mô tả bằng chứng, không phải schema log bắt buộc hoặc tên field được mọi ứng dụng tự sinh. Không tự thêm trace ID vào một log cũ để tạo cảm giác chúng đã liên kết.

### 8.1. Giữ service identity nhất quán

Unified Service Tagging dùng `env`, `service`, `version` để kết nối và xem dữ liệu ở cùng phạm vi. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Nếu traces dùng `inventory-api` nhưng logs dùng tên container không liên quan, người điều tra có thể bỏ sót dữ liệu khi chuyển sản phẩm. Khi gặp khoảng trống, kiểm tra thuộc tính thực tế trước khi kết luận không có log.

Version của từng service vẫn phải theo bản chạy của service đó. Việc dùng cùng một tag key không có nghĩa mọi service trong request phải có cùng giá trị version.

### 8.2. Dùng metrics hạ tầng làm bằng chứng hỗ trợ

Sau khi biết instance hoặc nhóm instance liên quan, xem các tín hiệu phù hợp với giả thuyết: CPU, memory, restart, network, connection pool hoặc hàng đợi đã có dữ liệu. Chọn đúng host/pod của service cần xét, cùng khoảng thời gian.

| Quan sát | Gợi ý cần kiểm tra | Điều chưa được chứng minh |
| --- | --- | --- |
| Một pod restart trong khoảng lỗi | Request có đi qua pod đó không? | Mọi người dùng đều bị pod đó ảnh hưởng |
| CPU tăng cùng latency | Tải hoặc phần xử lý nào tăng? | CPU là nguyên nhân trực tiếp của tất cả timeout |
| Pool chờ lâu | Những operation nào cần pool? | Database chắc chắn thiếu tài nguyên |
| Nhiều service dùng chung host đều chậm | Có vấn đề tài nguyên chung không? | Service nào cũng có lỗi mã nguồn riêng |

Không bắt đầu từ mọi host trong hệ thống khi đã có trace chỉ ra một nhóm nhỏ. Cũng không bỏ qua service chỉ vì CPU thấp: chờ I/O, lock hoặc dependency có thể gây latency mà không làm CPU ứng dụng cao.

Trace và log được lấy mẫu độc lập, nên log có trace ID nhưng trace không được nhận hoặc không còn được giữ là tình huống có thể xảy ra. Ghi nhận giới hạn đó khi suy luận, thay vì xem nó luôn là cấu hình sai. [Lưu ý về sampling độc lập](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

## 9. Khi không có đủ RUM hoặc không tìm được session

Một phản ánh hợp lệ vẫn có thể không có session tương ứng trong tập dữ liệu đang xem. Có thể thiếu instrument ở màn hình đó, sai application, ngoài khoảng lưu giữ hoặc dữ liệu đã được sampling/lọc. Không tìm thấy một hành trình không chứng minh người dùng không gặp lỗi.

Có thể đi theo đường thay thế, với mức chắc chắn được ghi rõ:

| Đầu vào đang có | Đường tiếp cận |
| --- | --- |
| Request ID do ứng dụng cấp | Tìm log/trace đã ghi ID đó rồi đối chiếu endpoint và thời gian |
| Thời gian cùng URL thao tác | Kiểm tra gateway và API resource phù hợp trong cửa sổ hẹp |
| Synthetic test thất bại cùng hành trình | Dùng request của test để xác định service ứng viên; kiểm tra dữ liệu người dùng riêng |
| Chỉ phản ánh “checkout chậm” | Bắt đầu từ entry point của luồng đã biết, kiểm tra latency/error theo resource |
| Chưa biết entry point backend | Xác nhận route/gateway hoặc bản đồ kiến trúc do nhóm sở hữu cung cấp |

Synthetic test tái hiện được lỗi giúp tăng bằng chứng về luồng, nhưng không tự đo số người dùng thật bị tác động. Một request kiểm thử thành công cũng không phủ định lỗi ở nhóm người dùng có trình duyệt, region hoặc dữ liệu đầu vào khác.

Trong trường hợp chỉ có thời gian và endpoint, báo cáo nên dùng ngôn ngữ phù hợp: “Trong cùng cửa sổ, `POST /orders` ở `checkout-api` có lỗi tăng; chưa nối được trực tiếp tới session được phản ánh.” Câu này hữu ích và chính xác hơn việc khẳng định đã tìm đúng request khi chưa có ID liên kết.

Nếu cần quan sát bổ sung, chọn một thao tác thực hành hoặc một request kiểm soát được để kiểm tra đường nối. Với tác vụ có tác dụng phụ như tạo đơn hàng hoặc thanh toán, dùng môi trường và dữ liệu kiểm thử phù hợp; không lặp lại giao dịch production chỉ để tìm trace.

## 10. Kết luận theo mức bằng chứng

Sau các bước trên, có thể chưa biết nguyên nhân gốc nhưng vẫn có đủ thông tin để chọn service và nhóm điều tra tiếp. Ghi kết luận thành các phần phân biệt được:

| Mức | Ví dụ trong tình huống minh họa |
| --- | --- |
| Quan sát trực tiếp | RUM resource đặt hàng liên kết tới trace có entry span `checkout-api` |
| Phạm vi đã kiểm tra | Lỗi tăng ở resource đặt hàng, không tăng tương tự ở endpoint đọc danh mục |
| Quan hệ phụ thuộc đã thấy | Request mẫu gọi `inventory-api`; server span inventory kéo dài |
| Giả thuyết ưu tiên | Chậm ở thao tác giữ hàng có thể đang làm checkout chờ và timeout |
| Giới hạn | Chưa xác nhận cơ chế chậm bên trong inventory; chưa đủ dữ liệu định lượng người dùng ngoài mẫu RUM |
| Bước tiếp theo | Điều tra operation giữ hàng với trace, logs và metrics tương ứng |

### Ví dụ ghi nhận đủ để bàn giao

```text
Triệu chứng:
  Đặt hàng chờ lâu rồi báo thử lại ở shop-web, khoảng 14:05–14:15 UTC+07.

Bằng chứng nối luồng:
  View /checkout có POST /orders trả 504.
  Resource liên kết tới trace của checkout-api trong env prod.

Service chịu ảnh hưởng:
  checkout-api: request đặt hàng có latency và lỗi tăng trong phạm vi đã chọn.
  inventory-api: server span giữ hàng trong trace mẫu có thời gian cao.

Nhận định hiện tại:
  Ưu tiên điều tra đường giữ hàng; chưa kết luận nguyên nhân nằm ở database.

Bằng chứng cần đính kèm trong công việc thực tế:
  Link RUM event/view, trace mẫu, query service/resource và cửa sổ thời gian.

Điểm còn thiếu:
  Phạm vi người dùng đầy đủ và nguyên nhân nội bộ của thao tác giữ hàng.
```

Các ID và link thực tế phải được ghi khi làm việc trên dữ liệu thật. Đừng tạo giá trị giả để làm mẫu ghi nhận trông hoàn chỉnh.

Khi xác định owner, dùng metadata sở hữu service đã được tổ chức duy trì. Nhóm phát hiện triệu chứng ở frontend không mặc nhiên là nhóm chịu trách nhiệm mọi lỗi phía sau; nhóm sở hữu dependency cũng cần nhận chuỗi bằng chứng cụ thể thay vì chỉ một ảnh biểu đồ chậm.

## 11. Bài thực hành: ba triệu chứng giống nhau, ba hướng điều tra

Trong một hệ thống thực hành có frontend và ít nhất một API được instrument, chuẩn bị ba tình huống riêng. Giữ dữ liệu, môi trường và thao tác có kiểm soát để tập trung vào cách lần theo bằng chứng.

| Tình huống | Triệu chứng bên ngoài | Bằng chứng cần tìm | Kết luận ban đầu phù hợp |
| --- | --- | --- | --- |
| A: Lỗi script trước request | Bấm nút nhưng không hoàn tất | JavaScript error, không có request nghiệp vụ tương ứng trong timeline đã kiểm tra | Ưu tiên frontend và version liên quan |
| B: Dependency chậm | Chờ lâu rồi báo thử lại | Resource chậm, trace qua entry service và dependency, thời gian chờ tương ứng | Entry service chịu ảnh hưởng; dependency cần điều tra tiếp |
| C: Phản hồi 2xx nhưng dữ liệu không được UI xử lý | Giao diện vẫn treo | Request đã hoàn tất, lỗi xử lý kết quả phía client hoặc kết quả nghiệp vụ chưa đạt | Chưa thể kết luận API thành công về nghiệp vụ chỉ từ status |

Với mỗi tình huống:

1. Ghi triệu chứng bằng ngôn ngữ người dùng và cửa sổ thời gian.
2. Tìm một hành trình hoặc request cụ thể.
3. Ghi đường nối từ RUM sang backend nếu có.
4. Xác định service bị ảnh hưởng và mức bằng chứng.
5. Kiểm tra một tập request tương tự cùng một nhóm so sánh bình thường.
6. Viết kết luận ngắn có giả thuyết, giới hạn và bước tiếp theo.

Thử thêm một biến thể không giữ lại trace mẫu. Người học cần biết chuyển sang log/request ID hoặc kiểm tra service theo phạm vi, đồng thời hạ mức khẳng định về liên hệ trực tiếp. Mục tiêu không phải luôn tìm được một root cause, mà là chọn đúng đường điều tra và nói rõ dữ liệu đang hỗ trợ điều gì.

## 12. Điều kiện kết thúc bước xác định service

Có thể chuyển sang điều tra sâu khi đã giữ được các đầu ra sau:

- Triệu chứng được mô tả thành hành động và kết quả thực tế của người dùng.
- Thời gian, múi giờ, application/env và phạm vi ban đầu đã rõ.
- Có một bằng chứng mẫu hoặc đã ghi rõ vì sao chưa nối trực tiếp được tới phản ánh.
- Service/resource liên quan được xác định từ dữ liệu hoặc nguồn định tuyến đáng tin cậy.
- Phạm vi lỗi được kiểm tra ở lát cắt thích hợp, có mẫu số và nhóm so sánh rõ ràng.
- Service bị ảnh hưởng được phân biệt với vị trí nghi phát sinh nguyên nhân.
- Link, query, owner cần phối hợp và câu hỏi điều tra tiếp đã được ghi lại.

Một đường điều tra tốt giữ được liên hệ giữa trải nghiệm người dùng và các thực thi kỹ thuật. Khi chuyển từ RUM sang APM, logs hoặc metrics, người điều tra luôn biết mình đang theo cùng bằng chứng, đang mở rộng phạm vi hay đang kiểm tra một giả thuyết mới.
