# Thiết kế đường xử lý thường chạy từ mẫu truy cập thực tế

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đường xử lý thường chạy (hot path)** với luồng hiếm gặp, thao tác nền và đường xử lý bị chi phối bởi I/O; xác định hot path từ **dữ liệu đo** thay vì suy đoán.
2. Mô tả workload bằng **mẫu truy cập thực tế**: đọc toàn bộ, tra cứu theo khóa, cập nhật thưa, cập nhật dày, duyệt quan hệ, quét cột số, ghi giao dịch hoặc xử lý theo lô.
3. Xây dựng **ma trận thao tác × dữ liệu × tần suất × điều kiện đúng** để lựa chọn cấu trúc, bố cục, chỉ mục và ranh giới I/O.
4. Giải thích vì sao **tính cục bộ, số lượt quét, cấp phát, cache miss, truy cập gián tiếp và bandwidth** ảnh hưởng đến đường nóng, nhưng không phải là yếu tố quan trọng nhất với mọi use case.
5. Thiết kế một **động cơ giám sát cảm biến** bằng TypeScript: dữ liệu đầu vào có hợp đồng, ID index phục vụ cập nhật thưa, cột số phục vụ quét dày, và output được tách theo nhu cầu.
6. Giữ **bất biến, quyền sở hữu, phiên bản và xử lý lỗi nguyên khối trong phạm vi bộ nhớ** khi tối ưu; phân biệt điều đó với giao dịch cơ sở dữ liệu và nhất quán đa dịch vụ.
7. Đặt giả thuyết tối ưu có thể bác bỏ, xây phép đo công bằng, đánh giá **latency, throughput, peak RAM, allocation, GC và chi phí chuyển đổi** trước khi thay kiến trúc.

---

## 1. Thiết kế theo dữ liệu bắt đầu từ công việc chạy thật

Một hệ thống có thể chứa mô hình đối tượng rõ ràng nhưng vẫn chậm ở một tác vụ cụ thể. Ví dụ, nền tảng quản lý thiết bị có đối tượng `Sensor` với ID, nhiệt độ, ngưỡng cảnh báo, metadata, lịch sử và phương thức cập nhật. Màn hình chi tiết của một cảm biến có thể rất nhanh, trong khi công việc **quét một triệu cảm biến mỗi giây** lại tốn nhiều thời gian.

Nguyên nhân không nhất thiết nằm ở thuật toán nghiệp vụ: CPU có thể phải đọc qua hàng triệu tham chiếu, những thuộc tính không cần thiết, mảng tạm và dữ liệu rải rác trong heap. Ngược lại, nếu truy vấn chỉ cần một cảm biến theo ID, việc quét tuần tự một triệu giá trị chỉ để tránh truy cập ngẫu nhiên cũng là thiết kế sai.

Tư duy **Data-Oriented Programming (DOP)** tập trung vào **dữ liệu, hợp đồng, phép biến đổi và giảm trạng thái biến đổi ngầm**. **Data-Oriented Design (DOD)** bổ sung góc nhìn về **mẫu truy cập, bố trí trong bộ nhớ, locality và hiệu năng**. Hai góc nhìn bổ trợ nhau, nhưng không đồng nghĩa.

Câu hỏi trung tâm của bài:

> **Mỗi giây hệ thống làm thao tác gì nhiều nhất, thao tác đó chạm vào dữ liệu nào, theo thứ tự nào, dưới những ràng buộc đúng đắn nào?**

Từ câu trả lời, ta mới quyết định có nên dùng `Map`, `Set`, mảng object, typed array, SoA, adjacency index, chunk, ECS hay SIMD.

### 1.1. “Đường nóng” có thể nằm ở nhiều tầng

| Phạm vi | Ví dụ | Thứ cần đo |
|---|---|---|
| **Hot path của request** | API báo giá được gọi liên tục | p50/p95/p99, số request/s, DB/network wait |
| **Hot path CPU** | Vòng lặp tính trên hàng triệu giá trị | CPU time, instruction, cache/memory stalls |
| **Hot path cập nhật** | Một worker ghi hàng nghìn thay đổi/s | Contention, log/transaction, độ bền, retries |
| **Hot path bộ nhớ** | Dựng index/đối tượng tạm mỗi batch | Allocation, peak RAM, GC, retained heap |
| **Hot path trải nghiệm** | Mỗi frame xử lý chuyển động | Frame time, jitter, deadline |
| **Đường hiếm nhưng quan trọng** | Khôi phục sau lỗi hoặc xác minh thanh toán | Tính đúng, an toàn, recovery; không chỉ tần suất |

“Chạy nhiều” chưa tự động là “cần tối ưu trước”. Đường chỉ chạy một lần mỗi ngày vẫn có thể ảnh hưởng mục tiêu nếu nó mất hàng giờ hoặc chiếm hết RAM. **Ưu tiên phải kết hợp tần suất, chi phí, mức ảnh hưởng và ngân sách**.

### 1.2. Một ví dụ đối lập

Giả sử cùng dữ liệu catalog:

- **Tác vụ A:** tra một SKU trong 500.000 SKU. Nên xét database index hoặc `Map<sku, product>`.
- **Tác vụ B:** tính tổng số lượng tất cả sản phẩm. Nên xét projection, quét tuần tự, aggregation ở database hoặc theo lô.
- **Tác vụ C:** cập nhật 20 SKU mỗi phút. Nên xét cập nhật theo khóa và ghi có điều kiện; không rebuild toàn bộ read model mọi lần nếu chi phí quá lớn.
- **Tác vụ D:** xuất dữ liệu 10 triệu dòng. Nên xét streaming/chunking, backpressure và giới hạn bộ nhớ.

Không có một bố cục dữ liệu duy nhất tối ưu cho tất cả bốn tác vụ. Thiết kế tốt nhận diện **đường sử dụng chi phối** và làm rõ nơi nào nên có **projection riêng**.

## 2. Định nghĩa workload bằng mẫu truy cập, không bằng tên lớp

Một schema `Product` hay `Sensor` nói **dữ liệu có những trường gì**. Nhưng nó không cho biết:

- Cần đọc **tất cả hay chỉ một vài** bản ghi?
- Đọc những **trường nào** ở mỗi lần?
- Mỗi giây đọc, ghi và xóa bao nhiêu lần?
- Kết quả cần giữ thứ tự hay chỉ cần tổng hợp?
- Có cần snapshot ổn định trong lúc tính không?
- Nhiều worker có cùng sửa một vùng dữ liệu?
- Dữ liệu ở RAM, database, file hay một service khác?
- Có phải chờ I/O hoặc phụ thuộc bước trước?

### 2.1. Ma trận truy cập của hệ thống giám sát cảm biến

Giả sử có 200.000 cảm biến; mỗi cảm biến mang ID, nhiệt độ hiện tại, ngưỡng, trạng thái bật/tắt, tên hiển thị và thông tin lắp đặt.

| Thao tác | Dữ liệu cần | Tần suất giả định | Mẫu truy cập | Hợp đồng quan trọng |
|---|---|---|---|---|
| Quét trạng thái toàn hệ thống | `enabled`, `temperature`, `threshold` | 1 lần/giây | **Quét dày, tuần tự** | Không dùng dữ liệu nửa chừng, quy tắc so sánh rõ |
| Nhận 500 số đo mới | `sensorId`, `temperature` | Mỗi lô | **Cập nhật thưa theo khóa** | ID tồn tại, không trùng trong lô, không commit nửa lô |
| Xem một cảm biến | ID, nhiệt độ, ngưỡng, tên | Theo người dùng | **Tra cứu theo ID** | Có quyền, dữ liệu có phiên bản |
| Xuất danh sách cảnh báo | ID, nhiệt độ vượt ngưỡng | Khi cần | **Quét + tạo output chọn lọc** | Có limit, thứ tự ổn định nếu được yêu cầu |
| Sửa ngưỡng cảnh báo | ID, threshold | Hiếm | **Ghi theo khóa** | Phân quyền, audit, snapshot/version |
| Xuất lịch sử ba tháng | Thời gian, số đo, metadata | Không thường xuyên | **Truy vấn lớn/stream** | Giới hạn RAM, pagination, timezone |

*Tần suất trong bảng chỉ là ví dụ để học thiết kế*, không phải số đo của một hệ thống đã triển khai.

Quan sát chính: **không phải cứ có 200.000 cảm biến thì mọi API đều cần quét 200.000 object**. Đường quét mỗi giây nên đọc ba cột số/trạng thái; đường xem chi tiết theo ID nên tra trực tiếp; metadata lạnh không cần nằm trên đường quét.

### 2.2. Phân loại theo hành vi đọc và ghi

| Mẫu | Cấu trúc có thể phù hợp | Điều phải tính thêm |
|---|---|---|
| Read-mostly, quét toàn bộ | Mảng/typed array, SoA, chunk | Cache line, bandwidth, số lượt duyệt |
| Lookup-heavy theo khóa | Hash index, `Map`, database index | Chi phí dựng, miss, độ mới, memory |
| Write-heavy với ID | Mutable index có owner, transaction | Contention, atomicity, lost update |
| Nhiều phép biến đổi liên tiếp | Pipeline thuần, fusion khi cần | Các mảng trung gian, thứ tự phép tính |
| Streaming kích thước không biết trước | Iterator/stream, buffer giới hạn | Backpressure, checkpoint, lỗi từng bản ghi |
| Graph traversal | Adjacency list, CSR, visited | Pointer chasing, chu trình, thay đổi cạnh |
| Phần tử đọc theo điều kiện | Filter/index/projection | Selectivity; không quét dữ liệu không cần |
| Batch nhiều input chung policy | Snapshot + phép tính theo lô | Consistency, batch wait, peak RAM |

