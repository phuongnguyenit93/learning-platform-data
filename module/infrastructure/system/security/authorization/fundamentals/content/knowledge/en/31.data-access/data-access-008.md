# Search result authorization: Phân quyền trên kết quả tìm kiếm

## 1. Bài toán và mục tiêu

Trong ứng dụng nhiều người dùng, ô tìm kiếm có thể truy vấn chung một kho dữ liệu nhưng mỗi người chỉ được thấy một tập tài nguyên nhất định. **Search result authorization** là việc bảo đảm mọi thông tin được tạo ra từ truy vấn tìm kiếm tuân thủ quyền của chủ thể tại thời điểm xử lý yêu cầu. Điều đó bao gồm danh sách kết quả, tiêu đề, đoạn trích, số lượng, bộ lọc, gợi ý và đường dẫn đến tài nguyên.

Ví dụ, hệ thống quản lý tài liệu có hai tenant `Acme` và `Beta`. Trong `Acme`, tài liệu có thể chỉ dành cho chủ sở hữu, được chia sẻ cho một người cụ thể hoặc hiển thị cho thành viên của tenant. Khi nhân viên `An` tìm từ khóa `kế hoạch giá`, hệ thống phải trả về đúng những tài liệu mà `An` có quyền đọc, dù công cụ tìm kiếm đã lập chỉ mục cả tài liệu của `Beta` và tài liệu riêng tư của đồng nghiệp.

Sau bài này, người học có thể:

- Phân biệt xác thực (`authentication`), quyền thực hiện thao tác tìm kiếm và quyền đọc **từng kết quả** (`authorization`).
- Biểu diễn quyết định cấp quyền bằng **chủ thể – hành động – tài nguyên – ngữ cảnh**; phối hợp vai trò (RBAC), thuộc tính (ABAC), quyền cấp đối tượng (ACL) và ranh giới tenant.
- Đặt bộ lọc quyền tại phía server, hạn chế rò rỉ dữ liệu từ kết quả phụ và hiểu khi nào cần kiểm tra quyền lần cuối.
- Xử lý dữ liệu trong search index, cache, phân trang, thu hồi quyền và kiểm thử truy cập trái phép.

## 2. Vì sao tìm kiếm cần phân quyền riêng?

Luồng truy cập trực tiếp thường là `GET /documents/{id}`: server lấy tài liệu rồi kiểm tra quyền `read` trước khi trả dữ liệu. Tìm kiếm phức tạp hơn vì server chưa biết trước kết quả nào sẽ khớp truy vấn; search engine có thể xếp hạng hoặc tính thống kê dựa trên hàng nghìn tài liệu.

Hai câu hỏi độc lập phải được trả lời:

1. **Chủ thể có được dùng chức năng tìm kiếm trong phạm vi này không?** Ví dụ, tài khoản đã xác thực, đang là thành viên của tenant và được phép tìm tài liệu.
2. **Từng tài liệu khớp truy vấn có được tiết lộ cho chủ thể không?** Ví dụ, tài liệu riêng của người khác vẫn phải bị ẩn dù người dùng được mở trang tìm kiếm.

Việc UI ẩn nút tìm kiếm hoặc đã kiểm tra quyền trong trang xem chi tiết **không bảo vệ** endpoint trả về danh sách kết quả. Một tài liệu bị cấm đọc vẫn có thể lộ tên, trích đoạn hoặc sự tồn tại của nó ngay trong API tìm kiếm.

### Định nghĩa quyết định quyền

Quyết định cho một kết quả có thể biểu diễn bằng:

```text
allow = authorize(subject, action, resource, context)

subject  = user_id, tenant_membership, role, group, clearance
action   = search hoặc read/search_preview
resource = document_id, tenant_id, owner_id, ACL, classification
context  = tenant đang hoạt động, trạng thái tài khoản, thời điểm, policy version
```

Kết quả tìm kiếm chỉ có thể hiển thị khi chính sách cho phép tiết lộ các trường được trả về. Nếu `read` cho phép xem nội dung nhưng `search_preview` bị giới hạn, server phải áp dụng đúng loại quyền theo chính sách sản phẩm. Mặc định an toàn là chỉ trả trường dữ liệu mà quyền `read` cho phép; quyền xem kết quả không tự động cấp quyền tải tệp hoặc sửa/xóa tài liệu.

## 3. Các đường rò rỉ thường gặp

