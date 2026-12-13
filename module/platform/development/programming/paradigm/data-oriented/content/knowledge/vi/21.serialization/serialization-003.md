# Lược đồ tường minh so với định dạng tự mô tả

## Mục tiêu bài học

Khi một chương trình biến dữ liệu trong bộ nhớ thành byte để lưu vào tệp, gửi qua mạng hoặc trao đổi giữa các tiến trình, câu hỏi đầu tiên thường là **“dùng JSON hay định dạng nhị phân?”**. Nhưng câu hỏi quan trọng không kém là: **“bên nhận biết các byte ấy có cấu trúc và ý nghĩa gì bằng cách nào?”**

Một tài liệu JSON chứa tên trường và loại giá trị như chuỗi, số, đối tượng, mảng. Người đọc có thể nhận ra khá nhiều cấu trúc mà chưa có tệp khai báo riêng. Đó là một khía cạnh của **định dạng tự mô tả** (*self-describing format*). Trái lại, một thông điệp nhị phân tối giản có thể chỉ chứa số và byte theo một thứ tự đã quy ước; để giải mã chính xác, bên nhận phải có **lược đồ tường minh** (*explicit schema*) mô tả thứ tự, kiểu, kích thước và ý nghĩa.

Điều dễ nhầm là **hai ý này không đối lập tuyệt đối**. JSON hoàn toàn có thể đi kèm JSON Schema; một tệp nhị phân có thể tự mang schema; một giao thức như Protocol Buffers dùng schema tường minh nhưng định dạng byte không lưu nguyên tên trường. Ta cần phân biệt **biểu diễn trên đường truyền**, **hợp đồng dữ liệu** và **nơi lược đồ được phân phối**.

Trong module **Data Oriented Programming**, lựa chọn tuần tự hóa còn ảnh hưởng tới cách **tách xử lý khỏi mô hình dữ liệu**, mức độ bất biến của DTO, chi phí chuyển qua AoS/SoA, locality, batch và khả năng xử lý theo lô. Không nên để cách tổ chức object trong RAM vô tình trở thành hợp đồng lưu trữ dài hạn.

Sau bài học, bạn có thể:

1. Phân biệt **syntax/encoding**, **schema**, **semantic contract** và **validation**.
2. So sánh định dạng tự mô tả với lược đồ khai báo rõ về kích thước, khả năng đọc hiểu, tiến hóa phiên bản và chi phí triển khai.
3. Nhận diện những trường hợp JSON, CBOR/MessagePack, Protocol Buffers, Avro, Arrow IPC hoặc Parquet cần hay chứa schema.
4. Thiết kế một schema phiên bản rõ ràng cho batch số đo và triển khai **hai bộ mã hóa/giải mã cùng một kiểu dữ liệu** bằng TypeScript.
5. Kiểm tra byte length, giới hạn tài nguyên, endian, nullability, ID và sự tương thích trước khi tin dữ liệu bên ngoài.
6. Đưa JSON hoặc nhị phân qua cùng **hợp đồng miền**, thay vì để thuật toán nghiệp vụ phụ thuộc codec.
7. Đo hiệu quả của định dạng theo pipeline hoàn chỉnh và bảo vệ tính đúng khi chuyển thành các cột số cho batch/SIMD.

> **Phạm vi ví dụ:** TypeScript hiện đại với `TextEncoder`, `TextDecoder`, `DataView` và `Uint8Array`. Bộ mã hóa nhị phân tự thiết kế chỉ phục vụ học tập; không thay thế một giao thức đã được chuẩn hóa, kiểm toán và hỗ trợ thư viện trong hệ thống thật.

## 1. Bốn lớp cần tách: dữ liệu miền, schema, định dạng và byte

Giả sử có một phép đo nhiệt độ từ cảm biến:

~~~json
{
  "sensorId": 101,
  "sequence": 7,
  "valueC": 25.5,
  "quality": "valid"
}
~~~

Bốn lớp khái niệm có thể được phân biệt:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Dữ liệu miền** (*domain data*) | Phép đo này có nghĩa gì? | Cảm biến 101, mẫu thứ 7, 25,5 °C, hợp lệ |
| **Schema** (*structural contract*) | Có những trường nào, kiểu gì, bắt buộc không? | `sensorId: uint32`, `sequence: uint32`, `valueC: float64`, `quality: enum` |
| **Ràng buộc ngữ nghĩa** (*semantic contract*) | Giá trị nào được chấp nhận, quan hệ nào phải đúng? | ID dương, sequence dương, số hữu hạn, đơn vị °C |
| **Encoding / wire format** | Dữ liệu thành byte thế nào? | JSON UTF-8, nhị phân little-endian, Protocol Buffers… |

**Schema chưa chắc diễn đạt hết ngữ nghĩa.** Khai báo `valueC` là số thực không tự nói nó đo nhiệt độ Celsius, không chấp nhận `NaN`, hay có nằm trong giới hạn vật lý thiết bị. Các invariant có thể được thể hiện một phần bằng schema và phần còn lại bằng validation hoặc quy tắc nghiệp vụ.

**Định dạng cũng không tự bảo đảm schema.** JSON có thể chứa `{"sensorId":"abc"}`, dù hệ thống chỉ chấp nhận ID số nguyên. Parser JSON vẫn thấy một đối tượng hợp lệ về cú pháp; **ứng dụng** phải quyết định nó có hợp lệ theo hợp đồng hay không.

~~~mermaid
flowchart LR
    A["Domain data / invariant"] --> B["DTO theo schema"]
    B --> C["Encoder: JSON hoặc binary"]
    C --> D["Bytes"]
    D --> E["Decoder theo format"]
    E --> F["Validate / migrate schema"]
    F --> G["Domain data đáng tin cậy"]
~~~

Một điểm quan trọng của DOP là hai hướng này **không bắt buộc dùng cùng representation vật lý trong RAM**. Hệ thống có thể nhận JSON theo bản ghi, kiểm tra thành DTO thuần, rồi chiếu thành cột `Float64Array` cho một phép xử lý theo batch.

## 2. “Tự mô tả” là tự mô tả tới mức nào?

Một thông điệp JSON chứa cấu trúc và nhiều kiểu cơ bản ngay trong dữ liệu:

~~~json
{
  "schemaVersion": 1,
  "samples": [
    { "sensorId": 101, "sequence": 1, "valueC": 25.5, "quality": "valid" },
    { "sensorId": 102, "sequence": 1, "valueC": -4.25, "quality": "rejected" }
  ]
}
~~~

Không cần tệp `.proto` để thấy các trường `samples`, `quality` hay một số JSON. Nhưng người nhận **vẫn không thể tự biết**:

- `sensorId` có phải số nguyên không dấu 32 bit, hay có thể là số bất kỳ?
- `valueC` là °C hay °F? Là giá trị thực hay một số mã hóa?
- `quality` có chấp nhận ngoài `"valid"` và `"rejected"` không?
- Hai dòng cùng `(sensorId, sequence)` có được phép xuất hiện?
- Trường `samples` có tối đa bao nhiêu phần tử?
- Nếu thiếu `quality`, mặc định thế nào? `null` khác vắng mặt không?
- Cấu trúc này thuộc phiên bản nào, và điều gì cần làm khi phiên bản mới đến?

Do đó, **self-describing về cú pháp không đồng nghĩa self-validating về nghiệp vụ**. Một định dạng có kiểu cơ bản và tên trường giúp debug/khám phá dữ liệu, nhưng schema và hợp đồng ứng dụng vẫn cần thiết nếu dữ liệu sẽ được ghi lâu dài hoặc đi qua nhiều dịch vụ.

### Hai trục độc lập

