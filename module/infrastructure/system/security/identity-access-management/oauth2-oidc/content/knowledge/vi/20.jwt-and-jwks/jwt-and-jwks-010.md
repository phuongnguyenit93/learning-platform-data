# Giới hạn thu hồi tức thời khi API xác minh ngoại tuyến

Một API có thể xác minh access token dạng JWT ngay trong tiến trình của mình: kiểm tra chữ ký bằng khóa công khai lấy từ JWKS đã tải trước, rồi kiểm tra các claim như `iss`, `aud`, `exp` và `scope`. Cách làm này giảm độ trễ và giúp API tiếp tục xác minh khi máy chủ cấp token tạm thời không truy cập được. Đổi lại, API không biết ngay khi máy chủ cấp token thu hồi một token, phiên đăng nhập hoặc quyền đã cấp.

Đây là giới hạn cốt lõi của xác minh ngoại tuyến: **một JWT đã phát hành và còn hợp lệ về chữ ký cùng thời hạn vẫn có thể được API chấp nhận sau khi hệ thống trung tâm đã ghi nhận yêu cầu thu hồi**. Muốn rút ngắn hoặc loại bỏ khoảng thời gian đó, hệ thống phải bổ sung một nguồn trạng thái thu hồi mà API có thể kiểm tra, hoặc giới hạn thời gian sống của token.

## 1. Vì sao thu hồi không tự lan tới API?

JWT thường là token tự chứa. Máy chủ cấp token ký các claim bằng khóa riêng; API dùng khóa công khai tương ứng để xác minh chữ ký. Sau khi có khóa công khai, API có thể tự xác định token có bị sửa đổi hay không và các claim có thỏa điều kiện hay không mà không cần gọi về máy chủ cấp token cho từng request.

Luồng cơ bản:

1. Máy chủ cấp token xác thực người dùng hoặc client, kiểm tra quyền và phát hành access token.
2. Client gửi access token đến API trong mỗi request cần bảo vệ.
3. API lấy khóa theo `kid` từ bộ JWKS đã tải và xác minh chữ ký.
4. API kiểm tra issuer, audience, thời hạn, loại token và quyền cần thiết.
5. Nếu mọi kiểm tra đều đạt, API xử lý request.

Khi quản trị viên thu hồi token, máy chủ cấp token có thể đánh dấu token hoặc grant không còn hiệu lực, vô hiệu hóa refresh token, chấm dứt phiên hoặc từ chối cấp token mới. Những thay đổi đó nằm trong trạng thái của máy chủ cấp token. API đang xác minh ngoại tuyến chỉ nhìn thấy JWT và khóa công khai đã có trong bộ nhớ hoặc cache; nó không tự nhận được thông tin về thay đổi trạng thái.

Ví dụ, một access token được phát hành lúc 10:00 và hết hạn lúc 10:15. Lúc 10:07, hệ thống phát hiện tài khoản bị xâm nhập và thu hồi phiên. Nếu API chỉ xác minh chữ ký và claim ngoại tuyến, token vẫn có thể được chấp nhận lúc 10:12, miễn là chữ ký hợp lệ, thời hạn chưa kết thúc và các kiểm tra khác vẫn đạt. Việc máy chủ cấp token đã ghi nhận thu hồi không làm thay đổi nội dung JWT đã được ký.

Vì vậy, cần phân biệt hai việc:

- **Thu hồi ở máy chủ cấp token:** hệ thống trung tâm ngừng công nhận token, grant, phiên hoặc refresh token theo chính sách của mình.
- **Từ chối tại resource server:** API thực sự chặn request mang token đó.

Hai việc chỉ diễn ra đồng thời khi API có cách nhận biết trạng thái thu hồi đủ nhanh. Nếu không có kênh trạng thái như vậy, thời điểm hết hạn của access token thường là mốc tự nhiên cuối cùng mà API có thể dựa vào.

## 2. Khoảng thời gian token còn được chấp nhận

