# Thiết kế oracle cho eventual consistency

Trong hệ thống phân tán, một thao tác ghi có thể được chấp nhận ở một thành phần trước khi mọi thành phần đọc đều nhìn thấy dữ liệu mới. Thay đổi có thể được truyền qua message broker, replication, cache invalidation, search index hoặc các worker xử lý nền. Vì vậy, ngay sau khi ghi thành công, một lần đọc từ replica hoặc projection có thể vẫn trả dữ liệu cũ trong một khoảng thời gian.

Đây là đặc điểm thường gặp của **eventual consistency** (tính nhất quán cuối cùng). Nếu không có cập nhật mới và hệ thống hoạt động bình thường, các bản sao hoặc projection liên quan sẽ hội tụ về trạng thái phản ánh thay đổi đã được chấp nhận. Kiểm thử kiểu này khó hơn so với hệ thống đồng bộ vì không thể luôn so sánh ngay đầu ra với trạng thái mới nhất.

Oracle kiểm thử cần phân biệt điều gì được phép xảy ra trong thời gian hội tụ và điều gì bắt buộc phải đúng sau khi hội tụ. Nếu assertion quá chặt, test sẽ báo lỗi giả khi dữ liệu chưa kịp lan truyền. Nếu assertion quá lỏng hoặc chờ vô hạn, test có thể che giấu lỗi mất sự kiện, xử lý sai thứ tự hoặc không bao giờ hội tụ.

Bài học này hướng dẫn thiết kế oracle cho eventual consistency bằng cách xác định guarantee, trạng thái nguồn, phiên bản dữ liệu, cửa sổ hội tụ, điều kiện chờ, bất biến an toàn và bằng chứng có thể truy vết. Trọng tâm là tạo test vừa chấp nhận độ trễ hợp lệ, vừa phát hiện hệ thống không đạt cam kết nhất quán.

Sau bài học, người học có thể:

- Giải thích eventual consistency và phân biệt nó với consistency guarantee mạnh hơn.
- Xác định dữ liệu nào là nguồn chuẩn, dữ liệu nào là replica, cache hoặc projection.
- Chuyển cam kết nhất quán thành safety property, liveness property và điều kiện hội tụ.
- Thiết kế oracle theo version, sequence number, watermark hoặc causal token.
- Viết assertion eventual có deadline thay vì dùng sleep cố định hoặc chờ vô hạn.
- Phân biệt dữ liệu cũ được phép trong cửa sổ hội tụ với dữ liệu sai sau thời hạn cam kết.
- Kiểm tra cập nhật nhiều lần, xử lý trùng, sai thứ tự, retry và mất sự kiện.
- Làm cho test bất đồng bộ có thể tái lập, chẩn đoán và truy vết.

## 1. Eventual consistency là gì?

Eventual consistency là mô hình trong đó các bản sao dữ liệu hoặc các thành phần đọc có thể tạm thời quan sát những trạng thái khác nhau, nhưng nếu không có cập nhật mới và hệ thống có đủ thời gian xử lý, chúng sẽ hội tụ về một trạng thái nhất quán theo quy tắc được xác định.

Ví dụ, khi người dùng cập nhật địa chỉ hồ sơ:

1. Profile service ghi địa chỉ mới vào database chính.
2. Transaction commit thành công.
3. Một event được phát để cập nhật search index và cache.
4. API đọc trực tiếp từ database chính trả địa chỉ mới.
5. Search index hoặc cache có thể tạm thời trả địa chỉ cũ.
6. Sau khi event được xử lý và index cập nhật, các đường đọc liên quan trả địa chỉ mới.

Trong khoảng thời gian này, hai đường đọc có thể cho kết quả khác nhau mà chưa chắc là lỗi. Tuy nhiên, nếu index không bao giờ cập nhật, hoặc sau thời hạn cam kết vẫn trả giá trị cũ, hệ thống đã vi phạm guarantee.

### 1.1. Ví dụ luồng dữ liệu

```mermaid
flowchart LR
    C[Client] --> W[Write API]
    W --> DB[(Primary database)]
    DB -->|commit + event| B[Message broker]
    B --> P[Projection worker]
    P --> I[(Search index / read model)]
    C --> R[Read API]
    R --> I
    C --> S[Strong read API]
    S --> DB
```

Đường đọc từ primary database có thể nhìn thấy thay đổi ngay sau commit, trong khi đường đọc từ search index chỉ nhìn thấy sau khi worker xử lý event. Oracle cần biết test đang đọc từ nguồn nào.

### 1.2. “Cuối cùng” không có nghĩa là chờ tùy ý

Eventual consistency không đồng nghĩa với việc test phải chấp nhận độ trễ vô hạn. Hệ thống thường có một cam kết vận hành như:

- Thay đổi thường hiển thị trong vài trăm mili giây.
- 99% cập nhật được phản ánh trong một khoảng thời gian xác định.
- Một projection phải bắt kịp watermark trong thời hạn xử lý được công bố.
- Một workflow phải chuyển sang trạng thái cuối trong một SLA.

Nếu hợp đồng chỉ nói “eventually” mà không có bất kỳ tiêu chí thời gian, trạng thái hoặc khả năng quan sát nào, rất khó thiết kế oracle tự động có kết quả pass/fail rõ ràng. Cần làm rõ SLO, timeout hoặc điều kiện hội tụ với chủ sở hữu hệ thống.

### 1.3. Eventual consistency không phải là mất tính đúng đắn

Trong cửa sổ hội tụ, một số dữ liệu cũ có thể được phép. Nhưng các bất biến an toàn vẫn phải được giữ. Ví dụ:

- Một giao dịch thanh toán không được thu tiền hai lần chỉ vì event được gửi lại.
- Một bản ghi không được hiển thị thuộc tenant khác.
- Version của dữ liệu không được giảm nếu hợp đồng yêu cầu monotonic reads.
- Một event cũ không được ghi đè trạng thái mới hơn nếu hệ thống cam kết xử lý theo version.

