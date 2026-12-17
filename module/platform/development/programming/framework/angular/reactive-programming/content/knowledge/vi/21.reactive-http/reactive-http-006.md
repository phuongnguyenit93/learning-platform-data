# Chọn concatMap, mergeMap hoặc exhaustMap cho thao tác ghi

Một màn hình Angular có nút **Lưu bản nháp**, nút **Tải tệp** và nút **Đặt hàng**. Ba nút đều gửi HTTP tạo hoặc thay đổi dữ liệu trên server, nhưng yêu cầu nghiệp vụ khác nhau:

- Hai lần nhấn **Lưu thay đổi tuần tự** có thể phải được thực thi **đúng thứ tự**, không để lệnh sau ghi đè lệnh trước.
- Ba tệp **độc lập** có thể tải **song song**, miễn số request đồng thời được giới hạn để bảo vệ tài nguyên.
- Khi người dùng nhấn **Đặt hàng** liên tục trong lúc yêu cầu đầu tiên còn chạy, UI muốn **không khởi động thêm** yêu cầu thứ hai.

Dùng cùng một `switchMap` cho cả ba việc là một lỗi thiết kế dễ gặp. `switchMap` unsubscribe request cũ khi event mới đến, trong khi thao tác ghi có thể **đã được server nhận và thực thi**. Việc client hủy theo dõi không bảo đảm dữ liệu server được rollback. Thay vào đó, hãy chọn `concatMap`, `mergeMap` hoặc `exhaustMap` từ **hợp đồng nghiệp vụ** của từng lệnh ghi.

Bài thuộc chương **HTTP phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là **ba chính sách điều phối mutation HTTP**, tác động lên request và response, cách xử lý lỗi, thời gian sống của luồng, bảo vệ thao tác ghi bằng server protocol và kiểm thử.

> **Phạm vi:** ví dụ sử dụng Angular `HttpClient`, RxJS 7, Angular Signals và NgRx Effects theo cách dùng phổ biến hiện nay. Tên API và cấu hình phải được đối chiếu với package version thực cài. Các endpoint, command và idempotency key chỉ là **hợp đồng API minh họa**: backend của ứng dụng phải thực sự hỗ trợ chúng; không được cho rằng thêm một header phía client tự biến request thành giao dịch an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả `concatMap`, `mergeMap` và `exhaustMap` như ba **chính sách tiếp nhận và thực thi command**, không chỉ là ba toán tử ánh xạ.
2. Chọn operator dựa vào yêu cầu **không mất lệnh**, **thứ tự bắt đầu/kết thúc**, **mức đồng thời** và **có cho phép bỏ lần nhấn khi đang bận không**.
3. Đọc timeline outer event → inner HTTP subscribe → response/complete và giải thích request nào được gửi, chờ hoặc bị bỏ.
4. Phân biệt `unsubscribe` với hủy nghiệp vụ trên server; dùng request ID, idempotency key và optimistic concurrency phù hợp.
5. Đặt `catchError` ở **bên trong inner** để một HTTP error không kết thúc luồng lệnh dài hạn.
6. Viết service Angular quản lý thao tác ghi bằng `Subject` và `takeUntilDestroyed`, giới hạn queue/owner thích hợp.
7. Dùng `mergeMap(..., concurrency)` cho nhiều upload độc lập, `exhaustMap` cho submit một yêu cầu khi đang bận và `concatMap` cho update tuần tự.
8. Viết NgRx Effect phát action success/failure theo từng request ID, tránh mất action khi inner lỗi.
9. Kiểm thử bằng `TestScheduler`, fake HTTP và `HttpTestingController` để chứng minh **lệnh nào được gửi**, thứ tự, giới hạn đồng thời, hành vi khi lỗi và teardown.

## 2. Trước khi chọn operator: “thao tác ghi” nghĩa là gì?

`HttpClient.post/put/patch/delete` thường trả về **Observable lạnh**. Gọi method chỉ tạo mô tả request; **subscribe** mới làm request chạy:

```ts
import { HttpClient } from '@angular/common/http';

interface Receipt {
  id: string;
  revision: number;
}

function saveDraft(http: HttpClient): void {
  const request$ = http.patch<Receipt>(
    '/api/drafts/draft-1',
    { title: 'Bản nháp mới' }
  );

  // Tới đây chưa gửi HTTP.
  request$.subscribe(receipt => console.log(receipt.id)); // Gửi HTTP #1.
  request$.subscribe(receipt => console.log(receipt.id)); // Gửi HTTP #2.
}
```

Việc subscribe hai lần vào cùng một Observable lạnh có thể tạo **hai request ghi độc lập**, kể cả payload giống nhau. Vì vậy thao tác ghi phải có một **owner** rõ ràng (component-scoped store, application command bus, NgRx Effect hoặc service chuyên trách); không vừa subscribe thủ công vừa đưa cùng `request$` vào `AsyncPipe` rồi vô tình nhân đôi mutation.

### 2.1. Ba loại lệnh phổ biến

| Nghiệp vụ | Ý nghĩa của hai event A, B | Chọn ban đầu |
| --- | --- | --- |
| Hai thao tác cập nhật số lượng trên **cùng draft** phải được áp dụng tuần tự | Cần **A rồi B**, không bỏ B | `concatMap` |
| Upload ba file độc lập | Cần **cả A, B, C**, có thể hoàn thành khác thứ tự | `mergeMap`, giới hạn concurrency |
| Đặt hàng khi user bấm nhiều lần lúc đang gửi | Khi A chưa xong, B là lần bấm **không được nhận**, không được xếp hàng | `exhaustMap` |
| Người dùng sửa giá trị mới nhất trong thanh tìm kiếm GET | Chỉ kết quả query mới còn liên quan | `switchMap`, **không phải bài toán ghi** |
| Gửi hai lệnh thanh toán khác nhau và **không được làm mất một lệnh nào** | Không thể âm thầm bỏ B | Command queue/NgRx + backend protocol; chọn operator theo thứ tự và độ đồng thời |
| Cập nhật hai entity hoàn toàn độc lập | Có thể chạy cùng lúc | `mergeMap` nếu backend xử lý độc lập an toàn |

Một thao tác nhìn giống nhau ở UI vẫn có thể cần policy khác tùy hợp đồng server. Ví dụ “Lưu” có thể là **ghi đè toàn bộ snapshot** hoặc **append một command delta**. Với ghi đè snapshot, `mergeMap` có thể gây *lost update* nếu request gửi sau hoàn tất trước và request cũ tới muộn ghi đè dữ liệu.

### 2.2. Ba câu hỏi quyết định

1. **Mọi event phải được xử lý không?** Nếu có, loại `exhaustMap` cho luồng đó.
2. **Thứ tự áp dụng có quan trọng không?** Nếu có, dùng `concatMap` hoặc mô hình queue/sequence có xác nhận.
3. **Cho phép bao nhiêu request đang chạy cùng lúc?** Nếu các lệnh độc lập, cân nhắc `mergeMap` với giới hạn `concurrent`.

Đừng chọn operator theo tốc độ “thường nhanh nhất”. Operator quy định **sự đúng đắn của workflow**.

## 3. So sánh nhanh ba operator

| Tính chất | `concatMap` | `mergeMap` | `exhaustMap` |
| --- | --- | --- | --- |
| Khi outer phát command mới lúc inner cũ còn chạy | **Xếp hàng** | **Bắt đầu thêm** nếu còn slot, ngược lại xếp hàng với `concurrent` | **Bỏ command mới** |
| Số inner hoạt động đồng thời | 1 | Mặc định không giới hạn; có thể giới hạn | 1 |
| Mọi outer command có được nhận? | Có, nếu subscription còn sống và queue có cơ hội xử lý | Có, nếu subscription còn sống và có tài nguyên | **Không** |
| Thứ tự HTTP subscribe | Thứ tự outer đã nhận | Thứ tự outer khi có slot; nhiều lệnh overlap | Chỉ những lệnh đến khi rảnh |
| Thứ tự HTTP complete/response | Tuần tự đối với inner hữu hạn | Không bảo đảm | Theo những lệnh đã nhận, không phải mọi lần click |
| Khi inner không bao giờ complete | Queue bị chặn | Có thể chiếm slot, giới hạn concurrency sẽ chặn queue | Mọi event đến sau bị bỏ mãi |
| Hành vi khi inner error chưa catch | Outer có thể error và ngừng xử lý command sau | Tương tự | Tương tự |
| Use case | Patch tuần tự cùng resource, hàng đợi lệnh | Upload/tác vụ độc lập, batching có giới hạn | Single-flight submit, tránh double-click |
| Rủi ro chính | Queue tích tụ, latency, mất pending khi owner destroy | Race/out-of-order, quá tải, lost update | **Mất event hợp lệ**, bận vô hạn |

