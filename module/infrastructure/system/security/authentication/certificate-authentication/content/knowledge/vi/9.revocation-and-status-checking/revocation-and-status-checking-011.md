# OCSP stapling và giới hạn hỗ trợ trong từng vai trò giao thức TLS

OCSP (Online Certificate Status Protocol) cho phép bên xác minh hỏi trạng thái thu hồi của một chứng chỉ. Nếu mỗi client phải kết nối đến OCSP responder trong lúc bắt tay TLS, việc xác minh có thể tăng độ trễ, làm lộ thông tin về chứng chỉ mà client quan tâm và phụ thuộc vào khả năng truy cập responder. **OCSP stapling** giải quyết một phần vấn đề bằng cách để máy chủ lấy trước phản hồi OCSP đã ký, sau đó gửi kèm phản hồi đó trong quá trình bắt tay TLS.

Tuy nhiên, stapling không có nghĩa mọi chứng chỉ trong chuỗi đều được kiểm tra, không tự thay thế xác thực đường dẫn và cũng không hoạt động đối xứng giữa TLS client và TLS server trong mọi vai trò. Phạm vi hỗ trợ phụ thuộc phiên bản TLS, extension được thương lượng, loại chứng chỉ và implementation của hai đầu kết nối.

Bài học này giải thích luồng OCSP stapling, trách nhiệm của từng vai trò TLS, khác biệt giữa TLS 1.2 và TLS 1.3, cách xác minh phản hồi, các giới hạn trong xác thực client certificate và các tình huống kiểm thử. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. OCSP và trạng thái chứng chỉ

OCSP cung cấp thông tin trạng thái cho một chứng chỉ cụ thể. Bên hỏi (OCSP client hoặc requester) gửi yêu cầu đến responder; responder trả lời bằng một phản hồi được ký theo quy tắc OCSP.

Các trạng thái cơ bản:

| Trạng thái | Ý nghĩa | Cách hiểu khi xác minh |
|---|---|---|
| `good` | Responder không báo chứng chỉ bị thu hồi trong phạm vi dữ liệu của nó | Chỉ là kết quả trạng thái OCSP; vẫn phải xác minh đường dẫn, định danh, mục đích và chính sách |
| `revoked` | Chứng chỉ đã bị thu hồi | Từ chối chứng chỉ theo chính sách áp dụng |
| `unknown` | Responder không thể xác định trạng thái cho chứng chỉ đó | Không được coi là `good`; xử lý theo chính sách, thường yêu cầu nguồn trạng thái khác hoặc từ chối |

Trạng thái `good` không phải bằng chứng độc lập rằng chứng chỉ đã được cấp hợp lệ hoặc mọi thuộc tính của nó đều đúng. Nó chỉ phản ánh thông tin trạng thái mà responder cung cấp. Bên xác minh vẫn phải kiểm tra chữ ký chứng chỉ, chuỗi đến trust anchor, thời hạn, SAN, Key Usage, Extended Key Usage và các điều kiện khác.

OCSP response thường chứa một CertID xác định chứng chỉ được hỏi, gồm thông tin băm về issuer và serial number. Responder trả trạng thái tương ứng với CertID đó. Việc khớp serial mà bỏ qua issuer là không đủ vì serial number chỉ cần duy nhất trong phạm vi CA phát hành, không nhất thiết duy nhất trên toàn hệ thống.

## 2. OCSP stapling hoạt động như thế nào?

Trong mô hình thông thường, máy chủ có chứng chỉ cần cung cấp trạng thái thu hồi cho client. Máy chủ liên hệ OCSP responder trước hoặc định kỳ, lưu phản hồi đã ký trong cache và gửi phản hồi đó trong TLS handshake khi client yêu cầu.

Luồng tổng quát:

```mermaid
sequenceDiagram
    participant S as TLS Server
    participant O as OCSP Responder
    participant C as TLS Client

    S->>O: Yêu cầu trạng thái chứng chỉ máy chủ
    O-->>S: OCSP response đã ký
    S->>S: Kiểm tra và cache response
    C->>S: ClientHello + status_request
    S-->>C: Certificate + OCSP response stapled
    C->>C: Xác minh response và chứng chỉ
    C-->>S: Tiếp tục handshake hoặc từ chối
```

Trong luồng này:

1. Máy chủ lấy phản hồi từ responder cho chứng chỉ của chính nó.
2. Máy chủ kiểm tra phản hồi và chỉ giữ dữ liệu còn phù hợp.
3. Client thông báo trong ClientHello rằng nó hỗ trợ hoặc yêu cầu trạng thái chứng chỉ theo cơ chế stapling.
4. Máy chủ gửi phản hồi OCSP kèm thông điệp chứng chỉ theo cấu trúc của phiên bản TLS.
5. Client xác minh phản hồi, sau đó quyết định tiếp tục hay dừng handshake.

