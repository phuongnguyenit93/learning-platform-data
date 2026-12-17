# Phân biệt dữ liệu cần ở Store với trạng thái cục bộ nên giữ riêng

Khi bắt đầu dùng NgRx Store trong Angular, một câu hỏi dễ bị trả lời quá nhanh là: **“Có state thì đưa hết vào Store?”**. Một ứng dụng có giỏ hàng, người dùng đã đăng nhập, ô tìm kiếm, bộ lọc, tab đang mở, dữ liệu HTTP, trạng thái hover, biểu mẫu đang sửa và cờ loading. Tất cả đều là *state* theo một nghĩa nào đó, nhưng **không phải tất cả đều cần cùng một chủ sở hữu hoặc cùng vòng đời**.

Nếu đưa mọi phím gõ, focus, panel đang mở và form draft vào Store toàn ứng dụng, bạn có thể phải tạo action, reducer, selector và quy tắc reset cho những dữ liệu chỉ một component cần vài giây. Ngược lại, nếu danh sách yêu thích được sử dụng ở header, trang sản phẩm và trang tài khoản nhưng mỗi component lại có một Signal riêng, các nơi sẽ dễ nhìn thấy các giá trị khác nhau.

Bài học thuộc chương **NgRx Store** trong module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm không phải viết Store lớn nhất có thể; đó là **quyết định dữ liệu nào cần được chia sẻ như một nguồn sự thật có vòng đời rõ, dữ liệu nào nên được giữ gần nơi sử dụng**.

Ta sẽ xây dựng một ứng dụng mẫu có **trạng thái yêu thích dùng chung qua NgRx**, trong khi **từ khóa lọc, panel mở và draft chỉnh sửa** nằm ở component. Một màn hình tìm kiếm HTTP riêng sẽ minh họa rằng **không phải mọi kết quả API đều phải nhập vào Store**. Cuối bài có test reducer, selector, DOM, phạm vi instance, luồng HTTP và câu hỏi tự đánh giá.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **business state**, **server state/cache**, **UI state cục bộ**, **form draft**, **URL state** và **event thao tác**.
2. Dùng tiêu chí **owner, lifetime, sharing, persistence, source of truth, consistency** để quyết định giữ dữ liệu ở đâu.
3. Nhận biết trường hợp NgRx Store giải quyết tốt: nhiều feature cùng đọc/ghi, logic cập nhật cần truy vết, state tồn tại qua nhiều màn hình.
4. Nhận biết trường hợp nên giữ local Signal, `computed`, Reactive Forms hoặc Observable: input draft, hover, modal, trạng thái request chỉ thuộc một view.
5. Thiết kế NgRx feature state với actions, reducer bất biến, selectors memoized và `store.selectSignal`.
6. Tránh hai nguồn sự thật có quyền ghi độc lập cho cùng một dữ liệu.
7. Phân biệt URL có thể chia sẻ qua link với state chỉ cần trong Store; không lưu bản sao URL không cần thiết.
8. Thiết kế lại ranh giới khi một trạng thái từ local trở thành shared, hoặc một shared state không còn cần sống lâu.
9. Chọn đúng vòng đời cho HTTP GET, subscription, Effect và state status theo thao tác.
10. Kiểm thử **thứ không thay đổi** (local input không dispatch action, component khác không bị ảnh hưởng) cũng như thứ phải được chia sẻ.

## 1. “State” gồm nhiều loại khác nhau

Có thể tạm phân loại dữ liệu trên một màn hình bán hàng:

| Dữ liệu | Ví dụ | Bản chất chính | Chủ sở hữu khởi đầu hợp lý |
| --- | --- | --- | --- |
| Yêu thích của người dùng trong phiên | `['p1','p3']` | Shared business state | NgRx feature / shared feature service |
| Giỏ hàng nhiều trang | Product ID, quantity | Shared business state | Store hoặc owner chung đủ sống lâu |
| Từ khóa đang gõ, chưa áp dụng | `'angu'` | Draft UI | FormControl/Signal trong component |
| Panel bộ lọc đang mở | `true/false` | UI presentation state | Signal cục bộ |
| Trường mật khẩu đang nhập | Chuỗi bí mật | Form draft nhạy cảm | Control cục bộ; tránh Store/DevTools |
| Tab con đang chọn | `'description'` | UI hoặc URL state tùy yêu cầu | Local Signal; URL nếu cần deep link |
| Query hiển thị trong URL | `?q=rxjs&page=2` | Navigation/shareable state | Router/ActivatedRoute |
| GET tìm kiếm đang chạy | Loading/query/error | Operation state | View/feature owner gần GET |
| Hồ sơ người dùng dùng khắp ứng dụng | ID/tên/quyền hiển thị | Shared server-backed state | Store/cache/service theo scope |
| Danh sách sản phẩm từ backend | Một trang kết quả | Server state | HTTP resource/cache/store tùy nhu cầu |
| Click “Làm mới” lần thứ hai | Event cần xử lý dù query không đổi | Command/event, không chỉ snapshot | Handler/Subject/NgRx action |
| Hover/focus/animation | Phần tử được trỏ tới | Transient UI | Component/directive |

**Một request HTTP không tự động tạo lý do đưa dữ liệu vào NgRx.** Nếu chỉ một component dùng kết quả tìm kiếm và kết quả ấy hết ý nghĩa khi rời màn hình, một Observable hoặc resource ở component scope có thể đã đủ.

Tương tự, **có hai component đọc một giá trị không tự động buộc dùng NgRx**. Nếu chúng là con của cùng một feature, một service được provide ở parent cũng có thể là nguồn sự thật phù hợp.

### 1.1. Phân biệt dữ liệu hiện tại và event

Giá trị `searchTerm = 'angular'` trả lời “bộ lọc hiện tại là gì?”. Hai lần nhấn **Làm mới** với cùng `searchTerm` là **hai command** có cùng tham số, nhưng vẫn là hai lần người dùng yêu cầu công việc.

NgRx Actions phù hợp mô tả event/ý định; Signal phù hợp để đọc state đồng bộ. Không nên lấy việc `signal.set(signal())` làm cơ chế đảm bảo xử lý mọi lần refresh; equality có thể khiến việc ghi cùng giá trị không dẫn tới một emission có ý nghĩa.

### 1.2. Không phải biến nào tồn tại trong JavaScript cũng phải được “quản lý state”

Một biến tạm trong phép tính:

~~~ts
const total = lines.reduce(
  (sum, line) => sum + line.quantity,
  0,
);
~~~

không cần đưa vào Store. Ngay cả khi tổng số lượng cần nhiều component đọc, có thể **dẫn xuất từ state nguồn** bằng selector hoặc `computed`, thay vì lưu tổng như một WritableSignal khác.

## 2. Bộ câu hỏi quyết định vị trí state

Thay vì hỏi “NgRx có làm được không?”, hãy hỏi theo thứ tự:

1. **Ai cần đọc?** Một component, subtree, nhiều route hay toàn ứng dụng?
2. **Ai có quyền ghi?** Chỉ component này, nhiều feature hay một workflow thống nhất?
3. **Dữ liệu cần sống bao lâu?** Một lần mở dialog, một route, một phiên đăng nhập, hay qua reload trình duyệt?
4. **Nguồn sự thật là gì?** Input draft, Router URL, server, hay state nghiệp vụ do client quản lý?
5. **Có yêu cầu nhất quán xuyên consumer không?** Header và trang danh sách có phải thấy ngay cùng kết quả?
6. **Có cần truy vết transition không?** Lịch sử action, debug tuần tự, kiểm thử reducer/effect?
7. **Kết quả có thể dẫn xuất từ state khác không?** Nếu có, tránh lưu bản sao có quyền ghi.
8. **Có yêu cầu deep link/Back/Forward không?** Nếu có, URL có thể là nguồn đúng hơn Store.
9. **Có dữ liệu nhạy cảm không?** Mật khẩu, token hoặc payload riêng tư không nên bị đưa vào action log.
10. **Có thể giải quyết bằng phạm vi nhỏ hơn không?** Local Signal, component-provided service, `rxResource` hoặc cache theo query?

Không phải mọi câu trả lời “nhiều consumer” đều dẫn tới root Store. Nếu chỉ hai component con của một dialog dùng chung dữ liệu trong 30 giây, **service theo dialog** là một lựa chọn dễ bảo trì hơn root state phải reset thủ công.

### 2.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
  A[Dữ liệu hoặc trạng thái cần quản lý] --> B{Là giá trị dẫn xuất?}
  B -->|Có| C[computed / selector, không tạo nguồn ghi mới]
  B -->|Không| D{URL cần chia sẻ/Back/Forward?}
  D -->|Có| E[Router / query params là nguồn phù hợp]
  D -->|Không| F{Chỉ một view/subtree cần trong lifetime ngắn?}
  F -->|Có| G[Local Signal, FormControl hoặc scoped service]
  F -->|Không| H{Nhiều feature cần nguồn nhất quán / transition rõ?}
  H -->|Có| I[NgRx Store hoặc shared feature owner]
  H -->|Không| J[Service/cache/resource có scope phù hợp]
~~~

Sơ đồ là **heuristic**, không phải thuật toán bắt buộc. Dữ liệu server chia sẻ có thể dùng NgRx, một query cache chuyên dụng hoặc service có chính sách cache; quyết định còn phụ thuộc conventions và độ phức tạp dự án.

### 2.2. Quy tắc “đặt gần nơi sở hữu nhất”

Bắt đầu từ **scope nhỏ nhất** vẫn thỏa tất cả consumer. Chỉ mở rộng scope khi có nhu cầu thật:

~~~text
Biến tạm
  → Component local Signal/FormControl
  → Feature-scoped service / ComponentStore / SignalStore
  → NgRx Store / app-scoped service
  → Server / URL / persistent storage khi cần
~~~

Đây không phải một thứ tự “càng cao càng tốt”. Server và URL thường là **nguồn sự thật của loại dữ liệu khác**, không phải cấp cao hơn đồng nghĩa đáng tin hơn cho mọi state.

## 3. NgRx Store giải quyết vấn đề nào?

NgRx Store mang tới một kiến trúc luồng dữ liệu có quy ước:

~~~mermaid
flowchart LR
  A[Component / user intent] -->|dispatch Action| B[NgRx Store]
  B --> C[Pure reducer]
  C --> D[New immutable state]
  D --> E[Memoized selectors]
  E --> F[Component / selectSignal / select]
  B --> G[Effects cho async side effects]
  G -->|success/error actions| B
~~~

- **Actions** mô tả điều gì xảy ra hoặc được yêu cầu.
- **Reducers** tính state tiếp theo một cách thuần, không HTTP và không mutation.
- **Selectors** đọc/dẫn xuất state, có thể được memoize.
- **Effects** điều phối HTTP, timer, storage, navigation và các side effect cần thiết.
- **Store** cung cấp state được dùng chung qua các consumer nhận cùng injector/feature registration.

