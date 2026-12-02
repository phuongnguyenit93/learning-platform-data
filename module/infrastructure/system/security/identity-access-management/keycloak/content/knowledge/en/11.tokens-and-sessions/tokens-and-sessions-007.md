# Xoay refresh token, giới hạn tái sử dụng và lỗi đồng thời

Refresh token cho phép client xin token mới theo grant và phiên đã được cấp. Khi bật cơ chế xoay hoặc thu hồi sau sử dụng, một refresh thành công có thể làm thay đổi credential mà client phải giữ cho lần tiếp theo. Đây là thay đổi trạng thái, không chỉ là một HTTP request có thể gọi lặp tùy ý.

Trong hệ thống có nhiều tab, request song song hoặc nhiều replica, lỗi thường xuất hiện khi hai nơi cùng dùng một refresh token, response đến sai thứ tự hoặc server đã xử lý nhưng client mất kết nối. Tăng giới hạn tái sử dụng có thể làm triệu chứng ít xảy ra hơn, nhưng không thay thế quản lý trạng thái đúng.

Bài này giải thích chính sách rotation/reuse trong Keycloak, các cuộc đua thường gặp và cách thiết kế một tiến trình refresh có chủ sở hữu, cập nhật nhất quán và xử lý được kết quả không xác định.

## 1. Ba việc cần phân biệt

| Khái niệm | Ý nghĩa |
|---|---|
| Phát hành refresh token mới | Response có một credential refresh mới |
| Thu hồi/không cho dùng lại bản cũ | Server không tiếp tục chấp nhận bản cũ theo chính sách |
| Cập nhật trạng thái ở client | Consumer thay credential đang lưu bằng trạng thái đúng cho lần sau |

Không suy ra cả ba tự xảy ra chỉ vì response có field `refresh_token`.

Một server có thể phát hành bản mới nhưng còn chấp nhận bản cũ theo cấu hình. Ngược lại, khi policy loại bản cũ, client lưu sai có thể mất khả năng làm mới dù vẫn giữ access token chưa hết hạn.

Refresh token phải được coi là opaque credential. Client không nên giải mã cấu trúc nội bộ để tự đoán token nào là bản mới nhất hoặc còn được server chấp nhận.

## 2. Các cấu hình liên quan trong Keycloak

Ở khu vực token/realm tương ứng, Keycloak có những lựa chọn như Revoke Refresh Token và Refresh Token Max Reuse trong các phiên bản hỗ trợ. Tên và vị trí giao diện có thể khác.

### Revoke Refresh Token

Khi cơ chế này được bật, việc sử dụng refresh token và phát hành bản thay thế được quản lý theo chính sách thu hồi/sử dụng lại tương ứng. Consumer cần lưu bản mới và hiểu bản cũ còn được phép sử dụng đến đâu.

Khi không bật cơ chế thu hồi đó, không được coi việc xóa bản cũ khỏi bộ nhớ client là đã vô hiệu hóa bản cũ tại server.

### Refresh Token Max Reuse

Cấu hình này giới hạn số lần tái sử dụng theo cách Keycloak theo dõi, không phải số phút grace period.

Những điểm cần giữ rõ:

- Giá trị 0 không có nghĩa tắt refresh; nó hướng đến không cho thêm lần tái sử dụng ngoài lần dùng đầu theo cơ chế đó.
- Một giá trị lớn hơn cho phép mức dùng lại tương ứng trong những điều kiện server áp dụng.
- Đây không phải danh sách gồm N refresh token bất kỳ cùng hợp lệ mãi.
- Khi chuỗi sử dụng tiến sang token khác, bản trước có thể không còn được chấp nhận theo quy tắc theo dõi.
- Hành vi và hậu quả khi dùng lại cần được kiểm chứng trên phiên bản, loại phiên và cấu hình thực tế.

Không nhầm Max Reuse với thời hạn refresh token, secret rotation grace period hoặc số lần đăng nhập lại.

### Không suy diễn phạm vi thu hồi khi phát hiện dùng lại