Stapling chuyển việc truy vấn responder từ thời điểm mỗi client kết nối sang phía máy chủ và thời điểm chuẩn bị trước. Client không cần gửi một yêu cầu OCSP riêng cho mỗi kết nối nếu nhận được staple hợp lệ.

### Lợi ích

- Giảm độ trễ so với truy vấn OCSP riêng trong mỗi lần kết nối.
- Giảm số lượng truy vấn trực tiếp từ client đến responder.
- Hạn chế việc responder quan sát được từng client đang kiểm tra chứng chỉ nào.
- Giảm phụ thuộc của client vào khả năng truy cập mạng đến responder trong lúc handshake.
- Cho phép máy chủ chủ động làm mới phản hồi và giám sát trạng thái trước khi phục vụ kết nối.

### Giới hạn

- Máy chủ phải lấy và làm mới response đúng hạn.
- Client phải hỗ trợ, yêu cầu và xác minh stapling.
- Response có thời hạn; dữ liệu đã hết hạn không trở nên hợp lệ chỉ vì máy chủ vẫn gửi.
- Stapling thường tập trung vào chứng chỉ máy chủ; không phải cơ chế xác minh hai chiều cho mọi chứng chỉ client.
- Một response hợp lệ không thay thế path validation hoặc kiểm tra định danh.
- Phiên TLS được resume có thể không gửi lại toàn bộ thông điệp chứng chỉ và staple; chính sách session resumption cần được xem xét riêng.

## 3. Trách nhiệm của TLS server: bên cung cấp staple

Trong mô hình phổ biến, TLS server là bên **staple** OCSP response cho chứng chỉ máy chủ của nó. Server không tự quyết định chứng chỉ được tin cậy; nó chỉ cung cấp dữ liệu trạng thái đã được responder có thẩm quyền ký.

Trách nhiệm phía server gồm:

1. Xác định đúng chứng chỉ cần lấy trạng thái, thường là chứng chỉ leaf được dùng trong handshake.
2. Lấy OCSP response từ responder được chỉ định hoặc nguồn hợp lệ.
3. Xác minh chữ ký response, CertID, issuer, trạng thái và thời gian.
4. Cache response theo đúng chứng chỉ và issuer.
5. Làm mới trước khi response hết hạn.
6. Gửi response khi client yêu cầu stapling và implementation hỗ trợ.
7. Theo dõi lỗi lấy response, response stale và cấu hình không còn khớp sau khi thay chứng chỉ.
8. Có chính sách khi responder không sẵn sàng hoặc không có response hợp lệ.

Máy chủ không nên gửi một response bất kỳ chỉ vì nó có định dạng OCSP. Nếu response thuộc chứng chỉ cũ, sai issuer, sai serial hoặc đã hết thời hạn, client có thể từ chối hoặc không nhận được lợi ích từ stapling.

### Khi thay chứng chỉ

Khi server thay leaf certificate, response OCSP cũ thường không còn khớp CertID của chứng chỉ mới. Cần lấy response cho chứng chỉ mới và xác minh nó trước khi đưa vào phục vụ. Trong quá trình chuyển đổi, không được gắn response của chứng chỉ cũ vào chứng chỉ mới chỉ vì cùng hostname hoặc cùng chủ sở hữu.

### Server farm, load balancer và CDN

Nếu TLS kết thúc tại load balancer, reverse proxy hoặc CDN, thành phần đó đang giữ vai trò TLS server đối với client. Vì vậy, stapling phải được cấu hình và giám sát tại nơi thực sự thực hiện TLS handshake.

Một hệ thống có nhiều node có thể có cache response khác nhau. Cần đảm bảo mọi node phục vụ cùng chứng chỉ đều có response tương thích, còn hạn và được làm mới. Nếu node A đã cập nhật chứng chỉ nhưng node B vẫn dùng chứng chỉ cũ, cấu hình staple cần đi theo đúng chứng chỉ trên từng node.

## 4. Trách nhiệm của TLS client: bên yêu cầu và xác minh staple

TLS client là bên quyết định có yêu cầu OCSP stapling hay không và có chấp nhận response được gửi kèm hay không. Việc server gửi một staple không buộc client phải tin nó.

Client cần:

