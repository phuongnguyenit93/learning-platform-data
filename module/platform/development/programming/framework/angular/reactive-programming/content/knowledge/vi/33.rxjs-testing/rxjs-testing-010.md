# Kiểm tra số lần thực thi nguồn khi share hoặc shareReplay

Một trang Angular có hai widget cùng đọc sản phẩm. Mỗi widget **subscribe** vào một Observable từ HttpClient. Nếu cả hai subscription vô tình làm phát sinh **hai HTTP GET**, ứng dụng tốn bandwidth, sinh loading state không cần thiết và có thể nhận các snapshot khác nhau. Bạn thêm **share()** hoặc **shareReplay(1)** rồi thấy “hết lỗi”. Nhưng điều gì chứng minh nguồn chỉ được thực thi một lần? Sau khi widget đầu bị hủy, GET còn sống không? Sau khi **cả hai** rời trang, lần subscribe tiếp theo có mở GET mới không? Người đến muộn nhận dữ liệu cũ, dữ liệu mới hay không nhận gì?

Đó là nội dung của bài **“Kiểm tra số lần thực thi nguồn khi share hoặc shareReplay”**, thuộc chương **Kiểm thử RxJS** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module hướng tới tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy công việc cũ và kiểm thử chuyển đổi trạng thái. Ở đây, trọng tâm là **đo và kiểm thử số lần subscribe upstream / thực thi cold source**, thay vì chỉ kiểm tra giá trị được phát ra ở downstream.

**Phạm vi:** Ví dụ dùng RxJS 7.x, Angular HttpClient testing, Jasmine và TestScheduler. Hành vi reset/cache của các phiên bản khác cần đối chiếu API thực tế trước khi áp dụng. Những đoạn code tách thành tên file minh họa một dự án, nhưng bài viết này là một tài liệu tự chứa.

## 1. Mục tiêu và câu hỏi kiểm thử

Sau bài, bạn cần làm được:

1. Phân biệt **subscriber ở downstream**, **subscription vào upstream**, **lần chạy factory cold**, **lần gọi HTTP**, **số emission** và **số lần teardown**.
2. Giải thích tại sao hai subscriber có thể chia sẻ **một upstream execution**, nhưng vẫn nhận **hai emission cho mỗi giá trị** tại vị trí quan sát riêng.
3. Chỉ ra khác biệt giữa **share()** và **shareReplay()** đối với người đăng ký đến muộn, hoàn tất nguồn và source lỗi.
4. Xác nhận hành vi của **refCount: true/false**, đặc biệt khi subscriber cuối rời đi trước khi nguồn hoàn tất.
5. Kiểm thử **subscribe lại sau hoàn tất**, **sau lỗi**, **sau khi không còn subscriber** và **sau invalidate cache**.
6. Dùng **spy/counter + controlled Observable/Subject** để kiểm thử execution count rõ ràng, không dựa vào log đoán.
7. Dùng **TestScheduler expectSubscriptions** để chứng minh chính xác số khoảng subscription vào cold source.
8. Dùng **HttpTestingController.expectOne/match/expectNone** xác nhận HTTP GET thực sự bị gộp, bị cancel hoặc được tạo lại.
9. Tránh đặt **tap, retry, share/shareReplay** sai vị trí khiến metric hoặc retry count bị hiểu nhầm.
10. Thiết kế nguồn Observable có **identity ổn định** trong Angular service và phân vùng cache theo query/user/tenant.
11. Biết khi nào không nên dùng replay hoặc refCount:false với **nguồn sống lâu**.
12. Viết các case regression cho race giữa subscriber mới, subscriber cũ, complete/error, destroy owner và làm mới dữ liệu.

## 2. “Số lần thực thi nguồn” nghĩa là gì?

Cùng một đoạn code có thể tạo ra nhiều con số khác nhau:

~~~text
const shared$ = source$.pipe(shareReplay(...));

Consumer A subscribe ─┐
                      ├──> shared$ ──> source$
Consumer B subscribe ─┘                  |
                                         ├── source subscribed: 1
                                         ├── cold factory executed: 1
                                         ├── HTTP requests created: 1 (nếu HttpClient GET)
                                         └── source teardown: khi complete/unsubscribe

source phát product P-1
  ├── Observer A nhận 1 giá trị
  └── Observer B nhận 1 giá trị

=> Upstream executions = 1
=> Downstream deliveries = 2
~~~

**Không đồng nhất các đại lượng sau:**

| Đại lượng | Tăng vào lúc nào? | Ý nghĩa |
| --- | --- | --- |
| **Observable factory creation** | Khi code gọi hàm tạo Observable | Chưa chắc đã subscribe |
| **Upstream subscriptions** | Mỗi khi shared chain thực sự subscribe nguồn | Thước đo chính của share |
| **Cold source executions** | Khi logic bên trong Observable cold chạy vì subscribe | Thường trùng upstream subscriptions |
| **HTTP GET requests** | Khi HttpClient cold Observable có subscription thực | Có thể đếm bằng HTTP testing backend |
| **Emissions** | Mỗi khi Observable phát next | Một execution có thể emit nhiều lần |
| **Downstream deliveries** | Mỗi observer nhận next riêng | Có thể lớn hơn upstream emissions |
| **Teardowns** | Khi upstream hoàn tất/lỗi/unsubscribe | Không đồng nghĩa “user cancel” |

Ví dụ: một HTTP Observable **tạo** một lần nhưng subscribe hai lần có thể gọi **hai GET**. Ngược lại, một nguồn phát năm giá trị trong một subscription chỉ có **một execution**.

### 2.1. Cold và hot: câu hỏi phải hỏi trước khi đo

~~~typescript
import { defer, of, Subject } from 'rxjs';

let runs = 0;

const cold$ = defer(() => {
  runs++;
  return of('product');
});

cold$.subscribe();
cold$.subscribe();

// runs === 2, dù chỉ tạo biến cold$ một lần.
~~~

Cold Observable như **of, defer, timer, HttpClient GET** thường thực thi theo từng subscription. **Subject** thì là nguồn đẩy giá trị cho nhiều observer; subscribe vào Subject hai lần không tự làm hai HTTP GET, vì bản thân Subject không gọi HTTP.

~~~typescript
const events$ = new Subject<number>();

events$.subscribe((x) => console.log('A', x));
events$.subscribe((x) => console.log('B', x));

events$.next(7);

// A và B nhận 7; Subject không có "cold factory" để chạy đôi.
~~~

Nếu một SDK/WebSocket **tự chạy từ trước** bất chấp subscriber, thêm share() không tự làm nó ngừng chạy lúc không còn observer. Muốn test resource ownership, cần kiểm tra **teardown của wrapper hoặc SDK**, không chỉ số observer Subject.

## 3. Tư duy: subscription window thay vì “cùng lúc”

Sự chia sẻ chỉ có ý nghĩa khi các subscription còn **chồng lấn về thời gian**, trừ trường hợp một lớp cache/replay giữ lại giá trị sau complete.

~~~text
Time        0----1----2----3----4----5----6----7

A           [subscribe================unsubscribe]
B                 [subscribe=========unsubscribe]
Source      [========== một upstream subscription =]

C                                                   [subscribe...]
Source (share mặc định)                             [upstream mới...]
~~~

Với **share()** trong RxJS 7, khi cả A và B đã unsubscribe (trong lúc nguồn chưa complete), refCount về 0 và share mặc định dừng upstream, reset connector. C đến sau có thể tạo một upstream subscription mới. Với **shareReplay({ bufferSize:1, refCount:false })**, shared chain có thể vẫn subscribe upstream dù không còn A/B; C có thể nhận giá trị được buffer và không tạo upstream subscription mới.

### 3.1. Một yêu cầu business phải biến thành nhiều assertions

“Chỉ gọi API một lần khi hai panel cùng hiển thị” chưa đủ. Bài test nên hỏi:

- Lúc A và B cùng subscribe, **upstream subscriptions = 1**?
- Nếu source phát 10 rồi 20, **A/B** cùng nhận những giá trị nào?
- Nếu B subscribe sau 10, **share()** có replay 10 không? **shareReplay(1)** có replay không?
- Khi A unsubscribe nhưng B còn, **teardown count vẫn 0**?
- Khi B cũng unsubscribe, có teardown không **theo refCount policy**?
- Nếu C subscribe lại, có **upstream execution mới** hay cache cũ?
- Source complete/error lúc nào, có thay policy cho subscription tiếp theo không?

## 4. Dụng cụ đo: tracked cold wrapper

Một test đáng tin nên biết chính xác điểm tăng counter. Ví dụ helper bọc một Observable khác để đếm **số subscription vào nguồn được bọc** và **số lần teardown**.

~~~typescript
// track-source.spec-helper.ts
import { Observable, Subscription } from 'rxjs';

export interface SourceStats {
  subscriptions: number;
  teardowns: number;
}

export function trackSource<T>(
  inner$: Observable<T>,
  stats: SourceStats,
): Observable<T> {
  return new Observable<T>((subscriber) => {
    stats.subscriptions++;

    const innerSubscription: Subscription =
      inner$.subscribe(subscriber);

    return () => {
      stats.teardowns++;
      innerSubscription.unsubscribe();
    };
  });
}
~~~

Sử dụng:

~~~typescript
import { Subject, share } from 'rxjs';
import { trackSource } from './track-source.spec-helper';

const feed$ = new Subject<number>();
const stats = {
  subscriptions: 0,
  teardowns: 0,
};

const source$ = trackSource(feed$, stats);
const shared$ = source$.pipe(share());
~~~

**Tại sao gọi là cold wrapper?** Mỗi subscriber trực tiếp vào **source$** sẽ chạy callback Observable và tạo một subscription vào **feed$**. Feed là Subject hot để test chủ động phát giá trị; wrapper cho phép đếm chính xác số lần upstream bị subscribe. Nó không có nghĩa dữ liệu của Subject là cold.

**Tại sao teardown tăng khi complete?** RxJS gọi teardown khi một subscription kết thúc theo bất kỳ nguyên nhân nào: complete, error hay unsubscribe. Counter này không thể tự phân loại nguyên nhân. Để đo **user canceled**, test cần quan sát action/command hoặc trạng thái terminal riêng.

## 5. Test share(): hai observers nhưng một upstream subscription

### 5.1. Cùng theo dõi một Subject nguồn

~~~typescript
import {
  Subject,
  share,
} from 'rxjs';

it('share dùng một upstream cho A và B chồng lấn', () => {
  const feed$ = new Subject<number>();
  const stats = { subscriptions: 0, teardowns: 0 };

  const source$ = trackSource(feed$, stats);
  const shared$ = source$.pipe(share());

  const valuesA: number[] = [];
  const valuesB: number[] = [];

  const subA = shared$.subscribe((x) => valuesA.push(x));
  const subB = shared$.subscribe((x) => valuesB.push(x));

  // Đây là assertion của bài, không chỉ dựa vào log.
  expect(stats.subscriptions).toBe(1);

  feed$.next(10);
  feed$.next(20);

  expect(valuesA).toEqual([10, 20]);
  expect(valuesB).toEqual([10, 20]);

  // Hai người nghe cùng upstream không có nghĩa một delivery.
  expect(valuesA.length + valuesB.length).toBe(4);

  subA.unsubscribe();
  expect(stats.teardowns).toBe(0); // B vẫn cần source.

  subB.unsubscribe();
  expect(stats.teardowns).toBe(1); // RefCount về zero.

  // Sau khi không còn subscriber, share mặc định reset.
  const subC = shared$.subscribe();
  expect(stats.subscriptions).toBe(2);

  subC.unsubscribe();
  expect(stats.teardowns).toBe(2);
});
~~~

**Hợp đồng được chứng minh:** A và B có hai downstream subscriptions, nhưng chỉ có **một** subscription vào source$; chỉ sau khi người cuối cùng unsubscribe, share mặc định mới làm teardown upstream.

### 5.2. Người đến muộn với share() không có replay

~~~typescript
it('share không phát lại giá trị trước lúc B subscribe', () => {
  const feed$ = new Subject<number>();
  const stats = { subscriptions: 0, teardowns: 0 };

  const shared$ = trackSource(feed$, stats).pipe(share());

  const a: number[] = [];
  const b: number[] = [];

  const subA = shared$.subscribe((x) => a.push(x));

  feed$.next(1);

  const subB = shared$.subscribe((x) => b.push(x));

  // Không có replay của 1.
  expect(b).toEqual([]);
  expect(stats.subscriptions).toBe(1);

  feed$.next(2);

  expect(a).toEqual([1, 2]);
  expect(b).toEqual([2]);

  subA.unsubscribe();
  subB.unsubscribe();
});
~~~