Điểm mạnh không phải “Store có thể thay mọi Signal”. Điểm mạnh là **một nguồn dữ liệu nhất quán và các chuyển trạng thái có thể theo dõi/kiểm thử** khi ứng dụng cần.

### 3.1. Khi nào NgRx thường đáng giá?

- Giỏ hàng hoặc danh sách yêu thích hiển thị ở nhiều route.
- Session/account context được nhiều feature đọc.
- Workflow kéo dài qua nhiều màn hình cần quy tắc cập nhật thống nhất.
- Các thao tác đồng bộ/bất đồng bộ có action riêng và cần audit/debug.
- Một entity collection chung được nhiều màn hình đọc/cập nhật; cần normalization và selectors.
- Dự án đã dùng NgRx rộng rãi và việc đặt state shared vào feature Store giảm duplication.

### 3.2. Khi nào Store không mang thêm lợi ích rõ?

- Một tooltip mở trong component.
- Trường tìm kiếm draft chưa được áp dụng.
- FormControl `dirty`, `touched`, `pending` chỉ thuộc form.
- Menu dropdown chỉ tồn tại trong một widget.
- Trạng thái hover và focus thay đổi rất nhanh.
- Một HTTP request cục bộ không có consumer khác.
- Biến trung gian dùng trong một function.
- Một tab chỉ cần giữ khi panel còn mở và không có deep link.

Đưa các dữ liệu trên vào Store có thể tạo action/reducer/selector không cần thiết, tăng chi phí suy luận và làm reset state khó hơn.

## 4. Phân biệt nguồn sự thật với bản sao

Giả sử header và trang sản phẩm đều hiển thị số mục yêu thích. Nếu mỗi nơi có một Signal có quyền ghi riêng:

~~~ts
// Hai nguồn ghi độc lập:
header.favoriteIds.set(['p1']);
productPage.favoriteIds.set(['p1', 'p2']);
~~~

chúng có thể lệch nhau, và bạn phải tự viết cơ chế đồng bộ.

Một nguồn chung:

~~~text
NgRx favorites.favoriteIds
         |
         +-- selectFavoriteCount --> Header
         |
         +-- selectFavoriteIds   --> ProductExplorer
         |
         +-- selectFavoriteIds   --> FavoritesPage
~~~

Các component đọc cùng state, gửi actions để yêu cầu thay đổi. **Không có “header count” khác với “favorite list count”** nếu cả hai cùng dẫn xuất từ một mảng ID.

### 4.1. Dữ liệu dẫn xuất không cần nguồn ghi mới

~~~ts
const selectFavoriteCount = createSelector(
  selectFavoriteIds,
  ids => ids.length,
);
~~~

Không cần reducer cập nhật cả `favoriteIds` lẫn `favoriteCount` sau mỗi toggle. Nếu hai field được sửa riêng, một code path quên tăng count sẽ gây mâu thuẫn.

### 4.2. Bản sao chỉ đọc có thể hữu ích, bản sao ghi độc lập thì nguy hiểm

Một component có thể đọc selector vào Signal để dễ dùng trong template:

~~~ts
readonly favoriteIds = store.selectSignal(
  favoritesFeature.selectFavoriteIds,
);
~~~

Đây vẫn là **cách đọc Store**, không tạo một WritableSignal khác để component tự `set`. Nếu cần draft độc lập, hãy gọi rõ là `draft` và xác định khi nào nó được commit về nguồn sự thật.

## 5. Ví dụ xuyên suốt: yêu thích được chia sẻ, từ khóa được giữ cục bộ

Ứng dụng có ba nơi:

1. **ProductExplorer**: xem danh sách và nhấn thêm/bỏ yêu thích.
2. **FavoritesHeader**: luôn hiển thị số sản phẩm yêu thích.
3. **FavoritesPage**: xem các ID đã yêu thích.

Ngoài ra, ProductExplorer có:

- Ô nhập từ khóa lọc các sản phẩm đang hiển thị.
- Panel “Bộ lọc nâng cao” mở/đóng.
- Dòng sản phẩm đang mở phần chi tiết cục bộ.

Quyết định:

| Dữ liệu | Owner | Lý do |
| --- | --- | --- |
| `favoriteIds` | NgRx feature Store | Nhiều vùng/route cần một giá trị thống nhất |
| `favoriteCount` | NgRx selector | Dẫn xuất từ favoriteIds, không lưu riêng |
| `searchDraft` | ProductExplorer Signal | Chỉ lọc view đang mở |
| `advancedOpen` | ProductExplorer Signal | Presentation state ngắn hạn |
| `expandedProductId` | ProductExplorer Signal | Chỉ một view quan tâm |
| `products` trong demo | Dữ liệu tĩnh mô phỏng | Không cần Store vì ví dụ tập trung vào ranh giới |
| GET tìm kiếm thực tế | Component-scoped API + RxJS | Chưa có nhu cầu share/cache qua route |

**Giả định học tập:** thao tác yêu thích trong ví dụ được quản lý **ở client trong phiên ứng dụng**. Chưa có API lưu favorites xuống server. Nếu nghiệp vụ yêu cầu lưu giữa các thiết bị, cần thêm Effects và state xác nhận/ lỗi hoặc dùng cache server có hợp đồng rõ; không gọi toggle local là “đã lưu lên server”.

## 6. Định nghĩa model chỉ đọc và feature state

~~~ts
// favorites.state.ts
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly category: 'books' | 'software';
}

export interface FavoritesState {
  readonly favoriteIds: readonly string[];
}

export const initialFavoritesState: FavoritesState = {
  favoriteIds: [],
};
~~~

Chỉ lưu **ID** khi cần biểu diễn “sản phẩm nào đã được yêu thích”. Không cần nhét toàn bộ `Product` vào favorites state nếu dữ liệu sản phẩm đã có nguồn/cache khác; làm vậy dễ tạo hai bản product cùng ID với giá/tên khác nhau.

### 6.1. Vì sao dùng readonly?

Reducer cần trả state mới thay vì mutate mảng cũ. `readonly string[]` ở TypeScript giúp giảm lỗi gọi `push` trực tiếp:

~~~ts
// Không nên làm trong reducer:
state.favoriteIds.push(productId);
~~~

`readonly` chỉ là ràng buộc kiểu lúc biên dịch, không tự freeze dữ liệu tại runtime. Giữ nguyên tắc immutable update và test snapshot cũ.

### 6.2. Có nên normalize IDs thành Record?

Với demo nhỏ, mảng là dễ hiểu. Với hàng chục nghìn entity và yêu cầu lookup/update phong phú, dạng `Record<string, Entity>` hoặc NgRx Entity có thể tốt hơn. Nhưng đừng thêm cấu trúc phức tạp khi một mảng ID đã đáp ứng mục tiêu.

## 7. Actions biểu diễn ý định nghiệp vụ

~~~ts
// favorites.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

export const FavoritesActions = createActionGroup({
  source: 'Favorites',
  events: {
    'Toggled': props<{ productId: string }>(),
    'Cleared': emptyProps(),
  },
});
~~~

NgRx tạo các action creators:

~~~ts
FavoritesActions.toggled({ productId: 'p1' });
FavoritesActions.cleared();
~~~

Những tên này mô tả **ý định/nghiệp vụ**, không yêu cầu component biết store đang dùng array, record hay normalized entities.

### 7.1. Vì sao không dispatch “Set arbitrary favorites state”?

~~~ts
// API lộ toàn bộ cấu trúc dễ phá invariant:
store.dispatch(setFavorites({
  favoriteIds: anyDataFromComponent,
}));
~~~

Nếu mọi component được ghi cả danh sách bất kỳ, bạn phải tin từng component đều xử lý ID trùng/invalid/merge đúng. `toggled` và `cleared` là những command hẹp, dễ kiểm tra.

Trong quy mô lớn, action thường mô tả event như `favoriteAdded`/`favoriteRemoved` thay vì `toggled` khi muốn idempotency rõ và tích hợp server: hai lần “toggle” liên tiếp có thể tạo hai trạng thái khác nhau. **Chọn action theo contract**, không chỉ để tên ngắn.

### 7.2. Có nên dispatch mỗi ký tự nhập?

Nếu từ khóa chỉ nằm trong ProductExplorer, **không**. Mỗi lần gõ không cần tác động tới mọi consumer của Store, không cần xuất hiện trong lịch sử action và không cần tồn tại sau khi rời màn hình.

Một input có thể phát 15 sự kiện trong vài giây; việc đó không phải lý do thêm 15 action vào global state trừ khi có yêu cầu nghiệp vụ cụ thể.

## 8. Reducer thuần cập nhật đúng state dùng chung

~~~ts
// favorites.reducer.ts
import {
  createReducer,
  on,
} from '@ngrx/store';
import { FavoritesActions } from './favorites.actions';
import {
  FavoritesState,
  initialFavoritesState,
} from './favorites.state';

export const favoritesReducer = createReducer(
  initialFavoritesState,

  on(FavoritesActions.toggled, (state, { productId }) => {
    if (productId.trim().length === 0) {
      return state; // Input sai -> no-op trong demo.
    }

    const exists = state.favoriteIds.includes(productId);

    return {
      ...state,
      favoriteIds: exists
        ? state.favoriteIds.filter(id => id !== productId)
        : [...state.favoriteIds, productId],
    };
  }),

  on(FavoritesActions.cleared, state =>
    state.favoriteIds.length === 0
      ? state
      : { ...state, favoriteIds: [] },
  ),
);
~~~

Reducer không:

- Gọi HTTP.
- Gọi `localStorage`.
- Thay đổi `state.favoriteIds` bằng mutation.
- Dùng `Date.now()`/`Math.random()` để tạo state nondeterministic.
- Điều hướng Router.
- Đọc Signal cục bộ của component.

**Reducer là phép biến đổi từ `(state, action)` tới `newState`**. Vì thuần, nó dễ unit test mà không cần Angular TestBed.

### 8.1. Bảo vệ invariant

Với reducer này:

- ID rỗng sau `trim()` là no-op.
- Một ID xuất hiện tối đa một lần, nếu state ban đầu tuân theo invariant.
- Toggle ID đang có sẽ loại bỏ nó.
- Toggle ID chưa có sẽ nối nó vào mảng mới.
- Clear khi đã rỗng trả về **cùng reference**.
- Không mutate snapshot state trước.

Nếu dữ liệu hydrate từ server có thể chứa ID trùng, hãy normalize đầu vào khi khởi tạo/hydrate. Không suy rằng mọi nguồn dữ liệu tự tuân thủ invariant chỉ vì reducer toggle đã đúng.

