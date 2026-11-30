# Cookie và local storage

> **Chương:** Cookie, tracking và analytics  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư theo nguyên tắc Privacy by Design.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cookie, `localStorage` và `sessionStorage` là gì, ai có thể đọc chúng, khi nào dữ liệu được gửi lên máy chủ và chúng tồn tại trong bao lâu.
2. Phân biệt cookie phục vụ **phiên đăng nhập/chức năng cần thiết** với công nghệ dùng cho **đo lường, cá nhân hóa, theo dõi và quảng cáo**.
3. Cấu hình các thuộc tính cookie quan trọng: `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`/`Expires` và tiền tố `__Host-`.
4. Chọn nơi lưu dữ liệu phù hợp với mục đích, đồng thời nhận diện rủi ro XSS, CSRF, rò rỉ mã định danh và theo dõi xuyên ngữ cảnh.
5. Thiết kế quy trình thu thập tối thiểu, lựa chọn quyền riêng tư, ghi nhận/rút lại lựa chọn, giới hạn lưu giữ và xóa dữ liệu ở cả trình duyệt lẫn hệ thống phía máy chủ.
6. Kiểm tra được hành vi lưu trữ và truyền dữ liệu bằng công cụ phát triển của trình duyệt, bao gồm trường hợp thay đổi quyền đồng ý.

## 2. Cookie và web storage là gì?

Trên web, một yêu cầu HTTP riêng lẻ không tự lưu trạng thái của yêu cầu trước. Trình duyệt cung cấp nhiều cơ chế lưu trạng thái, trong đó **cookie** và **Web Storage** được sử dụng phổ biến.

**Cookie** là một cặp tên–giá trị kèm thuộc tính phạm vi, thời hạn và chính sách gửi. Máy chủ thường đặt cookie qua header `Set-Cookie` của phản hồi HTTP; JavaScript cũng có thể đặt một số cookie qua `document.cookie`. Khi trình duyệt gửi yêu cầu phù hợp phạm vi, nó có thể tự động đính kèm các cookie hợp lệ vào header `Cookie`, tùy chính sách trình duyệt, ngữ cảnh và cấu hình.

**`localStorage`** là kho lưu cặp khóa–giá trị dạng chuỗi, do JavaScript đọc/ghi trong phạm vi **origin** của trang. Dữ liệu của nó **không tự động được đính kèm vào các yêu cầu HTTP**. Nó thường còn tồn tại qua việc đóng/mở lại tab và trình duyệt, nhưng không bảo đảm tồn tại vĩnh viễn: người dùng, trình duyệt hoặc chính sách lưu trữ có thể xóa hay hạn chế dữ liệu.

**`sessionStorage`** có giao diện lập trình tương tự `localStorage`, nhưng phạm vi gắn với **origin và phiên của tab/cửa sổ**. Dữ liệu thường còn khi tải lại trang trong cùng tab, và thường kết thúc khi phiên tab kết thúc; hành vi khôi phục phiên hoặc sao chép tab có thể có khác biệt theo trình duyệt.

**Điểm quan trọng:** cả cookie lẫn Web Storage đều là **công nghệ lưu dữ liệu ở phía trình duyệt**. Chúng không mặc định “chỉ là dữ liệu kỹ thuật”: mã định danh duy nhất, lịch sử lựa chọn hay giá trị liên kết với người dùng có thể là **dữ liệu cá nhân** trong bối cảnh sử dụng.

### 2.1. Sơ đồ luồng hoạt động

```mermaid
flowchart LR
    U["Người dùng"] --> B["Trình duyệt / website"]
    S["Máy chủ ứng dụng"] -- "Set-Cookie ở phản hồi" --> B
    B -- "Cookie tự gửi khi đủ điều kiện" --> S
    B -- "JavaScript ghi/đọc" --> L["localStorage / sessionStorage"]
    L -. "Không tự nằm trong HTTP request" .-> S
    B -- "JavaScript chủ động gửi dữ liệu qua API" --> S
    S --> A["Kho phiên, phân tích, dữ liệu phía máy chủ"]
```

Sơ đồ phân biệt hai cơ chế:

- Cookie được trình duyệt **tự xem xét gửi** theo URL, thuộc tính, chính sách và ngữ cảnh yêu cầu.
- `localStorage`/**`sessionStorage`** không có cơ chế tự gửi lên máy chủ; mã JavaScript có thể **chủ động đọc rồi gửi**, bao gồm cả mã bên thứ ba được nhúng trực tiếp vào trang.

### 2.2. Origin và site không giống nhau

**Origin** gồm bộ ba: **scheme + host + port**, ví dụ `https://app.example.com:443`. Hai trang khác origin không có quyền truy cập cùng `localStorage` theo API thông thường; `https://app.example.com` và `https://www.example.com` là hai origin khác nhau.

**Site** được dùng trong ngữ cảnh cookie và `SameSite`, thường xét scheme cùng miền đăng ký (*registrable domain*). Ví dụ `https://app.example.com` và `https://api.example.com` có thể là **cùng site** nhưng **khác origin**. Còn `https://shop.example.com` và `https://ads.other-example.net` là hai site khác nhau.

Không nên đồng nhất “same-origin” (giới hạn truy cập Web Storage) với “same-site” (một phần logic gửi cookie). Các tình huống iframe, chính sách trình duyệt, CORS và cơ chế phân vùng lưu trữ còn bổ sung các giới hạn khác.

## 3. So sánh cookie, localStorage và sessionStorage

| Tiêu chí | Cookie | `localStorage` | `sessionStorage` |
|---|---|---|---|
| Phạm vi | Host/domain, path, chính sách same-site và các hạn chế của trình duyệt | Theo origin, có thể chịu cơ chế phân vùng tùy ngữ cảnh | Theo origin và phiên tab |
| Tạo/đọc | Server qua HTTP header; JavaScript qua `document.cookie` nếu được phép | JavaScript qua `localStorage` | JavaScript qua `sessionStorage` |
| Tự gửi trong HTTP request | **Có thể có**, khi yêu cầu đủ điều kiện | **Không** | **Không** |
| Chống JavaScript đọc giá trị | `HttpOnly` đối với cookie có thuộc tính này | Không có cờ tương đương `HttpOnly` | Không có cờ tương đương `HttpOnly` |
| Thời hạn | Theo phiên hoặc `Max-Age`/`Expires`; còn phụ thuộc trình duyệt | Không có TTL tích hợp; tồn tại tới khi bị xóa/thu hồi/hạn chế | Thường gắn với phiên tab |
| Dung lượng thường gặp | Nhỏ, khoảng vài KB cho mỗi cookie; giới hạn thực tế khác nhau | Thường lớn hơn cookie; quota khác nhau theo trình duyệt | Tương tự, chịu quota và giới hạn trình duyệt |
| Phù hợp | Phiên xác thực, một số lựa chọn cần máy chủ | Tùy chọn giao diện không nhạy cảm, cache nhỏ có thời hạn ứng dụng | Trạng thái giao diện tạm theo tab, không nhạy cảm |
| Rủi ro nổi bật | Theo dõi, CSRF, gửi quá rộng, sai phạm vi/thuộc tính | XSS đọc dữ liệu, tồn tại lâu, script ngoài đọc/gửi | XSS, nhầm phạm vi tab, dữ liệu còn trong phiên |

**Dung lượng và tuổi thọ không phải cam kết cứng.** Quy tắc khoảng 4 KB cho cookie hay vài MB cho Web Storage chỉ là ước lượng phổ biến. Cần kiểm thử trên trình duyệt và môi trường đích, xử lý lỗi `QuotaExceededError` hoặc trường hợp API bị chặn. Không dùng các kho này để lưu dữ liệu lớn hoặc quan trọng mà không có phương án khôi phục.

### 3.1. Những loại dữ liệu nên và không nên lưu

| Nhu cầu | Lựa chọn có thể phù hợp | Lưu ý riêng tư và bảo mật |
|---|---|---|
| Duy trì phiên đăng nhập web | Cookie phiên `HttpOnly; Secure; SameSite` cấu hình phù hợp | Phân quyền server, CSRF, vòng đời phiên, logout và xoay mã phiên vẫn cần thiết |
| Nhớ chế độ sáng/tối | `localStorage` hoặc cookie không nhạy cảm | Không cần gắn với định danh người dùng nếu chỉ lưu cục bộ |
| Chọn tab lọc trong một lượt làm việc | `sessionStorage` hoặc state trong bộ nhớ | Không lưu dữ liệu nhạy cảm hay bí mật |
| Số lượt truy cập dùng cho analytics | Chỉ dùng cơ chế được phê duyệt theo mục đích và cơ sở pháp lý | Giảm định danh, giới hạn thời gian, tôn trọng lựa chọn người dùng |
| Lưu mật khẩu, OTP, private key | **Không lưu vào cả ba cơ chế** | Tránh đặt bí mật vào các kho client phổ thông |
| Lưu access/refresh token của tài khoản | Tránh mặc định đặt vào Web Storage | Đánh giá kiến trúc xác thực; XSS có thể đọc Web Storage, còn cookie có CSRF và các rủi ro khác |
| Lưu hồ sơ sức khỏe, thông tin tài chính chi tiết | Thường không phù hợp với storage client phổ thông | Cần mục đích, giới hạn, bảo mật, kiểm soát phía server và đánh giá rủi ro |

**Không phải cứ localStorage là “an toàn vì chỉ nằm ở máy người dùng”.** Mã JavaScript chạy trong origin của trang có thể đọc dữ liệu và gửi ra mạng nếu được phép; điều này bao gồm một số script bên thứ ba mà website nhúng trực tiếp.

## 4. Vòng đời cookie: từ tạo tới hết hạn

### 4.1. Tạo cookie qua HTTP

Ví dụ phản hồi HTTPS của máy chủ ứng dụng:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque_random_session_id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Content-Type: application/json
```

Trong ví dụ này:

- `__Host-session` là tên cookie phiên. Giá trị thực cần là **mã phiên ngẫu nhiên khó đoán** do máy chủ cấp, không phải email, ID tuần tự hay mật khẩu.
- `Secure` yêu cầu cookie được gửi qua kết nối HTTPS trong phạm vi áp dụng. Không thay thế TLS cho mọi luồng khác.
- `HttpOnly` cấm JavaScript truy cập giá trị cookie qua `document.cookie`; trình duyệt vẫn có thể gửi cookie trong yêu cầu HTTP.
- `SameSite=Lax` hạn chế một số trường hợp gửi cookie từ ngữ cảnh cross-site. Nó hỗ trợ giảm CSRF nhưng **không thay thế** biện pháp chống CSRF cho thao tác thay đổi trạng thái.
- `Path=/` cho biết phạm vi đường dẫn; `Path` không phải một ranh giới phân quyền bảo mật.
- `Max-Age=1800` đề nghị thời gian sống 1.800 giây (30 phút) trong trình duyệt. Thời hạn phía server cũng phải được quản lý.
- Tiền tố `__Host-` yêu cầu cookie được tạo từ ngữ cảnh bảo mật, có `Secure`, `Path=/` và **không khai báo `Domain`**. Tiền tố giúp hạn chế mở rộng cookie ra các host khác trong các trình duyệt hỗ trợ.

Máy chủ thường trả thêm một bản ghi phiên gắn với mã phiên và quyền người dùng trong kho được quản lý. Cookie không nhất thiết tự mang toàn bộ hồ sơ người dùng; **mã phiên ngẫu nhiên** thường chỉ là tham chiếu đến trạng thái phía server.

### 4.2. Cookie phiên và cookie có thời hạn

- **Cookie phiên (*session cookie*):** không khai báo `Max-Age` hoặc `Expires`, thường được giữ đến khi phiên duyệt kết thúc; một số trình duyệt có thể khôi phục phiên sau khi khởi động lại.
- **Cookie có thời hạn (*persistent cookie*):** có `Max-Age` hoặc `Expires`, có thể còn qua nhiều phiên trình duyệt cho tới khi hết hạn hoặc bị xóa/hạn chế.
- **`Max-Age`** biểu diễn thời gian sống tương đối bằng giây, thường được ưu tiên hơn `Expires` khi cùng xuất hiện.
- **`Expires`** dùng mốc thời gian; khác biệt đồng hồ và hành vi trình duyệt khiến không nên coi đây là phương án duy nhất để hết hạn phiên bảo mật.

**Thiết kế quyền riêng tư:** thời hạn cookie nên được xác định từ mục đích. Cookie dùng cho phiên ngắn không nên được giữ vô thời hạn; cookie phục vụ analytics phải có thời gian lưu phù hợp, chính sách gia hạn rõ ràng và quản lý dữ liệu liên quan phía server.

### 4.3. Cookie host-only, Domain và Path

Nếu không đặt `Domain`, cookie thường **host-only**, chỉ áp dụng cho host đã đặt nó.

Nếu đặt `Domain=example.com`, cookie có thể được gửi đến `example.com` và các host con đủ điều kiện như `app.example.com`. Việc mở rộng này có thể tạo thêm đường truy cập hoặc rủi ro nếu các subdomain do các nhóm khác nhau quản lý.

`Path=/billing` khiến cookie chỉ được gửi với những URL khớp phạm vi đường dẫn; nhưng **không được dùng `Path` như biện pháp tách quyền giữa ứng dụng trên cùng host**. Cần tách origin/host và phân quyền server phù hợp khi có ranh giới tin cậy.

### 4.4. SameSite và cookie cross-site

| Giá trị | Ý nghĩa khái quát | Ghi nhớ |
|---|---|---|
| `SameSite=Strict` | Hạn chế gửi cookie trong các yêu cầu bắt nguồn từ site khác | Có thể ảnh hưởng luồng điều hướng tới trang đã đăng nhập |
| `SameSite=Lax` | Cho phép một số trường hợp điều hướng cấp cao cross-site theo phương thức an toàn, nhưng chặn nhiều trường hợp cross-site khác | Không xem là biện pháp CSRF duy nhất; không dùng GET để thực hiện thay đổi trạng thái |
| `SameSite=None` | Cho phép cookie được xét gửi trong ngữ cảnh cross-site | Phải đi kèm `Secure`; việc gửi thực tế còn chịu chính sách chặn/partition của trình duyệt |

Cookie bên thứ ba từng được dùng phổ biến để theo dõi hoạt động giữa các website. Tuy nhiên, khả năng gửi/đọc cookie cross-site **thay đổi theo trình duyệt, thiết lập riêng tư, chế độ duyệt và công nghệ phân vùng**. Đừng xây hệ thống dựa trên giả định rằng mọi trình duyệt sẽ chấp nhận cookie bên thứ ba.

Một số trình duyệt hỗ trợ **cookie phân vùng (partitioned cookie)** cho mục đích nhúng có kiểm soát, với thuộc tính như `Partitioned`. Đây là cơ chế giới hạn phạm vi theo site cấp cao trong ngữ cảnh hỗ trợ, **không phải quyền được theo dõi người dùng mà không thông báo hoặc có cơ sở xử lý phù hợp**. Hãy kiểm tra khả năng hỗ trợ và hành vi thực tế thay vì dựa vào một giá trị header duy nhất.

### 4.5. Xóa cookie

Ví dụ máy chủ hết hạn cookie phiên:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

Việc xóa phải xác định đúng **tên, host/domain và path** đã dùng khi tạo; cookie với cùng tên nhưng khác `Path` hoặc `Domain` có thể vẫn tồn tại. Đồng thời, máy chủ phải **vô hiệu hóa phiên phía server**, vì xóa bản cookie trong một trình duyệt không thu hồi được mã phiên đã bị sao chép hoặc phiên đang tồn tại trên thiết bị khác.

Cookie `HttpOnly` thường cần được xóa qua phản hồi `Set-Cookie` của máy chủ; JavaScript không thể đọc/xử lý giá trị của nó như cookie thông thường.

## 5. Sử dụng localStorage đúng cách

### 5.1. Giao diện JavaScript cơ bản

Ví dụ lưu một tùy chọn giao diện **không nhạy cảm**:

```javascript
const KEY = "ui.theme";

function saveTheme(theme) {
  if (!["light", "dark", "system"].includes(theme)) {
    throw new Error("Unsupported theme");
  }
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // Storage có thể bị chặn hoặc đã đạt quota.
    // Ứng dụng vẫn nên hoạt động với lựa chọn trong bộ nhớ.
  }
}

function readTheme() {
  try {
    const value = localStorage.getItem(KEY);
    return ["light", "dark", "system"].includes(value)
      ? value
      : "system";
  } catch {
    return "system";
  }
}

function clearTheme() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Tùy yêu cầu ứng dụng: ghi nhận lỗi không kèm thông tin nhạy cảm.
  }
}
```

Các phương thức chính:

- `setItem(key, value)`: lưu chuỗi; object cần serialize chủ động, ví dụ `JSON.stringify`.
- `getItem(key)`: đọc chuỗi hoặc `null` nếu không có.
- `removeItem(key)`: xóa đúng một khóa của ứng dụng.
- `clear()`: xóa **mọi khóa** của origin trong kho tương ứng; cẩn trọng vì có thể xóa dữ liệu của chức năng khác cùng origin.

Web Storage **không có thuộc tính TTL tích hợp**. Nếu dữ liệu chỉ nên sống bảy ngày, ứng dụng phải lưu mốc thời gian và kiểm tra mỗi khi đọc; đồng thời lưu ý dữ liệu có thể bị trình duyệt xóa sớm hơn.

### 5.2. Ví dụ dữ liệu có hạn dùng do ứng dụng quy định

```javascript
const PREF_KEY = "dashboard.filters.v1";
const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;

function writeFilters(filters) {
  const record = {
    expiresAt: Date.now() + MAX_AGE_MS,
    value: filters
  };
  try {
    localStorage.setItem(PREF_KEY, JSON.stringify(record));
  } catch {
    // Không phụ thuộc hoàn toàn vào storage để ứng dụng hoạt động.
  }
}

function readFilters() {
  try {
    const raw = localStorage.getItem(PREF_KEY);
    if (!raw) return null;

    const record = JSON.parse(raw);
    if (
      typeof record.expiresAt !== "number" ||
      record.expiresAt <= Date.now()
    ) {
      localStorage.removeItem(PREF_KEY);
      return null;
    }
    return record.value;
  } catch {
    // Dữ liệu lỗi schema hoặc storage không khả dụng.
    return null;
  }
}
```

Đây là **TTL logic ở lớp ứng dụng**, không bảo đảm trình duyệt sẽ tự xóa khóa đúng thời điểm hết hạn. Với dữ liệu cá nhân, cơ chế chỉ kiểm tra khi người dùng quay lại có thể chưa đáp ứng yêu cầu xóa theo lịch: cần chọn giải pháp lưu trữ thích hợp và quy trình xóa tương ứng.

### 5.3. sessionStorage dành cho điều gì?

```javascript
// Trạng thái tạm của một bước giao diện, không chứa bí mật.
sessionStorage.setItem("wizard.step", "2");

const step = sessionStorage.getItem("wizard.step") ?? "1";

sessionStorage.removeItem("wizard.step");
```

`sessionStorage` có thể hỗ trợ giữ trạng thái trang nhiều bước khi tải lại. Nó **không tự biến mất sau thời gian đăng xuất** nếu tab vẫn tồn tại và ứng dụng không xóa. Cũng không nên dùng nó để cất mật khẩu hay token chỉ vì tên có chữ “session”.

### 5.4. Khác biệt giữa cùng site và cùng origin

Xét ba trang:

- `https://app.example.com`
- `https://api.example.com`
- `https://app.example.com/settings`

Hai trang đầu **khác origin**, nên không chia sẻ trực tiếp `localStorage` qua API thường. Trang đầu và trang thứ ba **cùng origin**, nên có thể dùng chung các khóa `localStorage` dù đường dẫn khác nhau. Không có thuộc tính tương tự `Path=/settings` để chia kho localStorage theo thư mục.

Vì vậy, nếu nhiều ứng dụng không cùng ranh giới tin cậy đang chạy trên **cùng origin**, chúng có thể đụng tên khóa hoặc đọc dữ liệu mà ứng dụng khác lưu. Việc phân tách dịch vụ bằng đường dẫn URL **không tạo phân tách quyền đọc Web Storage**.

## 6. Các rủi ro bảo mật cần hiểu

### 6.1. XSS và Web Storage

**Cross-site scripting (XSS)** là trường hợp mã JavaScript không đáng tin cậy được thực thi trong ngữ cảnh trang. Nếu xảy ra, mã đó có thể đọc `localStorage`, `sessionStorage` và các cookie không có `HttpOnly` mà trang có quyền truy cập, sau đó gửi dữ liệu đi.

Ví dụ một website giữ access token trong `localStorage`: nếu có XSS, token có thể bị lấy và sử dụng ngoài trình duyệt. Cookie `HttpOnly` có thể **ngăn JavaScript đọc trực tiếp giá trị cookie**, nhưng **không chặn mọi tác động của XSS**: mã độc vẫn có thể thao tác trên trang hoặc gửi yêu cầu được trình duyệt đính kèm cookie.

Các biện pháp phù hợp gồm: mã hóa đầu ra/escape theo ngữ cảnh, tránh chèn HTML không tin cậy, kiểm tra thư viện, dùng Content Security Policy như phòng vệ bổ sung, giảm quyền/tuổi thọ phiên và thiết kế cơ chế xác thực phù hợp. Không có một cờ cookie nào thay thế được bảo vệ trước XSS.

### 6.2. CSRF và cookie tự gửi

**Cross-site request forgery (CSRF)** lợi dụng việc trình duyệt có thể tự gửi cookie xác thực trong yêu cầu đến website đích, khiến người dùng bị dụ kích hoạt một hành động không mong muốn.

Để giảm rủi ro:

- Chọn `SameSite` hợp lý nhưng không phụ thuộc duy nhất vào thuộc tính này.
- Dùng token chống CSRF hoặc cơ chế tương đương phù hợp với kiến trúc.
- Kiểm tra `Origin`/`Referer` khi phù hợp; không coi đây là giải pháp độc lập cho mọi trường hợp.
- Không dùng request GET cho thao tác cập nhật, xóa hoặc tạo giao dịch có tác dụng phụ.
- Cấu hình CORS và chế độ gửi credentials có chủ đích.

**Đánh đổi:** lưu token trong Web Storage tránh hành vi cookie tự gửi, nhưng có nguy cơ đọc qua XSS; cookie `HttpOnly` giảm nguy cơ đọc giá trị từ JavaScript nhưng cần xử lý CSRF và quản lý phiên. Lựa chọn phải dựa trên kiến trúc xác thực, mô hình đe dọa và quy trình vận hành.

### 6.3. Cookie không nên chứa mật khẩu hoặc dữ liệu hồ sơ

Một cookie được mã hóa hoặc ký số vẫn có thể lộ **metadata**, được lặp lại nhiều lần khi gửi HTTP và tồn tại trên thiết bị. Nếu ứng dụng đặt dữ liệu cá nhân chi tiết ngay trong cookie, nó làm tăng diện tích rò rỉ qua log, proxy, trình duyệt và hệ thống bên thứ ba. Nên giảm giá trị cookie xuống mã phiên tối thiểu trong nhiều ứng dụng web.

**Đừng đưa token nhạy cảm vào URL.** URL có thể đi vào history, referrer, access log và công cụ phân tích. Nếu hệ thống có mã xác thực dùng một lần trong link, cần quản lý độ sống ngắn, mục đích, thu hồi và tránh ghi log/thu thập không cần thiết.

### 6.4. Third-party script có thể thấy gì?

Một thư viện phân tích được nhúng qua thẻ `<script>` truyền thống thường chạy trong ngữ cảnh **origin của trang nhúng**. Nếu website cấp quyền chạy JavaScript cho mã đó, thư viện có thể đọc những khóa `localStorage` mà JavaScript của trang được đọc, trừ khi thiết kế và kiểm soát khác hạn chế hành vi này.

Ngược lại, nội dung chạy trong **iframe khác origin** có giới hạn truy cập khác và có thể chịu chính sách chặn/phân vùng riêng. Không nên suy luận “mã tải từ tên miền khác thì không thể đọc localStorage của website”; điều quan trọng là **mã thực thi trong ngữ cảnh nào**.

## 7. Cookie, tracking và analytics

### 7.1. Các mục đích khác nhau

| Nhóm mục đích | Ví dụ | Câu hỏi quyền riêng tư |
|---|---|---|
| **Chức năng cần thiết** | Phiên đăng nhập, cân bằng tải, bảo mật, lưu lựa chọn bảo vệ quyền riêng tư | Có cần thiết thật sự và tối thiểu cho chức năng người dùng yêu cầu không? |
| **Tùy chọn người dùng** | Ngôn ngữ, chế độ hiển thị, cấu hình giao diện | Lựa chọn có thể lưu cục bộ, không gắn định danh không? |
| **Analytics/đo lường** | Số lượt xem, luồng thao tác, nguồn truy cập, đánh giá chuyển đổi | Có cần mã định danh dài hạn hoặc dữ liệu mức cá nhân không? |
| **Cá nhân hóa** | Gợi ý nội dung, nhớ hành vi sử dụng | Đã minh bạch phạm vi dữ liệu và khả năng phản đối/rút lựa chọn chưa? |
| **Quảng cáo/retargeting** | Đo hiệu quả chiến dịch, theo dõi giữa nhiều site | Có cơ sở xử lý phù hợp, kiểm soát bên nhận và khả năng hạn chế theo dõi không? |

Tên cookie **không tự xác định mục đích**. Một cookie có thể chỉ lưu theme; cookie khác có thể chứa mã theo dõi tồn tại nhiều tháng. LocalStorage cũng có thể chứa một mã analytics độc nhất được script đọc và gửi ra mạng; việc không gửi tự động qua HTTP **không khiến theo dõi bằng localStorage trở nên ít nhạy cảm hơn về mặt mục đích**.

### 7.2. First-party và third-party

**First-party** mô tả ngữ cảnh website người dùng đang truy cập và công nghệ gắn với ngữ cảnh đó. **Third-party** thường chỉ công nghệ hoặc dịch vụ thuộc bên khác được nhúng và có thể tham gia xử lý dữ liệu.

Tuy nhiên, **phân loại theo tên miền không đủ để kết luận quyền riêng tư**. Một mã định danh phân tích do chính website đặt (first-party) vẫn có thể dùng để theo dõi nhiều hành vi; một bên thứ ba có thể xử lý dữ liệu máy chủ thu thập ngay cả khi không đặt cookie third-party.

Các biện pháp bảo vệ trình duyệt đối với cookie bên thứ ba có thể thay đổi theo sản phẩm, phiên bản, chế độ riêng tư và chính sách của người dùng. Do đó, sản phẩm phân tích không nên dựa duy nhất vào cookie cross-site. Và không nên cố dùng kỹ thuật fingerprinting để vòng qua lựa chọn quyền riêng tư của người dùng.

### 7.3. Tracking không chỉ nằm trong cookie

Theo dõi có thể diễn ra qua:

- ID lưu trong `localStorage` hoặc IndexedDB.
- SDK gửi sự kiện từ trang hoặc ứng dụng đến một máy chủ analytics.
- Pixel theo dõi và URL có tham số chiến dịch.
- Địa chỉ IP, user-agent và thông tin trình duyệt.
- Kết hợp nhiều tín hiệu để nhận diện hoặc liên kết thiết bị (*fingerprinting*).
- Phân tích phía máy chủ đối với hành vi đã thu thập ở phía client.

Vì thế, **xóa cookie không tự động dừng tracking** nếu mã analytics vẫn gửi sự kiện, server vẫn giữ mã định danh, hoặc các kênh khác còn thu thập. Quản lý quyền riêng tư phải bao phủ **toàn bộ cơ chế thu thập và luồng chia sẻ**.

## 8. Thiết kế quyền lựa chọn và sự đồng ý

Việc xử lý dữ liệu cần có **mục đích cụ thể và cơ sở phù hợp theo pháp luật áp dụng**. Với một số loại công nghệ lưu/đọc thông tin thiết bị hoặc analytics/advertising, tổ chức có thể phải xin sự đồng ý trước khi sử dụng; các ngoại lệ cho chức năng thực sự cần thiết và chi tiết về tiêu chuẩn đồng ý phụ thuộc vào pháp luật từng nơi.

Không có quy tắc pháp lý chung toàn cầu rằng mọi cookie đều cần banner, cũng không có quy tắc rằng thay cookie bằng `localStorage` sẽ tránh nghĩa vụ. Nghĩa vụ thường liên quan đến **mục đích, loại thông tin, hành vi truy cập thiết bị và hệ thống nhận dữ liệu**.

### 8.1. Luồng đề xuất theo Privacy by Design

```mermaid
flowchart TD
    A["Người dùng vào website"] --> B["Tải chức năng cần thiết, không bật tracking tùy chọn"]
    B --> C["Đọc lựa chọn riêng tư còn hiệu lực nếu có"]
    C --> D{"Đã có lựa chọn hợp lệ?"}
    D -- "Chưa" --> E["Giải thích mục đích và cho phép chọn"]
    E --> F["Lưu lựa chọn và phiên bản thông báo"]
    D -- "Rồi" --> G["Áp dụng đúng lựa chọn"]
    F --> G
    G --> H{"Analytics được phép?"}
    H -- "Có" --> I["Khởi tạo analytics đã phê duyệt"]
    H -- "Không" --> J["Không khởi tạo hoặc gửi analytics tùy chọn"]
    I --> K["Cho phép xem/sửa/rút lựa chọn"]
    J --> K
    K --> L["Khi thay đổi: dừng xử lý, dọn dữ liệu phù hợp, cập nhật máy chủ"]
```

Các nguyên tắc thiết kế:

1. **Minh bạch trước khi lựa chọn:** giải thích nhóm mục đích, loại dữ liệu, đối tác, thời gian lưu và cách thay đổi.
2. **Tách theo mục đích:** chức năng thiết yếu khác analytics, marketing và cá nhân hóa. Không gộp mọi mục đích tùy chọn vào một lựa chọn không rõ nghĩa.
3. **Không kích hoạt sớm:** nếu một hoạt động cần đồng ý trước, đừng tải SDK/ghi ID/gửi sự kiện trước khi có lựa chọn hợp lệ.
4. **Cho phép từ chối/rút lại:** thiết kế truy cập lại cài đặt riêng tư dễ dàng, thực thi trên các nguồn thu thập liên quan.
5. **Lưu trạng thái tối thiểu:** chỉ lưu thông tin đủ để áp dụng lựa chọn; không dùng bản ghi lựa chọn làm mã theo dõi mới.
6. **Dọn dữ liệu có phạm vi:** xóa cookie/storage của mục đích đã ngừng nếu phù hợp và xử lý dữ liệu đã lưu ở server hoặc bên nhận theo chính sách, nghĩa vụ và yêu cầu của người dùng.
7. **Kiểm tra theo phiên bản:** khi danh sách đối tác hoặc mục đích thay đổi đáng kể, xem xét cần hiển thị lại thông báo hoặc xin lựa chọn mới.

### 8.2. Ví dụ mã: chỉ khởi tạo analytics khi được cho phép

Đây là **mẫu kiến trúc minh họa**, dùng các hàm `startApprovedAnalytics` và `stopApprovedAnalytics` làm điểm tích hợp do sản phẩm triển khai. Việc lưu lựa chọn trong localStorage chỉ là một phần của quy trình; nếu có nghĩa vụ lưu bằng chứng, thông báo hoặc đồng bộ server, phải bổ sung phù hợp.

```javascript
const CONSENT_KEY = "privacy.choice.v1";
const NOTICE_VERSION = "2026-01";

function readChoice() {
  try {
    const raw = localStorage.getItem(CONSENT_KEY);
    if (!raw) return null;
    const choice = JSON.parse(raw);

    if (
      choice.noticeVersion !== NOTICE_VERSION ||
      typeof choice.analytics !== "boolean"
    ) {
      return null;
    }
    return choice;
  } catch {
    return null;
  }
}

function saveChoice(analyticsAllowed) {
  const choice = {
    noticeVersion: NOTICE_VERSION,
    analytics: Boolean(analyticsAllowed),
    updatedAt: new Date().toISOString()
  };
  try {
    localStorage.setItem(CONSENT_KEY, JSON.stringify(choice));
  } catch {
    // Không tự suy ra "đồng ý" khi không lưu được lựa chọn.
    // Cần fallback phù hợp để người dùng vẫn thực thi được lựa chọn.
  }
  applyChoice(choice);
}

function applyChoice(choice) {
  if (choice && choice.analytics === true) {
    startApprovedAnalytics(); // chỉ chạy SDK đã phê duyệt
  } else {
    stopApprovedAnalytics();  // phải dừng gửi sự kiện thực sự
  }
}

// Khi khởi tạo ứng dụng:
applyChoice(readChoice());

// Khi người dùng chọn:
document.querySelector("#allow-analytics")
  .addEventListener("click", () => saveChoice(true));
document.querySelector("#reject-analytics")
  .addEventListener("click", () => saveChoice(false));
```

**Lưu ý bắt buộc khi triển khai thật:**

- Mã SDK tùy chọn **không được thực thi hoặc thu thập trước** thời điểm kiểm tra lựa chọn, nếu hoạt động đòi hỏi đồng ý trước. Đoạn ví dụ giả định `startApprovedAnalytics` chỉ nạp SDK tại thời điểm cần.
- Khi rút lựa chọn, `stopApprovedAnalytics` phải thực sự ngừng thu thập, xử lý cookie/ID analytics đang tồn tại và ngừng gửi dữ liệu từ những kênh khác (bao gồm cơ chế server nếu thuộc phạm vi). Không phải thư viện nào cũng hỗ trợ dừng/xóa, nên cần rà soát tính năng cụ thể.
- Nếu lưu lựa chọn thất bại, **không mặc định kích hoạt analytics**. Phải có cơ chế fallback đủ để người dùng thực hiện và duy trì lựa chọn.
- `NOTICE_VERSION` phải phản ánh phiên bản thông báo thực tế và trạng thái lựa chọn. Mốc ngày `2026-01` chỉ là ví dụ ký hiệu, không hàm ý yêu cầu pháp lý.
- Nếu người dùng dùng nhiều thiết bị hoặc đã đăng nhập, có thể cần đồng bộ/cập nhật lựa chọn phía server theo quyền và chính sách. Một khóa localStorage trên một thiết bị không điều khiển mọi luồng xử lý toàn hệ thống.
- “Không còn cookie” không đồng nghĩa “đã xóa dữ liệu lịch sử”. Cần xác định phạm vi yêu cầu rút đồng ý/xóa dữ liệu theo pháp luật, thỏa thuận xử lý và chính sách lưu giữ.

### 8.3. Các câu hỏi quản trị cần trả lời

- Có thật sự cần lưu **ID ổn định** để đếm số lượt truy cập hay có thể dùng số liệu gộp, rút gọn thời gian hoặc phương pháp giảm dữ liệu?
- Nếu thêm đối tác phân tích, luồng dữ liệu, quyền truy cập và trách nhiệm xóa có thay đổi không?
- Có thể thực hiện **lựa chọn không tham gia** mà chức năng chính vẫn hoạt động không?
- Lựa chọn được lưu ở đâu, ai truy cập, sau bao lâu được xem xét lại?
- Người dùng có thể xem, thay đổi hoặc yêu cầu xóa dữ liệu được liên kết với mình bằng quy trình nào?
- Tổ chức đã cân nhắc **đánh giá tác động quyền riêng tư** khi thu thập theo dõi quy mô lớn, nhạy cảm hoặc kết hợp nhiều nguồn chưa?

## 9. Thiết kế thời hạn lưu giữ, xóa và đồng bộ

Dữ liệu phía trình duyệt có thể bị xóa chủ động, tự hết hạn hoặc không còn truy cập được. Nhưng những dữ liệu đã **gửi lên máy chủ** sống trong một vòng đời khác.

| Thành phần | Hành động khi kết thúc mục đích | Giới hạn cần lưu ý |
|---|---|---|
| Cookie phiên | Hết hạn cookie và vô hiệu hóa phiên server | Xóa cookie ở một browser không thu hồi bản sao mã phiên đã lộ |
| Cookie analytics | Dừng ghi/gửi và xóa đúng cookie thuộc mục đích | Có thể có cookie cùng tên khác path/domain hoặc thuộc đối tác |
| `localStorage` | Xóa đúng khóa hoặc namespace của ứng dụng | Xóa trên một origin/trình duyệt không xóa dữ liệu ở origin/thiết bị khác |
| `sessionStorage` | Xóa khi kết thúc luồng/đăng xuất nếu cần | Đóng tab không thay thế quản lý dữ liệu phía server |
| Server-side event log | Giới hạn thời hạn, quyền truy cập và xóa/anonymize theo quy trình | Log, index, snapshot, backup, nhà cung cấp có lịch lưu khác nhau |
| SDK/đối tác analytics | Dừng gửi, thu hồi định danh và phối hợp yêu cầu liên quan | Dữ liệu đã gửi đi không biến mất chỉ vì client đã xóa cookie |

**Xóa đúng khóa.** Tránh gọi `localStorage.clear()` bừa bãi nếu các chức năng độc lập chia sẻ origin. Tương tự, không thể dùng JavaScript của một website để xóa mọi cookie HttpOnly hay mọi dữ liệu mà một đối tác đã lưu trên origin riêng của họ.

Cần có **data inventory** cho từng mục đích: tên cookie/khóa, origin hoặc domain, nơi gửi tiếp, thời hạn, chủ hệ thống, quyền truy cập, cách xóa và bản sao lưu. Bảng kiểm kê này giúp xử lý quyền chủ thể dữ liệu và thay đổi nền tảng analytics mà không bỏ sót dòng dữ liệu.

## 10. Kiểm tra thực tế bằng Developer Tools

Một quy trình quan sát thủ công giúp phát hiện khác biệt giữa thiết kế và hành vi thật của website.

1. Mở website thử nghiệm trong phiên trình duyệt sạch; mở công cụ phát triển và phần **Storage/Application** (tên mục tùy trình duyệt).
2. Kiểm tra **Cookies**: tên, domain, path, thời hạn và cờ `Secure`, `HttpOnly`, `SameSite`; lưu ý chỉ các cookie được phép mới hiển thị qua `document.cookie`.
3. Kiểm tra **Local Storage** và **Session Storage** theo origin. Đảm bảo không có mật khẩu, access token hoặc dữ liệu nhạy cảm không cần thiết.
4. Ở phần **Network**, quan sát header `Set-Cookie` trong phản hồi và `Cookie` trong yêu cầu; kiểm tra các request gửi đến hệ thống analytics và bên thứ ba.
5. Khi chưa chấp thuận analytics tùy chọn, xác minh **không gửi sự kiện analytics** và không tạo mã định danh thuộc mục đích đó.
6. Chọn cho phép analytics: kiểm tra đúng SDK, cookie/khóa, sự kiện, thời hạn và endpoint được dùng.
7. Rút lựa chọn: kiểm tra dừng gửi, xóa đúng cookie/khóa và xử lý dữ liệu server/đối tác theo yêu cầu thiết kế.
8. Tải lại trang, đóng/mở tab hoặc trình duyệt, đổi origin/subdomain và thử chế độ riêng tư để xem hành vi tồn tại thực tế.
9. Xác minh logout thu hồi phiên phía server và các yêu cầu cũ không còn quyền truy cập, kể cả khi mã phiên đã được sao chép trong môi trường thử nghiệm.
10. Lặp lại trên nhóm trình duyệt được hỗ trợ, gồm trường hợp hạn chế cookie third-party hoặc chặn storage.

**Không sử dụng thông tin cá nhân thật hoặc token hoạt động trong bài kiểm thử.** Dùng tài khoản thử nghiệm, các giá trị giả và endpoint dành riêng cho môi trường kiểm tra.

### 10.1. Ma trận ca kiểm thử đề xuất

| Tình huống | Kết quả mong đợi |
|---|---|
| Lần đầu vào trang, chưa chọn tùy chọn | Chỉ chức năng thiết yếu hoạt động; không gửi analytics tùy chọn nếu cần đồng ý trước |
| Chọn từ chối | Không tạo hoặc gửi ID analytics; có thể mở lại cài đặt |
| Chọn đồng ý | Chỉ các mục đích đã chọn được bật; thời hạn, người nhận đúng |
| Rút đồng ý sau khi đã có dữ liệu | Dừng gửi tiếp, xóa/điều chỉnh client và xử lý server/đối tác theo phạm vi |
| Tải lại trang | Lựa chọn có hiệu lực được áp dụng lại, không kích hoạt SDK sớm |
| Mở tab khác cùng origin | `localStorage` thường dùng chung; `sessionStorage` có phạm vi tab |
| Mở subdomain khác | Không đọc trực tiếp localStorage của origin cũ |
| Chặn cookie third-party | Chức năng chính vẫn có cách hoạt động phù hợp; không phụ thuộc tuyệt đối vào tracking cross-site |
| Gây XSS trong môi trường kiểm thử có kiểm soát | Không có bí mật được lưu trong Web Storage; kiểm soát XSS và phiên bảo vệ phù hợp |
| Logout | Phiên phía server bị vô hiệu; cookie hết hạn; không giữ dữ liệu cá nhân không cần thiết |

## 11. Tình huống thực hành: website thương mại điện tử

Một website cần ba khả năng:

1. Giữ phiên đăng nhập để xem đơn hàng.
2. Nhớ người dùng chọn giao diện tối.
3. Đo lượt xem sản phẩm và chiến dịch marketing.

**Thiết kế A — dùng localStorage cho tất cả:** website lưu access token, email, theme và mã theo dõi lâu dài trong `localStorage`. Cách này dễ viết nhưng làm tăng hậu quả nếu JavaScript bị chèn mã độc; mã theo dõi và email có thể liên kết hành vi lâu dài. Việc dùng localStorage thay cookie **không thay đổi bản chất mục đích theo dõi**.

**Thiết kế B — tách theo mục đích và tối thiểu hóa:**

- Phiên đăng nhập dùng cookie phiên có `Secure`, `HttpOnly`, `SameSite` phù hợp, ID phiên ngẫu nhiên và cơ chế hết hạn/thu hồi server. Có phòng vệ XSS, CSRF và phân quyền server.
- Chế độ tối dùng khóa `ui.theme=dark` trong `localStorage`, không cần gắn vào ID tài khoản nếu chưa có yêu cầu đồng bộ.
- Analytics chỉ được bật khi đã xác định mục đích, cơ sở xử lý phù hợp và lựa chọn người dùng nếu cần. Ưu tiên chỉ số tổng hợp và hạn chế mã định danh kéo dài.
- Marketing được điều khiển riêng với analytics nếu hai mục đích khác nhau, tránh đánh đồng đồng ý “đo lường” với đồng ý “quảng cáo”.
- Quy trình rút lựa chọn dừng mọi luồng thu thập liên quan và xử lý ID/dữ liệu đã có, không chỉ gọi `document.cookie` để xóa một cookie.
- Bộ phận sản phẩm duy trì danh sách công nghệ, đối tác nhận, thời hạn lưu giữ, kênh yêu cầu xóa và đánh giá rủi ro khi thay đổi SDK.

**Kết quả mong đợi:** hệ thống vẫn thực hiện được ba chức năng theo đúng mức dữ liệu cần thiết, đồng thời giảm nguy cơ rò rỉ bí mật và tạo điều kiện minh bạch, quản lý chia sẻ và thực hiện quyền riêng tư.

## 12. Ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Cookie chỉ dành cho quảng cáo.” | Cookie cũng được dùng cho phiên, bảo mật, chức năng và lựa chọn người dùng. |
| “localStorage không gửi HTTP nên không thể theo dõi.” | JavaScript hoặc SDK có thể đọc rồi gửi dữ liệu chủ động; việc theo dõi phụ thuộc mục đích và luồng xử lý. |
| “sessionStorage an toàn để lưu token vì chỉ sống trong tab.” | Mã JavaScript có quyền trong origin vẫn đọc được; XSS vẫn là rủi ro. |
| “Cookie HttpOnly làm trang miễn nhiễm XSS.” | HttpOnly cản đọc cookie qua JavaScript, nhưng XSS vẫn có thể tương tác với trang và gửi yêu cầu có cookie. |
| “SameSite=Lax hoặc Strict là đủ chống CSRF.” | Cần thiết kế hành động an toàn, kiểm soát phía server và cơ chế chống CSRF thích hợp. |
| “Xóa cookie đồng nghĩa xóa mọi dữ liệu cá nhân.” | Dữ liệu đã gửi lên máy chủ/đối tác, log và bản sao cần được xử lý riêng. |
| “Cookie của website mình luôn được chấp nhận.” | Cơ chế chặn, phân vùng, lựa chọn người dùng và trình duyệt có thể thay đổi hành vi. |
| “Đưa cookie vào banner là đủ tuân thủ.” | Cần mục đích, cơ sở xử lý, minh bạch, lựa chọn hợp lệ khi cần, giới hạn chia sẻ/lưu giữ và xử lý quyền chủ thể. |
| “Đặt cookie thành mã băm là dữ liệu đã ẩn danh.” | Mã băm hoặc ID ổn định vẫn có thể bị đối chiếu, liên kết và sử dụng để nhận diện trong bối cảnh cụ thể. |

## 13. Checklist thiết kế Cookie và Web Storage

- [ ] Đã xác định **mục đích** của từng cookie, khóa localStorage/sessionStorage và luồng SDK liên quan.
- [ ] Đã phân biệt chức năng cần thiết với analytics, cá nhân hóa, marketing và các mục đích tùy chọn.
- [ ] Đã **giảm thu thập**: không cất mật khẩu, token nhạy cảm, dữ liệu cá nhân không cần thiết trong Web Storage.
- [ ] Cookie phiên có `Secure`, `HttpOnly`, `SameSite` phù hợp, phạm vi domain/path và thời hạn tối thiểu cần thiết.
- [ ] Đã quản lý thu hồi phiên phía server, chống XSS/CSRF và phân quyền API.
- [ ] Đã kiểm soát script bên thứ ba; hiểu khả năng đọc dữ liệu theo **ngữ cảnh thực thi**, không chỉ theo tên miền tải mã.
- [ ] Đã đánh giá liệu một công nghệ theo dõi cần đồng ý hoặc cơ sở pháp lý nào khác theo bối cảnh áp dụng.
- [ ] Các công nghệ tùy chọn không được bật trước khi đáp ứng yêu cầu lựa chọn/cơ sở xử lý.
- [ ] Người dùng có thể xem và thay đổi lựa chọn; việc rút lại có hiệu lực trên các kênh thu thập liên quan.
- [ ] Đã xác định TTL, cách xóa trên từng trình duyệt/origin và việc xử lý dữ liệu phía máy chủ, log, đối tác.
- [ ] Đã kiểm thử bằng DevTools với thao tác từ chối, cho phép, rút lại, logout và các chế độ hạn chế lưu trữ.
- [ ] Đã có tài liệu kiểm kê và xem xét đánh giá tác động quyền riêng tư khi tracking có rủi ro đáng kể.

## 14. Tự kiểm tra

**Câu 1.** Ứng dụng lưu mã phiên trong `localStorage` vì “trình duyệt không tự gửi lên server”. Điều này có loại bỏ mọi nguy cơ chiếm phiên không?

**Gợi ý:** Không. Nếu có XSS, JavaScript độc hại có thể đọc mã phiên và gửi đi. Cần thiết kế cơ chế phiên và kiểm soát XSS phù hợp.

**Câu 2.** Vì sao `HttpOnly` hữu ích với cookie phiên nhưng vẫn cần bảo vệ CSRF?

**Gợi ý:** HttpOnly ngăn JavaScript đọc giá trị cookie, nhưng trình duyệt vẫn có thể tự gửi cookie trong các request phù hợp; CSRF khai thác cơ chế tự gửi này.

**Câu 3.** Một SDK analytics ghi ID vào localStorage và gửi sự kiện khi trang mở. Tổ chức xóa toàn bộ cookie marketing khi người dùng từ chối. Hành vi tracking đã dừng chưa?

**Gợi ý:** Chưa chắc. SDK có thể vẫn đọc ID localStorage và tiếp tục gửi sự kiện. Phải kiểm soát cả SDK, kho ID và dữ liệu đã xử lý phía server/đối tác.

**Câu 4.** `https://app.example.com` có thể đọc `localStorage` của `https://api.example.com` chỉ vì cùng “example.com” không?

**Gợi ý:** Không theo API Web Storage thông thường. Hai trang khác **origin** do host khác nhau. Phạm vi cookie theo domain và tiêu chí `SameSite` là khái niệm riêng.

**Câu 5.** Khi người dùng logout, thao tác `document.cookie = "session=; Max-Age=0"` có bảo đảm xóa mọi phiên không?

**Gợi ý:** Không. Cookie có thể có path/domain khác hoặc `HttpOnly`; quan trọng hơn, server phải vô hiệu phiên và xử lý các mã phiên tồn tại trên thiết bị khác theo thiết kế.

**Câu 6.** Có nên dùng một khóa `consent=true` duy nhất cho analytics và quảng cáo?

**Gợi ý:** Không nên nếu đây là các mục đích khác nhau có lựa chọn khác nhau. Cần phản ánh mục đích minh bạch, hiệu lực lựa chọn và phiên bản thông báo.

### Ghi nhớ cốt lõi

**Cookie là cơ chế lưu trạng thái có thể tự đi theo yêu cầu HTTP; localStorage/sessionStorage là kho dữ liệu JavaScript theo origin và phạm vi phiên tương ứng.** Không cơ chế nào tự bảo đảm bảo mật, ẩn danh hoặc tuân thủ quyền riêng tư. Lựa chọn đúng bắt đầu từ **mục đích, dữ liệu tối thiểu, phạm vi người đọc/nhận, thời hạn và khả năng xóa**, rồi mới đến API lưu trữ. Với tracking và analytics, cần quản lý **luồng dữ liệu thực tế, công nghệ bên thứ ba và quyền lựa chọn của người dùng** trong toàn bộ vòng đời.
