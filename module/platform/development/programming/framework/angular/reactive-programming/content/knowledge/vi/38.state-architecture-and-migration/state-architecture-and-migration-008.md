# Quản lý API và khác biệt phiên bản Angular, RxJS, NgRx

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, mục tiêu không chỉ là viết được một pipeline chạy đúng hôm nay, mà còn **giữ được tính đúng đắn khi nâng cấp** Angular, RxJS, NgRx, TypeScript và các thư viện liên quan. Module tập trung vào tổ chức trạng thái/luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử state transitions. Một thay đổi phiên bản có thể tác động cùng lúc đến **API surface, typings, dependency injection, scheduler, lifecycle, cấu hình test và hành vi runtime**.

Bài thuộc chương **Di trú và kiến trúc**, đúng đề mục **“Quản lý API và khác biệt phiên bản Angular, RxJS, NgRx”**. Thay vì ghi một bảng “Angular phiên bản X bắt buộc NgRx phiên bản Y” dễ lỗi thời, ta học cách **xác định phiên bản thực sự trong dự án**, kiểm chứng các ràng buộc tương thích ở đúng nguồn, lập kế hoạch di trú theo từng bước và khóa behavior bằng tests.

Sau bài, bạn có thể:

1. Phân biệt **package version**, **semantic version**, **compatibility contract**, **peer dependency**, **lockfile** và **API maturity**.
2. Kiểm tra Angular CLI/framework/compiler, RxJS, NgRx, TypeScript, Node.js và package manager **đang cài thực tế** thay vì suy đoán từ một snippet.
3. Xây ma trận tương thích có **nguồn bằng chứng và ngày kiểm tra**, không bịa số major/minor.
4. Đọc lỗi dependency resolution và hiểu vì sao không nên chữa bằng `--force` hoặc `--legacy-peer-deps` không có đánh giá.
5. Phân biệt API framework, API thư viện, API công khai của feature và API HTTP/backend.
6. Nhận biết khác biệt Angular theo đời phiên bản: standalone providers, router/forms/HTTP, Signals, `computed`, `effect`, RxJS interop và testing APIs.
7. Giải thích những điểm cần kiểm khi đổi RxJS: import paths, `toPromise`, `firstValueFrom`/`lastValueFrom`, `throwError`, `shareReplay`, retry, completion và concurrency.
8. Phân biệt NgRx Store/Effects, selectors, Entity, SignalStore, ComponentStore; nhận diện provider registration và API import paths theo package đã pin.
9. Cô lập những thay đổi phiên bản trong adapter/facade thay vì lan truyền khắp components.
10. Duy trì state transitions và cancellation semantics khi chuyển từ Observable sang Signal read model.
11. Viết characterization tests cho subscription lifecycle, HTTP cancellation, selectors, Signal effects và NgRx Effects.
12. Thực hiện nâng cấp có baseline, nhánh thử nghiệm, migration schematics, validation gates, rollback và báo cáo.
13. Ghi lại giới hạn bằng chứng: **viết code minh họa không đồng nghĩa package hiện tại đã hỗ trợ hoặc test đã chạy**.

> **Quy tắc chủ đạo:** Phiên bản nào dùng API nào là một **giả thuyết phải được kiểm chứng bằng package đang pin + tài liệu/changelog chính thức + build/test thực tế**. Không coi “đoạn code TypeScript này trông hợp lý” là bằng chứng nó chạy trên mọi Angular/RxJS/NgRx.

## 1. Vì sao version drift nguy hiểm với reactive programming?

Một feature tìm khóa học ban đầu có:

```ts
readonly results$ = this.query$.pipe(
  debounceTime(250),
  distinctUntilChanged(),
  switchMap(query =>
    this.api.search(query).pipe(
      catchError(() => of([]))
    )
  )
);
```

Khi nâng Angular, nhóm muốn render qua Signal:

```ts
readonly results = toSignal(this.results$, {
  initialValue: []
});
```

Cách bổ sung một bridge tại component **có thể hợp lý** nếu phiên bản Angular hỗ trợ API đó và injection context đúng. Nhưng cùng một thay đổi có thể lộ ra các vấn đề:

- `toSignal` subscribe **ngay lúc tạo**, trong khi pipeline cũ chỉ subscribe khi `AsyncPipe` xuất hiện trên view.
- Test cũ chỉ assert `results$` với marble; test mới phải bổ sung lifecycle của Signal/owner.
- Nếu cả template `results$ | async` và `results()` cùng tồn tại, cold HTTP có thể bị subscribe hai lần nếu không có shared source và ownership phù hợp.
- `catchError(() => of([]))` che sự khác biệt giữa “không có kết quả” và “lỗi HTTP”; migration là cơ hội bảo toàn hoặc cải thiện state contract có chủ đích, không tự đổi ngầm.
- Nếu nâng package lệch peer-dependency ranges, TypeScript compile có thể báo lỗi trước cả khi kiểm đến hành vi.

**Version migration** do đó không chỉ là thay imports. Nó là thay đổi một **hợp đồng nhiều tầng**.

### 1.1. Năm tầng hợp đồng

| Tầng | Ví dụ | Kiểu lỗi khi nâng cấp |
| --- | --- | --- |
| Package/engine | Angular, TypeScript, Node, RxJS, NgRx | Peer conflict, compiler không hỗ trợ TypeScript range |
| Public API/type | `toSignal` overload, `provideEffects`, `Store.selectSignal` | Không export symbol, generic inference thay đổi |
| DI/lifecycle | `inject`, `DestroyRef`, route providers | Token không có provider, context sai, duplicate effect |
| Runtime semantics | RxJS cancellation, effect scheduling, shareReplay | Request cũ ghi đè, callback chạy thêm, missing emission |
| Test/tooling | TestBed, HttpTestingController, scheduler, builders | Test sai timing, cấu hình runner lỗi, false positive |

### 1.2. Bốn loại “API” không được trộn

**Framework API:** `signal`, `computed`, `effect`, `provideHttpClient`, `Router` do Angular công bố.

**Library API:** `switchMap` của RxJS, `createSelector`, `createEffect`, `signalStore` của các packages NgRx.

**Feature API:** `CourseFacade.search(query)` do nhóm phát triển tự thiết kế, có thể giữ ổn định qua một lần di trú.

**Backend API:** `GET /api/courses`, status codes, pagination, authentication; nâng Angular không tự nâng contract này.

Một lỗi HTTP 400 do backend thay shape không nên “sửa” bằng nâng NgRx. Ngược lại, lỗi TS “module has no exported member” phải điều tra **installed package export**, không mặc định do server.

## 2. Semantic Versioning: cách đọc và giới hạn

Phiên bản thường có dạng:

```text
MAJOR.MINOR.PATCH[-prerelease]
```

- **MAJOR:** thường báo khả năng có thay đổi phá tương thích.
- **MINOR:** thường thêm feature/API trong hợp đồng SemVer.
- **PATCH:** thường sửa lỗi.

Đó là **quy ước công bố phiên bản**, không bảo đảm tuyệt đối mọi thay đổi runtime chỉ xuất hiện ở major. Đặc biệt với experimental/developer-preview APIs, feature flags hoặc tooling, cần xem **migration guide, API stability và changelog**.

### 2.1. Range trong package manifest khác installed version

```json
{
  "dependencies": {
    "@angular/core": "^A.B.C",
    "rxjs": "~R.S.T",
    "@ngrx/store": "^N.P.Q"
  }
}
```

Đây là **placeholder minh họa**, không phải `package.json` cài được vì các ký tự A/R/N không phải version hợp lệ. Nó nói về **cú pháp range**:

- `^x.y.z` cho phép cập nhật trong range tương thích theo quy tắc SemVer của package manager; với `0.x`, cách tính khác các version đã ổn định.
- `~x.y.z` thường giới hạn hơn, tập trung vào patch updates trong minor đang khai báo.
- Range trong manifest là **điều cho phép**, không phải điều đã được cài.
- Bản nằm trong `package-lock.json`/`pnpm-lock.yaml`/`yarn.lock` là **cây resolution đã khóa** theo package manager tương ứng.

Không điền placeholders vào dự án thật. Khi thực hành, **đọc manifest đang có và lockfile thật**.

### 2.2. `dependencies` vs `peerDependencies`

Một library Angular có thể khai báo:

```json
{
  "peerDependencies": {
    "@angular/core": "<supported-range>",
    "rxjs": "<supported-range>"
  }
}
```

Các strings `<supported-range>` ở đây chỉ là minh họa văn bản, không phải constraints hợp lệ. `peerDependencies` thông báo library **mong đợi host application cung cấp** những gói tương thích nào. Nhiều package manager kiểm tra/chọn peer resolution theo policy riêng.

Vì vậy, “NgRx được phát hành cùng thời điểm Angular” **không thay cho** kiểm tra peer metadata của **đúng phiên bản NgRx** mà bạn định cài.

### 2.3. Pin chính xác hay range?

- Với **ứng dụng deploy**, một lockfile được commit và installation tái lập là điều quan trọng.
- Với **library được publish**, peer ranges phải phản ánh **ma trận đã test**, không bó hẹp tùy tiện vào đúng một patch nếu muốn hỗ trợ rộng.
- Range rộng mà không có CI compatibility matrix có thể cho phép tổ hợp chưa thử.
- Exact pin cho một package không tự đảm bảo toàn cây transitive ổn định nếu lockfile không được sử dụng.

Hãy chọn policy theo **loại dự án**, không chỉ thói quen “luôn dùng dấu ^”.

## 3. Xác định baseline chính xác trước khi nâng

Vì bài không có dữ liệu repository/package lockfile cụ thể từ Prime, chúng ta **không khẳng định Angular/RxJS/NgRx hiện đang ở bản nào**. Thay vào đó, đây là cách nhóm dự án có thể thu thập bằng chứng ở máy phát triển/CI.

### 3.1. Những lệnh có ích (để tham khảo; không chạy trong STEP 4)

```bash
node --version
npm --version

npx ng version

npm ls \
  @angular/core \
  @angular/common \
  @angular/compiler-cli \
  @angular/cli \
  @angular/router \
  @angular/forms \
  rxjs \
  @ngrx/store \
  @ngrx/effects \
  @ngrx/signals \
  typescript
```

**Phụ thuộc môi trường:** các lệnh trên giả định dự án dùng npm, có Node/npm và Angular CLI. Với pnpm/yarn phải dùng công cụ tương ứng; không tự kết luận `npm ls` là lệnh kiểm tra chuẩn cho mọi repository.

### 3.2. Đọc đúng nguồn dữ liệu

| Nguồn | Cung cấp bằng chứng gì? | Không tự bảo đảm |
| --- | --- | --- |
| `package.json` | Direct dependencies và allowed ranges | Tree đã cài chính xác |
| Lockfile | Resolution cụ thể của package manager | Mọi máy đều thật sự cài đúng nếu bỏ qua lockfile |
| `node_modules`/CLI output | Package đang được công cụ nhìn thấy | Một lần cài khác/CI dùng cùng tree |
| `npm view ... peerDependencies` | Metadata publish của package/version | API không có bug runtime |
| Angular compatibility table | Ràng buộc Angular với Node/TypeScript/RxJS | NgRx tự tương thích trên mọi major |
| NgRx release notes/peer metadata | Package NgRx phù hợp/cần migrate gì | Phần app dùng internal API vẫn chạy |
| RxJS API/CHANGELOG | Deprecations, import paths, operators | Subscription ownership của app là đúng |
| App build/tests | Integration hiện tại chạy | Không còn race trong production |

### 3.3. Kiểm tra peer của đúng version

```bash
# Thay VERSION bằng số phiên bản thật đã chọn.
npm view @ngrx/store@VERSION peerDependencies
npm view @ngrx/effects@VERSION peerDependencies
npm view @ngrx/signals@VERSION peerDependencies

npm view @angular/core@VERSION peerDependencies
npm view @angular/compiler-cli@VERSION peerDependencies
```

Nếu một package không được cài hoặc tên package/subpath khác ở version đó, hãy xác minh thông qua registry và release notes thay vì mặc định “phải có @ngrx/signals ở mọi phiên bản”.

### 3.4. Nhiều bản cùng xuất hiện trong dependency tree

`npm ls` có thể báo nested/duplicated packages hoặc unresolved peers. Cần trả lời:

1. Các direct `@angular/*` có được align theo policy Angular yêu cầu?
2. Compiler/CLI/build packages có tương thích với Angular framework?
3. NgRx `@ngrx/store/effects/entity/router-store/devtools/signals` nào thực sự dùng?
4. RxJS range có giao với Angular support range và các thư viện khác?
5. TypeScript/Node đang dùng có thuộc range Angular yêu cầu?
6. Có transitive library chặn upgrade do peer constraints?
7. Production build/SSR và test runner có dùng cùng lockfile?

**Đừng sửa bằng cách xóa lockfile vô điều kiện** rồi để công cụ chọn lại cả tree mà không ghi chép diff.

## 4. Ma trận tương thích có nguồn, không bịa phiên bản

### 4.1. Mẫu ma trận thực hành

| Thành phần | Phiên bản hiện tại | Phiên bản mục tiêu | Nguồn xác minh | Trạng thái |
| --- | --- | --- | --- | --- |
| Angular core/common/router/forms | Chưa đọc | Chưa chốt | Lockfile + Angular docs | Cần điền |
| Angular CLI/compiler-cli | Chưa đọc | Chưa chốt | `ng version` + compatibility | Cần điền |
| TypeScript | Chưa đọc | Chưa chốt | Angular compatibility page | Cần điền |
| Node.js | Chưa đọc | Chưa chốt | Angular compatibility page | Cần điền |
| RxJS | Chưa đọc | Chưa chốt | Angular compatibility + RxJS docs | Cần điền |
| NgRx Store/Effects | Chưa đọc | Chưa chốt | NgRx peerDependencies + release notes | Cần điền |
| NgRx SignalStore/ComponentStore | Chưa đọc | Chưa chốt | Package exports và changelog | Nếu dùng |
| Router testing/HTTP testing | Chưa đọc | Chưa chốt | Angular API + local compiler | Cần test |
| SSR/hydration/zone integration | Chưa đọc | Chưa chốt | Angular docs + integration tests | Nếu dùng |

