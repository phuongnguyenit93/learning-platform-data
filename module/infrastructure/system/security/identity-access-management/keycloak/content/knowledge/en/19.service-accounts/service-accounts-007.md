# Quản lý token ngắn hạn và xử lý hết hạn

Trong tích hợp máy với máy, service account thường nhận access token từ Keycloak rồi dùng token để gọi API. Token có thời hạn ngắn giúp giới hạn thời gian sử dụng một token bị lộ, nhưng đòi hỏi workload biết lúc nào cần xin token mới và xử lý đúng khi token hết hạn hoặc bị từ chối.

Một cơ chế quản lý token tốt cần cân bằng ba mục tiêu: không dùng token quá hạn, không xin token cho mọi request và không tạo đợt tải đồng loạt khi nhiều tiến trình cùng làm mới. Nó cũng phải phân biệt lỗi token với thiếu quyền và tránh gửi lại thao tác ghi ngoài ý muốn.

Bài học tập trung vào service account dùng Client Credentials trong Keycloak, độc lập với ngôn ngữ hoặc framework triển khai workload.

## 1. Thời hạn token giải quyết vấn đề gì?

Access token là bằng chứng được API chấp nhận theo các điều kiện như issuer, audience, thời hạn và quyền. Với Bearer token thông thường, bên giữ token có thể sử dụng nó trong phạm vi còn được chấp nhận.

Thời hạn ngắn làm giảm cửa sổ sử dụng token bị lộ, đồng thời giúp những thay đổi về quyền được phản ánh qua token mới thường xuyên hơn. Nó không tự ngăn một kẻ đã có credential của client tiếp tục xin token mới.

Cần phân biệt:

| Dữ liệu | Mục đích | Vòng đời |
|---|---|---|
| Client secret hoặc khóa riêng | Chứng minh danh tính workload với Keycloak | Được quản lý và xoay theo chính sách credential |
| Access token | Gọi API trong phạm vi đã được cấp | Ngắn hạn theo cấu hình token |
| Refresh token nếu được cấu hình hỗ trợ | Xin token mới theo cơ chế refresh | Có chính sách riêng và cũng là dữ liệu nhạy cảm |

Trong Client Credentials thông dụng, workload xin access token mới bằng client authentication. Không thiết kế dựa trên giả định rằng token response luôn có refresh token. Nếu môi trường bật một khả năng refresh đặc thù, phải kiểm tra phiên bản, cấu hình, cách bảo vệ và vòng đời riêng của nó.

## 2. Đọc thời gian hiệu lực đúng cách

Token response thường có `expires_in`, ví dụ:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

`expires_in` biểu diễn thời gian sống theo giây trong response. Con số 300 chỉ minh họa, không phải giá trị cố định của mọi client Keycloak.

Nếu access token là JWT, có thể có các claim thời gian:

| Claim | Ý nghĩa |
|---|---|
| `iat` | Thời điểm phát hành |
| `exp` | Thời điểm hết hạn |
| `nbf` nếu có | Thời điểm sớm nhất token được chấp nhận |

Các claim này sử dụng thời gian tuyệt đối theo quy ước của JWT. API phải xác minh chúng cùng chữ ký và các điều kiện khác theo cơ chế tin cậy đã cấu hình.

### 2.1. Giải mã JWT không đồng nghĩa xác minh token

Workload có thể đọc `exp` của token do nó vừa nhận từ endpoint tin cậy để hỗ trợ lập lịch. Việc đọc payload không biến dữ liệu đó thành bằng chứng cho một quyết định cấp quyền.

Resource server vẫn phải xác minh token đúng cách. Không nhận một chuỗi token tùy ý từ bên ngoài, chỉ đọc `exp` rồi coi đó là một token được phép sử dụng.

Cũng không giả định mọi access token sẽ luôn là JWT đọc được. Cơ chế cache của bên gọi có thể dựa vào metadata phản hồi như `expires_in`, với hợp đồng và kiểm tra response phù hợp.