**Cả ba đều là higher-order mapping:** mỗi outer emission được biến thành một inner Observable; khác biệt nằm ở việc **khi nào và có nên subscribe inner**. Một inner HTTP bình thường phát response rồi complete; nếu interceptor hoặc adapter tạo stream không complete, cần kiểm tra lại giả định.

## 4. Một timeline chung để thấy rõ hệ quả

Cho ba lệnh ghi độc lập được phát từ outer event:

- **A** tại **t = 0 ms**, nếu được subscribe sẽ trả response và complete **100 ms sau khi bắt đầu**.
- **B** tại **t = 20 ms**, hoàn tất **40 ms sau khi bắt đầu**.
- **C** tại **t = 40 ms**, hoàn tất **30 ms sau khi bắt đầu**.
- Outer hoàn tất tại **t = 50 ms**. Thời gian hoàn tất ở đây là **tương đối theo lúc được subscribe**, không cố định từ lúc click.

Ta giả sử mỗi inner trả **một response** rồi complete và không lỗi.

### 4.1. `concatMap`: tất cả lệnh chạy tuần tự

```text
Thời gian (ms): 0       20      40      50         100     140     170
Outer:          A-------B-------C-------|
Inner A:        [--------------------------------------A✓]
Inner B:                                               [-------B✓]
Inner C:                                                       [-----C✓]
Output:                                                A✓      B✓      C✓|
```

- A được subscribe ngay tại 0, complete tại 100.
- B tới t=20 nhưng **chờ**. Sau A complete, B bắt đầu tại 100, complete tại 140.
- C tới t=40 nhưng **chờ**. Sau B complete, C bắt đầu tại 140, complete tại 170.
- Output: **A@100, B@140, C@170**, complete@170.
- Dù outer đã complete@50, `concatMap` vẫn xử lý queue rồi mới complete.

### 4.2. `mergeMap`: tất cả có thể hoạt động đồng thời

```text
Thời gian (ms): 0       20      40      60  70                    100
Outer:          A-------B-------C----| 
Inner A:        [----------------------------------------------------A✓]
Inner B:                [----------------B✓]
Inner C:                        [------------C✓]
Output:                                 B✓  C✓                     A✓|
```

- A bắt đầu@0, response@100.
- B bắt đầu@20, response@60.
- C bắt đầu@40, response@70.
- Output: **B@60, C@70, A@100**, complete@100.
- **Tất cả request đã được gửi**, nhưng response không theo thứ tự click. Nếu cả ba cùng ghi **một snapshot** trên server, đây có thể là lỗi dữ liệu.

### 4.3. `exhaustMap`: chỉ nhận A trong thời gian busy

```text
Thời gian (ms): 0       20      40      50                     100
Outer:          A-------B-------C-------|
Inner A:        [----------------------------------------------A✓]
B:              đến khi A đang chạy -> bỏ
C:              đến khi A đang chạy -> bỏ
Output:                                                        A✓|
```

- A bắt đầu@0, complete@100.
- B@20 và C@40 **không được xếp hàng**; projection của hai lệnh ấy thường không được gọi.
- Output **A@100**, complete@100.
- Khi A complete, `exhaustMap` có thể nhận event **mới** đến sau đó nếu outer vẫn hoạt động; nó **không quay lại thực hiện B/C đã bỏ**.

### 4.4. Bảng đối chiếu có thể dùng để viết test

| Operator | Request HTTP thực sự được subscribe | Response theo thứ tự | Lệnh bị bỏ? | Kết thúc |
| --- | --- | --- | --- | --- |
| `concatMap` | A@0, B@100, C@140 | A@100, B@140, C@170 | Không | t=170 |
| `mergeMap` mặc định | A@0, B@20, C@40 | B@60, C@70, A@100 | Không | t=100 |
| `exhaustMap` | A@0 | A@100 | **B và C** | t=100 |

Chỉ dựa vào output cuối không đủ kiểm thử. Phải đo **subscription time** để phát hiện request nào bị bỏ hoặc request nào chạy song song.

## 5. `concatMap`: khi thứ tự và không mất command là yêu cầu

Một form cho phép hai thao tác “tăng số lượng sản phẩm” trên **cùng** giỏ hàng. Backend nhận command **atomic delta** và có idempotency key, thay vì nhận hai snapshot cũ có thể ghi đè nhau.

```ts
import { Subject, concatMap, map, catchError, of } from 'rxjs';

interface QuantityCommand {
  draftId: string;
  commandId: string;
  sku: string;
  delta: number;
}

interface QuantityReceipt {
  commandId: string;
  serverQuantity: number;
  revision: number;
}

// Trong service có api: DraftApi; cần subscriber sở hữu pipeline.
readonly commands$ = new Subject<QuantityCommand>();

readonly results$ = this.commands$.pipe(
  concatMap(command =>
    this.api.applyDelta(command).pipe(
      map(receipt => ({
        kind: 'success' as const,
        commandId: command.commandId,
        receipt
      })),
      catchError(() =>
        of({
          kind: 'error' as const,
          commandId: command.commandId
        })
      )
    )
  )
);
```

Nếu A và B được phát nhanh:

```ts
commands$.next({ draftId: 'D1', commandId: 'A', sku: 'BOOK-1', delta: 1 });
commands$.next({ draftId: 'D1', commandId: 'B', sku: 'BOOK-1', delta: 1 });
```

`concatMap` không subscribe HTTP B cho đến khi HTTP A **hoàn tất**. Điều này bảo vệ thứ tự **trong cùng một pipeline/subscription**, nhưng không tạo mutex giữa hai tab browser, hai component độc lập, hai instance app hoặc nhiều server workers. Backend vẫn cần atomic update, sequence/expected version hoặc transaction phù hợp.

### 5.1. Vì sao `concatMap` không tự bảo đảm “giao đủ mọi lệnh”?

Nó **giữ queue trong bộ nhớ**, không phải hàng đợi bền vững. Các command còn chờ có thể mất khi:

- Component/service sở hữu subscription bị destroy.
- Tab reload, browser crash hoặc ứng dụng bị kill.
- Inner đầu tiên không bao giờ complete, khiến queue chờ mãi.
- Outer nhận lỗi chưa được xử lý và toàn pipeline bị kết thúc.
- Số event tới nhanh hơn tốc độ phục vụ, queue tăng không giới hạn.

Với lệnh bắt buộc không được mất (thanh toán, đặt hàng hợp lệ, ghi audit), cần protocol server, xác nhận, idempotency key, trạng thái pending/retry và có thể lưu queue bền vững theo chính sách bảo mật. `concatMap` chỉ giải quyết **serialization của các inner Observable còn sống trong một process**.

### 5.2. Chọn tài nguyên cần tuần tự hóa

Nếu hai thao tác vào **hai giỏ độc lập**, việc xếp hàng tất cả bằng một `concatMap` toàn ứng dụng có thể không cần thiết. Một kiến trúc nâng cao có thể partition theo `draftId`, mỗi nhóm serial riêng:

```ts
import { groupBy, mergeMap, concatMap } from 'rxjs';

// Trong owner lâu dài có quản lý số nhóm và vòng đời:
const result$ = commands$.pipe(
  groupBy(command => command.draftId),
  mergeMap(group$ =>
    group$.pipe(
      concatMap(command => api.applyDelta(command))
    )
  )
);
```

**Cảnh báo:** `groupBy` giữ tài nguyên của mỗi nhóm; outer sống dài hạn với vô số `draftId` có thể tích tụ group không đóng. Cần duration/group eviction/lifecycle thích hợp trước khi dùng ở production. Đối với bài toán nhỏ, **một queue theo một editor instance** rõ ràng và ít rủi ro hơn.

## 6. `mergeMap`: ghi song song cho công việc độc lập

