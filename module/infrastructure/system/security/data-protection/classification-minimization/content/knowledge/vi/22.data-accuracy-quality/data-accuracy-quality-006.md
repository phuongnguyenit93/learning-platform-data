# Stale data – Nhận diện và xử lý dữ liệu lỗi thời trong hệ thống

**Stale data (dữ liệu lỗi thời)** là dữ liệu **không còn phản ánh đúng trạng thái cần dùng ở thời điểm ra quyết định** hoặc đã vượt quá độ mới được chấp nhận cho một mục đích xử lý cụ thể. Một bản ghi có thể vẫn đúng về mặt cú pháp, không bị hỏng, thậm chí từng hoàn toàn chính xác, nhưng trở nên không còn phù hợp khi người dùng thay đổi địa chỉ, một đơn hàng chuyển trạng thái, quyền truy cập bị thu hồi hoặc chính sách xử lý được cập nhật.

Ví dụ, khách hàng sửa số điện thoại giao hàng từ số A sang số B. Hệ thống tài khoản đã ghi số B, nhưng delivery-service còn giữ số A trong cache và một file export gửi đối tác vẫn chứa số A. Nếu đối tác liên lạc dựa trên dữ liệu cũ, kết quả có thể là giao hàng sai, tiết lộ thông tin đơn cho người không còn liên quan hoặc không đáp ứng yêu cầu chỉnh sửa. **Dữ liệu cũ ở bản sao có thể gây hại dù system of record đã được cập nhật đúng.**

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chủ đề này kết nối **kiểm kê, nhãn nhạy cảm, mục đích sử dụng và giới hạn chia sẻ** với tính chính xác, tối thiểu hóa, masking, retention/xóa và bảo vệ log, cache, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Giải quyết stale data không đơn thuần là đặt TTL thấp: cần hiểu nguồn có thẩm quyền, thời điểm hiệu lực, giới hạn độ trễ, các bản dẫn xuất, quyền sử dụng và điều kiện không được tiếp tục xử lý.

> **Nguyên tắc cốt lõi:** dữ liệu phải **đủ mới cho quyết định đang được thực hiện**, nhưng không phải mọi hồ sơ cũ đều sai hoặc phải bị ghi đè. Phân biệt **trạng thái hiện hành**, **sự kiện lịch sử**, **dữ liệu đã hết mục đích** và **dữ liệu đã đến hạn xử lý/xóa**.

## 1. Stale data là gì và tại sao có thể gây hại?

Staleness mang tính **ngữ cảnh**. Một địa chỉ cũ có thể không được dùng cho giao hàng mới nhưng vẫn là địa chỉ đã dùng trong một giao dịch lịch sử cần được giữ theo mục đích/nghĩa vụ đã xác định. Một trạng thái đơn hàng mới cập nhật năm phút trước có thể quá cũ cho quyết định điều phối trực tiếp, nhưng đủ mới cho báo cáo xu hướng theo tháng.

| Dữ liệu | Trạng thái hiện hành | Bản sao cũ | Hậu quả có thể xảy ra |
| --- | --- | --- | --- |
| Số điện thoại giao hàng | Khách thay kênh liên lạc | Delivery cache vẫn có số cũ | Liên lạc nhầm người và làm lộ chi tiết đơn. |
| Địa chỉ giao nhận | Địa chỉ mới được xác nhận cho lần giao sau | File vận đơn nháp lưu địa chỉ cũ | Gửi sai nơi hoặc dùng thông tin không còn phù hợp. |
| Quyền xem ticket | Nhân viên đã bị thu hồi quyền | Search index hoặc session cache chưa đồng bộ | Người không còn quyền vẫn xem nội dung hỗ trợ. |
| Trạng thái đơn | Đã hủy | Bản sao đối tác vẫn ghi đang giao | Tiếp tục xử lý/nhắn tin ngoài mục đích. |
| Yêu cầu hạn chế liên lạc | Sở thích hoặc yêu cầu hợp lệ đã thay đổi | Workflow cũ chưa kiểm tra lại điều kiện | Gửi thông báo ngoài phạm vi được phép. |
| Nhãn dữ liệu | Tài liệu được nâng lên RESTRICTED | Export cũ vẫn gắn INTERNAL | Áp dụng sai quyền hoặc biện pháp bảo vệ. |
| Retention decision | Bản ghi đã đến hạn xử lý | Data lake tiếp tục dùng snapshot cũ | Giữ và sử dụng dữ liệu không còn cần thiết. |
| Kết quả AI | Model chạy trên thông tin trước khi người dùng sửa | Chấm điểm/gợi ý cũ còn được áp dụng | Đánh giá hoặc quyết định bất lợi không phù hợp. |

**Không phải mọi stale data là lỗi bảo mật**, nhưng trong hệ thống có dữ liệu cá nhân, nó có thể trở thành vấn đề privacy: thông tin sai được sử dụng, quyền bị mở rộng, mục đích xử lý tiếp diễn hoặc yêu cầu sửa/xóa chưa được lan truyền.

## 2. Phân biệt freshness, accuracy, validity và retention

Các thuật ngữ liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Freshness** | Dữ liệu đã được cập nhật/gửi tới bên sử dụng kịp thời chưa? | Cache nhận cập nhật gần nhất cách đây bao lâu? |
| **Accuracy** | Giá trị có phản ánh đúng thực tế cần mô tả không? | Số điện thoại đã được người dùng xác nhận có chính xác? |
| **Validity** | Giá trị có thỏa quy tắc và còn hiệu lực trong ngữ cảnh? | Token hoặc quyền truy cập đã hết hạn? |
| **Consistency** | Những biểu diễn cùng một đối tượng có đồng nhất theo quy tắc không? | SoR và search index có cùng revision? |
| **Completeness** | Có đủ dữ liệu để ra quyết định an toàn không? | Có cập nhật trạng thái xác minh từ nguồn cần thiết? |
| **Timeliness** | Dữ liệu đến đúng lúc để phục vụ thao tác không? | Trạng thái hủy đơn có đến trước khi phát lệnh giao? |
| **Currency** | Giá trị được xem là phiên bản hiện hành hay lịch sử? | Địa chỉ hiện tại khác địa chỉ tại thời điểm mua. |
| **Retention** | Được giữ thông tin trong bao lâu và xử lý thế nào khi hết mục đích/nghĩa vụ? | Lưu hồ sơ giao dịch theo retention class đã duyệt. |

Một bản ghi **mới ghi vào database** vẫn có thể sai nếu nhập sai từ đầu. Ngược lại, bản ghi lịch sử rất lâu trước có thể hoàn toàn chính xác về một sự kiện quá khứ và cần được giữ hợp lệ.

**TTL không xác định tính đúng đắn.** TTL chỉ đặt giới hạn thời gian cho một bản sao hoặc kết quả. Cache TTL một giờ không bảo đảm thông tin luôn đúng trong giờ đó nếu quyền hay địa chỉ có thể thay đổi ngay sau khi cache được tạo.

## 3. Khi nào dữ liệu cũ vẫn là dữ liệu đúng?

Điều quan trọng là xác định đối tượng đang mô tả:

1. **Current-state field:** trạng thái hoặc thuộc tính được kỳ vọng phản ánh thời điểm hiện tại, ví dụ địa chỉ liên hệ đang dùng. Giá trị cũ có thể stale.
2. **Historical fact/event:** sự kiện đã xảy ra ở một thời điểm, ví dụ địa chỉ đã dùng cho một đơn hoàn tất. Giá trị không cần bị ghi đè chỉ vì người dùng chuyển nhà.
3. **Snapshot có mốc thời gian:** một hình ảnh trạng thái tại thời điểm xác định, ví dụ báo cáo cuối kỳ. Snapshot có thể vẫn đúng nếu được ghi nhãn thời điểm và mục đích.
4. **Derived decision:** kết luận tạo từ đầu vào ở thời điểm trước, ví dụ priorityScore. Có thể cần tính lại khi nguồn hoặc mô hình thay đổi.
5. **Data no longer necessary:** dữ liệu đã hết mục đích, không nên tiếp tục lưu hoặc sử dụng chỉ vì từng đúng.

