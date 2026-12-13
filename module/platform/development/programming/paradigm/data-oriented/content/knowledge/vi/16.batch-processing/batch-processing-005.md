# Xử lý từng khối để tránh nạp toàn bộ tập dữ liệu

Trong **DATA_ORIENTED_PROGRAMMING**, cách dữ liệu đi qua chương trình quan trọng không kém cấu trúc của từng bản ghi. Nếu cần xử lý một tệp chứa hàng chục triệu giao dịch, cách đơn giản như `readFile → JSON.parse → map → filter → reduce` có thể buộc ứng dụng giữ **toàn bộ tập dữ liệu và nhiều bản sao trung gian** trong bộ nhớ. Với tập đầu vào lớn hơn RAM hoặc giới hạn heap, phương án đó không chỉ chậm mà có thể thất bại trước khi tính toán hoàn tất.

**Xử lý từng khối** (*chunked processing*) kết hợp đọc/ghi theo dòng dữ liệu (*streaming*) và xử lý theo lô nhỏ (*batch processing*) giúp giới hạn lượng dữ liệu còn sống tại một thời điểm. Thay vì đòi hỏi `N` bản ghi cùng xuất hiện trong RAM, ta chỉ giữ một **khối byte đang đọc**, **phần bản ghi chưa hoàn chỉnh**, **một lô bản ghi đã xác thực** và **trạng thái tổng hợp thật sự cần thiết**. Đổi lại, thiết kế phải cẩn thận với ranh giới bản ghi, thứ tự, lỗi giữa chừng, áp lực ngược và tính nhất quán.

Bài thuộc chương **Xử lý theo lô** của module **DATA_ORIENTED_PROGRAMMING**. Mục tiêu là thiết kế luồng biến đổi có hợp đồng rõ ràng, hạn chế trạng thái biến đổi và quyền sở hữu dữ liệu không kiểm soát; sau đó cân nhắc bố trí bộ nhớ, tính cục bộ, ECS và SIMD khi các phép tính trong từng lô đủ lớn để cần tối ưu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **khối byte nhận từ I/O**, **bản ghi logic** và **lô bản ghi dùng để tính toán**.
- Chuyển một pipeline cần bộ nhớ `O(N)` thành pipeline có dung lượng phụ thuộc **kích thước khối/lô** và trạng thái tổng hợp.
- Giải thích vì sao ranh giới byte của stream có thể cắt ngang một dòng NDJSON hoặc một ký tự UTF-8, và cách ghép đúng trước khi giải mã.
- Viết chương trình TypeScript/Node.js xử lý NDJSON theo khối, giới hạn chiều dài mỗi bản ghi, kiểm tra miền giá trị, tổng hợp từng lô và **chờ đầu ra** trước khi tiếp tục.
- Phân tích **backpressure**, số lượng lô chạy song song, xử lý lỗi, thử lại, tính idempotent và công bố đầu ra một cách có kiểm soát.
- Xác định khi nào có thể xử lý một lượt, khi nào cần index, phân vùng, external sort hoặc tổng hợp nhiều lượt.
- Đo độ trễ, throughput, bộ nhớ đỉnh và GC; liên hệ tối ưu theo lô với SoA, cache, ECS và SIMD mà không đánh đổi tính đúng.

## 2. Vấn đề của việc nạp toàn bộ dữ liệu

Giả sử ứng dụng nhận một tệp `sales.ndjson` có 30 triệu dòng; mỗi dòng là giao dịch bán hàng. Một cách triển khai nguy hiểm:

```ts
import { readFile } from "node:fs/promises";

async function loadAll(path: string) {
  const text = await readFile(path, "utf8");
  const sales = text.trimEnd().split("\n").map((line) => JSON.parse(line));
  return sales.filter((sale) => sale.quantity > 0);
}
```

Mã này không nhất thiết sai với tệp nhỏ, nhưng dữ liệu lớn có thể đồng thời tồn tại dưới nhiều dạng: **chuỗi gốc**, **mảng các chuỗi dòng**, **object sau `JSON.parse`**, **mảng kết quả lọc**, cùng overhead của runtime. Số bản ghi càng lớn thì áp lực heap, GC và nguy cơ tràn bộ nhớ càng lớn.

Giả sử một triệu bản ghi có payload trung bình 200 byte, chỉ riêng nội dung gốc đã khoảng 200 MB theo phép tính thập phân. **Không nên** suy ra toàn bộ heap chỉ có 200 MB: chuỗi, object, mảng tham chiếu, bảng băm và bản sao có chi phí riêng. Nếu tăng lên 30 triệu bản ghi, cách nạp toàn bộ có thể không còn khả thi ngay cả khi phép tính chỉ là cộng hai số.

Đặt:

- `N`: số bản ghi đầu vào.
- `C`: kích thước khối byte đang được đọc.
- `B`: số bản ghi được giữ trong một lô.
- `L`: giới hạn số byte cho một bản ghi logic.
- `S`: kích thước trạng thái cần giữ xuyên suốt các lô (ví dụ bảng tổng theo khách hàng).

Khi nạp toàn bộ, phần bộ nhớ dành cho dữ liệu thường tăng theo **`O(N)`**. Với xử lý có giới hạn khối, bộ nhớ ứng dụng có thể giảm về **`O(C + L + B × kích thước bản ghi đã giải mã + S)`**, cộng buffer/metadata của runtime. Điều kiện quan trọng là **không tự tạo một danh sách kết quả toàn cục dài `N`** hoặc một `Map` tổng hợp có số khóa tăng không giới hạn.

## 3. Ba ranh giới khác nhau: byte, bản ghi và lô

Một lỗi thiết kế phổ biến là gọi cả ba khái niệm dưới đây là “chunk”, dẫn tới giả định sai:

| Khái niệm | Ví dụ | Hợp đồng |
| --- | --- | --- |
| **Khối I/O** | 64 KiB byte do `createReadStream` phát ra | Có kích thước gần mức bộ đọc yêu cầu; **không bảo đảm** kết thúc ở ranh giới bản ghi |
| **Bản ghi logic** | Một object JSON trên một dòng NDJSON | Chỉ được giải mã khi đã thu đủ byte của bản ghi |
| **Lô xử lý** | Tối đa 1.000 bản ghi `Sale` đã kiểm tra | Có thể tính, ghi kết quả rồi giải phóng mà không cần giữ bản ghi của lô trước |

