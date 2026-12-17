# Thiết kế event bus có phạm vi rõ và hạn chế phụ thuộc ngầm

Trong Angular, đôi khi một hành động ở component này cần được nhiều component khác trong **cùng một vùng tính năng** quan sát: tài liệu vừa lưu thành công, hộp thông báo hiển thị kết quả, panel hoạt động cập nhật một dòng lịch sử. **Event bus** cho phép bên phát gửi một thông điệp tới các bên nhận đang lắng nghe mà không phải gọi trực tiếp từng thành phần.

Nhưng nếu mọi thành phần đều phát và nhận trên một `Subject` dùng chung cho toàn ứng dụng, ta rất khó biết **ai sở hữu sự kiện, ai đang lắng nghe, thứ tự xử lý là gì và chuyện gì xảy ra khi một subscriber biến mất**. Lợi ích của multicast dễ đổi lấy phụ thuộc ngầm giữa các module.

Bài học thuộc chương **Subject và multicast** của module **ANGULAR_REACTIVE_PROGRAMMING**. Ta sẽ thiết kế event bus bằng **RxJS Subject**, giới hạn phạm vi bằng **Angular dependency injection (DI)**, dùng **Signals** cho trạng thái hiện tại và đối chiếu với **NgRx** khi trạng thái có nhiều bên cùng tham gia.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `Subject` multicast một lần phát tới nhiều subscriber như thế nào và giới hạn của bus lưu trong bộ nhớ.
- Xác định event có ý nghĩa gì, ai được phát, ai được nhận và khi nào event được tạo.
- Cấp bus tại đúng component/feature để hai phiên độc lập không nghe lẫn sự kiện.
- Thiết kế hợp đồng event có kiểu, ẩn quyền gọi `next` và quản lý vòng đời subscription.
- Phân biệt event tạm thời với state cần đọc lại; lựa chọn `output()`, service với Signal, event bus hoặc NgRx phù hợp.
- Kiểm thử số lần phát, nhận của subscriber đến muộn, phạm vi bus và tránh chuỗi event gây vòng lặp.

## 1. Event bus giải quyết điều gì?

Xét màn hình chỉnh sửa tài liệu gồm các phần:

1. **DocumentEditor** thực hiện yêu cầu lưu tài liệu.
2. **DocumentNotifications** hiển thị thông báo “Đã lưu” hoặc “Lưu thất bại”.
3. **DocumentActivityPanel** có thể ghi nhận một dòng hoạt động trên giao diện.

Khi `DocumentEditor` phải gọi `showSuccess()` hoặc `appendActivity()` của các thành phần cụ thể, nó biết quá nhiều về cấu trúc giao diện xung quanh. Một sự kiện `document-saved` cho phép các phần khác tự quyết định có quan tâm hay không.

~~~mermaid
flowchart LR
  A[Người dùng bấm Lưu] --> B[DocumentEditor]
  B --> C[DocumentApi]
  C -->|Xác nhận thành công| B
  B --> D[DocumentFeatureBus]
  D --> E[DocumentNotifications]
  D --> F[DocumentActivityPanel]
~~~

Bus tạo **sự tách biệt về lời gọi**, nhưng không làm biến mất sự phụ thuộc về ý nghĩa. Bên nhận vẫn phải hiểu `document-saved`, và bên phát vẫn cần tuân thủ thời điểm phát. Khi mọi người đều có thể đăng ký bất kỳ event nào, quan hệ phụ thuộc chỉ chuyển từ **một hàm gọi thấy được** sang **những subscription rải rác**.

Vì vậy, chỉ nên dùng event bus nếu có nhu cầu thực sự cho **một nguồn phát và nhiều người quan sát độc lập**, trong một phạm vi được xác định.

### 1.1. Event khác state

Một event mô tả **một lần xảy ra**: “tài liệu X vừa lưu thành công”. Hai lần lưu X liên tiếp là hai event, dù payload giống nhau.

State mô tả **hệ thống đang như thế nào**: “có đang lưu không?”, “tài liệu nào đang mở?”, “lần lưu thành công cuối là lúc nào?”. Người mở màn hình sau thường cần state hiện tại, không nhất thiết cần từng event trước đó.

| Câu hỏi | Event | State |
| --- | --- | --- |
| Ý nghĩa | Điều đã xảy ra vào một lần cụ thể | Giá trị đang có |
| Hai payload giống nhau | Có thể là hai lần có ý nghĩa độc lập | Có thể không đổi về giá trị |
| Người đăng ký đến muộn | Có thể không thấy event cũ | Cần đọc được giá trị hiện tại nếu hợp đồng yêu cầu |
| Ví dụ | `document-saved`, `upload-failed` | `isSaving`, `currentDocument` |
| Công cụ thường dùng | `Subject`, output/action có kiểu | `signal`, `computed`, store/selector |

