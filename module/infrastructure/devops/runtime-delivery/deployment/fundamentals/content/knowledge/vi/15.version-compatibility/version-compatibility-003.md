# Thay đổi hợp đồng API giữa bên cung cấp và bên gọi

Một API là hợp đồng giữa bên cung cấp (provider) và một hoặc nhiều bên gọi (consumer). Provider có thể là dịch vụ backend, còn consumer có thể là ứng dụng web, ứng dụng di động, đối tác tích hợp, worker hoặc một dịch vụ nội bộ khác. Hợp đồng mô tả cách consumer gửi yêu cầu, cách provider xử lý và hình dạng cũng như ý nghĩa của phản hồi. Khi một bên thay đổi hợp đồng mà không xét đến bên còn lại, một lần phát hành tưởng như nhỏ có thể làm request thất bại hoặc khiến consumer diễn giải dữ liệu sai.

**Tương thích API (API compatibility)** là khả năng provider và consumer tiếp tục giao tiếp đúng theo hợp đồng trong các phiên bản được hỗ trợ. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, đánh giá tương thích API là bước quan trọng trước rollout, vì phiên bản provider mới và nhiều phiên bản consumer cũ có thể cùng tồn tại trong một thời gian dài. Điều này đặc biệt phổ biến với ứng dụng di động, tích hợp đối tác và hệ thống microservices được phát hành độc lập.

## 1. Hợp đồng API bao gồm những gì?

Hợp đồng API rộng hơn danh sách endpoint. Nó mô tả cả cấu trúc lẫn hành vi mà consumer có thể dựa vào:

- **Địa chỉ và phương thức:** hostname, path, HTTP method, phiên bản API và cách định tuyến.
- **Request:** path parameter, query parameter, header, body, kiểu dữ liệu, trường bắt buộc, giá trị mặc định và giới hạn hợp lệ.
- **Response:** HTTP status, header, cấu trúc body, trường có thể vắng mặt, kiểu dữ liệu và quy tắc biểu diễn giá trị rỗng.
- **Ngữ nghĩa nghiệp vụ:** ý nghĩa của trường, đơn vị đo, trạng thái, thứ tự xử lý, tính nhất quán và tác dụng của thao tác.
- **Lỗi:** mã lỗi, status code, cấu trúc error response, điều kiện retry và cách consumer nên phản ứng.
- **Xác thực và phân quyền:** cơ chế xác thực, token audience, scope, role và điều kiện truy cập.
- **Hành vi vận hành:** timeout, rate limit, pagination, giới hạn payload, idempotency và thời gian hỗ trợ phiên bản.

Một thay đổi chỉ giữ nguyên JSON schema vẫn có thể phá vỡ hợp đồng nếu ngữ nghĩa thay đổi. Ví dụ, trường `amount` trước đây biểu diễn đồng nhưng phiên bản mới diễn giải là nghìn đồng; kiểu dữ liệu vẫn là số nhưng kết quả nghiệp vụ sai gấp một nghìn lần.

## 2. Backward compatibility và forward compatibility

Hai chiều tương thích cần được xem xét khi provider và consumer không được nâng cấp đồng thời.

**Backward compatibility (tương thích ngược)** trong bối cảnh API thường có nghĩa provider mới vẫn đáp ứng được các consumer cũ. Provider tiếp tục chấp nhận request theo hợp đồng trước và trả response mà consumer cũ có thể hiểu.

**Forward compatibility (tương thích xuôi)** thường mô tả khả năng một consumer mới làm việc với provider cũ, hoặc khả năng một thành phần cũ xử lý dữ liệu được tạo theo phiên bản mới trong giới hạn hợp đồng đã định. Trong thực tế, cách dùng thuật ngữ có thể khác giữa công cụ và chuẩn; vì vậy, tài liệu dự án nên nêu rõ chiều tương thích đang được kiểm tra.

Ví dụ, nếu provider thêm một trường response tùy chọn, consumer mới cần xử lý trường hợp provider cũ chưa gửi trường đó. Nếu provider mới thêm một trường request tùy chọn, provider cần tiếp tục xử lý request từ consumer cũ vốn không gửi trường mới.

