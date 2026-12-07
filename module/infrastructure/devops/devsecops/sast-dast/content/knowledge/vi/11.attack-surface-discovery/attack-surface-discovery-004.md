# Xác định route SPA, biểu mẫu, nút thao tác và nội dung tải động

## Mục tiêu bài học

Một website hiện đại có thể chỉ trả về một trang HTML ban đầu nhưng hiển thị hàng chục màn hình khác nhau sau khi JavaScript tải và chạy. Người dùng chuyển giữa các màn hình bằng **client-side routing**, mở biểu mẫu trong modal, nhấn nút làm phát sinh yêu cầu API, cuộn trang để tải thêm kết quả hoặc đăng nhập để thấy chức năng mới. Nếu chỉ lấy danh sách thẻ liên kết trong HTML đầu tiên, người kiểm thử sẽ bỏ sót nhiều **điểm đầu vào và thao tác** có ý nghĩa bảo mật.

Trong module **DEVSECOPS_SAST_DAST**, người học cần phân biệt **SAST** (phân tích mã và cấu trúc chương trình) với **DAST** (kiểm tra ứng dụng đang chạy), biết xác minh phát hiện và đưa các phép kiểm tra vào CI/CD bằng công cụ như **Semgrep**, **CodeQL** và **ZAP**. Bài này thuộc chương **Khám phá bề mặt**: tập trung vào cách **lập bản đồ route SPA, biểu mẫu, nút thao tác và nội dung tải động** trước khi lựa chọn phép kiểm bảo mật. Đây là giai đoạn khám phá có kiểm soát, **không phải giấy phép tự ý quét hoặc gửi payload vào hệ thống bất kỳ**.

Sau bài học, bạn có thể:

1. Phân biệt **route hiển thị ở frontend**, **endpoint backend** và **hành động chỉ thay đổi trạng thái giao diện**.
2. Tìm các đường đi chưa xuất hiện trong HTML ban đầu: route động, nested routes, tab, modal, lazy-loaded view và nội dung sau xác thực.
3. Ghi nhận biểu mẫu, nút thao tác, request API, điều kiện trạng thái và khả năng gây tác dụng phụ.
4. Dùng kiểm tra thủ công bằng trình duyệt, phân tích nguồn với SAST và chức năng khám phá của ZAP một cách an toàn, đối chiếu các nguồn bằng chứng.
5. Đánh giá **độ bao phủ khám phá**, phát hiện điểm mù và chuyển bản đồ bề mặt thành phạm vi kiểm thử SAST/DAST phù hợp.

> **Nguyên tắc an toàn:** chỉ thực hành trên ứng dụng, tài khoản và môi trường đã được ủy quyền. Ưu tiên staging cô lập, dữ liệu tổng hợp, tài khoản thử có quyền hạn xác định, giới hạn lưu lượng và kế hoạch hoàn nguyên. Các URL, người dùng và mã dưới đây là giả định.

## 1. Bề mặt tấn công của SPA không tương đương danh sách URL

**SPA (Single-Page Application)** thường dùng một HTML shell và JavaScript để điều khiển việc chuyển màn hình. URL vẫn có thể thay đổi, nhưng trình duyệt không nhất thiết tải lại toàn bộ tài liệu. Cùng một URL có thể hiển thị nội dung khác nhau theo vai trò, dữ liệu, trạng thái xác thực, feature flag hoặc thao tác trước đó.

### 1.1. Bốn lớp cần lập bản đồ

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Route điều hướng** | Người dùng truy cập màn hình nào và theo đường nào? | `/orders`, `/orders/:orderId`, `/settings/profile` |
| **Thành phần giao diện** | Có biểu mẫu, nút, menu, tab, modal, bộ lọc, vùng tải thêm nào? | Nút “Xuất báo cáo”, biểu mẫu “Đổi email” |
| **Tương tác ứng dụng** | Hành động gửi request nào, dùng method, input và quyền gì? | `POST /api/profile/email-change` sau submit |
| **Dịch vụ và dữ liệu phụ thuộc** | Nội dung đến từ API, GraphQL, WebSocket, storage hay cache? | `GET /api/orders?page=2`, subscription trạng thái đơn |

Một nút có thể **không làm phát sinh HTTP request** mà chỉ mở modal. Một route `/orders/42` có thể gọi nhiều endpoint. Một endpoint có thể được sử dụng bởi nhiều nút hoặc chạy ngầm qua polling. Không gộp ba khái niệm **URL màn hình, hành động UI và API endpoint** vào một danh sách không phân loại.

### 1.2. Vì sao quét HTML tĩnh thường thiếu?

Ví dụ phản hồi đầu tiên:

~~~html
<!doctype html>
<html lang="vi">
  <head><title>Orders SPA</title></head>
  <body>
    <div id="root"></div>
    <script type="module" src="/assets/app.js"></script>
  </body>
</html>
~~~

Tài liệu này **không chứa** các màn hình, biểu mẫu hoặc nút được render sau đó. Trình thu thập chỉ đọc thẻ `<a>` trong HTML đầu tiên có thể không thấy route `/orders`, menu chỉ hiện sau đăng nhập hay modal đổi địa chỉ. Ngược lại, một browser crawler có JavaScript vẫn có giới hạn nếu không có quyền, dữ liệu, thời gian chờ hoặc sự kiện phù hợp.

**Mục tiêu đúng:** xây một **bản đồ các màn hình, trạng thái và hành động đã quan sát**, kèm phần chưa thể quan sát; không tuyên bố bao phủ toàn bộ chỉ vì crawler chạy xong.

### 1.3. Mô hình đồ thị trạng thái

~~~mermaid
flowchart TD
    A["Màn hình đăng nhập"] -->|Tài khoản test hợp lệ| B["Danh sách đơn hàng"]
    B -->|Chọn đơn| C["Chi tiết /orders/:id"]
    B -->|Bộ lọc| D["Danh sách đã lọc"]
    D -->|Cuộn/tải thêm| E["Trang dữ liệu tiếp theo"]
    C -->|Mở nút Sửa| F["Modal cập nhật"]
    F -->|Submit test có kiểm soát| G["API cập nhật dữ liệu"]
    B -->|Đổi vai trò test| H["Menu quản trị nếu có quyền"]
    H -->|Mở báo cáo| I["Màn hình báo cáo lazy-loaded"]
~~~

Đồ thị trên minh họa các **state transitions**. Đối với kiểm thử bảo mật, cạnh “submit” quan trọng không kém node “màn hình”: một thao tác có thể đổi trạng thái server, kích hoạt workflow hoặc gửi dữ liệu ra hệ thống khác.

## 2. Phân biệt route SPA, URL trình duyệt và endpoint API

### 2.1. Route phía trình duyệt

Các framework như React Router, Angular Router hoặc Vue Router thường mô tả cấu trúc điều hướng ngay trong frontend. Ví dụ React Router (mã rút gọn để giải thích):

~~~jsx
import { BrowserRouter, Routes, Route } from "react-router-dom";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/orders" element={<OrderListPage />} />
        <Route path="/orders/:orderId" element={<OrderDetailPage />} />
        <Route path="/settings/profile" element={<ProfilePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}
~~~

Phân tích tĩnh cấu hình route có thể gợi ý bốn màn hình cụ thể và một wildcard. Nhưng cần phân biệt:

- `/orders/:orderId` là **route parameter**, không phải endpoint backend. Đừng tạo hàng nghìn ID tùy ý để “thử” nếu không có phạm vi cho phép.
- Wildcard `*` thường là fallback “không tìm thấy”, **không có nghĩa mọi path đều là màn hình chức năng**.
- Router có thể khai báo **nested routes**, redirect, route guards hoặc lazy import từ các file khác.
- Một route chỉ hiển thị khi có **feature flag** hoặc quyền nhất định; code tồn tại **không chứng minh route deploy đang bật**.
- Với **HashRouter**, phần sau `#` định vị route ở frontend; backend thường không nhận fragment trong HTTP request.

