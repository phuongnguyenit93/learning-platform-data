# Độ ổn định của quy ước và quản lý thay đổi tên thuộc tính

Trong một hệ thống Java/Spring Boot có nhiều dịch vụ, traces, metrics và logs thường được tạo bởi nhiều thư viện, phiên bản instrumentation và nhóm phát triển khác nhau. Nếu mỗi nơi tự đặt tên thuộc tính, cùng một khái niệm có thể xuất hiện dưới nhiều tên hoặc cùng một tên lại mang ý nghĩa khác nhau. Semantic Conventions của OpenTelemetry cung cấp quy ước chung về tên, kiểu dữ liệu và ý nghĩa của thuộc tính để các thành phần có thể trao đổi telemetry nhất quán.

Các quy ước này được phát triển theo thời gian. Một thuộc tính có thể bắt đầu ở trạng thái thử nghiệm, được chuẩn hóa, rồi được thay thế hoặc đánh dấu deprecated khi mô hình dữ liệu thay đổi. Vì vậy, dùng Semantic Conventions không chỉ là chọn đúng tên thuộc tính tại thời điểm viết code. Nhóm phát triển còn phải quản lý vòng đời quy ước, nhận diện thay đổi tương thích, phối hợp nâng cấp các dịch vụ và giữ cho dashboard, alert, truy vấn và pipeline xử lý vẫn đọc được dữ liệu cũ lẫn dữ liệu mới.

## Vì sao cần quản lý độ ổn định của quy ước?

Giả sử một dịch vụ ghi HTTP method vào thuộc tính http.method, trong khi một thư viện khác ghi vào http.request.method. Nếu dashboard chỉ truy vấn một trong hai tên, dữ liệu có thể bị chia thành hai nhóm hoặc một phần request không xuất hiện. Tình huống tương tự xảy ra khi đổi tên thuộc tính trạng thái HTTP, thay đổi kiểu giá trị, hoặc chuyển một thuộc tính từ span sang resource.

Tên thuộc tính là một phần của hợp đồng dữ liệu giữa:

- **Producer:** ứng dụng, SDK, Java Agent và thư viện instrumentation tạo telemetry.
- **Collector:** tiếp nhận, lọc, biến đổi, định tuyến hoặc chuyển tiếp telemetry.
- **Backend:** lưu trữ, lập chỉ mục và cung cấp khả năng truy vấn.
- **Consumer:** dashboard, alert, truy vấn, báo cáo, phân tích và công cụ tự động đọc telemetry.

Thay đổi tên ở producer có thể làm hỏng truy vấn ở consumer dù ứng dụng vẫn chạy bình thường và exporter vẫn gửi thành công. Do đó, thay đổi Semantic Conventions cần được xem như một thay đổi schema dữ liệu, có kế hoạch và kiểm thử ở toàn bộ đường đi.

## Semantic Conventions và mức độ ổn định

Semantic Conventions chuẩn hóa ý nghĩa và cách biểu diễn dữ liệu quan sát. Quy ước có thể áp dụng cho:

- Resource attributes, mô tả service, process, host, container, cloud hoặc môi trường triển khai.
- Span attributes và span events, mô tả request, truy vấn database, RPC, messaging hoặc thao tác nghiệp vụ.
- Metric names, units, types và attributes, mô tả các số liệu có thể tổng hợp.
- Log attributes, mô tả sự kiện và liên kết log với trace hoặc span.

Trong registry và tài liệu Semantic Conventions, các quy ước có thể mang những mức ổn định như **Development**, **Experimental** và **Stable**. Mức độ này cho biết quy ước đã trưởng thành đến đâu và mức rủi ro khi phụ thuộc vào nó:

| Mức độ | Ý nghĩa thực tế | Cách sử dụng |
|---|---|---|
| Development | Quy ước đang được thiết kế hoặc hoàn thiện; tên và ý nghĩa có thể còn thay đổi | Theo dõi để đóng góp hoặc thử nghiệm có kiểm soát; tránh coi là hợp đồng production |
| Experimental | Quy ước đã đủ rõ để thử nghiệm nhưng vẫn có thể thay đổi theo quá trình phát triển | Có thể dùng trong thử nghiệm hoặc phạm vi đã chấp nhận rủi ro; pin version và theo dõi migration |
| Stable | Quy ước đã được chuẩn hóa cho sử dụng rộng rãi và có kỳ vọng tương thích cao hơn | Ưu tiên cho telemetry production và hợp đồng dữ liệu dài hạn |