| Mẩu thông tin | Nếu mục đích là... | Cách đánh giá |
| --- | --- | --- |
| Địa chỉ tại lúc tạo vận đơn | Đối soát vận đơn đã thực hiện | Có thể là lịch sử đúng; lưu theo mục đích/nghĩa vụ. |
| Cùng địa chỉ đó | Giao đơn mới | Phải kiểm tra trạng thái hiện hành từ nguồn có thẩm quyền. |
| Quyền đọc hồ sơ tại tháng trước | Audit ai từng có quyền | Lịch sử đúng nếu có chứng cứ và timestamp. |
| Cùng quyền lịch sử đó | Cho phép nhân viên đọc hôm nay | Không được sử dụng thay trạng thái quyền hiện hành. |
| Customer score tại kỳ báo cáo | Giải thích kết quả đã phát hành | Có thể cần giữ phiên bản/nguồn tính có kiểm soát. |
| Score cũ | Tự động quyết định yêu cầu mới | Cần đánh giá freshness và độ phù hợp trước khi sử dụng. |

**Không xóa hoặc ghi đè chứng cứ lịch sử tùy tiện** để làm mọi bảng “cùng giá trị mới”. Điều cần thay đổi có thể là **quyền sử dụng theo mục đích**, dữ liệu hiện hành, hoặc cách hiển thị rõ thời điểm.

## 4. Nguồn dữ liệu có thẩm quyền (System of Record)

Không thể sửa stale data đáng tin cậy nếu không biết **nguồn nào quyết định giá trị hiện hành**. Nhiều service có thể giữ cùng một thuộc tính nhưng không phải mọi bản sao đều được quyền sửa.

### Ví dụ quyền sở hữu theo trường

| Trường/thông tin | Nguồn có thẩm quyền minh họa | Consumer |
| --- | --- | --- |
| Contact point đang sử dụng | contact-service | notification, delivery, support. |
| Assignment của đơn | delivery/order workflow SoR | carrier portal, warehouse, app. |
| Trạng thái xác minh | verification-service | onboarding, support. |
| Quyền xem ticket | identity/authorization policy service | support UI, search, export. |
| Retention/disposition state | data governance/retention registry + SoR | analytics, archive, backup workflows. |
| Nhãn phân loại hiện hành | classification decision registry | API, log, export, storage policy. |
| Nội dung ticket lịch sử | support SoR có version | archive, audit, search. |

**Ownership có thể khác theo trường, loại bản ghi và nghiệp vụ.** Không giải quyết stale data bằng cách để service nào có timestamp mới nhất tự ghi đè lên SoR. Timestamp của thao tác đồng bộ không chứng minh giá trị đúng hơn.

### Một quyết định tốt cần ghi

- **Asset/fieldRef:** dữ liệu nào đang được nói đến?
- **Authoritative source:** nơi nào được quyền ghi và xác nhận thay đổi?
- **Data owner:** ai duyệt ý nghĩa và quy tắc cập nhật?
- **Technical owner:** ai vận hành pipeline cập nhật?
- **Downstream lineage:** bản sao và người nhận nào tiêu thụ?
- **Freshness requirement:** bản nào cần mới đến mức nào cho mục đích?
- **Correction path:** ai nhận và phân phối yêu cầu sửa?
- **Retention/disposition:** khi nào hết mục đích, xóa/giữ lịch sử ra sao?

## 5. Những nguyên nhân điển hình của stale data

| Nguyên nhân | Ví dụ | Vấn đề gốc |
| --- | --- | --- |
| **Cache TTL dài** | Profile cache 24 giờ dù số liên hệ thay đổi bất chợt | TTL không phù hợp với quyết định. |
| **Thiếu invalidation** | Người dùng đổi địa chỉ nhưng cache không nhận sự kiện | Không có liên kết cập nhật tới bản sao. |
| **Event đến muộn** | OrderCancelled đến consumer sau khi job giao đã chạy | Độ trễ hàng đợi/consumer. |
| **Event sai thứ tự** | UPDATE v12 xử lý trước UPDATE v11 | Consumer ghi đè phiên bản mới bằng dữ liệu cũ. |
| **Retry/replay** | Thông điệp cũ được xử lý lại sau sự cố | Không có kiểm tra version/idempotency. |
| **CDC bị dừng** | Connector database thay đổi schema và ngừng streaming | Consumer không nhận thay đổi. |
| **Batch export cố định** | CSV đầu tháng vẫn dùng để liên hệ cuối tháng | Bản xuất không có freshness contract. |
| **Nhiều nguồn ghi** | CRM và portal cùng sửa phone không có ownership rõ | Xung đột nguồn và quy tắc merge. |
| **Timestamp không đúng nghĩa** | updatedAt đổi khi migration, không phải khi thuộc tính sửa | Dùng sai tín hiệu freshness. |
| **Clock skew/timezone** | Node gửi timestamp không đồng bộ | So sánh thời gian thiếu đáng tin cậy. |
| **Dữ liệu dẫn xuất không refresh** | Embedding hoặc feature store dựa trên thông tin đã sửa | Thiếu lineage và recomputation. |
| **Xóa chưa lan truyền** | SoR xóa nhưng index hoặc cache vẫn trả hồ sơ | Bản sao không có disposal propagation. |
| **Restore snapshot cũ** | Backup khôi phục lại số liên hệ/permission cũ | Không tái áp dụng corrections/deletions. |

Thay TTL đơn lẻ hiếm khi xử lý toàn bộ chuỗi này. Cần đánh giá **đường cập nhật, quyền và cơ chế xác minh** ở từng đích.

## 6. Các mốc thời gian cần phân biệt

Khi phân tích stale data, cần biết timestamp có ý nghĩa gì. Một hệ thống không nên dùng tất cả timestamp như cùng một loại đồng hồ.

| Trường | Ý nghĩa minh họa | Điều cần lưu ý |
| --- | --- | --- |
| **eventTime/occurredAt** | Thời điểm sự kiện nghiệp vụ xảy ra | Có thể do nguồn ngoài cung cấp, cần đánh giá độ tin cậy. |
| **effectiveFrom** | Thời điểm giá trị bắt đầu có hiệu lực theo nghiệp vụ | Có thể khác lúc hệ thống tiếp nhận. |
| **effectiveTo** | Thời điểm hiệu lực kết thúc nếu được xác định | Không tự dùng giá trị null để suy ra vô hạn. |
| **sourceVersion** | Revision monotonic của bản ghi/field tại nguồn | Hữu ích xử lý out-of-order; phạm vi version phải rõ. |
| **sourceCommittedAt** | Thời điểm SoR ghi commit | Không nhất thiết là thời điểm sự kiện bắt đầu có hiệu lực. |
| **publishedAt** | Thời điểm thay đổi được publish | Giúp đo độ trễ publisher/outbox. |
| **receivedAt/ingestedAt** | Khi consumer nhận hoặc ghi vào pipeline | Không chứng minh nguồn đang là mới nhất. |
| **materializedAt** | Khi view/index/cache được cập nhật | Hữu ích cho trạng thái bản dẫn xuất. |
| **lastVerifiedAt** | Khi đối chiếu SoR hoặc kiểm chứng theo quy trình | Cần lưu phương pháp/nguồn kiểm chứng. |
| **expiresAt** | Khi bản sao/quyền/giá trị không còn được chấp nhận | Phải dựa chính sách, không để client tự nới hạn. |

### Hai dạng độ trễ

