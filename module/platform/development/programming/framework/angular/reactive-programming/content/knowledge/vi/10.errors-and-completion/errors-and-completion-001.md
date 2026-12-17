# Phân biệt lỗi nghiệp vụ, lỗi transport và lỗi lập trình

Giả sử người dùng đặt một chỗ học trong ứng dụng Angular. Yêu cầu có thể bị từ chối vì **lớp đã đủ chỗ**, có thể thất bại vì **mất mạng**, hoặc vỡ ở client vì code đọc thuộc tính trên một giá trị `undefined`. Cả ba đều có thể khiến màn hình không đạt kết quả mong đợi, nhưng không thể xử lý như cùng một lỗi: thử lại khi lớp đã đầy thường vô ích; báo “hết chỗ” khi mạng mất là sai; còn âm thầm biến lỗi code thành “server bận” sẽ che một bug cần sửa.

Đây là bài thuộc chương **Lỗi và hoàn tất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng đến tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài học là phân biệt **lỗi nghiệp vụ (domain/business)**, **lỗi transport/hạ tầng (transport/operational)** và **lỗi lập trình (programming/contract)**, từ đó lựa chọn cách biểu diễn, hiển thị, retry, báo cáo và kiểm thử phù hợp.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân loại một tình huống thất bại dựa trên **nguyên nhân, hợp đồng API và khả năng phục hồi**, thay vì chỉ nhìn vào thông báo lỗi hoặc mã HTTP.
2. Phân biệt **loại lỗi** với **kênh `error` của Observable**, và với trạng thái dữ liệu `{ kind: 'error' }` được phát qua `next`.
3. Mô hình hóa kết quả thành công và từ chối nghiệp vụ bằng *discriminated union*, tránh bắt mọi lỗi vào cùng một nhánh.
4. Quyết định khi nào nên sửa đầu vào, yêu cầu đăng nhập, thử lại có giới hạn, hủy request hoặc báo lỗi code.
5. Xử lý `HttpErrorResponse`, `TimeoutError` và lỗi bất ngờ trong Angular/RxJS mà không làm một lần gọi API thất bại khiến luồng thao tác dài hạn dừng hẳn.
6. Giữ trách nhiệm rõ ràng giữa service, NgRx Effect, reducer, selector và Signal; kiểm thử cả dữ liệu, thứ tự sự kiện và đường hủy.

## 2. Ba lớp lỗi theo bản chất

| Loại | Bản chất | Ví dụ | Hành vi phù hợp |
| --- | --- | --- | --- |
| **Nghiệp vụ** (*business/domain*) | Hệ thống **đã hiểu yêu cầu** và đưa ra quyết định theo quy tắc sản phẩm | Lớp hết chỗ; vượt hạn mức; mã ưu đãi hết hạn; số lượng không hợp lệ | Hiển thị lý do có thể hiểu và hành động sửa dữ liệu/chọn phương án khác |
| **Transport / vận hành** (*transport/operational*) | Không thể trao đổi hoặc hoàn thành giao tiếp với dịch vụ một cách đáng tin cậy | Mất kết nối; request timeout; gateway 502/504; dịch vụ 503; CORS/browser chặn request | Thể hiện trạng thái chưa xác định, cho thử lại có kiểm soát nếu an toàn, giám sát hạ tầng |
| **Lập trình / hợp đồng** (*programming/contract*) | Code hoặc giả định của hệ thống bị vi phạm ngoài dự kiến | Truy cập `undefined.id`; mapper sai kiểu; reducer làm đột biến state; server trả JSON khác schema đã cam kết | Ghi nhận đủ ngữ cảnh để chẩn đoán, sửa code/hợp đồng, không lặng lẽ giả vờ thành công |

**Phân loại là quyết định dựa trên ngữ nghĩa, không phải một bảng tra cứng theo HTTP status.** Một API có thể trả `200` với `{decision:'rejected'}` cho từ chối nghiệp vụ; API khác dùng `409` hoặc `422` với mã lỗi domain được ghi rõ trong hợp đồng. Ngược lại, `500` có thể do bug ở server, nhưng client đang gặp **thất bại từ dịch vụ bên ngoài**, nên cách hiển thị ở client thường thuộc nhánh vận hành; đội backend vẫn phải điều tra nguyên nhân thật.

### 2.1. Lỗi nghiệp vụ không nhất thiết là exception

Ví dụ người dùng yêu cầu giữ 3 chỗ nhưng chỉ còn 2 chỗ. API có thể trả một quyết định hợp lệ:

```json
{
  "decision": "rejected",
  "code": "CAPACITY_FULL",
  "remaining": 2
}
```

Trong trường hợp này, API đã hoạt động bình thường và có một **kết quả nghiệp vụ**. Component nên hiển thị “Lớp hiện chỉ còn 2 chỗ” và cho người dùng thay đổi số lượng. Nếu cứ coi đây là lỗi kết nối rồi tự retry, server có thể nhận nhiều yêu cầu không có khả năng thành công.

### 2.2. Transport có thể để trạng thái kết quả chưa chắc chắn

Khi client gửi lệnh tạo đơn hàng và request timeout, không thể mặc định server **chưa nhận hoặc chưa xử lý**. Có thể server đã tạo đơn hàng nhưng response bị mất. Việc tự retry thao tác ghi có thể tạo bản ghi trùng nếu không có cơ chế *idempotency key* hoặc cách đối soát kết quả.

Đối với request đọc bằng `GET`, retry có giới hạn thường ít rủi ro hơn. Với `POST` hoặc lệnh ghi tiền, cần quy tắc ứng dụng rõ ràng: mã định danh yêu cầu, kiểm tra trạng thái đã xử lý hoặc cơ chế ghi một lần phía server.

### 2.3. Lỗi lập trình cần được phát hiện, không nên ngụy trang

```ts
// PHẢN VÍ DỤ: chỉ định kiểu TypeScript không tự xác thực JSON runtime.
interface Profile {
  id: string;
  name: string;
}

const profile = response as Profile;
console.log(profile.name.trim());
// Nếu name là undefined, code ném TypeError.
```

Lỗi này không chứng minh “API tạm thời không có mạng”. Nó chỉ ra rằng dữ liệu thực tế không khớp giả định code, hoặc code không kiểm tra điều kiện bắt buộc. Nếu `catchError(() => of([]))` bọc mọi lỗi, bug bị giấu thành “không có dữ liệu”, khiến việc khắc phục khó hơn.