Ví dụ URL: `https://staging.example.test/#/orders/42` có thể khiến ứng dụng mở một màn hình client-side nhưng backend nhận HTTP request tới `/`, không phải `/#/orders/42`. Trong khi đó, `https://staging.example.test/orders/42` có thể được xử lý bởi server fallback để trả SPA shell. Không nhầm các cơ chế này.

### 2.2. Endpoint backend là bề mặt khác

Màn hình `/orders/42` có thể gửi:

~~~http
GET /api/orders/42 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_REDACTED>
Accept: application/json
~~~

`GET /api/orders/42` là **endpoint API**; truy cập màn hình SPA không tự động chứng minh endpoint đã kiểm soát phân quyền object-level. Thậm chí nút “Xem chi tiết” có thể chỉ hiển thị sau một kiểm tra frontend nhưng API vẫn cần **kiểm soát quyền ở server**.

| Đối tượng | Nơi nhận biết | Kiểm tra chính |
| --- | --- | --- |
| Route SPA | Router config, `window.location`, lịch sử điều hướng | Đã điều hướng và render trong trạng thái nào? |
| Endpoint HTTP | Network/Proxy, OpenAPI, backend route config | Method, path, authn/authz, parameters, response |
| Resource tĩnh | Script, CSS, ảnh, file tải | Asset có đúng phạm vi và có tiết lộ dữ liệu không? |
| WebSocket/stream | Network WebSocket/EventStream, client code | Kết nối, topic/message type, quyền và trạng thái |
| Browser storage | Local/session storage, IndexedDB, cache | Có lưu dữ liệu nhạy cảm; ai có thể truy cập? |

### 2.3. Tham số route và query parameter

Phân biệt rõ các biến:

~~~text
/orders/42?view=detail&tab=history
        |           |
        |           +-- query parameters
        +-------------- path parameter
~~~

Trong SPA, `tab=history` có thể chỉ đổi giao diện hoặc phát sinh request lịch sử giao dịch. `orderId=42` có thể là key để lấy dữ liệu theo object; cần kiểm soát quyền **theo từng object** tại server. Không suy ra an toàn vì ID không xuất hiện ở thanh địa chỉ hoặc vì nút đã bị ẩn.

Các giá trị query khác như `page`, `sort`, `filter`, `lang`, `redirect` có thể ảnh hưởng trực tiếp tới request, template hoặc điều hướng. Khi lập bản đồ, ghi **tên tham số và vai trò**, không lưu PII hay session token thật vào tài liệu.

## 3. Cách tìm route theo nhiều nguồn bằng chứng

Không có một nguồn duy nhất phản ánh hoàn toàn bề mặt của SPA. Nên **kết hợp thông tin tĩnh và hành vi đã quan sát**.

### 3.1. Các nguồn quan sát

| Nguồn | Có thể phát hiện | Giới hạn |
| --- | --- | --- |
| **Cấu hình router trong source** | Route tĩnh, route động, lazy import, redirect, guard | Không chứng minh route có được bật và có thể truy cập ở bản deploy |
| **Mã frontend khác** | `navigate()`, `router.push()`, handler, form submit, fetch/Axios | Luồng gián tiếp qua thư viện hoặc runtime có thể khó tìm |
| **Browser navigation** | Màn hình thực tế dưới một vai trò và trạng thái | Chỉ thấy các thao tác đã thực hiện |
| **Network panel / proxy** | API, method, URL, payload shape, response status | Không thấy API chưa được gọi; request có thể gây tác dụng phụ |
| **OpenAPI/GraphQL schema được phép đọc** | Endpoint/operation, trường input và schema | Có thể sai phiên bản, ghi dư endpoint hoặc thiếu API private |
| **Backend route mapping** | HTTP handlers và method được khai báo | Không thể hiện đầy đủ UI route hoặc quyền runtime |
| **ZAP với browser/AJAX crawling khi được phép** | Trang, liên kết, tương tác JavaScript và một số request phát sinh | Phụ thuộc phiên bản add-on, auth, state, selector và giới hạn crawl |
| **Bộ kiểm thử giao diện/e2e hiện có** | Luồng nghiệp vụ và trạng thái người dùng đã tự động hóa | Coverage chỉ bằng các test được duy trì |

Trong SAST, **Semgrep** có thể tìm các cấu trúc điều hướng, submit handler hoặc lời gọi API theo cú pháp; **CodeQL** có thể phân tích các mối quan hệ dữ liệu hoặc code path trong phạm vi ngôn ngữ/model hỗ trợ. Tuy nhiên, **route discovery** không đồng nghĩa “cứ chạy Semgrep/CodeQL là có danh sách endpoint chính xác”: phải đối chiếu với mã backend và hoạt động runtime.

### 3.2. Phân loại mức tin cậy của từng đường

Đề xuất bốn trạng thái:

- **DECLARED:** được khai báo trong source/router/schema, chưa quan sát khi chạy.
- **OBSERVED:** đã nhìn thấy màn hình hoặc request trong phiên kiểm thử có kiểm soát.
- **VERIFIED:** đã xác nhận route/action thuộc đúng build, có precondition, quyền và kết quả phù hợp; không mặc nhiên là “an toàn bảo mật”.
- **UNREACHABLE / NOT_TESTED:** chưa thể truy cập hoặc chưa thử do thiếu quyền, feature flag, dữ liệu hoặc ngoài phạm vi.

Một route **DECLARED** không tự thành **OBSERVED** khi ứng dụng deploy. Một endpoint có HTTP 403 vẫn là **đã được quan sát** nhưng **không chứng minh chức năng phía sau đã được kiểm thử**. Lưu trạng thái theo ngữ cảnh vai trò, không gắn một nhãn chung cho cả hệ thống.

## 4. Phát hiện biểu mẫu: HTML form và form do JavaScript điều khiển

Biểu mẫu là điểm nhập dữ liệu rõ ràng: đăng nhập, tìm kiếm, đổi email, tạo đơn, tải file, nhập mã xác minh, gửi phản hồi... Nhưng không phải biểu mẫu nào cũng có thẻ `<form>`.

### 4.1. Form HTML truyền thống

~~~html
<form method="post" action="/api/account/email-change">
  <label>
    Email mới
    <input type="email" name="email" required>
  </label>
  <button type="submit">Gửi yêu cầu</button>
</form>
~~~

Khi lập bản đồ, ghi:

1. Màn hình và điều kiện hiển thị form.
2. `method`, `action` (nếu có), mã hóa nội dung, yêu cầu xác thực.
3. Tên trường, kiểu input, giá trị mặc định, trường hidden, upload, select và validation.
4. Tác động khi submit và dữ liệu có thể được gửi ra API/backend.
5. Cơ chế chống gửi lặp, CSRF nếu dựa trên cookie và môi trường/cấu hình có liên quan.

**Client-side validation không phải kiểm tra an ninh ở server.** Các thuộc tính như `required`, `maxLength` hoặc một bước xác nhận bằng modal giúp UX, nhưng server vẫn phải xác minh dữ liệu và quyền theo chính sách.

### 4.2. React controlled form không có action HTML

~~~jsx
import { useState } from "react";

function ProfileForm() {
  const [displayName, setDisplayName] = useState("");

  async function saveProfile(event) {
    event.preventDefault();
    await fetch("/api/profile", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ displayName })
    });
  }

  return (
    <form onSubmit={saveProfile}>
      <label>
        Tên hiển thị
        <input value={displayName}
               onChange={(e) => setDisplayName(e.target.value)} />
      </label>
      <button type="submit">Lưu</button>
    </form>
  );
}
~~~

