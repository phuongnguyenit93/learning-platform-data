# Basic authentication và yêu cầu bảo vệ thông tin trên đường truyền

Trong một API tích hợp, hệ thống gọi cần chứng minh mình là ai trước khi được truy cập dữ liệu hoặc thực hiện thao tác. **HTTP Basic authentication** là một cơ chế xác thực đơn giản: client gửi một cặp *user-id* và mật khẩu trong header `Authorization` của HTTP request. Server kiểm tra cặp thông tin này rồi quyết định có chấp nhận danh tính hay không.

Điểm dễ hiểu sai nhất là phần thông tin gửi trong header được **mã hóa Base64, không được mã hóa bảo mật**. Bất kỳ ai đọc được giá trị Base64 đều có thể khôi phục chuỗi user-id và mật khẩu. Vì vậy, nếu dùng Basic qua kết nối HTTP không được bảo vệ, thông tin đăng nhập có nguy cơ bị quan sát và tái sử dụng ngay lập tức.

Bài thuộc chương **Danh tính, xác thực và thông tin bí mật** của module **INTEGRATION_API_FUNDAMENTALS**, đặt trong mục tiêu thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**. Nội dung giải thích cú pháp Basic theo HTTP, cơ chế challenge, các yêu cầu bảo vệ dữ liệu trên đường truyền và trong hệ thống, cách quản lý vòng đời credentials, cùng các cân nhắc bảo mật, độ tin cậy và khả năng tương thích.

Sau bài này, người học có thể đọc một phiên trao đổi Basic, phân biệt Base64 với mã hóa an toàn, giải thích vì sao phải dùng HTTPS, thiết kế phản hồi `401` và `403` đúng nghĩa, nhận diện các điểm rò rỉ thông tin trên toàn đường đi của request và chọn cơ chế xác thực phù hợp với nhu cầu tích hợp.

## 1. Basic authentication xác thực điều gì?

Một endpoint riêng tư có thể yêu cầu client cung cấp user-id và mật khẩu để xác thực. Basic chỉ định **cách chuyển thông tin xác thực qua HTTP**, không tự định nghĩa:

- Người dùng hoặc ứng dụng được tạo tài khoản theo quy trình nào.
- Mật khẩu được lưu và xác minh ra sao trong hệ thống.
- Danh tính đã xác thực có quyền truy cập tài nguyên nào.
- Credentials hết hạn, bị thu hồi hoặc xoay vòng theo chính sách nào.
- Có dùng thêm các biện pháp như rate limit, kiểm soát IP, mTLS hay không.

Vì thế cần phân biệt:

| Khái niệm | Câu hỏi | Ví dụ với API đối tác |
|---|---|---|
| **Authentication** — xác thực | Credentials có hợp lệ và tương ứng với danh tính nào? | Basic `partner_a` có mật khẩu đúng |
| **Authorization** — phân quyền | Danh tính đó được thực hiện hành động gì với tài nguyên nào? | `partner_a` chỉ được đọc đơn hàng của tenant A |
| **Transport security** — bảo vệ đường truyền | Thông tin có được giữ bí mật và toàn vẹn giữa các đầu cuối kết nối không? | HTTPS/TLS được cấu hình và kiểm chứng đúng |
| **Secret management** — quản lý bí mật | Ai giữ mật khẩu, lưu ở đâu, thay thế và thu hồi thế nào? | Secret manager, rotate định kỳ hoặc khi nghi lộ |

Một request **xác thực thành công** vẫn có thể bị từ chối vì **thiếu quyền**. Ngược lại, một đường truyền được TLS bảo vệ không tự chứng minh tài khoản có quyền hợp lệ.

## 2. Định dạng Authorization theo HTTP Basic

HTTP Basic được mô tả trong **RFC 7617**. Client ghép user-id và mật khẩu bằng dấu hai chấm đầu tiên:

```text
user-pass = user-id ":" password
credentials = Base64(encode(user-pass thành các octet))
Authorization: Basic <credentials>
```

Với dữ liệu ví dụ hoàn toàn giả định:

```text
user-id  = demo
password = secret
Chuỗi    = demo:secret
Base64   = ZGVtbzpzZWNyZXQ=
```

Request có thể trông như sau:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpzZWNyZXQ=
Accept: application/json
```

Giá trị `ZGVtbzpzZWNyZXQ=` giải mã trực tiếp thành `demo:secret`. Dữ liệu `demo/secret` chỉ dùng để minh họa, **không phải credentials nên sử dụng trong hệ thống thật**.

### 2.1. Base64 là encoding, không phải encryption

Base64 biến dãy byte thành các ký tự ASCII để truyền thuận tiện trong HTTP header. Nó **không sử dụng khóa bí mật** và không ngăn người khác giải mã.

```mermaid
flowchart LR
  A["user-id + ':' + password"] --> B["Biểu diễn thành bytes"]
  B --> C["Base64 encoding"]
  C --> D["Authorization: Basic ..."]
  D --> E["Server: Base64 decode"]
  E --> F["Kiểm tra credentials"]
