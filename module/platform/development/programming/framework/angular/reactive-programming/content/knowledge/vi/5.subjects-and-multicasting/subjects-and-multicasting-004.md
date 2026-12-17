# AsyncSubject và tình huống chỉ cần kết quả khi nguồn hoàn tất

Một tác vụ trong Angular có thể tạo ra nhiều kết quả trung gian nhưng người sử dụng chỉ cần **kết quả cuối cùng khi toàn bộ tác vụ đã hoàn tất thành công**. Ví dụ, một quy trình tải ba trang dữ liệu lần lượt tạo ra các snapshot có 10, 20 rồi 30 bản ghi. Thanh tiến độ có thể cần thông tin ở từng bước, nhưng màn hình tổng kết chỉ nên hiển thị danh sách 30 bản ghi sau khi cả ba trang đã tải xong. Công bố snapshot chưa hoàn chỉnh như kết quả cuối có thể dẫn đến quyết định sai.

**AsyncSubject<T>** là một loại **Subject** trong RxJS: nhận nhiều thông báo **next**, nhớ giá trị gần nhất, nhưng chỉ phát giá trị ấy đến người đăng ký **khi nhận complete**. Nếu nguồn kết thúc bằng **error**, AsyncSubject chuyển lỗi và không phát giá trị đã nhớ.

Bài học thuộc chương **Subject và multicast** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Ở bài này, trọng tâm là **thời điểm công bố kết quả**, **chia sẻ kết quả cuối cho nhiều subscriber** và **quản lý vòng đời nguồn**.

Sau bài học, bạn có thể:

- Giải thích các hành vi **next**, **complete**, **error** và đăng ký muộn của AsyncSubject.
- Phân biệt AsyncSubject với **Subject**, **BehaviorSubject**, **ReplaySubject(1)** và toán tử lấy giá trị cuối.
- Kết nối một nguồn dữ liệu hữu hạn với nhiều subscriber, không tự chạy trùng nguồn.
- Phân biệt **hủy đăng ký** với **complete thành công**, đặc biệt khi hủy request HTTP giữa chừng.
- Tách trạng thái **progress/loading** đang diễn ra khỏi **kết quả cuối** trong Angular.
- Viết kiểm thử cho luồng thành công, rỗng, lỗi, không hoàn tất và subscriber đến muộn.

## 1. Ngữ nghĩa của AsyncSubject

Một AsyncSubject vừa có thể nhận thông báo như **Observer** vừa cho nhiều nơi đăng ký như **Observable**.

1. Mỗi **next(value)** ghi đè giá trị đang giữ; chưa phát value cho các subscriber.
2. Khi **complete()**, nếu đã từng có ít nhất một **next**, subject phát **giá trị cuối** rồi phát **complete**.
3. Nếu **complete()** diễn ra khi chưa có **next**, subject chỉ phát **complete**, không tự tạo giá trị mặc định.
4. Nếu **error(err)** diễn ra, subject phát **error**; mọi giá trị đã giữ bị bỏ qua, kể cả giá trị mới nhất.
5. Subscriber đến **sau complete thành công** vẫn được nhận giá trị cuối và complete. Subscriber đến sau khi lỗi nhận lỗi.
6. Nếu nguồn không bao giờ complete hoặc error, subscriber không nhận được kết quả cuối từ AsyncSubject.

Tên “Async” trong AsyncSubject **không có nghĩa** nó tự mở luồng chạy riêng, tự dùng Promise hay luôn phát bất đồng bộ. Nó thể hiện việc **trì hoãn phát giá trị cho đến khi complete**. Nếu gọi next và complete đồng bộ, giá trị được phát đồng bộ ngay trong lời gọi complete.

### Trực quan hóa dòng sự kiện

~~~text
Thời gian →
Nguồn:          ---- A ---- B ---- C ---- |
AsyncSubject:   -------------------------- (C |)

Nguồn:          ---- A ---- B ---- #
AsyncSubject:   ------------------- #

Nguồn:          ---- A ---- B ---- ...    (không complete)
AsyncSubject:   ------------------- ...    (chưa có next)

Nguồn:          ------------------ |
AsyncSubject:   ------------------ |      (không có next)
~~~

Trong sơ đồ, **|** nghĩa là complete, **#** là error; **(C |)** là giá trị C và thông báo complete cùng xuất hiện khi nguồn hoàn tất. Các dấu gạch chỉ mô tả thứ tự, không biểu diễn thời gian thật.

## 2. Ví dụ tối thiểu: giá trị cuối chỉ xuất hiện lúc complete

~~~typescript
import { AsyncSubject } from 'rxjs';

const result$ = new AsyncSubject<number>();

result$.subscribe({
  next: (value) => console.log('A nhận:', value),
  complete: () => console.log('A hoàn tất'),
});

result$.next(10);
result$.next(20);
result$.next(30);

console.log('Trước complete');
result$.complete();

// Thứ tự log:
// Trước complete
// A nhận: 30
// A hoàn tất
~~~

Ba lần gọi **next** không khiến subscriber A nhận thông báo nào. Khi **complete** xảy ra, A mới nhận 30 rồi complete.

