# Xác định thời điểm một kết quả cache không còn hợp lệ

> **Học phần:** DATA_CACHING · **Chương:** Vô hiệu hóa

Một kết quả được lưu trong cache có thể vẫn tồn tại về mặt kỹ thuật nhưng **không còn được phép dùng để trả lời request**. Ví dụ: cache đang chứa giá sản phẩm 1.200.000 VND trong khi database đã ghi nhận 1.100.000 VND; một sản phẩm đã chuyển danh mục nhưng vẫn xuất hiện trong trang danh mục cũ; hoặc quyền truy cập đã bị thu hồi dù entry còn TTL. Trong những tình huống này, câu hỏi quan trọng không phải chỉ là “cache key có tồn tại không?”, mà là **“kết quả này còn hợp lệ với câu hỏi và yêu cầu nghiệp vụ hiện tại hay không?”**

Trong module **DATA_CACHING**, việc cache nhằm giảm độ trễ và tải nguồn dữ liệu **đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng**. Bài này đặt nền móng cho invalidation: nhận diện những thay đổi khiến một kết quả mất hiệu lực, xác định mốc thời gian phải vô hiệu hóa, liệt kê những entry bị ảnh hưởng và lựa chọn cơ chế thực thi trong Spring Cache, Caffeine, Redis hoặc hệ cache phân tán.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Định nghĩa tính hợp lệ của một cache entry theo **nội dung, ngữ nghĩa, quyền và thời điểm**, thay vì chỉ theo TTL.
2. Nhận diện sự kiện nguồn làm **đối tượng, kết quả truy vấn, trang phân trang, tập hợp hoặc negative cache** mất hiệu lực.
3. Phân biệt **thời điểm DB commit**, **thời điểm invalidation được áp dụng**, và **thời điểm một request có thể nhìn thấy dữ liệu mới**.
4. Lập bản đồ quan hệ phụ thuộc để quyết định những key hoặc nhóm key nào phải bị xóa/cập nhật/đổi generation.
5. Phát hiện các race condition giữa cache miss, ghi nguồn, invalidate và refresh.
6. Chọn chính sách nhất quán và đo **khoảng thời gian dữ liệu sai có thể được phục vụ** trong hệ nhiều instance.

## 2. Thế nào là một kết quả cache hợp lệ?

Giả sử API:

~~~http
GET /api/products/735?locale=vi
~~~

Người dùng thuộc tenant 17 và hệ thống trả `ProductPublicView`. Một entry có thể xem là hợp lệ **cho request đó** khi ít nhất thỏa các điều kiện:

- **Đúng định danh và ngữ cảnh:** key và value ứng với `tenantId=17`, `productId=735`, `locale=vi` và representation được yêu cầu.
- **Đúng schema/ngữ nghĩa:** ứng dụng có thể đọc value bằng contract/serializer tương thích; các trường vẫn mang ý nghĩa đã cam kết.
- **Đúng quyền:** người đang gọi vẫn được phép đọc dữ liệu đó, không có thay đổi quyền cần hiệu lực tức thời.
- **Đúng trạng thái dữ liệu:** value chưa bị một mutation làm sai theo mô hình nhất quán của endpoint.
- **Đúng chính sách thời gian:** chưa vượt tuổi dữ liệu được phép, và không có invalidation buộc ngừng sử dụng trước TTL.

Có thể hình dung:

~~~text
usable(entry, request, now) =
    matchingIdentityAndScope(entry, request)
    AND compatibleSchema(entry)
    AND authorizedForThisRead(request, entry)
    AND notInvalidated(entry)
    AND freshnessPolicyAllows(entry, now)
~~~

Đây là **định nghĩa logic**, không phải hàm sẵn có của Redis hoặc Spring Cache. Đối với dữ liệu cần nhất quán mạnh, việc xác minh `notInvalidated` có thể đòi kiểm tra phiên bản/nguồn tại điểm đáng tin cậy. Còn nếu hệ thống chấp nhận *eventual consistency*, có thể chỉ bảo đảm “entry cũ sẽ được loại sau một khoảng thời gian xác định”.

### 2.1. Còn TTL không có nghĩa vẫn đúng

Giả sử một key được nạp lúc 09:00 với TTL 10 phút. Lúc 09:02, database commit thay đổi giá. Nếu không invalidation, từ 09:02 tới tối đa gần 09:10 các request có thể hit giá cũ. TTL chỉ giới hạn **vòng đời của bản sao**, không theo dõi mutation của nguồn.

### 2.2. Hết TTL không chứng minh dữ liệu đã sai

Ngược lại, đến 09:10, tên sản phẩm có thể **không hề thay đổi**. Cache hết TTL vẫn dẫn đến miss theo chính sách, vì hệ thống không còn bảo đảm freshness chứ không phải đã chứng minh dữ liệu sai. Một số hệ thống dùng validation/`ETag` hoặc stale-while-revalidate để tái xác nhận; các cơ chế này phải có hợp đồng rõ, không được mặc nhiên coi dữ liệu quá hạn là hợp lệ.

### 2.3. Hợp lệ luôn gắn với *câu hỏi*

Nếu sản phẩm đổi giá nhưng không đổi tên, cache `ProductNameView` chỉ chứa tên có thể vẫn hợp lệ, trong khi `ProductPriceView` chắc chắn phải đánh giá lại. Tương tự, object cache không chứa danh mục có thể không đổi khi sản phẩm chuyển danh mục, nhưng cache trang danh mục sẽ sai **membership** và thứ tự.