Một màn hình upload ba tệp khác nhau. Ta muốn gửi cả ba nhưng không dùng quá nhiều băng thông và socket:

```ts
import { Subject, mergeMap, map, catchError, of } from 'rxjs';

interface UploadCommand {
  uploadId: string;
  file: File;
}

interface UploadReceipt {
  uploadId: string;
  fileId: string;
}

readonly uploads$ = new Subject<UploadCommand>();

readonly uploadEvents$ = this.uploads$.pipe(
  mergeMap(
    command =>
      this.api.upload(command.file, command.uploadId).pipe(
        map(receipt => ({
          kind: 'success' as const,
          uploadId: command.uploadId,
          receipt
        })),
        catchError(() =>
          of({
            kind: 'error' as const,
            uploadId: command.uploadId
          })
        )
      ),
    3 // Chỉ tối đa 3 inner đang chạy cùng lúc.
  )
);
```

Đối với `mergeMap(project, 3)`:

- Ba upload đầu có thể chạy đồng thời.
- Upload thứ tư trở đi chờ một slot trống, không bị bỏ như `exhaustMap`.
- Upload số 3 có thể thành công trước upload số 1; **đó là hợp đồng bình thường**.
- Nếu một inner không bao giờ kết thúc, nó chiếm một slot. Nên có timeout/giám sát tải lên theo yêu cầu.
- Concurrency là giới hạn **trong một subscription**, không phải giới hạn tổng cho tất cả tab/người dùng.

### 6.1. Bẫy quan trọng: không dùng mergeMap mù cho cập nhật cùng entity

Giả sử hai request là:

```text
A: PUT /api/profile { name: "Tên mới A" }    bắt đầu trước, phản hồi chậm.
B: PUT /api/profile { name: "Tên mới B" }    bắt đầu sau, phản hồi nhanh.
```

Nếu server áp dụng B rồi sau đó A, **giá trị cuối có thể trở lại A**, trái với ý định người dùng. `mergeMap` không hứa thứ tự xử lý trên server. `concatMap` giúp client không bắt đầu B trước khi A hoàn tất, nhưng backend vẫn phải giải quyết request từ các client khác bằng concurrency control.

Muốn dùng `mergeMap` an toàn, cần biết các request **độc lập thực sự** hoặc backend có điều kiện phiên bản, transaction, idempotency và quy tắc giải quyết xung đột phù hợp.

### 6.2. Progress event thay vì một body response

Upload có thể cần `HttpClient.post(..., { observe:'events', reportProgress:true })`. Khi đó inner phát **nhiều `HttpEvent`** trước khi complete, và slot concurrency chỉ được giải phóng khi inner kết thúc. Đừng nhầm emission progress đầu tiên với việc upload đã hoàn tất.

```ts
import { HttpEvent, HttpEventType } from '@angular/common/http';

const events$ = http.post<UploadReceipt>(
  '/api/files',
  formData,
  { observe: 'events', reportProgress: true }
);

events$.subscribe((event: HttpEvent<UploadReceipt>) => {
  if (event.type === HttpEventType.UploadProgress && event.total) {
    const percent = Math.round(100 * event.loaded / event.total);
    console.log('Progress:', percent);
  }

  if (event.type === HttpEventType.Response) {
    console.log('Receipt:', event.body);
  }
});
```

Đây là ví dụ riêng cho biểu diễn progress; trong ứng dụng thực hãy nối nó vào **pipeline được owner subscribe một lần**, dùng state `pending/progress/success/error`. Một số backend/transport không hỗ trợ báo cáo upload progress; không được dùng `loaded === total` thay cho server receipt.

## 7. `exhaustMap`: single-flight, bỏ lần gửi khi đang bận

Với nút Đặt hàng, yêu cầu UX thường là: khi một HTTP POST đang chạy, những lần nhấn tiếp theo **không tạo thêm request**. `exhaustMap` khớp chính sách này:

```ts
import { Subject, exhaustMap, map, catchError, of, startWith } from 'rxjs';

interface SubmitOrderCommand {
  draftId: string;
  idempotencyKey: string;
}

type SubmitState =
  | { kind: 'idle' }
  | { kind: 'saving'; draftId: string }
  | { kind: 'success'; orderId: string }
  | { kind: 'error'; message: string };

readonly submitClicks$ = new Subject<SubmitOrderCommand>();

readonly submitStates$ = this.submitClicks$.pipe(
  exhaustMap(command =>
    this.api.placeOrder(command).pipe(
      map(order => ({
        kind: 'success' as const,
        orderId: order.id
      })),
      catchError(() =>
        of<SubmitState>({
          kind: 'error',
          message: 'Không thể xác nhận đơn hàng'
        })
      ),
      startWith({
        kind: 'saving',
        draftId: command.draftId
      } as const)
    )
  )
);
```

Khi A đang active, B và C **không được đưa vào hàng đợi**. Sau khi A complete/error đã xử lý, lần click **mới** tiếp theo có thể được nhận. Nếu form bị chỉnh sửa trong lúc A chạy và user bấm B, B bị bỏ; hãy **khóa UI**, hiển thị trạng thái rõ ràng và xác định có cần cho user chỉnh sửa/đổi ý hay không.

### 7.1. Đừng đồng nhất single-flight với exactly-once

`exhaustMap` chỉ ngăn **lệnh trùng trong cửa sổ một inner đang chạy của một subscription**. Nó không ngăn:

- Người dùng gửi lại sau khi inner complete.
- Hai tab/thiết bị gửi cùng nghiệp vụ.
- App reconnect rồi gửi lại vì không biết server đã xử lý chưa.
- HTTP client timeout trong khi server đã tạo đơn.

Để tránh tạo **hai đơn cho một ý định**, server cần idempotency key hoặc unique business constraint. Một **logical operation** phải dùng **cùng idempotency key khi retry cùng ý định**, không tạo ID mới cho mỗi lần thử lại rồi đòi server deduplicate.

### 7.2. Khi request bị treo, UI có thể “không bấm được mãi”

Vì `exhaustMap` bỏ event trong lúc inner chưa hoàn tất, một Promise/Observable không complete có thể khiến mọi click sau bị bỏ. Với HTTP, cần timeout, kết quả lỗi và cách đối soát:

```ts
import { timeout, catchError, of } from 'rxjs';

const guarded$ = api.placeOrder(command).pipe(
  timeout({ first: 10_000 }),
  catchError(error =>
    of({
      kind: 'unknown' as const,
      reason: error
    })
  )
);
```

**Lưu ý:** timeout tại client chỉ giải phóng vòng đợi RxJS; không chứng minh server chưa tạo đơn. Với thanh toán/đặt hàng, trạng thái **unknown** cần tra cứu `idempotencyKey`/trạng thái đơn qua backend trước khi cho phép gửi một **ý định mới**. Không tự “retry bằng key khác” chỉ vì timeout.

## 8. Vì sao không mặc định chọn `switchMap` cho POST/PUT/PATCH/DELETE?

`switchMap` phù hợp với tìm kiếm GET khi chỉ quan tâm query mới nhất. Nhưng với thao tác ghi:

```ts
// PHẢN VÍ DỤ cho lệnh ghi bắt buộc:
saveClicks$.pipe(
  switchMap(command => http.post('/api/orders', command))
);
```

Giả sử A đã gửi request và server bắt đầu xử lý. Khi B đến, `switchMap` unsubscribe request A ở phía client rồi gửi B. Server **có thể vẫn xử lý A**, nên:

- UI không nhận receipt của A dù A đã ghi thành công.
- B có thể ghi đè A hoặc tạo thêm entity.
- Người dùng tưởng A bị hủy và nhấn thêm, tạo mutation trùng.
- Lỗi A không được báo qua subscriber đã bị unsubscribe.

Không có toán tử RxJS nào tự cung cấp **transaction rollback** trên server. Nếu một thao tác ghi thực sự mang ngữ nghĩa “chỉ snapshot mới nhất có giá trị”, backend cần **version/ETag, sequence number hoặc last-write-wins có kiểm soát**. Ngay cả khi chọn `switchMap` cho autosave trong những điều kiện ấy, phải giải thích rằng client cancellation ≠ server rollback.

### 8.1. Retry làm tăng nguy cơ gửi trùng