Subscriber B đến muộn **trước complete** cũng nhận đúng giá trị cuối:

~~~typescript
const final$ = new AsyncSubject<string>();

final$.next('bản nháp 1');

final$.subscribe((value) => console.log('A:', value));

final$.next('bản nháp 2');

final$.subscribe((value) => console.log('B:', value));

final$.next('bản cuối');
final$.complete();

// A: bản cuối
// B: bản cuối
~~~

Subscriber C đến **sau complete** cũng nhận kết quả đã được giữ lại:

~~~typescript
const done$ = new AsyncSubject<string>();

done$.next('Báo cáo hoàn chỉnh');
done$.complete();

done$.subscribe({
  next: (value) => console.log('C:', value),
  complete: () => console.log('C: complete'),
});

// C: Báo cáo hoàn chỉnh
// C: complete
~~~

Đăng ký vào một subject đã complete không làm tác vụ nguồn chạy lại. Tuy nhiên, bản thân **AsyncSubject không khởi chạy nguồn**; điều này chỉ đúng khi nguồn đã được kết nối và thực thi theo cách bạn tổ chức.

## 3. Bốn kết cục bắt buộc phân biệt

| Chuỗi thông báo vào AsyncSubject | Thông báo mà subscriber nhận | Ý nghĩa |
| --- | --- | --- |
| next(A) → next(B) → complete | next(B) → complete | Kết quả cuối thành công |
| complete (không có next) | complete, không có next | Luồng hoàn tất rỗng |
| next(A) → next(B) → error(E) | error(E), không có next(B) | Tác vụ thất bại; không công bố kết quả dở dang |
| next(A) → next(B) rồi đứng yên | Không nhận next hay complete | Vẫn chờ hoàn tất |

Ví dụ với complete rỗng và lỗi:

~~~typescript
import { AsyncSubject } from 'rxjs';

const empty$ = new AsyncSubject<number>();
empty$.subscribe({
  next: (value) => console.log('Giá trị:', value),
  complete: () => console.log('Hoàn tất, không có giá trị'),
});
empty$.complete();
// Hoàn tất, không có giá trị

const failed$ = new AsyncSubject<string>();
failed$.subscribe({
  next: (value) => console.log('Kết quả:', value),
  error: (error: Error) => console.log('Lỗi:', error.message),
});
failed$.next('bản chưa xong');
failed$.error(new Error('Trang cuối tải thất bại'));
// Lỗi: Trang cuối tải thất bại
~~~

**Dữ liệu rỗng không đồng nghĩa với không phát giá trị.** Nếu gọi **next([])** rồi **complete**, subscriber nhận một mảng rỗng và complete. Nếu chỉ gọi **complete**, subscriber không nhận next. Tương tự, **next(undefined)** vẫn là một giá trị được phát về mặt giao thức; nên dùng kiểu kết quả tường minh nếu cần phân biệt “chưa có kết quả” và “kết quả bằng undefined”.

Không được biến “API trả danh sách rỗng hợp lệ” thành lỗi. Ngược lại, không nên gọi **complete** thay cho lỗi khi tác vụ không hoàn tất đúng hợp đồng.

## 4. Phân biệt AsyncSubject với Subject, BehaviorSubject và ReplaySubject

Các Subject đều cho nhiều subscriber cùng đăng ký, nhưng khác **thời điểm phát** và **bộ nhớ giá trị**.

| Loại Subject | Subscriber đăng ký khi nguồn đang chạy | Subscriber đến sau complete |
| --- | --- | --- |
| **Subject** | Chỉ nhận các next xuất hiện sau lúc đăng ký | Chỉ nhận complete; không phát lại giá trị cũ |
| **BehaviorSubject(initialValue)** | Nhận ngay giá trị hiện tại, sau đó nhận giá trị mới | Chỉ nhận complete; không phát lại giá trị cuối sau complete |
| **ReplaySubject(1)** | Nhận ngay next gần nhất (nếu có), sau đó nhận các next mới | Nhận next cuối đã lưu, rồi complete |
| **AsyncSubject** | Chưa nhận next cho tới complete; lúc đó nhận next cuối | Nhận next cuối nếu có, rồi complete |

~~~text
Nguồn:           next(A) ---- next(B) ---- next(C) ---- complete

Subject:          A ---------- B ---------- C -------- |
BehaviorSubject: initial -- A ---------- B ---------- C -- |
ReplaySubject(1): A ---------- B ---------- C -------- |
AsyncSubject:    ------------------------------------ (C |)
~~~

**ReplaySubject(1)** và **AsyncSubject** dễ nhầm vì đều có thể đưa giá trị cuối cho người đăng ký đến sau khi nguồn hoàn tất. Nhưng **ReplaySubject(1)** đã phát các giá trị trung gian khi nguồn vẫn đang chạy, còn **AsyncSubject** chỉ công bố khi complete.

**BehaviorSubject** hoặc **Signal** thích hợp với trạng thái “đang chạy, hoàn tất 20%, 40%, 60%”. **AsyncSubject** thích hợp hơn với trường hợp “chỉ cho sử dụng báo cáo khi toàn bộ dữ liệu hợp lệ”. Nếu giao diện cần cả tiến độ lẫn kết quả, hãy dùng **hai kênh có hợp đồng khác nhau**.

