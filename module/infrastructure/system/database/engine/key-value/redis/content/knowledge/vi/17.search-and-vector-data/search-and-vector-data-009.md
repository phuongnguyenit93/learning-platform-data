# Kiểu dữ liệu vector, số chiều và phép đo khoảng cách trong Redis

## 1. Vì sao ứng dụng Redis cần vector?

Một hệ thống tìm kiếm theo từ khóa truyền thống có thể tìm tài liệu chứa cụm `"cơ sở dữ liệu"`. Nhưng người dùng đôi khi hỏi `"công nghệ lưu trữ dữ liệu nhanh"`, trong khi tài liệu phù hợp không có đúng những từ đó. Hệ thống tìm kiếm ngữ nghĩa thường biến nội dung thành **embedding vector** rồi truy vấn các vector có ý nghĩa gần nhau.

Ví dụ, một ứng dụng Java quản lý khóa học:

```text
Document A: "Học Redis cache và TTL"
Document B: "Sử dụng bộ nhớ đệm để giảm độ trễ"
Document C: "Học làm bánh mì"

                       Embedding model, ví dụ phiên bản M
             +--------------------------------------------+
Document A --|                                            |--> vector A
Document B --|         cùng một không gian vector         |--> vector B
Document C --|                                            |--> vector C
Query ------>|                                            |--> vector Q
             +--------------------------------------------+

Redis vector search: tìm các vector gần Q theo metric đã định nghĩa.
Ứng dụng: lọc quyền truy cập, loại nội dung lỗi thời, trả tài liệu phù hợp.
```

Một vector có thể biểu diễn văn bản, ảnh, âm thanh hoặc thuộc tính sản phẩm. Tuy nhiên, **Redis không tự hiểu ngữ nghĩa từ vector**: ý nghĩa xuất phát từ mô hình embedding, dữ liệu huấn luyện và cách ứng dụng tạo vector.

Bài này thuộc chương **Tìm kiếm và vector** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, kết nối Redis với các chủ đề String, Hash, JSON, Sorted Set, TTL, persistence, replication, clustering, Java client và đo hiệu năng. Trọng tâm là trả lời ba câu hỏi:

1. **Vector được biểu diễn bằng kiểu dữ liệu nào** và lưu ở đâu trong Redis?
2. **Số chiều (DIM)** ảnh hưởng thế nào đến dữ liệu, độ chính xác và tài nguyên?
3. **Phép đo khoảng cách (distance metric)** quyết định “gần” và “tương tự” ra sao?

### Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích embedding, vector, dimension, norm, similarity và distance.
- Phân biệt vector field của Redis Search với Redis **Vector Sets** và Hash/JSON chứa embedding.
- Chọn `FLOAT32`, `FLOAT64` và các kiểu ít bit hơn theo phiên bản, kiểm soát độ dài binary payload.
- Tính bằng tay `L2`, `COSINE` và `IP` rồi xác định thứ tự top-K.
- Tạo vector index `FLAT` hoặc `HNSW`, truy vấn KNN và lọc metadata trong Redis Search.
- Dùng Vector Sets `VADD`, `VDIM`, `VSIM` khi môi trường hỗ trợ Redis 8+.
- Kiểm soát model version, dimension mismatch, normalization, precision, ANN recall và vận hành Java.

## 2. Embedding vector là gì?

Trong không gian `d` chiều, một vector được viết:

\[
\mathbf{x}=[x_1,x_2,\ldots,x_d]
\]

Mỗi phần tử `x_i` là một thành phần số. Ví dụ:

```text
A = [0.8, 0.1, -0.4]      d = 3
B = [0.7, 0.2, -0.5]      d = 3
C = [-0.1, 0.9, 0.2]      d = 3
```

Trong một bài toán minh họa, A và B có thể được mô hình ánh xạ thành các nội dung tương tự, còn C thể hiện nội dung khác. Nhưng **không được tự diễn giải** rằng chiều thứ nhất luôn là “độ quan trọng”, chiều thứ hai là “tâm trạng” hoặc rằng hai mô hình bất kỳ đều định nghĩa các chiều như nhau.

### 2.1. Embedding khác metadata nghiệp vụ

| Thành phần | Ví dụ | Nơi lưu thường gặp | Vai trò |
|---|---|---|---|
| Văn bản nguồn | `"Redis phù hợp cache"` | Database, Redis Hash/JSON | Nội dung để hiển thị/kiểm chứng |
| Embedding | `[0.12,-0.30,...]` | Redis vector field hoặc Vector Set | Đo tương tự trong không gian số |
| Model ID/version | `embed-v3` | Metadata + cấu hình index | Biết nguồn và ngữ nghĩa embedding |
| Category | `database` | TAG/Hash/JSON | Filter có cấu trúc |
| Thời gian cập nhật | `updatedAt` | NUMERIC/Hash/JSON | Filter độ mới và khôi phục |
| ACL/tenant | `tenant-42` | Metadata và tầng quyền | Không rò rỉ kết quả giữa khách hàng |

**Vector similarity không bằng xác thực nội dung**. Hai vector gần nhau có thể thuộc tài liệu sai, đã hết hạn hoặc người dùng không có quyền truy cập. Phải kết hợp kiểm tra metadata và nguồn dữ liệu.

### 2.2. Kết quả embedding phụ thuộc mô hình

Mô hình M có thể trả `d=384` chiều, mô hình N có thể trả `d=768` hoặc `d=1536`. Các kích thước này là **ví dụ phổ biến**, không phải tham số Redis tự chọn thay mô hình.

Tất cả embedding trong một index dùng một vector field phải tương thích về:

1. **Số chiều**.
2. **Thứ tự các chiều và không gian vector** (cùng model, cùng phiên bản hoặc có bảo đảm tương thích).
3. **Tiền xử lý**: chuẩn hóa văn bản, chunking, tokenization và loại nội dung.
4. **Chính sách chuẩn hóa vector** và metric truy vấn.
5. **Kiểu số, serialization và endianness** nếu lưu binary.

Hai model đều tạo vector 768 chiều **không có nghĩa** khoảng cách giữa các vector do hai model tạo ra là có ý nghĩa. Khi model thay đổi, nên tái tạo embeddings và quản lý index theo version.

## 3. Các cách lưu vector trong Redis: đừng nhầm “field” với “data type”

Có **hai hướng tính năng** nên phân biệt.

### 3.1. Redis Search: trường VECTOR trong chỉ mục Hash/JSON

Redis Query Engine / Redis Search có thể tạo **chỉ mục thứ cấp** trên một trường vector trong Redis Hash hoặc JSON document:

```text
Redis Hash: doc:001
    title      -> "Học Redis"
    category   -> "database"
    embedding  -> <binary FLOAT32 blob>
               |
               v
FT.CREATE ... SCHEMA embedding VECTOR FLAT/HNSW ...
               |
               v
FT.SEARCH ... KNN ... -> IDs, distance, metadata
```

Hoặc:

```text
RedisJSON: jdoc:001
{
  "title": "Học Redis",
  "category": "database",
  "embedding": [0.1, 0.2, ...]
}
               |
               v
FT.CREATE ... ON JSON SCHEMA $.embedding AS embedding VECTOR ...
```

Ở đây, **vector field là một trường được Search index hóa**, không phải một Redis key có `TYPE=vector`. Source vẫn là Redis Hash hoặc RedisJSON document. Index có thể chọn `FLAT`, `HNSW` và, trên bản tương thích, `SVS-VAMANA`.

### 3.2. Redis Vector Sets: kiểu dữ liệu chuyên biệt từ Redis 8

Redis 8.0 bổ sung **Vector Sets**, có các lệnh:

- `VADD key ... element`: thêm/cập nhật vector của một element.
- `VDIM key`: đọc số chiều được dùng trong Vector Set.
- `VEMB key element`: đọc vector được khôi phục gần đúng từ dữ liệu lưu.
- `VSIM key ...`: tìm phần tử tương tự với vector hoặc element.
- `VCARD key`: đếm số element.

Vector Sets dùng chỉ mục gần đúng và thường chuẩn hóa/quantize vector để tối ưu cho **cosine-style similarity**. Đây là **API và kiểu lưu trữ khác** với `FT.CREATE VECTOR`, không dùng chung schema hay metric tùy chọn như Search.

| Tiêu chí | Redis Search VECTOR field | Redis Vector Sets |
|---|---|---|
| Phần lưu gốc | Hash field binary hoặc JSON array | Vector Set key chứa các element |
| Định nghĩa chiều | `DIM` trong schema `FT.CREATE` | Chiều của vector khi tạo Set; `VDIM` để xem |
| Mô hình tìm | `FT.SEARCH` KNN/range, metadata filter | `VSIM` theo vector/element, filter thuộc tính Vector Set |
| Metrics | `L2`, `IP`, `COSINE` | Similarity dựa trên định hướng cosine |
| Index | `FLAT`, `HNSW`, `SVS-VAMANA` tùy phiên bản | Cơ chế chỉ mục vector set riêng |
| Score trả về | **Distance** của metric trong index, thấp hơn thường tốt hơn | **Similarity score**, lớn hơn tốt hơn |
| Hỗ trợ phiên bản | Search-capable Redis deployment | Redis Open Source 8.0+ và môi trường hỗ trợ |

**Không được chuyển lẫn cú pháp**: `FT.SEARCH idx ...` không tự truy vấn nội dung một Vector Set; `VSIM key ...` không tự dùng schema `FT.CREATE`.

## 4. Số chiều (DIM) là gì và kiểm tra ra sao?

Nếu một vector gồm 3 số, `DIM=3`. Nếu embedding gồm 768 số, `DIM=768`. Trong một vector index Redis Search, query vector **phải có chính xác số chiều đã định nghĩa ở index**.

