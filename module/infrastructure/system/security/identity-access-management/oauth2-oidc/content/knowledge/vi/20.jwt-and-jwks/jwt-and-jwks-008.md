# Clock skew và giới hạn chấp nhận

Resource server xác minh JWT access token bằng cách kiểm tra chữ ký và các claim theo thời gian như exp, nbf và iat. Những claim này thường được biểu diễn dưới dạng NumericDate, tức số giây tính từ Unix epoch UTC. Tuy nhiên, đồng hồ của authorization server, resource server và các máy trong hệ thống có thể không hoàn toàn trùng nhau. Sai khác đó gọi là clock skew.

Nếu hai máy lệch vài giây, resource server có thể từ chối một token hợp lệ ngay sát thời điểm bắt đầu hoặc hết hạn. Ngược lại, nếu resource server cho phép sai lệch quá lớn, token đã hết hạn có thể tiếp tục được chấp nhận lâu hơn chính sách dự kiến. Vì vậy, hệ thống cần đồng bộ thời gian, đặt một khoảng dung sai nhỏ có kiểm soát (leeway) và giới hạn tuổi tối đa của token theo profile hoặc chính sách.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này giải thích cách diễn giải mốc thời gian JWT, xử lý lệch đồng hồ và đặt giới hạn chấp nhận an toàn. Các nguyên tắc áp dụng cho web API, mobile backend, microservice và API gateway; không phụ thuộc Java, Spring hoặc một framework cụ thể.

## Clock skew là gì?

Clock skew là độ lệch giữa đồng hồ của các thành phần tham gia một giao dịch. Ví dụ, authorization server phát hành token lúc 10:00:00 theo đồng hồ của nó, nhưng resource server đang chạy nhanh hơn 45 giây. Khi resource server so sánh thời gian hiện tại với claim exp hoặc nbf, nó có thể đánh giá token sớm hơn hoặc muộn hơn thực tế.

Các nguồn gây lệch thường gặp:

- Máy chủ chưa đồng bộ NTP hoặc cấu hình time source sai.
- Máy ảo/container vừa khởi động và chưa ổn định đồng hồ.
- Host bị suspend/resume hoặc đồng hồ hệ thống bị điều chỉnh.
- Các node ở nhiều vùng mạng dùng nguồn thời gian khác nhau.
- Sai đơn vị giây và mili giây trong mã ứng dụng.
- Một thành phần dùng UTC, thành phần khác diễn giải thời gian theo múi giờ địa phương.

JWT NumericDate không phải chuỗi ngày giờ theo múi giờ địa phương. Đây là số giây tính từ Unix epoch; việc so sánh phải dùng thời gian tuyệt đối cùng quy ước. Múi giờ hiển thị trên dashboard không làm thay đổi giá trị NumericDate.

## NumericDate và các claim thời gian

Các claim thời gian phổ biến có ý nghĩa khác nhau:

| Claim | Ý nghĩa | Quy tắc cơ bản |
|---|---|---|
| exp | Thời điểm token hết hạn | Nếu claim có mặt, thời gian hiện tại phải trước exp; tại hoặc sau exp thì token hết hạn |
| nbf | Thời điểm token bắt đầu có hiệu lực | Nếu claim có mặt, token không được chấp nhận trước nbf |
| iat | Thời điểm token được phát hành | Dùng để mô tả thời điểm phát hành; profile hoặc chính sách có thể giới hạn iat ở tương lai hoặc tuổi token |

Ví dụ payload:

~~~json
{
  "iss": "https://identity.example.test/",
  "aud": "https://api.example.test/orders",
  "iat": 1796400000,
  "nbf": 1796400000,
  "exp": 1796400600
}
~~~

Các giá trị trên chỉ minh họa. Resource server phải xác minh chữ ký trước khi tin các claim này. Nếu token không có claim thời gian mà profile áp dụng yêu cầu, token phải bị từ chối. Với JWT nói chung, một số claim có thể tùy chọn; quy tắc bắt buộc phụ thuộc loại token và profile được issuer công bố.

### exp là mốc hết hạn loại trừ

Theo quy tắc JWT, token không được chấp nhận tại hoặc sau thời điểm exp. Có thể biểu diễn điều kiện cơ bản:

~~~text
now < exp
~~~