### 2.2. Không hardcode thời hạn thực tế

Thời hạn có thể chịu ảnh hưởng của cấu hình realm, client và khả năng từng phiên bản. Khi thay cấu hình, token đã phát hành không tự đổi `exp`.

Workload nên sử dụng thời hạn của token response thực tế. Nếu response thiếu dữ liệu cần thiết hoặc trả thời hạn không hợp lệ, không mặc định cache token vô thời hạn.

## 3. Phân biệt mốc làm mới và mốc ngừng sử dụng

Chờ đúng giây hết hạn mới xin token tạo ra một khoảng trống dễ gây lỗi. Ngược lại, làm mới quá sớm làm tăng tải không cần thiết.

Nên có hai mốc riêng:

```text
renew_at:
  Bắt đầu cố gắng xin token mới.

safe_until:
  Không tiếp tục sử dụng token cũ sau mốc an toàn này.
```

Khoảng từ `renew_at` đến `safe_until` cho phép xử lý một gián đoạn ngắn của token endpoint mà vẫn dùng token cũ nếu nó còn đủ hiệu lực và chính sách hệ thống cho phép.

### 3.1. Dùng đồng hồ monotonic cho lịch cục bộ

Đồng hồ hệ thống theo giờ thực có thể nhảy khi đồng bộ thời gian. Để tính khoảng chờ trong tiến trình, nên dùng đồng hồ monotonic, tức loại đồng hồ đo khoảng thời gian không bị điều chỉnh như giờ lịch.

Một cách tính bảo thủ là ghi nhận thời điểm ngay trước khi gửi request xin token:

```text
t_send = thời điểm monotonic trước request thành công
L = expires_in nhận được
M = khoảng dự phòng an toàn
R = thời gian dành trước cho làm mới
J = độ lệch ngẫu nhiên để phân tán làm mới

safe_until = t_send + L - M
renew_at   = safe_until - R - J
```

Dùng mốc gửi request giúp không cộng thêm toàn bộ độ trễ nhận response vào thời gian token được coi là còn dùng được. Cần kiểm tra lại khi nhận response: nếu token không còn đủ thời gian an toàn thì không lưu nó như một token sử dụng lâu dài.

Đây là mô hình bên gọi, không phải công thức nội bộ của Keycloak. Khi cần đối chiếu với `exp`, phải chuyển đổi giữa thời gian tuyệt đối và monotonic có kiểm soát, đồng thời tính đến sai lệch đồng hồ.

### 3.2. Ví dụ lịch làm mới

Giả sử:

```text
L = 300 giây
M = 15 giây
R = 30 giây
J = 10 giây cho lần cấp này
```

Khi đó:

```text
safe_until = t_send + 285 giây
renew_at   = t_send + 245 giây
```

Workload bắt đầu làm mới trước mốc ngừng sử dụng 40 giây trong lần này. Nếu xin token mới tạm thời thất bại, nó chỉ có thể tiếp tục dùng token cũ trong phần thời gian an toàn còn lại và theo chính sách đã chọn.

Các con số cần được chọn theo độ trễ token endpoint, sai lệch đồng hồ, deadline của request và SLA hệ thống. Không áp dụng một tỷ lệ cố định cho mọi thời hạn, đặc biệt khi token rất ngắn.

### 3.3. Không coi clock skew của API là thời gian được dùng thêm

API có thể cho phép một mức lệch đồng hồ trong xác minh token. Bên gọi không nên cố dùng token sau `exp` bằng cách dựa vào phần nới đó.

Đồng bộ thời gian ở Keycloak, workload và API vẫn cần thiết. Khi đồng hồ lệch đáng kể, lỗi có thể xuất hiện ở cả `exp`, `nbf` và cơ chế client authentication dùng assertion có thời gian.

## 4. Cache access token theo đúng ngữ cảnh

Nếu mỗi API request đều xin token mới, workload làm tăng tải và phụ thuộc vào token endpoint dù token trước đó còn hiệu lực. Một token cache trong bộ nhớ thường đủ cho nhiều ứng dụng máy với máy.