**Đừng biến bus thành kho state.** Một `Subject` thường không nhớ sự kiện đã phát trước khi listener đăng ký. Nếu panel mở muộn cần biết thời gian lưu cuối cùng, dữ liệu ấy phải có trong Signal/store/API thích hợp.

### 1.2. Event khác command

- **Command**: “hãy lưu tài liệu X”. Nó có thể cần kết quả thành công/thất bại, quyền hạn, retry hoặc xác nhận.
- **Event**: “tài liệu X đã lưu thành công”. Nó thông báo sự thật đã xảy ra; một consumer có thể làm việc bổ sung.

Nếu nút Lưu chỉ gọi `bus.emit('save')` rồi mong rằng **đâu đó** có một subscriber thực hiện API, thao tác cốt lõi sẽ phụ thuộc vào sự tồn tại và vòng đời của subscriber. Với command có người gọi rõ ràng, ưu tiên một service có method trả về Observable/Promise và hợp đồng kết quả. Bus có thể phát **event kết quả** để UI khác quan sát.

## 2. Hiểu đúng `Subject` và multicast

`Subject<T>` vừa có thể nhận `next(value)`, vừa là Observable nhiều subscriber có thể theo dõi. Một lượt phát được gửi cho những subscriber đang hoạt động:

~~~ts
import { Subject } from 'rxjs';

const events = new Subject<string>();

const a = events.subscribe(value => console.log('A:', value));
const b = events.subscribe(value => console.log('B:', value));

events.next('document-saved');
// A: document-saved
// B: document-saved

a.unsubscribe();
events.next('document-save-failed');
// Chỉ B nhận được

b.unsubscribe();
~~~

Đối với `Subject` thông thường, `next` phân phối cho các subscriber hiện có **đồng bộ** trừ khi pipeline phía sau có toán tử thay đổi lịch chạy. `Subject` không tự chờ các tác vụ HTTP của subscriber, không có hàng đợi bền vững và không cam kết giao thành công khi component bị hủy.

| Loại | Subscriber mới thấy gì? | Ứng dụng điển hình |
| --- | --- | --- |
| `Subject<T>` | Những lần `next` từ thời điểm đăng ký trở đi | Event tạm thời không cần phát lại |
| `BehaviorSubject<T>` | Giá trị hiện tại được giữ sẵn, rồi các giá trị tiếp theo | State có giá trị khởi tạo |
| `ReplaySubject<T>` | Một số giá trị trước đó theo cấu hình, rồi giá trị mới | Replay có chủ đích |
| `AsyncSubject<T>` | Giá trị cuối khi nguồn hoàn tất, nếu có | Kết quả cuối của một quá trình |

Không dùng `ReplaySubject(1)` một cách vô thức cho toast “Đã lưu”: component thông báo mở lại có thể nhận **sự kiện lưu cũ** và hiện thông báo trùng. Tương tự, `BehaviorSubject` mang trạng thái hiện tại; không tự trở thành bộ đếm các lần event xảy ra.

Một Observable có thể được multicast qua `share()` hoặc `shareReplay()`. Đó là cách **chia sẻ subscription vào nguồn**; nó không thay thế việc thiết kế hợp đồng event, phạm vi DI và quyền phát.

## 3. Định nghĩa hợp đồng event có kiểu và chủ sở hữu

Trước khi tạo Subject, hãy ghi rõ:

- **Tên và ngữ nghĩa:** `document-saved` nghĩa là API đã xác nhận lưu thành công, không chỉ người dùng vừa bấm Lưu.
- **Bên phát:** thành phần sở hữu việc lưu (hoặc service có trách nhiệm phát sau kết quả).
- **Bên nhận dự kiến:** notifications và panel hoạt động **trong cùng workspace**.
- **Payload tối thiểu:** `documentId`; tránh truyền cả object domain nếu không cần.
- **Vòng đời:** event là thông báo tạm thời; bên nghe đến muộn không được replay.
- **Lỗi:** request lỗi được xử lý trong luồng nghiệp vụ; có thể phát event thất bại, không gọi `error` lên bus.
- **Không có bảo đảm bền vững:** nếu cần ghi lịch sử/audit bền vững, phải có kho lưu riêng.

Dùng **discriminated union** thay cho `any` và tên topic tùy ý:

~~~ts
export type DocumentFeatureEvent =
  | Readonly<{
      type: 'document-saved';
      documentId: string;
    }>
  | Readonly<{
      type: 'document-save-failed';
      documentId: string;
    }>;