Nếu resource server áp dụng leeway L để bù clock skew, điều kiện chấp nhận có thể nới thành:

~~~text
now < exp + L
~~~

Leeway làm tăng thời gian token có thể được chấp nhận. Ví dụ, token có exp lúc 10:10:00 và leeway 30 giây có thể được chấp nhận đến trước 10:10:30 theo đồng hồ resource server. Vì vậy L phải nhỏ, được ghi nhận trong chính sách và được chọn dựa trên độ lệch đo được.

Không diễn giải exp như thời điểm bắt đầu hết hạn sau một khoảng grace period mặc định. Nếu không có chính sách leeway, mốc exp vẫn là ranh giới cần tuân thủ.

### nbf là mốc bắt đầu có hiệu lực

nbf chỉ ra thời điểm trước đó token chưa được phép sử dụng. Điều kiện cơ bản:

~~~text
now >= nbf
~~~

Khi áp dụng leeway L, resource server có thể chấp nhận token sớm hơn nbf tối đa L giây:

~~~text
now + L >= nbf
~~~

Điều này chỉ bù sai lệch đồng hồ nhỏ. Không đặt nbf xa trong tương lai rồi dùng leeway lớn để làm token có hiệu lực sớm hơn đáng kể. Nếu token chưa đến thời điểm có hiệu lực, API nên từ chối thay vì tự giữ request chờ đến nbf.

### iat không thay thế exp

iat ghi nhận thời điểm phát hành. Nó không tự tạo thời hạn hết hiệu lực. Token có iat cũ vẫn có thể còn hiệu lực nếu exp còn ở tương lai và profile cho phép. Ngược lại, token có iat gần hiện tại vẫn không hợp lệ nếu exp đã qua, chữ ký sai hoặc audience không khớp.

Resource server có thể đặt chính sách tuổi tối đa của token, ví dụ chỉ chấp nhận access token được phát hành trong một khoảng gần đây. Khi đó:

~~~text
now - iat <= max_token_age + L
~~~

Đây là chính sách bổ sung của hệ thống hoặc profile, không phải quy tắc mặc định áp dụng cho mọi JWT. Nếu chính sách yêu cầu max_token_age nhưng token không có iat hợp lệ, resource server phải từ chối hoặc áp dụng quy trình thay thế đã được định nghĩa; không tự đoán thời điểm phát hành.

## Leeway là gì và vì sao phải giới hạn?

Leeway là khoảng dung sai nhỏ mà validator cho phép khi so sánh claim thời gian với đồng hồ cục bộ. Mục đích của nó là tránh từ chối nhầm token hợp lệ do sai khác nhỏ giữa các đồng hồ.

Leeway không phải:

- Thời gian sống mới của token.
- Cách thay thế việc đồng bộ NTP.
- Cơ chế gia hạn token.
- Cách bỏ qua exp hoặc nbf.
- Biện pháp sửa lỗi token được phát hành với thời hạn quá dài.
- Quyền cho client tiếp tục gọi API sau khi token đã bị thu hồi.

Leeway quá lớn có thể làm suy yếu giới hạn thời gian. Nếu access token có TTL 5 phút nhưng resource server cho phép leeway 10 phút, token có thể được chấp nhận lâu hơn nhiều so với ý định của issuer. Một token bị đánh cắp cũng có thêm thời gian để bị lạm dụng.

Hãy chọn leeway từ dữ liệu vận hành:

1. Đo clock offset giữa authorization server, resource server và các node liên quan.
2. Xác định độ trễ phát hành, truyền token và xử lý request.
3. Chọn khoảng dự phòng nhỏ hơn đáng kể so với TTL của access token.
4. Dùng cùng chính sách cho các instance cùng một resource server.
5. Theo dõi token bị từ chối sát exp/nbf để phát hiện cấu hình đồng hồ sai.
6. Rà soát lại leeway khi TTL, hạ tầng hoặc vị trí triển khai thay đổi.

Không dùng một giá trị leeway rất lớn chỉ để che lỗi đồng bộ thời gian. Nếu hệ thống cần dung sai lớn, cần xử lý nguyên nhân gốc và đánh giá lại mô hình phát hành token.

## Đồng bộ thời gian là biện pháp gốc

