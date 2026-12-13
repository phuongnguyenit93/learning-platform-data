# Đánh giá chi phí đồng bộ hai biểu diễn và tránh lưu trùng không cần thiết

Một nhóm phát triển có hệ thống lưu entity dưới dạng **Array of Structures (AoS)**: mỗi entity chứa vị trí, vận tốc, trạng thái và metadata. Nhóm muốn bổ sung **Structure of Arrays (SoA)** để vòng lặp vật lý đọc các cột liên tiếp và có cơ hội tận dụng cache/SIMD. Sau khi xây SoA, benchmark kernel nhanh hơn. Nhưng ứng dụng hoàn chỉnh lại chậm đi: mỗi thay đổi entity phải cập nhật **cả hai bản**, hệ phải giữ hai vùng dữ liệu trong RAM và một số lỗi chỉ xảy ra khi xóa entity, đổi thứ tự hàng hoặc xử lý cập nhật bất đồng bộ.

Vấn đề này không thể giải bằng câu “SoA nhanh hơn AoS”. Cần trả lời: **Có thật sự cần giữ hai biểu diễn sống đồng thời không? Nếu có, một bản là dữ liệu gốc hay cả hai đều được phép ghi? Cập nhật, bộ nhớ, đồng bộ, khôi phục, kiểm thử và độ trễ đổi lại bao nhiêu để lấy hiệu năng đọc?**

Bài thuộc chương **Chuyển đổi thiết kế** trong module **DATA_ORIENTED_PROGRAMMING**. Tư duy lập trình lấy dữ liệu làm trung tâm không bắt buộc mọi hệ thống phải dùng SoA hay ECS; nó yêu cầu **hợp đồng rõ ràng, tách xử lý khỏi biểu diễn và giới hạn mutation**. Chúng ta sẽ xét cách chuyển đổi an toàn giữa mô hình domain, layout bộ nhớ, cache đọc, materialized view và định dạng lưu trữ, đồng thời cân bằng locality, batching và SIMD với **chi phí duy trì nhiều bản sao**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu nguồn có thẩm quyền (source of truth)** với **projection, cache, index, snapshot, materialized view** và những bản sao thật sự độc lập.
2. Chỉ ra **bất biến đồng bộ** giữa hai biểu diễn, gồm ID, phiên bản, số lượng bản ghi, đơn vị số học và quan hệ theo khóa.
3. Ước lượng **memory amplification, write amplification, chi phí chuyển đổi, invalidation, consistency và peak memory**.
4. Lựa chọn giữa **convert-on-demand**, **read-through/lazy cache**, **eager dual update**, **batch/delta sync**, **immutable snapshot** và **một biểu diễn duy nhất**.
5. Thiết kế quyền sở hữu để tránh **hai nguồn sự thật cùng được ghi**, update bị mất, stale view và lỗi khi xóa bằng swap-remove.
6. Viết ví dụ TypeScript chuyển từ state theo ID sang SoA snapshot có phiên bản, kiểm tra output sau thêm/sửa/xóa.
7. Hiểu giới hạn của **version counter, copy-on-write, invalidation và atomic snapshot publication**.
8. Phân biệt đồng bộ **hai biểu diễn dữ liệu** với đồng bộ **thread/transaction**; giải thích khi nào cần cả hai.
9. Thiết kế chuyển đổi dần trong sản phẩm bằng **shadow reads, reconciliation, backfill, cutover, rollback** và quan sát độ lệch.
10. Đưa ra quyết định dựa trên **read/write ratio, số lần tái sử dụng, tần suất structural change, locality và số liệu end-to-end**.

## 2. “Hai biểu diễn” nghĩa là gì?

**Biểu diễn** là cách tổ chức cùng một thông tin nghiệp vụ ở một ranh giới nhất định. Chẳng hạn, vị trí và vận tốc của các entity có thể tồn tại dưới dạng:

~~~text
AoS (mỗi hàng là một object):
[
  { id: 7, x: 1.5, vx: 0.2, active: true  },
  { id: 9, x: 3.0, vx: 0.0, active: false }
]

SoA (các cột song song):
id[]     = [7, 9]
x[]      = [1.5, 3.0]
vx[]     = [0.2, 0.0]
active[] = [1, 0]
~~~

Hai cách trên có thể mô tả **cùng trạng thái theo ID**. Nhưng việc có cả `x` trong object và `x[]` trong mảng tạo ra một nghĩa vụ: **bản nào đúng sau một mutation?**

### Các trường hợp thường gặp

| Hai dạng dữ liệu | Quan hệ thường có | Rủi ro khi giữ đồng thời |
| --- | --- | --- |
| Domain objects ↔ SoA runtime | Cùng state, khác layout. | Hai nơi cùng sửa vị trí; mapping ID→row sai. |
| Hàng DB ↔ cache theo key | Cache là bản dẫn xuất của nguồn. | Invalidation trễ; đọc dữ liệu cũ. |
| Entity components ↔ active entity list | Danh sách là index/view theo điều kiện. | Thêm/xóa membership không đồng bộ. |
| Document store ↔ search index | Search index là projection phục vụ truy vấn. | Index chưa phản ánh bản ghi mới/xóa. |
| OLTP row store ↔ analytical column store | Nguồn giao dịch và read model. | Độ trễ replicate, lag/ordering và backfill. |
| In-memory model ↔ định dạng lưu lâu dài | Adapter encode/decode giữa schema và runtime. | Gắn file format vào row index, con trỏ hoặc layout tạm. |
| Current snapshot ↔ prior snapshot | Hai phiên bản tại hai thời điểm. | Kế toán vòng đời và peak memory; đọc lẫn phiên bản. |

**Không phải mọi việc chứa hai cấu trúc đều là “lưu trùng không cần thiết”.** Một index nhỏ, snapshot an toàn cho reader hay materialized view có thể đem lại lợi ích đáng kể. Điều cần đánh giá là **chi phí duy trì bản dẫn xuất có nhỏ hơn lợi ích sử dụng nó trong toàn workload hay không**.

## 3. Bắt đầu từ ý nghĩa, không bắt đầu từ bố trí bộ nhớ

Một biểu diễn có thể lưu row theo thứ tự A, B, C; biểu diễn kia sắp C, A, B để tối ưu locality. Chúng vẫn tương đương nếu mọi ID giữ nguyên giá trị và các thuộc tính bắt buộc:

\[
\forall id\in D,\quad
\operatorname{lookup}_{A}(id)
\equiv
\operatorname{lookup}_{B}(id).
\]

Ký hiệu `≡` nghĩa là **tương đương theo hợp đồng**, không bắt buộc cùng thứ tự byte, địa chỉ, thứ tự hàng hoặc cùng class/object identity.

### Năm loại danh tính dễ nhầm

- **Persistent ID:** định danh nghiệp vụ hoặc entity ổn định qua những thay đổi layout.
- **Row index:** vị trí hiện thời trong một mảng/chunk; có thể đổi sau sort hoặc swap-remove.
- **Handle/generation:** định danh runtime có thể gồm slot và generation để phát hiện tham chiếu cũ.
- **Object reference:** con trỏ/tham chiếu đến một object cụ thể; có vòng đời khác ID.
- **Version/snapshot ID:** trạng thái tại một thời điểm logic; không tự định danh một entity.

Không được đồng bộ hai biểu diễn bằng quy tắc “hàng thứ i luôn là cùng entity” nếu một bên có quyền xóa, gộp chunk hoặc reorder. **Liên kết phải dựa trên khóa ổn định hoặc mapping có quy tắc cập nhật rõ ràng**.

## 4. Bốn quyết định kiến trúc trước khi sao chép dữ liệu

Trước khi giữ hai representation, hãy quyết định:

1. **Authority:** bản nào có quyền quyết định state đúng khi có xung đột?
2. **Mutation path:** cập nhật đi qua API/command nào? Có một owner hay nhiều writer?
3. **Consistency contract:** reader được phép thấy bản cũ bao lâu? Có phải đọc cùng snapshot không?
4. **Lifecycle:** bản dẫn xuất được tạo, làm mới, phát hành, thu hồi lúc nào?

~~~mermaid
flowchart TD
    A["Nguồn có thẩm quyền"] -->|State mutation qua một cửa| B["Version / change events"]
    B --> C{"Có thật cần view thứ hai?"}
    C -->|Không| D["Đọc trực tiếp / adapter on-demand"]
    C -->|Có| E["Derived view, index hoặc snapshot"]
    E --> F["Invalidation / rebuild / delta apply"]
    F --> G["Reader quan sát version phù hợp"]
    G --> H["Đo lợi ích và chi phí duy trì"]
~~~

Một nguyên tắc mạnh: **chỉ có một nơi mang quyền thay đổi ngữ nghĩa cho mỗi phần dữ liệu** trong một ranh giới giao dịch. Những biểu diễn khác có thể được tạo lại từ nguồn hoặc từ log có thẩm quyền.

Điều này không cấm replication, CQRS hay multi-primary systems; các hệ đó cần **giao thức xử lý xung đột và consistency rõ ràng**, phức tạp hơn đáng kể so với một cache dẫn xuất.

## 5. Source of truth và derived view

Ta gọi:

- **Canonical state (nguồn chuẩn):** trạng thái được xác nhận sau những mutation thành công.
- **Derived representation (bản dẫn xuất):** có thể tính lại theo quy tắc từ canonical state.
- **Cache/index:** bản dẫn xuất nhằm tối ưu thời gian đọc, lọc hoặc truy vấn.
- **Snapshot:** một bản trạng thái cố định theo version, dùng bởi những reader cần nhất quán.
- **Durable schema:** hợp đồng mã hóa lâu dài, **không phải** vị trí vật lý của dữ liệu trong RAM.

Ví dụ:

~~~text
Domain command -> Canonical Map<entityId, Entity>
                              |
                  +-----------+------------+
                  |                        |
                  v                        v
         SoA movement snapshot      Search/read index
                  |                        |
           Simulation kernel         Query/lookup
                  |
               Result
~~~

**Hai đường mũi tên xuống không nhất thiết cần cập nhật ngay sau từng mutation.** Nếu game loop đọc một snapshot sau khi áp xong batch command, có thể xây lại snapshot **một lần cho cả batch/frame**. Nếu search index được phép trễ vài giây, có thể áp sự kiện bất đồng bộ và đo lag.

### Khi bản dẫn xuất không đủ để tái tạo nguồn

Giả sử SoA chỉ chứa `x`, `vx` để chạy chuyển động, không chứa `health`, `name` và `inventory`. Nó là một **projection mất thông tin**. Nếu canonical state hỏng, **không được mặc định** khôi phục toàn bộ hệ từ SoA.

Ngược lại, nếu muốn SoA trở thành canonical state, phải thiết kế đường truy cập/cập nhật mọi trường nghiệp vụ, schema validation, ID, persistence và adapter. **Chọn một nguồn chuẩn là quyết định về quyền dữ liệu, không phải sở thích cú pháp.**

## 6. Ba chiều chi phí: đọc, ghi và trạng thái sống

Một quyết định giữ hai biểu diễn phải đo ít nhất ba trục:

| Trục | Thành phần | Hậu quả |
| --- | --- | --- |
| **Đọc (read path)** | Cache miss, conversion, indirection, scatter/gather. | Latency, throughput, cache locality. |
| **Ghi (write path)** | Cập nhật nhiều bản, index, delta log, invalidate, rebuild. | Write amplification, latency commit, complexity. |
| **Bộ nhớ/lifecycle** | Source, derived buffers, ID index, log queue, bản cũ còn reader. | Peak RAM, GC, fragmentation, backpressure. |

Ngoài ra có:

- **Đúng dữ liệu:** stale reads, missing updates, double apply, ID mismatch.
- **Vận hành:** backfill, recovery, migration và thay schema.
- **Bảo mật:** dữ liệu được phép nhân bản/đưa sang vùng khác hay không.
- **Độ phức tạp:** số API, invariant, trường hợp lỗi và khả năng rollback.

Một phép đo chỉ cho biết `for` trên `Float64Array` nhanh hơn vòng trên object **không tính bốn nhóm chi phí phía sau**.

## 7. Mô hình bộ nhớ khi giữ hai bản

Giả sử có `N` entity và:

- `W_A`: payload/chi phí bình quân của bản nguồn (phải ước lượng hoặc profile theo runtime).
- `W_B`: byte payload của các cột bản dẫn xuất.
- `M_{\text{index}}`: bảng ánh xạ ID, metadata và capacity.
- `M_{\text{queue}}`: sự kiện/đầu vào chưa áp vào view.
- `M_{\text{old}}`: những snapshot cũ còn reader giữ.
- `M_{\text{temp}}`: vùng nhớ tạm cho việc chuyển đổi/rebuild.

Mô hình:

\[
M_{\text{peak}}
\approx N W_A+N W_B+
M_{\text{index}}+M_{\text{queue}}+
M_{\text{old}}+M_{\text{temp}}+
M_{\text{runtime}}.
\]

Đây là **mô hình ngân sách**, không phải công thức chính xác RSS. Object headers, garbage collector, memory allocator, reserved capacity, backing buffers, trang ảo và cache của runtime đều tạo khác biệt.

