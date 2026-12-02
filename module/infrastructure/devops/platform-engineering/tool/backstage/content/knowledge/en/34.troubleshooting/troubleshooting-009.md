# Điều tra search thiếu kết quả hoặc trả dữ liệu không đúng quyền

> **Chương:** Xử lý sự cố  
> **Mô-đun:** DEVOPS_BACKSTAGE  
> **Phạm vi:** điều tra luồng tìm kiếm của Backstage từ giao diện, API, search collator, index và search engine tới Software Catalog và permission policy; xử lý kết quả bị thiếu, cũ, sai bộ lọc hoặc làm lộ dữ liệu ngoài quyền của người dùng.

## 1. Mục tiêu và nguyên tắc xử lý

Search trong developer portal là điểm truy cập nhanh tới service, API, tài liệu, nhóm sở hữu và tài nguyên DevOps. Một lỗi search có thể khiến người dùng không tìm thấy tài nguyên cần thiết; lỗi nghiêm trọng hơn có thể làm lộ tên, mô tả, đường dẫn repository, snippet hoặc metadata của tài nguyên mà người dùng không được phép xem.

Sau bài này, người vận hành có thể:

1. Tái hiện lỗi bằng cùng query, user, role, filter, môi trường và thời điểm.
2. Phân biệt lỗi giao diện, API, collator, indexing, search engine, Catalog ingestion và authorization.
3. Truy vết một tài nguyên từ nguồn dữ liệu tới document trong search index.
4. Phát hiện nguyên nhân khiến kết quả thiếu, cũ, trùng, sai thứ tự hoặc không khớp filter.
5. Kiểm tra quyền ở backend theo danh tính và resource, không dựa vào việc ẩn kết quả trên frontend.
6. Kiểm thử các vai trò khác nhau để xác minh cả quyền xem và khả năng chống rò rỉ qua snippet, facet, pagination, suggestion hoặc API trực tiếp.
7. Khôi phục indexing hoặc cấu hình có kiểm soát, theo dõi tác động và lưu bằng chứng.

**Nguyên tắc ưu tiên:** nếu có dấu hiệu người dùng nhìn thấy kết quả ngoài quyền, coi đó là sự cố bảo mật. Ghi nhận phạm vi, ngăn tiếp tục lộ dữ liệu theo quy trình của tổ chức, rồi mới tối ưu chất lượng search. Không mở rộng quyền hoặc tắt permission policy để làm kết quả xuất hiện trở lại.

## 2. Mô hình luồng tìm kiếm cần hiểu

Backstage có thể tổng hợp kết quả từ nhiều nguồn. Cấu trúc triển khai thay đổi theo phiên bản, plugin và search engine được cấu hình, nhưng luồng khái quát thường gồm:

~~~text
User / Browser
      |
      v
Search UI (SearchBar, SearchPage, filters)
      |
      v
Backstage Search API
      |
      +------ Identity / Permission policy
      |
      v
Search backend
      |
      +------ Query parsing / filters / pagination
      |
      v
Search engine
      ^
      |
      +------ Search index
                ^
                |
          Search collators
            |       |       |
            v       v       v
          Catalog  TechDocs  Other sources
            |       |       |
            v       v       v
         Catalog   Docs    Plugin-specific
         providers  build   data sources
~~~

Các thành phần chính:

- **Search UI:** nhận query, loại document, filter, sort và page; hiển thị kết quả.
- **Search API/backend:** xác thực request, xử lý query, gọi engine và áp dụng authorization theo thiết kế của hệ thống.
- **Search collator:** thu thập document từ Catalog, TechDocs hoặc nguồn khác; chuyển dữ liệu nguồn thành tài liệu có thể tìm kiếm.
- **Search index/engine:** lưu và truy vấn document đã được index; engine có thể là PostgreSQL hoặc một backend khác tùy cấu hình.
- **Nguồn dữ liệu:** Catalog entity, tài liệu TechDocs, repository hoặc dữ liệu do plugin cung cấp.
- **Permission policy:** quyết định danh tính được phép thực hiện hành động nào trên resource nào. Cách tích hợp vào search phải được kiểm tra trong phiên bản và plugin thực tế.

Search index là bản chiếu phục vụ truy vấn. Nó không nhất thiết là nguồn dữ liệu chuẩn và có thể cập nhật trễ so với Catalog hoặc repository. Entity hiển thị trong Catalog không tự động chứng minh rằng search document đã được tạo; ngược lại, document cũ có thể còn trong index sau khi nguồn đã thay đổi hoặc quyền đã bị thu hồi.

## 3. Phân loại triệu chứng trước khi sửa

