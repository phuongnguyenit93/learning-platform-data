# Đặt giới hạn cho bộ đệm, bộ nhớ đệm và dữ liệu trung gian

Một ứng dụng có thể chạy ổn định với 100.000 bản ghi, nhưng hết bộ nhớ khi lưu lượng request tăng dù dữ liệu nghiệp vụ chính gần như không đổi. Nguyên nhân đôi khi không nằm ở số bản ghi, mà ở **hàng đợi công việc tăng không giới hạn**, **cache chỉ thêm mà không thu hồi**, **mỗi request giữ nhiều bản sao tạm**, hoặc **quá nhiều batch cùng tồn tại**.

Ba nguồn tiêu thụ bộ nhớ thường bị đánh đồng:

- **Bộ đệm (buffer):** vùng nhớ đang chứa dữ liệu trước, trong hoặc sau một thao tác, chẳng hạn chunk đọc file, hàng đợi thông điệp, buffer mạng hoặc mảng kết quả.
- **Bộ nhớ đệm (cache):** bản sao hoặc kết quả đã tính được giữ lại để phục vụ những lần sử dụng sau, chẳng hạn bảng tra cứu theo ID, ảnh đã giải mã hoặc kết quả query.
- **Dữ liệu trung gian (intermediate data):** các tập dữ liệu tạm hình thành qua `decode → validate → transform → group → serialize`, đôi khi chỉ sống một request nhưng gây **đỉnh bộ nhớ** rất cao.

Không nguồn nào nhất thiết là lỗi: buffer giúp giảm số lần I/O, cache giảm tính toán lặp và dữ liệu trung gian có thể làm thuật toán dễ hiểu. Vấn đề xuất hiện khi **dung lượng giữ sống không có giới hạn gắn với ngân sách**, khi lượng dữ liệu tới vượt tốc độ tiêu thụ, hoặc khi tài nguyên không được giải phóng đúng vòng đời.

Bài thuộc chương **Quản lý bộ nhớ** trong module **DATA_ORIENTED_PROGRAMMING**. Tư duy hướng dữ liệu khuyến khích mô tả hợp đồng, ranh giới mutation và ownership rõ ràng, tách xử lý khỏi hình dạng lưu trữ; đồng thời đo tác động của bố trí bộ nhớ, locality, ECS, batch và SIMD. Mục tiêu ở đây là **thiết kế giới hạn bộ nhớ có thể kiểm chứng**, không phải cắt mọi cache hay giữ mọi mảng thật nhỏ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **dung lượng đang dùng**, **dung lượng cấp phát**, **số phần tử**, **mức sử dụng đỉnh**, **tốc độ cấp phát** và **bộ nhớ tiến trình**.
2. Thiết kế ngân sách byte cho buffer, cache, dữ liệu trung gian và công việc đang xử lý; tính cả các bản sao tồn tại đồng thời.
3. Đặt **giới hạn theo byte lẫn số phần tử**, phân biệt soft limit/high-watermark với hard limit.
4. Áp dụng **backpressure**, từ chối có kiểm soát, streaming, batching, cancellation và cleanup để tránh backlog tăng không giới hạn.
5. Chọn chính sách **LRU, LFU, TTL, size-aware eviction, admission** cho cache mà không nhầm chúng với giới hạn bộ nhớ vật lý tuyệt đối.
6. Viết ví dụ JavaScript/Node.js kiểm soát **ngân sách đang giữ**, và Java quản lý **cache LRU có giới hạn theo payload byte**.
7. Nhận diện chi phí nhân bản, decode, sort, join, merge, double buffering và chuyển AoS/SoA trong vòng đời một request.
8. Kiểm thử bất biến **không vượt ngân sách logic**, **không mất dữ liệu ngoài chính sách**, **không giải phóng hai lần** và **không dùng dữ liệu đã hết vòng đời**.
9. Đo heap, RSS, external memory, GC, hit rate, queue depth và p95/p99 latency để quyết định đánh đổi bộ nhớ–CPU–độ trễ.

## 2. Một lượng dữ liệu có thể xuất hiện ở nhiều nơi

Xét một request nhận 8 MiB dữ liệu JSON:

~~~text
Request tới
  │
  ├── 8 MiB input bytes trong socket/buffer
  │
  ├── Object graph sau JSON.parse
  │
  ├── Bản ghi domain đã validate
  │
  ├── Bộ đệm cột để tính toán theo batch
  │
  ├── Bảng index/lookup trung gian
  │
  └── JSON hoặc buffer đầu ra
~~~

**8 MiB trên đường truyền không có nghĩa request chỉ dùng 8 MiB RAM.** Một số biểu diễn có thể cùng tồn tại trong khoảng thời gian chuyển đổi. Chuỗi, object headers, references, khả năng nén và cách cấp phát của runtime làm hệ số mở rộng không có một giá trị cố định.

~~~mermaid
flowchart LR
    A["Input bytes"] --> B["Parse + validate"]
    B --> C["Domain data"]
    C --> D["Processing buffers"]
    D --> E["Result projection"]
    E --> F["Output bytes"]
    B -. "Cấp phát tạm" .-> G["Peak memory"]
    C -. "Còn giữ sống" .-> G
    D -. "Còn giữ sống" .-> G
    E -. "Còn giữ sống" .-> G
~~~

Một thiết kế giới hạn bộ nhớ phải hỏi **bao nhiêu request/batch có thể cùng ở pha này** và **những vùng nhớ nào thật sự cùng còn sống**, thay vì chỉ nhân số request với kích thước dữ liệu đầu vào.

### Phân biệt các loại kích thước

| Đại lượng | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| **Payload bytes** | Byte phần tử thực sự trong buffer/cột hoặc một định dạng mã hóa. | Không gồm object headers, index và allocator. |
| **Logical retained bytes** | Tổng dung lượng được phép giữ sống theo chính sách của ứng dụng. | Nếu chỉ tính payload, không phải trần RAM vật lý. |
| **Allocated capacity** | Số byte/slot đã dành sẵn, có thể lớn hơn dữ liệu đã dùng. | Xóa phần tử không chắc thu nhỏ buffer. |
| **Live set** | Những object/buffer còn reachable trong một giai đoạn. | Khác tổng cấp phát theo thời gian. |
| **Allocation rate** | Byte được cấp phát mỗi giây hoặc mỗi request. | Có thể cao dù live set thấp và GC chạy liên tục. |
| **Peak memory** | Mức cao nhất trong khoảng đo. | Có thể xảy ra khi chuyển layout hoặc nhiều request chồng lấp. |
| **Heap used** | Vùng heap do runtime quản lý đang dùng. | Không phải toàn bộ RAM tiến trình. |
| **RSS / process memory** | Những trang đang resident theo metric tiến trình. | Có runtime, native buffers, shared/file-backed pages; không chỉ dữ liệu ứng dụng. |

**Nguyên tắc:** ghi rõ đang giới hạn **số byte nào**. `maxPayloadBytes = 64 MiB` là ràng buộc hữu ích của cache, nhưng **không bảo đảm RSS tăng tối đa 64 MiB**.

## 3. Tại sao giới hạn theo số lượng phần tử không đủ?

Giả sử một hàng đợi cho tối đa 1.000 thông điệp:

~~~text
Trường hợp A:
  1.000 thông điệp × 1 KiB ≈ 0,98 MiB payload

Trường hợp B:
  1.000 thông điệp × 2 MiB = 2.000 MiB payload
~~~

Cùng số lượng thông điệp nhưng payload chênh **2.048 lần**. Nếu chỉ dùng `queue.length <= 1000`, một vài thông điệp lớn vẫn có thể làm cạn RAM.

Tương tự, cache tối đa 10.000 mục có thể chứa 10.000 kết quả 200 byte hoặc 10.000 ảnh giải mã 4 MiB. Thời gian sống và dung lượng từng mục quan trọng hơn bản thân số mục.

### Cần ít nhất hai loại giới hạn

Với queue hoặc cache nhận item có kích thước thay đổi, nên xem xét:

\[
N_{\text{items}}\le N_{\max},\qquad
\sum_{i\in\text{resident}}w_i\le B_{\max}.
\]

Trong đó:

- `N_items` là số phần tử đang giữ.
- `w_i` là **trọng lượng byte theo một cách tính được định nghĩa rõ**.
- `B_max` là ngân sách byte.

Thêm một giới hạn **item quá lớn** (max item size) thường hữu ích, vì một phần tử đơn lẻ có thể chiếm toàn bộ ngân sách và làm mất tính công bằng.

**Lưu ý:** `w_i` phải có ý nghĩa nhất quán: payload đã giải mã, byte đã cấp phát của buffer, hoặc một ước lượng footprint có quy tắc. Không được trộn lúc thì UTF-8 bytes, lúc thì kích thước object heap như thể chúng cùng đơn vị đo nội bộ.

## 4. Hard limit, soft limit và high/low watermark

Không phải mọi “giới hạn” đều có cùng ý nghĩa.

| Loại | Ý nghĩa | Hành vi điển hình |
| --- | --- | --- |
| **Hard limit** | Không nhận thêm công việc/dữ liệu khiến lượng được quản lý vượt mức đã quy định. | Trả tín hiệu không còn chỗ, đợi hoặc từ chối trước khi cấp phát. |
| **Soft limit** | Mục tiêu vận hành; có thể tạm vượt vì chính sách rõ. | Bắt đầu eviction, compaction hoặc giảm tốc intake. |
| **High watermark** | Ngưỡng kích hoạt giảm/đình chỉ producer. | Khi queue >= mức cao, tạm ngừng nhận. |
| **Low watermark** | Ngưỡng cho phép mở nhận trở lại. | Chỉ resume khi queue <= mức thấp, tránh bật/tắt liên tục. |
| **Per-item cap** | Cận trên kích thước một message/batch/object. | Từ chối payload quá lớn trước khi parse. |
| **Global cap** | Tổng ngân sách chung của nhiều queue/cache/request. | Phân bổ hoặc cấp permit cho các subsystem. |

