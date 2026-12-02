# Not-before policy và giới hạn khi tài nguyên xác minh cục bộ

Not-before policy trong Keycloak cho phép đặt một mốc thời gian để không tiếp tục chấp nhận các token được phát trước mốc đó, tại những điểm thực sự kiểm tra policy. Đây là một công cụ thu hồi theo thời điểm phát hành, có thể có phạm vi rộng như realm hoặc phạm vi client theo khả năng triển khai.

Giới hạn quan trọng là một API chỉ kiểm tra chữ ký và thời hạn JWT tại chỗ không tự biết mốc policy mới ở Keycloak. Token cũ vẫn giữ chữ ký và claim ban đầu. Thay đổi một con số ở IAM không tự truyền thông tin tới mọi trình xác minh JWT.

Bài học thuộc chương **Token và phiên**, tập trung vào ý nghĩa của not-before, cách xác định phạm vi và cách kiểm chứng thu hồi trong hệ thống phân tán. Nội dung áp dụng cho nhiều nền tảng tài nguyên/API, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Not-before policy là mốc thu hồi theo thời điểm phát

Giả sử policy có mốc `T`. Với một token được phát tại `iat`, ý tưởng kiểm tra là:

```text
Nếu token được phát trước T:
    không chấp nhận theo policy áp dụng
```

Ví dụ:

```text
Token A: phát lúc 10:00, hết hạn 10:10
Policy: không chấp nhận token phát trước 10:05
Thời điểm kiểm tra: 10:06
```

Token A chưa hết hạn theo `exp`, nhưng không đáp ứng mốc phát hành của policy. Điều đó chỉ tạo ra hiệu lực tại thành phần có kiểm tra mốc này.

Một token mới phát sau mốc không tự được phép truy cập mọi tài nguyên. Nó vẫn phải đáp ứng chữ ký, issuer, audience, thời hạn, trạng thái và quyền tương ứng.

## 2. Khác với claim nbf trong JWT

Tên gần giống nhau dễ dẫn tới cấu hình sai.

| Thành phần | Ý nghĩa | Trạng thái nằm ở đâu? |
|---|---|---|
| JWT `nbf` | Token không được sử dụng trước thời điểm chỉ định | Trong token đã phát |
| JWT `iat` | Thời điểm token được phát theo claim | Trong token đã phát |
| JWT `exp` | Giới hạn hết hạn của token | Trong token đã phát |
| Not-before policy của Keycloak | Giới hạn chấp nhận token theo thời điểm phát và phạm vi áp dụng | Cấu hình/trạng thái policy ở phía máy chủ và nơi được phân phối |

Nếu tăng policy ở Keycloak, token cũ không tự có thêm hoặc sửa `nbf`. Một thư viện JWT tiêu chuẩn kiểm tra `nbf` và `exp` không vì thế đã kiểm tra realm/client not-before policy.

### 2.1. Hai phép so sánh khác nhau

```text
Kiểm tra nbf:
Thời điểm hiện tại có đủ muộn để token bắt đầu được dùng chưa?

Kiểm tra policy:
Token có được phát đủ mới so với mốc chấp nhận đang áp dụng không?
```

Chờ tới sau mốc policy không làm một token phát trước mốc trở nên mới hơn. Không nhầm policy thành việc tạm chờ rồi cho token cũ dùng lại.

## 3. Phạm vi realm và client

### 3.1. Realm-level policy

Một mốc ở cấp realm có thể ảnh hưởng nhiều client và người dùng khi những điểm kiểm tra áp dụng policy đó. Đây là thay đổi có phạm vi rộng.

Không dùng realm-wide cutoff để xử lý một tài khoản hoặc một ứng dụng nếu có biện pháp hẹp hơn đáp ứng yêu cầu.

### 3.2. Client-level policy

Mốc ở cấp client có thể giới hạn token trong phạm vi client theo cơ chế của Keycloak và luồng đang sử dụng.

Cần xác định client nào thực sự liên quan tới việc phát/kiểm tra token. Trong OIDC, client yêu cầu token và API nằm trong `aud` có thể là hai đối tượng khác nhau.

Ví dụ:

```text
Client yêu cầu token: learning-web
Audience tài nguyên: course-api
```

Không mặc định đặt policy trên `course-api` sẽ tự thu hồi mọi token của mọi client có audience đó theo đúng ý bạn. Cần kiểm tra policy gắn với client nào trong luồng và cách tài nguyên nhận policy.