### 8.2. “Toggle” có giới hạn khi có server

Giả sử user nhấn Toggle A, request chưa xong, rồi nhấn lần hai. Local reducer có thể bật rồi tắt; backend nếu nhận các request out of order có thể trả trạng thái bất ngờ. Khi thêm persistence, cân nhắc actions `addRequested`/`removeRequested`, versioning, optimistic update và reconciliation.

Bài này giới hạn reducer vào state local của phiên; side effect backend sẽ được bàn ở phần sau.

## 9. Feature và selectors: đọc Store có cấu trúc

~~~ts
// favorites.feature.ts
import {
  createFeature,
  createSelector,
} from '@ngrx/store';
import { favoritesReducer } from './favorites.reducer';

export const favoritesFeature = createFeature({
  name: 'favorites',
  reducer: favoritesReducer,
});

export const selectFavoriteCount = createSelector(
  favoritesFeature.selectFavoriteIds,
  ids => ids.length,
);
~~~

`createFeature` sinh selector cho feature state và những property của state, như `selectFavoriteIds`. Một selector dẫn xuất như `selectFavoriteCount` tính số phần tử, không lưu số này trong Store.

### 9.1. Selectors có memoization

`createSelector` có thể memoize kết quả dựa trên input selectors. Khi input reference và giá trị không đổi, projector không nhất thiết phải chạy lại.

Không dựa vào memoization để “sửa” reducer có mutation:

~~~ts
// Sai: cùng reference, khó quan sát đúng thay đổi.
state.favoriteIds.push('p1');
return state;
~~~

Immutable update là nền tảng để Store và selectors phản ứng đúng.

### 9.2. Những selector nên đặt ở đâu?

Selector mô tả **cách đọc state chung** có thể nằm cùng feature. Các biến render nhỏ như “panel này có đang mở không” có thể là `computed` cục bộ.

Không cần tạo selector global `selectIsTooltipOpenInProductCard42` nếu tooltip chỉ thuộc một instance component.

### 9.3. Không lưu lại count ở reducer

~~~ts
// Anti-pattern: hai nguồn sự thật.
interface BadFavoritesState {
  favoriteIds: string[];
  favoriteCount: number;
}
~~~

Nếu `favoriteCount` luôn bằng `favoriteIds.length`, đừng cho cả hai quyền cập nhật độc lập. Dùng selector. Nếu count do server cung cấp với hợp đồng khác (ví dụ tổng từ những trang chưa tải), đó là **dữ liệu khác** và phải được đặt tên/hợp đồng tương ứng.

## 10. Đăng ký NgRx feature trong Angular standalone

Một cấu hình tối giản, giả định ứng dụng có `AppComponent`:

~~~ts
// main.ts
import { bootstrapApplication } from '@angular/platform-browser';
import { provideStore, provideState } from '@ngrx/store';
import { AppComponent } from './app.component';
import { favoritesFeature } from './favorites.feature';

bootstrapApplication(AppComponent, {
  providers: [
    provideStore(),
    provideState(favoritesFeature),
  ],
});
~~~

`provideStore()` tạo root Store, `provideState(favoritesFeature)` đăng ký feature favorites cho injector áp dụng.

Nếu dự án đã có cấu hình root Store/Effects, không tạo lại `provideStore()` ở từng component. Đăng ký feature một lần ở vị trí phù hợp với cách chia sẻ/lifetime.

### 10.1. “Global Store” không đồng nghĩa mọi feature phải sống mãi

NgRx hỗ trợ cấu hình feature theo module/route/environment providers tùy phiên bản. Một state chỉ cần ở một khu vực có thể được đăng ký theo feature scope thay vì root.

Khi route/feature bị gỡ hoặc có `RouteReuseStrategy`, đừng giả định cách dọn state giống destroy component. Kiểm thử hành vi với router/injector thực tế và chính sách re-entry.

### 10.2. Dùng service cục bộ và NgRx cùng lúc là bình thường

Một component có thể đồng thời:

- Inject `Store` để đọc favorite IDs dùng chung.
- Có `signal(false)` cho panel.
- Có `FormControl` để chỉnh bộ lọc.
- Dùng `HttpClient` hoặc resource cho dữ liệu chỉ nó cần.

Đây không phải “lai kiến trúc sai”. **Mỗi loại state có trách nhiệm khác nhau**. Vấn đề chỉ xuất hiện khi hai nơi đều nghĩ mình có quyền ghi cùng một nguồn sự thật.


## 11. ProductExplorer: state dùng chung và state cục bộ cạnh nhau

Component dưới đây có đủ ba kiểu state:

- `favoriteIds`: Signal **chỉ đọc từ NgRx Store**.
- `searchDraft`: WritableSignal **cục bộ**.
- `advancedOpen`/`expandedProductId`: WritableSignals **cục bộ**.

~~~ts
// product-explorer.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { FavoritesActions } from './favorites.actions';
import { favoritesFeature } from './favorites.feature';
import { Product } from './favorites.state';

@Component({
  selector: 'app-product-explorer',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h2>Khám phá sản phẩm</h2>

      <label for="product-search">
        Lọc danh sách đang xem
      </label>
      <input
        id="product-search"
        type="search"
        [value]="searchDraft()"
        (input)="onSearchInput($event)"
      />

      <button
        type="button"
        (click)="advancedOpen.set(!advancedOpen())"
      >
        {{ advancedOpen() ? 'Ẩn' : 'Hiện' }} bộ lọc nâng cao
      </button>

      @if (advancedOpen()) {
        <p>Bộ lọc chỉ thuộc phiên xem hiện tại.</p>
      }

      <ul>
        @for (product of filteredProducts(); track product.id) {
          <li>
            <strong>{{ product.name }}</strong>

            <button
              type="button"
              [attr.data-testid]="'favorite-' + product.id"
              (click)="toggleFavorite(product.id)"
            >
              {{ isFavorite(product.id)
                ? 'Bỏ yêu thích'
                : 'Thêm yêu thích' }}
            </button>

            <button
              type="button"
              (click)="toggleExpanded(product.id)"
            >
              {{ expandedProductId() === product.id
                ? 'Thu gọn'
                : 'Chi tiết' }}
            </button>

            @if (expandedProductId() === product.id) {
              <p>Danh mục: {{ product.category }}</p>
            }
          </li>
        } @empty {
          <li>Không có sản phẩm phù hợp.</li>
        }
      </ul>
    </section>
  `,
})
export class ProductExplorerComponent {
  private readonly store = inject(Store);

  readonly products: readonly Product[] = [
    { id: 'p1', name: 'Sách Angular', category: 'books' },
    { id: 'p2', name: 'Khóa RxJS', category: 'software' },
    { id: 'p3', name: 'Sách NgRx', category: 'books' },
  ];

  // Shared state đọc qua Store. Không có .set/.update.
  readonly favoriteIds = this.store.selectSignal(
    favoritesFeature.selectFavoriteIds,
  );

  // Local UI/draft state.
  readonly searchDraft = signal('');
  readonly advancedOpen = signal(false);
  readonly expandedProductId = signal<string | null>(null);

  readonly filteredProducts = computed(() => {
    const query = this.searchDraft().trim().toLowerCase();

    return this.products.filter(product =>
      product.name.toLowerCase().includes(query),
    );
  });

  isFavorite(productId: string): boolean {
    return this.favoriteIds().includes(productId);
  }

  toggleFavorite(productId: string): void {
    this.store.dispatch(
      FavoritesActions.toggled({ productId }),
    );
  }

  onSearchInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;

    if (target) {
      this.searchDraft.set(target.value);
    }
  }

  toggleExpanded(productId: string): void {
    this.expandedProductId.update(current =>
      current === productId ? null : productId,
    );
  }
}
~~~

### 11.1. Tại sao `searchDraft` không dispatch?

Một lần gõ vào ô tìm kiếm chỉ ảnh hưởng danh sách đang render **trong ProductExplorer**. Không có consumer khác cần biết từng ký tự. Nếu component bị destroy rồi được tạo lại, bộ lọc quay về mặc định là hành vi hợp lý **theo yêu cầu ví dụ**.

Nếu sản phẩm muốn giữ bộ lọc khi quay lại hoặc chia sẻ link, ta sẽ cân nhắc **URL query params** hoặc feature owner dài hơn; không mặc định nâng `searchDraft` lên NgRx chỉ vì nó cần tồn tại lâu hơn một component.

### 11.2. Vì sao `filteredProducts` là computed?

Danh sách đã lọc được **dẫn xuất** từ danh sách sản phẩm và `searchDraft`. Nó không cần WritableSignal thứ ba mà component phải cập nhật bằng tay mỗi lần input đổi.

### 11.3. Vì sao favorite IDs đọc qua selectSignal?

`store.selectSignal(...)` đọc selector thành Angular Signal và component dùng nó như read-only state. Nó không tạo ra WritableSignal khác để component tự đồng bộ bằng `effect`.

Nếu version NgRx của dự án không hỗ trợ `selectSignal`, có thể dùng `store.select(selector)` với `AsyncPipe` hoặc interop đúng theo version. Ví dụ sử dụng API NgRx hiện đại.

### 11.4. State local có thể được mất mà không vi phạm hợp đồng chung

Khi ProductExplorer bị destroy:

- `searchDraft`, `advancedOpen` và `expandedProductId` biến mất cùng instance.
- Favorites ở Store tiếp tục được header và route khác sử dụng nếu Store/feature vẫn còn.
- Không phải dispatch action `searchCleared` chỉ để dọn một ô nhập local.
- Không phải dispatch action `advancedPanelClosed` mỗi lần điều hướng.

**Chi phí reset** là một tiêu chí quan trọng: state ngắn hạn nên tự đi theo owner ngắn hạn khi điều đó phù hợp UX.

## 12. FavoritesHeader: chỉ đọc một selector

~~~ts
// favorites-header.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { selectFavoriteCount } from './favorites.feature';

@Component({
  selector: 'app-favorites-header',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>
      Yêu thích:
      <strong data-testid="favorite-count">
        {{ favoriteCount() }}
      </strong>
    </p>
  `,
})
export class FavoritesHeaderComponent {
  private readonly store = inject(Store);

  readonly favoriteCount = this.store.selectSignal(
    selectFavoriteCount,
  );
}
~~~

Header không quan tâm ô tìm kiếm đang gõ gì hoặc panel nào được mở. Nó chỉ đọc **số favorite IDs** từ Store.

### 12.1. Một action, nhiều consumer