| Triệu chứng | Nhóm nguyên nhân có thể gặp | Kiểm tra đầu tiên |
|---|---|---|
| Không có kết quả cho mọi query | Search API, engine, backend hoặc index ngừng hoạt động | Health/log, request API, engine connectivity |
| Chỉ thiếu một Component | Catalog ingestion, collator filter, annotation hoặc index stale | Entity tồn tại và collator có document không |
| Chỉ một loại kết quả bị thiếu | Collator/module tương ứng không chạy hoặc type filter sai | Document type, schedule và log của collator |
| Kết quả cũ sau khi source đã sửa | Index chưa được cập nhật, refresh bị lỗi hoặc cache | Timestamp, collator run và index state |
| Query trả kết quả khi nhập một từ nhưng không trả cụm từ | Tokenization, analyzer, stemming hoặc query semantics | So sánh query đơn giản và phrase |
| Kết quả bị lặp | Nhiều location/provider/collator cùng tạo document hoặc key không ổn định | Document identity, origin và collator |
| Kết quả đúng nhưng filter sai | Filter mapping, namespace/kind, document type hoặc query parser | Request parameters và document fields |
| Người dùng A thấy, người dùng B không thấy | Khác role, group membership, permission hoặc cache theo identity | So sánh token context và policy decision |
| Người dùng thường thấy tài nguyên nội bộ | Backend authorization thiếu hoặc áp dụng không nhất quán | Kiểm tra API trực tiếp và mọi response field |
| Search UI ẩn kết quả nhưng API vẫn trả | Chỉ lọc trên frontend | Backend response và permission enforcement |
| Chỉ snippet/facet/suggestion làm lộ dữ liệu | Trường dữ liệu phụ chưa được bảo vệ | Kiểm tra toàn bộ payload, không chỉ result link |

Không bắt đầu bằng cách rebuild toàn bộ index. Trước tiên phải xác định lỗi thuộc nguồn dữ liệu, quá trình thu thập, truy vấn hay quyền; rebuild không sửa được permission policy sai và có thể làm lộ thêm dữ liệu nếu document được tạo từ nguồn chưa lọc.

## 4. Thu thập thông tin tái hiện lỗi

Mỗi lần điều tra cần ghi:

- Môi trường, cluster/namespace, URL portal và phiên bản Backstage.
- Release ID hoặc image digest của frontend/backend.
- Query chính xác, ký tự hoa/thường, dấu tiếng Việt, dấu nháy và ký tự đặc biệt.
- Document type, filter, sort, page limit và page cursor.
- Tài khoản test, role và nhóm được ánh xạ; không ghi token hoặc claim nhạy cảm.
- Tài nguyên mong đợi, entity ref hoặc URL nguồn.
- Thời điểm source thay đổi, thời điểm collator chạy và thời điểm lỗi quan sát.
- Kết quả thực tế theo từng user: có kết quả, không có kết quả hay có dữ liệu vượt quyền.

### 4.1. Tạo bộ query tái hiện

Dùng cùng bộ query cho mỗi vai trò:

| Query | Mục đích |
|---|---|
| Tên chính xác của Component | Kiểm tra exact/near-exact match |
| Một phần tên | Kiểm tra tokenization và prefix behavior |
| Từ mô tả trong metadata | Kiểm tra trường text được index |
| Owner hoặc tên Group | Kiểm tra owner metadata có được đưa vào document |
| Tên tài liệu TechDocs | Kiểm tra collator tài liệu |
| Từ khóa không tồn tại | Xác nhận empty state bình thường |
| Từ khóa của tài nguyên bị hạn chế | Kiểm tra authorization và rò rỉ |

Dùng một tài nguyên được phép xem và một tài nguyên cố ý bị giới hạn làm test fixture. Đặt tên giả lập, không dùng tên dự án hoặc thông tin nhạy cảm trong production.

### 4.2. Kiểm tra đường request trong browser

Mở Developer Tools ở môi trường được phép và ghi nhận:

- Request search được gửi tới endpoint nào.
- Query/filter/type/page parameters thực tế.
- HTTP status, response time và lỗi network.
- Response body có result, total, facets, cursor hoặc metadata gì.
- Có request retry, cache hit hoặc response từ service worker không.

Redact Authorization header, cookie, query có dữ liệu cá nhân và nội dung nhạy cảm trước khi lưu HAR hoặc screenshot. Không chia sẻ file HAR nguyên bản nếu có credential.

## 5. Kiểm tra Search API và backend

### 5.1. Phân biệt lỗi frontend với backend

- Nếu UI không gửi request khi submit, kiểm tra SearchBar, route, state và frontend plugin registration.
- Nếu request trả 4xx, kiểm tra input, query parameters, auth và permission.
- Nếu request trả 5xx hoặc timeout, kiểm tra backend log, engine connection và downstream.
- Nếu API trả kết quả đúng nhưng UI hiển thị sai, kiểm tra mapping, result renderer, filter state và cache phía frontend.
- Nếu API trả kết quả sai, tiếp tục truy vết backend, engine và collator.

Không chỉ nhìn status 200. Kiểm tra response có đúng document type, title, location, filter, pagination và nội dung mong đợi hay không.

### 5.2. Kiểm tra endpoint