Một lỗi reuse có thể ảnh hưởng trạng thái grant/client session theo cơ chế triển khai. Không mặc định chỉ request đó thất bại mà mọi token mới đều còn dùng được; cũng không mặc định mọi phiên của người dùng trên toàn hệ thống đều đã bị đóng.

Phải kiểm chứng tác động cụ thể: request tiếp theo, refresh token mới, client session, access token đã phát hành và những phiên khác.

## 3. Mô hình chuỗi refresh

Dùng ký hiệu:

```text
R0: refresh token ban đầu
A0: access token đang sử dụng

refresh bằng R0
    -> response có A1 và R1

lưu R1 theo hợp đồng
refresh tiếp bằng R1
    -> response có A2 và R2
```

Đây là mô hình giải thích của ứng dụng, không phải tên field hay schema nội bộ mà Keycloak bảo đảm cung cấp.

```mermaid
flowchart LR
    S0[Trạng thái 0: A0 và R0] -->|refresh hợp lệ| S1[Trạng thái 1: A1 và R1]
    S1 -->|refresh hợp lệ| S2[Trạng thái 2: A2 và R2]
    S0 -. dùng lại R0 .-> X[Chấp nhận trong giới hạn hoặc từ chối theo policy]
```

Client nên biết trạng thái nào nó đang sở hữu và phiên bản nào đã được lưu. Không dùng thời điểm response đến làm bằng chứng tuyệt đối về thứ tự tiến triển tại server.

## 4. Cuộc đua thứ nhất: hai request dùng cùng refresh token

Giả sử nhiều API call cùng nhận thấy A0 gần hết hạn:

```text
Request A đọc R0
Request B đọc R0
A gửi refresh R0
B gửi refresh R0
```

Với chính sách không cho dùng lại, một request có thể thành công còn request khác bị từ chối. Đó có thể là lỗi đồng thời của client, không nhất thiết là người dùng đã hết phiên.

```mermaid
sequenceDiagram
    participant A as Tác vụ A
    participant B as Tác vụ B
    participant K as Keycloak
    A->>K: Refresh R0
    B->>K: Refresh R0
    K-->>A: Response A1, R1
    K-->>B: Có thể bị từ chối theo policy reuse
```

Nếu tăng Max Reuse để cả hai có thể thành công trong một số điều kiện, ứng dụng lại có thể nhận hai response với những bản refresh khác nhau. Lúc đó còn một vấn đề khác: response nào được lưu và bản nào server sẽ chấp nhận về sau.

Vì vậy, mục tiêu nên là điều phối để một trạng thái refresh có một thao tác làm mới đang xử lý theo thiết kế, thay vì dựa vào nhiều lần dùng lại để che cuộc đua.

## 5. Cuộc đua thứ hai: response đến sai thứ tự

Ví dụ:

```text
A gửi R0 -> server tạo kết quả RA
B cũng gửi R0 -> server xử lý theo policy và tạo kết quả RB nếu được phép
response B về trước, client lưu RB
response A về sau, client ghi đè bằng RA
```

Bản ghi cuối tại client không chắc là trạng thái phù hợp nhất với chuỗi sử dụng đã diễn ra tại server.

Không chọn token “mới nhất” bằng:

- Thứ tự từ điển của chuỗi token.
- Một claim thời gian tự đọc trong refresh token.
- Thời hạn dài hơn.
- Response đến sau.

Những cách đó không thay hợp đồng rotation và có thể sai khi thời gian trùng nhau hoặc server có trạng thái riêng.

### Compare-and-swap giúp gì?

Một credential record có version cho phép cập nhật có điều kiện:

```text
chỉ ghi kết quả nếu version hiện tại vẫn là version mà request đã đọc
```

Điều này ngăn một response cũ ghi đè trạng thái đã được cập nhật ở kho của ứng dụng.

Nhưng compare-and-swap **không tự giải quyết mọi hậu quả tại Keycloak** nếu hai refresh request thực sự đã được gửi. Server có thể đã tiến trạng thái theo cả hai request. Cần kết hợp ngăn in-flight trùng với cập nhật nguyên tử và phương án khôi phục.

## 6. Cuộc đua thứ ba: timeout và crash

Một timeout có thể xảy ra ở nhiều thời điểm:

| Thời điểm | Điều client biết |
|---|---|
| Trước khi request được gửi và biết chắc chưa gửi | Server chưa xử lý request đó |
| Sau khi gửi nhưng chưa nhận response | Có thể server đã xử lý hoặc chưa |
| Sau khi nhận response nhưng trước khi lưu bền vững | Credential mới có thể đã được phát hành nhưng client chưa giữ được |
| Sau khi lưu thành công nhưng trước khi thông báo cho waiter | Trạng thái mới có thể đã có trong kho; waiter cần đọc lại |

Trường hợp không xác định không thể được biến thành “chưa xử lý” chỉ vì client nhận lỗi mạng.

Nếu server đã thay R0 bằng R1 nhưng response bị mất, retry R0 có thể bị từ chối. Nếu chính sách cho phép dùng lại có giới hạn, một lần thử có kiểm soát có thể có hành vi khác, nhưng phải được thiết kế và kiểm chứng theo policy; không coi đó là bảo đảm khôi phục chung.

OAuth refresh không mặc định cung cấp một Idempotency-Key mà client tự thêm là có thể yêu cầu server trả lại cùng kết quả. Không giả định một header tùy ý làm token endpoint trở thành giao dịch exactly-once.

Khi không thể khôi phục bằng chứng hợp lệ, cần kết thúc trạng thái làm mới và hướng đến luồng đăng nhập lại phù hợp, thay vì dùng token hết hạn hoặc bỏ xác minh.

## 7. Thiết kế một refresh coordinator

Coordinator là thành phần chịu trách nhiệm sở hữu và cập nhật một trạng thái credential. Nó có thể nằm trong thư viện auth của SPA hoặc backend, tùy kiến trúc.

Một thuật toán khái niệm:

```text
1. Đọc credential record hiện tại.
2. Nếu access token còn đủ hiệu lực cho request, trả token phù hợp.
3. Nhận quyền xử lý refresh cho record đó.
4. Đọc lại trạng thái sau khi đã có quyền xử lý.
5. Nếu một nơi khác vừa làm mới xong, dùng trạng thái mới.
6. Gửi một refresh request theo đúng issuer/client/method.
7. Kiểm tra response và điều kiện giao thức liên quan.
8. Lưu đồng bộ access token, refresh token và metadata với version mới.
9. Thông báo hoàn thành bằng tham chiếu trạng thái.
10. Giải phóng quyền xử lý và cho waiter đọc kết quả.
```

Đọc lại sau khi có quyền xử lý tránh việc một waiter vừa được đánh thức vẫn dùng snapshot cũ.

### Đơn vị điều phối là gì?

Không chỉ khóa theo username hoặc Client ID. Cùng một người có thể có nhiều phiên/thiết bị; cùng một client phục vụ nhiều người dùng.

Khóa cần gắn với credential record/grant/session mà ứng dụng đang quản lý và hiểu rõ phạm vi server tương ứng. Không dùng nguyên refresh token làm tên khóa được ghi ra log.

Hai tab đăng nhập riêng cũng không nên được mặc định là hoàn toàn độc lập chỉ vì có hai bộ nhớ JavaScript. Cần kiểm tra quan hệ SSO/client session và token thực tế trong mô hình triển khai.

## 8. Single-flight trong một process

Với nhiều request trong cùng process, có thể giữ một tác vụ refresh đang chạy và cho các request khác chờ cùng kết quả.

Mã giả:

```text
ensureAccessToken():
    state = readCurrentState()
    if state.accessToken đủ hiệu lực:
        return state.accessToken

    if refreshTask đang tồn tại:
        await refreshTask
        return readValidatedCurrentAccessToken()

    refreshTask = refreshAndCommitState()
    try:
        await refreshTask
        return readValidatedCurrentAccessToken()
    finally:
        clear refreshTask nếu vẫn là tác vụ đó
```

Mã giả không phải thư viện hoàn chỉnh. Nó chưa tự xử lý nhiều process, crash, phiên thay đổi hoặc các yêu cầu idempotency của API nghiệp vụ.

Những chi tiết cần chú ý:

- Waiter đọc lại token sau refresh, không giữ A0 cũ.
- Hủy một request chờ không nên tự hủy tác vụ chung của mọi request khác ngoài thiết kế.
- Khi user logout hoặc đổi tài khoản, kết quả refresh cũ không được ghi vào phiên mới.
- Lỗi refresh cần được chia sẻ nhất quán, không khiến mọi waiter tạo một lần retry riêng.

## 9. Nhiều tab và nhiều replica

### Nhiều tab trong trình duyệt

Các tab có thể có bộ nhớ riêng nhưng cùng làm việc với một phiên hoặc credential được chia sẻ. Cần cơ chế phối hợp phù hợp môi trường và thư viện đang dùng.

Có thể thiết kế một chủ thể điều phối và thông báo trạng thái cho các tab khác. Không phát tán raw refresh token rộng hơn chỉ để giải quyết đồng thời; thông báo “trạng thái đã thay đổi” và đọc qua cơ chế bảo vệ phù hợp thường là ranh giới dễ quản trị hơn.

Một giá trị cờ trong localStorage không tự trở thành khóa nguyên tử, chống crash hoặc chống hai tab cùng nhận quyền. Cần hiểu bảo đảm thực tế của cơ chế được chọn.

### Nhiều replica backend

Nếu token nằm trong kho dùng chung, single-flight trong RAM của một instance không đủ. Cần điều phối liên instance, versioned writes hoặc kiến trúc sở hữu trạng thái thích hợp.

Ví dụ credential record nội bộ có thể gồm:

```text
record_id
issuer
client_id
application_session_reference
generation
access_token và thời hạn
refresh_token
trạng thái refresh/ownership theo thiết kế
```

Đây là mô hình lưu trữ của ứng dụng, không phải schema Keycloak bắt buộc.

Kho này là kho credential, cần kiểm soát truy cập và bảo vệ dữ liệu tương ứng. Không biến nó thành cache công khai có thể đọc từ mọi dịch vụ.

### Lease và fencing không phải phép màu

Một distributed lock có lease có thể hết hạn khi request tới Keycloak vẫn đang chạy. Replica khác nhận lock và gửi request mới thì cuộc đua vẫn tồn tại.

Fencing/version giúp ngăn owner cũ ghi đè kho dữ liệu, nhưng Keycloak không tự hiểu fencing token nội bộ của ứng dụng để bỏ tác động của một HTTP request đã đến.

Thiết kế cần tính thời hạn gọi, gia hạn quyền sở hữu, trạng thái kết quả không xác định và hành vi khôi phục. Không tuyên bố exactly-once toàn chuỗi chỉ vì đã dùng distributed lock.

## 10. Lưu kết quả refresh một cách nhất quán

Response có thể chứa access token mới, refresh token mới và metadata thời hạn. Consumer cần cập nhật một trạng thái thống nhất.

Nếu lưu access token mới nhưng vẫn giữ refresh token cũ do thao tác ghi thứ hai thất bại, ứng dụng có thể hoạt động tạm thời rồi lỗi ở lần làm mới tiếp theo.

Cần xem xét:

- Giao dịch lưu token pair và metadata.
- Version/generation của credential record.
- Session/logout version để response cũ không hồi sinh phiên đã kết thúc.
- Xác minh response đúng ngữ cảnh và schema cần thiết.
- Hành vi khi response không trả refresh token mới theo hợp đồng server.

Không xóa credential hiện tại chỉ vì field mới vắng mặt nếu hợp đồng yêu cầu giữ bản hiện tại. Ngược lại, không cố giữ bản cũ khi server đã trả bản thay thế và policy yêu cầu dùng bản mới.

Nếu response refresh có ID token, xử lý theo quy tắc OIDC dành cho response làm mới và thư viện tương ứng. Không áp dụng máy móc mọi giả định của callback đăng nhập ban đầu.

## 11. Khi nào nên bắt đầu refresh?

Không đợi mọi request đều chạm lỗi hết hạn rồi đồng loạt refresh. Có thể làm mới trước khi token không còn đủ thời gian cho request dự kiến, với khoảng an toàn phù hợp độ trễ và clock skew.

