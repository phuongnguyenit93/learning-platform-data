# Session cookie và persistent cookie

Trong chương **Cookie, tracking và analytics**, câu hỏi quan trọng không chỉ là «cookie sống được bao lâu?» mà còn là **cookie phục vụ mục đích gì, cho phép ai nhận diện người dùng, được chia sẻ với những bên nào, và khi nào dữ liệu phải được xóa?** Một cookie có tuổi thọ ngắn vẫn có thể được dùng để theo dõi; một cookie tồn tại lâu có thể phục vụ tính năng hợp lệ. Đánh giá quyền riêng tư vì vậy phải kết hợp thời hạn, nội dung, cách sử dụng và phạm vi chia sẻ.

Bài học thuộc mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**: bảo vệ dữ liệu cá nhân xuyên suốt vòng đời, áp dụng Privacy by Design, tối thiểu hóa dữ liệu, minh bạch với người dùng, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **session cookie** và **persistent cookie** dựa trên thuộc tính thời hạn trong HTTP.
2. Giải thích vì sao *thời hạn cookie* khác *thời hạn phiên xác thực trên máy chủ* và *mục đích theo dõi*.
3. Đọc, thiết kế và xóa cookie có các thuộc tính `Expires`, `Max-Age`, `Secure`, `HttpOnly`, `SameSite`, `Path` và `Domain`.
4. Chọn chính sách cookie thích hợp cho đăng nhập, «ghi nhớ tôi», giỏ hàng, tùy chọn giao diện và analytics.
5. Kiểm tra sự đồng ý (nếu cần), khả năng rút lại, phân quyền, thời hạn lưu và nguy cơ liên kết danh tính qua các lần truy cập.

## 2. Cookie là gì?

**HTTP cookie** là một cặp tên–giá trị cùng các thuộc tính do máy chủ yêu cầu trình duyệt lưu qua header `Set-Cookie` (hoặc được tạo bằng các API được phép ở phía trình duyệt). Khi thỏa điều kiện gửi, trình duyệt đính kèm cookie vào header `Cookie` của yêu cầu HTTP tiếp theo.

Ví dụ một luồng đơn giản:

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant S as Máy chủ
    U->>S: POST /login
    S-->>U: 200 OK + Set-Cookie: session_id=...; HttpOnly; Secure
    Note over U: Trình duyệt lưu cookie theo thuộc tính
    U->>S: GET /account + Cookie: session_id=...
    S-->>U: 200 OK (kiểm tra phiên tại máy chủ)
```

Cookie chỉ là **phương tiện lưu và gửi dữ liệu**. Nó có thể lưu ID phiên, tùy chọn ngôn ngữ hoặc một ID dùng cho phân tích; cookie tự nó không xác nhận người dùng có quyền truy cập. Việc xác thực, phân quyền và hủy phiên phải được kiểm tra ở hệ thống phía máy chủ.

### 2.1. Một cookie gồm những gì?

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `__Host-session`: tên cookie với tiền tố `__Host-` nhằm hạn chế phạm vi khai báo khi được trình duyệt hỗ trợ và thực thi đúng quy tắc.
- `RANDOM_OPAQUE_VALUE`: giá trị minh họa; trên hệ thống thật dùng mã khó đoán và có kiểm soát vòng đời.
- `Path=/`: đường dẫn mà cookie được áp dụng; không phải ranh giới bảo mật thay cho phân quyền.
- `Secure`: yêu cầu gửi qua kết nối an toàn theo cơ chế cookie của trình duyệt; không mã hóa nội dung cookie.
- `HttpOnly`: ngăn JavaScript truy cập giá trị qua `document.cookie`; không ngăn cookie tự được gửi cùng HTTP request.
- `SameSite=Lax`: giới hạn một số tình huống cookie được gửi trong yêu cầu khác site, hỗ trợ giảm một phần nguy cơ CSRF.

Cookie trên **không có `Expires` hoặc `Max-Age`**, nên được xếp là session cookie. Chi tiết về thời hạn được giải thích ở phần sau.

## 3. Session cookie: gắn với phiên hoạt động của trình duyệt

**Session cookie** là cookie không được khai báo thời hạn tồn tại cố định bằng `Expires` hoặc `Max-Age`. Theo mô hình cookie của trình duyệt, nó thường được giữ đến khi phiên trình duyệt kết thúc.

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=7Qj_example_random; Path=/; Secure; HttpOnly; SameSite=Lax
```

### Đặc điểm

- Không có mốc thời gian hết hạn được khai báo qua `Max-Age` hay `Expires`.
- Thích hợp cho thông tin cần lưu trong quá trình người dùng sử dụng trình duyệt, ví dụ mã phiên đăng nhập hoặc trạng thái tạm thời.
- Thường bị xóa khi phiên trình duyệt kết thúc, **nhưng không được giả định cứ đóng cửa sổ hoặc khởi động lại trình duyệt là chắc chắn đã xóa**. Các chức năng khôi phục phiên có thể giữ lại cookie phiên.
- Có thể bị xóa sớm hơn do người dùng, chính sách trình duyệt, chế độ riêng tư, giới hạn tài nguyên hoặc cơ chế phòng chống theo dõi.
- **Không tự động hết hiệu lực khi người dùng nhấn Đăng xuất** trừ khi ứng dụng hủy phiên phía máy chủ và xóa cookie tương ứng ở trình duyệt.

