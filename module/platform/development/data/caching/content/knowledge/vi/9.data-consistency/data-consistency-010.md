# Đánh giá giới hạn của TTL đối với bảo đảm nhất quán

> **Chương:** Nhất quán dữ liệu  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Hiểu chính xác TTL có thể và không thể bảo đảm điều gì khi dữ liệu nguồn thay đổi; chọn cơ chế hỗ trợ phù hợp để giảm độ trễ và tải nguồn mà vẫn tuân thủ hợp đồng nhất quán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hết hạn entry cache** với **giới hạn độ cũ của dữ liệu so với nguồn có thẩm quyền**.
2. Giải thích vì sao đặt TTL ngắn không tự tạo ra các bảo đảm **read-your-writes**, **monotonic reads**, **linearizability** hoặc nhất quán mạnh.
3. Phân tích các lỗ hổng do cập nhật nguồn, read replica lag, nạp dữ liệu đang bay, nhiều tầng cache, refresh và stale fallback.
4. Chỉ rõ những **giả định tối thiểu** cần có trước khi suy ra một giới hạn stale từ TTL.
5. Thiết kế cơ chế kết hợp TTL với invalidation, revision/generation, kiểm soát đường đọc/ghi và xác minh nguồn khi cần.
6. Đề xuất phép đo và kịch bản lỗi để chứng minh hệ thống đáp ứng hợp đồng độ mới, thay vì chỉ quan sát hit rate.

## 1. TTL là chính sách vòng đời entry, không phải giao thức nhất quán

**TTL (time to live)** nói về thời lượng một cache entry được coi là còn hiệu lực theo chính sách hết hạn của **chính cache đó**. Ví dụ, entry có `expire-after-write = 60s` có thể được dùng tối đa 60 giây kể từ lúc được ghi hoặc cập nhật, nếu không bị xóa hoặc eviction trước.

**Nhất quán dữ liệu** nói về mối quan hệ giữa giá trị mà người dùng nhìn thấy, những thao tác đã commit tại nguồn và thứ tự của các thao tác đọc/ghi. Một hệ thống có thể tuân thủ TTL hoàn hảo nhưng vẫn trả dữ liệu lỗi thời sau khi database đã thay đổi.

Ví dụ:

```text
t = 0,0s     Cache nạp product P, revision 10, TTL = 60s
t = 0,1s     DB commit product P, revision 11
t = 1,0s     Người dùng đọc cache và nhận revision 10
t = 59,9s    Người dùng vẫn có thể nhận revision 10
t = 60,0s    Entry hết hạn theo chính sách expire-after-write
```

Trong đoạn từ `t=0,1` đến sát `t=60`, bản cũ có thể tồn tại gần **59,9 giây sau commit** dù TTL không hề bị vi phạm.

**Kết luận đầu tiên:** TTL giới hạn vòng đời *một bản sao*, không tự biết rằng nguồn đã có revision mới. Không thể suy từ “TTL 60 giây” ra “mọi request sau DB commit đều đọc bản mới” hoặc “các replica sẽ cùng nhìn thấy một revision”.

## 2. Những khái niệm rất dễ bị đánh đồng

| Khái niệm | Câu hỏi được trả lời | TTL có tự bảo đảm? |
| --- | --- | --- |
| **Cache hit/miss** | Có entry hợp lệ theo cache policy cho key này không? | Có thể quyết định theo thời hạn, nhưng còn eviction/invalidation |
| **Entry age** | Entry đã được giữ bao lâu tính từ mốc ghi/refresh? | Có thể kiểm soát tùy chính sách cache |
| **Source staleness** | Giá trị đang trả đã lỗi thời bao lâu kể từ khi nguồn có bản mới? | **Không tự bảo đảm** |
| **Read-after-write / read-your-writes** | Một client vừa ghi thành công có thấy chính giá trị của mình ở lần đọc sau không? | **Không** |
| **Monotonic reads** | Một client có tránh đọc revision thấp hơn revision đã từng thấy không? | **Không** |
| **Bounded staleness** | Mọi bản trả có thể cũ tối đa một khoảng đã quy định không? | Chỉ có thể suy ra khi thêm nhiều giả định hoặc cơ chế |
| **Linearizability** | Các thao tác quan sát như có thứ tự nguyên tử phù hợp thời gian thực không? | **Không** |
| **Eventual consistency** | Nếu các thay đổi ngừng lại, các bản sao cuối cùng có hội tụ không? | Có thể hỗ trợ, nhưng phụ thuộc nguồn, loader và tiến trình phục hồi |

Điểm khác nhau quan trọng là giữa:

- **Entry chưa hết TTL**: cache xác nhận chưa đến thời gian hết hạn của bản sao đang giữ.
- **Entry còn đúng so với nguồn**: giá trị thuộc phiên bản được phép phục vụ theo hợp đồng nghiệp vụ.
- **Entry có thể dùng để ra quyết định**: thêm điều kiện quyền truy cập, giao dịch, định danh nguồn và độ mới đủ chặt.

Một cache hit chỉ chứng minh thao tác lookup đã tìm thấy entry theo semantics provider; không chứng minh cả ba điều kiện trên.

## 3. Mô hình nhất quán: chọn yêu cầu trước khi chọn TTL

### 3.1. Eventual consistency

Hệ thống cho phép đọc bản cũ tạm thời sau cập nhật, nhưng khi không còn thay đổi và các kênh đồng bộ tiếp tục hoạt động, các bản sao dự kiến sẽ hội tụ về trạng thái mới.

TTL **có thể góp phần** làm bản cũ biến mất, nếu loader cuối cùng nạp được dữ liệu hiện hành. Tuy nhiên, một loader liên tục lấy bản cũ từ read replica bị lag hoặc một tầng cache khác có thể kéo dài tình trạng lỗi thời.

### 3.2. Bounded staleness

Nghiệp vụ quy định: sau khi bản mới được commit, các giá trị cũ chỉ được phép phục vụ tối đa `S` giây. Đây là ràng buộc **đối với kết quả được phục vụ**, không phải riêng thời điểm entry hết hạn.

Nếu giới hạn là 5 giây, TTL 30 giây đơn thuần không thể chứng minh yêu cầu. Cần invalidation đáng tin cậy, kiểm tra source version hoặc cách đọc đặc thù khi không chứng minh được độ mới.

