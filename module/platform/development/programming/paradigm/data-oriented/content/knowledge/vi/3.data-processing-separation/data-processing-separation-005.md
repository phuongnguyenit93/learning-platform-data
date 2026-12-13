# Tái sử dụng cùng một dữ liệu cho nhiều cách xử lý

Trong chương **Tách dữ liệu và xử lý** của **Data-Oriented Programming (DOP)**, một nguyên tắc hữu ích là giữ dữ liệu ở dạng có hợp đồng rõ ràng rồi để nhiều hàm hoặc thành phần xử lý nó theo những mục đích khác nhau. Cùng một tập số đo có thể được dùng để tính trung bình, phát hiện cảnh báo, dựng biểu đồ, xuất báo cáo và lưu trữ. Mỗi tác vụ cần một phép biến đổi riêng, nhưng không nhất thiết phải tạo một nguồn dữ liệu độc lập cho từng tác vụ.

Tư duy này giúp giảm việc lặp lại logic đọc và chuẩn hóa, tránh các bản sao dữ liệu không đồng bộ, đồng thời làm cho mỗi cách xử lý dễ kiểm thử. Khi khối lượng dữ liệu lớn, ta còn có thể tổ chức các phép biến đổi thành nhiều lượt quét, xử lý theo lô hoặc dùng các biểu diễn phù hợp như **SoA** và **ECS**. Quyết định tối ưu cần cân bằng chi phí đọc, sao chép, cấp phát và đồng bộ với lợi ích của việc tái sử dụng.

## 1. Tái sử dụng dữ liệu khác với tái sử dụng mã

Hai ý tưởng này liên quan nhưng không giống nhau:

- **Tái sử dụng mã:** một hàm, thư viện hoặc thuật toán được gọi ở nhiều nơi.
- **Tái sử dụng dữ liệu:** cùng một tập thông tin có thể được nhiều tác vụ đọc hoặc biến đổi mà không phải thu thập và chuẩn hóa lại từ đầu.

Ví dụ, hệ thống cảm biến nhận 10.000 mẫu trong một khoảng thời gian. Từ cùng tập mẫu, hệ thống có thể:

| Nhu cầu | Cách xử lý | Kết quả |
|---|---|---|
| Hiển thị nhiệt độ trung bình | Lọc mẫu hợp lệ, cộng và đếm | Một giá trị trung bình |
| Phát hiện quá nhiệt | So sánh nhiệt độ với ngưỡng | Danh sách cảnh báo |
| Vẽ biểu đồ | Chiếu thời điểm và nhiệt độ thành điểm | Chuỗi điểm dữ liệu |
| Xuất báo cáo | Chọn trường và định dạng | CSV hoặc JSON |
| Lưu trữ | Ánh xạ sang schema lưu trữ | Bản ghi hoặc batch ghi |

Nếu mỗi nhu cầu tự đọc thiết bị, tự giải mã payload và tự chuẩn hóa đơn vị, logic sẽ bị lặp lại. Khi quy tắc chuyển đổi thay đổi, các đường xử lý có thể cho ra kết quả khác nhau dù cùng mô tả một số đo. Tạo một **ranh giới tiếp nhận và chuẩn hóa dùng chung** giúp các tác vụ bắt đầu từ cùng một ý nghĩa dữ liệu.

## 2. Tạo một dạng dữ liệu chuẩn ở ranh giới

Hãy phân biệt dữ liệu thô từ nguồn bên ngoài với dữ liệu đã được kiểm tra và chuẩn hóa:

```ts
type RawSensorPayload = Readonly<{
  device: string;
  time: string;
  temperature: number;
  humidity?: number;
}>;

type SensorSample = Readonly<{
  sensorId: string;
  timestampMs: number;
  temperatureC: number;
  humidityPct: number | null;
}>;
```

Payload bên ngoài có thể dùng tên trường khác, thời gian ở dạng chuỗi, đơn vị chưa rõ hoặc thiếu dữ liệu. Sau khi kiểm tra và chuẩn hóa, các bước tiếp theo sử dụng hợp đồng SensorSample: ID cảm biến, thời điểm tính bằng mili giây, nhiệt độ theo độ C và độ ẩm theo phần trăm hoặc null.