**Lưu ý:** share có thể “chia sẻ” phần *đang chạy* nhưng không phải cache dữ liệu. Nếu trang cần render kết quả cuối cùng cho widget đến muộn, **share()** một mình không đủ.

### 5.3. “Cùng tick” chưa chắc chồng lấn

~~~typescript
import { defer, of, share } from 'rxjs';

it('share không cache kết quả source sync đã complete', () => {
  let executions = 0;

  const cold$ = defer(() => {
    executions++;
    return of('ready'); // Emit và complete đồng bộ.
  });

  const shared$ = cold$.pipe(share());

  shared$.subscribe();
  shared$.subscribe();

  expect(executions).toBe(2);
});
~~~

Mặc dù hai lệnh subscribe được viết kế nhau, subscription thứ nhất **đã complete trước** khi thứ hai bắt đầu. share mặc định reset khi complete; lần thứ hai khởi tạo upstream mới. **Đừng kết luận share hỏng vì kết quả là 2** nếu yêu cầu thực tế cần cache sau hoàn tất; đó là việc của shareReplay hoặc một cache rõ lifecycle.

## 6. Test shareReplay(1): cùng upstream, có replay cho người đến muộn

~~~typescript
import {
  Subject,
  shareReplay,
} from 'rxjs';

it('shareReplay(1) phát lại giá trị gần nhất mà không subscribe nguồn thêm', () => {
  const feed$ = new Subject<number>();
  const stats = { subscriptions: 0, teardowns: 0 };

  const replayed$ = trackSource(feed$, stats).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a: number[] = [];
  const b: number[] = [];

  const subA = replayed$.subscribe((x) => a.push(x));

  feed$.next(10);
  feed$.next(20);

  const subB = replayed$.subscribe((x) => b.push(x));

  // B được replay 20 đồng bộ khi subscribe.
  expect(b).toEqual([20]);
  expect(stats.subscriptions).toBe(1);

  feed$.next(30);

  expect(a).toEqual([10, 20, 30]);
  expect(b).toEqual([20, 30]);
  expect(stats.subscriptions).toBe(1);

  subA.unsubscribe();
  expect(stats.teardowns).toBe(0);

  subB.unsubscribe();
  expect(stats.teardowns).toBe(1);
});
~~~

Giá trị 20 là **replay**, không phải một lần thực thi cold source mới. Nếu đo số lượng bằng **tap sau shareReplay** thì tap có thể tăng khi B nhận giá trị replay, dù upstream vẫn chỉ được subscribe **một lần**.

### 6.1. bufferSize không phải “số người được chia sẻ”

~~~typescript
const replayed$ = source$.pipe(
  shareReplay({ bufferSize: 2, refCount: true }),
);
~~~

bufferSize=2 nghĩa là tối đa **hai giá trị gần nhất** có thể được replay cho subscriber đến muộn, không phải chỉ hai người cùng subscribe. Số người nghe có thể lớn hơn nhiều.

### 6.2. Khi muốn kiểm tra replay, đo riêng số emission của từng observer

Hãy giữ **a[]** và **b[]** trong test thay vì chỉ assert stats.subscriptions. Một test chỉ kiểm tra upstream=1 có thể bỏ sót bug B nhận thiếu replay hoặc nhận cả dữ liệu vượt quá bufferSize.

## 7. refCount: true/false và trường hợp không còn observer

Đây là khác biệt có ảnh hưởng lớn nhất tới **request cancellation** và **long-lived source**.

| Chính sách | Khi subscriber cuối unsubscribe trước complete | Khi subscriber mới đến sau đó |
| --- | --- | --- |
| **share() mặc định** | Upstream unsubscribe, connector reset | Mở upstream subscription mới |
| **shareReplay({bufferSize:1, refCount:true})** | Upstream unsubscribe, replay buffer reset | Mở upstream mới; không giữ replay trước zero |
| **shareReplay({bufferSize:1, refCount:false})** | Upstream thường **vẫn được subscribe** | Dùng nguồn/cache hiện có, không cần execution mới |
| **shareReplay(1)** | Mặc định giống refCount:false trong RxJS 7 | Cần đặc biệt cẩn thận với nguồn vô hạn |

**Điều kiện quan trọng:** bảng trên giả định source **chưa complete** (hoặc chưa error). Sau khi source complete thành công, **shareReplay** giữ được kết quả hoàn tất; phần này sẽ được kiểm tra riêng.

### 7.1. refCount:true dọn nguồn khi zero observer

~~~typescript
it('shareReplay refCount true reset khi mọi người rời trước complete', () => {
  const feed$ = new Subject<number>();
  const stats = { subscriptions: 0, teardowns: 0 };

  const shared$ = trackSource(feed$, stats).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const first: number[] = [];
  const subA = shared$.subscribe((x) => first.push(x));

  feed$.next(7);
  expect(first).toEqual([7]);

  subA.unsubscribe();

  expect(stats.subscriptions).toBe(1);
  expect(stats.teardowns).toBe(1);

  const later: number[] = [];
  const subB = shared$.subscribe((x) => later.push(x));

  // Buffer cũ bị reset khi subscriber cuối rời đi.
  expect(later).toEqual([]);
  expect(stats.subscriptions).toBe(2);

  feed$.next(8);
  expect(later).toEqual([8]);

  subB.unsubscribe();
  expect(stats.teardowns).toBe(2);
});
~~~

**Điều cần hiểu:** refCount=true không có nghĩa “mỗi subscribe chạy lại”. Chỉ khi shared source **không còn subscriber trước complete** và bị reset, lượt subscribe sau mới tạo upstream execution khác.

### 7.2. refCount:false giữ subscription nguồn dù không còn downstream

~~~typescript
it('shareReplay refCount false giữ nguồn đang sống', () => {
  const feed$ = new Subject<number>();
  const stats = { subscriptions: 0, teardowns: 0 };

  const shared$ = trackSource(feed$, stats).pipe(
    shareReplay({ bufferSize: 1, refCount: false }),
  );

  const subA = shared$.subscribe();
  feed$.next(1);

  subA.unsubscribe();

  // Không có observer nhưng upstream vẫn đang nối vào feed$.
  expect(stats.teardowns).toBe(0);
  expect(stats.subscriptions).toBe(1);

  feed$.next(2);

  const later: number[] = [];
  const subB = shared$.subscribe((x) => later.push(x));

  // Nhận 2, dù không ai nghe vào thời điểm 2 được emit.
  expect(later).toEqual([2]);
  expect(stats.subscriptions).toBe(1);

  subB.unsubscribe();

  // Vẫn giữ upstream, nên test phải chủ động complete nguồn.
  expect(stats.teardowns).toBe(0);
  feed$.complete();
  expect(stats.teardowns).toBe(1);
});
~~~

**Tại sao phải complete feed trong test?** Nếu refCount=false dùng với interval/WebSocket không tự complete, upstream có thể tiếp tục sống sau khi mọi widget đã rời. Điều này không phải “shareReplay luôn leak”, mà là một **lựa chọn ownership** cần có cách kết thúc rõ ràng.


## 8. Source đã complete: share và shareReplay khác nhau rõ nhất

HTTP GET thường phát một response rồi **complete**. Đó là tình huống khác với stream sống lâu như WebSocket, interval hoặc event listener.

### 8.1. share() sau complete: subscription mới có thể thực thi lại

~~~typescript
import { defer, of, share } from 'rxjs';

it('share mặc định reset sau source complete', () => {
  let sourceRuns = 0;

  const source$ = defer(() => {
    sourceRuns++;
    return of({ id: 'P-1' });
  });

  const shared$ = source$.pipe(share());

  const a: string[] = [];
  const b: string[] = [];

  shared$.subscribe((p) => a.push(p.id));
  shared$.subscribe((p) => b.push(p.id));

  expect(a).toEqual(['P-1']);
  expect(b).toEqual(['P-1']);
  expect(sourceRuns).toBe(2);
});
~~~

**Lý do không phải “share không hoạt động”:** nguồn **of(...)** đã emit và complete đồng bộ trước khi B subscribe. Khi resetOnComplete mặc định là true, B khởi tạo một vòng nguồn mới. Nếu A và B subscribe khi nguồn vẫn đang pending, cả hai sẽ chia sẻ cùng upstream.

### 8.2. shareReplay: cache thành công sau complete

~~~typescript
import { defer, of, shareReplay } from 'rxjs';

it('shareReplay giữ success đã complete cho subscriber tới sau', () => {
  let sourceRuns = 0;

  const source$ = defer(() => {
    sourceRuns++;
    return of({ id: 'P-1' });
  });

  const cached$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const first: string[] = [];
  const late: string[] = [];

  cached$.subscribe((p) => first.push(p.id));
  cached$.subscribe((p) => late.push(p.id));

  expect(first).toEqual(['P-1']);
  expect(late).toEqual(['P-1']);

  // Mặc dù không còn active subscriber sau lần đầu,
  // successful completion đã được cache.
  expect(sourceRuns).toBe(1);
});
~~~

**Điểm quan trọng:** Trong RxJS 7, **refCount:true không có nghĩa success cache bị xóa khi nguồn đã complete**. Nó điều khiển việc unsubscribe/reset khi không còn subscriber **trước khi** nguồn hoàn tất. Với dữ liệu người dùng/tenant, phải có **invalidation/owner policy** riêng: đổi user không tự xóa giá trị từ một Observable đã complete.

### 8.3. Complete mà không emit giá trị

~~~typescript
import { defer, EMPTY, shareReplay } from 'rxjs';