### 3.3. Read-your-writes

Một người dùng cập nhật tên sản phẩm rồi lập tức đọc lại. Họ phải thấy tên vừa được lưu hoặc một phiên bản mới hơn. Nếu read path đi qua cache chưa invalidate, họ vẫn có thể thấy bản trước đó trong toàn bộ thời gian TTL.

Cần cơ chế như session minimum revision, đọc nguồn sau ghi, cập nhật cache có kiểm soát hoặc định tuyến đọc tới nơi đáp ứng phiên bản tối thiểu.

### 3.4. Monotonic reads

Client đã từng thấy revision 12 không được thấy revision 11 ở lần đọc sau. Nếu hai replica cache có bản khác nhau, request chuyển instance có thể quay lùi revision dù **cả hai cache đều đang còn TTL**.

Để có monotonic reads, client/gateway cần duy trì hoặc truyền thông tin về revision tối thiểu, hoặc các reader phải dùng một cơ chế phiên bản thống nhất. TTL trên từng instance không thực hiện điều này.

### 3.5. Linearizable/strong consistency

Với quyết định chốt đơn hoặc điều chỉnh hạn mức, mọi thao tác phải tuân thủ các ràng buộc nguồn có thẩm quyền và thứ tự ghi/đọc phù hợp. Không thể đạt được chỉ bằng cách giảm TTL từ 60 giây xuống 1 giây hoặc vài mili giây.

**Thực hành:** ghi rõ điều kiện tối thiểu trên từng loại dữ liệu. “Cần nhất quán” là phát biểu quá mơ hồ để dùng làm tiêu chí thiết kế.

## 4. Hai dòng thời gian: entry age và độ cũ sau commit

Giả sử:

- `t_fill`: lúc cache chứa bản v1.
- `t_commit`: lúc nguồn commit v2.
- `T`: TTL của v1 tính từ `t_fill`.
- `t_expire = t_fill + T`: thời điểm v1 hết TTL trong mô hình một tầng lý tưởng.

Nếu `t_fill ≤ t_commit < t_expire`, thì khoảng thời gian v1 **có thể tiếp tục được phục vụ sau commit** là:

\[
S_{\text{after-commit}}
\lesssim \max(0,\ t_{\text{expire}}-t_{\text{commit}})
\]

Ví dụ `t_fill=0`, `t_commit=0,1s`, `T=60s` thì:

\[
S_{\text{after-commit}}\lesssim 59,9s
\]

Phép tính này chỉ là **chặn trên trong mô hình lý tưởng**: một tầng cache, cache không tự cấp lại TTL cho v1, nguồn được đọc từ bản hiện hành khi refill, không có stale fallback, không có read replica lag và không có race ghi bản cũ trở lại.

### Tại sao cần ghi giả định?

Nếu một loader lấy v1 từ read replica dù primary đã commit v2, rồi nạp lại cache ở `t=60s` với TTL 60 giây, v1 có thể tồn tại tiếp. Khi đó giới hạn 59,9 giây ở trên **không còn áp dụng**.

Nếu lớp L1 lấy v1 từ L2 khi L2 gần hết hạn và cấp TTL mới, hạn tuổi v1 cũng bị kéo dài. Nếu refresh trả stale khi nguồn lỗi mà không giới hạn, thời gian phục vụ v1 có thể vượt xa TTL công bố.

Một phép tính chỉ có ý nghĩa nhất quán khi các điều kiện của nó được kiểm chứng ở **toàn bộ đường đọc**.

## 5. Những giả định tối thiểu để TTL tạo ra một chặn trên độ stale

Trong mô hình giản lược một tầng, TTL `T` có thể giúp giới hạn thời gian dùng bản cũ sau một update chỉ khi **đồng thời** thỏa các giả định:

1. Tại lần nạp ban đầu, loader đọc bản hợp lệ từ nguồn có thẩm quyền.
2. TTL được đo từ lần nạp/ghi, không tự kéo dài bởi các lượt đọc thông thường nếu muốn dùng `expire-after-write`.
3. Sau khi hết TTL, cache **không trả v1 như fresh**, kể cả trong cơ chế fallback.
4. Mọi lần load sau commit đều nhận ít nhất phiên bản đã commit; không bị read replica lag hoặc snapshot cũ.
5. Không có write/refresh/in-flight loader nào đưa v1 trở lại cache sau khi nó hết hạn.
6. Không có tầng cache khác cấp lại TTL cho cùng v1 theo cách kéo dài độ stale.
7. Mốc commit và thời điểm đo độ stale được định nghĩa phù hợp, các thành phần không có sai lệch đồng hồ vượt giả định.
8. Mọi key thực sự phụ thuộc dữ liệu được sửa; không có biến thể khác bị bỏ quên do tenant, locale, permission hoặc aggregation.

Nếu bất kỳ giả định nào sai, TTL không còn cung cấp chặn trên cho **source staleness**. Một số hệ thống có thể đặt TTL nhỏ như lớp phòng vệ cuối, nhưng không nên gọi đó là bảo đảm nhất quán nếu không kiểm chứng những giả định còn lại.

### Phản ví dụ về cache bị cấp lại TTL

```text
t = 0       Redis L2 lưu v1, TTL 60s
t = 0,1     DB commit v2
t = 59      Caffeine L1 miss, đọc v1 từ Redis
            và tự đặt TTL 60s cho L1
t = 60      Redis L2 hết hạn v1
t = 118     Caffeine L1 vẫn trả v1
t = 119     Caffeine L1 mới hết hạn
```

Dù TTL của mỗi tầng chỉ 60 giây, v1 có thể được trả gần **119 giây tính từ lần nạp đầu**, tức gần **118,9 giây sau commit v2**.

## 6. Ranh giới TTL không tương đương ranh giới commit

TTL thường gắn với các sự kiện trong cache:

- Lần `put` đầu tiên.
- Lần `update` một entry.
- Lần truy cập cuối với expire-after-access.
- Lần refresh hoàn tất.
- Lần client gửi lệnh `EXPIRE/PEXPIRE` hoặc API tương đương.

Trong khi đó, hợp đồng dữ liệu thường gắn với:

- Transaction DB commit thành công.
- Snapshot được công bố.
- Quy tắc giá được ban hành.
- Người dùng hoàn tất thao tác ghi.
- Một phiên bản thuật toán/dataset bắt đầu có hiệu lực.