- Gửi extension phù hợp nếu muốn nhận stapled status.
- Kiểm tra response có cấu trúc hợp lệ và trạng thái OCSP thành công.
- Kiểm tra CertID khớp đúng chứng chỉ đang xác minh.
- Xác minh chữ ký response và thẩm quyền của responder.
- Kiểm tra trạng thái là `good`, không phải `revoked` hoặc `unknown`.
- Kiểm tra thisUpdate, nextUpdate và producedAt theo quy tắc thời gian.
- Xử lý trường hợp không có staple theo chính sách của ứng dụng và chứng chỉ.
- Tiếp tục các bước xác minh chứng chỉ còn lại, kể cả định danh tham chiếu và chuỗi tin cậy.

Client cần phân biệt ba tình huống:

| Tình huống | Ý nghĩa |
|---|---|
| Có staple hợp lệ, trạng thái good | Có dữ liệu trạng thái phù hợp tại thời điểm response; tiếp tục các kiểm tra khác |
| Có staple hợp lệ, trạng thái revoked | Chứng chỉ bị thu hồi; từ chối |
| Không có staple hoặc response không dùng được | Không có bằng chứng stapled hợp lệ; áp dụng fallback hoặc chính sách fail theo cấu hình |

Không được biến trường hợp không có response thành trạng thái `good`. “Không biết” và “không bị thu hồi” là hai kết luận khác nhau.

## 5. OCSP stapling trong TLS 1.2

Trong TLS 1.2, cơ chế stapling cơ bản được mô tả trong extension `status_request`. Client có thể gửi extension này trong ClientHello để báo rằng nó hỗ trợ nhận trạng thái chứng chỉ.

Khi server hỗ trợ và có response phù hợp, server gửi thông điệp handshake CertificateStatus sau thông điệp Certificate. CertificateStatus chứa OCSP response được staple cho chứng chỉ máy chủ.

Luồng khái quát:

```text
TLS 1.2

Client                                      Server
  |                                           |
  |---- ClientHello                          |
  |       status_request ------------------->|
  |                                           |
  |<--- ServerHello                           |
  |<--- Certificate                           |
  |<--- CertificateStatus (OCSP response)     |
  |<--- ServerKeyExchange (nếu có)             |
  |<--- ServerHelloDone                        |
  |                                           |
  |---- ClientKeyExchange / Finished ------->|
  |<--- Finished -----------------------------|
```

Các điểm cần nhớ:

- ClientHello extension thể hiện khả năng hoặc yêu cầu nhận status response.
- CertificateStatus là thông điệp handshake riêng trong TLS 1.2.
- Cơ chế cơ bản theo RFC 6066 gắn với chứng chỉ máy chủ; không nên mặc định nó cung cấp trạng thái cho mọi chứng chỉ trong chuỗi.
- Nếu server không hỗ trợ hoặc không gửi response, client xử lý theo chính sách và các extension liên quan.
- Client vẫn phải xác minh response và toàn bộ chứng chỉ.

Một số mở rộng như `status_request_v2` được định nghĩa để hỗ trợ nhiều trạng thái chứng chỉ hơn trong một số cấu hình TLS. Hỗ trợ thực tế không đồng nhất giữa các client, server và thư viện TLS. Không nên thiết kế hệ thống với giả định rằng mọi bên đều hỗ trợ multi-stapling; cần kiểm tra đặc tả và khả năng tương thích thực tế.

## 6. OCSP stapling trong TLS 1.3

TLS 1.3 giữ cơ chế yêu cầu trạng thái thông qua extension `status_request` trong ClientHello, nhưng cách mang response trong handshake khác TLS 1.2.

Trong TLS 1.3, server đưa extension `status_request` cùng OCSP response vào phần mở rộng của CertificateEntry tương ứng trong thông điệp Certificate. Không có thông điệp CertificateStatus riêng như trong TLS 1.2.

Luồng khái quát:

```text
TLS 1.3

Client                                      Server
  |                                           |
  |---- ClientHello                          |
  |       status_request ------------------->|
  |                                           |
  |<--- ServerHello                           |
  |<--- EncryptedExtensions                   |
  |<--- Certificate                           |
  |       CertificateEntry:                  |
  |       status_request + OCSP response      |
  |<--- CertificateVerify                     |
  |<--- Finished                              |
  |                                           |
  |---- Finished ---------------------------->|
```

Khác biệt chính:

| Nội dung | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Client yêu cầu | `status_request` trong ClientHello | `status_request` trong ClientHello |
| Vị trí response | Thông điệp CertificateStatus riêng | Extension trong CertificateEntry |
| Cấu trúc handshake | Certificate rồi đến CertificateStatus | CertificateEntry chứa extension trạng thái |
| Kiểm tra của client | Xác minh response và chứng chỉ | Xác minh response và chứng chỉ |
| Hỗ trợ thực tế | Phụ thuộc TLS stack và cấu hình | Phụ thuộc TLS stack và cấu hình |

