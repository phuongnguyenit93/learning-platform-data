# Xác thực bằng tài khoản, API key và service account

## 1. Xác thực và phân quyền là hai bước khác nhau

Khi một ứng dụng gọi Elasticsearch, cluster cần trả lời hai câu hỏi: ai đang gửi request và danh tính đó được phép làm gì?

- **Authentication (xác thực)** xác minh danh tính của người hoặc dịch vụ gửi request.
- **Authorization (phân quyền)** kiểm tra các role và privilege của danh tính đó có cho phép thực hiện thao tác hay không.

Ví dụ, một ứng dụng gửi yêu cầu tìm kiếm đơn hàng. Elasticsearch có thể xác thực thành công tài khoản `orders_api`, nhưng nếu role của tài khoản chỉ cho phép đọc `products-*`, request tới `orders-*` vẫn bị từ chối.

Elasticsearch hỗ trợ nhiều cách gửi thông tin xác thực qua HTTP:

| Cơ chế | HTTP Authorization scheme | Trường hợp sử dụng |
|---|---|---|
| Username và password | `Basic` | Người dùng, quản trị viên hoặc tài khoản ứng dụng trong realm phù hợp. |
| API key | `ApiKey` | Ứng dụng, job hoặc client cần credential riêng với quyền giới hạn và vòng đời có thể quản lý. |
| Bearer token | `Bearer` | Token từ token service hoặc service account token. |

Bài học thuộc chương **Bảo mật** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Xác thực đúng cách giúp các ứng dụng và người vận hành truy cập cluster theo đúng quyền cần thiết.

Sau bài học, bạn có thể tạo user và role riêng, gửi Basic authentication, tạo API key có giới hạn, dùng service account token cho tích hợp phù hợp, kiểm tra danh tính đã xác thực và thu hồi credential khi không còn sử dụng.

## 2. Realm xác minh danh tính người dùng

Elasticsearch dùng **authentication realm** để xác minh người gửi request. Một realm là nguồn danh tính và cơ chế xác thực, ví dụ:

- `native`: lưu user trong index bảo mật của Elasticsearch và quản lý qua Security APIs hoặc Kibana.
- `file`: đọc user từ file cấu hình trên từng node; chỉ phù hợp các kiểu triển khai hỗ trợ file realm như self-managed và ECK.
- `ldap` hoặc `active_directory`: tích hợp hệ thống danh tính doanh nghiệp.
- `pki`: xác thực dựa trên chứng thư X.509.
- Các realm tích hợp khác có thể hỗ trợ SAML, OpenID Connect hoặc Kerberos tùy kiến trúc và deployment.

Native realm có sẵn và được bật mặc định trong cấu hình thông thường nếu không bị vô hiệu hóa hoặc thay đổi realm chain. Với native realm, user và role được quản lý tập trung trong cluster.

Realm chỉ xác định người dùng là ai. Quyền truy cập sau đó được quyết định bởi role mà user nhận được trực tiếp hoặc thông qua role mapping.

## 3. Tài khoản người dùng, role và privilege

Không nên gán quyền trực tiếp theo cảm tính cho từng request. Hãy thiết kế role theo nhiệm vụ, sau đó gán role cho user.

Ví dụ:

```text
User: orders_api
  └── Role: orders_reader
        ├── Index pattern: orders-*
        └── Privileges: read, view_index_metadata
```

Một role có thể chứa:

- **Cluster privileges**: quyền trên cluster, ví dụ `monitor`, `manage_security`, `manage_api_key`.
- **Index privileges**: quyền trên index hoặc data stream, ví dụ `read`, `write`, `create_index`, `view_index_metadata`.
- **Application privileges**: quyền do ứng dụng tích hợp định nghĩa.
- **Run-as privileges**: cho phép thực thi request dưới danh tính user khác trong các deployment hỗ trợ.

Một user có thể có nhiều role. Quyền hiệu lực là tổng hợp các quyền được cấp qua các role, vì vậy một role rộng có thể làm mất ý nghĩa của một role giới hạn khác.

Hãy dùng least privilege: cấp đúng index pattern và thao tác mà ứng dụng cần. Không dùng role `superuser` hoặc `all` cho tài khoản chỉ đọc dữ liệu.

## 4. Tạo role chỉ đọc cho ứng dụng

Tạo role `orders_reader` chỉ cho phép đọc các index `orders-*` và xem metadata cần thiết:

```http
PUT /_security/role/orders_reader
{
  "description": "Read access to order indices for the orders API",
  "cluster": [],
  "indices": [
    {
      "names": ["orders-*"],
      "privileges": [
        "read",
        "view_index_metadata"
      ]
    }
  ]
}
```

Giải thích:

- `cluster: []`: role không được cấp cluster privilege.
- `names`: index pattern mà role được phép truy cập.
- `read`: cho phép các thao tác đọc document phù hợp.
- `view_index_metadata`: cho phép xem metadata cần thiết cho một số thao tác đọc và khám phá index.

Nếu ứng dụng cần ghi document, hãy tạo role khác với privilege cụ thể như `index`, `create_doc` hoặc `write` tùy hành vi. Không cấp `all` chỉ để làm cho một request ghi hoạt động.

API quản lý role yêu cầu cluster privilege `manage_security`. Role API là cách được khuyến nghị để quản lý role trong native realm; role được định nghĩa trong file không thể được sửa bằng API này.

## 5. Tạo user trong native realm

Sau khi có role, tạo user ứng dụng:

```http
POST /_security/user/orders_api
{
  "password": "REPLACE_WITH_A_STRONG_PASSWORD",
  "roles": [
    "orders_reader"
  ],
  "full_name": "Orders API",
  "email": "orders-api@example.com",
  "enabled": true
}
```

Các thuộc tính chính:

- `password`: mật khẩu user; truyền qua kết nối HTTPS.
- `roles`: danh sách role gán cho user.
- `full_name`, `email`: thông tin mô tả tùy chọn.
- `enabled`: bật hoặc vô hiệu hóa user.

Tạo user yêu cầu quyền quản lý bảo mật phù hợp, thông thường là `manage_security`. Chỉ tài khoản quản trị mới nên được cấp quyền này.

Không đưa mật khẩu thật vào tài liệu, source code, Git, shell history hoặc log. Trong ví dụ, chuỗi `REPLACE_WITH_A_STRONG_PASSWORD` chỉ là placeholder.

## 6. Gửi Basic authentication

Basic authentication mã hóa chuỗi `username:password` bằng Base64 rồi gửi trong HTTP header:

```http
Authorization: Basic <base64(username:password)>
```

Ví dụ dùng curl:

```bash
curl --user 'orders_api' 'https://es.example.com:9200/orders-2026/_search'
```

Với lệnh trên, curl sẽ hỏi password tương tác thay vì đưa password trực tiếp vào command line.

Base64 chỉ là encoding, không phải mã hóa bảo mật. Nếu request đi qua HTTP không mã hóa, người có thể quan sát traffic có thể khôi phục username và password. Luôn dùng HTTPS với chứng thư được client tin cậy.

Không truyền credential trong query string hoặc URL. URL thường xuất hiện trong access log, proxy log, browser history và hệ thống quan sát.

Basic auth phù hợp với thao tác quản trị hoặc môi trường cần user identity, nhưng ứng dụng production nên dùng tài khoản dịch vụ riêng với role giới hạn và quản lý secret tập trung.

## 7. Built-in users và tài khoản quản trị

Elasticsearch có một số built-in users dành cho mục đích quản trị hoặc giao tiếp nội bộ giữa các thành phần. Ví dụ thường gặp:

- `elastic`: superuser dùng cho bootstrap và quản trị khẩn cấp.
- `kibana_system`: tài khoản hệ thống mà Kibana có thể dùng trong các cấu hình tương thích.
- Các tài khoản hệ thống khác dành cho Beats, Logstash hoặc thành phần Stack tùy phiên bản.

Không dùng `elastic` cho ứng dụng thông thường. Nếu credential superuser bị lộ, toàn bộ cluster có thể bị kiểm soát.

Với tích hợp Kibana hiện đại, service account `elastic/kibana` và service account token là lựa chọn được thiết kế riêng cho giao tiếp Kibana với Elasticsearch. Cách cấu hình cụ thể phụ thuộc phiên bản và phương thức triển khai.

Built-in users, service accounts và user ứng dụng là các loại danh tính khác nhau. Không thay mật khẩu của tài khoản nội bộ hoặc sửa role hệ thống nếu chưa hiểu thành phần nào đang sử dụng credential đó.

## 8. Xác minh danh tính đã xác thực

Dùng Authenticate API:

```http
GET /_security/_authenticate
```