```text
Tệp NDJSON:
  {"sku":"A-01","quantity":2,...}\n{"sku":"B-02",...}\n...
                  ^ dòng 1 kết thúc

Khối I/O 1: [nửa đầu dòng 1................]
Khối I/O 2: [nửa sau dòng 1][dòng 2][đầu dòng 3]
Khối I/O 3: [phần còn lại dòng 3]...

Parser: ghép byte cho đủ từng dòng -> validate -> Sale
Batcher: gom tối đa B Sale          -> tính -> đẩy kết quả
```

Với UTF-8, một ký tự tiếng Việt có thể được mã hóa bằng nhiều byte và bị chia đôi giữa hai lần đọc. Nếu tự gọi `chunk.toString("utf8")` trên từng khối rồi cắt chuỗi mà không xử lý phần ký tự dở dang, dữ liệu có thể bị thay bằng ký tự lỗi. Với NDJSON chuẩn, ta có thể **tìm byte xuống dòng `0x0A` trước**, ghép đủ dòng rồi mới giải mã UTF-8. Byte `0x0A` không nằm trong chuỗi byte hợp lệ của một ký tự UTF-8 nhiều byte, nên không cắt giữa ký tự.

Những định dạng khác cần parser khác: **CSV có trường trích dẫn chứa xuống dòng** không thể tách bản ghi chỉ bằng `\n`; JSON là một mảng lớn không phải NDJSON; dữ liệu nén phải được giải nén qua stream trước khi phân định bản ghi. Không nên lấy parser NDJSON và coi nó dùng được cho mọi tệp văn bản.

## 4. Luồng xử lý có áp lực ngược

```mermaid
flowchart LR
    A["Tệp / nguồn dữ liệu"] --> B["Đọc byte có giới hạn"]
    B --> C["Ghép dòng và giải mã UTF-8"]
    C --> D["Kiểm tra hợp đồng Sale"]
    D --> E["Batch tối đa B bản ghi"]
    E --> F["Tính tổng trong batch"]
    F --> G["Ghi kết quả và chờ I/O"]
    G -. "Bận / chậm" .-> E
```

Điểm quyết định là **không đọc tiếp vô hạn khi đầu ra đang chậm**. Trong code bất đồng bộ, một mô hình đơn giản:

```text
for await (record of source):
    batch.add(record)
    if batch đủ:
        result = summarize(batch)
        await sink.write(result)   // Chờ thành công hoặc lỗi
        batch.clear()
```

Khi `await` ghi dữ liệu chưa hoàn tất, vòng lặp chưa lấy bản ghi kế tiếp. Sự chậm lại lan ngược lên reader; đây là một hình thức **backpressure** ở mức ứng dụng. Node.js stream còn có các cơ chế buffer và tín hiệu `drain`, nhưng điều cốt lõi là **không tạo ra tác vụ ghi vô hạn mà không chờ**.

**Chú ý:** `Promise.all(records.map(write))` với hàng triệu bản ghi không phải backpressure; nó tạo rất nhiều promise và tác vụ đang chờ. Nếu cần song song, phải đặt giới hạn **số lô đồng thời**, đồng thời quy định thứ tự kết quả và hành vi khi một lô lỗi.

## 5. Hợp đồng ví dụ: tổng hợp doanh thu theo từng lô

Ta xây chương trình đọc NDJSON UTF-8 bằng **Node.js 20+ và TypeScript**, mỗi dòng có dạng:

```json
{"sku":"A-01","quantity":2,"unitPriceMinor":12500}
```

Hợp đồng:

| Thành phần | Quy định |
| --- | --- |
| Định dạng | Một JSON object trên mỗi dòng, cho phép LF hoặc CRLF; dòng cuối có thể không có LF |
| Mã `sku` | Từ 1–32 ký tự ASCII `A–Z`, `0–9`, `-`; không tự sửa chữ hoa/thường |
| `quantity` | Số nguyên an toàn trong `1..1_000_000` |
| `unitPriceMinor` | Số nguyên an toàn trong `0..1_000_000_000`; đơn vị tiền nhỏ nhất đã được quy ước |
| Bản ghi quá dài | Từ chối nếu một dòng trước dấu LF dài quá **16 KiB**, gồm cả CR cuối nếu có |
| Lô xử lý | Tối đa **1.000 bản ghi hợp lệ**, theo thứ tự xuất hiện |
| Kết quả | Mỗi lô cho một dòng `{batchNumber,rowCount,revenueMinor}`; doanh thu là **chuỗi số nguyên thập phân** |
| Dòng rỗng / JSON lỗi | Trả lỗi có số dòng; không tự bỏ qua |
| Giữ dữ liệu nguồn | Chỉ đọc input; không sửa các bản ghi đã được cấp từ nơi khác |
| Kết quả khi tệp trống | Không có lô nào, tạo tệp đầu ra rỗng |

Ta cố ý **không nhóm theo SKU toàn bộ tệp**. Nếu mỗi lô chỉ tính một tổng và được ghi ngay, lượng trạng thái tồn tại giữa các lô có thể giữ ở mức hằng số. Muốn tổng doanh thu *toàn tệp*, có thể đọc lại các summary và cộng bằng `bigint` trong một lượt nữa. Muốn tổng theo *từng SKU*, phải xét số lượng SKU phân biệt và chọn thuật toán phù hợp, vì một `Map<sku,total>` có thể tiếp tục lớn mãi.

Phép tính dùng:

```text
revenueMinor(batch) =
    Σ BigInt(quantity) × BigInt(unitPriceMinor)
```

Lý do dùng `bigint`: tích và tổng qua nhiều dòng có thể vượt `Number.MAX_SAFE_INTEGER`. Ta kiểm tra các trường input trước khi chuyển chúng sang `bigint`, sau đó xuất dạng chuỗi vì JSON không tuần tự hóa `bigint` trực tiếp.

## 6. TypeScript: đọc NDJSON qua các khối byte hữu hạn