## 5. AsyncSubject là multicast nhưng không tự chạy nguồn

Hai khái niệm phải tách riêng:

- **Multicast**: nhiều subscriber nhận cùng kết quả của **một AsyncSubject**.
- **Nguồn thực thi**: một Observable khác (HTTP, timer, chuỗi tác vụ...) cần được **kết nối** để phát next/error/complete vào AsyncSubject.

Một AsyncSubject mới tạo không tự gọi API. Bạn có thể nối Observable nguồn bằng **source$.subscribe(subject)** vì AsyncSubject cũng là một Observer:

~~~typescript
import { AsyncSubject, of } from 'rxjs';

const source$ = of('chuẩn bị', 'đã xử lý', 'xong');
const final$ = new AsyncSubject<string>();

final$.subscribe((value) => console.log('A:', value));
final$.subscribe((value) => console.log('B:', value));

// Một subscription từ nguồn tới AsyncSubject.
source$.subscribe(final$);

// A: xong
// B: xong
~~~

Trong ví dụ, **source$.subscribe(final$)** tạo **một subscription tới source$**. A và B chỉ subscribe **final$**, nên không tự tạo thêm lượt thực thi nguồn. Nếu vô tình gọi **source$.subscribe(final$)** hai lần, một Observable cold có thể chạy hai lần; AsyncSubject không thay bạn quản lý việc khởi chạy.

**Không nối nhiều nguồn độc lập vào cùng AsyncSubject bằng nhiều subscribe rồi mặc định nó đợi tất cả.** Chỉ cần một nguồn gửi complete, subject hoàn tất ngay và bỏ qua giá trị đến sau. Muốn chờ nhiều nguồn, trước hết hãy ghép thành **một Observable tổng hợp** có điều kiện hoàn tất đúng nghiệp vụ, ví dụ **forkJoin** khi mọi nguồn đều hữu hạn và cần kết quả cuối của từng nguồn.

### Subscription nào sở hữu tài nguyên?

Khi nối **source$.subscribe(final$)**, subscription trả về từ lời gọi này sở hữu việc đăng ký vào nguồn; có thể **unsubscribe** nó để ngừng nguồn. Các subscription tạo bởi **final$.subscribe(...)** chỉ quản lý từng người nhận của subject.

~~~typescript
import { AsyncSubject, interval, take } from 'rxjs';

const final$ = new AsyncSubject<number>();

const upstream = interval(1000).pipe(take(5)).subscribe(final$);
const observerA = final$.subscribe((value) => console.log('A:', value));
final$.subscribe((value) => console.log('B:', value));

// A không còn quan tâm; B vẫn có thể nhận kết quả.
observerA.unsubscribe();

// Nếu upstream hoàn tất bình thường, B nhận 4.
// Nếu upstream.unsubscribe() trước khi nguồn complete,
// AsyncSubject KHÔNG tự complete. B vẫn đợi cho đến
// khi có một chính sách hủy/error/complete tường minh.
~~~

**Unsubscribe của một observer ≠ unsubscribe nguồn ≠ nguồn complete.** Một observer rời đi không tự hủy upstream đã kết nối riêng. Hủy upstream chỉ ngừng nhận thông báo và chạy teardown của nguồn; nó không tự biến thành tín hiệu hoàn tất trên AsyncSubject. Nếu ứng dụng không quy định điểm kết thúc hoặc hủy, những subscriber còn lại có thể chờ mãi.

## 6. Tình huống nghiệp vụ: tạo snapshot cuối từ nhiều trang dữ liệu

Một hệ thống cần tải ba trang sản phẩm. Sau trang thứ nhất, hệ thống có 2 sản phẩm; sau trang thứ hai có 4; sau trang thứ ba có 5. Nguồn phát snapshot sau mỗi bước, nhưng màn hình báo cáo chỉ được công bố khi cả ba trang đều hoàn tất thành công.

~~~typescript
import {
  AsyncSubject,
  concatMap,
  from,
  map,
  scan,
  timer,
} from 'rxjs';

type Item = { id: number; name: string };

const pages: readonly (readonly Item[])[] = [
  [
    { id: 1, name: 'Angular' },
    { id: 2, name: 'RxJS' },
  ],
  [
    { id: 3, name: 'NgRx Store' },
    { id: 4, name: 'Signals' },
  ],
  [{ id: 5, name: 'Testing' }],
];

const snapshots$ = from(pages).pipe(
  concatMap((page) => timer(100).pipe(map(() => page))),
  scan(
    (all, page) => [...all, ...page],
    [] as readonly Item[],
  ),
);

const finalResult$ = new AsyncSubject<readonly Item[]>();

finalResult$.subscribe({
  next: (items) => console.log('Tổng:', items.length),
  complete: () => console.log('Hoàn tất cả ba trang'),
});

// Nguồn phát snapshot 2, 4, 5 sản phẩm rồi complete.
snapshots$.subscribe(finalResult$);