Deprecated là trạng thái vòng đời riêng của một quy ước hoặc thuộc tính, không phải một mức ổn định ngang hàng với Development, Experimental và Stable. Khi một thuộc tính bị deprecated, tài liệu cần chỉ rõ thuộc tính thay thế, lý do và hướng dẫn chuyển đổi nếu có. Deprecated không đồng nghĩa thuộc tính lập tức biến mất khỏi mọi phiên bản thư viện hoặc backend; nó báo hiệu người dùng nên lập kế hoạch ngừng phụ thuộc vào thuộc tính đó.

Stable cũng không có nghĩa tên thuộc tính sẽ không bao giờ thay đổi trong mọi hoàn cảnh. Một quy ước có thể được thay thế theo chính sách deprecation và migration đã công bố. Khi nâng phiên bản OpenTelemetry hoặc instrumentation, hãy đọc release notes, registry và hướng dẫn migration của đúng phiên bản thay vì suy ra chỉ từ chữ Stable.

## Quy ước đặt tên và ý nghĩa thuộc tính

Tên thuộc tính phải mô tả rõ khái niệm, có thể phân biệt ngữ cảnh và nhất quán giữa các tín hiệu. Semantic Conventions thường dùng tên có namespace và các thành phần phân cấp phân cách bằng dấu chấm, ví dụ service.name, http.request.method hoặc db.system.name.

Một số nguyên tắc khi sử dụng thuộc tính:

- Ưu tiên thuộc tính chuẩn đã có trong Semantic Conventions khi ý nghĩa trùng khớp.
- Không tự tạo tên thay thế cho một khái niệm đã có quy ước ổn định.
- Dùng namespace riêng cho thuộc tính nghiệp vụ tùy chỉnh để giảm nguy cơ trùng tên với quy ước hiện tại hoặc tương lai.
- Giữ kiểu dữ liệu và miền giá trị nhất quán; không lúc ghi số, lúc ghi chuỗi cho cùng một thuộc tính.
- Phân biệt Resource attributes với span, log hoặc metric attributes theo phạm vi tồn tại của thông tin.
- Không đưa dữ liệu có cardinality cao hoặc dữ liệu nhạy cảm vào metric attributes chỉ vì có thể truy vấn thuận tiện.

Ví dụ, service.name mô tả tên service phát telemetry và thường ổn định trong suốt vòng đời tiến trình. http.request.method mô tả method của một request cụ thể, nên thuộc về span hoặc metric tương ứng. app.order.fulfillment.mode có thể là thuộc tính tùy chỉnh của một thao tác đơn hàng nếu không có Semantic Convention chuẩn tương đương.

Không nên đặt một giá trị biến thiên theo từng request như order ID vào Resource. Resource được gắn với nguồn phát telemetry và thường dùng chung cho nhiều spans hoặc metrics. Đưa giá trị biến thiên cao vào Resource có thể làm tăng số lượng resource identity và gây khó khăn cho việc nhóm dữ liệu. Thuộc tính định danh của một giao dịch nên gắn với span hoặc log phù hợp, đồng thời tuân thủ chính sách bảo vệ dữ liệu.

## Phân biệt đổi tên, đổi ý nghĩa và đổi vị trí thuộc tính

Không phải mọi thay đổi thuộc tính đều giống nhau. Trước khi chuyển đổi, cần phân loại chính xác:

| Loại thay đổi | Ví dụ | Rủi ro |
|---|---|---|
| Đổi tên, giữ nguyên ý nghĩa và kiểu | http.method sang http.request.method | Truy vấn cũ không còn tìm thấy dữ liệu mới |
| Đổi kiểu dữ liệu | Mã trạng thái từ chuỗi sang số nguyên | Bộ lọc, phép so sánh và tổng hợp có thể sai hoặc lỗi |
| Đổi miền giá trị | Chuẩn hóa giá trị method hoặc protocol | Dashboard phân nhóm khác trước dù tên thuộc tính giữ nguyên |
| Đổi ngữ nghĩa | Một thuộc tính cũ mô tả peer nhưng thuộc tính mới mô tả server đích | Không thể thay tên máy móc; cần xác định lại ý nghĩa |
| Đổi phạm vi | Thuộc tính trước đây nằm trên span được chuyển thành Resource attribute | Cách nhóm, lưu trữ và truy vấn thay đổi |
| Tách hoặc hợp nhất thuộc tính | Một thuộc tính chung được thay bằng nhiều thuộc tính chuyên biệt | Cần quy tắc ánh xạ và kiểm tra trường hợp thiếu dữ liệu |