| Thay đổi | Provider mới với consumer cũ | Consumer mới với provider cũ |
|---|---|---|
| Thêm trường response tùy chọn | An toàn nếu consumer cũ bỏ qua trường chưa biết | Consumer mới phải chấp nhận response thiếu trường và có default hợp lý |
| Thêm trường request tùy chọn | Provider mới phải xử lý request không có trường đó | Consumer mới không được giả định provider cũ hiểu hoặc thực thi trường mới |
| Xóa trường response | Có thể phá vỡ consumer cũ đang đọc trường | Consumer mới có thể không gặp vấn đề nếu đã ngừng phụ thuộc trường đó |
| Thêm giá trị enum | Consumer cũ có thể lỗi nếu xử lý enum theo danh sách đóng | Consumer mới cần xử lý giá trị cũ và mới |
| Đổi ý nghĩa trường | Có thể làm consumer cũ diễn giải sai dù schema không đổi | Consumer mới có thể không hoạt động với dữ liệu cũ |

Không nên mặc định rằng việc thêm trường luôn tương thích. Một số client dùng parser nghiêm ngặt, generated model hoặc logic exhaustive switch và sẽ từ chối trường hay enum chưa biết. Cần kiểm tra cách consumer thực tế xử lý dữ liệu mở rộng.

## 3. Thay đổi request: điều gì có thể phá vỡ consumer?

Provider thường kiểm tra request theo schema và quy tắc nghiệp vụ. Những thay đổi sau có thể làm consumer cũ không gửi được request hợp lệ:

**Thêm trường bắt buộc:** consumer cũ không biết trường mới và không thể gửi nó. Nếu trường là cần thiết, nên có giai đoạn chuyển tiếp với default, hoặc tạo phiên bản API mới khi không thể suy ra giá trị an toàn.

**Đổi tên hoặc xóa trường:** client vẫn gửi tên cũ nhưng provider mới không còn đọc trường đó. Có thể hỗ trợ cả tên cũ và mới trong thời gian deprecation, đồng thời ghi nhận việc sử dụng tên cũ.

**Đổi kiểu dữ liệu:** chuyển `customer_id` từ số sang chuỗi có thể phá vỡ generated client, validation và phép so sánh ở consumer.

**Thu hẹp giá trị hợp lệ:** consumer gửi một giá trị trước đây hợp lệ nhưng provider mới từ chối. Ví dụ, giới hạn độ dài, miền số hoặc danh sách enum bị thu hẹp.

**Thay đổi mặc định:** consumer bỏ qua một trường tùy chọn và dựa vào default cũ; provider đổi default có thể làm hành vi thay đổi mà không có lỗi schema.

**Thay đổi quy tắc xác thực:** chuyển một trường từ tùy chọn thành bắt buộc, đổi định dạng ngày giờ hoặc thay đổi cách chuẩn hóa có thể làm request cũ bị từ chối.

Khi cần thêm thông tin mới, ưu tiên thiết kế trường tùy chọn có default an toàn, giữ khả năng xử lý request cũ và chỉ chuyển thành bắt buộc sau khi đã xác nhận các consumer được hỗ trợ đều gửi trường đó.

## 4. Thay đổi response: đừng giả định consumer chỉ đọc trường cần thiết

Consumer có thể phụ thuộc vào nhiều chi tiết của response hơn những gì provider dự kiến. Một số thay đổi có rủi ro cao:

- Xóa hoặc đổi tên trường đang được consumer sử dụng.
- Đổi kiểu, định dạng hoặc đơn vị của trường.
- Chuyển trường từ luôn có sang có thể vắng mặt hoặc `null`.
- Đổi cấu trúc lồng nhau hoặc vị trí của trường.
- Thay đổi status code, header hoặc cách biểu diễn lỗi.
- Thêm giá trị enum mà consumer không biết cách xử lý.
- Thay đổi thứ tự hoặc tính ổn định của danh sách nếu consumer dựa vào hành vi đó.