Ở đây `form.action` có thể không phản ánh endpoint thật; **JavaScript handler** gửi `PATCH /api/profile`. Khi chỉ đọc DOM có thể thấy form và input, nhưng **không biết endpoint/method** nếu không quan sát handler hoặc request.

Các form còn có thể dùng **Formik/React Hook Form**, event delegation, client SDK, GraphQL mutation hoặc WebSocket. Bất kể thư viện, cần lần theo **từ input → event → request/service → hành vi server**.

### 4.3. Form xuất hiện trong modal và theo vai trò

Ví dụ một nút “Sửa địa chỉ” chỉ xuất hiện sau khi người dùng mở chi tiết đơn và có quyền sửa. Form có thể **chưa tồn tại trong DOM** ở thời điểm load ban đầu. Một crawler chỉ lấy input ở trang đầu có thể bỏ sót.

Đối với mỗi biểu mẫu, ghi:

| Thuộc tính | Ví dụ minh họa |
| --- | --- |
| Route / UI state | `/orders/:id` → tab “Giao hàng” → modal “Sửa địa chỉ” |
| Vai trò | Tài khoản khách hàng sở hữu đơn |
| Trigger | Nút “Sửa” sau khi dữ liệu đơn tải xong |
| Trường | `street`, `city`, `postalCode` |
| Request | `PATCH /api/orders/:id/shipping-address` |
| Điều kiện | Đơn chưa khóa, tài khoản test có quyền |
| Tác dụng phụ | Thay đổi dữ liệu trong database, có thể gửi sự kiện |
| Trạng thái kiểm tra | Chỉ quan sát request trong môi trường thử |
| Phạm vi bảo mật | Authz theo object, validation, xử lý lỗi, CSRF tùy cơ chế xác thực |

Nếu không có quyền thực hiện update, **không cố gửi request** chỉ để hoàn thành một dòng checklist; ghi `NOT_EXECUTED` và đề xuất bài test có phê duyệt.

### 4.4. Input không nằm trong thẻ form

Các trường tìm kiếm, bộ lọc bảng, ô soạn thảo rich text hoặc drag-and-drop upload có thể tự gửi request trên `onChange`/`onBlur` hoặc sau debounce:

~~~text
Người dùng gõ trong ô tìm kiếm
    -> onChange / debounce
    -> GET /api/items?q=...
    -> render kết quả
    -> click gợi ý
    -> GET /api/items/:id
~~~

Đối với bề mặt tấn công, đây vẫn là **điểm nhập dữ liệu**. Không giới hạn khám phá vào thẻ `<form>` hoặc nút `type="submit"`.

## 5. Nút thao tác, menu, tab và các hành vi có tác dụng phụ

Một ứng dụng SPA có thể dùng rất nhiều nút với cùng chữ “Lưu”, “Xem”, “Tiếp tục”. Tên nút **không đủ** để biết hành vi hoặc mức rủi ro. Phải ghi **hành động thực tế và các tiền điều kiện**.

### 5.1. Phân loại nút theo tác động

| Loại | Hành vi điển hình | Nguyên tắc khám phá |
| --- | --- | --- |
| **Điều hướng** | Mở route, tab, modal | Thường có thể quan sát an toàn sau khi xác minh phạm vi |
| **Đọc dữ liệu** | Lọc, tìm kiếm, tải trang tiếp | Ghi request và tham số; vẫn giới hạn lưu lượng |
| **Thay đổi dữ liệu** | Tạo/sửa/xóa bản ghi | Chỉ submit trên fixture được phép và có hoàn nguyên |
| **Hành động nhạy cảm** | Đổi quyền, đổi mật khẩu, gửi thanh toán | Cần kịch bản/ủy quyền rõ; không tự chạy trong discovery |
| **Kích hoạt workflow ngoài** | Gửi email/SMS/webhook, xuất file lớn | Xem tác dụng phụ và đích nhận trước khi tương tác |
| **Tải lên/tải xuống** | Upload attachment, export report | Chỉ dùng file/dữ liệu giả; theo dõi nội dung và quyền |
| **Tương tác thời gian thực** | Join room, subscribe, start/stop job | Xem WebSocket/SSE, tài nguyên và trạng thái dài hạn |

**Không mặc nhiên cho rằng GET là an toàn hoặc không có tác dụng phụ**: thiết kế ứng dụng có thể sai hoặc một URL dẫn tới workflow thay đổi trạng thái. Trước khi để crawler mở hàng loạt URL hoặc nút, cần xác định các đích nguy hiểm và cấu hình loại trừ.

### 5.2. Ví dụ một nút không có href

~~~jsx
function ReportExportButton({ reportId }) {
  async function exportReport() {
    const response = await fetch("/api/reports/" + reportId + "/export", {
      method: "POST"
    });
    if (!response.ok) throw new Error("Export request failed");
  }

  return <button onClick={exportReport}>Xuất báo cáo</button>;
}
~~~

Không có thẻ liên kết và không có form submit. Tuy vậy, bề mặt là `POST /api/reports/:id/export`, có thể tạo job hoặc file chứa dữ liệu nhạy cảm. Khi chưa biết backend tạo job lớn hay gửi email, **không nhấn nút trong môi trường dùng chung**. Có thể ghi **DECLARED** từ mã, sau đó phối hợp với owner để xác minh trong staging.

### 5.3. Tìm event handler theo ngữ nghĩa

Khi phân tích mã frontend hoặc DOM:

- Tìm `onClick`, `onSubmit`, `onChange`, `onBlur`, các directive tương đương của framework.
- Tìm `fetch`, Axios/HTTP client, GraphQL client, SDK nội bộ, `send` WebSocket, navigation API.
- Theo biến đầu vào từ route parameter, input, store (Redux/Pinia/NgRx), cookie hoặc query string.
- Ghi precondition: đã login, cần role, feature flag, dữ liệu có sẵn, bước wizard trước đó.
- Xem hành vi bất đồng bộ: optimistic UI, retry, queue, debounce, polling; một click có thể phát nhiều request.

Không nên gắn “mỗi handler = một endpoint”: nhiều handler chỉ thay đổi local state, còn một handler có thể gọi nhiều backend APIs. Quan sát **quan hệ nhiều–nhiều** giữa UI action và request.

### 5.4. Route guard và nút bị ẩn không phải kiểm soát truy cập

Một SPA có thể ẩn nút “Xóa tài khoản” khi người dùng không có vai trò quản trị. Điều này giảm bề mặt hiển thị, nhưng **server vẫn phải kiểm tra quyền** ở endpoint tương ứng. Trong bản đồ:

- Ghi menu/route chỉ xuất hiện dưới vai trò nào.
- Ghi endpoint đã quan sát/khai báo.
- Ghi giả thuyết cần kiểm thử authn/authz ở server theo phạm vi.
- Không chủ động gọi endpoint vượt quyền khi chưa có kịch bản kiểm thử được duyệt.

SAST có thể giúp tìm nơi backend thiếu annotation/check quyền theo mẫu đã thiết kế; DAST/kiểm thử tích hợp có thể xác minh hành vi theo vai trò trong môi trường cho phép. Hai cách bổ sung cho nhau, không thay thế nhau.

## 6. Nội dung tải động: vì sao dễ mất dấu?

Các thành phần tải động có thể xuất hiện sau tương tác, thời gian trễ hoặc event server. Việc “đã mở route” chưa có nghĩa đã khám phá hết dữ liệu, liên kết và thao tác trên route đó.

### 6.1. Những cơ chế thường gặp