Ví dụ thường gặp trong HTTP Semantic Conventions là việc chuyển từ http.method sang http.request.method, hoặc từ http.status_code sang http.response.status_code. Đây là ví dụ về hướng đổi tên trong các phiên bản quy ước; dự án phải xác minh trạng thái và hướng dẫn migration của phiên bản instrumentation đang sử dụng. Không nên chỉ tìm và thay chuỗi trong code nếu ý nghĩa, kiểu dữ liệu hoặc phạm vi của thuộc tính đã thay đổi.

## Schema URL cho biết telemetry dùng schema nào

OpenTelemetry dùng schema URL để chỉ ra phiên bản schema mô tả cấu trúc và ngữ nghĩa của telemetry. Schema URL có thể gắn với Resource hoặc Instrumentation Scope. Khi đọc dữ liệu, backend hoặc thành phần xử lý có thể dùng thông tin này để hiểu dữ liệu được tạo theo phiên bản Semantic Conventions nào.

Một schema URL thường có dạng:

~~~text
https://opentelemetry.io/schemas/<schema-version>
~~~

Phần schema-version là version schema cụ thể mà producer sử dụng. Đây chỉ là mẫu; cần dùng schema URL được phát hành cùng bộ quy ước hoặc SDK tương ứng. Không nên tự đặt một URL phiên bản tùy ý chỉ để thể hiện rằng ứng dụng đã nâng cấp.

Schema URL là metadata mô tả schema. Chỉ thay URL không làm đổi tên thuộc tính, chuyển đổi giá trị hay sửa dữ liệu đã lưu. Nếu ứng dụng bắt đầu xuất http.request.method nhưng vẫn gắn schema URL cũ, metadata có thể mô tả sai cấu trúc thực tế. Ngược lại, đổi schema URL sang phiên bản mới trong khi dữ liệu vẫn còn tên cũ cũng không tự động chuyển dữ liệu.

Vì vậy, khi thay đổi quy ước, cần đồng bộ ba việc:

1. Producer thực sự tạo thuộc tính theo tên, kiểu và ý nghĩa mới.
2. Schema URL phản ánh đúng schema mà dữ liệu được tạo theo.
3. Consumer và pipeline xử lý hiểu được schema mới hoặc có bước chuyển đổi tương ứng.

Nếu dữ liệu có nhiều nguồn phát dùng các schema khác nhau, cần giữ metadata của từng nguồn và xử lý tương thích rõ ràng. Không nên gộp các resource hoặc scope có schema URL khác nhau rồi gán một URL mới cho toàn bộ dữ liệu mà không chuyển đổi đầy đủ.

## Quy trình thay đổi tên thuộc tính

Một thay đổi tên có thể đi qua nhiều phiên bản ứng dụng. Quy trình dưới đây giúp các nhóm triển khai độc lập mà vẫn duy trì khả năng truy vấn:

~~~mermaid
flowchart TD
    A["Phát hiện quy ước mới hoặc thuộc tính deprecated"] --> B["Đọc migration và xác định ngữ nghĩa"]
    B --> C["Lập bản đồ tên cũ / tên mới / kiểu / phạm vi"]
    C --> D["Kiểm tra producer, Collector, backend và consumer"]
    D --> E["Chọn chiến lược chuyển đổi"]
    E --> F["Triển khai canary và kiểm thử dữ liệu"]
    F --> G["Mở rộng cập nhật dashboard, alert và truy vấn"]
    G --> H["Ngừng phát thuộc tính cũ sau thời gian tương thích"]
    H --> I["Xóa mapping tạm và cập nhật tài liệu"]
~~~

**Bước 1 – Xác định lý do và nguồn thay đổi.** Ghi nhận thuộc tính cũ có bị deprecated hay không, version nào giới thiệu thuộc tính mới, quy ước mới có giữ nguyên ngữ nghĩa không và có schema migration chính thức không.

**Bước 2 – Lập bản đồ migration.** Với mỗi thuộc tính, ghi tên cũ, tên mới, tín hiệu, phạm vi (resource/span/event/log/metric), kiểu dữ liệu, miền giá trị, trạng thái và consumer đang sử dụng. Nếu thay đổi ý nghĩa, mô tả quy tắc chuyển đổi thay vì chỉ ghi cặp tên.