Một số cấu hình Backstage expose search query qua backend route dạng /api/search/query. Endpoint, HTTP method, request schema và response có thể khác theo phiên bản/plugin. Xác nhận route thực tế từ cấu hình và network trace trước khi dùng lệnh kiểm tra.

Ví dụ minh họa gọi GET query bằng token của tài khoản thử nghiệm:

~~~bash
curl --fail-with-body --get "$BACKSTAGE_URL/api/search/query" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --data-urlencode "term=orders"
~~~

Lệnh trên chỉ dùng nếu phiên bản Search backend đang cài hỗ trợ route và query shape tương ứng. Dùng token ngắn hạn của test user, không echo token, không ghi shell history dùng chung và không chạy bằng tài khoản admin khi đang kiểm tra quyền của user thường.

### 5.3. Kiểm tra log backend

Tìm log theo thời gian request và correlation/request ID. Phân loại:

- Authentication hoặc identity resolution failure.
- Permission policy decision hoặc lỗi gọi permission service.
- Query parse/validation error.
- Search engine timeout, connection pool exhausted hoặc index unavailable.
- Collator scheduling, collection hoặc indexing error.
- Lỗi mapping/serialization của document.
- Rate limit, retry hoặc upstream timeout.

Nếu log hiện tại không có request ID, ghi timestamp chính xác và đối chiếu trace/log trong cùng cửa sổ. Không bật debug logging rộng trên production nếu có thể làm lộ token hoặc nội dung tài liệu.

## 6. Điều tra nguồn dữ liệu và Catalog collator

Nếu chỉ thiếu một entity hoặc một nhóm entity, xác định tài nguyên có tồn tại và hợp lệ trong nguồn hay không trước khi kiểm tra search engine.

### 6.1. Xác minh entity trong Catalog

Kiểm tra:

1. Entity ref có đúng kind, namespace và name không.
2. Entity đã được ingest thành công chưa.
3. Origin/location có trỏ tới nguồn đúng không.
4. catalog-info.yaml có parse và validate được không.
5. Owner, system, lifecycle và annotation có giá trị hợp lệ không.
6. Provider/location có lỗi fetch hoặc permission không.
7. Entity có bị exclude bởi rule/filter của collator không.

Ví dụ Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: billing-api
  description: API xử lý thanh toán thử nghiệm
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
~~~

Đây là fixture minh họa. Annotation TechDocs và owner phải phù hợp với cấu hình thực tế; không thêm metadata tùy tiện để “ép” entity xuất hiện trong search.

### 6.2. Entity có trong Catalog nhưng thiếu trong search

Kiểm tra theo thứ tự:

- Catalog entity thực sự được hiển thị qua API/UI cho user đang thử.
- Search collator dành cho Catalog đã được đăng ký và khởi tạo.
- Scheduler/job của collator có chạy gần thời điểm cần kiểm tra.
- Collator có thu thập entity đó hay loại vì filter/annotation.
- Việc chuyển entity thành SearchDocument có lỗi hoặc bỏ field nào.
- Index có document tương ứng và document type đúng.
- Search engine có thể tìm document bằng query đơn giản.

Một entity có thể hợp lệ trong Catalog nhưng không có trong index do collator chưa chạy, lỗi permission đọc nguồn, filter, mapping hoặc indexing failure. Xác định đúng tầng trước khi thực hiện reindex.

### 6.3. Owner metadata không đồng nghĩa quyền truy cập

Owner giúp xác định trách nhiệm quản lý và quan hệ tổ chức. Không mặc định rằng chỉ owner mới được xem entity hoặc tất cả thành viên của Group owner đều có quyền đọc mọi trường dữ liệu. Quyền thực tế phải được định nghĩa bởi permission policy, resource rules và cách tích hợp của plugin.

Nếu yêu cầu sản phẩm là giới hạn khả năng khám phá theo owner/group, cần triển khai quy tắc authorization rõ ràng ở backend. Chỉ đưa owner vào filter UI không bảo vệ dữ liệu.

## 7. Kiểm tra collator và search index

### 7.1. Kiểm tra từng collator

Với mỗi nguồn, ghi:

| Thuộc tính | Cần xác minh |
|---|---|
| Tên collator | Plugin/package và nguồn dữ liệu |
| Registration | Backend có load module và đăng ký collator không |
| Schedule | Chu kỳ, lần chạy gần nhất, timeout và retry |
| Source access | Quyền đọc Catalog/TechDocs/SCM hoặc API |
| Document count | Số document thu thập, bỏ qua và lỗi |
| Document identity | Key ổn định, tránh trùng hoặc ghi đè nhầm |
| Mapping | title, text, location, type và filter metadata |
| Authorization | Document được lọc hoặc bảo vệ theo policy ra sao |

Một collator thành công ở lần chạy gần nhất không đảm bảo document hiện tại đúng. So sánh source timestamp, collator run timestamp và index state.

### 7.2. Phân biệt indexing với querying

- **Indexing:** lấy source, tạo document, cập nhật/xóa document trong index.
- **Querying:** parse query, chọn document type/filter, áp dụng authorization và trả kết quả.

