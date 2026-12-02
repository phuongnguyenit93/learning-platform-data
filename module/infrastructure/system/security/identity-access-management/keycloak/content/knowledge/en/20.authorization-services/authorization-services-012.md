# Quản lý cache cùng độ mới của quyết định phân quyền

Cache giúp giảm độ trễ và tải cho hệ thống phân quyền, nhưng cũng giữ lại kết quả của một thời điểm trước đó. Khi role bị thu hồi, owner thay đổi hoặc policy được siết lại, một quyết định đã cache có thể tiếp tục cho phép thao tác nếu hệ thống chưa thiết kế giới hạn sử dụng và cơ chế cập nhật phù hợp.

Trong Keycloak Authorization Services, cần xem cả quyền được mang trong token, việc đánh giá tại Keycloak và cách ứng dụng thực thi kết quả. Xóa một cache ở một lớp không tự làm mới mọi lớp còn lại.

Bài học dùng ví dụ `invoice-api`: người dùng được xem hoặc duyệt hóa đơn theo quyền hiện có. Nội dung tập trung vào kiến trúc bảo mật và vận hành chung, không phụ thuộc Java hay Spring.

## 1. Token hợp lệ và quyết định mới là hai thuộc tính khác nhau

Giả sử lúc 09:00, một người được cấp quyền `approve` trên hóa đơn `1042`. Lúc 09:01, quyền duyệt bị thu hồi. Nếu người đó tiếp tục sử dụng token đã có hoặc API tiếp tục dùng một kết quả cho phép trong cache, request lúc 09:02 có thể vẫn được xử lý theo trạng thái cũ.

Cần phân biệt:

- **Tính hợp lệ của token:** token có nguồn phát hành đúng, được bảo vệ đúng, có audience phù hợp và còn đáp ứng các điều kiện kiểm tra hay không.
- **Độ mới của dữ liệu đầu vào:** role, tenant, owner, trạng thái tài nguyên hoặc ngữ cảnh có phản ánh thay đổi gần đây không.
- **Độ mới của quyết định:** kết quả phân quyền được đánh giá từ lúc nào và đã có thay đổi nào khiến kết quả không còn dùng được.

Một token có chữ ký hợp lệ không chứng minh các role hoặc permission bên trong vẫn giống trạng thái quản trị hiện tại. Một lời gọi trực tuyến tới PDP cũng chưa bảo đảm quyết định dùng dữ liệu mới nếu policy đang đánh giá những claim cũ từ token hoặc nguồn thuộc tính chưa được cập nhật.

Không dùng từ “real time” như một bảo đảm chung. Hãy mô tả cụ thể khoảng trễ được chấp nhận và những đường cập nhật đã được kiểm chứng.

## 2. Nhận diện các lớp giữ trạng thái

| Lớp | Thông tin được giữ | Khi thay đổi có thể chưa được thấy |
|---|---|---|
| Access token hoặc RPT ở client | Claim và permission đã cấp | Policy, role hoặc quyền mới không tự viết lại token đang có |
| Cache kết quả introspection | Trạng thái và metadata token nhận ở lần hỏi trước | Kết quả có thể cũ trước lần introspection tiếp theo |
| Cache quyết định tại PEP | Cho phép/từ chối cho một câu hỏi quyền | Thay đổi policy hoặc ngữ cảnh chưa làm mất entry |
| Cache metadata tài nguyên | Mapping URI/ID, scope, owner hoặc thuộc tính theo thiết kế | PEP có thể hỏi sai resource hoặc dùng owner cũ |
| Cache dữ liệu đầu vào policy | Thuộc tính danh tính, quan hệ, dữ liệu nghiệp vụ | PDP đánh giá lại nhưng vẫn dựa trên dữ liệu cũ |
| Cache nội bộ Keycloak | Dữ liệu phục vụ hoạt động của cụm theo cấu hình | Phải xem cơ chế đồng bộ và invalidation của phiên bản triển khai |
| Cache khóa xác minh token | Khóa công khai và metadata xác minh | Đây là vấn đề xác minh chữ ký, không phải cache quyết định quyền |

