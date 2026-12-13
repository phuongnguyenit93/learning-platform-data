# Lưu trữ dày đặc và lưu trữ thưa

> **Chương:** Cấu trúc lưu trữ  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Chọn cách biểu diễn dữ liệu dựa trên mật độ phần tử, kiểu truy cập, vòng đời định danh và chi phí bộ nhớ; hiểu vì sao lưu trữ dày đặc thường thuận lợi cho duyệt tuần tự, trong khi lưu trữ thưa có thể tiết kiệm tài nguyên khi phần lớn vị trí không có giá trị.

Giả sử một hệ thống mô phỏng quản lý một triệu thực thể, nhưng chỉ 20.000 thực thể có vận tốc. Có nên dành sẵn một ô `Velocity` cho **tất cả** một triệu thực thể? Ngược lại, nếu cần cập nhật vận tốc của 20.000 thực thể mỗi khung hình, có nên lưu chúng trong một bảng băm rồi thực hiện 20.000 phép tra cứu rời rạc?

Không có câu trả lời đúng cho mọi bài toán. Cách **bố trí dữ liệu (storage layout)** phải phù hợp với việc chương trình làm thường xuyên nhất: **duyệt toàn bộ**, **tra cứu theo ID**, **cập nhật ngẫu nhiên**, **thêm/xóa liên tục**, **giao cắt hai tập component**, hay **truyền dữ liệu qua mạng**.

Trong Data-Oriented Programming (DOP), dữ liệu và hợp đồng được biểu diễn tường minh, quá trình xử lý được tách khỏi cấu trúc sở hữu dữ liệu. Với Data-Oriented Design (DOD), các lựa chọn bố trí bộ nhớ được đánh giá theo kiểu truy cập thực tế, tính cục bộ cache, số lần cấp phát và khả năng xử lý theo lô/SIMD. **Lưu trữ dày đặc (dense storage)** và **lưu trữ thưa (sparse storage)** là hai công cụ quan trọng, không phải hai trường phái loại trừ nhau.

Bài học xây dựng một mô hình so sánh, đi qua nhiều cấu trúc cụ thể, giới thiệu **sparse set kết hợp mảng dày đặc với chỉ mục thưa**, rồi giải thích những bẫy liên quan đến bộ nhớ, ID, sự nhất quán và đo hiệu năng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mật độ giá trị tồn tại** với **tính liên tiếp của cách lưu**, tránh nhầm “dense” với “không có khoảng trống trong không gian ID”.
2. Nhận diện ưu/nhược điểm của mảng dày đặc, mảng có khoảng trống, bitset, hash map, sparse set và cấu trúc ma trận thưa.
3. Tính các chi phí bộ nhớ sơ bộ từ **kích thước miền chỉ số**, **số phần tử thực sự có giá trị** và **metadata**.
4. Giải thích ảnh hưởng của cache line, duyệt tuần tự, truy cập gián tiếp, cấp phát và vector hóa.
5. Triển khai, kiểm tra bất biến và sử dụng một **sparse set** đơn giản với dense array và bảng ánh xạ ID → vị trí.
6. Phân biệt **ID bền vững** với **vị trí trong mảng**; xử lý đúng việc xóa bằng swap-and-pop và tái sử dụng ID.
7. Chọn bố trí dữ liệu theo workload, có tiêu chí đo cụ thể thay vì chỉ dựa vào tên cấu trúc.

## 2. Dense và sparse đang nói về điều gì?

Giả sử miền ID được cấp phát từ 0 đến 15, nhưng chỉ các ID `1`, `5` và `12` có component `Velocity`.

Một cách nhìn logic:

```text
ID:        0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15
Có dữ liệu: .  X  .  .  .  X  .  .  .  .  .  .  X  .  .  .
```

Ta gọi **mật độ lấp đầy** của miền ID là:

\[
d = \frac{K}{U}
\]

Trong đó:

- \(U\) là **số vị trí có thể địa chỉ hóa** trong miền đang xét.
- \(K\) là **số vị trí đang có dữ liệu**.
- \(d\) là tỷ lệ lấp đầy, thường nằm từ 0 đến 1.

Với ví dụ, \(U = 16\), \(K = 3\), nên \(d = 3/16 = 18{,}75\%\).

**Cần phân biệt hai khái niệm:**

- **Dữ liệu logic thưa:** trong miền có nhiều vị trí không có giá trị.
- **Bố trí vật lý dày đặc:** những giá trị *có tồn tại* được đóng gói sát nhau trong bộ nhớ.

Một tập logic rất thưa **vẫn có thể dùng mảng vật lý dày đặc** nếu lưu riêng `denseIds = [1, 5, 12]` và `values = [...]`. Ngược lại, một mảng có khả năng truy cập trực tiếp theo ID có thể chiếm đầy miền chỉ số nhưng phần lớn ô chỉ chứa sentinel “không có”.

### 2.1. Cùng dữ liệu, nhiều cách biểu diễn

```text
A. Mảng trực tiếp theo ID, có ô trống:

velocity[0]  = absent
velocity[1]  = v1
velocity[2]  = absent
...
velocity[5]  = v5
...
velocity[12] = v12

B. Danh sách cặp được đóng gói:

ids:    [ 1,  5,  12 ]
values: [ v1, v5, v12 ]

C. Hash map:

1  → v1
5  → v5
12 → v12
```

A có thể tra cứu theo ID bằng phép đánh chỉ số; B thuận lợi cho duyệt các phần tử đang tồn tại; C tránh dành mảng chỉ mục lớn khi không gian ID quá rộng hoặc phân bố khó dự đoán.

Tên “dense” và “sparse” thường được sử dụng theo nhiều ngữ cảnh. Khi thảo luận kỹ thuật, hãy nói rõ **đang nói về mật độ miền dữ liệu, vị trí được cấp phát, hay cấu trúc lưu các giá trị đang hoạt động**.

## 3. Hai kiểu truy cập quyết định phần lớn bài toán

Thường có hai câu hỏi rất khác nhau.

**Câu hỏi A — Duyệt:** “Hãy tăng vị trí cho mọi thực thể có Velocity.”

```text
for each active velocity:
    position += velocity * dt
```

Đây là một thao tác **quét trên tập đang hoạt động**. Nếu dữ liệu nằm liên tiếp, CPU có cơ hội tận dụng cache, prefetch và các phép toán vector. Một mảng dành đủ một triệu ô nhưng chỉ 20.000 ô có ý nghĩa có thể buộc chương trình kiểm tra rất nhiều ô trống.

**Câu hỏi B — Tra cứu:** “Entity `E-12480` có Velocity không; nếu có thì giá trị là gì?”

```text
velocity = lookup(entityId)
```

Đây là **truy cập ngẫu nhiên theo khóa**. Một mảng trực tiếp theo ID có thể trả lời rất nhanh khi ID nhỏ, dày và được kiểm soát. Một danh sách các cặp chỉ sắp xếp theo ID có thể phải tìm kiếm; một hash map hoặc chỉ mục thưa lại có đặc điểm riêng.

Thêm/xóa cũng làm thay đổi lựa chọn: một cấu trúc thuận lợi cho quét tuần tự có thể tốn chi phí di chuyển phần tử khi xóa.

| Thao tác quan trọng | Cấu trúc có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Duyệt tất cả phần tử hoạt động mỗi frame | Packed array, SoA, dense portion của sparse set | Tính cục bộ phụ thuộc cả trường dữ liệu truy cập |
| Tra cứu theo ID trong miền ID nhỏ/dày | Direct-index array | Phải phân biệt ô có dữ liệu với ô trống |
| Tra cứu khóa rời rạc trong không gian rất rộng | Hash map, cây tìm kiếm | Overhead node/bucket, cache locality |
| Vừa duyệt nhanh vừa tra cứu ID nhanh | Sparse set / dense + index | Bảng sparse cần không gian chỉ số quản lý được |
| Dữ liệu ma trận có rất nhiều số 0 | COO, CSR, CSC | Phù hợp nhất với phép toán trên giá trị không-zero |
| Kiểm tra tồn tại của cờ | Bitset | Truy cập bit và phép toán tập hợp hiệu quả |
| Dữ liệu gần như đầy đủ, kích thước cố định | Dense numeric array | Dễ vector hóa, ít metadata |

Đây là **gợi ý cần đo**, không phải cam kết tốc độ cho mọi ngôn ngữ, runtime hoặc máy tính.

## 4. Lưu trữ dày đặc: mảng liên tiếp và vòng lặp

Mảng dày đặc (theo nghĩa bố trí phần tử đang dùng sát nhau) thường được chọn khi chương trình **xử lý hàng loạt**.

Ví dụ, ta có 5.000 vận tốc một chiều:

```typescript
const velocities = new Float32Array(5_000);
const positions = new Float32Array(5_000);

function advance(dt: number): void {
  for (let i = 0; i < positions.length; i++) {
    positions[i] += velocities[i] * dt;
  }
}
```

Các `Float32Array` lưu phần tử số theo định dạng nhị phân 32-bit trong một `ArrayBuffer`; mỗi phần tử có kích thước 4 byte. Vòng lặp có thể truy cập dữ liệu theo thứ tự liên tiếp.

Đặc điểm hữu ích:

- **Ít metadata theo phần tử:** không cần object header riêng cho từng số.
- **Truy cập tuần tự:** phần tử tiếp theo thường nằm gần phần tử hiện tại.
- **Dễ chia đoạn (chunk):** một worker xử lý khoảng chỉ số `[a, b)` do nó sở hữu.
- **Thuận lợi cho vector hóa:** compiler/runtime có thể tối ưu trong điều kiện phù hợp, nhưng TypeScript/JavaScript không bảo đảm tự động phát sinh SIMD.
- **Thích hợp SoA:** những trường cần thiết trong vòng lặp được lưu thành các mảng cột riêng.

### 4.1. Array JavaScript không nhất thiết có cùng đặc điểm vật lý

```typescript
const numbers = [1, 2, 3, 4];
const typed = new Float32Array([1, 2, 3, 4]);
```

Cả hai đều có thể truy cập bằng chỉ số, nhưng **không được mặc định** mảng `number[]` được lưu như bốn giá trị float32 liên tiếp. JavaScript array là cấu trúc động; engine có thể chọn các cách biểu diễn khác nhau theo loại phần tử và lịch sử thay đổi mảng.

`Float32Array` quy định rõ mỗi phần tử được lưu dưới dạng số thực IEEE 754 32-bit trong buffer; đó là ví dụ đáng tin cậy hơn khi phân tích kích thước payload thô. Tuy nhiên, còn có chi phí đối tượng bao, buffer, căn chỉnh và runtime mà bảng tính đơn giản có thể bỏ qua.

### 4.2. Mảng có lỗ không tự trở thành sparse storage tối ưu

```javascript
const data = [];
data[1_000_000] = 42;

console.log(data.length);  // 1000001
console.log(0 in data);     // false
```

Mảng JavaScript có **hole** (vị trí không có thuộc tính) khác với mảng đóng gói 1.000.001 phần tử. Engine có thể thay đổi chiến lược lưu trữ để xử lý mảng thưa; không thể suy ra mức dùng RAM hay tốc độ chỉ từ `length`.

Nếu miền ID rất rộng và thưa, một hash map hoặc cấu trúc được thiết kế riêng thường dễ dự đoán hơn việc tạo mảng JS với chỉ số khổng lồ.

## 5. Lưu trữ thưa: chỉ giữ những vị trí có giá trị

Thay vì dành một ô dữ liệu cho mọi ID, ta có thể lưu **chỉ các cặp (ID, giá trị) đang tồn tại**:

```typescript
const velocityByEntity = new Map<number, number>();

velocityByEntity.set(1, 2.5);
velocityByEntity.set(5, -1.0);
velocityByEntity.set(12, 7.0);

console.log(velocityByEntity.get(5));  // -1
console.log(velocityByEntity.has(9));  // false
```

Lợi ích:

- Không phải dành sẵn một vùng dữ liệu tỷ lệ với `maxId + 1`.
- Thêm/xóa những entity rời rạc thuận tiện.
- Có thể dùng khóa kiểu chuỗi/ID phức hợp khi không gian ID không phù hợp đánh chỉ số trực tiếp.

Chi phí:

- Hash map thường cần bảng/bucket và metadata; trong nhiều runtime còn có object và pointer overhead.
- Duyệt có thể ít liên tục hơn một mảng số đóng gói.
- Thứ tự các phần tử không phải thứ tự ID theo mặc định; `Map` JavaScript duy trì thứ tự chèn nhưng điều đó không đồng nghĩa với thứ tự ID.
- Hiệu quả truy cập phụ thuộc vào cách triển khai và sự phân bố khóa.

Một cấu trúc thưa theo nghĩa **không lưu toàn miền ID** chưa chắc tiết kiệm RAM nếu số phần tử gần bằng toàn miền và mỗi phần tử kèm nhiều metadata.

### 5.1. Lựa chọn dữ liệu thưa không đồng nghĩa với chọn hash map

Dữ liệu thưa còn có thể dùng:

- **Sorted vector of pairs:** các cặp `(id, value)` được sắp tăng dần theo ID; tìm kiếm nhị phân, duyệt liên tiếp, nhưng chèn giữa mảng có thể phải dời nhiều phần tử.
- **Bitset + packed values:** một bitmap đánh dấu vị trí tồn tại, còn giá trị nằm trong mảng đóng gói; truy cập theo ID cần cơ chế ánh xạ bit sang vị trí.
- **Sparse set:** một mảng dày đặc để duyệt và một bảng ánh xạ để tra cứu.
- **Sparse matrix:** chỉ lưu các tọa độ có giá trị khác 0 hoặc khác giá trị mặc định.
- **Cây/chỉ mục theo khoảng:** hợp lý cho những truy vấn có thứ tự, range query hoặc miền khóa không phù hợp một mảng khổng lồ.

Tên “thưa” mô tả **tính chất dữ liệu**; cấu trúc hiện thực phải được chọn theo thao tác.

## 6. Mô hình chi phí bộ nhớ: khi nào thưa thực sự tiết kiệm?

Gọi:

- \(U\): số slot trong miền ID có thể địa chỉ hóa.
- \(K\): số slot đang có giá trị, \(0 \le K \le U\).
- \(S\): kích thước giá trị mỗi slot (byte) trong biểu diễn đang xét.
- \(I\): kích thước một ID hoặc chỉ số (byte).
- \(H\): overhead bình quân một phần tử của cấu trúc tra cứu như hash map (byte, phụ thuộc triển khai).

Các mô hình **xấp xỉ payload**, chưa kể alignment, object header, metadata của allocator hay GC:

| Cách lưu | Kích thước sơ bộ | Ý nghĩa |
| --- | --- | --- |
| Mảng trực tiếp đầy đủ | \(U \times S\) | Mọi slot đều có vùng dành trước, cần quy tắc nhận biết slot trống |
| Mảng trực tiếp + bitmap hợp lệ | \(U \times S + \lceil U/8\rceil\) | Tách dữ liệu khỏi dấu tồn tại |
| Cặp ID/giá trị đóng gói | \(K \times (I+S)\) | Chưa tính chỉ mục tìm kiếm |
| Hash map | Xấp xỉ \(K \times (I+S+H)\) | `H` không phải hằng số phổ quát |
| Sparse set: bảng index + dense values + dense IDs | \(U \times I + K \times (I+S)\) | Với chỉ số cố định; chưa tính capacity dự phòng |
| Dense values + bitset tồn tại | \(K \times S + \lceil U/8\rceil\) | Cần cách ánh xạ ID → vị trí giá trị |

Mô hình trên giúp đặt câu hỏi, **không phải công thức tính RAM chính xác trong JS**. Đặc biệt `number[]` có chi phí khác `Float32Array`; `Map` chứa số có overhead khác giữa các engine và phiên bản runtime.

### 6.1. Ví dụ định lượng

Giả sử:

- \(U = 1\,000\,000\) slot có thể địa chỉ hóa.
- \(K = 10\,000\) slot đang hoạt động — mật độ 1%.
- Mỗi giá trị cần \(S = 16\) byte.
- ID và chỉ số dùng 4 byte.

**Mảng trực tiếp:** payload xấp xỉ \(1\,000\,000 \times 16 = 16\,000\,000\) byte, khoảng **16 MB** theo hệ thập phân, chưa kể thông tin slot trống.

**Packed ID/value:** payload \(10\,000 \times (4 + 16) = 200\,000\) byte, khoảng **0,2 MB**, nhưng muốn tìm theo ID nhanh cần cấu trúc bổ sung.

**Sparse set dùng chỉ mục trực tiếp 32-bit:** bảng sparse `1.000.000 × 4 = 4 MB`; vùng dense khoảng `0,2 MB`, tổng xấp xỉ **4,2 MB** cộng capacity/overhead.

Kết luận **không phải** “sparse set luôn nhẹ”: nếu miền ID tăng tới một tỷ slot mà chỉ có 10.000 phần tử, bảng chỉ mục trực tiếp một tỷ slot trở nên phi thực tế. Khi đó hash map hoặc chỉ mục phân trang có thể phù hợp hơn.

### 6.2. Ngưỡng dày/thưa phụ thuộc cấu trúc

Với mô hình cặp đóng gói đơn giản, bỏ qua overhead, điều kiện tiết kiệm hơn mảng trực tiếp là:

\[
K(I+S) < US
\]

Chia cho \(U\), ta có:

\[
d = \frac{K}{U} < \frac{S}{I+S}.
\]

Nếu \(S = 16\) byte và \(I = 4\) byte, vế phải là \(16/20 = 0{,}8\). **Đây chỉ là ngưỡng của hai mô hình payload cụ thể**, không phải quy tắc “dưới 80% thì luôn dùng sparse”. Khi có hash overhead, cấp phát, yêu cầu lookup, cache miss và công chèn/xóa, điểm giao thực tế thay đổi đáng kể.

Ngoài bộ nhớ, còn phải hỏi **thao tác nào chiếm phần lớn thời gian**. Một cách lưu tiết kiệm nhiều MB vẫn có thể chậm hơn khi mỗi frame truy cập ngẫu nhiên vào dữ liệu.

## 7. Cache locality: vì sao cách đặt dữ liệu ảnh hưởng tốc độ?

CPU thường chuyển dữ liệu từ bộ nhớ đến cache theo từng **cache line**, không chỉ đúng một giá trị mà chương trình yêu cầu. Khi vòng lặp đọc các phần tử liền kề, một line đã nạp có thể chứa nhiều giá trị sẽ dùng ngay sau đó.

Một ví dụ khái niệm:

```text
Bố trí dense:
  [v0 v1 v2 v3][v4 v5 v6 v7][v8 v9 v10 v11] ...
   └── line A ┘ └── line B ┘

Duyệt: v0 → v1 → v2 → v3 → v4 → ...
      Nhiều lần truy cập tận dụng các line vừa được nạp.

Bố trí dựa trên pointer rời rạc:
  node A → node Q → node D → node M → ...
  Mỗi node có thể ở một vùng nhớ khác nhau.
```

Kích thước cache line thường là 64 byte trên nhiều CPU hiện đại, **nhưng không nên cố định giả định ấy cho mọi phần cứng**. CPU còn có nhiều mức cache, hardware prefetch và đặc điểm truy cập khác nhau.

Các yếu tố cần đánh giá:

- **Spatial locality:** dữ liệu cần dùng gần nhau trong bộ nhớ.
- **Temporal locality:** dữ liệu vừa dùng sẽ được dùng lại sớm.
- **Pointer chasing:** tra cứu phải theo nhiều tham chiếu ở những vị trí khó dự đoán.
- **Data dependency:** vòng lặp có cần kết quả lookup này trước khi biết địa chỉ lookup tiếp theo không?
- **Branching:** vòng lặp phải kiểm tra rất nhiều slot trống hoặc nhánh ít dự đoán được không?
- **Bandwidth:** lượng byte phải đọc/ghi cho một đơn vị công việc.
- **Vectorization:** các phần tử có dạng và cách sắp phù hợp cho phép tính trên nhiều phần tử cùng lúc hay không?

**Duyệt 20.000 giá trị được đóng gói** có thể thuận lợi hơn duyệt một triệu slot rồi bỏ qua 980.000 slot trống. Tuy nhiên, nếu phải ánh xạ mỗi velocity sang một position trong bảng khác bằng các lookup ngẫu nhiên, chi phí truy cập gián tiếp có thể chiếm phần lớn thời gian và làm giảm lợi ích của dense traversal.

### 7.1. “Đọc ít byte hơn” và “đọc liên tiếp hơn” không giống nhau

Một cấu trúc có thể chỉ lưu 10.000 giá trị nhưng mỗi giá trị nằm ở một node phân tán: ít dữ liệu logic, song nhiều cache miss. Ngược lại, một mảng lớn hơn có thể được duyệt tuần tự và tận dụng prefetch.

Do đó, benchmark cần đo **thời gian/throughput của thao tác thật**, không chỉ so dung lượng payload.

## 8. Bitset: biểu diễn sự hiện diện dày đặc bằng bit

Khi mỗi ID chỉ cần một trạng thái **có/không**, dùng một byte hoặc object cho mỗi slot có thể lãng phí. **Bitset** dùng một bit cho một slot:

```text
ID:     0 1 2 3 4 5 6 7
Có:     0 1 0 0 0 1 0 0

Bitmap byte đầu tiên:
  bit 0 = 0
  bit 1 = 1
  bit 2 = 0
  bit 3 = 0
  bit 4 = 0
  bit 5 = 1
  bit 6 = 0
  bit 7 = 0
```

Một triệu cờ cần xấp xỉ \(1\,000\,000/8 = 125\,000\) byte payload, tức **125 kB** theo hệ thập phân.

### 8.1. Ví dụ bitset có giới hạn miền ID

```typescript
class PresenceBits {
  private readonly bytes: Uint8Array;
  private readonly capacity: number;

  constructor(capacity: number) {
    if (
      !Number.isSafeInteger(capacity) ||
      capacity < 0 ||
      capacity > 1_000_000
    ) {
      throw new RangeError("capacity không hợp lệ");
    }
    this.capacity = capacity;
    this.bytes = new Uint8Array(Math.ceil(capacity / 8));
  }

  private checkId(id: number): void {
    if (
      !Number.isSafeInteger(id) ||
      id < 0 ||
      id >= this.capacity
    ) {
      throw new RangeError("id ngoài miền");
    }
  }

  has(id: number): boolean {
    this.checkId(id);
    const byte = id >>> 3;
    const bit = id & 7;
    return (this.bytes[byte] & (1 << bit)) !== 0;
  }

  set(id: number, present: boolean): void {
    this.checkId(id);
    const byte = id >>> 3;
    const mask = 1 << (id & 7);

    if (present) {
      this.bytes[byte] |= mask;
    } else {
      this.bytes[byte] &= ~mask;
    }
  }
}

const live = new PresenceBits(16);
live.set(1, true);
live.set(5, true);
console.log(live.has(1)); // true
console.log(live.has(2)); // false
live.set(1, false);
console.log(live.has(1)); // false
```

Bitset phù hợp quản lý **sự hiện diện**, cờ trạng thái, mask truy vấn và các phép tập hợp trên bit. Nếu cần lưu thêm giá trị như vận tốc, bitset chỉ giải quyết một phần vấn đề. Hệ thống phải chọn cách tìm phần tử giá trị ứng với ID.

### 8.2. Bitset và packed values

Một phương án là:

```text
presenceBits: 0100010000001000
packedIds:    [1, 5, 12]
packedValues: [v1, v5, v12]
```

Bitset trả lời nhanh “ID có mặt không?”. Nhưng muốn từ ID `12` tìm ngay `v12` trong `packedValues` thì cần:

- tìm vị trí ID trong danh sách,
- bảng ánh xạ trực tiếp,
- hoặc phép **rank** (đếm số bit bật trước vị trí đó) cùng cấu trúc hỗ trợ.

Để đạt hiệu quả, thứ tự packed values và bitset phải cùng một hợp đồng, đặc biệt sau thêm/xóa. Một số hệ thống dùng *compressed bitmap* khi tập ID có các vùng liên tục hoặc phân bố đặc biệt; tiết kiệm bộ nhớ đến đâu phụ thuộc dữ liệu thật.

## 9. Sparse set: kết hợp hai miền lưu trữ

**Sparse set** trong ECS và các container dữ liệu thường được hiểu là sự kết hợp:

- Một vùng **dense** chứa ID và giá trị của những phần tử đang có.
- Một bảng **sparse** ánh xạ từ ID sang vị trí trong vùng dense.

Ví dụ:

```text
Entity IDs có Velocity: 2, 7, 10

denseIds:     [  2,   7,  10 ]
denseValues:  [ v2,  v7, v10 ]

sparseIndex (id → denseIndex + 1):
  sparseIndex[2]  = 1
  sparseIndex[7]  = 2
  sparseIndex[10] = 3
  các ID khác     = 0

Ý nghĩa:
  sparseIndex[id] = 0  → không tồn tại
  sparseIndex[id] > 0  → vị trí dense = sparseIndex[id] - 1
```

Cách lưu **một-based index** ở bảng sparse giúp dùng 0 làm sentinel “không tồn tại”; tránh nhầm vị trí dense `0` với trạng thái trống.

### 9.1. Ba bất biến quan trọng

Với mỗi ID đang hoạt động `id`:

1. `denseIds` và `denseValues` **cùng độ dài**.
2. Nếu `sparseIndex[id] = p + 1` thì `denseIds[p] === id` và `denseValues[p]` là giá trị của ID đó.
3. Mỗi ID hoạt động xuất hiện **đúng một lần** trong dense array.

Những ID không hoạt động có giá trị sparse index bằng 0.

Nếu bảng sparse bị sửa mà không cập nhật dense IDs/values tương ứng, cấu trúc có thể trả về dữ liệu của **một ID khác**. Vì thế nên gói cả ba mảng trong một cấu trúc có trách nhiệm duy nhất và không cấp quyền viết trực tiếp cho nơi gọi.