Hãy tách hai câu hỏi:

1. **Payload tự cho biết điều gì?** Tên trường, loại giá trị, độ dài, container schema, metadata…
2. **Ứng dụng ràng buộc dữ liệu bằng gì?** JSON Schema, `.proto`, Avro schema, bảng SQL, schema registry hoặc validation thủ công…

Một payload JSON có thể được kiểm tra bởi **JSON Schema tường minh**. Một container Avro có thể **nhúng schema** trong tệp. Bởi vậy, không nên chia thế giới thành “JSON không có schema” và “binary có schema”; mỗi định dạng có **năng lực tự mô tả** và **cơ chế phát hành hợp đồng** khác nhau.

## 3. Một số định dạng thường gặp

| Định dạng | Dữ liệu trên wire | Schema ở đâu? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **JSON** | Text, tên khóa và các kiểu cơ bản | Có thể dùng JSON Schema, code, tài liệu API, hoặc không có schema chính thức | Dễ đọc/debug; kiểu số và semantic contract phải kiểm soát |
| **CBOR / MessagePack** | Binary có mã loại dữ liệu cơ bản, hỗ trợ mảng/map | Có thể thêm schema riêng; bản thân mã loại không mô tả đầy đủ nghiệp vụ | Giảm overhead text trong một số workload; map có thể dùng khóa chuỗi hoặc kiểu khác |
| **Protocol Buffers** | Binary theo tag số trường và wire type | Thường từ `.proto` hoặc descriptor được phân phối ngoài payload | Trên wire không giữ nguyên tên trường; cần schema để diễn giải kiểu/ý nghĩa |
| **Avro** | Binary theo writer schema | Có thể ngoài payload, qua registry, hoặc nhúng trong object container file | Reader/writer schema resolution là phần quan trọng của tiến hóa |
| **Arrow IPC** | Binary theo mô hình cột, có thông tin schema trong luồng/tệp IPC | Schema của IPC giúp bên đọc hiểu buffer | Hợp với trao đổi dữ liệu dạng cột; không phải mọi raw buffer Arrow đều tự mô tả |
| **Parquet** | File cột có metadata/schema | Thường nằm trong metadata của file | Tối ưu lưu trữ/phân tích theo cột; metadata không thay thế toàn bộ invariant nghiệp vụ |
| **Binary tự thiết kế** | Byte theo offset và kiểu đã quy ước | Do ứng dụng tự phát hành/nhúng version | Có thể nhỏ, nhưng rủi ro tương thích, an toàn decoder và bảo trì cao |

Không suy ra rằng định dạng có tên “binary” sẽ luôn nhanh hơn JSON. `JSON.parse` của một runtime có thể rất tối ưu, trong khi một codec binary tự viết bằng JavaScript phải đọc từng trường. Tương tự, nén dữ liệu, mạng, cấp phát object và mô hình truy cập có thể quyết định chi phí nhiều hơn định dạng đơn lẻ.

### Wire format và container format không giống nhau

Một **message** trên mạng có thể giả định schema được chọn trước qua HTTP `Content-Type` và version của endpoint. Một **tệp lưu lâu dài** thường có lợi nếu chứa hoặc tham chiếu được schema cùng version, đơn vị đo và các metadata cần thiết. Một **raw binary block** có thể hoàn toàn không tự nói loại dữ liệu nào nằm trong đó.

Ví dụ, cùng một Avro schema có thể được dùng trong các cách đóng gói khác nhau; việc có schema **trực tiếp trong từng thông điệp** hay chỉ **một lần trong header của tệp** là quyết định ở lớp container/giao thức.

## 4. So sánh trade-off mà không tuyệt đối hóa

| Tiêu chí | Tự mô tả nhiều ở payload | Schema tường minh, payload tối giản |
| --- | --- | --- |
| Khám phá thủ công | Dễ đọc tên trường/loại cơ bản nếu có công cụ phù hợp | Cần schema/descriptor để diễn giải |
| Kích thước một bản ghi | Có thể lặp tên trường/metadata | Có thể dùng field tag hoặc vị trí ngắn hơn |
| Chi phí parse | Có thể tốn phân tích tên trường/kiểu | Có thể giải mã theo bảng schema/offset |
| Rủi ro thiếu schema | Có thể nhìn được cấu trúc cơ bản | Có thể không giải mã đúng nếu thiếu version/schema |
| Kiểm tra domain | Vẫn bắt buộc | Vẫn bắt buộc |
| Tiến hóa | Có thể thêm trường dễ hơn nếu reader chấp nhận | Phải tuân thủ quy tắc thay đổi tag/layout/schema |
| Debug | Thường thuận tiện với text như JSON | Cần công cụ phát sinh từ schema hoặc decoder |
| Cấu trúc cột/batch | Không bắt buộc theo một layout | Có thể chọn layout phù hợp, nhưng không tự động |
| Chi phí vận hành | Có thể ít công cụ schema hơn lúc đầu | Có thể cần registry, code generation, kiểm thử tương thích |
| Tính an toàn | Có thể có payload lớn, sâu, dữ liệu sai kiểu | Có thể có offset/length sai, version lỗi, parser không an toàn |

Điều cần tối ưu là **tổng chi phí hệ thống**: kích cỡ byte, độ trễ encode/decode, CPU, allocation, truyền mạng, chi phí quản lý schema, khả năng kiểm thử, và độ an toàn khi nâng cấp.

## 5. Đặt hợp đồng dữ liệu trước khi chọn codec

Ta sử dụng một batch quan sát nhiệt độ. Mỗi mẫu có:

- `sensorId`: ID cảm biến, số nguyên từ `1` đến `2³²−1`.
- `sequence`: thứ tự mẫu của cảm biến, số nguyên từ `1` đến `2³²−1`.
- `valueC`: số thực hữu hạn, đơn vị **độ Celsius**.
- `quality`: một trong `"valid"` hoặc `"rejected"`.
- Cặp `(sensorId, sequence)` **không được trùng** trong cùng batch.
- Số mẫu trong một batch không vượt `100.000`.
- `schemaVersion`: phiên bản hợp đồng dữ liệu, hiện tại bằng `1`.

Ở đây, `"rejected"` là thông tin chất lượng của phép đo, **không có nghĩa bỏ trường `valueC`**. Hợp đồng ví dụ yêu cầu mọi `valueC` vẫn hữu hạn; nếu muốn biểu diễn “không có phép đo”, cần schema khác hoặc trường presence riêng.

~~~ts
type Quality = "valid" | "rejected";

type Sample = Readonly<{
  sensorId: number;
  sequence: number;
  valueC: number;
  quality: Quality;
}>;

type SampleBatch = Readonly<{
  schemaVersion: 1;
  samples: readonly Sample[];
}>;

const MAX_SAMPLES = 100_000;
const UINT32_MAX = 0xffff_ffff;
~~~

**Lưu ý:** `number` trong TypeScript/JavaScript không tự mang ý nghĩa `uint32` hay `float64 finite`. Kiểu TypeScript cũng bị xóa khi chạy. Vì thế cần **kiểm tra runtime** ở ranh giới nhận dữ liệu.

Bản ghi mẫu:

~~~json
{
  "schemaVersion": 1,
  "samples": [
    { "sensorId": 101, "sequence": 1, "valueC": 25.5, "quality": "valid" },
    { "sensorId": 102, "sequence": 1, "valueC": -4.25, "quality": "rejected" }
  ]
}
~~~

## 6. Parser runtime: biến dữ liệu không tin cậy thành record được kiểm tra

Không nên viết `const batch = JSON.parse(text) as SampleBatch` rồi tin dữ liệu vì TypeScript báo đúng kiểu. `as` không chạy validation. Hãy dùng `unknown` và kiểm tra từng trường.

