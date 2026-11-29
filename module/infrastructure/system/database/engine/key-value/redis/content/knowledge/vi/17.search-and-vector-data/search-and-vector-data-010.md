# Lựa chọn chỉ mục FLAT hoặc HNSW trong Redis Search

## 1. Bài toán: tìm những vector gần nhất với truy vấn

Trong một nền tảng học tập, Redis có thể lưu metadata của bài học, cache, session, bộ đếm, Streams và các biểu diễn vector (*embedding*) của nội dung. Một embedding thường là một dãy số do mô hình máy học sinh ra. Các bài học có ý nghĩa tương tự thường có vector gần nhau theo một phép đo khoảng cách.

Giả sử dịch vụ cần tìm 10 bài học tương tự câu hỏi của người dùng trong tập 2 triệu bài. Hai hướng xử lý chính là:

- **FLAT:** so sánh vector truy vấn với các vector ứng viên theo hướng tìm kiếm chính xác (*exact nearest neighbors*).
- **HNSW:** duy trì một đồ thị láng giềng nhiều tầng để tìm kiếm gần đúng (*approximate nearest neighbors, ANN*) nhanh hơn trên nhiều workload.

Chọn nhầm cấu trúc có thể dẫn đến hai loại vấn đề: FLAT phải tính quá nhiều khoảng cách khi dữ liệu lớn, hoặc HNSW trả kết quả thiếu láng giềng tốt nhất do đánh đổi độ chính xác lấy tốc độ.

**Mục tiêu học tập:** giải thích sự khác nhau giữa FLAT/HNSW; hiểu `KNN`, `DIM`, `TYPE`, `DISTANCE_METRIC`, `M`, `EF_CONSTRUCTION`, `EF_RUNTIME`; tạo ví dụ chỉ mục và truy vấn; đánh giá recall, latency, RAM, tác động bộ lọc metadata; đưa ra lựa chọn có căn cứ cho ứng dụng Java.

**Phạm vi:** phần tìm kiếm vector yêu cầu Redis server có **Redis Query Engine/khả năng Search với vector indexing** (chẳng hạn triển khai Redis Stack, RediSearch hoặc bản Redis có tích hợp tính năng tương ứng). Một Redis chỉ có các lệnh String, Hash, Set và Sorted Set thông thường **không tự có** `FT.CREATE`, `FT.SEARCH` hay vector index. Kiểm tra khả năng của deployment trước khi áp dụng.

## 2. Những khái niệm cần nắm trước khi chọn thuật toán

Một vector truy vấn và vector được lập chỉ mục phải có cấu trúc tương thích:

```text
Tài liệu:
  product:42
  title       = "Redis cơ bản"
  category    = "database"
  embedding   = [0.12, -0.35, 0.08, ...]  (d chiều)

Truy vấn của người học
     |
     v
Embedding model -> query vector (cũng d chiều)
     |
     v
Vector index + điều kiện metadata
     |
     v
Top K kết quả kèm distance/score
```

| Thuật ngữ | Ý nghĩa | Lưu ý khi triển khai |
| --- | --- | --- |
| **Vector/embedding** | Dãy số biểu diễn một đối tượng. | Các vector cần dùng mô hình và preprocessing tương thích. |
| **DIM** | Số chiều của mỗi vector. | Phải khớp số phần tử của vector truy vấn và dữ liệu đã lưu. |
| **TYPE** | Kiểu phần tử số, ví dụ `FLOAT32`. | Quyết định kích thước blob và cách encode. |
| **DISTANCE_METRIC** | Cách đo độ gần như `COSINE`, `L2`, `IP`. | Không hoán đổi metric mà không đánh giá lại kết quả. |
| **KNN K** | Yêu cầu K láng giềng gần nhất. | Kết quả thực có thể ít hơn K nếu thiếu ứng viên hợp lệ. |
| **Top-K recall** | Tỷ lệ láng giềng thật trong kết quả ANN. | Dùng FLAT làm baseline cho cùng tập ứng viên và metric. |
| **Filter** | Điều kiện metadata như ngôn ngữ, tenant, category. | Có thể thay đổi cả latency lẫn chiến lược tìm kiếm. |

**Phân biệt distance và similarity:** nhiều truy vấn vector Redis trả **khoảng cách**, khi đó **giá trị nhỏ hơn biểu thị gần hơn**. Đừng tự hiển thị `distance` thành “độ giống nhau 90%”. Với `COSINE`, cách chuyển đổi sang cosine similarity cần nhất quán với định nghĩa metric của server; với `L2` hoặc `IP`, không dùng chung một công thức phần trăm.

## 3. FLAT: tìm kiếm láng giềng gần nhất theo hướng chính xác

FLAT lưu vector theo cách hỗ trợ so sánh trực tiếp với truy vấn. Đối với truy vấn KNN không bị thay đổi bởi quy tắc bên ngoài, thuật toán có thể tính khoảng cách đến **mọi vector ứng viên hợp lệ** và giữ K kết quả tốt nhất.

```text
Query q
  |
  +-- distance(q, v1)
  +-- distance(q, v2)
  +-- distance(q, v3)
  +-- ...
  +-- distance(q, vN)
  |
  v
Chọn K khoảng cách nhỏ nhất
```

### Ưu điểm

- **Kết quả chính xác theo metric** trong tập ứng viên được xem xét; rất hữu ích làm *ground truth* khi đánh giá một chỉ mục gần đúng.
- **Mô hình đơn giản**, dễ giải thích và kiểm thử; không có quá trình tìm kiếm đồ thị với tham số recall cần tinh chỉnh.
- **Overhead cấu trúc chỉ mục tương đối thấp** so với HNSW trong nhiều trường hợp, vì không phải duy trì các cạnh của đồ thị láng giềng.
- **Dễ làm baseline** cho dữ liệu nhỏ, các truy vấn hiếm, hoặc những bộ lọc chỉ để lại rất ít ứng viên.

### Đánh đổi

Với `N` ứng viên, mỗi vector có `d` chiều, việc tính khoảng cách có chi phí tính toán xấp xỉ tỷ lệ với **`N × d`**; còn có chi phí top-K, lọc và truyền kết quả. Khi N tăng lớn, độ trễ có thể tăng rõ rệt nếu phải xét hầu hết tập dữ liệu.

