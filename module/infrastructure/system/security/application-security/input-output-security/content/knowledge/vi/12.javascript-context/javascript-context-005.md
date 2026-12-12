# Trusted function với addEventListener

JavaScript trong trình duyệt có thể phản ứng với thao tác của người dùng như nhấn nút, gửi biểu mẫu, nhập dữ liệu hoặc chọn tệp. Cách gắn một hàm xử lý sự kiện ảnh hưởng trực tiếp đến ranh giới giữa mã chương trình và dữ liệu không tin cậy. Nếu ứng dụng tạo mã JavaScript từ chuỗi do người dùng cung cấp, dữ liệu có thể bị diễn giải thành mã lệnh và dẫn đến DOM-based XSS hoặc hành vi ngoài dự kiến.

Một cách thiết kế an toàn là định nghĩa callback trong mã ứng dụng, sau đó đăng ký callback đó bằng `addEventListener`. Trong bài này, **trusted function** nghĩa là hàm xử lý có implementation do ứng dụng kiểm soát và được review; đây là cách mô tả mức tin cậy của mã, không phải một kiểu JavaScript đặc biệt. Trình duyệt không cung cấp kiểu `TrustedFunction` chuẩn. Trusted Types là cơ chế riêng để kiểm soát một số DOM injection sink, không phải cơ chế cấp quyền cho callback.

Điểm quan trọng là: hàm xử lý có thể đáng tin cậy, nhưng dữ liệu mà hàm nhận từ event, DOM, form, URL, storage hoặc API vẫn là dữ liệu cần kiểm tra. `addEventListener` giúp đăng ký hàm mà không biên dịch một chuỗi thành mã; nó không tự xác thực dữ liệu, cấp quyền hoặc ngăn mọi XSS.

## 1. Đăng ký callback thay vì tạo mã từ chuỗi

`addEventListener(type, listener, options)` nhận tên sự kiện và một callback function hoặc object có phương thức `handleEvent`. Trình duyệt gọi callback khi sự kiện phù hợp xảy ra. Hàm được định nghĩa trong source code nên có thể review, kiểm thử, tái sử dụng và quản lý vòng đời.

```ts
const saveButton = document.querySelector<HTMLButtonElement>('#save');

function handleSaveClick(event: MouseEvent): void {
  event.preventDefault();
  saveDraft();
}

if (saveButton) {
  saveButton.addEventListener('click', handleSaveClick);
}
```

Ở đây, `handleSaveClick` là tham chiếu tới function đã được định nghĩa. Khi nhấn nút, browser gọi function đó. Không có chuỗi nào được diễn giải như JavaScript source.

Tránh các cách làm biến dữ liệu thành mã:

```js
// Không an toàn: chuỗi được dùng làm mã handler.
button.setAttribute('onclick', userSuppliedCode);

// Không an toàn: biên dịch chuỗi thành function.
const handler = new Function(userSuppliedCode);

// Không an toàn: string handler được một số API timer diễn giải thành mã.
setTimeout(userSuppliedCode, 1000);
```

Các API này tạo ra đường đi từ dữ liệu sang mã thực thi. Nếu chuỗi có thể bị ảnh hưởng bởi người dùng, nội dung có thể thoát khỏi ý định ban đầu và thực thi trong origin của ứng dụng. Dùng callback được định nghĩa tĩnh và truyền dữ liệu qua tham số hoặc closure.

### 1.1. So sánh các cách gắn sự kiện

| Cách làm | Đặc điểm | Khuyến nghị |
|---|---|---|
| `addEventListener('click', handler)` | Đăng ký tham chiếu tới callback function | Ưu tiên; tách mã xử lý khỏi markup và hỗ trợ nhiều listener |
| `element.onclick = handler` | Gán một callback function vào property | Có thể an toàn nếu giá trị là function đáng tin cậy, nhưng lần gán sau ghi đè handler trước |
| `onclick="..."` trong HTML | Nội dung attribute được xử lý như mã JavaScript inline | Tránh; dễ trộn dữ liệu với mã và khó kiểm soát CSP |
| `setAttribute('onclick', string)` | Tạo inline event handler từ chuỗi | Tránh; không dùng để truyền dữ liệu hoặc mã do người dùng kiểm soát |
| `new Function(string)` hoặc `eval(string)` | Biên dịch/thực thi chuỗi như mã | Không dùng cho dữ liệu đầu vào |