~~~

`Readonly` giúp tránh sửa payload ở mức kiểu TypeScript; nó không đóng băng object ở runtime. Nếu payload có object lồng nhau, hãy định nghĩa rõ ai sở hữu dữ liệu hoặc tạo bản sao khi cần.

### Thiết kế bus với API công khai hẹp

~~~ts
import { Injectable } from '@angular/core';
import { Observable, Subject } from 'rxjs';

export type DocumentFeatureEvent =
  | Readonly<{
      type: 'document-saved';
      documentId: string;
    }>
  | Readonly<{
      type: 'document-save-failed';
      documentId: string;
    }>;

@Injectable()
export class DocumentFeatureBus {
  private readonly source = new Subject<DocumentFeatureEvent>();

  readonly events$: Observable<DocumentFeatureEvent> =
    this.source.asObservable();

  documentSaved(documentId: string): void {
    this.source.next({ type: 'document-saved', documentId });
  }

  documentSaveFailed(documentId: string): void {
    this.source.next({ type: 'document-save-failed', documentId });
  }
}
~~~

Mẫu này có bốn tính chất quan trọng:

1. `source` là `private`; người nhận không thể tự gọi `next()`, `error()` hay `complete()` trên nguồn.
2. `events$` chỉ cung cấp API Observable để đăng ký theo dõi.
3. Phương thức `documentSaved` và `documentSaveFailed` nói rõ **nghiệp vụ**, dễ kiểm tra hơn `emit(topic: string, payload: any)`.
4. `@Injectable()` **không có `providedIn: 'root'`**: bus chỉ tồn tại ở injector mà ta chủ động cung cấp trong feature.

Phương thức phát không tự hạn chế **ai được gọi** nếu nhiều thành phần cùng inject bus; vì vậy, vẫn cần quy ước quyền sở hữu publisher. Trong hệ thống lớn, có thể tách interface đọc/ghi hoặc đặt method phát trong service sở hữu nghiệp vụ nếu yêu cầu kiểm soát chặt hơn.

## 4. Cô lập phạm vi bằng Angular DI

Hãy cung cấp bus tại **component vỏ của vùng chỉnh sửa tài liệu**:

~~~ts
import { Component } from '@angular/core';

@Component({
  selector: 'app-document-workspace',
  standalone: true,
  imports: [
    DocumentEditorComponent,
    DocumentNotificationsComponent,
  ],
  providers: [DocumentFeatureBus],
  template: `
    <app-document-editor />
    <app-document-notifications />
  `,
})
export class DocumentWorkspaceComponent {}
~~~

Khi hai component con gọi `inject(DocumentFeatureBus)`, Angular tìm provider gần nhất ở tổ tiên và cấp **cùng instance** của workspace đó.

Nếu giao diện mở **hai workspace độc lập** cạnh nhau, mỗi instance `DocumentWorkspaceComponent` có bus riêng:

~~~text
DocumentWorkspace A                    DocumentWorkspace B
  providers: [DocumentFeatureBus]        providers: [DocumentFeatureBus]
                 |                                      |
              bus A                                  bus B
              /   \                                  /   \
          Editor  Notification                  Editor  Notification
                 |                                      |
       Event chỉ trong A                       Event chỉ trong B
~~~

Đó là bảo đảm về **cấu hình và cây injector**, khác với việc chỉ đặt tên bus là “FeatureBus” rồi khai báo singleton ở root.

### Chọn nơi đặt provider

| Provider | Phạm vi thực tế | Khi nên dùng |
| --- | --- | --- |
| `providers` tại component vỏ | Một instance cho mỗi subtree của component vỏ | Hai tab/workspace độc lập có thể mở đồng thời |
| `providers` tại route | Một instance theo route injector; có thể tồn tại theo cấu hình router và tái sử dụng | Các component trong cùng một vùng route cần trao đổi |
| `providedIn: 'root'` | Thông thường một instance trong root injector | Nhu cầu thật sự mang tính toàn ứng dụng, có hợp đồng global rõ ràng |

**Không mặc định** route provider bị hủy ngay khi rời một màn hình; vòng đời route injector có thể bị ảnh hưởng bởi cấu hình router/tái sử dụng route. Nếu yêu cầu là *mỗi instance UI có bus riêng*, provider ở component vỏ thường dễ chứng minh hơn.

Một dialog/overlay tạo trong injector khác cũng **không tự động** thuộc subtree của workspace chỉ vì nằm gần nó trên màn hình. Nếu dialog cần truy cập feature bus, hãy truyền dữ liệu qua API rõ ràng hoặc cung cấp injector phù hợp, thay vì phụ thuộc vào vị trí hiển thị.