Không nên chọn một cấu trúc chỉ vì **Big-O của một thao tác đơn lẻ**. Phải tính toàn chuỗi: **đọc nguồn → xây bố cục → xử lý nhiều lần → ghi kết quả → giải phóng**.

## 3. Nhận diện hot path từ số liệu: đo trước khi thiết kế lại

Một quy trình đáng tin cậy bắt đầu bằng **mục tiêu quan sát được**.

### 3.1. Đo end-to-end trước

Giả sử SLA nội bộ yêu cầu p95 của API dưới 150 ms. Dữ liệu tracing ví dụ:

```text
HTTP request (ví dụ minh họa, không phải kết quả đo thực)
  auth + routing             4 ms
  database queries          95 ms
  transform in memory        8 ms
  serialization              3 ms
  queue/scheduling          12 ms
  other                      5 ms
  total                    127 ms
```

Nếu phần tính trong RAM chỉ mất 8 ms, tối ưu nó xuống 4 ms không thể loại bỏ phần lớn 95 ms chờ database. Khi đó **query, index, batch fetch hoặc transaction scope** có thể là ưu tiên tốt hơn việc chuyển sang SoA.

Không cộng các thành phần như vậy vào p95 ở hệ thống thật nếu từng con số là p95 riêng của một span: **p95 của tổng không bằng tổng các p95 của thành phần**. Bảng minh họa một request cụ thể. Muốn xem p95 end-to-end phải đo phân bố của **toàn bộ request**.

### 3.2. Tần suất × chi phí × độ quan trọng

Một công đoạn chiếm 10% thời gian của request nhưng được gọi 20.000 lần/s có thể tiêu thụ nhiều CPU. Một công đoạn chiếm 70% thời gian nhưng chạy một lần/ngày có thể ít ảnh hưởng tổng tài nguyên; tuy nhiên vẫn quan trọng nếu có deadline.

Dùng bảng ưu tiên:

| Công đoạn | Tần suất | Chi phí mỗi lượt | Mức ảnh hưởng | Hành động |
|---|---|---|---|---|
| Quét trạng thái cảm biến | Cao | Trung bình | CPU/frame deadline | Profile vòng quét, layout |
| Tra một ID | Trung bình | Nhỏ nếu có index | API latency | Đảm bảo index đúng và snapshot |
| Rebuild toàn bộ index sau mỗi event | Rất cao nếu thiết kế sai | Lớn | CPU + allocation | Đổi chiến lược cập nhật |
| Xuất lịch sử | Thấp | Rất lớn | Peak RAM, timeout | Streaming, pagination |
| Kiểm tra quyền | Mọi request | Nhỏ/trung bình | Bảo mật | Không bỏ để tăng tốc |

**Không loại bỏ kiểm tra bảo mật, dữ liệu, tràn số hay transaction chỉ vì chúng xuất hiện trên hot path**. Tối ưu cách thực hiện mà vẫn giữ hợp đồng.

### 3.3. Dùng mẫu tải đại diện

Các dữ liệu phải ghi nhận:

- Tổng số record \(N\), số record được đọc mỗi tác vụ \(K\).
- Số request/s và tỷ lệ đọc/ghi.
- Phân bố hit/miss của lookup.
- Kích thước batch, số trường thực sự dùng.
- Tần suất thay đổi schema/policy.
- Số worker và mức tranh chấp.
- Phân bố payload, bản ghi lớn bất thường và kích thước đầu ra.
- Mức độ yêu cầu kết quả mới nhất hay chấp nhận eventual consistency.
- CPU, heap/RSS, GC, số lần query, bytes truyền, p50/p95/p99.

Dữ liệu test 10 phần tử có thể không phản ánh hệ thống 10 triệu phần tử. Nhưng cũng không nên tạo dữ liệu quá lớn chỉ để chứng minh một kỹ thuật phức tạp.

## 4. Chọn đường xử lý dựa trên các bước thực tế

Một use case có thể chia thành:

```mermaid
flowchart LR
    I["Input / event"] --> V["Validate contract"]
    V --> D["Read required snapshot"]
    D --> P["Pure/owned processing"]
    P --> O["Output / decision"]
    O --> S["Persist / publish nếu cần"]
```

Mỗi giai đoạn có loại chi phí khác nhau:

| Giai đoạn | Bottleneck tiềm năng | Câu hỏi cải thiện |
|---|---|---|
| Nhận dữ liệu | Decode/parse, network, queue | Payload quá lớn? Có backpressure? |
| Kiểm tra | Parser, validation, allocation | Có kiểm tra thừa? Có bỏ qua rủi ro? |
| Nạp dữ liệu | DB round-trip, join, cache miss | Đọc đúng trường, batch fetch, snapshot? |
| Xử lý CPU | Cache, branch, allocation | Có quét thừa? Có thể SoA/fusion? |
| Tạo kết quả | DTO lớn, serialization, sort | Có thể phân trang, giới hạn, chỉ trả phần cần? |
| Ghi/tác động | Transaction, lock, version conflict | Có atomicity, retry và idempotency? |

**Thiết kế đường nóng không đồng nghĩa gom hết code vào một hàm lớn.** Ranh giới hợp đồng vẫn có thể tách nhỏ, compiler/runtime có thể tối ưu lời gọi trong nhiều trường hợp. Nếu profiler chứng minh call overhead đáng kể, tối ưu có chủ đích và giữ unit test.

### 4.1. Loại bỏ dữ liệu không dùng trước khi đổi thuật toán

Một truy vấn database lấy 30 trường cho mỗi bản ghi nhưng tính toán chỉ cần ba trường đang làm tăng I/O, decode, RAM và cache footprint.

Cải thiện có thể đơn giản là **projection**: chọn ba trường cần ở nguồn, truyền vào một kiểu dữ liệu chuyên dùng cho phép xử lý. Đây thường là một bước nhỏ, dễ kiểm chứng và vẫn theo đúng hợp đồng.

### 4.2. Tách “hot data” và “cold data”

Ví dụ một cảm biến:

```text
Đường quét nóng mỗi giây:
  temperatureC[], thresholdC[], enabled[]

Thông tin lạnh chỉ dùng khi cần:
  idToIndex, sensorIds[], displayNameById, installationInfoById
```

Một phần dữ liệu có thể được biểu diễn **nhiều cách nhìn** để phục vụ nhiều access pattern, nhưng phải định nghĩa **nguồn sự thật** và chiến lược đồng bộ/index. Không cho hai bản sao mutable cập nhật độc lập không có giao thức.

## 5. Tại sao locality và bố trí bộ nhớ quan trọng trên đường quét?

CPU không chỉ xử lý các phép toán; nó phải đưa dữ liệu qua **cache L1/L2/LLC và DRAM**. Các tầng có dung lượng, độ trễ và băng thông khác nhau. Một vòng lặp đọc liên tục có thể tận dụng **spatial locality** và hardware prefetch tốt hơn một chuỗi pointer chasing.

### 5.1. Cache line và dữ liệu liên tiếp

Giả định cache line 64 byte, một cột `Float64Array` chứa phần tử 8 byte:

\[
64/8 = 8\text{ phần tử trên một vùng 64 byte}.
\]

Khi đọc liên tiếp, một cache line đã được tải có thể phục vụ nhiều phần tử kề nhau. Nhưng đây **không phải bảo đảm cache hit**; còn phụ thuộc cache state, alignment, kích thước working set và prefetcher. Không gán con số latency/cache-miss cụ thể nếu chưa đo trên CPU thật.

### 5.2. Quét dày và tra cứu thưa là hai trường hợp khác nhau

- **Quét dày:** cần gần như toàn bộ \(N\) phần tử. Mảng số liên tục có thể có lợi, vì lượng dữ liệu cần đọc có tính quy luật.
- **Tra cứu thưa:** chỉ cần \(K\) bản ghi với \(K \ll N\). `Map` hoặc database index có thể tiết kiệm hơn rất nhiều dù địa chỉ không liên tục.
- **Cập nhật thưa:** chỉ vài bản ghi thay đổi. Copy toàn bộ mảng mỗi lần có thể lãng phí.
- **Cập nhật dày:** đa số phần tử thay đổi mỗi lượt. Duyệt tuần tự và mutation trong vùng có owner có thể hữu ích.

Không nên “tối ưu locality” bằng cách **đọc hàng triệu phần tử không liên quan**.

### 5.3. AoS và SoA

**Array of Structures (AoS)** là các bản ghi:

```typescript
type SensorAoS = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
  displayName: string;
}>;

const sensorRows: ReadonlyArray<SensorAoS> = [
  { id: "S-1", temperatureC: 31, thresholdC: 35,
    enabled: true, displayName: "Khu A" },
  { id: "S-2", temperatureC: 40, thresholdC: 38,
    enabled: true, displayName: "Khu B" }
];
```

Với JavaScript, `Array<object>` **không bảo đảm** object được xếp liền nhau như struct C/C++. Các trường có thể là dữ liệu trong object hoặc tham chiếu đến vùng khác, do runtime quyết định.

**Structure of Arrays (SoA)** giữ các trường thành cột:

```typescript
type SensorColumns = Readonly<{
  ids: ReadonlyArray<string>;
  temperaturesC: Float64Array;
  thresholdsC: Float64Array;
  enabled: Uint8Array;
}>;

const sensorColumns: SensorColumns = {
  ids: ["S-1", "S-2"],
  temperaturesC: new Float64Array([31, 40]),
  thresholdsC: new Float64Array([35, 38]),
  enabled: new Uint8Array([1, 1])
};
```