~~~ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function readUint32Positive(
  value: unknown,
  field: string
): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > UINT32_MAX
  ) {
    throw new Error(field + " phải là số nguyên uint32 dương");
  }
  return value;
}

function parseSampleBatch(input: unknown): SampleBatch {
  if (!isRecord(input) || input.schemaVersion !== 1) {
    throw new Error("Schema version không được hỗ trợ");
  }

  if (!Array.isArray(input.samples) ||
      input.samples.length > MAX_SAMPLES) {
    throw new Error("samples phải là mảng trong giới hạn");
  }

  const seen = new Set<string>();
  const samples: Sample[] = [];

  for (const raw of input.samples) {
    if (!isRecord(raw)) {
      throw new Error("Mỗi sample phải là object");
    }

    const sensorId = readUint32Positive(raw.sensorId, "sensorId");
    const sequence = readUint32Positive(raw.sequence, "sequence");
    const key = String(sensorId) + ":" + String(sequence);

    if (seen.has(key)) {
      throw new Error("Trùng (sensorId, sequence): " + key);
    }
    seen.add(key);

    if (
      typeof raw.valueC !== "number" ||
      !Number.isFinite(raw.valueC)
    ) {
      throw new Error("valueC phải là số hữu hạn");
    }

    if (raw.quality !== "valid" && raw.quality !== "rejected") {
      throw new Error("quality không được hỗ trợ");
    }

    samples.push(Object.freeze({
      sensorId,
      sequence,
      valueC: raw.valueC,
      quality: raw.quality,
    }));
  }

  return Object.freeze({
    schemaVersion: 1,
    samples: Object.freeze(samples),
  });
}
~~~

Hàm này có những đặc tính:

- Sao chép các **trường đã được nhận diện**, không đưa thẳng object mạng vào domain.
- Từ chối `null`, chuỗi giả làm số, `NaN`/`Infinity` và số ID ngoài miền.
- Phát hiện trùng khóa `(sensorId,sequence)` trong **cùng batch**.
- Chấp nhận batch rỗng nhưng vẫn có `schemaVersion = 1`.
- Cố ý **không xử lý trường lạ**. Đây là chính sách của bài học: trường mới có thể được bỏ qua ở biên **chỉ nếu hợp đồng cho phép**. Không được merge những trường không biết vào state, quyền hạn hoặc object hệ thống.

`Object.freeze` bảo vệ object/array đã tạo ở mức runtime trong ví dụ này, nhưng **không phải giải pháp bất biến sâu tổng quát** cho mọi object có `Map`, `Date` hoặc `TypedArray` bên trong. Các giá trị ở đây chỉ là number và chuỗi, nên không tồn tại alias tới một buffer có thể bị sửa qua view khác.

### Giới hạn của validator

Schema theo hình dạng là một phần của bảo đảm. Để dùng trong môi trường thực, còn phải định nghĩa:

- Cảm biến có thuộc người gửi hay tenant này không (**authorization**)?
- `sequence` phải tăng theo từng cảm biến hay chỉ không trùng trong batch?
- Giá trị nhiệt độ có cần nằm trong miền vật lý/hợp đồng thiết bị không?
- Batch có được nhận ngoài thứ tự không?
- Khi retry, cùng `(sensorId, sequence)` xuất hiện ở batch khác có phải message trùng không?

Những câu hỏi này không tự được giải quyết bởi JSON, binary hay TypeScript. Chúng thuộc về **ngữ nghĩa miền và ranh giới lưu trữ**.

## 7. Cách 1: encode/decode bằng JSON UTF-8

JSON thể hiện field name và cấu trúc trong payload. Chúng ta vẫn dùng **cùng validator** để không cho định dạng quyết định ý nghĩa dữ liệu.

~~~ts
const MAX_JSON_BYTES = 4 * 1024 * 1024;

function encodeJson(batch: SampleBatch): Uint8Array {
  const safe = parseSampleBatch(batch);
  const bytes = new TextEncoder().encode(JSON.stringify(safe));

  if (bytes.byteLength > MAX_JSON_BYTES) {
    throw new Error("JSON vượt giới hạn byte");
  }
  return bytes;
}

function decodeJson(bytes: Uint8Array): SampleBatch {
  if (bytes.byteLength > MAX_JSON_BYTES) {
    throw new Error("JSON vượt giới hạn byte");
  }

  // fatal=true: từ chối byte UTF-8 không hợp lệ.
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  const untrusted: unknown = JSON.parse(text);
  return parseSampleBatch(untrusted);
}

const untrustedExample: unknown = {
  schemaVersion: 1,
  samples: [
    { sensorId: 101, sequence: 1, valueC: 25.5, quality: "valid" },
    { sensorId: 102, sequence: 1, valueC: -4.25, quality: "rejected" },
  ],
};

const goodBatch = parseSampleBatch(untrustedExample);
const jsonBytes = encodeJson(goodBatch);
const fromJson = decodeJson(jsonBytes);

console.log(fromJson.samples.length);        // 2
console.log(fromJson.samples[0]?.valueC);     // 25.5
console.log(new TextDecoder().decode(jsonBytes));
// Chuỗi JSON có các tên trường và giá trị tương ứng.
~~~

**Cân nhắc khi dùng JSON:**

- `JSON.stringify` không tự kiểm tra hợp đồng. Trong JavaScript, `NaN` và `Infinity` khi serialize thành số JSON có thể biến thành `null`; parser của chúng ta từ chối các giá trị này **trước** serialize.
- `undefined`, giá trị không có trường và `null` có ngữ nghĩa khác nhau; JSON encode không bảo toàn mọi khác biệt của object JavaScript.
- `BigInt` không được `JSON.stringify` hỗ trợ trực tiếp theo mặc định; nếu cần số nguyên 64 bit vượt miền an toàn của `number`, phải định nghĩa cách chuyển thành chuỗi, object hoặc codec hỗ trợ.
- Giá trị `-0` có thể bị chuẩn hóa thành `0` khi JSON stringify; nếu bit pattern hoặc dấu của zero quan trọng, cần hợp đồng riêng.
- `Date`, `Map`, `Set`, class instance không tự trở thành dữ liệu JSON với đầy đủ ngữ nghĩa gốc.
- Byte UTF-8 và số ký tự JavaScript **không phải một đại lượng**. Đo kích thước wire bằng `bytes.byteLength`.

**Ghi chú an toàn:** `JSON.parse` chấp nhận một số kiểu dữ liệu cú pháp mà ứng dụng không cần, và parse một tài liệu rất sâu/lớn có thể tốn CPU/memory. Bên nhận phải giới hạn payload tại cổng vào và tránh merge tùy ý khóa của object chưa tin cậy vào object cấu hình hoặc prototype. Giới hạn byte không tự ngăn mọi kiểu payload gây tốn tài nguyên; có thể cần giới hạn độ sâu, số phần tử và timeout ở lớp phục vụ.

## 8. Cách 2: schema nhị phân cố định với header phiên bản

Bây giờ ta dùng **chính kiểu `SampleBatch`** nhưng không lặp tên trường. Để giải mã, cả hai phía phải biết **schema nhị phân tường minh**.

### Hợp đồng wire version 1

| Offset | Kích thước | Kiểu | Ý nghĩa |
| --- | ---: | --- | --- |
| `0…3` | 4 byte | ASCII | Magic `SMP1` |
| `4` | 1 byte | `uint8` | Schema version, phải bằng 1 |
| `5…8` | 4 byte | `uint32 little-endian` | Số mẫu `N` |
| `9…` | `17×N` byte | Records | `N` bản ghi liên tiếp |

