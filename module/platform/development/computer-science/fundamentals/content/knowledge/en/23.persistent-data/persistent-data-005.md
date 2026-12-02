# Mô hình tài liệu, khóa giá trị, đồ thị và nhu cầu truy cập tương ứng

Một hệ thống học tập phải lưu **hồ sơ học viên**, **bài học**, **tiến độ học**, **phiên đăng nhập**, **khóa học có điều kiện tiên quyết** và **quan hệ giữa người học với chủ đề**. Những dữ liệu này không nhất thiết nên được truy cập theo cùng một cách.

- Khi trang khóa học cần hiện toàn bộ tiêu đề, mô tả và một số mục nội dung của một bài, **mô hình tài liệu (document)** có thể thuận tiện vì giữ nhiều trường liên quan trong một đơn vị.
- Khi mỗi request phải tra ngay một phiên đăng nhập qua một chuỗi khóa, **mô hình khóa–giá trị (key–value)** rất phù hợp nếu biết chính xác khóa.
- Khi phải tìm “những bài nào là điều kiện tiên quyết trực tiếp hoặc gián tiếp của bài này?”, **mô hình đồ thị (graph)** diễn tả tự nhiên các đỉnh và quan hệ cần duyệt nhiều bước.

Nhưng đó chỉ là **giả thuyết thiết kế ban đầu**. Việc chọn nơi lưu cần xét cả **kiểu truy vấn**, khối lượng dữ liệu, mức cập nhật, chỉ mục, ràng buộc toàn vẹn, giao dịch, tính bền vững, bảo mật và vận hành. Một mô hình có vẻ “đúng kiểu dữ liệu” vẫn có thể rất kém nếu truy vấn thường gặp không được hỗ trợ hiệu quả.

Bài **“Mô hình tài liệu, khóa giá trị, đồ thị và nhu cầu truy cập tương ứng”**, thuộc chương **Dữ liệu bền vững** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, xây dựng nền tảng khoa học máy tính qua biểu diễn dữ liệu, cấu trúc dữ liệu, thuật toán truy vấn và những đánh đổi lưu trữ. Ta sẽ nối các khái niệm với dịch vụ chạy trên hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế của nền tảng học tập.

**Mục tiêu sau bài học:** Nêu được dữ liệu và thao tác nào hợp với mỗi mô hình; đọc được ví dụ query; phân biệt **khả năng mô tả dữ liệu** với **khả năng truy vấn có hiệu năng**; ước lượng chi phí truy cập; xác định đúng yêu cầu giao dịch/nhất quán; và đề xuất mô hình dựa trên truy vấn thay vì theo tên sản phẩm.

## 1. Dữ liệu bền vững và “mô hình dữ liệu” là gì?

### 1.1. Trạng thái chạy tạm thời khác dữ liệu bền vững

Trong khi chương trình chạy, một list hoặc dict trong RAM lưu trạng thái tạm. Nếu tiến trình kết thúc đột ngột mà dữ liệu chỉ ở RAM, thông tin có thể mất. **Persistent data (dữ liệu bền vững)** là dữ liệu được quản lý nhằm tồn tại qua vòng đời một tiến trình, theo hợp đồng của hệ thống lưu trữ.

Ví dụ:
- Bài học đã xuất bản phải tồn tại sau khi web server restart.
- Kết quả chấm bài cần được ghi nhận và khôi phục sau lỗi.
- Tiến độ học không được mất chỉ vì API worker bị khởi động lại.
- Một cache có thể bị xóa và nạp lại nếu **nguồn sự thật (source of truth)** vẫn còn.

**Lưu vào cơ sở dữ liệu không tự đồng nghĩa không bao giờ mất dữ liệu.** Cam kết bền vững phụ thuộc transaction, acknowledgment, write-ahead logging, replication, backup, storage hardware và cấu hình cụ thể.

### 1.2. Mô hình dữ liệu là cách tổ chức ý nghĩa và phép truy cập

Một **data model** mô tả những loại đối tượng, cấu trúc, quan hệ và thao tác có thể thực hiện trên dữ liệu.

- **Relational:** các bảng, hàng, cột, khóa và quan hệ qua điều kiện JOIN.
- **Document:** tập tài liệu chứa trường và cấu trúc lồng nhau, thường có định danh.
- **Key–value:** ánh xạ từ key duy nhất đến một value, với giao diện truy cập theo key.
- **Graph:** đỉnh, cạnh và thuộc tính, với truy vấn dựa trên đường đi/quan hệ.

Đây là **mô hình logic**, không phải khẳng định dữ liệu trên đĩa luôn được xếp đúng như hình vẽ. Một hệ quản trị có thể dùng B-tree, LSM-tree, hash table, log, page cache hoặc các cấu trúc vật lý khác dưới một mô hình logic.

### 1.3. Logical model, physical storage và access method

Ba khái niệm cần tách:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Mô hình logic | Dữ liệu là đối tượng gì, liên hệ ra sao? | Document có array lessons; graph có cạnh PREREQUISITE |
| Phương pháp truy cập | Truy vấn tìm dữ liệu bằng cách nào? | B-tree index, hash lookup, adjacency index |
| Tổ chức vật lý | Bytes được ghi, nén, phân vùng và phục hồi ra sao? | Storage pages, WAL, replicas, SSTables |

**Không được suy rằng** vì hệ thống gọi là “graph database” thì mọi truy vấn graph đều nhanh, hoặc vì là “key–value” thì mọi thao tác đều chính xác O(1) trong tất cả điều kiện. Hiệu năng phụ thuộc index, triển khai, độ lớn dữ liệu, cache, phân vùng và cách query.

### 1.4. Schema có thể tường minh hoặc linh hoạt

**Schema** nêu các trường và ràng buộc dữ liệu, chẳng hạn mỗi bài học có lesson_id, title và trạng thái xuất bản.

- Với document, schema có thể được kiểm tra ở ứng dụng hoặc database và có thể cho phép nhiều phiên bản cấu trúc cùng tồn tại.
- Với key–value, value có thể là bytes hoặc một cấu trúc dữ liệu; ý nghĩa của nó do hợp đồng quy định.
- Với graph, schema có thể mô tả loại đỉnh/cạnh, nhãn, thuộc tính và các ràng buộc được hỗ trợ.

**Schema linh hoạt không nghĩa “không cần schema”.** Nếu không xác định kiểu, ràng buộc, định danh và cách nâng cấp phiên bản, dữ liệu dễ trở thành khó đọc, khó tìm và khó bảo trì.

### 1.5. Một đối tượng có thể biểu diễn theo nhiều mô hình

Đối tượng học viên với ID U42 có tên hiển thị “An” và đăng ký khóa C7:

**Document:**

~~~json
{
  "_id": "U42",
  "displayName": "An",
  "enrollments": [
    {"courseId": "C7", "status": "active"}
  ]
}
~~~

**Key–value (ý tưởng):**

~~~text
Key: student:U42
Value: {"displayName":"An","enrollments":[{"courseId":"C7","status":"active"}]}
~~~

**Graph:**

~~~text
(:Student {id: "U42", displayName: "An"})
             |
             | ENROLLED_IN {status: "active"}
             v
(:Course {id: "C7"})
~~~

Cả ba đều **biểu diễn được thông tin**, nhưng truy vấn “tìm U42”, “tìm tất cả học viên của C7”, “tìm khóa học bạn bè của U42 theo học” có chi phí và cách triển khai khác nhau.

## 2. Bắt đầu từ nhu cầu truy cập (access patterns), không bắt đầu từ tên DB

### 2.1. Access pattern là gì?

**Access pattern** mô tả một thao tác điển hình:

- **Đầu vào tra cứu:** Có biết key hay chỉ biết điều kiện lọc?
- **Kết quả mong muốn:** Một đối tượng, một trang danh sách hay một đường đi?
- **Tần suất:** Bao nhiêu truy vấn mỗi giây, theo giờ cao điểm?
- **Kích thước:** Một record vài trăm byte hay tập kết quả nhiều MB?
- **Cập nhật:** Bao nhiêu lần ghi, ghi cùng đối tượng hay nhiều đối tượng?
- **Độ trễ:** Có cần 10 ms, 100 ms hay xử lý nền?
- **Nhất quán:** Ngay sau ghi phải thấy dữ liệu mới, hay được phép chậm?
- **Phân quyền:** Ai được xem trường/quan hệ nào?

Bảng ví dụ:

| Truy vấn nghiệp vụ | Đầu vào | Kết quả | Mẫu hình quan trọng |
| --- | --- | --- | --- |
| Lấy phiên đăng nhập | Session token đã xác minh | Trạng thái phiên | Exact-key lookup, TTL |
| Hiển thị bài học | lesson_id | Nội dung bài | Get-by-ID, document projection |
| Liệt kê bài học đã xuất bản | course_id, trạng thái, cursor | Danh sách phân trang | Filter, sort, pagination |
| Xem tiến độ người học | student_id, course_id | Tiến độ | Composite key, atomic update |
| Tìm bài tiên quyết nhiều tầng | lesson_id | Tập đỉnh có thể tới | Graph traversal |
| Gợi ý khóa dựa trên quan hệ | student_id và tập kết nối | Danh sách xếp hạng | Multi-hop traversal + ranking |
| Thống kê lượt học theo tuần | Khoảng thời gian | Aggregate | Scan/aggregation hoặc pipeline phân tích |

**Không chọn một mô hình duy nhất theo câu “dữ liệu đều là JSON”.** JSON là dạng biểu diễn, không tự quyết định cách đặt index, scan, join hay duyệt quan hệ.

### 2.2. Workload đọc nhiều và ghi nhiều khác nhau

Một catalog khóa học có thể **đọc rất nhiều, cập nhật ít**. Một stream sự kiện click có thể **ghi liên tục, ít truy vấn từng event**. Một bảng tồn kho hoặc số suất học có thể **bị cập nhật cạnh tranh** và đòi transaction đúng.

Mô hình phù hợp phụ thuộc:
- Read/write ratio.
- Kích thước mỗi đơn vị.
- Mức độ thay đổi của schema.
- Dữ liệu có cần join sâu không.
- Cần tổng hợp theo thời gian hay truy vấn điểm?
- Mức độ contention vào cùng key/document/node.

Một document lớn chứa nhiều counter thường xuyên cập nhật có thể biến thành **điểm nóng ghi**, dù đọc toàn bộ document rất tiện.

### 2.3. Truy vấn điểm, truy vấn tập và truy vấn đường đi

~~~text
Truy vấn điểm:
  student_id -> một hồ sơ

Truy vấn tập:
  status=published AND category=math
  -> nhiều bài được lọc/sắp xếp/phân trang

Truy vấn đường đi:
  lesson L7 -> prerequisites -> prerequisites -> ...
  -> chuỗi quan hệ nhiều bước
~~~

Ba loại này có thể được hiện thực trong nhiều DB khác nhau. Nhưng **đặc tính truy cập ưu thế** và công cụ lập chỉ mục/traversal ảnh hưởng lớn tới độ đơn giản và hiệu năng.

### 2.4. Viết workload trước khi thiết kế collection/graph/key

Một cách làm:

1. Liệt kê 10–20 query quan trọng nhất.
2. Với mỗi query, ghi điều kiện đầu vào, số bản ghi kỳ vọng, cách sort và giới hạn kết quả.
3. Liệt kê các mutation và transaction nghiệp vụ.
4. Xác định truy vấn không được chậm ở tail latency.
5. Ước lượng tăng trưởng số học viên, bài học, mối quan hệ và request.
6. Chỉ sau đó mô hình hóa document/key/vertex/edge và index.

Những câu hỏi chưa xác định được phải được đánh dấu **giả định**, không ngầm giả định mọi truy vấn đều cần hiệu năng như nhau.

## 3. Mô hình khóa–giá trị: ánh xạ định danh tới nội dung

### 3.1. Khái niệm

Một key–value store quản lý ánh xạ:

\[
K\rightarrow V,
\]

trong đó mỗi key xác định một value theo giao thức store. Những thao tác căn bản thường là:

- **PUT/SET(key, value):** Ghi hoặc thay value.
- **GET(key):** Lấy value của key.
- **DELETE(key):** Xóa key.
- **EXISTS(key):** Kiểm tra key tồn tại.
- **EXPIRE/TTL(key):** Quản lý hạn sử dụng, nếu hệ hỗ trợ.
- **CAS/conditional update:** Cập nhật theo điều kiện phiên bản, nếu hệ hỗ trợ.

**Không phải mọi key–value store đều cung cấp tất cả API này.** Một số hỗ trợ scan theo tiền tố, range, sorted sets, streams hoặc cấu trúc phức tạp; một số chỉ hỗ trợ get/put cơ bản.

### 3.2. Ví dụ định danh phiên

~~~text
Key:
  session:9f3a...           (định danh ngẫu nhiên được cấp đúng cách)

Value:
  {
    "studentId": "U42",
    "scope": ["view_courses"],
    "issuedAt": "2026-11-29T08:00:00Z"
  }

TTL:
  3600 giây
~~~

Key ở đây là **minh họa**, không phải token hợp lệ để dùng thật. Với session bảo mật, nên cân nhắc lưu **bản băm của token bí mật** thay vì lưu raw bearer token ở các nơi không cần, cùng chính sách entropy, vòng đời và thu hồi phiên.

Một request đã có session key nên truy cập theo key là tự nhiên. Hệ không cần đi tìm toàn bộ session có displayName bằng một chuỗi nhất định.

### 3.3. Key là một phần của hợp đồng ứng dụng

Định danh key nên:
- Tránh trùng giữa loại dữ liệu: student:U42, lesson:L10, progress:U42:C7.
- Có namespace/tenant khi cần: tenant:T2:session:S9.
- Giới hạn chiều dài và cách mã hóa.
- Phân biệt phần nào do user cung cấp và phần nào do hệ cấp.
- Xử lý encode/escape nếu ID chứa ký tự phân cách.
- Có chính sách tránh **key collisions** và hot keys.

Một key được ghép từ student_id + course_id cần quy ước rõ để cặp (ab,c) không va chạm với (a,bc). Dùng mã hóa có cấu trúc hoặc escape thay vì nối chuỗi không có dấu phân cách.

### 3.4. Minh họa Redis-like

Các lệnh sau minh họa cú pháp thường gặp ở một key–value store hỗ trợ những kiểu thao tác tương ứng, không phải hướng dẫn triển khai một hệ xác thực hoàn chỉnh:

~~~text
SET progress:U42:C7 '{"completed":12,"total":20}'
GET progress:U42:C7
DEL progress:U42:C7

SET session:S9 '{"studentId":"U42"}' EX 3600
TTL session:S9
~~~

Redis và các sản phẩm cụ thể có phiên bản, cấu hình, cơ chế bền vững và semantic riêng. Không suy rằng mọi DB loại key–value đều hiểu SET ... EX hoặc có cùng cách ghi JSON.

### 3.5. Exact-key lookup mạnh ở điểm nào?

Nếu ứng dụng đã có **chính xác key**, đường truy vấn có thể rất ngắn: tìm vị trí key trong index, lấy value và trả về. Với hash-based index, ta có thể kỳ vọng thời gian tra cứu trung bình gần O(1) **ở tầng thuật toán trong điều kiện thông thường**; với B-tree/LSM và storage tầng dưới, chi phí có thể khác.

Không được nói mọi truy vấn key–value luôn O(1):
- Có thể truy cập đĩa hoặc mạng.
- Value rất lớn tốn thời gian truyền.
- Hash collision, compaction, locking và cache ảnh hưởng.
- Range scan và secondary query có chi phí khác.
- Sharding/cross-region có thêm latency.

**Tối ưu cho lookup theo key** là lợi thế chính, không phải bảo đảm một số nanosecond cố định.

### 3.6. Tìm theo thuộc tính khác key có thể khó

Nếu tất cả học viên được lưu dưới student:<id>, truy vấn “lấy tất cả học viên ở thành phố X” không tự có đường tra cứu hiệu quả nếu **không có secondary index**.

Các lựa chọn:
- Chọn DB có indexing phù hợp.
- Tạo index phụ do ứng dụng quản lý (ví dụ city:X -> tập student IDs).
- Dùng một mô hình/document search riêng.
- Thiết kế một read model được cập nhật đồng bộ hoặc bất đồng bộ.

Tự duy trì index phụ tạo rủi ro **không nhất quán** nếu ghi bản chính thành công mà ghi index phụ thất bại. Cần transaction, atomic batch hoặc giao thức repair phù hợp.

## 4. Thiết kế key–value theo truy cập: phiên, bộ đếm, cache và idempotency

### 4.1. Phiên đăng nhập và hạn sử dụng

Một session có thể được tra qua key khó đoán. Các yêu cầu thường gồm:
- GET chính xác session key.
- TTL tự hết hạn theo chính sách.
- Thu hồi session khi đăng xuất hoặc phát hiện rủi ro.
- Quyền truy cập được kiểm tra ở mỗi request.
- Không lưu token nhạy cảm ở dạng dễ lộ trong log.
- Nếu store lỗi thì hệ thống phải có chính sách **fail closed/fail open** phù hợp loại chức năng, không tự cho qua xác thực.

Một TTL không đảm bảo dữ liệu bị xóa khỏi mọi bản sao đúng vào cùng mili-giây, hay client lập tức nhận ra quyền đã bị thu hồi. Cần phân biệt **hết hạn logic, xóa vật lý và bộ nhớ đệm**.

### 4.2. Cache-aside: cache không phải nguồn sự thật

Mô hình phổ biến:

~~~text
GET course:C7
     |
     v
Cache có value?
   /        \
 có        không
 |           |
 v           v
Trả        Query database gốc
cache         |
              v
         Lưu vào cache với TTL
              |
              v
            Trả dữ liệu
~~~

Ví dụ pseudocode:

~~~python
def get_course(course_id, cache, database):
    key = "course:" + str(course_id)

    cached = cache.get(key)
    if cached is not None:
        return cached

    course = database.get_course(course_id)
    if course is None:
        return None

    cache.set(key, course, ttl_seconds=60)
    return course
~~~

API get/set là **giao diện khái niệm**; không phải mọi cache cùng chữ ký hàm. Phân biệt cache miss với cached value bằng None nếu None có thể là dữ liệu hợp lệ; trong thực tế nên có sentinel hoặc encoding kết quả.

