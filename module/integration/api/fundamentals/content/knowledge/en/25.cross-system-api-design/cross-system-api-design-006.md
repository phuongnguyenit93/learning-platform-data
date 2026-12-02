# Ngăn lỗi của một phụ thuộc lan thành lỗi toàn bộ trải nghiệm

Một màn hình đặt hàng có thể gọi API tổng hợp để lấy thông tin sản phẩm, báo giá, tồn kho, địa chỉ giao hàng và sản phẩm gợi ý. Khi dịch vụ gợi ý gặp sự cố, người dùng vẫn nên xem được sản phẩm và báo giá. Nhưng nếu dịch vụ xác nhận giá hoặc quyền đặt hàng không sẵn sàng, hệ thống không được giả vờ rằng đơn đã được tạo thành công. Thiết kế API tại ranh giới nhiều hệ thống phải biết **lỗi nào có thể được cô lập**, **phần nào có thể suy giảm có kiểm soát** và **khi nào phải dừng thao tác để giữ đúng dữ liệu**.

Đây là bài học về *ngăn lỗi lan truyền* (*fault isolation*) và *suy giảm chức năng có kiểm soát* (*graceful degradation*) trong API. Phạm vi nằm ở thiết kế hợp đồng request-response, phân vai gateway/BFF/dịch vụ nghiệp vụ, timeout, retry, cache, bất đồng bộ và khả năng quan sát. Các kỹ thuật phục hồi chỉ hữu ích khi đi kèm giới hạn rõ ràng; áp dụng retry hoặc fallback thiếu kiểm soát đôi khi làm sự cố nặng hơn.

## 1. Vì sao một phụ thuộc hỏng có thể làm hỏng toàn bộ API?

Xét endpoint tổng hợp:

```http
GET /mobile/checkout-preview?sku=SKU-123&quantity=2
```

BFF lần lượt lấy dữ liệu từ ba dịch vụ:

1. **Catalog service:** tên và ảnh sản phẩm.
2. **Quote service:** tổng tiền, loại tiền và thời hạn hiệu lực của báo giá.
3. **Recommendation service:** sản phẩm có thể mua kèm.

Nếu BFF xử lý tuần tự và buộc cả ba lời gọi thành công mới trả response, chỉ cần Recommendation service timeout là toàn bộ màn hình trả `500` hoặc chờ rất lâu. Đối với người dùng, điều này khó chấp nhận: phần gợi ý chỉ là tiện ích bổ sung, không quyết định tính hợp lệ của báo giá.

Nguyên nhân thường gặp của lỗi lan truyền không chỉ là một dịch vụ bị ngừng hoạt động:

| Cơ chế lan truyền | Hậu quả |
| --- | --- |
| Một lời gọi phụ thuộc không có timeout | Request giữ kết nối, chiếm worker/connection và tích lũy hàng đợi |
| Retry từ nhiều tầng cùng lúc | Lưu lượng bị nhân lên đúng khi dịch vụ phụ thuộc đang quá tải |
| Nhiều request dùng chung một pool cho mọi dependency | Phụ thuộc chậm chiếm tài nguyên khiến những lời gọi khỏe cũng phải đợi |
| Ghép dữ liệu bằng cách bắt buộc mọi nguồn đều thành công | Dịch vụ phụ trợ hỏng kéo sập toàn bộ response |
| Cache/fallback không rõ độ mới | API trả dữ liệu cũ như dữ liệu chắc chắn đúng, gây quyết định sai |
| BFF tự xác nhận nghiệp vụ khi upstream lỗi | Có thể tạo đơn trùng, giá sai hoặc ghi nhận thanh toán sai |

Mục tiêu là thu nhỏ *blast radius*, tức phạm vi tác động của một lỗi. Một dependency lỗi nên làm hỏng tối đa những chức năng thực sự phụ thuộc vào nó, trong khi phần còn lại tiếp tục phục vụ theo hợp đồng đã cam kết.

## 2. Bước đầu tiên: phân loại phụ thuộc theo ý nghĩa nghiệp vụ

Không thể chọn fallback an toàn nếu chưa phân biệt **dữ liệu bắt buộc** và **dữ liệu tùy chọn** cho từng thao tác. Cùng một dịch vụ có thể quan trọng ở hành động này và không quan trọng ở hành động khác.

