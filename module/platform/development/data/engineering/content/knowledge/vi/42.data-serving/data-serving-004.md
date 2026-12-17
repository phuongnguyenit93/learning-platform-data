# Thiết kế dữ liệu phục vụ ứng dụng, tìm kiếm và phân tích thời gian thực

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ba kiểu truy cập **ứng dụng giao dịch**, **tìm kiếm** và **phân tích gần thời gian thực**; từ đó chọn mô hình dữ liệu, hệ lưu trữ và cơ chế cập nhật phù hợp.
2. Thiết kế luồng từ nguồn sự thật qua CDC/event streaming, Spark/dbt và materialized read model đến API, search index và OLAP serving, có tính tới retry, replay và dữ liệu đến sai thứ tự.
3. Định nghĩa **serving contract** gồm khóa, schema, freshness, độ trễ truy vấn, độ nhất quán, bảo mật, tính đầy đủ và trách nhiệm sở hữu.
4. Triển khai tư duy về **versioned upsert, delete/tombstone, cache invalidation và reindex** để tránh dữ liệu cũ sống lại khi hệ thống chạy bất đồng bộ.
5. Phân biệt số đo **trạng thái hiện tại (stock)** với **sự kiện trong khoảng thời gian (flow)**; thiết kế cập nhật metric thời gian thực mà không đếm lặp hoặc cộng dồn sai sau update/delete.
6. Thiết kế kiểm thử, monitoring, backfill, rollout và quy trình đối soát để phục vụ dữ liệu chính xác, nhanh, an toàn và có thể vận hành.

## 1. Bài toán: cùng một dữ liệu nguồn nhưng ba trải nghiệm rất khác nhau

Trong Data Engineering, dữ liệu có thể đi từ OLTP, message broker, Spark, dbt và lakehouse tới nhiều người dùng. Dù dùng chung dữ liệu gốc, cách truy cập phục vụ **màn hình ứng dụng**, **ô tìm kiếm** và **dashboard thời gian thực** không giống nhau.

Giả sử một nền tảng quản lý danh sách sản phẩm/dịch vụ có bảng nguồn `listings`. Người dùng cần:

- **Ứng dụng:** mở chi tiết một mục bằng `listing_id`, thấy trạng thái mới và giá được phép hiển thị, cập nhật nhanh khi chủ sở hữu thay đổi.
- **Tìm kiếm:** nhập từ khóa, lọc khu vực, khoảng giá, trạng thái còn hoạt động, phân trang và sắp thứ tự liên quan.
- **Phân tích vận hành:** trong vòng khoảng một phút biết bao nhiêu mục đang hoạt động theo khu vực, thay đổi giá gần đây, tỷ lệ mục đã ngừng hiển thị và số lượt truy cập.

Nếu chỉ tạo một bảng lớn và dùng `SELECT *` cho cả ba mục đích, hệ thống thường gặp vấn đề: truy vấn search chậm, dashboard quét nặng làm ảnh hưởng OLTP, cache không nhất quán hoặc cập nhật đến muộn ghi đè giá mới.

### 1.1. Ma trận yêu cầu truy cập

| Đặc điểm | Ứng dụng / API | Tìm kiếm | Phân tích thời gian thực |
| --- | --- | --- | --- |
| Câu hỏi | “Mục L101 hiện có giá và trạng thái gì?” | “Mục nào ở Hà Nội còn hoạt động và phù hợp từ khóa?” | “Hiện có bao nhiêu mục hoạt động ở từng thành phố?” |
| Mẫu truy cập | Tra khóa, đọc ít bản ghi; đôi khi ghi giao dịch | Full-text, filter/facet, xếp hạng, phân trang | Group by, aggregate, time window, drill-down |
| Độ trễ phản hồi mong đợi | Thường rất thấp ở p95/p99 | Thấp, có thể tốn hơn truy vấn khóa | Thấp cho dashboard nhưng phụ thuộc cardinality và độ tươi |
| Cập nhật | Chú trọng trạng thái mới của bản ghi | Reindex bất đồng bộ, có độ trễ hiển thị | Delta/upsert/retract hoặc microbatch để cập nhật aggregate |
| Mô hình dữ liệu | Hướng tới khóa và nghiệp vụ ứng dụng | Search document, text field, keyword, facet | Fact, dimensions, aggregate, materialized view |
| Sai sót cần tránh | Đọc sai giá/quyền hoặc mất cập nhật | Hiển thị mục đã xóa, lộ tenant, ranking sai | Đếm event lặp như thực thể mới, metric lệch khi sửa/xóa |
| Điểm thực thi | API + service DB/cache + source verification | Search service + index + policy filter | Stream processing + OLAP/warehouse + semantic layer |

Những yêu cầu này là **mẫu thiết kế**, không phải cam kết hiệu năng của bất kỳ sản phẩm cụ thể nào. Một tổ chức phải đo độ trễ và chi phí bằng workload thực tế trước khi chọn công nghệ.

### 1.2. Serving layer không phải source of truth

**Source of truth** là hệ thống hoặc dữ liệu được tổ chức công nhận có thẩm quyền cho một thuộc tính tại một thời điểm, ví dụ giao dịch cập nhật giá trong cơ sở dữ liệu nghiệp vụ. **Serving layer** là cách chiếu dữ liệu đó thành hình dạng dễ đọc.

Một read model có thể bị trễ vài giây, một search index có thể chưa nhận delete, còn OLAP có thể chưa cập nhật aggregation. Vì vậy:

- Đừng coi mọi bản sao phục vụ có thẩm quyền ngang nguồn.
- Đừng dùng chỉ số trong dashboard để xác nhận một giao dịch cần consistency mạnh.
- Đối với hành động nhạy cảm như đặt hàng/đặt dịch vụ theo giá hiện tại, hệ thống giao dịch phải **kiểm lại điều kiện và thực hiện transaction** theo quy tắc nghiệp vụ; search result chỉ phục vụ khám phá.
- Cần công bố freshness và cách xử lý trạng thái chưa đồng bộ cho consumer.

## 2. Chọn hệ lưu trữ dựa trên kiểu truy vấn và ngữ nghĩa

**Không có một storage engine lý tưởng cho mọi kiểu đọc.** Có thể dùng một hệ đa năng nếu khối lượng nhỏ, nhưng khi tải tăng, tách read model theo access pattern thường hiệu quả hơn.

| Lựa chọn | Phù hợp | Không nên giả định |
| --- | --- | --- |
| RDBMS/read replica | Point lookup, query có chỉ mục, transaction, dữ liệu đã chuẩn hóa | Một replica bất kỳ luôn mới nhất hoặc full-text sẽ tốt ở mọi tải |
| Key-value/document store | Truy cập theo khóa, trạng thái hiện tại, JSON document cho API | Tự hỗ trợ join/aggregate phức tạp và mọi consistency mode |
| Cache (ví dụ Redis hoặc cache ứng dụng) | Giảm p95 đọc lặp và tải về DB, TTL theo nhu cầu | Cache là nguồn sự thật, xóa key đồng nghĩa mọi client hết dữ liệu cũ |
| Search engine/inverted index | Full-text, stemming/tokenization, facet/filter, ranking | Là nơi cập nhật giao dịch cuối cùng hoặc thay thế toàn bộ quyền source |
| Real-time OLAP/analytics store | Aggregate nhanh trên dữ liệu nhiều chiều, ingest liên tục | Mọi update/delete luôn tức thì và mọi phép đếm là chính xác tuyệt đối |
| Warehouse/lakehouse + materialized view | Dữ liệu lịch sử, batch/microbatch, truy vấn phân tích đã tổ chức | Luôn đạt p99 vài chục ms với query tùy ý hoặc có indexing tìm kiếm văn bản |
| Event log / Kafka | Phân phối thay đổi, replay và nối nhiều consumer | Broker tự là read API cho trạng thái hiện tại hoặc bảo đảm end-to-end exactly-once |

Không nhất thiết phải triển khai cả bảy loại. Ví dụ một ứng dụng nhỏ có thể dùng PostgreSQL với chỉ mục, materialized view và full-text search tích hợp; chỉ bổ sung search/OLAP engine riêng khi workload, SLA hoặc tính năng chứng minh nhu cầu.