`retry(2)` trên một HTTP mutation là **subscribe lại**, có thể gửi request lại. Với lệnh không idempotent, một response bị thất lạc không có nghĩa request đầu chưa thành công. Retry chỉ an toàn khi:

1. Request mang **idempotency key ổn định** cho cùng một logical operation.
2. Backend xác định cách trả lại kết quả cho key đã xử lý.
3. Retry có giới hạn và backoff; trạng thái unknown có thể đối soát.
4. Không áp dụng retry vô hạn cho lỗi validation/permission/409 conflict.

## 9. Lỗi trong inner phải được chuyển thành kết quả có ý nghĩa

Một lỗi HTTP chưa được catch thường làm **toàn Observable chain** error và đóng subscription. Với event stream đến từ nút bấm hoặc NgRx Actions dài hạn, điều đó khiến **các thao tác về sau không còn người nghe**.

### 9.1. Vị trí sai: `catchError` bên ngoài flattening

```ts
// PHẢN VÍ DỤ: request A lỗi làm outer bị kết thúc.
clicks$.pipe(
  concatMap(command => api.write(command)),
  catchError(() => of({ kind: 'error' }))
);
// Sau khi phát fallback error, toàn pipeline thường complete.
// Click B sau đó không còn được xử lý.
```

### 9.2. Vị trí đúng: xử lý lỗi từng command

```ts
import { concatMap, map, catchError, of } from 'rxjs';

const results$ = clicks$.pipe(
  concatMap(command =>
    api.write(command).pipe(
      map(receipt => ({
        kind: 'success' as const,
        commandId: command.id,
        receipt
      })),
      catchError(error =>
        of({
          kind: 'failure' as const,
          commandId: command.id,
          retryable: isTransientError(error)
        })
      )
    )
  )
);
```

Giả định `isTransientError` là helper theo hợp đồng API, không phải mọi lỗi đều có thể retry. Khi A lỗi, inner **đóng và trả failure như một giá trị**; `concatMap` có thể bắt đầu B đang chờ. Tương tự, `mergeMap` giải phóng slot và `exhaustMap` trở về trạng thái có thể nhận event tiếp theo.

### 9.3. Fail-fast hay tiếp tục queue?

Với `concatMap`, mặc định khi bắt lỗi thành failure và complete inner, queue vẫn chạy. Điều này **không phải lúc nào cũng đúng nghiệp vụ**:

- Nếu B phụ thuộc vào thành công của A, không được áp dụng B sau khi A thất bại mà không đối soát.
- Nếu A và B là hai delta độc lập, tiếp tục queue có thể hợp lý.
- Nếu lỗi là unauthorized/logout, phải chặn command thuộc phiên cũ và reset/hủy queue theo chính sách auth.
- Nếu server trả **409 Conflict**, cần tải state mới và reconcile trước khi gửi tiếp, thay vì tự cho là lỗi mạng và retry mù.

Chọn chính sách fail-fast/continue/reconcile tại **command coordinator** và thể hiện bằng state rõ ràng. Một `catchError(() => of(null))` bỏ hết thông tin lỗi có thể khiến UI báo sai rằng đã lưu thành công.

### 9.4. `finalize` không phải bằng chứng “đã hủy”

`finalize` chạy trên **complete, error và unsubscribe**. Nếu dùng nó để tắt spinner, kết hợp với `tap`/state outcome để phân biệt nguyên nhân. Đừng ghi audit “user canceled” chỉ vì `finalize` đã được gọi.

## 10. Angular ví dụ hoàn chỉnh: hàng đợi bản nháp theo component

Ta xây dựng một store cho **mỗi editor**. Nó nhận command cập nhật số lượng, gửi qua `concatMap`, giữ log trạng thái nhỏ cho UI và dọn subscription khi component thật sự bị destroy. Backend **giả định** hỗ trợ atomic delta và `Idempotency-Key`, trả receipt chứa revision.

### 10.1. API service

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface QuantityCommand {
  draftId: string;
  commandId: string;
  sku: string;
  delta: number;
}

export interface QuantityReceipt {
  draftId: string;
  commandId: string;
  sku: string;
  serverQuantity: number;
  revision: number;
}

@Injectable({ providedIn: 'root' })
export class DraftApi {
  private readonly http = inject(HttpClient);

  applyDelta(command: QuantityCommand): Observable<QuantityReceipt> {
    return this.http.patch<QuantityReceipt>(
      '/api/drafts/' + encodeURIComponent(command.draftId) + '/quantity',
      { sku: command.sku, delta: command.delta },
      {
        headers: {
          'Idempotency-Key': command.commandId
        }
      }
    );
  }
}
```

Việc dùng header có ý nghĩa **chỉ khi backend đã định nghĩa cách kiểm tra key**, phạm vi key (theo user/tenant/operation) và trả cùng receipt khi nhận lại key trùng. `delta` phải được validate, phân quyền và thực thi atomic ở server; không nhận giá/đơn vị tiền từ client như bằng chứng đáng tin.

### 10.2. Store có source command và state theo event

```ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  concatMap,
  map,
  of,
  startWith
} from 'rxjs';
import {
  DraftApi,
  QuantityCommand,
  QuantityReceipt
} from './draft-api';

type DraftWriteEvent =
  | { kind: 'queued'; commandId: string }
  | { kind: 'sending'; commandId: string }
  | {
      kind: 'success';
      commandId: string;
      receipt: QuantityReceipt;
    }
  | { kind: 'error'; commandId: string };

@Injectable()
export class OrderedDraftStore {
  private readonly api = inject(DraftApi);
  private readonly destroyRef = inject(DestroyRef);

  private readonly commands$ = new Subject<QuantityCommand>();
  private readonly _events = signal<readonly DraftWriteEvent[]>([]);
  readonly events = this._events.asReadonly();

  readonly lastEvent = computed(() => this._events().at(-1) ?? null);

  constructor() {
    this.commands$.pipe(
      concatMap(command =>
        this.api.applyDelta(command).pipe(
          map(receipt => ({
            kind: 'success' as const,
            commandId: command.commandId,
            receipt
          })),
          catchError(() =>
            of<DraftWriteEvent>({
              kind: 'error',
              commandId: command.commandId
            })
          ),
          startWith({
            kind: 'sending',
            commandId: command.commandId
          } as const)
        )
      ),
      // Đặt ở SAU concatMap để destroy đóng cả outer và inner.
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(event => {
      this._events.update(events =>
        [...events, event].slice(-100)
      );
    });
  }

  enqueue(command: QuantityCommand): void {
    if (!command.commandId || command.delta === 0) return;

    // Snapshot command bất biến, không tham chiếu form object mutable.
    const snapshot: QuantityCommand = { ...command };

    this._events.update(events => [
      ...events,
      { kind: 'queued', commandId: snapshot.commandId }
    ].slice(-100));

    this.commands$.next(snapshot);
  }
}
```

Ở đây `startWith({kind:'sending'})` nằm **trong inner**, nên B chỉ phát `sending` khi A đã complete và B thật sự được subscribe. Sự kiện `queued` được ghi ngay lúc nhận command, để người dùng phân biệt “đã xếp hàng” với “đang gửi”.

`_events` là nhật ký **hiển thị giới hạn 100 mục**, không phải durable audit; đừng dùng nó để quyết định giao dịch nào đã được server nhận. Queue của `concatMap` vẫn có thể dài hơn 100; trong production cần giới hạn command backlog và UI/cảnh báo tương ứng, không để người dùng tạo vô số lệnh chờ.

### 10.3. Component sở hữu store

```ts
import { Component, inject, input } from '@angular/core';
import {
  OrderedDraftStore
} from './ordered-draft-store';

@Component({
  selector: 'app-quantity-editor',
  standalone: true,
  providers: [OrderedDraftStore],
  template: `
    <button (click)="addOne()">Thêm một sản phẩm</button>

    @if (store.lastEvent(); as latest) {
      <p>Trạng thái lệnh {{ latest.commandId }}:
        {{ latest.kind }}
      </p>
    }
  `
})
export class QuantityEditorComponent {
  readonly store = inject(OrderedDraftStore);
  readonly draftId = input.required<string>();
  readonly sku = input.required<string>();