| Tác vụ/API | Phụ thuộc | Mức độ | Khi phụ thuộc lỗi |
| --- | --- | --- | --- |
| Xem chi tiết sản phẩm | Ảnh sản phẩm | Tùy chọn nếu hợp đồng cho phép | Dùng ảnh mặc định hoặc ẩn ảnh, ghi rõ trạng thái |
| Xem chi tiết sản phẩm | Thông tin tên/mã sản phẩm | Bắt buộc với response đang thiết kế | Trả lỗi phù hợp nếu không có nguồn dữ liệu đáng tin cậy |
| Xem trước thanh toán | Recommendation service | Tùy chọn | Ẩn gợi ý, không làm mất báo giá |
| Xem trước thanh toán | Quote service | Bắt buộc để hiển thị giá có thể sử dụng | Không hiển thị một giá tự suy đoán |
| Xác nhận tạo đơn | Quy tắc giá, trạng thái đơn và điều kiện bán | Bắt buộc | Từ chối hoặc chuyển sang tiến trình chờ đã định nghĩa rõ |
| Thanh toán | Kết quả từ hệ thống thanh toán | Bắt buộc để kết luận giao dịch đã hoàn tất | Giữ trạng thái chưa xác định/đang xử lý và đối soát, không báo thanh toán thành công |
| Trang quản trị tổng quan | Thống kê lượt xem gần đây | Có thể tùy chọn | Hiển thị thời điểm cập nhật và trạng thái dữ liệu tạm thiếu |

Một tiêu chí thiết kế là **hậu quả của việc dùng dữ liệu không đúng**. Ảnh hoặc gợi ý thiếu thường làm giảm trải nghiệm; giá thanh toán, quyền truy cập, tình trạng đơn hàng và kết quả thanh toán sai có thể gây sai lệch dữ liệu, tài chính hoặc bảo mật.

Nên lập *dependency map* cho từng API: những nguồn nào được gọi, dữ liệu nào là bắt buộc, dữ liệu nào có thể trả cũ, mức độ cũ cho phép, thời hạn phản hồi tối đa và hành vi khi mỗi nguồn thất bại. Đây là quyết định về hợp đồng API và nghiệp vụ, không đơn thuần là cấu hình hạ tầng.

## 3. Phân vai gateway, BFF và dịch vụ nghiệp vụ khi có sự cố

Ba lớp bảo vệ những ranh giới khác nhau:

| Lớp | Trách nhiệm phục hồi chính | Điều không nên làm |
| --- | --- | --- |
| **API gateway** | Giới hạn request đầu vào, timeout kết nối/upstream, định tuyến tới backend khỏe nếu có cơ chế phù hợp, kiểm soát chính sách edge, ghi metric/trace | Tự quyết giá, tồn kho hoặc kết luận giao dịch đã hoàn thành |
| **BFF** | Đặt ngân sách thời gian cho màn hình, gọi các dependency độc lập song song, phân biệt phần thiết yếu/phụ trợ, trả response suy giảm theo hợp đồng client | Bỏ qua lỗi nghiệp vụ bắt buộc hoặc tạo dữ liệu giả cho giao dịch |
| **Dịch vụ nghiệp vụ** | Duy trì bất biến trạng thái, idempotency, kiểm soát giao dịch, timeout/retry an toàn với downstream, quản lý workflow và cơ chế bù trừ | Dựa vào việc gateway/BFF đã kiểm tra để bỏ qua kiểm tra quyền và trạng thái |

Ví dụ đường đi cho màn hình xem trước:

```mermaid
flowchart LR
    Client["Mobile client"] --> Gateway["API gateway"]
    Gateway --> BFF["Checkout BFF"]
    BFF --> Catalog["Catalog<br/>bắt buộc"]
    BFF --> Quote["Quote<br/>bắt buộc"]
    BFF --> Reco["Recommendation<br/>tùy chọn"]
    Reco -. "timeout" .-> BFF
    Catalog --> BFF
    Quote --> BFF
    BFF --> Result["HTTP 200<br/>báo giá đầy đủ<br/>gợi ý unavailable"]
    Result --> Client
```

Nếu Quote service lỗi trong chính tình huống này, BFF không thể trả một “báo giá xác nhận” hợp lệ. Gateway không nên tự lấy giá cũ hay biến lỗi đó thành response thành công. BFF cần trả trạng thái lỗi rõ ràng cho client hoặc dùng một chế độ chỉ xem có nhãn “giá chưa khả dụng” **nếu sản phẩm đã định nghĩa riêng hợp đồng cho chế độ đó**.

