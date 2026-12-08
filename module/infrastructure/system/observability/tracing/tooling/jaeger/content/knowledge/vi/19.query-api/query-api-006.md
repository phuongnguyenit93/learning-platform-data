# Phân biệt API stable, internal và deprecated

Khi tích hợp ứng dụng với Jaeger v2, cần biết API nào được công bố để client sử dụng lâu dài, API nào chỉ phục vụ nội bộ của Jaeger UI hoặc component, và API nào đã được đánh dấu deprecated. Một endpoint trả về JSON thành công hôm nay chưa đủ chứng minh nó là hợp đồng công khai. Nếu phụ thuộc vào API nội bộ, một lần nâng cấp Jaeger có thể làm client hỏng dù hệ thống vẫn hoạt động bình thường.

Ba trạng thái này mô tả mức cam kết và vòng đời của API:

- **Stable:** giao diện được công bố và có cam kết tương thích theo chính sách của dự án hoặc phiên bản.
- **Internal:** giao diện phục vụ hoạt động bên trong, không có cam kết cho consumer bên ngoài.
- **Deprecated:** giao diện vẫn có thể hoạt động nhưng đã được khuyến cáo ngừng sử dụng và chuyển sang phương án thay thế.

Không suy ra trạng thái chỉ từ HTTP method, tên route, prefix /api, file protobuf hay việc Jaeger UI đang gọi endpoint đó. Hãy kiểm tra tài liệu API, schema, release notes và phiên bản Jaeger v2 thực tế đang triển khai.

## 1. API truy vấn khác API tiếp nhận telemetry

Jaeger v2 có hai nhóm giao diện dễ bị nhầm:

1. **Ingestion API:** nhận span từ SDK, agent hoặc Collector. Với OpenTelemetry, giao thức phổ biến là OTLP qua gRPC hoặc HTTP.
2. **Query API:** tìm trace, lấy trace theo ID và truy vấn dữ liệu liên quan để hiển thị hoặc phục vụ công cụ điều tra.

Ví dụ, OTLP/HTTP traces thường dùng đường dẫn /v1/traces để gửi dữ liệu vào receiver. Đây là API tiếp nhận telemetry, không phải API tìm kiếm trace. Query API có mục đích khác: nhận điều kiện tìm kiếm hoặc trace ID và trả dữ liệu đã lưu.

~~~text
Ứng dụng instrumented
       |
       | OTLP Export
       v
Jaeger v2 receiver
       |
       v
Processor / storage exporter
       |
       v
Trace storage
       |
       v
Jaeger Query service
       |
       | Query API
       v
Jaeger UI / công cụ nội bộ / client được hỗ trợ
~~~

Việc một endpoint thuộc Query service không tự động nói lên nó là stable hay internal. Phải xác định contract và đối tượng sử dụng được công bố cho endpoint đó.

## 2. Stable API là gì?

Stable API là giao diện mà nhà cung cấp hoặc dự án công bố để consumer bên ngoài sử dụng, với kỳ vọng về tính tương thích được mô tả trong chính sách API hoặc tài liệu phiên bản. Tính ổn định có thể áp dụng cho:

- Đường dẫn và HTTP method.
- Request parameters và kiểu dữ liệu.
- Response schema và semantics của field.
- Mã lỗi và cách biểu diễn lỗi.
- Quy tắc phân trang, giới hạn kết quả và thứ tự.
- Authentication, authorization và transport security.
- Hành vi tương thích qua các bản nâng cấp được hỗ trợ.

Stable không có nghĩa API sẽ không bao giờ thay đổi. Nó có nghĩa thay đổi phải tuân theo chính sách tương thích, versioning và thông báo mà dự án đã công bố. Một API có thể bổ sung field tùy chọn nhưng vẫn giữ tương thích; đổi ý nghĩa field, xóa field hoặc thay semantics có thể là breaking change.

### Bằng chứng để xác nhận stable

Trước khi tích hợp, tìm các bằng chứng sau:

1. API được liệt kê trong tài liệu chính thức của đúng sản phẩm và release.
2. Có schema hoặc contract công khai, ví dụ OpenAPI hoặc protobuf definitions được dự án hỗ trợ.
3. Tài liệu mô tả phiên bản, phạm vi tương thích hoặc chính sách thay đổi.
4. API có ví dụ request/response và semantics rõ ràng.
5. Release notes ghi nhận các thay đổi ảnh hưởng tới consumer.
6. Dự án không đánh dấu endpoint hoặc operation là internal, experimental hay deprecated.

Một file schema nằm trong repository chưa chắc là API được hỗ trợ công khai. Cần xác định file đó được phát hành như contract cho consumer hay chỉ là chi tiết triển khai.

## 3. Internal API là gì?

Internal API là giao diện dùng để các thành phần trong sản phẩm phối hợp với nhau hoặc để UI thực hiện thao tác của chính nó. Endpoint có thể được gọi qua HTTP và trả JSON ổn định trong nhiều tháng, nhưng điều đó không tạo ra cam kết tương thích.

Các trường hợp thường gặp:

- Endpoint mà Jaeger UI gọi để tải danh sách service, operation hoặc trace.
- Endpoint dành riêng cho một trang hoặc widget nội bộ.
- Route debug, trạng thái component hoặc thông tin cấu hình.
- API giữa các component chỉ được dùng trong cùng một bản phân phối.
- Endpoint thử nghiệm chưa được công bố cho tích hợp bên ngoài.

Không phải mọi route được UI sử dụng đều mặc nhiên là internal; cũng không phải mọi route có prefix /api đều là stable. Phân loại phải dựa trên tài liệu và cam kết của dự án. Nếu tài liệu chỉ mô tả endpoint như backend của UI mà không nói tới consumer bên ngoài, hãy coi nó là phụ thuộc nội bộ cho tới khi có xác nhận ngược lại.

### Rủi ro khi dùng API internal

- Route hoặc response field có thể thay đổi giữa các bản release.
- UI có thể gọi nhiều endpoint theo một trình tự không được tài liệu hóa.
- Một field có thể chỉ phục vụ rendering và không có semantics nghiệp vụ ổn định.
- Endpoint có thể yêu cầu cookie, CSRF token hoặc session của UI.
- Route có thể bị đổi khi UI được tái cấu trúc.
- Endpoint có thể không được bảo vệ hoặc rate-limit theo nhu cầu của client bên ngoài.

Không dùng request lấy từ Developer Tools của trình duyệt làm hợp đồng tích hợp production nếu chưa xác minh API đó được hỗ trợ.

## 4. Deprecated API là gì?

Deprecated API là giao diện mà dự án đã thông báo nên ngừng sử dụng. Nó có thể vẫn hoạt động để hỗ trợ hệ thống cũ trong một giai đoạn, nhưng consumer mới không nên bắt đầu phụ thuộc vào nó.

Deprecated không đồng nghĩa đã bị xóa. Vòng đời thường có các giai đoạn:

~~~text
Stable / supported
        |
        | thông báo deprecation
        v
Deprecated
        |
        | thời gian chuyển đổi
        v
Removed / unsupported
~~~

Khoảng thời gian giữa deprecated và removed phụ thuộc chính sách của dự án và phiên bản. Không tự giả định có một số release cố định để chuyển đổi. Hãy đọc deprecation notice, release notes và hướng dẫn migration.

Một API có thể deprecated vì:

- Có API mới thay thế với contract tốt hơn.
- API cũ không còn phù hợp kiến trúc hoặc mô hình dữ liệu.
- API cũ gây khó khăn cho bảo mật hoặc khả năng mở rộng.
- Dự án muốn chuẩn hóa giao thức và giảm số giao diện phải duy trì.
- API chỉ tồn tại để tương thích với phiên bản trước.

## 5. So sánh ba trạng thái

