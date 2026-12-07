# Phân biệt xác thực, phân quyền và lỗi tài nguyên không tồn tại

> **Chương:** HTTP API  
> **Phạm vi:** Phân biệt ba nguyên nhân thường bị gộp chung khi gọi InfluxDB qua HTTP: **xác thực (authentication)**, **phân quyền (authorization)** và **tài nguyên đích không tồn tại hoặc không được phân giải đúng**. Bài học tập trung vào ý nghĩa phản hồi, phạm vi quyền theo InfluxDB 1.x/2.x/3.x và quy trình chẩn đoán có kiểm soát.
>
> **Mục tiêu:** Khi gặp 401, 403 hoặc 404, bạn có thể đặt giả thuyết đúng, kiểm tra bằng bằng chứng phù hợp và sửa đúng lớp lỗi mà không cấp quyền quá rộng, tạo nhầm tài nguyên hay retry vô ích.

## 1. Ba câu hỏi khác nhau nằm sau một request thất bại

Một request HTTP tới InfluxDB thường cần vượt qua ba kiểm tra logic:

1. **Bạn là ai?** Server có chấp nhận credential và nhận diện được principal/token không? Đây là xác thực.
2. **Bạn được làm gì?** Principal đã xác thực có quyền thực hiện hành động trên resource cụ thể không? Đây là phân quyền.
3. **Bạn đang nhắm tới đâu?** Database, bucket, organization, retention policy hoặc endpoint có tồn tại và được phân giải đúng trong instance/namespace đó không? Đây là kiểm tra tài nguyên.

~~~mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["Xác định endpoint và thao tác"]
    B --> C{"Credential được chấp nhận?"}
    C -->|Không| D["401 Unauthorized"]
    C -->|Có| E{"Có quyền cho hành động + resource?"}
    E -->|Không| F["403 Forbidden hoặc lỗi auth theo endpoint"]
    E -->|Có| G{"Endpoint/resource được phân giải?"}
    G -->|Không| H["404 Not Found hoặc lỗi resource trong response"]
    G -->|Có| I["Thực thi request"]
    I --> J["2xx nếu thành công"]
    I --> K["400/409/422 nếu request hoặc trạng thái không hợp lệ"]
~~~

Sơ đồ mô tả **các lớp cần điều tra**, không khẳng định mọi phiên bản đều thực hiện lookup theo đúng thứ tự này. Một số endpoint có thể trả lỗi khác nhau tùy cách triển khai, phiên bản và chính sách bảo vệ thông tin resource.

### 1.1. Xác thực (authentication)

Xác thực trả lời câu hỏi **credential có hợp lệ cho endpoint này không?**

Ví dụ:

- InfluxDB 1.x nhận username/password khi HTTP authentication được bật.
- InfluxDB 2.x nhận API token trong header Authorization.
- InfluxDB 3 Core nhận token, thường qua Bearer trên native API.
- Cloud Dedicated phân biệt database token và management token.

Một token có thể bị từ chối vì:

- Không gửi header Authorization.
- Sai scheme, ví dụ endpoint chờ Token nhưng client gửi Basic.
- Token bị copy thiếu ký tự, đã bị revoke hoặc không thuộc cluster/instance đang gọi.
- Token mới tạo chưa đồng bộ xong trên cluster.
- Client gửi token loại khác với loại endpoint yêu cầu.

Khi xác thực thất bại, server chưa thể coi request là một thao tác được cấp phép của principal đó.

### 1.2. Phân quyền (authorization)

Phân quyền trả lời câu hỏi **principal đã xác thực có được phép làm hành động này trên resource này không?**

Ví dụ:

- Token có quyền đọc bucket nhưng không có quyền ghi bucket.
- User có quyền READ database nhưng không có quyền WRITE.
- Database token có quyền đọc database sensors nhưng không được truy cập database billing.
- Database-scoped token không được đọc endpoint thống kê hệ thống yêu cầu system permission.
- Management token được phép quản trị cluster nhưng không thay thế database token khi đọc/ghi dữ liệu.

Phân quyền luôn phụ thuộc ít nhất vào ba yếu tố:

| Yếu tố | Ví dụ |
| --- | --- |
| Chủ thể (principal) | User collector, API token telegraf-prod |
| Hành động (action) | Read, write, create, delete, manage |
| Tài nguyên (resource) | Database factory, bucket sensors_raw, system endpoint |

Một token hợp lệ không đồng nghĩa token có mọi quyền.

### 1.3. Tài nguyên không tồn tại hoặc không được phân giải

Lỗi tài nguyên trả lời câu hỏi **server có tìm thấy đúng đối tượng mà request chỉ định không?**

Ví dụ:

- Database factory chưa được tạo hoặc client gõ nhầm thành factroy.
- Bucket sensors_raw không tồn tại trong organization đang dùng.
- Organization ID thuộc organization khác hoặc không tồn tại.
- Database token được tạo cho cluster A nhưng client gửi request đến cluster B.
- Ứng dụng cũ dùng cặp database + retention policy nhưng DBRP mapping không trỏ tới bucket mong muốn.
- Client gọi nhầm path API không được sản phẩm đó hỗ trợ; một số trường hợp trả 404 dù database thực tế vẫn tồn tại.