~~~mermaid
sequenceDiagram
  participant U as Người dùng
  participant P as ProductExplorer
  participant S as NgRx Store
  participant R as Favorites reducer
  participant H as FavoritesHeader
  U->>P: Click Thêm yêu thích p1
  P->>S: dispatch toggled(p1)
  S->>R: state + action
  R-->>S: favoriteIds = [p1]
  S-->>P: selectFavoriteIds cập nhật
  S-->>H: selectFavoriteCount = 1
  H-->>U: Header hiển thị 1
~~~

Một thành phần dispatch hành động, các thành phần khác nhận state mới thông qua selectors. Không cần tự tạo Subject riêng để “báo cho Header refresh”.

## 13. FavoritesPage: shared state không lệ thuộc màn hình gốc

~~~ts
// favorites-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { favoritesFeature } from './favorites.feature';

@Component({
  selector: 'app-favorites-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>ID sản phẩm yêu thích</h2>
    <ul>
      @for (id of favoriteIds(); track id) {
        <li>{{ id }}</li>
      } @empty {
        <li>Chưa có sản phẩm yêu thích.</li>
      }
    </ul>
  `,
})
export class FavoritesPageComponent {
  private readonly store = inject(Store);

  readonly favoriteIds = this.store.selectSignal(
    favoritesFeature.selectFavoriteIds,
  );
}
~~~

Nếu ProductExplorer bị hủy trong lúc điều hướng sang FavoritesPage nhưng favorites feature vẫn tồn tại, FavoritesPage vẫn đọc được cùng danh sách. Đây là **lý do thực tế để chọn shared owner dài hơn component**.

### 13.1. ID có đủ cho UI thật không?

Trang Favorites thật có thể cần tên/ảnh/giá sản phẩm. Có thể ghép favorite IDs với một **normalized catalog entity cache** hoặc tải dữ liệu theo IDs bằng API. Không copy toàn bộ Product vào favorite state rồi cho hai nguồn cùng sửa tên/giá, trừ khi bạn đã thiết kế snapshot và invalidation rõ.

## 14. Khi nào state UI cục bộ cần nâng lên feature scope?

Không phải cứ local mãi là tốt. Ví dụ:

- Bộ lọc chỉ nằm trong một list component → `signal` hoặc `FormControl` local.
- Bộ lọc phải chia sẻ với table và chart là hai component con của cùng dashboard → một **dashboard feature service** provide ở component cha có thể phù hợp.
- Bộ lọc phải giữ khi chuyển qua nhiều route và không muốn đưa vào URL → feature Store hoặc service có vòng đời qua route phù hợp.
- Bộ lọc phải chia sẻ qua link và hỗ trợ Back/Forward → URL query params là ứng viên mạnh.
- Bộ lọc là **sở thích cá nhân lưu trên server** → server-backed settings/cache/Store theo hợp đồng persist.

### 14.1. Không giữ local và Store cùng là nguồn ghi

Anti-pattern:

~~~ts
// Cả hai cùng writable mà không có quy tắc owner:
readonly localFilter = signal('');
readonly storeFilter = this.store.selectSignal(...);

// effect A: local -> Store
// effect B: Store -> local
~~~

Hai chiều có thể gây loop, emission trùng, điều kiện race hoặc ghi đè draft trong lúc người dùng đang gõ.

Nếu cần một draft local từ shared settings:

~~~text
Store: savedSettings      (nguồn được xác nhận)
Component: settingsDraft  (bản đang chỉnh)
Click Save:
  dispatch saveRequested(snapshot của draft)
Server success:
  Store savedSettings cập nhật
~~~

Nêu rõ **lúc nào draft được khởi tạo, reset hoặc merge khi nguồn shared thay đổi**. Đây là hai dữ liệu có **ý nghĩa khác nhau**, không phải hai bản sao writable cùng được coi là “đúng nhất”.

## 15. Reactive Forms: draft và validation nên ở form owner

Một form tài khoản có thể đọc profile từ Store khi mở, nhưng dữ liệu đang sửa cần lifecycle riêng.

~~~ts
import {
  FormControl,
  FormGroup,
  Validators,
} from '@angular/forms';

const profileDraft = new FormGroup({
  displayName: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required],
  }),
  newsletter: new FormControl(false, {
    nonNullable: true,
  }),
});
~~~

`FormGroup` tự quản lý:

- `value` và `valueChanges`.
- `dirty`/`pristine`.
- `touched`/`untouched`.
- `valid`/`invalid`/`pending`.
- Sync/async validators.
- `updateOn` theo change/blur/submit.

Đừng tạo action NgRx cho mọi `markAsTouched()`, focus hoặc warning text chỉ để Store “biết hết mọi thứ”.

### 15.1. Khởi tạo draft không có nghĩa phải đồng bộ hai chiều

Ví dụ component nhận profile đã lưu và xây draft:

~~~ts
function initializeForm(
  form: FormGroup<{
    displayName: FormControl<string>;
    newsletter: FormControl<boolean>;
  }>,
  saved: { displayName: string; newsletter: boolean },
): void {
  form.reset({
    displayName: saved.displayName,
    newsletter: saved.newsletter,
  }, { emitEvent: false });
}
~~~

`reset` phù hợp khi bắt đầu phiên chỉnh sửa, nhưng **không nên tự động reset mỗi lần Store phát**. Nếu server cập nhật profile trong lúc form đang dirty, reset vô điều kiện có thể **xóa những gì người dùng đang nhập**.

Cần chính sách cụ thể: chỉ khởi tạo một lần, hỏi khi có conflict, merge theo field hoặc giữ draft rồi hiển thị “dữ liệu nguồn đã thay đổi”.

### 15.2. Submit là một command, không phải lưu từng ký tự

~~~ts
if (profileDraft.valid && !profileDraft.pending) {
  const submitted = profileDraft.getRawValue();

  store.dispatch(ProfileActions.saveRequested({
    submitted,
  }));
}
~~~

Đây là cấu trúc minh họa, giả định `ProfileActions.saveRequested` đã được định nghĩa. Action **mang snapshot đã được người dùng gửi**, không phải `FormGroup` instance hay trạng thái focus.

Server phải xác thực lại input và quyền truy cập. Client validation giúp UX nhưng không thay thế kiểm soát backend.

### 15.3. Wizard qua nhiều route là ngoại lệ đáng cân nhắc

Nếu draft phải tồn tại qua nhiều bước/route, state có thể cần ở một **wizard feature service** hoặc NgRx feature tùy nhu cầu chia sẻ/truy vết. Không vì tên “form draft” mà mặc định bắt nó luôn local. Quyết định vẫn dựa vào owner và lifetime.

## 16. URL state: có khi Router mới là nguồn sự thật

Một bộ lọc cần copy link cho đồng nghiệp:

~~~text
/catalog?q=rxjs&category=books&page=2
~~~

Nếu bạn đặt `q/category/page` chỉ trong root Store, người nhận link chưa chắc tái tạo được cùng màn hình. Phím Back/Forward cũng có thể không cập nhật bộ lọc nếu Store không đồng bộ với Router.

**Khi trạng thái phải hiện diện trong URL và lịch sử điều hướng, Router là nguồn sự thật phù hợp.**

~~~ts
import { ActivatedRoute, Router } from '@angular/router';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

// Trong một component/service đã inject route và router:
const query$ = route.queryParamMap.pipe(
  map(params => ({
    term: params.get('q')?.trim() ?? '',
    category: params.get('category') ?? 'all',
    page: Math.max(1, Number(params.get('page') ?? 1) || 1),
  })),
  distinctUntilChanged((a, b) =>
    a.term === b.term &&
    a.category === b.category &&
    a.page === b.page,
  ),
);
~~~

Ở production, hãy validate enum category, giới hạn page trong phạm vi hợp lý và quyết định cách xử lý query lỗi. Ví dụ chỉ tập trung vào **nguồn state là URL**.

### 16.1. Command cập nhật URL thay vì set hai bản sao

~~~ts
function goToPage(page: number): void {
  void router.navigate([], {
    relativeTo: route,
    queryParams: { page },
    queryParamsHandling: 'merge',
  });
}
~~~

Ở đây, Router xử lý navigation. Consumer khác đọc `queryParamMap`. Không cần vừa `pageSignal.set(page)`, vừa `dispatch(pageChanged)`, vừa gọi `router.navigate` nếu các nơi đều tự nhận là nguồn chính.

### 16.2. Có nên đưa Router state vào NgRx?

Ứng dụng sử dụng NgRx có thể tích hợp `@ngrx/router-store` và selectors để đọc routing state. Nhưng **đó là một adapter/integration**, không có nghĩa URL phải bị nhân bản thành nhiều Writable fields độc lập.

Nếu cả Router và Store cùng nắm query, cần định nghĩa rõ chiều nguồn và cơ chế đồng bộ. Đừng dispatch action từ mỗi `queryParamMap` rồi lại tự navigate từ mọi reducer/effect theo cách tạo vòng lặp.

### 16.3. Draft tìm kiếm khác query đã áp dụng

Người dùng có thể gõ `'angul'` nhưng chưa bấm Tìm. URL vẫn là `q=rxjs`. Hai giá trị không mâu thuẫn:

- `searchDraft = 'angul'`: trạng thái input cục bộ.
- `appliedQuery = 'rxjs'`: truy vấn đã áp dụng từ URL.

Chúng có **ý nghĩa khác nhau**. Khi submit, điều hướng URL sang query mới; khi Back, cập nhật applied state theo Router và điều chỉnh draft nếu policy UX yêu cầu.

## 17. Dữ liệu server: Store có thể là cache, nhưng không bắt buộc

Một trang tìm sản phẩm dùng API chỉ cho chính màn hình. Có nhất thiết lưu response vào NgRx? Không.

### 17.1. Khi nào kết quả HTTP nên ở feature-local state?

- Không có component khác cần dùng dữ liệu.
- Query chỉ có nghĩa trong màn hình.
- Rời màn hình có thể bỏ cache và hủy GET pending.
- Chỉ cần loading/ready/empty/error cho view.
- Không có quy tắc cập nhật entity chung.

Một Observable + `AsyncPipe` hoặc `rxResource`/`toSignal` ở component/feature scope có thể rõ hơn Store.

### 17.2. Khi nào server response đáng cân nhắc trong NgRx?

- Nhiều route/feature cần cùng entity và muốn cập nhật thống nhất.
- Cần selectors theo nhiều tiêu chí và normalization.
- Có optimistic update/reconciliation liên quan nhiều consumer.
- Cần tránh tải lại bằng cache policy được thiết kế rõ.
- Team đã có Effects và chuẩn error/loading/invalidation phù hợp.

**Nhưng NgRx Store không tự biến dữ liệu server thành cache đúng nghĩa.** Bạn vẫn cần key theo query/user, policy stale, invalidation, retry, error và TTL nếu nghiệp vụ yêu cầu.

### 17.3. Remote source of truth khác client snapshot

Ngay cả khi Store giữ `products`, backend vẫn có thể là **nguồn xác nhận cuối** cho giá, quyền truy cập và tồn kho. Store đang giữ **snapshot/cache** của server state, không biến client thành authority.

Không nên dùng snapshot lưu lâu để xác nhận thanh toán mà không kiểm tra lại backend.

## 18. Ví dụ tìm kiếm HTTP cục bộ, không đưa mọi response vào Store

Màn hình dưới đây tự quản lý input và GET. Nó không dispatch mỗi ký tự; favorite IDs vẫn có thể do NgRx quản lý ở những màn hình khác.

### 18.1. API service

~~~ts
// catalog-search-api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';

export interface SearchProduct {
  readonly id: string;
  readonly name: string;
}

@Injectable()
export class CatalogSearchApi {
  private readonly http = inject(HttpClient);

  search(term: string) {
    return this.http.get<readonly SearchProduct[]>(
      '/api/products',
      { params: { q: term } },
    );
  }
}
~~~

### 18.2. View-model phân biệt dữ liệu và lỗi

~~~ts
type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | {
      kind: 'ready';
      query: string;
      items: readonly SearchProduct[];
    }
  | { kind: 'empty'; query: string }
  | {
      kind: 'error';
      query: string;
      message: string;
    };
~~~

### 18.3. Component với một HTTP pipeline

~~~ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  merge,
  of,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';
import {
  CatalogSearchApi,
  SearchProduct,
} from './catalog-search-api';

type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | {
      kind: 'ready';
      query: string;
      items: readonly SearchProduct[];
    }
  | { kind: 'empty'; query: string }
  | {
      kind: 'error';
      query: string;
      message: string;
    };

@Component({
  selector: 'app-catalog-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  providers: [CatalogSearchApi],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="catalog-term">Tìm sản phẩm</label>
    <input
      id="catalog-term"
      [formControl]="termControl"
    />

    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm {{ vm.query }}...</p>
        }
        @case ('ready') {
          <ul>
            @for (item of vm.items; track item.id) {
              <li>{{ item.name }}</li>
            }
          </ul>
        }
        @case ('empty') {
          <p>Không có kết quả cho "{{ vm.query }}".</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `,
})
export class CatalogSearchComponent {
  private readonly api = inject(CatalogSearchApi);

