# Dữ liệu tĩnh, tập hợp và kiểu do người dùng định nghĩa

Một nền tảng học tập có nhiều tổ chức, mỗi tổ chức sở hữu hàng nghìn khóa học. Mỗi khóa học có danh sách nhãn, thứ tự các bài học và các tùy chọn hiển thị. Thông tin **tên tổ chức** hoặc **đầu mối liên hệ** lại dùng chung cho mọi khóa học của tổ chức. Khi lưu vào Apache Cassandra, có ba công cụ dễ bị nhầm lẫn: **static column** để lưu thông tin ở cấp partition, **collection** như set/list/map để lưu một nhóm giá trị, và **user-defined type (UDT)** để mô tả một cấu trúc có nhiều trường.

Ba công cụ này không tạo quan hệ đối tượng như ORM của cơ sở dữ liệu quan hệ. Chúng là các lựa chọn **mô hình dữ liệu CQL** với hệ quả rất cụ thể: một static column tồn tại một lần cho partition; collection có chi phí về kích thước và cập nhật; UDT có thể được lưu dưới dạng **frozen** hoặc **non-frozen**, quyết định có thể sửa riêng từng trường hay không.

Bài thuộc chương **Cassandra căn bản** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong lộ trình ứng dụng Java truy cập NoSQL document, key-value, wide-column và graph với MongoDB, Redis, Cassandra và Neo4j, bài này tập trung vào **Cassandra CQL và Java Driver 4.x**. Mục tiêu không chỉ là biết cú pháp, mà là chọn cách lưu đáp ứng access pattern, tính nhất quán, giới hạn partition, tuổi thọ dữ liệu và xử lý lỗi.

Sau bài học, bạn có thể:

- Phân biệt **partition key**, **clustering column**, cột thường và **STATIC column**.
- Hiểu vì sao static column thuộc **toàn partition**, không thuộc một clustering row.
- Dùng **set**, **list** và **map** phù hợp với thao tác đọc/ghi, nhận diện vấn đề thứ tự, trùng phần tử và cập nhật đồng thời.
- Phân biệt **frozen collection/UDT** với dạng không frozen.
- Định nghĩa **CREATE TYPE**, dùng **frozen<UDT>** hoặc UDT có thể sửa từng field, và đánh giá thay đổi schema.
- Đọc/ghi collection và UDT bằng **CqlSession**, **PreparedStatement**, **Row**, **UdtValue** trong Java.
- Kiểm soát TTL, tombstone, paging, idempotency và những giả định sai về transaction/batch.

## 1. Nhắc lại: partition là ranh giới mô hình quan trọng nhất

Trong Cassandra, dữ liệu được tổ chức theo **keyspace → table → partition → clustering rows**. Khóa chính (**PRIMARY KEY**) có thể gồm hai phần:

- **Partition key:** quyết định nhóm dữ liệu được phân phối, xác định partition.
- **Clustering columns:** quyết định cách sắp thứ tự và định danh các row **bên trong partition**.

Ví dụ:

~~~sql
CREATE TABLE course_by_org (
    org_id uuid,
    course_id uuid,
    title text,
    PRIMARY KEY ((org_id), course_id)
);
~~~

Trong bảng này, **org_id** là partition key và **course_id** là clustering column. Tất cả các khóa học của cùng **org_id** thuộc một logical partition; mỗi **course_id** là một clustering row khác nhau.

~~~mermaid
flowchart TB
    T["course_by_org"] --> P1["Partition org_id = A"]
    T --> P2["Partition org_id = B"]
    P1 --> R1["Row course_id = C1"]
    P1 --> R2["Row course_id = C2"]
    P1 --> R3["Row course_id = C3"]
    P2 --> R4["Row course_id = C4"]
    P2 --> R5["Row course_id = C5"]
~~~

Thiết kế tốt thường bắt đầu từ **truy vấn cần thực hiện**, chứ không mô hình hóa mọi quan hệ rồi kỳ vọng Cassandra tự join. Nếu request luôn “lấy danh sách khóa học theo tổ chức”, khóa **org_id** có thể phù hợp. Nhưng nếu một tổ chức có hàng chục triệu khóa học, một partition chứa toàn bộ có thể trở thành **large/hot partition**: phải cân nhắc bucket theo thời gian, nhóm, cấp độ hoặc cách phân đoạn phù hợp.

Trong những phần dưới, ta thêm **STATIC**, **collection** và **UDT** vào cùng bảng này để nhìn rõ phạm vi của chúng.

## 2. Static column là gì?

Một **static column** có **một giá trị logic dùng chung cho mọi clustering row trong cùng partition**. Đây không phải từ khóa **static** của Java và cũng không phải biến toàn cục cho toàn bảng.

Giả sử tổ chức A có ba khóa học:

~~~text
org_id = A
  org_name = "Academy A"         (giá trị chung)
  course C1: title = "Java"
  course C2: title = "Redis"
  course C3: title = "Cassandra"
~~~

Nếu **org_name** là cột thường, mỗi row có thể cần lưu tên tổ chức và các bản ghi có thể không đồng nhất. Nếu đó là một static column, Cassandra lưu/diễn giải giá trị ở cấp partition, và query lấy các row sẽ nhìn thấy cùng giá trị cho mỗi course trong partition.

| Loại cột | Ví dụ | Phạm vi logic | Điều xảy ra khi sửa |
| --- | --- | --- | --- |
| **Partition key** | org_id | Định danh partition | Không cập nhật như cột thường |
| **Clustering column** | course_id | Định danh/thứ tự row bên trong partition | Không sửa tại chỗ như cột thường |
| **Regular column** | title, tags | Một clustering row | Chỉ row có khóa đầy đủ bị ảnh hưởng |
| **Static column** | org_name, org_contact | Toàn partition org_id | Mọi row trong partition quan sát cùng giá trị mới theo consistency được dùng |

**Điều kiện quan trọng:** static columns phù hợp với bảng có clustering columns. Trong thiết kế table không có clustering column, việc khai báo STATIC không có ý nghĩa và thường không được CQL chấp nhận. Static column cũng không dùng làm partition key/clustering key.

### 2.1. Tạo keyspace, type và bảng minh họa

Trong môi trường học cục bộ, có thể dùng replication factor 1:

~~~sql
-- Chỉ minh họa cho môi trường học đơn node.
CREATE KEYSPACE IF NOT EXISTS academy
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

USE academy;

CREATE TYPE IF NOT EXISTS contact_info (
    contact_name text,
    contact_email text
);

CREATE TABLE IF NOT EXISTS course_by_org (
    org_id uuid,
    course_id uuid,

    org_name text static,
    org_contact frozen<contact_info> static,

    title text,
    tags set<text>,
    lesson_order list<text>,
    preferences map<text, text>,

    PRIMARY KEY ((org_id), course_id)
);
~~~

**Không sao chép SimpleStrategy RF=1 làm cấu hình production.** Trong cluster nhiều datacenter, chọn chiến lược replication như **NetworkTopologyStrategy**, số replica và consistency level theo kiến trúc/khả năng chịu lỗi thực tế.