Nếu document chưa được index, sửa query không thể tạo ra kết quả. Nếu document đã có nhưng query không tìm được, kiểm tra analyzer, mapping, filter, type và pagination.

### 7.3. Kiểm tra document mẫu

Nếu engine hoặc công cụ quản trị cho phép kiểm tra an toàn, tìm một document bằng khóa không nhạy cảm và đối chiếu:

- Document identity có ổn định không.
- Source URL/location có đúng không.
- Type và namespace có đúng không.
- Title/text có chứa nội dung mong muốn không.
- Timestamp/version có mới không.
- Các trường filter có phản ánh nguồn hiện tại không.
- Trường nhạy cảm có bị đưa vào index ngoài chủ đích không.

Không truy vấn trực tiếp index production bằng quyền rộng nếu chưa có quy trình được phê duyệt. Không export toàn bộ index để điều tra một document.

### 7.4. Reindex có kiểm soát

Chỉ reindex sau khi đã xác định nguyên nhân và đánh giá tác động:

1. Ghi số document và trạng thái hiện tại.
2. Xác định collator/source bị ảnh hưởng.
3. Xác minh lỗi nguồn, mapping hoặc permission đã được sửa.
4. Kiểm tra cơ chế full rebuild/incremental update của engine đang dùng.
5. Thực hiện trên staging hoặc phạm vi nhỏ trước.
6. Theo dõi thời gian chạy, lỗi, document count và tài nguyên.
7. Kiểm tra kết quả bằng bộ query và vai trò đã định nghĩa.
8. Có phương án phục hồi index hoặc quay lại cấu hình trước nếu rebuild làm mất dữ liệu cần thiết.

Reindex có thể làm tăng tải backend/database và tạo khoảng trống kết quả trong lúc rebuild, tùy engine. Không xóa index thủ công hoặc chạy nhiều rebuild đồng thời khi chưa hiểu semantics của engine.

## 8. Điều tra query, filter và relevance

### 8.1. Query semantics

So sánh lần lượt:

- Từ khóa ngắn với tên đầy đủ.
- Không dấu với có dấu tiếng Việt.
- Một từ với cụm từ.
- Exact term với một phần term.
- Query có dấu gạch nối, dấu chấm hoặc ký tự đặc biệt.
- Query có và không có filter.
- Query với từng document type.

Search engine có thể token hóa, chuẩn hóa dấu, stemming hoặc phân tích cụm từ khác nhau. Không mặc định mọi engine xử lý tiếng Việt như nhau.

### 8.2. Filter và pagination

Kiểm tra:

- Filter key có khớp field được index không.
- Filter value có đúng kiểu, namespace và casing không.
- Có filter mặc định do UI thêm vào không.
- Page cursor/page limit có làm người dùng chỉ xem trang đầu không.
- Sort order có đẩy kết quả cần thiết xuống dưới không.
- Filter nhiều giá trị dùng AND hay OR theo semantics của API.
- Kết quả bị giới hạn bởi maximum page size hoặc query timeout không.

Một filter sai có thể tạo empty state dù index chứa document. Tái hiện request với cùng query nhưng bỏ từng filter một để cô lập điều kiện làm mất kết quả.

### 8.3. Relevance và ranking

Khi kết quả tồn tại nhưng thứ tự không hợp lý, kiểm tra:

- Trường nào được đưa vào full-text search.
- Trọng số title so với description/text.
- Boost theo loại document hoặc metadata.
- Query parser và analyzer.
- Duplicate document làm kết quả quan trọng bị đẩy xuống.
- Ranking có áp dụng sau filter hay không.

Không sửa ranking để bù cho lỗi index hoặc permission. Relevance là chất lượng sắp xếp; authorization là điều kiện bảo vệ dữ liệu.

## 9. Điều tra quyền truy cập và nguy cơ rò rỉ

Đây là phần ưu tiên cao nhất khi search trả dữ liệu không đúng quyền.

### 9.1. Xác định nguồn sự thật của quyền

Vẽ rõ:

1. User đăng nhập bằng provider nào.
2. Identity resolver ánh xạ sang user entity nào.
3. Group membership được đồng bộ từ đâu.
4. Permission policy và rule nào áp dụng.
5. Resource nào được bảo vệ: Catalog entity, TechDocs page, repository, pipeline hay document search.
6. Plugin/collator nào có trách nhiệm thực thi hoặc truyền tiếp authorization.
7. Search backend có kiểm tra quyền trước khi trả document không.
8. Các endpoint tải chi tiết tài nguyên có kiểm tra quyền độc lập không.

Permission framework và plugin integration thay đổi theo phiên bản. Kiểm tra các permission definition, policy rule, module và backend wiring thực sự được đăng ký trong portal. Không suy ra rằng cài permission framework đồng nghĩa mọi search collator đã tự động bảo vệ từng document.

### 9.2. Phân biệt ẩn UI với authorization backend