Trong TLS 1.3, Certificate message có thể chứa nhiều CertificateEntry. Việc response được cung cấp cho chứng chỉ nào phụ thuộc extension và implementation; không được suy luận rằng nhận được một staple nghĩa là mọi CA trung gian trong chuỗi đều có trạng thái đã được kiểm tra. Cần xác định rõ phạm vi mà client thực sự nhận được và các chứng chỉ còn lại cần kiểm tra bằng cơ chế nào.

TLS 1.3 cũng mã hóa phần lớn handshake sau ServerHello. Điều đó không thay đổi yêu cầu xác minh nội dung OCSP: client vẫn phải xác thực response theo OCSP và chứng chỉ liên quan.

## 7. Stapling cho chứng chỉ máy chủ và giới hạn với chứng chỉ client

Đây là ranh giới quan trọng trong xác thực hai chiều (mutual TLS, mTLS).

Trong TLS thông thường, server trình chứng chỉ máy chủ để client xác minh. OCSP stapling được thiết kế chủ yếu để server gửi trạng thái chứng chỉ của chính nó cho client.

Trong mTLS, server gửi CertificateRequest và client có thể gửi chứng chỉ client. Server lúc này là bên xác minh chứng chỉ client. Không nên giả định cơ chế OCSP stapling thông thường sẽ tự động hoạt động theo chiều ngược lại để client staple trạng thái chứng chỉ của nó cho server.

| Vai trò trong handshake | Chứng chỉ được kiểm tra | Vai trò OCSP stapling thông thường |
|---|---|---|
| TLS client xác minh server | Chứng chỉ máy chủ | Client yêu cầu; server cung cấp staple |
| TLS server xác minh client trong mTLS | Chứng chỉ client | Server phải có cơ chế kiểm tra trạng thái client certificate riêng |
| TLS terminator / proxy | Chứng chỉ máy chủ mà terminator trình ra | Terminator cung cấp staple như TLS server |
| Dịch vụ phía sau proxy | Có thể nhận danh tính đã được proxy xác minh | Phải tin proxy theo một mô hình xác thực rõ; không tự coi header danh tính là chứng chỉ đã xác minh |

Khi xác minh client certificate, server thường dùng một hoặc nhiều phương án:

- Truy vấn OCSP trực tiếp hoặc qua một dịch vụ trạng thái nội bộ.
- Kiểm tra CRL đầy đủ hoặc Delta CRL.
- Cache trạng thái đã xác minh theo issuer và chứng chỉ.
- Dùng chứng chỉ ngắn hạn kết hợp quy trình cấp phát và thu hồi phù hợp.
- Dùng cơ chế trạng thái riêng được giao thức hoặc profile tổ chức quy định.

Nếu muốn có cơ chế client cung cấp bằng chứng trạng thái cho server, cần một đặc tả hoặc profile riêng và hỗ trợ tương thích ở cả hai đầu. Không nên tự mở rộng ý nghĩa của TLS `status_request` rồi coi đó là hành vi chuẩn.

## 8. Xác minh một stapled OCSP response

Một response hợp lệ về cú pháp chưa đủ. Bên xác minh cần kiểm tra các thành phần mật mã và ngữ nghĩa.

### 8.1. Trạng thái response

Kiểm tra OCSPResponse status ở lớp ngoài. Nếu responder không trả response thành công, không thể coi phần dữ liệu trạng thái là hợp lệ. Khi có BasicOCSPResponse, tiếp tục kiểm tra chữ ký và SingleResponse tương ứng.

### 8.2. CertID

CertID phải xác định đúng chứng chỉ đang được kiểm tra. Cần khớp issuer name hash, issuer key hash, thuật toán băm dùng trong CertID và serial number theo quy tắc OCSP.

Không chấp nhận response chỉ vì serial number trùng nếu issuer hoặc hash không khớp.

### 8.3. Chữ ký và thẩm quyền responder

Response phải được ký bởi responder có thẩm quyền. Responder có thể là chính CA phát hành hoặc responder được ủy quyền. Với delegated responder, cần kiểm tra chuỗi chứng chỉ của responder, quan hệ ủy quyền và mục đích OCSP signing, thường được thể hiện bằng EKU `id-kp-OCSPSigning`.