```

Trong sơ đồ, Base64 chỉ làm thay đổi hình thức của dữ liệu. **HTTPS/TLS mới là lớp bảo vệ thông tin trên đường truyền**. Nếu kẻ tấn công lấy được header Basic ở dạng rõ tại bất kỳ điểm nào sau khi TLS được giải mã, họ vẫn có thể khôi phục credentials.

### 2.2. Dấu hai chấm và ký tự đặc biệt

Dấu `:` **đầu tiên** trong chuỗi đã giải mã là dấu phân cách:

- `alice:password` → user-id `alice`, password `password`.
- `alice:pass:with:colons` → user-id `alice`, password `pass:with:colons`.
- User-id **không thể chứa dấu `:`** theo cách phân tách của Basic.
- User-id hoặc password không được chứa ký tự điều khiển bị cấm theo RFC 7617.

Server không được tùy tiện tách chuỗi theo **mọi** dấu hai chấm và làm mất phần còn lại của mật khẩu. Đồng thời nên áp giới hạn độ dài header và credentials trước khi decode để tránh đầu vào rất lớn gây tốn tài nguyên.

### 2.3. Unicode và tham số charset

Khi user-id hoặc password có ký tự không thuộc ASCII, cách biểu diễn thành byte cần thống nhất. RFC 7617 cho phép challenge thông báo:

```http
WWW-Authenticate: Basic realm="integration-api", charset="UTF-8"
```

`charset="UTF-8"` là tham số trong **challenge `WWW-Authenticate`**, không phải một tham số mới được chèn vào header `Authorization: Basic ...`. Theo RFC 7617, tham số này biểu thị yêu cầu dùng UTF-8 với chuẩn hóa Unicode phù hợp; server và client cần thống nhất việc triển khai, đặc biệt với tài khoản có dấu tiếng Việt.

Nếu challenge không có `charset`, lịch sử tương thích của Basic khiến mã hóa ký tự ngoài ASCII **không được xác định duy nhất**; các client có thể diễn giải khác nhau. Với API tích hợp có thể kiểm soát hai đầu, cách đơn giản là dùng định danh tài khoản ASCII và mật khẩu sinh ngẫu nhiên có tập ký tự được hỗ trợ rõ ràng, hoặc công bố UTF-8 và kiểm thử các client thật.

## 3. Cơ chế challenge và phản hồi 401

Trong HTTP, server có thể yêu cầu client xác thực bằng mã **`401 Unauthorized`** kèm header **`WWW-Authenticate`** chứa ít nhất một challenge phù hợp với tài nguyên được bảo vệ.

Ví dụ request không có header xác thực:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="integration-api", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Cần xác thực",
  "status": 401,
  "detail": "Cần thông tin xác thực hợp lệ để truy cập API."
}
```

`realm` đặt tên cho một **phạm vi bảo vệ** (*protection space*) để client hiểu credentials nào có thể được tái sử dụng; nó không phải cơ chế cấp quyền tenant. Tên realm cần ổn định theo hợp đồng, không nên chứa dữ liệu riêng tư hoặc các thông tin làm lộ cấu trúc nội bộ.

Client có thể nhận challenge, lấy credentials được phép sử dụng rồi gửi lại yêu cầu qua HTTPS:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpzZWNyZXQ=
Accept: application/json
```

Với credentials hợp lệ **và có quyền**, server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id": "ord_101", "status": "created"}
  ]
}
```

Trong thực tế một số client gửi `Authorization` ngay từ request đầu nếu đã biết yêu cầu Basic của endpoint. Chúng không bắt buộc phải đợi thử một request không xác thực; nhưng vẫn phải xác minh đúng origin và bảo vệ credentials.

### 3.1. Phân biệt 401, 403 và 404

| Tình huống | HTTP status thường phù hợp | Client nên làm gì? |
|---|---|---|
| Thiếu `Authorization` ở endpoint yêu cầu Basic | `401` + `WWW-Authenticate` | Yêu cầu/lấy credentials hợp lệ |
| Header Basic sai định dạng hoặc credentials không hợp lệ | `401` + challenge | Dừng hoặc sửa credentials, tránh thử lại vô hạn |
| Credentials hợp lệ nhưng không có quyền xuất dữ liệu | `403 Forbidden` | Thông báo quyền bị hạn chế, liên hệ quản trị |
| Tài nguyên không tồn tại hoặc phải ẩn sự tồn tại vì chính sách bảo mật | `404 Not Found` | Xử lý như không tìm thấy/không khả dụng |
| Quá nhiều lần thử theo rate-limit policy | Có thể `429 Too Many Requests` | Tuân thủ hướng dẫn thử lại, tránh brute force |

`401` là **thất bại hoặc thiếu xác thực**, dù tên chuẩn HTTP là *Unauthorized*. `403` thường biểu thị **yêu cầu đã được hiểu nhưng bị từ chối thực hiện**; trong hệ thống có đăng nhập, đó thường là vấn đề quyền truy cập.

Không nên dùng `401` cho mọi trường hợp thiếu quyền, vì client có thể yêu cầu người dùng nhập lại mật khẩu không cần thiết. Ngược lại, không trả `403` cùng mô tả chi tiết cho tài nguyên mà chính sách muốn che giấu sự tồn tại.

### 3.2. Không tiết lộ nguyên nhân kiểm tra mật khẩu

Với credentials sai, API không cần nói “tài khoản có thật nhưng mật khẩu sai”. Thông báo chung như “Thông tin xác thực không hợp lệ” giúp giảm rủi ro liệt kê tài khoản. Backend có thể ghi mã nguyên nhân trong log nội bộ theo cách an toàn và có kiểm soát truy cập.

Khi xác minh bí mật, tránh so sánh không an toàn gây rò rỉ theo thời gian và dùng cơ chế lưu trữ/kiểm tra mật khẩu phù hợp. Với thông tin đăng nhập của con người, sử dụng thuật toán băm mật khẩu chuyên dụng (chẳng hạn Argon2id hoặc một phương án mạnh tương đương có chính sách phù hợp), cùng salt và giới hạn thử; không lưu mật khẩu dạng rõ chỉ vì API dùng Basic.

