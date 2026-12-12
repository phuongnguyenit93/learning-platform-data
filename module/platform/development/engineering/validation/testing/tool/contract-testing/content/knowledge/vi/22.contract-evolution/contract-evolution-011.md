# Thứ tự triển khai consumer và provider trong thay đổi phối hợp

Khi consumer và provider cùng cần thay đổi một hợp đồng, thứ tự triển khai quyết định liệu hệ thống có hoạt động trong giai đoạn chuyển tiếp hay không. Nếu `checkout-service` bắt đầu gửi một header mới trước khi `pricing-service` biết cách xử lý header đó, request có thể bị từ chối hoặc tính giá sai. Nếu provider bỏ một field response trước khi consumer ngừng đọc field đó, consumer cũ có thể lỗi ngay sau deployment.

Không có quy tắc tuyệt đối rằng **luôn deploy provider trước** hoặc **luôn deploy consumer trước**. Thứ tự an toàn phụ thuộc vào khả năng tương thích giữa các phiên bản cũ và mới, đường giao tiếp, rollout strategy và việc hai phiên bản có thể chạy đồng thời hay không.

Bài thuộc chương **Tiến hóa hợp đồng** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Nội dung tập trung vào contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract; cách lập ma trận tương thích, triển khai expand–migrate–contract, kiểm tra version bằng CI/CD, xử lý rolling deployment và điều phối thay đổi đồng thời ở HTTP API hoặc message schema.

**Nguyên tắc quyết định:** trước khi chọn thứ tự rollout, phải chứng minh các cặp consumer/provider có thể cùng tồn tại trong từng giai đoạn đều tương thích. Nếu không thể làm cho chúng tương thích đồng thời, cần một cơ chế điều phối khác như version endpoint/topic riêng, feature flag, traffic routing hoặc maintenance window có kiểm soát.

## 1. Vì sao thứ tự triển khai quan trọng?

Một hệ thống phân tán thường không deploy mọi service cùng một thời điểm. Trong rolling deployment:

- Một số replica consumer vẫn chạy phiên bản cũ.
- Một số replica consumer đã chạy phiên bản mới.
- Provider có thể cũng đang ở trạng thái trộn cũ/mới.
- Message đã được publish trước deployment có thể còn nằm trong queue/topic.
- Retry, delayed jobs và scheduled tasks có thể phát request/message từ code cũ sau khi deployment hoàn tất.

Vì vậy, dù cuối cùng mọi service đều chạy phiên bản mới, **các cặp phiên bản trung gian** vẫn phải được xem xét.

Ví dụ thay đổi API:

- Consumer C1 gửi request cũ và đọc response cũ.
- Consumer C2 gửi request mới và đọc response mới.
- Provider P1 chỉ hỗ trợ contract cũ.
- Provider P2 hỗ trợ contract mới.

Bốn cặp có thể xuất hiện:

| Consumer | Provider | Ý nghĩa |
|---|---|---|
| C1 | P1 | Baseline cũ |
| C1 | P2 | Consumer cũ gặp provider mới |
| C2 | P1 | Consumer mới gặp provider cũ |
| C2 | P2 | Trạng thái mới cuối cùng |

Chỉ kiểm tra C1/P1 và C2/P2 là chưa đủ nếu rollout có thể tạo ra C1/P2 hoặc C2/P1.

## 2. Ma trận bốn cặp là cơ sở chọn thứ tự

Ký hiệu:

- **C1:** consumer cũ.
- **C2:** consumer mới.
- **P1:** provider cũ.
- **P2:** provider mới.

```mermaid
flowchart TD
    C1[Consumer C1 cũ] --> P1[Provider P1 cũ]
    C1 --> P2[Provider P2 mới]
    C2[Consumer C2 mới] --> P1
    C2 --> P2
    P1 --> M[Ma trận compatibility]
    P2 --> M
```

Trước deployment, xác định từng cặp:

| Cặp | Câu hỏi cần trả lời |
|---|---|
| C1/P1 | Baseline hiện tại còn hoạt động không? |
| C1/P2 | Provider mới có tiếp tục hỗ trợ consumer cũ không? |
| C2/P1 | Consumer mới có hoạt động với provider cũ không? |
| C2/P2 | Hai phiên bản mới có đáp ứng contract mới không? |

Nếu cả bốn cặp đều tương thích, có thể rollout theo nhiều thứ tự linh hoạt hơn. Nếu chỉ C1/P2 tương thích nhưng C2/P1 không tương thích, thường phải **deploy provider trước**. Nếu chỉ C2/P1 tương thích nhưng C1/P2 không tương thích, thường phải **deploy consumer trước**. Nếu cả hai cặp chéo đều không tương thích, rolling deployment thông thường không an toàn; cần mở rộng giao diện, tách version hoặc điều phối traffic.

