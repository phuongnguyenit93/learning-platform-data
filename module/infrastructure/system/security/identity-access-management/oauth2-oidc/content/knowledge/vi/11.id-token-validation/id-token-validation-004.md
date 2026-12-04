# Kiểm tra exp, iat và các ràng buộc thời gian

ID token trong OpenID Connect (OIDC) là bằng chứng xác thực do OpenID Provider (OP) phát hành cho client. Khi xác minh ID token, client phải kiểm tra chữ ký và các claim theo OIDC, trong đó các claim thời gian giúp xác định token đã hết hạn, được phát hành vào lúc nào và có đáp ứng yêu cầu về độ mới của lần xác thực hay không.

Ba khái niệm cần phân biệt là:

- `exp` — thời điểm token hết hạn. Client không được chấp nhận ID token sau thời điểm này, có thể áp dụng một khoảng dung sai đồng hồ nhỏ theo chính sách.
- `iat` — thời điểm token được phát hành. Claim này cho biết tuổi của token; nó không phải thời điểm người dùng đăng nhập và cũng không tự nó quyết định token còn hiệu lực hay không.
- `auth_time` — thời điểm OP xác thực người dùng. Khi ứng dụng yêu cầu xác thực gần đây bằng `max_age`, client cần kiểm tra claim này để xác định lần xác thực có đủ mới hay không.

JWT còn định nghĩa `nbf` (not before). Nếu claim này có mặt trong ID token, client phải bảo đảm token chưa được sử dụng trước thời điểm được phép. Tất cả các giá trị thời gian trên thường dùng định dạng NumericDate: số giây kể từ Unix epoch tại 00:00:00 UTC ngày 1/1/1970. Không được nhầm giây với mili giây hoặc diễn giải theo múi giờ địa phương.

## Ý nghĩa và quy tắc kiểm tra từng claim

| Claim | Ý nghĩa | Cách kiểm tra thời gian |
|---|---|---|
| `exp` | Thời điểm hết hạn của ID token | Thời gian hiện tại phải trước `exp`, có thể cộng dung sai đồng hồ nhỏ được cấu hình |
| `iat` | Thời điểm OP phát hành ID token | Kiểm tra giá trị hợp lệ, không nằm quá xa trong tương lai; áp dụng chính sách tuổi token nếu hệ thống có yêu cầu |
| `nbf` | Thời điểm token bắt đầu có hiệu lực, nếu có | Thời gian hiện tại phải bằng hoặc sau `nbf`, có tính dung sai nhỏ nếu chính sách cho phép |
| `auth_time` | Thời điểm OP xác thực người dùng | Khi yêu cầu `max_age`, kiểm tra lần xác thực gần nhất đáp ứng giới hạn tuổi xác thực |
| `max_age` | Tham số request giới hạn thời gian kể từ lần xác thực người dùng | Client đối chiếu với `auth_time` trong ID token; đây là tham số yêu cầu, không phải claim token |

OIDC yêu cầu ID token có `iat` và `exp`. `nbf` là claim thời gian JWT tùy chọn; không nên giả định mọi ID token đều chứa nó. `auth_time` cần được trả về khi request có `max_age` theo quy tắc OIDC. Client phải kiểm tra sự hiện diện của claim theo ngữ cảnh request và profile đang sử dụng.

## Kiểm tra exp: token còn trong thời hạn hay không?

`exp` biểu thị thời điểm ID token hết hiệu lực. Client chỉ chấp nhận token nếu thời gian hiện tại còn trước `exp`, sau khi áp dụng clock skew leeway nhỏ nếu cần. Nếu token đã hết hạn, chữ ký hợp lệ cũng không làm token trở lại hợp lệ.