Vòng quét nóng cần `temperaturesC`, `thresholdsC` và `enabled`. Nó **không phải đọc `displayName` hoặc tra `Map` với từng cảm biến**. `ids` chỉ cần cho chi tiết hoặc khi phát sinh cảnh báo.

**Đánh đổi:** SoA đòi hỏi các cột cùng chiều dài và cùng ý nghĩa index; thao tác xóa/chèn/reorder phải cập nhật mọi cột. Phần phép xử lý thuần và quyền sở hữu của buffer cần tường minh.

## 6. Từ workload đến thiết kế: hai đường nóng khác nhau

Ví dụ chính: một hệ thống giám sát nhiệt độ có:

- \(N\) cảm biến đã biết, mỗi cảm biến có ID duy nhất.
- Mỗi giây nhận một batch giá trị mới cho **một phần nhỏ** cảm biến.
- Mỗi giây quét trạng thái toàn hệ thống để đếm cảm biến vượt ngưỡng.
- Thỉnh thoảng cần tra ID và xuất tối đa vài trăm cảnh báo.

Đường dữ liệu:

```mermaid
flowchart TD
    A["Input sensor definitions<br/>unknown"] --> B["Runtime validation"]
    B --> C["Dense snapshot<br/>idToIndex + các cột số"]
    D["Reading batch<br/>unknown"] --> E["Validate entire batch"]
    E --> F["Map ID -> index<br/>stage updates"]
    F --> G["Commit batch<br/>exclusive owner"]
    C --> G
    G --> H["Hot scan<br/>sequential columns"]
    H --> I["Aggregate metrics<br/>ít object tạm"]
    G --> J["Cold path<br/>lookup ID / list alerts"]
```

**Vì sao chọn tổ hợp này?**

- ID và index dày đặc giải quyết **cập nhật thưa** bằng `Map`.
- Cột số/byte giải quyết **quét dày** bằng vòng lặp.
- Metadata lạnh không làm tăng footprint của đường quét.
- Batch validation bảo đảm không có lô sai được áp dụng một nửa trong phạm vi chủ sở hữu đơn.
- Kết quả quét là thống kê gọn, còn danh sách object cảnh báo được tạo **khi thực sự cần**.

Không có hệ thống I/O, phân quyền hay cơ sở dữ liệu nào được cài trong ví dụ. Chúng sẽ được đặt ở ranh giới application/repository.

## 7. Ví dụ TypeScript hoàn chỉnh: hợp đồng cho engine cảm biến

Các khối mã TypeScript ở mục 7–10 được thiết kế để đặt **theo thứ tự trong cùng một file**. Những ví dụ ngắn ở mục khác chỉ mang tính minh họa.

### 7.1. Kiểu dữ liệu theo từng giai đoạn

```typescript
type SensorDefinition = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
}>;

type SensorReading = Readonly<{
  id: string;
  temperatureC: number;
}>;

type SensorStatus = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
  isAlert: boolean;
  version: number;
}>;

type SensorMetrics = Readonly<{
  version: number;
  sensorCount: number;
  enabledCount: number;
  alertCount: number;
  sumTemperatureC: number;
  maxExcessC: number;
}>;

type SensorAlert = Readonly<{
  id: string;
  temperatureC: number;
  thresholdC: number;
  excessC: number;
}>;

type EngineErrorCode =
  | "INVALID_SHAPE"
  | "INVALID_ID"
  | "INVALID_TEMPERATURE"
  | "INVALID_THRESHOLD"
  | "INVALID_LIMIT"
  | "DUPLICATE_SENSOR"
  | "DUPLICATE_READING"
  | "UNKNOWN_SENSOR"
  | "TOO_MANY_ITEMS"
  | "VERSION_OVERFLOW";

type EngineError = Readonly<{
  code: EngineErrorCode;
  path: string;
  message: string;
}>;

type EngineResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: EngineError }>;

function success<T>(value: T): EngineResult<T> {
  return { ok: true, value };
}

function failure<T = never>(
  code: EngineErrorCode,
  path: string,
  message: string
): EngineResult<T> {
  return { ok: false, error: { code, path, message } };
}
```

Định nghĩa này phân biệt **lỗi hợp đồng** khỏi giá trị thành công, để caller không vô tình dùng một giá trị sai. Trong hệ thống thật, lỗi mạng, transaction conflict và bug cần kênh xử lý vận hành thích hợp, không tự động gộp thành lỗi người dùng.

### 7.2. Chuẩn hóa và kiểm tra tại ranh giới

```typescript
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validSensorId(value: unknown): value is string {
  return typeof value === "string" &&
    value.trim() === value &&
    value.length >= 1 &&
    value.length <= 100;
}

function validTemperatureC(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isFinite(value) &&
    value >= -100 &&
    value <= 300;
}

function validThresholdC(value: unknown): value is number {
  return validTemperatureC(value);
}

function parseSensorDefinitions(
  raw: unknown
): EngineResult<ReadonlyArray<SensorDefinition>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE", "$",
      "Danh sách cảm biến phải là mảng."
    );
  }
  if (raw.length > 1_000_000) {
    return failure(
      "TOO_MANY_ITEMS", "$",
      "Vượt giới hạn một triệu cảm biến."
    );
  }

  const seen = new Set<string>();
  const definitions: SensorDefinition[] = [];

  for (let i = 0; i < raw.length; i++) {
    const item: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(item) || typeof item.enabled !== "boolean") {
      return failure(
        "INVALID_SHAPE", path,
        "Cảm biến phải có enabled dạng boolean."
      );
    }
    if (!validSensorId(item.id)) {
      return failure(
        "INVALID_ID", path + ".id",
        "ID không hợp lệ hoặc chưa chuẩn hóa."
      );
    }
    if (!validTemperatureC(item.temperatureC)) {
      return failure(
        "INVALID_TEMPERATURE", path + ".temperatureC",
        "Nhiệt độ ngoài miền cho phép."
      );
    }
    if (!validThresholdC(item.thresholdC)) {
      return failure(
        "INVALID_THRESHOLD", path + ".thresholdC",
        "Ngưỡng không hợp lệ."
      );
    }
    if (seen.has(item.id)) {
      return failure(
        "DUPLICATE_SENSOR", path + ".id",
        "ID cảm biến phải duy nhất."
      );
    }
    seen.add(item.id);

    definitions.push({
      id: item.id,
      temperatureC: item.temperatureC,
      thresholdC: item.thresholdC,
      enabled: item.enabled
    });
  }

  return success(definitions);
}
```

Miền nhiệt độ từ −100 đến 300 °C và giới hạn một triệu cảm biến **chỉ là hợp đồng minh họa**. Hệ thống thực phải đặt giới hạn dựa trên loại cảm biến, dữ liệu vật lý, khối lượng yêu cầu và tài nguyên sẵn có.

Một adapter nhận JSON cần giới hạn **bytes, số record, độ sâu và thời gian parse**, không chờ tới lúc đã cấp phát payload cực lớn mới áp dụng mọi giới hạn.

### 7.3. Parse lô cập nhật độc lập

```typescript
function parseSensorReadings(
  raw: unknown
): EngineResult<ReadonlyArray<SensorReading>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE", "$",
      "Lô readings phải là mảng."
    );
  }
  if (raw.length > 100_000) {
    return failure(
      "TOO_MANY_ITEMS", "$",
      "Lô cập nhật vượt giới hạn."
    );
  }

  const readings: SensorReading[] = [];
  const seen = new Set<string>();

  for (let i = 0; i < raw.length; i++) {
    const entry: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(entry)) {
      return failure(
        "INVALID_SHAPE", path,
        "Mỗi reading phải là object."
      );
    }
    if (!validSensorId(entry.id)) {
      return failure(
        "INVALID_ID", path + ".id",
        "ID cảm biến không hợp lệ."
      );
    }
    if (!validTemperatureC(entry.temperatureC)) {
      return failure(
        "INVALID_TEMPERATURE", path + ".temperatureC",
        "Số đo không hợp lệ."
      );
    }
    if (seen.has(entry.id)) {
      return failure(
        "DUPLICATE_READING", path + ".id",
        "Một cảm biến chỉ có một số đo mỗi lô."
      );
    }
    seen.add(entry.id);

    readings.push({
      id: entry.id,
      temperatureC: entry.temperatureC
    });
  }

  return success(readings);
}
```

Tại sao lỗi khi một ID lặp lại? Vì ví dụ quy định **mỗi cảm biến chỉ được cập nhật một lần trong một lô**. Một hệ thống khác có thể chấp nhận nhiều lần và dùng *last write wins* theo timestamp, nhưng phải nêu rõ đồng hồ, thứ tự và xử lý dữ liệu đến muộn. Không được âm thầm chọn một kết quả chỉ vì `Map.set` ghi đè được.

## 8. Engine: index theo ID cho đường cập nhật thưa, cột số cho đường quét dày

### 8.1. Vùng sở hữu dữ liệu

Ta dùng một đối tượng sở hữu nội bộ các mảng và không trả trực tiếp typed array qua API đọc. Với TypeScript/JavaScript hỗ trợ class private fields, dùng dấu `#` để tăng bảo vệ ở runtime.