Đừng lập tức tạo database/bucket mới khi gặp 404. Trước hết xác định đó là **resource name sai**, **namespace sai**, **mapping sai** hay **endpoint sai**.

---

## 2. 401, 403 và 404: Ý nghĩa chuẩn và giới hạn khi diễn giải

| HTTP status | Ý nghĩa phổ biến | Giả thuyết đầu tiên |
| --- | --- | --- |
| **401 Unauthorized** | Credential thiếu, sai hoặc không được chấp nhận | Kiểm tra token, scheme, expiry/revocation, instance |
| **403 Forbidden** | Server nhận diện credential nhưng không cho phép thao tác | Kiểm tra quyền trên đúng action và resource |
| **404 Not Found** | Endpoint hoặc resource không được tìm thấy | Kiểm tra path, tên/ID, namespace, cluster |
| **400 Bad Request** | Request sai cú pháp hoặc parameter | Kiểm tra body, query parameters, header |
| **422 Unprocessable Entity** | Cú pháp hợp lệ nhưng dữ liệu/ý nghĩa không được chấp nhận | Kiểm tra schema, kiểu dữ liệu, điều kiện nghiệp vụ |
| **409 Conflict** | Trạng thái hiện tại xung đột với yêu cầu | Kiểm tra resource đã tồn tại hoặc thao tác cạnh tranh |

**Không dùng bảng này như một quy tắc tuyệt đối cho mọi endpoint.** InfluxDB có những API compatibility và phiên bản trả status khác nhau cho cùng một nguyên nhân. Luôn đọc response body và tài liệu của endpoint đang gọi.

### 2.1. Vì sao không thể kết luận mọi 401 đều là token sai?

Một số API InfluxDB 2.x mô tả 401 cho trường hợp token thiếu/sai, nhưng write endpoint cũng có thể trả 401 khi token không có quyền ghi vào organization/bucket. Vì vậy:

- Token có thể được nhận diện nhưng vẫn không đủ quyền cho endpoint cụ thể.
- Cần kiểm tra cả token scope và resource đích.
- Không nên xoay token liên tục nếu nguyên nhân thực sự là thiếu quyền write.

Trên InfluxDB 3 Core, release 3.10 thay đổi phản hồi của endpoint v2-compatible /api/v2/write: token hợp lệ nhưng thiếu quyền ghi database nhận 403 thay vì 401 như trước đó. Client phân loại lỗi dựa trên status cần tính đến phiên bản server.

### 2.2. Vì sao không thể kết luận mọi 404 đều là database không tồn tại?

404 có thể xuất hiện vì:

- Endpoint path sai hoặc không có trên sản phẩm đó.
- Database/bucket/organization không tồn tại.
- ID được truyền vào thuộc namespace khác.
- Resource đã bị xóa hoặc chưa được tạo ở cluster hiện tại.
- Client dùng API compatibility nhưng thiếu mapping cần thiết.

Một số API v1 còn trả lỗi trong JSON body dù HTTP status là 200. Vì vậy phải kiểm tra **cả status, content type và cấu trúc body**, không chỉ nhìn mã số.

---

## 3. InfluxDB 1.x: User và quyền theo database

InfluxDB 1.x dùng mô hình user/password và quyền database-level.

### 3.1. Authentication bật hay tắt ảnh hưởng cách đọc lỗi

Khi HTTP authentication được bật, request cần credential hợp lệ. Nếu server không bật authentication, một request không có credential có thể vẫn được xử lý; không thể dùng kết quả đó để kết luận user có quyền cụ thể.

Khi đã bật authentication và có admin user, phân biệt:

- **401:** thiếu credential hoặc username/password không đúng.
- **403:** user đã xác thực nhưng không được phép thực hiện hành động.
- **404:** ví dụ write vào database không tồn tại.

Với triển khai 1.x, cần xác nhận cấu hình HTTP authentication của chính instance. Không suy luận chỉ từ việc CLI có thể kết nối.

### 3.2. Quyền READ, WRITE và ALL

Non-admin user có ba mức quyền trên từng database:

| Privilege | Cho phép |
| --- | --- |
| READ | Query dữ liệu trong database |
| WRITE | Ghi dữ liệu vào database |
| ALL | Cả READ và WRITE |

Ví dụ admin cấp quyền:

~~~sql
GRANT READ ON "factory" TO "dashboard_user";
GRANT WRITE ON "factory" TO "collector_user";
~~~

Hai user có thể cùng đăng nhập thành công nhưng thực hiện request khác nhau:

| User | Request | Kết quả mong đợi |
| --- | --- | --- |
| dashboard_user | Query database factory | Được phép |
| dashboard_user | POST write vào factory | Bị từ chối vì không có WRITE |
| collector_user | POST write vào factory | Được phép |
| collector_user | Query factory | Bị từ chối nếu không có READ |