## 3. Loại lỗi khác với kênh error của RxJS

Một Observable có thể thông báo `next(value)` nhiều lần, rồi kết thúc bằng **`complete` hoặc `error`**. Đây là **giao thức thông báo của RxJS**, không phải hệ phân loại lỗi nghiệp vụ, transport hay lập trình.

Ba cách xử lý có ý nghĩa khác nhau:

```ts
import { map, of, throwError } from 'rxjs';

// 1. Từ chối nghiệp vụ là một giá trị bình thường (qua next).
const businessDecision$ = of({
  kind: 'rejected' as const,
  code: 'CAPACITY_FULL' as const
});

// 2. Request mạng thất bại trên kênh error.
const networkFailure$ = throwError(
  () => new Error('Network unavailable')
);

// 3. Lỗi lập trình xảy ra trong một phép biến đổi.
const broken$ = of(null).pipe(
  map(value => (value as { id: string }).id)
);
// Khi subscribe, mapper ném TypeError; luồng chuyển sang error.
```

`businessDecision$` thường **`next` rồi `complete`**. `networkFailure$` phát **`error`**. `broken$` cũng có thể phát **`error`**, nhưng nguyên nhân là bug code, không phải mạng.

Vậy câu hỏi “Observable đã phát `error` chưa?” và câu hỏi “đây là lỗi loại nào?” phải được trả lời **độc lập**. Ngược lại, một trạng thái như `{kind:'transport-error'}` sau `catchError` là **giá trị được phát qua `next`**, không còn là terminal `error` của Observable ở tầng đó.

### 3.1. Một bảng nối hai trục

| Tình huống | Loại về nguyên nhân | Cách biểu diễn trong luồng có thể chọn |
| --- | --- | --- |
| Hết chỗ học | Nghiệp vụ | `next({kind:'rejected',code:'CAPACITY_FULL'})` |
| HTTP 503 | Vận hành | Source `error(HttpErrorResponse)`, effect chuyển thành `next({kind:'unavailable'})` |
| Browser không gửi được request | Transport | `error(HttpErrorResponse)`, phân loại theo bằng chứng có sẵn |
| Parser nhận JSON sai schema | Hợp đồng/lập trình | Ném lỗi rõ ràng, báo cáo chẩn đoán; có thể chuyển thành state “unexpected” tại ranh giới toàn ứng dụng |
| Người dùng đóng trang khi request còn chạy | **Hủy có chủ đích**, không mặc định là lỗi | `unsubscribe`, `takeUntilDestroyed`, hoặc action hủy riêng |

**Hủy request không phải loại lỗi thứ tư và cũng không tự phát `error`.** `unsubscribe` đóng subscription; `finalize` sẽ chạy khi complete, error hoặc unsubscribe, nên `finalize` không chứng minh “đã thành công” hay “đã thất bại”.

## 4. Dùng hợp đồng API để phân loại, không chỉ nhìn status

Một số HTTP status có ý nghĩa phổ biến, nhưng **ý nghĩa nghiệp vụ cụ thể** luôn nằm trong hợp đồng API.

| Dấu hiệu | Cách diễn giải thường gặp | Điều phải xác minh |
| --- | --- | --- |
| `200/201` với `decision: 'rejected'` | Quyết định nghiệp vụ hợp lệ dù HTTP thành công | Có mã từ chối được đặc tả và đủ dữ kiện UI hiển thị? |
| `400/422` | Yêu cầu hoặc dữ liệu không hợp lệ | Là lỗi validation do người dùng sửa được hay bug serializer/API contract? |
| `401` | Chưa xác thực hoặc phiên không còn hợp lệ | Có quy trình đăng nhập lại/làm mới phiên được phê duyệt? |
| `403` | Không có quyền | Phân biệt chính sách quyền với sự cố xác thực |
| `404` | Tài nguyên không tồn tại | Có phải “không tìm thấy” là trạng thái nghiệp vụ bình thường trong tính năng này? |
| `409` | Xung đột trạng thái | Mã lỗi có tương ứng “hết chỗ”, “phiên bản cũ” hay xung đột chưa phân loại? |
| `429` | Bị giới hạn tốc độ | Có `Retry-After` và chính sách retry/rate limit? |
| `500` | Lỗi dịch vụ phía server | Client nên hiện trạng thái không khả dụng, báo vận hành; server xác định bug gốc |
| `502/503/504` | Lỗi gateway hoặc dịch vụ tạm thời | Có thể retry GET với giới hạn/backoff nếu an toàn |
| `status === 0` trong Angular `HttpErrorResponse` | Không có response HTTP thông thường đến client | Có thể là mạng, CORS, DNS, browser chặn hoặc nguyên nhân phía client; không tự kết luận chính xác từ status |

Ví dụ hai API đều trả `409` nhưng có nghĩa khác nhau: API đặt chỗ trả `{code:'CAPACITY_FULL'}` là lý do nghiệp vụ có thể hiển thị; API cập nhật tài liệu trả `{code:'VERSION_CONFLICT'}` đòi tải lại bản mới và giải quyết xung đột. Nếu API trả `409` thiếu mã đã cam kết, đó là **response bất thường** cần được ghi nhận, không nên tự chọn một thông báo nghiệp vụ tùy ý.

Đừng đưa trực tiếp `error.message`, stack trace hoặc nội dung response không đáng tin cậy lên giao diện. UI dùng mã/nhánh ổn định để chọn thông báo; hệ thống giám sát thu thập chi tiết phù hợp, tránh rò token, dữ liệu cá nhân hoặc thông tin máy chủ.

## 5. Mô hình hóa lỗi nghiệp vụ bằng kiểu kết quả tường minh

Giả sử dịch vụ đặt chỗ nhận `ReserveCommand` và trả quyết định. Ta mô hình hóa kết quả domain như dữ liệu có nhãn phân biệt:

```ts
type RejectionCode =
  | 'CAPACITY_FULL'
  | 'BOOKING_CLOSED'
  | 'INVALID_QUANTITY';

interface ReserveCommand {
  classId: string;
  quantity: number;
}

type ReserveReply =
  | { decision: 'confirmed'; reservationId: string }
  | { decision: 'rejected'; code: RejectionCode; remaining?: number };

type ReserveOutcome =
  | { kind: 'confirmed'; reservationId: string }
  | { kind: 'rejected'; code: RejectionCode; remaining?: number };

function toOutcome(reply: ReserveReply): ReserveOutcome {
  switch (reply.decision) {
    case 'confirmed':
      return {
        kind: 'confirmed',
        reservationId: reply.reservationId
      };

    case 'rejected':
      return {
        kind: 'rejected',
        code: reply.code,
        remaining: reply.remaining
      };

    default:
      return assertNever(reply);
  }
}

function assertNever(value: never): never {
  throw new Error('Unexpected ReserveReply decision');
}
```