Các lớp trên không đồng nghĩa cùng một cấu hình TTL. Một cache đường dẫn trong thư viện tích hợp có thể chỉ lưu thông tin resource mapping; không nên gọi nó là cache quyết định nếu nó không lưu kết quả cho phép/từ chối.

Keycloak có các cache nội bộ và cơ chế invalidation phục vụ cụm. Chúng không tự quản lý cache quyết định do gateway hoặc API của ứng dụng tạo ra. Cấu hình cụ thể phải theo [hướng dẫn cache của Keycloak](https://www.keycloak.org/server/caching) và đúng phiên bản đang vận hành.

Không giả định mọi cách tích hợp Authorization Services đều cung cấp sẵn cùng một cache, cùng key và cùng mặc định. Những ví dụ TTL hoặc schema trong bài là thiết kế ứng dụng minh họa, không phải tên option mặc định của Keycloak.

## 3. RPT lưu kết quả cấp quyền tại một thời điểm

Keycloak có thể cấp **Requesting Party Token — RPT**, token mang các permission được cấp. Resource server có thể xác minh JWT và kiểm tra quyền trong token mà không gọi lại máy chủ định danh cho từng request. Cần xác minh token đầy đủ, không chỉ giải mã payload. [Tài liệu RPT của Keycloak](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_service_rpt) mô tả khả năng này.

Ví dụ phần quyền trong token:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "resource-id-of-invoice-1042",
        "scopes": ["view", "approve"]
      }
    ]
  }
}
```

Đây là phần payload minh họa. Quyền trong đó không tự thay đổi khi người quản trị sửa permission trên máy chủ. Nếu API đang chấp nhận token theo xác minh cục bộ, thời gian token còn có thể được dùng là một phần của cửa sổ ảnh hưởng cần quản lý.

### 3.1. Introspection không đồng nghĩa đánh giá lại mọi policy

Introspection giúp hỏi trạng thái và metadata của token theo hợp đồng máy chủ. Nó không nên được mặc định hiểu là chạy lại mọi policy Authorization Services cho mọi resource dựa trên toàn bộ dữ liệu nghiệp vụ hiện tại.

Nếu cần một quyết định mới cho `invoice-1042#approve`, phải xác định rõ cơ chế đánh giá quyền và dữ liệu đầu vào được dùng. `active=true` của một token không tự trả lời mọi câu hỏi phân quyền đối tượng.

Nếu cache kết quả introspection, resource server lại tạo thêm khoảng trễ trước khi biết trạng thái thay đổi. RFC 7662 nêu sự đánh đổi giữa cache, hiệu năng và độ mới; khi phản hồi có `exp`, kết quả không được cache vượt quá thời điểm đó. Xem [RFC 7662, Security Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4).

### 3.2. Cấp token mới cũng cần đúng dữ liệu đầu vào

Lấy lại token hoặc xin lại quyền là cơ hội đánh giá mới, nhưng không tự bảo đảm mọi nguồn dữ liệu đã cập nhật. Nếu nguồn thuộc tính hoặc pipeline đồng bộ còn chậm, quyết định mới vẫn có thể dựa trên trạng thái cũ.

Vì vậy cần điều tra cả thời điểm thay đổi tại nguồn, thời điểm Keycloak nhìn thấy thay đổi, thời điểm đánh giá và thời điểm PEP thực thi.

## 4. Đặt yêu cầu về độ mới trước khi chọn TTL

Yêu cầu hữu ích là: “Sau khi thu hồi quyền, mọi request duyệt mới phải bị chặn trong tối đa bao lâu?” Câu trả lời cần gắn với loại thao tác và mức ảnh hưởng.

| Loại thao tác minh họa | Cách suy nghĩ về độ mới |
|---|---|
| Xem tài liệu ít nhạy cảm | Có thể chấp nhận một khoảng trễ được thống nhất |
| Xem hồ sơ nhạy cảm | Cần giới hạn chặt hơn về token, quyết định và dữ liệu nguồn |
| Duyệt khoản chi lớn | Có thể yêu cầu đánh giá mới hoặc kiểm tra trạng thái hiện hành bổ sung |
| Khóa khẩn cấp một danh tính | Cần biết cơ chế nào thật sự chặn được trên mọi đường thực thi |