API trả về thông tin danh tính của request hiện tại, có thể gồm:

- `username`: tên user hoặc principal.
- `roles`: các role được gán.
- `authentication_realm`: realm đã xác thực user.
- `lookup_realm`: realm dùng để tra cứu thông tin user.
- `authentication_type`: kiểu xác thực.
- Thông tin API key hoặc token nếu request dùng credential tương ứng.

Ví dụ response rút gọn:

```json
{
  "username": "orders_api",
  "roles": [
    "orders_reader"
  ],
  "authentication_realm": {
    "name": "native",
    "type": "native"
  },
  "authentication_type": "realm"
}
```

Response thực tế có thêm field và có thể khác nhau theo loại credential. API trả HTTP 401 nếu không xác thực được request.

Authenticate API rất hữu ích khi debug: thay vì suy đoán ứng dụng đang dùng user nào, hãy kiểm tra trực tiếp danh tính và realm mà Elasticsearch nhìn thấy.

## 9. API key là gì?

API key là credential riêng được Elasticsearch tạo để client xác thực mà không cần gửi lại username và password của user.

API key gồm:

- `id`: định danh dùng để quản lý hoặc thu hồi key.
- `api_key`: phần secret của key.
- `encoded`: chuỗi Base64 của `id:api_key`, dùng trực tiếp trong HTTP Authorization header.
- `name`, metadata và expiration nếu được cấu hình.

API key được tạo bởi API key service. API key không tự có quyền tùy ý: quyền hiệu lực bị giới hạn bởi quyền của user tạo key và role descriptor được gán cho key.

Một key riêng cho từng ứng dụng hoặc môi trường giúp quản lý vòng đời độc lập. Ví dụ `orders-api-prod`, `orders-api-staging` và `nightly-report` nên dùng key riêng để có thể thu hồi từng credential mà không ảnh hưởng các thành phần khác.

## 10. Tạo API key có giới hạn quyền

User hiện tại cần privilege `manage_own_api_key` để tạo API key cho chính mình.

Ví dụ tạo key chỉ đọc các index `orders-*`, có thời hạn 30 ngày:

```http
POST /_security/api_key
{
  "name": "orders-api-prod",
  "expiration": "30d",
  "role_descriptors": {
    "orders_reader_key": {
      "cluster": [],
      "indices": [
        {
          "names": ["orders-*"],
          "privileges": [
            "read",
            "view_index_metadata"
          ],
          "allow_restricted_indices": false
        }
      ]
    }
  },
  "metadata": {
    "application": "orders-api",
    "environment": "production"
  }
}
```

Response thành công có dạng:

```json
{
  "id": "API_KEY_ID",
  "name": "orders-api-prod",
  "expiration": 1790000000000,
  "api_key": "API_KEY_SECRET",
  "encoded": "BASE64_ENCODED_ID_AND_SECRET"
}
```

Giá trị trong response chỉ minh họa. Hãy lưu `encoded` vào secret manager ngay khi tạo; không thể khôi phục secret từ ID sau khi đã bỏ mất response ban đầu.

Nếu bỏ `expiration`, API key mặc định không hết hạn. Với credential ứng dụng, nên đặt expiration và có lịch xoay vòng.

## 11. API key không thể cấp quyền vượt quá owner

Khi tạo API key, Elasticsearch kết hợp hai nguồn quyền:

1. Role descriptors được chỉ định cho API key.
2. Snapshot quyền của user sở hữu key tại thời điểm tạo hoặc cập nhật.

Quyền hiệu lực là **giao của hai tập quyền**. API key không thể vượt quá quyền mà owner có.

Nếu không khai báo `role_descriptors` hoặc gửi object rỗng, API key kế thừa snapshot quyền của user tại thời điểm tạo. Cách này tiện nhưng dễ cấp quá nhiều quyền nếu user có nhiều role.

Ví dụ user có quyền đọc `orders-*` và quản trị một số index khác. Nếu tạo key không có role descriptor, key có thể mang toàn bộ snapshot quyền của user. Vì vậy, hãy chỉ định role descriptor rõ ràng cho key ứng dụng.

Một API key được tạo bằng một API key khác không thể được cấp privilege. Elasticsearch từ chối việc tạo key con có quyền; nếu tạo key con không có privilege thì key đó không thể gọi API được bảo vệ.

## 12. Dùng API key trong request

API key sử dụng scheme `ApiKey` và giá trị `encoded` trong header:

```http
Authorization: ApiKey <encoded-api-key>
```

Ví dụ:

```bash
curl -H 'Authorization: ApiKey REPLACE_WITH_ENCODED_KEY'   'https://es.example.com:9200/orders-2026/_search'
```

Không dùng riêng trường `api_key` làm giá trị header. Hãy dùng trường `encoded` do API tạo key trả về, hoặc tự encode chính xác cặp `id:api_key`.

API key phù hợp với ứng dụng, script tự động hóa và client cần credential độc lập với password. Không chia sẻ cùng một key cho nhiều ứng dụng không liên quan, vì khi cần thu hồi sẽ không thể tách ảnh hưởng.

## 13. Xem thông tin và kiểm tra API key

Có thể truy vấn API key theo ID, tên hoặc các tiêu chí quản lý qua Security APIs. Ví dụ tìm key theo tên:

```http
GET /_security/api_key?name=orders-api-prod
```

Hoặc dùng Query API để lọc key theo điều kiện:

```http
POST /_security/_query/api_key
{
  "query": {
    "term": {
      "name": {
        "value": "orders-api-prod"
      }
    }
  }
}
```

Khi kiểm tra quyền, chú ý:

- `username` và `realm`: owner của key.
- `role_descriptors`: quyền được gán cho key.
- `limited_by`: snapshot quyền của owner giới hạn key.
- `expiration`: thời điểm hết hạn nếu có.
- `invalidated`: key đã bị thu hồi hay chưa.

Không chỉ nhìn role descriptor. Quyền thực tế phải được đánh giá theo cả `role_descriptors` và `limited_by`.

## 14. Thu hồi API key

Khi ứng dụng ngừng hoạt động, key bị lộ hoặc credential cần xoay vòng, hãy invalidate key:

```http
DELETE /_security/api_key
{
  "id": "API_KEY_ID"
}
```

Có thể thu hồi theo tên hoặc theo owner nếu tài khoản có privilege phù hợp. Các quyền thường dùng gồm:

- `manage_own_api_key`: chỉ quản lý key do chính user sở hữu.
- `manage_api_key`: quản lý REST API key rộng hơn.
- `manage_security`: quyền quản trị bảo mật tổng quát, gồm cả các loại key khác theo phạm vi API.

Key đã invalidate không thể xác thực request mới. Thông tin key vẫn có thể được truy vấn trong khoảng thời gian lưu giữ trước khi Elasticsearch tự xóa record.

Quy trình xoay vòng an toàn:

1. Tạo key mới với quyền và expiration phù hợp.
2. Cập nhật secret ở ứng dụng.
3. Xác minh ứng dụng đã dùng key mới.
4. Thu hồi key cũ.
5. Kiểm tra log và lỗi xác thực sau khi chuyển đổi.

## 15. Service account là gì?

Service account là danh tính dành cho một dịch vụ bên ngoài cần kết nối với Elasticsearch. Khác với user cá nhân, service account có tập privilege được định nghĩa sẵn cho vai trò tích hợp cụ thể.

Ví dụ:

- `elastic/kibana`: Kibana giao tiếp với Elasticsearch.
- `elastic/fleet-server`: Fleet Server giao tiếp với Elasticsearch.
- Các service account khác có thể được bổ sung theo tích hợp và phiên bản.

Service account được định nghĩa sẵn trong code và luôn được bật, nhưng không thể xác thực cho đến khi có service account token.

Service account không dành cho đăng nhập của người dùng cuối. Không dùng token của `elastic/kibana` cho backend nghiệp vụ chỉ vì token đó hoạt động; nó có quyền theo vai trò Kibana, không theo nhu cầu của ứng dụng.

Nếu ứng dụng nghiệp vụ cần quyền đọc/ghi index, tạo user riêng hoặc API key giới hạn quyền thường phù hợp hơn.

## 16. Tạo service account token

Tạo token cho service account `elastic/kibana`:

```http
POST /_security/service/elastic/kibana/credential/token/kibana-prod-1
```

Tên token phải duy nhất trong phạm vi service account đó. API trả về credential token trong response; giữ bí mật giá trị token và lưu vào secret manager.

Service token được dùng với Bearer authentication:

```http
Authorization: Bearer <service-account-token>
```

Ví dụ gọi API:

```bash
curl -H 'Authorization: Bearer REPLACE_WITH_SERVICE_TOKEN'   'https://es.example.com:9200/_security/_authenticate'
```

