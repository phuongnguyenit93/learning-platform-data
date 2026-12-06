# Giới hạn kích thước và dữ liệu được phép truyền sang dịch vụ khác

Context propagation giúp các service nối traces và chia sẻ một lượng metadata nhỏ trong quá trình xử lý request. Tuy nhiên, mọi dữ liệu được inject vào HTTP headers hoặc message headers đều đi qua nhiều thành phần trung gian và có thể được lưu, ghi log hoặc chuyển tiếp đến các hệ thống khác. Vì vậy, ứng dụng cần giới hạn cả **kích thước** lẫn **loại dữ liệu** được phép truyền.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot dùng propagator để truyền Trace Context và Baggage qua HTTP hoặc messaging. Bài này trình bày cách xác định propagation budget, chọn dữ liệu theo allowlist, loại bỏ dữ liệu nhạy cảm hoặc không tin cậy, kiểm soát Baggage và kiểm tra giới hạn trên toàn bộ đường đi giữa các dịch vụ.

## 1. Vì sao phải giới hạn dữ liệu propagation?

Propagation headers và message metadata được gửi cùng request hoặc message. Chúng không phải kênh truyền dữ liệu nghiệp vụ tùy ý. Nếu thêm quá nhiều key hoặc giá trị lớn, hệ thống có thể gặp các vấn đề:

- Request bị proxy, gateway hoặc server từ chối vì tổng kích thước header vượt giới hạn.
- Message vượt giới hạn kích thước của producer, broker hoặc consumer.
- Tăng băng thông, cấp phát bộ nhớ, chi phí parse và độ trễ trên mỗi hop.
- Metadata bị cắt, bị loại bỏ hoặc không thể extract ở một dịch vụ trung gian.
- Dữ liệu cá nhân, secret hoặc thông tin nội bộ bị lan truyền sang service không cần biết.
- Baggage bị ghi vào access log, debug log hoặc hệ thống telemetry khác.

Một request xuyên nhiều service có thể đi qua load balancer, ingress, API gateway, service mesh, proxy và nhiều ứng dụng. Giới hạn hiệu lực là giới hạn chặt nhất trong toàn bộ đường đi, không chỉ giới hạn của OpenTelemetry SDK.

```mermaid
flowchart LR
    A[Service A] --> B[Ingress / Gateway]
    B --> C[Service B]
    C --> D[Service Mesh / Proxy]
    D --> E[Service C]
    E --> F[Backend]
    G[Propagation budget] -. applies to .-> A
    G -. applies to .-> B
    G -. applies to .-> C
    G -. applies to .-> D
    G -. applies to .-> E
```

## 2. Phân biệt Trace Context và Baggage

Hai nhóm dữ liệu thường được truyền cùng nhau nhưng có mục đích khác nhau:

| Thành phần | Mục đích | Dữ liệu điển hình | Cách quản lý |
|---|---|---|---|
| `traceparent` | Nối trace và xác định span cha | Trace ID, parent span ID, trace flags | Để W3C Trace Context propagator tạo và kiểm tra |
| `tracestate` | Mang trạng thái dành cho vendor/tracing system | Các list-member theo định dạng W3C | Giữ ngắn, chỉ cho phép thông tin tracing cần thiết |
| `baggage` | Chia sẻ metadata cross-cutting đã được cho phép | Các cặp key-value như `tenant.tier=standard` | Allowlist key/value, giới hạn số lượng và kích thước |

`traceparent` và `tracestate` thuộc Trace Context; ứng dụng không nên tự nối chuỗi hoặc sửa trace ID bằng code nghiệp vụ. `Baggage` có tính mở rộng hơn, nhưng càng linh hoạt càng cần kiểm soát. Không đưa toàn bộ request context, environment variables hoặc object nghiệp vụ vào Baggage.

Baggage có thể được propagator inject sang các service downstream. Một key được thêm ở đầu chuỗi có thể tiếp tục xuất hiện ở nhiều hop, do đó phải xem xét phạm vi lan truyền trước khi thêm nó.

## 3. Xác định propagation budget

Propagation budget là giới hạn nội bộ mà ứng dụng đặt ra cho dữ liệu được truyền qua carrier. Không có một con số duy nhất phù hợp với mọi môi trường: HTTP server, reverse proxy, ingress, gRPC runtime và message broker có giới hạn khác nhau, đôi khi cấu hình được thay đổi theo deployment.

Khi thiết kế budget, cần tính đến:

1. **Giới hạn từng trường:** giá trị của một header hoặc một message property không vượt giới hạn thành phần nhận.
2. **Tổng kích thước:** tổng các header của request thường quan trọng hơn kích thước riêng của `baggage`.
3. **Số lượng key:** nhiều key nhỏ vẫn có thể làm tăng chi phí parse và vượt giới hạn số trường.
4. **Encoding:** kích thước byte sau khi mã hóa có thể khác số ký tự nhìn thấy; cần tính theo encoding thực tế, thường là UTF-8 đối với giá trị text.
5. **Số hop:** mỗi proxy hoặc service có thể thêm header riêng; cần để lại khoảng trống cho metadata của nền tảng.
6. **Đường truyền khác nhau:** HTTP và message broker có thể có budget khác nhau.

Đặt budget ứng dụng thấp hơn giới hạn hạ tầng đã xác nhận để có khoảng dự phòng. Không dựa vào giới hạn mặc định của một thư viện như thể nó áp dụng cho mọi proxy hoặc môi trường production.

### 3.1. HTTP headers

HTTP headers thường có giới hạn ở server, reverse proxy, gateway hoặc load balancer. Khi vượt giới hạn, request có thể bị từ chối; một số server trả về `431 Request Header Fields Too Large`, nhưng cách phản hồi phụ thuộc thành phần xử lý request.

Khi xác định budget cho HTTP:

- Kiểm tra giới hạn tổng header và giới hạn từng header tại tất cả ingress/proxy/server.
- Tính cả `traceparent`, `tracestate`, `baggage`, authorization, cookie và các header ứng dụng khác.
- Không dùng cookie hoặc header propagation làm nơi lưu payload.
- Kiểm tra cả request đi qua gateway và request nội bộ giữa service.

### 3.2. gRPC metadata

gRPC truyền metadata cùng RPC. Metadata có giới hạn phụ thuộc implementation, HTTP/2 stack và cấu hình server/client. Baggage lớn có thể làm RPC thất bại ngay cả khi HTTP REST path vẫn hoạt động. Hãy kiểm tra giới hạn metadata của runtime gRPC và các proxy trong đường đi.

### 3.3. Message headers

Với Kafka hoặc broker khác, propagation metadata làm tăng kích thước message/record. Cần kiểm tra giới hạn phía producer, broker, topic và consumer. Một message có payload nhỏ vẫn có thể vượt giới hạn khi thêm nhiều headers hoặc metadata khác.

Không đưa payload nghiệp vụ vào Baggage để né giới hạn schema message. Dữ liệu cần cho xử lý nên nằm trong message body hoặc schema có version, validation và quyền truy cập rõ ràng.

## 4. Chỉ truyền dữ liệu theo allowlist

Allowlist xác định những key nào được phép rời khỏi service. Mặc định nên là không truyền metadata tùy chỉnh; chỉ bổ sung các key có mục đích rõ ràng và có người sở hữu.

Một allowlist có thể mô tả:

| Key được cân nhắc | Giá trị hợp lệ | Lý do truyền |
|---|---|---|
| `tenant.tier` | `free`, `standard`, `premium` | Phân tích hành vi theo nhóm dịch vụ |
| `request.class` | `interactive`, `batch` | Phân biệt loại tải |
| `deployment.ring` | `canary`, `stable` | Điều tra khác biệt giữa nhóm triển khai |

Ví dụ về dữ liệu không nên truyền:

- Access token, refresh token, API key, password, session cookie hoặc private key.
- Email, số điện thoại, địa chỉ, số giấy tờ hoặc thông tin nhận dạng cá nhân.
- Nội dung request/response, câu truy vấn có literal hoặc payload message.
- Dữ liệu thanh toán, hồ sơ khách hàng hoặc thông tin sức khỏe.
- ID người dùng, ID đơn hàng hoặc ID phiên nếu downstream không có nhu cầu rõ ràng và chính sách cho phép.
- Tên host nội bộ, đường dẫn file, thông tin cấu hình hoặc dữ liệu vận hành không cần chia sẻ.

Không dùng Baggage làm cơ chế xác thực, authorization, định tuyến bảo mật hoặc xác định tenant đáng tin cậy. Dữ liệu extract từ request bên ngoài có thể do caller tự đặt; service nhận phải xác minh danh tính và quyền bằng cơ chế riêng.

## 5. Giới hạn key, value và tổng kích thước

Allowlist chỉ kiểm soát tên key; vẫn cần kiểm tra giá trị. Một key hợp lệ có thể mang giá trị quá dài hoặc chứa ký tự không phù hợp.

