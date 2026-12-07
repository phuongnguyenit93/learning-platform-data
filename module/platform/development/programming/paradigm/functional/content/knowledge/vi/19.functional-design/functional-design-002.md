# Thiết kế ca sử dụng như chuỗi dữ liệu vào, quyết định và kết quả

Một ca sử dụng (*use case*) thường được mô tả như một loạt động từ: “nhận yêu cầu”, “đọc dữ liệu”, “kiểm tra”, “lưu”, “trả phản hồi”. Cách kể đó hữu ích, nhưng khi đưa tất cả vào một hàm lớn, **quyết định nghiệp vụ** dễ bị trộn lẫn với HTTP, cơ sở dữ liệu, đồng hồ hệ thống và các tác dụng phụ khác. Khi ấy việc kiểm thử quy tắc trở nên khó khăn, mã phụ thuộc hạ tầng và cùng một quyết định có thể bị viết lại ở nhiều nơi.

Trong tư duy **FUNCTIONAL_PROGRAMMING**, một cách tiếp cận là xem ca sử dụng như một **chuỗi biến đổi có ranh giới rõ**:

**Dữ liệu đầu vào → dữ kiện cần thiết → quyết định thuần khiết → yêu cầu thực hiện hiệu ứng → kết quả thực tế**.

Chúng ta không giả vờ rằng ứng dụng có thể vận hành hoàn toàn không có tác dụng phụ: nhận yêu cầu, đọc cơ sở dữ liệu và ghi thay đổi đều là công việc thực. Mục tiêu là **đẩy những quyết định có thể tính thuần khiết vào phần lõi**, để lớp bên ngoài chịu trách nhiệm tương tác với thế giới và chuyển kết quả thực thi thành phản hồi phù hợp.

Bài học trong chương **Thiết kế bằng hàm** sẽ làm rõ cách phân tích một ca sử dụng, cách thiết kế hàm và kiểu dữ liệu, sự khác biệt giữa “kế hoạch hợp lệ” với “thao tác đã thành công”, và cách kiểm soát các đánh đổi liên quan đến tính bất biến, trạng thái, lỗi và đồng thời.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tách một ca sử dụng thành **đầu vào**, **dữ kiện**, **quyết định**, **lệnh/ý định**, **hiệu ứng** và **kết quả** mà không đánh đồng các bước.
2. Xác định đâu là hàm thuần khiết và đâu là cổng I/O; truyền dữ liệu cần thiết qua đối số thay vì đọc trạng thái ẩn trong thân hàm.
3. Mô hình hóa kết quả bằng kiểu dữ liệu phân biệt nhánh (*discriminated union*), tránh `boolean` hoặc `null` mơ hồ.
4. Viết một hàm ra quyết định độc lập hạ tầng trong TypeScript, kèm kiểm thử tình huống biên.
5. Tổ chức lớp điều phối để đọc dữ kiện, gọi hàm quyết định và thực thi thao tác ghi có kiểm soát.
6. Giải thích vì sao **quyết định hợp lệ trên một bản chụp trạng thái** chưa bảo đảm ghi dữ liệu thành công khi có yêu cầu đồng thời.
7. Áp dụng các ý tưởng về hàm bậc cao, `Result`, hợp thành hàm, bất biến và phân tách tác dụng phụ mà không biến cấu trúc thành trừu tượng hóa quá mức.

## 1. Đổi góc nhìn: ca sử dụng không chỉ là chuỗi lệnh

Xét yêu cầu: “Người dùng đặt trước một số chỗ cho sự kiện”. Một mô tả kiểu mệnh lệnh có thể là:

```text
Nhận yêu cầu
  -> tìm sự kiện
  -> kiểm tra số chỗ
  -> tính tiền
  -> trừ số chỗ còn lại
  -> ghi phiếu đặt
  -> trả kết quả
```

Mô tả này chưa cho biết **quy tắc nào là quyết định thuần khiết** và **bước nào thực sự tạo hiệu ứng**. Ta diễn đạt lại:

```text
Request chưa tin cậy
       |
       v
Decode + kiểm tra định dạng      (dữ liệu -> Result)
       |
       v
Input hợp lệ
       |
       v
Đọc EventSnapshot               (I/O)
       |
       v
decide(input, snapshot, policy)  (pure function)
       |
       +---- Rejected(reason) ---> Outcome bị từ chối
       |
       v
Plan(command)                   (chỉ là dữ liệu)
       |
       v
commitAtomically(command)       (I/O, có thể lỗi/xung đột)
       |
       v
Outcome thực tế
       |
       v
Chuyển thành HTTP/UI response    (biểu diễn kết quả)
```

Sơ đồ này phân biệt hai ranh giới cần thiết:

- **Decision / Plan:** “Nếu những dữ kiện hiện tại đúng, ta nên làm gì?”. Đây có thể là một hàm thuần khiết có kết quả ổn định cho cùng đầu vào.
- **Commit / Outcome:** “Hệ thống thật sự đã làm được gì?”. Điều này phụ thuộc hạ tầng, trạng thái hiện tại và các thao tác khác có thể đang diễn ra.

Không nên gọi một `Plan` là “đặt chỗ thành công” trước khi cơ sở dữ liệu xác nhận thao tác ghi. Đây là một lỗi thiết kế nghiêm trọng khi biến chuỗi dữ liệu thành lời hứa nghiệp vụ quá sớm.

Sơ đồ mô tả **yêu cầu mới**. Với yêu cầu gửi lại cùng khóa idempotency, lớp điều phối còn cần một nhánh kiểm tra **bản ghi đã lưu** trước khi ra quyết định mới trên snapshot hiện tại; ví dụ hoàn chỉnh ở mục 8 xử lý nhánh này.

## 2. Phân loại các bước trước khi viết mã

Với mỗi bước trong ca sử dụng, hãy đặt câu hỏi “Nếu cho cùng dữ liệu đầu vào, bước này có thể tính được **mà không hỏi thế giới bên ngoài** không?”.

| Bước | Dữ liệu vào / dữ liệu ra | Bản chất |
| --- | --- | --- |
| Parse số lượng từ request | `unknown → Result<Error, Quantity>` | Thuần khiết nếu không đọc môi trường |
| Tra cứu sự kiện | `eventId → Promise<EventSnapshot>` | I/O |
| Kiểm tra còn đủ chỗ | `(quantity, snapshot) → Decision` | Thuần khiết |
| Tính tổng tiền | `(quantity, priceCents) → Result<Error, cents>` | Thuần khiết, cần kiểm tra tràn |
| Tạo ý định giữ chỗ | `facts → ReservationCommand` | Thuần khiết |
| Giữ chỗ và lưu bản ghi | `command → Promise<SaveResult>` | I/O, cần tính nguyên tử |
| Chuyển mã lỗi thành thông báo | `Outcome → ViewModel` | Thuần khiết nếu chỉ tạo dữ liệu |
| Gửi email, ghi log, cập nhật UI | `data → effect` | Tác dụng phụ |

**Đầu vào không chỉ là request.** Một hàm ra quyết định còn cần *facts* (dữ kiện từ hệ thống) và *policy* (quy tắc cấu hình). Nếu giấu những phụ thuộc này trong hàm, ví dụ gọi trực tiếp repository hoặc `Date.now()`, phép tính khó lặp lại trong kiểm thử.