Mỗi record **17 byte** theo đúng thứ tự:

| Offset tương đối | Kích thước | Kiểu | Ý nghĩa |
| --- | ---: | --- | --- |
| `+0` | 4 | `uint32 LE` | `sensorId` |
| `+4` | 4 | `uint32 LE` | `sequence` |
| `+8` | 8 | `float64 LE` | `valueC` |
| `+16` | 1 | `uint8` | `quality`: 0=valid, 1=rejected |

Ký hiệu **LE (little-endian)** nghĩa là byte có trọng số thấp của số nhiều byte được ghi trước. `uint8` không có vấn đề endian. Phần tử của `DataView` có phương thức đọc/ghi số theo endian được chỉ định, nên ta không dựa vào endianness mặc định của một nền tảng hay `TypedArray` native view.

Công thức chiều dài:

\[
\text{bytes} = 9 + 17N,\qquad 0\le N\le100{,}000.
\]

Với hai sample ở mục 7, tổng là:

\[
9 + 17\times2 = 43\ \text{byte}.
\]

Đây là payload **không nén** của schema v1, chưa tính HTTP/TCP/TLS framing hay metadata khác ở hệ thống thật. JSON có kích thước thay đổi theo độ dài tên trường và dữ liệu; một con số 43 byte không tự chứng minh binary sẽ nhanh hơn khi đo encode/decode end-to-end.

### Mã hóa bằng DataView

~~~ts
const HEADER_BYTES = 9;
const RECORD_BYTES = 17;
const MAX_BINARY_BYTES = HEADER_BYTES + MAX_SAMPLES * RECORD_BYTES;

const MAGIC = [0x53, 0x4d, 0x50, 0x31] as const; // "SMP1"

function encodeBinary(input: SampleBatch): Uint8Array {
  const batch = parseSampleBatch(input);
  const count = batch.samples.length;
  const bytes = new Uint8Array(HEADER_BYTES + count * RECORD_BYTES);
  const view = new DataView(
    bytes.buffer,
    bytes.byteOffset,
    bytes.byteLength
  );

  bytes.set(MAGIC, 0);
  view.setUint8(4, 1);
  view.setUint32(5, count, true); // true = little-endian

  let offset = HEADER_BYTES;

  for (const sample of batch.samples) {
    view.setUint32(offset, sample.sensorId, true);
    view.setUint32(offset + 4, sample.sequence, true);
    view.setFloat64(offset + 8, sample.valueC, true);
    view.setUint8(offset + 16, sample.quality === "valid" ? 0 : 1);

    offset += RECORD_BYTES;
  }

  return bytes;
}
~~~

Điều kiện `MAX_SAMPLES` được thực thi **trước khi cấp phát buffer** nhờ `parseSampleBatch`. Nếu không giới hạn count, một packet với header giả mạo có thể khiến decoder cố cấp phát vùng khổng lồ hoặc tính sai offset.

### Giải mã và kiểm tra từng ranh giới

~~~ts
function decodeBinary(bytes: Uint8Array): SampleBatch {
  if (
    bytes.byteLength < HEADER_BYTES ||
    bytes.byteLength > MAX_BINARY_BYTES
  ) {
    throw new Error("Độ dài thông điệp không hợp lệ");
  }

  const view = new DataView(
    bytes.buffer,
    bytes.byteOffset, // Quan trọng nếu bytes là subarray của buffer khác.
    bytes.byteLength
  );

  for (let i = 0; i < MAGIC.length; i++) {
    if (view.getUint8(i) !== MAGIC[i]) {
      throw new Error("Magic header không hợp lệ");
    }
  }

  const version = view.getUint8(4);
  if (version !== 1) {
    throw new Error("Phiên bản binary không được hỗ trợ");
  }

  const count = view.getUint32(5, true);
  if (
    count > MAX_SAMPLES ||
    bytes.byteLength !== HEADER_BYTES + count * RECORD_BYTES
  ) {
    throw new Error("Count và chiều dài không khớp");
  }

  const samples: Sample[] = [];
  let offset = HEADER_BYTES;

  for (let i = 0; i < count; i++) {
    const flag = view.getUint8(offset + 16);
    if (flag !== 0 && flag !== 1) {
      throw new Error("Mã quality không hợp lệ");
    }

    const quality: Quality = flag === 0 ? "valid" : "rejected";
    samples.push({
      sensorId: view.getUint32(offset, true),
      sequence: view.getUint32(offset + 4, true),
      valueC: view.getFloat64(offset + 8, true),
      quality,
    });
    offset += RECORD_BYTES;
  }

  // Dùng lại cùng hợp đồng miền: ID dương/duy nhất, số hữu hạn…
  return parseSampleBatch({ schemaVersion: 1, samples });
}

const encoded = encodeBinary(goodBatch);
const decoded = decodeBinary(encoded);

console.log(encoded.byteLength);       // 43
console.log(decoded.samples.length);   // 2
console.log(decoded.samples[1]?.quality); // "rejected"
~~~

**Bốn quyết định an toàn đáng ghi nhớ:**

1. Kiểm tra chiều dài tối thiểu và tối đa trước khi đọc header.
2. Kiểm tra magic/version và `count`, rồi yêu cầu **chiều dài chính xác**, không lặng lẽ bỏ byte thừa hoặc đọc thiếu.
3. `DataView` dùng `bytes.byteOffset` và `bytes.byteLength`, phù hợp cả khi `Uint8Array` chỉ là một view vào buffer lớn.
4. Dữ liệu đã giải mã **vẫn đi qua validator miền**. Đọc được một `float64` từ wire chưa chứng minh nó hữu hạn hoặc có ý nghĩa nghiệp vụ.

Ở đây, byte sequence có layout đơn giản nhưng **không chứa tên trường**. Nếu người nhận không có tài liệu schema, nó không biết bốn byte đầu record là ID hay số lượng và không thể tự suy ra đơn vị `valueC`. Magic/version giúp **nhận dạng phiên bản codec**, không thay cho schema.

## 9. Round-trip và kiểm thử hai codec theo cùng hợp đồng

Một encoder và decoder đúng cần giữ **ngữ nghĩa dữ liệu**: từ một record đã được kiểm tra, mã hóa rồi giải mã phải thu được các trường được yêu cầu, trong giới hạn số học đã công bố.

~~~ts
function assertSameBatch(a: SampleBatch, b: SampleBatch): void {
  if (
    a.schemaVersion !== b.schemaVersion ||
    a.samples.length !== b.samples.length
  ) {
    throw new Error("Khác phiên bản hoặc số lượng mẫu");
  }

  for (let i = 0; i < a.samples.length; i++) {
    const x = a.samples[i]!;
    const y = b.samples[i]!;

    if (
      x.sensorId !== y.sensorId ||
      x.sequence !== y.sequence ||
      x.valueC !== y.valueC ||
      x.quality !== y.quality
    ) {
      throw new Error("Sai bản ghi ở index " + i);
    }
  }
}

const original = parseSampleBatch(untrustedExample);

assertSameBatch(original, decodeJson(encodeJson(original)));
assertSameBatch(original, decodeBinary(encodeBinary(original)));
console.log("Round-trip thành công");
~~~

Trong dữ liệu minh họa, `valueC` là số hữu hạn thông thường nên so sánh `!==` đủ để đối chiếu giá trị. Nếu hợp đồng cần phân biệt `-0` với `0`, giá trị `NaN` hoặc bit pattern số thực, phải thiết kế phép đối chiếu khác và chấp nhận rằng JSON chuẩn không bảo toàn toàn bộ trạng thái bit của `number`.

### Thử input lỗi