**Điểm cần nhớ:** «session cookie» chỉ nói về cách lưu cookie ở trình duyệt. Một máy chủ vẫn có thể cho phiên xác thực hết hạn sau vài phút bất kể cookie còn nằm trong trình duyệt; ngược lại, nếu máy chủ không kiểm soát phiên, việc trông chờ đóng trình duyệt để kết thúc đăng nhập là rủi ro.

## 4. Persistent cookie: có thời hạn được khai báo

**Persistent cookie** được đặt thời hạn qua `Max-Age` hoặc `Expires`, vì vậy có thể tồn tại qua nhiều lần mở/đóng trình duyệt, miễn là chưa hết hạn hoặc bị xóa sớm.

```http
Set-Cookie: site_lang=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax
```

Ví dụ này đặt thời hạn tối đa **2.592.000 giây = 30 ngày** cho cookie ngôn ngữ. Tên và giá trị giả lập phục vụ minh họa; thời hạn thực tế cần phù hợp mục đích và chính sách lưu giữ.

Cách khác:

```http
Set-Cookie: site_lang=vi; Expires=Wed, 30 Dec 2026 00:00:00 GMT; Path=/; Secure; SameSite=Lax
```

`Max-Age` biểu diễn số giây kể từ khi cookie được thiết lập, còn `Expires` là thời điểm hết hạn tuyệt đối theo định dạng ngày HTTP. Nếu **cả hai** cùng xuất hiện và được trình duyệt hỗ trợ, **`Max-Age` được ưu tiên**. Cơ chế xử lý sai lệch đồng hồ đối với `Expires` có thể khác nhau giữa các trình duyệt; nên ưu tiên `Max-Age` khi cần diễn đạt một khoảng thời gian.

### Đặc điểm

- Có thể giữ lựa chọn giao diện giữa nhiều lần truy cập hoặc duy trì chức năng «ghi nhớ đăng nhập», nếu có thiết kế bảo vệ phù hợp.
- Việc hết hạn ở trình duyệt **không xóa** dữ liệu tương ứng đã lưu tại máy chủ hoặc nhà cung cấp analytics.
- Có thể bị xóa **trước** thời hạn khai báo do người dùng, trình duyệt, chính sách chặn theo dõi hoặc môi trường riêng tư.
- Thời hạn dài có thể tăng khả năng nối nhiều lượt truy cập để xây dựng hồ sơ hành vi; mức rủi ro còn phụ thuộc ID, người nhận và bối cảnh xử lý.

## 5. So sánh nhanh

| Tiêu chí | Session cookie | Persistent cookie |
|---|---|---|
| Cách nhận biết | Không có `Expires` và `Max-Age`. | Có `Expires` hoặc `Max-Age`. |
| Vòng đời dự kiến | Tới khi phiên trình duyệt kết thúc. | Tới thời điểm/thời lượng hết hạn đã khai báo. |
| Có thể tồn tại sau khi khởi động lại trình duyệt? | **Có thể**, nếu trình duyệt khôi phục phiên. | **Có thể**, nếu chưa hết hạn và chưa bị xóa. |
| Tình huống thường gặp | Phiên đăng nhập, trạng thái tạm của workflow. | Tùy chọn ngôn ngữ, ghi nhớ thiết bị, «remember me», một số dạng analytics. |
| Là cookie «cần thiết» theo pháp luật? | **Không thể kết luận chỉ từ tuổi thọ.** | **Không thể kết luận chỉ từ tuổi thọ.** |
| Ngăn theo dõi người dùng? | **Không mặc nhiên.** ID phiên vẫn có thể nhận diện/liên kết hành vi trong phiên. | **Không mặc nhiên.** ID lâu dài thường làm tăng khả năng liên kết. |
| Cần bảo vệ chống đánh cắp? | Có, nhất là cookie xác thực. | Có, nhất là token lâu dài hoặc ID có khả năng liên kết. |
| Xóa ở trình duyệt có xóa dữ liệu phía máy chủ? | Không. | Không. |

Cách phân loại đúng là dựa trên **thuộc tính vòng đời**; đánh giá tính cần thiết, mục đích theo dõi, yêu cầu đồng ý và thời hạn lưu dữ liệu phải thực hiện **riêng**.

## 6. Ba khái niệm thường bị nhầm lẫn

### 6.1. Browser session khác authenticated session

- **Browser session:** khái niệm vòng đời lưu trữ cookie theo quyết định của trình duyệt.
- **Authenticated session:** trạng thái người dùng đã được máy chủ công nhận, thường gắn với token/ID phiên và có chính sách hết hạn.
- **Cookie lifetime:** thời gian trình duyệt có thể giữ/gửi giá trị cookie; không quyết định một mình thời điểm máy chủ ngừng tin cậy giá trị đó.

Ví dụ: server đặt cookie phiên nhưng session phía server chỉ có thời hạn nhàn rỗi 15 phút và giới hạn tổng 8 giờ. Trình duyệt có thể còn cookie sau 15 phút, nhưng yêu cầu mới vẫn phải bị từ chối khi session đã hết hạn. Các con số ở đây **chỉ là minh họa**, không phải chuẩn bắt buộc cho mọi sản phẩm.