Hai loại mốc này có thể lệch đáng kể. Hãy xác định mốc nào quyết định **sự đúng đắn của kết quả**, và đặt cơ chế theo mốc đó.

### Đừng nhầm xóa vật lý với không phục vụ nữa

Redis có thể dùng cơ chế expire lười biếng/kỳ quét nền, còn Caffeine có thể dọn cấu trúc bộ nhớ sau thời điểm entry đã hết hiệu lực. Entry chưa được giải phóng vật lý không nhất thiết còn có thể lookup như fresh. Việc kiểm tra tuổi phục vụ phải dựa trên **semantics lookup**, không phải chỉ theo số key/bộ nhớ.

## 7. TTL không phản ứng khi DB đổi: write path là điểm mấu chốt

Một trong những nguồn không nhất quán phổ biến nhất là **dual-write**:

```mermaid
sequenceDiagram
    participant Client as Client
    participant Service as Write Service
    participant DB as Database
    participant Cache as Redis/Caffeine
    Client->>Service: Update sản phẩm
    Service->>DB: COMMIT revision 12
    DB-->>Service: Thành công
    Service->>Cache: Invalidate/put entry mới
    Note over Service,Cache: Lệnh cache có thể lỗi hoặc timeout
    Service-->>Client: Kết quả phải nêu đúng trạng thái
```

Nếu DB commit thành công nhưng cache update thất bại, TTL có thể giúp entry cũ biến mất *sau một khoảng* — chỉ khi các giả định về loader/tầng cache đúng. Nó không sửa ngay lệch và không làm hai thao tác DB–cache trở thành một transaction nguyên tử.

### Cách giảm rủi ro

- **Invalidate sau commit:** xóa những key bị ảnh hưởng khi dữ liệu nguồn đã commit. Không invalidate quá sớm rồi để loader nạp lại bản chưa được commit.
- **Outbox/event đáng tin cậy:** cùng transaction nguồn lưu ý định phát event; consumer retry để repair cache khi bước đồng bộ ngoài transaction thất bại.
- **Version-aware cache:** chỉ cho phép entry từ revision hợp lệ; từ chối cập nhật lùi.
- **Read fallback:** nếu thấy cache không được chứng minh đã đồng bộ, đọc nguồn hoặc trả lỗi phù hợp hợp đồng.
- **Đo lag:** theo dõi thời gian từ commit tới lúc mọi đường đọc quan trọng ngừng trả bản cũ.

**Không có bước đơn lẻ nào tự bảo đảm mọi replica thấy giá trị mới đúng thời điểm.** Cần thiết kế toàn tuyến và kiểm thử fault injection.

## 8. Race giữa cache miss, TTL và invalidation

Một tình huống:

1. Request A cache miss, bắt đầu đọc bản v1.
2. Writer B commit v2, sau đó invalidate key.
3. Loader A nhận xong dữ liệu v1, ghi v1 vào cache với **TTL mới**.
4. Request C đọc cache và thấy v1 dù update v2 đã commit.

```mermaid
sequenceDiagram
    participant A as Reader A
    participant Cache as Cache
    participant DB as DB
    participant B as Writer B
    A->>Cache: Cache miss
    A->>DB: Đọc v1
    B->>DB: Commit v2
    B->>Cache: Invalidate
    DB-->>A: Trả v1 sau một khoảng chờ
    A->>Cache: Put v1, TTL mới
    Note over Cache: Bản cũ quay lại với TTL được đặt lại
```

Đây là một ví dụ cho thấy TTL hữu hạn **không loại bỏ race** và thậm chí có thể tạo thêm một cửa sổ stale mới khi loader cũ put lại.

### Các hàng rào cần xem xét

- Key bao gồm `entityRevision` hoặc `datasetGeneration`, reader chọn phiên bản hiện hành theo nguồn tin cậy.
- Kiểm tra version/generation trước khi publish; nếu không còn đúng, bỏ kết quả load cũ.
- Redis/Caffeine dùng cơ chế update có điều kiện hoặc token đã được quản lý; thao tác `GET version → SET` tách rời không đủ atomic.
- Bảo vệ **mọi đường populate**: write-through, cache-aside loader, async refresh, scheduled job, event consumer.
- Kiểm thử thứ tự hoàn tất: loader cũ xong sau writer mới, event đảo thứ tự, retry muộn.

Một điều tinh vi: kiểm tra `revision >= cache revision` không đủ nếu cache **đang trống** do eviction. Lúc đó một loader cũ có thể ghi vào ô trống. Muốn cấm tuyệt đối phải biết *generation/revision tối thiểu* từ nguồn hoặc một dấu mốc tin cậy khác, không chỉ giá trị hiện tại của entry.

## 9. Nhiều tầng cache làm mở rộng miền cần bảo đảm

Một kiến trúc thường gặp:

```text
API instance A -> Caffeine L1 (A) -\
API instance B -> Caffeine L1 (B) --+--> Redis L2 --> PostgreSQL
API instance C -> Caffeine L1 (C) -/
```

Từng L1 có TTL riêng; Redis có expiry riêng; PostgreSQL có phiên bản được commit. Đặt `L1 TTL = 10s` và `L2 TTL = 10s` không đồng nghĩa dữ liệu chỉ cũ tối đa 10 giây, bởi các tầng có thể **nạp lại từ nhau ở các thời điểm khác nhau**.

### Cơ chế phối hợp phù hợp

1. L1 không nên tự **cấp lại toàn bộ tuổi hợp lệ** cho một giá trị gần hết hạn ở L2 nếu giới hạn stale được xác định theo tuổi bản gốc.
2. Có thể truyền `loadedAt/deadline` hoặc remaining TTL theo một chuẩn kiểm chứng được, rồi đặt L1 TTL bằng phần nhỏ hơn của budget cục bộ và phần còn lại.
3. Mọi tầng phải nhận invalidation hoặc sử dụng version/generation đủ tin cậy.
4. Instance mất kết nối event cần có cơ chế resync hoặc ngừng dùng bản không thể xác minh.
5. Với dữ liệu cần đúng tại thời điểm quyết định, bypass L1/L2 khi không đáp ứng ràng buộc.

**Chú ý:** một remaining TTL do Redis cung cấp chỉ nói tới tuổi entry tại Redis. Nó không chứng minh DB chưa đổi; do đó TTL propagation **chưa đủ** cho read-after-write hay linearizability.

