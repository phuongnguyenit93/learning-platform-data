# API key: định danh, cấp quyền và quản lý vòng đời an toàn

API key là một thông tin xác thực mà ứng dụng, dịch vụ hoặc người tích hợp gửi kèm request để hệ thống nhận diện một client hay một tích hợp đã được cấp quyền. API key thường được dùng cho tích hợp server-to-server, API của nhà cung cấp, tác vụ tự động, telemetry hoặc môi trường phát triển. Vì key có thể cho phép truy cập tài nguyên mà không cần người dùng đăng nhập tương tác, nó là một phần quan trọng của **session và token attack surface**.

Một API key bị lộ có thể bị sử dụng như bearer credential: bất kỳ ai có được giá trị hợp lệ đều có thể gửi request dưới danh nghĩa client được cấp key, trong phạm vi quyền mà hệ thống gắn với key đó. Tác động có thể gồm đọc dữ liệu, tạo hoặc sửa tài nguyên, tiêu thụ quota, phát sinh chi phí, gọi dịch vụ nội bộ hoặc làm lộ dữ liệu của khách hàng. Do đó, API key cần được kiểm kê, giới hạn quyền, bảo vệ khi lưu trữ và truyền tải, có thời hạn phù hợp, có khả năng xoay vòng và thu hồi, đồng thời được giám sát trong suốt vòng đời.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, API key cần được xem xét cùng với danh tính workload, API endpoint, secret manager, pipeline triển khai, hệ thống log và các dịch vụ mà key có thể truy cập. Mục tiêu là xác định key nào đang tồn tại, ai sở hữu, dùng cho mục đích gì, có quyền gì và một key bị xâm phạm có thể tạo ra đường tấn công đến đâu.

## 1. API key là gì và khác gì với session token?

API key thường là một chuỗi bí mật dài, được cấp cho một client hoặc tích hợp. Client gửi key trong request; server tra cứu key hoặc xác minh giá trị để nhận diện tích hợp và áp dụng chính sách. Key có thể tồn tại lâu hơn một phiên người dùng và thường được dùng trong các luồng tự động.

| Loại thông tin xác thực | Mục đích thường gặp | Đặc điểm vòng đời |
|---|---|---|
| **API key** | Nhận diện ứng dụng, client hoặc tích hợp gọi API | Có thể sống dài hạn; cần quản lý chủ sở hữu, scope, quota, rotation và revocation |
| **Session ID** | Liên kết request trình duyệt với phiên đăng nhập phía máy chủ | Thường gắn với người dùng và thời gian phiên; cần timeout, xoay vòng và thu hồi |
| **Access token** | Cấp quyền truy cập API trong một khoảng thời gian hoặc phạm vi nhất định | Thường có thời hạn ngắn hơn API key; có thể opaque hoặc token tự chứa như JWT |
| **Refresh token** | Cấp access token mới mà không yêu cầu người dùng xác thực lại ngay | Có giá trị cao, thường dùng rotation và phát hiện reuse |
| **OAuth client secret** | Xác thực một confidential client với authorization server | Bí mật của client; không phải access token và không nên dùng trong ứng dụng công khai |
| **Webhook signing secret** | Xác minh chữ ký của sự kiện do hệ thống khác gửi | Dùng để xác minh nguồn và tính toàn vẹn; không phải key gọi API tùy ý |

Các hệ thống có thể gọi một chuỗi là “API token” hoặc “API key” dù cơ chế bên dưới khác nhau. Khi kiểm kê, hãy ghi rõ cách xác minh, thời hạn, quyền và cách thu hồi thay vì chỉ dựa vào tên gọi.

API key thường xác định một ứng dụng hoặc tích hợp, không nhất thiết xác định một con người cụ thể. Nếu nhiều người dùng chung một key, log sẽ khó quy hành động về cá nhân và việc thu hồi key có thể làm gián đoạn nhiều bên. Với thao tác cần danh tính người dùng, nên dùng cơ chế xác thực người dùng phù hợp, chẳng hạn OAuth/OIDC hoặc session, rồi kết hợp quyền người dùng với quyền ứng dụng.

## 2. API key xác thực client, còn authorization quyết định quyền

API key có thể giúp server nhận diện client, nhưng việc key hợp lệ không có nghĩa client được phép thực hiện mọi thao tác. Server vẫn cần kiểm tra quyền đối với từng API, tài nguyên, tenant và hành động.