## 5. Ví dụ Angular: lưu tài liệu và phát event kết quả

Trong ví dụ sau, **DocumentApi** sở hữu HTTP; **DocumentEditorComponent** sở hữu việc gọi API và phát thông báo sau khi có kết quả. Giả sử ứng dụng đã cấu hình `provideHttpClient()` và API trả object có `id`.

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  Component,
  DestroyRef,
  Injectable,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';

interface DocumentDraft {
  id: string;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class DocumentApi {
  private readonly http = inject(HttpClient);

  save(draft: DocumentDraft) {
    return this.http.put<{ id: string }>(
      '/api/documents/' + encodeURIComponent(draft.id),
      draft,
    );
  }
}

@Component({
  selector: 'app-document-editor',
  standalone: true,
  template: `
    <button (click)="save()" [disabled]="saving()">
      {{ saving() ? 'Đang lưu...' : 'Lưu tài liệu' }}
    </button>
  `,
})
export class DocumentEditorComponent {
  private readonly api = inject(DocumentApi);
  private readonly bus = inject(DocumentFeatureBus);
  private readonly destroyRef = inject(DestroyRef);

  readonly saving = signal(false);

  save(): void {
    if (this.saving()) return;

    const draft: DocumentDraft = {
      id: 'doc-42',
      title: 'Bản nháp',
    };

    this.saving.set(true);

    this.api.save(draft).pipe(
      finalize(() => this.saving.set(false)),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: result => this.bus.documentSaved(result.id),
      error: () => this.bus.documentSaveFailed(draft.id),
    });
  }
}
~~~

`saving` là **state hiện tại**, nên dùng Signal. `documentSaved(...)` là **event một lần** chỉ phát khi HTTP báo lưu thành công. Nhờ tách trách nhiệm, việc lưu vẫn xảy ra dù không có component nào lắng nghe event.

`takeUntilDestroyed(this.destroyRef)` dọn subscription khi component bị hủy; với `HttpClient`, unsubscribe thường làm hủy request đang xử lý ở client, dù máy chủ có thể đã nhận và thực hiện. `finalize` đưa trạng thái nút về không còn lưu khi subscription kết thúc, kể cả lỗi hoặc hủy. Nếu sản phẩm đòi bảo đảm lưu thành công sau khi người dùng rời màn hình, phải thiết kế vòng đời xử lý và xác nhận ở cấp thích hợp; subscription tại component không tự bảo đảm điều đó.

Bên nhận thông báo:

~~~ts
import {
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-document-notifications',
  standalone: true,
  template: `<p role="status">{{ message() }}</p>`,
})
export class DocumentNotificationsComponent {
  private readonly bus = inject(DocumentFeatureBus);
  private readonly destroyRef = inject(DestroyRef);

  readonly message = signal('');

  constructor() {
    this.bus.events$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => {
      switch (event.type) {
        case 'document-saved':
          this.message.set(
            'Đã lưu tài liệu ' + event.documentId,
          );
          break;
        case 'document-save-failed':
          this.message.set(
            'Không thể lưu tài liệu ' + event.documentId,
          );
          break;
      }
    });
  }
}
~~~

**Cùng một event** có thể được nhiều component trong workspace nghe; mỗi component tự quyết định phản ứng phù hợp. Đoạn code chỉ minh họa một bên nhận. Khi component thông báo bị hủy, subscription dừng. Nếu nó mở lại sau khi event đã xảy ra, `Subject` không phát lại event cũ; đây là hành vi phù hợp cho thông báo tạm thời.

Không đặt `distinctUntilChanged()` một cách tùy tiện trên luồng này: hai lần lưu `doc-42` liên tiếp có thể cần **hai thông báo riêng**, dù `documentId` giống nhau. Việc lọc trùng phải dựa vào ngữ nghĩa nghiệp vụ, không chỉ dựa trên sự bằng nhau của payload.

## 6. Làm phụ thuộc ngầm trở nên nhìn thấy và kiểm soát được

### 6.1. Phân tích quan hệ phát/nhận

Tạo một bảng hợp đồng ngắn cho các event trong feature:

| Event | Publisher | Subscriber dự kiến | Tác động được phép |
| --- | --- | --- | --- |
| `document-saved` | Editor sau API thành công | Notifications, ActivityPanel | Hiển thị phản hồi UI |
| `document-save-failed` | Editor sau API lỗi | Notifications | Hiển thị lỗi cho người dùng |

