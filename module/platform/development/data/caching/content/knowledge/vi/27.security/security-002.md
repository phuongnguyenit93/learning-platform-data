# Không đưa bí mật và dữ liệu cá nhân không cần thiết vào khóa

## 1. Vì sao tên khóa cache cũng là vấn đề bảo mật?

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. **Bảo mật** là một điều kiện không thể tách rời: cache key không chỉ quyết định mục nào được đọc từ **Caffeine, Redis hoặc Spring Cache**, mà còn có thể xuất hiện trong log, trace, dashboard, bộ nhớ, bản sao lưu và công cụ vận hành.

Một thiết kế dễ mắc lỗi:

~~~text
user:alice@example.com:profile
session:Bearer eyJhbGciOi...
search:tenant-7:keyword=benh-ly-nhay-cam:page=0
reset-password:otp=123456
~~~

Những chuỗi này trông giống “chỉ là khóa”, nhưng đã sao chép **email, access token, nội dung tìm kiếm riêng tư hoặc OTP** sang một hệ thống thứ hai. Người có quyền quan sát cache key có thể nhìn thấy thông tin, kể cả khi value đã được mã hóa hoặc endpoint sử dụng TLS.

**Nguyên tắc trung tâm:**

> Khóa cache chỉ nên chứa **định danh kỹ thuật và các chiều cần thiết để phân biệt kết quả**, ở dạng ít tiết lộ nhất. Không đưa password, token, secret, OTP hay dữ liệu cá nhân thô vào khóa. Giảm thông tin trong khóa **không được làm mất tenant/permission isolation**.

Bài này giải thích cách thiết kế key an toàn, xây ví dụ Java/Spring Cache với **HMAC-SHA-256**, cân nhắc Redis/Caffeine, và kiểm thử sao cho giảm rò rỉ dữ liệu mà vẫn giữ được HIT rate và correctness.

## 2. Khóa, giá trị và metadata là ba bề mặt cần bảo vệ

Một entry có cấu trúc khái niệm:

~~~text
cache namespace + key -> cached value
                          + TTL
                          + metadata vận hành
~~~

Phạm vi bảo vệ:

| Thành phần | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Tên khóa (key)** | `user:alice@example.com` | Tiết lộ chủ thể hoặc lịch sử truy vấn |
| **Giá trị (value)** | JSON tài khoản, giỏ hàng, quyền truy cập | Tiết lộ nội dung nghiệp vụ khi đọc/backup |
| **Metadata** | TTL, thời điểm HIT, số lần đọc, dung lượng | Cho phép suy đoán hoạt động/hành vi |
| **Cache name** | `medicalUserDiagnosis` | Tiết lộ loại dữ liệu hoặc cấu trúc hệ thống |
| **Trace/log label** | key thô, `userId`, query keyword | Nhân bản dữ liệu nhạy ra nền tảng observability |

Bài tập trung vào **khóa**, không có nghĩa value và metadata được phép lưu bí mật không kiểm soát. Nếu cache kết quả có giá trị riêng tư, cần **authorization, retention, encryption/transport/access controls, TTL và invalidation** cho cả entry.

**TLS bảo vệ dữ liệu trên đường truyền nhưng không tự xóa thông tin nhạy khỏi key.** Redis ACL giới hạn quyền truy cập, cũng không biến key raw email/token thành dữ liệu vô hại.

## 3. Key có thể lộ ở những nơi nào?

~~~mermaid
flowchart TD
    R["Spring service tạo cache key"] --> C[("Redis keyspace / Caffeine heap")]
    R --> L["Application logs / exception messages"]
    R --> T["Distributed tracing / APM"]
    C --> O["Redis CLI / SCAN / MONITOR khi được phép"]
    C --> B["RDB / AOF / snapshots / backup"]
    C --> M["Replica, failover, migration"]
    C --> H["Heap dump / profiler / debugger"]
    O --> X["Người vận hành và hệ thống quan sát"]
    L --> X
    T --> X
    B --> X
    H --> X
    M --> X
~~~

Các đường rò rỉ thực tế:

1. **Redis keyspace:** key tồn tại trong memory, có thể được liệt kê bằng những công cụ/quyền thích hợp.
2. **RDB/AOF hoặc backup:** key/value có thể được ghi ra đĩa hoặc sao lưu theo cấu hình; TTL ngắn không đồng nghĩa bản backup cũ đã được xóa.
3. **Application logs:** dev thường ghi `cacheKey` khi miss, timeout hoặc evict.
4. **Trace/APM:** một interceptor có thể đính nguyên key vào span attribute hoặc exception.
5. **Metrics:** nếu từng key thành label, vừa lộ dữ liệu vừa gây **cardinality explosion**.
6. **Caffeine heap dump:** cache local không gửi key qua mạng nhưng Java object vẫn có thể nằm trong heap dump hay debugger.
7. **Redis monitoring/debugging:** các lệnh quan sát có quyền cao có thể phơi key và command arguments; không sử dụng trên production một cách tùy tiện.
8. **Support ticket/screenshot:** vận hành dán key thô vào ticket/chat hoặc dashboard mà không nhận ra đó là dữ liệu cá nhân.

**Threat model:** không chỉ chống hacker đọc Redis; còn phải giảm lượng dữ liệu nhạy cần cấp quyền cho nhân sự, dịch vụ giám sát, hệ thống sao lưu và đối tác vận hành.

## 4. Phân loại trước khi chọn thành phần của key

| Loại thông tin | Ví dụ | Có nên đưa nguyên văn vào key? | Lựa chọn an toàn hơn |
| --- | --- | --- | --- |
| **Bí mật xác thực** | Password, API secret, access/refresh token | **Không** | Không dùng làm key; xác thực rồi tạo scope đáng tin |
| **Mã dùng một lần** | OTP, password-reset token | **Không** | Dùng state/token verifier riêng, giới hạn quyền và retention |
| **Dữ liệu cá nhân trực tiếp** | Email, số điện thoại, tên, địa chỉ | Tránh | Internal opaque subject reference hoặc HMAC |
| **Định danh cá nhân gián tiếp** | Customer ID, account number, device ID | Xem như nhạy cảm theo ngữ cảnh | Scope ID giả danh, HMAC/namespace phù hợp |
| **Nội dung tìm kiếm** | Từ khóa điều trị bệnh, lịch sử mua hàng | Tránh dạng thô | Fingerprint có khóa bí mật hoặc bypass cache |
| **Địa chỉ mạng/vị trí** | IP, GPS, geolocation chính xác | Tránh nếu không thực sự cần | Khu vực coarse đã được phép, hoặc không cache |
| **Dimension nghiệp vụ ít nhạy** | `page=0`, `sort=price:asc` | Có thể | Canonical enum/number đã validate |
| **Schema/policy version** | `v3`, `public-catalog` | Thường có thể | Prefix ngắn, ổn định |
| **Tenant boundary** | Tenant ID, namespace | Bắt buộc phản ánh nếu ảnh hưởng kết quả | Opaque tenantRef hoặc fingerprint đáng tin |
| **Authorization scope** | Permission fingerprint/version | Bắt buộc phản ánh nếu có biến thiên | Scope server-derived, có invalidation khi đổi quyền |

**Tính cá nhân của một giá trị phụ thuộc bối cảnh.** Một số định danh nhìn như “ID kỹ thuật” nhưng vẫn liên kết được với người, tài khoản hoặc tổ chức. Không coi UUID, số đơn hàng hay account ID mặc nhiên phi cá nhân.

## 5. Anti-pattern: đặt access token hoặc session ID làm khóa

Một ứng dụng có thể muốn cache kết quả của API phụ thuộc người dùng bằng:

~~~java
@Cacheable(cacheNames = "profile", key = "#accessToken")
public Profile getProfile(String accessToken) {
    return profileClient.load(accessToken);
}
~~~

Thiết kế này có nhiều vấn đề:

- Access token là **bearer credential**; ai thấy token trong Redis key/log có thể dùng nó trong thời gian còn hiệu lực.
- Mỗi lần token refresh tạo key mới dù người dùng và quyền không đổi, làm giảm HIT rate và tăng dung lượng.
- Token có thể chứa claim/JWT payload dễ đọc khi decode, tăng rủi ro thông tin.
- Key có thể còn trong backup/trace sau khi token hết hạn.
- Khi quyền bị thu hồi, cached result không tự biết quyền đã thay đổi.

**Thiết kế lại:** xác thực token ở ranh giới security, tạo **trusted identity và authorization scope/version**, rồi quyết định liệu kết quả có được cache hay không. Nếu được, key chỉ chứa **scope fingerprint tối thiểu** và các chiều quyết định representation. Không truyền token vào key generator.

Không chuyển sang `sha256(accessToken)` như một “giải pháp thần kỳ”: token không nên là cache identity nếu result thực tế phụ thuộc principal/permission, và hash thô chưa xử lý lifecycle hoặc khả năng liên kết các truy vấn.

## 6. Anti-pattern: key chứa email, điện thoại hoặc địa chỉ

~~~text
customer:email=lan.nguyen@example.org:orders:page=0
customer:phone=+84901234567:profile
delivery:address=12-street-name:shipping-quote
~~~

Ngay cả khi các trường này không phải password, chúng có thể là **dữ liệu cá nhân**. Có thể bị sao chép trong backup, lộ cho người vận hành, hoặc được giữ lâu hơn mục đích ban đầu.

Cách thay:

~~~text
orders:v4:<HMAC of tenantRef + subjectRef + filter + page>
profile:v2:<HMAC of tenantRef + subjectRef + projection>
shipping-quote:v3:<HMAC of approved region + quote-input>
~~~

Cần phân biệt:

- `subjectRef` có thể là **opaque internal reference** do server quản lý; không dùng raw email làm lookup key nếu không thật sự cần.
- Nếu email là input tìm kiếm người dùng, backend có thể cần dùng nó để tra nguồn; **không có nghĩa cache key phải chứa email thô**.
- HMAC chỉ biến đổi key representation, **không thay** quyền truy cập vào cached value.
- Địa chỉ chính xác đôi khi cần để tính phí giao hàng. Nếu cache, nên giới hạn scope/lifetime và cân nhắc **bypass** nếu dữ liệu quá nhạy hoặc reuse thấp.

**Tối thiểu hóa dữ liệu:** nếu kết quả chỉ phụ thuộc `zoneCode` đã được tính hợp lệ từ địa chỉ, key nên dùng `zoneCode`, không cần nguyên địa chỉ. Tuy nhiên, không gộp hai địa chỉ khác zone/điều kiện kinh doanh nếu kết quả khác.

## 7. Giữ tenant isolation dù phải che định danh

Không đưa dữ liệu cá nhân thô vào key **không có nghĩa bỏ tenant/user dimensions**.

Ví dụ sai:

~~~java
@Cacheable(cacheNames = "orderList", key = "#filter + ':' + #page")
public OrderPage orders(TrustedTenant tenant, Filter filter, int page) {
    return repository.findOrders(tenant, filter, page);
}
~~~

Hai tenant cùng filter/page có thể nhận chung một cached result, làm rò rỉ đơn hàng.

Một hợp đồng đúng hơn:

~~~text
key identity =
  trusted tenant scope
  + trusted visibility/permission policy version
  + canonical filter
  + ordered sort
  + page/size or cursor
  + projection/schema version
~~~

Rồi biến toàn bộ thành key opaque, ví dụ `order-page:v5:<HMAC-digest>`. HMAC input phải gồm tenant scope, không chỉ filter.

**Dùng HMAC không làm cache key “có quyền”.** Mỗi request vẫn phải được authorization đúng trước khi cache HIT được trả. Nếu token bị thu hồi, user bị chuyển role hoặc thay row-level visibility, cần **permission-version/invalidation** hoặc bypass, không chỉ dùng subjectRef cố định.

## 8. Bỏ user ID khỏi key khi kết quả thực sự công khai

Ngược lại, **thêm subject/user vào mọi key** cũng không phải tối ưu: nó làm một danh mục public bị nhân bản theo hàng triệu người dùng.

Ví dụ kết quả thực sự không cá nhân hóa:

~~~http
GET /api/public/products?category=books&page=0&size=20
~~~

Nếu backend áp cùng market/locale/visibility cho mọi người, key có thể dựa trên:

~~~text
public-catalog:v6:<HMAC or safe digest of
 market + locale + category + sort + page + size + policyVersion>
~~~

Không đưa user ID/token vào key chỉ vì request có Authorization header, **nếu** request thực sự dùng cùng một public representation và policy cho phép. Nhưng nếu giá/visibility khác theo tier khách hàng, country hoặc AB test, key phải phản ánh những chiều đó.

| Câu hỏi | Nếu “có” | Thiết kế |
| --- | --- | --- |
| Result thay theo người dùng? | Có | Per-user scope hoặc bỏ cache |
| Result thay theo tenant/market? | Có | Trusted tenant/market dimension |
| Result thay theo role/entitlement? | Có | Server-derived visibility policy/version |
| Chỉ khác token nhưng cùng dữ liệu public? | Có | **Không** cần token/user trong key |
| Quyền có thể bị thu hồi ngay? | Có | Version check, invalidation hoặc bypass |
| Query long-tail ít reuse? | Có | Cân nhắc không cache để giảm lưu vết |

**Tối thiểu hóa key cải thiện cả bảo mật và hiệu năng** khi loại bỏ những chiều không ảnh hưởng kết quả, nhưng tuyệt đối không được hy sinh phân tách dữ liệu.

## 9. Hash thường không che được dữ liệu có thể đoán

Một cách “ẩn email” hay gặp:

~~~text
key = sha256(lowercase(email))
~~~

SHA-256 là hàm băm mật mã mạnh về collision, nhưng **không phải mã hóa hoặc phương thức ẩn danh bảo đảm**. Khi input có không gian nhỏ/đoán được, kẻ quan sát key có thể thử các địa chỉ email, số điện thoại, status hoặc keywords phổ biến rồi so digest.

Ví dụ:

~~~text
input candidates:
  alice@example.org
  bob@example.org
  carol@example.org

sha256(candidate) == observed-digest?
~~~

Nếu trùng, attacker có thể suy ra input. Với số điện thoại hoặc enum status, dictionary search càng dễ.

Ngoài ra:

- Cùng input luôn cho cùng digest, cho phép **linkability** giữa các logs/regions.
- Đổi format chữ hoa/thường có thể tạo hash khác nếu normalization không rõ.
- Băm riêng email rồi nối raw tenant/name khác vẫn có thể lộ dữ liệu.
- Digest không chứng minh query được phép hoặc value an toàn.
- Salt công khai cố định làm tăng chi phí precomputed table ở một số trường hợp nhưng **không ngăn attacker tự thử** nếu biết salt và có thể đoán input.

**Không viết “PII đã được ẩn danh vì SHA-256”.** Dữ liệu băm thường vẫn có thể là dữ liệu cá nhân/pseudonymous tùy khả năng liên kết và bối cảnh quản trị.

## 10. HMAC-SHA-256: fingerprint có khóa bí mật

**HMAC-SHA-256** sử dụng secret key để tính digest ổn định:

\[
K_{\mathrm{cache}}
=\mathrm{prefix}\ \Vert\
\mathrm{hex}\bigl(\mathrm{HMAC}_{\mathrm{SHA256}}(
\mathrm{secret},\mathrm{canonicalInput})\bigr).
\]

Kẻ quan sát key nhưng **không có secret** không thể tự băm một candidate để so sánh một cách trực tiếp như SHA-256 không khóa. Đây là lợi ích lớn khi canonical input có email, subjectRef hoặc keyword có thể đoán.

Tuy nhiên:

1. HMAC **không mã hóa** value hoặc bảo vệ memory/backup khỏi người có quyền đọc value.
2. Người quan sát vẫn thấy **hai requests có cùng digest**, thời điểm sử dụng, TTL và tần suất: đó là **linkability và metadata**.
3. Nếu secret bị lộ, candidate guessing lại trở nên khả thi.
4. Không dùng chung secret cho mọi môi trường/purpose nếu có thể tách theo chính sách.
5. Secret phải lấy từ **secret manager/managed configuration**, có quyền đọc tối thiểu; không hardcode trong repo, YAML mẫu hay logs.
6. Rotation đổi digest và làm cache MISS hàng loạt; cần version namespace/rollout.
7. Không biến HMAC thành authorization decision: chỉ là cách biểu diễn định danh cache.

