# Kiểm thử số lần gọi nguồn và hành vi người đăng ký đến muộn

Hai component Angular cùng cần danh sách sản phẩm. Nếu cả hai subscribe riêng vào một HTTP Observable **cold**, ứng dụng có thể phát sinh **hai request**, dù URL giống hệt nhau. Ta thêm **shareReplay(1)** để chia sẻ và nhớ kết quả. Nhưng sau đó có những câu hỏi quan trọng hơn: nếu một component đăng ký khi request đang chạy thì có được dùng chung không? Nếu đăng ký **sau khi request đã hoàn tất** thì kết quả có được phát lại không? Nếu cả hai component rời đi trước khi HTTP trả về, request có bị hủy và lượt đăng ký tiếp theo có chạy lại nguồn không?

Những câu hỏi ấy phải được kiểm chứng bằng **test đếm lần đăng ký vào nguồn**, **test đếm teardown** và **test hành vi của subscriber đến muộn**. Chỉ nhìn log của hai consumer hoặc kết quả hiển thị cuối cùng thường không đủ để phát hiện request bị thực thi trùng.

Bài học thuộc chương **Chia sẻ và cache** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Ở đây, ta tập trung vào **số lần thực thi upstream**, **cache kết quả**, **người đăng ký đến muộn** và **vòng đời của nguồn khi không còn consumer**.

Sau bài học, bạn có thể:

- Phân biệt **một Observable object**, **một lần subscribe của consumer** và **một lượt thực thi nguồn**.
- Dùng **defer**, **tap** và **finalize** đúng vị trí để đếm **lượt bắt đầu upstream**, **notification** và **teardown**.
- Dự đoán khác biệt giữa **share()**, **shareReplay({ bufferSize: 1, refCount: true/false })** và **Subject/ReplaySubject**.
- Viết test cho subscriber đến **đồng thời**, **trễ khi nguồn đang chạy**, **sau complete**, **sau error**, và **sau khi refCount về 0**.
- Kiểm thử HTTP thực bằng **HttpTestingController**, phân biệt chia sẻ một request với tạo request mới.
- Chọn phạm vi cache phù hợp trong Angular, tránh lưu dữ liệu quá hạn hoặc giữ subscription sống ngoài vòng đời mong muốn.

## 1. Đếm đúng đối tượng: consumer, nguồn và request

Khi nhìn một luồng RxJS, có ít nhất ba số đếm độc lập:

| Số đếm | Ý nghĩa | Cách quan sát |
| --- | --- | --- |
| **Consumer subscriptions** | Bao nhiêu bên gọi subscribe vào Observable được cung cấp? | Đếm tại mỗi consumer hoặc ngay sau toán tử chia sẻ |
| **Upstream subscriptions** | Nguồn thực sự được subscribe bao nhiêu lần? | Đặt **defer** hoặc side effect tại chỗ tạo subscription nguồn |
| **Source teardowns** | Bao nhiêu subscription nguồn đã kết thúc (complete/error/unsubscribe)? | Đặt **finalize** **trước** share/shareReplay |
| **HTTP requests started** | Bao nhiêu request HTTP được tạo khi subscribe? | **HttpTestingController** hoặc telemetry ở tầng HTTP |
| **Delivered notifications** | Có bao nhiêu **next/error/complete** đến mỗi subscriber? | Observer riêng cho từng consumer |

**Đừng nhầm:** hai consumer cùng nhận cùng một dữ liệu **không chứng minh** rằng nguồn chỉ chạy một lần. Nếu source là **of('A')**, hai lần thực thi độc lập đều tạo ra 'A', nhìn từ UI không thể phân biệt.

### Cold Observable tạo công việc riêng cho từng subscription

~~~typescript
import { defer, of } from 'rxjs';

let sourceSubscriptions = 0;

const cold$ = defer(() => {
  sourceSubscriptions++;
  console.log('Nguồn bắt đầu lần:', sourceSubscriptions);
  return of('dữ liệu');
});

cold$.subscribe((value) => console.log('A:', value));
cold$.subscribe((value) => console.log('B:', value));

console.log('Số lượt thực thi nguồn:', sourceSubscriptions);

// Nguồn bắt đầu lần: 1
// A: dữ liệu
// Nguồn bắt đầu lần: 2
// B: dữ liệu
// Số lượt thực thi nguồn: 2
~~~

**defer** gọi factory **mỗi lần có subscription tới chính Observable defer đó**. Vì vậy, tăng biến trong defer là cách rõ nghĩa để đo **upstream subscription**.

Ngược lại, chỉ đặt **tap(() => counter++)** bên sau nguồn sẽ đếm **số next đi qua vị trí đó**, không nhất thiết bằng số subscription. Nếu một nguồn phát ba giá trị trong một subscription, tap theo next chạy ba lần.

### Sơ đồ trước và sau chia sẻ

~~~text
Không chia sẻ:
Component A ──subscribe──> HTTP cold ── Request #1
Component B ──subscribe──> HTTP cold ── Request #2

Chia sẻ cùng một instance Observable:
Component A ──subscribe──┐
                         ├── shareReplay ──subscribe──> HTTP cold ── Request #1
Component B ──subscribe──┘
~~~

Dòng thứ hai chỉ đúng khi **A và B dùng chung đúng một instance Observable đã chia sẻ**, và các subscription của họ rơi trong vòng đời nguồn/cache phù hợp. **Gọi lại một phương thức tạo mới shareReplay mỗi lần** có thể sinh hai instance khác nhau và lại tạo hai request.

## 2. Test cơ bản: share() làm một nguồn phục vụ nhiều consumer đang hoạt động

**share()** chuyển luồng nguồn thành một luồng multicast. Trong lúc có consumer cùng chia sẻ một lần kết nối upstream, các consumer nhận các **next mới sau khi họ đăng ký**, nhưng **share() mặc định không phát lại giá trị cũ** cho người đến muộn.

Ví dụ chủ động điều khiển nguồn bằng **Subject**:

~~~typescript
import { Subject, defer, finalize, share } from 'rxjs';

const upstreamEvents = new Subject<string>();

let starts = 0;
let stops = 0;

const source$ = defer(() => {
  starts++;
  return upstreamEvents.pipe(
    finalize(() => stops++),
  );
});

const shared$ = source$.pipe(share());

const a: string[] = [];
const b: string[] = [];

const subscriptionA = shared$.subscribe((value) => a.push(value));

upstreamEvents.next('trước khi B đến');

const subscriptionB = shared$.subscribe((value) => b.push(value));

upstreamEvents.next('sau khi B đến');

console.log(starts); // 1
console.log(a);      // ['trước khi B đến', 'sau khi B đến']
console.log(b);      // ['sau khi B đến']

subscriptionA.unsubscribe();
console.log(stops);  // 0: B vẫn là consumer

subscriptionB.unsubscribe();
console.log(stops);  // 1: không còn consumer, upstream được dọn
~~~

Tại sao **starts = 1**? Vì **source$** chỉ bị subscribe một lần trong lúc A và B cùng quan sát nguồn dùng chung. **share()** mặc định có hành vi ngắt nguồn khi không còn subscriber (**refCount về 0**).

**B không nhận 'trước khi B đến'** vì share mặc định dùng cơ chế multicast không giữ lịch sử next. Muốn B được phát lại giá trị gần nhất, cần một chiến lược replay/cache cụ thể.