### 2.1. Không phải lúc nào cũng cần cả bốn cặp

Nếu kiến trúc và orchestration bảo đảm một số cặp không thể xuất hiện, có thể không cần hỗ trợ chúng. Ví dụ consumer mới chỉ được bật traffic sau khi provider mới đã healthy và routing không gửi request tới provider cũ. Tuy nhiên, phải có cơ chế thực thi và bằng chứng vận hành cho điều kiện đó.

Không được bỏ cặp C1/P2 chỉ vì dự kiến “provider deploy rất nhanh”. Trong rolling deployment, C1 có thể vẫn gọi P2 cho tới khi mọi consumer replica cũ đã dừng.

## 3. Phân biệt chiều request và response

Một HTTP interaction có hai chiều dữ liệu:

- **Request:** consumer ghi/gửi, provider đọc.
- **Response:** provider ghi/trả, consumer đọc.

Một thay đổi có thể tương thích theo chiều này nhưng phá chiều kia.

Giả sử consumer mới thêm request header `X-Market: VN`, provider mới đọc header đó. Đồng thời provider mới thêm response field `expiresAt`.

Cặp C2/P1 có thể fail vì P1 không hiểu header mới. Cặp C1/P2 có thể vẫn hoạt động nếu P2 cho phép thiếu header và response field mới được C1 bỏ qua. Vì thế phải đánh giá riêng:

| Hướng | Câu hỏi |
|---|---|
| Request cũ → provider mới | P2 có tiếp tục chấp nhận request do C1 tạo không? |
| Request mới → provider cũ | P1 có chấp nhận request do C2 tạo không? |
| Response cũ → consumer mới | C2 có đọc được response do P1 trả không? |
| Response mới → consumer cũ | C1 có đọc được response do P2 trả không? |

Đối với message, thay thế tương ứng là producer phát payload và consumer deserialize/handle payload.

## 4. Khi nào nên triển khai provider trước?

Provider-first thường phù hợp khi **provider mới có thể hỗ trợ cả consumer cũ lẫn consumer mới**, còn consumer mới cần một khả năng chỉ có provider mới.

Ví dụ consumer mới muốn gửi `X-Market` để chọn thị trường, nhưng consumer cũ không gửi header đó. Provider mới có thể dùng default cũ khi header vắng mặt:

```java
@GetMapping("/v1/quotes")
QuoteResponse quote(
        @RequestParam String sku,
        @RequestHeader(
            name = "X-Market",
            required = false
        ) String market) {

    String effectiveMarket =
        market == null ? "VN" : market;

    return pricingService.quote(sku, effectiveMarket);
}
```

Ví dụ rút gọn minh họa optional header; endpoint production có thể dùng POST/body và validation riêng.

Trình tự:

1. P2 được triển khai và vẫn xử lý request cũ không có `X-Market`.
2. C1 tiếp tục hoạt động với P2.
3. C2 được triển khai và bắt đầu gửi `X-Market`.
4. Sau khi C1 không còn cần hỗ trợ, có thể lên kế hoạch loại bỏ fallback ở một release sau.

Provider-first phù hợp khi P2 **mở rộng khả năng** mà không phá request/response cũ.

### 4.1. Điều kiện để provider-first an toàn

- P2 vẫn chấp nhận request cũ.
- P2 vẫn trả response mà C1 có thể đọc.
- Database migration tương thích với P1/C1 nếu chúng cùng tồn tại.
- Feature mới có default an toàn khi consumer chưa gửi dữ liệu mới.
- Pact/SCC tests chứng minh C1/P2 và C2/P2 theo các interactions cần thiết.
- Provider deployment được record trước khi consumer mới được phép rollout.

### 4.2. Ví dụ provider-first không an toàn

Nếu P2 bắt buộc header `X-Market` và trả `400` khi header thiếu, C1 sẽ fail. Chỉ deploy P2 trước C2 không an toàn.

Cách sửa là triển khai P2 ở chế độ tolerant trước: cho phép thiếu header, sau đó C2 bắt đầu gửi. Nếu không thể hỗ trợ cả hai dạng, cần endpoint version mới hoặc cơ chế traffic routing.

## 5. Khi nào nên triển khai consumer trước?

Consumer-first phù hợp khi **consumer mới có thể tiếp tục hoạt động với provider cũ**, trong khi provider mới sau đó sẽ tận dụng khả năng mới của consumer.

Ví dụ P2 sẽ thêm response field `expiresAt`, nhưng C2 được thiết kế đọc field này theo kiểu optional và fallback khi P1 chưa trả:

```java
record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency,
    Instant expiresAt
) {}

Duration remaining(QuoteResponse quote) {
    if (quote.expiresAt() == null) {
        return Duration.ZERO; // fallback theo nghiệp vụ đã thống nhất
    }

    return Duration.between(
        Instant.now(),
        quote.expiresAt()
    );
}
```

Fallback ở ví dụ chỉ hợp lệ nếu domain quy định rõ `null` có nghĩa gì. Không được tự gán `Duration.ZERO` nếu nghiệp vụ cần phân biệt “không hết hạn” và “provider chưa gửi field”.

Trình tự:

1. C2 được triển khai nhưng vẫn xử lý response cũ từ P1.
2. P2 được triển khai và bắt đầu trả `expiresAt`.
3. C2 tận dụng field mới khi có.
4. Sau khi provider mới đã được xác minh và deployed, có thể xem xét làm field bắt buộc trong consumer version tiếp theo nếu cần.

### 5.1. Điều kiện để consumer-first an toàn

- C2 đọc được response do P1 trả.
- C2 không gửi request mà P1 chưa hiểu.
- C2 xử lý được cả trường hợp field mới absent/null.
- C2 có thể duy trì semantics nghiệp vụ đúng khi provider chưa nâng cấp.
- Pact/SCC tests chứng minh C2/P1 và C2/P2.
- Không có side effect mới khiến provider cũ bị gọi theo giao thức không hỗ trợ.

### 5.2. Consumer-first không có nghĩa consumer được phép đoán

Nếu C2 cần một giá trị mới để tính giá chính xác và P1 không thể cung cấp, fallback có thể tạo kết quả sai. Khi đó C2 chưa thực sự tương thích với P1; phải giữ feature tắt cho tới khi P2 sẵn sàng hoặc dùng routing/endpoint version riêng.

## 6. Khi nào không thể dùng rolling deployment đơn giản?

Có ba trường hợp:

1. C1/P2 không tương thích.
2. C2/P1 không tương thích.
3. Cả hai cặp chéo đều không tương thích.

Nếu cả C1/P2 và C2/P1 đều fail, thứ tự deploy đơn thuần không giải quyết được. Ví dụ:

- P2 chỉ chấp nhận request mới.
- C2 chỉ đọc response mới.
- P1 không hiểu request mới.
- C1 không hiểu response mới.

Một rolling deployment thông thường luôn tạo ra ít nhất một cặp chéo. Cần thay đổi thiết kế hoặc cách điều phối:

- **Expand contract:** tạo giai đoạn provider/consumer trung gian hỗ trợ cả hai.
- **Versioned endpoint:** giữ `/v1` và thêm `/v2`.
- **Versioned topic:** phát event mới sang topic khác, duy trì subscriber cũ.
- **Traffic routing:** chỉ route C2 tới P2 sau khi P2 sẵn sàng.
- **Feature flag:** tách deploy code khỏi thời điểm bật giao thức mới.
- **Coordinated cutover:** maintenance window hoặc chuyển traffic có kiểm soát nếu không thể tương thích chéo.

Không coi “deploy đồng thời” là giải pháp mặc định. Nếu hai deployment không thực sự atomic, vẫn có cửa sổ mà một phía đã mới còn phía kia còn cũ.

## 7. Chiến lược expand–migrate–contract

Đây là chiến lược phổ biến để tiến hóa API mà không buộc mọi consumer nâng cấp cùng lúc.

```mermaid
flowchart LR
    A[Expand: provider hỗ trợ cũ + mới] --> B[Migrate: consumer chuyển dần]
    B --> C[Observe: xác nhận không còn consumer cũ]
    C --> D[Contract: loại bỏ giao diện cũ]
```

### 7.1. Expand

Provider thêm khả năng mới nhưng giữ khả năng cũ:

- Chấp nhận field/header cũ và mới.
- Trả cả field response cũ và mới nếu cần.
- Giữ endpoint cũ trong khi thêm endpoint mới.
- Đọc cả schema cũ và mới.
- Database thêm cột/index mới nhưng chưa drop cột cũ.

Mục tiêu: C1/P2 và C2/P2 đều hoạt động.

### 7.2. Migrate

Consumer chuyển sang giao diện mới:

- C2 gửi field mới hoặc gọi endpoint mới.
- C2 ưu tiên response field mới nhưng có fallback nếu thiết kế cho phép.
- Message consumer hỗ trợ schema mới trước khi producer bắt đầu phát nó.
- Theo dõi adoption theo version/traffic.
- Cập nhật Pact/SCC contract và verification.