### 6.2. Cookie persistence khác tracking persistence

ID của một cookie bị xóa có thể không còn, nhưng hành vi vẫn được nối qua dữ liệu server, tài khoản, ID thiết bị, localStorage, cache hoặc các dấu hiệu nhận dạng khác. Ngược lại, cookie tùy chọn ngôn ngữ lưu dài ngày nhưng không dùng ID cá nhân có thể gây ít rủi ro hơn cookie tracking ngắn hạn gắn định danh ổn định.

**Đừng đánh giá quyền riêng tư chỉ bằng việc xóa/giảm `Max-Age`.** Phải xem dữ liệu ở các điểm thu thập và người nhận khác.

### 6.3. First-party/third-party khác session/persistent

- **First-party** và **third-party** mô tả quan hệ site/ngữ cảnh giữa nơi cookie được đặt hoặc gửi và site người dùng đang truy cập; cần phân biệt thêm mô hình «site» và «origin» trong các thuộc tính hiện đại.
- **Session** và **persistent** mô tả thời hạn cookie.

Một cookie first-party vẫn có thể dùng để phân tích hành vi hoặc quảng cáo; một cookie third-party cũng có thể phục vụ nhúng tính năng cần thiết theo bối cảnh. Trình duyệt hiện đại có thể hạn chế cookie bên thứ ba theo chính sách riêng, nên không thể mặc định dựa vào khả năng lưu/gửi chúng.

## 7. Các thuộc tính `Set-Cookie` ảnh hưởng đến bảo mật và quyền riêng tư

| Thuộc tính | Vai trò | Lưu ý triển khai |
|---|---|---|
| `Max-Age=<seconds>` | Giới hạn tuổi thọ theo giây; `Max-Age=0` dùng để hết hạn cookie. | Định nghĩa ngắn nhất đủ cho mục đích; nếu cùng có `Expires`, `Max-Age` được ưu tiên. |
| `Expires=<HTTP-date>` | Thời điểm hết hạn tuyệt đối. | Phụ thuộc đồng hồ và xử lý của user agent; không thay cơ chế xóa server-side. |
| `Secure` | Giới hạn gửi qua kết nối bảo mật. | Dùng cho cookie xác thực và dữ liệu nhạy cảm; vẫn cần HTTPS thực tế. |
| `HttpOnly` | Ngăn script phía client đọc/ghi cookie bằng `document.cookie`. | Giảm một kênh đánh cắp qua XSS; không ngăn XSS gửi các request với cookie có sẵn. |
| `SameSite=Strict` | Hạn chế gửi cookie với nhiều yêu cầu từ ngữ cảnh khác site. | Mạnh hơn về CSRF trong một số luồng; có thể ảnh hưởng điều hướng/đăng nhập. |
| `SameSite=Lax` | Cho phép một số điều hướng cấp cao phù hợp nhưng giới hạn nhiều yêu cầu khác site. | Thường là lựa chọn cân bằng; vẫn cần cơ chế CSRF phù hợp với ứng dụng. |
| `SameSite=None` | Cho phép gửi cookie trong ngữ cảnh khác site khi trình duyệt cho phép. | Phải đi cùng `Secure` trên các trình duyệt hiện đại; không bảo đảm tránh chính sách chặn cookie bên thứ ba. |
| Không khai báo `Domain` | Cookie chỉ thuộc host đã thiết lập (host-only). | Thường nên ưu tiên để giảm phạm vi chia sẻ giữa subdomain. |
| `Domain=example.test` | Mở rộng phạm vi tới domain và các subdomain hợp lệ. | Tăng khả năng bị tác động bởi subdomain; không dùng để vượt cơ chế phân quyền. |
| `Path=/foo` | Giới hạn đường dẫn gửi cookie. | Chỉ là cơ chế matching; **không phải** ranh giới bảo mật. |
| `Partitioned` | Yêu cầu lưu cookie vào kho phân vùng theo top-level site trong triển khai hỗ trợ. | Có yêu cầu `Secure`; hỗ trợ và tác động tùy trình duyệt; không thay việc xem xét mục đích/đồng ý. |

### 7.1. Tiền tố tên cookie hỗ trợ ngăn cấu hình yếu

Ví dụ tên **`__Host-session`** kết hợp `Secure`, `Path=/` và **không có `Domain`** để cookie được ràng buộc với host trong những trình duyệt thực thi quy tắc tiền tố. Điều này hạn chế một số nguy cơ từ subdomain.

```http
Set-Cookie: __Host-session=opaque_random; Path=/; Secure; HttpOnly; SameSite=Lax
```

Tiền tố **`__Secure-`** đòi hỏi `Secure` khi được trình duyệt hỗ trợ, nhưng không có các ràng buộc host/path chặt như `__Host-`. Không được chỉ dựa vào chuỗi tên nếu môi trường client không thực thi các quy tắc này. Các tiền tố và thuộc tính bảo mật **không thay thế** xác thực, phân quyền và quản lý phiên phía server.