// Chỉ khi complete:
// Tổng: 5
// Hoàn tất cả ba trang
~~~

**scan** tích lũy danh sách; **concatMap** xử lý tuần tự từng trang. AsyncSubject giữ snapshot mới nhất nhưng không phát ở mốc 2 và 4 sản phẩm. Chỉ khi **snapshots$ complete**, nó mới phát snapshot gồm 5 sản phẩm.

Nếu trang thứ ba thất bại và nguồn phát **error**, AsyncSubject không phát snapshot bốn sản phẩm như kết quả thành công. Điều này phù hợp với yêu cầu **báo cáo chỉ hợp lệ khi tải đủ ba trang**.

Nếu nghiệp vụ cho phép thành công một phần, hãy mô hình hóa rõ ràng thay vì nuốt lỗi:

~~~typescript
type BatchResult<T> =
  | {
      status: 'success';
      items: readonly T[];
      failedPages: readonly [];
    }
  | {
      status: 'partial';
      items: readonly T[];
      failedPages: readonly number[];
    };
~~~

Nguồn tổng hợp quyết định điều gì là một **BatchResult** hợp lệ, phát kết quả cuối rồi complete. Nếu không được chấp nhận thành công một phần, hãy để nguồn báo error. AsyncSubject chỉ làm nhiệm vụ phát kết quả cuối theo giao thức, **không tự quyết định quy tắc hợp lệ của nghiệp vụ**.

## 7. Tích hợp Angular: tiến độ bằng Signal, kết quả cuối bằng AsyncSubject

Trong Angular, **Signal** phù hợp để hiển thị giá trị hiện thời như số trang đã xử lý. **AsyncSubject** phù hợp khi nhiều nơi cần kết quả cuối của một tác vụ hữu hạn. Ví dụ dưới đây dùng một service có vòng đời theo component để tải ba trang.

Giả định API **GET /api/catalog?page=N** trả **Product[]** và ứng dụng đã cấu hình **provideHttpClient()**. Đường dẫn là minh họa; thay bằng endpoint của dự án thực tế.

~~~typescript
import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  AsyncSubject,
  Observable,
  Subscription,
  catchError,
  concatMap,
  defaultIfEmpty,
  from,
  map,
  of,
  scan,
  tap,
} from 'rxjs';

type Product = {
  id: number;
  name: string;
};

type FinalView =
  | { status: 'done'; items: readonly Product[] }
  | { status: 'error'; message: string };

@Injectable()
export class CatalogJob {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly pages = [1, 2, 3] as const;
  private readonly resultSubject =
    new AsyncSubject<readonly Product[]>();

  private upstream?: Subscription;
  private readonly startedSignal = signal(false);
  private readonly progressSignal = signal({
    completed: 0,
    total: this.pages.length,
  });

  readonly started = this.startedSignal.asReadonly();
  readonly progress = this.progressSignal.asReadonly();

  readonly finalResult$: Observable<readonly Product[]> =
    this.resultSubject.asObservable();

  readonly finalView$: Observable<FinalView> =
    this.finalResult$.pipe(
      map((items): FinalView => ({ status: 'done', items })),
      catchError(() =>
        of<FinalView>({
          status: 'error',
          message: 'Không thể hoàn tất tải toàn bộ danh mục.',
        }),
      ),
    );

  constructor() {
    this.destroyRef.onDestroy(() => {
      // Hủy nguồn khi component sở hữu service bị hủy.
      this.upstream?.unsubscribe();

      // Nếu chưa complete, phát lỗi hủy để tránh treo subscriber.
      // Subject đã complete/error sẽ bỏ qua lời gọi này.
      this.resultSubject.error(
        new Error('Đã hủy trước khi công việc hoàn tất'),
      );
    });
  }

  start(): void {
    if (this.startedSignal()) return;
    this.startedSignal.set(true);

    const snapshots$ = from(this.pages).pipe(
      concatMap((page) =>
        this.http.get<Product[]>('/api/catalog', {
          params: { page },
        }),
      ),
      scan(
        (items, pageItems) => [...items, ...pageItems],
        [] as readonly Product[],
      ),
      tap(() => {
        this.progressSignal.update((current) => ({
          ...current,
          completed: current.completed + 1,
        }));
      }),
      // Không có trang nào vẫn tạo kết quả rỗng hợp lệ.
      defaultIfEmpty([] as readonly Product[]),
    );

    // Chỉ một subscription nối nguồn với AsyncSubject.
    this.upstream = snapshots$.subscribe(this.resultSubject);
  }
}
~~~

Giải thích vòng đời:

1. **start()** chạy một lần cho một phiên. **startedSignal** ngăn gọi lặp tạo nhiều yêu cầu HTTP vào cùng subject.
2. **concatMap** gửi request theo thứ tự; **scan** tổng hợp kết quả từng trang.
3. **progressSignal** được cập nhật mỗi lần một trang thành công. Giao diện thấy 1/3, 2/3 rồi 3/3.
4. **resultSubject** chưa phát kết quả cuối trong lúc từng trang đang đến. Nó phát danh sách đã tổng hợp khi chuỗi HTTP hoàn tất thành công.
5. Lỗi HTTP được chuyển vào kênh error của AsyncSubject; snapshot chưa hoàn chỉnh không được công bố là thành công.
6. **finalView$** biến lỗi thành giá trị có kiểu để template Angular hiển thị. Nó không sửa ngữ nghĩa nguồn **finalResult$**.
7. Khi component bị hủy sớm, service hủy subscription nguồn, yêu cầu dừng HTTP đang chạy; nếu subject chưa kết thúc, service báo lỗi hủy để người quan sát còn tồn tại không chờ vô hạn.

Service này chỉ hỗ trợ **một phiên tải**. Nếu muốn chạy lại sau lỗi hoặc làm mới, cần tạo **AsyncSubject mới cho phiên mới**, quy định dữ liệu nào được giữ lại, và hủy phiên cũ phù hợp. Không thể dùng một AsyncSubject đã complete/error để phát kết quả thành công mới.

### Component sử dụng service

~~~typescript
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { CatalogJob } from './catalog-job';

@Component({
  standalone: true,
  selector: 'app-catalog-job',
  imports: [AsyncPipe],
  providers: [CatalogJob],
  templateUrl: './catalog-job.html',
})
export class CatalogJobComponent {
  readonly job = inject(CatalogJob);
}
~~~

~~~html
<button
  type="button"
  [disabled]="job.started()"
  (click)="job.start()">
  Tải toàn bộ danh mục
</button>

@if (job.started()) {
  <p role="status">
    Đã tải {{ job.progress().completed }}
    / {{ job.progress().total }} trang
  </p>
}

@if (job.finalView$ | async; as result) {
  @if (result.status === 'done') {
    <p>Hoàn tất: {{ result.items.length }} sản phẩm.</p>
  } @else {
    <p role="alert">{{ result.message }}</p>
  }
}
~~~

**AsyncPipe** quản lý subscription của **finalView$** theo vòng đời template. Trong lúc API đang tải từng trang, Signal tiến độ vẫn cập nhật nhưng AsyncSubject chưa công bố kết quả. Sau complete, template nhận giá trị cuối và hiển thị tổng số sản phẩm.

Vì **CatalogJob** được cung cấp tại **providers của component**, mỗi instance component có job riêng. Hai consumer dùng cùng một service instance có thể cùng nhận kết quả cuối của một phiên; hai component độc lập với hai instance service không tự chia sẻ chung request.

## 8. Hủy tác vụ không đồng nghĩa với complete thành công

Một lỗi nguy hiểm là dùng **complete** để “dọn” AsyncSubject khi công việc vẫn đang dang dở. Giả sử công việc đang giữ snapshot trang 1 trên tổng số 3 trang. Nếu gọi **complete()**, AsyncSubject công bố snapshot một trang như kết quả cuối, mặc dù hai trang còn lại chưa được xử lý.

Phải phân biệt rõ:

| Sự kiện | Ngữ nghĩa | Kết quả đối với AsyncSubject |
| --- | --- | --- |
| Nguồn **complete** sau khi hoàn tất hợp lệ | Tác vụ thành công theo hợp đồng | Phát giá trị cuối và complete |
| Một subscriber **unsubscribe** | Người nhận đó không muốn nghe nữa | Không tự hủy upstream, không hoàn tất subject |
| Subscription upstream **unsubscribe** | Ngừng nguồn và chạy teardown của nguồn | Không tự tạo complete/error cho subject |
| Chủ động **subject.error** vì hủy/thất bại | Phiên không có kết quả hoàn chỉnh | Các subscriber nhận lỗi, không nhận snapshot cũ |

### Cẩn thận với takeUntil

~~~typescript
import { AsyncSubject, Subject, takeUntil } from 'rxjs';

const pageSnapshots$ = new Subject<number>();
const canceled$ = new Subject<void>();
const final$ = new AsyncSubject<number>();

pageSnapshots$.pipe(takeUntil(canceled$)).subscribe(final$);

final$.subscribe({
  next: (value) => console.log('Kết quả cuối:', value),
  complete: () => console.log('complete'),
});

pageSnapshots$.next(2); // Đã tải 2/3 trang.
canceled$.next();       // Người dùng hủy trước khi xong.

// Kết quả cuối: 2
// complete
~~~

Khi **canceled$** phát, toán tử **takeUntil** hoàn tất luồng downstream, nên AsyncSubject nhận **complete** và phát 2. Nếu 2 có nghĩa “chỉ xử lý được 2/3 trang”, đây là **lỗi nghiệp vụ**.

Cách xử lý phụ thuộc hợp đồng tác vụ: hủy subscription upstream, rồi thông báo trạng thái **canceled** hoặc **error** riêng; chỉ gửi complete cho AsyncSubject khi đã có kết quả hợp lệ. Nếu dùng một giá trị **canceled** rồi complete, kiểu kết quả phải chứa trạng thái rõ ràng để không nhầm với success:

~~~typescript
type JobOutcome<T> =
  | { status: 'success'; value: T }
  | { status: 'canceled' };
~~~