## 10. Refresh và stale fallback có thể vượt TTL công bố

Phân biệt ba mốc:

- **Freshness threshold:** từ lúc nào entry đủ điều kiện refresh.
- **Expiration deadline:** từ lúc nào entry không được dùng như bản fresh.
- **Maximum stale deadline:** nếu có stale-while-revalidate/stale-if-error, bản cũ được phép phục vụ tới bao giờ.

Ví dụ cache công bố `refreshAfterWrite = 30s` nhưng loader gặp lỗi trong 10 phút. Nếu provider/ứng dụng tiếp tục phục vụ giá trị cũ khi refresh thất bại, “30 giây” **không còn là giới hạn độ stale**.

Một hợp đồng hợp lệ phải mô tả:

```text
fresh_ttl = 30s
stale_grace = 15s
absolute_max_stale_from_source_commit = 5s  # nếu nghiệp vụ yêu cầu
```

Ba giá trị ở đây **không tự tương thích**: nếu nguồn thay đổi ngay sau lúc cache fill, cho phép stale grace 15 giây vượt giới hạn 5 giây. Phải thiết kế read path biết được phiên bản nguồn hoặc cấm stale vượt ngưỡng nghiệp vụ. Cấu hình minh họa chỉ cho thấy các giới hạn độc lập cần được kiểm tra lẫn nhau.

### Khi không có bản cũ

Một **cold miss** không thể trả stale từ entry chưa tồn tại. Cần đợi nguồn, trả fallback nghiệp vụ rõ ràng hoặc trả lỗi. Đừng đồng nhất “refresh bất đồng bộ” với “API luôn trả nhanh”.

## 11. Read replica lag và nguồn đọc không có thẩm quyền

Nhiều hệ thống dùng primary DB cho write và read replica cho read để giảm tải. Khi replica lag, cache có thể nạp lại **bản cũ sau khi TTL đã hết**:

```text
t=0        DB primary commit revision 12
t=5        Cache key revision 11 hết TTL
t=5,1      Loader đọc replica, replica mới có revision 11
t=5,2      Cache đặt lại TTL 60s cho revision 11
t=50       Reader tiếp tục thấy revision 11
```

Thêm TTL không sửa được việc nguồn nạp chưa đạt version cần thiết.

Đối với read-your-writes hoặc bounded staleness, có thể:

- Định tuyến đọc sau ghi tới primary hoặc replica xác nhận đã bắt kịp revision/LSN phù hợp.
- Truyền minimum acceptable revision từ thao tác ghi tới request đọc.
- Không populate cache nếu dữ liệu đọc được thấp hơn version tối thiểu đã biết.
- Dùng nguồn snapshot bất biến đúng phiên bản khi tính kết quả dẫn xuất.

**Không** suy từ việc “cache miss rồi đọc database” ra “nhận được dữ liệu mới nhất” khi database có nhiều bản sao hoặc đường đọc có thể dùng snapshot cũ.

## 12. TTL không sửa được key thiếu phụ thuộc

Giả sử API danh mục trả kết quả theo tenant và locale, nhưng key chỉ là:

```text
catalog:categories:vi-VN
```

Hai tenant khác nhau có thể dùng cùng key dù payload khác. TTL 1 giây vẫn có thể cho tenant A đọc danh mục tenant B trong khoảng một giây đó; đây là **lỗi danh tính/authorization**, không phải chỉ là độ mới.

Key đúng phải bao gồm các yếu tố làm thay đổi kết quả:

```text
catalog:categories:{tenantId}:{locale}:{projectionVersion}
```

Đối với kết quả tính toán còn phụ thuộc rulesVersion, algorithmVersion, dataset snapshot, timezone hoặc quyền, các yếu tố đó cũng phải được xét.

Nếu key chính xác nhưng một update bảng `category_translation` không invalidate các danh sách đang cache, TTL chỉ là cơ chế *hết hạn dự phòng*. Cần có bản đồ phụ thuộc hoặc version phù hợp để biết **những key nào bị ảnh hưởng**.

## 13. Negative caching và DELETE làm lộ giới hạn TTL

Negative cache lưu kết quả “không tồn tại” để tránh đọc nguồn liên tục:

```text
t=0     GET product P -> DB 404 -> cache NOT_FOUND TTL 30s
t=1     INSERT product P -> DB commit
t=2     GET product P -> cache trả NOT_FOUND
```

TTL đang hoạt động đúng nhưng kết quả sai so với dữ liệu mới. Khi một entity được tạo, phải invalidate negative entry tương ứng hoặc dùng version/generation phù hợp.

Tương tự, sau DELETE:

1. Cache có sản phẩm revision 10.
2. DB commit DELETE revision 11.
3. Cache chưa nhận invalidation nên vẫn trả sản phẩm cũ.
4. Một loader đang nạp revision 10 có thể hoàn tất sau DELETE và tạo lại entry cũ với TTL mới.

### Tombstone và version

Tombstone có revision xóa giúp phát hiện các update cũ hơn và từ chối phục hồi bản đã xóa. Nhưng tombstone cũng có TTL/lifecycle. Nếu tombstone hết hạn trong khi một event cũ đến rất muộn, cơ chế chỉ so với entry cache hiện tại vẫn có thể bị vượt qua. Muốn ngăn tuyệt đối, cần một nguồn revision/generation đáng tin cậy hoặc giới hạn chặt được kiểm chứng cho mọi job/replay.

Không coi negative caching là một thay thế cho kiểm tra quyền. Kết quả `403 Forbidden` thường phụ thuộc người dùng/permission, không nên cache dùng chung bằng key thiếu authorization scope.

## 14. Nhất quán mạnh không thể được “mua” bằng TTL gần bằng 0

Giảm TTL từ 30 giây xuống 1 giây có thể giảm một phần cửa sổ phục vụ cache cũ **trong các điều kiện thích hợp**. Nhưng đồng thời:

- Cache hit rate thường giảm.
- DB/API nguồn chịu thêm request khi miss.
- Một số key nóng có thể tạo cache stampede.
- Đường đọc vẫn có thể lấy bản cũ từ replica lag.
- Clock skew, stale fallback và race loader vẫn tồn tại.
- Gần như không còn lợi ích cache nếu mọi request đều phải nạp lại.