```typescript
class SensorEngine {
  readonly #ids: ReadonlyArray<string>;
  readonly #indexById: Map<string, number>;
  readonly #temperaturesC: Float64Array;
  readonly #thresholdsC: Float64Array;
  readonly #enabled: Uint8Array;
  #version = 0;

  private constructor(rows: ReadonlyArray<SensorDefinition>) {
    this.#ids = rows.map(row => row.id);
    this.#indexById = new Map<string, number>();
    this.#temperaturesC = new Float64Array(rows.length);
    this.#thresholdsC = new Float64Array(rows.length);
    this.#enabled = new Uint8Array(rows.length);

    for (let i = 0; i < rows.length; i++) {
      const row = rows[i];
      this.#indexById.set(row.id, i);
      this.#temperaturesC[i] = row.temperatureC;
      this.#thresholdsC[i] = row.thresholdC;
      this.#enabled[i] = row.enabled ? 1 : 0;
    }
  }

  static create(raw: unknown): EngineResult<SensorEngine> {
    const parsed = parseSensorDefinitions(raw);
    if (!parsed.ok) {
      return { ok: false, error: parsed.error };
    }
    return success(new SensorEngine(parsed.value));
  }

  get version(): number {
    return this.#version;
  }

  get size(): number {
    return this.#ids.length;
  }

  getById(id: string): EngineResult<SensorStatus> {
    if (!validSensorId(id)) {
      return failure(
        "INVALID_ID", "id",
        "ID không hợp lệ."
      );
    }

    const index = this.#indexById.get(id);
    if (index === undefined) {
      return failure(
        "UNKNOWN_SENSOR", "id",
        "Không tìm thấy cảm biến."
      );
    }

    const temperatureC = this.#temperaturesC[index];
    const thresholdC = this.#thresholdsC[index];
    const enabled = this.#enabled[index] === 1;

    return success({
      id,
      temperatureC,
      thresholdC,
      enabled,
      isAlert: enabled && temperatureC > thresholdC,
      version: this.#version
    });
  }

  applyReadings(raw: unknown): EngineResult<number> {
    const parsed = parseSensorReadings(raw);
    if (!parsed.ok) {
      return { ok: false, error: parsed.error };
    }

    if (parsed.value.length === 0) {
      return success(this.#version);
    }
    if (this.#version >= Number.MAX_SAFE_INTEGER) {
      return failure(
        "VERSION_OVERFLOW", "version",
        "Không thể tăng version."
      );
    }

    // Giai đoạn 1: xác nhận TOÀN BỘ ID trước khi ghi.
    const changes: Array<{
      index: number;
      temperatureC: number;
    }> = [];

    for (let i = 0; i < parsed.value.length; i++) {
      const reading = parsed.value[i];
      const index = this.#indexById.get(reading.id);

      if (index === undefined) {
        return failure(
          "UNKNOWN_SENSOR", "$[" + i + "].id",
          "Lô cập nhật chứa cảm biến không tồn tại."
        );
      }

      changes.push({
        index,
        temperatureC: reading.temperatureC
      });
    }

    // Giai đoạn 2: commit trong một owner đồng bộ.
    for (const change of changes) {
      this.#temperaturesC[change.index] = change.temperatureC;
    }

    this.#version++;
    return success(this.#version);
  }

  scanMetrics(): SensorMetrics {
    let enabledCount = 0;
    let alertCount = 0;
    let sumTemperatureC = 0;
    let maxExcessC = 0;

    // Hot path: không cần lookup Map và không đọc ID từng vòng.
    for (let i = 0; i < this.#temperaturesC.length; i++) {
      if (this.#enabled[i] === 0) continue;

      enabledCount++;
      const temperatureC = this.#temperaturesC[i];
      const thresholdC = this.#thresholdsC[i];
      sumTemperatureC += temperatureC;

      if (temperatureC > thresholdC) {
        alertCount++;
        maxExcessC = Math.max(
          maxExcessC,
          temperatureC - thresholdC
        );
      }
    }

    return {
      version: this.#version,
      sensorCount: this.#ids.length,
      enabledCount,
      alertCount,
      sumTemperatureC,
      maxExcessC
    };
  }

  listAlerts(maxItems: number): EngineResult<ReadonlyArray<SensorAlert>> {
    if (!Number.isSafeInteger(maxItems) || maxItems < 0) {
      return failure(
        "INVALID_LIMIT", "maxItems",
        "Giới hạn phải là số nguyên không âm."
      );
    }

    const alerts: SensorAlert[] = [];

    for (
      let i = 0;
      i < this.#temperaturesC.length && alerts.length < maxItems;
      i++
    ) {
      if (this.#enabled[i] === 0) continue;

      const temperatureC = this.#temperaturesC[i];
      const thresholdC = this.#thresholdsC[i];

      if (temperatureC > thresholdC) {
        alerts.push({
          id: this.#ids[i],
          temperatureC,
          thresholdC,
          excessC: temperatureC - thresholdC
        });
      }
    }

    return success(alerts);
  }
}
```

**Một class có biến mutable không mâu thuẫn với thiết kế data-oriented** khi trách nhiệm của nó là **sở hữu và bảo vệ vùng dữ liệu**, còn các đường đọc/ghi và hợp đồng vẫn tường minh. Không bắt buộc mọi hệ thống DOP phải dùng class hay không dùng class.

Ở đây `Map` lưu ID → index để tra thưa. `Float64Array` và `Uint8Array` lưu các trường được quét, giảm số object trung gian. Việc dùng `#private` giúp không để caller đọc trực tiếp buffer và vô tình sửa nó.

### 8.2. Vì sao commit chia hai giai đoạn?

Trong `applyReadings`:

1. Parse và kiểm tra toàn bộ kiểu/số đo/trùng ID.
2. Tra tất cả ID, chuẩn bị danh sách `{index, temperatureC}`.
3. Chỉ khi không lỗi mới sửa vùng nhiệt độ.
4. Tăng version **một lần** cho một lô không rỗng thành công.

Nếu lô chứa một ID không tồn tại ở phần tử cuối, **không có phần tử nào được ghi**. Đây là một dạng **all-or-nothing ở mức thao tác đồng bộ trong một owner**; không phải bảo đảm giao dịch database.

Giả định của code:

- Một chủ sở hữu duy nhất gọi các phương thức đồng bộ; không dùng chung buffer qua `SharedArrayBuffer` với writer khác.
- Không có callback từ vòng commit khiến trạng thái dở dang bị quan sát.
- Mảng đã được cấp phát và kiểm tra trước khi commit.
- Version không vượt giới hạn số nguyên an toàn.
- Chính sách dữ liệu cho phép nhận những readings này khi có quyền truy cập.

Nếu cần đồng thời đa luồng hoặc nhiều process, phải thiết kế hàng đợi command, lock/atomic, version/CAS hoặc giao dịch ở **ranh giới ghi** thích hợp.

### 8.3. Vì sao không tạo danh sách cảnh báo trong `scanMetrics`?

Đường quét mỗi giây chỉ cần **số lượng** và một vài chỉ số. Nếu tạo một object `{id, temperature, threshold}` cho mỗi cảm biến vượt ngưỡng trong mọi lượt, có thể tăng cấp phát và gây áp lực GC. `scanMetrics` chỉ tính số liệu gọn.

`listAlerts` là đường riêng, chỉ được gọi khi cần danh sách. Đây là một ví dụ **thiết kế theo tần suất sử dụng và output thật**, không phải cắt bỏ tính năng.

### 8.4. Tại sao vẫn quét qua tất cả cảm biến?

Mục tiêu nghiệp vụ giả định là đánh giá **tất cả** cảm biến đang bật mỗi giây. Vì vậy quét qua `enabled`, `temperature`, `threshold` có ý nghĩa.

Nếu thực tế chỉ vài nhiệt độ thay đổi và chỉ cần duy trì **số lượng cảnh báo hiện tại**, có thể cập nhật **incremental alert count** theo batch thay vì full scan. Khi đó phải bảo vệ bất biến trước/sau cập nhật, xử lý thay đổi ngưỡng, bật/tắt, mất event và cách rebuild số liệu. **Không chọn full scan chỉ vì nó cache-friendly** nếu bài toán cho phép thuật toán \(O(K)\) thay \(O(N)\).

## 9. Chạy thử engine và kiểm tra đầu ra

### 9.1. Dữ liệu minh họa

```typescript
const initialSensors: unknown = [
  {
    id: "S-1",
    temperatureC: 25,
    thresholdC: 35,
    enabled: true
  },
  {
    id: "S-2",
    temperatureC: 39,
    thresholdC: 38,
    enabled: true
  },
  {
    id: "S-3",
    temperatureC: 41,
    thresholdC: 40,
    enabled: false
  }
];

const created = SensorEngine.create(initialSensors);

if (created.ok) {
  const engine = created.value;

  const before = engine.scanMetrics();
  console.log(before.alertCount); // 1: chỉ S-2 đang bật và vượt ngưỡng

  const update = engine.applyReadings([
    { id: "S-1", temperatureC: 37 },
    { id: "S-2", temperatureC: 36 }
  ]);

  if (update.ok) {
    const after = engine.scanMetrics();

    console.log(after.version);    // 1
    console.log(after.enabledCount); // 2
    console.log(after.alertCount);  // 1: S-1
    console.log(after.maxExcessC);  // 2

    const selected = engine.getById("S-1");
    console.log(selected);

    const alerts = engine.listAlerts(10);
    console.log(alerts);
  }
}
```

Lưu ý: `S-3` có nhiệt độ vượt ngưỡng nhưng `enabled=false` nên **không được tính**. Quy tắc so sánh dùng dấu `>`, nên nhiệt độ **bằng ngưỡng** không tạo cảnh báo. Đây là quyết định hợp đồng, không phải chi tiết tối ưu có thể đổi tùy ý.

### 9.2. Lỗi ở cuối batch không tạo cập nhật một phần

