# ReadableStream, WritableStream và TransformStream

> **Trọng tâm bài học:** Kết nối nguồn, phép biến đổi và nơi nhận thành một pipeline có quyền sở hữu, giới hạn và đường kết thúc rõ ràng. **Nguyên tắc cốt lõi:** Chỉ công bố dữ liệu khi toàn bộ pipeline đạt điều kiện hoàn thành của ứng dụng; áp lực ngược và Promise của stream không tự tạo giao dịch hay bảo đảm độ bền dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò nguồn, phép biến đổi và nơi nhận bằng một hợp đồng dữ liệu rõ ràng.
2. Đọc một `ReadableStream`, ghi một `WritableStream` và giải thích quyền sở hữu reader/writer.
3. Ghép pipeline, theo dõi Promise hoàn thành và không trộn đọc thủ công với piping.
4. Thiết kế nguồn hữu hạn và nơi thu có giới hạn riêng, thay vì xem high water mark là giới hạn bộ nhớ tuyệt đối.
5. Xử lý riêng đóng, hủy, lỗi và abort mà không hứa hẹn khả năng rollback do API tự cung cấp.
6. Kiểm chứng các trường hợp thành công/thất bại bằng fixture nhỏ, đồng thời chỉ rõ phần nào chưa được thử trong trình duyệt thật.

Một màn hình JavaScript có thể nhận dữ liệu theo từng phần, biến đổi từng phần rồi chuyển kết quả cho một nơi tiêu thụ. Nếu mọi tầng đều gom toàn bộ đầu vào trước khi xử lý, việc dùng “stream” ở tầng ngoài không đem lại một pipeline thực sự.

Bài này xây dựng một phòng thí nghiệm hoàn toàn ngoại tuyến: ba bản ghi về bài học được phát lần lượt, chuẩn hóa và đưa vào bộ thu có giới hạn. Người học tự bấm để nguồn tiến thêm một bước, quan sát kết thúc bình thường, lỗi nguồn, lỗi biến đổi, lỗi nơi nhận và hủy chủ động. Không có Fetch, mạng, tệp đầu ra, cơ sở dữ liệu hay dữ liệu người dùng.

Mục tiêu là phân chia trách nhiệm trong ứng dụng trình duyệt: ai tạo dữ liệu, ai giữ quyền đọc/ghi, ai dọn tài nguyên và thời điểm nào giao diện được phép công bố kết quả.

## 1. Chuẩn bị và phạm vi

Bạn nên biết Promise, `async/await`, `try/catch/finally`, mảng, object, sự kiện DOM và `AbortController`. Khi làm với byte, cần phân biệt chuỗi JavaScript với `Uint8Array`.

### 1.1. Mô hình dữ liệu của phòng thí nghiệm

Nguồn phát đúng ba bản ghi cố định:

| id | title đầu vào | minutes |
|---|---|---:|
| `dom` | `"  Cây DOM  "` | 12 |
| `event` | `" Sự kiện "` | 8 |
| `stream` | `"Luồng dữ liệu"` | 10 |

Phép biến đổi kiểm tra kiểu, độ dài, miền giá trị rồi loại khoảng trắng ở hai đầu tiêu đề. Nơi nhận lưu tối đa ba bản ghi đã chuẩn hóa. Tổng thời lượng thành công là **30 phút**.

Các giới hạn là quyết định riêng của ví dụ:

- Tối đa ba bản ghi nguồn, không có vòng lặp tạo dữ liệu vô hạn.
- Mỗi id dài không quá 12 ký tự ASCII theo mẫu đã chọn.
- Tiêu đề tối đa 50 đơn vị mã UTF-16; phút là số nguyên từ 1 đến 30.
- Nhật ký giữ tối đa 32 dòng ngắn.
- Không nhận văn bản, URL hoặc số lượng tùy ý từ người dùng.
- Mảng tạm được xóa khi thất bại; chỉ công bố bản sao sau khi cả hai chặng pipe hoàn thành.

Đây là một fixture giảng dạy, không phải bộ kiểm tra schema tổng quát cho dữ liệu bên ngoài.

## 2. Ba vai trò trong cùng một pipeline

`ReadableStream` là phía có thể đọc; `WritableStream` là phía có thể ghi. `TransformStream` kết hợp một phía writable nhận đầu vào và một phía readable phát đầu ra.

```text
Nguồn cố định         Chuẩn hóa                    Bộ thu giới hạn
ReadableStream  →  TransformStream.writable
                    TransformStream.readable  →  WritableStream
```

Sơ đồ sau nối nguồn qua hai chặng đến vùng tạm, rồi mô tả quyết định kết thúc ở cấp phiên. Mũi tên nét đứt biểu diễn việc quan sát Promise và truyền yêu cầu hủy. Hai chặng pipe được khởi động cùng lúc trước khi chờ kết quả; sơ đồ không có nghĩa chờ chặng đầu xong mới chạy chặng sau.

```mermaid
flowchart TD
  S["Nguồn ba bản ghi cố định"] --> U["Chặng upstream: source.pipeTo"]
  U --> T["TransformStream: kiểm tra và chuẩn hóa"]
  T --> D["Chặng downstream: transform.readable.pipeTo"]
  D --> W["WritableStream: tối đa ba hàng"]
  W --> P["Vùng staged chưa công bố"]
  U -.-> F["Promise.allSettled quan sát cả hai chặng"]
  D -.-> F
  F --> Q{"Cả hai pipe fulfilled?"}
  Q -->|Có| C["Commit bản sao hoàn chỉnh"]
  Q -->|Không| X["Xóa staged và published"]
  C --> L["Phiên kết thúc; có thể tạo phiên mới"]
  X --> L
  A["AbortController của phiên"] -.-> U
  A -.-> D
```

`staged` chỉ được sao chép sang kết quả ở nhánh commit, không phải cứ nhận một hàng là công bố. Khi lỗi/hủy, mã cấp phiên dọn mảng tạm sau khi đã quan sát cả hai Promise; việc trả khóa của pipe không thay thế chính sách đó.

Một chunk là đơn vị ứng dụng chuyển qua stream. Nó có thể là object, số, chuỗi hoặc một mảnh byte. Không nên mặc định “mỗi chunk là một dòng”, “mỗi chunk là một ký tự” hay “mỗi chunk là một bản tin hoàn chỉnh”.

Trong bài này, mỗi chunk object được chủ động định nghĩa là một bản ghi hoàn chỉnh. Giả định đó hợp lệ vì chính chúng ta viết nguồn. Khi nguồn là byte nhận từ một giao thức khác, phải xây tầng phân khung hoặc phân tách phù hợp trước khi áp dụng giả định này.

### 2.1. Stream không phải một mảng bất đồng bộ được chia sẵn

Với mảng, dữ liệu thường đã ở đó. Với stream, dữ liệu, kết thúc hoặc lỗi có thể xuất hiện ở các thời điểm khác nhau. Mã gọi cần chờ kết quả và sở hữu tài nguyên trong suốt thời gian chờ.

Đừng nhầm ba việc:

- **Tạo stream:** thiết lập hợp đồng và callback.
- **Tiêu thụ stream:** đọc/ghi hoặc pipe để dữ liệu tiến lên.
- **Hoàn thành công việc ứng dụng:** xác nhận tất cả điều kiện trước khi cập nhật trạng thái được công bố.

Một constructor chạy xong không chứng minh pipeline đã chạy xong. Một callback `transform()` chạy xong cũng không chứng minh nơi nhận đã chấp nhận toàn bộ đầu ra.

### 2.2. Tách cơ chế khỏi chính sách

| Cơ chế | Chính sách ứng dụng phải quyết định |
|---|---|
| Reader lấy chunk | Chunk đó đã hợp lệ với miền nghiệp vụ chưa? |
| Writer gửi chunk | Khi nào được coi là đã lưu xong? |
| Pipe nối hai đầu | Có được giữ lại kết quả một phần không? |
| AbortSignal báo hủy | Sau hủy có cho chạy phiên mới ngay không? |
| Hàng đợi báo áp lực ngược | Có giới hạn số lượng, kích thước và thời gian riêng không? |
| Promise báo hoàn thành | Có cần cập nhật giao diện, ghi giao dịch hoặc xác nhận khác không? |