Đây là ví dụ về **xác thực thành công nhưng phân quyền không đủ**. Không giải quyết bằng cách đổi password nếu quyền database mới là nguyên nhân.

### 3.3. Kiểm tra quyền và tài nguyên bằng InfluxQL

Dùng một tài khoản admin để kiểm tra quyền đã cấp:

~~~sql
SHOW GRANTS FOR "dashboard_user";
SHOW GRANTS FOR "collector_user";
SHOW DATABASES;
SHOW RETENTION POLICIES ON "factory";
~~~

- SHOW GRANTS kiểm tra quyền user.
- SHOW DATABASES cho biết database mà tài khoản có thể thấy theo quyền.
- SHOW RETENTION POLICIES xác nhận RP trong database.

Một non-admin user có thể chỉ thấy database mà user được cấp READ và/hoặc WRITE. Vì thế kết quả liệt kê của user thường không phải catalog toàn instance.

### 3.4. 404 database và lỗi retention policy có thể khác nhau

Ví dụ write vào database không tồn tại:

~~~bash
curl -i --request POST \
  "http://localhost:8086/write?db=unknown_db" \
  --data-binary 'sensor value=1.0'
~~~

InfluxDB 1.x write API có thể trả:

~~~text
HTTP/1.1 404 Not Found
{"error":"database not found: \"unknown_db\""}
~~~

Trong tài liệu API v1, write vào retention policy không tồn tại có thể trả 500 với nội dung retention policy not found. Đây là khác biệt theo endpoint/triển khai, nên không suy rằng mọi lỗi resource đều là 404.

Query API v1 cũng có thể trả HTTP 200 nhưng trong results chứa error như database not found. Ví dụ:

~~~json
{
  "results": [
    {
      "error": "database not found: unknown_db"
    }
  ]
}
~~~

Do đó, client phải đọc body JSON ngay cả khi HTTP status là 200.

---

## 4. InfluxDB 2.x: API token và quyền trên organization/bucket

InfluxDB 2.x sử dụng API token. Token mang tập quyền cụ thể đối với resource.

### 4.1. Read và write là hai quyền độc lập

Ví dụ:

| Token | Quyền |
| --- | --- |
| telegraf-write | Write vào bucket sensors_raw |
| grafana-read | Read bucket sensors_raw |
| etl-migrate | Read bucket nguồn, write bucket đích |
| admin-token | Quyền quản trị rộng theo authorization được cấp |

Nếu Telegraf dùng token chỉ có READ, write request sẽ thất bại dù token vẫn là token thật của InfluxDB. Nếu dashboard dùng token chỉ có WRITE, query cũng thất bại.

### 4.2. Xác minh token đang dùng và authorization

Trên InfluxDB OSS 2.x, API token có thể được liệt kê qua CLI/API bởi principal có quyền phù hợp. Ví dụ:

~~~bash
influx auth list --org factory
~~~

Đối chiếu các thuộc tính:

- Description hoặc ID của authorization.
- Organization scope.
- Bucket resource ID.
- Action read hoặc write.
- Token đang được client sử dụng có đúng token vừa kiểm tra không.

Không hiển thị token plaintext vào log để so sánh. Có thể đối chiếu bằng mô tả, ID authorization, secret manager entry và cấu hình deployment.

### 4.3. Resource 404 trong mô hình organization/bucket

Một write request có thể nhắm tới bucket trong organization:

~~~text
POST /api/v2/write?org=factory&bucket=sensors_raw
Authorization: Token <API_TOKEN>
~~~

Nếu organization name/ID không đúng, hoặc bucket không tồn tại trong organization đó, API có thể trả 404 và body chỉ rõ resource không được tìm thấy.

Ví dụ thông báo:

~~~json
{
  "code": "not found",
  "message": "bucket not found"
}
~~~

Đây là lỗi phân giải resource. Token có thể hoàn toàn hợp lệ nhưng client chỉ tới bucket sai tên hoặc sai organization.

### 4.4. Cẩn trọng với response code của write API

Tài liệu response code tổng quát của InfluxDB OSS 2.x phân biệt 401 missing/invalid credentials, 403 insufficient permission và 404 missing resource. Tuy nhiên, tài liệu write endpoint có thể mô tả 401 cho cả trường hợp token không đủ quyền ghi vào organization/bucket.

Quy tắc thực hành:

1. Đọc body JSON, đặc biệt code, message, op.
2. Kiểm tra authorization của token.
3. Xác nhận organization và bucket bằng đúng ID/tên.
4. Kiểm tra request có đang đi qua API compatibility hoặc proxy không.
5. Đối chiếu tài liệu của đúng endpoint, không chỉ bảng status tổng quát.

### 4.5. V1 compatibility và DBRP mapping

Nếu ứng dụng cũ gọi /write?db=legacy&rp=autogen, InfluxDB 2.x có thể dùng DBRP mapping để ánh xạ cặp database/retention policy tới bucket.