Mục tiêu: chuyển dần traffic sang phiên bản mới, không tạo một lần đổi giao thức đột ngột.

### 7.3. Contract

Chỉ sau khi đã xác nhận consumer cũ không còn cần behavior cũ:

- Ngừng trả field cũ.
- Bỏ request alias/header cũ.
- Ngừng route endpoint cũ.
- Drop cột database cũ sau khi application không còn truy cập.
- Ngừng publish event schema cũ hoặc đóng subscription cũ theo kế hoạch.

Không chỉ dựa vào việc “main branch đã nâng cấp”. Phải xét các consumer version đang chạy, scheduled jobs, batch processes, delayed messages và các client ngoài tổ chức.

## 8. Ví dụ xuyên suốt: đổi field customerId thành buyerId

Giả sử `order-service` trả response V1:

```json
{
  "orderId": "ORD-42",
  "customerId": "CUS-42"
}
```

Consumer `fulfillment-service` và `invoice-service` đều đang đọc `customerId`. Provider muốn đổi tên thành `buyerId`.

### 8.1. Giai đoạn 1: provider mở rộng response

P2 trả cả hai field:

```json
{
  "orderId": "ORD-42",
  "customerId": "CUS-42",
  "buyerId": "CUS-42"
}
```

C1 cũ vẫn đọc `customerId`. C2 mới có thể đọc `buyerId`. Provider phải bảo đảm hai field có cùng giá trị trong giai đoạn chuyển tiếp.

### 8.2. Giai đoạn 2: consumer chuyển đổi

Consumer mới đọc `buyerId`, nhưng nếu cần hỗ trợ provider cũ trong rollout, có thể có fallback rõ ràng:

```java
String buyerId(OrderResponse response) {
    if (response.buyerId() != null) {
        return response.buyerId();
    }
    return response.customerId();
}
```

Fallback chỉ là ví dụ. Nếu cả hai field đều có mặt nhưng khác giá trị, không nên tùy tiện ưu tiên một field; cần coi đó là dữ liệu mâu thuẫn và xác định quy tắc xử lý.

### 8.3. Giai đoạn 3: quan sát

Theo dõi:

- Fulfillment versions nào còn đọc `customerId`?
- Invoice versions nào đã chuyển sang `buyerId`?
- Có batch job hoặc client cũ ngoài hai service trên không?
- Pact Broker có verification cho các consumer versions được hỗ trợ không?
- Production telemetry có ghi nhận field cũ còn được dùng không?

### 8.4. Giai đoạn 4: loại bỏ field cũ

Khi tất cả consumers cần hỗ trợ đã chuyển đổi, P3 mới có thể bỏ `customerId`. Trước đó cần kiểm tra P3 với C2 mới và xác nhận không còn C1 trong target environment.

**Không xóa field cũ chỉ vì consumer repository chính đã merge.** Runtime versions và deployment records mới là căn cứ.

## 9. Request-side migration: thêm field bắt buộc

Consumer gửi request cũ:

```json
{
  "sku": "SKU-42",
  "quantity": 2
}
```

Consumer mới muốn thêm `market`:

```json
{
  "sku": "SKU-42",
  "quantity": 2,
  "market": "VN"
}
```

Một trình tự an toàn:

1. P2 chấp nhận request cũ; nếu thiếu `market`, dùng default cũ.
2. Deploy P2 và xác minh C1/P2.
3. C2 được triển khai và bắt đầu gửi `market`.
4. P2 xử lý market-specific behavior cho request mới.
5. Theo dõi C1 còn gửi request cũ hay không.
6. Chỉ sau khi C1 không còn cần hỗ trợ mới xem xét bắt buộc `market` ở API version tiếp theo.

Nếu market mới ảnh hưởng logic giá, default phải được thống nhất. Không để provider tự suy ra market từ IP hoặc locale mà consumer không biết, trừ khi đó là contract semantics đã thỏa thuận.

## 10. Database migration cũng phải theo thứ tự tương thích

Thay đổi API có thể cần thay schema database. Ví dụ đổi cột `customer_id` thành `buyer_id`.

Trình tự an toàn thường là:

1. **Expand DB:** thêm `buyer_id`, giữ `customer_id`.
2. Provider mới đọc cả hai hoặc đồng bộ dữ liệu trong thời gian chuyển tiếp.
3. Backfill dữ liệu cũ.
4. Provider code mới ghi theo quy tắc đảm bảo cả ứng dụng cũ/mới có thể đọc.
5. Consumer/provider application rollout theo compatibility matrix.
6. Kiểm tra không còn code truy cập cột cũ.
7. **Contract DB:** drop `customer_id` ở migration sau.

