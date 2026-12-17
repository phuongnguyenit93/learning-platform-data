# concatMap để xử lý tuần tự và giữ thứ tự thao tác

Trong một biểu mẫu Angular, người dùng có thể bấm **Lưu** ba lần liên tiếp khi request trước chưa trả về. Nếu cả ba lệnh ghi được gửi song song, kết quả trên máy chủ có thể phụ thuộc vào thời điểm từng request hoàn tất: một snapshot cũ đến sau snapshot mới có thể ghi đè dữ liệu mới. Ngược lại, nếu chỉ giữ request mới nhất và hủy request cũ, một thao tác mà nghiệp vụ yêu cầu thực hiện có thể bị bỏ dở.

**`concatMap`** của RxJS là toán tử chuyển đổi luồng bậc cao dùng khi các công việc phải được **bắt đầu lần lượt theo thứ tự sự kiện đầu vào**. Mỗi sự kiện tạo ra một Observable công việc; `concatMap` chỉ subscribe vào công việc tiếp theo sau khi công việc hiện tại **complete**.

Bài này thuộc chương **Luồng bậc cao** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, tập trung tổ chức trạng thái và sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm của bài là **khi nào phải giữ thứ tự thao tác**, cách `concatMap` thực thi điều đó, và những rủi ro khi hàng đợi hoặc request không kết thúc đúng như dự kiến.

Sau bài này, bạn cần có thể:

- Giải thích Observable bậc cao (*higher-order Observable*) và cách `concatMap` làm phẳng luồng.
- Chứng minh thời điểm bắt đầu công việc A, B, C và điều kiện B phải chờ A.
- Chọn đúng giữa `concatMap`, `mergeMap`, `switchMap` và `exhaustMap`.
- Viết pipeline lưu dữ liệu Angular giữ snapshot theo thời điểm thao tác, xử lý lỗi riêng cho từng request và quản lý vòng đời.
- Kiểm thử thứ tự xử lý, completion, lỗi, unsubscribe và nguy cơ hàng đợi tăng không giới hạn.

## 1. Vì sao thao tác bất đồng bộ cần giữ thứ tự?

Xét ba thao tác ghi đến cùng một bản nháp:

| Thời điểm người dùng thao tác | Lệnh | Nội dung cần ghi |
|---|---|---|
| `t0` | A | `"Xin chào"` |
| `t1` | B | `"Xin chào Angular"` |
| `t2` | C | `"Xin chào Angular và RxJS"` |

Giả sử `t0 < t1 < t2` nhưng mạng xử lý không đều. Nếu ba HTTP request độc lập được chạy song song, B và C có thể hoàn tất trước A. Nếu backend áp dụng kiểu *ghi đè snapshot gần nhất nhận được* mà không kiểm tra phiên bản, request A đến cuối có thể làm mất nội dung mới hơn.

Một chính sách khác là **lưu lần lượt**: chỉ sau khi request A kết thúc bình thường mới gửi B; sau B mới gửi C. Khi đó trong **pipeline này**, thứ tự bắt đầu xử lý là A → B → C và không có hai request đang được subscribe đồng thời.

~~~text
Thời gian ---------------------------------------------------------->

Click/lệnh:    A     B  C
               |     |  |
               v     v  v
Hàng đợi:   [A đang chạy] -> [B chờ, C chờ]
HTTP A:        [---------------x]
HTTP B:                        [-------x]
HTTP C:                                [--------x]
Kết quả:                       A       B        C

`x` = request tương ứng đã complete.
B chỉ bắt đầu sau complete của A; C chỉ bắt đầu sau complete của B.
~~~

Trong ví dụ, một request có thể tạo nhiều sự kiện nội bộ nhưng điều kiện `concatMap` chờ là **Observable công việc complete**, không phải chỉ phát một giá trị đầu tiên. Khi các inner Observable là HTTP body request thông thường, chúng thường phát một response rồi complete.

**Phạm vi bảo đảm:** `concatMap` bảo đảm thứ tự các inner subscription **trong một lần subscribe của một pipeline**. Nó không tự khóa database, không phối hợp các trình duyệt khác, và không thay thế cơ chế phiên bản hóa hay idempotency trên máy chủ.

## 2. Higher-order Observable và cách concatMap làm phẳng luồng

Một nguồn `Observable<Command>` có thể phát từng lệnh A, B, C. Gọi API cho mỗi lệnh tạo một `Observable<Result>` khác, vì vậy nếu chỉ dùng `map`, ta nhận một **Observable phát ra các Observable**:

~~~typescript
import { map, Observable, of } from 'rxjs';

interface Command {
  id: string;
}

declare const save: (command: Command) => Observable<string>;
const commands$ = of<Command>(
  { id: 'A' },
  { id: 'B' },
  { id: 'C' }
);

// Kiểu: Observable<Observable<string>>
const requests$ = commands$.pipe(
  map((command) => save(command))
);
~~~

Để nhận kết quả thực sự và điều phối thời điểm subscribe vào từng công việc, cần toán tử *flattening*. `concatMap(project)` kết hợp hai bước:

1. **Map:** nhận một giá trị từ nguồn ngoài, gọi `project(value)` để tạo một inner Observable.
2. **Concat:** lần lượt subscribe vào từng inner Observable; chỉ tiếp tục khi inner trước đã complete.

~~~typescript
import { concatMap, Observable, of } from 'rxjs';

declare const save: (command: { id: string }) => Observable<string>;

const savedResults$ = of(
  { id: 'A' },
  { id: 'B' },
  { id: 'C' }
).pipe(
  concatMap((command) => save(command))
);
// Kiểu: Observable<string>, giá trị từ inner được đưa ra ngoài.
~~~

Một nguồn ngoài có thể phát lệnh liên tục trong lúc inner trước đang chạy. `concatMap` giữ các giá trị đầu vào tiếp theo trong hàng đợi nội bộ rồi xử lý theo thứ tự nhận được.

### Sơ đồ luồng

~~~mermaid
flowchart TD
  A["Observable ngoài: A, B, C"] --> B["concatMap"]
  B --> C["Inner A: subscribe trước"]
  B --> Q["B, C được xếp hàng"]
  C --> D{"Inner A complete?"}
  D -->|"Chưa"| C
  D -->|"Rồi"| E["Inner B: subscribe"]
  E --> F{"Inner B complete?"}
  F -->|"Rồi"| G["Inner C: subscribe"]
  F -->|"Chưa"| E
  G --> H["Kết quả của A rồi B rồi C"]