Ví dụ sẽ được ghép thành một chương trình: phần đầu tách dòng; phần sau giải mã và tính; phần cuối điều phối việc ghi. Hàm tách dòng nhận `AsyncIterable<Uint8Array>`, nên có thể dùng với file stream **hoặc** bộ dữ liệu giả lập trong kiểm thử.

### 6.1. Tách dòng trước rồi mới giải mã

```ts
import { createReadStream } from "node:fs";
import { open } from "node:fs/promises";
import { resolve } from "node:path";
import { TextDecoder } from "node:util";

const READ_CHUNK_BYTES = 64 * 1024;
const MAX_LINE_BYTES = 16 * 1024;
const BATCH_ROWS = 1_000;

type Line = Readonly<{ lineNumber: number; text: string }>;

async function* linesFromChunks(
  chunks: AsyncIterable<Uint8Array>
): AsyncGenerator<Line> {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let pending = Buffer.alloc(0);
  let lineNumber = 0;

  function toText(lineBytes: Buffer): string {
    const noCR = lineBytes.length > 0 &&
                 lineBytes[lineBytes.length - 1] === 13
      ? lineBytes.subarray(0, lineBytes.length - 1)
      : lineBytes;
    return decoder.decode(noCR);
  }

  for await (const part of chunks) {
    const chunk = Buffer.isBuffer(part) ? part : Buffer.from(part);
    let start = 0;

    while (start < chunk.length) {
      const newline = chunk.indexOf(10, start); // LF = 0x0A
      const end = newline === -1 ? chunk.length : newline;
      const piece = chunk.subarray(start, end);

      if (pending.length + piece.length > MAX_LINE_BYTES) {
        throw new RangeError(
          "Dòng " + (lineNumber + 1) + " vượt giới hạn byte"
        );
      }

      if (newline === -1) {
        // Buffer.from tạo bản sao nhỏ, không giữ cả chunk lớn.
        pending = pending.length === 0
          ? Buffer.from(piece)
          : Buffer.concat([pending, piece]);
        break;
      }

      // Đã gặp LF: dòng có thể nằm trong nhiều chunk.
      const complete = pending.length === 0
        ? piece
        : Buffer.concat([pending, piece]);
      pending = Buffer.alloc(0);
      lineNumber++;
      yield { lineNumber, text: toText(complete) };
      start = newline + 1;
    }
  }

  // Dòng cuối không có LF vẫn là một bản ghi hợp lệ.
  if (pending.length > 0) {
    lineNumber++;
    yield { lineNumber, text: toText(pending) };
  }
}
```

Tính đúng của bước này đến từ một số quyết định:

- Chỉ tách khi có byte LF. Nếu LF nằm giữa hai khối, phần `pending` giữ những byte chưa tạo thành một dòng hoàn chỉnh.
- Dùng `TextDecoder` với `fatal: true` **sau khi ghép đủ dòng**, nên byte UTF-8 bị hỏng được báo lỗi thay vì âm thầm thay ký tự.
- Bỏ đúng một byte CR ở cuối dòng để hỗ trợ CRLF. Một ký tự CR ở giữa bản ghi vẫn thuộc dữ liệu và sẽ do bước parse xử lý.
- Kiểm tra **số byte trước khi nối buffer**, bảo đảm không tạo ra một dòng có kích thước tùy ý do nguồn dữ liệu không tin cậy.
- Dòng cuối không có LF được xử lý, nhưng nếu tệp kết thúc bằng LF thì không sinh thêm một dòng rỗng giả. **Dòng rỗng thật** giữa hai LF vẫn đi tới parser và bị từ chối.

Ví dụ chỉ cho phép một bản ghi logic tối đa 16 KiB. Nếu nghiệp vụ thật cần object lớn hơn, hãy tăng giới hạn **có chủ đích** sau khi tính sức chứa của bộ nhớ và kiểm thử đầu vào cực lớn; không tháo giới hạn mà vẫn khẳng định hệ thống có bộ nhớ đỉnh hữu hạn.

## 7. Kiểm tra dữ liệu trước khi đưa vào lô

Một bản ghi đã có dòng đầy đủ **chưa chắc** có kiểu và giá trị hợp lệ. Không nên ép kiểu từ `JSON.parse` rồi tin rằng JavaScript đã kiểm tra hộ.

```ts
type Sale = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

const SKU_PATTERN = /^[A-Z0-9-]{1,32}$/;

function parseSale(text: string, lineNumber: number): Sale {
  let decoded: unknown;
  try {
    decoded = JSON.parse(text) as unknown;
  } catch {
    throw new Error("JSON không hợp lệ ở dòng " + lineNumber);
  }

  if (decoded === null ||
      typeof decoded !== "object" ||
      Array.isArray(decoded)) {
    throw new Error("Dòng " + lineNumber + " phải là JSON object");
  }

  const raw = decoded as Record<string, unknown>;
  const { sku, quantity, unitPriceMinor } = raw;

  if (typeof sku !== "string" || !SKU_PATTERN.test(sku)) {
    throw new Error("SKU không hợp lệ ở dòng " + lineNumber);
  }
  if (typeof quantity !== "number" ||
      !Number.isSafeInteger(quantity) ||
      quantity < 1 || quantity > 1_000_000) {
    throw new Error("quantity không hợp lệ ở dòng " + lineNumber);
  }
  if (typeof unitPriceMinor !== "number" ||
      !Number.isSafeInteger(unitPriceMinor) ||
      unitPriceMinor < 0 || unitPriceMinor > 1_000_000_000) {
    throw new Error("unitPriceMinor không hợp lệ ở dòng " + lineNumber);
  }

  // Bản ghi mới chỉ giữ những trường cần cho phép tính.
  return Object.freeze({ sku, quantity, unitPriceMinor });
}
```

`JSON.parse` có thể tạo những trường khác ngoài ba trường cần dùng; ví dụ chọn **bỏ qua** chúng thay vì đưa vào bản ghi xử lý. Nếu hệ thống yêu cầu schema chặt, có thể từ chối trường lạ tại biên. Bản ghi `Sale` không giữ tham chiếu tới object `decoded`, chỉ chứa chuỗi và số nguyên thủy; do đó không mang theo các cấu trúc lồng có thể bị sửa ngoài ý muốn.