Nếu một subscriber mới cần **cập nhật kho dữ liệu chính** hoặc gọi API quan trọng, hãy xem lại: liệu đây thực sự là event phụ trợ, hay một phần của workflow cần được đặt trong service/effect có quyền sở hữu rõ?

Khi tra cứu hành vi, người bảo trì cần biết danh sách **bên phát và bên nhận dự kiến**. Với bus của một feature nhỏ, việc liệt kê đó khả thi. Với bus root nhận mọi thông điệp của ứng dụng, điều này nhanh chóng khó duy trì.

### 6.2. Đề phòng vòng phát sự kiện

Một subscriber nghe `document-saved`, phát `refresh-requested`; subscriber khác nghe refresh rồi phát lại `document-saved`. Nếu không có ranh giới, có thể sinh vòng lặp, gọi API lặp hoặc tràn call stack.

~~~mermaid
flowchart LR
  A[document-saved] --> B[Subscriber A]
  B --> C[refresh-requested]
  C --> D[Subscriber B]
  D --> A
~~~

Cách đơn giản để giảm nguy cơ là thiết kế **luồng một chiều**:

~~~text
Command rõ ràng -> Service thực thi -> Event kết quả
                    |                      |
                    v                      v
               State hiện tại        UI observer phụ trợ
~~~

Không dùng một event mơ hồ như `updated` để kích hoạt hành động mà chính nó lại gây `updated`. Khi có workflow thực sự nhiều bước, dùng state machine, effect/command handler hoặc cơ chế điều phối với điều kiện chuyển trạng thái tường minh.

### 6.3. Tách một tác động phụ quan trọng khỏi nhiều subscriber

Nếu hai subscriber cùng nghe `document-saved` rồi đều gọi API ghi nhật ký, một lần lưu có thể tạo **hai bản ghi**. Multicast nghĩa là nhiều bên nhận cùng event; nó **không** cung cấp phối hợp, “exactly once” hay giao dịch phân tán.

Với side effect bắt buộc, nên có **một chủ sở hữu nghiệp vụ**. Khi việc ghi có thể retry hoặc xảy ra trên nhiều thiết bị, cần thêm ID, xác nhận/idempotency phía server. Chỉ nên để các subscriber tự nguyện làm việc phụ như cập nhật giao diện, telemetry không có yêu cầu giao dịch, hoặc trình bày dữ liệu.

### 6.4. Không dùng `error()` để báo lỗi nghiệp vụ lên bus

Nếu gọi `eventSubject.error(error)` khi một API thất bại, `Subject` sẽ đi vào trạng thái lỗi; những người nghe hiện tại nhận lỗi, các lần phát event sau không tiếp tục như trước.

Trong mẫu trên, lỗi được bắt ở **subscription HTTP** của editor và chuyển thành event có kiểu `document-save-failed`. Bus vẫn sống để nhận event khác. Nếu một pipeline tiêu thụ event có thể phát sinh lỗi, xử lý lỗi ở ranh giới pipeline đó để không khiến logic ứng dụng ngoài ý muốn chấm dứt.

### 6.5. Tránh thêm replay chỉ để chữa subscriber đến muộn

Nếu thông báo “Đã lưu” không được hiển thị vì component notification dựng sau thời điểm phát, đừng vội đổi sang `ReplaySubject(1)`. Hãy quyết định yêu cầu thực tế:

- Nếu **không cần thông báo cũ**, có thể chấp nhận việc bỏ qua.
- Nếu cần hiện **trạng thái lưu cuối**, state đó nên được giữ trong Signal/store/API.
- Nếu cần **xử lý mọi event từ trước khi một subscriber xuất hiện**, bus trong bộ nhớ không đủ; cần hàng đợi/lịch sử với chính sách replay, xác nhận và idempotency.

Event **thông báo một lần** và state **giá trị có thể đọc lại** có hai hợp đồng khác nhau.

## 7. Vòng đời subscription và quan sát luồng

Bus thường sống **lâu bằng provider** của nó; subscriber chỉ nên sống **lâu bằng thành phần thực sự dùng event**.

| Cách theo dõi | Đặc điểm vòng đời | Dùng khi |
| --- | --- | --- |
| `events$.subscribe(...)` | Phải dọn thủ công hoặc thêm toán tử lifecycle | Có callback/tác động phụ rõ ràng |
| `events$.pipe(takeUntilDestroyed(destroyRef))` | Dừng khi ngữ cảnh `DestroyRef` bị hủy | Handler trong component/directive/service có vòng đời DI |
| `AsyncPipe` | Angular tự subscribe/unsubscribe theo view | Hiển thị trực tiếp Observable trong template |
| `toSignal(events$, ...)` | Subscribe ngay khi tạo và giữ giá trị mới nhất | Cần state được chuyển từ luồng, nếu sự kiện có ngữ nghĩa state phù hợp |