Khóa cache cần phân biệt các ngữ cảnh ảnh hưởng đến token, ví dụ:

```text
Issuer / realm
+ Client ID
+ Tập scope được yêu cầu
+ Tài nguyên hoặc audience theo cơ chế tích hợp
+ Ngữ cảnh tenant nếu có ảnh hưởng đến cấp token
+ Danh tính khóa ràng buộc token nếu cơ chế đó được dùng
```

Không lấy token đã xin cho `billing-api` rồi tái sử dụng cho `inventory-api` chỉ vì cùng client hoặc cùng realm. Không dùng token quyền cao thay cho token quyền thấp như một cách tối ưu cache ngoài chính sách.

### 4.1. Chuẩn hóa tập scope để tránh cache dư thừa

Nếu hợp đồng coi scope là tập giá trị, các request:

```text
scope=billing-read billing-export
scope=billing-export billing-read
```

có thể dùng cùng một khóa cache chuẩn hóa bằng cách loại trùng và sắp xếp. Không biến đổi nội dung tên scope hoặc gộp những ngữ cảnh có ý nghĩa quyền khác nhau.

### 4.2. Bảo vệ token trong cache

Token cache là nơi chứa credential có thể dùng để truy cập API. Giới hạn quyền đọc bộ nhớ, tránh ghi token vào log và không lưu ra file chỉ để thuận tiện chẩn đoán.

Nếu cần cache phân tán, đánh giá thêm quyền truy cập, mã hóa, vòng đời, lỗi đồng bộ và ranh giới giữa các workload. Chia sẻ token giữa những thành phần không cùng ranh giới tin cậy có thể làm mất ý nghĩa phân tách danh tính máy.

Không nhất thiết phải có một token cache tập trung cho toàn bộ cụm. Mỗi tiến trình có thể giữ token riêng nếu tải và mô hình bảo mật cho phép, kết hợp jitter để phân tán thời điểm làm mới.

## 5. Single-flight: một lần làm mới cho nhiều yêu cầu cùng lúc

Khi nhiều request cùng thấy token cần làm mới, nếu mỗi request đều gọi Keycloak, số lần xin token có thể tăng đột biến. Single-flight là cơ chế để các request cùng ngữ cảnh dùng chung một lần cấp token đang diễn ra.

```mermaid
flowchart TD
    A[Nhiều request cần cùng loại token] --> B{Token còn đủ hiệu lực?}
    B -->|Có và chưa tới mốc làm mới| C[Dùng token hiện tại]
    B -->|Cần token mới| D{Đã có lần làm mới đang chạy?}
    D -->|Có| E[Chờ kết quả theo deadline]
    D -->|Chưa| F[Một bên thực hiện xin token]
    F --> G[Cập nhật cache nguyên tử]
    G --> H[Các bên dùng token mới]
```

Một thuật toán khái quát có thể là:

```text
get_token(context, minimum_remaining_time):
  đọc token hiện tại

  nếu token đủ thời gian an toàn và chưa tới renew_at:
    trả token

  tham gia hoặc tạo single-flight cho context

  bên thực hiện chính:
    xin token mới với deadline và retry có giới hạn
    kiểm tra response và thời gian sử dụng còn lại
    nếu hợp lệ:
      thay cache bằng token mới một cách nguyên tử
    nếu lỗi tạm thời:
      chỉ dùng token cũ khi vẫn đủ thời gian an toàn
      và chính sách cho phép
    nếu không còn token phù hợp:
      trả lỗi có kiểm soát

  các bên chờ:
    nhận kết quả hoặc hết deadline riêng
```

Đây là pseudocode để giải thích trách nhiệm, không phải một thư viện dùng trực tiếp.

### 5.1. Không để một request chậm giữ mọi bên vô thời hạn

Lần xin token phải có timeout và các bên chờ phải có deadline. Khóa hoặc trạng thái single-flight cần được giải phóng cả khi lỗi, hủy request hoặc response không hợp lệ.