### 9.2. Tra cứu ID

```text
lookup(id):
  pPlusOne = sparseIndex[id]
  if pPlusOne == 0:
    return absent
  p = pPlusOne - 1
  assert denseIds[p] == id
  return denseValues[p]
```

Về mặt thuật toán, tra cứu thường có số bước hữu hạn không phụ thuộc số phần tử \(K\), miễn ID nằm trong miền bảng sparse. Nhưng nó có thêm truy cập gián tiếp so với một mảng `value[id]` trực tiếp.

### 9.3. Duyệt nhanh

```text
for i = 0 ... denseValues.length - 1:
    process(denseIds[i], denseValues[i])
```

Không cần duyệt mọi ID trống. Điều này đặc biệt hữu ích khi tần suất quét toàn bộ tập active cao.

## 10. Triển khai sparse set trong TypeScript

Bản cài đặt sau minh họa cấu trúc **một chủ sở hữu, dùng trong một tiến trình**, với ID nguyên không âm và **miền ID bị giới hạn** để tránh cấp phát không kiểm soát.

Nó sử dụng `Int32Array` cho bảng sparse; `number[]` cho danh sách ID dense; và `T[]` cho giá trị. Với dữ liệu số quy mô lớn, có thể thay `T[]` bằng typed arrays hoặc SoA để cải thiện tính liên tục vật lý và giảm chi phí object.

### 10.1. Cấu trúc và các thao tác cơ bản

```typescript
class SparseSet<T> {
  private readonly sparse: Int32Array;
  private readonly denseIds: number[] = [];
  private readonly denseValues: T[] = [];

  constructor(maxId: number) {
    if (
      !Number.isSafeInteger(maxId) ||
      maxId < 0 ||
      maxId > 1_000_000
    ) {
      throw new RangeError("maxId không hợp lệ");
    }
    this.sparse = new Int32Array(maxId + 1);
  }

  private checkId(id: number): void {
    if (
      !Number.isSafeInteger(id) ||
      id < 0 ||
      id >= this.sparse.length
    ) {
      throw new RangeError("id ngoài miền chỉ số");
    }
  }

  has(id: number): boolean {
    this.checkId(id);
    const posPlusOne = this.sparse[id];

    return (
      posPlusOne !== 0 &&
      this.denseIds[posPlusOne - 1] === id
    );
  }

  get(id: number): T | undefined {
    return this.has(id)
      ? this.denseValues[this.sparse[id] - 1]
      : undefined;
  }

  set(id: number, value: T): void {
    this.checkId(id);

    if (this.has(id)) {
      const position = this.sparse[id] - 1;
      this.denseValues[position] = value;
      return;
    }

    const position = this.denseIds.length;
    this.denseIds.push(id);
    this.denseValues.push(value);
    this.sparse[id] = position + 1;
  }

  delete(id: number): boolean {
    if (!this.has(id)) return false;

    const position = this.sparse[id] - 1;
    const lastPosition = this.denseIds.length - 1;

    if (position !== lastPosition) {
      const lastId = this.denseIds[lastPosition];
      const lastValue = this.denseValues[lastPosition];

      // Đưa phần tử cuối lấp vào ô sắp bị xóa.
      this.denseIds[position] = lastId;
      this.denseValues[position] = lastValue;
      this.sparse[lastId] = position + 1;
    }

    this.denseIds.pop();
    this.denseValues.pop();
    this.sparse[id] = 0;
    return true;
  }

  get size(): number {
    return this.denseIds.length;
  }

  *entries(): IterableIterator<Readonly<{
    id: number;
    value: T;
  }>> {
    for (let i = 0; i < this.denseIds.length; i++) {
      yield {
        id: this.denseIds[i],
        value: this.denseValues[i],
      };
    }
  }
}
```

**Giới hạn của ví dụ:** `get` trả `undefined` khi không có ID; nếu `T` tự có thể là `undefined`, nơi gọi nên dùng `has` để phân biệt. Giá trị `T` có thể là object mutable — khi đó `get` hoặc `entries` trả tham chiếu tới object ấy. Cấu trúc bảo vệ các **mảng nội bộ và chỉ mục**, nhưng không tự tạo bất biến sâu cho giá trị `T`.

Đồng thời, **không được thêm/xóa container trong lúc đang duyệt `entries()`** nếu muốn kết quả ổn định: xóa có thể di chuyển phần tử cuối vào vị trí khác và khiến iterator bỏ sót hoặc duyệt lặp một phần tử. Cần hợp đồng “không sửa cấu trúc trong lúc duyệt”, snapshot danh sách ID, hoặc trì hoãn thay đổi đến cuối pha.

### 10.2. Ví dụ sử dụng

```typescript
const velocity = new SparseSet<number>(100);

velocity.set(2, 1.5);
velocity.set(7, -2.0);
velocity.set(10, 0.25);

console.log(velocity.has(7)); // true
console.log(velocity.get(7)); // -2

velocity.set(7, -3.0); // Cập nhật giá trị, giữ ID

for (const { id, value } of velocity.entries()) {
  console.log(id, value);
}

console.log(velocity.delete(7)); // true
console.log(velocity.has(7));    // false
console.log(velocity.size);      // 2
```

Sau khi xóa ID `7`, dense array có thể chuyển ID `10` từ vị trí 2 sang vị trí 1. **Điều này đúng** vì vị trí dense không phải định danh thực thể.

### 10.3. Tại sao phải cập nhật chỉ mục khi swap-and-pop?

Giả sử:

```text
Trước:
  denseIds    = [2, 7, 10]
  denseValues = [A, B, C]
  sparse[2] = 1; sparse[7] = 2; sparse[10] = 3

Xóa ID 7:
  đưa phần tử cuối (ID 10, C) vào vị trí cũ của ID 7

Sau:
  denseIds    = [2, 10]
  denseValues = [A, C]
  sparse[2] = 1; sparse[7] = 0; sparse[10] = 2
```

Nếu quên đặt `sparse[10] = 2`, tra cứu ID `10` sẽ dùng vị trí 2 — lúc này đã nằm ngoài dense array. Đó là một lỗi **mất đồng bộ hai cấu trúc biểu diễn**.

### 10.4. Chi phí thao tác

Giả sử capacity đủ và các thao tác trên mảng động có chi phí trung bình theo mô hình:

| Thao tác | Chi phí thuật toán điển hình | Điểm cần nhớ |
| --- | --- | --- |
| `has(id)` | \(O(1)\) | Cần đọc bảng sparse; ID phải hợp lệ |
| `get(id)` | \(O(1)\) | Một phép ánh xạ và đọc dense |
| `set(id, value)` | \(O(1)\) trung bình | Append mảng có thể gây tái cấp phát từng đợt |
| `delete(id)` | \(O(1)\) | Swap-and-pop **không giữ thứ tự** |
| Duyệt `entries()` | \(O(K)\) | Chỉ đi qua các phần tử đang hoạt động |
| Bộ nhớ | \(O(U + K)\) | Bảng sparse trực tiếp tốn chỗ theo miền ID |

Ký hiệu thời gian chưa tính các chi tiết runtime, bộ nhớ đệm, thao tác GC và callback. Với cấu trúc `T[]` chứa object, độ liên tục của **các giá trị object bên dưới** không được đảm bảo chỉ vì danh sách tham chiếu nằm trong một mảng.

## 11. Sparse set không giải quyết mọi tình huống

Cấu trúc trên có ưu điểm lớn khi:

- ID là số nguyên nhỏ và có giới hạn thực tế.
- Tập active nhỏ hơn đáng kể miền ID.
- Cần cả **quét active** và **tra cứu theo ID**.
- Thêm/xóa thường xuyên, không yêu cầu giữ thứ tự dense array.

Nhưng có các trường hợp không phù hợp:

**ID thưa và rất lớn:** ID 64-bit hoặc UUID không thể dùng trực tiếp làm index của một `Int32Array` dài hàng tỷ phần tử. Có thể cần bảng băm từ ID → dense position, chỉ mục phân trang hoặc cấp ID nội bộ nhỏ riêng.

**Phải giữ thứ tự chèn hoặc thứ tự nghiệp vụ:** xóa bằng swap-and-pop làm thay đổi thứ tự. Có thể lưu thứ tự riêng, dùng cấu trúc giữ thứ tự, hoặc sắp xếp một bản sao khi xuất.

**Cần truy cập gần như mọi ID, nhiều giá trị cùng kích thước:** mảng trực tiếp có thể ít metadata hơn và lookup tốt hơn.

**Tập dữ liệu hầu như không thay đổi:** sorted vector + binary search có thể đơn giản, nhỏ gọn và đọc tốt hơn cấu trúc có chỉ mục dành cho cập nhật.