Ví dụ, một key của dịch vụ báo cáo có thể được phép đọc dữ liệu tổng hợp nhưng không được phép đọc hồ sơ cá nhân, sửa cấu hình thanh toán hoặc tạo người dùng quản trị. Nếu server chỉ kiểm tra “key có tồn tại” rồi cho phép mọi route, một key cấp cho tác vụ ít rủi ro có thể trở thành đường truy cập rộng khi bị lộ.

Nên tách rõ ba lớp:

1. **Authentication:** key có hợp lệ, còn hoạt động và thuộc client nào?
2. **Authorization:** client đó được phép gọi endpoint, hành động, tenant và tài nguyên nào?
3. **Usage policy:** key có còn trong quota, giới hạn tốc độ, thời gian và điều kiện vận hành được phép không?

Quyền cần được kiểm tra ở phía server cho mỗi request. Không tin một `scope`, `tenant_id`, role hoặc tên client do caller tự gửi trong body hay header nếu các giá trị đó chưa được liên kết với key đã xác thực. Danh tính và quyền phải được lấy từ bản ghi tin cậy phía máy chủ hoặc token đã được xác minh.

## 3. Những loại API key và bối cảnh sử dụng

### 3.1. Key cho tích hợp server-to-server

Một backend của tổ chức gọi API của nhà cung cấp hoặc một dịch vụ nội bộ gọi dịch vụ khác. Đây là bối cảnh phù hợp hơn cho key dài hạn vì secret có thể được lưu trong secret manager hoặc hệ thống cấu hình bảo mật phía server. Tuy vậy, cần cấp quyền riêng cho từng môi trường và từng tích hợp.

### 3.2. Key cho tác vụ tự động và công cụ vận hành

Job định kỳ, pipeline CI/CD, script quản trị hoặc công cụ migration có thể dùng API key. Các key này thường có quyền tác động đáng kể và dễ bị đưa nhầm vào log pipeline hoặc file cấu hình. Nên cấp key chuyên biệt cho từng job, giới hạn quyền và thời gian, đồng thời thu hồi khi job kết thúc hoặc thay thế.

### 3.3. Key public hoặc publishable key

Một số dịch vụ có loại key được thiết kế để xuất hiện trong mã frontend, chẳng hạn key nhận diện project hoặc key giới hạn ở thao tác công khai. Loại này không được xem như secret có quyền cao. Cần xác nhận rõ nhà cung cấp cho phép công khai key nào, giới hạn nguồn/origin, quota và chức năng mà key đó có thể gọi.

Không được đưa secret key, administrative key hoặc key có quyền đọc dữ liệu riêng tư vào JavaScript frontend, ứng dụng mobile, desktop client hoặc repository công khai. Mã chạy trên thiết bị người dùng có thể được phân tích và trích xuất; obfuscation không biến secret nhúng thành bí mật.

### 3.4. Key dùng nội bộ

API key nội bộ đôi khi được dùng để đơn giản hóa giao tiếp giữa microservice. Tuy nhiên, nếu nhiều dịch vụ dùng chung một key hoặc key có quyền toàn hệ thống, việc xâm phạm một workload có thể mở rộng sang nhiều dịch vụ. Nên cân nhắc workload identity, mTLS, OAuth client credentials hoặc cơ chế cấp token ngắn hạn để giảm secret tĩnh.

## 4. Thiết kế quyền tối thiểu cho API key

Một key nên có phạm vi quyền vừa đủ cho một mục đích cụ thể. Tránh cấp key “full access” chỉ để tích hợp hoạt động nhanh hơn.

Các chiều giới hạn có thể áp dụng:

- **Scope/permission:** chỉ các hành động cần thiết như read, write, upload hoặc một nhóm API cụ thể.
- **Resource:** chỉ một project, workspace, bucket, tenant, account hoặc nhóm tài nguyên.
- **Environment:** tách development, staging và production.
- **Network/source:** giới hạn IP hoặc mạng khi nguồn gọi ổn định và có quy trình cập nhật.
- **Time:** ngày bắt đầu, ngày hết hạn hoặc thời gian được phép chạy.
- **Quota/rate limit:** số request, số bản ghi, dung lượng hoặc chi phí tối đa.
- **Operation constraints:** giới hạn loại giao dịch, trạng thái tài nguyên hoặc mức giá trị có thể thao tác.