| Bề mặt | Ví dụ rò rỉ | Cách bảo vệ |
| --- | --- | --- |
| Danh sách `hits` | Tiêu đề một hợp đồng riêng tư xuất hiện trong kết quả | Lọc quyền trước khi trả bất kỳ trường nào |
| Snippet, highlight | Đoạn trích chứa mức lương, khóa API hoặc tên khách hàng | Chỉ tạo/trả trích đoạn của kết quả được phép; kiểm soát quyền từng trường |
| `total`, `hasNext` | Người dùng biết có 12 hồ sơ kỷ luật dù không đọc được | Tính trên tập tài liệu đã được cấp quyền |
| Facet và biểu đồ | Bộ lọc `Pháp lý (7)` tiết lộ loại hồ sơ bị ẩn | Tính facet/aggregation trong cùng phạm vi quyền |
| Autocomplete, suggest, spellcheck | Gợi ý tên dự án bí mật từ chỉ mục toàn cục | Phân quyền cả nguồn sinh gợi ý; không dùng từ vựng bí mật toàn cục |
| Sort, ranking, phân trang | Tài liệu bị ẩn làm thay đổi thứ hạng, số trang hoặc `nextCursor` | Chấm điểm, sắp xếp và phân trang trên tập hợp đã được lọc quyền |
| Cache và search index | Một kết quả được cache từ người quản trị hiện ra cho người xem | Cô lập cache theo phạm vi quyền; kiểm tra quyền trước khi trả |
| Log, telemetry, lỗi | Log ghi lại query nhạy cảm; lỗi chứa ID/tên tài liệu cấm | Tối thiểu hóa dữ liệu nhạy cảm; cấu trúc log và lỗi an toàn |
| Export, API liên quan | CSV hoặc API `suggest` trả thêm tài liệu so với màn hình | Tái sử dụng cùng chính sách ở mọi đường truy xuất |

**Nguyên tắc:** kết quả rỗng, số đếm bằng không, facet trống và thông báo lỗi phải được quyết định theo tập tài liệu người dùng có quyền biết. Không lộ `403` riêng cho từng kết quả bị ẩn trong một truy vấn tìm kiếm; một tài liệu không được phép thông thường đơn giản là không xuất hiện.

## 4. Kiến trúc thực thi tại server

```mermaid
flowchart TD
    A[Client gửi query] --> B[API xác thực subject và tenant]
    B --> C{Có quyền search?}
    C -- Không --> D[401 hoặc 403]
    C -- Có --> E[Policy engine tạo phạm vi được phép]
    E --> F[Search index tìm trong phạm vi quyền]
    F --> G[Kiểm tra quyền kết quả và trường nhạy cảm]
    G --> H[Hits, facets, total, cursor an toàn]
    H --> I[Response]
```

Các thành phần thường gặp:

- **PEP (Policy Enforcement Point):** endpoint tìm kiếm hoặc tầng truy xuất thực sự chặn dữ liệu. PEP phải hoạt động ở server, kể cả khi client gọi API trực tiếp.
- **PDP (Policy Decision Point):** mã nghiệp vụ hoặc dịch vụ chính sách ra quyết định dựa trên danh tính, role, group, ACL, thuộc tính tài nguyên và ngữ cảnh.
- **PIP (Policy Information Point):** nơi cung cấp dữ kiện đáng tin cậy như membership, phân loại dữ liệu và quyền chia sẻ.
- **Search backend:** PostgreSQL full-text search, Elasticsearch/OpenSearch, Solr, dịch vụ vector search...; công cụ này chỉ thi hành đúng phạm vi quyền nếu ứng dụng cấu hình và kiểm soát nó.

Hai lớp bảo vệ có vai trò khác nhau:

1. **Lọc trước truy vấn (security trimming / pre-filter):** đưa ràng buộc tenant, trạng thái tài liệu, ACL và điều kiện ABAC vào truy vấn để công cụ chỉ tìm, tính điểm và thống kê trên tập hợp được phép. Đây là cách ưu tiên để giữ đúng `total`, facet và phân trang, đồng thời tránh đọc quá nhiều tài liệu không liên quan.
2. **Kiểm tra lại trước phản hồi (post-check):** đối chiếu các ứng viên với nguồn quyền hiện hành hoặc PDP, đặc biệt khi ACL trong index có thể chậm cập nhật. Kết quả không còn quyền phải bị bỏ. Chỉ hậu kiểm `top N` sau khi search engine đã tính tổng, facet hoặc cursor trên dữ liệu toàn cục **không đủ** để bảo vệ các trường đó hay bảo đảm đủ số kết quả trong một trang.