Một mapping sai hoặc không tồn tại có thể khiến request nhắm tới sai resource, dù bucket thật vẫn có dữ liệu. Khi dùng API v1-compatible:

- Kiểm tra database name.
- Kiểm tra retention policy name.
- Kiểm tra DBRP mapping.
- Xác nhận bucket đích của mapping.
- Xác nhận token có quyền trên bucket đích.

Không tạo bucket mới chỉ để xử lý một mapping sai.

---

## 5. InfluxDB 3 Core: ABAC và token theo resource

InfluxDB 3 Core dùng mô hình Attribute-Based Access Control (ABAC). Token đại diện cho principal; authorization đánh giá hành động trên resource.

### 5.1. Admin token, database token và system permission

- **Admin token:** có toàn quyền trên các thao tác được hỗ trợ trong instance.
- **Database/resource token:** chỉ có quyền đã cấp trên database hoặc resource tương ứng.
- **System permission:** dùng cho một số endpoint thông tin hệ thống, health hoặc runtime.

Ví dụ một token có quyền read database sensors có thể query dữ liệu trong database đó nhưng không nhất thiết đọc được endpoint health yêu cầu quyền system.

### 5.2. 403 có thể chỉ ra token đúng nhưng sai phạm vi

Giả sử token chỉ được cấp quyền đọc database sensors. Request sau có thể hợp lệ:

~~~bash
curl "http://localhost:8181/api/v3/query_sql?db=sensors&q=SELECT%20*%20FROM%20sensor%20LIMIT%201" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN"
~~~

Nhưng request health/system có thể bị từ chối:

~~~bash
curl "http://localhost:8181/ping" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN"
~~~

Nếu endpoint yêu cầu system:ping:read, database-scoped token có thể nhận 403. Điều đó không chứng minh token bị hỏng; token đang thiếu quyền trên **system resource**. Dùng token có system permission thích hợp cho health probe, hoặc thiết kế probe theo endpoint được phép.

### 5.3. 404 database và 403 database permission

Native query API Core phân biệt:

- 401: không xác thực được token.
- 403: token đã xác thực nhưng không có quyền truy vấn.
- 404: database không tồn tại.
- 400/422: query hoặc request không hợp lệ.

Ví dụ request nhắm database sensors_archive không tồn tại có thể trả 404 Database not found. Nếu database tồn tại nhưng token không có quyền read, request có thể trả 403.

### 5.4. Phiên bản Core có thể thay đổi status của compatibility endpoint

Trong release notes InfluxDB 3 Core **v3.10**, endpoint v2-compatible /api/v2/write đổi hành vi: token hợp lệ nhưng thiếu quyền write database nhận 403 thay cho 401 ở phiên bản trước.

Điều này ảnh hưởng client có logic retry theo status:

- Không coi mọi 401 là lỗi token sai.
- Không coi mọi 403 là lỗi vĩnh viễn nếu client chưa kiểm tra scope.
- Lưu version server cùng request ID để đối chiếu.
- Đọc release notes khi nâng Core/Enterprise.

Không gộp hành vi của native /api/v3/write_lp và compatibility /api/v2/write thành một quy tắc status duy nhất.

---

## 6. Cloud Dedicated và Clustered: Phân biệt database token với management token

Một nhầm lẫn phổ biến trên InfluxDB Cloud Dedicated là dùng token có quyền quản trị cluster để truy cập Data API, hoặc dùng database token để quản lý cluster.

### 6.1. Hai mặt phẳng quyền

| Token | Mục đích | Ví dụ thao tác |
| --- | --- | --- |
| Database token | Đọc/ghi dữ liệu trong một hoặc nhiều database | Write Line Protocol, query InfluxQL/SQL |
| Management token | Quản trị account/cluster/database/token và cấu hình | Tạo database, cấp database token, quản lý cluster |

Management token có quyền quản trị rộng **không thay thế database token**. Tài liệu Cloud Dedicated nêu rõ các request đọc/ghi dữ liệu cần database token hợp lệ với quyền phù hợp.

Ví dụ:

- Telegraf: database token có WRITE vào database sensors.
- Dashboard: database token có READ vào database sensors.
- Automation tạo database: management token.
- Automation cấp database token: management token qua Management API.

### 6.2. Token mới có thể chưa hoạt động ngay

Cloud Dedicated và Clustered có thể cần vài giây tới vài phút để kích hoạt và đồng bộ database token. Nếu token vừa tạo trả 401:

1. Xác nhận token được copy đầy đủ và đúng cluster.
2. Kiểm tra database và permission đã khai báo.
3. Chờ thời gian đồng bộ theo tài liệu.
4. Thử lại một request đọc/ghi nhỏ.
5. Chỉ tạo token thay thế nếu token cũ thực sự sai hoặc bị mất.

Không tạo hàng loạt token mới ngay sau một lần 401 trong khoảng thời gian đồng bộ.

### 6.3. Phân biệt 401 và 403 ở Data API

Trên Cloud Dedicated/Clustered, quy ước response thường là:

- 401: thiếu hoặc token không hợp lệ.
- 403: token hợp lệ nhưng thiếu quyền.
- 404: database hoặc resource không tồn tại.

Nếu Management API trả 401, kiểm tra management token. Nếu Data API trả 401, kiểm tra database token. Hai token có thể cùng được truyền bằng Bearer nhưng thuộc **hai hệ thống quyền khác nhau**.

---

## 7. Ma trận chẩn đoán theo phiên bản

| Sản phẩm/API | 401 | 403 | 404 |
| --- | --- | --- | --- |
| InfluxDB 1.x HTTP auth | Thiếu/sai username-password | User đã xác thực nhưng thiếu READ/WRITE | Database không tồn tại; endpoint khác có thể báo lỗi trong body |
| InfluxDB 2.x API | Token thiếu/sai; write endpoint có thể dùng 401 cho thiếu quyền | API response tổng quát: thiếu quyền resource | Organization/bucket không tìm thấy |
| InfluxDB 3 Core native | Token thiếu/sai | Token không đủ database/system permission | Database không tồn tại |
| InfluxDB 3 Core v2-compatible write | Phụ thuộc phiên bản | Từ v3.10 token hợp lệ thiếu quyền write trả 403 | Database target không được tìm thấy |
| Cloud Serverless | Credential thiếu/sai | Credential không có quyền resource | Resource không tồn tại |
| Cloud Dedicated/Clustered Data API | Database token thiếu/sai | Token hợp lệ nhưng thiếu permission | Database không tồn tại |
| Cloud Dedicated Management API | Management token thiếu/sai | Không có quyền quản trị tương ứng | Account/cluster/resource quản trị không tồn tại |

Bảng là định hướng. Một endpoint có thể có response contract riêng, đặc biệt với API compatibility và các phiên bản cũ.

---

## 8. Quy trình chẩn đoán: Từ request lỗi tới nguyên nhân có bằng chứng

### Bước 1 — Ghi lại request đã được làm sạch

Thu thập:

- Product, edition và version.
- Host/cluster/region.
- HTTP method và endpoint path.
- Tên database/bucket/organization đã gửi.
- Authentication scheme (Basic, Token, Bearer).
- HTTP status và response body.
- Request ID/trace ID nếu server trả về.
- Thời điểm xảy ra và client version.

**Không ghi token, password, Authorization header đầy đủ hoặc URL chứa credential.** Nếu cần đối chiếu token, dùng token ID/description từ hệ thống quản lý.

### Bước 2 — Xác nhận đúng server và API

Một token có thể hợp lệ trên cluster A nhưng không được chấp nhận trên cluster B. Xác nhận:

- Host và region đúng.
- Path endpoint được sản phẩm hỗ trợ.
- Client không gửi nhầm request v1/v2/v3.
- Reverse proxy không chuyển path sang upstream khác.
- Data API và Management API không bị dùng lẫn.

Lỗi 404 ngay ở endpoint có thể là sai path, không phải database thiếu.

### Bước 3 — Kiểm tra credential và loại token

Đối chiếu:

- Header có đúng scheme và format?
- Token có thuộc instance/cluster đang gọi?
- Token có bị revoke hoặc hết hạn?
- Token vừa tạo có đang trong thời gian đồng bộ?
- Endpoint yêu cầu database token, management token hay admin/system token?

Không thử password/token của người dùng khác để xem cái nào chạy. Dùng credential đã được cấp cho ứng dụng.

### Bước 4 — Kiểm tra quyền theo action và resource

Lập bảng:

| Client | Action | Resource | Quyền cần |
| --- | --- | --- | --- |
| Telegraf | Write | Database sensors | WRITE |
| Grafana | Read | Database sensors | READ |
| Health probe | Read status | System ping | System permission |
| Provisioning job | Create database | Cluster management | Management/admin |

Nếu chỉ một action thất bại, so sánh quyền của action đó với action đang hoạt động. Ví dụ token đọc được dữ liệu nhưng không ghi được thường gợi ý thiếu WRITE, không phải token hỏng.

### Bước 5 — Kiểm tra resource tồn tại trong đúng namespace

Dùng tài khoản/quyền quản trị được phê duyệt để xác nhận:

- InfluxDB 1.x: database và RP.
- InfluxDB 2.x: organization, bucket và DBRP mapping nếu dùng compatibility.
- InfluxDB 3 Core: database.
- Cloud Dedicated: cluster ID, database và token permission.
- Cloud Serverless: organization/bucket/namespace theo dịch vụ.

Nếu chỉ kiểm tra bằng token hạn chế quyền, kết quả liệt kê có thể không đầy đủ. Một danh sách trống không nhất thiết chứng minh resource không tồn tại.

### Bước 6 — Đọc response body và phân loại endpoint

Ví dụ:

- v1 write: body database not found kèm 404.
- v1 query: HTTP 200 nhưng results[].error có thể nêu database không tồn tại.
- v2 API: body JSON có code, message, op.
- v3 Core: query/write response có error detail; native và compatibility endpoint có thể khác nhau.