## 3. Test shareReplay(1): người đến muộn nhận gì?

**shareReplay({ bufferSize: 1, refCount: true })** thường được dùng để multicast và giữ **một next gần nhất**. Phân biệt hai thời điểm đăng ký muộn:

1. **Đến sau một next nhưng trước complete**: subscriber mới nhận ngay giá trị mới nhất đã lưu (nếu có), rồi tiếp tục nhận các next kế tiếp.
2. **Đến sau complete thành công**: subscriber mới nhận giá trị cuối còn trong buffer (nếu có) và complete, thường không khởi chạy lại upstream từ một shareReplay đã hoàn tất và đang giữ cache.

~~~typescript
import { Subject, defer, shareReplay } from 'rxjs';

const sourceEvents = new Subject<number>();
let starts = 0;

const source$ = defer(() => {
  starts++;
  return sourceEvents.asObservable();
});

const cached$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

const a: number[] = [];
const b: number[] = [];
const c: number[] = [];

cached$.subscribe((value) => a.push(value));

sourceEvents.next(10);   // A nhận 10.
sourceEvents.next(20);   // A nhận 20.

cached$.subscribe((value) => b.push(value));
// B nhận ngay 20 từ buffer.

sourceEvents.next(30);   // Cả A và B nhận 30.
sourceEvents.complete(); // Cache hoàn tất thành công.

cached$.subscribe((value) => c.push(value));
// C đến sau complete, nhận ngay 30 rồi complete.

console.log(a);      // [10, 20, 30]
console.log(b);      // [20, 30]
console.log(c);      // [30]
console.log(starts); // 1
~~~

**Lưu ý:** Ví dụ kiểm tra replay đối với **cùng một biến cached$**. Nếu thay bằng một factory trả về Observable mới mỗi lần gọi, kết quả đếm nguồn sẽ khác.

### Không phải mọi nguồn đều có giá trị để replay

Nếu upstream complete mà **chưa từng phát next**, shareReplay không có giá trị lưu trong buffer. Người đến sau chỉ nhận complete, không tự nhận một giá trị mặc định.

Nếu upstream phát **next([])** rồi complete, mảng rỗng vẫn là **một next hợp lệ** và được replay. Đây là khác biệt quan trọng khi UI phân biệt **không có kết quả**, **danh sách rỗng hợp lệ** và **lỗi**.

## 4. share và shareReplay: hành vi mặc định sau complete/error

Khác biệt không chỉ nằm ở replay giá trị. **Reset chính sách kết nối** quyết định subscriber mới có tạo một lượt nguồn mới không.

| Tình huống | **share()** với cấu hình mặc định | **shareReplay({ bufferSize: 1, refCount: true })** |
| --- | --- | --- |
| Hai subscriber cùng lúc trước complete | Dùng chung một lượt nguồn | Dùng chung một lượt nguồn |
| B đến khi upstream đã phát giá trị nhưng chưa complete | B chỉ nhận giá trị từ sau thời điểm B đăng ký | B nhận ngay next mới nhất được lưu và các giá trị tiếp theo |
| B đến **sau complete thành công** | Mặc định reset sau complete; B có thể gây lượt nguồn mới | Giữ buffer và terminal complete; B nhận dữ liệu cache mà không chạy lại nguồn |
| B đến **sau error** | Mặc định reset sau error, có thể subscribe lại nguồn | Mặc định reset khi error, lượt đăng ký sau có thể chạy lại nguồn |
| Mọi consumer rời đi **trước complete** | Mặc định ngắt upstream | Với **refCount: true**, ngắt upstream và có thể khởi chạy lại ở lần sau |
| Buffer giá trị | Không lưu next cũ | Lưu tối đa **một** next theo cấu hình |

Bảng này mô tả hành vi thường dùng của **RxJS 7** và cùng một instance luồng đã chia sẻ. Các cấu hình **share** như **resetOnComplete/resetOnError/resetOnRefCountZero**, hoặc cấu hình cache khác, có thể thay đổi hành vi. Không nên kết luận một toán tử “luôn” replay hoặc “luôn” gọi lại nguồn mà không ghi rõ cấu hình và thời điểm đăng ký.

### Đếm nguồn sau complete

~~~typescript
import { defer, of, share, shareReplay } from 'rxjs';

let shareStarts = 0;
const shared$ = defer(() => {
  shareStarts++;
  return of('OK');
}).pipe(share());

shared$.subscribe();
shared$.subscribe();

console.log(shareStarts); // 2: nguồn đồng bộ đã complete sau lượt đầu.