  readonly termControl = new FormControl('', {
    nonNullable: true,
  });

  private readonly query$ = merge(
    of(this.termControl.value.trim()),
    this.termControl.valueChanges.pipe(
      map(value => value.trim()),
      debounceTime(300),
    ),
  ).pipe(
    distinctUntilChanged(),
  );

  readonly vm$ = this.query$.pipe(
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchVm>({ kind: 'idle' });
      }

      return this.api.search(query).pipe(
        map((items): SearchVm =>
          items.length === 0
            ? { kind: 'empty', query }
            : { kind: 'ready', query, items },
        ),
        catchError(() => of<SearchVm>({
          kind: 'error',
          query,
          message: 'Không tải được sản phẩm.',
        })),
        startWith({
          kind: 'loading' as const,
          query,
        }),
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
~~~

Giả định ứng dụng đã đăng ký `provideHttpClient()` và endpoint `GET /api/products?q=...` trả mảng sản phẩm. `CatalogSearchApi` được provide tại component; chính UI là consumer duy nhất trong ví dụ.

### 18.4. Vì sao không cần NgRx cho những trạng thái này?

- `termControl` sở hữu draft; không feature nào khác đọc nó.
- `query$` chuẩn hóa và debounce sự kiện nhập.
- `switchMap` unsubscribe GET cũ khi query mới có hiệu lực.
- Mỗi inner phát `loading`, `ready/empty` hoặc `error`.
- `catchError` trong inner giữ outer input stream sống sau lỗi.
- `AsyncPipe` quản lý subscription theo view, dọn khi destroy.
- `shareReplay(refCount:true)` chia sẻ upstream giữa consumer đồng thời nếu có; template vẫn dùng **một alias**.

**Không có lý do nghiệp vụ bắt buộc tạo actions `searchTermChanged`, `searchStarted`, `searchSucceeded` cho đúng một ô nhập chỉ thuộc màn hình**, dù dùng NgRx vẫn thực hiện được.

### 18.5. Thời điểm hủy có giới hạn

Vì `debounceTime(300)` đứng trước `switchMap`, GET A chỉ bị unsubscribe khi query B **đã qua debounce**. Nếu UX yêu cầu hủy ngay khi người dùng bắt đầu sửa input, cần cấu trúc khác (ví dụ outer `switchMap` trước timer trì hoãn GET). Không nhầm debounce giảm request với hủy ngay ở mọi phím gõ.

### 18.6. Khi rời màn hình

`AsyncPipe` unsubscribe khi view bị destroy; với `refCount:true`, upstream có thể dừng khi không còn subscriber, bao gồm HTTP pending. Điều đó không chứng minh server chưa nhận request; nó chỉ bảo đảm client không tiếp tục tiêu thụ kết quả lỗi thời theo subscription ấy.

## 19. Khi mở rộng tính năng, quyết định có thể thay đổi

Hôm nay API search chỉ thuộc CatalogSearch. Ngày mai có thể có:

- Search result dùng đồng thời bởi list và bản đồ.
- Nhiều route muốn reuse cùng một entity cache.
- Một tác vụ chỉnh sửa sản phẩm có thể cập nhật tất cả màn hình.
- Báo cáo/analytics cần truy vết những command chia sẻ.

Khi đó, hãy **đánh giá lại ownership**. Có thể đưa dữ liệu vào feature-scoped service, NgRx SignalStore/ComponentStore, NgRx Store hoặc cache có query keys. Không phải thay đổi nào cũng cần root-level state.

### 19.1. Migrate state theo thứ tự an toàn

1. Định nghĩa nguồn sự thật hiện tại và các consumer.
2. Xác định state nào thật sự phải chia sẻ, không kéo luôn hover/focus.
3. Thiết kế public read API và command API.
4. Chuyển dữ liệu shared sang owner mới.
5. Để component đọc state shared mới và giữ draft UI cục bộ.
6. Loại bỏ bản sao writable cũ, tránh hai chiều sync.
7. Viết test tại ranh giới “consumer A cập nhật → consumer B thấy”.
8. Kiểm tra lifecycle khi rời và vào lại route.

### 19.2. Di chuyển theo nhu cầu, không vì đã cài thư viện

Một ứng dụng đã có `@ngrx/store` vẫn có thể dùng `signal(false)` cho panel. Một codebase dùng chủ yếu Signals vẫn có thể thêm NgRx feature cho domain phức tạp. Lựa chọn công cụ phụ thuộc vào **ranh giới dữ liệu**, không phải việc muốn mọi dòng code có cùng nhãn công nghệ.

## 20. Feature-scoped service là lựa chọn trung gian

Có trường hợp hai component con cùng cần state nhưng không cần global Store.

~~~ts
import {
  Injectable,
  signal,
} from '@angular/core';

@Injectable()
export class FilterPanelState {
  private readonly openSource = signal(false);

  readonly isOpen = this.openSource.asReadonly();

  toggle(): void {
    this.openSource.update(open => !open);
  }

  close(): void {
    this.openSource.set(false);
  }
}
~~~

Provide ở feature parent:

~~~ts
import { Component } from '@angular/core';

@Component({
  selector: 'app-catalog-feature',
  standalone: true,
  imports: [
    FilterToolbarComponent,
    ProductTableComponent,
  ],
  providers: [FilterPanelState],
  template: `
    <app-filter-toolbar />
    <app-product-table />
  `,
})
export class CatalogFeatureComponent {}
~~~

`FilterToolbarComponent` và `ProductTableComponent` là hai component giả định được định nghĩa/import trong ứng dụng. Nếu cả hai inject `FilterPanelState` mà **không provide lại**, chúng dùng cùng instance parent.

### 20.1. Tại sao không phải root Store?

- Chỉ hai component trong cùng feature cần trạng thái này.
- Khi feature destroy, panel có thể trở về đóng mà không cần dispatch reset.
- Không cần lịch sử action toàn app.
- API `toggle/close` đủ để bảo vệ quyền ghi.
- Dữ liệu không cần được deep-link.

Điều này không loại trừ NgRx; nó chỉ tránh mở rộng phạm vi state quá mức khi **vòng đời feature** là owner thực.

### 20.2. Root service cũng có thể dùng chung, nhưng cần chủ đích

`@Injectable({ providedIn: 'root' })` có thể tạo shared state giống về lifetime với root Store. Nhưng dùng root service cho panel tạm vẫn dẫn đến **câu hỏi reset**. Tên công cụ khác nhau không tự giải quyết lỗi đặt state ở sai scope.


## 21. NgRx Effects cho dữ liệu shared thật sự cần HTTP

Khi dữ liệu phải được nhiều feature sử dụng và được server xác nhận, NgRx Effects giúp tách side effect khỏi reducer. Ví dụ hồ sơ công khai của người dùng được header và trang Account cùng đọc.

### 21.1. State và actions chuyên cho profile

~~~ts
interface UserProfile {
  readonly id: string;
  readonly displayName: string;
}

type ProfileLoadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready'; profile: UserProfile }
  | { kind: 'error'; message: string };
~~~

~~~ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

export const ProfileActions = createActionGroup({
  source: 'Profile API',
  events: {
    'Load Requested': emptyProps(),
    'Load Succeeded': props<{ profile: UserProfile }>(),
    'Load Failed': props<{ message: string }>(),
  },
});
~~~

Trạng thái `loading` ở đây **thuộc operation tải profile**, không phải một `globalLoading` áp dụng cho mọi HTTP toàn ứng dụng.

### 21.2. Effect gọi API, reducer nhận kết quả

~~~ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';

@Injectable()
export class ProfileEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProfileApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProfileActions.loadRequested),

      // Chính sách minh họa: lượt tải mới nhất thắng.
      switchMap(() =>
        this.api.loadCurrentProfile().pipe(
          map(profile =>
            ProfileActions.loadSucceeded({ profile }),
          ),
          catchError(() => of(
            ProfileActions.loadFailed({
              message: 'Không tải được hồ sơ.',
            }),
          )),
        ),
      ),
    ),
  );
}
~~~

`ProfileApi` là service giả định cung cấp Observable từ `HttpClient`; cần định nghĩa/import provider đúng dự án. NgRx standalone có thể đăng ký Effect qua `provideEffects(ProfileEffects)` tại injector phù hợp.

**Điểm cần thấy:** lưu `loading/ready/error` của profile trong NgRx hợp lý **nếu nhiều consumer cần cùng trạng thái và cùng nguồn dữ liệu**. Nếu chỉ một dialog cần gọi API kiểm tra username, cả một feature toàn app có thể là quá mức.