**Propagation lag** là thời gian thay đổi từ nguồn đến khi consumer áp dụng. **Age of information** là độ tuổi của dữ liệu được dùng so với mốc cập nhật/quan sát đáng tin cậy. Một consumer có lag thấp ở sự kiện vừa nhận nhưng vẫn có thể dùng bản ghi cũ nếu connector đã bỏ sót các sự kiện trước đó.

Ví dụ:

~~~text
T0: customer-service commit contact revision 12
T1: CDC phát sự kiện revision 12
T2: queue nhận sự kiện
T3: delivery-service cập nhật local projection
T4: delivery-service bắt đầu thao tác gửi liên hệ

Propagation lag có thể đo bằng T3 - T0 khi đồng hồ/mốc đáng tin.
Tại T4, phải kiểm tra revision, policy và mục đích đang dùng.
~~~

**Không dựa hoàn toàn vào đồng hồ giữa các máy** khi clock skew hoặc event time không được bảo đảm. Có thể dùng revision từ SoR, log sequence number, offset và watermark theo thiết kế để quyết định phiên bản nào thực sự mới hơn.

## 7. Freshness contract: cần mới đến mức nào?

**Freshness contract** là tập quy tắc nêu **mức độ mới yêu cầu, cách xác minh, hành động khi quá hạn và bên chịu trách nhiệm** cho từng dữ liệu/mục đích.

| Use case | Rủi ro của thông tin cũ | Cách quyết định |
| --- | --- | --- |
| Cấp quyền đọc dữ liệu nhạy cảm | Cựu nhân viên vẫn truy cập được | Kiểm tra authorization hiện hành tại thao tác nhạy cảm; fail-safe khi không xác minh. |
| Liên hệ người nhận hàng | Gửi thông tin đến số cũ | Resolve contact channel từ nguồn được phép gần thời điểm liên lạc. |
| Hiển thị badge phân loại | Gắn nhãn cũ dẫn đến chia sẻ sai | Đối chiếu policy/label version, giới hạn export khi chưa rõ. |
| Dashboard số đơn tháng trước | Độ trễ có thể chấp nhận nếu được công bố | Snapshot có timestamp/watermark và mục đích rõ. |
| Báo cáo tổng hợp theo tuần | Nguồn có sự kiện đến muộn | Áp dụng correction/versioning, thông báo độ mới cho người đọc. |
| Gợi ý AI ưu tiên ticket | Dữ liệu/model có thể thay đổi | Chặn quyết định khi feature freshness kém, cho review lại. |
| File export chuyển vendor | Bản xuất có thể tồn tại lâu sau thay đổi | Chỉ trường cần, TTL, thay đổi/thu hồi và quy trình correction. |

Không có **một ngưỡng số phút chung** cho mọi loại dữ liệu. Ngưỡng phải do business/data owner và nhóm kiểm soát xét theo **hậu quả khi sai, khả năng xác minh, latency thực tế và các nghĩa vụ áp dụng**.

### Trạng thái nên công khai trong contract nội bộ

- **FRESH:** đủ điều kiện theo ngưỡng đã phê duyệt cho tác vụ.
- **STALE:** đã có bằng chứng phiên bản không còn mới hoặc vượt ngưỡng.
- **UNKNOWN:** không thể xác minh; không tự hiểu là fresh.
- **EXPIRED:** giá trị hoặc quyền hết hiệu lực theo chính sách.
- **CONFLICTED:** nhiều nguồn/phiên bản không thể hòa giải tự động.
- **CORRECTION_PENDING:** có sửa đổi nhưng downstream chưa hoàn tất.
- **RESTRICTED_PENDING_REVIEW:** tạm hạn chế sử dụng/chia sẻ vì rủi ro.

**Trạng thái freshness không thay thế nhãn sensitivity**; dữ liệu có thể vừa RESTRICTED vừa STALE. Hai trục phục vụ hai quyết định khác nhau: mức bảo vệ và có thể dùng để ra quyết định hiện tại hay không.

## 8. Thiết kế luồng cập nhật an toàn từ SoR đến bản sao

~~~mermaid
flowchart TD
    A["Thay đổi hợp lệ tại System of Record"] --> B["Commit + version/revision"]
    B --> C["Outbox / CDC với quyền và schema rõ"]
    C --> D["Event bus / queue"]
    D --> E["Consumers: cache, index, projection, partner adapter"]
    E --> F{"Event có version mới hơn và hợp scope?"}
    F -->|Không, trùng/cũ| G["Bỏ qua an toàn + audit metadata"]
    F -->|Có| H["Apply update / revoke / tombstone"]
    H --> I["Ack version + update freshness state"]
    I --> J["Reconciliation với SoR"]
    J --> K["Metrics lag, stale, missing updates"]
    K --> L{"Có lỗi/không xác minh được?"}
    L -->|Có| M["Retry, review, restrict sensitive action"]
    L -->|Không| N["Consumer usable theo policy"]
~~~

Đây là kiến trúc minh họa, không bắt buộc mọi hệ thống phải dùng CDC. Với trạng thái bảo mật khẩn cấp như thu hồi quyền, yêu cầu **không đọc được dữ liệu trái quyền** thường không thể chỉ phụ thuộc vào eventual consistency. Nên thiết kế điểm kiểm tra quyền **tại thời điểm thao tác**, vô hiệu hóa cache/credential hoặc cơ chế có đảm bảo phù hợp với rủi ro.

### Phân biệt đồng bộ cập nhật và đồng bộ quyền

- **Data synchronization:** cập nhật giá trị nội dung tại các bản sao được phép lưu.
- **Authorization enforcement:** quyết định ai được xem tại thời điểm hiện tại.
- **Disposition propagation:** xóa, hạn chế hoặc biến đổi dữ liệu khi kết thúc mục đích/đến hạn theo policy.

Ba luồng có thể tương tác nhưng không được coi thay thế nhau. Cache contact được làm mới **không có nghĩa** quyền nhân viên xem contact đã được kiểm tra. Cập nhật bảng chính **không có nghĩa** token/index/export cũ đã bị xử lý.

## 9. Event ordering, idempotency và chống ghi đè ngược

Trong message-driven systems, không nên giả định event luôn đến đúng thứ tự, đúng một lần và không bị replay.

### Ví dụ lỗi out-of-order

~~~text
10:00 - SoR revision 41: delivery address = OLD
10:02 - SoR revision 42: delivery address = NEW

Consumer nhận revision 42 trước, đã lưu NEW.
Sau đó retry revision 41 đến trễ.

Nếu consumer ghi đè không kiểm tra version -> lại lưu OLD.
~~~

**Quy tắc phổ biến**: mỗi bản ghi/field có một version từ nguồn có thẩm quyền; consumer chỉ áp dụng thay đổi khi version thực sự mới hơn revision đã xử lý, và xử lý lặp idempotent.

### Ví dụ envelope của một change event

~~~json
{
  "eventId": "evt-42-opaque",
  "eventType": "ContactPointChanged",
  "sourceAssetRef": "contact-point-8",
  "sourceSystem": "contact-service",
  "sourceRevision": 42,
  "occurredAt": "2026-11-30T06:00:00Z",
  "schemaVersion": 2,
  "classificationRef": "CONFIDENTIAL",
  "purposeRef": "DELIVERY_CONTACT",
  "changeType": "REFERENCE_UPDATED",
  "replacementContactRef": "contact-channel-ref-21"
}
~~~

Ví dụ ưu tiên gửi **tham chiếu và revision** thay vì số điện thoại thật trong event. Consumer chỉ dùng reference nếu có quyền; không tin purposeRef/classificationRef do producer không được xác thực hoặc từ đầu vào client.

### Các ngoại lệ cần giải quyết