Oracle tốt tách riêng **độ mới của dữ liệu** và **tính hợp lệ của dữ liệu**.

## 2. Xác định consistency guarantee trước khi viết oracle

Không phải mọi hệ thống eventual consistency đều có cùng guarantee. Một số hệ thống chỉ hứa dữ liệu sẽ hội tụ; hệ thống khác còn bảo đảm đọc lại dữ liệu vừa ghi trong cùng phiên, thứ tự nhân quả hoặc không lùi version. Test phải dựa trên guarantee thực tế, không tự giả định hệ thống mạnh hơn hợp đồng.

### 2.1. Các guarantee thường gặp

| Guarantee | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| Eventual convergence | Các bản sao liên quan cuối cùng hội tụ nếu không có cập nhật mới | Sau deadline, read model có phản ánh version đã ghi không? |
| Read-your-writes | Người ghi đọc lại được thay đổi của chính mình theo phạm vi được cam kết | Sau write, cùng session/token có nhìn thấy version vừa ghi không? |
| Monotonic reads | Một client không quan sát version cũ hơn version đã quan sát trước đó | Sau khi đọc version 8, lần đọc tiếp theo có thể trả version 7 không? |
| Monotonic writes | Các write từ cùng client được áp dụng theo thứ tự cam kết | Write thứ hai có bị áp dụng trước write thứ nhất không? |
| Causal consistency | Nếu thao tác B phụ thuộc nhân quả vào A, người đọc liên quan không quan sát B trước A | Event/record phụ thuộc có xuất hiện trước dữ liệu nguồn không? |
| Bounded staleness | Độ cũ hoặc độ trễ không vượt giới hạn được công bố | Read model có bắt kịp trong thời hạn hoặc version lag cho phép không? |

Các guarantee trên có thể được triển khai hoặc kết hợp theo nhiều cách. Không nên suy ra một guarantee chỉ từ nhãn “eventual consistency”.

### 2.2. Guarantee nào bắt buộc, guarantee nào không?

Ví dụ một hệ thống chỉ cam kết eventual convergence cho search index. Khi đó, một lần đọc ngay sau update có thể trả dữ liệu cũ. Nếu test yêu cầu read-your-writes trên search API mà hợp đồng không cam kết, test đang áp đặt hành vi ngoài phạm vi.

Ngược lại, nếu API trả về một consistency token và tài liệu hứa các lần đọc kèm token phải thấy ít nhất version vừa ghi, test phải xác minh guarantee đó. Không thể coi stale read là hợp lệ chỉ vì hệ thống dùng eventual consistency.

### 2.3. Lập bảng guarantee cho từng đường đọc

| Đường đọc | Nguồn | Guarantee được cam kết | Oracle chính |
|---|---|---|---|
| `GET /profile/{id}` | Primary database | Read-your-writes sau commit | So sánh version và giá trị mới |
| Search API | Search index | Eventual convergence trong SLO | Poll đến version mục tiêu trước deadline |
| Cache-backed API | Cache/replica | Bounded staleness theo chính sách | Kiểm tra version lag hoặc thời gian stale |
| Dashboard analytics | Projection từ event | Hội tụ theo watermark | Chờ watermark đạt sequence mục tiêu |

Một hệ thống có thể cung cấp guarantee khác nhau cho từng endpoint. Inventory này giúp tránh dùng một assertion chung cho mọi đường đọc.

## 3. Xác định source of truth và read model

Trước khi so sánh dữ liệu, cần biết đâu là nguồn chuẩn và đâu là bản sao hoặc projection.

### 3.1. Source of truth

Source of truth là nguồn có thẩm quyền đối với một dữ liệu hoặc trạng thái. Ví dụ:

- Database chính là nguồn chuẩn của trạng thái đơn hàng.
- Payment provider là nguồn xác nhận kết quả thu tiền bên ngoài.
- Inventory service là nguồn chuẩn của số lượng tồn.
- Search index là projection tối ưu cho truy vấn tìm kiếm, không nhất thiết là nguồn chuẩn.

Không phải lúc nào cũng có một nguồn duy nhất cho toàn bộ nghiệp vụ. Một đơn hàng và một khoản thanh toán có thể thuộc hai bounded context khác nhau; cần xác định chủ sở hữu dữ liệu cho từng trường.

### 3.2. Replica, cache và projection

- **Replica:** bản sao dữ liệu phục vụ đọc hoặc dự phòng.
- **Cache:** bản lưu tạm nhằm giảm chi phí truy cập; có chính sách TTL/invalidation riêng.
- **Projection/read model:** dữ liệu được biến đổi từ event hoặc nguồn khác để phục vụ truy vấn.
- **Search index:** cấu trúc chỉ mục được cập nhật bất đồng bộ từ dữ liệu nguồn.
- **Analytics view:** dữ liệu tổng hợp theo batch, stream hoặc micro-batch.

Các loại này có cơ chế cập nhật và guarantee khác nhau. Một cache có TTL dài không nhất thiết hội tụ theo cùng thời gian với projection được cập nhật bằng event.

### 3.3. Không so sánh hai nguồn nếu chưa xác định semantics

Ví dụ, database chính lưu trạng thái `PAID`, nhưng analytics view có trường `payment_status` chỉ cập nhật sau khi nhận event. Nếu event chưa được xử lý, view có thể vẫn là `PENDING`. Test cần biết:

- Event được phát sau commit hay trước commit?
- Analytics view có cam kết cập nhật trong thời gian nào?
- Có thể đọc watermark hoặc processing offset không?
- Một event bị retry có thể được áp dụng nhiều lần không?

Nếu không biết những điều này, một assertion “hai bảng phải bằng nhau ngay lập tức” có thể tạo false failure.

## 4. Thiết kế oracle bằng version và sequence number

So sánh giá trị đơn thuần đôi khi không đủ để biết dữ liệu đọc được có mới hơn dữ liệu trước hay không. Version, revision hoặc sequence number giúp xác định tiến độ.

### 4.1. Version của bản ghi