## 4. Thiết kế ngân sách timeout từ ngoài vào trong

Một request HTTP không nên đợi vô hạn. Nếu client chỉ chấp nhận tối đa khoảng một giây, mọi hop bên trong phải dùng một phần nhỏ hơn thời gian còn lại để vẫn đủ thời gian tạo response.

Ví dụ ngân sách **minh họa**, tính từ lúc gateway nhận request:

| Thành phần | Giới hạn đề xuất trong ví dụ | Ý nghĩa |
| --- | ---: | --- |
| Toàn bộ request tại gateway | 1.000 ms | Thời hạn từ góc nhìn điểm vào |
| BFF cho toàn bộ phần xử lý nội bộ | Tối đa 800 ms | Chừa thời gian mạng, mã hóa response và overhead |
| Catalog | Tối đa 300 ms | Lời gọi quan trọng |
| Quote | Tối đa 450 ms | Lời gọi quan trọng |
| Recommendation | Tối đa 120 ms | Phụ trợ; hết giờ thì bỏ gợi ý |

Các lời gọi độc lập nên chạy **song song**, nên không cộng 300 + 450 + 120 ms thành thời gian chờ bắt buộc. Tuy vậy, thời gian mạng, scheduling, xử lý dữ liệu và các hop khác vẫn phải được tính vào ngân sách tổng.

Nguyên tắc vận hành:

- Đặt **deadline tổng** và **timeout từng dependency**. Timeout con không vượt thời gian còn lại của request cha; nếu còn 90 ms thì không bắt đầu lời gọi được phép chạy 450 ms.
- Truyền tín hiệu hủy khi request đã hết hạn hoặc client ngắt kết nối, nếu HTTP client/SDK hỗ trợ. Không tiếp tục chiếm connection để hoàn tất lời gọi mà không ai còn chờ kết quả, trừ tác vụ nghiệp vụ đã được tiếp nhận và cần chạy độc lập.
- Đặt giới hạn cho cả thời gian kết nối lẫn đọc response khi thư viện cho phép; “timeout kết nối” riêng không bảo vệ khỏi backend kết nối được nhưng trả dữ liệu cực chậm.
- Chọn ngưỡng dựa trên phân phối độ trễ, mục tiêu phục vụ và tính chất dependency. Ngưỡng quá thấp có thể tự tạo lỗi giả; quá cao có thể tích lũy request.

**Lưu ý:** Timeout không đồng nghĩa thao tác bên ngoài chưa xảy ra. Nếu request tạo đơn hoặc thanh toán hết giờ trong lúc backend vẫn đang xử lý, client không thể suy ra rằng đơn chắc chắn chưa được tạo. Cần idempotency, mã theo dõi và truy vấn trạng thái trước khi thử lại.

## 5. Cô lập tài nguyên: bulkhead và circuit breaker

### Bulkhead: giới hạn ảnh hưởng của một dependency chậm

*Bulkhead* mượn ý tưởng khoang kín trên tàu: nếu một khoang gặp sự cố, các khoang khác vẫn hoạt động. Trong API, có thể giới hạn số lời gọi đồng thời hoặc hàng đợi của từng dependency.

Ví dụ BFF chỉ cho phép tối đa 20 lời gọi đang chạy tới Recommendation service. Khi vượt ngưỡng, BFF nhanh chóng bỏ phần gợi ý hoặc đưa ra quyết định có kiểm soát, thay vì để 200 request chiếm mọi connection của tiến trình. Các lời gọi Catalog và Quote sử dụng ngân sách tài nguyên độc lập, tránh bị gợi ý chậm gây tắc.

Bulkhead có thể là semaphore, connection pool riêng, queue riêng hoặc giới hạn concurrency cấp client. Giới hạn phải đi kèm hành vi khi đầy: lỗi ngay, fallback hay hàng đợi có deadline. Một hàng đợi vô hạn chỉ chuyển vấn đề từ connection sang bộ nhớ và độ trễ.

### Circuit breaker: dừng gọi lặp lại một dependency đang lỗi

*Circuit breaker* theo dõi lỗi hoặc timeout và tạm thời ngăn lời gọi tới một dependency có dấu hiệu mất khả năng phục vụ. Mô hình phổ biến:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Vượt ngưỡng lỗi trong cửa sổ đo
    Open --> HalfOpen: Hết thời gian tạm ngắt
    HalfOpen --> Closed: Probe thành công đủ điều kiện
    HalfOpen --> Open: Probe tiếp tục lỗi