Thêm trường response thường được xem là mở rộng, nhưng chỉ an toàn khi consumer chấp nhận trường chưa biết. Với client generated từ schema, cần kiểm tra cấu hình deserializer và cách xử lý unknown fields.

Trường hợp thiếu dữ liệu cũng cần được mô tả rõ. `null`, trường không xuất hiện và chuỗi rỗng có thể mang ý nghĩa khác nhau. Nếu provider đổi từ trả `"middle_name": null` sang bỏ hẳn trường, consumer có thể diễn giải sai hoặc không phân biệt được dữ liệu chưa biết với dữ liệu không tồn tại.

## 5. Ngữ nghĩa API, lỗi và hành vi vận hành

Hợp đồng không chỉ nói dữ liệu có hình dạng gì mà còn nói thao tác có ý nghĩa gì.

### HTTP status và error contract

Consumer có thể dùng status code để quyết định hiển thị lỗi, thử lại, yêu cầu đăng nhập hoặc dừng thao tác. Thay đổi từ `401` sang `403`, từ `404` sang `200` với body rỗng hoặc từ lỗi đồng bộ sang `202 Accepted` có thể làm thay đổi logic client.

Error response nên có cấu trúc ổn định, ví dụ mã lỗi máy đọc được, thông điệp an toàn cho người dùng và correlation ID để tra cứu. Không nên yêu cầu consumer phân tích chuỗi thông báo tự do để quyết định hành động. Có thể bổ sung error code mới, nhưng consumer cần có nhánh xử lý mặc định cho mã chưa biết.

### Timeout, retry và idempotency

Nếu provider tăng thời gian xử lý hoặc thay đổi cách timeout, consumer có thể timeout trước khi provider hoàn tất. Retry một request ghi sau khi mất response có thể tạo tác dụng phụ trùng nếu provider đã commit.

Với thao tác có thể được retry, hợp đồng cần xác định idempotency key, thời gian lưu key, phạm vi duy nhất và cách trả kết quả khi cùng key được gửi lại. Không phải mọi method hoặc endpoint đều tự động idempotent chỉ vì client dùng HTTP method quen thuộc.

### Pagination, sorting và filtering

Thay đổi default page size, thứ tự sort, cách xử lý cursor hoặc giới hạn filter có thể khiến consumer bỏ sót hay lặp dữ liệu. Nếu pagination dựa trên offset trong một tập dữ liệu thay đổi liên tục, consumer cần biết các giới hạn nhất quán. Với cursor pagination, cấu trúc cursor nên được coi là opaque để provider có thể thay đổi nội bộ mà không buộc consumer phân tích nó.

### Rate limit và quota

Thay đổi ngưỡng rate limit hoặc header thông báo quota có thể ảnh hưởng đến tốc độ gọi API. Nếu provider bắt đầu trả `429` thường xuyên hơn, consumer cần hiểu `Retry-After` hoặc backoff phù hợp. Nên thông báo thay đổi giới hạn và tránh retry đồng loạt gây quá tải.

## 6. Thay đổi xác thực và phân quyền

API contract cũng bao gồm cách xác thực và quyền cần có. Các thay đổi sau có thể phá vỡ tích hợp:

- Đổi issuer, audience hoặc thuật toán xác minh token.
- Thêm scope bắt buộc hoặc thu hồi scope cũ.
- Đổi claim dùng để xác định tenant hoặc người dùng.
- Thay đổi thời hạn token, cách refresh hoặc certificate trust.
- Chuyển endpoint từ public sang private network hoặc yêu cầu mutual TLS.

Khi thay đổi cơ chế xác thực, provider nên hỗ trợ giai đoạn chuyển tiếp nếu rủi ro cho phép: cấp scope mới, cập nhật consumer, đo việc sử dụng credential cũ rồi mới thu hồi. Không nên giữ credential cũ vô thời hạn chỉ để duy trì tương thích; cần thời hạn deprecation và kế hoạch thu hồi có kiểm soát.