Nếu search backend không thể biểu diễn đầy đủ policy (ví dụ điều kiện phụ thuộc quan hệ nhóm lồng nhau hoặc thuộc tính động), hãy dùng một phạm vi truy vấn bảo thủ, chỉ trả tài liệu đủ điều kiện; thực hiện thêm hậu kiểm và thiết kế cách tính lại thống kê/phân trang chính xác. Khi không thể bảo đảm số đếm hoặc facet an toàn, nên lược bỏ chúng thay vì trả số liệu tính từ toàn bộ kho dữ liệu.

## 5. Mô hình quyền: RBAC + ABAC + ACL + tenant

Giả sử ứng dụng lưu các thuộc tính sau:

| Thực thể | Trường liên quan |
| --- | --- |
| `Document` | `id`, `tenant_id`, `owner_id`, `visibility`, `required_clearance`, `deleted_at`, `title`, `body` |
| `TenantMembership` | `tenant_id`, `user_id`, `status`, `role`, `clearance` |
| `DocumentGrant` | `tenant_id`, `document_id`, `grantee_user_id`, `permission`, `revoked_at` |

Chính sách ví dụ để được đọc tài liệu `d`:

```text
canRead(u, d, tenant) =
    authenticated(u)
    AND activeMember(u, tenant)
    AND d.tenant_id == tenant
    AND d.deleted_at IS NULL
    AND roleAllows(u.role, "document.read")
    AND u.clearance >= d.required_clearance
    AND (
        d.owner_id == u.id
        OR d.visibility == "TENANT"
        OR explicitGrant(u.id, d.id, "read")
    )
```

Trong ví dụ này, `visibility = TENANT` chỉ cho phép những thành viên hợp lệ của **cùng tenant** đã qua điều kiện vai trò và mức truy cập; tuyệt đối không có nghĩa là công khai trên toàn hệ thống. `DocumentGrant` chỉ bổ sung quyền đọc trong cùng tenant; nó không vô hiệu hóa điều kiện clearance. `roleAllows` là RBAC, `required_clearance` và trạng thái thành viên là ABAC, `DocumentGrant` là ACL cấp đối tượng.

Sản phẩm khác có thể có quyền `deny` tường minh, nhóm dự án, thời hạn chia sẻ, quyền cấp theo hàng/cột hoặc trường nhạy cảm. Hãy định nghĩa thứ tự ưu tiên (ví dụ `deny` thắng `allow`), kế thừa quyền và ngoại lệ quản trị trong **một chính sách thống nhất**. Không tự suy ra rằng role `admin` được phép vượt tenant hoặc bỏ qua phân loại dữ liệu; nếu có quy trình đặc quyền, quy trình đó cần policy, kiểm toán và phạm vi riêng.

### Các quyết định minh họa

| Chủ thể và tài liệu | Kết quả | Lý do |
| --- | --- | --- |
| An là thành viên Acme, có clearance 2, tài liệu Acme `TENANT` yêu cầu 1 | Cho phép | Đúng tenant, role hợp lệ, đủ clearance |
| An thuộc Acme, tài liệu riêng của Bình trong Acme, không có grant | Từ chối | Không sở hữu, không chia sẻ, không hiển thị toàn tenant |
| Bình chia sẻ tài liệu riêng cho An bằng grant `read`, tài liệu yêu cầu clearance 2 | Cho phép | Grant hợp lệ và các điều kiện chung đều đạt |
| An có grant nhưng tài liệu yêu cầu clearance 3 | Từ chối | Không đạt điều kiện ABAC |
| An gửi ID tài liệu của Beta hoặc tự thay `tenant_id` trong request | Từ chối | Khác tenant; input client không quyết định phạm vi quyền |
| An bị vô hiệu hóa tư cách thành viên Acme | Từ chối | Không còn membership hợp lệ |

## 6. Ví dụ truy vấn PostgreSQL: lọc quyền trước khi xếp hạng

Giả sử ứng dụng lưu `search_vector` trên bảng `documents` để thực hiện full-text search; trường được lập chỉ mục chỉ nên chứa nội dung mà backend được phép xử lý và được bảo vệ như nội dung gốc. API đã xác thực `actor_id`, đã xác minh membership của tenant đang hoạt động và giới hạn số kết quả ở server. Các tham số SQL đều được truyền bằng prepared statement; `tenant_id`, `role`, `clearance` không lấy từ dữ liệu người dùng tự khai báo.