Không có một TTL an toàn cho mọi tài nguyên. TTL 30 giây trong ví dụ học tập là một giá trị giả định, không phải khuyến nghị mặc định cho production.

Một thiết kế cần ghi rõ:

```text
Loại thao tác: duyệt hóa đơn
Độ trễ thu hồi chấp nhận: theo yêu cầu nghiệp vụ đã thống nhất
Nguồn quyền: policy Keycloak + dữ liệu đầu vào đã xác định
Điểm thực thi: invoice-api trên mọi replica
Lớp cache: token, metadata, quyết định
Cơ chế cập nhật: TTL, invalidation hoặc kiểm tra bổ sung
Giới hạn khi mất kết nối: được mô tả và kiểm chứng
```

Nếu phải chặn gần như ngay lập tức, chỉ giảm TTL của một cache trong khi token cũ vẫn được chấp nhận lâu hơn thường chưa giải quyết được yêu cầu.

## 5. Thiết kế cache key đúng với câu hỏi phân quyền

Một quyết định thường phụ thuộc vào nhiều hơn subject. Cache theo `userId` có thể tái sử dụng nhầm quyền của một hóa đơn cho hóa đơn khác hoặc nhầm quyền xem thành quyền duyệt.

Một cache key khái niệm có thể gồm:

```text
issuer
+ subject
+ resource-server
+ resource-id
+ normalized-required-scopes
+ tenant-context
+ authentication-or-token-context
+ relevant-resource/context-version
+ policy-generation-if-managed
```

Chỉ đưa vào key những giá trị có ý nghĩa đã xác định; đồng thời phải bao phủ mọi yếu tố có thể làm thay đổi kết quả.

### 5.1. Những chiều dễ bị thiếu

- **Issuer hoặc realm:** cùng giá trị subject ở hai không gian danh tính không được mặc định là cùng người.
- **Resource:** có quyền trên hóa đơn `1042` không đồng nghĩa có quyền trên `2048`.
- **Scope:** `view` khác `approve`; tập quyền bắt buộc của một thao tác cũng cần được biểu diễn chính xác.
- **Tenant:** không lấy tenant header chưa xác minh làm căn cứ cô lập.
- **Ngữ cảnh token:** cùng subject có thể xuất hiện trong các token có client, quyền, mức xác thực hoặc bối cảnh ủy quyền khác nhau.
- **Phiên bản dữ liệu liên quan:** owner, số tiền, trạng thái tài nguyên hoặc quan hệ nghiệp vụ có thể thay đổi.

Nếu policy phụ thuộc thiết bị, địa chỉ nguồn, thời gian hoặc thuộc tính rủi ro, cache key và thời hạn cũng cần phản ánh những yếu tố đó. Nếu không thể biểu diễn an toàn, hãy giảm phạm vi cache hoặc không cache kết quả cho trường hợp này.

### 5.2. Chuẩn hóa có kiểm soát

Chuẩn hóa tập scope bằng quy tắc rõ ràng, chẳng hạn loại trùng và sắp xếp trước khi tạo key. Không để hai thứ tự của cùng một tập tạo hai entry không cần thiết, nhưng cũng không gom những tập quyền khác nhau thành một key chung.

Resource nên là định danh đã được máy chủ giải từ route và đối tượng thực tế. Dùng nguyên URL do caller cung cấp có thể bị ảnh hưởng bởi alias, URL encoding hoặc tham số không liên quan. Ngược lại, bỏ quá nhiều thông tin khi chuẩn hóa có thể ghép nhầm hai tài nguyên.

Không dùng raw bearer token làm dữ liệu log hoặc key hiển thị. Nếu cần phân biệt ngữ cảnh theo từng token, có thể dùng định danh hoặc fingerprint được thiết kế phù hợp, rồi quản lý quyền truy cập và thời gian lưu của chính dữ liệu đó.

