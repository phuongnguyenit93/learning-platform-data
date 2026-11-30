# Lập danh mục telemetry và dữ liệu nhạy cảm có thể bị thu thập

Một nhóm có thể đã bỏ mật khẩu khỏi application log nhưng vẫn để địa chỉ email trong URL, mã khách hàng trong metric tag hoặc nội dung hồ sơ trên ảnh chụp Synthetic test. Dữ liệu quan sát không chỉ là message của log. Mỗi SDK, integration, Agent và công cụ CI đều có đường tạo dữ liệu riêng, và metadata cũng là dữ liệu cần xem xét.

Lập danh mục giúp trả lời: hệ thống đang gửi loại telemetry nào, có những trường gì, chúng phục vụ câu hỏi vận hành nào, có thể chứa thông tin nhạy cảm ở đâu và ai chịu trách nhiệm xác minh. Đây là đầu vào để chọn biện pháp giảm dữ liệu, lọc, che, phân quyền và lưu giữ ở bước sau.

Datadog nhận dữ liệu qua nhiều đường như Agent, API, integrations và SDK. Tài liệu về giảm rủi ro dữ liệu cũng nhắc tới tags, tên/descriptions của tài nguyên và nội dung do người dùng tạo, ngoài logs hay traces. Vì vậy, danh mục cần theo cả đường tự động và đường cấu hình thủ công. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/).

Bài học dùng ứng dụng `shop-web`, service `checkout-api`, database đơn hàng và pipeline CI làm ví dụ. Tất cả giá trị minh họa đều là dữ liệu giả; việc học không yêu cầu sao chép dữ liệu thật hoặc bí mật vào một bảng kiểm kê.

## 1. Xác định mục tiêu và ranh giới của danh mục

Danh mục telemetry khác danh sách sản phẩm đang trả phí. “Có APM và Logs” chỉ cho biết nhóm tính năng; để đánh giá dữ liệu cần biết nguồn, trường, đường đi và cách sử dụng cụ thể.

| Câu hỏi | Đầu ra cần có |
| --- | --- |
| Nguồn nào tạo dữ liệu? | Service, ứng dụng web/mobile, hạ tầng, integration hoặc job CI |
| Dữ liệu đi theo đường nào? | SDK/Agent/forwarder/Collector/API và đích nhận |
| Trường nào có thể nhạy cảm? | Tên trường hoặc vị trí cụ thể, không chỉ tên sản phẩm |
| Vì sao cần trường đó? | Câu hỏi điều tra, lọc, nhóm hoặc cảnh báo mà nó hỗ trợ |
| Đã thu thập hay mới có khả năng? | Trạng thái kèm bằng chứng và cấu hình đã kiểm tra |
| Ai sở hữu và quyết định? | Owner nguồn, owner pipeline xử lý và người xác nhận yêu cầu dữ liệu |
| Bản sao khác nằm ở đâu? | Lưu tại nguồn, buffer, backend, archive, export hoặc kênh chia sẻ |

Chọn ranh giới đủ cụ thể để hoàn thành được, chẳng hạn “luồng checkout production, gồm browser → API → database và CI phát hành service”. Những ứng dụng ngoài phạm vi được ghi là chưa kiểm kê, không được suy rộng từ một service đã xem.

Danh mục có thể gồm hai tầng:

- **Tầng luồng dữ liệu:** mỗi nguồn gửi gì, qua đâu, tới đâu và owner nào.
- **Tầng trường đáng chú ý:** từng field hoặc loại nội dung có mục đích, độ nhạy, trạng thái thu thập và bằng chứng riêng.

Một mẫu log chứa nhiều field có thể hỗ trợ xác minh nhiều dòng danh mục, nhưng không nên gộp email, trace ID và duration thành một dòng “payload” rồi đánh giá cùng mức.

## 2. Phân loại theo ý nghĩa sử dụng và mức nhạy cảm

Phân loại ở đây là quy ước kỹ thuật để thảo luận trong tổ chức, không phải kết luận pháp lý cho mọi nơi. Một trường có thể thuộc nhiều nhóm và mức xử lý cuối cùng cần theo chính sách dữ liệu của hệ thống.