Mẫu này **không giả vờ có kết quả**. “Chưa đọc” là một trạng thái trung thực trong bài học vì không được truy cập project package metadata.

### 4.2. Nên ghi thêm cột version + ngày chứng thực

Một “bảng tương thích” không có ngày và link nguồn dễ trở nên sai khi các package phát hành minor/patch. Để sử dụng làm hồ sơ migration:

```text
Reviewed at: YYYY-MM-DD
Source: chính xác tài liệu/registry release
Installed versions: từ lockfile/CLI
Target versions: mục tiêu được phê duyệt
Peer constraints: chép từ metadata đúng version
Build/test evidence: CI build ID / test report
Owner: người rà soát
Decision: supported / blocked / needs test
```

Không điền “đã hỗ trợ” chỉ vì `npm install` trả exit code 0. Dependency resolution thành công không xác nhận mọi API và semantics đều tương thích.

### 4.3. NgRx major không tự động bằng Angular major trong mọi hoàn cảnh

NgRx thường đồng hành với Angular nhưng không nên tự viết công thức **“NgRx major luôn bằng Angular major”** mà bỏ qua release metadata. Đúng hơn:

1. Xác định target Angular support.
2. Xác định những package NgRx sử dụng (Store, Effects, Entity, Signals, ComponentStore...).
3. Tra **mỗi package version** và peerDependencies.
4. Chọn release NgRx/changelog chính thức phù hợp với target.
5. Test ngrx provider/store/action/selectors/effects tại version đã pin.

## 5. Lược đồ phụ thuộc: Angular, RxJS, NgRx và Toolchain

```text
                    Node.js (runtime/build tools)
                              │
                    package manager + lockfile
                              │
                     TypeScript compiler
                              │
             Angular CLI / compiler / framework
                              │
                  ┌───────────┴────────────┐
                  │                        │
            RxJS Observables           Angular Signals
                  │                        │
              operators               computed/effect
                  │                        │
                  └──────────┬─────────────┘
                             │
                       Angular application
                             │
               NgRx Store / Effects / Signals
                             │
                      Feature state + HTTP
```

Sơ đồ mô tả quan hệ khái niệm, không phải `npm dependency graph` thật. NgRx Effects dùng RxJS và Angular DI, còn NgRx SignalStore dùng Angular Signals; cụ thể từng package/subpath phụ thuộc phiên bản.

### 5.1. Compiler và type inference cũng là behavior

Một bản nâng TypeScript trong support range có thể làm overload resolution lộ lỗi trước đây chưa thấy, nhất là với generics:

```ts
const state = toSignal(course$, {
  initialValue: null
});
```

Type của `state()` thường bao gồm `null` nếu initialValue null. Khi chuyển sang:

```ts
const state = toSignal(course$, {
  requireSync: true
});
```

bạn đã thay **hợp đồng runtime** (nguồn phải emit đồng bộ) và type inference; không chỉ “loại bỏ null cho gọn”. Với HTTP cold stream không emit ngay, cấu hình yêu cầu sync sẽ không phù hợp.

Tính sẵn có và signature của `requireSync` phải kiểm theo installed `@angular/core/rxjs-interop`.

### 5.2. Lỗi compile sau upgrade không luôn là lỗi của thư viện

Có thể là app đang:

- Dùng private API/`ɵ...` của Angular.
- Import từ internal file paths không được export chính thức.
- Sử dụng deprecated overload/operator trong RxJS.
- Trộn versions NgRx packages.
- Dựa vào side effect của test timing/scheduler cũ.
- Đưa component/providers vào scope khác sau chuyển sang standalone.
- Dùng typings generics quá rộng (`any`) khiến lỗi runtime bị che trước khi di trú.

Giải quyết đúng lớp nguyên nhân thay vì hạ compiler strictness để “xanh”.

## 6. “Public API” và “import path” là hợp đồng cần kiểm

### 6.1. Public exports và internal exports

Dạng import ổn định thường là từ **public entrypoint**:

```ts
import { signal, computed, effect } from '@angular/core';
import { toSignal, takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { switchMap, catchError, shareReplay } from 'rxjs';
import { Store, createSelector } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
```

Danh sách trên là **mẫu khi package/version tương ứng có export những symbols này**. Không áp dụng cho một Angular đời cũ chưa có Signals hoặc NgRx release chưa có API liên quan.

Dạng nguy hiểm là import từ:

```ts
// Ví dụ anti-pattern, không phải đường dẫn khuyên dùng:
import { something } from '@angular/core/src/internal';
import { privateThing } from '@ngrx/store/src/internal';
```

Public entrypoints có compatibility contract rõ hơn; internal paths có thể đổi bất kỳ khi nào, và `package.exports` còn có thể ngăn truy cập trực tiếp.

### 6.2. Chú ý subpath exports

Các API có thể nằm ở package/subpath chuyên biệt:

- `@angular/core/rxjs-interop` thay vì `@angular/core` cho interop.
- `@ngrx/operators` hoặc một NgRx subpath cho helpers theo release cụ thể.
- `@ngrx/signals` và `@ngrx/signals/rxjs-interop` cho những tính năng SignalStore theo version có hỗ trợ.
- `@angular/common/http/testing` cho HTTP testing.
- `@angular/router/testing` cho router harness.

Không tự đoán đường import từ tên method. Nếu TypeScript báo “does not export member”, kiểm **package.json exports + installed declarations + official API của version đã pin**.

### 6.3. Migration không phải thay chuỗi import hàng loạt

Đổi import của `concatLatestFrom` sang package mới chỉ khi **đúng NgRx version** có symbol đó, migration guide yêu cầu và test Effect sau đó pass. Nếu code cũ dùng helper tương tự nhưng semantics khác, một text replacement có thể compile mà vẫn đổi behavior.

## 7. Angular Signals: xem version và API maturity

Không phải Angular version nào cũng có cùng tập Signals API. Khi tài liệu online giới thiệu `linkedSignal`, `resource`, `httpResource` hoặc các overload của `effect`, **đừng mặc định dự án hiện tại có sẵn**.

### 7.1. Nhóm cơ bản và trách nhiệm

```ts
import {
  Component,
  signal,
  computed,
  effect
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-signals-version-example',
  template: `<p>{{ title() }}</p>`
})
export class SignalsVersionExampleComponent {
  readonly selectedId = signal<string | null>(null);

  readonly title = computed(() =>
    this.selectedId() === null
      ? 'Chưa chọn'
      : 'Mã ' + this.selectedId()
  );

  // Effect được tạo trong component injection context.
  private readonly logEffect = effect(() => {
    console.debug('selectedId', this.selectedId());
  });
}
```

Ở đây `effect` được tạo ở **field initializer trong component injection context**, không phải ở top-level script thiếu Angular injector. `signal`/`computed` biểu diễn state/derived value; `effect` có owner và phải được dùng cho side effect thực sự cần thiết.

### 7.2. Không “chữa” mất Observable bằng Signal effect

Mẫu sai:

```ts
// Anti-pattern: effect rerun mở nguồn mới không cleanup.
effect(() => {
  api.getCourse(selectedId()!).subscribe(course => {
    currentCourse.set(course);
  });
});
```

Nếu `selectedId` đổi, subscriptions cũ có thể còn sống. Tính năng `effect` có mặt không biến nó thành `switchMap`. Dùng `effect((onCleanup)=>...)` khi thực sự muốn quản lý resource theo từng lần effect run, hoặc tạo RxJS pipeline latest-only và một `toSignal` tại boundary.

### 7.3. `computed` thuần, không phải async factory

```ts
readonly visibleCount = computed(() =>
  this.courses().filter(c => c.visible).length
);
```

Đây là derived snapshot. Không viết:

```ts
// Sai kiến trúc và có thể bị runtime reactive-context checks:
readonly data = computed(() =>
  toSignal(api.search(this.query()))
);
```

`toSignal` có thể tạo subscription mỗi lần computed đánh giá; còn cần injection context. Dự án cần xử lý async task bằng Observable/Signal resource thích hợp theo **installed version** và chính sách cancellation.

### 7.4. API mới có thể đổi stability và shape

Khi xem một ví dụ dùng `linkedSignal` hoặc `resource`:

1. Xem nó có nằm trong **Angular version hiện tại** không.
2. Xem trạng thái **stable/experimental/developer preview** ở phiên bản đó.
3. Xem signature/option names và điều kiện DI/lifecycle.
4. Kiểm chứng error/loading/cancellation semantics.
5. Test A → B → A và owner destroy với adapter thật.
6. Không nâng toàn app chỉ để dùng một helper mà chưa định lượng lợi ích.

Không phát biểu “resource luôn thay được `switchMap`” vì hai abstraction có contract và maturity khác nhau theo version.

## 8. RxJS interop của Angular: đây là điểm giao dễ lỗi phiên bản

`toSignal` và `toObservable` làm cầu nối giữa Signal và Observable. Chúng có tác dụng trực tiếp tới subscription ownership/scheduling.

### 8.1. `toSignal` tạo **một lần**

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, of } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-course-list',
  template: `
    @if (courses(); as items) {
      @for (course of items; track course.id) {
        <p>{{ course.title }}</p>
      }
    }
  `
})
export class CourseListComponent {
  private readonly api = inject(COURSE_API);

  readonly courses = toSignal(
    this.api.list().pipe(
      catchError(() => of([] as readonly Course[]))
    ),
    { initialValue: [] as readonly Course[] }
  );
}
```

`COURSE_API` là InjectionToken/port giả định cung cấp ở mục 15. `@if/@for` là cú pháp template thuộc các Angular release có hỗ trợ control flow này; với project đời cũ cần kiểm compiler và dùng template phù hợp. Đây là ví dụ **mẫu trong version hỗ trợ**, không tuyên bố đã compile ở repository đang giao.

### 8.2. Cẩn thận eager subscription

`toSignal` subscribe Observable khi tạo bridge. Nếu Observable chứa `HttpClient.get` cold, có thể khởi động HTTP ngay khi component field được initialize. Với `AsyncPipe`, subscribe thường gắn với thời điểm view sử dụng binding. Đây là thay đổi thời điểm khởi động task có thể quan sát được khi migration.

### 8.3. `initialValue` và `requireSync` không cùng mục tiêu

| Cấu hình | Dùng khi | Rủi ro |
| --- | --- | --- |
| `initialValue: null` | Nguồn bất đồng bộ chưa có dữ liệu | Template phải xử lý null |
| `initialValue: []` | UI chấp nhận empty placeholder | Dễ nhầm “chưa load” với “load thành công rỗng” |
| `requireSync:true` | Nguồn chắc chắn emit ngay khi subscribe | HTTP async không đáp ứng; có thể lỗi runtime |
| `manualCleanup` | Có chủ đích giao lifecycle khác owner | Dễ giữ subscription quá lâu nếu không hiểu |
| `equal` option | Ngăn cập nhật bằng custom equality | Deep compare đắt hoặc che updates |

**Khả dụng cụ thể của options** phải theo installed Angular declarations. Nếu không có overload/option đó, sửa theo API release hiện tại thay vì cast `as any` để bypass.

### 8.4. `toObservable` không bảo toàn mọi `set` trung gian

```ts
const searchQuery = signal('');