```sql
WITH eligible AS (
    SELECT d.id, d.title, d.category, d.search_vector
    FROM documents AS d
    JOIN tenant_memberships AS m
      ON m.tenant_id = d.tenant_id
     AND m.user_id = :actor_id
     AND m.status = 'ACTIVE'
    WHERE d.tenant_id = :tenant_id
      AND d.deleted_at IS NULL
      AND m.role IN ('VIEWER', 'EDITOR', 'ADMIN')
      AND m.clearance >= d.required_clearance
      AND (
          d.owner_id = :actor_id
          OR d.visibility = 'TENANT'
          OR EXISTS (
              SELECT 1
              FROM document_grants AS g
              WHERE g.tenant_id = d.tenant_id
                AND g.document_id = d.id
                AND g.grantee_user_id = :actor_id
                AND g.permission = 'read'
                AND g.revoked_at IS NULL
          )
      )
), hits AS (
    SELECT id, title, category,
           ts_rank(search_vector, plainto_tsquery('simple', :q)) AS score
    FROM eligible
    WHERE search_vector @@ plainto_tsquery('simple', :q)
)
SELECT id, title, category, score,
       COUNT(*) OVER () AS authorized_total
FROM hits
ORDER BY score DESC, id ASC
LIMIT :safe_limit;
```

**Đọc truy vấn theo thứ tự bảo vệ:** `tenant_id` giới hạn vùng dữ liệu; `tenant_memberships` chứng thực quan hệ thành viên đang hoạt động; vai trò, clearance và quyền cấp đối tượng quyết định tập tài liệu đủ điều kiện. Sau đó từ khóa mới lọc tập đủ điều kiện để hình thành `hits`; `authorized_total` và thứ tự đều dựa trên `hits` đã được phân quyền. Đặt giới hạn cho `:safe_limit` ở server (ví dụ tối đa 50) để tránh truy vấn quá lớn. Cấu hình từ điển `'simple'` chỉ minh họa; ứng dụng tiếng Việt có thể cần tokenizer phù hợp.

Để tạo facet theo `category`, hãy nhóm từ cùng logic `hits` đã phân quyền, ví dụ `SELECT category, COUNT(*) FROM hits GROUP BY category`. Không tạo facet từ một truy vấn khác quên phần ACL. Để phân trang, có thể dùng keyset cursor chứa `(score, id)` cùng dấu vết của query, tenant và phiên bản policy; server phải ký hoặc kiểm tra cursor để người dùng không tự đổi phạm vi. Với dữ liệu thay đổi giữa các trang, cần một chiến lược nhất quán như snapshot hoặc chấp nhận kết quả thay đổi nhưng luôn tái kiểm tra quyền.

Các hệ thống thực tế thường tách chính sách khỏi câu SQL bằng bộ dựng predicate đã kiểm thử, view hoặc cơ chế row-level security (RLS). Nếu dùng RLS với connection pool, phải thiết lập ngữ cảnh phiên/tác vụ một cách an toàn và dọn khi tái sử dụng kết nối; policy SQL vẫn phải bao phủ quyền trên từng tài liệu. Ví dụ trên chỉ mô tả **policy cho bài học**, không bao gồm toàn bộ DDL, index, quyền nhóm, hoặc quy tắc `deny` của sản phẩm thực.

## 7. Tích hợp search engine, vector search và RAG

Trong Elasticsearch/OpenSearch hoặc dịch vụ tìm kiếm tương tự, ứng dụng thường đưa bộ lọc `tenant_id` và tập điều kiện cấp quyền vào `filter` của truy vấn. Backend và thông tin đăng nhập chỉ mục là phần server tin cậy; browser không được dùng credentials có khả năng truy vấn toàn bộ index và tự quyết định bộ lọc bảo mật.

Một luồng tham khảo:

```text
1. Server xác thực user và tenant hiện hành.
2. Server kiểm tra quyền thực hiện action "document.search".
3. PDP tạo điều kiện truy cập cho "document.read" trong tenant đó.
4. Search engine áp dụng điều kiện trước khi tính hits/facets.
5. Server re-check các tài liệu trả về bằng dữ kiện quyền mới nhất.
6. Server chỉ tạo snippet, link, count, facet, cursor từ phạm vi an toàn.
7. API chi tiết/tải tệp tiếp tục kiểm tra "document.read" tại lúc truy cập.
```