API tạo token yêu cầu privilege `manage_service_account` đối với built-in service account trong namespace `elastic`. Với các loại service account do người dùng quản lý ở những phiên bản hỗ trợ, yêu cầu quyền có thể khác; kiểm tra API reference của phiên bản đang chạy.

## 17. Service account token không tự hết hạn

Service account token không có expiration tự động. Khi không còn cần token, phải chủ động xóa.

Ví dụ xóa token `kibana-prod-1`:

```http
DELETE /_security/service/elastic/kibana/credential/token/kibana-prod-1
```

Response có thể trả `found: true` nếu token được xóa thành công.

Có thể tạo nhiều token cho cùng một service account. Cách này giúp mỗi instance của cùng một dịch vụ có credential riêng; nếu một instance bị xâm phạm, có thể xóa token của instance đó mà không cần chia sẻ hoặc xoay vòng credential của mọi instance.

Không lưu service token trong file cấu hình công khai hoặc repository. Vì token không tự hết hạn, cần theo dõi owner, mục đích, thời điểm tạo và quy trình thu hồi.

## 18. Phân biệt API key, user và service account

| Tiêu chí | User + password | API key | Service account token |
|---|---|---|---|
| Danh tính | Người dùng hoặc tài khoản dịch vụ trong realm | Credential đại diện quyền owner bị giới hạn | Một dịch vụ tích hợp xác định |
| Cách gửi | Basic | ApiKey | Bearer |
| Quyền | Role của user | Giao giữa role descriptor và quyền owner | Fixed privileges của service account |
| Thời hạn | Password không có expiration tự động mặc định | Mặc định không hết hạn; có thể đặt expiration | Không tự hết hạn |
| Thu hồi | Disable/delete user hoặc đổi password | Invalidate key | Delete token |
| Phù hợp | Người vận hành, người dùng hoặc tài khoản ứng dụng khi cần user identity | Ứng dụng, job, client | Tích hợp Stack như Kibana hoặc Fleet Server |
| Tùy chỉnh quyền | Gán role | Role descriptor giới hạn quyền owner | Không tùy chỉnh privilege như role user thông thường |

Không có một credential duy nhất phù hợp cho mọi tình huống. Chọn theo danh tính cần đại diện, quyền cần cấp, khả năng xoay vòng và loại deployment.

## 19. Kiểm tra lỗi 401 và 403

Hai lỗi thường gặp:

| HTTP status | Ý nghĩa | Hướng kiểm tra |
|---|---|---|
| `401 Unauthorized` | Request chưa xác thực được | Kiểm tra header scheme, credential, expiration, token bị thu hồi, TLS và realm. |
| `403 Forbidden` | Danh tính đã xác thực nhưng không đủ privilege | Kiểm tra role, index pattern, cluster privilege và giới hạn API key. |

Dùng Authenticate API để xác minh user/realm hiện tại:

```http
GET /_security/_authenticate
```

Sau đó kiểm tra role:

```http
GET /_security/role/orders_reader
```

Với API key, kiểm tra cả `role_descriptors` và `limited_by`. Với service account, xác nhận token thuộc đúng namespace/service và service account có đúng mục đích tích hợp.

Không khắc phục 403 bằng cách cấp `superuser` ngay lập tức. Hãy tìm privilege cụ thể mà API yêu cầu và chỉ cấp phạm vi nhỏ nhất đủ dùng.

## 20. Bảo vệ credential trong ứng dụng

Credential là bí mật có thể cấp quyền truy cập dữ liệu. Một số nguyên tắc:

- Dùng HTTPS và xác minh certificate của Elasticsearch.
- Lưu password, API key và service token trong secret manager hoặc cơ chế quản lý secret của nền tảng.
- Không commit credential vào Git, Docker image, frontend bundle hoặc file cấu hình công khai.
- Không ghi header Authorization vào log hoặc tracing.
- Dùng credential riêng cho development, staging và production.
- Đặt expiration cho API key và lập lịch xoay vòng.
- Xóa service account token khi instance hoặc tích hợp kết thúc.
- Theo dõi owner, purpose, environment và thời điểm tạo credential.
- Cấp quyền tối thiểu cho user/role và API key.
- Có quy trình xử lý khi secret bị lộ: rotate, invalidate, kiểm tra audit log và đối soát truy cập.