Cách tách theo **functional core, imperative shell** thường hữu ích:

- **Functional core:** hàm thuần khiết, dữ liệu bất biến, quy tắc nghiệp vụ, biến đổi kết quả.
- **Imperative shell:** đọc/ghi hạ tầng, kiểm soát thứ tự hiệu ứng, transaction, retry, logging, thông báo.

Đây là cách tổ chức trách nhiệm, không phải yêu cầu xóa mọi câu lệnh `if` hoặc vòng `for` khỏi phần lõi. Một hàm có thể dùng mutation **hoàn toàn cục bộ** để tính toán hiệu quả mà vẫn có hành vi thuần khiết quan sát được.

## 3. Thiết kế hợp đồng trước khi thiết kế thuật toán

Ví dụ xuyên suốt: **giữ chỗ sự kiện**. Người dùng gửi mã yêu cầu, mã sự kiện và số vé. Hệ thống có một bản chụp sự kiện chứa số chỗ còn lại, giá vé và phiên bản dữ liệu.

### 3.1. Đầu vào từ bên ngoài và đầu vào đã xác thực

Đầu vào HTTP, message queue hay CLI là dữ liệu **chưa đáng tin**, ngay cả khi phía giao diện đã kiểm tra:

```ts
type ReservationInput = Readonly<{
  requestId: string;
  eventId: string;
  quantity: number;
}>;

type Policy = Readonly<{
  maxTicketsPerRequest: number;
}>;

type RequestProblem = 'INVALID_REQUEST' | 'TOO_MANY_TICKETS';

type Result<E, A> =
  | Readonly<{ tag: 'ok'; value: A }>
  | Readonly<{ tag: 'err'; error: E }>;

const ok = <E, A>(value: A): Result<E, A> => ({
  tag: 'ok',
  value,
});

const err = <E, A>(error: E): Result<E, A> => ({
  tag: 'err',
  error,
});
```

Hàm *decode* tạo hợp đồng dữ liệu rõ ràng:

```ts
function decodeReservation(
  raw: unknown,
  policy: Policy,
): Result<RequestProblem, ReservationInput> {
  if (typeof raw !== 'object' || raw === null) {
    return err<RequestProblem, ReservationInput>('INVALID_REQUEST');
  }

  const data = raw as Record<string, unknown>;
  const { requestId, eventId, quantity } = data;

  if (
    typeof requestId !== 'string' ||
    requestId.trim().length === 0 ||
    typeof eventId !== 'string' ||
    eventId.trim().length === 0 ||
    typeof quantity !== 'number' ||
    !Number.isSafeInteger(quantity) ||
    quantity < 1
  ) {
    return err<RequestProblem, ReservationInput>('INVALID_REQUEST');
  }

  if (quantity > policy.maxTicketsPerRequest) {
    return err<RequestProblem, ReservationInput>('TOO_MANY_TICKETS');
  }

  return ok<RequestProblem, ReservationInput>({
    requestId,
    eventId,
    quantity,
  });
}
```

Điều kiện tiên quyết: `policy.maxTicketsPerRequest` đã được kiểm tra tại lúc khởi động ứng dụng, là **số nguyên an toàn dương**. Nếu cấu hình không hợp lệ, đó là lỗi cấu hình hệ thống; không nên mặc nhiên coi là lỗi người dùng.

Ta dùng `unknown` thay vì khẳng định body HTTP chắc chắn có kiểu `ReservationInput`. Ép kiểu `as ReservationInput` không kiểm tra dữ liệu lúc chạy, và có thể để lọt `quantity = NaN`, `quantity = 0` hoặc chuỗi giả danh số.

### 3.2. Dữ kiện hiện tại từ hệ thống

```ts
type EventSnapshot = Readonly<{
  id: string;
  status: 'open' | 'closed';
  availableSeats: number;
  priceCents: number;
  version: number;
}>;
```

`EventSnapshot` là **dữ liệu**, không phải một đối tượng repository đang kết nối cơ sở dữ liệu. Tại thời điểm `decide` được gọi, mọi thông tin cần để áp dụng quy tắc đều nằm trong đối số.

Trường `version` đặc biệt quan trọng. Hai người dùng có thể đọc cùng một snapshot rồi cùng được đánh giá “còn đủ chỗ”. Chúng ta sẽ dùng phiên bản ở bước ghi để **phát hiện dữ kiện đã thay đổi**.

### 3.3. Quyết định không đồng nghĩa kết quả cuối

Một hàm ra quyết định có thể trả về **từ chối** hoặc **kế hoạch hành động**:

```ts
type RejectCode =
  | RequestProblem
  | 'EVENT_NOT_FOUND'
  | 'EVENT_CLOSED'
  | 'NOT_ENOUGH_SEATS'
  | 'INVALID_SNAPSHOT'
  | 'AMOUNT_OVERFLOW';

type ReserveCommand = Readonly<{
  requestId: string;
  eventId: string;
  quantity: number;
  totalCents: number;
  expectedVersion: number;
}>;

type Decision =
  | Readonly<{ tag: 'rejected'; code: RejectCode }>
  | Readonly<{ tag: 'planned'; command: ReserveCommand }>;
```

Đặc điểm của mô hình:

- `tag` là nhãn phân biệt nhánh, giúp TypeScript thu hẹp kiểu trong `if`/`switch`.
- Nhánh `rejected` mang **lý do cụ thể**, không chỉ `false`.
- Nhánh `planned` mang **dữ liệu lệnh dự kiến**, không thực hiện tác dụng phụ nào.
- `expectedVersion` biểu diễn kỳ vọng về dữ kiện mà phép quyết định đã sử dụng.

Mô hình này tránh API mơ hồ như `checkAndReserve(): boolean`: `false` có thể là hết chỗ, sự kiện đóng, lỗi mạng hoặc xung đột đồng thời. Những tình huống ấy cần đường xử lý khác nhau.

## 4. Viết phần lõi quyết định thuần khiết

Các quy tắc nghiệp vụ của ví dụ:

1. Chỉ cho đặt chỗ ở sự kiện đang mở.
2. Số chỗ cần giữ không được vượt quá số chỗ còn lại.
3. Giá phải là số nguyên không âm theo đơn vị **cent** và tổng tiền phải nằm trong miền số nguyên an toàn của JavaScript.
4. Nếu đủ điều kiện, tạo một lệnh chứa phiên bản sự kiện đã dùng để ra quyết định.

```ts
function decideReservation(
  input: ReservationInput,
  event: EventSnapshot | null,
): Decision {
  if (event === null) {
    return { tag: 'rejected', code: 'EVENT_NOT_FOUND' };
  }

  if (
    event.id !== input.eventId ||
    !Number.isSafeInteger(event.version) ||
    event.version < 0 ||
    !Number.isSafeInteger(event.availableSeats) ||
    event.availableSeats < 0 ||
    !Number.isSafeInteger(event.priceCents) ||
    event.priceCents < 0
  ) {
    return { tag: 'rejected', code: 'INVALID_SNAPSHOT' };
  }

  if (event.status !== 'open') {
    return { tag: 'rejected', code: 'EVENT_CLOSED' };
  }

  if (event.availableSeats < input.quantity) {
    return { tag: 'rejected', code: 'NOT_ENOUGH_SEATS' };
  }

  const totalCents = event.priceCents * input.quantity;
  if (!Number.isSafeInteger(totalCents)) {
    return { tag: 'rejected', code: 'AMOUNT_OVERFLOW' };
  }

  return {
    tag: 'planned',
    command: {
      requestId: input.requestId,
      eventId: event.id,
      quantity: input.quantity,
      totalCents,
      expectedVersion: event.version,
    },
  };
}
```