Không bỏ response body khi client chỉ ghi log HTTP 401.

### Bước 7 — Sửa tối thiểu và kiểm tra lại

- Token sai: sửa secret/config hoặc phát hành token mới theo quy trình.
- Thiếu quyền: cấp đúng READ/WRITE hoặc system permission trên resource cần thiết.
- Resource sai: sửa tên/ID/mapping; chỉ tạo resource mới khi đó là chủ đích.
- Endpoint sai: sửa client/API path theo sản phẩm.
- Token mới chưa đồng bộ: chờ theo tài liệu rồi thử lại.

Sau khi sửa, chạy một request nhỏ với cùng client identity, cùng host và cùng resource; ghi nhận status và kết quả đọc/ghi.

---

## 9. Các tình huống thực tế

### Tình huống A — Telegraf trả 401 nhưng token vẫn tồn tại

Telegraf gửi dữ liệu tới bucket sensors_raw. Token telegraf-prod chỉ có READ.

**Chẩn đoán:**

1. Xác nhận token đúng và request tới đúng organization.
2. Xem authorization: token có READ nhưng không có WRITE.
3. Xác nhận bucket sensors_raw tồn tại.
4. Cấp WRITE tối thiểu cho token hoặc phát hành token write chuyên dụng.
5. Thử --once vào bucket kiểm thử và đọc lại dữ liệu.

Không cần cấp admin toàn quyền cho Telegraf.

### Tình huống B — Dashboard nhận 403 ở endpoint health của InfluxDB 3 Core

Dashboard dùng token đọc database sensors. Query dữ liệu thành công nhưng /ping bị 403.

**Nguyên nhân:** Token database không có quyền system health/ping.

**Cách xử lý:** Dùng token system permission phù hợp cho health probe hoặc tách health check sang cơ chế monitoring được cấp quyền. Không nâng token dashboard thành admin chỉ để kiểm tra health.

### Tình huống C — Cloud Dedicated dùng nhầm management token

Một job có management token tạo database thành công nhưng Telegraf dùng cùng token để write vào Data API và bị từ chối.

**Nguyên nhân:** Management token và database token là hai loại credential khác nhau. Management token không cấp quyền đọc/ghi database qua Data API.

**Cách xử lý:** Dùng Management API/influxctl để tạo database token có WRITE trên database đích, lưu token trong secret store và cấu hình Telegraf sử dụng database token.

### Tình huống D — InfluxDB 1.x trả 404 database not found

Client ghi vào factory_prod, trong khi database thật tên factory-production.

**Nguyên nhân:** Resource name sai.

**Cách xử lý:** Xác nhận tên database bằng tài khoản được phép, sửa config db, sau đó ghi lại một batch nhỏ. Không tự tạo database factory_prod để che lỗi typo.

### Tình huống E — InfluxDB 2.x trả 404 dù bucket có tồn tại

Bucket sensors_raw tồn tại trong organization factory, nhưng request gửi organization ID của factory_test.

**Nguyên nhân:** Resource được phân giải trong sai namespace.

**Cách xử lý:** Xác nhận org ID/name và bucket ID/name cùng một organization; kiểm tra token scope trên đúng bucket.

### Tình huống F — Token mới tạo trên Cloud Dedicated trả 401 ngay

Token vừa được tạo qua Management API. Write request đầu tiên trả 401.

**Nguyên nhân có thể:** Token chưa được kích hoạt/đồng bộ trên cluster.

**Cách xử lý:** Xác minh token response và permission, chờ một khoảng thời gian ngắn theo tài liệu, rồi thử lại. Nếu vẫn lỗi, kiểm tra cluster/database scope trước khi tạo token mới.

### Tình huống G — Core v3.10 đổi 401 thành 403 cho v2 write

Một client trước đây coi 401 là lỗi thiếu quyền, nhưng sau khi server nâng lên Core v3.10, cùng trường hợp token hợp lệ thiếu WRITE nhận 403.

**Nguyên nhân:** Thay đổi response contract của endpoint /api/v2/write.

**Cách xử lý:** Cập nhật logic phân loại lỗi theo version/API endpoint. Client cần coi 401 là vấn đề credential và 403 là permission denial ở phiên bản mới, nhưng vẫn phải đọc body và tính đến endpoint khác.

---

## 10. Retry và xử lý lỗi: Đừng biến lỗi quyền thành vòng lặp ghi

| Loại lỗi | Retry tự động? | Hành động |
| --- | --- | --- |
| 401 | Không retry liên tục | Kiểm tra credential, scheme, token type |
| 403 | Không retry liên tục | Kiểm tra permission và action/resource |
| 404 | Không retry liên tục | Kiểm tra endpoint và resource name/namespace |
| 400 | Không retry nguyên request | Sửa body/parameter |
| 409 | Chỉ retry nếu thao tác được thiết kế idempotent và conflict có thể tạm thời | Kiểm tra trạng thái resource |
| 413 | Không retry nguyên batch | Chia payload nhỏ hơn |
| 422 | Không retry nguyên request | Sửa dữ liệu/ý nghĩa request |
| 429 | Có, theo backoff | Giảm tốc độ, tôn trọng Retry-After nếu có |
| 5xx/503 | Có kiểm soát | Exponential backoff, giới hạn số lần, theo dõi request ID |