Nếu drop cột trước khi P1 dừng, ứng dụng cũ có thể lỗi dù HTTP contract vẫn chưa thay đổi. Vì vậy compatibility gate cho API không thay thế migration compatibility tests.

### 10.1. Tránh dual-write thiếu consistency

Nếu ghi cả hai cột, cần bảo đảm chúng không lệch:

- Cùng transaction khi có thể.
- Có backfill và reconciliation.
- Xử lý update/delete đồng bộ.
- Có metric phát hiện null/mismatch.
- Có kế hoạch rollback.

Dual-write không tự động an toàn; nó tạo thêm trạng thái cần kiểm soát.

## 11. Message/event rollout: consumer phải sẵn sàng trước producer

Với event bất đồng bộ, thứ tự thường khác HTTP request/response vì message có thể nằm trong broker lâu hơn vòng đời deployment.

Giả sử producer muốn phát event V2 có thêm `buyerId`:

- Consumer cũ chỉ đọc V1.
- Consumer mới đọc cả V1 và V2.
- Producer cũ chỉ phát V1.
- Producer mới phát V2.

Ma trận:

| Producer | Consumer | Kết quả mong muốn |
|---|---|---|
| P1 phát V1 | C1 đọc V1 | Baseline |
| P1 phát V1 | C2 đọc V1 | C2 phải hỗ trợ event cũ |
| P2 phát V2 | C1 đọc V2 | Phải pass hoặc không được xảy ra |
| P2 phát V2 | C2 đọc V2 | Trạng thái mới |

Nếu C1 không đọc được V2, **deploy consumer mới trước**. C2 cần đọc cả V1/V2, sau đó mới bật producer phát V2.

Trình tự:

1. Deploy C2, vẫn đọc event V1.
2. Xác minh C2/P1.
3. Deploy P2, bắt đầu phát V2 theo feature flag hoặc canary.
4. Xác minh C2/P2.
5. Chờ message V1 cũ trong topic/queue được tiêu thụ hoặc hết retention theo policy.
6. Ngừng code đọc V1 ở release sau khi không còn message/consumer cần hỗ trợ.

### 11.1. Message đã nằm trong queue không biến mất khi consumer deploy

Một consumer mới có thể nhận message cũ được publish trước deployment. Vì thế C2 phải đọc V1 nếu queue còn message V1. Tương tự, nếu rollback consumer về C1 trong khi producer đã phát V2, C1 có thể nhận payload không hiểu.

Cần xét:

- Queue/topic retention và backlog.
- Retry/DLQ chứa message cũ.
- Consumer group rebalance và offset.
- Delayed messages.
- Replay từ event store.
- Rollback producer/consumer.
- Schema registry compatibility mode.

### 11.2. Dùng topic version mới khi không thể đọc chéo

Nếu V1/V2 không thể cùng tồn tại trong một consumer:

- Phát V2 sang topic mới.
- Consumer mới subscribe topic V2.
- Duy trì V1 topic cho consumer cũ.
- Chuyển consumer theo kế hoạch.
- Ngừng V1 sau khi backlog và subscribers cũ đã được xử lý.

Topic versioning tăng chi phí vận hành, nhưng rõ ràng hơn việc phát payload không tương thích vào cùng channel.

## 12. Pact: kiểm chứng từng cặp trước khi chọn rollout

Pact consumer tests mô tả interactions mà consumer cần; provider verification chứng minh provider build đáp ứng pact tương ứng.

