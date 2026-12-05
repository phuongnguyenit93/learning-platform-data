# Vô hiệu hóa kết quả truy vấn khi dữ liệu thành viên thay đổi

> **Học phần:** DATA_CACHING · **Chương:** Cache truy vấn

Một nền tảng học trực tuyến có API `GET /api/public/courses?category=42&sort=popular&page=0&size=20`. Kết quả được cache trong Redis và Caffeine để giảm độ trễ truy vấn PostgreSQL. Khi admin **thêm một khóa học vào danh mục 42**, service cập nhật database rồi xóa cache của **khóa học vừa sửa**. Endpoint đọc chi tiết khóa học đúng, nhưng danh sách danh mục vẫn thiếu khóa học mới; tổng số kết quả không đổi, những trang sau có thể bị lệch vị trí. Ngược lại, khi một khóa học **rời** danh mục, nó vẫn xuất hiện trong danh sách cached và người dùng tiếp tục thấy một phần tử không còn đủ điều kiện.

Đây không phải lỗi “Redis không xóa được key”, mà là lỗi xác định **dependency**. Kết quả truy vấn phụ thuộc vào **tập thành viên**, **điều kiện lọc**, **thứ tự**, **phân trang**, **projection**, **quyền hiển thị** và **phiên bản của dữ liệu nguồn**. Một thay đổi có thể làm sai nhiều kết quả truy vấn ngay cả khi bản ghi bị thay đổi **chưa từng nằm trong những kết quả đang cache**.

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn trong khi kiểm soát tính đúng đắn, độ mới, dung lượng. Bài học này tập trung vào **vô hiệu hóa cache kết quả truy vấn khi dữ liệu thành viên thay đổi**: xác định before/after membership, chọn exact-key invalidation hay group generation, xử lý page/count/search, phát sự kiện sau DB commit, chống stale fill và kiểm thử với Spring Cache, Caffeine, Redis.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache đối tượng** và **cache kết quả truy vấn**; giải thích vì sao evict object key không đủ cho danh sách.
2. Xác định một mutation làm thay đổi **membership, sort position, projection, count và aggregate** của những truy vấn nào.
3. Dùng trạng thái **trước và sau thay đổi** để chọn đúng các nhóm truy vấn cần invalidation.
4. Thiết kế query cache key chuẩn hóa theo tenant, filter, sort, page/cursor, locale, permission scope và schema version.
5. So sánh exact-key eviction, dependency index, group-wide invalidation, generation/versioned keys và TTL.
6. Hiểu điểm yếu của reverse index chỉ ghi nhận **những row đang có trong kết quả**.
7. Thiết kế after-commit invalidation với transactional outbox, xử lý event lặp/đến trễ và stale loader.
8. Áp dụng Spring Cache, Redis, Caffeine mà không lạm dụng `@CacheEvict(allEntries=true)` hoặc kéo dài tuổi dữ liệu ở L1.
9. Đo invalidation lag, stale result, source QPS và kiểm thử thay đổi danh mục/phân trang với nhiều JVM.

## 2. Truy vấn khác một object lookup ở điểm nào?

Một truy vấn chi tiết theo ID:

~~~sql
SELECT id, title, status
FROM courses
WHERE tenant_id = :tenantId
  AND id = :courseId;
~~~

thường có một **dependency rõ**: một khóa học xác định và một projection/permission policy. Nhưng truy vấn danh sách:

~~~sql
SELECT id, title, popularity_score
FROM courses
WHERE tenant_id = :tenantId
  AND category_id = :categoryId
  AND status = 'PUBLISHED'
ORDER BY popularity_score DESC, id DESC
LIMIT :pageSize OFFSET :offset;
~~~

phụ thuộc cả các bản ghi **đủ điều kiện** và thứ tự tương đối của chúng. Một row chưa có mặt trong trang 0 có thể được publish, tăng popularity hoặc chuyển category rồi **chen vào đầu danh sách**, làm các row khác dịch sang trang sau.

### 2.1. Các dạng cache liên quan

| Dạng | Ví dụ key | Phụ thuộc nổi bật |
| --- | --- | --- |
| Object cache | `course-public:v3:t17:735` | Projection của course 735 |
| Filtered list | `course-list:v3:t17:c42:published` | Tập course trong danh mục |
| Sorted page | `course-page:v3:t17:c42:popular:p0:s20` | Membership **và** order |
| Count | `course-count:v3:t17:c42:published` | Số row thỏa predicate |
| Aggregate | `course-avg-rating:v2:t17:c42` | Giá trị của cả nhóm |
| Search result | `course-search:v4:t17:filtersHash:page0` | Nhiều thuộc tính/bộ lọc, index |
| Permission-scoped list | `my-courses:v2:t17:viewerScope:...` | Enrollment/quyền của viewer |

**Thay đổi một row không nhất thiết chỉ làm sai entry có row đó.** Một entry count không chứa danh sách row, nhưng vẫn phụ thuộc membership. Một cache page 2 có thể bị sai dù row vừa thay đổi chỉ xuất hiện ở page 0 sau mutation.

### 2.2. Vì sao invalidation khó hơn caching lúc đọc?

Khi đọc, query có đủ tham số để dựng key. Khi ghi, writer chỉ biết “course 735 đổi category từ 41 sang 42”, chưa chắc biết hệ đang cache những tổ hợp `filter + sort + page + locale` nào. Phải có **quy tắc ánh xạ mutation → query families** hoặc một cơ chế version/generation đủ rộng để tránh bỏ sót.

## 3. Mô hình hóa membership, projection và order

Gọi truy vấn là \(Q=(T,F,S,P,L,A,V)\), với:

- \(T\): tenant và phạm vi dữ liệu.
- \(F\): bộ lọc (category, published, rating, tags, price, v.v.).
- \(S\): thứ tự sort và quy tắc tie-breaker.
- \(P\): trang/size hoặc cursor.
- \(L\): locale/projection.
- \(A\): audience/authorization scope.
- \(V\): schema/generation version.

Gọi \(M_Q(x)\) là predicate “record \(x\) thuộc tập ứng viên của Q trước khi phân trang”. Kết quả của Q còn phụ thuộc hàm projection \(P_Q(x)\) và thứ tự \(S_Q(x)\).

Một mutation từ trạng thái \(x_{old}\) sang \(x_{new}\) có thể:

1. Thay **membership**: \(M_Q(x_{old}) \ne M_Q(x_{new})\).
2. Giữ membership nhưng thay **sort position**: sort key thay đổi.
3. Giữ membership/order nhưng thay **projection**: tiêu đề hoặc nhãn hiển thị khác.
4. Thay **aggregation**: rating, sum, count, min/max tùy công thức.
5. Thay **permission scope**: row vẫn tồn tại nhưng viewer không còn được xem.

### 3.1. Quy tắc invalidation khái niệm

~~~text
affected(Q, mutation):
    oldMember = matches(Q.filter, mutation.before)
    newMember = matches(Q.filter, mutation.after)

    if oldMember != newMember:
        return true  # membership tăng/giảm

    if oldMember and newMember:
        if relevantSortFieldChanged(Q, before, after):
            return true
        if relevantProjectedFieldChanged(Q, before, after):
            return true
        if relevantAggregateInputChanged(Q, before, after):
            return true
        if relevantAccessScopeChanged(Q, before, after):
            return true

    return false
~~~

Đây là điều kiện **bảo thủ**: một thay đổi sort field có thể không dịch row ra khỏi page đang cache, nhưng invalidation vẫn an toàn. Tối ưu để xóa ít hơn cần thêm bằng chứng rằng những page/aggregate cụ thể không đổi, và bằng chứng đó thường rất đắt dưới ghi đồng thời.

### 3.2. Membership và page membership không giống nhau

Một row có thể vẫn thuộc `category=42 AND status=PUBLISHED`, nhưng từ hạng 50 chuyển lên hạng 3 khi `popularity_score` tăng. Membership của **toàn bộ query** không đổi; membership của **page 0, page 1, page 2** có thể đổi. Vì vậy không thể chỉ so predicate lọc rồi kết luận không phải invalidate.

## 4. Ma trận mutation → query result bị ảnh hưởng

| Mutation | Object cache | Filter/list | Sorted page | Count | Aggregate |
| --- | --- | --- | --- | --- | --- |
| CREATE course published trong category 42 | Entry mới | **Thêm thành viên** | Có thể dịch nhiều trang | **+1** | Tùy phép tổng hợp |
| DELETE course trong category 42 | Xóa object | **Bớt thành viên** | Có thể dịch nhiều trang | **−1** | Tùy phép tổng hợp |
| MOVE category 41 → 42 | Update object | **Bớt ở 41, thêm ở 42** | Cả hai nhóm | −1 ở 41, +1 ở 42 | Cả hai nhóm |
| DRAFT → PUBLISHED | Update object | Thêm vào public queries | Dịch trang | +1 ở group phù hợp | Có thể đổi |
| PUBLISHED → DRAFT | Update object | Bớt khỏi public queries | Dịch trang | −1 | Có thể đổi |
| Đổi popularity_score | Update object | Membership không đổi | **Có thể đổi order/page** | Không đổi nếu chỉ COUNT(*) | Có thể đổi nếu aggregate phụ thuộc score |
| Đổi title | Update object | Nếu search theo title: **có thể đổi membership** | Có thể đổi nếu sort title | Thường không nếu lọc không đổi | Tùy aggregate |
| Đổi description | Update object | Search full-text có thể đổi membership | Search rank có thể đổi | Có thể đổi | Tùy |
| Thêm tag | Update object | Các truy vấn filter tag cũ/mới | Có thể đổi | Có thể đổi | Có thể đổi |
| Đổi quyền enrollment | Có thể không đổi public object | **Danh sách riêng user** | Các trang riêng user | Số enrolled courses | Progress/permission aggregates |
| UPDATE unrelated audit field | Tùy projection | Có thể không đổi | Có thể không đổi | Không đổi | Không đổi |

