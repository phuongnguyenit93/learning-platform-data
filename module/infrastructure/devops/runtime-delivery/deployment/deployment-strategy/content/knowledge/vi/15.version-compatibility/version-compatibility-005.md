# Kiểm tra phiên đăng nhập hoặc token do phiên bản mới tạo có đọc được ở bản cũ

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, khả năng tương thích phiên đăng nhập và token là điều kiện quan trọng khi nhiều phiên bản ứng dụng cùng chạy trong Rolling Update, Canary hoặc Blue-Green. Một phiên bản mới có thể tạo session hoặc token theo định dạng mới; nếu phiên bản cũ không đọc, xác minh hoặc xử lý được dữ liệu đó, request tiếp theo có thể thất bại khi load balancer chuyển người dùng sang instance cũ. Tình huống tương tự xảy ra khi rollback: phiên bản cũ được khởi động lại nhưng session đã được phiên bản mới tạo trong thời gian phát hành vẫn còn hiệu lực.

Vì vậy, cần kiểm tra rõ câu hỏi: **session hoặc token được tạo bởi phiên bản mới có được phiên bản cũ chấp nhận và xử lý đúng, an toàn hay không?** Việc kiểm tra phải bao gồm định dạng lưu trữ, cookie, claim, chữ ký, khóa mã hóa, trạng thái thu hồi, thời hạn và các thay đổi về quyền. Chỉ xác minh rằng token mới được phiên bản mới đọc thành công là chưa đủ.

## 1. Vì sao session và token có thể hỏng khi đổi phiên bản?

Một phiên đăng nhập có thể đi qua nhiều thành phần và tồn tại lâu hơn một lần deploy:

1. Người dùng đăng nhập qua phiên bản `v2`.
2. `v2` tạo cookie hoặc token, đồng thời có thể ghi session vào Redis, database hoặc session store.
3. Load balancer chuyển request tiếp theo đến instance `v1`.
4. `v1` nhận cookie/token và đọc session để xác thực người dùng.
5. Nếu cấu trúc, claim, thuật toán chữ ký, khóa hoặc quy tắc nghiệp vụ không tương thích, `v1` có thể từ chối session hoặc hiểu sai quyền của người dùng.

Điều này thường xuất hiện trong các tình huống:

- Rolling Update có Pod cũ và mới cùng phục vụ.
- Canary chỉ chuyển một phần request đến phiên bản mới; request sau đó có thể quay lại stable.
- Blue-Green giữ hai môi trường cùng chạy và có thể chuyển traffic về môi trường cũ.
- Rollback sau khi phiên bản mới đã phát hành cookie, access token, refresh token hoặc ghi session mới.
- Worker hoặc API gateway ở phiên bản cũ đọc dữ liệu xác thực do service mới tạo.

Sticky session có thể giảm khả năng request đi qua nhiều phiên bản, nhưng không giải quyết vấn đề tương thích. Người dùng có thể đổi node, mất kết nối, bị failover hoặc quay lại phiên bản cũ sau rollback. Hãy thiết kế session/token tương thích ngay cả khi request được phục vụ bởi bất kỳ phiên bản nào còn nằm trong phạm vi hỗ trợ.

Trong bốn chiến lược của module, Rolling Update và Canary tạo tình huống hai phiên bản cùng xử lý request; Blue-Green có thể chuyển traffic về môi trường trước; còn Recreate vẫn cần kiểm tra session/token cũ khi phiên bản mới khởi động hoặc khi rollback. Dù cách thay workload khác nhau, session và token thường tồn tại lâu hơn một lần triển khai nên hợp đồng dữ liệu xác thực phải được duy trì qua toàn bộ cửa sổ phát hành và khôi phục.

## 2. Phân biệt backward compatibility và forward compatibility

Trong giai đoạn chuyển tiếp, hai chiều tương thích đều quan trọng:

- **Backward compatibility:** phiên bản mới đọc và xử lý được session/token do phiên bản cũ tạo.
- **Forward compatibility:** phiên bản cũ đọc và xử lý được session/token do phiên bản mới tạo. Đây là chiều tương thích quan trọng khi mixed-version hoặc rollback.

Với rollout có hai phiên bản cùng tồn tại, cần kiểm tra cả hai chiều. Khi rollback, forward compatibility đặc biệt quan trọng vì phiên bản cũ có thể phải xử lý session/token đã được phiên bản mới tạo trong thời gian phát hành.

| Nơi tạo dữ liệu | Nơi đọc dữ liệu | Câu hỏi kiểm tra |
|---|---|---|
| `v1` | `v1` | Luồng hiện tại còn hoạt động đúng không? Đây là baseline |
| `v1` | `v2` | Phiên bản mới có đọc được session/token cũ trong lúc rollout không? |
| `v2` | `v2` | Phiên bản mới có đọc được dữ liệu do chính nó tạo không? |
| `v2` | `v1` | Phiên bản cũ có đọc được dữ liệu mới khi mixed-version hoặc rollback không? |

Không nên chỉ kiểm tra ba ô đầu. Ô `v2 → v1` là phép thử trực tiếp cho yêu cầu của bài học.

## 3. Xác định session/token đang được lưu và truyền ở đâu

Trước khi kiểm tra tương thích, lập bản đồ các thành phần tham gia xác thực:

| Thành phần | Ví dụ | Rủi ro khi đổi phiên bản |
|---|---|---|
| Browser cookie | Session ID, JWT, cookie được ký hoặc mã hóa | Tên, format, thuộc tính, thuật toán, key hoặc payload thay đổi |
| Server-side session store | Redis, database, distributed cache | Schema, serialization, key prefix, TTL hoặc kiểu dữ liệu thay đổi |
| Access token | JWT hoặc opaque token | Claim mới, audience/issuer, scope, signing key hoặc introspection thay đổi |
| Refresh token | Token dài hạn hoặc token rotation family | Trạng thái đã dùng, token family, reuse detection hoặc hash format khác |
| CSRF token | Token gắn với session/cookie | Cách sinh, ký, liên kết session hoặc kiểm tra thay đổi |
| Gateway/service mesh | Token validation, JWKS cache, auth policy | Cache khóa, issuer/audience hoặc policy giữa các phiên bản không đồng nhất |
| Signing/encryption keys | HMAC secret, private/public key, encryption key | Key ID, thuật toán, thời gian overlap hoặc quyền truy cập key không tương thích |

Một hệ thống có thể dùng cookie chỉ chứa session ID, trong khi dữ liệu session nằm ở Redis; hệ thống khác có thể chứa JWT trong cookie; cũng có hệ thống mã hóa toàn bộ session payload ở client. Cần kiểm tra đúng kiến trúc đang dùng, không giả định mọi session đều là JWT hoặc mọi token đều được lưu trong database.

## 4. Tương thích định dạng server-side session

### 4.1. Schema và serialization

Session store thường chứa các trường như:

```json
{
  "schema_version": 1,
  "user_id": "user_123",
  "issued_at": "2026-11-30T10:00:00Z",
  "expires_at": "2026-11-30T18:00:00Z",
  "roles": ["customer"],
  "locale": "vi-VN"
}
```

Giả sử `v2` bổ sung `device_trust`, thay `roles` bằng cấu trúc object, hoặc đổi timestamp từ số nguyên sang chuỗi. Nếu `v1` dùng parser cứng hoặc giả định trường luôn có mặt, session do `v2` tạo có thể khiến `v1` lỗi khi deserialize.

Các quy tắc tương thích nên áp dụng:

- Khi thêm field, phiên bản cũ phải bỏ qua field chưa biết nếu field đó không cần thiết cho quyết định bảo mật.
- Field mới nên có giá trị mặc định rõ ràng khi đọc session cũ.
- Không đổi kiểu dữ liệu hoặc ý nghĩa của field đang dùng nếu phiên bản cũ còn cần đọc.
- Không xóa hoặc đổi tên field trước khi tất cả phiên bản cũ đã ngừng sử dụng.
- Serializer nên xử lý field thiếu, field thừa và giá trị null một cách có chủ đích.
- Nếu dùng enum, phiên bản cũ cần có cách xử lý giá trị mới an toàn; không tự động ánh xạ trạng thái không biết thành quyền cao hơn.

### 4.2. Version hóa schema

Có thể thêm `schema_version` để parser biết cách đọc cấu trúc session. Tuy nhiên, chỉ thêm version không tự tạo tương thích. Phiên bản cũ vẫn cần hiểu các version mới hoặc có cơ chế chuyển đổi được kiểm thử.

Ví dụ chiến lược:

1. `v1` đọc schema 1.
2. `v2` được phát hành với khả năng đọc schema 1 và 2, nhưng ban đầu vẫn ghi schema 1.
3. Sau khi xác nhận mọi instance có thể đọc schema 2 hoặc phiên bản cũ đã được loại bỏ, mới bật ghi schema 2.
4. Chỉ loại bỏ hỗ trợ schema 1 sau khi hết thời gian rollback và session schema cũ đã hết hạn hoặc được migrate.

Nếu yêu cầu rollback về `v1`, không bật ghi schema 2 cho đến khi `v1` có thể đọc schema 2 hoặc đã xác nhận không còn session schema 2 nào cần được xử lý trong thời gian rollback.

### 4.3. TTL và key namespace

Thay đổi session key prefix, Redis database, namespace hoặc TTL có thể khiến phiên bản cũ không tìm thấy session dù payload vẫn tương thích. Cần kiểm tra:

- Cả hai phiên bản dùng đúng store, namespace và key format trong thời gian chuyển tiếp.
- TTL của session không bị rút ngắn ngoài dự kiến.
- Phiên bản cũ có thể đọc session được tạo ở region hoặc node khác.
- Cache eviction hoặc serialization failure không làm session bị mất hàng loạt.
- Migration session có thể chạy lại an toàn và không làm mất dữ liệu đang hoạt động.

## 5. Tương thích cookie, JWT và opaque token

### 5.1. Cookie chứa session ID hoặc payload

Cookie có thể chứa một ID tham chiếu đến session store hoặc một payload đã ký/mã hóa. Khi thay đổi cookie, kiểm tra:

- Tên cookie, domain, path và thuộc tính `Secure`, `HttpOnly`, `SameSite`.
- Cách serialize payload và thứ tự/định dạng các field.
- Thuật toán ký hoặc mã hóa.
- Key ID và khóa mà phiên bản cũ dùng để xác minh/giải mã.
- Thời hạn, cách refresh và cách thu hồi cookie.

Đổi tên cookie có thể khiến `v1` không nhận thấy cookie mới dù nội dung bên trong hoàn toàn hợp lệ. Nếu cần đổi tên, có thể triển khai giai đoạn đọc cả tên cũ và mới trước khi chuyển ghi, nhưng cần tránh tạo hai session độc lập hoặc làm tăng bề mặt tấn công.

### 5.2. JWT và claim

JWT thường có header, payload và chữ ký. Khi `v2` tạo JWT mới, `v1` cần xác minh đúng chữ ký và xử lý các claim cần thiết.

Các trường cần kiểm tra:

- `iss` (issuer): phiên bản cũ có tin cậy issuer của token mới không?
- `aud` (audience): token có được phát hành cho đúng service/resource không?
- `sub`: định danh subject có cùng ý nghĩa và format không?
- `exp`, `nbf`, `iat`: thời gian hết hạn, thời điểm có hiệu lực và thời điểm phát hành có được xử lý thống nhất không?
- `scope`, `roles`, `permissions`: cách biểu diễn quyền có thay đổi không?
- `kid`: phiên bản cũ có thể lấy đúng public key hoặc secret tương ứng không?
- Claim tùy chỉnh: phiên bản cũ có bỏ qua claim không biết một cách an toàn không?