## 4. Vì sao Basic bắt buộc phải được bảo vệ bằng HTTPS/TLS?

Basic lặp lại credentials trong header của các request cần xác thực. Trên HTTP không dùng TLS, những ai quan sát được đường truyền có thể thấy toàn bộ header và **giải mã** cặp user-id/mật khẩu. Sau đó họ có thể gọi API bằng cùng credentials cho tới khi tài khoản bị khóa hoặc bí mật được thay đổi.

```text
Không có TLS:
Client -- HTTP (Authorization: Basic ...) --> Server
               ^
               |
       Người quan sát mạng có thể đọc và decode Base64

Có TLS được xác minh đúng:
Client == HTTPS/TLS: mã hóa + kiểm tra toàn vẹn ==> Server
                |
       Người quan sát đường truyền không thấy header rõ
```

HTTPS/TLS mang lại bảo mật cho **đoạn kết nối TLS được thiết lập và xác minh đúng**:

- **Bí mật (confidentiality):** bên nghe lén đường truyền không đọc được header và body trong kết nối TLS.
- **Toàn vẹn (integrity):** bảo vệ dữ liệu khỏi sửa đổi trái phép trong quá trình truyền, trong phạm vi mô hình an ninh của TLS.
- **Xác thực máy chủ:** client phải xác minh chứng chỉ và danh tính máy chủ để tránh gửi credentials cho bên giả mạo.

TLS **không** tự bảo vệ credentials đã xuất hiện dưới dạng rõ trong bộ nhớ tiến trình, log, công cụ debug hay hệ thống đã giải mã TLS. Do đó, yêu cầu bảo mật phải đi cùng từ client, proxy, gateway đến backend.

### 4.1. Những yêu cầu tối thiểu khi dùng HTTPS

1. Chỉ gửi Basic đến URL **`https://`** có máy chủ đích đáng tin cậy.
2. Bật xác minh certificate chain và hostname; không dùng chế độ bỏ kiểm tra chứng chỉ để “chữa lỗi” trong sản xuất.
3. Dùng các phiên bản và bộ mã TLS được chấp nhận theo chính sách an ninh hiện hành của tổ chức; tránh phiên bản đã lỗi thời.
4. Không cho endpoint nhận Basic qua HTTP plaintext, kể cả trong môi trường nội bộ mặc định được xem là “đáng tin”.
5. Kiểm soát chuyển hướng: client không được tự động chuyển credentials sang origin khác hoặc sang HTTP.
6. Với browser, HSTS có thể giảm nguy cơ truy cập qua HTTP, nhưng không thay thế việc client gọi HTTPS ngay từ đầu.

**Đừng dựa vào một lần redirect từ HTTP sang HTTPS để bảo vệ request đã gửi bằng HTTP.** Nếu client gửi `Authorization: Basic ...` ngay trong request đầu qua `http://`, credentials có thể đã lộ trước khi server kịp trả `301` hoặc `308`.

### 4.2. TLS termination và các chặng nội bộ

Trong kiến trúc phổ biến:

```mermaid
flowchart LR
  C["Client tích hợp"] -- "HTTPS/TLS" --> G["API Gateway / TLS termination"]
  G -- "Kết nối được bảo vệ theo chính sách" --> S["Backend API"]
  S --> V["Credential store"]
  S --> D["Dữ liệu nghiệp vụ"]
```

Tại gateway, TLS có thể kết thúc và request trở thành dữ liệu rõ trong tiến trình gateway. Nếu gateway chuyển tiếp `Authorization` sang backend, chặng tiếp theo cũng phải được bảo vệ bằng kết nối và chính sách phù hợp, chẳng hạn HTTPS/mTLS trong mạng dịch vụ. Không nên coi mạng nội bộ là đủ bảo mật nếu còn truy cập chéo, thu thập lưu lượng hoặc nguy cơ cấu hình sai.

Một số triển khai để gateway **xác thực Basic** rồi gửi thông tin danh tính đã xác minh tới backend qua kênh tin cậy. Khi đó backend không nên nhận hay tin một header danh tính do client tự cung cấp; gateway phải xóa/ghi đè các header nhận từ ngoài, xác thực kết nối tới backend và giới hạn ai được gọi backend trực tiếp.

Cách xác định request là HTTPS ở backend sau reverse proxy cần dựa trên **cấu hình trusted proxy**. Không tin tùy tiện `X-Forwarded-Proto: https` do bất kỳ client nào gửi đến để bỏ qua yêu cầu TLS.

### 4.3. HTTPS vẫn không giải quyết việc lấy cắp bí mật ở endpoint

Ví dụ:

- Client ghi toàn bộ request header vào log và vô tình lưu `Authorization`.
- Gateway bật access log chi tiết chứa thông tin xác thực.
- Công cụ APM/tracing tự động thu thập header hoặc body nhạy cảm.
- Ứng dụng giữ mật khẩu trong file cấu hình đặt quyền đọc quá rộng.
- Nhân viên sao chép giá trị Basic vào ticket, ảnh chụp màn hình hoặc chat.
- Máy client nhiễm mã độc hoặc server bị chiếm quyền.

Trong các trường hợp này, TLS không thể bảo vệ một bí mật **đã bị lộ tại nơi sử dụng**. Phải coi `Authorization` là dữ liệu nhạy cảm cần che ở mọi hệ thống quan sát.