**Không nên mặc định mọi UPDATE đều clear toàn bộ query cache**. Làm vậy dễ gây source load storm. Nhưng cũng không được suy “UPDATE một row chỉ xóa object key”; phải dựa vào **các trường mà query thực sự phụ thuộc**.

### 4.1. Định nghĩa “thay đổi thành viên” rộng hơn INSERT/DELETE

Ở tầng database, row có thể vẫn tồn tại và không thay primary key, nhưng từ `status=DRAFT` sang `status=PUBLISHED` đã tạo ra một **thành viên mới của tập public**. Cập nhật tag/category/active flag, start/end time, soft delete, membership ACL đều tương tự.

### 4.2. Thời gian tự làm membership thay đổi

Nếu query có điều kiện `publish_at <= NOW()` hoặc `expires_at > NOW()`, membership có thể đổi **không cần một UPDATE DB tại thời điểm đó**. Khi đó invalidation dựa riêng trên DB change events không đủ: cần TTL gắn boundary thời gian, scheduled transition events, time bucket key hoặc cơ chế query lại. Dùng đồng hồ/UTC và clock skew chính xác với contract.

## 5. Ví dụ xuyên suốt: chuyển khóa học từ category 41 sang 42

Trước mutation:

~~~text
Course 735:
  tenantId       = 17
  categoryId     = 41
  status         = PUBLISHED
  popularity     = 920

Cache:
  category-page:t17:c41:popular:p0:s20 -> có course 735
  category-count:t17:c41              -> 83
  category-page:t17:c42:popular:p0:s20 -> chưa có 735
  category-count:t17:c42              -> 120
~~~

Sau transaction:

~~~text
Course 735:
  categoryId     = 42
  status         = PUBLISHED
  popularity     = 920
~~~

Các nhóm cần xem xét:

~~~mermaid
flowchart LR
    W["UPDATE course 735: c41 -> c42"] --> Object["Evict object 735"]
    W --> Old["Invalidate query group c41"]
    W --> New["Invalidate query group c42"]
    Old --> OldPage["List / sorted pages / count c41"]
    New --> NewPage["List / sorted pages / count c42"]
    W -.-> Search["Search / tag / permission scopes nếu phụ thuộc"]
~~~

Nếu chỉ xóa `course:735`, object lookup sau đó có thể đúng nhưng `category-page:c41` vẫn chứa 735, `category-page:c42` vẫn thiếu 735 và hai count đều sai. Nếu chỉ invalidate **category 42**, category 41 vẫn sai. Cần **before và after** để biết cả hai phía.

### 5.1. Không chỉ page đang chứa row

Giả sử category 42 có 120 kết quả, page size 20, sort popular. Khi course 735 được thêm vào vị trí 3:

~~~text
Trước:
  page0 = [A, B, C, D, ..., T]
  page1 = [U, V, ..., AN]

Sau:
  page0 = [A, B, 735, C, ..., S]
  page1 = [T, U, V, ..., AM]
~~~

Row ở ranh giới trang bị đẩy sang trang sau. Xóa page 0 **không đủ** nếu page 1 vẫn cached. Với offset pagination, chèn/xóa ở đầu có thể ảnh hưởng **mọi page phía sau**. Cách đơn giản và đúng hơn thường là **invalidate cả query family/generation của category**, không chỉ tìm “page có course 735”.

### 5.2. Count và trang cuối

Thêm một phần tử có thể làm `COUNT(*)` đổi, tăng số trang cuối hoặc thay cờ `hasNext`. Một cache page cuối trả `hasNext=false` cũng là thông tin phụ thuộc membership; không chỉ mỗi array items cần invalidation.

## 6. Key identity của một kết quả truy vấn

Cache key phải đại diện **đúng tất cả tham số ảnh hưởng kết quả**:

~~~text
course-page:v4:
  tenant=17:
  category=42:
  status=published:
  locale=vi:
  sort=popularity-desc,id-desc:
  page=0:
  size=20:
  audience=public
~~~

Biểu diễn trên chia dòng để dễ đọc; Redis key thực tế là chuỗi/binary được canonicalize. Có thể hash phần normalized filter/sort nhưng vẫn cần namespace/tenant/schema rõ.

### 6.1. Các input cần chuẩn hóa

- `tenantId`, region, audience và permission scope.
- Filter: status, category, tag IDs (thứ tự của một tập ID có ý nghĩa hay không?), range, search term.
- Sort: field, direction, tie-breaker, null ordering, collation.
- Page: page index/size hoặc cursor, snapshot token nếu có.
- Locale, timezone, currency, projection và schema version.
- Những cờ ảnh hưởng quyền hiển thị, ví dụ `includeDrafts` chỉ cho admin.

### 6.2. Ví dụ hai filter tương đương

~~~text
?tags=3,7&status=PUBLISHED
?status=PUBLISHED&tags=7,3
~~~

Nếu tags là **tập không có thứ tự**, hai request nên canonicalize về cùng query identity. Nếu là chuỗi truy vấn full-text có thứ tự hoặc operator khác nhau, không được sắp xếp token tùy ý. Normalization là **hợp đồng truy vấn**, không chỉ thao tác string.

### 6.3. Không dùng raw SQL làm cache key mặc định

Raw SQL có thể khác whitespace, thứ tự bind params hoặc formatting dù semantics giống nhau, và có thể chứa dữ liệu nhạy cảm. Một SQL hash không tự bảo đảm đã chứa tenant/role/locale. Tốt hơn là sử dụng **typed query DTO + canonical key factory**, có versioning khi contract đổi.

### 6.4. Key và invalidation group phải thống nhất

Nếu read key chứa `tenant=17:category=42` nhưng invalidation event chỉ có `category=42`, xóa theo group thiếu tenant có thể làm xóa chéo tenant hoặc không xác định được phạm vi. Mọi group/dependency token phải có **tenant và query family** đầy đủ.

## 7. Các chiến lược invalidation phổ biến

| Chiến lược | Ý tưởng | Ưu điểm | Nhược điểm |
| --- | --- | --- | --- |
| Exact-key eviction | Xóa các query keys đã biết | Ít xóa dư | Writer thường không biết hết page/filter/query đang cache |
| Reverse dependency index | Row/group → keys phụ thuộc | Nhắm đích | Index phải cập nhật, có race, không nhìn thấy query trước đây chưa có row |
| Group-wide eviction | Xóa mọi query trong group | Dễ đúng hơn | Có thể phải SCAN/xóa nhiều key, cold misses |
| Group generation | Bump version group; key mới mang generation | Không cần purge nóng | Key cũ chiếm RAM tới TTL; generation distribution/consistency |
| TTL-only | Cho entry hết hạn tự nhiên | Đơn giản | Không bảo đảm freshness ngay, stale tối đa bằng TTL |
| Event-driven targeted invalidation | Mutation event tính affected groups | Rõ nghiệp vụ, async scalable | Event trễ/lặp/mất nếu không bền |
| Write-through materialized view | Cập nhật derived data cùng write protocol | Read nhanh | Phức tạp atomicity, sort/page/index |

Không có một chiến lược duy nhất tối ưu. Thông thường:

1. **Exact-key** cho object cache hoặc query có dependency rất hẹp.
2. **Generation per group** cho danh sách/page/count có nhiều tham số lọc/sort.
3. **TTL dự phòng** để giới hạn tuổi và rác namespace cũ.
4. **Outbox/event** để invalidation đáng tin cậy giữa các instances.

## 8. Exact-key eviction: hiệu quả nhưng cần biết key

Ví dụ:

~~~text
Evict course-public:v4:t17:id735
Evict course-count:v3:t17:category41
Evict course-count:v3:t17:category42
~~~

Nếu query chỉ có một key count per category và writer biết cũ/mới, đây là cách đơn giản. Nhưng với:

~~~text
category-page:t17:c42:sort=popular:p0:s20
category-page:t17:c42:sort=newest:p0:s20
category-page:t17:c42:sort=popular:p1:s20
category-page:t17:c42:status=published:tag=7:p0
...
~~~

writer không dễ biết **những tổ hợp filter/page nào đang có cache**. Có thể giữ index riêng của active query keys, nhưng phải chấp nhận chi phí lưu index, cập nhật/expiry và race trong lúc registration/invalidation.

### 8.1. Evict không phải query re-evaluation

`DEL key` hoặc `Cache.evict(key)` chỉ loại bỏ bản sao. Nó không tự tính lại query và không bảo đảm request sau đọc một snapshot đủ mới. Cần source consistency policy, nhất là nếu database có read replica trễ.