~~~ts
function mustReject(action: () => unknown): void {
  let failed = false;

  try {
    action();
  } catch {
    failed = true;
  }

  if (!failed) throw new Error("Đáng ra phải từ chối input");
}

mustReject(() => parseSampleBatch({
  schemaVersion: 1,
  samples: [{ sensorId: "101", sequence: 1,
    valueC: 25.5, quality: "valid" }],
}));

mustReject(() => parseSampleBatch({
  schemaVersion: 1,
  samples: [{ sensorId: 101, sequence: 1,
    valueC: Infinity, quality: "valid" }],
}));

const truncated = encoded.subarray(0, encoded.byteLength - 1);
mustReject(() => decodeBinary(truncated));

const brokenVersion = encoded.slice();
brokenVersion[4] = 2;
mustReject(() => decodeBinary(brokenVersion));

const brokenFlag = encoded.slice();
brokenFlag[HEADER_BYTES + 16] = 99;
mustReject(() => decodeBinary(brokenFlag));
~~~

`subarray()` trong test tạo view dùng chung với `encoded` nhưng chỉ được đọc đồng bộ; `slice()` tạo bản sao để ta có thể sửa một byte mà không phá mẫu gốc. Trong luồng đồng thời thực, không được để writer sửa buffer trong khi decoder đang đọc nếu không có quyền sở hữu/đồng bộ phù hợp.

**Không nên chỉ kiểm thử dữ liệu đẹp.** Decoder nhị phân đặc biệt cần các test về chiều dài 0, header thiếu, `count` quá lớn, thứ tự byte sai, extra trailing bytes, giá trị float không hữu hạn, enum không hợp lệ, ID trùng và giao thức phiên bản chưa hỗ trợ.

## 10. Schema evolution: thay đổi dữ liệu phải có quy tắc tương thích

Một schema không đứng yên mãi. Sau khi triển khai, ta có thể muốn bổ sung:

- `deviceModel` hoặc `location` cho mỗi mẫu.
- `capturedAtMs` và timezone/nguồn thời gian.
- Mã quality mới như `"calibrating"`.
- Đơn vị hiển thị khác `valueC`.
- Giá trị số có độ chính xác hoặc miền khác.

Mỗi thay đổi cần xem xét **reader cũ** và **writer cũ**.

### Ba mức tương thích

| Khái niệm | Ý nghĩa trong một hệ triển khai |
| --- | --- |
| **Backward compatibility** | Reader **mới** đọc được dữ liệu do writer **cũ** tạo |
| **Forward compatibility** | Reader **cũ** đọc được dữ liệu do writer **mới** tạo |
| **Full compatibility** | Cả hai chiều trên đều được hỗ trợ theo hợp đồng |

Đây là định nghĩa theo **khả năng reader xử lý dữ liệu**, không chỉ việc một parser “không crash”. Đọc được nhưng hiểu sai đơn vị, status hoặc thời điểm vẫn là **không tương thích về ngữ nghĩa**.

### Ví dụ: thêm trường tùy chọn

Schema v1:

~~~json
{ "sensorId": 101, "sequence": 1, "valueC": 25.5, "quality": "valid" }
~~~

Schema v2 muốn thêm `deviceModel`:

~~~json
{
  "sensorId": 101,
  "sequence": 1,
  "valueC": 25.5,
  "quality": "valid",
  "deviceModel": "T-200"
}
~~~

Một reader cũ **có thể** tiếp tục dùng v2 nếu hợp đồng của nó cho phép **bỏ qua trường không biết** và phiên bản/wrapper không bắt nó từ chối v2. Trong ví dụ parser của bài này, `schemaVersion` phải bằng `1` nên **payload v2 với `schemaVersion = 2` sẽ bị từ chối**, dù các trường còn lại giống v1. Điều đó là một **quyết định an toàn có chủ ý**, không phải hạn chế bắt buộc của JSON.

Một reader mới có thể tiếp nhận v1 nếu `deviceModel` là tùy chọn hoặc có giá trị mặc định **được định nghĩa rõ**. Không tự thêm default tùy tiện có thể làm sai dữ liệu lịch sử.

### Schema nhị phân cần quy tắc nâng cấp

Với layout cố định `SMP1`, thêm một byte vào mỗi record v1 mà không thay header hoặc version sẽ khiến decoder cũ tính sai offset hoặc từ chối chiều dài. Một phương án là:

- Định nghĩa `version = 2` và bảng layout v2 rõ ràng.
- Viết decoder nhận biết v1/v2, rồi **chuẩn hóa** cả hai thành cùng kiểu miền mới.
- Có test file/message cũ đã lưu (*golden fixtures*) cho các phiên bản còn được hỗ trợ.
- Chọn thời điểm cho writer phát v2 sau khi reader cần thiết đã được nâng cấp.

Giao thức có **field tag** như Protocol Buffers thường có quy tắc tiến hóa khác: thêm trường mới ở tag mới có thể được reader cũ bỏ qua; tuyệt đối không tùy tiện **tái sử dụng field number** cho ý nghĩa không tương thích. Việc xử lý unknown field, default, presence, repeated field và enum còn phụ thuộc phiên bản schema/runtime, nên phải kiểm tra chính xác với hệ công cụ đang dùng.

### Reader schema và writer schema

Với những hệ như Avro, có thể có **writer schema** mô tả dữ liệu đã được mã hóa và **reader schema** mô tả cách bên nhận muốn đọc. Một cơ chế *schema resolution* xử lý các trường hợp tương thích đã được đặc tả; nó không tự chuyển đổi đúng những thay đổi **ngữ nghĩa** như từ °C sang °F nếu không có quy tắc nghiệp vụ.

**Nguyên tắc:** version field, schema registry và generated code giúp xác định hình dạng. Chúng không thay thế **migrate/validate theo ý nghĩa dữ liệu**.

## 11. Đặt schema ở đâu: nhúng, tham chiếu hay phân phối trước?

Có ba mô hình thường gặp:

### 11.1. Nhúng schema hoặc metadata mô tả trong dữ liệu

Phù hợp với tệp lưu lâu, trao đổi không có môi trường chung hoặc công cụ phân tích cần đọc nhiều tập dữ liệu độc lập. Tuy nhiên, schema và metadata làm tăng kích thước container; ở nhiều định dạng chi phí đó được trả **một lần cho cả tệp** thay vì cho mỗi record.

Ví dụ Arrow IPC hoặc Parquet chứa thông tin schema trong cấu trúc tệp/stream, giúp một reader phù hợp hiểu layout các cột. Nhưng nó vẫn cần các **quy tắc miền** khác để xác nhận ID, đơn vị và chất lượng dữ liệu.

### 11.2. Tham chiếu schema bằng ID/fingerprint

Một message nhỏ có thể mang `schemaId`; bên nhận dùng registry để lấy schema hoặc cache schema đã biết. Lợi ích là giảm lặp thông tin schema trong mỗi thông điệp; đổi lại phải quản lý:

- Tính sẵn sàng, cache và quyền truy cập schema registry.
- Chính sách khi schema ID không nhận diện được.
- Thay đổi/cập nhật schema có được giữ tính bất biến theo ID không.
- Quản lý phiên bản, compatibility checks và rollback.
- Trường hợp hệ thống hoạt động offline hoặc lưu dữ liệu nhiều năm.

**Không được coi schemaId là bằng chứng dữ liệu đáng tin cậy.** Payload vẫn có thể hỏng, bị giả mạo hoặc vi phạm ràng buộc ngữ nghĩa.

### 11.3. Phát hành hợp đồng ngoài payload