Phòng thí nghiệm chọn “không công bố kết quả một phần”. Chính sách này được thực hiện bằng mảng tạm và bước commit trong mã, không phải tính năng giao dịch của Streams.

## 3. ReadableStream: nguồn và quyền đọc

### 3.1. Ví dụ hữu hạn tối thiểu

Đoạn độc lập sau chạy trong môi trường có các Web Streams API tương ứng:

```js
async function readThreeLabels() {
  const labels = ["DOM", "Events", "Streams"];
  let index = 0;
  let cancelled = false;

  const source = new ReadableStream({
    pull(controller) {
      if (index === labels.length) {
        controller.close();
        return;
      }
      controller.enqueue(labels[index]);
      index += 1;
    },
    cancel() {
      cancelled = true;
      // Fixture này không giữ timer, kết nối hoặc tệp để giải phóng.
    }
  }, { highWaterMark: 0 });

  const reader = source.getReader();
  const output = [];

  try {
    while (true) {
      const item = await reader.read();
      if (item.done) break;
      if (output.length === 3) {
        throw new RangeError("Bộ thu chỉ nhận tối đa ba nhãn");
      }
      output.push(item.value);
    }
    return { output, cancelled };
  } catch (error) {
    try {
      await reader.cancel(error);
    } catch {
      // Bảo toàn lỗi gốc; ứng dụng thật có thể ghi nhận lỗi cleanup riêng.
    }
    throw error;
  } finally {
    reader.releaseLock();
  }
}
```

Vòng `while` không có số lần viết cứng, nhưng nguồn đã được chứng minh hữu hạn và bộ thu có chốt tối đa ba phần tử. Trong ví dụ thực tế không tin cậy nguồn, còn cần chính sách hủy/timeout theo ngữ cảnh, không chỉ giới hạn số phần tử đã nhận.

`highWaterMark: 0` giúp ví dụ gần mô hình đọc theo nhu cầu: không chủ động tích hàng trước chỉ để đạt một ngưỡng dương. Nó không thay thế giới hạn đầu vào, và cũng không bảo đảm rằng toàn bộ chương trình chỉ giữ một object trong bộ nhớ.

### 3.2. Trách nhiệm của các callback

- `start(controller)` phù hợp để thiết lập ban đầu; không bắt buộc có nếu không cần.
- `pull(controller)` là nơi đáp ứng nhu cầu đọc. Nếu callback thực hiện công việc bất đồng bộ, trả Promise của công việc đó để không tự tạo nhiều lần kéo chồng nhau.
- `cancel(reason)` dùng để dọn hoạt động nguồn khi bên tiêu thụ không cần dữ liệu nữa.
- `controller.enqueue(value)` phát một chunk.
- `controller.close()` báo sẽ không phát thêm; các chunk đang chờ vẫn có thể được đọc.
- `controller.error(error)` đưa stream vào lỗi; không phải cách đóng thành công.

Hãy dùng một cờ kết thúc hoặc một đối tượng sở hữu tài nguyên để ngăn callback đến muộn gọi `enqueue()` sau khi nguồn đã kết thúc. Trong phòng thí nghiệm, sau cancel, yêu cầu kéo đang chờ được giải phóng nhưng controller không còn được dùng để enqueue.

### 3.3. Reader giữ khóa, không giữ bản sao của stream

`getReader()` cấp một reader độc quyền cho stream đó. Khi reader còn giữ khóa, không thể lấy một reader khác hoặc đưa chính stream đó vào pipe như thể chưa có ai sở hữu.

```js
async function inspectOwnership() {
  const source = new ReadableStream({
    start(controller) {
      controller.enqueue("một");
      controller.close();
    }
  });

  const reader = source.getReader();
  const during = source.locked; // true

  try {
    const first = await reader.read();
    const end = await reader.read();
    return { during, first, end };
  } finally {
    reader.releaseLock();
  }
}
```

Đọc hết không tự biến reader đang giữ thành “không còn khóa”. `releaseLock()` là thao tác bàn giao quyền; nó không có nghĩa hủy nguồn, xóa hàng đợi hoặc khôi phục dữ liệu đã đọc.