Trong nhiều replica, dùng jitter hoặc cách điều phối phù hợp để tránh cùng xin token tại một thời điểm.

Tuy nhiên, refresh quá sớm và quá thường xuyên làm tăng tải và số lần thay trạng thái. Cần đo theo thời hạn token, hành vi người dùng và yêu cầu API.

### Không refresh cho mọi lỗi API

Một lỗi thiếu quyền hoặc sai audience không được sửa bằng việc làm mới lặp lại cùng grant.

Các API thường phân biệt lỗi xác thực và phân quyền qua hợp đồng response của chúng. Client cần hiểu mã lỗi cụ thể thay vì coi mọi 401/403 là lệnh refresh.

Nếu tự retry API sau khi có access token mới, phải xét tính idempotent của hành động. Không tự gửi lại một thao tác tạo đơn hoặc tác động nghiệp vụ chỉ vì token vừa được làm mới mà chưa biết request trước đã được xử lý đến đâu.

## 12. Tăng Max Reuse có những đánh đổi nào?

Giới hạn tái sử dụng có thể giảm một số lỗi do request lặp hoặc điều kiện mạng trong phạm vi server cho phép. Nhưng cùng một khả năng dùng lại cũng có thể bị bên lấy được refresh token tận dụng.

Server không thể chỉ nhìn token mà luôn biết một lần dùng lại là do hai tab hợp lệ hay do người khác đã đánh cắp credential.

Trước khi tăng, cần xác định:

```text
lỗi có thật sự do reuse không?
bao nhiêu request refresh đang song song?
consumer có single-flight và cập nhật nguyên tử chưa?
policy thực tế cho phép những chuỗi sử dụng nào?
cửa sổ quyền của một credential bị lộ thay đổi ra sao?
```

Không chọn một số lớn chỉ để biểu đồ lỗi giảm. Cũng không cho rằng 0 tự bảo đảm an toàn nếu client để lộ token hoặc xử lý crash không đúng.

Đối với offline token hoặc tùy chọn refresh trong luồng khác, cần kiểm tra chính sách áp dụng riêng. Không suy từ một phép thử refresh người dùng thông thường ra mọi ngữ cảnh.

## 13. Phân biệt lỗi reuse với các lỗi khác

`invalid_grant` không chỉ có một nguyên nhân. Nó có thể liên quan hết hạn, phiên không còn hợp lệ, trạng thái grant hoặc điều kiện khác bên cạnh reuse.

| Dấu hiệu | Hướng điều tra |
|---|---|
| Lỗi xuất hiện khi nhiều API call cùng hết hạn | Kiểm tra refresh đồng thời và waiter |
| Lỗi sau response thành công nhưng trạng thái lưu vẫn cũ | Kiểm tra lưu atomically và version |
| Chỉ một replica lỗi | Credential/token cache và phối hợp liên instance |
| Lỗi sau thay client secret | Client authentication, không mặc định là reuse |
| Lỗi sau thời gian không hoạt động | Idle/max và trạng thái phiên |
| Lỗi sau timeout mạng | Kết quả không xác định của request trước |
| Lỗi lặp sau logout hoặc đổi tài khoản | Response cũ ghi vào phiên mới hoặc state không được dọn |
| Lỗi từ mạng/thiết bị bất thường | Có thể cần điều tra credential bị lộ, cùng ngữ cảnh khác |

Không tăng quyền, tắt rotation hoặc kéo dài session trước khi xác định lớp lỗi. Những thay đổi đó có thể che triệu chứng và mở rộng rủi ro.

Địa chỉ IP khác nhau là tín hiệu có thể hữu ích nhưng không tự chứng minh tấn công; proxy, NAT và môi trường người dùng có thể thay đổi. Điều tra cần nhiều bằng chứng.

## 14. Quan sát mà không làm lộ refresh token

Có thể ghi:

```text
credential record/session reference nội bộ
generation trước và sau
thời điểm bắt đầu/kết thúc refresh
replica/owner xử lý
kết quả, nhóm lỗi và correlation reference
số waiter và số lần refresh đang chạy theo thiết kế
phiên bản cấu hình rotation/reuse
```