```text
Index VECTOR ... TYPE FLOAT32 DIM 3

Hợp lệ:
  [0.1, -0.2, 0.7]       số phần tử = 3

Không hợp lệ:
  [0.1, -0.2]            thiếu 1 chiều
  [0.1, -0.2, 0.7, 1.0]  thừa 1 chiều
```

### 4.1. Vì sao không thể padding tùy tiện?

Nếu model trả 384 chiều mà index định nghĩa 768, **không nên tự nối thêm 384 số 0** để “đủ DIM”. Bạn đã biến đổi không gian vector mà không có bảo đảm kết quả đo khoảng cách còn có ý nghĩa với các vector trong index.

Tương tự, cắt 768 xuống 384 chiều bằng cách bỏ nửa cuối không phải một kỹ thuật giảm chiều có kiểm chứng. Nếu muốn giảm chiều, dùng model có chế độ output dimension được hỗ trợ hoặc kỹ thuật học/chiếu giảm chiều đã được đánh giá, rồi **cập nhật toàn bộ index** với phiên bản nhất quán.

### 4.2. DIM và memory payload tối thiểu

Với `d` chiều và `b` byte mỗi phần tử:

\[
\operatorname{payloadBytes}=d\times b
\]

Ví dụ với `d=768`:

| Kiểu phần tử | Số byte/chiều | Payload thô của một vector 768 chiều |
|---|---:|---:|
| `FLOAT64` | 8 | 6.144 byte (6 KiB) |
| `FLOAT32` | 4 | 3.072 byte (3 KiB) |
| `FLOAT16` hoặc `BFLOAT16` | 2 | 1.536 byte (1,5 KiB) |
| `INT8` hoặc `UINT8` | 1 | 768 byte |

Đây là **payload thô**, chưa cộng index, graph edges, metadata, key/Hash/JSON overhead, allocator, replication, persistence và buffers. Nếu có 1 triệu vector FLOAT32/768 chiều, chỉ riêng payload có thể gần **3,07 GB** (đơn vị thập phân) trước overhead của index.

### 4.3. DIM lớn hơn có luôn tốt hơn?

**Không.** DIM lớn làm tăng chi phí lưu, truyền, tính distance và xây dựng index; độ chính xác retrieval còn phụ thuộc mô hình, task, chất lượng dữ liệu, chunking, metric và training.

| DIM cao | DIM thấp |
|---|---|
| Có thể giữ nhiều đặc trưng theo một model phù hợp | Ít memory và băng thông hơn |
| Chi phí distance và index thường cao hơn | Dễ đạt throughput cao hơn |
| Không tự bảo đảm ngữ nghĩa tốt hơn | Có thể làm mất thông tin nếu giảm chiều không phù hợp |

Quyết định nên dựa trên bộ đánh giá thực tế như recall@K, precision@K, MRR, nDCG, latency, memory và tổng chi phí, chứ không theo khẩu hiệu “nhiều chiều luôn chính xác hơn”.

## 5. Kiểu phần tử vector và độ chính xác số

Một embedding là **dãy số**, nhưng những con số ấy có thể được lưu ở nhiều định dạng. Redis Search hỗ trợ các kiểu tùy theo phiên bản:

| TYPE | Đặc điểm | Lưu ý |
|---|---|---|
| `FLOAT32` | Floating-point 32-bit, lựa chọn cơ bản rộng rãi | Cân bằng độ chính xác và memory |
| `FLOAT64` | Floating-point 64-bit, độ chính xác cao hơn | Gấp đôi byte so với FLOAT32 |
| `FLOAT16` | 16-bit, mantissa ngắn hơn, giảm memory | Cần Redis Search 2.10+ hoặc bản tích hợp tương đương |
| `BFLOAT16` | 16-bit, giữ phạm vi số mũ rộng, giảm precision | Cần Redis Search 2.10+ hoặc bản tích hợp tương đương |
| `INT8` | 8-bit signed, vector lượng tử hóa | Tùy phiên bản, từ Redis 8; cần benchmark recall |
| `UINT8` | 8-bit unsigned, vector lượng tử hóa | Tùy phiên bản, từ Redis 8; cần phép scale/zero-point phù hợp |

Đối với Redis Search, không phải **mọi index algorithm** đều dùng được tất cả TYPE. Ví dụ, các kiểu lượng tử hóa và hỗ trợ `SVS-VAMANA` có giới hạn riêng theo release. Trước khi triển khai, kiểm tra tài liệu chính thức cho **đúng Redis version, module/Query Engine version và kiến trúc CPU**.

### 5.1. FLOAT32 và FLOAT64

FLOAT32 phù hợp với phần lớn embedding từ model. Java thường dùng `float[]` cho FLOAT32; `double[]` không tự đồng nghĩa với FLOAT64 blob vì **kiểu byte phải đúng schema**.

Ví dụ:

```text
float32[3]:  3 x 4 = 12 bytes
float64[3]:  3 x 8 = 24 bytes
```

Nếu index yêu cầu `TYPE FLOAT32 DIM 3`, payload dạng 24 byte của ba số double **không phải** vector hợp lệ của schema đó. Redis không tự suy ra bạn muốn chuyển 64-bit sang 32-bit.

### 5.2. FLOAT16/BFLOAT16 và lượng tử hóa

FLOAT16 và BFLOAT16 giảm payload xuống một nửa so với FLOAT32, nhưng hai định dạng **khác nhau**:

- FLOAT16 dành nhiều bit cho độ chính xác tương đối trong một miền động hẹp hơn.
- BFLOAT16 dành nhiều bit cho phần số mũ nên giữ được miền độ lớn gần FLOAT32, đổi lấy ít bit mantissa.

INT8/UINT8 thường cần chiến lược **quantization**, scale và có thể zero-point; chuyển đơn giản `(byte) x` trên mọi embedding sẽ làm mất thông tin hoặc tràn. Compression có thể làm khoảng cách/ thứ tự gần nhất thay đổi. Hãy đánh giá recall trên dataset thật trước khi chuyển TYPE.

### 5.3. Giá trị NaN, infinity và vector zero

Một vector tốt cho similarity search cần:

- Đúng DIM và TYPE.
- Mỗi component hữu hạn (không NaN, `+inf`, `-inf`).
- Với cosine, **norm khác 0**: góc với zero vector không xác định.
- Dữ liệu không hoàn toàn rỗng vì model/encoder gặp lỗi.
- Có model version khớp index.

Kiểm tra ở Java trước khi gửi Redis; không bắt lỗi server rồi thay toàn bộ vector bằng zeros để “cho qua”.

## 6. Ba phép đo: L2, COSINE và IP

Redis Search vector index hỗ trợ các `DISTANCE_METRIC` phổ biến: `L2`, `COSINE` và `IP`. Với hai vector `u` và `v` có cùng DIM, khoảng cách phải được hiểu theo **hợp đồng metric cụ thể**.

### 6.1. L2 — khoảng cách Euclid

\[
d_{\mathrm{L2}}(u,v)
=\sqrt{\sum_{i=1}^{d}(u_i-v_i)^2}
\]

L2 coi vector là các điểm trong không gian, đo độ dài đoạn thẳng giữa chúng. L2 nhỏ ⇒ hai điểm gần nhau, tính cả hướng **và độ lớn**.

Ví dụ:

```text
u = [1, 2]
v = [4, 6]
L2 = sqrt((1-4)^2 + (2-6)^2)
   = sqrt(9+16)
   = 5
```

Nếu hai vector cùng hướng nhưng một vector có độ dài lớn gấp 10 lần, L2 có thể rất lớn; độ lớn của embedding do model sinh ra có thể ảnh hưởng mạnh đến kết quả.

### 6.2. COSINE — khoảng cách theo góc

Định nghĩa cosine similarity:

\[
\mathrm{cosSim}(u,v)
=\frac{u\cdot v}{\|u\|_2\|v\|_2}
\]

Redis Search dùng **cosine distance**:

\[
d_{\mathrm{COSINE}}(u,v)=1-\mathrm{cosSim}(u,v)
\]

Với vector khác zero:

| Quan hệ | Cosine similarity | Cosine distance |
|---|---:|---:|
| Cùng hướng | 1 | 0 |
| Vuông góc | 0 | 1 |
| Ngược hướng | -1 | 2 |

**Khoảng cách thấp hơn nghĩa là tương tự hơn.** Không nhầm score khoảng cách Redis trả với cosine similarity: một document có `distance=0.1` nghĩa là cosine similarity gần 0.9, không phải “chỉ 10% tương tự” theo phép diễn giải tùy tiện. Ngay cả 0.9 cũng **không phải xác suất** document đúng.

Cosine thường phù hợp embedding ngữ nghĩa khi **hướng** quan trọng hơn độ lớn; nhưng metric tốt nhất vẫn phải dựa trên đặc điểm model và đánh giá.

### 6.3. IP — inner product và cách Redis biến thành distance

Inner product (dot product) là:

\[
u\cdot v=\sum_{i=1}^{d}u_i v_i
\]

Trong Redis Search, metric `IP` được biểu diễn theo **distance**:

\[
d_{\mathrm{IP}}(u,v)=1-u\cdot v
\]

Vì thế **IP distance nhỏ hơn ⇒ dot product lớn hơn ⇒ được xếp trước**. IP distance **có thể âm** nếu dot product lớn hơn 1, và không bị giới hạn trong 0–2 như cosine distance.

Đừng lấy kết quả `distance=-9` rồi cho là lỗi; có thể đó là `IP` khi query/reference chưa chuẩn hóa và dot product bằng 10. Ngược lại, `VSIM ... WITHSCORES` của **Vector Sets** báo *similarity* theo thang riêng, không dùng công thức distance của Redis Search IP.

