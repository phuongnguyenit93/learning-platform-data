# Trạng thái khóa chủ động, thụ động và vô hiệu hóa

Khi thay khóa ký của một realm, hệ thống thường phải làm đồng thời hai việc: dùng khóa mới cho dữ liệu mới và tiếp tục kiểm tra được dữ liệu hợp lệ đã được ký bằng khóa cũ. Nếu xóa hoặc vô hiệu hóa khóa cũ quá sớm, người dùng và các tích hợp có thể gặp lỗi dù token chưa hết hạn.

Keycloak có các trạng thái **Active**, **Passive** và **Disabled** để quản lý sự chuyển tiếp này. Muốn vận hành đúng, cần phân biệt trạng thái khóa với khóa đang được chọn để ký, và phân biệt trạng thái tại Keycloak với tập khóa mà ứng dụng bên ngoài đang tin cậy.

Bài này tập trung vào khóa bất đối xứng của realm dùng để ký và xác minh. Những khái niệm liên quan đến mục đích khóa, thuật toán và cache được đưa vào để giải thích hành vi; đây không phải hướng dẫn thay mọi loại credential trong hệ thống.

## 1. Khóa ký của realm bảo vệ điều gì?

Với chữ ký bất đối xứng, thành phần ký dùng private key, còn thành phần xác minh dùng public key tương ứng. Bên xác minh không cần giữ private key để kiểm tra chữ ký.

Đối với OIDC, một ví dụ quen thuộc là token có chữ ký của Keycloak. API hoặc ứng dụng lấy public key từ nguồn đã được tin cậy để xác minh. Đối với các tích hợp khác, khóa còn có thể liên quan đến chữ ký hoặc dữ liệu giao thức khác; cần xác định đúng nơi sử dụng trước khi thay trạng thái.

Một realm có thể có nhiều khóa hoặc provider phục vụ thuật toán và mục đích khác nhau. Khi lập kế hoạch, đừng chỉ ghi “khóa của realm”. Hãy ghi rõ **realm nào, provider nào, key ID nào, thuật toán nào, dùng cho mục đích nào**.

Không nhầm các đối tượng sau:

| Đối tượng | Ý nghĩa |
|---|---|
| Khóa ký realm | Tạo và kiểm tra chữ ký của dữ liệu do realm phát hành |
| Client secret | Credential xác thực một confidential client theo cấu hình của client |
| Mật khẩu người dùng | Credential của người dùng trong cơ chế xác thực tương ứng |
| Chứng thư hoặc khóa TLS | Bảo vệ kết nối tại endpoint phục vụ HTTPS |
| Phiên đăng nhập | Trạng thái hoạt động của người dùng và các client liên quan |

Thay trạng thái khóa ký không tự đổi client secret, mật khẩu hay chứng thư TLS. Nó cũng không tương đương thao tác đăng xuất toàn bộ phiên. Các quan hệ ảnh hưởng giữa chúng cần được đánh giá theo luồng sử dụng thực tế.

## 2. Đọc ba trạng thái theo hành vi

Trong phạm vi khóa ký đang xét, có thể hiểu ba trạng thái như sau:

| Trạng thái | Dùng để tạo chữ ký mới | Tiếp tục phục vụ xác minh tại Keycloak | Vai trò thường gặp |
|---|---|---|---|
| **Active** — chủ động | Có khả năng được chọn nếu phù hợp thuật toán, mục đích và thứ tự provider | Có | Ứng viên ký dữ liệu mới |
| **Passive** — thụ động | Không được chọn để ký mới | Có | Giữ khả năng kiểm tra dữ liệu đã ký trước đó |
| **Disabled** — vô hiệu hóa | Không | Không được dùng qua cơ chế chọn khóa đang bật | Ngừng sử dụng khóa tại Keycloak |