Hàm này không gọi HTTP, database, đồng hồ, bộ phát ID hay bộ ghi log; nó không sửa đối số. Với cùng `input` và `event` theo giá trị, nó cho **cùng quyết định**. Có thể kiểm tra toàn bộ các quy tắc ở bộ nhớ mà không cần tạo cơ sở dữ liệu thử nghiệm.

**Lưu ý về bất biến:** `Readonly<T>` của TypeScript chủ yếu là ràng buộc ở thời gian kiểm tra kiểu, **không đóng băng đối tượng lúc chạy**. Tính thuần khiết của phần lõi cũng yêu cầu bên gọi không sửa dữ liệu được chia sẻ trong lúc hàm đang thực hiện. Với dữ liệu lồng sâu, cần hợp đồng bất biến hoặc cấu trúc dữ liệu phù hợp.

### Từng nhánh là một quy tắc có thể kiểm chứng

| Đầu vào/dữ kiện | Quyết định | Ý nghĩa |
| --- | --- | --- |
| Sự kiện không tồn tại | `rejected(EVENT_NOT_FOUND)` | Truy vấn thành công nhưng không có sự kiện |
| Sự kiện đã đóng | `rejected(EVENT_CLOSED)` | Không nhận giữ chỗ mới |
| Yêu cầu 3 chỗ, còn 2 chỗ | `rejected(NOT_ENOUGH_SEATS)` | Không đủ tài nguyên |
| Giá không hợp lệ hoặc phiên bản âm | `rejected(INVALID_SNAPSHOT)` | Dữ kiện hạ tầng vi phạm hợp đồng |
| Tổng tiền vượt số nguyên an toàn | `rejected(AMOUNT_OVERFLOW)` | Không tính tiền bằng giá trị không chính xác |
| Yêu cầu 2 chỗ, còn 5 chỗ, giá 125.000 cent | `planned(totalCents = 250000)` | Có kế hoạch ghi dữ liệu |

`INVALID_SNAPSHOT` là một **sự cố dữ liệu nội bộ**, không phải lỗi người dùng. Việc tất cả nhánh ở đây đều dùng `tag: 'rejected'` chỉ nói rằng **không có lệnh được lập**; lớp điều phối hoặc trình bày phải phân biệt mã nội bộ với từ chối nghiệp vụ để không trả nhầm thông báo “sửa yêu cầu” khi database hỏng dữ kiện.

## 5. Kiểm thử quyết định bằng dữ liệu cố định

Đây là lợi ích trực tiếp của mô hình “dữ liệu vào → quyết định”. Không cần stub email, tạo session hay chạy máy chủ để kiểm tra luật hết chỗ.

```ts
const policy: Policy = { maxTicketsPerRequest: 6 };

const event: EventSnapshot = {
  id: 'event-ts',
  status: 'open',
  availableSeats: 5,
  priceCents: 125000,
  version: 7,
};

const raw = {
  requestId: 'req-001',
  eventId: 'event-ts',
  quantity: 2,
};

const decoded = decodeReservation(raw, policy);

if (decoded.tag === 'ok') {
  const decision = decideReservation(decoded.value, event);
  console.log(decision);
  // {
  //   tag: 'planned',
  //   command: {
  //     requestId: 'req-001',
  //     eventId: 'event-ts',
  //     quantity: 2,
  //     totalCents: 250000,
  //     expectedVersion: 7
  //   }
  // }
}
```

Các trường hợp biên cũng được biểu diễn bằng dữ liệu:

```ts
const validInput: ReservationInput = {
  requestId: 'req-002',
  eventId: 'event-ts',
  quantity: 3,
};

const soldOut = decideReservation(validInput, {
  ...event,
  availableSeats: 2,
});
// { tag: 'rejected', code: 'NOT_ENOUGH_SEATS' }

const closed = decideReservation(validInput, {
  ...event,
  status: 'closed',
});
// { tag: 'rejected', code: 'EVENT_CLOSED' }

const missing = decideReservation(validInput, null);
// { tag: 'rejected', code: 'EVENT_NOT_FOUND' }

const invalid = decodeReservation(
  { requestId: 'req-003', eventId: 'event-ts', quantity: 0 },
  policy,
);
// { tag: 'err', error: 'INVALID_REQUEST' }
```

Một kiểm thử tốt không chỉ đối chiếu “trả đúng mã”. Cần kiểm tra cả **nội dung lệnh**: số vé, số tiền, ID yêu cầu và phiên bản, bởi đó là dữ liệu mà phần hạ tầng sẽ sử dụng để thay đổi trạng thái thật.

## 6. Ranh giới quyết định và ranh giới thực thi

Giả sử hai khách cùng đọc một sự kiện còn **2 chỗ**, và mỗi người muốn giữ **2 chỗ**:

```text
Trạng thái ban đầu: availableSeats = 2, version = 7

Khách A đọc snapshot (2, version 7)
Khách B đọc snapshot (2, version 7)

decide(A, snapshot) = planned
decide(B, snapshot) = planned
```

Cả hai **quyết định thuần khiết** đều đúng theo dữ kiện mà chúng nhận được. Nhưng nếu hạ tầng chỉ thực hiện `availableSeats -= 2` hai lần một cách ngây thơ, hệ thống có thể tạo **bán vượt số chỗ** (*overselling*).

Đó không phải lỗi của phép tính thuần khiết; đó là khoảng cách giữa **dữ kiện quan sát lúc quyết định** và **trạng thái thật tại lúc ghi**. Giải pháp nằm ở hợp đồng ghi:

- Kiểm tra phiên bản kỳ vọng `expectedVersion` vẫn khớp dữ liệu hiện tại.
- Kiểm tra số chỗ vẫn đủ **ngay trong thao tác ghi**.
- Cập nhật số chỗ và tạo bản ghi đặt chỗ theo một giao dịch **nguyên tử** hoặc một cơ chế đảm bảo tương đương của hạ tầng.
- Nếu điều kiện không còn đúng, trả **xung đột**; lớp điều phối có thể quyết định đọc lại và tính lại, thay vì công bố thành công sai.

Một cách hình dung:

```text
Plan A: reserve 2, expectedVersion=7
Plan B: reserve 2, expectedVersion=7

Commit A: kiểm tra version 7 -> cập nhật version 8 -> thành công
Commit B: kiểm tra version 7 -> đang là 8 -> xung đột
```

**Kết luận thiết kế:** *pure decision* làm rõ **vì sao** hệ thống muốn ghi; *atomic commit* bảo đảm **việc ghi có phù hợp trạng thái mới nhất hay không**. Không được dùng quyết định thuần khiết như một thay thế cho transaction, constraint hoặc kiểm soát đồng thời.

## 7. Định nghĩa cổng I/O và kết quả thực tế