## 7. So sánh bằng số: cùng query, ba metric cho thứ tự khác

Cho query và ba vector 2 chiều:

```text
q = [1,   0]       norm = 1
A = [10,  0]       norm = 10   (cùng hướng, độ dài lớn)
B = [0.8, 0.6]     norm = 1    (lệch góc ít, gần về tọa độ)
C = [-1,  0]       norm = 1    (ngược hướng)
```

Kết quả toán học:

| Candidate | L2 từ q | Cosine distance | IP distance = 1-dot |
|---|---:|---:|---:|
| A | 9 | 0 | -9 |
| B | \(\sqrt{0.4}\approx0.63246\) | 0.2 | 0.2 |
| C | 2 | 2 | 2 |

**Thứ tự từ gần đến xa:**

- Theo `L2`: **B → C → A**.
- Theo `COSINE`: **A → B → C**.
- Theo `IP`: **A → B → C**.

Điều này giải thích vì sao **chọn metric không phải cấu hình trang trí**. Cùng ba vector, L2 coi A rất xa vì độ lớn 10, trong khi cosine coi A giống hướng query hoàn toàn.

### 7.1. Ví dụ trực giác về chuẩn hóa

Với `q=[1,0]` và `A=[10,0]`:

```text
cosSim(q,A) = (1*10 + 0*0) / (1*10) = 1
cosDistance(q,A) = 0
L2(q,A) = 9
IPDistance(q,A) = 1-10 = -9
```

Vì thế, một ngưỡng như `distance < 0.3` **không thể áp dụng nguyên xi** cho cả L2, COSINE và IP. Ngưỡng phải gắn với metric, model và dữ liệu thử nghiệm.

## 8. Chuẩn hóa vector và hệ quả khi đổi metric

L2 norm của vector:

\[
\|v\|_2=\sqrt{\sum_i v_i^2}
\]

Chuẩn hóa về vector đơn vị:

\[
\hat v=\frac{v}{\|v\|_2}\quad(\|v\|_2>0)
\]

Khi **cả query và document đều được chuẩn hóa unit length**:

\[
\hat u\cdot\hat v=\mathrm{cosSim}(\hat u,\hat v)
\]

và:

\[
\|\hat u-\hat v\|_2^2
=2(1-\hat u\cdot\hat v)
=2\,d_{\mathrm{COSINE}}(\hat u,\hat v)
\]

Do đó, với dữ liệu chuẩn hóa nhất quán và cách tính lý tưởng, các metric này có thể **cho cùng thứ tự xếp hạng** nhưng **distance được trả ra vẫn khác thang**:

- COSINE distance = `1 - dot`.
- IP distance = `1 - dot` với vector đơn vị.
- L2 distance = `sqrt(2 × cosineDistance)`.

Khi vector chưa chuẩn hóa, thứ tự có thể khác đáng kể. Ngoài ra, ANN/quantization/numeric rounding có thể khiến kết quả thực tế khác phép tính lý tưởng.

### 8.1. Zero vector phải bị loại trước cosine

Với `v=[0,0,0]`, norm bằng 0, nên công thức cosine có mẫu số 0. Đừng ép nó thành similarity 0 rồi gửi Redis. Hãy:

1. Phát hiện zero vector/NaN sau bước embedding.
2. Ghi nhận nguyên nhân: input rỗng, encoder lỗi, model bị trả mặc định.
3. Từ chối tạo index entry hoặc sử dụng fallback tìm kiếm text đã thiết kế.
4. Không nhân bản vector zero để “đủ DIM”.

### 8.2. Chọn metric theo đúng embedding model

| Trường hợp | Lựa chọn nên thử | Vì sao |
|---|---|---|
| Text semantic embeddings | `COSINE` thường là baseline | Hướng biểu diễn ngữ nghĩa |
| Model huấn luyện dot-product retrieval | `IP` | Phù hợp objective của model |
| Vectors diễn giải theo tọa độ đặc trưng có thang chuẩn | `L2` | Độ lệch theo từng chiều và độ lớn có ý nghĩa |
| Embeddings đã L2-normalized | Thử COSINE/IP/L2 | Có liên hệ thứ tự toán học; chọn theo performance |
| Có quantization hoặc ANN | Benchmark tất cả trên tập gán nhãn | Khoảng cách đo được có thể bị nhiễu |

Không lựa chọn metric chỉ vì tên “similarity” hấp dẫn hơn. Tối ưu dựa trên mục tiêu truy hồi và yêu cầu latency/memory thực.

## 9. Redis Search: khai báo VECTOR field với DIM và metric

Đối với Hash, một ví dụ index dùng `FLOAT32`, ba chiều và `COSINE`:

```redis
FT.CREATE idx:lab:vectors:hash
  ON HASH PREFIX 1 lab:vec:doc:
  SCHEMA
    title TEXT
    category TAG
    embedding VECTOR FLAT 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
```

Đây là **một Redis command nhiều dòng để dễ đọc**; khi chạy bằng `redis-cli`, gửi các đối số trong một lần gọi hoặc một dòng. Số `6` sau `FLAT` là **số token tham số thuộc tính** (3 cặp tên/giá trị), **không phải DIM**.

Đối với RedisJSON, có thể khai báo field từ JSONPath:

```redis
FT.CREATE idx:lab:vectors:json
  ON JSON PREFIX 1 lab:vec:jdoc:
  SCHEMA
    $.title AS title TEXT
    $.category AS category TAG
    $.embedding AS embedding VECTOR FLAT 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
```

Tạo document mẫu trên Redis deployment có RedisJSON và Search:

```bash
redis-cli JSON.SET lab:vec:jdoc:001 '$' '{"title":"Cache trong Redis","category":"database","embedding":[1,0,0]}'
redis-cli JSON.SET lab:vec:jdoc:002 '$' '{"title":"Lưu dữ liệu trong bộ nhớ","category":"database","embedding":[0.8,0.6,0]}'
redis-cli JSON.SET lab:vec:jdoc:003 '$' '{"title":"Nấu ăn tại nhà","category":"lifestyle","embedding":[-1,0,0]}'
redis-cli FT.INFO idx:lab:vectors:json
```

Ba embedding ở đây được **tự chọn để minh họa toán học**, không phải output của một model ngôn ngữ thực. Index có `DIM 3` nên vector query cũng cần ba phần tử. Một model embedding 384 chiều **không thể truy vấn** index DIM=3 chỉ bằng cách thay tên.

### 9.1. Phân biệt Hash binary và JSON numeric array

| Storage | Trường embedding | Cách gửi |
|---|---|---|
| `ON HASH` | Hash field chứa binary-safe blob | `HSET doc:key embedding <raw FLOAT32 bytes>` |
| `ON JSON` | JSON property là array số | `JSON.SET doc:key '$.embedding' '[0.1,0.2,0.3]'` |

Với Hash, không gửi string `"0.1,0.2,0.3"` rồi kỳ vọng Redis hiểu đây là ba float. Index Hash thường đọc **các byte dạng số thực đúng TYPE và DIM**. Với JSON, gửi array số thực, không gửi JSON string chứa dấu ngoặc mảng như `"[\\"0.1\\",...]"`.

### 9.2. Index type: FLAT, HNSW, SVS-VAMANA

| Algorithm | Mô hình | Ưu điểm | Đánh đổi |
|---|---|---|---|
| `FLAT` | Tính khoảng cách chính xác với các vector được xét | Ground truth mạnh, dễ đánh giá recall | Thời gian truy vấn thường tăng theo số vector cần duyệt |
| `HNSW` | Graph ANN (*approximate nearest neighbor*) | Latency thấp hơn trên tập lớn | Tăng memory/index build; có thể bỏ sót hàng xóm thật sự gần nhất |
| `SVS-VAMANA` | ANN graph với tùy chọn tối ưu/compression | Phù hợp bài toán memory và throughput lớn trên bản hỗ trợ | Tính năng, TYPE và phần cứng hỗ trợ phụ thuộc release |

Không có thuật toán “tốt nhất cho mọi trường hợp”. `FLAT` thích hợp khi tập nhỏ hoặc cần exact baseline; `HNSW` phổ biến cho tập lớn; `SVS-VAMANA` cân nhắc khi bản Redis và hạ tầng hỗ trợ cùng nhu cầu nén.

Tham số index như `M`, `EF_CONSTRUCTION`, `EF_RUNTIME` hoặc compression thay đổi tradeoff memory, thời gian xây dựng, recall và latency. Khi benchmark, luôn cố định **cùng dataset, cùng query, cùng metric và model version**.

## 10. FT.SEARCH: query vector và distance của top-K

Khi index đã được tạo, truy vấn KNN theo một query vector có dạng khái niệm:

```text
FT.SEARCH index_name
  "*=>[KNN K @embedding $q AS vector_distance]"
  PARAMS 2 q <raw_vector_blob>
  SORTBY vector_distance ASC
  RETURN 2 title vector_distance
  LIMIT 0 K
  DIALECT 2
```

**Không chép nguyên chuỗi** `<raw_vector_blob>` vào terminal: đây là placeholder mô tả **đối số nhị phân** được client gửi cho Redis. Với `FLOAT32 DIM 3`, blob phải chứa đúng **12 byte** mã hóa ba số float, không phải văn bản có dấu phẩy. Các lệnh KNN của Redis Search cần query dialect hỗ trợ vector (thường dùng `DIALECT 2` trở lên).

Ý nghĩa:

- `KNN K`: chọn K hàng xóm gần nhất theo metric đã khai báo ở index.
- `@embedding`: tên field đã tạo trong schema (khác tên property JSON nếu có alias).
- `$q`: tham số binary query vector; dùng parameter binding thay vì ghép byte vào query string.
- `AS vector_distance`: đặt alias cho score khoảng cách.
- `SORTBY vector_distance ASC`: **khoảng cách nhỏ nhất đứng trước**.
- `LIMIT 0 K`: yêu cầu trả đủ K kết quả; nếu không, giới hạn phân trang mặc định có thể cắt số kết quả trả về.

**Chú ý:** FT.SEARCH có thể có cơ chế xếp hạng text score nếu không sort theo distance, vì vậy đừng suy ra thứ tự trả về luôn là top-K theo metric khi thiếu `SORTBY`.

### 10.1. KNN khác vector range query

Hai kiểu tìm kiếm thường gặp:

| Truy vấn | Câu hỏi | Kết quả |
|---|---|---|
| KNN | “Cho tôi 10 document gần nhất” | Tối đa 10, kể cả khi tất cả tương đối xa |
| Vector range | “Document nào có distance trong bán kính r?” | Phụ thuộc ngưỡng r, có thể 0 hoặc nhiều hơn 10 |

Cú pháp range khái niệm:

```text
FT.SEARCH idx:lab:vectors:json
  "@embedding:[VECTOR_RANGE $radius $q]=>{$YIELD_DISTANCE_AS: vector_distance}"
  PARAMS 4 radius 0.3 q <raw_vector_blob>
  SORTBY vector_distance ASC
  DIALECT 2
```

Ngưỡng `radius=0.3` có ý nghĩa theo **metric của index**. Đối với COSINE, nó khác ngưỡng L2=0.3 hay IP=0.3. Hãy hiệu chỉnh threshold bằng tập query có nhãn để cân bằng precision và recall.

### 10.2. Kết hợp metadata filter (hybrid search)

Ví dụ chỉ tìm các tài liệu có category `database` rồi xếp theo vector distance:

```text
FT.SEARCH idx:lab:vectors:json
  "(@category:{database})=>[KNN 3 @embedding $q AS vector_distance]"
  PARAMS 2 q <raw_vector_blob>
  SORTBY vector_distance ASC
  RETURN 3 title category vector_distance
  LIMIT 0 3
  DIALECT 2
```

Filter metadata dùng schema index tương ứng (TAG, TEXT, NUMERIC, GEO...), **không tự quét mọi field ngoài index như phép JOIN SQL**. Nó giúp tránh một lỗi phổ biến của cách “KNN top 3 trước rồi mới lọc category”: nếu top-3 toàn cục đều không thuộc category yêu cầu, API có thể trả 0 dù còn nhiều tài liệu đúng category ở vị trí xa hơn.

**Vẫn cần kiểm tra quyền và dữ liệu nghiệp vụ** ở tầng phù hợp khi trả kết quả. Một filter tag trong Redis không tự thay thế ACL, đặc biệt với thông tin tenant hoặc các quyền có thể thay đổi giữa truy vấn và trả response.

### 10.3. Truy vấn KNN có kiểm soát kết quả trả về

Nếu index có hàng triệu vector nhưng API chỉ cần ID/tên/khoảng cách, tránh trả cả embedding 1536 chiều trong mỗi kết quả. Chọn đúng trường trong `RETURN`, giới hạn K và phân trang. Một query vector lớn đã tốn băng thông đi vào; trả hàng trăm embedding lớn ra cùng lúc lại tăng áp lực mạng và Java heap.

Với model mới, điểm cosine distance của cùng một tài liệu có thể thay đổi do không gian embedding mới. Không giữ nguyên ngưỡng áp dụng cho model cũ mà chưa đánh giá lại.

## 11. Redis Vector Sets: VADD, VDIM, VEMB và VSIM

Redis Vector Sets (khả dụng từ Redis 8.0 trên deployment hỗ trợ) có API thuận tiện để thao tác **tập vector**. Không cần dựng `FT.CREATE` trước khi dùng một Vector Set.

### 11.1. Ví dụ chạy được với dữ liệu ba chiều

```bash
redis-cli DEL lab:vecset:demo
redis-cli VADD lab:vecset:demo VALUES 3 1 0 0 north
redis-cli VADD lab:vecset:demo VALUES 3 0.8 0.6 0 northeast
redis-cli VADD lab:vecset:demo VALUES 3 -1 0 0 south

redis-cli VCARD lab:vecset:demo
redis-cli VDIM lab:vecset:demo
redis-cli VEMB lab:vecset:demo north
redis-cli VSIM lab:vecset:demo VALUES 3 1 0 0 WITHSCORES COUNT 3
```

Đây là các vector minh họa theo hình học. Các lệnh cho kết quả:

- `VCARD`: có 3 element.
- `VDIM`: số chiều 3, trừ khi đã dùng chế độ giảm chiều được hỗ trợ.
- `VEMB`: trả vector **gần đúng** của element đã lưu.
- `VSIM`: trả phần tử theo **độ tương tự**, kèm similarity score khi dùng `WITHSCORES`.

**Không khẳng định kết quả numeric trùng tuyệt đối** với vector đưa vào: Vector Sets có thể chuẩn hóa và lượng tử hóa dữ liệu (mặc định thường dùng dạng lượng tử 8-bit). Các điểm cực kỳ gần nhau có thể chịu sai số đo/khả năng ANN.

### 11.2. VSIM có semantics score khác FT.SEARCH

Theo tài liệu Vector Sets, `VSIM WITHSCORES` trả **similarity score** trên thang từ 0 đến 1, **cao hơn nghĩa là giống hơn**. Đây không phải `d_COSINE=1-cosSim` của Redis Search, cũng không phải `d_IP=1-dot`.

| Cơ chế | Trường được trả | Thứ tự mong muốn |
|---|---|---|
| Redis Search `COSINE` | Distance | **ASC**: nhỏ nhất trước |
| Redis Search `L2` | Distance | **ASC** |
| Redis Search `IP` | Distance = `1-dot` | **ASC** |
| Vector Sets `VSIM WITHSCORES` | Similarity score | **DESC**: lớn nhất trước |

Không gửi một ngưỡng `0.8` duy nhất qua cả FT.SEARCH và VSIM rồi kỳ vọng cùng tập kết quả. Cần quy đổi/chọn ngưỡng theo đặc tả từng API và đánh giá thực nghiệm.

### 11.3. Kiểu input của VADD và lưu dữ liệu

`VADD` chấp nhận:

- `VALUES N x1 x2 ... xN`: N số dạng chuỗi, thuận tiện khi học với redis-cli.
- `FP32 <binary_blob>`: blob FLOAT32 theo little-endian, cần client binary-safe.
- Tùy chọn lượng tử như `NOQUANT`, `Q8`, `BIN` tùy lệnh và cấu hình.

Ví dụ lệnh đầu tiên với `NOQUANT` (khi được hỗ trợ):

```redis
VADD lab:vecset:noquant VALUES 3 1 0 0 north NOQUANT
```

Các tùy chọn về kiểu lưu/quantization có thể phải được chọn **ngay khi tạo set**; không mặc định có thể đổi toàn bộ dữ liệu hiện tại chỉ bằng việc đặt tùy chọn mới trong một VADD sau.

### 11.4. VDIM và REDUCE không giống DIM của Search

`VDIM key` cho biết số chiều mà Vector Set đang lưu. Nếu dùng `VADD ... REDUCE n ...` để chiếu giảm chiều, VDIM có thể trả **số chiều sau giảm**; query `VSIM` vẫn phải sử dụng kích thước input phù hợp với cơ chế REDUCE và không được tự cắt vector đầu vào tùy ý.

Điều này **khác** `DIM` là thuộc tính field của Redis Search index. Không dùng `VDIM` để kiểm tra số chiều của một field tạo bằng `FT.CREATE`; hãy đọc index schema qua `FT.INFO` và cấu hình model.

### 11.5. TRUTH để kiểm chứng approximate search

Vector Sets hỗ trợ lựa chọn `TRUTH` trên `VSIM` để thực hiện quét tuyến tính chính xác làm baseline:

```bash
redis-cli VSIM lab:vecset:demo VALUES 3 1 0 0 WITHSCORES COUNT 3 TRUTH
```

So sánh kết quả của lệnh này với VSIM thông thường trên dataset đủ lớn để xem chất lượng truy hồi. Đừng dùng TRUTH một cách mặc định cho mọi request production khi tập hàng triệu vectors: phép tìm chính xác có chi phí lớn hơn ANN.

## 12. Format nhị phân: vector FLOAT32 không phải CSV

Một trong các lỗi tích hợp thường gặp là:

```text
Index: TYPE FLOAT32 DIM 3
Ứng dụng truyền: "0.1,0.2,0.3"
```

Chuỗi CSV này không phải một blob 12 byte gồm ba số IEEE‑754 float32. Nó là nhiều ký tự text ASCII/UTF‑8. Với Hash vector field và query parameter, cần **binary-safe payload đúng chuẩn**.

### 12.1. Byte order little-endian và số byte

Ví dụ ba số float32:

```text
[1.0f, 0.0f, -1.0f]

IEEE-754 32-bit:
  1.0f  -> 0x3F800000
  0.0f  -> 0x00000000
 -1.0f  -> 0xBF800000

Little-endian byte sequence:
  00 00 80 3F | 00 00 00 00 | 00 00 80 BF

Tổng: 3 * 4 = 12 byte.
```