Một endpoint HTTP có thể dùng version của API, `Content-Type` và tài liệu schema đã công bố. Phương án này đơn giản nếu hai bên có quy trình triển khai rõ. Rủi ro tăng nếu file tồn tại lâu sau khi tài liệu gốc đã đổi, hoặc một client cũ gửi dữ liệu không đúng phiên bản.

Một dự án có thể kết hợp cả ba: schema được quản lý tập trung, một ID đi cùng message, còn snapshot schema và metadata được nhúng vào tệp archive.

## 12. Tuần tự hóa theo bản ghi hay theo cột?

Việc chọn schema/format không chỉ ảnh hưởng lượng byte wire; nó còn tác động tới **cấu trúc dữ liệu sau khi giải mã**.

### Biểu diễn theo bản ghi (AoS logic)

~~~ts
const records: readonly Sample[] = goodBatch.samples;

function sumValidRecords(samples: readonly Sample[]): number {
  let result = 0;

  for (const sample of samples) {
    if (sample.quality === "valid") result += sample.valueC;
  }

  return result;
}

console.log(sumValidRecords(records)); // 25.5
~~~

Đây là biểu diễn thuận tiện khi truy vấn một sample theo ID, log, debug hoặc trả DTO. Nhưng một phép thống kê trên hàng triệu mẫu có thể chỉ cần `valueC` và `quality`, không đọc `sensorId`/`sequence` trong vòng lặp.

### Chiếu thành cột (SoA) để xử lý theo lô

~~~ts
type SampleColumns = Readonly<{
  valuesC: Float64Array;
  valid: Uint8Array;
}>;

function toColumns(batch: SampleBatch): SampleColumns {
  const n = batch.samples.length;
  const valuesC = new Float64Array(n);
  const valid = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const item = batch.samples[i]!;
    valuesC[i] = item.valueC;
    valid[i] = item.quality === "valid" ? 1 : 0;
  }

  return { valuesC, valid };
}

function sumValidColumns(columns: SampleColumns): number {
  const { valuesC, valid } = columns;

  if (valuesC.length !== valid.length) {
    throw new Error("Các cột không cùng số phần tử");
  }

  let result = 0;
  for (let i = 0; i < valuesC.length; i++) {
    if (valid[i] === 1) result += valuesC[i]!;
  }
  return result;
}

const columns = toColumns(goodBatch);
console.log(sumValidColumns(columns)); // 25.5
~~~

`Float64Array` và `Uint8Array` chứa các phần tử số liên tiếp trong **từng mảng**, thuận tiện cho một số phép quét theo cột. Nhưng `toColumns` cần **một lượt chuyển đổi và cấp phát**; nếu chỉ cần tính tổng một lần, cách quét record trực tiếp có thể tốt hơn. Không được khẳng định SoA luôn nhanh hơn nếu chưa đo cả chi phí decode + projection + query.

**Lỗi dễ xảy ra:** nếu sắp xếp `valuesC` mà quên sắp xếp `valid` tương ứng, các cột không còn đại diện cho cùng sample. Mọi cột trong cùng projection cần chung **thứ tự, logical length và phiên bản nguồn**.

### ECS và SIMD có liên quan gì?

Trong **ECS**, một system có thể chỉ cần các cột `Position` và `Velocity`; không cần serialize mọi trường hoặc mọi hành vi của một object. Khi trao đổi dữ liệu giữa các hệ, có thể chọn schema phục vụ **mẫu truy cập cần truyền**, thay vì xuất toàn bộ object graph nội bộ.

**Batch processing** giúp mã hóa nhiều record một lượt, giảm overhead gọi I/O. **SIMD** có thể có lợi trên dữ liệu số đồng nhất, liên tiếp; nhưng dùng `TypedArray` hoặc một định dạng binary **không đảm bảo** runtime phát lệnh SIMD. Tính cục bộ và băng thông bộ nhớ là thuộc tính của **đường xử lý sau decode**, không chỉ của kích thước payload trên mạng.

## 13. Zero-copy, buffer reuse và quyền sở hữu

Một codec nhận `Uint8Array` có thể nhận cả một **view** lên vùng byte lớn hơn. Cần phân biệt:

- **Copy:** hai vùng byte độc lập, có thể sửa một bên mà không thay bên kia.
- **View/alias:** nhiều tham chiếu cùng đọc/ghi một buffer.
- **Transfer ownership:** một môi trường hỗ trợ chuyển quyền sử dụng buffer sang worker; bên gửi không nên tiếp tục dùng buffer cũ.
- **Shared memory:** các worker cùng thấy vùng nhớ; cần đồng bộ/ownership theo môi trường.

Trong decoder binary ở mục 8, `DataView` đọc trực tiếp trên vùng byte được truyền vào; đó là **tránh sao chép bytes trong giai đoạn đọc**, nhưng các `Sample` được tạo sau đó là **object mới**, không phải toàn bộ pipeline zero-copy. Nếu decode thành các cột `TypedArray` mới, vẫn có chi phí tạo bộ đệm và ghi phần tử.

Với dữ liệu có endian khác, các trường nằm xen kẽ như record 17 byte và yêu cầu validate domain, việc chỉ **reinterpret** toàn bộ buffer thành `Float64Array` không tự cho ra đúng cột `valueC`. Thậm chí offset của record có thể không phù hợp alignment của typed array. `DataView` thích hợp cho các field nhị phân không căn hàng; muốn dạng cột tối ưu phải thiết kế hoặc chuyển layout phù hợp.

### Không giải phóng/reuse buffer quá sớm

~~~text
Producer nhận bytes trong buffer A.
Decoder bắt đầu đọc buffer A.
Producer trả A về pool.
Message tiếp theo ghi đè A.
Decoder tiếp tục đọc → dữ liệu có thể bị trộn phiên bản.
~~~

Một thiết kế đúng có thể:

1. Cho decoder **sở hữu buffer** đến khi hoàn tất và rồi mới trả pool.
2. Sao chép vùng cần thiết sang buffer khác rồi trả vùng đầu vào sớm.
3. Chuyển quyền sở hữu thực sự sang worker/decoder, với giao thức trả rõ ràng.

`Readonly<Uint8Array>` ở cấp TypeScript không đủ để ngăn những alias khác sửa byte. Khi công bố snapshot hoặc dùng nhiều worker, phải xác định ai có quyền ghi và lúc nào reader được đọc.

## 14. Đóng khung (framing) khi truyền liên tục

Một cuộc gọi `read()` trên TCP/stream có thể trả **một phần message**, **nhiều message**, hoặc dữ liệu chia thành các chunk khác kích thước logical message. Không được mặc định “một lần read = một JSON object hay một binary batch”.

Các cách đóng khung:

| Cách | Ý tưởng | Điều cần chú ý |
| --- | --- | --- |
| **Length prefix** | Ghi số byte payload trước payload | Kiểm tra độ dài trước cấp phát, endian, giới hạn |
| **Delimiter/NDJSON** | Một JSON value trên mỗi dòng | Encoder phải escape newline trong chuỗi; giới hạn độ dài dòng |
| **Định dạng container** | Header + schema/metadata + các block | Reader phải hiểu block, kích thước và kiểm tra hỏng |
| **Protocol framing có sẵn** | HTTP body, message broker frame, RPC framing | Không lẫn message boundary với chunk đọc transport |
| **Record count + fixed size** | Header biết chính xác tổng byte | Phải có đủ header để suy length; version xác định kích cỡ record |

Schema `SMP1` ở trên có record size cố định và count trong header nên một parser stream có thể đợi **đủ 9 byte header**, đọc count (sau kiểm tra max), rồi đợi đủ `9 + 17N` byte để giao cho `decodeBinary`. Nếu cho phép nhiều message nối nhau trong stream, parser sẽ tách từng frame theo độ dài tính được.