Một **port** là giao diện biểu diễn thao tác hạ tầng mà ca sử dụng cần, không lộ chi tiết SQL hay client HTTP. Bài toán giữ chỗ cần ba thao tác: tìm yêu cầu đã xử lý (để chống gửi lại), đọc snapshot và cam kết giữ chỗ.

```ts
type InfraError = Readonly<{
  kind: 'unavailable' | 'timeout';
}>;

type ReservationRecord = Readonly<{
  requestId: string;
  eventId: string;
  quantity: number;
  totalCents: number;
}>;

type CommitResult =
  | Readonly<{ tag: 'saved'; record: ReservationRecord }>
  | Readonly<{ tag: 'already-saved'; record: ReservationRecord }>
  | Readonly<{ tag: 'version-conflict' }>
  | Readonly<{ tag: 'idempotency-conflict' }>;

type ReservationStore = Readonly<{
  findByRequest: (
    requestId: string,
  ) => Promise<Result<InfraError, ReservationRecord | null>>;

  loadEvent: (
    eventId: string,
  ) => Promise<Result<InfraError, EventSnapshot | null>>;

  commitAtomically: (
    command: ReserveCommand,
  ) => Promise<Result<InfraError, CommitResult>>;
}>;
```

Hợp đồng `commitAtomically` cần được mô tả thật cụ thể:

1. Nếu phiên bản và số chỗ còn hợp lệ, **tạo bản ghi giữ chỗ, giảm chỗ và tăng phiên bản trong cùng một đơn vị nguyên tử**.
2. Với `requestId` đã thành công trước đó và **nội dung yêu cầu tương đương**, trả `already-saved` kèm bản ghi gốc, không trừ chỗ lần nữa.
3. Nếu tái sử dụng cùng `requestId` nhưng **nội dung khác**, trả `idempotency-conflict`.
4. Nếu dữ kiện đã thay đổi so với `expectedVersion`, trả `version-conflict`; không ghi giữ chỗ không hợp lệ.
5. Với lỗi hạ tầng, trả `Result.err(InfraError)` hoặc có hợp đồng ngoại lệ tách biệt được công bố rõ.

Mọi thay đổi **ảnh hưởng đến quyết định** (trạng thái mở/đóng, giá, số chỗ) phải được phản ánh trong phiên bản hoặc được kiểm tra lại trong transaction ghi. Nếu thay đổi quan trọng không làm đổi `version` và adapter không kiểm tra điều kiện tương ứng, cơ chế optimistic locking có thể bỏ lọt quyết định dựa trên dữ kiện đã cũ.

`findByRequest` trả `ok(null)` khi **chưa có yêu cầu thành công với khóa đó**, không phải khi database mất kết nối. Hai lời gọi `findByRequest` và `commitAtomically` có thể bị thao tác khác chen giữa, nên **kiểm tra idempotency bên trong transaction ghi** vẫn là bắt buộc. Khi xử lý một khóa đã tồn tại, adapter cần kiểm tra bản ghi gốc trước khi áp điều kiện phiên bản cho một yêu cầu mới, để việc gửi lại không bị chặn sai chỉ vì snapshot hiện tại đã thay đổi.

Trong hệ thống có nhiều người dùng/tenant, khóa idempotency phải được **ràng buộc theo phạm vi người gọi đã xác thực**; `requestId` do client cung cấp không phải bằng chứng phân quyền. Ví dụ tối giản chưa mô tả lớp xác thực, nhưng adapter thật phải kiểm tra quyền và không trả bản ghi của người dùng khác chỉ vì trùng khóa.

Ví dụ không triển khai SQL ở đây vì **tính nguyên tử** phải do database transaction, lệnh cập nhật có điều kiện, khóa hoặc cơ chế lưu trữ tương đương bảo đảm. Tách port không tự làm thao tác ghi an toàn; **adapter phải giữ lời hứa của port**.

### Bản ghi đã lưu khác lệnh dự kiến

`ReserveCommand` là dữ liệu về **việc muốn làm**; `ReservationRecord` là dữ liệu về **việc đã ghi nhận**. Dù nhiều trường giống nhau, không nên đặt cùng tên `Reservation` cho cả hai rồi để người đọc nhầm “kế hoạch” với “trạng thái đã cam kết”.

## 8. Viết lớp điều phối ca sử dụng

Lớp điều phối đọc dữ liệu, gọi hàm thuần khiết và thực thi lệnh. Nó **có tác dụng phụ**, nhưng giữ nguyên các quyết định nghiệp vụ tại phần lõi đã kiểm thử.

Định nghĩa một kiểu kết quả cho ca sử dụng:

```ts
type Outcome =
  | Readonly<{ tag: 'rejected'; code: RejectCode }>
  | Readonly<{
      tag: 'reserved';
      record: ReservationRecord;
      replayed: boolean;
    }>
  | Readonly<{ tag: 'conflict' }>
  | Readonly<{ tag: 'idempotency-conflict' }>
  | Readonly<{ tag: 'unavailable' }>;
```

Hàm điều phối:

```ts
async function reserveSeats(
  raw: unknown,
  policy: Policy,
  store: ReservationStore,
): Promise<Outcome> {
  // 1. Chặn yêu cầu sai trước khi đọc hạ tầng.
  const decoded = decodeReservation(raw, policy);
  if (decoded.tag === 'err') {
    return { tag: 'rejected', code: decoded.error };
  }

  // 2. Nếu yêu cầu đã hoàn tất trước đó, trả kết quả gốc.
  const prior = await store.findByRequest(decoded.value.requestId);
  if (prior.tag === 'err') {
    return { tag: 'unavailable' };
  }
  if (prior.value !== null) {
    if (
      prior.value.eventId !== decoded.value.eventId ||
      prior.value.quantity !== decoded.value.quantity
    ) {
      return { tag: 'idempotency-conflict' };
    }
    return {
      tag: 'reserved',
      record: prior.value,
      replayed: true,
    };
  }

  // 3. Lấy dữ kiện; lỗi I/O không phải "không có sự kiện".
  const loaded = await store.loadEvent(decoded.value.eventId);
  if (loaded.tag === 'err') {
    return { tag: 'unavailable' };
  }

  // 4. Dùng hàm thuần khiết để ra quyết định.
  const decision = decideReservation(decoded.value, loaded.value);
  if (decision.tag === 'rejected') {
    return decision;
  }

  // 5. Chỉ chạy lệnh sau khi đã có kế hoạch.
  const committed = await store.commitAtomically(decision.command);
  if (committed.tag === 'err') {
    return { tag: 'unavailable' };
  }

  switch (committed.value.tag) {
    case 'saved':
      return {
        tag: 'reserved',
        record: committed.value.record,
        replayed: false,
      };
    case 'already-saved':
      return {
        tag: 'reserved',
        record: committed.value.record,
        replayed: true,
      };
    case 'version-conflict':
      return { tag: 'conflict' };
    case 'idempotency-conflict':
      return { tag: 'idempotency-conflict' };
  }
}
```

Điểm quan trọng trong code:

- **Input sai** không gây tra cứu database vì được loại ở bước 1.
- **Yêu cầu gửi lại đã ghi thành công** trả bản ghi gốc trước khi kiểm tra số chỗ hiện tại; nếu không, một sự kiện đã hết chỗ sau lần ghi đầu có thể khiến chính yêu cầu gửi lại bị từ chối sai.
- **Không tìm thấy sự kiện** là dữ liệu `ok(null)` sau một lượt đọc thành công; **lỗi đọc** là `err(InfraError)`. Hai trường hợp không bị trộn.
- **Quyết định bị từ chối** không gọi thao tác ghi.
- **Quyết định lập kế hoạch** chỉ có hiệu lực khi `commitAtomically` thật sự thành công.
- **Xung đột phiên bản** không bị ngụy trang thành hết chỗ hoặc “đã giữ chỗ”, vì dữ kiện vừa đọc có thể đã cũ.
- **Gửi lại cùng yêu cầu** có thể trả một kết quả đã lưu qua `replayed: true`, dựa trên cam kết idempotency của adapter.

Hàm này giả định adapter **chuẩn hóa các lỗi hạ tầng dự kiến** thành `Result.err`. Ở JavaScript/TypeScript, Promise vẫn có thể bị *rejected* hoặc hàm vẫn có thể ném lỗi lập trình. Chữ ký `Promise<Result<...>>` **không tự chặn ngoại lệ ở runtime**. Lớp HTTP/process cần một cơ chế xử lý ngoại lệ ngoài dự kiến và ghi nhận sự cố; không nên đặt `catch { return { tag: 'rejected', code: 'EVENT_NOT_FOUND' } }` để che giấu tất cả lỗi.

## 9. Kết quả miền khác phản hồi giao thức

`Outcome` là dữ liệu của ca sử dụng. Nó **không bắt buộc biết HTTP**. Một adapter REST có thể chuyển nó sang mã trạng thái và body:

```ts
type HttpView = Readonly<{
  status: number;
  body: Readonly<Record<string, unknown>>;
}>;

function toHttpView(outcome: Outcome): HttpView {
  switch (outcome.tag) {
    case 'reserved':
      return {
        status: 201,
        body: {
          requestId: outcome.record.requestId,
          eventId: outcome.record.eventId,
          totalCents: outcome.record.totalCents,
          replayed: outcome.replayed,
        },
      };
    case 'rejected':
      return {
        status:
          outcome.code === 'EVENT_NOT_FOUND' ? 404
          : outcome.code === 'EVENT_CLOSED' ||
            outcome.code === 'NOT_ENOUGH_SEATS' ? 409
          : outcome.code === 'INVALID_SNAPSHOT' ||
            outcome.code === 'AMOUNT_OVERFLOW' ? 503
          : 400,
        body: { error: outcome.code },
      };
    case 'conflict':
    case 'idempotency-conflict':
      return {
        status: 409,
        body: { error: outcome.tag },
      };
    case 'unavailable':
      return {
        status: 503,
        body: { error: 'SERVICE_UNAVAILABLE' },
      };
  }
}
```

Mã `201` chỉ là **quy ước minh họa**; nếu request gửi lại và được nhận diện là đã lưu, endpoint có thể chọn `200` theo hợp đồng idempotency. Trong thực tế, còn phải cân nhắc bảo mật, không tiết lộ sự tồn tại của tài nguyên, chuẩn hóa lỗi và thông điệp cho người dùng. **Lớp trình bày là nơi đổi chính sách giao thức**, không phải nơi tính lại số chỗ.

Với cùng `Outcome`, ứng dụng CLI có thể in thông báo, worker có thể phát sự kiện, còn API REST có thể gửi JSON. Quyết định nghiệp vụ vẫn là một hàm duy nhất.

## 10. Dòng dữ liệu rõ ràng giúp tránh tác dụng phụ ẩn

So sánh hai cách viết:

### Cách dễ tạo phụ thuộc ẩn

```ts
// Ví dụ minh họa phản mẫu — không dùng làm implementation.
async function reserveBad(request: ReservationInput) {
  const event = await globalDatabase.findEvent(request.eventId);
  if (!event) return false;
  if (event.availableSeats < request.quantity) return false;

  event.availableSeats -= request.quantity;
  await globalDatabase.save(event);
  globalLogger.info('Reserved!');
  return true;
}
```

Vấn đề không chỉ là thiếu kiểu trả về:

- Repository và logger là **phụ thuộc ẩn**.
- `false` không cho biết nguyên nhân từ chối.
- `event.availableSeats -= ...` là mutation trên đối tượng có thể được chia sẻ.
- Đọc rồi ghi bằng hai thao tác tách biệt không đủ chống đồng thời.
- Log “Reserved!” không chứng minh đã tạo đầy đủ bản ghi đặt chỗ với tính nguyên tử.
- Kiểm thử quy tắc buộc phải dựng fake cho toàn bộ hạ tầng.

### Cách làm lộ từng trách nhiệm

```text
raw request
  |
  v
decodeReservation(raw, policy)                -> Result
  |
  v
store.loadEvent(eventId)                      -> Result<InfraError, Snapshot?>
  |
  v
decideReservation(input, snapshot)            -> Decision
  |
  v
store.commitAtomically(command)               -> CommitResult
  |
  v
toHttpView(outcome)                           -> HttpView
```

Điều quan trọng không phải chương trình có “mỗi bước một hàm” hay không. Quan trọng là **từng bước có hợp đồng rõ**: nhận dữ liệu gì, phát ra dữ liệu gì, có được gây tác dụng phụ không và gặp lỗi thì làm gì.

## 11. Thời gian, số ngẫu nhiên và ID cũng phải đi qua ranh giới

Một phản mẫu thường gặp:

```ts
function decideDiscount(totalCents: number): number {
  return Date.now() % 2 === 0 ? totalCents * 0.9 : totalCents;
}
```

Đây không phải hàm thuần khiết: dù `totalCents` không đổi, kết quả phụ thuộc thời điểm máy thực thi gọi hàm. Nếu chính sách thực sự phụ thuộc thời gian, hãy **đọc thời gian ở ranh giới** và truyền nó thành dữ kiện:

```ts
type DiscountPolicy = Readonly<{
  validUntilEpochMs: number;
  discountPercent: number;
}>;

function discountApplicable(
  nowEpochMs: number,
  policy: DiscountPolicy,
): boolean {
  return nowEpochMs <= policy.validUntilEpochMs;
}
```

`discountApplicable` thuần khiết nếu các đối số hợp lệ. Người gọi chịu trách nhiệm lấy `nowEpochMs` từ đồng hồ đã chọn. Kết quả kiểm thử sẽ ổn định vì thời gian được cung cấp như dữ liệu.

Tương tự:

- ID mới có thể do port `generateId()` tạo bên ngoài hàm quyết định, sau đó truyền vào `input`.
- Số ngẫu nhiên có thể đến từ nguồn ngẫu nhiên được tiêm qua adapter hoặc qua một bộ sinh có trạng thái được truyền tường minh.
- Cấu hình thay đổi theo môi trường cần được truyền bằng dữ liệu `Policy`.
- Đọc thiết lập người dùng, số dư và quyền truy cập cần có snapshot với hợp đồng mới/cũ rõ ràng.

**Không phải cứ đưa một hàm I/O thành callback là nó đã thuần khiết.** Nếu lõi gọi `getCurrentTime()` hoặc `loadConfig()` bên trong, thì lõi vẫn tạo hiệu ứng hoặc phụ thuộc trạng thái ẩn. Để đạt quyết định thuần khiết, hãy truyền **giá trị dữ kiện đã được đọc**, không truyền công cụ để đọc bí mật bên trong quyết định.