### 8.2. Evict quá rộng cũng có giá

Nếu mỗi lần một course đổi title đều clear toàn bộ query cache của mọi category/tenant, Redis hit ratio giảm và PostgreSQL nhận nhiều SELECT. **Đúng nhưng quá rộng** có thể vi phạm latency/cost SLO; đo số keys/group bị ảnh hưởng để tối ưu.

## 9. Vì sao reverse index row → cached query keys không luôn đủ?

Một cách thiết kế:

~~~text
query result Q1 = [course 1, course 2, course 3]
index:course:1 = {Q1}
index:course:2 = {Q1}
index:course:3 = {Q1}
~~~

Khi course 2 đổi, tra `index:course:2` sẽ thấy Q1 để invalidate. Nhưng khi **course 4 chưa thuộc Q1** được cập nhật để thỏa bộ lọc của Q1, index `course:4` **không có Q1**, trong khi Q1 phải thay đổi vì course 4 **sẽ trở thành thành viên**.

### 9.1. Bẫy “new member invisible to reverse index”

~~~text
Q: status=PUBLISHED AND category=42
Q được cache: [A, B, C]
Course X hiện status=DRAFT, category=42 nên không trong Q.
Index row X -> Q: không tồn tại.
X đổi DRAFT -> PUBLISHED.
Q trở nên sai nhưng row-to-result index không tìm thấy Q.
~~~

**Hệ quả:** tracking chỉ những row xuất hiện trong kết quả không phát hiện một row **mới trở thành thành viên**. Cần dependency theo **predicate/filter group**, query registry hoặc generation phù hợp.

### 9.2. Hai hướng bổ sung

1. **Predicate registration:** query đang cache đăng ký vào những nhóm/đặc trưng mà mutation có thể tác động (category, status, tag, tenant). Cần thiết kế âm/dương membership và invalidation chính xác.
2. **Generation theo scope:** mọi query thuộc category 42 chứa generation của category 42. Khi row từ DRAFT sang PUBLISHED, bump generation; cả query có và chưa từng chứa row đều dùng key mới.

### 9.3. Reverse index cũng có TTL/race

Nếu query value hết TTL nhưng index entry không hết, index có rác. Nếu index hết trước query, invalidation bỏ sót. Nếu loader đăng ký dependency **sau** khi writer invalidate, loader có thể put stale. Registration, put và version check cần giao thức phù hợp; đừng coi một Redis Set là dependency graph tuyệt đối nhất quán chỉ vì nó nằm trong Redis.

### 9.4. Không xây một index không giới hạn

Một row xuất hiện trong 100.000 biến thể tìm kiếm/page có thể tạo index lớn hơn chính cache. Hãy giới hạn cardinality, TTL, query family và cân nhắc group generation khi số biến thể không thể quản lý.

## 10. Group generation: làm mất hiệu lực mà không cần xóa ngay

Với danh sách category 42, duy trì một **generation token** cho scope:

~~~text
group-generation:course-public:t17:category42 -> 19
~~~

Query key gồm generation:

~~~text
course-page:v4:t17:c42:g19:popular:p0:s20
course-count:v4:t17:c42:g19
~~~

Khi membership của category 42 đổi, tăng generation lên 20. Reader mới đọc generation hiện hành rồi chỉ dùng key `g20`; những key `g19` trở thành **mồ côi, không còn được chọn** và hết hạn theo TTL.

~~~mermaid
sequenceDiagram
    participant W as Writer / event consumer
    participant G as Generation store
    participant R as Query reader
    participant Cache as Redis/Caffeine result cache
    W->>G: bump category 42 generation: 19 -> 20
    R->>G: get current generation
    G-->>R: 20
    R->>Cache: GET query:t17:c42:g20:...
    Cache-->>R: MISS
    R->>R: Execute query from appropriate source
    R->>Cache: PUT new result under g20, TTL bounded
~~~

### 10.1. Vì sao generation phù hợp với page/filter?

Không cần biết đang cache page nào, sort nào hay filter con nào **miễn là mọi query phụ thuộc group đó đều chứa generation tương ứng**. Khi group đổi, tất cả entry cũ tự mất hiệu lực về mặt lookup.

### 10.2. Generation phải thật sự được dùng ở mọi đường đọc

Nếu một JVM có Caffeine L1 cache `generation=19` trong 60 giây, sau writer bump g20 tại Redis, JVM đó vẫn có thể đọc key g19. Vì vậy generation lookup/fan-out phải đáp ứng freshness contract: không đơn giản cache generation lâu hơn giới hạn stale cho phép.

### 10.3. Generation token không được “quay vòng” ngoài ý muốn

Nếu Redis mất key generation rồi hệ khởi tạo lại thành `1`, các result keys `g1` cũ còn TTL có thể được tái sử dụng. Cần:

- Epoch/version monotonic đủ bền hoặc token thế hệ mới không trùng bản cũ.
- Quy trình restore/failover/reseed không tái sử dụng generation cũ.
- Namespace/schema version độc lập khi deployment thay query contract.
- Bảo đảm visibility của generation theo consistency requirement.

Một Redis `INCR` tiện cho atomic bump trong một node, nhưng **không tự biến Redis thành transaction log bền vững của DB mutation** hoặc giải quyết event đến chậm. Nếu yêu cầu strong correctness, generation có thể cần neo vào DB version/transaction sequence có thẩm quyền.

### 10.4. Key cũ có dung lượng

Versioned keys không xóa `g19` ngay, nên cần **TTL hữu hạn**, memory budget, admission/eviction policy và quan sát namespace churn. Nếu tần suất bump quá cao trên hot category, generation liên tục đổi có thể biến cache thành **perpetual miss**; cần cân nhắc group granularity hoặc tăng tính chọn lọc.

## 11. Chọn granularity của generation

### 11.1. Quá thô: một generation cho toàn tenant

~~~text
generation:all-courses:tenant17
~~~

Mỗi thay đổi course bất kỳ đều làm **mọi query course tenant 17** miss, kể cả category không liên quan. Đúng về mặt loại bỏ stale nhưng có thể phá hit rate/cost nếu write QPS lớn.

### 11.2. Quá hẹp: chỉ version của một course

~~~text
generation:course:735
~~~

Query mới thêm course 735 có thể **chưa biết ID 735**, nên không thể đưa generation của 735 vào key Q. Một query result [1,2,3] sẽ bỏ sót mutation đưa row 735 vào nhóm. Do đó version per-object không đủ đại diện **membership toàn tập**.

### 11.3. Vừa phải: theo tenant + category + query family

~~~text
generation:course-public:t17:category42
generation:course-search:t17:tag7
generation:my-courses:t17:userScopeXX
~~~

Nhưng nếu search query kết hợp `category=42 AND tag=7`, cần xác định generation nào đại diện thay đổi ở **cả hai chiều**. Có thể include cả category và tag generation, hoặc dùng nhóm rộng hơn có tính bao phủ chắc chắn. Hãy kiểm tra dependency graph **trên cả trước và sau mutation**.

### 11.4. Query có nhiều group

Một query `category IN (41,42)` có thể phụ thuộc cả hai generation:

~~~text
Q key = hash(normalizedFilter, sort, page,
             gen(category41), gen(category42))
~~~

Nếu số group quá lớn, việc đọc hàng trăm generation để làm một GET mất lợi ích cache. Khi đó chọn **generation rộng hơn** theo tenant/query family, hoặc sử dụng query registry/materialized view với chi phí phù hợp. Không cố tối ưu invalidation granularity mà bỏ qua Redis round trips.

## 12. Before và after: xác định nhóm cũ/mới

Một sự kiện “CourseUpdated(id=735)” thiếu thông tin để biết danh mục cũ. Writer phải có **before state và after state** hoặc một transaction event đủ trường dependency.

~~~json
{
  "eventId": "evt-7291",
  "tenantId": 17,
  "courseId": 735,
  "old": {
    "categoryId": 41,
    "status": "PUBLISHED",
    "tags": [3, 7],
    "popularity": 920
  },
  "new": {
    "categoryId": 42,
    "status": "PUBLISHED",
    "tags": [3, 7],
    "popularity": 920
  },
  "sourceVersion": 43
}
~~~

Event này giúp invalidation đối với category 41 **và** 42. Payload trên là ví dụ; ở hệ thật cần tránh lộ dữ liệu nhạy cảm, giữ schema version, đảm bảo sequence/dedup và chỉ gửi trường liên quan dependency.

### 12.1. CREATE và DELETE

~~~text
CREATE:
    before = absent
    after  = new row
    invalidate groups khớp after

DELETE:
    before = old row
    after  = absent
    invalidate groups khớp before

UPDATE:
    before = old row
    after  = new row
    invalidate union of affected old/new groups
~~~

### 12.2. Soft delete và hidden status

`deleted_at` đổi từ null thành timestamp có thể tương đương DELETE **đối với query chỉ trả active rows**, dù DB row vẫn còn. Nếu permission chuyển từ public sang private, các query public phải mất row; cần đánh giá mức nhạy cảm trước khi cho TTL chờ.