Việc thêm claim không quan trọng thường có thể tương thích nếu parser bỏ qua claim không biết. Nhưng nếu `v2` thêm claim bắt buộc để giảm quyền hoặc ràng buộc tenant, `v1` không hiểu claim đó có thể đưa ra quyết định authorization sai. Trong trường hợp này, không được coi việc bỏ qua claim là tương thích an toàn; cần giữ nguyên quy tắc quyền mà cả hai phiên bản hiểu, hoặc không phát hành token mới cho đến khi phiên bản cũ đã được loại bỏ.

Không nới lỏng kiểm tra chữ ký, issuer, audience, thời hạn hoặc thuật toán để “làm cho token mới đọc được ở bản cũ”. Tuyệt đối không chấp nhận `alg=none`, không tự động tin thuật toán lấy từ token và không bỏ qua lỗi xác minh chữ ký. Tương thích phải được đạt bằng quản lý khóa và hợp đồng token đúng cách, không bằng cách hạ thấp xác thực.

### 5.3. Opaque access token và introspection

Opaque token thường là chuỗi ngẫu nhiên; resource server gọi authorization server hoặc introspection endpoint để biết trạng thái, subject, scope và thời hạn. Cần xác minh:

- Phiên bản cũ gọi được endpoint introspection đang hoạt động.
- Response schema mới vẫn có các field mà phiên bản cũ yêu cầu.
- Field mới được xử lý theo chính sách an toàn.
- Cache introspection và thời gian thu hồi không khiến token bị chấp nhận quá lâu.
- Service cũ có quyền và credential phù hợp để xác minh token.

Nếu `v2` thay endpoint hoặc response schema, giữ endpoint cũ và response tương thích trong suốt thời gian mixed-version/rollback.

### 5.4. Refresh token rotation

Refresh token thường có vòng đời dài và có thể được xoay vòng mỗi lần sử dụng. Nếu `v2` thay cấu trúc token family, trạng thái đã dùng hoặc cách lưu hash, `v1` có thể từ chối refresh token mới hoặc không phát hiện được token bị reuse.

Cần kiểm tra:

- `v1` có nhận diện refresh token do `v2` tạo không?
- Token family ID, parent/child relationship và trạng thái rotation có cùng ý nghĩa không?
- Việc refresh đồng thời từ hai thiết bị có tạo race condition không?
- Reuse detection và revocation có hoạt động nhất quán giữa hai phiên bản không?
- Rollback có làm mất trạng thái rotation hoặc vô tình chấp nhận lại token đã bị thu hồi không?

## 6. Quản lý signing key và encryption key khi đổi phiên bản

Một lỗi phổ biến là `v2` bắt đầu ký token bằng key mới trong khi `v1` chỉ biết key cũ. Người dùng đăng nhập qua `v2` thành công, nhưng request tiếp theo đi đến `v1` bị trả 401 vì không xác minh được chữ ký.

### 6.1. Quy trình xoay khóa an toàn

Với asymmetric signing (ví dụ private key ký và public key xác minh), trình tự thường là:

1. Phân phối public key mới và `kid` đến tất cả verifier đang chạy, bao gồm `v1`.
2. Xác nhận các verifier đã tải và tin cậy public key mới; kiểm tra JWKS cache và thời gian refresh.
3. Chuyển signer sang private key mới, nhưng tiếp tục công bố public key cũ trong thời gian token cũ còn hiệu lực.
4. Theo dõi xác minh token từ cả hai key trên tất cả phiên bản.
5. Chỉ loại bỏ public key cũ khi token ký bằng key cũ đã hết hạn/được thu hồi và không còn verifier cần dùng.