### 2.1. Ba khái niệm thường đi cùng

- **Read model/projection:** biểu diễn dữ liệu được xây từ một hoặc nhiều nguồn để phục vụ truy vấn cụ thể, chẳng hạn `listing_detail_by_id`.
- **CQRS (Command Query Responsibility Segregation):** tách trách nhiệm ghi/command khỏi đọc/query ở mức phù hợp. Không bắt buộc dùng event sourcing hoặc nhiều database; tách có thể bắt đầu từ API và schema.
- **Materialization:** ghi hoặc duy trì sẵn một kết quả truy vấn/aggregate để tăng tốc đọc. Chi phí sẽ chuyển một phần sang lúc cập nhật và lưu trữ.

**Trade-off:** khi tạo nhiều projection, việc đọc nhanh hơn nhưng hệ thống phải quản lý đồng bộ, schema evolution, replay, consistency, quyền và chi phí vận hành của mỗi bản sao.

## 3. Kiến trúc từ sự kiện nguồn đến ba đường serving

Một thiết kế khả thi tách nơi ghi giao dịch khỏi các projection có thể xây lại:

~~~mermaid
flowchart LR
    A["OLTP / nguồn sự thật"] --> B["Outbox hoặc CDC"]
    B --> C["Broker / event stream"]
    C --> D["Normalizer + versioned projection"]
    D --> E["Serving DB + cache"]
    D --> F["Search index"]
    D --> G["Real-time aggregate / OLAP"]
    A --> H["Batch snapshot / lakehouse history"]
    H --> I["Backfill + reconcile"]
    I --> D
    E --> J["Application API"]
    F --> K["Search API"]
    G --> L["Dashboard / analytics API"]
~~~

Đây là **kiến trúc logic**, không phải chỉ dẫn kết nối trực tiếp một process duy nhất tới mọi đích. Có thể có các consumer độc lập, hoặc một lớp trạng thái chung phát ra change events đã chuẩn hóa. Điều quan trọng là mỗi projection phải có quy tắc version, ordering, deletion, retry và rebuild.

### 3.1. Chuyển thay đổi: outbox, CDC hoặc event nghiệp vụ

Các lựa chọn khác nhau ở chứng cứ tạo sự kiện:

- **Transactional outbox:** ứng dụng ghi thay đổi nghiệp vụ và hàng outbox trong cùng transaction database, sau đó một relay gửi event. Giảm nguy cơ thay đổi DB thành công nhưng event không được ghi nhận. Relay vẫn có thể gửi lặp.
- **CDC:** đọc thay đổi từ transaction log/WAL/binlog theo khả năng hệ thống. Cần giữ khóa, operation, source position/sequence và xác định snapshot ban đầu so với change stream.
- **Business event:** ứng dụng phát `ListingPublished`, `PriceChanged` hoặc `ListingDeleted` với semantics miền rõ ràng. Nếu publish không đồng transaction với trạng thái nguồn, cần xử lý nguy cơ dual-write inconsistency.

Cả ba cần thiết kế **at-least-once/replay-safe** trong phạm vi delivery thực tế. Không suy ra consumer có exactly-once effect chỉ vì broker hoặc framework có một cơ chế giao nhận nhất định.

### 3.2. Envelope sự kiện tối thiểu

Ví dụ sự kiện thay đổi listing mang metadata phục vụ định danh và chống lặp:

~~~json
{
  "event_id": "evt-101-v2",
  "event_type": "ListingChanged",
  "occurred_at": "2026-12-16T10:04:00Z",
  "tenant_id": "A",
  "listing_id": "L101",
  "source_version": 2,
  "operation": "UPSERT",
  "payload": {
    "city": "HN",
    "title": "Căn hộ mẫu tại Hà Nội",
    "price_vnd": 1300000,
    "is_active": true
  }
}
~~~

Đây là **hợp đồng minh họa**, không phải định dạng chuẩn bắt buộc. Trong production:

1. Định danh `tenant_id + listing_id` phải là khóa logical ổn định nếu một `listing_id` có thể trùng giữa tenant.
2. `source_version` phải có ngữ nghĩa **tăng đơn điệu cho từng khóa** hoặc tuân theo cơ chế version/sequence đáng tin. Nếu producer tạo version không ổn định, consumer không thể tự suy ra thứ tự đúng.
3. `event_id` giúp nhận diện replay đúng cùng sự kiện, còn version giúp từ chối cập nhật cũ. Hai giá trị giải quyết **hai vấn đề khác nhau**.
4. `occurred_at` là thời điểm nghiệp vụ phát sinh/ghi nhận, không nên tự dùng thay cho source version nếu đồng hồ có thể lệch.
5. Sự kiện xóa tối thiểu phải mang **khóa, operation và version**, ngay cả khi không có payload đầy đủ; projection phải biết cách bảo toàn tombstone.

Nếu có nhiều loại entity, schema, topic, permission hoặc version cần tách, hợp đồng phải làm rõ việc ánh xạ sang read model và quyền truy cập.

### 3.3. Partition, ordering và giới hạn “đúng một lần”

Broker có thể bảo toàn thứ tự **trong partition** theo semantics của nền tảng, không bảo toàn toàn bộ thứ tự giữa các partition. Chọn message key là `tenant_id:listing_id` có thể giúp các thay đổi cùng entity đi vào cùng phân vùng. Tuy nhiên replay, consumer rebalancing, batch snapshot và các nguồn khác nhau vẫn có thể tạo event đến sai thứ tự ở projector.

Do đó:

- Dùng khóa logical để định tuyến và đồng bộ.
- So version/source position trước khi áp cập nhật.
- Áp dụng upsert/delete và ghi checkpoint theo cách tránh **data write thành công nhưng offset chưa commit** gây lặp không kiểm soát.
- Với sink có transaction, kiểm tra cụ thể transaction boundary, retry và lỗi giữa write–ack.
- Với nhiều đích độc lập, không có transaction xuyên mọi hệ thống chỉ nhờ fan-out event; từng projection cần tự phục hồi và đối soát.

## 4. Thiết kế read model cho ứng dụng

Ứng dụng thường yêu cầu tra nhanh, dữ liệu vừa đủ cho màn hình, và hành động có thể xác minh ở hệ thống nghiệp vụ.

### 4.1. Mô hình theo truy vấn, không sao chép nguyên bảng OLTP

Một bảng `serving.listing_detail` có thể gồm:

| Trường | Vai trò | Ghi chú |
| --- | --- | --- |
| `tenant_id`, `listing_id` | Khóa ghép | Không dùng `listing_id` đơn nếu ID không unique toàn hệ thống |
| `source_version` | Chống ghi đè bằng event cũ | Theo thứ tự của nguồn đã xác thực |
| `title`, `city` | Dữ liệu hiển thị | Chuẩn hóa tên địa danh và locale |
| `price_vnd` | Giá dạng số nguyên VND | Không lưu/so sánh dạng chuỗi đã format |
| `is_active` | Đủ điều kiện hiển thị | Phải kết hợp với quyền và trạng thái xóa |
| `is_deleted` | Tombstone logic | Không trả entity đã bị xóa |
| `source_updated_at` | Thời điểm dữ liệu nguồn thay đổi | Không thay thế version |
| `projected_at` | Thời điểm projection cập nhật | Phục vụ freshness |
| `classification`/visibility | Thuộc tính phục vụ quyền | Phải có nguồn đáng tin; không tự coi tag là enforcement |

Các trường rất ít thay đổi có thể được cache; trường liên quan quyết định giao dịch phải được kiểm lại ở nơi có thẩm quyền.

### 4.2. Versioned upsert và tombstone

Một thuật toán projector khái niệm:

~~~text
handle(event):
  validate_schema_and_identity(event)
  key = (event.tenant_id, event.listing_id)
  state = read_current_state_including_tombstone(key)

  if event.event_id was already applied:
      acknowledge_without_changing_state()

  else if state exists and event.source_version <= state.source_version:
      record_stale_or_duplicate_event()
      acknowledge_without_changing_state()

  else:
      if event.operation == DELETE:
          new_state = tombstone(key, event.source_version)
      else:
          new_state = merge_validated_payload(event, key, event.source_version)
      atomically_write_state_and_idempotency_marker_when_possible()
      publish_projection_change_if_contract_requires()
~~~

**Quan trọng:** `merge_validated_payload` không được tùy tiện lấy giá trị `NULL` trong DELETE event để xóa nhầm các trường cần phục vụ audit. Nếu payload là **partial update**, phải định nghĩa patch semantics; nếu payload là snapshot đầy đủ, phải kiểm đủ trường bắt buộc. Không trộn hai kiểu event mà không ghi rõ.

Giữ tombstone hoặc watermark/version của khóa trong thời hạn đủ để chống **resurrection** khi bản ghi cũ được replay. Nếu buộc xóa tombstone theo retention, phải có cách xây lại hoặc đối chiếu version cao nhất từ nguồn; xóa tombstone quá sớm có thể khiến `L103 v1` “sống lại” sau `DELETE v2`.

### 4.3. Cập nhật đúng khi có retry và thao tác đồng thời

Một `MERGE` SQL minh họa cho engine hỗ trợ transaction và cú pháp tương ứng:

~~~sql
-- staging đã được deduplicate: tối đa một bản ghi/version mới
-- cho mỗi (tenant_id, listing_id), bao gồm is_deleted.
MERGE INTO serving.listing_detail AS dst
USING staging.listing_changes_latest AS src
ON dst.tenant_id = src.tenant_id
   AND dst.listing_id = src.listing_id
WHEN MATCHED AND src.source_version > dst.source_version THEN
  UPDATE SET
    dst.source_version = src.source_version,
    dst.title = src.title,
    dst.city = src.city,
    dst.price_vnd = src.price_vnd,
    dst.is_active = src.is_active,
    dst.is_deleted = src.is_deleted,
    dst.source_updated_at = src.source_updated_at
WHEN NOT MATCHED THEN
  INSERT (
    tenant_id, listing_id, source_version, title, city,
    price_vnd, is_active, is_deleted, source_updated_at
  )
  VALUES (
    src.tenant_id, src.listing_id, src.source_version, src.title,
    src.city, src.price_vnd, src.is_active, src.is_deleted,
    src.source_updated_at
  );
~~~

Ví dụ này **không** phải phép xử lý mọi CDC delete/partial patch: cần chuẩn hóa sự kiện DELETE thành bản ghi tombstone có trường phù hợp, chống ghi đè bằng version không mong muốn, kiểm unique trong staging, và đánh giá concurrency. Một số hệ thống không hỗ trợ `MERGE` giống nhau hoặc không kiểm version atomic trong các hình thức ghi; phải dùng primitive điều kiện/transaction của nền tảng đang triển khai.

**Hợp đồng API:** nếu API cần cho biết read model có thể stale, có thể trả version/last-updated metadata nội bộ theo thiết kế bảo mật. Nếu command cập nhật giá vừa thành công nhưng projection chưa tới, ứng dụng có thể đọc source sau write, dùng session consistency hoặc trả trạng thái “đang đồng bộ”; không giả vờ projection luôn cập nhật ngay.

### 4.4. Cache không được trở thành nguồn cập nhật sai

Một cache theo key `tenant_id:listing_id` giúp giảm tải đọc; nhưng TTL và invalidation là một phần của consistency contract:

- **Cache-aside:** API kiểm cache, miss thì đọc serving DB và nạp cache. Có thể trả stale trong khoảng TTL.
- **Event-driven invalidation:** khi read model cập nhật, xóa hoặc cập nhật cache. Nếu invalidation thất bại, dữ liệu cũ vẫn có thể tồn tại.
- **Version-aware cache:** nếu store/cache hỗ trợ, không cho bản v1 ghi đè bản v2 trong race giữa các request.
- **Negative caching:** cache “không tồn tại” chỉ trong thời hạn ngắn và không che bản ghi mới quá lâu.
- **Authorization:** không cache cùng một kết quả có lọc quyền rồi trả cho tenant khác; key phải chứa đầy đủ phạm vi truy cập hoặc chỉ cache dữ liệu không phụ thuộc principal.

Với giá/trạng thái ảnh hưởng đặt hàng, API hành động phải xác minh ở transaction authority, kể cả khi detail page được phục vụ từ cache.

## 5. Thiết kế dữ liệu cho tìm kiếm

Tìm kiếm cần một **document model** được tối ưu cho tokenization, ranking, filter và faceting, không chỉ copy từng hàng SQL.

### 5.1. Search document và indexing

Ví dụ document dành cho tìm kiếm trong một tenant:

~~~json
{
  "_id": "A:L101",
  "tenant_id": "A",
  "listing_id": "L101",
  "source_version": 2,
  "title": "Căn hộ mẫu tại Hà Nội",
  "title_keyword": "Căn hộ mẫu tại Hà Nội",
  "city_code": "HN",
  "price_vnd": 1300000,
  "is_active": true,
  "is_deleted": false,
  "indexed_at": "2026-12-16T10:04:10Z"
}
~~~

Trường `title` có thể được phân tích để hỗ trợ tìm từ khóa, `title_keyword` dùng match chính xác/sort theo nhu cầu; `city_code` và `tenant_id` phù hợp filter/facet; `price_vnd` là số cho range/sort. **Mapping, analyzer, ngôn ngữ tiếng Việt và phiên bản search engine** phải được thử trên dữ liệu thực tế. Không giả định tokenizer mặc định hiểu mọi biến thể dấu, tách từ và tên riêng tiếng Việt.

Một schema thiết kế tốt cần quyết định:

- Trường nào **searchable text**, trường nào là **keyword/filter/sort**, trường nào là **numeric/date**.
- Có cần xử lý dấu tiếng Việt, synonym, autocomplete/prefix và lỗi gõ không.
- Dữ liệu hiển thị nào cần nằm trong index và dữ liệu nào nên được lấy tiếp từ serving DB.
- Có cần facet đếm theo khu vực, trạng thái, loại sản phẩm và mức giá không.
- Cần chống truy vấn trả các document tenant khác hoặc tài sản đã ngừng hiển thị ra sao.

### 5.2. Text search, filter, ranking và vector search

**Lexical/full-text search** dùng cấu trúc inverted index, token và độ liên quan để tìm các tài liệu phù hợp từ khóa. **Filter** áp ràng buộc chính xác như tenant, thành phố, mức giá, trạng thái; **ranking** sắp thứ tự giữa những kết quả đủ điều kiện.

Với search kết hợp vector/semantic khi được chọn, cần lưu embedding và version model phù hợp, kiểm đánh giá offline/online về relevancy, chi phí index/query và chính sách dữ liệu. Vector similarity **không tự thực thi quyền**; filter tenant và visibility vẫn là điều kiện bắt buộc ở mỗi truy vấn, kể cả với truy vấn approximate nearest neighbor.

Không để “tìm kiếm gần nghĩa” thay đổi điều kiện chính xác như `price_vnd <= 1500000` hoặc `is_active=true`. Ranking có thể được tối ưu, còn ràng buộc bảo mật/trạng thái phải được bảo đảm.

### 5.3. Điều kiện truy vấn bắt buộc

Một request tìm kiếm “căn hộ Hà Nội giá dưới 1.500.000 VND” của principal thuộc tenant A có thể hiểu:

~~~text
query:
  text: "căn hộ Hà Nội"
  filters:
    tenant_id: trusted_principal.tenant_id
    city_code: "HN"
    price_vnd: [0, 1500000]
    is_active: true
    is_deleted: false
  sort:
    relevance: descending
  page:
    cursor: opaque_search_cursor
~~~

Đây là pseudocode, không phải DSL riêng của Elasticsearch/OpenSearch/Solr. **`tenant_id` phải lấy từ entitlement đáng tin**, không từ một tham số do user tùy ý gửi mà không được xác thực. Search API phải kiểm giới hạn dữ liệu ở backend, và phải xét khả năng người dùng truy cập trực tiếp index hoặc service account đặc quyền.