FLAT **không tự động nhanh hơn HNSW** trên mọi truy vấn nhỏ, cũng không có nghĩa RAM bằng đúng kích thước blob vector: index còn metadata, bộ cấp phát và các cấu trúc quản lý khác. Cần đo bằng cùng dữ liệu và phần cứng.

**Ví dụ phù hợp:** tập 5.000 đoạn văn có ít lượt tìm kiếm; hay truy vấn lọc theo một `courseId` chỉ có vài chục vector; hoặc khi cần độ chính xác tuyệt đối cho phép đo chất lượng ANN.

## 4. HNSW: đồ thị tìm kiếm láng giềng gần đúng

**Hierarchical Navigable Small World (HNSW)** tổ chức các vector thành một cấu trúc đồ thị nhiều tầng. Truy vấn có thể đi từ những nút đại diện ở tầng trên, rồi tiến dần vào vùng có các láng giềng gần truy vấn ở các tầng thấp.

```text
                     Tầng cao:   A -------- E
                                  \         |
                     Tầng giữa:    B --- C -- E
                                   |   /    |
                     Tầng thấp:   [nhiều vector và cạnh gần nhau]
                                            |
                                            v
                                    Top K ứng viên gần q
```

HNSW thường **không so sánh với mọi vector**, nên có thể cải thiện latency/throughput đáng kể khi dữ liệu đủ lớn. Tuy nhiên đường đi trong đồ thị không nhất thiết ghé thăm mọi ứng viên có khoảng cách nhỏ nhất: kết quả là **xấp xỉ**, có thể khác kết quả FLAT.

### Ưu điểm

- Thường đạt **truy vấn nhanh hơn** tìm kiếm vét cạn trên tập lớn khi cấu hình phù hợp.
- Có thể đạt recall cao bằng cách tăng mức khám phá ứng viên; cho phép ứng dụng chọn điểm cân bằng giữa tốc độ và chất lượng.
- Hữu ích cho semantic search, gợi ý bài học/sản phẩm và tìm kiếm gần đúng trong các hệ thống có tần suất truy vấn cao.

### Đánh đổi

- **Tốn thêm RAM cho cấu trúc đồ thị và metadata**, ngoài dữ liệu vector gốc.
- **Xây dựng/chèn vector** thường tốn nhiều CPU và thời gian hơn FLAT vì phải tìm, nối và điều chỉnh quan hệ láng giềng.
- **Recall không mặc nhiên bằng 100%**; cần đánh giá theo dữ liệu, bộ lọc, K và cấu hình thực tế.
- Khi tập dữ liệu thay đổi liên tục, chi phí cập nhật, xóa và bảo trì index có thể tác động đến độ trễ cũng như footprint bộ nhớ.

Không nên quảng bá HNSW là thuật toán có thời gian `O(log N)` được bảo đảm cho **mọi** dữ liệu và cấu hình. Hành vi thực tế phụ thuộc đồ thị, tham số, phân bố vector, độ chọn lọc filter và cơ chế thực thi của Redis.

## 5. Bảng so sánh FLAT và HNSW

| Tiêu chí | FLAT | HNSW |
| --- | --- | --- |
| Phương pháp | So sánh trực tiếp với tập ứng viên. | Tìm trên đồ thị láng giềng nhiều tầng. |
| Độ chính xác KNN | **Exact** với metric và tập ứng viên được xác định đúng. | **Approximate**; phải đo recall. |
| Latency khi N lớn, ít filter | Có thể tăng mạnh do quét nhiều vector. | Thường tốt hơn nếu đồ thị/cấu hình phù hợp. |
| Bộ nhớ | Vector + overhead index, tương đối đơn giản. | Vector + đồ thị/cạnh + overhead index, thường lớn hơn. |
| Chi phí tạo index | Thường thấp hơn. | Thường cao hơn. |
| Chi phí thêm/cập nhật vector | Tương đối đơn giản. | Phải duy trì cấu trúc đồ thị, có thể tốn CPU hơn. |
| Tinh chỉnh thuật toán | Ít tham số tìm kiếm gần đúng. | Có `M`, `EF_CONSTRUCTION`, `EF_RUNTIME` và các cấu hình liên quan. |
| Filter rất chọn lọc | Có thể rất hiệu quả vì còn ít ứng viên. | Có thể không còn lợi thế rõ rệt; phụ thuộc cách Redis chạy hybrid query. |
| Dùng làm chuẩn benchmark | Rất phù hợp. | So sánh với FLAT để đo recall@K. |
| Tình huống ban đầu | Tập nhỏ, yêu cầu exact, filter hẹp. | Tập lớn, lưu lượng truy vấn cao, chấp nhận sai số có kiểm soát. |

Đây là **xu hướng lựa chọn**, không phải kết luận hiệu năng trên mọi Redis version hoặc máy chủ. Với 100.000 vector và filter trả 20 đối tượng, FLAT đôi khi nhanh hơn một truy vấn đồ thị HNSW phức tạp; với hàng triệu vector không lọc, HNSW thường đáng thử hơn.

## 6. Các tham số quyết định hiệu quả

### Tham số chung cho cả hai

| Tham số | Ý nghĩa | Sai cấu hình sẽ gây gì? |
| --- | --- | --- |
| `TYPE` | Kiểu phần tử vector như `FLOAT32`. | Không tương thích blob và giải mã truy vấn. |
| `DIM` | Số chiều vector. | Vector không khớp số byte/số chiều; lệnh có thể bị từ chối. |
| `DISTANCE_METRIC` | `L2`, `COSINE`, `IP`. | Xếp hạng theo một phép đo khác với mục tiêu nghiệp vụ. |
| `INITIAL_CAP` | Dung lượng dự kiến lúc khởi tạo (nếu cấu hình/tính năng hỗ trợ). | Có thể ảnh hưởng cấp phát, không giới hạn số bản ghi vĩnh viễn. |
| `BLOCK_SIZE` | Chi tiết tổ chức/cấp phát trong một số cấu hình FLAT. | Ảnh hưởng overhead/cấp phát; không nên tùy chỉnh vô căn cứ. |

### Tham số trọng tâm của HNSW