### 7.2. `SameSite` không phải «công tắc đồng ý»

`SameSite` kiểm soát một phần hành vi cookie trong ngữ cảnh khác site, nhằm hỗ trợ phòng chống CSRF và giảm một số cách gửi cookie ngoài ý muốn. Nó **không** quyết định được cookie có được phép đặt cho mục đích phân tích/quảng cáo hay không. Một cookie `SameSite=Strict` vẫn có thể dùng để xây dựng hồ sơ hành vi của người dùng ngay trên một site.

Đừng đánh đồng CSRF với XSS: `SameSite` hữu ích với CSRF, `HttpOnly` giảm khả năng đọc cookie bằng script, `Secure` giới hạn đường truyền. Muốn kiểm soát rủi ro đầy đủ còn phải dùng chống XSS, xác thực phía server, token chống CSRF hoặc xác minh nguồn yêu cầu khi cần, và phân quyền đúng.

## 8. Kịch bản thiết kế theo mục đích

| Nhu cầu | Gợi ý loại cookie | Thiết kế quyền riêng tư/bảo mật |
|---|---|---|
| Đăng nhập thông thường | Session cookie chứa ID phiên opaque. | `Secure`, `HttpOnly`, `SameSite` phù hợp; giới hạn thời gian phía server, thay ID khi đăng nhập và hủy phiên lúc logout. |
| Tùy chọn «Ghi nhớ tôi» | Persistent cookie, được chọn chủ động. | Ưu tiên token nhớ thiết bị riêng, xoay/thu hồi, thời hạn hợp lý; không dùng trực tiếp mật khẩu hoặc access token dài hạn không thể thu hồi. |
| Giỏ hàng chưa đăng nhập | Session hoặc persistent theo trải nghiệm đã mô tả. | Tối thiểu thông tin, tránh lưu chi tiết cá nhân trong giá trị cookie, cân nhắc hạn lưu dữ liệu giỏ hàng server. |
| Ngôn ngữ/giao diện | Persistent cookie nếu cần ghi nhớ qua các lần truy cập. | Lưu giá trị ít nhạy cảm như `vi`, `en`, `dark`; tránh gắn ID riêng không cần thiết. |
| Analytics thống kê | Tùy mô hình; có thể không cần cookie hoặc dùng cookie theo điều kiện áp dụng. | Ưu tiên số liệu tổng hợp, giảm định danh; đánh giá cơ sở xử lý, thông báo, đồng ý và thời hạn. |
| Quảng cáo/cross-site tracking | Có thể là persistent hoặc nhiều kỹ thuật khác. | Đánh giá nghiêm ngặt mục đích, chia sẻ bên thứ ba, điều kiện đồng ý và quyền từ chối theo luật áp dụng. |
| Chống gian lận | Session hoặc persistent tùy rủi ro và mức cần liên kết. | Ghi rõ căn cứ, giảm độ chi tiết, giới hạn người nhận, lưu giữ và quyền tra cứu. |

**Không có quy tắc «session cookie thì miễn đồng ý, persistent cookie thì bắt buộc đồng ý» áp dụng cho mọi nơi.** Những nghĩa vụ về thông báo, đồng ý hoặc căn cứ xử lý phụ thuộc **mục đích, mức cần thiết, loại công nghệ, người nhận và luật áp dụng**, không chỉ phụ thuộc vào tuổi thọ.

## 9. Ví dụ HTTP: đăng nhập, ghi nhớ lựa chọn và xóa cookie

### 9.1. Đăng nhập bằng session cookie

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-session=opaque_random_session_id; Path=/; Secure; HttpOnly; SameSite=Lax