```

- **Closed:** cho request đi qua, đo lỗi và độ trễ.
- **Open:** từ chối nhanh hoặc dùng fallback, tránh tiếp tục dồn tải lên dependency đang lỗi.
- **Half-open:** cho một số request thử có giới hạn để đánh giá khả năng phục hồi.

Không nên mở mạch chỉ vì một lỗi đơn lẻ. Cần cửa sổ đủ mẫu, tiêu chí lỗi rõ ràng và ngưỡng phù hợp. Một lỗi nghiệp vụ hợp lệ như `400 Validation Failed` hay `409 Conflict` thường không phải bằng chứng backend mất khả năng phục vụ; nếu ghi cả chúng vào tỷ lệ lỗi để mở mạch, breaker sẽ tự chặn các request bình thường.

Circuit breaker bảo vệ tài nguyên nhưng không thay thế timeout, bulkhead, rate limiting hoặc cơ chế kiểm soát tải. Khi mạch mở đối với dịch vụ **bắt buộc**, API vẫn phải trả lỗi rõ ràng; breaker không tạo ra quyền đoán dữ liệu nghiệp vụ.

## 6. Retry phải có ngân sách, có điều kiện và không nhân bão lỗi

Retry có thể xử lý lỗi tạm thời như reset kết nối hoặc `503` ngắn hạn. Nhưng khi gateway, BFF và service đều retry ba lần, một request người dùng có thể biến thành nhiều lời gọi tới hệ thống đang quá tải.

Ví dụ có ba tầng, mỗi tầng cho tối đa ba **lần thử** (gồm lần đầu): về lý thuyết đường gọi có thể khuếch đại đến `3 × 3 × 3 = 27` lần gửi tới dependency ở tầng sâu nhất. Con số minh họa này phụ thuộc cách các tầng lồng nhau, nhưng cho thấy vì sao cần điều phối chính sách retry.

Thiết kế retry an toàn:

1. **Chỉ retry lỗi có khả năng phục hồi.** Timeout kết nối, lỗi mạng tạm thời hoặc `503` có thể là ứng viên. Không retry tự động lỗi validation, dữ liệu sai, thiếu quyền hoặc xung đột nghiệp vụ cố định.
2. **Xác định tính idempotent của thao tác.** `GET` đọc dữ liệu thường phù hợp để thử lại nếu không có tác dụng phụ. `POST` tạo đơn chỉ có thể retry an toàn khi phía phục vụ thực thi cơ chế idempotency đủ mạnh; chỉ gửi một header `Idempotency-Key` là chưa đủ.
3. **Đặt tổng số lần thử nhỏ và giới hạn theo deadline.** Không bắt đầu lượt retry nếu thời gian còn lại không đủ để có ý nghĩa.
4. **Dùng exponential backoff với jitter** để tránh hàng loạt client cùng thử lại một thời điểm. Tôn trọng `Retry-After` khi header này được hỗ trợ và phù hợp với ngân sách của client.
5. **Có retry budget cấp hệ thống.** Khi backend đang lỗi hàng loạt, cần giới hạn số request retry thêm vào so với lưu lượng bình thường.
6. **Tránh retry ở mọi lớp.** Quyết định tầng nào sở hữu retry cho một hop; tầng khác thường chỉ truyền lỗi có ngữ nghĩa rõ ràng.

Đối với `429 Too Many Requests`, client có thể thử lại sau thời gian được chỉ dẫn nếu thao tác phù hợp, còn thời hạn và quota cho phép. Không biến mọi `429` thành vòng lặp tức thì.

## 7. Hợp đồng response khi chỉ một phần trải nghiệm còn hoạt động

Một kỹ thuật hữu ích là *partial response*: API trả dữ liệu đã có và cho biết phần nào không sẵn sàng. Thiết kế này phù hợp với thông tin **không bắt buộc** trong thao tác đọc, ví dụ gợi ý, ảnh bổ sung hoặc thống kê trang chủ. Client phải biết cách phân biệt **không có dữ liệu hợp lệ** và **không thể lấy được dữ liệu**.

Ví dụ khi Recommendation service timeout:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
```

```json
{
  "product": {
    "sku": "SKU-123",
    "name": "Bình giữ nhiệt"
  },
  "quote": {
    "quoteId": "quote-908",
    "totalAmount": 380000,
    "currency": "VND",
    "expiresAt": "2026-11-27T14:30:00Z"
  },
  "sections": {
    "recommendations": {
      "state": "unavailable",
      "items": null
    }
  },
  "completeness": "partial"
}
```