| Tham số | Điều chỉnh gì? | Khi tăng thường xảy ra điều gì? |
| --- | --- | --- |
| **`M`** | Mức kết nối/lượng láng giềng trong đồ thị. | Tăng RAM và chi phí xây dựng; có thể cải thiện chất lượng điều hướng/recall. |
| **`EF_CONSTRUCTION`** | Mức khám phá ứng viên khi **xây dựng** đồ thị. | Xây dựng chậm và tốn tài nguyên hơn; có thể cải thiện chất lượng đồ thị. |
| **`EF_RUNTIME`** | Mức khám phá ứng viên khi **truy vấn** (trên phiên bản hỗ trợ). | Recall có thể tốt hơn, đổi lại CPU/latency tăng. |

`M` và `EF_CONSTRUCTION` thường được đặt lúc tạo chỉ mục. `EF_RUNTIME` liên quan giai đoạn truy vấn và có thể được điều chỉnh qua tùy chọn query được server hỗ trợ. Cú pháp điều chỉnh và giá trị mặc định phải kiểm tra theo phiên bản Redis Query Engine hiện hành; không trộn tùy tiện tham số cấu hình index với tham số chỉ áp dụng cho một truy vấn.

**Tối ưu HNSW không chỉ là tăng tất cả tham số.** Ví dụ, tăng `M` và `EF_CONSTRUCTION` làm đồ thị đắt hơn khi index dữ liệu nhưng có thể không mang lại cải thiện đáng kể nếu chỉ có 2.000 vector. Tăng `EF_RUNTIME` có thể đẩy p99 vượt ngân sách trong khi recall chỉ tăng rất ít.

## 7. Kiểm tra khả năng Search trước khi tạo chỉ mục

Với Redis thử nghiệm và quyền phù hợp:

```redis
INFO server
COMMAND INFO FT.CREATE FT.SEARCH FT.INFO
```

Nếu có quyền và loại Redis hỗ trợ:

```redis
MODULE LIST
```

Kết quả `COMMAND INFO` cần cho biết các lệnh Search đã được đăng ký. Không coi `MODULE LIST` trống là bằng chứng duy nhất rằng một bản Redis tích hợp Search không hoạt động: cách đóng gói tính năng có thể khác nhau theo deployment.

Các ví dụ `FT.CREATE` dưới đây yêu cầu **vector indexing** ngoài việc lệnh Search tồn tại. Cần dùng phiên bản Query Engine hỗ trợ cú pháp khai báo vector, `KNN`, `PARAMS` và dialect phù hợp. Nếu server báo `unknown command` hoặc không hỗ trợ `VECTOR`, không sửa bằng cách gửi các lệnh đó vào Redis String thuần; phải kiểm tra đúng capability.

## 8. Khai báo chỉ mục FLAT và HNSW bằng FT.CREATE

Để so sánh công bằng, ta cần **cùng một tập dữ liệu logic, cùng embedding model, cùng DIM/TYPE/metric, cùng bộ lọc và truy vấn**. Ví dụ dùng hai prefix khác nhau để thử nghiệm mà không tạo hai index cùng ghi vào một key:

```text
prod:flat:42    -> dữ liệu phục vụ index FLAT
prod:hnsw:42    -> dữ liệu tương đương phục vụ index HNSW
```

Đây là **môi trường thử nghiệm**, không phải khuyến nghị nhân đôi toàn bộ data production chỉ để có hai index.

### Tạo index FLAT

```redis
FT.CREATE idx:products:flat ON HASH PREFIX 1 prod:flat: SCHEMA category TAG title TEXT embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
```

Ý nghĩa:

- `ON HASH`: index đọc field của các key Hash khớp prefix.
- `PREFIX 1 prod:flat:`: chỉ index những key có prefix đã chọn.
- `category TAG`: cho phép lọc theo danh mục; `title TEXT`: hỗ trợ tìm kiếm văn bản khi cần.
- `embedding VECTOR FLAT 6 ...`: trường `embedding` là vector chỉ mục FLAT.
- Con số `6` là số **token cấu hình** theo sau từ khóa `FLAT`: `TYPE FLOAT32`, `DIM 3`, `DISTANCE_METRIC COSINE`. Không phải kích thước vector hay số tài liệu.

### Tạo index HNSW

```redis
FT.CREATE idx:products:hnsw ON HASH PREFIX 1 prod:hnsw: SCHEMA category TAG title TEXT embedding VECTOR HNSW 10 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE M 16 EF_CONSTRUCTION 200
```

Con số `10` là số token cấu hình theo sau `HNSW`: sáu token chung và bốn token của `M 16` cùng `EF_CONSTRUCTION 200`. `DIM 3` ở đây chỉ để minh họa dễ kiểm tra; vector thực tế có thể có 384, 768, 1.536 hoặc số chiều khác theo **embedding model** đang dùng.

**Không** dùng một index `DIM 3` để lưu vector 768 chiều bằng cách cắt bừa ba số đầu. Việc đó phá ý nghĩa biểu diễn và chất lượng tìm kiếm. Nếu đổi mô hình embedding hoặc DIM, hãy lập kế hoạch tạo index/dữ liệu mới và đánh giá lại thay vì âm thầm đổi schema.

### Nếu dữ liệu là RedisJSON thay vì Hash

Khi server hỗ trợ JSON document, schema Search có thể tham chiếu JSONPath, ví dụ trường vector `$.embedding AS embedding VECTOR ...`. Cách encode, số chiều và khả năng của JSONPath cần kiểm tra theo deployment. **Không** thay `ON HASH` bằng `ON JSON` rồi giữ nguyên mọi field name/payload mà mặc định tương đương; định dạng lưu vector trong HASH và JSON có thể khác nhau.

## 9. Nạp vector: byte, thứ tự byte và schema phải khớp

Với index `ON HASH`, trường vector thường được lưu dưới dạng **blob nhị phân**. Khi dùng `TYPE FLOAT32`, mỗi phần tử chiếm 4 byte; một vector có `DIM d` cần **`d × 4` byte** cho payload float.

```text
Embedding [0.1, 0.2, 0.3]
       |
       v
Float32 x 3 = 12 byte, theo thứ tự byte mà Redis yêu cầu
       |
       v
HSET prod:flat:42 embedding <binary 12 bytes>
HSET prod:hnsw:42 embedding <binary 12 bytes>
```