Hai cột **org_name** và **org_contact** ở trên là STATIC. Các cột **tags**, **lesson_order**, **preferences** thuộc mỗi clustering row. **contact_info** là một UDT đã được khai báo; **frozen<contact_info>** lưu giá trị như một đơn vị, sẽ được giải thích ở phần sau.

### 2.2. Ghi static column chỉ bằng partition key

~~~sql
UPDATE academy.course_by_org
SET org_name = 'Academy A'
WHERE org_id = 11111111-1111-4111-8111-111111111111;
~~~

Với câu UPDATE này, không cần cung cấp **course_id** vì đang ghi **chỉ cột static** của partition. Nếu UPDATE cột regular như **title** hoặc **tags**, thông thường phải có đủ khóa định danh clustering row.

Tiếp theo, thêm hai khóa học:

~~~sql
INSERT INTO academy.course_by_org
    (org_id, course_id, title, tags, lesson_order, preferences)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'Java với Cassandra',
    {'java', 'cassandra'},
    ['CQL căn bản', 'Data modeling'],
    {'language': 'vi', 'visibility': 'public'}
);

INSERT INTO academy.course_by_org
    (org_id, course_id, title, tags, lesson_order, preferences)
VALUES (
    11111111-1111-4111-8111-111111111111,
    33333333-3333-4333-8333-333333333333,
    'Redis và cache',
    {'java', 'redis'},
    ['Redis key', 'Redis TTL'],
    {'language': 'vi'}
);
~~~

Đọc partition:

~~~sql
SELECT org_id, course_id, org_name, title, tags
FROM academy.course_by_org
WHERE org_id = 11111111-1111-4111-8111-111111111111;
~~~

Về mặt logic, cả hai row khóa học đều thấy **org_name = 'Academy A'** dù giá trị static không được lặp lại thành hai cột regular độc lập.

~~~text
org_id    course_id    org_name       title
A         C1           Academy A      Java với Cassandra
A         C2           Academy A      Redis và cache
~~~

Đây là bảng trình bày khái niệm, không phải kết quả copy nguyên từ cqlsh. Thứ tự row thực tế phụ thuộc clustering order; trong ví dụ là theo **course_id**.

### 2.3. Static data có thể tồn tại khi chưa có clustering row

Cassandra có thể duy trì giá trị static cho một partition ngay cả khi chưa tồn tại row course bình thường. Khi truy vấn, tùy nội dung partition và phiên bản/semantics đọc, có thể gặp một kết quả biểu diễn **static-only partition** với clustering columns không có giá trị. Vì vậy, **không suy rằng kết quả SELECT một partition có static nghĩa là tồn tại ít nhất một khóa học**.

Tương tự, xóa row course cuối cùng **không tự đồng nghĩa** xóa org_name/org_contact. Nếu nghiệp vụ xóa cả tổ chức, cần xử lý dữ liệu static và các row theo phạm vi xóa đã định.

## 3. Khi nào nên dùng static column?

**Dùng STATIC khi thông tin thực sự chung và cùng vòng đời với partition**, và đa số query theo partition cần đọc thông tin đó.

| Tình huống | STATIC phù hợp? | Lý do |
| --- | --- | --- |
| Tên tổ chức hiển thị cùng mọi khóa học của tổ chức | Có thể | Giá trị được chia sẻ trong cùng org_id partition |
| Tên từng khóa học | Không | Khác theo course_id |
| Tổng số khóa học được tính động và cập nhật thường xuyên | Cần cân nhắc | Static không tự tính toán, cập nhật cạnh tranh và consistency có thể phức tạp |
| Địa chỉ liên hệ chung cho tổ chức | Có thể | Dùng một UDT static nếu cùng lifecycle |
| Danh sách mọi user của một tổ chức rất lớn | Không nên nhét vào một static collection | Có nguy cơ collection/partition quá lớn và contention |
| Thông tin toàn bộ ứng dụng, chung mọi tổ chức | Không | Static chỉ chung trong một partition, không phải toàn bảng |

**Static không phải cache đồng bộ đa bảng.** Nếu bảng **course_by_org** và **course_by_category** đều lưu org_name, thay đổi ở một bảng không tự cập nhật bảng còn lại. Cassandra khuyến khích mô hình theo truy vấn và đôi khi chấp nhận dữ liệu lặp; ứng dụng phải xác định cơ chế đồng bộ/projection, cập nhật có idempotency và đối soát.

### 3.1. Static column và các bất biến

Một phép UPDATE static là thao tác ghi của Cassandra theo khóa partition, không tự tạo transaction nhiều bảng. Nếu request thay org_name trong Cassandra rồi cập nhật MongoDB hoặc Redis cache, **không có rollback xuyên engine mặc định**. Có thể dùng outbox/workflow, cập nhật cache sau commit và xử lý event trùng theo operationId.

Không nhầm “mọi row trong một partition thấy cùng static value” với “mọi client trên mọi replica lập tức đọc cùng giá trị”. Read/write consistency level, replication, thời gian và lỗi node vẫn ảnh hưởng quan sát.

## 4. Collection: set, list và map giải quyết ba nhu cầu khác nhau

Cassandra hỗ trợ collection types như **set<T>**, **list<T>** và **map<K,V>** trong CQL. Chúng thích hợp cho **tập hợp nhỏ, có giới hạn, thuộc cùng vòng đời với một row**.

| Kiểu CQL | Ý nghĩa logic | Ví dụ | Truy cập/cập nhật phù hợp |
| --- | --- | --- | --- |
| **set<text>** | Tập phần tử không trùng, không có thứ tự nghiệp vụ | Nhãn của khóa học | Thêm/xóa thành viên |
| **list<text>** | Danh sách có thứ tự, có thể có trùng giá trị | Thứ tự bài học | Đọc cả danh sách, append/prepend có kiểm soát |
| **map<text,text>** | Key → value, mỗi map key duy nhất | Tùy chọn giao diện | Đọc/ghi/xóa theo key |

Các collection này **không phải quan hệ một-nhiều vô hạn** và không tạo công cụ truy vấn thứ cấp miễn phí. Một tập hợp có hàng triệu phần tử hoặc cập nhật cạnh tranh tần suất cao thường cần **table riêng theo access pattern**.

### 4.1. Set: thành viên duy nhất, không có thứ tự nghiệp vụ

Ví dụ:

~~~sql
UPDATE academy.course_by_org
SET tags = tags + {'nosql', 'distributed'}
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Xóa thành viên:

~~~sql
UPDATE academy.course_by_org
SET tags = tags - {'distributed'}
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Set không giữ thứ tự nghiệp vụ “tag nào được thêm trước”. Nếu cần thứ tự hiển thị, lưu một thứ tự có ý nghĩa trong dữ liệu khác hoặc chọn mô hình phù hợp. **Không dựa vào thứ tự iteration của Set** khi render UI hoặc tính chữ ký dữ liệu.

Một set update theo phép hợp hoặc trừ là thay đổi trên collection thuộc row, không phải bảo đảm mọi phép kiểm tra nghiệp vụ **read → decide → write** đều nguyên tử khi có các request khác chạy đồng thời. Nếu cập nhật phụ thuộc condition, phải dùng cơ chế có điều kiện phù hợp hoặc điều chỉnh mô hình.