Một **length prefix** 4 byte độc lập cũng có thể được thêm trước payload để hỗ trợ message variable-length về sau, nhưng cần định nghĩa thống nhất: endian, max bytes, liệu prefix có tính chính nó không, và cách xử lý khi client ngắt giữa chừng.

**Không cấp phát từ length tùy ý do mạng gửi mà chưa kiểm tra giới hạn.** Một số byte chưa đủ hoặc count giả mạo có thể gây từ chối dịch vụ. Decoder cần giới hạn bộ nhớ, thời gian, tổng message đang chờ và số kết nối in-flight; đó là phần của hợp đồng vận hành.

## 15. Schema tường minh giúp gì cho kiểm thử và quản trị?

Lợi ích của một schema rõ không chỉ là compact payload. Nó giúp:

- **Code generation:** tạo kiểu dữ liệu và codec cho nhiều ngôn ngữ.
- **Contract tests:** producer và consumer cùng xác minh hình dạng thông điệp.
- **Compatibility checks:** phát hiện thay đổi có nguy cơ phá reader/writer cũ.
- **Migrate dữ liệu lịch sử:** xác định rõ dữ liệu thuộc phiên bản nào.
- **Data catalog/lineage:** biết trường nào là ID, đơn vị đo và nguồn dữ liệu.
- **Quản lý privacy:** xác định trường nhạy cảm, kiểm soát việc ghi log hoặc xuất dữ liệu.
- **Khả năng replay:** đọc lại dữ liệu có schema/version đã lưu thay vì đoán cấu trúc cũ.

Tuy nhiên, schema cũng tạo chi phí: cập nhật tài liệu, versioning, registry, build pipeline và test nhiều phiên bản. Một JSON schema do team không duy trì có thể tệ hơn một hợp đồng đơn giản được kiểm tra nghiêm túc.

### Hợp đồng ngoài schema

Một message chứa dữ liệu người dùng có thể **hợp lệ về schema** nhưng không được phép xử lý vì thiếu quyền. Tương tự, checksum có thể xác nhận byte không thay đổi ngẫu nhiên nhưng không chứng minh người gửi đáng tin. Nếu cần bảo vệ khỏi giả mạo, phải có **authentication, authorization, integrity/authenticity** phù hợp như TLS và cơ chế xác thực thông điệp theo thiết kế hệ thống.

Không được coi hash, magic, version hoặc schema registry là giải pháp bảo mật thay cho kiểm tra danh tính và quyền.

## 16. Lựa chọn định dạng theo workload, không theo danh tiếng

Một ma trận quyết định minh họa:

| Nhu cầu | Hướng đáng thử | Câu hỏi phải kiểm chứng |
| --- | --- | --- |
| API công khai, debug và tích hợp đa nền tảng | JSON + schema/validation | Payload, latency, lỗi kiểu và nhu cầu tương thích |
| RPC nội bộ khối lượng lớn | Protobuf hoặc một codec có schema, generated types | Schema distribution, CPU encode/decode, byte, version |
| Dòng sự kiện lưu lâu, thay đổi schema thường xuyên | Định dạng có schema registry/container phù hợp | Reader/writer compatibility, replay, batch và idempotency |
| Trao đổi batch dạng cột giữa tác vụ phân tích | Arrow IPC hoặc định dạng cột phù hợp | Chi phí chuyển layout, memory ownership, schema |
| Lưu trữ phân tích và đọc vài cột | Parquet hoặc định dạng cột có compression/metadata | Predicate pushdown, file sizes, schema evolution |
| Thiết bị nhúng có giới hạn byte và runtime | Giao thức binary được chuẩn hóa hoặc layout cố định đã version | Endian, bounds, schema tooling, nâng cấp thiết bị |
| Công cụ vận hành cần xem payload bằng mắt | JSON hoặc chế độ debug text đi kèm | Không lộ trường nhạy cảm, không dùng debug format thay contract |

Ví dụ, một hệ telemetry có thể dùng JSON ở **biên nhận dữ liệu**, chuyển thành record miền đã xác minh, rồi mã hóa theo schema binary khi đẩy batch qua dịch vụ nội bộ, và cuối cùng lưu file cột cho phân tích. **Không có yêu cầu mọi chặng phải cùng một định dạng**, miễn là các phép chuyển giữ đúng ngữ nghĩa và có hợp đồng phiên bản.

### Độ nén và overhead

Text JSON thường lặp tên trường nên payload thô có thể lớn; nhưng **compression** có thể giảm đáng kể những chuỗi lặp lại. Một số codec binary cũng có overhead riêng hoặc hỗ trợ nén theo block/cột. Vì vậy, khi so sánh truyền mạng cần đo **kích thước sau nén, CPU nén/giải nén, latency và tải**; không kết luận chỉ từ số byte thô của một ví dụ nhỏ.

### Binary nhỏ hơn không mặc nhiên giải mã nhanh hơn

`DataView` đọc từng field trong vòng lặp JavaScript, còn `JSON.parse` có thể được tối ưu sâu trong engine. Nếu binary decoder tự tạo mỗi record thành object, nó vẫn có allocation. Nếu ứng dụng chỉ cần tính tổng `valueC`, một decoder binary có thể quét và tổng hợp trực tiếp không tạo từng object; nhưng đó là **thay đổi thuật toán và hợp đồng đầu ra**, không chỉ thay định dạng. Phải so sánh cùng một công việc hoặc công bố rõ sự khác biệt.

## 17. Thiết kế benchmark công bằng

Một benchmark hợp lệ nên tách các giai đoạn sau:

~~~mermaid
flowchart LR
    A["Nguồn domain"] --> B["Validate / normalize"]
    B --> C["Encode"]
    C --> D["Bytes / compression / network"]
    D --> E["Decode"]
    E --> F["Validate / migrate"]
    F --> G["Projection AoS/SoA"]
    G --> H["Query / batch compute"]
~~~

**Các đại lượng cần đo:**

| Metric | Ý nghĩa |
| --- | --- |
| **Raw bytes / compressed bytes** | Chi phí storage/network thực |
| **Encode latency và allocation** | Phí chuyển domain thành byte |
| **Decode latency và allocation** | Phí khôi phục domain đã kiểm tra |
| **Validation/migration** | Phí bảo vệ schema và version |
| **Projection to SoA** | Phí chuyển layout trước xử lý số |
| **Query latency/throughput** | Workload thực sau decode |
| **Peak RAM / GC** | Chi phí buffer sống, object tạm và reclaim |
| **p50/p95/p99 end-to-end** | Trải nghiệm theo phân bố tải |
| **Error handling/reject rate** | Số payload lỗi, version lỗi, quá giới hạn |
| **Compatibility test pass** | Reader mới/cũ có còn đọc đúng theo contract không? |

### Ma trận thí nghiệm nên có

1. **Kích thước batch:** 1, 100, 10.000 và 100.000 sample.
2. **Độ rộng record:** chỉ bốn field; thêm nhiều metadata cold không dùng.
3. **Nội dung:** số ngắn/dài, nhiều hoặc ít trường lặp, độ phân bố quality.
4. **Tỷ lệ tái sử dụng:** decode rồi tính một lần so với nhiều query trên cùng projection.
5. **Định dạng:** JSON, binary custom minh họa và codec thư viện có schema nếu hệ thống dùng.
6. **Compression:** bật/tắt với cùng thuật toán và mức cấu hình.
7. **Phiên bản:** chỉ v1, mixed versions, tỷ lệ migration.
8. **Lỗi dữ liệu:** payload ngắn, count giả, enum sai, JSON sâu, byte lỗi.
9. **Tải:** worker concurrency, kích thước hàng đợi và thời gian chờ.
10. **Môi trường:** runtime, phiên bản, CPU, GC, network, warmup và số lần đo.