Trong hợp đồng này, `items: []` với `state: "ready"` có nghĩa dịch vụ đã trả kết quả hợp lệ nhưng không có gợi ý. `state: "unavailable"` có nghĩa phần gợi ý không thể được tải. Client có thể ẩn khối gợi ý hoặc hiển thị thông báo nhẹ mà không chặn màn hình. Không nên đưa stack trace, hostname nội bộ hay chi tiết nhạy cảm của lỗi upstream vào response.

**Vì sao HTTP 200 vẫn có thể phù hợp?** Nếu mục đích endpoint là cung cấp một màn hình xem trước có phần gợi ý tùy chọn, request đã thực hiện thành công theo **hợp đồng trả dữ liệu có thể suy giảm**, và `200 OK` có thể là lựa chọn hợp lý. Phải mô tả trạng thái partial trong schema/OpenAPI, tài liệu client và kiểm thử hợp đồng. Không mặc nhiên dùng `206 Partial Content`: trong HTTP, `206` dành cho phản hồi một hoặc nhiều dải byte theo yêu cầu `Range`, không phải quy ước chung cho dữ liệu tổng hợp bị thiếu.

Nếu Quote service là thành phần bắt buộc và không có giá đáng tin cậy, endpoint phải thất bại có kiểm soát. Ví dụ:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 5
```

```json
{
  "type": "https://api.example.test/problems/quote-unavailable",
  "title": "Báo giá tạm thời không khả dụng",
  "status": 503,
  "code": "QUOTE_UNAVAILABLE",
  "traceId": "7d5f02a1"
}
```

`503` phù hợp khi dịch vụ tổng hợp không thể phục vụ tạm thời; `504 Gateway Timeout` có thể phù hợp khi thành phần đóng vai trò gateway/proxy hết thời gian chờ upstream. Mã HTTP phải phản ánh **ngữ nghĩa lỗi thực tế** và hợp đồng API, không áp đặt mọi timeout thành `500` hoặc mọi tình huống thành `200`. `Retry-After` chỉ nên có khi máy chủ có cơ sở để đề nghị thời điểm thử lại; giá trị 5 giây ở trên chỉ minh họa.

### Những fallback không được phép làm sai nghiệp vụ

- Hiển thị ảnh placeholder: thường an toàn nếu UI phân biệt với ảnh thật.
- Dùng bài viết hướng dẫn đã cache: có thể phù hợp khi có giới hạn độ cũ.
- Dùng giá cũ làm **giá thanh toán được cam kết**: không an toàn nếu chưa được dịch vụ định giá xác nhận lại.
- Coi dịch vụ thanh toán timeout là “đã thanh toán”: không an toàn; trạng thái có thể chưa biết.
- Bỏ qua kiểm tra quyền truy cập khi IAM/authorization service lỗi: không an toàn; phải từ chối hoặc dùng chính sách đã được thiết kế và phê duyệt cụ thể.

Không dùng cơ chế “fail open” cho quyết định bảo mật hay bất biến nghiệp vụ chỉ để cải thiện tỷ lệ trả `200`.

## 8. Ví dụ triển khai BFF: song song, deadline và kết quả suy giảm

Đoạn TypeScript sau minh họa endpoint tổng hợp thông tin sản phẩm, báo giá và gợi ý. Đây là **mã minh họa**: `catalogClient`, `quoteClient`, `recommendationClient` là các adapter HTTP của ứng dụng, cần được cài đặt để truyền `AbortSignal` xuống kết nối thực và không vô hạn hàng đợi. Ví dụ giả định runtime hỗ trợ `AbortSignal.timeout()` và `AbortSignal.any()`.

```typescript
type Product = { sku: string; name: string };
type Quote = {
  quoteId: string;
  totalAmount: number;
  currency: string;
  expiresAt: string;
};
type Recommendation = { sku: string; name: string };

async function withinDeadline<T>(
  call: (signal: AbortSignal) => Promise<T>,
  requestSignal: AbortSignal,
  timeoutMs: number
): Promise<T> {
  const signal = AbortSignal.any([
    requestSignal,
    AbortSignal.timeout(timeoutMs)
  ]);
  return call(signal);
}