## 6. Entry cache phải có hạn sử dụng tuyệt đối

Một entry tối thiểu cần biết nó trả lời câu hỏi nào, kết quả là gì, lúc nào được đánh giá và đến khi nào còn được dùng.

Ví dụ schema do ứng dụng thiết kế:

```json
{
  "resource_id": "resource-id-of-invoice-1042",
  "required_scopes": ["approve"],
  "decision": "allow",
  "evaluated_at": "2026-11-30T09:00:00Z",
  "usable_until": "2026-11-30T09:00:20Z",
  "context_version": "invoice-version-18",
  "policy_generation": "deployment-42"
}
```

Các trường `context_version` hoặc `policy_generation` là ví dụ tích hợp do hệ thống quản lý. Không giả định mọi phản hồi Keycloak đều có sẵn một policy version hoặc một trường thời hạn quyết định như trên.

### 6.1. Giới hạn TTL bằng những bằng chứng còn hiệu lực

Có thể tính một mốc dùng lại theo nguyên tắc:

```text
usable_until = min(
    evaluated_at + configured_decision_ttl,
    supporting_token_expiry,
    trusted_context_valid_until,
    known_policy_time_boundary
)
```

Chỉ dùng các mốc thực sự xác định được. Nếu policy phụ thuộc một điều kiện thời gian mà PEP không biết khi nào đổi, không được tự điền một mốc xa trong tương lai để tăng cache hit.

Token vẫn phải được kiểm tra theo hợp đồng bảo mật ở request hiện tại. Một quyết định còn trong TTL không cho phép bỏ qua token hết hạn hoặc không hợp lệ. Ngữ nghĩa `exp` của JWT được quy định trong [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4); đồng hồ và khoảng dung sai có kiểm soát cần được xử lý nhất quán.

Ví dụ, TTL cấu hình là 60 giây nhưng token chỉ còn 12 giây trước mốc hết hiệu lực áp dụng. Cache không được biến 12 giây đó thành 60 giây sử dụng quyền.

### 6.2. Cache hit không phải lần đánh giá mới

Không kéo dài thời hạn của một kết quả cho phép chỉ vì nó đang được sử dụng thường xuyên. Với sliding expiration, một người liên tục gọi API có thể giữ một kết quả cũ lâu hơn dự định nếu không có giới hạn tuyệt đối.

Có thể dùng cơ chế đẩy entry ít dùng ra khỏi bộ nhớ, nhưng phải tách quản lý dung lượng khỏi thời hạn an toàn. Eviction vì thiếu bộ nhớ làm giảm hit rate; nó không thay thế một chính sách freshness.

### 6.3. Cache kết quả từ chối khác với cache lỗi

Kết quả từ chối có thể được cache theo chính sách riêng để giảm lặp lại đánh giá. Tuy nhiên nó cũng có thể làm người dùng vừa được cấp quyền tiếp tục bị từ chối đến khi entry hết hạn hoặc bị invalidation.

Không biến timeout, lỗi TLS, lỗi parse hoặc HTTP lỗi của phụ thuộc thành một kết quả policy `deny` bền vững. Các lỗi này cần được phân loại riêng. Request có thể phải dừng an toàn, nhưng chẩn đoán vận hành phải biết đó là lỗi phụ thuộc thay vì chủ thể thực sự không đủ quyền.

## 7. Invalidation phải bao phủ mọi nơi thực thi

TTL tạo giới hạn thời gian sử dụng; invalidation giúp phản ứng sớm hơn với thay đổi đã biết. Hai cơ chế thường bổ sung cho nhau.

Các thay đổi có thể cần làm mất entry liên quan:

| Thay đổi | Entry có thể bị ảnh hưởng |
|---|---|
| Thu hồi role hoặc membership | Quyết định dùng role hoặc membership của chủ thể |
| Sửa policy hoặc permission | Quyết định trong phạm vi policy/permission đó |
| Đổi owner hoặc tenant của tài nguyên | Quyết định trên tài nguyên hoặc quan hệ liên quan |
| Thêm scope nhạy cảm hoặc đổi mapping route | Entry theo scope, resource hoặc cách ánh xạ request |
| Khóa danh tính hoặc thay đổi trạng thái token | Entry dựa trên danh tính/token đó theo cơ chế áp dụng |