Ví dụ ID token có:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "web-client",
  "iat": 1796400000,
  "exp": 1796403600
}
```

Các con số trên chỉ minh họa NumericDate. Nếu thời điểm hiện tại đã vượt `exp`, client phải từ chối ID token. Không được gia hạn token bằng cách sửa payload, tăng `exp` hoặc chỉ dựa vào việc người dùng vẫn có một phiên ứng dụng đang hoạt động.

Leeway (dung sai đồng hồ) được dùng để xử lý sai lệch nhỏ giữa đồng hồ client và OP. Ví dụ, nếu hệ thống cho phép lệch tối đa 60 giây, phép kiểm tra có thể chấp nhận một token trong khoảng rất ngắn quanh ranh giới hết hạn theo chính sách đã thống nhất. Leeway không phải cách kéo dài tuổi token tùy ý. Giá trị quá lớn làm tăng khoảng thời gian token đã hết hạn vẫn được chấp nhận và có thể mở rộng cơ hội phát lại.

## Kiểm tra iat: token được phát hành khi nào?

`iat` là thời điểm OP phát hành ID token. Claim này giúp client nhận biết token mới hay cũ và phát hiện một số tình huống sai lệch thời gian. `iat` phải là NumericDate hợp lệ. Nếu `iat` nằm trong tương lai vượt quá dung sai đồng hồ cho phép, client nên từ chối token vì thời gian phát hành không hợp lý.

Tuy nhiên, `iat` không có nghĩa là thời điểm người dùng vừa nhập mật khẩu hoặc hoàn tất MFA. OP có thể phát hành ID token mới cho một phiên đăng nhập đã được xác thực trước đó. Ví dụ, khi dùng refresh token, OP có thể phát hành ID token mới với `iat` mới nhưng `auth_time` vẫn phản ánh lần xác thực người dùng ban đầu. Vì vậy, không dùng `iat` thay cho `auth_time` khi cần xác định độ mới của xác thực.

OIDC không đặt một ngưỡng tuổi tối đa chung cho mọi ID token chỉ dựa trên `iat`. Ứng dụng có thể có chính sách riêng, ví dụ yêu cầu token được phát hành gần đây trong một số thao tác nhạy cảm. Nếu áp dụng, ngưỡng phải được định nghĩa rõ, nhất quán với vòng đời token và không được nhầm với quy tắc bắt buộc của `exp`.

Ví dụ:

```text
iat = 12:00:00 UTC
exp = 13:00:00 UTC
now = 12:45:00 UTC
```

Token được phát hành cách đây 45 phút và vẫn chưa hết hạn. `iat` giúp xác định tuổi token; `exp` quyết định ranh giới hết hạn. Nếu chính sách yêu cầu token phát hành trong vòng 10 phút, ứng dụng có thể từ chối theo chính sách bổ sung dù `exp` vẫn còn hiệu lực. Đây là chính sách của ứng dụng, không phải một giới hạn tuổi mặc định của OIDC.

## Kiểm tra nbf khi claim xuất hiện

`nbf` có nghĩa token không được chấp nhận trước thời điểm đã chỉ định. Nếu ID token có claim này, client phải kiểm tra thời gian hiện tại đã đến hoặc vượt `nbf`, có tính leeway nhỏ nếu được cấu hình. Token có thể có chữ ký hợp lệ và chưa hết hạn nhưng vẫn chưa đến thời điểm được phép sử dụng.

Ví dụ:

```json
{
  "iat": 1796400000,
  "nbf": 1796400300,
  "exp": 1796403600
}
```

Nếu thời gian hiện tại sớm hơn `nbf` ngoài khoảng dung sai, client phải từ chối token. Nếu OP không phát hành `nbf`, client không tự bịa một giá trị thay thế; chỉ kiểm tra claim này khi nó có mặt và được profile áp dụng.

## max_age và auth_time: lần xác thực có đủ mới không?

Một số thao tác cần xác thực gần đây, chẳng hạn thay đổi email, thêm phương thức xác thực, xem dữ liệu nhạy cảm hoặc xác nhận giao dịch quan trọng. Client có thể gửi tham số `max_age` trong authorization request để yêu cầu OP bảo đảm lần xác thực người dùng không cũ hơn khoảng thời gian đã nêu.

Ví dụ:

```text
GET /authorize?
    response_type=code&
    client_id=account-app&
    scope=openid%20profile&
    max_age=300&
    state=<random-state>&
    nonce=<random-nonce>