**Với dữ liệu có thể bị lạm dụng nghiêm trọng, phương án tốt nhất có thể là không cache** hoặc dùng private short-lived state thay vì chỉ đổi SHA thành HMAC.

## 11. Canonicalization và HMAC phải dùng cùng một hợp đồng truy vấn

Hai request cùng nghĩa nên tạo cùng digest; hai request có thể khác result phải có digest khác.

~~~http
GET /products?status=ACTIVE&category=books&page=0&size=20
GET /products?category=books&size=20&page=0&status=ACTIVE
~~~

Nếu API xem chúng tương đương, nên parse và chuẩn hóa thành:

~~~json
{
  "schema":"query-key-v4",
  "market":"VN",
  "visibility":"PUBLIC",
  "category":"books",
  "statuses":["ACTIVE"],
  "sort":["createdAt:DESC","id:ASC"],
  "page":0,
  "size":20
}
~~~

Sau đó mới HMAC JSON canonical/binary encoding. Các quy tắc:

- Sort **filter set** nếu ngữ nghĩa là OR không thứ tự; không sort `ORDER BY` fields theo alphabet.
- Phân biệt `null`, missing, empty, false, zero **khi source có thể trả khác kết quả**.
- Chuẩn hóa email/keyword **chỉ theo ngữ nghĩa query engine**, không tự lowercase/xóa dấu Việt nếu nguồn phân biệt.
- Luôn có **tenant/ACL/locale/projection/ranking policy** khi chúng ảnh hưởng result.
- Include page index, page size hoặc cursor/snapshot; không gộp page 0 với page 1.
- Fix serialization order, type, charset và key schema version giữa các app replicas.
- Không dùng `Map.toString()` hoặc `Object.toString()` không kiểm soát để tạo fingerprint.

**HMAC của một canonicalInput thiếu tenant vẫn là key gây lẫn dữ liệu.** HMAC giúp chống guessing, không sửa được lỗi mô hình.

## 12. Thiết kế key gồm phần công khai và phần opaque

Một dạng dễ vận hành:

~~~text
<service>:<cache-type>:<key-schema-version>:<hmac-version>:<digest>
~~~

Ví dụ giả định:

~~~text
catalog:search:v4:h2:0fbd3ea6...64hex
account:orders:v6:h2:ab72c13d...64hex
authz:policy:v3:h2:5aa6b8e0...64hex
~~~

Trong đó:

- Prefix có thể nhận diện **service/cache family** mà không chứa email/user/tenant raw.
- `v4` mô tả **key schema/semantics**, khi query defaults/serializer/shape đổi phải cân nhắc tăng.
- `h2` mô tả **HMAC key version** để rotate secret an toàn.
- Digest là output cố định, không lộ canonical input trực tiếp.
- Khi dùng Redis Cluster, hash tag `{...}` có tác dụng slot routing riêng; không đưa bí mật thô vào hash tag.

Không có lợi ích đáng kể khi viết:

~~~text
orders:alice@example.org:v4:h2:<digest>
~~~

vì **prefix đã lộ email**, HMAC cuối cùng không cứu được. Nếu thực sự cần chia nhóm vận hành theo tenant, cân nhắc **opaque partition ID** đã được phê duyệt hoặc một fingerprint không liên kết lộ rõ; phải đánh giá entropy, key size và quyền truy cập.

**Đừng cắt digest bừa bãi** để ngắn hơn mà không tính collision risk theo số keys; và đừng để prefix/labels trở thành nguồn tái lộ thông tin.

## 13. Java: tạo khóa HMAC có cấu trúc và không mơ hồ

Một key factory nên nhận **thành phần đã được parse/validate** từ business layer, không nhận nguyên HTTP URL hoặc bearer token. Mã dưới đây dùng `HmacSHA256`, mã hóa từng thành phần bằng **length-prefix UTF-8** để tránh trường hợp ghép chuỗi mơ hồ:

~~~text
["ab", "c"] != ["a", "bc"]

Không nên nối: "ab" + "c" == "a" + "bc" == "abc"
Nên encode: length(2)+"ab" + length(1)+"c"
          != length(1)+"a" + length(2)+"bc"
~~~

Ví dụ Java (không chứa secret thực):

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacCacheKeyFactory {
    private final SecretKeySpec hmacKey;
    private final String keyVersion;

    public HmacCacheKeyFactory(byte[] secret, String keyVersion) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                    "HMAC secret must have adequate random strength");
        }
        this.hmacKey = new SecretKeySpec(secret, "HmacSHA256");
        this.keyVersion = Objects.requireNonNull(keyVersion);
    }

    public String fingerprint(String family, String schema,
                              List<String> components) {
        if (!family.matches("[a-z0-9-]+")
                || !schema.matches("v[0-9]+")) {
            throw new IllegalArgumentException("Invalid key namespace");
        }

        ByteArrayOutputStream canonical = new ByteArrayOutputStream();
        // Domain separation: cùng input không trùng giữa cache families.
        for (String part : List.of(
                "DATA_CACHING", family, schema, keyVersion)) {
            writeField(canonical, part);
        }
        for (String part : components) {
            writeField(canonical, Objects.requireNonNull(part));
        }

        try {
            // Mac không thread-safe: tạo instance theo mỗi call.
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(hmacKey);
            byte[] digest = mac.doFinal(canonical.toByteArray());
            return family + ":" + schema + ":" + keyVersion + ":"
                    + HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC unavailable", e);
        }
    }

    private static void writeField(ByteArrayOutputStream out, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeBytes(ByteBuffer.allocate(4)
                .putInt(bytes.length).array());
        out.writeBytes(bytes);
    }
}
~~~

**Giới hạn ví dụ:**

- `secret` phải là **khóa ngẫu nhiên entropy cao** lấy từ secret manager qua dependency injection; không dùng password người dùng hoặc chuỗi dễ đoán làm HMAC secret. Kiểm tra **entropy và vòng đời**, không chỉ chiều dài byte.
- Mỗi JVM cần cấu hình cùng secret/version **trong cùng key namespace** nếu muốn dùng chung Redis entries. Môi trường dev/test/prod nên có secrets riêng.
- Không log `components`, `canonical.toByteArray()`, secret, hoặc exception context chứa input thô.
- `family`, `schema` là các giá trị **do code định nghĩa**; ví dụ regex chỉ giới hạn tên chứ không thay allowlist nghiệp vụ.
- Các `components` phải đã canonical theo semantics nguồn, gồm tenant, permission scope, filter, sort, page… khi ảnh hưởng result.
- Encoding này phân biệt các chuỗi, nhưng `null`, missing và empty cần được xử lý trước theo contract. Mẫu code **từ chối null**, không âm thầm coi null bằng chuỗi rỗng.
- `Mac` có state, **không nên dùng chung một instance Mac** không được bảo vệ giữa các threads.
- Digest 256-bit được giữ nguyên để giảm rủi ro collision; không tự cắt xuống 6–8 ký tự khi số keys lớn.

Một HMAC digest ổn định vẫn cho người quan sát biết **tần suất và tính lặp lại** của cùng khóa. Nó là **pseudonymization**, không phải lý do bỏ kiểm soát truy cập, mã hóa backup hoặc retention.

## 14. Java: từ TrustedOrderQuery đến key, không từ access token

Đối tượng truy vấn phải chứa **scope đã xác thực** cùng các chiều ảnh hưởng kết quả:

~~~java
public record TrustedOrderQuery(
        String tenantRef,
        String subjectRef,
        String permissionVersion,
        String status,
        String orderedSort,
        int pageIndex,
        int pageSize,
        String projectionVersion) {
}
~~~

Một factory tích hợp lớp HMAC ở trên có thể tạo key:

~~~java
public final class OrderCacheKeys {
    private final HmacCacheKeyFactory fingerprint;