let replayStarts = 0;
const replayed$ = defer(() => {
  replayStarts++;
  return of('OK');
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

replayed$.subscribe();
replayed$.subscribe();

console.log(replayStarts); // 1: replay kết quả complete thành công.
~~~

Mặc dù ví dụ đều gọi **subscribe** hai lần liên tiếp, **share()** không giảm số lượt nguồn trong trường hợp nguồn **of** complete đồng bộ trước khi consumer thứ hai đến. Vì vậy, một bài test đơn thuần “hai subscriber nhận cùng kết quả” dễ bỏ sót hành vi replay sau complete.

### Sau error không nên kỳ vọng cache lỗi mặc định

~~~typescript
import {
  defer,
  shareReplay,
  throwError,
} from 'rxjs';

let attempts = 0;

const unstable$ = defer(() => {
  attempts++;
  return throwError(() => new Error('Lỗi tạm thời'));
}).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

unstable$.subscribe({ error: () => undefined });
unstable$.subscribe({ error: () => undefined });

console.log(attempts); // 2: shareReplay mặc định reset sau error.
~~~

Tình huống này khác với một **ReplaySubject(1)** độc lập đã nhận **error**: ReplaySubject có thể phát lại các giá trị đã giữ và sau đó phát error cho subscriber tới muộn. **shareReplay** là toán tử nối tới nguồn với chính sách reset; không đồng nhất nó với một ReplaySubject dùng thủ công.

## 5. refCount: khi không còn consumer thì upstream có tiếp tục?

Cụm **refCount** nói tới số consumer đang đăng ký vào phần Observable dùng chung, không phải số HTTP request đã hoàn tất. Hai cấu hình phổ biến:

- **refCount: true**: khi số subscriber giảm về 0 **trước khi nguồn kết thúc**, ngắt kết nối upstream. Subscriber đến sau có thể tạo lượt nguồn mới; với HTTP chưa trả về, unsubscribe thường hủy request phía client.
- **refCount: false**: khi consumer cuối rời đi, kết nối upstream đã bắt đầu **không tự bị ngắt chỉ vì hết consumer**. Với nguồn hữu hạn, nó có thể tiếp tục đến complete và lưu kết quả cho người đến sau. Với nguồn **vô hạn**, đây có thể là rủi ro giữ tài nguyên lâu dài.

Đừng hiểu **refCount: true** là “cache tự hết hạn khi component cuối rời đi” trong mọi hoàn cảnh. **Sau khi nguồn đã complete thành công**, shareReplay vẫn có thể giữ lại kết quả cache và phát lại cho subscriber đến sau, ngay cả khi không có consumer đang hoạt động.

### Test ngắt upstream khi refCount về 0

~~~typescript
import {
  Observable,
  shareReplay,
} from 'rxjs';

let sourceStarts = 0;
let sourceTeardowns = 0;

const source$ = new Observable<number>(() => {
  sourceStarts++;

  // Nguồn minh họa chưa phát và chưa complete.
  return () => { sourceTeardowns++; };
});

const cached$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

const a = cached$.subscribe();
const b = cached$.subscribe();

console.log(sourceStarts);    // 1
console.log(sourceTeardowns); // 0

a.unsubscribe();
console.log(sourceTeardowns); // 0: B vẫn còn.

b.unsubscribe();
console.log(sourceTeardowns); // 1: không còn consumer.

const c = cached$.subscribe();
console.log(sourceStarts);    // 2: nguồn được subscribe lại.

c.unsubscribe();
console.log(sourceTeardowns); // 2
~~~

Trong đoạn này, **sourceStarts** đo đúng lượt đăng ký upstream; **sourceTeardowns** đo lượt teardown upstream. Không dùng **tap(next)** để thay cho số đếm này vì nguồn còn chưa phát bất kỳ next nào.

### Đối chiếu với refCount: false

~~~typescript
import { Observable, shareReplay } from 'rxjs';

let starts = 0;
let stops = 0;

const endless$ = new Observable<number>(() => {
  starts++;
  return () => { stops++; };
});

const shared$ = endless$.pipe(
  shareReplay({ bufferSize: 1, refCount: false }),
);

const subscription = shared$.subscribe();
subscription.unsubscribe();

console.log(starts); // 1
console.log(stops);  // 0: upstream vẫn đang giữ kết nối.
~~~

Mẫu này **cố ý minh họa rủi ro** và không nên sao chép cho nguồn vô hạn trong production mà không có cơ chế kết thúc/reset riêng. Nếu component là owner đúng của nguồn, chọn cấu hình cho phép dọn upstream theo vòng đời. Nếu nguồn là singleton cấp ứng dụng, việc giữ kết nối có thể là chủ đích nhưng phải có chính sách dừng theo phiên đăng nhập hoặc injector.


## 6. Test số lần gọi nguồn: đếm ở đúng phía của shareReplay

Khi viết test, chọn rõ **điểm đo**. Đặt bộ đếm **trước** shareReplay nếu muốn biết nguồn đã được subscribe bao nhiêu lần. Đặt sau shareReplay nếu muốn đếm giá trị đi tới từng subscription của consumer. Hai chỉ số không tương đương.

~~~typescript
import {
  defer,
  finalize,
  of,
  shareReplay,
  tap,
} from 'rxjs';

let sourceStarts = 0;
let sourceNexts = 0;
let sourceFinalizes = 0;
let deliveredNexts = 0;

const source$ = defer(() => {
  sourceStarts++;

  return of('A', 'B').pipe(
    tap(() => sourceNexts++),
    finalize(() => sourceFinalizes++),
  );
});

const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
  tap(() => deliveredNexts++),
);

shared$.subscribe(); // Nguồn phát A, B rồi complete.
shared$.subscribe(); // Subscriber muộn nhận B từ buffer.

console.log({
  sourceStarts,    // 1
  sourceNexts,     // 2
  sourceFinalizes, // 1
  deliveredNexts,  // 3: A, B đến người thứ nhất; B đến người thứ hai.
});
~~~

Điều được kiểm chứng:

- **sourceStarts = 1**: upstream chỉ được subscribe một lần.
- **sourceNexts = 2**: upstream đã phát hai giá trị thực tế.
- **sourceFinalizes = 1**: lần thực thi upstream đã kết thúc một lần.
- **deliveredNexts = 3**: consumer thứ hai nhận một giá trị được **replay**, dù upstream không phát thêm.

**finalize không tự cho biết kết thúc do success, error hay unsubscribe**. Nếu cần phân loại, quan sát terminal notification hoặc tín hiệu hủy theo một hợp đồng riêng. Không gán **sourceFinalizes = số request thành công**.

### Một hàm có shareReplay không có nghĩa một cache dùng chung

Đây là lỗi rất thường gặp trong Angular service:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

type Product = { id: number; title: string };

@Injectable({ providedIn: 'root' })
export class WrongCacheService {
  private readonly http = inject(HttpClient);

  loadProducts() {
    return this.http.get<Product[]>('/api/products').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
  }
}
~~~

Nếu A gọi **loadProducts()** và B cũng gọi **loadProducts()**, mỗi lời gọi tạo **một Observable mới và một shareReplay mới**. Hai Observable đó **không chia sẻ cache**, nên hai lần subscribe có thể tạo hai HTTP request.

Nếu dữ liệu không phụ thuộc tham số và muốn một cache trong vòng đời service, có thể dùng **một property được tạo một lần**:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

export type Product = { id: number; title: string };

@Injectable({ providedIn: 'root' })
export class ProductsCacheService {
  private readonly http = inject(HttpClient);

  readonly products$ = this.http
    .get<readonly Product[]>('/api/products')
    .pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
}
~~~

A và B phải đăng ký **cùng property products$ của cùng service instance**. Nếu service được khai báo lại trong **providers** của mỗi component, mỗi component có instance riêng; điều này có thể đúng nếu bạn muốn cache riêng theo màn hình.

**Không mặc định mọi dữ liệu đều nên cache mãi:** danh sách sản phẩm có thể thay đổi; nếu service root sống lâu, property này có thể phát lại dữ liệu cũ cho những trang tới sau. Thiết kế cache phải có điều kiện làm mới/loại bỏ rõ ràng.

## 7. Test subscriber đến muộn ở ba thời điểm

Một bộ kiểm thử hữu ích không chỉ có “hai subscriber cùng subscribe ngay lập tức”. Nó phải phân biệt:

- **A đăng ký trước khi nguồn phát giá trị đầu tiên**.
- **B đăng ký sau khi đã có next nhưng nguồn chưa complete**.
- **C đăng ký sau khi nguồn complete thành công**.

### Jasmine test với nguồn điều khiển thủ công

~~~typescript
import {
  Subject,
  defer,
  shareReplay,
} from 'rxjs';

describe('shareReplay: subscriber tới muộn', () => {
  it('replay giá trị gần nhất mà không gọi lại nguồn', () => {
    const subject = new Subject<number>();
    let upstreamSubscriptions = 0;

    const source$ = defer(() => {
      upstreamSubscriptions++;
      return subject.asObservable();
    });

    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    const first: number[] = [];
    const during: number[] = [];
    const after: number[] = [];

    let afterComplete = false;

    shared$.subscribe((value) => first.push(value));
    expect(upstreamSubscriptions).toBe(1);

    subject.next(1);
    subject.next(2);

    // Subscriber đến khi upstream đang chạy.
    shared$.subscribe((value) => during.push(value));
    expect(during).toEqual([2]);
    expect(upstreamSubscriptions).toBe(1);

    subject.next(3);
    subject.complete();

    // Subscriber đến sau complete thành công.
    shared$.subscribe({
      next: (value) => after.push(value),
      complete: () => { afterComplete = true; },
    });

    expect(first).toEqual([1, 2, 3]);
    expect(during).toEqual([2, 3]);
    expect(after).toEqual([3]);
    expect(afterComplete).toBeTrue();
    expect(upstreamSubscriptions).toBe(1);
  });
});
~~~

Bài test này kiểm chứng đồng thời cả **giá trị được replay** và **không tạo thêm lượt upstream**. Nếu chỉ kiểm tra **after = [3]** mà không kiểm tra **upstreamSubscriptions**, một nguồn mới cũng có thể vô tình trả ra 3 và khiến test sai mục đích vẫn đỗ.

### Test late subscriber với share() thông thường

~~~typescript
import { Subject, share } from 'rxjs';

it('share không phát lại giá trị trước lúc đăng ký', () => {
  const source = new Subject<string>();
  const shared = source.pipe(share());

  const a: string[] = [];
  const b: string[] = [];

  shared.subscribe((value) => a.push(value));
  source.next('sớm');

  shared.subscribe((value) => b.push(value));
  source.next('muộn');

  expect(a).toEqual(['sớm', 'muộn']);
  expect(b).toEqual(['muộn']);

  source.complete();
});
~~~

Đừng dùng **source.complete()** trước khi B đăng ký nếu mục tiêu là kiểm tra **late subscriber trong lúc cùng một upstream đang hoạt động**. Sau complete, **share mặc định reset** và hành vi có thể là một lượt kết nối mới; đây là **ca kiểm thử riêng**.

## 8. Marble test: phát lại đúng thời điểm và chỉ một upstream subscription

**TestScheduler** của RxJS cho phép mô tả thời điểm subscribe và phát thông báo bằng thời gian ảo. Đặc biệt, **expectSubscriptions** kiểm tra **nguồn chỉ được subscribe một lần**, thay vì suy luận qua nội dung kết quả.

Ví dụ:

~~~typescript
import { shareReplay } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('shareReplay theo thời gian ảo', () => {
  it('chia sẻ một lượt upstream cho sớm, muộn và sau complete', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
      const source$ = cold('---a---b---|');

      const shared$ = source$.pipe(
        shareReplay({ bufferSize: 1, refCount: true }),
      );

      // A subscribe ở frame 0.
      expectObservable(shared$).toBe('---a---b---|');

      // B subscribe ở frame 5, sau a (frame 3), trước b (frame 7).
      // B nhận a từ buffer ngay ở frame 5.
      expectObservable(shared$, '-----^').toBe('-----a-b---|');

      // C subscribe ở frame 13, sau complete (frame 11).
      // C nhận b và complete ngay cùng frame 13.
      expectObservable(shared$, '-------------^').toBe(
        '-------------(b|)',
      );

      // Nguồn cold chỉ có một lượt subscription: frame 0..11.
      expectSubscriptions(source$.subscriptions).toBe('^----------!');
    });
  });
});
~~~