### 12.3. Event không nên tính chỉ từ request payload

Request `PATCH categoryId=42` không cho biết category cũ là 41 nếu caller không truyền. Phải lấy trạng thái old từ transaction/source có thẩm quyền hoặc sử dụng DB change data capture đủ semantics. Nếu trước/sau không nhất quán vì concurrent writes, event có thể bump nhầm groups.

### 12.4. Tránh TOCTOU khi lấy old state

~~~text
T0 Writer A SELECT category=41, không lock/version.
T1 Writer B UPDATE category=43 rồi commit.
T2 Writer A UPDATE category=42 rồi commit.
~~~

Nếu event của A chỉ dựa trên snapshot 41 trước khi B thay 43, có thể bỏ sót invalidation của category 43. Để cung cấp before/after đúng thứ tự, cần transaction isolation/row locking hoặc optimistic version/CAS và phát event từ trạng thái thực của mutation đã commit.

## 13. Thuật toán tính affected groups

Trước khi triển khai, liệt kê **query families được hỗ trợ**, tránh cố diễn giải mọi SQL động một cách không kiểm soát.

~~~text
affectedScopes(change):
    scopes = set()

    for snapshot in [change.before, change.after]:
        if snapshot exists:
            scopes.add(("course-object", snapshot.tenantId, snapshot.id))

            if snapshot.status == PUBLISHED:
                scopes.add(("public-category", snapshot.tenantId, snapshot.categoryId))
                for tag in snapshot.tags:
                    scopes.add(("public-tag", snapshot.tenantId, tag))

            if snapshot.ownerId exists:
                scopes.add(("owner-courses", snapshot.tenantId, snapshot.ownerId))

    if sortFieldsChanged(change):
        scopes.addAll(sortDependentScopes(change.before, change.after))

    if projectionFieldsChanged(change):
        scopes.addAll(projectionDependentScopes(change.before, change.after))

    if permissionFieldsChanged(change):
        scopes.addAll(permissionDependentScopes(change.before, change.after))

    return deduplicate(scopes)
~~~

Pseudocode minh họa **tính union bảo thủ**. Production cần:

1. Phân biệt query family theo status, filter, search index, thời gian và audience.
2. Bao phủ query có filter phối hợp (category + tag + price).
3. Không để group scope thiếu tenant/region.
4. Đo số scope event sinh ra, giới hạn fan-out.
5. Có fallback group rộng hơn nếu dependency không đủ cụ thể.

### 13.1. False positive và false negative

- **False positive invalidation:** xóa một query thật ra không đổi → giảm hit, tăng DB QPS.
- **False negative invalidation:** giữ một query đã sai → stale/vi phạm correctness.

Với dữ liệu công khai eventual, có thể chấp nhận false positive nhỏ để tránh false negative. Với permissions/financial/availability-sensitive data, false negative có thể là lỗi bảo mật/nghiệp vụ. Thiết kế cần ưu tiên **không bỏ sót nhóm bị ảnh hưởng**, rồi tối ưu sau bằng đo lường.

## 14. Sort, pagination và aggregate: vì sao xóa một page thường sai?

### 14.1. Offset pagination

~~~sql
SELECT id
FROM courses
WHERE category_id = 42 AND status = 'PUBLISHED'
ORDER BY popularity DESC, id DESC
LIMIT 20 OFFSET 40;
~~~

Đây là page 2 (zero-based) với offset 40. Nếu thêm một row vào vị trí 5, các row từ vị trí 5 trở đi thay thứ tự chỉ số; page 2 có thể đổi dù row mới không trực tiếp nằm trong page 2. Invalidation bằng “tìm row trong page bị thay đổi” sẽ bỏ sót.

### 14.2. Keyset/cursor pagination

Keyset pagination:

~~~sql
SELECT id, popularity
FROM courses
WHERE category_id = 42
  AND status = 'PUBLISHED'
  AND (popularity, id) < (:cursorPopularity, :cursorId)
ORDER BY popularity DESC, id DESC
LIMIT 20;
~~~

thường ổn định hơn offset trước chèn ở đầu, nhưng **không miễn invalidation**: row có thể chuyển qua ranh giới cursor, sort score đổi và membership thay đổi trong vùng kết quả. Query key cần chứa cursor/order và correctness policy. Nếu yêu cầu snapshot xuyên các trang, cần snapshot token/MVCC hoặc API contract tương ứng, không chỉ TTL.

### 14.3. Deterministic ordering

Nếu `ORDER BY popularity DESC` có nhiều row bằng popularity mà không có tie-breaker, việc query lại có thể trả thứ tự khác nhau giữa các page. Thêm `id DESC` làm tie-breaker giúp ổn định, nhưng **không ngăn thay đổi membership** và không thay invalidation.

### 14.4. Count, hasNext và facets

Kết quả JSON:

~~~json
{
  "items": ["courseA", "courseB"],
  "total": 83,
  "hasNext": true,
  "facetCounts": {"tag7": 31, "tag8": 12}
}
~~~

Mọi trường có thể phụ thuộc membership. Nếu xóa chỉ cache `items` nhưng giữ cache `total/facetCounts`, response có thể tự mâu thuẫn. Đặt dependency/invalidation cho **toàn envelope** hoặc quản lý các component có version/snapshot thống nhất.

### 14.5. Aggregate không phải lúc nào đổi theo count

Đổi `rating` của course trong nhóm không đổi COUNT(*), nhưng có thể đổi AVG(rating), SUM(rating) hoặc sort by rating. Invalidation phải dựa trên **trường đầu vào của aggregate**, không chỉ sự kiện added/removed.

## 15. Transaction boundary: invalidation sau DB commit

Một sequence sai:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant Redis as Query cache
    participant R as Reader
    W->>Redis: DEL query category 42 trước commit
    R->>Redis: MISS
    R->>DB: SELECT (thấy trạng thái cũ)
    DB-->>R: Old members
    R->>Redis: Cache old result
    W->>DB: COMMIT trạng thái mới
    Note over Redis: Query cache giữ old result tới TTL
~~~

**Evict trước commit** cho phép reader cache lại kết quả cũ, sau đó writer commit khiến value vừa cache trở nên sai. Còn nếu evict sau commit nhưng loader khác đã đọc snapshot cũ, vẫn có **stale fill**.

### 15.1. Transactional outbox

~~~text
BEGIN DB TRANSACTION
  SELECT old row/version theo isolation/locking phù hợp
  UPDATE courses ... -> new row/version
  INSERT outbox CourseChanged(eventId, before, after, sourceVersion)
COMMIT

Outbox publisher đọc event đã COMMIT
  -> publish tới invalidation consumers
  -> bump affected group generations / evict exact keys
  -> invalidate Caffeine L1 của các instance
  -> log ack, retry, dedup, reconciliation nếu lỗi
~~~

Ý định phát event được ghi **trong cùng DB transaction** với update, nên khi writer crash sau commit, publisher vẫn có thể gửi tiếp. Nhưng event có thể đến **trễ**, lặp hoặc ngược thứ tự. Outbox **không tự loại bỏ khoảng thời gian stale** giữa commit và invalidation; cần đo lag và đáp ứng freshness contract.

### 15.2. @TransactionalEventListener AFTER_COMMIT

Spring có `@TransactionalEventListener(phase = AFTER_COMMIT)` để xử lý callback sau commit trong những cấu hình phù hợp. Nó tiện cho invalidation local hoặc best-effort, nhưng callback trong JVM **không bền vững như transactional outbox** khi process crash sau commit trước publish. Với yêu cầu durability/đa instance, dùng outbox/CDC hoặc cơ chế có retry và idempotency.

### 15.3. @CacheEvict sau method khác sau commit

`@CacheEvict(beforeInvocation=false)` thường evict sau method return theo interceptor. Nếu method được bao bởi `@Transactional`, thứ tự Spring interceptors có thể khiến eviction xảy ra **trước khi transaction commit**. Không suy “after method” bằng “after commit”; cần integration test và thiết kế transaction boundary rõ.

## 16. Event delivery: idempotence, ordering và gap

Giả sử category 42 trải qua nhiều mutation:

~~~text
Event E101: thêm course A
Event E102: xóa course B
Event E103: đổi popularity course C
~~~

Nếu sử dụng **generation bump** và sự kiện được xử lý lặp, một bump thừa chỉ khiến cache miss dư trong nhiều trường hợp, nhưng có thể làm QPS tăng; với hệ quản lý version, event lặp cần được dedup.

### 16.1. Chống trùng event

~~~text
eventId = stable UUID/transaction id
consumer:
    if alreadyProcessed(eventId):
        ack
    else:
        applyInvalidation(event)
        persistDedupOrAdvanceWatermark(eventId)
        ack
~~~

Hai bước “kiểm tra đã xử lý” và “bump generation” nếu chạy trên hai hệ không có atomicity vẫn có **crash window**. Cần thiết kế giao thức idempotent thực tế (ví dụ event carries monotonic target version, Redis script atomically max-update + dedup theo scope) hoặc chấp nhận duplicate bumps được kiểm soát, kết hợp TTL và metrics.

### 16.2. Bump theo sourceVersion thay vì đếm không giới hạn

Một cách là dùng **revision monotonic theo group** từ DB hoặc event stream có thẩm quyền:

~~~text
group version hiện tại = 105
event.version=104 đến trễ -> không giảm version
event.version=106        -> advance lên 106
~~~

Không dùng `SET version=104` sau khi đã xử lý 105; nếu reader bắt đầu đọc key g104 cũ, có thể xuất hiện stale resurrection. Khi event có sequence chỉ đảm bảo **per-row** chứ không đảm bảo **per-group**, không thể so các version row khác nhau như total order của category: cần group revision/epoch hoặc event ordering protocol được thiết kế.

### 16.3. Redis INCR và durable truth

~~~redis
INCR query-gen:course-public:t17:category42
~~~

`INCR` là atomic tại Redis cho key đó; có thể dùng khi consistency policy cho phép. Nhưng nếu DB commit thành công và Redis/consumer lỗi, generation chưa đổi; nếu Redis mất state hoặc failover, cần restore/replay/reseed theo chính sách. Không coi một `INCR` là cùng transaction với PostgreSQL.

### 16.4. Outbox backlog và repair

Khi queue backlog kéo dài, query cache có thể vẫn phục vụ result cũ. Cần:

- Lag metric/alert theo sourceVersion/commit timestamp.
- TTL dự phòng tương thích freshness SLO.
- Tạm bypass cache cho scope quá dirty khi có cơ chế nhận biết đáng tin.
- Replay event idempotent và đối soát theo DB revision.
- Không “ack thành công” chỉ vì enqueue một tác vụ mà chưa xác định có thể phục hồi.

## 17. Stale fill: loader cũ xuất hiện sau invalidation

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as DB / replica
    participant W as Writer W
    participant G as Generation store
    participant Cache as Result cache
    A->>G: GET generation 19
    G-->>A: 19
    A->>DB: SELECT old query result (snapshot trước commit)
    W->>DB: COMMIT membership mới
    W->>G: bump generation 20
    DB-->>A: Old result
    A->>Cache: SET result dưới key g19
    Note over Cache: Nếu reader chỉ dùng g20, g19 không được tái sử dụng
~~~

Ở kiến trúc versioned key, nếu **mọi reader lấy generation mới** trước tra result và không chấp nhận generation cũ, loader A ghi dưới g19 sẽ tạo một entry mồ côi, **không tự làm ô nhiễm g20**. Đây là một ưu điểm của generation, nhưng có các caveat.

### 17.1. Không publish vào generation đang mới nếu result lấy từ snapshot cũ

Một lỗi:

~~~text
Loader A bắt đầu g19, đọc old result.
Writer bump g20.
Loader A tra lại generation g20 rồi PUT old result với key g20.
=> Stale fill vào generation mới.
~~~

Reader/loader phải **gắn kết quả với generation đã dùng để quyết định load**, và kiểm tra snapshot/source revision đủ mới trước khi put. Không được đơn giản dùng “generation mới nhất lúc put” cho một result đã tính trước.

### 17.2. Double-check generation

Pseudocode:

~~~text
gBefore = readCurrentGeneration(scope)
result, sourceSnapshotVersion = executeQuery()
gAfter = readCurrentGeneration(scope)

if gBefore != gAfter:
    doNotPublishOldResult()
    retryOrReturnAccordingToConsistencyPolicy()
else:
    publishUnderGeneration(gBefore, result, sourceSnapshotVersion)
~~~

**Đây chưa phải một phép atomic consistency guarantee**: writer có thể bump generation **sau lần đọc gAfter nhưng trước put**; bản ghi vào key gBefore vẫn không phải vấn đề nếu reader bắt buộc dùng generation mới, nhưng những reader giữ gBefore cũ vẫn có thể hit. Ngoài ra, event invalidation có thể đến trễ sau DB commit; gBefore=gAfter **không chứng minh** source result đã bắt kịp commit.

### 17.3. Cần source watermark khi business đòi strong read

Nếu request có `requiredMinVersion=43` hoặc quyền vừa bị thu hồi, phải kiểm tra sourceVersion/commit watermark tại đường source có thẩm quyền; Redis generation eventual không thay thế security/read-your-writes. Có thể bypass cache hoặc chỉ chấp nhận envelope có revision đủ mới theo hợp đồng.

### 17.4. Ranh giới L1 Caffeine

Nếu JVM A cache `generation=19` lâu 60 giây, JVM B bump g20, A vẫn có thể lookup g19. Fan-out, TTL generation ngắn, version check tại source/authoritative store hoặc policy mạnh hơn phải được thiết kế theo freshness SLO. Redis `DEL`/`INCR` không tự xóa mọi Caffeine L1.

## 18. TTL, độ mới và ngân sách bộ nhớ

TTL là **cơ chế dự phòng**:

~~~text
source commit change
  -> after-commit invalidation/group bump dự kiến sớm
  -> nếu event trễ/mất, TTL giới hạn stale theo policy
  -> old generations tự hết hạn để không chiếm RAM vĩnh viễn
~~~

TTL không giải quyết **đủ nhanh** cho mọi hợp đồng. Với revocation/financial/authorization-sensitive queries, stale dù vài giây cũng có thể không chấp nhận; phải dùng kiểm tra quyền/version đủ mới hoặc tắt caching của response đó.

### 18.1. TTL theo query family

| Query family | TTL giả định minh họa | Lý do |
| --- | --- | --- |
| Public category page | 60 giây | Eventual consistency |
| Public search result | 20 giây | Ranking thay nhanh |
| Course count/facets | 15 giây | Bị tác động nhiều mutation |
| Admin draft list | 5 giây hoặc bypass | Cần thấy update gần ngay |
| Enrollment/permission list | Không cache hoặc rất chặt | Security freshness |
| Old generation result | TTL hữu hạn của value | Cleanup thụ động |

**Không lấy số ví dụ làm SLO mặc định.** Cần đo giá trị dùng chung, source QPS, chi phí query và freshness yêu cầu.

### 18.2. TTL jitter

Nếu 10.000 query keys cùng TTL 60 giây do warm-up một lượt, chúng có thể cùng expire rồi tạo nhiều truy vấn DB. Jitter nhỏ giúp phân tán expiry, nhưng không sửa invalidation dependency sai. Không cho jitter kéo TTL vượt **hard freshness deadline**.

### 18.3. Version churn gây cache miss

Nếu mỗi giây category 42 có 50 updates và mỗi update bump generation, những query keys của category có thể bị bỏ dùng trước khi kịp có hit. Phải đo `generation_bumps/s`, writes/s, hit rate và source load. Có thể chọn policy coarse TTL, batch/coalesce invalidation trong **một cửa sổ stale được phép**, hoặc materialized read model thay vì trả DB liên tục.

### 18.4. Hard deadline xuyên L2/L1

Một Redis result nạp ở T0, hard expires T0+60s. Caffeine L1 nạp từ Redis ở T0+55s không được tự cấp 30s rồi serve đến T0+85s. Dùng `loadedAt`/`hardExpiresAt` hoặc remaining TTL cap và validate trên hit khi cần.

## 19. Spring Cache: gì làm được và gì không?

Ví dụ query facade đơn giản:

~~~java
@Service
public class CourseQueryFacade {
    private final CourseQuerySource source;

    @Cacheable(
        cacheNames = "coursePagesV4",
        key = "@queryKeyFactory.canonicalPageKey(#request)",
        unless = "#result == null"
    )
    public CoursePage findPublic(CoursePageRequest request) {
        return source.loadPage(request);
    }
}
~~~

`@Cacheable` phù hợp khi:

- Cache key canonical đã bao phủ mọi input ảnh hưởng response.
- Freshness contract đơn giản, provider TTL đáp ứng yêu cầu.
- Invalidation exact key hoặc group mechanism đã được triển khai ngoài annotation.
- Method được gọi qua Spring proxy và result thật sự được phép cache.

### 19.1. @CacheEvict exact key không tự tìm mọi query key

~~~java
@CacheEvict(
    cacheNames = "coursePagesV4",
    key = "@queryKeyFactory.canonicalPageKey(#request)"
)
public void evictOnePage(CoursePageRequest request) { }
~~~

Annotation này chỉ evict **một key** từ một request biết trước. Khi course chuyển group, writer thường không biết đầy đủ mọi filter/sort/page đang cached; dùng exact-key evict mà không có registry hay group generation sẽ bỏ sót.

### 19.2. @CacheEvict(allEntries=true) có thể quá rộng

~~~java
@CacheEvict(cacheNames = "coursePagesV4", allEntries = true)
public void clearAllCoursePages() { }
~~~

Trong Redis, clear all của một cache name có thể quét/xóa nhiều key theo CacheManager/RedisCacheWriter config; một provider có thể sử dụng `KEYS` hoặc `SCAN` tùy chiến lược và phiên bản. Dù dùng SCAN, mass purge vẫn có thể làm Redis/DB quá tải. Không gọi allEntries=true cho mỗi UPDATE một course.

### 19.3. condition/unless không thay membership invalidation

`condition` quyết định lookup trước method; `unless` phủ quyết put sau result. Một cache hit **không gọi method**, nên không kiểm tra result mới bằng unless. Chúng không tự biết membership của danh sách đã đổi sau DB transaction.