### 21.3. Hai component cùng dispatch load thì sao?

Đưa dữ liệu vào Store **không tự ngăn HTTP trùng**. Nếu header và account page cùng dispatch `loadRequested`, Effect dùng `switchMap` có thể hủy GET đầu và bắt đầu GET mới.

Tùy nhu cầu:

- Chỉ một owner bootstrap/feature dispatch load.
- Dùng trạng thái cache `ready/loading` và chính sách invalidation để tránh GET thừa.
- Dùng operator khác nếu muốn bỏ yêu cầu trùng trong khi đang tải.
- Dùng query cache theo key/TTL nếu bài toán chủ yếu là caching.

Không áp `exhaustMap` cho mọi refresh mà không xét quyền refresh, cũng không dùng `switchMap` mặc định cho command ghi quan trọng.

### 21.4. Sau lỗi vẫn phải nhận yêu cầu mới

`catchError` ở **inner** chuyển lỗi thành `loadFailed`, outer Actions stream còn sống. Đặt `catchError` sai cấp có thể làm Effect hoàn tất sau lỗi đầu tiên.

## 22. Store global không có nghĩa một loading flag toàn cục

Một ứng dụng có GET, PUT và DELETE độc lập. Cách làm thiếu ngữ nghĩa:

~~~ts
interface BadAppState {
  readonly loading: boolean;
  readonly errorMessage: string | null;
}
~~~

GET danh mục hoàn tất khi PUT vẫn pending có thể đặt `loading=false` và bật nút Lưu quá sớm. Lỗi của một thao tác cũng có thể xóa thông báo của thao tác khác.

Tốt hơn:

~~~ts
interface WorkspaceState {
  readonly catalog: CatalogLoadState;
  readonly profile: ProfileLoadState;
  readonly savePreferences: SavePreferencesState;
}
~~~

Mỗi operation có state riêng và reducer cập nhật đúng nhánh liên quan. `CatalogLoadState`/`SavePreferencesState` ở đây là kiểu minh họa của feature, cần định nghĩa theo domain thực tế.

### 22.1. Khi nào cần tổng hợp?

Một banner toàn trang đôi khi cần biết liệu có công việc nào đang chạy:

~~~ts
const selectAnyBusy = createSelector(
  selectCatalogStatus,
  selectProfileStatus,
  selectSaveStatus,
  (catalog, profile, save) =>
    catalog === 'loading' ||
    profile === 'loading' ||
    save === 'saving',
);
~~~

Đoạn minh họa giả định ba selectors đã được định nghĩa. `selectAnyBusy` hữu ích cho một biểu tượng tổng hợp, nhưng nút Lưu phải dựa trên **save status**, không phải mọi request của ứng dụng.

### 22.2. Pending một dòng danh sách nên giữ ở đâu?

Nếu chỉ component hiện tại xóa dòng `p4`, một `signal<Record<string, DeleteState>>` cục bộ hoặc feature service có thể đủ.

Nếu nhiều màn hình cùng sửa entity và cần nhìn thấy đồng thời trạng thái xóa, keyed state trong NgRx feature có thể hợp lý. Quyết định vẫn dựa trên **người tiêu thụ và vòng đời**.

### 22.3. Cancel client không phải rollback server

Khi view destroy, `AsyncPipe`/`toSignal` hoặc `takeUntilDestroyed` có thể hủy subscription HTTP. Nếu request là POST thanh toán hoặc DELETE, server có thể đã xử lý. Không tự gán “đã hủy hoàn toàn” hay “đã lưu thành công” khi chưa có xác nhận theo hợp đồng.

## 23. Vòng đời: NgRx Store, local Signal và Observable sống bao lâu?

| Nguồn/owner | Lifetime thường gặp | Cleanup/điều kiện |
| --- | --- | --- |
| Local `signal(...)` trong component | Component instance | Biến mất theo instance |
| `computed(...)` trong component | Theo Signal owner/dependency | Không tự thực hiện HTTP |
| `FormControl` local | Component/form instance | Subscription ngoài form vẫn cần cleanup |
| `vm$ | async` | View/pipe | AsyncPipe unsubscribe khi view destroy |
| `toSignal(observable$)` | Injection context khi tạo | Subscribe ngay; mặc định cleanup theo DestroyRef |
| Manual `subscribe()` | Theo code tạo subscription | `takeUntilDestroyed` hoặc explicit teardown |
| Component-provided service | Component injector | Cleanup tài nguyên của service |
| Root NgRx Store | Root injector | Có thể tồn tại qua nhiều route |
| Feature registration | Injector/registration thực tế | Xác minh lazy route/reuse |
| NgRx Effect | Injector đăng ký Effect | Không tự thuộc component dispatch |
| URL/route params | Router/history | Quan sát qua ActivatedRoute/Router |

### 23.1. Hủy component không xóa root Store

~~~text
ProductExplorer bị destroy:
  searchDraft            -> biến mất theo component
  advancedOpen           -> biến mất theo component
  favoriteIds selector   -> consumer không còn đọc
  NgRx favorites feature -> tiếp tục nếu provider còn sống
  FavoritesHeader        -> vẫn đọc favorites được
~~~

Đây là lý do thật sự để phân biệt lifetime. Nếu favorites là một draft chỉ dùng trong dialog, cho nó sống cùng root Store có thể là sai scope.

### 23.2. Feature route và RouteReuseStrategy

Router có thể giữ/reuse component hoặc injector theo chiến lược phù hợp. “Rời URL” không luôn đồng nghĩa owner destroy ngay. Với subscription chỉ dọn nhờ `DestroyRef`, phải kiểm thử lifetime của provider/consumer thực tế.

### 23.3. Không subscribe chỉ để tạo bản sao writable

~~~ts
// Không cần cho trường hợp chỉ đọc:
store.select(selectFavoriteCount).subscribe(count => {
  localCount.set(count);
});
~~~

Code trên tạo một subscription thêm và `localCount` writable có thể lệch nguồn. Tốt hơn:

~~~ts
readonly favoriteCount = store.selectSignal(
  selectFavoriteCount,
);
~~~

Hoặc template dùng `store.select(selectFavoriteCount) | async`. Chỉ tạo **một read bridge**, không tạo nguồn ghi thứ hai.

## 24. Bảo mật, quyền riêng tư và SSR

### 24.1. Không đưa secret vào Store/DevTools chỉ vì dễ debug

Actions và state có thể lọt vào logs, instrumentation hoặc DevTools. Tránh dispatch cả:

- Mật khẩu, mã OTP và token.
- Thông tin thanh toán nhạy cảm.
- Form draft chứa dữ liệu cá nhân không cần chia sẻ.
- Raw HTTP error payload có thông tin nội bộ.
- Đối tượng Request/Response hoặc DOM node không serializable.

NgRx DevTools hữu ích cho debugging nhưng có rủi ro nếu state chứa secret. Nên giới hạn dữ liệu cần thiết, không log thông tin nhạy cảm và không coi client state là chỗ lưu bí mật an toàn.

### 24.2. NgRx state không phải kiểm soát phân quyền

Một `isAdmin` trong Store có thể dùng cho UI ẩn nút, nhưng backend vẫn phải kiểm tra quyền khi gọi API. Client state có thể bị sửa, nên không phải access-control boundary.

### 24.3. SSR cần cô lập request

Với Angular SSR, một root injector ứng dụng render cho mỗi request cần được cô lập đúng thiết kế. Không tạo một biến mutable module-level giữ hồ sơ người A rồi vô tình dùng khi render cho người B:

~~~ts
// Nguy hiểm nếu dùng như singleton mutable ngoài SSR request scope:
let currentUserProfile: UserProfile | null = null;
~~~

Khi chuyển state từ SSR sang client lúc hydration, chỉ chuyển dữ liệu đúng người dùng và không serialize token/secret tùy tiện. Root Store phía một app client khác với biến singleton toàn server.

### 24.4. Persist cần policy, không persist toàn bộ root state

Nếu yêu thích phải tồn tại qua reload, cân nhắc backend hoặc persistence có version, validation, migration và cleanup khi logout. Không tự động ghi **toàn bộ** root Store vào `localStorage`; nó có thể giữ state riêng tư, dữ liệu stale hoặc object không serializable.

Một `advancedOpen` chỉ cần trong component không nên được persist vô hạn nếu UX không yêu cầu.

## 25. Hiệu năng: đừng mặc định mọi UI event là business action

NgRx reducers/selectors có thể rất hiệu quả khi immutable, nhưng dispatch mọi thao tác high-frequency local vẫn tăng công việc và lượng action log.

~~~ts
// Không nên mặc định cho một tooltip cục bộ:
onMouseMove(event: MouseEvent): void {
  store.dispatch(
    PointerActions.moved({
      x: event.clientX,
      y: event.clientY,
    }),
  );
}
~~~

Nếu chỉ tooltip dùng vị trí chuột, local handler/Signal hoặc RxJS sampling thường rõ hơn. Nếu có shared pointer stream thực sự cần nhiều consumer, hãy định nghĩa contract và cân nhắc throttle/audit theo nhu cầu.

### 25.1. Memoization không thay immutable update

Reducer mutate mảng rồi trả cùng reference có thể khiến selectors không phát lại đúng. Viết immutable update và test snapshot trước; không dùng `markForCheck` để che lỗi state mutation.

### 25.2. Dữ liệu entity nên chuẩn hóa khi thật sự cần

Nhiều bản sao Product ở nhiều feature có thể lệch giá/tên. NgRx Entity hoặc normalized record giúp cập nhật cùng entity nhất quán. Nhưng không cần xây entity cache phức tạp cho một dropdown có 5 lựa chọn tĩnh.

### 25.3. Cache cần key và invalidation dù dùng NgRx

`shareReplay` lẫn NgRx Store đều không tự biết server data đã stale. Cần rõ:

- Cache key gồm query, page, user hay tenant nào?
- Bao lâu phải refresh?
- Một mutation nào làm invalidation?
- Error/retry có được lưu không?
- Logout có xóa state của phiên trước không?
- Back/Forward có phục hồi đúng query không?

## 26. Unit test reducer: shared state phải bất biến

Reducer là hàm thuần; không cần TestBed/HttpClient để test.

~~~ts
import { FavoritesActions } from './favorites.actions';
import { favoritesReducer } from './favorites.reducer';
import { initialFavoritesState } from './favorites.state';