Trong marble:

- **'---a---b---|'**: a ở frame 3, b ở frame 7, complete ở frame 11.
- **'-----^'**: subscriber B bắt đầu ở frame 5; b chưa đến nhưng a đang trong buffer.
- **'-------------^'**: subscriber C bắt đầu sau khi nguồn đã complete; không kích hoạt lượt nguồn thứ hai.
- **'-------------(b|)'**: b và complete được quan sát cùng thời điểm vì đây là giá trị replay từ nguồn đã kết thúc.
- **expectSubscriptions(source$.subscriptions)** xác nhận chính xác upstream chỉ được kết nối một lần.

Nếu chỉ dùng **expectObservable(shared$)** cho A và B mà không kiểm tra upstream subscriptions, bài test có thể không phát hiện một cơ chế chia sẻ bị hỏng nhưng vô tình phát cùng giá trị.

### Kiểm thử source không complete

Một nguồn **NEVER** hoặc interval vô hạn không bao giờ cho người đăng ký “sau complete”. Chọn **khoảng đăng ký/unsubscribe** rõ ràng để kiểm tra rằng khi không còn consumer và **refCount: true**, source được teardown. Không chờ test vô hạn chạy thật; dùng marble subscription hoặc Subject được điều khiển.

## 9. Test vòng đời refCount: một consumer rời đi, consumer cuối rời đi

Một ca quan trọng là **A rời đi trước, B vẫn ở lại**. Nếu upstream bị hủy ngay lúc A rời, cơ chế sharing sai: nó đã ràng buộc nguồn với một consumer thay vì với tập consumer còn sống.

~~~typescript
import { Observable, finalize, shareReplay } from 'rxjs';

describe('refCount', () => {
  it('chỉ hủy upstream khi consumer cuối rời trước complete', () => {
    let starts = 0;
    let teardowns = 0;

    const source$ = new Observable<number>(() => {
      starts++;
      return () => { teardowns++; };
    }).pipe(
      finalize(() => {
        // Đây là finalize phía upstream, không chạy cho từng consumer.
      }),
    );

    const shared$ = source$.pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    const a = shared$.subscribe();
    const b = shared$.subscribe();

    expect(starts).toBe(1);
    expect(teardowns).toBe(0);

    a.unsubscribe();
    expect(teardowns).toBe(0); // B vẫn còn.

    b.unsubscribe();
    expect(teardowns).toBe(1);

    const c = shared$.subscribe();
    expect(starts).toBe(2); // Cache chưa complete nên reconnect.
    c.unsubscribe();
    expect(teardowns).toBe(2);
  });
});
~~~

Bộ test này không cần timer thật; teardown của nguồn do **unsubscribe** được gọi đồng bộ. Nếu ứng dụng sử dụng scheduler hoặc nguồn bất đồng bộ với cleanup khác, vẫn kiểm thử cùng bất biến: **một upstream cho nhiều consumer**, và chỉ dọn khi **owner cuối** không còn cần nguồn.

### Test refCount false không tự ngắt

~~~typescript
import { Observable, shareReplay } from 'rxjs';

it('refCount false giữ upstream khi subscriber cuối rời', () => {
  let starts = 0;
  let teardowns = 0;

  const source$ = new Observable<void>(() => {
    starts++;
    return () => { teardowns++; };
  });

  const shared$ = source$.pipe(
    shareReplay({ bufferSize: 1, refCount: false }),
  );

  const subscription = shared$.subscribe();
  subscription.unsubscribe();

  expect(starts).toBe(1);
  expect(teardowns).toBe(0); // Nguồn vẫn sống.
});
~~~

**Đây là test minh họa hành vi, không phải mẫu khuyến nghị cho nguồn vô hạn.** Không nên duy trì một subscription upstream không thể giải phóng chỉ để kiểm chứng. Với production, xác định cách kết thúc nguồn và giải phóng service/cache.

## 10. Test error, empty và hoàn tất đồng bộ

Ba tình huống thường lộ ra bug mà test “happy path HTTP trả dữ liệu” không phát hiện.

### 10.1. Source error và lượt subscribe tiếp theo

~~~typescript
import { defer, shareReplay, throwError } from 'rxjs';