| Cơ chế | Biểu hiện UI | Điểm cần ghi nhận |
| --- | --- | --- |
| **Lazy-loaded route/component** | JS chunk tải khi mở menu lần đầu | Route và asset có thực sự được load trên build hiện tại? |
| **Infinite scroll / pagination** | Cuộn mới có thêm bản ghi | Tham số `page`/`cursor`/`limit`, giới hạn số lần thử |
| **Virtualized list** | DOM chỉ chứa phần item đang nhìn thấy | Không suy số phần tử thực từ số node DOM |
| **Autocomplete/debounce** | Gõ mới sinh request gợi ý | Input, timing, API, khả năng lộ dữ liệu |
| **Conditional render** | Form/nút hiện khi đủ dữ liệu, quyền hoặc flag | Preconditions và trạng thái quan sát |
| **WebSocket/SSE/polling** | Trạng thái thay đổi mà không bấm nút | Endpoint kết nối, event/message type, quyền và dữ liệu |
| **GraphQL query/mutation** | Nhiều thao tác đi qua cùng URL | Operation name, variables, type thay vì chỉ path |
| **Service worker/cache** | Nội dung cũ hoặc tải từ cache | Request nào thực sự tới mạng và build nào đang hoạt động? |
| **Upload/preview** | Kéo file mới hiện form, request và preview | Loại file, size, endpoint, thao tác lưu/xóa |
| **IFrame hoặc tích hợp bên thứ ba** | Nội dung từ origin khác | Phạm vi được ủy quyền, trust boundary, chính sách origin |

Đối với GraphQL, chỉ ghi `POST /graphql` là **không đủ** để hiểu bề mặt. Cần các **operation name, biến và loại truy vấn/mutation** đã quan sát, nhưng tránh lưu token hoặc input nhạy cảm trong báo cáo.

### 6.2. Infinite scroll: đặt giới hạn

Giả sử trang danh sách gọi:

~~~http
GET /api/orders?cursor=example-cursor&pageSize=20 HTTP/1.1
Host: staging.example.test
Accept: application/json
~~~

Một browser crawler có thể cuộn tiếp rất lâu nếu dữ liệu nhiều hoặc danh sách được ảo hóa. Khám phá có trách nhiệm:

1. Xác định API thực hiện phân trang, cách dùng `cursor`/`page`.
2. Dùng tập dữ liệu thử **nhỏ và có giới hạn số trang**.
3. Ghi các dạng trạng thái: trang đầu, trang sau, empty state, lỗi tải, loading.
4. Không tải toàn bộ lịch sử hoặc xuất dữ liệu khách hàng chỉ để đo số trang.
5. Nếu một phần không thể kiểm tra do hạn mức, ghi giới hạn quan sát và owner.

“Chạy đến khi không còn item” có thể không hợp lý nếu dữ liệu được cập nhật liên tục. Bản đồ cần tập trung vào **loại endpoint và hành vi**, không phải liệt kê mọi bản ghi.

### 6.3. Trạng thái loading, empty và error cũng tạo bề mặt

Màn hình ở trạng thái bình thường có thể chỉ có nút “Xem”. Khi backend trả lỗi, UI có thể hiển thị “Thử lại”, “Báo lỗi” hoặc stack trace; khi không có dữ liệu, có nút “Tạo mới”. Cần kiểm tra các **trạng thái hợp lệ** trong môi trường test thay vì cố gây lỗi ngoài phạm vi.

Một số rủi ro cần lưu ý:

- Dữ liệu nhạy cảm bị render trong thông báo lỗi/toast.
- Nút retry gửi request lặp không kiểm soát.
- Response từ API khác được đưa vào DOM mà không xử lý đúng ngữ cảnh.
- Tải nội dung từ origin khác qua iframe hoặc widget.
- Request bị gọi ngầm khi tab không được chọn hoặc khi người dùng logout.

### 6.4. Tránh nhầm nội dung từ cache với kết quả hiện tại

SPA có service worker, cache HTTP hoặc client-side store có thể hiển thị dữ liệu **không có network request mới**. Khi ánh xạ route tới API:

- Ghi response lấy từ **network, memory cache hay service worker** khi có thông tin.
- Xác định build version, tránh trộn staging mới với frontend cũ.
- Khi so sánh nhiều phiên kiểm thử, ghi trạng thái cache và session.
- Không xóa storage/cache của người dùng thật; chỉ thao tác trong browser profile/test session được phép.

## 7. Vai trò, phiên đăng nhập và trạng thái nghiệp vụ quyết định bề mặt

Chỉ quét với một tài khoản test thường bỏ sót nhiều màn hình. Nhưng việc có nhiều vai trò **không có nghĩa phải tự thu thập tài khoản**; chỉ dùng identity do owner cấp cho phạm vi.

### 7.1. Ma trận quan sát

| Trạng thái/role được cấp | Màn hình/khả năng thường thấy | Cần xác minh thêm |
| --- | --- | --- |
| **Chưa đăng nhập** | Login, đăng ký, khôi phục tài khoản, nội dung công khai | Route nào thật sự công khai, redirect, cache và auth |
| **Người dùng chuẩn** | Trang cá nhân, danh sách dữ liệu của mình, chỉnh sửa giới hạn | Kiểm tra quyền theo object ở server |
| **Nhân viên vận hành** | Quản lý quy trình, báo cáo, hành động theo nhóm | Tác động thao tác và audit trail |
| **Quản trị viên thử nghiệm** | Tài khoản, cấu hình, chính sách | Không kích hoạt chức năng phá hủy ngoài kịch bản |
| **Feature flag khác** | Màn hình thử nghiệm, flow mới, endpoint phụ | Có bật trên bản phát hành mục tiêu không |
| **Trạng thái dữ liệu khác** | Draft, submitted, locked, expired, empty | Nút nào xuất hiện và được phép theo workflow |

Ma trận có thể bổ sung viewport (desktop/mobile), locale, loại trình duyệt, tenant hoặc phiên bản ứng dụng **khi chúng thực sự ảnh hưởng bề mặt**. Không nhân tất cả chiều thành hàng nghìn ca nếu rủi ro không tương ứng; ưu tiên tổ hợp theo threat model và khả năng kiểm thử.

### 7.2. Không đánh đồng frontend guard với backend authorization

Ví dụ:

~~~jsx
function AdminLink({ currentUser }) {
  return currentUser.role === "admin"
    ? <a href="/admin/reports">Báo cáo quản trị</a>
    : null;
}
~~~

Đây là điều kiện **hiển thị liên kết**, không chứng minh `/admin/reports` hay API phía sau được bảo vệ đúng. Trong bản đồ:

- Route `/admin/reports`: DECLARED.
- Với tài khoản admin test: có thể OBSERVED nếu đã truy cập đúng phạm vi.
- Với tài khoản thường: liên kết không hiện **không thay** cho kiểm thử phân quyền tại server.
- Kịch bản kiểm tra truy cập trái quyền: một nhiệm vụ **riêng**, cần phê duyệt, phạm vi và dữ liệu an toàn.

### 7.3. Session và logout

Đừng tái sử dụng nhầm session giữa các vai trò khi quan sát. Browser profile/test account cần tách rõ. Khi chuyển vai trò, kiểm tra:

- Menu và route có cập nhật theo phiên mới chưa?
- Request nào dùng cookie, header bearer hoặc cơ chế auth tương ứng?
- Dữ liệu nhạy cảm từ phiên trước có còn trong UI/client cache không?
- WebSocket/polling có được ngắt và tạo lại theo phiên phù hợp không?

Việc **tìm được** khả năng dữ liệu cũ còn hiển thị không tự chứng minh có rò rỉ qua server; cần xác minh nơi dữ liệu lưu và khả năng người dùng khác thực sự truy cập được, trên môi trường thử.

## 8. Quy trình khám phá an toàn theo từng bước

Trước khi khởi chạy bất kỳ crawler nào, cần một **thỏa thuận phạm vi**: hostname/origin và service, phương pháp được phép, thời gian, test accounts, mức tải, đường dẫn không được chạm, kịch bản cần hoàn nguyên, người liên hệ và cách lưu log.

### Bước 1 — Chốt phạm vi và bảo vệ môi trường