Nên xác định các giới hạn nội bộ cho:

- Số lượng Baggage members được giữ.
- Độ dài tối đa của từng key và value.
- Tổng số byte của Baggage sau encoding.
- Số lượng và kích thước các header propagation.
- Số lượng trường tùy chỉnh được phép đi qua một hop.

W3C Baggage và các giao thức vận chuyển có quy tắc riêng, nhưng giới hạn thực tế còn phụ thuộc SDK, framework, proxy và broker. Cần kiểm tra phiên bản và hạ tầng đang dùng; không suy ra rằng dữ liệu được SDK chấp nhận chắc chắn sẽ đi qua được mọi hop.

Đối với các giá trị phân loại, ưu tiên enum hoặc tập giá trị hữu hạn. Ví dụ, `request.class=interactive` dễ kiểm soát hơn một chuỗi tự do chứa mô tả request. Nếu giá trị vượt giới hạn, thường nên bỏ key hoặc thay bằng một giá trị phân loại đã được định nghĩa; không âm thầm cắt chuỗi tùy ý vì có thể tạo ra giá trị sai ngữ nghĩa.

## 6. Xây dựng Baggage outbound có chọn lọc trong Java

Không nên lấy toàn bộ Baggage hiện tại rồi chuyển tiếp nguyên trạng sang mọi downstream. Tại ranh giới gửi request, có thể tạo một Baggage mới chỉ chứa các key đã được cho phép.

```java
private static final Set<String> ALLOWED_TIERS =
    Set.of("free", "standard", "premium");

private Baggage buildOutboundBaggage(
    String tenantTier,
    String requestClass
) {
    BaggageBuilder builder = Baggage.builder();

    if (tenantTier != null && ALLOWED_TIERS.contains(tenantTier)) {
        builder.put("tenant.tier", tenantTier);
    }

    if (requestClass != null && Set.of("interactive", "batch").contains(requestClass)) {
        builder.put("request.class", requestClass);
    }

    return builder.build();
}
```

Khi inject, gắn Baggage đã lọc vào một Context dùng riêng cho outbound carrier:

```java
Baggage outboundBaggage = buildOutboundBaggage(tenantTier, requestClass);
Context outboundContext = Context.current().with(outboundBaggage);

propagator.inject(outboundContext, requestHeaders, HTTP_SETTER);
```

Ví dụ này chỉ đưa hai key có tập giá trị hữu hạn vào Baggage outbound. Context hiện hành của request không bị sửa vì `Context` và `Baggage` là các cấu trúc bất biến. Cần bảo đảm HTTP client instrumentation không đồng thời inject một Baggage khác vào cùng request; nếu integration tự động đang sở hữu việc inject, hãy cấu hình bộ lọc ở integration đó hoặc thiết kế một điểm inject duy nhất.

### 6.1. Kiểm tra giá trị trước khi thêm

Nếu allowlist có giá trị text tự do, cần kiểm tra null, độ dài byte, ký tự điều khiển và định dạng trước khi đưa vào Baggage. Ví dụ helper giới hạn byte UTF-8:

```java
private static boolean isAllowedText(String value, int maxUtf8Bytes) {
    if (value == null || value.isBlank()) {
        return false;
    }
    if (value.chars().anyMatch(Character::isISOControl)) {
        return false;
    }
    return value.getBytes(StandardCharsets.UTF_8).length <= maxUtf8Bytes;
}
```

Với dữ liệu phân loại, kiểm tra membership trong enum/set thường tốt hơn chỉ kiểm tra độ dài. Không log giá trị bị loại nếu chính giá trị đó có thể nhạy cảm; chỉ ghi metric hoặc log tổng hợp như số trường bị loại theo lý do.

## 7. Xử lý Baggage nhận vào như dữ liệu không tin cậy

Caller có thể gửi `baggage` header chứa key lạ, giá trị quá dài hoặc dữ liệu không phù hợp. Service nhận không nên tự động chuyển tiếp tất cả các key đó sang downstream.

Quy trình an toàn ở ranh giới nhận:

1. Dùng propagator chuẩn để extract Trace Context và Baggage; không tự parse chuỗi header.
2. Xác định những key mà service hiện tại cần sử dụng.
3. Kiểm tra giá trị theo allowlist và quy tắc nghiệp vụ.
4. Khi gọi downstream, dựng Baggage outbound mới theo chính sách của service đích.
5. Không tin Baggage như thông tin xác thực hoặc dữ liệu đã được kiểm chứng.