`addEventListener` không làm callback tự động an toàn. Một callback có thể vẫn gọi `eval`, ghép dữ liệu vào `innerHTML`, điều hướng tới URL nguy hiểm hoặc gửi request trái phép. Cần review cả implementation và dữ liệu đi vào các sink bên trong hàm.

## 2. Hàm đáng tin cậy không làm dữ liệu trở nên đáng tin cậy

Callback thường đọc dữ liệu từ `event.target`, thuộc tính `value`, `dataset`, `FormData`, query string, `localStorage` hoặc nội dung do một API trả về. Các nguồn này có thể bị người dùng sửa đổi, giả mạo hoặc bị kiểm soát bởi nội dung không tin cậy trên trang.

Ví dụ, hàm dưới đây được định nghĩa trong mã ứng dụng nhưng vẫn không an toàn:

```js
function showMessage(event) {
  const message = event.target.dataset.message;
  output.innerHTML = message;
}

button.addEventListener('click', showMessage);
```

Giá trị `data-message` có thể đến từ nội dung do người dùng kiểm soát. Việc callback được định nghĩa trong source code không ngăn chuỗi HTML độc hại đi vào `innerHTML`.

Nếu mục tiêu là hiển thị văn bản, dùng `textContent`:

```js
function showMessage(event) {
  const button = event.currentTarget;
  if (!(button instanceof HTMLButtonElement)) return;

  const message = button.dataset.message ?? '';
  output.textContent = message;
}

button.addEventListener('click', showMessage);
```

`textContent` tạo text node thay vì parse chuỗi thành HTML. Nếu sản phẩm chủ động cho phép rich HTML, cần dùng HTML sanitizer có allowlist trước khi đưa kết quả vào HTML fragment sink. Không dùng `innerHTML` chỉ để cập nhật một thông báo hoặc nhãn văn bản.

## 3. Đọc event đúng cách

Một callback nhận event object do trình duyệt cung cấp. Cần hiểu các thuộc tính quan trọng:

- `event.target` là phần tử khởi phát sự kiện; trong event bubbling, nó có thể là phần tử con bên trong control mà listener đang theo dõi.
- `event.currentTarget` là phần tử đã đăng ký listener đang được gọi.
- `event.type` cho biết loại sự kiện.
- `event.defaultPrevented` cho biết hành vi mặc định đã bị ngăn hay chưa.
- `event.isTrusted` cho biết event được browser tạo ra hay được script dispatch; nó không chứng minh người dùng có quyền thực hiện hành động.

Không giả định `event.target` luôn là button hoặc input mong đợi. Kiểm tra kiểu và quan hệ DOM trước khi đọc thuộc tính. Với event delegation, dùng `closest()` có kiểm soát và xác nhận phần tử tìm được thực sự nằm trong container dự kiến.

```ts
const list = document.querySelector<HTMLUListElement>('#actions');

function handleListClick(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;

  const actionButton = event.target.closest<HTMLButtonElement>('button[data-action]');
  if (!actionButton || !list?.contains(actionButton)) return;

  const action = actionButton.dataset.action;
  if (action !== 'open' && action !== 'archive') return;

  runAllowedAction(action);
}

list?.addEventListener('click', handleListClick);
```

Đoạn code chỉ chấp nhận hai action do ứng dụng định nghĩa. Không dùng `data-action` làm tên hàm tùy ý, tên method trên object toàn cục hoặc đoạn mã cần thực thi. Ánh xạ giá trị đã kiểm tra sang các hàm cố định:

```ts
const actions = {
  open: () => openSelectedItem(),
  archive: () => archiveSelectedItem()
} as const;

function runAllowedAction(action: keyof typeof actions): void {
  actions[action]();
}
```

Với các hành động nhạy cảm, server vẫn phải xác thực danh tính, kiểm tra quyền trên tài nguyên và xác minh trạng thái hiện tại. Việc một click event xảy ra hoặc một action xuất hiện trong `dataset` không phải bằng chứng phân quyền.

## 4. Dùng closure để truyền dữ liệu an toàn

Khi cần gắn một callback với một giá trị, có thể dùng closure. Closure giữ tham chiếu tới dữ liệu trong phạm vi lexical mà không cần tạo source code mới.

```ts
function createRemoveHandler(itemId: string): EventListener {
  return function handleRemove(event: Event): void {
    event.preventDefault();
    requestRemove(itemId);
  };
}

const removeHandler = createRemoveHandler(validatedItemId);
removeButton.addEventListener('click', removeHandler);
```

