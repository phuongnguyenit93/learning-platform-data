# Dùng shareReplay mà không xét vòng đời và dữ liệu nhạy cảm

Trong Angular, một service gọi HTTP rồi thêm `shareReplay(1)` thường trông như một tối ưu đơn giản: hai component cùng dùng một request, component mở sau nhận dữ liệu có sẵn. Nhưng khi component bị hủy, user đăng xuất hoặc tenant thay đổi, **giá trị nào vẫn còn được giữ, ai còn quyền nhận lại nó, và Observable đã thật sự ngừng hoạt động chưa?**

Đây là một trong những lỗi khó nhận ra của lập trình phản ứng: **chia sẻ subscription** và **chia sẻ dữ liệu** là hai hành vi khác nhau nhưng được cấu hình trong cùng một operator. Một cache chạy nhanh vẫn có thể sai về vòng đời, sai dữ liệu, thậm chí đưa kết quả thuộc phiên A sang giao diện của phiên B.

Bài thuộc chương **Mẫu và lỗi thường gặp** của module **ANGULAR_REACTIVE_PROGRAMMING**, chuyên tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển trạng thái. Chủ đề cụ thể là **sử dụng `shareReplay` mà không tính đến vòng đời và dữ liệu nhạy cảm**, không phải kết luận `shareReplay` luôn xấu hay mọi cache đều phải bỏ.

Các user/tenant/thiết bị/giá/đường dẫn HTTP trong bài là **dữ liệu học tập giả lập**. Những ví dụ API chỉ mô tả phía client; backend thực tế phải xác thực phiên, quyền tenant và phạm vi dữ liệu. Nội dung nhắm tới RxJS 7 trong Angular hiện đại; hãy kiểm tra chữ ký API và phiên bản thư viện của dự án khi áp dụng.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích `shareReplay` giải quyết điều gì và điều gì **không thuộc trách nhiệm của nó**.
2. Phân biệt **cold Observable**, multicasting, replay buffer, ref count và cache chủ động.
3. Mô tả sự khác nhau giữa `shareReplay(1)` và `shareReplay({ bufferSize: 1, refCount: true })`.
4. Giải thích vì sao `refCount: true` có thể dọn subscription khi nguồn còn active, nhưng **không bảo đảm xóa dữ liệu HTTP đã complete**.
5. Phân biệt lỗi nguồn, completion, cửa sổ `windowTime` và yêu cầu “làm mới cache”.
6. Nhận diện nguyên nhân rò dữ liệu khi root service lưu Observable của tenant A rồi cấp cho tenant B.
7. Chọn đúng phạm vi DI: component, feature shell, route, root hoặc request SSR.
8. Thiết kế một stream từ **session đã xác minh** qua `switchMap` với trạng thái loading/loaded/error và invalidation theo epoch.
9. Phân biệt hủy HTTP client, hủy công việc backend và chặn callback cũ theo request/scope ID.
10. Hiểu `AsyncPipe`, `toSignal`, NgRx selectors/effects và cache có thể thay đổi vòng đời như thế nào.
11. Viết tests bằng `TestScheduler`, `HttpTestingController` và `TestBed` cho replay, unsubscribe, đổi tenant, lỗi và DOM.
12. Xây dựng checklist ngăn dữ liệu nhạy cảm bị replay sai người, sai phiên hoặc bị giữ quá lâu.

## 2. Ca xuyên suốt: danh sách thiết bị theo tenant

Giả sử một màn hình quản lý thiết bị chỉ được phép đọc dữ liệu thuộc tenant đang hoạt động.

| Dữ kiện | Phiên A | Phiên B |
|---|---|---|
| User đã xác minh | `U-01` | `U-02` |
| Tenant | `T-10` | `T-20` |
| Session epoch | `7` | `8` |
| Thiết bị nhìn thấy | `E-14`, `E-31` | `E-42` |
| Giá minh họa | 60.000 và 45.000 VND/ngày | 85.000 VND/ngày |
| Nguồn quyền | Backend và auth/session | Backend và auth/session |

Mục tiêu của feature:

- Khi hai panel cùng hiển thị **một tenant, cùng một lượt tải**, chỉ tạo một HTTP GET nếu kiến trúc có chủ đích chia sẻ nguồn.
- Khi A đăng xuất hoặc B trở thành phiên hoạt động, không còn kết quả A trong VM của B, kể cả một subscriber mới xuất hiện muộn.
- Khi request A còn pending, sự kiện đổi scope phải ngắt chuỗi nhận response của A; callback không hỗ trợ hủy vẫn phải bị kiểm tra epoch trước khi commit.
- Khi đóng feature, subscription được dọn theo phạm vi owner; không để một stream dài hạn chạy chỉ vì `shareReplay` còn giữ kết nối.
- Khi server trả lỗi, UI cần error state và cơ chế thử lại được thiết kế rõ, không cache vĩnh viễn trạng thái lỗi rồi coi là “dữ liệu hiện hành”.

**Ràng buộc ngữ nghĩa:** A và B là **hai phiên độc lập**. Không ghép thiết bị hoặc giá của hai tenant thành một danh sách; không cộng giá 60.000 + 45.000 + 85.000 thành tổng của bất kỳ nghiệp vụ thuê nào.

## 3. `shareReplay` thực sự làm gì?

Một Observable HTTP của `HttpClient` thường là **cold**: mỗi lần subscribe vào `http.get(...)` có thể kích hoạt một GET riêng.

```ts
// Hai subscriptions độc lập thường dẫn đến hai GET.
const request$ = http.get<unknown>('/api/equipment');

const first = request$.subscribe(console.log);
const second = request$.subscribe(console.log);

first.unsubscribe();
second.unsubscribe();
```

`shareReplay` là cơ chế **multicast và replay**: nhiều subscribers cùng nghe một upstream subscription và subscriber đến sau có thể nhận lại các giá trị gần nhất trong buffer.

```ts
import { shareReplay } from 'rxjs';

const shared$ = http.get<unknown>('/api/equipment').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Nếu hai consumers cùng subscribe trong lúc GET còn active,
// chúng có thể dùng chung một subscription upstream.
```

**Cần tách hai câu hỏi:**

- **Multicast:** có bao nhiêu subscription được mở lên HTTP/WebSocket nguồn?
- **Replay/cache:** giá trị nào được giữ lại và ai sẽ nhận nó khi subscribe muộn?

Điều thứ hai đặc biệt quan trọng với danh sách theo tenant, dữ liệu giá cá nhân hóa, profile, quyền tính năng, báo cáo, giao dịch, thông báo và thông tin có thể xác định user.

### `share` khác `shareReplay` ở điểm nào?

| Cơ chế | Subscriber đến sau khi nguồn đã phát | Tình huống điển hình |
|---|---|---|
| `share()` | Không tự nhận lại next trước đó | Chia sẻ nguồn event đang chạy |
| `shareReplay({bufferSize:1,...})` | Có thể nhận lại next cuối trong buffer | Chia sẻ trạng thái hoặc kết quả tải |
| `ReplaySubject(1)` chủ động | Replay theo Subject do code điều khiển | Lưu snapshot trong owner đã xác định |
| `BehaviorSubject(initial)` | Có initial value ngay | State hiện hành với giá trị khởi tạo rõ |

Không nhầm **replay value** với **refresh backend**: subscriber mới nhận buffer có thể **không mở HTTP mới**, dù dữ liệu đã hết hạn hoặc scope đã thay.

## 4. Sơ đồ vòng đời: điều có thể bị giữ lại

```mermaid
flowchart TD
  C["Component/AsyncPipe/toSignal"] --> O["Observable shared$"]
  O --> R["ReplaySubject buffer"]
  R --> H["HTTP hoặc stream upstream"]
  C --> U["Consumer unsubscribe"]
  U --> F{"refCount về 0?"}
  F -->|"upstream còn active, refCount=true"| X["Unsubscribe nguồn"]
  F -->|"nguồn đã complete"| K["Buffer complete có thể vẫn tồn tại"]
  K --> L["Subscriber mới có thể nhận dữ liệu cũ"]
  L --> S{"Cùng session/scope?"}
  S -->|"Không"| P["Nguy cơ lộ dữ liệu / sai quyền hiển thị"]
```

Một service có thể sống lâu hơn component vì được đăng ký ở root. Một Observable được giữ trong field của service có thể còn tham chiếu tới kết quả đã complete; một subscriber mới trên route tiếp theo có thể được replay kết quả đó mà **không gọi lại API**.

**Bộ đếm subscriptions không tự biết về người dùng hoặc tenant.** `shareReplay` không đọc token auth, không biết permission, không so session epoch, không xóa cache theo logout và không xác minh response trả về có được phép hiển thị không.

## 5. Hai cấu hình quen thuộc và sự khác biệt

```ts
// Biến thể A: refCount mặc định là false.
const a$ = source$.pipe(shareReplay(1));

// Biến thể B: ngắt upstream khi hết consumers và nguồn còn active.
const b$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

| Hành vi trong RxJS 7 | `shareReplay(1)` | `shareReplay({bufferSize:1,refCount:true})` |
|---|---|---|
| Replay giá trị cuối cho subscriber sau | Có, nếu còn buffer | Có, nếu còn buffer |
| Tự ngắt upstream khi subscriber cuối rời **trước completion** | Thường **không** (`refCount:false`) | **Có** (`refCount:true`) |
| HTTP đã complete, Observable được giữ trong service field | Vẫn có thể replay kết quả | **Vẫn có thể replay kết quả** |
| Tự gắn cache với user/tenant hiện hành | Không | Không |
| Tự xóa dữ liệu khi logout | Không | Không |
| Tự tạo TTL và reload khi cache hết hạn | Không | Không |
| Bảo đảm backend đã hủy việc khi unsubscribe | Không | Không |

Trong RxJS 7, `shareReplay` thường **reset sau lỗi upstream** nhưng **giữ replay buffer và completion sau khi nguồn complete**. Nếu đặt `catchError(() => of(errorState))` **trước** `shareReplay`, lỗi đã được biến thành một giá trị hoàn tất; giá trị lỗi ấy cũng có thể bị cache. Hành vi này cần được xác minh theo cấu hình và phiên bản được dùng, không suy từ tên operator.

## 6. Vì sao `refCount:true` không phải chính sách xóa cache?

`refCount` đếm số **downstream subscriptions hiện còn**. Khi nó về 0 **trong lúc nguồn chưa complete**, một cấu hình có refCount có thể unsubscribe upstream để ngừng nhận thêm dữ liệu và reset nguồn chia sẻ.

Nhưng HTTP thường có đặc điểm:

```text
T0: Component A subscribe
T1: GET trả danh sách E-14, E-31
T2: GET complete
T3: Component A hủy subscription
T4: User A logout, tenant B đăng nhập
T5: Component B subscribe vào cùng cached$
T6: cached$ replay E-14, E-31 (không GET mới)
```

Trong trường hợp này, `refCount:true` **không đồng nghĩa cache đã bị xóa ở T3**. Nguồn HTTP đã complete và đối tượng `cached$` vẫn được service giữ. Subscriber B có thể nhận một kết quả hợp lệ **đối với A**, nhưng **không hợp lệ đối với B**.

### Vấn đề chính là **ownership và key của cache**

Chúng ta cần biết:

1. Ai tạo và giữ tham chiếu `cached$`?
2. Cache thuộc **user/tenant/epoch** nào?
3. Sự kiện nào làm giá trị đó **không còn hợp lệ**?
4. Khi nào thực sự bỏ tham chiếu hoặc invalidate?
5. Có cần tra cứu backend để xác minh quyền/độ mới trước khi hiển thị không?

Không câu hỏi nào có thể được giải quyết chỉ bằng cách thêm `refCount:true`.

## 7. Chống mẫu: cache HTTP của người đầu tiên trong root service

Đoạn sau **sai** nếu cùng một service instance phục vụ nhiều tenant nối tiếp nhau:

```ts
// anti-pattern: unsafe-tenant-cache.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

interface PrivateEquipment {
  readonly id: string;
  readonly tenantId: string;
  readonly dailyPriceVnd: number;
}

@Injectable({ providedIn: 'root' })
export class UnsafeTenantCache {
  private readonly http = inject(HttpClient);
  private cached$?: Observable<readonly PrivateEquipment[]>;