Một hàm ở ranh giới có thể chuyển dữ liệu thô thành kết quả có kiểu:

```ts
type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; reason: string }>;

function normalizePayload(
  raw: RawSensorPayload
): ParseResult<SensorSample> {
  const timestampMs = Date.parse(raw.time);
  if (!raw.device.trim()) {
    return { ok: false, reason: "Thiếu mã cảm biến" };
  }
  if (!Number.isFinite(timestampMs) ||
      !Number.isFinite(raw.temperature)) {
    return { ok: false, reason: "Thời gian hoặc nhiệt độ không hợp lệ" };
  }
  if (raw.humidity !== undefined &&
      (!Number.isFinite(raw.humidity) ||
       raw.humidity < 0 || raw.humidity > 100)) {
    return { ok: false, reason: "Độ ẩm ngoài phạm vi 0..100%" };
  }

  return {
    ok: true,
    value: {
      sensorId: raw.device.trim(),
      timestampMs,
      temperatureC: raw.temperature,
      humidityPct: raw.humidity ?? null,
    },
  };
}
```

Sau bước này, các hàm nghiệp vụ không cần biết payload ban đầu dùng tên trường device hay sensorId, cũng không cần tự phân tích ngày giờ. Chúng nhận cùng một hợp đồng đã được xác thực.

**Lưu ý về dữ liệu chuẩn:** không có nghĩa toàn hệ thống chỉ được phép có đúng một kiểu dữ liệu. Dữ liệu thô, dữ liệu chuẩn, dữ liệu tối ưu cho tính toán và dữ liệu trình bày có thể khác nhau. Điều cần giữ là **ý nghĩa và quy tắc chuyển đổi được xác định rõ**, để mỗi dạng có nguồn gốc và mục đích sử dụng minh bạch.

## 3. Một nguồn dữ liệu, nhiều hàm xử lý độc lập

Giả sử đã có samples: ReadonlyArray<SensorSample>. Ta có thể viết nhiều phép biến đổi, mỗi hàm nhận tập mẫu và tham số chính sách cần thiết, rồi trả về một kết quả cụ thể.

```ts
type TemperatureAlert = Readonly<{
  sensorId: string;
  timestampMs: number;
  temperatureC: number;
}>;

type ChartPoint = Readonly<{
  time: number;
  value: number;
}>;

type ExportRow = Readonly<{
  sensor: string;
  measuredAt: string;
  temperatureC: number;
  humidityPct: number | null;
}>;

function averageTemperature(
  samples: ReadonlyArray<SensorSample>,
  sensorId: string
): number | null {
  let sum = 0;
  let count = 0;
  for (const sample of samples) {
    if (sample.sensorId !== sensorId) continue;
    sum += sample.temperatureC;
    count++;
  }
  return count === 0 ? null : sum / count;
}

function findTemperatureAlerts(
  samples: ReadonlyArray<SensorSample>,
  thresholdC: number
): TemperatureAlert[] {
  const alerts: TemperatureAlert[] = [];
  for (const sample of samples) {
    if (sample.temperatureC >= thresholdC) {
      alerts.push({
        sensorId: sample.sensorId,
        timestampMs: sample.timestampMs,
        temperatureC: sample.temperatureC,
      });
    }
  }
  return alerts;
}

function toChartPoints(
  samples: ReadonlyArray<SensorSample>,
  sensorId: string
): ChartPoint[] {
  return samples
    .filter((sample) => sample.sensorId === sensorId)
    .map((sample) => ({
      time: sample.timestampMs,
      value: sample.temperatureC,
    }));
}

function toExportRows(
  samples: ReadonlyArray<SensorSample>
): ExportRow[] {
  return samples.map((sample) => ({
    sensor: sample.sensorId,
    measuredAt: new Date(sample.timestampMs).toISOString(),
    temperatureC: sample.temperatureC,
    humidityPct: sample.humidityPct,
  }));
}
```

Các hàm trên đọc cùng một tập mẫu nhưng tạo ra những kết quả khác nhau:

- averageTemperature chỉ cần dữ liệu của một cảm biến và trả về một số hoặc null.
- findTemperatureAlerts cần thêm ngưỡng nhiệt độ và trả về các cảnh báo.
- toChartPoints tạo phép chiếu chỉ gồm thời gian và giá trị cho một cảm biến.
- toExportRows chuyển dữ liệu chuẩn sang cấu trúc phù hợp cho xuất báo cáo.

Không hàm nào cần sửa samples. Các tham số như sensorId và thresholdC thể hiện chính sách bên ngoài thay vì đọc biến toàn cục. Nhờ vậy, có thể kiểm thử từng phép biến đổi độc lập và dùng lại cùng tập dữ liệu trong nhiều ngữ cảnh.

## 4. Kết hợp nhiều kết quả từ cùng một snapshot

Một dashboard có thể cần đồng thời số trung bình, cảnh báo, điểm biểu đồ và dữ liệu xuất. Bộ điều phối có thể gọi từng hàm với cùng snapshot:

```ts
type DashboardView = Readonly<{
  averageC: number | null;
  alerts: ReadonlyArray<TemperatureAlert>;
  chart: ReadonlyArray<ChartPoint>;
  exportRows: ReadonlyArray<ExportRow>;
}>;

function buildDashboard(
  samples: ReadonlyArray<SensorSample>,
  sensorId: string,
  alertThresholdC: number
): DashboardView {
  return {
    averageC: averageTemperature(samples, sensorId),
    alerts: findTemperatureAlerts(samples, alertThresholdC),
    chart: toChartPoints(samples, sensorId),
    exportRows: toExportRows(samples),
  };
}
```

Luồng xử lý có thể hình dung như sau:

```mermaid
flowchart TD
    A["Nguồn dữ liệu bên ngoài"] --> B["Giải mã, kiểm tra và chuẩn hóa"]
    B --> C["Snapshot SensorSample"]
    C --> D["Tính trung bình"]
    C --> E["Tìm cảnh báo"]
    C --> F["Tạo điểm biểu đồ"]
    C --> G["Tạo dòng xuất báo cáo"]
    D --> H["Dashboard / API"]
    E --> H
    F --> H
    G --> I["CSV / JSON"]
```

Các nhánh có thể chạy tuần tự hoặc song song nếu môi trường cho phép và snapshot được chia sẻ an toàn. Điều kiện quan trọng là chúng phải nhìn thấy **cùng một phiên bản dữ liệu** khi nghiệp vụ yêu cầu kết quả nhất quán.

Trong ví dụ, mỗi hàm duyệt mảng riêng. Đây là lựa chọn dễ đọc và có thể hoàn toàn phù hợp khi dữ liệu vừa phải hoặc từng phép tính được dùng ở những thời điểm khác nhau. Nếu dashboard gọi tất cả phép biến đổi liên tục trên hàng triệu mẫu, chi phí quét lặp có thể trở thành vấn đề. Khi đó cần đo đạc và cân nhắc một lượt xử lý tổng hợp.

## 5. Nhiều lượt quét hay một lượt xử lý?

Tái sử dụng dữ liệu không bắt buộc mọi tác vụ phải được thực hiện trong cùng một vòng lặp. Có hai cách tổ chức phổ biến:

| Cách làm | Đặc điểm | Khi phù hợp |
|---|---|---|
| **Nhiều phép biến đổi riêng** | Mỗi hàm quét dữ liệu và tạo một kết quả | Tập dữ liệu vừa phải; tác vụ độc lập; ưu tiên đơn giản và tái sử dụng |
| **Một lượt tổng hợp nhiều kết quả** | Một vòng lặp cập nhật nhiều bộ tích lũy và danh sách đầu ra | Nhiều phép tính luôn chạy cùng nhau trên tập lớn; chi phí quét/cấp phát đáng kể |

Giả sử có n mẫu và bốn phép biến đổi đều quét toàn bộ dữ liệu. Cách đơn giản có thể đọc dữ liệu khoảng bốn lượt, tức công việc tuyến tính theo 4n. Một hàm tổng hợp có thể giảm xuống một lượt n, nhưng phần logic trong vòng lặp phức tạp hơn và có thể phải duy trì nhiều trạng thái trung gian.