### 3.3. Các phạm vi hoặc cơ chế khác

Một số cơ chế quản trị có thể có thêm trạng thái thu hồi hoặc giới hạn ở phạm vi người dùng/phiên theo phiên bản. Không coi chúng là một API thu hồi duy nhất có hành vi giống nhau.

Mô hình khái niệm có thể dùng:

```text
T_effective = mốc chặt nhất trong các policy thực sự áp dụng
```

Tập policy nào áp dụng phải được xác định rõ, không tự lấy mọi client xuất hiện trong token rồi gộp một cách tùy ý.

## 4. Vì sao JWT verification cục bộ không tự thấy policy mới?

Một API có thể chỉ thực hiện:

```text
Xác minh chữ ký
→ kiểm tra issuer
→ kiểm tra audience
→ kiểm tra exp/nbf theo claim
→ đọc role và kiểm tra tài nguyên
```

Trong chuỗi đó không có bước lấy mốc not-before hiện tại. Nếu token đã được ký bằng khóa còn tin cậy, chữ ký vẫn hợp lệ sau khi quản trị viên sửa policy ở Keycloak.

```mermaid
sequenceDiagram
    participant O as Quản trị IAM
    participant K as Keycloak
    participant C as Client
    participant A as API xác minh cục bộ
    K-->>C: Token A được phát trước cutoff
    O->>K: Đặt not-before mới
    C->>A: Gửi Token A còn hạn
    A->>A: Xác minh chữ ký và exp
    Note over A: Không có dữ liệu policy mới
    A-->>C: Có thể vẫn chấp nhận nếu các điều kiện cục bộ đạt
```

Đây là giới hạn của việc dùng token tự chứa mà không có kênh trạng thái bổ sung, không phải dấu hiệu chữ ký đã bị phá.

### 4.1. JWKS không phải danh sách thu hồi theo thời điểm

JWKS cung cấp khóa theo cấu hình để xác minh chữ ký. Tăng cutoff không tự làm khóa ký biến mất khỏi JWKS và không sửa payload token cũ.

Refresh cache khóa cũng không đồng nghĩa refresh not-before policy. Hai dữ liệu phục vụ hai việc khác nhau.

### 4.2. Discovery không tự tạo cơ chế đồng bộ policy

Một thư viện đọc metadata OIDC không tự có nghĩa nó định kỳ lấy và thực thi mọi cấu hình quản trị riêng của Keycloak. Cần biết thư viện/tích hợp hỗ trợ gì, không suy từ việc đăng nhập hoạt động rằng thu hồi thời gian cũng hoạt động.

## 5. Bảng kết quả theo cách xác minh

Giả sử token A phát trước cutoff nhưng vẫn còn hạn, và các kiểm tra khác đều đạt:

| Cách kiểm tra tại tài nguyên | Khả năng phát hiện cutoff mới |
|---|---|
| Chỉ giải mã payload | Không xác minh được token và không biết policy |
| Xác minh JWT cục bộ, không đồng bộ policy | Không tự biết cutoff mới |
| Xác minh JWT và kiểm tra mốc policy đã đồng bộ | Có thể từ chối nếu mapping phạm vi và dữ liệu policy đúng |
| Kiểm tra trạng thái trực tuyến có áp dụng policy | Có thể nhận kết quả không còn hợp lệ theo hành vi được kiểm chứng |
| Dùng kết quả kiểm tra trực tuyến bị cache lâu | Có thể tiếp tục chấp nhận trong cửa sổ cache |

Bảng không thay thế thử nghiệm với phiên bản và loại token thực tế. Đặc biệt, cache và các proxy/gateway có thể khiến kết quả khác với việc gọi trực tiếp một endpoint.

## 6. Keycloak kiểm tra policy ở đâu?

Keycloak có thể áp dụng mốc tại các bước kiểm tra token/grant theo luồng, chẳng hạn những xử lý liên quan tới refresh hoặc kiểm tra trạng thái. Tác động chính xác phải được đối chiếu với phiên bản, endpoint và loại token.

Không suy ra rằng:

- Mọi phiên tự bị xóa khỏi kho trạng thái.
- Mọi offline token bị xử lý giống refresh token trực tuyến.
- Mọi client tự nhận thông báo.
- Mọi API cùng lúc từ chối access token đã phát.

Cần kiểm tra riêng khả năng lấy token mới, kết quả introspection nếu dùng, trạng thái phiên và truy cập bằng token cũ.