Với dữ liệu đúng hợp đồng, `toOutcome` là phép biến đổi thuần. TypeScript nhắc người viết xử lý hết các nhánh đã khai báo. Tuy nhiên **kiểu `ReserveReply` của `HttpClient` không xác thực JSON lúc runtime**: nếu backend trả cấu trúc khác, một lớp kiểm tra schema ở ranh giới API vẫn cần thiết khi tính tin cậy quan trọng.

### 5.1. Phân biệt một quyết định với một request thất bại

```text
Người dùng yêu cầu đặt 2 chỗ
       |
       v
  Gửi yêu cầu
       |
       +-- Nhận quyết định CONFIRMED --> state confirmed
       |
       +-- Nhận quyết định REJECTED  --> state rejected(code)
       |
       +-- Không nhận kết quả tin cậy --> state unavailable / retry policy
       |
       +-- Phát hiện lỗi code/contract --> diagnostic + xử lý lỗi bất ngờ
```

Hai nhánh đầu là **kết quả nghiệp vụ**. Nhánh thứ ba nói về **khả năng giao tiếp hoặc độ tin cậy của kết quả**. Nhánh cuối chỉ ra hệ thống có lỗi cần sửa. Không nên đặt một thông báo `“Có lỗi xảy ra”` chung cho tất cả, vì người dùng cần hành động khác nhau ở mỗi nhánh.

### 5.2. Validation phía client cũng là kết quả nghiệp vụ

```ts
type ValidationResult =
  | { valid: true; command: ReserveCommand }
  | { valid: false; field: 'quantity'; reason: 'MUST_BE_POSITIVE' };

function validateCommand(command: ReserveCommand): ValidationResult {
  return command.quantity > 0
    ? { valid: true, command }
    : {
        valid: false,
        field: 'quantity',
        reason: 'MUST_BE_POSITIVE'
      };
}
```

Đây là quy tắc đầu vào dự kiến và có thể kiểm thử như hàm thuần. Không cần ném exception để người dùng biết số lượng phải lớn hơn 0. Tuy nhiên, validation client không thay thế validation server vì dữ liệu từ client không đáng tin và trạng thái nghiệp vụ có thể thay đổi giữa lúc kiểm tra và lúc ghi.

## 6. Xử lý HttpErrorResponse mà không che lỗi lập trình

Trong Angular, `HttpClient` thông thường phát `HttpErrorResponse` khi request thất bại ở tầng HTTP/giao tiếp. Có thể phân loại lỗi dựa trên **hợp đồng riêng của endpoint** trước khi biến thành trạng thái UI.

Ví dụ minh họa: endpoint đặt chỗ có thể trả `409` kèm `code: 'CAPACITY_FULL'` như một từ chối domain được đặc tả; các HTTP failure khác là thất bại từ dịch vụ ở góc nhìn client. Code mẫu giả định ứng dụng đã cấu hình `provideHttpClient()`.

```ts
import { inject, Injectable } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { catchError, map, Observable, of, throwError } from 'rxjs';

type RejectionCode =
  | 'CAPACITY_FULL'
  | 'BOOKING_CLOSED'
  | 'INVALID_QUANTITY';

interface ReserveCommand {
  classId: string;
  quantity: number;
}

type ReserveReply =
  | { decision: 'confirmed'; reservationId: string }
  | { decision: 'rejected'; code: RejectionCode };

type AttemptResult =
  | { kind: 'confirmed'; reservationId: string }
  | { kind: 'rejected'; code: RejectionCode }
  | { kind: 'unavailable'; status: number | null };

@Injectable({ providedIn: 'root' })
export class ReservationApi {
  private readonly http = inject(HttpClient);

  reserve(command: ReserveCommand): Observable<AttemptResult> {
    return this.http.post<ReserveReply>('/api/reservations', command).pipe(
      map(reply => {
        if (reply.decision === 'confirmed') {
          return {
            kind: 'confirmed',
            reservationId: reply.reservationId
          } as const;
        }

        if (reply.decision === 'rejected') {
          return { kind: 'rejected', code: reply.code } as const;
        }

        // Điều kiện này chỉ dành cho response sai hợp đồng.
        throw new Error('Unknown reservation response');
      }),
      catchError((error: unknown): Observable<AttemptResult> => {
        if (error instanceof HttpErrorResponse) {
          // Chỉ dịch sang domain khi hợp đồng endpoint đã quy định.
          if (
            error.status === 409 &&
            error.error?.code === 'CAPACITY_FULL'
          ) {
            return of<AttemptResult>({
              kind: 'rejected',
              code: 'CAPACITY_FULL'
            });
          }

          if (
            error.status === 422 &&
            error.error?.code === 'INVALID_QUANTITY'
          ) {
            return of<AttemptResult>({
              kind: 'rejected',
              code: 'INVALID_QUANTITY'
            });
          }

          // Các response thiếu mã domain đã cam kết hoặc lỗi parse 2xx
          // là dấu hiệu hợp đồng bất thường, không tự gán là mất mạng.
          if (
            error.status === 409 ||
            error.status === 422 ||
            (error.status >= 200 && error.status < 300)
          ) {
            return throwError(
              () => new Error('Unexpected reservation API response')
            );
          }

          return of<AttemptResult>({
            kind: 'unavailable',
            status: error.status || null
          });
        }

        // Không âm thầm chuyển TypeError/bug thành "mất mạng".
        return throwError(() => error);
      })
    );
  }
}
```

Phân tích các tầng:

- `map` tạo `AttemptResult` từ response hợp đồng. `decision: 'rejected'` là một `next` hợp lệ.
- `catchError` chỉ chuyển **HttpErrorResponse** theo chính sách endpoint; `409 + CAPACITY_FULL` và `422 + INVALID_QUANTITY` được dịch thành từ chối nghiệp vụ.
- Nếu HTTP `409/422` thiếu mã đã cam kết, hoặc `HttpErrorResponse` xảy ra với status 2xx do parse thất bại, ví dụ coi đây là **response sai hợp đồng** cần chẩn đoán, không đoán là từ chối hợp lệ hay mất mạng.
- `status === 0` được lưu dưới dạng `null` trong ví dụ vì nó không cung cấp HTTP status thông thường. UI nên có thông báo “Không thể kết nối hoặc nhận phản hồi”; không đoán chi tiết chính xác.
- Lỗi khác loại `HttpErrorResponse` được ném lại. Đó có thể là bug ở mapper hoặc vi phạm schema: không tự retry nó bằng chính sách lỗi mạng.
- Trong dự án thật, nên bổ sung kiểm tra runtime cho response và một lớp phân loại cụ thể hơn với mã `TIMEOUT`, `OFFLINE`, `SERVER_UNAVAILABLE` khi có đủ bằng chứng.

**Giới hạn có chủ đích:** một trạng thái `unavailable` ở ví dụ này là nhóm xử lý UI khi request không thành công ở tầng HTTP, không tuyên bố rằng **mọi mã HTTP** đều thuần “lỗi đường truyền”. Ví dụ `401` có thể cần flow đăng nhập lại, `403` cần màn hình thiếu quyền, `422` cần gắn lỗi vào trường form. Mỗi endpoint phải có bảng mapping riêng theo hợp đồng sản phẩm.

### 6.1. Không phân loại mọi thứ trong một `catchError` chung

```ts
// PHẢN VÍ DỤ: biến TypeError, HTTP 503 và lỗi hợp đồng thành [].
const products$ = http.get<Product[]>('/api/products').pipe(
  map(items => items.map(item => item.name.toUpperCase())),
  catchError(() => of([]))
);
```

Nếu response thực tế thiếu `name`, phép `map` ném `TypeError`. `catchError` này vẫn trả `[]`, khiến UI tưởng truy vấn thành công nhưng rỗng. Dữ liệu sai tiếp tục tồn tại ở server, bug tiếp tục lặp và hệ thống giám sát không nhìn ra.

Cần có **phân loại trước fallback**, đồng thời giữ khả năng phục hồi cho những lỗi được phép xử lý. Nên tách mapper thuần, lớp API/adapter, state UI và logging theo nguyên nhân.

## 7. RxJS: vì sao vị trí catchError quan trọng?

Với một `FormControl.valueChanges` hoặc luồng action NgRx, ta muốn **tiếp tục nghe yêu cầu mới** sau khi một request thất bại. Nếu đặt `catchError` ở ngoài `switchMap` và trả `of(fallback)`, một lỗi HTTP có thể khiến toàn bộ luồng dài hạn kết thúc.

```ts
// PHẢN VÍ DỤ nếu muốn vẫn xử lý từ khóa mới sau lỗi.
const results$ = query$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of([]))
);
// HTTP lỗi -> fallback [] -> outer pipeline hoàn tất.
// Subscription cũ không nghe query tiếp theo.
```

Đặt xử lý lỗi ở **inner** của từng request:

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { catchError, map, of, switchMap, throwError } from 'rxjs';

type SearchState =
  | { kind: 'success'; items: readonly Product[] }
  | { kind: 'unavailable'; message: string };

const states$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(items => ({
        kind: 'success' as const,
        items
      })),
      catchError(error => {
        if (error instanceof HttpErrorResponse) {
          return of<SearchState>({
            kind: 'unavailable',
            message: 'Không thể tải dữ liệu'
          });
        }
        return throwError(() => error);
      })
    )
  )
);
```

Nếu một inner HTTP lỗi và được chuyển thành state `unavailable`, inner hoàn tất nhưng **outer vẫn tiếp tục nhận query mới**. Nếu phát hiện lỗi lập trình bị rethrow, outer sẽ lỗi và kết thúc, để hệ thống báo cáo lỗi bất ngờ. Đây là một sự lựa chọn có ý thức: nếu sản phẩm muốn tiếp tục sau lỗi contract, cần một nhánh xử lý **unexpected** rõ ràng và báo cáo cho đội phát triển, không được ngầm coi như lỗi kết nối.

### 7.1. Một nhánh state phù hợp hơn `[]` chung cho tất cả

```ts
type LoadState<T> =
  | { kind: 'idle' }
  | { kind: 'loading'; requestId: string }
  | { kind: 'success'; data: T; requestId: string }
  | { kind: 'rejected'; code: string; requestId: string }
  | { kind: 'unavailable'; requestId: string; retryable: boolean }
  | { kind: 'unexpected'; incidentId?: string };
```

State rõ ràng giúp phân biệt:
- **Không có kết quả**: `success([])`.
- **Quy tắc sản phẩm từ chối**: `rejected` với mã lý do.
- **Dịch vụ chưa sẵn sàng**: `unavailable`.
- **Lỗi bất ngờ**: `unexpected` cần theo dõi nội bộ, tránh làm lộ chi tiết.

Một số ứng dụng có thể biểu diễn `rejected` là kết quả hoàn tất của thao tác, không phải “lỗi”; điều quan trọng là không trộn nó với lỗi hạ tầng.

### 7.2. Error, complete và unsubscribe không đồng nghĩa nhau

```ts
import { finalize, interval } from 'rxjs';

const subscription = interval(1000).pipe(
  finalize(() => console.log('Đã đóng subscription'))
).subscribe();

subscription.unsubscribe(); // finalize chạy.
// Observer không tự nhận complete/error vì lệnh unsubscribe.
```

`finalize` chạy sau `complete`, `error` **và** `unsubscribe`. Vì vậy callback này phù hợp để dọn tài nguyên, ghi dấu kết thúc subscription; **không** dùng để đánh dấu “đơn hàng thành công”, “API lỗi” hoặc tự retry.

Nếu request bị `switchMap` hủy khi người dùng đổi bộ lọc, không nên tính nó như một transport failure. Cần có signal/điều kiện riêng khi muốn ghi nhận “cancelled”.

## 8. Chính sách retry phụ thuộc nguyên nhân và tính an toàn của thao tác

**Retry không phải phản xạ mặc định khi thấy error.** Đối với một từ chối nghiệp vụ dự kiến, retry với cùng yêu cầu thường không thay đổi kết quả. Đối với lỗi lập trình, retry tự động chỉ làm lặp bug. Chỉ một số lỗi vận hành tạm thời có thể có ích khi retry.

| Tình huống | Tự retry? | Lý do |
| --- | --- | --- |
| `CAPACITY_FULL` | Không | Cần chọn lớp/chỗ khác hoặc chờ trạng thái nghiệp vụ đổi |
| `INVALID_QUANTITY` | Không | Người dùng phải sửa dữ liệu |
| HTTP `503` khi tải danh sách bằng GET | Có thể, giới hạn số lần | Dịch vụ có thể phục hồi |
| HTTP `429` | Theo chính sách server | Nên tôn trọng `Retry-After` và giới hạn tốc độ |
| `status === 0` | Cân nhắc, nếu an toàn | Có thể mất kết nối, nhưng nguồn chính xác chưa biết |
| `TypeError` trong mapper | Không | Cần sửa code/hợp đồng |
| `POST` đặt chỗ timeout | Không tự retry nếu chưa có bảo đảm idempotent | Server có thể đã xử lý dù client chưa nhận response |

Ví dụ chỉ retry với vài mã HTTP tạm thời **trên một request GET**:

```ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { retry, throwError, timer } from 'rxjs';