### 5.4. Event update/delete và việc index cũ “sống lại”

Một failure mode phổ biến:

1. Index đã nhận `L104 v2` với giá 1.400.000.
2. Một event `L104 v1` đến trễ sau đó với giá 1.500.000.
3. Consumer ghi đè không kiểm version → search hiển thị giá cũ.

Giải pháp là so **version/sequence** trước khi index; dùng cơ chế external versioning/conditional update khi engine hỗ trợ, hoặc cập nhật state versioned ở projector đáng tin rồi phát projection change đã được kiểm. Với delete, phải ghi tombstone hoặc điều kiện chống replay, không chỉ thực hiện một lệnh delete không giữ dấu version.

Search index có thể được **rebuild** từ snapshot được xác minh, nhưng trong quá trình rebuild vẫn có CDC mới. Quy trình cần:

- Chốt snapshot với checkpoint/source position.
- Tạo index mới ngoài đường serving (ví dụ versioned index).
- Nạp snapshot và catch up changes kể từ checkpoint theo thứ tự/version.
- Đối soát số tài sản active, các mẫu query và quyền.
- Chuyển alias/route khi index mới đạt điều kiện.
- Giữ phương án rollback và xử lý old index/retention theo chính sách.

Nếu chỉ chép snapshot rồi đổi alias mà bỏ sự kiện phát sinh trong lúc chép, search sẽ thiếu cập nhật hoặc resurrect bản ghi đã xóa.

### 5.5. Phân trang và chất lượng tìm kiếm

- Dùng stable sort và cursor/search-after theo tính năng engine khi phân trang sâu; offset lớn có thể tốn chi phí hoặc tạo kết quả thiếu/lặp nếu index đổi giữa hai trang.
- Nếu yêu cầu kết quả nhất quán trong một phiên phân trang, xét point-in-time snapshot hoặc session token mà engine hỗ trợ.
- Đánh giá precision/recall theo tập truy vấn được gán nhãn, zero-result rate, click-through và query latency; số click cao không tự chứng minh ranking tốt.
- Facet count có thể bị ảnh hưởng bởi filter, index refresh, aggregation approximation và quyền tenant; phải ghi rõ semantics.
- Không công bố tổng số document/term hoặc autocomplete gợi ý tiết lộ tài sản không được phép thấy.

## 6. Thiết kế lớp phân tích gần thời gian thực

Ứng dụng thường hỏi **một tài sản hiện tại**, còn analytics hỏi **nhiều tài sản và các diễn biến theo thời gian**. Phải phân biệt hai loại metric.

### 6.1. Stock metric và flow metric

| Loại | Ví dụ | Cách tính |
| --- | --- | --- |
| **Stock / trạng thái tại thời điểm** | Số listing đang hoạt động lúc 10:10 | Đếm trạng thái mới nhất của từng khóa, sau upsert/delete |
| **Flow / sự kiện trong khoảng** | Số listing mới tạo trong giờ 10:00–11:00 | Đếm sự kiện CREATE hợp lệ, dedup theo event hoặc entity logic |
| **Transition metric** | Số listing chuyển ACTIVE → INACTIVE | Xét chuyển trạng thái thực giữa version cũ và mới |
| **Aggregate state** | Tổng/giá trung bình của listing active theo thành phố | Cập nhật khi xuất hiện/chỉnh sửa/ngừng/xóa listing |
| **Behavioral event** | Số search requests, clicks, checkout attempts | Đếm event theo hợp đồng riêng, có quy tắc chống lặp và lọc bot |

Ví dụ nhận `PriceChanged` cho một listing đang active **không được tăng active count**; nhưng có thể phải cập nhật tổng giá. Nhận `DELETE` phải làm active count giảm nếu tài sản trước đó đang active, đồng thời trừ giá của nó khỏi tổng giá.

Một dashboard “số mục đang active” không thể tính bằng `COUNT(ListingCreated)` trừ khi lịch sử có logic cập nhật/hủy đầy đủ. Với dimension thay đổi thường xuyên, stateful computation hoặc định kỳ materialize snapshot phù hợp hơn cộng ngây thơ tất cả event.

### 6.2. Cập nhật aggregate bằng delta trước/sau

Giả sử aggregate theo `tenant_id, city_code` giữ `active_count` và `sum_active_price_vnd`. Với mỗi version hợp lệ của listing, projector có thể tính:

~~~text
old = current_state(key)                 # Có thể là missing/tombstone
new = apply_versioned_event(old, event)  # Chỉ nếu version mới hơn

if old is active and not deleted:
    delta[(old.tenant, old.city)].count -= 1
    delta[(old.tenant, old.city)].price -= old.price_vnd

if new is active and not deleted:
    delta[(new.tenant, new.city)].count += 1
    delta[(new.tenant, new.city)].price += new.price_vnd

atomically_apply_state_and_deltas_if_supported()
~~~

Cách “trừ trạng thái cũ, cộng trạng thái mới” xử lý được thay đổi giá, thành phố, trạng thái và xóa. Nhưng điều kiện rất quan trọng là **cùng event không được áp delta hai lần**, và state update + aggregate update phải có cơ chế transactional/idempotency hoặc reconciliation khi đích không hỗ trợ atomic cross-store.

Nếu aggregate và read model nằm ở **hai hệ độc lập**, có thể phát `projection_state_changed` chứa `before/after` hoặc delta có ID ổn định; aggregate consumer phải dedup theo change ID và có khả năng replay. Không thể giả định một transaction SQL bao trùm cả key-value store, search index và real-time OLAP.

### 6.3. Event time, processing time và cập nhật kết quả cửa sổ

- **Event time:** thời điểm thay đổi hoặc hành vi xảy ra tại nguồn.
- **Ingest/processing time:** lúc consumer tiếp nhận và xử lý.
- **Watermark/allowed lateness:** quy ước mà stream processor dùng để quản lý cửa sổ có event đến trễ. Watermark không tự bảo đảm nguồn đã phát đủ mọi sự kiện.
- **Commit/visible time:** lúc aggregate được ghi và truy vấn nhìn thấy.

Với flow metric như số lượt click theo phút, cần windowing và chiến lược late events: cập nhật lại window cũ, cho phép correction, hoặc khóa window sau thời hạn có chính sách. Dashboard phải biết một phút đang **provisional** hay **finalized**; không nên so cửa sổ chưa chốt với số liệu đã chốt rồi báo “traffic giảm”.

Với stock metric như `active_listings`, các event cũ không được đảo trạng thái hiện tại khi version thấp hơn. Tuy nhiên nếu cần ảnh chụp lịch sử “active tại 10:03”, phải có versioned history hoặc event-time state phục vụ as-of query, không chỉ bảng current.

### 6.4. Kiểu truy vấn OLAP và materialized views

Mô hình logic có thể bao gồm:

- `fact_listing_changes`: lịch sử sự kiện/đổi trạng thái đã dedup, dùng audit và phân tích flow.
- `dim_listing_current`: trạng thái hiện tại của listing, bao gồm version/tombstone cần thiết.
- `agg_active_listings_by_city`: tổng số và tổng giá listing active theo thành phố/tenant ở thời điểm cập nhật.
- `fact_search_interactions`: sự kiện truy vấn/click, có phân loại privacy và chính sách retention riêng.

Ví dụ SQL **cho một snapshot current đã được xác minh**, không phải cú pháp incremental materialization của mọi OLAP engine:

~~~sql
SELECT
    tenant_id,
    city_code,
    COUNT(*) AS active_count,
    SUM(price_vnd) AS sum_active_price_vnd,
    AVG(price_vnd) AS avg_active_price_vnd
FROM serving.listing_detail
WHERE is_active = TRUE
  AND is_deleted = FALSE
GROUP BY tenant_id, city_code;
~~~

Để cập nhật nhanh, hệ thống có thể duy trì aggregate theo sự kiện thay vì quét toàn bộ bảng mỗi giây. Khi sử dụng `AVG`, nên lưu **tổng và số lượng** làm trạng thái cộng dồn rồi tính `sum/count`, thay vì cộng trực tiếp các giá trị trung bình của nhiều nhóm.