**Một ID có nhiều giá trị cùng loại:** sparse set thường mô hình một giá trị cho mỗi ID; quan hệ một–nhiều cần kiểu dữ liệu khác hoặc ID riêng cho các bản ghi con.

Đặc biệt, nếu cần lặp `Position` và `Velocity` cùng nhau, một sparse set cho từng loại không tự đảm bảo hai dense array có **cùng thứ tự ID**. Không được ghép `positionValues[i]` với `velocityValues[i]` chỉ vì `i` giống nhau.

## 12. Giao cắt tập component trong ECS

Trong Entity–Component–System (ECS), một system thường cần tập entity có **cả Position và Velocity**.

Ví dụ:

```text
Position có entity:  [1, 2, 4, 7, 10]
Velocity có entity:  [2, 7, 10]

System cập nhật vị trí cần: [2, 7, 10]
```

Một chiến lược đơn giản là **duyệt dense set nhỏ hơn**, kiểm tra phần tử trong set còn lại bằng ID:

```typescript
type Position = Readonly<{ x: number }>;

const positions = new SparseSet<Position>(1000);
const velocities = new SparseSet<number>(1000);

positions.set(1, { x: 10 });
positions.set(2, { x: 20 });
positions.set(7, { x: 70 });

velocities.set(2, 2.5);
velocities.set(7, -1.0);
velocities.set(10, 3.0);

function integrate(dt: number): void {
  for (const { id, value: velocity } of velocities.entries()) {
    const position = positions.get(id);
    if (position === undefined) continue;

    positions.set(id, {
      x: position.x + velocity * dt,
    });
  }
}
```

Đây là phép cập nhật đơn giản: nó tạo object `Position` mới nhưng chỉ thay đổi **vùng dữ liệu mà system có quyền ghi**. Nếu dữ liệu tọa độ lớn và cập nhật liên tục, có thể lưu `Position` bằng typed array và cập nhật tại chỗ trong pha xử lý được sở hữu độc quyền.

Điểm quan trọng là **join theo ID**, không theo vị trí dense.

### 12.1. Chi phí của việc join

Vòng lặp ở ví dụ:

1. Duyệt liên tiếp các entity có velocity.
2. Với mỗi ID, tra cứu position.
3. Đọc/ghi giá trị position, có thể ở vị trí không liên tiếp.

Do vậy, dù velocity được duyệt theo dense array, truy cập position có thể kém cục bộ do lookup. Nếu phần lớn hệ thống chạy cùng một truy vấn thành phần, ECS kiểu **archetype/chunk** có thể nhóm các entity sở hữu chung bộ component vào một vùng liên tiếp hơn, giúp giảm lookup.

**Sparse set và archetype storage là hai lựa chọn thiết kế ECS khác nhau**. Một lựa chọn phù hợp cho thêm/xóa component linh hoạt có thể không tối ưu cho các hệ thống thường xuyên duyệt tập component cố định.

### 12.2. Đổi component và thay đổi tập entity

Khi thêm/xóa `Velocity`, entity có thể xuất hiện hoặc biến mất khỏi tập mà `MovementSystem` xử lý. Nếu system đang duyệt `velocities.entries()`, việc xóa giữa vòng lặp có thể làm thay đổi dense ordering.

Một cách quản lý là:

- Hoàn tất pha cập nhật trên tập được xác định.
- Thu thập yêu cầu thêm/xóa trong **command buffer**.
- Áp dụng các thay đổi cấu trúc sau pha đó.

Cách này thuận lợi cho việc giữ quyền sở hữu, tính xác định và tránh iterator invalidation.

## 13. Định danh, generation và việc tái sử dụng slot

Trong ECS, một số engine dùng **entity handle** gồm:

```text
EntityHandle = (index, generation)
```

Giả sử slot `index = 42` từng thuộc entity A. Sau khi A bị xóa, slot 42 được dùng cho entity B. Nếu nơi khác chỉ giữ số 42, nó có thể **nhận nhầm B là A**.

Một handle có generation giúp phát hiện:

```text
A: (index=42, generation=3)
A bị xóa → slot 42 được trả lại
B: (index=42, generation=4)

Handle cũ (42,3) phải bị coi là không hợp lệ.
```

Sparse set ví dụ ở phần 10 **chỉ lưu ID nguyên**, không tự xử lý generation. Nếu ID có thể được tái sử dụng, phần quản lý thực thể phải:

1. Kiểm tra generation khi nhận handle.
2. Xóa component cũ trước khi cấp slot cho entity mới.
3. Phân biệt handle runtime với **business ID bền vững** nếu dữ liệu lưu vào database hoặc truyền qua mạng.
4. Quy định khi generation tràn miền số và không được lặp lại một cách không kiểm soát.

Không nên coi vị trí dense, index ECS và business ID là cùng một khái niệm.

## 14. Ma trận thưa: COO, CSR và CSC

Dense/sparse không chỉ áp dụng cho entity hoặc component. Một ma trận có hàng triệu ô nhưng rất ít giá trị khác 0 cũng là bài toán lưu trữ thưa.

Ví dụ ma trận \(3 \times 4\):

\[
A =
\begin{bmatrix}
10 & 0 & 0 & 20\\
0 & 0 & 0 & 0\\
0 & 30 & 0 & 0
\end{bmatrix}
\]

Mảng dense có 12 giá trị; chỉ 3 giá trị khác 0.

### 14.1. Coordinate format (COO)

COO lưu các bộ:

```text
(row, col, value)
(0, 0, 10)
(0, 3, 20)
(2, 1, 30)
```

Ưu điểm: dễ hiểu, thuận tiện xây dựng từ danh sách tọa độ. Nhược điểm: metadata hàng/cột đi kèm từng giá trị; tìm kiếm hàng hoặc nhân ma trận có thể cần sắp xếp/chuyển đổi.

### 14.2. Compressed Sparse Row (CSR)

CSR lưu:

```text
rowPtr  = [0, 2, 2, 3]
colIdx  = [0, 3, 1]
values  = [10, 20, 30]

Hàng 0: [rowPtr[0], rowPtr[1]) = [0, 2)
        → (col 0, 10), (col 3, 20)

Hàng 1: [2, 2) → không có phần tử khác 0

Hàng 2: [2, 3) → (col 1, 30)
```

**Bất biến CSR:**

- `rowPtr.length = numberOfRows + 1`.
- `rowPtr[0] = 0`; phần tử cuối bằng số nonzero được lưu.
- `rowPtr` không giảm; mỗi đoạn xác định các giá trị của một hàng.
- `colIdx.length = values.length`.
- Mỗi `colIdx` nằm trong miền cột hợp lệ.
- Chính sách về tọa độ trùng phải được định nghĩa: gộp, cộng hay từ chối.

CSR thường thuận lợi khi **duyệt theo hàng**, ví dụ phép nhân ma trận–vector. **CSC (Compressed Sparse Column)** là cấu trúc tương tự theo cột, phù hợp thao tác hướng cột.

### 14.3. Ví dụ nhân CSR với vector

```typescript
type CsrMatrix = Readonly<{
  rows: number;
  cols: number;
  rowPtr: Int32Array;
  colIdx: Int32Array;
  values: Float64Array;
}>;

function multiplyCsrVector(
  a: CsrMatrix,
  x: Float64Array
): Float64Array {
  // Giả định CSR đã được validate về mọi bất biến.
  if (x.length !== a.cols) {
    throw new Error("Chiều vector không khớp");
  }

  const result = new Float64Array(a.rows);

  for (let row = 0; row < a.rows; row++) {
    let sum = 0;
    for (
      let p = a.rowPtr[row];
      p < a.rowPtr[row + 1];
      p++
    ) {
      sum += a.values[p] * x[a.colIdx[p]];
    }
    result[row] = sum;
  }

  return result;
}
```

Hàm minh họa ưu thế của CSR: vòng lặp chỉ đi qua các phần tử có lưu, không kiểm tra từng số 0 của ma trận đầy đủ. Nhưng vector `x` có thể bị truy cập không liên tiếp theo `colIdx`, và số thực có sai số phụ thuộc thứ tự cộng.

**Lưu ý tính đúng đắn:** ví dụ giả định ma trận CSR đã được kiểm tra từ trước. Khi nhận dữ liệu từ file/API, cần validator kiểm tra kích thước, chỉ số, thứ tự `rowPtr`, giá trị số, giới hạn số phần tử và khả năng tràn số của chỉ mục.

### 14.4. So sánh byte payload

Với ma trận ví dụ, giả sử giá trị dùng 8 byte và chỉ số dùng 4 byte:

- Dense: \(3 \times 4 \times 8 = 96\) byte.
- CSR: `values` 3×8 = 24 byte, `colIdx` 3×4 = 12 byte, `rowPtr` 4×4 = 16 byte. Tổng **52 byte** payload.