    public OrderCacheKeys(HmacCacheKeyFactory fingerprint) {
        this.fingerprint = fingerprint;
    }

    public String page(TrustedOrderQuery query) {
        return fingerprint.fingerprint(
                "orders", "v5",
                List.of(
                    query.tenantRef(),
                    query.subjectRef(),
                    query.permissionVersion(),
                    query.status(),
                    query.orderedSort(),
                    Integer.toString(query.pageIndex()),
                    Integer.toString(query.pageSize()),
                    query.projectionVersion()));
    }
}
~~~

`List` là `java.util.List`. `tenantRef` và `subjectRef` nên là **opaque internal references**; nếu chúng có thể liên kết với cá nhân, nguyên liệu này vẫn là thông tin nhạy trong process. HMAC ngăn đưa chúng thẳng vào Redis key, không biến bản thân input thành thông tin công khai.

`orderedSort` phải giữ thứ tự ưu tiên sort fields và hướng ASC/DESC. `status` phải normalized; `pageIndex/pageSize` đã validate. Permission version giúp tách cache khi quyền đổi **nhưng chỉ nếu version thực sự được cập nhật và kiểm tra**. Không lấy version hoặc subjectRef do client tự khai.

### Tránh khóa mất chiều phân quyền

Sai:

~~~text
orders:v5:<HMAC(subjectRef + pageIndex)>
~~~

vì user có thể thuộc nhiều tenant, scope hoặc projection. Đúng là HMAC **đủ business identity**, không chỉ HMAC một trường được chọn.

### Tránh khóa dài/dữ liệu thừa

Nếu result chỉ phụ thuộc vùng giao hàng đã tính hợp lệ, key có thể dùng region/price rule version, **không cần toàn bộ địa chỉ**. Nhưng nếu phí giao hàng thực sự thay theo đường phố, mã bưu điện hoặc tọa độ, việc gộp quá nhiều có thể làm báo giá sai. **Mức tối thiểu phải dựa trên ngữ nghĩa nguồn**, không trên mong muốn giảm độ dài.

## 15. Spring Cache: luôn chọn key rõ ràng cho method có tham số nhạy

Spring Cache cho phép `@Cacheable` dùng SpEL `key`. Nếu không chỉ định, key generation mặc định thường dựa vào **method arguments** thông qua `SimpleKeyGenerator`. Điều đó có thể vô tình bao gồm token, email, request DTO hoặc object với `toString()` phơi lộ dữ liệu.

Một cách sai:

~~~java
@Cacheable(cacheNames = "ordersByUser")
public OrderPage listOrders(String accessToken, String email,
                            int pageIndex) {
    return repository.load(accessToken, email, pageIndex);
}
~~~

Một service có query đã normalize và được xác thực có thể viết:

~~~java
@Service
public class CachedOrderQueries {
    private final OrderRepository repository;

    public CachedOrderQueries(OrderRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "orderPages",
        cacheManager = "redisCacheManager",
        key = "@orderCacheKeys.page(#p0)",
        unless = "#result == null"
    )
    public OrderPage load(TrustedOrderQuery query) {
        return repository.findAuthorizedOrders(query);
    }
}
~~~

Các bean `orderCacheKeys`, `redisCacheManager`, `OrderRepository` và kiểu `OrderPage` là thành phần minh họa cần cấu hình phù hợp trong ứng dụng. Điểm cần kiểm chứng là cache GET/PUT thực sự dùng **HMAC key** thay vì `toString()` trên `TrustedOrderQuery`.

**Quan trọng với Spring AOP:** caching interceptor có thể phục vụ HIT mà **không chạy method body**. Vì vậy, nếu `repository.findAuthorizedOrders(query)` là nơi duy nhất kiểm tra quyền, một cache HIT có thể bỏ qua kiểm tra đó. Hãy xác thực ở facade/controller/security boundary **trước khi gọi một bean caching riêng**, rồi chỉ truyền **TrustedOrderQuery** đã được tạo từ nguồn đáng tin.

~~~mermaid
flowchart TD
    HTTP["HTTP request + credential"] --> AUTH["Authenticate + authorize"]
    AUTH --> BUILD["Create TrustedOrderQuery"]
    BUILD --> KEY["HMAC safe key factory"]
    KEY --> CACHE{"Redis/Caffeine cache"}
    CACHE -->|"HIT"| RES["Trả scoped value"]
    CACHE -->|"MISS"| DB["Repository với scope đã xác thực"]
    DB --> CACHE
    DB --> RES
~~~

Không dựa vào thứ tự ngẫu nhiên của hai AOP advices `@PreAuthorize` và `@Cacheable` trên **cùng một method** nếu chưa hiểu và kiểm thử chính xác. Tách security facade khỏi cached service giúp ranh giới rõ ràng.

## 16. Không dùng cache key như một cơ chế authorization

Một HMAC key trông không thể đoán vẫn **không phải quyền truy cập**. Nếu một kẻ tấn công đoán được key hoặc cố khiến ứng dụng sinh cùng key, hệ thống vẫn phải kiểm tra **ai được quyền yêu cầu nội dung đó**.

Các bất biến:

1. Authentication phải tạo principal đáng tin trước khi query.
2. Authorization phải xác minh tenant, resource ownership và row-level visibility.
3. Cache key phải phản ánh **những yếu tố quyền làm thay đổi result**.
4. Khi quyền đổi, cache keys cũ phải bị invalidate/versioned hoặc không được phục vụ.
5. Cached value không nên chứa nhiều trường nhạy hơn mức representation cần trả.
6. Client không được chọn `tenantRef`, `permissionVersion` hay `isAdmin` bằng query param rồi coi chúng là trusted.
7. `@Cacheable` HIT không phải bằng chứng repository đã kiểm tra quyền trong request hiện tại.

Ví dụ một tài khoản được cấp quyền xem đơn hàng hôm nay rồi bị thu hồi ngay sau đó. Nếu cache theo `subjectRef` và `permissionVersion` không đổi, bản cached page vẫn có thể trả trong TTL. Khi yêu cầu **thu hồi tức thì**, phải kiểm tra quyền ở nguồn có thẩm quyền hoặc dùng version/revocation mechanism đủ tin cậy. TTL ngắn **chỉ giới hạn khả năng stale** khi policy cho phép.

Nếu invalidation quyền phụ thuộc vào sự kiện bất đồng bộ sau khi ghi nguồn, phải xác định **cửa sổ trễ và khả năng mất sự kiện**. Với yêu cầu delivery bền có thể dùng **transactional outbox** và consumer idempotent/reconciliation; tuy nhiên outbox chỉ giúp không mất ý định đồng bộ, **không tự bảo đảm mọi cache đã được xóa ngay lập tức**. Với thu hồi quyền cần hiệu lực tức thì, đường HIT vẫn phải kiểm chứng chính sách quyền hoặc minimum permission version đáng tin trước khi trả value.

## 17. Cache kết quả tìm kiếm: từ khóa có thể là thông tin nhạy cảm

Một hệ thống tìm kiếm nội bộ có thể nhận keyword:

~~~http
GET /search?q=ten-du-an-noi-bo&page=0
GET /search?q=trieu-chung-suc-khoe&page=0
GET /search?q=so-dien-thoai&page=0
~~~

Kể cả khi response chỉ chứa tài liệu công khai trong tenant, **keyword** có thể tiết lộ mối quan tâm, hoạt động hoặc thông tin nhạy cảm của người dùng. Không đưa raw keyword vào Redis key hoặc log:

~~~text
search:t7:q=trieu-chung-suc-khoe:page=0
~~~

Thay bằng canonical fingerprint:

~~~text
search:v5:h2:<HMAC(tenantScope + allowedVisibility
                    + canonicalKeyword + filters + sort
                    + page + locale + rankingVersion)>
~~~

Lưu ý:

- Canonical keyword phải phản ánh search analyzer. Bỏ dấu, lowercase hoặc sửa chính tả tùy tiện có thể **làm sai query key**.
- Các search keywords dài, ngẫu nhiên hoặc chỉ một người dùng gọi có **HIT rate thấp**; có thể **bypass cache** thay vì giữ một bản truy vấn nhạy trong Redis.
- Nếu search results có quyền theo document, key cần scope thích hợp; HMAC chỉ che keyword, không ngăn cross-user leak.
- Không dùng raw keyword làm trace span name, metric label, exception message, Redis hash tag hoặc HTTP query log.
- Ngay cả HMAC key còn thể hiện hai lần tìm cùng một query; metadata truy cập cần được bảo vệ.

## 18. HMAC không làm mọi dữ liệu trong key trở nên vô hại

Giả sử application tạo:

~~~text
tenant:t7:user:alice@example.org:search:h2:<HMAC(keyword)>
~~~

Chỉ `keyword` được HMAC nhưng email vẫn rõ. Hoặc:

~~~text
customer:h2:<HMAC(email)>:phone=+84901234567
~~~

số điện thoại vẫn lộ. **Mọi thành phần do code nối thêm vào Redis physical key phải được kiểm toán**, gồm:

- Cache name từ `RedisCacheManager`.
- Key prefix `cacheName::`.
- Tenant namespace/grouping tags.
- Spring `KeyGenerator` hoặc SpEL `key`.
- `RedisCacheConfiguration.computePrefixWith(...)` khi được tùy chỉnh.
- Serializer của Redis key.
- Trường key của `CaffeineCache` và `toString()` khi debug.

Không coi key được bảo vệ chỉ vì một đoạn ở cuối có digest. Khi cung cấp cache key cho người vận hành trong dashboard, tốt nhất hiển thị **cache family, key version, TTL bucket, hit/miss**, không hiển thị canonical payload hay định danh cá nhân.

## 19. Redis: chính sách ACL, network và persistence vẫn cần thiết

Thiết kế HMAC key giảm dữ liệu thô nhưng Redis vẫn phải được bảo vệ:

| Biện pháp | Mục đích | Không thay thế |
| --- | --- | --- |
| Redis ACL tối thiểu | Hạn chế lệnh/key patterns theo role | Không khiến raw key an toàn |
| Network isolation + TLS | Giảm nguy cơ nghe lén/kết nối trái phép | Không bảo vệ key trong memory/backup |
| Giới hạn lệnh nguy hiểm | Không cho tài khoản app tùy tiện monitor/config/admin | Không thay logging redaction |
| Encryption at rest/backup | Bảo vệ dữ liệu sao lưu/lưu trữ | Không xóa metadata đã log ở nơi khác |
| TTL/eviction | Giới hạn thời gian và memory của entry hiện hành | Không xóa bản sao trong log/AOF/backup ngay |
| Kế hoạch secret rotation | Giảm tác hại khi HMAC secret có sự cố | Không sửa cached value sai quyền |
| Observability redaction | Giảm rò rỉ qua telemetry | Không sửa ứng dụng lưu raw key |

Nếu dùng Redis Cluster, lệnh nhiều key có hash slot constraints. Redis key tags `{...}` có thể tạo **hot slot** nếu nhóm quá nhiều keys; không dùng raw user ID/email trong tags để thuận tiện grouping.

**Quyền vận hành và backup phải tính tới khóa.** Việc chỉ encrypt cache values còn để lộ email/keyword trong key là một kiểm soát chưa đầy đủ.

## 20. Caffeine: cache local vẫn có rủi ro thông tin nhạy

Một cache Caffeine nằm trong JVM nên không có Redis `SCAN`, nhưng key có thể lộ qua:

- `LoadingCache` loader logs với `key.toString()`.
- Exception trace ghi raw input.
- Heap dump, profiler, debugger, support diagnostics.
- `Map` snapshot hoặc cache statistics handler do application tự tạo.
- Mã instrumentation tự gắn key thành metric labels.
- Thread-local/request context giữ bản raw key quá lâu.

Một record `QueryKey(String email, String token)` vẫn là cấu trúc chứa bí mật, kể cả khi cache local. HMAC hoặc opaque reference giúp giảm phơi bày ở key, nhưng **value vẫn có thể chứa PII**.

Đặt TTL, `maximumSize`/`maximumWeight`, không expose cache internals và cân nhắc **bypass** dữ liệu nhạy hoặc ít reuse. Nếu dùng Caffeine L1 + Redis L2, hai tầng phải dùng cùng **scope semantics**; không để L1 key thiếu tenant trong khi L2 có tenant, vì L1 HIT có thể bỏ qua Redis và trả sai dữ liệu.

## 21. Key rotation: đổi phiên bản HMAC không được tái dùng dữ liệu cũ sai

Khi cần thay HMAC secret:

~~~text
Trước: orders:v5:h1:<old-digest>
Sau:   orders:v5:h2:<new-digest>
~~~

Cách triển khai an toàn thường là **namespace version mới**:

1. Provision secret `h2` trong secret manager; cấp quyền cho replicas đúng scope.
2. Rollout code/config đồng bộ theo kế hoạch; tránh hai replicas dùng **cùng prefix `h2` nhưng secrets khác nhau**.
3. Request mới chỉ tạo key với `h2`, dẫn tới cache MISS tự nhiên và nạp lại từ nguồn.
4. Nếu cần chuyển tiếp, đánh giá **có nên đọc `h1` hay không**. Trong sự cố lộ secret hoặc thay quyền/query semantics, **không đọc lại h1** để tránh đưa dữ liệu cũ/không đáng tin vào luồng mới.
5. TTL/capacity khiến entry h1 dần bị thu hồi; có thể xóa namespace cũ bằng công cụ có kiểm soát, không scan/delete toàn Redis tùy tiện.
6. Audit logs/backups và tracing chứa key cũ theo chính sách retention; key rotation **không xóa lịch sử**.
7. Đo source QPS và cache hit trong rollout vì cache cold-start có thể tạo **stampede**.

Nếu rotate đồng thời với thay `queryPolicyVersion`, hãy quản lý rõ **key-schema version**, **HMAC key version** và **business source version**: ba khái niệm có mục đích khác nhau, không ghép tất cả thành một số mơ hồ.

## 22. Khi nào nên bỏ cache thay vì cố giấu key?

Có những workloads mà **chi phí privacy/consistency vượt lợi ích cache**:

- Danh sách yêu cầu reset password, OTP, quyền xác thực cực ngắn hạn.
- Tìm kiếm từ khóa nhạy và gần như không bao giờ lặp lại.
- Dữ liệu phải phản ánh revocation chính xác từng request.
- Truy vấn có personal context quá nhiều chiều, số key gần bằng số request.
- Giá trị chỉ lưu trong vài giây nhưng rủi ro xuất hiện trong backup/log kéo dài lâu.
- Query nhỏ, nguồn nhanh, HMAC/serialization/network Redis còn đắt hơn gọi nguồn.
- Dữ liệu thuộc diện cần xóa theo lịch retention/consent mà các bản sao cache/backup khó kiểm soát.

Một cache key an toàn **không bắt buộc phải tồn tại**. Các lựa chọn khác gồm đọc trực tiếp nguồn, cache tập dữ liệu **public không cá nhân hóa**, precompute kết quả tổng hợp không định danh, hoặc private ephemeral memory có quản lý vòng đời rõ.

## 23. Logs và tracing: không tái tạo rò rỉ ở tầng observability

Một key đã dùng HMAC an toàn hơn email/token thô, nhưng ghi toàn bộ keys vào logs/traces vẫn có thể tạo **liên kết hoạt động**, tăng retention và đưa dữ liệu sang hệ thống ngoài phạm vi.

Ví dụ không nên làm:

~~~java
log.info("cache lookup key={} query={}", key, rawQuery);
span.setAttribute("cache.key", key);
meterRegistry.counter("cache.hit", "key", key).increment();
~~~

Dòng cuối còn tạo một metric label theo mỗi key, làm **cardinality** bùng nổ. Thay bằng metadata không định danh:

~~~java
log.debug("cache lookup family={} outcome={} hmacVersion={}",
        "orders", "MISS", "h2");

meterRegistry.counter(
        "cache.lookup",
        "family", "orders",
        "operation", "GET",
        "outcome", "MISS").increment();