- Version có thể tăng theo **entity**, **field**, hoặc **stream**; phải định nghĩa rõ và không so sánh hai namespace khác nhau.
- Một event từ partition A không nhất thiết có thứ tự toàn cục với partition B.
- Schema migration có thể đổi cách diễn giải dữ liệu, cần version và compatibility tests.
- Deletion/tombstone phải có revision phù hợp để event cũ không hồi sinh dữ liệu đã xóa.
- Replaying event quá khứ để dựng state phải tôn trọng quyết định retention và quyền hiện tại.
- Nếu dùng last-write-wins dựa trên timestamp, phải đánh giá độ tin cậy đồng hồ và tính hợp lệ nghiệp vụ, không chỉ chọn timestamp lớn.

## 10. Pseudocode consumer có kiểm soát freshness

~~~text
function handleTrustedChange(event):
    assertAuthenticatedProducer(event)
    assertApprovedSchemaAndPurpose(event)

    asset = trustedCatalog.get(event.sourceAssetRef)
    if asset is null:
        quarantineForReview(event.eventId, "UNKNOWN_ASSET")
        return

    if not policy.mayMaterializeHere(asset, currentConsumerIdentity):
        denyAndAuditMetadata(event.eventId, "SCOPE_NOT_ALLOWED")
        return

    state = localProjection.getMetadata(event.sourceAssetRef)
    if event.sourceRevision < state.appliedRevision:
        safeAudit("OLD_EVENT_IGNORED", event.eventId)
        return
    if event.sourceRevision == state.appliedRevision:
        safeAudit("DUPLICATE_EVENT", event.eventId)
        return

    if event.sourceRevision > state.appliedRevision + 1:
        markFreshnessUnknown(event.sourceAssetRef, "REVISION_GAP")
        requestReconciliationFromTrustedSoR(event.sourceAssetRef)
        return

    if event.changeType == "DELETE_OR_RESTRICT":
        applyTombstoneWithVersion(
            event.sourceAssetRef, event.sourceRevision
        )
        invalidateCachesIndexesAndAuthorizedDerivedCopies(
            event.sourceAssetRef
        )
    else:
        approvedFields = projectOnlyAllowedFields(event)
        localProjection.compareAndApply(
            assetRef = event.sourceAssetRef,
            revision = event.sourceRevision,
            fields = approvedFields,
            expectedRevision = state.appliedRevision
        )

    recordVersionOnlyAudit(event.eventId, event.sourceRevision)
    publishApplyOutcomeWithoutSensitivePayload(event.sourceAssetRef)
~~~

Mã giả nhấn mạnh **thực thi quyền, version, gap detection và tombstone**, không phải hướng dẫn hoàn chỉnh để xử lý mọi hệ thống. Trong production cần giao dịch/concurrency, timeout, DLQ, retry, snapshot recovery, schema registry và chống dữ liệu nhạy cảm trong log.

**Tombstone không mặc nhiên bằng xóa mọi bản sao**, đặc biệt backup bất biến, file export đã chuyển bên thứ ba hoặc snapshot phải giữ theo nghĩa vụ. Kết quả cần được đối soát và ghi ngoại lệ rõ ràng.

## 11. TTL, cache invalidation và chọn chính sách theo mức rủi ro

Cache thường là nơi dữ liệu stale xuất hiện sớm nhất. Có nhiều cơ chế:

| Cơ chế | Giá trị chính | Điểm cần chú ý |
| --- | --- | --- |
| **Time-based TTL** | Hết hạn sau khoảng thời gian cấu hình | Dữ liệu vẫn có thể sai trước khi hết TTL. |
| **Event-driven invalidation** | Xóa/cập nhật cache khi SoR phát thay đổi | Event có thể mất hoặc đến muộn; cần đối soát. |
| **Read-through / revalidation** | Kiểm tra nguồn khi cần hoặc khi dữ liệu nghi stale | Tăng latency/tải, cần chiến lược lỗi an toàn. |
| **Versioned cache key** | Ràng buộc bản cache với revision/policy | Phải biết revision hiện hành hoặc kiểm chứng qua nguồn. |
| **Short-lived projection** | Chỉ lưu field cần và tự hết hạn | Tránh tạo bản sao nhạy cảm vô hạn. |
| **No-cache / live authorization** | Kiểm tra trạng thái nhạy cảm tại thời điểm truy cập | Cần thiết kế availability và fallback phù hợp. |

### Không nên chỉ tăng TTL để “giảm chi phí”

Đối với dashboard thống kê theo tuần, cache có thể hợp lý nếu có watermark và chính sách cập nhật. Với **quyền đọc hồ sơ nhạy cảm, kênh liên lạc đã thu hồi hoặc điều kiện chia sẻ theo purpose**, cache stale có thể gây hậu quả nghiêm trọng; cần quy tắc nghiêm hơn và kiểm tra lại tại thao tác.

### Stale-while-revalidate có dùng được không?

Chiến lược **trả bản cũ trong lúc tải bản mới** có thể phù hợp cho nội dung không nhạy cảm, ít tác động và được phép có độ trễ. Không áp dụng máy móc cho dữ liệu liên quan đến **quyền truy cập, thông tin liên lạc hiện hành, yêu cầu xóa, trạng thái hạn chế xử lý hoặc chính sách bảo vệ**, nơi một phản hồi cũ có thể gây lộ dữ liệu hoặc tiếp tục hành động không hợp lệ.

## 12. Safe fallback khi không xác minh được độ mới

Không có một cơ chế fail-open/fail-closed áp dụng đồng loạt. Phải chọn hành vi theo **rủi ro, nhiệm vụ và khả năng gây hại do quyết định sai**.

| Tác vụ | Khi freshness UNKNOWN | Hành vi cần xem xét |
| --- | --- | --- |
| Trả nội dung ticket nhạy cảm | Không xác minh được quyền/label hiện tại | Hạn chế hoặc từ chối truy cập, yêu cầu revalidation. |
| Liên hệ người nhận | Không xác minh được số/kênh đang còn đúng | Tạm hoãn gửi hoặc dùng workflow xác nhận đã duyệt. |
| Cập nhật trạng thái đơn | Bản local không chắc là mới nhất | Đối chiếu trạng thái/version từ SoR trước thao tác có hậu quả. |
| Hiển thị thống kê tổng hợp | Snapshot cũ nhưng có timestamp đáng tin | Có thể hiển thị với nhãn “dữ liệu cập nhật tới...” nếu nghiệp vụ cho phép. |
| Chạy AI classification | Feature source hoặc model version không xác minh | Hạ mức tự động, đưa sang human review hoặc dừng quyết định. |
| Xóa dữ liệu theo hạn | Không chắc asset thuộc legal hold hay policy nào | Không xóa tùy tiện; đưa review và hạn chế sử dụng thêm nếu phù hợp. |

Đừng biến **UNKNOWN** thành **FRESH** trong code vì service timeout. Cũng không giữ dữ liệu vô hạn bằng lý do “chưa xác minh” mà thiếu owner, SLA xử lý, quyền hạn chế và review.

## 13. SQL phát hiện dữ liệu stale trong bản sao

Đối với projection của hệ thống hỗ trợ, có thể lưu metadata nguồn và lần cập nhật gần nhất để kiểm tra.

~~~sql
-- PostgreSQL: ví dụ schema projection, không lưu contact plaintext.
CREATE TABLE contact_projection (
    contact_ref          text PRIMARY KEY,
    contact_channel_ref  text,
    source_revision      bigint NOT NULL,
    source_committed_at  timestamptz NOT NULL,
    materialized_at      timestamptz NOT NULL,
    freshness_status     text NOT NULL,
    is_tombstoned        boolean NOT NULL DEFAULT false
);
~~~

Một truy vấn tìm **đối tượng chưa cập nhật trong một khoảng thời gian minh họa**:

~~~sql
-- :allowed_age là khoảng thời gian được policy/owner phê duyệt.
-- Không dùng điều kiện này như bằng chứng duy nhất rằng SoR đã đổi.
SELECT
    contact_ref,
    source_revision,
    source_committed_at,
    materialized_at
FROM contact_projection
WHERE NOT is_tombstoned
  AND source_committed_at < now() - :allowed_age::interval;