Ở quy mô lớn, việc báo **số dòng** giúp truy ra lỗi dữ liệu, nhưng không nên ghi toàn bộ nội dung dòng vào log: dữ liệu đầu vào có thể chứa thông tin cá nhân, khóa bí mật hoặc kích thước bất thường. Lỗi nên mô tả mã lỗi, vị trí và nguyên nhân đủ để điều tra.

## 8. Tính tổng một lô và ghi kết quả có giới hạn

```ts
type BatchSummary = Readonly<{
  batchNumber: number;
  rowCount: number;
  revenueMinor: string;
}>;

function summarize(
  rows: readonly Sale[],
  batchNumber: number
): BatchSummary {
  let revenue = 0n;
  for (const sale of rows) {
    revenue += BigInt(sale.quantity) *
               BigInt(sale.unitPriceMinor);
  }
  return Object.freeze({
    batchNumber,
    rowCount: rows.length,
    revenueMinor: revenue.toString(),
  });
}

async function processFile(
  inputPath: string,
  outputPath: string
): Promise<number> {
  if (resolve(inputPath) === resolve(outputPath)) {
    throw new Error("Đầu vào và đầu ra phải là hai tệp khác nhau");
  }

  // "wx": chỉ tạo tệp MỚI, không ghi đè một tệp kết quả đã có.
  // Đây là ví dụ ghi từng lô, chưa phải quy trình commit giao dịch.
  const output = await open(outputPath, "wx");
  const input = createReadStream(inputPath, {
    highWaterMark: READ_CHUNK_BYTES,
  });

  let batch: Sale[] = [];
  let batchNumber = 0;

  async function flush(): Promise<void> {
    if (batch.length === 0) return;
    batchNumber++;
    const summary = summarize(batch, batchNumber);
    const line = JSON.stringify(summary) + "\n";
    await output.writeFile(line, "utf8"); // Chờ I/O, không queue vô hạn
    batch = [];                           // Bỏ tham chiếu lô trước
  }

  try {
    for await (const item of linesFromChunks(input)) {
      batch.push(parseSale(item.text, item.lineNumber));
      if (batch.length === BATCH_ROWS) {
        await flush();
      }
    }
    await flush(); // Lô cuối có thể ít hơn 1.000 bản ghi.
    return batchNumber;
  } finally {
    input.destroy();
    await output.close();
  }
}

// Ví dụ tích hợp vào CLI:
// await processFile("sales.ndjson", "summaries.new.ndjson");
```

Các lô được ghi **theo đúng thứ tự đầu vào**, vì chương trình xử lý tuần tự và `await` mỗi lần ghi. File đầu ra dùng một dòng NDJSON cho mỗi lô. Với 2.500 dòng hợp lệ, chương trình tạo **3 summary** có `rowCount` tương ứng **1.000, 1.000, 500**; với tệp rỗng, không có summary.

**Về bộ nhớ:** chương trình giữ một khối đọc khoảng 64 KiB, một dòng dở dang tối đa 16 KiB, tối đa 1.000 object `Sale`, một dòng output ngắn và overhead của runtime/stream. Đây là giới hạn theo cấu trúc ứng dụng, **không phải cam kết chính xác về RSS hoặc GC**. Node có thể dự trữ heap và các buffer hệ thống ngoài những biến nhìn thấy trong code.

**Về ghi dữ liệu:** `FileHandle.writeFile` được `await` nối tiếp cho từng dòng summary nên không có danh sách promise ghi tăng vô hạn. Với output rất lớn và yêu cầu throughput tối đa, có thể dùng `Writable` stream và chờ `drain` khi `write()` trả `false`. Tính đúng của backpressure vẫn dựa trên nguyên tắc: **không để producer vượt quá khả năng consumer**.

**Về trạng thái sau lỗi:** nếu input sai ở dòng thứ 2.001, hai summary trước đó **có thể đã được ghi**. Ví dụ không cam kết giao dịch toàn tệp hoặc rollback. Không dùng file đầu ra chưa hoàn tất như kết quả đã công bố. Ở hệ thống thực, nên ghi tệp tạm, xác nhận toàn bộ input và output, sau đó công bố qua bước rename/commit có ràng buộc phù hợp; nếu cần bền vững sau mất điện còn phải xét cơ chế đồng bộ xuống đĩa của nền tảng.

## 9. Thử trường hợp ranh giới khối bị cắt

Vì `linesFromChunks` nhận `AsyncIterable`, ta kiểm tra trực tiếp việc một dòng và CRLF bị cắt ở giữa:

```ts
async function* brokenChunks(): AsyncGenerator<Uint8Array> {
  yield Buffer.from('{"sku":"A-');
  yield Buffer.from('01","quantity":2,"unitPriceMinor":12500}\r');
  yield Buffer.from('\n{"sku":"B-02","quantity":1,');
  yield Buffer.from('"unitPriceMinor":3000}');
  // Dòng thứ hai cố ý không có LF ở cuối.
}

async function testLineBoundaries(): Promise<void> {
  const found: Sale[] = [];
  for await (const line of linesFromChunks(brokenChunks())) {
    found.push(parseSale(line.text, line.lineNumber));
  }
  if (found.length !== 2 ||
      found[0].sku !== "A-01" ||
      found[1].sku !== "B-02") {
    throw new Error("Ghép chunk/CRLF/EOF sai");
  }
  const result = summarize(found, 1);
  // 2 × 12500 + 1 × 3000 = 28000
  if (result.rowCount !== 2 || result.revenueMinor !== "28000") {
    throw new Error("Tính tổng batch sai");
  }
}
```

Để kiểm tra UTF-8, có thể tạo một dòng JSON với nội dung tiếng Việt ở trường mô tả bổ sung, cắt các byte UTF-8 thành từng đoạn bất kỳ rồi truyền qua generator. Parser ở đây cho phép trường phụ, nhưng vẫn kiểm tra SKU, số lượng và giá. **Không** kiểm thử Unicode bằng cách cắt một chuỗi JavaScript theo chỉ số ký tự rồi giả làm byte stream; hãy cắt chính `Uint8Array` sau khi mã hóa.