Nếu có 20 replica API với cache cục bộ, xóa cache ở một replica không bảo đảm 19 replica còn lại đã cập nhật. Cần cơ chế phân phối invalidation, thời hạn dự phòng và quan sát replica bị chậm hoặc mất kết nối.

Một event bus trong thiết kế ứng dụng có thể phát thông báo thay đổi, nhưng phải biết event đến từ đâu, có bao phủ mọi đường sửa cấu hình hay không và độ trễ là bao nhiêu. Không mặc định Keycloak tự gửi sự kiện invalidation đúng schema đến mọi cache PEP tự xây.

### 7.1. Cache được xóa rồi quyết định cũ quay lại

Một cuộc đua thường gặp:

```text
T1: Request A bắt đầu đánh giá theo trạng thái cũ.
T2: Policy thay đổi; hệ thống xóa cache.
T3: Request A hoàn thành muộn và ghi lại kết quả cũ vào cache.
T4: Request B dùng entry vừa được ghi lại.
```

Chỉ gọi lệnh xóa cache ở T2 chưa xử lý được cuộc đua này. Có thể cần generation/epoch, phiên bản snapshot hoặc cơ chế phối hợp tương đương để không ghi lại một kết quả đã bị vượt qua bởi thay đổi.

Một kiểm tra generation trước và sau lời gọi có thể chặn một số trường hợp kết quả đang bay quay lại sau invalidation. Tuy nhiên generation do ứng dụng tự đặt không tự chứng minh Keycloak hoặc nguồn thuộc tính đã đọc đúng phiên bản mới. Muốn dùng nó như bảo đảm mạnh, quy trình cập nhật và đánh giá phải có hợp đồng nhất quán tương ứng.

### 7.2. Invalidation là tối ưu nếu không có bảo đảm giao nhận

Nếu thông báo có thể trễ hoặc mất, TTL vẫn phải đáp ứng mức rủi ro khi không nhận được thông báo. Không cấu hình TTL vô hạn rồi dựa vào một kênh invalidation chưa có cơ chế phục hồi để tuyên bố quyền luôn mới.

Khi replica khởi động lại hoặc kết nối lại sau gián đoạn, nó cần tránh tiếp tục dùng snapshot cũ không rõ nguồn gốc. Có thể xóa cache, đồng bộ generation hoặc thực hiện đối soát theo thiết kế.

## 8. Phân tích cửa sổ quyền cũ bằng dòng thời gian

### 8.1. Cache quyết định ngắn vẫn có thể dùng token cũ

Giả sử các giá trị sau chỉ dùng để minh họa:

| Thời điểm | Sự kiện |
|---|---|
| 09:00:00 | Token chứa role duyệt được cấp, hết hạn lúc 09:05:00 |
| 09:01:00 | Role duyệt bị thu hồi tại nguồn quản trị |
| 09:01:20 | PEP hỏi PDP; policy trong trường hợp này dựa vào role còn trong token |
| 09:01:20–09:01:40 | PEP cache kết quả cho phép trong 20 giây |
| 09:01:41 | Cache hết hạn, nhưng một lần đánh giá mới vẫn dùng token cũ nếu dữ liệu đầu vào không đổi |

TTL 20 giây không tự tạo ra bảo đảm thu hồi trong 20 giây. Mỗi lần đánh giá mới có thể tái tạo một quyết định cho phép từ dữ liệu cũ. Muốn thu hẹp cửa sổ này, phải thay đổi cách kiểm tra hoặc cách làm mới bằng chứng, không chỉ giảm TTL quyết định.

### 8.2. Nhiều lớp trễ có thể nối tiếp nhau

Giả sử nguồn thuộc tính còn cũ tối đa 40 giây và ngay cuối khoảng đó có một quyết định được cấp rồi cache thêm 15 giây. Nếu không có giới hạn khác, cửa sổ quyền cũ có thể dài hơn riêng từng TTL.