async function checkoutPreview(
  sku: string,
  quantity: number,
  requestSignal: AbortSignal
) {
  // Các lời gọi độc lập chạy song song.
  const [productResult, quoteResult, recommendationResult] =
    await Promise.allSettled([
      withinDeadline(
        signal => catalogClient.getProduct(sku, { signal }),
        requestSignal, 300
      ) as Promise<Product>,
      withinDeadline(
        signal => quoteClient.getQuote(sku, quantity, { signal }),
        requestSignal, 450
      ) as Promise<Quote>,
      withinDeadline(
        signal => recommendationClient.getBySku(sku, { signal }),
        requestSignal, 120
      ) as Promise<Recommendation[]>
    ]);

  // Hai nguồn này bắt buộc cho hợp đồng xem trước đang xét.
  if (productResult.status !== "fulfilled" ||
      quoteResult.status !== "fulfilled") {
    return {
      status: 503,
      body: {
        code: "CHECKOUT_PREVIEW_UNAVAILABLE",
        message: "Không thể tải thông tin thanh toán lúc này"
      }
    };
  }

  // Gợi ý lỗi chỉ làm suy giảm một khối giao diện.
  const recommendationsReady =
    recommendationResult.status === "fulfilled";

  return {
    status: 200,
    body: {
      product: productResult.value,
      quote: quoteResult.value,
      sections: {
        recommendations: recommendationsReady
          ? { state: "ready", items: recommendationResult.value }
          : { state: "unavailable", items: null }
      },
      completeness: recommendationsReady ? "complete" : "partial"
    }
  };
}
```

Điểm cốt lõi của ví dụ:

- Lời gọi gợi ý chỉ được chờ tối đa 120 ms; lỗi gợi ý không chặn báo giá.
- Hai dependency bắt buộc vẫn phải thành công; chỉ trả `200` khi có dữ liệu cần thiết.
- Response phân biệt kết quả hợp lệ không có gợi ý với lỗi tải gợi ý.
- Timeout cần thực sự được HTTP client tuân thủ. Chỉ đặt thời gian trên một `Promise` mà không thể hủy request nền vẫn có thể làm rò tài nguyên.

Trong triển khai production, **ngân sách 300/450/120 ms phải được cắt theo deadline còn lại** của request BFF; có thể thêm bảo vệ cho toàn bộ handler và dừng khởi tạo công việc mới khi hết hạn. Cần giới hạn concurrency theo từng dependency, kiểm soát lỗi/timeout theo loại, truyền trace context và quyết định retry bên trong adapter. Ví dụ không minh họa hệ thống quota, bộ ngắt mạch và bảo mật đầu vào; các phần đó vẫn bắt buộc thiết kế ở lớp phù hợp.

Một lựa chọn tinh giản khác là không gọi Recommendation service nếu client đang trên kết nối kém hoặc ngân sách phản hồi còn rất ít, miễn hợp đồng mobile cho phép thiếu phần đó. Đây là *tối ưu phục vụ trải nghiệm*, không phải thay đổi kết quả nghiệp vụ.

## 9. Dữ liệu cũ, cache và bất đồng bộ: chỉ dùng khi có hợp đồng rõ

### Cache và stale data

Cache có thể giúp API tiếp tục phục vụ khi dependency lỗi, nhưng cần quy định:

- **Được cache dữ liệu gì?** Nội dung công khai, ảnh và một số metadata có thể phù hợp; token, thông tin cá nhân hoặc giá giao dịch có yêu cầu chặt chẽ hơn.
- **Cache theo ai?** Với dữ liệu riêng tài khoản/tenant, phải phân vùng bằng danh tính hoặc quyền phù hợp để tránh lộ dữ liệu người khác.
- **Dữ liệu được cũ tối đa bao lâu?** Xác định TTL, giới hạn dùng stale và cách hiển thị thời điểm cập nhật.
- **Nếu không có dữ liệu trong cache thì sao?** Phải có đường trả lỗi; fallback không thể dựa vào một cache chắc chắn tồn tại.
- **Khi nào cache phải bị vô hiệu?** Đổi giá, đổi quyền, hủy đơn, hết hạn báo giá hay cập nhật nội dung quan trọng.

Ví dụ, trang tin có thể hiển thị danh sách đã lưu với ghi chú “cập nhật lúc 10:30” khi backend tin tức tạm lỗi. Với endpoint `POST /orders`, cache báo giá cũ không đủ để xác nhận giá cuối cùng: Order service phải kiểm tra điều kiện hiện hành hoặc quote có hiệu lực theo hợp đồng.

HTTP có các chỉ thị như `stale-while-revalidate` và `stale-if-error` trong bối cảnh cache phù hợp, nhưng không nên giả định mọi gateway, CDN hay client hỗ trợ đồng nhất. Cache dùng chung phải đặc biệt thận trọng với dữ liệu đã xác thực và header điều khiển cache.

### Chuyển thao tác dài sang xử lý bất đồng bộ

Một tác vụ như xuất báo cáo, đồng bộ ERP hoặc xử lý hàng loạt có thể mất nhiều phút. Nếu bắt người gọi giữ request HTTP mở cho đến khi dependency cuối cùng xong, rủi ro timeout và retry tăng cao. Có thể thiết kế API tiếp nhận công việc:

```http
POST /exports
Idempotency-Key: export-2026-11-27-001
Content-Type: application/json