Nếu cần kiểm tra giới hạn 16 KiB, tạo một dòng NDJSON dài hơn ngưỡng và xác nhận `linesFromChunks` báo lỗi **trước khi** nối một buffer lớn không kiểm soát. Từng dòng hợp lệ phải được đọc đúng một lần dù bị chia thành nhiều chunk.

## 10. Bộ nhớ được giới hạn khi nào, và khi nào không?

Việc thay `readFile` bằng `createReadStream` **chưa đủ** để bảo đảm không tràn heap. Bộ nhớ vẫn có thể tăng theo `N` nếu phần xử lý sau stream tiếp tục lưu mọi kết quả:

```ts
// Dù source là stream, kết quả vẫn lớn theo tổng số bản ghi.
const allSales: Sale[] = [];
for await (const line of linesFromChunks(source)) {
  allSales.push(parseSale(line.text, line.lineNumber));
}
```

Một số tình huống khác:

- **Bản ghi đơn lẻ khổng lồ:** parser tích lũy một dòng không có LF hoặc một JSON rất lớn; cần giới hạn độ dài từng bản ghi **trước khi cấp phát**.
- **Quá nhiều key phân biệt:** một `Map<sku,total>` với hàng triệu SKU khác nhau tăng theo số SKU, không theo kích thước batch.
- **Producer không chờ consumer:** output bị chậm nhưng có thêm hàng nghìn batch/promise được tạo.
- **Nhiều batch chạy song song không giới hạn:** mỗi batch có thể hợp lệ riêng lẻ nhưng tổng bộ nhớ bằng số batch đang chờ nhân với kích thước mỗi batch.
- **Định dạng giải nén không giới hạn:** tệp nén nhỏ có thể sinh lượng byte cực lớn sau giải nén; giới hạn phải áp dụng lên **dữ liệu đã giải nén** và, nếu cần, tổng dữ liệu được chấp nhận.
- **Truy vấn database lấy toàn bộ kết quả trước:** API DB có thể âm thầm materialize mọi dòng dù mã ứng dụng dùng vòng `for`; hãy chọn cursor/stream thực sự và kiểm tra driver.

Hợp đồng giới hạn bộ nhớ cần ghi rõ: `maxReadChunk`, `maxRecordBytes`, `maxBatchRows`, `maxInFlightBatches`, `maxAggregateKeys` hoặc chính sách đổ dữ liệu ra đĩa khi vượt ngưỡng. **Không có một tham số batch size duy nhất** bảo vệ được mọi cấu trúc dữ liệu trong pipeline.

## 11. Chọn kích thước lô và áp lực ngược

Lô quá nhỏ có thể tăng số lần gọi I/O, kiểm tra, cấp phát và chi phí điều phối. Lô quá lớn lại tăng bộ nhớ đỉnh, thời gian chờ đến khi có kết quả đầu tiên và nguy cơ phải làm lại nhiều bản ghi khi lỗi.

| Cỡ lô | Lợi ích tiềm năng | Chi phí / rủi ro |
| --- | --- | --- |
| Rất nhỏ | Phản hồi sớm, bộ nhớ ít, phát hiện lỗi gần đầu vào | Nhiều lượt ghi và overhead điều phối |
| Vừa | Cân bằng CPU, số lần ghi và mức bộ nhớ | Phải đo trên kích thước bản ghi đại diện |
| Rất lớn | Có thể giảm overhead per-batch, thuận lợi cho một số phép vector hóa | Heap lớn hơn, độ trễ cao hơn, rollback/ retry tốn hơn |

Một mô hình ước lượng:

```text
memoryPeak ≈ readerBuffers + maxRecordBytes
           + maxInFlightBatches × batchBytes
           + aggregateState + writerBuffers + runtimeOverhead
```

Đây là mô hình **ước tính**, không phải phương trình đo chính xác. `batchBytes` phải dựa vào kích thước **object đã giải mã**, không chỉ số byte NDJSON. Ví dụ 1.000 bản ghi trung bình chiếm 300 byte khi được biểu diễn trong heap thì riêng payload lô khoảng 300 KB trước overhead; số đo thực tế có thể khác đáng kể.

### Khi tăng concurrency

Đối với batch độc lập, ta có thể xử lý tối đa `K` batch đồng thời. Nhưng nếu kết quả cần theo thứ tự nguồn, phải gắn **sequence number** rồi công bố theo thứ tự; giữ các kết quả đến sớm trong một buffer hữu hạn. Nếu phải đợi batch chậm nhất, buffer chờ và độ trễ có thể tăng. Giới hạn `K` **và** giới hạn bộ đệm reorder là một phần của hợp đồng.

Ở phép cộng doanh thu, từng batch có thể tính độc lập; nhưng nếu áp dụng chính sách chiết khấu có trạng thái theo khách hàng xuyên lô, cần phối hợp state theo khóa hoặc phân vùng dữ liệu để bảo đảm cùng một khách hàng được xử lý đúng thứ tự.

## 12. Các phép toán có thể và không thể streaming dễ dàng

Không phải bài toán nào cũng trả kết quả cuối sau một lần duyệt với bộ nhớ hằng số:

| Tác vụ | Có thể xử lý từng khối? | Trạng thái cần giữ |
| --- | --- | --- |
| Đếm bản ghi hợp lệ | Có, một lượt | Một bộ đếm |
| Tổng, min/max theo toàn tệp | Có, một lượt | Một vài biến tổng hợp; chọn kiểu số an toàn |
| Lọc và xuất các dòng phù hợp | Có, một lượt | Một dòng/lô + buffer output |
| Tổng theo `sku` | Có nếu số SKU hữu hạn/vừa phải | `Map` theo số khóa; có thể tăng lớn |
| Loại trùng theo ID trên toàn tệp | Có điều kiện | Phải nhớ ID đã thấy hoặc dùng external sort/partition |
| Top-K | Có trong nhiều trường hợp | Heap/bộ nhớ theo `K`, cần quy tắc hòa |
| Sort toàn bộ theo timestamp | Không có sort tổng quát chỉ dùng bộ nhớ hằng số | External merge sort: sắp từng run rồi trộn |
| Median chính xác trên dữ liệu tổng quát | Không nhất thiết trong một lượt với bộ nhớ nhỏ | Thuật toán nhiều lượt, lưu ngoài hoặc cấu trúc chuyên biệt |
| Join hai tập rất lớn | Có nhiều chiến lược | Hash theo phía nhỏ, partition hoặc sort-merge trên lưu trữ ngoài |