  equipmentFor(tenantId: string): Observable<readonly PrivateEquipment[]> {
    return this.cached$ ??= this.http.get<readonly PrivateEquipment[]>(
      '/api/tenants/' + encodeURIComponent(tenantId) + '/equipment',
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}
```

Vấn đề không nằm ở phép gán `??=` tự thân. Vấn đề là **`cached$` không phân biệt tenant** nhưng service root có thể sống qua nhiều phiên:

```ts
const a$ = service.equipmentFor('T-10');
// A subscribe, HTTP trả E-14/E-31 rồi complete.

const b$ = service.equipmentFor('T-20');
// b$ thực chất là chính a$, không có HTTP GET /T-20/.
// B có nguy cơ thấy danh sách T-10 nếu UI không có guard độc lập.
```

**Hai lỗi riêng biệt:**

1. **Sai cache key:** tenant B đọc nhầm Observable đã được tạo cho tenant A.
2. **Sai lifetime:** service root tiếp tục giữ `cached$` sau khi HTTP hoàn tất và sau khi người dùng đổi phiên.

Chỉ sửa `shareReplay(1)` thành `shareReplay({bufferSize:1,refCount:true})` **không sửa được cả hai lỗi**.

### Những biến thể nguy hiểm khác

```ts
// 1. Bảo mật yếu nếu key chỉ theo equipmentId, không theo quyền.
const cachedById = new Map<string, Observable<Equipment>>();

// 2. Cùng tenant nhưng user khác vẫn có thể có quyền/giá riêng.
const cachedByTenant = new Map<string, Observable<Equipment[]>>();

// 3. Gắn token trực tiếp vào cache key gây rủi ro ghi log/lộ token.
const key = accessToken + ':' + equipmentId;

// 4. Tạo shareReplay trong getter: mỗi lần gọi có thể là một cache mới.
get equipment$(): Observable<Equipment[]> {
  return this.http.get<Equipment[]>('/api/equipment').pipe(
    shareReplay(1),
  );
}
```

Các mảnh code trên dùng những type minh họa (`Equipment`, `accessToken`) để biểu diễn **chống mẫu**, không phải một file TypeScript đầy đủ nên sao chép nguyên trạng vào ứng dụng. Với dữ liệu phân quyền theo nhiều chiều, key đúng có thể cần user, tenant, policy version, bản phân vùng, truy vấn, locale hoặc thời điểm phiên; **chọn key chỉ bằng những thông tin đã được hệ thống auth xác minh**, không lấy query param do người dùng tự sửa làm bằng chứng quyền.

## 8. Sự nguy hiểm của một giá trị có vẻ “đúng” lúc cache được tạo

Khi T-10 đang active, giá trị `[E-14,E-31]` là một response hợp lệ. Nó trở nên sai khi T-20 là scope hiện hành, **ngay cả khi bytes của response không thay đổi**.

```text
12:00 — U-01 / T-10 (epoch 7) mở EquipmentPanel.
12:01 — GET T-10 trả [E-14,E-31], shared$ lưu buffer.
12:02 — U-01 logout, panel bị destroy.
12:03 — U-02 / T-20 (epoch 8) login trong cùng SPA tab.
12:04 — EquipmentPanel mới gọi service root và subscribe.
12:04 — Không có GET T-20; buffer cũ phát [E-14,E-31].
```

Một test chỉ đăng nhập A rồi đọc dữ liệu sẽ **không phát hiện lỗi này**. Một test chỉ kiểm tra `HttpTestingController.verify()` sau khi flush GET A cũng không phát hiện nó: mọi request đều đã được xử lý hợp lệ ở client, nhưng **không có request dành cho B**.

Đó là lý do cần một **test chuyển ngữ cảnh A → logout → B** và assert vừa **không nhận dữ liệu A**, vừa **có request được tạo cho B**.

### Không chỉ là leak bộ nhớ

Từ “memory leak” thường khiến team chỉ đo RAM hoặc subscriptions. Ở đây rủi ro lớn hơn là **data disclosure**: người không có quyền có thể nhận dữ liệu của người trước trong cùng process, cùng tab, cùng service singleton hoặc cùng một cache persistent.

Một sự cố quyền dữ liệu vẫn có thể xảy ra khi bộ nhớ dùng rất ít và tất cả subscriptions đều đã được unsubscribe đúng.

## 9. `shareReplay(1)` với stream không bao giờ hoàn tất

Không phải nguồn nào cũng giống HTTP. Một stream WebSocket, `interval`, `valueChanges`, `Actions` hoặc notification service có thể **không complete** trong suốt vòng đời ứng dụng.

```ts
import { interval, shareReplay } from 'rxjs';

// Chống mẫu nếu service sống lâu mà không có cơ chế quản lý vòng đời:
const ticks$ = interval(1000).pipe(
  shareReplay(1), // refCount mặc định false trong RxJS 7
);
```

Nếu consumer subscribe rồi tất cả hủy, upstream `interval` có thể **tiếp tục chạy** vì `shareReplay(1)` không tự unsubscribe khi ref count về 0. Với WebSocket, cơ chế giữ kết nối còn có thể tốn tài nguyên mạng, pin/cache hoặc CPU.

Thay bằng:

```ts
const ticks$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

giúp ngắt upstream khi không còn subscriber, **nếu nguồn chưa complete và semantics của operator hỗ trợ teardown như dự kiến**. Tuy nhiên, với một service có consumer lâu dài như root `toSignal`, ref count sẽ **không bao giờ bằng 0** trong lúc injector còn sống. Vì vậy phải kiểm tra **ai giữ subscription**, không chỉ cấu hình operator.

### Các câu hỏi review một stream không hoàn tất

| Câu hỏi | Nếu câu trả lời là “không rõ” |
|---|---|
| Nguồn có complete không? | Nguy cơ giữ kết nối/interval vô hạn |
| Khi consumer cuối hủy, upstream có bị unsubscribe không? | Cần test `expectSubscriptions` |
| Stream được giữ ở field của singleton nào? | Kiểm tra DI scope |
| Có consumer `toSignal`/effect đang subscribe ngầm không? | Đếm chủ sở hữu thật |
| Khi logout, kết nối có thuộc scope cũ không? | Cần reset/cancel/invalidate |
| Giá trị replay có thể nhạy cảm không? | Không replay qua quyền chưa xác minh |

## 10. Completion và lỗi: vì sao một HTTP đã xong vẫn được replay?

HTTP Angular thường phát **một response rồi complete**. Trong RxJS 7, `shareReplay` có thể giữ giá trị và terminal completion để phát lại cho các subscribers đến sau.

```ts
const result$ = http.get<unknown>('/api/private-data').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Sau khi `result$` đã complete, việc mọi subscribers rời đi **không bảo đảm buffer bị xóa** nếu `result$` vẫn còn được giữ trong field hoặc closure. Subscriber mới có thể nhận next cached và completion ngay, không có HTTP request mới.

### Lỗi nguồn `error` khác lỗi được biến thành dữ liệu

```ts
// Ví dụ A: error của upstream.
const a$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Ví dụ B: chuyển error thành một next rồi complete, trước shareReplay.
const b$ = source$.pipe(
  catchError(() => of({ kind: 'error' as const })),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Trong RxJS 7, `shareReplay` thường reset trạng thái shared sau upstream error, nên subscriber sau có thể tạo một subscription mới. Nhưng ở biến thể B, lỗi đã được bắt, biến thành **`{kind:'error'}`** và **complete**; giá trị lỗi có thể được replay cho subscriber về sau. Nếu muốn retry sau error state, phải có command/invalidation rõ ràng thay vì hy vọng subscriber mới tự phát request.

Đừng chỉ đọc signature của `catchError`; hãy kiểm thử **nguồn phát gì, error xảy ra ở cấp nào, outer stream có tiếp tục sống hay không và cache có được invalidated không**.

## 11. `windowTime` không phải một TTL có refresh

```ts
const candidate$ = http.get<unknown>('/api/private-data').pipe(
  shareReplay({
    bufferSize: 1,
    windowTime: 60_000,
    refCount: true,
  }),
);
```

`windowTime` giới hạn **thời gian các giá trị được giữ trong replay buffer**, không tự động đặt lịch gọi HTTP mới lúc hết hạn. Nếu upstream HTTP đã **complete** và shared Observable vẫn được giữ, một subscriber xuất hiện sau cửa sổ có thể **không nhận giá trị next nào rồi chỉ thấy completion**; nó không mặc nhiên mở một GET mới để thay thế.

Một TTL cache đúng nghĩa thường cần:

1. Chính sách **khi nào dữ liệu hết hạn** (theo clock, version, scope, sự kiện mutation).
2. Cơ chế **bỏ cache/đổi observable instance hoặc explicit refresh**.
3. Chính sách dữ liệu cũ có được hiển thị khi đang refresh không (**stale-while-revalidate** có được phép theo quyền hay không).
4. Kiểm tra **sự thay đổi scope** ưu tiên hơn mọi TTL, vì hết quyền truy cập không được chờ 60 giây.

**Không dùng `windowTime` làm biện pháp bảo mật.** Dù một bản ghi không còn nằm trong replay buffer, nó có thể vẫn nằm ở component state, NgRx store, browser storage, log, cache tầng khác hoặc một reference JavaScript khác.

## 12. DI scope là một phần của hợp đồng dữ liệu

Trong Angular, chỗ đăng ký provider quyết định **lifetime thực tế** của service và các Observable fields do nó giữ.

| Nơi provide | Tuổi thọ tương đối | Phù hợp nếu | Rủi ro cần kiểm tra |
|---|---|---|---|
| Component panel | Theo instance component | Hai panel độc lập | Mỗi panel có thể tạo GET riêng |
| Feature shell | Theo shell và các child | Filters/results dùng chung một tenant | Route reuse có thể kéo dài lifetime |
| Route providers | Theo environment injector của route | Một feature theo route rõ ràng | Cơ chế reuse/cache có thể giữ route |
| Root | Theo app/root injector | Dữ liệu **thật sự** dùng chung toàn app | Cache A sống qua nhiều user/tenant |
| SSR request scope | Theo request render khi cấu hình đúng | Dữ liệu theo request hiện hành | Không giữ trong global module/process singleton |

`providers: [CatalogFacade]` ở một shell là một chọn lựa về **ownership**, không đơn thuần là thói quen viết Angular. Nếu mỗi child đều `providers: [CatalogFacade]`, có thể có nhiều instances và nhiều HTTP requests; nếu đăng ký một facade private ở root, cache dễ sống xuyên phiên.

### Route reuse làm teardown khó đoán

Không suy rằng “đổi URL chắc chắn destroy mọi provider”. Router, chiến lược reuse hoặc UI giữ một shell lâu dài có thể kéo dài injector lifetime. Hãy kiểm tra lifecycle thực tế qua `DestroyRef` và test mở/đóng route nhiều lần. Nếu dữ liệu phân quyền, **đổi auth scope phải invalidate chủ động**, không phụ thuộc duy nhất vào việc route có được hủy hay không.

## 13. Thiết kế đúng hơn: session là nguồn điều khiển scope

Với danh sách tenant-scoped, một thiết kế dễ kiểm thử là **không cấp phát một cache vĩnh viễn chỉ với lần gọi đầu**. Thay vào đó, dùng một Observable **session đã được auth xác minh**, mỗi lần session đổi thì `switchMap` hủy request cũ và tạo request mới đúng tenant.

```mermaid
flowchart LR
  A["Auth/session adapter đã xác minh"] --> E["session$ + epoch"]
  E --> S["switchMap theo scope hiện hành"]
  S --> L["signed-out / loading / loaded / error"]
  S --> H["HTTP GET đúng tenant"]
  H --> P["Parser kiểm tra runtime + tenant"]
  P --> L
  L --> R["shareReplay(1), refCount=true"]
  R --> C1["Panel kết quả"]
  R --> C2["Panel tổng hợp"]
  R --> C3["toSignal nếu có owner hợp lệ"]
```

**Nguồn sự thật về quyền:** Không lấy tenant ID từ `?tenantId=T-20` trên URL hoặc từ một control của form rồi coi đó là bằng chứng được phép truy cập. URL có thể chọn **một tenant trong tập được xác minh**, nhưng auth adapter và backend phải xác nhận quyền. Trong bài, đối tượng `VerifiedSession` là một **snapshot đã được hệ thống auth phát**, không do component tự tạo.

### Quy tắc session epoch

Một snapshot gồm `epoch` tăng theo mỗi lần login, logout hoặc đổi user/tenant. Nhờ thế A → B → A vẫn là các thế hệ khác nhau, dù user và tenant ở lần thứ ba giống lần đầu.

```ts
// catalog-session.models.ts
export interface SessionContext {
  readonly userId: string;
  readonly tenantId: string;
}

export interface VerifiedSession {
  readonly epoch: number;
  readonly context: SessionContext | null;
}

export const signedOutSession: VerifiedSession = {
  epoch: 0,
  context: null,
};

export function sameVerifiedSession(
  a: VerifiedSession,
  b: VerifiedSession,
): boolean {
  return a.epoch === b.epoch
    && a.context?.userId === b.context?.userId
    && a.context?.tenantId === b.context?.tenantId;
}
```

`sameVerifiedSession` chỉ giúp bỏ emission trùng của cùng snapshot. **Auth adapter phải phát epoch tăng có kiểm soát và không quay lui**; một client component không được tự cấp epoch hoặc tự xác nhận quyền. Nếu nguồn auth có thể phát sự kiện sai thứ tự, cần một lớp kiểm tra monotonic/correlation ngay tại auth boundary trước khi đưa vào feature.

## 14. Các kiểu dữ liệu state để tránh hiển thị nhầm

Thay vì lưu một mảng `items` toàn cục rồi đồng thời giữ `isLoading/error/userId` rời rạc, dùng **discriminated union**:

```ts
// equipment-catalog.models.ts
export interface Equipment {
  readonly id: string;
  readonly tenantId: string;
  readonly title: string;
  readonly available: boolean;
  readonly dailyPriceVnd: number;
}

export type CatalogErrorCode =
  | 'NETWORK_OR_SERVER'
  | 'INVALID_RESPONSE';

export type CatalogState =
  | { readonly kind: 'signed-out' }
  | {
      readonly kind: 'loading';
      readonly session: VerifiedSession;
    }
  | {
      readonly kind: 'loaded';
      readonly session: VerifiedSession;
      readonly items: readonly Equipment[];
    }
  | {
      readonly kind: 'error';
      readonly session: VerifiedSession;
      readonly code: CatalogErrorCode;
    };

export const signedOutState: CatalogState = {
  kind: 'signed-out',
};
```

Khi session thay đổi, VM chuyển sang `loading` hoặc `signed-out` và **không có thuộc tính `items` từ lần tải trước**. Khi API lỗi, VM là `error`, không phải `loaded` với mảng rỗng. Khi backend thành công với `[]`, VM là `loaded` với `items.length=0`: chỉ lúc đó mới có quyền hiện “không có thiết bị”.

### Không để dữ liệu nhạy cảm trong state không cần thiết

Ví dụ state lưu `userId/tenantId/epoch` để test correlation. Không đưa access token, refresh token, cookies, thông tin thanh toán hay secret vào `CatalogState` và không log nguyên HTTP payload trong RxJS `tap`. Với dữ liệu nhạy cảm hơn, có thể chỉ lưu một opaque `scopeId` đã được auth cấp và giữ mapping quyền trong tầng đáng tin cậy.

## 15. HTTP adapter có parser, không tin kiểu TypeScript của JSON

Một request đúng tenant về mặt URL vẫn phải kiểm tra response. Generic `http.get<Equipment[]>()` chỉ giúp TypeScript hiểu kiểu **được kỳ vọng**, không chạy runtime validation.

```ts
// equipment-catalog.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class CatalogContractError extends Error {
  constructor() {
    super('Equipment catalog response is invalid for this tenant');
    this.name = 'CatalogContractError';
  }
}

function parseCatalog(
  raw: unknown,
  expectedTenantId: string,
): readonly Equipment[] {
  if (!Array.isArray(raw)) throw new CatalogContractError();

  return raw.map((unknownItem: unknown): Equipment => {
    if (typeof unknownItem !== 'object' || unknownItem === null) {
      throw new CatalogContractError();
    }
    const item = unknownItem as Record<string, unknown>;
    const id = item['id'];
    const tenantId = item['tenantId'];
    const title = item['title'];
    const available = item['available'];
    const price = item['dailyPriceVnd'];

    if (typeof id !== 'string' || id.trim().length === 0
      || typeof tenantId !== 'string'
      || tenantId !== expectedTenantId
      || typeof title !== 'string'
      || typeof available !== 'boolean'
      || typeof price !== 'number'
      || !Number.isSafeInteger(price)
      || price < 0) {
      throw new CatalogContractError();
    }

    return {
      id, tenantId, title, available,
      dailyPriceVnd: price,
    };
  });
}

@Injectable({ providedIn: 'root' })
export class EquipmentCatalogApi {
  private readonly http = inject(HttpClient);

  listForTenant(
    session: VerifiedSession,
  ): Observable<readonly Equipment[]> {
    if (session.context === null) {
      throw new Error('Cannot load tenant data without verified context');
    }
    const tenantId = session.context.tenantId;
    const url = '/api/tenants/' + encodeURIComponent(tenantId)
      + '/equipment';

    return this.http.get<unknown>(url).pipe(
      map(raw => parseCatalog(raw, tenantId)),
    );
  }
}
```

Service API ở root **không tự có nghĩa là cache root**: ở đây nó chỉ có một `HttpClient` và hàm `listForTenant`, không giữ `cached$` chứa dữ liệu tenant. Mỗi lần facade cấp phép qua session mới, API service có thể tạo **một cold request mới**.

Parser cố tình từ chối item trả về với `tenantId` khác tenant yêu cầu. Nó không thể tự chứng minh rằng backend cho phép người hiện hành đọc tenant ấy; **authorization và dữ liệu trả từ server phải được kiểm thử ở backend**.

## 16. Ranh giới DI cho nguồn session đã được xác minh

Trong bài học, cung cấp Observable session thông qua `InjectionToken`:

```ts
// verified-session.token.ts
import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';

export const VERIFIED_SESSION$ =
  new InjectionToken<Observable<VerifiedSession>>(
    'Verified session snapshots with monotonically increasing epoch',
  );
```

Ở production, provider của token này phải được nối với **auth/session feature đã xác minh**. Ví dụ cấu hình minh họa, với `AuthSessionFacade` được hệ thống auth cung cấp:

```ts
// Minh họa wiring; AuthSessionFacade thuộc hệ thống auth thực,
// không phải class tự tạo để giả định quyền.
{
  provide: VERIFIED_SESSION$,
  deps: [AuthSessionFacade],
  useFactory: (auth: AuthSessionFacade) => auth.verifiedSession$,
}
```

**Không sao chép nguyên đoạn này nếu dự án chưa có `AuthSessionFacade`**: đây là điểm nối vào một nguồn xác minh thực, không phải một service được bài này tự khai báo là đã chứng thực. Trong unit/integration tests, ta có thể dùng `BehaviorSubject<VerifiedSession>` làm fake để điều khiển chuyển scope.

### Vì sao cần current snapshot, không chỉ event?

Facade có thể được tạo sau khi user đã đăng nhập. Một stream chỉ phát “login happened” rồi không replay giá trị hiện hành có thể khiến subscriber mới **không biết scope đang active**. Dùng auth selector/state Observable hoặc một nguồn có replay/current snapshot rõ ràng. Ở tests ta sử dụng `BehaviorSubject` để có initial `signedOutSession`.

## 17. Facade đúng phạm vi: switchMap theo phiên rồi mới chia sẻ

Đây là triển khai chính của bài. **Nguồn session được xác minh điều khiển yêu cầu HTTP**, và buffer `shareReplay` chỉ giữ **trạng thái hiện hành của stream đã được phân vùng theo session**.

```ts
// equipment-catalog.facade.ts
import { Injectable, inject } from '@angular/core';
import {
  Observable,
  catchError,
  concat,
  distinctUntilChanged,
  map,
  of,
  shareReplay,
  switchMap,
} from 'rxjs';

@Injectable()
export class EquipmentCatalogFacade {
  private readonly session$ = inject(VERIFIED_SESSION$);
  private readonly api = inject(EquipmentCatalogApi);

  readonly state$: Observable<CatalogState> = this.session$.pipe(
    distinctUntilChanged(sameVerifiedSession),

    switchMap(session => {
      if (session.context === null) {
        return of<CatalogState>({ kind: 'signed-out' });
      }

      return concat(
        of<CatalogState>({ kind: 'loading', session }),
        this.api.listForTenant(session).pipe(
          map((items): CatalogState => ({
            kind: 'loaded',
            session,
            items,
          })),
          catchError((error: unknown) => of<CatalogState>({
            kind: 'error',
            session,
            code: error instanceof CatalogContractError
              ? 'INVALID_RESPONSE'
              : 'NETWORK_OR_SERVER',
          })),
        ),
      );
    }),

    // Chia sẻ một stream theo session HIỆN HÀNH, không cache
    // kết quả của tenant đầu tiên trong root field bất biến.
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

### Lý do thứ tự operator rất quan trọng

- `distinctUntilChanged` trên session bỏ các snapshot thật sự trùng **cùng epoch**; epoch mới tạo lượt tải mới dù tenant ID lặp lại.
- `switchMap` nhận event chuyển scope **trực tiếp từ auth Observable**. Nó unsubscribe inner GET cũ và phát `loading` của scope mới, hoặc `signed-out` nếu logout.
- `catchError` nằm **bên trong mỗi GET**, nên lỗi API tenant A không làm outer session stream chết. Chuyển sang B vẫn tạo GET mới.
- `shareReplay` được đặt **sau** pipeline theo scope, để các panels dùng chung trạng thái hiện hành của **một facade instance**.
- `refCount:true` ngắt upstream session/GET nếu consumer cuối rời **trước khi outer stream complete**; không thay thế sự kiện logout hoặc việc auth adapter phát scope mới.

Đây là **một mẫu tốt trong điều kiện cụ thể**: Observable session phát snapshot đã xác minh và các thay đổi đúng thời điểm, facade được scoped theo feature, backend kiểm tra quyền thật, và không có tầng cache khác replay dữ liệu phiên cũ. Nếu một trong những điều kiện ấy sai, `shareReplay` ở cuối không thể tự bảo đảm cách ly.

### Scope thay đổi lúc GET còn pending

```text
verifiedSession$:  epoch7/T-10 ───────── epoch8/T-20 ───── logout
                      │                       │                │
state$:          loading A                 loading B       signed-out
                      │                       │
HTTP:             GET T-10 (bị cancel)    GET T-20
                                                   └── loaded B
```

Khi T-20 tới, `switchMap` hủy subscription GET T-10. Một callback đã thoát ra ngoài Observable, Promise hoặc SDK không hỗ trợ cancel có thể vẫn được gọi; vì thế tầng cập nhật state của hệ thống lớn hơn có thể cần **guard epoch/request ID** trước khi commit. Với kết quả nhạy cảm, cần reset UI ngay khi auth scope đổi, không chờ một bridge async/Signals stabilization nếu điều đó để lộ dữ liệu trong cửa sổ chuyển phiên.

## 18. Component `OnPush` đọc đúng một nguồn trạng thái

```ts
// equipment-catalog.component.ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-equipment-catalog',
  standalone: true,
  imports: [AsyncPipe],
  providers: [EquipmentCatalogFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (catalog.state$ | async; as data) {
      @switch (data.kind) {
        @case ('signed-out') {
          <p>Đăng nhập để xem thiết bị được cấp quyền.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải thiết bị...</p>
        }
        @case ('error') {
          <p role="alert">Không thể tải thiết bị: {{ data.code }}</p>
        }
        @case ('loaded') {
          <p>{{ data.items.length }} thiết bị được phép hiển thị.</p>
          @for (item of data.items; track item.id) {
            <article>{{ item.title }}</article>
          }
          @if (data.items.length === 0) {
            <p>Tenant hiện tại chưa có thiết bị phù hợp.</p>
          }
        }
      }
    }
  `,
})
export class EquipmentCatalogComponent {
  readonly catalog = inject(EquipmentCatalogFacade);
}
```

`AsyncPipe` subscribe/unsubscribe theo vòng đời view và đánh dấu `OnPush` để Angular kiểm tra khi có emission. Component không tự giữ một `lastItems: Equipment[]` qua nhiều sessions; trạng thái **`loading/signed-out/error` không chứa item cũ**.

Nếu cần nhiều child panels cùng chia sẻ danh sách, provide `EquipmentCatalogFacade` tại **feature shell cha**, còn các child inject từ cha. Không đồng thời provide ở mỗi child khi mục tiêu là một request chung; ngược lại, hai panels độc lập có thể cần hai instances để không dùng chung state.

## 19. Khi dữ liệu đổi trong cùng session: làm mới phải là một hành động riêng

Facade ở mục 17 refetch khi **session khác**. Nếu user giữ nguyên T-10 nhưng một thiết bị đổi trạng thái sẵn sàng sau thao tác CRUD, session không đổi. Khi ấy `distinctUntilChanged(sameVerifiedSession)` sẽ không phát thêm, và `shareReplay` tiếp tục cung cấp snapshot cũ.

Đây không phải lỗi của `distinctUntilChanged`: **nguồn điều khiển reload đang thiếu**. Có thể thêm một command rõ ràng trong phạm vi session:

```ts
// Biến thể facade hỗ trợ reload; thay thế nhánh switchMap chính.
import {
  Subject, startWith, switchMap, concat, of,
  catchError, map, shareReplay, distinctUntilChanged,
} from 'rxjs';

private readonly refresh$ = new Subject<void>();

reload(): void {
  this.refresh$.next();
}

readonly state$ = this.session$.pipe(
  distinctUntilChanged(sameVerifiedSession),
  switchMap(session => {
    if (session.context === null) {
      return of<CatalogState>({ kind: 'signed-out' });
    }
    return this.refresh$.pipe(
      startWith(undefined),
      switchMap(() => concat(
        of<CatalogState>({ kind: 'loading', session }),
        this.api.listForTenant(session).pipe(
          map((items): CatalogState => ({
            kind: 'loaded', session, items,
          })),
          catchError((error: unknown) => of<CatalogState>({
            kind: 'error',
            session,
            code: error instanceof CatalogContractError
              ? 'INVALID_RESPONSE'
              : 'NETWORK_OR_SERVER',
          })),
        ),
      )),
    );
  }),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

**Đây là một phương án thay thế của facade ở mục 17**, không dán thêm field `state$` cùng tên vào class đang có. Khi session active, `startWith(undefined)` kích hoạt GET đầu tiên; `reload()` phát một event mới và `switchMap` hủy GET cũ vì đây là **GET dữ liệu hiện hành**, không phải POST tạo giao dịch. Khi logout, outer `switchMap` ngắt chuỗi refresh nội bộ và lập tức phát `signed-out`.

Nếu `reload()` được gọi khi **không có consumer nào** và stream đang không được subscribe, sự kiện Subject có thể không có người nhận. Khi một subscriber mới đến, `startWith` vẫn tải snapshot hiện hành; không dựa vào một reload event bị bỏ để giữ lịch sử hành động.

### Vì sao reload nên tách khỏi query state?

Một GET có thể cần được lặp lại với **cùng tenant và cùng bộ lọc**. Nếu chỉ dựa vào `distinctUntilChanged(scope)`, lần `reload` cùng tham số sẽ bị bỏ. Action “Tải lại” là **sự kiện**, còn session/query là **state**; hai khái niệm khác nhau cần hai lối điều phối rõ.

## 20. Nếu thực sự cần cache nhiều keys: chính sách không thể chỉ là `Map`

Một `Map<string, Observable<Equipment[]>>` có thể giúp reuse kết quả theo query. Nhưng khi dữ liệu có quyền truy cập, phải xác định một key **thuộc security scope**, không chỉ là tên resource.

Ví dụ các thành phần logic của key:

```text
scopeKey:
  sessionEpoch = 7
  userId       = U-01
  tenantId     = T-10
  permissionVersion = theo auth adapter nếu có

queryKey:
  cityId = HCM
  onlyAvailable = true
  sortBy = dailyPriceVnd
  page = 1

fullKey = scopedOwnerIdentity + normalizedQuery
```

Trong thực tế, có thể tránh dùng tên user/tenant thô trong key được log bằng cách dùng **một ID phiên opaque, không phải access token**, do auth layer cung cấp. Key không được làm lộ secret và phải phản ánh mọi điều kiện quyết định payload.

**Chính sách cache tối thiểu:**

1. **Tạo:** chỉ sau khi có verified scope; không cache response chưa validate.
2. **Tra cứu:** cùng security scope và cùng query đã chuẩn hóa.
3. **Invalidate:** ngay khi logout, tenant switch, role/permission thay đổi, mutation làm dữ liệu cũ sai, hoặc TTL chính sách hết.
4. **Hủy request:** request thuộc scope cũ không được commit; cần cancellation và correlation guard.
5. **Xóa tham chiếu:** loại entry khỏi Map và reset state giữ value cũ, không chỉ unsubscribe consumer.
6. **Giới hạn:** max entries, dung lượng, TTL nếu sản phẩm thật cần; không giữ cache nhạy cảm vô hạn.
7. **Quan sát:** metrics theo số entry/hit/miss, nhưng không log token hay payload private.

Một quyết định bảo thủ và thường dễ duy trì là **không cache dữ liệu nhạy cảm qua phiên**. Nếu cần cache vì hiệu năng/UX, thiết kế ownership, key, invalidation và bảo mật **trước** khi thêm `shareReplay`.

### Xóa Map entry vẫn chưa chắc xóa mọi bản sao

```ts
cache.delete(key);
```

Chỉ xóa **một tham chiếu** khỏi Map. Nếu component hoặc selector còn giữ `items` hoặc một `ReplaySubject` khác còn lưu value, dữ liệu vẫn còn trong bộ nhớ cho đến khi các tham chiếu ấy được giải phóng. JavaScript GC cũng không cung cấp cam kết “secure erase” bytes theo yêu cầu compliance; tránh giữ secrets trong những cache client ngay từ đầu.

## 21. Khi cần reset trên completion: `share` cấu hình tường minh

Một trường hợp hợp lệ: team muốn chia sẻ **một GET trong lúc đang chạy**, nhưng khi nó đã complete, subscriber đến sau phải **tạo GET mới** chứ không replay kết quả cũ. `shareReplay` mặc định **không phù hợp** với yêu cầu reset sau completion đó.

Với RxJS 7, có thể dùng `share` cùng connector `ReplaySubject` và policy reset:

```ts
import { ReplaySubject, share } from 'rxjs';

const sharedWhileActive$ = http.get<unknown>('/api/equipment').pipe(
  share({
    connector: () => new ReplaySubject<unknown>(1),
    resetOnError: true,
    resetOnComplete: true,
    resetOnRefCountZero: true,
  }),
);
```

Semantics mong muốn:

- Các subscribers đồng thời cùng nghe **một upstream**.
- Một subscriber tham gia khi GET còn active có thể nhận giá trị đã phát trong buffer, nếu có.
- Khi GET complete, connector được reset theo cấu hình, nên subscriber thuộc lượt kế tiếp có thể mở một GET mới.
- Nếu không còn subscriber khi GET đang active, upstream được unsubscribe.

**Nhưng `share` không tự xử lý bảo mật:** nó vẫn không phân quyền tenant, không kiểm tra response và không thay thế việc reset component state/caches khác. Reset lúc complete giúp giảm cache giữ lâu, nhưng auth isolation vẫn cần nguồn session đáng tin cậy.

### Trade-off phải test

Với một HTTP GET hoàn tất rất nhanh, hai component subscribe **lần lượt sau khi response complete** có thể tạo **hai GET** với cấu hình reset trên completion. Điều đó là đúng nếu chính sách muốn “không cache sau completion”; đừng kỳ vọng cùng lúc có **cache vĩnh viễn** và **luôn refetch khi subscriber mới đến** nếu chưa định nghĩa TTL/owner cụ thể.

## 22. `AsyncPipe` và hai component cùng hiển thị data

`AsyncPipe` quản lý subscription của mỗi lần sử dụng pipe, nhưng nó không **tự cache HTTP**. Nếu hai components subscribe cùng một cold Observable, có thể có hai GET. Nếu cả hai subscribe **cùng một instance `state$` đã được share**, chúng dùng chung upstream khi khoảng hoạt động chồng lắp.

```text
EquipmentShell (providers: [EquipmentCatalogFacade])
    ├─ EquipmentList (AsyncPipe đọc facade.state$)
    └─ EquipmentSummary (AsyncPipe đọc facade.state$)

Một facade instance:
    auth snapshot → switchMap GET → shareReplay → 2 consumers
```

Nhưng nếu component A tự `new Observable(...shareReplay(...))` trong getter, component B cũng tạo Observable riêng, hoặc mỗi child provide `EquipmentCatalogFacade` độc lập, thì **không còn một nguồn chia sẻ chung**.

### Cảnh báo về subscription tồn tại lâu

Một modal đóng nhưng feature shell vẫn đang mở có thể vẫn giữ một consumer ở phần summary; `refCount` khi ấy vẫn lớn hơn 0. Nếu dữ liệu nhạy cảm cần bị xóa ngay khi auth scope thay đổi, phải **phát reset/signed-out ngay qua luồng session**, không đợi tất cả components ngừng subscribe.

## 23. Signals: `toSignal` có thể giữ refCount luôn khác 0

`toSignal` biến một Observable thành Signal và **subscribe khi được tạo**, rồi thường quản lý teardown theo injection context. Điều này tiện cho UI, nhưng cũng thay đổi số consumer thật của `shareReplay`.

```ts
// equipment-catalog-signal.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-equipment-catalog-signal',
  standalone: true,
  providers: [EquipmentCatalogFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state(); as data) {
      <p>Trạng thái: {{ data.kind }}</p>
      @if (data.kind === 'loaded') {
        <p>{{ data.items.length }} thiết bị.</p>
      }
    }
  `,
})
export class EquipmentCatalogSignalComponent {
  private readonly catalog = inject(EquipmentCatalogFacade);

  readonly state = toSignal(this.catalog.state$, {
    initialValue: signedOutState,
  });
}
```

Ở đây `toSignal` là **consumer ngay cả trước khi template thật sự đọc `state()`**. Nếu `toSignal` được đặt trong một root singleton service, nó có thể giữ upstream subscription cả khi mọi view đã bị đóng. Dùng `refCount:true` không giúp ref count về 0 khi vẫn còn một consumer chủ động như vậy.

### Khi nào Signals tốt hơn giữ Observable?

- Signal rất phù hợp cho **state hiện hành**, `computed`, template `OnPush`.
- Observable/RxJS phù hợp cho **sự kiện, HTTP, teardown, cancellation, retry**.
- Chỉ tạo bridge ở một ranh giới có chủ sở hữu rõ; không chuyển vòng `toSignal → toObservable → toSignal` khi không có lý do.
- Nếu auth scope là Signal rồi được chuyển bằng `toObservable`, cần nhớ các lần `set` có thể được gom tới **stabilization**, khiến cancellation đi qua bridge đến muộn hơn việc thay đổi state đồng bộ. Với dữ liệu nhạy cảm, auth boundary phải có chính sách invalidate đồng bộ hoặc guard render/commit.

## 24. NgRx Store, Effects và `shareReplay`: đừng nhân bản source of truth

Một NgRx selector đã có nhiệm vụ dẫn xuất state từ Store. Thêm `shareReplay` vào mọi `store.select(selector)` thường không làm kiến trúc rõ hơn:

```ts
// Chống mẫu nếu stream không có ownership/invalidation:
const currentUserItems$ = store.select(selectVisibleItems).pipe(
  shareReplay(1),
);
```

Nếu selector đã được memoize và state root được quản lý đúng, cần hỏi **đang muốn tối ưu điều gì**: chi phí một projector, số consumers hay chi phí một HTTP request? NgRx Store selector không giống `http.get` cold request: mỗi consumer subscribe vào Store **không mặc nhiên tạo một GET**.

### Chia sẻ request nên ở nơi quản lý request

```text
NgRx Action → Effect → API request
                       └─ có thể dùng cache scoped khi nghiệp vụ cho phép
      ↓
Success/Failure action → Reducer/Entity state
      ↓
Selector/Signal selector → UI
```

Nếu Entity state đã chứa danh sách đang được phép hiển thị, đừng giữ thêm một HTTP `shareReplay` cache không gắn với epoch rồi cấp lại cho UI như một nguồn state thứ hai. Mỗi lần logout/tenant change phải reset **các slice chứa dữ liệu thuộc scope cũ**, vô hiệu hóa in-flight request qua correlation guard, và invalidate các cache data-access tương ứng.

**Actions stream khác Signal state.** Mỗi action mang một sự kiện/command; Signals và selectors thể hiện snapshot mới nhất. Không lấy cache replay cho một stream action nhạy cảm làm “lịch sử sự kiện”, cũng không giả định `shareReplay(1)` thay thế audit log/backend event store.

## 25. SSR, hydration và nguy cơ cache xuyên request

Với Angular SSR, hai request render có thể thuộc **hai user khác nhau** nhưng chạy trên cùng server process. Nếu một singleton ở **module/process scope ngoài request injector** giữ Observable hoặc giá trị cache, nó có thể trở thành đường rò dữ liệu giữa các request render.

```text
SSR request A (user A / tenant T-10):
  render service → GET A → cache A

SSR request B (user B / tenant T-20):
  reuse process-level cache A
  → HTML/transfer data của B có nguy cơ chứa kết quả A
```

Không mặc định mọi Angular root provider trong SSR là một process singleton; scope thực tế tùy cách bootstrap/render và DI configuration. Nhưng cũng **không được tự suy mọi field đều được reset per-request**. Cần kiểm tra hệ thống render thật:

- Provider chứa cache được tạo **trong request injector** hay trong biến module static/global?
- Có `Map` process-wide nào dùng key không có security scope?
- Có dữ liệu user trong `TransferState` hoặc hydration payload không?
- Client hydrate có dùng dữ liệu đã xác minh đúng phiên không, hay replay stale response?
- Có tránh duplicate GET bằng TransferState nhưng quên kiểm tra scope không?
- Tests có mô phỏng **hai SSR requests liên tiếp của hai user** trên cùng process không?

Với dữ liệu nhạy cảm, phương án an toàn thường là **request-scoped state**, cache riêng theo verified request và không giữ trong biến toàn cục vượt request. Backend vẫn phải xác thực quyền.

## 26. Phân biệt các lớp dữ liệu nhạy cảm cần tránh cache

Không phải dữ liệu nào cũng có cùng yêu cầu. Xác định rõ trước khi dùng `shareReplay`:

| Loại dữ liệu | Ví dụ | Khuyến nghị |
|---|---|---|
| Tĩnh công khai | Danh sách tỉnh/thành công khai, cấu hình public | Có thể cache theo version/TTL |
| Theo tài khoản | Profile, quyền tính năng, tài liệu của user | Scope theo user/epoch; invalidate khi logout |
| Theo tenant | Danh sách thiết bị riêng, giá hợp đồng, báo cáo | Scope tenant + quyền + epoch |
| Giao dịch | Lịch sử đơn, hóa đơn, thanh toán | Tránh cache rộng; bảo vệ truy cập và invalidation |
| Secrets | Access/refresh token, mã xác thực, thông tin định danh nhạy cảm | **Không đặt trong replay cache UI** nếu không cần |
| Thay đổi liên tục | Availability, tồn kho, hạn mức | Không coi replay value là dữ liệu luôn mới |

Cache có thể cải thiện UX nhưng **không nên là nguồn cấp quyền**. Một `loaded` value có thể hợp lệ tại thời điểm tải mà trở nên không hợp lệ ngay sau khi quyền bị thu hồi, tenant đổi hoặc server sửa trạng thái.

### Khác nhau giữa bảo mật và tính mới

Hai rủi ro cần test riêng:

1. **Freshness bug:** Cùng user/tenant, dữ liệu đã thay đổi nhưng UI còn replay bản cũ. Sửa bằng refresh/TTL/invalidation.
2. **Authorization/scope bug:** Khác user/tenant hoặc quyền, UI replay dữ liệu không được phép. **Phải chặn ngay bằng scope guard/teardown**, không chờ TTL hết.

Trong code review, đừng chấp nhận câu “cache chỉ 5 phút” như câu trả lời cho rủi ro đổi người dùng trong 5 phút ấy.

## 27. Timeline nguy hiểm khi một request về đúng lúc logout

Ngay cả khi facade đã đặt `switchMap` theo session, cần xác định ai báo logout và **bao lâu sau khi logout được xác minh thì event đến pipeline**.

```text
T0: epoch7/T-10 đang loading, GET A pending
T1: auth xác minh logout / tenant switch
T2: verifiedSession$ phát epoch8/signed-out
T3: switchMap unsubscribe GET A
T4: state$ phát signed-out, UI xóa dữ liệu A
T5: callback SDK cũ của A trả về ngoài RxJS subscription
T6: guard epoch từ chối commit callback A
```

Trong một `BehaviorSubject` được cập nhật đồng bộ ở T2, `switchMap` ngắt GET cũ ngay khi event phát. Nhưng **T1→T2** có thể là một khoảng trễ nếu auth state đi qua một bridge bất đồng bộ hoặc queue; backend có thể đã trả response trong khoảng ấy.

Do vậy:

- **Nguồn auth** phải cung cấp cơ chế invalidation đúng lúc, không dùng một Signal chuyển qua `toObservable` rồi mặc định nó phát đồng bộ tại mỗi `set`.
- **Trạng thái UI** không được coi giá trị cache là bằng chứng user còn quyền.
- **Guard epoch/requestId** phải được kiểm tra ngay trước khi commit kết quả từ các nguồn không thể hủy.
- **GET unsubscribe** thường dừng subscriber, nhưng không tự xóa cache nơi khác.
- **POST unsubscribe** không chứng minh server rollback giao dịch; không áp dụng `switchMap` latest-wins một cách máy móc cho thao tác ghi.

### Cảnh báo về các giá trị “đến muộn” từ `Promise`

Một `Promise` đã chạy không hỗ trợ cancellation chỉ bằng unsubscribe của `from(promise)`. RxJS có thể ngăn deliver notification đến subscriber đã hủy, nhưng nếu callback bên ngoài vẫn ghi một Store/signal khác, kết quả cũ có thể xuất hiện. Nơi ghi state cần kiểm tra **epoch/operation ID** và quyền còn hiệu lực.

## 28. Chi phí của shareReplay: không chỉ mạng và RAM

Khi cân nhắc cache, cần đo các đại lượng:

| Đại lượng | Câu hỏi quan sát | Dấu hiệu bất thường |
|---|---|---|
| Số GET | Một lần tải có bao nhiêu request? | Hai panels cùng scope gọi hai GET không cần |
| Active subscriptions | Hết consumer còn upstream không? | WebSocket/interval vẫn sống |
| Replay buffer | Có giá trị gì, được giữ ở scope nào? | Dữ liệu tenant A sống trong root service |
| Memory | Đóng/mở feature nhiều lần RAM tăng không? | Map cache không giới hạn |
| Freshness | Lúc dữ liệu đổi, khi nào UI cập nhật? | Replay dữ liệu cũ mà không refresh |
| Scope correctness | A→B→A có lẫn kết quả không? | Late response ghi đè state hiện hành |
| Error resilience | Sau HTTP 503 còn retry được không? | Cache error state vĩnh viễn |
| Debugging | Có thấy scope epoch/request ID không? | Khó phân biệt stale với success |
| Privacy | Các log/DevTools/SSR payload chứa gì? | Dữ liệu private đi vào vùng không kiểm soát |

**Không tự suy “shareReplay giảm request nên chắc chắn tốt”.** Nếu refCount giữ một WebSocket lâu dài hoặc cache root làm sai quyền, tiết kiệm vài GET không đáng để đánh đổi tính đúng và bảo mật.

## 29. TestScheduler: chứng minh có một upstream và có replay

Với một Observable cold, kiểm thử không chỉ các giá trị `next` mà cả **subscription tới nguồn**. `TestScheduler` rất hợp cho trường hợp ấy:

```ts
// share-replay.marble.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { shareReplay } from 'rxjs';

function makeTestScheduler(): TestScheduler {
  return new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
}

describe('shareReplay multicast/replay', () => {
  it('hai consumer chung một upstream; consumer sau nhận replay', () => {
    const scheduler = makeTestScheduler();

    scheduler.run(({
      cold, expectObservable, expectSubscriptions,
    }) => {
      const source$ = cold('--a--b---|', {
        a: 'E-14',
        b: 'E-42',
      });
      const shared$ = source$.pipe(
        shareReplay({ bufferSize: 1, refCount: true }),
      );

      // A subscribe tại frame 0, nhận a=2, b=5, complete=9.
      expectObservable(shared$).toBe('--a--b---|', {
        a: 'E-14', b: 'E-42',
      });

      // B subscribe tại frame 4: nhận a từ replay ngay frame 4,
      // rồi nhận b mới tại frame 5.
      expectObservable(shared$, '----^------!').toBe(
        '----ab---|',
        { a: 'E-14', b: 'E-42' },
      );

      // Cả hai dùng chung một subscription upstream.
      expectSubscriptions(source$.subscriptions)
        .toBe('^--------!');
    });
  });
});
```

Đây là test cho một **nguồn hữu hạn**: upstream bắt đầu frame 0, hoàn tất frame 9. Nếu không dùng `shareReplay` và cả hai subscribe trực tiếp vào `cold` source, mỗi subscription sẽ thấy một lịch phát riêng và upstream có thể được đăng ký **hai lần**.

### Có replay không đồng nghĩa vừa fetch lại

Ở frame 4, consumer B nhận `E-14` **từ buffer**, không phải HTTP request mới. Chính cơ chế này hữu ích khi hai panels đang ở **cùng scope**, nhưng nguy hiểm nếu subscriber B là một tenant khác mà cache không đổi key/invalidate.

## 30. TestScheduler: refCount bằng 0 trước completion phải unsubscribe

Thử mở view, đóng trước khi source complete, rồi mở lại:

```ts
it('refCount:true unsubscribe upstream trước completion rồi subscribe lại',
   () => {
  const scheduler = makeTestScheduler();

  scheduler.run(({
    cold, expectObservable, expectSubscriptions,
  }) => {
    const source$ = cold('--a--b---|', {
      a: 'first', b: 'second',
    });
    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    // View 1: start=0, unsubscribe=4, chỉ kịp nhận a.
    expectObservable(shared$, '^---!').toBe('--a-', {
      a: 'first',
    });

    // View 2: start=6, upstream khởi động lại.
    // Giá trị a đến sau 2 frame, tức frame 8.
    expectObservable(shared$, '------^---!').toBe(
      '--------a-',
      { a: 'first' },
    );

    expectSubscriptions(source$.subscriptions).toBe([
      '^---!',
      '------^---!',
    ]);
  });
});
```

Ở ví dụ này **cả hai lần hủy đều xảy ra trước completion của nguồn tương ứng**. `refCount:true` làm upstream dừng khi không còn consumer, nên subscribe thứ hai mở lại source. Nếu đổi cấu hình thành `shareReplay(1)` với `refCount:false`, test kỳ vọng hai subscriptions upstream sẽ **không còn đúng**.

**Giới hạn:** Test chứng minh RxJS teardown ở một nguồn cold giả; để xác nhận GET Angular thật đã bị hủy ở client, vẫn cần `HttpTestingController`.

## 31. HTTP test: completed GET vẫn replay dù refCount đã về 0

Test tiếp theo chứng minh trực tiếp hiểu nhầm phổ biến: `refCount:true` không phải “clear cache on unsubscribe after complete”.

```ts
// share-replay.completed-http.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient, HttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { shareReplay } from 'rxjs';

const e14: Equipment = {
  id: 'E-14', tenantId: 'T-10', title: 'Xe đạp',
  available: true, dailyPriceVnd: 60000,
};
const e31: Equipment = {
  id: 'E-31', tenantId: 'T-10', title: 'Ống kính',
  available: false, dailyPriceVnd: 45000,
};
const e42: Equipment = {
  id: 'E-42', tenantId: 'T-20', title: 'Máy khoan',
  available: true, dailyPriceVnd: 85000,
};

describe('shareReplay cache after HTTP completion', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('subscriber sau nhận dữ liệu hoàn tất, không GET lần hai', () => {
    const httpClient = TestBed.inject(HttpClient);
    const http = TestBed.inject(HttpTestingController);

    const shared$ = httpClient.get<readonly Equipment[]>(
      '/api/tenants/T-10/equipment',
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    const seenA: (readonly Equipment[])[] = [];
    const subA = shared$.subscribe(value => seenA.push(value));
    http.expectOne('/api/tenants/T-10/equipment')
      .flush([e14, e31]);
    expect(seenA[0]?.map(item => item.id))
      .toEqual(['E-14', 'E-31']);
    subA.unsubscribe();

    // GET đã complete; đối tượng shared$ vẫn còn trong scope test.
    const seenB: (readonly Equipment[])[] = [];
    const subB = shared$.subscribe(value => seenB.push(value));
    expect(seenB[0]?.map(item => item.id))
      .toEqual(['E-14', 'E-31']);
    http.expectNone('/api/tenants/T-10/equipment');

    subB.unsubscribe();
    http.verify();
  });
});
```

Đây là hành vi cache **đúng kỹ thuật** trong cùng một scope. Nó trở thành lỗi bảo mật khi cùng `shared$` được cấp cho tenant khác mà không kiểm tra quyền/cache key.

### Một test phản ví dụ cho root cache sai

Từ service `UnsafeTenantCache` ở mục 7, thực hiện:

```ts
// Test minh họa phát hiện lỗi; dùng chung TestBed HTTP setup mục 31.
const unsafe = TestBed.inject(UnsafeTenantCache);
const http = TestBed.inject(HttpTestingController);

let first: readonly PrivateEquipment[] | undefined;
unsafe.equipmentFor('T-10').subscribe(value => { first = value; });
http.expectOne('/api/tenants/T-10/equipment').flush([e14, e31]);

let second: readonly PrivateEquipment[] | undefined;
unsafe.equipmentFor('T-20').subscribe(value => { second = value; });
http.expectNone('/api/tenants/T-20/equipment');

// Assertion MÔ TẢ BUG: giá trị của T-10 bị dùng lại cho T-20.
expect(second?.map(item => item.tenantId)).toEqual(['T-10', 'T-10']);
http.verify();
```

Trong test minh họa này cần thêm provider `UnsafeTenantCache` nếu class không nằm trong TestBed injector, và `PrivateEquipment` là kiểu từ đoạn chống mẫu ở mục 7. Đây là **trích đoạn cố tình chứng minh bug**, không phải test acceptance cho sản phẩm. Test acceptance đúng phải yêu cầu **T-20 không nhận dữ liệu T-10** và cần một GET riêng cho T-20 hoặc một cache entry đã được quyền xác minh.

## 32. Test tích hợp facade: cùng tenant, hai consumer, một GET

Từ đây ta dùng **facade theo session** ở mục 17. Một `BehaviorSubject` giả phát verified session snapshots, HTTP được điều khiển bằng `HttpTestingController`.

```ts
// equipment-catalog.facade.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { BehaviorSubject } from 'rxjs';

const sessionA: VerifiedSession = {
  epoch: 7,
  context: { userId: 'U-01', tenantId: 'T-10' },
};
const sessionB: VerifiedSession = {
  epoch: 8,
  context: { userId: 'U-02', tenantId: 'T-20' },
};

describe('EquipmentCatalogFacade scoped sharing', () => {
  let sessionSource: BehaviorSubject<VerifiedSession>;
  let facade: EquipmentCatalogFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    sessionSource = new BehaviorSubject<VerifiedSession>(
      signedOutSession
    );

    TestBed.configureTestingModule({
      providers: [
        EquipmentCatalogFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: VERIFIED_SESSION$,
          useValue: sessionSource.asObservable(),
        },
      ],
    });

    facade = TestBed.inject(EquipmentCatalogFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
    sessionSource.complete();
  });

  it('hai subscribers trong cùng scope chỉ tạo một GET', () => {
    const aStates: CatalogState[] = [];
    const bStates: CatalogState[] = [];
    const a = facade.state$.subscribe(x => aStates.push(x));
    const b = facade.state$.subscribe(x => bStates.push(x));

    expect(aStates.at(-1)?.kind).toBe('signed-out');
    expect(bStates.at(-1)?.kind).toBe('signed-out');

    sessionSource.next(sessionA);
    const requests = http.match(req =>
      req.method === 'GET'
      && req.url === '/api/tenants/T-10/equipment'
    );
    expect(requests.length).toBe(1);
    expect(aStates.at(-1)?.kind).toBe('loading');
    expect(bStates.at(-1)?.kind).toBe('loading');

    requests[0].flush([e14, e31]);
    const aLast = aStates.at(-1);
    const bLast = bStates.at(-1);
    expect(aLast?.kind).toBe('loaded');
    expect(bLast?.kind).toBe('loaded');
    if (aLast?.kind === 'loaded' && bLast?.kind === 'loaded') {
      expect(aLast.items.map(item => item.id)).toEqual(['E-14', 'E-31']);
      expect(bLast.items.map(item => item.id)).toEqual(['E-14', 'E-31']);
    }

    a.unsubscribe();
    b.unsubscribe();
  });
});
```

**Kết quả kỳ vọng:** hai consumers **cùng một facade instance**, cùng verified session A, dùng chung một GET T-10. Không phải “root cache toàn ứng dụng”: nếu hai panel độc lập cố ý có hai facade instances, bài test khác phải cho phép hai GET độc lập.

## 33. Test A → logout → B: không replay dữ liệu phiên trước

Đây là test acceptance quan trọng nhất khi dữ liệu nhạy cảm:

```ts
it('logout reset buffer hiện hành; tenant B không nhận tenant A', () => {
  const seen: CatalogState[] = [];
  const subA = facade.state$.subscribe(x => seen.push(x));

  sessionSource.next(sessionA);
  http.expectOne('/api/tenants/T-10/equipment')
    .flush([e14, e31]);
  expect(seen.at(-1)?.kind).toBe('loaded');

  // Auth adapter xác minh logout với generation mới.
  sessionSource.next({ epoch: 8, context: null });
  expect(seen.at(-1)).toEqual({ kind: 'signed-out' });
  http.expectNone('/api/tenants/T-10/equipment');

  // Consumer đến SAU logout không được replay loaded A.
  const lateSeen: CatalogState[] = [];
  const late = facade.state$.subscribe(x => lateSeen.push(x));
  expect(lateSeen).toEqual([{ kind: 'signed-out' }]);

  const activeB: VerifiedSession = {
    epoch: 9,
    context: sessionB.context,
  };
  sessionSource.next(activeB);
  expect(lateSeen.at(-1)?.kind).toBe('loading');

  const requestB = http.expectOne('/api/tenants/T-20/equipment');
  requestB.flush([e42]);
  const last = lateSeen.at(-1);
  expect(last?.kind).toBe('loaded');
  if (last?.kind === 'loaded') {
    expect(last.session.epoch).toBe(9);
    expect(last.session.context?.tenantId).toBe('T-20');
    expect(last.items.map(item => item.id)).toEqual(['E-42']);
    expect(last.items.some(item => item.tenantId === 'T-10'))
      .toBeFalse();
  }

  subA.unsubscribe();
  late.unsubscribe();
});
```

Ở test này **GET A đã complete trước logout** nhưng facade stream **chưa complete** vì verified session còn sống. Khi auth stream phát logout, `switchMap` đưa **`signed-out`** thành giá trị hiện hành để replay; khi B đăng nhập, nó đưa **`loading B`** rồi mới **`loaded B`**. Đó là một khác biệt quan trọng với root field `cached$` chỉ được khởi tạo một lần.

**Cẩn trọng:** Khi một UI đã hủy hết subscribers, `refCount:true` ngắt stream và một lần subscribe mới phải nhận được **current verified session**. Test dùng BehaviorSubject bảo đảm điều đó. Nếu nguồn auth chỉ phát event mà không có current snapshot, có thể xuất hiện khoảng không có quyền được xác minh hoặc không có request mới.

## 34. Test đổi tenant khi GET A còn pending

```ts
it('scope B đến làm GET A bị unsubscribe trước khi commit', () => {
  const seen: CatalogState[] = [];
  const sub = facade.state$.subscribe(x => seen.push(x));

  sessionSource.next(sessionA);
  const pendingA = http.expectOne('/api/tenants/T-10/equipment');
  expect(pendingA.cancelled).toBeFalse();

  sessionSource.next(sessionB);
  expect(pendingA.cancelled).toBeTrue();
  expect(seen.at(-1)?.kind).toBe('loading');

  const requestB = http.expectOne('/api/tenants/T-20/equipment');
  requestB.flush([e42]);
  const last = seen.at(-1);
  expect(last?.kind).toBe('loaded');
  if (last?.kind === 'loaded') {
    expect(last.session.epoch).toBe(8);
    expect(last.items.map(item => item.id)).toEqual(['E-42']);
  }

  sub.unsubscribe();
});
```

**Không gọi `pendingA.flush([e14])` sau khi nó đã bị cancel** để giả lập điều không thể deliver đến HttpClient subscriber cũ. Nếu cần chứng minh callback từ SDK không hỗ trợ cancellation sẽ bị guard, hãy kiểm thử **nơi commit state** với một outcome mang `epoch=7` trong khi state hiện hành là `epoch=8`.

### Test logout khi GET đang chờ

```ts
it('logout khi pending hủy GET và chỉ phát signed-out', () => {
  const seen: CatalogState[] = [];
  const sub = facade.state$.subscribe(x => seen.push(x));
  sessionSource.next(sessionA);
  const pending = http.expectOne('/api/tenants/T-10/equipment');

  sessionSource.next({ epoch: 8, context: null });
  expect(pending.cancelled).toBeTrue();
  expect(seen.at(-1)).toEqual({ kind: 'signed-out' });
  http.expectNone('/api/tenants/T-10/equipment');

  sub.unsubscribe();
});
```

Các test này kiểm tra cancellation **client-side** và kết quả state. Chúng không chứng minh backend đã quên dữ liệu của user A, không chứng minh session cookie đã bị invalidate, và không thay thế backend authorization.

## 35. Test refCount: hết consumer trước response thì GET bị hủy

```ts
it('consumer cuối rời trước HTTP completion thì GET cancel', () => {
  sessionSource.next(sessionA);
  const seen: CatalogState[] = [];
  const only = facade.state$.subscribe(x => seen.push(x));

  const pending = http.expectOne('/api/tenants/T-10/equipment');
  expect(seen.at(-1)?.kind).toBe('loading');
  expect(pending.cancelled).toBeFalse();

  only.unsubscribe();
  expect(pending.cancelled).toBeTrue();

  // Cùng facade nhưng session stream đã được reset khi refCount=0
  // trong lúc outer source còn active.
  const again: CatalogState[] = [];
  const second = facade.state$.subscribe(x => again.push(x));
  const requestAgain = http.expectOne(
    '/api/tenants/T-10/equipment'
  );
  requestAgain.flush([e14, e31]);
  expect(again.at(-1)?.kind).toBe('loaded');

  second.unsubscribe();
});
```

Test này xác minh **outer session stream chưa complete** nhưng không còn downstream consumer, nên `refCount:true` làm GET pending bị unsubscribe. Khác với mục 31: ở đó **chính nguồn HTTP đã complete**, nên một `shared$` đơn lẻ có thể tiếp tục giữ replay value dù không còn subscriber.

Nếu thay đổi facade để dùng `toSignal(state$)` trong một root singleton, GET có thể không bị cancel khi component unsubscribe vì `toSignal` vẫn là consumer. Vì vậy test phải được điều chỉnh theo **owner thật** thay vì chỉ sửa expected cho xanh.

## 36. Test lỗi parser, HTTP 503 và phục hồi

Một cache chứa error-state hoàn tất có thể khiến user không thể thử lại. Ở facade theo session, lỗi được bắt **bên trong inner GET**, outer session stream vẫn sống. Khi verified session epoch thay đổi hoặc có `reload()` explicit, có thể mở GET mới.

```ts
it('response sai shape thành INVALID_RESPONSE; epoch mới tải lại', () => {
  const seen: CatalogState[] = [];
  const sub = facade.state$.subscribe(x => seen.push(x));

  sessionSource.next(sessionA);
  http.expectOne('/api/tenants/T-10/equipment')
    .flush({ wrongShape: true });

  const broken = seen.at(-1);
  expect(broken?.kind).toBe('error');
  if (broken?.kind === 'error') {
    expect(broken.code).toBe('INVALID_RESPONSE');
  }

  // Demo auth tạo epoch mới, dù vẫn là cùng user/tenant.
  sessionSource.next({
    epoch: 8,
    context: sessionA.context,
  });
  const retry = http.expectOne('/api/tenants/T-10/equipment');
  retry.flush([e14, e31]);
  expect(seen.at(-1)?.kind).toBe('loaded');

  sub.unsubscribe();
});
```

Ví dụ dùng epoch mới để chứng minh **cùng tenant nhưng thế hệ phiên mới không reuse dữ liệu cũ**. Trong sản phẩm thật, không tăng epoch chỉ để retry request: dùng `reload()` có chủ đích như mục 19 và để auth adapter là nguồn phát epoch.

```ts
it('HTTP 503 thành NETWORK_OR_SERVER; logout vẫn hoạt động', () => {
  const seen: CatalogState[] = [];
  const sub = facade.state$.subscribe(x => seen.push(x));
  sessionSource.next(sessionA);

  http.expectOne('/api/tenants/T-10/equipment').flush(
    { message: 'temporarily unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );
  const afterError = seen.at(-1);
  expect(afterError?.kind).toBe('error');
  if (afterError?.kind === 'error') {
    expect(afterError.code).toBe('NETWORK_OR_SERVER');
  }

  sessionSource.next({ epoch: 8, context: null });
  expect(seen.at(-1)).toEqual({ kind: 'signed-out' });
  sub.unsubscribe();
});
```

Hai test này không cần `setTimeout`, Promise delay hay timer thật; `HttpTestingController.flush()` quyết định thời điểm response. Nếu muốn thử retry với backoff/debounce, hãy tách operator thời gian để dùng `TestScheduler` ở bộ test khác.

## 37. Test A → B → A: cùng tenant cũ vẫn phải là phiên mới

Không đủ nếu chỉ so `tenantId`. Một người có thể quay lại T-10 sau logout/chuyển tenant, nhưng dữ liệu hoặc quyền đã khác.

```ts
it('trở lại tenant A với epoch mới phải tải snapshot mới', () => {
  const seen: CatalogState[] = [];
  const sub = facade.state$.subscribe(x => seen.push(x));

  sessionSource.next(sessionA); // epoch 7 / T-10
  http.expectOne('/api/tenants/T-10/equipment')
    .flush([e14, e31]);

  sessionSource.next(sessionB); // epoch 8 / T-20
  http.expectOne('/api/tenants/T-20/equipment')
    .flush([e42]);

  // A quay lại, nhưng là một thế hệ phiên mới, epoch 9.
  sessionSource.next({
    epoch: 9,
    context: sessionA.context,
  });
  const newA = http.expectOne('/api/tenants/T-10/equipment');
  const changedE14: Equipment = {
    ...e14,
    available: false,
  };
  newA.flush([changedE14]); // Bộ dữ liệu đã thay đổi.

  const last = seen.at(-1);
  expect(last?.kind).toBe('loaded');
  if (last?.kind === 'loaded') {
    expect(last.session.epoch).toBe(9);
    expect(last.items).toEqual([changedE14]);
    expect(last.items).not.toContain(e31); // Không replay catalog cũ.
  }

  sub.unsubscribe();
});
```

Nếu cache được key duy nhất theo `tenantId='T-10'` và giữ lâu, lần epoch 9 có thể nhận lại `[E-14,E-31]` của epoch 7. Đây là một **lỗi stale/freshness** có thể trở thành lỗi bảo mật khi role/permission đã thay đổi. Key cache hoặc invalidation phải xét **phiên/quyền hiện hành**, không chỉ tên tenant.

## 38. Test DOM OnPush: dữ liệu tenant A phải biến mất sau logout

Một stream đúng chưa đủ nếu component vô tình giữ một `lastItems` riêng. Test DOM giúp chứng minh người dùng **không còn thấy thông tin A** sau khi auth thay đổi.

```ts
// equipment-catalog.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { BehaviorSubject } from 'rxjs';

describe('EquipmentCatalogComponent privacy boundary', () => {
  it('OnPush xóa catalog A khi logout rồi chỉ hiện B',
     async () => {
    const verified$ = new BehaviorSubject<VerifiedSession>(sessionA);

    await TestBed.configureTestingModule({
      imports: [EquipmentCatalogComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: VERIFIED_SESSION$,
          useValue: verified$.asObservable(),
        },
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(
      EquipmentCatalogComponent
    );
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
    http.expectOne('/api/tenants/T-10/equipment').flush([e14, e31]);
    await fixture.whenStable();
    fixture.detectChanges();

    const text = () =>
      (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text()).toContain('Xe đạp');
    expect(text()).toContain('Ống kính');

    verified$.next({ epoch: 8, context: null });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(text()).toContain('Đăng nhập để xem thiết bị');
    expect(text()).not.toContain('Xe đạp');
    expect(text()).not.toContain('Ống kính');

    verified$.next({
      epoch: 9,
      context: sessionB.context,
    });
    fixture.detectChanges();
    http.expectOne('/api/tenants/T-20/equipment').flush([e42]);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(text()).toContain('Máy khoan');
    expect(text()).not.toContain('Xe đạp');
    expect(text()).not.toContain('Ống kính');

    fixture.destroy();
    verified$.complete();
    http.verify();
  });
});
```

Ở bài này, mỗi lần `verified$.next(...)` đại diện cho **auth event đã được xác minh** trong môi trường test. Production không cho user tự phát `next` theo ý muốn để vượt qua quyền.

### Test destroy component khi GET còn pending

```ts
// Trích đoạn bổ sung trong một test có cùng TestBed providers:
const fixture = TestBed.createComponent(EquipmentCatalogComponent);
const http = TestBed.inject(HttpTestingController);
fixture.detectChanges();
const pending = http.expectOne('/api/tenants/T-10/equipment');

fixture.destroy();
expect(pending.cancelled).toBeTrue();
http.verify({ ignoreCancelled: true });
```

Vì facade được provide tại component, khi view bị destroy `AsyncPipe` unsubscribe, `refCount` về 0 và GET pending có thể bị hủy. **Nếu facade bị chuyển sang root hoặc có một `toSignal` root khác subscribe**, phép kiểm thử này có thể không còn đạt; phải thay đổi chính sách lifecycle có chủ đích chứ không chỉ sửa assertion.

## 39. Kiểm thử correlation guard cho nguồn không hỗ trợ cancellation

Một SDK callback hoặc Promise có thể hoàn thành trễ dù không còn là request hiện hành. Với dữ liệu phân quyền, kiểm tra **epoch và scope** ngay trước khi cập nhật Store/Signal.

```ts
// Hàm bảo vệ trước khi commit outcome từ một nguồn bên ngoài RxJS.
interface ScopeOutcome<T> {
  readonly epoch: number;
  readonly tenantId: string;
  readonly value: T;
}

function canCommitOutcome<T>(
  current: VerifiedSession,
  outcome: ScopeOutcome<T>,
): boolean {
  return current.context !== null
    && current.epoch === outcome.epoch
    && current.context.tenantId === outcome.tenantId;
}

describe('scope correlation', () => {
  it('outcome epoch cũ bị bỏ sau chuyển tenant', () => {
    const fromA: ScopeOutcome<readonly Equipment[]> = {
      epoch: 7,
      tenantId: 'T-10',
      value: [e14, e31],
    };
    expect(canCommitOutcome(sessionB, fromA)).toBeFalse();
  });

  it('đổi A → B → A vẫn loại outcome A phiên trước', () => {
    const newA: VerifiedSession = {
      epoch: 9,
      context: sessionA.context,
    };
    const stale: ScopeOutcome<readonly Equipment[]> = {
      epoch: 7,
      tenantId: 'T-10',
      value: [e14],
    };
    expect(canCommitOutcome(newA, stale)).toBeFalse();
  });
});
```

Hàm này là **lớp bảo vệ ở consumer commit** khi dùng một API không thể ngắt callback; nó không thay thế `switchMap` cancellation đối với Observable, không bảo đảm backend có quyền, và không tự xóa dữ liệu đang nằm ở cache khác.

## 40. Ma trận kiểm thử bắt buộc của `shareReplay`

| Ca | Cửa sổ/điều kiện | Điều cần khẳng định |
|---|---|---|
| Một subscriber | GET đang chạy | Một subscription upstream |
| Hai subscribers đồng thời | Cùng facade/scope | Một GET, cả hai nhận cùng dữ liệu |
| Subscriber đến giữa stream | Giá trị đã có | Nhận replay theo buffer |
| Consumer cuối rời trước complete | `refCount:true` | Upstream unsubscribe |
| HTTP đã complete | Cache instance còn giữ | Late subscriber có thể nhận replay |
| User logout sau loaded | Epoch tăng, context null | VM chỉ signed-out, không còn data A |
| B login sau A | Tenant khác | Có GET B, không nhận items A |
| GET A pending rồi chuyển B | Trước response | GET A cancel, B loading và loaded |
| B rồi quay về A | Epoch mới | Không reuse stale A phiên cũ |
| Cùng scope refresh | Data mutation | Request mới khi có command reload |
| HTTP 503 | Inner request lỗi | Error state, session stream còn sống |
| HTTP response sai tenant | Parser | Không phát loaded với item sai quyền |
| Hai panel độc lập | Hai DI owners | Không chia sẻ state ngoài ý muốn |
| Component destroy | GET pending | Client request cancel nếu không còn owner |
| Root `toSignal` | View đóng | Phát hiện consumer còn sống |
| TTL `windowTime` hết | HTTP đã complete | Không giả định refresh tự xảy ra |
| SSR hai requests khác user | Cùng server process | Không share cached value qua request |

Nên giữ **tests cho correctness + privacy**, không chỉ test “ít requests hơn”. Một cải tiến performance không đạt yêu cầu nếu T-20 nhìn thấy item của T-10 dù chỉ trong một frame.

## 41. Trước khi thêm `shareReplay`: quyết định bằng checklist

```text
1. Observable này có phải cold HTTP hay long-lived event stream?
2. Có bao nhiêu consumer? Họ có dùng CÙNG một instance Observable không?
3. Có thực sự cần replay không, hay chỉ cần multicast trong lúc active?
4. Source complete hoặc error khi nào? refCount=0 khi nào?
5. Ai giữ tham chiếu shared$? Root, route, shell hay component?
6. Dữ liệu có phụ thuộc user, tenant, role, session epoch, query không?
7. Auth scope đổi thì ai hủy request, reset UI và invalidate cache?
8. Cache có thể giữ một giá trị sau khi không còn consumer không?
9. Có một toSignal/AsyncPipe khác vẫn subscribe không?
10. Cần refresh sau mutation hoặc khi backend cập nhật như thế nào?
11. Nếu gặp timeout/error, retry sẽ tạo request mới bằng đường nào?
12. Có test A → logout → B và B → A epoch mới không?
13. Có test SSR/request-scope và persistence nếu feature dùng không?
14. Backend có thực thi authorization độc lập với client cache không?
```

Nếu không trả lời được các câu hỏi 4–8 đối với dữ liệu private, **chưa nên thêm một cache giữ lâu**. Có thể bắt đầu bằng cold HTTP được điều phối qua state owner rõ ràng, thêm `shareReplay` tại feature shell khi có bằng chứng cần chia sẻ và có test invalidation.

## 42. Bảng chống mẫu và hướng sửa

| Chống mẫu | Biểu hiện | Hướng sửa/test |
|---|---|---|
| `shareReplay(1)` trên `interval`/WebSocket không complete | Không consumer vẫn còn upstream | `refCount:true` nếu phù hợp, test source subscriptions |
| Chỉ thêm `refCount:true` vào cache HTTP hoàn tất | Subscriber mới vẫn nhận response cũ | Thay đổi owner/key/invalidation hoặc reset on complete |
| Root service giữ `cached$` khởi tạo theo tenant đầu tiên | T-20 nhận E-14 của T-10 | Test A→B; cache per scope hoặc switchMap theo auth |
| Chỉ key theo `equipmentId` | Hai user có quyền/giá khác vẫn share | Key theo quyền/scope đã xác minh hoặc không cache |
| Chỉ key theo `tenantId` | A→B→A vẫn nhận dữ liệu A epoch cũ | Include epoch/permission version, invalidate session |
| Key chứa access token | Token có thể lộ qua log/debug | Dùng opaque scope ID không phải secret |
| `shareReplay` trong getter | Mỗi getter call tạo shared$ mới | Giữ một Observable instance có owner |
| Cấp `shareReplay` cho nhiều tenants nhưng không reset state | Tàn dư dữ liệu private ở UI | Union `signed-out/loading/loaded/error`, reset sớm |
| `catchError(() => of(errorState))` trước replay, không refresh | Error state bị cache sau complete | Explicit reload hoặc outer session stream |
| Dùng `windowTime` như cache TTL tự động | Sau hết hạn không có request mới | Quản lý entry expiration và tạo source mới |
| Chỉ kiểm tra số GET mà không kiểm tra subscriber thứ hai | Cache đúng request count, sai quyền | Assert dữ liệu và scope của consumer mới |
| Dựa vào route destroy để logout | Route reuse giữ data | Invalidate từ auth event, không chỉ `ngOnDestroy` |
| `toSignal` trong singleton root | RefCount không về 0 | Đổi injection scope hoặc owner, test destroy |
| Hai child cùng provide facade để “share” | Mỗi child một HTTP | Provide tại feature shell chung |
| Dùng `combineLatest` với auth chưa initial | VM không có session hoặc gặp stale input | Dùng current verified session snapshot |
| Auth đổi qua `toObservable` nhưng nghĩ cancel đồng bộ | HTTP cũ có thể về trước effect | Guard render/commit và invalidate đúng lúc |
| Chỉ dùng `switchMap` để bảo vệ Promise/SDK callback | Callback cũ vẫn sửa state ngoài chain | Kiểm tra epoch/request ID trước commit |
| Tưởng unsubscribe POST nghĩa là hủy đơn | Server có thể đã ghi | Idempotency/reconciliation và API nghiệp vụ riêng |
| Cache `shareReplay` trên selector NgRx đã lưu state | Hai nguồn state tranh nhau | Xác định một owner; dùng selector thực |
| Cache private trong module variable của SSR | Có nguy cơ xuyên HTTP requests | Request scope, tests nhiều users cùng process |
| Lưu `response` nguyên vẹn trong log | Lộ dữ liệu qua telemetry | Redact, chỉ log metadata được phép |
| Xóa Map entry nhưng giữ component `lastItems` | Dữ liệu vẫn hiện sau logout | Reset mọi state owner và UI consumer |
| `shareReplay` dùng trên access token stream | Replay secrets không cần thiết | Không cache secrets trong UI stream |
| Test chỉ dùng `of(data)` | Không mô phỏng completion/unsubscribe | Marble/HTTP tests có vòng đời thực |
| Test dùng `HttpTestingController.verify()` rồi tuyên bố an toàn | Chỉ xác minh matched requests | Test context isolation và backend auth |
| Nhận HTTP success mà không validate response | Sai tenant/item vẫn vào cache | Parser runtime, guard reducer/state |

### Cách phát hiện một cache “ẩn” khi review

Tìm **nơi tạo** `shareReplay`, sau đó lần theo:

1. Field nào giữ Observable ấy?
2. Có bao nhiêu nơi gọi getter/factory và có tạo lại Observable không?
3. Subscription thật được tạo bởi ai: `AsyncPipe`, `toSignal`, `subscribe`, `Effect`, `TestBed`?
4. Trong điều kiện nào nguồn `complete/error` và `refCount` trở về 0?
5. Khi session thay đổi, code nào bỏ dữ liệu cũ **khỏi mọi owner**?

Một `shareReplay` nằm sâu trong data-access service không nhất thiết là nguồn gây lỗi; có thể chính một `BehaviorSubject` hoặc NgRx Entity state giữ dữ liệu tenant cũ. Điều quan trọng là lần theo **toàn bộ đường đi của dữ liệu**, không chỉ tìm một operator rồi quy lỗi.

## 43. Quy trình sửa một feature đã dùng cache sai

Ví dụ team đang có `UnsafeTenantCache` ở root và hai component sử dụng nó. Lộ trình giảm rủi ro:

1. **Chụp hợp đồng hiện tại.** Ghi các đường dữ liệu, ai là authoritative owner, nguồn auth nào đáng tin, route/SSR scope, số GET, tài nguyên nhạy cảm.
2. **Viết test tái hiện lỗi A → B.** Test nên fail trước khi sửa: A trả E-14/E-31, B phải có GET và không nhận item T-10. Thêm A→logout→B và A→B→A.
3. **Chọn owner rõ.** Nếu panels cùng một workflow, provide facade tại feature shell; nếu riêng biệt, scope từng panel. Đừng vừa dùng old cache vừa store mới để hai bên tự fetch.
4. **Đưa session vào data flow.** Dùng nguồn verified current session, epoch tăng, `switchMap` hủy GET cũ và phát `signed-out/loading` ngay khi scope thay.
5. **Đổi cách cache.** Có thể giữ `shareReplay({bufferSize:1,refCount:true})` **sau** pipeline theo session, hoặc dùng `share` với reset tường minh khi không muốn cache sau completion.
6. **Thêm invalidation.** Mutation/reload/query change và quyền thay đổi cần policy riêng. Đừng nghĩ `windowTime` tự xử lý.
7. **Bảo vệ nguồn ngoài RxJS.** Với SDK/Promise/callback hoặc Store update có đường dispatch độc lập, check request ID/epoch trước commit.
8. **Chạy tests theo lớp.** Marble subscription; HttpTestingController GET count/cancellation; TestBed DOM/DI; auth/SSR/backend tests ở tầng tương ứng.
9. **Đo tác động.** So số GET, ref count, memory, freshness, và nhất là **khả năng cách ly user/tenant**. Không tuyên bố đã tăng tốc nếu chưa đo.
10. **Rollout có rollback.** Chuyển theo feature, tránh đồng thời thay API, Router, Auth và Store nếu không cần. Dừng rollout khi có dữ liệu sai scope dù chỉ thoáng qua.

### Điều kiện không được thương lượng

Nếu B nhìn thấy một item của T-10, hệ thống **không đạt acceptance criteria** dù số GET giảm 50% và RAM ổn định. Quyền dữ liệu phải được bảo vệ bởi backend lẫn UI; performance chỉ được tối ưu sau tính đúng và cách ly phiên.

## 44. Bài tập thực hành: nhận diện cache sai và thiết kế lại

Một SPA Angular có hai panels **EquipmentList** và **EquipmentSummary**, cả hai cần dữ liệu cùng tenant. Ban đầu U-01/T-10/epoch7 đã được auth xác minh và server trả:

| Thiết bị | Tenant | Available | Giá VND/ngày |
|---|---|---|---:|
| E-14 (Xe đạp) | T-10 | true | 60.000 |
| E-31 (Ống kính) | T-10 | false | 45.000 |

Sau đó U-01 logout ở **epoch8**, U-02/T-20 đăng nhập ở **epoch9** và server trả **E-42 (Máy khoan), available=true, 85.000 VND/ngày**. Khi quay lại T-10 ở **epoch10**, server chỉ còn trả E-14 vì E-31 đã được gỡ. Mỗi response là một **snapshot độc lập của một phiên**, không cộng các giá trị giữa chúng.

Code cũ:

```ts
@Injectable({ providedIn: 'root' })
class LegacyEquipmentService {
  private readonly http = inject(HttpClient);
  private cache$?: Observable<unknown>;

  getForTenant(tenantId: string): Observable<unknown> {
    return this.cache$ ??= this.http.get(
      '/api/tenants/' + tenantId + '/equipment',
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}
```

### Phần A — Hiểu operator và vòng đời

1. Khi hai panels subscribe cùng một `cache$` đang pending, số GET kỳ vọng là bao nhiêu?
2. Nếu component cuối rời **trước HTTP completion**, `refCount:true` có thể làm gì?
3. Nếu HTTP đã complete, vì sao unsubscribe mọi panels không chứng minh dữ liệu bị xóa?
4. Thay cấu hình bằng `shareReplay(1)` có thể gây thêm lỗi gì với WebSocket không complete?
5. `ReplaySubject(1)` replay được cho late subscriber khác gì với việc gọi API lại?
6. `windowTime:60000` có tự refetch khi hết 60 giây không? Nếu HTTP đã complete thì late subscriber có thể quan sát gì?
7. `catchError(() => of({kind:'error'}))` trước `shareReplay` có thể làm gì với error state?
8. Vì sao hai component dùng `AsyncPipe` không tự có nghĩa là chúng share một HTTP request?
9. Nếu `toSignal` ở root service subscribe vào shared$ ngay khi app start, `refCount` có về 0 khi view đóng không?

### Phần B — Bảo vệ user/tenant

10. Với code `LegacyEquipmentService`, sau khi A đã tải thành công, B gọi `getForTenant('T-20')` thì có request T-20 không? Giá trị nào có thể được replay?
11. Vì sao chỉ thêm `refCount:true` không sửa lỗi này?
12. Cần thêm yếu tố gì vào cache ownership/key? Tại sao key chỉ bằng tenant có thể không đủ khi A → B → A?
13. Vì sao không nên đưa access token trực tiếp vào key của Map?
14. Logout phải reset những nơi giữ dữ liệu nào, ngoài một subscription?
15. Điều gì phải xảy ra ngay khi `verifiedSession$` phát `{epoch:8,context:null}`?
16. GET T-10 còn pending, auth phát T-20. `switchMap` dùng ở vị trí nào để hủy GET cũ?
17. Nếu callback SDK ngoài RxJS từ T-10 trả muộn khi T-20 active, cần guard nào?
18. Nếu tenant T-10 ở epoch10 chỉ còn E-14, có được replay E-31 từ epoch7 không?
19. Vì sao logout hoặc unsubscribe HTTP không thể thay thế backend authorization?
20. Dữ liệu nào không nên giữ trong một replay cache UI?

### Phần C — Thiết kế lại và kiểm thử

21. Viết `VerifiedSession` có `epoch/context` và một nguồn auth đã xác minh, phát initial signed-out.
22. Viết union `CatalogState` gồm `signed-out/loading/loaded/error`. Vì sao ba trạng thái đầu không nên cùng giữ một `items` mutable?
23. Viết `EquipmentCatalogFacade.state$` dùng `distinctUntilChanged`, `switchMap`, inner `catchError` và `shareReplay({bufferSize:1,refCount:true})`.
24. Đặt `shareReplay` **trước** hay **sau** `switchMap` theo session? Giải thích bằng timeline A→B.
25. Thêm phương án `reload()` cùng session khi E-31 bị gỡ, không đợi đổi epoch.
26. Khi nào chọn `share({connector:()=>new ReplaySubject(1),resetOnComplete:true,...})` thay cho `shareReplay`?
27. Viết marble test có hai subscribers chồng lắp, kiểm tra chỉ một upstream subscription và consumer sau nhận replay.
28. Viết marble test unsubscribe trước completion để chứng minh `refCount:true` reset.
29. Viết HTTP test một GET đã complete và late subscriber vẫn nhận buffer; nó nói gì về `refCount`?
30. Viết TestBed + `HttpTestingController` cho A → logout → B: B không thấy E-14/E-31 và có GET T-20.
31. Viết test A → logout → B → A, epoch10 trả chỉ E-14; vì sao phải có GET mới?
32. Viết test GET A pending khi đổi B, kiểm tra `pendingA.cancelled` và state loading/loaded B.
33. Viết DOM `OnPush` test để bảo đảm sau logout HTML không còn tên Xe đạp/Ống kính.
34. Một `toSignal` root giữ subscription dù panels đóng; thay DI scope thế nào cho hợp lý?
35. Kể ba câu hỏi cần kiểm tra ở SSR để tránh dữ liệu hai người dùng bị share qua server process.
36. Nếu feature dùng NgRx Store/Effects, nên cache ở đâu và vì sao không mặc định bọc mọi selector bằng `shareReplay`?

## 45. Đáp án và tiêu chí tự đối chiếu

**Operator/lifecycle (1–9):** Hai panels cùng subscribe **một `shared$` instance** trong lúc GET còn pending thường tạo **một GET**. `refCount:true` unsubscribe upstream khi không còn consumers **trước completion**; sau HTTP đã complete, buffer có thể vẫn được giữ bởi đối tượng Observable còn tham chiếu. `shareReplay(1)` có `refCount:false` mặc định trong RxJS 7, nguy hiểm cho long-lived streams không complete. Replay là phát **giá trị cache**, không phải fetch. `windowTime` chỉ giới hạn tuổi giá trị trong buffer, không tự đặt lịch refetch; sau nguồn complete và buffer hết hạn có thể chỉ thấy complete không có next. Error state được `catchError` chuyển thành next rồi complete có thể bị replay. `AsyncPipe` và `toSignal` là các consumers; phải cùng dùng một Observable instance mới chia sẻ được và một root `toSignal` có thể giữ refCount khác 0.

**Scope/bảo mật (10–20):** `LegacyEquipmentService` chỉ tạo cache lần đầu cho T-10; B gọi T-20 nhưng có thể vẫn nhận **E-14/E-31** và không có GET T-20. `refCount:true` không reset completion-cache và không tự key dữ liệu. Key/owner phải theo **verified user/tenant/epoch/quyền/query** phù hợp; không đưa token vào key. Logout cần invalidate cache ở Store, service, component, persistence/SSR nếu có. `verifiedSession$` phát signed-out làm VM không còn items A; B phát loading B rồi GET B. Outcome A đến muộn chỉ được commit nếu **epoch/tenant/request ID hiện hành** khớp. A ở epoch10 phải dùng snapshot mới, chỉ E-14. Backend phải xác thực quyền riêng; không cache secrets/tokens trong stream UI.

**Thiết kế/test (21–36):** `VerifiedSession` gồm `epoch` tăng qua mỗi session và `context` null khi logout; union `CatalogState` chặn việc pha loading/signed-out vô tình mang items cũ. `switchMap` đặt trên verified session **trước** `shareReplay`, với inner `catchError`, để response cũ bị cancel và replay buffer luôn đại diện trạng thái hiện hành. `reload` là command riêng để refetch cùng scope. `share` có `resetOnComplete:true` khi muốn subscriber đến sau mở GET mới, đổi lại mất cache sau complete. Marble tests so `expectSubscriptions`; HTTP tests đo URL/request count và canceled; DOM test sau logout phải không còn E-14/E-31; A→logout→B→A phải có GET epoch10. Với SSR cần kiểm tra cache nằm trong request injector, không có process-global private Map và hydration/TransferState đúng scope. Với NgRx, selector đọc state nguồn; cache request thuộc data-access/Effect có quyền sở hữu rõ, không biến selector cache thành một state owner thứ hai.

### Trường hợp so sánh cụ thể

| Thời điểm | Phiên | Dữ liệu được hiển thị hợp lệ |
|---|---|---|
| Load A | epoch7/T-10 | E-14, E-31 |
| Logout | epoch8/signed-out | Không có dữ liệu tenant |
| Load B | epoch9/T-20 (sau khi đăng nhập) | E-42 |
| Trở lại A | epoch10/T-10 | Chỉ E-14 (server đã bỏ E-31) |

Bảng trên mô tả **các snapshot của từng phiên**, không phải một chuỗi mua/thuê cần tính tổng. Mỗi sự kiện đổi ngữ cảnh được auth xác minh phải có **epoch tăng**, kể cả logout epoch8, B đăng nhập epoch9 và A quay lại epoch10. Các test A→B trực tiếp ở mục 34/37 là **kịch bản độc lập không có bước logout xen giữa**, nên B có thể mang epoch8 trong những test đó.

## 46. Ghi nhớ

**`shareReplay` chỉ biết multicasting, replay và subscription; nó không biết bảo mật, tuổi dữ liệu hay user hiện hành.** `refCount:true` có thể ngắt upstream còn active khi hết subscribers, nhưng không tự xóa cache của HTTP đã complete. `windowTime` không tự refresh, và root service giữ một Observable của tenant đầu tiên có thể replay dữ liệu sai scope cho người đến sau.

Với dữ liệu theo quyền, hãy bắt đầu từ **verified session và state owner**, đặt `switchMap` để hủy GET cũ khi scope đổi, phát `signed-out/loading` để xóa snapshot cũ, kiểm tra parser và **epoch/request ID** trước khi commit kết quả đến muộn, đồng thời để backend thực thi authorization độc lập. Chỉ thêm `shareReplay` ở một ranh giới chia sẻ có chủ sở hữu, cache key và invalidation được định nghĩa.

Cuối cùng, **kiểm thử cả những lúc không còn người xem**: unsubscribe trước completion, subscribe muộn sau completion, A→logout→B, A→B→A, HTTP pending khi đổi tenant, lỗi rồi reload, `toSignal` giữ subscription, DOM `OnPush` và SSR request isolation. Mục tiêu không chỉ là giảm GET hay RAM, mà là **mọi dữ liệu được phát lại đều còn đúng scope, đúng thời điểm và đúng quyền**.
