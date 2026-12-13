# Mô tả mẫu truy cập: đọc, ghi, quét, tìm kiếm và tổng hợp

Trong **Data-Oriented Programming (DOP)**, hiểu dữ liệu nghĩa là biết nó có cấu trúc, hợp đồng và luồng biến đổi nào. Khi phân tích bài toán theo hướng **Data-Oriented Design (DOD)**, ta cần thêm một câu hỏi: **chương trình thực sự truy cập những phần nào của dữ liệu, theo thứ tự và tần suất ra sao?** Đây là bước nối giữa thiết kế dễ hiểu, giảm trạng thái biến đổi với tổ chức bộ nhớ, tính cục bộ (*locality*), xử lý theo lô, ECS và SIMD.

Một mô hình dữ liệu có thể trông hợp lý trên sơ đồ lớp nhưng hoạt động chậm nếu thao tác phổ biến phải đi qua nhiều đối tượng phân tán, quét dữ liệu không cần thiết hoặc cấp phát lặp lại. Ngược lại, một cách bố trí rất nhanh cho vòng lặp tính toán có thể gây khó khăn cho tìm kiếm, cập nhật hoặc kiểm tra hợp đồng. **Mẫu truy cập** (*access pattern*) giúp đưa quyết định từ phỏng đoán về cấu trúc sang quan sát về công việc cần thực hiện.

## 1. Mẫu truy cập là gì?

Mẫu truy cập mô tả **ai dùng dữ liệu nào, dùng để làm gì, truy cập theo cách nào, bao nhiêu lần và trong điều kiện gì**. Một mô tả đủ tốt phải cho thấy cả thao tác logic (chẳng hạn "lấy nhiệt độ trung bình trong một giờ") và thao tác thực tế (xác định khoảng thời gian, đọc các mẫu cần thiết, cộng dồn rồi chia cho số lượng).

Hãy phân biệt ba lớp:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Nghiệp vụ** | Người dùng hoặc hệ thống muốn kết quả gì? | "Xem nhiệt độ trung bình của thiết bị A trong 1 giờ qua." |
| **Truy cập logic** | Cần lấy và biến đổi dữ liệu thế nào? | Tìm các mẫu của A trong khoảng thời gian rồi tính tổng và số mẫu. |
| **Truy cập vật lý** | Dữ liệu nào được nạp/ghi, liên tục hay rải rác? | Tìm mốc đầu trong chuỗi theo thời gian, đọc liên tiếp trường nhiệt độ rồi cộng dồn. |

Hai hệ thống cùng giải quyết một nghiệp vụ có thể chọn bố trí dữ liệu khác nhau nếu một bên chủ yếu lấy từng bản ghi, bên còn lại chủ yếu xử lý hàng triệu giá trị theo lô.

**Lưu ý về thuật ngữ:** đọc, ghi, quét, tìm kiếm và tổng hợp là các **nhãn phân tích chồng lấn**, không phải năm thao tác hoàn toàn loại trừ nhau. Tìm kiếm thường kéo theo đọc; tổng hợp thường kéo theo quét; cập nhật có thể vừa đọc vừa ghi.

## 2. Năm nhóm truy cập cần nhận diện

### 2.1. Đọc (*read*)

Đọc là lấy dữ liệu đã có để sử dụng. Cần hỏi rõ **đọc bản ghi nào, trường nào, bao nhiêu bản ghi và có cần thứ tự không**.

- **Đọc điểm (point read):** lấy một bản ghi đã xác định, chẳng hạn trạng thái của thiết bị có `deviceId = "A"`.
- **Đọc một phần (projection):** chỉ cần `temperatureC` và `timestampMs`, không cần mô tả thiết bị, nhãn hay ảnh.
- **Đọc tuần tự:** đi qua các giá trị liền nhau theo chỉ số; có thể thuận lợi cho cache và bộ tiền nạp (*prefetch*) của CPU.
- **Đọc ngẫu nhiên:** truy cập các vị trí khó dự đoán, ví dụ đi theo chuỗi con trỏ hoặc nhiều khóa phân tán; có thể gây thêm lần trượt cache.