Một bên chờ hết thời gian không nhất thiết phải hủy lần cấp token đang phục vụ các request khác. Hành vi này cần được thiết kế rõ theo mô hình đồng thời của ứng dụng.

### 5.2. Phân tán giữa các instance

Single-flight trong một tiến trình không ngăn 100 instance cùng làm mới. Jitter giúp tách thời điểm; khởi động theo giai đoạn và giới hạn retry cũng giúp giảm đợt tải.

Không tăng đồng loạt thời hạn token chỉ để che một lỗi phối hợp làm mới. Trước hết đo số lần cấp token thực tế và nguyên nhân làm mới quá thường xuyên.

## 6. Xử lý lỗi ở token endpoint

Không phải lỗi nào cũng nên retry.

| Loại lỗi | Hướng xử lý |
|---|---|
| Timeout hoặc lỗi mạng tạm thời | Retry có giới hạn, theo ngân sách thời gian và chính sách |
| HTTP 5xx có tính tạm thời | Backoff cùng jitter; không tạo vòng lặp nhanh |
| HTTP 429 | Tôn trọng tín hiệu giới hạn tốc độ và `Retry-After` khi phù hợp |
| `invalid_client` | Kiểm tra credential, phương thức client authentication và trạng thái client |
| Grant hoặc scope không được phép | Sửa cấu hình hoặc request; không retry cùng dữ liệu vô hạn |
| Response thiếu hoặc sai trường cần thiết | Không cache như thành công; cảnh báo và xử lý có kiểm soát |
| TLS hoặc hostname không hợp lệ | Từ chối; sửa cấu hình tin cậy, không tắt xác minh để tiếp tục |

Backoff phải có giới hạn tổng thời gian. Nếu job chỉ còn deadline ngắn, không tiếp tục retry vượt deadline rồi làm hàng đợi công việc tích tụ.

### 6.1. Có được tiếp tục dùng token cũ khi làm mới lỗi?

Có thể, nếu token vẫn còn đủ hiệu lực, API còn chấp nhận và chính sách hệ thống cho phép. Việc token endpoint đang lỗi không tự làm token cũ hết hạn ngay.

Tuy nhiên, không được kéo dài `safe_until` chỉ vì chưa xin được token mới. Khi đã vượt mốc an toàn, workload cần chờ có kiểm soát, hoãn tác vụ hoặc thất bại theo thiết kế.

Với lỗi cho thấy credential bị thu hồi hoặc có sự cố bảo mật, chính sách có thể yêu cầu dừng thay vì tiếp tục dùng token cũ. Cần phân biệt tình huống đó với một timeout mạng ngắn.

### 6.2. Không dùng credential dự phòng rộng quyền hơn để chữa lỗi

Nếu `report-reader` không xin token được, tự động chuyển sang một client quản trị khác có thể biến lỗi khả dụng thành vượt ranh giới quyền. Danh tính dự phòng, nếu thực sự cần, phải có mục đích, quyền và quy trình riêng đã được thiết kế.

## 7. Xử lý API trả 401 hoặc 403

Bên gọi cần hiểu hợp đồng lỗi của API, không chỉ dựa vào một mã trạng thái cho mọi tình huống.

| Phản hồi | Khả năng | Có nên tự xin token mới? |
|---|---|---|
| 401 với tín hiệu token không hợp lệ hoặc hết hạn | Token cũ, bị thu hồi hoặc không được API chấp nhận | Có thể thử làm mới một lần nếu phù hợp |
| 401 do issuer hoặc audience sai | Request dùng sai ngữ cảnh token | Sửa cấu hình; xin lại cùng loại token thường không giải quyết |
| 403 hoặc `insufficient_scope` theo hợp đồng | Danh tính không có đủ quyền | Không tạo vòng làm mới để tìm quyền |
| 429 | API giới hạn tốc độ | Áp dụng chính sách tải của API, không coi là lỗi hết hạn |
| 5xx hoặc timeout | Lỗi dịch vụ hoặc mạng | Retry theo tính chất thao tác, không mặc định token là nguyên nhân |