~~~

**Giữ thứ tự không đồng nghĩa giữ mỗi kết quả cuối:** nếu một inner Observable phát nhiều giá trị, `concatMap` chuyển tiếp **tất cả** các giá trị đó trước khi chuyển sang inner kế tiếp. Chẳng hạn một luồng upload có các sự kiện tiến độ 10%, 50%, 100% thì các giá trị tiến độ của A có thể xuất hiện liên tiếp, sau đó mới đến các sự kiện của B.

## 3. Ví dụ RxJS thuần: quan sát hàng đợi khi nguồn phát nhanh

Dùng `Subject` để phát ba lệnh gần như cùng lúc, còn mỗi công việc mất một khoảng thời gian:

~~~typescript
import {
  Subject,
  concatMap,
  defer,
  delay,
  finalize,
  of,
} from 'rxjs';

type JobId = 'A' | 'B' | 'C';

const jobs$ = new Subject<JobId>();

const subscription = jobs$.pipe(
  concatMap((jobId) =>
    defer(() => {
      console.log('START', jobId);

      return of('DONE ' + jobId).pipe(
        delay(100),
        finalize(() => console.log('END', jobId))
      );
    })
  )
).subscribe({
  next: (result) => console.log('RESULT', result),
  complete: () => console.log('ALL COMPLETE'),
});

jobs$.next('A');
jobs$.next('B');
jobs$.next('C');
jobs$.complete();
~~~

Trình tự log về mặt ý nghĩa:

~~~text
START A
RESULT DONE A
END A
START B
RESULT DONE B
END B
START C
RESULT DONE C
END C
ALL COMPLETE
~~~

`defer` có ý nghĩa ở ví dụ này: log `START` chỉ chạy khi **inner thực sự được subscribe**. B và C chưa bắt đầu khi A còn hoạt động. `finalize` được gọi lúc mỗi inner kết thúc/teardown; nó không riêng để báo thành công.

Ở đoạn code, `jobs$.complete()` chỉ làm nguồn ngoài ngừng nhận lệnh mới. `concatMap` vẫn xử lý B và C đã xếp hàng rồi mới complete kết quả cuối. Nếu thay `jobs$.complete()` bằng việc unsubscribe consumer trước khi hết công việc, các công việc đang chờ sẽ không tiếp tục được xử lý bởi subscription đó.

## 4. Hợp đồng của concatMap: thứ tự, concurrency và completion

Để dùng `concatMap` đúng, cần phân biệt năm đặc tính.

### 4.1. Độ đồng thời bằng một

Với cùng một subscription, tại một thời điểm `concatMap` chỉ giữ **một inner subscription đang hoạt động**. Nguồn ngoài có thể phát thêm nhiều giá trị, nhưng những giá trị ấy được chờ đến lượt.

### 4.2. Hàng đợi theo thứ tự emission của nguồn ngoài

Nếu nguồn ngoài đã phát A, B, C vào pipeline, thứ tự xử lý là A → B → C. Đây là **thứ tự đến toán tử `concatMap`**, không nhất thiết là thứ tự thao tác gốc nếu trước đó có `debounceTime`, `filter`, `throttleTime` hoặc một nguồn đã tái sắp xếp sự kiện.

### 4.3. Chờ inner complete

Một inner phát kết quả `next` vẫn có thể **chưa complete**. Khi đó, inner tiếp theo tiếp tục phải chờ. Một nguồn như `interval(1000)` mặc định không complete; nếu return trực tiếp từ `concatMap` thì mọi công việc phía sau có thể kẹt.

### 4.4. Nguồn ngoài complete không hủy hàng đợi còn lại

Khi outer source complete, `concatMap` tiếp tục hoàn thành inner hiện tại và các công việc đã được xếp hàng. Kết quả cuối mới complete khi không còn công việc pending và inner cuối đã complete.

### 4.5. Error và unsubscribe có thể kết thúc luồng

Nếu inner phát `error` không được xử lý, `concatMap` đẩy lỗi ra ngoài, kết thúc subscription và các công việc còn chờ sẽ không được chạy. Nếu consumer unsubscribe, inner hiện tại bị teardown và các lệnh queued không được thực hiện tiếp trong subscription đó.

| Tình huống | Điều gì xảy ra trong pipeline? |
|---|---|
| A đang chạy, B đến | B đợi |
| A phát `next` nhưng chưa `complete` | B tiếp tục đợi |
| A complete | B bắt đầu |
| Outer complete lúc A đang chạy, B đang chờ | A rồi B vẫn được xử lý; output complete sau B |
| A báo lỗi không `catchError` | Output error; B không chạy |
| A báo lỗi được xử lý **bên trong inner** thành kết quả rồi complete | B vẫn có thể chạy |
| A không bao giờ complete hoặc error | B có thể bị giữ chờ vô hạn |
| Consumer unsubscribe khi A đang chạy | Teardown A; hàng đợi của subscription đó dừng |

Từ đó có một quy tắc kiểm tra trước khi dùng: **inner Observable có bảo đảm hoàn tất hoặc chuyển sang trạng thái lỗi có thể xử lý không?** Nếu không, chính sách tuần tự có thể biến thành điểm nghẽn.

## 5. So sánh concatMap với mergeMap, switchMap và exhaustMap

Bốn toán tử cùng nhận outer value và tạo inner Observable, nhưng cách xử lý sự kiện mới trong lúc công việc cũ chưa xong khác nhau.

| Toán tử | Khi inner A chưa xong mà outer phát B | Thứ tự / hành vi | Trường hợp phù hợp |
|---|---|---|---|
| `concatMap` | **Xếp B chờ**, không hủy A | A rồi B; giữ các lệnh đã nhận | Lưu nhiều thao tác cần thực hiện tuần tự |
| `mergeMap` | Có thể **chạy B song song** với A | Thứ tự hoàn tất có thể khác thứ tự nhận | Công việc độc lập, không yêu cầu thứ tự |
| `switchMap` | **Unsubscribe A**, chuyển sang B | Quan tâm inner của lệnh mới nhất | Tìm kiếm và bộ lọc chỉ cần kết quả mới |
| `exhaustMap` | **Bị bỏ qua B** khi A đang chạy | Chấp nhận lệnh đầu, chờ hoàn tất rồi mới nhận lệnh tiếp theo | Ngăn bấm gửi trùng khi đang xử lý |