Đối với vector blob FLOAT32 trên Redis Search thông dụng, client cần encode **little-endian**. Không gọi `HSET key embedding "[0.1,0.2,0.3]"` rồi kỳ vọng Redis tự đổi văn bản JSON thành 12 byte Float32 cho index HASH. Các giá trị nhị phân có thể chứa byte `0x00`, nên phải dùng client/codec hỗ trợ binary-safe.

Khi dùng Java, cần kiểm tra chiều dài:

```text
FLOAT32, DIM=3     -> 12 byte
FLOAT32, DIM=768   -> 3.072 byte
FLOAT32, DIM=1536  -> 6.144 byte
```

**Đồng nhất preprocessing:** tất cả tài liệu và truy vấn cần dùng cùng mô hình embedding, cùng phiên bản mô hình, chiều, metric và quy tắc chuẩn hóa. Với cosine, zero vector hoặc vector chứa NaN/Infinity có thể không phù hợp; cần validate đầu vào và tuân theo yêu cầu engine. Không trộn embedding model v1 và v2 trong một index chỉ vì hai phiên bản có cùng DIM.

### Metadata phải được đưa vào schema tìm kiếm

Muốn lọc theo category, tenant hay ngôn ngữ, cần định nghĩa các field có thể lọc trong `FT.CREATE` (ví dụ `TAG`, `NUMERIC`, `TEXT` tùy nhu cầu). Việc chỉ lưu `category` trong Hash mà quên khai báo `category TAG` ở index có thể khiến truy vấn lọc không hoạt động như dự kiến.

Đặt prefix riêng cho tenant hoặc có thuộc tính tenant được index không tự thay thế **ủy quyền**. Trước khi trả kết quả, ứng dụng phải bảo đảm query/định tuyến không rò rỉ dữ liệu giữa các tenant.

## 10. Truy vấn KNN: cùng cú pháp, khác cách tìm ứng viên

Với Redis Query Engine hỗ trợ vector KNN, một ví dụ lệnh tìm 3 vector gần nhất:

```text
FT.SEARCH idx:products:flat '*=>[KNN 3 @embedding $query_vec AS distance]' PARAMS 2 query_vec <12-byte-binary> SORTBY distance RETURN 2 title distance DIALECT 2
```

Để chạy trên HNSW, chỉ đổi tên index:

```text
FT.SEARCH idx:products:hnsw '*=>[KNN 3 @embedding $query_vec AS distance]' PARAMS 2 query_vec <12-byte-binary> SORTBY distance RETURN 2 title distance DIALECT 2
```

Hai dòng trên là **mẫu cú pháp**: `<12-byte-binary>` là placeholder giải thích, **không phải chuỗi ký tự có thể copy chạy được**. Ứng dụng thực phải truyền giá trị `query_vec` qua tham số nhị phân 12 byte, đúng kiểu Float32, DIM và byte order. Với Redis CLI, việc gõ literal có chứa dấu nháy hoặc `\x00` **không tự tạo một blob binary đúng**.

Giải thích các phần:

- `*=>[KNN 3 @embedding $query_vec AS distance]`: xét các tài liệu khớp `*`, tìm ba ứng viên có khoảng cách tốt nhất theo vector field `embedding`.
- `PARAMS 2 query_vec ...`: truyền cặp tên–giá trị tham số; `2` là số đối số của một cặp, không phải số chiều.
- `SORTBY distance`: trả kết quả theo khoảng cách tăng dần; đừng giả định thứ tự mặc định luôn như mong muốn.
- `RETURN 2 title distance`: chỉ trả metadata cần thiết và khoảng cách, tránh trả toàn bộ embedding hàng KB trong phản hồi.
- `DIALECT 2`: yêu cầu cú pháp truy vấn phù hợp với vector KNN của các bản Search có hỗ trợ.

### KNN có lọc theo category

```text
FT.SEARCH idx:products:flat '(@category:{database})=>[KNN 3 @embedding $query_vec AS distance]' PARAMS 2 query_vec <binary> SORTBY distance RETURN 2 title distance DIALECT 2
```

Kết quả chỉ xét các tài liệu phù hợp điều kiện category và còn hợp lệ ở index. Nếu filter chỉ còn hai bản ghi thì `KNN 3` không tạo ra bản ghi thứ ba. Chú ý escape ký tự đặc biệt trong giá trị TAG, xử lý input người dùng và lựa chọn filter đúng ngữ nghĩa query parser.

### Điểm gần nhau không phải điểm liên quan tuyệt đối

KNN luôn chọn những ứng viên gần nhất trong tập được xét, ngay cả khi truy vấn kém liên quan với tất cả tài liệu. Nếu sản phẩm cần “không có kết quả đủ tốt”, phải bổ sung ngưỡng khoảng cách được hiệu chuẩn bằng dữ liệu đánh giá thực tế, không mặc định top-1 luôn là câu trả lời đúng.

## 11. Bộ lọc metadata thay đổi bài toán chọn FLAT/HNSW

Trong thực tế, nhiều truy vấn không tìm KNN trên toàn bộ index. Chúng còn yêu cầu:

```text
tenant = 42
language = "vi"
courseStatus = "PUBLISHED"
category = "database"
```

Giả sử có 2 triệu tài liệu nhưng filter chỉ giữ 300 tài liệu của một khóa học. Khi đó **FLAT trên 300 ứng viên** có thể đủ nhanh và chính xác, dù FLAT trên cả 2 triệu tài liệu không phù hợp.

Một query kết hợp metadata và vector thường được gọi là **hybrid vector search**. Redis Search có thể chọn phương án thực thi dựa trên số tài liệu hợp lệ và thuật toán vector; trong những tình huống nhất định engine có thể dùng cách lọc trước hoặc duyệt ứng viên rồi kiểm tra điều kiện. Chi tiết và bộ tối ưu phụ thuộc phiên bản, cấu hình và kích thước tập dữ liệu.