### 6.5. Chi phí và tính chính xác của phép đo

Một số real-time OLAP engine hỗ trợ approximate distinct count, sketches hoặc tính toán phân tán. Điều này hữu ích cho dataset rất lớn, nhưng các metric như số tiền giao dịch cần chính xác theo đơn vị thường không được chấp nhận phép cộng xấp xỉ.

Khi yêu cầu `COUNT(DISTINCT user_id)`, cần phân biệt:

- Exact count với chi phí bộ nhớ/compute và khả năng update/delete.
- Approximate count có sai số và khó hỗ trợ retract tùy cấu trúc.
- Privacy restriction với `user_id`, tránh lộ định danh trong query/log.

Một detector chất lượng phải đối chiếu kết quả aggregate với nguồn có thẩm quyền trên cửa sổ đủ hoàn tất. Query nhanh nhưng đếm duplicate vẫn không đạt mục tiêu serving.

## 7. Nhất quán và độ mới: định nghĩa bằng hành vi, không bằng khẩu hiệu

Một sản phẩm dữ liệu có thể cần nhiều mức consistency cùng lúc:

| Tình huống | Kỳ vọng hợp lý | Cách thiết kế |
| --- | --- | --- |
| Cập nhật giá trên màn hình chủ sở hữu | Sau khi ghi thành công, chủ sở hữu thấy giá mới theo trải nghiệm đã hứa | Source read, read-your-writes, version token hoặc API phản hồi dữ liệu đã commit |
| Kết quả tìm kiếm sản phẩm | Giá/trạng thái có thể chậm một khoảng được công bố | Async index, freshness SLO, verification tại bước giao dịch |
| Dashboard active count | Cập nhật theo giây/phút theo SLO, có thể provisional | Streaming projection/materialized aggregate, late-event policy |
| Báo cáo tài chính đã chốt | Dữ liệu phải đối soát và có snapshot/version ổn định | Batch close, quality gate, audited snapshot |
| Quyền truy cập/thu hồi quyền | Không được tiếp tục trả dữ liệu cho principal đã bị thu hồi | Enforcement tại API/engine, kiểm cache/token/index và negative tests |

**Strong consistency**, **eventual consistency** và **read-your-writes** là những tính chất khác nhau theo phạm vi và hệ thống. Một cache cập nhật bất đồng bộ không tự có strong consistency với OLTP; không thể lấy p95 “event đã đến broker” làm mốc “API đã trả giá mới”.

### 7.1. Latency budget và freshness budget

Giả sử **mục tiêu minh họa** của một tổ chức:

- API tra cứu một listing: `p95 <= 150 ms`.
- Tìm kiếm có filter: `p95 <= 300 ms`.
- Thay đổi listing hợp lệ xuất hiện ở search: `p95 <= 60 s` kể từ source commit.
- Aggregate active listings xuất hiện trên dashboard: `p95 <= 60 s`.
- Dữ liệu tài chính đã chốt: kiểm đúng trước công bố, không bị buộc theo SLO 60 giây trên.

Đây là **mục tiêu do nhóm tự chọn** cho bài tập, không phải thông số mặc định của database hay engine. Cần đo theo cả p95/p99, chia theo tenant, query shape, số lượng kết quả và tải cao điểm.

Với một thay đổi, độ trễ từ commit đến search có thể phân rã:

`T_visible - T_commit = T_CDC + T_queue + T_project + T_index_refresh + T_serving_visibility`

Các thành phần có thể chồng lấn tùy thiết kế, nên biểu thức là **mô hình đo logic**, không phải công thức cộng thời lượng tuyệt đối cho mọi runtime. Timestamp và correlation ID cần được ghi chính xác để tránh double-counting.

### 7.2. Những chỉ số đo sai dẫn đến kết luận sai

- **Consumer lag thấp** không bảo đảm index đã refresh hoặc BI đã cache lại.
- **HTTP 200 từ ingest endpoint** không chứng minh document đã được tìm thấy.
- **Job COMPLETE** không chứng minh output chính xác hoặc không có stale version.
- **`MAX(updated_at)` mới** trên một bảng không chứng minh tất cả các partition/tenant đủ mới.
- **p95 tốt** có thể che một số tenant hay query loại đặc biệt có p99 rất tệ.
- **Số message ingest** không bằng số entity hiện tại khi có update, delete và replay.

Một freshness SLO phải nêu rõ **mốc nguồn**, **mốc nhìn thấy được**, **tập entity**, **tỷ lệ phần trăm**, **cửa sổ đo** và cách xử lý event bị reject/hợp lệ.

## 8. Data contract, schema evolution và tái xây dựng projection

Serving model là **giao diện dữ liệu** tới ứng dụng, search và BI. Thay đổi schema hoặc semantics có thể phá consumer dù source DB vẫn vận hành bình thường.

### 8.1. Serving contract cần công bố gì?

| Nhóm | Nội dung tối thiểu | Ví dụ |
| --- | --- | --- |
| API/schema | ID, trường trả về, kiểu, nullability, enum | `price_vnd` là số nguyên VND, không chuỗi |
| Identity/version | Khóa logic, source version, update semantics | `tenant_id + listing_id` và version tăng |
| Visibility | Điều kiện active/deleted và quyền tenant | Chỉ tài sản trong phạm vi entitlement |
| Query semantics | Filter, sort, search analyzer, locale, facet | City exact match, title full-text |
| Freshness | SLO commit-to-visible theo đường serving | Search p95 <= 60 giây |
| Consistency | Cách xử lý stale, read-after-write, late/delete | Booking kiểm source, search eventual |
| Data quality | Unique, non-null, phép đối soát và kiểm version | Không hai bản current cho cùng khóa |
| Governance | Owner, classification, retention, xóa, audit | Field email không đưa vào index công bố |
| Change policy | Contract version, migration và rollback | Index v2 song song với v1 trong rollout |

Một file schema không đủ để chứng minh bảo mật hay freshness; contract phải được liên kết với **test runtime, deploy gate và monitoring**.

### 8.2. Các thay đổi cần đánh giá

- Thêm field nullable có thể tương thích với API consumer chọn field, nhưng có thể phá parser strict hoặc làm lộ thông tin mới trong `SELECT *`.
- Đổi `price_vnd` từ integer sang formatted string có thể phá range filter, sort và phép tính OLAP.
- Đổi ngữ nghĩa `is_active` khiến search, app và metrics hiểu khác nhau dù schema giữ nguyên.
- Chuyển từ delete vật lý sang tombstone cần thay đổi projector, reindex và kiểm retention.
- Đổi analyzer hoặc synonym có thể thay ranking và facet; cần đo search relevance, không chỉ parse config.
- Thay timezone/window định nghĩa làm dashboard đổi số liệu lịch sử.
- Đổi message key hoặc cách tạo source version có thể phá thứ tự processing và idempotency.

### 8.3. Expand–migrate–contract cho serving

1. **Expand:** bổ sung schema/index v2 hoặc trường mới mà không phá API hiện tại.
2. **Backfill:** xây projection mới từ snapshot/version đã xác minh, đồng bộ CDC đến watermark/checkpoint cần thiết.
3. **Validate:** contract tests, row/count/checksum, event replay, search relevance, p95/p99, negative security tests.
4. **Canary:** định tuyến một tỷ lệ traffic hoặc consumer được chọn sang v2; so kết quả trên cùng cohort.
5. **Switch:** chuyển API route/index alias theo kế hoạch, giữ khả năng rollback khi dữ liệu v1 còn hợp lệ.
6. **Contract:** chỉ bỏ v1 khi consumer đã chuyển, không còn nhiệm vụ backfill/rollback phụ thuộc và retention cho phép.

Với event log retention không đủ để replay từ đầu, phải có **snapshot toàn vẹn và cơ chế CDC continuity**; một projection mới không thể tự xây lại lịch sử đã mất.

## 9. Bảo mật và quyền riêng tư phải đi theo mọi bản sao phục vụ