const products$ = http.get<Product[]>('/api/products').pipe(
  retry({
    count: 2, // Tối đa hai lần thử thêm sau lần đầu.
    delay: (error: unknown, attempt: number) => {
      if (
        error instanceof HttpErrorResponse &&
        [429, 502, 503, 504].includes(error.status)
      ) {
        const delayMs = Math.min(500 * 2 ** (attempt - 1), 2_000);
        return timer(delayMs);
      }

      // Không retry lỗi không thuộc chính sách.
      return throwError(() => error);
    }
  })
);
```

Đây chỉ là ví dụ backoff. Hệ thống thật cần chính sách tổng thời gian chờ, giới hạn số request, cân nhắc `Retry-After`, trạng thái offline, khả năng hủy bằng `switchMap`/vòng đời và đo lường số lần thất bại. `retry` sẽ **resubscribe vào Observable nguồn**, nên với HTTP lạnh nó thường gửi một request mới. Đặt retry ở đúng **phạm vi từng HTTP** và trước bước chuyển lỗi thành state `unavailable`; sau khi đã bắt lỗi thành một `next` thông thường, `retry` ở ngoài không còn thấy terminal error để retry.

### 8.1. Timeout cũng cần phân loại

`timeout({ first: 5_000 })` trong RxJS có thể phát `TimeoutError` nếu không có giá trị đầu tiên trong hạn. Đây là **thất bại do chính sách chờ**, có thể hiển thị gần nhóm vận hành ở UI, nhưng không chứng minh máy chủ đã xử lý hay chưa. Mặt khác, một `TimeoutError` sinh từ luồng chờ user xác thực có thể là điều kiện nghiệp vụ của phiên chờ, không phải “mất mạng”.

```ts
import { TimeoutError, timeout, firstValueFrom } from 'rxjs';

try {
  const data = await firstValueFrom(
    http.get<Data>('/api/data').pipe(
      timeout({ first: 5_000 })
    )
  );
  useData(data);
} catch (error) {
  if (error instanceof TimeoutError) {
    showTransientError('Yêu cầu quá thời hạn chờ');
  } else {
    reportUnexpectedOrTransport(error);
  }
}
```

Các hàm `useData`, `showTransientError` và `reportUnexpectedOrTransport` ở đây là điểm tích hợp minh họa; triển khai thực tế tùy ứng dụng.

## 9. Angular Signals: state phải biểu diễn đúng lý do thất bại

`Signal` giữ giá trị đồng bộ gần nhất. Một cách triển khai giao diện là chuyển luồng trạng thái thành Signal bằng `toSignal`, thay vì để nhiều subscription tự ghi một loạt cờ boolean có thể mâu thuẫn như `isLoading`, `hasError` và `isEmpty`.

Ví dụ Angular cho thao tác tìm lớp theo từ khóa. API trả dữ liệu hoặc lỗi HTTP. Đối với tính năng chỉ đọc, trạng thái `unavailable` được phát để người dùng có thể thử lại; kết quả rỗng vẫn là `success([])`.

```ts
import { Component, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  throwError,
  timeout
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type CoursesState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; courses: readonly Course[] }
  | { kind: 'unavailable'; query: string; message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="query" aria-label="Tìm khóa học" />

    @if (state().kind === 'loading') {
      <p>Đang tìm kiếm...</p>
    } @else if (state().kind === 'unavailable') {
      <p>Không thể kết nối hoặc nhận kết quả.</p>
    } @else if (state().kind === 'success') {
      <p>Đã nhận kết quả.</p>
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  readonly state = toSignal(
    this.query.valueChanges.pipe(
      startWith(this.query.value),
      map(value => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<CoursesState>({ kind: 'idle' });
        }

        return this.http.get<Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(
          timeout({ first: 5_000 }),
          map(courses => ({
            kind: 'success',
            query,
            courses
          } as const)),
          startWith({ kind: 'loading', query } as const),
          catchError((error: unknown) => {
            if (
              error instanceof HttpErrorResponse ||
              error instanceof TimeoutError
            ) {
              return of<CoursesState>({
                kind: 'unavailable',
                query,
                message: 'Yêu cầu không hoàn tất'
              });
            }
            return throwError(() => error);
          })
        );
      })
    ),
    { initialValue: { kind: 'idle' } as CoursesState }
  );
}
```

Mỗi giá trị trạng thái đều có nghĩa rõ:

- `loading` thuộc **query đang được xử lý**.
- `success([])` nghĩa là request hoàn tất và **không tìm thấy lớp**, không phải mất mạng.
- `unavailable` là một request không có kết quả tin cậy do HTTP/timeout; UI có thể cho thử lại an toàn với GET.
- `switchMap` hủy subscription request cũ khi query mới đến, nên response cũ không được cập nhật vào state query hiện hành.
- `catchError` nằm **trong inner request**, giúp một HTTP lỗi không chặn những lần nhập tiếp theo. Nếu lỗi lập trình đi theo đường `throwError`, phải có xử lý lỗi bất ngờ ở ranh giới ứng dụng và chẩn đoán nguyên nhân; không thể xem đó là một lỗi mạng đã phục hồi.
- `toSignal` tự quản lý subscription theo injection context của component mặc định; tránh tạo thêm subscription thủ công vào cùng HTTP nguồn khi không cần.

Với tình huống thực tế cần hiển thị dữ liệu cũ trong lúc tải query mới, có thể mở rộng state bằng `previousCourses` và nhãn `stale`; không được gắn dữ liệu thuộc query A như kết quả query B.

## 10. NgRx: phân loại ở effect, cập nhật ở reducer

Trong NgRx, reducer chỉ nên nhận action và sinh state mới **một cách thuần**. Effect xử lý HTTP, phân loại kết quả và phát action. Không nên gọi HTTP hay ghi log có tác dụng phụ trong reducer.

Ví dụ action cho thao tác đặt chỗ:

```ts
import { createActionGroup, emptyProps, props } from '@ngrx/store';