Resource server và authorization server cần đồng bộ đồng hồ với nguồn thời gian đáng tin cậy. Trong hệ thống phân tán, có thể dùng NTP hoặc dịch vụ đồng bộ thời gian được quản trị. Cần giám sát:

- Offset giữa đồng hồ node và nguồn thời gian.
- Trạng thái đồng bộ và độ ổn định của time source.
- Sự kiện clock step hoặc clock drift bất thường.
- Node mới khởi động chưa đồng bộ nhưng đã nhận traffic.
- Khác biệt thời gian giữa các vùng hoặc cluster.

Nên lưu timestamp hệ thống ở UTC và chuyển sang múi giờ địa phương chỉ ở lớp hiển thị. Không cộng/trừ offset múi giờ khi so sánh NumericDate.

Đồng hồ wall-clock dùng để so sánh NumericDate tuyệt đối. Đồng hồ monotonic phù hợp để đo khoảng thời gian trôi qua trong một tiến trình, chẳng hạn timeout hoặc TTL tính từ lúc nhận token. Monotonic clock không thay thế UTC timestamp để xác minh exp/nbf giữa các máy, vì giá trị monotonic không có cùng mốc tham chiếu giữa các hệ thống.

## Phân biệt thời hạn token và giới hạn tuổi token

Một hệ thống có thể áp dụng nhiều giới hạn thời gian khác nhau:

| Giới hạn | Câu hỏi | Nguồn quy định |
|---|---|---|
| exp | Token còn trong thời hạn được issuer cấp không? | Claim token và profile |
| nbf | Token đã đến thời điểm bắt đầu có hiệu lực chưa? | Claim token và profile |
| max_token_age | Token được phát hành quá lâu so với chính sách API không? | Chính sách resource server hoặc profile |
| max_token_lifetime | Khoảng từ iat đến exp có vượt mức tối đa được phép không? | Chính sách phát hành/tiếp nhận token |
| idle timeout của phiên | Phiên có không hoạt động quá lâu không? | Chính sách quản lý phiên của ứng dụng |
| refresh token lifetime | Client còn được phép xin access token mới bằng refresh token không? | Authorization server và chính sách grant |

Nếu API đặt giới hạn max_token_lifetime, có thể kiểm tra:

~~~text
exp - iat <= max_token_lifetime
~~~

Điều kiện này chỉ áp dụng khi profile có các claim cần thiết và chính sách quy định rõ. Nó ngăn issuer hoặc cấu hình sai tạo token có thời hạn dài hơn mức resource server chấp nhận. Không nhầm giới hạn này với max_token_age: một token có TTL ngắn nhưng được phát hành từ lâu có thể hết hạn; token có TTL dài có thể vi phạm max_token_lifetime ngay cả khi vừa được phát hành.

## Clock skew và OIDC authentication time

OIDC có claim auth_time trong ID token để biểu thị thời điểm người dùng thực sự xác thực tại OpenID Provider. Claim này khác iat:

- iat là thời điểm ID token được phát hành.
- auth_time là thời điểm người dùng xác thực.
- exp là thời điểm ID token hết hạn.

Khi client gửi tham số max_age trong authentication request, client yêu cầu OP bảo đảm lần xác thực không cũ hơn khoảng thời gian đó. Nếu OP trả auth_time, OIDC client phải kiểm tra claim này theo yêu cầu của giao thức. Leeway có thể được áp dụng để bù clock skew nhỏ khi so sánh, nhưng không được làm mất ý nghĩa của yêu cầu xác thực gần đây.

max_age trong OIDC authentication request không phải max_token_age của access token. Một ID token mới được phát hành có iat mới nhưng auth_time có thể cũ nếu OP tái sử dụng phiên SSO. Vì vậy, không dùng iat thay cho auth_time khi cần kiểm tra độ mới của lần xác thực người dùng.

Resource server thường xác minh access token cho API; nó không nên suy diễn freshness của đăng nhập người dùng từ ID token mà client gửi. Nếu API cần mức xác thực gần đây, yêu cầu và kiểm tra thông tin theo profile/kiến trúc đã thỏa thuận, không nhận ID token thay access token.

## Ví dụ tính thời điểm chấp nhận

Giả sử access token có:

~~~json
{
  "iat": 1796400000,
  "nbf": 1796400000,
  "exp": 1796400600
}
~~~