  addOne(): void {
    this.store.enqueue({
      draftId: this.draftId(),
      commandId: crypto.randomUUID(),
      sku: this.sku(),
      delta: 1
    });
  }
}
```

`crypto.randomUUID()` được gọi khi user click trong browser để tạo ID lệnh mẫu; trên môi trường không hỗ trợ API này, nên thay bằng ID generator được cung cấp qua DI. **Khi retry cùng logical command, phải giữ nguyên `commandId`**, không gọi generator lại. Backend có thể cấp ID lệnh/phiên để phục vụ idempotency thay cho client.

### 10.4. Thời gian sống của queue thuộc editor

Khi `QuantityEditorComponent` bị destroy, `DestroyRef` của `OrderedDraftStore` làm `takeUntilDestroyed` unsubscribe toàn pipeline. Request HTTP đang chạy ở client có thể bị abort và **các command còn chờ sẽ không được gửi**. Điều đó có thể phù hợp cho draft tạm thời, nhưng **không phù hợp** với quy trình cần bảo đảm mọi lệnh đã được người dùng xác nhận.

Nếu queue cần tiếp tục khi view đóng, chuyển command owner lên **scope nghiệp vụ dài hơn** (route/feature/root) và có chính sách logout/tenant, hoặc giao nhiệm vụ cho backend. Không chỉ chuyển `providedIn:'root'` rồi quên chuyện dữ liệu phiên A còn ở đó khi user B đăng nhập.

## 11. Angular single-flight checkout với `exhaustMap` và `toSignal`

Bài toán: nút “Xác nhận đơn” không gửi thêm HTTP trong lúc lệnh đầu còn hoạt động. Ở đây `toSignal` subscribe ngay khi component được tạo và cung cấp state cho template; không cần `subscribe` thủ công chỉ để render.

```ts
import {
  Component,
  Injectable,
  inject,
  input
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  exhaustMap,
  map,
  of,
  startWith
} from 'rxjs';

interface PlaceOrderCommand {
  draftId: string;
  idempotencyKey: string;
}

interface OrderReceipt {
  id: string;
}

type PlaceOrderState =
  | { kind: 'idle' }
  | { kind: 'saving' }
  | { kind: 'success'; receipt: OrderReceipt }
  | { kind: 'error' };

@Injectable({ providedIn: 'root' })
export class OrderApi {
  private readonly http = inject(HttpClient);

  placeOrder(command: PlaceOrderCommand) {
    return this.http.post<OrderReceipt>(
      '/api/orders',
      { draftId: command.draftId },
      {
        headers: { 'Idempotency-Key': command.idempotencyKey }
      }
    );
  }
}

@Component({
  selector: 'app-place-order',
  standalone: true,
  template: `
    <button
      [disabled]="state().kind === 'saving'"
      (click)="submit()"
    >
      Xác nhận đơn
    </button>
    @if (state(); as vm) {
      @if (vm.kind === 'saving') {
        <p>Đang gửi yêu cầu...</p>
      } @else if (vm.kind === 'success') {
        <p>Đã nhận xác nhận: {{ vm.receipt.id }}</p>
      } @else if (vm.kind === 'error') {
        <p>Chưa xác nhận được đơn; hãy kiểm tra trạng thái.</p>
      }
    }
  `
})
export class PlaceOrderComponent {
  private readonly api = inject(OrderApi);
  private readonly clicks$ = new Subject<PlaceOrderCommand>();

  // Cả hai input do workflow parent cung cấp.
  readonly draftId = input.required<string>();
  readonly operationKey = input.required<string>();

  readonly state = toSignal(
    this.clicks$.pipe(
      exhaustMap(command =>
        this.api.placeOrder(command).pipe(
          map(receipt => ({
            kind: 'success' as const,
            receipt
          })),
          catchError(() =>
            of<PlaceOrderState>({ kind: 'error' })
          ),
          startWith({ kind: 'saving' } as const)
        )
      )
    ),
    { initialValue: { kind: 'idle' } as PlaceOrderState }
  );