## 5. Basic gây ra những rủi ro bảo mật gì?

| Rủi ro | Điều gì có thể xảy ra? | Biện pháp chính |
|---|---|---|
| Nghe lén HTTP plaintext | Thu được Base64 và khôi phục mật khẩu | Bắt buộc HTTPS/TLS, không gửi Basic qua HTTP |
| Giả mạo server | Client gửi credentials cho đầu cuối sai | Xác minh chứng chỉ, hostname, origin |
| Lộ log/tracing | Header Basic được lưu và bị xem/copy | Redact `Authorization`, hạn chế log nhạy cảm |
| Credential reuse/replay | Credentials bị lộ dùng lại cho nhiều request | Phân quyền tối thiểu, rotate/revoke, giám sát |
| Brute force/credential stuffing | Thử nhiều cặp tài khoản/mật khẩu | Rate limit, chống dò đoán, bí mật mạnh |
| Chia sẻ tài khoản giữa hệ thống | Không xác định được bên nào gọi, khó thu hồi chọn lọc | Mỗi ứng dụng/đối tác có credentials riêng |
| Credentials tồn tại quá lâu | Một bí mật bị lộ có thể hữu dụng nhiều tháng/năm | Vòng đời, hết hạn, thay thế và thu hồi |
| Chuyển hướng không kiểm soát | Client gửi hoặc tái gửi header sang host không mong muốn | Kiểm soát redirect, gắn credentials với origin |
| Thiếu phân quyền đối tượng | Tài khoản hợp lệ đọc được dữ liệu tenant khác | Authorization theo tài nguyên/tenant |
| Browser tự gửi credentials đã nhớ | Thao tác có tác dụng phụ có nguy cơ bị yêu cầu từ ngữ cảnh trình duyệt khác | Kiểm soát Origin/CSRF khi phù hợp, chính sách browser |

**Basic không có chống replay gắn sẵn**: một header đã bị lộ về bản chất là thông tin xác thực có thể tái sử dụng, không phải chữ ký một lần gắn với từng request. TLS bảo vệ bí mật trên đường truyền, còn cơ chế ngăn sử dụng lại bí mật bị đánh cắp cần đến quản lý credentials và các biện pháp xác thực khác.

## 6. Thiết kế vòng đời credentials cho tích hợp máy–máy

Basic thường xuất hiện trong tích hợp cũ hoặc môi trường hai hệ thống cùng quản lý; nếu vẫn chọn Basic, nên vận hành credentials như bí mật có rủi ro cao.

### 6.1. Cấp phát và lưu trữ

- Tạo **một danh tính riêng cho từng ứng dụng/tích hợp** thay vì dùng tài khoản quản trị chung.
- Với tài khoản dịch vụ, dùng mật khẩu ngẫu nhiên có độ mạnh cao và cấu hình công cụ hỗ trợ ký tự đã chọn.
- Chỉ cấp **quyền cần thiết** theo tenant, endpoint, hành động; Basic không thay thế phân quyền.
- Client lưu credentials trong **secret manager** hoặc cơ chế bí mật được bảo vệ; không commit vào Git, file mẫu, container image, pipeline log hay mã nguồn.
- Hạn chế quyền đọc và sao chép credentials; có audit cho các thao tác quản trị bí mật.

Một tài khoản có username tĩnh và password mạnh vẫn là cặp credentials mà client phải bảo vệ. Không nên dùng mật khẩu đăng nhập cá nhân của nhân viên cho một job chạy tự động vì việc nghỉ việc, khóa tài khoản hoặc đổi mật khẩu có thể làm hỏng tích hợp.

### 6.2. Xoay vòng và thu hồi

Một chính sách cơ bản có thể gồm:

1. Cấp credentials mới qua kênh an toàn và lưu vào secret manager.
2. Kiểm tra tích hợp bằng credentials mới trong phạm vi quyền phù hợp.
3. Chuyển client sang bộ credentials mới theo quy trình triển khai an toàn.
4. Thu hồi bộ cũ sau khi hoàn tất chuyển đổi, hoặc thu hồi ngay nếu đã xác nhận lộ.
5. Theo dõi `401`, sử dụng bất thường và lỗi tích hợp trong quá trình thay đổi.

Khi thiết kế rotation, có thể cần giai đoạn **hai bộ credentials cùng hợp lệ** để tránh gián đoạn, nhưng chỉ áp dụng trong khoảng được kiểm soát và ghi rõ cách thu hồi. Nếu tài khoản hoặc nền tảng không hỗ trợ rotation không gián đoạn, hợp đồng vận hành cần chỉ rõ thời gian và bước chuyển đổi.

### 6.3. Chẩn đoán sau khi rò rỉ

Nếu lộ giá trị `Authorization: Basic ...` trong log hoặc ticket, hãy **coi cặp user-id/mật khẩu bên trong đã bị lộ** dù chỉ thấy Base64. Biện pháp khắc phục ưu tiên là vô hiệu hóa hoặc thay credentials, xác định phạm vi quyền, rà soát log/audit liên quan và xử lý nơi đã lưu bản sao; **xóa dòng log đơn thuần không làm một mật khẩu đã bị sao chép trở nên an toàn trở lại**.

## 7. Client tích hợp gửi Basic an toàn như thế nào?

Ở môi trường thử nghiệm, dùng công cụ có hỗ trợ Basic thay vì tự ghép chuỗi và header thủ công.

Ví dụ với cURL:

```bash
curl --basic --user demo \
  --header "Accept: application/json" \
  "https://api.example.test/v1/me"
```