**Bước 3 – Kiểm tra toàn bộ consumer.** Tìm các dashboard, alert, truy vấn, recording rule, báo cáo, pipeline ETL và kiểm thử đang phụ thuộc vào tên cũ. Cập nhật kế hoạch theo thời gian lưu giữ dữ liệu của backend vì dữ liệu lịch sử có thể tiếp tục chứa tên cũ trong nhiều tuần hoặc nhiều tháng.

**Bước 4 – Chọn cách chuyển đổi.** Có thể nâng producer và consumer cùng lúc nếu tất cả thành phần được triển khai đồng bộ. Với hệ thống nhiều dịch vụ, có thể hỗ trợ tạm thời cả hai tên, hoặc chuẩn hóa dữ liệu ở Collector/backend để consumer đọc một schema thống nhất. Chỉ dùng dual-write khi cần tương thích ngược và đã đánh giá chi phí, cardinality cùng nguy cơ dữ liệu trùng.

**Bước 5 – Kiểm thử và triển khai theo đợt.** Thử trên một dịch vụ đại diện, kiểm tra dữ liệu thực nhận, schema URL, dashboard và alert. Mở rộng theo nhóm dịch vụ khi kết quả ổn định.

**Bước 6 – Ngừng tên cũ.** Khi producer và consumer đã chuyển đổi, dừng phát thuộc tính cũ, gỡ mapping tạm và theo dõi lỗi truy vấn hoặc cảnh báo thiếu dữ liệu. Giữ hướng dẫn xử lý dữ liệu lịch sử nếu backend vẫn còn bản ghi theo schema cũ.

## Chiến lược tương thích khi tên thuộc tính thay đổi

Có ba cách triển khai thường gặp. Mỗi cách có thời gian và chi phí khác nhau:

| Chiến lược | Cách làm | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|---|
| Cập nhật đồng bộ | Nâng producer và consumer trong cùng một đợt | Hệ thống nhỏ, triển khai đồng bộ, có cửa sổ bảo trì | Không để producer mới chạy cùng consumer cũ |
| Dual-write có thời hạn | Producer tạm phát cả tên cũ và tên mới | Nhiều consumer chưa thể nâng cùng lúc | Hai thuộc tính phải có cùng ý nghĩa; cần ngày kết thúc và theo dõi việc ngừng tên cũ |
| Chuyển đổi ở Collector hoặc backend | Nhận dữ liệu cũ/mới rồi ánh xạ về một dạng mà consumer mong đợi | Nhiều producer, khó nâng đồng thời hoặc cần chuyển tiếp | Mapping phải theo tín hiệu và phạm vi; tránh sửa sai dữ liệu và cập nhật schema metadata không chính xác |

Dual-write có thể hữu ích khi consumer cũ vẫn cần thuộc tính cũ, nhưng không nên kéo dài vô thời hạn. Nếu hai tên không hoàn toàn tương đương, phát cả hai có thể làm người dùng hiểu nhầm hoặc khiến cùng một ý nghĩa bị tính hai lần. Với metric, hai attribute keys có thể tạo thêm series và tăng cardinality. Với logs và spans, việc lặp giá trị làm tăng dung lượng và có thể gây nhầm lẫn trong truy vấn.

Nếu dùng Collector transform processor để đổi tên, phải xác định rõ dữ liệu nằm trong resource attributes, span attributes, span event, metric datapoint hay log attributes. Một phép đổi tên trên span không tự áp dụng cho resource hoặc metric. Cần kiểm thử từng pipeline và bảo đảm phép biến đổi không làm thay đổi ngữ nghĩa. Chỉ gắn schema URL mới khi dữ liệu thực sự đã tuân theo schema đó; processor biến đổi một vài trường không đồng nghĩa đã chuyển toàn bộ schema.

## Ví dụ migration thuộc tính HTTP

Giả sử ứng dụng hoặc thư viện cũ phát:

~~~text
http.method = "GET"
http.status_code = 200
~~~

Phiên bản instrumentation mới sử dụng các tên thuộc tính HTTP mới:

~~~text
http.request.method = "GET"
http.response.status_code = 200
~~~

Một bảng mapping có thể được lập như sau:

| Thuộc tính cũ | Thuộc tính mới | Kiểu dữ liệu cần giữ | Consumer cần cập nhật |
|---|---|---|---|
| http.method | http.request.method | Chuỗi method HTTP | Truy vấn span, dashboard theo method, alert theo route |
| http.status_code | http.response.status_code | Số nguyên status code | Tỷ lệ lỗi, dashboard status và truy vấn phân tích |

Trong giai đoạn chuyển đổi, truy vấn có thể đọc cả hai tên nếu backend hỗ trợ biểu thức fallback:

~~~text
method = http.request.method ?? http.method
status = http.response.status_code ?? http.status_code
~~~

Đây là biểu thức minh họa logic fallback, không phải cú pháp truy vấn dùng chung cho mọi backend. Cần chuyển thành cú pháp của ngôn ngữ truy vấn đang dùng và xử lý đúng kiểu dữ liệu. Nếu backend lưu dữ liệu cũ và mới trong các khoảng thời gian khác nhau, dashboard nên đọc được cả hai trong toàn bộ cửa sổ retention.

Trong code Java, khi tự tạo thuộc tính nghiệp vụ, nên ưu tiên Semantic Conventions có sẵn cho phần HTTP và chỉ thêm thuộc tính riêng khi mô tả một khái niệm không có quy ước chuẩn. Ví dụ:

~~~java
span.setAttribute("app.order.fulfillment.mode", "express");
~~~

Không tạo thêm app.http.method để thay thế http.request.method, vì điều đó khiến cùng một khái niệm có hai hợp đồng tên khác nhau. Với thuộc tính chuẩn, nên dùng API hoặc hằng số do phiên bản instrumentation cung cấp khi có sẵn, và kiểm tra tên thực tế trong dữ liệu xuất ra.

## Tác động đến metrics và cardinality

Đổi tên metric attribute có thể tạo ra một tập time series mới. Trong một khoảng thời gian, backend có thể đồng thời lưu series dùng tên cũ và series dùng tên mới. Nếu dashboard cộng hai nhóm mà không phân biệt, số liệu có thể bị đếm trùng. Nếu đổi cả tên metric hoặc unit, cần kiểm tra lại phép tổng hợp, percentile, histogram bucket và cảnh báo dựa trên metric đó.

Các thuộc tính dùng làm metric dimensions cần có miền giá trị giới hạn và ổn định. Không dùng trace ID, user ID, order ID, URL đầy đủ hoặc exception message làm metric labels. Khi migration, tránh tạo thêm một dimension mới có cardinality cao chỉ để duy trì tương thích. Với metric, cần kiểm tra số series trước và sau nâng cấp, cũng như chính sách retention và chi phí ingest.

## Kiểm thử migration trước khi phát hành

Một thay đổi schema cần kiểm thử ở nhiều lớp:

- **Unit/instrumentation test:** xác nhận thuộc tính được tạo đúng tên, kiểu, giá trị và phạm vi.
- **Exporter/Collector test:** xác nhận dữ liệu không bị loại bỏ, đổi sai hoặc biến đổi nhiều lần trong pipeline.
- **Schema test:** xác nhận schema URL phản ánh đúng phiên bản và dữ liệu phù hợp với schema được công bố.
- **Backend test:** xác nhận dữ liệu mới được ingest, lập chỉ mục và truy vấn được; dữ liệu cũ vẫn có thể đọc trong thời gian retention cần thiết.
- **Dashboard và alert test:** xác nhận biểu đồ, tỷ lệ lỗi, ngưỡng cảnh báo và truy vấn không bị thiếu dữ liệu hoặc đếm trùng.
- **Compatibility test:** chạy producer cũ với consumer mới và producer mới với consumer cũ nếu hệ thống cần hỗ trợ triển khai lệch phiên bản.

Nên lưu một bộ telemetry mẫu cho mỗi schema quan trọng để dùng làm fixture trong kiểm thử hồi quy. Bộ mẫu cần bao gồm trường hợp thiếu thuộc tính, giá trị rỗng, kiểu dữ liệu không hợp lệ, thuộc tính cũ và thuộc tính mới cùng xuất hiện. Kiểm thử như vậy giúp phát hiện migration làm sai dữ liệu trước khi thay đổi được triển khai rộng.

## Quản lý phiên bản và thay đổi trong ứng dụng Java/Spring Boot