| Tiêu chí | Stable | Internal | Deprecated |
|---|---|---|---|
| Mục đích | Consumer được hỗ trợ sử dụng | Phối hợp nội bộ hoặc phục vụ UI | Duy trì tạm thời cho consumer cũ |
| Cam kết tương thích | Có theo chính sách được công bố | Không mặc định có | Có thể còn trong thời gian chuyển đổi, theo notice |
| Dùng cho tích hợp mới | Có thể, sau khi xác nhận phiên bản | Tránh | Không nên |
| Thay đổi breaking | Tuân theo versioning/chính sách | Có thể xảy ra không báo trước | Có thể bị loại bỏ theo lộ trình |
| Tài liệu | Contract công khai | Có thể chỉ có tài liệu triển khai | Có notice và phương án thay thế nếu được cung cấp |
| Hành động vận hành | Pin phiên bản và kiểm thử contract | Thay bằng API được hỗ trợ | Lập kế hoạch migration |

Khi không tìm thấy thông tin trạng thái, đừng tự gán stable. Ghi nhận là **chưa xác minh** và hỏi chủ sở hữu dự án hoặc kiểm tra tài liệu đúng release trước khi đưa vào production.

## 6. Đánh giá các route Query thường gặp

Trong nhiều triển khai Jaeger, có thể bắt gặp các route dạng:

~~~text
GET /api/services
GET /api/operations?service=<service-name>
GET /api/traces?service=<service-name>
GET /api/traces/<trace-id>
GET /api/dependencies
~~~

Các route trên là ví dụ về những thao tác truy vấn thường thấy trong Jaeger Query/UI. Không dùng danh sách này như lời khẳng định rằng mọi route đều có cùng mức stable trong mọi Jaeger v2 release. Tên route, parameters, response schema và khả năng được hỗ trợ cần được xác minh trong tài liệu hoặc schema của đúng bản triển khai.

Khi xem một route, hãy trả lời:

- Route được tài liệu công khai mô tả cho consumer bên ngoài hay chỉ được UI gọi?
- Request parameters có contract và giới hạn rõ không?
- Response schema có được version hóa hoặc công bố không?
- API có thay đổi trong release notes không?
- Có route thay thế hoặc notice deprecated không?
- Endpoint có được bảo vệ bởi authentication và authorization phù hợp không?

Đặc biệt, không suy luận API ổn định chỉ vì đường dẫn tồn tại lâu hoặc được Jaeger UI gọi qua nhiều phiên bản.

## 7. Đọc OpenAPI, protobuf và tài liệu release

Các dạng mô tả contract có thể giúp xác định phạm vi API:

### OpenAPI

OpenAPI có thể mô tả HTTP path, method, parameter, response schema và security scheme. Khi có tài liệu OpenAPI chính thức, kiểm tra:

- paths và operation cụ thể.
- parameters, requestBody và responses.
- Schema của response và kiểu dữ liệu.
- Security requirement.
- Version hoặc server URL.
- Trường deprecated: true nếu operation được đánh dấu deprecated.

Không phải endpoint nội bộ nào cũng có OpenAPI. Ngược lại, một file OpenAPI tự sinh từ code không nhất thiết là cam kết hỗ trợ công khai; cần xem tài liệu phát hành và chủ sở hữu.

### Protobuf

Protobuf definitions mô tả message và RPC service. Kiểm tra:

- Package và service name.
- RPC method được công bố.
- Field number và field type.
- Comment về stability hoặc experimental status.
- Annotation deprecation nếu có.
- Quy tắc tương thích của schema qua release.

Không sửa hoặc tái sử dụng field number đã bị loại bỏ trong schema do dự án quản lý. Consumer cần dùng client stub tương thích và kiểm tra semantics của RPC, không chỉ dựa vào việc compile thành công.

### Release notes và migration guide

Release notes cho biết thay đổi thực tế theo phiên bản; migration guide mô tả cách chuyển khỏi API cũ. Khi đánh giá một endpoint, kiểm tra release đang chạy, release dự kiến nâng cấp và mọi release trung gian có thay đổi liên quan.

## 8. Phân biệt API deprecated với endpoint bị xóa

Hai trạng thái này không giống nhau:

- Deprecated: API vẫn tồn tại nhưng không nên được dùng cho tích hợp mới.
- Removed: API không còn được cung cấp hoặc không còn được hỗ trợ trong release hiện tại.
- Unsupported: endpoint có thể tình cờ vẫn trả lời nhưng dự án không cam kết sửa lỗi hoặc duy trì tương thích.

Một endpoint có thể chưa bị xóa nhưng đã không còn được hỗ trợ. Vì vậy, kiểm tra response thành công không đủ để xác nhận khả năng tiếp tục sử dụng.

Nếu API có HTTP Deprecation hoặc Sunset header, ghi nhận thông tin đó. Tuy nhiên, không phải dự án nào cũng phát các header này. Thiếu header không chứng minh API chưa deprecated; release notes và tài liệu vẫn là nguồn cần kiểm tra.

## 9. Thiết kế client chỉ phụ thuộc vào contract cần thiết

Khi viết client truy vấn Jaeger:

- Tạo một adapter riêng cho Jaeger Query để cô lập thay đổi endpoint.
- Chỉ gọi API đã xác minh trạng thái và phiên bản hỗ trợ.
- Dùng kiểu dữ liệu rõ ràng cho request/response.
- Không phụ thuộc field nội bộ chỉ dùng để render UI.
- Đặt timeout, giới hạn response và retry có kiểm soát.
- Xử lý HTTP status, lỗi gRPC và response rỗng theo contract.
- Mã hóa trace ID và query parameters đúng cách.
- Không ghi token, header nhạy cảm hoặc toàn bộ trace payload vào log.
- Pin phiên bản server/client trong môi trường triển khai.

Ví dụ một adapter đơn giản ở tầng ứng dụng:

~~~text
Business service
      |
      v
TraceQueryAdapter
      |
      +-- JaegerQueryClient
      |       |
      |       +-- documented query operation
      |
      +-- response mapping
      |
      v
Application DTO
~~~

Business service không nên rải URL và JSON field của Jaeger khắp codebase. Adapter giúp thay đổi API hoặc migrate backend ở một vị trí, đồng thời giữ mô hình nghiệp vụ độc lập với schema cụ thể của Jaeger.

## 10. Ví dụ gọi API và cách kiểm tra contract

Một lệnh curl có thể dùng để kiểm tra một thao tác truy vấn trên môi trường thử nghiệm:

~~~bash
curl --fail-with-body \
  --get "https://jaeger.example.internal/api/traces" \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "limit=20"
~~~

Đường dẫn và parameters trong ví dụ chỉ minh họa một kiểu truy vấn thường gặp. Hãy thay bằng route được tài liệu đúng release xác nhận. Nếu endpoint yêu cầu authentication, thêm credential qua secret hoặc cơ chế bảo mật của môi trường; không ghi token trực tiếp vào shell history.

Khi kiểm tra response:

1. Xác nhận HTTP status và content type.
2. Xác nhận response có đúng schema dự kiến.
3. Kiểm tra behavior khi không có kết quả.
4. Kiểm tra behavior khi service hoặc trace ID không tồn tại.
5. Kiểm tra giới hạn query và pagination.
6. Kiểm tra lỗi authentication, authorization và rate limit.
7. Lưu contract test làm bằng chứng cho phiên bản server đang dùng.

Không coi một lần curl thành công là bằng chứng đầy đủ về API stability. Nó chỉ xác nhận endpoint hoạt động trong môi trường và phiên bản hiện tại.

## 11. Contract test và kiểm thử tương thích

Contract test kiểm tra client và server vẫn hiểu cùng request/response. Bộ kiểm thử nên bao gồm:

| Trường hợp | Điều cần xác minh |
|---|---|
| Truy vấn service | Response schema và tên service |
| Truy vấn operation | Parameters và behavior khi service không tồn tại |
| Tìm trace | Time range, limit, duration và tag filters |
| Lấy trace theo ID | Trace ID, span hierarchy, timestamps và status |
| Không có kết quả | Response rỗng theo contract, không bị nhầm với server error |
| Input không hợp lệ | Mã lỗi và thông tin lỗi |
| Không có quyền | Authentication/authorization behavior |
| Kết quả lớn | Pagination, giới hạn và timeout |
| Nâng cấp Jaeger | Client cũ có hoạt động với release mới trong phạm vi hỗ trợ không |