API cần trả thông tin đủ nhất quán, chẳng hạn `WWW-Authenticate` phù hợp khi áp dụng Bearer authentication. Dù vậy, bên gọi vẫn phải giới hạn số lần thử lại để tránh vòng lặp khi cấu hình sai.

### 7.1. Mẫu xử lý 401 có giới hạn

Một cách tiếp cận:

1. Ghi nhận token nào đã được dùng cho request thất bại qua tham chiếu nội bộ an toàn.
2. Chỉ vô hiệu hóa cache nếu mục hiện tại vẫn là token đó.
3. Tham gia single-flight để xin token mới nếu lỗi phù hợp.
4. Chỉ gửi lại request nếu thao tác có thể retry an toàn.
5. Nếu vẫn thất bại, dừng và phân loại lỗi thay vì lặp vô hạn.

Bước 2 tránh một race condition: request A nhận 401 muộn từ token cũ, trong khi request B đã cập nhật token mới. Nếu A xóa cache vô điều kiện, nó sẽ loại token mới và tạo thêm lần xin token không cần thiết.

### 7.2. Không xóa cache bằng cách log token ra rồi đối chiếu thủ công

Dùng đối tượng entry, số phiên bản cache hoặc một định danh tương quan nội bộ. Nếu dùng giá trị dẫn xuất từ token để quan sát, đánh giá độ nhạy cảm cùng nguy cơ lộ thông tin; không ghi toàn bộ token vào log.

## 8. Retry request API phải xét tính lặp an toàn

Lấy token mới và gửi lại API request là hai thao tác khác nhau. Một request ghi có thể đã được xử lý nhưng phản hồi bị mất, hoặc lỗi được phát sinh ở một thành phần phía sau theo cách bên gọi không dự đoán được.

Vì vậy, không tự động gửi lại mọi request chỉ vì đã có token mới.

| Thao tác | Điều cần quyết định |
|---|---|
| Đọc dữ liệu | Có thể retry theo hợp đồng và deadline |
| Tạo hóa đơn, thanh toán hoặc đặt hàng | Cần cơ chế chống thực hiện trùng, chẳng hạn idempotency key được API hỗ trợ |
| Upload nhiều phần | Cần biết phần nào đã được xác nhận và cách tiếp tục |
| Cập nhật có điều kiện | Cần version hoặc điều kiện cạnh tranh phù hợp |

Nếu dùng idempotency key, giữ nguyên khóa cho cùng một hành động nghiệp vụ khi gửi lại. Một access token mới không có nghĩa phải tạo một hành động nghiệp vụ mới.

### 8.1. Không yêu cầu token sống suốt mọi job một cách máy móc

Một job có thể chạy nhiều giờ nhưng chỉ dùng token khi gửi từng API request. Nó có thể lấy token mới giữa các request mà không cần một token sống nhiều giờ.

Với request dài hoặc stream, phải hiểu API kiểm tra token lúc nhận request hay còn đánh giá lại trong quá trình xử lý. Chọn `minimum_remaining_time` theo hợp đồng đó, thời gian chờ trước khi gửi và deadline liên quan; không suy đoán rằng mọi API đều hủy xử lý đúng giây token hết hạn.

## 9. Chọn thời hạn token theo rủi ro và khả năng vận hành

Token quá dài tăng cửa sổ ảnh hưởng khi bị lộ hoặc khi quyền đã thay đổi. Token quá ngắn tăng tần suất cấp token và làm hệ thống nhạy hơn với gián đoạn ở authorization server.

Cần xem xét:

- Mức nhạy cảm của API và quyền trong token.
- Thời gian phản ứng mong muốn khi cần thu hồi quyền.
- Số workload cùng tốc độ gọi API.
- Khả năng cache và làm mới token của client.
- Độ ổn định cùng năng lực token endpoint.
- Các cơ chế kiểm tra trạng thái hoặc quyền hiện hành tại resource server.