Các rủi ro:
- **Stale cache:** DB gốc đổi nhưng cache chưa hết TTL.
- **Cache stampede:** nhiều request cùng cache miss, cùng đổ vào DB.
- **Cache penetration:** key không tồn tại bị truy vấn lặp.
- **Hot key:** một key rất phổ biến làm nghẽn một node cache.
- **Eviction:** cache có thể xóa sớm khi áp lực RAM.

Không viết logic nghiệp vụ theo giả định cache luôn đầy đủ và bền vững.

### 4.3. Bộ đếm và cập nhật nguyên tử

Giả sử 20 request đồng thời tăng lượt xem của một bài. Mẫu dễ sai:

~~~text
v = GET viewCount:L10
SET viewCount:L10 = v + 1
~~~

Hai request cùng đọc v=10, cùng ghi 11 gây **lost update**. Nếu key–value store có atomic increment phù hợp, nên dùng thao tác nguyên tử tương ứng:

~~~text
INCR viewCount:L10
~~~

Nhưng một atomic increment trên **một key** không tự biến ba cập nhật khác nhau thành transaction all-or-nothing. Cần biết **phạm vi atomicity** của store và hình thức cập nhật.

### 4.4. Idempotency key cho request có tác dụng phụ

Một API tạo đơn hàng hoặc gửi bài có thể được client retry sau timeout. Nếu cùng request chạy hai lần, hệ có thể tạo hai bản ghi hoặc chấm bài hai lần.

Một mẫu logic:

~~~text
Idempotency key: request:K239

Lần đầu:
  kiểm tra chưa xử lý
  ghi nhận quyền xử lý K239 theo cơ chế nguyên tử
  thực hiện tác vụ
  ghi kết quả/trạng thái có thể truy vấn lại

Lần retry:
  thấy K239 đã xử lý hoặc đang xử lý
  trả kết quả đã lưu hoặc trạng thái phù hợp
~~~

Nếu chỉ dùng SETNX để giữ một key tạm rồi gọi hệ ngoài, crash sau khi hệ ngoài hoàn tất vẫn tạo trạng thái khó xác định. **Idempotency end-to-end** cần gắn key với **kết quả nghiệp vụ và nguồn sự thật** theo một giao thức đủ bền; khóa tạm thời một mình không bảo đảm exactly-once.

### 4.5. Rate limiting và giới hạn

Một key–value store có thể lưu:
- Số request trong cửa sổ thời gian.
- Token bucket state.
- Số tác vụ đang chạy.
- Dấu thời gian lần hoạt động.

Ví dụ tưởng tượng:

~~~text
rate:user:U42:minute:2026-11-29T08:31
  -> 37
~~~

Nếu hệ có nhiều process, rate limiter dùng store chung giúp giới hạn theo cùng key hơn so với mỗi process đếm riêng. Tuy nhiên phải xét đồng bộ thời gian, tính nguyên tử, TTL, retry, sự cố store và chính sách nếu không truy cập được store.

**Không suy rằng một phép GET rồi SET là atomic.** Nếu giới hạn quan trọng, cần thao tác điều kiện/atomic của store hoặc logic giao dịch tương ứng.

### 4.6. Key–value store có luôn tồn tại qua crash?

Không. Có sản phẩm chỉ hoạt động như cache trong RAM, có sản phẩm hỗ trợ log/snapshot/persistence, có cấu hình không ghi bền sau mỗi lệnh. Một key–value store chỉ là **mô hình dữ liệu/giao diện**, không phải lời hứa về durability.

Khi lưu dữ liệu quan trọng cần biết:
- Acknowledgment có nghĩa đã ở RAM, WAL hay đã fsync?
- Có replica không và bao nhiêu replica đã nhận?
- Recovery sau mất điện có thể mất cửa sổ ghi nào?
- Có backup/restore và thử restore không?
- Có chính sách chống xóa nhầm hoặc hết hạn nhầm không?

### 4.7. Phân biệt key–value với key bên trong document

Document DB thường cũng có primary key như _id. Điều đó không tự biến toàn bộ mô hình document thành key–value đơn giản: document có thể có **secondary indexes, lọc trường lồng nhau, aggregate, projection** và cập nhật theo field.

Ngược lại, một key–value store có cấu trúc hash hoặc sorted set cũng có thể hỗ trợ truy vấn giàu hơn GET cơ bản. **Phân loại là để hiểu mẫu truy cập nổi bật**, không phải hàng rào tuyệt đối giữa tên sản phẩm.

## 5. Mô hình tài liệu: tập trường và cấu trúc lồng nhau

### 5.1. Document là gì?

Một **document** là một đơn vị dữ liệu gồm những field và giá trị, có thể chứa nested objects hoặc arrays. Các dạng biểu diễn phổ biến có JSON-like structure, BSON hoặc định dạng nhị phân khác theo sản phẩm.

Ví dụ một tài liệu bài học:

~~~json
{
  "_id": "L10",
  "courseId": "C7",
  "title": "Đồ thị cơ bản",
  "status": "published",
  "durationMinutes": 35,
  "tags": ["graph", "algorithm"],
  "author": {
    "id": "U9",
    "displayName": "Giảng viên Minh"
  },
  "resources": [
    {"type": "video", "url": "/videos/L10"},
    {"type": "article", "url": "/articles/L10"}
  ],
  "updatedAt": "2026-11-29T09:00:00Z",
  "schemaVersion": 2
}
~~~

Điểm mạnh trực quan: trang bài học có thể cần title, status, tags, author preview và resources cùng lúc. Một document có thể **đóng gói một cụm trường được đọc chung**.

### 5.2. Document không đồng nghĩa JSON file trên đĩa

JSON là một **cú pháp biểu diễn dữ liệu**; một document database là **hệ quản lý lưu trữ, truy vấn, index, cập nhật, quyền và bền vững** theo giao diện của nó.

Một JSON object ghi vào file không tự có index, transaction, replica hoặc query planner. Ngược lại một DB có thể lưu document dưới định dạng nhị phân, không ghi JSON văn bản nguyên xi.

### 5.3. Tính linh hoạt của cấu trúc

Hai document trong cùng một collection có thể khác số trường:

~~~json
{"_id":"L10","title":"Đồ thị cơ bản","durationMinutes":35}
~~~

~~~json
{"_id":"L11","title":"BFS và DFS","quizId":"Q42","difficulty":"medium"}
~~~

Linh hoạt này hữu ích khi:
- Các loại bài học có metadata khác nhau.
- Schema đang phát triển.
- Có nested attributes tùy loại resource.
- Một số trường là optional.

Nhưng cần quy định:
- Trường nào bắt buộc?
- Trường nào nullable, trường nào không có?
- Kiểu dữ liệu được phép?
- Trạng thái nào hợp lệ?
- Cách ứng dụng đọc các phiên bản cũ?
- Có validator/index/constraint tương ứng không?

Schema không chặt ở database **đẩy trách nhiệm hợp đồng sang ứng dụng**, không xóa trách nhiệm.

### 5.4. Tập hợp tài liệu và định danh

Trong mô hình document, **collection** thường chứa nhiều document. Mỗi document có **document ID**, dùng lookup trực tiếp.

~~~text
Collection: lessons

  L10 -> {title, courseId, tags, resources, ...}
  L11 -> {title, courseId, quizId, ...}
  L12 -> {title, courseId, prerequisites, ...}
~~~

Một document ID không tự định nghĩa khóa nghiệp vụ toàn hệ. Ví dụ courseCode có thể cần unique constraint riêng, còn lesson_id là định danh kỹ thuật. Khi chạy multi-tenant, cần rõ ID là globally unique hay unique trong tenant.

### 5.5. Truy vấn theo field và projection

Một document DB phù hợp có thể hỗ trợ:

~~~javascript
// Cú pháp MongoDB-like, minh họa ý tưởng; yêu cầu collection/index tương ứng.
db.lessons.find(
  {courseId: "C7", status: "published"},
  {title: 1, durationMinutes: 1, _id: 1}
)
~~~

**Filter** chọn document theo điều kiện. **Projection** chỉ lấy trường cần, giảm kích thước payload nếu database và driver hỗ trợ.

Không phải mọi document store đều dùng ngôn ngữ query này. Ví dụ chỉ nhằm cho thấy tài liệu có thể tra theo **field**, không chỉ bằng ID.

### 5.6. Nested field và array

Một bài học có thể có tags là array và resources là array đối tượng. Một số document DB hỗ trợ index/truy vấn với nested field và array.

~~~javascript
db.lessons.find({"author.id": "U9"})
~~~

Cần hiểu semantics của query trên array, index multikey và nhiều điều kiện. Nếu một array có nhiều object, hai predicate độc lập có thể khớp trên **hai phần tử khác nhau** nếu query không chỉ định phải cùng một phần tử theo ngôn ngữ DB.

Đối với các ràng buộc nghiệp vụ cần khớp cùng object trong array, phải dùng **cú pháp query có ngữ nghĩa đúng**, không chỉ ghép hai tên trường lại.

### 5.7. Một document có thể là ranh giới atomicity thuận tiện

Nhiều document DB hỗ trợ atomic update **trong phạm vi một document**. Ví dụ sửa cả status và updatedAt trong một lần update có thể được bảo đảm nguyên tử ở mức document theo hợp đồng sản phẩm.

Nhưng:
- Không tự chứng minh atomicity cho **nhiều document**.
- Không tự bảo đảm transaction xuyên các collection.
- Không tự bảo đảm durability qua mất điện với mọi cấu hình write acknowledgment.
- Không tự bảo đảm application-level invariant nếu hai tác vụ cập nhật dựa trên dữ liệu cũ.

Vì vậy chọn document boundary có thể ảnh hưởng cách ta giữ **bất biến nghiệp vụ**.

## 6. Embed hay reference: lựa chọn trọng tâm của document modeling

### 6.1. Embed khi đọc cùng nhau và vòng đời gắn bó

Nếu một bài học có một số resource nhỏ và gần như luôn hiển thị cùng bài, có thể nhúng:

~~~json
{
  "_id": "L10",
  "title": "Cơ sở dữ liệu",
  "resources": [
    {"id": "R1", "kind": "pdf", "label": "Tài liệu đọc"},
    {"id": "R2", "kind": "video", "label": "Video giới thiệu"}
  ]
}
~~~

**Ưu điểm:**
- Lấy một document có thể trả phần dữ liệu liên quan.
- Giảm số round-trip/lookup nếu UI thường cần tất cả.
- Dễ cập nhật nguyên tử một cụm trường khi DB hỗ trợ.

**Chi phí:**
- Document lớn hơn.
- Mỗi cập nhật vào array có thể đụng tới một đơn vị dữ liệu lớn hoặc tạo contention.
- Dữ liệu nhúng có thể bị trùng ở nhiều document.
- Array tăng không giới hạn gây giới hạn kích thước document và query.

### 6.2. Reference khi thực thể độc lập hoặc quan hệ nhiều–nhiều

Giả sử một giảng viên U9 có thể dạy hàng trăm khóa. Nếu nhúng toàn bộ hồ sơ giảng viên vào mỗi khóa, đổi ảnh đại diện có thể cần sửa rất nhiều document.

Một thiết kế tham chiếu:

~~~json
{
  "_id": "L10",
  "title": "Đồ thị cơ bản",
  "authorId": "U9"
}
~~~

Tài liệu giảng viên riêng:

~~~json
{
  "_id": "U9",
  "displayName": "Giảng viên Minh",
  "avatarUrl": "/avatars/U9.png"
}
~~~

UI có thể cần **hai truy vấn hoặc cơ chế lookup/join/caching** để lấy author name. Đổi lại, mỗi thuộc tính có một nơi có thẩm quyền.

**Trade-off:** Tham chiếu giúp tránh lặp nhưng có thể tăng số lookup; embed giảm lookup nhưng tăng duplication/update cost.

### 6.3. Cardinality là yếu tố quyết định

Ba loại quan hệ:
- **Một–một**: một bài học có một cài đặt hiển thị gắn chặt.
- **Một–ít**: một bài học có vài resource cố định.
- **Một–nhiều không giới hạn**: một khóa có hàng triệu lượt xem/sự kiện.
- **Nhiều–nhiều**: người học đăng ký nhiều khóa và mỗi khóa có nhiều người học.

Một document chứa một array **tăng vô hạn** như danh sách toàn bộ lượt xem của một khóa có thể là thiết kế kém, dù ban đầu dễ viết.

Nếu một relation có thể tăng hàng triệu cạnh hoặc record, cần thiết kế collection/record riêng, phân vùng hoặc mô hình khác.

### 6.4. Dữ liệu đổi tần suất khác nhau

Nếu tên tác giả ít đổi, một snapshot displayName nhúng trong bài học có thể là **denormalization có chủ đích** nhằm tối ưu đọc. Nhưng phải định nghĩa:
- Tên nhúng có phải lịch sử tại lúc xuất bản?
- Hay phải cập nhật ngay khi profile đổi?
- Có job đồng bộ hóa hay version không?
- Người dùng có chấp nhận dữ liệu chậm cập nhật không?

Denormalization không tự sai; **sai là không xác định semantics của dữ liệu bị sao chép**.

### 6.5. Vấn đề cập nhật đồng thời vào một document lớn

Giả sử mỗi học viên cập nhật tiến độ của mình trong array progress của **một document khóa học** chứa toàn bộ học viên. Với hàng nghìn update/giây, document ấy trở thành **write hotspot**.

Thiết kế tốt hơn có thể tách:
- Một document khóa học cho metadata tương đối tĩnh.
- Một document progress theo (student_id, course_id).
- Hoặc những record chuyên dụng phù hợp truy vấn/transaction.

**Biên document tốt thường bám theo một đơn vị đọc/ghi và thay đổi cùng nhau**, không phải chỉ theo quan hệ “đều thuộc khóa học”.

### 6.6. Anti-pattern: một document cho toàn bộ ứng dụng

~~~json
{
  "_id": "all-data",
  "students": [ "... hàng triệu học viên ..." ],
  "courses": [ "... hàng triệu khóa ..." ],
  "events": [ "... hàng tỷ sự kiện ..." ]
}
~~~

Thiết kế này không thực tế vì giới hạn kích thước, contention, memory pressure, khó index, update và phân quyền. **Document không phải giấy phép để nhúng mọi dữ liệu liên quan ngữ nghĩa vào một đơn vị vô hạn.**

### 6.7. Câu hỏi để quyết định embed hay reference

1. Hai đối tượng có luôn được đọc cùng nhau không?
2. Một đối tượng có được nhiều bản ghi khác tham chiếu không?
3. Kích thước quan hệ tăng có giới hạn dự đoán được không?
4. Thành phần con có vòng đời độc lập không?
5. Có cần giao dịch cập nhật cùng lúc không?
6. Có chấp nhận dữ liệu nhúng chậm cập nhật không?
7. Có cần query riêng trực tiếp vào đối tượng con không?
8. Tần suất ghi vào cùng document có tạo hotspot không?

Không có quy tắc “luôn embed” hoặc “luôn reference”. Phải nhìn **workload** và hợp đồng tính đúng.

## 7. Chỉ mục và truy vấn trên mô hình tài liệu

### 7.1. Không có index phù hợp có thể phải quét nhiều document

Một query lấy bài học đã xuất bản của khóa C7:

~~~javascript
db.lessons.find(
  {courseId: "C7", status: "published"}
)
~~~

Nếu collection có hàng triệu document và không có index hỗ trợ, database có thể phải **kiểm tra một lượng lớn document**. Điều này không có nghĩa document model thiếu khả năng filter, mà chỉ là **mẫu truy cập chưa được tối ưu**.

Một chỉ mục phù hợp có thể bắt đầu bằng (courseId, status), tùy đặc điểm truy vấn và planner.

~~~javascript
// MongoDB-like minh họa:
db.lessons.createIndex({courseId: 1, status: 1})
~~~

**Không áp một index tối ưu cho mọi trường hợp.** Nếu thường sort theo publishedAt, query shape và thứ tự trường trong compound index cần xem lại.

### 7.2. Composite index và tiền tố

Một index gồm (courseId, status, updatedAt) có thứ tự trường cụ thể. Trong nhiều hệ B-tree, nó phù hợp với một số truy vấn dùng **leftmost prefix**, nhưng khả năng sử dụng để lọc/sort phụ thuộc các điều kiện equality, range, sort và planner.

Ví dụ access pattern:

~~~text
Filter: courseId = C7
        status = published
Sort:   updatedAt DESC
Limit:  20
~~~

Một index phù hợp có thể giúp lấy một trang bài học mới cập nhật mà không cần scan toàn bộ collection rồi sort một tập lớn. Nhưng phải xem **EXPLAIN/query plan**, độ chọn lọc và dữ liệu thật.

### 7.3. Index giảm chi phí đọc nhưng tăng chi phí ghi

Mỗi khi update một field được index, database có thể phải cập nhật index. Nhiều index có thể:
- Tăng dung lượng lưu trữ.
- Tăng chi phí ghi và compaction/page maintenance.
- Tốn RAM cho cache index.
- Làm insert/update/delete phức tạp hơn.
- Tạo tác động với replica/backup theo sản phẩm.

**Không tạo index cho mọi field** chỉ vì có thể. Thiết kế index bắt đầu từ **những query quan trọng và có tần suất/chi phí đáng kể**.

### 7.4. Projection và kích thước dữ liệu

Nếu document bài học chứa nội dung Markdown 2 MB nhưng trang catalog chỉ cần title và duration, một projection có thể giảm bytes trả cho ứng dụng:

~~~javascript
db.lessons.find(
  {status: "published"},
  {title: 1, durationMinutes: 1}
)
~~~

Query vẫn có thể cần đọc những page dữ liệu theo implementation; không được khẳng định projection luôn tránh toàn bộ I/O vật lý. Nhưng giảm response size, serialization và memory ở ứng dụng có thể có lợi.

### 7.5. Pagination với offset và cursor

Một API liệt kê 20 bài mỗi trang có thể dùng:
- Offset: skip N records rồi lấy limit.
- Cursor/keyset: ghi nhớ khóa sort cuối của trang trước, tiếp tục sau khóa đó.

Offset lớn có thể đắt khi phải bỏ qua nhiều record, và dữ liệu được thêm/xóa giữa các lần đọc có thể khiến kết quả trùng/thiếu. Cursor/keyset thường hữu ích nếu sort order ổn định và index hỗ trợ.