Ví dụ consumer C2 bắt đầu gửi header `X-Market`:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact quoteForMarket(
        PactDslWithProvider builder) {

    return builder
        .given("SKU-42 is available in market VN")
        .uponReceiving("checkout requests a market quote")
        .path("/v1/quotes")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "X-Market", "VN"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("quoteId", "Q-100")
            .numberType("amount", 250000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Đây là mẫu Pact JVM JUnit 5 mang tính định hướng; imports, matcher overload và specification cần khớp version được pin.

Để chọn provider-first, phải có evidence rằng P2 cũng đáp ứng **pact cũ của C1**. Pact mới của C2/P2 PASS không tự chứng minh điều đó.

### 12.1. Cặp C1/P2

Giữ pact của consumer C1 cũ trong tập verification. Provider P2 phải verify được interaction cũ, bao gồm request thiếu header mới và response cũ mà C1 cần.

### 12.2. Cặp C2/P1

Nếu định triển khai consumer-first, C2 cần chạy với pact/mock hoặc integration test đại diện behavior P1 đang hỗ trợ. Một consumer pact test pass với mock server không tự chứng minh provider P1 production thực sự đáp ứng; cần provider verification/evidence phù hợp cho cặp đó.

### 12.3. Pact Broker và can-i-deploy

Một gate minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Lệnh cần được gọi với immutable application version và target environment có deployment metadata chính xác. Broker cần biết các consumer/provider versions liên quan và verification results. Không dùng `latest`, branch name hoặc local test log thay application version/evidence.

Sau deployment thành công, record đúng version đã triển khai. Cú pháp và workflow record deployment/release phụ thuộc Pact Broker CLI version và mô hình environment của tổ chức.

## 13. Spring Cloud Contract: generated tests và stubs cho rollout

SCC có thể lưu contract source ở producer repo, sinh provider tests và stub mappings. Khi phối hợp thay đổi:

- Contract cũ giữ behavior mà consumer cũ cần.
- Contract mới bổ sung behavior mà consumer mới cần.
- Generated provider tests kiểm tra provider đáp ứng cả tập contract cần hỗ trợ.
- Stub artifacts được publish với version rõ ràng.
- Consumer test pin stub version tương ứng với phase rollout.

Ví dụ Groovy DSL mô tả request mới có header:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Quote request for market VN"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            header("X-Market", "VN")
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            quoteId: "Q-100",
            currency: "VND"
        )
    }
}
```

Contract trên chỉ là interaction mới; để chứng minh provider-first, cần giữ/generated test cho interaction cũ không có header. Nếu chỉ publish stub mới, consumer mới có thể pass trong khi provider cũ chưa hỗ trợ.

### 13.1. Pin stub versions theo phase

Consumer C1 có thể cần stub artifact version cũ; C2 dùng stub artifact mới. Không để cả hai tải `latest-SNAPSHOT` rồi không biết contract nào được test.

Stub Runner xác minh consumer với stub; generated provider tests xác minh provider. Hai kết quả cần được lưu cùng application/stub versions để truy vết.

## 14. Feature flag: tách deploy code khỏi bật giao thức

Feature flag hữu ích khi provider mới đã deploy nhưng chưa muốn bật behavior mới cho toàn bộ consumer.

Ví dụ provider P2 có thể xử lý header `X-Market` nhưng flag `market-pricing-v2` đang off. Khi flag off, P2 giữ behavior cũ. Sau khi C2 được triển khai và verification đạt, nhóm bật flag theo canary.

Các lưu ý:

- Flag default phải an toàn với consumer cũ.
- Test cả flag on/off nếu chúng làm thay đổi wire behavior.
- Không dùng flag để che một contract mismatch trong CI.
- Ghi lại ai bật, ở môi trường nào và khi nào.
- Xóa flag sau khi migration hoàn tất để tránh nhánh logic tồn tại vô hạn.

Một deployment có code mới nhưng flag off có thể vẫn có behavior cũ. Contract evidence phải tương ứng với **cấu hình thực tế** sẽ chạy.

## 15. Canary và traffic routing

Nếu không thể đảm bảo mọi consumer/provider replica tương thích chéo, có thể dùng routing:

- C1 tiếp tục route tới P1.
- C2 chỉ route tới P2.
- Khi C2 ổn định, chuyển traffic theo tỷ lệ.
- Khi P2 đủ ổn định và consumer đã nâng cấp, chuyển toàn bộ.
- Giữ rollback route trong thời gian quan sát.

Nhưng routing chỉ hiệu quả nếu có cách phân biệt consumer version/identity đáng tin cậy và gateway/service mesh thực thi đúng. Không chỉ thêm header do client tự khai rồi tin rằng mọi request được route an toàn; phải xác thực nguồn và policy.

### 15.1. Canary không thay contract verification

Canary cho biết behavior thực tế dưới traffic nhỏ; Pact/SCC cho biết các interactions đã khai báo có tương thích trong test. Cả hai bổ trợ nhau. Không dùng canary thay mọi contract tests vì có thể không đi qua các error branches hiếm.

## 16. Rollback phải nằm trong kế hoạch thứ tự triển khai

Một rollout có thể thành công ở bước provider P2, sau đó consumer C2 gây lỗi. Nếu rollback C2 về C1, P2 vẫn phải hỗ trợ C1. Đây là lý do provider-first expand thường có lợi: provider giữ backward compatibility trong giai đoạn rollback.

Ngược lại, nếu consumer-first, provider P1 phải tiếp tục hỗ trợ C2 trong giai đoạn rollback/upgrade. Nếu C2 đã gửi field mà P1 không hiểu, rollback không thể khắc phục vì request vẫn mới.

Trước rollout cần trả lời:

- Nếu C2 lỗi, có thể rollback về C1 không?
- Nếu P2 lỗi, có thể rollback về P1 khi C2 đang chạy không?
- Message V2 đã được phát chưa? P1/C1 có đọc được không?
- Database migration có thể rollback hay chỉ forward-fix?
- Feature flag có thể tắt mà không mất dữ liệu không?
- Có thể route traffic trở lại cặp phiên bản đã biết tương thích không?

Không xóa compatibility code cũ ngay sau khi deployment đầu tiên xanh. Giữ nó trong thời gian rollback window phù hợp.

## 17. Quy trình CI/CD theo phase

Một pipeline phối hợp có thể chia thành các phase:

```mermaid
flowchart TD
    A[Define new consumer requirement] --> B[Update contract and version]
    B --> C[Verify provider supports old + new]
    C --> D{Old consumer / new provider PASS?}
    D -->|No| X[Hold: extend provider compatibility]
    D -->|Yes| E[Deploy provider expand version]
    E --> F[Record provider deployment]
    F --> G[Verify new consumer against deployed provider]
    G --> H{Compatibility evidence PASS?}
    H -->|No| Y[Hold consumer rollout]
    H -->|Yes| I[Deploy consumer]
    I --> J[Record consumer deployment]
    J --> K[Observe adoption and old versions]
    K --> L[Contract: remove old behavior in later release]