Một truy vấn trả về một bản ghi **không mặc nhiên** chỉ đọc một vị trí bộ nhớ. Nếu không có chỉ mục phù hợp, hệ thống có thể phải kiểm tra rất nhiều bản ghi để tìm kết quả.

### 2.2. Ghi (*write*)

Ghi bao gồm **thêm mới**, **cập nhật**, **xóa** và **đọc–sửa–ghi** (*read–modify–write*). Cần tách các kiểu vì chúng đặt áp lực khác nhau lên dữ liệu:

- **Append:** liên tục thêm mẫu mới vào cuối chuỗi, thuận lợi khi vùng lưu trữ có khả năng mở rộng theo lô.
- **Cập nhật tại chỗ:** thay đổi một phần tử đã có, giảm tạo bản sao nhưng cần quy tắc sở hữu và đồng bộ rõ ràng.
- **Cập nhật nhiều trường:** thay đổi `positionX` và `positionY` cùng nhau; cần tránh trạng thái mà một trường mới, trường kia còn cũ nếu yêu cầu tính nhất quán.
- **Ghi cạnh tranh:** nhiều tác vụ cùng sửa một thực thể hay cùng một vùng dữ liệu; phải xét tranh chấp, khóa, atomic operation hoặc chia vùng sở hữu.

Đặc biệt ghi **có thể làm hỏng lợi ích của một chỉ mục đọc**: mỗi bản ghi mới phải cập nhật thêm cấu trúc chỉ mục, bộ đệm tổng hợp hoặc vị trí sắp xếp. Thiết kế tối ưu cho đọc thường có thêm chi phí ghi.

### 2.3. Quét (*scan*)

Quét là duyệt **một tập phần tử theo trình tự** để kiểm tra điều kiện hoặc thực hiện phép tính. Phân biệt:

- **Quét toàn bộ:** đọc mọi bản ghi, ví dụ kiểm tra toàn bộ cảm biến để phát hiện giá trị vượt ngưỡng.
- **Quét theo khoảng:** chỉ duyệt một đoạn, ví dụ thời gian từ 10:00 đến trước 11:00.
- **Quét có điều kiện:** đi qua một vùng và bỏ qua các phần tử không thỏa điều kiện.

Quét không nhất thiết là xấu. Khi cần xử lý phần lớn dữ liệu, **quét tuần tự các trường cần thiết** có thể hiệu quả hơn nhiều lần tra cứu ngẫu nhiên. Ngược lại, quét toàn bộ chỉ để tìm một bản ghi là tín hiệu nên xem lại chỉ mục hoặc bố trí dữ liệu.

### 2.4. Tìm kiếm (*search / lookup*)

Tìm kiếm nhằm **xác định phần tử hoặc khoảng dữ liệu** theo khóa hay điều kiện:

| Kiểu tìm | Ví dụ | Phương án đáng cân nhắc |
|---|---|---|
| Tra cứu theo khóa chính xác | Thiết bị có ID `A` | `Map`/bảng băm, chỉ mục khóa |
| Tìm khoảng trên dữ liệu đã sắp xếp | Mẫu có thời gian từ `t1` đến `t2` | Chỉ mục thứ tự, tìm nhị phân rồi quét khoảng |
| Tìm theo nhiều điều kiện | Thiết bị tại vùng X có nhiệt độ lớn hơn 40 | Bộ lọc, chỉ mục phù hợp, quét theo lô |
| Tìm phần tử tốt nhất | Mẫu có nhiệt độ cao nhất | Quét duy nhất, chỉ mục phụ hoặc giá trị tổng hợp duy trì sẵn |

Độ phức tạp của thuật toán chỉ là một phần câu chuyện: `O(1)` trung bình của bảng băm vẫn có thể có nhiều lần truy cập bộ nhớ rời rạc; tìm nhị phân `O(log n)` vẫn cần truy cập các vị trí cách xa nhau; một vòng quét `O(n)` liên tục có thể rất nhanh ở kích thước vừa phải. Không kết luận hiệu năng chỉ từ ký hiệu Big-O.