### Ví dụ: tổng hợp nhiều kết quả trong một lượt

```ts
type DeviceSummary = Readonly<{
  count: number;
  sumC: number;
  maxC: number | null;
  averageC: number | null;
}>;

type BatchAnalysis = Readonly<{
  summaries: ReadonlyMap<string, DeviceSummary>;
  alerts: ReadonlyArray<TemperatureAlert>;
  chartPoints: ReadonlyArray<ChartPoint>;
}>;

function analyzeBatch(
  samples: ReadonlyArray<SensorSample>,
  thresholdC: number
): BatchAnalysis {
  const accumulators = new Map<string, {
    count: number;
    sumC: number;
    maxC: number | null;
  }>();
  const alerts: TemperatureAlert[] = [];
  const chartPoints: ChartPoint[] = [];

  for (const sample of samples) {
    let current = accumulators.get(sample.sensorId);
    if (current === undefined) {
      current = { count: 0, sumC: 0, maxC: null };
      accumulators.set(sample.sensorId, current);
    }

    current.count++;
    current.sumC += sample.temperatureC;
    current.maxC = current.maxC === null
      ? sample.temperatureC
      : Math.max(current.maxC, sample.temperatureC);

    if (sample.temperatureC >= thresholdC) {
      alerts.push({
        sensorId: sample.sensorId,
        timestampMs: sample.timestampMs,
        temperatureC: sample.temperatureC,
      });
    }
    chartPoints.push({
      time: sample.timestampMs,
      value: sample.temperatureC,
    });
  }

  const summaries = new Map<string, DeviceSummary>();
  for (const [sensorId, value] of accumulators) {
    summaries.set(sensorId, {
      count: value.count,
      sumC: value.sumC,
      maxC: value.maxC,
      averageC: value.count === 0 ? null : value.sumC / value.count,
    });
  }

  return { summaries, alerts, chartPoints };
}
```

Hàm analyzeBatch tính số lượng, tổng, cực đại, trung bình theo cảm biến; đồng thời tạo cảnh báo và điểm biểu đồ. Dữ liệu đầu vào chỉ được đọc. Bộ tích lũy là trạng thái cục bộ của một lần gọi, không bị chia sẻ giữa các lần chạy.

**Đánh đổi:** hàm này tạo danh sách cảnh báo, danh sách điểm biểu đồ và các map kết quả; nó vẫn cần bộ nhớ cho đầu ra. Nếu chỉ cần thống kê mà không cần giữ mọi điểm, có thể bỏ chartPoints. Nếu các tác vụ không luôn được yêu cầu cùng lúc, gọi riêng hàm có thể tiết kiệm công việc. Một lượt xử lý không mặc nhiên nhanh hơn khi nó làm thêm nhiều việc không cần thiết.

## 6. Tái sử dụng dữ liệu không có nghĩa tạo bản sao cho mọi consumer

Một tập dữ liệu có thể được nhiều hàm đọc trực tiếp qua cùng một tham chiếu nếu hợp đồng quyền sở hữu cho phép. Sao chép toàn bộ dữ liệu trước khi mỗi hàm xử lý có thể làm tăng:

- lượng bộ nhớ sử dụng;
- thời gian copy và cấp phát;
- áp lực garbage collector;
- độ trễ khi dữ liệu lớn;
- nguy cơ các bản sao bị lệch phiên bản.

Ngược lại, chia sẻ một cấu trúc mutable cho nhiều consumer cũng có rủi ro: một consumer sắp xếp, xóa hoặc sửa phần tử có thể làm thay đổi kết quả của consumer khác.

Vì vậy cần phân biệt:

1. **Chia sẻ để đọc:** nhiều tác vụ nhận cùng snapshot và cam kết không sửa dữ liệu.
2. **Tạo phép chiếu:** một tác vụ tạo cấu trúc đầu ra chỉ chứa trường cần thiết cho nó.
3. **Tạo bản sao độc lập:** cần khi consumer phải sửa dữ liệu riêng hoặc khi ranh giới sở hữu yêu cầu tách biệt.
4. **Chia sẻ để ghi:** cần quy tắc đồng bộ, quyền sở hữu, phiên bản và thứ tự cập nhật rõ ràng.