### Ví dụ số học minh họa

Giả sử:

- `N=2.000.000`.
- Một bản nguồn runtime được profile/ước tính `128 byte/entity`, tương đương khoảng **256 MB**.
- Bản SoA gồm ID `uint32` (4 byte), bốn tọa độ/vận tốc `float32` (16 byte) và active `uint8` (1 byte), tổng payload **21 byte/entity ≈ 42 MB**.

Hai bản **cùng tồn tại** có payload/ước lượng cơ sở khoảng:

\[
256+42=298\ \text{MB}.
\]

Nếu rebuild theo cách **tạo snapshot mới rồi mới thay snapshot cũ**, lúc giao thời có thể giữ **hai bản SoA**:

\[
256+42+42=340\ \text{MB}
\]

**trước** overhead của index, queue, GC, allocator hoặc các snapshot cũ hơn. Với nhiều reader giữ snapshot lâu, đỉnh bộ nhớ có thể cao hơn nữa.

**Không được cộng `heapUsed + external + arrayBuffers` một cách máy móc** trên Node.js; một số metric đã bao hàm phần khác. Dùng heap timeline, RSS high-water và phân loại buffer phù hợp.

## 8. Read amplification và write amplification

Để tránh một tỷ lệ mơ hồ, ta phải định nghĩa scope:

**Read amplification** có thể đo bằng:

\[
A_r=\frac{\text{byte thực đọc theo một tầng đo}}
{\text{byte cần theo hợp đồng ở cùng phạm vi}}.
\]

**Write amplification** có thể đo bằng:

\[
A_w=\frac{\text{byte hoặc thao tác cập nhật thực phát sinh}}
{\text{byte hoặc thao tác cập nhật nghiệp vụ}}.
\]

Ví dụ một thay đổi vị trí 8 byte từ input nghiệp vụ khiến hệ:

- Ghi field vị trí ở AoS.
- Ghi lại field tương ứng ở SoA.
- Cập nhật index/version/dirty bitmap.
- Ghi một change event hoặc WAL record.

Đó là **nhiều hoạt động phát sinh từ một mutation**, nhưng byte trong các tầng memory, WAL, network và disk không được cộng rồi gọi là “write amplification của SSD” nếu không thống nhất đơn vị/tầng.

### Write amplification không chỉ là số byte

Hai cách đồng bộ đều ghi 8 byte nhưng có overhead khác:

- Tìm ID trong `Map` bằng hash.
- Tính ID → row index.
- Acquire lock/atomic hoặc kiểm tra version.
- Đẩy event vào queue, có thể backpressure.
- Làm bẩn cache line, tăng coherence traffic.

Vì vậy cần đo **latency per mutation, ops/s, CPU, allocations, bytes copied và queue lag** bên cạnh payload.

## 9. Mô hình hòa vốn: khi bản SoA bắt đầu đáng tiền?

Đặt trong một cửa sổ xử lý:

- `K`: số lần đọc/quét state.
- `U`: số mutation cần phản ánh vào bản B.
- `T_A`: thời gian mỗi lượt đọc trên biểu diễn nguồn A.
- `T_B`: thời gian đọc trên bản B.
- `T_{\text{build}}`: thời gian tạo/refresh B nếu cần.
- `T_{\text{update}}`: thời gian cập nhật B cho một mutation.
- `T_{\text{other}}`: invalidation, kiểm tra, đồng bộ, chi phí điều phối khác.

Nếu giữ A và mỗi lần dùng trực tiếp:

\[
T_{\text{single}}=K T_A.
\]

Nếu dựng B và duy trì nó trong cùng cửa sổ:

\[
T_{\text{dual}}
=T_{\text{build}}+K T_B+
U T_{\text{update}}+T_{\text{other}}.
\]

Giữ B có lợi về thời gian trong mô hình đơn giản khi:

\[
\boxed{K(T_A-T_B)>
T_{\text{build}}+U T_{\text{update}}+T_{\text{other}}}.
\]

### Đọc mô hình đúng cách

- Nếu `T_A≤T_B`, B không có lợi về read kernel, trừ khi nó giải quyết nhu cầu khác.
- `K` lớn và `U` nhỏ có thể làm view đáng tiền.
- `U` cao hoặc rebuild thường xuyên có thể nuốt hết lợi ích quét.
- Nếu B giữ được qua nhiều cửa sổ, chi phí build có thể được khấu hao.
- Nếu B chỉ là projection tạo đúng một lần rồi bỏ, có thể không đủ số read để hòa vốn.

**Các thời gian có thể chồng lấp trong pipeline thực** và có cache/GC/concurrency khác nhau. Đây là mô hình để đặt giả thuyết; **đo end-to-end mới xác nhận được**.

## 10. Ví dụ hòa vốn với số giả định

Giả sử:

| Biến | Giá trị minh họa |
| --- | ---: |
| Một lượt quét trên AoS `T_A` | 8 ms |
| Một lượt quét trên SoA `T_B` | 3 ms |
| Dựng SoA từ nguồn `T_build` | 18 ms |
| Tổng cập nhật/điều phối B trong cửa sổ | 7 ms |

Chi phí thêm là `18+7=25 ms`; mỗi lượt quét tiết kiệm `8−3=5 ms`. Hòa vốn về thời gian khi:

\[
5K>25\quad\Rightarrow\quad K>5.
\]

Với **5 lượt**, hai phương án ngang nhau trong mô hình; với **6 lượt**, chi phí duy trì B bắt đầu được bù. Chưa tính memory peak và năng lực đáp ứng p95/p99.

Nếu số mutation tăng khiến tổng update từ 7 lên 37 ms, ngưỡng thành:

\[
5K>18+37=55\quad\Rightarrow\quad K>11.
\]

Đây là lý do một bản SoA có thể có lợi cho **read-heavy analytics** nhưng không có lợi khi world bị sửa cấu trúc liên tục.

**Không lấy số giả định làm benchmark đo thực tế**, và không chỉ nhìn trung bình nếu ứng dụng có deadline mỗi frame hoặc SLA giao dịch.

## 11. Đếm số lần sử dụng thực, không dùng số lượt vòng lặp giả

`K` phải phản ánh **tái sử dụng bản B trong khoảng thời gian nó còn hợp lệ**. Nếu mỗi mutation buộc rebuild, không thể cộng toàn bộ 60 lần đọc trong một phút vào một lần build nếu view đã bị invalidated sau lần thứ ba.

Một mô hình theo **epoch**:

~~~text
Epoch 1:
  build view v1
  read, read, read
  mutation -> v1 stale

Epoch 2:
  build view v2
  read
  mutation -> v2 stale

Epoch 3:
  build view v3
  read, read, read, read
~~~

Tổng chi phí build = **3 lần**, chứ không phải 1. Nên đo:

- `viewBuildCount` và `viewBuildMs`.
- `readsPerVersion` hoặc `readsPerBuild`.
- `invalidationsPerSecond`.
- `mutationsPerSecond` và phân bố loại mutation.
- `viewHitRate`, `staleReadCount` theo contract.

**Một cache hit rate cao không đủ** nếu các hit có kích thước rất nhỏ còn rebuild chiếm phần lớn CPU hoặc đỉnh memory.

## 12. Sáu chiến lược giữ hoặc không giữ biểu diễn thứ hai

| Chiến lược | Khi thích hợp | Giá phải trả / rủi ro |
| --- | --- | --- |
| **Một canonical representation duy nhất** | Một dạng phục vụ tốt đa số thao tác, hoặc có thể truy cập bằng adapter nhẹ. | Một số read kernel kém locality hơn; adapter phức tạp nếu API cũ phụ thuộc object. |
| **Convert on demand rồi bỏ** | Read hiếm, conversion rẻ, không có nhiều reader. | Mỗi read phải trả conversion cost; allocation đột biến. |
| **Lazy derived cache + version** | Ít mutation, nhiều read giữa các mutation. | Invalidate/rebuild, snapshot cũ, stale-read policy. |
| **Eager dual update** | Cần đọc cả hai dạng với độ trễ thấp; update đơn giản, khả năng commit atomic rõ. | Mọi write chịu chi phí kép, lỗi partial update và index drift. |
| **Delta/change-log sync theo batch** | Nhiều update nhỏ, rebuild toàn bộ đắt; có change feed đáng tin. | Log sequencing, idempotency, lag, replay, retention, backpressure. |
| **Materialized view/replica độc lập** | Query/report/read model khác biệt lớn, có ngân sách vận hành và consistency. | Storage/infra gấp đôi, CDC/outbox, backfill, reconciliation, schema migration. |

**Chiến lược không là một tập lựa chọn loại trừ tuyệt đối.** Có thể dùng một canonical source, một cache lazy cho game loop và một search index bất đồng bộ cho truy vấn. Nhưng mỗi bản thêm phải có **giá trị sử dụng, chủ sở hữu, hợp đồng consistency và kế hoạch thu hồi**.

## 13. Phương án tiết kiệm nhất: không lưu trùng nếu không cần

Trước khi xây SoA, hỏi có thể sửa API hoặc thuật toán để tránh copy không:

1. **Projection on read:** lấy vài field từ canonical state, tính ngay mà không lưu toàn bộ bản thứ hai.
2. **Index nhỏ thay vì bản sao đầy đủ:** giữ `id→row`, bitmap hoặc active-ID list thay vì copy mọi field.
3. **Shared backing storage + views:** hai API nhìn vào một buffer dưới những cách truy cập khác nhau, khi layout và ownership cho phép.
4. **Direct columnar canonical:** nếu hầu hết workload thao tác theo cột, chuyển SoA thành canonical và cung cấp record facade khi cần.
5. **Immutable event + derived result:** nếu mục tiêu chỉ tính kết quả tạm, build scratch buffer rồi bỏ; đừng giữ state sinh ra vĩnh viễn.
6. **Streaming/batch fusion:** xử lý một batch, xuất output, không materialize toàn bộ cây object chuyển đổi.

### Không nhầm “không copy” với “zero cost”

Một `subarray` của TypedArray có thể **chia sẻ backing buffer**, nên không copy payload; nhưng nó cũng có thể **giữ sống cả buffer lớn** khi view nhỏ còn tồn tại. Một object facade có thể không copy dữ liệu nhưng tạo thêm overhead lookup, branch và GC.

Giảm duplication **không tự động nhanh**. Adapter qua proxy hoặc getter có thể khiến hot loop kém tối ưu hơn một snapshot cột độc lập. Phải cân nhắc cả **read performance, memory retention và consistency**.

## 14. Lazy snapshot: xây khi cần, vô hiệu hóa theo version

Với canonical state thuộc một owner:

~~~text
Canonical v0 ──first read──> build Snapshot v0
       |                         |
       └──more reads─────────────> reuse v0

Canonical update -> v1
       |                         |
       └──next read──────────────> build Snapshot v1
                                  old v0 vẫn hợp lệ với reader cũ
~~~

Một cache có thể lưu `snapshot.version` và `canonical.version`:

~~~text
getSnapshot():
    if cache is absent OR cache.version != source.version:
        cache = buildFrom(source)
    return cache
~~~

**Bất biến cốt lõi:** snapshot cho reader phải mô tả **một phiên bản hoàn chỉnh**, không phải một nửa cột ở v0 và nửa cột ở v1.

### Cái giá của lazy rebuild

- Lần read đầu sau mutation bị **latency spike**.
- Có thể rebuild nhiều lần nếu mỗi read xen giữa một update.
- Trong lúc dựng snapshot mới, **old + new** có thể cùng tồn tại.
- Với read concurrent, nhiều thread có thể **cùng phát hiện stale rồi cùng rebuild** nếu không có single-flight hoặc lock hợp lý.
- Nếu source bị mutate **ngay trong lúc duyệt để build**, snapshot có thể không đại diện phiên bản nào.

Giải pháp có thể là **read lock/transaction snapshot**, copy-on-write canonical pages, event-loop owner, hoặc optimistic check–retry với giới hạn và fallback. Không chỉ đọc version trước/sau rồi mặc định mọi race đều được giải quyết.

## 15. Eager dual update: đơn giản về đọc, khó về ghi

Trong mô hình eager, command cập nhật cả A và B:

~~~text
              Command: setPosition(id=7, x=4)
                          |
                          v
                    Validate
                          |
                          v
                    Atomic boundary
                    /           \
                 AoS A         SoA B
                    \           /
                    Commit version v+1
~~~

Ưu điểm: read không phải chờ rebuild và có thể gần như luôn thấy bản mới nếu đồng bộ đúng.

Nhược điểm:

- Mỗi mutation cập nhật hai nơi cùng metadata.
- Khi fail giữa update A và B, có **partial write**.
- Khi entity thay đổi ID/membership, phải cập nhật map chỉ mục, số hàng và generation.
- Một reader có thể nhìn thấy **A mới/B cũ** nếu không được bảo vệ bằng cùng consistency boundary.
- Version tăng nhưng B chưa commit cũng có thể làm reader tưởng B mới.