Nếu API chưa có contract chính thức, contract test nội bộ có thể giảm rủi ro nhưng không biến API internal thành stable. Hãy ghi rõ đây là kiểm thử phụ thuộc triển khai và cần chạy lại khi nâng cấp.

## 12. Lập kế hoạch khi API bị deprecated

Khi phát hiện một API đang dùng bị deprecated:

1. Tìm tất cả consumer đang gọi API.
2. Ghi phiên bản Jaeger hiện tại và phiên bản dự kiến nâng cấp.
3. Đọc notice để xác định lý do, thời hạn và API thay thế.
4. So sánh request/response semantics giữa API cũ và API mới.
5. Tạo adapter hoặc phiên bản client mới để cô lập migration.
6. Viết contract test cho cả đường cũ và đường mới trong giai đoạn chuyển đổi nếu cả hai còn hoạt động.
7. Chạy song song hoặc shadow query khi cần so sánh kết quả.
8. Chuyển traffic theo từng bước và theo dõi lỗi.
9. Gỡ code cũ sau khi xác nhận không còn consumer.
10. Cập nhật tài liệu, dashboard và runbook.

Không chỉ thay URL. API mới có thể thay cách phân trang, semantics duration, time range, status hoặc cấu trúc response. So sánh dữ liệu và hành vi, không chỉ kiểm tra HTTP 200.

## 13. Xử lý khi client phụ thuộc API internal

Nếu client đang gọi endpoint nội bộ của Jaeger UI:

- Tìm API công khai được hỗ trợ có thể đáp ứng cùng mục đích.
- Nếu chưa có API thay thế, đánh giá việc duy trì một adapter tương thích với phiên bản Jaeger đã pin.
- Không expose endpoint nội bộ ra Internet hoặc mạng người dùng chỉ để tiện tích hợp.
- Hạn chế quyền truy cập và đặt timeout/rate limit ở gateway.
- Viết contract test dựa trên behavior đang dùng.
- Theo dõi release notes trước mỗi lần nâng cấp.
- Có phương án rollback nếu route hoặc response thay đổi.

Nếu nhu cầu tích hợp là tìm trace, hãy xác định rõ các thao tác cần thiết thay vì gọi toàn bộ endpoint mà UI sử dụng. Có thể chỉ cần lấy trace theo ID hoặc tìm theo service và khoảng thời gian. Phạm vi nhỏ hơn giúp giảm phụ thuộc vào chi tiết nội bộ.

## 14. Bảo mật Query API

Trace thường chứa dữ liệu vận hành nhạy cảm: URL, exception, database attributes, user identifiers hoặc metadata nội bộ. API truy vấn cần được bảo vệ tương ứng với mức nhạy cảm của dữ liệu.

- Bật TLS giữa client, ingress và Query service.
- Dùng authentication phù hợp với môi trường.
- Áp dụng authorization theo service, tenant hoặc nhóm người dùng nếu hệ thống hỗ trợ.
- Không công khai endpoint debug/internal.
- Giới hạn time range, result count và request rate.
- Kiểm soát CORS nếu browser client truy cập trực tiếp.
- Tránh log toàn bộ response trace.
- Ghi audit cho truy vấn nhạy cảm khi yêu cầu quản trị cần.

Việc API là stable không có nghĩa endpoint tự có authentication hoặc authorization. Tính ổn định của contract và bảo mật là hai vấn đề riêng.