| Nhóm | Ví dụ có thể gặp trong telemetry | Câu hỏi cần đặt |
| --- | --- | --- |
| Bí mật xác thực | Password, access token, session cookie, private key, API/application key có quyền tương ứng | Có cần nội dung này để quan sát không, hay chỉ cần loại lỗi xác thực? |
| Thông tin nhận diện/liên hệ | Email, số điện thoại, địa chỉ, user/account ID, IP theo ngữ cảnh | Có cần xác định cá nhân hay chỉ cần nối một thực thi? |
| Nội dung nghiệp vụ hạn chế | Giỏ hàng, giá theo hợp đồng, dữ liệu hồ sơ, ghi chú nội bộ, tài liệu người dùng | Có thể thay bằng loại tác vụ, mã kết quả hoặc số lượng không? |
| Thông tin kỹ thuật nội bộ | Hostname, path, database/table name, cấu trúc service, tên dự án chưa công bố | Ai cần xem, và nơi chia sẻ có phù hợp không? |
| Định danh liên kết | Trace ID, span ID, request ID, session ID | Nó liên kết được tới dữ liệu nhạy cảm nào khác? |
| Số đo và metadata vận hành | Duration, status, env, service, version, region | Giá trị hoặc tag đi kèm có mang dữ liệu ngoài mục tiêu không? |

Không đánh giá chỉ theo tên field. `message` có thể chứa câu chung hoặc toàn bộ request body. `customer_id` có thể là mã nội bộ nhưng vẫn nối được về khách hàng. `resource.name` có thể là route chuẩn hóa hoặc một đường dẫn chứa dữ liệu người dùng.

### 2.1. Có thể liên kết gián tiếp vẫn cần ghi nhận

Một ID ngẫu nhiên không hiển thị tên người dùng vẫn có thể được tra sang một hệ thống khác. Ghi rõ khả năng liên kết, người có quyền làm việc đó và mục đích cần giữ ID.

Hash hoặc một giá trị đã biến đổi không tự chứng minh dữ liệu đã mất mọi khả năng nhận diện. Chẳng hạn email có tập giá trị dự đoán được và một hash ổn định còn có thể nối nhiều hoạt động. Danh mục nên ghi phép biến đổi, vị trí thực hiện và khả năng liên kết còn lại, thay vì chỉ đánh dấu “đã hash → hết nhạy cảm”.

### 2.2. Phân biệt credential dùng cho thu thập với dữ liệu được quan sát

Khóa dùng để Agent hoặc job CI gửi dữ liệu là tài sản cấu hình cần quản lý; nội dung khóa không nên trở thành một field của telemetry ứng dụng. Ghi tham chiếu tới secret store hoặc owner, không chép giá trị khóa vào danh mục.

RUM browser client token có vai trò và đặc điểm khác backend API key: tài liệu Datadog mô tả nó hiện diện ở phía client để gửi dữ liệu về application tương ứng. Không dùng tên gọi chung “token” để coi mọi loại có cùng quyền hoặc cùng cách xử lý. [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/).

## 3. Rà soát theo từng nhóm telemetry

Bảng sau là danh sách vị trí cần kiểm tra, không khẳng định mọi sản phẩm hoặc cấu hình đều tự thu thập tất cả nội dung đó.

### 3.1. Logs

| Vị trí | Ví dụ cần xem xét |
| --- | --- |
| Message tự do | Exception ghép đầu vào, thông báo validation, chuỗi debug |
| Structured attributes | Request/response fields, header, user/account context do ứng dụng ghi |
| URL/path/query | Email, mã hồ sơ, access token trong đường dẫn hoặc query string |
| Stack trace | Message, path, tên file hoặc thông tin được ghép vào exception |
| Context hạ tầng | Host, container, filename, service và tags |