Ẩn một card hoặc filter trên frontend chỉ cải thiện trải nghiệm. Người dùng vẫn có thể gọi trực tiếp Search API hoặc endpoint khác. Vì vậy:

- Backend phải xác thực danh tính và áp dụng authorization phù hợp.
- Mọi đường truy cập tới dữ liệu chi tiết phải có kiểm tra quyền riêng.
- Search response không được trả trường nhạy cảm chỉ vì link đích đã bị chặn.
- Cache phải phân tách theo user/permission context nếu response khác nhau theo quyền.
- Facet, count, suggestion và snippet cũng cần được đánh giá về khả năng tiết lộ thông tin.

Nếu policy chỉ lọc ở frontend, ghi nhận đây là lỗ hổng thiết kế và xử lý theo quy trình security của tổ chức.

### 9.3. Kiểm thử ma trận vai trò

Dùng tài khoản test đại diện:

| Vai trò | Tài nguyên public/internal được phép | Tài nguyên hạn chế |
|---|---|---|
| Anonymous hoặc chưa đăng nhập | Theo policy công khai | Không thấy |
| Developer thông thường | Tài nguyên được phép theo role/group | Không thấy |
| Member của owner group | Theo policy được cấp cho group | Không thấy tài nguyên ngoài phạm vi |
| Maintainer/owner | Tài nguyên thuộc phạm vi trách nhiệm | Không tự động có quyền admin toàn portal |
| Portal admin | Theo quyền quản trị được cấp | Vẫn phải tuân thủ audit và policy |

Không giả định tên role trong bảng tồn tại sẵn. Ánh xạ tới role/group thật của tổ chức và kiểm tra permission policy đang chạy.

Với mỗi user, chạy cùng query và kiểm tra:

- Kết quả trong Search UI.
- Response Search API trực tiếp.
- Total/count/facet.
- Snippet/title/location/metadata.
- Autocomplete hoặc suggestion nếu có.
- Trang entity/TechDocs/repository khi mở link.
- Pagination và page cursor.
- Kết quả sau khi quyền/group membership bị thu hồi.

Tài nguyên bị hạn chế không được lộ qua bất kỳ trường hoặc endpoint nào mà user không được phép đọc.

### 9.4. Cache và thay đổi quyền

Một lỗi thường gặp là quyền đã thay đổi nhưng search result cache hoặc index chưa được cập nhật.

Điều tra:

- Cache nằm ở frontend, reverse proxy, API gateway, backend hay search engine.
- Cache key có chứa user/role/permission context không.
- TTL và invalidation khi group membership hoặc policy thay đổi.
- Search document có lưu access metadata cũ không.
- Collator có đồng bộ việc thu hồi quyền/xóa entity không.
- Endpoint chi tiết có re-check quyền khi user mở kết quả không.

Nếu không thể chứng minh cache tách biệt theo authorization context, không cache response chứa kết quả bị giới hạn dùng chung cho nhiều user.

### 9.5. Xử lý khi phát hiện lộ dữ liệu

1. Ghi nhận query, user test, document, response field và thời điểm.
2. Dùng quy trình incident/security của tổ chức để hạn chế truy cập hoặc dừng đường trả dữ liệu bị ảnh hưởng.
3. Không xóa log hoặc index trước khi lưu evidence được phép.
4. Xác định tất cả nguồn/collator/plugin và endpoint có thể lộ cùng dữ liệu.
5. Sửa backend authorization hoặc document filtering ở đúng lớp.
6. Kiểm tra cache, index cũ, facet và suggestion.
7. Kiểm thử lại bằng vai trò không được phép, bao gồm API trực tiếp.
8. Ghi phạm vi, thời gian phơi lộ, người xử lý và quyết định đóng sự cố.

Không chia sẻ payload chứa dữ liệu bị lộ trong ticket/chat công khai. Chỉ lưu phần tối thiểu đã được redacted theo quy định.

## 10. Cây quyết định điều tra nhanh

~~~text
Search có lỗi?
    |
    +-- UI không gửi request?
    |       |
    |       +-- Kiểm tra frontend state, route, plugin
    |
    +-- API lỗi hoặc timeout?
    |       |
    |       +-- Kiểm tra auth, backend log, engine connection
    |
    +-- API trả rỗng?
    |       |
    |       +-- Source có dữ liệu?
    |       |      |
    |       |      +-- Không: sửa Catalog/provider/source
    |       |      |
    |       |      +-- Có: collator đã index document?
    |       |                |
    |       |                +-- Chưa: sửa collator/schedule/indexing
    |       |                +-- Rồi: kiểm tra query/filter/analyzer
    |
    +-- API trả dữ liệu cũ/sai?
    |       |
    |       +-- Đối chiếu source, document, mapping, cache và ranking
    |
    +-- API trả tài nguyên ngoài quyền?
            |
            +-- Ưu tiên xử lý security incident
            +-- Kiểm tra backend permission, collator, cache, facets
            +-- Test lại API trực tiếp theo ma trận vai trò
~~~