Một read model nhanh nhưng làm lộ dữ liệu sai tenant là thất bại nghiêm trọng. Phải thiết kế quyền cho mọi đường đọc, không chỉ màn hình chính.

### 9.1. Kiểm soát tenant và cột/hàng

- Xác thực principal qua hệ thống được tin cậy và ánh xạ sang tenant/role entitlement.
- Áp row-level filter và column masking/allowlist ở **điểm thực thi đáng tin**: API, query engine hoặc catalog hỗ trợ.
- Search index/OLAP có thể chạy với service principal có phạm vi rộng; cần thử filter và isolation của từng request. Nếu engine không thực thi policy cấp hàng/cột, service layer phải chịu trách nhiệm và chặn đường truy cập index trực tiếp.
- Tránh lưu trường PII trong index nếu chỉ cần tìm theo thuộc tính công khai; đánh giá logs, query analytics và autocomplete.
- Không dựa vào tham số `tenant_id` do client tự gửi để quyết định quyền.
- Kiểm quyền khi xuất CSV, tải index snapshot, cache, search suggestion và BI extract; không để API an toàn nhưng object storage mở rộng.

### 9.2. Delete, retention và quyền xóa

Khi nguồn xóa một listing hoặc đáp ứng yêu cầu xóa dữ liệu hợp lệ:

1. Ghi nhận delete với ID/version và provenance rõ ràng.
2. Ngăn listing xuất hiện trong API/search ngay khi projection áp tombstone theo khả năng hệ thống.
3. Cập nhật aggregate state (trừ số lượng/giá trước đó nếu áp dụng).
4. Xử lý cache, materialized view, export, checkpoint và bản sao theo chính sách.
5. Giữ hoặc quản lý tombstone/version đủ để tránh event cũ resurrect.
6. Rà soát retention ở broker, DLQ, logs và backup; việc xóa vật lý có thể tuân theo thời gian/quy trình cụ thể thay vì biến mất ngay ở mọi nơi.

Không mặc định một lệnh `DELETE` trên search index đã xóa mọi bản sao trong lakehouse, queue hoặc backup. Lineage giúp tìm tài sản downstream nhưng không tự thực thi xóa.

### 9.3. Giới hạn dữ liệu truy vấn và đo lường hành vi

Tìm kiếm, clickstream và analytics thường chứa hành vi người dùng. Nên chỉ thu thuộc tính cần thiết, tránh đưa raw query có PII vào log hoặc dashboard truy cập rộng, có thời hạn lưu và kiểm soát truy cập. Các phép phân tích theo nhóm nhỏ có thể tiết lộ cá nhân ngay khi chỉ chia sẻ aggregate; cần đánh giá điều kiện công bố phù hợp.

## 10. Reliability, quan sát và vận hành DataOps

Phần khó của data serving không chỉ là viết pipeline lần đầu, mà là giữ ba projection ổn định khi nguồn đổi schema, broker lag, index lỗi, Spark restart hoặc có backfill.

### 10.1. Mỗi đường phục vụ cần SLI riêng

| SLI/metric | Cách đo đúng phạm vi | Vì sao cần |
| --- | --- | --- |
| API availability/error | Thành công/yêu cầu hợp lệ, phân loại timeout và lỗi server | Phân biệt serving outage với dữ liệu sai |
| API p95/p99 latency | Từ request đến response, theo endpoint và tải | Phát hiện truy vấn key/cache xuống cấp |
| Search query p95/p99 | Kể cả filter, sort, facet, pagination | Tìm các query nặng |
| Index freshness | `visible_at - source_committed_at` cho change hợp lệ | Không nhầm broker ack với kết quả tìm được |
| OLAP freshness | Mốc snapshot/aggregate được thấy ở dashboard - mốc nguồn | Đánh giá near-real-time thực tế |
| Projection completeness | Entity/version kỳ vọng có mặt / entity/version đủ điều kiện | Phát hiện data loss hoặc bỏ sót update |
| Stale-version rejection | Số event thấp version bị bỏ và xu hướng | Phát hiện out-of-order bất thường |
| Duplicate/event replay rate | Số duplicate đúng nghĩa / tổng event nhận | Theo dõi producer/retry |
| Tombstone compliance | Entity đã delete vẫn có thể truy cập / entity đã delete trong cửa sổ kiểm | Phát hiện resurrection và lỗi index/cache |
| Reconciliation drift | Chênh lệch count/sum/checksum trên cùng snapshot | Phát hiện silent data correctness issue |
| Queue/consumer lag và DLQ | Backlog, tuổi message cũ nhất, số event lỗi | Tìm điểm nghẽn của pipeline |
| Search relevance/zero result | Tập query đã gán nhãn, quality và zero-result rate | Tránh chỉ tối ưu latency nhưng giảm chất lượng kết quả |

**Không nên tuyên bố toàn hệ thống tốt chỉ vì một SLI đạt.** Search có thể nhanh nhưng kết quả cũ, OLAP có thể mới nhưng đếm lặp, API có thể hoạt động nhưng thiếu quyền tenant.

### 10.2. Runbook khi một projection tụt lại

Nếu search index chậm nhưng application read model và aggregate vẫn đúng:

1. Xác nhận nguồn có đang phát change và source version/offset mới nhất.
2. Xem broker lag, consumer status, reject/DLQ, lỗi mapping/analyzer và tài nguyên search cluster.
3. So checkpoint với source commit; phân biệt consumer đã xử lý nhưng index refresh chưa hiển thị.
4. Chọn replay từ checkpoint an toàn, không tự tăng version hoặc xóa tombstone.
5. Đối chiếu các key bị thay đổi, đặc biệt update giá, ngừng hiển thị và delete.
6. Trong lúc khôi phục, cân nhắc gắn nhãn kết quả stale hoặc route truy vấn quan trọng đến nguồn phù hợp nếu thiết kế hỗ trợ.
7. Sau phục hồi, kiểm p95 freshness, query correctness, filter tenant và những kết quả từng bị cache.

Nếu **aggregate** sai nhưng search đúng, không nên khôi phục bằng cách copy trực tiếp số đếm từ index khi index không có hợp đồng chính xác cho aggregation. Phải tìm nguồn/reconciliation đúng, rebuild aggregate state hoặc replay sự kiện có version.

### 10.3. Backfill và reindex không được cạnh tranh không kiểm soát với live events

Khi vừa replay lịch sử vừa ingest live:

- Tách **snapshot position** và **stream checkpoint**.
- Dùng source version/sequence thống nhất để bỏ qua record cũ đã được áp.
- Xem event xóa và thay đổi trạng thái sau snapshot.
- Xây output mới tách biệt và chuyển route/alias sau kiểm chứng.
- Hạn chế tốc độ backfill để tránh làm nghẽn query production; đánh giá năng lực cluster và tải cao điểm.
- Lưu bảng đối soát, run ID, phiên bản schema, thời điểm switch và phương án rollback.
- Không xóa index cũ ngay khi chưa bảo đảm v2 ổn định hoặc đã giải quyết retention.

### 10.4. Đánh đổi hiệu năng, độ mới và chi phí

Một bài toán serving có ba khoản ngân sách khác nhau:

1. **Write/update cost:** số update/sec, fan-out sang bao nhiêu projection, index refresh và state maintenance.
2. **Read/query cost:** QPS, p95/p99, cache hit rate, scan/cardinality, memory/index size.
3. **Storage/operations cost:** số bản sao, event retention, snapshot, recovery, monitoring và vận hành nhiều engine.

Giảm refresh interval search có thể tăng freshness nhưng làm tốn tài nguyên indexing; tăng cache TTL có thể giảm QPS backend nhưng làm dữ liệu stale; duy trì aggregate cấp độ rất chi tiết có thể tăng cardinality và chi phí storage.

Cần **đo theo traffic thật**, kể cả mức cao điểm và khả năng thay đổi kích thước dữ liệu. Việc đạt latency khi chỉ có vài nghìn bản ghi không chứng minh thiết kế vẫn đạt trên hàng trăm triệu bản ghi.

## 11. Kiểm thử và cổng triển khai trước khi phục vụ production

Một kế hoạch test cần chứng minh **đúng dữ liệu, đúng người và đủ nhanh**.