Không tin response chỉ vì chữ ký có thể kiểm tra bằng một khóa công khai bất kỳ. Khóa ký phải được liên kết với responder được phép trả trạng thái cho issuer đó.

### 8.4. Thời gian và freshness

Các trường thời gian thường cần xem xét:

- `producedAt`: thời điểm response được tạo.
- `thisUpdate`: thời điểm trạng thái được xác định hoặc bắt đầu có hiệu lực trong response.
- `nextUpdate`: thời điểm sau đó responder dự kiến có thông tin cập nhật.

Client cần kiểm tra response không nằm trong tương lai bất hợp lý, không quá cũ theo chính sách và còn trong khoảng thời gian được chấp nhận. Nếu nextUpdate không có, chính sách cần quy định giới hạn tuổi tối đa thay vì mặc định response có hiệu lực vô hạn.

### 8.5. Nonce và đặc tính stapling

OCSP có thể hỗ trợ nonce trong một số yêu cầu và response để ràng buộc phản hồi với một truy vấn cụ thể. Tuy nhiên, stapling thường dùng response được máy chủ lấy và cache trước khi client kết nối. Do đó, response không thể được tạo riêng cho nonce mới của từng handshake theo mô hình thông thường.

Stapling dựa vào chữ ký, CertID và cửa sổ freshness của response đã ký. Client cần tuân theo profile và chính sách áp dụng; không nên yêu cầu nonce theo cách khiến mô hình cache/stapling không thể đáp ứng, trừ khi có một cơ chế được định nghĩa rõ.

## 9. TLS Feature extension và yêu cầu Must-Staple

Một số chứng chỉ máy chủ có thể chứa TLS Feature extension, thường được gọi là **OCSP Must-Staple** khi khai báo tính năng `status_request`. Mục đích là cho bên xác minh biết rằng chứng chỉ yêu cầu stapled OCSP response theo profile.

Khi client hỗ trợ và áp dụng TLS Feature extension, nếu chứng chỉ yêu cầu stapling mà server không cung cấp response phù hợp, client phải xử lý theo yêu cầu của extension, thường là từ chối kết nối. Điều này giúp giảm khả năng client âm thầm bỏ qua trạng thái thu hồi.

Must-Staple có lợi ích nhưng cũng tạo thêm yêu cầu vận hành:

- Server phải duy trì response còn hạn và đúng CertID.
- Việc thay chứng chỉ phải đi kèm cập nhật response tương ứng.
- Nhiều node hoặc CDN phải đồng bộ cache.
- Nếu responder không sẵn sàng và response hết hạn, kết nối có thể thất bại.
- Cần kiểm tra khả năng hỗ trợ của client thực tế và cách client xử lý chứng chỉ có TLS Feature.

Không nên bật Must-Staple trước khi hệ thống có cơ chế làm mới, giám sát, triển khai nhiều vùng và xử lý sự cố đã được kiểm thử. Nếu client không hỗ trợ extension hoặc không thực thi chính sách như mong đợi, mức bảo vệ thực tế có thể khác dự kiến.

## 10. Cache OCSP ở phía server

Server cần cache response để staple mà không truy vấn responder trong mỗi handshake. Cache cần gắn response với đúng chứng chỉ và issuer.

Metadata nên được theo dõi:

- Fingerprint hoặc định danh chứng chỉ leaf.
- Issuer và CertID.
- Responder được sử dụng.
- Trạng thái OCSP.
- producedAt, thisUpdate và nextUpdate.
- Thời điểm lấy, xác minh và làm mới.
- Kết quả xác minh chữ ký và thẩm quyền responder.
- Trạng thái cache: mới, sắp hết hạn, hết hạn hoặc lỗi.

### Làm mới trước khi hết hạn

Server nên làm mới response trước nextUpdate với một khoảng đệm phù hợp. Khoảng đệm cần tính đến thời gian responder xử lý, mạng, tải hệ thống và phân phối đến các node. Không nên đợi đến đúng thời điểm hết hạn mới bắt đầu lấy response mới.

Nếu làm mới thất bại:

- Tiếp tục dùng response cũ chỉ khi nó còn hợp lệ theo chính sách.
- Cảnh báo trước khi response hết hạn.
- Không staple response đã hết hạn chỉ để handshake có dữ liệu.
- Có phương án dự phòng đã phê duyệt nếu response mới không thể lấy được.
- Nếu chứng chỉ yêu cầu Must-Staple, cần tính đến khả năng client từ chối khi server không có staple hợp lệ.

### Cập nhật nguyên tử