  submit(): void {
    this.clicks$.next({
      draftId: this.draftId(),
      idempotencyKey: this.operationKey()
    });
  }
}
```

**Giả định bảo mật:** `operationKey` gắn với một logical order attempt do workflow tạo và giữ ổn định khi retry/đối soát. Không dùng một key cố định cho mọi đơn của cùng khách hàng. Server phải kiểm tra quyền và key trùng; UI không được tự coi response lỗi/timeout là “chưa tạo đơn” khi server có thể đã commit.

`[disabled]` là phản hồi UX; `exhaustMap` mới là chính sách chặn event khi inner active trong stream này. Nếu có đường gọi `submit()` từ bàn phím hoặc code khác, những event bổ sung trong lúc busy vẫn bị bỏ. Sau success, có thể cần **khóa terminal business state** để không cho tạo đơn thứ hai từ cùng draft, thay vì chỉ rely vào exhaustMap khi request đã complete.

## 12. NgRx Effects: mỗi action cần một chính sách rõ

NgRx Effect subscribe vào action stream; `ofType` chọn các action liên quan và higher-order operator điều phối HTTP. Cả ba operator đều phù hợp tùy nghiệp vụ, nhưng phải **phát success/failure action** cho mỗi command được nhận theo hợp đồng.

### 12.1. `concatMap` cho chỉnh sửa tuần tự

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  concatMap,
  map,
  of
} from 'rxjs';

@Injectable()
export class DraftEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(DraftApi);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(DraftActions.quantityChangeRequested),
      concatMap(({ command }) =>
        this.api.applyDelta(command).pipe(
          map(receipt =>
            DraftActions.quantityChangeSucceeded({
              commandId: command.commandId,
              receipt
            })
          ),
          catchError(() =>
            of(DraftActions.quantityChangeFailed({
              commandId: command.commandId
            }))
          )
        )
      )
    )
  );
}
```

`DraftActions` là nhóm action của ứng dụng, giả định đã được định nghĩa và payload tương ứng. Nếu mỗi action bắt buộc tạo một request, `concatMap` giữ thứ tự ở **cùng một effect subscription**. Nếu lỗi command A phải dừng cả workflow, không được mù quáng xử lý B sau failure; hãy đưa chính sách nghiệp vụ vào coordinator/reducer.

### 12.2. `mergeMap` cho upload độc lập

```ts
readonly upload$ = createEffect(() =>
  this.actions$.pipe(
    ofType(FileActions.uploadRequested),
    mergeMap(
      ({ uploadId, file }) =>
        this.api.upload(file, uploadId).pipe(
          map(receipt =>
            FileActions.uploadSucceeded({ uploadId, receipt })
          ),
          catchError(() =>
            of(FileActions.uploadFailed({ uploadId }))
          )
        ),
      3
    )
  )
);
```

Ví dụ là một property trong effect class đã inject `Actions`, API và import `mergeMap`; `FileActions` cũng là API ứng dụng minh họa. NgRx reducer phải lưu result **theo uploadId**, không dùng một biến global `lastUploadReceipt` rồi coi response đến sau là của file hiện hành.

### 12.3. `exhaustMap` cho một lần submit đang hoạt động

```ts
readonly submit$ = createEffect(() =>
  this.actions$.pipe(
    ofType(OrderActions.submitRequested),
    exhaustMap(({ command }) =>
      this.api.placeOrder(command).pipe(
        map(receipt =>
          OrderActions.submitSucceeded({
            commandId: command.idempotencyKey,
            receipt
          })
        ),
        catchError(() =>
          of(OrderActions.submitFailed({
            commandId: command.idempotencyKey
          }))
        )
      )
    )
  )
);
```

Action submit thứ hai trong lúc request đầu active **không được xử lý**, kể cả khi action đã được dispatch tới Store. Vì vậy reducer/UX cần nhất quán: không gắn trạng thái `queued` cho mọi `submitRequested` nếu effect thực tế dùng `exhaustMap` bỏ event ấy. Nếu thao tác không được phép mất, **đừng chọn exhaustMap**.

### 12.4. Feature state và login scope

NgRx Effects có thể được đăng ký ở root hoặc feature/route tùy cấu hình. Nếu effect được đặt ở root, việc component bị destroy **không tự hủy** request/queue của effect. Điều này có thể là chủ ý, nhưng khi user logout hoặc đổi tenant phải bảo đảm action/command mang đúng scope và response không làm ô nhiễm state của người dùng mới.

Không dùng một `filter(isLoggedIn)` đứng trước `concatMap` rồi kết luận mọi command đã queue thuộc session cũ sẽ tự bị hủy. Queue đã nhận có thể vẫn chạy; cần chính sách **cancel/drain/reject** rõ ràng, guard request ID/session generation ở reducer và bảo vệ backend.

## 13. Cancellation, logout và owner lifecycle cho thao tác ghi

`takeUntilDestroyed` là cách gắn subscription vào vòng đời Angular:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { concatMap } from 'rxjs';

// Trong một service/component sở hữu commands$ và api:
private readonly destroyRef = inject(DestroyRef);

constructor() {
  this.commands$.pipe(
    concatMap(command => this.api.applyDelta(command)),
    takeUntilDestroyed(this.destroyRef)
  ).subscribe();
}
```

Đặt `takeUntilDestroyed` **sau flattening** nếu muốn destroy đóng cả outer và inner. Nếu đặt trước, outer có thể complete nhưng inner đang hoạt động vẫn được chờ tới lúc complete, tùy operator. Đây là khác biệt giữa **complete của outer** và **unsubscribe toàn chain**.

### 13.1. Đóng view có được phép bỏ các lệnh đã nhận?

| Loại workflow | View destroy thì làm gì? |
| --- | --- |
| Preview/thay đổi nháp chưa cam kết | Có thể hủy yêu cầu đang chạy và bỏ queue nếu người dùng đồng ý |
| Đặt hàng đã xác nhận | Không được xem destroy UI là “hủy đơn”; phải đối soát trạng thái server |
| Upload tệp cho một form có thể bỏ | Có thể hủy và cleanup theo chính sách, thông báo tệp chưa hoàn tất |
| Audit hoặc mutation bắt buộc xử lý | Dùng owner lâu hơn, durable queue hoặc backend job, không phụ thuộc view |
| Mutation riêng tư khi logout | Ngừng nhận response scope cũ, reset state và xử lý các lệnh pending theo hợp đồng nghiệp vụ |

**Quan trọng:** `HttpClient` thường abort in-flight request khi unsubscribe ở client, nhưng server có thể đã thực thi mutation. Đừng dùng `cancelled === true` từ HTTP testing để khẳng định transaction trên server đã rollback.

### 13.2. Không dùng `toObservable(lastCommandSignal)` làm hàng đợi ghi

`toObservable` biểu diễn **giá trị Signal đã ổn định**, có thể gộp một loạt `signal.set(...)` trong cùng lượt Angular effect. Nếu ba lệnh A/B/C cần được xử lý đủ, dùng **event stream** như `Subject`/NgRx Actions. Signals/`computed` vẫn hữu ích để hiển thị **trạng thái hiện hành** của queue, nhưng không thay thế event log.

## 14. Kiểm thử RxJS bằng timeline ảo: khác biệt nhìn thấy ngay

`TestScheduler` cho phép kiểm tra output thuần RxJS mà không cần đồng hồ thật. Ví dụ outer phát `a` tại frame 0, `b` tại frame 2, `c` tại frame 6 và complete frame 7. Mỗi inner được subscribe sẽ emit tại **+3 frame** rồi complete tại **+4 frame**.

```text
outer:     a-b---c|
inner:     ---x|

A: nếu start@0 thì emit@3, complete@4.
B: nếu start@2 thì emit@5, complete@6.
C: nếu start@6 thì emit@9, complete@10.
```

### 14.1. Marble test cả ba chính sách

```ts
import { TestScheduler } from 'rxjs/testing';
import { concatMap, mergeMap, exhaustMap } from 'rxjs';

it('concat/merge/exhaust xử lý outer A/B/C đúng chính sách', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const commands$ = hot('a-b---c|');
    const request = (key: string) =>
      cold('---x|', { x: key.toUpperCase() });

    expectObservable(
      commands$.pipe(concatMap(request))
    ).toBe('---a---b---c|', {
      a: 'A', b: 'B', c: 'C'
    });

    expectObservable(
      commands$.pipe(mergeMap(request))
    ).toBe('---a-b---c|', {
      a: 'A', b: 'B', c: 'C'
    });

    expectObservable(
      commands$.pipe(exhaustMap(request))
    ).toBe('---a-----c|', {
      a: 'A', c: 'C'
    });
  });
});
```

Giải thích frame:

| Operator | A | B | C | Hoàn tất |
| --- | --- | --- | --- | --- |
| `concatMap` | start@0, emit@3, complete@4 | start@4, emit@7, complete@8 | start@8, emit@11, complete@12 | frame 12 |
| `mergeMap` | emit@3 | emit@5 | emit@9 | frame 10 |
| `exhaustMap` | emit@3, complete@4 | B đến@2 nên **bị bỏ** | C start@6, emit@9, complete@10 | frame 10 |

Test này dùng **các event outer tường minh**. Nó không thay cho test Angular scheduling của `toObservable(signal)`; nếu outer đến từ nhiều lần `Signal.set` trong cùng lượt, có thể không có đủ ba emission để operator xử lý.

### 14.2. Kiểm thử subscription thay vì chỉ nhìn output

Với workflow ghi, test marble output nên bổ sung assertion:

- `concatMap`: inner B **không được subscribe** trước khi A complete.
- `mergeMap`: A và B có thể cùng active; completion đảo thứ tự vẫn phải ánh xạ response về đúng ID.
- `exhaustMap`: inner B **không bao giờ được subscribe** nếu đến trong lúc A active.
- Khi outer subscriber unsubscribe, mọi inner active thuộc subscription đó bị teardown.
- Nếu một inner error nhưng đã `catchError` bên trong, các action sau vẫn được nhận.

`TestScheduler.expectSubscriptions` có thể khẳng định frame subscribe/unsubscribe cho từng cold observable nếu cần; `HttpTestingController` cung cấp bằng chứng tương tự cho số HTTP request thực sự.

## 15. Kiểm thử HTTP bằng `HttpTestingController`

Các test sau dùng Angular TestBed và `provideHttpClientTesting()`; chúng không kết nối server thật. Trước test, cấu hình HTTP providers theo đúng thứ tự:

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  Subject,
  concatMap,
  mergeMap,
  exhaustMap
} from 'rxjs';

let http: HttpClient;
let httpMock: HttpTestingController;

beforeEach(() => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  http = TestBed.inject(HttpClient);
  httpMock = TestBed.inject(HttpTestingController);
});

afterEach(() => httpMock.verify());
```

**Mỗi test có TestBed mới**, nên request và subscription của test trước không đi sang test sau.

### 15.1. Test `concatMap`: B chưa gửi trước khi A hoàn tất

```ts
it('xếp hàng B tới khi A hoàn tất', () => {
  const clicks$ = new Subject<string>();
  const receipts: string[] = [];

  const sub = clicks$.pipe(
    concatMap(id =>
      http.post<{ id: string }>('/api/drafts/quantity', { id })
    )
  ).subscribe(receipt => receipts.push(receipt.id));

  clicks$.next('A');
  clicks$.next('B');

  const requestA = httpMock.expectOne(r =>
    r.url === '/api/drafts/quantity' &&
    r.body.id === 'A'
  );

  // Đã match request A ra khỏi danh sách pending của mock.
  // B vẫn chưa được gửi nên không có request khác.
  httpMock.expectNone('/api/drafts/quantity');

  requestA.flush({ id: 'A' });

  const requestB = httpMock.expectOne(r =>
    r.url === '/api/drafts/quantity' &&
    r.body.id === 'B'
  );
  requestB.flush({ id: 'B' });

  expect(receipts).toEqual(['A', 'B']);
  sub.unsubscribe();
});
```

Phép thử xác nhận **số request theo thời điểm**. Nếu chỉ kiểm tra receipt A,B mà không assert “B chưa gửi trước A”, một implementation song song có thể vô tình qua khi backend hoàn tất theo thứ tự thuận lợi.

### 15.2. Test `mergeMap`: hai request cùng active, response đảo thứ tự