Với cú pháp trên, cURL có thể yêu cầu nhập mật khẩu cho user `demo` qua cơ chế tương tác. Đây là ví dụ dành cho terminal; không dùng mật khẩu thật trong tài liệu hoặc lịch sử lệnh. Trong tác vụ tự động, hãy cung cấp credentials bằng cơ chế bí mật được quản lý và chọn cách truyền phù hợp với runtime, tránh xuất hiện trong tham số tiến trình hoặc log.

**Tránh kiểu lệnh chứa mật khẩu rõ:**

```bash
# Ví dụ KHÔNG NÊN dùng với mật khẩu thật:
curl --user "demo:secret" "https://api.example.test/v1/me"
```

Mật khẩu có thể lưu trong shell history, hiện trong danh sách tiến trình tùy môi trường, xuất hiện khi sao chép đoạn lệnh hoặc được công cụ thu thập output. Đừng bật debug/verbose log chứa request header trong môi trường có credentials thật nếu chưa bảo đảm dữ liệu nhạy cảm được che.

### 7.1. Thuật toán client cần tuân thủ

1. Xác định origin HTTPS đáng tin và tài khoản dành riêng cho tích hợp.
2. Lấy credentials từ nơi lưu bí mật theo chính sách; tránh đưa vào URL.
3. Chọn Basic đúng với endpoint; nếu cần Unicode, tuân thủ cách mã hóa đã công bố.
4. Gửi `Authorization` trên kết nối TLS được xác minh; không chuyển header sang host khác.
5. Khi nhận `401`, kiểm tra cấu hình/credential lifecycle; không thử lại vô hạn cùng mật khẩu.
6. Khi nhận `403`, xử lý lỗi quyền; không tự động đổi mật khẩu.
7. Với timeout hoặc lỗi mạng trong thao tác ghi, chỉ retry theo cơ chế idempotency được endpoint hỗ trợ; Basic **không** tạo tính idempotent.

### 7.2. Tính đặc thù của HTTP Basic khi dùng trình duyệt

Một số trình duyệt có thể hiển thị hộp thoại xác thực khi nhận `401` với `WWW-Authenticate: Basic ...`, ghi nhớ credentials cho phạm vi bảo vệ, và tự gửi chúng trong các request tiếp theo. Cơ chế “đăng xuất” không có một chuẩn HTTP Basic đơn giản tương đương vô hiệu hóa session token trên server; xóa bộ nhớ credentials phụ thuộc hành vi browser và môi trường.

Vì vậy, với ứng dụng web có đăng nhập tương tác, khả năng quản lý phiên, MFA, logout và trải nghiệm người dùng thường là lý do để chọn giải pháp khác phù hợp hơn. Nếu browser có thể tự động đính kèm Basic credentials cho yêu cầu có tác dụng phụ, cần đánh giá CSRF và chính sách Origin theo mô hình thực tế; **CORS không phải biện pháp xác thực hoặc chống CSRF đầy đủ**.

## 8. Gợi ý triển khai backend: kiểm tra header và xác thực đúng ranh giới

Mã giả dưới đây minh họa **các bước kiểm soát**, không phải thư viện Basic authentication hoàn chỉnh cho production:

```javascript
async function authenticateBasic(request) {
  // HTTPS phải được thực thi tại edge / trusted reverse proxy.
  assertTrustedSecureTransport(request);

  const header = getSingleAuthorizationHeader(request);

  if (!header || !hasBasicScheme(header)) {
    throw authenticationRequired({
      status: 401,
      wwwAuthenticate: 'Basic realm="integration-api", charset="UTF-8"'
    });
  }

  // Chặn credentials quá lớn và Base64 sai trước khi xử lý sâu.
  const userPassBytes = strictDecodeBasicWithLengthLimit(header);
  const credentials = parseUserIdAndPassword(userPassBytes, {
    charset: "UTF-8",
    splitAtFirstColon: true
  });

  if (!credentials) {
    throw invalidCredentials(); // 401, không công bố chi tiết.
  }

  const principal = await credentialService.verify({
    userId: credentials.userId,
    password: credentials.password
  });

  if (!principal || !principal.active) {
    throw invalidCredentials();
  }

  return principal;
}

async function listOrders(request) {
  const principal = await authenticateBasic(request);
  requirePermission(principal, "orders.read");

  // Truy vấn phải giới hạn theo tenant/quyền từ principal tin cậy.
  return orderService.listVisibleTo(principal);
}
```

Hàm `assertTrustedSecureTransport` phải dựa vào kết nối TLS thực tế hoặc thông tin từ một reverse proxy **được cấu hình tin cậy**; không dựa vào một header do client tùy ý gắn. Trong triển khai thật còn cần kiểm soát số lần thử, lưu mật khẩu an toàn, chống lộ qua thời gian xử lý, giới hạn kích thước request/header và chính sách audit.

Lưu ý:

- Parse credentials bằng một **thư viện đã kiểm thử** hoặc triển khai theo RFC, kiểm soát đầu vào sai cú pháp.
- Không ghi `header`, `userPassBytes` hoặc `password` vào log/trace.
- Không trả lại các giá trị đó trong response hay exception.
- Thực thi xác thực tập trung và phân quyền riêng; một identity đúng không đủ quyền cho mọi bản ghi.
- Bảo vệ các endpoint khác nhau nhất quán, kể cả GraphQL, upload, websocket handshake hoặc health endpoint nếu có yêu cầu bảo vệ riêng.
- Không phản hồi khác nhau theo cách làm lộ danh tính tài khoản hoặc lý do mật khẩu sai.