**TTL = 0** đôi khi được ứng dụng dùng để diễn đạt “bypass cache”, nhưng semantics của API/provider không đồng nhất; không được tự chuyển số 0 vào mọi lệnh Redis/SDK và mong hành vi giống nhau. Nếu cần đọc thẳng nguồn, hãy thiết kế **đường bypass minh bạch**.

Ví dụ với quyết định hạn mức thanh toán, đúng đắn có thể đòi hỏi thao tác DB nguyên tử/transaction hoặc service nguồn có thẩm quyền. Một cache TTL 100 ms vẫn có thể chứa snapshot sai tại đúng thời điểm quyết định.

## 15. Cây quyết định: TTL một mình có đủ không?

```mermaid
flowchart TD
    A["Xác định loại dữ liệu và thao tác đọc"] --> B{"Sau write có bắt buộc thấy bản mới ngay?"}
    B -- "Có" --> C["Bảo đảm read-your-writes/authoritative read"]
    B -- "Không" --> D{"Có giới hạn stale sau commit?"}
    D -- "Có" --> E["Chọn version check / event invalidation / bypass khi không chắc"]
    D -- "Không, cho phép eventual" --> F["TTL có thể là một phần chiến lược"]
    C --> G["Chọn transaction, revision, nguồn có thẩm quyền"]
    E --> H["Kiểm tra mọi tầng cache, loader và replica"]
    F --> I["Đo hit rate, staleness và nguồn"]
    G --> J["Thử lỗi, đo SLO và công bố ràng buộc"]
    H --> J
    I --> J
```

Bảng quyết định gợi ý:

| Nhu cầu | TTL đơn thuần | Cơ chế cần xem xét |
| --- | --- | --- |
| Danh mục ít thay đổi, cho phép stale vài phút | Có thể đủ nếu mọi giả định đúng và mất đồng bộ không nguy hiểm | TTL + đo nguồn/đường nạp; thêm invalidation nếu cần |
| Cấu hình sau update phải thấy trong 5 giây | **Không đủ để cam kết** | Outbox/event + version + kiểm tra fallback/lag |
| Người dùng vừa sửa hồ sơ phải đọc lại thấy bản mới | **Không** | Read-your-writes bằng min revision/read bypass/read routing |
| Lượt đọc không được quay lùi revision | **Không** | Monotonic revision token / session guarantee |
| Chốt đơn dựa trên tồn kho/hạn mức | **Không** | Giao dịch/kiểm tra từ nguồn có thẩm quyền |
| Kết quả tính toán theo snapshot bất biến | TTL chủ yếu giúp quản lý dung lượng | Key có dataset/algorithm version; eviction/admission phù hợp |
| Cache chỉ để tăng tốc trang công khai, sai lệch ngắn hạn được chấp nhận | Có thể phù hợp | TTL có giới hạn, không cấp lại sai qua nhiều tầng |

## 16. Thiết kế phối hợp TTL với revision/version

Một hướng tiếp cận là cho nguồn dữ liệu mỗi lần thay đổi tăng một `revision` đơn điệu. Dữ liệu cache lưu:

```json
{
  "tenantId": "t42",
  "productId": "p17",
  "revision": 29,
  "projectionVersion": "product-v3",
  "payload": {
    "name": "Bàn làm việc"
  }
}
```

Đường đọc có thể nhận một **minimumRevision** từ session/request hoặc từ bộ chỉ mục phiên bản có thẩm quyền:

```text
GET product(t42,p17), minimumRevision=29

cache hit revision 28 -> không dùng, đọc nguồn hợp lệ
cache hit revision 29 -> có thể dùng nếu thỏa các điều kiện khác
cache miss             -> nạp từ nguồn và verify
```

Với dữ liệu cần read-your-writes, `minimumRevision` của client là bằng chứng phiên bản thấp nhất được phép trả. Nó không tự chứng minh cache revision 29 là **mới nhất toàn hệ thống** nếu nguồn đã lên revision 30 mà client chưa biết.

### Cẩn thận với việc đọc currentRevision từ cache

Nếu `currentRevision` cũng nằm trong một cache có TTL, nó có thể bị stale như dữ liệu chính. Để đưa ra cam kết chặt, nguồn phiên bản tối thiểu phải đáng tin hoặc có một quy tắc tuổi/snapshot bảo đảm riêng. “Đưa version vào key” giảm va chạm nhưng không đủ nếu reader chọn version cũ do một con trỏ lỗi thời.

### Bảo vệ put và refresh

Redis có thể cần một thao tác **kiểm tra revision và cập nhật nguyên tử** theo kiểu CAS/script tương ứng với schema lưu. Caffeine có thể dùng cơ chế cập nhật có điều kiện trên cache/underlying map phù hợp. Không nên tạo cơ chế:

```text
GET revision
if newRevision >= oldRevision:
    SET value
```

như hai thao tác không nguyên tử rồi cho rằng writer cũ không thể ghi đè writer mới. Có thể có writer xen giữa GET và SET.

**Lưu ý:** nếu cache trống, chỉ so version trong entry hiện tại cũng không chặn được loader từ snapshot cũ. Cần fencing token/generation đáng tin, hoặc xác minh nguồn trước và trong cơ chế publish theo yêu cầu nhất quán thực tế.

## 17. Thiết kế đường ghi sau commit: TTL là lớp dự phòng

Một kiến trúc thường dùng:

```mermaid
sequenceDiagram
    participant Client as Client
    participant App as Service
    participant DB as DB
    participant Outbox as Outbox/Consumer
    participant Cache as Cache
    Client->>App: Update entity
    App->>DB: Transaction: sửa entity + event
    DB-->>App: Commit revision 30
    App-->>Client: Kết quả ghi theo hợp đồng
    Outbox->>Cache: Invalidate/publish revision 30
    Cache-->>Outbox: ACK/Retry
    Note over Cache: TTL vẫn giới hạn vòng đời entry còn lại
```

**Các điểm phải xác minh:**

1. Event được ghi cùng transaction DB nếu muốn tránh mất sự kiện do crash sau commit.
2. Consumer xử lý event trùng, retry và sai thứ tự theo revision; outbox không đồng nghĩa event xử lý tức thời.
3. Nếu một replica không nhận invalidation, đường đọc của replica đó phải có giới hạn stale hoặc cơ chế resync.
4. Cần có phương án khi Redis lỗi: DB đã commit có thể vẫn đúng dù cập nhật cache chưa xong. API không được mô tả sai rằng cả transaction DB đã rollback.
5. TTL chỉ hỗ trợ *tự hết hạn cuối cùng*, không thay thế xử lý lệch sau commit.