**Không gộp câu “hai hàm setter chạy liên tiếp” thành atomic commit.** Trong một process đơn luồng, một synchronous function không có `await` và không có callback reentrant thường giảm điểm xen kẽ, nhưng exception giữa hai bước vẫn có thể để lại state không nhất quán. Trong đa luồng hoặc hai hệ lưu trữ, cần cơ chế giao dịch/phát hành rõ ràng.

### Tránh hai đường ghi công khai

Một API nguy hiểm:

~~~typescript
// Phản diện: hai nơi được phép ghi mà không có arbitration.
domainEntity.x = 12;
soaPositions[row] = 15;
~~~

Khi đọc, giá trị nào đúng? Nếu cả hai writer có thể tạo thay đổi độc lập, cần một **conflict-resolution protocol** có thứ tự, ưu tiên hoặc merge semantics. Trong nhiều ứng dụng, giải pháp rẻ và dễ kiểm chứng nhất là **chỉ một mutation API** và một derived view read-only.

## 16. Delta sync: thay đổi ít thì không nên luôn copy tất cả

Nếu có `N=1.000.000` entity nhưng mỗi frame chỉ thay `U=500` entity, rebuild toàn bộ một bản SoA có thể tốn nhiều công việc hơn áp **500 delta**. Cần một change feed:

~~~text
canonical commit v101: upsert id=7, x=4
canonical commit v102: remove id=9
canonical commit v103: upsert id=12, x=8

derived view:
  appliedVersion = 100
  apply v101, v102, v103 theo thứ tự
  appliedVersion = 103
~~~

### Bốn invariant của delta consumer

1. **Thứ tự:** event `v+1` không được công bố là đã áp trước khi consumer đã áp đủ đến `v`, trừ giao thức partition/order được đặc tả.
2. **Đúng một hiệu ứng:** một event gửi lại không được nhân đôi mutation không idempotent.
3. **Không thiếu:** nếu thấy khoảng trống sequence, phải chờ/replay/backfill hoặc rebuild, không âm thầm nhảy qua.
4. **Đúng ID:** update/remove phải tra theo stable key, không coi vị trí row cũ là vẫn đúng.

### Chỉ có delta chưa đủ

Một derived view mới khởi động vẫn cần:

- **Initial snapshot/backfill** ở version xác định.
- Events sau mốc snapshot, không thiếu khoảng giao.
- Cơ chế áp events theo phiên bản.
- Reconciliation để tìm drift.
- Quy tắc giữ và cắt log để consumer chậm có thể phục hồi.

Nếu source xóa log trước khi consumer áp, consumer phải **rebuild từ snapshot có thẩm quyền**, không tiếp tục với view thiếu dữ liệu.

## 17. Cập nhật delta và chi phí truy cập ngẫu nhiên

Một bản SoA cho quét tuần tự có thể rất tốt, nhưng delta update tới những ID ngẫu nhiên đòi:

1. Hash lookup `id→row`.
2. Truy cập `x[row]`/`vx[row]`.
3. Ghi cột giá trị.
4. Duy trì metadata/dirty flags nếu cần.

Nếu U nhỏ, tránh copy N phần tử có thể tiết kiệm đáng kể. Nhưng với U lớn và phân tán, **random writes, cache misses và hash lookup** có thể làm incremental sync kém hơn rebuild tuần tự.

### Mô hình quyết định rebuild hay patch

Đặt:

- `T_{\text{rebuild}}(N)`: tạo lại SoA từ nguồn.
- `T_{\text{patch}}(U)`: áp U delta, gồm lookup và structural work.

Chọn theo chi phí:

\[
\min\bigl(T_{\text{rebuild}}(N),\
T_{\text{patch}}(U)\bigr)
\]

trong điều kiện **cùng semantics, cùng snapshot/version và đủ ngân sách memory**.

Một ngưỡng dạng “patch khi U/N<5%” chỉ là **heuristic nếu chưa đo**. Ngưỡng thực phụ thuộc kích thước state, tỷ lệ thêm/xóa, locality, hardware, cách giữ index, vectorization và tình trạng fragmentation.

## 18. Structural changes: xóa một row không chỉ xóa một giá trị

Với dense SoA, nhiều engine dùng **swap-remove**:

~~~text
Trước:
  row 0: id 7
  row 1: id 9
  row 2: id 12

Remove id 9 tại row 1:
  chuyển id 12 từ row 2 vào row 1
  giảm length từ 3 xuống 2

Sau:
  row 0: id 7
  row 1: id 12
~~~

Nếu chỉ xóa phần tử ở `ids[]` mà quên chuyển `x[]`, `vx[]` hoặc cập nhật `id→row` cho id 12, state đã sai mặc dù một số mảng vẫn cùng length.

### Những gì phải cập nhật đồng bộ trong một structural mutation

- Mọi cột có một phần tử tương ứng mỗi entity.
- Mapping `id→row`.
- Generation/handle nếu dùng.
- Bộ đếm số entity/chunk và free list.
- Index/query membership khác phụ thuộc vào row.
- Dirty/change-log records để downstream biết mutation.

**Không serialize row index như một persistent ID.** Row là vị trí runtime, có thể đổi; versioned durable schema nên mang stable ID và giá trị cần thiết.

## 19. Consistency contract của hai biểu diễn

**“Đồng bộ”** có thể mang các mức cam kết khác nhau:

| Cam kết | Reader được thấy gì? | Thường gặp |
| --- | --- | --- |
| **Synchronous/strong trong một ranh giới** | Sau commit, các read theo giao thức thấy version đã commit. | In-process snapshot hoặc transaction thích hợp. |
| **Snapshot consistency** | Một reader dùng một phiên bản hoàn chỉnh, dù không mới nhất. | Rendering/simulation frame, analytic snapshot. |
| **Eventual consistency** | View có thể trễ, sẽ hội tụ khi events được áp và không có lỗi vĩnh viễn. | Search index, read replica. |
| **Bounded staleness** | View trễ không quá một ngưỡng đã định nghĩa theo thời gian/version, nếu hệ đáp ứng. | Read model có SLA độ mới. |
| **Read-your-writes** | Client thấy mutation của chính mình theo giao thức. | User-facing operations có session consistency. |

**Mọi read không cần “mới nhất tuyệt đối”.** Một frame vật lý có thể chấp nhận đọc snapshot v100 trong khi command v101 đang được chuẩn bị, miễn không trộn hai version. Một trang tìm kiếm có thể chấp nhận index trễ vài giây nhưng một thao tác thanh toán có thể không cho phép.

### Đồng bộ biểu diễn khác đồng bộ thread

“A và B đồng bộ về nội dung” là vấn đề **data consistency**.

“Hai thread không race khi đọc/ghi A và B” là vấn đề **concurrency/memory model**.

Một chiến lược versioning đúng về logic vẫn có thể **data race** nếu code dùng shared mutable arrays không có quyền sở hữu/đồng bộ. Ngược lại, khóa mutex đúng không tự bảo đảm dữ liệu không bị bỏ sót khi hai updater cùng quên áp một event.

## 20. Snapshot bất biến và atomic publication

Đối với read-mostly workload, mô hình hữu ích:

~~~text
Writer:
  1) Lấy canonical state nhất quán ở version v.
  2) Dựng bộ columns B_v mới, chưa công bố.
  3) Validate ID/count/column lengths/checksum.
  4) Công bố B_v như một đơn vị.
  5) Giữ B_(v-1) cho reader còn tham chiếu.
  6) Thu hồi B_(v-1) khi không ai dùng.

Reader:
  1) Lấy tham chiếu snapshot một lần.
  2) Dùng duy nhất snapshot đó trong toàn query.
~~~

Ở ngôn ngữ/runtime có shared memory đa luồng, “công bố như một đơn vị” có thể cần **atomic pointer publication và memory ordering phù hợp**; bản thân `const` hoặc `readonly` ở mức type không đủ. Trong một event loop đơn luồng, có thể dùng một property reference do owner quản lý, miễn không có đường mutate snapshot đã công bố và không có reentrancy nguy hiểm.

**Lợi ích:** Reader không chứng kiến một snapshot cập nhật nửa chừng. **Chi phí:** giữ cả bản mới và cũ cùng lúc; peak memory tăng, nhất là khi reader giữ snapshot dài.

### Version counter không là lá chắn toàn năng

Một chiến lược optimistic read:

~~~text
read version before
read values
read version after
if version changed: retry
~~~

chỉ đúng nếu **giao thức write/version và memory visibility** bảo đảm reader không quan sát payload đã đổi trong khi version chưa thay, và không có version wrap/ABA. Trong hệ đa luồng, phải tuân memory model và dùng atomics/locks/hazards thích hợp.

**Không phát minh một version counter thường rồi coi nó thay thế đồng bộ bộ nhớ.**

## 21. Cross-process: database + cache + search index

Một service có thể vừa ghi DB vừa gửi message cho indexer. Đây là nơi **dual writes** trở nên rủi ro:

~~~text
1. DB commit thành công
2. Publish message thất bại

=> DB mới, search index cũ.
~~~

Nếu đảo thứ tự:

~~~text
1. Publish message thành công
2. DB transaction rollback

=> Consumer có thể thấy một thay đổi chưa commit.
~~~

Một mẫu thiết kế thường dùng là **transactional outbox**:

1. Trong cùng transaction DB, ghi **business row** và **outbox event**.
2. Commit transaction.
3. Một publisher/consumer đọc outbox và gửi event ra ngoài.
4. Consumer áp event idempotently và lưu checkpoint/version.
5. Ghi nhận lag, retry, dead-letter/reconciliation khi cần.

**Outbox không tự tạo exactly-once delivery end-to-end.** Message có thể được gửi lại, consumer có thể crash sau apply nhưng trước khi checkpoint, nên **event ID/idempotency và ordering** là các phần không thể bỏ qua.

### CDC và backfill

**Change Data Capture (CDC)** có thể truyền thay đổi từ log DB sang read model. Hệ cần biết **snapshot ban đầu tương ứng tới log position nào** để không bỏ/multiplicate updates trong lúc backfill.

Nếu từ một DB source sang một storage engine khác, không được giả định có thể commit **atomic ở cả hai hệ** nếu không dùng giao thức giao dịch phân tán tương ứng. Thông thường phải công bố **eventual consistency** và thiết kế phục hồi.

## 22. Dữ liệu lâu dài không nên gắn vào layout tạm

Trong một lần di chuyển từ AoS sang SoA, hai thứ dễ bị nhầm:

- **Runtime layout:** các cột, chunk, row và freelist để tăng locality.
- **Durable/wire schema:** những field, kiểu, đơn vị, ID và version ổn định qua phiên bản phần mềm.

~~~text
Durable snapshot V1:
  entities: [{id, x, vx, active}, ...]
                  |
            schema adapter
                  |
                  v
Runtime SoA:
  ids[], xs[], vxs[], activeBits[]
~~~

**Tránh serialize raw memory dump** gồm con trỏ, row index hay layout allocator nếu format không có đặc tả portability/versioning tương ứng. Nếu thay SoA bằng AoSoA hoặc ECS archetypes, những file cũ phải tiếp tục decode theo hợp đồng hoặc qua migration được kiểm chứng.

Chỉ giữ **một nguồn durable có thẩm quyền** khi có thể; không cần ghi đồng thời hai file AoS và SoA bền vững chỉ để “phòng khi đổi layout”, trừ khi có nhu cầu recovery/read rõ và cách đối chiếu tính đúng.

## 23. Case study TypeScript: một canonical store, một SoA snapshot

Ta xây một hệ tối giản quản lý các entity có:

| Trường | Kiểu và hợp đồng | Ý nghĩa |
| --- | --- | --- |
| `id` | Số nguyên dương ≤ `2^32−1`, duy nhất. | Persistent ID trong ví dụ. |
| `x` | Binary64 hữu hạn, trị tuyệt đối ≤ `10^6`. | Vị trí theo trục X. |
| `vx` | Binary64 hữu hạn, trị tuyệt đối ≤ `10^6`. | Vận tốc. |
| `active` | Boolean. | Có tham gia phép chuyển động hay không. |

Hàm query trả **vị trí dự kiến** sau một bước `dt` nhưng **không mutate canonical state**:

\[
x' = x + v_x\Delta t.
\]

Chỉ entity active xuất hiện trong kết quả. Dữ liệu nguồn là `Map<id, Particle>`; bản SoA được dựng **theo nhu cầu** với version:

~~~text
ParticleStore, version v
  |
  +--- readRecords(): các record theo ID
  |
  +--- LazySoACache.get()
                   |
                   +--- cùng version -> tái sử dụng
                   +--- khác version -> build columns mới
~~~

Các đoạn TypeScript ở mục 24–29 có thể ghép theo thứ tự vào **một file `migration-demo.ts`**. Chúng không phụ thuộc thư viện ngoài; việc chạy cần công cụ biên dịch/chạy TypeScript phù hợp. Ví dụ hướng tới **một JavaScript event loop/owner đơn luồng**; nó **không** là triển khai concurrent shared memory có atomic publication.

## 24. Hợp đồng, validation và canonical store

~~~typescript
type Particle = Readonly<{
  id: number;
  x: number;
  vx: number;
  active: boolean;
}>;