```typescript
const example = SensorEngine.create(initialSensors);

if (example.ok) {
  const engine = example.value;
  const versionBefore = engine.version;
  const statusBefore = engine.getById("S-1");

  const result = engine.applyReadings([
    { id: "S-1", temperatureC: 55 },
    { id: "NOT-EXISTS", temperatureC: 30 }
  ]);

  console.log(result.ok); // false
  console.log(engine.version === versionBefore); // true

  const statusAfter = engine.getById("S-1");

  if (statusBefore.ok && statusAfter.ok) {
    console.log(
      statusBefore.value.temperatureC ===
      statusAfter.value.temperatureC
    ); // true
  }
}
```

Đây là một kiểm thử quan trọng vì **tính đúng của batch** quan trọng hơn việc có một vòng lặp rất nhanh nhưng ghi nửa chừng khi gặp lỗi.

### 9.3. Định nghĩa thời điểm và phiên bản

Mỗi batch được áp dụng theo thứ tự caller gọi. Phiên bản của engine **không tự xác minh** thứ tự thời gian từ thiết bị thật: event có thể đến trễ, lặp hoặc sai đồng hồ.

Một hệ thống thực cần thêm các hợp đồng, chẳng hạn:

- `observedAt`: thời điểm được đo.
- `receivedAt`: thời điểm nhận vào.
- `sourceSequence`: thứ tự theo thiết bị hoặc partition.
- `batchId`: khóa idempotency.
- Chính sách bỏ hoặc giữ bản ghi đến muộn.
- Nguồn dữ liệu chuẩn để khôi phục sau process restart.

Chúng được đặt trong tầng adapter/use case và/hoặc mở rộng mô hình khi có yêu cầu, **không tự xuất hiện chỉ vì đã dùng SoA**.

## 10. Tách tác động I/O khỏi đường tính toán

Để tạo phiên bản dùng thật, một lớp điều phối có thể nhận các command, kiểm tra quyền, nạp policy/snapshot, gọi engine rồi lưu hoặc công bố kết quả:

```mermaid
sequenceDiagram
    participant A as Input adapter
    participant U as Application use case
    participant R as Storage / event stream
    participant E as SensorEngine
    A->>U: Batch + actor + context
    U->>U: Auth, payload limit, idempotency
    U->>R: Đọc version/snapshot khi cần
    R-->>U: Dữ liệu đã kiểm tra
    U->>E: applyReadings(batch)
    E-->>U: Result<newVersion>
    U->>R: Persist/publish theo giao dịch phù hợp
    R-->>U: Acknowledge hoặc conflict
    U-->>A: Kết quả
```

Đây là **sơ đồ ý tưởng**, chưa phải thiết kế bảo đảm dữ liệu bền vững. Nếu `applyReadings` đã sửa RAM rồi `Persist` thất bại, có thể có **lệch giữa RAM và database**. Hệ thống cần chọn một thứ tự/kiến trúc nhất quán:

- **Store-first với kết quả chuyển trạng thái thuần:** tính trạng thái kế tiếp, commit vào storage rồi công bố snapshot mới.
- **Event log là nguồn sự thật:** ghi event bền vững theo idempotency trước, worker áp dụng các event theo offset có thể replay.
- **State engine sở hữu dữ liệu chuẩn:** xử lý command tuần tự, có snapshot/journal và quy trình recovery rõ ràng.
- **Outbox/transaction** nếu cần liên kết ghi database và phát sự kiện.

Không coi “commit trong một vòng for đồng bộ” là giao dịch phân tán.

### 10.1. Kết quả đọc có thể stale

Nếu nhiều request đọc các snapshot khác nhau, `version` giúp nhận diện dữ liệu đang được sử dụng. Một API có thể trả cả `version`/`asOf` để client hiểu độ mới, hoặc yêu cầu kiểm tra lại trước khi ghi lệnh mới.

Khi có nhiều worker/process, `Map` và typed array cục bộ **không tự đồng bộ**. Giải quyết việc đó ở ranh giới sở hữu dữ liệu, không bằng cách đổi bố cục đơn thuần.

## 11. Tính chi phí: index + scan + batch so với object graph

Đặt:

- \(N\): số cảm biến.
- \(K\): số readings cập nhật trong một lô.
- \(Q\): số lượt quét thống kê.
- \(R\): số lượt tra một ID.
- \(A\): số cảnh báo thật sự được xuất.

Với thiết kế ví dụ:

| Công việc | Độ phức tạp kỳ vọng | Lưu ý |
|---|---|---|
| Parse và xây cột/index | \(O(N)\) | Cấp phát buffer và Map; kiểm tra dữ liệu |
| Cập nhật batch | \(O(K)\) | Tra ID kỳ vọng gần \(O(1)\) mỗi reading; không copy toàn bộ cột |
| Quét thống kê một lượt | \(O(N)\) | Đọc cột số/byte liên tục, không tra ID |
| Tra một cảm biến | Kỳ vọng gần \(O(1)\) | Qua Map ID → index; còn chi phí hash/memory |
| Liệt kê tối đa \(L\) cảnh báo | Tối đa \(O(N)\) | Có thể dừng sớm khi đủ kết quả |
| Bộ nhớ payload cột nóng | Khoảng \(17N\) byte | 8B nhiệt độ + 8B ngưỡng + 1B enabled, chưa tính metadata |

**\(17N\) byte chỉ là payload các typed array**. Với \(N=200.000\), payload ba cột là khoảng \(3,4\) MB thập phân. Chưa kể `ids`, các chuỗi ID, `Map`, array header, builder, event batch, output, snapshot cũ và runtime/GC.

### 11.1. Hash lookup không miễn phí

`Map.get` có thể phải băm/so sánh khóa, truy cập bucket/entry rồi lấy index. Nó phù hợp khi phải tra **một số bản ghi thưa**, nhưng không cần gọi `Map.get` trong mọi bước của phép quét mà index đã là `0..N-1`.

Bằng cách tách hai đường, ta giữ lợi ích **random lookup** mà không bắt mỗi phần tử trong **full scan** phải đi qua một phép hash.

### 11.2. Dựng index chỉ một lần hay mọi request?

Nếu một service xây `Map` của 200.000 cảm biến **cho mỗi request**, chi phí dựng có thể lớn hơn nhiều so với phép đọc cần thực hiện. Với snapshot ổn định, hãy tái sử dụng index theo vòng đời hợp lý và có chính sách cập nhật/rebuild.

Không lưu index trong RAM mãi mà quên độ mới, thay đổi quyền truy cập và nguồn dữ liệu chuẩn.

### 11.3. Khi nào mô hình object hợp lý hơn?

- Chỉ có vài chục cảm biến và xử lý hiếm.
- Phần lớn request cần mọi thuộc tính của **một** cảm biến.
- Dữ liệu luôn thay đổi schema và việc duy trì các cột riêng làm code quá phức tạp.
- Profiler cho thấy bottleneck nằm ở DB/network, không phải vòng lặp object.
- Cập nhật thêm/xóa cảm biến diễn ra rất thường xuyên và phải sửa mọi cột dày đặc, gây overhead lớn.

Hãy giữ mô hình đơn giản nếu lợi ích từ SoA chưa được đo hoặc không đáng công bảo trì.

## 12. Thay đổi yêu cầu có thể đổi cấu trúc tối ưu

Một thiết kế có thể đúng hôm nay nhưng không tối ưu sau khi workload đổi.

### 12.1. Trường hợp chỉ vài cảm biến thay đổi mỗi giây

Nếu hệ thống thực sự chỉ cần **đếm cảnh báo hiện tại**, không cần quét nhiệt độ mỗi giây, có thể duy trì trạng thái cảnh báo của từng cảm biến và một biến đếm:

```text
apply reading for sensor i:
  before = oldTemp[i] > threshold[i] and enabled[i]
  after  = newTemp > threshold[i] and enabled[i]
  if before != after:
      alertCount += after ? 1 : -1
  temp[i] = newTemp
```

Đây là cập nhật incremental với chi phí liên quan \(K\) chứ không phải \(N\). Nhưng nó có thêm **bất biến stateful**, đòi hỏi bảo vệ thay đổi ngưỡng/enable, cập nhật lặp, replay và snapshot consistency.

Không nên đổi sang incremental nếu pipeline còn cần các metric khác (trung bình, max excess, histogram) mà không có cơ chế cập nhật đúng tương ứng.

### 12.2. Trường hợp phần lớn cảm biến thay đổi mỗi tick

Nếu \(K\approx N\) trong mỗi lượt, một danh sách event đã mang **dense index** theo thứ tự hợp lệ có thể giảm overhead Map lookup. Hoặc reader/writer có thể đi qua các cột tuần tự, cập nhật theo chunk.

Nhưng không được tự gán index từ client nếu index không ổn định qua phiên bản; cần mapping ID/slot generation để tránh ghi nhầm cảm biến.

### 12.3. Trường hợp query ít nhưng xuất báo cáo lớn

Khi chỉ vài lần mỗi ngày xuất cảnh báo kèm metadata cho hàng triệu bản ghi, hãy cân nhắc **streaming, pagination, projection và output limit**. Tránh tạo một mảng vài triệu DTO chỉ để serialize một lần.

### 12.4. Trường hợp cần giữ nhiều snapshot

Mutation tại chỗ trong engine chưa đủ nếu reader giữ snapshot cũ trong thời gian dài. Có thể dùng:

- Tạo một bản sao đầu ra mới ở ranh giới phiên bản.
- Copy-on-write theo chunk.
- Double buffering có quản lý vòng đời.
- Append-only event log với read model tái tạo được.