`validatedItemId` vẫn cần được kiểm tra định dạng và quyền truy cập. Closure chỉ truyền giá trị như dữ liệu; nó không biến giá trị đó thành trusted input. Server phải xác minh người dùng được phép xóa đúng item đó.

Tránh dựng function bằng cách nối chuỗi:

```js
// Không dùng cách này.
const handler = new Function('id', `deleteItem('${userInput}')`);
```

Nếu cần chọn hành vi, dùng một tập callback cố định hoặc một map action có allowlist. Không tạo tên function, property path hoặc biểu thức từ chuỗi do người dùng cung cấp.

## 5. Xử lý form trong callback

Form input là dữ liệu không tin cậy ngay cả khi callback được viết bởi ứng dụng. Kiểm tra kiểu, sự hiện diện, độ dài và miền giá trị ở client có thể cải thiện trải nghiệm, nhưng server phải lặp lại validation vì request có thể được gửi trực tiếp mà không qua giao diện.

```ts
const form = document.querySelector<HTMLFormElement>('#profile-form');
const status = document.querySelector<HTMLElement>('#status');

async function handleProfileSubmit(event: SubmitEvent): Promise<void> {
  event.preventDefault();
  if (!form || !status) return;

  const formData = new FormData(form);
  const rawName = formData.get('displayName');
  if (typeof rawName !== 'string') {
    status.textContent = 'Tên hiển thị không hợp lệ.';
    return;
  }

  const displayName = rawName.trim();
  if (displayName.length === 0 || displayName.length > 80) {
    status.textContent = 'Tên hiển thị phải có từ 1 đến 80 ký tự.';
    return;
  }

  try {
    const response = await fetch('/api/profile', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ displayName })
    });

    if (!response.ok) {
      status.textContent = 'Không thể cập nhật hồ sơ.';
      return;
    }

    status.textContent = 'Đã cập nhật hồ sơ.';
  } catch {
    status.textContent = 'Không thể kết nối máy chủ.';
  }
}

form?.addEventListener('submit', handleProfileSubmit);
```

Ví dụ dùng `FormData` để lấy dữ liệu, kiểm tra kiểu và giới hạn, rồi serialize bằng `JSON.stringify`. Nội dung trạng thái được gán bằng `textContent`, không phản chiếu HTML từ input hoặc response. API `/api/profile` phải tự xác thực, phân quyền, validate schema và áp dụng chính sách CSRF/session phù hợp với kiến trúc xác thực của ứng dụng. Validation ở trình duyệt không phải hàng rào bảo mật của server.

Không đưa thông báo lỗi nguyên văn từ server vào `innerHTML`. Nếu cần hiển thị nội dung server trả về, kiểm tra schema response và dùng text sink; nếu nội dung thực sự là rich HTML, áp dụng sanitizer đúng chính sách.

## 6. Event delegation và kiểm tra phần tử đích

Event delegation đăng ký một listener trên container để xử lý sự kiện từ nhiều phần tử con. Cách này hữu ích khi danh sách được tạo động, nhưng callback phải xác minh phần tử phát sinh sự kiện và action hợp lệ.

```ts
const menu = document.querySelector<HTMLElement>('#menu');

function handleMenuClick(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;

  const item = event.target.closest<HTMLElement>('[data-command]');
  if (!item || !menu?.contains(item)) return;

  const command = item.dataset.command;
  switch (command) {
    case 'refresh':
      refreshView();
      break;
    case 'help':
      showHelp();
      break;
    default:
      // Từ chối command không nằm trong allowlist.
      return;
  }
}

menu?.addEventListener('click', handleMenuClick);
```

Không dùng selector hoặc tên command tùy ý từ dữ liệu người dùng để tìm và gọi API nội bộ. Nếu phần tử có thể được chèn bởi nội dung không tin cậy, chỉ dựa vào `data-command` là chưa đủ; phải giới hạn vùng DOM, action được phép và quyền thực hiện ở server.

Với component dùng Shadow DOM, `event.target` có thể bị retarget theo ranh giới shadow tree. Nếu cần xem đường đi sự kiện, `composedPath()` có thể hữu ích, nhưng chỉ dùng các node trong phạm vi component dự kiến và không xem node trong path là bằng chứng tin cậy. Không để nội dung không tin cậy tạo ra các control có thể kích hoạt hành động đặc quyền.

## 7. Vòng đời listener và options