Vì vậy, trước khi invalidation hãy xác định **value đang biểu diễn điều gì** và **điều kiện nào khiến biểu diễn đó khác kết quả đúng**.

## 3. Những nguyên nhân làm kết quả mất hiệu lực

| Nhóm nguyên nhân | Ví dụ | Vì sao kết quả cũ không còn hợp lệ? |
| --- | --- | --- |
| **Cập nhật nội dung** | Đổi tên, giá, trạng thái sản phẩm | Trường đang cache khác với nguồn |
| **Tạo mới hoặc xóa** | Thêm sản phẩm vào danh mục | Query/list/page/count và negative-cache có thể sai |
| **Đổi quan hệ** | Sản phẩm chuyển danh mục 42 → 43 | Membership ở cả danh mục cũ và mới thay đổi |
| **Đổi thứ tự/ranking** | Điểm đánh giá, ngày cập nhật, mức ưu tiên đổi | Một mục có thể chuyển trang hoặc đổi vị trí |
| **Đổi tính toán nghiệp vụ** | Đổi thuật toán gợi ý, cách làm tròn giá | Cùng dữ liệu đầu vào nhưng kết quả cache không còn đúng ngữ nghĩa |
| **Đổi quyền/phạm vi** | Thu hồi quyền, chuyển tenant, đổi nhóm giá | Value có thể không còn được phép chia sẻ/trả về |
| **Đổi hợp đồng cache** | DTO `price` đổi số → object | Reader mới không còn hiểu bytes cũ đúng cách |
| **Hết freshness budget** | Entry đã quá tuổi tối đa | Không còn được phục vụ theo chính sách, dù chưa biết nguồn có đổi |
| **Nguồn/đường đọc bất đồng bộ** | Replica/index nhận bản ghi mới muộn | Cache có thể được nạp từ snapshot đã cũ ngay từ đầu |
| **Phụ thuộc ngoài thay đổi** | Tỷ giá, bảng thuế, cấu hình ưu đãi đổi | Kết quả tính toán cần làm mới dù object chính không đổi |

**Đừng suy luận invalidation chỉ từ tên bảng được UPDATE.** Một value có thể phụ thuộc vào nhiều bảng, cấu hình, dịch vụ ngoài và quyền người dùng. Ngược lại, một thay đổi không ảnh hưởng trường hay ngữ nghĩa của projection thì có thể không cần xóa cache đó.

## 4. Phân loại đơn vị lưu trước khi tìm dependency

Giả sử dịch vụ thương mại lưu bốn loại cache:

~~~text
product-view:v3:t17:id735
search-results:v2:t17:filtersHash=ab9
category-page:v4:t17:c42:sort=newest:p0:s20
featured-ids:v2:t17:locale=vi
~~~

| Đơn vị | Value tiêu biểu | Khi nào có thể sai? |
| --- | --- | --- |
| **Đối tượng** (*object*) | `ProductView(id=735, price=...)` | Một trường thuộc DTO hoặc phạm vi quyền thay đổi |
| **Kết quả truy vấn** (*query result*) | ID list, facet, total count theo filter | Bản ghi bắt đầu/ngừng thỏa bộ lọc; sort hoặc phép tính đổi |
| **Trang** (*page*) | 20 ID/DTO đầu tiên của danh mục | Thêm/xóa/sửa sort key làm dịch chuyển thứ tự hoặc count |
| **Tập hợp** (*collection*) | Danh sách ID “sản phẩm nổi bật” | Một ID được thêm/bỏ, thứ hạng đổi, chính sách chọn nhóm đổi |
| **Negative entry** | Sentinel “ID 9999 không tồn tại” | ID được tạo, phục hồi, chuyển phạm vi hoặc nguồn đã trả thiếu do replica trễ |

Ví dụ thay sản phẩm 735 từ danh mục 42 sang 43 có thể tác động đồng thời:

~~~text
Product 735: category 42 -> 43
   |
   +-- product-view:735         (nếu DTO chứa category)
   +-- category-page:c42:*      (mất một thành viên, các page có thể dịch)
   +-- category-page:c43:*      (thêm một thành viên, các page có thể dịch)
   +-- search-results:<filters> (cả truy vấn trước đây chứa và chưa chứa 735)
   +-- category-counts          (tổng số của c42, c43)
   +-- featured-ids             (nếu quy tắc chọn liên quan category)
~~~

**Một lỗi hay gặp:** Chỉ evict query cache nào đang *chứa ID 735*. Điều này **không đủ**, vì khi 735 vừa bắt đầu thỏa filter mới, các query trước đó **không chứa** 735 cũng đã sai.

### 4.1. Mô hình dependency

Có thể nhìn cache như đồ thị:

~~~mermaid
flowchart LR
    P["Product 735"] --> O["ProductView:735"]
    P --> C42["Category 42 membership"]
    P --> C43["Category 43 membership"]
    P --> S["Search results theo filter"]
    P --> R["Ranking/top products"]
    C42 --> PG42["Các trang danh mục 42"]
    C43 --> PG43["Các trang danh mục 43"]
    P --> COUNTS["Category counts"]
~~~

Mũi tên biểu diễn **phụ thuộc về ngữ nghĩa** chứ không phải cache phải lưu một reverse-index key cho từng cạnh. Có thể thực hiện invalidation thông qua key cụ thể, generation cho nhóm, TTL ngắn hoặc sự kiện có đủ metadata cũ và mới.

### 4.2. Thay đổi ở đâu cần giữ *trước* và *sau*?