it('shareReplay mặc định reset sau error', () => {
  let attempts = 0;

  const shared$ = defer(() => {
    attempts++;
    return throwError(() => new Error('Tạm lỗi'));
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const errors: string[] = [];

  shared$.subscribe({
    error: (error: Error) => errors.push(error.message),
  });
  shared$.subscribe({
    error: (error: Error) => errors.push(error.message),
  });

  expect(errors).toEqual(['Tạm lỗi', 'Tạm lỗi']);
  expect(attempts).toBe(2);
});
~~~

**Điểm kiểm chứng:** lỗi không được giữ mãi như một cache thành công. Nếu nghiệp vụ muốn tránh retry liên tục khi API đang lỗi, phải thiết kế **backoff**, **circuit breaker** hoặc chính sách cache trạng thái lỗi; không mặc định shareReplay sẽ chặn các lượt thử sau error.

### 10.2. Complete rỗng

~~~typescript
import { EMPTY, shareReplay } from 'rxjs';

it('complete rỗng không tự tạo dữ liệu để replay', () => {
  const shared$ = EMPTY.pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  const next = jasmine.createSpy('next');
  const complete = jasmine.createSpy('complete');

  shared$.subscribe({ next, complete });
  shared$.subscribe({ next, complete });

  expect(next).not.toHaveBeenCalled();
  expect(complete).toHaveBeenCalledTimes(2);
});
~~~

Nếu UI cần “danh sách rỗng nhưng hợp lệ”, hãy để API/stream phát **[]** như một next. Nếu stream complete rỗng, Angular template dùng **async** có thể không nhận giá trị hữu ích và cần có trạng thái kết thúc riêng, thay vì để spinner tồn tại vô hạn.

### 10.3. Nguồn đồng bộ complete trước consumer thứ hai

~~~typescript
import { defer, of, share, shareReplay } from 'rxjs';

it('phân biệt share reset và shareReplay cache sau complete', () => {
  let plain = 0;
  const plain$ = defer(() => {
    plain++;
    return of(42);
  }).pipe(share());

  plain$.subscribe();
  plain$.subscribe();

  let cached = 0;
  const cached$ = defer(() => {
    cached++;
    return of(42);
  }).pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  cached$.subscribe();
  cached$.subscribe();

  expect(plain).toBe(2);
  expect(cached).toBe(1);
});
~~~

Test này xác nhận rằng **một lần subscribe ở sau complete** khác với **hai subscription đồng thời khi nguồn chưa hoàn tất**. Đừng dùng một ví dụ đồng bộ duy nhất để khẳng định share() không thể chia sẻ nguồn; nó vẫn chia sẻ nếu có các consumer cùng sống trong một lượt upstream.


## 11. Angular HttpClient: kiểm thử một HTTP cho nhiều consumer

RxJS test bằng **defer** giúp kiểm tra ngữ nghĩa toán tử. Tuy nhiên, ứng dụng Angular còn cần kiểm chứng **số request HTTP thực** với **HttpTestingController**, nhất là khi một service được dùng trong nhiều component.

Giả định API **GET /api/products** trả danh sách sản phẩm và ứng dụng đã cấu hình HttpClient. Service tạo đúng **một instance Observable được chia sẻ**:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

export type Product = {
  id: number;
  name: string;
};

@Injectable({ providedIn: 'root' })
export class ProductsCacheService {
  private readonly http = inject(HttpClient);

  readonly products$ = this.http.get<readonly Product[]>('/api/products').pipe(
    shareReplay({
      bufferSize: 1,
      refCount: true,
    }),
  );
}
~~~

Ở đây, việc khai báo **products$** như một property giúp mỗi service instance giữ **một Observable đã cấu hình shareReplay**. Hai consumer lấy **cùng instance ProductsCacheService** và subscribe **cùng products$** mới có thể chia sẻ request.

### Test A: hai consumer cùng chờ, chỉ một HTTP request

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  ProductsCacheService,
} from './products-cache.service';
import type { Product } from './products-cache.service';

describe('ProductsCacheService', () => {
  let service: ProductsCacheService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ProductsCacheService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    service = TestBed.inject(ProductsCacheService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('chia sẻ một HTTP và replay cho consumer đến sau complete', () => {
    const a: (readonly Product[])[] = [];
    const b: (readonly Product[])[] = [];
    const c: (readonly Product[])[] = [];

    // A và B cùng đợi trước khi HTTP trả kết quả.
    service.products$.subscribe((items) => a.push(items));
    service.products$.subscribe((items) => b.push(items));

    // expectOne sẽ báo lỗi nếu có 0 hoặc nhiều hơn 1 request khớp.
    const request = http.expectOne('/api/products');
    expect(request.request.method).toBe('GET');

    request.flush([
      { id: 1, name: 'Angular' },
      { id: 2, name: 'RxJS' },
    ]);

    expect(a.length).toBe(1);
    expect(b.length).toBe(1);
    expect(a[0]).toEqual(b[0]);

    // C subscribe sau khi HttpClient đã complete.
    service.products$.subscribe((items) => c.push(items));

    expect(c).toEqual([
      [
        { id: 1, name: 'Angular' },
        { id: 2, name: 'RxJS' },
      ],
    ]);

    // C không tạo request HTTP mới.
    http.expectNone('/api/products');
  });
});
~~~

Vì **HttpClient.get** ở chế độ nhận body thông thường thường phát body rồi complete, **shareReplay** giữ kết quả thành công cho người đăng ký sau. Test chứng minh:

- **A và B** nhận một kết quả từ **một HTTP request**.
- **C** đến sau complete vẫn nhận được kết quả đã cache.
- **Không có request mới** khi C đăng ký.

Không cần đợi thời gian thật; **request.flush** điều khiển phản hồi ngay trong test.

### Test B: một người rời đi không hủy request của người còn lại

Với cùng cấu hình service trong test:

~~~typescript
it('chỉ hủy HTTP khi consumer cuối rời trước response', () => {
  const a = service.products$.subscribe();
  const b = service.products$.subscribe();

  const firstRequest = http.expectOne('/api/products');

  a.unsubscribe();
  expect(firstRequest.cancelled).toBeFalse();

  b.unsubscribe();
  expect(firstRequest.cancelled).toBeTrue();

  // Chưa có complete thành công; refCount về 0 làm ngắt nguồn.
  // Consumer tới sau phải bắt đầu một request mới.
  const c = service.products$.subscribe();

  const secondRequest = http.expectOne('/api/products');
  expect(secondRequest).not.toBe(firstRequest);

  secondRequest.flush([{ id: 3, name: 'Signals' }]);
  c.unsubscribe();

  http.expectNone('/api/products');
});
~~~

**cancelled = true** ở đây là cờ của HTTP testing backend cho biết request đã bị hủy đăng ký ở phía client. Nó không chứng minh server thực tế đã hoàn tác hoặc chưa xử lý request.

### Test C: HTTP lỗi không biến thành cache thành công

~~~typescript
it('có thể subscribe lại nguồn sau HTTP error', () => {
  const receivedErrors: unknown[] = [];

  service.products$.subscribe({
    error: (error) => receivedErrors.push(error),
  });

  const failedRequest = http.expectOne('/api/products');
  failedRequest.flush(
    { message: 'Tạm thời không khả dụng' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(receivedErrors.length).toBe(1);

  // shareReplay mặc định reset sau error.
  service.products$.subscribe({
    next: () => undefined,
    error: () => undefined,
  });

  const retryRequest = http.expectOne('/api/products');
  retryRequest.flush([{ id: 4, name: 'NgRx' }]);

  http.expectNone('/api/products');
});
~~~

Đây là hai subscription độc lập, **không phải tự động retry do một subscriber**. Trong thực tế cần chọn chính sách retry/backoff, tránh mỗi consumer sau lỗi lập tức tạo thêm request liên tục.

### Test D: đăng ký muộn nhưng request chưa trả về

Đối với **HttpClient.get<T>()** nhận body thông thường, request thường chỉ phát một body ngay trước khi complete. Do đó, subscriber thứ hai đến muộn **trước khi body trả về** thường chưa có giá trị cache để replay, nhưng vẫn được chia sẻ **cùng request**.

~~~typescript
it('consumer đến trước response vẫn chia sẻ request đang chạy', () => {
  const a: Product[][] = [];
  const b: Product[][] = [];

  service.products$.subscribe((items) => a.push([...items]));

  const request = http.expectOne('/api/products');

  // B tới sau A, nhưng request chưa trả body.
  service.products$.subscribe((items) => b.push([...items]));

  expect(a).toEqual([]);
  expect(b).toEqual([]);
  http.expectNone('/api/products');

  request.flush([{ id: 5, name: 'Testing' }]);

  expect(a).toEqual([[{ id: 5, name: 'Testing' }]]);
  expect(b).toEqual([[{ id: 5, name: 'Testing' }]]);
});
~~~

Ngược lại, với nguồn **polling**, **WebSocket** hoặc **progress stream** phát nhiều next trước complete, subscriber đến muộn có thể nhận **giá trị mới nhất trong buffer** ngay. Vì thế phải chọn ca test phù hợp với **hợp đồng phát giá trị thật** của nguồn.

## 12. Chia sẻ trong Angular: component, Signal, AsyncPipe và owner

Trong Angular, một Observable chia sẻ không có nghĩa tất cả component dùng chung state nếu chúng được tạo bởi **các instance service khác nhau**.

~~~typescript
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ProductsCacheService } from './products-cache.service';

@Component({
  standalone: true,
  selector: 'app-product-count',
  imports: [AsyncPipe],
  templateUrl: './product-count.html',
})
export class ProductCountComponent {
  readonly cache = inject(ProductsCacheService);
}
~~~

~~~html
@if (cache.products$ | async; as items) {
  <p>Số sản phẩm: {{ items.length }}</p>
}
~~~

Hai component sử dụng **ProductsCacheService** từ injector root sẽ cùng tham chiếu property **products$** của một service instance, miễn không bị override provider ở phạm vi thấp hơn. **AsyncPipe** tự đăng ký và dọn consumer subscription theo vòng đời view.

Nếu viết **providers: [ProductsCacheService]** trong từng component, mỗi component có service mới, vì vậy cache bị tách riêng và request có thể được gọi hai lần. Đó không phải lỗi của shareReplay mà là **phạm vi dependency injection**.

### Liên hệ toSignal và việc subscribe hai lần

~~~typescript
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ProductsCacheService } from './products-cache.service';

@Component({
  standalone: true,
  selector: 'app-product-signal',
  templateUrl: './product-signal.html',
})
export class ProductSignalComponent {
  private readonly cache = inject(ProductsCacheService);

  readonly products = toSignal(this.cache.products$);
}
~~~

~~~html
@if (products(); as items) {
  <p>Đã có {{ items.length }} sản phẩm.</p>
} @else {
  <p>Đang tải sản phẩm...</p>
}
~~~

**toSignal** tạo subscription khi được gọi; nếu dùng mặc định trong injection context, Angular dọn subscription theo vòng đời owner tương ứng. Nó không tự bảo đảm upstream chỉ chạy một lần: **shareReplay của cùng Observable instance** mới là cơ chế chia sẻ. Nếu một component vừa gọi **toSignal** vừa tự **subscribe** vào một Observable **không chia sẻ**, đó có thể là hai lượt HTTP.

Tương tự, nhiều **AsyncPipe** trên cùng một cold Observable *chưa chia sẻ* có thể tạo nhiều subscription và nhiều request. Có thể giải quyết bằng cách giữ một kết quả từ một AsyncPipe trong template hoặc chia sẻ nguồn ở service/store theo đúng ngữ nghĩa và scope.

### Signals/NgRx là state cache khác với RxJS replay buffer

**Signal** giữ giá trị hiện thời cho Angular đọc đồng bộ; **NgRx Store** lưu state và quản lý chuyển đổi trạng thái qua action/reducer. Trong một màn hình lớn, store có thể giữ dữ liệu cùng **loading/success/error/staleAt**, và effect dùng RxJS để hủy/điều phối HTTP.

**shareReplay** chỉ là một cơ chế replay giá trị/terminal notification của Observable. Nó **không tự quản lý** cache key, TTL, quyền truy cập, version dữ liệu hoặc chính sách refresh. Nếu ứng dụng cần những quy tắc đó, hãy xây dựng một resource store hoặc cache layer rõ ràng thay vì dựa duy nhất vào buffer một phần tử.


## 13. Cache key và làm mới: tránh lấy đúng dữ liệu của sai ngữ cảnh

Một phương thức **getProduct(id)** không thể dùng chung **một cache global** không phân biệt ID:

~~~typescript
// Không đúng nếu người dùng cần nhiều sản phẩm khác ID.
readonly product$ = this.http.get<Product>('/api/products/1').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
~~~

Property này chỉ cache dữ liệu của sản phẩm 1. Nếu UI chuyển sang sản phẩm 2 nhưng tiếp tục đọc nó, lỗi là **cache key không phù hợp**. Nếu cần cache theo ID, có thể dùng một **Map<string, Observable<Product>>** được quản lý có giới hạn.

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

export type Product = { id: string; name: string };

@Injectable({ providedIn: 'root' })
export class ProductByIdCache {
  private readonly http = inject(HttpClient);

  private readonly cache = new Map<string, Observable<Product>>();

  getById(id: string): Observable<Product> {
    const existing = this.cache.get(id);
    if (existing) return existing;

    const created$ = this.http.get<Product>(
      '/api/products/' + encodeURIComponent(id),
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    this.cache.set(id, created$);
    return created$;
  }

  invalidate(id: string): void {
    this.cache.delete(id);
  }

  clear(): void {
    this.cache.clear();
  }
}
~~~

Đây là **mẫu tối giản** để thấy rằng cache key phải rõ ràng. Nó chưa có đầy đủ TTL, giới hạn số entry, ngăn kết quả cũ cho người dùng khác, xử lý lỗi bằng xóa entry, hoặc chính sách hủy request cũ đang có consumer. **Xóa entry khỏi Map không tự hủy những subscription đã nhận Observable cũ**.

Khi người dùng chuyển tài khoản hoặc logout, dữ liệu mang tính cá nhân **không nên tiếp tục được replay** từ cache thuộc phiên trước. Key có thể cần bao gồm phạm vi người dùng/tenant, và cache cần được xóa hoặc tái tạo khi phiên thay đổi.

### windowTime không tương đương cache TTL làm mới dữ liệu

~~~typescript
shareReplay({
  bufferSize: 1,
  windowTime: 60_000,
  refCount: true,
});
~~~

**windowTime** giới hạn thời gian một giá trị còn đủ điều kiện được **replay** trong buffer. Nó **không tự gọi API lại** khi 60 giây trôi qua, và cũng không nhất thiết ngắt cache/Observable đã complete thành công. Subscriber đến quá muộn có thể chỉ thấy complete mà **không nhận dữ liệu** nếu giá trị đã hết cửa sổ replay.

Nếu yêu cầu nghiệp vụ là **“quá 60 giây thì tải lại”**, cần có cơ chế kiểm tra thời gian hiệu lực, tạo Observable mới hoặc phát trigger refresh — không chỉ thêm windowTime rồi giả định nguồn sẽ tự reload.

## 14. Làm mới theo trigger: một luồng chia sẻ với trạng thái rõ nghĩa

Khi nhiều component muốn chia sẻ một danh sách nhưng cũng cần **refresh**, một lựa chọn là biến hành động refresh thành luồng sự kiện. Bản thân stream nguồn nên chứa trạng thái **loading/success/error** thay vì chỉ lưu mảng:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Subject,
  catchError,
  map,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

type Product = { id: number; name: string };

type CatalogState =
  | { status: 'loading' }
  | { status: 'success'; data: readonly Product[] }
  | { status: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class RefreshableCatalog {
  private readonly http = inject(HttpClient);
  private readonly refreshRequests = new Subject<void>();

  readonly state$ = this.refreshRequests.pipe(
    startWith(undefined),
    switchMap(() =>
      this.http.get<readonly Product[]>('/api/products').pipe(
        map((data): CatalogState => ({ status: 'success', data })),
        catchError(() =>
          of<CatalogState>({
            status: 'error',
            message: 'Không thể tải danh mục.',
          }),
        ),
        startWith({ status: 'loading' } as CatalogState),
      ),
    ),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  refresh(): void {
    this.refreshRequests.next();
  }
}
~~~

Ở đây:

1. Consumer đầu tiên subscribe **state$** thì nguồn được kết nối; **startWith** khởi phát lượt tải đầu.
2. Các consumer khác nhận **cùng state hiện hành**, không tạo request mới khi cùng dùng một service instance.
3. Khi gọi **refresh()** trong lúc có consumer, **switchMap** hủy request trước (nếu còn chạy) rồi phát loading và khởi tạo HTTP mới.
4. Lỗi HTTP được xử lý **bên trong inner**, thành state error; outer refresh trigger vẫn sống để có thể thử lại.
5. Vì outer stream **không complete** khi một HTTP complete, với **refCount: true**, nếu tất cả consumer unsubscribe, upstream được dọn và lần subscribe mới sẽ kết nối lại rồi thực hiện lượt tải ban đầu.

Mẫu này chủ đích có **vòng đời cache theo tập consumer đang sống**, khác với một property **HttpClient.get().pipe(shareReplay(...))** đã complete và lưu thành công. Nếu yêu cầu giữ cache cả khi không còn consumer, cân nhắc state store cấp ứng dụng và chính sách expire/invalidate rõ ràng.

Nếu **refresh()** được gọi khi chưa có consumer và nguồn chưa được subscribe, trigger từ **Subject** có thể không được giữ lại. Lượt subscribe đầu sau đó vẫn kích hoạt tải ban đầu qua **startWith**, nhưng những sự kiện refresh trước đó không được xếp hàng. Điều này phù hợp với nhiều giao diện; nếu nghiệp vụ cần lưu ý định refresh khi không có consumer, phải thiết kế cơ chế lưu trạng thái/queue riêng.

### Test trạng thái và số HTTP sau refresh

Đoạn dưới là **phần thân một test minh họa** đã cấu hình TestBed với **RefreshableCatalog** và **HttpTestingController**:

~~~typescript
const states: CatalogState[] = [];
const subscriptionA = service.state$.subscribe((state) => states.push(state));
const subscriptionB = service.state$.subscribe();

// A và B chỉ cùng tạo một yêu cầu đầu tiên.
const initial = http.expectOne('/api/products');
expect(states.map((state) => state.status)).toEqual(['loading']);

initial.flush([{ id: 1, name: 'Angular' }]);
expect(states.map((state) => state.status)).toEqual([
  'loading',
  'success',
]);

service.refresh();
const refreshed = http.expectOne('/api/products');
expect(states.map((state) => state.status)).toEqual([
  'loading',
  'success',
  'loading',
]);

refreshed.flush([{ id: 2, name: 'RxJS' }]);
expect(states.map((state) => state.status)).toEqual([
  'loading',
  'success',
  'loading',
  'success',
]);

http.expectNone('/api/products');

subscriptionA.unsubscribe();
subscriptionB.unsubscribe();
~~~

Ở đây **CatalogState**, **service** và **http** cần được lấy từ code/test setup tương ứng; đoạn này không phải bài test độc lập. Với refresh khi request trước chưa trả response, hãy xác nhận **request cũ có cancelled = true** và chỉ response mới cập nhật state.

## 15. Bẫy khi kiểm thử: test có thể đỗ nhưng giả thiết chia sẻ sai

| Mẫu test yếu | Vì sao không đủ? | Bất biến cần thêm |
| --- | --- | --- |
| Chỉ kiểm tra A và B đều nhận mảng như nhau | Hai HTTP riêng vẫn có thể trả cùng dữ liệu | Kiểm tra **expectOne** hoặc đếm **upstream starts = 1** |
| Chỉ kiểm tra subscribe sau complete vẫn có giá trị | Một lượt nguồn mới cũng có thể trả cùng giá trị | Kiểm tra **không có subscribe/request mới** |
| Chỉ kiểm tra số lần callback **tap(next)** | Một nguồn phát nhiều next và replay tạo nhiều delivery | Đếm upstream subscribe bằng **defer** |
| Đặt **finalize** sau shareReplay và kết luận nguồn dừng | Finalize sau shareReplay là theo consumer | Đặt finalizer **trước shareReplay** để đo teardown upstream |
| Test hai subscribe nhưng nguồn **of** complete đồng bộ | share() mặc định reset và có thể chạy nguồn hai lần | Kiểm tra đúng trường hợp **đang chạy** và **sau complete** |
| Kiểm tra refCount true chỉ với một consumer | Không chứng minh source vẫn sống khi consumer A rời nhưng B còn | Test **A rời trước**, **B rời sau** |
| Không test error | Cache nguồn lỗi có thể bị hiểu thành cache thành công | Test lượt đăng ký mới sau error |
| Không test complete rỗng | UI có thể kẹt ở loading | Test complete không next và giá trị [] hợp lệ |
| Test shareReplay bằng hai service instance | Hai instance không có cache chung | Kiểm tra **scope của service** |
| Kỳ vọng windowTime làm HTTP tự refetch | windowTime chỉ giới hạn replay | Test cache hết hạn và cơ chế reload riêng |
| Quên hủy test subscription nguồn vô hạn | Test để lại timer/listener hoặc upstream hoạt động | Dọn subscription và kiểm tra teardown |

### Đếm đúng lượt HTTP, không chỉ số emission

Với HttpClient GET nhận body, một subscription nguồn thường tương ứng một lượt HTTP request được tạo. Nhưng với một Observable chứa **retry**, **repeat** hoặc **switchMap** tới nhiều HTTP, một subscription **toàn chuỗi** có thể tạo **nhiều request**.

Ví dụ:

~~~typescript
const source$ = http.get('/api/products').pipe(
  retry({ count: 2 }),
);

const shared$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
~~~

Nếu request lần một lỗi và retry phát sinh lần hai, **upstream subscription vào Observable có retry** vẫn là một chuỗi tiêu thụ logic, nhưng số **HTTP attempts** đã lớn hơn một. Vì vậy, test chi phí network phải đếm **request thực tế ở tầng HttpTestingController/interceptor**, không chỉ đếm subscription tại phần ngoài của retry.

Một source cache dùng chung giúp tránh **duplicate subscribers**; nó không mặc định loại bỏ mọi repeat/retry nằm bên trong nguồn.

## 16. Bài tập tình huống

### Bài tập A — Ba thời điểm đến của consumer

Một luồng nguồn phát **next(5)** tại 100 ms, **next(8)** tại 200 ms và **complete** tại 300 ms. Một instance **shareReplay({ bufferSize: 1, refCount: true })** được tạo trước khi có consumer:

- A subscribe tại 0 ms.
- B subscribe tại 150 ms.
- C subscribe tại 350 ms.

**Yêu cầu:** Ghi các giá trị A, B và C nhận, thời điểm nhận và số lượt upstream được subscribe. Giả định không ai unsubscribe trước complete và nguồn phát đúng dữ kiện.

**Tự đối chiếu:** A nhận 5 tại 100 ms, 8 tại 200 ms rồi complete tại 300 ms. B nhận 5 ngay khi subscribe tại 150 ms, sau đó nhận 8 tại 200 ms và complete tại 300 ms. C nhận 8 và complete ngay khi subscribe tại 350 ms. **Số lượt upstream = 1** nhờ cùng một instance shareReplay đã complete thành công.

### Bài tập B — Hai subscriber hủy lần lượt

Nguồn chưa complete. A và B cùng subscribe vào **shareReplay({ bufferSize: 1, refCount: true })**. A unsubscribe tại 100 ms; B unsubscribe tại 200 ms; D subscribe tại 250 ms.

**Yêu cầu:** Khi nào upstream bị teardown? Khi D đến thì nguồn cũ có được dùng tiếp không?

**Tự đối chiếu:** Lúc A rời, B vẫn còn nên upstream chưa bị teardown. Lúc B rời, refCount về 0 **trước khi source complete**, upstream được unsubscribe. D đến sau đó làm khởi tạo một lượt upstream mới. Nếu source là HTTP cold, lượt D có thể tạo request mới.

### Bài tập C — So sánh share và shareReplay

Một nguồn **of('A', 'B')** complete đồng bộ; consumer thứ hai subscribe sau khi consumer thứ nhất đã nhận đủ dữ liệu.

**Yêu cầu:** Với một instance **share()** mặc định và một instance **shareReplay({ bufferSize: 1, refCount: true })**, mỗi trường hợp cần bao nhiêu lượt source subscribe?

**Tự đối chiếu:** Với share() mặc định, sau complete nguồn được reset, nên hai lượt subscribe tuần tự có thể tạo **2 lượt thực thi nguồn**. Với shareReplay(1), consumer muộn nhận B từ cache sau complete, **1 lượt nguồn**.

### Bài tập D — Đúng dữ liệu, sai cache key

Ứng dụng có hai trang sản phẩm A và B nhưng service chỉ giữ một property **cachedProduct$** cho endpoint A. Trang B dùng lại property đó và nhận dữ liệu A mà không có lỗi HTTP.

**Yêu cầu:** Vì sao đây không phải bug của shareReplay? Sửa như thế nào và cần test gì?

**Tự đối chiếu:** Cache đã được thiết kế không có **key** tương ứng ID sản phẩm. Cần cache theo ID hoặc tạo luồng tải mới theo route/query. Test phải xác nhận hai ID khác nhau truy cập **đúng endpoint**, hai consumer cùng ID chia sẻ **một nguồn**, và invalidate đúng key dẫn đến lượt tải mới.

### Bài tập E — Lỗi HTTP và consumer đến muộn

Nguồn của **shareReplay({ bufferSize: 1, refCount: true })** lỗi HTTP 503. Consumer B subscribe sau lỗi; một API interceptor không có chính sách cache lỗi.

**Yêu cầu:** B có chắc được replay nguyên lỗi cũ mà không gọi HTTP mới không?

**Tự đối chiếu:** Không. **shareReplay mặc định reset sau error**, nên subscriber mới có thể gây **một lượt subscribe mới vào nguồn** và một HTTP request mới. Nếu muốn giới hạn retry khi server lỗi, phải thiết kế backoff/negative cache có thời hạn rõ ràng thay vì giả định shareReplay giữ lỗi mãi.

### Bài tập F — Đếm request với retry

A và B cùng subscribe vào một Observable HTTP được chia sẻ; HTTP attempt 1 lỗi, **retry({ count: 1 })** tạo attempt 2 thành công. Không có consumer mới sau khi kết thúc.

**Yêu cầu:** Có bao nhiêu subscription vào shared$ từ consumer? Bao nhiêu lượt network attempt? Vì sao bộ đếm đặt ngay trước shareReplay có thể không phản ánh chi phí network?

**Tự đối chiếu:** Có **2 consumer subscriptions**, nhưng chỉ một luồng upstream dùng chung; bên trong luồng có **2 HTTP attempts** do retry. Bộ đếm ở bên ngoài retry có thể chỉ đếm một lần đăng ký vào toàn bộ chuỗi; cần đếm request ngay ở tầng HTTP nếu muốn đo tải mạng.

## 17. Checklist kiểm thử và thiết kế cache

Trước khi kết luận luồng đã chia sẻ đúng, hãy trả lời:

1. Hai consumer có dùng **cùng một instance Observable** và **cùng một service instance** không?
2. Đã đếm **lượt subscribe upstream**, thay vì chỉ đếm số next hoặc số consumer chưa?
3. Subscriber đến muộn **khi nguồn đang chạy** có nhận đúng giá trị từ buffer và các next tiếp theo không?
4. Subscriber đến **sau complete** có nhận cache hay tạo nguồn mới đúng với chính sách mong muốn không?
5. Subscriber đến **sau error** có được xử lý theo chính sách retry/reset rõ ràng không?
6. Nguồn **complete rỗng** có làm UI chờ dữ liệu mãi không?
7. Với **refCount: true**, upstream chỉ bị hủy khi consumer cuối rời **trước complete** chưa?
8. Với **refCount: false**, có nguy cơ giữ WebSocket/interval vô hạn sau khi mọi component rời đi không?
9. Có kiểm tra cả **sourceStarts**, **sourceTeardowns** và **HTTP requests** khi thích hợp không?
10. Cache có đúng **key** (route ID, filter, user/tenant, version) và **scope DI** không?
11. Khi logout, đổi quyền hoặc dữ liệu thay đổi, có cơ chế **invalidate/refresh** không?
12. Có đang nhầm **windowTime** với TTL tự động gọi lại API không?
13. Các test có dùng **TestScheduler** cho timeline và **HttpTestingController** cho request thật của Angular không?
14. Khi có retry/repeat, đã đếm **từng HTTP attempt** thay vì chỉ đếm subscription của outer stream chưa?
15. Consumer subscribe rồi rời đi có được teardown đúng mà không hủy một nguồn còn được consumer khác sử dụng không?

**Kiểm thử chia sẻ luồng phải đồng thời xác nhận _giá trị_ và _số lượt công việc thực sự_.** **shareReplay** giúp phát lại kết quả cho subscriber muộn và tránh một số lượt nguồn trùng trong cùng phạm vi cache, nhưng kết quả phụ thuộc vào **thời điểm subscribe**, **complete/error**, **refCount**, **scope của service** và **chính sách invalidation**. Trong Angular, phối hợp test RxJS, HttpTestingController, Signals hoặc NgRx giúp bảo đảm dữ liệu đến đúng consumer, đúng thời điểm, không tạo request thừa và không giữ tài nguyên ngoài vòng đời mong muốn.