Ví dụ hồ sơ có:

```json
{
  "profileId": "P-100",
  "address": "12 Nguyen Hue",
  "version": 7
}
```

Sau khi update thành địa chỉ mới, nguồn chuẩn trả version 8. Oracle cho read model có thể yêu cầu:

```text
observed.version >= targetVersion
AND observed.address == expectedAddress
```

So sánh version giúp phân biệt một giá trị cũ giống tình cờ với giá trị đã được cập nhật. Nếu version tăng theo mỗi write, cần lưu target version do write response trả về hoặc đọc từ nguồn chuẩn.

### 4.2. Sequence number hoặc event offset

Trong hệ thống event-driven, mỗi event hoặc partition có thể có sequence/offset. Projection được xem là đã bắt kịp khi watermark hoặc offset xử lý đạt tới vị trí mục tiêu.

Ví dụ:

- Write tạo event `OrderUpdated` tại sequence 1042.
- Projection hiện đã xử lý tới sequence 1040.
- Khi watermark đạt ít nhất 1042, projection phải phản ánh thay đổi tương ứng.

Không so sánh offset giữa các partition khác nhau như thể chúng thuộc cùng một thứ tự toàn cục. Cần xác định phạm vi sequence và semantics của watermark.

### 4.3. Causal token hoặc consistency token

Một API có thể trả token đại diện cho write đã hoàn tất hoặc mức dữ liệu cần đọc. Client gửi token đó ở request đọc tiếp theo để yêu cầu hệ thống không trả dữ liệu cũ hơn mốc nhân quả.

Test cần xác minh:

- Token được tạo sau write thành công.
- Token được truyền đúng sang đường đọc.
- Đường đọc tôn trọng token theo hợp đồng.
- Token sai, hết hạn hoặc thuộc phạm vi khác được xử lý rõ.
- Không dùng token của một tài nguyên để chứng minh dữ liệu tài nguyên khác đã hội tụ.

### 4.4. Giá trị và version phải được kiểm tra cùng nhau

Chỉ kiểm tra `version >= 8` chưa đủ nếu payload vẫn chứa giá trị sai. Chỉ kiểm tra địa chỉ bằng giá trị mới cũng chưa đủ nếu một bản ghi cũ tình cờ đã có cùng địa chỉ. Khi hợp đồng cho phép, kiểm tra đồng thời:

- Resource ID đúng.
- Version hoặc sequence đạt mốc yêu cầu.
- Các trường nghiệp vụ được cập nhật đúng.
- Không có trường liên quan bị mất hoặc bị ghi đè ngoài ý muốn.

## 5. Oracle cho hội tụ: safety và liveness

Một oracle hữu ích nên tách hai loại thuộc tính.

- **Safety property:** điều không được xảy ra ở bất kỳ thời điểm nào.
- **Liveness property:** điều cuối cùng phải xảy ra trong điều kiện hệ thống tiếp tục hoạt động.

Với eventual consistency, stale read có thể được cho phép tạm thời, nhưng các vi phạm safety vẫn cần phát hiện. Liveness thường được kiểm tra bằng điều kiện hội tụ có deadline theo hợp đồng.

### 5.1. Ví dụ safety property

- Version đã quan sát không giảm nếu API cam kết monotonic reads.
- Dữ liệu không bị trộn giữa hai tenant.
- Một payment không được ghi nhận thành công hai lần cho cùng idempotency key.
- Projection không được tạo bản ghi có ID không tồn tại trong nguồn nếu quy tắc yêu cầu tham chiếu hợp lệ.
- Trạng thái không được lùi từ `PAID` về `PENDING` nếu transition đó không được phép.

### 5.2. Ví dụ liveness property

- Sau khi write commit và không có lỗi xử lý, projection cuối cùng phản ánh version mục tiêu.
- Event được publish thành công cuối cùng được consumer xử lý.
- Cache cuối cùng bị invalidation hoặc hết hạn theo chính sách.
- Workflow cuối cùng đạt trạng thái kết thúc hoặc trạng thái lỗi có thể quan sát.

### 5.3. Bounded liveness

Trong test tự động, liveness vô hạn không tạo được pass/fail. Cần một giới hạn có căn cứ:

```text
Within 5 seconds after write commit,
the read model must expose version >= targetVersion.
```

Giới hạn 5 giây chỉ là ví dụ. Thời hạn thực tế cần lấy từ SLO, SLA hoặc hợp đồng của môi trường. Nếu không có giới hạn, cần thống nhất một ngưỡng kiểm thử phù hợp và ghi rõ đó là ngưỡng test hay cam kết sản phẩm.

## 6. Thiết kế eventual assertion có deadline

Một eventual assertion lặp lại việc đọc và đánh giá điều kiện cho đến khi điều kiện đúng hoặc hết deadline.

### 6.1. Cấu trúc cơ bản

```text
deadline = monotonic_now() + allowed_window

repeat:
    observed = read_from_target_projection()
    if oracle(observed):
        PASS
    if monotonic_now() >= deadline:
        FAIL with last_observed_state
    wait(next_poll_interval)
```

Điểm quan trọng:

- Deadline phải hữu hạn.
- Dùng monotonic clock để đo thời lượng, tránh đồng hồ hệ thống bị chỉnh làm thời gian lùi/nhảy.
- Oracle phải kiểm tra điều kiện cụ thể, không chỉ “response thành công”.
- Khi timeout, lưu trạng thái quan sát cuối cùng và thông tin chẩn đoán.
- Không bỏ qua mọi exception; phân biệt lỗi tạm thời được retry với lỗi test hoặc lỗi hợp đồng.

### 6.2. Ví dụ eventual assertion bằng pseudocode