### 4.2. List: có thứ tự nhưng phải cẩn trọng với concurrent append

~~~sql
UPDATE academy.course_by_org
SET lesson_order = lesson_order + ['Tối ưu truy vấn']
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

**List** có thứ tự và có thể chứa các giá trị trùng nhau. Tuy nhiên, thao tác **append** có thể không idempotent: nếu Cassandra đã thêm phần tử nhưng response mất, retry cùng lệnh có thể thêm trùng. Các thao tác thay/xóa theo vị trí còn có chi phí và rủi ro khi nhiều writer cùng sửa danh sách.

Nếu yêu cầu “bài học thứ ba có vị trí 3 và có thể sắp xếp lại bởi nhiều người”, mô hình một **table theo course_id với position/clustering key** thường dễ kiểm soát hơn một list vô hạn bị sửa liên tục.

**Không dùng list chỉ vì Java có List.** CQL list phù hợp với danh sách ngắn, có giới hạn và pattern cập nhật tương thích. Nếu chỉ muốn kiểm tra membership, set thường rõ nghĩa hơn.

### 4.3. Map: một tập trường có tên động, không phải JSON document

~~~sql
UPDATE academy.course_by_org
SET preferences['theme'] = 'dark'
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Xóa một map entry:

~~~sql
DELETE preferences['theme']
FROM academy.course_by_org
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

**Map** phù hợp cho một nhóm key có giới hạn và kiểu value đồng nhất, ví dụ language/theme/visibility. Nó **không tự thay thế JSON** có kiểu field khác nhau, nested object sâu hoặc cơ chế truy vấn tùy ý theo thuộc tính.

Nếu key thực chất là một entity có lifecycle riêng, chẳng hạn **permissionId → permissionDocument**, hoặc số phần tử tăng không giới hạn, nên cân nhắc table riêng thay vì một map khổng lồ.

## 5. Non-frozen và frozen collection khác nhau ở đâu?

Cassandra có khái niệm **frozen** cho collection và một số kiểu phức hợp. Hãy hiểu qua hai cách biểu diễn:

~~~sql
-- Các cột minh họa, không thêm vào bảng mẫu tự động.
tags set<text>
settings map<text, text>

tags_snapshot frozen<set<text>>
settings_snapshot frozen<map<text, text>>
~~~

Về mặt thao tác:

- **Non-frozen collection:** CQL có thể hỗ trợ cập nhật thành viên/entry riêng, ví dụ **tags = tags + {...}** hoặc **preferences['theme'] = 'dark'**.
- **Frozen collection:** toàn tập giá trị được xem như **một giá trị** ở phạm vi lưu trữ/cập nhật. Muốn đổi nội dung, thường phải ghi lại **toàn bộ collection**, không sửa riêng entry như non-frozen.

| Câu hỏi | Non-frozen | Frozen |
| --- | --- | --- |
| Cập nhật một map entry | Có thể dùng cú pháp phần tử theo hỗ trợ CQL | Không cập nhật riêng entry, thay toàn giá trị |
| Thêm một phần tử set | Có thể dùng phép hợp | Thường thay cả collection |
| Cách xử lý lưu trữ | Thành viên/entry có thể được xử lý theo cell | Giá trị được xem như một đơn vị |
| TTL/xóa và tombstone | Có thể phát sinh theo thành viên/cell | Toàn giá trị thường theo cùng TTL/cell |
| Tác động khi cập nhật lớn | Có thể nhỏ hơn nếu sửa đúng entry | Ghi lại toàn cấu trúc, tốn băng thông và CPU |
| Dùng trong một kiểu khác làm nested value hoặc key | Cần xét cú pháp và khả năng hỗ trợ | Frozen thường cần thiết ở nhiều cấu trúc lồng nhau |

**Frozen không đồng nghĩa dữ liệu bất biến về nghiệp vụ.** Nó vẫn có thể được thay bằng một giá trị mới; khác biệt là **độ hạt cập nhật**.

Không nên chọn frozen chỉ vì “nhanh hơn”. Nếu mỗi lần sửa phải thay một map 10.000 entry, chi phí serialization và write amplification có thể rất lớn. Nếu collection nhỏ, gần như không bao giờ sửa từng phần, frozen có thể đơn giản hơn.

## 6. TTL và tombstone với collection

Cassandra có **TTL** gắn với dữ liệu được ghi. Với các collection non-frozen, dữ liệu thành viên/entry có thể có semantics TTL theo từng mutation/cell; với frozen value, vòng đời thường gắn với toàn giá trị được ghi.

Ví dụ:

~~~sql
UPDATE academy.course_by_org USING TTL 3600
SET preferences['temporary_banner'] = 'on'
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Giá trị entry vừa ghi có TTL theo cú pháp và phiên bản được hỗ trợ; nó không mặc nhiên gia hạn **tất cả** map entries hoặc các cột khác của row. Với Cassandra, TTL không giống Redis **EXPIRE key**:

- Một row có thể có những cell với hạn khác nhau.
- TTL hết hạn tạo dấu xóa/tombstone theo cơ chế lưu trữ, có thể ảnh hưởng read và compaction.
- Xóa/ghi lại collection lớn nhiều lần có thể tạo nhiều tombstone và áp lực lưu trữ.
- Không được coi “giá trị không còn xuất hiện trong query” là “byte dữ liệu đã được xóa khỏi mọi SSTable hoặc backup”.
- Nếu dữ liệu buộc phải có lifecycle thống nhất, cần thiết kế cách ghi/gia hạn toàn bộ trường liên quan.

Giữ **collection có kích thước hữu hạn**. Nếu tag/map/list tăng hàng chục nghìn phần tử và được cập nhật thường xuyên, việc ghi/xóa từng phần có thể làm partition và tombstone trở nên khó kiểm soát. Hãy dùng metrics, truy vấn theo access pattern và cách tổ chức thành nhiều row khi cần.

## 7. UDT: khai báo một nhóm trường có tên và kiểu rõ ràng

**User-Defined Type (UDT)** giúp định nghĩa kiểu composite trong keyspace. Với:

~~~sql
CREATE TYPE academy.contact_info (
    contact_name text,
    contact_email text
);
~~~

một giá trị UDT có dạng logic:

~~~text
contact_info {
  contact_name  = "Support Team",
  contact_email = "help@example.org"
}
~~~

UDT hữu ích cho một cấu trúc **nhỏ, có ý nghĩa, được dùng cùng nhau**, ví dụ địa chỉ, thông tin liên hệ hoặc một nhóm thông số. Nó không tạo một bảng độc lập, không có primary key riêng và không được truy vấn/join như một entity tách biệt.

### 7.1. Ghi frozen UDT vào static column

Bảng **academy.course_by_org** đã có:

~~~sql
org_contact frozen<contact_info> static
~~~

Câu ghi:

~~~sql
UPDATE academy.course_by_org
SET org_contact = {
    contact_name: 'Support Team',
    contact_email: 'help@example.org'
}
WHERE org_id = 11111111-1111-4111-8111-111111111111;
~~~

Vì **org_contact** là static nên chỉ cần **org_id**. Vì kiểu là **frozen<contact_info>**, thay một email thông thường phải ghi lại **giá trị UDT đầy đủ**, không cập nhật riêng **org_contact.contact_email** ở trường hợp này.