- Xác định SPA/frontend và backend API nằm trong scope; ghi rõ origin/hostname khác nếu có.
- Chỉ sử dụng staging hoặc môi trường được cho phép, với dữ liệu giả và quyền test phù hợp.
- Liệt kê endpoint/hành động **không được tự chạy**: xóa, thanh toán, gửi thư/SMS thật, thay vai trò, reset hàng loạt, export dữ liệu lớn, tạo job nặng.
- Đặt giới hạn thời gian, tốc độ, số trang/record và điều kiện dừng.
- Ghi phiên bản build/commit, browser, trạng thái đăng nhập, cấu hình feature flag và thời điểm.

Trên ứng dụng nhiều người cùng dùng, một lời gọi đọc cũng có thể kích hoạt audit, cache hoặc các side effects khác. **Không dựa riêng vào tên method HTTP** để xem request là an toàn.

### Bước 2 — Lập route sơ bộ từ nguồn được phép

Đọc router config của commit tương ứng khi có quyền; ghi **pattern route**, nested paths, guard, lazy imports, redirects, 404. Dùng dữ liệu đường dẫn giả:

~~~text
DECLARED:
  /
  /login
  /orders
  /orders/:orderId
  /settings/profile
  /admin/reports (role-gated, chưa quan sát)
~~~

Đây mới là **dự kiến**, không phải danh sách route đang hoạt động. Nếu không có source, dựa vào điều hướng đã quan sát và tài liệu/API được chủ sở hữu cung cấp; không đoán các path nhạy cảm để thử ngoài phạm vi.

### Bước 3 — Mở browser session và xác minh màn hình

- Bắt đầu bằng tài khoản test, role, dữ liệu và route được chỉ định.
- Ghi URL trước/sau điều hướng; phân biệt BrowserRouter/HashRouter và redirect.
- Quan sát DOM đã render **sau khi tải JavaScript và dữ liệu**.
- Đánh dấu menu/tab/modal đã xem và các thành phần chưa kích hoạt.
- Kiểm tra loading, empty state, pagination và lỗi nghiệp vụ an toàn.

Nên giữ một **hành trình ngắn, có thể lặp lại** thay vì nhấn ngẫu nhiên mọi nút. Ghi preconditions cho các action yêu cầu wizard hoặc bản ghi ở trạng thái cụ thể.

### Bước 4 — Ghi biểu mẫu và input

Với mỗi form/input đã thấy:

1. Route + UI state + selector hoặc mô tả nhãn.
2. Các field tên/kiểu, tập giá trị giả hợp lệ, validation, hidden input.
3. Trigger submit và request dự kiến.
4. Quyền cần thiết, CSRF/cookie context khi có, dữ liệu nhạy cảm có thể đi qua.
5. Tác dụng phụ và trạng thái có được phép submit hay không.

Chưa được cấp phép submit thì ghi `OBSERVED_UI_ONLY`; không tự “test thử” bằng dữ liệu ngẫu nhiên.

### Bước 5 — Lập bảng nút thao tác và sự kiện

Mỗi nút/menu/tab được phân loại: navigate, read, modify, sensitive action, upload/download, async workflow. Một nút chỉ tạo modal sẽ có **UI action**; nút trong modal mới có thể tạo **API mutation**.

Quan sát event handler bằng mã hoặc Developer Tools khi được phép. Đừng tạo vòng tự động click tất cả phần tử, vì thao tác xóa hoặc gửi sự kiện có thể xảy ra không có bước xác nhận.

### Bước 6 — Đối chiếu request động

Trong **Developer Tools Network** hoặc một proxy kiểm thử đã được phép:

- Ghi method, **path pattern**, content type, status code, operation name và quan hệ với UI action.
- Giữ tên tham số/schema nhưng che token, cookie, PII, dữ liệu thanh toán và định danh cá nhân.
- Phân biệt request chủ động sau click, request khởi tạo, preload, polling, service worker và yêu cầu bên thứ ba.
- Ghi GraphQL operation hoặc WebSocket message type nếu trong scope.
- Kiểm tra API nào thực sự thuộc hệ thống được ủy quyền; không tự mở rộng sang origin của đối tác.

### Bước 7 — Bổ sung bằng công cụ khám phá có kiểm soát

ZAP có chức năng khám phá web truyền thống và, với cấu hình/add-on phù hợp, **AJAX crawling**/browser-based crawling để quan sát ứng dụng dùng JavaScript. Hành vi và tên tùy chọn thay đổi theo phiên bản ZAP. Trước khi chạy:

- Xác nhận **scope/context**, session và trạng thái xác thực; khóa target vào host/path được phép.
- Xác định những URL/hành động **phải loại trừ** khỏi crawl vì gây thay đổi hoặc ngoài scope.
- Chọn mức concurrency, thời gian, giới hạn depth/request phù hợp và điều kiện dừng.
- Theo dõi log để biết crawler đã tải các route động nào, có bị logout/timeout hoặc thiếu quyền không.
- Không coi kết quả spider là danh sách bề mặt hoàn chỉnh; đặc biệt với button không điều hướng, modal và lazy components.

**Passive scanning** của các response đã được thu thập không đồng nghĩa quá trình **crawling** trước đó hoàn toàn thụ động. Browser/crawler vẫn có thể gửi request và gây tác động nếu ứng dụng có endpoint không tuân thủ HTTP semantics. **Active scan** là hoạt động riêng và chỉ được dùng khi có ủy quyền rõ ràng.

### Bước 8 — Gộp, xác minh và đóng gap

Gộp thông tin từ router config, browser, network, backend schema và ZAP:

~~~mermaid
flowchart LR
    A["Router/source (DECLARED)"] --> E["Inventory hợp nhất"]
    B["Browser UI & actions (OBSERVED)"] --> E
    C["Network/API/GraphQL/WS (OBSERVED)"] --> E
    D["ZAP crawl & app tests (OBSERVED)"] --> E
    E --> F["Gộp route pattern, UI state, API operation"]
    F --> G["Xác minh vai trò, quyền, side effects, build"]
    G --> H["Phạm vi DAST + các SAST checks liên quan"]
    G --> I["Coverage gaps và kế hoạch khám phá bổ sung"]
~~~

Không dùng chính số route tìm được làm bằng chứng “đã bao phủ 100%”. Phải đối chiếu với **planned scope** và những route/action **đã kiểm chứng, chưa kiểm chứng, hoặc cố ý ngoài phạm vi**.

## 9. Chuẩn hóa bảng kiểm kê bề mặt

Để người kiểm thử khác có thể dùng lại, một bản ghi nên có ít nhất: ID, route pattern, UI state/role, trigger, method/API operation, input, side effects, status quan sát, bằng chứng và owner.

### 9.1. Bảng minh họa

| ID | Route + trạng thái | Thành phần/trigger | Request/operation | Loại tác động | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| UI-01 | `/orders`, user | Danh sách sau login | `GET /api/orders?page=...` | Đọc | OBSERVED |
| UI-02 | `/orders/:id`, user | Link chi tiết | `GET /api/orders/:id` | Đọc dữ liệu theo object | OBSERVED |
| UI-03 | `/orders/:id`, user | Modal sửa địa chỉ | `PATCH /api/orders/:id/address` | Sửa dữ liệu | UI OBSERVED, API NOT_EXECUTED |
| UI-04 | `/reports`, staff | Nút xuất báo cáo | `POST /api/reports/export` | Tạo job/tải file | DECLARED |
| UI-05 | `/search`, public | Autocomplete | `GET /api/suggest?q=...` | Đọc theo input | OBSERVED |
| UI-06 | `/admin/reports`, admin | Menu quản trị | Chưa xác minh | Có thể nhạy cảm | NOT_TESTED |

Khi ghi các path động, giữ dạng `:id` và **không cố lưu ID thật của khách hàng**. Dữ liệu test tổng hợp có thể được liên kết qua mã fixture hoặc test run ID.

### 9.2. Record YAML minh họa