```javascript
async function eventually(assertCondition, readState, options) {
  const deadline = monotonicNow() + options.timeoutMs;
  let lastObserved;
  let lastError;

  while (monotonicNow() < deadline) {
    try {
      lastObserved = await readState();
      if (assertCondition(lastObserved)) {
        return lastObserved;
      }
      lastError = undefined;
    } catch (error) {
      if (!options.isRetryableReadError(error)) {
        throw error;
      }
      lastError = error;
    }

    await sleep(options.pollIntervalMs);
  }

  throw new Error(
    `Condition not met before deadline; last state=${serialize(lastObserved)}; ` +
    `last retryable error=${String(lastError)}`
  );
}
```

Đây là pseudocode minh họa, không phải implementation sẵn dùng cho mọi framework. Trong code thực tế, cần bảo đảm deadline được kiểm tra sau mỗi lần đọc, thời gian đọc không thể kéo dài vô hạn và cancellation/cleanup hoạt động đúng.

### 6.3. Vì sao không dùng sleep cố định?

Test như sau thường không tốt:

```javascript
await sleep(5000);
const result = await readProjection();
expect(result.version).toBe(8);
```

Nếu projection cập nhật sau 100 ms, test lãng phí gần 5 giây. Nếu cập nhật sau 5.1 giây do độ trễ hợp lệ, test vẫn fail. Sleep cố định không chứng minh điều kiện đã đạt và không cung cấp nhiều thông tin về tiến độ.

Polling theo điều kiện có deadline kết thúc sớm khi đạt mục tiêu và fail có chẩn đoán khi hết thời hạn. Có thể dùng khoảng nghỉ cố định ngắn hoặc backoff theo chính sách, nhưng không được bỏ deadline.

### 6.4. Chọn poll interval và backoff

- Khoảng poll quá ngắn tạo tải không cần thiết lên API và database.
- Khoảng poll quá dài làm test chậm và bỏ lỡ thời điểm hội tụ sớm.
- Exponential backoff giảm số lần đọc nhưng có thể làm tăng thời gian phát hiện.
- Jitter có thể tránh nhiều test đồng bộ poll cùng lúc, nhưng làm lịch chạy khó tái lập hơn.

Chọn interval dựa trên chi phí đọc và độ trễ dự kiến. Với test xác định, có thể dùng lịch polling cố định; với tải lớn, có thể dùng backoff có giới hạn và log rõ từng lần thử.

## 7. Oracle theo thời gian và freshness window

Không phải mọi test cần yêu cầu dữ liệu mới ngay lập tức. Cần phân biệt freshness window (khoảng thời gian dữ liệu có thể còn cũ) và deadline hội tụ.

### 7.1. Ba vùng thời gian

Giả sử hợp đồng cho phép read model trễ tối đa 3 giây sau khi write commit:

| Khoảng thời gian | Kỳ vọng |
|---|---|
| Trước write commit | Không yêu cầu dữ liệu mới xuất hiện |
| Từ commit đến trước deadline 3 giây | Dữ liệu cũ có thể được chấp nhận nếu guarantee cho phép |
| Sau deadline | Read model phải phản ánh version mục tiêu; nếu chưa, test fail |

Đây là ví dụ bounded convergence. Nếu SLO dùng percentile, chẳng hạn 99% trong 3 giây, một test đơn lẻ không đủ để kết luận toàn hệ thống vi phạm tỷ lệ. Cần bộ đo tải hoặc tập mẫu phù hợp để đánh giá percentile.

### 7.2. Định nghĩa mốc bắt đầu

Đo từ thời điểm nào rất quan trọng:

- Request được gửi từ client.
- Server nhận request.
- Database commit thành công.
- Event được publish.
- Consumer nhận event.

Nếu cam kết là “projection cập nhật trong 3 giây sau commit”, không nên bắt đầu đồng hồ từ lúc client gửi request nếu thời gian xử lý request nằm ngoài định nghĩa SLO. Dùng timestamp hoặc mốc quan sát phù hợp.

### 7.3. Đồng hồ và múi giờ

Đo elapsed time nên dùng monotonic clock. Timestamp nghiệp vụ hoặc event time cần timezone rõ ràng và không nên dùng trực tiếp để đo timeout nếu đồng hồ có thể bị điều chỉnh. Nếu test dùng fake clock, cần xác minh thành phần được kiểm thử thực sự đọc clock đó; không giả định fake clock điều khiển được scheduler hoặc broker bên ngoài.

## 8. Read-your-writes và causal consistency

Một số hệ thống cho phép client yêu cầu đọc dữ liệu ít nhất mới bằng write vừa thực hiện. Đây là guarantee mạnh hơn eventual convergence chung.

### 8.1. Read-your-writes

Ví dụ:

1. Client cập nhật hồ sơ và nhận version 12.
2. Client gửi request đọc lại với cùng session hoặc consistency token.
3. API phải trả version ít nhất 12 và các trường được cập nhật.

Oracle:

```text
observed.profileId == targetProfileId
observed.version >= writeResponse.version
observed.address == expectedAddress
```

Nếu API đọc không cam kết read-your-writes, test phải dùng endpoint hoặc token có guarantee đó thay vì áp dụng assertion cho mọi đường đọc.

### 8.2. Monotonic reads

Nếu client đã quan sát version 12, một lần đọc tiếp theo trong cùng phạm vi guarantee không nên trả version 11. Test cần lưu version lớn nhất đã quan sát và xác minh version mới không thấp hơn.

Không áp dụng monotonic reads cho các client hoặc replica khác nhau nếu hệ thống không cam kết guarantee toàn cục. Session affinity hoặc token có thể là điều kiện cần.

### 8.3. Causal consistency

Giả sử một thao tác tạo đơn trước, sau đó thao tác thứ hai thêm ghi chú vào đơn đó. Nếu ghi chú phụ thuộc vào đơn, hệ thống không nên làm ghi chú xuất hiện như thể đơn chưa tồn tại trong các đường đọc được cam kết causal consistency.

Test có thể:

- Tạo bản ghi A và nhận version/event token.
- Thực hiện thao tác B phụ thuộc A bằng token hoặc tham chiếu.
- Đọc projection và xác minh quan hệ A trước B.
- Kiểm tra không có trạng thái hiển thị B nhưng thiếu A nếu guarantee yêu cầu causal ordering.