Java `ByteBuffer` mặc định dùng **BIG_ENDIAN**, nên phải đặt thứ tự byte có chủ đích khi encoding theo chuẩn blob của client/Redis. Với Redis Vector Sets `VADD FP32`, tài liệu chính thức yêu cầu **little-endian**. Đối với Redis Search Hash blob, hãy xác nhận tiêu chuẩn binary và serializer cùng client, và áp dụng nhất quán cho dữ liệu và query.

### 12.2. Hash field và JSON khác nhau về encoding

| Trường hợp | Dạng gửi | Ví dụ |
|---|---|---|
| Redis Search `ON HASH` | Blob binary | `float[]` → ByteBuffer → byte[] |
| Redis Search `ON JSON` | JSON array của số | `[1.0,0.0,-1.0]` |
| Query `FT.SEARCH ... $q` | Blob binary theo TYPE/DIM index | `PARAMS 2 q <bytes>` |
| Vector Sets `VADD VALUES 3` | Số được stringify theo cú pháp VADD | `VALUES 3 1 0 -1` |
| Vector Sets `VADD FP32` | Blob float32 little-endian | `FP32 <12 bytes>` |

**Một JSON array không thay thế trực tiếp cho binary query parameter** trong FT.SEARCH. JSON là cách lưu vector field của document, còn FT.SEARCH nhận query vector theo giao thức lệnh/search index.

### 12.3. Validate đúng số byte

Với FLOAT32:

\[
\operatorname{expectedLength}=4\times DIM
\]

Nếu DIM=384, query blob cần 1.536 byte; DIM=768 cần 3.072 byte; DIM=1536 cần 6.144 byte. Những con số này là payload không tính overhead RESP.

Đừng dùng `String.getBytes(UTF_8)` trên danh sách số biểu diễn bằng text để tạo vector. Binary phải được mã hóa từ **giá trị số** theo datatype index, không qua bước stringify CSV.

## 13. Java: kiểm tra DIM và tính ba phép đo

Đây là một ví dụ Java thuần, không cần Redis client, dùng để **kiểm tra toán học và dữ liệu đầu vào trước khi tích hợp**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorMathAndCodec {
    private VectorMathAndCodec() {}

    public static void validate(float[] vector, int expectedDim,
                                boolean requireNonZeroNorm) {
        if (vector == null || vector.length != expectedDim
                || expectedDim <= 0) {
            throw new IllegalArgumentException("Vector dimension mismatch");
        }
        double sumSquares = 0.0;
        for (float x : vector) {
            if (!Float.isFinite(x)) {
                throw new IllegalArgumentException("NaN/Infinity not allowed");
            }
            sumSquares += (double) x * x;
        }
        if (requireNonZeroNorm && sumSquares == 0.0) {
            throw new IllegalArgumentException("Zero vector not valid for cosine");
        }
    }

    public static byte[] toFloat32Le(float[] vector, int expectedDim) {
        validate(vector, expectedDim, false);
        ByteBuffer buffer = ByteBuffer.allocate(expectedDim * Float.BYTES)
                .order(ByteOrder.LITTLE_ENDIAN);
        for (float x : vector) {
            buffer.putFloat(x);
        }
        return buffer.array();
    }

    public static double l2(float[] a, float[] b) {
        validate(a, b.length, false);
        validate(b, a.length, false);
        double sum = 0.0;
        for (int i = 0; i < a.length; i++) {
            double diff = (double) a[i] - b[i];
            sum += diff * diff;
        }
        return Math.sqrt(sum);
    }

    public static double dot(float[] a, float[] b) {
        validate(a, b.length, false);
        validate(b, a.length, false);
        double result = 0.0;
        for (int i = 0; i < a.length; i++) {
            result += (double) a[i] * b[i];
        }
        return result;
    }

    public static double cosineDistance(float[] a, float[] b) {
        validate(a, b.length, true);
        validate(b, a.length, true);
        double na2 = dot(a, a);
        double nb2 = dot(b, b);
        return 1.0 - dot(a, b) / (Math.sqrt(na2) * Math.sqrt(nb2));
    }

    public static double ipDistance(float[] a, float[] b) {
        return 1.0 - dot(a, b);
    }

    public static void main(String[] args) {
        float[] q = {1f, 0f};
        float[] a = {10f, 0f};
        float[] b = {0.8f, 0.6f};

        System.out.println(l2(q, a));                 // 9.0
        System.out.println(l2(q, b));                 // ~0.63246
        System.out.println(cosineDistance(q, a));     // 0.0
        System.out.println(cosineDistance(q, b));     // ~0.2
        System.out.println(ipDistance(q, a));         // -9.0
        System.out.println(toFloat32Le(q, 2).length); // 8
    }
}
```

Số thực như 0.8, 0.6 trong float32 có thể không biểu diễn chính xác tuyệt đối; so sánh bằng sai số epsilon khi viết test, không so sánh text output bằng equality nếu kỳ vọng số thực.

### 13.1. Xử lý dimension mismatch trước Redis

Nếu model trả `float[768]` nhưng index dùng DIM=384:

```java
float[] embedding = encoder.embed(text);
VectorMathAndCodec.validate(embedding, 384, true);
```

Validation sẽ báo lỗi ngay trong ứng dụng thay vì cố truy vấn sai DIM. **Không** tự `Arrays.copyOf(embedding, 384)` rồi coi đây là embedding hợp lệ.

Trong thực tế nên lưu `expectedDim` và `modelVersion` như cấu hình của một **embedding pipeline** bất biến; khi service khởi động, có thể kiểm tra FT.INFO/index schema và từ chối traffic nếu không khớp.

### 13.2. Gửi binary qua Lettuce/Jedis

Với Redis Search HASH, ứng dụng phải dùng codec/command path cho phép gửi **byte[] nguyên vẹn**:

```java
// PSEUDOCODE: RedisBinaryPort do dự án hiện thực,
// không phải API chính thức của RedisCommands<String,String>.
float[] embedding = encoder.embed(content);
byte[] blob = VectorMathAndCodec.toFloat32Le(embedding, 768);

binaryPort.hsetBytes("lab:vec:doc:001", "embedding", blob);
binaryPort.hsetText("lab:vec:doc:001", "category", "database");

// Query parameter q phải là blob byte[] (không convert sang UTF-8 String).
SearchResult result = binaryPort.searchKnn(
    "idx:course:embedding", "embedding", blob, 10, "database"
);
```

Các thành phần `encoder`, `RedisBinaryPort` và `SearchResult` là pseudocode cấp kiến trúc, **không phải class được cam kết có sẵn trong Lettuce**. Hãy dùng binary-safe API của phiên bản client cụ thể, tham khảo ví dụ Jedis/Redis Query Engine và kiểm thử round-trip byte[] trong lab.

### 13.3. Index trên JSON dễ đọc, query vẫn phải đúng binary

Với RedisJSON, phần lưu vector có thể là JSON array số và Java dùng Jackson để serialize:

```java
// Jackson ObjectMapper có thể serialize float[] thành JSON array.
String vectorJson = objectMapper.writeValueAsString(embedding);
// Adapter thực thi JSON.SET docKey $.embedding vectorJson
jsonPort.setEmbedding("lab:vec:jdoc:001", "$.embedding", vectorJson);
```

Đây là pseudocode adapter, không phải API chuẩn của Jackson/RedisJSON. **FT.SEARCH KNN vẫn nhận vector query theo schema TYPE/DIM**, không phải cứ truyền lại JSON text array là đủ.

## 14. Hybrid search và sự khác nhau giữa semantic search với filter

Giả sử ứng dụng quản lý sản phẩm:

```text
Query: "máy pha cà phê nhỏ gọn"
Filter:
  category = home-appliance
  stock > 0
  price <= 3000000
  tenant = currentTenant
```

Truy vấn thuần vector có thể trả sản phẩm gần về nghĩa nhưng **không còn hàng** hoặc **không được phép hiển thị**. Redis Search cho phép kết hợp KNN với các field TAG/NUMERIC/TEXT được index.

```text
(@category:{home-appliance} @stock:[1 +inf] @price:[-inf 3000000])
  =>[KNN 10 @embedding $q AS distance]
```

**Điều kiện tiên quyết:** các field category/stock/price phải được khai báo trong Search schema với kiểu phù hợp. Index chỉ có field vector thì không thể tự dùng những field khác mà chưa lập chỉ mục như một SQL WHERE tùy ý.

### 14.1. Filter trước/sau top-K khác nhau

Một lỗi thường gặp:

```text
KNN top 10 trong toàn dataset
  -> lọc category và stock
  -> chỉ còn 1 sản phẩm phù hợp