Listener cần được quản lý để tránh đăng ký trùng, giữ tham chiếu không cần thiết hoặc tiếp tục chạy sau khi component đã bị tháo khỏi DOM.

```ts
const controller = new AbortController();

function handleRefresh(): void {
  refreshView();
}

refreshButton.addEventListener('click', handleRefresh, {
  signal: controller.signal
});

// Khi component bị hủy hoặc không còn cần listener:
controller.abort();
```

`AbortSignal` cho phép hủy listener mà không phải giữ và truyền lại callback ở nhiều nơi. Cách khác là gọi `removeEventListener` với cùng loại sự kiện, cùng function reference và giá trị `capture` tương ứng. Tạo một arrow function mới khi remove sẽ không gỡ listener cũ vì hai function là hai object khác nhau.

Một số option thường dùng:

- `once: true`: listener tự gỡ sau lần gọi đầu tiên. Hữu ích cho thao tác một lần, nhưng không phải cơ chế chống lặp request ở server.
- `passive: true`: thông báo listener không gọi `preventDefault()` cho sự kiện tương ứng; thường hữu ích với scroll/touch để cải thiện hiệu năng.
- `capture: true`: đăng ký ở capture phase thay vì bubble phase. Cần hiểu thứ tự propagation và không dựa vào thứ tự listener như một ranh giới phân quyền.
- `signal`: gỡ listener khi AbortSignal bị abort.

Không dùng `once` hoặc disable button như biện pháp bảo vệ giao dịch. Người dùng hoặc script vẫn có thể gửi request khác; server cần idempotency, kiểm tra trạng thái và xử lý đồng thời nếu nghiệp vụ yêu cầu.

## 8. `event.isTrusted` không phải cơ chế xác thực

`event.isTrusted` phân biệt event được user agent tạo ra với event được script dispatch bằng API như `dispatchEvent`. Có thể dùng nó cho một số quyết định giao diện hoặc phân tích hành vi, nhưng không dùng làm bằng chứng người dùng đã đăng nhập, có quyền hoặc đã thực hiện một hành động có chủ đích.

Một event có `isTrusted === true` vẫn có thể được kích hoạt trong một trang mà người dùng đã bị lừa tương tác, hoặc đến từ thao tác không chứng minh quyền đối với tài nguyên. Ngược lại, test tự động và một số tích hợp hợp lệ tạo synthetic event có `isTrusted === false`. Không chặn hoặc cho phép hành động bảo mật chỉ dựa vào cờ này.

Quyền phải được xác định từ phiên/token đã xác minh và chính sách phía máy chủ. Với thao tác thay đổi dữ liệu, server cần kiểm tra quyền trên tài nguyên cụ thể, chống CSRF nếu dùng cookie authentication và áp dụng kiểm soát trạng thái/transaction phù hợp.

## 9. Quan hệ với Trusted Types và các DOM sink

Trusted Types là một cơ chế của trình duyệt giúp kiểm soát việc truyền chuỗi vào một số sink có rủi ro như `innerHTML`, `outerHTML`, `document.write`, hoặc một số sink script/URL tùy loại. Những type phổ biến gồm `TrustedHTML`, `TrustedScript` và `TrustedScriptURL`. Chúng không tạo ra một type `TrustedFunction` cho callback `addEventListener`.

Ví dụ, policy Trusted Types có thể gọi sanitizer để tạo `TrustedHTML`, rồi ứng dụng dùng giá trị đó ở HTML sink. Điều này giúp kiểm soát đường đi dữ liệu vào sink, nhưng callback đăng ký bằng `addEventListener` vẫn cần an toàn và dữ liệu vẫn cần validation/authorization.

```js
const htmlPolicy = trustedTypes.createPolicy('app-rich-text', {
  createHTML(input) {
    return DOMPurify.sanitize(input, richTextPolicy);
  }
});

function renderRichText(untrustedHtml) {
  const safeHtml = htmlPolicy.createHTML(untrustedHtml);
  richTextContainer.innerHTML = safeHtml;
}

renderButton.addEventListener('click', () => {
  renderRichText(loadUntrustedArticleBody());
});
```

Đây là ví dụ khái niệm: cần triển khai CSP `require-trusted-types-for 'script'` và policy phù hợp với browser hỗ trợ; phải bảo vệ việc tạo policy, tránh cấp quyền tạo policy tùy ý và dùng sanitizer được duy trì. Trusted Types không thay thế sanitizer, và không làm dữ liệu đầu vào thành đáng tin cậy cho mọi ngữ cảnh.