Ví dụ ma trận quyền:

| Tích hợp | Quyền cần thiết | Quyền không cần cấp |
|---|---|---|
| Job xuất báo cáo | Đọc dữ liệu tổng hợp của một workspace | Sửa dữ liệu, quản lý user, đọc secret |
| Dịch vụ tải ảnh | Tạo object trong prefix upload được chỉ định | Liệt kê hoặc xóa toàn bộ bucket |
| Pipeline triển khai | Đọc artifact và triển khai một ứng dụng cụ thể | Quản trị toàn bộ cloud account |
| Hệ thống giám sát | Đọc metric và trạng thái health | Đọc dữ liệu khách hàng hoặc thay đổi cấu hình |

Nếu API key không hỗ trợ scope đủ chi tiết, hãy giảm quyền bằng cách tạo client/project riêng, tách endpoint hoặc đặt một lớp gateway có policy. Ghi rõ giới hạn còn thiếu và rủi ro chấp nhận được; không giả định key có tên “read-only” thực sự chỉ đọc nếu server không cưỡng chế quyền đó.

## 5. Tạo API key có entropy cao

API key cần được tạo bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG). Không dùng tên ứng dụng, timestamp, số tuần tự, email, UUID không phù hợp hoặc hash của dữ liệu công khai làm secret. Độ dài và entropy phải đủ lớn để việc đoán trực tuyến không khả thi, kể cả khi endpoint bị thử nhiều lần.

Ví dụ tạo key bằng Python:

```python
import secrets

api_key = "ak_live_" + secrets.token_urlsafe(32)
```

Prefix như `ak_live_` chỉ giúp nhận diện loại key và môi trường; nó không phải phần bí mật và không thay thế entropy của phần ngẫu nhiên. Định dạng thực tế nên hỗ trợ phân biệt key ID với secret material để tìm bản ghi và thu hồi thuận tiện.

Một thiết kế thường dùng là:

- **Public key ID/prefix:** mã nhận diện không bí mật để tra cứu nhanh, ví dụ `key_7F3A...`.
- **Secret portion:** phần ngẫu nhiên dài, chỉ hiển thị một lần cho người tạo key.
- **Metadata phía server:** owner, integration, scope, resource, trạng thái, ngày tạo, hạn dùng, lần sử dụng gần nhất và hash/HMAC của secret.

Không đưa secret portion vào URL, tên file, tên branch, commit message hoặc trường metadata công khai. Tránh dùng cùng một key cho nhiều môi trường hoặc nhiều khách hàng.

## 6. Lưu trữ và xác minh API key

### 6.1. Không lưu key thô nếu không cần truy xuất lại

Nếu server chỉ cần xác minh key được gửi trong request, có thể lưu hash của phần secret thay vì lưu secret thô. Với key được tạo ngẫu nhiên có entropy cao, hash mật mã như SHA-256 thường phù hợp để so sánh giá trị tham chiếu; đây khác với mật khẩu do con người chọn, vốn cần thuật toán password hashing chậm như Argon2id, scrypt hoặc bcrypt.

Ví dụ tính hash:

```python
import hashlib

key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
```

Khi request đến, server xác định key ID/prefix, lấy bản ghi tương ứng, tính hash của secret nhận được và so sánh an toàn. Có thể dùng HMAC với khóa bí mật phía server (pepper) nếu kiến trúc yêu cầu thêm lớp bảo vệ cho dữ liệu hash. Khóa HMAC phải được lưu trong secret manager hoặc HSM phù hợp và có kế hoạch xoay vòng.

Ví dụ trên chỉ minh họa hash một key có entropy cao. Không dùng SHA-256 đơn thuần để lưu mật khẩu người dùng. Nếu hệ thống cần hiển thị lại secret cho người dùng sau lần tạo đầu tiên, hãy xem xét lại thiết kế; thông thường chỉ hiển thị một lần và yêu cầu tạo key mới khi bị mất.

### 6.2. Nếu cần dùng secret ở phía server