Khi response mới được lấy, server nên xác minh trước rồi mới thay cache đang phục vụ. Tránh trạng thái một phần, ví dụ xóa response cũ trước khi response mới đã được xác minh hoặc ghép response của chứng chỉ cũ với chứng chỉ mới.

## 11. Chính sách phía client khi không có staple

Không phải server nào cũng hỗ trợ stapling và không phải mọi client đều yêu cầu nó. Khi client không nhận được staple, hành vi cần theo chính sách của ứng dụng và yêu cầu của chứng chỉ.

Các lựa chọn:

| Chính sách | Hành vi | Đánh đổi |
|---|---|---|
| Hard-fail | Từ chối nếu không có trạng thái cần thiết | Bảo đảm nghiêm ngặt hơn nhưng dễ bị ảnh hưởng bởi lỗi responder hoặc mạng |
| Soft-fail có giới hạn | Có thể tiếp tục khi trạng thái không lấy được, theo điều kiện được phê duyệt | Tăng tính sẵn sàng nhưng tạo khoảng trống khi chứng chỉ đã bị thu hồi |
| Fallback OCSP/CRL | Client truy vấn responder hoặc kiểm tra CRL khi không có staple | Có thể tăng độ trễ và phụ thuộc mạng |
| Cache trạng thái cục bộ | Dùng response hoặc CRL đã xác minh còn trong thời hạn | Cần quản lý freshness và nguy cơ dữ liệu cũ |

Không có một quy tắc soft-fail duy nhất áp dụng cho mọi client. Các trình duyệt, thư viện TLS và ứng dụng có thể có hành vi khác nhau. Hệ thống quan trọng cần kiểm tra hành vi thực tế của client và cấu hình được triển khai, thay vì suy luận từ việc server đã bật stapling.

### Không đồng nhất unavailable với good

Nếu không có staple, response không hợp lệ hoặc responder không truy cập được, trạng thái có thể là không xác định. Nó không tự trở thành `good`. Chính sách cần quyết định có thể tiếp tục ở mức rủi ro nào, yêu cầu fallback ra sao và khi nào phải từ chối.

## 12. Giới hạn về thời gian và cửa sổ thu hồi

OCSP stapling không cung cấp thông tin tức thời trong mọi trường hợp. Responder tạo response tại một thời điểm; server có thể tiếp tục staple response đó cho đến khi response hết hạn hoặc bị thay thế. Nếu chứng chỉ bị thu hồi ngay sau khi response `good` được tạo, một client có thể vẫn nhận response cũ trong cửa sổ freshness được cho phép.

Do đó, thời gian phản ánh thu hồi phụ thuộc:

- Thời gian CA nhận và xử lý yêu cầu thu hồi.
- Chu kỳ cập nhật trạng thái của responder.
- Thời hạn nextUpdate của response.
- Lịch server lấy response mới.
- Cache trung gian và phân phối đến các node.
- Chính sách freshness của client.
- Thời gian sống của phiên TLS đã thiết lập hoặc được resume.

Với chứng chỉ có rủi ro cao, cần chọn freshness phù hợp, giám sát việc làm mới và cân nhắc cơ chế thu hồi bổ sung. Stapling giảm độ trễ truy vấn ở client nhưng không loại bỏ cửa sổ giữa lúc thu hồi và lúc mọi bên xác minh nhận được trạng thái mới.

## 13. Session resumption và trạng thái chứng chỉ

TLS session resumption có thể cho phép hai bên tái sử dụng trạng thái phiên đã thiết lập mà không gửi lại toàn bộ chứng chỉ trong mỗi lần kết nối. Khi handshake được resume, client có thể không nhận một Certificate message mới và vì thế không có staple mới trong phiên đó.

Điều này tạo ra câu hỏi về thời điểm kiểm tra thu hồi:

- Client kiểm tra chứng chỉ và staple khi thiết lập phiên đầy đủ.
- Phiên được resume có thể dựa trên kết quả xác minh trước đó.
- Nếu chứng chỉ bị thu hồi sau đó, session ticket hoặc trạng thái phiên có thể còn tồn tại.
- Thời gian sống của session ticket, chính sách hủy phiên và yêu cầu xác minh lại cần phù hợp với mức rủi ro.

Không nên giả định OCSP stapling tự động được kiểm tra lại trong mọi handshake resume. Với hệ thống nhạy cảm, cần xác định thời hạn phiên, chính sách ticket, khả năng vô hiệu hóa phiên và yêu cầu xác thực mới khi trạng thái chứng chỉ có thể đã thay đổi.

## 14. Proxy, gateway và TLS termination

Trong kiến trúc có proxy hoặc gateway, cần xác định chính xác thành phần nào kết thúc TLS.