{"login":"ok"}
```

Máy chủ lưu bản ghi phiên tương ứng, có thể gồm thời điểm tạo, thời điểm hết hạn do không hoạt động, thời hạn tuyệt đối và trạng thái bị thu hồi. Đặt `HttpOnly` cho cookie phiên để script phía client không cần đọc token xác thực.

Khi người dùng đăng xuất, cần **hai hành động**: (1) hủy/thu hồi phiên ở server; (2) yêu cầu trình duyệt xóa cookie.

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 9.2. Lưu ngôn ngữ cho lần truy cập sau

```http
HTTP/1.1 200 OK
Set-Cookie: site_lang=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax
```

Tùy chọn ngôn ngữ có thể được kiểm soát bởi cả server và JavaScript nếu không dùng `HttpOnly`; tuy nhiên nếu ứng dụng chỉ cần server đọc, cân nhắc `HttpOnly` để giảm bề mặt script. Không dùng cookie này như một ID theo dõi. Chọn hạn lưu theo nhu cầu thật và giới thiệu trong thông báo phù hợp.

### 9.3. Xóa persistent cookie

```http
HTTP/1.1 204 No Content
Set-Cookie: site_lang=; Max-Age=0; Path=/; Secure; SameSite=Lax
```

Để xóa đúng cookie, cần gửi tên và **phạm vi `Domain`/`Path` tương ứng với cookie gốc**. Ví dụ nếu cookie gốc có `Domain=example.test`, thao tác xóa cần xét phạm vi tương ứng; một cookie host-only và một cookie domain-scoped cùng tên có thể cùng tồn tại theo các ràng buộc khác nhau. Nếu nhiều phiên bản cookie trùng tên nhưng khác đường dẫn/phạm vi, phải xử lý từng phạm vi. `Secure`/`HttpOnly`/`SameSite` không phải tiêu chí định danh cookie để xóa, nhưng nên dùng cấu hình nhất quán và HTTPS.

**Quan trọng:** xóa cookie ở trình duyệt không tự động xóa phân tích lịch sử, bản sao hoặc bản ghi trên máy chủ. Nếu việc rút đồng ý yêu cầu dừng xử lý hoặc xóa dữ liệu theo luật áp dụng, hệ thống phải xử lý phần dữ liệu và nhà cung cấp liên quan riêng.

## 10. Quyền riêng tư khi dùng cookies cho analytics và tracking

Một cookie có thể là dữ liệu cá nhân nếu giá trị của nó hoặc khả năng liên kết với thông tin khác cho phép nhận diện một người trực tiếp hay gián tiếp. ID ngẫu nhiên lưu lâu, kết hợp với log hành vi, thông tin tài khoản, IP hoặc dữ liệu đối tác, có thể hình thành một hồ sơ chi tiết.

### 10.1. Dòng dữ liệu cần đánh giá

```mermaid
flowchart LR
    A["Người dùng truy cập"] --> B["Trình duyệt giữ cookie"]
    B --> C["Website / ứng dụng nhận cookie"]
    C --> D["Server log / phiên / analytics"]
    C --> E["SDK hoặc nhà cung cấp khác"]
    D --> F["Lưu giữ / phân tích / xóa"]
    E --> F
    G["Tùy chọn đồng ý và rút lại"] -.-> B
    G -.-> C
    G -.-> E