Giả sử access token có thời điểm hết hạn `exp`. Khi API không kiểm tra trạng thái trực tuyến và khóa ký vẫn được tin cậy, token có thể tiếp tục được chấp nhận cho đến khi hết hạn, có tính đến độ lệch đồng hồ mà API cho phép.

Nếu token có thời gian sống tối đa là `T`, một token vừa được phát hành trước thời điểm thu hồi có thể còn hiệu lực gần `T` nữa. Đây là giới hạn trên gần đúng cho cửa sổ phơi nhiễm do token đó, với điều kiện API kiểm tra `exp` đúng và không có chính sách thu hồi bổ sung.

Ví dụ:

- Access token có TTL 15 phút.
- Token được phát hành lúc 10:00, hết hạn lúc 10:15.
- Hệ thống thu hồi lúc 10:07.
- API xác minh ngoại tuyến có thể còn chấp nhận token trong khoảng 8 phút tiếp theo.

Công thức dễ dùng khi thiết kế là:

`Cửa sổ còn hiệu lực sau thu hồi = max(0, thời điểm hết hạn - thời điểm thu hồi) + độ dung sai đồng hồ`

Đây là ước lượng cho token cụ thể, không phải cam kết rằng mọi request đều bị chặn chính xác ở thời điểm đó. Cần xét thêm cách API xử lý clock skew, cache, replica và chính sách kiểm tra quyền.

Một số yếu tố làm cửa sổ thực tế dài hơn dự kiến:

- API cho phép clock skew quá lớn khi kiểm tra `exp`.
- Một thành phần trung gian cache kết quả xác thực hoặc quyết định phân quyền lâu hơn TTL dự kiến.
- Các API dùng cấu hình TTL, độ lệch đồng hồ hoặc phiên bản khóa khác nhau.
- Refresh token vẫn còn hiệu lực và có thể lấy access token mới sau khi token cũ hết hạn.
- Một API bỏ qua claim thời hạn hoặc kiểm tra token không đầy đủ.

Do đó, TTL ngắn chỉ có tác dụng khi mọi resource server thực sự kiểm tra thời hạn và refresh token được quản lý đúng cách.

## 3. Thu hồi refresh token không đồng nghĩa thu hồi access token

Access token và refresh token phục vụ hai mục đích khác nhau:

- Access token được gửi đến resource server để truy cập tài nguyên.
- Refresh token được gửi đến authorization server để xin access token mới khi token hiện tại hết hạn hoặc cần thay thế.

Thu hồi refresh token thường ngăn client tiếp tục làm mới phiên hoặc lấy access token mới. Nó không tự thay đổi chữ ký, claim hay thời hạn của access token đã được phát hành. Vì vậy, access token hiện tại vẫn có thể được API xác minh ngoại tuyến chấp nhận cho đến khi hết hạn hoặc bị một cơ chế kiểm tra trạng thái khác từ chối.

Đây là lý do cần phối hợp vòng đời của cả hai loại token. Một cấu hình có thể dùng access token sống ngắn, refresh token được xoay vòng mỗi lần sử dụng và thu hồi refresh token khi phát hiện rủi ro. Khi đó, token truy cập đang tồn tại có cửa sổ sử dụng ngắn hơn, còn khả năng tiếp tục cấp token mới bị chặn ở authorization server.

Với OpenID Connect, cần phân biệt thêm phiên đăng nhập tại ứng dụng relying party (RP) với access token dùng gọi API. Kết thúc phiên tại RP hoặc xử lý logout không tự động khiến mọi API ngừng chấp nhận một access token JWT còn hạn. Ứng dụng và API phải có cơ chế phối hợp phù hợp với yêu cầu đăng xuất và thu hồi của hệ thống.

## 4. JWKS cache và giới hạn khi xoay vòng khóa

JWKS công bố các khóa công khai mà resource server dùng để xác minh chữ ký JWT. API thường tải JWKS định kỳ và cache để giảm số lần gọi đến authorization server. Cache này giúp tăng hiệu năng, nhưng cũng tạo ra một khoảng trễ khi bộ khóa thay đổi.