Không ghi refresh token, access token, ID token, client secret hoặc client assertion nguyên vẹn. Không dump token request/response vào tracing khi bật debug.

Các sự kiện/log Keycloak có thể bổ sung ngữ cảnh, nhưng cần kiểm tra dữ liệu thực sự được phát hành theo cấu hình. Không giả định cùng một event schema hoặc phạm vi thu hồi xuất hiện ở mọi phiên bản.

Chỉ số có ích gồm tỷ lệ refresh thành công, lỗi grant theo ngữ cảnh, refresh trùng, timeout không xác định và lỗi ghi trạng thái. Những số liệu đó giúp phân biệt vấn đề đồng thời với vấn đề thời hạn/credential.

## 15. Kiểm chứng bằng lỗi có chủ đích

Một bài thử chỉ refresh tuần tự một lần sẽ bỏ qua phần lớn lỗi của chủ đề này. Cần các kịch bản đại diện cho failure model thực tế.

| Kịch bản | Điều cần quan sát |
|---|---|
| R0 được dùng lần đầu | Thành công theo grant hợp lệ |
| Dùng lại R0 với Max Reuse 0 | Hành vi từ chối đúng chính sách triển khai |
| Reuse trong giới hạn cấu hình khác | Hiểu số lần và điều kiện, không nhầm thành thời gian grace |
| Dùng token mới rồi thử lại bản cũ | Quy tắc tiến trạng thái và stale token |
| Hai refresh cùng lúc | Coordinator ngăn trùng hoặc hệ thống xử lý đúng kết quả |
| Response về đảo thứ tự | Không có stale write hoặc kết luận sai về trạng thái server |
| Timeout sau khi server có thể đã xử lý | Không retry vô hạn, có đường khôi phục rõ |
| Crash sau response trước commit | Không giả định credential mới đã được lưu |
| Crash sau commit trước notify | Waiter đọc được trạng thái hiện tại |
| Lock lease hết khi request còn chạy | Hiểu giới hạn fencing và tác động mạng còn tồn tại |
| Logout trong lúc refresh | Response không hồi sinh phiên đã kết thúc |
| Nhiều tab/replica | Cùng một credential chain được phối hợp đúng phạm vi |
| API lỗi thiếu quyền | Không tạo vòng lặp refresh |
| Refresh mới thành công | Access token cũ vẫn được đánh giá theo vòng đời riêng |

Không dùng token production để tạo các cuộc đua phá trạng thái người dùng thật. Dùng tài khoản và môi trường thử phù hợp, ghi nhận chính sách đang áp dụng để kết quả có thể giải thích.

## 16. Tình huống áp dụng

Một backend có ba replica lưu token trong kho dùng chung. Khi access token gần hết hạn, mỗi replica tự refresh rồi ghi kết quả. Hệ thống có rotation và thỉnh thoảng báo `invalid_grant`; đội vận hành dự định tăng Max Reuse.

Điều tra cho thấy cả ba replica thường đọc cùng generation và gửi cùng R0. Một response chậm còn có thể ghi đè token đã được replica khác cập nhật. Đây là lỗi điều phối và lưu trạng thái, không chỉ là mức reuse quá thấp.

Thiết kế cần bổ sung quyền sở hữu refresh ở đúng credential record, đọc lại sau khi nhận quyền, cập nhật token pair với version và xử lý lease/timeout theo failure model. Max Reuse được chọn sau khi hiểu những yêu cầu và rủi ro đó, không dùng làm biện pháp thay thế.

Kết quả cần chứng minh là một đợt request song song không tạo nhiều refresh ngoài thiết kế, response cũ không ghi đè phiên mới và tình huống không biết server đã xử lý hay chưa có đường xử lý an toàn.

Refresh token rotation có tác dụng khi server và client cùng quản lý đúng một quá trình chuyển trạng thái. Chính sách tái sử dụng là một phần của quá trình đó; khả năng kiểm soát đồng thời, lưu kết quả và khôi phục sau lỗi mới quyết định hệ thống có vận hành ổn định mà vẫn giữ được ranh giới bảo mật hay không.