## 11. Runbook xử lý sự cố theo trình tự

### Bước 1 — Xác định mức độ ảnh hưởng

- Không có kết quả với mọi user: kiểm tra availability của Search backend/engine.
- Chỉ một nguồn thiếu kết quả: khoanh vùng collator và source.
- Một user/role bị sai: kiểm tra identity, group, policy và cache.
- Có kết quả ngoài quyền: ưu tiên containment/security response.
- Kết quả cũ hoặc trùng: kiểm tra freshness, document identity và index update.

### Bước 2 — Tái hiện có kiểm soát

Chạy cùng bộ query với một tài khoản được phép và một tài khoản không được phép. Ghi request parameters, response đã redacted và timestamp. Không dùng tài khoản admin để đại diện hành vi của user thường.

### Bước 3 — Truy vết một document

Chọn một tài nguyên cần tìm, lần theo:

~~~text
Source record / Catalog entity
       |
       v
Collator input
       |
       v
Search document
       |
       v
Search index
       |
       v
Query/filter/permission
       |
       v
API response
       |
       v
Search UI
~~~

Ghi lại bước đầu tiên mà dữ liệu bị mất, cũ, biến đổi sai hoặc không còn được bảo vệ.

### Bước 4 — Sửa nguyên nhân tại đúng lớp

- Source lỗi: sửa entity descriptor/provider hoặc quyền đọc source.
- Collator lỗi: sửa registration, schedule, filter, mapping hoặc error handling.
- Index lỗi: dùng quy trình incremental/full reindex phù hợp.
- Query/filter lỗi: sửa request mapping, analyzer hoặc UI state.
- Permission lỗi: sửa backend policy/integration, kiểm tra cache và tất cả response fields.

Không dùng một thay đổi rộng như cấp quyền admin hoặc tắt filter để giải quyết lỗi cục bộ.

### Bước 5 — Xác minh sau sửa

- Chạy lại query ban đầu và query đối chứng.
- Kiểm tra kết quả theo từng vai trò.
- Kiểm tra Search API trực tiếp.
- Kiểm tra title, snippet, location, facet, count và pagination.
- Mở link đích để xác nhận endpoint chi tiết cũng bảo vệ đúng.
- Xác minh document freshness và không có duplicate.
- Theo dõi error rate, latency, collator schedule và index health.

### Bước 6 — Đóng sự cố

Ghi root cause, release/config revision, tài nguyên bị ảnh hưởng, thời gian phát hiện/phục hồi, test evidence, rủi ro còn lại và người chịu trách nhiệm. Nếu chưa xác minh được quyền hoặc freshness, giữ trạng thái mở/HOLD thay vì kết luận đã xử lý xong.

## 12. Ví dụ tình huống và cách chẩn đoán

### Tình huống A — Component có trong Catalog nhưng search không tìm thấy

**Triệu chứng:** trang entity mở được bằng URL trực tiếp, nhưng tìm tên Component không có kết quả.

**Điều tra:**

1. Xác nhận entity ref và trạng thái Catalog.
2. Kiểm tra user có quyền xem entity không.
3. Kiểm tra Catalog collator registration và lần chạy gần nhất.
4. Kiểm tra entity có bị filter khỏi collator không.
5. Tìm document theo entity ref trong index bằng công cụ được phép.
6. Nếu document không có, kiểm tra collator log/mapping; nếu có, kiểm tra type/filter/analyzer/query.
7. Chạy lại query với tên ngắn và bỏ filter để cô lập nguyên nhân.

**Khôi phục:** sửa collator/filter/mapping hoặc indexing job, cập nhật document theo quy trình phù hợp, rồi chạy lại ma trận query. Không thêm một entity trùng chỉ để search có kết quả.

### Tình huống B — User ngoài team thấy tên service nội bộ

**Triệu chứng:** user thông thường tìm tên một service hạn chế và thấy title/snippet dù không mở được trang entity.

**Điều tra:**

1. Ghi lại query và response đã redacted.
2. Xác nhận identity/group của user test.
3. Gọi Search API trực tiếp bằng credential của user đó trong môi trường an toàn.
4. Kiểm tra search backend có áp dụng permission policy cho document hay chỉ kiểm tra quyền khi mở link.
5. Kiểm tra facet, count, suggestion và cache.
6. Kiểm tra document source/collator có access metadata hoặc filter đúng không.

**Khôi phục:** hạn chế đường trả dữ liệu theo quy trình incident, sửa authorization ở backend/collator, vô hiệu hoặc làm mới cache phù hợp, cập nhật index khi cần và test lại bằng user không có quyền. Không coi việc endpoint entity trả 403 là đủ nếu search response vẫn làm lộ metadata.

### Tình huống C — Search chỉ trả dữ liệu cũ sau khi đổi owner

**Triệu chứng:** Catalog đã cập nhật owner nhưng kết quả search hoặc filter owner vẫn hiển thị nhóm cũ.

**Điều tra:**