## 9. So sánh Basic với một số cơ chế xác thực khác

Basic có ưu điểm **rất dễ triển khai và được nhiều client HTTP hỗ trợ**. Tuy nhiên, cấu trúc gửi lại mật khẩu trong mọi request và thiếu cơ chế token hết hạn/phạm vi quyền ở tầng Basic khiến nó không phải lựa chọn tối ưu cho nhiều hệ thống hiện đại.

| Cơ chế | Thông tin client gửi | Điểm mạnh | Giới hạn cần cân nhắc |
|---|---|---|---|
| **HTTP Basic** | User-id và password trong Base64 | Đơn giản, hỗ trợ rộng | Bí mật dài hạn được gửi ở mỗi request; cần TLS, rotation, giới hạn quyền |
| **Bearer access token** | Token trong `Authorization: Bearer ...` | Có thể ngắn hạn, tích hợp OAuth scopes và quản lý vòng đời | Token bị lộ cũng có thể bị tái sử dụng; vẫn cần TLS và kiểm soát lưu trữ |
| **OAuth 2.0 Client Credentials** | Client xác thực với authorization server để lấy access token | Phù hợp nhiều tích hợp máy–máy có quyền và token lifetime rõ | Cần quản lý client credentials, authorization server và token validation |
| **mTLS** | Chứng chỉ client trong quá trình TLS handshake | Xác thực hai đầu kết nối, hữu ích trong môi trường dịch vụ | Quản lý PKI, cấp phát/rotate chứng chỉ, liên kết danh tính với quyền |
| **Request signing** | Chữ ký gắn với request, timestamp/nonce theo giao thức | Có thể giảm rủi ro tái sử dụng một thông điệp và kiểm chứng nội dung | Thiết kế chuẩn hóa, quản lý khóa, chống replay và đồng hồ phức tạp |

Các cơ chế có thể **kết hợp**. Ví dụ hệ thống dùng OAuth access token ở tầng API và mTLS giữa các dịch vụ. Không nên đổi Basic sang một API key tĩnh rồi cho rằng nguy cơ tiết lộ bí mật đã biến mất; API key tĩnh cũng cần bảo mật đường truyền và vòng đời.

### Khi nào có thể cân nhắc Basic?

Basic có thể chấp nhận được cho **tích hợp đóng, số lượng client ít, môi trường kiểm soát tốt, yêu cầu đơn giản**, với điều kiện có HTTPS từ đầu đến cuối phạm vi tin cậy, credentials chuyên biệt, phân quyền tối thiểu, lưu trữ an toàn, rotation và kiểm soát truy cập/log. Nếu hệ thống cần đăng nhập người dùng cuối, đăng xuất chủ động, MFA, ủy quyền theo phạm vi hoặc token sống ngắn, giải pháp khác như OAuth 2.0/OpenID Connect thường phù hợp hơn.

## 10. Định nghĩa Basic trong OpenAPI

OpenAPI mô tả HTTP Basic bằng **security scheme** có `type: http` và `scheme: basic`. Ví dụ một tài liệu tối giản:

```yaml
openapi: 3.1.0
info:
  title: Integration Orders API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    basicAuth:
      type: http
      scheme: basic
      description: >
        Cần HTTPS. Tài khoản tích hợp riêng, quyền tối thiểu,
        không ghi Authorization vào log.
paths:
  /v1/me:
    get:
      security:
        - basicAuth: []
      responses:
        "200":
          description: Danh tính đã xác thực
        "401":
          description: Thiếu hoặc không hợp lệ thông tin xác thực
          headers:
            WWW-Authenticate:
              description: Basic authentication challenge
              schema:
                type: string
        "403":
          description: Danh tính đã xác thực nhưng không có quyền
```

YAML này chỉ minh họa cơ chế và phản hồi; trong tài liệu đầy đủ cần mô tả response schema, cách quản lý tài khoản tích hợp, realm, rate limit, lỗi và chính sách quyền theo từng operation. Một khai báo OpenAPI **không tự cấu hình TLS, không tự mã hóa bí mật và không thay thế middleware xác thực**.

Tài liệu vận hành nên nêu rõ:

- Môi trường thử nghiệm và production đều sử dụng HTTPS.
- Client phải kiểm tra chứng chỉ và hostname.
- Endpoint nào yêu cầu Basic, realm nào được công bố, có dùng UTF-8 không.
- Cách lấy, lưu, rotate và thu hồi credentials; ai có quyền quản trị.
- Phạm vi quyền, tenant isolation và điều kiện lỗi.
- Chính sách retry, rate limit và hướng xử lý khi credentials hết hạn.
- Những điểm hệ thống không được log hoặc phản hồi bí mật.

## 11. Bảo vệ bí mật trong logging, tracing và vận hành

Một request đi qua nhiều lớp quan sát: web server, CDN/API gateway, reverse proxy, application middleware, service mesh, APM và hệ thống thu thập log. **Chỉ cần một lớp ghi lại Authorization header là toàn bộ quyền bảo vệ đường truyền có thể bị vô hiệu hóa đối với bản copy đó.**

Cách ghi log an toàn hơn:

```json
{
  "requestId": "req_8F2",
  "method": "GET",
  "route": "/v1/orders",
  "authScheme": "Basic",
  "principalId": "integration-partner-a",
  "status": 200,
  "durationMs": 34
}
```