### 10.1. Không retry mù write batch

Một số endpoint có thể ghi một phần batch trước khi trả lỗi. Khi response cho biết partial write:

1. Lưu response body và thông tin dòng bị từ chối.
2. Xác định dòng nào đã được chấp nhận.
3. Chỉ retry các dòng lỗi sau khi sửa nguyên nhân.
4. Không gửi lại toàn bộ batch nếu duplicate semantics có thể làm thay đổi dữ liệu.

401/403/404 thường không tự hết khi gửi lại cùng request. Retry liên tục chỉ làm tăng log và tải server.

### 10.2. Không giải quyết bằng cách cấp quyền rộng

Nếu token chỉ thiếu WRITE trên một database, hãy cấp WRITE cho database đó. Tránh:

- Dùng admin token cho mọi Telegraf agent.
- Dùng management token cho data plane.
- Cấp quyền ALL khi chỉ cần READ.
- Cấp wildcard mọi database khi ứng dụng chỉ ghi một database.
- Dùng một token chung cho dashboard, collector, ETL và provisioning.

Tách token theo vai trò giúp thu hẹp tác động khi token bị lộ và làm lỗi quyền dễ chẩn đoán hơn.

---

## 11. Bài thực hành: Phân loại ba lỗi khác nhau

Giả sử bạn có một môi trường lab:

- Database hoặc bucket đích: sensor_lab.
- Một token đọc: sensor-read.
- Một token ghi: sensor-write.
- Một database không tồn tại: sensor_missing.

### Bước 1 — Kiểm tra token có thể đọc

Dùng sensor-read để query một database đã được cấp READ. Ghi lại status và response body. Nếu request thất bại, xác minh credential trước khi kiểm tra resource khác.

### Bước 2 — Thử write bằng token chỉ đọc

Gửi một point lab bằng token sensor-read.

~~~bash
curl --request POST \
  "https://<INFLUX_HOST>/api/v2/write?org=<ORG>&bucket=sensor_lab&precision=ns" \
  --header "Authorization: Token $SENSOR_READ_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'sensor,device_id=s01 temperature_c=24.5 1704067200000000000'
~~~

Kết quả cần ghi nhận: token đã xác thực hay không, endpoint trả 401/403 theo sản phẩm/version nào, body nói thiếu quyền gì. Không mặc định status phải giống nhau giữa các endpoint.

### Bước 3 — Thử write vào resource không tồn tại

Dùng token ghi có quyền trên database/bucket lab nhưng thay tên resource thành sensor_missing. Ghi lại status và body.

Mục đích là so sánh:

- Token hợp lệ nhưng thiếu quyền.
- Token hợp lệ và có quyền trên resource A nhưng request nhắm resource B không tồn tại.

Nếu token không có quyền liệt kê resource, nhờ admin xác nhận resource trước khi kết luận.

### Bước 4 — Điền biên bản

| Thử nghiệm | Status | Body/error | Kết luận |
| --- | --- | --- | --- |
| Query resource đã cấp READ | | | Authentication + READ |
| Write bằng token READ-only | | | Authorization |
| Write vào resource không tồn tại | | | Resource resolution |
| Request sai endpoint path | | | API routing/product mismatch |

**Tiêu chí hoàn thành:** Bạn giải thích được mỗi lỗi thuộc lớp nào, nêu được bằng chứng và đề xuất quyền/resource tối thiểu cần sửa.

---

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Token hợp lệ nhưng chỉ có quyền READ, client gửi write. Đây là authentication hay authorization?  
**Đáp án:** Authorization. Token có thể đã được xác thực, nhưng không có action WRITE trên resource. Status có thể khác theo endpoint/version.

**Câu 2.** InfluxDB 1.x trả 403 cho user đã đăng nhập nhưng không có WRITE trên database. Có nên reset password không?  
**Đáp án:** Không. Kiểm tra GRANTS và cấp quyền WRITE nếu đó là nghiệp vụ được phép.

**Câu 3.** InfluxDB 2.x bucket tồn tại nhưng request trả 404. Điều gì cần kiểm tra?  
**Đáp án:** Organization ID/name, bucket thuộc organization nào, token scope, cluster/region và API path. Bucket ở organization khác không phải target mà request đang chỉ định.

**Câu 4.** Cloud Dedicated management token có toàn quyền quản trị nhưng write Data API thất bại. Vì sao?  
**Đáp án:** Data API cần database token; management token dành cho Management API. Hai token không thay thế nhau.

**Câu 5.** Core trả 403 khi database token gọi /ping. Token có hỏng không?  
**Đáp án:** Không nhất thiết. Endpoint health có thể yêu cầu system permission; database token chỉ có quyền trên database.