Các lựa chọn đó tăng **bộ nhớ, copy work hoặc quản lý phiên bản**. Phải đo tổng chi phí; “bất biến” không phải yêu cầu copy cả cột triệu phần tử cho mỗi reading đơn lẻ.

## 13. Những kỹ thuật thiết kế từ mẫu truy cập

| Kỹ thuật | Khi đáng thử | Rủi ro/điều kiện |
|---|---|---|
| **Projection** | Đường xử lý chỉ dùng vài trường | Cần hợp đồng dữ liệu và tránh thiếu thông tin nghiệp vụ |
| **ID → index Map** | Cập nhật/tra thưa theo ID | Chi phí dựng, khóa trùng, độ mới index |
| **Sequential scan** | Cần hầu hết phần tử | Có thể lãng phí nếu chỉ cần ít bản ghi |
| **SoA / typed array** | Quét các trường số lớn | Cùng chiều dài, precision, mapping, ownership |
| **Fusion** | Nhiều lượt `filter/map/reduce` tạo mảng tạm | Không đảo phép xử lý phụ thuộc; test tương đương |
| **Chunking / tiling** | Tập dữ liệu lớn, cần reuse | Chọn chunk size, overflow, queue wait |
| **Batch I/O** | Nhiều lookup qua DB/network | Timeout, giới hạn query, ordering, lỗi từng phần |
| **Memo/index cache** | Kết quả dùng lại nhiều lần | Invalidation và stale data |
| **Incremental computation** | Chỉ ít phần tử thay đổi | Bất biến stateful phức tạp, cần replay/rebuild |
| **SIMD** | Phép toán số độc lập và vectorizable | Không tự xuất hiện; cần hỗ trợ runtime, precision |
| **ECS/archetype** | Nhiều entity/system quét component theo nhóm | Chi phí cấu trúc, component migration, lifecycle |
| **Parallel partition** | Khối công việc đủ lớn, độc lập | Data race, false sharing, NUMA, merge order |

Một kỹ thuật có lợi ở **CPU hot loop** không tự giải quyết **database-bound request**. Có thể cải thiện nhiều hơn bằng cách giảm N+1 query, đặt index ở database hay tránh JSON payload quá lớn.

## 14. Hot path và luật nghiệp vụ: tối ưu không được đổi nghĩa

Đường nóng có thể nhạy với những điều kiện nhỏ:

### 14.1. Thứ tự và nguyên tắc “first match”

Nếu một rule engine chọn **quy tắc đầu tiên phù hợp**, sắp xếp lại rules để tăng locality sẽ có thể thay đổi kết quả. Phải đổi hợp đồng hoặc dùng index bảo toàn ưu tiên nếu muốn tối ưu.

### 14.2. Sai số số thực

Tính tổng một triệu `Float64` có thể khác ở chữ số cuối nếu thay thứ tự cộng. Phép cộng floating-point không kết hợp tuyệt đối. Với sensor metrics có thể chấp nhận tolerance được định nghĩa; với tiền tệ nên dùng số nguyên đơn vị nhỏ hoặc decimal theo chính sách.

### 14.3. Fail-fast và thứ tự lỗi

Nếu pipeline trước đây trả **lỗi đầu tiên theo thứ tự input**, việc sắp xếp batch để truy cập liên tiếp có thể làm đổi mã lỗi đầu tiên. Nếu contract yêu cầu lỗi đầu tiên theo input, phải giữ index gốc hoặc gom lỗi rồi chọn theo thứ tự gốc.

### 14.4. Quyền truy cập

Không được dùng một index toàn hệ thống để trả dữ liệu cho người dùng nếu quyền truy cập áp dụng theo tenant/record. Có thể cần partition theo tenant hoặc kiểm tra authorization ở tầng adapter/use case trước khi trả.

### 14.5. Time-of-check/time-of-use

Kiểm tra `stock >= quantity` trên snapshot trong RAM rồi ghi đơn vào database không bảo đảm tồn kho vẫn đủ khi commit. Cần transaction, cập nhật có điều kiện, version/CAS hoặc cơ chế giữ kho thích hợp. SoA không thay thế consistency.

## 15. Tối ưu theo bằng chứng: giả thuyết trước, thay đổi sau

Một thay đổi thiết kế nên có cấu trúc:

1. **Quan sát:** đường CPU scan 200.000 cảm biến chiếm phần lớn thời gian mỗi tick.
2. **Giả thuyết:** object graph làm tăng cache miss/cấp phát, khi chỉ cần ba trường.
3. **Thí nghiệm:** giữ nguyên contract/đầu ra, so sánh AoS với SoA trên cùng dữ liệu và tần suất.
4. **Điều kiện thành công:** giảm CPU/frame time hoặc p95 trong phạm vi RAM, không tạo sai dữ liệu.
5. **Đo kết quả:** CPU time, allocation, peak RSS, cache metrics nếu có, build time và tổng latency.
6. **Quyết định:** giữ thay đổi nếu lợi ích thực xứng đáng với độ phức tạp bảo trì.

Nếu không thể nêu rõ điều kiện **thí nghiệm có thể bác bỏ giả thuyết**, đề xuất “hãy dùng SIMD vì nhanh” chưa đủ thuyết phục.

### 15.1. Amdahl: giới hạn tối ưu một phần

Một cách nghĩ đơn giản là định luật Amdahl. Nếu một phần chiếm tỷ lệ \(f\) thời gian trước tối ưu, và phần đó được tăng tốc \(s\) lần, tốc độ tăng tổng thể lý tưởng:

\[
S=\frac{1}{(1-f)+f/s}
\]

Ví dụ giả định một vòng quét chiếm **30%** thời gian đầu cuối và được tăng tốc **2 lần**:

\[
S=\frac{1}{0{,}7+0{,}3/2}
=\frac{1}{0{,}85}\approx1{,}176.
\]

Toàn bộ đường xử lý chỉ nhanh hơn lý tưởng khoảng **17,6%**, không phải 2 lần. Công thức giả định các phần khác không đổi; trong thực tế memory contention, batching và scheduling còn có thể làm kết quả khác.

### 15.2. Đừng tối ưu chỉ một giá trị trung bình

Với API, p50 có thể giảm nhưng p99 tăng do GC hoặc batch quá lớn. Với mô phỏng, throughput tăng nhưng frame jitter tăng. Với dịch vụ nhiều tenant, một tối ưu có thể gây **noisy neighbor**.

Một quyết định nên xét **ngân sách của toàn hệ thống**: CPU, memory, latency, throughput, consistency, vận hành và tính dễ sửa.

## 16. Benchmark có tính cả chi phí chuyển đổi bố cục

Đo riêng tốc độ vòng quét rất hữu ích, nhưng chưa đủ. Nếu phải chuyển từ object sang SoA **mỗi request**, chi phí chuyển đổi phải tính vào tổng.

### 16.1. So sánh hai phép quét cùng kết quả

Ví dụ benchmark khung này **độc lập** với class engine ở trên, dùng các dữ liệu đã kiểm tra:

```typescript
type SimpleSensor = Readonly<{
  temperatureC: number;
  thresholdC: number;
  enabled: boolean;
}>;

type SimpleColumns = Readonly<{
  temperatureC: Float64Array;
  thresholdC: Float64Array;
  enabled: Uint8Array;
}>;

function countAlertsAoS(
  sensors: ReadonlyArray<SimpleSensor>
): number {
  let count = 0;
  for (const sensor of sensors) {
    if (sensor.enabled &&
        sensor.temperatureC > sensor.thresholdC) {
      count++;
    }
  }
  return count;
}

function countAlertsSoA(
  sensors: SimpleColumns
): number {
  const n = sensors.temperatureC.length;
  if (
    sensors.thresholdC.length !== n ||
    sensors.enabled.length !== n
  ) {
    throw new Error("Các cột không cùng số phần tử");
  }

  let count = 0;
  for (let i = 0; i < n; i++) {
    if (sensors.enabled[i] === 1 &&
        sensors.temperatureC[i] > sensors.thresholdC[i]) {
      count++;
    }
  }
  return count;
}

function convertToColumns(
  rows: ReadonlyArray<SimpleSensor>
): SimpleColumns {
  const n = rows.length;
  const temperatureC = new Float64Array(n);
  const thresholdC = new Float64Array(n);
  const enabled = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    temperatureC[i] = rows[i].temperatureC;
    thresholdC[i] = rows[i].thresholdC;
    enabled[i] = rows[i].enabled ? 1 : 0;
  }

  return { temperatureC, thresholdC, enabled };
}
```

Hai hàm tính cùng **alert count** khi dữ liệu đã qua validation; không ngầm loại cảm biến hay thay quy tắc `>`. `convertToColumns` giả định input đã kiểm tra, nên phải gọi sau ranh giới validation của ứng dụng.

### 16.2. Đo đường sử dụng thật

```typescript
type Timing = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeMany(
  repetitions: number,
  run: () => number
): Timing {
  if (!Number.isSafeInteger(repetitions) ||
      repetitions <= 0) {
    throw new Error("repetitions không hợp lệ");
  }

  const start = performance.now();
  let checksum = 0;

  for (let i = 0; i < repetitions; i++) {
    checksum += run();
  }

  return {
    elapsedMs: performance.now() - start,
    checksum
  };
}

// Dữ liệu minh họa, không phải kết quả benchmark.
const sampleRows: ReadonlyArray<SimpleSensor> =
  Array.from({ length: 100_000 }, (_, i) => ({
    temperatureC: 20 + (i % 30),
    thresholdC: 40,
    enabled: i % 4 !== 0
  }));

const buildStart = performance.now();
const sampleColumns = convertToColumns(sampleRows);
const buildMs = performance.now() - buildStart;

const aos = timeMany(
  20, () => countAlertsAoS(sampleRows)
);
const soa = timeMany(
  20, () => countAlertsSoA(sampleColumns)
);

console.log({ buildMs, aos, soa });
console.log(aos.checksum === soa.checksum); // true
```