Ngược lại, không cộng máy móc mọi TTL. Nếu cache bị chặn bởi token expiry sớm hơn, mốc hết token có thể giới hạn thời gian dùng lại. Nếu một lớp được invalidation hiệu quả, nó có thể không góp toàn bộ thời hạn cấu hình vào một trường hợp cụ thể.

Cách phân tích đúng là dựng đường đi của dữ liệu và quyết định: thay đổi xảy ra lúc nào, mỗi lớp biết thay đổi lúc nào, và lớp nào còn có thể tạo hoặc dùng kết quả cũ. Phân biệt giới hạn được chứng minh với độ trễ chỉ quan sát trong một lần thử.

## 9. Độ mới không giải quyết toàn bộ tính nhất quán nghiệp vụ

Ngay cả khi hỏi PDP cho từng request, khoảng thời gian giữa kiểm tra quyền và cập nhật dữ liệu vẫn có thể tạo vấn đề.

Ví dụ PEP kiểm tra quyền duyệt hóa đơn phiên bản 18, nhưng trước khi cập nhật, một tiến trình khác đổi owner hoặc số tiền và tạo phiên bản 19. Quyết định cho snapshot cũ có thể không phù hợp với đối tượng mới.

Resource server cần cơ chế nghiệp vụ như cập nhật có điều kiện theo version, transaction hoặc kiểm tra lại những bất biến quan trọng. Cache key có `context_version` chỉ hữu ích khi phiên bản đó được đối chiếu với đối tượng thực sự bị tác động; ghi version vào log mà không kiểm tra khi commit không tạo ra bảo đảm.

Các luồng kéo dài như batch job, tải dữ liệu qua nhiều trang hoặc kết nối streaming cũng cần xác định thời điểm đánh giá lại. Quyền được kiểm tra khi mở luồng không tự là quyền vô thời hạn cho mọi hành động phát sinh sau đó.

## 10. Xử lý khi Keycloak hoặc đường cập nhật gặp sự cố

Cache thường được dùng để cải thiện khả năng phục vụ khi phụ thuộc chậm. Tuy nhiên cần quyết định trước điều gì được chấp nhận khi không thể có kết quả mới.

Với một kết quả cho phép còn trong thời hạn sử dụng đã được thiết kế, PEP có thể tiếp tục dùng nếu các điều kiện kiểm tra hiện tại vẫn đạt. Khi entry đã hết hạn hoặc không còn chứng minh được ngữ cảnh phù hợp, tự kéo dài nó là thay đổi chính sách bảo mật.

Không dùng `stale-while-revalidate` một cách mặc định cho thao tác nhạy cảm. Kỹ thuật cho phép dữ liệu cũ trong lúc làm mới nền có thể hữu ích cho nội dung thông thường, nhưng với quyền truy cập nó có thể tiếp tục cho phép sau thời hạn dự kiến.

Một mô hình rõ ràng cần xác định:

- Loại thao tác nào có thể dùng cache và mức cũ tối đa.
- Khi nào phải đánh giá mới, không được dùng entry cũ.
- Khi không xác định được quyền thì thao tác có dừng hay không và trả lỗi gì.
- Cách tránh retry dồn dập làm Keycloak quá tải.

Có thể dùng single-flight để nhiều request cùng key chờ một lần đánh giá, giới hạn concurrency và backoff cho lỗi kỹ thuật. Nếu thêm jitter vào TTL để tránh hết hạn đồng loạt, không được vượt quá các mốc hiệu lực an toàn đã tính.

Một lỗi phụ thuộc có thể được trả như lỗi dịch vụ phù hợp, thay vì khẳng định người dùng không đủ quyền. Dù vậy, tác động được bảo vệ không được thực hiện khi không có bằng chứng cho phép còn dùng được theo chính sách.

## 11. Quan sát cache theo cả hiệu năng và bảo mật