Nếu client kết nối TLS đến gateway, gateway là TLS server đối với client. Gateway phải cung cấp chứng chỉ và staple phù hợp. Kết nối từ gateway đến backend là một phiên khác, có thể dùng xác thực máy chủ hoặc mTLS riêng.

Nếu gateway xác minh client certificate, gateway cần tự kiểm tra trạng thái chứng chỉ client bằng CRL, OCSP hoặc cơ chế được phê duyệt. Việc gateway staple chứng chỉ máy chủ cho client không tự xác minh trạng thái client certificate.

| Kiến trúc | Ai gửi staple cho client? | Ai kiểm tra client certificate? |
|---|---|---|
| TLS trực tiếp đến ứng dụng | Ứng dụng / TLS endpoint | Server nếu dùng mTLS |
| TLS kết thúc tại load balancer | Load balancer | Load balancer nếu nó nhận client certificate |
| TLS kết thúc tại CDN | CDN edge | CDN hoặc lớp xác thực được ủy quyền |
| TLS passthrough | TLS endpoint cuối cùng | Endpoint cuối cùng |
| Hai chặng TLS độc lập | Mỗi TLS server ở từng chặng có trách nhiệm riêng | Mỗi bên xác minh chứng chỉ peer trong phiên của mình |

Nếu gateway chuyển danh tính client đến backend qua header hoặc metadata, backend chỉ nên tin thông tin đó khi kênh giữa hai thành phần được bảo vệ và gateway được xác thực. Không được coi một header tự khai là bằng chứng OCSP hoặc bằng chứng chứng chỉ đã được xác minh.

## 15. Ma trận kiểm thử OCSP stapling theo vai trò

Kiểm thử cần bao phủ cả trường hợp có staple, không có staple, response lỗi và khác biệt TLS version.

| Tình huống | Vai trò / thiết lập | Kết quả mong đợi |
|---|---|---|
| TLS 1.2 client yêu cầu stapling | ClientHello có status_request, server có response hợp lệ | Server gửi CertificateStatus; client xác minh thành công |
| TLS 1.2 server không có response | Client yêu cầu nhưng server không staple | Client áp dụng chính sách thiếu staple; không tự coi là good |
| TLS 1.3 có response | ClientHello yêu cầu, server gửi status_request trong CertificateEntry | Client xác minh response theo TLS 1.3 |
| TLS 1.3 không có response | Server không cung cấp extension trạng thái | Client xử lý theo chính sách và TLS Feature nếu có |
| Response trạng thái revoked | Staple đúng CertID và chữ ký nhưng status revoked | Từ chối chứng chỉ |
| Response trạng thái unknown | Responder không xác định được trạng thái | Không coi là good; fallback hoặc từ chối |
| Response sai CertID | Serial hoặc issuer hash không khớp leaf | Từ chối response |
| Response sai chữ ký | Chữ ký không xác minh được | Từ chối response |
| Delegated responder không được ủy quyền | Thiếu quan hệ issuer hoặc EKU phù hợp | Từ chối response |
| Response hết hạn | nextUpdate đã qua | Không chấp nhận làm trạng thái mới |
| Response chưa có hiệu lực | thisUpdate nằm trong tương lai ngoài giới hạn | Từ chối hoặc xử lý theo chính sách thời gian |
| Server đổi leaf certificate | Cache vẫn chứa response cho chứng chỉ cũ | Không staple response cũ cho chứng chỉ mới |
| Nhiều node server | Node có cache response khác nhau | Mọi node chỉ gửi response đúng chứng chỉ và còn hạn |
| Must-Staple nhưng không có response | Chứng chỉ có TLS Feature yêu cầu stapling | Client hỗ trợ phải từ chối theo extension |
| mTLS client certificate | Server xác minh chứng chỉ client | Server dùng CRL/OCSP hoặc cơ chế riêng; không giả định client staple |
| TLS session resumption | Phiên được resume không gửi Certificate mới | Áp dụng chính sách tuổi phiên và trạng thái đã xác minh |
| OCSP responder không sẵn sàng | Server không làm mới được response | Cảnh báo, dùng cache chỉ trong giới hạn hợp lệ hoặc dừng theo chính sách |
| TLS termination tại proxy | Proxy là TLS server phía ngoài | Staple được cấu hình tại proxy; backend có kiểm tra riêng |