### 11.1. Ma trận kiểm thử chức năng

| Test | Dữ kiện | Kỳ vọng |
| --- | --- | --- |
| Initial snapshot | Nạp các listing v1 | API/search/OLAP thống nhất số tài sản hợp lệ |
| Replay | Gửi lại cùng `event_id` | Không tạo thêm entity, không tăng aggregate |
| Out-of-order | Gửi `v1` sau `v2` | Giá/trạng thái vẫn ở v2 |
| Delete/tombstone | Delete v2 rồi replay v1 | Entity không xuất hiện lại |
| Price change | Cập nhật giá của listing active | Count không đổi; tổng giá thay đổi đúng delta |
| Unpublish | `is_active` chuyển false | Search không hiện, count/price active giảm |
| City move | Chuyển HN → HCM theo version mới | Aggregate city cũ trừ và city mới cộng đúng |
| Multi-tenant | Credential A tìm/search ID tenant B | Không xem được dữ liệu B, kể cả qua facet/autocomplete |
| Partial update | Payload chỉ chứa trường thay đổi | Không vô tình đặt cột khác thành null |
| Schema evolution | Thêm field hoặc đổi kiểu không tương thích | Contract checker và consumer test xử lý đúng |
| Reindex + live stream | Chạy snapshot và phát update/delete mới | Index v2 không mất change, không resurrect |
| Cache race | Đọc v1 rồi cập nhật v2 trong lúc cache miss | Cache không làm v1 đè lại v2 theo contract |
| OLAP reconciliation | Có update/delete/replay | Tổng active state khớp current source |
| Error injection | Broker lag, search reject, consumer restart | Retry và cảnh báo, không mất logical state |
| Load test | QPS và update/sec đại diện | Đạt SLO hoặc báo bottleneck có chứng cứ |

### 11.2. CI cho Spark/dbt và serving model

- Kiểm parse/schema contract và backward compatibility của event/query API.
- Unit test hàm normalize, phân loại trường, version comparator, tombstone và delta aggregator.
- Integration test với fixture giả lập, Spark stream/microbatch nếu dùng, search/index và OLAP trong namespace cô lập.
- Test concurrency/ack loss: xử lý lại batch sau khi sink đã commit.
- Scan secret, dependency và IaC; kiểm quyền storage/index/API cùng dữ liệu PII.
- Đánh giá search relevance bằng query set cố định; performance test representative nếu thay analyzer/index.
- Chạy negative permission tests bằng principal không có quyền, không chỉ test với service account quản trị.

Một test `count > 0` hoặc `dbt not_null` không chứng minh freshness, index visibility, không lẫn tenant hoặc tính đúng của active count. CI phải có test theo **hợp đồng serving**; ngoài ra cần monitoring/canary khi rollout production.

## 12. Thực hành xuyên suốt: phục vụ listings cho ứng dụng, tìm kiếm và dashboard

### 12.1. Giả định và dữ liệu đầu vào

Một hệ thống giả lập phục vụ danh sách listing cho hai tenant **A** và **B**, ở hai thành phố **HN** và **HCM**. Mỗi listing có khóa `(tenant_id, listing_id)`; một `listing_id` là duy nhất trong tenant của nó. Giá có đơn vị **VND**, lưu dưới dạng số nguyên.

Quy tắc:

- API chi tiết và search chỉ hiển thị listing `is_active=true` và `is_deleted=false` cho principal có quyền tenant tương ứng.
- Version tăng theo từng listing. Event có version **thấp hơn hoặc bằng** trạng thái đã áp không được thay đổi state.
- `UPSERT` trong bài mang snapshot đầy đủ của listing; `UNPUBLISH` giữ giá/thành phố nhưng đổi `is_active=false`; `DELETE` lưu tombstone với version mới.
- Replay của cùng `event_id` không tạo update thứ hai.
- Analytics `active_count` là **số listing hiện đang active**, không phải số event CREATE/UPSERT.
- Sau khi áp **mọi event** trong bảng bên dưới, nguồn được giả định đã chốt, tất cả consumer đã catch up. Không có sự kiện khác, không có PII, không có lỗi dữ liệu nguồn.

| Thứ tự nhận | Thời điểm nhận UTC | Key | Version | Sự kiện | City | Giá VND | Kết quả trạng thái |
| ---: | --- | --- | ---: | --- | --- | ---: | --- |
| 1 | 10:00 | A:L101 | 1 | UPSERT | HN | 1.200.000 | Active |
| 2 | 10:01 | A:L102 | 1 | UPSERT | HCM | 900.000 | Active |
| 3 | 10:02 | B:L103 | 1 | UPSERT | HN | 1.100.000 | Active |
| 4 | 10:03 | B:L104 | 1 | UPSERT | HCM | 1.500.000 | Active |
| 5 | 10:04 | A:L101 | 2 | UPSERT | HN | 1.300.000 | Active, đổi giá |
| 6 | 10:05 | A:L102 | 2 | UNPUBLISH | HCM | 900.000 | Inactive |
| 7 | 10:06 | A:L105 | 1 | UPSERT | HN | 800.000 | Active |
| 8 | 10:07 | B:L104 | 2 | UPSERT | HCM | 1.400.000 | Active, đổi giá |
| 9 | 10:08 | A:L101 | 2 | REPLAY của sự kiện 5 | HN | 1.300.000 | Không đổi |
| 10 | 10:09 | B:L104 | 1 | UPSERT cũ đến muộn | HCM | 1.500.000 | Không đổi |
| 11 | 10:10 | B:L103 | 2 | DELETE | HN | — | Deleted |

Hai thông tin cần chú ý: ở bước 9, `event_id` trùng sự kiện 5; ở bước 10, `source_version=1` thấp hơn trạng thái hiện tại của `B:L104`. DELETE ở bước 11 giữ tombstone `B:L103 v2` để ngăn replay v1 làm listing sống lại.

### 12.2. Yêu cầu thực hành

1. Viết **trạng thái current cuối cùng** của năm listing (version, active/deleted, giá), gồm cả các listing không được phục vụ.
2. Xác định ba listing mà tenant có quyền tương ứng còn thấy qua ứng dụng và search. Tenant A được thấy những listing nào? Tenant B thì sao?
3. Tính `active_count` và `sum_active_price_vnd` cho từng thành phố **gộp cả hai tenant**, rồi tính giá trung bình active.
4. Tính `active_count` theo từng tenant. Giải thích vì sao 11 sự kiện đầu vào không đồng nghĩa 11 listing.
5. Giả sử search index bị lỗi và ghi event thứ 10 lên `B:L104` không so version. Giá sai xuất hiện là bao nhiêu? Loại test nào bắt được?
6. Giả sử aggregate chỉ cộng khi `UPSERT` và không trừ khi `UNPUBLISH/DELETE`. Số liệu có còn đúng không? Nêu cách tính delta.
7. Đề xuất serving contract với một SLO latency API, một SLO freshness search, một SLO freshness OLAP và cách đo mốc commit-to-visible. Các ngưỡng do bạn đặt phải được ghi là **giả định**.
8. Thiết kế ít nhất **bốn negative/regression tests** cho replay, late version, tombstone và tenant isolation.
9. Đề xuất các bước reindex sau khi index mất một giờ sự kiện mà không mất event update/delete phát sinh trong lúc rebuild.
10. Nêu vì sao ứng dụng vẫn cần xác minh giá/trạng thái tại nguồn thẩm quyền trước một hành động giao dịch, dù kết quả search chỉ cũ vài giây.

### 12.3. Tự đối chiếu trạng thái và phép tính

**Trạng thái current cuối:**

| Key | Version cuối | Active | Deleted | Giá VND | Có phục vụ? |
| --- | ---: | --- | --- | ---: | --- |
| A:L101 | 2 | Có | Không | 1.300.000 | Có, cho A |
| A:L102 | 2 | Không | Không | 900.000 | Không |
| B:L103 | 2 | Không | Có | Không còn giá hiển thị | Không |
| B:L104 | 2 | Có | Không | 1.400.000 | Có, cho B |
| A:L105 | 1 | Có | Không | 800.000 | Có, cho A |