| Đặc điểm filter | Hệ quả cần kiểm chứng |
| --- | --- |
| Không có filter, nhiều vector | HNSW thường có cơ hội thắng về latency. |
| Filter rất chọn lọc | Tìm chính xác trên ít ứng viên có thể cạnh tranh mạnh. |
| Filter thay đổi theo tenant hoặc loại tài liệu | Recall và latency HNSW có thể khác nhau giữa từng nhóm. |
| Điều kiện TAG/TEXT/NUMERIC phức tạp | Chi phí lọc và kết hợp danh sách ứng viên có thể chi phối truy vấn. |
| Filter có ít hơn K bản ghi | Trả ít hơn K là bình thường; không phải lỗi index. |

**Không** chỉ đo câu truy vấn `*` rồi suy ra toàn bộ hệ thống production. Benchmark cần có nhiều mức selectivity: không lọc, filter rộng, filter trung bình, filter rất hẹp và tổ hợp filter phản ánh truy vấn thật.

## 12. Ước lượng bộ nhớ trước khi chọn HNSW

Với `N` vector, `d` chiều, `b` byte cho một phần tử:

```text
vectorPayloadBytes = N × d × b
```

Ví dụ `N = 1.000.000`, `DIM = 768`, `TYPE = FLOAT32` (`b = 4`):

```text
1.000.000 × 768 × 4 = 3.072.000.000 byte
≈ 2,86 GiB payload vector (chưa tính index và metadata)
```

Đây chỉ là phần số Float32. Cả hai cách đều có thể sử dụng thêm bộ nhớ cho Redis keys, metadata, cấu trúc index, allocator, bộ nhớ tạm khi xây dựng/truy vấn, replication hoặc quá trình cập nhật. HNSW còn cần các **cạnh đồ thị**, nên overhead thường cao hơn FLAT.

Một ước lượng khái niệm:

```text
FLAT memory ~ vector payload + metadata/index overhead
HNSW memory ~ vector payload + graph edges + metadata/index overhead
```

Không nhân đơn giản `N × M × sizeof(pointer)` rồi coi là RAM HNSW chính xác: cấu trúc đồ thị có nhiều tầng, mức kết nối khác nhau, overhead cấp phát và tối ưu hóa theo phiên bản. Cần đo trên dữ liệu thực với cấu hình index đã chọn.

### Đo đúng cấp độ

```redis
FT.INFO idx:products:flat
FT.INFO idx:products:hnsw
INFO memory
```

Các trường trong `FT.INFO` có thể thay đổi theo phiên bản và loại index; một số chỉ số thống kê vector index có thể hiện diện. `INFO memory` giúp xem bộ nhớ toàn instance, nhưng không tách tuyệt đối mọi chi phí Search khỏi dữ liệu nguồn.

`MEMORY USAGE prod:flat:42` chỉ phản ánh key Hash và overhead gắn với key; **không đủ** để suy ra toàn bộ RAM Search index khi có đồ thị và cấu trúc phụ độc lập. Để đo chênh lệch tương đối, thử nghiệm tạo index trên các dataset riêng giống nhau, ghi số liệu baseline/trước–sau trong điều kiện được kiểm soát.

## 13. Benchmark recall, latency và throughput như thế nào?

Đừng chọn FLAT/HNSW chỉ dựa trên tên thuật toán hay benchmark từ một hệ thống khác. Cần xác định **tiêu chí chấp nhận của sản phẩm** rồi đo trên dữ liệu có tính đại diện.

### Bước 1 — Chuẩn hóa tập dữ liệu và truy vấn

Giữ cố định embedding model, DIM, kiểu FLOAT32, metric, số tài liệu và filter. Tách tập truy vấn đánh giá khỏi dữ liệu train/tune của ứng dụng. Có thể dùng một tập 1.000 truy vấn đại diện cho nội dung tiếng Việt, câu ngắn/dài, truy vấn khó và các tenant/category.

Đảm bảo vector của cùng document ở hai index là **cùng dãy số**. Nếu FLAT dùng vector đã normalize còn HNSW dùng vector chưa normalize, kết quả khác nhau không chứng minh thuật toán nào tốt hơn.

### Bước 2 — Lấy ground truth bằng FLAT

Với mỗi truy vấn `q`, lấy `topK_exact(q)` từ FLAT, dùng **cùng metric, filter và K**. Lưu ID và distance để đối chiếu.

### Bước 3 — Tính recall@K của HNSW

Một định nghĩa thực dụng:

```text
recall@K = |topK_HNSW ∩ topK_exact| / K
```

Ví dụ `K=10`, HNSW tìm đúng 9 trong 10 láng giềng FLAT:

```text
recall@10 = 9 / 10 = 0,90 = 90%
```

Trong đánh giá có filter trả dưới K tài liệu, nhiều vector cùng khoảng cách hoặc thứ tự hòa điểm, cần xác định quy tắc ground truth và mẫu số phù hợp; nếu không, cách chấm theo ID có thể phạt sai các kết quả tương đương về khoảng cách.

**Recall không đo đúng/sai về ngữ nghĩa của câu trả lời.** Nếu embedding model kém, cả FLAT và HNSW đều có thể trả nội dung không liên quan, dù recall@10 của HNSW so với FLAT là 100%.

### Bước 4 — Đo chi phí hệ thống

| Chỉ số | Ý nghĩa | Vì sao cần |
| --- | --- | --- |
| `p50/p95/p99 latency` | Độ trễ trung vị và các phân vị cao. | Người dùng cảm nhận request chậm ở đuôi phân bố. |
| QPS/throughput | Số truy vấn xử lý mỗi giây tại tải ổn định. | Phản ánh khả năng đáp ứng lưu lượng. |
| CPU | Tài nguyên tính khoảng cách/lọc/duyệt đồ thị. | Có thể trở thành bottleneck trước RAM. |
| Index memory | RAM cho dữ liệu và Search index. | Quyết định headroom, chi phí instance. |
| Build/rebuild time | Thời gian tạo chỉ mục/tái lập index. | Ảnh hưởng deploy và phục hồi. |
| Insert/update latency | Chi phí khi dữ liệu thay đổi. | Quan trọng với workload ghi liên tục. |
| recall@K | Kết quả ANN gần với exact tới đâu. | Quyết định đánh đổi chất lượng. |