type MoveResult = Readonly<{ id: number; nextX: number }>;

function validateParticle(p: Particle): void {
  if (!Number.isSafeInteger(p.id) ||
      p.id < 1 || p.id > 0xffffffff ||
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.vx) ||
      Math.abs(p.x) > 1_000_000 ||
      Math.abs(p.vx) > 1_000_000 ||
      typeof p.active !== "boolean") {
    throw new Error("Particle không đáp ứng hợp đồng");
  }
}

function validateDt(dt: number): void {
  if (!Number.isFinite(dt) || Math.abs(dt) > 10) {
    throw new Error("dt ngoài miền hợp lệ");
  }
}

function sameParticle(a: Particle, b: Particle): boolean {
  return a.id === b.id &&
    Object.is(a.x, b.x) &&
    Object.is(a.vx, b.vx) &&
    a.active === b.active;
}

class ParticleStore {
  private readonly byId = new Map<number, Particle>();
  private epoch = 0;

  get version(): number {
    return this.epoch;
  }

  private nextVersion(): number {
    const next = this.epoch + 1;
    if (!Number.isSafeInteger(next)) {
      throw new Error("Version vượt miền số an toàn");
    }
    return next;
  }

  upsert(value: Particle): boolean {
    validateParticle(value);
    const old = this.byId.get(value.id);
    if (old !== undefined && sameParticle(old, value)) {
      return false; // No-op: không làm stale cache vô ích.
    }
    const version = this.nextVersion();
    // Primitive fields: copy/freeze là đủ cho contract này.
    this.byId.set(value.id, Object.freeze({ ...value }));
    this.epoch = version;
    return true;
  }

  remove(id: number): boolean {
    if (!Number.isSafeInteger(id) ||
        id < 1 || id > 0xffffffff) {
      throw new Error("ID không hợp lệ");
    }
    if (!this.byId.has(id)) return false;
    const version = this.nextVersion();
    this.byId.delete(id);
    this.epoch = version;
    return true;
  }

  rowsById(): readonly Particle[] {
    // Trả mảng mới; mỗi Particle đã freeze và chỉ có primitive.
    return [...this.byId.values()]
      .sort((a, b) => a.id - b.id);
  }

  get size(): number {
    return this.byId.size;
  }
}
~~~

### Quyền ghi được thu hẹp

Chỉ `upsert` và `remove` được quyền sửa canonical state. Chúng **validate trước khi commit** và thay `Particle` bằng một record immutable gồm các field primitive. Không có setter công khai nào sửa thẳng SoA.

**Giới hạn quan trọng:** tăng version diễn ra sau khi các thao tác Map thành công trong một hàm đồng bộ. Đây **không phải** atomic transaction giữa nhiều process; cũng không bảo vệ race nếu một worker thread khác được quyền chạm cùng state.

### Vì sao kiểm tra no-op?

Nếu một command đặt `x` bằng đúng `x` cũ và không đổi trường khác, không cần invalidation snapshot. Nhưng định nghĩa “không đổi” cần đúng hợp đồng:

- Ở đây dùng `Object.is` cho binary64, nên phân biệt `0` và `-0`.
- `NaN` bị từ chối ở validation.
- Nếu production có audit event ngay cả với no-op, việc bỏ event có thể đổi semantics; không được sao chép tùy tiện.

## 25. Tạo SoA snapshot từ phiên bản nguồn

~~~typescript
type SoASnapshot = Readonly<{
  version: number;
  ids: Uint32Array;
  x: Float64Array;
  vx: Float64Array;
  active: Uint8Array;
}>;

function buildSnapshot(store: ParticleStore): SoASnapshot {
  const version = store.version;
  const rows = store.rowsById();
  const ids = new Uint32Array(rows.length);
  const x = new Float64Array(rows.length);
  const vx = new Float64Array(rows.length);
  const active = new Uint8Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    ids[i] = row.id;
    x[i] = row.x;
    vx[i] = row.vx;
    active[i] = row.active ? 1 : 0;
  }

  // Trong ví dụ single-owner sync, store không đổi trong hàm này.
  if (store.version !== version) {
    throw new Error("Canonical state đổi trong lúc build");
  }
  return { version, ids, x, vx, active };
}

function checkSnapshot(snapshot: SoASnapshot): void {
  const n = snapshot.ids.length;
  if (snapshot.x.length !== n ||
      snapshot.vx.length !== n ||
      snapshot.active.length !== n) {
    throw new Error("Số phần tử giữa các cột không khớp");
  }

  let lastId = 0;
  for (let i = 0; i < n; i++) {
    const id = snapshot.ids[i];
    if (id <= lastId ||
        !Number.isFinite(snapshot.x[i]) ||
        !Number.isFinite(snapshot.vx[i]) ||
        snapshot.active[i] > 1) {
      throw new Error("Snapshot sai ID/value/mask");
    }
    lastId = id;
  }
}

class LazySoACache {
  private cached: SoASnapshot | undefined;
  buildCount = 0;

  constructor(private readonly source: ParticleStore) {}

  get(): SoASnapshot {
    if (this.cached === undefined ||
        this.cached.version !== this.source.version) {
      const next = buildSnapshot(this.source);
      checkSnapshot(next);
      this.cached = next;
      this.buildCount++;
    }
    return this.cached;
  }
}
~~~

**Bất biến:** mọi cột trong `SoASnapshot` có cùng chiều dài, mọi ID được sắp tăng và độc nhất, `version` bằng source version tại lúc build.

### `Readonly<SoASnapshot>` không biến TypedArray thành immutable

`Readonly` chỉ ngăn gán lại reference của field ở mức TypeScript, **không ngăn** code làm:

~~~typescript
// ĐỪNG làm: phá hợp đồng read-only của derived snapshot.
const unsafeStore = new ParticleStore();
unsafeStore.upsert({ id: 1, x: 2, vx: 1, active: true });
const unsafeSnapshot = buildSnapshot(unsafeStore);
unsafeSnapshot.x[0] = 123; // Thực sự sửa buffer của snapshot.
~~~

Nếu API đưa snapshot ra code không tin cậy, phải dùng **encapsulation/accessors chỉ đọc, defensive copy hoặc cơ chế ownership/runtime phù hợp**. Object.freeze trên container không cung cấp bảo đảm sâu cho typed array contents; thậm chí cách freeze typed arrays có phần tử có thể gây lỗi theo runtime. Trong ví dụ, snapshot chỉ chuyển cho **trusted read kernels** và được coi là private immutable-by-convention.

**Không để worker ghi lên `snapshot.x` mà đồng thời reader khác tin nó là snapshot bất biến.** Nếu cần ghi, tạo một output buffer mới hoặc chuyển ownership theo giao thức.

## 26. Cùng một query trên AoS và SoA

~~~typescript
function queryRecords(
  records: readonly Particle[],
  dt: number
): readonly MoveResult[] {
  validateDt(dt);
  const out: MoveResult[] = [];
  for (const p of records) {
    if (!p.active) continue;
    out.push({ id: p.id, nextX: p.x + p.vx * dt });
  }
  return out;
}

function querySnapshot(
  snapshot: SoASnapshot,
  dt: number
): readonly MoveResult[] {
  validateDt(dt);
  const out: MoveResult[] = [];
  for (let i = 0; i < snapshot.ids.length; i++) {
    if (snapshot.active[i] === 0) continue;
    out.push({
      id: snapshot.ids[i],
      nextX: snapshot.x[i] + snapshot.vx[i] * dt
    });
  }
  return out;
}

function assertSameResults(
  expected: readonly MoveResult[],
  actual: readonly MoveResult[]
): void {
  if (expected.length !== actual.length) {
    throw new Error("Khác số entity active");
  }
  for (let i = 0; i < expected.length; i++) {
    const a = expected[i];
    const b = actual[i];
    const tolerance = 1e-12 * Math.max(
      1, Math.abs(a.nextX), Math.abs(b.nextX)
    );
    if (a.id !== b.id ||
        !Number.isFinite(a.nextX) ||
        !Number.isFinite(b.nextX) ||
        Math.abs(a.nextX - b.nextX) > tolerance) {
      throw new Error("Kết quả sai ở entity " + a.id);
    }
  }
}
~~~

Hai đường query dùng cùng số học và thứ tự ID tăng, giúp so sánh trực tiếp. Trong hệ sử dụng float32 hoặc reduction với thứ tự khác, phải định nghĩa **tolerance và reproducibility** phù hợp nghiệp vụ.

### Vì sao so từng ID thay vì một tổng?

Nếu hai entity A/B có vận tốc bị tráo khi build SoA, tổng dự kiến:

\[
\sum_i(x_i+v_i\Delta t)
\]

**có thể không đổi** dù giá trị theo từng ID sai. Vì vậy một checksum tổng không đủ kiểm tra mọi dạng drift. So toàn bộ kết quả theo persistent ID sẽ phát hiện lỗi mapping.

## 27. Tự kiểm tra invalidation và snapshot cũ

~~~typescript
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const store = new ParticleStore();
store.upsert({ id: 7, x: 1.5, vx: 0.25, active: true });
store.upsert({ id: 9, x: 3.0, vx: 0, active: false });

const cache = new LazySoACache(store);
const s0 = cache.get();
checkSnapshot(s0);

// Không mutation -> đúng snapshot reference, không rebuild.
assert(cache.get() === s0, "Cache không nên rebuild nếu còn mới");
assert(cache.buildCount === 1, "Build count phải bằng 1");
assertSameResults(
  queryRecords(store.rowsById(), 0.5),
  querySnapshot(s0, 0.5)
);

// Update thành công -> version mới.
const oldX = s0.x[0];
assert(store.upsert({
  id: 7, x: 4.0, vx: 0.25, active: true
}), "Mutation phải được ghi nhận");

const s1 = cache.get();
assert(s1 !== s0, "Phải tạo snapshot mới sau mutation");
assert(s1.version === store.version, "Version view phải bằng nguồn");
assert(s0.x[0] === oldX, "Snapshot cũ không được mutate");
assertSameResults(
  queryRecords(store.rowsById(), 0.5),
  querySnapshot(s1, 0.5)
);

// Xóa ID 9, thêm ID 12.
assert(store.remove(9), "ID 9 phải tồn tại");
store.upsert({ id: 12, x: -2, vx: 1, active: true });

const s2 = cache.get();
assert(s2.ids.length === store.size, "Số ID phải khớp");
assertSameResults(
  queryRecords(store.rowsById(), 0.5),
  querySnapshot(s2, 0.5)
);
assert(cache.buildCount === 3, "Phải build tổng cộng ba lần");

// No-op -> không tăng version và không rebuild.
const v = store.version;
assert(!store.upsert({
  id: 12, x: -2, vx: 1, active: true
}), "Upsert giống hệt phải là no-op");
assert(store.version === v, "No-op không được đổi version");
assert(cache.get() === s2, "Không rebuild sau no-op");

console.log("Snapshot version:", store.version);
console.log("Build count:", cache.buildCount);
~~~

**Lưu ý về snapshot cũ:** `s0` vẫn có dữ liệu theo v0 sau khi source đổi. Đây là điều đúng cho một **immutable snapshot**: nó cho reader cũ một trạng thái nhất quán, nhưng không thể dùng để đọc **dữ liệu mới nhất** mà không kiểm tra version. Nếu có hàng nghìn reader giữ những snapshot như vậy quá lâu, memory retention có thể lớn.

### Tiền đề concurrency

Ví dụ hoạt động trong một luồng sự kiện đồng bộ, không có shared memory writer xen vào giữa `rowsById` và việc build columns. Đọc version sau build **không tự làm một thuật toán thread-safe**. Trong hệ đa luồng, cần owner/lock hoặc snapshot cơ sở có bảo đảm visibility; việc check version ở đây chỉ là **bất biến bổ sung**, không thay memory ordering.

## 28. Kiểm thử bằng chuỗi mutation ngẫu nhiên có seed

Một chuỗi chỉ có hai lần upsert thường không phát hiện những lỗi như:

- Xóa rồi tạo lại cùng ID.
- Nhiều upsert liên tiếp chỉ đổi `active`.
- Update no-op làm tăng version không cần thiết.
- Xóa ID không tồn tại.
- Hoán vị thứ tự hàng sau compaction.
- Cache bị stale do một đường ghi không tăng version.

Ta dùng PRNG xác định để tạo **nhiều chuỗi thao tác**, đối chiếu mỗi lần với đường query canonical. Đoạn này dùng tiếp `ParticleStore`, `LazySoACache` và `assertSameResults` từ các mục trước.

~~~typescript
class TestRng {
  private state: number;
  constructor(seed: number) {
    this.state = (seed >>> 0) || 0x9e3779b9;
  }
  next(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.state = x >>> 0;
    return this.state;
  }
  int(min: number, max: number): number {
    return min + this.next() % (max - min + 1);
  }
}

const random = new TestRng(0x13579bdf);
const randomStore = new ParticleStore();
const randomCache = new LazySoACache(randomStore);
const testDt = 0.5;