Đừng đo JSON parse thành object rồi so với binary đọc trực tiếp `float64` để tính một tổng mà tuyên bố “binary decoder nhanh hơn” nếu hai phía không cung cấp cùng đầu ra. Có thể so cả hai pipeline với **cùng output domain**, và chạy một thí nghiệm thứ hai có tên rõ ràng về **binary direct aggregation** như một tối ưu thuật toán.

## 18. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| **“JSON không cần schema”** | Dữ liệu sai kiểu vẫn parse được | Runtime validation và version hợp đồng |
| **“Nhị phân là tự động có schema”** | Byte không có ý nghĩa nếu thiếu layout/descriptor | Phát hành và version schema rõ ràng |
| **Không ghi đơn vị đo** | °C bị hiểu thành °F | Đặt tên/metadata đơn vị và migration |
| **Nhầm số JSON với int64 chính xác** | Mất precision ngoài safe integer | Decimal string, BigInt/binary phù hợp |
| **Tự đổi missing thành 0** | Sai ngữ nghĩa dữ liệu thiếu | Presence/nullable/default explicit |
| **Không giới hạn count hoặc payload** | Cấp phát quá lớn, DoS | Quota trước parse/allocate |
| **Dùng endian mặc định không nhất quán** | Giá trị số sai khi qua nền tảng | Chỉ rõ LE/BE ở codec |
| **Không kiểm tra phiên bản** | Parse sai offset/schema cũ | Versioned header, decoder riêng |
| **Tái sử dụng field tag cho nghĩa khác** | Dữ liệu lịch sử bị diễn giải sai | Quy tắc evolution, reserved tags |
| **Bỏ qua byte thừa/truncated** | Dễ chấp nhận message lỗi | Kiểm tra framing, length chính xác |
| **Bỏ validation sau decode** | Type hợp lệ nhưng ID/quality vô nghĩa | Chuẩn hóa về cùng domain parser |
| **Decode trong khi producer ghi lại buffer** | Dữ liệu xen hai phiên bản | Ownership/copy/transfer rõ ràng |
| **Không kiểm thử dữ liệu cũ** | Upgrade làm hỏng archive và client | Golden fixtures + compatibility matrix |
| **Chỉ đo kích cỡ wire** | Bỏ qua CPU, GC, projection | Đo end-to-end và workload |
| **Tự thiết kế binary mà thiếu nguồn lực** | Decoder khó kiểm toán, lỗi version khó sửa | Ưu tiên codec được chuẩn hóa khi phù hợp |

## 19. Bài tập vận dụng

**Bài 1 – Bốn lớp khái niệm.** Với `{"sensorId":101,"valueC":25.5}`, hãy phân biệt domain data, schema, semantic invariant và encoding. Định dạng JSON cho bạn biết điều gì, và điều gì bắt buộc cần hợp đồng ứng dụng?

**Bài 2 – Hai chiều của “tự mô tả”.** Một tệp nhị phân có header nhúng Avro schema, còn một API JSON đi kèm JSON Schema phát hành riêng. Hãy giải thích vì sao không thể gọi trường hợp thứ nhất là “không có schema”, hoặc trường hợp thứ hai là “không dùng schema”.

**Bài 3 – Tính dung lượng wire.** Với schema `SMP1`, header 9 byte và mỗi record 17 byte, tính payload cho 0, 2 và 100.000 mẫu. *Đáp án đối chiếu:* lần lượt **9**, **43** và **1.700.009 byte**. Các con số chưa tính compression/network framing.

**Bài 4 – Round-trip đúng.** Chạy `encodeJson/decodeJson` và `encodeBinary/decodeBinary` trên hai mẫu ở mục 7. Xác nhận cả hai cho cùng `sensorId`, `sequence`, `valueC`, `quality`. Vì sao hai chuỗi byte không cần giống nhau?

**Bài 5 – Trường lỗi.** Tạo payload có `sensorId = -1`, `sequence = 1.5`, `quality = "unknown"`, `valueC = Infinity` hoặc lặp cặp `(sensorId,sequence)`. Chỉ ra bước nào từ chối từng trường hợp và vì sao parse cú pháp không đủ.

**Bài 6 – Endianness.** Đổi một lệnh `getUint32` trong decoder từ little-endian sang big-endian. Nếu sensorId bằng 101, giá trị đọc có còn bằng 101 không? Hãy giải thích ở cấp byte và vì sao schema phải chỉ rõ endian.

**Bài 7 – Tiến hóa v1/v2.** Thêm `deviceModel` không bắt buộc và sau đó đổi đơn vị từ °C sang °F. Đánh giá hai thay đổi về backward/forward compatibility. Thiết kế cách reader mới chuyển dữ liệu v1 thành domain chuẩn mà không đoán đơn vị.

**Bài 8 – Header không đáng tin.** Tạo byte message có count bằng 100.000 nhưng payload chỉ có 9 byte; rồi thử một message có trailing bytes và quality=99. Hãy nêu những kiểm tra nào ngăn decoder đọc quá biên hoặc chấp nhận dữ liệu sai.

**Bài 9 – Streaming/framing.** Một TCP read trả 5 byte đầu của header rồi 20 byte tiếp theo, còn message gồm 43 byte. Thiết kế trạng thái parser đợi đủ header, kiểm tra count, tích lũy tới đúng frame length rồi mới gọi decoder. Khi nào phải hủy kết nối vì quá giới hạn?

**Bài 10 – AoS/SoA.** Với 100.000 mẫu, so sánh việc decode thành object `Sample[]` rồi cộng `valueC` hợp lệ với việc chuyển sang `Float64Array`/`Uint8Array` trước. Đo cả phí projection và 1/100 lượt query. Vì sao format binary không tự làm biến mất chi phí chuyển layout?

**Bài 11 – Registry và vận hành.** Đề xuất cách phát hành schema ID/phiên bản và kiểm thử tương thích khi có ba dịch vụ reader, trong đó một dịch vụ cập nhật chậm. Hệ thống phải xử lý thế nào nếu nhận schema ID không biết?

**Bài 12 – Bảo mật dữ liệu.** Một message JSON có trường lạ chứa thông tin riêng tư, còn một message binary có header khai báo độ dài cực lớn. Nêu chính sách nhận dữ liệu, hạn mức byte, kiểm tra quyền, log an toàn và cách tránh giữ alias tới buffer sau khi hoàn trả pool.

## Ghi nhớ

**Định dạng tự mô tả và lược đồ tường minh là hai khía cạnh có thể kết hợp.** Một payload JSON mô tả được tên trường và kiểu cú pháp nhưng không tự bảo đảm ràng buộc nghiệp vụ; một payload binary nhỏ cần schema để diễn giải, nhưng schema ấy có thể đi kèm container, nằm trong registry hoặc được thỏa thuận từ trước.

Cách thiết kế bền vững là: **xác định domain contract → chọn schema/version → chọn encoding/framing → kiểm tra dữ liệu ở ranh giới → chuyển sang biểu diễn phù hợp workload**. Giữ codec tách khỏi logic nghiệp vụ; bảo vệ byte length, endian, ID, số học, phiên bản và quyền sở hữu buffer. Chỉ sau khi kết quả đúng và reader cũ/mới được kiểm chứng mới tối ưu JSON, nhị phân, AoS/SoA, batch hay SIMD theo số đo của **toàn pipeline**, thay vì chọn định dạng chỉ vì danh tiếng tốc độ.