export const ReservationActions = createActionGroup({
  source: 'Reservation',
  events: {
    'Reserve Requested': props<{ command: ReserveCommand }>(),
    'Reserve Confirmed': props<{ reservationId: string }>(),
    'Reserve Rejected': props<{ code: RejectionCode }>(),
    'Reserve Unavailable': props<{ message: string }>(),
    'Reserve Unexpected': emptyProps(),
    'Reset': emptyProps()
  }
});
```

Effect nhận kết quả từ service đã phân loại:

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, exhaustMap, map, of } from 'rxjs';

@Injectable()
export class ReservationEffects {
  private readonly actions$ = inject(Actions);
  private readonly reservationApi = inject(ReservationApi);

  readonly reserve$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ReservationActions.reserveRequested),
      exhaustMap(({ command }) =>
        this.reservationApi.reserve(command).pipe(
          map(result => {
            switch (result.kind) {
              case 'confirmed':
                return ReservationActions.reserveConfirmed({
                  reservationId: result.reservationId
                });

              case 'rejected':
                return ReservationActions.reserveRejected({
                  code: result.code
                });

              case 'unavailable':
                return ReservationActions.reserveUnavailable({
                  message: 'Không thể xác nhận đặt chỗ'
                });

              default:
                throw new Error('Unknown reservation outcome');
            }
          }),
          catchError((error: unknown) => {
            // Thực tế: gửi tới dịch vụ ghi nhận incident đã cấu hình.
            console.error('Unexpected reservation failure', error);
            return of(ReservationActions.reserveUnexpected());
          })
        )
      )
    )
  );
}
```

Ở đây `exhaustMap` thể hiện chính sách **bỏ qua cú gửi tiếp theo khi một lần gửi còn đang xử lý**, chỉ phù hợp nếu yêu cầu của sản phẩm chấp nhận bỏ qua thao tác trùng. Khi mọi lệnh ghi phải hoàn tất tuần tự, cần `concatMap`; không dùng `switchMap` cho thao tác ghi chỉ vì muốn hủy response cũ.

Một reducer có thể chuyển state theo action:

| State trước | Action | State sau | Điều cần tránh |
| --- | --- | --- | --- |
| `idle` | `reserveRequested` | `submitting` | Không giả định request chắc chắn thành công |
| `submitting` | `reserveConfirmed` | `confirmed(id)` | Không đồng thời gắn cờ “lỗi” |
| `submitting` | `reserveRejected` | `rejected(code)` | Không tự retry như lỗi mạng |
| `submitting` | `reserveUnavailable` | `unavailable` | Không khẳng định server đã/ chưa ghi |
| `submitting` | `reserveUnexpected` | `unexpected` | Gắn incident, không giả làm mất mạng |
| Bất kỳ state phù hợp | `reset` | `idle` | Không để response cũ ghi vào phiên thao tác mới nếu còn chạy |

Đối với `reserveRequested` có thể phát nhiều lần hoặc người dùng chuyển màn hình, có thể gắn `requestId`/`idempotencyKey` vào action và kiểm tra trong reducer để response không thuộc lượt hiện hành không ghi đè state. Ở ví dụ trên, lỗi bất ngờ được **ghi nhận và chuyển thành action `reserveUnexpected`**, để effect vẫn nghe các yêu cầu sau mà bug không bị báo sai là lỗi mạng. Trong hệ thống thật, dùng dịch vụ báo lỗi/incident có lọc dữ liệu nhạy cảm thay `console.error`; reducer cần xử lý action này thành state `unexpected`. Không dùng `catchError(() => of(reserveUnavailable()))` cho mọi lỗi vì nó làm mất phân loại.

## 11. Lỗi trong subscribe callback và lỗi ngoài Observable

Một điểm dễ nhầm: exception trong callback `next` của **observer do ứng dụng truyền vào `subscribe`** không phải cách hợp lệ để source gửi thông báo `error`. Nó không được `catchError` đặt ở phía **trước `subscribe`** xử lý như lỗi từ mapper trong pipeline.

```ts
import { catchError, of } from 'rxjs';

of({ id: 'x' }).pipe(
  catchError(() => of({ id: 'fallback' }))
).subscribe({
  next: value => {
    // PHẢN VÍ DỤ: ném lỗi trong callback observer.
    throw new Error('bug in UI callback');
  },
  error: error => {
    console.error('Observable error:', error);
  }
});
```

Bắt lỗi ở đúng biên: code xử lý data thuần nên nằm trong `map`/hàm biến đổi có kiểm thử; side effect UI phải có quản lý lỗi của ứng dụng. Đừng trông chờ `catchError` upstream “bảo hiểm” cho mọi exception bất kỳ sau subscription.

Tương tự, Promise được gọi trong `tap(async () => ...)` không được RxJS chờ theo cách tự động; rejection của Promise ấy không nhất thiết đi theo kênh `error` của Observable. Nếu cần điều phối một tác vụ bất đồng bộ theo vòng đời luồng, dùng toán tử flattening phù hợp như `concatMap`/`switchMap` và một Observable/Promise có chính sách hủy cụ thể.

## 12. Kiểm thử phân loại lỗi và chuyển đổi trạng thái

Một suite tốt phải xác nhận **đúng loại và hành động của từng lỗi**, không chỉ mong đợi “có thông báo màu đỏ”. Có thể tách kiểm thử hàm phân loại thuần, HttpClient testing và luồng RxJS khi các request chồng lấn.

### 12.1. Phân loại theo hợp đồng endpoint

Giả sử một helper định nghĩa chính sách:

```ts
import { HttpErrorResponse } from '@angular/common/http';

type FailureKind = 'rejected' | 'transport' | 'unexpected';

function classifyReservationFailure(error: unknown): FailureKind {
  if (!(error instanceof HttpErrorResponse)) {
    return 'unexpected';
  }

  if (
    error.status === 409 &&
    error.error?.code === 'CAPACITY_FULL'
  ) {
    return 'rejected';
  }

  if (
    error.status === 422 &&
    error.error?.code === 'INVALID_QUANTITY'
  ) {
    return 'rejected';
  }

  if (
    error.status === 409 ||
    error.status === 422 ||
    (error.status >= 200 && error.status < 300)
  ) {
    return 'unexpected';
  }

  return 'transport';
}
```

Kiểm thử:

```ts
it('nhận diện 409 có mã domain đã quy định', () => {
  const error = new HttpErrorResponse({
    status: 409,
    error: { code: 'CAPACITY_FULL' }
  });

  expect(classifyReservationFailure(error)).toBe('rejected');
});

it('xử lý 503 như lỗi vận hành phía dịch vụ', () => {
  const error = new HttpErrorResponse({ status: 503 });

  expect(classifyReservationFailure(error)).toBe('transport');
});

it('nhận diện validation 422 đã được đặc tả', () => {
  const error = new HttpErrorResponse({
    status: 422,
    error: { code: 'INVALID_QUANTITY' }
  });

  expect(classifyReservationFailure(error)).toBe('rejected');
});

it('không đoán mã domain khi 409 thiếu hợp đồng', () => {
  const error = new HttpErrorResponse({
    status: 409,
    error: { code: 'UNKNOWN_CONFLICT' }
  });

  expect(classifyReservationFailure(error)).toBe('unexpected');
});

it('không trá hình lỗi code thành lỗi mạng', () => {
  expect(
    classifyReservationFailure(new TypeError('undefined.id'))
  ).toBe('unexpected');
});
```

Một HTTP `409` không có `code: 'CAPACITY_FULL'` **không tự động được phân loại là hết chỗ**. Khi thêm mã domain mới, cập nhật hợp đồng và test tương ứng.

### 12.2. Lỗi một request không dừng luồng thao tác mới

```ts
import {
  HttpErrorResponse
} from '@angular/common/http';
import {
  Subject,
  catchError,
  map,
  of,
  switchMap,
  throwError
} from 'rxjs';

it('vẫn nhận query mới sau lỗi HTTP của một inner', () => {
  const query$ = new Subject<'old' | 'new'>();
  const old$ = new Subject<string>();
  const latest$ = new Subject<string>();
  const states: string[] = [];

  const subscription = query$.pipe(
    switchMap(query =>
      (query === 'old' ? old$ : latest$).pipe(
        map(value => 'success:' + value),
        catchError(error =>
          error instanceof HttpErrorResponse
            ? of('unavailable')
            : throwError(() => error)
        )
      )
    )
  ).subscribe(state => states.push(state));

  query$.next('old');
  old$.error(new HttpErrorResponse({ status: 503 }));

  query$.next('new');
  latest$.next('fresh');

  expect(states).toEqual(['unavailable', 'success:fresh']);
  subscription.unsubscribe();
});
```

Test khẳng định `catchError` trong inner giữ outer sống sau lỗi. Một test khác nên phát query B **trước khi** request A trả, rồi cho A trả muộn; `switchMap` phải không chuyển response A tới subscriber hiện hành.

### 12.3. Kiểm thử hủy không bị đếm là lỗi

```ts
import { Subject, finalize, switchMap } from 'rxjs';

it('hủy request cũ chỉ chạy teardown của request đó', () => {
  const requests$ = new Subject<'A' | 'B'>();
  const a$ = new Subject<number>();
  const b$ = new Subject<number>();
  const result: number[] = [];
  const cleaned: string[] = [];
  const errored: string[] = [];

  const sub = requests$.pipe(
    switchMap(key =>
      (key === 'A' ? a$ : b$).pipe(
        finalize(() => cleaned.push(key))
      )
    )
  ).subscribe({
    next: value => result.push(value),
    error: error => errored.push(String(error))
  });

  requests$.next('A');
  requests$.next('B'); // Hủy subscription A.
  a$.next(1);
  b$.next(2);

  expect(result).toEqual([2]);
  expect(cleaned).toEqual(['A']);
  expect(errored).toEqual([]);

  sub.unsubscribe();
  expect(cleaned).toEqual(['A', 'B']);
});
```

`finalize` chạy cho A do unsubscribe; không có `error` được phát cho observer chỉ vì đổi từ A sang B. Nếu hệ thống đo số “request lỗi”, cần tránh cộng cả lượt đã hủy vào nhóm lỗi vận hành.

### 12.4. Các ca cần thêm trong dự án Angular

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Response `200` với `decision: 'rejected'` | State `rejected`, không kích hoạt retry |
| `409 + CAPACITY_FULL` theo hợp đồng | Hiển thị lý do hết chỗ; không coi là mất mạng |
| `409` thiếu mã dự kiến | Không đoán lý do; ghi nhận response khác hợp đồng |
| `status === 0` | UI hiển thị lỗi kết nối chung, không khẳng định nguyên nhân cụ thể |
| `503` trên GET | Retry có giới hạn/backoff rồi báo lỗi nếu hết lần thử |
| `POST` timeout | Không tự gửi lại khi chưa có idempotency hoặc cơ chế đối soát |
| JSON sai schema | Bắt lỗi contract, báo cáo; không biến thành `success([])` |
| Request A bị hủy, response đến muộn | Không ghi đè state của B |
| Component bị destroy | Subscription dừng; callback muộn không đổi state |
| NgRx reducer nhận `reserveRejected` | Chuyển đúng state, selector hiển thị đúng dữ kiện |
| Một inner lỗi, yêu cầu mới đến | Effect/luồng UI còn nhận yêu cầu mới nếu đó là lỗi đã xử lý |
| Lỗi lập trình trong `map` | Được chẩn đoán như unexpected, không retry lặp |

## 13. Bài thực hành: phân loại lỗi của màn hình giữ chỗ

Một ứng dụng Angular cho phép giữ chỗ trong lớp học. Người dùng gửi `POST /api/reservations` với `{classId, quantity}`. Hợp đồng API giả định:

- Thành công: `201` và body `{decision:'confirmed',reservationId:'r-17'}`.
- Lớp hết chỗ: `409` và body `{code:'CAPACITY_FULL',remaining:0}`.
- Số lượng không hợp lệ: `422` và body `{code:'INVALID_QUANTITY',field:'quantity'}`.
- Dịch vụ tạm ngừng: `503`.
- Mất kết nối/trình duyệt không có HTTP response thông thường: Angular trả `HttpErrorResponse` với `status: 0`.
- Đôi lúc client mapper viết sai và đọc `reply.booking.id` khi body chỉ có `reservationId`.
- Sau khi nhấn đặt chỗ, người dùng có thể đóng dialog hoặc nhấn lại nhanh.
- **Không có đảm bảo idempotency của POST** trong đề bài.