Ví dụ một queue có hard cap 128 MiB, high watermark 96 MiB và low watermark 64 MiB. Khi đạt ngưỡng cao, producer chậm lại hoặc tạm dừng; queue chỉ mở lại khi xuống mức thấp. Đây gọi là **hysteresis**, tránh dao động liên tục ở ranh giới.

Nhưng cần xác định high/low watermark áp dụng cho **payload currently enqueued**, **buffer capacity** hay **RAM thực của tiến trình**. Với một collection giữ backing capacity sau khi pop, lượng payload đang dùng có thể giảm nhưng RSS không giảm ngay.

## 5. Ngân sách bộ nhớ ở cấp hệ thống

Trước khi tối ưu một cache, hãy lập **budget tổng** cho toàn tiến trình. Ví dụ một service có giới hạn khả dụng 1 GiB (1.024 MiB), đặt mục tiêu ban đầu:

| Khoản | Ngân sách minh họa |
| --- | ---: |
| Runtime, native memory, stacks, GC/JIT và overhead | 220 MiB |
| Dataset/state có thẩm quyền | 300 MiB |
| Cache | 180 MiB |
| Buffer của request đang xử lý | 160 MiB |
| Dữ liệu trung gian, encode, sort và batch | 80 MiB |
| **Headroom dự phòng** | **84 MiB** |
| **Tổng** | **1.024 MiB** |

Các số trên là **một mô hình phân bổ để học cách tính**, không phải khuyến nghị cấu hình cố định cho JVM/Node hay một hệ thống thật.

### Tại sao vẫn phải chừa headroom?

- Runtime có thể tăng stack/code cache hoặc giữ những trang đã từng cấp phát.
- GC/compaction có thể làm tăng peak hoặc làm biến động thời gian thu hồi.
- Một số request có payload hoặc mức mở rộng lớn hơn mức trung bình.
- Bộ đệm truyền mạng, native library và metadata có chi phí khó suy từ schema.
- Các khoản đo từ các metric khác nhau có thể **giao nhau** hoặc không đầy đủ; cần kiểm chứng phạm vi để tránh cộng sai.

Không nên phân hết 100% RAM theo các con số lý thuyết. **Ngân sách là một công cụ kiểm soát rủi ro**, cần được hiệu chỉnh bằng memory timeline và số liệu thực tế.

## 6. Liên hệ dung lượng mỗi request với số request đồng thời

Nếu mỗi request có thể giữ tối đa `b` byte được quản lý trong một pha, với `c` request cùng ở pha đó:

\[
B_{\text{inflight}}\le c\times b
\]

**Chỉ khi** `b` thực sự là giới hạn cho cùng loại bộ nhớ và mọi vùng liên quan được tính nhất quán. Đây không phải cận cho toàn bộ RSS.

Với ngân sách in-flight 160 MiB và mỗi request có thể cần 6 MiB buffer:

\[
c_{\max}=\left\lfloor\frac{160}{6}\right\rfloor=26.
\]

26 request có thể cần 156 MiB buffer; 27 request cần 162 MiB và vượt ngân sách đã chọn. Một **concurrency limiter** có thể giúp không nhận đồng thời quá nhiều request cùng pha tốn RAM.

### Nhưng request lớn và nhỏ khác nhau

Nếu một request chỉ cần 200 KiB còn request khác cần 40 MiB, giới hạn “tối đa 26 request” chưa đủ để tận dụng hoặc bảo vệ ngân sách. Một **weighted admission control** dựa trên byte có thể chính xác hơn:

- Request 200 KiB xin khoảng 200 KiB permit theo hợp đồng.
- Request 40 MiB xin 40 MiB permit.
- Nếu không còn chỗ, nó phải chờ hoặc bị từ chối theo chính sách; **không được cấp phát xong rồi mới kiểm tra** nếu cần hard cap hiệu quả.

Ước lượng phải tính **mức mở rộng dữ liệu** và các buffer cùng sống. Nếu input JSON 6 MiB có thể tạo 30 MiB object graph và 12 MiB buffer xử lý, xin permit 6 MiB là thiếu nghiêm trọng.

## 7. Buffer: đặt giới hạn tại điểm nhận dữ liệu

Một buffer thường xuất hiện ở ranh giới I/O:

~~~text
Producer → input buffer → decoder → processing buffer → output buffer → Consumer
~~~

Khi producer nhanh hơn consumer, buffer lấp đầy. Nếu hệ cứ mở rộng buffer hoặc thêm item vào hàng đợi mà không có cận, vấn đề chuyển từ **chênh lệch tốc độ** thành **tăng bộ nhớ không giới hạn**.

### Các câu hỏi phải được quyết định trước

1. Kích thước tối đa **mỗi item** là bao nhiêu, đo khi ở dạng encoded hay decoded?
2. Số item và tổng byte đang đợi tối đa là bao nhiêu?
3. Khi đầy, producer **chờ**, **từ chối**, **giảm tốc** hay **ghi xuống storage khác**?
4. Consumer bị treo thì timeout/cancellation ra sao?
5. Buffer được **sao chép**, **chuyển quyền sở hữu** hay **chia sẻ**?
6. Khi retry, có tạo **bản sao thứ hai** của cùng payload không?
7. Sau khi pop, backing capacity có được tái sử dụng hoặc thu nhỏ theo chính sách không?

Một queue “có giới hạn” chưa đủ nếu producer đã đọc toàn bộ file 2 GiB vào RAM **trước** khi thử enqueue.

## 8. Backpressure: cơ chế phối hợp tốc độ sinh và tiêu thụ

Backpressure truyền tín hiệu từ phía downstream rằng nó **chưa thể nhận thêm dữ liệu**.

~~~mermaid
flowchart LR
    P["Producer / upstream"] -->|offer| Q["Queue có giới hạn bytes + items"]
    Q --> C["Consumer / worker"]
    C --> O["Output / commit"]
    Q -. "Đầy: pause, await hoặc reject" .-> P
    Q -. "Xuống low watermark: resume" .-> P
~~~

Ba cách xử lý khi đầy đều có thể hợp lý, tùy hợp đồng:

**Đợi và truyền backpressure.** Phù hợp khi upstream hỗ trợ pause/flow control và ứng dụng cần giữ dữ liệu, chẳng hạn stream đọc file hoặc socket có giao thức kiểm soát lưu lượng.

**Từ chối có kiểm soát.** Phù hợp với request có thể thử lại, ví dụ trả 429/503 cùng chính sách retry hợp lệ; phải có timeout, giới hạn retry và idempotency ở hệ nhận.

**Ghi bền vững sang nơi khác.** Phù hợp khi không được mất event nhưng RAM không đủ. Đây là quyết định lưu trữ mới: phải xét giới hạn disk, độ trễ, ordering, recovery và tính nhất quán.

**Không được mặc định drop dữ liệu.** Drop-oldest, drop-newest hoặc sampling chỉ hợp lệ nếu dữ liệu đó có thể mất theo hợp đồng — ví dụ telemetry lấy mẫu; không được áp dụng âm thầm cho giao dịch tài chính hoặc lệnh nghiệp vụ phải xử lý.

### Bounded concurrency khác bounded backlog

Giới hạn **8 worker đang chạy** không ngăn một queue chờ chứa **1.000.000 task**. Muốn kiểm soát bộ nhớ cần xét ít nhất:

\[
B_{\text{pending}}+B_{\text{active}}+B_{\text{results}}\le B_{\max}
\]

theo phạm vi bộ nhớ đã chọn. Hàng đợi, task đang chạy, kết quả chưa xuất và payload bị giữ bởi retry có thể **cùng tồn tại**.

## 9. JavaScript: một bộ cấp quyền giữ byte (byte budget)

Ví dụ Node.js/JavaScript sau dùng **quyền giữ dung lượng logic**. Nó không đo heap thực; nó kiểm soát tổng byte đã được **đặt chỗ** theo cách caller khai báo.

~~~javascript
class ByteBudget {
  #limit;
  #used = 0;

  constructor(limitBytes) {
    if (!Number.isSafeInteger(limitBytes) || limitBytes < 1) {
      throw new RangeError("limitBytes phải là số nguyên dương");
    }
    this.#limit = limitBytes;
  }