Không cần giữ mọi key nhận được chỉ vì chúng đã xuất hiện trong Context. Việc truyền tiếp phải là quyết định có chủ đích ở mỗi trust boundary. Một service có thể nhận một key để phân tích nội bộ nhưng không được phép chuyển key đó sang một nhà cung cấp bên ngoài.

## 8. Phân biệt dữ liệu propagation với dữ liệu nghiệp vụ

Baggage phục vụ metadata cross-cutting nhỏ và có thể truyền qua nhiều service. Dữ liệu cần thiết để hoàn thành nghiệp vụ nên được truyền bằng request model, message payload hoặc API có schema rõ ràng.

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Nối trace giữa các service | W3C Trace Context propagator |
| Chia sẻ một số metadata cross-cutting nhỏ | Baggage có allowlist |
| Truyền thông tin nghiệp vụ cần thiết để xử lý | Request body, RPC parameter hoặc message payload |
| Xác minh người dùng/ứng dụng | Authentication token hoặc cơ chế identity riêng |
| Kiểm tra quyền truy cập | Authorization policy ở service nhận |
| Truyền dữ liệu lớn hoặc cấu trúc phức tạp | API/message schema hoặc kho dữ liệu phù hợp |

Không chuyển một object nghiệp vụ thành hàng chục Baggage keys. Cách đó làm tăng kích thước header, tạo coupling giữa service và khiến metadata có thể rò rỉ đến các hop không cần dữ liệu.

## 9. Trace Context cũng cần được giữ gọn và chuẩn hóa

`traceparent` là trường cốt lõi để nối trace; ứng dụng nên để propagator chuẩn tạo và extract. `tracestate` dành cho thông tin tracing vendor-specific và có giới hạn định dạng/số lượng theo W3C Trace Context. Không tự thêm thông tin debug hoặc business data vào `tracestate`.

Không tạo nhiều bản sao `traceparent`, `tracestate` hoặc `baggage` trên cùng carrier. Với HTTP, setter nên thay thế header do propagator quản lý thay vì append bản sao. Với message headers cho phép duplicate keys, cần chính sách xóa/thay thế rõ ràng trước khi inject.

Không xóa Trace Context một cách tùy tiện chỉ để giảm vài byte; điều đó làm đứt trace. Nếu phải giảm kích thước, xem xét Baggage và metadata tùy chỉnh trước, đồng thời giữ nguyên propagation chuẩn cần thiết.

## 10. Kiểm soát dữ liệu theo trust boundary

Không phải mọi service đều được phép nhận cùng một tập metadata. Hãy xác định trust boundary giữa:

- Các service nội bộ cùng miền quản trị.
- Service thuộc miền bảo mật hoặc tenant khác.
- Gateway, proxy hoặc nền tảng trung gian.
- Nhà cung cấp SaaS hoặc API bên thứ ba.
- Hệ thống message broker dùng chung nhiều nhóm ứng dụng.

Trước khi gửi metadata qua boundary, xác định ai có thể đọc carrier, carrier có được log hay lưu trữ không, dữ liệu có thể đi tiếp đến đâu và thời hạn lưu là bao lâu. Nếu một key không cần thiết cho service đích, không gửi nó.

Với API bên thứ ba, mặc định chỉ truyền Trace Context nếu hai bên có thỏa thuận propagation và không truyền Baggage nội bộ. Có thể dùng propagator hoặc outbound instrumentation riêng cho destination để bỏ Baggage. Cấu hình cụ thể tùy client integration và phiên bản SDK.

## 11. Xử lý khi carrier vượt giới hạn

Khi Baggage hoặc tổng header vượt budget, cần có chính sách rõ ràng thay vì để request thất bại bất ngờ.

Các lựa chọn thường dùng:

1. Loại bỏ key không nằm trong allowlist.
2. Bỏ key có giá trị quá dài hoặc không đúng định dạng.
3. Ưu tiên metadata cần thiết, loại bỏ metadata tùy chọn theo thứ tự đã định nghĩa.
4. Giữ Trace Context chuẩn và loại Baggage tùy chỉnh trước khi loại bỏ các trường cần cho tracing.
5. Ghi nhận số lần bị lọc bằng metric/log tổng hợp, không ghi lại giá trị nhạy cảm.
6. Với message payload cần thiết nhưng quá lớn, chuyển dữ liệu sang payload/schema hoặc kho lưu trữ phù hợp.