Không có một thời hạn duy nhất tối ưu cho mọi service account. Sau khi chọn, đo token cấp mỗi giây, tỷ lệ lỗi cùng cửa sổ quyền cũ có thể còn được sử dụng.

### 9.1. Hết hạn và thu hồi là hai việc khác nhau

Hết hạn là giới hạn thời gian đã có trong token hoặc cơ chế kiểm tra liên quan. Thu hồi yêu cầu token hoặc phiên không còn được chấp nhận trước thời điểm đó theo khả năng hệ thống.

Đổi secret, vô hiệu hóa client hoặc gỡ role thường tác động đến việc cấp token mới và những kiểm tra tương ứng. Một API chỉ xác minh JWT cục bộ có thể vẫn chấp nhận access token cũ còn hạn nếu không có cơ chế bổ sung.

Vì vậy, SLA thu hồi ngắn hơn thời gian sống token cần được thực hiện bằng thiết kế phù hợp tại nơi thực thi quyền, không chỉ bằng việc sửa cấu hình client rồi chờ workload tự làm mới.

## 10. Xoay credential trong lúc token cache đang hoạt động

Khi credential được thay, token đã cache và credential xin token mới có vòng đời riêng. Một workload có thể tiếp tục gọi API bằng token cũ trong khi chưa có khả năng xin token mới bằng credential mới.

Kiểm thử xoay cần xác nhận:

1. Mọi instance nhận được credential mới.
2. Client authentication bằng credential mới hoạt động.
3. Cơ chế làm mới không tiếp tục sử dụng dữ liệu credential cũ đã cache sai.
4. Credential cũ bị từ chối sau giai đoạn chuyển tiếp theo kế hoạch.
5. Token cache được xử lý phù hợp với mục tiêu thay đổi, đặc biệt khi nguyên nhân là lộ bí mật.

Nếu cơ chế xác thực hoặc ràng buộc token phụ thuộc khóa cụ thể, token cache phải phân biệt đúng ngữ cảnh khóa và bằng chứng sử dụng token. Không tái sử dụng token đã ràng buộc với một khóa mà workload không còn có thể chứng minh.

## 11. Quan sát hệ thống quản lý token

Những chỉ số hữu ích gồm:

| Nhóm | Nội dung cần theo dõi |
|---|---|
| Cấp token | Tốc độ xin token, độ trễ và lỗi theo loại |
| Cache | Tỷ lệ dùng lại token, số lần làm mới và thời gian chờ single-flight |
| Thời gian | Thời gian an toàn còn lại lúc gửi API request, sai lệch đồng hồ khi có khả năng đo |
| API | 401, 403 và số request retry sau khi làm mới |
| Ổn định | Số lần retry, token endpoint bị giới hạn tốc độ và công việc bị hoãn |
| Credential | Lỗi sau xoay, `invalid_client` và instance chưa cập nhật |

Giới hạn nhãn metric để tránh số lượng chuỗi quá lớn. Không đưa raw token, secret hoặc một giá trị riêng cho từng token vào nhãn.

Một tỷ lệ xin token cao có thể do cache key không nhất quán, không dùng single-flight, token bị xóa nhầm khi 401 hoặc mỗi API request đều tạo client quản lý token mới. Đừng chỉ tăng năng lực Keycloak trước khi hiểu nguyên nhân.

## 12. Ma trận kiểm thử thời gian và cạnh tranh