**External sort** là ví dụ tiêu biểu cho xử lý từng khối:

1. Đọc tối đa lượng dữ liệu vừa bộ nhớ, sắp thành một *run* có thứ tự.
2. Ghi từng run ra tệp tạm.
3. Dùng *k-way merge* để trộn các run mà không nạp lại tất cả bản ghi.

Kết quả được sắp đầy đủ nhưng trả giá bằng thêm lượt I/O và tệp tạm. Phải xác định comparator, khóa phụ phá hòa và cách cleanup dữ liệu tạm sau lỗi.

Một phép tổng theo hàng triệu SKU cũng có thể **phân vùng theo hash SKU**, ghi các partition rồi xử lý từng partition vừa bộ nhớ. Điều kiện là phân phối khóa, độ lớn partition và chính sách xử lý partition quá lớn được kiểm tra. **Streaming không loại bỏ mọi nhu cầu lưu trữ**, nó cho phép kiểm soát **ở đâu** và **khi nào** dữ liệu cần được giữ lại.

## 13. Biên giao dịch, thử lại và idempotency

Khi tệp rất lớn, việc thất bại sau 90% công việc là tình huống cần dự tính. Hai khái niệm thường bị nhầm:

- **Xử lý đúng một lần về hiệu ứng** (*exactly-once effect*) đòi hỏi điều phối nguồn, phép tính và nơi ghi kết quả sao cho không phát sinh tác động trùng khi retry.
- **Idempotency** nghĩa là xử lý lại cùng một đơn vị công việc không làm thay đổi kết quả cuối ngoài ý muốn. Một phép ghi `set total = computedValue` theo khóa batch có thể idempotent; phép `increment total += computedValue` nếu lặp lại có thể cộng đôi.

Một lô có thể có định danh:

```text
jobId, sourceVersion, partitionId, batchSequence, schemaVersion
```

Nhưng **batchSequence dựa trên thứ tự dòng** chỉ ổn định khi nguồn và thứ tự được cố định. Nếu tệp thay đổi hoặc cursor truy vấn thay đổi thứ tự giữa hai lần chạy, không thể dùng lại ID batch như thể nó mang cùng dữ liệu. Cần nguồn có phiên bản hoặc một cách xác định idempotency key phù hợp.

### Ba chiến lược công bố

1. **Toàn tệp:** ghi `output.tmp`, chỉ khi xử lý và kiểm tra hoàn tất mới công bố tệp cuối; dọn tệp tạm khi lỗi. Tính nguyên tử và bền vững thực tế còn tùy hệ thống tệp/cơ chế rename/fsync.
2. **Từng lô:** ghi kết quả theo khóa batch, đánh dấu committed sau khi đích đã xác nhận; khi retry kiểm tra khóa hoặc upsert theo hợp đồng.
3. **Checkpoint theo offset/sequence:** lưu vị trí nguồn đã xử lý cùng trạng thái tổng hợp và tình trạng output. Vị trí byte chỉ có ý nghĩa nếu nguồn không thay đổi và parser có thể khôi phục đúng ranh giới bản ghi.

Để tránh thất thoát dữ liệu, **không xác nhận hoàn thành một lô trước khi kết quả của nó được commit** vào đích theo cơ chế được chọn. Với message broker, ack, transaction và retry còn phải tuân theo ngữ nghĩa cụ thể của broker. Không thể có exactly-once effect chỉ bằng một vòng `for await`.

### Chính sách với bản ghi hỏng

| Chính sách | Khi nào cân nhắc | Rủi ro |
| --- | --- | --- |
| **Fail-fast** | Yêu cầu toàn vẹn, không được tính thiếu dòng | Có thể phải xử lý lại nhiều dữ liệu sau khi sửa nguồn |
| **Quarantine / dead-letter** | Cho phép cô lập lỗi để tiếp tục và xử lý sau | Cần theo dõi số dòng lỗi, bảo vệ dữ liệu nhạy cảm |
| **Skip có kiểm soát** | Phân tích gần đúng và đã được nghiệp vụ chấp nhận | Kết quả không đầy đủ; phải công bố tỷ lệ bị bỏ |

Ví dụ TypeScript ở trên dùng **fail-fast**. Nếu thay bằng skip, phải đổi hợp đồng đầu ra, ghi thống kê lỗi và có ngưỡng từ chối khi tỷ lệ sai quá cao. Không âm thầm bỏ dòng không hợp lệ rồi gọi kết quả là tổng doanh thu chính xác của toàn tệp.

## 14. Đọc từ database hoặc API theo từng khối

Với tệp, chunk tương ứng byte từ stream. Với database hoặc HTTP, ranh giới khác đi:

**Database cursor:** nhiều driver có API đọc từng nhóm hàng mà không chuyển toàn bộ result set vào RAM cùng lúc. Cần kiểm tra driver có thực sự streaming không, cursor/transaction sống bao lâu, timeout, isolation và thời điểm release tài nguyên. Nếu nhiều bản ghi được thêm/sửa trong khi quét, cần chọn snapshot hoặc quy tắc tiếp tục phù hợp.

**Phân trang OFFSET/LIMIT:** có thể dễ triển khai nhưng offset lớn có thể đắt, và dữ liệu thay đổi giữa các trang có thể dẫn tới dòng bị bỏ hoặc bị đọc lại.

**Keyset pagination:** với khóa thứ tự ổn định, có thể lấy trang tiếp theo bằng điều kiện “lớn hơn khóa cuối đã thấy”. Nếu bộ khóa sort không duy nhất, cần thêm khóa phụ phá hòa. Keyset cũng không tự tạo snapshot nhất quán khi dữ liệu có thể đổi trong lúc đọc.