```

Đây là luồng provider-first phổ biến, không phải quy tắc cứng. Nếu ma trận chứng minh consumer-first an toàn hơn, đảo thứ tự có thể hợp lý.

### 17.1. Các gate cần phân biệt

| Gate | Bằng chứng |
|---|---|
| Consumer contract test | Consumer adapter thực hiện đúng interaction |
| Provider verification | Provider build đáp ứng pact/SCC contracts được chọn |
| Cross-version compatibility | Cặp old/new cần hỗ trợ đã được kiểm tra |
| can-i-deploy | Candidate tương thích với partner versions ở target environment |
| Deployment health | Ứng dụng mới healthy sau deploy |
| Adoption/telemetry | Consumer cũ đã ngừng dùng behavior cũ |
| Contract removal gate | Không còn consumer/version cần field/route/schema cũ |

Một job xanh không đại diện cho mọi gate. Đặc biệt, consumer test với stub không phải bằng chứng provider đã deploy.

## 18. Ví dụ quyết định thứ tự cho ba thay đổi

### 18.1. Thêm response field optional

Provider P2 thêm `expiresAt`; consumer C1 bỏ qua field lạ, C2 đọc field này nhưng fallback khi absent.

- C1/P2: PASS.
- C2/P1: PASS nhờ fallback.
- C2/P2: PASS.
- Có thể provider-first hoặc consumer-first, tùy dependency/flag. Provider-first thường đơn giản vì P2 thêm field không phá C1.

### 18.2. Thêm request field bắt buộc

C2 bắt đầu gửi `market` và P2 bắt buộc field. P1 không biết field này.

- C1/P2: FAIL nếu P2 từ chối thiếu header.
- C2/P1: FAIL nếu P1 từ chối header mới.
- Không thể rolling đơn giản.
- Phải làm P2 tolerant với thiếu header, hoặc dùng endpoint V2/routing/feature flag để chỉ C2 gọi P2.

### 18.3. Đổi response field và semantics

Provider bỏ `amount`, trả `amountMinor`. Consumer mới chỉ đọc `amountMinor`; consumer cũ chỉ đọc `amount`.

- P2 cần dual-write hai field để C1/P2 pass.
- C2 cần dual-read hoặc fallback nếu C2/P1 có thể xảy ra.
- Chuyển dần consumer.
- Bỏ `amount` ở provider version sau khi không còn C1.

Nếu amount đổi đơn vị, phải định nghĩa rõ conversion và tránh trả hai field có semantics không rõ ràng.

## 19. Bài tập thực hành: đổi contract cho quote API

Hiện tại:

- Consumer C1 gửi `POST /v1/quotes` với `sku` và `quantity`.
- Provider P1 trả `quoteId`, `amount` và `currency`.
- C2 cần gửi `X-Market` và đọc thêm `expiresAt`.
- P1 không biết `X-Market`.
- C1 strict parser, từ chối response có field lạ.
- P2 có thể được phát triển để chấp nhận request cũ/mới và trả response theo feature flag.

### 19.1. Câu hỏi

1. P2 có thể deploy trước C2 không? Điều kiện nào?
2. Nếu P2 bật trả `expiresAt` ngay, C1 có fail không?
3. Có thể dùng feature flag để P2 chỉ trả field mới cho C2 không?
4. Nếu C2 gửi `X-Market` trước khi P2 hỗ trợ, chuyện gì xảy ra?
5. Cần Pact interactions nào để kiểm tra C1/P2 và C2/P2?
6. Làm sao kiểm tra C2/P1 nếu muốn consumer-first?
7. Khi nào được bỏ `amount` cũ hoặc behavior V1?
8. Nếu P2 deploy nhưng database migration chưa hoàn tất, gate nào phải chặn?
9. Nếu rollback C2 về C1 sau khi P2 đã deploy, điều kiện nào giúp hệ thống tiếp tục hoạt động?
10. Nếu C2 đã phát event schema V2, consumer downstream cũ còn cần hỗ trợ V1/V2 ra sao?

### 19.2. Hướng giải

| Cặp/phase | Quyết định |
|---|---|
| C1/P2 | Chưa pass nếu C1 strict unknown fields và P2 trả `expiresAt` vô điều kiện. Giữ response cũ cho C1 hoặc thay consumer parser trước |
| C2/P1 | Không pass nếu C2 bắt buộc gửi `X-Market` và P1 không hiểu; cần fallback/feature flag/routing |
| C2/P2 | Contract mới phải PASS bằng provider verification |
| Provider-first | P2 phải tolerant với request cũ và kiểm soát response cho C1 |
| Consumer-first | C2 phải gửi request cũ cho tới khi P2 sẵn sàng, và đọc response cũ |
| Contract removal | Chỉ sau khi consumer cũ không còn deployed/released và telemetry/evidence xác nhận |
| DB migration | Expand schema trước; test P1/P2 với schema trong giai đoạn chuyển tiếp |
| Rollback | P2 vẫn phải hỗ trợ C1; giữ field/route cũ trong rollback window |
| Message V2 | Consumer mới phải đọc V1; chỉ producer phát V2 khi mọi consumer nhận có thể xử lý hoặc route riêng |

Một giải pháp thực tế có thể là: P2 deploy trước nhưng feature flag giữ response V1 cho C1; P2 chấp nhận request thiếu `X-Market` bằng default cũ; C2 deploy và gửi header mới; bật flag cho C2; quan sát; sau cùng mới loại bỏ behavior cũ trong release riêng.

## 20. Checklist chọn thứ tự consumer/provider

- [ ] Đã xác định thay đổi nằm ở request, response, event payload, header hay transport.
- [ ] Đã xác định writer/reader ở mỗi chiều.
- [ ] Đã lập ma trận C1/P1, C1/P2, C2/P1, C2/P2.
- [ ] Đã xác định cặp nào thật sự có thể xuất hiện trong rolling deployment.
- [ ] Có evidence cho từng cặp bắt buộc, không chỉ current/current.
- [ ] Nếu provider-first, provider mới vẫn hỗ trợ consumer cũ.
- [ ] Nếu consumer-first, consumer mới vẫn hỗ trợ provider cũ.
- [ ] Nếu cả hai cặp chéo fail, đã thiết kế expand, versioning, routing hoặc cutover.
- [ ] Contract source/Pact interactions phản ánh nhu cầu consumer thật.
- [ ] Provider verification chạy với implementation và configuration tương ứng.
- [ ] Consumer tests dùng client/decoder production adapter.
- [ ] SCC stub artifacts/Pact content được version và pin rõ ràng.
- [ ] Pact Broker selectors bao phủ consumer versions đang deployed/released.
- [ ] can-i-deploy được hỏi với đúng candidate version và target environment.
- [ ] Database migration tương thích với application versions đang cùng chạy.
- [ ] Message backlog, retry, DLQ và replay đã được xét.
- [ ] Feature flags có default an toàn và có kế hoạch xóa.
- [ ] Canary/routing thực sự giới hạn được các cặp phiên bản.
- [ ] Rollback đã được thử hoặc có kế hoạch rõ cho cả consumer và provider.
- [ ] Chỉ contract cũ sau khi xác nhận không còn consumer cần behavior đó.
- [ ] Deployment records phản ánh đúng application versions thực sự đang chạy.

**Thứ tự triển khai consumer và provider phải được suy ra từ ma trận tương thích, không từ một quy tắc “provider trước” áp dụng cho mọi trường hợp.** Provider-first an toàn khi provider mới vẫn hỗ trợ consumer cũ; consumer-first an toàn khi consumer mới vẫn hoạt động với provider cũ. Nếu không có chiều nào cho phép rollout chéo, cần mở rộng giao diện hoặc điều phối traffic để tránh cặp không tương thích. Kết hợp Pact/Spring Cloud Contract verification, versioned deployment evidence, expand–migrate–contract và rollback planning giúp thay đổi phối hợp diễn ra từng bước mà không làm gián đoạn các consumer đang hoạt động.