Không nên tự ý cắt chuỗi `traceparent`, `tracestate` hoặc một giá trị Baggage ở giữa byte sequence. Việc cắt có thể tạo dữ liệu sai định dạng. Nếu cần giảm kích thước, bỏ nguyên key/value tùy chọn hoặc xây dựng lại Baggage đã lọc rồi inject lại.

## 12. Kiểm thử kích thước và dữ liệu được phép

Kiểm thử nên bao gồm cả đơn vị và đường đi thực tế:

1. Kiểm tra allowlist chỉ tạo ra những key đã khai báo.
2. Kiểm tra giá trị null, rỗng, quá dài, ký tự điều khiển và giá trị ngoài enum bị loại.
3. Tính kích thước theo byte UTF-8 sau khi mã hóa, không chỉ đếm số ký tự.
4. Kiểm tra tổng header cùng các header khác của ứng dụng.
5. Gửi qua ingress/gateway/proxy thực tế để xác nhận không bị từ chối hoặc xóa trường.
6. Kiểm tra Kafka/gRPC metadata theo giới hạn producer, broker, consumer hoặc runtime tương ứng.
7. Xác nhận downstream chỉ nhận key đã được phép ở trust boundary đó.
8. Xác nhận trace ID vẫn nối được khi Baggage tùy chọn bị loại bỏ.
9. Kiểm tra log, access log và telemetry backend không chứa secret hoặc PII.

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| HTTP request bị từ chối khi có Baggage | Tổng header vượt giới hạn ingress/proxy/server | Đo tổng header, giảm Baggage và kiểm tra mọi hop |
| gRPC metadata vượt giới hạn | Baggage hoặc metadata khác quá lớn | Giảm số key/byte và kiểm tra giới hạn runtime |
| Kafka record vượt kích thước | Message headers làm tăng record size | Giảm metadata và kiểm tra giới hạn producer/broker/topic |
| Downstream nhận key nội bộ không cần thiết | Forward toàn bộ Baggage nhận vào | Dựng Baggage outbound mới theo allowlist |
| Baggage chứa dữ liệu không tin cậy | Tin trực tiếp header từ caller | Validate theo allowlist; không dùng cho authorization |
| Trace bị đứt khi lọc dữ liệu | Xóa nhầm `traceparent` hoặc không inject lại | Giữ Trace Context propagator, chỉ lọc metadata tùy chọn |
| Log lộ dữ liệu | Carrier hoặc Baggage bị ghi nguyên văn | Redact/disable logging cho header nhạy cảm và rà soát access logs |

## 13. Quy trình áp dụng trong Java/Spring Boot

Khi thiết kế context propagation cho một service:

1. Liệt kê các service đích và trust boundary mà request/message sẽ đi qua.
2. Giữ W3C Trace Context theo propagator chuẩn; xác định có thật sự cần Baggage không.
3. Tạo allowlist key/value theo từng destination hoặc nhóm destination.
4. Đặt giới hạn số key, độ dài value và tổng byte theo budget của hạ tầng.
5. Validate và chuẩn hóa giá trị trước khi tạo outbound Baggage.
6. Dựng Baggage outbound mới; không forward nguyên trạng dữ liệu nhận từ caller.
7. Không đưa secret, PII, payload hoặc thông tin xác thực vào propagation.
8. Kiểm tra tổng kích thước qua ingress, proxy, service, gRPC hoặc broker thực tế.
9. Theo dõi số trường bị loại và lỗi do vượt giới hạn bằng dữ liệu tổng hợp.
10. Xác nhận trace vẫn liên tục khi Baggage tùy chọn bị loại bỏ.

## 14. Những điểm cần ghi nhớ

- Propagation mang metadata qua nhiều hop; giới hạn hiệu lực là giới hạn chặt nhất trên toàn đường đi.
- Trace Context và Baggage có mục đích khác nhau; giữ Trace Context chuẩn và giới hạn Baggage.
- Đặt propagation budget cho số key, kích thước từng value và tổng byte sau encoding.
- Chỉ truyền key/value nằm trong allowlist và cần thiết cho service đích.
- Không truyền token, password, session secret, PII, payload hoặc dữ liệu nghiệp vụ lớn trong Baggage.
- Xem Baggage nhận vào là dữ liệu không tin cậy; không dùng cho authentication hoặc authorization.
- Dựng Baggage outbound mới theo trust boundary thay vì forward nguyên trạng.
- Khi vượt budget, loại bỏ nguyên key/value tùy chọn; không cắt chuỗi propagation chuẩn.
- Kiểm thử trên ingress, proxy, gRPC và broker thật; xác nhận trace vẫn nối khi Baggage bị lọc.