```

Thực tế có thể còn nhiều sản phẩm hợp lệ ở hạng 11–100. Nếu hợp đồng API là “10 sản phẩm gần nhất **thỏa điều kiện**”, cần **hybrid vector query** hoặc lấy dư đủ và có giới hạn, không hậu lọc tùy tiện top-10 toàn cục.

Query planner có thể chọn các chiến lược filter như duyệt theo lô ứng viên hoặc brute force trên tập đã lọc để tối ưu latency. Đừng suy luận hybrid search là “phải chạy KNN toàn cục trước”.

### 14.2. Re-ranking và xác minh

Vector search phù hợp bước lấy ứng viên. Với hệ hỏi đáp, sau khi lấy top-K:

1. Xác minh tenant/ACL và metadata còn hiệu lực.
2. Kiểm tra nội dung nguồn/phiên bản cập nhật.
3. Có thể dùng cross-encoder/reranker để sắp xếp chính xác hơn.
4. Cắt đoạn và trả trích dẫn/nguồn theo yêu cầu.

Không dùng distance thấp làm chứng minh “tài liệu đúng về mặt sự thật”. Similarity chỉ là một **tín hiệu truy hồi**.

## 15. FLAT so với ANN: recall, latency và memory

### 15.1. Exact nearest neighbors

Với `FLAT`, Redis có thể dùng tính toán khoảng cách trực tiếp để tìm các hàng xóm gần nhất **trong tập được index và phù hợp filter**. Đó là baseline tốt để kiểm thử ANN.

### 15.2. HNSW và approximate search

`HNSW` dùng graph để tìm ứng viên hiệu quả, nhưng không phải lúc nào cũng cho đúng tập K hàng xóm gần nhất theo phép tính exact. Các tham số như:

- `M`: mức kết nối graph, ảnh hưởng memory và chất lượng recall.
- `EF_CONSTRUCTION`: nỗ lực xây graph, ảnh hưởng chất lượng/tốc độ index build.
- `EF_RUNTIME`: nỗ lực tìm kiếm, thường tăng để cải thiện recall và tốn latency hơn.

Thay đổi tham số không thể được quyết định chỉ bằng một query demo. Cần benchmark trên tập đủ đại diện, kể cả query khó, category hiếm và dữ liệu mới nhập.

### 15.3. Công thức recall@K

Giả sử dùng FLAT làm “ground truth”:

```text
Exact top-5:  {A, B, C, D, E}
ANN top-5:    {A, B, D, F, G}
Giao nhau:    {A, B, D} -> 3 phần tử

Recall@5 = 3 / 5 = 0.60
```

Với nhiều query, tính trung bình recall@K và cùng lúc đo latency p50/p95/p99, index memory, thời gian tạo index, throughput và lượng dữ liệu cập nhật. Một hệ thống ANN đạt recall tốt nhưng quá chậm hoặc quá tốn RAM vẫn không đáp ứng sản phẩm.

### 15.4. Compression và ranking có thể thay đổi

Nén/quantize embedding giúp giảm memory, nhưng khoảng cách có thể bị nhiễu do lượng tử hóa. Vì vậy:

- Đánh giá **recall@K của index sau nén** so với exact baseline.
- Kiểm thử các vector có distance rất sát nhau; thứ tự dễ bị đảo hơn.
- Không so sánh raw distance giữa hai TYPE khác nhau rồi coi có cùng độ chính xác.
- Nếu dùng reranking, giữ vector full precision hoặc nội dung nguồn ở vị trí phù hợp nếu cần tính toán lại.

### 15.5. Khi nào chọn index nào?

| Hoàn cảnh | Hướng khởi đầu | Điều phải kiểm chứng |
|---|---|---|
| Tập nhỏ, ưu tiên tính đúng | `FLAT` | Memory và p95 latency |
| Tập lớn, QPS cao | `HNSW` | Recall@K khi đổi EF_RUNTIME và M |
| Cần giảm footprint | Compression / SVS-VAMANA nếu được hỗ trợ | Tương thích TYPE/CPU, recall và tốc độ |
| Cần cosine-style similarity đơn giản theo element | Vector Sets | Quy tắc score, quantization và chức năng filter |
| Cần nhiều filter/metadata schema | Redis Search VECTOR | Độ chọn lọc filter, index design, ACL và cập nhật |

## 16. Model version, schema và chiến lược migration

Một lỗi nghiêm trọng trong vector search là ghi embeddings từ **hai model khác nhau** vào cùng vector field chỉ vì cả hai cùng trả 768 phần tử. Redis kiểm tra đúng số chiều và kiểu số, nhưng **không thể biết hai mô hình có cùng không gian ngữ nghĩa hay không**.

### 16.1. Các bước cập nhật model an toàn

Giả sử đang dùng:

```text
Model A: embed-course-v1
DIM: 384
METRIC: COSINE
Index: idx:course:v1
Docs: course:v1:<id>
```

Muốn chuyển sang model B với 768 chiều:

1. Tạo pipeline embedding mới với model B, version và preprocessor rõ ràng.
2. Tạo index mới `idx:course:v2` với `DIM 768`, `TYPE` và metric phù hợp.
3. Re-embed mọi tài liệu cần thiết theo cùng model B.
4. Ghi document mới vào namespace `course:v2:...`, theo dõi tỷ lệ index thành công.
5. Chạy bộ query đánh giá trên cả v1/v2, đo recall@K, MRR, p95, memory và lỗi.
6. Khi v2 đáp ứng SLO, chuyển traffic có kiểm soát (canary/dual-read theo thiết kế).
7. Chỉ xóa index/tài liệu cũ sau khi có rollback và retention plan.

**Đừng chỉ sửa `DIM` trên index cũ rồi mong dữ liệu được tự chuyển đổi.** Các embedding cũ không được Redis tự tái tính theo model mới; cần một bước migration thực sự.

### 16.2. Nếu cả hai model có cùng DIM

Vẫn cần version hóa. Hai model khác nhau có thể đưa cùng một câu vào những vị trí rất khác nhau trong vector space. Dữ liệu trộn có thể gây kết quả kém nhưng **không báo lỗi dimension mismatch**, nên rất khó phát hiện nếu chỉ kiểm tra Redis command thành công.

Nên lưu:

```json
{
  "documentId": "course-001",
  "embeddingModel": "course-embed-v2",
  "embeddingDim": 768,
  "contentHash": "sha256:...",
  "updatedAt": "..."
}
```

Trường `contentHash` là một gợi ý kiểm tra vector đã theo đúng nội dung mới; không dùng nó thay thế phân quyền, xác thực nguồn hoặc kiểm tra version.

### 16.3. Quy trình ingest và khả năng đồng bộ

```mermaid
flowchart TD
    A["Nội dung nguồn + version"] --> B["Chuẩn hóa và chia chunk"]
    B --> C["Embedding model đã ghim version"]
    C --> D{"DIM / finite / norm hợp lệ?"}
    D -- Không --> E["Quarantine, log lỗi, không ghi index"]
    D -- Có --> F["Ghi document/hash/JSON + metadata"]
    F --> G["Search index cập nhật"]
    G --> H["Canary query / metrics / kiểm thử recall"]
    H --> I["Phục vụ truy vấn"]