it('shareReplay cache cả việc hoàn tất rỗng', () => {
  let executions = 0;

  const cached$ = defer(() => {
    executions++;
    return EMPTY;
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a: string[] = [];
  const b: string[] = [];

  cached$.subscribe((x) => a.push(String(x)));
  cached$.subscribe((x) => b.push(String(x)));

  expect(a).toEqual([]);
  expect(b).toEqual([]);
  expect(executions).toBe(1);
});
~~~

Không có replay value, nhưng completion vẫn được ghi nhớ. Một late subscriber nhận **complete**, không nhận một source execution mới. Đừng kết luận không có nguồn chạy chỉ vì không thấy next.

## 9. Source lỗi: shareReplay không phải bộ nhớ lỗi vĩnh viễn

Trong **RxJS 7**, **shareReplay** dùng semantics **reset khi lỗi**. Sau khi một cold source error, một subscriber mới có thể kích hoạt lại source; đây là một chính sách khác với cache success.

~~~typescript
import {
  defer,
  shareReplay,
  throwError,
} from 'rxjs';

it('shareReplay thử lại source ở subscription sau error', () => {
  let subscriptions = 0;
  const seenErrors: string[] = [];

  const source$ = defer(() => {
    subscriptions++;

    return throwError(() => new Error('temporary'));
  });

  const cached$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  cached$.subscribe({
    error: (err: Error) => seenErrors.push(err.message),
  });

  cached$.subscribe({
    error: (err: Error) => seenErrors.push(err.message),
  });

  expect(seenErrors).toEqual(['temporary', 'temporary']);
  expect(subscriptions).toBe(2);
});
~~~

Hai subscription ở đây **không overlap** vì mỗi source error đồng bộ. Khi source error, shared connector được reset; lần sau có upstream execution mới.

### 9.1. Catch error trước shareReplay có thể cache fallback

~~~typescript
import {
  catchError,
  defer,
  of,
  shareReplay,
  throwError,
} from 'rxjs';

it('catchError trước shareReplay khiến fallback thành success cache', () => {
  let requests = 0;

  const result$ = defer(() => {
    requests++;
    return throwError(() => new Error('offline'));
  }).pipe(
    catchError(() => of([] as readonly string[])),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a: (readonly string[])[] = [];
  const b: (readonly string[])[] = [];

  result$.subscribe((items) => a.push(items));
  result$.subscribe((items) => b.push(items));

  expect(a).toEqual([[]]);
  expect(b).toEqual([[]]);

  // Error đã bị chuyển thành một next + complete thành công.
  expect(requests).toBe(1);
});
~~~

Nếu fallback [] thật sự có nghĩa “không có dữ liệu nhưng tải thành công”, chính sách này có thể hợp lệ. Nhưng nếu [] chỉ là cách che **network error**, cache sẽ giữ danh sách rỗng lâu và subscriber mới **không thử GET lại**. Tách các state **loading/success/empty/error** và quyết định error caching rõ ràng.

### 9.2. Error khác cancel

**Source error** gọi error handler và teardown. **refCount về zero trước complete** làm unsubscribe (không nhất thiết có error). Trong test, nếu chỉ thấy **teardowns tăng**, không thể khẳng định nguyên nhân là lỗi hay user hủy. Với HTTP, kiểm tra **status/error** và **TestRequest.cancelled** theo tình huống cụ thể.

## 10. share cấu hình nâng cao: reset theo nhu cầu

Trong RxJS 7, **share()** có các tùy chọn ảnh hưởng trực tiếp đến số upstream subscriptions:

~~~typescript
import { of, ReplaySubject, share } from 'rxjs';

const source$ = of('product');

const sharedWithReplay$ = source$.pipe(
  share({
    connector: () => new ReplaySubject<string>(1),
    resetOnError: true,
    resetOnComplete: false,
    resetOnRefCountZero: true,
  }),
);
~~~

Đây là **đoạn cấu hình minh họa** với nguồn chuỗi đơn giản. Nó mô phỏng nhiều ý nghĩa của **shareReplay({bufferSize:1,refCount:true})**: replay một giá trị, reset sau lỗi, giữ success completion, dừng khi zero subscriber trước completion.

| Tùy chọn | Mặc định của share() | Tác động chính |
| --- | --- | --- |
| **connector** | Subject mới | Không replay |
| **resetOnError** | true | Reset sau error |
| **resetOnComplete** | true | Reset sau complete |
| **resetOnRefCountZero** | true | Dừng/reset khi zero subscriber trong lúc còn hoạt động |

### 10.1. Cho phép replay nhưng reset sau successful complete

~~~typescript
import {
  ReplaySubject,
  defer,
  of,
  share,
} from 'rxjs';

it('share + ReplaySubject vẫn có thể chạy lại sau complete', () => {
  let runs = 0;

  const result$ = defer(() => {
    runs++;
    return of('ok');
  }).pipe(
    share({
      connector: () => new ReplaySubject<string>(1),
      resetOnComplete: true,
      resetOnError: true,
      resetOnRefCountZero: true,
    }),
  );

  result$.subscribe();
  result$.subscribe();

  expect(runs).toBe(2);
});
~~~

**Không đồng nhất ReplaySubject với “cache mãi mãi”.** Chính sách reset quyết định kết quả đã complete có còn được chia sẻ với subscriber tương lai hay không.

### 10.2. Reset trễ để tránh churn khi component tạm thời rời/đến

~~~typescript
import { share, timer } from 'rxjs';

const sharedForBriefGaps$ = source$.pipe(
  share({
    resetOnRefCountZero: () => timer(1000),
  }),
);
~~~

Khi refCount về zero, một khoảng delay có thể được dùng để **chưa dừng ngay nguồn**; nếu subscriber mới đến trong khoảng này, việc reset chờ có thể được hủy. Chính sách này có thể giảm số kết nối lại của WebSocket hoặc polling nhưng cũng giữ tài nguyên thêm một thời gian. Cần **TestScheduler/fakeAsync** để kiểm tra boundary trước và sau 1.000 ms; không dùng sleep thực.

**Chú ý:** shareReplay không cung cấp toàn bộ các cấu hình reset linh hoạt như share. Khi cần reset theo timer/sự kiện, dùng share với connector phù hợp hoặc quản một cache theo key có invalidate rõ.

## 11. Đặt tap ở đâu để đo đúng execution count?

Đặt **tap** ở phía trước hay sau share làm thay đổi ý nghĩa số đếm.

~~~typescript
import {
  Subject,
  shareReplay,
  tap,
} from 'rxjs';

it('tap trước share đo upstream, tap sau share đo downstream', () => {
  const feed$ = new Subject<number>();
  let upstreamEmissions = 0;
  let deliveries = 0;

  const shared$ = feed$.pipe(
    tap(() => upstreamEmissions++),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a = shared$.pipe(
    tap(() => deliveries++),
  ).subscribe();

  feed$.next(10);
  feed$.next(20);

  const b = shared$.pipe(
    tap(() => deliveries++),
  ).subscribe(); // B được replay 20.

  feed$.next(30);

  expect(upstreamEmissions).toBe(3);
  expect(deliveries).toBe(5);
  // A: 10,20,30 = 3; B: 20 (replay),30 = 2.
  // Tổng đúng là 5 deliveries, không phải 3.

  a.unsubscribe();
  b.unsubscribe();
});
~~~

**Hai loại metric khác nhau:** A nhận 10,20,30 (3 lần); B nhận 20 replay và 30 mới (2 lần); vì vậy **deliveries = 5**, còn **upstreamEmissions = 3**. Phần quan trọng là **tap trước share không bị gọi lại chỉ vì replay**, còn tap sau share có thể bị gọi lại ở mỗi subscriber.

### 11.1. Đếm số upstream subscription đúng hơn bằng defer

~~~typescript
import { defer, shareReplay } from 'rxjs';

let upstreamSubscriptions = 0;

const source$ = defer(() => {
  upstreamSubscriptions++;
  return api.getProducts();
});

const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
~~~

Trong test, assert upstreamSubscriptions **khi subscribe**, không assert khi biến **shared$** được tạo. Không để phép đo trong callback **map/tap** của downstream rồi gọi nó là “số HTTP”. Mỗi request HTTP có thể emit một hoặc nhiều event nếu dùng HttpClient observe:events.

### 11.2. finalize cũng phải đặt đúng chỗ

~~~typescript
const sourceWithTeardown$ = source$.pipe(
  finalize(() => upstreamTeardowns++),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const consumerA$ = sourceWithTeardown$.pipe(
  finalize(() => downstreamTeardowns++),
);
~~~

Với hai subscriber đang chồng lấn, hủy A có thể làm **downstreamTeardowns++** trong khi **upstreamTeardowns vẫn 0** vì B còn. Một upstream teardown cũng diễn ra khi source complete/error, nên không tự dùng metric này để báo “request bị hủy do người dùng”.

## 12. TestScheduler: chứng minh subscription vào cold source

**TestScheduler** giúp quan sát **thời gian ảo** của một cold source, không phải chờ theo wall-clock. Hai API quan trọng:

- **expectObservable**: subscriber nhìn thấy những value/complete/error nào và khi nào.
- **expectSubscriptions**: cold source được subscribe/unsubscribe vào frame nào. Đây mới là bằng chứng trực tiếp cho **số lần subscription vào upstream**.

### 12.1. share: hai subscriber chồng lấn, chỉ một upstream

~~~typescript
// share.marble.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { share } from 'rxjs';

describe('source sharing marbles', () => {
  let scheduler: TestScheduler;

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
  });

  it('share cho hai observers dùng đúng một source subscription', () => {
    scheduler.run(({
      cold,
      expectObservable,
      expectSubscriptions,
    }) => {
      const source = cold('---a---b---|');
      const shared = source.pipe(share());

      // A subscribe ở frame 0.
      expectObservable(shared, '^').toBe('---a---b---|');

      // B subscribe frame 2, trước value a ở frame 3.
      expectObservable(shared, '--^').toBe('---a---b---|');

      // Chỉ một upstream từ frame 0 đến complete frame 11.
      expectSubscriptions(source.subscriptions)
        .toBe('^----------!');
    });
  });
});
~~~

**Tại sao có hai expectObservable mà chỉ một expectSubscriptions?** Vì shared chain có hai **downstream observers** nhưng chung một subscription vào source. B subscribe đủ sớm nên vẫn nhận cả a và b, không cần replay.

### 12.2. shareReplay: late subscriber nhận một giá trị đệm

~~~typescript
import { shareReplay } from 'rxjs';

it('shareReplay cho late B replay b mà không chạy source lần hai', () => {
  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source = cold('--a--b--c|');
    const replayed = source.pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    // A: a frame 2, b frame 5, c frame 8, complete 9.
    expectObservable(replayed, '^').toBe('--a--b--c|');

    // B tới frame 6, nhận replay b ngay frame 6,
    // c mới tới frame 8, complete frame 9.
    expectObservable(replayed, '------^')
      .toBe('------b-c|');

    expectSubscriptions(source.subscriptions)
      .toBe('^--------!');
  });
});
~~~

**Đếm giá trị và subscribe riêng:** B có hai deliveries nhưng không tạo upstream mới. **Replay xảy ra tại lúc B subscribe**.

### 12.3. share tạo hai upstream sau hai chu kỳ complete

~~~typescript
it('share resetOnComplete tạo cold execution mới', () => {
  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source = cold('--x|');
    const shared = source.pipe(share());

    // Subscription thứ nhất hoàn tất ở frame 3.
    expectObservable(shared, '^').toBe('--x|');

    // Sau khi hoàn tất, subscriber thứ hai ở frame 5.
    expectObservable(shared, '-----^').toBe('-------x|');

    expectSubscriptions(source.subscriptions).toBe([
      '^--!',
      '-----^--!',
    ]);
  });
});
~~~

Hai upstream subscriptions ở hai **cửa sổ không chồng lấn** là hành vi đúng với share mặc định. Nếu business muốn giữ kết quả đã hoàn tất, test này cho thấy phải dùng cache/replay thích hợp.

### 12.4. shareReplay vẫn cache sau complete

~~~typescript
it('late subscriber sau complete dùng replay cache', () => {
  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source = cold('--x|');
    const cached = source.pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    expectObservable(cached, '^').toBe('--x|');

    // Source complete frame 3; B tới frame 5.
    // (x|) cùng frame: replay x rồi complete ngay.
    expectObservable(cached, '-----^').toBe('-----(x|)');

    expectSubscriptions(source.subscriptions)
      .toBe('^--!');
  });
});
~~~

**Điểm dễ sai:** Dù **refCount:true**, khi nguồn đã complete thành công, RxJS 7 shareReplay giữ completion cache. Tới frame 5, source không được subscribe lần hai.

### 12.5. refCount:true có hai upstream khi tách biệt bằng zero subscribers

~~~typescript
it('shareReplay refCount true reset trước completion khi không ai nghe', () => {
  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    // Nguồn không complete trong cửa sổ test.
    const source = cold('a-b-c-d-e-f-g-h-i-j-');
    const shared = source.pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    // A rời ở frame 3, sau a(0), b(2).
    expectObservable(shared, '^--!').toBe('a-b');

    // B tới frame 6, source mới bắt đầu lại từ a(6), b(8).
    expectObservable(shared, '------^--!').toBe('------a-b');

    expectSubscriptions(source.subscriptions).toBe([
      '^--!',
      '------^--!',
    ]);
  });
});
~~~

**Đừng bỏ expectSubscriptions:** chỉ so values a,b của A và B không chứng minh hai upstream executions. Trong trường hợp này, chính **hai đoạn subscription marbles** xác nhận upstream đã reset và chạy lại.


## 13. Angular HttpClient: chứng minh thật sự chỉ có một GET

Đếm một biến **runs** trong test RxJS chỉ chứng minh callback trong Observable được gọi bao nhiêu lần. Với ứng dụng Angular, còn cần đo **HTTP request** bằng **HttpTestingController**.

### 13.1. Service giữ một Observable identity ổn định

~~~typescript
// product-catalog.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

export interface Product {
  id: string;
  name: string;
}

@Injectable()
export class ProductCatalog {
  private readonly http = inject(HttpClient);

  // Chỉ khởi tạo shared Observable MỘT LẦN cho service instance.
  readonly products$ = this.http.get<readonly Product[]>(
    '/api/products',
  ).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
~~~

**Không nhầm “Service singleton” với “request shared”.** Mỗi lần gọi **http.get(...)** đều tạo một cold Observable mới; việc giữ **cùng products$ object** mới giúp nhiều consumer subscribe vào **cùng multicast chain**. Service trên dùng một field stable theo instance.

### 13.2. TestBed setup

~~~typescript
// product-catalog.service.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  HttpClient,
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import {
  Product,
  ProductCatalog,
} from './product-catalog.service';
import { BadCatalog } from './bad-catalog.service';
import { ProductSearchCache } from './product-search-cache';

describe('ProductCatalog shared HTTP', () => {
  let catalog: ProductCatalog;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        ProductCatalog,
        BadCatalog,
        ProductSearchCache,
      ],
    });

    catalog = TestBed.inject(ProductCatalog);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các it() tiếp theo là ca độc lập của suite.
});
~~~

**Thứ tự provider quan trọng:** **provideHttpClient()** trước **provideHttpClientTesting()** để testing backend thay HTTP thật. Các test cần assert **TestRequest.cancelled=true** khi có cancellation, thay vì chỉ dựa vào ignoreCancelled trong verify.

### 13.3. Hai consumer đồng thời tạo đúng một request