Chạy warm-up, đo nhiều lần và giữ tải đồng thời ổn định. Đo cả giai đoạn **chỉ đọc** và **vừa đọc vừa cập nhật vector**. Với hệ thống multi-tenant, phân tích theo nhóm filter và theo tenant để tránh số trung bình che khuất vấn đề.

### Bước 5 — Tìm điểm cân bằng

Ví dụ tiêu chí sản phẩm minh họa:

```text
recall@10 >= 0,97
p95 vector search <= 60 ms
RAM nằm trong ngân sách vận hành
index rebuild đáp ứng mục tiêu phục hồi
```

Các con số là **giả định của bài tập**, không phải SLO mặc định dành cho Redis. Nếu HNSW với `EF_RUNTIME` cao hơn đạt recall cần thiết nhưng p95 tăng quá ngân sách, cần thử các cấu hình khác, giảm kích thước ứng viên, thay đổi chiến lược filter hoặc xem xét FLAT cho một phần truy vấn.

## 14. Java: encode vector FLOAT32 little-endian đúng định dạng

Với index `ON HASH`, cần gửi **byte[]**, không gửi chuỗi JSON biểu diễn vector. Đoạn Java sau đóng gói mảng `float` thành blob Float32 little-endian:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class RedisVectorCodec {
    private RedisVectorCodec() {}

    public static byte[] toFloat32LittleEndian(float[] vector, int expectedDim) {
        if (vector == null || vector.length != expectedDim || expectedDim <= 0) {
            throw new IllegalArgumentException("Invalid embedding dimension");
        }
        ByteBuffer buffer = ByteBuffer.allocate(expectedDim * Float.BYTES)
                                      .order(ByteOrder.LITTLE_ENDIAN);
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Embedding contains NaN/Infinity");
            }
            buffer.putFloat(value);
        }
        return buffer.array();
    }

    public static void main(String[] args) {
        float[] embedding = {0.1f, 0.2f, 0.3f};
        byte[] payload = toFloat32LittleEndian(embedding, 3);
        System.out.println(payload.length); // 12 bytes
    }
}
```

Đoạn này kiểm tra số chiều và số hữu hạn, nhưng **không xác nhận embedding có đúng phiên bản mô hình hoặc đã chuẩn hóa như chính sách hay chưa**. Với `COSINE`, bổ sung kiểm tra vector có độ lớn phù hợp và tránh toàn số 0 nếu mô hình/engine không cho phép.

### Lưu vào Hash bằng Lettuce với byte codec

Ví dụ minh họa cách giữ nguyên payload nhị phân:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.codec.ByteArrayCodec;
import java.nio.charset.StandardCharsets;

public class SaveVectorHashExample {
    private static byte[] bytes(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<byte[], byte[]> connection =
                     client.connect(ByteArrayCodec.INSTANCE)) {
            var redis = connection.sync();
            byte[] vector = RedisVectorCodec.toFloat32LittleEndian(
                    new float[]{0.1f, 0.2f, 0.3f}, 3);

            redis.hset(bytes("prod:flat:42"), bytes("embedding"), vector);
            redis.hset(bytes("prod:flat:42"), bytes("title"), bytes("Redis cơ bản"));
            redis.hset(bytes("prod:flat:42"), bytes("category"), bytes("database"));
        } finally {
            client.shutdown();
        }
    }
}
```

Mã yêu cầu Lettuce và lớp `RedisVectorCodec` ở trên, chạy trên Redis thử nghiệm; tên key trùng prefix `prod:flat:` của schema FLAT. Chức năng chỉ gửi dữ liệu Hash nhị phân; **nó không tự tạo Search index**, không chạy `FT.SEARCH` và không xác minh kết quả KNN.

Khi cần tìm kiếm bằng Java, hãy chọn client hoặc API hỗ trợ các lệnh Search và truyền `query_vec` dưới dạng **binary parameter**, đối chiếu cú pháp `FT.SEARCH` của phiên bản Search đang chạy. Không nối byte nhị phân trực tiếp vào một chuỗi Java rồi đưa qua codec UTF-8.

Trong production, cần TLS, ACL, timeout, quản lý vòng đời connection và client Redis Cluster phù hợp. Nếu người dùng thuộc tenant khác nhau, kiểm tra authorization **trước khi** xây truy vấn và trước khi trả metadata.

## 15. Cập nhật vector, đổi mô hình và bảo trì index

Hệ thống tìm kiếm vector không chỉ index một lần. Document có thể được thêm, cập nhật, xóa hoặc bị hết hạn.

### Khi nội dung hoặc embedding thay đổi

Nếu tài liệu thay đổi, cần cập nhật embedding một cách nhất quán với metadata. Search index phải được cập nhật theo những thao tác ghi mà engine hỗ trợ; không nên coi một bản ghi đã index là bất biến. HNSW có chi phí duy trì đồ thị, nên cần thử với tỷ lệ update/delete thực tế.

Tránh quy trình:

```text
1. Đổi title/metadata
2. Embedding mới chưa được ghi do lỗi
3. Search trả title mới nhưng vector cũ
```

Cần xác định mức nhất quán chấp nhận được. Nếu ứng dụng yêu cầu đồng bộ chặt, có thể ghi payload và embedding cùng một đơn vị thao tác Hash hợp lệ, hoặc giữ `embeddingVersion` và quy trình rebuild/đối soát; kiểm tra lại cơ chế index của deployment.

### Khi nâng phiên bản embedding model

Không sửa `DIM` của vector cũ và mới trong cùng một chỉ mục rồi mong kết quả vẫn có nghĩa. Kể cả hai mô hình cùng 768 chiều, không gian biểu diễn có thể khác nhau hoàn toàn.

Một chiến lược an toàn:

1. Đặt tên model/version và xác định DIM, TYPE, metric cho tập vector mới.
2. Tạo namespace key/index mới, ví dụ `idx:lessons:emb-v2`.
3. Backfill vector v2 từ nội dung gốc, theo batch có giới hạn tài nguyên.
4. Chạy cùng một bộ benchmark để so sánh recall, latency và chất lượng kết quả.
5. Cutover read traffic theo tỷ lệ kiểm soát, giám sát lỗi và tải.
6. Chỉ xóa index/vector v1 khi không còn client phụ thuộc và có khả năng rollback đã kiểm chứng.