~~~yaml
# Đây là tài liệu kiểm kê minh họa, không phải cấu hình ZAP/Semgrep/CodeQL.
inventory_item:
  id: "UI-03"
  app: "orders-spa"
  source_commit: "abc1234"
  environment: "authorized-staging"
  route_pattern: "/orders/:orderId"
  ui_state: "detail > shipping tab > edit modal"
  role: "customer-test"
  trigger: "click Edit address"
  form:
    fields: ["street", "city", "postalCode"]
    validation: "client-side + server-side expected"
  network:
    method: "PATCH"
    path_pattern: "/api/orders/:orderId/address"
    payload_schema: "{street, city, postalCode}"
  side_effects: ["update address", "possible event notification"]
  discovery_status: "UI_OBSERVED_API_NOT_EXECUTED"
  evidence:
    - "REDACTED-DEVTOOLS-NETWORK-REF"
  open_questions:
    - "Confirm server-side object authorization"
    - "Confirm notification side effect in test environment"
  owner: "AppSec + orders-service"
~~~

**Không tự chế bằng chứng**: bảng trên là dữ liệu giả để dạy cách ghi hồ sơ. Trong báo cáo thực tế, `evidence` phải trỏ tới log/truy vết được phép và được khử dữ liệu nhạy cảm.

### 9.3. Chuẩn hóa tên thay vì lưu URL đầy đủ

Để giảm dữ liệu trùng:

- Chuẩn hóa `/orders/123` và `/orders/456` thành route pattern `/orders/:orderId`.
- Với API, giữ **method + path + operation**: `GET /api/orders/:id` khác `DELETE /api/orders/:id`.
- Với GraphQL, giữ `operationName` và loại `query/mutation/subscription`.
- Với UI, giữ **route + role + state + trigger**: cùng nút “Lưu” ở hai modal khác nhau không nên tự gộp.
- Với WebSocket/SSE, ghi **connection path + event/message type**; cùng URL có thể phục vụ nhiều thao tác.
- Ghi version/build và loại trạng thái quan sát để so sánh giữa các đợt.

Đây là **deduplication để lập bản đồ**, không phải cách bỏ qua các hành động có rủi ro khác nhau.

## 10. Từ bản đồ bề mặt đến ưu tiên kiểm thử bảo mật

Khám phá bề mặt không tự khẳng định có lỗ hổng. Nó giúp xác định **nơi nào cần kiểm tra và kỹ thuật nào phù hợp**.

### 10.1. Ánh xạ thành câu hỏi bảo mật

| Bề mặt quan sát | Giả thuyết rủi ro | SAST có thể giúp gì? | DAST/test tích hợp có thể giúp gì? |
| --- | --- | --- | --- |
| Route chi tiết `/orders/:id` | Quyền truy cập theo object (BOLA/IDOR) | Kiểm tra mẫu controller/service và authorization nếu có rule phù hợp | Xác minh bằng hai tài khoản thử với dữ liệu giả, theo ủy quyền |
| Form tìm kiếm/filter | Injection, xử lý dữ liệu không tin cậy | Tìm data-flow từ input tới SQL/template/command sink | Quan sát validation và phản hồi runtime an toàn |
| Form cập nhật hồ sơ | Validation, CSRF, quyền sửa dữ liệu | Kiểm tra check quyền và thiết kế request/session theo code | Test quyền/CSRF trong phạm vi và cấu hình xác thực thực tế |
| Upload file | Kiểm tra loại/nội dung, quyền lưu và đọc file | Tìm đường xử lý file, path, metadata, parser | Test với file giả an toàn, giới hạn kích thước/loại |
| Tải báo cáo | Lộ dữ liệu/đường dẫn tải, job không phân quyền | Kiểm tra sink xuất dữ liệu, vai trò và token handling | Xác minh phạm vi dữ liệu và quyền với tài khoản test |
| Nội dung từ API render vào HTML | DOM XSS, xử lý dữ liệu sai ngữ cảnh | Tìm source–sink như `innerHTML` theo rule phù hợp | Xác minh rendering trong browser có quyền và dữ liệu an toàn |
| Nút giao dịch nhạy cảm | Quy trình lặp, chống phát lại, idempotency | Tìm guard và luồng transaction nếu có model | Test trạng thái nghiệp vụ và tác dụng phụ ở môi trường cô lập |
| WebSocket/subscription | Phân quyền theo kênh/message | Review code xử lý message và auth | Test kết nối, refresh auth và quyền message trong scope |

Không suy rằng một biểu mẫu có `<input>` đồng nghĩa có XSS, hoặc một route có `:id` đồng nghĩa IDOR. Cần xác minh **nguồn, đường dữ liệu, sink, quyền và điều kiện thực thi** trước khi phân loại finding.

### 10.2. Chọn phương pháp theo đặc tính bề mặt

**Ưu tiên SAST** khi có mã nguồn và muốn kiểm tra các đường dữ liệu ít khi được thực thi, các hàm xử lý input, hard-coded secret, sink nguy hiểm hay thiếu pattern kiểm soát quyền được định nghĩa rõ. SAST cũng giúp lập danh sách route/handler **được khai báo** nhưng chưa chắc chạy ở build hiện tại.

**Ưu tiên DAST và integration test** khi cần quan sát xác thực, phân quyền theo vai trò, CSRF dựa trên cơ chế session cụ thể, xử lý cookie, redirect, rendering DOM hoặc phản ứng runtime. Với các tương tác có tác dụng phụ, phải dùng môi trường và dữ liệu an toàn đã được phép.

**Kết hợp** khi một route SPA liên kết tới handler server: dùng source để hiểu điều kiện và giả thuyết, browser/Network để xem request thực, ZAP hoặc kiểm thử tích hợp để đánh giá hành vi trong một phạm vi rõ ràng.

## 11. Đánh giá độ bao phủ khám phá

Khám phá là một **quá trình đo được**, nhưng không thể lấy một con số % vô điều kiện để chứng minh mọi bề mặt đã được tìm ra.

### 11.1. Planned scope và observed scope

Ví dụ:

~~~text
Planned roles:       guest, customer-test, staff-test
Observed roles:      guest, customer-test
Unobserved role:     staff-test (chưa được cấp tài khoản)

Declared UI routes:  12
Observed UI routes:  9
Unobserved routes:   3 (2 role-gated, 1 feature flag off)

Declared forms:      7
Observed forms:      6
Submit authorized:   3
Submit not executed: 3

Dynamic components:  search suggestion, modal edit, infinite scroll
Coverage gaps:       report export side effect, staff-only dashboard
~~~

Có thể nói **9/12 route khai báo đã quan sát** trong điều kiện test này. Không thể nói “75% toàn bộ bề mặt tấn công đã được kiểm tra”, vì tập route khai báo có thể **không bao gồm** tất cả endpoint backend, WebSocket messages và chức năng ẩn sau trạng thái chưa biết.

### 11.2. Các loại metric khả dụng

| Metric | Mẫu số | Giới hạn |
| --- | --- | --- |
| **Route observation rate** | Route trong planned source/route inventory | Route động/ẩn chưa khai báo có thể bị bỏ sót |
| **Form discovery coverage** | Form dự kiến theo UI spec hoặc test flows | Form conditional/lazy có thể chưa được liệt kê |
| **Action mapping coverage** | Nút/hành động đã xác định trong scope | Không thể suy từ số nút trong DOM đầu tiên |
| **API operation coverage** | OpenAPI/backend route list được owner cung cấp | Schema có thể cũ, API private/GraphQL không đầy đủ |
| **Role-state coverage** | Ma trận vai trò và trạng thái được duyệt | Số tổ hợp tăng lớn, cần chọn theo rủi ro |
| **Verification coverage** | Các action được phép xác minh | Một action “not executed” cần ghi gap, không phải fail bảo mật |