~~~typescript
it('hai subscribers của một products$ tạo một GET', () => {
  const receivedA: (readonly Product[])[] = [];
  const receivedB: (readonly Product[])[] = [];

  const subA = catalog.products$.subscribe((items) => {
    receivedA.push(items);
  });

  const subB = catalog.products$.subscribe((items) => {
    receivedB.push(items);
  });

  // Nếu có hai request trùng URL, expectOne sẽ fail.
  const req = http.expectOne('/api/products');
  expect(req.request.method).toBe('GET');

  const response: Product[] = [
    { id: 'P-1', name: 'Signals' },
  ];

  req.flush(response);

  expect(receivedA).toEqual([response]);
  expect(receivedB).toEqual([response]);

  subA.unsubscribe();
  subB.unsubscribe();
});
~~~

**expectOne** xác nhận đúng một pending request khớp URL. Nó không chỉ kiểm tra có GET mà còn **phát hiện nhiều GET trùng**. Với query params, dùng predicate hoặc **HttpRequest.urlWithParams** nếu cần khớp toàn bộ.

### 13.4. Subscriber đến sau completion vẫn nhận cache, không mở GET

~~~typescript
it('GET đã hoàn tất thì late subscriber dùng replay', () => {
  const a: (readonly Product[])[] = [];
  const b: (readonly Product[])[] = [];

  catalog.products$.subscribe((items) => a.push(items));

  http.expectOne('/api/products').flush([
    { id: 'P-1', name: 'Signals' },
  ]);

  // Source đã complete. Lúc này không còn subscriber active.
  catalog.products$.subscribe((items) => b.push(items));

  http.expectNone('/api/products');

  expect(a.length).toBe(1);
  expect(b.length).toBe(1);
  expect(b[0][0].id).toBe('P-1');
});
~~~

**Điểm thường gây bất ngờ:** **refCount:true** vẫn giữ success result khi HttpClient GET đã complete. Nó không phải TTL, không tự check **Last-Modified/ETag**, cũng không tự xóa cache khi người dùng logout.

## 14. HTTP đang pending: refCount và cancellation phải được test riêng

Một GET chưa có response, A và B cùng subscribe. Nếu A rời, B vẫn cần request. Nếu B cũng rời, chính sách **refCount:true** thường khiến HTTP testing backend ghi nhận request đã bị hủy.

~~~typescript
it('GET pending chỉ cancel khi subscriber cuối rời', () => {
  const subA = catalog.products$.subscribe();
  const subB = catalog.products$.subscribe();

  const pending = http.expectOne('/api/products');

  subA.unsubscribe();

  expect(pending.cancelled).toBeFalse();

  subB.unsubscribe();

  expect(pending.cancelled).toBeTrue();

  // Vì request chưa complete và refCount đã về zero,
  // lần subscribe mới cần GET mới.
  const subC = catalog.products$.subscribe();

  const again = http.expectOne('/api/products');
  expect(again).not.toBe(pending);

  again.flush([
    { id: 'P-2', name: 'Request mới' },
  ]);

  subC.unsubscribe();
});
~~~

Bài test xác nhận hai chuyện độc lập: **không hủy sớm khi vẫn còn consumer** và **không giữ HTTP mồ côi khi tất cả consumer đã rời**.

### 14.1. refCount:false giữ HTTP pending dù widget đã rời

~~~typescript
it('refCount false không cancel GET chỉ vì A unsubscribe', () => {
  const httpClient = TestBed.inject(HttpClient);

  const sticky$ = httpClient.get<readonly Product[]>(
    '/api/sticky-products',
  ).pipe(
    shareReplay({ bufferSize: 1, refCount: false }),
  );

  const a = sticky$.subscribe();
  const pending = http.expectOne('/api/sticky-products');

  a.unsubscribe();

  // Upstream vẫn tiếp tục dù không có downstream.
  expect(pending.cancelled).toBeFalse();

  pending.flush([
    { id: 'P-1', name: 'Đã cache' },
  ]);

  const late: (readonly Product[])[] = [];
  sticky$.subscribe((items) => late.push(items));

  expect(late[0][0].id).toBe('P-1');
  http.expectNone('/api/sticky-products');
});
~~~

Ở snippet này cần import **HttpClient** từ **@angular/common/http** và **shareReplay** từ **rxjs** trong file spec. Nó minh họa lựa chọn refCount:false; trong code sản phẩm, phải quyết định việc cho phép một GET tiếp tục dù trang đã rời có thật sự cần hay không.

### 14.2. share() với HTTP: chỉ dedup khi chồng lấn, không cache sau complete

~~~typescript
import { share } from 'rxjs';

it('share dùng một GET lúc overlap nhưng GET mới sau complete', () => {
  const httpClient = TestBed.inject(HttpClient);

  const shared$ = httpClient.get<readonly Product[]>(
    '/api/uncached-products',
  ).pipe(share());

  const subA = shared$.subscribe();
  const subB = shared$.subscribe();

  const first = http.expectOne('/api/uncached-products');

  first.flush([{ id: 'P-1', name: 'Một lượt' }]);

  subA.unsubscribe();
  subB.unsubscribe();

  // Source complete -> share mặc định reset.
  const subC = shared$.subscribe();
  const second = http.expectOne('/api/uncached-products');

  second.flush([{ id: 'P-2', name: 'Lượt khác' }]);

  subC.unsubscribe();
});
~~~

Đây là một cách test chọn đúng toán tử: nếu requirement là **mỗi lượt UI cần dữ liệu fresh**, share có thể phù hợp; nếu requirement là **cache successful GET cho late subscriber**, shareReplay phù hợp hơn nhưng phải có cache invalidation.

## 15. Bẫy phổ biến: shareReplay nằm trong một method luôn tạo Observable mới

Code sau trông đúng nhưng **không gộp hai lời gọi method**:

~~~typescript
// bad-catalog.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';
import type { Product } from './product-catalog.service';

@Injectable()
export class BadCatalog {
  private readonly http = inject(HttpClient);