Khi đọc nhiều course trong partition, tất cả có thể trả cùng org_contact theo mức consistency đang dùng. Nếu đầu mối liên hệ thực chất thuộc **từng course**, thì khai báo static là sai mô hình: đặt nó thành cột thường hoặc bảng khác.

### 7.2. UDT non-frozen: cập nhật từng field khi được hỗ trợ

Ví dụ một bảng hồ sơ khác:

~~~sql
CREATE TABLE IF NOT EXISTS academy.user_by_org (
    org_id uuid,
    user_id uuid,
    display_name text,
    contact contact_info,
    PRIMARY KEY ((org_id), user_id)
);
~~~

Với UDT **non-frozen** ở cột **contact**, có thể dùng cú pháp cập nhật field theo CQL/phiên bản hỗ trợ:

~~~sql
UPDATE academy.user_by_org
SET contact.contact_email = 'new@example.org'
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 44444444-4444-4444-8444-444444444444;
~~~

Điều này sửa field trong UDT của **một user row**, không tự làm thay đổi **org_contact** static ở bảng course. Nếu có cùng thông tin được nhân bản ở nhiều bảng, cần cơ chế đồng bộ chủ động.

### 7.3. Frozen UDT và non-frozen UDT: nên chọn thế nào?

| Yêu cầu | Frozen UDT | Non-frozen UDT |
| --- | --- | --- |
| Cấu trúc nhỏ, luôn đọc/ghi cả object | Thường phù hợp | Có thể nhưng không cần thiết |
| Cập nhật một field thường xuyên | Phải ghi lại toàn UDT | Có thể sửa field theo CQL |
| Dùng trong collection phức hợp | Frozen thường giúp biểu diễn nested value phù hợp | Có giới hạn tùy CQL/version |
| Dùng làm thành phần key khi loại dữ liệu được phép | Thường cần frozen | Không dùng tùy tiện non-frozen làm key |
| Schema thay đổi nhiều/khó migration | Cần thận trọng | Cũng cần thận trọng |

**UDT không phải “Java class được lưu trực tiếp”.** Driver phải mã hóa nó theo định nghĩa kiểu CQL của keyspace. Đổi tên Java record không tự đổi schema UDT; đổi schema UDT cũng không tự sửa tất cả serializer hoặc Java mapping.

## 8. Khi nào không nên dùng UDT?

Không dùng UDT nếu thực thể có **định danh, lịch sử, vòng đời hoặc truy vấn riêng**. Ví dụ:

- Một customer có thể có 5.000 địa chỉ, thay đổi và được tra cứu riêng: có thể nên có table **address_by_customer**.
- Khách hàng có nhiều contact với quyền, trạng thái, TTL riêng: không nhét mọi contact vào một UDT lớn.
- Cần phân trang danh sách các permission theo thời gian: table theo partition/clustering phù hợp hơn map/UDT lớn.
- Cần query theo contact_email trên toàn hệ: UDT không tạo secondary index/query engine miễn phí.

UDT thích hợp với **value object** nhỏ; collection thích hợp với **nhóm nhỏ**; static thích hợp với **thuộc tính chung cấp partition**. Cả ba không thay thế việc thiết kế key/table theo truy vấn.

## 9. Java Driver 4.x: dùng kiểu phù hợp với CQL

Với Apache Cassandra Java Driver 4.x (gói **com.datastax.oss.driver.api.core**), ứng dụng tạo **CqlSession** khi khởi động, tái sử dụng trong vòng đời process, rồi đóng khi ứng dụng dừng. Không tạo session mới cho từng câu SELECT hoặc từng row.

| CQL type | Java type thường dùng | API đọc trên Row |
| --- | --- | --- |
| uuid | java.util.UUID | **getUuid(...)** |
| text/varchar | String | **getString(...)** |
| bigint | long/Long | **getLong(...)** hoặc kiểm tra null trước |
| timestamp | java.time.Instant | **getInstant(...)** |
| set<text> | Set<String> | **getSet(name, String.class)** |
| list<text> | List<String> | **getList(name, String.class)** |
| map<text,text> | Map<String,String> | **getMap(name, String.class, String.class)** |
| UDT | UdtValue | **getUdtValue(name)** |

Driver sử dụng **codec registry** để chuyển dữ liệu CQL ↔ Java. Mặc định driver hiểu nhiều kiểu phổ biến; nếu lưu UDT thành class/domain record riêng, cần mapper hoặc codec/mapping riêng và kiểm thử.

### 9.1. Query theo partition và đọc collection

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public final class CourseReader {
    private final CqlSession session;
    private final PreparedStatement readByOrg;

    public CourseReader(CqlSession session) {
        this.session = session;
        this.readByOrg = session.prepare("""
            SELECT course_id, org_name, title,
                   tags, lesson_order, preferences
            FROM academy.course_by_org
            WHERE org_id = ?
            """);
    }

    public void printCourses(UUID orgId) {
        ResultSet rs = session.execute(
            readByOrg.bind(orgId).setPageSize(100)
        );

        for (Row row : rs) {
            UUID courseId = row.getUuid("course_id");
            String orgName = row.getString("org_name");
            String title = row.getString("title");
            Set<String> tags = row.getSet("tags", String.class);
            List<String> lessons =
                row.getList("lesson_order", String.class);
            Map<String, String> preferences =
                row.getMap(
                    "preferences", String.class, String.class);

            System.out.println(
                courseId + " / " + orgName + " / " + title);
            System.out.println("tags=" + tags);
            System.out.println("lessons=" + lessons);
            System.out.println("preferences=" + preferences);
        }
    }
}
~~~

**Lưu ý:**

- **readByOrg** lọc theo partition key; tránh dựa vào **ALLOW FILTERING** để truy vấn tùy ý trên một bảng không phù hợp.
- **setPageSize(100)** là kích thước trang/fetch theo driver, **không giới hạn tổng số row**. For-each có thể tự tải thêm trang khi tiếp tục duyệt.
- Một partition có thể có số khóa học rất lớn; cần **giới hạn số row, deadline và paging ở application layer**, không mở một HTTP request rồi duyệt vô hạn.
- Giá trị **tags/lesson_order/preferences** có thể null nếu cột chưa được ghi; code thực tế phải xử lý null theo contract, không mặc định là collection rỗng.
- **org_name** là static; các row trong cùng partition phản ánh cùng giá trị logic. Nếu partition chỉ có static data mà chưa có course, hãy xử lý **course_id == null** theo yêu cầu nghiệp vụ, không tự tạo một course giả.

### 9.2. Ghi một phần collection với PreparedStatement

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.Set;
import java.util.UUID;

public final class CourseTagWriter {
    private final CqlSession session;
    private final PreparedStatement addTag;

    public CourseTagWriter(CqlSession session) {
        this.session = session;
        this.addTag = session.prepare("""
            UPDATE academy.course_by_org
            SET tags = tags + ?
            WHERE org_id = ? AND course_id = ?
            """);
    }

    public void addTag(
            UUID orgId, UUID courseId, String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("Tag trống");
        }
        session.execute(
            addTag.bind(Set.of(tag), orgId, courseId)
        );
    }
}
~~~