```ts
it('mergeMap gửi đồng thời và giữ ID theo receipt', () => {
  const clicks$ = new Subject<string>();
  const receipts: string[] = [];

  const sub = clicks$.pipe(
    mergeMap(id =>
      http.post<{ id: string }>('/api/uploads', { id })
    )
  ).subscribe(receipt => receipts.push(receipt.id));

  clicks$.next('A');
  clicks$.next('B');

  const requestA = httpMock.expectOne(r =>
    r.url === '/api/uploads' && r.body.id === 'A'
  );
  const requestB = httpMock.expectOne(r =>
    r.url === '/api/uploads' && r.body.id === 'B'
  );

  requestB.flush({ id: 'B' });
  requestA.flush({ id: 'A' });

  expect(receipts).toEqual(['B', 'A']); // Hoàn tất không giữ thứ tự.
  sub.unsubscribe();
});
```

Test thêm `mergeMap(..., 2)` với A, B, C: trước khi A/B complete, không có request C; khi B complete, C mới được subscribe, dù A vẫn còn hoạt động.

### 15.3. Test `exhaustMap`: lần nhấn trong lúc bận không tạo request

```ts
it('exhaustMap bỏ B khi A đang hoạt động', () => {
  const clicks$ = new Subject<string>();
  const receipts: string[] = [];

  const sub = clicks$.pipe(
    exhaustMap(id =>
      http.post<{ id: string }>('/api/orders', { id })
    )
  ).subscribe(receipt => receipts.push(receipt.id));

  clicks$.next('A');
  const requestA = httpMock.expectOne(r =>
    r.url === '/api/orders' && r.body.id === 'A'
  );

  clicks$.next('B');
  httpMock.expectNone('/api/orders'); // B bị bỏ.

  requestA.flush({ id: 'A' });

  clicks$.next('C'); // A đã complete; C được nhận.
  const requestC = httpMock.expectOne(r =>
    r.url === '/api/orders' && r.body.id === 'C'
  );
  requestC.flush({ id: 'C' });

  expect(receipts).toEqual(['A', 'C']);
  sub.unsubscribe();
});
```

Trong ví dụ, `requestA` đã được lấy ra bằng `expectOne` nên `expectNone` chỉ kiểm tra request **chưa được match**. Test xác nhận B không gửi, **không** chứng minh server có idempotency hay app đảm bảo exactly-once ở nhiều tab.

### 15.4. Test một inner lỗi mà outer vẫn sống

```ts
import { catchError, of, map } from 'rxjs';

it('bắt lỗi từng request để click tiếp theo vẫn chạy', () => {
  const clicks$ = new Subject<string>();
  const seen: string[] = [];

  const sub = clicks$.pipe(
    concatMap(id =>
      http.post<{ id: string }>('/api/drafts', { id }).pipe(
        map(receipt => 'OK:' + receipt.id),
        catchError(() => of('ERROR:' + id))
      )
    )
  ).subscribe(value => seen.push(value));

  clicks$.next('A');
  const requestA = httpMock.expectOne('/api/drafts');
  requestA.flush('Service unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  clicks$.next('B');
  const requestB = httpMock.expectOne('/api/drafts');
  requestB.flush({ id: 'B' });

  expect(seen).toEqual(['ERROR:A', 'OK:B']);
  sub.unsubscribe();
});
```

Nếu `catchError` nằm ngoài `concatMap`, lỗi A có thể kết thúc outer và B không được gửi. Test này nên đi kèm test 409 Conflict và xử lý reconcile nếu nghiệp vụ B phụ thuộc vào A.

### 15.5. Test teardown khi component destroy là bài test khác

Ba test HTTP ở trên dùng `Subject` và `Subscription` trực tiếp, không tạo component. Chúng chứng minh policy flattening, **không chứng minh** `DestroyRef` được gắn đúng scope. Với `OrderedDraftStore` hoặc component checkout thực tế, bổ sung TestBed:

1. Tạo fixture và đảm bảo service đã inject/subscribe.
2. Phát lệnh A, dùng `HttpTestingController.expectOne` bắt request đang chạy.
3. Hủy fixture trước khi flush; assert `request.cancelled === true` (trong HTTP testing backend).
4. Với `concatMap`, phát B khi A đang chạy, destroy trước completion; B không được gửi vì queue đã bị unsubscribe.
5. Không gọi `fixture.detectChanges()` sau destroy. Chỉ assert teardown và state service còn tham chiếu ở test nếu cần, không điều khiển UI đã bị hủy.

**Test cancel ở client không chứng minh server đã hoàn tác mutation**, nhất là POST thanh toán hoặc tạo đơn.

## 16. Các phản ví dụ dễ gây lỗi production

### 16.1. Dùng `exhaustMap` cho mọi thao tác lưu

```ts
saveDraftChanges$.pipe(exhaustMap(save));
```

Nếu mỗi lần thay đổi là một delta hợp lệ phải lưu, các delta phát khi request đầu còn đang chạy sẽ **mất hẳn**. `exhaustMap` chỉ đúng nếu nghiệp vụ chủ động **không chấp nhận thêm lệnh trong thời gian busy**.

### 16.2. Dùng `mergeMap` cho PUT ghi đè cùng resource

```ts
updates$.pipe(mergeMap(snapshot =>
  http.put('/api/profile', snapshot)
));
```

Hai snapshot có thể hoàn tất và được áp dụng trái thứ tự. Nếu request có cùng resource và thứ tự quan trọng, serial hóa hoặc dùng optimistic concurrency/version kiểm soát server.

### 16.3. Dùng `concatMap` cho queue vô hạn

```ts
continuousEvents$.pipe(
  concatMap(event => neverCompletingInner(event))
);
```

Một inner không complete khiến mọi event sau nằm trong queue; nếu upstream phát liên tục, bộ nhớ có thể tăng. Cần timeout/heartbeat và quyết định nghiệp vụ khi inner treo; không chỉ “thêm concatMap là an toàn”.

### 16.4. Đặt `catchError` bên ngoài tất cả lệnh

Một request lỗi làm subscription dài hạn chết, các click sau không được xử lý. Bắt lỗi từng inner hoặc điều phối dừng workflow có chủ đích, có UI state rõ ràng.

### 16.5. Chỉ tắt nút là đủ chặn duplicate

`[disabled]` giúp UX, nhưng code khác có thể gọi handler, multi-tab vẫn có thể gửi hoặc mạng có thể retry. Dùng single-flight policy ở stream **và** idempotency ở backend.

### 16.6. Lưu mọi command vào một Signal rồi `toObservable`

`toObservable(signal(lastCommand))` là cầu nối của **snapshot state**, có thể coalesce nhiều lần cập nhật. Nó không bảo đảm phát từng command A/B/C. Với mutation có nghĩa event, dùng `Subject` hoặc NgRx Actions.

### 16.7. Không gắn response với request ID

`mergeMap` trả response không theo thứ tự. Nếu reducer cứ gán `lastResult = response` mà không biết `uploadId`/`draftId`, UI có thể gắn kết quả B vào progress A. Cần ID trong action và state keyed phù hợp.

### 16.8. Coi HTTP unsubscribe là giao dịch đã bị hủy

Abort phía client không phải rollback phía server. Với write quan trọng, trạng thái sau timeout/cancel có thể là **unknown**, đòi kiểm tra server theo idempotency key.

### 16.9. Scope queue sai so với state

Một queue component sẽ mất khi view destroy; một queue root có thể còn lệnh user A sau logout. Chọn vòng đời owner, reset/cancel theo auth scope và guard reducer/response ID khi chuyển phiên.

### 16.10. Retry vô điều kiện cho mutation

Retry có thể tạo bản ghi trùng khi request đầu đã commit nhưng response thất lạc. Phải kết hợp idempotency key, phân loại lỗi và phương án đối soát trạng thái trên server.

## 17. Bài thực hành: ba workflow, một bảng sự kiện

Một ứng dụng Angular có ba luồng command **độc lập**:

- **Draft:** ba lệnh cập nhật số lượng A, B, C trên cùng `draftId='D1'`, tất cả đều phải lưu **theo thứ tự**.
- **Uploads:** ba tệp X, Y, Z không phụ thuộc nhau, được phép gửi tối đa **hai HTTP đồng thời**.
- **Checkout:** người dùng nhấn `Submit` lần 1, lần 2 và lần 3 trước khi request đầu hoàn tất; sản phẩm muốn **chỉ chấp nhận lần 1 khi đang bận**.

Đối với luồng draft, cho thời điểm:

| Command | Outer event | Thời gian từ lúc HTTP subscribe đến response + complete |
| --- | --- | --- |
| A | 0 ms | 100 ms |
| B | 20 ms | 40 ms |
| C | 40 ms | 30 ms |

Outer complete tại 50 ms. Với upload, thứ tự completion có thể đảo bất kỳ; với checkout, lần nhấn thứ hai và thứ ba đều đến khi lần đầu đang chờ phản hồi.

### 17.1. Câu hỏi

1. Chọn `concatMap`/`mergeMap`/`exhaustMap` cho ba luồng, giải thích vì sao operator còn lại sai hợp đồng nghiệp vụ.
2. Với draft, ghi **thời điểm HTTP subscribe và complete** của A/B/C nếu dùng operator đúng.
3. Nếu draft vô tình dùng `mergeMap`, response đến theo thứ tự nào từ dữ kiện trên? Điều gì xảy ra nếu API ghi đè snapshot cùng entity?
4. Với upload giới hạn concurrency=2, nếu X và Y đang chạy, Z được gửi ngay hay đợi? Khi Y hoàn tất trước X, Z bắt đầu lúc nào?
5. Với checkout, nếu lần nhấn thứ hai chứa địa chỉ mới mà bị bỏ, UI phải thông báo/khóa phần nào? Backend cần cơ chế nào để chống tạo trùng đơn?
6. Cho biết vì sao `catchError` nên nằm ở inner và khi nào không được tiếp tục B sau A failure.
7. Nếu người dùng đóng editor tại t=50 ms, queue `concatMap` sẽ tiếp tục tự động không? Phải chọn owner nào nếu lệnh bắt buộc hoàn thành?
8. Viết ít nhất bốn test: marble flattening, HTTP chỉ gửi A trước B, HTTP upload đồng thời và response đảo thứ tự, checkout bỏ click B, lỗi A rồi B vẫn hoạt động.
9. Nếu timeout khi đặt hàng, có thể tự retry bằng idempotency key mới không? Vì sao?
10. Nếu logout user A và login user B trên cùng runtime, queue root của A và reducer response cần có guard gì?

### 17.2. Tự đối chiếu

**Lựa chọn:**

| Luồng | Operator | Lý do |
| --- | --- | --- |
| Draft D1 | `concatMap` | Chạy đủ ba command theo thứ tự |
| Upload | `mergeMap(project, 2)` | Song song tối đa hai inner, không bỏ file |
| Checkout single-flight | `exhaustMap` | Bỏ lần nhấn khi đang bận, nhưng phải có server idempotency |

**Timeline draft:** A subscribe@0, complete@100; B subscribe@100, complete@140; C subscribe@140, complete@170. Đầu ra **A, B, C**; outer đã complete@50 nhưng pipeline chỉ complete@170 sau khi queue hết.

Nếu dùng `mergeMap` không giới hạn, A subscribe@0 complete@100, B@20 complete@60, C@40 complete@70; output **B, C, A**. Nếu ba lệnh là PUT snapshot, request A đến muộn có thể ghi đè state mới hơn. Với API delta atomic, ba request có thể vẫn đúng tổng lượng nhưng thứ tự revision/hiệu ứng phụ chưa chắc có ngữ nghĩa mong muốn.

**Upload:** X/Y đang chiếm hai slot; Z chờ. Khi Y hoàn tất, Z được subscribe ngay nếu outer vẫn còn hoạt động và queue có Z; X và Z có thể cùng hoạt động sau đó. Response có thể về theo Y, Z, X; reducer phải keyed theo `uploadId`.

**Checkout:** hai lần click khi A busy bị bỏ, **không xếp hàng**. UI nên disable submit và kiểm soát việc sửa form trong lúc request đang chạy; backend cần idempotency key ổn định cùng policy đối soát trạng thái. Khi A complete, `exhaustMap` có thể nhận click mới; vì vậy state nghiệp vụ “đã tạo đơn” phải chặn submit lại nếu không cho phép đặt đơn thứ hai.

**Lỗi:** `catchError` trong inner giúp outer không chết. Tuy nhiên nếu B phụ thuộc vào thành công của A, phải pause/reconcile, không cứ trả failure rồi tự gửi B. Khi editor destroy, `takeUntilDestroyed` sau flattening sẽ unsubscribe active inner và bỏ queue local. Muốn lệnh bắt buộc không mất cần owner dài hơn/durable queue/backend; chuyển root không tự bảo đảm qua browser crash và phải chống cross-user leakage.

**Các test:** `TestScheduler` với timeline ảo, `HttpTestingController` kiểm tra A chưa flush thì B chưa request, `mergeMap` hai request đang active và receipt về đảo thứ tự, `exhaustMap` không có request B, inner error rồi click sau vẫn được xử lý. Logout test dùng scope/requestId để chứng minh response A không cập nhật state B.

**Timeout:** không suy ra server chưa commit; retry cùng logical operation phải dùng key cũ và/hoặc tra trạng thái, không vô điều kiện tạo key mới.

## 18. Checklist code review

Trước khi merge một pipeline thao tác ghi:

- Nghiệp vụ có cho phép **bỏ event** khi busy không? Nếu không, loại `exhaustMap`.
- Có cần mọi command chạy **đúng thứ tự**? Nếu có, chọn `concatMap` hoặc queue theo entity.
- Có cho phép chạy song song thật không? Nếu dùng `mergeMap`, đã đặt `concurrent` và hiểu phản hồi out-of-order chưa?
- Command có chứa **requestId/idempotency key** và snapshot payload bất biến không?
- Server có validate, authorize, atomic update và idempotency thật không? Không chỉ thêm header phía client?
- Có dùng `switchMap` cho mutation bắt buộc và lầm tưởng unsubscribe = rollback không?
- `catchError` có nằm trong inner để stream dài hạn tiếp tục theo hợp đồng?
- Khi lỗi 409/conflict hoặc unauthorized, có chính sách dừng, reconcile và reset queue không?
- Khi inner treo, queue/slot có timeout và cách xử lý trạng thái unknown không?
- `concatMap` có nguy cơ backlog vô hạn? Có giới hạn queue, thông báo UI hoặc durable workflow không?
- `exhaustMap` có vô tình bỏ chỉnh sửa form hợp lệ trong khi đang gửi không?
- State UI có phân biệt `queued`, `sending`, `success`, `failure` và `unknown` khi cần không?
- NgRx reducer có gắn response với `commandId` và user/tenant scope không?
- `takeUntilDestroyed` có nằm sau flattening và dùng đúng owner scope không?
- Khi component destroy, điều đó có được phép bỏ pending write không?
- Khi logout/đổi tenant, còn command của scope cũ trong root queue/cache không?
- Đã test thứ tự subscribe, response đảo thứ tự, lỗi inner, limit concurrency, event bị bỏ và teardown chưa?
- Test `request.cancelled` có được diễn giải đúng là hủy **client** chứ không phải hoàn tác **server**?
- HTTP mutation có retry không? Nếu có, server có bảo đảm idempotency và phân loại lỗi không?

### Tài liệu đối chiếu

- [Angular — HTTP requests, POST và vòng đời Observable](https://angular.dev/guide/http/making-requests).
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing).
- [Angular — RxJS interop và `takeUntilDestroyed`](https://angular.dev/ecosystem/rxjs-interop).
- [NgRx — Effects và xử lý lỗi trong inner Observable](https://ngrx.io/guide/effects).
- [RxJS — `concatMap`](https://rxjs.dev/api/operators/concatMap).
- [RxJS — `mergeMap`](https://rxjs.dev/api/operators/mergeMap).
- [RxJS — `exhaustMap`](https://rxjs.dev/api/operators/exhaustMap).

**Ghi nhớ:** `concatMap` **xếp hàng và thực thi tuần tự**, `mergeMap` **thực thi đồng thời (có thể giới hạn)**, còn `exhaustMap` **bỏ qua sự kiện tới lúc đang bận**. Với HTTP ghi dữ liệu, đây là những quyết định nghiệp vụ, không chỉ tối ưu tốc độ. Phân biệt client unsubscribe với server commit, xử lý error ở đúng inner, thiết kế owner/queue lifecycle và kiểm thử cả **request thực sự được subscribe**. Idempotency, concurrency control và xác nhận từ server là phần thiết yếu để một mutation đáng tin cậy.