### 6.1. Policy không thay logout

Đặt cutoff là thay điều kiện chấp nhận theo thời điểm phát. Logout xử lý phiên và có thể phối hợp thông báo với ứng dụng. Hai cơ chế có thể được dùng cùng nhau nhưng không được mô tả như cùng một thao tác.

### 6.2. Policy không sửa role

Token mới phát sau cutoff vẫn có thể mang role cũ nếu nguồn quyền chưa thay đổi. Nếu mục tiêu là thu hồi một role, phải sửa quan hệ cấp quyền và xử lý các token/phiên theo yêu cầu, không chỉ đổi mốc.

## 7. Cấu hình và thời gian

Biểu diễn quản trị có thể dùng field `notBefore` ở phạm vi được hỗ trợ. Ví dụ một phần representation:

```json
{
  "notBefore": 1800000000
}
```

Đây là giá trị minh họa, không phải mốc để áp dụng vào hệ thống thật. Cần dùng thời gian theo đơn vị mà API yêu cầu, thường là Unix time tính bằng giây ở field này, và xác nhận mô tả của phiên bản.

### 7.1. Đừng nhầm giây với millisecond

Đưa thời gian millisecond vào field giây có thể tạo mốc rất xa trong tương lai và ngăn nhiều token mới đáp ứng policy. Dùng hàm/chuyển đổi có tên rõ ràng và đọc lại giá trị sau thay đổi.

### 7.2. Đồng bộ đồng hồ

Các node phát token, nơi đặt policy và tài nguyên cần có đồng hồ phù hợp. Với độ chính xác theo giây, token phát sát ranh giới cần được kiểm tra đúng quy tắc so sánh của từng thành phần.

Mô hình thường là loại token có `iat` trước mốc, nhưng tiêu chí ranh giới và clock skew phải được kiểm chứng theo triển khai. Không tự đặt một mốc tương lai tùy ý để chắc chắn thu hồi rồi bỏ qua tác động tới việc cấp token mới.

### 7.3. Không hạ hoặc reset tùy tiện

Hạ cutoff có thể làm token cũ còn hạn trở lại đủ điều kiện theo mốc nếu không có kiểm soát khác ngăn chúng. Thu hồi theo mốc không phải lúc nào cũng là một dấu xóa không thể đảo ngược gắn vào từng token.

Nếu cần thay đổi ngược, phải đánh giá các token còn tồn tại và những cơ chế trạng thái khác, không chỉ coi đó là rollback cấu hình vô hại.

## 8. Push revocation có giới hạn tích hợp

Keycloak có thể cung cấp thao tác push revocation tới các client được cấu hình hỗ trợ, chẳng hạn có Admin URL và tích hợp phù hợp.

Ví dụ hình dạng endpoint quản trị ở cấp realm khi phiên bản hỗ trợ:

```http
POST /admin/realms/{realm}/push-revocation HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

Cần kiểm tra đúng API của phiên bản và phạm vi trước khi thực hiện. Thao tác này không biến push revocation thành một khả năng bắt buộc của mọi OIDC resource server.

Điều kiện vận hành gồm:

- Client/tài nguyên có thực sự hỗ trợ giao thức/cơ chế nhận policy không?
- Endpoint nhận có được cấu hình và truy cập được không?
- Thông điệp có được xác thực và xử lý đúng không?
- Dữ liệu có được cập nhật trên mọi instance không?
- Có bằng chứng xử lý hoặc chỉ có request đã gửi?

Một API dùng thư viện JWT phổ thông không tự nghe các thông báo này. Không coi một kết quả push thành công ở một client là bằng chứng mọi API đã cập nhật cutoff.

## 9. Thiết kế cách tài nguyên biết policy

### 9.1. Kiểm tra trạng thái trực tuyến

Tài nguyên có thể sử dụng introspection hoặc cơ chế trạng thái được thiết kế khi phù hợp. Cần xác nhận endpoint thực sự xét policy cần dùng và tài nguyên hiểu đúng kết quả.

Nếu cache kết quả active, thời gian cache góp phần vào độ trễ thu hồi. Khi endpoint không sẵn sàng, chính sách chấp nhận/từ chối cần rõ ràng theo độ nhạy của tài nguyên.

Không tự chấp nhận token chỉ vì mạng lỗi nếu yêu cầu của hệ thống cần biết trạng thái hiện tại để cấp quyền.

### 9.2. Đồng bộ policy để kiểm tra cục bộ

Một kiến trúc có thể phân phối mốc tới API qua kênh được xác thực, rồi API kiểm tra sau khi xác minh JWT:

```text
verify signature, issuer, audience and time claims
resolve applicable trusted policy
read token issued-at according to contract
reject if issued before applicable cutoff
continue with resource authorization
```

Đây là logic khái niệm. Hệ thống cần định nghĩa cách xác định phạm vi, xử lý token thiếu `iat`, lỗi đồng bộ, version policy và phục hồi sau restart.

Không lấy cutoff từ một claim cũ trong chính token rồi coi đó là mốc hiện tại. Token phát trước thay đổi không thể tự biết policy tương lai.

### 9.3. Lưu policy có phiên bản và phạm vi rõ

Khóa dữ liệu policy phải gắn với issuer/realm và client/phạm vi thực sự áp dụng. Một tên client giống nhau ở hai realm không có nghĩa cùng policy.

Cần ngăn bản cập nhật cũ ghi đè mốc mới ngoài ý muốn. Nếu thiết kế cho phép hạ mốc, đó phải là thay đổi có chủ đích và kiểm soát, không phải tác dụng phụ của cache hoặc restore.

### 9.4. Thời hạn access token ngắn hơn

Token ngắn hạn giới hạn cửa sổ một JWT còn được chấp nhận khi không có trạng thái bổ sung. Nó không tạo thu hồi tức thì.

Độ trễ thực tế còn gồm thời gian còn lại tới `exp`, clock skew và cache/kiểm tra của tài nguyên. Không thay yêu cầu thu hồi vài giây bằng một token có thời hạn vài phút rồi mô tả như đã tương đương.

## 10. Cache và nhiều instance tạo độ trễ thu hồi

Ví dụ:

```text
10:05:00  Policy được cập nhật ở IAM
10:05:02  Gateway A nhận mốc mới
10:05:20  Gateway B vẫn dùng cache cũ
10:06:00  API C mới tải lại policy
```

Cùng token A có thể bị từ chối ở A nhưng còn được nhận ở B/C trong cửa sổ này nếu kiến trúc cho phép cache cũ.

Vì vậy, cần đặt mục tiêu vận hành cụ thể:

- Policy được phân phối trong bao lâu?
- Node chưa cập nhật có được tiếp tục nhận lưu lượng nhạy cảm không?
- Có cơ chế đo độ cũ của policy không?
- Khởi động lại có làm mất watermark đã nhận không?
- Backup/restore có đưa mốc cũ trở lại không?

Khi kiểm thử, đi qua load balancer và nhiều instance, không chỉ gọi trực tiếp node đã cập nhật.

## 11. Not-before không đủ cho mọi sự cố

### 11.1. Một access token bị lộ

Cutoff có thể là một lựa chọn thu hồi rộng theo thời điểm, nhưng cần cân nhắc tác động tới các token hợp lệ khác. Nếu có cơ chế hẹp theo subject/session/token đáp ứng yêu cầu, phạm vi nhỏ hơn có thể phù hợp hơn.

### 11.2. Client credential bị lộ

Nếu kẻ tấn công vẫn có credential hợp lệ, họ có thể tiếp tục xin token mới sau cutoff trong những luồng được cho phép. Cần xử lý credential và quyền của client, không chỉ làm token cũ hết điều kiện.

### 11.3. Khóa ký bị lộ

Kẻ có khả năng tạo token giả bằng khóa được tin có thể tự đặt thời điểm phát sau cutoff. Not-before không thay thế xử lý khóa ký, trust và token bị ảnh hưởng.

### 11.4. Dữ liệu quyền sai

Nếu mapper vẫn lấy một thuộc tính trái quyền hoặc role vẫn được cấp sai, token mới cũng tiếp tục mang dữ liệu sai. Phải sửa nguồn cấp quyền và kiểm chứng trên tài nguyên.

## 12. Runbook áp dụng một cutoff

1. Xác định mục tiêu: token nào cần mất hiệu lực và trong bao lâu.
2. Chọn phạm vi hẹp nhất phù hợp, xác nhận client/ngữ cảnh liên quan.
3. Lập danh sách tài nguyên và cách chúng xác minh token.
4. Xác nhận kênh đồng bộ hoặc kiểm tra trạng thái, cùng thời gian cache.
5. Chuẩn bị một token thử nghiệm phát trước mốc trong môi trường kiểm soát.
6. Cập nhật policy bằng giao diện/API được hỗ trợ, đọc lại giá trị và đơn vị.
7. Phân phối/đẩy policy theo cơ chế mà tài nguyên hỗ trợ.
8. Kiểm tra token cũ ở Keycloak và tại từng nhóm tài nguyên.
9. Kiểm tra token mới, refresh, phiên và offline access nếu có trong phạm vi.
10. Theo dõi node chưa cập nhật, lỗi xác thực và tác động ngoài dự kiến.

Không kết thúc yêu cầu chỉ vì màn hình IAM đã hiển thị mốc mới. Tiêu chí phải gắn với kết quả ở tài nguyên đang phục vụ yêu cầu.

## 13. Ma trận kiểm chứng

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Token phát trước cutoff, còn exp | Thành phần thực thi policy từ chối theo đúng phạm vi |
| Cùng token ở API chỉ xác minh JWT | Quan sát rõ giới hạn khi không có policy mới |
| Token phát sau cutoff | Không bị từ chối chỉ vì thuộc cùng user/client; vẫn phải đạt mọi điều kiện khác |
| Token sát ranh giới thời gian | Quy tắc so sánh và đơn vị đúng, có xử lý clock skew theo thiết kế |
| Refresh token phát trước mốc | Hành vi của endpoint/luồng phù hợp với tiêu chí đã định |
| Có offline access | Kiểm tra riêng, không suy từ kết quả online |
| Một node dùng policy cũ | Phát hiện được độ cũ và áp dụng cách xử lý đã thiết kế |
| Push chỉ tới một client | Không báo mọi tài nguyên đã thu hồi |
| Introspection có cache | Đo cửa sổ chấp nhận cũ và tác động khi endpoint lỗi |
| Hạ/reset mốc trong môi trường thử nghiệm | Hiểu khả năng token cũ trở lại đủ điều kiện |
| Client có credential bị lộ vẫn hoạt động | Chứng minh cần xử lý cả nguồn cấp token mới |

## 14. Chẩn đoán các hiểu nhầm phổ biến

**Đã đặt not-before nhưng API vẫn cho phép.** Kiểm tra API có dữ liệu policy hoặc có gọi cơ chế trạng thái không. Chữ ký và `exp` vẫn có thể hợp lệ.

**Đã tải lại JWKS nên policy phải mới.** JWKS là khóa xác minh, không phải kênh đồng bộ mọi trạng thái thu hồi.

**Token có nbf nên đã được bảo vệ bởi policy.** `nbf` trong token và mốc chấp nhận theo `iat` là hai kiểm tra khác nhau.

**Chỉ cần push revocation một lần.** Cần tích hợp nhận, xử lý, cập nhật mọi node và bằng chứng thành công; OIDC không tự bắt mọi API hỗ trợ cơ chế riêng này.

**Đặt cutoff tương lai để an toàn hơn.** Có thể vô tình chặn cả token mới hợp lệ theo clock hiện tại. Cần thời gian, đơn vị và phạm vi đúng.

**Rollback mốc không có rủi ro vì chỉ sửa cấu hình.** Có thể làm token cũ còn hạn trở lại đủ điều kiện theo mốc nếu không bị chặn bởi cơ chế khác.

## 15. Bài thực hành

Trong realm/client thử nghiệm:

1. Phát token A và ghi metadata thời điểm phát/hết hạn, không lưu token vào tài liệu công khai.
2. Dùng một tài nguyên chỉ xác minh JWT cục bộ và quan sát token hoạt động.
3. Đặt cutoff sau thời điểm phát A bằng cơ chế quản trị được hỗ trợ.
4. So sánh kết quả ở endpoint trạng thái/refresh phù hợp với kết quả tại tài nguyên.
5. Bổ sung cơ chế thực thi policy theo kiến trúc thử nghiệm rồi kiểm tra lại A.
6. Phát token B sau mốc và kiểm tra nó theo cùng điều kiện tài nguyên.
7. Thử nhiều instance/cache với độ trễ có kiểm soát.
8. Nếu có offline token, kiểm tra riêng thay vì suy luận từ token A.

Kết quả cần đạt là giải thích được tại sao một policy đã đổi ở Keycloak chưa chắc đã đổi quyết định của API. Not-before có hiệu lực vận hành khi phạm vi, thời gian và cơ chế thực thi được nối thành một chuỗi có bằng chứng, thay vì chỉ tồn tại như một giá trị trong cấu hình IAM.