Giả sử đồng hồ resource server đang chỉ thời điểm 1796400590 và leeway được cấu hình là 20 giây:

- Với exp, điều kiện now < exp + L vẫn đúng vì 1796400590 < 1796400620.
- Với nbf, điều kiện now + L >= nbf đúng vì thời gian hiện tại đã sau nbf.
- Token vẫn có thể được chấp nhận về mặt thời gian, nếu chữ ký, issuer, audience, loại token và quyền đều hợp lệ.

Nếu thời gian hiện tại là 1796400620, điều kiện exp + L không còn đúng; token phải bị từ chối. Leeway không tạo thêm một chu kỳ TTL mới và không thay đổi giá trị exp bên trong token.

Ví dụ khác: token có nbf trong tương lai 90 giây nhưng leeway chỉ 20 giây. Resource server không chấp nhận token sớm vì sai khác vượt quá dung sai. Client nên chờ token có hiệu lực hoặc xin token theo luồng đúng, không yêu cầu API bỏ qua nbf.

## Xử lý khi token nằm sát ranh giới thời gian

Các request gần exp hoặc nbf có thể được xử lý bởi nhiều instance với đồng hồ hơi khác nhau. Để giảm kết quả không nhất quán:

- Đồng bộ thời gian trên mọi node và cấu hình leeway thống nhất.
- Dùng một validator/policy chung cho các instance cùng resource server.
- Tránh cache kết quả xác minh lâu hơn thời gian token còn hiệu lực.
- Nếu cache kết quả xác minh, TTL của cache phải bị chặn bởi thời điểm hết hạn an toàn của token.
- Không dùng kết quả xác minh cũ để chấp nhận token sau exp.
- Ghi nhận lý do từ chối ở dạng mã sự kiện, không ghi token thô.

Với request quan trọng, nếu token còn rất ít thời gian sống, client có thể lấy token mới trước khi gửi request. Resource server vẫn là nơi quyết định token hiện tại có hợp lệ hay không; client-side clock không thay thế xác minh phía server.

## Khi thiếu claim thời gian hoặc claim sai kiểu

Không phải mọi JWT đều có cùng bộ claim. Resource server phải biết profile áp dụng và kiểm tra kiểu dữ liệu:

- Claim exp hoặc nbf nếu profile yêu cầu phải là NumericDate hợp lệ.
- Không chấp nhận chuỗi ngày giờ hoặc giá trị văn bản khi profile yêu cầu NumericDate.
- Từ chối giá trị không thể phân tích, NaN, vô cực hoặc kiểu dữ liệu ngoài quy định.
- Nếu exp bắt buộc mà bị thiếu, từ chối token.
- Nếu nbf tùy chọn và vắng mặt, xử lý theo profile; không tự tạo một nbf giả.
- Nếu chính sách yêu cầu giới hạn tuổi dựa trên iat mà iat thiếu hoặc sai kiểu, từ chối theo chính sách đó.
- Không tự thay claim sai bằng thời điểm hiện tại.

Việc bỏ qua claim sai kiểu có thể tạo khác biệt giữa các thư viện hoặc ngôn ngữ, dẫn đến một node chấp nhận token mà node khác từ chối. Dùng thư viện JOSE được duy trì và kiểm thử nhất quán trên mọi runtime.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đặt leeway quá lớn | Token hết hạn vẫn được chấp nhận lâu hơn chính sách | Đo clock offset và đặt dung sai nhỏ |
| Dùng leeway để thay NTP | Lệch đồng hồ tiếp tục tăng và khó dự đoán | Đồng bộ, giám sát và cảnh báo clock drift |
| Nhầm giây với mili giây | Token bị xem là đã hết hạn hoặc còn hiệu lực rất lâu | Chuẩn hóa NumericDate theo giây |
| Dùng múi giờ địa phương để so sánh | Sai lệch khi node ở múi giờ khác nhau | So sánh UTC/Unix time |
| Coi iat là exp | Token có thể được chấp nhận sai thời hạn | Kiểm tra exp riêng; dùng iat cho tuổi token nếu chính sách yêu cầu |
| Bỏ qua nbf | Token chưa đến thời điểm hiệu lực vẫn được dùng | Kiểm tra nbf nếu có theo profile |
| Dùng iat thay auth_time trong OIDC | Đánh giá sai độ mới của lần xác thực | Kiểm tra auth_time khi max_age yêu cầu |
| Chấp nhận claim sai kiểu | Khác biệt xác minh giữa runtime | Kiểm tra kiểu và dùng thư viện thống nhất |
| Cache kết quả xác minh vượt exp | Token đã hết hạn vẫn được chấp nhận từ cache | Giới hạn TTL cache theo usable_until |
| Tự gia hạn token ở resource server | Vượt ranh giới trách nhiệm giữa API và authorization server | Từ chối token không hợp lệ; client xin token mới đúng flow |