for (let step = 0; step < 1000; step++) {
  const id = random.int(1, 30); // Cố tình lặp ID.
  if (random.int(0, 4) === 0) {
    randomStore.remove(id);
  } else {
    randomStore.upsert({
      id,
      x: random.int(-200, 200) / 4,
      vx: random.int(-20, 20) / 4,
      active: random.int(0, 1) === 1
    });
  }

  const view = randomCache.get();
  checkSnapshot(view);
  assert(view.version === randomStore.version,
         "View phải phản ánh canonical version");
  assert(view.ids.length === randomStore.size,
         "View không được thiếu/trùng entity");
  assertSameResults(
    queryRecords(randomStore.rowsById(), testDt),
    querySnapshot(view, testDt)
  );
}
console.log("Property sequence passed; seed=0x13579bdf");
~~~

### Giới hạn của bài kiểm tra

Đây là **một chuỗi test xác định**, không tự động chứng minh thuật toán đúng với mọi input hoặc lịch đa luồng. Để tăng hiệu lực:

1. Chạy nhiều seed và tập biên cụ thể, gồm 0/1 entity và ID gần giới hạn.
2. Thêm **shrinking** để rút chuỗi lỗi dài thành vài thao tác tối thiểu.
3. Kiểm tra cả trường hợp invalid input bị từ chối mà không mutate state.
4. Thêm một oracle độc lập cho merge/version, không chỉ so hai hàm dùng chung dữ liệu.
5. Khi dùng swap-remove, phát sinh có chủ đích tình huống xóa row không phải cuối.

**Property-based testing và deterministic replay** rất hữu ích trong chuyển đổi layout vì bug thường nằm ở tương quan **ID–row–version**, không xuất hiện trong một output tổng duy nhất.

## 29. Đo kernel và chi phí dựng bản dẫn xuất riêng

Đoạn code dưới đây tiếp nối file TypeScript, dùng `performance.now()` trong Node.js hiện đại (hoặc môi trường có High Resolution Time API). Hai kernel đọc **hai dạng dữ liệu đã được chuẩn bị**, không đo conversion trong vòng timed.

~~~typescript
function sumRows(
  records: readonly Particle[],
  dt: number
): number {
  let sum = 0;
  for (const record of records) {
    if (record.active) sum += record.x + record.vx * dt;
  }
  return sum;
}

function sumColumns(
  view: SoASnapshot,
  dt: number
): number {
  let sum = 0;
  for (let i = 0; i < view.ids.length; i++) {
    if (view.active[i] !== 0) {
      sum += view.x[i] + view.vx[i] * dt;
    }
  }
  return sum;
}

// Tạo cùng dữ liệu nguồn, immutable trong toàn pha đo.
const benchStore = new ParticleStore();
for (let id = 1; id <= 30_000; id++) {
  benchStore.upsert({
    id,
    x: ((id * 37) % 4001 - 2000) / 4,
    vx: ((id * 17) % 401 - 200) / 4,
    active: id % 5 !== 0
  });
}

const preparedRows = benchStore.rowsById();
const buildStart = performance.now();
const preparedView = buildSnapshot(benchStore);
const oneBuildMs = performance.now() - buildStart;

const benchDt = 0.5;
const exactA = sumRows(preparedRows, benchDt);
const exactB = sumColumns(preparedView, benchDt);
assert(exactA === exactB, "Hai layout phải cùng kết quả");

const REPEATS = 12;
const ROUNDS = 9;
let timingSink = 0;

function sampleMsPerScan(fn: () => number): number {
  const start = performance.now();
  for (let i = 0; i < REPEATS; i++) {
    timingSink += fn();
  }
  return (performance.now() - start) / REPEATS;
}