Cache hit rate cao chưa chứng minh thiết kế tốt. Nó có thể đạt được bằng cách giữ quyết định quá lâu hoặc ghép quá nhiều ngữ cảnh vào một key.

Các chỉ số và dữ liệu nên quan sát:

| Nhóm | Dữ liệu hữu ích |
|---|---|
| Hiệu năng | Hit/miss, số lần gọi PDP, latency, timeout, concurrency |
| Độ mới | Tuổi của quyết định khi dùng, thời gian invalidation, thời điểm thay đổi quyền |
| Tính đúng | Resource/scope thực sự kiểm tra, nguồn token hay quyết định trực tuyến, context version nếu có |
| Sức khỏe cập nhật | Replica chưa nhận thay đổi, lỗi consumer, event trễ, số lần bỏ kết quả đang bay |
| Kết quả nghiệp vụ | Cho phép/từ chối tại PEP và hành động thực tế có hoàn tất hay không |

Không đưa subject, token ID hoặc resource ID có số lượng lớn vào nhãn metrics một cách tùy ý. Có thể lưu chúng trong log/trace phù hợp với phân quyền và chính sách dữ liệu; dùng metrics tổng hợp cho quan sát xu hướng.

Không ghi bearer token hoặc toàn bộ claim nhạy cảm để tìm cache miss. Nếu cần liên kết token, dùng cách định danh phù hợp và giới hạn truy cập. Các trường policy generation hoặc decision ID chỉ được ghi như thông tin thực nếu hệ thống thật sự quản lý hoặc nhận được chúng.

## 12. Kế hoạch kiểm chứng freshness khi triển khai

Để đánh giá một tích hợp, cần quan sát cả token cũ, token mới, cache nóng và cache lạnh. Một vài trường hợp quan trọng:

1. Cấp quyền, làm nóng cache rồi thu hồi quyền; thử trên từng replica và các route tương đương.
2. Giữ token cũ sau khi đổi role; so sánh với token được cấp mới theo quy trình phù hợp.
3. Đổi scope từ `view` sang `approve` hoặc đổi resource trong request để phát hiện key thiếu chiều.
4. Đổi tenant, owner hoặc version tài nguyên và kiểm tra quyết định cũ không bị dùng sai phạm vi.
5. Cho quyết định đang đánh giá hoàn thành sau một sự kiện invalidation để kiểm tra cuộc đua ghi lại.
6. Làm trễ hoặc ngắt kênh invalidation; kiểm tra TTL dự phòng và cách replica phục hồi.
7. Để token hết hạn khi cache quyết định vẫn còn dữ liệu; bảo đảm request không vượt qua bằng entry đó.
8. Giả lập timeout PDP; phân biệt lỗi phụ thuộc với kết quả policy từ chối và kiểm tra hành vi không kéo dài quyền ngoài hợp đồng.

Đo thời điểm thay đổi được chấp nhận tại nguồn, thời điểm từng PEP bắt đầu chặn và lần cuối còn thấy kết quả cũ. Báo cáo cần nêu đường xử lý, phiên bản, cấu hình và điều kiện thử. Một kết quả thử tốt không tự trở thành bảo đảm cho mọi topology nếu chưa phân tích các lớp trễ còn lại.

Đây là kế hoạch kiểm chứng cho triển khai thực tế, không phải yêu cầu viết các test chỉ lặp lại logic cache trong một hàm.

## 13. Nguyên tắc thiết kế cần giữ

Cache phân quyền chỉ được dùng lại khi câu hỏi, ngữ cảnh và bằng chứng vẫn phù hợp. TTL phải giới hạn thời gian chấp nhận kết quả cũ; invalidation phải có phạm vi, độ trễ và cơ chế phục hồi rõ ràng; token phải được kiểm tra độc lập với việc cache còn entry.

Với Keycloak, cần đánh giá cả quyền đã cấp trong token, dữ liệu dùng khi policy chạy và cache ở nơi thực thi. Khi mô tả được toàn bộ đường đi này, đội vận hành mới có thể đưa ra một cam kết có cơ sở về độ mới của quyết định và thời gian thu hồi quyền.