**Yêu cầu:**

1. Phân loại sáu tình huống theo **nghiệp vụ, vận hành, lập trình** hoặc **hủy có chủ đích**, và nêu hành động UI phù hợp.
2. Thiết kế `ReservationState` phân biệt `idle`, `submitting`, `confirmed`, `rejected`, `unavailable` và `unexpected`.
3. Đề xuất nơi dịch `409/422` sang mã domain và nơi xử lý `503/status 0`.
4. Quyết định có tự retry `POST` khi `503` hay timeout không; giải thích bằng khả năng server đã xử lý nhưng client chưa có kết quả.
5. Nếu một request lỗi rồi người dùng nhập lại, `catchError` cần đặt ở đâu để luồng thao tác mới còn được lắng nghe?
6. Nếu dialog bị đóng giữa request, `finalize` chạy. Điều này có chứng minh đặt chỗ đã thất bại không?
7. Viết một kịch bản test chứng minh bug `reply.booking.id` không bị báo sai là “hết chỗ” hoặc “mất mạng”.

### Tự đối chiếu

| Tình huống | Phân loại đúng theo giả định đề | Phản hồi |
| --- | --- | --- |
| `201 + confirmed` | Thành công nghiệp vụ | Hiển thị mã đặt chỗ |
| `409 + CAPACITY_FULL` | Từ chối nghiệp vụ | Hiển thị đã hết chỗ, cho chọn lớp khác |
| `422 + INVALID_QUANTITY` | Validation nghiệp vụ | Gắn lỗi vào trường quantity |
| `503` | Thất bại vận hành/dịch vụ | Thông báo tạm thời không thể xác nhận, cân nhắc kiểm tra trạng thái |
| `status: 0` | Thất bại giao tiếp chưa rõ nguyên nhân | Thông báo chưa thể xác nhận; không đoán server đã xử lý chưa |
| Truy cập `reply.booking.id` sai | Lỗi lập trình/hợp đồng | Báo cáo bug, không chuyển thành kết quả nghiệp vụ giả |
| Dialog đóng, subscription bị hủy | Hủy có chủ đích | Dọn subscription, không coi đó là response thành công/thất bại |

Một kiểu trạng thái:

```ts
type ReservationState =
  | { kind: 'idle' }
  | { kind: 'submitting'; requestId: string }
  | { kind: 'confirmed'; reservationId: string }
  | { kind: 'rejected'; code: 'CAPACITY_FULL' | 'INVALID_QUANTITY' }
  | { kind: 'unavailable'; message: string; status?: number }
  | { kind: 'unexpected'; incidentId?: string };
```

Service/adapter hiểu hợp đồng API để chuyển `409/422` sang domain; effect hoặc service điều phối request phát state/action tương ứng. Reducer và Signal hiển thị từng nhánh. Không retry một lệnh `POST` không có bảo đảm chống tạo trùng chỉ vì timeout; cần đối soát hoặc idempotency. `catchError` ở inner giữ khả năng xử lý thao tác tiếp theo đối với những lỗi đã chuyển thành dữ liệu trạng thái. `finalize` chạy cả khi hủy, không phải chứng cứ server đã hay chưa đặt chỗ.

Test lỗi mapper nên cố ý trả body đã quy định rồi chạy qua hàm biến đổi lỗi `reply.booking.id`, xác nhận nó tạo một lỗi bất ngờ/contract được ghi nhận và **không** phát state `rejected('CAPACITY_FULL')` hoặc `unavailable`. Sau khi sửa mapper, test trả mã `reservationId` đúng và chuyển thành `confirmed`.

## 14. Checklist khi review lỗi trong Angular Reactive Programming

Trước khi chấp nhận một pipeline hoặc action/effect xử lý lỗi, hãy kiểm tra:

- **Lý do thất bại là gì?** Quy tắc nghiệp vụ từ chối, giao tiếp không hoàn thành, hay code/contract sai?
- Có đang phân loại chỉ bằng HTTP status mà bỏ qua mã domain và hợp đồng endpoint không?
- `next({kind:'rejected'})` có bị hiểu nhầm là RxJS `error` không? Ngược lại, mọi `error` có bị ép thành “mạng lỗi” không?
- API trả mảng rỗng là `success([])` hay response hoàn tất rỗng? UI có diễn giải chính xác không?
- Lỗi lập trình có bị `catchError(() => of(fallback))` âm thầm che thành thành công không?
- Retry có giới hạn thời gian/số lần, backoff và điều kiện an toàn, đặc biệt với lệnh ghi không idempotent không?
- `catchError` nằm ở inner hay outer? Sau một HTTP lỗi, luồng input/action có còn hoạt động như mong muốn không?
- Hủy bằng `switchMap` hoặc `takeUntilDestroyed` có bị đếm thành lỗi hay thành công qua `finalize` không?
- State `idle/loading/success/rejected/unavailable/unexpected` có đủ để tránh các cờ boolean mâu thuẫn không?
- Action NgRx, reducer, selector và Signal có giữ đúng trách nhiệm? Request ID có bảo vệ response cũ không?
- Logging có giữ được mã lỗi và ngữ cảnh cần thiết nhưng không phơi thông tin bí mật lên UI không?
- Test có chứng minh **sửa dữ liệu**, **thử lại an toàn**, **phát hiện bug** và **hủy đúng vòng đời** cho từng loại tình huống không?

**Nguyên tắc ghi nhớ:** **lỗi nghiệp vụ** là một quyết định có ý nghĩa trong sản phẩm, **lỗi transport/vận hành** nói rằng ta chưa có kết quả đáng tin cậy từ tác vụ, còn **lỗi lập trình** báo hiệu một giả định hoặc hợp đồng bị vi phạm cần được sửa. RxJS `error` chỉ là một kênh thông báo kết thúc; nó không tự xác định loại lỗi. Khi phân loại đúng, Angular có thể hiển thị trạng thái thích hợp, hủy request cũ, retry có kiểm soát và kiểm thử các chuyển đổi trạng thái mà không che giấu lỗi quan trọng.