Nên kiểm thử trên từng TLS stack, phiên bản, vai trò và cấu hình thực tế. Ghi nhận ClientHello extension, loại handshake, response được gửi, CertID, trạng thái, thời gian và quyết định cuối cùng. Không chỉ kiểm tra một dòng log “OCSP stapling enabled”.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách kiểm soát |
|---|---|---|
| Nghĩ server bật stapling là client chắc chắn kiểm tra | Client có thể không yêu cầu hoặc không xác minh response | Kiểm tra khả năng và chính sách phía client |
| Nghĩ staple bao phủ toàn bộ chuỗi | Intermediate hoặc CA khác có thể chưa được kiểm tra trạng thái | Xác định chính xác chứng chỉ nào có response |
| Dùng response của chứng chỉ cũ | CertID không khớp leaf hiện tại | Liên kết cache với fingerprint và CertID |
| Không xác minh chữ ký response | Có thể chấp nhận trạng thái giả | Xác minh responder và quyền ký |
| Chấp nhận response stale | Có thể bỏ lỡ thu hồi mới | Kiểm tra thisUpdate/nextUpdate và freshness |
| Coi unknown là good | Chấp nhận khi responder không biết trạng thái | Xử lý unknown riêng theo chính sách |
| Coi không có staple là good | Bỏ qua trạng thái không xác định | Hard-fail hoặc fallback có giới hạn |
| Nghĩ stapling áp dụng đối xứng cho client certificate | Bỏ qua việc server phải kiểm tra client cert | Dùng CRL/OCSP hoặc cơ chế riêng ở server |
| Không làm mới response trước hạn | Server có thể gửi response hết hạn | Cảnh báo và refresh có khoảng đệm |
| Không tính session resumption | Phiên cũ có thể tiếp tục dựa trên xác minh trước | Giới hạn ticket và quy định revalidation |
| Bật Must-Staple khi chưa sẵn sàng | Kết nối hợp lệ có thể thất bại do thiếu staple | Kiểm thử end-to-end và giám sát response |
| Chỉ cấu hình ở backend khi TLS kết thúc tại proxy | Client không nhận được staple từ endpoint thực tế | Cấu hình tại TLS terminator |

## 17. Checklist thiết kế và vận hành

Trước khi triển khai OCSP stapling, hãy xác nhận:

1. Đã xác định rõ TLS server nào thực sự kết thúc handshake.
2. Client và server hỗ trợ đúng extension theo TLS version sử dụng.
3. Server lấy response cho đúng chứng chỉ và issuer.
4. Response được xác minh chữ ký, CertID, trạng thái và thẩm quyền responder.
5. thisUpdate, nextUpdate và producedAt được kiểm tra theo chính sách thời gian.
6. Cache gắn với fingerprint hoặc CertID của chứng chỉ hiện tại.
7. Response được làm mới trước khi hết hạn và cập nhật nguyên tử.
8. Các node, proxy, load balancer và CDN có cache nhất quán.
9. Client xử lý riêng good, revoked, unknown, missing và stale.
10. Có chính sách fallback hoặc fail-closed rõ ràng.
11. Must-Staple chỉ được dùng khi khả năng cung cấp response liên tục đã được kiểm chứng.
12. Xác minh client certificate trong mTLS có cơ chế trạng thái riêng.
13. Session resumption và ticket lifetime được tính vào cửa sổ thu hồi.
14. Có giám sát lỗi responder, lỗi refresh, response hết hạn và thiếu staple.
15. Kiểm thử bao gồm TLS 1.2, TLS 1.3 và các TLS stack thực tế.
16. Log đủ để điều tra nhưng không chứa bí mật hoặc dữ liệu xác thực nhạy cảm.

## Kết luận

OCSP stapling cho phép TLS server cung cấp phản hồi trạng thái chứng chỉ đã ký trong handshake, giúp client tránh truy vấn OCSP riêng trong nhiều trường hợp. TLS 1.2 dùng thông điệp CertificateStatus riêng; TLS 1.3 mang response trong extension của CertificateEntry. Cả hai phiên bản đều cần client xác minh response và tiếp tục kiểm tra đầy đủ chứng chỉ.

Cơ chế stapling thông thường chủ yếu phục vụ trạng thái chứng chỉ máy chủ. Trong mTLS, server vẫn cần kiểm tra trạng thái client certificate bằng CRL, OCSP hoặc cơ chế được thiết kế riêng. Hệ thống cũng phải tính đến freshness, cache, Must-Staple, TLS termination và session resumption. Khi xác định rõ trách nhiệm từng vai trò và xử lý missing, stale, revoked, unknown đúng chính sách, OCSP stapling mới đóng góp hiệu quả cho việc kiểm tra trạng thái chứng chỉ mà không tạo ra giả định tin cậy sai.