Một số hệ thống phải gọi API bên thứ ba và cần gửi lại key gốc. Trong trường hợp đó, hash không đủ vì client phải lấy được secret để xác thực với nhà cung cấp. Lưu secret đã mã hóa trong secret manager hoặc vault, giới hạn quyền đọc cho workload cần dùng và kiểm soát audit. Không lưu trong source code, file `.env` được commit, image container, artifact build hoặc log.

Mã hóa cơ sở dữ liệu đơn thuần không thay thế quản lý secret. Cần kiểm soát ai có thể giải mã, ứng dụng nào được truy cập, cách backup bảo vệ secret và cách thu hồi khi credential bị lộ.

### 6.3. So sánh an toàn và xử lý lỗi

So sánh hash hoặc chữ ký nên dùng hàm constant-time phù hợp khi có thể. Phản hồi cho key không hợp lệ nên chung chung, không tiết lộ key ID, owner, trạng thái nội bộ hoặc scope. Log chỉ nên ghi key ID/prefix đã được thiết kế để không chứa secret, kết quả xác minh và metadata cần thiết.

Không ghi nguyên header `Authorization`, `X-API-Key` hoặc request URL có chứa key. Kiểm tra redaction ở reverse proxy, API gateway, APM, trace, crash report và công cụ replay request.

## 7. Truyền API key trong request

Ưu tiên gửi key qua HTTPS trong header được nhà cung cấp quy định. Ví dụ minh họa:

```http
GET /v1/reports HTTP/1.1
Host: api.example.test
X-API-Key: REDACTED_SECRET
```

Một số API dùng `Authorization: Bearer ...` hoặc cơ chế riêng. Phải tuân theo hợp đồng API, không tự chuyển đổi header nếu server không hỗ trợ.

Tránh truyền API key trong query string:

```http
GET /v1/reports?api_key=SECRET_VALUE
```

URL thường xuất hiện trong browser history, access log, proxy log, analytics, monitoring, referrer hoặc báo lỗi. Header cũng có thể bị ghi lại, nhưng dễ được redaction theo tên trường hơn và không xuất hiện trong lịch sử URL thông thường.

Các nguyên tắc truyền tải:

- Chỉ gửi qua HTTPS và xác minh chứng thư TLS.
- Không gửi key trong URL, fragment, form công khai hoặc nội dung redirect.
- Không gửi key đến hostname do dữ liệu người dùng hoặc response không tin cậy chỉ định.
- Không tự động forward header xác thực qua redirect sang domain khác.
- Dùng header allowlist khi proxy chuyển tiếp request; loại bỏ header nhạy cảm không cần thiết.
- Không để client debug hoặc tracing in giá trị key.

## 8. API key trong frontend, mobile và môi trường client

Mã JavaScript chạy trong trình duyệt, ứng dụng mobile cài trên thiết bị người dùng và ứng dụng desktop phân phối ra ngoài đều có thể bị kiểm tra. Secret nhúng trong bundle, binary, resource hoặc cấu hình client có thể được trích xuất. Mã hóa hoặc obfuscation chỉ làm tăng công sức phân tích, không tạo ranh giới bí mật đáng tin cậy.

Nếu một nhà cung cấp cung cấp publishable key, hãy xác minh bằng tài liệu rằng key được thiết kế để công khai và các quyền của nó bị giới hạn phù hợp. Không suy luận rằng key an toàn chỉ vì tên có chữ `public`, `client` hoặc `publishable`.

Với chức năng cần quyền riêng tư hoặc quyền ghi, thiết kế backend làm trung gian:

1. Client xác thực người dùng bằng cơ chế phù hợp.
2. Backend xác minh danh tính, quyền và ngữ cảnh của người dùng.
3. Backend dùng credential server-side để gọi dịch vụ bên thứ ba.
4. Backend chỉ trả về dữ liệu hoặc kết quả người dùng được phép nhận.

Không đặt key quản trị hoặc key truy cập dữ liệu riêng tư trong ứng dụng mobile với giả định rằng certificate pinning, obfuscation hoặc lưu trong secure storage sẽ làm key không thể trích xuất. Secure storage có thể bảo vệ dữ liệu trên thiết bị trong một số điều kiện, nhưng không biến một secret dùng chung trong ứng dụng phân phối công khai thành bí mật phía server.

## 9. Quản lý vòng đời: cấp phát, sử dụng, xoay vòng và thu hồi