1. So sánh entity hiện tại với SearchDocument.
2. Kiểm tra collator schedule và thời gian index lần cuối.
3. Xác minh field owner được mapping vào document từ nguồn nào.
4. Kiểm tra cache và query filter.
5. Kiểm tra quyền sau khi owner/group membership thay đổi.

**Khôi phục:** sửa mapping hoặc schedule nếu cần, cập nhật document và cache theo cơ chế của hệ thống, rồi kiểm tra search và quyền của cả owner cũ lẫn owner mới.

### Tình huống D — TechDocs tìm được tiêu đề nhưng mở trang bị lỗi

**Triệu chứng:** Search trả document TechDocs nhưng click vào trang tài liệu trả 404/403.

**Điều tra:** kiểm tra document location, publisher path, artifact hiện có, quyền đọc storage, entity annotation và authorization ở endpoint tài liệu.

**Khôi phục:** sửa source/publisher/path hoặc permission tương ứng; publish lại khi cần. Search document và TechDocs artifact có vòng đời riêng, vì vậy phải xác minh cả hai sau khi sửa.

## 13. Observability và cảnh báo

Theo dõi theo từng collator, search engine và endpoint:

| Tín hiệu | Ý nghĩa |
|---|---|
| Search API request rate | Lưu lượng và biến động sử dụng |
| Search API error rate | Lỗi 4xx/5xx và lỗi upstream |
| Query latency p50/p95/p99 | Trải nghiệm và nghẽn truy vấn |
| Engine connection/timeout | Sức khỏe search engine |
| Collator run success/failure | Tính liên tục của ingestion |
| Collator duration | Job có chạy quá chu kỳ không |
| Document count/changes | Phát hiện index rỗng, giảm bất thường hoặc tăng đột biến |
| Index freshness lag | Độ trễ từ source tới search |
| Permission deny/error | Lỗi policy và hành vi truy cập |
| Cache hit/invalidation | Nguy cơ dữ liệu cũ hoặc cache sai identity |

Cảnh báo nên có ngưỡng theo baseline và mức độ dịch vụ. Ví dụ:

- Search API 5xx vượt ngưỡng trong một cửa sổ liên tục.
- p95 latency tăng mạnh so với baseline.
- Collator thất bại liên tiếp hoặc freshness lag vượt SLA nội bộ.
- Document count giảm bất thường sau release.
- Permission service timeout hoặc policy evaluation lỗi.
- Phát hiện response có tài nguyên không được phép trong kiểm thử bảo mật.

Không đặt alert chỉ dựa vào tổng document count. Một index có số lượng document bình thường vẫn có thể thiếu một nguồn hoặc lộ document hạn chế.

## 14. Phòng ngừa tái diễn

### 14.1. Quản lý chất lượng Catalog và nguồn dữ liệu

- Chuẩn hóa catalog descriptor và validate trong CI.
- Yêu cầu owner/group hợp lệ và metadata tối thiểu.
- Kiểm tra repository/location access bằng integration identity.
- Theo dõi provider errors và unresolved relations.
- Định nghĩa source of truth cho từng loại entity và tài liệu.

### 14.2. Quản lý collator/index

- Version hóa cấu hình collator và document mapping.
- Kiểm thử document fixture trước khi nâng cấp plugin/engine.
- Có cơ chế cập nhật và xóa document khi source thay đổi hoặc bị thu hồi.
- Đặt timeout/retry/backoff phù hợp.
- Theo dõi freshness lag, document count và job failure.
- Có runbook reindex và phục hồi index đã được diễn tập.

### 14.3. Quản lý quyền

- Kiểm tra permission policy ở backend cho mọi đường trả dữ liệu.
- Xác minh identity resolver và Group membership.
- Tách quyền quản trị khỏi quyền đọc search.
- Test negative authorization trong CI/staging.
- Kiểm tra cả Search API, endpoint chi tiết, facets, snippets và suggestions.
- Phân tách cache theo quyền hoặc tránh cache response nhạy cảm dùng chung.
- Kiểm tra lại quyền sau khi chuyển owner hoặc thu hồi membership.

### 14.4. Kiểm thử trước khi phát hành

Mỗi thay đổi liên quan search cần chạy:

1. Unit/contract test cho query mapping và document transformation.
2. Integration test cho từng collator và search engine.
3. Functional test cho query, filter, sort và pagination.
4. Authorization test theo nhiều role.
5. Negative test chứng minh user không quyền không nhận document hoặc metadata.
6. Regression test cho cache và thay đổi membership.
7. Load test phù hợp với lượng document và query dự kiến.
8. Reindex/recovery rehearsal khi thay engine hoặc schema.

## 15. Bài thực hành

**Bối cảnh:** portal có Catalog, TechDocs và một plugin DevOps. Team Platform nhận hai báo cáo: developer không tìm thấy một API mới đăng ký; một user không thuộc team lại nhìn thấy snippet của một service nội bộ.

### Nhiệm vụ