searchQuery.set('a');
searchQuery.set('an');
searchQuery.set('ang');
```

Nếu tạo `toObservable(searchQuery)`, Angular có thể **coalesce các lần set trước stabilization**; consumer nhận latest value, không chắc ba events. Với search latest-only điều này có thể phù hợp. Nhưng **SaveCommand**, click audit hay thanh toán cần bảo toàn từng sự kiện phải đi qua event source như `Subject`/NgRx Actions, không qua một Signal snapshot rồi mong replay đầy đủ.

### 8.5. Test boundary với đúng injection context

```ts
import { TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

it('bridge cho thấy giá trị đã ổn định', () => {
  TestBed.configureTestingModule({});

  const query = signal('a');
  const values: string[] = [];

  const sub = TestBed.runInInjectionContext(() =>
    toObservable(query).subscribe(value => {
      values.push(value);
    })
  );

  TestBed.tick();

  query.set('ab');
  query.set('abc');

  TestBed.tick();

  expect(values.at(-1)).toBe('abc');
  // Không assert chắc chắn 'ab' phải được emit.
  sub.unsubscribe();
});
```

`TestBed.tick` chỉ dùng khi Angular version đang pin có API đó. Với version cũ, sử dụng cách flush effects/stabilization tương ứng theo official testing docs; không “đổi tên API” mà chưa xem scheduler semantics.

## 9. `DestroyRef` và lifecycle: nâng API không tự sửa leak

Một ứng dụng cũ có thể dùng `Subject<void>` để hủy subscriptions:

```ts
private readonly destroyed$ = new Subject<void>();

ngOnInit(): void {
  this.events$.pipe(
    takeUntil(this.destroyed$)
  ).subscribe(event => this.handle(event));
}

ngOnDestroy(): void {
  this.destroyed$.next();
  this.destroyed$.complete();
}
```

Với Angular hỗ trợ interop, có thể viết:

```ts
private readonly destroyRef = inject(DestroyRef);

ngOnInit(): void {
  this.events$.pipe(
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(event => this.handle(event));
}
```

### 9.1. Không quên context

`takeUntilDestroyed()` không truyền `DestroyRef` có thể yêu cầu injection context; từ callback/lifecycle method hãy truyền `this.destroyRef` rõ ràng. Version nào có overload nào cần xem declarations.

### 9.2. Owner destroy khác dependency đổi

`takeUntilDestroyed(this.destroyRef)` chỉ đóng khi owner bị destroy. Nếu nó nằm **trong Angular effect rerun theo selected ID**, mỗi rerun mở một subscription mới và chỉ dọn tất cả cuối đời owner. Dùng `effect(onCleanup)` theo mỗi run hoặc một `switchMap` pipeline để hủy source khi ID đổi.

### 9.3. Kiểm thử lifecycle, không chỉ output

Nếu một hot stream giữ listener sau khi component destroy, UI có thể vẫn trông đúng nhưng leak. Fake source nên có counters:

```ts
const opened: string[] = [];
const closed: string[] = [];

function watchCourse(id: string): Observable<Course> {
  return new Observable(observer => {
    opened.push(id);
    const sub = producerFor(id).subscribe(observer);

    return () => {
      closed.push(id);
      sub.unsubscribe();
    };
  });
}
```

Khi chuyển C101 → C202 → destroy, test đúng owner nên kiểm opened/closed, không chỉ `title` cuối. Source hot không auto-complete mới kiểm chứng teardown thật.

## 10. Angular template, standalone và providers theo phiên bản

### 10.1. `@if/@for` vs structural directives

Ở một Angular compiler hỗ trợ built-in control flow:

```html
@if (vm(); as state) {
  @for (course of state.items; track course.id) {
    <p>{{ course.title }}</p>
  }
}
```

Ở một dự án đời cũ, dùng syntax directives phù hợp, chẳng hạn:

```html
<ng-container *ngIf="vm$ | async as state">
  <p *ngFor="let course of state.items; trackBy: trackId">
    {{ course.title }}
  </p>
</ng-container>
```

**Migration template** phải kiểm framework/compiler version và imports. Không tự giả định một template hiện đại có thể copy nguyên vào ứng dụng chưa hỗ trợ syntax mới.

### 10.2. Standalone API và NgModule có thể cùng tồn tại

Một app có thể sử dụng `bootstrapApplication(..., {providers:[...]})`, route-level providers, hoặc `AppModule`/`FeatureModule`. Khi nâng cấp, hãy xác định ownership và DI scopes trước khi thay toàn bộ modules.

Sai lầm phổ biến là **đăng ký cùng một feature/store/effects nhiều lần**: trong root providers và route providers mà không chủ đích, dẫn tới duplicated effects hoặc state không như mong muốn.

### 10.3. Chuyển provider không có nghĩa chuyển scope tùy tiện

Ví dụ khái niệm:

```ts
// Một app standalone trong phiên bản có provider APIs:
bootstrapApplication(AppComponent, {
  providers: [
    provideRouter(routes),
    provideHttpClient()
  ]
});
```

Nếu trước đó service được cung cấp trong `providers` của component, chuyển nó lên root có thể làm **state sống lâu hơn**, subscriptions/cache không reset khi rời route. Đây là đổi semantics, không chỉ style.

## 11. HttpClient và testing providers: kiểm thứ tự, không copy ngược

### 11.1. Kiểu DI configuration khác nhau theo app và version

Trong NgModule-style code có thể gặp:

```ts
@NgModule({
  imports: [
    HttpClientModule
  ]
})
export class AppModule {}
```

Trong phiên bản hỗ trợ functional provider APIs:

```ts
providers: [
  provideHttpClient()
]
```

Đừng đăng ký cả hai bừa bãi để “chắc chắn chạy”. Kiểm interceptor chain, injector scope, SSR và version-specific recommendations.

### 11.2. TestBed setup với providers hiện đại

```ts
import {
  provideHttpClient
} from '@angular/common/http';

import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

TestBed.configureTestingModule({
  providers: [
    provideHttpClient(),
    provideHttpClientTesting()
  ]
});

const controller = TestBed.inject(HttpTestingController);
```

Nếu version hỗ trợ cách này, **thứ tự thường cần** `provideHttpClient()` trước `provideHttpClientTesting()` để testing backend override chính xác. Với version cũ có `HttpClientTestingModule`, dùng cách tương ứng đã verify. Khi migrate, đừng giữ test config cũ và mới song song vô chủ đích.

### 11.3. Cần kiểm request cancellation thực tế

```ts
it('request A bị hủy khi query B đến', () => {
  const queries$ = new Subject<string>();
  const values: string[] = [];

  const sub = queries$.pipe(
    switchMap(query => http.get<{ name: string }>(
      '/api/courses',
      { params: { q: query } }
    ))
  ).subscribe(value => values.push(value.name));

  queries$.next('A');

  const reqA = controller.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('q') === 'A'
  );

  queries$.next('B');

  expect(reqA.cancelled).toBeTrue();

  const reqB = controller.expectOne(req =>
    req.params.get('q') === 'B'
  );

  reqB.flush({ name: 'B' });

  expect(values).toEqual(['B']);

  sub.unsubscribe();
  controller.verify();
});
```

Đây là **mẫu test**, giả định `http`, `controller` đã lấy từ TestBed và RxJS imports đã có. `reqA.cancelled` cho biết Angular testing request đã bị hủy bởi subscription; nó không chứng minh backend rollback hay browser network thật đã ngừng đúng thời điểm.

## 12. RxJS: nâng phiên bản phải bảo toàn Observable semantics

Một RxJS upgrade có thể để nguyên chữ `switchMap` nhưng thay typings/imports hoặc làm lộ những giả định sai về completion/cancellation.

### 12.1. `toPromise` và `firstValueFrom`/`lastValueFrom`

Đoạn mã lịch sử có thể dùng:

```ts
// Legacy code; kiểm version trước khi chạy:
const course = await course$.toPromise();
```

Trong RxJS versions hỗ trợ các helpers hiện đại:

```ts
import {
  firstValueFrom,
  lastValueFrom
} from 'rxjs';

const firstCourse = await firstValueFrom(course$);
const lastCourse = await lastValueFrom(course$);
```

**Hai helper không tương đương**:

- `firstValueFrom` resolve ở emission đầu và unsubscribe sau khi nhận.
- `lastValueFrom` đợi Observable **complete**, rồi trả emission cuối.
- Với WebSocket/`valueChanges` không complete, `lastValueFrom` có thể treo mãi nếu không có timeout/`take` hoặc completion policy.
- Với source hoàn tất **không emit**, có thể reject (có tùy chọn default theo overload/version), không mặc định resolve `undefined` giống một số code cũ mong đợi.
- Với Promise conversion, cancellation qua Promise consumer không tự có cơ chế unsubscribe như Observable subscriber.

### 12.2. `throwError` và error factory

Thấy mẫu đời cũ:

```ts
return throwError(error);
```

và mẫu phiên bản hiện đại:

```ts
return throwError(() => error);
```

Không chỉ thay chữ theo cảm tính; kiểm API overload trong installed RxJS, deprecations và test giá trị/error type. Factory giúp lỗi được tạo/lấy ở thời điểm subscribe theo semantics operator. Nếu cần tạo error mỗi lần:

```ts
return throwError(
  () => new Error('Không tải được khóa học')
);
```

### 12.3. Import paths

Một số codebase có:

```ts
import { map, switchMap } from 'rxjs/operators';
```

Mẫu mới thường gặp:

```ts
import { map, switchMap } from 'rxjs';
```

**Cả khả dụng và khuyến nghị** tùy RxJS version/toolchain; phải xác nhận public exports trong version đích. Không xóa mọi `rxjs/operators` bằng text replace nếu target package chưa hỗ trợ hoặc dự án có bundler constraints khác.

### 12.4. `shareReplay` và refCount

```ts
const shared$ = api.getCourses().pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);
```

Chỉ những subscribers dùng **cùng Observable instance** mới chia sẻ cache/upstream theo cấu hình. `refCount` có thể thay lifecycle khi số consumers về 0; `shareReplay` không tự có TTL, cache key hoặc reset tenant. Khi upgrade, kiểm semantics của nguồn complete/error và nhu cầu unsubscribe.

Sai:

```ts
get courses$() {
  return api.getCourses().pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Getter tạo pipeline/cache mới mỗi lần đọc; version mới không tự chữa kiến trúc sai.

### 12.5. `retry` không là một công cụ “bảo đảm thành công”

```ts
api.load().pipe(
  retry({
    count: 2,
    delay: 200
  })
);
```

Chỉ dùng option object nếu version RxJS được pin hỗ trợ. Khi viết lệnh retry, cần phân loại HTTP errors retryable, giới hạn count/backoff, và đặc biệt cân nhắc ghi có thể đã commit ở server. Không tự hứa exactly-once delivery.

### 12.6. Cancellation concurrency phải giữ nguyên khi migration

| Nhu cầu | Operator thường phù hợp | Điều cần kiểm sau nâng |
| --- | --- | --- |
| Search mới nhất | `switchMap` | A bị unsubscribe khi B đến |
| Save theo thứ tự | `concatMap` | B bắt đầu sau A complete/error handled |
| Jobs độc lập | `mergeMap` | Không đè nhầm state theo ID |
| Submit bỏ clicks khi busy | `exhaustMap` | Behavior bỏ event là yêu cầu thật |
| User typing | `debounceTime` | Nhịp phát và test scheduler |
| Đọc snapshot khi event đến | `withLatestFrom` | Đúng trigger, không thành `combineLatest` |
| Tập hợp UI filter values | `combineLatest` | Mọi source đã emit rồi mới tạo state |

Nâng library không phải lý do đổi `concatMap` sang `switchMap` chỉ vì muốn code mới trông “reactive” hơn.

## 13. Lỗi TypeScript sau nâng RxJS: nguyên nhân sâu hơn

Có những lỗi compile do overload thay đổi hoặc type inference hẹp hơn. Một ví dụ:

```ts
type SearchVm =
  | { kind: 'loading' }
  | { kind: 'ready'; courses: readonly Course[] }
  | { kind: 'error'; message: string };

const vm$ = query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map((courses): SearchVm => ({
        kind: 'ready',
        courses
      })),

      catchError(() =>
        of<SearchVm>({
          kind: 'error',
          message: 'Không tải được'
        })
      ),

      startWith({
        kind: 'loading'
      } as SearchVm)
    )
  )
);
```

Việc ghi **return type `SearchVm` rõ** trong `map`/`catchError` giúp tránh type inference tạo một union sai hoặc biến literal `kind` thành `string` quá rộng ở vài hoàn cảnh. Đừng chữa bằng `as any`, vì nó che type mismatch có thể biểu hiện ở template.

Nếu `SearchVm` là discriminated union, template có thể render từng branch. Sau upgrade, test phải phân biệt:

- `loading` khi request mới bắt đầu.
- `ready` với `courses:[]` khi HTTP thành công nhưng rỗng.
- `error` khi HTTP fail; outer query stream vẫn còn sống.

### 13.1. `catchError` ở trong inner

```ts
query$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      catchError(() => of([]))
    )
  )
);
```

Với search, lỗi A không làm outer `query$` chết; query B vẫn được xử lý. Nếu đặt `catchError` ngoài `switchMap` và trả một finite fallback, outer stream có thể complete sau lỗi đầu. Đây là behavior quan trọng phải được bảo toàn qua mọi refactor/upgrade.

### 13.2. Completion và teardown có khác ý nghĩa

`finalize` chạy khi complete, error **và unsubscribe**. Không ghi `status='success'` vô điều kiện trong finalize. Một migration làm request bị hủy nhiều hơn có thể khiến status nhảy thành “success” nếu app vốn dùng finalize sai.

### 13.3. API cho scheduler/operator có thể đổi signature

Một ví dụ cũ dùng operator overload hoặc `resultSelector` bị deprecate nên chuyển thành `map` sau flattening; phải giữ **timing, thứ tự, error propagation** trong test. Không chỉ assert số ký tự error message hoặc “project build pass”.


## 14. NgRx là một hệ packages, không chỉ `@ngrx/store`

Khi dự án nói “đang dùng NgRx”, cần xác định **những thành phần nào thực sự được dùng**:

| Thành phần | Nhiệm vụ | API cần kiểm trước nâng cấp |
| --- | --- | --- |
| `@ngrx/store` | Root/feature state, reducers, selectors | `provideStore`, `provideState`, `createFeature`, `Store.selectSignal` |
| `@ngrx/effects` | Điều phối Actions/async side effects | `createEffect`, `provideEffects`, `ofType` |
| `@ngrx/entity` | State normalized theo ID | `createEntityAdapter`, selectors, generics |
| `@ngrx/router-store` | Đồng bộ/router selectors | Integration versions, router state |
| `@ngrx/store-devtools` | DevTools instrumentation | Provider và cấu hình production |
| `@ngrx/component-store` | Local state và ComponentStore effects | `ComponentStore`, `updater`, `effect` |
| `@ngrx/signals` | SignalStore và Signal-based state | `signalStore`, `withState`, `withComputed`, `withMethods` |
| `@ngrx/operators` | Helpers cho NgRx/RxJS pipeline | Import path và package versions |

**Không phải mọi dự án đều có tất cả các packages.** Không cài thêm một package chỉ vì bài học liệt kê nó; không giả định mọi phiên bản NgRx từng có đúng các APIs này.

### 14.1. Align các packages thật sự dùng

Một lỗi dependency tree điển hình là `@ngrx/store` đang dùng một release series còn `@ngrx/effects` hoặc `@ngrx/entity` thuộc release series khác không được metadata hỗ trợ. Dù một số types trông tương đồng, runtime/operator contracts có thể không tương thích.

Kiểm mỗi package đã cài, cùng peer constraints:

```bash
npm ls @ngrx/store @ngrx/effects @ngrx/entity
npm ls @ngrx/component-store @ngrx/signals @ngrx/operators

npm view @ngrx/store@VERSION peerDependencies
npm view @ngrx/effects@VERSION peerDependencies
```

### 14.2. Không dùng “ng version” để thay việc đọc NgRx metadata

`npx ng version` có thể liệt kê một số package trong project, nhưng không bảo đảm đã cung cấp **toàn bộ peer requirements** của mọi NgRx subpackage, third-party library hoặc adapter. Đọc package metadata và migration guide đúng version đích.

## 15. Hợp đồng feature API ổn định qua migration

Để ít phải sửa UI khi libraries thay đổi, một feature nên có **public facade/port** đủ độc lập với phiên bản Angular/NgRx cụ thể.

### 15.1. Domain model và API port

```ts
// courses.domain.ts

import {
  InjectionToken
} from '@angular/core';

import {
  Observable
} from 'rxjs';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
}

export type CourseLoadState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly id: string }
  | {
      readonly kind: 'ready';
      readonly id: string;
      readonly course: Course;
    }
  | {
      readonly kind: 'error';
      readonly id: string;
      readonly message: string;
    };

export interface CourseApi {
  read(id: string): Observable<Course>;
  list(): Observable<readonly Course[]>;
}

export const COURSE_API =
  new InjectionToken<CourseApi>('Course API');
```

Dùng `InjectionToken<CourseApi>` vì interface TypeScript bị xóa ở runtime, không thể dùng interface như DI token. `COURSE_API` là token của feature minh họa, không phải một endpoint/implementation có thật.

### 15.2. Vì sao phân biệt `CourseLoadState`?

Khi migration, rất nhiều code vội vàng chuyển:

```ts
readonly course = toSignal(api.read(id), {
  initialValue: null
});
```

Với `null` ban đầu, UI không biết là **idle**, **loading**, **not found** hay **error** nếu chưa có contract khác. Discriminated union cho phép kiểm thử state transitions rõ ràng.

### 15.3. Backend adapter cách ly HttpClient

```ts
// http-course.api.ts

import {
  Injectable,
  inject
} from '@angular/core';

import {
  HttpClient
} from '@angular/common/http';

import {
  Course,
  CourseApi
} from './courses.domain';

@Injectable()
export class HttpCourseApi implements CourseApi {
  private readonly http = inject(HttpClient);

  read(id: string) {
    return this.http.get<Course>(
      '/api/courses/' + encodeURIComponent(id)
    );
  }

  list() {
    return this.http.get<readonly Course[]>(
      '/api/courses'
    );
  }
}
```

URL `/api/courses` và IDs trong bài chỉ là **ví dụ**. Thay backend API version, error envelope, path encoding hoặc authentication nên được xử lý trong adapter, không rải `HttpClient.get` trực tiếp trong nhiều component/NgRx selector.

### 15.4. Public feature facade cho consumer

```ts
export interface CourseReader {
  readonly currentState$: Observable<CourseLoadState>;
  select(id: string): void;
}
```

Nếu app muốn dùng Signals ở UI, có thể expose thêm `state: Signal<CourseLoadState>` trong **một implementation** mà không buộc business callers biết NgRx/ComponentStore/RxJS details. Mục tiêu không phải bắt mọi consumers dùng cả hai API; chỉ đưa ra boundary phù hợp, kiểm soát migration.

## 16. NgRx Store: reducer/selectors và provider migrations

### 16.1. Reducer thuần vẫn là hợp đồng cốt lõi

```ts
// courses.feature.ts

import {
  createActionGroup,
  createFeature,
  createReducer,
  on,
  props
} from '@ngrx/store';

import {
  Course,
  CourseLoadState
} from './courses.domain';

export const CourseActions = createActionGroup({
  source: 'Courses',

  events: {
    'Selected':
      props<{ id: string }>(),

    'Loaded':
      props<{ id: string; course: Course }>(),

    'Load Failed':
      props<{ id: string; message: string }>()
  }
});

export interface CoursesState {
  readonly selectedId: string | null;
  readonly load: CourseLoadState;
}

export const initialCoursesState: CoursesState = {
  selectedId: null,
  load: { kind: 'idle' }
};

export const coursesFeature = createFeature({
  name: 'courses',

  reducer: createReducer(
    initialCoursesState,

    on(CourseActions.selected, (state, { id }) => ({
      ...state,
      selectedId: id,
      load: { kind: 'loading', id } as CourseLoadState
    })),

    on(CourseActions.loaded, (state, { id, course }) => {
      // Chặn response lỗi thời thuộc ID khác.
      if (state.selectedId !== id) return state;

      return {
        ...state,
        load: {
          kind: 'ready',
          id,
          course
        } as CourseLoadState
      };
    }),

    on(CourseActions.loadFailed, (state, { id, message }) => {
      if (state.selectedId !== id) return state;

      return {
        ...state,
        load: {
          kind: 'error',
          id,
          message
        } as CourseLoadState
      };
    })
  )
});
```

Đây là mẫu dùng `createFeature`/`createActionGroup` **nếu installed NgRx release hỗ trợ**. Với code legacy có `createAction`/`StoreModule.forFeature`, không bắt buộc viết lại toàn bộ nếu chính API hiện tại còn được hỗ trợ và chi phí di trú không có lợi rõ.

### 16.2. Reducer invariant quan trọng hơn cú pháp

1. Reducer phải thuần và deterministic.
2. `selected` tạo loading cho ID hiện hành.
3. `loaded/loadFailed` của ID đã rời không được ghi đè.
4. Cùng một action + state luôn trả kết quả như nhau.
5. Không tạo HTTP request, `subscribe()` hoặc navigation trong reducer.

**Giới hạn của guard theo ID:** Trong lịch A1 → B2 → A3, response A1 có thể trùng `selectedId='A'` sau khi quay lại A. Nếu nguồn có thể phát qua đường khác sau unsubscribe hoặc requests giữ nguyên ID, hãy dùng `requestId`/generation trong actions/reducer, không chỉ so ID.

### 16.3. Legacy NgModule vs standalone providers

Legacy module-style:

```ts
// Root modules của ứng dụng:
@NgModule({
  imports: [
    StoreModule.forRoot({}),
    EffectsModule.forRoot([])
  ]
})
export class AppStoreModule {}

// Feature module được import ở đúng feature scope:
@NgModule({
  imports: [
    StoreModule.forFeature(
      coursesFeature.name,
      coursesFeature.reducer
    ),
    EffectsModule.forFeature([CoursesEffects])
  ]
})
export class CoursesModule {}
```

Standalone-style trong release hỗ trợ:

```ts
// app.config.ts: root state/effects
export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(),
    provideEffects()
  ]
};

// courses.routes.ts: chỉ khi route/feature được active
export const courseRoutes: Routes = [{
  path: '',
  component: CoursesPageComponent,
  providers: [
    provideState(coursesFeature),
    provideEffects(CoursesEffects)
  ]
}];
```

Các snippets cần imports tương ứng (NgRx Store/Effects, `ApplicationConfig`, Router) và phù hợp version. Đây là **hai phương án kiến trúc**, không phải yêu cầu register cả NgModule-style và standalone-style cùng lúc.

### 16.4. Tránh duplicate registration

Nếu `CoursesEffects` được provide ở root **và** route, một action `selected` có thể được xử lý bởi hai effect instances, dẫn tới hai HTTP calls. Nếu `coursesFeature` được register nhiều lần ở scopes khác nhau, lifetime/state selectors cũng có thể lệch kỳ vọng.

Test bằng `HttpTestingController.expectOne` đúng endpoint và action; đừng tin “chỉ có một createEffect field” khi provider đang được tạo nhiều instances.

### 16.5. `Store.select` và `Store.selectSignal`

```ts
// Read side kiểu Observable:
readonly vm$ = this.store.select(
  coursesFeature.selectLoad
);

// Read side kiểu Signal, nếu installed NgRx hỗ trợ:
readonly vm = this.store.selectSignal(
  coursesFeature.selectLoad
);
```

Đây là **hai cách đọc cùng một store state**, không có lý do tạo một HTTP subscription mới khi template đọc signal. Dùng theo consumer: `AsyncPipe` cho Observable, `vm()` cho Signal.

Không tạo `Store.selectSignal(selector)` trong getter mỗi lần render; không dùng getter để dispatch load action.

## 17. NgRx Effects: giữ semantics khi API/provider đổi

### 17.1. Effect khai báo một lần

```ts
// courses.effects.ts

import {
  Injectable,
  inject
} from '@angular/core';

import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';

import {
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';

import {
  COURSE_API
} from './courses.domain';

import {
  CourseActions
} from './courses.feature';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(COURSE_API);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CourseActions.selected),

      switchMap(({ id }) =>
        this.api.read(id).pipe(
          map(course =>
            CourseActions.loaded({ id, course })
          ),

          catchError(() =>
            of(
              CourseActions.loadFailed({
                id,
                message: 'Không tải được khóa học'
              })
            )
          )
        )
      )
    )
  );
}
```

Với thao tác **đọc latest-only**, `switchMap` là policy hợp lý. Khi ID đổi, inner `api.read` trước bị unsubscribe. Trong hiệu lực thông thường của Angular HttpClient, GET phía client được hủy nếu còn pending. Với callback SDK ngoài Observable hoặc backend writes, cần thêm guards/idempotency.

### 17.2. Inner `catchError` giữ outer Actions stream sống

Nếu HTTP A lỗi, Effect vẫn cần xử lý action B. Đưa catch ra sau `switchMap` và trả một finite Observable có thể kết thúc effect source, khiến các actions sau không xử lý. Migration phải có test “A lỗi → B vẫn load”.

### 17.3. Non-dispatch Effects và API version

Khi một effect chỉ tạo **side effect** (telemetry, notification, navigation) mà không emit action:

```ts
readonly log$ = createEffect(
  () => this.actions$.pipe(
    ofType(CourseActions.loaded),
    tap(({ id }) => analytics.record('course_loaded', { id }))
  ),
  { dispatch: false }
);
```

`analytics` là adapter được inject/cấp bởi class tương ứng. Đây là fragment để giải thích contract; không có import/DI đầy đủ. Nếu bỏ `dispatch:false`, emitted action có thể bị redispatch, tạo vòng lặp. Đừng thay API effect configuration mà không test metadata/behavior.

### 17.4. `concatLatestFrom` và import path

Có những NgRx releases giới thiệu/đưa helper `concatLatestFrom` vào package/subpath khác với examples cũ. Khi migration:

1. Kiểm installed NgRx có `@ngrx/operators`/entrypoint tương ứng hay không.
2. Xem changelog/migration schematic.
3. Xác nhận projection được thực hiện khi action phát và selectors có owner đúng.
4. Tránh đổi mù sang `withLatestFrom` nếu subscription timing/lazy evaluation của selector quan trọng.
5. Test state snapshot gắn với action trong Effect.

Dùng symbol không tồn tại rồi cast để bypass compiler không phải một migration thành công.

### 17.5. NgRx Actions không phải Signal snapshot

Nếu người dùng phát hai `saveRequested` actions liên tiếp, một NgRx Effect được thiết kế nhận **hai events**. Không chuyển sang `toObservable(signal<LastSaveCommand>)` rồi kỳ vọng mọi write command được giữ, vì Signal interop có thể gộp state changes.

## 18. Entity state và selectors: chuẩn hóa, memoization không đổi nguyên lý

Một feature có normalized entities:

```ts
interface CourseEntityState extends EntityState<Course> {
  selectedId: string | null;
}
```

Với `createEntityAdapter<Course>()`, selectors có thể lấy `selectAll`/`selectEntities` theo API bản đang dùng. Khi nâng `@ngrx/entity`, kiểm adapter typing, entity key, reducer immutability, selector referential equality và memoization.

### 18.1. Memoization là tính đúng hiệu năng, không chỉ optimization tùy ý

`createSelector` có thể cache output khi input selector values giữ cùng references. Nếu reducer mutate mảng/map tại chỗ, memoization có thể **không chạy lại** dù nội dung đã đổi. Không chữa bằng disable memoization toàn bộ; sửa immutable update và test reference behavior.

### 18.2. Đừng đưa HTTP vào selector

```ts
// SAI:
const selectCoursesBad = createSelector(
  selectFilter,
  filter => {
    api.load(filter).subscribe(...);
    return [];
  }
);
```

Selector/projector được tạo để dẫn xuất state thuần, có thể được gọi lại khi inputs thay; không mở subscriptions. Sau migration sang `selectSignal`, purity càng quan trọng vì template đọc `Signal` là một thao tác dữ liệu, không phải event command.

### 18.3. Public selector contract

Thay vì cho component phụ thuộc state shape nội bộ:

```ts
readonly selectedCourse = this.store.selectSignal(
  selectSelectedCourse
);
```

hãy giữ một **public selector** `selectSelectedCourse` ổn định, rồi bên trong feature có thể di trú từ một flat array sang entity dictionary mà component không cần biết.

## 19. SignalStore: khác abstraction, khác maturity

NgRx SignalStore là hướng tổ chức state bằng Angular Signals. Nó không phải chỉ `@ngrx/store` được đổi tên và cũng không phải mọi tính năng Store/Effects đều được chuyển tự động.

### 19.1. Mẫu tối giản nếu package hỗ trợ

```ts
// course-filter.signal-store.ts

import {
  signalStore,
  withState,
  withComputed,
  withMethods,
  patchState
} from '@ngrx/signals';

import {
  computed
} from '@angular/core';

type FilterState = {
  query: string;
  level: 'all' | 'basic' | 'advanced';
};

const initialFilterState: FilterState = {
  query: '',
  level: 'all'
};

export const CourseFilterSignalStore = signalStore(
  { providedIn: 'root' },

  withState(initialFilterState),

  withComputed(({ query, level }) => ({
    isActive: computed(() =>
      query().trim().length > 0 ||
      level() !== 'all'
    )
  })),

  withMethods(store => ({
    setQuery(query: string): void {
      patchState(store, { query });
    },

    setLevel(level: FilterState['level']): void {
      patchState(store, { level });
    },

    reset(): void {
      patchState(store, initialFilterState);
    }
  }))
);
```

Đây là **mẫu dành cho những NgRx versions cung cấp SignalStore API này**; tên exports, overloads, feature composition và type inference có thể khác theo release. Không giả định project chỉ có `@ngrx/store` là import được `@ngrx/signals`.

### 19.2. SignalStore không tự thay thế time orchestration

`query` là state snapshot. Nhưng nếu người dùng gõ nhanh và phải debounce HTTP, giữ latest-only, retry/backoff hoặc kết hợp nhiều events, bạn vẫn cần một **luồng tác vụ** có concurrency/cancellation policy: RxJS trong service/`rxMethod` (nếu version có), Angular resource/effect thích hợp hoặc một abstraction async có tests.

Không viết:

```ts
withComputed(({ query }) => ({
  results: computed(() =>
    api.search(query()) // Observable object, không phải kết quả!
  )
}))
```

### 19.3. Cẩn thận `rxMethod` và NgRx interop APIs

Một số versions có interop cho việc nhận Signal/Observable/value vào reactive method. Tuy nhiên:

- Import path có thể là NgRx subpath riêng theo release.
- Cú pháp options, lifecycle và cleanup cần xem version đã pin.
- Nó không tự quyết định thay bạn giữa `switchMap`/`concatMap`.
- Dùng `rxMethod` ở vị trí owner ổn định, không tạo trong getter/template mỗi lần đọc.
- Test HTTP cancellation sau khi chuyển Effects/ComponentStore code sang SignalStore.

### 19.4. Scope thay đổi là một thay đổi hành vi

`{providedIn:'root'}` trong `signalStore` có thể làm filter state sống toàn app. Nếu trước đó một `ComponentStore` được provide ở component, state được reset khi component bị destroy. Chuyển lên root mà không chủ đích có thể giữ query/selection hoặc dữ liệu user sau logout. Quyết định **route/component/root scope** phải là một phần migration plan.

## 20. ComponentStore: giữ đúng boundary với local state

ComponentStore thường quản lý local/feature state và effect streams. Nó không tự được thay bởi SignalStore khi bạn nâng Angular.

### 20.1. Ví dụ ComponentStore có một effect latest-only

```ts
// selected-course.component-store.ts

import {
  Injectable,
  inject
} from '@angular/core';

import {
  ComponentStore
} from '@ngrx/component-store';

import {
  EMPTY,
  catchError,
  switchMap,
  tap
} from 'rxjs';

import {
  COURSE_API,
  Course,
  CourseLoadState
} from './courses.domain';

type LocalState = {
  readonly load: CourseLoadState;
};

@Injectable()
export class SelectedCourseComponentStore
  extends ComponentStore<LocalState> {

  private readonly api = inject(COURSE_API);

  constructor() {
    super({ load: { kind: 'idle' } });
  }

  readonly load$ = this.select(state => state.load);

  readonly selectCourse = this.effect<string>(ids$ =>
    ids$.pipe(
      switchMap(id => {
        this.patchState({
          load: { kind: 'loading', id }
        });

        return this.api.read(id).pipe(
          tap(course => {
            this.patchState({
              load: {
                kind: 'ready',
                id,
                course
              }
            });
          }),

          catchError(() => {
            this.patchState({
              load: {
                kind: 'error',
                id,
                message: 'Không tải được'
              }
            });

            return EMPTY;
          })
        );
      })
    )
  );
}
```

Đây là một **mẫu có version prerequisite**: nếu installed ComponentStore API khác (constructor injection, effect syntax, patchState availability), sửa theo public declarations/changelog và test. Code trên minh họa `switchMap` giữ latest ID, inner errors không giết outer command source.

### 20.2. Lựa chọn ComponentStore hay SignalStore?

| Tiêu chí | ComponentStore | SignalStore |
| --- | --- | --- |
| Read API chủ đạo | Observable selectors (và APIs bổ sung tùy release) | Signal/computed |
| Async orchestration | RxJS effect pipelines | RxJS/interop/resource theo feature |
| Owner | Thường component/feature scoped | Component/feature/root tùy provide |
| Migration effort | Có thể giữ nguyên khi Angular upgrade | Cần port state/methods/tests nếu chuyển |
| Rủi ro | Multiple subscriptions, obsolete APIs | API maturity/interop, lifecycle, loss of event semantics |

Không có quy tắc “mọi ComponentStore phải đổi sang SignalStore khi có Angular Signals”. Hãy hỏi feature đang giải quyết vấn đề gì, có giảm complexity không, và có đủ tests cho error/cancellation không.

## 21. API interop: một lần, tại boundary

### 21.1. Pattern Observable facade → Signal UI

```ts
@Component({
  standalone: true,
  selector: 'app-course-state',
  template: `
    @switch (vm().kind) {
      @case ('idle') {
        <p>Chọn khóa học.</p>
      }
      @case ('loading') {
        <p>Đang tải...</p>
      }
      @case ('error') {
        <p role="alert">Tải thất bại.</p>
      }
      @case ('ready') {
        <p>Đã tải khóa học.</p>
      }
    }
  `
})
export class CourseStateComponent {
  private readonly facade = inject(CourseFacade);

  readonly vm = toSignal(this.facade.state$, {
    initialValue: { kind: 'idle' } as CourseLoadState
  });
}
```

`CourseFacade` là feature port/implementation được provide tương ứng; fragment chưa liệt kê imports. `toSignal` khởi tạo **một lần** trong component injection context, và cleanup theo owner mặc định. Không gọi `toSignal` trong getter hay `computed`.

### 21.2. Pattern Signal state → RxJS event orchestration

```ts
private readonly selectedId = signal<string | null>(null);

private readonly selectedId$ =
  toObservable(this.selectedId);

readonly state = toSignal(
  this.selectedId$.pipe(
    switchMap(id => {
      if (id === null) {
        return of<CourseLoadState>({
          kind: 'idle'
        });
      }

      return this.api.read(id).pipe(
        map((course): CourseLoadState => ({
          kind: 'ready',
          id,
          course
        })),

        catchError(() =>
          of<CourseLoadState>({
            kind: 'error',
            id,
            message: 'Không tải được'
          })
        ),

        startWith({
          kind: 'loading',
          id
        } as CourseLoadState)
      );
    })
  ),
  { initialValue: { kind: 'idle' } as CourseLoadState }
);
```

### 21.3. Nếu một sự kiện phải được xử lý **mỗi lần**

`toObservable(selectedId)` phát snapshots sau stabilization; nếu chọn C101 rồi C202 rồi C303 rất nhanh, không có cam kết tất cả IDs trung gian đều phát. Với UI latest-only điều đó thường ổn. Với lệnh thanh toán/lưu từng phiên bản, giữ **Actions/`Subject<SaveCommand>`** thay vì dùng Signal state như message queue.

### 21.4. Đừng nhân đôi subscriptions khi migration

Sai lầm:

```ts
readonly state$ = facade.state$;

readonly state = toSignal(facade.state$, {
  initialValue: initialState
});

// Template vẫn dùng (state$ | async) và state().
```

Nếu `state$` là cold Observable, hai consumers có thể khởi động hai nguồn. Chọn **một binding cho UI** hoặc chủ đích chia sẻ upstream bằng một stable shared instance đúng lifecycle. Không đặt `shareReplay` trong getter.

## 22. Compatibility adapter để giảm đổi code hàng loạt

Một migration có thể thay implementation ở boundary trong khi giữ consumer API ổn định.

### 22.1. Facade interface

```ts
export interface CoursesViewPort {
  readonly state$: Observable<CourseLoadState>;
  choose(id: string): void;
}
```

### 22.2. Implementation dùng NgRx Store

```ts
@Injectable()
export class NgRxCoursesFacade implements CoursesViewPort {
  private readonly store = inject(Store);

  readonly state$ = this.store.select(
    coursesFeature.selectLoad
  );

  choose(id: string): void {
    this.store.dispatch(
      CourseActions.selected({ id })
    );
  }
}
```

### 22.3. Implementation không dùng Store nhưng giữ port

```ts
@Injectable()
export class RxCoursesFacade implements CoursesViewPort {
  private readonly api = inject(COURSE_API);

  private readonly selectedId =
    new Subject<string>();

  readonly state$ = this.selectedId.pipe(
    switchMap(id =>
      this.api.read(id).pipe(
        map((course): CourseLoadState => ({
          kind: 'ready',
          id,
          course
        })),

        catchError(() =>
          of<CourseLoadState>({
            kind: 'error',
            id,
            message: 'Không tải được'
          })
        ),

        startWith({
          kind: 'loading',
          id
        } as CourseLoadState)
      )
    ),

    startWith({ kind: 'idle' } as CourseLoadState),

    shareReplay({
      bufferSize: 1,
      refCount: true
    })
  );

  choose(id: string): void {
    this.selectedId.next(id);
  }
}
```

**Giới hạn quan trọng:** `selectedId` là `Subject` không replay. Nếu `choose` được gọi **trước** khi `state$` có subscriber, sự kiện có thể bị bỏ qua. Trong một implementation thực, có thể giữ selected ID bằng Signal/BehaviorSubject hoặc thiết lập command owner luôn active; nếu “mỗi choose command phải được ghi nhận”, cần event queue policy. Đoạn mẫu minh họa **cùng facade shape**, không tự hứa parity đầy đủ khi chưa test trước-subscribe behavior.

### 22.4. Có nên giữ cả hai implementations chạy trong production?

Không thực thi hai facades cùng lúc chỉ để “so sánh” nếu chúng tạo external HTTP/mutation/telemetry side effects. Sử dụng fixture/staging/contract tests, hoặc một feature flag chọn **một** implementation có quyền thực thi. Nếu shadow-read thật sự cần, phải được thiết kế an toàn với idempotency, data access và traffic budgets; không mặc định là free.

## 23. Quản lý API của chính feature: tránh rò chi tiết thư viện

Trong một codebase lớn, export trực tiếp NgRx state/action internals cho hàng chục components làm tăng phạm vi migration. Nên có **barrel/public API module** có chủ ý:

```ts
// courses/public-api.ts (ví dụ layout, không tạo file thật)
export type {
  Course,
  CourseLoadState
} from './courses.domain';

export {
  COURSE_API
} from './courses.domain';

export type {
  CoursesViewPort
} from './courses.facade';
```

Không export tràn lan mọi internal helper; `public-api.ts` cũng là một contract, cần review khi đổi.

### 23.1. Mức độ ổn định nên phân loại

| Loại API | Ví dụ | Chính sách |
| --- | --- | --- |
| Domain stable | `CourseLoadState`, `choose(id)` | Hạn chế phá consumers, có contract tests |
| Feature internal | `createSelector` chain, adapter private | Có thể refactor, test integration |
| External/framework | `toSignal`, `provideEffects` | Tuân version/deprecations chính thức |
| Experimental | Một helper API có maturity thấp | Đặt sau adapter, tránh dùng lan rộng |
| Backend | `CourseApi.read` response | Contract/versioning với server |
| Testing utility | MockStore, RouterTestingHarness | Pin theo test package versions |

### 23.2. Tránh để tên thư viện quyết định domain type

Một `CourseLoadState` không nên phải import từ `@ngrx/store` chỉ để có fields `kind`/`course`. Domain type thuần làm việc chuyển implementation từ Store sang SignalStore/local service ít tốn hơn.

### 23.3. API phiên bản hóa của backend

Nếu backend chuyển response:

```json
{
  "id": "C101",
  "title": "Angular Signals"
}
```

sang:

```json
{
  "data": {
    "id": "C101",
    "title": "Angular Signals"
  },
  "meta": {
    "revision": 2
  }
}
```

đó là một **backend schema migration**, không phải Angular API migration. Adapter có thể map về `Course` domain:

```ts
interface CourseEnvelope {
  readonly data: Course;
  readonly meta: {
    readonly revision: number;
  };
}

read(id: string): Observable<Course> {
  return this.http.get<CourseEnvelope>(
    '/api/courses/' + encodeURIComponent(id)
  ).pipe(
    map(envelope => envelope.data)
  );
}
```

Cần runtime validation và API contract tests nếu server không hoàn toàn được kiểm soát; TypeScript typing một mình không validate JSON thực.

## 24. Kiểm thử tương thích theo tầng

Sau upgrade, nên phân tách test theo **semantics**:

| Tầng | Mục tiêu | Công cụ |
| --- | --- | --- |
| Pure domain | Reducer, selectors, serializers, state guards | Jasmine/Vitest/Jest theo project |
| RxJS time | Switch/cancel/queue/order, error completion | `TestScheduler` |
| Angular Signal | Computed/effect lifecycle, interop | `TestBed` |
| HTTP | URL params, HTTP errors, cancellation | `HttpTestingController` |
| NgRx | Actions/Effects/Store selectors/providers | NgRx testing APIs phù hợp release |
| Router | Deep links, route providers, Back/Forward | RouterTestingHarness/E2E |
| App integration | One effect per action, auth/cache scope | Integration/E2E tests |
| Build/typecheck | TS/compiler/public imports | Exact CI lockfile/toolchain |
| SSR/hydration | Rendering and browser/SSR behavior | SSR smoke + hydration tests |

### 24.1. Một bản upgrade “build xanh” chưa đủ

Có thể code compile nhưng:

- NgRx Effect bị provide hai lần, tạo hai GETs.
- `toSignal` subscribe sớm và mở network trước kỳ vọng.
- Khi query A→B, request A không được hủy.
- Một Signal effect chỉ được test bằng title cuối, bỏ sót listener leak.
- Browser Back không khôi phục state vì code chỉ đọc `route.snapshot`.
- Error recovery không tiếp tục nhận actions mới.
- Root cache giữ user/tenant cũ sau logout.

Những lỗi này thường cần **behavior tests**, không chỉ typecheck.

## 25. Test RxJS với virtual time để giữ cancellation

Một test thay operator có thể chứng minh request A bị unsubscribe khi B xuất hiện, không phụ thuộc wall-clock timers.

### 25.1. Marble test minh họa

```ts
import {
  TestScheduler
} from 'rxjs/testing';

import {
  switchMap
} from 'rxjs';

describe('latest-only read policy', () => {
  it('unsubscribe A khi B đến', () => {
    const scheduler = new TestScheduler(
      (actual, expected) => {
        expect(actual).toEqual(expected);
      }
    );

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions
    }) => {
      const ids$ = hot(
        'a---b------|',
        { a: 'A', b: 'B' }
      );

      const requestA$ = cold(
        '-----x|',
        { x: 'A' }
      );

      const requestB$ = cold(
        '--x|',
        { x: 'B' }
      );

      const result$ = ids$.pipe(
        switchMap(id =>
          id === 'A'
            ? requestA$
            : requestB$
        )
      );

      expectObservable(result$).toBe(
        '------b----|',
        { b: 'B' }
      );

      expectSubscriptions(
        requestA$.subscriptions
      ).toBe('^---!');

      expectSubscriptions(
        requestB$.subscriptions
      ).toBe('----^--!');
    });
  });
});
```

**Timeline cụ thể của bài test:** A ở virtual frame 0; B ở frame 4; nếu không hủy A sẽ phát ở frame 5. `switchMap` hủy A tại frame 4; request B phát tại frame 6, complete frame 7; outer stream complete frame 11. Vậy output chỉ có B ở frame 6.

### 25.2. Vì sao assert subscriptions?

Chỉ assert output B không phát hiện code giữ request A chạy rồi đơn giản filter callback cũ. `expectSubscriptions` giúp bảo đảm **đã hủy inner resource A**, không chỉ ẩn data A.

### 25.3. Virtual frame không phải millis chính xác

Khi dùng `TestScheduler.run`, marble strings biểu diễn relative virtual frames. Không gán “frame 4 là 4ms production” nếu chưa xác định frameTimeFactor/scheduler context. Với debounce time, nên test bằng scheduler và contract đã định, không `setTimeout` thực trong unit test.

## 26. NgRx Effect tests: bảo toàn action order/error recovery

Khi migration `createEffect`, `provideEffects` hoặc `concatLatestFrom`, test nên kiểm outer action stream vẫn sống sau lỗi.

### 26.1. Test dùng `provideMockActions` theo version hỗ trợ

```ts
// courses.effects.spec.ts — mẫu isolated effect

import {
  TestBed
} from '@angular/core/testing';

import {
  Action
} from '@ngrx/store';

import {
  provideMockActions
} from '@ngrx/effects/testing';

import {
  Subject,
  of,
  throwError
} from 'rxjs';

import {
  COURSE_API,
  CourseApi
} from './courses.domain';

import {
  CourseActions
} from './courses.feature';

import {
  CoursesEffects
} from './courses.effects';

describe('CoursesEffects after upgrade', () => {
  let actions$: Subject<Action>;
  let effects: CoursesEffects;
  let api: jasmine.SpyObj<CourseApi>;

  beforeEach(() => {
    actions$ = new Subject<Action>();

    api = jasmine.createSpyObj<CourseApi>(
      'CourseApi',
      ['read', 'list']
    );

    TestBed.configureTestingModule({
      providers: [
        CoursesEffects,
        provideMockActions(() => actions$),
        { provide: COURSE_API, useValue: api }
      ]
    });

    effects = TestBed.inject(CoursesEffects);
  });

  afterEach(() => {
    actions$.complete();
  });

  it('lỗi A vẫn xử lý success B', () => {
    const outputs: Action[] = [];

    api.read.and.callFake(id => {
      if (id === 'C101') {
        return throwError(() =>
          new Error('503')
        );
      }

      return of({
        id: 'C202',
        title: 'RxJS Operators',
        level: 'advanced'
      });
    });

    const sub = effects.load$.subscribe(
      action => outputs.push(action)
    );

    actions$.next(
      CourseActions.selected({ id: 'C101' })
    );

    actions$.next(
      CourseActions.selected({ id: 'C202' })
    );

    expect(outputs).toEqual([
      CourseActions.loadFailed({
        id: 'C101',
        message: 'Không tải được khóa học'
      }),

      CourseActions.loaded({
        id: 'C202',
        course: {
          id: 'C202',
          title: 'RxJS Operators',
          level: 'advanced'
        }
      })
    ]);

    sub.unsubscribe();
  });
});
```

`provideMockActions`, Jasmine spy API và `createSpyObj` generics phụ thuộc test runner và NgRx typings của project. Chỉ import các symbols đang dùng và đối chiếu testing API với đúng version đã pin.

### 26.2. Đây là test sync error, chưa chứng minh concurrency

A trả `throwError` đồng bộ; B trả `of` đồng bộ. Kết quả trên chứng minh **inner catchError giữ outer Actions subscription sống**, không chứng minh A bị hủy khi B đến trong lúc A pending.

Muốn chứng minh latest-only cancellation của `CoursesEffects`, dùng `Subject`/`TestScheduler` kiểm subscribe/unsubscribe từng inner và thứ tự A→B. Đừng gộp hai mục tiêu test rồi tuyên bố đã cover cả hai.

### 26.3. Metadata test cho non-dispatch Effect

Một số NgRx releases có `getEffectsMetadata` để kiểm `dispatch:false`:

```ts
// Ví dụ chỉ chạy khi package có API:
const metadata = getEffectsMetadata(effects);

expect(metadata.log$.dispatch).toBeFalse();
```

Nếu version không expose helper tương ứng, hãy kiểm behavior theo installed testing APIs; không viết test chỉ để gọi một symbol trong tài liệu phiên bản khác.


## 27. Test Angular Signal bridge và owner lifecycle

Một khi chuyển component từ `AsyncPipe` sang `toSignal`, chỉ test text hiển thị không đủ. Phải kiểm **khi nào subscription được mở, khi nào đóng**, và có phát thêm sau destroy không.

### 27.1. Fake source giữ mở

```ts
// course-feed.fake.ts

import {
  Observable,
  Subject
} from 'rxjs';

import {
  Course
} from './courses.domain';

export class CourseFeedFake {
  readonly opened: string[] = [];
  readonly closed: string[] = [];

  private readonly channels =
    new Map<string, Subject<Course>>();

  private channel(id: string): Subject<Course> {
    let source = this.channels.get(id);

    if (!source) {
      source = new Subject<Course>();
      this.channels.set(id, source);
    }

    return source;
  }

  watch(id: string): Observable<Course> {
    return new Observable<Course>(observer => {
      this.opened.push(id);

      const sub = this.channel(id).subscribe(observer);

      return () => {
        this.closed.push(id);
        sub.unsubscribe();
      };
    });
  }

  emit(course: Course): void {
    this.channel(course.id).next(course);
  }
}
```

Fake hot source này **không tự complete**, nên assertion teardown phản ánh subscription thực, không phải `of(...)` complete đồng bộ.

### 27.2. Component dùng `toSignal` đúng owner

```ts
// signal-owner.component.ts

import {
  Component,
  inject
} from '@angular/core';

import {
  toSignal
} from '@angular/core/rxjs-interop';

import {
  InjectionToken
} from '@angular/core';

import {
  CourseFeedFake
} from './course-feed.fake';

export const COURSE_FEED =
  new InjectionToken<CourseFeedFake>('Course feed');

@Component({
  standalone: true,
  selector: 'app-signal-owner',
  template: `<p>{{ course()?.title ?? 'Chưa có' }}</p>`
})
export class SignalOwnerComponent {
  private readonly source = inject(COURSE_FEED);

  readonly course = toSignal(
    this.source.watch('C101'),
    { initialValue: null }
  );
}
```

### 27.3. Test owner destroy

```ts
import {
  TestBed
} from '@angular/core/testing';

import {
  COURSE_FEED,
  SignalOwnerComponent
} from './signal-owner.component';

import {
  CourseFeedFake
} from './course-feed.fake';

it('toSignal tạo một subscriber và đóng khi destroy', () => {
  const feed = new CourseFeedFake();

  TestBed.configureTestingModule({
    imports: [SignalOwnerComponent],
    providers: [
      { provide: COURSE_FEED, useValue: feed }
    ]
  });

  const fixture = TestBed.createComponent(
    SignalOwnerComponent
  );

  fixture.detectChanges();
  fixture.detectChanges();

  expect(feed.opened).toEqual(['C101']);
  expect(feed.closed).toEqual([]);

  feed.emit({
    id: 'C101',
    title: 'Angular Signals',
    level: 'basic'
  });

  expect(fixture.componentInstance.course()?.title)
    .toBe('Angular Signals');

  fixture.destroy();

  expect(feed.closed).toEqual(['C101']);
});
```

**Bài test kiểm tra:** đọc template nhiều lần không tạo subscription mới; owner destroy đóng đúng một listener. Không gộp fake này với một root-scoped cache khác rồi đòi mọi global subscription cùng đóng khi component destroy.

### 27.4. Test `computed` riêng khỏi async side effects

```ts
import {
  computed,
  signal
} from '@angular/core';

it('computed dẫn xuất từ trạng thái hiện hành', () => {
  const courses = signal<readonly Course[]>([
    {
      id: 'C101',
      title: 'Angular Signals',
      level: 'basic'
    }
  ]);

  let calculations = 0;

  const count = computed(() => {
    calculations++;
    return courses().length;
  });

  expect(count()).toBe(1);
  expect(count()).toBe(1);
  expect(calculations).toBe(1);

  courses.set([
    ...courses(),
    {
      id: 'C202',
      title: 'RxJS Operators',
      level: 'advanced'
    }
  ]);

  expect(count()).toBe(2);
  expect(calculations).toBe(2);
});
```

Không đọc `computed` trước khi sources thay rồi mong nó phải tự chạy. Computed là lazy/memoized derivation; caching/equality details cần đúng Angular version và dependency reads.

## 28. Test NgRx reducers/selectors trước và sau migration

Một lần thay provider/API không được làm thay behavior reducer.

### 28.1. Reducer behavior không cần TestBed

```ts
import {
  coursesFeature,
  initialCoursesState,
  CourseActions
} from './courses.feature';

it('response từ ID cũ không ghi đè ID mới', () => {
  const selectedA = coursesFeature.reducer(
    initialCoursesState,
    CourseActions.selected({ id: 'C101' })
  );

  const selectedB = coursesFeature.reducer(
    selectedA,
    CourseActions.selected({ id: 'C202' })
  );

  const stale = coursesFeature.reducer(
    selectedB,
    CourseActions.loaded({
      id: 'C101',
      course: {
        id: 'C101',
        title: 'Angular Signals',
        level: 'basic'
      }
    })
  );

  expect(stale).toBe(selectedB);
  expect(stale.selectedId).toBe('C202');
  expect(stale.load).toEqual({
    kind: 'loading',
    id: 'C202'
  });
});
```

### 28.2. Thử A → B → A để phát hiện guard quá yếu

Nếu chỉ so ID, scenario:

```text
Request A1 (id=C101) bắt đầu
Request B2 (id=C202) bắt đầu
Request A3 (id=C101) bắt đầu
Response A1 đến muộn, selectedId hiện là C101
```

Guard `selectedId === id` sẽ cho phép A1. Trường hợp này có thể không xảy ra qua đúng một `switchMap` Observable khi A1 được unsubscribe và mọi emission đều đi trong inner stream đó, nhưng có thể xảy ra với SDK callback/PROMISE/đường ghi state khác hoặc xử lý server. Nếu domain cần bảo vệ toàn diện, thêm `requestId`/generation trong actions và reducer:

```ts
interface LoadingIdentity {
  readonly requestId: string;
  readonly courseId: string;
}

function acceptsResponse(
  active: LoadingIdentity | null,
  incoming: LoadingIdentity
): boolean {
  return active !== null &&
    active.requestId === incoming.requestId &&
    active.courseId === incoming.courseId;
}
```

Test `acceptsResponse(A3,A1)===false` ngay cả khi `courseId` giống nhau. Không yêu cầu lưu full request history trong Store nếu chỉ cần latest request identity.

### 28.3. Selector memoization và reference identity

Một selector nhận `Course[]` làm input có thể không tính lại khi cùng array reference dù nội dung bên trong bị mutate. Reducer phải cập nhật immutable:

```ts
// Không mutate:
const next = state.courses.map(course =>
  course.id === updated.id
    ? updated
    : course
);

// Tránh:
state.courses[0].title = 'New title';
```

Sau upgrade, nếu selector tests bắt đầu fail vì reference equality, đừng thêm `JSON.stringify` deep comparisons khắp app để che reducer mutation.

## 29. Migration strategy: từng nhánh, không làm “big bang”

Một plan nâng Angular/RxJS/NgRx nên đi theo **graph ràng buộc đã xác minh**, không có thứ tự cứng “luôn nâng RxJS trước, Angular sau”.

### 29.1. Bước 0 — Inventory và snapshot

Ghi:

- Angular framework/CLI/compiler versions.
- Node.js, TypeScript, package manager.
- RxJS và các packages NgRx đang cài.
- Third-party component/testing libraries có peer Angular constraints.
- Standalone/NgModule tỷ lệ và route provider scopes.
- Feature nào dùng `signal`/`toSignal`/`Store.selectSignal`/SignalStore.
- Feature nào xử lý HTTP/writes/realtime có concurrency đặc biệt.
- Những test hiện có và các trường hợp còn thiếu.
- Baseline số GETs, active subscriptions, HTTP errors và latency khi cần.

Không sửa application code trước khi có ít nhất một **baseline tái lập được** bằng lockfile và môi trường build.

### 29.2. Bước 1 — Chọn target bằng nguồn chính thức

Thực hiện:

1. Đọc compatibility table Angular cho target.
2. Đọc recommended Node/TypeScript/RxJS ranges.
3. Đọc peerDependencies/version changelog của từng NgRx package dùng.
4. Kiểm third-party libraries blockers.
5. Chọn đường đi qua các major cần thiết, theo migration guide.
6. Chốt rollback path và CI test matrix.

Nếu một package third-party chặn target, không tự vượt peer constraint bằng `--force` rồi coi như đã xong. Có thể cần update replacement library hoặc trì hoãn migration.

### 29.3. Bước 2 — Lập nhánh upgrade riêng

```bash
git switch -c chore/reactive-stack-upgrade

# Lệnh install/build minh họa cho dự án npm:
npm ci
npm run build
npm test -- --watch=false
```

Các scripts này **có thể không tồn tại** trong mọi repo. Ở ứng dụng thật, đọc scripts/package manager tương ứng rồi dùng lệnh đã được CI hỗ trợ.

### 29.4. Bước 3 — Dùng schematics/migrations được hỗ trợ

```bash
# Ví dụ cấu trúc lệnh; phải xem Angular update guide
# và package versions trước khi thực thi:
npx ng update

npx ng update @angular/core @angular/cli

# Nếu NgRx đang cài và release target cung cấp migrations:
npx ng update @ngrx/store
```

**Không chạy các lệnh ở bài học này.** `ng update` có thể sửa package manifest, lockfile và code. Khi chạy ở dự án thật, nên chốt trạng thái git sạch, target versions/phạm vi update, xem diff sau mỗi bước, và không giả định mọi release/plugin đều có schematic hỗ trợ.

### 29.5. Bước 4 — Nâng qua các mốc kiểm chứng

Thay vì cùng lúc đổi Angular major, NgRx architecture, state model và backend API, ưu tiên các bước:

1. Đưa dependencies vào tập tương thích và compile.
2. Áp dụng migration schematics/deprecations cần thiết.
3. Giữ nguyên feature behavior qua characterization tests.
4. Sau khi stack ổn, mới xem có nên refactor read side sang Signals.
5. Nếu muốn chuyển ComponentStore sang SignalStore, thực hiện thành feature migration riêng.
6. Tách backend schema upgrade thành đợt khác nếu có thể.
7. Mỗi đợt có rollback theo Git/lockfile và dữ liệu backend tương thích.

Nếu peer constraints bắt buộc nâng vài packages cùng nhau, xử lý cùng một **dependency compatibility step**, nhưng vẫn không trộn tùy tiện với refactor behavior.

### 29.6. Bước 5 — Dọn imports và APIs theo diagnostic

Khi compiler báo thiếu một export:

- Xem code cũ đang dùng public hay private path.
- Xem migration guide tương ứng package đúng version.
- Xác minh tên symbol/export path target.
- Thay API bằng phiên bản hỗ trợ, cập nhật tests.
- Không tạo ambient `declare module ...` giả cho library chỉ để TypeScript “bớt báo lỗi”.
- Không dùng `as any` như giải pháp chính cho overload mismatch.

### 29.7. Bước 6 — Chạy các validation gates

| Gate | Điều kiện đạt |
| --- | --- |
| Dependency | Lockfile và peer constraints không xung đột chưa giải thích |
| Typecheck | Không có lỗi public API/DI/typing mới |
| Build | App/SSR/test bundles build theo CI target |
| Unit | Reducer, selector, Signal, RxJS semantics tests pass |
| HTTP integration | Latest GET cancellation + 503→next request pass |
| Router/forms | Deep link, Back/Forward, reactive form sync pass |
| NgRx | One effect execution per action, providers không duplicate |
| E2E | User flows chính không regression |
| Observability | Traffic/latency/errors không vượt guardrails |
| Release | Changelog, migration notes và rollback được ghi |

**Không tự động coi gate “pass” khi chưa thực sự chạy**; trong bài này, chúng chỉ là tiêu chí nghiệm thu.

## 30. Tái lập kết quả giữa máy local và CI

### 30.1. Lockfile được tạo bởi một package manager

Một repository có thể dùng npm, pnpm hoặc yarn; tránh trộn nhiều lockfiles từ các công cụ khác nhau nếu không có policy rõ. Dùng đúng install command mà team/CI đã chốt, ví dụ `npm ci` cho npm với lockfile phù hợp.

### 30.2. Node/toolchain version cũng cần khóa

`package.json` có thể khai `engines`, nhưng môi trường local/CI vẫn cần runtime tương ứng. Dùng version manager/container CI/`.nvmrc` hoặc policy của organization để đồng nhất Node version đã verify.

### 30.3. Cache CI không phải nguồn truth

Một node_modules cache cũ có thể khiến local chạy với tree khác với lockfile target. Nếu CI báo lỗi lạ, kiểm toolchain/env/lockfile resolution trước khi xóa caches toàn cục. Không “cứ clean cache” thay cho điều tra nguyên nhân.

### 30.4. Ứng dụng monorepo

Nếu có nhiều Angular apps/libraries trong monorepo:

- Xác định dependencies nằm ở root hay package-level.
- Không để library A build dựa vào Angular version ngầm khác app B nếu CI chỉ test một app.
- Public library peer range phải dựa trên tổ hợp **đã test**, không phải major của một app duy nhất.
- Migrating một feature provider root có thể ảnh hưởng các lazy modules/app khác.

### 30.5. Third-party ecosystem

Ngoài Angular/RxJS/NgRx, library UI, translations, SSR, NgRx devtools, test runner và Jest/Vitest adapters đều có compatibility surfaces. Khi đổi version cần kiểm integrations còn được bảo trì và có release hỗ trợ; không chỉ tập trung vào ba packages được nêu trong tiêu đề.

## 31. Rollout, canary và rollback có căn cứ

### 31.1. Không chạy hai implementations có side effects cùng lúc

Nếu muốn so Store selector Observable với Signal read model, có thể đối chiếu trên **dữ liệu đã có**. Nhưng không mở hai pipelines độc lập cùng gọi HTTP/analytics/save rồi kết luận “đều pass”, vì có thể nhân đôi traffic và writes.

### 31.2. Triển khai một phần có điều kiện

Một feature flag có thể chọn implementation adapter:

```ts
// Pseudocode DI selection:
{
  provide: COURSE_READER,
  useClass: useNewReader
    ? NewReader
    : LegacyReader
}
```

`COURSE_READER` cần InjectionToken tương ứng; `useNewReader` là cấu hình deployment được xác minh. Cơ chế này chỉ nên tạo **một implementation có quyền thực thi** trong cùng owner/scope. NgRx root/route providers cần xét lại nếu hai implementations có registrations khác nhau.

### 31.3. Metrics trước/sau

| Chỉ số | Trước | Sau | Giải thích |
| --- | --- | --- | --- |
| Build typecheck | Chưa đo | Chưa đo | Toolchain/CI |
| Test passing | Chưa đo | Chưa đo | Số test + scope |
| Duplicate GETs / action | Chưa đo | Chưa đo | Kiểm provider/subscribe |
| HTTP cancel khi query đổi | Chưa đo | Chưa đo | Semantics latest-only |
| Lỗi HTTP không hồi phục | Chưa đo | Chưa đo | Catch placement |
| p50/p95 search latency | Chưa đo | Chưa đo | Cùng workload/thiết bị |
| Active listeners sau destroy | Chưa đo | Chưa đo | Resource lifecycle |
| Memory retained sau navigation | Chưa đo | Chưa đo | Cache/owner |
| SSR/hydration errors | Chưa đo | Chưa đo | Nếu app dùng SSR |
| Errors sau deploy | Chưa đo | Chưa đo | Monitoring thật |

Không điền “giảm 30%” khi chưa đo. Một test fake từ 2 subscriptions còn 1 là bằng chứng **của test case**, không tự là chỉ số sản xuất.

### 31.4. Rollback kỹ thuật không tự rollback dữ liệu

Git revert + lockfile trước có thể khôi phục client code, nhưng nếu server schema/data đã migrate một chiều, **rollback app** có thể không còn tương thích. Cần chiến lược forward/backward API compatibility, database migration policy và feature toggles theo backend contract.

## 32. Những lỗi thường gặp khi quản lý phiên bản

### 32.1. Chỉ nhìn `package.json`, bỏ qua lockfile

Allowed range khác installed tree; không biết chính xác API đang chạy. Sửa: ghi lại `npm ls`/lockfile resolution và `ng version`.

### 32.2. Copy snippet “latest” vào project đời cũ

`signal`, `toSignal`, `linkedSignal`, `provideEffects` hoặc `@if` có thể không tồn tại/chưa ổn định trong version hiện tại. Sửa: kiểm public exports và docs của đúng release, chọn compatible syntax.

### 32.3. Cài NgRx package khác release family tùy tiện

Có thể xung đột peers/types. Sửa: kiểm version từng package `@ngrx/*` đang dùng, không suy major bằng tên Angular.

### 32.4. Dùng `--force` để vượt mọi peer conflict

Cài thành công không xác nhận compiler/runtime. Sửa: xử lý package blocker hoặc lập compatibility test có phê duyệt và ghi rõ rủi ro nếu buộc phải ngoại lệ.

### 32.5. Migrate NgModule→standalone rồi provide Effects hai lần

Một action tạo hai HTTP requests. Sửa: kiểm root/feature/route provider scopes, test một action → một effect execution.

### 32.6. Chuyển local facade thành `providedIn:'root'` vô tình

State sống lâu hơn, logout không clear cache. Sửa: giữ owner scope, test route destroy và tenant reset.

### 32.7. Thay `AsyncPipe` bằng `toSignal` trong getter

Mỗi lần đọc có thể tạo subscription mới và thiếu injection context. Sửa: bridge một lần tại field initializer/component owner.

### 32.8. Giả định `toObservable(signal)` là event log

Mất intermediate commands nếu changes coalesce. Sửa: dùng Action/Subject/queue có contract cho mỗi event.

### 32.9. Dùng `requireSync:true` cho HTTP

HTTP thường không emit đồng bộ khi subscribe. Sửa: `initialValue`/state machine hoặc source đồng bộ thật, test initial state.

### 32.10. Đổi `takeUntil` sang `takeUntilDestroyed` mà quên per-run cleanup

Owner destroy khác source switching. Sửa: `switchMap` hoặc `effect(onCleanup)` cho resource phụ thuộc ID.

### 32.11. Thay `toPromise` thành `lastValueFrom` trên hot stream

Nếu source không complete, Promise có thể chờ mãi. Sửa: chọn `firstValueFrom` khi chỉ cần emission đầu hoặc thiết lập completion/timeout theo nhu cầu.

### 32.12. Mặc định `shareReplay` là cache theo query

Nó share một instance, không tự có key/TTL/invalidation. Sửa: cache policy riêng theo user/tenant/query/ID.

### 32.13. Đặt `catchError` ngoài `switchMap`

Một HTTP error có thể giết toàn bộ search input stream. Sửa: bắt lỗi inner nếu outer phải tiếp tục nhận events.

### 32.14. Đánh đồng `finalize` với success

Unsubscribe/error vẫn chạy finalize. Sửa: state transition thành công nằm ở `next`/success action, cancellation có policy riêng.

### 32.15. Nhầm HTTP cancel với server rollback

`switchMap` hủy subscription phía client; backend có thể đã xử lý. Sửa: server idempotency, versioning, transaction semantics cho writes.

### 32.16. Thay `concatMap` bằng `switchMap` cho SaveCommands

Có thể bỏ command trước, dù server vẫn commit một phần. Sửa: chọn concurrency operator theo business contract; test queue/version.

### 32.17. Migrate selectors thành Signal effects có side effect

Reducer/selector purity bị mất, tạo loop/duplicate requests. Sửa: giữ selectors/computed thuần, commands ở effects/facade adapter.

### 32.18. Dùng private imports để lấy API phiên bản mới

Private exports không có compatibility guarantee. Sửa: dùng public API hoặc trì hoãn feature cho tới release hỗ trợ.

### 32.19. Thay đổi test provider nhưng không kiểm HTTP controller

Có thể dùng backend thật hoặc request không bị intercept. Sửa: kiểm provide order và `HttpTestingController.expectOne/verify`.

### 32.20. Giả định TestBed scheduler không đổi

Effects/stabilization timing có thể khác qua versions. Sửa: test theo public testing API chính thức và tránh wall-clock sleep.

### 32.21. Ép `any` để yên lỗi TypeScript

Che lỗi overload/union, có thể khiến runtime branch sai. Sửa: explicit types và narrow discriminated union.

### 32.22. Refactor mọi feature trong cùng lần nâng framework

Khi regression không rõ do version hay logic mới. Sửa: dependency migration step riêng, feature architecture migration riêng, baseline tests và git diff có phạm vi.

### 32.23. Không xét Node/TypeScript support

Các packages Angular được cài nhưng compiler/build tool không chạy. Sửa: dùng Angular compatibility table cho đúng release.

### 32.24. Giả định một bài viết API hiện hành sẽ mãi đúng

API/changelog tiếp tục phát triển. Sửa: ghi target version, link sources, ngày kiểm tra và CI evidence, không tuyên bố vĩnh viễn.

## 33. Bài tập thực hành: 18 tình huống độc lập

Các tình huống **A–R độc lập**. Mỗi ca tạo environment/package assumptions/fixtures riêng; **không cộng** số lần subscribe, HTTP calls, request IDs hoặc durations giữa các ca. Vì bài không có `package.json`/lockfile thực tế, không được tự suy Angular major hoặc khẳng định một tổ hợp versions đã được cài.

### 33.1. Ca A — hiện trạng dependencies

Một app ghi `@angular/core`, `rxjs` và `@ngrx/store` trong `package.json` theo ranges. Lockfile có resolution cụ thể nhưng chưa đọc.

**Yêu cầu:** lập danh sách lệnh kiểm Node/TypeScript/Angular/RxJS/NgRx tree; giải thích vì sao chưa thể đưa ra installed versions chỉ từ ranges.

### 33.2. Ca B — peer dependency conflict

`@ngrx/effects` phiên bản dự định cài yêu cầu peer range không giao với Angular version hiện tại theo registry metadata.

**Yêu cầu:** trình bày cách phát hiện conflict, nguồn chính thức cần xem và lựa chọn thay vì dùng `--force` ngay. Không điền một số version giả.

### 33.3. Ca C — public vs internal imports

Code cũ import từ một path có `/src/internal` của package.

**Yêu cầu:** phân loại rủi ro, tìm public entrypoint tương ứng theo installed version, viết kế hoạch chuyển kèm tests.

### 33.4. Ca D — `toPromise` trên WebSocket

Nguồn `updates$` phát các sự kiện nhưng không complete. Code legacy dùng `await updates$.toPromise()`.

**Yêu cầu:** so `firstValueFrom`/`lastValueFrom`, chỉ rõ risk treo của lastValueFrom và policy timeout/take khi cần.

### 33.5. Ca E — `toSignal` với HTTP async

Một page dùng `toSignal(api.getCourses(),{requireSync:true})`.

**Yêu cầu:** chỉ ra rủi ro runtime, đề xuất `initialValue` hoặc typed loading state, test initial emission behavior theo Angular version.

### 33.6. Ca F — Signal đổi liên tiếp

Signal `query` được set `a`, `ab`, `abc` trước stabilization.

**Yêu cầu:** giải thích vì sao `toObservable(query)` không là event recorder; nếu ba commands đều phải được xử lý, chọn nguồn nào?

### 33.7. Ca G — Angular effect mở subscription lặp

`effect(() => api.watch(selectedId()).subscribe(...))` mà không có cleanup.

**Yêu cầu:** dùng `onCleanup` hoặc `toObservable+switchMap`; viết test source A hủy khi B đến và owner destroy.

### 33.8. Ca H — provide Effects hai lần

Một feature route đã có `provideEffects(CoursesEffects)`, root cũng cung cấp cùng class effect.

**Yêu cầu:** mô tả duplicate GET symptom và test một `selected` action → một HTTP call; sửa ownership.

### 33.9. Ca I — reducer response sai thứ tự

A1 C101 → B2 C202 → A3 C101; response A1 đến muộn.

**Yêu cầu:** giải thích vì sao guard chỉ theo ID không đủ trong một số nguồn, thiết kế `requestId`/generation guard và test reject A1.

### 33.10. Ca J — selector mutate input

Reducer sửa trực tiếp một item trong array, selector memoization không chạy lại khi reference cũ giữ nguyên.

**Yêu cầu:** sửa immutable update, test projector/reference behavior, không dùng deep compare để che mutation.

### 33.11. Ca K — migrate ComponentStore sang SignalStore

ComponentStore hiện có `select` Observable và `effect` dùng `concatMap` autosave.

**Yêu cầu:** đề xuất SignalStore state/methods nhưng giữ save command queue đúng thứ tự; chỉ sử dụng `rxMethod` khi installed package có API, không đánh mất writes.

### 33.12. Ca L — HTTP search A→B

A đang chờ, B đến và trả trước; chỉ kết quả B cần render.

**Yêu cầu:** `switchMap` và HttpTestingController; assert A canceled, chỉ B ready. Không nói backend rollback.

### 33.13. Ca M — HTTP A lỗi, B vẫn hoạt động

`api.search(A)` trả 503, `api.search(B)` trả ready.

**Yêu cầu:** đặt `catchError` ở inner, test outer stream không complete; error VM khác ready empty.

### 33.14. Ca N — local service chuyển root

Trước migration một facade được provide ở component, sau migration chuyển `providedIn:'root'`.

**Yêu cầu:** liệt kê tác động state persistence/cache/auth scope, đề xuất route-level provider hoặc reset policy đúng UX.

### 33.15. Ca O — TestScheduler cancellation

IDs A frame 0, B frame 4; A cold response ở frame 5, B cold response sau 2 frames.

**Yêu cầu:** marble test output chỉ B frame 6 và unsubscribe A frame 4; giải thích vì sao assert output thôi chưa đủ.

### 33.16. Ca P — CI package matrix

App có target versions nhưng chưa chạy build/unit/E2E.

**Yêu cầu:** dựng bảng validation gates (peer/lockfile/typecheck/build/tests/HTTP/SSR) với trạng thái “chưa kiểm”, không tự ghi PASS.

### 33.17. Ca Q — rollout có hai facades

Legacy facade và SignalStore facade đều gửi HTTP/telemetry khi component khởi tạo.

**Yêu cầu:** giải thích side effects kép; thiết kế feature flag **chọn một đường** hoặc shadow testing với fake data trước khi deploy.

### 33.18. Ca R — backend API đổi response

Backend đổi `Course` phẳng sang envelope `{data,meta}` trong cùng đợt nâng Angular.

**Yêu cầu:** giữ domain type, viết adapter mapping/test, tách hai migration scopes và mô tả rollback nếu backend schema không tương thích.

### 33.19. Yêu cầu nộp bài

1. Điền compatibility matrix có actual/target version, peer ranges, nguồn và ngày kiểm.
2. Viết một `CourseApi` domain port và adapter HTTP typed.
3. Viết discriminated `CourseLoadState`, test loading/ready/error.
4. Viết reducer có stale response guard (và request ID nếu bài yêu cầu A→B→A).
5. Chọn cách đọc Observable/Signal tùy consumer, không nhân đôi subscriptions.
6. Viết NgRx Effect latest-only có inner `catchError`.
7. Test effect sau HTTP lỗi vẫn nhận next action.
8. Test cancellation A→B bằng TestScheduler và HTTP testing ở hai tầng.
9. Test `toSignal` owner destroy với fake hot stream.
10. Nêu sự khác nhau giữa `takeUntilDestroyed` và per-run `onCleanup`.
11. Viết kế hoạch nâng Angular/NgRx/RxJS theo dependency constraints thực, không đoán version.
12. Xác định provider scope trước/sau standalone migration.
13. Chạy checks theo scripts thực tế **chỉ khi được giao ở workflow tương ứng**, không coi nội dung bài là bằng chứng tests pass.
14. Điền rollback plan và chỉ số trước/sau nếu có dữ liệu quan sát.
15. Không dùng `--force`/`as any` như giải pháp mặc định.
16. Không cộng kết quả các case studies độc lập.

## 34. Tự đối chiếu bài tập

| Ca | Hướng giải đúng |
| --- | --- |
| A | Manifest range khác lockfile resolution; dùng `ng version`/dependency tree |
| B | Đọc peer metadata đúng target version, điều chỉnh plan/blocker |
| C | Thay private import bằng public API verified |
| D | `lastValueFrom` đợi complete; `firstValueFrom` cho emission đầu theo policy |
| E | HTTP không sync; dùng initial/loading VM hoặc source bảo đảm sync |
| F | Signal→Observable không lưu mọi `set`, commands dùng event stream |
| G | `onCleanup` per-run hoặc RxJS `switchMap`, test teardown |
| H | Tránh duplicate provider, một action không tạo hai Effect instances |
| I | Request generation guard phân biệt A1/A3 dù cùng ID |
| J | Immutable reducer giữ selector invalidation đúng |
| K | SignalStore có thể là read model, write orchestration phải giữ `concatMap` |
| L | A GET canceled ở client, chỉ B ready |
| M | Inner catch giữ stream input sống sau lỗi |
| N | Root scope làm state sống lâu; reset/route scope có chủ đích |
| O | A unsubscribe frame 4, chỉ B output frame 6 |
| P | Chưa chạy validation = chưa biết, không ghi PASS |
| Q | Chỉ một facade có external side effects trong cùng owner |
| R | Backend adapter schema đổi, domain contract giữ, migration tách riêng |

**Mỗi ca độc lập.** Không tổng hợp hai subscriptions của ca G với hai facade instances của ca Q, không cộng timeline A/B ở ca L và O, không coi các placeholders version là environment đã đo.

## 35. Checklist quản lý API và phiên bản trước merge

- [ ] Đã xác định Angular/CLI/compiler, Node, TypeScript, RxJS và toàn bộ NgRx packages thực tế?
- [ ] Đã kiểm lockfile và lệnh cài tái lập theo package manager thật?
- [ ] Có compatibility matrix ghi nguồn bằng chứng và ngày kiểm?
- [ ] Các peerDependencies đã được đọc cho đúng package versions?
- [ ] Không tuyên bố NgRx major = Angular major bằng suy đoán?
- [ ] Không vượt dependency conflict bằng `--force` thiếu đánh giá?
- [ ] Không copy Angular latest API vào release cũ mà chưa kiểm exports?
- [ ] Không import từ internal/private `src` paths?
- [ ] API maturity stable/experimental đã được kiểm ở đúng version?
- [ ] `signal/computed/effect` và interop dùng đúng injection context?
- [ ] `toSignal` tạo một lần, có initial state/`requireSync` policy phù hợp?
- [ ] `toObservable` không bị dùng làm event queue cần giữ mọi command?
- [ ] Chủ sở hữu subscriptions và cancellation khi ID đổi đã được phân biệt?
- [ ] Không nhầm `takeUntilDestroyed` với per-run cleanup?
- [ ] Angular template syntax được compiler target hỗ trợ?
- [ ] Standalone/NgModule providers không register root/feature store/effects trùng?
- [ ] Component-level service không vô tình chuyển thành root singleton?
- [ ] HTTP testing provider phù hợp version, override order đúng?
- [ ] RxJS imports, `throwError`, Promise conversion, retries đã được kiểm?
- [ ] Không dùng `lastValueFrom` với stream vô hạn mà thiếu completion policy?
- [ ] `shareReplay` là stable instance có refCount/cache scope chính xác?
- [ ] NgRx Actions/Reducers/Selectors thuần và stable contract?
- [ ] NgRx Effects catch errors trong inner nếu outer phải sống?
- [ ] Không đưa HTTP vào reducer, selector hoặc computed?
- [ ] Chọn concurrency operator theo business (search vs save vs submit)?
- [ ] NgRx SignalStore/`rxMethod` chỉ dùng ở package version hỗ trợ?
- [ ] Không coi chuyển ComponentStore→SignalStore là bắt buộc?
- [ ] HTTP/backend schema migration đã tách khỏi framework upgrade?
- [ ] Domain types/facade API không lộ unnecessary library internals?
- [ ] Tests reducer/selector/Signal interop đã có?
- [ ] Test hot source teardown khi component destroy?
- [ ] Test cancellation A→B cả output và subscriptions?
- [ ] Test error A→next action B vẫn hoạt động?
- [ ] Test A→B→A có request identity khi nguồn có thể trả stale?
- [ ] Test HttpTestingController chỉ chứng minh client cancellation, không backend rollback?
- [ ] Test Router/form/SSR theo phạm vi app đang dùng?
- [ ] CI build/typecheck/test chạy từ exact toolchain/lockfile?
- [ ] Metrics before/after có điều kiện đo tương đương, không bịa số?
- [ ] Rollout không chạy hai implementations có external effects cùng lúc?
- [ ] Rollback code/lockfile/backend schema có phương án riêng?
- [ ] Changelog và dependency migration notes đã được ghi?
- [ ] Chưa gọi nội dung STEP 4 là QA chuyên môn hay verified runtime tests?

## 36. Tài liệu tham khảo để kiểm đúng phiên bản

**Angular chính thức**

- [Angular — Version compatibility](https://angular.dev/reference/versions): mối liên hệ Angular/Node/TypeScript/RxJS theo phiên bản.
- [Angular — Updating Angular](https://angular.dev/update-guide): update steps/schematics theo target.
- [Angular — Angular CLI `ng update`](https://angular.dev/cli/update): lệnh cập nhật chính thức.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, `effect`.
- [Angular — RxJS Interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`/`toObservable`/lifecycle.
- [Angular — `takeUntilDestroyed`](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed).
- [Angular — Dependency Injection](https://angular.dev/guide/di): injection context/provider scope.
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing): testing backend setup.
- [Angular — Router](https://angular.dev/guide/routing): navigation, routes và providers.
- [Angular — Testing](https://angular.dev/guide/testing): TestBed/schedulers phù hợp release.

**RxJS**

- [RxJS API](https://rxjs.dev/api): operators và imports.
- [RxJS — Subscription](https://rxjs.dev/guide/subscription): unsubscribe/teardown.
- [RxJS — `switchMap`](https://rxjs.dev/api/operators/switchMap).
- [RxJS — `concatMap`](https://rxjs.dev/api/operators/concatMap).
- [RxJS — `shareReplay`](https://rxjs.dev/api/operators/shareReplay).
- [RxJS — `firstValueFrom`](https://rxjs.dev/api/index/function/firstValueFrom).
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler).
- [RxJS GitHub releases/changelog](https://github.com/ReactiveX/rxjs/releases).

**NgRx**

- [NgRx — Store](https://ngrx.io/guide/store): reducers/selectors/provider patterns.
- [NgRx — Effects](https://ngrx.io/guide/effects): actions/async work.
- [NgRx — Entity](https://ngrx.io/guide/entity): normalized state.
- [NgRx — ComponentStore](https://ngrx.io/guide/component-store): local state/effects.
- [NgRx — SignalStore](https://ngrx.io/guide/signals): API trong các versions hỗ trợ.
- [NgRx GitHub releases](https://github.com/ngrx/platform/releases): migration notes/versioned changes.

**Version evidence theo dự án**

- Installed `package.json`, **lockfile** và dependency tree từ package manager.
- `peerDependencies` của đúng package versions trên registry.
- Test/CI report của target matrix và những third-party packages có liên quan.

Các liên kết là **điểm bắt đầu kiểm tra**, không thay thế việc chọn phiên bản target cụ thể và kiểm chứng qua project thật. API page hiện tại có thể mô tả release mới hơn project đang pin; hãy đối chiếu lịch sử/changelog nếu có khác biệt.

## Ghi nhớ

- **Quản lý API phiên bản là quản lý hợp đồng hành vi**, không chỉ đổi import hoặc tăng số trong package manifest.
- **Lockfile, CLI output và peerDependencies** cung cấp bằng chứng về phiên bản đang sử dụng/tương thích; một bảng dự đoán Angular↔NgRx không đủ.
- **Angular Signals và RxJS bổ sung nhau**: Signals phù hợp state snapshot; RxJS giữ time/order/cancellation của event streams.
- **Interop `toSignal`/`toObservable` có lifecycle và scheduling**, phải tạo bridge đúng owner, không dùng Signal làm queue commands.
- **NgRx Store/Effects/ComponentStore/SignalStore là các abstraction khác nhau**, kiểm API public và provider scope theo package version trước khi di trú.
- **Reducer/selector/computed phải thuần**; Effects/services quản lý side effects và concurrency.
- **Test output lẫn subscriptions**, đồng thời test A→B và error→next input; build xanh không chứng minh không leak/race.
- **HTTP cancel phía client không đồng nghĩa server rollback**; writes cần idempotency/version contract.
- **Nâng theo lát cắt và có rollback**, tách framework upgrade khỏi refactor nghiệp vụ/backend schema khi có thể.
- **Không ghi PASS khi chưa chạy kiểm chứng thực tế**: ở STEP 4, nhiệm vụ là soạn và xác minh tệp Markdown/YAML, còn QA chuyên môn sâu thuộc STEP 6.