## 15. Chẩn đoán lỗi tích hợp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| 404 sau nâng cấp | Route đã đổi hoặc bị xóa | So sánh release notes và API contract |
| 200 nhưng client parse lỗi | Response schema thay đổi | Kiểm tra content type và schema |
| UI hoạt động nhưng client riêng lỗi | Client gọi endpoint internal hoặc thiếu session/header | Xác định contract và authentication |
| Trace ID hợp lệ nhưng không tìm thấy | Trace hết retention, query sai backend hoặc sai encoding ID | Kiểm tra storage, time range và request |
| Query trả kết quả thiếu | Limit/pagination, sampling hoặc dữ liệu không đầy đủ | Kiểm tra parameters và trace completeness |
| API cũ vẫn hoạt động nhưng có cảnh báo | Endpoint đã deprecated | Tìm migration guide và lập kế hoạch thay thế |
| Client lỗi sau khi đổi server version | Breaking change hoặc client/server mismatch | Chạy contract tests và so sánh schema |
| Truy vấn bị chậm hoặc timeout | Time range rộng, kết quả lớn hoặc backend quá tải | Giới hạn query và kiểm tra Query/storage metrics |
| 401/403 | Credential thiếu, sai hoặc không đủ quyền | Kiểm tra identity và policy |

Khi điều tra, lưu request method/path, status, server version và correlation ID nếu có. Không lưu token hoặc trace payload nhạy cảm trong ticket/log.

## 16. Quy trình phân loại API trước production

Với mỗi endpoint mà client định sử dụng:

1. Ghi mục đích nghiệp vụ của thao tác.
2. Ghi method, path/RPC, request và response schema.
3. Xác định nguồn tài liệu và release áp dụng.
4. Kiểm tra trạng thái stable, internal, experimental hoặc deprecated.
5. Kiểm tra versioning và chính sách tương thích.
6. Xác định authentication, authorization và giới hạn truy vấn.
7. Kiểm thử contract với server version đang chạy.
8. Kiểm thử với server version dự kiến nâng cấp.
9. Ghi phương án thay thế và rollback.
10. Lưu kết quả trong tài liệu tích hợp của client.

Một bảng inventory có thể dùng:

| Trường | Nội dung |
|---|---|
| API operation | Tên nghiệp vụ, ví dụ search trace |
| Endpoint | HTTP method/path hoặc RPC method |
| Jaeger version | Phiên bản đã xác minh |
| Status | Stable / Internal / Deprecated / Chưa xác minh |
| Evidence | Link tài liệu, schema hoặc release note |
| Consumer | Service hoặc công cụ đang gọi |
| Replacement | API thay thế nếu deprecated |
| Test | Contract test và phiên bản đã chạy |

## 17. Checklist trước khi phát hành client

- Đã phân biệt ingestion OTLP và Query API.
- Mỗi endpoint có tài liệu hoặc bằng chứng contract đúng release.
- Không dùng route internal chỉ vì Jaeger UI đang gọi.
- API deprecated đã có migration plan.
- Request/response schema được kiểm tra bằng contract test.
- Client xử lý timeout, lỗi, response rỗng và pagination.
- Server version được pin hoặc có dải tương thích đã xác minh.
- Authentication, authorization và TLS được cấu hình.
- Query time range và result limit có giới hạn.
- Log không chứa credential hoặc trace payload nhạy cảm.
- Có kiểm thử trước khi nâng cấp Jaeger.
- Có adapter và rollback plan khi contract thay đổi.

## 18. Kết luận

Stable, internal và deprecated mô tả ba mức cam kết khác nhau. Stable API được công bố cho consumer với chính sách tương thích; internal API phục vụ hoạt động bên trong và có thể thay đổi mà không có cam kết; deprecated API vẫn có thể hoạt động nhưng cần được thay thế theo lộ trình của dự án.

Trong Jaeger v2, hãy tách rõ OTLP ingestion khỏi Query API, xác minh từng route hoặc RPC theo tài liệu và release đang chạy, rồi kiểm thử contract trước khi tích hợp. Đừng coi prefix /api, việc endpoint trả HTTP 200 hoặc việc Jaeger UI sử dụng route là bằng chứng API stable. Client nên phụ thuộc vào contract được hỗ trợ, cô lập truy cập trong adapter và có kế hoạch migration trước khi nâng cấp Jaeger.