  get usedBytes() { return this.#used; }
  get availableBytes() { return this.#limit - this.#used; }

  // Thành công trả một hàm release gọi đúng một lần.
  // Thiếu ngân sách trả null, không tự tạo queue chờ.
  tryReserve(bytes) {
    if (!Number.isSafeInteger(bytes) || bytes < 1) {
      throw new RangeError("bytes phải là số nguyên dương");
    }
    if (bytes > this.availableBytes) return null;

    this.#used += bytes;
    let active = true;

    return () => {
      if (!active) throw new Error("Release hai lần");
      active = false;
      this.#used -= bytes;
    };
  }
}

const budget = new ByteBudget(8 * 1024 * 1024);
const a = budget.tryReserve(3 * 1024 * 1024);
const b = budget.tryReserve(4 * 1024 * 1024);
const c = budget.tryReserve(2 * 1024 * 1024);

console.log(budget.usedBytes); // 7 MiB
console.log(c === null);       // true: không đủ 2 MiB

if (a !== null) a();
console.log(budget.usedBytes); // 4 MiB

if (b !== null) b();
console.log(budget.usedBytes); // 0
~~~

### Những bất biến ví dụ bảo đảm

- Không cấp thêm permit nếu `used + bytes` vượt `limit`. Code so `bytes > limit - used` để tránh cộng overflow.
- `usedBytes` không âm nếu mỗi permit được trả đúng một lần.
- Permit trả về là một hàm `release` dùng được từ `finally`; gọi hai lần sẽ báo lỗi.
- Toàn bộ ví dụ dùng **một JavaScript event loop**, nên đoạn kiểm tra và tăng counter trong `tryReserve` chạy đồng bộ, không xen một `await`.

### Những điều ví dụ không bảo đảm

- Caller có thể đã sở hữu dữ liệu lớn **trước khi xin permit**; budget không thể hoàn tác việc cấp phát đó.
- `bytes` là số caller khai báo, không tự tính object headers, backing capacity, GC hay RSS.
- Không có hàng đợi đợi chỗ, fairness, timeout hoặc persistence.
- Không chia sẻ counter an toàn giữa nhiều worker thread/process; khi phân tán, phải có coordinator, atomic protocol hoặc cấp quota riêng.
- Một số phép cấp phát bên trong quá trình xử lý có thể nằm ngoài khoản đã reserve; hợp đồng phải quy định khoảng cần xin.

**Điểm mấu chốt:** dùng permit để kiểm soát **admission** trước khi tạo hoặc giữ buffer lớn, không dùng một counter sau khi RAM đã tăng như cơ chế bảo vệ duy nhất.

## 10. JavaScript: gắn vòng đời permit vào một công việc

Một vấn đề dễ gặp là quên trả budget nếu tác vụ ném exception hoặc bị từ chối giữa chừng.

~~~javascript
async function runWithBudget(budget, reservedBytes, work) {
  const release = budget.tryReserve(reservedBytes);
  if (release === null) {
    return { accepted: false };
  }

  try {
    // work chỉ được dùng trong giới hạn đã công bố.
    const value = await work();
    return { accepted: true, value };
  } finally {
    release();
  }
}

async function exampleWork() {
  const budget = new ByteBudget(4 * 1024 * 1024);

  const outcome = await runWithBudget(
    budget,
    2 * 1024 * 1024,
    async () => {
      // Cấp phát sau khi đã reserve.
      const buffer = new Uint8Array(2 * 1024 * 1024);
      buffer[0] = 42;
      // Chỉ công bố một kết quả nhỏ, không trả chính buffer.
      return buffer[0];
    }
  );

  console.log(outcome);         // { accepted: true, value: 42 }
  console.log(budget.usedBytes); // 0
}
~~~

**Giới hạn vòng đời quan trọng:** `runWithBudget` chỉ trả permit sau khi `work` hoàn tất. Nếu `work` trả **chính buffer** cho nơi khác vẫn giữ dùng, permit sẽ bị giải phóng **quá sớm**. Khi đó phải **chuyển ownership của permit cùng buffer** hoặc chỉ trả permit sau khi consumer cuối cùng giải phóng dữ liệu.

Tương tự, nếu một Promise bị bỏ chờ nhưng tác vụ bên dưới vẫn chạy, hủy chờ **không tự hủy cấp phát**. Cần giao thức cancellation thực và bảo đảm cleanup ở mọi nhánh.

## 11. Tính trọng lượng của item: byte nào đang được giữ?

Một hệ thống có thể dùng:

~~~text
Item = {
  id: "evt-17",
  encodedBytes: Uint8Array(...),
  decodedObject: {...},
  processingColumns: ...
}
~~~

Nếu queue giữ **encodedBytes**, trọng lượng có thể là `encodedBytes.byteLength` cộng một mức metadata dự toán. Nếu đồng thời giữ **decodedObject**, chỉ tính encoded bytes là thiếu.

### Quy tắc chọn weight

1. Ghi rõ **đối tượng giữ sống** là gì: buffer payload, object graph hay cả hai.
2. Với `Uint8Array`, `byteLength` đo **phạm vi view**. Nếu nhiều view chia sẻ một `ArrayBuffer`, cộng tất cả view có thể đếm trùng backing storage.
3. Với string, `Buffer.byteLength(text, "utf8")` hoặc `TextEncoder` đo **byte UTF-8**, không phải in-memory string size.
4. Với cache giữ payload nén và đã giải nén cùng lúc, phải xét **cả hai bản**.
5. Với cấu trúc có object/shared references, estimate phải dựa trên profiler/mẫu đo; không nên tự coi `JSON.stringify(object).length` là RAM thật.
6. Nếu chỉ bảo vệ payload, đặt tên rõ `maxPayloadBytes`. Đừng gọi nó là `maxProcessMemory`.

### Cận từ các đối tượng có kích thước thay đổi

Nếu một image 1024×1024 được giải mã thành bốn byte mỗi pixel, riêng pixel buffer đã cần:

\[
1024\times1024\times4
=4{,}194{,}304\text{ byte}
=4\text{ MiB}.
\]

File ảnh nén có thể chỉ vài trăm KiB; dùng **compressed-file size** để quyết định số ảnh cùng giải mã có thể dẫn tới OOM. Một giới hạn đáng tin phải tính **kích thước sau giải mã**, bao gồm số frame/mipmap hoặc buffer phụ nếu workload cần.

## 12. Buffer pool: giảm cấp phát nhưng tránh giữ sống không giới hạn

Một buffer pool tái sử dụng những vùng nhớ đã cấp phát:

~~~text
Borrow buffer -> xử lý -> clear/reset -> return buffer
       ^                               |
       |_______________________________|
~~~

Lợi ích tiềm năng:

- Giảm số lần xin/cấp phát bộ nhớ.
- Giảm allocation rate và một phần áp lực GC/allocator.
- Tái sử dụng những kích thước thường gặp.

Nhưng **pool cũng là một cache tài nguyên** và phải có giới hạn:

| Giới hạn | Vì sao cần? |
| --- | --- |
| Max tổng byte của buffer rảnh | Không giữ nhiều vùng RAM không còn cần. |
| Max số buffer rảnh | Tránh nhiều allocation nhỏ và metadata. |
| Max kích thước buffer được trả vào pool | Một request bất thường không làm pool giữ mãi buffer khổng lồ. |
| Số borrower đồng thời | Tránh tạo buffer mới không kiểm soát khi pool hết. |
| Thời gian idle và eviction | Thu gọn pool khi nhu cầu giảm. |

Ví dụ pool chuyên dùng buffer 64 KiB có thể giới hạn 128 buffer rảnh: riêng payload tối đa khoảng 8 MiB. Nhưng nếu 200 worker đang **mượn** 200 buffer khác, tổng buffer sống còn lớn hơn. Cần tính **idle + borrowed + đang cấp phát/chuyển giao** theo ranh giới sở hữu.

### Rủi ro khi trả buffer

- Không được trả buffer vào pool khi consumer hoặc I/O vẫn giữ tham chiếu.
- Không được mượn lại một buffer đang được sử dụng.
- Với dữ liệu nhạy cảm, cần quy tắc xóa dữ liệu trước tái sử dụng phù hợp threat model.
- Buffer có thể chứa dữ liệu cũ khi tái sử dụng; phải định nghĩa phần nào đã khởi tạo hợp lệ.
- Nếu pool dùng nhiều size classes, tổng giới hạn phải tính **allocated capacity**, không chỉ số byte đang chứa dữ liệu.

**Buffer pooling không phải giải pháp mặc định**: pool giữ sống nhiều RAM để tiết kiệm CPU có thể phản tác dụng khi memory budget nhỏ.

## 13. Cache: giới hạn theo dung lượng, không chỉ TTL

Cache chủ động giữ dữ liệu sau khi công việc đã xong nhằm phục vụ lần sau. Vì vậy cache cần một **chính sách giữ và loại bỏ**:

| Cơ chế | Nó giải quyết | Điều nó không bảo đảm |
| --- | --- | --- |
| **Max entries** | Không giữ quá nhiều mục. | Mục lớn có thể vượt bộ nhớ. |
| **Max weighted bytes** | Giữ tổng trọng lượng theo budget. | Không bằng trần heap/RSS vật lý nếu weight chưa đầy đủ. |
| **LRU** | Ưu tiên giữ mục được truy cập gần đây. | Không luôn có hit rate tối ưu. |
| **LFU** | Ưu tiên giữ mục được sử dụng thường xuyên. | Cần metadata và chính sách chống dữ liệu cũ chiếm chỗ. |
| **TTL** | Mục quá hạn không còn được xem là hợp lệ/được giữ theo chính sách. | Nếu không dọn đúng lúc, TTL không phải hard memory cap. |
| **Admission policy** | Có thể từ chối một mục quá lớn hoặc ít giá trị. | Không giải quyết việc có quá nhiều mục nhỏ nếu thiếu budget. |
| **Explicit invalidation** | Bỏ dữ liệu đã lỗi thời do thay đổi nguồn. | Không tự quản lý tổng dung lượng. |

**TTL và giới hạn dung lượng là hai chiều độc lập.** Một triệu entry có TTL một giờ vẫn có thể làm hết RAM trong vài giây nếu tốc độ đưa vào quá cao. Một cache có thể cần **max bytes + max entries + TTL + eviction**, với thứ tự ưu tiên xác định.

### Cache hit rate không phải mục tiêu duy nhất

Một cache giữ 50 ảnh lớn để có thêm vài cache hit có thể làm mất RAM dành cho 1.000 request nhỏ. Cần đánh giá:

- **Byte hit rate** và **request hit rate**.
- Chi phí tính lại/miss penalty.
- Độ dài vòng đời và tần suất truy cập.
- Bộ nhớ giữ sống và áp lực GC.
- Tail latency, đặc biệt khi nhiều miss tới đồng thời.

Một mục rất lớn nhưng ít dùng có thể nên **bỏ qua admission** ngay, thay vì luôn thêm rồi phải đẩy nhiều mục nhỏ hữu ích ra.

## 14. Java: cache LRU giới hạn theo byte payload và số entry

Ví dụ sau nhắm tới Java 17 trở lên, là một lớp tự chứa có thể biên dịch. Nó lưu `byte[]` theo khóa, đặt cả `maxPayloadBytes` lẫn `maxEntries`, dùng `LinkedHashMap` theo **access order** để đẩy mục ít truy cập gần đây nhất.

~~~java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public final class PayloadCacheDemo {
    static final class BoundedCache {
        private final long maxPayloadBytes;
        private final int maxEntries;
        private long usedPayloadBytes;

        // Access-order: get thành công làm mục trở thành mới dùng.
        private final LinkedHashMap<String, byte[]> entries =
            new LinkedHashMap<>(16, 0.75f, true);

        BoundedCache(long maxPayloadBytes, int maxEntries) {
            if (maxPayloadBytes < 1 || maxEntries < 1) {
                throw new IllegalArgumentException(
                    "Giới hạn phải dương"
                );
            }
            this.maxPayloadBytes = maxPayloadBytes;
            this.maxEntries = maxEntries;
        }

        synchronized boolean put(String key, byte[] source) {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(source, "source");
            if (source.length > maxPayloadBytes) {
                return false; // Không cache entry quá lớn.
            }

            // Không để caller sửa payload sau khi cache đã nhận.
            byte[] copy = source.clone();
            byte[] previous = entries.remove(key);
            if (previous != null) {
                usedPayloadBytes -= previous.length;
            }

            // Tránh cộng tràn và bảo vệ cả hai giới hạn.
            while (!entries.isEmpty() &&
                   (entries.size() >= maxEntries ||
                    usedPayloadBytes >
                        maxPayloadBytes - copy.length)) {
                Iterator<Map.Entry<String, byte[]>> it =
                    entries.entrySet().iterator();
                Map.Entry<String, byte[]> oldest = it.next();
                usedPayloadBytes -= oldest.getValue().length;
                it.remove();
            }

            entries.put(key, copy);
            usedPayloadBytes += copy.length;
            return true;
        }

        synchronized byte[] get(String key) {
            byte[] value = entries.get(key);
            // Trả bản sao để consumer không sửa payload trong cache.
            return value == null ? null : value.clone();
        }

        synchronized long usedPayloadBytes() {
            return usedPayloadBytes;
        }

        synchronized int size() {
            return entries.size();
        }
    }

    public static void main(String[] args) {
        BoundedCache cache = new BoundedCache(10, 3);

        cache.put("A", new byte[4]);
        cache.put("B", new byte[4]);
        cache.get("A"); // A gần đây hơn B.
        cache.put("C", new byte[4]); // Đẩy B ra.

        System.out.println(cache.get("B") == null); // true
        System.out.println(cache.size());            // 2
        System.out.println(cache.usedPayloadBytes()); // 8
        System.out.println(cache.put("X", new byte[11])); // false
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac PayloadCacheDemo.java
java PayloadCacheDemo
~~~

### Những điều cần đọc đúng ở ví dụ

- `synchronized` bảo vệ map, access order và bộ đếm trong **một instance/một JVM process**. `LinkedHashMap` ở chế độ access order có thể thay đổi cấu trúc thứ tự ngay khi `get`, nên không được xem thao tác đọc là vô hại trong concurrency.
- `usedPayloadBytes` chỉ cộng **độ dài các `byte[]` cache giữ**, không gồm bộ nhớ của key `String`, entry object, map table, header/căn chỉnh, bản sao tạm do `clone` hoặc bộ nhớ runtime.
- `source.clone()` và `get().clone()` bảo vệ mutation thông qua aliasing, nhưng **có cấp phát thêm buffer tạm**; nếu cần hard limit toàn bộ RAM, phải tính cả đường copy/admission.
- Mục `source.length > maxPayloadBytes` bị từ chối mà không làm hỏng cache hiện tại.
- Nếu yêu cầu TTL, invalidation theo phiên bản hoặc giới hạn riêng mỗi tenant, phải bổ sung; ví dụ này **không** triển khai các cơ chế đó.
- Khi cache bị eviction, reference được bỏ; không có lời hứa RSS giảm tức thì vì GC và allocator có chính sách riêng.

Một cache sản xuất nên được đo trên workload thực và có metrics **entries, weighted bytes, evictions, hit/miss, load latency và allocation rate**, thay vì chỉ nhìn `cache.size()`.

## 15. Cache stampede, retry và kết quả chưa hoàn thành

Giả sử một khóa chưa có cache, 200 request cùng cần nó. Nếu tất cả cùng chạy truy vấn tốn 20 MiB buffer, cache nhỏ vẫn không ngăn được **đỉnh 200 × 20 MiB** dữ liệu trung gian.

Đây thường được gọi là **cache stampede/thundering herd**. Những chiến lược có thể hữu ích:

1. **Single-flight/in-flight deduplication theo khóa:** nhiều request chờ chung một tác vụ load.
2. **Giới hạn số load đang chạy:** dùng permit theo byte hoặc concurrency cap.
3. **Admission có ưu tiên:** không khởi tạo những load không còn phục vụ người dùng.
4. **Timeout và cancellation:** có chính sách khi loader bị treo.
5. **Phân biệt lỗi tải và cache entry hợp lệ:** không giữ lỗi vô thời hạn nếu nghiệp vụ không cho phép.
6. **TTL jitter:** tránh hàng nghìn entry hết hạn đúng cùng một thời điểm, nếu phù hợp.

**Single-flight không tự làm RAM bằng một bản** nếu mỗi waiter lại tự tạo bản copy hoặc projection lớn. Nên chia sẻ **kết quả bất biến**, nhưng cần kiểm soát quyền truy cập và thời gian sống của object chung.

Không dùng một cache entry “in progress” giữ Promise/task vô hạn: task treo có thể giữ reference và làm rò bộ nhớ. Phải cleanup entry khi thành công, thất bại hoặc timeout theo chính sách.

## 16. Dữ liệu trung gian: đừng materialize mọi bước

Một chuỗi xử lý dễ hiểu nhưng tốn bộ nhớ:

~~~text
readAll()
  -> parseAll()
  -> filter() tạo mảng mới
  -> map() tạo mảng mới
  -> sort() tạo dữ liệu/phụ trợ
  -> group() tạo Map lớn
  -> serializeAll()
~~~

Mỗi phép có thể giữ cả đầu vào và đầu ra trong một giai đoạn. Với dữ liệu lớn và nhiều request cùng lúc, peak thường đến từ **bản sao trung gian** chứ không phải dataset cuối cùng.

### Chuyển sang xử lý theo luồng khi phép toán cho phép

~~~mermaid
flowchart LR
    A["Nguồn theo chunk"] --> B["Decode + validate 1 chunk"]
    B --> C["Filter + transform"]
    C --> D["Aggregate cục bộ có giới hạn"]
    D --> E["Output / commit"]
    E -. "Release buffer, cho phép đọc tiếp" .-> A
~~~

Streaming có thể giữ ít dữ liệu cùng lúc nếu:

- Decoder hỗ trợ chunk/frame boundaries và không cần giữ toàn bộ input.
- Phép transform từng bản ghi hoặc từng batch **không phụ thuộc dữ liệu tương lai**.
- Kết quả có thể phát dần hoặc aggregate state có giới hạn.
- Có backpressure từ output đến input.
- Việc lỗi ở chunk cuối vẫn có **chính sách commit/rollback** phù hợp.

**Không phải mọi phép toán đều streaming O(1) memory.** Sort toàn cục, exact distinct cho miền khóa rất lớn, join không có index hoặc thuật toán cần nhìn mọi phần tử có thể yêu cầu lưu nhiều trạng thái, spill-to-disk hoặc thiết kế hai lượt.

## 17. Ví dụ Node.js: pipeline truyền file có backpressure

Trong Node.js, `stream.pipeline` kết nối các stream và truyền backpressure/lỗi giữa chúng. Ví dụ sau **truyền file theo luồng**, không dùng `readFile` để giữ toàn bộ file trong một `Buffer`.

~~~javascript
// Node.js, module CommonJS. Lưu ví dụ thành stream-copy.cjs.
const { createReadStream, createWriteStream } = require("node:fs");
const { pipeline } = require("node:stream/promises");

async function copyFileBounded(inputPath, outputPath) {
  await pipeline(
    createReadStream(inputPath, {
      highWaterMark: 64 * 1024
    }),
    createWriteStream(outputPath, {
      highWaterMark: 64 * 1024
    })
  );
}

async function main() {
  await copyFileBounded("input.dat", "output.dat");
  console.log("Đã hoàn tất truyền dữ liệu");
}

main().catch(error => {
  console.error("Truyền dữ liệu thất bại:", error.message);
  process.exitCode = 1;
});
~~~

### Giới hạn của minh họa stream

- `highWaterMark` là một **ngưỡng điều khiển buffering/backpressure** cho stream, **không phải hard cap byte tuyệt đối của RSS**. Chunk đầu vào và bộ nhớ của OS/runtime có thể khiến mức sử dụng thực lớn hơn một lần ngưỡng.
- Đây là **copy nhị phân**; không có JSON.parse toàn file hoặc transform tạo một mảng khổng lồ.
- Nếu thêm một transform, phải đảm bảo transform **không tự giữ mọi chunk trong mảng nội bộ** và xử lý đúng thông điệp cắt qua ranh giới chunk.
- Khi cần ghi kết quả **nguyên tử** ra một file cuối, phải có quy tắc ghi vào file tạm rồi publish/rename hoặc giao thức commit phù hợp; `pipeline` hoàn tất không tự tạo transaction đa tài nguyên.
- Với nhiều pipeline chạy song song, mỗi pipeline có buffer riêng. Cần thêm **giới hạn tổng số pipeline và byte in-flight** nếu ngân sách hệ thống nhỏ.

Streaming giải quyết **khả năng giữ dữ liệu theo từng phần**; nó không thay thế phân tích kích thước từng phần tử và các kết quả tổng hợp còn được giữ.

## 18. Sort, group và join: bộ nhớ trung gian có thể tăng theo dữ liệu

| Phép toán | Dữ liệu tạm thường phát sinh | Kỹ thuật giới hạn cần cân nhắc |
| --- | --- | --- |
| **Sort** | Buffer hoán vị, mảng phụ, danh sách references hoặc bản sao. | External sort theo run, spill-to-disk, giới hạn batch nếu bài toán cho phép. |
| **Group by** | Map từ key tới accumulator, metadata theo cardinality. | Aggregate theo key trong memory budget, partition/spill khi key quá nhiều. |
| **Join** | Hash table của một phía, kết quả ghép có thể nhiều hơn input. | Chọn build side, partition join, stream/probe, giới hạn output. |
| **Deduplicate** | Set các key đã thấy và nội dung để đối chiếu. | TTL/window nếu hợp đồng cho phép; external index hoặc storage bền vững. |
| **Top-K** | Candidate heap hoặc mảng K phần tử. | Dùng bounded heap thay vì sort toàn bộ nếu chỉ cần K. |
| **Serialization** | Chuỗi/byte buffer kết quả, đặc biệt khi build toàn bộ JSON. | Incremental encoder/chunked output với backpressure. |
| **Batch SIMD/SoA** | Các cột số sau pack, index và scatter buffer. | Reuse layout/chunk, giới hạn số batch cùng sống và copy. |

### Top-K thay cho giữ toàn bộ

Nếu cần **100 sản phẩm có điểm cao nhất trong 10 triệu sản phẩm**, một thuật toán dùng min-heap kích thước tối đa K có thể chỉ giữ `O(K)` ứng viên (ngoài dữ liệu input/iterator), thay vì sort toàn bộ dữ liệu trong RAM.

Nhưng cần chính sách **tie-break**, dữ liệu thiếu, giá trị `NaN`, khả năng giữ bản ghi đầy đủ hay chỉ ID. Nếu cần xuất tất cả dữ liệu đã sort, dùng Top-K sẽ **không tương đương yêu cầu**.

### Group-by với cardinality cao

Một hàm `Map<userId, count>` có số key tăng theo số user duy nhất. Với hàng triệu user, chỉ đếm vài byte cho `count` là thiếu vì key, map entry, hash table và object metadata có thể chiếm phần lớn memory.

Nếu kết quả phải chính xác toàn bộ, lựa chọn khả thi là **partition ra disk**, dùng cơ sở dữ liệu hoặc giới hạn một đoạn thời gian theo hợp đồng. Sampling, Bloom filter và approximate distinct **có sai số/false positives**; chỉ dùng nếu yêu cầu cho phép.

## 19. AoS/SoA/ECS: giới hạn buffer phục vụ vòng lặp nóng

Một system mô phỏng 2 triệu tác nhân có thể dùng:

~~~text
AoS:
  [{id,x,y,vx,vy,health,name,...}, ...]

SoA:
  id[], x[], y[], vx[], vy[], health[], nameRefs[]
~~~

Một vòng lặp `Movement` chỉ đọc `x/y/vx/vy` có thể hưởng lợi từ dữ liệu số liên tiếp. Nhưng nếu code **pack toàn bộ AoS sang SoA mỗi frame** rồi lại scatter về AoS, sẽ có:

- Bộ nhớ của AoS gốc.
- Cột SoA tạm.
- Chỉ mục `row → id` và có thể `id → row`.
- Buffer cập nhật/đầu ra.
- Chi phí cấp phát, copy, GC và peak khi cả hai bản cùng tồn tại.

**Một layout xử lý tốt nhưng tạo bộ đệm trung gian không giới hạn vẫn là thiết kế quản lý bộ nhớ kém.**

### Nguyên tắc giữ số bản cùng sống có giới hạn

- Dùng layout SoA/chunk làm representation chính nếu đó là nhu cầu lâu dài.
- Hoặc chuyển theo **chunk cố định**, xử lý rồi thả chunk nguồn.
- Chỉ giữ những cột cần thiết cho system, tránh copy trường lạnh.
- Ghi rõ ownership buffer và điểm áp dụng mutation.
- Khi dữ liệu được hoán vị, **ID và các cột phải cùng thay đổi**; không giữ row index cũ như ID ổn định.

### ECS và structural changes

Một ECS theo archetype/chunk có thể phân nhóm các thực thể có cùng tập component. Nhưng khi thêm/xóa component, entity có thể được di chuyển giữa chunk và phát sinh **temporary copy**, slot trống, command buffer và metadata.

Đặt giới hạn cho:

- Số chunk đang được giữ và mức lấp đầy tối thiểu tùy workload.
- Số command chờ structural change.
- Số snapshot/frame giữ đồng thời.
- Số event được xếp hàng chờ system khác.

Không compact hoặc chuyển entity đang được worker khác duyệt nếu không có hợp đồng đồng bộ. **Giới hạn bộ nhớ phải đi cùng tính đúng của vòng đời entity**.

## 20. In-place, double buffering và snapshot

Đối với phép cập nhật:

\[
x_{new}[i]=x_{old}[i]+v[i]\Delta t,
\]

có ít nhất hai chiến lược:

**Cập nhật tại chỗ:** chỉ một mảng `x[]`, mỗi phần tử được ghi sau khi tính. Dung lượng tạm có thể thấp, nhưng reader đồng thời cần quyền truy cập/snapshot rõ để không nhìn trạng thái nửa chừng.

**Double buffering:** một mảng `xOld[]` và một mảng `xNew[]`, sau khi xử lý thì công bố mảng mới. Dễ xác định phiên bản đọc, nhưng có thể **gần gấp đôi payload của cột x** đang giữ cùng lúc.

Với một triệu `float32`:

\[
B_x=1{,}000{,}000\times4=4{,}000{,}000\text{ byte}.
\]

Hai buffer x cùng kích thước cần **8.000.000 byte payload** trước khi tính metadata, allocator và các cột khác.

### Snapshot backlog

Nếu system render hoặc writer giữ snapshot cũ lâu hơn một tick, double buffering cố định hai bộ đệm **có thể không đủ**: phiên bản mới cần vùng thứ ba hoặc phải chờ reader. Một hệ versioned phải giới hạn số snapshot đang chờ hoặc dùng backpressure; không được cấp thêm phiên bản vô hạn khi consumer chậm.

**Chọn bất biến hay in-place theo hợp đồng ownership**, không theo khẩu hiệu “bất biến luôn tối ưu” hoặc “copy luôn chậm”. Trong DOP, điều quan trọng là **đọc phiên bản nào và ai được quyền ghi ở thời điểm nào**.

## 21. Chuyển quyền sở hữu và tránh sao chép vô ý

Khi chuyển dữ liệu giữa worker, process hoặc module, phải phân biệt:

1. **Copy:** cả hai bên có bản riêng; an toàn hơn với mutation nhưng tăng memory peak.
2. **Transfer/move ownership:** một bên trao quyền sở hữu buffer cho bên kia, không còn được dùng bản cũ theo hợp đồng.
3. **Shared memory:** nhiều bên thấy cùng vùng; giảm copy nhưng cần ranh giới ghi và giao thức công bố.
4. **Immutable shared view:** nhiều consumer đọc cùng snapshot; cần biết ai giữ reference và khi nào thả.

Trong JavaScript, `postMessage` có thể **structured-clone** dữ liệu hoặc transfer một `ArrayBuffer` phù hợp; buffer đã transfer có thể bị detach ở bên gửi. `SharedArrayBuffer` cần hỗ trợ môi trường và thiết kế đồng bộ phù hợp; nó không biến mọi truy cập thành atomic.

**Không gọi “zero-copy” chỉ vì API truyền một object tham chiếu**. Hãy đo số bản backing storage, bytes được copy, vòng đời và ownership thật.

### Biến cố khi buffer được giữ lâu ngoài dự kiến

Một `Uint8Array.subarray` nhỏ có thể **chia sẻ backing ArrayBuffer lớn**. Nếu giữ view 10 byte nhưng backing buffer 100 MiB vẫn reachable chỉ qua view đó, tập dữ liệu đang sống có thể vẫn giữ cả 100 MiB.

Nếu muốn giữ dài hạn một đoạn rất nhỏ, đôi khi cần **copy đoạn cần dùng sang buffer nhỏ** rồi bỏ mọi reference tới buffer lớn. Việc copy tạo chi phí ngắn hạn nhưng có thể giảm retained memory dài hạn.

## 22. Phân biệt giới hạn logic và áp lực bộ nhớ vật lý

Một cache tự đếm 100 MiB payload không đảm bảo tiến trình chỉ dùng thêm 100 MiB, vì còn có:

- Object headers, hash table, key và list metadata.
- Các bản copy tạm trong lúc `put`/`get` hoặc giải mã.
- Memory allocator và fragmentation.
- Thread stacks, JIT/code cache, native/direct memory.
- Bộ nhớ của hệ I/O, runtime, GC, queue hoặc request khác.

Để vận hành an toàn cần **hai lớp kiểm soát**:

**Lớp ứng dụng:** budget theo item/byte, cache eviction, queue backpressure, hạn chế request và kích thước input.

**Lớp triển khai:** giới hạn bộ nhớ tiến trình/container, giám sát RSS/heap/native, cảnh báo trước khi chạm cận và chính sách phục hồi khi áp lực lớn.

Không nên đợi tới khi hệ điều hành/OOM killer buộc dừng chương trình mới xử lý. Hạ cache target, giảm concurrency hoặc từ chối tải mới khi áp lực tăng là các biện pháp có thể cân nhắc; phải bảo toàn dữ liệu đã được chấp nhận theo cam kết.

## 23. JVM và Node.js: theo dõi đúng lớp bộ nhớ

| Runtime | Metric/công cụ | Diễn giải |
| --- | --- | --- |
| **JVM** | `MemoryMXBean`: heap used/committed/max | Quan sát heap do JVM quản lý; không bằng tổng resident RAM. |
| **JVM** | JFR: allocation và GC events | Đánh giá tốc độ tạo object, GC, pause và pha tăng memory. |
| **JVM** | Heap dump + dominator tree | Tìm root đang giữ object/cache/buffer khiến chúng chưa được thu hồi. |
| **JVM** | Native Memory Tracking khi khả dụng | Phân tích một số loại native memory do JVM theo dõi. |
| **Node.js** | `process.memoryUsage().heapUsed` | Vùng V8 heap đang dùng, không bao gồm đầy đủ backing stores. |
| **Node.js** | `external` và `arrayBuffers` | Theo dõi bộ nhớ gắn với V8 nhưng ở ngoài heap; `arrayBuffers` nằm trong phạm vi `external`, không cộng chồng. |
| **Cả hai** | RSS/process/container memory | Cận vận hành của toàn tiến trình, chịu tác động runtime, native, shared pages và allocator. |

### Ví dụ Node quan sát trước–sau một batch

~~~javascript
function snapshotMemory() {
  const m = process.memoryUsage();
  return {
    heapUsed: m.heapUsed,
    external: m.external,
    arrayBuffers: m.arrayBuffers,
    rss: m.rss
  };
}

console.log("before", snapshotMemory());
const chunk = new Uint8Array(4 * 1024 * 1024);
chunk[0] = 1; // Chạm dữ liệu.
console.log("payload bytes", chunk.byteLength);
console.log("after", snapshotMemory());
~~~

Các số `heapUsed`, `external` và `rss` là **quan sát tại hai thời điểm**. Chênh lệch không nhất thiết bằng 4 MiB vì GC, allocator, page residency và các cấp phát khác; bản thân `chunk` cũng cần có vòng đời giữ sống để phép đo có ý nghĩa.

### Các metric ứng dụng nên có

~~~text
cache_entries
cache_weighted_bytes
cache_evictions_total
cache_hits_total / misses_total
queue_items / queue_payload_bytes
inflight_reservations_bytes
input_rejected_oversize_total
admission_rejected_capacity_total
buffer_pool_idle_bytes / borrowed_bytes
processing_peak_bytes_estimate
worker_active / waiting_tasks
request_latency_p50 / p95 / p99
~~~

Tên metric là ví dụ; cấu hình thật cần chọn label cardinality có kiểm soát. Không đưa `entityId` hoặc `userId` làm nhãn metric cho hàng triệu giá trị nếu không có ngân sách riêng cho chính hệ thống telemetry.

## 24. Kịch bản: 20.000 request cùng truy cập cache

Giả sử một API nhận ảnh đã nén từ người dùng, giải mã để tạo thumbnail, rồi cache ảnh kết quả. Các lớp dữ liệu:

~~~text
Request bytes → decoder → pixel buffer → resized buffer
                                      ↓
                                 output image bytes
                                      ↓
                                 result cache
~~~

**Thiết kế rủi ro:**

- Chỉ giới hạn 20.000 request chờ.
- Dùng kích thước file nén làm cận RAM.
- Mỗi request giữ ảnh giải mã nguyên kích thước đến khi response hoàn tất.
- Cache không giới hạn tổng bytes vì chỉ có TTL.
- Khi cache miss cùng key, mỗi request lại giải mã.

**Thiết kế có kiểm soát:**

1. Giới hạn **kích thước input** trước khi nhận hết dữ liệu.
2. Kiểm tra metadata ảnh và **kích thước pixel sau giải mã**, có chính sách với dữ liệu giả/malicious.
3. Dùng **permit theo peak ước lượng** trước khi giải mã, giới hạn số decoder song song.
4. Giữ mỗi bước xử lý ở **buffer/chunk cần thiết**, trả về pool hoặc giải phóng đúng vòng đời.
5. Dùng single-flight hoặc cơ chế chia sẻ tính toán hợp lệ cho cache miss trùng key.
6. Chỉ cache kết quả theo **weighted byte budget** và có eviction.
7. Gắn backpressure với queue và upstream; từ chối khi quá tải thay vì chờ vô hạn.
8. Đo **RSS peak, external/native bytes, GC, miss latency và p99** trong load test.

Đây là một **quy trình thiết kế**, không phải bảo đảm một loại decoder cụ thể hỗ trợ streaming. Một số codec phải tạo buffer lớn; nếu không giữ được trong ngân sách, cần từ chối input hoặc chuyển công việc sang tầng xử lý khác.

## 25. Kịch bản: ECS và xử lý theo lô có quá nhiều snapshot

Một hệ mô phỏng có một triệu entity với cột `Position`, `Velocity` và `Health`. Mỗi tick:

1. Đọc trạng thái hiện tại.
2. Tính bước tiếp theo thành buffer mới.
3. Gửi snapshot cho render và network.
4. Tạo command buffer chứa những thay đổi cấu trúc.

Nếu renderer chậm một vài frame và network writer đang bận, các snapshot có thể tích tụ.

### Giới hạn cần đặt

- **Số snapshot đang giữ:** ví dụ hai hoặc ba frame theo chính sách, không giữ vô hạn.
- **Tổng byte snapshot:** tính cột đã copy và metadata; nếu mỗi snapshot chứa nhiều cột, count-only cap có thể thiếu.
- **Command buffer:** giới hạn số lệnh hoặc byte trước điểm flush, có chính sách khi số lệnh vượt dự kiến.
- **Version/ownership:** snapshot nào còn hợp lệ cho reader, khi nào được tái sử dụng vùng nhớ.
- **Cơ chế quá tải:** renderer có thể bỏ frame hiển thị cũ nếu hợp đồng cho phép, nhưng không được tự bỏ command giao dịch quan trọng.

Đối với network state, đôi khi chỉ cần gửi **delta hoặc projection các trường đã thay đổi**, không cần copy toàn world. Tuy nhiên delta cần version, chính sách xử lý mất gói và khả năng tái đồng bộ; không được giảm RAM bằng cách làm dữ liệu bên nhận không thể khôi phục tính đúng.

Đây là lý do **batching, SoA và ECS phải đi cùng memory budget**. Một layout tối ưu locality không hữu ích nếu có mười bản sao layout đang chờ consumer.

## 26. Lỗi, cancellation và xử lý partial results

Khi bộ nhớ bị giới hạn, chính sách lỗi trở thành một phần hợp đồng:

| Tình huống | Câu hỏi cần trả lời |
| --- | --- |
| Item lớn hơn max item size | Từ chối trước khi đọc hết hay xử lý theo stream? |
| Queue đầy | Producer chờ bao lâu, có deadline không? |
| Cache load thất bại | Giải phóng permit/buffer và xóa in-flight entry thế nào? |
| Consumer bị hủy | Ai có quyền trả buffer, có tác vụ nền vẫn giữ reference không? |
| Batch xử lý được 90/100 phần tử | Có thể công bố partial results hay phải rollback/tái xử lý? |
| Retry task | Có thể gây side effect lặp không; idempotency key ở đâu? |
| Process restart | Dữ liệu đã accept nhưng còn trong RAM queue có mất không? |
| Quá tải kéo dài | Backpressure upstream, retry-after hay chuyển sang disk? |

**Không nhầm in-memory queue với durable queue.** Khi tiến trình chết, các item chỉ nằm trong RAM thường bị mất. Nếu hệ đã cam kết “đã nhận sẽ xử lý”, cần acknowledgment/ghi bền vững theo giao thức phù hợp; đặt cap queue không tự tạo độ bền.

### Release trong mọi đường thoát

Tư duy có ích cho mọi ngôn ngữ:

~~~text
admit/reserve
try:
    create or borrow buffer
    process under ownership
    commit or publish result
finally:
    release owned resources when nobody else needs them
~~~

Nhưng với ownership được chuyển sang consumer, **người đang sở hữu cuối cùng** mới có quyền release. Một `finally` vô điều kiện có thể sai nếu buffer được trả ra và consumer vẫn dùng; cần biểu diễn ownership rõ trong API.

## 27. Kiểm thử bất biến ngân sách và vòng đời

| Bất biến | Ca kiểm thử |
| --- | --- |
| `0 <= usedBytes <= limitBytes` | Reserve sát cận, vượt 1 byte, release toàn bộ. |
| Không đếm trùng entry | Thay cache item cùng key có size khác. |
| Không giải phóng hai lần | Gọi release hai lần phải bị từ chối/được xử lý theo API. |
| Không mất dữ liệu khi queue full ngoài chính sách | Producer được pause/reject rõ và không ghi nhận accept giả. |
| Byte cap và item cap đều đúng | Nhiều item nhỏ, một item quá lớn, item rỗng. |
| Buffer không bị mutate bởi caller sau cache put | Sửa source sau khi put, get vẫn đúng. |
| Cache eviction giải phóng counter | Truy cập A rồi thêm C, kiểm tra entry LRU bị loại. |
| Kết quả được công bố sau khi commit | Lỗi ở chunk cuối không để trạng thái public nửa vời nếu hợp đồng yêu cầu nguyên tử. |
| Không giữ tài nguyên sau cancellation | Timeout, exception, client disconnect, worker crash. |
| Consumer không dùng buffer sau release/transfer | Test lifecycle và dữ liệu bị tái sử dụng. |
| Thứ tự ID/version giữ đúng | Scatter từ batch, frame/snapshot chậm, retry. |
| Không có data race trong counter phân tán | Concurrent reservations/release theo giao thức đồng bộ. |

### Một số kiểm thử cho `ByteBudget`

Đặt đoạn sau sau phần định nghĩa class JavaScript:

~~~javascript
function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const testBudget = new ByteBudget(10);
const releaseSix = testBudget.tryReserve(6);
const releaseFour = testBudget.tryReserve(4);

assert(releaseSix !== null, "6 byte phải được nhận");
assert(releaseFour !== null, "4 byte phải được nhận");
assert(testBudget.usedBytes === 10, "Phải đầy 10 byte");
assert(testBudget.tryReserve(1) === null, "Không được vượt cap");

releaseSix();
assert(testBudget.availableBytes === 6, "Release sai");
releaseFour();
assert(testBudget.usedBytes === 0, "Chưa trả hết byte");

let doubleReleaseRejected = false;
try { releaseFour(); } catch { doubleReleaseRejected = true; }
assert(doubleReleaseRejected, "Phải phát hiện double release");
~~~

Các phép thử trên kiểm tra **bộ đếm logical reservations**; cần thêm kiểm thử tích hợp với queue/cache và mô phỏng nguồn dữ liệu lớn để xác minh byte estimation, peak RSS và đường cancellation.

### Property-based testing hữu ích ở đâu?

Tạo ngẫu nhiên chuỗi thao tác:

~~~text
reserve(5), reserve(3), reject(huge), release(5),
reserve(2), release(3), release(2), ...
~~~

Sau mỗi bước, so counter với một mô hình tham chiếu. Với cache, kiểm tra `sum(entryWeight) == usedBytes`, `entryCount <= maxEntries`, `usedBytes <= maxBytes`. Với buffer pool, bảo đảm buffer không được cấp cho hai borrower cùng lúc.

Đừng chỉ test khi **mọi tác vụ thành công**; memory leak/over-retention thường xuất hiện trong retry, timeout hoặc lỗi một phần.

## 28. Benchmark: bớt bộ nhớ chưa chắc hệ nhanh hơn

Một biện pháp giảm RAM có thể đổi sang:

- Tốn thêm CPU để decode/decompress.
- Tăng thao tác I/O vì cache miss hoặc spill ra disk.
- Tăng thời gian đợi vì concurrency cap.
- Tăng thời gian copy nếu tránh giữ buffer chia sẻ.
- Làm giảm locality nếu chia batch quá nhỏ.
- Tăng chi phí locking/coordination của một budget manager chung.

### Bộ chỉ số nên đo theo cùng workload

| Chỉ số | Giải thích |
| --- | --- |
| Peak RSS và container memory | Có giảm rủi ro chạm giới hạn tiến trình không? |
| Heap used/retained, external/native | Bộ nhớ đang nằm ở đâu và còn sống vì sao? |
| Cache weighted bytes và hit/miss | Bớt memory gây bao nhiêu cache miss? |
| Queue depth/queue bytes | Có tránh backlog tích tụ không? |
| In-flight bytes và active count | Mức chồng lấp đang gây memory peak thế nào? |
| Allocation rate và GC pause | Buffer reuse/streaming có thực sự giảm cấp phát? |
| Throughput và latency p50/p95/p99 | Backpressure có bảo vệ tài nguyên nhưng gây nghẽn không? |
| Rejection, timeout, retry, drop | Có tác dụng phụ về tính đúng hoặc chất lượng dịch vụ? |
| Copy/pack/scatter bytes | DOP layout có làm phát sinh thêm intermediate memory? |

### Các kịch bản stress

1. **Nhiều item nhỏ:** kiểm tra overhead theo entry count.
2. **Một item cực lớn:** xác nhận oversize bị từ chối hoặc xử lý theo stream trước khi cấp phát.
3. **Phân bố đuôi dài:** p99 kích thước item lớn hơn nhiều trung bình.
4. **Producer nhanh hơn consumer:** queue không tăng vô hạn; upstream nhận backpressure.
5. **Cache miss burst cùng key:** không sinh hàng trăm bản load giống nhau.
6. **Slow downstream:** output buffer/snapshot không tích lũy không hạn chế.
7. **Lỗi và cancellation:** permit, reference và pooled buffer được release đúng.
8. **Chuyển layout hai chiều:** đo peak khi AoS và SoA cùng sống.
9. **Tải ổn định lâu dài:** quan sát retained size, fragmentation, pool và cache.
10. **Restart/recovery:** kiểm tra dữ liệu đã accept không bị mất ngoài chính sách.

Khi đo, phải ghi rõ hệ điều hành, JDK/Node, GC, heap limit, CPU, kích thước payload, codec và giới hạn concurrency. Đừng lấy một con số benchmark không cùng workload để hứa giảm RAM/tăng tốc.

## 29. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Hướng khắc phục |
| --- | --- | --- |
| Chỉ giới hạn `queue.length` | Một vài payload lớn vẫn vượt RAM. | Giới hạn tổng weighted bytes và max item size. |
| Chỉ giới hạn worker đang chạy | Task chờ và kết quả chưa tiêu thụ vẫn tích tụ. | Bounded queue + active/results budget. |
| Xin permit sau khi đã decode | Đỉnh bộ nhớ đã xuất hiện trước khi kiểm tra. | Admission trước allocation lớn; ước lượng decoded size. |
| Coi TTL là hard cap | Entry chưa hết hạn có thể tăng rất nhanh. | Max bytes/entries cùng eviction. |
| Coi cache byteLength là RSS | Bỏ overhead và bản sao tạm. | Đặt tên metric đúng, đo heap/native/RSS. |
| Giữ pool không giới hạn | Tiết kiệm allocation nhưng retained memory tăng mãi. | Max idle bytes, max buffer size và eviction. |
| Trả buffer quá sớm | Consumer đọc dữ liệu đã được tái sử dụng. | Ownership rõ, release khi consumer cuối hoàn tất. |
| Quên release trong nhánh lỗi | Counter không giảm, queue không bao giờ có chỗ. | `finally`/RAII và test cancellation. |
| Giải phóng hai lần | Counter âm hoặc cho phép cấp vượt budget. | Token/permit chỉ release một lần. |
| Cache key quá dài hoặc số lượng keys quá nhiều | Metadata/key memory vượt dự toán payload. | Count cap, estimate metadata và profiling. |
| `get()` trả mảng mutable nội bộ | Caller sửa cache hoặc data race. | Defensive copy, immutable view có ownership hoặc API đọc riêng. |
| Coi streaming là luôn O(1) memory | Group/sort/decoder có thể giữ toàn input. | Xem state/algorithm, spill và cardinality. |
| Xây thêm snapshot khi consumer chưa xong | Peak tăng theo số phiên bản chờ. | Snapshot cap, version, backpressure. |
| Chỉ đo sau GC/steady-state | Bỏ qua peak lúc parse/pack/merge. | Memory timeline và stress concurrency. |
| Drop dữ liệu khi queue đầy mà không báo | Mất event/vi phạm cam kết xử lý. | Chỉ drop theo hợp đồng, retry/backpressure/durable queue. |
| Chuyển SoA khiến ID lệch hàng | Kết quả sai dù byte thấp hơn. | Đồng bộ các cột, giữ ID và property tests. |
| Tối ưu cache mà không theo dõi p99 | Hit rate cao hơn nhưng request đợi lâu hơn. | Đo end-to-end và error/rejection rate. |

## 30. Bài tập vận dụng

### Bài tập 1 — Queue count cap hay byte cap?

Một queue được giới hạn 500 item. 490 item nhỏ 1 KiB và 10 item lớn 3 MiB. Tính payload hiện tại.

**Đáp án:**

\[
490\times 1\text{ KiB} + 10\times3\text{ MiB}
=490\text{ KiB}+30\text{ MiB}
\approx30.48\text{ MiB}.
\]

Nếu cả 500 item đều 3 MiB, payload có thể tới 1.500 MiB. **Count cap không bảo vệ ngân sách byte**.

### Bài tập 2 — Giới hạn request đồng thời

Budget buffer in-flight là 160 MiB, mỗi request được phép giữ tối đa 6 MiB trong pha xử lý. Hỏi tối đa bao nhiêu request có thể cùng xin trọn 6 MiB?

**Đáp án:** `floor(160/6)=26`. Nếu request có kích thước khác nhau, weighted permits có thể dùng RAM hiệu quả hơn một giới hạn count cố định.

### Bài tập 3 — TTL có thay cap không?

Cache có TTL 30 phút, nhận 50.000 kết quả/giây, mỗi kết quả payload 2 KiB. Bỏ qua eviction và overhead, nếu giữ đủ 30 phút thì payload lý thuyết bao nhiêu?

**Lời giải:** `50.000 × 1.800 = 90.000.000` entry; nhân `2.048` byte được `184.320.000.000` byte, khoảng **171,7 GiB**. TTL không thay thế max entries hoặc max weighted bytes. Đây là mô hình nếu mọi entry được giữ suốt TTL và không trùng key.

### Bài tập 4 — Image được nén nhỏ

Một file ảnh 300 KiB giải mã ra buffer RGBA 4096×4096. Tính riêng byte pixel và giải thích vì sao không thể cấp permit 300 KiB.

**Đáp án:** `4096 × 4096 × 4 = 67.108.864 byte = 64 MiB`, chưa tính ảnh nguồn, buffer resize, decoder và output. Permit cần dựa trên **peak giải mã/xử lý**, không chỉ compressed input.

### Bài tập 5 — Release quá sớm

Một hàm xin permit 4 MiB, tạo `Uint8Array`, trả array cho caller rồi gọi `release()` trong `finally`. Caller còn giữ array 10 phút.

**Câu hỏi:** Bất biến nào bị phá?

**Định hướng:** Counter cho rằng 4 MiB đã được giải phóng trong khi buffer còn sống. Cần chuyển permit cùng ownership hoặc cung cấp wrapper có `close/release` ở nơi consumer cuối cùng kết thúc.

### Bài tập 6 — Cache LRU

Cache chứa A(4 KiB), B(3 KiB), C(3 KiB), giới hạn 10 KiB. Sau khi đọc A, thêm D(5 KiB). Nếu dùng LRU với mục mới thêm là gần đây nhất, cần loại những mục nào để đủ chỗ?

**Đáp án:** Sau khi đọc A, thứ tự từ ít dùng nhất là B, C, A. Thêm D cần giải phóng 5 KiB: loại B(3 KiB), rồi C(3 KiB). Giữ A(4 KiB) và D(5 KiB), tổng 9 KiB.

### Bài tập 7 — Streaming có đủ không?

Một pipeline đọc file theo chunk 64 KiB nhưng lưu tất cả bản ghi vào `Map<userId, List<Event>>` cho đến cuối file. Có thể khẳng định dùng O(64 KiB) bộ nhớ không?

**Đáp án:** Không. Reader có buffer nhỏ nhưng aggregation map/list vẫn tăng theo số khóa và sự kiện. Cần phân tích **state của thuật toán** và có chiến lược partition/spill hoặc window nếu yêu cầu cho phép.

### Bài tập 8 — Peak trong chuyển layout

Lúc chuyển AoS sang SoA, hệ đồng thời giữ 100 MiB AoS, 40 MiB cột mới, 12 MiB index và 20 MiB input buffer, các khoản giả định độc lập. Tổng payload/ước lượng trung gian cùng sống là bao nhiêu?

**Đáp án:** `100+40+12+20 = 172 MiB`. Đây chưa phải toàn bộ RSS; metadata, runtime và allocator còn chiếm bộ nhớ.

### Bài tập 9 — Backpressure và backlog

Producer tạo 1.200 event/giây, consumer xử lý 1.000 event/giây. Nếu không có backpressure, sau 5 phút backlog tăng khoảng bao nhiêu event?

**Đáp án:** `(1200-1000)×300 = 60.000` event. Nếu mỗi event trung bình 4 KiB, chỉ payload tăng khoảng **234,4 MiB**; phân bố độ dài và metadata có thể làm RAM thực lớn hơn.

### Bài tập 10 — Kiểm thử ngân sách

Viết thêm test cho `ByteBudget` và `BoundedCache`:

- Reserve đúng limit, quá limit một byte, bytes âm và 0.
- Gọi release hai lần và kiểm tra counter không âm.
- Thay cache entry cùng key bằng payload nhỏ/lớn hơn.
- Thêm một entry lớn hơn budget; cache cũ không bị thay đổi.
- Dữ liệu đầu vào mutable sau `put` và giá trị trả về từ `get`.
- Dùng hai thread gọi `put/get` trên cùng cache Java; kiểm tra tổng count và byte không vượt giới hạn.

*Định hướng:* Kiểm thử **bất biến sau từng thao tác**, không chỉ giá trị trả về. Kiểm tra cả cấp phát tạm và thực tế memory trong kiểm thử tích hợp.

### Bài tập 11 — Tối ưu có đáng không?

Một buffer pool giảm allocation rate 50% nhưng giữ thêm 300 MiB idle buffers và khiến RSS vượt giới hạn container trong lúc peak load.

**Câu hỏi:** Nên giữ pool nguyên trạng không?

**Định hướng:** Không. Cần đánh giá lại max idle bytes, eviction, size classes và mức mượn đồng thời. Việc giảm cấp phát không có ý nghĩa nếu tăng rủi ro OOM; đo cả latency và RSS sau điều chỉnh.

### Bài tập 12 — Giữ dữ liệu quan trọng

Một queue telemetry cho phép sampling và một queue thanh toán yêu cầu xử lý không mất dữ liệu sau khi acknowledgment. Khi đầy, có thể áp dụng cùng chính sách drop-oldest không?

**Đáp án:** Không. Telemetry có thể drop/sampling nếu hợp đồng cho phép; thanh toán cần giao thức durable acknowledgment, backpressure/retry/idempotency và chính sách xử lý lỗi phù hợp. **Memory cap không cho phép tự ý thay đổi cam kết dữ liệu**.

## 31. Checklist thiết kế và vận hành

Trước khi đưa một buffer/cache/pipeline vào production, hãy kiểm tra:

1. **Cận của cái gì?** Payload byte, allocated capacity, retained heap, off-heap hay RSS?
2. **Đã tính mọi bản cùng sống?** Encoded, decoded, domain, batch, output, cache và retry?
3. **Max item size có rõ không?** Oversize bị phát hiện trước khi cấp phát lớn?
4. **Có cả byte cap và count cap?** Với item độ dài biến thiên, chỉ cap theo số lượng thường thiếu.
5. **Có hard cap và watermark?** Queue đầy sẽ làm gì; resume khi nào?
6. **Backpressure có đi tới nguồn không?** Hay worker pool có giới hạn nhưng backlog vẫn vô hạn?
7. **Ai đang sở hữu buffer?** Copy, transfer, shared hay borrowed; ai trả và khi nào?
8. **Cache có eviction/admission?** TTL có đi kèm weighted limit và count limit chưa?
9. **Có kiểm soát kết quả đang chờ không?** Cache miss burst, slow consumer và snapshot backlog?
10. **Dữ liệu trung gian có thể streaming không?** Sort/join/group state có giới hạn thật không?
11. **Giới hạn có bảo vệ tính đúng không?** Retry, idempotency, transaction và không mất dữ liệu ngoài chính sách?
12. **Đã đo toàn tiến trình chưa?** Heap, RSS, external/native, GC, peak và memory timeline?
13. **Đã kiểm thử đường lỗi?** Cancellation, exception, double release, worker crash và buffer retained?
14. **Đã cân bằng chi phí?** CPU, disk I/O, hit rate, p95/p99, throughput và complexity sau khi giảm RAM?

Một hệ thống đáng tin cậy không chỉ “đủ RAM trong benchmark bình thường”; nó phải có **hành vi dự đoán được khi data size, traffic hoặc downstream latency vượt mức dự kiến**.

## 32. Tổng kết

- **Buffer, cache và dữ liệu trung gian đều cần giới hạn theo vòng đời**, không chỉ đếm record hoặc task.
- **Giới hạn byte và số phần tử bổ sung nhau.** Cần định nghĩa trọng lượng rõ, max item size, hard/soft cap và chính sách khi đầy.
- **Admission trước allocation và backpressure đến upstream** quan trọng hơn kiểm tra RAM sau khi đã giữ dữ liệu. Bounded workers không thay thế bounded backlog.
- **Cache cần size-aware eviction và admission.** TTL hoặc LRU một mình không bảo đảm hard memory cap; cache hit rate phải được đánh đổi với RAM, GC và latency.
- **Streaming, batch theo chunk và spill-to-disk** có thể giảm dữ liệu cùng sống, nhưng những phép sort/join/group vẫn có yêu cầu trạng thái riêng.
- **Ownership quyết định thời điểm release.** Buffer truyền cho consumer, shared view và snapshot có thể giữ sống vùng dữ liệu dài hơn phạm vi của hàm tạo ra nó.
- **AoS/SoA, ECS, pooling và double buffering** tạo lợi ích về locality, batching hoặc an toàn phiên bản, nhưng cũng có chi phí intermediate buffers và memory peak.
- **Đo đúng lớp và đo peak:** logical budget không đồng nghĩa RSS; theo dõi heap, native/external, allocation rate, queue bytes và end-to-end latency.
- **Tính đúng không được hy sinh để giảm RAM:** giữ ID, version, thứ tự, dữ liệu đã accept, quyền cập nhật và chính sách retry/commit.

**Câu hỏi chốt:** Với một hệ nhận dữ liệu nhanh hơn khả năng tiêu thụ, bạn có thể chỉ rõ **bao nhiêu byte được phép tồn tại ở từng buffer/cache/batch, ai sở hữu chúng, khi đầy phải chờ hay từ chối, khi nào được release, và bằng phép đo nào xác nhận peak thực sự nằm trong ngân sách** hay không?