Với HMAC, các phiên bản cần chia sẻ secret xác minh/ký tương ứng. Secret phải được phân phối qua secret manager, giới hạn quyền đọc và không ghi vào image, manifest hoặc log. Nếu dùng nhiều key, cần có key ID hoặc cơ chế lựa chọn key rõ ràng; không thử hàng loạt key tùy tiện làm tăng rủi ro và chi phí.

### 6.2. Encryption key cho cookie/session

Nếu cookie hoặc session payload được mã hóa, phiên bản cũ phải có khả năng giải mã dữ liệu được mã hóa bởi key mới trong thời gian tương thích. Có thể dùng mô hình encrypt-with-new, decrypt-with-old-and-new trong giai đoạn chuyển tiếp, nhưng chỉ khi implementation hỗ trợ và quy trình quản lý key được kiểm soát.

Không loại bỏ key giải mã cũ trước khi cookie/session được mã hóa bằng key đó hết hạn hoặc được chuyển đổi. Cũng không giữ key cũ vô thời hạn; đặt thời điểm loại bỏ và xác minh không còn dữ liệu cần giải mã bằng key đó.

## 7. Quy trình Expand-Migrate-Contract cho session và token

Một quy trình an toàn tách việc triển khai khả năng đọc khỏi việc bắt đầu ghi định dạng mới.

1. **Expand — mở rộng khả năng đọc:** phát hành phiên bản có thể đọc cả định dạng cũ và mới; giữ nguyên đường ghi cũ.
2. **Deploy readers — cập nhật consumer:** triển khai parser, verifier và key mới đến mọi service/region cần đọc token/session.
3. **Verify — xác minh:** kiểm thử chéo `v1 → v2` và `v2 → v1`, xác minh key, claim, TTL, revocation và fallback.
4. **Switch writers — chuyển bên ghi:** chỉ sau khi mọi reader cần thiết đã tương thích mới cho phép `v2` ghi schema/claim/token format mới.
5. **Observe — quan sát:** theo dõi lỗi parse, 401/403, session lookup miss, refresh failure và tỷ lệ đăng xuất bất thường.
6. **Contract — loại bỏ định dạng cũ:** sau khi hết thời gian rollback, hết hạn session/token cũ và xác nhận không còn consumer cũ, mới xóa hỗ trợ format cũ hoặc key cũ.

Nếu vẫn cần rollback về `v1`, bước chuyển writer phải được hoãn cho đến khi `v1` đọc được định dạng mới. Một lựa chọn khác là giữ khả năng ghi định dạng cũ trong toàn bộ cửa sổ rollback, dù `v2` đã có code hỗ trợ định dạng mới.

## 8. Ma trận kiểm thử tương thích phiên bản

Kiểm thử cần tạo dữ liệu thật bằng một phiên bản rồi đưa sang phiên bản còn lại để đọc. Không chỉ tạo JSON giả theo suy đoán vì có thể bỏ sót chữ ký, cookie attributes, serialization hoặc trạng thái store.

| Phiên bản tạo | Phiên bản đọc | Kết quả mong đợi | Mục đích |
|---|---|---|---|
| `v1` | `v1` | Thành công | Baseline |
| `v1` | `v2` | Thành công, giữ nguyên subject/quyền/TTL | Backward compatibility |
| `v2` | `v2` | Thành công | Luồng mới tự đọc được |
| `v2` | `v1` | Thành công và không nâng quyền | Forward compatibility, trọng tâm rollback |

Mỗi ô nên có các trường hợp:

- Session mới tạo, session cũ còn hiệu lực và session gần hết hạn.
- User có một role, nhiều role, không có role và role mới chưa được phiên bản cũ biết.
- Cookie thiếu, sai chữ ký, hết hạn, bị thu hồi hoặc bị chỉnh sửa.
- JWT ký bằng key cũ và key mới, `kid` hợp lệ/không tồn tại, issuer/audience không đúng.
- Claim tùy chỉnh được thêm, bị thiếu hoặc có kiểu dữ liệu thay đổi.
- Refresh token mới, refresh token đã dùng, token family bị thu hồi và hai request refresh đồng thời.
- Session store mất kết nối, cache stale hoặc dữ liệu deserialize lỗi.
- Request được chuyển qua nhiều Pod/region, không dựa vào sticky session.

Kết quả không chỉ là HTTP 200. Cần xác nhận đúng subject, tenant, scope, role, expiry và trạng thái thu hồi. Một phiên bản cũ đọc được token nhưng vô tình cấp thêm quyền là lỗi bảo mật nghiêm trọng.

## 9. Kiểm thử trong Rolling Update, Canary và Blue-Green

### 9.1. Rolling Update

Trong khi `v1` và `v2` cùng chạy, tạo session ở Pod `v2`, sau đó gửi request tiếp theo đến Pod `v1`. Lặp lại theo chiều ngược lại. Không dùng sticky session trong bài test tương thích vì nó có thể che giấu lỗi mixed-version.

### 9.2. Canary

Một người dùng có thể được định tuyến đến canary ở request đăng nhập rồi đến stable ở request tiếp theo. Kiểm tra assignment và routing không làm session/token mất hiệu lực. Đo riêng 401/403, parse error, refresh failure và tỷ lệ login lại theo version.

### 9.3. Blue-Green

Tạo session/token ở Green, chuyển route về Blue và xác minh Blue đọc được. Tiếp tục tạo session ở Blue rồi chuyển sang Green để kiểm tra chiều còn lại. Nếu hai môi trường dùng chung store hoặc key, xác nhận cấu hình đồng nhất và không có cache JWKS/session bị lệch.

### 9.4. Rollback

Diễn tập rollback sau khi `v2` đã tạo session/token mới và đã có request refresh hoặc thay đổi trạng thái session. Kiểm tra phiên bản cũ đọc được dữ liệu mới, thu hồi token đúng cách và không tái sử dụng refresh token đã bị đánh dấu consumed. Đừng chỉ rollback trước khi có người dùng đăng nhập vào `v2`; tình huống đó không kiểm tra được rủi ro thực tế.

## 10. Ví dụ thực hành: JWT mới phải được phiên bản cũ xác minh

Giả sử `v1` ký JWT bằng key có `kid: key-2025`, còn `v2` chuẩn bị chuyển sang `kid: key-2026`. Nếu `v2` phát token mới trước khi `v1` biết public key mới, request tiếp theo có thể bị từ chối ở Pod cũ.

**Bước 1 — Chuẩn bị verifier.** Cập nhật cấu hình/JWKS để `v1` và `v2` đều biết public key `key-2025` và `key-2026`. Chờ tất cả instance tải key mới; kiểm tra cache refresh và log xác minh.

**Bước 2 — Kiểm thử chéo.** Tạo token bằng signer `v2` với `kid: key-2026`, sau đó gửi đến endpoint xác minh của cả `v2` và `v1`. Xác nhận cả hai kiểm tra chữ ký, `iss`, `aud`, `exp`, `nbf`, `sub` và quyền như nhau.

**Bước 3 — Chuyển signer.** Chỉ sau khi tất cả verifier đã nhận key mới, chuyển `v2` sang ký bằng `key-2026`. Giữ public key `key-2025` để xác minh token cũ trong suốt thời gian token đó còn hiệu lực.

**Bước 4 — Diễn tập rollback.** Tạo token bằng `v2`, sau đó route request sang `v1`. Nếu `v1` xác minh thành công và authorization không thay đổi ngoài dự kiến, tiếp tục kiểm tra refresh và revocation. Nếu thất bại, dừng chuyển signer hoặc đưa traffic về phiên bản ổn định; không tắt kiểm tra chữ ký để khắc phục tạm.