Giả sử một khóa ký bị lộ và nhà vận hành xóa khóa công khai tương ứng khỏi JWKS. API đã cache khóa đó vẫn có thể tiếp tục xác minh chữ ký được tạo bằng khóa riêng bị lộ cho đến khi cache được làm mới hoặc có chính sách chặn khóa khẩn cấp. Xóa khóa khỏi JWKS không thể thu hồi ngay bản sao khóa công khai đã được các API tải về.

Cần phân biệt:

- **Thu hồi một token:** từ chối một token cụ thể, thường dựa trên định danh token hoặc trạng thái phiên/grant.
- **Loại bỏ một khóa ký:** ngừng tin cậy các chữ ký được tạo bằng một khóa, có thể ảnh hưởng đến nhiều token cùng dùng khóa đó.
- **Xoay vòng khóa bình thường:** đưa khóa mới vào JWKS, chuyển sang ký bằng khóa mới, rồi chỉ loại bỏ khóa cũ sau khi các token được ký bằng khóa cũ đã hết hạn và các verifier đã có thời gian cập nhật.

Trong vận hành bình thường, nhà phát hành nên công bố khóa mới trước khi dùng khóa đó để ký. Các API cần xử lý `kid` chưa biết bằng cách làm mới JWKS có kiểm soát, sau đó thử xác minh lại. Cache nên tuân theo chính sách HTTP phù hợp, chẳng hạn `Cache-Control` và `ETag`, đồng thời có giới hạn tuổi cache rõ ràng.

Khi nghi ngờ khóa riêng bị xâm phạm, chu kỳ làm mới JWKS thông thường có thể quá chậm. Hệ thống cần quy trình ứng phó khẩn cấp: ngừng ký bằng khóa bị ảnh hưởng, công bố bộ khóa mới, yêu cầu các verifier làm mới cache hoặc nhận tín hiệu vô hiệu hóa khóa, và áp dụng chính sách từ chối `kid` bị xâm phạm. Chỉ xóa khóa khỏi JWKS mà không xử lý cache hiện hữu chưa đủ để bảo đảm các API chặn chữ ký cũ ngay lập tức.

## 5. Những cách rút ngắn cửa sổ thu hồi

Không có một cơ chế duy nhất phù hợp cho mọi hệ thống. Mỗi lựa chọn cân bằng giữa độ trễ thu hồi, khả năng hoạt động khi mất kết nối, tải vận hành và độ phức tạp.

| Cơ chế | Cách API biết trạng thái | Độ trễ thu hồi | Đánh đổi chính |
|---|---|---|---|
| Access token TTL ngắn | Kiểm tra `exp` ngoại tuyến | Tối đa phần TTL còn lại, cộng dung sai đồng hồ | Tăng tần suất làm mới token |
| Token introspection | Gọi authorization server để hỏi token còn active không | Gần thời gian cập nhật trạng thái; có thể tăng theo cache | Thêm phụ thuộc mạng và dịch vụ trung tâm |
| Denylist theo `jti` | Tra cứu định danh token bị thu hồi | Theo độ trễ cập nhật và cache của denylist | Cần lưu trữ, phân phối và dọn dữ liệu |
| Sự kiện thu hồi | API nhận sự kiện từ hệ thống trung tâm | Theo độ trễ truyền và xử lý sự kiện | Cần bảo đảm giao nhận, retry và đồng bộ |
| Phiên bản phiên hoặc quyền | So sánh claim phiên với trạng thái hiện tại | Theo độ mới của trạng thái được đọc | Có thêm lượt đọc trạng thái hoặc cache |

### 5.1. Dùng access token có thời hạn ngắn

Đây là cách đơn giản nhất để đặt giới hạn trên cho thời gian một token bị lộ còn có thể được sử dụng. Nếu API chỉ xác minh ngoại tuyến, TTL càng ngắn thì cửa sổ còn hiệu lực sau thu hồi càng nhỏ.