`mergeMap(project, 1)` có thể cho ngữ nghĩa tuần tự gần với `concatMap` trong RxJS, nhưng tên `concatMap` diễn đạt mục tiêu nghiệp vụ rõ ràng hơn.

Không có toán tử nào tự quyết định “lệnh cũ có quan trọng không”. Hãy phân loại:

- **Mọi thao tác đã chấp nhận phải được thực hiện, theo thứ tự:** cân nhắc `concatMap`.
- **Mọi công việc đều độc lập, có thể chạy cùng lúc:** cân nhắc `mergeMap`.
- **Chỉ kết quả truy vấn mới nhất còn ý nghĩa:** cân nhắc `switchMap`.
- **Trong lúc gửi, mọi lần nhấn mới đều không có ý nghĩa:** cân nhắc `exhaustMap`.

Một chi tiết hay bị hiểu sai: `concatMap` **không phải** giải pháp “hủy request cũ khi có từ khóa mới”. Nó làm ngược lại: giữ request cũ đến khi kết thúc, rồi mới xử lý request mới. Đối với live search, điều đó có thể khiến kết quả bị trễ và phải chờ các truy vấn đã lỗi thời.

## 6. Ví dụ Angular: lưu bản nháp theo từng lần bấm

Giả sử ứng dụng có API `POST /api/drafts/current/save` nhận một snapshot bản nháp và trả về JSON như `{ "revision": 12 }`. Yêu cầu sản phẩm: **mỗi lần nhấn Lưu đã được chấp nhận phải gọi API, theo đúng thứ tự nhấn**. Người dùng có thể sửa nội dung giữa các lần nhấn.

Một thiết kế rõ ràng là:

1. Signals giữ giá trị hiện tại của ô tiêu đề và nội dung.
2. Mỗi lần nhấn Lưu tạo **snapshot bất biến theo thời điểm nhấn** và phát một sự kiện.
3. `concatMap` lần lượt gửi các snapshot đến `HttpClient`.
4. Mỗi request phát kết quả `saving/saved/error` cho giao diện qua `toSignal`.
5. Mỗi lỗi được chuyển thành state trong inner để hàng đợi có thể tiếp tục xử lý snapshot kế tiếp.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  concatMap,
  map,
  of,
  startWith,
} from 'rxjs';

interface DraftSnapshot {
  title: string;
  body: string;
}

interface SaveState {
  status: 'idle' | 'saving' | 'saved' | 'error';
  title?: string;
  revision?: number;
  message?: string;
}