~~~

Đây là mã minh họa. Trong code thật dùng enum/constant để giới hạn label values, không dùng `tenantId`, `subjectRef`, raw keyword, email, token hoặc từng **HMAC digest riêng** làm metric label.

Những đường khó nhận ra:

- Lỗi deserialize và Redis timeout có thể đưa key vào exception message.
- `toString()` của DTO có thể ghi email hoặc claims.
- HTTP middleware log nguyên URL với `?q=...` hoặc `?token=...`.
- `MDC`, trace baggage và APM có thể truyền PII qua nhiều services.
- Profiler/debug endpoint có thể capture method arguments.
- Support ticket/screenshot có thể giữ key thô lâu hơn TTL.

**Quy tắc:** ghi **cache family, operation, outcome, error class, latency và trace ID ngẫu nhiên**. Không ghi canonical HMAC input, secret, raw token hay PII vào telemetry thông thường.

## 24. Không dùng từng key hoặc digest làm metric label

~~~text
Sai:
  cache_hit{key="orders:person@example.invalid:page=0"} 1
  redis_error{token="Bearer ..."} 1
  trace span name="GET /search?q=private-term"

Đúng hơn:
  cache_lookup_total{cache="orders", outcome="HIT"} 1
  cache_failure_total{cache="orders", operation="GET",
                      class="timeout"} 1
  trace span name="cache.get orders"
~~~

HMAC digest có thể che plaintext nhưng **mỗi digest vẫn là label unique**. HMAC không làm hệ thống metrics ít biến thể hơn.

Các nhãn hữu ích: cache family, backend Redis/Caffeine, GET/PUT/EVICT, HIT/MISS/ERROR, policy version, nhóm endpoint. Nếu cần phân tích hot keys, dùng sampling/aggregation có kiểm soát, không phát mọi key vào dashboard chung.

Nên đo thêm:

- Số lần key không hợp lệ bị reject trước lookup.
- Lỗi cache/get/evict, source fallback và stale reads.
- Tỷ lệ logs/traces bị phát hiện có synthetic PII trong test.
- Cross-tenant/cache-authorization failures.
- Số lượng keys cũ theo HMAC namespace sau rotation.

## 25. HMAC vẫn có side-channel qua mẫu truy cập

Ngay cả khi không biết HMAC secret, người quan sát keyspace có thể thấy:

~~~text
orders:v5:h2:ABC...   được truy cập 500 lần/ngày
orders:v5:h2:DEF...   được truy cập 1 lần/tháng
~~~

Từ tần suất, TTL và thời điểm HIT có thể suy ra **mức hoạt động và tính lặp lại**, nhất là khi kết hợp nguồn dữ liệu khác.

1. Không tuyên bố HMAC là ẩn danh hoàn toàn.
2. Hạn chế ai xem được keyspace, key counts, timings và traces.
3. Không công khai endpoint báo HIT/MISS theo user chưa xác thực.
4. Đánh giá **timing side-channel** khi endpoint có thể bị dò tài khoản tồn tại hay không.
5. Tách HMAC theo purpose/environment và giới hạn retention.
6. Dữ liệu cực nhạy có thể cần bypass cache hoặc private state thay vì shared Redis.

Một email tồn tại được cache HIT nhanh nhưng email không tồn tại luôn truy vấn DB chậm có thể giúp attacker **enumerate accounts**. Đây là rủi ro ngoài việc ai nhìn được key.

## 26. Negative caching: “không tìm thấy” cũng có thể lộ thông tin

Một hệ thống tra cứu tài khoản có thể cache:

~~~text
subject lookup -> FOUND(user)
subject lookup -> NOT_FOUND
~~~

Ngay cả khi key dùng HMAC, status, latency hoặc message trả về vẫn có thể tiết lộ account existence.

Cần:

- Authentication, authorization và rate limit phù hợp **trước truy vấn**.
- `NOT_FOUND` chỉ được tạo từ **source lookup thành công**, không từ Redis timeout hoặc DB unavailable.
- Negative result có TTL ngắn và invalidation khi account được tạo hoặc quyền đổi.
- Không lưu `PERMISSION_DENIED` như `NOT_FOUND` chung mọi scope; user được quyền có thể HIT kết quả âm của user khác.
- Với endpoint login/reset password nhạy, cân nhắc **không cache** và response policy hạn chế enumeration.
- Không sử dụng Redis `nil` như bằng chứng nguồn xác nhận account không tồn tại.

Khóa khó đoán không giải quyết rủi ro **khác biệt phản hồi**.

## 27. Unit test: khóa không lộ input nhưng vẫn phân tách scope

Những thuộc tính tối thiểu:

| Thuộc tính | Kỳ vọng |
| --- | --- |
| Input có email/phone giả | Key không chứa plaintext |
| Token giả không thuộc canonical query | Không bị đưa vào key |
| Cùng canonical query + secret/version | Cùng key |
| Khác tenant hoặc subject đối với data riêng | Khác key |
| Khác permission version | Khác key nếu quyền ảnh hưởng result |
| Khác filter/sort/page | Khác key |
| URL param khác thứ tự nhưng tương đương | Cùng key |
| Khác family/schema/HMAC version | Khác namespace/key |
| Null/empty có semantics khác | Khác key hoặc reject |
| Nhiều threads | Factory không chia sẻ `Mac` mutable |
| Key format | Prefix/version đúng và digest đủ độ dài |
| Request unauthorized | Không gọi cached service |

Ví dụ JUnit 5 với dữ liệu test tổng hợp:

~~~java
@Test
void keyDoesNotExposeRawPersonalInput() {
    byte[] secretForTest = new byte[32];
    new SecureRandom().nextBytes(secretForTest);

    HmacCacheKeyFactory keys =
            new HmacCacheKeyFactory(secretForTest, "h2");
    String key = keys.fingerprint(
            "orders", "v5",
            List.of("tenant-t7", "person@example.invalid",
                    "permission-v4", "page=0", "size=20"));

    assertFalse(key.contains("person@example.invalid"));
    assertTrue(key.startsWith("orders:v5:h2:"));
    assertEquals(64,
            key.substring(key.lastIndexOf(':') + 1).length());
}
~~~

Các imports JUnit 5, `SecureRandom` và `List` được lược bỏ. `person@example.invalid` là **test-only data**, không đại diện người thật. Trong hệ thống thật, ưu tiên internal subjectRef đáng tin thay cho email trước khi HMAC nếu business không phụ thuộc email.

**Không dừng ở bài test “key không chứa email”:** một key bị thiếu tenant cũng không chứa email, nhưng có thể làm hai users trả chung dữ liệu. Cần test cả equality và inequality theo ngữ nghĩa.

## 28. Integration test: Redis physical keys, log và nhiều replicas

Dùng Redis **riêng trong test**, synthetic inputs và quyền quan sát được phê duyệt:

1. Gọi API với email, phone, keyword và token giả.
2. Xác minh Spring Cache thực sự dùng safe key factory, không âm thầm fallback default key.
3. Kiểm tra Redis **physical keys kể cả cache prefix**, xác minh không có synthetic PII/token thô.
4. Kiểm tra application logs/tracing test không chứa các input tổng hợp.
5. Test tenant t7 không đọc được cache của t8 với cùng filter/page.
6. Test permission revoke/version bump không nhận cached value ngoài quyền.
7. Hai Spring replicas có cùng HMAC secret/version tạo cùng key cho cùng trusted query.
8. Cố tình lệch secret nhưng giữ version trong test: phát hiện cấu hình và tránh hiểu nhầm về HIT rate.
9. Rotate h1→h2, xác minh không reuse old namespace nếu chính sách cấm.
10. Test Redis backup/retention policy và access controls.
11. Tạo nhiều unique queries, xác minh metrics không có labels per-key/per-user.
12. Inject Redis timeout: không trả cached value sai scope hay log key thô trong exception.

**Không bật `MONITOR` hoặc chạy `KEYS *` tùy tiện trên Redis production** để thử; đây là thao tác vận hành nhạy và có thể tác động hệ thống. Tập trung fault/security tests trong môi trường cô lập.