describe('favoritesReducer', () => {
  it('toggle một ID rồi toggle lại trở về rỗng', () => {
    const first = favoritesReducer(
      initialFavoritesState,
      FavoritesActions.toggled({ productId: 'p1' }),
    );

    expect(first.favoriteIds).toEqual(['p1']);
    expect(initialFavoritesState.favoriteIds).toEqual([]);

    const second = favoritesReducer(
      first,
      FavoritesActions.toggled({ productId: 'p1' }),
    );

    expect(second.favoriteIds).toEqual([]);
    expect(first.favoriteIds).toEqual(['p1']);
  });

  it('clear khi đã rỗng là no-op', () => {
    const result = favoritesReducer(
      initialFavoritesState,
      FavoritesActions.cleared(),
    );

    expect(result).toBe(initialFavoritesState);
  });

  it('ID trống không thay state', () => {
    const result = favoritesReducer(
      initialFavoritesState,
      FavoritesActions.toggled({ productId: '  ' }),
    );

    expect(result).toBe(initialFavoritesState);
  });
});
~~~

### 26.1. Selector chỉ dẫn xuất count

~~~ts
import { selectFavoriteCount } from './favorites.feature';

it('selector tính count từ IDs', () => {
  expect(selectFavoriteCount.projector(['p1', 'p2'])).toBe(2);
  expect(selectFavoriteCount.projector([])).toBe(0);
});
~~~

### 26.2. Kiểm tra invariant qua nhiều actions

~~~ts
it('toggle nhiều lần không tạo ID trùng', () => {
  let state = initialFavoritesState;

  for (const id of ['p1', 'p2', 'p1', 'p3', 'p2']) {
    state = favoritesReducer(
      state,
      FavoritesActions.toggled({ productId: id }),
    );
  }

  expect(state.favoriteIds).toEqual(['p3']);
  expect(
    new Set(state.favoriteIds).size,
  ).toBe(state.favoriteIds.length);
});
~~~

Từ rỗng, bật p1, bật p2, tắt p1, bật p3, tắt p2 → còn p3. Test không chỉ nhìn kết quả cuối mà cũng nên xác nhận snapshot state trước không bị mutate.


## 27. Test integration: một Store chung, nhiều component và local state riêng

Unit test reducer chưa đủ để chứng minh Header và Explorer nhận **cùng state đã đăng ký qua DI**. Integration test nên dựng hai component trong một host.

### 27.1. Host chứa hai consumer

~~~ts
import { Component } from '@angular/core';
import { FavoritesHeaderComponent } from './favorites-header.component';
import { ProductExplorerComponent } from './product-explorer.component';

@Component({
  selector: 'app-favorites-host',
  standalone: true,
  imports: [
    FavoritesHeaderComponent,
    ProductExplorerComponent,
  ],
  template: `
    <app-favorites-header />
    <app-product-explorer />
  `,
})
class FavoritesHostComponent {}
~~~

### 27.2. Một toggle phải cập nhật cả Header

~~~ts
import { TestBed } from '@angular/core/testing';
import { provideState, provideStore } from '@ngrx/store';
import { favoritesFeature } from './favorites.feature';

it('toggle tại Explorer cập nhật số lượng trên Header', () => {
  TestBed.configureTestingModule({
    imports: [FavoritesHostComponent],
    providers: [
      provideStore(),
      provideState(favoritesFeature),
    ],
  });

  const fixture = TestBed.createComponent(FavoritesHostComponent);
  fixture.detectChanges();

  const count = () =>
    fixture.nativeElement.querySelector(
      '[data-testid="favorite-count"]',
    ).textContent.trim();

  expect(count()).toBe('0');

  const favoriteButton: HTMLButtonElement =
    fixture.nativeElement.querySelector(
      '[data-testid="favorite-p1"]',
    );

  favoriteButton.click();
  fixture.detectChanges();

  expect(count()).toBe('1');
  expect(favoriteButton.textContent).toContain('Bỏ yêu thích');

  favoriteButton.click();
  fixture.detectChanges();

  expect(count()).toBe('0');

  fixture.destroy();
});
~~~

Test này xác nhận **một action từ Explorer dẫn tới cùng shared state mà Header đọc**, không có EventEmitter hay Subject riêng nối hai component.

### 27.3. Local input không nên dispatch action

~~~ts
import { Store } from '@ngrx/store';

it('nhập search draft không dispatch action shared', () => {
  TestBed.configureTestingModule({
    imports: [FavoritesHostComponent],
    providers: [
      provideStore(),
      provideState(favoritesFeature),
    ],
  });

  const fixture = TestBed.createComponent(FavoritesHostComponent);
  fixture.detectChanges();

  const store = TestBed.inject(Store);
  const dispatchSpy = spyOn(store, 'dispatch');

  const input: HTMLInputElement =
    fixture.nativeElement.querySelector('#product-search');

  input.value = 'Angular';
  input.dispatchEvent(new Event('input'));

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Sách Angular');

  expect(dispatchSpy).not.toHaveBeenCalled();

  expect(
    fixture.nativeElement.querySelector(
      '[data-testid="favorite-count"]',
    ).textContent.trim(),
  ).toBe('0');

  fixture.destroy();
});
~~~

Đây là phép kiểm tra **hành vi không được xảy ra**: ô search chỉ thuộc Explorer thì không phát một business action toàn app. Với một feature thực tế có effects nền tự dispatch, cần cô lập chúng trong test hoặc chỉ spy đúng action liên quan thay vì đếm mọi dispatch không liên quan.

### 27.4. Local reset khi tạo instance mới, shared vẫn giữ

~~~ts
it('Explorer mới reset draft nhưng favorites vẫn giữ', () => {
  TestBed.configureTestingModule({
    imports: [ProductExplorerComponent],
    providers: [
      provideStore(),
      provideState(favoritesFeature),
    ],
  });

  const store = TestBed.inject(Store);

  store.dispatch(
    FavoritesActions.toggled({ productId: 'p2' }),
  );

  const first = TestBed.createComponent(ProductExplorerComponent);
  first.componentInstance.searchDraft.set('RxJS');

  expect(first.componentInstance.searchDraft()).toBe('RxJS');
  first.destroy();

  const second = TestBed.createComponent(ProductExplorerComponent);

  expect(second.componentInstance.searchDraft()).toBe('');
  expect(second.componentInstance.favoriteIds())
    .toContain('p2');

  second.destroy();
});
~~~

Hai fixtures dùng cùng TestBed injector trong một test, nên root feature state có thể còn; local Signal được tạo mới. Nếu tạo một ứng dụng/TestBed hoàn toàn mới, Store có thể về initial state: đó là **một lifetime khác**.

## 28. Test local HTTP: vẫn cần cancellation và cleanup dù không dùng Store

`CatalogSearchComponent` ở mục 18 chỉ sở hữu kết quả của màn hình, nhưng vẫn phải hủy GET cũ và dọn subscription.

### 28.1. Debounce và hủy request A khi B tới

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';

it('search local debounce và hủy GET cũ', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CatalogSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  // Initial term rỗng nên chỉ phát idle.
  http.expectNone(req => req.url === '/api/products');

  component.termControl.setValue('angular');

  tick(299);
  http.expectNone(req => req.url === '/api/products');

  tick(1);

  const requestA = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular',
  );

  component.termControl.setValue('rxjs');
  tick(300);

  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'rxjs',
  );

  requestB.flush([
    { id: 'r1', name: 'RxJS căn bản' },
  ]);

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('RxJS căn bản');

  http.verify({ ignoreCancelled: true });
  fixture.destroy();
}));
~~~

Test chứng minh local state vẫn có thể xử lý thời gian và HTTP **mà không cần NgRx actions**. Vì `debounceTime` đứng trước `switchMap`, A bị unsubscribe khi B **đi qua debounce**, không nhất thiết ngay lần gõ đầu.

### 28.2. HTTP lỗi rồi query mới vẫn chạy

~~~ts
it('HTTP lỗi không kết thúc luồng input', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CatalogSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  component.termControl.setValue('angular');
  tick(300);

  const failed = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  failed.flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Không tải được sản phẩm.');

  component.termControl.setValue('rxjs');
  tick(300);

  const recovered = http.expectOne(req =>
    req.params.get('q') === 'rxjs',
  );

  recovered.flush([
    { id: 'ok', name: 'Học RxJS' },
  ]);

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Học RxJS');

  http.verify();
  fixture.destroy();
}));
~~~

`catchError` nằm **trong HTTP inner** nên lỗi một request không hoàn tất outer `valueChanges` stream. Không biến lỗi 503 thành `items=[]`, vì “không có kết quả” khác “không tải được”.

### 28.3. Destroy view dọn GET pending

~~~ts
it('destroy view hủy GET pending', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CatalogSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogSearchComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  component.termControl.setValue('angular');
  tick(300);

  const pending = http.expectOne(req =>
    req.params.get('q') === 'angular',
  );

  fixture.destroy();

  expect(pending.cancelled).toBe(true);
  http.verify({ ignoreCancelled: true });
}));
~~~

`cancelled === true` chứng minh Angular client đã unsubscribe; nó không chứng minh backend chưa nhận GET. Với lệnh ghi đã tới server, càng không thể suy ra công việc đã rollback.

## 29. Những anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| Mọi state vào root Store | Scope quá lớn, khó reset | Đặt ở owner nhỏ nhất phù hợp |
| Dispatch từng ký tự chỉ để lọc list local | Nhiều action không có consumer shared | Local Signal/FormControl |
| Lưu cả `favoriteIds` và `favoriteCount` writable | Hai nguồn sự thật có thể lệch | Selector count |
| Copy Store vào WritableSignal rồi sync hai chiều | Race/loop và state trùng | Read-only selector; draft tách nghĩa |
| Đặt hover/focus vào app state | Noise và lifetime sai | Component/directive |
| Root service cho modal ngắn hạn | State cũ còn lại | Provide ở modal/feature |
| Giữ filter cần deep link chỉ trong Store | Link/Back không tái hiện | Router query params |
| Vừa Router vừa Store cùng ghi query không có chiều nguồn | Hai nguồn sự thật | Adapter/quy tắc đồng bộ rõ |
| Mọi HTTP response vào Store | Cache và cleanup phức tạp | Local RxJS/resource nếu không cần chia sẻ |
| Cho rằng NgRx tự tạo cache chính xác | Dữ liệu stale/duplicate GET | Cache key, TTL/invalidation |
| Reducer mutate array | Selector không cập nhật đúng | Immutable update |
| Reducer gọi HttpClient/localStorage | Không còn thuần, khó test | Effect/service |
| Lưu password/OTP trong actions | Lộ qua logs/DevTools | Giữ dữ liệu nhạy cảm cục bộ và hạn chế log |
| Dùng một `globalLoading` cho mọi HTTP | Race khi request chồng lấn | Status theo operation |
| Dispatch `saved` trước response | Báo thành công sai | Response xác nhận mới cập nhật |
| `switchMap` cho mọi POST | Cancel client không rollback server | Concurrency/idempotency riêng |
| Root Store giữ state user A sau logout | Có thể lộ/stale dữ liệu | Clear đúng phiên và cache |
| Không test local state độc lập | Lỗi action thừa không bị phát hiện | Assert local input không dispatch |
| Không test consumer shared | Header và page có thể lệch | Host integration test |
| Không test subscription teardown | HTTP/listener sống lâu hơn owner | HTTP cancellation/teardown tests |