Tất cả metric cần gắn với **build/commit, ngôn ngữ, role, browser, phạm vi, thời gian và cách đo**. Khi dữ liệu nền thay đổi, so sánh phải phân biệt bề mặt mới thực sự với khác biệt môi trường test.

### 11.3. Trạng thái lỗi không phải kết luận an toàn

| Trường hợp | Báo cáo phù hợp |
| --- | --- |
| Crawler không đăng nhập được | `AUTH_SETUP_FAILED`; không đếm các route sau login là safe |
| Tài khoản bị 403 ở route quản trị | Ghi quyền và điều kiện; **chưa kiểm thử chức năng phía sau** |
| Lazy chunk không tải được | `DYNAMIC_CONTENT_NOT_OBSERVED`; kiểm tra lỗi mạng/build |
| API timeout trên staging | `OBSERVATION_INCOMPLETE` và điều kiện tải |
| Infinite scroll chưa tới cuối | Ghi giới hạn số trang và API pagination đã thấy |
| Một nút nguy hiểm bị loại trừ theo ROE | `EXCLUDED_BY_SCOPE` cùng lý do và owner |
| SAST không parse được router file | `STATIC_COVERAGE_GAP`; không suy route không tồn tại |

**ROE (Rules of Engagement)** là quy tắc và ràng buộc kiểm thử được các bên liên quan chấp thuận. Mọi kết luận về scope và phép thử cần tương thích với ROE.

## 12. Tích hợp bản đồ bề mặt vào CI/CD

Ở môi trường DevSecOps, khám phá nên hỗ trợ **phát hiện thay đổi bề mặt giữa các bản phát hành**, không biến thành crawler không giới hạn chạy trên production.

### 12.1. Hai tầng kiểm tra

**Tầng nhanh ở pull request:**

- Phân tích tĩnh diff của router, frontend API client, backend route definitions, schema và form/action handlers.
- Đánh dấu route/operation mới, method mới, form xử lý dữ liệu nhạy cảm hoặc thay đổi guard.
- Chạy SAST Semgrep/CodeQL phù hợp với mã thay đổi và lưu kết quả/coverage.
- Yêu cầu review security khi thêm endpoint nhạy cảm hoặc hành động gây tác dụng phụ.

**Tầng staging trước phát hành hoặc định kỳ:**

- Khởi chạy ứng dụng với dữ liệu test và tài khoản/role được phép.
- Thực hiện smoke/browser flows để quan sát các route chính, form và dynamic content.
- Dùng ZAP/browser crawling theo scope và giới hạn đã duyệt; thu API/DOM observations.
- So sánh **declared vs observed** với bản đồ baseline, ghi gap và owner.
- Chỉ triển khai các phép kiểm động sâu khi có kịch bản và authorization; không tự động bật active scan cho mọi hành động.

### 12.2. Sơ đồ quality gate

~~~mermaid
flowchart TD
    A["PR có đổi route/form/action/API"] --> B["SAST + phân tích route/schema tĩnh"]
    B --> C["Cập nhật inventory dự kiến"]
    C --> D["Deploy staging với dữ liệu và role test"]
    D --> E["Browser flows và ZAP discovery trong scope"]
    E --> F["So sánh declared/observed, auth và side-effect map"]
    F --> G{"Có gap hoặc thao tác mới nhạy cảm?"}
    G -->|Có| H["Review bởi owner/AppSec; thêm test hoặc ghi ngoại lệ"]
    G -->|Không| I["Lưu inventory, bằng chứng và coverage"]
    H --> I
    I --> J["Áp dụng release policy, không suy an toàn từ 0 finding"]
~~~

### 12.3. Pseudocode phát hiện thay đổi

~~~text
baseline = load_approved_attack_surface_inventory()
declared = collect_router_and_api_definitions_for_target_commit()
observed = run_authorized_staging_browser_flows_with_limits()

if observed.auth_failed or observed.crawler_failed:
    mark("DISCOVERY_INCOMPLETE")

new_routes = compare_route_patterns(declared, baseline)
new_actions = compare_actions_and_methods(observed, baseline)
gaps = compare_planned_scope_to_observed(declared, observed)

if new_actions.include_sensitive_side_effects:
    require_owner_review_and_safe_test_plan()

if gaps.include_high_risk_unobserved_parts:
    record_coverage_gap_and_block_or_approve_exception_per_policy()

publish_redacted_inventory_diff_and_evidence()
~~~

Đây là **pseudocode**, không phải công cụ có thể chạy ngay. Thực tế cần version pinning, tách secret, giới hạn tốc độ, trạng thái test fixture và quy trình dọn dữ liệu. Một route mới trong source nhưng chưa deploy **không nên bị đồng nhất** với một endpoint mới đã được quan sát trong runtime.

### 12.4. Quản lý drift và false alarm

Một bản phát hành có thể chuyển router package mà **không thay đổi hành vi**, làm diff mã nguồn lớn nhưng route inventory giữ nguyên. Ngược lại, việc đổi feature flag hoặc API gateway có thể làm bề mặt runtime thay đổi mà không sửa frontend. Do đó:

1. Chuẩn hóa route pattern, không so sánh URL với ID cụ thể.
2. Tách thay đổi **code declaration**, **deployed capability**, **role visibility** và **observed request**.
3. Ghi kết luận `NEW`, `REMOVED`, `CHANGED` hoặc `NOT_OBSERVED` theo chứng cứ.
4. Dùng review để tránh gây cảnh báo sai do thay phiên hoặc test data.
5. Lưu baseline/version và kế hoạch rollback cho các phép tự động khám phá.

Đừng tắt toàn bộ bước discovery chỉ vì nhiều route không quan sát được; thay vào đó cải thiện kịch bản login, dữ liệu, selector và cách ghi gap.

## 13. Xử lý những tình huống gây nhầm lẫn

| Tình huống | Nhận định sai phổ biến | Cách xử lý có căn cứ |
| --- | --- | --- |
| HTML đầu chỉ có `<div id="root">` | “Không có form hoặc route nào” | Chờ render SPA, kiểm tra router config và DOM động |
| Browser chuyển `/orders/42` không reload | “Không có request mới nên không có API” | Xem request trước đó, cache/client store và code fetch |
| Nút “Xem báo cáo” không có `href` | “Không phải bề mặt” | Xem handler, request, quyền và side effect |
| Route chỉ hiện sau login | “Crawl public đã đủ” | Dùng tài khoản test được cấp, lập ma trận role/state |
| Browser crawler báo 100 links | “Đã kiểm tra 100 chức năng” | Chuẩn hóa route, xác định actions/forms và API riêng |
| Tìm thấy `/admin` trong bundle JS | “Admin endpoint đang public” | Chỉ là DECLARED; cần xác minh deploy và phân quyền |
| Infinite scroll không có pagination UI | “Chỉ có trang đầu” | Xem Network/cursor và số lần tải giới hạn |
| Nhiều request tới `/graphql` | “Chỉ có một endpoint cần xem” | Phân biệt query/mutation và operation |
| ZAP không tới được modal | “Modal an toàn” | Ghi gap, dùng browser flow thủ công được phép |
| Nút “Xóa” bị ẩn | “Không thể xóa trên server” | UI hide không thay server-side authorization |
| GET thay đổi trạng thái | “GET luôn an toàn cho crawler” | Ghi tác dụng phụ, loại khỏi crawl tự động |
| Response từ service worker | “API không tồn tại” | Phân biệt cache và network; đối chiếu build/session |

## 14. Bài tập thực hành

### Bài tập A — Phân biệt SPA route và API

Ứng dụng React có route `/customers/:customerId`. Khi user mở trang, Network cho thấy `GET /api/customers/51` và `GET /api/customers/51/orders`. Tab “Ghi chú” gọi `GET /api/customers/51/notes` sau khi được mở.