## 9. Oracle cho projection, cache và search index

Các read model khác nhau cần oracle phù hợp với cơ chế cập nhật.

### 9.1. Projection cập nhật từ event

Kiểm tra:

- Event có ID và sequence/version.
- Event được ghi hoặc phát sau khi nguồn chuẩn commit.
- Consumer xử lý event và cập nhật projection.
- Projection watermark đạt sequence mục tiêu.
- Dữ liệu projection khớp các trường được chuyển đổi theo mapping.
- Event trùng không tạo dữ liệu trùng nếu handler phải idempotent.

### 9.2. Cache invalidation

Kiểm tra:

- Cache trả dữ liệu cũ trong giới hạn được phép.
- Sau invalidation hoặc TTL theo chính sách, cache trả version mới.
- Một lần đọc cache miss không tạo dữ liệu sai.
- Cache key bao gồm tenant/locale/role nếu các yếu tố này làm thay đổi dữ liệu.
- Invalidation thất bại được phát hiện hoặc có cơ chế phục hồi.

Không ép cache phải cập nhật ngay nếu hợp đồng cho phép TTL. Ngược lại, nếu thao tác ghi yêu cầu invalidation đồng bộ, test phải xác minh guarantee đó.

### 9.3. Search index

Một test tìm kiếm nên dùng một bản ghi test có định danh duy nhất và truy vấn đủ cụ thể. Sau khi ghi bản ghi:

1. Lưu ID và version nguồn.
2. Poll search API theo điều kiện có deadline.
3. Xác minh document xuất hiện với version hoặc trường mục tiêu.
4. Kiểm tra filter, tenant và quyền.
5. Nếu update/delete, xác minh document được cập nhật hoặc biến mất theo SLO.

Đối với delete, cần xác định tombstone, soft delete hoặc semantics loại khỏi index. “Không tìm thấy ngay lập tức” có thể chưa phải expected result nếu index còn đang hội tụ.

## 10. Xử lý nhiều cập nhật và thứ tự event

Khi cùng một tài nguyên được cập nhật nhiều lần, oracle cần xác định trạng thái cuối đúng và các guarantee về thứ tự.

### 10.1. Hai cập nhật liên tiếp

Ví dụ:

1. Update địa chỉ thành A, nhận version 5.
2. Update địa chỉ thành B, nhận version 6.
3. Event của version 6 đến consumer trước version 5.

Nếu hệ thống cho phép event đến sai thứ tự, projection cần có cách tránh version cũ ghi đè version mới. Oracle cuối cùng có thể yêu cầu:

```text
projection.version >= 6
projection.address == "B"
```

Không chỉ kiểm tra projection đã khác địa chỉ ban đầu; điều đó không phát hiện việc version 5 ghi đè version 6.

### 10.2. Duplicate event

Broker hoặc consumer có thể xử lý message ít nhất một lần. Nếu cùng event được giao nhiều lần, handler cần idempotent hoặc có deduplication theo event ID.

Oracle có thể kiểm tra:

- Event ID lặp không tạo bản ghi projection trùng.
- Counter hoặc tổng hợp không bị cộng hai lần.
- Version cuối vẫn đúng.
- Trạng thái xử lý event được ghi nhận nhất quán.

### 10.3. Event đến muộn

Một event cũ đến sau event mới không được làm projection lùi trạng thái nếu hợp đồng yêu cầu xử lý theo version. Test cần chủ động đảo thứ tự event bằng broker test harness hoặc consumer test double, sau đó xác minh trạng thái cuối và version.

## 11. Delete, tombstone và dữ liệu biến mất

Xóa dữ liệu trong hệ thống eventual consistency thường phức tạp hơn cập nhật. Một bản ghi có thể bị đánh dấu xóa ở nguồn nhưng vẫn còn trong replica hoặc index cho tới khi tombstone được xử lý.

### 11.1. Các semantics xóa cần phân biệt

- Hard delete: bản ghi bị xóa khỏi nguồn.
- Soft delete: bản ghi còn nhưng có cờ hoặc trạng thái xóa.
- Tombstone: sự kiện/marker cho biết bản ghi đã bị xóa để replica biết cần loại bỏ.
- Retention: dữ liệu được giữ một khoảng thời gian theo chính sách.
- Search exclusion: document không còn xuất hiện trong kết quả dù dữ liệu audit vẫn tồn tại.

### 11.2. Oracle cho delete

Sau delete commit:

- Nguồn chuẩn phản ánh trạng thái xóa theo hợp đồng.
- Đường đọc eventual có thể còn trả bản ghi trong freshness window nếu được cho phép.
- Sau deadline, bản ghi phải không còn xuất hiện ở các projection được cam kết.
- Tombstone hoặc event xóa được xử lý đúng.
- Một event cập nhật cũ đến muộn không làm bản ghi sống lại ngoài ý muốn.

Test cần xác định ID cụ thể, kiểm tra theo version/tombstone và poll đến điều kiện “không còn xuất hiện” trong thời hạn. Không dùng kết quả tìm kiếm rỗng cho một truy vấn rộng làm bằng chứng rằng bản ghi mục tiêu đã bị xóa.

## 12. Thiết kế test bất đồng bộ có thể tái lập

Test eventual consistency dễ flaky nếu phụ thuộc thời gian thực, dữ liệu dùng chung hoặc lịch xử lý nền không được kiểm soát.

### 12.1. Dùng ID duy nhất cho mỗi lần chạy

Tạo resource ID hoặc test namespace riêng. Điều này tránh một test đọc nhầm dữ liệu của test khác hoặc một consumer xử lý event cũ còn sót.

### 12.2. Ghi lại correlation và version

Lưu:

- Test run ID.
- Resource/business ID.
- Request ID và correlation ID.
- Event ID hoặc sequence.
- Source version và projection version.
- Timestamp commit và thời điểm quan sát.
- Read endpoint, replica hoặc index được truy vấn.

Thông tin này giúp xác định độ trễ xảy ra ở publish, queue, consumer hay read layer.