Tuy nhiên, TTL quá ngắn làm client phải làm mới token thường xuyên hơn, tăng tải cho authorization server và tăng số lần trao đổi qua mạng. Hệ thống cần chọn TTL theo mức độ nhạy cảm của tài nguyên, khả năng chịu tải, trải nghiệm người dùng và độ tin cậy của quy trình refresh.

TTL ngắn cần đi cùng refresh token có vòng đời và chính sách thu hồi phù hợp. Nếu refresh token bị đánh cắp và vẫn có thể sử dụng, kẻ tấn công có thể liên tục nhận access token mới.

### 5.2. Kiểm tra token bằng introspection

Với token introspection, resource server hỏi authorization server về trạng thái hiện tại của token. Theo mô hình này, API có thể nhận được kết quả như token còn active hay không, cùng các thông tin cần thiết để quyết định truy cập.

Ưu điểm là trạng thái thu hồi có thể được áp dụng nhanh sau khi authorization server cập nhật. Đổi lại, request API phụ thuộc vào kết nối và khả năng phục vụ của authorization server hoặc dịch vụ introspection. Nếu introspection bị gián đoạn, hệ thống phải quyết định tiếp tục chấp nhận dựa trên dữ liệu cũ hay từ chối request.

Có thể cache kết quả introspection để giảm tải, nhưng cache tạo ra một cửa sổ trễ mới. Nếu kết quả `active=true` được cache trong 60 giây, token vừa bị thu hồi có thể vẫn được chấp nhận trong khoảng thời gian cache đó. TTL cache vì thế phải phù hợp với yêu cầu thu hồi của tài nguyên.

Introspection có thể dùng với access token JWT hoặc token opaque. Việc token có định dạng JWT không bắt buộc resource server phải xác minh hoàn toàn ngoại tuyến.

### 5.3. Dùng denylist với định danh `jti`

Nhà phát hành có thể gán claim `jti` duy nhất cho mỗi JWT. Khi thu hồi một token, hệ thống ghi định danh đó vào denylist; API kiểm tra denylist trước khi chấp nhận request.

Để tránh nhầm định danh giữa các issuer, khóa tra cứu nên gắn `jti` với issuer, ví dụ cặp `(iss, jti)`. Bản ghi denylist chỉ cần được giữ đến khi token hết hạn cộng phần dung sai đồng hồ mà API cho phép. Sau thời điểm đó, token vốn đã không còn hợp lệ nên bản ghi có thể được dọn theo chính sách lưu trữ.

Denylist chỉ hiệu quả khi mọi API cần bảo vệ đều truy cập được dữ liệu thu hồi đủ mới. Nếu mỗi API có một bản sao cục bộ và việc đồng bộ chậm, cửa sổ thu hồi phụ thuộc vào thời gian phân phối. Nếu API không thể đọc denylist, chính sách fail-open có thể cho phép token bị thu hồi tiếp tục được dùng; fail-closed có thể làm gián đoạn request hợp lệ khi kho dữ liệu gặp sự cố.

### 5.4. Phân phối sự kiện thu hồi

Authorization server hoặc dịch vụ quản lý phiên có thể phát sự kiện khi token, grant hoặc phiên bị thu hồi. Các API nhận sự kiện và cập nhật cache cục bộ, chẳng hạn thêm `jti` vào denylist hoặc tăng phiên bản thu hồi của người dùng.

Cách này giữ phần lớn request ở chế độ xác minh cục bộ nhưng cần xử lý các vấn đề phân tán:

- Sự kiện có thể đến trễ, bị gửi lặp hoặc đến sai thứ tự.
- Consumer có thể ngừng hoạt động và bỏ lỡ sự kiện.
- Một số API có thể cập nhật thành công trong khi API khác chưa cập nhật.
- Cache mới khởi động cần khôi phục trạng thái thu hồi trước khi nhận request nhạy cảm.

Thiết kế nên có định danh sự kiện, thao tác cập nhật lặp lại an toàn, cơ chế retry, lưu trữ sự kiện đủ bền vững và quy trình đồng bộ lại sau khi consumer gián đoạn. Nếu yêu cầu bảo mật đòi hỏi thời gian chặn có giới hạn, cần đo độ trễ đầu cuối và có cơ chế dự phòng khi vượt ngưỡng.