**Yêu cầu:** lập inventory tối thiểu gồm route và các API; xác định điểm nào có thể bị bỏ sót khi chỉ đọc HTML đầu.

**Gợi ý:** một UI route `/customers/:customerId` liên kết với **ba API read operations**; notes chỉ xuất hiện sau thao tác tab. Dùng path pattern `:customerId`, không giữ ID của khách hàng thật; bản đồ cần ghi role và state.

### Bài tập B — Nút nhạy cảm không có link

Tại `/orders/:id`, nút “Hủy đơn” sử dụng `onClick` để gửi `POST /api/orders/:id/cancel`. Môi trường staging chia sẻ dữ liệu với hệ thống thông báo.

**Yêu cầu:** có nên để crawler tự click để khám phá không? Cần ghi gì?

**Gợi ý:** không tự click. Đánh dấu **action có tác dụng phụ**, ghi method/path từ source nếu có, precondition, người nhận notification, trạng thái `DECLARED/NOT_EXECUTED`. Chỉ thử khi owner tạo dữ liệu và quy trình hoàn nguyên, bảo đảm không gửi thông báo thật ngoài ý muốn.

### Bài tập C — Lỗi bao phủ do xác thực

ZAP crawler mở được `/login` nhưng không thấy `/dashboard` hay `/settings`. Source router có hai route này; test account dự kiến chưa được cấp.

**Yêu cầu:** có thể ghi “không có bề mặt sau login” không?

**Gợi ý:** không. Đánh dấu routes là **DECLARED**, chưa OBSERVED; lỗi ở **auth setup/coverage**. Yêu cầu account được cấp quyền và kế hoạch khám phá hợp lệ; không dùng account người dùng thật hay tự tìm cách vượt đăng nhập.

### Bài tập D — Cuộn trang và GraphQL

Trang tìm kiếm có infinite scroll, mỗi lần cuộn gọi `POST /graphql` với operation `SearchItems` và biến `cursor`. Nút “Lưu bộ lọc” cũng dùng `POST /graphql` nhưng operation `SaveFilter`.

**Yêu cầu:** ghi bao nhiêu thao tác API? Điều gì cần xác minh trước khi thử?

**Gợi ý:** ít nhất **hai operation khác nhau** dù cùng method/path. `SearchItems` là query đọc/phân trang, còn `SaveFilter` có thể là mutation thay trạng thái. Giới hạn số trang, xác định quyền và side effects trước khi chạy thao tác lưu.

### Bài tập E — Bảo mật route động

Menu admin chỉ được render nếu `currentUser.role === "admin"`; API `GET /api/admin/reports` được khai báo trong backend source. Người kiểm thử chỉ có tài khoản thường.

**Yêu cầu:** kết luận nào hợp lệ về auth và phạm vi?

**Gợi ý:** có thể ghi route và endpoint là **DECLARED**, menu admin không hiển thị cho role thường. Không thể từ đó kết luận **server authz đạt** hoặc không đạt. Cần kịch bản kiểm thử phân quyền có phê duyệt, tài khoản thử phù hợp và bằng chứng request/response.

### Bài tập F — Hai báo cáo khám phá mâu thuẫn

Router code liệt kê 14 route; browser quan sát được 11 route; ZAP ghi 18 URL nhưng gồm 6 đường dẫn `/orders/:id` với các ID khác nhau và một số tài nguyên CSS.

**Yêu cầu:** có thể dùng 18/14 làm coverage không?

**Gợi ý:** không. Hai tập có **đơn vị đếm khác nhau**. Chuẩn hóa route pattern, loại asset khỏi route chức năng và tách backend operations. Sau đó đối chiếu cùng commit/role/state, ghi ba route khai báo chưa quan sát và lý do.

### Bài tập G — Lựa chọn SAST và DAST

Một form SPA nhận `searchTerm` và frontend gửi vào `GET /api/search`. Backend source cho thấy đầu vào đi tới một hàm tạo câu SQL động; đồng thời phản hồi được render bằng một thành phần giao diện.

**Yêu cầu:** đề xuất kế hoạch kiểm chứng mà không gây tác dụng phụ.

**Gợi ý:** dùng SAST/code review để xem source–sink và parameter binding; dùng fixture và unit/integration test trên dữ liệu giả; quan sát request/response qua browser trong staging; đánh giá rendering DOM với kiểm thử được phép. Không kết luận SQL injection hay XSS chỉ từ sự tồn tại của input.

## 15. Checklist trước khi kết thúc khám phá bề mặt

### Phạm vi và điều kiện

- [ ] Đã có ủy quyền cho host, origin, thời gian, tài khoản và loại thao tác.
- [ ] Có danh sách hành động nhạy cảm cần tránh hoặc chỉ thử theo kịch bản.
- [ ] Dùng dữ liệu tổng hợp, giới hạn tải, có owner và kế hoạch hoàn nguyên.
- [ ] Ghi commit/build, browser, vai trò, session và feature flags liên quan.

### Route và điều hướng

- [ ] Phân biệt SPA route, server endpoint, resource tĩnh và WebSocket/GraphQL.
- [ ] Đã kiểm tra nested/dynamic routes, redirect, hash route và wildcard trong phạm vi.
- [ ] Có trạng thái DECLARED/OBSERVED/VERIFIED/NOT_TESTED theo role/state.
- [ ] Không suy frontend guard hoặc nút bị ẩn là kiểm soát quyền server.

### Biểu mẫu và thao tác

- [ ] Có bảng form/field/submit handler, kể cả modal và controlled form.
- [ ] Ghi nút điều hướng, đọc, ghi, download/upload, nhạy cảm và workflow ngoài.
- [ ] Đã nối UI action với request method/path/operation khi có bằng chứng.
- [ ] Không tự click hoặc submit hành động gây side effects ngoài phạm vi.

### Nội dung tải động

- [ ] Đã xem lazy views, tab, infinite scroll, autocomplete và trạng thái empty/error khi hợp lý.
- [ ] Ghi giới hạn số trang, role, thời gian, dữ liệu và lý do chưa quan sát.
- [ ] Phân biệt request network thực với cache/service worker.
- [ ] Có danh sách WebSocket/SSE/GraphQL operations liên quan trong scope.

### Kết quả và bước tiếp theo

- [ ] Inventory đã chuẩn hóa route patterns, API methods và UI states.
- [ ] Có bằng chứng được khử token/PII; không sao chép dữ liệu nhạy cảm vào báo cáo.
- [ ] Đã so planned scope với observed scope, nêu coverage gaps và người phụ trách.
- [ ] Đã chọn các câu hỏi SAST/DAST theo rủi ro thực tế, không gắn finding vô căn cứ.
- [ ] Lỗi crawler/auth/setup được ghi riêng, không biến thành “đã kiểm thử an toàn”.
- [ ] Có test/browser flow hoặc bản đồ baseline để so sánh ở các lần phát hành sau.

## Ghi nhớ

**Khám phá bề mặt SPA là lập bản đồ các đường điều hướng, trạng thái giao diện, hành động người dùng và request/dịch vụ phía sau**, không phải chỉ đếm thẻ liên kết hoặc URL. Phải kết hợp router/source, browser đã render, Network/Proxy và công cụ khám phá như ZAP trong phạm vi được phép; ghi nhận biểu mẫu, nút nhạy cảm, modal, lazy content, phân trang, GraphQL, WebSocket và những màn hình cần vai trò riêng. **SAST** giúp phát hiện các khai báo và luồng mã cần chú ý; **DAST** giúp quan sát ứng dụng thực tế, nhưng cả hai có điểm mù. Bản đồ tốt luôn phân biệt **đã khai báo, đã quan sát, đã xác minh và chưa được kiểm tra**, ghi tác dụng phụ và giới hạn bao phủ, rồi dùng bằng chứng ấy để ưu tiên kiểm thử DevSecOps an toàn và có thể lặp lại.