### 19.4. Spring proxy/self-invocation

~~~java
public CoursePage fromSameBean(CoursePageRequest request) {
    return this.findPublic(request); // Spring proxy mode: thường bypass @Cacheable
}
~~~

Nếu gọi self-invocation, annotation có thể không chạy; test cache hit/miss phải gọi qua Spring bean/proxy. Khi dùng custom query cache service, kiểm soát flow tường minh có thể dễ hơn.

### 19.5. CompositeCacheManager không tự tạo L1/L2

`CompositeCacheManager` chọn một `Cache` theo tên giữa các manager; nó **không tự động** thực hiện Caffeine L1 miss → Redis L2 hit → fill L1. Muốn pipeline hai tầng, dùng decorator/adapter hoặc cache implementation chuyên dụng và xác minh TTL/eviction/invalidation ở cả hai tầng.

## 20. Một thiết kế query cache service tường minh

Khi cần generation và sourceVersion, một service tường minh dễ hiểu hơn việc nhét logic vào SpEL.

~~~java
public record CoursePageRequest(
    long tenantId,
    long categoryId,
    String status,
    String sort,
    int page,
    int size,
    String locale
) {}

public record QueryEnvelope(
    CoursePage page,
    long groupGeneration,
    long sourceRevision,
    Instant loadedAt,
    Instant hardExpiresAt
) {}

public interface QueryGenerationPort {
    long current(long tenantId, long categoryId);
}

public interface CoursePageCachePort {
    Optional<QueryEnvelope> get(String canonicalKey);
    void put(String canonicalKey, QueryEnvelope entry, Duration ttl);
}

public interface CoursePageSourcePort {
    QuerySnapshot<CoursePage> load(CoursePageRequest request);
}
~~~

`QuerySnapshot<CoursePage>` là DTO minh họa chứa page và source revision/snapshot metadata; cần định nghĩa cho dự án thực. Không suy revision là `MAX(course.sourceVersion)`, bởi row mới thêm **không nhất thiết nằm trong result trước đó**; revision phải phản ánh thay đổi của **tập phụ thuộc/query scope**, không chỉ rows trả về.

### 20.1. Pseudocode read path

~~~text
getPage(request, caller):
    authenticateAndAuthorize(caller, request.tenantId)
    normalized = canonicalize(request)
    scope = groupScope(normalized)

    if requiresStrongFreshness(caller, normalized):
        return queryAuthoritativeSource(normalized)

    generation = generationStore.current(scope)
    key = queryKey(normalized, generation)

    entry = resultCache.get(key)
    if entry != null
       and entry.groupGeneration == generation
       and notHardExpired(entry)
       and meetsRequiredSourceRevision(entry, caller):
        return entry.page

    # Có single-flight/bulkhead để hạn chế trùng load.
    snapshot = source.load(normalized)
    nowGeneration = generationStore.current(scope)

    if nowGeneration != generation:
        doNotPublish(snapshot, oldGeneration=generation)
        return retryOrFailAccordingToFreshnessPolicy()

    if snapshot.revisionIsTooOldFor(normalized, caller):
        return CONSISTENCY_NOT_SATISFIED

    envelope = new QueryEnvelope(
        snapshot.page, generation, snapshot.scopeRevision,
        snapshot.loadedAt, hardDeadline(snapshot))

    cache.put(key, envelope, remainingAllowedTtl(envelope))
    return envelope.page
~~~

**Lưu ý:** double-check generation không thay transactional consistency: invalidation event có thể trễ sau commit, và concurrent writer có thể cập nhật giữa check và put. Dùng generation-key isolation + group revision đủ tin cậy; với strong reads, route bypass/cache validation theo authoritative source. `remainingAllowedTtl` cũng phải giới hạn theo configured TTL và hard deadline.

### 20.2. Không key theo mỗi page index mà quên sort

~~~text
Sai:  course-page:t17:category42:page0
Đúng: course-page:v4:t17:category42:published:popular-desc,id-desc:g20:p0:s20:vi
~~~

Key đúng vẫn chưa đủ: nếu category membership đổi, cả các key g19 phải không được dùng nữa.

### 20.3. Java/Redis implementation là adapter

Application không cần gọi `StringRedisTemplate.opsForValue()` trực tiếp ở mỗi branch. Redis adapter lo `GET`/`SET ... EX`, codec/schema, key prefix, timeout, version/generation check, observability. Caffeine adapter lo maxSize/TTL, local coalescing và fan-out.

## 21. Phân biệt nguồn sự thật, read replica và query snapshot

Một cached page chứa 20 course có thể được nạp từ một transaction database snapshot. Nếu cùng API trả `items` từ một query và `count` từ query khác ở hai thời điểm không đồng bộ, response có thể tự mâu thuẫn.

### 21.1. Đọc nhất quán trong cùng response

Nếu business cần `items` và `total` khớp:

- Chạy hai truy vấn trong cùng read transaction/snapshot phù hợp.
- Hoặc dùng query/window/derived read model được thiết kế nhất quán.
- Hoặc trả rõ eventual consistency và không hứa count/page cùng snapshot.

Cache envelope cần gắn snapshot/source revision thích hợp, không chỉ thời điểm lúc ứng dụng nhận response.

### 21.2. Replica lag kéo dài thành cache stale

~~~text
T0 Writer COMMIT course chuyển c41 -> c42 trên primary.
T1 Invalidation bump g20.
T2 Loader g20 đọc replica vẫn ở snapshot trước T0.
T3 Loader ghi page old-members vào key g20, TTL 60s.
~~~

Đây là **stale fill trong generation mới** dù loader không ghi nhầm g19. Bump generation không làm replica cập nhật tức thời. Giải pháp cần source revision watermark/minimum replay position hoặc primary read khi phải có dữ liệu sau commit; có thể trì hoãn cache fill cho đến khi replica theo kịp. Nếu không đủ, trả lỗi/bypass cache theo consistency contract.

### 21.3. Source version của một row khác revision của một group

`MAX(version)` của 20 rows trả về **không phát hiện** một course mới vừa được publish nhưng chưa nằm trong result do replica lag; revision tốt hơn phải bao phủ **membership changes của group/query family**, không chỉ rows hiện diện. Khi không có group revision, phải xác định độ trễ chấp nhận được bằng TTL/eventual semantics và không tuyên bố bảo đảm strong freshness.

## 22. Caffeine L1, Redis L2 và stampede sau invalidation

~~~mermaid
flowchart LR
    API["Spring Boot instances"] --> L1["Caffeine L1"]
    L1 -->|"Miss"| L2["Redis L2"]
    L2 -->|"Miss"| DB["PostgreSQL"]
    Event["MembershipChanged event"] --> Gen["Bump group generation"]
    Gen --> L1
    Gen --> L2
~~~

Khi bump generation c42, hàng trăm query variants có thể đồng thời miss ở Redis và Caffeine. Nếu một filter/page rất nóng nhận 5.000 req/s, nhiều JVM có thể cùng nạp DB.

### 22.1. Bảo vệ source

- **Single-flight local** bằng Caffeine `Cache.get(key, loader)` hoặc AsyncLoadingCache phù hợp.
- **Bounded concurrency** cho DB/Elasticsearch/read model, timeout và bulkhead.
- **Distributed coordination** cho hot key khi thật sự cần; lease/lock phải có owner token, expiry, fencing và không được gây deadlock/overload.
- **Prewarm** những query hot sau cutover nếu source có capacity và snapshot đủ mới.
- **Jitter** trên TTL, nhưng không kéo dài ngoài business hard age.
- **Stale-while-revalidate** chỉ với dữ liệu public có stale budget; không phục vụ stale permission.

### 22.2. Local lock không đồng nghĩa distributed single-flight

Nếu 8 JVM mỗi JVM có một local loader đang giữ lock cùng key, vẫn có **8 lượt query nguồn** khi Redis miss. Cần đo source QPS thực, không lấy Caffeine hit rate ở một instance để suy tải toàn hệ.

### 22.3. Invalidation fan-out

Redis generation thay không tự làm Caffeine entry kiểu `currentGeneration:t17:c42=19` bị mất. Chọn cơ chế event fan-out, TTL L1 rất ngắn hoặc kiểm tra authoritative generation tại điểm phục vụ theo freshness policy. Với eventual data có thể chấp nhận trễ; với quyền nhạy cảm phải có đường bảo đảm mạnh hơn.

## 23. Monitoring: đúng, mới và đáng tiền