## 30. Checklist quyết định nơi đặt state

Trước khi thêm một field mới vào NgRx Store, hãy trả lời:

1. **Nó là business state, server cache, UI tạm thời hay form draft?**
2. **Ai cần đọc?** Có thật sự nhiều feature/route không?
3. **Ai có quyền ghi?** Một component, feature hay workflow thống nhất?
4. **Owner/lifetime là gì?** Component, modal, feature, app session hay server?
5. **Rời màn hình nên giữ hay bỏ state này?**
6. **Có cần deep link/Back/Forward không?** Nếu có, xem URL.
7. **Có một nguồn sự thật khác đang tồn tại không?**
8. **Có thể dùng selector/computed thay vì tạo field writable không?**
9. **Có cần action trace/audit thật không?**
10. **Có dữ liệu nhạy cảm không?** Nếu có, hạn chế đưa vào Store/log.
11. **Dữ liệu có từ API không?** Cache key, stale và invalidation được định nghĩa chưa?
12. **GET cũ có cần hủy khi query mới đến không?**
13. **Command ghi cần idempotency hay xử lý tuần tự không?**
14. **Form draft được commit lúc nào?**
15. **Server state đổi khi form dirty thì xử lý conflict ra sao?**
16. **Feature registration có đúng DI scope không?**
17. **Có nhiều consumer cùng dispatch load gây duplicate GET không?**
18. **Reducer/selectors đã có test bất biến và dẫn xuất chưa?**
19. **Local input có test không dispatch không?**
20. **Action từ component A có phản ánh ở component B không?**
21. **Owner destroy có dọn HTTP/subscription không?**
22. **Logout/reload có reset state theo đúng policy không?**
23. **Feature-scoped service có đơn giản hơn root Store không?**
24. **Rationale có thể được giải thích trong code review bằng hai câu không?**

### 30.1. Ma trận lựa chọn nhanh

| Yêu cầu | Ưu tiên cân nhắc | Tránh nhầm |
| --- | --- | --- |
| Hover, tooltip, panel mở | Local Signal | Không cần global action |
| Search draft một màn hình | FormControl/Signal | Khác applied URL query |
| Filter cần copy link | Router URL | Không chỉ root Store |
| Hai child cùng filter trong feature | Scoped service/SignalStore | Không bắt buộc root NgRx |
| Favorite IDs xuyên nhiều route | NgRx Store/shared owner | Không duplicate writable |
| Favorite count | Selector/computed | Không lưu writable count |
| Form tài khoản đang sửa | Reactive Forms draft | Không reset khi user đang dirty |
| Profile cache toàn app | Store/cache với invalidation | Client không phải authority |
| HTTP GET chỉ một view | Local RxJS/resource | Không cần actions cho mọi keypress |
| Workflow phức tạp xuyên feature | Actions/reducer/effects | Không dùng global loading chung |
| Xóa từng dòng độc lập | Keyed state theo ID | Không khóa mọi dòng |
| Refresh cùng query | Command/event riêng | Không trông chờ Signal set cùng giá trị |

## 31. Bài tập tự luyện

**Bài 1 — Chọn owner.** Một màn hình có modal chọn màu, thanh tìm kiếm, giỏ hàng xuất hiện ở ba route và bộ lọc trong URL. Phân loại từng state và nêu lý do.

**Bài 2 — Hai nguồn sự thật.** Header giữ `favoritesCount = signal(0)` riêng trong khi trang sản phẩm dispatch `FavoritesActions.toggled`. Vì sao header lệch? Sửa bằng selector.

**Bài 3 — Reducer bất biến.** Viết reducer toggle favorite ID trong `readonly string[]`, không mutate snapshot cũ, không tạo ID trùng. Viết test toggle hai lần.

**Bài 4 — Local không dispatch.** Một component có `searchDraft` và `advancedOpen`. Viết test nhập từ khóa/mở panel rồi assert không dispatch action khi hai state chỉ thuộc component.

**Bài 5 — Chia sẻ state.** ProductExplorer và Header dùng cùng feature. Viết test click nút favorite ở Explorer và assert Header count đổi. Vì sao không cần Subject thông báo riêng?

**Bài 6 — Form draft.** Trang chỉnh profile mở với dữ liệu A. Trong lúc user sửa draft B, server push profile C. Vì sao không tự `form.reset(C)`? Đề xuất conflict/merge policy.

**Bài 7 — Router.** Bảng filter `q=rxjs&page=2` cần copy link và Back/Forward. Chọn URL hay chỉ Store? Nếu dùng NgRx router-store, phải tránh vòng đồng bộ nào?

**Bài 8 — Feature service.** Toolbar và table trong dialog cần `isFilterPanelOpen`. Thiết kế service private Signal/public readonly và method `toggle()`, provide tại parent dialog.

**Bài 9 — GET cục bộ.** Search page không chia sẻ kết quả. Thiết kế `FormControl.valueChanges → debounceTime → distinctUntilChanged → switchMap HTTP` với idle/loading/ready/empty/error và lifecycle.

**Bài 10 — Server cache dùng chung.** Nhiều route cùng cần sản phẩm. Liệt kê query key, stale/TTL, invalidation, ownership và tests trước khi đưa dữ liệu vào Store.

**Bài 11 — Effects/concurrency.** Header và Account cùng dispatch `loadRequested`. Vì sao Store không tự chống request trùng? Chọn policy và test.

**Bài 12 — Dữ liệu nhạy cảm.** Có đề xuất đưa password, OTP và raw HTTP errors vào actions để dễ debug. Phân tích rủi ro DevTools/log.

**Bài 13 — SSR.** Vì sao mutable singleton ngoài Angular request scope chứa `currentUser` có thể làm lộ thông tin giữa hai SSR requests?

**Bài 14 — State hay event.** User bấm Refresh hai lần cùng query. Vì sao `querySignal.set(querySignal())` không biểu diễn chắc chắn hai command? Đề xuất hành động riêng.

**Bài 15 — Refactor.** Feature NgRx chứa `tooltipOpen`, `searchDraft`, `selectedProductIds` dùng cho checkout xuyên route, `filteredProductsCount` và `profileData`. Quyết định giữ/di chuyển/dẫn xuất từng field và đề xuất hai test bảo vệ ranh giới.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Modal màu/local Signal; search draft/local; giỏ hàng/NgRx hoặc shared owner xuyên route; filter shareable/Router URL.
2. Header đang ghi count độc lập; dùng `selectFavoriteCount` từ `favoriteIds` duy nhất.
3. `includes`, `filter` và spread array; hai lần toggle trở về rỗng, snapshot trước không bị mutate.
4. Spy `Store.dispatch` sau khi fixture ổn định; nhập từ khóa, mở panel, assert local UI thay đổi nhưng spy không được gọi.
5. Cả hai đọc một Store và selector; action từ Explorer cập nhật Store, Header nhận cùng state.
6. Reset tự động làm mất draft chưa lưu. Cân nhắc cảnh báo conflict, merge theo field, chỉ khởi tạo một lần hoặc hỏi xác nhận.
7. URL làm nguồn cho deep link/history. Nếu có router-store, đặt chiều nguồn rõ để tránh vòng Router↔Store tự kích hoạt liên tục.
8. `private openSource=signal(false)`, `isOpen=openSource.asReadonly()`, `toggle()`; provide parent, child không provide lại.
9. Local RxJS + AsyncPipe hoặc toSignal; `catchError` trong inner, `switchMap` hủy GET cũ, cleanup theo view.
10. Key gồm query/user/page; TTL và mutation invalidation, retry/error, logout reset, test dedup và stale behavior.
11. Hai actions vẫn có thể gây hai HTTP; dùng một owner load, guard cache hoặc operator có chính sách, test số request.
12. Tránh secret trong Store/actions/DevTools; giữ form nhạy cảm ở owner hẹp, log dữ liệu đã lọc và gửi qua API an toàn.
13. Singleton module-level có thể giữ user A khi render cho B. Dùng request-isolated injector/state và không dùng mutable cache user chung.
14. Ghi cùng Signal value không phải event mới bảo đảm qua equality/stabilization. Dùng handler/Subject/action refresh riêng.
15. Tooltip/local; searchDraft/local hoặc URL nếu shareable; checkout selection/shared; filteredCount/selector hoặc computed; profileData/shared cache nếu nhiều consumer. Test local input không dispatch và checkout state còn đúng sau route change.

</details>

## Ghi nhớ

- **Không đưa mọi state vào NgRx Store.** NgRx mạnh khi nhiều consumer cần một nguồn sự thật, lifetime dài hơn một component và các transition cần quy ước chung.
- **Đặt state ở scope nhỏ nhất đáp ứng nhu cầu.** Hover, panel, input draft và validation thường thuộc component hoặc feature.
- **URL thích hợp cho deep link/Back/Forward.** Không tạo hai writable source Router và Store mà thiếu chiều đồng bộ.
- **Dữ liệu dẫn xuất dùng selector/computed**; không lưu thêm một WritableSignal hoặc reducer field cho count/tổng.
- **Form draft khác dữ liệu đã lưu.** Khi server state đổi, không tự xóa những chỉnh sửa đang dở.
- **Server state không tự động là NgRx state.** Cache cần query key, invalidation, error/concurrency và owner; GET cục bộ có thể dùng RxJS/resource.
- **Actions mô tả ý định; reducers thuần/bất biến; Effects xử lý side effect.** Không dispatch mọi ký tự hoặc focus vì đã cài NgRx.
- **Lifecycle là một phần của kiến trúc:** local Signal đi theo component; shared state giữ đúng scope; HTTP cũ hủy bằng switchMap, subscription dọn theo owner.
- **Client không phải authority.** Quyền, giá và giao dịch phải được backend kiểm tra; tránh secret trong logs/actions.
- **Kiểm thử ranh giới:** shared action đến nhiều consumer; local input không dispatch; reducer không mutate; HTTP cleanup và session reset đúng.

Một thiết kế state hiệu quả không được đánh giá bằng việc có bao nhiêu thứ nằm trong Store, mà bằng việc **mỗi dữ liệu chỉ có một nguồn sự thật phù hợp, đủ consumer đọc được, đúng người có quyền cập nhật và tự kết thúc theo vòng đời cần thiết**. Khi ranh giới ấy rõ, Angular Signals, RxJS, NgRx Store và Router có thể kết hợp mà không tạo những bản sao khó đồng bộ hoặc những action thiếu ý nghĩa nghiệp vụ.