### 12.3. Không dùng sleep tùy tiện

Dùng eventual assertion có deadline, poll interval có kiểm soát và trạng thái cuối được ghi lại. Nếu hệ thống cung cấp notification hoặc condition wait đáng tin cậy, có thể dùng để giảm polling nhưng vẫn cần deadline.

### 12.4. Phân biệt retryable và fatal read error

Ví dụ, response `404` có thể là trạng thái tạm thời khi document chưa được index; nhưng `401` hoặc schema response sai có thể là lỗi cần fail ngay. Phân loại theo hợp đồng. Không bắt mọi exception rồi tiếp tục poll đến timeout, vì cách đó biến lỗi xác thực hoặc lỗi test thành một timeout khó chẩn đoán.

### 12.5. Dọn dữ liệu sau khi đã kiểm tra hội tụ

Nếu xóa fixture ngay sau write, consumer có thể xử lý event tạo sau event xóa và làm dữ liệu test xuất hiện trở lại. Cần thiết kế cleanup theo thứ tự hoặc dùng namespace hết hạn, và nếu cần hãy chờ cả event xóa hội tụ trước khi kết thúc test.

## 13. Ví dụ chi tiết: kiểm thử cập nhật hồ sơ và search projection

Giả sử hệ thống có:

- `PATCH /profiles/{id}` ghi vào primary database.
- Response trả `profileId` và `version`.
- Search API đọc từ index cập nhật bất đồng bộ.
- Hợp đồng test quy định search index phải phản ánh write trong tối đa 4 giây ở môi trường kiểm thử.

### 13.1. Preconditions

- Có profile test riêng với ID duy nhất.
- Test có quyền cập nhật và tìm kiếm profile đó.
- Không có test khác sửa cùng profile.
- Ghi lại version ban đầu `v0`.
- Dùng cùng tenant và filter cho mọi lần đọc.

### 13.2. Hành động

1. Gửi PATCH đổi `displayName` thành `Test Profile 42`.
2. Xác minh response thành công và nhận version mục tiêu `v1`.
3. Đọc primary để xác nhận giá trị mới đã commit.
4. Poll search API theo `profileId` đến khi document có version ít nhất `v1` và tên mới.
5. Nếu hết 4 giây, ghi lại response cuối, version index và correlation ID.

### 13.3. Oracle

**Partial oracle trên response write:**

- Status theo hợp đồng.
- `profileId` đúng.
- `version` lớn hơn version ban đầu.

**Oracle trên primary:**

- Profile tồn tại.
- `displayName` bằng giá trị mới.
- Version bằng `v1` hoặc lớn hơn nếu có cập nhật hợp lệ khác được kiểm soát.

**Eventual oracle trên search:**

- Document có đúng profile ID.
- Version đạt ít nhất `v1`.
- `displayName` bằng giá trị mới.
- Điều kiện đạt trước deadline 4 giây.

### 13.4. Trường hợp lỗi

- Search API trả 401: fail ngay, không coi là stale read.
- Search API trả 404 trước deadline: tiếp tục poll nếu hợp đồng cho phép document chưa xuất hiện.
- Search API trả version cũ: tiếp tục poll trong cửa sổ hội tụ.
- Search API trả version `v1` nhưng tên cũ: dữ liệu mâu thuẫn, có thể fail ngay nếu hợp đồng yêu cầu version và payload nguyên tử.
- Hết deadline mà version vẫn cũ: fail và lưu chẩn đoán.

## 14. Ví dụ oracle cho cập nhật số dư và read-your-writes

Giả sử một API ghi số dư vào primary và trả version. Một API đọc theo session token cam kết read-your-writes.

Đầu vào:

- Account ID: `A-TEST-01`.
- Số dư ban đầu: 1.000.000.
- Ghi một giao dịch cộng 200.000.
- Write response trả version 31.

Oracle:

1. Write response có transaction ID và version 31.
2. Read ngay bằng cùng consistency token phải trả version ít nhất 31.
3. Số dư đọc được phải bằng 1.200.000 theo quy tắc không có giao dịch cạnh tranh.
4. Lần đọc tiếp theo trong cùng session không được lùi version nếu monotonic reads được cam kết.
5. Gửi lại cùng idempotency key không cộng thêm 200.000.

Ví dụ này kết hợp read-your-writes, monotonic reads và idempotency. Không nên gộp chúng thành một guarantee chung; mỗi assertion bảo vệ một quy tắc khác nhau.

## 15. Phân biệt lỗi nhất quán với lỗi nghiệp vụ

Khi đọc được dữ liệu cũ, cần xác định đó là stale read hợp lệ trong cửa sổ hội tụ hay trạng thái nghiệp vụ sai.

| Quan sát | Cách phân tích |
|---|---|
| Version thấp hơn mục tiêu nhưng còn trong freshness window | Có thể là stale read được phép; tiếp tục chờ theo oracle |
| Version thấp hơn mục tiêu sau deadline | Vi phạm bounded convergence nếu điều kiện test được giữ |
| Version đã đạt nhưng trường dữ liệu sai | Có thể là lỗi mapping, event payload hoặc atomic projection update |
| Version giảm sau khi đã đọc version cao hơn | Vi phạm monotonic reads nếu guarantee áp dụng |
| Bản ghi xuất hiện ở tenant khác | Vi phạm safety/security, không được chấp nhận dù còn trong cửa sổ hội tụ |
| Bản ghi đã xóa vẫn xuất hiện trước deadline | Có thể được phép tùy delete guarantee |
| Bản ghi đã xóa vẫn xuất hiện sau deadline | Vi phạm convergence nếu endpoint được cam kết cập nhật |
| Event bị xử lý hai lần nhưng projection không đổi | Có thể là hành vi idempotent đúng |
| Event bị xử lý hai lần và tổng bị cộng hai lần | Vi phạm xử lý duplicate/idempotency |

Oracle nên đánh giá thời điểm, version, nội dung và safety property cùng nhau.