**HTTP streaming:** xử lý body theo byte hoặc từng thông điệp; giới hạn dung lượng bản ghi, thời gian chờ, retry và tốc độ consumer. Nếu dịch vụ phía trước trả một JSON array khổng lồ, cần parser streaming phù hợp chứ không thể gọi `response.json()` rồi khẳng định đã giới hạn bộ nhớ.

Đối với dữ liệu nén, phép biến đổi theo khối nên diễn ra **sau bước giải nén có kiểm soát**. Giới hạn tổng số byte giải nén, từng bản ghi và batch giúp tránh nguồn nén nhỏ nhưng tạo lượng dữ liệu khổng lồ.

## 15. Liên hệ locality, SoA, ECS và SIMD

Giới hạn bộ nhớ không chỉ giúp tránh tràn heap. Khi một batch vừa với một số tầng cache hoặc có mẫu truy cập dễ dự đoán, việc xử lý theo lô còn có thể cải thiện **tính cục bộ**.

### AoS và SoA trong một batch

Một lô `Sale[]` gồm nhiều object tiện kiểm tra nghiệp vụ và xuất lỗi, nhưng nếu phép tính nóng chỉ đọc `quantity` và `unitPriceMinor`, có thể chuyển dữ liệu đã xác thực sang các cột:

```ts
function toColumns(batch: readonly Sale[]) {
  const quantities = new Float64Array(batch.length);
  const prices = new Float64Array(batch.length);
  for (let i = 0; i < batch.length; i++) {
    quantities[i] = batch[i].quantity;
    prices[i] = batch[i].unitPriceMinor;
  }
  return { quantities, prices };
}
```

Cột số liên tiếp có thể thuận tiện cho vòng lặp theo chỉ số và vector hóa. **Nhưng** `Float64Array` + phép nhân/tổng `number` không tự giữ chính xác tổng doanh thu lớn như phiên bản dùng `bigint`. Nếu đơn vị tiền và miền số yêu cầu chính xác tuyệt đối, phải giữ phép tính `bigint` hoặc chứng minh rằng phép cộng không vượt miền số an toàn. Việc chuyển sang SoA chỉ có ý nghĩa nếu lợi ích xử lý trong nhiều lượt đủ bù chi phí tạo cột.

### ECS

Trong **Entity Component System**, mỗi system có thể duyệt các entity thuộc một archetype/chunk hoặc tập component dense. Tác vụ thường chia thành các **chunk** để chỉ nắm quyền đọc/ghi một vùng dữ liệu trong một lượt, cải thiện locality và có thể chia việc cho worker.

Tuy nhiên, chia theo chunk phải giữ đúng ánh xạ entity–component và quy tắc cấu trúc: một entity chuyển archetype khi thêm/xóa component có thể làm hàng bị di chuyển. Không được giữ index trực tiếp qua lần cập nhật cấu trúc nếu framework không cam kết ổn định. Song song hóa cũng cần read/write set để tránh hai worker sửa cùng component không có đồng bộ.

### SIMD

Phép nhân/cộng trên mảng số đồng nhất trong batch có thể được CPU/vector runtime xử lý theo nhiều phần tử một lệnh. Batch giúp đưa dữ liệu vào một vùng có thể vector hóa, nhưng **không bảo đảm JIT thực sự sinh SIMD**. Điều kiện phụ thuộc ngôn ngữ, compiler, CPU, kiểu số, cách xử lý lỗi và thứ tự phép cộng.

SIMD hoặc đổi thứ tự cộng số thực còn có thể tạo sai khác làm tròn. Với báo cáo tiền tệ, độ chính xác và quy tắc tính toán quan trọng hơn việc ép dùng một phép tối ưu không tương đương.

## 16. Cách benchmark pipeline theo khối

Đừng chỉ đo hàm `summarize` với một mảng đã có sẵn, vì mục đích chính là **không nạp toàn bộ dữ liệu**. Benchmark cần đo cả đọc tệp, tách dòng, giải mã, validate, tổng hợp và ghi kết quả.

| Chỉ số | Câu hỏi |
| --- | --- |
| **Throughput** (dòng/giây, MB/giây) | Pipeline hoàn tất bao nhiêu công việc hữu ích? |
| **Peak RSS / heap used** | Bộ nhớ đỉnh có ổn định khi tệp tăng từ 1 triệu lên 100 triệu dòng? |
| **Bytes allocated / GC pauses** | Có quá nhiều object/dòng hoặc bản sao buffer không? |
| **Thời gian đến summary đầu tiên** | Lô quá lớn có làm tăng độ trễ khởi đầu? |
| **Độ trễ ghi / chờ consumer** | Đầu ra có chậm khiến producer phải backpressure không? |
| **CPU time theo pha** | Parse JSON, validate, tổng hợp hay ghi chiếm nhiều thời gian? |
| **Tỷ lệ lỗi** | Có dòng dài, JSON hỏng hoặc lỗi miền số không? |
| **Độ chính xác kết quả** | Tổng số dòng và doanh thu từ mọi summary có đúng không? |

Một ma trận đo hữu ích:

| Biến thể | Read chunk | Batch rows | Max in-flight | Tập dữ liệu | Ghi chú |
| --- | ---: | ---: | ---: | --- | --- |
| A | 16 KiB | 100 | 1 | Nhỏ / vừa / lớn | Baseline |
| B | 64 KiB | 1.000 | 1 | Cùng dữ liệu | Ví dụ bài này |
| C | 256 KiB | 5.000 | 1 | Cùng dữ liệu | Đo đổi throughput / bộ nhớ |
| D | 64 KiB | 1.000 | 4 | Cùng dữ liệu | Cần kiểm soát reorder và concurrency |

Không có sẵn kết quả thắng/thua trong bảng: hãy đo trên đĩa, CPU, runtime, schema và phân bố bản ghi thực tế. Với Node.js, JIT, GC, cache hệ điều hành và tốc độ thiết bị lưu trữ ảnh hưởng rõ rệt. Một lần chạy ngắn có thể chủ yếu đo cache nóng chứ không phản ánh I/O ổn định.

Nếu đồng thời xử lý nhiều tệp, **mỗi job** có batch giới hạn vẫn có thể khiến tổng bộ nhớ tăng theo số job. Công thức giới hạn phải tính cả `maxConcurrentJobs` ở cấp điều phối.