Các kiểm tra contract cần xác minh cả request hợp lệ và request thiếu quyền. Thay đổi authorization không chỉ ảnh hưởng đến việc kết nối thành công mà còn đến ranh giới dữ liệu: consumer không được truy cập tenant hoặc tài nguyên vượt phạm vi.

## 7. Cách quản lý phiên bản API

Có nhiều cách thể hiện version:

**Version trong URL:** ví dụ `/api/v1/orders` và `/api/v2/orders`. Dễ quan sát trong log, tài liệu và routing, nhưng có thể tạo nhiều endpoint cần duy trì.

**Version trong header:** consumer gửi header xác định phiên bản hoặc media type. Cách này giữ URL ổn định nhưng cần công cụ và tài liệu hỗ trợ tốt để dễ chẩn đoán.

**Version theo nội dung (media type):** dùng `Accept` hoặc `Content-Type` để phân biệt biểu diễn. Cách này phù hợp khi các phiên bản khác nhau chủ yếu ở representation, nhưng cần thống nhất cách provider và gateway xử lý.

**Không tạo version mới cho mọi thay đổi:** các mở rộng thực sự tương thích có thể được phát hành trong cùng phiên bản API, miễn là hợp đồng cho phép consumer bỏ qua phần mới và hành vi cũ được giữ nguyên.

Versioning nên phản ánh thay đổi hợp đồng có ý nghĩa, không chỉ phản ánh số lần build của service. Một API version có thể tồn tại qua nhiều release của provider. Cần có ma trận hỗ trợ ghi rõ provider release nào hỗ trợ API version nào và thời hạn duy trì.

Không có một quy tắc versioning duy nhất phù hợp cho mọi tổ chức. Điều quan trọng là consumer có thể biết mình đang gọi hợp đồng nào, provider có thể duy trì các hợp đồng cần thiết và nhóm có thể xác định thời điểm một version được phép ngừng hỗ trợ.

## 8. Deprecation và loại bỏ API cũ

Khi một endpoint hoặc trường không còn được khuyến nghị, provider nên deprecate trước khi xóa. Deprecation là thông báo rằng hợp đồng cũ sẽ ngừng được hỗ trợ theo một kế hoạch đã công bố; nó không đồng nghĩa endpoint đã bị tắt ngay lập tức.

Một quy trình deprecation có thể gồm:

1. Xác định phần hợp đồng sẽ ngừng hỗ trợ và lý do.
2. Công bố phiên bản thay thế, hướng dẫn migration và thời hạn dự kiến.
3. Đánh dấu endpoint/trường cũ là deprecated trong tài liệu và schema.
4. Theo dõi consumer nào còn gọi endpoint hoặc gửi trường cũ bằng telemetry.
5. Liên hệ các chủ sở hữu consumer đã biết và hỗ trợ chuyển đổi.
6. Xác nhận không còn traffic hợp lệ phụ thuộc hợp đồng cũ hoặc đã có ngoại lệ được phê duyệt.
7. Ngừng hỗ trợ theo lịch, theo dõi lỗi và giữ phương án phục hồi nếu cần.

Thời gian deprecation cần tính đến chu kỳ phát hành của consumer. Ứng dụng web có thể cập nhật nhanh, nhưng ứng dụng di động đã cài trên thiết bị có thể tồn tại nhiều tháng. Đối tác bên ngoài có thể cần thời gian thử nghiệm và phê duyệt riêng. Không nên xóa endpoint chỉ vì phiên bản client mới đã phát hành.

## 9. Kiểm thử hợp đồng giữa provider và consumer

Kiểm thử đơn vị của provider không chứng minh rằng consumer thực tế vẫn tương thích. Cần kiểm thử hợp đồng ở cả hai phía.

**Schema validation:** kiểm tra request và response thực tế khớp OpenAPI, JSON Schema hoặc định nghĩa hợp đồng đã công bố. Việc này phát hiện sai kiểu, thiếu trường và thay đổi schema ngoài dự kiến.

**Provider contract verification:** provider chạy các kỳ vọng được consumer công bố để xác nhận phiên bản mới vẫn đáp ứng hợp đồng của những consumer được hỗ trợ.