**Tài liệu đã lập chỉ mục vẫn là dữ liệu nhạy cảm.** Dù tìm kiếm lọc đúng, người có quyền quản trị index, log truy vấn, snapshot, bản sao lưu hoặc dashboard vận hành vẫn có thể thấy nội dung không nên thấy. Cần giới hạn quyền service account, bảo vệ kết nối, bật mã hóa phù hợp, quản lý vòng đời chỉ mục và log, đồng thời tránh đưa trường mật vào index nếu không phục vụ tìm kiếm.

Với **vector search / semantic search**, một tài liệu có thể sinh nhiều chunk và embedding. Mỗi chunk phải gắn chính xác `document_id`, `tenant_id`, phiên bản nguồn và thuộc tính quyền cần thiết; truy xuất theo vector cũng phải có bộ lọc quyền trước khi đưa chunk vào prompt của mô hình. Mã hóa thành vector không làm mất tính nhạy cảm của nội dung. Không được lấy top-k toàn hệ thống rồi gửi vào LLM và hy vọng mô hình tự từ chối tiết lộ: lúc đó dữ liệu đã đi vào ngữ cảnh xử lý.

Đối với **RAG**, hãy phân biệt ba thời điểm: tài liệu được đưa vào kho, chunk được truy xuất và đoạn chứng cứ được hiển thị/dùng để tổng hợp câu trả lời. Quyền tại lúc ingest có thể đã hết hiệu lực; cần lọc hoặc đối chiếu quyền tại lúc truy xuất, loại các chunk không còn hợp lệ trước khi đưa vào model, và chỉ đưa citation/link mà chủ thể có quyền truy cập. Trích dẫn, tiêu đề nguồn, các đoạn tóm tắt và nội dung sinh từ tài liệu bị cấm đều có thể là đường rò rỉ. Nếu kiểm tra lại không thành công, bỏ dữ liệu khỏi ngữ cảnh và tạo lại câu trả lời từ tài liệu hợp lệ.

## 8. Cập nhật quyền, cache và tính nhất quán

Quyền không bất biến. Người dùng có thể bị loại khỏi tenant, tài liệu đổi chủ, nhóm bị thu hồi hoặc grant hết hạn. Khi index và nguồn dữ liệu quyền cập nhật không đồng bộ, chỉ kiểm tra ACL được sao chép vào index có thể tạo **cửa sổ rò rỉ sau khi thu hồi quyền**.

Các cách phối hợp:

- Cập nhật index qua event/outbox với cơ chế retry và quan sát độ trễ; giám sát backlog cùng các lỗi đồng bộ quyền.
- Gắn `policy_version`/`acl_version` cho tài liệu hoặc tenant để phát hiện cache và index cũ; với tài liệu nhạy cảm, hậu kiểm theo nguồn có thẩm quyền trước phản hồi.
- Cache kết quả theo tenant, danh tính/phạm vi quyền, bộ lọc, query và phiên bản policy có ý nghĩa; invalidation phải được kích hoạt khi membership, role, ACL hoặc phân loại thay đổi.
- Không cache chung nội dung đã phân quyền theo **mỗi query** mà bỏ qua người gọi. Nếu dùng cache tập ứng viên độc lập quyền, vẫn bắt buộc lọc và tái tạo các trường tổng hợp cho mỗi chủ thể.
- Xác định yêu cầu về thời gian thu hồi quyền: nếu sản phẩm yêu cầu chặn ngay, phải có đường kiểm tra quyền nhất quán và không phục vụ kết quả cũ khi đường đó lỗi (**fail closed**).

Có một khoảng thời gian giữa lúc kiểm tra quyền và lúc tải nội dung. Vì vậy API chi tiết, export và tải tệp phải cấp quyền độc lập tại thời điểm yêu cầu; link đến file trong search result không thể là bằng chứng đủ quyền. Signed URL nếu được dùng cần có thời hạn ngắn và phạm vi đúng tài nguyên, đồng thời cân nhắc cơ chế thu hồi khi policy yêu cầu hiệu lực tức thời.

## 9. Kiểm thử những trường hợp dễ bị bỏ sót