**Cẩn thận với `toSignal` cho event bus:** `toSignal` giữ **giá trị gần nhất** để đọc như state, nên bản thân nó không thích hợp để thực hiện tác động **một lần cho mỗi event** bằng `effect` trên giá trị hiện tại. Hai event giống nhau hoặc nhiều lần phát trong một chu kỳ cập nhật có thể không tạo ra hai lượt side effect tương ứng. Nếu cần tiếp nhận từng lần, xử lý trực tiếp stream bằng subscription có lifecycle.

Nếu một component đăng ký lại nhiều lần trong handler hoặc mỗi khi view cập nhật, cùng một event có thể đến **nhiều callback**. Nên thiết lập subscription tại một điểm có chủ ý (constructor hoặc khởi tạo tương đương), và kiểm tra số subscription khi test.

Với lượng event lớn, `Subject` không tự có chiến lược backpressure. Những subscriber làm công việc bất đồng bộ cần chọn `concatMap`, `mergeMap` (có thể giới hạn concurrency), `switchMap` hoặc `exhaustMap` dựa trên hợp đồng nghiệp vụ. Chọn sai có thể hủy công việc cần giữ, chạy song song ngoài ý muốn hoặc bỏ event hợp lệ.

## 8. Khi nào nên dùng công cụ khác thay event bus?

| Nhu cầu | Hướng triển khai thường phù hợp | Lý do |
| --- | --- | --- |
| Component con báo hành động lên cha | `output()` hoặc `@Output` | Quan hệ được thể hiện ngay trong template |
| Cha truyền dữ liệu xuống con | Input/Signal input | Dữ liệu hiện tại có nguồn rõ |
| Hai component trong feature chia sẻ state hiện tại | Service có `signal` và `computed` | Subscriber đến muộn đọc được state |
| Event UI thoáng qua cho vài sibling trong feature | Subject trong feature bus | Multicast với phạm vi giới hạn |
| HTTP dữ liệu dùng ở nhiều view | Service với cache/luồng chia sẻ có chính sách rõ | Chia sẻ **dữ liệu và vòng đời**, không chỉ event |
| State chung xuyên nhiều feature, cần action/reducer/selector | NgRx Store/Effects hoặc giải pháp state được thống nhất | Quy ước cập nhật state và truy vết rõ hơn |
| Command quan trọng, phải xử lý dù UI đóng | Service/workflow có xác nhận và lưu bền | Subject không thay thế queue hoặc transaction |

### Event bus so với NgRx

NgRx có **action** mang thông điệp có kiểu, nhưng được đặt trong quy trình rõ:

- **Reducer** nhận action và state, trả state mới theo hàm thuần.
- **Selector** đọc state hiện tại hoặc giá trị suy diễn.
- **Effect** xử lý tương tác bất đồng bộ, có thể điều phối bằng RxJS.
- Công cụ devtools/test có thể truy vết action và chuyển trạng thái.

Một singleton `Subject<any>` ở root không tự có các quy ước này. Nếu nhiều feature cùng sở hữu state hoặc quy trình bất đồng bộ liên quan nhau, store và các action/effect chuyên biệt thường dễ kiểm soát hơn một bus global mơ hồ. Tuy nhiên, NgRx cũng không tự bảo đảm một event được xử lý bền vững hoặc chính xác một lần trên server.

### Kết hợp bus với Signals đúng cách

~~~text
Người dùng nhấn Lưu
         |
         v
   DocumentApi.save()
         |
         +--- Thành công: cập nhật state tài liệu (Signal/store)
         |
         +--- Phát event document-saved
                            |
                            +--- Toast trong feature
                            +--- Activity panel nếu đang mở
~~~

State chính (dữ liệu tài liệu, thời gian lưu, trạng thái đang lưu) có **chủ sở hữu rõ ràng**. Event bus chuyển **thông tin sự kiện đã xảy ra** cho các observer phụ trợ. Khi một observer đến sau, nó có thể không nhận toast cũ nhưng vẫn đọc được state tài liệu mới nhất.

## 9. Kiểm thử hợp đồng bus và phạm vi DI

Các ca kiểm thử nên mô tả **hành vi quan sát được**, không chỉ việc một method đã được gọi: phát tới bao nhiêu subscriber, event trùng có còn, subscriber đến muộn có bị replay ngoài ý định, bus khác phạm vi có nhận nhầm không, và subscriber đã hủy có còn hoạt động không.