Nếu chỉ phát sự kiện `ProductUpdated(id=735, category=43)`, consumer có thể không biết cần evict danh mục **42**. Một event phục vụ invalidation nên cân nhắc:

~~~json
{
  "eventId": "product-735-change-208",
  "tenantId": 17,
  "productId": 735,
  "sourceVersion": 208,
  "changedFields": ["categoryId", "price"],
  "oldCategoryId": 42,
  "newCategoryId": 43
}
~~~

Với các hệ cần bảo vệ dữ liệu nhạy cảm, event chỉ mang định danh/phân loại thay đổi cần thiết, không phát payload chi tiết không có quyền. Metadata cũ/mới giúp xác định nhóm phụ thuộc, còn `sourceVersion` hỗ trợ xử lý sự kiện lặp hoặc đến lệch thứ tự.

## 5. Xác định **thời điểm** mất hiệu lực

Có ít nhất bốn mốc đáng phân biệt:

~~~text
t0: Entry A được tạo từ source version 100
t1: Transaction ghi version 101 bắt đầu
t2: Transaction version 101 COMMIT thành công
t3: Invalidation được ghi nhận/phát đi
t4: Redis xóa key / bump generation
t5: Các Caffeine L1 khác nhận invalidation
t6: Request mới đọc source version 101 và ghi entry B
~~~

Điểm then chốt: với mô hình “nguồn chuẩn là DB”, từ **t2** trở đi A có thể không còn đại diện cho trạng thái mới nhất. Nhưng **đến t4/t5** bản sao cũ mới bị loại khỏi các tầng cache. Khoảng giữa hai mốc là **cửa sổ stale do độ trễ invalidation** nếu hệ thống cho phép đọc qua các tầng đó.

### 5.1. Tại sao không evict ngay trước commit?

~~~text
Writer bắt đầu transaction ghi giá B.
Writer evict cache ngay lúc DB vẫn đang chứa A.
Reader R cache miss, đọc DB thấy A.
Reader R ghi A vào cache.
Writer commit B.
=> Cache đang chứa A dù giá đã đổi thành B.
~~~

Thông thường, với cache-aside, nên invalidation sau khi nguồn thay đổi **commit thành công** để tránh việc reader nạp lại snapshot chưa cập nhật. Nhưng ngay cả cách này chưa xóa hết race với một reader đã đọc từ trước.

### 5.2. Evict sau commit vẫn có race

~~~text
Reader R                         Writer W
-------------------------------- -----------------------------------
cache miss, bắt đầu đọc A
                                 ghi B và commit nguồn
                                 evict key
R hoàn tất đọc snapshot A
R SET key = A
Request sau đó hit A (sai)
~~~

Đây là race *stale fill after invalidation*. Chỉ chuyển lệnh evict sang `AFTER_COMMIT` **không tự ngăn** loader cũ ghi lại A sau đó.

### 5.3. Thời điểm “phải thấy mới” do hợp đồng quyết định

Một hệ thống có thể công khai một trong các mức nhất quán:

| Hợp đồng đọc | Yêu cầu sau commit | Cách tiếp cận thường gặp |
| --- | --- | --- |
| **Eventual consistency có giới hạn** | Có thể trả A một khoảng stale đã chấp nhận | TTL/epoch, event invalidation, đo propagation lag |
| **Read-your-writes** | Người vừa ghi thấy B ở lần đọc sau | Session token/minVersion, route đọc nguồn đủ mới hoặc overlay pending |
| **Strong/read-after-write cho mọi reader** | Đọc bắt đầu sau commit phải thấy B hoặc mới hơn | Nguồn/kiểm tra version có bảo đảm tương ứng; không chỉ dựa cache-aside + event bất đồng bộ |
| **Dữ liệu công khai ít quan trọng** | Có thể dùng A khi refresh và chưa vượt tuổi tối đa | SWR/SIE theo hợp đồng và invalidation |
| **Quyền truy cập/bảo mật** | Thu hồi phải có hiệu lực theo chính sách bảo mật | Kiểm tra quyền tại điểm đáng tin, thường không serve stale |

**Không thể hứa “mới ngay” chỉ vì TTL ngắn hoặc vì có Redis dùng chung.** Bảo đảm phụ thuộc thời điểm ghi nguồn, độ nhất quán đọc nguồn, luồng invalidation và cơ chế tránh stale fill.

## 6. TTL, eviction và invalidation khác nhau

| Cơ chế | Điều kiện kích hoạt | Nó trả lời câu hỏi gì? |
| --- | --- | --- |
| **TTL / expiration** | Thời gian kể từ ghi/nạp hoặc truy cập theo cấu hình | “Entry còn trong hạn theo thời gian không?” |
| **Eviction** | Thiếu dung lượng, chính sách admission/recency/frequency | “Entry nào bị loại để có chỗ?” |
| **Invalidation** | Có thay đổi khiến bản sao sai/không được phép sử dụng | “Entry nào không còn hợp lệ theo ngữ nghĩa?” |
| **Version/generation check** | Kiểm tra hoặc thay đổi phiên bản dữ liệu/nhóm | “Entry có thuộc trạng thái/thế hệ hiện hành không?” |
| **Revalidation** | Kiểm tra lại với nguồn có thẩm quyền | “Bản sao này có còn tương đương nguồn không?” |