Ví dụ trên ghi tên scheme và ID danh tính đã xác minh, không chứa giá trị `Authorization` hay mật khẩu. Khi log định danh, cần tuân thủ chính sách riêng tư và quyền truy cập log của tổ chức.

Tránh:

```json
{
  "authorization": "Basic ZGVtbzpzZWNyZXQ=",
  "password": "secret"
}
```

Đó là một ví dụ **không an toàn**, dù credentials chỉ mang tính minh họa. Việc che bí mật nên diễn ra **trước khi log/tracing ghi ra hệ thống**, bao gồm đường lỗi exception, debug request dump và export dữ liệu hỗ trợ. Chặn hiển thị trong giao diện xem log sau khi đã lưu là chưa đủ.

Các response chứa dữ liệu cá nhân hoặc bí mật khác cũng phải có chính sách cache phù hợp, ví dụ `Cache-Control: no-store` khi cần. Hãy phân biệt việc **không lưu response nhạy cảm** với việc **không lưu request header nhạy cảm**: hai rủi ro ở các lớp khác nhau và đều cần xử lý.

### 11.1. Quan sát mà không tiết lộ mật khẩu

Có thể theo dõi:

- Số lần xác thực Basic thành công/thất bại theo endpoint và danh tính đã được xác minh khi phù hợp.
- Thay đổi tỷ lệ `401` sau khi rotate credentials.
- Lỗi `403` do quyền hoặc tenant policy.
- Số lần `429`, số địa chỉ nguồn hoặc mẫu thử bất thường trong phạm vi pháp lý/chính sách.
- Độ trễ kiểm tra credentials và sức khỏe credential store.
- Việc sử dụng credentials sắp hết hạn hoặc đã thu hồi.

Không biến metric, trace tag hoặc alert thành nơi chứa mật khẩu. Khi điều tra một sự cố cần tra cứu bằng request ID và sự kiện audit, không yêu cầu người dùng gửi password hay header Basic qua ticket.

## 12. Kiểm thử tích hợp và các trường hợp biên

Bộ kiểm thử cần bao phủ cả **ngữ nghĩa HTTP Basic** lẫn **bảo vệ thông tin trên toàn tuyến**:

| Trường hợp | Thiết lập | Kết quả cần kiểm chứng |
|---|---|---|
| Thiếu credentials | Gọi endpoint được bảo vệ không có `Authorization` | `401`, có `WWW-Authenticate: Basic ...` |
| User-id hoặc password sai | Gửi Basic giả định nhưng không hợp lệ | `401`, không tiết lộ tài khoản nào tồn tại |
| Header sai cú pháp | Base64 không hợp lệ hoặc thiếu dấu phân cách | Không crash; từ chối theo hợp đồng, thường `401` |
| Ký tự có dấu | User-id/password có Unicode theo chính sách | Client/server thống nhất UTF-8/charset, không sai lệch |
| Dấu `:` trong password | Chuỗi dạng `demo:pass:extra` | Tách ở dấu hai chấm đầu tiên |
| Dùng HTTP plaintext | Gọi `http://` với Basic | Không chấp nhận truyền credentials qua HTTP |
| Chứng chỉ không đáng tin | Server dùng cert sai hostname/chưa tin cậy | Client từ chối, không tắt xác minh TLS |
| Redirect khác origin | Server trả chuyển hướng sang host khác | Không chuyển Basic credentials sang host đó |
| Gateway nhận auth | TLS terminate ở gateway, backend phía sau | Mỗi hop nhạy cảm được bảo vệ, header/identity có ranh giới tin cậy |
| Credentials hợp lệ, thiếu quyền | Danh tính không được đọc tenant B | `403` hoặc `404` theo visibility policy |
| Nhiều lần thử sai | Gửi nhiều yêu cầu xác thực thất bại | Giới hạn tốc độ/giám sát hoạt động theo chính sách |
| Rotation | Đổi mật khẩu của tài khoản tích hợp | Client mới hoạt động, bản cũ bị thu hồi theo kế hoạch |
| Thu hồi sau rò rỉ | Vô hiệu hóa credentials cũ | Không thể tiếp tục dùng thông tin đã thu hồi |
| Log và trace | Gửi request thành công và thất bại | Không lưu `Authorization`/password trong bất kỳ đường ghi nào |
| Cache response | Gọi endpoint dữ liệu riêng tư | Không rò rỉ dữ liệu giữa người dùng/tenant |
| Browser tự đính kèm Basic | Thử thao tác có tác dụng phụ từ ngữ cảnh browser | Có kiểm soát chống CSRF/Origin phù hợp mô hình |
| Retry thao tác ghi | Timeout sau request có tác dụng phụ | Không tự nhân đôi thao tác; dùng idempotency khi được hỗ trợ |

Ngoài kiểm thử chức năng, cần chạy **kiểm tra cấu hình triển khai** để xác nhận HTTP plaintext không được sử dụng và chứng chỉ TLS được kiểm chứng trên môi trường thật. Đối với môi trường đa lớp proxy, thử chính sách chặn header và masking qua cả đường lỗi 4xx, 5xx và request timeout.

## 13. Tình huống thực hành: đối tác đồng bộ đơn hàng

Một đối tác gọi `GET /v1/orders` mỗi 5 phút để đồng bộ đơn. Ban đầu đối tác đề xuất:

```text
URL: http://api.example.test/v1/orders
Authorization: Basic <base64(partner:password)>
Tài khoản: admin chia sẻ giữa nhiều đối tác
Lưu cấu hình: file trong repository
Log: toàn bộ request header để dễ debug
```

Thiết kế này có nhiều vấn đề:

1. HTTP không bảo vệ mật khẩu trên đường truyền.
2. Tài khoản chung quá quyền khiến không thể thu hồi riêng từng đối tác và khó audit.
3. Password trong repository có thể lan sang máy phát triển, CI, bản sao và lịch sử Git.
4. Log request header làm lộ credentials ngay cả khi sau này chuyển sang HTTPS.

Một hợp đồng vận hành phù hợp hơn:

```text
Base URL: https://api.example.test
Authentication: HTTP Basic, realm="partner-orders"
Credential: một danh tính riêng cho từng đối tác
Transport: TLS được xác minh, không redirect credentials sang origin khác
Authorization: chỉ quyền orders.read của tenant được giao
Secrets: secret manager; rotation/revocation có quy trình
Logging: redact Authorization, correlation bằng requestId
Error handling: 401/403/429 phân biệt rõ
```

Với tích hợp phát triển mới, nhóm có thể đánh giá OAuth 2.0 Client Credentials và access token sống ngắn để giảm việc gửi mật khẩu dài hạn trong mọi request. Dù chọn cơ chế nào, vẫn phải bảo vệ đường truyền, giới hạn quyền và quản lý thông tin bí mật tại nơi lưu trữ.

### Câu hỏi tự kiểm tra

1. Vì sao `Basic ZGVtbzpzZWNyZXQ=` không được coi là dữ liệu đã mã hóa bảo mật?
2. Một client gọi HTTP rồi nhận redirect sang HTTPS: tại sao vẫn có thể đã lộ mật khẩu?
3. Credentials đúng nhưng truy cập tài nguyên tenant khác: nên xem đây là lỗi xác thực hay phân quyền?
4. Vì sao đánh dấu header `Authorization` là “ẩn trong UI log” vẫn chưa đủ?
5. Khi một tài khoản Basic bị lộ và dùng chung cho 10 đối tác, khó khăn lớn nhất của việc thu hồi là gì?

**Đáp án gợi ý:** (1) Base64 giải mã được mà không cần khóa; (2) header đã đi qua kết nối HTTP ban đầu; (3) phân quyền và visibility policy, thường `403` hoặc `404`; (4) dữ liệu có thể đã được lưu, truyền hoặc sao chép trước khi che ở UI; (5) không thể biết/thu hồi riêng nguồn bị lộ, mọi đối tác có thể phải thay credentials và quyền bị chia sẻ quá rộng.

## 14. Checklist khi bắt buộc sử dụng HTTP Basic

- [ ] Chỉ gọi API qua HTTPS/TLS với certificate và hostname được xác minh.
- [ ] Không gửi `Authorization` qua HTTP plaintext, qua redirect sang origin khác hoặc sang giao thức kém an toàn.
- [ ] Gateway/proxy/backend có ranh giới tin cậy và kênh bảo vệ phù hợp.
- [ ] Cú pháp `Authorization: Basic ...`, realm và chính sách Unicode/charset được tài liệu hóa.
- [ ] Trả `401` kèm challenge `WWW-Authenticate` đúng chuẩn khi xác thực thiếu/sai.
- [ ] Tách xác thực khỏi phân quyền; giới hạn quyền theo tenant, tài nguyên và thao tác.
- [ ] Credentials của mỗi ứng dụng/tích hợp riêng, mật khẩu mạnh, không dùng tài khoản quản trị chung.
- [ ] Lưu bí mật trong cơ chế quản lý an toàn; không ghi vào mã nguồn, URL, shell history hoặc process args.
- [ ] Có quy trình rotation, revoke, ứng phó lộ bí mật và audit.
- [ ] Log/trace/error response không chứa header Basic, password hay dữ liệu bí mật có thể khôi phục.
- [ ] Có rate limit, chống thử mật khẩu hàng loạt, giám sát bất thường và xử lý lỗi nhất quán.
- [ ] Có kiểm thử Unicode, dấu hai chấm, header sai, TLS, proxy, redirect và CSRF khi browser có liên quan.
- [ ] Client retry có kiểm soát, không lặp thử sai mật khẩu vô hạn; thao tác ghi có chính sách idempotency.
- [ ] Đã đánh giá liệu Basic có còn phù hợp với yêu cầu phiên đăng nhập, MFA, quyền hạn và vòng đời credentials hay không.

**HTTP Basic là cơ chế truyền cặp user-id/mật khẩu trong header, không phải cơ chế tự bảo vệ mật khẩu.** Base64 giúp biểu diễn dữ liệu; **TLS được xác minh đúng** bảo vệ dữ liệu khi đi trên đường truyền; còn quản lý bí mật, phân quyền, logging an toàn và vòng đời credentials bảo vệ toàn bộ hệ thống tích hợp. Khi không thể đáp ứng các điều kiện đó, cần cân nhắc một phương án xác thực phù hợp hơn thay vì chỉ thay đổi cách encode header.

### Tài liệu chuẩn để đối chiếu

- **RFC 7617 — The 'Basic' HTTP Authentication Scheme**: https://www.rfc-editor.org/rfc/rfc7617
- **RFC 9110 — HTTP Semantics**, phần HTTP Authentication, `401 Unauthorized` và `403 Forbidden`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3**: https://www.rfc-editor.org/rfc/rfc8446
- **RFC 9457 — Problem Details for HTTP APIs**: https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**, HTTP Basic security scheme: https://spec.openapis.org/oas/v3.1.1.html
- **OWASP — Authentication Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
- **OWASP — Transport Layer Security Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html
- **OWASP — Secrets Management Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