**Bước 5 — Kết thúc vòng đời key cũ.** Chỉ loại `key-2025` sau khi token ký bằng key đó đã hết hạn hoặc được thu hồi, cache verifier đã cập nhật và không còn quy trình rollback cần xác minh token cũ.

## 11. Quan sát và cảnh báo sau khi phát hành

Tách metric theo phiên bản tạo token và phiên bản đọc token nếu có thể. Một số chỉ số cần theo dõi:

| Chỉ số | Dấu hiệu bất thường |
|---|---|
| Login success/failure theo version | Người dùng đăng nhập được ở `v2` nhưng thất bại ở `v1` |
| Token verification failure theo `kid`/algorithm | Verifier cũ không biết key hoặc thuật toán mới |
| Session deserialize error | Schema mới không được parser cũ hỗ trợ |
| Session lookup miss | Key prefix, namespace hoặc store khác nhau |
| 401/403 theo version/region | Mixed-version làm xác thực hoặc quyền không nhất quán |
| Refresh failure/reuse detection | Token rotation hoặc token family không tương thích |
| Unexpected logout | Cookie/session bị từ chối hoặc mất sau chuyển traffic |
| Revocation propagation delay | Token đã thu hồi vẫn được chấp nhận ở một số instance |

Không ghi nguyên token, cookie hoặc session payload vào log/metric. Dùng request ID, `kid`, schema version và mã lỗi đã chuẩn hóa để chẩn đoán. Cảnh báo khi tỷ lệ lỗi xác thực tăng so với baseline, nhưng phân biệt lỗi token hết hạn bình thường với lỗi xác minh do phiên bản.

## 12. Checklist trước khi mở rộng rollout

- [ ] Đã lập bản đồ cookie, session store, access token, refresh token, CSRF token và key liên quan.
- [ ] Đã xác định phiên bản cũ và mới có thể cùng đọc/ghi các định dạng nào.
- [ ] Đã kiểm thử session/token do `v2` tạo được `v1` đọc trong mixed-version và rollback.
- [ ] Đã kiểm thử chiều `v1 → v2` để bảo đảm backward compatibility.
- [ ] Schema có version hoặc quy tắc thêm field tương thích; parser xử lý field thiếu/thừa an toàn.
- [ ] Cookie name/attributes, JWT claim, issuer/audience và token TTL không bị thay đổi ngoài kế hoạch.
- [ ] Signing/encryption key mới đã được phân phối đến verifier cũ trước khi signer bắt đầu sử dụng.
- [ ] Key cũ được giữ đủ lâu cho token còn hiệu lực và cửa sổ rollback.
- [ ] Refresh rotation, revocation và concurrent refresh đã được kiểm thử chéo.
- [ ] Test không phụ thuộc sticky session; request được chuyển qua nhiều instance/region.
- [ ] Dashboard có metric login, 401/403, parse error, key ID, session lookup và refresh theo version.
- [ ] Có kế hoạch dừng rollout, giữ writer format cũ hoặc rollback nếu phiên bản cũ không đọc được dữ liệu mới.
- [ ] Chỉ contract/xóa format và key cũ sau khi hết cửa sổ rollback và dữ liệu cũ không còn cần thiết.

Tương thích phiên đăng nhập và token cần được kiểm chứng bằng dữ liệu do phiên bản mới thực sự tạo ra rồi chuyển đến phiên bản cũ đọc. Khi cả hai phiên bản có thể xác minh đúng danh tính, quyền, thời hạn và trạng thái thu hồi, nhóm mới có cơ sở an toàn để tiếp tục Rolling Update, Canary, Blue-Green hoặc rollback. Không đánh đổi kiểm tra bảo mật để đạt tương thích; hãy điều chỉnh schema, reader, key distribution và thứ tự chuyển writer trước khi mở rộng phát hành.