1. Chọn một Component và một tài liệu TechDocs làm fixture được phép tìm.
2. Chọn một fixture hạn chế chỉ owner group được xem theo policy lab.
3. Tạo ba user test đại diện: developer, owner và user ngoài team.
4. Ghi baseline query, result, filter, document type và response theo từng user.
5. Mô phỏng một Catalog collator không cập nhật document sau khi source thay đổi.
6. Xác định document bị thiếu ở source, collator, index hay query.
7. Khôi phục indexing và xác nhận freshness.
8. Mô phỏng cấu hình search trả metadata hạn chế cho user ngoài team trong môi trường test.
9. Xác định response field bị lộ: title, snippet, location, count, facet hay suggestion.
10. Sửa backend authorization/collator theo policy được định nghĩa.
11. Kiểm tra API trực tiếp, UI và endpoint chi tiết bằng user ngoài team.
12. Thu hồi membership của một user test và kiểm tra cache/index sau thay đổi.
13. Lưu log đã redacted, query, document ref, policy decision và kết quả test.
14. Viết incident record nêu root cause, containment, remediation, verification và residual risk.

### Mẫu kết quả điều tra

| Trường | Giá trị |
|---|---|
| Incident/Lab ID | |
| Environment/release | |
| User role | |
| Query và filters | |
| Expected result | |
| Actual result | |
| Source/entity ref | |
| Collator và run time | |
| Document/index state | |
| API response | |
| Permission decision | |
| Root cause | |
| Remediation | |
| Retest result | PASS / FAIL / HOLD |
| Evidence location | |
| Residual risk/owner | |

### Câu hỏi tự đánh giá

1. Entity có trong Catalog nhưng thiếu trong search có chứng minh Catalog lỗi không?  
   *Không. Cần kiểm tra collator, document mapping, index, filter và query.*

2. Vì sao không nên rebuild index ngay khi search trả rỗng?  
   *Vì có thể lỗi nằm ở query, permission hoặc nguồn; rebuild có thể gây tải và không giải quyết nguyên nhân.*

3. UI ẩn một kết quả có đủ để bảo vệ dữ liệu không?  
   *Không. Search API và mọi endpoint phải kiểm tra quyền ở backend.*

4. Vì sao title hoặc facet cũng có thể là dữ liệu nhạy cảm?  
   *Tên service, nhóm sở hữu, số lượng hoặc đường dẫn có thể tiết lộ hệ thống nội bộ dù nội dung chi tiết bị chặn.*

5. Khi Group membership bị thu hồi, điều gì cần kiểm tra ngoài Catalog?  
   *Identity mapping, permission decision, search document, cache, suggestion và endpoint chi tiết.*

6. Khi nào cần reindex?  
   *Khi đã xác định document index thiếu/cũ hoặc mapping thay đổi và đã sửa nguyên nhân ở source/collator; thực hiện theo quy trình phù hợp với engine.*

## 16. Checklist đóng sự cố

**Tái hiện và khoanh vùng**

- [ ] Query, filter, document type, user role và môi trường đã được ghi.
- [ ] Đã phân biệt UI, API, collator, index, engine, source và permission.
- [ ] Có tài nguyên đối chứng được phép và tài nguyên hạn chế.

**Chất lượng kết quả**

- [ ] Source/entity hợp lệ và đúng owner metadata.
- [ ] Collator registration, schedule và log đã được kiểm tra.
- [ ] Document identity, mapping, freshness và duplicate đã được xác minh.
- [ ] Query semantics, filter, ranking và pagination đã được kiểm tra.
- [ ] Reindex chỉ chạy khi có nguyên nhân và kế hoạch phục hồi rõ ràng.

**Authorization**

- [ ] Identity và group membership được xác minh.
- [ ] Backend permission policy được kiểm tra.
- [ ] Search API trực tiếp không trả tài nguyên ngoài quyền.
- [ ] Snippet, location, facet, count và suggestion không làm lộ dữ liệu.
- [ ] Cache được phân tách theo authorization context hoặc không cache dữ liệu nhạy cảm dùng chung.
- [ ] Endpoint chi tiết kiểm tra quyền độc lập.
- [ ] Negative test sau thu hồi quyền đạt.

**Đóng sự cố**

- [ ] Đã chạy lại query và smoke test theo từng role.
- [ ] Search API latency/error và collator freshness trở lại bình thường.
- [ ] Evidence đã redacted và lưu đúng nơi.
- [ ] Root cause, remediation, owner và residual risk được ghi.
- [ ] Security incident đã được chuyển đúng quy trình nếu có lộ dữ liệu.

**Kết quả mong đợi:** người vận hành xác định được tại sao kết quả bị thiếu hoặc sai quyền bằng cách truy vết từ nguồn dữ liệu qua collator, index, query và backend authorization. Search chỉ được xem là phục hồi khi user hợp lệ tìm thấy đúng tài nguyên, user không hợp lệ không nhận được cả document lẫn metadata nhạy cảm, và kết quả đã cập nhật theo trạng thái nguồn hiện tại.