### 2.5. Tổng hợp (*aggregate / reduce*)

Tổng hợp biến **nhiều giá trị thành một hoặc ít kết quả hơn**: `count`, `sum`, `min`, `max`, trung bình, histogram, thống kê theo nhóm (*group-by*).

- **Tổng hợp toàn tập:** tính tổng toàn bộ một chuỗi.
- **Tổng hợp theo khoảng:** tính trung bình trong một cửa sổ thời gian.
- **Tổng hợp theo nhóm:** tính số lượng cảnh báo cho từng `deviceId`.
- **Tổng hợp trực tuyến (streaming):** cập nhật `sum` và `count` mỗi khi nhận mẫu mới thay vì quét lại toàn bộ lịch sử.

Tổng hợp thường phù hợp với xử lý theo lô. Một số phép như cộng các giá trị số cũng có khả năng được vector hóa hoặc tận dụng SIMD nếu công cụ và dữ liệu cho phép. Tuy nhiên, tổng hợp theo nhóm còn cần quản lý khóa, phân nhánh và trạng thái trung gian; không thể giả định mọi phép tổng hợp đều tự động hưởng lợi từ SIMD.

## 3. Mô tả mẫu truy cập bằng các thuộc tính đo được

Đừng chỉ ghi "hệ thống đọc nhiều" hoặc "truy cập ngẫu nhiên". Mỗi thao tác quan trọng nên được mô tả theo những thuộc tính sau:

| Thuộc tính | Cần ghi nhận | Vì sao quan trọng? |
|---|---|---|
| **Đối tượng/trường** | Bảng, component, trường nào được dùng? | Nhận diện dữ liệu *nóng* (hot) và *lạnh* (cold). |
| **Tập dữ liệu** | Số bản ghi, byte/bản ghi, tổng dung lượng và tốc độ tăng | Biết dữ liệu có thể nằm trong cache/RAM hay vượt ra ngoài. |
| **Tần suất** | Lần/giây hoặc tỷ trọng từng loại yêu cầu; giờ cao điểm | Ưu tiên đúng thao tác đóng góp nhiều chi phí. |
| **Kích thước mỗi lần** | Một bản ghi, 256 mẫu/lô hay 1 triệu giá trị? | Phân biệt các yêu cầu cùng tên nhưng khác chi phí. |
| **Độ chọn lọc (selectivity)** | Bao nhiêu phần trăm phần tử thỏa điều kiện? | Giúp quyết định dùng chỉ mục hay quét. |
| **Thứ tự và cục bộ** | Có sắp xếp? Khóa kề nhau? Duyệt tuần tự hay theo con trỏ? | Liên quan cache locality, prefetch và chia lô. |
| **Đọc/ghi và sở hữu** | Chỉ đọc, append hay sửa tại chỗ? Ai được phép sửa? | Tránh xung đột và trạng thái biến đổi khó kiểm soát. |
| **Đồng thời** | Bao nhiêu luồng/yêu cầu cùng dùng cùng dữ liệu? | Ảnh hưởng khóa, tranh chấp và khả năng chia vùng xử lý. |
| **Yêu cầu đúng đắn** | Có cần ảnh chụp nhất quán, đúng thứ tự, độ chính xác số học? | Giới hạn những cách tối ưu được phép thực hiện. |
| **Chỉ số chất lượng** | Độ trễ p95/p99, thông lượng, cấp phát, bộ nhớ | Đánh giá thiết kế trên kết quả thực tế. |

**Phân biệt tỷ trọng yêu cầu và tỷ trọng chi phí.** Ví dụ minh họa: một thao tác tra cứu xảy ra 1.000 lần, mỗi lần tốn 0,05 ms, tạo tổng 50 ms thời gian CPU xử lý tuần tự; một thao tác quét chỉ xảy ra 10 lần nhưng mỗi lần tốn 100 ms, tạo tổng 1.000 ms. Những con số giả định này cho thấy thao tác ít xảy ra vẫn có thể chiếm phần lớn công việc. Không cộng các con số đó để suy ra thời gian phản hồi trong hệ thống chạy song song.