```

`max_age=300` yêu cầu lần xác thực người dùng không cũ hơn 300 giây theo quy tắc OIDC. Khi request có `max_age`, ID token cần có `auth_time`. Client so sánh thời gian hiện tại với `auth_time` và bảo đảm tuổi xác thực không vượt quá `max_age`, có tính đến clock skew theo chính sách. Nếu lần xác thực đã quá cũ, client cần yêu cầu xác thực lại hoặc từ chối thao tác nhạy cảm.

`auth_time` khác `iat`:

| Tình huống | `iat` | `auth_time` |
|---|---|---|
| Người dùng vừa đăng nhập | Gần thời điểm OP phát hành token | Gần thời điểm OP xác thực người dùng |
| OP phát hành ID token mới từ refresh token | Mới hơn | Có thể vẫn là thời điểm xác thực ban đầu |
| Ứng dụng yêu cầu xác thực trong 5 phút gần nhất | Không đủ để kết luận | Dùng `auth_time` để kiểm tra `max_age` |

Không nên coi việc nhận được ID token mới là bằng chứng người dùng vừa xác thực lại. Nếu yêu cầu bảo mật cần xác thực gần đây, phải kiểm tra `auth_time` và các yêu cầu về mức xác thực như `acr`/`amr` khi chính sách cần.

## Clock skew và đồng bộ thời gian

Clock skew là độ lệch giữa đồng hồ của các thành phần. Nếu đồng hồ client chạy chậm, một token đã hết hạn theo giờ OP có thể bị client chấp nhận lâu hơn. Nếu đồng hồ client chạy nhanh, token hợp lệ có thể bị từ chối sớm. Các hệ thống phân tán cần đồng bộ thời gian và thống nhất cách áp dụng leeway.

Các nguyên tắc nên áp dụng:

- Đồng bộ đồng hồ máy chủ và thiết bị có khả năng bằng nguồn thời gian tin cậy, chẳng hạn NTP được quản lý.
- Dùng UTC và NumericDate theo giây; chuyển đổi đơn vị rõ ràng ở ranh giới hệ thống.
- Cấu hình leeway nhỏ, thống nhất giữa các thành phần và phù hợp với sai lệch thời gian đo được.
- Không tăng leeway lớn chỉ để che lỗi đồng hồ; sửa nguyên nhân đồng bộ thời gian.
- Ghi nhận lỗi xác minh ở mức đủ chẩn đoán nhưng không log toàn bộ ID token hoặc dữ liệu cá nhân nhạy cảm.
- Có cảnh báo khi đồng hồ lệch vượt ngưỡng hoặc khi token bị từ chối liên tục do lỗi thời gian.

## Quy trình xác minh thời gian trong ID token

Client nên xác minh ID token theo thứ tự phù hợp với thư viện OIDC đã được kiểm chứng. Việc kiểm tra thời gian là một phần của quy trình đầy đủ, không thể thay thế xác minh chữ ký, issuer hoặc audience.

1. Nhận ID token từ token response hoặc authorization response theo flow đã cấu hình.
2. Xác minh chữ ký bằng khóa tin cậy của issuer; nếu token được mã hóa, xử lý giải mã theo cấu hình OIDC trước khi kiểm tra claim.
3. Kiểm tra `iss`, `aud` và `azp` khi áp dụng, bảo đảm token được phát hành bởi OP tin cậy và dành cho client này.
4. Kiểm tra `exp`: thời gian hiện tại phải trước thời điểm hết hạn, áp dụng leeway nhỏ đã cấu hình.
5. Kiểm tra `iat`: giá trị NumericDate hợp lệ và không nằm quá xa trong tương lai; nếu có chính sách tuổi token thì áp dụng riêng.
6. Nếu có `nbf`, bảo đảm thời gian hiện tại đã đến thời điểm có hiệu lực.
7. Nếu request có `max_age`, kiểm tra `auth_time` hiện diện và tuổi xác thực không vượt quá giới hạn.
8. Kiểm tra `nonce` nếu đã gửi trong OIDC request, cùng các claim và ràng buộc khác theo flow.
9. Chỉ sau khi mọi kiểm tra thành công mới sử dụng ID token làm bằng chứng xác thực để thiết lập hoặc cập nhật phiên ứng dụng.

```mermaid
flowchart TD
    A[Nhận ID token] --> B[Xác minh chữ ký và issuer]
    B --> C[Kiểm tra audience và azp]
    C --> D[Kiểm tra exp]
    D --> E[Kiểm tra iat và nbf nếu có]
    E --> F{Request có max_age?}
    F -- Có --> G[Kiểm tra auth_time]
    F -- Không --> H[Kiểm tra nonce và ràng buộc OIDC]
    G --> H
    H --> I{Mọi kiểm tra đạt?}
    I -- Có --> J[Chấp nhận kết quả xác thực]
    I -- Không --> K[Từ chối ID token]