## Ví dụ vận hành: nhiều API ở nhiều vùng

Một hệ thống có authorization server tại vùng A và resource server ở vùng A, B, C. Các API dùng cùng issuer và JWKS nhưng chạy trên nhiều cụm:

1. Nền tảng đồng bộ thời gian cho host và container; mỗi node gửi metric clock offset.
2. Chính sách xác minh quy định exp bắt buộc theo access-token profile, kiểm tra nbf nếu có và giới hạn leeway ở mức nhỏ.
3. Resource server kiểm tra iat hợp lệ; nếu API có yêu cầu tuổi tối đa, giới hạn được cấu hình riêng và kiểm tra rõ ràng.
4. Mỗi cụm dùng cùng cấu hình issuer, audience, thuật toán và leeway.
5. Khi phát hiện một vùng có clock offset vượt ngưỡng, hệ thống cảnh báo và có thể loại node khỏi phục vụ request nhạy cảm cho đến khi đồng hồ ổn định.
6. Khi token bị từ chối sát exp, log chỉ ghi mã lỗi, issuer đã cấu hình và độ lệch thời gian đo được; không ghi token.
7. Nếu authorization server thay đổi TTL token, nhóm vận hành rà soát lại max_token_lifetime, cache TTL và leeway.

Thiết kế này giúp giảm tình trạng cùng một token được chấp nhận ở vùng này nhưng bị từ chối ở vùng khác do đồng hồ hoặc chính sách khác nhau.

## Checklist triển khai

- [ ] Xác minh chữ ký trước khi tin các claim thời gian.
- [ ] Diễn giải NumericDate theo giây Unix epoch UTC.
- [ ] Kiểm tra exp và nbf theo profile; kiểm tra iat theo chính sách.
- [ ] Định nghĩa leeway nhỏ, có lý do và thống nhất giữa các instance.
- [ ] Không dùng leeway để che clock drift hoặc gia hạn token.
- [ ] Đồng bộ NTP/time source và giám sát clock offset.
- [ ] Dùng monotonic clock để đo khoảng thời gian nội bộ; dùng UTC wall-clock cho NumericDate.
- [ ] Định nghĩa max_token_age hoặc max_token_lifetime nếu nghiệp vụ cần.
- [ ] Kiểm tra auth_time khi OIDC max_age yêu cầu; không thay bằng iat.
- [ ] Từ chối claim thời gian thiếu/sai kiểu nếu profile hoặc chính sách yêu cầu.
- [ ] Chặn TTL cache xác minh ở thời điểm hết hạn an toàn.
- [ ] Không ghi JWT hoặc token nhạy cảm vào log khi điều tra lỗi thời gian.

## Tự kiểm tra

1. Clock skew là gì và vì sao nó có thể làm resource server từ chối nhầm token?
2. exp, nbf và iat khác nhau như thế nào?
3. Nếu exp là 10:00:00 và leeway là 20 giây, vì sao token không được chấp nhận từ 10:00:20 trở đi?
4. Vì sao leeway không thay thế việc đồng bộ NTP?
5. max_token_age khác max_token_lifetime ở điểm nào?
6. Trong OIDC, iat và auth_time biểu thị hai thời điểm nào?
7. Vì sao cache kết quả xác minh không được sống lâu hơn thời điểm hết hạn an toàn của token?
8. Resource server nên làm gì nếu claim thời gian bắt buộc bị thiếu hoặc sai kiểu?

Người học nắm vững bài này khi có thể diễn giải đúng NumericDate, tính leeway có giới hạn, phân biệt thời hạn và tuổi token, xử lý auth_time trong OIDC và thiết kế đồng bộ thời gian nhất quán cho hệ thống phân tán.