## 10. Những lỗi thường gặp và cách kiểm thử

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Tạo handler từ chuỗi input | JavaScript injection/XSS | Dùng callback function được định nghĩa trong mã ứng dụng |
| Gắn `onclick` bằng chuỗi hoặc inline handler | Trộn dữ liệu với mã, khó kiểm soát CSP | Dùng `addEventListener` với function reference |
| Callback ghi dữ liệu vào `innerHTML` | DOM-based XSS | Dùng `textContent` hoặc sanitizer cho rich HTML |
| Tin `event.target` có kiểu/giá trị mong đợi | Type confusion hoặc xử lý nhầm phần tử | Kiểm tra kiểu, `currentTarget`, containment và allowlist |
| Gọi method theo tên lấy từ `dataset` | Kích hoạt hành động ngoài dự kiến | Map action sang callback cố định |
| Dùng `isTrusted` để quyết định quyền | Bypass authorization hoặc lỗi tích hợp | Xác thực và phân quyền ở server |
| Đăng ký listener lặp và không gỡ | Hành động bị gọi nhiều lần, rò rỉ tài nguyên | Quản lý lifecycle bằng AbortController hoặc removeEventListener |
| Chỉ validate ở client | Request giả mạo bỏ qua kiểm tra | Validate schema và quyền ở server |

Kiểm thử callback và event flow nên bao gồm:

1. Listener chỉ gọi các callback nằm trong mã ứng dụng; không có đường thực thi chuỗi từ input.
2. Giá trị có ký tự HTML/script hiển thị như văn bản khi dùng text sink.
3. Event target là phần tử con, phần tử ngoài container, null hoặc node khác loại được xử lý an toàn.
4. `data-action` lạ, rỗng hoặc bị sửa trong DOM không kích hoạt hành động không được phép.
5. Synthetic event và event từ browser không làm thay đổi quyết định xác thực/phân quyền.
6. Listener được đăng ký một lần, gỡ đúng lúc và không gây hành động trùng sau khi component mount/unmount.
7. Form có dữ liệu thiếu, sai kiểu, quá dài, chứa ký tự điều khiển và payload trực tiếp tới API vẫn bị server validation xử lý đúng.
8. Response lỗi không được phản chiếu vào HTML sink; dữ liệu response được kiểm tra schema và hiển thị an toàn.
9. Thao tác nhạy cảm vẫn bị server từ chối nếu session thiếu, CSRF không hợp lệ hoặc người dùng không có quyền trên tài nguyên.

## 11. Checklist triển khai

- [ ] Callback được định nghĩa trong mã ứng dụng và đăng ký bằng function reference.
- [ ] Không tạo handler bằng `eval`, `new Function`, string timer hoặc inline event handler từ dữ liệu.
- [ ] Dữ liệu lấy từ event, DOM, form, URL, storage và API vẫn được coi là không tin cậy.
- [ ] Dùng `textContent` cho văn bản; chỉ dùng HTML sink với kết quả sanitizer phù hợp.
- [ ] Kiểm tra `event.target`, `currentTarget`, containment và action theo allowlist.
- [ ] Không dùng `event.isTrusted` làm xác thực hoặc phân quyền.
- [ ] Closure chỉ truyền dữ liệu; mọi ID và hành động vẫn phải được validate và authorize.
- [ ] Listener có vòng đời rõ ràng; dùng `AbortSignal`, `once` và `removeEventListener` đúng mục đích.
- [ ] Server xác thực, phân quyền, validate request và bảo vệ CSRF/idempotency theo kiến trúc.
- [ ] Trusted Types chỉ được xem là kiểm soát sink; policy tạo TrustedHTML phải dựa trên sanitizer đáng tin cậy.
- [ ] Có kiểm thử XSS, synthetic events, action giả mạo, lifecycle và request trực tiếp tới API.

`addEventListener` với callback được định nghĩa trong ứng dụng giúp tách mã thực thi khỏi dữ liệu và tránh tạo event handler từ chuỗi. Tuy nhiên, callback đáng tin cậy không làm dữ liệu mà nó đọc trở nên đáng tin cậy. Hãy kiểm tra event và dữ liệu, dùng DOM sink an toàn, giới hạn hành động theo allowlist và để server quyết định danh tính, quyền truy cập cùng tính hợp lệ của thao tác.