```

## Ví dụ: token hợp lệ về chữ ký nhưng không hợp lệ về thời gian

Một ứng dụng web nhận ID token có chữ ký đúng và `aud` trùng client ID. Tuy nhiên, thời điểm hiện tại đã sau `exp` 2 phút. Nếu leeway được cấu hình là 30 giây, token phải bị từ chối. Chữ ký hợp lệ chỉ chứng minh token được ký bởi khóa tương ứng; nó không chứng minh token còn trong thời hạn.

Trong trường hợp khác, token có `exp` ở tương lai nhưng `iat` nằm sau thời điểm hiện tại 10 phút. Giá trị này vượt xa clock skew cho phép và cho thấy dữ liệu thời gian không hợp lý; client nên từ chối thay vì chấp nhận token chỉ vì chưa hết hạn.

Một tình huống nữa: ứng dụng yêu cầu `max_age=300`, OP trả ID token mới với `iat` hiện tại nhưng `auth_time` cách đây 2 giờ. Token mới được phát hành nhưng lần xác thực người dùng không đáp ứng yêu cầu gần đây. Client phải yêu cầu người dùng xác thực lại trước khi thực hiện thao tác nhạy cảm.

## Những lỗi triển khai thường gặp

- Bỏ qua `exp` vì chữ ký ID token hợp lệ.
- So sánh `exp` hoặc `iat` theo mili giây trong khi NumericDate được tính bằng giây.
- Chấp nhận `iat` ở tương lai mà không giới hạn clock skew.
- Dùng `iat` thay cho `auth_time` để xác định người dùng vừa xác thực.
- Cho rằng OIDC quy định một tuổi token tối đa chung từ `iat`; thực tế ứng dụng cần phân biệt chính sách riêng với điều kiện bắt buộc của giao thức.
- Dùng leeway quá lớn khiến token hết hạn vẫn được chấp nhận trong thời gian dài.
- Không kiểm tra `nbf` khi token có claim này.
- Gửi `max_age` nhưng không kiểm tra `auth_time` trong ID token.
- Tự sửa claim thời gian hoặc kéo dài `exp` để xử lý lỗi đồng hồ.
- Chỉ kiểm tra claim thời gian mà bỏ qua chữ ký, issuer, audience, nonce và các ràng buộc OIDC khác.

## Tự kiểm tra

1. `exp` và `iat` khác nhau như thế nào? Vì sao chữ ký hợp lệ không đủ để chấp nhận token đã hết hạn?
2. NumericDate dùng đơn vị nào và cần chú ý gì khi chuyển đổi sang thời gian trong ứng dụng?
3. Khi ID token có `nbf`, client phải kiểm tra điều gì?
4. Vì sao `iat` mới không chứng minh người dùng vừa đăng nhập?
5. Khi gửi `max_age=300`, client cần kiểm tra claim nào và xử lý ra sao nếu lần xác thực quá cũ?
6. Clock skew leeway giúp gì và vì sao không nên đặt giá trị quá lớn?

Người học nắm vững bài này khi có thể giải thích chính xác ý nghĩa của `exp`, `iat`, `nbf` và `auth_time`, thực hiện so sánh thời gian theo NumericDate/UTC với dung sai nhỏ, và phân biệt tuổi của token với độ mới của lần xác thực người dùng.