**Không** coi index vector là source of truth cho nội dung gốc. Nếu dữ liệu embedding phải được tái tạo sau sự cố, cần giữ đầu vào, model version và pipeline xử lý đủ để rebuild.

### TTL, eviction và persistence

TTL của một Redis Hash hoặc JSON key gắn với **cả key**, không phải chỉ vector trong key. Khi key hết hạn/xóa, document không còn là ứng viên hợp lệ của Search sau khi engine xử lý cập nhật tương ứng. Nhưng thời điểm cập nhật cấu trúc index, cơ chế persistence/rebuild và memory release cụ thể phải được kiểm chứng theo Redis version/deployment.

Trên hệ thống cache có thể bị eviction, không nên dựa vào index để bảo đảm dữ liệu tồn tại vĩnh viễn. Cần đánh giá RDB/AOF, replication, failover, khôi phục index và khả năng reindex theo yêu cầu dịch vụ.

### Cluster và phân bố tải

Trên Redis Cluster có Search capability, việc phân phối dữ liệu/index và định tuyến query phụ thuộc kiến trúc Redis Query Engine và deployment, **không thể suy ra đơn giản từ việc mọi key Hash vào một hash slot của Redis**. Cần kiểm tra shard/index coverage, memory per node, fan-out query và khả năng phục hồi. Tránh giả định HNSW tự động làm một index đơn lẻ phân bố đồng đều lên mọi node khi chưa xác minh.

## 16. Quy trình chọn chỉ mục theo từng bước

```text
Bắt đầu
   |
   v
Server có Search + VECTOR? --- Không ---> Chọn triển khai hỗ trợ
   |
  Có
   |
   v
Định nghĩa DIM / TYPE / METRIC / filter / SLO
   |
   v
Cần exact tuyệt đối? -------- Có -------> Thử FLAT trước
   |
  Không
   |
   v
Tập ứng viên thường nhỏ? ---- Có -------> Benchmark FLAT + filter
   |
  Không
   |
   v
Tập lớn, QPS cao, ANN chấp nhận được?
   |
   v
Benchmark HNSW với M/EF_CONSTRUCTION/EF_RUNTIME
   |
   v
Đạt recall, p95/p99, RAM, build time?
   |
   +---- Không: điều chỉnh, phân vùng, xem lại filter hoặc FLAT
   |
   +---- Có: triển khai có giám sát + kế hoạch rebuild
```

**Lựa chọn sơ bộ theo bối cảnh:**

| Bối cảnh | Hướng thử nghiệm trước | Điều cần xác minh |
| --- | --- | --- |
| 2.000–10.000 vector, ít truy vấn | FLAT | Latency đủ tốt; RAM và tốc độ tăng trưởng. |
| Hàng triệu vector, truy vấn semantic search liên tục | HNSW | Recall@K, p95/p99, graph memory, build/update cost. |
| Filter `tenantId` chỉ còn 30 vector | FLAT hoặc hybrid exact | Filter index đúng, overhead lập kế hoạch. |
| Bắt buộc exact theo metric | FLAT | Chất lượng embedding, tie-break và kết quả đủ K. |
| RAM giới hạn rất chặt | FLAT trước, sau đó đo cả hai | Index memory **thực**, không chỉ raw blob. |
| Dữ liệu thay đổi liên tục | Benchmark cả FLAT/HNSW dưới tải ghi | Insert/update/delete latency, index consistency. |
| Model embedding thay đổi thường xuyên | Thiết kế versioned index | Thời gian rebuild, bộ nhớ khi chạy song song v1/v2. |

Không dùng số lượng vector làm **ngưỡng cứng duy nhất**: DIM, metric, CPU, lọc, kích thước tài liệu và QPS có thể khiến cùng một N cho kết quả khác hẳn.

## 17. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách chẩn đoán/khắc phục |
| --- | --- | --- |
| Redis báo `unknown command FT.CREATE`. | Server không có Search capability hoặc lệnh không được đăng ký. | `COMMAND INFO FT.CREATE`, kiểm tra deployment và ACL. |
| Tạo index thành công nhưng không có document. | PREFIX sai, key type/field name không khớp, index chưa đồng bộ. | Kiểm tra key, `FT.INFO`, dữ liệu Hash/JSON và tiến trình indexing. |
| Ghi embedding bằng `"[0.1,0.2]"` rồi index lỗi. | Blob văn bản JSON không phải FLOAT32 binary của HASH. | Encode little-endian và kiểm tra `d × 4` byte. |
| KNN trả kết quả vô lý. | Sai model version, DIM, metric, chuẩn hóa hoặc decode vector. | Kiểm tra pipeline từ embedding tới truy vấn. |
| HNSW trả khác FLAT. | ANN không bảo đảm exact hoặc hai index/filter không giống nhau. | Đo recall@K trên cùng tập dữ liệu và metadata. |
| HNSW tăng RAM đáng kể. | Đồ thị có overhead, M cao, dữ liệu/index nhân đôi. | So sánh index memory, `INFO memory`, thử nhiều M. |
| HNSW xây dựng quá chậm. | M/EF_CONSTRUCTION cao, tải ghi lớn hoặc CPU thiếu. | Theo dõi build time, CPU và tốc độ nạp. |
| Tăng EF_RUNTIME nhưng query chậm. | Tìm thêm ứng viên tốn CPU để cải thiện recall. | Đo đường cong recall-latency, không tăng vô hạn. |
| Filter rất hẹp nhưng HNSW không nhanh. | Hybrid search phải xử lý tập ứng viên/điều kiện lọc. | Benchmark cùng filter bằng FLAT và HNSW. |
| `KNN 10` chỉ trả 3 kết quả. | Chỉ có ba document thỏa filter hoặc dữ liệu chưa đủ/không hợp lệ. | Kiểm tra số ứng viên thực và phạm vi index. |
| `SORTBY` cho thứ tự lạ. | Đang sắp trên field khác hoặc diễn giải distance như similarity. | Sắp theo alias distance và kiểm tra metric. |
| Java query vector lỗi số byte. | Byte order sai, gửi UTF-8, DIM không khớp. | Test round-trip byte và so sánh `expectedDim * 4`. |
| FT.INFO RAM thấp nhưng Redis RAM cao. | Khác biệt dữ liệu nguồn, index, overhead, memory fragmentation. | Đo cả cấp index và server; không dùng một chỉ số đơn lẻ. |
| Hết hạn key nhưng ứng dụng vẫn thấy kết quả cũ. | Cập nhật index, cache ứng dụng hoặc read replica chưa thống nhất. | Kiểm tra key gốc, Search endpoint, TTL và cơ chế đồng bộ. |