**Câu 6.** InfluxDB 1.x query trả HTTP 200 nhưng JSON có results[].error. Có phải query thành công không?  
**Đáp án:** Không. Phải đọc body và phân loại lỗi statement/resource; HTTP 200 không đủ để kết luận.

**Câu 7.** Sau khi tạo database token trên Cloud Dedicated, request đầu tiên trả 401. Nên làm gì?  
**Đáp án:** Kiểm tra token và scope, chờ thời gian đồng bộ token rồi thử lại. Tài liệu cho biết việc kích hoạt có thể mất vài giây tới vài phút.

**Câu 8.** Từ Core v3.9 lên v3.10, v2-compatible write đổi từ 401 sang 403 khi token hợp lệ thiếu WRITE. Client cần thay đổi gì?  
**Đáp án:** Cập nhật phân loại lỗi theo version/endpoint và không dựa vào 401/403 đơn lẻ. Đọc response body và permission scope.

---

## 13. Checklist xử lý lỗi trước khi escalations

### Authentication

- [ ] Đã xác nhận đúng host, cluster, region và product.
- [ ] Đã xác nhận endpoint yêu cầu scheme Basic, Token hay Bearer.
- [ ] Credential được copy đầy đủ và thuộc đúng instance.
- [ ] Token chưa bị revoke/hết hạn và đã qua thời gian đồng bộ.
- [ ] Không dùng management token thay database token hoặc ngược lại.

### Authorization

- [ ] Đã xác định action là READ, WRITE hay quản trị.
- [ ] Token/user có quyền trên đúng database, bucket hoặc system resource.
- [ ] Quyền được kiểm tra bằng principal quản trị được phép.
- [ ] Không cấp admin hoặc wildcard quyền chỉ để thử.
- [ ] Đã kiểm tra version/endpoint có response code đặc thù.

### Resource và endpoint

- [ ] Endpoint path được sản phẩm hỗ trợ.
- [ ] Database/bucket/organization name hoặc ID chính xác.
- [ ] Resource nằm trong đúng organization, region và cluster.
- [ ] Nếu dùng v1 compatibility, DBRP mapping đúng.
- [ ] Đã phân biệt 404 path với 404 resource.
- [ ] Đã đọc response body, kể cả khi HTTP status là 200.

### Vận hành

- [ ] Log không chứa token/password.
- [ ] Đã lưu request ID, thời điểm, version, endpoint và status.
- [ ] Không retry liên tục 401/403/404.
- [ ] Đã kiểm tra partial write trước khi retry batch.
- [ ] Thay đổi quyền có phạm vi tối thiểu và được ghi nhận.

**Nguyên tắc:** Xác thực chứng minh request mang credential được chấp nhận; phân quyền quyết định credential đó được làm gì; resource resolution xác định request đang nhắm tới đối tượng nào. Chẩn đoán đúng cần kết hợp **HTTP status, response body, version, endpoint, principal và resource scope**. Một mã 401/403/404 đứng riêng lẻ không đủ để kết luận nguyên nhân trong mọi sản phẩm InfluxDB.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — bật authentication, quyền READ/WRITE/ALL và HTTP errors.
2. [InfluxDB 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) — response 400/401/404/413 và lỗi database không tồn tại.
3. [InfluxDB 1.x — Write data guide](https://docs.influxdata.com/influxdb/v1/guides/writing_data/) — ví dụ database missing, field type conflict và response body.
4. [InfluxDB 2.x — API response codes](https://docs.influxdata.com/influxdb/v2/api/response-codes/) — phân biệt 401, 403, 404, 422 và 429.
5. [InfluxDB 2.x — Security and access endpoints](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/) — token authorization và yêu cầu quyền API.
6. [InfluxDB 2.x — API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — tạo, quản lý và phạm vi token.
7. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer/Token/Basic và compatibility authentication.
8. [InfluxDB 3 Core — Authentication and authorization internals](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/) — ABAC, principal, action, resource và permissions.
9. [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/) — admin token, resource token và authorization.
10. [InfluxDB 3 Core — Query API](https://docs.influxdata.com/influxdb3/core/api/query-data/) — response 401/403/404 của native query endpoints.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — thay đổi v3.10 của /api/v2/write từ 401 sang 403 khi token thiếu quyền.
12. [InfluxDB Cloud Serverless — Response codes](https://docs.influxdata.com/influxdb3/cloud-serverless/api/response-codes/) — status code cho credential, permission, resource và quota.
13. [InfluxDB Cloud Dedicated — Data API authentication](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/authentication/) — database token và các scheme xác thực.
14. [InfluxDB Cloud Dedicated — Security internals](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/internals/security/) — phân biệt database token và management token.
15. [InfluxDB Cloud Dedicated — Database tokens](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/tokens/database/) — quyền đọc/ghi database và tạo token.
16. [InfluxDB Clustered — Write troubleshooting](https://docs.influxdata.com/influxdb3/clustered/write-data/troubleshoot/) — phân biệt 401, 403, 404 và partial write.