## 12. Hợp thành luồng biến đổi mà không biến mọi thứ thành `map`

Tư duy functional design tận dụng **hàm nhỏ** và **hợp thành**. Nhưng không nên gượng ép mọi nghiệp vụ thành một chuỗi `map` duy nhất.

Trong ví dụ, có ba kiểu thao tác:

1. **Biến đổi giá trị thuần khiết:** `Input → ValidInput`, `(Input, Snapshot) → Decision`, `Outcome → HttpView`.
2. **Dừng sớm theo lỗi:** `Result<E, A>` với `flatMap` giúp bước sau chỉ chạy khi bước trước thành công.
3. **Đọc/ghi hạ tầng:** tác vụ bất đồng bộ cần điều phối và xử lý lỗi tại ranh giới.

Để thấy sự khác nhau, xét hàm chuyển giá đã có:

```ts
type Line = Readonly<{ unitCents: number; quantity: number }>;

function lineTotal(line: Line): number {
  return line.unitCents * line.quantity;
}

function orderTotal(lines: readonly Line[]): number {
  return lines
    .map(lineTotal)
    .reduce((sum, value) => sum + value, 0);
}
```

`map` diễn đạt phép biến mỗi dòng thành thành tiền; `reduce` cộng chúng. Nhưng cách này **chưa kiểm tra** tràn số và dữ liệu đầu vào; trong bài toán tài chính thực, cần bảo đảm `unitCents` và `quantity` là số nguyên an toàn hợp lệ và tổng không vượt miền tính toán. Đặc biệt, phép cộng `number` có sai số/giới hạn; khi tính tiền ở quy mô lớn có thể cần `bigint` hoặc kiểu tiền chuyên dụng.

Với phép tính có thể thất bại theo từng dòng, có thể dùng `Result` và một phép gấp có dừng sớm:

```ts
type AmountError = 'INVALID_LINE' | 'AMOUNT_OVERFLOW';

function validatedLineTotal(line: Line): Result<AmountError, number> {
  if (
    !Number.isSafeInteger(line.unitCents) ||
    line.unitCents < 0 ||
    !Number.isSafeInteger(line.quantity) ||
    line.quantity < 0
  ) {
    return err<AmountError, number>('INVALID_LINE');
  }

  const amount = line.unitCents * line.quantity;
  return Number.isSafeInteger(amount)
    ? ok<AmountError, number>(amount)
    : err<AmountError, number>('AMOUNT_OVERFLOW');
}

function validatedOrderTotal(
  lines: readonly Line[],
): Result<AmountError, number> {
  let total = 0;

  for (const line of lines) {
    const computed = validatedLineTotal(line);
    if (computed.tag === 'err') return computed;

    total += computed.value;
    if (!Number.isSafeInteger(total)) {
      return err<AmountError, number>('AMOUNT_OVERFLOW');
    }
  }

  return ok<AmountError, number>(total);
}
```

Vòng `for...of` cục bộ ở đây **rõ ràng và thuần khiết về hành vi quan sát được**, mặc dù dùng biến tích lũy `let`. Nó cho phép dừng ngay khi có lỗi và không phải xây dựng mảng trung gian. Mục đích của phong cách hàm không phải thay mọi vòng lặp bằng `reduce`, mà là **kiểm soát phụ thuộc, dữ liệu và tác dụng phụ để dễ suy luận**.

### Liên hệ Functor, Applicative và Monad

| Công cụ | Khi nào hữu ích cho ca sử dụng? | Không nên kỳ vọng điều gì? |
| --- | --- | --- |
| `map` / Functor | Đổi giá trị thành công hoặc các phần tử dữ liệu sang dạng khác | Không tự thực hiện I/O an toàn hay đảm bảo callback thuần khiết |
| `flatMap` / Monad | Ghép các bước **phụ thuộc kết quả** trước đó, có thể fail-fast | Không tự quản lý transaction, retry hoặc đồng thời |
| Applicative | Kết hợp nhiều phép kiểm tra/đọc **đã xác định trước**, đôi khi tích lũy lỗi | Không tự bảo đảm chạy song song |
| `fold`/`reduce` | Tích lũy dữ liệu thành kết quả có quy tắc; dùng đơn vị cho danh sách rỗng khi phù hợp | Không tự biến một phép kết hợp không có luật thành Monoid |

Những khái niệm này bổ trợ cho việc **diễn đạt dòng dữ liệu**; chúng không thay thế quyết định phân ranh giới giữa nghiệp vụ và hiệu ứng.

## 13. Kiểm thử hai cấp: lõi quyết định và lớp điều phối

### 13.1. Kiểm thử phần lõi bằng bảng dữ liệu

Một bảng kiểm thử nên bao phủ cả trường hợp thường gặp và tình huống biên:

| Tình huống | Hàm cần kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Request thiếu `eventId` | `decodeReservation` | `err(INVALID_REQUEST)` |
| `quantity = 0` hoặc `NaN` | `decodeReservation` | `err(INVALID_REQUEST)` |
| `quantity` vượt giới hạn chính sách | `decodeReservation` | `err(TOO_MANY_TICKETS)` |
| Snapshot không tồn tại | `decideReservation` | `rejected(EVENT_NOT_FOUND)` |
| Sự kiện đóng | `decideReservation` | `rejected(EVENT_CLOSED)` |
| Số chỗ còn lại không đủ | `decideReservation` | `rejected(NOT_ENOUGH_SEATS)` |
| Giá sai hoặc tràn số | `decideReservation` | `rejected(INVALID_SNAPSHOT/AMOUNT_OVERFLOW)` |
| Dữ kiện hợp lệ, đủ chỗ | `decideReservation` | Lệnh đúng số chỗ, tổng tiền và phiên bản |

Kiểm tra tự động đơn giản:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const decision = decideReservation(
  { requestId: 'r-1', eventId: 'event-ts', quantity: 2 },
  event,
);

assert(decision.tag === 'planned', 'Phải tạo kế hoạch');

if (decision.tag === 'planned') {
  assert(decision.command.totalCents === 250000, 'Sai tổng tiền');
  assert(decision.command.expectedVersion === 7, 'Sai version');
}
```

Vì đây là hàm thuần khiết, test không phụ thuộc cơ sở dữ liệu, thời điểm chạy hay mạng. Có thể bổ sung kiểm thử dựa trên thuộc tính (*property-based testing*): nếu thay `availableSeats` lớn hơn mà các dữ kiện khác giữ nguyên, yêu cầu đang đủ chỗ không nên chuyển thành thiếu chỗ; nếu `quantity` tăng vượt số chỗ, không thể nhận kế hoạch hợp lệ.

### 13.2. Kiểm thử lớp điều phối bằng fake port

Lớp điều phối có I/O, nên cần fake để xác minh **những thao tác được gọi và không được gọi**:

```ts
let priorCalls = 0;
let loadCalls = 0;
let commitCalls = 0;