Datadog có thể nhận nhiều định dạng log do nguồn lựa chọn gửi. Các biện pháp ở Agent, Scanner hoặc pipeline nằm ở những điểm khác nhau trên đường dữ liệu; kiểm kê phải xác định nơi nội dung gốc đã xuất hiện trước khi bị xử lý. [Log Management Data Security](https://docs.datadoghq.com/data_security/logs/).

Đừng chỉ mở log error. Một dòng info “incoming request” có thể chứa payload, trong khi dòng error chỉ có mã lỗi. Các chế độ debug bật tạm và log của reverse proxy, gateway hoặc thư viện cũng cần nằm trong phạm vi nguồn nếu chúng gửi cùng luồng.

### 3.2. Traces và span attributes

Kiểm tra URL, resource/span name, error message/stack, user tags, custom attributes và các trường do instrument library hoặc mã ứng dụng bổ sung. Header, query hoặc payload cần được xem theo khả năng và cấu hình thực tế, không giả định mặc định giống nhau giữa ngôn ngữ.

Datadog mô tả dữ liệu SDK có thể gồm thông tin cá nhân trong URI, IP, login ID hoặc database statement; hành vi thu thập và obfuscation khác theo SDK/cấu hình. Cần đọc đúng phiên bản và kiểm tra dữ liệu nhận. [APM Data Security](https://docs.datadoghq.com/tracing/configure_data_security/).

Ví dụ `GET /customers/{id}` khác `GET /customers/customer-demo-42`. Route chuẩn hóa giúp phân tích endpoint, còn đường dẫn cụ thể có thể làm lộ định danh và tăng số nhóm. Danh mục nên ghi field nào giữ dạng chuẩn hóa và field nào còn URL đầy đủ.

### 3.3. Metrics và tags

Metric value thường là số nhưng tên metric và tags có thể mang thông tin. Kiểm tra cả custom metrics, metrics từ integration và những số đo được tạo từ logs/traces.

Ví dụ cần đánh giá:

```text
checkout.request.duration{env:prod,service:checkout-api,region:region-a}
```

so với một thiết kế gắn email vào chiều dữ liệu:

```text
checkout.request.duration{customer_email:demo-user@example.test}
```

Đây là ký hiệu minh họa metric và tag, không phải lệnh gửi dữ liệu. Trường email không cần thiết cho câu hỏi latency theo service; nó còn tạo nhiều tổ hợp tag khi áp dụng cho nhiều người dùng.

Tags là chiều dữ liệu phục vụ lọc, tổng hợp và liên kết telemetry. Vì chúng đi cùng nhiều sản phẩm, cần kiểm kê giá trị tag và nguồn gán, không coi metadata là phần vô hại mặc định. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/).

### 3.4. RUM và Session Replay

RUM có session, view, resource, error và action data. Những vị trí cần kiểm tra gồm URL/referrer, query string, custom context, user/account attributes và tên action do ứng dụng đặt. Không giả định frontend telemetry chỉ chứa số đo hiệu năng. [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

Với Session Replay, rà soát trang hoặc màn hình có dữ liệu hồ sơ, nội dung người dùng và những element được override privacy. Ghi SDK/platform và privacy setting thực tế. Không dùng ảnh một trang đăng nhập để suy ra mọi trang nghiệp vụ đều được bảo vệ giống nhau.

Datadog mô tả Session Replay masking xử lý nội dung ngay trên thiết bị và giá trị bị mask không được gửi ở dạng gốc; đây là cơ chế riêng của replay. Không suy ra cùng nội dung đã được loại khỏi RUM event, browser log hoặc URL chỉ vì phần replay bị che. [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/).

Ví dụ trang `/profile` có thể che phần nội dung hiển thị trong replay nhưng một custom action vẫn được mã ứng dụng đặt tên bằng email. Hai đường dữ liệu cần hai dòng kiểm kê hoặc bằng chứng riêng.

### 3.5. Database Monitoring và truy vấn

Kiểm tra query samples, normalized query, explain plan và metadata schema theo database/integration đang dùng. Datadog obfuscate bind parameters trong dữ liệu DBM, nhưng tên table, column, index hoặc database có chứa thông tin nhạy cảm thì không được obfuscate theo cùng cách. [Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Ví dụ query đã thay literal bằng `?` vẫn có thể chứa tên bảng được tạo theo khách hàng. Chỉ nhìn thấy tham số bị thay thế chưa đủ để đánh dấu toàn bộ nội dung query là không nhạy cảm. Cũng cần phân biệt DBM query với SQL string mà ứng dụng tự ghi vào log: hai đường có thể dùng cơ chế xử lý khác nhau.

### 3.6. Hạ tầng, container, process và profiling

Kiểm tra hostname, labels/tags, đường dẫn, process command/arguments và metadata do integration cho phép thu thập. Live Processes cung cấp dữ liệu process; tên và tham số lệnh cần được xem trong cấu hình scrubbing tương ứng. Không mặc định mọi tên tham số tùy chỉnh đều đã được nhận diện là bí mật. [Live Processes](https://docs.datadoghq.com/infrastructure/process/).

Với profiles, dữ liệu có tên hàm/call stack cùng các chiều như service, version, host hoặc runtime để điều tra hiệu năng. Ghi nhận nguồn profile và tags thật; không coi profiler là cơ chế tự chụp mọi biến hoặc toàn bộ bộ nhớ ứng dụng. [Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

Thông tin kỹ thuật nội bộ có thể cần hạn chế theo ngữ cảnh, dù không chứa danh tính cá nhân. Ví dụ một tên project hoặc hostname mô tả sản phẩm chưa công bố vẫn cần owner đánh giá mục đích chia sẻ.

### 3.7. Synthetics và CI/CD

Synthetic test có cấu hình/biến, dữ liệu request và kết quả tùy loại test; artifacts có thể gồm screenshots, snapshots, errors và resources. Kiểm kê cả đầu vào test lẫn kết quả được giữ, đặc biệt khi dùng tài khoản đăng nhập. [Synthetic Monitoring Data Security](https://docs.datadoghq.com/data_security/synthetics/).

Dùng dữ liệu test không đồng nghĩa artifact chắc chắn không chứa dữ liệu thật. Một tài khoản test có thể truy cập môi trường trộn dữ liệu, hoặc màn hình hiển thị nội dung khác ngoài trường mà test đang thao tác.

Với CI/CD, xem tên branch, pipeline, job/test/suite, Git metadata, error output và job logs theo các tính năng đã bật. JUnit XML có thể chứa tên test, kết quả, duration và error output; uploader còn có thể đưa metadata hoặc nội dung log theo cấu hình. [JUnit XML upload](https://docs.datadoghq.com/tests/setup/junit_xml/).

Ví dụ parameterized test dùng email thật làm tên trường hợp sẽ đưa thông tin đó vào report dù test code không gọi logger. Một exception từ test có thể ghép toàn bộ response thực tế. Tên test và output vì thế cần được rà soát như dữ liệu.

### 3.8. Nội dung do người dùng Datadog tạo và các bản sao

Danh mục cũng cần hỏi về tên dashboard/monitor, notebook, incident note, event message, ảnh đính kèm và dữ liệu export theo quy trình đang dùng. Một kỹ sư có thể vô tình chép payload vào mô tả sự cố sau khi đường thu thập tự động đã được giảm dữ liệu.

Không cần kiểm kê từng pixel của mọi dashboard. Xác định các loại nội dung, ai có thể tạo/chia sẻ và trường hợp nào dễ mang dữ liệu nhạy cảm. Nếu log được gửi sang một hệ thống lưu trữ hoặc kênh thông báo khác, ghi đó là một đích riêng thay vì chỉ đánh dấu “đã ở Datadog”.

## 4. Vẽ đường đi để biết dữ liệu gốc đã xuất hiện ở đâu

Một sơ đồ đơn giản cho luồng minh họa:

```mermaid
flowchart LR
    B["Browser SDK"] --> R["RUM / Replay intake"]
    A["checkout-api"] --> L["Local log / stdout"]
    A --> T["Tracing SDK"]
    L --> F["Agent / forwarder / pipeline"]
    T --> F
    F --> D["Datadog organization/site"]
    R --> D
    C["CI uploader / integration"] --> D
    D --> X["Archive / export / notification nếu được cấu hình"]
```

Đây là sơ đồ mẫu, không phải kiến trúc bắt buộc. Mỗi hệ thống cần thay bằng đường thực tế; một số nguồn đi qua Collector, một số SDK hoặc API gửi trực tiếp và không đi qua cùng Agent.

Với mỗi bước, hỏi:

1. Dữ liệu gốc đã được tạo hoặc ghi ra đĩa/stdout chưa?
2. Có buffer, spool, file log hay artifact ở bước trung gian không?
3. Biến đổi, loại bỏ hoặc che diễn ra trước hay sau khi rời môi trường nguồn?
4. Có bao nhiêu đích nhận và mỗi đích giữ phiên bản nào?
5. Ai xem được dữ liệu ở từng bước, trong khoảng lưu giữ nào?

Điểm quan trọng là vị trí xử lý. Che tại backend sau khi gửi không giống ngăn nội dung gốc rời browser/host. Che ở collector cũng chưa loại dữ liệu khỏi file log nguồn. Danh mục cần mô tả cả nơi trước xử lý, không chỉ giao diện cuối.

Nếu Scanner được dùng, ghi đúng loại triển khai và scope. Tài liệu Sensitive Data Scanner phân biệt xử lý cloud với xử lý trong môi trường của khách hàng; với cloud scanning, dữ liệu đã rời môi trường trước khi redaction xảy ra. Khả năng và action còn phụ thuộc nguồn dữ liệu. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

## 5. Thiết kế một dòng danh mục đủ để ra quyết định

Không nhất thiết tạo một dòng cho mọi numeric field ổn định. Có thể nhóm những trường có cùng mục đích, owner và mức xử lý; các trường có độ nhạy hoặc đường đi khác nhau nên tách riêng.

| Cột | Nội dung cần ghi |
| --- | --- |
| Mã dòng | Định danh để liên kết bằng chứng và công việc tiếp theo |
| Nguồn và môi trường | Service/app/job, env, phiên bản thành phần thu thập liên quan |
| Loại telemetry | Log, span, metric/tag, RUM event, replay, DBM, artifact… |
| Trường/vị trí | Tên attribute, message, URL segment, DOM area hoặc artifact cụ thể |
| Mục đích vận hành | Câu hỏi mà dữ liệu giúp trả lời |
| Dạng dữ liệu và nhóm nhạy cảm | Mô tả dạng/loại, ví dụ giả đã được làm sạch |
| Điều kiện xuất hiện | Mặc định, custom code, opt-in, debug tạm, lỗi hoặc tình huống riêng |
| Đường đi và đích | Thành phần gửi, xử lý trung gian, organization/site, bản sao đã biết |
| Trạng thái xác minh | Có khả năng / cấu hình bật / đã thấy / đã kiểm tra không thu thập |
| Biện pháp hiện tại | Cách xử lý, vị trí, scope và bằng chứng; không chỉ tên công cụ |
| Truy cập/lưu giữ | Owner chính sách và các giá trị đã xác minh |
| Hành động/owner | Giữ, bỏ, chuẩn hóa, xác minh thêm hoặc công việc giảm rủi ro |
| Ngày/bằng chứng | Thời điểm kiểm tra và tham chiếu không chứa bí mật |

### Ví dụ một dòng dạng chi tiết

```text
Mã: INV-LOG-02
Nguồn: checkout-api / prod
Telemetry: structured application log
Vị trí: http.url trong event request_received
Mục đích: nhận diện endpoint lỗi
Khả năng nhạy cảm: query string có thể chứa email hoặc mã phiên
Điều kiện: chỉ xuất hiện khi request logging của ứng dụng bật
Đường đi: stdout → collector của service → backend đích đã xác nhận
Trạng thái: có khả năng; chưa kiểm tra output sau xử lý
Biện pháp hiện tại: chưa xác nhận phạm vi URL sanitization
Đề xuất: dùng route cho câu hỏi endpoint; kiểm tra nhu cầu giữ query values
Owner: nhóm checkout; phối hợp owner collector
Bằng chứng: tham chiếu cấu hình/phiên bản và mẫu giả dùng để xác minh
```

Dòng này không nói email đã bị gửi. Nó chỉ ghi một vị trí có khả năng chứa dữ liệu cùng khoảng trống cần xác minh. Nếu kiểm tra sau đó thấy giá trị đã được loại trước egress, cập nhật trạng thái và bằng chứng; không giữ nhãn rủi ro theo phỏng đoán ban đầu.

### Một dòng không nên trông như thế nào

```text
Dữ liệu: logs
Nhạy cảm: có
Bảo vệ: đã bật scanner
Owner: DevOps
```

Mô tả đó thiếu field, mục đích, vị trí xử lý và bằng chứng. Nó cũng không giúp biết rule có bao phủ URL, message lẫn attributes hay chỉ một phần.

## 6. Phân biệt trạng thái có thể thu thập với đã xác nhận

Một danh mục đáng tin cậy không đánh dấu mọi trường là “đang thu thập” chỉ vì tài liệu sản phẩm hỗ trợ nó. Ngược lại, không thấy trong vài mẫu không đủ để nói trường chưa bao giờ được gửi.

| Trạng thái đề xuất | Ý nghĩa | Bằng chứng phù hợp |
| --- | --- | --- |
| Có khả năng | Nguồn hoặc tính năng có thể tạo nội dung đó | Thiết kế, đường code hoặc tài liệu đúng thành phần |
| Được cấu hình | Cấu hình liên quan đang bật trong scope cụ thể | Phiên bản và cấu hình hiệu lực đã xác nhận |
| Đã quan sát | Trường/nội dung đã thấy ở một điểm xác định | Mẫu đã làm sạch, field path, thời gian và vị trí |
| Đã xử lý trong scope đã kiểm tra | Giá trị gốc được thay/loại tại điểm đã xác minh | So sánh input/output với mẫu giả và cấu hình cụ thể |
| Không thu thập trong scope đã kiểm tra | Đường đi đã được kiểm tra cho tình huống được mô tả | Cấu hình cùng phép thử phù hợp; không chỉ query rỗng |
| Chưa xác nhận | Thiếu dữ liệu để kết luận | Câu hỏi còn mở, owner và bước kiểm tra tiếp |

Các trạng thái là gợi ý quản lý nội bộ, không phải các giá trị đặc biệt được Datadog tự gán cho bảng của bạn.

### 6.1. Ghi điểm quan sát và phạm vi phiên bản

“Đã che email” cần cụ thể hơn:

```text
Đã xác minh ở môi trường thực hành, collector cấu hình phiên bản X,
log event Y: giá trị giả trong field Z bị thay trước khi gửi.
Chưa xác minh đường gửi trực tiếp từ job CI và browser error context.
```

Cấu hình của service A không áp dụng tự động cho service B. Một rule trên file log không chắc xử lý stdout hoặc một API uploader khác. Một SDK upgrade có thể thay đổi field hoặc cách instrument, nên bằng chứng cần gắn ngày và phiên bản liên quan.

### 6.2. Dùng hai loại bằng chứng bổ sung nhau

- **Bằng chứng cấu hình/thiết kế:** giúp biết loại dữ liệu và đường đi được dự kiến.
- **Bằng chứng quan sát:** giúp biết dữ liệu thật sự có mặt sau các bước xử lý trong tình huống đã kiểm tra.

Chỉ xem output có thể bỏ sót đường ít khi chạy, như error path hoặc debug. Chỉ đọc cấu hình có thể bỏ sót override, nguồn gửi khác hoặc field không khớp rule. Kết hợp hai loại để ghi trạng thái và giới hạn.

Nếu đang kiểm kê một hệ thống thật, chỉ xem những nguồn và cấu hình được phép truy cập. Danh mục ghi điểm cần phối hợp với owner; nó không phải lý do mở rộng quyền hoặc xuất hàng loạt dữ liệu ngoài nhiệm vụ.

## 7. Xác minh bằng dữ liệu giả và các tình huống đại diện

Dùng dữ liệu giả có nhận diện rõ, không dùng bí mật thật để “thử scanner”. Một email mẫu dưới domain test, một chuỗi marker không cấp quyền hoặc một mã đơn hàng thực hành có thể giúp kiểm tra luồng mà không tạo thêm dữ liệu thật trong công cụ.

Ví dụ marker:

```text
email giả: inventory-demo@example.test
marker request: OBS-INVENTORY-DEMO-42
nội dung trang giả: Hồ sơ kiểm thử danh mục telemetry
```

Marker chỉ kiểm tra việc truyền và biến đổi dữ liệu theo điều kiện đã chọn. Nó không tự chứng minh một rule nhận diện mọi định dạng email hoặc secret. Nếu cần đánh giá detector cụ thể, dùng bộ mẫu kiểm thử phù hợp với rule và theo quy trình của nhóm.

### 7.1. Chọn tình huống dễ phát sinh dữ liệu ngoài dự kiến

| Tình huống | Vị trí cần xem |
| --- | --- |
| Request thành công | Log thường, span tags và custom context |
| Validation lỗi | Error message có ghép đầu vào hay không |
| Dependency trả lỗi | Client log/exception có đưa response hoặc header vào không |
| Login/logout hoặc hết phiên | URL, cookie/header handling và event context |
| Trang hồ sơ hoặc biểu mẫu | RUM fields, action names và Replay privacy trên màn hình đó |
| Test thất bại trong CI | Report, assertion message, job log và artifact |
| Debug tạm được bật trong phạm vi thử | Các field mới so với mức logging thông thường |

Không cần kiểm tra mọi tổ hợp ngay lần đầu. Chọn các tình huống theo nguồn đã kiểm kê và khả năng tạo dữ liệu nhạy cảm. Ghi rõ phần chưa bao phủ để người khác không đọc vài mẫu thành một cam kết toàn hệ thống.

### 7.2. Quan sát ở nhiều điểm khi cần

Một phép xác minh mẫu có thể gồm:

1. Xác định field, đường đi và mục đích cần kiểm tra.
2. Gửi thao tác thực hành với marker ở môi trường phù hợp.
3. Xem nguồn sinh và output sau xử lý trong phạm vi được phép.
4. Kiểm tra telemetry đã nhận cùng những bản sao được cấu hình liên quan.
5. Ghi field path, điểm còn marker, điểm bị thay/loại và giới hạn phép thử.
6. Cập nhật trạng thái danh mục, owner và bước tiếp theo.

Nếu marker không hiện trong Datadog, kiểm tra dữ liệu đã được tạo và nhận hay chưa. Sampling, filter, quyền, sai khoảng thời gian hoặc sai source cũng có thể làm query rỗng. Chỉ kết luận một biện pháp đã loại dữ liệu khi có bằng chứng thích hợp về đường đó.

Tương tự, thấy marker bị che trong một panel không chứng minh nó không còn trong một attribute khác, một log độc lập hoặc artifact. Cần kiểm tra những vị trí đã được xác định trong danh mục, không dựa vào sự giống nhau về nội dung hiển thị.

## 8. Chọn dữ liệu thay thế vẫn giữ giá trị điều tra

Mục tiêu không phải xóa mọi context. Cần giữ thông tin đủ để nối request, xác định service/version và hiểu kết quả, đồng thời tránh gửi nội dung không cần thiết.

Một log minh họa có thiết kế quá rộng:

```json
{
  "event": "checkout_failed",
  "customer_email": "inventory-demo@example.test",
  "request_url": "/checkout?email=inventory-demo@example.test",
  "request_body": {
    "customer_note": "Nội dung hồ sơ kiểm thử danh mục telemetry"
  },
  "message": "Checkout failed for inventory-demo@example.test"
}
```

Cùng câu hỏi “endpoint nào lỗi và nhánh xử lý nào liên quan?” có thể được phục vụ bằng một thiết kế hẹp hơn:

```json
{
  "event": "checkout_failed",
  "operation": "create_order",
  "http_route": "/checkout",
  "request_id": "request-demo-42",
  "error_code": "INVENTORY_DEADLINE",
  "item_count": 3,
  "attempt_count": 2,
  "message": "Checkout operation failed"
}
```

Hai JSON là ví dụ thiết kế dữ liệu, không phải cấu hình hoặc schema bắt buộc của Datadog. Bản thứ hai vẫn cần đánh giá ID và những thông tin có thể liên kết theo ngữ cảnh. Nó minh họa việc thay nội dung cá nhân bằng operation, route, mã lỗi và dữ liệu số cần thiết.

| Dữ liệu đang đề xuất giữ | Câu hỏi cần chứng minh nhu cầu | Phương án có thể cân nhắc |
| --- | --- | --- |
| Email trong metric tag | Có cần gom latency theo từng email không? | Service, region, nhóm vận hành có số giá trị hữu hạn |
| URL đầy đủ có query | Cần giá trị query hay chỉ endpoint? | Route và tên parameter cần biết, không giữ value ngoài mục tiêu |
| Toàn bộ body trong error log | Field nào giải thích lỗi? | Error code, schema/version, số lượng hoặc kết quả validation |
| Tên khách hàng trong test name | Cần tên thật để nhận diện case không? | Tên hành vi và mã dataset test |
| Screenshot màn hình hồ sơ | Phần nào cần cho việc kiểm tra? | Dữ liệu test, phạm vi screenshot hoặc privacy phù hợp |
| Command argument chứa secret | Cần secret hay chỉ chế độ/đích xử lý? | Tham chiếu cấu hình và trạng thái kết nối |

Danh mục nên giữ lý do của quyết định. “Bỏ email vì không cần cho latency theo endpoint” có ích hơn “bỏ vì nhạy cảm” khi người phát triển sau đó muốn thêm lại context.

## 9. Tổng hợp một danh mục mẫu cho luồng checkout

Bảng rút gọn dưới đây cho thấy cách tách các vị trí dù cùng liên quan một dữ liệu. Trạng thái đều là ví dụ thiết kế, không xác nhận cấu hình hiện tại của bất kỳ tài khoản nào.

| Mã | Nguồn/vị trí | Dữ liệu có thể nhạy cảm | Mục đích | Trạng thái mẫu | Công việc tiếp theo |
| --- | --- | --- | --- | --- | --- |
| INV-01 | Browser, view URL query | Email hoặc mã phiên trong URL | Xác định trang gặp lỗi | Có khả năng | Kiểm tra URL sanitization ở RUM event |
| INV-02 | Browser, action name tùy chỉnh | Nội dung người dùng được ghép vào tên | Nhận diện thao tác | Chưa xác nhận | Xác minh cách đặt tên action |
| INV-03 | Replay, khu vực hồ sơ | Nội dung hiển thị trên màn hình | Hiểu diễn biến giao diện | Cấu hình privacy đã ghi nhận, chưa thử màn hình | Thử với dữ liệu giả và override thực tế |
| INV-04 | API, request log | Body/header do ứng dụng ghi | Điều tra lỗi cụ thể | Có khả năng theo logging design | Chọn các field tối thiểu và kiểm tra output |
| INV-05 | API, span custom attributes | User/account hoặc nội dung request | Nối và phân nhóm request | Chưa xác nhận | Rà attribute và cơ chế xử lý của SDK |
| INV-06 | Custom metric tags | Email hoặc ID riêng lẻ | Gom hiệu năng | Đề xuất thiết kế chưa áp dụng | Thay bằng chiều dữ liệu đáp ứng mục tiêu |
| INV-07 | DBM, schema/query metadata | Tên bảng theo khách hàng | Hiểu truy vấn chậm | Chưa xác nhận tên schema | Phối hợp owner database |
| INV-08 | CI, test output | Assertion ghép dữ liệu fixture | Điều tra test lỗi | Đã quan sát với dữ liệu giả | Xác nhận fixture không dùng dữ liệu thật |

Trong danh mục thực tế, mỗi dòng cần owner, đích, thông tin lưu giữ/truy cập và tham chiếu bằng chứng theo mẫu đầy đủ. Không coi bảng rút gọn là đủ để quyết định cho toàn bộ production.

Ví dụ INV-01, INV-03 và INV-04 có thể cùng bắt nguồn từ một thao tác người dùng nhưng qua ba đường khác nhau. Biện pháp cho replay chưa tự giải quyết URL event và request log. Điều này là lý do kiểm kê theo trường/đường đi thay vì chỉ đánh dấu theo ứng dụng.

## 10. Ưu tiên phần cần xử lý hoặc xác minh tiếp

Sau khi lập danh mục, tách vấn đề đã quan sát khỏi rủi ro tiềm năng. Ưu tiên dựa trên loại dữ liệu, phạm vi, khả năng truy cập, số bản sao và mức chắc chắn.

| Tình trạng | Hướng ưu tiên |
| --- | --- |
| Đã thấy secret có quyền sử dụng trong telemetry | Dừng việc nhân bản giá trị; xử lý theo quy trình bí mật/sự cố của tổ chức và sửa nguồn |
| Đã thấy nội dung không cần thiết trên đường rộng phạm vi | Xác định owner, điểm giảm dữ liệu sớm và bản sao liên quan |
| Tính năng mới có khả năng thu payload nhưng chưa triển khai | Xác minh và quyết định scope trước khi bật rộng |
| Trường liên kết có nhu cầu rõ nhưng chính sách chưa rõ | Ghi nhu cầu, khả năng nối dữ liệu, quyền và thời hạn cần thiết |
| Rủi ro mới ở tài liệu sản phẩm, chưa biết tính năng có bật | Kiểm tra cấu hình trước khi kết luận đã có dữ liệu |

Nếu phát hiện dữ liệu thật ngoài mục tiêu trong lúc kiểm kê, ghi loại dữ liệu, nguồn, field và tham chiếu kiểm soát phù hợp; không chép giá trị đó sang mọi ticket, ảnh hoặc chat để chứng minh. Một quyết định xử lý cần xét bản sao và credential liên quan, không chỉ che field cho các record mới rồi coi phần cũ đã biến mất.

Danh mục cũng giúp cân bằng giá trị và chi phí. Một tag theo từng người dùng có thể làm tăng tổ hợp metric, còn payload/log dài tạo thêm khối lượng lưu và phạm vi cần bảo vệ. Ghi mục đích vận hành cụ thể giúp chọn bỏ phần không có giá trị, thay vì chỉ giảm sampling ngẫu nhiên rồi vẫn gửi nguyên nội dung nhạy cảm trong các mẫu được giữ.

## 11. Duy trì danh mục khi hệ thống thay đổi

Danh mục cần được cập nhật cùng các thay đổi làm phát sinh dữ liệu mới:

- Thêm SDK, integration, exporter hoặc đường gửi API.
- Bật request/response capture, debug logging, browser headers hoặc custom context.
- Thêm trang, field nghiệp vụ, test hoặc artifact có nội dung mới.
- Đổi phiên bản SDK/Agent hoặc pipeline xử lý làm thay đổi schema.
- Thêm tags, nguồn tạo metrics hoặc đích archive/export/notification.
- Thay đổi quyền, thời hạn giữ hoặc phạm vi người dùng có thể truy cập.

Không cần kiểm kê lại mọi hệ thống cho mỗi thay đổi nhỏ. Xác định dòng nào và đường nào bị tác động, cập nhật trạng thái, ngày và bằng chứng tương ứng. Nếu chưa có bằng chứng mới sau thay đổi, đánh dấu cần xác minh thay vì giữ một xác nhận cũ như vẫn còn đúng.

Phân công rõ ba vai trò: owner nguồn biết dữ liệu được sinh từ đâu; owner nền tảng biết nó được xử lý và gửi thế nào; owner yêu cầu dữ liệu xác nhận mục đích và phạm vi cần giữ. Một nhãn chung “team observability chịu trách nhiệm” thường không đủ để sửa code log hoặc thay fixture test.

## 12. Bài thực hành và tiêu chí hoàn tất

Chọn một luồng nhỏ trong môi trường học hoặc thiết kế minh họa. Bắt đầu từ thao tác browser, theo request tới service và database, rồi xem đường CI/Synthetic nếu chúng thuộc scope đã chọn.

1. Liệt kê các nguồn telemetry và các đường gửi thực tế hoặc dự kiến.
2. Chọn ít nhất một vị trí dữ liệu nhạy cảm tiềm năng ở mỗi nguồn có liên quan.
3. Điền mục đích, nhóm dữ liệu, điều kiện xuất hiện, owner và đích.
4. Phân biệt “có khả năng”, “cấu hình bật” và “đã quan sát”.
5. Dùng mẫu giả cho những tình huống đại diện để kiểm tra trong môi trường phù hợp.
6. Ghi điểm biến đổi trước/sau egress và những đường chưa kiểm tra.
7. Đề xuất bỏ hoặc thay một field không cần thiết mà vẫn giữ khả năng điều tra.
8. Chọn công việc tiếp theo theo bằng chứng và mức ưu tiên.

Bài thực hành đạt yêu cầu khi người khác có thể đọc một dòng danh mục và biết dữ liệu đó từ đâu, phục vụ điều gì, có khả năng nhạy cảm ở chỗ nào, đã được xác minh đến mức nào và ai cần làm bước tiếp theo. Không cần tuyên bố toàn hệ thống không có dữ liệu nhạy cảm từ một tập mẫu nhỏ.

Một danh mục tốt biến câu nói chung “chúng tôi đã bật bảo vệ dữ liệu” thành những quyết định cụ thể theo nguồn, trường và đường đi. Nó giữ đủ ngữ cảnh để vận hành bằng metrics, logs và traces, đồng thời làm rõ dữ liệu nào thực sự cần thiết và dữ liệu nào nên được loại khỏi luồng quan sát.