Khi kiểm thử write path, phải tạo được tình huống DB commit thành công nhưng Redis timeout, consumer dừng, event đảo thứ tự và loader hoàn tất muộn.

## 18. Caffeine, Redis và Spring Cache nhìn TTL khác nhau

### 18.1. Caffeine trong JVM

Caffeine cho phép đặt expire-after-write hoặc expire-after-access:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();
```

`ProductKey` và `ProductDto` là các kiểu ứng dụng giả định. Cấu hình này giới hạn tuổi entry **trong JVM hiện tại**, không làm các cache ở replica khác nhận cùng revision sau update. `expireAfterAccess` còn có thể giữ hot key dài hơn vì mỗi truy cập hợp lệ làm mới bộ đếm idle; phải tránh dùng nó như “giới hạn cứng 30 giây sau source update”.

Với dữ liệu có tính đúng đắn nhạy cảm, tích hợp invalidation/version thay vì chỉ tăng hoặc giảm TTL cục bộ.

### 18.2. Redis chia sẻ qua mạng

Lệnh Redis ví dụ:

```redis
SET product:t42:p17 "serialized-value-v29" PX 30000
PTTL product:t42:p17
```

`PX 30000` đặt thời hạn tương đối 30.000 ms theo cách Redis quản lý. Nó **không** gắn TTL với DB commit và không kiểm chứng độ mới của payload. `PTTL` chỉ nói về thời gian còn lại của key trên Redis tại thời điểm kiểm tra, không nói nó thuộc revision mới nhất.

Redis expiry có cơ chế vật lý riêng; `TTL/PTTL = -1` nghĩa key tồn tại nhưng không có expiry, `-2` nghĩa key không tồn tại. Một key tồn tại không TTL có thể tích tụ dữ liệu cũ rất lâu nếu không có invalidation. Dù Redis dùng chung giữa nhiều replica ứng dụng, các Caffeine L1 riêng vẫn có thể stale.

### 18.3. Spring Cache

Spring Cache abstraction `@Cacheable`, `@CachePut` và `@CacheEvict` giúp tích hợp lookup/update/invalidation, nhưng **không tự tạo giao dịch nguyên tử** giữa DB và Redis hay bảo đảm các instance đồng bộ ngay khi DB commit.

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductDto findProduct(
    String tenantId, String productId, String locale
) {
    return repository.loadProduct(tenantId, productId, locale);
}
```

Đây là phương thức minh họa. Key phải chứa mọi tham số quyết định output; `repository` và DTO là các phần do ứng dụng định nghĩa. TTL được quyết định bởi CacheManager/provider, không phải bởi `@Cacheable`.

Đặc biệt, dùng `@Transactional` kết hợp `@CacheEvict` trên một method **không đủ** để mặc nhiên kết luận cache evict luôn xảy ra sau khi DB commit: thứ tự advisor, proxy và cấu hình phải được kiểm chứng. Nếu cần kiểm soát sau commit, dùng cơ chế transaction synchronization/outbox được thiết kế có chủ đích.

## 19. Mô hình thời gian kết hợp event và TTL

Một hệ thống có:

- Redis TTL 60 giây.
- Event invalidation dự kiến hoàn tất trong 2 giây.
- L1 Caffeine TTL 10 giây, có nhận event.
- DB primary là nguồn có thẩm quyền.

Giả sử event delivery hoạt động và mọi L1 nhận đúng thông báo, độ stale thực tế có thể gần độ trễ event, **không phải 60 giây**.

Nhưng khi event thất bại:

- Redis có thể còn giữ bản cũ tới thời hạn của nó.
- L1 có thể có bản cũ tới hạn của riêng nó.
- L1 có thể refill từ Redis cũ và cấp lại thời hạn, nếu không có cơ chế truyền deadline.
- Source replica lag hoặc loader cũ vẫn có thể tạo bản stale sau thời điểm đó.

Vì vậy không nên phát biểu:

> “Có TTL 60 giây và event thường đến sau 2 giây, vậy bảo đảm dữ liệu mới trong tối đa 2 giây.”

Thay vào đó, viết:

> “Trong điều kiện event delivery đáp ứng SLO, mục tiêu cập nhật cache trong 2 giây; nếu event lỗi, đường đọc phải có cơ chế ngăn phục vụ bản vượt quá ngưỡng độ mới đã cam kết, và chúng tôi kiểm chứng bằng fault injection.”

Đó là sự khác nhau giữa **mục tiêu vận hành** và **bảo đảm nhất quán**.

## 20. Chọn chiến lược theo dữ liệu và mức độ rủi ro

| Loại dữ liệu | Rủi ro khi đọc stale | Cách tiếp cận |
| --- | --- | --- |
| Nhãn danh mục giao diện | Thường thấp | TTL phù hợp, invalidation khi thay đổi, quan sát độ stale |
| Mô tả sản phẩm | Từ thấp đến vừa tùy nội dung | TTL + event/version nếu cần cập nhật nhanh |
| Quy tắc tính phí | Cao khi ảnh hưởng số tiền | Versioned ruleset, đọc đúng snapshot, kiểm tra ở điểm quyết định |
| Giá đang hiển thị | Tùy chính sách và ràng buộc | TTL có thể dùng để hiển thị; bước giao dịch xác minh nguồn |
| Tồn kho hiển thị | Có thể chấp nhận trễ nhỏ | TTL ngắn/event và ghi rõ tính tham khảo |
| Chốt tồn kho/đặt hàng | Cao | Transaction/kiểm tra tại nguồn có thẩm quyền |
| Hạn mức tài chính | Rất cao | Không dùng TTL làm bảo đảm chính; đồng bộ giao dịch phù hợp |
| Cấu hình phân quyền | Cao do nguy cơ truy cập sai | Invalidations có phiên bản, kiểm tra quyền hiện hành; fail closed khi không xác minh được |
| Kết quả tính toán theo snapshot bất biến | Có thể thấp nếu version xác định | Key chứa snapshot/algorithm version; TTL chủ yếu để quản lý dung lượng |