Ví dụ đặt TTL `300s` chỉ giúp giới hạn tuổi một entry theo cơ chế hết hạn được chọn. Nếu dùng `expireAfterAccess`, một key “nóng” có thể kéo dài tồn tại mãi theo truy cập; muốn giới hạn tuổi kể từ lần ghi thì dùng `expireAfterWrite` hoặc deadline logic. Với một cache query chỉ đúng cho phiên bản 12 của thuật toán ranking, TTL còn nhiều không giúp nó đúng nếu thuật toán đã đổi.

### 6.1. Có được trả stale sau khi đã biết value sai?

*Stale-while-revalidate* (SWR) cho phép trả bản cũ khi refresh trong một khoảng giới hạn; *stale-if-error* (SIE) cho phép fallback khi nguồn lỗi theo chính sách. Nhưng nếu đã biết quyền bị thu hồi, ID bị xóa hoặc value thuộc generation đã invalidated, **không được dùng SWR/SIE làm đường vòng** để trả dữ liệu cũ. Một hệ thống đòi nhất quán mạnh có thể phải không cache đường đọc đó hoặc bắt buộc xác minh với nguồn.

### 6.2. Sự kiện invalidate không đồng nghĩa ngay lập tức xóa bytes

Bump generation khiến reader mới dùng một nhóm key khác; các key cũ có thể vẫn nằm trong Redis tới TTL hoặc eviction. Tính hợp lệ được bảo vệ bởi **ngừng tham chiếu keyspace cũ**, không phải vì bytes cũ đã bị xóa ngay. Nếu code còn đọc trực tiếp key cũ, cơ chế generation chưa hoàn chỉnh.

## 7. Những chiến lược để chuyển trạng thái hợp lệ → không hợp lệ

| Phương án | Cách hoạt động | Nên dùng khi | Giới hạn |
| --- | --- | --- | --- |
| **Evict key theo ID** | Xóa entry cụ thể khi object đổi | Key ổn định, biết rõ object bị sửa | Không tự xóa query/page/collection liên quan |
| **Invalidate theo tag/group** | Xóa/bỏ qua một nhóm cache phụ thuộc | Có số nhóm xác định, biết old/new relation | Tính đầy đủ của dependency là bắt buộc |
| **Generation/epoch** | Tăng phiên bản nhóm để key cũ không còn được đọc | Danh sách/page có nhiều key khó liệt kê | Key cũ vẫn chiếm RAM tới TTL, cần generation nhất quán |
| **Cập nhật entry** | Ghi value mới từ kết quả xác nhận | Có payload sau commit, quan hệ một-một rõ | Có race ghi lùi, cần version fence |
| **TTL có giới hạn** | Để bản cũ tự hết hạn | Chấp nhận stale có giới hạn, invalidation phức tạp | Không đảm bảo được “mới ngay” |
| **Revalidate/version source** | Kiểm tra ETag/version trước khi tin entry | Có token đáng tin cậy và SLO chặt | Thêm lượt đọc/check nguồn, giảm lợi ích cache |
| **Không cache đường đọc** | Luôn đọc điểm có thẩm quyền | Quyền, thanh toán, quyết định nhất quán cao | Độ trễ/tải nguồn cao hơn |

Một hệ thống thường phối hợp **evict theo ID + generation cho nhóm + TTL làm lưới an toàn**. Không phải mọi mutation đều cần xóa toàn Redis.

### 7.1. Vì sao không xóa theo wildcard vô tội vạ?

Redis key chứa `category-page:t17:c42:*` có thể có rất nhiều trang và bộ lọc. Quét rồi xóa từng key có thể tốn tài nguyên và gặp race với writer. Không dùng `FLUSHALL` hay `FLUSHDB` để giải quyết một thay đổi thuộc một sản phẩm; không dùng `KEYS pattern` trên keyspace sản xuất lớn như thao tác thường xuyên. Nếu bắt buộc dọn key, dùng quy trình có giới hạn như `SCAN` + xóa theo batch, lưu ý `SCAN` không phải snapshot cố định và có thể trả lặp; cleanup cần idempotent. Với dữ liệu danh sách thường cần invalidation nhanh, generation có thể đơn giản hơn.

## 8. Version và generation: làm sao tránh trả về entry cũ?

### 8.1. Contract version khác source version

~~~text
product-public:v3:t17:id735
               ^^
               contract version: cấu trúc/ngữ nghĩa của DTO

value.sourceVersion = 208
                      ^^^
                      phiên bản trạng thái nguồn
~~~

`v3` không thay đổi mỗi lần sản phẩm đổi giá. Một mutation có thể làm `sourceVersion` từ 207 lên 208 nhưng vẫn giữ cache contract v3. Khi ứng dụng đổi serializer hoặc nghĩa trường, phải tăng contract version riêng.

### 8.2. Generation theo nhóm dữ liệu

Giả sử danh mục 42 có generation 19:

~~~text
category-gen:t17:c42 -> 19
category-page:v4:t17:c42:g19:p0:s20 -> [735, 812, ...]
~~~

Khi sản phẩm chuyển sang danh mục 42, sau commit hệ thống tăng generation từ 19 lên 20. Các request mới tạo `category-page:...:g20:...`, và không đọc các page cũ `g19` nữa. Điều này xử lý được cả page **chưa chứa** sản phẩm mới, vốn cũng đã trở nên sai.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant G as Generation store
    participant R as Reader
    participant C as Cache
    W->>DB: Update membership danh mục 42
    DB-->>W: Commit v208
    W->>G: Tăng generation c42 thành 20
    R->>G: Đọc generation hiện tại
    G-->>R: 20
    R->>C: GET page key g20
    C-->>R: Miss hoặc value thuộc g20
    R->>DB: Nạp trang nếu miss