| Tình huống | Điều cần chứng minh |
|---|---|
| Token mới nhận | Được cache đúng ngữ cảnh và sử dụng trước mốc an toàn |
| Gần `renew_at` | Một lần làm mới phục vụ các request cùng ngữ cảnh |
| Token endpoint chậm | Có timeout; các bên chờ không treo vô hạn |
| Làm mới lỗi nhưng token cũ còn an toàn | Hành vi đúng chính sách đã chọn |
| Vượt `safe_until` và không có token mới | Không tiếp tục dùng token cũ |
| Nhiều instance cùng khởi động | Không tạo đợt xin token vượt khả năng đã thiết kế |
| Hai token theo hai tập scope khác nhau | Không dùng nhầm token giữa các quyền |
| 401 muộn từ token cũ | Không xóa token mới vừa cập nhật |
| 403 do thiếu quyền | Không tạo vòng xin token hoặc retry vô hạn |
| Response thiếu `expires_in` theo hợp đồng cần trường này | Không cache vô thời hạn |
| Đồng hồ giờ thực bị điều chỉnh | Lịch cục bộ không sai do dùng sai loại đồng hồ |
| Credential vừa được xoay | Token mới xin được bằng credential đúng |
| Request ghi được gửi lại | Không tạo hiệu ứng nghiệp vụ trùng ngoài hợp đồng |

Các phép thử thời gian có thể dùng đồng hồ kiểm soát được trong môi trường kiểm thử để kiểm tra mốc sát hạn mà không phải chờ lâu. Không sửa đồng hồ máy dùng chung hoặc môi trường sản xuất chỉ để làm token hết hạn nhanh.

Cần chạy thêm một phép thử tích hợp thực với Keycloak và API để xác nhận thư viện, response, clock skew cùng cấu hình triển khai có hành vi như mô hình.

## 13. Tình huống thực tế

Một hệ thống có 80 instance xử lý dữ liệu, mỗi instance xin token mới cho từng API request. Khi lưu lượng tăng, token endpoint trở thành điểm nghẽn. Nhóm thêm cache nhưng mọi instance lại làm mới cùng thời điểm, khiến tải xuất hiện thành từng đợt.

Họ chuyển sang cache theo issuer, client và tập scope, dùng mốc monotonic với khoảng dự phòng. Mỗi tiến trình áp dụng single-flight; thời điểm làm mới được phân tán bằng jitter.

Trong kiểm thử, một request nhận 401 muộn từ token cũ sau khi cache đã có token mới. Nhóm sửa logic vô hiệu hóa thành chỉ loại entry còn khớp với token đã thất bại, tránh xóa nhầm token mới.

Họ cũng tách xử lý 403 khỏi lỗi hết hạn. Với thao tác ghi, request chỉ được gửi lại khi API có cơ chế chống thực hiện trùng đã kiểm chứng. Khi Keycloak gián đoạn ngắn, token còn an toàn vẫn được dùng theo chính sách; khi hết thời gian an toàn, công việc được hoãn có kiểm soát thay vì tiếp tục dùng token quá hạn.

Kết quả là token vẫn ngắn hạn nhưng việc sử dụng ổn định hơn, tải cấp token giảm và các tình huống lỗi có giới hạn rõ ràng.

## 14. Tiêu chí hoàn thành

Một cơ chế quản lý token ngắn hạn sẵn sàng vận hành cần có:

- Nguồn thời gian hiệu lực được xử lý đúng theo token response và hợp đồng.
- Phân biệt mốc bắt đầu làm mới với mốc ngừng dùng token cũ.
- Cache key phản ánh đúng issuer, client, scope và ngữ cảnh tài nguyên liên quan.
- Single-flight, jitter, timeout và retry có giới hạn.
- Xử lý 401 khác với thiếu quyền hoặc lỗi dịch vụ.
- Vô hiệu hóa cache an toàn khi có cập nhật đồng thời.
- Retry thao tác ghi tuân thủ cơ chế chống thực hiện trùng của API.
- Chính sách rõ khi token endpoint không sẵn sàng và token cũ đã hết thời gian an toàn.
- Kiểm thử xoay credential, sai lệch thời gian và cửa sổ thu hồi quyền.
- Quan sát được kết quả mà không ghi lộ credential hoặc token.

Quản lý thời hạn tốt giúp workload sử dụng đúng quyền trong đúng thời gian mà không biến mỗi API request thành một lần phụ thuộc trực tiếp vào Keycloak. Độ an toàn đến từ cả thời hạn ngắn lẫn cách cấp, giữ, làm mới và ngừng sử dụng token.