Đây là thao tác cập nhật **set** trong một row, không cần đọc tất cả tag rồi ghi lại set từ Java. Nhưng câu UPDATE của Cassandra có **upsert semantics**: nếu course row chưa tồn tại, một mutation có thể làm xuất hiện row dữ liệu thiếu **title**. Nếu nghiệp vụ đòi “chỉ thêm tag cho course đang tồn tại”, cần cơ chế điều kiện phù hợp hoặc định nghĩa lại ownership/update workflow.

### 9.3. Ghi map entry có PreparedStatement

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement setPreference = session.prepare("""
    UPDATE academy.course_by_org
    SET preferences[?] = ?
    WHERE org_id = ? AND course_id = ?
    """);

session.execute(setPreference.bind(
    "theme", "dark", orgId, courseId));
~~~

Trong fragment này, **session**, **orgId** và **courseId** được cung cấp bởi service/call-site đã xác thực. Chỉ những key preference được phép mới nên được cập nhật; đừng đưa một key/value bất kỳ từ HTTP trực tiếp thành cấu trúc dữ liệu bền vững mà không validate.

## 10. Java Driver 4.x: tạo và đọc UdtValue

Java Driver biểu diễn giá trị UDT bằng **UdtValue**. Cần lấy **UserDefinedType** từ metadata của CqlSession theo keyspace và tên type, rồi tạo giá trị với các field đúng kiểu.

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.type.UserDefinedType;
import java.util.UUID;

public final class OrgContactWriter {
    private final CqlSession session;
    private final UserDefinedType contactType;
    private final PreparedStatement updateContact;

    public OrgContactWriter(CqlSession session) {
        this.session = session;
        this.contactType = session.getMetadata()
            .getKeyspace(CqlIdentifier.fromCql("academy"))
            .flatMap(keyspace -> keyspace.getUserDefinedType(
                CqlIdentifier.fromCql("contact_info")))
            .orElseThrow(() -> new IllegalStateException(
                "Chưa có UDT academy.contact_info"));

        this.updateContact = session.prepare("""
            UPDATE academy.course_by_org
            SET org_contact = ?
            WHERE org_id = ?
            """);
    }

    public void changeContact(
            UUID orgId, String name, String email) {

        UdtValue value = contactType.newValue()
            .setString("contact_name", name)
            .setString("contact_email", email);

        session.execute(updateContact.bind(value, orgId));
    }
}
~~~

**Tại sao không dùng Java record trực tiếp trong bind?** Vì prepared statement yêu cầu kiểu CQL UDT có metadata/codec phù hợp. **UdtValue** là biểu diễn chuẩn do driver cung cấp. Nếu muốn **record Contact(String name, String email)**, hãy viết mapper record ↔ UdtValue hoặc dùng các tiện ích mapper được hỗ trợ bởi phiên bản driver, có test round-trip.

Để đọc giá trị:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.data.UdtValue;

// row đến từ SELECT org_contact theo org_id.
UdtValue value = row.getUdtValue("org_contact");
if (value != null) {
    String name = value.getString("contact_name");
    String email = value.getString("contact_email");
    System.out.println(name + " / " + email);
}
~~~

Không giả định UDT và các field của nó luôn non-null. Trong migration, document/row cũ có thể thiếu contact hoặc một field mới chưa được ghi. Driver sẽ ném lỗi phù hợp nếu kiểu trong codec không khớp schema thực tế.

### 10.1. Viết Java DTO/mapper rõ ràng

~~~java
public record Contact(String name, String email) {}

public final class ContactMapper {
    public static Contact fromUdt(UdtValue value) {
        if (value == null) {
            return null;
        }
        return new Contact(
            value.getString("contact_name"),
            value.getString("contact_email")
        );
    }
}
~~~

Đây là fragment minh họa, cần import **UdtValue** và validate email/null theo nghiệp vụ khi dùng trong project. Tách mapper giúp domain không phải phụ thuộc API của Cassandra và làm rõ ranh giới khi chuyển giữa Cassandra, MongoDB, Redis hoặc Neo4j.

## 11. STATIC, collection và UDT có thể kết hợp, nhưng không phải càng nhiều càng tốt

Quay lại bảng **course_by_org**:

~~~text
Partition org_id = org-A:
  STATIC:
    org_name       = "Academy A"
    org_contact    = frozen<contact_info>("Support", "help@example.org")

  clustering row course-1:
    title          = "Java"
    tags           = {"java", "backend"}
    lesson_order   = ["Intro", "Collections"]
    preferences    = {"language":"vi"}

  clustering row course-2:
    title          = "Cassandra"
    tags           = {"nosql"}
    lesson_order   = ["Partition", "CQL"]
    preferences    = {"visibility":"private"}
~~~

Cấu trúc này hợp lý khi **org_id** có số khóa học vừa phải và hầu hết yêu cầu đọc theo tổ chức. Nhưng có một số dấu hiệu cần mô hình lại:

- **org-A** có quá nhiều khóa học: partition không còn cân bằng, thao tác theo partition quá nặng.
- **lesson_order** dài hàng nghìn bài và thường xuyên reorder: list không còn thích hợp.
- **preferences** có hàng trăm khóa động do người dùng nhập: map dễ trở thành một store schema-less khó kiểm soát.
- **org_contact** thay đổi với nhịp rất khác và cần query toàn hệ thống: có thể cần bảng riêng **org_by_id**.
- Cùng một UDT được nhúng trong nhiều bảng và phải cập nhật đồng loạt: không có trigger transaction liên bảng mặc định.

**Cassandra là hệ lưu dữ liệu được mô hình theo truy vấn**, không phải một hệ thống nested object vô hạn. Collection và UDT tốt nhất dùng cho **value có kích thước kiểm soát được**, gần với một row hoặc partition đang được đọc.

## 12. Cạnh tranh ghi: đừng nhầm “một CQL statement” với điều kiện nghiệp vụ

Ví dụ hai request đều đọc tag set cũ rồi ghi lại **toàn set**:

~~~text
Ban đầu tags = {"java"}

Worker A đọc {"java"}
Worker B đọc {"java"}
Worker A ghi {"java", "cassandra"}
Worker B ghi {"java", "redis"}

Kết quả có thể mất phần thêm của A hoặc B
do cả hai thay toàn giá trị dựa trên state cũ.
~~~

Nếu chỉ muốn thêm tag, phép **tags = tags + {'x'}** trong CQL thường phù hợp hơn đọc-sửa-ghi toàn set. Tuy nhiên, không phải mọi thao tác thành viên đều bảo đảm ngữ nghĩa “có điều kiện khi version đúng”; khi hai writer cùng add/remove một phần tử hoặc ghi timestamp khác nhau, cần xem semantics conflict và consistency.

Đối với **list append**, retry một request sau write timeout có thể tạo trùng phần tử, vì append không nhất thiết idempotent. Đối với update một UDT frozen, hai writer ghi toàn value có thể làm mất trường mà writer khác vừa thay.

### Ba chiến lược xử lý