Thiết lập dữ liệu kiểm thử với ít nhất hai tenant, hai người dùng trong cùng tenant, một tài liệu công khai nội bộ, một tài liệu riêng, tài liệu đã cấp grant, tài liệu vượt clearance và tài liệu bị thu hồi grant. Gán mỗi tài liệu một từ khóa độc nhất để dễ phát hiện đường rò rỉ qua API.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Không đăng nhập gọi `/search` | Bị từ chối theo cơ chế xác thực; không trả tài liệu |
| User Acme tìm từ khóa chỉ có trong tài liệu Beta | `hits` rỗng, `total` và facet không phản ánh tài liệu Beta |
| User tìm từ khóa chỉ nằm trong tài liệu riêng của người khác | Không có tiêu đề, snippet, gợi ý, số đếm hay cursor tiết lộ tài liệu |
| Chủ sở hữu và người có `read` grant hợp lệ | Nhận đúng tài liệu, trừ khi còn thiếu điều kiện chung như clearance |
| Người có grant nhưng clearance thấp | Không thấy tài liệu |
| Thu hồi grant, vô hiệu hóa membership hoặc đổi phân loại | Tìm kiếm mới không trả tài liệu, kể cả sau khi đã cache/index trước đó |
| Client thay `tenant_id`, user ID, filter ACL hoặc cursor | Server từ chối hoặc áp lại phạm vi được chứng thực; không vượt tenant |
| Tìm kiếm với `sort`, facet, phân trang, `suggest`, export | Mọi đầu ra cùng tuân thủ tập tài liệu được phép |
| Search backend lỗi hoặc PDP không truy cập được | Phản hồi lỗi an toàn; không nới phạm vi quyền để cố trả dữ liệu |
| RAG truy xuất chunk bị cấm hoặc mới bị thu hồi | Chunk không vào prompt; câu trả lời/citation không dùng thông tin bị cấm |

Một bất biến hữu ích cho kiểm thử tự động là:

```text
For every hit in searchResponse(subject, query, tenant):
    assert authorize(subject, "document.read", hit.document, context) == ALLOW

assert all response fields and aggregations derive only from authorized documents
assert changing unobservable documents does not change visible counts/facets/suggestions
```

Thử thêm bộ truy vấn chứa chuỗi rất đặc trưng chỉ xuất hiện trong tài liệu bị cấm (ví dụ mã dự án nội bộ), kết hợp nhiều role, tenant và phiên bản ACL. Ghi lại quyết định cấp quyền phục vụ kiểm toán với mã chủ thể, action, resource/tenant, kết quả, policy version và correlation ID; giới hạn lưu query hoặc nội dung tài liệu nhạy cảm. Kiểm tra cả đường dữ liệu sau search: API lấy chi tiết bằng ID, xem preview, tải tệp và xuất bảng tính.

## 10. Checklist triển khai và bài tập

Trước khi đưa chức năng tìm kiếm vào sử dụng, người triển khai nên tự trả lời được:

- Server lấy `subject` và tenant từ đâu, và đã xác minh membership hiện hành chưa?
- Policy nào quyết định `search` và `read`; role, thuộc tính, ACL và deny được phối hợp ra sao?
- Bộ lọc quyền được áp dụng **trước** việc tính hits, score, total, facet, gợi ý và phân trang ở đâu?
- Phần nào cần hậu kiểm theo nguồn quyền mới nhất? Khi hậu kiểm thất bại, hệ thống xử lý thế nào?
- Khi quyền thay đổi, cache, index, vector chunks và cursor cũ bị vô hiệu hoặc kiểm soát ra sao?
- Các kênh export, autocomplete, RAG, log và API đọc chi tiết có tuân theo cùng policy không?

**Bài tập thực hành:** Xây API `GET /documents/search?q=...` cho tenant `Acme` theo chính sách ở mục 5. Tạo dữ liệu cho An và Bình, gồm tài liệu riêng của Bình có từ khóa `orion-confidential`; xác nhận An không nhận được tài liệu, tổng số, facet hay gợi ý liên quan. Sau đó cấp grant `read` cho An, kiểm tra kết quả xuất hiện nếu clearance đủ; thu hồi grant và xác nhận truy vấn tiếp theo ẩn tài liệu ngay theo yêu cầu nhất quán của hệ thống. Cuối cùng thử đổi `tenant_id` và sửa cursor để bảo đảm phạm vi quyền không bị vượt qua.

**Ghi nhớ:** Phân quyền tìm kiếm là phân quyền đối với **mọi dữ liệu dẫn xuất từ truy vấn**, không chỉ danh sách ID. Tập tài liệu được phép phải là nền tảng chung cho tìm kiếm, xếp hạng, thống kê, gợi ý và nội dung đưa vào RAG; server chịu trách nhiệm thực thi và kiểm toán chính sách đó.