Ở ma trận nhỏ này, khác biệt không quá quan trọng so với overhead đối tượng. Với ma trận rất lớn, mật độ thấp và phép nhân dựa trên số nonzero, lợi ích có thể đáng kể.

Mặt khác, truy cập ngẫu nhiên vào một ô của CSR không nhất thiết nhanh như `dense[row * cols + col]`; cần tìm cột trong đoạn hàng. Thêm/xóa phần tử giữa các đoạn cũng có thể tốn chi phí dời mảng. Nếu ma trận gần như đầy đủ, dense storage thường có lợi hơn.

## 15. Dữ liệu rỗng có ý nghĩa nghiệp vụ: số 0 hay “không có”?

Một hệ thống cần phân biệt:

- **Giá trị bằng 0:** component tồn tại và có giá trị số 0.
- **Không có component:** entity không mang loại component đó.
- **Chưa biết:** dữ liệu chưa được tải, chưa đo hoặc bị ẩn theo quyền.
- **Giá trị mặc định:** có thể được tính khi đọc nhưng không nhất thiết được lưu.

Ví dụ trong ECS:

```text
Entity A có Velocity = 0
Entity B không có Velocity
```

Nếu một system chỉ xử lý entity **có** Velocity, A thuộc tập và B không thuộc. Nếu dùng `0` làm sentinel “không có”, hệ thống sẽ nhầm A với B.

Với ma trận thưa, người ta thường quy ước **các ô không lưu có giá trị 0**. Quy ước này phù hợp đại số tuyến tính, nhưng không thể tự áp đặt cho dữ liệu nghiệp vụ có ý nghĩa riêng của “không có” hoặc “chưa biết”. Nếu cần phân biệt, phải lưu **presence mask**, trạng thái hoặc cấu trúc tùy chọn rõ ràng.

### 15.1. Quy tắc đặt sentinel

Khi dùng `0`, `-1`, `null` hoặc `undefined` làm sentinel, cần bảo đảm sentinel **không phải một giá trị hợp lệ** của miền dữ liệu, hoặc có thêm metadata nhận biết.

Trong ví dụ sparse set, `sparseIndex[id] = 0` là sentinel an toàn vì chỉ số dense hợp lệ được mã hóa thành `index + 1`, luôn lớn hơn 0. **Đó là thiết kế của cấu trúc chỉ mục, không phải quy tắc về giá trị Velocity.**

## 16. Thêm/xóa, thay đổi kích thước và phân mảnh

Một cấu trúc dense có thể quản lý xóa theo nhiều cách:

| Cách xóa | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Shift left**: dời các phần tử phía sau | Giữ thứ tự | Có thể \(O(K)\) khi xóa đầu |
| **Swap-and-pop**: lấy cuối lấp ô xóa | Thường \(O(1)\) | Thứ tự bị thay đổi |
| **Tombstone**: đánh dấu ô đã xóa | Giữ vị trí các phần tử còn lại trong lúc chưa compact | Tạo lỗ, làm vòng lặp phải bỏ qua |
| **Free list**: tái sử dụng ô trống | Giảm cấp phát/tăng trưởng không cần thiết | Cần quản lý vòng đời ID và kiểm tra stale reference |
| **Chunked pages** | Có thể tăng trưởng từng trang, không phải cấp một mảng lớn | Nhiều lớp ánh xạ, tăng chi phí quản lý |

**Tombstone** phù hợp khi cần giữ vị trí tạm thời hoặc không thể di chuyển phần tử ngay. Nhưng nếu để tỷ lệ tombstone tăng cao, vòng lặp phải duyệt nhiều slot trống, làm mất ưu điểm của dense iteration. Có thể cần bước **compaction** khi đạt ngưỡng, với hợp đồng cập nhật mọi tham chiếu vị trí.

### 16.1. Giá trị ID ổn định không có nghĩa địa chỉ bộ nhớ ổn định

Nếu hệ thống compact hoặc swap các phần tử trong mảng, vị trí vật lý thay đổi. Mọi thành phần khác phải dùng ID/handle để truy cập thay vì giữ index cũ, hoặc có cơ chế cập nhật index/phiên bản phù hợp.

Với typed arrays, tăng dung lượng có thể yêu cầu cấp buffer mới và sao chép dữ liệu. Vì vậy mô hình chi phí nên tính cả **capacity dự phòng, mức tăng trưởng và tần suất resize**.

### 16.2. Chọn ngưỡng compact bằng số liệu

Ví dụ hệ thống có 1.000.000 slot nhưng chỉ 250.000 slot còn sống, 75% tombstone. Một full scan sẽ lãng phí phần lớn lượt kiểm tra. Tuy nhiên, compact ngay sau mỗi lần xóa cũng có thể tốn CPU hơn mức cần thiết.

Có thể theo dõi:

- Tỷ lệ slot hoạt động.
- Số byte bị giữ bởi tombstone.
- Thời gian quét và tỷ lệ branch miss nếu đo được.
- Thời gian compact và số reference/index cần cập nhật.
- Tần suất thêm/xóa, đặc biệt theo pha của workload.

Chỉ sau đó mới chọn ngưỡng compact phù hợp.

## 17. Khi kết hợp dense layout với SoA và batch

Một danh sách object:

```typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 3, y: 4, vx: 0, vy: -1 },
];
```

Dễ đọc và thuận tiện truyền object, nhưng object của JavaScript có thể nằm ở nhiều vùng nhớ; một `Particle[]` không đảm bảo các trường số của mọi object được đóng gói liên tiếp.

Một kiểu **Structure of Arrays (SoA)**:

```typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function updatePositions(
  columns: ParticleColumns,
  dt: number
): void {
  const n = columns.x.length;

  if (
    columns.y.length !== n ||
    columns.vx.length !== n ||
    columns.vy.length !== n
  ) {
    throw new Error("Độ dài các cột không nhất quán");
  }

  for (let i = 0; i < n; i++) {
    columns.x[i] += columns.vx[i] * dt;
    columns.y[i] += columns.vy[i] * dt;
  }
}
```

Dữ liệu x/vx và y/vy có thể được đọc tuần tự; vòng lặp chỉ đụng vào những cột cần thiết. Đây là lý do SoA thường hữu ích cho xử lý số theo lô, nhưng:

- `Readonly<...>` của TypeScript **không biến typed array thành bất biến tại runtime**. Hàm `updatePositions` cố ý thay đổi các buffer, nên phải có **quyền sở hữu vùng ghi**.
- Mọi cột phải biểu diễn cùng **thứ tự particle**, có cùng độ dài và đồng bộ khi thêm/xóa.
- SoA không tự động vector hóa hoặc nhanh hơn trong mọi workload. Nếu thao tác luôn cần toàn bộ trường của một object duy nhất, layout kiểu AoS có thể thuận lợi hơn.
- Khi thêm quan hệ ID → dense index, phải quản lý đúng mapping sau swap, compact và resize.

### 17.1. Dense phần tính, sparse phần định danh

Một mẫu phổ biến:

```text
sparseIndex[entityId] → densePosition

entityIds:    [E2, E7, E10]
posX:         [ x2, x7, x10 ]
posY:         [ y2, y7, y10 ]
velocityX:    [vx2, vx7, vx10]
velocityY:    [vy2, vy7, vy10]
```

Cấu trúc có thể đáp ứng:

- Tra cứu theo ID bằng bảng sparse.
- Duyệt tất cả entity hoạt động qua các mảng dense.
- Truy cập một số cột liên tiếp khi update.
- Không dành giá trị component cho mọi entity ID.

Điều kiện: **mọi cột cùng vị trí dense phải thuộc cùng entity**. Nếu xóa một entity bằng swap-and-pop, phải swap **toàn bộ cột liên quan** và cập nhật chỉ mục của ID được đưa vào vị trí trống.

## 18. Đồng thời và quyền sở hữu vùng lưu trữ

Dữ liệu dày đặc, sparse set hay bitset **không tự bảo đảm thread safety**. Hai tác vụ cùng sửa `denseIds`, `denseValues` và `sparseIndex` có thể quan sát trạng thái trung gian không nhất quán.

Ví dụ khi thêm ID:

```text
Bước 1: push denseIds
Bước 2: push denseValues
Bước 3: set sparseIndex[id]

Nếu thread khác đọc giữa các bước,
nó có thể thấy mảng/ánh xạ chưa đồng bộ.
```

Trong JavaScript chạy trong một event loop bình thường, những đoạn code đồng bộ liên tiếp không bị callback JS khác chen giữa theo cách đa luồng thông thường. Nhưng qua Web Workers, `SharedArrayBuffer`, native modules hoặc hệ thống đa luồng khác, quyền truy cập đồng thời phải được thiết kế rõ.

Các chiến lược:

1. **Một chủ sở hữu vùng lưu trữ:** worker/system duy nhất được quyền thay đổi nó.
2. **Pha đọc và pha ghi:** hoàn tất các lần đọc trước khi áp dụng thay đổi cấu trúc.
3. **Command buffer:** thu thập thêm/xóa rồi commit ở điểm đồng bộ.
4. **Partition:** chia dữ liệu thành các chunk mà mỗi worker sở hữu độc quyền trong một pha.
5. **Snapshot/version:** các tác vụ đọc phiên bản ổn định, tác vụ ghi xuất phiên bản mới.
6. **Khóa/atomic thích hợp:** khi buộc phải chia sẻ vùng ghi, dùng cơ chế đồng bộ phù hợp với ngôn ngữ và nền tảng.

**Dữ liệu bất biến ở biên và vùng làm việc mutable có owner** có thể kết hợp với cả dense và sparse layout. Thiết kế đúng cần đồng thời trả lời **ai được đọc**, **ai được ghi**, **khi nào được di chuyển/compact dữ liệu** và **lúc nào kết quả được công bố**.

## 19. Các yếu tố làm benchmark dễ sai lệch

Một kết quả benchmark chỉ có ích nếu phản ánh thao tác thật. Để so sánh dense/sparse, cần xác định:

- **Kích thước miền ID \(U\)** và số phần tử hoạt động \(K\).
- **Phân bố ID:** tập trung thành dải, ngẫu nhiên, hay có những lỗ lớn?
- **Kiểu giá trị:** số nguyên, float32, struct 16 byte hay object nhiều tham chiếu?
- **Mẫu thao tác:** tỷ lệ duyệt, `has/get`, chèn, xóa, cập nhật và join component.
- **Kích thước batch:** 100, 10.000 hay một triệu phần tử mỗi lượt?
- **Ngôn ngữ/runtime:** JS typed arrays, JS Map, Rust, C++ hoặc JVM có cách bố trí khác nhau.
- **Bộ nhớ đỉnh và GC:** phải tính cả capacity và chi phí sinh dữ liệu tạm.
- **Kiểm soát môi trường:** warm-up, JIT, CPU scaling, luồng nền và số lượt chạy.
- **Kết quả có đúng không:** mọi triển khai phải trả cùng dữ liệu/ý nghĩa mới được so tốc độ.

### 19.1. Một ma trận benchmark hợp lý

| Kịch bản | \(U\) | \(K\) | Tác vụ chính | Điều muốn quan sát |
| --- | ---: | ---: | --- | --- |
| A: gần đầy | 100.000 | 95.000 | Duyệt và cập nhật toàn bộ | Dense array có lợi không? |
| B: rất thưa | 1.000.000 | 10.000 | Duyệt active | Chi phí quét ô trống |
| C: tra cứu ngẫu nhiên | 1.000.000 | 10.000 | 100.000 truy vấn theo ID | Direct index, sparse set, Map |
| D: churn lớn | 100.000 | 20.000 | Thêm/xóa liên tục | Swap-and-pop, tombstone, GC |
| E: join component | 100.000 | 30.000 và 10.000 | Giao cắt Position/Velocity | Chi phí lookup và tính cục bộ |
| F: ID cực rộng | 1 tỷ hoặc UUID | 10.000 | Lookup + duyệt | Hash map so với cấp bảng index lớn |

Không phải mọi cấu trúc đều hợp lệ cho mọi kịch bản: **không nên cố cấp một sparse index `Int32Array` một tỷ phần tử chỉ để benchmark**. Hãy ghi nhận rằng mô hình này không phù hợp vì chi phí miền chỉ số và so bằng phương án thực tế có thể triển khai.

### 19.2. Chỉ số nên thu thập

- Thời gian/throughput cho từng thao tác đại diện.
- Độ trễ p50/p95/p99 nếu ứng dụng cần phản hồi tương tác.
- Dung lượng bộ nhớ trước/sau khi tải và bộ nhớ đỉnh.
- Số cấp phát, GC pause và capacity dự phòng.
- Cache misses/bandwidth nếu công cụ và nền tảng hỗ trợ.
- Chi phí xây index ban đầu, thêm/xóa và compact.
- Khả năng tái hiện kết quả và độ phức tạp duy trì bất biến.

Nếu workload phần lớn là đọc tuần tự, nên đo đọc tuần tự. Nếu ứng dụng quan trọng là xử lý event có thứ tự và phải giữ ID, không nên chỉ chạy benchmark nhân số thực trên một mảng.

## 20. Những ngộ nhận thường gặp

**“Dense luôn nhanh hơn sparse.”** Sai. Dense thuận lợi cho duyệt các giá trị đã đóng gói, nhưng có thể lãng phí dung lượng và lượt truy cập nếu phải duyệt miền ID gần như trống. Sparse storage có thể nhanh hơn với dữ liệu rất thưa và workload phù hợp.

**“Sparse luôn tiết kiệm bộ nhớ.”** Không. Một hash map với nhiều metadata hoặc sparse set có bảng chỉ mục rất lớn có thể dùng nhiều RAM hơn mảng trực tiếp, nhất là khi dữ liệu gần đầy.

**“Dense nghĩa là mọi entity đều phải có component.”** Không. Dense array có thể chỉ chứa những entity hoạt động; bảng ID riêng hoặc sparse index xác định mỗi giá trị thuộc entity nào.

**“Lưu vào `number[]` là đã có vùng float liên tiếp.”** Không thể mặc định như vậy trong JavaScript. Typed arrays có hợp đồng lưu phần tử nhị phân rõ ràng hơn.

**“Sparse set dùng `O(1)` nên luôn nhanh hơn Map.”** `O(1)` mô tả xu hướng thuật toán, không quyết định hệ số, cache miss, CPU cache hay chi phí bộ nhớ. Với ID cực rộng, bảng sparse thậm chí không khả thi.

**“Vị trí dense là ID của entity.”** Sai. Swap-and-pop hoặc compact thay đổi vị trí, còn ID phải được giữ đúng theo hợp đồng vòng đời.

**“Xóa phần tử rồi giữ index cũ vẫn an toàn.”** Có thể trỏ sang entity khác sau khi slot được tái sử dụng. Cần handle/generation hoặc cơ chế định danh phù hợp.

**“Hai dense array của hai component có cùng index là cùng entity.”** Không đúng nếu các tập component và thứ tự lưu khác nhau. Phải join theo ID hoặc có archetype/chunk đảm bảo đồng bộ vị trí theo hợp đồng.

**“Không lưu giá trị nghĩa là giá trị bằng 0.”** Chỉ đúng khi miền dữ liệu quy định vắng mặt tương đương 0, như nhiều ma trận thưa. Với nghiệp vụ, “không có”, “chưa biết” và 0 có thể là ba trạng thái khác nhau.

**“SoA tự động dùng SIMD.”** Không. SIMD phụ thuộc compiler/runtime, loại dữ liệu, alignment, vector width, nhánh và môi trường thực thi; cần quan sát kết quả thực tế.

**“Bất biến dữ liệu làm cho thao tác dense/sparse thread-safe.”** Snapshot bất biến dễ chia sẻ để đọc, nhưng cấu trúc đang thêm/xóa và các vùng buffer mutable vẫn cần quản lý quyền ghi và đồng bộ.

## 21. Quy trình chọn cách lưu cho một tính năng

Một quy trình có thể áp dụng khi thiết kế hoặc refactor:

1. **Xác định dữ liệu logic:** có bao nhiêu entity, ID có phạm vi nào, giá trị mặc định và giá trị vắng mặt có ý nghĩa gì?
2. **Đo mật độ:** ước lượng \(U\), \(K\), phân bố ID và khả năng chúng thay đổi theo thời gian.
3. **Liệt kê thao tác:** tỷ lệ full scan, lookup theo ID, cập nhật ngẫu nhiên, chèn/xóa, join, range query.
4. **Xác định hợp đồng định danh:** ID có bền vững không, có generation không, có được đổi thứ tự và compact không?
5. **Lập mô hình bộ nhớ:** payload giá trị + ID + index/bitmap + capacity + overhead cấp phát.
6. **Đặt giới hạn an toàn:** max ID, số phần tử, kích thước buffer, kiểm tra chỉ số và điều kiện khi đạt capacity.
7. **Chọn vài phương án khả thi:** ví dụ direct array, packed pairs, Map hoặc sparse set; không nhất thiết thử mọi cấu trúc.
8. **Xác minh bất biến và quyền sở hữu:** thêm/xóa không làm lệch ID/value, không lộ vùng mutable sang thành phần khác.
9. **Benchmark đúng workload:** dùng dữ liệu đại diện và kiểm tra kết quả đầu ra giữa các phương án.
10. **Ghi lại lý do lựa chọn:** quyết định dựa trên số liệu nào, ngưỡng nào cần theo dõi khi hệ thống phát triển.