API key cần vòng đời rõ ràng từ lúc yêu cầu đến khi bị xóa. Key không có owner hoặc không có ngày review sẽ dễ tồn tại lâu sau khi tích hợp kết thúc.

### 9.1. Cấp phát

Khi tạo key, cần ghi:

- Người hoặc nhóm yêu cầu và người phê duyệt theo mức rủi ro.
- Ứng dụng/tích hợp sẽ sử dụng key.
- Môi trường, scope, tài nguyên và quota.
- Thời điểm tạo, ngày hết hạn hoặc ngày review.
- Cách phân phối secret an toàn và nơi lưu trữ được phê duyệt.
- Người sở hữu và nhóm chịu trách nhiệm xoay vòng/thu hồi.

Không gửi key qua chat công khai, ticket không giới hạn người xem hoặc email không được bảo vệ. Chỉ hiển thị secret một lần khi tạo nếu thiết kế cho phép; người dùng cần lưu vào nơi được phê duyệt ngay lúc đó.

### 9.2. Sử dụng và rà soát

Theo dõi lần sử dụng gần nhất, nguồn gọi, endpoint, scope được dùng và mức tiêu thụ quota. Rà soát key không hoạt động, key có quyền rộng, key không có owner và key được dùng từ môi trường bất thường. Không dựa vào “last used” một mình nếu log không đầy đủ; thiếu telemetry không chứng minh key không còn được dùng.

### 9.3. Xoay vòng (rotation)

Rotation thay key cũ bằng key mới để giảm thời gian một secret bị lộ có thể tiếp tục sử dụng. Một quy trình chuyển đổi an toàn thường gồm:

1. Tạo key mới với scope và quyền tương đương hoặc hẹp hơn.
2. Cập nhật secret manager/configuration của client để dùng key mới.
3. Xác minh request mới thành công và log cho thấy client đã chuyển.
4. Duy trì khoảng chuyển tiếp ngắn nếu hệ thống cần hỗ trợ hai key đồng thời.
5. Thu hồi key cũ sau khi xác nhận không còn client hợp lệ sử dụng.
6. Kiểm tra lại các job, worker, bản triển khai và bản backup cấu hình có thể còn giữ key cũ.

Không xoay vòng bằng cách thay giá trị key trong một nơi rồi giả định mọi client đã cập nhật. Cần theo dõi tỷ lệ sử dụng key cũ và có kế hoạch rollback có giới hạn nếu thay đổi gây gián đoạn.

### 9.4. Thu hồi (revocation)

Thu hồi khi key bị lộ, không còn cần thiết, owner rời nhóm, tích hợp kết thúc, quyền thay đổi hoặc có dấu hiệu sử dụng bất thường. Server phải từ chối key đã thu hồi ngay theo mô hình nhất quán của hệ thống. Nếu trạng thái key được cache, cần xác định độ trễ tối đa và cách vô hiệu hóa cache khi khẩn cấp.

Sau khi thu hồi, rà soát nơi key có thể đã xuất hiện: repository, CI/CD logs, image, artifact, file cấu hình, máy trạm, secret manager, ticket và hệ thống quan sát. Nếu key có thể đã bị sử dụng trái phép, kiểm tra hoạt động theo key ID và thực hiện ứng phó sự cố phù hợp.

## 10. API key và các lựa chọn thay thế

Key dài hạn tiện lợi nhưng có thể tạo rủi ro lớn nếu bị sao chép. Với các luồng nhạy cảm hoặc quy mô lớn, nên cân nhắc cơ chế danh tính và token có vòng đời ngắn hơn.

| Cơ chế | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| API key dài hạn | Tích hợp đơn giản, server-to-server, quyền hẹp và có thể quản lý secret | Cần rotation, revocation, quota và monitoring |
| OAuth 2.0 Client Credentials | Workload cần access token ngắn hạn với scope cụ thể | Client secret/private key vẫn cần bảo vệ; token và authorization server cần cấu hình đúng |
| Workload identity | Dịch vụ chạy trong cloud hoặc nền tảng có danh tính workload đáng tin cậy | Cần cấu hình trust relationship và audience chặt chẽ |
| mTLS | Hai dịch vụ cần xác thực lẫn nhau ở tầng kết nối | Phải quản lý chứng thư, private key, rotation và mapping danh tính |
| Signed request | API cần xác minh tính toàn vẹn và nguồn request theo giao thức riêng | Cần chống replay, quản lý khóa và canonicalization chính xác |