## 16. Đo convergence và đánh giá SLO

Một test chức năng thường xác minh một lần ghi có hội tụ trong thời hạn. Đánh giá SLO về độ trễ hội tụ cần nhiều mẫu hơn và cách đo nhất quán.

### 16.1. Các chỉ số hữu ích

- **Time to convergence:** thời gian từ mốc bắt đầu được định nghĩa đến khi read model đạt version mục tiêu.
- **Version lag:** chênh lệch giữa version nguồn và version projection.
- **Event lag:** chênh lệch giữa event/sequence đã phát và watermark đã xử lý.
- **Stale read rate:** tỷ lệ lần đọc trả dữ liệu cũ trong một khoảng đo xác định.
- **Convergence failure rate:** tỷ lệ trường hợp không hội tụ trong deadline.
- **Duplicate application rate:** tỷ lệ event/request lặp gây tác động nghiệp vụ trùng.

### 16.2. Đo đúng mốc thời gian

Ghi timestamp ở các giai đoạn nếu hệ thống cho phép:

1. Write request received.
2. Database commit.
3. Event published.
4. Event consumed.
5. Projection committed.
6. Read model first observed at target version.

Các mốc này giúp xác định độ trễ nằm ở đâu. Không cộng timestamp từ các máy khác nhau nếu đồng hồ chưa được đồng bộ hoặc không có correlation/clock semantics rõ ràng.

### 16.3. Percentile và test đơn lẻ

Nếu SLO nói 99% event hội tụ trong 2 giây, một test đơn lẻ timeout sau 2 giây không đủ để đánh giá SLO toàn hệ thống. Cần tập mẫu đại diện, tải phù hợp, thời gian đo và thống kê percentile. Test chức năng vẫn có thể dùng một deadline riêng cho điều kiện pass/fail của test, nhưng phải phân biệt với cam kết percentile.

## 17. Thiết kế test cho failure và recovery

Eventual consistency thường dựa vào queue, retry và worker nền. Cần kiểm tra cả tình huống hệ thống phục hồi sau lỗi.

### 17.1. Consumer tạm thời không hoạt động

- Ghi dữ liệu nguồn và xác nhận commit.
- Tạm dừng consumer hoặc mô phỏng broker unavailable.
- Xác minh source vẫn đúng và event còn khả năng xử lý lại.
- Khôi phục consumer.
- Poll projection đến version mục tiêu.
- Xác minh không mất hoặc nhân đôi tác động.

### 17.2. Poison message hoặc payload không hợp lệ

- Xác định chính sách retry và dead-letter.
- Xác minh một message lỗi không chặn vô hạn toàn bộ partition nếu thiết kế không yêu cầu.
- Xác minh message được chuyển trạng thái hoặc lưu chẩn đoán.
- Kiểm tra các event sau có tiếp tục được xử lý theo semantics ordering không.
- Xác minh dữ liệu projection không bị cập nhật một phần.

### 17.3. Replay event

Khi replay event cũ:

- Projection không bị lùi version nếu handler phải bảo vệ version.
- Event lặp không nhân đôi counter hoặc giao dịch.
- Thứ tự causal được giữ theo guarantee.
- Kết quả cuối hội tụ về trạng thái đúng.

## 18. Kết hợp eventual oracle với các kỹ thuật thiết kế test

| Kỹ thuật | Cách kết hợp |
|---|---|
| Phân lớp tương đương | Chọn trạng thái nguồn, loại replica, cache hit/miss và nhóm event |
| Giá trị biên | Kiểm tra ngay trước, tại và sau freshness deadline hoặc version boundary |
| Bảng quyết định | Kết hợp write result, consumer state, cache state và retry policy |
| Chuyển trạng thái | Theo dõi workflow từ accepted đến processed, failed hoặc compensated |
| Data-flow testing | Theo dõi version/sequence từ write tới projection và read API |
| Stateful property-based testing | Sinh chuỗi write/update/delete/retry và kiểm tra invariant sau từng bước |
| Metamorphic testing | So sánh các đường đọc hoặc cách truy vấn tương đương dưới cùng snapshot |
| Risk-based testing | Ưu tiên payment, inventory, quyền, dữ liệu cá nhân và workflow không thể đảo ngược |

Ví dụ, với cập nhật tồn kho, có thể sinh nhiều lệnh tăng/giảm, sau đó kiểm tra source version và projection watermark. Bất biến “không bán vượt tồn” phải đúng mọi lúc; eventual convergence chỉ áp dụng cho đường đọc projection theo guarantee đã xác nhận.

## 19. Mẫu test case eventual consistency

```markdown
## Test ID: EC-PROFILE-01

- Requirement/Guarantee ID:
- API/service:
- Source of truth:
- Read model/projection:
- Consistency guarantee:
- SLO/deadline:

### Preconditions
- Resource/test namespace:
- Initial state and version:
- Identity/tenant:
- Configuration/consumer state:

### Write operation
- Request and payload:
- Commit/acceptance evidence:
- Target version/sequence/token:

### Oracle
- Partial assertions on write response:
- Safety properties:
- Eventual condition on read model:
- Required version/watermark:
- Poll interval/backoff:
- Deadline and start time:
- Retryable vs fatal read errors:

### Evidence
- Request/correlation/event ID:
- Source version:
- Last observed projection version:
- Observation timestamps:
- Final payload and error:
- Cleanup/replay instructions:
```

## 20. Những sai lầm thường gặp

**Đòi hỏi đọc mới ngay lập tức trên mọi replica.** Chỉ làm vậy nếu API cam kết read-your-writes hoặc consistency mạnh tương ứng. Nếu không, xác minh trong cửa sổ hội tụ.

**Chờ vô hạn.** Test không có deadline có thể treo và che lỗi mất event. Dùng bounded eventual assertion.

**Dùng sleep cố định.** Sleep có thể lãng phí thời gian hoặc vẫn quá ngắn. Poll theo điều kiện với deadline và chẩn đoán.