~~~

**Chú ý giới hạn:** Có khoảng từ khi DB commit đến lúc generation được tăng; trong khoảng đó, reader vẫn có thể lấy g19. Nếu cần bảo đảm dữ liệu luôn mới ngay sau commit, phải dùng cơ chế phối hợp/transaction/validation mạnh hơn. Generation cũng phải được cấp tại điểm có thẩm quyền và chia sẻ đúng giữa các instance, không tự tăng độc lập trên từng JVM.

### 8.3. Chặn loader cũ ghi kết quả đến muộn

~~~text
R lấy generation g19 và bắt đầu nạp page.
Writer commit thay đổi, generation tăng g20.
R ghi page vừa đọc vào key có g19.
Request mới đọc generation g20 nên không nhìn thấy page g19.
~~~

Trường hợp này thường an toàn **nếu** mọi reader đều lấy generation hiện hành và không quay lại key g19. Nó vẫn có chi phí lưu những entry cũ. Với cache **cùng một key** không kèm generation, cần CAS/conditional write hoặc so version nguồn tại điểm ghi để tránh giá trị cũ ghi đè giá trị mới.

## 9. Invalidation sau commit và sự kiện phân tán

### 9.1. Ví dụ Spring Boot: phát sự kiện khi ghi

Ví dụ minh họa phương thức cập nhật sản phẩm dùng transaction:

~~~java
public record ProductChanged(
    long tenantId,
    long productId,
    long oldCategoryId,
    long newCategoryId
) {}
~~~

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void moveCategory(long tenantId, long productId, long newCategoryId) {
        Product product = repository.findByTenantIdAndId(tenantId, productId)
                .orElseThrow();
        long oldCategoryId = product.getCategoryId();
        product.setCategoryId(newCategoryId);

        // Giả định entity đang được JPA quản lý trong transaction.
        events.publishEvent(new ProductChanged(
            tenantId, productId, oldCategoryId, newCategoryId));
    }
}
~~~

Listener dùng điểm **sau commit**:

~~~java
@Component
public class ProductCacheInvalidation {
    private final CacheManager cacheManager;

    public ProductCacheInvalidation(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged e) {
        Cache cache = cacheManager.getCache("productPublicViewV3");
        if (cache != null) {
            cache.evict(e.tenantId() + ":" + e.productId());
        }
        // Còn phải xử lý generation các danh mục cũ/mới
        // và query/page/collection phụ thuộc theo kiến trúc thực tế.
    }
}
~~~

Ví dụ giả định:

- Đã bật Spring transactions và Spring caching; các import, repository, entity không được trình bày đầy đủ.
- Key evict phải **khớp chính xác** key mà `@Cacheable` đã sử dụng.
- Event được phát trong transaction hiện hành; nếu transaction rollback, listener `AFTER_COMMIT` không thực hiện invalidation.
- Listener minh họa chỉ evict **object cache**; hệ thống thật cần invalidation cho category/query/page, kể cả danh mục cũ.

**Giới hạn cực kỳ quan trọng:** Sự kiện trong process không bảo đảm được phân phối sau crash. Ứng dụng có thể commit DB rồi chết trước khi listener chạy, hoặc listener xử lý Redis lỗi. Với Caffeine local, listener chỉ tác động cache của **instance đang chạy**, không tự xóa cache của instance khác. Vì thế, đây là **mẫu minh họa luồng sự kiện**, không phải bảo đảm đồng bộ mạnh toàn hệ thống.

### 9.2. Khi cần truyền sự kiện tin cậy hơn: transactional outbox

Một phương án phổ biến:

~~~text
Transaction DB:
  UPDATE product ...
  INSERT outbox_event(ProductChanged, version, old/new category)
  COMMIT cả hai cùng transaction

Outbox publisher:
  đọc event đã commit -> publish đến broker -> retry khi lỗi

Consumer:
  invalidate Redis / tăng generation / broadcast tới L1
  ghi nhận eventId hoặc version để xử lý lặp an toàn
~~~

Outbox thu hẹp nguy cơ “DB commit nhưng quên phát sự kiện”, nhưng consumer vẫn có thể nhận trùng hoặc chậm; broker/Redis có thể tạm lỗi. Vì vậy cần idempotency, retry, quan sát độ trễ propagation và TTL/validation hỗ trợ phù hợp.

**Outbox không tự bảo đảm mọi reader ngừng trả stale ngay đúng thời điểm commit**. Nếu hợp đồng yêu cầu điều đó, cần cơ chế nhất quán tại đường đọc chứ không chỉ một bus sự kiện bất đồng bộ.

## 10. Redis, Caffeine và nhiều tầng cache

### 10.1. Redis là shared cache, nhưng không giải quyết toàn bộ invalidation

Với Redis làm cache chung, xóa key ở Redis khiến các lần `GET` mới vào Redis không thấy entry đó. Tuy nhiên:

- Một request đã GET value cũ trước khi xóa vẫn có thể đang xử lý và trả nó sau commit.
- Loader đang miss có thể SET value cũ **sau** khi key bị xóa.
- Local cache L1 có thể đã giữ bản sao khác.
- Một query/page cache với key khác vẫn chứa object hoặc danh sách cũ.

Redis không biết dependency giữa `product:735` và `category:42:page:0` nếu ứng dụng không khai báo.

### 10.2. Caffeine local trên nhiều instance

~~~text
                +-- API 1: Caffeine L1 --+