Không có cơ chế nào tự động an toàn nếu cấp quyền quá rộng hoặc quản lý khóa kém. Chọn phương thức dựa trên khả năng nền tảng, mức rủi ro, yêu cầu vận hành và khả năng thu hồi.

## 11. Kiểm kê API key trong attack surface inventory

API key nên được ghi nhận như một tài sản danh tính có khả năng mở đường đến các API và hệ thống phụ thuộc. Inventory không lưu secret thô; nó lưu metadata đủ để xác định key, chủ sở hữu, quyền và bằng chứng kiểm soát.

| Trường | Nội dung cần ghi |
|---|---|
| Key ID/prefix | Định danh không bí mật để tra cứu bản ghi |
| Key type | API key, publishable key, client credential hoặc loại cụ thể |
| Owner | Nhóm, ứng dụng và người chịu trách nhiệm |
| Consumer | Service, job, pipeline hoặc tích hợp sử dụng key |
| Environment | Development, staging, production hoặc môi trường khác |
| Provider/API | Nhà cung cấp, hostname và API được gọi |
| Scope/permissions | Hành động và tài nguyên được phép |
| Exposure | Server-side, CI/CD, mobile, frontend hoặc vị trí sử dụng khác |
| Storage reference | Secret manager/vault reference; không lưu secret value |
| Creation/expiry | Ngày tạo, hạn dùng và ngày review |
| Rotation | Ngày xoay vòng gần nhất và quy trình chuyển đổi |
| Revocation | Trạng thái, thời điểm và cách thu hồi |
| Usage evidence | Lần dùng gần nhất, nguồn, endpoint và quota ở dạng an toàn |
| Approval | Ticket/phê duyệt và lý do nghiệp vụ |
| Risk/response | Quyền quá rộng, dấu hiệu lộ key, kế hoạch xử lý |

Ví dụ một bản ghi đã loại bỏ bí mật:

| Trường | Giá trị minh họa |
|---|---|
| Key ID | `key_prod_7F3A` |
| Consumer | `report-export-worker` |
| Provider/API | `api.example.test/v1/reports` |
| Environment | Production |
| Scope | Chỉ đọc báo cáo tổng hợp của workspace `ws-42` |
| Storage reference | `secret-manager://prod/report-export/api-key` |
| Owner | Nhóm Data Platform |
| Expiry/review | Rà soát sau 90 ngày theo chính sách ví dụ |
| Last used | 2026-11-20T10:30Z |
| Status | Active |

Các giá trị trong bảng chỉ là ví dụ. Inventory thực tế phải lấy từ hệ thống cấp key, secret manager, API gateway và bằng chứng vận hành của tổ chức.

## 12. Giám sát sử dụng và phát hiện lạm dụng

API key bị đánh cắp có thể được dùng từ nguồn mới, vào thời điểm bất thường hoặc để gọi endpoint khác với mục đích ban đầu. Log và cảnh báo nên giúp phát hiện các thay đổi này mà không ghi secret.

Các trường nên ghi ở mức an toàn:

- Key ID/prefix không bí mật và integration ID.
- Thời điểm, endpoint, HTTP method và mã phản hồi.
- Scope/permission được kiểm tra và kết quả authorization.
- Nguồn mạng hoặc workload identity ở mức cần thiết.
- Số request, quota, latency và mức tiêu thụ tài nguyên.
- Lý do từ chối, key expired/revoked hoặc xác minh thất bại.
- Thay đổi trạng thái, scope, owner, expiry và rotation.

Không ghi giá trị key, header xác thực đầy đủ hoặc query string chứa secret. Redaction phải được kiểm tra trên gateway, reverse proxy, application log, APM, distributed tracing, error reporting và CI/CD.

Các dấu hiệu cần điều tra:

- Key được dùng từ ASN, IP, region hoặc workload chưa từng xuất hiện.
- Một key bắt đầu gọi endpoint hoặc scope chưa từng dùng.
- Tốc độ request, số lỗi xác thực hoặc mức tiêu thụ quota tăng bất thường.
- Key tiếp tục được dùng sau khi tích hợp được cho là đã ngừng.
- Một key được chia sẻ giữa nhiều ứng dụng hoặc môi trường ngoài thiết kế.
- Key có quyền quản trị nhưng chỉ được dự kiến dùng cho đọc dữ liệu.
- Nhiều key được tạo trong thời gian ngắn hoặc owner thay đổi bất thường.