### 9.1. Multicast, event trùng và unsubscribe

~~~ts
const bus = new DocumentFeatureBus();
const first: string[] = [];
const second: string[] = [];

const subA = bus.events$.subscribe(event => {
  first.push(event.type);
});
const subB = bus.events$.subscribe(event => {
  second.push(event.type);
});

bus.documentSaved('doc-42');
bus.documentSaved('doc-42');

expect(first).toEqual(['document-saved', 'document-saved']);
expect(second).toEqual(['document-saved', 'document-saved']);

subA.unsubscribe();
bus.documentSaveFailed('doc-42');

expect(first).toHaveLength(2);
expect(second).toEqual([
  'document-saved',
  'document-saved',
  'document-save-failed',
]);

subB.unsubscribe();
~~~

Hai lần `documentSaved('doc-42')` là **hai event**. Dùng `distinctUntilChanged` trên payload mà không xét nghiệp vụ có thể làm mất lần phát thứ hai.

### 9.2. Subscriber đến muộn không thấy event cũ

~~~ts
const bus = new DocumentFeatureBus();
const received: DocumentFeatureEvent[] = [];

bus.documentSaved('old');

const subscription = bus.events$.subscribe(event => {
  received.push(event);
});

expect(received).toEqual([]);

bus.documentSaved('new');

expect(received).toEqual([{
  type: 'document-saved',
  documentId: 'new',
}]);

subscription.unsubscribe();
~~~

Kiểm thử này xác nhận lựa chọn **Subject không replay** là có chủ đích. Với state cần giữ lại cho người mở sau, bổ sung bộ lưu state và test riêng.

### 9.3. Hai instance bus không chia sẻ event

~~~ts
const busA = new DocumentFeatureBus();
const busB = new DocumentFeatureBus();

const seenA: string[] = [];
const seenB: string[] = [];

const subA = busA.events$.subscribe(event => {
  seenA.push(event.documentId);
});
const subB = busB.events$.subscribe(event => {
  seenB.push(event.documentId);
});

busA.documentSaved('A-1');

expect(seenA).toEqual(['A-1']);
expect(seenB).toEqual([]);

busB.documentSaved('B-1');

expect(seenA).toEqual(['A-1']);
expect(seenB).toEqual(['B-1']);

subA.unsubscribe();
subB.unsubscribe();
~~~

Đây là **unit test hai instance class**. Để kiểm chứng đúng **cây DI Angular**, dùng `TestBed` tạo hai `DocumentWorkspaceComponent` riêng, lấy bus từ mỗi component injector rồi assert chúng khác nhau. Sau đó xác nhận editor/notifications con cùng nhận bus của workspace tương ứng. Test hiện trên **chưa thay thế** integration test DI.

### 9.4. Thử vòng đời của listener

Tạo một `DocumentNotificationsComponent` trong workspace, phát `document-saved` và xác minh thông báo được cập nhật. Hủy component notification, tiếp tục phát sự kiện rồi kiểm tra rằng callback/tác động phụ liên quan đã dừng. Nếu handler mở HTTP riêng, kiểm thử cả việc dọn đăng ký đó. Với một bus được cung cấp tại component vỏ, hủy toàn bộ workspace phải khiến các listener bên trong kết thúc.

## 10. Checklist thiết kế trước khi đưa vào sản phẩm

| Quyết định | Câu hỏi kiểm tra |
| --- | --- |
| **Phạm vi** | Bus thuộc một component instance, feature hay toàn ứng dụng? Có mở hai instance cùng lúc không? |
| **Tên event** | Tên có diễn đạt một sự thật/ý định cụ thể hay chỉ là “update”? |
| **Nguồn phát** | Ai sở hữu việc phát? Phát sau sự kiện nghiệp vụ nào? |
| **Người nhận** | Ai được nghe? Có subscriber nào âm thầm giữ nhiệm vụ cốt lõi không? |
| **Payload** | Có kiểu rõ, tối thiểu và không chia sẻ dữ liệu mutable ngoài ý định không? |
| **Lỗi** | Lỗi API được xử lý ở luồng nào? Có ai vô tình gọi `error()` lên bus không? |
| **Vòng đời** | Subscriber đến muộn có chấp nhận mất event? Ai dọn subscription? |
| **Trùng/retry** | Payload trùng có phải event riêng? Cần event ID/idempotency ở đâu? |
| **Kiểm thử** | Đã test multicast, cách ly DI, unsubscribe và không replay chưa? |