1. **Chọn thao tác nguyên tử ở độ hạt thích hợp:** cập nhật map key, thêm set member, thay một field non-frozen UDT khi hợp đồng hỗ trợ.
2. **LWT/conditional update** khi cần compare-and-set theo điều kiện được Cassandra hỗ trợ; cần chấp nhận thêm chi phí coordination và kiểm tra **wasApplied()**.
3. **Thiết kế lại bảng/record:** tách mỗi item thành một row có ID/version và key riêng nếu phải chỉnh sửa thường xuyên dưới concurrent writers.

**LWT không phải transaction SQL tổng quát giữa nhiều partition.** Một **BEGIN BATCH** cũng không tự tạo isolation nhiều partition hay bảo toàn mọi business invariant. Xét thao tác nào thật sự cần transaction và nơi dữ liệu nên là source of truth.

## 13. BATCH, timeout và idempotency với collection

Giả sử service cần sửa org_name và thêm tag vào course. Có thể dùng hai statement:

~~~sql
UPDATE academy.course_by_org
SET org_name = 'Academy A Plus'
WHERE org_id = 11111111-1111-4111-8111-111111111111;

UPDATE academy.course_by_org
SET tags = tags + {'updated'}
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Hai statement độc lập **không tạo một transaction Java bao trọn**. Cassandra **BATCH** có semantics riêng và không phải công cụ tăng throughput mặc định. Nếu nghiệp vụ cần cùng quyết định/rollback theo nhiều bước, phải xác định lại ranh giới atomicity, kiểm tra điều kiện và lựa chọn workflow.

| Trường hợp | Retry nên làm gì? |
| --- | --- |
| SELECT theo partition key bị lỗi kết nối tạm thời | Retry có giới hạn, deadline và backoff nếu đọc lại được |
| Ghi static org_name bằng cùng giá trị | Có thể idempotent về value, nhưng cần xét timestamp/concurrent writer |
| Set thêm một phần tử | Tính tập hợp thường không nhân đôi phần tử, nhưng conflict/timestamps vẫn cần xét |
| List append một bài học | Không retry mù sau timeout; có thể thêm trùng |
| Map gán một entry = giá trị cố định | Thường idempotent về value nếu không ghi đè writer khác |
| LWT trả wasApplied=false | Đây là kết quả điều kiện không khớp, không phải timeout cần retry vô hạn |
| Write timeout | Không thể suy rằng mọi replica chưa nhận mutation; cần xem tính idempotent và chính sách driver |

Khi một ghi có thể đã được áp dụng nhưng phản hồi mất, lặp thao tác không idempotent bằng **operationId mới** có thể tạo tác dụng hai lần. Hệ thống cần cơ chế nhận diện request, chống trùng và đối soát theo mức yêu cầu nghiệp vụ.

## 14. Schema evolution cho UDT và collections

Một ưu điểm của UDT là field có tên/kiểu rõ, nhưng **schema của UDT vẫn là schema database**. Khi muốn thêm trường **contact_phone**, có thể cần thao tác ALTER TYPE theo khả năng của Cassandra/version:

~~~sql
ALTER TYPE academy.contact_info
ADD contact_phone text;
~~~

Tuy nhiên, **không nên chạy DDL trực tiếp như một thao tác runtime trong HTTP service**. Cần:

- Lập kế hoạch migration, version tương thích của Java driver/codec và thứ tự rollout các service.
- Kiểm tra dữ liệu cũ có field mới null; không yêu cầu field mới ngay khi reader cũ vẫn chạy.
- Hiểu giới hạn ALTER TYPE của phiên bản Cassandra; một số thao tác drop/rename/change type không linh hoạt như schema Java.
- Với frozen UDT, việc thay đổi schema có thể kéo theo yêu cầu codec, query và rewrite toàn giá trị khi cập nhật.
- Nếu format thay đổi không tương thích, cân nhắc **type mới** hoặc **table mới** thay vì cố mutate kiểu cũ trên production.
- Theo dõi schema agreement và lỗi prepare/codec khi cluster đang nâng cấp.

Collection cũng cần quản lý schema:

| Thay đổi | Nguy cơ | Hướng xử lý |
| --- | --- | --- |
| map<text,text> → map<text,int> | Dữ liệu cũ/codecs không còn tương thích | Table/column mới, backfill có kiểm tra |
| list<text> → set<text> | Mất thứ tự và loại bỏ phần tử trùng | Xác định lại business semantics trước migration |
| frozen<UDT> → non-frozen UDT | Đổi semantics cập nhật và biểu diễn | Kiểm tra tính hỗ trợ/version; migration có kiểm thử |
| tags không giới hạn → bảng tag_by_course | Thay đổi path đọc/ghi và consistency | Chuyển theo batch, dual-read, đối soát |
| Thêm field mới vào UDT | Reader/mapper cũ có thể không biết | Rollout tương thích, default/null handling |
| Đổi static column sang regular | Phạm vi lưu dữ liệu thay đổi | Thiết kế table mới hoặc migration theo partition |

Trong môi trường nhiều hệ NoSQL, cần xem xét dữ liệu cache Redis/projection MongoDB/Neo4j dùng cùng một business ID hoặc thông tin liên hệ; thay đổi UDT Cassandra không tự đồng bộ sang chúng.

## 15. Chỉ mục, phân trang và hạn chế truy vấn collection

Một người mới thường thử:

~~~sql
-- Không phải truy vấn nên giả định Cassandra hỗ trợ hiệu quả:
SELECT * FROM academy.course_by_org
WHERE tags CONTAINS 'java';
~~~

Đây không phải access pattern chính của bảng theo **org_id**. Cassandra không tự cung cấp truy vấn toàn cluster hiệu quả trên mọi collection value; hỗ trợ index/SAI và chi phí phụ thuộc phiên bản, cấu hình, kích thước và pattern. **Không bật ALLOW FILTERING** để che thiết kế không phù hợp với yêu cầu tải cao.

Nếu nghiệp vụ thường cần “liệt kê khóa học mang tag X trong tổ chức Y”, cân nhắc bảng truy vấn riêng:

~~~sql
CREATE TABLE IF NOT EXISTS academy.course_by_org_and_tag (
    org_id uuid,
    tag text,
    course_id uuid,
    title text,
    PRIMARY KEY ((org_id, tag), course_id)
);
~~~

Query:

~~~sql
SELECT course_id, title
FROM academy.course_by_org_and_tag
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND tag = 'java';
~~~

Bảng này có thể cho truy vấn đúng khóa, nhưng nó là **projection/denormalization cần được cập nhật chủ động** khi course hoặc tag đổi. Không có cascade transaction đa bảng mặc định đảm bảo mọi projection luôn nhất quán. Hãy định nghĩa ownership, idempotency, retry/reconciliation và quy mô partition cho table phụ.

**setPageSize** của driver không giới hạn số row của truy vấn. Khi API cần trang 50 course, hãy giới hạn theo contract và dùng paging state với quy tắc bảo vệ token, hoặc keyset theo clustering key nếu phù hợp. Paging state không phải ID đối tượng nghiệp vụ và có thể bị ảnh hưởng bởi query/schema/version; không chuyển raw token không được kiểm chứng vào API một cách tùy tiện.

## 16. Monitoring: làm sao biết mô hình đang lớn quá mức?