```

Một đánh giá Privacy by Design cần xác định:

- **Mục đích:** xác thực, duy trì giỏ hàng, bảo mật, thống kê hay quảng cáo; tránh dùng cùng ID cho mục đích không liên quan.
- **Dữ liệu:** tên cookie, kiểu dữ liệu, độ dài, mức định danh, thời hạn, các trường liên kết trong server log/analytics.
- **Các bên truy cập:** trình duyệt, chủ website, nhà cung cấp SDK, đối tác và người phân tích dữ liệu.
- **Căn cứ và minh bạch:** mô tả bằng ngôn ngữ rõ ràng việc lưu/đọc thiết bị và xử lý dữ liệu; xác định lúc nào phải xin đồng ý theo quy định áp dụng.
- **Quyền lựa chọn:** cách từ chối trước khi đặt cookie không cần thiết, cách rút lại và sửa lựa chọn; lựa chọn thực sự có tác động kỹ thuật.
- **Thời hạn:** TTL cookie, hạn lưu ID, hạn lưu log, dashboard, dữ liệu dẫn xuất và các bản sao của nhà cung cấp.
- **Đánh giá tác động:** xem xét mức độ theo dõi, nhóm bị ảnh hưởng, rủi ro suy luận và liên kết nhiều nguồn; thực hiện DPIA/đánh giá tác động khi thuộc trường hợp cần thiết.

### 10.2. Thiết kế luồng đồng ý đúng

Ví dụ nếu một cookie analytics **thuộc diện cần có sự đồng ý trước khi sử dụng** theo quy định áp dụng:

1. Trước khi có lựa chọn hợp lệ, website không đặt/đọc cookie analytics thuộc diện cần đồng ý và không kích hoạt cơ chế theo dõi tương đương.
2. Giao diện giải thích mục đích, thời hạn, người nhận và lựa chọn theo mức chi tiết phù hợp.
3. Khi người dùng đồng ý, hệ thống mới kích hoạt SDK và cookie cho đúng mục đích đã được chấp thuận; lưu bằng chứng phù hợp, tối thiểu hóa dữ liệu.
4. Khi người dùng từ chối, không tiếp tục kích hoạt cookie/SDK đó.
5. Khi rút lại, dừng hoạt động tương ứng, xóa cookie có thể xóa ở phạm vi kiểm soát, cập nhật lựa chọn, và xử lý dữ liệu đã thu thập theo yêu cầu pháp lý và chính sách áp dụng.

Không được chỉ ẩn banner rồi vẫn tiếp tục gửi sự kiện có ID cho bên thứ ba. Tương tự, một cookie consent chỉ lưu trạng thái lựa chọn nên chứa giá trị tối thiểu; tránh biến nó thành ID theo dõi không cần thiết. Khả năng nhớ lựa chọn từ chối có thể cần cookie riêng với mục đích và thời hạn được giải thích rõ.

### 10.3. Giới hạn của việc chặn cookie

Trình duyệt có thể giới hạn cookie bên thứ ba, phân vùng lưu trữ hoặc dọn dữ liệu theo chính sách phòng chống theo dõi. Một số cơ chế như `Partitioned` hỗ trợ phân tách trạng thái trong từng ngữ cảnh top-level site, nhưng **không tự làm dữ liệu trở nên vô danh và không thay nghĩa vụ về quyền riêng tư**.

Đừng chuyển tracking sang fingerprint, localStorage, server ID hoặc pixel để né quyền lựa chọn. Đánh giá phải bao phủ **mục đích và dòng dữ liệu**, bất kể kỹ thuật lưu nhận dạng được dùng.

## 11. Quản trị vòng đời cookie và dữ liệu phía server

Một ma trận vận hành tối thiểu nên bao gồm:

| Thành phần | Câu hỏi kiểm soát | Ví dụ bằng chứng |
|---|---|---|
| Cookie trên trình duyệt | Có thuộc tính hết hạn và phạm vi gửi đúng mục đích? | Danh mục cookie, ảnh chụp DevTools, test tự động. |
| Phiên ở máy chủ | ID phiên có thể bị thu hồi? Có idle timeout và absolute timeout? | Cấu hình session store, kiểm thử logout/hết hạn. |
| Log và telemetry | Giá trị cookie hoặc header `Cookie` có bị ghi nguyên văn? | Chính sách redaction, kiểm tra gateway/APM/collector. |
| Consent/preferences | Việc từ chối và rút lại có ngăn đọc/ghi phù hợp? | Kiểm thử Network/Storage cho các trạng thái lựa chọn. |
| Nhà cung cấp analytics | Có thể kiểm soát SDK, bên nhận và yêu cầu xóa dữ liệu? | Sơ đồ dòng dữ liệu, hợp đồng, cấu hình thu thập. |
| Retention dữ liệu | Có hạn lưu cho session table, event log, profile, backup? | TTL/job cleanup, tài liệu thời hạn lưu. |
| Quyền chủ thể | Có cách xác định và xử lý dữ liệu liên quan khi có yêu cầu? | Quy trình tiếp nhận, kiểm tra phạm vi, kết quả xử lý. |
| Thay đổi sản phẩm | Thêm SDK hoặc đổi `Max-Age` có cần review? | Lịch sử cấu hình, checklist phê duyệt. |

Đối với bảo mật, mã cookie xác thực nên là giá trị khó đoán, truyền qua HTTPS, giới hạn scope, được xoay phù hợp khi thay đổi trạng thái xác thực, và thu hồi được. **Persistent «remember me»** không nên chỉ kéo dài mã phiên gốc vô thời hạn; nên có cơ chế token riêng, lưu vết thiết bị khi cần, xoay token, thu hồi theo từng thiết bị và xử lý token bị đánh cắp.

Các mốc thời gian cookie và phía server phải được thiết kế **đồng bộ về ý nghĩa**. Nếu cookie lưu 30 ngày nhưng server thu hồi sau 1 giờ, ứng dụng cần xử lý trải nghiệm người dùng khi token hết hiệu lực; ngược lại, nếu server giữ trạng thái lâu hơn cookie, phải xác định dữ liệu không còn cần thiết nên được dọn khi nào.

## 12. Kiểm thử thực tế bằng DevTools và test tự động

### 12.1. Kiểm tra trong trình duyệt

Với công cụ DevTools hiện đại (tên mục có thể khác giữa trình duyệt):

1. Mở **Application/Storage → Cookies** để xem tên, giá trị (không chụp/lộ token thật), Domain, Path, Expires/Max-Age, Secure, HttpOnly, SameSite và Partitioned nếu được hỗ trợ.
2. Trong **Network**, mở response và kiểm tra header `Set-Cookie`; lưu ý các cookie `HttpOnly` không hiển thị qua `document.cookie`, nhưng có thể được hiển thị trong khu vực quản trị cookie của DevTools.
3. Kiểm tra request tiếp theo có gửi header `Cookie` ở **đúng** host, path và ngữ cảnh site dự kiến hay không.
4. Đóng/mở trình duyệt, bật khôi phục phiên và thử lại; **không** lấy việc đóng một tab làm tiêu chuẩn xác định session cookie đã hết.
5. Kiểm tra đăng xuất, hết hạn phía server, thay đổi consent, từ chối analytics, rút lại và xóa dữ liệu cục bộ.
6. Chạy lại trong chế độ riêng tư và trình duyệt có chính sách chặn tracking; ghi nhận khác biệt.

**Bảo mật khi kiểm tra:** không sao chép giá trị session cookie thật vào tài liệu, ticket, ảnh màn hình hoặc log build. Chỉ chụp metadata và dùng token giả lập hoặc đã che phù hợp.

### 12.2. Ma trận kiểm thử nghiệp vụ

| Kịch bản | Kỳ vọng |
|---|---|
| Đăng nhập thành công | Có session cookie không khai báo `Expires`/`Max-Age` nếu thiết kế dùng loại này; cờ bảo vệ đúng. |
| Người dùng nhấn Đăng xuất | Cookie được yêu cầu xóa và session/token server bị thu hồi; replay token cũ không được xác thực. |
| Session hết hạn do không hoạt động | Yêu cầu dù còn cookie vẫn bị máy chủ từ chối/đòi đăng nhập lại. |
| Người dùng chọn «Ghi nhớ tôi» | Persistent token xuất hiện đúng phạm vi và thời hạn, có thể thu hồi; bỏ chọn không tạo token dài hạn. |
| Người dùng đổi ngôn ngữ | Cookie lưu đúng giá trị, không chứa ID cá nhân không cần thiết; sau hết hạn có hành vi mặc định phù hợp. |
| Chưa đồng ý analytics (khi consent là bắt buộc) | Không đặt/đọc cookie analytics hoặc gửi tracking tương đương. |
| Rút lại đồng ý | Ngăn thu thập mới, xử lý cookie và dữ liệu đã thu thập theo chính sách/quy định. |
| Browser khôi phục phiên | Server vẫn thực thi idle/absolute timeout, bất kể cookie có được khôi phục. |
| Cookie trùng tên khác `Path`/`Domain` | Xóa đúng tất cả các biến thể thuộc phạm vi quản lý; không để sót token cũ. |
| Thêm SDK mới | Kiểm kê cookie/SDK và dòng dữ liệu, đánh giá lại người nhận, mục đích và consent. |

### 12.3. Ví dụ kiểm thử với các response header giả lập

```javascript
// Mã minh họa cho kiểm thử HTTP: dùng trên fixture response giả lập.
// Hệ thống thực cần parse header Set-Cookie đúng chuẩn và kiểm cả browser behavior.
const sessionHeader =
  "__Host-session=test_opaque; Path=/; Secure; HttpOnly; SameSite=Lax";