`Passive` không có nghĩa là chữ ký cũ đã hết hạn, và `Disabled` không làm thay đổi toán học của chữ ký. Nó thay đổi cách Keycloak cho phép sử dụng khóa trong các thao tác liên quan. Cơ chế Keycloak chỉ chọn khóa `Active` khi cần khóa chủ động; tra khóa để xác minh yêu cầu khóa còn được bật. [Cơ chế lựa chọn khóa của Keycloak 26.8.2](https://github.com/keycloak/keycloak/blob/26.8.2/services/src/main/java/org/keycloak/keys/DefaultKeyManager.java).

Một khóa Passive vẫn phải được bảo vệ như tài sản nhạy cảm nếu private key còn được lưu. Việc ngừng ký mới không làm private key mất khả năng tạo chữ ký nếu một bên khác đã lấy được nó.

Vì vậy, trạng thái Passive phù hợp với giai đoạn chuyển tiếp có kiểm soát. Nó không phải nơi an toàn để giữ một khóa đã bị lộ và tiếp tục tin mọi chữ ký gắn với khóa đó.

## 3. Hai cờ `Active` và `Enabled` tạo ra trạng thái nào?

Trong cấu hình provider, hai cờ có ý nghĩa khác nhau:

- `Active` cho biết khóa có được đưa vào diện sử dụng chủ động hay không.
- `Enabled` cho biết khóa có còn được bật để sử dụng hay không.

Bảng sau giúp đọc cấu hình tránh nhầm:

| `Enabled` | `Active` | Trạng thái suy ra |
|---|---|---|
| On | On | Active |
| On | Off | Passive |
| Off | On hoặc Off | Disabled |

Cờ `Enabled` có vai trò quyết định việc vô hiệu hóa: khi nó là Off, một giá trị Active còn lưu là On không làm khóa tiếp tục hoạt động. [Định nghĩa trạng thái khóa của Keycloak](https://github.com/keycloak/keycloak/blob/26.8.2/core/src/main/java/org/keycloak/crypto/KeyStatus.java).

Trong Admin Console, đường đi thường là **Realm settings → Keys → Providers**, rồi mở provider cần thay đổi. Để chuyển thụ động, đặt **Active = Off** trong khi vẫn giữ Enabled. Để vô hiệu hóa, đặt **Enabled = Off** rồi lưu. Tên và bố cục một số điều khiển có thể khác theo phiên bản. [Đặt khóa Passive](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_making_keys_passive), [Vô hiệu hóa khóa](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_disabling_keys).

Trước thao tác, xác nhận đúng realm và provider. Nếu provider cung cấp nhiều khóa hoặc phục vụ nhiều nhu cầu, một thay đổi ở cấp provider có thể ảnh hưởng rộng hơn một dòng khóa đang nhìn trên màn hình.

Sau thao tác, đọc lại trạng thái thực tế và quan sát hành vi ký, xác minh. Không chỉ dựa vào thông báo lưu thành công để kết luận toàn bộ luồng tích hợp đã hoạt động đúng.

## 4. `Active` chưa chắc là khóa đang ký mới

Một khóa có trạng thái Active vẫn có thể không được chọn nếu một provider phù hợp khác có priority cao hơn. Vì thế, cần phân biệt:

1. **Trạng thái Active:** khóa được phép tham gia việc chọn khóa chủ động.
2. **Khóa được chọn:** khóa thực tế dùng cho thao tác với thuật toán và mục đích đang yêu cầu.

Keycloak xét provider theo priority và chọn khóa Active phù hợp. Priority lớn hơn được ưu tiên; việc thay priority không tự tạo ra cặp khóa mới. [Cấu hình và ưu tiên khóa realm](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_realm_keys).

Ví dụ dưới đây là dữ liệu minh họa, không phải bảng cấu hình trích từ một hệ thống thật:

| Khóa | Mục đích | Thuật toán | Trạng thái | Priority |
|---|---|---|---|---:|
| K-A | Ký | RS256 | Active | 100 |
| K-B | Ký | RS256 | Active | 200 |
| K-C | Ký | ES256 | Active | 300 |

Với yêu cầu ký RS256, K-B là ứng viên được ưu tiên hơn K-A. K-C có priority cao hơn nhưng không khớp thuật toán đó, nên không thay K-B trong yêu cầu RS256. Với yêu cầu ES256, việc chọn khóa phải xét tập khóa phù hợp ES256.

Đây là lý do không nên diễn giải “khóa priority cao nhất” mà bỏ qua thuật toán và mục đích. Cũng không nên kết luận rằng cả realm chỉ có đúng một khóa hoạt động cho mọi nhu cầu mật mã.

Nếu muốn một khóa cũ chắc chắn không còn là ứng viên ký mới trong quá trình chuyển tiếp, có thể chuyển nó Passive sau khi đã có khóa thay thế hoạt động đúng. Tránh dựa vào các priority bằng nhau như một cách biểu đạt ý định vận hành; cấu hình có thứ tự rõ ràng dễ kiểm chứng hơn.

Không đặt tất cả khóa phù hợp thành Passive hoặc Disabled với giả định rằng Keycloak sẽ tự tạo khóa thay thế đúng ý định. Một số cơ chế có thể có xử lý dự phòng, nhưng kế hoạch vận hành cần chỉ định và kiểm chứng khóa thay thế cụ thể.

## 5. Mô hình chuyển tiếp với hai khóa

Giả sử realm đang ký bằng K-A và cần chuyển sang K-B trong một đợt thay khóa định kỳ.

```text
Trước chuyển đổi:
  K-A = Active, được chọn để ký
  K-B = chưa tham gia

Giai đoạn chuyển tiếp:
  K-B = Active, được chọn để ký mới
  K-A = Passive, tiếp tục phục vụ xác minh cũ

Sau khi kết thúc nhu cầu dùng K-A:
  K-B = Active
  K-A = Disabled hoặc được loại bỏ theo chính sách lưu giữ
```

Sơ đồ thể hiện một phương án có giai đoạn chồng lấp; việc công bố hoặc chuẩn bị khóa mới trước thời điểm chuyển ký phải phù hợp với các bên xác minh của hệ thống.

Điểm cần giữ là K-B đã hoạt động cho dữ liệu mới trong khi K-A còn phục vụ dữ liệu cũ. Nếu bỏ K-A ngay khi thấy token đầu tiên mang K-B, bạn chỉ chứng minh được việc phát hành mới, chưa chứng minh được rằng tất cả dữ liệu còn hiệu lực đã rời khỏi K-A.

Ví dụ dòng thời gian:

| Thời điểm | Quan sát |
|---|---|
| 09:55 | Một ứng dụng nhận token ký bằng K-A |
| 10:00 | Chuyển ký mới sang K-B, K-A thành Passive |
| 10:01 | Người dùng mới nhận token ký bằng K-B |
| 10:02 | API vẫn nhận token K-A còn hạn từ ứng dụng trước |

Ở 10:02, giữ public key K-A để xác minh có thể là hành vi đúng trong kế hoạch chuyển tiếp. Nó không phải bằng chứng rằng chuyển khóa đã thất bại. Điều cần kiểm tra riêng là có còn dữ liệu mới tiếp tục được ký bằng K-A ngoài ý định hay không.

Tài liệu Keycloak mô tả việc token và cookie chuyển dần sang khóa mới; token offline cũng cần được xét vì các ứng dụng phải làm mới trước khi khóa cũ bị loại bỏ. [Thay khóa và dữ liệu còn dùng khóa cũ](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_rotating_keys).

## 6. `kid` và JWKS giúp quan sát điều gì?

Trong JWT có chữ ký, header thường chứa `kid` để giúp bên nhận tìm khóa phù hợp. Ví dụ minh họa một header đã giải mã:

```json
{
  "alg": "RS256",
  "kid": "EXAMPLE-KEY-B",
  "typ": "JWT"
}
```

Đây không phải một token đầy đủ và không mô tả bắt buộc header của mọi loại token Keycloak. Các giá trị được đặt để minh họa quan hệ giữa `alg`, `kid` và khóa xác minh.

`kid` là gợi ý định danh khóa; nó không tự chứng minh chữ ký đúng. Bên xác minh vẫn phải lấy khóa từ nguồn tin cậy, kiểm tra thuật toán được chấp nhận và thực hiện xác minh theo loại token. Không tin một header chỉ vì nó tự khai tên một khóa quen thuộc. [JSON Web Key, key ID](https://www.rfc-editor.org/rfc/rfc7517.html#section-4.5).

Trong OIDC, ứng dụng thường nhận địa chỉ JWKS qua metadata của issuer. Với Keycloak 26.8.2, JWKS của realm được tạo từ các khóa còn bật, có public key và thuộc loại được hỗ trợ. Vì Passive vẫn là trạng thái được bật, public key của nó có thể tiếp tục được công bố; Disabled không được đưa vào tập đó. [Cách Keycloak công bố JWKS của realm](https://github.com/keycloak/keycloak/blob/26.8.2/services/src/main/java/org/keycloak/protocol/oidc/utils/JWKSServerUtils.java).

Có thể lập bảng quan sát trong một ca thử:

| Dữ kiện | K-A Passive, K-B được chọn ký mới |
|---|---|
| `kid` của token mới | K-B |
| Public key dùng cho token cũ | K-A vẫn có thể lấy từ JWKS |
| Token cũ còn hạn | Có thể tiếp tục được chấp nhận nếu mọi kiểm tra khác đạt |
| Private key trong JWKS | Không được công bố |

Không dùng việc một khóa xuất hiện trong JWKS để suy ra nó đang được dùng ký mới. JWKS cung cấp dữ liệu công khai phục vụ các chức năng được khai báo; nó không phải nhật ký về khóa nào vừa tạo chữ ký.

Public key có thể được chia sẻ cho bên xác minh. Private key phải ở nơi quản lý khóa phù hợp, không gửi cho API chỉ để API kiểm tra token.

## 7. Vì sao Disabled chưa phải thu hồi tức thời trên mọi API?

Một ứng dụng xác minh JWT cục bộ có thể đã tải public key K-A và giữ trong cache hoặc cấu hình. Khi Keycloak đổi K-A thành Disabled, ứng dụng đó không tự nhận biết trạng thái mới nếu không có cơ chế cập nhật tương ứng.

Chuỗi sau vẫn có thể xảy ra:

```text
Keycloak: K-A đã Disabled
            |
            | JWKS hiện tại không còn công bố K-A
            v
API: vẫn giữ public key K-A từ lần tải trước
            |
            v
API tiếp tục kiểm tra chữ ký bằng bản khóa đã giữ
```

Xét riêng về mật mã, chữ ký do K-A tạo vẫn có thể xác minh bằng public key K-A. Việc khóa còn được tin cậy ở thời điểm hiện tại là quyết định của bên xác minh và cơ chế phân phối chính sách của hệ thống.

Vì vậy, không thể tuyên bố “mọi token ký bằng khóa này đã bị chặn ở mọi nơi” chỉ dựa vào trạng thái Disabled trên Console. Cần biết:

- Các ứng dụng lấy khóa bằng JWKS, metadata, file cấu hình hay khóa được ghim thủ công?
- Cache được làm mới theo điều kiện nào và có giữ lại khóa cũ không?
- Có nhiều lớp như gateway và API cùng xác minh độc lập không?
- Có cơ chế phân phối chính sách thu hồi được các ứng dụng đó hỗ trợ không?
- Bằng chứng nào cho thấy mỗi bên đã ngừng tin khóa cần loại bỏ?

Một API trả lỗi với token cũ không chứng minh tất cả API khác cũng vậy. Ngược lại, API còn chấp nhận token chưa chắc Keycloak chưa đổi trạng thái; có thể nó đang dùng một tập khóa khác.

Những điều này đặc biệt quan trọng khi xử lý khóa bị lộ. Việc chuyển K-A thành Passive vẫn để nó trong vùng tin cậy xác minh; việc Disabled chỉ ở issuer cũng chưa bảo đảm các bên giữ cache đã ngừng tin nó.

## 8. Trạng thái khóa độc lập với thời hạn và điều kiện token

Một token có chữ ký hợp lệ chưa đủ để được chấp nhận. Bên nhận phải kiểm tra các yêu cầu của loại token và ứng dụng, chẳng hạn issuer, audience, thời hạn và phạm vi sử dụng.

| Câu hỏi | Ví dụ |
|---|---|
| Chữ ký có đúng không? | Có thể xác minh bằng public key đáng tin cậy tương ứng |
| Token do ai phát hành? | Issuer đúng với realm được cấu hình |
| Token gửi cho ai? | Audience phù hợp với dịch vụ nhận |
| Token còn dùng được tại thời điểm này không? | Kiểm tra các claim thời gian áp dụng |
| Đây có đúng loại token cần dùng không? | Không dùng ID token thay access token của API |
| Người gọi có được thực hiện hành động không? | Áp dụng quyền và quy tắc tài nguyên |

RFC JWT quy định các claim thời gian như `exp` và `nbf`; các thực hành bảo mật JWT còn yêu cầu xác minh thuật toán và phân biệt cách kiểm tra giữa các loại token. [JWT registered claims](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1), [JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Bởi vậy, một khóa Passive không làm token đã hết hạn trở lại hợp lệ. Một khóa Active cũng không làm token sai audience trở thành được phép gọi API. Ngược lại, token còn hạn vẫn có thể phải bị từ chối nếu khóa của nó không còn nằm trong tập tin cậy theo chính sách hiện tại.

Trạng thái khóa cũng khác thời hạn chứng thư. Nếu khóa có certificate đi kèm, cần đánh giá cách từng tích hợp xử lý certificate và trust của nó. Không mặc định rằng thời điểm hết hạn certificate luôn trùng với thời điểm mọi token dùng khóa đó hết giá trị.

## 9. Chọn thời điểm ngừng giữ khóa Passive

Không có một con số cố định phù hợp mọi realm. Một access token sống ngắn không đại diện cho tất cả dữ liệu dùng khóa trong hệ thống.

Trước khi chuyển khóa cũ từ Passive sang Disabled hoặc loại bỏ, lập danh sách những thứ còn có thể cần khóa đó:

| Nhóm phụ thuộc | Điều cần xác định |
|---|---|
| Access token và ID token | Thời hạn thực tế, client nào nhận và nơi nào xác minh |
| Refresh token hoặc offline token | Cách làm mới, thời gian không hoạt động và hành vi khi khóa cũ mất |
| Cookie hoặc trạng thái SSO liên quan | Khi nào được cập nhật và ảnh hưởng tới người dùng quay lại |
| Liên kết hành động có chữ ký | Thời hạn và trải nghiệm khi không xác minh được |
| Tích hợp SAML | Metadata, trust của SP và cách cập nhật certificate/khóa |
| Dịch vụ giữ khóa cố định | Quy trình thay cấu hình và bằng chứng hoàn tất |

Bảng là gợi ý kiểm kê; chỉ đưa vào những nhóm thực sự áp dụng cho triển khai. Không suy ra rằng mọi đối tượng trong bảng đều dùng cùng một khóa, cùng thuật toán hoặc cùng cơ chế phân phối.

Có thể tính một mốc tối thiểu cho một nhóm token cụ thể:

```text
mốc xem xét ngừng khóa cũ
    >= lần phát hành cuối bằng khóa cũ
       + thời gian còn hiệu lực tối đa của nhóm đó
       + dung sai thời gian và biên vận hành đã chọn
```

Công thức này chỉ hỗ trợ lập kế hoạch cho nhóm đã kiểm kê. Nó không tự giải quyết một offline token hoặc một phiên dài hạn có vòng đời khác. Nếu vẫn còn luồng phát hành ngoài ý định bằng khóa cũ, mốc “lần phát hành cuối” cũng chưa đáng tin cậy.

Điều kiện kết thúc nên kết hợp cấu hình, quan sát và quyết định sản phẩm. Với một số trường hợp, tổ chức có thể chấp nhận yêu cầu người dùng xác thực lại thay vì giữ khóa cũ lâu hơn. Quyết định cần được ghi rõ để hỗ trợ hiểu đúng lỗi sau thay đổi.

## 10. Tách thay khóa định kỳ khỏi xử lý khóa bị lộ

Hai tình huống có mục tiêu khác nhau:

| Tình huống | Mục tiêu chính | Cách nhìn giai đoạn Passive |
|---|---|---|
| Thay khóa định kỳ khi chưa có dấu hiệu bị lộ | Chuyển sang khóa mới và giữ liên tục dịch vụ | Có thể giữ khóa cũ để xác minh trong thời gian đã định |
| Nghi ngờ private key bị lộ | Ngừng phát hành bằng khóa cũ và ngừng tin các chữ ký nguy hiểm | Passive không phải biện pháp loại bỏ niềm tin |

Nếu private key bị lộ, bên có khóa có thể tạo thêm chữ ký. Không thể coi mọi token mang khóa cũ là hợp lệ chỉ vì token tự khai một `iat` gần đây hoặc `exp` trong tương lai. Những claim đó cũng nằm trong dữ liệu mà bên giữ private key có thể ký.

Ứng phó cần phối hợp thay khóa, loại bỏ khóa bị ảnh hưởng khỏi vùng tin cậy của các bên liên quan, đánh giá phiên/token và kiểm tra dấu hiệu sử dụng trái phép. Tài liệu Keycloak mô tả việc tạo khóa mới và loại bỏ khóa bị lộ; phạm vi hoàn tất phải bao gồm cả cách ứng dụng cập nhật trust. [Khóa realm bị lộ](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_compromised_keys).

Không giả định rằng thao tác push một chính sách thu hồi được mọi thư viện OIDC hoặc mọi API hỗ trợ. Cần xác định đúng cơ chế của từng tích hợp. Dịch vụ xác minh JWT cục bộ, gateway và ứng dụng giữ certificate riêng có thể cần các bước khác nhau.

Trong sự cố, gián đoạn có thể là đánh đổi cần thiết. Không kéo dài niềm tin vào khóa đã bị lộ chỉ để giữ hành vi giống đợt thay khóa định kỳ.

## 11. Disabled khác với xóa và hủy vật liệu khóa

Vô hiệu hóa thường giữ lại cấu hình provider hoặc vật liệu liên quan trong hệ thống lưu trữ. Xóa provider loại bỏ một đối tượng cấu hình, nhưng không tự chứng minh mọi bản sao của private key đã bị hủy ở mọi nơi.

Cần phân biệt ba mục tiêu:

1. **Ngừng sử dụng tại runtime:** trạng thái và cấu hình không cho dùng khóa.
2. **Ngừng tin tại các bên xác minh:** các ứng dụng không chấp nhận chữ ký của khóa nữa.
3. **Xử lý vật liệu và bản sao khóa:** quản lý việc lưu giữ hoặc hủy theo loại kho, bản sao lưu và chính sách.

Một thao tác có thể phục vụ mục tiêu thứ nhất nhưng chưa hoàn tất mục tiêu thứ hai hoặc thứ ba. Với khóa lưu ngoài hoặc tích hợp thiết bị quản lý khóa, cần xét cả quyền truy cập và trạng thái ở hệ thống đó.

Khả năng bật lại khóa cũng cần được xem như thay đổi nhạy cảm. Bật lại một khóa không bị lộ để phục hồi cấu hình là một trường hợp; tái kích hoạt khóa đã bị xác nhận mất an toàn là trường hợp khác. Kế hoạch hoàn tác phải nêu rõ giới hạn này.

Không chọn “xóa ngay rồi tạo lại nếu cần” khi chưa hiểu cách provider lưu vật liệu. Một khóa mới có cùng tên hiển thị không tự trở thành cùng cặp khóa cũ, và không giúp xác minh lại chữ ký cũ nếu public/private key đã khác.

## 12. Kiểm chứng và quan sát trước khi kết thúc thay đổi

Trong môi trường kiểm thử, chuẩn bị ít nhất một token ký bằng khóa cũ và một luồng phát hành token mới. Dùng các tài khoản và ứng dụng thử phù hợp, giữ token trong kênh có kiểm soát; không dán token vào dịch vụ giải mã công khai.

Một ma trận kiểm chứng có thể như sau:

| Giai đoạn | Điều cần quan sát |
|---|---|
| Trước chuyển đổi | `kid`, thuật toán và provider đang được chọn cho luồng thử |
| Sau khi K-B ký mới | Token mới thực sự mang K-B, không chỉ trạng thái Console |
| K-A Passive | Token cũ còn hạn được xử lý đúng theo kế hoạch; token hết hạn vẫn bị từ chối |
| Sau khi K-A Disabled trong ca thử | Keycloak không dùng K-A; JWKS hiện tại phản ánh trạng thái mới |
| API có cache cũ | Hành vi được hiểu và xử lý theo thiết kế cập nhật trust |
| API dùng trust mới | Kết quả từ chối/chấp nhận phù hợp với tập khóa mới và chính sách token |
| Flow không dùng JWT qua JWKS | Metadata, certificate và cơ chế riêng đã được kiểm tra |

Nếu hệ thống có nhiều node hoặc nhiều tầng gateway, lấy bằng chứng trên những đường phục vụ thực tế. Một yêu cầu thành công qua một node chưa chứng minh trạng thái cấu hình và khả năng nạp khóa đã đồng nhất ở tất cả nơi liên quan.

Dữ liệu vận hành hữu ích gồm realm, provider ID, `kid`, thuật toán, mục đích, trạng thái trước/sau, priority, thời gian thay đổi và kết quả kiểm chứng của các bên nhận. Không ghi private key hoặc toàn bộ token chỉ để nhận diện khóa.

Theo dõi lỗi theo loại: không tìm thấy `kid`, không tải được JWKS, thuật toán không được hỗ trợ, chữ ký sai, token hết hạn hoặc sai issuer/audience. Nếu gộp mọi lỗi thành “invalid token”, việc phân biệt lỗi chuyển khóa với lỗi token thông thường sẽ khó hơn.

## 13. Bài tập tình huống

Một realm có K-A và K-B cùng dùng RS256 cho chữ ký. K-A có priority 100, K-B có priority 200; cả hai đang Enabled và Active. Một API đang giữ public key K-A trong cache.

Hãy trả lời và lập bảng bằng chứng cho các yêu cầu sau:

1. Khóa nào được ưu tiên ký mới trong phạm vi thuật toán, mục đích đã nêu? Vì sao K-A vẫn có thể hiển thị Active?
2. Cần thay cờ nào để K-A thành Passive? Token hợp lệ đã ký bằng K-A nên được kiểm tra thế nào trong giai đoạn chuyển tiếp?
3. Nếu K-A chuyển Disabled, có thể khẳng định API đã ngừng chấp nhận token K-A chưa? Cần quan sát thêm điều gì?
4. Nếu private key K-A bị lộ, vì sao chỉ chuyển Passive không đủ? Việc hoàn tác có giới hạn nào?
5. Trước khi loại bỏ K-A trong một đợt định kỳ, phải kiểm kê những loại dữ liệu và bên xác minh nào của hệ thống?

Đáp án đạt yêu cầu khi phân biệt được **trạng thái khóa**, **khóa đang được chọn**, **thời hạn dữ liệu đã ký** và **niềm tin của bên xác minh**. Bốn yếu tố này cùng quyết định kết quả vận hành; một nhãn trạng thái trên Console chỉ trả lời một phần của vấn đề.