Không công bố bất kỳ **số đo hiệu năng giả** nào từ code này. Kết quả thay đổi theo JS engine, JIT, CPU, kích thước dữ liệu, GC, nhiệt độ máy và cách chạy.

**Chi phí phải báo riêng:**

- `buildMs`: chuyển từ object sang SoA.
- `aos.elapsedMs`: lặp truy vấn trên object.
- `soa.elapsedMs`: lặp truy vấn trên cột đã có.
- RAM cần để **giữ cả hai mô hình** trong quá trình chuyển.
- Nếu dữ liệu chỉ quét **một lần**, tổng SoA = build + scan; nếu quét nhiều lần, chi phí build được phân bổ.
- Nếu source vốn đã là cột số (file columnar, thiết bị, buffer), chi phí chuyển đổi có thể rất khác.

### 16.3. Thiết kế benchmark tin cậy

- Warm-up JIT các phiên bản tương tự.
- Chạy nhiều lượt và báo trung vị/phân bố, không lấy một phép đo.
- Đảo thứ tự A/B nhằm giảm thiên lệch do cache đang nóng.
- Thử \(N\) nhỏ, vừa và lớn hơn working set cache.
- Giữ cùng dữ liệu, tỷ lệ cảnh báo, miền số và số lần gọi.
- Kiểm tra checksum/kết quả từng run.
- Theo dõi peak memory, allocation rate và GC.
- Nếu có công cụ, xem cache/memory stalls, memory bandwidth và branch misprediction.
- Đo cả end-to-end path, kể cả decode, index, serialize và I/O khi bài toán cần.
- Không áp dụng kết quả laptop cho server production mà không kiểm chứng.

## 17. Khi nào nên dùng streaming, batch, parallelism và SIMD?

### 17.1. Streaming

Nếu hệ thống nhận dữ liệu liên tục và không cần giữ toàn bộ trong RAM, streaming có thể giới hạn footprint:

```typescript
async function* takeValidReadings(
  source: AsyncIterable<unknown>
): AsyncGenerator<EngineResult<ReadonlyArray<SensorReading>>> {
  for await (const batch of source) {
    yield parseSensorReadings(batch);
  }
}
```

Đây là một adapter bất đồng bộ sinh kết quả của từng batch, **không tự giải quyết** lỗi lưu trữ, thứ tự giữa partition, checkpoint hay exactly-once. Cần giới hạn queue/backpressure để upstream không vượt khả năng xử lý.

### 17.2. Batch

Batch giảm overhead khi nhiều phần tử dùng chung snapshot hoặc cần I/O một lần. Nhưng batch lớn cũng tăng **queue wait, thời gian retry và peak RAM**. Có thể flush theo ngưỡng số lượng và deadline.

### 17.3. Parallelism

Quét một mảng lớn có thể chia thành các dải index không chồng nhau. Mỗi worker tạo summary cục bộ, sau đó reduce. Cần xác định:

- Buffer có được chia sẻ an toàn không?
- Worker có ghi cùng cache line (false sharing) không?
- Đường tổng có cần thứ tự cố định cho số thực không?
- Chi phí chia/ghép công việc có vượt phần tiết kiệm không?
- Trên máy nhiều NUMA node, data placement có ảnh hưởng không?

### 17.4. SIMD

**SIMD** xử lý nhiều phần tử số bằng lệnh vector khi thuật toán, bố cục và compiler/runtime cho phép. Typed array và vòng quét đều có thể tạo cơ hội, nhưng **không có bảo đảm** rằng JS engine sẽ vectorize một vòng lặp chỉ vì dùng `Float64Array`.

Nếu phép xử lý bị giới hạn bởi **bandwidth**, tăng năng lực số học không nhất thiết tăng throughput. Phải đo bằng công cụ phù hợp.

### 17.5. ECS

Trong **Entity–Component–System (ECS)**, system quét nhóm entity có các component cần thiết. Một system cập nhật `Position` bằng `Velocity` có thể được hưởng lợi từ bố cục chunk/archetype. Nhưng không phải API tra đơn hàng hay giám sát vài cảm biến nào cũng cần ECS. Nó có chi phí quản lý entity handle, component lifecycle và query storage.

## 18. Rủi ro triển khai thường gặp

| Sai lầm | Tác hại | Cách cải thiện |
|---|---|---|
| “Hot path” được chọn do cảm giác | Tối ưu sai chỗ | Profiling/tracing với workload đại diện |
| Chuyển mọi object sang SoA | Tăng phức tạp, chi phí convert | Chỉ đổi đường quét lớn thực sự có bottleneck |
| Quét toàn bộ để tra một ID | Đọc nhiều dữ liệu không liên quan | Dùng Map/database index |
| Rebuild index mỗi reading | \(O(N)\) cho cập nhật thưa | Tái sử dụng index và kiểm soát version |
| Bỏ validate để nhanh | Dữ liệu sai, lỗi bảo mật | Validate tại boundary, benchmark đúng contract |
| Dùng `Map.get` cho mỗi phần tử khi đã có dense index | Thêm hash/indirection | Duyệt trực tiếp các cột nóng |
| Tạo DTO cho mọi cảm biến mỗi tick | Allocation/GC tăng | Aggregate kết quả gọn; tạo DTO khi cần |
| Mutate buffer đang có reader | Snapshot cũ thay đổi ngầm | Ownership, double buffer, copy-on-write/chunk |
| Cho rằng commit trong RAM là transaction DB | Lost update, dữ liệu lệch sau restart | Giao dịch/idempotency/event log phù hợp |
| Đổi thứ tự event để tăng locality | Sai “first match”, trạng thái, output | Chứng minh độc lập, giữ thứ tự khi cần |
| Dùng float32 cho tiền | Precision sai | Kiểu số/đơn vị tiền đúng hợp đồng |
| Quên giới hạn batch/queue | OOM, tail latency | Bounded buffer, backpressure, timeout |
| Benchmark chỉ vòng lặp SoA | Bỏ chi phí dựng/chuyển đổi | Báo build + scan + memory + end-to-end |
| Khẳng định SIMD chỉ từ kiểu dữ liệu | Kết luận không có bằng chứng | Kiểm tra runtime, profiler và benchmark |
| Dùng một chỉ mục cho nhiều tenant không kiểm tra quyền | Lộ dữ liệu | Authorization và partition/scope rõ |
| Giữ mã tối ưu khó hiểu dù lợi ích nhỏ | Chi phí bảo trì tăng | Đặt ngưỡng cải thiện, giữ thiết kế đơn giản |

## 19. Quy trình thiết kế một hot path mới

1. **Mô tả mục tiêu nghiệp vụ:** phần tử nào phải được xử lý, kết quả nào là đúng, lỗi nào cần báo?
2. **Liệt kê đường sử dụng:** request, batch, job, frame; tần suất và kích thước thực.
3. **Vẽ ma trận thao tác × trường dữ liệu:** trường nào nóng/lạnh, đọc hay ghi, theo khóa hay scan?
4. **Đặt ngân sách:** p95/p99, CPU, peak RAM, throughput, deadline và tính mới dữ liệu.
5. **Phân loại bottleneck từ bằng chứng:** DB/network, parse, CPU, memory stalls, GC hay lock?
6. **Chọn thuật toán trước bố cục:** có thể tránh quét toàn bộ bằng index, incremental update hoặc projection không?
7. **Chọn bố cục phù hợp:** AoS cho record nhỏ, Map cho tra khóa, SoA/typed array/chunk cho quét số lớn.
8. **Thiết lập ownership và version:** ai được ghi buffer, reader nhìn snapshot nào?
9. **Tách I/O và phép xử lý:** không làm network call bên trong vòng quét hàng triệu phần tử nếu có thể batch.
10. **Viết test hợp đồng:** tính đúng, biên, lỗi, reorder, aliasing, overflow và cập nhật đồng thời.
11. **Benchmark toàn đường:** bao gồm build, index, processing, serialize và memory overhead.
12. **Triển khai quan sát được:** log mã lỗi, metric, tracing theo request/batch với giới hạn dữ liệu nhạy cảm.
13. **Theo dõi sau thay đổi:** workload tăng hoặc tỷ lệ đọc/ghi đổi có thể khiến quyết định cũ không còn phù hợp.

## 20. Bài tập tự luyện

### Bài 1 — xây ma trận truy cập

Một nền tảng đặt hàng có 500.000 sản phẩm, mỗi request tra 1–20 SKU; một job hàng đêm tính tổng tồn kho mọi sản phẩm.

**Yêu cầu:** lập hai hàng cho ma trận truy cập: dữ liệu cần, tần suất, mẫu đọc, chỉ mục/bố cục, độ mới và đo hiệu năng. Giải thích vì sao không nên dùng một cách duyệt duy nhất cho cả hai.

**Gợi ý:** API tra thưa theo khóa; job quét toàn bộ/projection. Query/index database có thể phù hợp hơn việc tải toàn bộ catalog vào RAM.

### Bài 2 — chọn nút thắt

Tracing một request cho thấy 110 ms chờ database, 6 ms tính trong RAM và 4 ms serialize.