## 29. Kiểm thử tính đúng đắn cùng với tính riêng tư

Một key không lộ PII vẫn có thể **trả sai dữ liệu** nếu thiếu tenant, permission scope hoặc phiên bản business.

Giả sử nguồn dữ liệu thử nghiệm:

~~~text
Tenant t7 / User A -> Orders [A-1, A-2]
Tenant t7 / User B -> Orders [B-1]
Tenant t8 / User A -> Orders [X-1]

A/t7 GET page=0 -> MISS, trả [A-1,A-2].
B/t7 GET page=0 -> KHÔNG HIT cùng entry của A.
A/t8 GET page=0 -> KHÔNG HIT cùng entry của A/t7.
A/t7 GET lại     -> HIT đúng [A-1,A-2].
~~~

Những test bổ sung:

- User A bị thu hồi quyền: request sau không được nhận cached value quyền cũ theo consistency contract.
- User A đổi email nhưng giữ internal subjectRef và scope: **không** phải tạo key mới nếu kết quả không phụ thuộc email.
- Hai users cùng keyword nhưng khác quyền document: **không** dùng chung cached search result.
- Hai URL khác thứ tự tham số nhưng cùng ngữ nghĩa: key giống nhau trong **cùng scope**.
- `sort=asc` và `sort=desc`, `page=0` và `page=1`: key khác nhau.
- Cache MISS/ERROR vẫn dẫn đến repository query có tenant/ACL filter hợp lệ.
- Method `@Cacheable` thực sự được gọi qua Spring proxy; self-invocation có thể bypass interceptor.

Dùng **query-equivalence tests** với dataset kiểm soát để so cả membership, order, page metadata và permissions; so hash equality một mình không chứng minh hai result tương đương.

## 30. Vòng đời dữ liệu: TTL không xóa tất cả bản sao key

Xóa một Redis key theo TTL, DEL hoặc eviction **không đồng nghĩa**:

- Mọi RDB snapshot hoặc AOF backup trước đó đã biến mất.
- Redis replica, bản sao khôi phục hoặc environment debug không còn key.
- Application log, tracing/APM và support ticket đã xóa.
- Heap dump, profiler capture, analytics event đã hết retention.
- Một client cũ không tiếp tục tạo key raw sau khi rollout code mới.

**Data retention** phải quản lý từng nơi có bản sao và quyền truy cập của nó. Nếu key chứa PII thô rồi đặt TTL 60 giây, đó không phải bảo đảm dữ liệu cá nhân sẽ biến mất khỏi mọi hệ thống sau 60 giây.

HMAC giảm raw data ở keyspace nhưng **không sửa bản raw từng bị log trước đó**; cached value còn PII vẫn cần bảo vệ/xóa riêng. Một yêu cầu xóa dữ liệu có thể cần rà soát cả backups và retention policies theo quy trình tổ chức.

## 31. Ứng phó khi đã lộ khóa chứa secret hoặc PII

Nếu phát hiện namespace cũ từng dùng `session:<token>` hoặc `profile:<email>`, cần xử lý như vấn đề dữ liệu, không chỉ đổi string prefix:

1. **Chặn ghi mới:** thay key factory, tránh raw key trong logs/traces.
2. **Đánh giá phạm vi:** Redis keyspace, replicas, backups, APM, heap dumps, support exports.
3. **Nếu bearer token có thể bị lộ**, đánh giá revoke/rotate token theo incident process; chỉ DEL key không vô hiệu hóa credential.
4. **Thu hẹp truy cập** các hệ thống liên quan và giữ bằng chứng theo quy trình kiểm soát.
5. **Purge namespace cũ có kế hoạch**, không dùng `FLUSHALL` tùy tiện gây outage hoặc xóa dữ liệu ngoài phạm vi.
6. **Xử lý copies ngoài Redis** theo retention/deletion obligations của tổ chức.
7. **Rotate HMAC secret** nếu bị lộ; công bố version mới và đo cache cold start.
8. **Thêm kiểm thử release gates** cho leak qua key, serializer, tracing, logging và metrics.
9. **Theo dõi HIT rate/source QPS** sau purge để không biến việc khắc phục thành cache stampede.
10. **Không đính raw key đã lộ** vào report hay ticket rộng rãi; dùng identifier của sự cố và dữ liệu tổng hợp đã che.

Đổi Redis password hoặc bật TLS riêng không khắc phục email/token đã được ghi vào logs. Đó là các bề mặt rủi ro **khác nhau** cần xử lý riêng.

## 32. Hiệu năng và dung lượng của khóa an toàn

HMAC-SHA-256 thêm một phép tính cho mỗi lookup. Chi phí này thường nhỏ so với Redis network/DB query trong nhiều use case, nhưng cần **đo theo QPS thực tế** thay vì giả định bằng 0.

Dạng:

~~~text
orders:v5:h2:<64-hex-character-digest>
~~~

có chiều dài ổn định, dễ giới hạn và không lộ trực tiếp canonical input. Tuy nhiên mỗi key trong Redis có overhead của object metadata/allocator bên cạnh bytes, value và replication cost.

Giả sử **100.000 keys**, riêng **64 ký tự hex ASCII** tương đương:

\[
100{,}000\times64=6{,}400{,}000\ \text{bytes}
\approx6.4\ \text{MB}
\]

trước prefix, metadata và Redis memory overhead. Đây là phép tính **minh họa kích thước digest**, không phải số đo `used_memory` hay footprint toàn bộ cache. Nếu số keys hàng chục triệu, key length có thể đáng quan tâm; muốn rút ngắn digest phải phân tích **collision probability và threat model**, không cắt tùy tiện.

Ba trục cần tối ưu cùng lúc:

1. **Bảo mật:** không lộ plaintext và kiểm soát metadata/linkability.
2. **Correctness:** tenant/scope/filter/page/version được phân biệt đúng.
3. **Hiệu năng:** canonicalization tạo reuse, tránh long-tail churn, TTL/capacity và HMAC cost được đo.

Nếu một user tạo một triệu search queries không lặp, HMAC vẫn tạo một triệu keys; cần admission/rate limit/bypass chứ không chỉ đổi hash algorithm.

## 33. Case study: SaaS orders đổi từ key email thô sang HMAC

Một ứng dụng SaaS có 12 Spring Boot replicas, Redis shared cache và Caffeine local cho cấu hình. Trong quá trình điều tra latency, team phát hiện keys như:

~~~text
order-list:t7:email=person@example.invalid:status=PAID:page=0
order-list:t7:email=person@example.invalid:status=PAID:page=1
~~~

Một exception handler còn log toàn bộ cache key khi Redis timeout, khiến email xuất hiện trên APM. Redis ACL và TLS đã được cấu hình, nhưng điều này **không ngăn leakage vào logs**.

### Thiết kế thay thế

1. **Phân loại:** danh sách đơn hàng riêng theo tenant, subject và quyền; email không phải chiều xác định kết quả khi đã có trusted internal subjectRef.
2. **Ranh giới quyền:** facade xác thực principal/tenant trước khi gọi cached service.
3. **DTO đáng tin:** tạo `TrustedOrderQuery` có `tenantRef`, `subjectRef`, `permissionVersion`, `status`, `orderedSort`, page/size, projection.
4. **Canonical hóa:** repository và key generator dùng cùng normalized DTO.
5. **HMAC:** tạo `orders:v5:h2:<digest>`, secret từ secret manager, domain-separated và versioned.
6. **Redis/TTL:** entry value được bảo vệ, TTL phù hợp; không trông chờ TTL dọn logs/backups.
7. **Permission changes:** revocation hoặc policy version mới làm old cached value không thể phục vụ ngoài quyền.
8. **Logs/APM:** ghi family/outcome/latency/error class thay vì email/token/digest.
9. **Rollout:** triển khai h2 và tránh reuse namespace cũ nếu key/raw dữ liệu từng rò; dự báo cold misses để bảo vệ DB.
10. **Cleanup:** xử lý keys cũ, backups, telemetry và quyền truy cập theo kế hoạch.
11. **Tests:** cross-tenant, permission changes, two-replica key equivalence, physical key inspection và synthetic PII log scan.
12. **Observability:** đo Redis HIT/MISS, DB QPS, p95/p99, memory/capacity và leak regressions.

