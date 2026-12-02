# Diễn tập xoay khóa và kiểm tra JWT còn hạn

Khi đổi khóa ký của Keycloak, các JWT đã phát hành không tự được ký lại. Một API vẫn cần xác minh token cũ trong thời gian chuyển tiếp của đợt xoay định kỳ, đồng thời phải học được khóa mới để xử lý token mới. Nếu loại khóa cũ quá sớm hoặc ứng dụng giữ một khóa công khai cố định, đăng nhập có thể vẫn thành công nhưng các yêu cầu API bắt đầu bị từ chối.

Bài thực hành này thuộc chương **Thực hành tổng hợp**. Bạn thực hiện một đợt chuyển khóa ký K1 sang K2 trong realm thử nghiệm, kiểm tra JWT cũ còn hạn, quan sát JWKS và bộ nhớ đệm khóa ở API, rồi phân biệt quy trình định kỳ với ứng phó khi nghi khóa riêng bị lộ. Nội dung áp dụng cho mọi ngôn ngữ và nền tảng tích hợp Keycloak.

## 1. Mục tiêu và phạm vi diễn tập

Bài tập trung vào **access token JWT được ký bất đối xứng**, sử dụng cùng một thuật toán trong suốt đợt chuyển khóa. Ví dụ dùng RS256 để dễ theo dõi. Không đổi thuật toán, issuer, audience và mô hình quyền cùng lúc với thay khóa, vì như vậy khó xác định nguyên nhân khi kiểm thử thất bại.

Kết quả cần đạt:

1. Token T1 được ký bằng K1 trước khi chuyển khóa và được API chấp nhận đúng hợp đồng.
2. Token T2 được ký bằng K2 sau khi chuyển khóa và được API chấp nhận.
3. Trong giai đoạn chồng lấn, T1 còn hợp lệ vẫn được chấp nhận, nếu không có lý do thu hồi khác.
4. T1 hết hạn bị từ chối dù khóa công khai K1 còn được công bố hoặc nằm trong cache.
5. API có cache cũ cập nhật được khóa mới theo chính sách đã công bố.
6. K1 chỉ được loại bỏ trong đợt định kỳ khi đáp ứng tiêu chí giữ khóa đã xác định.
7. Có quy trình riêng để ngừng tin khóa nghi lộ tại các bên xác minh.

Không dùng bài này để thay chứng thư TLS, client secret hoặc khóa riêng của client authentication. Đó là các loại bí mật khác, có bên sử dụng và quy trình thay đổi riêng.

## 2. Các thành phần phải phân biệt

| Thành phần | Chức năng | Điều cần kiểm tra |
| --- | --- | --- |
| Khóa riêng ký của realm | Keycloak tạo chữ ký token | Không xuất ra client hoặc lưu trong bằng chứng bài tập |
| Khóa công khai | API xác minh chữ ký | Phải lấy từ nguồn tin cậy và phù hợp với thuật toán |
| `kid` trong JOSE header | Gợi ý chọn khóa trong tập khóa | Không tự chứng minh khóa hoặc token đáng tin |
| `alg` trong JOSE header | Cho biết thuật toán được khai báo | Phải nằm trong danh sách thuật toán phía API cho phép |
| JWKS | Tập JWK được công bố cho bên nhận | Có thể chứa nhiều khóa, cần lọc đúng mục đích và loại khóa |
| Cache JWKS của API | Giảm số lần tải tập khóa | Có chính sách cập nhật, giới hạn độ cũ và xử lý khóa chưa biết |
| `exp` của token | Giới hạn thời điểm chấp nhận token | Phải được kiểm tra độc lập với chữ ký |