Nếu bỏ dở việc đọc, phải quyết định rõ có cancel không rồi mới release. Không thả khóa như một cách lờ đi các `read()` đang chờ: những Promise đó có thể bị từ chối, và mã vẫn phải xử lý chúng. Xem hợp đồng reader trong [WHATWG Streams](https://streams.spec.whatwg.org/#default-reader-class).

### 3.4. Hai cách tiêu thụ, chọn một chủ sở hữu

Một pipeline nên có một chủ thể chịu trách nhiệm đọc mỗi phía readable:

1. Vòng `reader.read()` do ứng dụng điều khiển.
2. `pipeTo()`/`pipeThrough()` để cơ chế pipe giữ quyền đọc.

Đừng “đọc thử một chunk để debug” rồi vô tình giữ reader trước khi pipe. Nếu cần quan sát trong bài này, ghi log trong nguồn, transform hoặc sink do chính ứng dụng sở hữu.

`tee()` tạo hai nhánh với chính sách hàng đợi cần cân nhắc riêng. Nó không phải thuốc chữa miễn phí cho việc có hai nơi tiêu thụ, và không được dùng trong demo để tránh che giấu lượng dữ liệu chờ ở một nhánh đọc chậm.

## 4. WritableStream: nơi nhận và ý nghĩa của hoàn thành

### 4.1. Một sink nhỏ có giới hạn

```js
async function writeTwoRows() {
  const accepted = [];

  const destination = new WritableStream({
    write(row) {
      if (accepted.length >= 2) {
        throw new RangeError("Chỉ nhận tối đa hai hàng");
      }
      accepted.push(String(row));
    },
    close() {
      // Nơi nhận đã được yêu cầu kết thúc bình thường.
    },
    abort() {
      accepted.length = 0;
    }
  });

  const writer = destination.getWriter();

  try {
    await writer.write("DOM");
    await writer.write("Streams");
    await writer.close();
    return accepted.slice();
  } catch (error) {
    try {
      await writer.abort(error);
    } catch {
      // Không thay lỗi ghi ban đầu bằng lỗi cleanup.
    }
    throw error;
  } finally {
    writer.releaseLock();
  }
}
```

Đây chỉ là mảng trong bộ nhớ. Nếu `write()` của một sink khác gửi dữ liệu ra thiết bị hay dịch vụ, ý nghĩa Promise hoàn thành phụ thuộc hợp đồng của sink đó. Không được suy ra “đã bền vững trên đĩa” hoặc “máy chủ đã commit” từ tên API.

Một lỗi ném ra trong `write()` làm thao tác ghi thất bại. Đừng giả định callback `abort()` của chính sink luôn được gọi sau mọi lỗi do sink tự tạo. Vì vậy phần demo còn dọn trạng thái tạm ở cấp phiên, bên ngoài callback `abort()`.

### 4.2. Await write trước khi phát tiếp là lựa chọn dễ kiểm soát

Với dữ liệu nhỏ trong bài, ưu tiên:

```js
async function writeSequentially(writer, rows) {
  if (rows.length > 3) {
    throw new RangeError("Fixture tối đa ba hàng");
  }
  for (const row of rows) {
    await writer.write(row);
  }
}
```

Không dùng `rows.forEach(async row => ...)` để ngụy trang một loạt thao tác chưa được chờ. Callback `async` của `forEach` không khiến chính `forEach` đợi chúng.

Nếu tự quản lý writer có hàng đợi, `writer.ready` giúp chờ hết áp lực ngược theo chiến lược hàng đợi. Nó không thay thế Promise của `write()` hay Promise hoàn thành toàn bộ pipeline. Chờ `ready` xong không phải bằng chứng một bản ghi cụ thể đã được xử lý thành công.

### 4.3. Áp lực ngược không phải hạn mức tuyệt đối

Một chiến lược hàng đợi xác định cách đo “kích thước” và ngưỡng mong muốn. Đếm chunk không tương đương đếm byte: một object chứa chuỗi ngắn và một object chứa chuỗi dài đều có thể được tính là một chunk.

Trong thiết kế ví dụ, cần đồng thời có:

- Nguồn hữu hạn.
- Trường dữ liệu được giới hạn.
- Số bản ghi ở sink được giới hạn.
- Nhật ký được giới hạn.
- Không tạo danh sách Promise ghi tăng dần rồi mới `Promise.all` ở cuối.

Chỉ điều chỉnh high water mark không giải quyết được các mảng do ứng dụng tự giữ ngoài hàng đợi stream.

## 5. TransformStream: hai phía, một phép biến đổi

### 5.1. Không chỉ là map bất đồng bộ

Một transform có thể phát không chunk, một chunk hoặc nhiều chunk cho mỗi đầu vào. Ví dụ chuẩn hóa object thường là một-vào/một-ra; bộ tách dòng thì có thể chưa phát gì cho đến khi nhận đủ dấu xuống dòng.

```js
async function doubleTwoNumbers() {
  const output = [];
  const transform = new TransformStream({
    transform(value, controller) {
      if (!Number.isFinite(value)) {
        throw new TypeError("Cần số hữu hạn");
      }
      controller.enqueue(value * 2);
    },
    flush() {
      // Không còn phần đuôi cần phát trong phép nhân này.
    }
  });

  // Bắt đầu phía đọc trước khi chờ ghi vào transform.
  const draining = transform.readable.pipeTo(new WritableStream({
    write(value) {
      if (output.length >= 2) {
        throw new RangeError("Tối đa hai kết quả");
      }
      output.push(value);
    }
  }));

  const writing = (async () => {
    const writer = transform.writable.getWriter();
    try {
      await writer.write(2);
      await writer.write(3);
      await writer.close();
    } catch (error) {
      try { await writer.abort(error); } catch {}
      throw error;
    } finally {
      writer.releaseLock();
    }
  })();

  const results = await Promise.allSettled([writing, draining]);
  const failure = results.find(item => item.status === "rejected");
  if (failure) throw failure.reason;
  return output; // [4, 6]
}
```

Đoạn này minh họa fixture hợp lệ cố định `2, 3`. Cả công việc ghi lẫn công việc đọc được khởi động trước rồi thu thập bằng `Promise.allSettled`. Nếu có lỗi, hàm chỉ ném lại sau khi hai nhánh đã settle; không dùng `await` nhánh khác trong `finally` để vô tình che lỗi ban đầu.

Một lỗi phổ biến là tạo transform mặc định, `await writer.write(...)` và chỉ sau đó mới bắt đầu đọc. Áp lực ngược có thể khiến Promise ghi chờ phía readable được tiêu thụ. Tăng ngưỡng hàng đợi để “hết treo” chỉ che mô hình thực thi sai. Hãy chạy hai phía cùng lúc, có đường xử lý lỗi cho cả hai.

### 5.2. Biến đổi và kết thúc

`transform(chunk, controller)` xử lý từng đầu vào. `flush(controller)` dành cho phần đuôi khi đầu vào kết thúc bình thường, ví dụ phát nốt dòng cuối chưa có dấu xuống dòng.

Không dùng `flush()` làm nơi dọn tài nguyên chung cho mọi đường đi. Hủy/lỗi không đồng nghĩa kết thúc bình thường và có thể không đi qua nhánh flush mà ứng dụng mong đợi.

Khi phát sinh lỗi kiểm tra dữ liệu, có thể ném lỗi trong callback để pipeline thất bại. `controller.error()` cũng báo lỗi; `controller.terminate()` có ý nghĩa kết thúc khác, không phải cách đồng nghĩa để “ghi xong một chunk”. Ví dụ chính không cần hai thao tác này.

## 6. Ghép và kết thúc pipeline

### 6.1. Cách viết ngắn với pipeThrough

Với các stream mới, chưa bị khóa:

```js
async function runSimplePipeline(source, transform, destination, signal) {
  await source
    .pipeThrough(transform)
    .pipeTo(destination, { signal });
}
```

`pipeThrough()` trả phía readable của cặp biến đổi để nối tiếp; không trả Promise hoàn thành toàn bộ công việc. `pipeTo()` trả Promise để ứng dụng đợi kết quả. Quy tắc lan truyền lỗi/đóng và các cờ `preventAbort`, `preventCancel`, `preventClose` được mô tả trong [hợp đồng piping của WHATWG](https://streams.spec.whatwg.org/#rs-pipe-to).

Demo chính dùng hai `pipeTo()` tường minh và giữ cả hai Promise. Lợi ích giảng dạy là biết chính xác cả chặng nguồn→transform và chặng transform→sink đã settle trước khi cho chạy phiên tiếp theo. Đây không phải yêu cầu rằng mọi pipeline trong sản phẩm đều phải viết dài như vậy.

### 6.2. Bảng trách nhiệm trong ví dụ

| Sự kiện | Diễn giải của ứng dụng | Kết quả được công bố |
|---|---|---|
| Nguồn close, cả hai pipe thành công | Đã nhận đủ ba hàng hợp lệ | Ba hàng, tổng 30 phút |
| Nguồn error | Fixture nguồn chủ động báo lỗi | Không có |
| Transform ném lỗi | Dữ liệu không đạt hợp đồng | Không có |
| Sink ném lỗi | Nơi nhận không nhận tiếp | Không có |
| Người dùng bấm Hủy | AbortController dừng phiên | Không có |
| Sink chạm giới hạn hai hàng | Chính sách giới hạn từ chối hàng thứ ba | Không có |

Lỗi cleanup có thể làm Promise từ chối với lý do khác lỗi ban đầu. Vì vậy đừng viết giao diện phụ thuộc tuyệt đối vào việc message cuối cùng luôn giống một thông báo cố định. Demo giữ tên/message ngắn để quan sát, còn nhận diện “người dùng đã yêu cầu hủy” bằng cờ thuộc phiên.

### 6.3. Không bật các cờ prevent như cách chữa lỗi mặc định

Thông thường muốn lỗi và hủy đi xuyên pipeline để giải phóng các tầng. Khi bật một cờ ngăn lan truyền, bạn nhận thêm trách nhiệm quản lý phía còn lại.

Chỉ dùng các cờ này khi có thiết kế rõ ràng, chẳng hạn một sink được cố ý tái sử dụng sau khi chuyển nguồn, và đã chờ pipe cũ kết thúc. Bài này không tái sử dụng stream hoặc writer sau kết thúc và không bật các cờ đó.

## 7. Sản phẩm mẫu: phòng thí nghiệm pipeline ngoại tuyến

Lưu khối HTML dưới đây thành một tài liệu thử nghiệm do bạn tự quản lý, hoặc mở bằng môi trường HTML thực hành. Bài học không yêu cầu chương trình tự tạo hay ghi tệp. Mọi dữ liệu hoạt động nằm trong bộ nhớ của trang.

Nếu môi trường thiếu API cần thiết, giao diện thông báo không hỗ trợ thay vì tự thay bằng một thư viện có hành vi khác. Không cần quyền tệp, quyền mạng hoặc khóa API.

Bối cảnh cụ thể là một màn hình tổng hợp ba bài học: `dom` 12 phút, `event` 8 phút và `stream` 10 phút. Đầu ra hoàn chỉnh gồm ba bản ghi có tiêu đề đã trim, tổng **30 phút**, trạng thái `succeeded`, vùng tạm rỗng và cả bốn đầu stream không còn bị pipe khóa. Các chế độ lỗi và thao tác hủy giữ đầu ra công bố rỗng.

Bốn lựa chọn thiết kế cần đối chiếu khi đọc mã:

1. **Nguồn kéo thủ công:** mỗi yêu cầu `pull` chỉ được đáp ứng một lần, nên có thể dừng ở một trạng thái hữu hạn để quan sát mà không tạo dữ liệu nền liên tục.
2. **Transform giữ hợp đồng bản ghi:** kiểm tra id, title và minutes trước khi chuyển cho sink; không coi chunk object bất kỳ là dữ liệu hợp lệ.
3. **Sink giới hạn và staging riêng:** tối đa ba hàng, không lộ mảng nội bộ qua snapshot; xử lý lỗi ở hàng thứ hai/thứ ba không biến dữ liệu tạm thành kết quả.
4. **Phiên sở hữu hai Promise và signal:** đợi cả hai chặng settle, chỉ commit nếu cùng thành công; hủy khi đang chờ pull phải giải phóng yêu cầu chờ và không enqueue muộn. Đây là chính sách của demo, không phải giao dịch hay rollback của Web Streams.

### 7.1. Cách chạy

1. Chọn **Thành công**, bấm **Bắt đầu**.
2. Bấm **Phát một bước** khi nút khả dụng. Ba bước phát ba bản ghi; một bước cuối báo hết nguồn.
3. Đợi phiên báo **Thành công**. Có ba hàng công bố và tổng 30 phút.
4. Chạy lại với các chế độ lỗi. Quan sát mảng tạm có thể đã chứa dữ liệu trước lỗi, nhưng mảng công bố luôn rỗng.
5. Với chế độ thành công, phát một hoặc hai bước rồi bấm **Hủy**. Đợi phiên kết thúc trước khi chạy lại.

Không cố bấm nhanh để suy ra chính xác thứ tự microtask. Giao diện chỉ cho phát khi nguồn đang có một yêu cầu kéo đợi. Nút có thể tạm khóa giữa hai lần cập nhật, đó không phải mất dữ liệu.

### 7.2. Mã HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thí nghiệm Web Streams ngoại tuyến</title>
  <style>
    body { font: 16px/1.6 system-ui, sans-serif; max-width: 60rem;
      margin: 2rem auto; padding: 0 1rem; color: #172033; }
    button, select { font: inherit; padding: .4rem; margin: .25rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem;
      border: 1px solid #9ba5b5; background: #f4f6fa; }
    button:focus-visible, select:focus-visible {
      outline: 3px solid #245ab8; outline-offset: 2px;
    }
  </style>
</head>
<body>
  <h1>Ba vai trò của Web Streams</h1>
  <p>Ba bản ghi cố định. Không mạng, không lưu trữ, không dữ liệu nhập tùy ý.</p>
  <label for="mode">Tình huống</label>
  <select id="mode">
    <option value="ok">Thành công</option>
    <option value="source-error">Lỗi nguồn ở bước thứ hai</option>
    <option value="transform-error">Tiêu đề không hợp lệ</option>
    <option value="sink-error">Nơi nhận từ chối hàng thứ hai</option>
    <option value="limit">Bộ thu chỉ cho tối đa hai hàng</option>
  </select>
  <div>
    <button id="start" type="button">Bắt đầu</button>
    <button id="step" type="button" disabled>Phát một bước</button>
    <button id="cancel" type="button" disabled>Hủy</button>
  </div>
  <p id="status" role="status">Chưa chạy.</p>
  <h2>Ảnh chụp trạng thái</h2>
  <pre id="result">Chưa có.</pre>
  <h2>Nhật ký giới hạn</h2>
  <pre id="log">Chưa có.</pre>
  <script>
  "use strict";

  // CORE_START
  const MODES = new Set([
    "ok", "source-error", "transform-error", "sink-error", "limit"
  ]);

  function makeSession(mode, onChange = () => {}) {
    if (!MODES.has(mode)) throw new TypeError("Chế độ không hợp lệ");

    const rows = [
      { id: "dom", title: "  Cây DOM  ", minutes: 12 },
      { id: "event", title: " Sự kiện ", minutes: 8 },
      { id: "stream", title: "Luồng dữ liệu", minutes: 10 }
    ];
    if (mode === "transform-error") rows[1].title = "   ";

    const aborter = new AbortController();
    const state = {
      phase: "running", waiting: false, cursor: 0,
      sourceEnd: "open", sourceCancelled: false,
      sinkClosed: false, sinkAborted: false,
      transformed: 0, flushes: 0, userCancelled: false,
      observerFailed: false, error: "",
      staged: [], published: [], log: []
    };
    const maxRows = mode === "limit" ? 2 : 3;
    let pending = null;
    let stopped = false;

    function note(message) {
      if (state.log.length === 32) state.log.shift();
      state.log.push(String(message).slice(0, 120));
    }

    function snapshot() {
      return {
        phase: state.phase,
        waiting: state.waiting,
        emitted: state.cursor,
        sourceEnd: state.sourceEnd,
        sourceCancelled: state.sourceCancelled,
        sinkClosed: state.sinkClosed,
        sinkAborted: state.sinkAborted,
        transformed: state.transformed,
        flushes: state.flushes,
        userCancelled: state.userCancelled,
        observerFailed: state.observerFailed,
        error: state.error,
        staged: state.staged.map(row => ({ ...row })),
        published: state.published.map(row => ({ ...row })),
        totalMinutes: state.published.reduce(
          (total, row) => total + row.minutes, 0),
        log: state.log.slice()
      };
    }

    function notify() {
      try {
        onChange();
      } catch {
        // Lỗi hiển thị không được biến thành lỗi trong pull()/write().
        state.observerFailed = true;
      }
    }

    const source = new ReadableStream({
      pull(controller) {
        if (stopped) return;
        return new Promise(resolve => {
          pending = { controller, resolve };
          state.waiting = true;
          note("source: đang chờ một bước");
          notify();
        });
      },
      cancel() {
        stopped = true;
        state.sourceCancelled = true;
        state.sourceEnd = "cancelled";
        state.waiting = false;
        const request = pending;
        pending = null;
        if (request) request.resolve();
        note("source: cancel và giải phóng yêu cầu chờ");
        notify();
      }
    }, { highWaterMark: 0 });

    const transform = new TransformStream({
      transform(row, controller) {
        if (!row || typeof row !== "object" ||
            typeof row.id !== "string" ||
            !/^[a-z-]{1,12}$/.test(row.id) ||
            typeof row.title !== "string" ||
            row.title.length > 50 ||
            row.title.trim().length === 0 ||
            !Number.isInteger(row.minutes) ||
            row.minutes < 1 || row.minutes > 30) {
          throw new TypeError("Bản ghi không đạt hợp đồng");
        }
        const clean = Object.freeze({
          id: row.id,
          title: row.title.trim(),
          minutes: row.minutes
        });
        state.transformed += 1;
        note("transform: " + clean.id);
        controller.enqueue(clean);
        notify();
      },
      flush() {
        state.flushes += 1;
        note("transform: flush bình thường");
        notify();
      }
    });

    const sink = new WritableStream({
      write(row) {
        if (mode === "sink-error" && state.staged.length === 1) {
          throw new Error("Sink từ chối hàng thứ hai");
        }
        if (state.staged.length >= maxRows) {
          throw new RangeError("Bộ thu chạm giới hạn bản ghi");
        }
        state.staged.push({ ...row });
        note("sink: nhận " + row.id);
        notify();
      },
      close() {
        state.sinkClosed = true;
        note("sink: close; chưa tự công bố");
        notify();
      },
      abort() {
        state.sinkAborted = true;
        state.staged.length = 0;
        note("sink: abort và xóa vùng tạm");
        notify();
      }
    }, { highWaterMark: 1 });

    function advance() {
      if (state.phase !== "running" || !pending || stopped ||
          state.userCancelled) return false;

      const request = pending;
      pending = null;
      state.waiting = false;

      try {
        if (mode === "source-error" && state.cursor === 1) {
          stopped = true;
          state.sourceEnd = "error";
          request.controller.error(new Error("Nguồn thử nghiệm báo lỗi"));
          note("source: error");
        } else if (state.cursor === rows.length) {
          stopped = true;
          state.sourceEnd = "closed";
          request.controller.close();
          note("source: close");
        } else {
          const row = rows[state.cursor];
          state.cursor += 1;
          request.controller.enqueue(row);
          note("source: enqueue " + row.id);
        }
      } finally {
        request.resolve();
        notify();
      }
      return true;
    }

    function cancel() {
      if (state.phase !== "running" || state.userCancelled) return false;
      state.userCancelled = true;
      note("session: yêu cầu hủy");
      aborter.abort(new DOMException("Đã hủy phiên", "AbortError"));
      notify();
      return true;
    }

    // Hai pipe phải được khởi động trước khi chờ một pipe hoàn thành.
    const upstream = source.pipeTo(transform.writable, {
      signal: aborter.signal
    });
    const downstream = transform.readable.pipeTo(sink, {
      signal: aborter.signal
    });

    // finished luôn fulfill bằng snapshot: hai nhánh rejection đã được bắt.
    const finished = Promise.allSettled([upstream, downstream])
      .then(results => {
        const failure = results.find(item => item.status === "rejected");

        if (failure) {
          const reason = failure.reason;
          state.error = String(
            reason && reason.message ? reason.message : reason
          ).slice(0, 120);
          state.phase = state.userCancelled ? "cancelled" : "failed";
          state.published.length = 0;
          state.staged.length = 0;
          note("session: không công bố kết quả một phần");
        } else {
          state.published = state.staged.map(row => ({ ...row }));
          state.staged.length = 0;
          state.phase = "succeeded";
          note("session: công bố bản sao hoàn chỉnh");
        }

        state.waiting = false;
        notify();
        return snapshot();
      });

    return {
      advance, cancel, snapshot, finished,
      // Để bài kiểm tra đối chiếu quyền sở hữu; UI không thao tác trực tiếp.
      streams: { source, transform, sink }
    };
  }
  // CORE_END

  const modeInput = document.getElementById("mode");
  const startButton = document.getElementById("start");
  const stepButton = document.getElementById("step");
  const cancelButton = document.getElementById("cancel");
  const statusText = document.getElementById("status");
  const resultText = document.getElementById("result");
  const logText = document.getElementById("log");
  const supported = [
    "ReadableStream", "WritableStream", "TransformStream",
    "AbortController", "DOMException"
  ].every(name => typeof globalThis[name] === "function");

  let active = null;
  const labels = {
    running: "Đang chạy",
    succeeded: "Thành công",
    failed: "Thất bại",
    cancelled: "Đã hủy"
  };

  function render() {
    if (!active) return;
    const view = active.snapshot();
    const running = view.phase === "running";
    modeInput.disabled = running;
    startButton.disabled = running;
    stepButton.disabled = !running || !view.waiting || view.userCancelled;
    cancelButton.disabled = !running || view.userCancelled;
    statusText.textContent = labels[view.phase] +
      (view.waiting && !view.userCancelled ? ": nguồn đang chờ một bước." : ".");
    const { log, ...summary } = view;
    resultText.textContent = JSON.stringify(summary, null, 2);
    logText.textContent = log.join("\n");
  }

  if (!supported) {
    startButton.disabled = true;
    modeInput.disabled = true;
    statusText.textContent = "Môi trường chưa có đủ Web Streams API.";
  } else {
    startButton.addEventListener("click", () => {
      if (active && active.snapshot().phase === "running") return;
      active = makeSession(modeInput.value, render);
      render();
      // Không cần giữ một Promise rejection không được quan sát ở UI.
      active.finished.then(render);
    });

    stepButton.addEventListener("click", () => {
      if (active) active.advance();
      render();
    });

    cancelButton.addEventListener("click", () => {
      if (active) active.cancel();
      render();
    });
  }
  </script>
</body>
</html>
```

### 7.3. Vì sao nguồn phải giữ và giải phóng Promise pull?

Khi nguồn chưa có dữ liệu cho bước kế tiếp, `pull()` trả một Promise đang chờ. `advance()` nhận yêu cầu đó, lấy nó ra khỏi `pending` trước, thực hiện đúng một hành động rồi resolve Promise trong `finally`.

Nếu cancel đến lúc đang chờ, callback `cancel()` lấy cùng yêu cầu ra khỏi `pending` và resolve nó, nhưng không enqueue nữa. Cờ `stopped` bảo vệ đường đi kết thúc. Không có interval hoặc tác vụ nền vẫn phát sau khi phiên bị hủy.

Đây là nguồn kéo do người học điều khiển, không phải wrapper cho một API push bất kỳ. Khi tích hợp WebSocket, thiết bị hay thư viện khác, phải thực sự tháo listener/đăng ký tương ứng trong cleanup và thiết kế bộ đệm riêng. Không thể chỉ đổi tên callback là đã có backpressure.

### 7.4. Vì sao có vùng tạm và vùng công bố?

`staged` chứa những gì sink đã nhận trong phiên. `published` là kết quả giao diện được phép trình bày như một bộ dữ liệu hoàn chỉnh.

Ở nhánh thành công:

1. Nguồn đã đóng.
2. Transform đã kết thúc bình thường.
3. Sink đã close.
4. Cả hai Promise pipe đã settle thành công.
5. Ứng dụng sao chép vùng tạm sang vùng công bố rồi xóa vùng tạm.

Ở nhánh thất bại/hủy, `published` rỗng và `staged` cũng được xóa ở cấp phiên. Việc xóa ở cấp phiên cần thiết vì sink có thể tự ném lỗi mà không đi qua `abort()` của nó.

Nếu sink thực sự có side effect bên ngoài, xóa mảng trong JavaScript không hoàn tác side effect đó. Cần cơ chế giao dịch hoặc giao thức bù trừ riêng. Không mở rộng lời hứa “không có kết quả một phần” của demo sang hệ thống lưu trữ khác.

### 7.5. Không tái sử dụng phiên đã kết thúc

Mỗi lần bấm Bắt đầu tạo mới nguồn, transform, sink và AbortController. Một signal đã abort không được “đặt lại” bằng cách đổi một biến boolean.

Giao diện khóa chọn chế độ và nút Bắt đầu trong khi phiên cũ còn chạy. `finished` chỉ hoàn thành sau khi cả hai pipe đã settle, nên một phiên mới không tranh giành cùng reader/writer. Object cũ có thể được thu hồi sau khi không còn tham chiếu; demo không tích lịch sử các phiên.

`observerFailed` giúp nhận ra callback hiển thị từng ném lỗi. Lỗi observer không được ném xuyên vào `pull()` hay `write()`. Đây là bảo vệ ranh giới demo, không phải đề nghị âm thầm bỏ qua mọi lỗi giao diện trong sản phẩm.

### 7.6. Kết quả cần quan sát

| Chế độ | phase cuối | published | totalMinutes | Dấu hiệu quan trọng |
|---|---|---:|---:|---|
| `ok` | `succeeded` | 3 hàng | 30 | source closed, sinkClosed true, flushes 1 |
| `source-error` | `failed` | 0 hàng | 0 | sourceEnd error, không commit |
| `transform-error` | `failed` | 0 hàng | 0 | tiêu đề rỗng bị từ chối |
| `sink-error` | `failed` | 0 hàng | 0 | lỗi do sink; không đòi sinkAborted phải true |
| `limit` | `failed` | 0 hàng | 0 | hàng thứ ba chạm giới hạn hai hàng |
| Hủy trước khi close | `cancelled` | 0 hàng | 0 | userCancelled true, không commit |

Không lấy số log hoặc thứ tự xen kẽ giữa mọi callback làm hợp đồng. Pipe có thể đã kéo trước một chunk trên một chặng so với sink. Chỉ kiểm tra các bất biến liên quan nghiệp vụ và trạng thái cuối đã định nghĩa.

Nếu bấm Hủy sau khi phiên đã thành công, hàm trả `false` và không đổi kết quả. Nó không đảo ngược một commit đã hoàn tất.

## 8. Byte, văn bản và ranh giới chunk

Demo object tránh việc phân mảnh byte để tập trung vào ownership. Khi chuyển sang tệp văn bản, không được dùng `new TextDecoder().decode(chunk)` với decoder mới cho từng mảnh tùy ý rồi nối kết quả.

Ví dụ UTF-8 của “Café” có ký tự `é` dùng nhiều byte. Một mảnh có thể kết thúc ngay giữa biểu diễn đó.

### 8.1. TextDecoderStream trong một pipeline nhỏ

```js
async function decodeTinyUtf8() {
  if (typeof TextDecoderStream !== "function") {
    throw new Error("Cần TextDecoderStream cho ví dụ này");
  }

  const bytes = new TextEncoder().encode("Café\n");
  const pieces = [bytes.slice(0, 4), bytes.slice(4)];
  let index = 0;
  let text = "";

  const source = new ReadableStream({
    pull(controller) {
      if (index === pieces.length) {
        controller.close();
      } else {
        controller.enqueue(pieces[index]);
        index += 1;
      }
    }
  }, { highWaterMark: 0 });

  await source
    .pipeThrough(new TextDecoderStream("utf-8", { fatal: true }))
    .pipeTo(new WritableStream({
      write(part) {
        if (typeof part !== "string" || text.length + part.length > 16) {
          throw new RangeError("Vượt giới hạn văn bản mẫu");
        }
        text += part;
      }
    }));

  return text; // "Café\n"
}
```

`TextDecoderStream` quản lý trạng thái giải mã qua các mảnh byte. Nó không tự chuyển từng dòng thành object. Nếu cần tách dòng, thêm tầng có giới hạn độ dài dòng và xử lý phần đuôi khi đầu vào đóng.

Đoạn này biết trước fixture chỉ có hai mảnh và sáu byte. Giới hạn 16 đơn vị mã ở đầu ra là chốt riêng của ví dụ, không phải lập luận rằng chỉ giới hạn đầu ra đã đủ cho một bộ đọc tệp bất kỳ.

### 8.2. Khi tự dùng TextDecoder

```js
function decodeTwoPieces() {
  const bytes = new TextEncoder().encode("Café\n");
  const decoder = new TextDecoder("utf-8", { fatal: true });

  let text = decoder.decode(bytes.slice(0, 4), { stream: true });
  text += decoder.decode(bytes.slice(4), { stream: true });
  text += decoder.decode(); // Kết thúc: kiểm tra và xả trạng thái còn lại.
  return text;
}
```

Không quên lần `decode()` cuối. Với chế độ `fatal`, đầu vào không hợp lệ gây lỗi thay vì lặng lẽ thay bằng ký tự thay thế. Hành vi giải mã phân mảnh và kết thúc được quy định trong [WHATWG Encoding](https://encoding.spec.whatwg.org/#interface-textdecoder).

Phải phân biệt các loại đơn vị: `Uint8Array.byteLength` là byte; `string.length` là đơn vị mã UTF-16; số ký tự người dùng cảm nhận có thể khác cả hai. Bài chỉ dùng các giới hạn nhỏ có tên đơn vị rõ ràng, không tuyên bố đo ký tự hiển thị.

## 9. Kiểm tra có thể lặp lại với fixture hữu hạn

Các kiểm tra logic dưới đây dùng chính core giữa `CORE_START` và `CORE_END`, trong cùng phạm vi thực thi. Có thể đặt khối này sau core trong một bản thử nghiệm riêng do bạn tự quản lý. Nó không cần DOM, Fetch hoặc tệp đầu ra.

Mỗi phiên tự động được tiến tối đa 400 lượt microtask. Đây là chốt chống bài kiểm tra tự chờ vô hạn, không phải tiêu chuẩn thời gian của Streams.

```js
async function runCoreChecks() {
  let assertions = 0;
  function check(condition, message) {
    assertions += 1;
    if (!condition) throw new Error("FAIL: " + message);
  }

  async function finish(session) {
    for (let turn = 0; turn < 400; turn += 1) {
      const view = session.snapshot();
      if (view.phase !== "running") return session.finished;
      if (view.waiting && !view.userCancelled) session.advance();
      await Promise.resolve();
    }
    session.cancel();
    throw new Error("Chốt kiểm tra: phiên chưa kết thúc");
  }

  const goodSession = makeSession("ok");
  const good = await finish(goodSession);
  check(good.phase === "succeeded", "thành công");
  check(good.published.length === 3, "đúng ba hàng");
  check(good.totalMinutes === 30, "tổng 30 phút");
  check(good.published[0].title === "Cây DOM", "chuẩn hóa tiêu đề");
  check(good.staged.length === 0, "đã dọn vùng tạm");
  check(good.sinkClosed, "sink đóng bình thường");
  check(good.sourceEnd === "closed", "nguồn đóng bình thường");
  check(good.flushes === 1, "flush một lần");
  check(!goodSession.streams.source.locked, "nguồn được nhả khóa");
  check(!goodSession.streams.transform.writable.locked,
    "phía writable transform được nhả khóa");
  check(!goodSession.streams.transform.readable.locked,
    "phía readable transform được nhả khóa");
  check(!goodSession.streams.sink.locked, "sink được nhả khóa");

  // snapshot không trao mảng nội bộ cho bên đọc.
  good.published[0].title = "Đã sửa bản sao";
  check(goodSession.snapshot().published[0].title === "Cây DOM",
    "sửa snapshot không sửa dữ liệu phiên");
  check(!goodSession.advance(), "không phát sau thành công");
  check(!goodSession.cancel(), "không hủy ngược sau thành công");

  for (const mode of [
    "source-error", "transform-error", "sink-error", "limit"
  ]) {
    const session = makeSession(mode);
    const result = await finish(session);
    check(result.phase === "failed", mode + ": thất bại");
    check(result.published.length === 0, mode + ": không công bố");
    check(result.staged.length === 0, mode + ": dọn vùng tạm");
    check(result.totalMinutes === 0, mode + ": tổng chưa công bố là 0");
    check(result.error.length > 0, mode + ": có lý do");
    check(!session.streams.source.locked, mode + ": nguồn nhả khóa");
    check(!session.streams.sink.locked, mode + ": sink nhả khóa");
  }

  const cancelledSession = makeSession("ok");
  check(cancelledSession.cancel(), "chấp nhận yêu cầu hủy");
  const cancelled = await finish(cancelledSession);
  check(cancelled.phase === "cancelled", "phân biệt hủy với lỗi khác");
  check(cancelled.published.length === 0, "hủy không công bố");
  check(cancelled.staged.length === 0, "hủy dọn vùng tạm");
  check(cancelled.sourceCancelled, "nguồn nhận cancel");
  check(!cancelledSession.advance(), "không enqueue sau hủy");
  check(!cancelledSession.cancel(), "hủy lần hai không đổi phiên");

  const observerSession = makeSession("ok", () => {
    throw new Error("Observer thử nghiệm");
  });
  const observerResult = await finish(observerSession);
  check(observerResult.phase === "succeeded", "observer không phá core");
  check(observerResult.observerFailed, "ghi nhận lỗi observer");

  return { assertions, status: "PASS" };
}
```

Kết quả mong đợi của khối kiểm tra là **52 assertions, PASS**. Nếu chỉnh mã hoặc fixture, phải chạy lại và tính lại, không giữ con số cũ như một nhãn trang trí.

### 9.1. Cần kiểm tra thêm ở đâu?

Một lần chạy với Web Streams native trong Node kiểm tra được nhiều logic pipeline mà không có giao diện. Nó không chứng minh trải nghiệm trong trình duyệt, cách trình duyệt lập lịch sự kiện hay khả năng dùng công nghệ hỗ trợ.

Tách bằng chứng thành các nhóm:

| Nhóm | Cách kiểm tra | Không suy ra |
|---|---|---|
| Cú pháp | Phân tích từng JS fence và script HTML | Chương trình đúng nghiệp vụ |
| Core | Chạy fixture qua API Streams native của runtime | Đã thử mọi trình duyệt |
| UI logic | DOM shim giới hạn nếu có | Đã dùng bàn phím/đọc màn hình thật |
| Browser native | Mở trang thật, chạy đủ ca | Đã thử mọi phiên bản/thiết bị |
| Mạng/tệp | Không thuộc demo | Không có bằng chứng về CORS, HTTP hoặc lưu tệp |

Trong lần biên soạn này, ví dụ được kiểm tra cú pháp và kiểm tra logic ngoại tuyến bằng Web Streams native của Node v24.24.0. Logic giao diện còn được kiểm tra với DOM shim giới hạn cho trạng thái enabled/disabled, kết quả textContent, thiếu API và chạy lại sau hủy; shim không cung cấp DOM hay sự kiện native của trình duyệt. Không coi đó là kiểm thử trình duyệt, bàn phím hay công nghệ hỗ trợ. Không có kiểm thử Fetch, CORS, mạng, ghi tệp hoặc hiệu năng bộ nhớ thực tế.

### 9.2. Kịch bản kiểm tra thủ công đề xuất

Nếu có trình duyệt thật để xác minh độc lập:

1. Kiểm tra thông báo thiếu API bằng môi trường không có hỗ trợ tương ứng.
2. Chạy thành công; đối chiếu ba tiêu đề, ba id, tổng 30 phút.
3. Chạy từng chế độ lỗi; không có hàng công bố dù trước đó vùng tạm từng có dữ liệu.
4. Hủy khi chưa phát, khi đã phát một hàng và khi đang chờ bước kế tiếp.
5. Bấm nhanh nút phát; không được phát quá một bước cho một yêu cầu chờ.
6. Hoàn tất rồi chạy phiên mới; signal cũ không làm hỏng phiên mới.
7. Di chuyển bằng Tab/Shift+Tab, kích hoạt nút bằng bàn phím và kiểm tra focus.
8. Kiểm tra thông báo trạng thái với công nghệ hỗ trợ phù hợp; không mặc định `role="status"` đã chứng minh mọi tổ hợp hoạt động tốt.

Đây là danh sách việc cần làm, không phải báo cáo rằng những bước đó đã được thực hiện.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân hay gặp | Cách sửa trong phạm vi bài |
|---|---|---|
| Pipe bị từ chối ngay | Stream đang bị reader/writer khác khóa | Xác định một chủ sở hữu, kết thúc và release đúng vòng đời |
| Ghi vào transform cứ chờ | Chưa chạy phía tiêu thụ readable | Khởi động các chặng đồng thời rồi quan sát cả hai Promise |
| Hủy nhưng nguồn vẫn phát | Callback đến muộn chưa kiểm tra trạng thái | Cờ kết thúc, cleanup đăng ký thật và không enqueue sau cancel |
| Một lỗi sink vẫn để lại dữ liệu | Chỉ dọn trong sink.abort | Dọn vùng tạm ở cấp phiên cho mọi nhánh thất bại |
| Giao diện báo xong quá sớm | Chỉ chờ tạo stream hoặc một write | Đợi toàn bộ pipeline và điều kiện commit ứng dụng |
| Văn bản có ký tự thay thế | Giải mã riêng từng mảnh byte | Dùng decoder có trạng thái qua chunk và kết thúc đúng |
| Dùng stream mà vẫn gom vô hạn | Mảng/log/Promise do ứng dụng giữ không có chốt | Giới hạn cả dữ liệu và cấu trúc giữ ngoài hàng đợi |

### Close không phải error

Đóng thành công có thể dẫn đến flush và close ở các tầng tiếp theo. Lỗi phải đi vào đường thất bại. Nếu dùng close để giấu lỗi, ứng dụng phía sau có thể công bố một tập dữ liệu thiếu mà tưởng đầy đủ.

Trong demo, nguồn lỗi sau hàng đầu tiên không close giả như đã đọc xong ba hàng. `phase` cuối phải là `failed` và không commit.

### Release lock không phải cancel

Thả khóa phục vụ bàn giao quyền đọc/ghi; hủy nguồn phục vụ việc không cần dữ liệu nữa và cleanup. Đừng thay thao tác này bằng thao tác kia.

Nếu pipeline đang giữ khóa, hủy bằng AbortController thuộc chính pipeline thay vì thử gọi `source.cancel()` từ bên ngoài và gặp lỗi vì source đang khóa.

### Không xem thứ tự log là giao thức

Nhật ký cho người học quan sát cơ chế, không phải hàng rào đồng bộ. Một transform có thể đã xử lý một bản ghi trước khi màn hình kịp vẽ trạng thái trước đó.

Mã quyết định kết quả dựa trên Promise của hai pipe, không dựa trên việc trong log đã xuất hiện chữ “close”. Đây là lý do nút Bắt đầu được mở lại theo `phase` cuối, không theo callback log cuối.

### Không nói “stream luôn tiết kiệm bộ nhớ”

Pipeline chỉ có cơ hội xử lý tăng dần nếu từng tầng thực sự hoạt động tăng dần. Một transform gom toàn bộ dữ liệu trong mảng rồi phát ở flush vẫn giữ toàn bộ dữ liệu.

Bài cố ý dùng dữ liệu rất nhỏ; các giới hạn có thể kiểm tra được bằng đọc mã. Chưa có đo đạc peak heap, profiling trình duyệt hoặc benchmark, nên không gán con số tiết kiệm bộ nhớ hay tốc độ cho demo.

## Bài thực hành

Mỗi bài là một thay đổi độc lập trên fixture nhỏ. Không cộng dồn các lỗi vào cùng một phiên rồi suy luận sai từ kết quả bị che lấp.

### Bài 1. Theo dõi quyền sở hữu

**Đầu vào:** Một nguồn mới chỉ phát lần lượt ba nhãn `"DOM"`, `"Events"`, `"Streams"`; `cancel()` ghi nhận rằng người đọc đã dừng, không có timer hoặc tài nguyên ngoài bộ nhớ.

**Đề:** Lấy reader, kiểm tra `source.locked`, đọc nhãn `"DOM"` rồi dừng. Viết phần kết thúc để nguồn biết không cần dữ liệu nữa và không giữ khóa. Không pipe trong lúc reader còn sở hữu nguồn.

**Cần nộp:** Đoạn `try/catch/finally` ngắn, kết quả đầu tiên `{ value: "DOM", done: false }`, khóa cuối là `false`, cờ cancel của nguồn là `true`, và giải thích vì sao chỉ release chưa đủ nếu muốn dừng nguồn.

<details>
<summary>Tự đối chiếu</summary>

```js
async function readOneThenStop(source) {
  const reader = source.getReader();
  try {
    const first = await reader.read();
    await reader.cancel("Chỉ cần một hàng trong bài tập");
    return first;
  } catch (error) {
    try { await reader.cancel(error); } catch {}
    throw error;
  } finally {
    reader.releaseLock();
  }
}
```

Trong trường hợp thành công, cancel thể hiện quyết định không đọc tiếp; finally trả quyền sở hữu. Nếu nguồn đã kết thúc, cancel không phát thêm dữ liệu. Giá trị đầu tiên được trả về không có nghĩa toàn bộ nguồn thành công.

</details>

### Bài 2. Ranh giới giới hạn bộ thu

**Đề:** Giữ ba hàng nguồn nhưng chạy chế độ `limit`. Dự đoán phase, số hàng công bố và lý do không được chỉ kiểm tra “sink từng nhận hai hàng”.

**Cần nộp:** Ba giá trị cuối cùng và một bất biến kiểm tra được.

<details>
<summary>Tự đối chiếu</summary>

Kết quả là `failed`, `published.length === 0` và `totalMinutes === 0`. Hàng thứ ba không được chấp nhận vì vượt giới hạn hai hàng. Việc trước đó nhận được hai hàng là trạng thái tạm, không phải thành công toàn bộ.

Bất biến: mọi snapshot cuối của một phiên thất bại có `published.length === 0` và `staged.length === 0`. Không kiểm tra rằng `sinkAborted` bắt buộc true, vì chính callback write có thể là nơi ném lỗi.

</details>

### Bài 3. Hủy sau khi đã có dữ liệu tạm

**Đề:** Tạo phiên thành công, tiến đến khi sink đã nhận ít nhất một hàng nhưng nguồn chưa đóng, rồi hủy. Đối chiếu với trường hợp bấm hủy khi chưa phát hàng nào. Chỉ dùng vòng chờ có số bước tối đa.

**Cần nộp:** Một kiểm tra tự động và sự khác nhau giữa “có dữ liệu tạm” với “đã công bố”.

<details>
<summary>Tự đối chiếu</summary>

```js
async function checkCancelAfterOneRow() {
  const session = makeSession("ok");
  let reached = false;

  for (let turn = 0; turn < 200; turn += 1) {
    const view = session.snapshot();
    if (view.staged.length >= 1) {
      reached = true;
      break;
    }
    if (view.waiting) session.advance();
    await Promise.resolve();
  }

  if (!reached) {
    session.cancel();
    await session.finished;
    throw new Error("Không tới được trạng thái cần kiểm tra");
  }

  session.cancel();
  const result = await session.finished;
  if (result.phase !== "cancelled" ||
      result.published.length !== 0 ||
      result.staged.length !== 0) {
    throw new Error("Hủy không bảo toàn bất biến");
  }
  return "PASS";
}
```

Bản ghi tạm chứng minh có tiến triển trước hủy, nhưng chưa có commit. Kết quả cuối của cả hai ca hủy đều không công bố. Không cần khẳng định cùng số callback đã chạy trước khi hủy tới các chặng.

</details>

### Bài 4. Giải mã qua ranh giới byte

**Đầu vào:** Sáu byte UTF-8 cố định của `"Café\n"`, chia bằng `slice(0, 4)` và `slice(4)`.

**Đề:** Chạy `decodeTwoPieces()` và phiên bản tạo decoder mới cho từng mảnh. Giải thích vì sao hai mảnh không tương ứng hai phần văn bản độc lập. Không dùng nguồn mạng để thử.

**Cần nộp:** Chuỗi đúng, vị trí cắt và một cách xử lý phần đuôi.

<details>
<summary>Tự đối chiếu</summary>

Chuỗi đúng là `"Café\n"`. Lát đầu kết thúc sau byte đầu của `é`; decoder cần giữ trạng thái để ghép với byte tiếp theo. Cách đúng trong bài dùng cùng một TextDecoder với `stream: true` cho các mảnh, rồi `decode()` không đối số ở cuối.

Với `fatal: true`, phiên bản decoder mới cho lát đầu không hoàn chỉnh sẽ ném lỗi. Với chế độ thay thế mặc định, có thể thấy ký tự thay thế thay vì lỗi. Cả hai đều không phải cách tái tạo đúng dữ liệu fixture.

</details>

### Bài 5. Ranh giới công bố và cleanup

**Đề:** Một người sửa demo để `sink.close()` gán ngay `published = staged` và xóa toàn bộ nhánh xử lý lỗi ở `finished`. Hãy chỉ ra ít nhất ba vấn đề mà không chạy bất kỳ dịch vụ bên ngoài nào.

**Cần nộp:** Ba nhận xét và vị trí nên giữ logic commit/cleanup.

<details>
<summary>Tự đối chiếu</summary>

1. `published = staged` dùng chung mảng; lần xóa hoặc sửa vùng tạm có thể làm thay đổi dữ liệu đã công bố.
2. Close của sink không tự chứng minh mọi Promise và cleanup ở chặng khác đã settle theo chính sách cấp phiên.
3. Nếu sink tự ném lỗi trong write, cleanup chỉ ở abort/close không đủ để bảo đảm vùng tạm bị xóa.
4. Việc không công bố kết quả một phần cần là quy tắc của phiên, không phải hiệu ứng phụ tình cờ của thứ tự callback.

Giữ commit sau khi đã đối chiếu kết quả cả hai pipe. Sao chép các object nhỏ được chọn, không trao thẳng mảng nội bộ ra ngoài. Giữ cleanup chung ở nhánh thất bại và không xem nó là rollback cho side effect bên ngoài.

</details>

## Câu hỏi tự kiểm tra

1. `ReadableStream` đã đọc hết có tự nhả khóa reader không? Vì sao cần tách kết thúc dữ liệu khỏi kết thúc quyền sở hữu?
2. `writer.ready` đã fulfill có chứng minh một `write(row)` cụ thể thành công hay toàn bộ pipeline đã xong không?
3. Một lần `transform()` có bắt buộc phát đúng một chunk không? `flush()` có phải cleanup chung cho mọi đường hủy/lỗi không?
4. Với tùy chọn mặc định, nguồn lỗi và sink lỗi lan truyền theo hai hướng nào qua `pipeTo()`? Bật cờ `prevent` làm thay đổi trách nhiệm của ứng dụng ra sao?
5. `highWaterMark: 1` có đủ để kết luận chương trình chỉ giữ một bản ghi hoặc một byte trong bộ nhớ không?
6. Vì sao không dùng `source.cancel()` trực tiếp khi pipe đang giữ khóa, và `AbortController` có hoàn tác một kết quả đã commit không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. **Không.** Với reader lấy trực tiếp qua `getReader()`, đọc đến `done: true` không tự gọi `releaseLock()`. Dùng `finally` để trả quyền; nếu bỏ dở và không còn cần nguồn thì quyết định cancel trước khi release. Pipe tự quản lý khóa riêng của nó trong vòng đời pipe.
2. **Không.** `ready` phản ánh điều kiện áp lực ngược của writer, không thay Promise trả về của `write(row)`. Quan sát từng thao tác cần thiết và Promise hoàn thành của pipe; điều kiện commit còn thuộc chính sách ứng dụng.
3. **Không cho cả hai ý.** Transform có thể enqueue 0, 1 hoặc nhiều chunk; ranh giới đầu vào không mặc định là ranh giới đầu ra. `flush` xử lý đuôi khi writable kết thúc bình thường, không bảo đảm chạy trên mọi lỗi/hủy; vì thế demo còn cleanup ở cấp phiên.
4. **Nguồn lỗi thường làm abort nơi nhận; nơi nhận lỗi thường làm cancel nguồn** trong pipe mặc định, còn close bình thường của nguồn làm close nơi nhận. `preventAbort`, `preventCancel`, `preventClose` lần lượt ngăn các hành động tương ứng; ứng dụng phải sở hữu và kết thúc phía được giữ lại thay vì để nó chờ vô chủ. Không được suy rằng callback abort của một sink đã tự lỗi chắc chắn sẽ chạy.
5. **Không.** Ngưỡng áp lực ngược dùng hàm tính kích thước của chiến lược hàng đợi, không phải hạn mức heap của chương trình. Mảng `staged`, snapshot, nhật ký và kích thước object còn cần giới hạn riêng; bài chỉ chứng minh fixture nhỏ hữu hạn, không tuyên bố số đo bộ nhớ.
6. **Stream đang bị khóa nên thao tác cancel trực tiếp không phải đường điều khiển hợp lệ của bên ngoài.** Hủy bằng signal đã truyền cho pipe để chủ sở hữu xử lý cả đường truyền và cleanup, rồi chờ settle. Signal không đảo ngược commit đã hoàn tất; trong demo gọi `cancel()` sau trạng thái cuối trả `false`.

</details>

## Checklist trước khi xuất bản

- [ ] Định nghĩa rõ mỗi chunk là byte, chuỗi hay bản ghi; không coi chunk tự động là một dòng.
- [ ] Xác định đúng một chủ sở hữu reader/writer cho mỗi đầu; sau settle kiểm tra các đầu không còn khóa.
- [ ] Khởi động cả hai phía transform trước khi chờ; quan sát kết quả của cả hai Promise pipe.
- [ ] Ở ca thành công, xác minh nguồn chỉ phát ba bản ghi rồi close; ở ca hủy, giải phóng pull đang chờ mà không enqueue muộn.
- [ ] Giữ giới hạn id 12, title 50 đơn vị mã UTF-16, minutes 1–30, sink tối đa ba hàng và log tối đa 32 dòng.
- [ ] Đối chiếu nhánh thành công: ba hàng đã trim, tổng 30 phút, staged rỗng, flush một lần và sink đóng.
- [ ] Đối chiếu bốn chế độ lỗi: phase failed, staged/published rỗng; không bắt buộc sinkAborted true khi sink tự lỗi.
- [ ] Kiểm tra hủy trước khi phát và sau một hàng tạm; chờ kết thúc rồi mới tạo phiên/signal mới.
- [ ] Phân biệt staged với published bằng bản sao; không coi xóa mảng là rollback side effect ngoài bộ nhớ.
- [ ] Với fixture sáu byte, kiểm tra cắt giữa ký tự và flush decoder; kết quả đúng là `"Café\n"`.
- [ ] Ghi riêng phiên bản runtime, kết quả cú pháp/core/DOM shim và những bước browser/bàn phím/AT chưa kiểm tra.
- [ ] Không công bố kết quả về mạng, tệp, độ bền, peak heap hoặc tốc độ nếu không có phép thử tương ứng.

## Ghi nhớ

Ý tưởng quan trọng nhất: **pipeline đáng tin cậy cần cả luồng dữ liệu lẫn luồng trách nhiệm**. Ba API tạo cơ chế kết nối; ứng dụng vẫn phải xác định giới hạn, sở hữu, hủy và điều kiện công bố kết quả.

## Tài liệu tham khảo

- [WHATWG Streams: mô hình và API](https://streams.spec.whatwg.org/) — nguồn chuẩn cho các khái niệm readable, writable và transform.
- [ReadableStream và underlying source](https://streams.spec.whatwg.org/#rs-class) — hợp đồng nguồn và cách tiêu thụ.
- [WritableStream và underlying sink](https://streams.spec.whatwg.org/#ws-class) — hợp đồng nơi nhận, writer và các thao tác kết thúc.
- [TransformStream](https://streams.spec.whatwg.org/#ts-class) — hai phía của phép biến đổi và cơ chế liên quan.
- [Piping và các tùy chọn lan truyền](https://streams.spec.whatwg.org/#rs-pipe-to) — điểm đối chiếu khi thay chính sách mặc định.
- [WHATWG Encoding: TextDecoderStream](https://encoding.spec.whatwg.org/#interface-textdecoderstream) — giải mã văn bản có trạng thái trong pipeline.
- [WHATWG Encoding: TextDecoder](https://encoding.spec.whatwg.org/#interface-textdecoder) — giải mã phân mảnh và kết thúc đầu vào.