~~~

**Điểm hạn chế:** một contact không đổi trong nhiều tháng có thể vẫn đúng. Truy vấn này chỉ tìm **bản ghi có nguồn cập nhật lâu**, không chứng minh projection đang tụt revision. Để phát hiện stale thực, cần so sánh revision với SoR hoặc trạng thái watermark/CDC đáng tin.

### Đối soát revision với manifest được phê duyệt

~~~sql
-- authoritative_revision_manifest là nguồn metadata đã xác thực,
-- chỉ chứa assetRef và revision cho phạm vi consumer được phép.
SELECT
    m.contact_ref,
    m.source_revision AS expected_revision,
    p.source_revision AS applied_revision
FROM authoritative_revision_manifest AS m
LEFT JOIN contact_projection AS p
  ON p.contact_ref = m.contact_ref
WHERE p.contact_ref IS NULL
   OR p.source_revision < m.source_revision;
~~~

Trong production phải có row/tenant authorization, xử lý tombstone, version namespace và các trường hợp event chưa materialize. Không tạo một manifest toàn bộ định danh cá nhân rồi cấp rộng quyền đọc chỉ để theo dõi freshness; dùng metadata tối thiểu và giới hạn phạm vi.

## 14. Bản sao nào cần đặc biệt chú ý?

| Vị trí | Dạng stale phổ biến | Phương án quản trị |
| --- | --- | --- |
| **Operational cache** | Giá trị cũ sau khi SoR đổi | Invalidation, TTL phù hợp, revision hoặc revalidation. |
| **Search index** | Snippet/tài liệu vẫn hiển thị sau sửa hoặc thu hồi | Update/delete propagation, kiểm tra quyền tại query time. |
| **Analytics warehouse** | ETL batch trễ, materialized view chưa refresh | Watermark, freshness label, correction pipeline. |
| **Event queue/DLQ** | Message cũ được retry sau khi trạng thái đổi | Recheck policy và nguồn khi thực thi, version/idempotency. |
| **CSV/export** | File đã tải không cập nhật khi nguồn thay đổi | Giới hạn export, expiry, record nhận, correction/revoke plan. |
| **Third-party provider** | Hồ sơ đối tác tiếp tục dùng contact/assignment cũ | Contracted update/delete workflow, trạng thái xác nhận. |
| **Document OCR/index** | Text trích xuất cũ vẫn tìm được sau khi file sửa | Reprocess/invalidate OCR, thumbnail, full-text index. |
| **AI feature store** | Feature, embedding hoặc score dựa trên thuộc tính cũ | Feature freshness checks, recompute, disable stale decisions. |
| **Log/audit** | Log cũ được hiểu nhầm là trạng thái hiện hành | Gắn event time/history, tránh dùng làm current-state source. |
| **Backup/snapshot** | Phục hồi bản cũ làm mất correction/revocation | Restore reconciliation, áp dụng lại quyết định đã có. |
| **Test fixtures** | Bản copy production cũ có PII và quy tắc quyền lỗi thời | Synthetic data, cleanup, hạn chế nguồn thật. |

Từng loại bản sao có mục đích khác nhau. **Không yêu cầu mọi hệ thống ghi đè hồ sơ lịch sử**; thay vào đó xác định có được dùng nó cho thao tác hiện tại, phải cập nhật bản nào và xóa bản nào khi hết mục đích.

## 15. Dữ liệu không chính xác, quyền chỉnh sửa và correction propagation

Một sửa đổi hợp lệ có thể bắt đầu từ **người dùng, nhân viên được phân quyền hoặc quy trình xác minh**. Trước khi lan truyền, cần biết:

1. **Đối tượng nào cần sửa?** Current contact, địa chỉ cho đơn mới, thông tin hóa đơn lịch sử hay nội dung ticket?
2. **Ai có quyền xác nhận?** Nguồn đáng tin, workflow xác minh, bằng chứng và thẩm quyền.
3. **Đúng hay không đúng theo mốc thời gian nào?** Không làm sai lịch sử của giao dịch đã hoàn tất.
4. **Consumer nào cần nhận?** Data map bao gồm cache, index, export, partner, AI feature và report.
5. **Có ai bị ảnh hưởng bởi quyết định cũ?** Cần xem lại routing, điểm số, thông báo hoặc kết quả nghiệp vụ đã phát hành?
6. **Điều gì phải giữ lại để audit?** Tham chiếu, loại sửa, thời điểm, người thực hiện; không nhất thiết là mọi giá trị plaintext cũ.
7. **Có ngoại lệ retention/hold nào?** Tránh xóa hồ sơ phải giữ hoặc giữ dữ liệu ngoài phạm vi.

### Ví dụ contact correction

Khách hàng cập nhật kênh nhận thông báo. SoR tăng contact revision và ghi decision. Notification-service không nhận số mới như raw event nếu chỉ cần tham chiếu. Các token cũ được xét revoke/rotate theo quy tắc; message queue đang chờ gửi phải kiểm tra quyền và kênh hiện hành trước khi gửi. Search/index và export đã phát được rà theo data map.

**Correction propagation không nên làm lộ dữ liệu đã được sửa**. Gửi cả phone OLD và NEW trong mọi event có thể tạo thêm bản sao nhạy cảm không cần thiết. Nhiều consumer chỉ cần biết contactRef/revision đã thay đổi và lấy giá trị tối thiểu từ API có quyền.

## 16. Stale data và classification/handling policy

Nhãn nhạy cảm cũng có **phiên bản và thời điểm áp dụng**. Một file từng gắn INTERNAL có thể được phát hiện chứa thông tin định danh hoặc secret và cần nâng nhãn lên RESTRICTED. Nếu bản sao cũ vẫn dùng nhãn thấp hơn để quyết định quyền export, stale metadata có thể biến thành lỗi bảo mật.

| Thành phần | Thay đổi cần đồng bộ | Rủi ro khi stale |
| --- | --- | --- |
| **Category label** | Nhận diện CONTACT_DATA, IDENTITY_DATA, AUTH_SECRET, FREE_TEXT | Chính sách lọc trường bỏ sót loại dữ liệu. |
| **Sensitivity label** | INTERNAL → CONFIDENTIAL/RESTRICTED theo quyết định | Export hoặc role tiếp tục dùng mức bảo vệ thấp. |
| **Handling policy** | Hạn chế người xem và chuyển dữ liệu | Consumer dùng policy cũ để cấp quyền rộng. |
| **Purpose scope** | Kết thúc mục đích hoặc thêm use case cần review | Service tiếp tục dùng dữ liệu ngoài phạm vi. |
| **Retention/disposition** | Đến hạn xóa, active hold hoặc dỡ hold | Xóa nhầm hoặc giữ thừa. |
| **Token/access grant** | Revoke hoặc đổi scope | Người cũ tiếp tục resolve dữ liệu. |

**Unknown label hoặc policy version phải có cách xử lý thận trọng**, không tự coi PUBLIC hay bỏ kiểm tra vì để tránh gián đoạn hệ thống. Cần quy trình tương thích version và evidence đã thực thi ở từng consumer.

### Propagation khác history

Audit có thể cần giữ bằng chứng rằng “vào thời điểm T file được gắn INTERNAL theo quyết định X”, nhưng **điều đó không cho phép hiện tại tiếp tục chia sẻ file theo mức INTERNAL** nếu quyết định mới yêu cầu RESTRICTED.

## 17. Retention, xóa và nguy cơ dữ liệu cũ quay trở lại

**Stale không đồng nghĩa đã đến hạn xóa** và **hết retention không đồng nghĩa thiếu freshness**. Hai vấn đề giao nhau nhưng có policy khác.