**Consumer-driven contract testing:** mỗi consumer mô tả request mà nó gửi và response mà nó cần. Các hợp đồng này được lưu và kiểm tra với provider trong pipeline. Cách làm giúp provider biết rõ những hành vi mà consumer phụ thuộc, thay vì dựa trên giả định.

**Integration testing:** kiểm tra giao tiếp thật giữa các thành phần, gồm authentication, timeout, error handling, pagination và các luồng nghiệp vụ quan trọng.

**Compatibility testing qua phiên bản:** chạy consumer cũ với provider mới và consumer mới với provider cũ trong các tổ hợp sẽ cùng tồn tại trong rollout hoặc thời hạn hỗ trợ.

**Negative testing:** xác minh request sai, thiếu quyền, vượt rate limit hoặc dùng giá trị chưa biết được xử lý theo hợp đồng ổn định và không làm lộ thông tin nhạy cảm.

Contract test cần được gắn với danh tính consumer và phiên bản hợp đồng. Một provider có thể phục vụ nhiều consumer với yêu cầu khác nhau; chỉ kiểm tra một client đại diện sẽ bỏ sót tích hợp ít được sử dụng nhưng vẫn còn được hỗ trợ.

## 10. Thứ tự triển khai thay đổi API an toàn

Khi provider và consumer phát hành độc lập, thứ tự thay đổi quyết định liệu hai bên có thể cùng hoạt động trong giai đoạn chuyển tiếp.

Với một trường request mới, provider thường nên được triển khai trước và chấp nhận cả request cũ lẫn request mới. Sau đó consumer mới bắt đầu gửi trường mới. Khi đã xác nhận mọi consumer cần thiết đã chuyển, provider mới có thể xem xét yêu cầu trường đó ở một API version mới hoặc giai đoạn hợp đồng tiếp theo.

Với một trường response mới, provider có thể bổ sung trường theo cách consumer cũ bỏ qua được. Consumer mới được triển khai để đọc trường mới nhưng vẫn có fallback khi provider cũ chưa gửi. Chỉ loại bỏ trường cũ sau khi tất cả consumer được hỗ trợ đã chuyển.

```mermaid
flowchart TD
    A[Document new API contract] --> B[Deploy provider accepting old and new forms]
    B --> C[Run contract verification]
    C --> D[Deploy consumers using new form]
    D --> E[Observe old and new consumer traffic]
    E --> F{Any supported consumer uses old form?}
    F -- Yes --> G[Keep compatibility and continue migration]
    G --> E
    F -- No --> H[Deprecate old form]
    H --> I[Remove old form in a planned version]
```

Với thay đổi phá vỡ tương thích, có thể tạo endpoint/API version mới để hai hợp đồng tồn tại song song. Provider cần duy trì version cũ trong thời gian consumer chuyển đổi, sau đó mới ngừng hỗ trợ theo lịch deprecation.

## 11. Ví dụ: bổ sung trường trạng thái giao hàng cho Orders API

Giả sử provider `orders-api` hiện trả response:

```json
{
  "order_id": "ord_123",
  "status": "processing"
}
```

Phiên bản mới muốn bổ sung `delivery_status` để tách trạng thái giao hàng khỏi trạng thái xử lý đơn. Thay đổi có thể được thực hiện theo các bước:

1. Provider thêm `delivery_status` dưới dạng trường tùy chọn; vẫn trả `status` với ý nghĩa cũ.
2. Consumer cũ tiếp tục đọc `status` và bỏ qua trường mới nếu parser cho phép.
3. Consumer mới đọc `delivery_status`; nếu provider chưa gửi trường này, consumer dùng fallback được định nghĩa rõ hoặc hiển thị trạng thái chưa xác định.
4. Contract test xác minh provider mới đáp ứng consumer cũ và consumer mới xử lý được response từ provider cũ.
5. Telemetry ghi nhận consumer/version nào còn sử dụng `status` và theo dõi tỷ lệ lỗi theo client.
6. Sau khi các consumer được hỗ trợ đã chuyển và thời hạn deprecation kết thúc, provider công bố kế hoạch loại bỏ `status` trong API version hoặc release phù hợp.