Base64 trong Basic auth hoặc trường `encoded` của API key không phải mã hóa bí mật. Bảo vệ đường truyền bằng TLS và bảo vệ nơi lưu secret là bắt buộc.

## 21. Khác biệt theo deployment

Khả năng quản lý user và service account phụ thuộc kiểu triển khai:

| Deployment | Lưu ý |
|---|---|
| Self-managed | Hỗ trợ native realm và file realm; file realm cần đồng bộ file user/role trên các node. |
| ECK | Có thể dùng native realm và file realm; cần quản lý secret/config qua Kubernetes và operator. |
| Elastic Cloud Hosted / ECE | Dùng cơ chế user, role, API key và service account mà deployment cung cấp; một số thiết lập node-level do nền tảng quản lý. |
| Elasticsearch Serverless | Dùng các cơ chế xác thực và quản lý quyền được Serverless hỗ trợ; file-based realm/role không khả dụng. Người dùng không phải operator chỉ có thể tạo/xóa service token cho `elastic/fleet-server` và `elastic/fleet-server-remote`; các service account khác cần operator. |

Không suy luận rằng một cấu hình self-managed có thể áp dụng nguyên trạng trên Serverless hoặc Cloud Hosted. Đọc API reference và deployment documentation tương ứng.

## 22. Vận hành vòng đời credential

Một quy trình quản lý credential nên có các bước rõ ràng:

1. **Tạo danh tính**: user, API key hoặc service account token đúng mục đích.
2. **Cấp quyền**: tạo role/role descriptor tối thiểu.
3. **Phân phối secret**: đưa vào secret manager, chỉ cấp cho workload cần dùng.
4. **Xác minh**: gọi Authenticate API và thử thao tác đúng phạm vi.
5. **Theo dõi**: ghi nhận owner, expiration, usage và lỗi xác thực.
6. **Xoay vòng**: tạo credential mới, chuyển client, xác minh rồi thu hồi credential cũ.
7. **Thu hồi**: disable user, invalidate API key hoặc delete service token khi không còn cần.
8. **Đối soát**: kiểm tra log và xác nhận credential cũ không còn được sử dụng.

Tạo credential mới trước khi thu hồi credential cũ giúp triển khai rotation không gián đoạn. Tuy nhiên, hãy giới hạn thời gian hai credential cùng hoạt động để giảm cửa sổ rủi ro.

## 23. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Basic auth trả 401 | Sai password, user disabled hoặc realm không xác thực được. | Dùng Authenticate API, kiểm tra realm và trạng thái user. |
| Basic auth hoạt động qua HTTP nhưng bị chặn trên HTTPS | Certificate không được client tin cậy hoặc hostname không khớp. | Cài CA đúng và xác minh certificate; không tắt kiểm tra TLS trong production. |
| User đăng nhập được nhưng đọc index bị 403 | Role thiếu privilege hoặc index pattern không khớp. | Kiểm tra role và index privileges. |
| Không tạo được API key | Thiếu `manage_own_api_key` hoặc API key service không khả dụng. | Kiểm tra privilege và cấu hình security service. |
| API key có quyền rộng hơn dự kiến | Tạo key không có role descriptor nên kế thừa snapshot quyền owner. | Tạo key mới với role descriptor giới hạn; kiểm tra `limited_by`. |
| API key không truy cập được index dù role descriptor có read | Owner không có quyền tương ứng hoặc key đã hết hạn/invalidated. | Kiểm tra `limited_by`, expiration và trạng thái key. |
| API key dùng header sai | Dùng raw `api_key` thay vì encoded `id:api_key`. | Dùng trường `encoded` với scheme `ApiKey`. |
| Không tạo được service token | Sai service principal hoặc thiếu `manage_service_account`. | Kiểm tra namespace/service và privilege. |
| Service token không hoạt động sau khi rotate | Client vẫn dùng token cũ hoặc token đã bị xóa. | Cập nhật secret, xác minh Bearer header và kiểm tra token lifecycle. |
| Token vẫn tồn tại sau khi dịch vụ dừng | Service account token không tự hết hạn. | Xóa token bằng Delete Service Account Tokens API. |
| Serverless từ chối tạo token cho service khác Fleet | Hạn chế quyền operator của Serverless. | Dùng cơ chế tích hợp được hỗ trợ hoặc yêu cầu operator thực hiện. |
| Request trả 403 sau khi xác thực thành công | Authentication thành công nhưng authorization không đủ. | Tìm privilege cần thiết; không cấp superuser để né lỗi. |