Không nên đặt **takeUntilDestroyed** trực tiếp trước **subscribe(asyncSubject)** nếu quá trình bị destroy sẽ bị diễn giải như thành công. **takeUntilDestroyed** vẫn rất hữu ích để dọn subscription của *consumer*, nhưng khi kết nối upstream với AsyncSubject cần định nghĩa rõ kết quả của hủy tác vụ.

### Nguồn không hoàn tất

AsyncSubject có thể giữ giá trị mãi nếu nguồn là **interval** không giới hạn, **valueChanges** hoặc WebSocket luôn mở. Không có complete nghĩa là subscriber không bao giờ nhận giá trị đang giữ. Ngay cả nếu dùng **lastValueFrom**, chờ complete từ nguồn vô hạn cũng gây Promise chờ vô hạn.

Nếu nghiệp vụ cần một thời hạn, hãy thêm điều kiện kết thúc thực sự hoặc chính sách **timeout** phù hợp. Chú ý **timeout theo khoảng giữa các lần phát** có thể không phát hiện một nguồn cứ liên tục gửi tiến độ nhưng không bao giờ hoàn tất; muốn giới hạn tổng thời gian cần có deadline cho toàn bộ tác vụ.

## 9. AsyncSubject so với các cách lấy giá trị cuối

Nhiều API RxJS có thể trả về phần tử cuối khi nguồn hoàn tất, nhưng **không có cùng hợp đồng chia sẻ**.

| Công cụ | Hành vi chính | Điểm khác với AsyncSubject |
| --- | --- | --- |
| **last()** | Đợi complete và phát giá trị cuối | Mặc định lỗi **EmptyError** nếu nguồn không phát gì; không tự multicast nguồn |
| **takeLast(1)** | Lưu tối đa một giá trị rồi phát lúc complete | Nguồn rỗng thì chỉ complete; không tự multicast nguồn |
| **lastValueFrom(source$)** | Trả Promise với giá trị cuối | Nguồn rỗng mặc định reject **EmptyError**; nguồn không complete khiến Promise chờ |
| **ReplaySubject(1)** | Phát mỗi next đang có và nhớ phần tử gần nhất | Trong khi nguồn chạy vẫn phát dữ liệu trung gian |
| **shareReplay({ bufferSize: 1, refCount: ... })** | Chia sẻ subscription và cache giá trị gần nhất | Có thể phát giá trị trung gian ngay; cache/vòng đời cần cấu hình theo nghiệp vụ |
| **forkJoin** | Đợi nhiều Observable hữu hạn complete, phát kết quả cuối từ mỗi nguồn | Dành cho phối hợp nguồn; nếu một nguồn không phát giá trị, phải xử lý theo hợp đồng |

Ví dụ:

~~~typescript
import {
  AsyncSubject,
  last,
  lastValueFrom,
  of,
  takeLast,
} from 'rxjs';

const source$ = of('A', 'B', 'C');

source$.pipe(last()).subscribe(console.log);       // C
source$.pipe(takeLast(1)).subscribe(console.log); // C

async function readLast() {
  const value = await lastValueFrom(source$);     // C
  console.log(value);
}

void readLast();

const final$ = new AsyncSubject<string>();
final$.subscribe(console.log);
source$.subscribe(final$); // C sau khi source$ complete
~~~

Các biểu thức đều cho C, nhưng ba lần subscribe trực tiếp vào **source$** có thể khởi chạy ba công việc riêng nếu nguồn cold. **AsyncSubject** giúp nhiều consumer chia sẻ kết quả một phiên đã được nối tới subject, kể cả người đăng ký muộn sau complete.

### Khi nào không cần AsyncSubject?

- **HttpClient.get<T>()** nhận body HTTP thông thường vốn đã phát một kết quả rồi complete. Nếu chỉ có một consumer, thêm AsyncSubject thường không mang lại lợi ích.
- Nếu muốn giá trị mới nhất xuất hiện liên tục trên template, dùng **Signal**, **BehaviorSubject** hoặc **ReplaySubject(1)** theo hợp đồng.
- Nếu chỉ một consumer cần giá trị cuối, **takeLast(1)** hoặc **last()** có thể đơn giản hơn.
- Nếu cần chờ kết quả cuối của một nhóm request hữu hạn, cân nhắc **forkJoin** trước khi tự tổ chức Subject.
- Nếu nguồn không có điểm complete đáng tin cậy, AsyncSubject không phù hợp trừ khi bạn thiết kế rõ điều kiện kết thúc.
- Nếu cần chia sẻ một HTTP request có cache, hãy chọn chiến lược chia sẻ/cache/hủy/refresh rõ ràng; AsyncSubject không tự có cơ chế hết hạn cache.

## 10. Quan hệ với Signals và NgRx

**AsyncSubject** phát kết quả ở thời điểm complete; **Signal** giữ một giá trị hiện thời để Angular đọc đồng bộ. Khi cần hiển thị **running, progress, success, error, canceled**, có thể tổ chức state bằng kiểu phân nhánh:

~~~typescript
type JobState<T> =
  | { status: 'idle' }
  | { status: 'running'; completed: number; total: number }
  | { status: 'success'; data: T }
  | { status: 'error'; message: string }
  | { status: 'canceled' };