### Ví dụ về nguy cơ mutation ngoài ý muốn

```ts
type Reading = Readonly<{ id: string; value: number }>;

function unsafeConsumer(rows: Reading[]): Reading[] {
  // sort() sửa chính mảng đầu vào.
  return rows.sort((a, b) => a.value - b.value);
}

function safeConsumer(
  rows: ReadonlyArray<Reading>
): Reading[] {
  // Sao chép danh sách trước khi sắp xếp.
  return [...rows].sort((a, b) => a.value - b.value);
}
```

Hàm safeConsumer không làm thay đổi thứ tự trong mảng gốc. Bản sao ở đây chỉ là **bản sao mảng nông**; các object Reading vẫn được tham chiếu chung. Vì hàm chỉ đọc id và value, điều đó phù hợp với hợp đồng. Nếu consumer cần sửa object lồng nhau, phải thiết kế bản sao sâu hoặc một kiểu đầu ra riêng.

ReadonlyArray và Readonly là ràng buộc ở mức TypeScript, không phải khóa bất biến tại runtime. Nếu dữ liệu đến từ mã JavaScript khác, plugin hoặc luồng không tin cậy, cần xác thực và quản lý quyền sở hữu ở ranh giới.

## 7. Dùng phép chiếu thay vì ép mọi consumer dùng một cấu trúc lớn

Các consumer có nhu cầu khác nhau. Thay vì đưa một object khổng lồ chứa mọi trường vào tất cả API, hãy tạo **projection** phù hợp với công việc:

| Consumer | Dữ liệu cần | Phép chiếu có thể dùng |
|---|---|---|
| Biểu đồ nhiệt độ | timestampMs, temperatureC | ChartPoint[] |
| Cảnh báo | sensorId, timestampMs, temperatureC | TemperatureAlert[] |
| Bảng tổng quan | sensorId, averageC, maxC, count | DeviceSummary theo cảm biến |
| Xuất dữ liệu đầy đủ | Tất cả trường chuẩn | ExportRow[] |

Phép chiếu có ba lợi ích:

- Chỉ công bố các trường consumer cần, giảm coupling với mô hình nội bộ.
- Tạo hợp đồng đầu ra ổn định cho giao diện hoặc dịch vụ khác.
- Có thể chọn định dạng và kiểu dữ liệu phù hợp với tác vụ, ví dụ chuỗi ISO cho báo cáo hoặc số mili giây cho biểu đồ.

Phép chiếu không nhất thiết phải là một bản sao đầy đủ. Có thể là một view đọc, một iterator, một generator hoặc một truy vấn chọn trường. Tuy nhiên, nếu view phụ thuộc vào dữ liệu mutable phía dưới, cần nêu rõ thời gian tồn tại và tính nhất quán của nó.

## 8. Kết hợp dữ liệu chuẩn với SoA, batch và ECS

Một dạng record dễ trao đổi không nhất thiết là dạng tốt nhất cho vòng lặp hiệu năng cao. Có thể giữ SensorSample ở ranh giới, sau đó chuyển một lần sang các buffer theo cột để nhiều phép xử lý số cùng sử dụng:

```ts
type SensorColumns = Readonly<{
  timestampMs: Float64Array;
  temperatureC: Float32Array;
  humidityPct: Float32Array;
}>;

function averageColumn(values: Float32Array): number | null {
  if (values.length === 0) return null;
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum / values.length;
}

function maxColumn(values: Float32Array): number | null {
  if (values.length === 0) return null;
  let maximum = values[0];
  for (let i = 1; i < values.length; i++) {
    maximum = Math.max(maximum, values[i]);
  }
  return maximum;
}

const columns: SensorColumns = {
  timestampMs: Float64Array.from([1_000, 2_000, 3_000]),
  temperatureC: Float32Array.from([20, 22, 24]),
  humidityPct: Float32Array.from([55, 56, 58]),
};

const averageC = averageColumn(columns.temperatureC); // 22
const maximumC = maxColumn(columns.temperatureC);     // 24
```