**Kết quả active theo thành phố, gộp hai tenant** (để phục vụ báo cáo quản trị đã có quyền):

| Thành phố | Active count | Sum price (VND) | Avg price (VND) |
| --- | ---: | ---: | ---: |
| HN | 2 | 2.100.000 | 1.050.000 |
| HCM | 1 | 1.400.000 | 1.400.000 |
| **Tổng** | **3** | **3.500.000** | **1.166.666,67** |

`1.166.666,67` là trung bình có trọng số theo **từng listing**: `3.500.000 / 3`; không lấy trung bình không trọng số của hai giá trị trung bình thành phố.

**Theo tenant:** A có **2** listing active (`L101`, `L105`), B có **1** listing active (`L104`). Tổng đã tạo 5 logical listing; replay, update, unpublish và delete **không tạo thêm một listing mới**.

**Lỗi version:** nếu nhận `B:L104 v1` ở bước 10 rồi ghi đè bất chấp current `v2`, giá bị trả về **1.500.000 VND** thay vì **1.400.000 VND**. Cần test late-version rejection và conditional update/external versioning theo nền tảng.

**Delta aggregate:**

- Sau bốn UPSERT đầu: active count **4**, tổng giá **4.700.000 VND**.
- L101 tăng 100.000 → tổng **4.800.000** (count không đổi).
- L102 unpublish → count **3**, trừ 900.000 → **3.900.000**.
- Thêm L105 → count **4**, cộng 800.000 → **4.700.000**.
- L104 giảm 100.000 → tổng **4.600.000** (count không đổi).
- Replay L101 và event v1 L104 cũ → **không đổi**.
- Delete L103 → count **3**, trừ 1.100.000 → **3.500.000**.

Nếu chỉ cộng vào aggregate khi có UPSERT, hệ thống sẽ giữ giá/counter của những listing không còn active và có thể tính lặp khi chỉnh giá hoặc replay. Phải áp thay đổi trạng thái **trước/sau** với một idempotency marker đáng tin.

### 12.4. Gợi ý kiểm thử và reindex

**Bốn kiểm thử cốt lõi:**

1. Gửi lại `evt-101-v2` nhiều lần: current L101 vẫn v2/1.300.000, aggregate không đổi.
2. Sau `B:L104 v2`, gửi v1: search và API vẫn trả 1.400.000.
3. Sau `DELETE B:L103 v2`, gửi `UPSERT v1`: không hồi sinh L103 trong API/search/aggregate.
4. Gọi search của tenant A với query chỉ khớp listing B: không trả document B, và facet/count cũng không làm lộ dữ liệu B.

**Reindex:** chốt snapshot position; nạp từ source/snapshot đã kiểm; đồng thời lưu lại các CDC changes sau position; catch up theo version; kiểm các mẫu update/delete, số lượng active, quyền tenant, relevance và latency; chỉ sau đó chuyển alias/route; giám sát drift và có kế hoạch rollback.

### 12.5. Gợi ý mục tiêu phục vụ

Một bộ SLO **ví dụ do nhóm tự chọn**: API detail `p95 <= 150 ms`, search `p95 <= 300 ms`, thay đổi source xuất hiện trong search và aggregate `p95 <= 60 s`. Đo source commit timestamp đến lúc kết quả được **query nhìn thấy**, không chỉ đến lúc Kafka nhận event. Ngoài p95 cần quan sát p99 và số entity vi phạm; các hành động giao dịch vẫn phải xác minh trạng thái ở nguồn thẩm quyền.

## 13. Các lỗi thiết kế hay gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng một bảng OLTP cho mọi search và dashboard nặng | Truy vấn không đúng access pattern, ảnh hưởng giao dịch | Chọn projection/index/aggregate khi workload cần |
| Dùng search index làm nguồn cập nhật giao dịch cuối cùng | Giá hoặc trạng thái stale làm sai quyết định | Kiểm lại tại transaction authority |
| Dựa vào thời điểm nhận event thay vì source version | Event cũ ghi đè mới | Versioned upsert, ordering theo khóa và tombstone |
| Chỉ dedup theo `event_id`, bỏ qua event cũ version khác | Trạng thái bị rollback | Kết hợp event dedup và version comparison |
| Xóa vật lý mà không giữ version | Replay phục hồi bản đã xóa | Tombstone và retention/rebuild policy |
| Đếm UPSERT làm số listing active | Update/replay làm count tăng sai | State transition và before/after deltas |
| Tính trung bình của các trung bình nhóm | Metric sai khi số lượng nhóm khác nhau | Duy trì sum/count, tính weighted average |
| Reindex chỉ dựa vào snapshot cũ | Mất update/delete đang diễn ra | Snapshot checkpoint + CDC catch-up + alias swap |
| Giả định event đã được nhận là đã hiển thị | SLO freshness bị báo đúng giả | Đo commit-to-visible theo query |
| Chỉ filter tenant ở giao diện | Lộ kết quả, facet hoặc suggestion của tenant khác | Server-side entitlement và negative tests |
| Đưa toàn bộ payload, email và dữ liệu nhạy cảm vào index | Rủi ro leak qua query/log/index snapshot | Field allowlist, classification, IAM và audit |
| Một cache key chung cho dữ liệu khác quyền | Cross-tenant leakage | Key/authorization scope đúng và invalidation có kiểm |
| Giảm cache TTL là đã giải quyết consistency | Race, source stale và index lag vẫn còn | Version-aware updates, source verification và monitoring |
| CI test schema pass nên cho rằng data đúng | Không bắt double-count hoặc wrong-price | Reconciliation, version/delete tests và runtime observability |
| Cho rằng “exactly-once” của broker bao trùm mọi sink | Duplicate side effect sau write-ack failure | Idempotent sink, replay-safe projector và fault injection |

## 14. Câu hỏi ôn tập

1. Điểm khác nhau giữa read model phục vụ ứng dụng, search document và aggregate cho dashboard là gì?
2. Khi nào cần tách search index hoặc real-time OLAP khỏi database giao dịch? Trade-off về vận hành ra sao?
3. Vì sao outbox/CDC vẫn yêu cầu consumer idempotent và xử lý event đến sai thứ tự?
4. `event_id` và `source_version` giải quyết hai vấn đề khác nhau như thế nào?
5. Vì sao DELETE event nên giữ tombstone hoặc thông tin version đủ lâu khi còn khả năng replay?
6. Khi người dùng đổi giá, active count và sum_active_price phải đổi ra sao?
7. Tại sao search result có độ trễ vài giây không phù hợp làm căn cứ cuối cùng cho giao dịch giá?
8. Phân biệt `active_listings` là stock metric với `new_listings_per_hour` là flow metric.
9. Reindex search đúng cần làm gì với CDC phát sinh trong lúc snapshot đang được nạp?
10. Facet, autocomplete và vector search có thể làm lộ dữ liệu tenant khác theo những đường nào?
11. Một KPI p95 freshness tốt có đủ chứng minh mọi bản ghi DELETE đã biến mất khỏi API/cache/index không?
12. Vì sao aggregate cần xử lý retract/update khi có biến đổi trạng thái của thực thể?
13. Nêu hai cách thiết kế để người dùng vừa cập nhật giá có thể thấy giá mới dù read model bất đồng bộ.
14. Những kiểm thử nào chứng minh serving chính xác, phân quyền đúng và chống replay sau khi deploy?

**Ghi nhớ:** Thiết kế dữ liệu phục vụ ứng dụng, tìm kiếm và phân tích thời gian thực bắt đầu từ **kiểu truy vấn và hợp đồng consumer**, không bắt đầu từ việc chọn tên database. Source of truth, versioned projections, search index, aggregate có cập nhật trạng thái, freshness/consistency contract, quyền truy cập và DataOps reconciliation tạo thành một hệ thống phục vụ đáng tin. Dữ liệu được trả lời nhanh chỉ thật sự hữu ích khi **đúng, đủ mới theo cam kết, không rò rỉ và có thể phục hồi khi sự kiện lặp hoặc đến sai thứ tự**.