Khi có dấu hiệu key bị lộ, ưu tiên xác định phạm vi quyền, thu hồi hoặc xoay vòng key, kiểm tra hoạt động đã thực hiện và đánh giá secret liên quan. Không chỉ xóa key khỏi repository mà để key cũ tiếp tục hợp lệ ở server.

## 13. Quy trình review API key có kiểm soát

Một đợt review có thể thực hiện theo các bước:

1. **Chốt phạm vi:** xác định tổ chức, tài khoản, API provider, môi trường, repository và hệ thống quản lý secret thuộc phạm vi được phép.
2. **Thu thập danh mục:** lấy key ID, owner, consumer, scope, trạng thái và hạn dùng từ hệ thống quản lý chính thức.
3. **Đối chiếu nơi sử dụng:** tìm reference trong IaC, pipeline, cấu hình runtime và deployment; không in secret ra màn hình hoặc log.
4. **Đánh giá quyền:** so sánh scope hiện tại với nhu cầu nghiệp vụ và xác định quyền không được dùng.
5. **Đánh giá phơi lộ:** xác định key có nằm trong frontend, mobile, repository, artifact, image, log hoặc ticket không.
6. **Kiểm tra vòng đời:** xác minh owner, last-used, expiry, rotation, revocation và quy trình ứng phó khi lộ.
7. **Ưu tiên xử lý:** giới hạn quyền, chuyển secret vào vault, tạo key mới, thu hồi key cũ hoặc thay thế bằng workload identity/token ngắn hạn.
8. **Xác minh sau thay đổi:** kiểm tra client hợp lệ vẫn hoạt động và key cũ bị từ chối; cập nhật inventory cùng bằng chứng.

Các thao tác kiểm tra cần tuân thủ quyền truy cập đã được cấp. Không thử key tìm thấy trong repository bằng cách gọi API thật nếu chưa có phê duyệt và môi trường thử nghiệm. Không tải secret hàng loạt về máy cá nhân để lập danh mục.

## 14. Ví dụ: thu hẹp quyền của key tích hợp báo cáo

Một job hàng đêm xuất báo cáo doanh thu cho một workspace. Ban đầu, job dùng API key có quyền quản trị toàn bộ tài khoản nhà cung cấp. Key được lưu trong biến môi trường của runner CI/CD và có thể đọc được bởi nhiều pipeline.

Review phát hiện ba vấn đề: quyền quá rộng, phạm vi sử dụng không giới hạn ở một workspace và key không có ngày review. Nhóm có thể xử lý như sau:

- Tạo key mới riêng cho job production.
- Chỉ cấp quyền đọc endpoint báo cáo cần thiết và giới hạn ở workspace mục tiêu.
- Lưu secret trong secret manager, chỉ cấp quyền đọc cho workload chạy job.
- Cập nhật pipeline để lấy secret lúc chạy và redaction header xác thực.
- Xác minh job tạo báo cáo thành công bằng key mới.
- Thu hồi key quản trị cũ sau khi xác nhận không còn consumer hợp lệ.
- Rà soát log và lịch sử sử dụng của key cũ trong thời gian có thể đã bị phơi lộ.
- Cập nhật inventory, owner và ngày review tiếp theo.

Kết quả là nếu runner bị xâm phạm, key chỉ cho phép đọc một nhóm báo cáo thay vì quản trị toàn bộ tài khoản. Việc giới hạn quyền không loại bỏ mọi rủi ro của runner, nhưng giảm phạm vi ảnh hưởng của credential.

## 15. Checklist kiểm thử và xác minh