Trong bố trí **Structure of Arrays (SoA)**, các giá trị của cùng trường nằm trong một mảng liên tục. Nhiều phép tính như trung bình, cực đại, lọc ngưỡng có thể đọc cùng buffer mà không phải tạo object cho mỗi mẫu ở từng bước. Đây là một cách tái sử dụng **cùng vùng dữ liệu số** cho nhiều phép xử lý.

Nhưng cần bảo đảm các cột khớp chỉ số, có cùng số phần tử và cùng thứ tự mẫu. Float32Array có độ chính xác hữu hạn; thời điểm được giữ trong Float64Array để tránh mất độ chính xác của giá trị thời gian lớn. Đoạn ví dụ chưa xử lý mẫu thiếu/không hợp lệ, vì vậy chỉ đúng khi buffer đã được xây dựng từ tập mẫu hợp lệ.

Trong **ECS**, một entity có thể có Position, Velocity, Health và RenderAppearance. Các system khác nhau đọc những nhóm component khác nhau. Cùng component có thể được tái sử dụng qua nhiều system, nhưng phải xác định rõ system nào chỉ đọc và system nào ghi. Nếu các system chạy song song, cần quy tắc lập lịch hoặc snapshot để tránh một system đọc trạng thái đang được system khác cập nhật.