{"format":"csv","period":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Location: /exports/jobs/job-127
Content-Type: application/json

{"jobId":"job-127","state":"queued"}
```

Client kiểm tra `GET /exports/jobs/job-127` để biết `queued`, `running`, `completed` hoặc `failed`. Chỉ trả `202 Accepted` sau khi hệ thống đã **lưu hoặc tiếp nhận bền vững** công việc theo cam kết, tránh tình huống nói “đã nhận” nhưng message mất khi tiến trình khởi động lại. Thời hạn lưu kết quả, retry job, dead-letter queue và lỗi không thể phục hồi cần được mô tả trong hợp đồng.

Thiết kế bất đồng bộ không mặc nhiên tạo giao dịch nguyên tử giữa nhiều hệ thống. Với workflow đặt hàng/thanh toán, dịch vụ nghiệp vụ phải xác định trạng thái trung gian, idempotency, đối soát và hành động bù trừ nếu bước sau thất bại.

## 10. Quan sát đúng: thành công HTTP không đồng nghĩa mọi dependency đều khỏe

Khi BFF trả `200` với `completeness="partial"`, bảng điều khiển chỉ đo tỷ lệ `5xx` sẽ không nhìn thấy sự suy giảm của Recommendation service. Vì vậy cần đo song song **tính sẵn sàng của endpoint** và **chất lượng các thành phần trải nghiệm**.

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| Request rate, latency, tỷ lệ HTTP `5xx` theo route | Endpoint có đang phục vụ đúng cam kết chung không? |
| `api_partial_responses_total` | Bao nhiêu request thành công nhưng thiếu phần tùy chọn? |
| `dependency_requests_total{dependency,outcome}` | Dependency nào đang trả thành công, timeout, lỗi hay bị chặn bởi circuit breaker? |
| `dependency_duration_seconds` | Phân phối độ trễ của từng phụ thuộc thay đổi ra sao? |
| `fallback_activated_total{component,reason}` | Fallback nào được kích hoạt, vì timeout, lỗi hay bị giới hạn concurrency? |
| Số request chờ, số lời gọi đồng thời, trạng thái breaker | Hệ thống có đang tiến tới quá tải hoặc từ chối nhanh không? |
| Tỷ lệ báo giá hợp lệ, tỷ lệ tạo đơn thành công, số thao tác `pending` | Người dùng có hoàn thành được thao tác quan trọng không? |

Các tên metric chỉ là ví dụ. Label như `route`, `dependency`, `outcome`, `component` cần lấy từ danh mục được quản lý. Không gắn `order_id`, `client_id` hoặc `trace_id` vào metric để tránh cardinality tăng vô hạn; dùng trace/log có kiểm soát truy cập khi cần tìm một request cụ thể.

Một trace tốt thể hiện mỗi lời gọi từ BFF đến dependency, thời gian chờ, timeout, retry và quyết định fallback:

```text
GET /mobile/checkout-preview         460 ms    HTTP 200 (partial)
  ├─ Catalog.getProduct               72 ms    OK
  ├─ Quote.getQuote                  410 ms    OK
  └─ Recommendation.getBySku         120 ms    TIMEOUT -> fallback
```

Số liệu minh họa giúp người vận hành phân biệt “request trả thành công” với “chất lượng trải nghiệm đang giảm”. Có thể định nghĩa SLI/SLO riêng cho thời gian tải màn hình, độ đầy đủ của các khối tùy chọn và tỷ lệ hoàn thành thao tác nghiệp vụ. Cần tránh biến mọi lỗi gợi ý thành cảnh báo khẩn cấp cấp thanh toán, nhưng cũng không để fallback xảy ra kéo dài mà không ai biết.

## 11. Kịch bản kiểm thử ngăn lỗi lan truyền

Trước khi công bố endpoint nhiều phụ thuộc, thử các tình huống có kiểm soát trong môi trường phù hợp:

| Kịch bản đưa vào hệ thống | Hành vi mong đợi | Bằng chứng cần đo |
| --- | --- | --- |
| Recommendation timeout | API xem trước vẫn trả đủ sản phẩm/báo giá; phần gợi ý đánh dấu unavailable | HTTP `200` theo hợp đồng, `partial` tăng, thời gian vẫn trong ngân sách |
| Quote service lỗi | Không hiển thị giá giả hoặc cho phép xác nhận đơn dựa trên giá chưa kiểm chứng | Lỗi có mã ổn định, không phát sinh đơn sai |
| Recommendation chậm và có nhiều request đồng thời | Resource pool cho Catalog/Quote không bị chiếm hết | Concurrency giới hạn, hàng đợi hữu hạn, p95 các tuyến quan trọng không tăng mất kiểm soát |
| Gateway và BFF có retry không điều phối | Phát hiện khuếch đại tải để điều chỉnh một điểm retry | Số lượt thử mỗi request và lưu lượng tại downstream |
| Client ngắt kết nối hoặc deadline hết | Những lời gọi có thể hủy được chấm dứt | Số tác vụ bỏ dở và connection không tăng kéo dài |
| Gửi lại `POST` sau timeout mơ hồ | Không tạo hai đơn hoặc hai lần thanh toán | Idempotency và đối soát trạng thái |
| Cache chứa dữ liệu vượt độ mới cho phép | Không dùng dữ liệu cũ để xác nhận giao dịch | Kết quả lỗi/không khả dụng đúng hợp đồng |
| Dependency phục hồi | Circuit breaker mở lại có kiểm soát, lưu lượng tăng dần | Probe half-open và metric lỗi trở về bình thường |

Kiểm thử không chỉ xem mã HTTP; cần quan sát thời gian phản hồi, tài nguyên hệ thống, số lượt gọi sâu và tính nhất quán dữ liệu. Một API “chưa bị lỗi 500” nhưng tạo đơn trùng hoặc trả sai giá vẫn là thất bại nghiêm trọng.

## 12. Quy trình ra quyết định khi thiết kế endpoint tổng hợp

Khi chuẩn bị xây API hoặc bổ sung một dependency mới, nhóm kỹ thuật có thể đi theo trình tự:

1. **Liệt kê thành phần của trải nghiệm.** Dữ liệu nào người dùng phải có để hoàn thành tác vụ, dữ liệu nào có thể ẩn hoặc trả muộn?
2. **Đặt ranh giới sở hữu.** Gateway quản lý chính sách giao tiếp, BFF tổng hợp trải nghiệm, dịch vụ nghiệp vụ xác thực điều kiện và sở hữu trạng thái.
3. **Xác định hợp đồng suy giảm.** Với từng phần tùy chọn, ghi rõ `ready`, `unavailable`, `stale` (nếu có), giới hạn độ mới và khả năng hiển thị trên client.
4. **Thiết lập thời hạn và giới hạn tài nguyên.** Deadline tổng, timeout từng hop, concurrency pool, circuit breaker và chính sách retry có ngân sách.
5. **Bảo vệ dữ liệu và thao tác thay đổi trạng thái.** Bảo đảm kiểm tra quyền, idempotency, trạng thái giao dịch, đối soát và không báo thành công khi còn mơ hồ.
6. **Công bố hợp đồng và đo chất lượng.** Viết schema/OpenAPI, ví dụ lỗi, metric partial/fallback, trace; kiểm thử timeout, quá tải và phục hồi.

**Ghi nhớ:** Ngăn một lỗi phụ thuộc lan thành lỗi toàn bộ trải nghiệm không có nghĩa là luôn cố trả `200 OK`. Với dữ liệu phụ trợ, hệ thống có thể suy giảm minh bạch để người dùng tiếp tục công việc. Với giá, quyền, đơn hàng và thanh toán, hệ thống phải bảo toàn tính đúng đắn, kể cả khi cần báo lỗi hoặc xử lý bất đồng bộ. Ranh giới API tốt làm rõ những gì còn dùng được, những gì chưa chắc chắn và ai chịu trách nhiệm khôi phục từng phần.