JWK và JWK Set được định nghĩa trong [RFC 7517](https://www.rfc-editor.org/rfc/rfc7517.html). Tập JWKS chứa khóa công khai không có nghĩa mọi token tham chiếu tới một `kid` trong đó đều hợp lệ; vẫn phải xác minh chữ ký và toàn bộ quy tắc token.

Một token “còn hạn” chỉ mới đáp ứng một phần điều kiện. Token có thể còn thời gian nhưng sai issuer, sai audience, thiếu quyền, bị thu hồi theo cơ chế của hệ thống hoặc tham chiếu tới khóa không còn được tin cậy.

## 3. Chuẩn bị môi trường và hợp đồng kiểm thử

### 3.1. Các đối tượng thử nghiệm

Tạo realm riêng `rotation-lab`, client lấy token và resource server `rotation-api`. Chọn một trong hai luồng cấp token đã được cấu hình đúng:

- Authorization Code với PKCE nếu muốn kiểm tra tích hợp người dùng.
- Client Credentials nếu chỉ muốn tạo access token cho diễn tập khóa.

Bài không cần mật khẩu người dùng thật. API cung cấp một thao tác đọc dữ liệu tổng hợp, chẳng hạn:

```text
GET /lab/rotation-check
```

Cấu hình API tin chính xác issuer của `rotation-lab`, yêu cầu audience `rotation-api`, kiểm tra role/scope của bài và sử dụng thư viện JWT/OIDC được duy trì. Nếu token chưa qua được API trước đợt xoay, chưa bắt đầu thay khóa.

### 3.2. Hai trạng thái bộ xác minh

Chuẩn bị hai tiến trình hoặc hai bộ xác minh độc lập có cùng quy tắc bảo mật:

| Tên | Trạng thái ban đầu | Mục đích |
| --- | --- | --- |
| API-Warm | Đã xác minh T1 và có cache khóa trước xoay | Kiểm tra phản ứng khi gặp `kid` mới |
| API-Cold | Chưa có cache, hoặc được khởi tạo mới đúng lúc cần thử | Kiểm tra tập khóa đang công bố hiện tại |

Nếu chỉ có một API, có thể dùng các lần khởi tạo riêng trong môi trường thử nghiệm và ghi rõ thời điểm. Không xóa cache của hệ thống thật chỉ để tạo trạng thái kiểm thử.

### 3.3. Ghi thông số ảnh hưởng kết quả

Ghi phiên bản Keycloak, thư viện xác minh, số nút, đường reverse proxy, TTL cache, thời gian tải lại, khoảng chờ chống tải lại quá thường xuyên và độ lệch đồng hồ API cho phép.

Có thể đặt access token lifespan của client thử nghiệm là 5 phút để diễn tập dễ quan sát. Đây là giá trị bài chọn, không phải mặc định bắt buộc. Đo thời hạn thực tế từ token vì client override hoặc cấu hình khác có thể làm kết quả khác dự kiến.

Đồng bộ đồng hồ giữa Keycloak, API và máy ghi nhận kết quả. Dùng UTC trong biên bản và không tăng độ lệch cho phép chỉ để làm ca kiểm thử hết hạn vượt qua.

## 4. Khảo sát khóa hiện tại và nguồn JWKS

### 4.1. Xác định issuer và `jwks_uri`

Tải metadata OIDC từ issuer đã được cấu hình tin cậy:

```http
GET /realms/rotation-lab/.well-known/openid-configuration HTTP/1.1
Host: sso.example.test
```

Kiểm tra `issuer` khớp cấu hình API và lấy `jwks_uri`. Với triển khai Keycloak điển hình, đường khóa có thể như sau:

```text
https://sso.example.test/realms/rotation-lab/protocol/openid-connect/certs
```

Dùng metadata và cấu hình thực tế thay vì suy đường dẫn từ môi trường khác. Vai trò của `issuer` và `jwks_uri` được mô tả trong [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderMetadata).

Không lấy một URL `jku`, `x5u` hoặc địa chỉ khóa tùy ý do token chưa được xác minh cung cấp để quyết định tải khóa. Nguồn khóa phải nằm trong ranh giới tin cậy đã cấu hình.

### 4.2. Nhận diện K1

Trong Admin Console, vào Realm settings → Keys và xem Providers. Xác định provider đang được chọn ký access token theo thuật toán của bài.

Ghi:

- Tên provider và priority.
- Loại khóa, thuật toán và mục đích ký.
- Trạng thái Enabled và Active.
- `kid` dùng trong access token mới phát hành.

Trong báo cáo dùng nhãn K1 cho khóa đang dùng; lưu `kid` thực tế riêng trong bảng bằng chứng. Không giả định khóa đầu tiên trong mảng JWKS là khóa đang ký.

Keycloak chọn khóa ký dựa trên provider, trạng thái và mức ưu tiên phù hợp; một provider được đánh dấu Active chưa đủ chứng minh nó đang là lựa chọn ký token của bài. Hành vi quản trị khóa được mô tả trong [tài liệu realm keys của Keycloak](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/realms/keys.adoc).

## 5. Bước 1: phát hành T1 và xác minh trạng thái ban đầu

Lấy một access token mới, đặt nhãn T1. Chỉ giữ token trong vùng thử nghiệm được bảo vệ và có thời hạn dọn; tài liệu chung lưu metadata đã che thay vì bearer token nguyên vẹn.

Ghi bảng:

| Trường | Giá trị cần ghi |
| --- | --- |
| Nhãn token | T1 |
| `kid` | K1 theo nhãn của bài |
| `alg` | Thuật toán đã chọn, ví dụ RS256 |
| `iss` | Issuer chính xác của realm thử nghiệm |
| `aud` | Có `rotation-api` |
| `iat` | Thời điểm phát hành được quan sát |
| `exp` | Thời điểm hết hạn được quan sát |
| Thời điểm API kiểm tra | UTC và đồng hồ dùng để đánh giá |

Gọi endpoint thử nghiệm qua API-Warm. Kết quả phải thành công theo quyền của token. Xác nhận API-Warm đã tải khóa từ nguồn dự kiến và có K1 trong cache.

Tải JWKS độc lập và ghi các `kid` công khai liên quan. Chỉ quan sát khóa công khai; không export provider hoặc cơ sở dữ liệu chứa khóa riêng để chứng minh bài đã chạy.

Nếu token thất bại, phân loại lỗi trước: chữ ký, issuer, audience, thời gian hay quyền nghiệp vụ. Chưa thay khóa để “thử xem có hết lỗi không”.

## 6. Bước 2: chuẩn bị K2 trước khi chuyển ký

Trong realm thử nghiệm, vào Keys → Providers và thêm provider khóa sinh mới phù hợp, ví dụ `rsa-generated` cho bài RS256.

Chọn thông số khóa theo chính sách môi trường và khả năng hỗ trợ của các bên nhận. Không hạ độ mạnh khóa để làm quá trình thử nghiệm nhanh hơn.

Nếu phiên bản cho phép, chuẩn bị K2 ở trạng thái Enabled nhưng chưa được chọn ký: Active Off hoặc priority thấp hơn lựa chọn hiện tại. Xác nhận khóa công khai K2 đã được công bố ở JWKS trước khi chuyển ký.

Nếu đường cấu hình của phiên bản kích hoạt K2 ngay khi tạo, coi đó là thời điểm chuyển ký, ghi mốc chính xác và chạy ngay các kiểm tra ở bước tiếp theo. Không mô tả là giai đoạn chuẩn bị khi token mới đã bắt đầu dùng K2.

| Giai đoạn chuẩn bị | Khóa ký được chọn | Khóa cần dùng để xác minh |
| --- | --- | --- |
| Trước K2 | K1 | K1 |
| K2 được công bố, chưa ký | K1 | K1 và K2 theo trạng thái công bố thực tế |

Việc công bố sớm giúp các bên nhận có cơ hội học khóa trước khi token dùng K2 xuất hiện. Tuy vậy, không giả định mọi thư viện sẽ tự tải JWKS chỉ vì server có thêm khóa; phải kiểm tra lịch cập nhật thực tế.

Giữ K1 nguyên vẹn ở bước này. Đừng xóa provider cũ rồi tạo provider mới trong một lần nếu mục tiêu là chuyển định kỳ không gián đoạn.

## 7. Bước 3: chuyển khóa ký sang K2

Cho K2 trở thành lựa chọn ký hợp lệ, chẳng hạn tăng priority của provider K2 lên trên provider K1 đối với cùng thuật toán và mục đích. Xác minh Active/Enabled theo giao diện phiên bản đang dùng.

Để K1 không tiếp tục được chọn ký, chuyển K1 sang passive bằng cách tắt Active nhưng giữ Enabled. **Passive** phục vụ xác minh chữ ký cũ; nó không đồng nghĩa Disabled.

Sau thay đổi, phát hành token mới T2 và kiểm tra:

```json
{
  "alg": "RS256",
  "kid": "{KID_CUA_K2}"
}
```

Đây là ví dụ JOSE header có giá trị giữ chỗ. Không dùng nội dung header chưa xác minh làm bằng chứng duy nhất; việc T2 được xác minh thành công bằng khóa công khai K2 mới chứng minh mối liên hệ ký và xác minh.

Nếu T2 vẫn dùng K1, kiểm tra thuật toán thực tế, provider đang được chọn, cấu hình client và trạng thái các nút. Với nhiều nút Keycloak, lấy mẫu các giao dịch đi qua đường truy cập thật và thu thập bằng chứng đủ để xác định thời điểm mọi nút ngừng ký K1.

Không chỉ dựa vào một lần tải JWKS từ một nút để kết luận cả cụm đã chuyển xong. Bộ cân bằng tải, cache trung gian hoặc độ trễ đồng bộ có thể làm quan sát khác nhau.

## 8. Bước 4: chứng minh T1 còn hạn vẫn dùng được

Ngay sau chuyển ký, khi T1 còn thời gian hiệu lực, thực hiện:

| Token | API-Warm | API-Cold | Kỳ vọng của đợt định kỳ |
| --- | --- | --- | --- |
| T1 ký K1, chưa hết hạn | Gọi endpoint | Gọi endpoint | Thành công nếu các điều kiện khác còn hợp lệ |
| T2 ký K2, chưa hết hạn | Gọi endpoint | Gọi endpoint | Thành công sau cập nhật khóa theo chính sách |

JWKS hiện tại phải còn cung cấp K1 cho xác minh và K2 cho các token mới trong cấu hình chồng lấn của bài. T1 không cần được sửa và không tự đổi `kid` thành K2.

Điểm cần kết luận: việc K1 không còn dùng để ký token mới không tự làm chữ ký T1 mất giá trị. API còn cần khóa công khai K1, quy tắc chấp nhận khóa và toàn bộ điều kiện token khác.

Nếu T1 thất bại ngay khi chuyển K1 sang passive, kiểm tra xem bạn có tắt Enabled hoặc xóa provider thay vì chỉ tắt Active không. Sau đó kiểm tra JWKS, cache và lỗi chi tiết của bên xác minh.

Nếu API-Cold chấp nhận T2 nhưng API-Warm từ chối, khả năng cập nhật cache đang là vấn đề cần điều tra. Không đổi token lifespan hoặc bỏ kiểm tra chữ ký để vượt qua lỗi đó.

## 9. Bước 5: kiểm tra cơ chế cập nhật JWKS

### 9.1. Khi API gặp `kid` chưa có trong cache

Một bộ xác minh phù hợp cần có chiến lược tìm khóa mới từ nguồn tin cậy. Tùy thư viện, nó có thể làm mới theo TTL, làm mới khi không tìm thấy `kid` hoặc kết hợp cả hai với giới hạn tần suất.

Mã giả mô tả mục tiêu kiểm thử:

```text
verifyAccessToken(token):
    đọc header trong giới hạn kích thước cho phép
    kiểm tra thuật toán khai báo thuộc cấu hình được chấp nhận
    tìm khóa phù hợp trong cache của issuer đã được tin cậy

    nếu chưa có khóa:
        tải lại JWKS có timeout và giới hạn tần suất
        thử chọn lại khóa phù hợp

    nếu vẫn không có khóa hoặc tải lại thất bại theo chính sách:
        từ chối token

    xác minh chữ ký bằng thư viện chuẩn
    kiểm tra issuer, audience, thời gian và loại token
    kiểm tra scope, role và điều kiện tài nguyên
```

Đây là mô tả hành vi cần đánh giá, không phải hướng dẫn tự cài trình xác minh JWT. Các quy tắc về thuật toán, khóa và ngữ cảnh xác minh được nêu trong [JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

### 9.2. Giới hạn tải lại khi có nhiều `kid` lạ

Không tải JWKS vô hạn cho mỗi token có `kid` ngẫu nhiên. Cần giới hạn request đồng thời, tốc độ làm mới, timeout và việc thử lại khi một đợt làm mới đã thất bại.

Trong môi trường thử nghiệm, gửi một số lượng nhỏ token không hợp lệ có `kid` lạ để xác nhận API từ chối và không tạo cơn bão tải JWKS. Không diễn tập gây tải trên hệ thống thật ngoài phạm vi được phê duyệt.

### 9.3. Khi JWKS tạm thời không truy cập được

Tạo lỗi mạng có kiểm soát riêng giữa API thử nghiệm và nguồn JWKS:

- Token dùng khóa đã có trong cache được xử lý theo chính sách độ cũ và thời gian hiệu lực đã công bố.
- Token dùng khóa chưa biết không được chấp nhận chỉ vì nguồn JWKS đang lỗi.
- Khôi phục kết nối phải cho phép API học K2 theo cơ chế đã thiết kế.

Hành vi dùng cache cũ phụ thuộc thư viện và chính sách; ghi rõ giới hạn thay vì khẳng định mọi thư viện đều giống nhau. Trong mọi trường hợp, không có đường bỏ chữ ký hoặc bỏ thời hạn token để giữ API hoạt động.

## 10. Bước 6: chứng minh hết hạn độc lập với khóa

Giữ K1 ở trạng thái phục vụ xác minh, rồi kiểm tra T1 sau khi vượt `exp` và độ lệch đồng hồ cho phép của bài. T1 phải bị từ chối dù K1 vẫn có trong JWKS và cache.

Theo quy tắc `exp`, thời điểm hiện tại phải trước thời điểm hết hạn, có thể xét độ lệch nhỏ đã cấu hình. Quy tắc này được mô tả trong [RFC 7519, mục 4.1.4](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4).

Không sửa `exp` trong payload T1 để tạo một token “đã hết hạn” rồi coi đó là kiểm thử đầy đủ. Sửa payload làm chữ ký sai, nên bộ xác minh có thể từ chối ở chữ ký trước khi kiểm tra thời gian. Hãy dùng token được ký hợp lệ rồi chờ tới mốc thực tế hoặc dùng đồng hồ kiểm thử của bộ xác minh trong môi trường kiểm soát.

Không chỉnh lùi hoặc tiến đồng hồ hệ điều hành của một máy đang phục vụ dịch vụ khác. Nếu dùng đồng hồ kiểm thử, ghi rõ rằng đó là kiểm thử bộ xác minh; vẫn cần một kiểm tra thời gian thực đại diện cho tích hợp.

Kết quả mong muốn:

```text
T1 + K1 còn được tin + chưa hết hạn  -> có thể được chấp nhận
T1 + K1 còn được tin + đã hết hạn   -> phải bị từ chối
T2 + K2 được tin + đúng hợp đồng    -> tiếp tục được chấp nhận
```

## 11. Xác định thời điểm được loại K1 trong đợt định kỳ

### 11.1. Không chỉ dựa vào token mẫu

T1 hết hạn không chứng minh mọi token ký bằng K1 đều hết hạn. Có thể một client khác có access token dài hơn, một nút vẫn ký K1 sau mốc bạn quan sát hoặc loại token khác còn phụ thuộc khóa đó.

Cần kiểm kê các token, cookie và thông điệp có chữ ký liên quan tới provider sẽ loại bỏ. Tùy cấu hình, có thể phải xét ID token, token dùng làm mới, offline token, action token, logout hoặc tích hợp SAML. Không suy rằng mọi loại đều dùng cùng khóa và cùng thuật toán; xác minh phạm vi thực tế.

Một tiêu chí thời gian cho nhóm token đã kiểm kê có thể là:

```text
T_retire(K1) >= T_last_sign(K1) + L_max(K1) + S + M
```

Trong đó:

- `T_last_sign(K1)` là thời điểm cuối có thể phát hành đối tượng thuộc phạm vi bằng K1 trên mọi nút liên quan.
- `L_max(K1)` là thời hạn lớn nhất của các đối tượng còn được chấp nhận trong phạm vi đó.
- `S` là độ lệch thời gian cho phép của các bên nhận.
- `M` là khoảng dự phòng vận hành đã lựa chọn.

Đây là cách lập kế hoạch của bài, không phải một công thức mặc định Keycloak tự thực thi. Nếu không có cận trên đáng tin cậy cho một loại đối tượng dài hạn, phải có kế hoạch cập nhật, làm mới, buộc xác thực lại hoặc chấp nhận tác động được phê duyệt trước khi xóa khóa.

### 11.2. Ví dụ thời gian

Giả sử đã chứng minh toàn bộ nhóm access token của bài ngừng được ký K1 lúc 09:01:05 UTC, thời hạn lớn nhất là 5 phút, độ lệch cho phép 30 giây và dự phòng 60 giây. Mốc sớm nhất theo kế hoạch này là 09:07:35 UTC.

Nếu một nút còn ký K1 tới 09:03, phải tính lại từ mốc đó. Không dùng thời gian nhấn Save trong Admin Console thay cho thời gian ngừng ký thực tế khi chưa có bằng chứng về tính đồng nhất của cụm.

### 11.3. Điều kiện ngoài thời gian

Trước khi loại khóa cũ, xác nhận:

1. Mọi bên nhận quan trọng đã xác minh được token K2.
2. Không còn đường ký K1 trong phạm vi thay đổi.
3. Các đối tượng dài hạn đã có cách xử lý rõ ràng.
4. Giám sát không cho thấy lỗi khóa mới hoặc lỗi cập nhật JWKS chưa được giải quyết.
5. Có kế hoạch xử lý khi một tích hợp ít sử dụng xuất hiện trở lại.

Cache giữ khóa công khai K1 lâu hơn mốc nghỉ không tự kéo dài `exp` của token hợp lệ. Tuy nhiên, nếu K1 bị lộ thì cache đó trở thành vấn đề thu hồi niềm tin; không được dùng quy trình định kỳ để xử lý như thể chỉ cần chờ token thật hết hạn.

## 12. Bước 7: loại K1 sau khi đủ điều kiện

Trong realm thử nghiệm, chuyển K1 sang Disabled bằng cách tắt Enabled theo phiên bản đang dùng. Kiểm tra JWKS lấy mới không còn cung cấp K1 ở trạng thái xác minh dự kiến.

Sau đó chạy lại:

- T2 hoặc token mới dùng K2 vẫn được xác minh.
- T1 đã hết hạn vẫn bị từ chối.
- API-Cold khởi tạo từ tập khóa hiện tại hoạt động bình thường.
- API-Warm cập nhật trạng thái theo chính sách cache đã ghi nhận.

Ở bước này, T1 thất bại vì hết hạn không chứng minh API đã bỏ khóa K1 trong cache. Muốn kiểm tra hiệu lực của việc loại khóa với một JWT vẫn còn hạn, cần kịch bản riêng ở phần tiếp theo.

Xóa provider là một thao tác vòng đời khác với tắt Active hoặc Enabled. Trong bài, ưu tiên giữ dấu vết cấu hình cần thiết tới khi có đủ bằng chứng hoàn tất, rồi dọn theo chính sách môi trường thử nghiệm. Không sao chép khóa riêng sang tài liệu để “dễ rollback”.

## 13. Kịch bản riêng: loại khóa khi JWT cũ vẫn còn hạn

Chạy kịch bản này trong một lượt diễn tập tách biệt, dùng nhãn khóa và token mới để không trộn kết quả với đợt định kỳ vừa hoàn tất. Có thể dùng K3, K4 và T3.

1. Phát hành T3 bằng K3 với thời hạn đủ để thử.
2. Cho API-Warm xác minh T3 và giữ khóa K3 trong cache.
3. Chuyển ký sang K4 rồi loại K3 khỏi nguồn khóa được công bố.
4. Khi T3 vẫn chưa hết hạn, thử ở API-Warm và API-Cold.
5. Ghi trạng thái cache, thời điểm tải lại và quyết định xác minh.

Một kết quả có thể quan sát:

| Bộ xác minh | Dữ liệu khóa đang có | T3 còn hạn sau khi K3 bị loại ở nguồn |
| --- | --- | --- |
| API-Warm | Vẫn giữ K3 và chưa áp dụng chính sách loại bỏ | Có thể còn chấp nhận |
| API-Cold | Chỉ tải tập khóa hiện tại, không có K3 | Không xác minh được bằng nguồn tin cậy hiện tại |
| API đã áp dụng chặn K3 | Có thể còn dữ liệu cache nhưng chính sách không còn tin K3 | Phải từ chối |

Kết quả thực tế tùy thư viện và cơ chế thu hồi. Điều bài cần chứng minh là thao tác tại Keycloak và niềm tin tại từng API không đồng bộ tức thì một cách mặc định.

Không giữ kỳ vọng “Enabled Off ở Keycloak làm mọi JWT cũ bị chặn ngay trên mọi API” nếu bên nhận chỉ xác minh cục bộ và giữ khóa cũ. Đây là sự khác biệt giữa cập nhật nguồn khóa và cập nhật niềm tin đang được sử dụng.

## 14. Tách quy trình khóa nghi lộ khỏi xoay định kỳ

### 14.1. Vì sao không chờ hết hạn token thật?

Nếu khóa riêng K1 bị lộ, kẻ giữ khóa có thể tạo chữ ký mới và tự đặt nhiều claim, bao gồm thời hạn. Khi API còn tin khóa đó, việc các token do hệ thống thật phát hành đã hết hạn không loại bỏ khả năng giả mạo.

Đợt định kỳ ưu tiên tính liên tục cho token hợp lệ. Sự cố khóa nghi lộ ưu tiên chấm dứt niềm tin vào khóa bị ảnh hưởng. Keycloak khuyến nghị tạo khóa mới và loại bỏ khóa bị nghi lộ; thao tác này còn phải được phối hợp với các bên nhận theo [hướng dẫn xử lý khóa bị lộ](https://www.keycloak.org/docs/latest/server_admin/index.html#realm_keys).

### 14.2. Runbook ứng phó mẫu

```text
1. Xác định realm, provider, thuật toán và kid bị ảnh hưởng.
2. Bảo vệ quyền quản trị, nguồn lưu khóa và bằng chứng điều tra.
3. Tạo và xác minh khóa thay thế, chuyển sang ký bằng khóa mới.
4. Ngừng công bố hoặc ngừng sử dụng khóa bị nghi lộ theo quy trình.
5. Buộc các bên nhận ngừng tin khóa cũ bằng cơ chế đã kiểm chứng.
6. Kiểm tra từng API, gateway và ứng dụng quan trọng.
7. Xử lý phiên, token dài hạn và yêu cầu xác thực lại theo phạm vi sự cố.
8. Theo dõi token hoặc yêu cầu còn tham chiếu tới khóa bị loại.
9. Điều tra nguồn lộ và đóng các đường làm lộ khóa trước khi kết thúc.
```

Cơ chế ở bước 5 có thể gồm cập nhật tập khóa và cache, chính sách chặn khóa theo issuer, hoặc cơ chế thu hồi được các bên nhận thực sự hỗ trợ. Phải kiểm chứng từng tích hợp; không giả định một yêu cầu push hoặc thay đổi not-before trong Keycloak tự có hiệu lực với mọi thư viện JWT.

Nếu dùng danh sách khóa bị loại, ràng buộc theo issuer cùng định danh khóa và chính sách phù hợp. `kid` không phải định danh toàn cục giữa mọi realm. Chặn một giá trị `kid` cũng không thay thế kiểm tra chữ ký của các token còn được chấp nhận.

Không rollback sang khóa đã nghi lộ để xử lý sự cố tương thích. Có thể phải tạm gián đoạn một số tích hợp trong khi sửa bộ xác minh; quyết định đó cần được đưa vào kế hoạch ứng phó.

## 15. Ma trận nghiệm thu

| Mã | Ca kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| R01 | T1 ký K1 trước chuyển, đúng hợp đồng | Thành công |
| R02 | T2 phát hành sau chuyển | `kid` phản ánh K2 và chữ ký được xác minh bằng khóa phù hợp |
| R03 | T1 còn hạn trong giai đoạn giữ K1 passive | Thành công nếu không có điều kiện từ chối khác |
| R04 | API-Cold nhận T2 | Thành công từ nguồn JWKS hiện tại |
| R05 | API-Warm gặp T2 có `kid` mới | Cập nhật theo chính sách và xử lý đúng |
| R06 | T1 hết hạn trong khi K1 vẫn có | Bị từ chối do thời gian |
| R07 | T1 bị sửa payload nhưng giữ chữ ký cũ | Bị từ chối do tính toàn vẹn |
| R08 | Token ký hợp lệ nhưng sai audience | Bị từ chối |
| R09 | Token từ issuer không được tin | Bị từ chối |
| R10 | `kid` lạ, nguồn JWKS hoạt động | Không tìm được khóa phù hợp thì từ chối |
| R11 | `kid` lạ, nguồn JWKS bị gián đoạn | Không có đường bỏ xác minh |
| R12 | Nhiều token có `kid` lạ trong phạm vi nhỏ | Bị chặn, tải JWKS vẫn có giới hạn |
| R13 | Loại K1 sau mốc giữ khóa | Token K2 và API-Cold vẫn hoạt động |
| R14 | Lượt riêng loại K3 khi T3 còn hạn | Quan sát rõ khác biệt Warm/Cold và chính sách loại khóa |
| R15 | Mô phỏng ngừng tin K3 trên các bên nhận | Token K3 bị chặn ở mọi điểm thuộc phạm vi |
| R16 | Cụm nhiều nút phát hành token sau chuyển | Không còn ký bằng khóa cũ ngoài mốc đã công bố |

R08 cần một token được ký hợp lệ nhưng sai audience của API thử nghiệm. Chỉ sửa `aud` trong payload sẽ kiểm tra chữ ký sai, chưa cô lập được quy tắc audience.

R16 chỉ đánh dấu đã chạy khi môi trường thực sự có nhiều nút và đã có phương pháp quan sát phù hợp. Nếu bài dùng một nút, ghi không áp dụng trong phạm vi thay vì suy rộng.

## 16. Thu thập bằng chứng và chẩn đoán

Bảng kết quả tối thiểu:

| Trường | Nội dung |
| --- | --- |
| Thời điểm UTC | Mốc thay cấu hình và mốc xác minh |
| Nhãn khóa/token | K1, K2, T1, T2 và `kid` đã ghi nhận |
| Trạng thái provider | Priority, Enabled, Active, thuật toán |
| Bên xác minh | Warm/Cold, phiên bản và cấu hình cache |
| Trạng thái token | Chưa hết hạn, hết hạn hoặc bị loại theo chính sách |
| Quyết định | Chấp nhận/từ chối và nhóm nguyên nhân |
| Tập khóa quan sát | Danh sách `kid` liên quan, thời điểm tải và nguồn |

Không log JWT nguyên vẹn, khóa riêng hoặc cấu hình export có bí mật. Với `jti`, `sub` và dữ liệu nhận dạng, chỉ lưu phần cần thiết đã giả danh hóa theo chính sách.

Một số mẫu lỗi:

- Chỉ token mới thất bại: kiểm tra nguồn JWKS, refresh khi gặp `kid` mới và thuật toán được phép.
- Chỉ token cũ còn hạn thất bại ngay: kiểm tra có vô hiệu hoặc xóa K1 quá sớm không.
- Một số replica lỗi: kiểm tra cache, phiên bản cấu hình và kết nối JWKS theo replica.
- Token hết hạn vẫn thành công: kiểm tra thời gian, leeway, cache quyết định xác thực và liệu request có thực sự đi qua xác minh token hay không.
- Token khóa bị loại vẫn thành công: kiểm tra niềm tin khóa tại cache, chính sách thu hồi và đường xác thực thực tế.

## 17. Tiêu chí hoàn tất và chuyển thành runbook vận hành

Bài hoàn tất khi có bằng chứng rằng token cũ còn hợp lệ tiếp tục dùng được trong cửa sổ chuyển định kỳ, token mới được mọi bên nhận thuộc phạm vi xác minh, token hết hạn bị từ chối và việc loại khóa không dựa vào phỏng đoán.

Runbook cần ghi rõ người thực hiện, khóa và thuật toán thuộc phạm vi, cách xác nhận ngừng ký khóa cũ, thời gian giữ khóa, kiểm tra cache, điều kiện dừng và phương án phục hồi. Với xoay định kỳ, rollback chỉ được xem xét khi khóa cũ còn đáng tin và có kế hoạch xử lý cả token đã ký bằng khóa mới.

Báo cáo phải tách kết quả diễn tập định kỳ và kết quả mô phỏng khóa nghi lộ. Chuỗi kiểm chứng cốt lõi là **khóa ký được chọn → khóa công khai được công bố → cache bên nhận → xác minh chữ ký và claim → quyết định truy cập**. Chỉ đổi trạng thái provider trong Keycloak chưa chứng minh toàn bộ chuỗi đó đã an toàn.