| Tín hiệu | Dấu hiệu thiết kế cần xem lại |
| --- | --- |
| Kích thước partition theo org_id | Tenant lớn tạo hot/large partition |
| Số phần tử trong list/set/map | Collection tăng ngoài giới hạn dự tính |
| Latency SELECT theo partition | Query trả nhiều row, page quá lớn hoặc tombstone |
| Tombstone warning/read failure | TTL, xóa/rewrite collection tạo áp lực |
| Write timeout/overloaded | Mutation lớn, replica quá tải hoặc consistency không phù hợp |
| LWT contention và p95/p99 | CAS dày đặc trên cùng một key/partition |
| Error codec/unknown UDT field | Schema mới không tương thích với Java driver/mapper |
| Khối lượng serialization | Frozen UDT/collection quá lớn, ghi toàn value quá thường xuyên |
| Number of partitions/replica imbalance | Key design, data skew, hot tenant |
| Retry rate và unknown write outcome | Ứng dụng đang thử lại mutation không idempotent |

Hãy đo **latency**, **bytes**, **tombstone**, **read/write throughput** và **phân phối partition** dưới tải tương tự production. Một table có vài row trong dev không thể chứng minh collection lớn hoặc static-only partition sẽ vận hành tốt sau nhiều năm dữ liệu.

## 17. Checklist thiết kế trước khi dùng static, collection hoặc UDT

- Phải biết query chính: đọc theo **partition key nào**, lấy bao nhiêu clustering rows?
- Static column có thật sự **chung cho mọi row cùng partition** không?
- Partition có nguy cơ tăng không giới hạn theo một tenant hay không?
- Collection có giới hạn số phần tử, kích thước và tốc độ cập nhật rõ không?
- Có cần **thứ tự** (list), **uniqueness** (set) hay **tra cứu theo khóa con** (map)?
- Frozen hay non-frozen phù hợp với nhu cầu **sửa từng thành phần**?
- UDT là một **value object**, hay thực chất là entity cần table riêng?
- CQL UPDATE có thể **upsert** row không đầy đủ trong luồng nghiệp vụ nào?
- Cần version/LWT hay có thể dùng mutation trực tiếp mà không làm mất cập nhật?
- Retry có an toàn sau timeout không, đặc biệt với list append/counter?
- TTL có làm các cell cùng object hết hạn không đồng nhất hoặc tạo nhiều tombstone không?
- Schema evolution/driver codec có được integration test trước rollout không?
- Index và truy vấn theo tag có thực sự phù hợp key schema và workload?
- Redis/MongoDB/Neo4j projection có cần đồng bộ, đối soát sau cập nhật không?

## 18. Kiểm thử CQL và Java Driver

Unit test mapping có ích để kiểm tra null, validation và conversion, nhưng **không chứng minh** Cassandra thực hiện static, collection mutation, TTL hay paging đúng trên cluster. Cần integration test với một Cassandra instance/cluster phù hợp, có thể dùng Testcontainers trong môi trường phát triển.

| Tình huống | Điều cần chứng minh |
| --- | --- |
| Hai course cùng org_id | Đọc cả hai thấy cùng static org_name |
| Sửa static org_name | Không cần course_id và chỉ ảnh hưởng partition đã chọn |
| Hai org khác nhau | Static không rò sang tenant khác |
| Partition chỉ có static | Reader không tự suy đã có course khi course_id null |
| Set thêm phần tử đã tồn tại | Không có phần tử trùng theo set semantics |
| List append cùng giá trị hai lần | Có thể tồn tại hai vị trí, không suy thành set |
| Map cập nhật một entry | Các entry khác còn nguyên theo semantics mutation |
| Collection frozen | Không cập nhật riêng phần tử như non-frozen |
| UDT frozen | Ghi và đọc toàn value đúng contact_name/contact_email |
| UDT non-frozen | Cập nhật một field mà không xóa field khác |
| PreparedStatement collections | Row.getSet/getList/getMap đúng kiểu Java |
| UdtValue mapping | Khớp type metadata, null và field chưa có |
| UPDATE course không tồn tại | Nhận diện upsert/row thiếu title |
| Nhiều writer cùng sửa state | Tránh lost update nhờ mutation/condition phù hợp |
| TTL ngắn | Giá trị hết hiệu lực, tombstone/compaction không bị hiểu là xóa tức thì |
| Schema migration | Reader cũ/mới có lộ lỗi codec hoặc unknown field không |
| Read pagination | Page size không bị nhầm với LIMIT/tổng row |

### 18.1. Mẫu test hai course chia sẻ static

Một integration test có thể:

1. Tạo **orgId** riêng cho mỗi test, hai **courseId** khác nhau.
2. UPDATE **org_name** theo orgId mà không có courseId.
3. INSERT hai course với đủ khóa và title.
4. SELECT theo orgId, khẳng định có đúng hai **clustering rows** và cùng org_name.
5. Đổi org_name; SELECT lại theo consistency đã định để xác nhận hai course cùng thấy giá trị mới.
6. Tạo course của org khác; đảm bảo org_name không bị ảnh hưởng.
7. Xóa hai course, kiểm tra behavior static-only partition theo contract, rồi dọn dữ liệu test.

Để tránh sai số do trạng thái dữ liệu cũ, dùng ID test riêng, cleanup có phạm vi và đừng chạy integration test làm xóa dữ liệu production.

### 18.2. Mẫu Java assertion cho đọc collection

~~~java
import java.util.Set;
import com.datastax.oss.driver.api.core.cql.Row;

// row được lấy từ integration test đã ghi tags.
Set<String> tags = row.getSet("tags", String.class);
if (tags == null || !tags.contains("cassandra")) {
    throw new AssertionError("Thiếu tag cassandra");
}
~~~

Đây là fragment test đơn giản. Test đầy đủ cần một CqlSession với keyspace/schema đã tạo, setup dữ liệu độc lập, và assert giá trị **list/map/UDT** lẫn semantics null/frozen.

## 19. Những hiểu lầm thường gặp

**“STATIC giống static field của Java, dùng chung toàn bảng.”** Sai. STATIC thuộc **một partition**, phân biệt theo partition key.

**“Một partition có static data thì chắc chắn có ít nhất một row bình thường.”** Sai. Có thể có static-only partition.

**“set<text> giữ thứ tự tag được thêm.”** Sai. Set biểu diễn membership không thứ tự nghiệp vụ.

**“list<text> tự loại trùng và retry append an toàn.”** Sai. List có thể có phần tử trùng; append sau timeout có thể tạo trùng.

**“Map phù hợp lưu mọi loại object JSON lớn.”** Không. Map có kiểu key/value xác định và phải được giữ có kích thước giới hạn; có thể cần table riêng.

**“Frozen nghĩa là không bao giờ được sửa.”** Sai. Có thể thay toàn giá trị, nhưng không cập nhật từng field/entry theo cách non-frozen.

**“UDT tạo bảng riêng với primary key và quan hệ.”** Sai. UDT là kiểu value được nhúng trong cột, không phải table/entity độc lập.

**“Cassandra UPDATE chỉ sửa hàng đã tồn tại.”** Sai. Cassandra có upsert semantics; cần bảo vệ invariant và validation khi cập nhật partial.