Lựa chọn này không thay cho phân tích yêu cầu cụ thể. Ví dụ thông tin sản phẩm có thể trở nên nhạy cảm khi nó là danh sách hàng bị thu hồi theo quy định; lúc đó không còn là dữ liệu “chỉ hiển thị” ít rủi ro.

## 21. Cách xác định SLO độ mới thay vì chỉ cấu hình TTL

Hợp đồng cần đo được, ví dụ:

> Trong 99,9% lần cập nhật cấu hình đã commit, không request nào ở các instance đang phục vụ còn trả revision cũ sau 5 giây; với 0,1% còn lại, đường đọc phải phát hiện không chắc chắn và chuyển sang nguồn có thẩm quyền hoặc trả lỗi được định nghĩa.

Đây là **ví dụ SLO giả định**, phải được chủ sở hữu nghiệp vụ chấp thuận. Nếu yêu cầu là bảo đảm cứng “không bao giờ”, ngưỡng 99,9% không đủ và cần cách thiết kế khác.

Các mốc quan sát:

1. `t_commit`: transaction nguồn được xác nhận commit, với revision mới.
2. `t_event`: event update/invalidate được phát và consumer nhận.
3. `t_cache_updated`: từng tầng cache có state mới hoặc entry cũ bị vô hiệu.
4. `t_last_stale_read`: lần đọc cuối thực tế còn trả revision cũ.
5. `t_first_verified_fresh_read`: lần đọc đã được xác minh trả revision hợp lệ.

Một chỉ số hữu ích:

\[
\text{observed stale window} =
\max(0,\ t_{\text{last stale read}} - t_{\text{commit}})
\]

Đo được chính xác khoảng này đòi hỏi đồng hồ/mốc timestamp tin cậy, trace theo request, và biết revision nguồn; nếu wall-clock giữa các node lệch nhau, hãy dùng thời gian quan sát từ một hệ thống có thẩm quyền hoặc cơ chế so sánh revision đủ mạnh. Không lấy hiệu hai timestamp từ các host lệch NTP rồi coi đó là bằng chứng tuyệt đối.

### Những metric nên có

| Metric gợi ý | Cho biết gì? |
| --- | --- |
| `cache_hit_total / cache_miss_total` | Mức hiệu quả lookup, **không** chứng minh giá trị đúng |
| `cache_stale_served_total` | Số request đã trả revision lỗi thời theo phép so hợp lệ |
| `cache_stale_age_seconds` | Độ cũ kể từ source commit khi có dữ liệu đo đáng tin |
| `cache_invalidation_lag_seconds` | Độ trễ event tới các tầng cache |
| `cache_revision_mismatch_total` | Số phát hiện cache revision không phù hợp |
| `cache_load_after_commit_old_total` | Loader nạp bản cũ sau khi đã biết commit mới |
| `cache_refresh_error_total` | Số lần refresh thất bại |
| `cache_l1_l2_generation_gap` | Lệch generation giữa các tầng |
| `db_source_qps / read_replica_lag` | Tải nguồn và trễ replication ảnh hưởng refill |
| `cache_expiration / eviction_total` | Vòng đời entry và áp lực capacity |

Các metric này thường phải được instrument ở service hoặc công cụ giám sát; không giả định Caffeine/Redis/Spring Cache cung cấp đủ sẵn. Tránh gắn raw key, email, user ID hay payload vào nhãn metric có cardinality cao.

## 22. Kiểm thử ranh giới và lỗi để chứng minh thiết kế

Không nên chỉ viết test “đợi TTL rồi cache miss”. Cần kiểm chứng thứ tự cập nhật và tình huống phân tán.

| Kịch bản | Bước mô phỏng | Kỳ vọng khi yêu cầu nhất quán |
| --- | --- | --- |
| Source update ngay sau cache fill | Put v1, commit v2 gần như ngay lập tức | Không trả v1 quá thời hạn stale được phép |
| Update sát expire | Commit đúng lúc v1 chuẩn bị hết hạn | Loader phải lấy bản hợp lệ, không đưa v1 quay lại |
| DB commit thành công, invalidation lỗi | Redis timeout/mất event | Repair/bypass đảm bảo hợp đồng, có cảnh báo |
| Loader cũ hoàn tất muộn | Loader v1 bắt đầu, writer commit v2, loader mới hoàn tất | Không ghi lùi v1 qua version guard |
| Hai writer đảo thứ tự | Commit v2 rồi v3 nhưng publish v3 trước v2 | Cache không lùi từ v3 sang v2 |
| L1 refill từ L2 gần hết TTL | L2 còn v1 chỉ 1 giây, L1 đặt TTL mới | Không cấp lại vượt budget stale |
| Một replica không nhận event | Tắt consumer ở một JVM | Có resync/version/bypass hoặc phát hiện vi phạm |
| Read replica lag | Primary v3, replica chỉ v2 | Không nạp v2 như bản mới nếu có min revision |
| Refresh lỗi kéo dài | Giả lập nguồn lỗi 10 phút | Không trả stale vượt ngưỡng nếu nghiệp vụ không cho phép |
| Negative cache sau INSERT | Cache 404, sau đó thêm bản ghi | Không tiếp tục trả 404 lỗi thời ngoài hợp đồng |
| DELETE và event cũ replay | Xóa revision 5, replay update revision 4 | Không tái tạo bản đã xóa |
| Đổi quyền truy cập | Thu hồi quyền trong DB | Không dùng cache cũ để vượt qua authorization |
| Clock skew | App và Redis lệch thời gian | Không suy tuổi source từ timestamp không được kiểm soát |
| Redis eviction trước TTL | Xóa entry do capacity | Miss nạp lại đúng, không phát sinh dữ liệu sai |

Dùng fake clock/ticker cho test TTL cục bộ, nhưng **đường nhất quán phân tán** phải có test tích hợp với DB/Redis, nhiều instance, timeout và fault injection. Một unit test với in-memory fake cache không chứng minh toàn bộ hành vi của Redis Cluster hay Spring proxy.

## 23. Bài thực hành: cấu hình phí giao hàng

Một hệ thống có kiến trúc:

- PostgreSQL primary cho cập nhật quy tắc phí.
- Read replica có thể lag tối đa 4 giây trong điều kiện bình thường, đôi khi lâu hơn khi sự cố.
- Redis L2 dùng chung, TTL 60 giây.
- Ba instance Java dùng Caffeine L1, TTL 30 giây.
- Một consumer phát event invalidation sau DB commit, nhưng event có thể trễ hoặc mất.
- Nghiệp vụ yêu cầu **mọi phép tính phí mới sau 5 giây kể từ commit phải dùng rulesVersion mới**, nếu không phải từ chối/bypass theo chính sách.
- Hệ thống cần giảm truy vấn DB và duy trì p95 latency hợp lý.

### Câu hỏi

1. Vì sao TTL Redis 60 giây và Caffeine 30 giây không tự bảo đảm giới hạn 5 giây?
2. Một L1 miss và nạp rule cũ từ Redis ở giây thứ 59 có thể giữ bản cũ thêm bao lâu nếu tự cấp TTL 30 giây?
3. Read replica lag có thể khiến cache nạp bản cũ **ngay cả sau** khi TTL đã hết không?
4. Nếu event invalidation bị mất, cách nào giúp phát hiện hoặc tránh phục vụ rulesVersion quá cũ?
5. Dùng versioned key có đủ chưa nếu con trỏ `currentRulesVersion` cũng bị stale?
6. Khi có một phép tính phí dùng cho chốt đơn, cần thêm bước xác minh nào?
7. Các metric và fault injection nào chứng minh thiết kế đáp ứng freshness?

### Gợi ý đối chiếu

- **Câu 1:** TTL bắt đầu từ thời điểm entry được nạp và không biết DB commit; nhiều tầng có thể tái cấp TTL, event có thể mất, nguồn đọc có thể lag.
- **Câu 2:** Nếu L1 nạp bản cũ ở `t=59s` và TTL 30 giây, nó có thể giữ bản đó gần `t=89s` tính từ thời điểm gốc (giả định không invalidate/refresh). Độ stale sau commit phụ thuộc mốc commit cụ thể.
- **Câu 3:** Có. Cache miss rồi đọc replica chưa đồng bộ có thể tạo entry mới chứa revision cũ với một TTL hoàn toàn mới.
- **Câu 4:** Dùng revision/generation đáng tin, kiểm tra min version ở read path, giám sát event lag, repair theo outbox, sampling/audit và bypass khi vượt giới hạn.
- **Câu 5:** Không. Reader có thể chọn chính version lỗi thời. Phải có cách biết current version đủ tin cậy trong khoảng độ mới đã cam kết.
- **Câu 6:** Xác minh quy tắc có thẩm quyền hoặc snapshot đã được nghiệp vụ xác nhận đúng version trước khi chốt, tùy hợp đồng giao dịch; không dùng cache hit làm bằng chứng duy nhất.
- **Câu 7:** Đo từ DB commit đến lượt đọc cuối còn trả rule cũ trên mỗi instance; thống kê stale-served, invalidation lag, revision mismatch, replica lag, source QPS, p95/p99 latency, CPU/cache hit. Thử mất event, replica lag, loader cũ hoàn tất muộn, Redis lỗi và rolling restart.

### Bài tập mở rộng

Thiết kế hai đường API riêng:

- `GET /shipping/preview`: hiển thị phí tham khảo, cho phép cũ 30 giây.
- `POST /orders/confirm`: không được chốt bằng rule sai phiên bản hiện hành.

Xác định key, TTL, behavior khi Redis lỗi, cơ chế version và nguồn đọc cho từng endpoint. Hai đường có thể dùng chung dữ liệu cache để hiển thị, nhưng **không nhất thiết có cùng bảo đảm nhất quán**.

## 24. Checklist trước khi kết luận TTL “đủ an toàn”

- [ ] Đã định nghĩa nguồn có thẩm quyền và thời điểm commit/snapshot có hiệu lực.
- [ ] Đã xác định yêu cầu eventual, bounded staleness, read-your-writes, monotonic reads hay strong consistency.
- [ ] Đã phân biệt tuổi entry với thời gian cache phục vụ revision cũ sau nguồn cập nhật.
- [ ] Đã liệt kê tất cả tầng cache và nơi có thể refill giá trị cũ.
- [ ] Đã kiểm tra nguồn loader: primary, replica, snapshot hay upstream cache.
- [ ] Đã thiết kế event invalidation và cách phục hồi khi event trễ/mất.
- [ ] Đã kiểm soát loader/refresh đang bay và writer publish sai thứ tự.
- [ ] Nếu dùng versioned key, reader có cách biết current/min revision đủ đáng tin.
- [ ] Đã xử lý negative cache, DELETE/tombstone và dependency của aggregate.
- [ ] Đã tách chính sách fresh TTL khỏi maximum stale và xử lý refresh lỗi.
- [ ] Đã xác định khi nào bypass cache hoặc trả lỗi để bảo vệ thao tác quan trọng.
- [ ] Đã kiểm thử Redis/Caffeine/Spring Cache thực tế, không chỉ mock cache.
- [ ] Đã đo stale-served, stale age, invalidation lag, replica lag, hit/miss và source QPS.
- [ ] Đã đánh giá chi phí TTL ngắn: stampede, CPU, băng thông, DB connection và eviction.
- [ ] Có tiêu chí nghiệm thu định lượng và kịch bản lỗi đã diễn tập.

## Kết luận

**TTL chỉ xác định thời hạn một entry được phép tồn tại theo cache policy; nó không tự bảo đảm rằng dữ liệu luôn đồng bộ với nguồn.** Một entry chưa hết TTL có thể đã cũ ngay sau một DB commit. Với nhiều tầng cache, read replica lag, refresh thất bại hoặc loader hoàn tất muộn, bản cũ còn có thể được lưu lại với một TTL mới.

Để đưa ra bảo đảm nhất quán có ý nghĩa, hãy bắt đầu từ **hợp đồng độ mới và mức nhất quán của nghiệp vụ**, rồi kết hợp cache key/version, invalidation sau commit, event/outbox đáng tin cậy, fencing của đường load/refresh, read-your-writes hoặc đọc nguồn có thẩm quyền tại các quyết định quan trọng. TTL vẫn hữu ích cho dung lượng và giới hạn tuổi entry, nhưng cần đo stale age thực tế cùng latency/tải nguồn để chứng minh hệ thống DATA_CACHING đạt hiệu quả mà không đánh đổi tính đúng đắn.