Client ---------+                       +--> Redis L2 --> DB
                +-- API 2: Caffeine L1 --+
~~~

API 1 evict L1 của chính nó không làm API 2 evict L1. Có thể dùng pub/sub, message broker, shared generation hoặc TTL L1 ngắn làm một phần thiết kế. Với hệ yêu cầu không mất invalidation, pub/sub **không bền vững** một mình có thể chưa đủ khi instance offline: sau khi reconnect phải có cơ chế nhận lại generation hiện hành hoặc tái đồng bộ.

### 10.3. Multi-level cache có các thời điểm khác nhau

| Mốc | Redis L2 | Caffeine của API 1 | Caffeine của API 2 |
| --- | --- | --- | --- |
| Trước update | Có v7 | Có v7 | Có v7 |
| DB commit v8 | Có v7 | Có v7 | Có v7 |
| Evict Redis | Miss | Có v7 | Có v7 |
| API 1 nhận event | Miss | Miss | Có v7 |
| API 2 nhận event | Miss | Miss | Miss |

Nếu API 2 offline trong lúc broadcast hoặc xử lý event quá chậm, có thể tiếp tục trả v7 lâu hơn cam kết. Từ đó suy ra cần **ngưỡng stale**, metrics về propagation lag và một cơ chế loại bản sao cũ khi instance phục hồi.

## 11. Invalidation và dữ liệu nhạy cảm

Một key chỉ có `productId` không đủ nếu dữ liệu thay đổi theo tenant, user, nhóm giá hoặc quyền truy cập. Ví dụ:

~~~text
cacheKey = product-price:v2:productId=735
~~~

Nếu tenant A và B có giá khác nhau, việc dùng chung key không chỉ là “cache stale” mà là **trả dữ liệu sai phạm vi**. Key phải bao gồm các chiều quyết định representation/ủy quyền; kiểm tra quyền vẫn phải thực hiện theo hợp đồng, kể cả khi cache hit.

### 11.1. Thu hồi quyền là mutation đặc biệt

Các hệ thống cần thu hồi quyền ngay không nên dựa vào TTL 5 phút hoặc event async không có bảo đảm. Một hướng là kiểm tra quyền/phiên bản quyền từ nguồn đủ thẩm quyền trên mỗi request, hoặc giảm phạm vi cache tới dữ liệu công khai không thay đổi theo quyền. Không dùng dữ liệu stale để vượt qua quyết định `403`/thu hồi quyền.

### 11.2. Negative cache cũng phải invalidation

Giả sử lúc 09:00, `GET product 9999` được nguồn xác nhận không tồn tại và ghi sentinel `NOT_FOUND` trong 30 giây. Lúc 09:00:05, admin tạo sản phẩm 9999 rồi commit. Nếu không xóa sentinel, request sau có thể tiếp tục nhận 404 dù sản phẩm đã tồn tại. Cần invalidation khi create, hoặc TTL rất ngắn nếu nghiệp vụ chấp nhận eventual consistency. Lưu ý reader đã thấy NOT_FOUND trước commit vẫn có thể ghi lại sentinel sau invalidation; phải đánh giá race tương tự positive cache.

## 12. Từ yêu cầu nghiệp vụ đến quy tắc invalidation

Mỗi cache nên có một **hợp đồng hợp lệ** viết được thành bảng:

| Câu hỏi review | Ví dụ trả lời cho `ProductPublicView` |
| --- | --- |
| Entry đại diện cho gì? | DTO công khai của một sản phẩm theo tenant/locale |
| Key bao gồm gì? | `tenantId:productId:locale` và cache contract version |
| Nguồn chuẩn là gì? | PostgreSQL product + bảng ngôn ngữ |
| Trường nào quyết định value? | Tên, mô tả, trạng thái, giá hiển thị công khai |
| Sự kiện nào làm sai value? | Update các trường, delete, thay phạm vi hiển thị |
| Khi nào cần ngừng sử dụng? | Theo giới hạn stale và thời điểm invalidation áp dụng |
| Cơ chế invalidation? | Evict theo ID sau commit; version/TTL hỗ trợ |
| Có các cache phụ thuộc không? | Page/query/ranking/count có quan hệ |
| Nhiều instance xử lý ra sao? | Shared Redis; L1 nhận event hoặc xác minh generation |
| Cần kiểm thử race nào? | Miss trước commit, stale fill sau evict, event trễ/lặp |

Đối với một trang danh mục, hợp đồng khác: `sort`, `page`, `size`, filter, permission và **membership** đều quyết định value. Chỉ cập nhật cache từng object không đủ để giữ trang hợp lệ.

### 12.1. Ma trận tác động cho một mutation

| Mutation | Object | Query/filter | Page/ranking | Collection/count | Negative |
| --- | --- | --- | --- | --- | --- |
| Đổi mô tả | Có nếu chứa mô tả | Có nếu search theo mô tả | Có nếu page chứa DTO mô tả | Tùy value | Không thường |
| Đổi giá | Có | Có nếu lọc/sort giá | Có nếu xếp theo giá | Có nếu top theo giá | Không thường |
| Chuyển danh mục | Có nếu chứa category | Có, cả filter cũ và mới | Có ở danh mục cũ và mới | Có, membership/count | Tùy key |
| Xóa bản ghi | Có | Có | Có | Có | Có thể phát sinh sentinel mới |
| Tạo bản ghi | Entry trước đó không tồn tại | Có, kể cả query chưa chứa ID | Có thể dịch chuyển page | Có | **Có: xóa NOT_FOUND** |
| Đổi schema/logic tính | Cache contract/phép tính bị ảnh hưởng | Tùy loại truy vấn | Tùy representation | Tùy group | Tùy encoding |
| Thu hồi quyền | Phải kiểm soát ngay theo SLO quyền | Phải lọc đúng user/tenant | Phải xử lý đúng phạm vi | Phải xử lý đúng phạm vi | Không trộn 403/404 với NOT_FOUND |