  getProducts() {
    // Mỗi lời gọi tạo một pipeline shareReplay MỚI.
    return this.http.get<readonly Product[]>(
      '/api/products',
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}
~~~

~~~typescript
it('hai lời gọi getProducts tạo hai GET dù có shareReplay', () => {
  const bad = TestBed.inject(BadCatalog);

  const a = bad.getProducts().subscribe();
  const b = bad.getProducts().subscribe();

  const requests = http.match('/api/products');

  expect(requests.length).toBe(2);

  requests[0].flush([{ id: 'A', name: 'Source A' }]);
  requests[1].flush([{ id: 'B', name: 'Source B' }]);

  a.unsubscribe();
  b.unsubscribe();
});
~~~

Trong setup ở phần 13.2, **BadCatalog** đã được thêm vào providers. Hai Observable riêng biệt có hai shared connectors, nên mỗi chain có thể có một upstream riêng.

### 15.1. Sửa bằng field ổn định hoặc cache theo key

~~~typescript
@Injectable()
export class FixedCatalog {
  private readonly http = inject(HttpClient);

  readonly products$ = this.http.get<readonly Product[]>(
    '/api/products',
  ).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  getProducts() {
    return this.products$; // Trả CÙNG Observable instance.
  }
}
~~~

**Điểm cần test:** không chỉ assert method được gọi một lần, mà hai lời gọi **getProducts()** trả cùng Observable reference hoặc mở đúng một HTTP GET khi subscribe. Một service root singleton với method tạo observable mới mỗi lần vẫn có thể gửi nhiều GET.

### 15.2. share ở trong switchMap không tự cache giữa các trigger

~~~typescript
const searchResults$ = query$.pipe(
  switchMap((query) =>
    http.get('/api/search', {
      params: { q: query },
    }).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    ),
  ),
);
~~~

Mỗi khi **query$ phát lại**, callback switchMap tạo **một inner Observable mới**, và shareReplay chỉ chia sẻ những subscriber của inner đó. Hai trigger cùng query **không tự được dedup**. Muốn reuse giữa nhiều trigger/caller, phải quản **Map<queryKey, Observable>**, cache query hoặc coalesce command ở cấp thích hợp.

## 16. Hai AsyncPipe không nhất thiết cần hai GET

Angular **AsyncPipe** có thể tạo subscription riêng cho mỗi chỗ dùng. Nếu cả hai cùng đọc **cùng một shared Observable instance**, phần HTTP có thể được gộp.

~~~typescript
import {
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';

@Component({
  standalone: true,
  selector: 'app-catalog-compare',
  imports: [AsyncPipe],
  providers: [ProductCatalog],
  template: '<p>Số sản phẩm: {{ (catalog.products$ | async)?.length }}</p><p>Widget B: {{ (catalog.products$ | async)?.length }}</p>',
})
export class CatalogCompareComponent {
  readonly catalog = inject(ProductCatalog);
}
~~~

Đây là một Angular inline template hợp lệ. Hai biểu thức **AsyncPipe** cùng đọc thuộc tính **catalog.products$**; đo bằng HttpTestingController thay vì suy luận rằng chỉ vì chúng nằm cùng component thì sẽ có đúng một GET.

### 16.1. Test số GET của hai AsyncPipe

Test này thuộc **spec riêng** của component, không đặt bên trong suite ProductCatalog đã inject TestBed ở beforeEach rồi lại cấu hình provider sau đó.

~~~typescript
it('hai AsyncPipe dùng cùng products$ chỉ mở một GET', () => {
  TestBed.configureTestingModule({
    imports: [CatalogCompareComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture =
    TestBed.createComponent(CatalogCompareComponent);

  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  const req = http.expectOne('/api/products');

  req.flush([{ id: 'P-1', name: 'Signals' }]);

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Số sản phẩm: 1');

  fixture.destroy();
  http.verify();
});
~~~

Nếu component gọi **getProducts()** trong cả hai AsyncPipe và method trả Observable mới, có thể sinh hai GET. Nếu widget có cùng view model, có thể dùng một **@let products = (catalog.products$ | async)** hoặc share tại service để giảm số subscriptions trong template.


## 17. Cache theo query key: cùng key một HTTP, key khác độc lập

Một service thực tế không chỉ có một endpoint cố định mà có các truy vấn **q=signal**, **q=rxjs** và các filter/page khác nhau. Nếu cache theo một biến **products$** duy nhất, câu hỏi “số lần thực thi nguồn” phải được trả lời **trên từng key**, chứ không phải tổng cả ứng dụng.

### 17.1. Service cache theo key đã chuẩn hóa

~~~typescript
// product-search-cache.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Observable,
  shareReplay,
} from 'rxjs';

import type { Product } from './product-catalog.service';

@Injectable()
export class ProductSearchCache {
  private readonly http = inject(HttpClient);

  private readonly entries = new Map<
    string,
    Observable<readonly Product[]>
  >();

  private key(raw: string): string {
    // Policy của ví dụ: case-insensitive và trim.
    return raw.trim().toLowerCase();
  }

  search(raw: string): Observable<readonly Product[]> {
    const key = this.key(raw);
    const existing = this.entries.get(key);

    if (existing) return existing;

    const shared$ = this.http.get<readonly Product[]>(
      '/api/products/search',
      { params: { q: key } },
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    this.entries.set(key, shared$);

    return shared$;
  }

  invalidate(raw: string): void {
    this.entries.delete(this.key(raw));
  }

  clear(): void {
    this.entries.clear();
  }
}
~~~

**Lưu ý trọng yếu:** Đây là cache **ví dụ về identity của Observable**, không phải một cache hoàn chỉnh cho production. Nó chưa có TTL/LRU, authentication scope, validation JSON, ETag, retry policy hay cách chủ động hủy request của những Observable cũ mà consumer vẫn giữ reference.

### 17.2. Test cùng key dùng một Observable và một GET

~~~typescript
it('hai cách viết cùng key chia sẻ cùng một HTTP', () => {
  const cache = TestBed.inject(ProductSearchCache);

  const a$ = cache.search('  RxJS  ');
  const b$ = cache.search('rxjs');

  expect(a$).toBe(b$);

  const valuesA: (readonly Product[])[] = [];
  const valuesB: (readonly Product[])[] = [];

  const a = a$.subscribe((items) => valuesA.push(items));
  const b = b$.subscribe((items) => valuesB.push(items));

  const req = http.expectOne((request) =>
    request.url === '/api/products/search' &&
    request.params.get('q') === 'rxjs',
  );

  req.flush([{ id: 'P-1', name: 'NgRx' }]);

  expect(valuesA.length).toBe(1);
  expect(valuesB.length).toBe(1);

  a.unsubscribe();
  b.unsubscribe();
});
~~~

Trong setup ở phần 13.2, **ProductSearchCache** đã được thêm vào providers. Cùng **queryKey** tạo **một shared Observable reference**; hai subscriptions chồng lấn tạo một HTTP. Nếu “RxJS” và “rxjs” có nghĩa khác nhau trong domain, **không** chuẩn hóa về cùng key; test identity phải theo hợp đồng backend.

### 17.3. Key khác thì hai HTTP là đúng

~~~typescript
it('query key khác không bị gộp nhầm', () => {
  const cache = TestBed.inject(ProductSearchCache);

  const a = cache.search('signals').subscribe();
  const b = cache.search('rxjs').subscribe();

  const requests = http.match((request) =>
    request.url === '/api/products/search',
  );

  expect(requests.length).toBe(2);

  const keys = requests
    .map((req) => req.request.params.get('q'))
    .sort();

  expect(keys).toEqual(['rxjs', 'signals']);

  for (const req of requests) {
    req.flush([]);
  }

  a.unsubscribe();
  b.unsubscribe();
});
~~~

**Expected executions = 2** không phải bug nếu hai request thực sự khác query identity. “Tối ưu mọi thứ về một HTTP” sẽ làm hiển thị sai dữ liệu.

### 17.4. Test invalidate sau success mở GET mới

~~~typescript
it('invalidate khiến lần request sau tạo Observable mới', () => {
  const cache = TestBed.inject(ProductSearchCache);

  const original$ = cache.search('rxjs');

  original$.subscribe();

  http.expectOne((r) =>
    r.params.get('q') === 'rxjs',
  ).flush([{ id: 'P-1', name: 'Bản cũ' }]);

  cache.invalidate('rxjs');

  const refreshed$ = cache.search('rxjs');

  expect(refreshed$).not.toBe(original$);

  refreshed$.subscribe();

  const second = http.expectOne((r) =>
    r.params.get('q') === 'rxjs',
  );

  second.flush([{ id: 'P-1', name: 'Bản mới' }]);
});
~~~

**Xóa Map entry không hủy những người vẫn giữ original$.** Nó chỉ quyết định **lời gọi search tương lai** dùng identity mới. Nếu yêu cầu nghiệp vụ là *mọi response cũ phải ngừng ảnh hưởng UI*, cần phối hợp action/context generation, takeUntil hoặc cancel handle tại owner, đồng thời guard state.

## 18. TTL, windowTime và cache freshness không đồng nghĩa

Một cấu hình có vẻ tạo TTL:

~~~typescript
const cached$ = source$.pipe(
  shareReplay({
    bufferSize: 1,
    windowTime: 1000,
    refCount: true,
  }),
);
~~~

**windowTime giới hạn tuổi của giá trị trong ReplaySubject buffer**, **không tự khởi tạo HTTP request mới** sau 1.000 ms. Nếu HTTP source đã complete, late subscriber sau khi replay value quá hạn có thể **không nhận next nào và chỉ nhận complete**. Vì vậy, windowTime **không đủ để mô tả cache TTL/refetch policy**.

### 18.1. TestScheduler chứng minh quá hạn replay không có refetch

~~~typescript
it('windowTime hết hạn replay nhưng không chạy lại completed source', () => {
  scheduler.run(({
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    const source = cold('--x|');

    const cached = source.pipe(
      shareReplay({
        bufferSize: 1,
        windowTime: 5,
        refCount: true,
        scheduler,
      }),
    );

    expectObservable(cached, '^').toBe('--x|');

    // x được emit frame 2, buffer hết hạn sau 5 frames.
    // Late subscriber frame 10: không replay x.
    expectObservable(cached, '----------^')
      .toBe('----------|');

    // Source chỉ được subscribe một lần.
    expectSubscriptions(source.subscriptions)
      .toBe('^--!');
  });
});
~~~

**Kết luận thực tế:** Nếu muốn GET mới sau 1.000 ms, phải có **cache entry expiration/invalidation** rõ ràng, tạo shared Observable mới cho lượt tải mới, hoặc sử dụng data fetching layer có TTL được thiết kế riêng.

### 18.2. Cache key phải gồm đủ ngữ cảnh

Một product list có thể phụ thuộc vào **query, page, pageSize, sort, currency, locale, workspace/tenant, session hoặc permission generation**. Nếu key chỉ là keyword, hai request khác dữ liệu có thể bị gộp nhầm.

~~~text
User A, tenant X, query="rxjs"  -> cache entry A/X
User B, tenant X, query="rxjs"  -> KHÔNG mặc định dùng entry A/X
User B, tenant Y, query="rxjs"  -> entry B/Y
~~~

Nếu cache là **component-scoped và reset toàn bộ khi logout**, key có thể đơn giản hơn. Nếu cache sống ở root, cần session partition/invalidation thích hợp. **Không dùng một root shareReplay đã complete chứa dữ liệu riêng tư để phục vụ user mới**. Backend vẫn phải kiểm tra quyền từng request.

## 19. Retry: một logical load có thể có nhiều upstream attempts

Khi một GET gặp lỗi 503 và được retry, số lần thực thi **nguồn HTTP** có thể lớn hơn số lần user bấm Load. Một shared Observable không có nghĩa HTTP sẽ luôn được gọi đúng một lần bất chấp **retry**.

~~~typescript
import {
  defer,
  of,
  retry,
  shareReplay,
  throwError,
} from 'rxjs';

it('retry tạo hai attempts nhưng late subscriber dùng một success cache', () => {
  let attempts = 0;

  const source$ = defer(() => {
    attempts++;

    return attempts === 1
      ? throwError(() => new Error('temporary'))
      : of('ok');
  });

  const cached$ = source$.pipe(
    retry({ count: 1 }), // Tổng tối đa 2 attempts.
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a: string[] = [];
  const b: string[] = [];

  cached$.subscribe((value) => a.push(value));
  cached$.subscribe((value) => b.push(value));

  expect(a).toEqual(['ok']);
  expect(b).toEqual(['ok']);
  expect(attempts).toBe(2);
});
~~~

**Giải thích chính xác các mẫu số:**

- **1 logical load** được chia sẻ và cache kết quả.
- **2 upstream attempts** do retry một lần.
- **2 downstream subscribers** nhận success.
- **2 deliveries** của giá trị “ok”, nhưng chỉ có một attempt thành công.

Khi báo cáo metrics, ghi rõ **logicalRequests**, **networkAttempts**, **upstreamSubscriptions** và **downstreamDeliveries** thay vì một biến chung “count”.

### 19.1. Vị trí retry có thể thay semantics chia sẻ

~~~typescript
// Policy A: pipeline retry nằm trước shareReplay.
const a$ = source$.pipe(
  retry({ count: 2 }),
  shareReplay({ bufferSize: 1, refCount: true }),
);

// Policy B: từng downstream consumer thêm retry.
const b$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
  retry({ count: 2 }),
);
~~~

Hai phiên bản không tương đương về **ownership của retry**, đặc biệt khi nhiều consumer nhận lỗi ở những thời điểm khác nhau. Ở policy B, mỗi downstream retry có thể tạo lại một subscription vào shared chain sau resetOnError; nếu nhiều người độc lập retry, số attempts có thể khác dự kiến. **Không khẳng định một công thức attempt count chung**; viết TestScheduler/HTTP tests cho đúng policy.

### 19.2. Đặt catchError ở đâu cũng ảnh hưởng cache

- **catchError trước shareReplay**: error có thể được chuyển thành **fallback + complete**, rồi fallback được cache.
- **catchError sau shareReplay**: mỗi downstream consumer có thể tự xử lý một shared error; shareReplay thường reset sau error.
- **retry trước shareReplay**: retry thuộc pipeline dùng chung.
- **retry sau shareReplay**: retry thuộc consumer; cần test nhiều subscriber cùng lỗi.

**Cạm bẫy:** Dùng **of([])** cho mọi lỗi rồi cache mãi có thể làm UI báo “không có sản phẩm” khi server đang down. Kiểm thử success-empty và error là hai ca độc lập.

## 20. Một nguồn sống lâu: count subscription chưa đủ để chứng minh cleanup

Với WebSocket hoặc DOM events, source có thể không complete. **refCount:false** có thể giữ subscription nguồn sống khi không có observer; **refCount:true** có thể dừng nguồn khi zero observers. Bài test cần kiểm tra **teardown function**, không chỉ số next.

### 20.1. Controlled Observable có teardown spy

~~~typescript
import {
  Observable,
  Subject,
  shareReplay,
} from 'rxjs';

it('refCount true dọn một external source sau người cuối cùng', () => {
  const feed$ = new Subject<string>();
  const closed = jasmine.createSpy('source teardown');
  let opened = 0;

  const source$ = new Observable<string>((subscriber) => {
    opened++;

    const sub = feed$.subscribe(subscriber);

    return () => {
      closed();
      sub.unsubscribe();
    };
  });

  const shared$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const a = shared$.subscribe();
  const b = shared$.subscribe();

  expect(opened).toBe(1);

  a.unsubscribe();
  expect(closed).not.toHaveBeenCalled();

  b.unsubscribe();
  expect(closed).toHaveBeenCalledTimes(1);

  feed$.complete();
});
~~~

Nếu source tạo event listener/WebSocket rồi **không trả về teardown**, share không thể tự biết cách dọn resource. Khi tích hợp SDK, dùng Observable constructor trả cleanup, hoặc owner service gọi đúng API dispose/destroy.

### 20.2. shareReplay(1) không refCount trên interval

~~~typescript
import { interval, shareReplay } from 'rxjs';

const sharedTicks$ = interval(1000).pipe(
  shareReplay(1), // RxJS 7: refCount mặc định false.
);
~~~

Nguồn interval **không tự complete**, nên nếu đã có subscriber kích hoạt rồi tất cả unsubscribe, underlying interval vẫn có thể chạy vô thời hạn. **Không dùng ví dụ này trong production mà không có owner-based stop**. Có thể dùng **shareReplay({bufferSize:1,refCount:true})**, **takeUntil(destroy$)** đặt đúng cấp, hoặc dịch vụ lifecycle quản socket/timer phù hợp.

### 20.3. Subject hot từ SDK là một trường hợp khác

Nếu SDK đã mở WebSocket trước khi bạn subscribe, **share() chỉ quản phần subscription Observable**, không tự đảm bảo đóng socket. Test phải đo **số lần gọi connect()/disconnect() ở SDK** hoặc teardown spy, không chỉ số source$.subscribe. Đây là ranh giới giữa multicast RxJS và resource lifecycle của hệ thống bên ngoài.


## 21. toSignal và nhiều Signals dẫn xuất: upstream có bị nhân đôi không?

Angular **toSignal** tạo một subscription vào Observable ở thời điểm được tạo (trong injection context), rồi dọn subscription theo owner trừ khi dùng cấu hình khác. Một Component dùng **một toSignal(shared$)** và tạo nhiều **computed** từ Signal đó **không tạo thêm subscription upstream**. Nếu gọi **toSignal** hai lần trên cùng shared Observable, có hai downstream subscriptions nhưng shareReplay có thể vẫn chỉ subscribe upstream một lần.

### 21.1. Component chuyển shared Observable thành Signal một lần

~~~typescript
// catalog-signals.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

import {
  Product,
  ProductCatalog,
} from './product-catalog.service';

@Component({
  standalone: true,
  selector: 'app-catalog-signals',
  providers: [ProductCatalog],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template:
    '<p>Số sản phẩm: {{ count() }}</p>' +
    '<p>Đầu tiên: {{ firstName() }}</p>',
})
export class CatalogSignalsComponent {
  private readonly catalog = inject(ProductCatalog);

  readonly products = toSignal(this.catalog.products$, {
    initialValue: [] as readonly Product[],
  });

  readonly count = computed(
    () => this.products().length,
  );

  readonly firstName = computed(
    () => this.products()[0]?.name ?? '(trống)',
  );
}
~~~

**Quan hệ:** toSignal sở hữu subscription; count và firstName chỉ là **tính toán dẫn xuất từ cùng Signal**, không phải hai HTTP consumers mới.

### 21.2. Test Angular Component: hai computed nhưng một GET

~~~typescript
it('toSignal + hai computed dùng đúng một HTTP', () => {
  TestBed.configureTestingModule({
    imports: [CatalogSignalsComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture =
    TestBed.createComponent(CatalogSignalsComponent);
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  const req = http.expectOne('/api/products');
  req.flush([
    { id: 'P-1', name: 'Signals' },
    { id: 'P-2', name: 'RxJS' },
  ]);

  fixture.detectChanges();

  expect(fixture.componentInstance.count()).toBe(2);
  expect(fixture.componentInstance.firstName()).toBe('Signals');

  fixture.destroy();
  http.verify();
});
~~~

**Đây là spec riêng**, không đặt lại TestBed.configureTestingModule sau khi một suite khác đã inject TestBed trong beforeEach. Nếu muốn kiểm thử teardown khi HTTP **chưa complete**, hãy destroy fixture **trước req.flush** và assert **req.cancelled=true**.

### 21.3. toSignal không phải giải pháp tự động cho Observable identity sai

~~~typescript
// SAI về chia sẻ nếu getProducts() luôn trả Observable mới.
readonly a = toSignal(catalog.getProducts(), {
  initialValue: [] as readonly Product[],
});

readonly b = toSignal(catalog.getProducts(), {
  initialValue: [] as readonly Product[],
});
~~~

Nếu getProducts() tạo chain **http.get(...).pipe(shareReplay(...))** mỗi lần, hai toSignal vẫn có thể mở **hai GET**. Phải trả về **cùng shared Observable** hoặc dùng cache theo key. Signals giúp consumption/cleanup, không tự multicast các Observable khác nhau.

### 21.4. Chú ý initialValue và requireSync

toSignal với **initialValue** có giá trị trước khi HTTP trả về; **requireSync: true** chỉ thích hợp với Observable bảo đảm emit đồng bộ ngay khi subscribe (ví dụ một BehaviorSubject phù hợp). HTTP GET async thường **không** thỏa điều đó; test cần chuẩn bị trạng thái pending thay vì giả định giá trị đã có ngay.

## 22. NgRx selector/Effects và share: đo đúng cấp

Một component có thể dùng **Store.select**, **ComponentStore.select** hoặc Angular **Signal** làm nguồn đầu vào. Những nguồn này thường không giống HttpClient GET cold Observable.

### 22.1. Chia sẻ selector không có nghĩa giảm số HTTP

~~~text
Store.select(selector) ──> sharedSelector$
                            |
                            +-- Component A
                            +-- Component B

HTTP GET trong Effect / service:
    được kích hoạt bởi action/request riêng
    không tự thay đổi chỉ vì selector được share
~~~

Nếu HTTP nằm trong NgRx **Effect** và chỉ có một action Load Requested, multicast selector không làm Effect chạy ít lần hơn vì nguồn side effect là **action stream**, không phải selector subscription. Ngược lại, nếu hai component **mỗi cái dispatch Load Requested**, có thể có hai HTTP attempts dù hai component đọc một selector chung.

**Test đúng:** kiểm tra **số actions Load Requested / số HTTP calls trong Effect**, không suy luận từ số subscriber Store.select. Với ComponentStore, kiểm tra số effect triggers và HTTP requests; đừng coi mỗi subscriber state$ là một upstream GET.

### 22.2. share ở service hay ở component?

| Nơi đặt share/shareReplay | Phạm vi chia sẻ | Rủi ro cần test |
| --- | --- | --- |
| **Component local field** | Trong một component instance | Destroy component, GET cancellation |
| **Component-scoped service** | Mọi consumer dùng cùng service instance | Hai component riêng có thể không dùng cùng nguồn |
| **Root service field** | Có thể qua nhiều routes/components | Cache stale và session leakage |
| **Map theo queryKey ở root** | Nhiều consumer cùng key | Collision key, eviction, user scope |
| **Bên trong switchMap mỗi trigger** | Chỉ những subscriber của inner vừa tạo | Trigger mới vẫn có thể mở HTTP |
| **Sau NgRx action stream** | Multicast cả chuỗi action/result | Có thể thay policy retry/lifecycle của Effect |

Đặt sharing tại **owner gần nhất có nhu cầu reuse** và có cách invalidate/destroy rõ. Không tối ưu bằng root shareReplay một cách tự động.

## 23. Test các cửa sổ subscribe/unsubscribe lặp đi lặp lại

Một test đơn lẻ A/B pass nhưng có thể bỏ sót bug ở chu kỳ thứ ba khi component được mount/unmount liên tục. Có thể dùng test deterministic lặp nhiều cửa sổ mà **nguồn chưa complete**.

~~~typescript
it('25 chu kỳ không giữ upstream mồ côi với share', () => {
  const feed$ = new Subject<number>();
  const stats = { subscriptions: 0, teardowns: 0 };

  const shared$ = trackSource(feed$, stats).pipe(
    share(),
  );

  for (let cycle = 1; cycle <= 25; cycle++) {
    const subA = shared$.subscribe();
    const subB = shared$.subscribe();
    const subC = shared$.subscribe();

    // Ba observers chồng nhau -> một upstream cho chu kỳ.
    expect(stats.subscriptions).toBe(cycle);
    expect(stats.teardowns).toBe(cycle - 1);

    feed$.next(cycle);

    subA.unsubscribe();
    subB.unsubscribe();

    // C vẫn nghe -> không được dọn nguồn quá sớm.
    expect(stats.teardowns).toBe(cycle - 1);

    subC.unsubscribe();

    // Người cuối cùng rời -> upstream được dọn.
    expect(stats.teardowns).toBe(cycle);
  }

  expect(stats.subscriptions).toBe(25);
  expect(stats.teardowns).toBe(25);

  feed$.complete();
});
~~~

**Đây không phải test “share luôn gọi 25 lần”.** Nó đang cố ý tạo **25 cửa sổ không chồng lấn**, trong mỗi cửa sổ có ba downstream observers. Expected upstream executions = **25**, không phải 75. Nếu thay bằng **shareReplay({bufferSize:1,refCount:true})** và source chưa complete, nguyên tắc tương tự, vì reset ở zero refCount.

### 23.1. Khi nào cần property-based testing?

Với logic tự quản **Map cache, refCount, eviction, tenant change, retry**, có thể sinh các chuỗi **Subscribe(key), Unsubscribe(id), Emit(key), Complete(key), Error(key), Invalidate(key)** bằng property-based testing. Sau **mỗi event**, assert các invariant:

- Tại một thời điểm, mỗi active shared key có **không quá một upstream subscription**, trừ khi có retry policy cố ý.
- Khi refCount:true về 0 trước completion, upstream resource đã được dọn.
- Không consumer của key A nhận dữ liệu của key B.
- Không consumer mới của tenant B nhận cache tenant A.
- Sau invalidate, request mới dùng Observable identity mới.
- Sau complete/error, behavior đúng chính sách reset.

Không chỉ assert trạng thái cuối: một leak có thể xuất hiện rồi được một event Complete sau đó “che mất”. Khi test thất bại, ghi **seed và chuỗi sự kiện không nhạy cảm** để tái hiện.

## 24. Kiểm thử reset-on-error, reset-on-complete và zero-refCount như một ma trận

Tổng hợp các lần subscribe *tiếp theo* trong RxJS 7, giả định **một shared Observable instance duy nhất** và không có operator retry/catchError làm thay semantics:

| Trạng thái nguồn trước khi subscriber B đến | share() mặc định | shareReplay({bufferSize:1,refCount:true}) | shareReplay({bufferSize:1,refCount:false}) |
| --- | --- | --- | --- |
| A đang subscribe, nguồn chưa complete | B dùng upstream đang hoạt động, không replay | B dùng upstream, replay buffered values | B dùng upstream, replay buffered values |
| A đã unsubscribe, nguồn còn pending và không ai nghe | Upstream reset, B mở mới | Upstream reset, B mở mới | Upstream tiếp tục; B dùng nguồn/cache cũ |
| Nguồn đã complete thành công | B mở upstream mới | B nhận completion cache, không mở mới | B nhận completion cache, không mở mới |
| Nguồn đã error | B có thể mở upstream mới | Reset sau error; B mở upstream mới | Reset sau error; B mở upstream mới |
| Source vừa tạo, chưa ai subscribe | Chưa có upstream | Chưa có upstream | Chưa có upstream |

**Trường hợp đồng thời ở đúng frame complete/error** có thể phụ thuộc thứ tự scheduling. Khi deadline sát nhau, dùng TestScheduler với subscribe/unsubscribe marble cụ thể; đừng mô tả mơ hồ “hai người đăng ký cùng lúc”.

### 24.1. Ví dụ test bảng policy theo từng scenario

~~~typescript
type PolicyCase = {
  name: string;
  expectedSourceRuns: number;
};

const cases: PolicyCase[] = [
  { name: 'share-after-sync-complete', expectedSourceRuns: 2 },
  { name: 'shareReplay-after-sync-complete', expectedSourceRuns: 1 },
  { name: 'shareReplay-after-sync-error', expectedSourceRuns: 2 },
];
~~~

Đây là **bảng dữ liệu để thiết kế tests**, không phải code tự chạy cả ba case. Trong các test đã triển khai ở phần 8–9, mỗi scenario có source/factory **riêng** và counters độc lập; không tái sử dụng source đã complete từ test trước khiến số đếm sai.

### 24.2. Vì sao không assert “số GET phải luôn bằng 1”?

Nếu một GET thật sự lỗi rồi người dùng **Retry**, hoặc cache đã invalidate, hoặc app chuyển query/tenant, tạo GET mới có thể là hành vi đúng. Invariant nên là:

> Trong **một cửa sổ chia sẻ của cùng logical request key**, có nhiều subscribers nhưng chỉ có **một nguồn HTTP đang hoạt động**; sau terminal/reset/invalidate, việc tạo nguồn mới tuân theo policy đã chọn.

Đây là mục tiêu kiểm thử chặt chẽ hơn khẩu hiệu “mọi subscribe đều chỉ gọi API một lần”.


## 25. Các lỗi kiểm thử số lần thực thi nguồn

| Triệu chứng | Nguyên nhân thường gặp | Test bổ sung |
| --- | --- | --- |
| Hai widget gọi hai HTTP dù có shareReplay | Method tạo Observable mới mỗi lần | So identity Observable, HttpTestingController.match |
| share() báo hai runs dù hai subscribe ngay cạnh nhau | Cold source đồng bộ complete giữa hai subscribe | Dùng cold timing test overlap |
| Người đến muộn không nhận dữ liệu | Dùng share không có replay | Test late subscriber |
| Tap đếm một lần, được kết luận chỉ có một HTTP | Tap đo emission, không phải subscription | Defer/counter + expectSubscriptions |
| Hai downstream values bị coi là hai GET | Hai observers nhận cùng một emission | HTTP expectOne và upstream counter |
| Replay làm metric tăng thành nhiều nguồn | Tap đặt sau shareReplay | So upstream tap với downstream tap |
| A unsubscribe làm B mất HTTP | Không có shared identity hoặc cancel sai owner | A unsubscribe, B còn, canceled=false |
| Hai subscriber đã rời mà GET vẫn chạy | refCount:false | Test zero subscribers và cancellation |
| Subscriber sau complete không gọi lại GET | shareReplay cache successful completion | Invalidation test |
| Source error rồi một subscriber mới tạo GET | shareReplay reset on error | Test error/retry semantics |
| Lỗi mạng được cache thành danh sách rỗng | catchError trước shareReplay | Test phân biệt error và empty |
| Dùng windowTime nhưng không tự refresh | windowTime chỉ hết hạn replay buffer | Test late completion, source runs |
| Query khác vẫn bị trả cùng kết quả | Cache key thiếu filter/page/tenant | Test key A và B |
| User B nhận dữ liệu của A | Root cache không reset theo session | Cache scope test |
| Retry tạo hai network attempts | Đếm attempts thành hai logical loads | Tách metric attempts và commands |
| Interval tiếp tục sau component destroy | refCount:false, không owner cleanup | Teardown spy |
| finalize bị coi là người dùng hủy | finalize chạy cả complete/error | Test terminal cause riêng |
| Hai selectors được coi là hai HTTP | Selector không phải HTTP source | Đếm Effect/API boundary |
| Số GET tăng do hai triggers | Trùng actions/commands, không phải subscriptions | Count triggers và request creation |
| Test chỉ assert cuối cùng | Leak có thể tạm thời rồi được dọn | Assert sau từng transition |
| HTTP test pass vì ignoreCancelled | Không assert cancellation chủ đích | TestRequest.cancelled=true |
| Method spy thấy get được gọi một lần nhưng không có HTTP | HttpClient.get chỉ tạo cold Observable | HttpTestingController.expectOne |
| share trước và sau retry được coi tương đương | Retry ownership khác nhau | Test nhiều consumers cùng lỗi |
| SDK không gọi disconnect dù Observable unsubscribe | Wrapper không trả teardown | Spy connect/disconnect |

### 25.1. Spy vào HttpClient.get khác đếm HTTP thực

~~~typescript
// Một service tạo property khi khởi tạo:
readonly products$ = this.http.get<Product[]>('/api/products');
~~~

Lời gọi **HttpClient.get** tạo một Observable **cold**; request chưa nhất thiết được gửi tại thời điểm method chạy. Nếu test spy vào **HttpClient.get** rồi assert một lần, nó chỉ đo số lần **tạo Observable**, không chắc số HTTP được mở. Muốn chứng minh request thật sự được subscribe, dùng **HttpTestingController.expectOne/match**, hoặc đếm ở backend/network boundary.

### 25.2. Test observer có thể vô tình giữ source sống

~~~typescript
// Đoạn này mở thêm subscription thuộc chính test:
const extra = shared$.subscribe(console.log);

// Khi muốn kiểm tra zero-refCount, đừng quên:
extra.unsubscribe();
~~~

Nếu chỉ unsubscribe hai component consumers mà quên **extra**, source vẫn có một subscriber và refCount chưa về 0. Test đó có thể báo lỗi giả là shareReplay không chịu teardown. **Tất cả test-owned subscriptions** phải có owner và được dọn rõ ràng.

### 25.3. Đo SDK hot source tại đúng ranh giới

Hai subscribers trên cùng một **Subject** không chứng minh chỉ có một kết nối SDK. Nếu SDK tự mở WebSocket khi tạo service, việc thêm share quanh Subject không quyết định thời điểm connect. Hãy spy **connect/disconnect** hoặc wrap resource trong Observable có teardown callback; test số lần gọi API của SDK riêng với số observer downstream.

## 26. Quy trình điều tra bug gọi nguồn trùng

~~~mermaid
flowchart TD
    A["Hai consumers cùng muốn data"] --> B{"Nguồn cold khi subscribe?"}
    B -->|Có| C["Đặt defer/counter tại upstream"]
    B -->|Không| D["Spy SDK connect/disconnect"]
    C --> E{"Cùng Observable reference?"}
    E -->|Không| F["Sửa field identity / cache Map key"]
    E -->|Có| G{"Subscribe có overlap?"}
    G -->|Có| H["share/shareReplay theo replay policy"]
    G -->|Không| I{"Cần cache sau complete?"}
    I -->|Có| J["shareReplay + invalidation"]
    I -->|Không| K["share hoặc resetOnComplete"]
    H --> L["Đo expectSubscriptions / HTTP count"]
    J --> L
    K --> L
    D --> L
    F --> L
    L --> M["Kiểm tra zero-refCount/complete/error"]
    M --> N["Kiểm tra retry, query key, session owner"]
~~~

Trước khi assert **số GET phải bằng 1**, hãy trả lời:

1. **Cùng resource key?** Hai query khác filter/page/tenant có thật sự được dùng chung data?
2. **Cùng Observable identity?** Hai method calls có đang trả cùng chain?
3. **Có overlap?** Source còn pending khi người thứ hai subscribe, hay đã complete?
4. **Đã complete/error?** Reset policy nói có thực thi lại không?
5. **Replay semantics?** Người đến muộn cần giá trị mới nhất hay chỉ những giá trị tương lai?
6. **RefCount policy?** Subscriber cuối rời trước completion thì dừng hay tiếp tục upstream?
7. **Cache freshness?** Khi nào phải invalidate, ai sở hữu quyết định ấy?
8. **Retry?** Đang đếm network attempts hay logical loads?
9. **External resource?** Teardown Observable có đóng socket/timer/listener không?
10. **Công cụ test?** Dùng spy, TestScheduler, HttpTestingController hay ComponentFixture?

**Điểm mấu chốt:** trong một **cửa sổ chia sẻ của cùng resource key**, nhiều consumers có thể dùng một upstream. Sau complete/error/reset/invalidate, số lần execution mới phải tuân theo **policy đã công bố**, không nhất thiết luôn là 1.


## 27. Bài tập thực hành và phần tự đối chiếu

Mỗi bài là **một tình huống độc lập**. Các counter được khởi tạo lại từ 0 ở đầu mỗi bài; không cộng số lượng giữa những tình huống khác nhau. Hãy tự ghi các assertions trước khi đọc lời giải.

### Bài tập A — Cold Observable

~~~typescript
let runs = 0;

const source$ = defer(() => {
  runs++;
  return of(42);
});

source$.subscribe();
source$.subscribe();
~~~

**Yêu cầu:** runs bằng bao nhiêu?

**Tự đối chiếu:** **2**. defer chạy factory theo từng subscription; khai báo biến source$ một lần không tự multicast.

### Bài tập B — Hai subscribers overlap với share

Source phát 1 và 2 khi cả A/B đang subscribe cùng chain share().

**Yêu cầu:** Số upstream subscriptions và downstream deliveries?

**Tự đối chiếu:** **1 upstream subscription**, **4 deliveries** (A hai, B hai). Hai observers không tạo hai upstream khi overlap.

### Bài tập C — share sau complete đồng bộ

~~~typescript
const shared$ = defer(() => {
  runs++;
  return of('done');
}).pipe(share());

shared$.subscribe();
shared$.subscribe();
~~~

**Yêu cầu:** runs tăng bao nhiêu?

**Tự đối chiếu:** **2**. Source of() emit và complete đồng bộ; share mặc định resetOnComplete=true trước lần subscription thứ hai.

### Bài tập D — shareReplay sau successful completion

Thay share() trong bài C bằng shareReplay({bufferSize:1,refCount:true}).

**Yêu cầu:** runs tăng bao nhiêu?

**Tự đối chiếu:** **1**. Source hoàn tất thành công đã được cache. refCount:true không tự xóa success cache trong RxJS 7.

### Bài tập E — Người nghe đến muộn

A subscribe, nguồn phát 10 rồi 20; B subscribe; nguồn tiếp tục phát 30.

**Yêu cầu:** A/B nhận gì khi dùng share và shareReplay(1)?

**Tự đối chiếu:** Với **share**, A=[10,20,30] và B=[30]. Với **shareReplay(1)**, A=[10,20,30] và B=[20,30], giả định B đến khi nguồn còn hoạt động.

### Bài tập F — refCount:true

A/B đang nghe một nguồn chưa complete. A unsubscribe, rồi B unsubscribe, sau đó C subscribe lại.

**Yêu cầu:** Lúc nào teardown, C có mở upstream mới không?

**Tự đối chiếu:** Khi A rời, B vẫn nghe nên **chưa teardown**. Khi B rời, **teardown một lần** và reset vì refCount về 0 trước completion. C tạo **upstream subscription thứ hai**; với shareReplay refCount:true, buffer trước đó bị xóa.

### Bài tập G — refCount:false trên interval

A subscribe một interval dùng shareReplay({bufferSize:1,refCount:false}), sau đó A rời.

**Yêu cầu:** Interval có tự dừng không?

**Tự đối chiếu:** **Không chắc; thường tiếp tục chạy** dù zero downstream. Cần owner stop hoặc chọn refCount:true nếu policy yêu cầu giải phóng timer.

### Bài tập H — HTTP pending, hai consumers

A/B cùng subscribe catalog.products$ refCount:true; A rời trước khi response, rồi B rời.

**Yêu cầu:** TestRequest.cancelled lần lượt là gì?

**Tự đối chiếu:** Sau A là **false**, sau B là **true**. Test cả việc không cancel quá sớm lẫn không giữ GET mồ côi.

### Bài tập I — shareReplay trong method

~~~typescript
getProducts() {
  return http.get('/api/products').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
~~~

Hai components gọi getProducts() riêng rồi mỗi component subscribe một lần.

**Yêu cầu:** Có thể có mấy GET?

**Tự đối chiếu:** **2** vì có hai Observable chains khác nhau. Đưa shared$ thành field hoặc cache Map theo key; sau đó test một GET với HttpTestingController.

### Bài tập J — Thành công rồi logout

Một root service giữ shareReplay kết quả riêng của user A sau khi GET complete. User B đăng nhập và truy cập lại cùng property.

**Yêu cầu:** Có thể dùng cache của A không?

**Tự đối chiếu:** **Không.** Dữ liệu cache cần được phân vùng hoặc invalidate/reset theo session/user/tenant. Backend vẫn cần phân quyền cho request mới.

### Bài tập K — Error rồi subscribe lại

Cold source throwError đồng bộ; hai subscriptions tuần tự vào shareReplay({bufferSize:1,refCount:true}) ở RxJS 7.

**Yêu cầu:** Cold factory chạy bao nhiêu lần?

**Tự đối chiếu:** **2** theo chính sách reset sau error. Nếu catchError trước shareReplay đổi error thành một value fallback và complete, kết quả có thể chỉ là **1** vì fallback được cache.

### Bài tập L — Retry attempts

Một logical search có GET đầu lỗi 503, retry một lần rồi success. Hai consumers nhận success của shared cache.

**Yêu cầu:** Logical loads, HTTP attempts và downstream success deliveries?

**Tự đối chiếu:** **1 logical load**, **2 attempts**, **2 success deliveries**. Không đồng nhất mỗi retry với một action user bấm Load.

### Bài tập M — Tap trước và sau shareReplay

A nhận 10,20,30; B subscribe sau 20, nhận 20 replay rồi 30 mới.

**Yêu cầu:** Số lần tap upstream và tổng tap downstream?

**Tự đối chiếu:** **3 upstream emissions**, **5 downstream deliveries** (A ba, B hai). Replay không thực thi lại upstream tap.

### Bài tập N — windowTime không phải TTL

Một GET phát x rồi complete, shareReplay bufferSize=1/windowTime=5ms; B tới sau 10ms.

**Yêu cầu:** Có HTTP tự refresh không?

**Tự đối chiếu:** **Không** nếu cached Observable đã complete và chưa invalidate. Value x đã hết hạn replay nên B có thể chỉ nhận complete mà không có next.

### Bài tập O — Invalidate Map entry

Map[key] giữ một cached Observable đã complete. App xóa entry, nhưng một component còn giữ reference tới Observable cũ.

**Yêu cầu:** Xóa Map entry có tự hủy hoặc vô hiệu hóa reference cũ không?

**Tự đối chiếu:** **Không.** Map.delete thay đổi nguồn mà các lời gọi mới tìm thấy, nhưng existing references vẫn có thể replay cache cũ. Cần business generation/owner cancellation và stale guard nếu bắt buộc không hiển thị dữ liệu cũ.

### Bài tập P — Hai query khác nhau

A tìm **signals**, B tìm **rxjs**, cả hai pending.

**Yêu cầu:** Cache theo queryKey có bao nhiêu upstream HTTP?

**Tự đối chiếu:** **2**. Hai resource keys khác nhau phải độc lập, không gộp nhầm thành một response.

### Bài tập Q — Cache cùng query qua 10 phút

Query A đã complete và được lưu trong Map dưới dạng shareReplay Observable. User tìm lại A sau 10 phút; Map chưa invalidate.

**Yêu cầu:** Có HTTP mới theo ví dụ đã viết không?

**Tự đối chiếu:** **Không**. Success cache tồn tại cho đến khi bị evict/invalidate; refCount:true không tự làm mới completed cache. Business phải quyết định TTL/freshness thực.

### Bài tập R — Subject từ WebSocket

Hai observers subscribe một Subject do SDK phát data.

**Yêu cầu:** Có thể kết luận SDK mở đúng một WebSocket từ số observers không?

**Tự đối chiếu:** **Không**. Phải đo connect/disconnect của SDK hoặc wrapper resource; Subject chỉ thể hiện phân phối events downstream.

### Bài tập S — toSignal và computed

Một component tạo toSignal(sharedProducts$), rồi hai computed tính total và firstName.

**Yêu cầu:** Hai computed có tự tạo hai HTTP không?

**Tự đối chiếu:** **Không**. Hai computed đọc cùng Signal; toSignal là subscriber của Observable. Kiểm tra GET bằng HttpTestingController và phạm vi DI owner.

### Bài tập T — Cùng frame Complete và Subscribe

Source complete và B subscribe ở cùng frame trong một scheduler.

**Yêu cầu:** Vì sao khẳng định “B đến cùng lúc” là chưa đủ?

**Tự đối chiếu:** **Thứ tự scheduling** quyết định B được ghép với connection cũ hay bắt đầu sau reset. Dùng TestScheduler với subscription marbles cụ thể và **expectSubscriptions** để kiểm chứng.

### Bài tập U — Teardown của upstream khác downstream

A/B cùng subscribe shareReplay refCount:true; source còn pending. A unsubscribe, B chưa rời.

**Yêu cầu:** finalize đặt sau shareReplay ở A và finalize đặt trước shareReplay chạy thế nào?

**Tự đối chiếu:** **Downstream finalize của A đã chạy**, nhưng **upstream finalize chưa chạy** vì B giữ source. Chỉ khi B rời (hoặc nguồn terminal), upstream teardown mới xảy ra.

### Bài tập V — resetOnComplete của share có ReplaySubject

Một chain dùng share({connector:()=>new ReplaySubject(1),resetOnComplete:true}) với source đồng bộ of('done'). A subscribe và complete, B subscribe sau.

**Yêu cầu:** Source factory chạy bao nhiêu lần?

**Tự đối chiếu:** **2** vì resetOnComplete=true; dùng ReplaySubject không đồng nghĩa giữ cache sau completion.


## 28. Checklist kiểm tra số lần thực thi nguồn trước production

### A. Định nghĩa đúng cái đang đếm

1. Có phân biệt **Observable được tạo**, **source subscribe**, **factory chạy**, **HTTP request**, **next emission**, **downstream delivery** và **teardown** không?
2. Với cold Observable, có đặt counter bên trong **defer/Observable subscribe callback** thay vì chỉ tại chỗ khai báo biến không?
3. Với HTTP, có dùng **HttpTestingController.expectOne/match** để đếm request thực, không chỉ spy số lần gọi HttpClient.get không?
4. Với hot SDK/Subject, có đếm **connect/disconnect**, không suy diễn từ observer count không?
5. Với retry, có tách **logical load** khỏi **network attempts** không?
6. Với ReplaySubject/shareReplay, có phân biệt **replay delivery** với **new upstream emission** không?
7. Có kiểm tra **số lần teardown** và biết completion/error cũng kích hoạt teardown không?

### B. Sharing và Observable identity

8. Những consumers muốn chia sẻ có thật sự subscribe vào **cùng một Observable instance** không?
9. Có tránh tạo **http.get(...).pipe(shareReplay(...)) mới trong mỗi lần gọi method** khi muốn dedup giữa method calls không?
10. Có kiểm tra **hai subscribers chồng lấn → một upstream subscription** không?
11. Có kiểm tra **subscriber đến muộn** được replay hoặc không replay đúng business contract không?
12. Có hiểu rằng **share() không cache kết quả đã complete** theo mặc định không?
13. Có hiểu rằng **shareReplay giữ successful completion** theo hành vi RxJS 7 không?
14. Có kiểm tra **hai subscriptions liên tiếp vào cold source đồng bộ** thay vì mặc định coi chúng overlap không?
15. Có test **bufferSize=1** chỉ replay tối đa một giá trị cho late subscriber không?
16. Nếu cần nhiều giá trị history, có test **bufferSize/windowTime** thay vì giả định vô hạn không?
17. Có test **tap trước và sau share** để metric đúng ý nghĩa không?

### C. RefCount, reset và cleanup

18. Khi A unsubscribe nhưng B vẫn nghe, có xác nhận **source chưa teardown** không?
19. Khi subscriber cuối rời **trước complete**, có xác nhận refCount:true **teardown/reset** không?
20. Khi refCount:true reset, lần subscribe kế tiếp có mở upstream mới đúng policy không?
21. Khi refCount:false và zero downstream, có hiểu source chưa chắc bị unsubscribe không?
22. Nếu source là **interval/WebSocket** không complete, có owner stop/destroy policy rõ không?
23. Có test **share resetOnError** bằng source phát lỗi không?
24. Có test **share resetOnComplete** bằng source hoàn tất không?
25. Nếu dùng share connector ReplaySubject, có test reset policy thay vì mặc định tin rằng replay là cache vĩnh viễn không?
26. Nếu dùng **resetOnRefCountZero với delay**, có test thời gian trước/sau delay bằng TestScheduler hoặc fakeAsync không?
27. Có kiểm tra **teardown của external listener/socket** bằng spy, không chỉ assert giá trị source không còn emit không?
28. Test có unsubscribe **mọi observer do chính test tạo** không?

### D. HTTP, cache và freshness

29. Có test **hai subscribers cùng GET pending tạo đúng một request** không?
30. Có test **A unsubscribe khi B vẫn pending → TestRequest.cancelled=false** không?
31. Có test **B là người cuối unsubscribe trước response → cancelled=true** khi refCount:true không?
32. Có test **late subscriber sau GET complete** không tạo request mới nếu cache intended không?
33. Với share() không cache, có test subscriber sau complete **mở request mới** không?
34. Có phân biệt HTTP error với cancellation thay vì coi mọi teardown là error không?
35. Có test **source error → subscriber mới tạo execution mới** theo reset behavior không?
36. Nếu catchError dùng fallback, có kiểm tra fallback có bị **cache như success** không?
37. Nếu có retry, có test **số HTTP attempts** và cách đặt retry trước/sau share không?
38. Có tránh coi **windowTime** là tự động gọi lại HTTP khi expired không?
39. Có cache theo đủ **query/page/pageSize/sort/locale/context** nếu các trường ảnh hưởng response không?
40. Có test **query key khác** không bị gộp nhầm không?
41. Có test **invalidate entry → lookup mới tạo Observable/request mới** không?
42. Có xác định **Map.delete không tự hủy các Observable references cũ** không?
43. Có giới hạn **số entries/cache memory**, TTL/LRU và xử lý data stale không?
44. Có reset/phân vùng **user/tenant/session** để không leak dữ liệu riêng tư không?
45. Backend có xác thực quyền cho từng API, thay vì tin rằng client cache key đã an toàn không?

### E. Angular, Signals, NgRx và testing

46. Nếu hai AsyncPipe đọc cùng Observable instance, có test request count thay vì suy đoán từ số async pipes không?
47. Nếu hai AsyncPipe gọi method tạo Observable mới, có phát hiện hai GET bằng HttpTestingController không?
48. Với **toSignal**, có tính subscription của toSignal và teardown theo owner không?
49. Có biết hai computed từ **một Signal** không tự là hai cold Observable subscriptions không?
50. Với ComponentStore/NgRx Effect, có đếm **trigger/action** tách khỏi **selector observers** không?
51. Có test khi component fixture destroy mà HTTP pending, nguồn có teardown theo refCount không?
52. Nếu provider được đặt ở root, có kiểm tra cache có sống qua route changes và user changes không?
53. Có dùng **TestScheduler.expectSubscriptions** để xác minh chính xác số upstream windows không?
54. Có dùng **expectObservable** để kiểm tra late replay và completion/error không?
55. Với các sự kiện sát cùng một frame, có ghi rõ subscription marbles/scheduler ordering không?
56. Test có giữ **seed/timeline** khi mô phỏng nhiều chu kỳ subscribe/unsubscribe không?
57. Có assert invariant **sau mỗi bước**, không chỉ cuối test không?
58. Có tránh đưa raw response chứa thông tin khách hàng vào log/test snapshots không?
59. Có kiểm tra mã nguồn sản phẩm theo đúng **phiên bản RxJS/Angular** được dự án cài đặt không?
60. Có ranh giới ownership rõ giữa **HTTP cache service**, **UI component**, **NgRx Store** và **session manager** không?

## 29. Mẫu đặc tả kiểm thử có thể dùng cho code review

Trước khi tạo một shared Observable cho feature, viết ngắn gọn **một hợp đồng đo được**:

~~~text
Feature: Catalog search

Resource key:
  userSession + tenantId + normalizedQuery + page + pageSize

Source:
  Angular HttpClient GET (cold, one-shot)

Sharing:
  một Observable instance cho mỗi resource key
  shareReplay({ bufferSize:1, refCount:true })

Expected counts:
  A + B overlap cùng key -> một HTTP
  A rời khi B còn -> HTTP chưa cancel
  B rời trước complete -> HTTP cancel
  C tới sau cancel -> HTTP mới
  C tới sau successful complete -> replay cache, không HTTP mới
  new query key -> một GET riêng
  invalidate completed entry -> GET mới
  HTTP error -> policy reset/retry rõ ràng

Freshness:
  explicit invalidate sau mutation
  bounded cache entry life
  clear hoặc phân vùng theo user/tenant/session

Test boundaries:
  defer/trackSource -> upstream subscriptions
  TestScheduler -> exact subscribe/unsubscribe frames
  HttpTestingController -> network requests, cancellation
  ComponentFixture -> owner destroy/AsyncPipe/toSignal
~~~

Một hợp đồng như vậy giúp reviewer hiểu **khi nào count=1 là đúng, khi nào count=2 cũng đúng** và trường hợp nào phải test hủy nguồn.

### 29.1. Mẫu test ngắn nhất có giá trị cao

Nếu không có nhiều thời gian, hãy tối thiểu viết bốn test thay vì một test chỉ nhận dữ liệu thành công:

1. **Overlap:** hai subscribers cùng key, **một upstream GET**.
2. **Late:** người đến sau **nhận/không nhận replay** đúng policy, không mở GET không cần thiết.
3. **RefCount:** một người rời không hủy GET của người còn lại; người cuối rời **có/không** hủy tùy hợp đồng.
4. **Terminal/reset:** sau complete/error/invalidate, subscriber mới **có/không** mở GET theo policy.

Đây là một **minimum regression suite**, không thay tests về authorization, pagination, retry, memory limit hoặc stale cache khi feature có các yêu cầu ấy.

## 30. Kết luận: đo upstream và downstream bằng hai phép đo khác nhau

**share()** và **shareReplay()** đều có thể giúp nhiều consumers dùng một upstream execution, nhưng chúng không cùng quyết định khi nào chạy lại nguồn:

~~~text
                             shared Observable
                        +-----------------------+
A subscribe ------------|                       |
                        | share() / shareReplay |------> cold source
B subscribe ------------|                       |          |
                        +-----------------------+          +-- GET / timer
                                                            |
                                             đo ở đây: upstream subscription

A receives next  --------- downstream delivery
B receives next  --------- downstream delivery

A unsubscribe:
    nếu B còn -> nguồn vẫn hoạt động
B unsubscribe:
    nếu refCount:true & source chưa complete -> teardown/reset

Late subscriber:
    share -> không replay
    shareReplay -> replay buffered values

Sau source complete thành công:
    share mặc định -> source mới ở subscription tiếp theo
    shareReplay -> giữ success/completion cache
~~~

Ghi nhớ năm nguyên tắc:

1. **Đếm ở đúng chỗ.** Upstream subscription được đo bằng **defer/counter hoặc TestScheduler.expectSubscriptions**; HTTP requests đo bằng **HttpTestingController**; deliveries đo trong từng observer.
2. **Xác định cửa sổ chia sẻ.** Hai subscriptions cùng một shared instance chỉ gộp execution khi có overlap hoặc completion cache theo policy.
3. **Đọc chính sách reset.** refCount, complete, error và replay quyết định lần subscribe tiếp theo dùng nguồn cũ hay chạy lại nguồn.
4. **Đặt nguồn ở đúng owner và key.** Một method tạo Observable mới mỗi lần làm mất hiệu quả sharing; một root cache không được phân vùng có thể làm lộ dữ liệu của phiên khác.
5. **Thử cả hủy, lỗi và subscriber đến muộn.** Một test success với hai widget không đủ chứng minh chính xác lifecycle hay freshness của share/shareReplay.

Trong Angular, **AsyncPipe và toSignal** là cách tiêu thụ Observable theo vòng đời; **RxJS share/shareReplay** điều phối subscription upstream; **NgRx Store/Effects** điều phối state và business actions. Kiểm thử tốt phải phân biệt rõ ba trách nhiệm này, thay vì quy mọi vấn đề “API gọi trùng” vào số component xuất hiện trên trang.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [RxJS share](https://rxjs.dev/api/operators/share)
- [RxJS shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [RxJS ReplaySubject](https://rxjs.dev/api/index/class/ReplaySubject)
- [RxJS TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [Angular HttpClient Testing](https://angular.dev/guide/http/testing)
- [Angular RxJS interop / toSignal](https://angular.dev/ecosystem/rxjs-interop)
- [Angular AsyncPipe](https://angular.dev/api/common/AsyncPipe)
- [NgRx Effects](https://ngrx.io/guide/effects)

**Phạm vi của bước viết:** Các ví dụ và test trong bài mang mục đích minh họa, có thể được tích hợp và điều chỉnh theo phiên bản Angular/RxJS/NgRx của dự án. Chưa thực thi build/test hoặc vòng **Content QA chuyên môn** trong bước tạo Markdown; việc thẩm định học thuật, chạy test và rà soát trùng lặp được thực hiện ở bước kiểm tra tiếp theo.