**Yêu cầu:** bạn sẽ ưu tiên xem SQL, query index hay thay object thành SoA? Tính mức cải thiện lý tưởng nếu tối ưu phần tính RAM nhanh gấp đôi và mọi thứ khác giữ nguyên.

**Gợi ý:** tổng 120 ms; giảm 6 → 3 ms thì còn 117 ms, chỉ cải thiện khoảng 2,5% thời gian; cần đo trước khi quyết định tái kiến trúc.

### Bài 3 — tính payload SoA

Có 200.000 cảm biến. Mỗi sensor có hai cột float64 và một cột uint8.

**Yêu cầu:** tính payload ba cột và nêu ít nhất bốn thành phần chưa được tính vào peak memory.

**Gợi ý:** \(200.000\times(8+8+1)=3.400.000\) byte = **3,4 MB thập phân**; còn ID strings, Map, metadata, builder, buffer batch, output, GC.

### Bài 4 — batch nguyên khối

Một lô có ba readings, ID thứ ba không tồn tại. Code cũ cập nhật hai readings đầu rồi mới báo lỗi.

**Yêu cầu:** thiết kế lại theo hai giai đoạn, nêu điều kiện cần để bảo đảm không có cập nhật một phần trong phạm vi engine. Vì sao điều này không tương đương giao dịch database?

**Gợi ý:** parse/validate/resolve mọi ID trước, sau đó commit một lượt dưới quyền sở hữu độc quyền; storage cần transaction/version riêng.

### Bài 5 — tìm lỗi khi sắp xếp lại

Một command stream gồm `set(5)`, `add(2)` và `multiply(3)`. Một lập trình viên sắp command theo type để cache-friendly.

**Yêu cầu:** tính kết quả theo thứ tự gốc và một thứ tự mới. Kết quả khác nghĩa như thế nào?

**Gợi ý:** `((5+2)*3)=21`; đổi sang `multiply(3)` rồi `set(5)` rồi `add(2)` sẽ thành 7 với trạng thái ban đầu phù hợp. Phép chuyển trạng thái có thứ tự, không được đảo tùy tiện.

### Bài 6 — đổi mô hình khi workload thay đổi

Ban đầu 200.000 cảm biến cần full scan mỗi giây. Sau đó chỉ có vài trăm readings thay đổi và yêu cầu duy nhất là số lượng cảm biến đang cảnh báo.

**Yêu cầu:** đề xuất thuật toán incremental, xác định bất biến cần giữ khi đổi ngưỡng, bật/tắt cảm biến, nhận event trùng hoặc mất event.

**Gợi ý:** cập nhật thay đổi trạng thái alert trước/sau trên từng cảm biến, đồng thời có cơ chế snapshot/rebuild để phát hiện drift.

### Bài 7 — nhận biết hot/cold fields

Một entity có `position`, `velocity`, `displayName`, `metadata`, `auditTrail`. System vật lý chỉ cập nhật position theo velocity mỗi frame.

**Yêu cầu:** đề xuất bố cục hot/cold, phân tích vì sao đây có thể cải thiện locality, và nêu trường hợp AoS vẫn hợp lý hơn.

**Gợi ý:** dùng cột/chunk cho position và velocity; giữ metadata riêng tra theo ID. Nếu chỉ xử lý vài entity và cần mọi trường, AoS đơn giản hơn.

### Bài 8 — kiểm thử snapshot và concurrency

Hai reader cần nhìn version 8 trong lúc writer chuẩn bị version 9; writer dùng buffer đã được reader tham chiếu.

**Yêu cầu:** chỉ ra nguy cơ và đề xuất ownership/copy-on-write/double-buffering phù hợp. Vì sao `Readonly<T>` không giải quyết runtime alias?

**Gợi ý:** tạo buffer mới hoặc giới hạn quyền ghi theo vòng đời, chỉ công bố khi hoàn thành; kiểu TypeScript không đóng băng vùng nhớ.

### Bài 9 — benchmark công bằng

Nhóm A đo AoS scan trên object; nhóm B đo SoA scan trên cột nhưng không tính 30 ms convert từ object mỗi request.

**Yêu cầu:** đề xuất cách báo kết quả cho use case “convert rồi scan một lần” và “convert một lần rồi scan 100 lần”.

**Gợi ý:** đo build riêng, scan riêng, kết quả tổng theo tần suất thực; theo dõi heap/RSS, GC và output correctness.

### Bài 10 — Amdahl

Một công đoạn chiếm 40% thời gian CPU trước tối ưu. Bạn tăng tốc công đoạn đó gấp 4 lần.

**Yêu cầu:** tính speedup lý tưởng toàn bộ và giải thích điều kiện giả định.

**Gợi ý:** \(1/(0{,}6+0{,}4/4)=1/0{,}7\approx1{,}429\). Các phần khác được giả định không thay đổi.

### Bài 11 — dự đoán bottleneck trên đồ thị

Một hệ thống duyệt hàng triệu node theo `node.next`; mỗi node là object riêng nằm rải rác trong heap.

**Yêu cầu:** phân tích vì sao đường này có thể bị giới hạn bởi latency. Nêu khi nào adjacency array hoặc CSR đáng thử và khi nào graph mutable dễ dùng hơn.

**Gợi ý:** pointer chasing tạo load phụ thuộc; CSR giảm container per-node và quét cạnh liên tục nhưng tốn build/rebuild khi thay đổi.

### Bài 12 — ưu tiên cải thiện

Một API gọi 200 query SQL cho 100 đơn hàng, rồi dùng `filter/map/reduce` trên 100 dòng dữ liệu. Đồng thời CPU usage chỉ 20%.

**Yêu cầu:** đưa ra thứ tự điều tra hợp lý và đề xuất một phép đo xác nhận.

**Gợi ý:** tìm N+1, query batch/projection, đo round-trip và DB latency trước; không bắt đầu bằng SIMD cho 100 dòng.

## 21. Checklist trước khi công bố một tối ưu hot path

- [ ] Workload, tần suất, kích thước và mẫu truy cập được ghi nhận bằng số liệu hoặc giả định kiểm chứng được.
- [ ] Đã phân biệt đường nóng CPU với đường chờ database/network, GC hoặc lock.
- [ ] Mục tiêu p95/p99, throughput, memory và tính đúng được xác định.
- [ ] Mọi phép chuyển đổi giữ hợp đồng trường, kiểu, đơn vị và quyền truy cập.
- [ ] Không đọc toàn bộ dữ liệu khi chỉ cần một tập nhỏ có index.
- [ ] Không tạo index mới cho mỗi lần sử dụng nếu chi phí dựng không đáng.
- [ ] Đã xem xét projection và loại bỏ dữ liệu lạnh trước khi đổi layout lớn.
- [ ] Có chiến lược ownership, snapshot và phiên bản khi dùng mutation/typed arrays.
- [ ] Phần ghi I/O có transaction, idempotency hoặc consistency phù hợp.
- [ ] Reorder, batching, parallelism không làm đổi thứ tự có ý nghĩa, lỗi hay số học.
- [ ] Kết quả của phiên bản cũ và mới đã được kiểm thử trên dữ liệu biên.
- [ ] Benchmark tính cả build, conversion, allocate, query, output và peak memory.
- [ ] Có đường rollback nếu tối ưu gây tăng latency, memory hoặc lỗi dữ liệu.
- [ ] Mức tăng hiệu năng đo được xứng đáng với độ phức tạp bảo trì.

## 22. Ghi nhớ

- **Thiết kế hot path bắt đầu từ mẫu truy cập thực tế**, không bắt đầu từ việc đổi tên class hay chọn một công nghệ được cho là nhanh.
- **Đọc theo khóa và quét tuần tự là hai nhu cầu khác nhau**. Dùng index cho truy vấn thưa; dùng layout thuận quét cho phép xử lý nhiều phần tử.
- **Projection và tách hot/cold data** thường giảm bytes phải xử lý trước khi cần đến kỹ thuật phức tạp.
- **SoA, typed array, batching, ECS và SIMD** có thể giúp locality và throughput, nhưng hiệu quả phụ thuộc workload, runtime và phần cứng.
- **Thuật toán có thể quan trọng hơn layout**: cập nhật incremental đúng đắn có thể bỏ được một lượt quét \(O(N)\), nhưng kéo theo bất biến trạng thái cần bảo vệ.
- **Tính đúng là ràng buộc không thể lược bỏ**: dữ liệu đầu vào, thứ tự, snapshot, quyền, precision, idempotency và transaction đều cần hợp đồng.
- **Mutation cục bộ trong một owner** có thể phù hợp với DOP nếu bên ngoài nhìn thấy giao diện dữ liệu rõ và trạng thái nhất quán.
- **Đo cả đường end-to-end**: tối ưu CPU không giúp nhiều nếu request chủ yếu chờ I/O; benchmark bỏ qua conversion và peak RAM chưa đủ.
- **Giữ kiến trúc đơn giản khi lợi ích chưa rõ**. Mọi chỉ mục, cột số, buffer và version thêm vào đều có chi phí phát triển và vận hành.

Khi thiết kế một luồng xử lý, hãy bắt đầu bằng câu hỏi: **“Trong điều kiện sử dụng thật, dữ liệu nào được chạm tới nhiều nhất, ở tần suất nào và dưới những bất biến nào?”** Từ đó xây đường nóng đọc đúng dữ liệu cần thiết, chọn cấu trúc theo thao tác, tách I/O và trạng thái ngầm, rồi **đo để chứng minh** cải thiện mà không làm sai nghiệp vụ. Đó là điểm gặp nhau giữa thiết kế dễ hiểu theo Data-Oriented Programming và quan tâm hiệu năng thực tế của Data-Oriented Design.