Đây là bảng gợi ý; trong thiết kế thực phải truy nguồn những field và quan hệ thật sự tạo thành response.

## 13. Đo độ đúng: không chỉ đếm số lần evict

Một hệ thống báo `cache_invalidation_total=1000` không chứng minh 1.000 lần đó đã xóa đúng entry hay người dùng không đọc nhầm value cũ. Cần đo:

| Metric logic | Diễn giải | Điều cần cảnh báo |
| --- | --- | --- |
| `invalidation_events_total` | Số mutation phát ra sự kiện | Không tương ứng với số thay đổi nguồn |
| `invalidation_processing_total` | Processed, retry, failed, duplicate | Consumer lỗi hoặc bỏ sót sự kiện |
| `invalidation_lag_seconds` | Từ commit đến invalidation được áp dụng | Vượt SLO freshness |
| `cache_entry_version_lag` | Source version hiện hành trừ version entry phục vụ | Phát hiện trả dữ liệu ghi lùi |
| `stale_response_total` / age histogram | Bao nhiêu response cũ, cũ bao lâu | Stale vượt budget |
| `cache_hit_total` / `cache_miss_total` | Tác động lên hit rate | Invalidation quá rộng gây miss storm |
| `generation_bumps_total` | Số lần đổi group version | Bump sai nhịp hoặc tạo quá nhiều key cũ |
| `cache_evictions_total` / memory | Entry bị loại vì dung lượng | Tăng bất thường sau version/generation |
| DB query/s, connection wait, p95/p99 | Giá phải trả khi refill | Stampede sau xóa nhiều key |
| Security/correctness checks | Sai tenant, quyền, sai giá, sai membership | Không được hy sinh correctness để tăng hit |

Tên metric chỉ minh họa; tổ chức có thể dùng Micrometer, OpenTelemetry hoặc Prometheus. Không đưa `productId`/`userId`/full cache key làm metric label nếu cardinality lớn; điều tra theo trace/log đã kiểm soát quyền và lưu giữ.

### 13.1. Định lượng cửa sổ stale

Nếu:

~~~text
DB commit lúc           09:02:00.000
Redis invalidate lúc    09:02:00.120
Caffeine API 2 nhận lúc 09:02:01.900
~~~

thì có ít nhất một khoảng **1,9 giây** từ commit tới khi L1 của API 2 được xử lý invalidation. Đây là ví dụ minh họa chứ không chứng minh mọi response của API 2 trong khoảng đó đều stale. Thực tế còn có request đã đọc trước commit nhưng trả sau commit, hoặc loader ghi trễ. Đối với SLO freshness, cần định nghĩa rõ thời điểm bắt đầu/tính độ trễ và phương pháp quan sát phù hợp, kể cả các trường hợp không có event.

### 13.2. Invalidation quá rộng cũng có chi phí

Evict toàn bộ product cache sau một lần đổi mô tả có thể gây “cache cold” diện rộng, nhiều request cùng miss và làm tăng p99 DB. Giải pháp không phải giảm correctness, mà là **chọn phạm vi invalidation chính xác**, batch refresh có kiểm soát, giới hạn đồng thời và đo lại working set/hit ratio.

## 14. Các tình huống kiểm thử bắt buộc

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Đổi trường thuộc DTO | Cache sản phẩm, update field | Entry đúng ID bị invalidate hoặc cập nhật |
| Đổi trường không thuộc DTO | Update field không ảnh hưởng projection | Không bắt buộc xóa nếu không có dependency gián tiếp |
| Chuyển danh mục | 42 → 43 | Cả danh mục cũ/mới, count và page cần được xem xét |
| Tạo sản phẩm mới | Query/page trước đó chưa chứa ID | Query/page liên quan được làm mới |
| Xóa sản phẩm | ID xuất hiện trong top list | Không còn ID/DTO đã bị xóa theo SLO |
| Create sau NOT_FOUND | Negative-cache trước, create commit | Sentinel không che khuất ID mới quá SLO |
| Rollback DB transaction | Có event được tạo trong transaction | Không invalidate như một mutation đã commit |
| Reader nạp trước commit | Evict xong mới SET giá trị A cũ | Không phục vụ stale ngoài hợp đồng |
| Writer/consumer crash | DB commit xong, event chưa phát | Outbox/retry/TTL giữ giới hạn như thiết kế |
| Event lặp hoặc đến ngược | Phát v208 trước v207 | Không đưa generation/cache về phiên bản cũ |
| Caffeine L1 chưa nhận event | Redis đã evict | L1 không trả stale vượt freshness SLO |
| Redis outage | Evict không thực hiện được | Lỗi được ghi nhận và retry/đường đọc bảo đảm theo chính sách |
| Schema thay đổi | DTO v3 đọc cache v2 | Không deserialize sai contract |
| Quyền bị thu hồi | Cache còn TTL dài | Không trả dữ liệu trái chính sách quyền |
| Hết TTL hàng loạt | Nhiều key cùng expire | Nguồn chịu được load, không bị miss storm mất kiểm soát |