~~~

Một Signal có thể lưu **JobState<T>**, còn Observable/AsyncSubject là nguồn sự kiện cập nhật state. Không nên cho mỗi nguồn dữ liệu tự cập nhật một bộ cờ boolean độc lập, dễ tạo ra tổ hợp trạng thái mâu thuẫn.

Trong **NgRx**, component phát action **jobStarted**, **jobCanceled**; effect tổ chức HTTP hoặc nguồn bất đồng bộ; reducer cập nhật state khi nhận **jobProgressed**, **jobSucceeded**, **jobFailed** hay **jobCanceled**. Nếu một dịch vụ dùng AsyncSubject để trao kết quả cuối tới effect, phải bảo đảm tác vụ thực sự đã complete thành công trước khi phát **jobSucceeded**.

**AsyncSubject không thay thế cơ chế cache có chính sách thời gian sống.** Nếu một service sống toàn ứng dụng giữ AsyncSubject đã complete cùng mảng lớn, dữ liệu cuối vẫn được giữ trong bộ nhớ cho tới khi service/subject được giải phóng. Khi yêu cầu làm mới, hãy tạo phiên mới và xác định cách loại kết quả cũ, không phát tiếp vào subject đã hoàn tất.

Ngoài ra, **AsyncSubject không tự hủy yêu cầu cũ khi ý định mới đến**. Với luồng tìm kiếm liên tục, **switchMap** thường phù hợp hơn vì nó diễn đạt “yêu cầu mới nhất thắng”. Với tác vụ ghi bắt buộc theo thứ tự, có thể cân nhắc **concatMap**. AsyncSubject dùng để **phát kết quả cuối** của một phiên, còn chính sách đồng thời phải được tổ chức ở luồng sự kiện/HTTP.

## 11. Kiểm thử AsyncSubject theo các chuyển đổi trạng thái

Bộ ca kiểm thử cần bao phủ việc giữ giá trị cuối, complete rỗng, lỗi, subscriber muộn và hủy.

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Giá trị cuối | next(1), next(2), complete | Trước complete không có next; sau đó nhận 2 rồi complete |
| Subscriber muộn trước complete | next(A), subscribe, next(B), complete | Nhận B |
| Subscriber sau complete | next(A), complete, subscribe | Nhận A và complete ngay |
| Không có next | complete | Chỉ complete |
| Error sau next | next(A), error(E) | Chỉ error E, không phát A |
| Subscriber sau error | error(E), subscribe | Nhận error E |
| Nguồn chưa complete | next(A), chờ | Chưa nhận A |
| Observer rời đi | A unsubscribe, B còn, nguồn complete | Chỉ B nhận kết quả cuối |
| Hủy upstream | upstream.unsubscribe trước complete | Subject không tự complete; xử lý hủy do ứng dụng quy định |
| Giá trị rỗng hợp lệ | next([]), complete | Nhận [] rồi complete |

### Kiểm thử đơn vị bằng Jasmine

~~~typescript
import { AsyncSubject } from 'rxjs';

describe('AsyncSubject', () => {
  it('chỉ phát phần tử cuối tại complete', () => {
    const subject = new AsyncSubject<number>();
    const events: string[] = [];

    subject.subscribe({
      next: (value) => events.push('next:' + value),
      complete: () => events.push('complete'),
    });

    subject.next(1);
    subject.next(2);
    expect(events).toEqual([]);

    subject.complete();
    expect(events).toEqual(['next:2', 'complete']);
  });

  it('phát lại giá trị cuối cho subscriber tới muộn', () => {
    const subject = new AsyncSubject<string>();
    subject.next('finished');
    subject.complete();

    const events: string[] = [];
    subject.subscribe({
      next: (value) => events.push(value),
      complete: () => events.push('complete'),
    });

    expect(events).toEqual(['finished', 'complete']);
  });

  it('không phát giá trị đã giữ khi nguồn error', () => {
    const subject = new AsyncSubject<number>();
    const next = jasmine.createSpy('next');
    const error = jasmine.createSpy('error');

    subject.subscribe({ next, error });
    subject.next(7);
    subject.error(new Error('failed'));

    expect(next).not.toHaveBeenCalled();
    expect(error).toHaveBeenCalledTimes(1);
  });

  it('complete rỗng mà không phát next', () => {
    const subject = new AsyncSubject<number>();
    const next = jasmine.createSpy('next');
    const complete = jasmine.createSpy('complete');

    subject.subscribe({ next, complete });
    subject.complete();

    expect(next).not.toHaveBeenCalled();
    expect(complete).toHaveBeenCalledTimes(1);
  });
});
~~~

Các test này không cần timer vì AsyncSubject không tự phát bất đồng bộ. Với service Angular, **HttpTestingController** có thể trả về từng trang theo thứ tự: sau trang đầu, chỉ Signal tiến độ đổi; AsyncSubject chưa phát; sau khi trang cuối hoàn tất, kết quả cuối mới được phát. Cần thêm test hủy trước complete để chắc rằng dữ liệu từng trang không bị công bố nhầm là thành công.