### Tiêu chí thành công

- Hai users giống filter/page nhưng scope riêng không thể HIT cùng cached order page.
- Một user đổi email không vô tình tạo key mới khi data thật sự không phụ thuộc email.
- Spring cache HIT không bỏ qua authorization.
- Redis key, logs, trace và metric labels không chứa raw email/token/search keyword.
- Khi Redis lỗi, fallback có budget và không làm database quá tải.
- Sau rotation, không đọc lại entries h1 bị coi là không đáng tin.
- Các chỉ số p99, source QPS và hit rate vẫn nằm trong ngân sách vận hành.

**Mục tiêu không chỉ là “ẩn email”.** Đó là giảm dữ liệu cá nhân trên toàn đường cache mà vẫn trả đúng dữ liệu cho đúng người.

## 34. Checklist thiết kế và triển khai

~~~yaml
# Checklist minh họa, không phải cấu hình Spring/Redis có thể chạy trực tiếp.
service: DATA_CACHING
chapter: Bảo mật
topic: Không đưa bí mật và dữ liệu cá nhân không cần thiết vào khóa
keyPolicy:
  rawCredentials: forbidden
  rawEmailPhoneAddress: avoid
  rawSearchKeywords: avoid
  tenantAndSubjectScope: trusted-if-required
  permission: server-derived-and-checked-before-hit
  canonicalQuery: same-semantics-as-source
  representationVersion: explicit-if-needed
  encoding: opaque-hmac-when-appropriate
crypto:
  algorithm: HMAC-SHA-256
  secretSource: managed-secret
  purposeAndEnvironment: isolated
  keyVersion: explicit
  rotation: versioned-namespace
storage:
  redisAcl: least-privilege
  networkAndTls: enforced
  persistenceBackups: retention-controlled
  caffeineHeapDumps: restricted
  ttl: bounded-not-full-erasure
telemetry:
  logs: no-raw-key-or-sensitive-args
  metrics: no-per-key-or-per-user-labels
  tracing: no-secret-or-personal-query
correctness:
  authorization: before-cache-hit
  tenantIsolation: tested
  permissionRevocation: checked-or-invalidated
  cacheError: distinct-from-not-found
validation:
  - physical-redis-keys-in-isolated-test
  - synthetic-pii-log-scanning
  - deterministic-key-properties
  - cross-tenant-authorization-tests
  - hmac-rotation-and-mixed-replica-tests
  - key-cardinality-and-source-qps
~~~

Trước deploy, trả lời được:

1. Có raw password, access/refresh token, session ID hoặc OTP trong **key, cache name, prefix hay hash tag** không?
2. Email, phone, địa chỉ, query keyword và customer ID có thật sự cần đưa vào key?
3. Scope tenant/user/permission được tạo từ đâu? Có được xác minh **trước cache HIT** không?
4. Có nhầm SHA-256 không khóa với một biện pháp ẩn danh không thể đảo ngược không?
5. HMAC secret có entropy tốt, secret manager, version và rotation plan không?
6. Canonical query có đủ filter, sort, page, locale và projection khi ảnh hưởng kết quả không?
7. Spring default key generator hoặc `toString()` có thể phơi raw DTO không?
8. Logs, trace/APM và metrics có raw key hoặc per-digest labels không?
9. Redis ACL/TLS, backups, TTL và heap dumps đã có chính sách truy cập/retention chưa?
10. Quyền bị thu hồi có còn được cache đáp ứng nhầm không?
11. Khi xoay HMAC secret, tất cả replicas có đồng nhất key version/secret không?
12. Có test physical Redis key và telemetry bằng **dữ liệu giả** không?
13. Khi xử lý sự cố có kế hoạch xóa namespace mà không gây outage hoặc mất dữ liệu khác không?

## 35. Câu hỏi tự kiểm tra

1. Vì sao Redis key có thể là dữ liệu nhạy ngay khi value được mã hóa?
2. Ngoài Redis memory, những hệ thống nào có thể giữ bản sao key?
3. Vì sao không được đưa access token, session ID hoặc OTP thô vào cache key?
4. Email/phone là dữ liệu cá nhân dù không phải password: hậu quả của việc lưu trong key là gì?
5. UUID hoặc account ID có luôn là dữ liệu vô danh không? Vì sao?
6. Khi bỏ raw tenant ID, làm gì để đảm bảo cache không lẫn hai tenants?
7. Với một trang sản phẩm public hoàn toàn giống nhau cho mọi user, đưa user ID vào key có cần không?
8. Vì sao SHA-256(email) không bảo vệ tốt trước dictionary attack?
9. HMAC cải thiện gì so với SHA-256 không khóa?
10. Người quan sát HMAC key còn có thể suy ra thông tin gì từ tần suất và timing?
11. Domain separation giúp gì khi orders và search có cùng input?
12. Vì sao canonical encoding có length-prefix hơn nối strings không phân tách?
13. Một key đơn hàng riêng cần những chiều nào: tenant, subject, quyền, filter, sort, page?
14. Nếu người dùng bị thu hồi quyền, HMAC subjectRef có tự ngăn HIT cũ không?
15. Tại sao authorization chỉ nằm trong method body có thể bị bỏ qua bởi `@Cacheable` HIT?
16. Ranh giới security facade và cached service nên bố trí thế nào?
17. Khi search keyword nhạy nhưng hiếm lặp lại, có nên cache trong Redis shared?
18. Nếu cache prefix chứa email thô còn suffix là HMAC, key có an toàn chưa?
19. Redis TLS và ACL có loại bỏ nguy cơ lộ raw PII trong application logs không?
20. Caffeine local có thể lộ key qua những nơi nào?
21. Xoay HMAC secret từ h1 sang h2 có thể làm source QPS thay đổi ra sao?
22. Vì sao không nên đọc lại h1 nếu secret h1 đã bị lộ hoặc query policy thay đổi?
23. Negative caching account existence có thể tạo user enumeration bằng status/latency thế nào?
24. Tại sao một HMAC digest không nên trở thành metric label per-key?
25. Redis DEL sau 60 giây có chứng minh AOF backup và traces không còn key không?
26. Hãy mô tả unit/integration test đảm bảo cùng query/scope cùng key, khác tenant khác key và không lộ email.
27. Khi nào nên bypass cache thay vì chỉ tăng mức che giấu key?
28. Nếu JWT thực từng nằm trong key, cần xử lý gì ngoài đổi key format?

## 36. Kết luận: tối thiểu hóa khóa mà không mất tính cách ly

**Không đưa bí mật và dữ liệu cá nhân không cần thiết vào khóa** là nguyên tắc bảo mật cốt lõi trong **DATA_CACHING**. Tên khóa có thể xuất hiện ở Redis keyspace, logs, traces, heap dumps, backups và công cụ vận hành; vì vậy **TLS, Redis ACL và TTL riêng lẻ không đủ** nếu key chứa token, email, phone hoặc nội dung tìm kiếm nhạy cảm.

Một key nên được tạo từ **các chiều nghiệp vụ tối thiểu nhưng đầy đủ**: tenant và quyền đã xác thực, filter/sort/page đã chuẩn hóa, phiên bản representation và policy khi cần. Dùng **opaque reference và HMAC-SHA-256** với secret được quản lý khi cần che những trường có thể đoán, đồng thời hiểu HMAC là một dạng **pseudonymization có thể liên kết**, không phải encryption hay authorization.

Với **Caffeine, Redis và Spring Cache**, phải kiểm tra cả physical key prefix, Spring key generator, proxy và ranh giới authorization, logs/metrics/traces, TTL/invalidation, retention và secret rotation. Đo HIT/MISS, p95/p99, dung lượng và source QPS **cùng với** cross-tenant isolation và nguy cơ rò rỉ thông tin.

**Một khóa cache tốt không chỉ phân biệt đúng kết quả: nó còn không ghi lại những bí mật hệ thống không cần giữ, và không bao giờ thay thế quyền kiểm tra truy cập của nguồn có thẩm quyền.**