Những bài kiểm thử race nên dùng cách điều khiển thời điểm thực thi: tạm dừng loader trước `SET`, cho writer commit và invalidate, rồi thả loader. Mock đơn giản khó tái hiện đầy đủ race của DB, Redis, transaction và cache nhiều tầng.

## 15. Bài tập tình huống

Một nền tảng học trực tuyến có:

- `GET /courses/{id}`: trả tên, mô tả, trạng thái xuất bản công khai.
- `GET /courses?category=42&page=0&size=20`: trả trang danh mục sắp theo thời gian cập nhật.
- `GET /home/featured`: trả danh sách 10 khóa học nổi bật.
- `GET /my-courses`: trả những khóa học mà người học có quyền truy cập.
- Redis shared cache, Caffeine L1 trên 6 instance, TTL đối tượng 10 phút, TTL trang 1 phút.

Một quản trị viên đổi khóa học 735 từ danh mục 42 sang 43 và hủy quyền học viên 991. DB commit tại t0. Đường hiện tại chỉ chạy `evict("course:735")` ở một instance.

**Câu hỏi:**

1. Những kết quả cache nào có khả năng không hợp lệ ngay sau t0? Vì sao?
2. Tại sao chỉ xóa `course:735` chưa đủ?
3. Nếu page cache dùng generation theo category, cần tăng generation của những nhóm nào?
4. Vì sao quyền của học viên 991 không thể chỉ trông chờ TTL 10 phút?
5. Một reader đã miss trước t0 nhưng SET sau evict có thể gây ra vấn đề gì?
6. Muốn chịu được crash sau DB commit trước publish event, nên thay đổi luồng ghi như thế nào?
7. Chọn ít nhất năm metric/ca kiểm thử để chứng minh tính đúng đắn.

### 15.1. Gợi ý lời giải

**1.** DTO khóa học 735 có thể sai nếu chứa category; trang thuộc 42 và 43 có thể sai membership/thứ tự/count; danh sách nổi bật nếu quy tắc nhóm phụ thuộc category hoặc trạng thái mới; cache quyền `my-courses` của học viên 991 chắc chắn phải đánh giá lại.

**2.** `course:735` chỉ là một đơn vị object. Danh sách ID, page, total count và projection quyền có key khác; chúng không tự biết object đã thay đổi.

**3.** Tăng generation của cả category **42 và 43** sau commit; các request mới phải đọc generation hiện hành và không quay lại page key thế hệ cũ. Nếu thay đổi ảnh hưởng các nhóm khác, phải xử lý thêm.

**4.** Thu hồi quyền có yêu cầu bảo mật. TTL dài cho phép tiếp tục dùng value quyền cũ; phải kiểm soát bằng authorization/nguồn hoặc invalidation đủ mạnh theo hợp đồng.

**5.** Reader có thể đọc snapshot cũ trước t0 rồi ghi lại cache sau lệnh evict. Dùng generation/version validation hoặc điều phối đọc-ghi phù hợp; chỉ evict sau commit chưa triệt tiêu race.

**6.** Ghi mutation và outbox event trong một DB transaction, sau đó publisher gửi bền vững/retry; consumer xử lý idempotent. Nhưng outbox vẫn không bảo đảm instant invalidation khi event truyền trễ.

**7.** Kiểm thử chuyển 42 → 43, create sau negative entry, stale fill sau evict, L1 chưa nhận broadcast, source rollback, event replay/trễ, quyền bị thu hồi; đo lag commit→invalidation, stale responses/version lag, hit/miss, DB QPS, p95/p99 và số event thất bại.

## 16. Checklist xác định thời điểm cache mất hiệu lực

~~~text
Endpoint và loại value được cache (object/query/page/collection/negative):
Cache key gồm tenant, quyền, locale, filter, sort, schema version?
Nguồn dữ liệu chuẩn và phụ thuộc (bảng, field, config, service ngoài)?
Mutation nào khiến value thay đổi ngữ nghĩa hoặc membership?
Có cần old/new relation để invalidate cả nhóm cũ và mới?
Khi nào mutation được xem là committed/đã có hiệu lực?
Hợp đồng freshness: eventual, read-your-writes hay strong?
TTL/expire-after-write có giới hạn stale phù hợp không?
Sự kiện nào phải invalidate ngay bất kể TTL?
Đường ghi có event sau commit? Có outbox nếu cần độ tin cậy?
Các instance L1 và Redis L2 nhận invalidation thế nào?
Request miss cũ SET sau invalidation được chặn bằng gì?
Query/page mới nhận thành viên có được invalidate không?
Negative entry được xóa khi create/restore chưa?
Generation/version do điểm có thẩm quyền cấp và kiểm tra nhất quán?
Nếu invalidation event bị mất/trễ, hệ thống thoát trạng thái stale thế nào?
Đã đo commit-to-invalidation lag, stale age và version lag?
Có bài test concurrency, crash, replay, quyền bị thu hồi và miss storm?
~~~

**Ghi nhớ:** Một kết quả cache **không còn hợp lệ khi nó không còn là câu trả lời được phép chấp nhận cho request hiện tại**, xét đồng thời dữ liệu nguồn, membership/thứ tự, schema, quyền và freshness budget. Mốc commit, mốc invalidation và mốc các reader ngừng dùng bản cũ là **những thời điểm khác nhau**. Thiết kế invalidation tốt phải nêu rõ hợp đồng nhất quán, tìm đủ dependency, chống race và đo được khoảng stale thực tế; TTL và công nghệ cache không tự giải quyết thay những điều đó.