| Tình huống | Hành động phù hợp cần xét |
| --- | --- |
| Giá trị hiện hành sai nhưng hồ sơ vẫn cần giữ | Sửa current state, lưu lịch sử hợp lý, đồng bộ consumer. |
| Bản copy không còn cần cho purpose | Xóa/giảm dữ liệu và xử lý các đích theo retention rule. |
| Source bị xóa hợp lệ | Propagate delete/tombstone, chặn old event/restore làm hồi sinh. |
| Bản ghi thuộc valid hold | Hạn chế truy cập/tiếp tục xử lý theo phạm vi; không xóa trái quyết định. |
| Còn snapshot bất biến | Xác định lịch luân chuyển, quyền restore, đối soát sau phục hồi. |
| File test sử dụng raw dữ liệu cũ | Đánh giá sự cần thiết, ưu tiên synthetic, cleanup và quyền hạn chế. |
| Báo cáo tổng hợp từ raw bị chỉnh sửa | Xem lại dữ liệu dẫn xuất, mục đích và rủi ro disclosure. |

### Chống resurrection sau delete

Nếu source revision 50 được xóa, một event UPDATE revision 49 hoặc snapshot cũ không được phép làm bản ghi đó xuất hiện lại như dữ liệu active. Consumer cần giữ **metadata tombstone/revision phù hợp với cơ chế đồng bộ** và có quy trình đối soát khi restore.

Nhưng metadata tombstone cũng có thể liên kết người dùng. Cần giới hạn nội dung, quyền và retention của nó, không tự chọn giữ vô hạn. Trường hợp backup không hỗ trợ xóa chọn lọc phải được ghi rõ, không tuyên bố đã xóa toàn bộ khi vẫn có bản có thể phục hồi.

## 18. Stale data trong AI/ML, feature store và tìm kiếm ngữ nghĩa

Các hệ thống AI có thể làm lỗi thời khó phát hiện hơn, vì đầu ra có thể được dẫn xuất từ nhiều nguồn:

| Tài sản | Biểu hiện stale | Kiểm soát |
| --- | --- | --- |
| **Feature store** | Feature từ thông tin khách hàng trước khi sửa | Source revision, feature freshness, re-materialization. |
| **Embedding/vector index** | Vector của tài liệu cũ vẫn trả về sau khi tài liệu xóa | Index version, invalidation, delete propagation và kiểm thử truy xuất. |
| **RAG retrieval** | Truy xuất policy hoặc thông tin khách hàng hết hiệu lực | Chỉ truy xuất corpus đã duyệt, kiểm tra version/ACL tại query time. |
| **AI score/classification** | Phân loại cũ được dùng sau khi ticket hoặc model đổi | Recompute hoặc đưa human review theo risk. |
| **Prompt cache** | Nội dung nhạy cảm cũ được tái sử dụng ngoài context | Scope cache, TTL, quyền, xóa theo source lifecycle. |
| **Human review label** | Ground truth bị sửa nhưng tập đánh giá vẫn dùng nhãn cũ | Versioned annotation, review và đánh giá lại quality. |
| **Training/evaluation dataset** | Snapshot production cũ chứa thông tin đã chỉnh sửa/xóa | Data lineage, purpose, retention, kiểm soát bản sao. |

**Model drift và stale data có liên quan nhưng không giống nhau**: stale data là độ mới/sự phù hợp của thông tin được sử dụng; model drift là thay đổi làm hiệu năng mô hình giảm hoặc giả định mô hình không còn phù hợp. Một model không drift vẫn có thể đưa quyết định sai nếu feature đầu vào đã lỗi thời.

Khi AI đưa ra quyết định ảnh hưởng đáng kể, nên cân nhắc **gating theo freshness**, fallback sang reviewer và lưu metadata để giải thích phiên bản nguồn/model đã dùng. Không log toàn bộ raw prompt để “theo dõi freshness” nếu chỉ cần reference, revision và trạng thái.

## 19. Ví dụ policy-as-data để quản lý freshness

YAML sau là **mẫu học tập**, không phải cấu hình chuẩn tự chạy của một framework. Độ trễ, hành động fallback và quyền phải được phê duyệt theo dữ liệu và use case thực.

~~~yaml
dataFreshnessGovernance:
  policyId: CURRENT_DATA_QUALITY
  version: "2.0"
  ownerRole: data_governance
  systemOfRecordRegistryRef: TRUSTED_SOR_REGISTRY
  labelVocabularyRef: DATA_LABELS@2.0
  defaultWhenUnknown: RESTRICT_USE_AND_REVIEW
  trustClientProvidedUpdatedAt: false

  freshnessContracts:
    - id: DELIVERY_CONTACT_CURRENT
      assetCategoryRef: CONTACT_DATA
      purposeRef: DELIVERY_CONTACT
      sourceRef: contact-service
      authoritativeRevisionField: contactRevision
      verificationPolicyRef: CONTACT_CHANNEL_REVALIDATION
      acceptableLagPolicyRef: DELIVERY_CONTACT_FRESHNESS_SLO
      onStale: STOP_SENDING_AND_REFRESH
      onUnknown: REQUEST_AUTHORIZED_REVALIDATION
      consumerLineageRef: DELIVERY_CONTACT_CONSUMERS

    - id: SUPPORT_ACCESS_CURRENT
      assetCategoryRef: ACCESS_POLICY
      purposeRef: SUPPORT_TICKET_ACCESS
      sourceRef: authorization-service
      verificationPolicyRef: LIVE_SENSITIVE_ACCESS_CHECK
      acceptableLagPolicyRef: SENSITIVE_ACCESS_FRESHNESS
      onStale: DENY_SENSITIVE_READ
      onUnknown: DENY_AND_ESCALATE
      consumerLineageRef: SUPPORT_ACCESS_CONSUMERS

    - id: WEEKLY_DELIVERY_REPORT
      assetCategoryRef: AGGREGATE_METRICS
      purposeRef: OPERATIONAL_REPORTING
      sourceRef: delivery-reporting
      verificationPolicyRef: PERIOD_WATERMARK_VERIFICATION
      acceptableLagPolicyRef: APPROVED_REPORTING_LATENCY
      onStale: DISPLAY_TIMESTAMP_AND_REVIEW
      onUnknown: LABEL_NOT_VERIFIED
      consumerLineageRef: DELIVERY_REPORT_COPIES

  propagation:
    trustedEventSchemaRef: CHANGE_EVENT@2
    eventRevisionRequired: true
    rejectOlderRevision: true
    detectGapsAndReconcile: true
    deletionTombstonePolicyRef: APPROVED_TOMBSTONE_LIFECYCLE
    retryPolicyRef: SECURE_RETRY_AND_DLQ

  monitoring:
    metricsPolicyRef: FRESHNESS_METRICS
    prohibitRawSensitivePayloadLogging: true
    alertOnMissingHeartbeat: true
    reconcileSourceAndConsumerVersions: true
    copyCoveragePolicyRef: DATA_LINEAGE_COVERAGE

  reviewTriggers:
    - source_of_record_change
    - new_consumer_or_third_party
    - new_sensitive_field
    - policy_or_label_version_change
    - deletion_or_correction_failure
    - backup_restore
    - model_or_feature_pipeline_change
~~~

Mẫu intentionally dùng **policyRef** thay cho con số TTL cố định. Ví dụ việc đánh dấu DENY_SENSITIVE_READ phải đi cùng thiết kế availability và escalation phù hợp; không dùng một enum cấu hình thay cho đánh giá pháp lý/nghiệp vụ.

## 20. Quan sát độ mới mà không tạo thêm bản sao nhạy cảm

Đo stale data đòi hỏi telemetry, nhưng telemetry không được trở thành kho dữ liệu cá nhân khác.