const persistentHeader =
  "site_lang=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax";

function hasAttribute(header, attr) {
  return header.split(";").slice(1)
    .some(part => part.trim().toLowerCase().startsWith(attr.toLowerCase()));
}

const noSessionExpiry =
  !hasAttribute(sessionHeader, "max-age=") &&
  !hasAttribute(sessionHeader, "expires=");
const hasPersistentExpiry =
  hasAttribute(persistentHeader, "max-age=") ||
  hasAttribute(persistentHeader, "expires=");

console.assert(noSessionExpiry);
console.assert(hasPersistentExpiry);
console.assert(hasAttribute(sessionHeader, "httponly"));
console.assert(hasAttribute(sessionHeader, "secure"));
```

Đoạn code chỉ kiểm tra **hình thức header minh họa**, chưa khẳng định cookie được trình duyệt chấp nhận hay gửi đúng ngữ cảnh. Test tích hợp cần sử dụng trình duyệt thật, domain/path thử nghiệm, HTTPS và tình huống consent tương ứng.

## 13. Các lỗi triển khai thường gặp

| Nhận định sai | Vì sao sai | Cách xử lý |
|---|---|---|
| «Session cookie biến mất ngay khi đóng tab». | Phiên trình duyệt có thể bao gồm nhiều tab và được khôi phục. | Thiết kế thời hạn xác thực độc lập ở server. |
| «Persistent cookie luôn giữ được đến `Expires`». | Người dùng hoặc trình duyệt có thể xóa/chặn trước thời hạn. | Thiết kế cơ chế dự phòng và không phụ thuộc cứng vào cookie. |
| «Có `HttpOnly` là không còn bị XSS». | Script độc hại vẫn có thể phát request trong ngữ cảnh người dùng. | Kết hợp chống XSS, phân quyền, CSRF protection và giới hạn phiên. |
| «Dùng `SameSite=None` thì third-party cookie luôn hoạt động». | Trình duyệt có thể hạn chế/chặn; `None` cần `Secure`. | Kiểm thử theo trình duyệt và cân nhắc kiến trúc phù hợp. |
| «Cookie phiên mặc nhiên là cookie cần thiết». | Mục đích tracking/marketing vẫn phải được đánh giá. | Phân loại theo mục đích, không theo thời hạn. |
| «Xóa cookie là đã xóa dữ liệu cá nhân». | Log và bản ghi analytics có thể vẫn tồn tại. | Quản lý vòng đời cả phía server và nhà cung cấp. |
| «`Domain`/`Path` là rào chắn phân quyền». | Các thuộc tính này chỉ điều khiển phạm vi gửi/matching. | Xác thực và phân quyền ở mọi API. |
| «Dùng ID đã băm nên cookie vô danh». | Hash có thể bị đoán hoặc liên kết với nguồn khác. | Đánh giá tái nhận dạng, tối thiểu hóa và thời hạn. |
| «Đã từ chối cookie nên SDK tracking có thể gửi không kèm cookie». | Vẫn có thể thu thập dữ liệu qua request/identifier khác. | Kiểm soát cả hoạt động thu thập, không chỉ lưu cookie. |

## 14. Tình huống vận dụng

### Tình huống A — Đăng xuất trên máy dùng chung

Một hệ thống dùng session cookie `HttpOnly` nhưng không thu hồi session phía máy chủ khi người dùng chọn «Đăng xuất». Sau đó browser có khả năng khôi phục phiên.

**Câu hỏi:** Điều gì sai? Cần sửa ở đâu?

**Hướng xử lý:** Không được dựa vào việc cookie là session cookie. Logout phải hủy hoặc thu hồi ID phiên trong server store, yêu cầu trình duyệt xóa cookie với đúng scope, hạn chế khả năng tái sử dụng token cũ, và kiểm thử cả luồng browser khôi phục phiên.

### Tình huống B — Cookie analytics chỉ sống một giờ

Website đặt một cookie phân tích với `Max-Age=3600` và gửi hành vi người dùng đến nhà cung cấp ngoài. Nhóm phát triển kết luận không cần xem xét consent vì cookie rất ngắn.

**Câu hỏi:** Kết luận đã đủ chưa?

**Hướng xử lý:** Chưa. Thời hạn ngắn không xác định cơ sở xử lý hay mức cần thiết. Phải xem ID được nối thế nào với dữ liệu nhà cung cấp, có chia sẻ bên thứ ba không, có cần đồng ý trước hay không theo quy định áp dụng, và dữ liệu analytics được giữ trong bao lâu sau khi cookie hết hạn.

### Tình huống C — «Remember me» 90 ngày

Ứng dụng lưu cùng một access token trong persistent cookie 90 ngày, không có cơ chế thu hồi theo thiết bị. Người dùng đổi mật khẩu nhưng token cũ vẫn hợp lệ.

**Câu hỏi:** Thiết kế lại ra sao?

**Hướng xử lý:** Dùng phiên ngắn và token ghi nhớ riêng có thể thu hồi, xoay và giới hạn theo thiết bị, ràng buộc chính sách với đổi mật khẩu/đăng xuất toàn bộ phiên, kiểm soát IP/thiết bị theo nhu cầu bảo mật, và áp dụng `Secure`, `HttpOnly`, `SameSite` cùng cơ chế CSRF phù hợp.

### Tình huống D — Rút lại đồng ý nhưng dữ liệu vẫn chảy

Người dùng rút đồng ý analytics. Website xóa cookie ngay, nhưng SDK vẫn gửi sự kiện không có cookie sang nhà cung cấp.

**Câu hỏi:** Việc rút đồng ý đã thực thi đầy đủ chưa?

**Hướng xử lý:** Chưa thể xem là đã thực thi đầy đủ nếu các luồng thu thập thuộc mục đích bị rút đồng ý vẫn hoạt động. Phải vô hiệu hóa thu thập theo mục đích, kiểm thử Network, quản lý dữ liệu đã thu thập và các bên nhận theo yêu cầu pháp luật áp dụng.

## 15. Checklist trước khi phát hành

- [ ] Mọi cookie có **mục đích, chủ sở hữu, phạm vi và hạn lưu** được ghi nhận.
- [ ] Cookie đăng nhập/phiên có các cờ bảo mật thích hợp, không chứa mật khẩu hoặc dữ liệu nhạy cảm nguyên văn.
- [ ] Phiên xác thực có timeout/thu hồi ở máy chủ; logout và đổi trạng thái tài khoản được kiểm thử.
- [ ] Persistent cookie có thời hạn ngắn nhất hợp lý và cơ chế thu hồi nếu có quyền truy cập lâu dài.
- [ ] Domain/Path được giới hạn theo nhu cầu, không mở rộng mặc định sang mọi subdomain.
- [ ] Cookie phục vụ analytics/tracking được đánh giá theo mục đích, bên nhận, căn cứ xử lý, minh bạch và consent khi áp dụng.
- [ ] Từ chối/rút đồng ý thực sự dừng các luồng theo dõi tương ứng; dữ liệu phía server được xử lý theo vòng đời.
- [ ] Giá trị cookie, token và header `Cookie` không bị lộ vào log, trace, ticket hay báo cáo.
- [ ] Có kiểm thử trên trình duyệt hỗ trợ, trình duyệt chặn tracking và trường hợp khôi phục phiên.
- [ ] Danh mục cookie được cập nhật khi thêm SDK, thay thời hạn hoặc thay mục đích sử dụng.

## 16. Ghi nhớ cốt lõi

**Session cookie** không khai báo thời hạn cố định bằng `Expires`/`Max-Age`; **persistent cookie** có khai báo thời hạn. Đó là sự khác nhau về **vòng đời phía trình duyệt**. Tính an toàn của đăng nhập phụ thuộc cả cơ chế máy chủ, còn mức bảo vệ quyền riêng tư phụ thuộc mục đích, nội dung, khả năng liên kết, người nhận, quyền lựa chọn và vòng đời dữ liệu sau khi cookie đã hết hạn.

Khi tạo hoặc thay đổi cookie, hãy trả lời năm câu hỏi: **Tại sao cần? Ai có thể nhận dạng qua nó? Cookie tồn tại bao lâu? Dữ liệu phát sinh được giữ ở đâu? Người dùng có quyền kiểm soát gì?** Câu trả lời rõ ràng cho cả năm câu hỏi là nền tảng của thiết kế cookie theo Privacy by Design.

### Tài liệu định hướng đọc thêm

- **MDN Web Docs — Set-Cookie:** cú pháp, thuộc tính và lưu ý về session/persistent cookie.
- **RFC 6265 — HTTP State Management Mechanism:** nền tảng cơ chế HTTP cookie; khi triển khai cần kiểm tra tài liệu cập nhật và hành vi trình duyệt mục tiêu.
- **OWASP Session Management Cheat Sheet:** các nguyên tắc thiết kế phiên xác thực, bảo vệ mã phiên, thời hạn và thu hồi.

Các tài liệu kỹ thuật giúp hiểu cách cookie hoạt động; nghĩa vụ thông báo, đồng ý và quyền của chủ thể dữ liệu phải được xác định theo **quy định pháp luật và bối cảnh triển khai cụ thể**.