**“Batch giúp nhiều mutation thành transaction SQL cách ly đầy đủ.”** Sai. Cassandra BATCH không cung cấp isolation tổng quát nhiều partition theo hợp đồng SQL.

**“Thêm collection vào bảng thì có thể tìm kiếm tự do theo phần tử.”** Không. Truy vấn hiệu quả phụ thuộc partition key, index/SAI và phiên bản; thường nên mô hình bảng theo query.

**“TTL xóa ngay dữ liệu khỏi đĩa.”** Sai. TTL/tombstone/compaction là những bước khác nhau.

## 20. Bài tập tình huống

**Tình huống 1 — Phạm vi STATIC.** Một tổ chức có hai khóa học C1, C2 trong cùng org_id. Nếu **org_name** là static và UPDATE theo org_id, hai query course sẽ thấy giá trị gì? Tổ chức khác có bị đổi không?

**Tình huống 2 — STATIC trên bảng không clustering.** Team muốn tạo table PRIMARY KEY (org_id) và cột **org_name static**. Vì sao mô hình này không phù hợp?

**Tình huống 3 — Static-only partition.** Code SELECT theo org_id và nhận một kết quả có org_name, course_id là null. Có nên đếm đây là một course không?

**Tình huống 4 — Set.** Lưu tag của khóa học bằng set. User thêm tag **java** ba lần. Có nên thấy ba phần tử java trong tập không? Có giữ thứ tự thêm?

**Tình huống 5 — List.** Worker append bài học vào **lesson_order**, server đã ghi nhưng phản hồi bị mất. Service retry mù. Điều gì có thể xảy ra?

**Tình huống 6 — Map.** App chỉ muốn thay **preferences['theme']** và giữ các key khác. Nên dùng một update theo entry hay đọc cả map rồi ghi lại?

**Tình huống 7 — Frozen collection.** Cột **frozen<map<text,text>>** thường được cập nhật từng key theo cú pháp map entry như non-frozen không? Làm thế nào thay nội dung?

**Tình huống 8 — Frozen UDT.** **org_contact** lưu frozen<contact_info>. Service chỉ muốn đổi email. Phải ghi gì và cần phòng mất cập nhật nào?

**Tình huống 9 — Non-frozen UDT.** Cột contact kiểu UDT không frozen ở bảng user_by_org. Có thể cập nhật field contact_email riêng như thế nào?

**Tình huống 10 — CqlSession.** Một service Java tạo CqlSession mới cho mỗi GET /course rồi đóng ngay. Có vấn đề gì về tài nguyên và hiệu năng?

**Tình huống 11 — Row mapping.** Query trả tags là set<text>, preferences là map<text,text>. Java cần những get method và kiểu generic nào?

**Tình huống 12 — Partial update.** Code UPDATE tags cho course_id chưa tồn tại. Cassandra có thể tạo trạng thái gì, và khi nào nguy hiểm?

**Tình huống 13 — TTL.** Hai map entries được ghi với TTL khác nhau. Có được giả định mọi dữ liệu của row hết hạn cùng lúc không?

**Tình huống 14 — Truy vấn tag.** API cần tìm tất cả course gắn tag java cho org-42 mỗi giây. Truy vấn theo org_id và quét mọi set tags có phải cách mở rộng tốt không?

**Tình huống 15 — Schema migration.** UDT contact_info được bổ sung trường phone, trong khi phiên bản Java cũ vẫn chạy. Cần chuẩn bị những gì trước và sau rollout?

**Tình huống 16 — Retry và batching.** Nhóm gói append list cùng UPDATE static trong một CQL BATCH rồi cho rằng retry an toàn và hai thao tác sẽ có isolation như SQL. Phần nào trong nhận định sai?

### Gợi ý trả lời

1. Các course trong cùng partition thấy cùng org_name mới theo semantics đọc/ghi; org khác có partition key khác nên không bị cùng update.
2. STATIC dùng chung giữa các clustering rows; bảng không có clustering column không có phạm vi thích hợp để khai báo STATIC.
3. Không. Đó có thể là static-only partition; course_id null không đại diện cho một khóa học tồn tại.
4. Set có phần tử duy nhất, không lưu thứ tự thêm như list; cùng giá trị chỉ biểu diễn một membership.
5. List có thể chứa phần tử trùng; append không nhất thiết idempotent. Cần operationId/dedup hoặc mô hình bài học thành row có ID ổn định.
6. Ưu tiên CQL update theo map entry để tránh ghi đè các entry khác; vẫn cần kiểm soát concurrent update/authorization.
7. Không. Frozen được xem như một giá trị, cần thay toàn collection bằng giá trị mới; cân nhắc CAS khi có nhiều writer.
8. Ghi lại toàn UDT frozen gồm contact_name và contact_email mới. Nếu hai worker cùng sửa các field khác nhau, ghi whole value từ state cũ có thể làm mất thay đổi; cần version/condition hoặc cấu trúc khác.
9. Với UDT non-frozen được hỗ trợ, dùng **UPDATE ... SET contact.contact_email = ? WHERE org_id=? AND user_id=?**.
10. Tạo session liên tục làm tốn kết nối, metadata/schema discovery và tài nguyên; nên dùng CqlSession dài hạn, prepared statement tái sử dụng, đóng khi ứng dụng dừng.
11. **getSet("tags", String.class)** và **getMap("preferences", String.class, String.class)**; xử lý null nếu cột chưa được ghi.
12. Cassandra UPDATE có upsert semantics, row mới có thể chỉ có tags mà thiếu title/metadata. Cần conditional write hoặc thiết kế luồng create/update rõ.
13. Không. Non-frozen collection/cell có thể có TTL riêng; kiểm tra cách ghi và lifecycle theo từng mutation.
14. Quét hàng nghìn course mỗi giây không phù hợp nếu workload lớn. Cân nhắc bảng **course_by_org_and_tag** với partition key (org_id, tag), cùng sync/reconcile.
15. Lập kế hoạch ALTER TYPE theo version, compatibility của Java codec/mapper, null/default của dữ liệu cũ, schema agreement, tests, rollback và rollout theo thứ tự.
16. BATCH không tạo SQL isolation tổng quát và không khiến list append idempotent sau timeout. Cần phân loại thao tác, deadline và xử lý trùng.

## Ghi nhớ

**STATIC là dữ liệu chung của một partition; set/list/map là collection với semantics cập nhật khác nhau; UDT là một value object có cấu trúc được khai báo trong CQL.** Set phù hợp membership không trùng, list phù hợp thứ tự có giới hạn, map phù hợp key–value nhỏ; **frozen** biến cấu trúc thành đơn vị cập nhật toàn phần, còn non-frozen cho phép các kiểu cập nhật thành phần theo hỗ trợ CQL. Trong Java, dùng **CqlSession**, prepared statements, Row.getSet/getList/getMap và UdtValue theo đúng schema. Không lạm dụng static/collection/UDT để chứa dữ liệu không giới hạn, không nhầm BATCH với transaction SQL, và luôn kiểm thử TTL, tombstone, concurrent writes, idempotency, schema evolution và paging trên Cassandra thật.