## 17. Sai lầm thường gặp

1. **Gọi `readFile` rồi chia thành batch:** dữ liệu đã được nạp hết; chia mảng sau đó không khắc phục bộ nhớ đỉnh ban đầu.
2. **Nhầm chunk byte với dòng JSON:** một chunk có thể chứa nửa dòng hoặc nhiều dòng; phải giữ parser state qua ranh giới chunk.
3. **Giải mã UTF-8 từng chunk rồi nối không kiểm soát:** ký tự nhiều byte có thể bị cắt; ghép theo ranh giới bản ghi hoặc dùng decoder streaming đúng cách.
4. **Cho phép bản ghi dài vô hạn:** một dòng hỏng không có LF có thể làm heap tăng vô hạn dù read stream dùng highWaterMark nhỏ.
5. **Tạo `Promise.all` không giới hạn:** tích lũy batch/promise và mất backpressure.
6. **Giữ mọi kết quả vào một mảng:** producer stream nhưng consumer materialize toàn bộ dữ liệu.
7. **Tổng hợp theo khóa không giới hạn:** `Map` cho hàng triệu khóa vẫn có thể vượt RAM; cần external aggregation hoặc partition.
8. **Cho rằng ghi thành công từng lô = toàn job nguyên tử:** khi lỗi có thể đã có kết quả một phần; cần chính sách công bố/checkpoint rõ.
9. **Retry bằng phép cộng không idempotent:** một lô xử lý lại có thể bị cộng doanh thu hai lần.
10. **Dùng offset pagination trên dữ liệu đang thay đổi mà không xác định snapshot:** có thể bỏ sót hoặc đọc lặp dòng.
11. **Tăng batch size để luôn nhanh hơn:** lô quá lớn tăng độ trễ, memory peak và chi phí retry.
12. **Cho rằng SoA/SIMD tự bảo đảm nhanh và đúng:** có chi phí chuyển dạng, giới hạn vectorization và yêu cầu bảo toàn số học.
13. **Chỉ benchmark phần tính mà bỏ qua parser/ghi:** đo nhầm chỗ, không phản ánh lý do dùng streaming.
14. **Quên quản lý tài nguyên khi lỗi:** không đóng cursor/file hoặc để tệp kết quả dở dang bị công bố như kết quả cuối.

## 18. Bài tập vận dụng

Một nền tảng học trực tuyến xuất **80 triệu sự kiện hoạt động** mỗi ngày. Dữ liệu từ hệ thống ghi nhận có dạng NDJSON:

```json
{"studentId":"S-101","courseId":"C-DOP","eventType":"completed","lessonId":"L-07","timestampMs":1760000000000}
```

Hệ thống cần tính số sự kiện hoàn thành theo từng khóa học, đồng thời tạo dữ liệu cho dashboard. Có hàng trăm nghìn sinh viên, hàng chục nghìn khóa học và sự kiện có thể đến theo thứ tự không hoàn toàn tăng dần.

1. Đặt **hợp đồng** cho định dạng dòng, độ dài tối đa, ID, timestamp, sự kiện hợp lệ và cách xử lý dòng sai. Phân biệt “số sự kiện hoàn thành” với “số bài học duy nhất đã hoàn thành” vì cái sau cần loại trùng.
2. Thiết kế luồng `source → parser → validator → batch → aggregator → sink` với giới hạn bộ nhớ rõ ràng cho từng bước. Cho biết bước nào được phép tạo bản sao dữ liệu.
3. Nếu chỉ cần đếm tổng số sự kiện hoàn thành, hãy đề xuất một phép `reduce` streaming với bộ nhớ hằng số. Nếu cần đếm theo `courseId`, xác định trạng thái `Map` có thể lớn tới đâu và khi nào cần phân vùng.
4. Đề xuất cách tạo **partial aggregate** theo từng partition hoặc batch, sau đó hợp nhất kết quả theo khóa mà không phải nạp 80 triệu sự kiện vào RAM.
5. Nếu dữ liệu có sự kiện trùng ID và phải loại trùng chính xác toàn bộ ngày, hãy so sánh việc giữ `Set<eventId>` với external sort hoặc hash partition. Đề xuất định danh sự kiện và quy tắc xử lý trùng.
6. Trình bày chính sách backpressure khi đích ghi kết quả chậm hơn nguồn. Nếu chạy 8 batch cùng lúc, hãy xác định giới hạn lô đang chờ và cách giữ thứ tự nếu dashboard cần đầu ra quyết định.
7. Mô tả cơ chế checkpoint và idempotent upsert theo `(sourceVersion, partitionId, batchSequence)`. Đặt điều kiện xác nhận hoàn thành lô sau commit.
8. Benchmark các cỡ batch khác nhau. Đo thông lượng, memory peak, GC, tỷ lệ lỗi, độ trễ đến kết quả đầu tiên và tính đúng của số đếm.
9. Chỉ ra khi nào nên chuyển các trường thời gian và loại sự kiện sang mảng số liên tiếp để tính theo lô, và khi nào chi phí chuyển đổi không đáng so với thao tác hash theo ID.

**Tự kiểm tra:** một pipeline thực sự xử lý từng khối phải có giới hạn cho byte đọc, kích thước bản ghi, số bản ghi trong batch, số batch đang xử lý và trạng thái tổng hợp. Việc gọi `createReadStream` mới chỉ giải quyết **phía nguồn**; cần cả giới hạn ở parser, phép biến đổi và sink.

**Ghi nhớ:** xử lý từng khối giúp giải quyết tập dữ liệu rất lớn bằng cách chỉ giữ lượng dữ liệu vừa đủ tại một thời điểm. Để đạt lợi ích đó, hãy phân biệt khối I/O với bản ghi logic và batch tính toán; giới hạn bộ đệm, triển khai backpressure, kiểm soát trạng thái tổng hợp và quy định chính sách lỗi/commit. Khi hợp đồng đúng và bộ nhớ đã được kiểm soát, mới tối ưu kích thước lô, locality, SoA, ECS hoặc SIMD bằng phép đo trên toàn pipeline.