### Marble test với TestScheduler

~~~typescript
import { AsyncSubject } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ cold, expectObservable }) => {
  const source$ = cold('-a-b-c-|');
  const final$ = new AsyncSubject<string>();

  source$.subscribe(final$);

  expectObservable(final$).toBe('-------(c|)');
});
~~~

Trong test, source phát a, b, c rồi complete ở mốc cuối; AsyncSubject chỉ phát c và complete đúng mốc ấy. Có thể bổ sung test **'-a-b-#'** để kiểm tra error không công bố b.

## 12. Bài tập thực hành

### Bài tập A — Ba subscriber, một kết quả

Nguồn phát các snapshot sau:

1. **{ completed: 1, rows: 5 }**.
2. **{ completed: 2, rows: 12 }**.
3. **{ completed: 3, rows: 15 }**.
4. Nguồn **complete**.

Subscriber A đăng ký trước bước 1. Subscriber B đăng ký sau bước 2 nhưng trước complete. Subscriber C đăng ký sau complete.

**Yêu cầu:** Ghi giá trị của mỗi subscriber nhận và thời điểm nhận. Nếu thay AsyncSubject bằng ReplaySubject(1), A và B sẽ khác ra sao?

**Tự đối chiếu:** A và B chỉ nhận snapshot **{ completed: 3, rows: 15 }** khi complete. C nhận cùng snapshot và complete ngay lúc đăng ký sau khi nguồn đã xong. Với ReplaySubject(1), A thấy các snapshot mới khi chúng xuất hiện, còn B nhận ngay snapshot của bước 2 rồi tiếp tục nhận bước 3.

### Bài tập B — Hủy khi chưa đủ dữ liệu

Luồng tổng hợp cần ba trang HTTP. Ngay sau trang 1, người dùng bấm **Hủy**. AsyncSubject đang giữ snapshot trang 1. Lập trình viên gọi **complete** để “dọn” subject.

**Yêu cầu:** Màn hình tổng kết sẽ nhìn thấy gì? Hành vi đúng nếu nghiệp vụ chỉ công bố khi đủ ba trang là gì?

**Tự đối chiếu:** Gọi complete sẽ phát snapshot trang 1 và làm nó giống kết quả cuối. Cần hủy request đang chạy và báo **canceled/error** theo mô hình trạng thái. Không được dùng complete để đại diện cho thành công khi chưa đủ trang.

### Bài tập C — Chọn công cụ

Chọn cơ chế phù hợp và giải thích:

1. Giá cổ phiếu thay đổi liên tục và phải hiển thị ngay.
2. Một tác vụ hữu hạn phát nhiều snapshot nhưng báo cáo chỉ hợp lệ khi tất cả bước hoàn tất.
3. Cần đợi ba request HTTP độc lập xong rồi kết hợp kết quả.
4. Muốn người đăng ký mới thấy giá trị mới nhất ngay khi nguồn còn hoạt động.
5. Chỉ một consumer cần giá trị cuối của Observable hữu hạn.

**Tự đối chiếu:** (1) Observable/Signal cập nhật liên tục; (2) AsyncSubject có thể phù hợp nếu complete đáng tin cậy; (3) forkJoin thường phù hợp; (4) BehaviorSubject, ReplaySubject(1) hoặc Signal tùy ngữ cảnh; (5) takeLast(1)/last() thường đơn giản hơn.

## 13. Checklist khi quyết định dùng AsyncSubject

1. Nguồn có **điểm complete đáng tin cậy** không?
2. Giá trị trung gian có được phép công bố không, hay chỉ giá trị cuối mới hợp lệ?
3. Nếu nguồn complete mà chưa từng next, cần **complete rỗng** hay một **giá trị kết quả rỗng**?
4. Nếu nguồn error, việc không phát snapshot đang giữ có đúng nghiệp vụ không?
5. Có nhiều subscriber cần kết quả từ **một phiên thực thi** không?
6. Nguồn được kết nối vào subject **đúng một lần** chưa?
7. Người đăng ký sau complete có được nhận kết quả cũ, hay cần làm mới?
8. Khi người dùng hủy, code có tránh biến hủy thành **complete thành công** không?
9. Có chính sách ngừng upstream, xử lý timeout và giải phóng giá trị cache không?
10. UI đã có kênh riêng cho **progress, error, canceled** khi cần chưa?
11. Test có bao phủ success, empty, error, subscriber muộn và hủy trước complete không?

**AsyncSubject** biểu đạt hợp đồng **“chỉ công bố một giá trị cuối sau khi nguồn hoàn tất”** cho nhiều subscriber, bao gồm cả người đăng ký đến muộn. Nó không tự chạy bất đồng bộ, không tự tạo điểm hoàn tất và không tự dọn upstream. Kết hợp AsyncSubject đúng lúc với **RxJS** để tổ chức luồng hữu hạn, **Signals** để theo dõi trạng thái hiện thời và **NgRx** để mô hình hóa các chuyển đổi trạng thái sẽ giúp Angular không công bố dữ liệu chưa hoàn chỉnh như kết quả đã thành công.