@Component({
  selector: 'app-draft-editor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="draft-title">Tiêu đề</label>
    <input
      id="draft-title"
      [value]="title()"
      (input)="onTitleInput($event)"
    />

    <label for="draft-body">Nội dung</label>
    <textarea
      id="draft-body"
      [value]="body()"
      (input)="onBodyInput($event)"
    ></textarea>

    <button type="button" (click)="requestSave()">
      Lưu bản hiện tại
    </button>

    @switch (latestSave().status) {
      @case ('idle') {
        <p>Chưa gửi yêu cầu lưu.</p>
      }
      @case ('saving') {
        <p role="status">Đang xử lý: {{ latestSave().title }}</p>
      }
      @case ('saved') {
        <p>
          Đã xử lý lần lưu "{{ latestSave().title }}"
          với revision {{ latestSave().revision }}.
        </p>
      }
      @case ('error') {
        <p role="alert">
          Lần lưu "{{ latestSave().title }}" bị lỗi:
          {{ latestSave().message }}
        </p>
      }
    }
  `,
})
export class DraftEditorComponent {
  private readonly http = inject(HttpClient);
  private readonly saveRequests = new Subject<DraftSnapshot>();

  readonly title = signal('');
  readonly body = signal('');

  readonly latestSave = toSignal(
    this.saveRequests.pipe(
      concatMap((snapshot) =>
        this.http.post<{ revision: number }>(
          '/api/drafts/current/save',
          snapshot
        ).pipe(
          map((response): SaveState => ({
            status: 'saved',
            title: snapshot.title,
            revision: response.revision,
          })),
          startWith<SaveState>({
            status: 'saving',
            title: snapshot.title,
          }),
          catchError(() =>
            of<SaveState>({
              status: 'error',
              title: snapshot.title,
              message: 'Lưu bản nháp thất bại.',
            })
          )
        )
      )
    ),
    { initialValue: { status: 'idle' } as SaveState }
  );

  onTitleInput(event: Event): void {
    this.title.set((event.target as HTMLInputElement).value);
  }

  onBodyInput(event: Event): void {
    this.body.set((event.target as HTMLTextAreaElement).value);
  }

  requestSave(): void {
    // Tạo snapshot riêng tại thời điểm click.
    this.saveRequests.next({
      title: this.title(),
      body: this.body(),
    });
  }
}
~~~

Ví dụ dùng cú pháp điều khiển luồng template mới của Angular. Ứng dụng cần cấu hình `provideHttpClient()` và API đúng hợp đồng trả `revision`. Đoạn code minh họa chính sách một hàng đợi lưu theo một component; việc hiển thị số lượng request chờ, retry hoặc lưu bền vững khi điều hướng là nhu cầu bổ sung cần thiết kế riêng.

### Tại sao tạo snapshot ngay trong `requestSave()`?

Giả sử người dùng nhấn Lưu với nội dung A, sửa thành B rồi nhấn Lưu lần nữa. Nếu hàng đợi chỉ giữ một tín hiệu “cần lưu” và đọc `this.body()` **khi request B bắt đầu**, lúc ấy có thể body đã đổi thành C. Ta sẽ đánh mất dữ liệu đúng thời điểm nhấn B.

Trong ví dụ, `next({ title: this.title(), body: this.body() })` tạo object mới chứa hai giá trị chuỗi. Bản snapshot A và B đã nằm trong các lần phát riêng, nên thời gian đợi hàng đợi không làm chúng tự thay đổi. Với dữ liệu lồng nhau như mảng object hoặc file, cần **sao chép bất biến phù hợp với kiểu dữ liệu**, vì object ngoài mới chưa chắc bảo vệ được tham chiếu nằm bên trong.

### Trạng thái hiển thị có ý nghĩa gì?

`latestSave` biểu diễn **kết quả của request đang chạy hoặc vừa kết thúc gần nhất**. Nếu B và C đang chờ, kết quả A thành công **không** có nghĩa “mọi thay đổi mới nhất trong editor đã được lưu”. Nếu nghiệp vụ cần dòng trạng thái tổng quát “Đã lưu tất cả”, phải theo dõi rõ hàng đợi, phiên bản snapshot hoặc số lượng thao tác pending và chỉ xác nhận khi mọi yêu cầu liên quan đã thành công.

Với mỗi request, `startWith` phía trong `concatMap` phát `saving` khi request ấy **bắt đầu đến lượt**, không phải khi người dùng nhấn. Điều này tránh thông báo “Đang lưu B” khi thực tế A vẫn đang hoạt động.

### Vì sao `catchError` nằm bên trong `concatMap`?

Một lỗi HTTP được biến thành `{ status: 'error', ... }` của **request đó**. Inner hoàn tất bằng một giá trị trạng thái, nên `concatMap` tiếp tục request kế tiếp. Nếu dùng `catchError` ngoài toàn bộ chuỗi, nó có thể kết thúc subscription của hàng đợi sau một lỗi và các lệnh chờ sẽ không chạy.

Điều đó **không tự quyết định có nên bỏ qua lỗi rồi lưu B hay không**. Với cập nhật từng bước phụ thuộc nhau, thao tác B có thể không còn hợp lệ sau khi A thất bại. Khi đó phải thiết kế chính sách dừng, rollback, retry hoặc đồng bộ lại với server. Ví dụ chọn chính sách “đánh dấu lỗi từng snapshot và tiếp tục”, phù hợp với các lệnh ghi **snapshot đầy đủ độc lập**.

## 7. concatMap với Reactive Forms: autosave có điều kiện

Ở chế độ **tự động lưu** sau khi người dùng ngừng gõ, dữ liệu phát sinh từ `FormGroup.valueChanges` là luồng dài hạn. Mỗi snapshot sau một khoảng debounce tạo ra một HTTP request hữu hạn. `concatMap` làm cho những request được chấp nhận này chạy lần lượt.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { FormGroup, FormControl } from '@angular/forms';
import {
  catchError,
  concatMap,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
} from 'rxjs';

interface DraftSnapshot {
  title: string;
  body: string;
}

// Giả định http: HttpClient đã được inject.
const form = new FormGroup({
  title: new FormControl('', { nonNullable: true }),
  body: new FormControl('', { nonNullable: true }),
});

const autosave$ = form.valueChanges.pipe(
  // Chụp dữ liệu ngay khi nguồn phát, tránh đọc lại quá muộn.
  map((): DraftSnapshot => ({ ...form.getRawValue() })),
  debounceTime(400),
  distinctUntilChanged(
    (a, b) => a.title === b.title && a.body === b.body
  ),
  concatMap((snapshot) =>
    http.post('/api/drafts/current/save', snapshot).pipe(
      map(() => ({ status: 'saved' as const, snapshot })),
      catchError(() =>
        of({ status: 'error' as const, snapshot })
      )
    )
  )
);
~~~

Consumer có thể dùng `toSignal(autosave$, { initialValue: ... })` hoặc `AsyncPipe` để tạo subscription theo vòng đời view. Ví dụ chỉ định nghĩa pipeline, chưa tự động chạy khi chưa có subscriber.

Đoạn code có ba chính sách khác nhau:

- `debounceTime(400)` **loại bỏ các emission trung gian trong một đợt gõ nhanh**. Do đó, autosave không cam kết lưu mọi ký tự hoặc mọi `valueChanges`, chỉ các snapshot sau khoảng yên 400 ms.
- `distinctUntilChanged(...)` bỏ qua hai snapshot liên tiếp có nội dung giống nhau.
- `concatMap` cam kết **các snapshot đã đi qua hai bộ lọc** được gửi tuần tự.

Vì debounce nằm **trước** `concatMap`, nó giảm số lệnh cần xếp hàng, nhưng không giới hạn hoàn toàn backlog nếu người dùng thay đổi lâu dài nhanh hơn tốc độ server xử lý. Nếu yêu cầu sản phẩm chỉ cần **snapshot cuối cùng**, việc xếp mọi snapshot trung gian có thể không cần thiết; hãy cân nhắc chiến lược hủy/thay thế hoặc hợp nhất hàng đợi có chủ đích.

### Trường hợp form thay đổi nhanh và request cũ còn chạy

Giả sử A được gửi sau debounce, rồi người dùng sửa thành B và C. Trong khi A đang chạy, B và C có thể lần lượt đi qua pipeline và chờ. Nếu mỗi response mất vài giây, dữ liệu mới nhất **chưa thể lưu ngay** vì phải đợi các snapshot trước. Đó là hệ quả của chính sách bảo toàn từng thao tác, không phải lỗi của `concatMap`.

Hãy xác định với sản phẩm: người dùng cần **mọi snapshot được ghi theo thứ tự** hay chỉ cần **bản nháp cuối cùng đúng**? Trả lời câu hỏi đó trước khi chọn toán tử.

## 8. Inner Observable phải có điều kiện hoàn tất

Điểm dễ gây treo hàng đợi nhất là dùng một inner Observable **không bao giờ complete**.

~~~typescript
import { Subject, concatMap, interval } from 'rxjs';

const commands$ = new Subject<string>();

const stalled$ = commands$.pipe(
  concatMap((id) =>
    interval(1_000) // Phát 0, 1, 2, ... và không tự complete.
  )
);

// Nếu commands$ phát A rồi B và đã subscribe stalled$:
// A tạo interval kéo dài mãi; B không bao giờ bắt đầu.
~~~

Để xử lý tuần tự, mỗi đơn vị công việc phải có ranh giới kết thúc. Một cách minh họa là `take(3)`:

~~~typescript
import { Subject, concatMap, interval, map, take } from 'rxjs';

const commands$ = new Subject<string>();

const finite$ = commands$.pipe(
  concatMap((id) =>
    interval(1_000).pipe(
      take(3),
      map((tick) => ({ id, tick }))
    )
  )
);
~~~

Bây giờ mỗi inner phát ba giá trị rồi complete, nên công việc kế tiếp có thể bắt đầu. Với API thực tế, không thêm `take(3)` tùy tiện; hãy lấy **sự kiện kết thúc theo giao thức**, chẳng hạn HTTP response, hoàn thành upload, hoặc một tín hiệu nghiệp vụ rõ ràng.

### Khi inner HTTP treo hoặc server phản hồi chậm

`HttpClient` ở chế độ body response thông thường phát response rồi complete, nhưng request có thể bị trì hoãn bởi mạng hoặc hạ tầng. Khi mỗi inner mất quá lâu, các công việc còn lại dồn hàng.

Có thể thêm thời hạn:

~~~typescript
import {
  catchError,
  concatMap,
  map,
  of,
  timeout,
} from 'rxjs';

// commands$: Observable<SaveCommand>
// api.save(command): Observable<SaveReceipt>
const results$ = commands$.pipe(
  concatMap((command) =>
    api.save(command).pipe(
      timeout({ first: 8_000 }),
      map((receipt) => ({
        kind: 'success' as const,
        command,
        receipt,
      })),
      catchError(() =>
        of({ kind: 'failure' as const, command })
      )
    )
  )
);
~~~

`timeout({ first: 8_000 })` giới hạn thời gian **chờ emission đầu tiên** của mỗi inner. Với một HTTP body response, đó thường cũng là mốc chờ phản hồi. Nhưng với inner phát **các sự kiện tiến độ liên tục rồi chưa complete**, timeout cho giá trị đầu tiên **không giới hạn tổng thời gian**: lúc ấy cần điều kiện hoàn tất hoặc deadline riêng.

Timeout chỉ dừng việc chờ ở phía client khi pipeline lỗi và teardown. Nó không bảo đảm đã hủy được một giao dịch ghi trên server; nếu tự động gửi lại, cần thiết kế cách nhận diện request và tránh ghi trùng.

## 9. Lỗi: tiếp tục hàng đợi hay dừng theo nghiệp vụ?

So sánh hai cách đặt `catchError`.

### Sai với yêu cầu “một request lỗi nhưng các request sau vẫn chạy”

~~~typescript
import { catchError, concatMap, of } from 'rxjs';

// Khi api.save(A) error, source kết quả bên ngoài kết thúc
// bằng fallback của catchError; những công việc queued bị mất.
const stoppedAfterError$ = commands$.pipe(
  concatMap((command) => api.save(command)),
  catchError(() => of({ status: 'failed' }))
);
~~~

`catchError` bên ngoài thay toàn bộ Observable bằng fallback. Vì fallback `of(...)` complete, pipeline gốc không còn nghe các command sau đó.

### Đúng với yêu cầu “đánh dấu lỗi từng request và tiếp tục”

~~~typescript
import { catchError, concatMap, map, of } from 'rxjs';

const continueAfterError$ = commands$.pipe(
  concatMap((command) =>
    api.save(command).pipe(
      map((receipt) => ({
        status: 'saved' as const,
        command,
        receipt,
      })),
      catchError(() =>
        of({ status: 'failed' as const, command })
      )
    )
  )
);
~~~

Lỗi của inner A được chuyển thành một emission cho consumer, inner A complete, rồi B bắt đầu.

Điều này hợp lý nếu các lệnh là **snapshot độc lập** và nghiệp vụ chấp nhận báo lỗi từng bản. Với chuỗi thay đổi **phụ thuộc nhau** như “trừ tồn kho” rồi “xác nhận giao hàng”, có thể cần **dừng toàn bộ chuỗi** sau thất bại, bù trừ hoặc chạy lại theo transaction. Đừng cố xử lý mọi lỗi bằng một `catchError(() => of(...))` chung mà không xét tính nhất quán.

### Retry cũng ảnh hưởng đến thứ tự và thời gian chờ

Thêm `retry` bên trong inner giữ nguyên chính sách tuần tự nhưng có thể làm B đợi A rất lâu:

~~~typescript
import { concatMap, retry } from 'rxjs';

const retried$ = commands$.pipe(
  concatMap((command) =>
    api.save(command).pipe(
      retry({ count: 2, delay: 500 })
    )
  )
);
~~~

Đây là thêm tối đa hai lần thử lại sau lần đầu lỗi. Với thao tác ghi, request trước có thể **đã được server xử lý** dù client nhận lỗi do mất kết nối. Vì vậy retry phải đi kèm cơ chế idempotency, khóa yêu cầu hoặc chiến lược kiểm tra lại kết quả theo API, tránh tạo thao tác trùng.

## 10. Khi nào không nên dùng concatMap?

`concatMap` rất hữu ích khi mọi lệnh phải chạy tuần tự, nhưng có những tình huống ngược lại.

| Tình huống | Vấn đề nếu dùng `concatMap` | Phương án thường phù hợp |
|---|---|---|
| Tìm kiếm sản phẩm khi nhập từ khóa mới | Phải đợi các truy vấn cũ trước khi thấy truy vấn mới | `switchMap` |
| Người dùng bấm “Thanh toán” nhiều lần trong lúc request đang chạy | Mỗi click có thể xếp thêm một lần thanh toán | `exhaustMap` cộng cơ chế chống trùng ở backend |
| Tải ảnh thumbnail độc lập | Chạy tuần tự làm giảm thông lượng không cần thiết | `mergeMap` với concurrency phù hợp |
| Đồng bộ form chỉ cần bản mới nhất | Backlog chứa nhiều snapshot đã lỗi thời | Chính sách hủy/thay thế hoặc gộp snapshot có chủ đích |
| Inner là WebSocket hoặc `interval` không complete | Công việc thứ hai bị chờ vô hạn | Thiết kế ranh giới complete hoặc giữ luồng lâu dài ở ngoài |
| Nguồn phát nhanh hơn tốc độ server lâu dài | Queue tăng, độ trễ và bộ nhớ tăng | Giảm tải upstream, giới hạn/batch, queue bền vững |
| Các thao tác phải chống mất mát kể cả sau điều hướng/reload | Queue nằm trong component bị hủy khi component bị phá hủy | Đưa quyền sở hữu ra service/store hoặc backend durable queue |

**Backpressure** là vấn đề cần quan sát: `concatMap` giữ các giá trị outer đang chờ trong hàng đợi nội bộ mà không có cơ chế tự giới hạn số lượng. Nếu 100 lệnh được phát nhanh trong khi mỗi request mất một phút, người dùng có thể chờ rất lâu. Khi nghiệp vụ không thể chấp nhận hàng đợi lớn, cần thiết kế giới hạn và chính sách từ chối, batch hoặc ghi bền vững. Đừng giả định dùng `concatMap` là đã giải quyết mọi vấn đề về tải.

## 11. Vòng đời subscription trong Angular

Trong một component, kết quả `concatMap` thường là **Observable lâu dài** nếu nguồn outer là Subject của thao tác hoặc `FormControl.valueChanges`. Inner HTTP có thể hoàn tất từng lần, nhưng outer vẫn có thể phát lệnh mới.

Ba cách tiêu thụ thường dùng:

| Cách | Phù hợp khi | Teardown |
|---|---|---|
| `AsyncPipe` | Template trực tiếp hiển thị Observable | Angular tự unsubscribe khi view bị hủy |
| `toSignal(...)` | Template muốn đọc trạng thái hiện tại qua Signal | Subscription theo injection context mặc định |
| `takeUntilDestroyed(destroyRef).subscribe(...)` | Cần side effect không thể biểu diễn chỉ bằng template | Angular dọn khi owner bị hủy |

Ví dụ ở mục 6 dùng `toSignal`. Khi component bị hủy, subscription mà `toSignal` tạo được dọn theo vòng đời injection context; inner HTTP đang hoạt động bị unsubscribe, còn những lệnh đang chờ trong queue không được tiếp tục ở subscription ấy.

**Nếu nghiệp vụ yêu cầu chắc chắn hoàn tất tất cả lệnh ngay cả khi người dùng rời route**, pipeline ở phạm vi component không đủ. Có thể chuyển owner của queue thành service ở phạm vi ứng dụng, SignalStore/NgRx Effect hoặc một hệ thống queue bền vững phía server, tùy mức độ bảo đảm cần có. Ngay cả service sống lâu cũng không bảo đảm hoàn thành khi trình duyệt đóng, mất mạng hoặc refresh trang; cần thiết kế cơ chế bền vững để đáp ứng yêu cầu ấy.

### Unsubscribe khác với hoàn tác nghiệp vụ

Với `HttpClient`, unsubscribe thường khiến phía client hủy request đang chờ. Nhưng backend có thể đã nhận và xử lý yêu cầu. `concatMap` chỉ đảm bảo thứ tự **subscribe** các công việc trong một pipeline, không đảm bảo transaction server của A chắc chắn đã commit trước B nếu API trả lời trước khi xử lý nền kết thúc. Hợp đồng response của API phải xác định rõ khi nào một thao tác được xem là hoàn thành.

## 12. Kết hợp với Signals và NgRx

### Signals biểu diễn state, RxJS giữ thứ tự event

Signals hợp với **giá trị hiện tại**: nội dung editor, số lệnh đang chờ, thông báo save gần nhất. Nhưng nếu mỗi click là một sự kiện nghiệp vụ cần xử lý, giữ nó bằng **Subject hoặc nguồn sự kiện rõ ràng** thích hợp hơn dùng một Signal đơn lẻ.

~~~typescript
import { signal } from '@angular/core';
import { Subject } from 'rxjs';

interface SaveCommand {
  snapshot: string;
}

const editorText = signal('');
const saveClicked$ = new Subject<SaveCommand>();

function saveNow(): void {
  saveClicked$.next({ snapshot: editorText() });
}
~~~

Một chuỗi `toObservable(editorText).pipe(concatMap(...))` có thể hữu ích cho state thay đổi, nhưng **không cam kết phát từng lần `signal.set()` đồng bộ liên tiếp** do Angular ổn định hóa giá trị và lập lịch effect. Nếu mọi thao tác phải được giữ nguyên, hãy tạo event rõ ràng tại thời điểm thao tác như `saveClicked$.next(...)`.

Đừng sao chép một snapshot vào nhiều nơi writable (Signal, Subject và Store) mà không xác định nguồn chân lý. Hãy phân biệt **state đang sửa** và **các lệnh ghi đã chấp nhận**.

### NgRx Effects dùng concatMap khi mọi action phải được xử lý lần lượt

Trong ứng dụng có nhiều tính năng, NgRx Store tổ chức thay đổi trạng thái qua action/reducer/selector; Effects có thể quản lý I/O bằng RxJS. `concatMap` trong Effect giúp xếp các action yêu cầu ghi theo thứ tự chúng đến Effect.

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  createActionGroup,
  props,
} from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Observable, catchError, concatMap, map, of } from 'rxjs';

interface DraftSnapshot {
  title: string;
  body: string;
}

interface SaveReceipt {
  revision: number;
}

export const DraftActions = createActionGroup({
  source: 'Draft',
  events: {
    'Save Requested': props<{ snapshot: DraftSnapshot }>(),
    'Save Succeeded': props<{ revision: number }>(),
    'Save Failed': props<{ message: string }>(),
  },
});

@Injectable({ providedIn: 'root' })
export class DraftApi {
  private readonly http = inject(HttpClient);

  save(snapshot: DraftSnapshot): Observable<SaveReceipt> {
    return this.http.post<SaveReceipt>(
      '/api/drafts/current/save',
      snapshot
    );
  }
}

@Injectable()
export class DraftEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(DraftApi);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(DraftActions.saveRequested),
      concatMap(({ snapshot }) =>
        this.api.save(snapshot).pipe(
          map(({ revision }) =>
            DraftActions.saveSucceeded({ revision })
          ),
          catchError(() =>
            of(DraftActions.saveFailed({
              message: 'Không thể lưu bản nháp.',
            }))
          )
        )
      )
    )
  );
}
~~~

Ứng dụng phải đăng ký Effect, chẳng hạn qua `provideEffects(DraftEffects)`, và Store theo cấu hình NgRx đang dùng. Ví dụ minh họa chính sách tuần tự cho **mọi action Save Requested** trong một Effect instance. Reducer nên lưu thông tin kết quả/error và state theo yêu cầu nghiệp vụ; nếu cần liên kết kết quả với từng request, action phản hồi nên mang thêm `requestId` hoặc `revision` thích hợp.

**NgRx không làm request tự động tuần tự:** thứ tự phụ thuộc toán tử được chọn trong Effect. `switchMap` phù hợp cho một số truy vấn đọc mới nhất; `exhaustMap` có thể hợp khi chỉ chấp nhận lệnh đầu; `concatMap` hợp khi muốn thực hiện mọi lệnh theo thứ tự. NgRx SignalStore cũng có thể phối hợp Signals và RxJS methods để duy trì ngữ nghĩa tương ứng.

## 13. Kiểm thử thứ tự bằng các inner Observable do test điều khiển

Không cần đợi HTTP thực tế để kiểm thử `concatMap`. Ta có thể tạo một Subject cho mỗi công việc, phát command A/B/C liên tiếp và **chỉ complete inner khi muốn cho công việc kế tiếp bắt đầu**:

~~~typescript
import {
  Subject,
  concatMap,
  defer,
} from 'rxjs';

describe('concatMap serial execution', () => {
  it('chờ inner complete và giữ thứ tự A, B, C', () => {
    type Command = 'A' | 'B' | 'C';

    const commands$ = new Subject<Command>();
    const inner: Record<Command, Subject<string>> = {
      A: new Subject<string>(),
      B: new Subject<string>(),
      C: new Subject<string>(),
    };

    const started: Command[] = [];
    const results: string[] = [];
    let completed = false;

    const subscription = commands$.pipe(
      concatMap((command) =>
        defer(() => {
          started.push(command);
          return inner[command];
        })
      )
    ).subscribe({
      next: (result) => results.push(result),
      complete: () => { completed = true; },
    });

    commands$.next('A');
    commands$.next('B');
    commands$.next('C');
    commands$.complete();

    // A đã bắt đầu; B, C đang chờ, dù outer đã complete.
    expect(started).toEqual(['A']);
    expect(completed).toBeFalse();

    inner.A.next('A:done');
    inner.A.complete();
    expect(started).toEqual(['A', 'B']);
    expect(results).toEqual(['A:done']);

    inner.B.next('B:done');
    // B đã next nhưng chưa complete => C chưa bắt đầu.
    expect(started).toEqual(['A', 'B']);
    inner.B.complete();

    expect(started).toEqual(['A', 'B', 'C']);
    inner.C.next('C:done');
    inner.C.complete();

    expect(results).toEqual(['A:done', 'B:done', 'C:done']);
    expect(completed).toBeTrue();

    subscription.unsubscribe();
  });
});
~~~

Kiểm thử này chứng minh đồng thời **FIFO**, **chờ completion** và việc outer complete không làm mất hàng đợi đã nhận. Tất cả đều chạy đồng bộ nên không phụ thuộc mạng hoặc `setTimeout`.

### Kiểm thử lỗi mà hàng đợi vẫn tiếp tục

~~~typescript
import {
  Subject,
  catchError,
  concatMap,
  of,
  throwError,
} from 'rxjs';

describe('concatMap error handling', () => {
  it('xử lý lỗi trong inner rồi tiếp tục lệnh sau', () => {
    const commands$ = new Subject<'A' | 'B'>();
    const outputs: string[] = [];

    const sub = commands$.pipe(
      concatMap((command) =>
        command === 'A'
          ? throwError(() => new Error('A failed')).pipe(
              catchError(() => of('A:error'))
            )
          : of('B:ok')
      )
    ).subscribe((value) => outputs.push(value));

    commands$.next('A');
    commands$.next('B');

    expect(outputs).toEqual(['A:error', 'B:ok']);
    sub.unsubscribe();
  });
});
~~~

### Kiểm thử cần có trong Angular

| Kịch bản | Kết quả mong đợi |
|---|---|
| Nhấn Lưu A, B, C trước khi A trả response | Chỉ HTTP A được subscribe/gửi trước; B bắt đầu sau A complete, C sau B |
| A phát dữ liệu `next` nhưng chưa complete | B chưa bắt đầu |
| A lỗi và được `catchError` bên trong inner xử lý | State A báo lỗi; B tiếp tục nếu chính sách cho phép |
| A không hoàn tất | B vẫn đang chờ; timeout/teardown có chính sách rõ ràng |
| Component bị hủy khi A còn chạy | Subscription của component bị dọn, không tiếp tục xử lý B/C trong component |
| Sửa nội dung sau khi đã xếp A, B | Payload A/B vẫn đúng snapshot lúc thao tác được chấp nhận |
| Có retry và server báo lỗi không rõ kết quả | Kiểm tra idempotency, tránh sinh thao tác ghi trùng |
| Queue dài hơn mức cho phép | UI/thành phần điều phối phản hồi đúng chính sách giới hạn hoặc từ chối |

Khi cần kiểm soát thời gian, dùng `TestScheduler` của RxJS. Với Angular HTTP, `HttpTestingController` có thể xác minh thứ tự request thực tế và `flush` từng response để quan sát khi request kế tiếp xuất hiện. Tuy nhiên, kiểm thử Reactivity cốt lõi chỉ cần mô phỏng inner completion như ví dụ trên.

## 14. Các lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Bấm Lưu ba lần nhưng request gửi song song, response đảo thứ tự | Subscribe HTTP riêng từng click hoặc dùng `mergeMap` | Tạo một luồng event với `concatMap` nếu mọi lệnh phải tuần tự |
| Bấm Lưu B nhưng payload lại chứa nội dung C | Đọc Signal/form khi B đến lượt xử lý | Chụp snapshot bất biến ngay lúc event phát |
| Request B không bao giờ bắt đầu | Inner A chưa complete, ví dụ WebSocket/interval | Quy định completion, lọc sự kiện kết thúc hoặc deadline |
| Sau khi A lỗi, B và C đều không chạy | `catchError` đặt ngoài hoặc bỏ xử lý lỗi | Xử lý theo chính sách nghiệp vụ; với tiếp tục, catch trong inner |
| Lưu dữ liệu quá trễ, hàng chờ tăng liên tục | Outer phát nhanh hơn server xử lý | Debounce/coalesce/batch/giới hạn queue khi nghiệp vụ cho phép |
| UI hiển thị “Đã lưu tất cả” dù còn lệnh chờ | Chỉ xem kết quả request hoàn tất gần nhất | Theo dõi pending và phiên bản snapshot |
| Rời màn hình thì B/C không được gửi | Queue thuộc component, bị unsubscribe | Chuyển queue tới owner có vòng đời đủ dài hoặc backend bền vững |
| Hủy request ở client nhưng server vẫn ghi dữ liệu | Nhầm unsubscribe với rollback transaction | Dùng API idempotency/versioning và kiểm tra trạng thái server |
| Dùng concatMap cho live search, kết quả mới xuất hiện muộn | Luôn đợi query cũ hoàn tất | `switchMap` cho mục tiêu chỉ cần query mới nhất |
| Nhấn thanh toán nhiều lần, mọi click đều được xếp hàng | Chọn sai chính sách nhận sự kiện | `exhaustMap` kết hợp ràng buộc chống trùng phía server |

## 15. Bài thực hành: dự đoán hàng đợi và lựa chọn operator

Một màn hình chỉnh sửa cấu hình nhận ba thao tác độc lập tại các thời điểm:

- `t = 0 ms`: người dùng yêu cầu lưu snapshot A.
- `t = 50 ms`: yêu cầu lưu snapshot B.
- `t = 80 ms`: yêu cầu lưu snapshot C.

Giả sử **mỗi request chỉ phát kết quả khi hoàn tất**, và thời gian từ lúc **bắt đầu request** đến lúc complete lần lượt là: A = 300 ms, B = 100 ms, C = 200 ms. Có một subscription duy nhất sử dụng `concatMap`; không có lỗi hay retry.

Hãy trả lời:

1. Request A, B, C bắt đầu ở thời điểm nào?
2. Thứ tự kết quả phát ra thế nào? Nếu outer complete tại `t = 100 ms`, B và C có tiếp tục được chạy không?
3. Nếu B phát kết quả ở `t = 400 ms` nhưng **không complete**, C có bắt đầu không?
4. Nếu A lỗi ở `t = 300 ms` và `catchError` nằm **bên ngoài `concatMap`**, B và C sẽ ra sao? Nếu xử lý lỗi **trong inner A** thì sao?
5. Nếu nguồn ngoài tạo 200 lệnh mỗi giây nhưng mỗi inner mất 2 giây, rủi ro nào xuất hiện?
6. Với ô tìm kiếm chỉ cần kết quả từ khóa mới nhất, có nên dùng `concatMap` không? Với nút thanh toán không được chấp nhận hai lần khi request đang chạy, nên cân nhắc gì?
7. Viết một test chứng minh C chỉ bắt đầu sau khi inner B phát `complete`, kể cả khi B đã phát `next`.

### Đáp án và diễn giải

1. A bắt đầu ngay tại `0 ms` và complete ở `300 ms`. B chờ nên bắt đầu `300 ms` và complete ở `400 ms`. C bắt đầu `400 ms` và complete ở `600 ms`.
2. Kết quả theo thứ tự **A → B → C**. Outer complete tại `100 ms` chỉ ngăn nhận lệnh mới; B và C đã xếp hàng vẫn chạy nếu subscription còn hoạt động.
3. **Không.** `concatMap` đợi inner B complete, không chỉ đợi một `next`. Nếu B không complete, C có thể chờ mãi.
4. `catchError` bên ngoài làm pipeline gốc kết thúc bằng nhánh thay thế; B/C không chạy. Bắt lỗi trong inner A và trả về một Observable hữu hạn cho phép B rồi C tiếp tục, nếu đó là chính sách nghiệp vụ đã chọn.
5. Hàng đợi có thể tăng rất nhanh vì `concatMap` không giới hạn lượng pending. Cần kiểm soát tần suất đầu vào, batch/giới hạn queue hoặc thay đổi kiến trúc nếu mọi lệnh phải bảo toàn bền vững.
6. Tìm kiếm mới nhất phù hợp với `switchMap`; thanh toán cần tránh bấm trùng thường cân nhắc `exhaustMap` và idempotency ở server. `concatMap` có thể xếp nhiều giao dịch thanh toán nếu không chặn từ đầu.
7. Dùng `Subject` cho inner A/B/C, emit A/B/C cùng lúc, gọi `B.next(...)` mà chưa `B.complete()`, rồi xác nhận C chưa được subscribe; sau `B.complete()` mới thấy C bắt đầu. Phần kiểm thử ở mục 13 minh họa trực tiếp.

## 16. Checklist trước khi dùng concatMap trong dự án Angular

- [ ] Mỗi event được nhận có thật sự **phải xử lý** và **phải giữ thứ tự** không?
- [ ] Thứ tự nào quan trọng: thứ tự click, thứ tự giá trị đi qua debounce, hay thứ tự nghiệp vụ trên server?
- [ ] Payload đã được chụp **tại thời điểm thao tác** thay vì lúc request đến lượt chưa?
- [ ] Inner Observable có cơ chế **complete** rõ ràng không?
- [ ] Khi inner lỗi, hệ thống cần **tiếp tục**, **dừng**, **thử lại** hay **bù trừ**?
- [ ] Với request ghi, backend có hợp đồng idempotency/kiểm soát phiên bản phù hợp chưa?
- [ ] Nguồn ngoài có thể phát nhanh hơn tốc độ xử lý không; hàng đợi được quản lý thế nào?
- [ ] Khi component bị hủy, các lệnh chờ có được phép mất hay phải chuyển quyền sở hữu?
- [ ] UI có phân biệt request vừa hoàn thành với trạng thái **toàn bộ queue đã xử lý** không?
- [ ] Đã kiểm thử FIFO, completion, error, teardown và snapshot theo thời điểm chưa?

**Nguyên tắc cốt lõi:** `concatMap` xử lý **mọi sự kiện đã tới nó theo từng lượt**, chờ **inner hiện tại complete** rồi mới subscribe công việc tiếp theo. Đây là lựa chọn phù hợp khi các thao tác bất đồng bộ cần giữ **thứ tự và không chạy chồng**. Khi chỉ cần giá trị mới nhất, cần ngăn sự kiện trùng hoặc muốn song song, hãy đổi chính sách và chọn toán tử tương ứng.

### Tài liệu tham khảo

- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — Higher-order Observables](https://rxjs.dev/guide/higher-order-observables)
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [NgRx — Effects](https://ngrx.io/guide/effects)