| Metric logic | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| `query_cache_hit_total` | Hit theo family/tier | Không gộp bypass vào hit denominator |
| `query_cache_miss_total` | Miss theo family | Theo dõi cold storm sau bump |
| `query_cache_load_duration_seconds` | p95/p99 source query | Tối ưu latency thực |
| `query_cache_result_bytes` | Dung lượng value | Chống big key/heap pressure |
| `query_cache_invalidation_total` | Số scope/key invalidated | Tìm quá rộng/chưa đủ |
| `query_generation_bump_total` | Tốc độ đổi group revision | Bump quá dày giảm hit |
| `query_generation_old_key_bytes` | RAM bị giữ ở generation cũ | Budget TTL/eviction |
| `query_invalidation_lag_seconds` | DB commit đến khi reader không còn dùng old result | Freshness SLO |
| `query_stale_result_detected_total` | Result sai membership/version trong kiểm tra mẫu | Correctness |
| `query_stale_fill_rejected_total` | Loader cũ bị chặn publish | Race signal |
| `query_dependency_fanout` | Số group mỗi mutation | Over-invalidation |
| `query_dirty_scope_total` | Scope đang chờ invalidation | Backlog |
| `query_cache_source_reads_total` | DB query/s, pool wait | Kiểm tra hiệu quả |
| `api_request_duration_seconds` | p95/p99 endpoint | Trải nghiệm thật |
| `redis_command_latency_seconds` | L2 latency | Phân biệt Redis với DB |
| `caffeine_eviction_total` | L1 cache pressure | Capacity local |
| `outbox_event_lag_seconds` | Độ trễ pipeline | Phát hiện event kẹt |

Tên metric minh họa; Redis/Caffeine/Spring không mặc định phát đủ. Với correctness có thể lấy mẫu query result đối chiếu source theo tenant/route trong môi trường được phép, nhưng **không log full key hoặc PII** vào label. Dùng cache family, tenant class/region có cardinality giới hạn, result size bucket và outcome.

### 23.1. Ví dụ tính tải nguồn

~~~text
10.000 GET/s, hit ratio 95% -> khoảng 500 source reads/s
10.000 GET/s, hit ratio 50% -> khoảng 5.000 source reads/s
~~~

Nếu một đợt invalidation quá rộng làm hit ratio giảm 95% → 50%, source reads có thể tăng khoảng **10 lần** theo mô hình đơn giản mỗi miss đi nguồn. Thực tế có L1/L2, coalescing, negative cache và retries; vẫn phải đo DB QPS và connection pool.

### 23.2. Alert trên freshness và impact

Không chỉ alert khi Redis memory cao. Cần alert:

- Invalidation lag vượt contract.
- Query correctness canary tìm stale membership.
- Outbox backlog/consumer failures.
- Redis L1/L2 misses tăng mạnh sau group bump.
- DB pool wait, timeout, API p99 vượt SLO.
- Generation churn quá dày hoặc old-key bytes vượt budget.

## 24. Quy trình triển khai thực tế

### Pha A — inventory query families

Liệt kê các endpoint:

~~~text
/api/public/courses?category=...
/api/public/courses?tag=...
/api/search/courses?q=...&filters=...
/api/my/courses?status=...
/api/admin/courses?status=draft...
~~~

Ghi lại predicate, sort, pagination, count/facets, permission scope, key schema, source revision và freshness SLO. **Không suy chỉ từ tên endpoint**; đọc query semantics và projection thật.

### Pha B — lập bảng mutation → affected scopes

~~~text
CourseCreated/Deleted:
  category groups, tag groups, search index, count

CourseMovedCategory:
  old category + new category

CoursePublished/Unpublished:
  public category/tag/search groups

PopularityChanged:
  sorted pages có sort popular; average/sum nếu phụ thuộc

EnrollmentChanged:
  my-courses của đúng user/tenant; permission checks
~~~

Kiểm tra các tổ hợp filter không thể kể hết; nếu không bảo đảm exact dependency, dùng generation group đủ rộng.

### Pha C — chọn invalidation protocol

1. Exact-key khi tập key hữu hạn/được biết.
2. Group generation khi có nhiều pages/filter variants.
3. Transactional outbox hoặc CDC đủ bền để phát sự kiện after commit.
4. TTL dự phòng phù hợp freshness SLO; old generation có hạn dùng.
5. Source revision/fencing và L1 fan-out cho mức nhất quán yêu cầu.

### Pha D — chạy canary và quan sát

Thử tenant/category ít traffic, bảo đảm event trước/sau đúng, không có out-of-scope invalidation, read-your-writes và stale-fill test pass. Theo dõi hit rate, DB QPS, Redis memory, source p99, invalidation lag. Có feature flag/bypass và rollback khi cần.

### Pha E — migration key schema

Khi thêm `generation` vào query key, dùng namespace version mới; không trộn key cũ và mới. Nếu old cache không có TTL, phải có cleanup có scope, rate limit, dry-run, approval; không chạy `KEYS *`/`FLUSHALL` để dọn chỉ một query family.

## 25. Ma trận kiểm thử thay đổi thành viên

| Ca | Dàn dựng | Kỳ vọng |
| --- | --- | --- |
| CREATE published | Row mới vào category 42 | List/page/count c42 được làm mới |
| CREATE draft | Row mới chưa public | Không làm sai public query |
| DELETE | Row rời category 42 | List/page/count không còn row |
| MOVE category 41 → 42 | Trước/sau khác group | Invalidate **cả 41 và 42** |
| PUBLISH | DRAFT → PUBLISHED | Public pages nhận member mới |
| UNPUBLISH | PUBLISHED → DRAFT | Public pages loại member cũ |
| SOFT DELETE | deletedAt đổi | Truy vấn active mất member |
| Sort score tăng | Vẫn cùng category | Page 0, 1,… được xét lại |
| Title đổi | Filter không dùng title | Chỉ projection/query liên quan |
| Search term match | Title đổi để vừa match | Query chưa có row cũng invalidated |
| New member invisible | Q=[A,B], X chưa thuộc Q rồi được thêm | Reverse index phải không bỏ sót Q |
| Offset pagination | Chèn tại vị trí 1 | Các page sau không giữ index cũ |
| Cursor pagination | Row đổi sort vượt cursor | Query segment liên quan được xử lý |
| Count/facet | Thêm tag7 | Count và facetCounts cập nhật |
| Tenant isolation | T17 update, T18 cached | Không invalidate/serve nhầm |
| Permission revocation | Viewer mất quyền | Không trả stale ngoài security SLO |
| Before snapshot sai | Concurrent writers | Event old/new được chốt đúng transaction |
| Event duplicate | Outbox gửi lại | Không hạ version, không sai kết quả |
| Event reordering | E105 đến trước E104 | Không rollback generation |
| Lost event | Consumer crash sau commit | Replay/repair/TTL fallback |
| Redis unavailable | Bump thất bại | Không silently claim consistency |
| Generation reset | Redis restore/reseed | Không tái dùng key g1 cũ |
| Loader stale | Loader g19 hoàn tất sau bump g20 | Không ghi old result vào g20 |
| Replica lag | G20, replica vẫn old rows | Source watermark/primary read |
| Caffeine L1 stale | Redis bump, JVM giữ g19 | Fan-out/TTL/validation phù hợp |
| Cache stampede | 100 concurrent miss một hot page | Source QPS nằm trong budget |
| Outbox lag | Event đến chậm | Lag alert/bypass/TTL đúng |
| Spring proxy | Gọi qua bean và self-invocation | Annotation behavior có kiểm thử |
| Composite CacheManager | L1 và L2 cấu hình | Không nhầm thành read-through tự động |
| Old namespace | v3 → v4 key migration | Không reuse value schema cũ |

### 25.1. Test barrier cho stale fill

~~~text
1. Cache query group category42 ở generation g19.
2. Loader A lấy g19, query source old snapshot rồi dừng trước put.
3. Writer đổi course 735, DB COMMIT, bump generation g20.
4. Reader B lấy g20, query source đủ mới, put result mới.
5. Cho loader A hoàn tất.
ASSERT:
    - A không ghi old snapshot vào g20.
    - Reader lấy current g20 không trả old page g19.
    - Caffeine L1 không tiếp tục dùng g19 ngoài policy.
    - Nếu request cần minVersion, source result đáp ứng.
~~~

Không dùng `Thread.sleep` ngẫu nhiên làm bằng chứng concurrency. Dùng barrier/latch và Redis/DB integration tests để điều khiển thứ tự sự kiện; fake cache chỉ test phần policy, không chứng minh atomicity Redis hoặc replication semantics.

### 25.2. Test before/after khi concurrent updates

~~~text
Course 735: category 41.
Writer B chuyển 41 -> 43, commit.
Writer A chuyển 43 -> 42, commit.

Kỳ vọng:
  Category 41, 43, 42 đều nhận invalidation thích hợp
  theo đúng sequence mutations đã commit.
~~~

Nếu event A lại khai old=41 do đọc snapshot quá sớm, category 43 có thể giữ stale. Dùng optimistic lock/version hoặc transaction-aware change capture.

### 25.3. Test query không chứa row mới

~~~text
Q = PUBLISHED category42 AND tag7
Cache Q = [A,B], không có course X.
Course X chuyển từ DRAFT tag7 sang PUBLISHED tag7.
ASSERT query Q lần sau nhìn thấy X khi freshness contract yêu cầu.
~~~

Đây là phép thử trực tiếp phát hiện reverse index chỉ ghi “rows hiện tại của result”.

## 26. Bài tập tình huống: danh mục và tìm kiếm trong nền tảng học

Hệ thống có:

- 8 Spring Boot instances; mỗi instance có Caffeine L1, Redis Cluster làm L2.
- PostgreSQL primary và read replica chậm commit tối đa vài giây trong tải cao.
- 2 triệu courses, 500 categories, nhiều tags.
- Query public category page và search page theo sort popular/newest, size 20/50.
- Cache pages 120 giây; cache counts/facets 60 giây.
- Admin publish/unpublish, move category, đổi tags và popularity.
- Query key hiện tại chỉ gồm `categoryId:page`, không có tenant/locale/sort.
- Writer chỉ gọi `@CacheEvict(key="#courseId")` trên object cache.
- Một reverse index row→query chỉ lưu những query đã chứa row đó.
- Outbox gửi event `CourseUpdated(id)`, không chứa before/after, không có group version.

Sự cố:

1. Course 735 từ category 41 chuyển sang 42; c41 vẫn có 735, c42 chưa thấy 735.
2. Course 901 từ DRAFT sang PUBLISHED, nhưng query cache c42 không chứa 901 và reverse index không tìm ra query cần evict.
3. Một course tăng popularity rồi các page offset trả duplicate row khi duyệt nhiều trang.
4. Writer commit xong, Redis được evict; loader đọc replica cũ và ghi lại result với TTL mới.

**Câu hỏi:**

1. Vì sao evict `course:735` không sửa cache query?
2. Các mutation nào đổi **membership**, mutation nào chỉ đổi **sort/projection**?
3. Dữ liệu before/after tối thiểu cần có trong sự kiện course change là gì?
4. Vì sao reverse index theo rows hiện diện không phát hiện course 901 được publish?
5. Đề xuất query cache key cho tenant 17, category 42, status published, sort popular, page 0, size 20, locale vi.
6. Với offset pagination, vì sao xóa chỉ page 0 khi một course mới lên đầu là không đủ?
7. Nên chọn exact-key eviction, group generation hay clear-all cho những query variants này? Vì sao?
8. Redis `INCR` giải quyết vấn đề gì và **không** giải quyết vấn đề gì?
9. Thiết kế transaction/outbox để nhận before và after mà không bỏ sót category trung gian khi concurrent writes.
10. Loader A lấy generation 19, writer bump 20; làm sao ngăn A ghi old result vào generation 20?
11. Vì sao sau bump g20, loader đọc replica vẫn có thể cache old result vào g20?
12. Nếu 10.000 GET/s với hit 95% rơi xuống 50%, DB/source load giả định thay đổi thế nào?
13. Đề xuất metric, test và rollout plan giúp tránh tái diễn.

### 26.1. Gợi ý lời giải

**1.** Object key chỉ phục vụ lookup course theo ID; category/search pages, count, facets có dependency tập thành viên riêng, nên phải invalidate đúng query scopes.

**2.** CREATE/DELETE/MOVE/PUBLISH/UNPUBLISH/soft-delete/tag change có thể đổi membership. Popularity score có thể đổi sorted pages dù membership toàn group giữ nguyên; title đổi projection, đồng thời có thể đổi search membership nếu lọc theo title.

**3.** Tenant, course ID, group fields cũ/mới (category, status, tags/visibility), relevant sort/projection fields, source revision/event ID. Payload nên tối thiểu và privacy-aware; cần bảo đảm old/new tương ứng mutation đã commit.

**4.** Course 901 không hiện trong Q cũ nên không nằm trong index row→Q; khi nó trở thành member, phải invalidate Q theo predicate group/category/status/tag.

**5.** Ví dụ `course-page:v4:t17:c42:published:popular-desc,id-desc:g20:p0:s20:locale=vi` với normalized filters và key encoding chuẩn.

**6.** Chèn ở vị trí đầu dịch boundary của page 0,1,2,…; các page khác đã cache có thể thiếu/nhân đôi entries khi client ghép các trang từ thời điểm khác nhau. Cần query-family generation hoặc snapshot/cursor contract phù hợp.

**7.** Group generation theo tenant/category/public query family thường thực dụng khi có nhiều sort/page/filter variants; exact-key chỉ khi biết đầy đủ query keys. Không clear-all toàn tenant mỗi mutation nếu có thể thu hẹp; group càng rộng càng gây miss.

**8.** `INCR` tăng key generation nguyên tử tại Redis; không transaction với DB commit, không tự bảo đảm event delivery, read replica freshness hoặc Caffeine L1 đồng bộ; cần outbox, source revision và reset/restore policy.

**9.** Transaction đọc old row có locking/version, update, ghi outbox event với old/new + revision, commit. Consumer replay/dedup và bump affected scopes. Optimistic concurrency ngăn event dựa trên snapshot đã lỗi thời.

**10.** Giữ generation ban đầu g19 với load, không chuyển old result sang key g20; kiểm tra generation sau load, có thể bỏ put/retry và dùng generation-key isolation. Với strong consistency cần publish fencing/source watermark.

**11.** Redis g20 mới chỉ biểu thị invalidation đã phát; nếu replica chưa áp commit, source query vẫn trả old page. Cần chờ/read replica đủ watermark, đọc primary hoặc không cache cho request cần strong read.

**12.** Theo mô hình mỗi miss đi nguồn: trước khoảng 500/s, sau khoảng 5.000/s, tăng 10 lần. Thực tế L1, coalescing và retry làm kết quả khác; cần đo source queries/s.

**13.** Metrics: hit/miss L1/L2, invalidation lag, group bump/s, old-generation bytes, source QPS/pool wait, stale result sample, rejected stale fill, event backlog, API p99. Test: move old/new, publish row chưa từng nằm trong result, offset page shifts, tag/filter combo, event lặp/đến trễ, replica lag, Caffeine stale generation, stale fill barrier, permission revocation, Redis outage, key schema migration. Rollout canary category/tenant, verify event payload, bounded source load, abort thresholds và feature flag bypass.

## 27. Checklist vô hiệu hóa query result khi membership đổi

~~~text
Đã phân biệt cache object, list, sorted page, count, facet và search chưa?
Query key có tenant, audience, filters, sort, page/cursor, locale, schema không?
Filter và sort có canonicalization ổn định không?
Query có deterministic tie-breaker để phân trang không?
Có xác định membership predicate cho từng query family không?
Mutation CREATE/DELETE/UPDATE có đủ old và new state không?
Soft delete, publish schedule, permission change có được tính là membership không?
Một row mới vào query chưa từng chứa row đó có được invalidated không?
Reverse index có bị phụ thuộc chỉ rows xuất hiện trong result không?
Title/text/tag changes có tác động search membership không?
Sort score change có làm page boundaries dịch không?
Page 1,2,... có được invalidated khi chèn ở page 0 không?
Count/hasNext/facetCounts có dùng cùng dependency contract không?
Quyền/tenant scopes có được cô lập trong invalidation group không?
Trước và sau chuyển category có invalidate cả old/new groups không?
Query có filter phối hợp nhiều group, generation bao phủ đủ không?
Exact-key eviction có thật sự biết mọi cache key đang tồn tại không?
Group generation có tránh đụng tới tenant/category không liên quan không?
Group version reset/Redis failover có làm tái dùng old key không?
TTL hữu hạn có dọn được old generations trong memory budget không?
Writes/s cao có làm generation churn dẫn tới perpetual misses không?
Outbox intent có nằm trong DB transaction trước COMMIT không?
Event consumer có retry, dedup, ordering/revision và lag alert không?
Concurrent writers có được chốt before/after đúng mutation không?
@CacheEvict after method có bị nhầm với after DB commit không?
Loader lấy g19 có thể publish old result vào key g20 không?
Replica lag có thể khiến loader g20 cache old snapshot không?
SourceVersion có là group revision đủ bao phủ membership, không chỉ MAX(row.version) không?
Strong read/permission revoke có bypass/validate bằng nguồn có thẩm quyền không?
Caffeine L1 có generation fan-out/TTL hợp freshness SLO không?
TTL L2 -> L1 có bị reset làm quá hard freshness deadline không?
Hot query sau bump có single-flight/bulkhead bảo vệ database không?
Spring proxy/self-invocation và multi-cache manager có được test không?
Có tránh @CacheEvict(allEntries=true) tràn lan và KEYS/FLUSHALL production không?
Metrics có hit/miss, invalidation lag, event backlog, DB QPS và API p99 không?
Tests có CREATE/DELETE/MOVE/PUBLISH, search/tag, sort/page/count không?
Tests có row newly eligible chưa từng nằm trong cached result không?
Tests có event duplicate/out-of-order, stale fill, replica lag và Redis outage không?
Rollout có canary, source capacity budget, rollback và namespace migration không?
~~~

**Ghi nhớ:** **Kết quả truy vấn phụ thuộc tập thành viên chứ không chỉ các row đang hiện trong response**. Một course được thêm, xóa, chuyển nhóm, publish/unpublish, đổi tag hoặc thứ tự có thể làm sai **nhiều trang, count, facets và search results**, kể cả những cached query chưa bao giờ chứa course đó. Muốn invalidation đúng, hãy mô hình hóa **before/after membership và các trường sort/projection**, chọn **exact-key hoặc group generation** theo query dependency, phát sự kiện **sau DB commit bằng cơ chế bền vững**, chống **stale fill/replica lag** và giữ nhất quán trên Redis L2/Caffeine L1. Cuối cùng, đo **stale results, invalidation lag, hit rate, source QPS, p95/p99** để bảo đảm cache vừa nhanh, vừa đúng và không gây quá tải khi dữ liệu thay đổi.