Ứng dụng nên pin phiên bản Java Agent, OpenTelemetry API/SDK và instrumentation theo một chính sách đã được kiểm thử. Khi nâng phiên bản instrumentation, hãy xem thay đổi Semantic Conventions đi kèm, các thuộc tính deprecated, schema URL và ghi chú migration. Không nên nâng một thư viện instrumentation riêng lẻ mà không kiểm tra các dependency OpenTelemetry liên quan.

Trong hệ thống nhiều dịch vụ, có thể duy trì một bảng tương thích nội bộ:

| Dịch vụ | Phiên bản instrumentation | Schema URL | Bộ quy ước đang phát | Trạng thái migration |
|---|---|---|---|---|
| order-service | Version đã pin trong build | URL schema tương ứng | Tên thuộc tính cũ/mới đã xác nhận | Đã chuyển / đang chuyển |
| inventory-service | Version đã pin trong build | URL schema tương ứng | Tên thuộc tính cũ/mới đã xác nhận | Đã chuyển / đang chuyển |
| payment-service | Version đã pin trong build | URL schema tương ứng | Tên thuộc tính cũ/mới đã xác nhận | Đã chuyển / đang chuyển |

Các giá trị trong bảng cần lấy từ artifact và telemetry thực tế của từng dịch vụ; không suy ra schema URL chỉ từ version Java Agent hoặc Spring Boot. Bảng này giúp đội nền tảng biết dịch vụ nào đã chuyển đổi và consumer nào còn cần hỗ trợ dữ liệu cũ.

## Những sai lầm thường gặp

1. **Đổi tên mà không cập nhật consumer:** ứng dụng vẫn gửi telemetry nhưng dashboard hoặc alert đột ngột mất dữ liệu.
2. **Coi deprecated là đã bị xóa:** xóa mapping hoặc hỗ trợ tương thích quá sớm trong khi dữ liệu lịch sử vẫn còn tên cũ.
3. **Chỉ đổi schema URL:** metadata thay đổi nhưng tên và giá trị thuộc tính vẫn theo schema cũ.
4. **Đổi tên mà không kiểm tra ngữ nghĩa:** hai thuộc tính gần giống tên nhưng mô tả đối tượng hoặc phạm vi khác nhau.
5. **Dual-write vô thời hạn:** tăng cardinality, dung lượng và độ phức tạp truy vấn.
6. **Chỉ chuyển đổi một loại attribute:** resource đã đổi nhưng span hoặc log vẫn dùng tên cũ, tạo dữ liệu không đồng nhất.
7. **Không kiểm tra dữ liệu lịch sử:** truy vấn mới không đọc được dữ liệu cũ trong cửa sổ retention.
8. **Không pin version instrumentation:** các dịch vụ tự nâng cấp ở thời điểm khác nhau và phát ra schema không đồng nhất.

## Danh sách kiểm tra khi thay đổi Semantic Conventions

- Xác định thuộc tính đang ở mức Development, Experimental hay Stable và có bị deprecated hay không.
- Đọc hướng dẫn migration, changelog và schema URL của phiên bản mục tiêu.
- Phân biệt đổi tên với thay đổi kiểu, miền giá trị, ngữ nghĩa hoặc phạm vi.
- Lập mapping cho Resource, span, event, metric và log attributes liên quan.
- Kiểm tra producer, Collector, backend, dashboard, alert và truy vấn phụ thuộc.
- Chọn cập nhật đồng bộ, dual-write có thời hạn hoặc chuyển đổi ở Collector/backend.
- Kiểm tra schema URL khớp với dữ liệu thực tế sau chuyển đổi.
- Kiểm thử dữ liệu cũ và mới trong toàn bộ cửa sổ retention.
- Theo dõi cardinality, dung lượng ingest và khả năng truy vấn sau migration.
- Đặt thời hạn ngừng tên cũ, gỡ mapping tạm và lưu lại quyết định thay đổi.

Semantic Conventions giúp các dịch vụ Java/Spring Boot phát telemetry có ý nghĩa thống nhất, nhưng hợp đồng dữ liệu vẫn tiến hóa theo thời gian. Quản lý mức ổn định, trạng thái deprecation, schema URL và thay đổi tên thuộc tính như một quy trình migration giúp producer, Collector, backend và consumer tiếp tục hiểu cùng một dữ liệu. Nhờ đó, việc nâng instrumentation hoặc chuẩn hóa thuộc tính không làm gián đoạn khả năng quan sát và chẩn đoán xuyên dịch vụ.