const fakeStore: ReservationStore = {
  findByRequest: async () => {
    priorCalls += 1;
    return ok<InfraError, ReservationRecord | null>(null);
  },
  loadEvent: async () => {
    loadCalls += 1;
    return ok<InfraError, EventSnapshot | null>(event);
  },
  commitAtomically: async (command) => {
    commitCalls += 1;
    return ok<InfraError, CommitResult>({
      tag: 'saved',
      record: {
        requestId: command.requestId,
        eventId: command.eventId,
        quantity: command.quantity,
        totalCents: command.totalCents,
      },
    });
  },
};

const invalidOutcome = await reserveSeats(
  { requestId: '', eventId: 'event-ts', quantity: 2 },
  policy,
  fakeStore,
);

assert(invalidOutcome.tag === 'rejected', 'Phải từ chối input sai');
assert(priorCalls === 0, 'Input sai không được tra cứu yêu cầu cũ');
assert(loadCalls === 0, 'Input sai không được đọc database');
assert(commitCalls === 0, 'Input sai không được ghi database');

const successfulOutcome = await reserveSeats(
  { requestId: 'r-2', eventId: 'event-ts', quantity: 2 },
  policy,
  fakeStore,
);

assert(successfulOutcome.tag === 'reserved', 'Phải ghi giữ chỗ');
assert(priorCalls === 1, 'Phải kiểm tra idempotency một lần');
assert(loadCalls === 1, 'Chỉ đọc một lần');
assert(commitCalls === 1, 'Chỉ ghi một lần');
```

Fake port xác minh **luồng điều phối**; nó **không chứng minh** adapter database thật đảm bảo atomicity, version check hay idempotency. Những điều ấy cần **integration test** với hạ tầng phù hợp, đặc biệt thử hai yêu cầu đồng thời để xác minh không bán vượt chỗ.

### 13.3. Tránh kiểm thử “đã ghi log” thay cho kết quả

Một thông báo log “reservation succeeded” không phải chứng cứ giao dịch đã hoàn tất. Test nên dựa trên **dữ liệu trả về**, **bản ghi đã cam kết** và **bất biến của hệ thống**, không dựa đơn thuần vào chuỗi log.

## 14. Các đánh đổi khi tổ chức ca sử dụng theo phong cách hàm

Không phải mọi ứng dụng cần kiến trúc nhiều lớp. Tách ranh giới có giá trị khi **quy tắc quyết định phức tạp hoặc nhiều hiệu ứng cần kiểm soát**, nhưng cũng có chi phí.

| Lợi ích | Chi phí/điều kiện |
| --- | --- |
| Quy tắc thuần khiết dễ kiểm thử với dữ liệu | Cần mô hình hóa kiểu đầu vào, snapshot và kết quả rõ ràng |
| Giảm phụ thuộc trực tiếp vào framework/database | Phải thiết kế và duy trì port, adapter, hợp đồng |
| Lỗi và từ chối có mã rõ | Có thêm các nhánh `Result`/`Decision`/`Outcome` cần xử lý đầy đủ |
| Quyết định có thể tái sử dụng ở API, CLI, worker | Phải tránh lộ chi tiết giao thức hoặc dữ liệu hạ tầng vào domain |
| Có thể lặp lại quyết định bằng cùng snapshot | Không thay thế kiểm soát đồng thời khi ghi dữ liệu thật |
| Dễ kiểm tra quy luật bằng property-based testing | Cần dữ liệu thử hợp lệ và biết điều kiện tiên quyết |
| Tác dụng phụ tập trung ở adapter | Có thể phát sinh nhiều lớp chuyển đổi hoặc boilerplate |

Một số lưu ý thực tế:

- **Hiệu năng:** tạo đối tượng bất biến hoặc nhiều lớp wrapper có thể có chi phí, nhưng ít khi là điểm nghẽn chính nếu phần lớn thời gian nằm ở I/O. Đo thực tế trước khi tối ưu.
- **Dữ liệu lớn:** không bắt buộc sao chép cả một tập dữ liệu để có quyết định thuần khiết; có thể xử lý trên một snapshot phù hợp hoặc dùng cấu trúc bất biến chia sẻ cấu trúc.
- **Mô hình lỗi:** không nên biến mọi thất bại thành `null`. Phân biệt request sai, không tồn tại, xung đột, lỗi cơ sở dữ liệu và ngoại lệ runtime.
- **Tính nhất quán:** không có kiến trúc “functional” nào thay thế transaction, khóa, tính duy nhất hoặc cơ chế idempotency của hạ tầng.
- **Bảo trì:** dùng những kiểu đủ diễn đạt nghiệp vụ; không bắt buộc xếp `ReaderT`, `StateT` và nhiều Monad transformer cho một ca sử dụng chỉ có hai thao tác đơn giản.
- **Độ thuần khiết:** chỉ đổi tên repository thành “port” không khiến code thuần khiết. Phép quyết định phải sử dụng các **giá trị dữ kiện đã có** chứ không gọi I/O qua một hàm ẩn.

## 15. Những lỗi thiết kế thường gặp

**“Có `Decision.planned` nghĩa là đã thành công.”** Sai. Kế hoạch chỉ cho biết ý định phù hợp snapshot. Ghi có thể lỗi hoặc xung đột; kết quả cuối chỉ được xác nhận sau commit.

**“Pure function sẽ loại bỏ race condition.”** Sai. Hàm quyết định có thể hoàn toàn thuần khiết, nhưng hai snapshot cùng cũ vẫn dẫn đến tranh chấp khi ghi. Hạ tầng phải kiểm tra trạng thái mới nhất.

**“Bất biến nghĩa là không được dùng vòng lặp.”** Sai. Một vòng lặp với mutation cục bộ không lộ ra bên ngoài vẫn có thể tạo API có hành vi thuần khiết.

**“Có `Readonly` là dữ liệu bị đóng băng.”** Sai. TypeScript không tự áp dụng `Object.freeze` ở runtime và cũng không tự kiểm soát tất cả tham chiếu lồng nhau.

**“Nên trả `boolean` vì đơn giản.”** Chỉ phù hợp nếu thật sự có đúng hai kết quả có cùng cách xử lý. Với nhiều lý do từ chối và xung đột, kiểu phân biệt nhánh giúp hợp đồng rõ hơn.

**“Mọi kết quả không tìm thấy đều là lỗi hạ tầng.”** Sai. `ok(null)` từ một truy vấn thành công khác `err(unavailable)`; ứng dụng phải quyết định ý nghĩa nghiệp vụ của sự vắng mặt.

**“Chỉ cần truyền repository vào lõi là đã tách tác dụng phụ.”** Nếu lõi tự gọi repository, nó vẫn không thuần khiết. Ranh giới cần nằm giữa **dữ kiện đã đọc** và **quyết định từ dữ kiện**.

**“Tách lớp càng nhiều càng chuẩn.”** Số lượng lớp không phải mục tiêu. Một ca sử dụng nhỏ có thể chỉ cần hàm thuần khiết và một lớp điều phối ngắn; thêm abstraction nếu nó giúp giảm phụ thuộc, lặp mã hoặc rủi ro rõ ràng.

## 16. Bài tập tự luyện

### Bài 1 — phân loại bước

Cho ca sử dụng “đăng ký mã giảm giá”: nhận mã, đọc thông tin chương trình khuyến mãi, kiểm tra hạn dùng, tạo chiết khấu, lưu lần sử dụng mã, trả phản hồi. Hãy phân loại bước nào **thuần khiết** nếu mọi dữ kiện đã có, bước nào cần I/O.

**Gợi ý đáp án:** parse mã, kiểm tra hạn dùng khi **thời gian hiện tại được truyền vào**, tính chiết khấu và tạo plan đều có thể thuần khiết. Đọc chương trình và ghi lần sử dụng là I/O. Phải bảo đảm số lượt còn lại được kiểm tra nguyên tử ở bước ghi, không chỉ ở snapshot.

### Bài 2 — vì sao cần phân biệt plan và outcome?

Hai khách cùng đặt chỗ cuối cùng của sự kiện, đều đọc `availableSeats = 1` và cùng được `decideReservation` chấp nhận. Có thể trả “đặt chỗ thành công” cho cả hai ngay lúc đó không?

**Đáp án:** không. Cả hai mới có kế hoạch hợp lệ theo snapshot cũ. Adapter phải thực hiện kiểm tra nguyên tử; chỉ yêu cầu commit thành công mới được trả kết quả `reserved`.

### Bài 3 — phát hiện phụ thuộc ẩn

```ts
function decideDeliveryFee(order: Order): number {
  const rules = globalConfig.deliveryRules;
  const today = new Date();
  return rules.isHoliday(today) ? 5000 : 2000;
}
```

Hãy viết lại chữ ký để có thể kiểm thử quyết định bằng dữ liệu cố định.

**Đáp án gợi ý:** nhận thêm `rules` và `now`/**mã ngày** đã chuẩn hóa dưới dạng dữ kiện; ví dụ `decideDeliveryFee(order, rules, date): number`. Việc lấy cấu hình và đồng hồ ở lớp ngoài, không ở thân hàm quyết định.

### Bài 4 — kiểm thử đầu vào không hợp lệ

Nếu request có `quantity = 0`, `reserveSeats` có nên gọi `store.loadEvent` không? Vì sao?

**Đáp án:** không. `decodeReservation` loại request trước khi đọc hạ tầng. Một kiểm thử fake port có thể đếm lời gọi và xác minh cả `loadEvent` lẫn `commitAtomically` không được gọi.

### Bài 5 — phân biệt hết chỗ và xung đột

Giả sử `decideReservation` đọc snapshot còn 3 chỗ, cho phép yêu cầu 2 chỗ, nhưng `commitAtomically` trả `version-conflict`. Vì sao không thể luôn đổi nó thành `NOT_ENOUGH_SEATS`?

**Đáp án:** phiên bản có thể thay đổi vì sự kiện được chỉnh giá, đóng/mở hoặc vì một yêu cầu khác giữ chỗ; xung đột chỉ nói **snapshot đã cũ**, chưa chứng minh số chỗ hiện tại không đủ. Cần đọc lại nếu muốn xác định lý do mới rồi quyết định lại theo chính sách.

### Bài 6 — chọn kiểu kết quả

Một lời gọi có thể trả: “giữ chỗ thành công”, “không đủ chỗ”, “phiên bản xung đột”, “dịch vụ không truy cập được”. Vì sao `Promise<boolean>` không đủ? Hãy đề xuất kiểu phân biệt nhánh.

**Đáp án gợi ý:** dùng `Outcome` với các `tag` như `reserved`, `rejected`, `conflict`, `unavailable`; các nhánh có thể kèm mã lỗi hoặc bản ghi. Các trường hợp yêu cầu UI, HTTP status và retry khác nhau nên cần biểu đạt riêng.

### Bài 7 — idempotency

Một khách gửi lại `requestId = 'req-001'` vì không nhận được phản hồi đầu tiên. Nếu giao dịch đầu đã tạo giữ chỗ, hệ thống có nên trừ chỗ lần nữa không?

**Đáp án:** không. Adapter lưu trữ cần dùng `requestId` như khóa idempotency (trong phạm vi và thời hạn hợp đồng quy định), xác minh nội dung yêu cầu tương đương và trả bản ghi đã lưu; nếu cùng khóa nhưng dữ liệu khác thì phải báo xung đột. Việc này phải được bảo đảm ở tầng có thể cạnh tranh đồng thời, không chỉ bằng kiểm tra bộ nhớ của một tiến trình.

### Bài 8 — phân biệt kiểm thử lõi và integration test

Một unit test của `decideReservation` có đủ chứng minh hệ thống không bán vượt chỗ khi 100 yêu cầu chạy đồng thời không?

**Đáp án:** không. Unit test chứng minh quy tắc thuần khiết cho các dữ kiện đã cho; tính nguyên tử, tính nhất quán, optimistic lock và idempotency phải được kiểm chứng bằng integration test hoặc thử nghiệm đồng thời phù hợp với adapter thực.

## 17. Checklist thiết kế ca sử dụng theo luồng dữ liệu

Khi chuẩn bị viết một ca sử dụng mới, hãy đi theo trình tự:

1. **Viết câu mục tiêu nghiệp vụ.** Ai yêu cầu điều gì, điều kiện thành công là gì và điều gì bị cấm?
2. **Vẽ dữ liệu đầu vào và kiểm tra hợp lệ.** Dữ liệu nào đến từ thế giới ngoài và chưa đáng tin?
3. **Liệt kê những dữ kiện cần đọc.** Quyết định cần snapshot nào, policy nào, thời gian nào; dữ kiện có thể cũ đến mức nào?
4. **Tách hàm ra quyết định.** Cho dữ kiện đã có, hàm phải trả một kết quả cụ thể và **không tự gọi I/O**.
5. **Mô hình hóa từ chối và kế hoạch bằng kiểu rõ ràng.** Đừng thay tất cả nhánh bằng `false`/`null`.
6. **Mô tả hiệu ứng như những lệnh có hợp đồng.** Lệnh ghi cần điều kiện phiên bản, tính nguyên tử, tính duy nhất hay idempotency không?
7. **Phân biệt plan với outcome.** Chỉ khi hiệu ứng được xác nhận mới phát thông báo thành công cho người dùng.
8. **Định nghĩa lớp điều phối.** Ai đọc dữ kiện, gọi quyết định, gọi adapter, xử lý lỗi runtime và chuyển kết quả sang HTTP/UI?
9. **Kiểm thử theo ranh giới.** Unit test phần lõi bằng bảng dữ liệu; dùng fake port cho điều phối; integration test cho transaction và race condition.
10. **Đánh giá độ phức tạp thực tế.** Số kiểu, lớp, bản sao dữ liệu và chi phí có xứng đáng với độ phức tạp của quy tắc và hạ tầng không?

Thiết kế ca sử dụng dưới dạng **dữ liệu vào → quyết định → kết quả** làm lộ rõ chỗ cần suy luận nghiệp vụ và chỗ phải đối mặt với thế giới thực. Khi các dữ kiện được truyền tường minh, quyết định được tính bằng hàm thuần khiết và tác dụng phụ được đặt ở ranh giới có hợp đồng, chương trình dễ kiểm thử, dễ thay thế hạ tầng và dễ phát hiện lỗi hơn. Tuy vậy, phong cách hàm **không xóa bỏ trách nhiệm** xử lý lỗi, race condition, transaction hay bảo mật; nó giúp đặt những trách nhiệm đó **đúng nơi có thể kiểm soát và kiểm chứng**.