**Batching** cho phép nhiều consumer xử lý một lô dữ liệu thay vì gọi riêng từng phần tử. Dữ liệu liên tục và phép toán đồng nhất có thể tạo điều kiện cho vector hóa/**SIMD**, nhưng không tự động bảo đảm trình biên dịch hoặc runtime phát sinh SIMD. Cần benchmark trên nền tảng đích.

## 9. Dữ liệu theo lô và dữ liệu đến liên tục

Không phải hệ thống nào cũng có sẵn toàn bộ dữ liệu trước khi xử lý. Cần phân biệt:

| Mô hình | Cách tái sử dụng | Điều cần quan tâm |
|---|---|---|
| **Batch** | Một snapshot được đưa qua nhiều phép biến đổi | Kích thước lô, số lượt quét, thời gian giữ snapshot |
| **Streaming** | Mỗi sự kiện đi qua nhiều bước; trạng thái tổng hợp được duy trì | Thứ tự, sự kiện trùng, đến muộn, checkpoint và khả năng phát lại |
| **Micro-batch** | Gom sự kiện trong khoảng ngắn rồi xử lý chung | Độ trễ chờ gom lô và dung lượng bộ đệm |

Ví dụ, tính trung bình nhiệt độ theo cảm biến trên luồng sự kiện có thể duy trì sum và count thay vì giữ toàn bộ lịch sử. Nếu một sự kiện cũ đến muộn hoặc bị sửa, hệ thống cần biết cách hiệu chỉnh kết quả. Một bộ tích lũy trạng thái không thể tự suy ra dữ liệu đã bị xóa nếu không có thông tin bù trừ hoặc cơ chế tính lại.

### Bộ tích lũy streaming với đầu vào tường minh

```ts
type AverageState = Readonly<{
  sum: number;
  count: number;
}>;

function addSample(
  state: AverageState,
  value: number
): AverageState {
  if (!Number.isFinite(value)) {
    throw new Error("Giá trị mẫu không hợp lệ");
  }
  return {
    sum: state.sum + value,
    count: state.count + 1,
  };
}

function currentAverage(state: AverageState): number | null {
  return state.count === 0 ? null : state.sum / state.count;
}

let state: AverageState = { sum: 0, count: 0 };
for (const value of [20, 22, 24]) {
  state = addSample(state, value);
}
console.log(currentAverage(state)); // 22
```

Mỗi lần gọi addSample nhận trạng thái cũ và một giá trị mới, rồi trả trạng thái tiếp theo. Trạng thái không bị sửa tại chỗ trong ví dụ; người gọi nắm rõ việc cập nhật bằng phép gán state = .... Với tải rất lớn, có thể chọn accumulator mutable cục bộ để giảm cấp phát, nhưng phải giới hạn quyền sở hữu và công bố tác động phụ đó.

## 10. Tính nhất quán khi nhiều consumer cùng dùng dữ liệu

Nếu nhiều cách xử lý chạy trên cùng nguồn dữ liệu, chúng có thể vô tình nhìn thấy các phiên bản khác nhau. Ví dụ, phép tính trung bình đọc dữ liệu trước khi có mẫu mới, trong khi biểu đồ đọc sau khi mẫu mới được thêm vào. Kết quả dashboard lúc đó không còn phản ánh một snapshot thống nhất.

Các chiến lược thường gặp:

- **Snapshot bất biến theo phiên bản:** tạo một tập dữ liệu logic tại mốc xác định; các consumer của một yêu cầu cùng đọc snapshot đó.
- **Version hoặc watermark:** đính kèm số phiên bản, thời điểm chốt hoặc watermark để biết dữ liệu đã bao gồm đến đâu.
- **Read model/materialized view:** lưu kết quả dẫn xuất cho truy vấn lặp lại; xác định nguồn sự thật và cách cập nhật.
- **Điều phối thứ tự:** khi một bước ghi dữ liệu, bước đọc tiếp theo chỉ chạy sau khi cập nhật đã hoàn tất hoặc đã công bố.
- **Idempotency và phát lại:** trong pipeline sự kiện, xác định cách xử lý sự kiện trùng hoặc khôi phục từ checkpoint.

Một snapshot không nhất thiết là sao chép toàn bộ byte. Nó có thể là phiên bản logic của dữ liệu được quản lý bởi transaction, immutable collection hoặc cơ chế copy-on-write. Lựa chọn phụ thuộc vào hệ lưu trữ và yêu cầu nhất quán.

## 11. Những lỗi thường gặp khi tái sử dụng dữ liệu

**Mỗi consumer tự chuẩn hóa lại dữ liệu.** Điều này tạo nhiều nơi chứa cùng một quy tắc và dễ sinh sai khác. Hãy chuẩn hóa ở ranh giới phù hợp, rồi chia sẻ hợp đồng đã kiểm tra.

**Chia sẻ cấu trúc mutable nhưng không quy định quyền ghi.** Một consumer sửa mảng có thể làm hỏng kết quả của consumer khác. Dùng snapshot chỉ đọc, bản sao có chủ đích hoặc quyền sở hữu rõ ràng.

**Tạo bản sao toàn bộ cho mọi tác vụ.** Sao chép có thể tốn bộ nhớ và thời gian. Ưu tiên phép chiếu nhỏ hoặc view khi phù hợp; chỉ sao chép khi cần cách ly quyền ghi hay ổn định phiên bản.

**Dồn tất cả xử lý vào một pipeline khổng lồ.** Một vòng lặp duy nhất có thể giảm lượt quét nhưng khó bảo trì, khó bật/tắt từng consumer và phải tính cả kết quả không cần thiết. Tách hàm theo mục đích; chỉ hợp nhất đường nóng khi số đo cho thấy lợi ích.

**Lưu nhiều bản dẫn xuất mà không có quy tắc đồng bộ.** Bảng tổng hợp, cache và báo cáo tiền tính toán có thể lỗi thời. Xác định nguồn sự thật, phiên bản, chính sách vô hiệu hóa và khả năng tính lại.

**Dùng một cấu trúc chuẩn quá lớn cho mọi giao diện.** Dữ liệu API, dữ liệu mô phỏng và dữ liệu xuất báo cáo có yêu cầu khác nhau. Giữ mô hình miền rõ ràng và tạo projection tại ranh giới consumer.

**Cho rằng cùng tham chiếu đồng nghĩa cùng snapshot.** Nếu nguồn vẫn có thể thay đổi, hai consumer chạy ở hai thời điểm có thể nhận nội dung khác nhau. Cần chốt phiên bản khi nghiệp vụ đòi hỏi nhất quán.

## 12. Quy trình áp dụng trong một bài toán thực tế

1. **Xác định nguồn sự thật:** dữ liệu đến từ API, database, file, sự kiện hay bộ đệm trong bộ nhớ? Ai sở hữu và ai được phép ghi?
2. **Định nghĩa hợp đồng chuẩn:** trường, kiểu, đơn vị, quy tắc hợp lệ, giá trị thiếu và phiên bản schema.
3. **Liệt kê consumer:** dashboard, cảnh báo, báo cáo, lưu trữ, mô phỏng hoặc system ECS. Ghi rõ mỗi consumer cần trường nào và tần suất ra sao.
4. **Tách phép biến đổi:** mỗi hàm nhận dữ liệu và chính sách cần thiết, trả kết quả có tên trường; tách I/O và side effects ra lớp điều phối.
5. **Quy định quyền sở hữu và snapshot:** consumer chỉ đọc hay được ghi? Có thể chạy song song không? Có yêu cầu cùng phiên bản dữ liệu không?
6. **Chọn cách thực thi:** nhiều lượt quét cho sự rõ ràng, một lượt tổng hợp cho đường nóng, projection, SoA, batch hoặc streaming tùy workload.
7. **Đo và xác nhận:** so sánh độ trễ, thông lượng, cấp phát, bộ nhớ, chi phí sao chép và độ đúng của từng kết quả. Tính cả chi phí chuyển đổi sang dạng dữ liệu khác.

## 13. Bài tập tự kiểm tra

### Tình huống A — Một tập dữ liệu cho dashboard và báo cáo

Ứng dụng bán hàng nhận danh sách giao dịch trong ngày. Dashboard cần tổng doanh thu và số đơn; báo cáo cần từng dòng giao dịch; cảnh báo cần tìm đơn có giá trị lớn. Làm thế nào tái sử dụng dữ liệu?

> **Gợi ý:** Chuẩn hóa giao dịch một lần thành hợp đồng rõ ràng. Viết các phép biến đổi riêng cho tổng hợp, xuất dòng và phát hiện ngưỡng. Nếu cả ba luôn chạy trên hàng triệu giao dịch, đo số lượt quét và cân nhắc một lượt tổng hợp; giữ phép chiếu báo cáo riêng.

### Tình huống B — Consumer vô tình sửa dữ liệu

Hàm dựng biểu đồ sắp xếp trực tiếp mảng dùng chung. Sau đó phép tính trung bình cho kết quả khác vì thứ tự mẫu thay đổi. Nên sửa thế nào?

> **Gợi ý:** Đổi hợp đồng đầu vào thành chỉ đọc, tạo bản sao trước khi sắp xếp hoặc nhận iterator đã có thứ tự. Nếu việc sắp xếp là trách nhiệm của pipeline, hãy thực hiện một lần tại ranh giới và công bố thứ tự của snapshot.

### Tình huống C — Xử lý hàng triệu thực thể

Mô phỏng, dựng hình và phân tích thống kê cùng đọc các component vị trí. Có nên tạo ba bản sao dữ liệu cho ba system?

> **Gợi ý:** Không nên mặc định. Trước tiên xác định các system chỉ đọc hay có ghi, thời điểm chạy và yêu cầu snapshot. Có thể chia sẻ buffer chỉ đọc trong một pha, dùng SoA/chunk cho các phép quét và tạo kết quả dẫn xuất nhỏ. Nếu một system cập nhật vị trí, cần quy tắc công bố phiên bản trước khi system khác đọc.

## Kết luận

**Tái sử dụng cùng một dữ liệu cho nhiều cách xử lý** bắt đầu bằng việc tạo một hợp đồng dữ liệu rõ ràng, rồi cung cấp nó cho nhiều phép biến đổi có mục đích riêng. DOP giúp tách dữ liệu khỏi logic, làm rõ đầu vào/đầu ra và hạn chế mutation chia sẻ; DOD bổ sung cách chọn lượt quét, projection, SoA, batch, ECS hoặc SIMD theo mẫu truy cập và giới hạn phần cứng. Không phải consumer nào cũng cần cùng một cấu trúc hay cùng một bản sao. Hãy xác định nguồn sự thật, quyền sở hữu, phiên bản snapshot và chi phí chuyển đổi; sau đó kiểm thử kết quả và đo workload đại diện để chọn giữa **nhiều phép biến đổi rõ ràng** và **một đường xử lý hợp nhất hiệu quả**.