```

Ghi xong một Redis Hash/JSON document không có nghĩa một query vừa chạy sẽ ngay lập tức thấy đúng toàn bộ trạng thái trong mọi môi trường/indexing pipeline. Với tính nhất quán đòi hỏi chặt, hãy kiểm tra đặc tính index cập nhật của deployment và thiết kế retry/observability phù hợp. Khi xóa document nguồn, phải bảo đảm index và cache/query results không tiếp tục trả nội dung đã bị xóa quá chính sách.

## 17. Redis Cluster, persistence, TTL và giới hạn tài nguyên

### 17.1. Một vector lớn tiêu tốn bao nhiêu tài nguyên?

Giả sử một triệu documents, mỗi document chứa vector 1536 chiều FLOAT32:

\[
1{,}000{,}000\times1536\times4
=6{,}144{,}000{,}000 \text{ byte}
\]

Chỉ phần payload đã khoảng **6,14 GB thập phân**. Con số thực có thể lớn hơn đáng kể vì graph index, Hash/JSON objects, dữ liệu text, cấu trúc index, allocator, replication buffers, persistence và overhead khác.

Với HNSW, tham số graph và số cạnh ảnh hưởng memory; với compression, dung lượng có thể giảm nhưng mất precision và tăng yêu cầu benchmark. Đừng quyết định size máy Redis chỉ bằng `DIM × TYPE × N`.

### 17.2. Redis Cluster và vị trí dữ liệu

Redis Cluster phân phối dữ liệu theo **key/hash slot**, không phải chia các chiều của một vector thành nhiều primary. Một Redis document gồm vector 1536 chiều được lưu gắn với một key trên một shard dữ liệu.

Các deployment Search hỗ trợ phân tán có thể thực thi truy vấn vector trên nhiều shards rồi tổng hợp kết quả theo kiến trúc của Query Engine. Không đồng nhất điều này với **multi-key transaction nguyên tử**: khi update metadata/vectors ở các key khác nhau cần quan tâm đến slot, sự đồng bộ và quyền cập nhật.

Thiết kế key có thể dùng:

```text
course:v2:doc:000001
course:v2:doc:000002
course:v2:doc:000003
...
```

Nếu không có yêu cầu multi-key atomicity, tránh gắn cùng một hash tag toàn cục cho mọi document vì có thể dồn tải về một slot. Với hệ nhiều tenant, cần kết hợp phân vùng, ACL và filter theo tenant; việc thay đổi key prefix cũng ảnh hưởng phạm vi `FT.CREATE PREFIX`.

### 17.3. TTL, eviction và hệ quả với index

TTL áp dụng trên **Redis key nguồn chứa Hash/JSON hoặc Vector Set**, không tự có TTL cho từng thành phần embedding của Hash/JSON. Khi document bị xóa hoặc hết hạn, kết quả index phải được cập nhật theo vòng đời tài liệu của deployment.

Nếu Redis chỉ là cache/index có thể tái dựng, một key bị eviction có thể được nạp lại từ nguồn dữ liệu chính. Nếu Redis là nơi lưu dữ liệu duy nhất, eviction/failover/data loss sẽ ảnh hưởng nội dung tìm kiếm và khả năng audit. Cần đánh giá:

- `maxmemory` và chính sách eviction.
- RDB/AOF và cấu hình fsync.
- Replication và failover: write đã ACK có thể chưa được replica ghi bền vững.
- Backup và quy trình rebuild từ source.
- Thời gian index rebuild, thời gian gián đoạn và khả năng phục vụ fallback.

**Tính nguyên tử của Redis command không đồng nghĩa dữ liệu chắc chắn tồn tại qua mọi failover.**

## 18. Những lỗi thường gặp khi tìm kiếm vector

| Triệu chứng | Nguyên nhân | Cách kiểm tra |
|---|---|---|
| FT.CREATE báo thiếu lệnh/unknown command | Deployment không có Redis Search/Query Engine hoặc thiếu ACL | `COMMAND INFO FT.CREATE`, version và quyền |
| FT.SEARCH lỗi query dialect | Không dùng DIALECT hỗ trợ vector | Thêm `DIALECT 2` hoặc phiên bản tương thích |
| Không thể index/query vector 768 chiều | Index DIM 384 hoặc blob length sai | Kiểm tra `FT.INFO`, model version và length |
| Blob FLOAT32 nhưng server từ chối | Đưa CSV, endian sai, dùng 8-byte doubles | Kiểm tra byte[], TYPE, DIM và codec |
| Redis báo lỗi hoặc khoảng cách không hợp lệ | NaN/Infinity/zero norm, sai TYPE | Validate finite/norm trước gửi |
| Hệ trả tài liệu không liên quan | Sai model/version, metric không phù hợp, chunking kém | Bộ query gán nhãn, test cosine/L2/IP và embeddings |
| Điểm cosine khác dự kiến | Nhầm similarity với distance, chuẩn hóa sai | Kiểm tra công thức 1-cosine |
| IP distance âm | dot product lớn hơn 1 | Với Redis Search IP, d=1-dot nên có thể âm |
| VSIM score 0.95 khác distance 0.05 | Hai API có semantics khác nhau | Không so sánh trực tiếp VSIM vs FT.SEARCH |
| Top-K trả thiếu K | LIMIT mặc định, filter chọn lọc hoặc quá ít docs | `LIMIT 0 K` và điều kiện filter |
| HNSW bỏ sót top exact | ANN là xấp xỉ | So sánh FLAT, điều chỉnh EF_RUNTIME, đo recall |
| Memory cao hơn d×b×N | Index/metadata/overhead | `FT.INFO`, `INFO memory`, benchmark |
| Kết quả thiếu sau migration | Document chưa re-embed/index hoặc prefix không khớp | Kiểm tra pipeline, key prefix, version |
| Model A/B cùng DIM nhưng kết quả tệ | Không gian embedding khác nhau dù shape giống | Kiểm tra model ID và quy trình migration |
| Query hợp lệ nhưng tài liệu bị lộ | Thiếu tenant/ACL filter | Kiểm soát quyền ở query và bước trả kết quả |
| Latency p99 tăng mạnh | Query lớn, filter hiếm, hot shard, memory pressure | Theo dõi số ứng viên, K, filter policy và shard |

### 18.1. Lệnh chẩn đoán ở Redis Search

```bash
redis-cli COMMAND INFO FT.CREATE
redis-cli COMMAND INFO FT.SEARCH
redis-cli FT.INFO idx:lab:vectors:json
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO replication
redis-cli SLOWLOG GET 10
```

`FT.INFO` giúp đọc schema/index statistics theo khả năng phiên bản. `INFO memory` phản ánh bộ nhớ Redis, còn `SLOWLOG` tập trung vào thời gian thực thi server. Kết hợp telemetry ở API Java: model embedding time, serialization time, Redis query latency, filter time, rerank time và end-to-end p95/p99.

### 18.2. Lệnh chẩn đoán Vector Sets

```bash
redis-cli COMMAND INFO VADD
redis-cli COMMAND INFO VSIM
redis-cli VCARD lab:vecset:demo
redis-cli VDIM lab:vecset:demo
redis-cli VEMB lab:vecset:demo north
redis-cli VSIM lab:vecset:demo ELE north WITHSCORES COUNT 3
```

Chỉ chạy nhóm này khi Redis hỗ trợ Vector Sets (8.0+). Nếu dùng `VADD REDUCE`, `VDIM` có thể cho chiều giảm; query phải theo hợp đồng input REDUCE, không tự hiểu rằng mọi embedding gốc đã biến thành vector cùng số phần tử thấp hơn.

## 19. Tính an toàn, bảo mật và bảo vệ dữ liệu vector

Embedding không nhất thiết là dữ liệu vô hại. Nó có thể mã hóa thông tin về tài liệu nội bộ, người dùng, sở thích hoặc nội dung nhạy cảm; trong một số hệ thống còn có thể được dùng để suy luận thuộc tính không mong muốn.

Nguyên tắc:

1. Không cho người dùng query toàn bộ vector index của **tenant khác** chỉ vì vector tương tự.
2. Kiểm soát ACL, TLS, secrets và quyền chạy `FT.SEARCH`/`VADD`/`VSIM`.
3. Không log full embedding hoặc raw input tài liệu nhạy cảm nếu không cần; log metadata và diagnostic an toàn.
4. Có chính sách xóa/chỉnh sửa dữ liệu nguồn, vector, index và kết quả cache tương ứng.
5. Đặt giới hạn K, DIM, số request/giây và filter để tránh truy vấn tốn tài nguyên.
6. Kiểm soát dữ liệu nhúng từ nguồn không tin cậy; semantic similarity không thể kiểm tra sự thật hay ngăn prompt injection.
7. Với RAG, kiểm tra quyền và độ tin cậy của tài liệu **trước khi** đưa content vào context trả lời.

Nếu ứng dụng dùng embedding từ dịch vụ bên ngoài, phải đánh giá chính sách dữ liệu, thời hạn lưu và quyền được phép gửi nội dung sang model provider.

## 20. Tình huống áp dụng: tìm khóa học Redis bằng ngữ nghĩa

Một nền tảng học Java muốn trả các bài học về Redis dựa trên ý định tìm kiếm, kể cả khi query không trùng từ khóa. Nguồn dữ liệu là các bài:

```text
course-001: "Redis TTL và cache invalidation"
course-002: "Redis Streams consumer groups"
course-003: "Redis Cluster và replication"
course-004: "Tối ưu bộ nhớ Redis"
```

Kiến trúc đề xuất:

1. **Chunking:** chia bài học dài thành những đoạn vừa đủ ý; lưu document ID và chunk ID.
2. **Model version:** chọn một embedding model cố định, ví dụ DIM=768 theo hợp đồng thực tế của model.
3. **Validation:** kiểm tra length=768, finite, norm khác 0 nếu dùng cosine, loại nội dung không được phép index.
4. **Storage:** lưu mỗi chunk cùng `lessonId`, `language=vi`, `module`, `version` và `embedding` trong Hash/JSON.
5. **Index:** `FT.CREATE ... VECTOR HNSW ... DIM 768 DISTANCE_METRIC COSINE` nếu dữ liệu/latency yêu cầu ANN; dùng FLAT baseline để so sánh.
6. **Query:** tạo embedding từ query bằng **cùng model/pipeline**, chạy KNN với filter `language=vi` và quyền/nhóm học phù hợp.
7. **Postprocess:** nhóm các chunk theo bài, loại trùng, rerank dựa trên relevance, freshness và metadata.
8. **Response:** trả tiêu đề bài, phần trích dẫn ngắn và đường dẫn nội bộ; không nhầm distance thấp với đảm bảo câu trả lời đúng.
9. **Monitor:** recall@K, CTR hoặc đánh giá bằng nhãn, latency, error rate, stale chunks và chi phí embedding.
10. **Migration:** khi đổi model, dùng index version mới và re-embed, không trộn không gian vector cũ/mới.

### 20.1. Vì sao không thể chỉ chọn DIM=1536 để tăng chất lượng?

Một embedding model 1536 chiều không nhất thiết tìm bài Redis tốt hơn model 384 hoặc 768 chiều trên dataset tiếng Việt. Kết quả phụ thuộc nhiều vào huấn luyện đa ngôn ngữ, chunking, query distribution, khả năng nắm thuật ngữ kỹ thuật và metric. Tăng DIM đơn thuần còn tăng memory và thời gian xử lý.

### 20.2. Vì sao cần cả metadata filter?

Nếu query là `"Redis TTL"` nhưng index có tài liệu tiếng Anh, tiếng Việt, tài liệu của tenant khác và bản nháp chưa publish, vector nearest neighbors có thể lấy ra tài liệu **không được hiển thị**. Filter theo `language`/`visibility` và kiểm tra ACL giúp kết quả đúng phạm vi, không chỉ đúng ngữ nghĩa.

## 21. Bài tập thực hành

### Bài 1 — Xác định số chiều

Cho các vector:

```text
A = [0.1, 0.2, 0.3]
B = [0.2, 0.3]
C = [0.1, 0.2, 0.3, 0.4]
```

**Yêu cầu:** index khai báo DIM=3 nhận vector nào? Nếu B và C do model khác trả về, nên padding/truncate hay xử lý ra sao?

**Đáp án:** A hợp lệ về số chiều; B thiếu, C thừa. Không padding/truncate tùy tiện; sửa pipeline hoặc tạo index đúng model. Còn phải kiểm tra TYPE, finite và model version.

### Bài 2 — Tính L2, cosine, IP bằng tay

```text
q = [1, 0]
A = [10, 0]
B = [0.8, 0.6]
C = [-1, 0]
```

**Đáp án:** L2 lần lượt 9, khoảng 0.63246, 2; cosine distance lần lượt 0, 0.2, 2; IP distance lần lượt -9, 0.2, 2. Thứ tự L2 là B,C,A; theo cosine/IP là A,B,C. Giải thích vì sao L2 khác cosine khi độ lớn vector khác nhau.

### Bài 3 — Đếm byte khi dùng FLOAT32

Một index dùng `TYPE FLOAT32 DIM 384`. Hãy tính số byte của một embedding, rồi so sánh `FLOAT64` và `FLOAT16`.

**Đáp án:** FLOAT32 = 1.536 byte; FLOAT64 = 3.072 byte; FLOAT16 = 768 byte. Đây mới là raw payload, chưa cộng overhead của Redis Index/Hash/JSON.

### Bài 4 — Tạo Vector Set ba chiều

Trên Redis 8.0+:

```bash
redis-cli DEL lab:vecset:exercise
redis-cli VADD lab:vecset:exercise VALUES 3 1 0 0 a
redis-cli VADD lab:vecset:exercise VALUES 3 0.8 0.6 0 b
redis-cli VADD lab:vecset:exercise VALUES 3 -1 0 0 c
redis-cli VDIM lab:vecset:exercise
redis-cli VCARD lab:vecset:exercise
redis-cli VSIM lab:vecset:exercise VALUES 3 1 0 0 WITHSCORES COUNT 3
```

**Dự kiến:** DIM=3, card=3. a gần query về hướng hơn b, c ngược hướng; **đọc điểm similarity** của VSIM, không gán chúng bằng cosine distance của Redis Search. Lặp lại với `TRUTH` để xem baseline chính xác cho dữ liệu bé.

### Bài 5 — Tạo Redis Search index

Với Redis deployment hỗ trợ Query Engine và JSON:

```bash
redis-cli FT.CREATE idx:lab:exercise ON JSON PREFIX 1 lab:vec:exdoc: SCHEMA '$.title' AS title TEXT '$.embedding' AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
redis-cli JSON.SET lab:vec:exdoc:1 '$' '{"title":"A","embedding":[1,0,0]}'
redis-cli JSON.SET lab:vec:exdoc:2 '$' '{"title":"B","embedding":[0,1,0]}'
redis-cli FT.INFO idx:lab:exercise
```

**Yêu cầu:** xác định `DIM`, `TYPE`, `DISTANCE_METRIC` và lý do `FLAT 6` không nghĩa là 6 chiều. Sau đó xây query KNN bằng một client có thể truyền raw FLOAT32 12-byte blob.

### Bài 6 — Java codec

Dùng lớp `VectorMathAndCodec`:

```java
float[] v = {1f, 0f, -1f};
byte[] bytes = VectorMathAndCodec.toFloat32Le(v, 3);
System.out.println(bytes.length); // 12
```

**Yêu cầu:** kiểm tra dãy byte little-endian với hex representation, thử DIM=4 để xác nhận validation thất bại, thử NaN và zero vector khi yêu cầu cosine.

**Đáp án:** byte của [1,0,-1] tương ứng `00 00 80 3F 00 00 00 00 00 00 80 BF`. DIM=4 hoặc NaN phải bị từ chối; zero vector bị từ chối khi `requireNonZeroNorm=true`.

### Bài 7 — Hybrid search và kết quả thiếu

Giả sử KNN toàn cục top-5 có bốn tài liệu `category=music` và một tài liệu `category=database`, nhưng API yêu cầu năm tài liệu database. Hãy giải thích vì sao lọc sau KNN có thể trả chỉ một kết quả. Viết cấu trúc query hybrid với `(@category:{database})=>[KNN 5 ...]`.

### Bài 8 — Đánh giá ANN recall

Exact top-5 là `{A,B,C,D,E}`, ANN trả `{A,B,D,F,G}`. Hãy tính recall@5; sau đó tăng effort ANN và đo lại latency p95. Không tuyên bố thuật toán nhanh hơn/tốt hơn dựa trên một query.

**Đáp án:** recall@5 = 3/5 = 0,6. Cần đo trung bình trên nhiều query có phân bố đại diện.

### Bài 9 — Migration model

V1 của một khóa học dùng 384 chiều, V2 dùng 768 chiều. Thiết kế:

- Hai index/namespace độc lập.
- Re-embed và backfill theo version.
- So sánh MRR/recall@K và latency.
- Cutover có rollback, không mất metadata/ACL.
- Xử lý document mới được cập nhật trong lúc backfill.

### Bài 10 — Ngưỡng distance và normalization

Cho `cosineSimilarity=0.85`. Hãy tính cosine distance và giải thích vì sao không thể coi `0.85` là xác suất document trả lời đúng.

**Đáp án:** cosine distance = 1 − 0,85 = 0,15. Đây là số đo hình học, phải hiệu chỉnh threshold theo mô hình và dữ liệu thực.

## 22. Câu hỏi tự kiểm tra

1. Vector embedding là gì và vì sao Redis không tự sinh ý nghĩa ngữ nghĩa cho vector?
2. Redis Search VECTOR field khác Redis Vector Sets ở phần lưu trữ và lệnh truy vấn thế nào?
3. `DIM` trong FT.CREATE có cùng ý nghĩa với số byte của binary vector không?
4. Vì sao vector FLOAT32 768 chiều cần 3.072 byte?
5. Hai model cùng trả 768 chiều có thể trộn embeddings an toàn không?
6. Khác nhau giữa FLOAT16 và BFLOAT16 về độ chính xác và miền số là gì?
7. Vì sao quantization INT8 có thể làm thay đổi nearest neighbors?
8. L2 có xét độ lớn vector không? Cosine thì sao?
9. Công thức cosine distance mà Redis Search dùng là gì?
10. Redis Search IP trả dot product hay distance bằng 1 − dot?
11. Vì sao IP distance có thể nhỏ hơn 0?
12. Khi cả hai vector được L2-normalized, COSINE/IP/L2 có quan hệ xếp hạng nào?
13. Vì sao zero vector không hợp lệ cho cosine?
14. Khi tạo VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE, số 6 là gì?
15. Tại sao KNN cần `SORTBY distance ASC` và `LIMIT 0 K`?
16. Tại sao một Query Engine index trên JSON array không nghĩa là query blob cũng được truyền dạng JSON array?
17. `VADD VALUES` khác `VADD FP32` ở cách truyền input nào?
18. Vì sao `VDIM` trên Vector Set không thể dùng để kiểm tra DIM của FT.CREATE index?
19. `VSIM WITHSCORES` lớn hơn hay nhỏ hơn là tốt hơn?
20. FLAT và HNSW khác nhau thế nào về exactness, memory và latency?
21. Recall@K được tính thế nào so với top-K chính xác?
22. Vì sao filter sau KNN top-K toàn cục có thể trả thiếu kết quả đủ điều kiện?
23. Một Redis Cluster primary có tự chia các chiều của một vector sang node khác không?
24. Vì sao đổi embedding model phải quản lý index/version/migration dù DIM không đổi?
25. Redis Search distance thấp có chứng minh một tài liệu là đúng/sẵn sàng công bố không?

## 23. Tổng kết

| Câu hỏi | Nguyên tắc thiết kế |
|---|---|
| **Vector lưu ở đâu?** | Redis Search vector field trên Hash/JSON hoặc Vector Sets chuyên biệt |
| **DIM là gì?** | Số phần tử của vector; query và index phải khớp |
| **TYPE để làm gì?** | Quy định số bit/precision và binary payload |
| **L2** | Euclidean distance, tính cả độ lệch tọa độ và độ lớn |
| **COSINE** | Distance = `1 − cosineSimilarity`, so sánh hướng |
| **IP** | Redis Search distance = `1 − dotProduct` |
| **KNN** | Lấy K hàng xóm gần nhất theo metric; thấp distance đứng trước |
| **FLAT** | Exact baseline, phù hợp tập nhỏ hoặc yêu cầu tìm đúng nhất |
| **HNSW** | Approximate nearest neighbor, cần đo recall–latency |
| **Vector Sets** | VSIM trả similarity score, khác Search distance |
| **Normalization** | Có thể làm thứ tự metric gần nhau, nhưng không làm score chung thang |
| **Java** | Validate DIM/finite/norm, gửi đúng bytes và ByteOrder |
| **Migration** | Model version là một phần schema, cần re-embed |
| **Bảo mật** | Vector similarity không thay filter quyền/tenant |
| **Vận hành** | Đo recall, latency, memory, index stats và dữ liệu stale |

**Thông điệp quan trọng nhất:** số chiều và kiểu phần tử quyết định **cách biểu diễn vector**, trong khi metric quyết định **đối tượng nào được coi là gần**. Ba metric `L2`, `COSINE` và `IP` có thể đưa ra thứ tự khác nhau trên cùng dữ liệu. Một hệ tìm kiếm vector đúng không chỉ chạy `FT.SEARCH` hay `VSIM` thành công: còn phải đảm bảo embedding model nhất quán, đúng DIM/TYPE/encoding, kiểm thử recall trên dữ liệu thật, xử lý quyền truy cập và quản lý migration khi model thay đổi.

### Tài liệu Redis chính thức

- [Vector search concepts](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/) — DIM, TYPE, metrics và cách index/truy vấn.
- [Vector field options](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/) — FLAT/HNSW/SVS-VAMANA và tham số.
- [FT.CREATE](https://redis.io/docs/latest/commands/ft.create/) — schema, VECTOR, PREFIX.
- [FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/) — KNN, PARAMS, SORTBY, DIALECT.
- [Vector query syntax](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/) — KNN, VECTOR_RANGE, hybrid filters.
- [Redis Java/Jedis vector search](https://redis.io/docs/latest/develop/clients/jedis/vecsearch/) — binary Hash vectors, JSON arrays và Java query.
- [Vector Sets overview](https://redis.io/docs/latest/develop/data-types/vector-sets/) — Vector Sets và thuật toán tương tự.
- [VADD](https://redis.io/docs/latest/commands/vadd/), [VSIM](https://redis.io/docs/latest/commands/vsim/), [VDIM](https://redis.io/docs/latest/commands/vdim/), [VEMB](https://redis.io/docs/latest/commands/vemb/) — Vector Set commands từ Redis 8.