## 24. Bài tập thực hành

**Bài 1 — Authentication và authorization.** User xác thực thành công nhưng gọi index ngoài phạm vi role và nhận 403. Lỗi nằm ở bước nào?

*Đáp án:* Authorization. Danh tính hợp lệ nhưng role không cấp quyền cho index đó.

**Bài 2 — Realm.** Native realm lưu user ở đâu?

*Đáp án:* Trong index bảo mật của Elasticsearch; user được quản lý bằng Security APIs hoặc Kibana.

**Bài 3 — Least privilege.** Ứng dụng chỉ đọc `orders-*`. Nên cấp privilege nào?

*Đáp án:* `read` trên `orders-*`, cộng `view_index_metadata` nếu ứng dụng cần xem metadata index. Không cấp `all` hoặc `superuser`.

**Bài 4 — Basic auth.** Base64 có bảo vệ password khỏi người nghe lén mạng không?

*Đáp án:* Không. Base64 chỉ encoding; cần HTTPS/TLS để bảo vệ credential khi truyền.

**Bài 5 — API key.** Nếu bỏ `role_descriptors` khi tạo key, điều gì xảy ra?

*Đáp án:* Key nhận snapshot quyền của user tạo key tại thời điểm tạo.

**Bài 6 — Giới hạn API key.** Vì sao role descriptor không thể cấp quyền vượt quyền owner?

*Đáp án:* Quyền hiệu lực là giao giữa role descriptors và snapshot quyền owner (`limited_by`).

**Bài 7 — API key header.** Dùng trường nào trong response để tạo Authorization header?

*Đáp án:* Trường `encoded`, theo dạng `Authorization: ApiKey <encoded>`.

**Bài 8 — Service account.** Service account token có phù hợp cho người dùng đăng nhập Kibana không?

*Đáp án:* Không. Service account dành cho dịch vụ tích hợp, không dành cho người dùng cuối.

**Bài 9 — Token lifecycle.** Service account token có tự hết hạn không?

*Đáp án:* Không. Phải chủ động xóa token khi không còn sử dụng.

**Bài 10 — Thu hồi.** Khi một API key bị lộ, thao tác nào vô hiệu hóa key?

*Đáp án:* Gọi Invalidate API Key với ID của key; sau đó tạo credential mới nếu ứng dụng vẫn cần truy cập.

**Bài 11 — Chẩn đoán.** API nào xác minh danh tính và realm của request hiện tại?

*Đáp án:* `GET /_security/_authenticate`.

**Bài 12 — 401 và 403.** Khác biệt chính giữa hai status là gì?

*Đáp án:* 401 là chưa xác thực được; 403 là đã xác thực nhưng không đủ quyền.

## 25. Tài liệu tham khảo

- [Elastic — User authentication](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/user-authentication): khái niệm xác thực, realms và tích hợp hệ thống danh tính.
- [Elastic — Authentication realms](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/authentication-realms): native, file và external realms.
- [Elastic — Native user authentication](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/native): quản lý user và password trong native realm.
- [Elastic — Create or update roles API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-put-role): tạo role, cluster/index privileges và quyền quản lý role.
- [Elastic — Authentication API schemes](https://www.elastic.co/docs/api/doc/elasticsearch/authentication): Basic, API key và Bearer Authorization headers.
- [Elastic — Create an API key](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-api-key): tạo key, expiration, role descriptors và encoded credential.
- [Elastic — Query API key information](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/query-api-keys): kiểm tra owner, role descriptors và limited_by.
- [Elastic — Invalidate API keys](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-invalidate-api-key): thu hồi API key.
- [Elastic — Service accounts](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/service-accounts): fixed privileges, service principals và service tokens.
- [Elastic — Create a service account token](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-service-token): tạo token cho service account.
- [Elastic — Delete service account tokens](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-delete-service-token): thu hồi service token.
- [Elastic — Authenticate a user](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-authenticate): xác minh danh tính, roles và realm của request hiện tại.

**Ghi nhớ:** User/password đại diện một danh tính trong realm; API key là credential riêng có quyền bị giới hạn bởi owner; service account token đại diện cho một dịch vụ có fixed privileges. Hãy cấp quyền tối thiểu, truyền credential qua TLS, lưu secret an toàn, xác minh bằng Authenticate API và có quy trình expiration, rotation hoặc revoke rõ ràng.