Ví dụ một hệ thống ban đầu có 80% entity có Velocity nhưng về sau chỉ 2% dùng Velocity có thể cần đánh giá lại. Kiến trúc nên giữ interface truy cập và hợp đồng ID tách khỏi layout vật lý để việc thay đổi bên trong ít ảnh hưởng nơi gọi.

## 22. Bài tập thực hành

### Bài tập 1: Tính mật độ và chi phí sơ bộ

Một hệ thống có 500.000 ID hợp lệ, 15.000 ID đang có component. Mỗi component có payload 24 byte. ID/index dùng 4 byte.

**Yêu cầu:** Tính mật độ, payload của mảng trực tiếp, packed pairs và sparse set với bảng chỉ mục trực tiếp. Chưa tính overhead runtime.

**Gợi ý:**

\[
d = 15\,000 / 500\,000 = 3\%.
\]

Mảng trực tiếp khoảng 12 MB, packed pairs khoảng 0,42 MB; sparse set có bảng index khoảng 2 MB cộng packed pairs khoảng 0,42 MB. Kết quả là mô hình payload, không phải số RAM đo được.

### Bài tập 2: Mô phỏng xóa bằng swap-and-pop

Cho:

```text
denseIds    = [4, 9, 15, 20]
denseValues = [A, B, C, D]

sparse[4]  = 1
sparse[9]  = 2
sparse[15] = 3
sparse[20] = 4
```

**Yêu cầu:** Xóa ID 9 bằng swap-and-pop. Viết lại ba cấu trúc và chứng minh rằng lookup của ID 20 vẫn đúng.

**Gợi ý:** Đưa ID 20 và giá trị D vào vị trí 1 (index 0-based), sau đó đặt `sparse[20] = 2`, `sparse[9] = 0` và pop phần tử cuối. Thứ tự trở thành `[4, 20, 15]`.

### Bài tập 3: Chọn cấu trúc cho UID rất rộng

Ứng dụng có 5.000 thiết bị đang kết nối. Mỗi thiết bị có khóa UUID và cập nhật vài lần mỗi phút.

**Yêu cầu:** Đánh giá vì sao bảng index trực tiếp theo giá trị số của UUID không khả thi; đề xuất cách lưu và tra cứu.

**Gợi ý:** Dùng Map/hash map từ ID → vị trí hoặc giá trị, hoặc cấp một handle nội bộ nhỏ cho từng kết nối và quản lý mapping UUID/handle. Cần quy tắc giải phóng, tái sử dụng và tránh stale handle.

### Bài tập 4: Lựa chọn với workload quét hàng triệu phần tử

Một mô phỏng có 2 triệu entity nhưng chỉ 30.000 entity mang component `Acceleration`. `PhysicsSystem` tính vận tốc cho toàn bộ entity có Acceleration mỗi frame.

**Yêu cầu:** So sánh mảng trực tiếp, Map và sparse set. Nêu trường hợp nào cache locality của sparse set có thể không đạt như kỳ vọng.

**Gợi ý:** Sparse set giúp chỉ duyệt 30.000 phần tử. Nhưng khi từng ID cần tra cứu `Velocity` ở một cấu trúc khác có thứ tự khác, lookup ngẫu nhiên có thể trở thành nút thắt. Có thể xem xét archetype hoặc grouping nếu workload phù hợp.

### Bài tập 5: Chuyển ma trận sang CSR

Với ma trận:

```text
[0 5 0 0]
[7 0 0 8]
[0 0 0 0]
```

**Yêu cầu:** Viết `rowPtr`, `colIdx` và `values` cho CSR, giữ các cột trong mỗi hàng theo thứ tự tăng dần.

**Gợi ý:** `rowPtr = [0, 1, 3, 3]`, `colIdx = [1, 0, 3]`, `values = [5, 7, 8]`.

### Bài tập 6: Phân biệt ô 0 với ô vắng mặt

Trong ECS, entity A có `Velocity = 0`, entity B không có component `Velocity`.

**Yêu cầu:** Giải thích vì sao không thể dùng 0 làm sentinel nếu hai trường hợp cần hành vi khác nhau. Thiết kế một phép truy vấn có kết quả gồm trạng thái tồn tại và giá trị.

**Gợi ý:** Dùng `has(entityId)` + `get(entityId)`, hoặc kiểu kết quả `{ found: true, value: 0 } | { found: false }`.

### Bài tập 7: Kiểm tra quyền ghi của SoA

Một system giữ bốn typed arrays `x`, `y`, `vx`, `vy`. Một worker muốn duyệt một nửa số entity và worker khác muốn duyệt nửa còn lại.

**Yêu cầu:** Nêu các ràng buộc để tránh ghi trùng và làm mất đồng bộ cột.

**Gợi ý:** Phân chia các khoảng index không chồng lấp nếu dữ liệu thực sự được chia sẻ; không compact/thêm/xóa trong lúc đang xử lý; có điểm đồng bộ để áp dụng thay đổi cấu trúc. `SharedArrayBuffer` cần được sử dụng theo đúng mô hình đồng bộ của nền tảng.

### Bài tập 8: Đánh giá ngưỡng chuyển đổi layout

Một module bắt đầu có mật độ 5%, sau vài tháng lên 90%. Hầu hết thao tác là tra cứu ngẫu nhiên; thỉnh thoảng có quét toàn bộ.

**Yêu cầu:** Đề xuất số liệu cần đo trước khi đổi từ sparse set sang direct array, và rủi ro khi thay đổi layout.

**Gợi ý:** Đo RAM/capacity, lookup latency, thời gian full scan, chi phí chuyển đổi, số ID tối đa, tính đúng đắn của mapping và các cache/index ở nơi gọi. Không đổi chỉ dựa trên mật độ.

## 23. Checklist trước khi tối ưu cấu trúc lưu trữ

- **Mật độ:** đã phân biệt \(U\) và \(K\), tránh chỉ nhìn số lượng bản ghi?
- **Định danh:** ID có ổn định, có phạm vi và generation phù hợp, không phụ thuộc dense position?
- **Kiểu truy cập:** workload ưu tiên scan, lookup, insert/delete hay join?
- **Biểu diễn giá trị vắng mặt:** absent, 0, null và default có được phân biệt?
- **Bố trí vật lý:** typed array, object array, pointer-based nodes hay packed values?
- **Chi phí bộ nhớ:** đã tính index, bitmap, capacity, overhead và resize?
- **Cập nhật cấu trúc:** swap-and-pop/tombstone/compaction có duy trì bất biến không?
- **Giao cắt component:** có join bằng ID hoặc invariant cùng hàng rõ ràng?
- **Quyền sở hữu:** ai được ghi, khi nào được compact, có iterator đang chạy không?
- **Đồng thời:** có pha/khóa/command buffer hoặc snapshot khi cần?
- **Đo lường:** benchmark có dữ liệu đại diện và kiểm tra tính đúng đắn?
- **Khả năng thay thế:** interface có tách hợp đồng dữ liệu khỏi layout nội bộ để thay đổi khi workload biến động?

## 24. Ghi nhớ

**Dày đặc và thưa không phải hai nhãn đủ để đánh giá một cấu trúc.** Hãy làm rõ **dữ liệu logic thưa đến đâu**, **giá trị vật lý được đặt ở đâu**, **chi phí tra cứu theo ID** và **các thao tác chính**.

- **Dense array/SoA** thường thuận lợi khi phần lớn công việc là duyệt, tính toán và cập nhật các giá trị được đóng gói liên tiếp.
- **Hash map, sorted pairs, bitset và biểu diễn sparse** thích hợp khi không gian ID rộng hoặc phần lớn vị trí không có dữ liệu.
- **Sparse set** kết hợp *duyệt vùng dense* với *tra cứu ID qua sparse index*, nhưng bảng chỉ mục vẫn có chi phí theo miền ID và xóa swap-and-pop không giữ thứ tự.
- **CSR/COO/CSC** thể hiện cùng tư duy trên ma trận: chỉ lưu tọa độ có ý nghĩa và chọn định dạng theo phép toán chính.
- **Định danh, generation, quyền sở hữu và tính nhất quán của nhiều mảng** là điều kiện đúng đắn; cache locality và SIMD chỉ mang lại lợi ích khi điều kiện ấy đã được giữ.
- **Đo theo workload thật** quan trọng hơn các khẳng định tuyệt đối như “dense luôn nhanh” hay “sparse luôn ít RAM”.

Đó là cách tư duy của **DATA_ORIENTED_PROGRAMMING**: biểu diễn dữ liệu và hợp đồng rõ ràng, tách xử lý khỏi mô hình lưu trữ, giới hạn mutation vào vùng có chủ sở hữu, rồi chọn layout dựa trên dữ liệu, phần cứng và phép đo thực tế — để đạt **cả tính đúng đắn lẫn hiệu năng phù hợp**.