Nếu provider đổi trực tiếp ý nghĩa của `status` từ trạng thái xử lý đơn sang trạng thái giao hàng, consumer cũ có thể hiển thị sai dù response vẫn hợp lệ về JSON. Vì vậy, giữ trường cũ với ngữ nghĩa cũ trong giai đoạn chuyển tiếp an toàn hơn việc tái sử dụng tên trường cho một ý nghĩa khác.

## 12. Những lỗi thường gặp khi thay đổi API contract

**Chỉ kiểm tra schema, bỏ qua ngữ nghĩa:** kiểu dữ liệu không đổi nhưng đơn vị, ý nghĩa hoặc default thay đổi. Cần contract test và kiểm thử nghiệp vụ.

**Thêm trường bắt buộc mà không có giai đoạn chuyển tiếp:** consumer cũ không thể tạo request hợp lệ. Hãy thêm optional/default trước hoặc tạo API version mới.

**Giả định mọi consumer bỏ qua trường lạ:** parser nghiêm ngặt hoặc generated client có thể từ chối response mới. Cần kiểm thử client thực tế.

**Thêm enum mà không có nhánh mặc định:** consumer cũ có thể crash khi gặp giá trị mới. Consumer cần xử lý unknown value an toàn.

**Xóa endpoint ngay sau khi client mới phát hành:** thiết bị cũ và đối tác chưa cập nhật vẫn gọi API cũ. Dùng telemetry và deprecation window.

**Thay đổi error code hoặc status code âm thầm:** logic retry, đăng nhập hoặc xử lý nghiệp vụ ở consumer có thể sai. Ghi rõ error contract và kiểm thử.

**Bỏ qua authentication scope:** client kết nối được nhưng bị từ chối quyền hoặc có nguy cơ truy cập vượt phạm vi. Kiểm thử cả quyền hợp lệ và không hợp lệ.

**Không kiểm thử tổ hợp phiên bản cùng tồn tại:** provider mới và consumer cũ hoạt động riêng lẻ nhưng thất bại khi chạy cùng nhau. Xác định ma trận hỗ trợ và kiểm thử đúng tổ hợp.

## 13. Checklist trước khi phát hành thay đổi API

Trước khi triển khai provider hoặc consumer, hãy xác nhận:

- Đã xác định provider, tất cả consumer quan trọng và phiên bản còn được hỗ trợ.
- Đã ghi rõ thay đổi request, response, status code, error, auth và ngữ nghĩa nghiệp vụ.
- Đã phân loại thay đổi tương thích hay phá vỡ tương thích theo cả hai chiều cần thiết.
- Trường mới có default/fallback an toàn; trường cũ chưa bị xóa khi còn consumer sử dụng.
- Consumer xử lý được unknown fields, unknown enum và response thiếu trường theo hợp đồng.
- Timeout, retry, idempotency, pagination và rate limit không thay đổi ngoài dự kiến.
- Contract test và integration test bao phủ consumer cũ, consumer mới và provider mới.
- Thứ tự triển khai provider/consumer hỗ trợ giai đoạn cùng tồn tại.
- Versioning, deprecation notice, migration guide và thời hạn hỗ trợ đã được công bố.
- Telemetry có thể xác định consumer/version còn dùng hợp đồng cũ mà không lộ dữ liệu nhạy cảm.
- Có kế hoạch dừng rollout hoặc phục hồi nếu lỗi tương thích xuất hiện.

Thay đổi hợp đồng API an toàn đòi hỏi provider hiểu những gì consumer đang phụ thuộc và consumer hiểu những gì provider cam kết. Khi thay đổi được phân loại rõ, kiểm thử trên các tổ hợp phiên bản thực tế, triển khai theo thứ tự tương thích và deprecate có thời hạn, nhóm có thể phát hành độc lập mà vẫn duy trì giao tiếp ổn định giữa các dịch vụ và ứng dụng.