## 18. Bài thực hành

### Bài A — Xây hai index với cùng schema

Trên Redis thử nghiệm có Search VECTOR, chạy hai lệnh `FT.CREATE` trong mục 8. Hãy xác định vì sao FLAT dùng số `6`, HNSW dùng số `10`, và `DIM 3` yêu cầu bao nhiêu byte cho mỗi vector FLOAT32. Nếu muốn đổi `DIM` thành `768`, hãy giải thích phải thay đổi những thành phần nào của index và pipeline Java.

### Bài B — Nạp vector và tìm kiếm

Tạo ba sản phẩm:

```text
prod A: category=database, embedding=[1, 0, 0]
prod B: category=database, embedding=[0, 1, 0]
prod C: category=network,  embedding=[0, 0, 1]
```

Encode Float32 little-endian và nạp bản sao vào hai namespace FLAT/HNSW. Tìm `KNN 2` với query `[1, 0, 0]` và metric `COSINE`; sau đó thêm filter `category=database`.

Giải thích vì sao `prod A` phải gần query nhất theo metric cosine, còn thứ tự của B và C có thể là một trường hợp hòa khoảng cách trước khi áp dụng filter. Khi chỉ còn hai ứng viên thuộc category database, hãy quan sát kết quả của từng index và đối chiếu distance.

### Bài C — Tính ngân sách bộ nhớ thô

Một dịch vụ có 5 triệu vector, mỗi vector 384 chiều FLOAT32. Tính payload vector:

```text
5.000.000 × 384 × 4 = 7.680.000.000 byte
≈ 7,15 GiB payload, chưa có index metadata
```

Giải thích vì sao 8 GiB RAM không phải ngân sách đủ an toàn cho index HNSW trên server đang có dữ liệu Redis khác, replication buffer và headroom. Nêu những số liệu cần đo trước khi chọn instance.

### Bài D — Benchmark theo filter và recall

Thiết kế bộ benchmark với 100.000 và 1.000.000 vector. Với mỗi quy mô, chọn 1.000 query, K=10 và các mức filter giữ 100%, 10%, 1% và 0,01% document.

1. Chạy FLAT làm baseline.
2. Chạy HNSW với vài tổ hợp `M`/`EF_CONSTRUCTION`; nếu được hỗ trợ, thử nhiều `EF_RUNTIME`.
3. Tính recall@10 với cùng tập ứng viên cho từng query.
4. Ghi p50/p95/p99, QPS, memory, build time.
5. Chọn cấu hình đạt SLO minh họa `recall@10 >= 0,97` và `p95 <= 60 ms` với chi phí thấp nhất phù hợp.

Giải thích vì sao không nên chọn HNSW chỉ vì nó thắng về trung bình latency ở những query không lọc.

### Bài E — Nâng cấp embedding model

Một nền tảng học tập chuyển từ embedding model 384 chiều sang model 768 chiều. Hãy thiết kế quy trình tạo index mới, nạp vector, chạy song song, kiểm tra dimension/metric, benchmark recall và chất lượng nội dung, chuyển lưu lượng, rollback và dọn index cũ. Vì sao không thể chỉ đổi `DIM 384` thành `DIM 768` rồi dùng tiếp các vector cũ?

### Câu hỏi tự đánh giá

1. FLAT và HNSW khác nhau ở cách tìm láng giềng như thế nào?
2. Vì sao HNSW có thể nhanh hơn nhưng không phải lúc nào cũng trả đúng top-K của FLAT?
3. `M`, `EF_CONSTRUCTION` và `EF_RUNTIME` ảnh hưởng đến những giai đoạn nào?
4. Khi filter chỉ còn 50 vector, vì sao cần benchmark FLAT trước khi mặc định dùng HNSW?
5. `DIM 768` và `TYPE FLOAT32` đòi bao nhiêu byte cho mỗi vector?
6. Vì sao phải dùng blob nhị phân và đúng byte order khi index HASH?
7. `FT.CREATE` có chạy trên mọi Redis server thông thường không?
8. Recall@K đo điều gì, và vì sao recall cao không bảo đảm kết quả ngữ nghĩa tốt?
9. `DISTANCE_METRIC COSINE` có thể thay trực tiếp cho `L2` mà không đánh giá lại không?
10. Tại sao `MEMORY USAGE` của một Hash không phản ánh toàn bộ RAM HNSW index?
11. Vì sao đổi embedding model dù giữ nguyên DIM vẫn cần xem như thay đổi dữ liệu/index quan trọng?
12. Với hệ thống Redis Cluster nhiều tenant, cần kiểm tra gì về filter, shard/index và quyền truy cập?

## 19. Kết luận

**FLAT** ưu tiên truy vấn KNN chính xác trên tập ứng viên đã xác định, đơn giản và phù hợp làm baseline. **HNSW** ưu tiên tốc độ tìm gần đúng cho tập dữ liệu lớn, nhưng phải trả thêm chi phí bộ nhớ, thời gian xây dựng và công việc tinh chỉnh recall. Lựa chọn tốt phụ thuộc quy mô thực, độ chọn lọc metadata, kiểu embedding, ngân sách tài nguyên và yêu cầu chất lượng.

Đối với dịch vụ Redis/Java, hãy xác nhận server có Search VECTOR, khai báo nhất quán `TYPE`, `DIM`, `DISTANCE_METRIC`, truyền byte vector đúng định dạng, tránh đọc/trả embedding không cần thiết và đặt filter theo tenant an toàn. Dùng **FLAT làm ground truth**, đo **recall@K cùng p95/p99, RAM, build/update time**, rồi mới chọn HNSW hoặc tiếp tục FLAT. Khi dữ liệu và mô hình thay đổi, cần có kế hoạch tạo lại index, kiểm tra dữ liệu nguồn và phục hồi thay vì xem vector index là một cấu trúc vĩnh viễn không cần bảo trì.