Kiểm thử trong môi trường staging hoặc tài khoản thử nghiệm, dùng key giả hoặc key có scope giới hạn. Không thử nghiệm bằng key production thật nếu chưa có phạm vi và phê duyệt.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Key hợp lệ, còn hiệu lực và đúng scope | Request được chấp nhận nếu các điều kiện khác phù hợp |
| Key thiếu, sai hoặc bị sửa | Request bị từ chối với phản hồi không tiết lộ thông tin nội bộ |
| Key hết hạn hoặc đã thu hồi | Không thể truy cập API |
| Key chỉ có quyền đọc gọi endpoint ghi | Bị từ chối ở tầng authorization |
| Key của workspace A truy cập workspace B | Bị từ chối |
| Key dùng trên môi trường không được cấp | Bị từ chối theo policy nếu môi trường được ràng buộc |
| Key vượt quota/rate limit | Bị giới hạn theo chính sách và có telemetry |
| Key mới sau rotation | Client hợp lệ hoạt động với key mới |
| Key cũ sau rotation/revocation | Bị từ chối sau thời gian chuyển tiếp đã quy định |
| Log và trace | Không chứa secret hoặc header xác thực đầy đủ |
| Key trong frontend bundle/repository | Không có secret key; public key được xác nhận là loại được phép công khai |
| Redirect hoặc proxy forwarding | Credential không bị chuyển đến hostname không tin cậy |

Sau kiểm thử, xác minh cả đường thành công và đường bị từ chối. Ghi lại key ID thử nghiệm, scope, endpoint, thời điểm và kết quả; không lưu giá trị key trong bằng chứng.

## 16. Sai lầm thường gặp

- **Coi API key là danh tính người dùng:** key thường đại diện cho ứng dụng hoặc tích hợp; không thể tự quy hành động về một cá nhân.
- **Dùng một key cho nhiều dịch vụ:** làm tăng phạm vi ảnh hưởng và khó thu hồi có chọn lọc.
- **Cấp quyền quản trị cho tích hợp chỉ cần đọc:** biến key bị lộ thành đường truy cập rộng.
- **Nhúng secret vào frontend hoặc mobile app:** người dùng có thể trích xuất secret từ client.
- **Đưa key vào query string:** làm secret dễ xuất hiện trong URL log, history và telemetry.
- **Lưu key thô trong cơ sở dữ liệu hoặc repository:** tăng tác động khi nơi lưu trữ bị truy cập trái phép.
- **Dùng hash mật khẩu cho key ngẫu nhiên hoặc dùng hash nhanh cho mật khẩu:** nhầm lẫn hai loại dữ liệu và yêu cầu bảo vệ.
- **Không có owner hoặc expiry:** key tồn tại sau khi tích hợp kết thúc.
- **Rotation nhưng không thu hồi key cũ:** hai key cùng hoạt động vô thời hạn làm mất ý nghĩa của xoay vòng.
- **Chỉ kiểm tra key hợp lệ:** bỏ qua authorization theo endpoint, tenant và tài nguyên.
- **Tin IP allowlist là đủ:** IP không thay thế xác thực, quyền và giám sát.
- **Ghi header xác thực vào log:** tạo thêm nơi rò rỉ secret.
- **Chỉ xóa secret khỏi source code:** key đã lộ vẫn có thể hoạt động cho đến khi server thu hồi.

## 17. Tự kiểm tra

1. API key thường đại diện cho ai hoặc thành phần nào, và vì sao không nên dùng key dùng chung để thay thế danh tính người dùng?
2. Vì sao xác thực key thành công vẫn cần kiểm tra scope, tenant và quyền của từng endpoint?
3. Vì sao có thể lưu hash SHA-256 của API key ngẫu nhiên có entropy cao nhưng không nên dùng SHA-256 đơn thuần để lưu mật khẩu?
4. Những rủi ro nào xuất hiện khi đặt secret key trong frontend bundle hoặc query string?
5. Một quy trình rotation an toàn cần xác minh những gì trước khi thu hồi key cũ?
6. Khi phát hiện key bị lộ trong repository, vì sao chỉ xóa commit hoặc file là chưa đủ?
7. Inventory cần những trường nào để nhóm vận hành biết key thuộc ai, có quyền gì và được dùng ở đâu?

Khi trả lời được các câu hỏi này, bạn có thể xem API key như một tài sản danh tính có vòng đời và phạm vi quyền cụ thể: phát hiện nơi sử dụng, xác định owner, giới hạn quyền, bảo vệ secret, kiểm soát request, xoay vòng và thu hồi có bằng chứng. Quản lý API key tốt giúp giảm đường truy cập không cần thiết và giới hạn tác động nếu một tích hợp hoặc workload bị xâm phạm.