## 4. Quy trình phân tích bài toán theo mẫu truy cập

### Bước 1: Xác định hợp đồng và vòng đời dữ liệu

Liệt kê **đầu vào, đầu ra, kiểu, quy tắc hợp lệ và quyền thay đổi**. Ví dụ hệ thống đo nhiệt độ:

```ts
type TemperatureSample = Readonly<{
  deviceId: string;
  timestampMs: number;
  temperatureC: number;
  quality: "ok" | "invalid";
}>;
```

Hợp đồng của mẫu nói rõ `deviceId` là định danh, `timestampMs` là thời điểm đo, `temperatureC` là giá trị và `quality` cho biết mẫu có hợp lệ để thống kê không. Ngoài kiểm tra kiểu, thực tế còn cần xác nhận `timestampMs` và `temperatureC` là số hữu hạn, xử lý mẫu trùng và quy tắc dữ liệu đến muộn.

Đây là phần **DOP**: mô tả ý nghĩa dữ liệu và xử lý rõ ràng, giảm thay đổi trạng thái chia sẻ. Mẫu truy cập bắt đầu từ hợp đồng này, nhưng chưa nên quyết định sớm rằng mỗi mẫu phải luôn là một object trong toàn bộ hệ thống.

### Bước 2: Chuyển từng yêu cầu thành chuỗi thao tác

Ví dụ:

```text
"Hiển thị nhiệt độ mới nhất của thiết bị A"
  -> tìm theo deviceId
  -> đọc timestampMs, temperatureC, quality
  -> trả kết quả

"Tính trung bình nhiệt độ hợp lệ trong 1 giờ"
  -> tìm tập mẫu theo deviceId và khoảng thời gian
  -> quét những mẫu đó
  -> lọc quality = ok
  -> cộng dồn nhiệt độ và đếm
  -> tính trung bình; xử lý trường hợp không có mẫu

"Nhận gói 256 mẫu mới"
  -> kiểm tra hợp đồng từng mẫu
  -> ghi thêm theo lô
  -> cập nhật dữ liệu phục vụ truy vấn mới nhất/chỉ mục nếu có
```

Mỗi yêu cầu có thể chứa nhiều thao tác. **Ghi đủ chuỗi phụ thuộc** giúp thấy chi phí ẩn: tạo bản sao, kiểm tra điều kiện, chuyển đổi định dạng, cập nhật chỉ mục hoặc phát sinh ghi phụ.

### Bước 3: Lập bảng khối lượng công việc (*workload*)

Đây là **bộ số giả định để học cách phân tích**, không phải số liệu của hệ thống thực tế:

| Yêu cầu | Tỷ trọng lượt yêu cầu | Mẫu truy cập | Phạm vi dữ liệu | Điều cần kiểm chứng |
|---|---:|---|---|---|
| Nhận gói dữ liệu | 60% | Kiểm tra + append/write | 256 mẫu/lượt | Ghi theo lô, tần suất cấp phát, dữ liệu đến muộn |
| Lấy mẫu mới nhất theo ID | 25% | Search theo khóa + read | Một thiết bị | Có bảng tra cứu nhanh theo ID không? |
| Xem biểu đồ một giờ | 10% | Search theo khoảng + scan | Một chuỗi mẫu thời gian | Có thể bắt đầu ngay tại mốc cần đọc không? |
| Tính trung bình một ngày | 5% | Scan + filter + aggregate | Nhiều mẫu của một thiết bị | Có quét lại toàn bộ hay có tổng hợp tăng dần? |

Tỷ lệ cộng thành 100% **theo số lượt yêu cầu**, không đại diện cho tỷ lệ bản ghi được đọc/ghi, CPU hoặc dung lượng RAM. Để xác định nút thắt cần bổ sung độ trễ, byte và công việc thực hiện cho từng loại yêu cầu.

### Bước 4: Quan sát và đo đường cơ sở

Ghi nhận khối lượng công việc đại diện, bao gồm lúc tải cao và các yêu cầu hiếm nhưng nặng:

1. Đếm số lượt của từng loại thao tác và số phần tử thực sự đọc/ghi.
2. Đo độ trễ p50, p95, p99, thông lượng, bộ nhớ, số lần cấp phát và lượng dữ liệu sao chép.
3. Nếu công cụ hỗ trợ, đo CPU profile, cache miss, phân nhánh và thời gian chờ I/O/khóa.
4. Xác nhận dữ liệu thử có phân bố giống thực tế: số thiết bị, kích thước chuỗi, tỷ lệ dữ liệu đến muộn, khóa được truy cập nhiều (*hot keys*) và số yêu cầu đồng thời.

Với hệ thống có lưu trữ trên đĩa, phải tách rõ chi phí **I/O và chỉ mục** với chi phí **cache CPU/RAM**. Với hệ thống trong RAM, hãy chú ý tới số đối tượng, truy cập gián tiếp và các bản sao tạm thời.

### Bước 5: Chọn bố trí và thuật toán từ mẫu truy cập chủ đạo

```mermaid
flowchart TD
  A["Hợp đồng và mục tiêu nghiệp vụ"] --> B["Chuỗi thao tác: đọc/ghi/tìm/quét/tổng hợp"]
  B --> C["Tần suất, kích thước, phân bố, đồng thời"]
  C --> D["Đo đường cơ sở trên workload thực tế"]
  D --> E["Thử bố trí dữ liệu, chỉ mục và xử lý theo lô"]
  E --> F["Kiểm tra đúng đắn, đo lại, so sánh chi phí"]
  F -->|"Chưa đạt"| E
```

Sơ đồ nhấn mạnh **vòng lặp đo đạc**, không có một cấu trúc dữ liệu tối ưu cho mọi truy cập.

## 5. Liên hệ mẫu truy cập với bố trí dữ liệu và hiệu năng