### 5.5. Dùng phiên bản phiên hoặc quyền

Một cách khác là đưa phiên bản trạng thái vào token, ví dụ `session_version` hoặc `authz_version`. Khi thu hồi tất cả phiên của người dùng hoặc thay đổi quyền, hệ thống tăng phiên bản hiện tại. API so sánh phiên bản trong JWT với trạng thái mới nhất mà nó có thể đọc.

Cách này hữu ích khi cần vô hiệu hóa nhiều token cùng lúc mà không phải ghi từng `jti`. Tuy nhiên, nếu API không đọc trạng thái hiện tại hoặc cache phiên bản quá lâu, giới hạn thu hồi vẫn tồn tại. Claim phiên bản chỉ mang ý nghĩa khi có nguồn dữ liệu đáng tin cậy để so sánh.

## 6. Chọn chính sách theo mức độ rủi ro

Hãy xác định rõ hệ thống cần chặn điều gì và trong bao lâu. Một endpoint đọc dữ liệu công khai có thể chấp nhận cửa sổ thu hồi dài hơn một endpoint thay đổi thông tin thanh toán hoặc cấp quyền quản trị.

Một chính sách thực tế có thể kết hợp nhiều lớp:

- Dùng access token TTL ngắn cho các API có rủi ro cao.
- Xoay vòng refresh token và phát hiện việc sử dụng lại refresh token đã bị xoay vòng.
- Dùng introspection, denylist hoặc kiểm tra phiên trực tuyến cho thao tác nhạy cảm cần thu hồi nhanh.
- Dùng sự kiện để cập nhật cache thu hồi ở các API, kèm cơ chế đồng bộ lại.
- Giới hạn tuổi cache JWKS và có quy trình xử lý khóa ký bị xâm phạm.
- Kiểm tra `iss`, `aud`, `exp`, `nbf`, thuật toán ký được cho phép, `kid`, loại token và quyền cần thiết ở mọi resource server.

Cần quyết định trước hành vi khi dịch vụ kiểm tra trạng thái không khả dụng:

- **Fail-open:** tiếp tục dùng dữ liệu đã cache hoặc chỉ xác minh JWT. Cách này duy trì khả năng phục vụ nhưng có thể kéo dài thời gian chấp nhận token đã thu hồi.
- **Fail-closed:** từ chối request nếu không thể xác minh trạng thái cần thiết. Cách này giảm rủi ro chấp nhận token đã thu hồi nhưng có thể làm giảm tính sẵn sàng.

Không nhất thiết áp dụng cùng một quyết định cho toàn bộ API. Có thể yêu cầu fail-closed đối với thao tác đặc biệt nhạy cảm và cho phép một chính sách có giới hạn đối với thao tác ít rủi ro hơn. Quyết định cần được ghi thành chính sách, kiểm thử và giám sát.

## 7. Ví dụ thiết kế: thu hồi phiên bị xâm nhập

Một ứng dụng web gọi nhiều API bằng access token JWT. Access token có TTL 10 phút; refresh token được xoay vòng. Các API tải JWKS và xác minh chữ ký ngoại tuyến cho request thông thường. Hệ thống cũng duy trì trạng thái phiên tập trung.

Khi người dùng báo mất thiết bị:

1. Dịch vụ quản lý phiên đánh dấu phiên bị thu hồi và vô hiệu hóa refresh token liên quan.
2. Hệ thống phát sự kiện thu hồi chứa định danh phiên hoặc token; không đưa toàn bộ bearer token vào sự kiện hay log.
3. Các API nhận sự kiện, cập nhật cache trạng thái phiên và từ chối token gắn với phiên đó.
4. Với thao tác nhạy cảm, API kiểm tra trạng thái phiên từ nguồn dữ liệu có độ mới được quy định, hoặc dùng introspection.
5. Nếu một API không nhận được sự kiện, TTL ngắn của access token giới hạn thời gian tồn tại của rủi ro; hệ thống giám sát phát hiện consumer bị trễ và kích hoạt đồng bộ lại.