**Chỉ kiểm tra giá trị, bỏ qua version.** Giá trị có thể trùng tình cờ hoặc bị cập nhật sai thứ tự. Kiểm tra version/sequence cùng nội dung khi có.

**Không xác định source of truth.** So sánh hai read model có thể tạo kết luận sai nếu chúng có semantics khác nhau.

**Coi mọi stale read là lỗi.** Dữ liệu cũ có thể hợp lệ trong freshness window. Xác định guarantee và mốc thời gian trước khi assert.

**Coi mọi stale read là hợp lệ.** Sau deadline hoặc khi vi phạm safety property, stale state có thể là defect. Không dùng eventual consistency để miễn trừ mọi sai lệch.

**Nuốt mọi exception trong polling.** Lỗi 401, schema sai hoặc lỗi test không phải stale read. Chỉ retry lỗi được hợp đồng phân loại là tạm thời.

**Không kiểm tra event duplicate hoặc out-of-order.** Projection có thể hội tụ sai nếu event cũ ghi đè event mới hoặc handler xử lý lặp không idempotent.

**Cleanup quá sớm.** Xóa fixture trước khi consumer xử lý xong có thể tạo race và làm dữ liệu xuất hiện trở lại.

**Đánh đồng deadline test với percentile SLO.** Một test đơn lẻ không chứng minh 99% hay 99.9% toàn hệ thống đạt thời gian đó.

## 21. Checklist review oracle eventual consistency

- Đường ghi và đường đọc đã được xác định chưa?
- Source of truth và projection/replica/cache có được phân biệt không?
- Guarantee cụ thể là eventual convergence, read-your-writes, monotonic reads, causal hay bounded staleness?
- Guarantee đó có thực sự được hợp đồng cam kết cho endpoint/session này không?
- Có xác định target version, sequence, watermark hoặc causal token không?
- Oracle kiểm tra cả version và giá trị nghiệp vụ cần thiết chưa?
- Safety properties có được kiểm tra độc lập với thời gian hội tụ không?
- Deadline có căn cứ từ SLO/hợp đồng hoặc được ghi rõ là ngưỡng test không?
- Mốc bắt đầu đo thời gian có đúng semantics không?
- Polling có deadline, interval/backoff và xử lý lỗi rõ ràng không?
- Timeout có lưu trạng thái cuối, version và correlation ID không?
- Test có phân biệt retryable read error với fatal error không?
- Có kiểm tra duplicate, out-of-order, retry và recovery khi phù hợp không?
- Dữ liệu test có ID riêng và không bị test khác thay đổi không?
- Cleanup có chờ xử lý cần thiết để tránh race không?
- Test chức năng có được phân biệt với đánh giá percentile/SLO tải không?
- Requirement, guarantee, test ID và bằng chứng có liên kết không?

## 22. Tự kiểm tra kiến thức

1. Vì sao một lần đọc trả dữ liệu cũ ngay sau write không nhất thiết là lỗi?
2. Eventual consistency khác read-your-writes như thế nào?
3. Vì sao oracle nên kiểm tra version cùng với giá trị dữ liệu?
4. Safety property và liveness property khác nhau ở điểm nào?
5. Vì sao eventual assertion cần deadline và monotonic clock?
6. Nếu projection đạt version mục tiêu nhưng trường dữ liệu vẫn sai, nên phân loại thế nào?
7. Làm thế nào phân biệt timeout do consumer chưa xử lý với lỗi xác thực của read API?
8. Vì sao một test đơn lẻ không chứng minh SLO 99% hội tụ trong 2 giây?

**Gợi ý trả lời:**

1. Vì thay đổi có thể chưa lan truyền tới replica hoặc projection; stale read có thể được cho phép trong freshness window.
2. Eventual consistency chỉ yêu cầu hội tụ cuối cùng theo điều kiện; read-your-writes yêu cầu client đọc được ít nhất thay đổi của chính mình trong phạm vi guarantee.
3. Version chứng minh mức cập nhật; giá trị chứng minh nội dung đúng. Một trong hai riêng lẻ có thể bỏ sót lỗi.
4. Safety mô tả điều không được xảy ra; liveness mô tả điều cuối cùng phải xảy ra, thường được kiểm tra với deadline thực tế.
5. Deadline tạo pass/fail hữu hạn; monotonic clock đo thời lượng ổn định dù đồng hồ hệ thống bị chỉnh.
6. Đây là trạng thái mâu thuẫn giữa version và payload, có thể là lỗi mapping hoặc cập nhật projection không nguyên tử; không coi là đã hội tụ đúng.
7. Phân loại lỗi theo hợp đồng: 404 hoặc trạng thái chưa index có thể retry trong window; 401/403 hoặc schema sai thường phải fail ngay.
8. SLO percentile là thống kê trên một tập mẫu và điều kiện tải; một lần chạy chỉ cung cấp một quan sát đơn lẻ.

## 23. Ghi nhớ khi thiết kế oracle cho eventual consistency

- Eventual consistency cho phép dữ liệu cũ tạm thời nhưng yêu cầu hội tụ theo guarantee được xác định.
- Xác định source of truth, replica, cache và projection trước khi so sánh.
- Không áp đặt read-your-writes, monotonic reads hoặc causal consistency nếu hợp đồng không cam kết.
- Dùng version, sequence, watermark hoặc token để xác định tiến độ cập nhật.
- Tách safety property khỏi liveness property; kiểm tra bất biến an toàn ở mọi thời điểm phù hợp.
- Eventual assertion phải có deadline, điều kiện cụ thể, poll strategy và chẩn đoán khi timeout.
- Dùng monotonic clock để đo elapsed time; không dựa vào sleep cố định.
- Phân biệt stale read được phép trong freshness window với stale state sau deadline.
- Kiểm tra duplicate, event đến sai thứ tự, retry, delete và recovery theo semantics.
- Lưu source version, observed version, request/event ID, timestamp và trạng thái cuối để truy vết.
- Không dùng một test chức năng đơn lẻ để kết luận percentile SLO của toàn hệ thống.