Ví dụ keyset logic:

~~~text
Sort key:
  (publishedAt DESC, lessonId DESC)

Page 1:
  lấy 20 record đầu

Cursor:
  cặp (publishedAt, lessonId) của record cuối

Page 2:
  lấy record nằm phía sau cursor theo cùng thứ tự
~~~

Thêm **tie-breaker duy nhất** như lessonId giúp thứ tự ổn định khi nhiều bài có cùng timestamp. Với cập nhật dữ liệu trong lúc phân trang, cần định nghĩa snapshot semantics nếu tính nhất quán toàn danh sách rất quan trọng.

### 7.6. Full-text search không phải query equality thông thường

Tìm “bài nào nói về shortest path” có thể cần:
- Full-text index.
- Tokenization/ngôn ngữ.
- Xử lý dấu tiếng Việt, stemming hoặc analyzer.
- Ranking, typo tolerance.
- Bộ lọc quyền và trạng thái xuất bản.

Một truy vấn regex không neo trên field nội dung dài có thể rất tốn tài nguyên. Nếu nhu cầu tìm kiếm phức tạp, có thể cần **search index chuyên dụng**, kể cả khi dữ liệu gốc lưu dưới document.

### 7.7. Truy vấn array và chi phí

Nếu mỗi document có array tags nhỏ, index theo tag có thể hữu ích. Nhưng nếu mỗi document có array hàng trăm nghìn phần tử, index expansion và kích thước document có thể gây chi phí lớn.

Đừng nhúng danh sách **mọi người đã xem** một bài vào một document bài học chỉ để có thể hỏi “ai đã xem”. Quan hệ cardinality lớn và quyền riêng tư có thể khiến thiết kế chuyên dụng phù hợp hơn.

### 7.8. Quan sát query plan

Trong nhiều DB, một query explain có thể cho biết:
- Có dùng index không?
- Số key/document được xem xét.
- Số kết quả thực trả.
- Có sort hoặc filter sau khi đọc index không?
- Chi phí/độ trễ ước lượng và thực tế.
- Có network scatter giữa shard không?

Không so sánh index chỉ bằng lý thuyết O(log n); cần xem **query plan, dữ liệu, phân phối giá trị và độ dài kết quả**.

## 8. Cập nhật document và toàn vẹn dữ liệu

### 8.1. Atomic update khác read–modify–write thủ công

Hai worker đọc tiến độ U42:C7:

~~~text
Worker A đọc completed = 12
Worker B đọc completed = 12

A tính 13 và ghi 13
B tính 13 và ghi 13
~~~

Một lần tăng đã bị mất nếu ý định là hai bài hoàn thành khác nhau. Nếu database hỗ trợ **atomic increment hoặc conditional update** theo document, có thể sử dụng để tránh mẫu read–modify–write không đồng bộ.

~~~javascript
// MongoDB-like, minh họa thao tác tăng một field:
db.progress.updateOne(
  {_id: "U42:C7"},
  {$inc: {completedCount: 1}}
)
~~~

Tuy nhiên không thể chỉ dùng counter nếu event hoàn thành có thể gửi lặp. Nếu yêu cầu **mỗi lesson chỉ tính một lần**, phải có ràng buộc duy nhất cho (student_id, lesson_id), kiểm tra trạng thái và quy tắc transaction/idempotency thích hợp.

### 8.2. Ghi nhiều document và transaction

Một yêu cầu có thể:
1. Tạo submission.
2. Trừ lượt nộp còn lại.
3. Thêm job chấm bài.
4. Ghi audit log.

Nếu chỉ thao tác từng document độc lập mà không có transaction/compensation, một bước thất bại giữa chừng để lại trạng thái dở dang.

Một số document DB hỗ trợ **multi-document transactions** theo phiên bản/cấu hình. Nhưng cần hiểu:
- Phạm vi atomicity.
- Isolation level.
- Giới hạn thời gian/kích thước transaction.
- Retry conflict.
- Write concern và durability.
- Tác dụng bên ngoài (gửi email/message) không tự nằm trong DB transaction.

**Không đánh đồng “NoSQL” với “không hỗ trợ transaction”.** Khả năng transaction khác nhau giữa các sản phẩm và cấu hình.

### 8.3. Referential integrity khi dùng reference

Nếu lesson.authorId = U9 nhưng author U9 đã bị xóa, ứng dụng có thể gặp **dangling reference** nếu hệ không có ràng buộc/cascade phù hợp.

Các phương án:
- Cấm xóa author khi còn lesson.
- Soft-delete và giữ hồ sơ tối thiểu.
- Dùng transaction cập nhật reference cùng lúc.
- Background job đối soát tham chiếu.
- Thiết kế document chứa snapshot tác giả có chủ đích.

Không nên giả định document DB tự có **foreign key constraint** chỉ vì có trường tên authorId.

### 8.4. Unique constraint và idempotency

Dữ liệu tiến độ hoàn thành mỗi bài có thể cần duy nhất một record theo cặp:

\[
(studentId,lessonId).
\]

Nếu hai request đồng thời insert cùng cặp, kiểm tra “record chưa tồn tại” rồi mới insert **không đủ** vì race. Dùng **unique index/constraint** ở DB nếu hỗ trợ và xử lý duplicate-key result theo nghiệp vụ.

Tính đúng cần được thực thi ở **nguồn dữ liệu có thẩm quyền**, không chỉ ở tầng web process vốn có thể có nhiều instance.

### 8.5. Trạng thái phiên bản và optimistic concurrency

Một document có field version:

~~~json
{
  "_id": "progress:U42:C7",
  "completedCount": 12,
  "version": 7
}
~~~

Một cập nhật theo **compare-and-swap** có thể yêu cầu version vẫn bằng 7, rồi tăng version. Nếu một worker khác đã cập nhật trước, cập nhật hiện tại thất bại và phải đọc lại/giải quyết xung đột.

Đây là **optimistic concurrency control**, hữu ích khi contention vừa phải. Không đảm bảo mỗi phép đọc trong API là snapshot nhất quán nếu cần kết hợp nhiều document.

### 8.6. Dữ liệu lịch sử và sự kiện

Đối với một hệ thống học tập, có sự khác biệt giữa:
- **Current state:** Tiến độ hiện tại 12/20 bài.
- **Event history:** Bài L10 được hoàn thành lúc nào, từ thiết bị nào, có bị sửa lại không?

Một document hiện tại rất thuận tiện để hiển thị, nhưng không tự thay thế **audit log** đáng tin. Nếu cần truy vết, phải định nghĩa lịch sử, quyền xem, retention, cơ chế ghi sự kiện và xử lý trùng lặp.

## 9. Mô hình đồ thị: đỉnh, cạnh và thuộc tính

### 9.1. Graph là gì?

Một đồ thị thường được mô hình hóa là:

\[
G=(V,E),
\]

trong đó V là tập **đỉnh (vertices/nodes)** và E là tập **cạnh (edges/relationships)**.

Trong một **property graph**, đỉnh và cạnh có thể có:
- Nhãn hoặc loại.
- Thuộc tính key–value.
- Hướng.
- Định danh.
- Những ràng buộc theo schema được hỗ trợ.

Ví dụ:

~~~text
(:Student {id:"U42"})
       |
       | ENROLLED_IN {since:"2026-09"}
       v
(:Course {id:"C7"})
       |
       | CONTAINS
       v
(:Lesson {id:"L10"})
       |
       | REQUIRES
       v
(:Lesson {id:"L03"})
~~~

Câu hỏi “những bài cần học trước L10” liên quan trực tiếp tới **các cạnh REQUIRES**, không chỉ thuộc tính của một document.

### 9.2. Mô hình property graph và RDF khác nhau

Hai họ mô hình đồ thị được sử dụng:
- **Labeled property graph:** node/edge có nhãn, thuộc tính; query thường xoay quanh pattern và traversal.
- **RDF:** biểu diễn sự kiện bằng triples chủ thể–vị từ–đối tượng, có hệ ngữ nghĩa và giao diện query như SPARQL trong hệ phù hợp.

Không nên giả định mọi graph database dùng cùng kiểu node, cú pháp Cypher, RDF hoặc schema. Bài dùng property graph làm ví dụ dễ tiếp cận.

### 9.3. Đỉnh đại diện cho cái gì?

Một mô hình tốt cần định nghĩa identity:

~~~text
Student {id}
Course  {id}
Lesson  {id}
Topic   {id}
~~~

Không tạo hai node Lesson cho cùng lesson_id chỉ vì nó xuất hiện trong hai khóa học nếu miền nghiệp vụ xác định chúng là **cùng một bài**. Ngược lại, nếu mỗi khóa có phiên bản bài riêng thì cần identity bao gồm course/version theo hợp đồng.

**Định danh bền vững và uniqueness** là nền tảng của query graph, không phải chi tiết có thể bỏ qua.

### 9.4. Cạnh diễn tả quan hệ có hướng

Ví dụ:

~~~text
L10 --REQUIRES--> L03
~~~

Ta quy ước nghĩa là **L10 yêu cầu hoàn thành L03 trước**. Hướng mũi tên rất quan trọng; tìm prerequisites của L10 sẽ đi theo cạnh REQUIRES từ L10, còn tìm các bài phụ thuộc vào L03 sẽ đi **chiều ngược**.

Không nên chỉ viết “có liên hệ” mà bỏ qua chiều và nghĩa. Nếu một quan hệ có tính đối xứng như FRIENDS_WITH, vẫn phải định nghĩa cách lưu và truy vấn, tránh tạo cạnh trùng vô tình.

### 9.5. Cạnh có thể có thuộc tính

Quan hệ đăng ký khóa:

~~~text
U42 --ENROLLED_IN {joinedAt:"2026-09-01", status:"active"}--> C7
~~~

Thông tin joinedAt/status có thể thuộc chính **quan hệ giữa U42 và C7**, không thuộc chỉ riêng student hoặc course. Nhưng nếu enrollment có nghiệp vụ phức tạp (thanh toán, version, trạng thái nhiều bước), có thể phù hợp mô hình hóa nó thành một **node/entity riêng** hoặc record trong DB khác.

### 9.6. Đồ thị có thể có chu trình

Ví dụ:

~~~text
L10 REQUIRES L03
L03 REQUIRES L05
L05 REQUIRES L10
~~~

Đây là một **chu trình** và có thể làm lộ lỗi dữ liệu trong một hệ điều kiện tiên quyết vốn cần không có cycle.

Nếu domain yêu cầu DAG (directed acyclic graph), hệ phải kiểm tra hoặc có quy trình ngăn thêm cạnh tạo chu trình. **Graph DB không tự cấm cycle** chỉ vì ứng dụng gọi quan hệ là prerequisite.

### 9.7. Mức độ kết nối (degree)

Với đỉnh v:
- **Out-degree:** số cạnh có hướng đi ra.
- **In-degree:** số cạnh có hướng đi vào.

Một Lesson phổ biến có thể được hàng trăm nghìn người học liên kết tới, tạo **supernode/high-degree vertex**. Truy vấn duyệt tất cả hàng xóm có thể rất tốn, dù một bước đi từ node sang neighbor được lập chỉ mục tốt.

### 9.8. Graph không chỉ dành cho mạng xã hội

Những domain phù hợp với quan hệ:
- Điều kiện tiên quyết giữa bài học.
- Dependency của package/build.
- Chuỗi quyền truy cập và vai trò.
- Fraud/risk relationship analysis.
- Knowledge graph và tìm đường.
- Route/transport network.
- Quan hệ thiết bị/dịch vụ trong hạ tầng.

Tuy vậy một bài toán **chỉ lookup một object theo ID** không cần graph DB chỉ vì entity có vài quan hệ.

## 10. Truy vấn đồ thị: pattern matching và traversal

### 10.1. Tìm láng giềng trực tiếp

Giả sử muốn tìm những bài tiên quyết trực tiếp của L10:

~~~cypher
// Cú pháp Cypher-like, dùng với graph DB hỗ trợ pattern tương ứng.
MATCH (lesson:Lesson {id: "L10"})-[:REQUIRES]->(pre:Lesson)
RETURN pre.id, pre.title
~~~

Ở đây:
- MATCH diễn tả pattern node và cạnh.
- REQUIRES là loại cạnh có hướng.
- Kết quả là những node pre ở **một bước đi**.

Một truy vấn SQL JOIN hoặc một mảng prerequisiteIds trong document cũng có thể thực hiện truy vấn một bước này. Graph có lợi thế rõ hơn khi **traversal là hoạt động trung tâm và cấu trúc quan hệ phong phú**.

### 10.2. Truy vấn nhiều bước

Tìm prerequisites có độ sâu 1–3:

~~~cypher
MATCH (lesson:Lesson {id: "L10"})-[:REQUIRES*1..3]->(pre:Lesson)
RETURN DISTINCT pre.id, pre.title
~~~

Đây là cú pháp dạng Cypher minh họa; cú pháp variable-length path, ràng buộc unique node/edge và khả năng tối ưu khác giữa phiên bản/engine. Đối với graph không có giới hạn độ sâu, truy vấn nhiều bước có thể tạo lượng đường đi rất lớn.

### 10.3. Khi nào chọn số bước?

- **Một bước:** “giảng viên nào dạy bài này?”
- **Hai bước:** “các khóa của những giảng viên mà tôi theo dõi?”
- **Nhiều bước không biết trước:** “tất cả prerequisites gián tiếp của bài này?”
- **Đường đi ngắn nhất:** “cần ít nhất bao nhiêu bước quan hệ để nối hai khái niệm?”
- **Tìm mẫu:** “người học A/B có chung giáo viên hoặc chủ đề nào?”

Độ dài đường đi được phép là một phần đặc tả. **Không luôn dùng truy vấn unbounded** khi chỉ cần tối đa ba bước.

### 10.4. BFS và DFS trong graph

Đối với graph không trọng số, **Breadth-First Search (BFS)** có thể tìm khoảng cách theo số cạnh từ một đỉnh tới những đỉnh reachable. **Depth-First Search (DFS)** phù hợp nhiều tác vụ duyệt, tìm thành phần liên thông hoặc kiểm tra cycle với trạng thái phù hợp.

Mã giả BFS:

~~~text
BFS(start):
    visited = {start}
    queue = [start]

    while queue not empty:
        u = pop_front(queue)
        for v in neighbors(u):
            if v not in visited:
                visited.add(v)
                push_back(queue, v)
~~~

Với biểu diễn adjacency list có thể truy cập đầy đủ trong RAM, BFS có độ phức tạp thường mô tả là:

\[
O(|V|+|E|).
\]

**Không áp ngay O(V+E) để dự báo độ trễ một graph query phân tán**: mỗi bước fetch neighbors có thể cần disk I/O, network RPC, lock/transaction và trả nhiều dữ liệu.

### 10.5. Trọng số và đường đi ngắn nhất

Nếu cạnh là trọng số thời gian di chuyển, BFS theo số cạnh không bảo đảm tối ưu tổng trọng số. Với trọng số **không âm**, có thể dùng Dijkstra theo điều kiện thuật toán. Với trọng số âm, cần thuật toán phù hợp và kiểm tra chu trình âm.

Trong một đồ thị kiến thức, “bài liên quan nhất” không nhất thiết là đường đi ít cạnh nhất. Có thể cần **ranking, trọng số mức độ liên quan hoặc learning-path constraints**.

### 10.6. Kiểm tra cycle trong prerequisites

Một tính chất domain:

~~~text
Không tồn tại lesson L sao cho
L REQUIRES ... REQUIRES L.
~~~

Nếu thêm L03 REQUIRES L10 trong khi L10 đã gián tiếp yêu cầu L03, một vòng được tạo. Kiểm tra cycle có thể thực hiện bằng traversal theo chiều thích hợp trước khi thêm cạnh, nhưng trong hệ concurrent **kiểm tra rồi ghi** có race; cần transaction/serialization hoặc cơ chế xác thực nhất quán phù hợp.

### 10.7. Lọc trước, duyệt sau

Một query đồ thị hiệu quả thường bắt đầu từ **node có thể tìm bằng index**:

~~~text
Find Student by unique student_id
          |
          v
Traverse ENROLLED_IN
          |
          v
Filter Course.status = published
          |
          v
Limit/aggregate theo yêu cầu
~~~

Nếu bắt đầu bằng scan mọi node Student rồi mới lọc ID, chi phí có thể lớn. Query planner/index vẫn quan trọng trong graph model.

### 10.8. Path explosion và high-degree nodes

Nếu ở mỗi bước có b hàng xóm và truy vấn duyệt tới độ sâu d trong mô hình cây đơn giản, số đường đi có thể tăng như:

\[
1+b+b^2+\cdots+b^d.
\]

Với b=100 và d=4, biểu thức rất lớn, dù số node duy nhất thực tế có thể ít hơn do đường đi lặp hoặc trùng. Duyệt không giới hạn qua **supernode** có thể tốn RAM, CPU và network.

Biện pháp:
- Giới hạn độ sâu/loại cạnh.
- Có visited set hoặc quy tắc path uniqueness.
- Lọc theo tenant/role/time trước.
- Giới hạn kết quả, phân trang nếu API hỗ trợ.
- Tiền tính một số quan hệ khi cần và có chính sách cập nhật.
- Dùng explain/profile và thử trên graph có độ phân phối thực.

**Một database graph không biến mọi thuật toán đồ thị khó thành truy vấn nhanh.**

## 11. Lưu đồ thị đáng tin: định danh, chỉ mục, ràng buộc và lịch sử

### 11.1. Node ID phải duy nhất theo domain

Trong một property graph, có thể cần ràng buộc:

~~~text
(:Student) có studentId duy nhất
(:Course)  có courseId duy nhất
(:Lesson)  có lessonId duy nhất
(:Topic)   có topicId duy nhất
~~~

Nếu hai request cùng tạo Student U42 và graph DB không áp unique constraint, có thể tồn tại hai node cùng studentId. Khi traversal, hệ có thể trả kết quả trùng hoặc không dự đoán được.

Dùng **constraint ở tầng database được hỗ trợ** thay vì chỉ “trước khi tạo thì tìm xem đã có chưa” trong code web nhiều instance.

### 11.2. Cạnh trùng: cùng quan hệ nhưng nhiều record

Trong domain enrollment, quy tắc có thể là:

\[
\forall(s,c),\quad \text{tối đa một quan hệ enrollment đang active}.
\]

Một số graph DB cho phép nhiều cạnh song song từ Student U42 tới Course C7. Đó là khả năng mô hình, không phải yêu cầu nghiệp vụ. Cần xác định liệu mỗi cạnh đại diện cho:
- Một lần đăng ký độc lập theo thời gian?
- Một trạng thái hiện tại duy nhất?
- Một bản ghi thanh toán cụ thể?
- Một event lịch sử?

Nếu chỉ cần enrollment hiện tại, có thể cần unique business key hoặc mô hình Enrollment entity. **Mô hình graph cho phép cạnh không đồng nghĩa domain được phép trùng**.

### 11.3. Quan hệ biến động theo thời gian

Ví dụ một học viên chuyển khóa học:

~~~text
U42 ENROLLED_IN C7 (from=2026-09, to=2026-11)
U42 ENROLLED_IN C8 (from=2026-11, to=null)
~~~

Nếu cần trả lời “U42 thuộc khóa nào ở thời điểm X?”, không thể chỉ lưu một cạnh hiện tại rồi xóa lịch sử. Cần **temporal modeling** và điều kiện trên khoảng thời gian, hoặc lưu lịch sử ở hệ thống có thẩm quyền khác.

Điều này tương tự dữ liệu document: **lịch sử và trạng thái hiện tại là hai bài toán khác nhau**.

### 11.4. Cạnh có thể vượt ranh giới tenant

Trong một nền tảng đa trường học, Student U42 thuộc tenant T1 và Course C7 thuộc tenant T2. Có được tạo ENROLLED_IN qua tenant không? Câu trả lời phải đến từ **authorization/domain policy**, không từ việc graph DB cho phép nối hai node.

Nên nêu rõ:
- Cạnh loại nào được phép xuyên tenant?
- Query có lọc tenant ở mọi bước không?
- Có thể lộ sự tồn tại của node bên tenant khác qua path query không?
- Những kết quả aggregate có làm lộ dữ liệu không?

Graph traversal có thể đi qua nhiều bước nên **kiểm soát quyền ở điểm bắt đầu thôi chưa chắc đủ**. Mỗi mối quan hệ kết quả phải đáp ứng quy tắc chia sẻ dữ liệu.

### 11.5. Index ở node và index ở cạnh

Một graph query thường cần:
- Index để **bắt đầu từ node** theo id/email/thuộc tính chọn lọc.
- Cấu trúc adjacency/relationship index để duyệt cạnh.
- Chỉ mục thuộc tính cạnh khi lọc theo time/type/status.
- Query planner để quyết định thứ tự pattern.

Không có index bắt đầu, một query có thể scan nhiều node; không có giới hạn traversal, query có thể nở rộng dữ liệu khổng lồ. **Graph database không thay thế hiểu biết về cấu trúc dữ liệu**.

### 11.6. Update trong graph cũng cần transaction

Thêm một cạnh REQUIRES và thay status bài học có thể cần đồng bộ. Một số graph DB hỗ trợ ACID transaction; những hệ khác có phạm vi atomicity/consistency khác.

Một thao tác “tạo cạnh không tạo cycle” có thể yêu cầu:
1. Kiểm tra đường đi ngược có tồn tại không.
2. Đảm bảo kết quả kiểm tra vẫn đúng khi ghi.
3. Chèn cạnh một lần, không trùng.
4. Commit hoặc rollback.

Nếu nhiều người chỉnh sửa prerequisite đồng thời, bước 2 quan trọng. **Check-then-write ngoài transaction có thể bị race** dù traversal logic đúng.

## 12. Mô hình quan hệ vẫn là lựa chọn quan trọng

### 12.1. Tại sao cần so sánh relational?

Không thể hiểu đúng ưu/nhược document, key–value và graph nếu coi chúng là ba lựa chọn duy nhất. Cơ sở dữ liệu quan hệ với bảng, khóa chính, khóa ngoại, JOIN và transaction rất phù hợp cho nhiều bài toán nghiệp vụ.

Ví dụ schema rút gọn:

~~~sql
CREATE TABLE students (
    student_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id TEXT PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id TEXT NOT NULL REFERENCES students(student_id),
    course_id TEXT NOT NULL REFERENCES courses(course_id),
    status TEXT NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

Cú pháp SQL minh họa mô hình; những ràng buộc, tên kiểu và chế độ thực thi cần điều chỉnh theo DBMS thực tế. Schema biểu diễn quan hệ nhiều–nhiều bằng bảng enrollments, đồng thời yêu cầu uniqueness cặp.

### 12.2. Tìm khóa học của một học viên

~~~sql
SELECT c.course_id, c.title
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 'U42'
  AND e.status = 'active';
~~~

Nếu các khóa/index phù hợp, truy vấn này thường rất tự nhiên trong relational DB. **Không cần graph DB** chỉ để làm một JOIN một bước.

### 12.3. Truy vấn đệ quy

Một hệ relational có thể dùng **recursive CTE** hoặc các cơ chế thích hợp để tìm prerequisites nhiều tầng, tùy DBMS:

~~~sql
-- Pseudocode SQL: những bài tiên quyết bắt đầu từ L10
WITH RECURSIVE prereq(lesson_id) AS (
    SELECT required_lesson_id
    FROM lesson_requirements
    WHERE lesson_id = 'L10'

    UNION

    SELECT r.required_lesson_id
    FROM lesson_requirements AS r
    JOIN prereq AS p ON r.lesson_id = p.lesson_id
)
SELECT lesson_id FROM prereq;
~~~

Ví dụ cho thấy graph traversal **không độc quyền** ở graph DB. Cần quan tâm cycle handling, depth limits, query planner, dữ liệu lớn và cú pháp DBMS cụ thể. UNION có thể giúp khử trùng theo giá trị trong mô hình này; không có nghĩa query bất kỳ đều an toàn với mọi dữ liệu/chu trình.

### 12.4. Transaction và ràng buộc mạnh

Một đơn đăng ký khóa học có thể cần:
- Kiểm tra suất còn lại.
- Trừ một suất.
- Tạo enrollment duy nhất.
- Ghi nhận payment/credit.
- Commit nguyên tử.

Đây là workload mà relational transaction và constraints thường thuận tiện. Nhưng **document/graph database cũng có thể hỗ trợ ACID**, tùy sản phẩm.

Điểm chính: **chọn theo tính đúng và query, không theo khẩu hiệu SQL hay NoSQL**.

### 12.5. Relational có thể lưu JSON hoặc graph-like quan hệ

Một số relational DB hỗ trợ JSON columns, secondary indexes trên JSON, recursive query, materialized views và phần mở rộng đồ thị. Tương tự một document DB có thể hỗ trợ aggregation/join-like operations.

Phân loại mô hình giúp ta **lập luận**, nhưng sản phẩm thực có thể **đa mô hình**. Khi đánh giá cần dùng tài liệu/capability của phiên bản và benchmark thật, không giả định nhãn sản phẩm quyết định mọi chức năng.

## 13. So sánh ba mô hình theo truy cập và đánh đổi

### 13.1. Ma trận năng lực định hướng

| Nhu cầu | Key–value | Document | Graph |
| --- | --- | --- | --- |
| GET chính xác key | Rất tự nhiên | Tự nhiên theo document ID | Có thể qua node index, nhưng thường không phải lý do chọn graph |
| Trạng thái nhỏ có TTL | Thường thuận tiện nếu store hỗ trợ | Có thể nếu hỗ trợ TTL | Có thể nhưng không phải mẫu truy cập cốt lõi |
| Đọc object gồm nhiều nested field | Có thể lưu value, khó filter field nếu opaque | Rất thuận tiện | Có thể qua node/property, đôi khi không cần traversal |
| Filter/sort theo field | Cần secondary index/chức năng bổ sung | Thường là thế mạnh khi có index | Có thể theo property index |
| Duyệt quan hệ nhiều bước | Cần truy vấn phụ/tự duy trì adjacency | Có thể bằng references, lookup/aggregation | Mô hình trực tiếp và dễ diễn đạt |
| Cập nhật atomic một counter | Nếu store hỗ trợ | Nếu API hỗ trợ | Nếu API hỗ trợ |
| Multi-record transaction | Phụ thuộc sản phẩm | Phụ thuộc sản phẩm | Phụ thuộc sản phẩm |
| Full-text search | Phụ thuộc công cụ | Index/search phù hợp | Có thể tích hợp index/search |
| Quan hệ nhiều–nhiều có thuộc tính | Phải thiết kế key/index phụ | Thường references/collection riêng | Edge/property graph phù hợp |
| Time-series aggregate | Không tự tối ưu | Có thể với index/pipeline phù hợp | Thường cần tổ chức khác cho aggregate thời gian |

Bảng diễn đạt **sự phù hợp của cách biểu diễn và truy cập**, không phải một bảng xếp hạng tốc độ cố định.

### 13.2. Cùng một truy vấn, ba kiểu hiện thực

Yêu cầu: “Lấy tất cả bài tiên quyết của L10 ở độ sâu 1”.

**Key–value:**

~~~text
GET lesson:L10
  -> {"prerequisiteIds":["L03","L05"]}

GET lesson:L03
GET lesson:L05
~~~

Cần nhiều GET để lấy chi tiết các node liên quan nếu value không nhúng sẵn.

**Document:**

~~~json
{
  "_id": "L10",
  "title": "BFS",
  "prerequisiteIds": ["L03", "L05"]
}
~~~

Có thể lookup các referenced documents theo ID, hoặc dùng aggregation/lookup nếu DB hỗ trợ.

**Graph:**

~~~text
MATCH L10 -[:REQUIRES]-> (pre)
RETURN pre
~~~

Thường thuận tiện khi query muốn pattern và traversal liên tục.

**Cùng số hai cạnh** có thể không tạo chênh lệch lớn về performance; **khác biệt tăng khi workload yêu cầu nhiều bước và nhiều loại quan hệ**, hoặc khi hệ đã có index/cache tối ưu cho một mô hình.

### 13.3. Một câu hỏi thay đổi, lựa chọn có thể đổi

Nếu nghiệp vụ chủ yếu:
- “Lấy Lesson L10” → document hoặc KV có thể đủ.
- “Lấy 20 lesson mới nhất của Course C7” → document với filter/sort index hoặc relational.
- “Lấy người học có 3 điều kiện quan hệ liên tiếp” → graph có thể dễ biểu diễn.
- “Cập nhật tồn kho/số ghế đồng thời” → transaction/constraint của DB có thẩm quyền quyết định mạnh.
- “Tính số lượt xem hàng ngày” → time-series/analytics index hoặc aggregation pipeline phù hợp.

Vì vậy không chọn DB bằng câu hỏi **“dữ liệu của tôi có phải graph không?”**, vì hầu hết domain đều có quan hệ. Hãy hỏi **“quan hệ đó có phải cách truy cập chủ đạo không?”**.

### 13.4. Một quyết định theo nhiều chiều

Có thể chấm sơ bộ từng phương án theo:
1. Độ dễ mô hình hóa các query quan trọng.
2. Chỉ mục và query plan khả dụng.
3. Hợp đồng transaction/consistency/durability.
4. Độ tăng trưởng và phân vùng.
5. Năng lực vận hành và phục hồi.
6. Quyền/bảo mật/tuân thủ.
7. Tích hợp ứng dụng, thư viện, chi phí migration.
8. Chi phí sở hữu tổng thể, không chỉ giá máy chủ.

Không cần một bảng điểm “KV=9/10, Graph=8/10” nếu điểm không được neo vào yêu cầu và dữ liệu đo. Đôi khi **một relational DB đã có sẵn và vài index tốt** là phương án đơn giản và đúng hơn việc triển khai thêm ba database.

### 13.5. Mô hình truy cập và độ phức tạp

| Truy vấn | Cách tiếp cận tiêu biểu | Điều làm chi phí tăng |
| --- | --- | --- |
| GET key | Index lookup, sau đó lấy value | Value lớn, cache miss, remote hop |
| Filter theo nhiều field | Composite/secondary index, query plan | Selectivity thấp, sort lớn, scan |
| Đọc nested document | Lấy document/projection | Document rất lớn, nested arrays |
| Duyệt một bước | Adjacency index hoặc JOIN | Degree lớn, nhiều candidate |
| Duyệt nhiều bước | BFS/DFS/pattern matching | Branching, path explosion, cross-shard |
| Aggregate nhiều bản ghi | Scan/index/partial aggregate | Số record, số shard, group cardinality |

O(1), O(log n) hoặc O(V+E) ở tầng thuật toán **không tự đo latency thực**; các đường đọc dữ liệu phải đi qua cache, filesystem, network và xử lý query của hệ thống cụ thể.

## 14. Thiết kế dữ liệu khóa học và bài học theo document

### 14.1. Workload giả định

Một nền tảng có:
- 200.000 bài học.
- 10.000 khóa học.
- 500.000 học viên.
- Hầu hết đọc bài theo lessonId và xem danh sách theo courseId.
- Mỗi bài có 3–10 tài nguyên nhỏ; nội dung bài có thể lớn.
- Mỗi giảng viên có thể dạy nhiều bài.
- Tiến độ cập nhật thường xuyên.

**Các con số chỉ giả định để phân tích**, không phải dữ liệu đo từ một hệ thống đang hoạt động.

### 14.2. Document cho bài học

~~~json
{
  "_id": "L10",
  "courseId": "C7",
  "title": "BFS và DFS",
  "status": "published",
  "authorId": "U9",
  "tags": ["graph", "search"],
  "resources": [
    {"kind": "video", "assetId": "A101"},
    {"kind": "article", "assetId": "A102"}
  ],
  "version": 3,
  "updatedAt": "2026-11-29T09:00:00Z"
}
~~~

Ta **không nhúng toàn bộ danh sách học viên đã xem** vào document bài, vì tăng không giới hạn và được cập nhật thường xuyên.

### 14.3. Tiến độ lưu riêng

~~~json
{
  "_id": "progress:U42:C7",
  "studentId": "U42",
  "courseId": "C7",
  "completedLessons": 12,
  "totalLessons": 20,
  "version": 8,
  "updatedAt": "2026-11-29T09:05:00Z"
}
~~~

Một index trên (studentId, courseId) hoặc ID ghép có thể hỗ trợ lookup. Nếu cần hỏi “mọi học viên của khóa C7 đã hoàn thành trên 80%”, cần secondary index hoặc aggregation phù hợp, và cân nhắc số lượng record/cách cấp quyền.

### 14.4. Author: reference, snapshot hay cả hai?

Một bài có thể lưu authorId và một snapshot displayName cho giao diện:

~~~json
{
  "_id": "L10",
  "authorId": "U9",
  "authorDisplayNameSnapshot": "Giảng viên Minh"
}
~~~

Phải quy định snapshot này **được tạo khi nào và có cập nhật hay không**. Nếu khi giảng viên đổi tên ta luôn cần hiển thị tên mới, lấy từ author document hoặc duy trì read model được cập nhật theo sự kiện. Nếu tên tại ngày xuất bản có ý nghĩa lịch sử, snapshot có thể là dữ liệu cần giữ nguyên.

### 14.5. Tách nội dung rất lớn khỏi metadata

Nếu nội dung bài giảng là video GB, thường không nhúng nguyên bytes video vào một document metadata. Có thể lưu metadata/assetId trong DB và bytes lớn ở **object storage** hoặc dịch vụ thích hợp.

Ví dụ:

~~~text
Lesson document:
  lessonId = L10
  videoAssetId = A101

Object storage:
  asset A101 -> nội dung video thực tế
~~~

Điều này tạo **ranh giới transaction giữa DB và object storage**. Nếu upload file thành công nhưng insert metadata thất bại, hệ có thể có asset mồ côi; nếu metadata commit trước khi asset sẵn sàng, người dùng có thể gặp link hỏng. Cần workflow staging, state machine và reconciliation/cleanup.

### 14.6. Lấy danh sách có thứ tự

Mẫu truy cập:

~~~text
GET /courses/C7/lessons?status=published&limit=20

Filter: courseId=C7, status=published
Sort: position ASC, lessonId ASC
Limit: 20
~~~

Index có thể cân nhắc (courseId, status, position, lessonId), tùy query. Nếu đồng thời cần **chèn bài giữa các vị trí**, phải thiết kế position key và cách sắp xếp tránh cập nhật hàng nghìn record không cần thiết.

### 14.7. Lược đồ có thể phát triển theo phiên bản

Một bài cũ có field duration; bài mới dùng durationSeconds. Thay vì để ứng dụng đoán tùy hứng, có thể:
- Ghi schemaVersion.
- Hỗ trợ đọc version cũ trong giai đoạn chuyển tiếp.
- Migration dữ liệu nền theo batch.
- Đặt validation cho bản ghi mới.
- Kiểm tra các index và query dựa trên field mới.
- Đánh dấu version cũ hết hỗ trợ sau khi xác minh.

Schema linh hoạt tạo cơ hội nâng cấp từng bước, **không miễn trách nhiệm migration**.

## 15. Thiết kế key–value cho session, truy cập nhanh và idempotency

### 15.1. Session lookup là truy vấn theo khóa

Một request HTTP có session token hợp lệ theo cơ chế xác thực. Server tra trạng thái phiên thông qua một định danh không đoán được hoặc bản băm an toàn của token:

~~~text
GET session:<hash-or-session-id>

Result:
  studentId: U42
  issuedAt: ...
  expiresAt: ...
  permissionsVersion: ...
~~~

**Không lưu secret thực tế vào tài liệu học hoặc log.** Tên key và cấu trúc chỉ minh họa. Quy trình xác thực còn phải kiểm tra chữ ký/token, thời hạn, trạng thái thu hồi, quyền và ràng buộc bảo mật tương ứng.

### 15.2. TTL và vòng đời nghiệp vụ

Nếu session TTL 30 phút:
- Store có thể trả missing khi key hết hạn.
- Một token còn tồn tại phía client không tự làm session hợp lệ.
- Nếu backend cache kết quả kiểm tra phiên, khả năng thu hồi nhanh phụ thuộc TTL cache và chính sách invalidation.
- Thiết bị dùng chung đòi chính sách logout an toàn.
- Session có thể cần sliding expiration hoặc absolute expiration tùy yêu cầu.

Một store hỗ trợ TTL giúp dọn dẹp **key tạm**, nhưng không thay thế quyết định bảo mật cho từng request.

### 15.3. Progress counter: đôi khi dùng KV không đủ

Nếu UI chỉ cần lấy tỷ lệ tiến độ theo cặp U42:C7, một key ghép là đơn giản:

~~~text
GET progress:U42:C7 -> {"completed":12,"total":20}
~~~

Nhưng nếu:
- Mỗi lesson phải được tính đúng một lần.
- Giảng viên cần xem toàn bộ học viên chưa hoàn thành.
- Có transaction cấp chứng chỉ khi đủ điều kiện.
- Có lịch sử từng lần hoàn thành.

thì một counter KV không còn là toàn bộ thiết kế. Có thể cần **record per completion**, unique constraint, transaction và read model tổng hợp. Chọn mô hình theo **tập truy vấn và tính đúng**, không chỉ đường GET đang triển khai đầu tiên.

### 15.4. Cache cho trang catalog

Có thể cache danh sách 20 bài học mới nhất:

~~~text
Key:
  catalog:C7:published:first-page:v3

Value:
  [L10, L11, L12, ...]
~~~

Đặt version vào key có thể giúp tránh dùng cache cũ sau một lần triển khai schema/UI, nhưng có thể tạo nhiều key tồn dư đến khi TTL/eviction. Khi một bài được thay đổi trạng thái xuất bản, cần có chiến lược **invalidate, version bump hoặc refresh**.

Caching danh sách còn có rủi ro:
- Phân trang thay đổi do dữ liệu mới.
- Quyền truy cập khác nhau theo học viên.
- Cache key thiếu tenant/locale/status tạo **rò dữ liệu hoặc trả sai trang**.

**Mọi yếu tố làm response khác nhau phải được xét trong cache key hoặc chính sách cache.**

### 15.5. Mẫu thỏa thuận cache nhất quán

Có ba mục tiêu thường cạnh tranh:
- **Đọc nhanh** nhờ trả từ cache.
- **Luôn mới** ngay sau mọi cập nhật.
- **Ghi đơn giản** chỉ sửa nguồn sự thật.

Ví dụ một lựa chọn rõ:
- DB lưu dữ liệu có thẩm quyền.
- Cache TTL 60 giây.
- Khi cập nhật thành công, phát invalidation theo best effort.
- Chấp nhận dữ liệu cũ tối đa một khoảng theo hợp đồng nếu invalidation bị trễ, hoặc phải có version checking cho những dữ liệu không được phép cũ.

Không tự hứa “cache luôn nhất quán” chỉ vì đã gọi DEL sau UPDATE; giữa hai thao tác có race, lỗi mạng và request đồng thời.

## 16. Thiết kế đồ thị cho bài tiên quyết và quan hệ học tập

### 16.1. Domain và hướng cạnh

Các node:

~~~text
Student U42
Course C7
Lesson L10
Lesson L03
Topic T_graph
~~~

Các cạnh:

~~~text
U42 -[:ENROLLED_IN]-> C7
C7  -[:CONTAINS]-> L10
C7  -[:CONTAINS]-> L03
L10 -[:REQUIRES]-> L03
L10 -[:COVERS]-> T_graph
~~~

Ta định nghĩa **L10 REQUIRES L03** nghĩa là L03 phải được hoàn thành trước khi bắt đầu L10 theo quy tắc khóa học. Không nhầm với “L03 phụ thuộc L10”.

### 16.2. Truy vấn nhiều bước được dùng thật ở đâu?

Một giao diện xây **learning path** có thể hỏi:

> Muốn học L10, cần học trước những lesson nào, kể cả nhiều tầng, theo thứ tự không vi phạm dependencies?

Đầu tiên lấy **tập prerequisites reachable**. Sau đó cần **sắp xếp topo** nếu graph là DAG và domain yêu cầu dependencies đứng trước. Đây là hai bước logic khác nhau:
1. Reachability/traversal.
2. Topological ordering.

Graph DB có thể giúp lấy quan hệ, nhưng thứ tự học còn phải xét thời lượng, mức độ khó, điều kiện hoàn thành và quyền truy cập; không phải chỉ trả kết quả traversal theo thứ tự bất kỳ.

### 16.3. Cycle detection và sửa lỗi học thuật

Nếu L10 yêu cầu L03, L03 yêu cầu L05 và L05 yêu cầu L10, không có thứ tự topo hợp lệ. Có thể phát hiện cycle bằng DFS với trạng thái visiting/visited hoặc thuật toán topo sort có khả năng nhận biết graph không có DAG ordering.

~~~text
L10 -> L03 -> L05
 ^             |
 |-------------|
~~~

Một quy trình authoring nên:
- Kiểm tra cycle khi thêm/cập nhật cạnh.
- Báo rõ đường cycle cho tác giả nội dung.
- Không tự động chấp nhận graph invalid.
- Cân nhắc concurrency: hai tác giả cập nhật đồng thời có thể gây cycle dù mỗi người kiểm tra một snapshot khác.

### 16.4. Từ graph tới bảng/JSON

Không có nghĩa đồ thị là **nguồn dữ liệu duy nhất**. Có thể:
- Metadata bài học ở document DB.
- Quan hệ REQUIRES ở graph read model.
- Hệ quản trị học vụ vẫn dùng relational DB làm nguồn sự thật cho enrollment và transaction.
- UI nhận một API tổng hợp, không truy cập trực tiếp nhiều DB.

Nếu quan hệ được lưu ở cả document và graph, cần xác định **ai có quyền sửa** và cách đồng bộ. Không muốn hai hệ độc lập cùng được sửa tùy ý rồi xung đột.

### 16.5. Graph traversal với phân quyền

Ví dụ yêu cầu “tìm các khóa bạn bè đã học”. Nếu user U42 được xem graph quan hệ học tập của bạn bè, truy vấn phải lọc:
- Những edge FRIENDS_WITH được phép chia sẻ.
- Khóa học có trạng thái công khai.
- Những người đã cho phép hiển thị tiến độ.
- Tenant và vùng pháp lý nếu áp dụng.

Một query graph trả tất cả node reachable mà **không kiểm tra quyền từng cạnh/đỉnh** có thể làm lộ thông tin mà người gọi không được phép xem.

### 16.6. Graph recommendation không chỉ là traversal

Một đề xuất “bạn bè của bạn học khóa này” có thể dùng pattern:
- U42 FRIENDS_WITH U9.
- U9 ENROLLED_IN C7.
- U42 chưa đăng ký C7.

Nhưng ranking còn có thể cần:
- Mức liên quan chủ đề.
- Khóa đã hoàn thành.
- Ngôn ngữ.
- Độ khó.
- Chất lượng nội dung.
- Chính sách chống spam/định kiến.

Graph giúp sinh **candidates** hoặc **features**, không tự thay thế mô hình xếp hạng, đánh giá chất lượng hoặc phân quyền.

### 16.7. Tiền tính closure khi nào hợp lý?

Nếu prerequisite graph gần như không đổi nhưng hàng triệu request cần tìm prerequisites của L10, có thể cân nhắc **materialized transitive closure**:

~~~text
prerequisiteClosure:L10 -> [L03, L05, L01, ...]
~~~

Tra cứu đọc nhanh hơn nhưng khi thêm/xóa một cạnh có thể phải cập nhật closure của nhiều node. Phải định nghĩa:
- Độ trễ cập nhật chấp nhận được.
- Cách phát hiện bản closure cũ.
- Quy tắc recompute/incremental update.
- Cycle handling.
- Version của graph.

Đây là đánh đổi **truy vấn nhanh đổi lấy cập nhật phức tạp**, không phải một cách miễn phí loại bỏ traversal.

## 17. Một hệ nhiều mô hình (polyglot persistence): lợi ích và trách nhiệm

### 17.1. Kiến trúc minh họa

~~~text
                    Learning Platform API
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
   Document storage   Key–value storage   Graph storage
   - lesson metadata  - session/cache     - prerequisites
   - course catalog   - rate limits       - recommendations
          |                 |                 |
          +-----------------+-----------------+
                            |
                  Data workflow + events
                            |
                            v
                   Monitoring / Recovery
~~~

Hệ thống có thể dùng nhiều mô hình vì **tập truy vấn khác nhau**. Nhưng đây chỉ là một phương án; nếu quy mô nhỏ, một relational DB với JSON/index/recursive query và một cache đơn giản có thể đủ, ít chi phí hơn.

### 17.2. Nguồn sự thật và read model

Giả sử metadata Lesson L10 gốc lưu tại document DB. Graph chỉ chứa những node/cạnh phục vụ truy vấn prerequisites.

Một bản thiết kế rõ:
- **Source of truth:** lesson collection/transaction có thẩm quyền.
- **Derived read model:** graph projection từ events hoặc CDC.
- **Sửa dữ liệu:** qua API chủ sở hữu, không chỉnh graph riêng.
- **Đọc:** API có thể truy cập graph để duyệt nhưng phải xử lý version/staleness.

Nếu graph update chậm, khi bài học vừa bị xóa hoặc chuyển sang private, graph có thể vẫn trả node cũ. **Phân quyền không được phụ thuộc duy nhất vào read model chậm cập nhật** nếu dữ liệu nhạy cảm.

### 17.3. Dual write là một nguồn lỗi

Mẫu dễ gặp:

~~~text
1. Ghi document DB thành công.
2. Ghi graph DB thất bại.
3. API báo lỗi nhưng document đã thay đổi.
~~~

Hoặc ngược lại:
1. Ghi graph thành công.
2. Ghi document thất bại.
3. Hai hệ bất đồng.

Hai database không tự chia sẻ **một transaction nguyên tử**. Chỉ bọc hai lời gọi trong một try/finally không giải quyết được tính nguyên tử.

### 17.4. Transactional outbox và event projection

Một chiến lược có thể áp dụng khi source DB hỗ trợ transaction phù hợp:

~~~text
BEGIN transaction ở source DB
  cập nhật Lesson L10
  ghi outbox event LessonUpdated(L10, version=4)
COMMIT

Projection worker:
  đọc event từ outbox
  cập nhật graph/read model
  lưu checkpoint/version đã áp dụng
~~~

Outbox giúp lưu **ý định phát event** trong cùng transaction với cập nhật nguồn, giảm khoảng mất event khi service crash giữa hai bước. Nhưng worker có thể phát lại event sau lỗi; projection cần **idempotent apply**, versioning và repair.

Outbox không tự biến document + graph thành một giao dịch xuyên DB có tính nguyên tử tức thời. **Read model có thể trễ** và API phải biết điều đó.

### 17.5. Event ordering và version

Giả sử:
- Lesson L10 version 3 được gửi tới graph.
- Version 4 được gửi trước vì mạng/worker không bảo đảm thứ tự.
- Sau đó version 3 tới muộn.

Nếu graph áp mọi update vô điều kiện, phiên bản cũ có thể **ghi đè phiên bản mới**. Phải có chính sách:
- Apply chỉ nếu incoming version mới hơn.
- Hoặc stream bảo toàn thứ tự theo aggregate key.
- Hoặc idempotent state re-fetch từ nguồn.
- Hoặc quy trình reconcile phù hợp.

Không cho rằng event bus luôn giữ thứ tự toàn cục cho mọi message.

### 17.6. Recovery và reindex

Một read model có thể bị lỗi hoặc mất dữ liệu. Kế hoạch cần trả lời:
- Có thể rebuild graph từ source-of-truth không?
- Event log có retention đủ không?
- Có snapshot/replay theo version không?
- Trong thời gian rebuild API trả gì?
- Có cách kiểm tra số node/cạnh và checksum/đối soát không?
- Có nguy cơ hiển thị dữ liệu đã bị thu hồi quyền không?

**Khả năng rebuild là phần của thiết kế hệ nhiều mô hình**, không phải việc phát sinh sau một incident.

### 17.7. Khi nào không nên polyglot?

Nếu chỉ có 10.000 lesson, queries đơn giản và một nhóm kỹ sư nhỏ, triển khai thêm graph DB, KV cluster và document DB có thể làm:
- Tăng chi phí nhân sự/vận hành.
- Tăng điểm lỗi và on-call burden.
- Khó backup/restore nhất quán.
- Khó truy vết transaction xuyên service.
- Cần đồng bộ quyền và schema.
- Tăng network latency giữa services.

**Mô hình tốt nhất là mô hình đáp ứng yêu cầu với độ phức tạp chấp nhận được**, không phải mô hình dùng nhiều loại công nghệ nhất.

## 18. Chỉ mục, hot key, partition và phân mảnh

### 18.1. Phân vùng theo key

Nhiều hệ phân tán chia dữ liệu theo **partition/shard key**. Với key–value, key có thể được băm để xác định shard; với document, shard key có thể là một field/compound field; với graph, vị trí node/edge có thể quyết định chi phí traversal.

Một shard key tốt thường cần:
- Phân phối tải không quá lệch.
- Phù hợp truy vấn phổ biến.
- Không tạo một shard quá nóng.
- Không làm các transaction quan trọng phải phân tán không cần thiết.
- Có khả năng mở rộng khi data/traffic tăng.

### 18.2. Hot key

Một key như:

~~~text
global:popular_courses
~~~

có thể bị hàng triệu request cùng đọc. Nếu chỉ có một node cung cấp key ấy và không có cache phụ/tái phân phối, nó có thể trở thành bottleneck.

Các biện pháp có thể gồm:
- Cache gần ứng dụng/CDN.
- Replicas cho read nếu semantics cho phép.
- Tách dữ liệu lớn thành nhiều key.
- Precompute response.
- Rate-limit những client bất thường.
- Thiết kế key theo tenant/region nếu phù hợp.

Không được **shard một counter cần tính chính xác** thành nhiều counter mà quên quy tắc aggregate và nhất quán.

### 18.3. Phân vùng document theo điều kiện truy vấn

Nếu thường truy vấn mọi lesson của Course C7, shard theo courseId có thể tăng locality trong một số hệ. Nhưng nếu một course có hàng triệu lesson hoặc nhiều request ghi, một shard có thể quá tải.

Nếu shard theo lessonId được phân phối đều, truy vấn theo courseId có thể phải **scatter-gather** qua nhiều shard nếu không có index/routing hỗ trợ. Không có một shard key tối ưu cho mọi query.

### 18.4. Graph partition có thể tạo network hops

Một traversal:
~~~text
Student U42 -> Course C7 -> Lesson L10 -> Topic T3
~~~

có thể phải truy cập node/edge ở nhiều shard nếu graph phân vùng. Bài toán graph partitioning muốn giữ các quan hệ thường được duyệt gần nhau, nhưng graph thay đổi và nhiều mẫu truy vấn khiến bài toán khó.

Đừng áp thẳng độ phức tạp BFS trong RAM để dự đoán số network RPC của một graph DB phân tán. Một bước cạnh có thể phải **tra shard và gọi mạng**.

### 18.5. Kích thước value/document/node ảnh hưởng network

Nếu GET một key trả 50 MB value, không có nghĩa truy vấn rẻ chỉ vì key lookup nhanh. Thời gian truyền có giới hạn:

\[
T_{\text{transfer,ideal}}\geq\frac{8S}{R},
\]

với S là số byte payload, R là goodput/bitrate thích hợp trong mô hình. Ví dụ 50 MB ở 100 Mb/s cần ít nhất khoảng 4 giây **cho riêng payload**, bỏ qua nhiều chi phí khác.

Vì thế **document projection, tách asset lớn và giới hạn result size** có thể quan trọng bằng cách tìm index.

### 18.6. Phân trang kết quả graph

Một query tìm tất cả quan hệ bạn bè của một tài khoản cực phổ biến có thể trả hàng triệu edge. Cho dù engine tìm được nhanh, **response size và quyền riêng tư** vẫn là vấn đề.

Nên:
- Giới hạn depth.
- Giới hạn số kết quả.
- Dùng cursor/chunking nếu API hỗ trợ.
- Filter sớm theo quyền và trạng thái.
- Tránh expose mọi edge qua API công khai.

### 18.7. Phân vùng không thay thế thiết kế consistency

Khi tăng số shard, write/transaction có thể phải phối hợp nhiều node. Tính nhất quán và khả năng phục hồi phụ thuộc thiết kế DB. Không tự kết luận “sharded = eventually consistent” hoặc “single node = always strongly consistent”; phải xem giao thức và cấu hình.


## 19. Consistency, transaction và anomaly: không phải tính chất của riêng một mô hình

### 19.1. Ba câu hỏi khác nhau

Khi đánh giá DB, cần tách:

1. **Atomicity:** Những thay đổi được cam kết toàn bộ hay không thay đổi gì trong phạm vi transaction?
2. **Isolation/concurrency:** Các transaction cùng lúc quan sát và cập nhật state theo quy tắc nào?
3. **Consistency giữa replica/read models:** Một bản đọc thấy phiên bản mới nhất hay có thể thấy phiên bản cũ?

Từ “consistency” được dùng ở **những ngữ cảnh khác nhau**. C của ACID nói về việc transaction giữ các **ràng buộc hợp lệ** theo ứng dụng/DB; “strong vs eventual consistency” thường nói về khả năng nhìn thấy kết quả trong hệ phân tán. Không nên đánh đồng.

### 19.2. Ghi rồi đọc ngay (read-your-writes)

Một học viên hoàn thành bài L10. API ghi thành công, rồi UI lập tức gọi GET progress. Người dùng thường mong thấy bài đã được đánh dấu hoàn thành.

Nếu GET đọc từ replica chậm hoặc read model được cập nhật bất đồng bộ, UI có thể vẫn thấy trạng thái cũ. Có thể chọn:
- Đọc từ nguồn có mức consistency phù hợp.
- Session stickiness hoặc read-your-writes semantics nếu DB hỗ trợ.
- Trả trạng thái vừa ghi từ API và reconciliation.
- Dùng version/fencing/watermark và chờ projection bắt kịp theo thời hạn.

**Không hứa cập nhật tức thì khi hệ thống đã chọn eventual consistency**, trừ khi có giao thức bù đáp ứng mục tiêu.

### 19.3. Eventual consistency là gì?

Trong một số mô hình eventual consistency, nếu không có ghi mới và các điều kiện phục hồi/giao tiếp hợp lệ, các replica có thể **cuối cùng hội tụ** về một trạng thái. Nhưng:
- Không tự có một giới hạn thời gian hội tụ.
- Không tự bảo đảm thứ tự đọc.
- Không tự giải quyết mọi xung đột nghiệp vụ.
- Không tự thay thế cơ chế xác thực/phân quyền.
- Không bảo đảm luôn có thể đọc dưới mọi lỗi.

Nếu metadata bài học được sửa thành private, một read model trễ có thể tiếp tục hiển thị public. Với dữ liệu nhạy cảm, cần **chính sách bảo mật ở nguồn có thẩm quyền** hoặc đường kiểm tra mạnh hơn.

### 19.4. Lost update

Hai worker tăng cùng counter bằng read–modify–write không có atomic operation có thể mất một lần tăng. Điều này có thể xảy ra ở KV, document, graph hoặc relational nếu giao thức thao tác sai.

Cách khắc phục có thể là:
- Atomic increment.
- Conditional update với version.
- Transaction và conflict handling.
- Unique event ID + dedup để không tăng trùng.

Chọn tùy **bất biến nghiệp vụ**, không chỉ nhu cầu thông lượng.

### 19.5. Write skew và ràng buộc xuyên bản ghi

Giả sử phải luôn có ít nhất một giảng viên trực hỗ trợ:

~~~text
Trạng thái đầu:
  Teacher A = on_call
  Teacher B = on_call

Transaction T1:
  đọc A và B, thấy B on_call
  đặt A off_call

Transaction T2:
  đọc A và B, thấy A on_call
  đặt B off_call
~~~

Ở những mức isolation không ngăn write skew theo điều kiện cụ thể, cả hai có thể commit và để **không ai còn trực**. Kiểm tra mỗi record riêng lẻ chưa đủ cho bất biến xuyên record.

Có thể cần serializable transaction, một record điều phối/constraint, hoặc thiết kế khác. Đừng cho rằng atomic update một document luôn giữ bất biến **giữa hai document**.

### 19.6. Tính nhất quán không đồng nghĩa độ bền

Một transaction có thể được quan sát nhất quán trong RAM rồi mất sau sự cố nếu cơ chế ghi bền không đáp ứng yêu cầu. Ngược lại dữ liệu đã ghi bền ở một replica có thể chưa hiển thị ở replica khác.

**Durability và visibility là hai chiều khác nhau**. Cần mô tả cả:
- Write được coi thành công khi nào?
- Dữ liệu được giữ qua loại sự cố nào?
- Read nào phải nhìn thấy write đó?
- Có khả năng conflict và retry không?

### 19.7. Tính nhất quán theo thao tác

Một ứng dụng có thể cần nhiều mức bảo đảm:
- Danh sách khóa học gợi ý: chậm vài giây có thể chấp nhận.
- Số người đang xem: giá trị gần đúng có thể đủ.
- Quyền truy cập tài liệu riêng tư: không được để trạng thái cũ gây lộ dữ liệu.
- Thanh toán/cấp chứng chỉ: cần tính đúng giao dịch và kiểm tra quyền.
- Cập nhật profile: cần read-your-writes theo trải nghiệm mong đợi.

Không có một mức consistency duy nhất tối ưu cho mọi trường.

### 19.8. CAP không phải phép chọn nhãn SQL/NoSQL

Định lý CAP trong mô hình phân tán nêu đánh đổi tính nhất quán kiểu nhất định và khả năng đáp ứng khi có **network partition**, với định nghĩa kỹ thuật cụ thể. Nó **không** có nghĩa mọi hệ phải chọn đúng hai trong ba chữ C, A, P cho mọi tình huống.

Không nên tuyên bố document DB luôn AP, relational luôn CP hoặc graph luôn CA. Hệ có nhiều chế độ replication/read/write concern và hành vi tùy tình huống. Hãy xem **giao thức của sản phẩm và yêu cầu ứng dụng**.

## 20. Bền vững, replica, backup và phục hồi

### 20.1. Durability phải xác định theo loại lỗi

“Hệ thống bền” có thể mang nhiều ý nghĩa:
- Dữ liệu tồn tại sau restart process.
- Tồn tại sau kernel reboot.
- Tồn tại sau mất một ổ đĩa.
- Tồn tại sau mất một server.
- Tồn tại khi cả availability zone gặp sự cố.
- Có thể khôi phục sau xóa nhầm hoặc ransomware.

Các yêu cầu này khác nhau và không được đáp ứng chỉ bằng cách gọi một database là persistent.

### 20.2. WAL, snapshot và log-structured storage

Một DB có thể sử dụng:
- **Write-ahead log (WAL):** ghi thông tin phục hồi trước khi cập nhật page theo giao thức.
- **Snapshot/checkpoint:** giữ một ảnh trạng thái tại thời điểm hoặc điểm nhất quán.
- **LSM-tree/log:** tổ chức ghi và compaction trong những hệ cụ thể.
- **Replication:** sao chép dữ liệu hoặc log qua node khác.

Đây là kỹ thuật hiện thực, **không thuộc độc quyền** của mô hình document, key–value hay graph.

### 20.3. fsync, acknowledgment và mất điện

Một lệnh “ghi thành công” có thể được xác nhận ở các điểm khác nhau theo cấu hình:
- Đã nhận vào buffer ứng dụng.
- Đã đến OS page cache.
- Đã được ghi vào log theo giao thức DB.
- Đã được flush/durable trên storage.
- Đã được replica chấp nhận.

Không suy rằng API trả success đồng nghĩa đã có bản sao an toàn trong hai data center. Phải xem **write concern, durability mode, flush semantics và failure model**.

### 20.4. Replication không tự thay thế backup

Nếu một admin xóa nhầm document rồi thay đổi đó được replicate ngay, tất cả replica có thể cùng mất document. Replication giúp **availability/khả năng chịu một số lỗi node**, không tự khôi phục thao tác sai đã được chấp nhận.

Backup và phục hồi cần:
- Backup độc lập với lỗi vận hành chính.
- Retention phù hợp.
- Khả năng khôi phục theo điểm thời gian (PITR) nếu cần.
- Bảo vệ quyền truy cập backup.
- Kiểm thử restore thực tế.
- Đối soát consistency giữa các read model nếu nhiều store.

### 20.5. RPO và RTO

Hai mục tiêu vận hành:

- **Recovery Point Objective (RPO):** Mức dữ liệu có thể bị mất theo khoảng thời gian/điểm khôi phục chấp nhận được.
- **Recovery Time Objective (RTO):** Thời gian phục hồi dịch vụ được chấp nhận.

Ví dụ học viên vừa nộp bài trước khi sự cố: nếu không được mất bài đã báo thành công, yêu cầu RPO và giao thức ack phải phản ánh điều đó. Một cache khóa học có thể cho phép làm lại hoàn toàn và không cần RPO nghiêm ngặt tương tự.

Không chọn công nghệ vì quảng cáo “high availability” mà chưa có mục tiêu RPO/RTO cụ thể.

### 20.6. Multi-store restore cần đồng bộ version

Nếu khôi phục document DB tới 10:00 nhưng graph read model giữ snapshot lúc 11:00, graph có thể tham chiếu lesson chưa tồn tại hoặc đã bị xóa ở nguồn. Các phương án:
- Rebuild read model từ source sau restore.
- Replay event log theo checkpoint đúng.
- Đánh dấu read model unavailable trong lúc reconcile.
- Kiểm tra version/watermark trước khi phục vụ query nhạy cảm.

**Khôi phục nhiều DB không chỉ là khởi động được từng DB.** Cần khôi phục một trạng thái tổng thể thỏa bất biến ứng dụng.

### 20.7. Chế độ cache mất sạch

Một hệ key–value dùng làm cache có thể mất toàn bộ key sau restart mà vẫn hoạt động nếu:
- Source of truth còn nguyên.
- Ứng dụng có cache miss path đúng.
- Database gốc đủ năng lực chịu warm-up.
- Có rate limit/backpressure chống cache stampede.
- Không lưu dữ liệu chỉ tồn tại trong cache.

Nếu lưu session hoặc quota trong store đó, mất key sẽ ảnh hưởng trải nghiệm/kiểm soát truy cập; cần có chính sách dự kiến cho failure.

## 21. Bảo mật, quyền riêng tư và kiểm soát truy cập

### 21.1. Mỗi mô hình có bề mặt rò dữ liệu khác nhau

**Document:** Một document có thể chứa cả trường public và private. API trả toàn document thay vì projection/field filtering có thể lộ email, token hoặc trạng thái nhạy cảm.

**Key–value:** Dễ tạo key có ID/email trong tên. Key xuất hiện trong log, telemetry hoặc báo cáo vận hành có thể lộ thông tin dù value đã được mã hóa.

**Graph:** Truy vấn nhiều bước có thể tiết lộ **sự tồn tại của quan hệ** giữa các cá nhân/tổ chức, dù không trả toàn bộ thuộc tính node.

Tất cả đều cần authorization và data minimization phù hợp.

### 21.2. Tenant isolation

Một nền tảng dùng chung cho nhiều trường học có thể lưu:

~~~text
Tenant T1:
  Student U42
  Course C7

Tenant T2:
  Student U91
  Course C9
~~~

Với document:
- Query phải lọc tenantId hoặc dùng partition/namespace riêng theo kiến trúc.
- Unique constraint thường cần được thiết kế theo tenant.
- Index thường phản ánh các query có tenant predicate.

Với KV:
- Key có namespace tenant nếu thiết kế dùng chung.
- Tránh truy cập key của tenant khác qua path tự ghép hoặc ID đoán được.

Với graph:
- Mọi traversal phải tôn trọng quyền qua từng loại cạnh/node.
- Không được để một cạnh cross-tenant vô ý làm lộ graph nội bộ.

**Chỉ đặt tenantId trong key chưa phải cơ chế authorization.** Backend vẫn phải xác minh người gọi có quyền với tenant đó.

### 21.3. Encryption và key management

Có thể cần:
- TLS cho dữ liệu trên đường mạng.
- Encryption at rest.
- Quản lý khóa mã hóa qua dịch vụ/quy trình phù hợp.
- Secret rotation và quyền tối thiểu.
- Không log password/token.
- Tách dữ liệu cá nhân khỏi kết quả analytics không cần định danh.

Encryption at rest không ngăn một API đã có quyền đọc DB **trả sai dữ liệu**. Phân quyền ở ứng dụng vẫn là bắt buộc.

### 21.4. Query injection

Đầu vào của user không được ghép trực tiếp vào query string:

~~~text
Input không tin cậy:
  courseId, studentId, text search, filter expression
~~~

Với SQL dùng parameterized query; với document/graph dùng **query parameters và API builder** theo sản phẩm, tránh tự nối text để tạo điều kiện hoặc traversal pattern. Cần whitelist những phần cú pháp không thể parameterize an toàn như tên field, sort direction hoặc label được phép.

Graph query injection cũng có thể lộ dữ liệu hoặc thay đổi graph nếu ứng dụng nối thẳng input vào Cypher/SQL-like string.

### 21.5. Authorization trước và sau search

Một user tìm từ khóa “bài của giảng viên X” không tự được phép đọc mọi bài trả về nếu có trạng thái private. Cần kết hợp:
- Bộ lọc tenant/status/quyền trong truy vấn khi có thể.
- Kiểm tra quyền ở tầng API theo nguồn sự thật.
- Không để search index cũ hiển thị nội dung đã gỡ.
- Giới hạn số kết quả và độ sâu traversal.

Nếu quyền thay đổi cần có hiệu lực tức thì, chỉ dựa trên **eventually consistent search index** có thể không an toàn. Cần read path đáp ứng độ mới của quyền.

### 21.6. Data lifecycle: retention và xóa

Nếu học viên yêu cầu xóa dữ liệu theo chính sách của tổ chức:
- Document profile.
- Key–value session/cache.
- Graph edges có chứa quan hệ cá nhân.
- Event history và backup.
- Read models/search indexes.

có thể đều cần quy trình phù hợp. Không đủ chỉ xóa một document nguồn rồi mặc kệ các bản sao/derived data không còn có mục đích lưu hợp lệ. Cần phân loại dữ liệu và chính sách retention/xóa theo yêu cầu áp dụng.

Không tự xóa mọi log mà bỏ qua nghĩa vụ lưu trữ hợp pháp hoặc điều tra sự cố; cần quy trình cân bằng yêu cầu theo phạm vi sử dụng.

## 22. Schema evolution và migration nhiều mô hình

### 22.1. Dữ liệu thay đổi theo thời gian

Một hệ mới chỉ có title và duration. Sau một năm, bài học có:
- Nhiều ngôn ngữ.
- Version của nội dung.
- Accessibility metadata.
- Danh sách kỹ năng tương ứng.
- Điều kiện tiên quyết theo chương trình học.

Nếu database không buộc schema cứng, ứng dụng vẫn cần hỗ trợ record cũ. “Schema-less” không loại bỏ những công việc:
- Thêm field mặc định.
- Migrate dữ liệu cũ.
- Cập nhật index.
- Chuyển đổi loại thuộc tính.
- Backfill graph edges.
- Kiểm tra query cũ và mới.

### 22.2. Expand–migrate–contract

Một cách nâng cấp an toàn:

1. **Expand:** Thêm khả năng đọc cả schema cũ và mới.
2. **Dual-read/compat:** Khi cần, ưu tiên field mới nhưng fallback đúng.
3. **Migrate:** Backfill document/key/edge theo batch có checkpoint.
4. **Validate:** Kiểm tra số lượng, ràng buộc, sample, đối soát.
5. **Switch:** Bắt đầu dùng field mới làm nguồn chính.
6. **Contract:** Chỉ xóa đường cũ sau khi các consumer đã cập nhật và có rollback plan.

Không nên cập nhật code yêu cầu field mới bắt buộc trước khi backfill toàn bộ dữ liệu nếu không có default/compat path.

### 22.3. Migration hàng triệu document phải giới hạn tải

Nếu có 20 triệu document, một migration làm full scan và update đồng thời có thể làm nghẽn production. Cần:
- Batch size và rate limit.
- Resume/checkpoint theo ID.
- Idempotency.
- Kiểm tra conflict với các update đang diễn ra.
- Theo dõi replication lag và disk usage.
- Khả năng pause/rollback/restart.

**Một script migration chạy thành công trên 100 document test** không bảo đảm an toàn với hàng triệu record và nhiều request đồng thời.

### 22.4. Graph schema migration

Đổi tên cạnh REQUIRES thành PREREQUISITE_OF có thể làm **đổi nghĩa hướng cạnh** hoặc chỉ đổi tên. Nếu đổi nghĩa mà không chuyển hướng đúng, query mới có thể trả kết quả đảo ngược.

Một migration cần:
- Tài liệu hóa nghĩa cạnh cũ/mới.
- Tạo quan hệ mới theo mapping.
- Kiểm tra direction/cardinality.
- Tránh duplicate/cycle.
- Chuyển query và index.
- Xóa quan hệ cũ sau khi xác minh.

Đối với graph đang được đồng bộ từ source, phải cập nhật cả **projection worker**, không chỉ DB graph.

### 22.5. Data contract giữa service

Nếu lesson service phát event LessonUpdated version 4 nhưng recommendation service vẫn chỉ đọc version 2, cần:
- Hợp đồng event có version.
- Chính sách backward/forward compatibility.
- Những field optional/default rõ.
- Test contract giữa producer/consumer.
- Dead-letter handling hoặc retry khi gặp event không hiểu.
- Monitoring backlog và projection lag.

Một read model chỉ đúng khi có **quy trình phát triển cùng schema** và có thể phục hồi khi consumer bị lỗi.

## 23. Đánh giá bằng benchmark và kiểm thử tính đúng

### 23.1. Benchmark phải theo câu hỏi nghiệp vụ

Một benchmark “GET random key rất nhanh” không trả lời query “tìm 20 bài theo khóa và trạng thái, sort theo thời gian”. Một benchmark traversal độ sâu 2 không dự đoán được độ sâu 8 với supernode.

Trước khi benchmark:
- Chọn query thật.
- Dùng phân phối record/key/degree gần workload.
- Mô phỏng số concurrent users.
- Xác định data size và index.
- Đo cả cold cache/warm cache nếu cần.
- Đo hiệu năng ghi trong khi đọc nếu workload có đồng thời.

### 23.2. Metrics nên ghi

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Latency | P50, P95, P99 theo query type | Độ trễ thường và đuôi dài |
| Throughput | Queries/second, writes/second | Công suất phục vụ dưới tải |
| Data | Bytes read/written, result size | Chi phí serialize/network |
| Index | Keys/records examined, plan | Mức phù hợp của index |
| Resource | CPU, RAM, I/O, network, disk | Điểm nghẽn hiện thực |
| Distribution | Shard hotspots, replication lag | Tải không đều và độ mới |
| Reliability | Error rate, timeout, retries | Chất lượng vận hành |
| Integrity | Duplicate/missing references | Tính đúng dữ liệu |
| Recovery | Restore time, data loss window | RTO/RPO thực tế |

**Không tối ưu chỉ theo P50 latency** nếu người dùng thường gặp P99 rất cao.

### 23.3. Một ví dụ benchmark đúng đối tượng

Workload:
- 70% GET lesson theo ID.
- 20% list lesson theo course/status.
- 8% update progress.
- 2% traverse prerequisites depth 1–4.

Có thể benchmark ít nhất:
1. Document DB với index ID, (courseId,status,position).
2. KV cho GET theo key và index phụ nếu list query yêu cầu.
3. Graph DB với unique node ID và adjacency traversal.
4. Relational DB với bảng, keys, JOIN/recursive query.

Không so sánh các hệ với **tính năng khác nhau** mà bỏ qua 20% list query hoặc 8% update; hệ thắng GET 70% có thể thua tổng workload vì sai index/query.

### 23.4. Benchmark phải giữ cùng điều kiện

- Cùng dữ liệu hoặc phân phối tương đương.
- Cùng số concurrent connections.
- Cùng khối lượng và payload.
- Cùng độ mới/consistency yêu cầu.
- Cùng khả năng retry và transaction.
- Cùng warm-up và monitoring overhead.
- Ghi rõ hardware/network/storage.
- Kiểm tra tất cả result có đúng và không bị mất record.

Không được so một DB cấu hình durability yếu với một DB flush/replicate mạnh rồi kết luận hệ thứ nhất “tốt hơn tuyệt đối” chỉ vì latency thấp hơn. **Phải so với cùng cam kết tính đúng**.

### 23.5. Kiểm thử các query/constraint

Với mô hình học tập, test:
- GET tồn tại/không tồn tại.
- Tenant isolation.
- Document optional/missing/null.
- Unique enrollment.
- Concurrent progress updates.
- Cập nhật tác giả và snapshot.
- Graph cycle detection.
- Dangling references.
- Multi-hop path với high-degree node.
- Pagination khi dữ liệu đang thay đổi.
- Cache invalidate khi đổi trạng thái private.
- Projection lag và event out of order.
- Restore khi source và read model khác version.

Test correctness không đồng nghĩa chỉ nhận HTTP 200; phải kiểm tra **bất biến nghiệp vụ và nội dung kết quả**.

### 23.6. Thử lỗi khi ghi nhiều store

Có thể fault-inject theo từng điểm:

~~~text
1. Source DB write thành công, outbox write lỗi
2. Transaction rollback
3. Event bus không truy cập được
4. Projection worker crash trước apply
5. Projection worker crash sau apply trước checkpoint
6. Event version 4 đến trước version 3
7. Graph replica chưa đồng bộ
8. Cache giữ giá trị cũ sau delete
9. Source restore về snapshot cũ
10. Một shard mất kết nối
~~~

Mỗi bước cần xác định expected result/recovery. **Outbox trong cùng transaction với source** có thể làm bước 1 không commit được khi giao dịch được thiết kế đúng, nhưng đường phát message ra bên ngoài vẫn có retry/duplicate và cần idempotency.

### 23.7. Kiểm tra kết quả trước tối ưu

Một query trả trong 2 ms nhưng tiết lộ tiến độ người học khác trường là **không chấp nhận được**. Một hệ cho phép hai enrollment trùng làm sai báo cáo cũng không tốt chỉ vì throughput cao.

Thứ tự quyết định:
1. Đáp ứng quyền và tính đúng.
2. Đáp ứng yêu cầu bền vững/phục hồi.
3. Đáp ứng latency/throughput theo workload.
4. Tối ưu chi phí và độ phức tạp vận hành.

## 24. Các ngộ nhận thường gặp và cách sửa

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách hiểu đúng |
| --- | --- | --- |
| “Dữ liệu là JSON nên phải dùng document DB” | JSON là định dạng biểu diễn | Chọn DB theo query và workload |
| “Document nghĩa là file JSON trên đĩa” | Database có index, engine và storage riêng | Document là mô hình logic |
| “Schema-less nghĩa là không cần schema” | Ứng dụng vẫn có hợp đồng field/type/version | Validate và migrate có chủ đích |
| “Mọi trường lồng nhau đều nên embed” | Array có thể lớn vô hạn và tạo write hotspot | Xét cardinality, update và vòng đời |
| “Reference luôn chậm hơn embed” | Index, cache và query shape quyết định | Benchmark trên workload thật |
| “Denormalization luôn sai” | Có thể là read model/snapshot có chủ đích | Xác định source và cập nhật |
| “Document DB chỉ lookup được theo ID” | Nhiều hệ có secondary index và aggregate | Xem capability từng sản phẩm |
| “Có index thì query nào cũng nhanh” | Selectivity, sort, result size và planner | Dùng explain và đo |
| “Index càng nhiều càng tốt” | Tốn disk/RAM và chi phí ghi | Lập index theo access pattern |
| “Projection luôn tránh đọc document gốc” | Tùy covering index và engine | Giảm payload khác với 0 disk I/O |
| “Pagination offset triệu record là miễn phí” | Có thể phải bỏ qua nhiều record | Cân nhắc cursor/keyset |
| “KV GET luôn O(1) tuyệt đối” | Cache, đĩa, mạng, shard, value size ảnh hưởng | Phân biệt trung bình index và latency |
| “KV store không thể có index phụ” | Một số có range/secondary index | Kiểm tra API cụ thể |
| “SET rồi GET là bảo đảm không mất dữ liệu” | Persistence/write acknowledgment tùy cấu hình | Xác định durability |
| “TTL xóa sạch ngay cả backup” | Expiration logic khác retention vật lý | Thiết kế lifecycle |
| “GET rồi SET counter là atomic” | Concurrent worker có thể lost update | Atomic increment/CAS/transaction |
| “SETNX đủ bảo đảm thanh toán đúng một lần” | Crash sau external commit có thể gây lặp | Idempotency end-to-end |
| “Cache luôn có dữ liệu đúng” | Eviction, stale read, stampede | Có source-of-truth và cache miss path |
| “Đã có graph DB thì mọi quan hệ phải là graph” | JOIN một bước có thể rất đơn giản | Dùng theo truy vấn cần traversal |
| “Graph DB làm mọi BFS nhanh” | Path explosion, high-degree, cross-shard | Depth/index/limit và benchmark |
| “Duyệt 2 bước và 10 bước có chi phí tương tự” | Fan-out có thể tăng cực nhanh | Xét branching và kết quả |
| “Cạnh REQUIRES không cần chiều” | Đổi chiều đổi nghĩa nghiệp vụ | Xác định source/target |
| “Graph tự cấm cycle trong prerequisites” | Nhiều engine cho phép chu trình | Validate và giao dịch phù hợp |
| “Property graph và RDF là một model” | Ngữ nghĩa và query khác nhau | Phân biệt property graph, RDF |
| “Graph chỉ dùng cho social network” | Dependency, route và permission cũng là graph | Xem nhu cầu nhiều bước |
| “NoSQL là không có ACID” | Nhiều sản phẩm hỗ trợ transaction | Xem scope/contract |
| “Relational không duyệt được graph” | Recursive CTE và extension có thể làm được | So query plan thật |
| “Atomic một document bảo vệ mọi document khác” | Ranh giới atomicity có giới hạn | Phân tích cross-record invariant |
| “Kiểm tra unique trong code là đủ” | Check-then-insert có race | Unique constraint |
| “Eventual consistency luôn sai” | Một số read model chậm được chấp nhận | Đặt freshness contract |
| “Eventual nghĩa replica hội tụ tức thì” | Có lag/conflict/failure | Version, retry và đối soát |
| “Replica là backup” | Xóa nhầm có thể replicate | Backup/PITR và thử restore |
| “Có backup là RTO đã đảm bảo” | Restore có thể rất lâu | Đo và diễn tập phục hồi |
| “Ghi hai DB liên tiếp là transaction” | Crash giữa hai ghi để lại bất đồng | Outbox/reconciliation |
| “Outbox là exactly-once toàn hệ” | Message có thể được phát lại | Idempotent consumer |
| “Graph projection luôn là trạng thái mới nhất” | Event lag và out-of-order | Version/watermark |
| “Sharding tự sửa mọi query chậm” | Hot shard và scatter-gather | Shard key theo workload |
| “Mã hóa DB làm API không thể lộ dữ liệu” | API có quyền vẫn có thể trả sai | Authorization/projection |
| “Tenant ID trong key tự cách ly tenant” | Tên key không phải kiểm tra quyền | Thực thi authorization |
| “Benchmark GET đại diện mọi truy vấn” | List/traversal/update khác nhiều | Benchmark query mix |
| “Sản phẩm phổ biến nhất luôn phù hợp nhất” | Team, cost, migration và correctness khác | Chọn giải pháp theo nhu cầu |

### 24.1. Thông số sản phẩm và tính chất mô hình khác nhau

Khi nói một hệ “thường nhanh cho GET theo key” hoặc “có thể tạo index”, ta đang đề cập tới **cách tổ chức truy cập**. Một sản phẩm cụ thể có:
- Query syntax và planner riêng.
- Index types và storage engine riêng.
- Transaction/consistency scope riêng.
- Cơ chế replication và backup riêng.
- Những giới hạn document/record/path khác nhau.
- Khả năng ACL, auditing và encryption khác nhau.

Vì thế **không đưa ra cam kết tốc độ hoặc tính đúng chỉ từ nhãn KV/document/graph**. Khi triển khai thực tế phải dùng tài liệu phiên bản được hỗ trợ và benchmark phù hợp.

## 25. Quy trình chọn mô hình theo dự án

### 25.1. Bước 1 — Nêu yêu cầu nghiệp vụ

Ví dụ:
- Học viên tải nhanh bài học.
- Một lần hoàn thành lesson không được tính hai lần.
- Graph prerequisites không được có cycle.
- Phiên đăng nhập có thể thu hồi.
- Dữ liệu private không được lộ từ search index cũ.

**Không bắt đầu bằng sản phẩm** trước khi định nghĩa điều hệ thống cần bảo đảm.

### 25.2. Bước 2 — Lập bảng access patterns

Cần ghi:
- Input key/filter.
- Output một record, một trang, một path hay aggregate.
- Read/write ratio và giờ cao điểm.
- Sort/pagination/depth.
- Data size/cardinality.
- P95/P99 latency.
- Mức freshness/consistency.
- Transaction, authorization, retention.

Ví dụ:

| Access pattern | Mức quan trọng | Ứng viên tự nhiên |
| --- | --- | --- |
| GET session theo ID | Rất cao | KV hỗ trợ TTL |
| GET lesson theo ID | Rất cao | Document/relational |
| LIST theo course/status | Cao | Document/relational + index |
| Ghi completion duy nhất | Rất cao về tính đúng | Record + unique/transaction |
| Duyệt prerequisites nhiều tầng | Cao | Graph hoặc recursive query |
| Tìm kiếm tiêu đề/nội dung | Trung bình | Full-text index/search |
| Thống kê lượt xem theo tuần | Trung bình | Aggregation/time-series |

### 25.3. Bước 3 — Vẽ entity và quan hệ

Với mỗi entity/edge:
- ID duy nhất trong phạm vi nào?
- Những field bắt buộc và phiên bản?
- Cardinality bounded hay unbounded?
- Đối tượng nào thay đổi cùng nhau?
- Có được xóa không, có cần lịch sử?
- Các điều kiện quyền nào phải thỏa?

Nếu không biết mỗi khóa có thể chứa 20 hay hai triệu enrollment, **chưa nên nhúng toàn bộ enrollment vào document khóa học**.

### 25.4. Bước 4 — Xác định transaction boundary

Những thao tác nào phải commit cùng nhau:
- Ghi enrollment và giảm suất còn lại.
- Đánh dấu completion và cấp chứng chỉ.
- Đổi quyền bài học và ẩn khỏi truy vấn công khai.
- Tạo submission metadata và lưu ý định chấm bài.
- Thêm prerequisite không tạo cycle.

Nếu các thay đổi nằm ở nhiều DB, cần workflow/outbox/idempotency/compensation. **Không xem nhiều write rời là một transaction nguyên tử**.

### 25.5. Bước 5 — Thiết kế đường truy cập chính

Với mỗi query:
1. Bắt đầu ở index/key nào?
2. Có bao nhiêu lookup/round trip?
3. Có sort/filter/aggregation không?
4. Truy vấn multi-hop có depth và fan-out bao nhiêu?
5. Result size có giới hạn không?
6. Có cần dữ liệu mới nhất không?
7. Có phải truy cập nhiều shard không?
8. Cache có được phép trả dữ liệu cũ không?

Đây là cách nối mô hình dữ liệu với **cấu trúc dữ liệu và độ phức tạp thuật toán**.

### 25.6. Bước 6 — Thiết kế đường lỗi

Thử các tình huống:
- DB restart trong lúc ghi.
- Replica trễ.
- KV cache mất sạch.
- Event duplicate/out of order.
- Graph projection chậm.
- Timeout sau khi tác vụ ngoài có thể đã commit.
- Quyền private mới chưa lan sang cache.
- Restore source về snapshot cũ.

Thiết kế phải có câu trả lời cho **khôi phục và sai lệch dữ liệu**, không chỉ đường thành công.

### 25.7. Bước 7 — Chọn giải pháp đơn giản nhất có thể đáp ứng

Hỏi:
- Một relational DB với JSON/index/recursive query có đủ không?
- KV chỉ nên là cache hay nguồn dữ liệu chính?
- Query multi-hop có phổ biến đủ để vận hành graph DB riêng?
- Search engine có thật sự cần?
- Team có đủ năng lực quản lý nhiều service, backup và monitor không?

Không có lợi ích tự động chỉ vì dùng nhiều loại database. **Tổng độ phức tạp vận hành cũng là chi phí của thiết kế**.

### 25.8. Bước 8 — Prototype theo workload và kiểm tra tính đúng

Chạy những query và mutation chính trên dữ liệu đại diện:
- Point lookup và large-value read.
- List/filter/sort/pagination.
- Concurrent progress updates.
- Graph traversal với supernode và cycle.
- Cache invalidation.
- Data migration.
- Failure injection/replica lag.
- Backup/restore rehearsal.

So với latency, throughput, consistency, RAM/disk và **kết quả có đúng không**.

### 25.9. Bước 9 — Tài liệu hóa trade-off

Ví dụ một quyết định kiến trúc:

~~~text
Yêu cầu:
  GET lesson theo ID
  LIST theo course/status
  TRAVERSE prerequisites depth 1..5
  Đổi quyền public/private phải được thực thi kịp thời

Lựa chọn ban đầu:
  Document DB cho lesson metadata
  KV cache/session với nguồn sự thật rõ
  Prerequisite relation tại nguồn có giao dịch
  Chỉ dựng graph read model khi workload chứng minh nhu cầu

Đổi lại:
  Thiết kế composite index cho LIST
  Có cache staleness và invalidation
  Graph projection nếu thêm sau cần event/version/repair

Cần đo:
  P95/P99 lookup/list
  Query depth và degree distribution
  Update rate và cost
  Recovery time
~~~

Lưu lại những giả định **nếu thay đổi thì phải đánh giá lại kiến trúc**.

### 25.10. Bước 10 — Giám sát sau triển khai

Theo dõi:
- Latency/query plan theo truy vấn.
- Document/value size.
- Index usage và write amplification.
- Node/edge counts và high-degree nodes.
- Hot key/shard.
- Replication lag và projection watermark.
- Error/timeout/retry.
- Dangling refs và dữ liệu trùng.
- Backup success/restore readiness.
- Authorization denials/audit.

Một thiết kế phù hợp với 10.000 records có thể cần xem lại ở 10 triệu. **Data modeling là công việc duy trì theo workload**, không phải chọn xong một lần rồi bỏ qua.

## 26. Bài tập thực hành và hướng giải

### Bài tập 1 — Chọn mô hình theo thao tác

Một hệ thống cần thực hiện ba việc:

A. Tra session từ một session ID đã biết.

B. Hiển thị tiêu đề, tóm tắt và vài tài nguyên của một lesson theo lesson ID.

C. Tìm tất cả lesson cần học trước L10 qua nhiều tầng REQUIRES.

Hãy gợi ý mô hình lưu/truy cập tương ứng.

**Hướng giải:** A phù hợp **key–value exact lookup** với TTL nếu cần; B phù hợp **document** có các trường được đọc chung, hoặc relational khi sẵn có; C phù hợp **graph traversal** hoặc recursive relational query. Không phải bắt buộc dùng ba DB riêng. Nên so nhu cầu query, tính đúng và vận hành trước khi quyết định sản phẩm.

### Bài tập 2 — JSON có quyết định DB không?

Một API trả JSON cho mọi response. Team kết luận phải dùng document database. Lập luận có hợp lệ không?

**Đáp án:** Không. **JSON là định dạng dữ liệu trao đổi**, còn DB model quyết định schema, index, query, transaction và lưu trữ. Một relational DB, key–value hoặc graph DB cũng có thể trả kết quả được serialize thành JSON. Quyết định DB phải dựa trên **access patterns** và yêu cầu khác.

### Bài tập 3 — Khóa ghép không mơ hồ

Một lập trình viên tạo key bằng studentId + courseId không có dấu phân tách. Hãy chỉ ra rủi ro và sửa.

**Đáp án:** Các cặp ("ab","c") và ("a","bc") cùng tạo khóa "abc". Cần encoding không mơ hồ, ví dụ **length-prefixed components**, tuple serialization có cấu trúc hoặc delimiter có escaping rõ. Key cũng cần namespace loại dữ liệu và tenant khi phù hợp.

### Bài tập 4 — TTL và quyền truy cập

Session hết hạn sau một giờ. Có thể chỉ dựa vào việc key còn tồn tại để xác định mọi quyền của học viên không?

**Đáp án:** Không. TTL quản lý vòng đời phiên theo thiết kế, nhưng còn phải xác thực token, danh tính, trạng thái thu hồi, scope và quyền hiện tại. Nếu quyền bị thu hồi, cache session cũ có thể vẫn chứa thông tin chưa mới; cần **revalidation/versioning/invalidation** theo yêu cầu an toàn.

### Bài tập 5 — Atomic counter

Hai request đọc viewCount=20 rồi cùng SET viewCount=21. Kết quả kỳ vọng sau hai lượt xem là bao nhiêu? Tại sao bị sai và khắc phục thế nào?

**Đáp án:** Nếu cần đếm hai lượt độc lập, kỳ vọng **22**. Kết quả 21 là lost update do read–modify–write cạnh tranh. Dùng **atomic increment**, compare-and-swap hoặc transaction thích hợp. Nếu lượt xem có thể retry/trùng, cần thêm sự kiện có ID và chính sách dedup.

### Bài tập 6 — Giá trị 0 và cache miss

Cache.get(key) trả None khi key không có, nhưng ứng dụng cũng cho phép lưu giá trị None. Tại sao code if cached is None: query DB có thể không tối ưu?

**Đáp án:** Không phân biệt được **value hợp lệ None** và cache miss, nên tiếp tục query DB mỗi lần. Dùng sentinel riêng, kết quả kiểu (hit,value) hoặc encoding cho negative caching theo giao diện store. Cache miss là **trạng thái tra cứu**, không phải giá trị nghiệp vụ bất kỳ.

### Bài tập 7 — Embedding

Một lesson có tối đa ba resource nhỏ, luôn được hiển thị cùng title; resource chỉ sửa khi lesson được biên tập. Embed hay reference có lợi hơn?

**Hướng giải:** **Embed** có thể hợp lý vì số resource nhỏ, bounded và thường đọc cùng nhau. Nhưng nếu mỗi resource là asset có vòng đời độc lập hoặc metadata được nhiều lesson dùng chung, reference có thể phù hợp hơn. Nêu rõ giả định về kích thước và cập nhật.

### Bài tập 8 — Unbounded array

Một Course document nhúng danh sách ID của hai triệu học viên đăng ký. Liệt kê ít nhất ba vấn đề.

**Đáp án:** Document size/serialization lớn; nhiều cập nhật cùng document tạo hotspot; khó index/paginate và phân quyền; có thể chạm giới hạn DB; xóa/sửa một enrollment phức tạp. Tách enrollment thành record/edge riêng và lập index theo studentId/courseId phù hợp.

### Bài tập 9 — Composite index

Truy vấn thường xuyên:

~~~text
Filter: courseId = C7 AND status = published
Sort: position ASC, lessonId ASC
Limit: 20
~~~

Hãy đề xuất một index ứng viên.

**Hướng giải:** Index compound bắt đầu bằng **(courseId, status, position, lessonId)** là ứng viên nếu hệ và planner hỗ trợ kiểu lọc/sort ấy. Cần đo explain trên dữ liệu thật; thứ tự index cụ thể, phân phối và sort semantics phụ thuộc DBMS.

### Bài tập 10 — Projection

Document bài học chứa Markdown 5 MB. Trang catalog chỉ cần title và duration. Lợi ích của projection là gì? Nó có loại bỏ mọi I/O đĩa không?

**Đáp án:** Projection có thể giảm bytes serialization/transfer và memory ứng dụng. Không bảo đảm loại bỏ toàn bộ I/O đĩa; cần **covering index hoặc cách lưu vật lý phù hợp** để đọc không cần một số dữ liệu gốc trong hệ cụ thể.

### Bài tập 11 — Cursor phân trang

Sắp xếp bài theo updatedAt DESC. Nhiều bài có cùng timestamp. Nếu cursor chỉ chứa updatedAt, có nguy cơ gì?

**Đáp án:** Có thể bỏ qua hoặc lặp record giữa các trang do thứ tự không xác định hoàn toàn. Thêm **tie-breaker duy nhất** như lessonId vào sort và cursor, và dùng điều kiện keyset theo cùng thứ tự. Với dữ liệu thay đổi đồng thời, còn phải quy định snapshot/consistency.

### Bài tập 12 — Atomic document vs transaction

API cần tạo Submission document và giảm số lượt nộp ở Student document. Database bảo đảm atomic update trong một document. Như vậy hai bước đã nguyên tử chưa?

**Đáp án:** Chưa. Hai document là hai ranh giới cập nhật; cần multi-document transaction nếu sản phẩm hỗ trợ, hoặc thiết kế nghiệp vụ khác như state machine/compensation với bất biến được bảo vệ. **Atomicity của từng document không tự nối thành atomicity xuyên document**.

### Bài tập 13 — Unique constraint

Hai web worker cùng kiểm tra chưa có enrollment (U42,C7), rồi đều insert. Nếu chỉ kiểm tra ở code thì có thể xảy ra gì?

**Đáp án:** Cả hai có thể cùng thấy chưa tồn tại và tạo record trùng. Cần **unique constraint/index** theo cặp ở nguồn dữ liệu có thẩm quyền, kết hợp transaction hoặc upsert có điều kiện theo DB, xử lý duplicate response.

### Bài tập 14 — Hướng cạnh

Quy ước L10 REQUIRES L03 nghĩa là L03 phải được học trước L10. Nếu muốn tìm bài **phụ thuộc vào L03**, truy vấn nên đi theo hướng nào?

**Đáp án:** Đi **ngược** cạnh REQUIRES từ L03 để tìm các bài có cạnh hướng về L03, chẳng hạn L10. Nếu đi từ L03 theo chiều REQUIRES, ta tìm prerequisites của L03, không phải những bài phụ thuộc vào nó.

### Bài tập 15 — Reachability

Graph có các cạnh:

~~~text
L10 -> L05
L10 -> L07
L05 -> L01
L07 -> L01
L07 -> L03
~~~

Theo ý nghĩa “bài bên trái yêu cầu bài bên phải”, tập prerequisites trực tiếp và gián tiếp của L10 là gì?

**Đáp án:** Trực tiếp: **L05, L07**. Gián tiếp thêm: **L01, L03**. Tập không trùng là {L05,L07,L01,L03}; L01 có hai đường đến nhưng chỉ là **một lesson** trong tập kết quả. Query cần DISTINCT/visited theo yêu cầu.

### Bài tập 16 — Detect cycle

Một author thêm cạnh L01 REQUIRES L10 vào graph ở bài 15. Có tạo cycle không?

**Đáp án:** Trước đó đã có đường L10 -> L05 -> L01. Thêm L01 -> L10 tạo chu trình **L10 -> L05 -> L01 -> L10**. Nếu domain yêu cầu DAG, phải từ chối hoặc xử lý cập nhật; kiểm tra và ghi cần được phối hợp để không có race giữa nhiều author.

### Bài tập 17 — BFS và đường đi ngắn nhất

Trong graph không trọng số, BFS từ L10 đến L01 tìm đường mấy cạnh trong dữ liệu bài 15? Có thể áp dụng y nguyên khi cạnh có trọng số thời gian học khác nhau không?

**Đáp án:** Đường ngắn nhất theo số cạnh là **2 cạnh** (qua L05 hoặc L07). Nếu cạnh có trọng số không đồng nhất, BFS không tối ưu tổng trọng số; cần thuật toán phù hợp như Dijkstra khi trọng số không âm, cùng mô hình chi phí được định nghĩa đúng.

### Bài tập 18 — Degree lớn

Một đỉnh Topic có 100.000 Lesson kết nối tới nó. Vì sao query “tất cả lesson kề Topic” có thể chậm dù graph DB có adjacency index tốt?

**Đáp án:** Số kết quả rất lớn, cần duyệt/serialize/truyền và có thể lọc 100.000 edge/node. Index giúp **tìm danh sách kề** chứ không biến việc xử lý 100.000 phần tử thành O(1). Cần filter, limit, phân trang hoặc read model chuyên dụng theo truy vấn.


### Bài tập 19 — Graph hay relational?

Ứng dụng có bảng enrollments và cần lấy những khóa học của một học viên, chỉ một JOIN. Có bắt buộc triển khai graph database không?

**Đáp án:** Không. Một relational query với index phù hợp có thể đáp ứng tốt. Graph trở thành ứng viên đáng xem khi **nhiều bước quan hệ và pattern traversal** là workload quan trọng, nhưng vẫn phải đo chi phí và tính đúng. Không chọn công nghệ chỉ vì entity có quan hệ.

### Bài tập 20 — Hot key

Một key catalog:featured nhận 200.000 GET/giây, trong khi phần lớn key khác rất ít được đọc. Nêu cách giảm nghẽn và rủi ro cần xét.

**Hướng giải:** Có thể cache ở CDN/app, dùng read replicas nếu consistency phù hợp, tách response lớn, giới hạn số request bất thường hoặc precompute. Phải xem invalidation và freshness của catalog, không nhân bản key một cách không kiểm soát làm trả nội dung sai giữa các node.

### Bài tập 21 — Chọn shard key

Cơ sở dữ liệu bài học có query chính theo courseId và list các bài của một khóa. Chọn shard theo lessonId ngẫu nhiên có thể dẫn đến loại truy vấn gì?

**Đáp án:** Có thể tạo **scatter-gather** qua nhiều shard khi query chỉ có courseId, nếu hệ không có secondary routing/index phù hợp. Shard theo courseId có thể tăng locality nhưng tạo hotspot cho khóa cực lớn. Cần đánh giá **phân phối dữ liệu và truy vấn** trước khi chọn.

### Bài tập 22 — Replica stale và read-your-writes

Học viên vừa đổi displayName rồi trang hồ sơ tải từ replica có độ trễ 3 giây vẫn hiện tên cũ. Đó là lỗi loại nào? Nêu hai cách giảm ảnh hưởng.

**Đáp án:** Đó có thể là **stale read** do replication lag, vi phạm kỳ vọng read-your-writes của UI. Có thể đọc từ node/consistency level phù hợp hoặc dùng version/session guarantees; cũng có thể trả dữ liệu vừa ghi trong response và đối soát sau, nếu hợp đồng cho phép. Không chỉ thêm TTL cache lớn hơn.

### Bài tập 23 — Outbox

Service cập nhật Lesson L10 trong source DB rồi phát event lên queue. Nếu process crash giữa hai bước, điều gì có thể xảy ra? Outbox giúp gì?

**Đáp án:** Source đã cập nhật nhưng event chưa được phát, khiến graph/search read model không được cập nhật. Với **transactional outbox**, cập nhật source và outbox event được commit cùng transaction của một DB phù hợp. Worker sau đó phát event; vẫn có khả năng phát lặp nên consumer phải idempotent và xử lý version.

### Bài tập 24 — Event out of order

Graph projection nhận event version 5 trước version 4 cho cùng L10. Nếu áp version 4 sau version 5, lỗi gì có thể xảy ra?

**Đáp án:** Trạng thái mới bị **ghi đè bởi phiên bản cũ**, khiến graph lệch source. Có thể chỉ apply event nếu version mới hơn, giữ thứ tự theo aggregate key hoặc fetch state mới nhất từ nguồn; cần idempotency và quy trình xử lý gaps.

### Bài tập 25 — Write skew

Hai người trực hỗ trợ đều thấy người còn lại đang trực rồi cùng tắt trạng thái trực của chính mình trong hai transaction. Kết quả cả hai đều off_call vi phạm điều kiện “luôn có ít nhất một người trực”. Một atomic update trên mỗi record có đủ không?

**Đáp án:** Không. Bất biến liên quan **hai record**. Cần serializable transaction, một record điều phối/constraint thích hợp hoặc giao thức đảm bảo một trong hai update bị từ chối nếu làm mất người trực cuối cùng. Isolation và contention handling là trọng tâm.

### Bài tập 26 — Replication và backup

Một user xóa nhầm khóa học C7; sự kiện xóa được replicate tới ba replica. Có thể dùng replica đang đồng bộ để chắc chắn khôi phục khóa học không?

**Đáp án:** Không. Replica có thể đã nhận thao tác xóa. Cần **backup, PITR, event log phục hồi hoặc chính sách soft-delete/undo** theo thiết kế. Replication hỗ trợ một số lỗi node, không phải bản lưu độc lập chống thao tác sai.

### Bài tập 27 — Migration không gián đoạn

Hệ đang dùng trường durationMinutes, bản mới muốn durationSeconds. Hãy sắp xếp các bước nâng cấp có kiểm soát.

**Hướng giải:** 
1. Mở rộng code/schema để đọc cả hai.
2. Ghi trường mới theo quy tắc tương thích.
3. Backfill bản cũ theo batch có checkpoint.
4. Kiểm tra giá trị quy đổi (nhân 60) và query/index.
5. Chuyển reader/write path sang trường mới khi đã đủ dữ liệu.
6. Theo dõi lỗi, có rollback.
7. Chỉ bỏ trường cũ khi tất cả consumer hỗ trợ và dữ liệu đã được xác minh.

### Bài tập 28 — Quyền riêng tư và graph

Một ứng dụng cho học viên tìm “bạn của bạn đang học khóa nào”. Chỉ kiểm tra quyền truy cập của học viên bắt đầu truy vấn có đủ để bảo vệ thông tin không?

**Đáp án:** Không. Cần kiểm tra **quyền hiển thị quan hệ và thuộc tính ở các node/edge được duyệt**, tình trạng private, tenant boundary và những cache/read models. Một path reachable không tự đồng nghĩa người gọi được biết sự tồn tại của từng quan hệ.

### Bài tập 29 — Benchmark công bằng

Đội A đo 10 triệu GET key nhỏ đã cache nóng; đội B đo query JOIN/graph traversal trên dữ liệu lớn với cache lạnh. Có thể dùng hai số P50 ấy để kết luận DB A tốt hơn DB B cho mọi workload không?

**Đáp án:** Không. Khác query, dữ liệu, cache, resource và cả tính đúng cần bảo đảm. Cần **cùng workload mix, result size, concurrency, index, consistency/durability contract** và điều kiện benchmark có thể đối chiếu. Một phép đo chỉ trả lời câu hỏi nó được thiết kế để đo.

### Bài tập 30 — Thiết kế tổng hợp cho nền tảng học tập

Một nền tảng có:
- 500.000 học viên, 10.000 khóa học.
- Truy vấn session theo ID ở mọi request.
- Trang bài học đọc nhiều field cùng nhau.
- Mỗi học viên cập nhật progress thường xuyên.
- Một số lesson có prerequisites nhiều tầng.
- Cần bảo đảm enrollment duy nhất, cấp chứng chỉ đúng một lần.
- Dữ liệu private phải được bảo vệ ngay cả khi cache/search trễ.
- Muốn chi phí vận hành thấp trong giai đoạn đầu.

Hãy đề xuất **mô hình logic, nguồn sự thật, chỉ mục, cách đảm bảo tính đúng và hướng mở rộng**. Không bắt buộc một sản phẩm cụ thể.

**Hướng giải tham khảo:**

**1. Session:** Một key–value cache/store hỗ trợ lookup theo key và TTL có thể phù hợp, nhưng phải xác định cách xác thực, thu hồi, bảo vệ secret và điều kiện khi cache/store mất.

**2. Lesson metadata:** Document/relational record theo lessonId, có index phục vụ (courseId,status,position). Tài nguyên nhỏ bounded có thể embed; file video lớn dùng storage chuyên dụng và chỉ lưu asset ID.

**3. Progress:** Lưu record theo studentId/courseId/lessonId với unique constraint/idempotency cho completion. Một read model tổng hợp completedCount có thể được duy trì theo transaction hoặc event/version, nhưng không được đếm trùng khi retry.

**4. Enrollment/chứng chỉ:** Nguồn sự thật có transaction và ràng buộc unique; nếu cấp chứng chỉ là tác dụng nghiệp vụ quan trọng, cần đảm bảo theo ID/quy tắc trạng thái, không chỉ khóa trong một web process.

**5. Prerequisites:** Biểu diễn các cạnh lesson REQUIRES lesson với nghĩa rõ, kiểm tra cycle. Ban đầu có thể dùng bảng quan hệ và recursive query nếu đủ; chỉ thêm graph read model khi query nhiều bước thật sự là trọng tâm hoặc performance cần thiết.

**6. Authorization:** Kiểm tra tại source-of-truth/đường có consistency đủ cho thao tác private; không để cache chậm làm lộ dữ liệu. API kiểm tra quyền tenant và từng tài nguyên.

**7. Vận hành:** Index theo query thực, đo P95/P99/throughput, backup/PITR, test restore, monitoring cache miss và graph projection lag. Khi quy mô lớn, có thể tách cache/search/graph projection với outbox, version và reconcile.

**Kết luận:** Có nhiều đáp án hợp lệ. Một kiến trúc đơn giản ban đầu dùng **một relational hoặc document DB có transaction/queries phù hợp và cache KV nhỏ** có thể tốt hơn triển khai ba DB đầy đủ ngay. Chỉ tách thành nhiều hệ khi có bằng chứng lợi ích vượt chi phí đồng bộ/vận hành.

## 27. Tổng kết

Ba mô hình được nhấn mạnh trong bài có **trọng tâm truy cập khác nhau**:

- **Key–value:** Tìm một value từ key đã biết, phù hợp cho lookup điểm, phiên, cache hoặc một số trạng thái/bộ đếm khi store hỗ trợ thao tác cần thiết. Nhưng không tự có secondary query, transaction xuyên key hay độ bền qua crash theo mọi cấu hình.
- **Document:** Đóng gói nhóm field và nested objects được đọc/cập nhật cùng nhau, có thể lọc/sort theo field nếu index phù hợp. Cần quyết định **embed hay reference** dựa trên cardinality, vòng đời, tần suất cập nhật và transaction boundary.
- **Graph:** Biểu diễn đỉnh/cạnh/thuộc tính và truy vấn quan hệ nhiều bước, path, dependency. Nhưng cần node identity, direction, uniqueness, cycle checks, index bắt đầu, giới hạn traversal và cơ chế quyền trên quan hệ.

**Không một mô hình nào thắng mọi truy vấn.** Cùng một domain có thể được lưu bằng SQL, document, key–value hoặc graph; sự khác biệt xuất hiện ở query/access path, chi phí cập nhật, integrity và đặc tính hệ quản trị. Một truy vấn một JOIN có thể phù hợp hơn với relational; một multi-hop traversal phức tạp có thể thuận tiện trong graph; một exact-key session lookup có thể đơn giản trong KV; một bài học chứa nhiều field liên quan có thể hợp document.

Mỗi lựa chọn phải giữ **tính đúng nghiệp vụ trước khi tối ưu**. Cần phân biệt:
1. Atomicity của một key/document với transaction xuyên nhiều record.
2. Visibility/read-your-writes với durability sau crash.
3. Replication với backup/restore.
4. Cache/read model với source of truth.
5. Truy vấn graph reachable với quyền được phép thấy dữ liệu.
6. Mô hình logic với index, physical storage và network costs.

Đối với hệ thống học tập, cách làm hiệu quả thường bắt đầu bằng **bảng access patterns và bất biến**: ai đọc gì, theo khóa hay theo điều kiện, có cần duyệt nhiều bước không, dữ liệu có thể cũ bao lâu, thao tác nào phải commit cùng nhau, và thất bại cần phục hồi như thế nào.

Khi thiết kế, hãy luôn tự hỏi: **“Tôi biết khóa hay cần lọc?”, “Kết quả là một object, một danh sách hay một đường đi?”, “Quan hệ có nhiều tầng không?”, “Dữ liệu sẽ lớn và thay đổi theo chiều nào?”, “Ai giữ nguồn sự thật?”, “Index và transaction nào giữ tính đúng?”, “Có được phép trả dữ liệu cũ không?”, “Khi một store hỏng hoặc đồng bộ trễ, người dùng sẽ thấy gì?”**.

Trả lời được những câu hỏi ấy giúp lựa chọn **mô hình tài liệu, khóa–giá trị, đồ thị hoặc quan hệ** dựa trên nhu cầu truy cập cụ thể, đồng thời xây dựng hệ thống dữ liệu bền vững **dễ hiểu, an toàn, có thể kiểm chứng và có khả năng phát triển theo quy mô thực tế**.