| Mẫu truy cập nổi trội | Thiết kế có thể thử | Đánh đổi cần nhớ |
|---|---|---|
| Tra cứu theo ID rất thường xuyên | `Map`, hash index hoặc bảng tra cứu theo ID | Tốn bộ nhớ và công cập nhật chỉ mục; truy cập bộ nhớ có thể rời rạc. |
| Đọc hầu hết trường của một bản ghi | **AoS (Array of Structures)** hoặc record liền nhau | Đơn giản cho xử lý theo bản ghi; có thể tải trường không cần thiết khi quét vài cột. |
| Quét một vài trường số qua rất nhiều thực thể | **SoA (Structure of Arrays)**, typed array, xử lý theo lô | Phải giữ các mảng đồng bộ theo chỉ số; truy cập trọn bản ghi có thể phức tạp hơn. |
| Quét theo thời gian hoặc khóa có thứ tự | Dữ liệu sắp xếp, phân vùng theo khóa/thời gian, tìm vị trí đầu rồi quét | Chèn ngẫu nhiên, dữ liệu đến muộn hoặc đổi thứ tự có chi phí duy trì. |
| Tổng hợp lặp lại trên cùng cửa sổ | Tổng hợp tăng dần, bảng thống kê hoặc tiền tính toán | Mọi lần ghi phải cập nhật kết quả; xử lý sửa/xóa/đến muộn khó hơn. |
| Nhiều thực thể cùng bộ thành phần được cập nhật mỗi khung hình | **ECS** với các component được bố trí theo khối xử lý | ECS cần lựa chọn layout và truy vấn tốt; riêng tên ECS không bảo đảm nhanh. |
| Phép tính số đồng nhất trên dải liên tục | Batch processing, xem xét vector hóa/**SIMD** | Phụ thuộc độ dài lô, độ căn chỉnh, nhánh và tối ưu của compiler/runtime. |

**Tính cục bộ theo thời gian** nghĩa là dữ liệu vừa dùng có khả năng sớm được dùng lại; **tính cục bộ theo không gian** nghĩa là dữ liệu dùng gần nhau về địa chỉ. Một mảng số liên tiếp thường thuận lợi cho truy cập tuần tự. Cấu trúc đối tượng với nhiều con trỏ có thể làm CPU phải chờ thêm lượt truy cập bộ nhớ, nhưng đôi khi vẫn phù hợp nếu thao tác chủ đạo là dùng toàn bộ một đối tượng nhỏ.

Các bảng trên chỉ là **giả thuyết thiết kế cần đo**, không phải quy tắc "SoA luôn nhanh hơn AoS" hay "SIMD luôn thắng". Ngôn ngữ, JIT, độ lớn dữ liệu và mẫu đọc/ghi quyết định kết quả.

## 6. Ví dụ lập trình: tìm khoảng và tổng hợp trên dữ liệu theo cột

Giả sử bộ xử lý đã gom mẫu của **một thiết bị** theo thời gian. Truy vấn thường gặp là tìm nhiệt độ trung bình trong khoảng `[fromMs, toMs)`, bao gồm `fromMs` và không bao gồm `toMs`.

Một cách biểu diễn thiên về **DOP** là giữ danh sách mẫu dạng record, rồi dùng một phép biến đổi rõ ràng:

```ts
function averageValidTemperature(
  samples: ReadonlyArray<TemperatureSample>,
  fromMs: number,
  toMs: number
): number | null {
  const valid = samples.filter(
    (sample) =>
      sample.quality === "ok" &&
      sample.timestampMs >= fromMs &&
      sample.timestampMs < toMs
  );
  if (valid.length === 0) return null;

  const sum = valid.reduce((total, sample) => total + sample.temperatureC, 0);
  return sum / valid.length;
}
```

Hàm trên dễ đọc, không thay đổi đầu vào, phù hợp khi số lượng mẫu vừa phải hoặc đây là ranh giới xử lý nghiệp vụ. Nếu được gọi liên tục cho tập rất lớn, `filter` quét toàn bộ `n` mẫu và tạo mảng tạm tối đa `O(n)` phần tử. Độ phức tạp thời gian là `O(n)` cho mỗi lần gọi, kể cả khi cửa sổ chỉ chứa vài phần tử.

Khi **mẫu được sắp theo thời gian tăng dần và thuộc cùng một thiết bị**, ta có thể thử bố trí cột cho phần xử lý nóng:

```ts
type DeviceSeries = Readonly<{
  timestampMs: Float64Array; // tăng dần
  temperatureC: Float32Array; // cùng chỉ số là cùng một mẫu
}>;

function lowerBound(sorted: Float64Array, target: number): number {
  let left = 0;
  let right = sorted.length;

  while (left < right) {
    const middle = left + Math.floor((right - left) / 2);
    if (sorted[middle] < target) left = middle + 1;
    else right = middle;
  }
  return left;
}

function averageTemperatureInRange(
  series: DeviceSeries,
  fromMs: number,
  toMs: number
): number | null {
  const { timestampMs, temperatureC } = series;
  if (timestampMs.length !== temperatureC.length) {
    throw new Error("Hai mảng thành phần phải có cùng độ dài");
  }
  if (!Number.isFinite(fromMs) || !Number.isFinite(toMs) || fromMs >= toMs) {
    throw new Error("Khoảng thời gian không hợp lệ");
  }

  const startIndex = lowerBound(timestampMs, fromMs);
  let sum = 0;
  let count = 0;

  for (let i = startIndex; i < timestampMs.length; i++) {
    if (timestampMs[i] >= toMs) break;
    sum += temperatureC[i];
    count++;
  }
  return count === 0 ? null : sum / count;
}

const series: DeviceSeries = {
  timestampMs: Float64Array.from([1000, 2000, 3000, 4000]),
  temperatureC: Float32Array.from([20, 21.5, 23, 24]),
};
const mean = averageTemperatureInRange(series, 1500, 3500); // 22.25
```

Giả sử dữ liệu đáp ứng bất biến **một thiết bị, timestamp đã sắp xếp, hai mảng khớp chỉ số, tất cả mẫu đều hợp lệ**:

- `lowerBound` tìm vị trí bắt đầu bằng tìm nhị phân, tối đa `O(log n)` bước.
- Vòng lặp chỉ quét `k` mẫu trong khoảng, `O(k)`; tổng thời gian `O(log n + k)`.
- Bộ đệm theo cột thuận tiện cho việc đọc liên tiếp `temperatureC`, không tạo mảng kết quả trung gian.
- Kết quả `null` biểu thị khoảng không có mẫu, thay vì trả `NaN` do chia cho 0.

**Các giới hạn phải ghi rõ:** `Readonly<{ ... }>` chỉ ngăn gán lại thuộc tính trong TypeScript, **không làm `Float32Array` hay `Float64Array` trở thành bất biến sâu**. Mã tính trung bình không ghi vào mảng, nhưng bên ngoài vẫn có thể sửa nội dung. Nếu dữ liệu không được sắp xếp, chứa nhiều thiết bị lẫn nhau, cần lọc `quality`, hoặc bị chèn thêm trong lúc đọc, kết quả có thể sai. Hãy thực thi hợp đồng ở khâu xây dựng bộ đệm, thiết lập quyền sở hữu và quy tắc đồng thời; mở rộng các mảng hay thêm cấu trúc chỉ mục khi cần. `Float32Array` có độ chính xác hữu hạn, nên các bài toán yêu cầu độ chính xác cao phải cân nhắc kiểu lưu trữ khác.

Ví dụ không chứng minh typed array sẽ nhanh hơn bản record trên mọi dữ liệu; nó minh họa cách **mẫu truy cập "tìm khoảng rồi quét/tổng hợp" dẫn đến một phương án tổ chức dữ liệu có thể kiểm chứng**.

## 7. Các trường hợp khó dễ bị bỏ sót

### 7.1. Dữ liệu đến muộn, cập nhật và xóa

Một mảng sắp theo timestamp hỗ trợ tìm khoảng tốt nhưng thêm mẫu cũ vào giữa có thể phải dịch chuyển nhiều phần tử. Khi dữ liệu đến muộn thường xuyên, cần cân nhắc bộ đệm ghi, các đoạn đã sắp xếp, hợp nhất định kỳ hoặc chỉ mục phù hợp. Nếu đã tiền tổng hợp, việc sửa/xóa mẫu buộc phải điều chỉnh các bộ đếm/tổng để tránh kết quả lỗi thời.

### 7.2. Truy cập hot/cold và đa dạng truy vấn

Trường `temperatureC` có thể được đọc mỗi khung hoặc mỗi giây, trong khi `description`, `address`, `imageUrl` ít dùng. Việc tách trường nóng/lạnh giúp tránh kéo theo dữ liệu không cần thiết. Nhưng nếu giao diện thường mở chi tiết của **từng** thiết bị, vẫn nên có một đường truy cập phù hợp để dựng bản ghi hoàn chỉnh. Một hệ thống thường cần **nhiều biểu diễn phục vụ các mẫu truy cập khác nhau**.

### 7.3. Tần suất cao không đồng nghĩa chi phí cao

Phải phân biệt **đọc một mẫu** và **đọc một triệu mẫu**. Một thao tác quét nặng hiếm gặp có thể ảnh hưởng p99 lớn hơn hàng nghìn lượt đọc điểm. Dùng profile và phân bố độ trễ để xác định phần thực sự cần tối ưu.

### 7.4. Song song không tự giải quyết tính cục bộ

Chia xử lý theo nhiều luồng có thể làm tăng tranh chấp nếu cùng sửa một bộ đệm hoặc các vùng bộ nhớ gần nhau (kể cả *false sharing*). Thiết kế theo lô nên quy định rõ vùng dữ liệu của mỗi tác vụ; chỉ kết hợp kết quả ở ranh giới cần thiết. Mô hình dữ liệu với **sở hữu rõ ràng** hỗ trợ cả dễ suy luận và hiệu năng.

### 7.5. ECS, batch và SIMD chỉ có ích khi khớp công việc

Với mô phỏng hàng trăm nghìn thực thể, một system ECS cập nhật `Position` từ `Velocity` cho nhiều thực thể có thể hưởng lợi từ dữ liệu thành phần liên tục. Với thao tác tìm một thực thể theo ID, ánh xạ ID sang vị trí có thể quan trọng hơn. Batch giảm chi phí xử lý từng mục; SIMD xử lý nhiều số trong một lệnh khi điều kiện thực thi cho phép. **Không nên chọn ECS hay SIMD trước khi biết vòng lặp và dữ liệu mà chúng sẽ phục vụ**.

## 8. Mẫu phiếu mô tả một truy cập

Có thể sử dụng mẫu sau khi trao đổi với nhóm phát triển hoặc xem một hàm xử lý trong mã nguồn:

```text
Tên thao tác: ______________________________________________
Mục tiêu/đầu ra: ___________________________________________
Nguồn dữ liệu và schema: ___________________________________
Các trường thực sự đọc: ____________________________________
Các trường thực sự ghi: ____________________________________
Loại thao tác: read / write / scan / search / aggregate
Khóa/điều kiện và yêu cầu thứ tự: ___________________________
Số phần tử phải xét và số phần tử trả về: ____________________
Tần suất và tải đỉnh: ______________________________________
Kích thước lô; tính tuần tự/ngẫu nhiên: _____________________
Ai sở hữu dữ liệu; yêu cầu nhất quán: _______________________
Số đo hiện tại (p95, CPU, bộ nhớ, cấp phát): ________________
Giả thuyết thay đổi và phép đo kiểm chứng: ___________________
```

Phiếu này giúp cả người thiết kế API, người làm xử lý dữ liệu và người tối ưu hệ thống dùng cùng một mô tả. Không cần điền mọi thuộc tính bằng con số chính xác ngay từ đầu; cần chỉ rõ **đâu là quan sát, đâu là giả định cần đo**.

## 9. Bài tập phân tích nhanh

**Bài tập 1.** Chức năng "tìm người dùng theo email" hoạt động 10.000 lượt/phút, mỗi lượt chỉ cần ID và trạng thái. Nên mô tả theo nhãn nào, và cần đo gì?

> **Gợi ý:** Search theo khóa + read một phần bản ghi; đo tính duy nhất và phân bố email, độ trễ p95, số bản ghi đã xét, chỉ mục hiện có, độ lớn cấu trúc tra cứu và số lần cập nhật email. Không chọn quét toàn bộ chỉ vì dữ liệu đang lưu trong mảng.

**Bài tập 2.** Mỗi khung hình, hệ thống cập nhật `position` của 300.000 thực thể từ `velocity`, không đọc tên hay mô tả. Tại sao mẫu truy cập đáng chú ý hơn sơ đồ class?

> **Gợi ý:** Đây là quét + đọc/ghi lặp trên một vài trường nóng. Cần đo locality, số cấp phát, băng thông bộ nhớ; thử mảng thành phần hoặc các khối ECS phù hợp, xử lý theo lô và đối chiếu kết quả. Chưa được kết luận về SIMD khi chưa xác minh tối ưu thực tế.

**Bài tập 3.** Dashboard tính trung bình doanh thu mỗi giờ bằng cách quét lại toàn bộ năm dữ liệu. Nên thử hướng nào, và có rủi ro gì?

> **Gợi ý:** Tổng hợp theo khoảng/nhóm; cân nhắc phân vùng theo thời gian, tổng hợp tăng dần hoặc dữ liệu tiền tính toán. Xác định chi phí khi giao dịch đến muộn, bị sửa, bị hoàn tiền hoặc phải tính lại một khoảng.

## Kết luận

Phân tích theo hướng dữ liệu bắt đầu từ **hợp đồng và luồng xử lý rõ ràng** (DOP), rồi mô tả **đọc gì, ghi gì, quét bao nhiêu, tìm theo điều kiện nào và tổng hợp ra sao** (mẫu truy cập phục vụ DOD). Khi có thêm tần suất, kích thước lô, cục bộ bộ nhớ, quy tắc sở hữu và số đo hiệu năng, ta mới có cơ sở lựa chọn record hay mảng theo cột, chỉ mục hay quét, tính lại hay tổng hợp tăng dần, ECS hay xử lý tuần tự. **Mẫu truy cập là bằng chứng để chọn thiết kế; benchmark và kiểm tra đúng đắn là cách xác nhận lựa chọn đó.**