Trong thiết kế này, TTL 10 phút không phải lời hứa rằng mọi token sẽ bị chặn trong 10 phút. Khi sự kiện thu hồi đến API đúng hạn, token có thể bị từ chối sớm hơn. Nếu sự kiện bị trễ hoặc thất lạc, API có thể tiếp tục xác minh token cho đến khi hết hạn, tùy chính sách fail-open/fail-closed. Cần đo riêng độ trễ phát sự kiện, độ trễ cập nhật cache và độ trễ đồng bộ lại để biết giới hạn thực tế.

## 8. Kiểm thử và vận hành

Một cơ chế thu hồi chỉ đáng tin khi được kiểm tra ở trạng thái bình thường lẫn lúc có lỗi. Nên kiểm thử các tình huống sau:

- Thu hồi token ngay sau khi phát hành; xác nhận API ngoại tuyến còn chấp nhận trong bao lâu.
- Thu hồi refresh token; xác nhận client không thể lấy access token mới, đồng thời kiểm tra access token hiện tại theo đúng chính sách.
- Thêm, xoay vòng và loại bỏ khóa trong JWKS; xác nhận API cập nhật cache và xử lý `kid` chưa biết.
- Thu hồi `jti` khi API đang giữ cache cũ; đo thời gian đến khi tất cả API từ chối token.
- Làm gián đoạn introspection, kho denylist hoặc kênh sự kiện; xác nhận hành vi fail-open/fail-closed.
- Khởi động lại một API sau khi đã có nhiều sự kiện thu hồi; xác nhận API khôi phục trạng thái trước khi xử lý request nhạy cảm.
- Kiểm tra clock skew và cấu hình leeway để bảo đảm token không được chấp nhận lâu hơn chính sách.

Các chỉ số nên theo dõi gồm tuổi JWKS cache, số lần làm mới JWKS, tỷ lệ lỗi xác minh chữ ký, số token bị từ chối do hết hạn hoặc bị thu hồi, độ trễ từ lúc thu hồi đến lúc API áp dụng, tuổi cache introspection/denylist và số sự kiện đang tồn đọng. Log chỉ nên ghi định danh cần thiết đã được kiểm soát; không ghi nguyên bearer token hoặc refresh token.

Khi đặt mục tiêu thu hồi, hãy diễn đạt bằng một giới hạn đo được, chẳng hạn “mọi API phải từ chối token bị thu hồi trong tối đa 30 giây đối với thao tác quản trị”. Sau đó chọn cơ chế, cấu hình cache và chính sách lỗi đáp ứng giới hạn đó, rồi kiểm thử dưới tải và khi một thành phần bị gián đoạn.

## 9. Những điểm cần nhớ

- Xác minh JWT ngoại tuyến chứng minh token có chữ ký hợp lệ và thỏa các claim được kiểm tra; nó không tự chứng minh token chưa bị thu hồi ở nơi khác.
- Thu hồi tại authorization server và từ chối tại API là hai sự kiện khác nhau nếu API không nhận được trạng thái thu hồi.
- Thu hồi refresh token chặn việc làm mới trong tương lai nhưng không tự vô hiệu hóa access token đã phát hành.
- Xóa khóa khỏi JWKS không xóa bản sao khóa đã được API cache; ứng phó khóa bị xâm phạm cần xử lý cả verifier đang chạy.
- TTL ngắn đặt giới hạn cho cửa sổ rủi ro; introspection, denylist, sự kiện và phiên bản phiên có thể rút ngắn cửa sổ đó nếu dữ liệu được phân phối đủ nhanh.
- Mọi cơ chế đều có độ trễ và chế độ lỗi. Hãy xác định rõ giới hạn thu hồi cần đạt, đo độ trễ thực tế và chọn fail-open hay fail-closed theo rủi ro của từng loại thao tác.