function median(values: readonly number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

for (let warm = 0; warm < 15; warm++) {
  assert(sumRows(preparedRows, benchDt) === exactA,
         "AoS không ổn định");
  assert(sumColumns(preparedView, benchDt) === exactB,
         "SoA không ổn định");
}

const rowSamples: number[] = [];
const colSamples: number[] = [];

for (let round = 0; round < ROUNDS; round++) {
  if (round % 2 === 0) {
    rowSamples.push(sampleMsPerScan(
      () => sumRows(preparedRows, benchDt)
    ));
    colSamples.push(sampleMsPerScan(
      () => sumColumns(preparedView, benchDt)
    ));
  } else {
    colSamples.push(sampleMsPerScan(
      () => sumColumns(preparedView, benchDt)
    ));
    rowSamples.push(sampleMsPerScan(
      () => sumRows(preparedRows, benchDt)
    ));
  }
}

console.log("AoS median ms/scan:", median(rowSamples));
console.log("SoA median ms/scan:", median(colSamples));
console.log("One build sample ms:", oneBuildMs);
console.log("Rows vs columns:", preparedRows.length,
            preparedView.ids.length);
console.log("Observed sink:", timingSink);
~~~

### Điều phép đo có và không có

- **Có:** so kernel đọc các record AoS đã được tạo sẵn với các cột SoA đã được tạo sẵn, cùng bản dữ liệu và phép tính.
- **Không:** chi phí tạo `Map`, chuẩn bị record array, chuyển layout trong từng request, cập nhật cache, GC/peak memory hoặc tiếp nhận dữ liệu từ storage.
- **Có:** một mẫu thô `oneBuildMs` cho conversion.
- **Không:** thống kê đủ mạnh để báo cáo build cost chỉ từ **một** mẫu.
- **Có:** kết quả checksum được tiêu thụ ở cấp invocation.
- **Không:** bằng chứng tuyệt đối rằng compiler không tối ưu các bước không cần, hoặc rằng candidate dùng SIMD.

### Vì sao chỉ là benchmark minh họa?

Hai kernel giảm một tổng về scalar; production có thể **ghi lại từng vị trí**, áp collision, đổi archetype hoặc serialize output, khiến chi phí hoàn toàn khác. Mặt khác, phân bố x/vx ở đây có cấu trúc theo modulo, không đại diện cho mọi world.

Để quyết định chuyển đổi thực, cần **nhiều process/forks**, nhiều kích thước và độ phân bố, benchmark có mutation xen kẽ, đo **build latency p95, allocations, RSS peak và end-to-end frame time**.

## 30. Đồng bộ tăng dần bằng log: một thiết kế cụ thể

Khi dữ liệu đổi thường xuyên nhưng chỉ một tỷ lệ nhỏ entity thay đổi, có thể dùng change log:

~~~typescript
type Change =
  | Readonly<{
      sequence: number;
      kind: "upsert";
      particle: Particle;
    }>
  | Readonly<{
      sequence: number;
      kind: "remove";
      id: number;
    }>;

type MirrorColumns = {
  ids: number[];
  x: number[];
  vx: number[];
  active: boolean[];
  rowById: Map<number, number>;
  lastApplied: number;
};

function createMirror(): MirrorColumns {
  return {
    ids: [], x: [], vx: [], active: [],
    rowById: new Map<number, number>(),
    lastApplied: 0
  };
}

function applyChange(view: MirrorColumns, change: Change): void {
  // Precondition: view được sở hữu riêng và chưa công bố cho readers.
  const expected = view.lastApplied + 1;
  if (!Number.isSafeInteger(expected) ||
      change.sequence !== expected) {
    throw new Error("Delta sai thứ tự/thiếu sequence");
  }

  if (change.kind === "upsert") {
    const p = change.particle;
    validateParticle(p);
    let row = view.rowById.get(p.id);
    if (row === undefined) {
      row = view.ids.length;
      view.ids.push(p.id);
      view.x.push(p.x);
      view.vx.push(p.vx);
      view.active.push(p.active);
      view.rowById.set(p.id, row);
    } else {
      view.x[row] = p.x;
      view.vx[row] = p.vx;
      view.active[row] = p.active;
    }
  } else {
    const row = view.rowById.get(change.id);
    if (row !== undefined) {
      const last = view.ids.length - 1;
      if (row !== last) {
        const movedId = view.ids[last];
        view.ids[row] = movedId;
        view.x[row] = view.x[last];
        view.vx[row] = view.vx[last];
        view.active[row] = view.active[last];
        view.rowById.set(movedId, row);
      }
      view.ids.pop();
      view.x.pop();
      view.vx.pop();
      view.active.pop();
      view.rowById.delete(change.id);
    }
  }
  view.lastApplied = change.sequence;
}
~~~

Đây là một **mô hình in-memory single-owner**; nó không định nghĩa transaction khi crash giữa nhiều array updates. Trong hệ thật, có thể áp delta vào một **private mutable staging view** rồi công bố immutable snapshot sau khi cả batch thành công, hoặc dùng transactional storage. **Không cho reader thấy một lần swap-remove đang thực hiện dở.**

### Vì sao `lastApplied` chỉ tăng cuối cùng?

Sequence thể hiện **đã áp toàn bộ event**. Nếu tăng trước khi sửa các cột, một reader có thể tưởng event đã hoàn tất. Nếu thao tác thất bại sau một số write, phải có **rollback/rebuild** hoặc bỏ staging view; không thể chỉ dựa vào sequence chưa tăng để tự động sửa các field đã thay đổi.

### Duplicate delivery cần một chính sách rõ

Hàm minh họa **từ chối** mọi sequence không phải đúng kế tiếp, kể cả event duplicate. Một consumer production có thể:

- Bỏ qua `sequence <= lastApplied` **khi đã xác thực** đó là sự kiện đã áp và cùng nguồn.
- Dùng event ID để dedup.
- Hoặc yêu cầu replay toàn bộ từ checkpoint đáng tin.

Không được âm thầm bỏ một event cũ **có payload xung đột** chỉ vì sequence nhỏ. Cách xử lý còn phụ thuộc partition, ordering, transaction và idempotency của hệ.

## 31. Kiểm tra invariant cho incremental mirror

~~~typescript
function validateMirror(m: MirrorColumns): void {
  const n = m.ids.length;
  if (m.x.length !== n ||
      m.vx.length !== n ||
      m.active.length !== n ||
      m.rowById.size !== n) {
    throw new Error("Mirror mất cân bằng giữa các cột");
  }
  const seen = new Set<number>();
  for (let i = 0; i < n; i++) {
    const id = m.ids[i];
    if (seen.has(id) ||
        m.rowById.get(id) !== i ||
        !Number.isFinite(m.x[i]) ||
        !Number.isFinite(m.vx[i])) {
      throw new Error("Mirror mapping/giá trị không hợp lệ");
    }
    seen.add(id);
  }
}

const mirror = createMirror();
applyChange(mirror, {
  sequence: 1, kind: "upsert",
  particle: { id: 7, x: 1, vx: 0.25, active: true }
});
applyChange(mirror, {
  sequence: 2, kind: "upsert",
  particle: { id: 9, x: 3, vx: 0, active: false }
});
applyChange(mirror, {
  sequence: 3, kind: "remove", id: 7
});
validateMirror(mirror);
assert(mirror.ids.length === 1 && mirror.ids[0] === 9,
       "Swap-remove không bảo toàn entity 9");
assert(mirror.rowById.get(9) === 0,
       "Mapping của entity được chuyển phải cập nhật");

let gapRejected = false;
try {
  applyChange(mirror, {
    sequence: 5, kind: "remove", id: 9
  });
} catch {
  gapRejected = true;
}
assert(gapRejected && mirror.lastApplied === 3,
       "Thiếu event không được bị chấp nhận");
~~~

**Cần thêm test cho production:** row cuối và row giữa, ID trùng, duplicate event, crash sau một phần writes, stale handles, epoch vượt miền số, thiếu event, replay sau restore, nhiều worker và trường hợp xóa/đổi component liên tục.

### Tại sao mirror dùng array thường thay TypedArray?

TypedArray có chiều dài cố định cho một backing buffer thông thường. Để hỗ trợ `push/pop` trực tiếp trong ví dụ incremental, dùng `number[]` giúp minh họa dễ đọc, **không phải** chứng minh nó có cùng locality/bộ nhớ với SoA typed arrays tối ưu.

Production có thể dùng **capacity-managed typed buffers, free list, packed dense arrays hoặc chunk allocator**. Khi tăng capacity, có thể phải copy nhiều phần tử; chi phí đó cần được tính vào sync budget.

## 32. Invalidation: theo toàn bộ source hay theo trường/nhóm?

Một cache đơn giản rebuild toàn bộ khi `version` đổi:

~~~text
Update tên entity 7
  -> canonical version tăng
  -> rebuild Position/Velocity SoA của mọi entity
~~~

Nếu bản SoA **không chứa tên**, rebuild này có thể là việc thừa. Khi hệ lớn, có thể dùng **dependency-aware invalidation**:

- `movementVersion` tăng khi `x/vx/active` đổi.
- `displayVersion` tăng khi `name/sprite/color` đổi.
- Một index `activeEntities` invalidated khi membership thay đổi.
- Một cache per-shard/per-archetype chỉ rebuild chunk chịu ảnh hưởng.

### Giá phải trả

| Granularity | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| **Một global version** | Rất đơn giản, khó bỏ sót dependency. | Rebuild không cần thiết khi field không liên quan đổi. |
| **Version theo nhóm field** | Tránh rebuild view độc lập. | Phải duy trì dependency graph chính xác. |
| **Version theo chunk/shard** | Rebuild ít byte hơn khi update cục bộ. | Mapping phức tạp, readers cần snapshot nhất quán nhiều chunk. |
| **Dirty row/index** | Chỉ patch hàng bị đổi. | Dirty log có thể lớn, row index đổi sau structural mutation. |

**Tối ưu invalidation không được hy sinh correctness.** Nếu quên tăng `movementVersion` khi `active` đổi, view sẽ sai một cách âm thầm. Một global version đôi khi **tốt hơn** vì dễ kiểm chứng và tổng chi phí rebuild đã đủ thấp.

### Không cần lưu mọi phiên bản riêng

Nếu chỉ reader hiện tại cần dữ liệu mới và không có tác vụ chậm, giữ **một snapshot cache** cộng current source có thể đủ. Một số hệ dùng **copy-on-write pages/chunks** để chia sẻ phần dữ liệu không đổi giữa các snapshot. Nhưng COW có overhead metadata, reference counting và write fragmentation.

Đừng thêm snapshot lịch sử vô hạn chỉ vì API dễ lấy version cũ. **Retention policy** là phần của chi phí dữ liệu.

## 33. “Hai bản copy” và “hai cách nhìn” là hai chuyện khác nhau

Ví dụ TypeScript:

~~~typescript
const buffer = new ArrayBuffer(16);
const bytes = new Uint8Array(buffer);
const doubles = new Float64Array(buffer);

// Hai view nhìn chung một backing buffer,
// không phải hai bản dữ liệu độc lập.
bytes[0] = 42;
console.log(doubles.byteLength); // 16
~~~

Hai view này chia sẻ cùng byte nhưng **đọc theo hai cách diễn giải khác nhau**. Thay đổi byte ở view này ảnh hưởng view kia. Đây là **aliasing**, không phải đồng bộ hai bản sao.

### Không dùng trick reinterpret tùy tiện

Nếu dữ liệu thực là struct có alignment, endian và field offsets cụ thể, việc tạo một view loại khác **không biến AoS thành SoA**. Cột `x` trong AoS có stride, còn `Float64Array` mặc định duyệt liên tiếp các giá trị không có stride. Có thể cần API strided view hoặc phép gather.

Trong Java/C++/Rust và native APIs còn có quy tắc alignment, aliasing, object lifetime và memory model khác nhau. **Không tự suy rằng zero-copy hợp lệ chỉ vì hai pointer trỏ cùng địa chỉ**.

### Khi nào facade “không copy” hợp lý?

Một facade `getX(id)` có thể tra cứu canonical column trực tiếp. Nếu caller chủ yếu truy cập vài entity, đây là cách tránh object graph copy. Nếu caller quét hàng triệu entity, overhead của getter/hash lookup mỗi phần tử có thể lớn; nên cung cấp **batch/iterator/column span** với ownership rõ.

**Zero-copy làm giảm duplicate storage nhưng không miễn phí về CPU hay correctness.**

## 34. Nguy cơ giữ trùng field nhưng không biết mình đang giữ trùng

Một hệ có thể bắt đầu với:

~~~text
Canonical Entity Map
  ├── Array<Entity> cho renderer
  ├── Float32Array cho physics
  ├── ActiveEntityList
  ├── Query cache theo group
  └── Undo/redo snapshots
~~~

Qua thời gian, mỗi nhóm tự thêm “cache nhỏ” cho nhu cầu riêng. Hệ có thể:

- Lưu `x/vx` ở ba nơi.
- Có hai mapping `id→row` không được cập nhật cùng lúc.
- Giữ một backing buffer cũ vì một closure/iterator.
- Rebuild cùng một projection nhiều lần mỗi frame.
- Nhân đôi dữ liệu nhạy cảm trong log hoặc search index không được quản lý vòng đời.

### Lập bảng inventory dữ liệu

| Bản | Các field | Owner | Quyền ghi | Khi làm mới | TTL/retention | Lý do tồn tại |
| --- | --- | --- | --- | --- | --- | --- |
| Canonical | Toàn state | Domain service | Domain commands | Ngay trong transaction | Theo chính sách durable | Nguồn chuẩn. |
| Movement SoA | ID, x, vx, active | Movement system | Rebuild/delta only | Khi version đổi | 1–2 snapshot | Kernel locality. |
| Active list | ID | Query index | Derived only | Membership update | Trong epoch | Tránh scan inactive. |
| Search index | Key, searchable text | Indexer | CDC/outbox | Eventual | Theo SLA | Tìm kiếm. |

Nếu một bản **không có owner, không có nhu cầu đọc rõ ràng, hoặc không biết khi nào được thu hồi**, nó là ứng viên để xóa/đổi thành projection on demand.

## 35. Một policy lựa chọn dựa trên read/write ratio

Read/write ratio đơn giản:

\[
\rho=\frac{\text{read operations}}{\text{write operations}}.
\]

Nhưng `read operation` có thể là truy cập một field, quét một triệu entity hoặc một request SQL. Vì vậy **\rho không đủ** nếu không có trọng số chi phí.

Mô hình hữu ích hơn:

\[
V_{\text{read saving}}
=\sum_j K_j \bigl(T_{A,j}-T_{B,j}\bigr)
\]

so với:

\[
C_{\text{view}}
=C_{\text{build}}+
\sum_i U_i C_{\text{sync},i}+
C_{\text{invalidation}}+
C_{\text{memory}}+
C_{\text{risk}}.
\]

Trong đó `j` là các loại read, `i` là các loại mutation; các khoản memory/risk cần chuyển sang **tiêu chí ngân sách hoặc utility** thích hợp, không cộng bừa byte, ms và mức độ rủi ro thành một con số không có đơn vị.

### Ma trận quyết định sơ bộ

| Workload | Lựa chọn đáng thử | Vì sao |
| --- | --- | --- |
| Quét hàng triệu giá trị nhiều lần, dữ liệu gần như cố định | SoA snapshot/lazy cache. | Khấu hao build qua nhiều scans. |
| Cập nhật thường xuyên từng entity, hiếm khi quét hàng loạt | Một canonical representation. | Cập nhật hai bản có thể không đáng tiền. |
| Read cần vài field của vài entity | Direct lookup/projection. | Không phải copy cả world. |
| Mutation ít, read cần cả object graph | AoS/canonical trực tiếp. | SoA có thể không giúp. |
| Update nhỏ, nhưng phải phản ánh cho nhiều read | Delta sync có kiểm tra sequence. | Giảm chi phí rebuild N hàng. |
| Search/read model tách service, cho phép lag | Materialized view/CDC/outbox. | Tối ưu truy vấn chuyên biệt với SLA độ mới. |
| Cần snapshot nhất quán cho nhiều worker | Immutable snapshot + publication. | Reader không nhìn state nửa chừng. |
| Memory rất hạn chế, source đã là SoA | Dùng một bản SoA + facade. | Tránh bản AoS giữ toàn bộ state. |

**Đây là hướng thí nghiệm**, không phải lựa chọn tự động. Ngay cả khi workload read-heavy, một mirror có thể không phù hợp nếu có dữ liệu nhạy cảm, memory cap thấp hoặc yêu cầu consistency cực nghiêm ngặt.

## 36. ECS migration: tính chi phí di chuyển archetype, không chỉ chi phí update field

Trong ECS, update một giá trị `Position.x` có thể chỉ ghi một ô ở cột. Nhưng **thêm/bớt component** có thể chuyển một entity từ archetype/chunk này sang archetype/chunk khác:

~~~text
Archetype A: Position, Velocity
        |
        | add Health
        v
Archetype B: Position, Velocity, Health
~~~

Phải tính:

1. Copy/move các component chung.
2. Cấp phát/chọn slot ở chunk mới.
3. Cập nhật ID → chunk/row.
4. Swap-remove ở chunk cũ.
5. Invalidate iterators/handles tùy quy tắc engine.
6. Cập nhật membership của những system/query cache liên quan.
7. Công bố version mới hoặc flush command buffer ở ranh giới phù hợp.

### Một lựa chọn khác: trạng thái active là dữ liệu, không là archetype

Nếu `active` thay đổi nhiều lần mỗi frame, chuyển entity qua lại giữa hai archetypes có thể đắt hơn việc giữ **một cột boolean/mask** rồi filter trong kernel.

Giải pháp khác là một **active-ID index** riêng; nhưng index cũng cần đồng bộ theo mutation. Đo:

- Số lần active toggles/frame.
- Bytes copied do structural migration.
- Query scan rows/chunks saved.
- Branch misses, cache/bandwidth và frame time.
- Index update latency và peak memory.

**Không có quy tắc “bỏ nhánh thì luôn nhanh”**. Structural changes và locality là hai mặt của cùng bài toán.

## 37. Schema evolution: field mới buộc cập nhật bao nhiêu bản?

Giả sử cần thêm `accelerationX`:

~~~text
Canonical v1: {id, x, vx, active}
Canonical v2: {id, x, vx, ax, active}

Movement SoA:
  old: ids, x, vx, active
  new: ids, x, vx, ax, active
~~~

Nếu field mới thực sự dùng trong kernel, ít nhất cần:

- Định nghĩa hợp đồng kiểu, đơn vị và giá trị mặc định/missing.
- Cập nhật validation và adapter.
- Cập nhật buildSnapshot và incremental delta mapping.
- Cập nhật các tests semantic equality.
- Quyết định file/schema migration và version.
- Tính memory thêm `N × bytes(ax)` (payload) cùng overhead.

Nếu field mới **không phục vụ movement**, bản SoA không nhất thiết phải lưu nó. **Projection hẹp** là một cách giảm chi phí schema evolution: derived view chỉ chứa những field có lý do tồn tại.

### Đừng phát tán field mới qua mọi cache “cho tiện”

Mỗi nơi được thêm field sẽ mang **thêm write path, invalidation dependency, serialization và khả năng drift**. Một nguyên tắc kiểm soát trùng lặp:

> **Không thêm một field vào derived representation nếu không nêu được consumer, tần suất sử dụng và lợi ích so với lấy nó từ nguồn.**

## 38. Consistency khi có hai bước cập nhật thất bại

Một lỗi đặc biệt khó:

~~~text
Domain transaction v500: thành công
Mirror update v500: ghi x thành công
Mirror update v500: ghi active thất bại
Mirror đánh dấu v500: ???
~~~

**Không được** đơn giản đánh dấu `lastApplied=500` vì sẽ khiến reader nghĩ view đã đồng bộ. Nhưng **chỉ giữ `lastApplied=499` cũng chưa khôi phục giá trị x đã bị thay nửa chừng**.

Các chiến lược có thể dùng:

1. **Private staging copy:** áp toàn bộ event vào bản chưa công bố; nếu fail, bỏ staging và rebuild/retry.
2. **Transactional storage:** áp thay đổi nhiều cột/row trong một transaction có rollback.
3. **Write-ahead log + recovery protocol:** ghi ý định, replay/rollback sau crash theo thiết kế rõ.
4. **Rebuild from authority:** bỏ mirror và tạo lại từ canonical snapshot.
5. **Saga/compensating actions:** trong workflow nhiều hệ độc lập, nếu semantics hỗ trợ; không đồng nghĩa rollback atomic.

**Dữ liệu có cùng version number không tự chứng minh mọi field đã được commit**. Version chỉ có ý nghĩa khi write protocol định nghĩa và thực thi đúng thời điểm chuyển version.

## 39. Chuyển đổi dần: từ một biểu diễn sang một biểu diễn khác

Một migration rủi ro thấp nên đi qua các giai đoạn có thể dừng/rollback:

~~~mermaid
flowchart TD
    A["Baseline và hợp đồng hiện tại"] --> B["Định nghĩa schema/identity độc lập"]
    B --> C["Xây adapter + reference tests"]
    C --> D["Tạo derived view bằng backfill/snapshot"]
    D --> E["Shadow reads, diff theo ID"]
    E --> F{"Correctness và cost gates PASS?"}
    F -->|Không| G["Sửa/rollback, vẫn dùng source cũ"]
    G --> D
    F -->|Có| H["Canary read traffic sang đường mới"]
    H --> I["Tăng traffic, giám sát stale/latency"]
    I --> J["Cutover ownership/API"]
    J --> K["Thu hồi bản sao và đường ghi thừa"]
~~~

### Giai đoạn 1 — Chốt semantic contract

Trước khi thêm SoA:

- Tập ID hợp lệ, tình huống trùng ID và stable identity.
- Dữ liệu nào là bắt buộc, data unit và precision.
- Ordering/tie-break trong kết quả.
- Mutation boundaries, session consistency và audit behavior.
- Validation của nguồn dữ liệu và authorization.

Hợp đồng phải tồn tại **độc lập với layout**, để cả AoS và SoA đều có thể được kiểm thử.

### Giai đoạn 2 — Adapter thuần, chưa cutover

Viết:

~~~text
toColumns(canonical snapshot) -> SoA
toSemanticRows(SoA) -> values theo stable ID
referenceKernel(canonical) -> expected
optimizedKernel(SoA) -> actual
~~~

Chạy golden tests, property-based random mutations và round-trip. Đây là giai đoạn phát hiện mất ID, implicit conversion từ float64 sang float32 và lỗi xử lý tail/batch.

### Giai đoạn 3 — Backfill và bắt kịp changes

Nếu canonical state tiếp tục bị mutate trong lúc dựng B:

1. Ghi nhận một snapshot/log position có nghĩa.
2. Backfill dữ liệu đến vị trí đó.
3. Áp các events sau vị trí với ordering phù hợp.
4. Khi view đã bắt kịp tới version mong muốn, đánh dấu eligible for read.

**Không bỏ qua khoảng mutation giữa lúc quét xong và lúc bắt đầu nhận events.** Đây là lỗi kinh điển của migration live.

### Giai đoạn 4 — Shadow reads và diff

Trong pha shadow:

- Đường cũ vẫn phục vụ kết quả chính.
- Đường mới xử lý **cùng snapshot/operation** nhưng chưa quyết định output công khai.
- So kết quả theo ID, số hàng, giá trị và thứ tự cần thiết.
- Ghi mismatch với version, seed/workload ID và loại lỗi; tránh ghi PII/secret vào log.

**Không so hai kết quả ở hai thời điểm khác nhau rồi mặc định mismatch là bug.** Nếu hai đường đọc snapshot/version khác nhau, phép so đã không công bằng.

### Giai đoạn 5 — Canary và cutover

Cho một tỷ lệ traffic nhỏ dùng đường mới, theo dõi:

- Error/mismatch rate và stale-read rate.
- Latency p50/p95/p99, throughput và deadline misses.
- Allocations, GC và peak RSS.
- Backfill/rebuild count, queue lag và write amplification.
- Tải lên database và volume network.

Giữ **feature flag và đường rollback** trong một khoảng phù hợp. Chỉ sau khi ổn định mới loại đường ghi/đọc cũ.

### Giai đoạn 6 — Xóa duplication thật sự

Đây thường là bước bị quên. Nhóm đã migrate read sang SoA nhưng vẫn giữ AoS copy, cả hai index và hai change log “đề phòng”. Nếu không còn consumer và rollback window đã kết thúc, **thu hồi bản cũ, đóng đường cập nhật và giảm retention** theo quy trình an toàn.

Kết quả migration không chỉ là **SoA chạy được**, mà là **hệ có một kiến trúc ownership rõ ràng, không còn những bản sao vô chủ**.

## 40. Observability: cần đo những gì khi chạy hai biểu diễn?

Các metric phải có **định nghĩa, đơn vị và nhãn phiên bản**. Đừng chỉ báo “đồng bộ thành công” vì queue hết message; mirror có thể vẫn sai ID.

| Nhóm | Metric đề xuất | Mục đích |
| --- | --- | --- |
| **Version/lag** | `sourceVersion`, `appliedVersion`, `versionGap`. | Biết mirror đã bắt kịp chưa. |
| **Độ trễ** | `ageOfOldestUnappliedChange`, p95 sync delay. | SLA staleness; phát hiện backlog. |
| **Rebuild** | `viewBuildCount`, `viewBuildMs`, `readsPerBuild`. | Tìm rebuild lặp không đáng tiền. |
| **Delta** | `eventsApplied`, `duplicateEvents`, `sequenceGaps`. | Kiểm tra ordering/dedup. |
| **Mutation** | Upsert, remove, structural migrations/s, changed fields. | Hiểu write amplification thực. |
| **Correctness** | `shadowMismatchRate`, missing/extra IDs, checksum/diff theo ID. | Phát hiện drift dữ liệu. |
| **Read path** | AoS vs SoA p50/p95/p99, scans/s. | Xác minh read benefit. |
| **Memory** | Source bytes, derived payload, backing buffer capacity, RSS peak. | Theo dõi duplication và snapshot retention. |
| **Queue** | Depth theo item **và byte**, retry, dead-letter, backpressure. | Tránh OOM khi consumer chậm. |
| **Rollout** | Canary traffic %, errors, rollback count. | An toàn khi cutover. |

### Có version gap = 0 nghĩa là dữ liệu chắc chắn đúng?

Không. Ví dụ một event có sequence 100 đã được ghi checkpoint nhưng consumer quên cập nhật `vx`. `lastApplied=sourceVersion=100`, nhưng mirror vẫn sai.

Do đó cần cả:

1. **Lag metrics** cho tiến độ.
2. **Invariant checks** cho cấu trúc dữ liệu.
3. **Reconciliation/differential checks** cho ngữ nghĩa.

Với tập lớn, full diff mọi frame có thể đắt. Có thể dùng **sampling hoặc periodic full reconciliation** và công bố khả năng bỏ sót, không gọi sample checksum là bằng chứng tuyệt đối không có drift.

## 41. Backpressure và giới hạn bộ nhớ của change queue

Một publisher có thể tạo 100.000 events/s trong khi consumer chỉ áp được 60.000 events/s. Backlog tăng trung bình khoảng **40.000 events/s** trong khoảng mất cân bằng, trước khi có cơ chế điều tiết.

Nếu mỗi event chiếm trung bình 200 byte payload:

\[
B_{\text{queue growth}}
\approx40{,}000\times200
=8{,}000{,}000\ \text{byte/s}
\]

trong mô hình payload, **chưa tính object/queue metadata, retries, serialization và allocator**.

Chỉ sau một phút, backlog payload có thể tăng khoảng **480 MB** nếu tốc độ không thay đổi và không có cap/spill. Đây là ví dụ cho thấy “delta sync ít byte hơn full rebuild” vẫn có thể làm hệ mất ổn định nếu **không quản lý lag và giới hạn queue**.

### Các cách xử lý đúng theo hợp đồng

- **Backpressure:** làm chậm producer khi consumer không theo kịp, nếu đường dữ liệu cho phép.
- **Durable bounded queue + spill:** buffer có giới hạn trong RAM, đưa phần dư sang storage có quản lý.
- **Coalescing theo key:** gộp nhiều `setPosition(id,x)` thành giá trị mới nhất, **chỉ khi** những event trung gian không có ý nghĩa phải giữ.
- **Batch apply:** giảm overhead xử lý event từng cái, nhưng vẫn giữ ordering/transaction boundary.
- **Rebuild from snapshot:** bỏ backlog đã không còn hữu ích khi đủ điều kiện và có log position đúng.
- **Scale consumers/partition:** song song theo key/partition khi giao thức ordering cho phép.

**Không coalesce tùy tiện** những event như `Withdraw`, `Increment`, `AuditLog` hoặc `Damage`: thứ tự và từng lần xuất hiện có thể có nghĩa nghiệp vụ. Chỉ những update dạng **last-write-wins theo một key được đặc tả** mới có thể gộp theo cách tương ứng.

## 42. Dữ liệu nhạy cảm: mỗi biểu diễn thêm là thêm nơi phải bảo vệ

Một bản sao dữ liệu có thể phát sinh chi phí không thể hiện trong microbenchmark:

- Dữ liệu cá nhân từ primary DB sang cache/search index.
- Backup/replica giữ dữ liệu đã được xóa ở nguồn.
- Log event chứa field nhạy cảm ở dạng thô.
- Snapshot debug bị upload ra hệ không có cùng access policy.
- Quyền truy cập của service đọc view rộng hơn quyền được cấp ở nguồn.

### Nguyên tắc giảm bản sao không cần thiết

1. **Projection tối thiểu:** read model chỉ chứa field consumer thực sự dùng.
2. **Enforce authorization ở nơi có thẩm quyền:** đừng coi việc bỏ một field khỏi response là đủ.
3. **Retention và deletion propagation:** định nghĩa cách xóa/ẩn dữ liệu trong cache, index, log và backup theo chính sách áp dụng.
4. **Encryption/access controls:** bảo vệ cả dữ liệu nguồn lẫn bản dẫn xuất thích hợp.
5. **Audit/versioned schema:** có bằng chứng một event đã áp và dữ liệu đã được xóa ở read model trong phạm vi cam kết.

**Tránh lưu trùng** không chỉ giúp RAM và hiệu năng; nó còn **giảm số nơi phải vận hành, đồng bộ, phân quyền và xử lý vòng đời dữ liệu**.

## 43. Tính chi phí khấu hao và memory peak trước khi quyết định

Giả sử một SoA cần 40 MB payload, mỗi rebuild có thể giữ đồng thời **hai bản SoA** vì readers cần snapshot cũ. Nguồn hiện có 300 MB RSS, nhưng `40 MB` không phải tổng chi phí mới:

~~~text
Source runtime:            300 MB (RSS đã đo; không chỉ payload)
New SoA payload:            40 MB
Old SoA during rebuild:     40 MB
Indices/queues/metadata:    ? MB
Runtime/fragmentation:      ? MB
Peak under concurrent reads ? MB
~~~

Không cộng một số RSS đã bao gồm nhiều vùng memory với các payload estimates rồi khẳng định RSS cuối chính xác. Bài toán cần **đo high-water RSS/heap/external trên cùng workload** và đối chiếu với ngân sách container/device.

### Chi phí khấu hao qua nhiều lần đọc

Nếu build mất 20 ms, một lần đọc AoS mất 5 ms và một lần đọc SoA mất 2 ms, với `K` lần đọc:

\[
T_{\text{AoS}}=5K,\qquad
T_{\text{SoA}}=20+2K.
\]

SoA có lợi về thời gian khi:

\[
20+2K<5K
\Rightarrow K>\frac{20}{3}\approx6.67.
\]

Tức cần **ít nhất 7 lần đọc** trong mô hình, **nếu không có mutation/maintenance và cùng điều kiện đo**. Nếu rebuild mỗi frame dù chỉ có hai lượt đọc, phương án cache **không đạt hòa vốn** theo giả định này.

Thêm memory budget:

~~~text
Time gate:     savedTime > build + sync overhead.
Memory gate:   measured peak <= allowed peak.
Correctness:   semantic mismatch = 0 trong test scope.
Staleness:     view lag <= agreed SLA.
Operations:    recovery/rebuild/rollback có thể vận hành.
~~~

Không một “speedup 3× ở kernel” nào tự thông qua năm điều kiện trên.

## 44. Bài tập vận dụng

### Bài tập 1 — Chọn nguồn chuẩn

Ứng dụng giữ `Map<id,Entity>` và một SoA. Cả renderer lẫn physics đều có setter ghi trực tiếp lên bản mà mình sử dụng. Khi cùng ID có `x=5` trong Map và `x=8` trong SoA, API nào nên thắng?

**Định hướng:** Không thể trả lời từ layout; phải có **authority/conflict contract**. Thiết kế đơn giản là một mutation API cho canonical state; derived SoA không được quyền quyết định state theo một đường ghi độc lập.

### Bài tập 2 — Tính payload hai bản

Một triệu entity dùng `128 byte/entity` ở canonical object layout (giả định profile). SoA thêm ID uint32, vị trí x/y float32 và vận tốc vx/vy float32.

**Đáp án:** SoA payload mỗi entity `4+4×4=20 byte`, tổng **20 MB** (decimal). Source ước tính **128 MB**. Hai bản cơ sở **148 MB** trước index/queue/allocator/GC và snapshot cũ; **không được gọi đây là peak RSS**.

### Bài tập 3 — Hòa vốn

AoS đọc một lần mất 9 ms, SoA 4 ms; rebuild SoA mất 30 ms, sync thêm 10 ms trong cửa sổ. Cần bao nhiêu lượt đọc để SoA thắng theo mô hình?

**Đáp án:**

\[
K(9-4)>30+10
\Rightarrow5K>40
\Rightarrow K>8.
\]

Cần **ít nhất 9 lượt đọc**; với 8 lượt là hòa vốn về thời gian theo mô hình.

### Bài tập 4 — Mutation làm giảm số lượt reuse

Một cache được đọc 100 lần/phút nhưng bị invalidated sau **mỗi hai lần đọc**. Có được coi mỗi build khấu hao qua 100 reads không?

**Đáp án:** Không. Số lượt dùng mỗi build khoảng 2; phải tính **số lần rebuild thực** và phân bố `readsPerVersion`. Một ngưỡng hòa vốn tính cho K=100 sẽ gây kết luận sai.

### Bài tập 5 — No-op update

Một command gọi `setPosition(id=7, x=3)` dù x hiện đã bằng 3. Vì sao có thể tránh rebuild? Khi nào không được coi command là no-op?

**Định hướng:** Nếu hợp đồng chỉ về state và không có side effects bắt buộc, nội dung không đổi thì không cần tăng version. Nhưng nếu command cần audit/log hoặc trigger nghiệp vụ, bỏ hoàn toàn command có thể thay semantics.

### Bài tập 6 — Snapshot stale có phải bug?

Reader A giữ snapshot v10, writer tạo v11 và reader B bắt đầu đọc v11. Reader A hoàn tất query bằng v10.

**Đáp án:** Có thể **đúng** nếu hợp đồng cho phép snapshot consistency và reader A không trộn version. Nếu API cam kết mỗi read phải thấy v11 ngay sau commit, cần giao thức khác; không thể kết luận chỉ từ sự tồn tại của hai version.

### Bài tập 7 — Swap-remove

Danh sách dense có `[id=5,id=8,id=13]`. Xóa id 8 bằng swap-remove. Hãy chỉ ra các cấu trúc cần sửa.

**Đáp án:** Chuyển **mọi component columns** của id 13 về row 1, cập nhật `rowById(13)=1`, xóa row cuối và mapping id 8. Nếu hệ có generation/query membership/handles phụ thuộc row thì cũng phải cập nhật theo hợp đồng.

### Bài tập 8 — Có thể bỏ ID khỏi bản SoA không?

Một nhóm nói “SoA chỉ cần x và vx, row index đã là ID nên bỏ cột ID để tiết kiệm 4 byte/entity”.

**Định hướng:** Chỉ đúng nếu có một mapping ổn định khác bảo đảm identity và API không cần persistent ID tại đó. Nếu sort/compact/swap-remove làm row index đổi, giả định này sai; chi phí sửa mapping/correctness có thể lớn hơn 4 byte tiết kiệm.

### Bài tập 9 — Delta vs rebuild

Một snapshot 1 triệu entity, 200 entity đổi vị trí mỗi frame. Đồng bộ delta có chắc nhanh hơn rebuild không?

**Đáp án:** Không chắc. Nó có thể giảm byte copy nhưng thêm hash lookup/random writes và index updates. Đo `T_patch(U)`, `T_rebuild(N)`, tỷ lệ structural changes, fragmentation và quyền truy cập.

### Bài tập 10 — Sequence gap

Mirror đã áp event v20, rồi nhận v22. Có nên cập nhật `appliedVersion=22` vì “chỉ thiếu một event”?

**Đáp án:** Không. Có thể thiếu một mutation quan trọng ở v21. Phải chờ/replay/rebuild hoặc dùng một protocol cho phép xử lý phân vùng và chứng minh completeness riêng.

### Bài tập 11 — Duplicate delivery

Consumer nhận lại `IncrementBalance(id, +10)` có cùng event ID. Có thể áp hai lần không?

**Đáp án:** Không nếu nghiệp vụ quy định **một hiệu ứng cho một event**. Cần idempotency/dedup hoặc transactional checkpoint; không nên coalesce như last-write-wins.

### Bài tập 12 — Partial update

Một mirror có ba cột và ghi cột x thành công nhưng cập nhật active thất bại; version chưa tăng. Reader có thể tiếp tục đọc mirror hiện tại không?

**Đáp án:** Không nếu mirror đã bị mutate nửa chừng và reader cần state nhất quán. Cần rollback, staging copy/atomic publication, transaction hoặc rebuild từ source.

### Bài tập 13 — Một version counter cho mọi field

Movement SoA chỉ chứa x/vx nhưng canonical thường đổi tên/metadata. Có nên luôn rebuild SoA sau mọi thay đổi tên?

**Định hướng:** Đúng về tính an toàn nhưng có thể lãng phí. Có thể dùng version theo dependency của field, song phải bảo đảm mọi thay đổi ảnh hưởng movement đều tăng đúng version.

### Bài tập 14 — End-to-end thay vì chỉ kernel

AoS kernel 10 ms/tick; SoA kernel 3 ms/tick nhưng pack data mỗi tick mất 9 ms. Một tick không reuse SoA. Lựa chọn nhanh hơn về thời gian đơn thuần?

**Đáp án:** AoS **10 ms** so với SoA **12 ms**; SoA kernel nhanh hơn nhưng toàn tick chậm hơn, chưa tính GC/copy output.

### Bài tập 15 — Dùng zero-copy view

Một API trả `smallView = hugeArray.subarray(0, 10)` rồi giữ `smallView` trong cache. Vì sao memory peak có thể không nhỏ?

**Định hướng:** View chia sẻ backing buffer nên giữ sống toàn bộ `hugeArray`. Đo retained memory, cân nhắc copy 10 phần tử nếu view sống dài hơn nguồn.

### Bài tập 16 — Schema migration

Thêm trường `temperature` chỉ dành cho display. Có cần thêm nó vào movement SoA không?

**Đáp án:** Không nếu kernel movement không dùng; giữ projection hẹp giảm memory, invalidation và migration work. Nếu về sau consumer thật sự cần, có thể mở rộng có kiểm soát.

### Bài tập 17 — Backfill live

Indexer đang backfill snapshot S trong khi DB phát event updates. Điều gì xảy ra nếu indexer chỉ bắt đầu nghe events **sau** khi backfill xong mà không có log position?

**Định hướng:** Có thể bỏ những mutation commit trong thời gian backfill. Cần giao thức snapshot+log position/CDC barrier, catch-up và reconciliation.

### Bài tập 18 — Shadow compare lệch version

Đường cũ trả vị trí theo v10, đường mới trả theo v11. Diff theo ID xuất hiện. Có kết luận candidate sai ngay được không?

**Đáp án:** Chưa. Hai kết quả từ hai snapshot khác nhau. So cùng version hoặc dùng consistency contract/correlation rõ.

### Bài tập 19 — Delta queue tăng vô hạn

Producer 80.000 events/s, consumer 50.000 events/s. Mỗi event trung bình 150 byte payload. Nếu kéo dài 60 giây và không có backpressure/spill, backlog payload tăng khoảng bao nhiêu?

**Đáp án:**

\[
(80{,}000-50{,}000)\times150\times60
=270{,}000{,}000\text{ byte}
\]

tức khoảng **270 MB decimal payload**, chưa tính metadata, retries và GC. Cần giới hạn queue hoặc thay chiến lược sync.

### Bài tập 20 — Xóa duplication sau cutover

Một migration đã đưa toàn bộ reads sang SoA ổn định, nhưng vẫn tạo/cập nhật AoS projection đầy đủ dù không có consumer. Bước tối ưu cuối là gì?

**Định hướng:** Kiểm chứng đường rollback/retention đã hết hiệu lực, inventory người sử dụng rồi **ngừng dựng/cập nhật projection vô dụng**. Giữ durable schema độc lập và theo dõi memory/latency sau khi xóa.

### Bài tập 21 — Phân biệt mutable source với immutable snapshot

Một writer sửa `snapshot.x[0]` sau khi snapshot đã phát cho ba worker readers. Có thể tiếp tục gọi nó là immutable snapshot không?

**Đáp án:** Không. Cần thay bằng new snapshot, phân quyền single-writer, chuyển ownership hoặc cơ chế synchronization tương ứng; `Readonly` của TypeScript **không chặn runtime mutation** của TypedArray.

### Bài tập 22 — Thiết kế thí nghiệm toàn diện

Bạn cần quyết định giữ AoS và SoA đồng thời cho một simulation có 200.000 entity, 10 lượt quét/frame và 2.000 mutation/frame.

Hãy lập ma trận so sánh:

1. Chỉ AoS.
2. Chuyển SoA một lần mỗi frame.
3. Lazy cache, rebuild khi có mutation.
4. Delta sync theo batch.
5. SoA canonical, AoS facade on-demand.

**Định hướng:** Ghi thời gian build/update/read, memory peak, p95 frame time, bytes copied, version lag, số snapshot sống, correctness theo ID, số structural changes và độ phức tạp vận hành. Chọn phương án **đạt đồng thời correctness, consistency, memory và latency gates**, không chỉ kernel nhanh nhất.

## 45. Checklist trước khi giữ hai biểu diễn trong production

1. **Cùng dữ liệu nghiệp vụ?** Hai dạng đang diễn đạt state nào và những trường nào không được phép mất?
2. **Nguồn chuẩn là gì?** Chỉ rõ authority và cách xử lý nếu hai bản lệch.
3. **Có cần hai bản sống đồng thời không?** Có thể dùng projection on demand, facade hoặc một layout canonical?
4. **Dữ liệu dẫn xuất có thể tái tạo không?** Có snapshot/log đủ tin cậy và versioned schema độc lập?
5. **Ai được quyền ghi?** Có mutation API duy nhất và cơ chế publish nhất quán?
6. **Định danh có ổn định không?** ID, generation, row index và handle có bị nhầm?
7. **Mọi cột cùng số hàng/row mapping?** Có invariant sau sort, swap-remove và chunk migration?
8. **Consistency contract là gì?** Strong, snapshot, eventual hay bounded staleness; có read-your-writes?
9. **Version được tăng khi nào?** Chỉ sau commit hoàn chỉnh hay giữa chừng?
10. **Lazy invalidation có đúng dependencies không?** Field không liên quan có gây rebuild thừa?
11. **Delta log có đủ và đúng thứ tự không?** Có sequence gap, duplicate, replay và idempotency policy?
12. **Failure giữa update được xử lý thế nào?** Transaction, staging copy, rollback hay rebuild?
13. **Rebuild có cần bao nhiêu buffer đồng thời?** Old/new snapshots, queue và reader retention có làm vượt peak budget?
14. **Read/write costs đã được đo chưa?** `T_read,A`, `T_read,B`, `T_build`, `T_patch` và số lượt reuse thực?
15. **Có đo structural changes không?** Copy bytes, chunk moves, mapping updates và fragmentation?
16. **Có đo end-to-end không?** Đừng chỉ lấy speedup của kernel SoA/SIMD.
17. **Đã thử các tỉ lệ mutation chưa?** 0%, ít, vừa, gần toàn bộ cùng hot-key patterns?
18. **Có giới hạn queue và lag không?** Backpressure, coalescing đúng semantics và recovery khi log hết?
19. **Có test semantic equality theo ID không?** Không chỉ một tổng hoặc một checksum yếu.
20. **Có kiểm tra số học không?** Overflow, float32/float64, ordering và tolerance được công bố?
21. **Có migration có thể rollback không?** Backfill, shadow read cùng version, canary, cutover?
22. **Có metrics drift và freshness không?** Lag, mismatch, missing IDs, rebuild count và allocations?
23. **Bản sao có tuân quyền truy cập và retention không?** Search index, log, backup và cache chứa những field nào?
24. **Có kế hoạch xóa bản sao không cần thiết không?** Sau cutover, ai bảo đảm tắt updater, cache và index cũ?

### Quy tắc ra quyết định

Một derived view **nên được giữ** khi nó có consumer rõ ràng, cải thiện đáng kể một workload quan trọng, có chi phí memory/update chấp nhận được và có thể kiểm tra/phục hồi đúng theo consistency contract.

Một derived view **nên được loại bỏ hoặc làm tạm thời** khi rất ít được đọc, dễ tính lại, tốn đồng bộ đáng kể, thường xuyên stale hoặc không có chủ sở hữu vận hành.

Một derived view **chưa đủ điều kiện cutover** khi chưa chứng minh được tính tương đương theo ID, chưa biết peak RAM hoặc chưa có cách xử lý partial update, replay và rollback.

## 46. Tổng kết

- **Hai biểu diễn cùng state không tự đem lại lợi ích.** AoS, SoA, ECS chunk, cache, read model hoặc search index chỉ đáng duy trì khi giải một nhu cầu đọc cụ thể tốt hơn chi phí tạo/đồng bộ của chúng.
- **Chọn source of truth trước khi tối ưu layout.** Mutation có một đường có thẩm quyền; view khác là bản dẫn xuất có thể tạo lại và có consistency contract.
- **Đếm toàn bộ chi phí:** read kernel, rebuild/conversion, incremental updates, index mapping, structural changes, queue, memory peak, snapshot retention, GC và vận hành recovery.
- **Công thức hòa vốn là điểm bắt đầu, không là câu trả lời cuối:** số lượt read giữa các lần invalidation và phân bố mutation quyết định một cache có đáng tiền không.
- **Đồng bộ đúng cần version và publication protocol:** một số nguyên `version`, một mutex hoặc một hàng event không tự chứng minh hai cột/nguồn đã cập nhật atomically và đúng thứ tự.
- **Không nhầm row index với persistent ID.** Sort, compaction và swap-remove đổi vị trí vật lý; kết quả phải được so và lưu theo danh tính có ý nghĩa.
- **Tránh lưu trùng bằng projection hẹp, lazy cache, streaming, views chia sẻ buffer hoặc một canonical layout**, nhưng luôn xem xét aliasing, memory retention và overhead lookup.
- **Delta sync tiết kiệm khi thay đổi ít** nhưng cần event ordering, idempotency, backpressure, checkpoint, error recovery và reconciliation; với thay đổi dày đặc, rebuild tuần tự đôi khi tốt hơn.
- **Migration phải có đường lui:** backfill đúng snapshot, shadow reads trên cùng version, canary, quan sát mismatch/latency/memory, rồi cutover có kiểm soát.
- **Bước cuối là xóa duplication vô dụng.** Một kiến trúc mới chỉ hoàn thành khi những bản sao và đường ghi không còn consumer được thu hồi an toàn.

**Câu hỏi chốt:** Trước khi quyết định giữ đồng thời AoS và SoA (hoặc DB và một read model), bạn có thể chứng minh **bản nào có thẩm quyền, mỗi thay đổi được đồng bộ thế nào, số lần đọc cần để hoàn vốn, đỉnh bộ nhớ bao nhiêu, reader có thể thấy phiên bản nào và khi nào bản sao cũ được xóa** hay không?