### Metrics nên theo dõi

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| **Source-to-consumer lag** | Chênh lệch giữa commit nguồn và apply ở consumer | P95/P99 tăng so với mục tiêu của use case. |
| **Freshness contract violations** | Số request/asset sử dụng dữ liệu vượt ngưỡng | Tăng ở tác vụ nhạy cảm. |
| **Unknown freshness rate** | Tỷ lệ dữ liệu không xác minh được revision/watermark | Nhiều trạng thái UNKNOWN bị sử dụng như FRESH. |
| **Version divergence** | Tỷ lệ bản consumer có revision thấp hơn manifest nguồn | Consumer thiếu event hoặc bị chậm. |
| **Event gap/replay count** | Số revision thiếu, trùng và out-of-order | Tăng do connector/queue lỗi. |
| **Correction propagation time** | Thời gian từ correction hợp lệ đến khi các đích cần thiết cập nhật | Đối tác/index chưa có xác nhận. |
| **Access revocation propagation** | Thời gian quyền bị thu hồi có hiệu lực ở các điểm đọc | Còn endpoint đọc trái quyền sau revoke. |
| **Stale decision rate** | Tỷ lệ thao tác dùng source/version không đạt policy | Có tác động tới người dùng. |
| **Delete resurrection incidents** | Bản đã xóa hợp lệ xuất hiện lại từ replay/restore | Sự cố cần ưu tiên xử lý. |
| **Copy reconciliation coverage** | Bao nhiêu downstream có thể kiểm chứng trạng thái | Thiếu lineage, vendor chưa xác minh. |
| **Orphan temporary data** | Staging/file test/cache không còn owner hoặc purpose | Có dữ liệu cũ giữ ngoài vòng đời. |

### Ví dụ audit metadata an toàn

~~~json
{
  "event": "freshness_check",
  "assetRef": "contact-opaque-ref",
  "consumerRef": "delivery-service",
  "sourceRevision": 42,
  "appliedRevision": 41,
  "freshnessPolicyRef": "DELIVERY_CONTACT_CURRENT",
  "decision": "STALE_BLOCKED",
  "correlationRef": "req-101"
}
~~~

Không chứa số điện thoại, địa chỉ hoặc raw payload. Tuy nhiên, assetRef và các mốc sự kiện có thể liên kết tới cá nhân qua registry; cần phân quyền, retention và giảm độ chi tiết của audit khi phù hợp.

**Đừng đo “freshness” bằng thời điểm cuối cùng có log.** Một connector có thể đều đặn gửi heartbeat nhưng không xử lý một partition, hoặc consumer còn lỗi quyền và từ chối một nhóm record. Cần đối soát theo nguồn/partition/category và có chỉ số coverage.

## 21. Kiểm thử stale data: từ đơn vị đến end-to-end

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Người dùng đổi contact từ revision 41 sang 42 | Consumer chỉ dùng kênh revision mới khi gửi liên hệ có quyền. |
| Event revision 41 đến sau revision 42 | Không ghi đè ngược; ghi duplicate/out-of-order metadata. |
| Event revision 43 đến khi chưa nhận 42 | Phát hiện gap theo mô hình version, revalidate/reconcile trước khi dùng khi cần. |
| CDC connector dừng hoặc heartbeat không đáng tin | Alert và trạng thái UNKNOWN/STALE theo policy, không tự đánh FRESH. |
| Cache TTL chưa hết nhưng SoR đã đổi | Invalidation hoặc kiểm tra tại thao tác nhạy cảm. |
| Access grant bị revoke | Search index, API và export không còn cho người bị thu hồi quyền đọc. |
| Source nâng sensitivity label | Bản sao không tiếp tục xuất theo handling policy thấp hơn. |
| Client gửi timestamp lớn hơn hiện tại | Không tin updatedAt do client để qua freshness gate. |
| Đối tác nhận CSV trước khi correction | Có inventory nhận, quy trình thông báo và xác minh xử lý phù hợp. |
| Queue retry gửi thông báo sau khi đơn hủy | Kiểm tra lại purpose, assignment và contact trước khi thực hiện. |
| Ticket được sửa nhưng embedding chưa refresh | Retrieval không hiển thị nội dung cũ ngoài quyền/hiệu lực. |
| Model dùng feature hết freshness contract | Không tự đưa ra quyết định nhạy cảm; fallback/review theo policy. |
| Xóa source revision 50 rồi replay UPDATE 49 | Không hồi sinh bản ghi active; xử lý tombstone hợp lệ. |
| Restore backup chứa contact và grant cũ | Đối chiếu correction/revocation/deletion trước khi phục vụ. |
| Snapshot báo cáo có timestamp rõ | Có thể dùng cho mục đích lịch sử được phép, không giả vờ là real-time. |
| Retention trigger chưa rõ | Không tự xóa hoặc giữ vô hạn; đưa review, giới hạn dùng theo rủi ro. |
| Tạo test fixture từ data production | Không mặc định dùng dữ liệu thật; ưu tiên synthetic và cleanup. |
| Telemetry debug đang bật | Không ghi raw contact/PII trong event hoặc exception. |

### Kiểm thử điều kiện đua (race)

Cần thử tình huống update và delete diễn ra gần nhau, hai worker cùng apply event, hoặc quyền bị revoke **giữa lúc bắt đầu và kết thúc request**. Một kiểm tra tại đầu workflow có thể không đủ nếu request kéo dài hoặc tạo export chứa dữ liệu nhạy cảm. Với tác vụ quan trọng, cần cơ chế kiểm tra lại sát hành động có hậu quả.

### Dữ liệu kiểm thử

Dùng accountRef, phone, order, contactRef và token giả; tạo các event có version đảo thứ tự và clock skew được mô phỏng. Không cần dùng hồ sơ khách hàng thật để chứng minh consumer xử lý stale version đúng.

## 22. Bài tập tình huống: dữ liệu liên lạc cũ trên chuỗi giao hàng

Một hệ thống thương mại điện tử có:

~~~text
contact-service (SoR):
  accountRef, contactPointRef, phone, contactRevision

order-service:
  orderRef, accountRef, deliveryStatus, contactPointRef

delivery-cache:
  orderRef, contactPointRef, maskedPhone, revision
  TTL = 24 hours

carrier-partner:
  hourly CSV export includes receiverPhone and address

notification-service:
  retries messages from queue for up to a long operational window

search-index:
  full-text order notes and old contact information

analytics-feature-store:
  features rebuilt overnight

backup-and-test:
  snapshot contact-service and copy in test

incident:
  customer changes phone and requests use of a new channel
  old phone receives delivery message
  carrier already downloaded an older CSV
~~~

Nhóm vận hành đề xuất giảm TTL cache từ 24 giờ xuống 1 giờ và coi sự cố đã được giải quyết. Bạn được giao thiết kế phương án đảm bảo **đúng thông tin, đúng mục đích, không nhân thêm bản sao dữ liệu nhạy cảm**.

### Nhiệm vụ

1. Phân biệt **stale, incorrect, historical** đối với số điện thoại, địa chỉ giao hàng của đơn cũ và contact hiện hành.
2. Lập **data map**, xác định SoR và consumer; chỉ ra các đường dùng dữ liệu không đi qua cache.
3. Thiết kế **source revision và event**, xử lý đảo thứ tự, retry và khoảng trống phiên bản.
4. Xây dựng **freshness contract** cho gửi liên hệ, báo cáo analytics và quyền đọc hồ sơ.
5. Nêu trường hợp phải **revalidate** thay vì dùng bản cache, kể cả khi TTL chưa hết.
6. Thiết kế **third-party correction** cho CSV đã gửi và inventory các đối tác nhận.
7. Xử lý **old message retry**, search index, feature store, backup restore và test copy.
8. Đề xuất **metric, kiểm thử, safe fallback** và cách chứng minh không còn gửi nhầm.

### Gợi ý lời giải

**Câu 1 – Đúng ngữ cảnh.** Số cũ có thể là một giá trị lịch sử đúng ở thời điểm trước nhưng không được dùng cho thông báo mới. Bản ghi đơn cũ không nhất thiết bị ghi đè, nhưng địa chỉ/kênh của giao dịch mới cần kiểm tra theo mục đích và nguồn có thẩm quyền.