Dấu hiệu cần xem lại kiến trúc: muốn hiểu một nút Lưu hoạt động thế nào phải tìm khắp codebase để biết service nào đang `subscribe` vào một bus root. Giải pháp là thu nhỏ phạm vi, thiết kế event có kiểu và đưa các bước nghiệp vụ quan trọng về một command handler/service rõ ràng.

## 11. Bài tập tự luyện

**Bài 1 — Chọn phạm vi.** Ứng dụng hiển thị hai vùng chỉnh sửa tài liệu cạnh nhau, mỗi vùng có editor và notifications. Bạn sẽ đặt `providers: [DocumentFeatureBus]` ở đâu để thông báo không đi sang vùng bên cạnh? Vì sao singleton ở root dễ gây lỗi?

**Bài 2 — Event hay state?** Phân loại: (a) một thông báo “Đã lưu” xuất hiện mỗi lần lưu thành công; (b) nút hiển thị “Đang lưu”; (c) thời gian lưu thành công gần nhất cần hiển thị ngay cả khi panel mở muộn. Chọn công cụ phù hợp cho từng trường hợp.

**Bài 3 — Phát hiện phụ thuộc ngầm.** Một component chỉ gọi `bus.emit('update')`. Ba service nghe sự kiện này; một service phát tiếp `update` khi xử lý xong. Nêu ít nhất ba rủi ro và sửa lại cách đặt tên, phạm vi, người sở hữu hoặc luồng dữ liệu.

**Bài 4 — Dự đoán event.** `Subject` phát `document-saved` trước khi subscriber B đăng ký. Sau đó event này được phát lần thứ hai. Subscriber A đăng ký từ đầu. Hỏi A, B nhận mỗi người bao nhiêu event? Nếu đổi thành `ReplaySubject(1)`, việc mở B có thể tạo thông báo sai thế nào?

**Bài 5 — Nghiệp vụ trọng yếu.** Có yêu cầu “mỗi yêu cầu thanh toán được chấp nhận phải được xử lý đúng theo hợp đồng server”. Có nên chỉ phát `payment-requested` lên bus rồi hy vọng một subscriber nào đó gọi HTTP? Đề xuất nơi đặt command handler, cách nhận kết quả, và vai trò của event bus sau khi thanh toán thành công.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Cấp bus tại component **vỏ của mỗi vùng chỉnh sửa** để mỗi instance có injector/bus riêng. Root singleton làm hai vùng có thể nghe event của nhau.
2. (a) Event tạm thời, dùng output hoặc feature bus; (b) State hiện tại, dùng Signal; (c) State cần đọc lại, dùng Signal/store/API.
3. Rủi ro gồm payload mơ hồ, không rõ quyền sở hữu, vòng phát, gọi API lặp, khó test và khó dọn listener. Tạo event cụ thể có kiểu, giảm phạm vi, dùng service cho command và thiết kế luồng một chiều.
4. Với `Subject`: A nhận **2**, B nhận **1**. Với `ReplaySubject(1)`: B có thể nhận lại sự kiện cũ khi vừa subscribe, khiến toast cũ hiện lại.
5. Command thanh toán cần service/handler có kết quả và lỗi rõ ràng, cơ chế xác nhận/idempotency ở server. Bus chỉ nên phát **payment-completed** cho UI observer phụ trợ sau khi hoàn tất.

</details>

## Ghi nhớ

- **Subject giúp multicast, nhưng không tự giải quyết kiến trúc.** Cần hợp đồng event và ranh giới DI.
- **Cấp bus trong feature** nếu event chỉ có ý nghĩa ở feature đó; nhiều instance cần có bus riêng.
- **Giữ Subject private và chỉ công khai Observable**, với phương thức phát có tên và kiểu nghiệp vụ rõ.
- **Event tạm thời khác state hiện tại**: người đăng ký muộn có thể bỏ lỡ event; Signal/store thích hợp để giữ giá trị có thể đọc lại.
- **Dọn subscription** bằng `takeUntilDestroyed`, `AsyncPipe` hoặc cơ chế lifecycle tương ứng; không dùng `toSignal` như bộ đếm side effect cho từng lần phát.
- **Không đưa nghiệp vụ cốt lõi vào subscriber không được bảo đảm tồn tại.** Hãy dùng service/command handler, state store hoặc NgRx khi phạm vi và tính đúng đắn đòi hỏi.

Một event bus được thiết kế tốt giúp các component trong **cùng phạm vi có chủ đích** trao đổi sự kiện mà vẫn truy vết được luồng xử lý. Cách hạn chế phụ thuộc ngầm là chỉ rõ **ai phát, ai nghe, vì sao event tồn tại và khi nào vòng đời của nó kết thúc**.