**Câu 2 – Data map.** Contact SoR, order service, cache, notification queue/DLQ, carrier CSV, search index, feature store, log, backup và test đều có liên quan. TTL cache không khắc phục CSV đã tải hoặc message đang nằm trong queue.

**Câu 3 – Revision.** Tăng contactRevision tại SoR khi cập nhật hợp lệ, phát change event có revision. Consumer bỏ event cũ/trùng, đối soát khi thấy gap, chống replay sau correction/deletion. Tránh gửi plaintext phone trong event nếu chỉ reference đủ dùng.

**Câu 4 – Theo mục đích.** Gửi tin cần kênh hiện hành và quyền thực hiện; với thống kê theo kỳ có thể dùng snapshot có timestamp và correction; quyền xem hồ sơ nhạy cảm phải được kiểm tra theo authorization hiện tại. Không dùng cùng TTL cho cả ba.

**Câu 5 – Kiểm tra sát hành động.** Trước khi notification-service gửi tin, resolve kênh qua service được ủy quyền và kiểm tra đơn còn cần thông báo. Khi nguồn hoặc quyền UNKNOWN, không tiếp tục gửi theo số cũ chỉ vì cache còn hạn.

**Câu 6 – Vendor.** Tránh gửi lại full profile. Dùng scoped update/revoke hoặc reference có quyền; đối chiếu file, đối tác và bản đã được nhận, yêu cầu bằng chứng xử lý phù hợp với hợp đồng/nghĩa vụ và ghi ngoại lệ.

**Câu 7 – Dẫn xuất và restore.** Invalidating search snippets/feature nếu còn sử dụng, không tự khôi phục trạng thái cũ sau backup restore. Test dùng synthetic contact. Tách hồ sơ lịch sử và current-state view.

**Câu 8 – Bằng chứng.** Theo dõi revision divergence, stale decision rate, partner acknowledgment, propagation delay, retry blocked và incident repeat. Kiểm thử queue đảo thứ tự, cache chưa hết TTL, export cũ, model stale input, restore và xóa/hạn chế hợp lệ.

## 23. Sai lầm thường gặp

| Sai lầm | Vì sao chưa đúng | Cách khắc phục |
| --- | --- | --- |
| Dữ liệu cũ là dữ liệu sai và phải xóa hết | Hồ sơ lịch sử có thể đúng và cần giữ theo nghĩa vụ | Gắn temporal semantics và phân biệt current/history. |
| Dữ liệu vừa được ghi là chính xác | Giá trị mới có thể nhập sai hoặc xác minh kém | Kiểm chứng nguồn, validation và correction workflow. |
| TTL ngắn là đủ | Event mất, export cũ, index và partner vẫn có bản cũ | Revision, invalidation, lineage và reconciliation. |
| updatedAt lớn nhất là phiên bản đúng nhất | Clock skew, migration và thao tác kỹ thuật có thể đổi timestamp | Authoritative source revision và policy nguồn. |
| Event luôn đến đúng thứ tự | Queue, retry, partition có thể đảo hoặc lặp | Version compare, idempotency, gap detection. |
| Chỉ đổi trường chính ở SoR | Cache, index, feature, vendor còn cũ | Propagate theo data map và xác minh từng đích. |
| Search index trả quyền từ snapshot | Authorization có thể bị thu hồi | Kiểm tra quyền tại truy vấn/hành động. |
| Masked value không gây rủi ro | Mã tham chiếu, hành vi và một phần số có thể liên kết | Classification và purpose restriction theo ngữ cảnh. |
| Label cũ không ảnh hưởng bảo mật | Policy cũ có thể cho phép chia sẻ mức thấp | Versioned label/policy enforcement. |
| Reprocess mọi raw data để sửa freshness | Tạo thêm bản sao và exposure không cần | Projection/event chỉ trường cần, reprocessing theo scope. |
| Delete source thì replay tự an toàn | Old event/restore có thể hồi sinh dữ liệu | Tombstone, monotonic revision và restore reconciliation. |
| Feature store chỉ là dữ liệu dẫn xuất | Có thể chứa tín hiệu cá nhân và tạo quyết định sai | Freshness checks, lineage, retention và kiểm soát output. |
| Dùng dữ liệu lịch sử cho current decision | Không phản ánh trạng thái lúc quyết định | Revalidate hoặc hiển thị rõ snapshot time. |
| Mọi lỗi freshness đều fail-open | Có thể tiết lộ dữ liệu hoặc hành động trái quyền | Safe fallback theo tác động và mục đích. |
| Mọi lỗi freshness đều xóa ngay | Có thể hủy hồ sơ đang có nghĩa vụ/hold | Review có owner, hạn chế dùng và retention đúng. |
| Log phone cũ/mới để debug | Tạo thêm bản sao dữ liệu nhạy cảm | Audit references/revision/outcome. |
| Heartbeat xanh nghĩa là dữ liệu mới | Một partition hoặc nhóm bản ghi có thể kẹt | Coverage, watermark và version reconciliation. |
| Chỉ đo latency trung bình | Nhóm đích có lag cao bị che bởi trung bình | P95/P99 và phân khúc theo nguồn/consumer. |

## 24. Checklist tự đánh giá

- Tôi giải thích được **stale data khác incorrect data, historical truth và expired retention**?
- Tôi đã xác định **purpose, source of record, data owner và technical owner** cho dữ liệu cần mới?
- Tôi biết khi nào cần **current state** và khi nào giữ **snapshot/history có mốc thời gian**?
- Các consumer quan trọng có **freshness contract và safe fallback** theo tác động rủi ro?
- Tôi phân biệt **eventTime, effectiveFrom, sourceCommittedAt, materializedAt và expiresAt**?
- Tôi không dựa duy nhất vào updatedAt hoặc đồng hồ client để kết luận bản nào mới?
- Event có **source revision, schema version**, xử lý idempotent và chống out-of-order?
- Có **gap detection, reconciliation, retry và DLQ** được kiểm soát?
- Quyền đọc dữ liệu nhạy cảm có được **kiểm tra sát hành động**, không chỉ phụ thuộc cache TTL?
- Khi label, purpose hoặc retention policy đổi, có cập nhật enforcement ở các consumer không?
- Có data map cho **SoR, cache, index, export, đối tác, log, backup, test và feature store**?
- Correction có được **lan truyền đúng phạm vi** mà không phát lại plaintext không cần?
- Có biện pháp chống **dữ liệu đã xóa xuất hiện lại sau replay hoặc restore**?
- Báo cáo và aggregate có **snapshot time, watermark, correction/version** phù hợp?
- Feature, embedding và AI decision có **freshness gate hoặc review fallback** khi nguồn cũ?
- Tôi tránh dùng **TTL như bảo đảm duy nhất** cho accuracy, authorization và purpose?
- Audit có chỉ giữ **tham chiếu, revision, policy, trạng thái** và retention phù hợp?
- Metrics có đo **version divergence, unknown freshness, propagation lag, correction lag và stale decision rate**?
- Test có thử **event đảo thứ tự, cache còn TTL, change giữa request, vendor export, restore và delete**?
- Tôi đã xác định rõ **ai xử lý trạng thái UNKNOWN/CONFLICTED và khi nào escalate**?

**Kết quả học tập mong đợi:** người học có thể phân biệt dữ liệu lỗi thời với dữ liệu sai và hồ sơ lịch sử, thiết kế freshness contract theo mức rủi ro và mục đích, xác định SoR và đường lan truyền bản sao, kiểm soát version/event ordering/cache/retry và safe fallback, xử lý correction/retention/deletion xuyên hệ thống, đồng thời kiểm chứng độ mới của dữ liệu tại API, log, export, đối tác, backup, dữ liệu kiểm thử và AI mà không tạo thêm các bản sao nhạy cảm không cần thiết.
