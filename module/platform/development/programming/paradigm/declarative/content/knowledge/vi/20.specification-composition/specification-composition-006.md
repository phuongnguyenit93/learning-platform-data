# Quy tắc ưu tiên, ghi đè hoặc hợp nhất cấu hình

Trong một hệ thống khai báo, cấu hình thường đến từ nhiều nguồn: giá trị mặc định, file cấu hình chung, file theo môi trường, biến môi trường, tham số dòng lệnh, cấu hình tenant và tùy chọn của một tác vụ cụ thể. Mỗi nguồn có thể mô tả một phần hoặc toàn bộ cùng một đặc tả. Hệ thống cần quy tắc để xác định giá trị cuối cùng.

Có ba hành vi thường gặp:

- **Ưu tiên (precedence):** khi nhiều nguồn cùng cung cấp một giá trị, quy tắc xác định nguồn nào thắng.
- **Ghi đè (override):** giá trị mới thay thế giá trị cũ tại một vị trí.
- **Hợp nhất (merge):** kết hợp nhiều phần đặc tả để tạo một kết quả chung.

Ba khái niệm liên quan nhưng không đồng nghĩa. Ưu tiên trả lời nguồn nào có quyền quyết định; ghi đè là một cách giải quyết xung đột; hợp nhất kết hợp dữ liệu theo một chiến lược. Một hệ thống có thể dùng precedence để sắp xếp các lớp cấu hình, rồi áp dụng merge cho object và replace cho scalar.

## 1. Vì sao cần hợp thành đặc tả?

Giả sử một dịch vụ có cấu hình mặc định:

~~~yaml
server:
  port: 8080
  timeoutSeconds: 10
features:
  reports: false
  audit: true
~~~

Môi trường production chỉ muốn thay cổng và bật báo cáo:

~~~yaml
server:
  port: 8443
features:
  reports: true
~~~

Nếu hệ thống hợp nhất object theo khóa, cấu hình kết quả có thể là:

~~~yaml
server:
  port: 8443
  timeoutSeconds: 10
features:
  reports: true
  audit: true
~~~

Production chỉ khai báo phần thay đổi; các giá trị còn lại được kế thừa từ cấu hình mặc định. Đây là lợi ích của composition: một đặc tả hoàn chỉnh được tạo từ nhiều đặc tả nhỏ, có phạm vi và mục đích riêng.

Tuy nhiên, nếu không quy định merge semantics, cùng hai file trên có thể tạo kết quả khác nhau ở các hệ thống khác nhau. Một resolver có thể merge sâu; một resolver khác thay thế toàn bộ object server; một resolver khác có thể chỉ đọc file cuối cùng. Quy tắc phải được định nghĩa rõ thay vì để người dùng đoán.

## 2. Precedence khác với merge

Precedence là thứ tự quyền lực giữa các nguồn. Merge là cách kết hợp giá trị ở cùng một đường dẫn hoặc cùng một cấu trúc.

Ví dụ hai nguồn:

~~~yaml
# defaults
database:
  host: db.internal
  port: 5432
  pool:
    min: 2
    max: 10
~~~

~~~yaml
# production
database:
  host: db-prod.internal
  pool:
    max: 40
~~~

Nếu production có precedence cao hơn defaults và object được deep merge, kết quả:

~~~yaml
database:
  host: db-prod.internal
  port: 5432
  pool:
    min: 2
    max: 40
~~~

Nếu object database bị thay thế nguyên khối, kết quả sẽ thiếu port và pool.min. Nếu chỉ áp dụng precedence theo từng leaf path, host và pool.max lấy từ production, còn port và pool.min lấy từ defaults.

Do đó, cần trả lời hai câu hỏi độc lập:

1. Nguồn nào có precedence cao hơn?
2. Khi kết hợp hai giá trị, dùng replace, shallow merge, deep merge hay một chiến lược khác?

Chỉ nói "production ghi đè defaults" là chưa đủ để xác định kết quả.

## 3. Mô hình các lớp cấu hình

Một hệ thống có thể xác định thứ tự lớp như sau:

~~~text
Giá trị mặc định
      |
      v
Cấu hình chung của ứng dụng
      |
      v
Cấu hình theo môi trường
      |
      v
Cấu hình theo tenant
      |
      v
Biến môi trường / tham số triển khai
      |
      v
Tham số dòng lệnh / override vận hành
      |
      v
Đặc tả đã resolve
~~~

Đây chỉ là thứ tự minh họa. Mỗi framework và sản phẩm có quy tắc riêng; thứ tự thực tế phải theo tài liệu của resolver. Có hệ thống ưu tiên command line cao nhất, có hệ thống có lớp policy hoặc secret injection riêng. Không được suy luận thứ tự chỉ từ tên nguồn.

Một mô hình cấu hình hữu ích cần ghi rõ:

- Tên và vai trò của từng nguồn.
- Thứ tự precedence giữa các nguồn.
- Phạm vi nguồn áp dụng: toàn ứng dụng, module, tenant, request hay task.
- Quyền được thay đổi của mỗi nguồn.
- Cách xử lý khi nguồn không tồn tại hoặc giá trị bị thiếu.
- Cách xử lý khi hai nguồn cùng cấp đưa ra giá trị mâu thuẫn.

Không nên để một file cấu hình vô tình có quyền cao hơn biến môi trường hoặc policy bảo mật chỉ vì thứ tự nạp file không rõ ràng.

## 4. Replace: thay thế toàn bộ giá trị

Replace là chiến lược đơn giản nhất: giá trị mới thay thế giá trị cũ tại vị trí được chọn.

Ví dụ:

~~~yaml
limits:
  request:
    maxBytes: 1048576
    maxDurationSeconds: 15
~~~

Nguồn production:

~~~yaml
limits:
  request:
    maxBytes: 4194304
~~~

Nếu resolver áp dụng replace cho object limits.request, kết quả chỉ còn:

~~~yaml
limits:
  request:
    maxBytes: 4194304
~~~

maxDurationSeconds bị mất. Nếu resolver áp dụng replace chỉ cho scalar leaf maxBytes, giá trị maxDurationSeconds vẫn được giữ.

Replace phù hợp khi:

- Giá trị là scalar như string, number hoặc boolean.
- Một danh sách được xem là một đơn vị không thể tách rời.
- Một object phải được thay thế nguyên vẹn theo hợp đồng.
- Nguồn mới là một bản đặc tả hoàn chỉnh.

Ưu điểm là dễ dự đoán. Nhược điểm là một override nhỏ có thể vô tình xóa các phần cấu hình không được nhắc lại nếu ranh giới replace quá rộng.

## 5. Shallow merge và deep merge

**Shallow merge** chỉ kết hợp ở cấp đầu tiên. Nếu cùng một khóa chứa object, object mới thường thay thế object cũ.

**Deep merge** đi sâu vào object lồng nhau và kết hợp theo từng khóa con.

Ví dụ:

~~~json
{
  "service": {
    "host": "localhost",
    "tls": {
      "enabled": false,
      "protocol": "TLSv1.3"
    }
  }
}
~~~

Override:

~~~json
{
  "service": {
    "tls": {
      "enabled": true
    }
  }
}
~~~

Kết quả shallow merge có thể là:

~~~json
{
  "service": {
    "tls": {
      "enabled": true
    }
  }
}
~~~

Kết quả deep merge có thể là:

~~~json
{
  "service": {
    "host": "localhost",
    "tls": {
      "enabled": true,
      "protocol": "TLSv1.3"
    }
  }
}
~~~

Deep merge thường tiện khi cấu hình phân cấp, nhưng không phải lúc nào cũng đúng. Có object cần thay nguyên khối, chẳng hạn credential bundle hoặc danh sách endpoint được quản lý như một đơn vị. Vì vậy, chiến lược merge có thể khác nhau theo kiểu dữ liệu hoặc theo path.

## 6. Hợp nhất theo từng kiểu dữ liệu

Không nên dùng một quy tắc merge duy nhất cho mọi giá trị. Mỗi kiểu dữ liệu có semantics riêng:

| Kiểu | Chiến lược thường gặp | Câu hỏi cần chốt |
|---|---|---|
| String/number/boolean | Replace | Nguồn nào thắng khi có hai giá trị? |
| Object/map | Deep merge hoặc replace | Có merge đệ quy không? |
| List/array | Replace, append hoặc merge theo key | Phần tử trùng được nhận diện thế nào? |
| Set | Union hoặc replace | Có loại bỏ phần tử trùng không? |
| Rule/policy | Priority, combine hoặc reject conflict | Quy tắc nào thắng khi cho phép và từ chối cùng xuất hiện? |
| Secret/reference | Replace theo nguồn được tin cậy | Nguồn nào có quyền cấp giá trị? |

Chiến lược phải gắn với ý nghĩa nghiệp vụ. Ví dụ danh sách allowedOrigins có thể hợp nhất bằng union, nhưng danh sách firewallRules có thứ tự có thể cần giữ nguyên thứ tự hoặc được đánh giá theo priority. Không nên append tùy tiện một danh sách mà thứ tự có ý nghĩa.

## 7. List và array: thay thế, nối thêm hay merge theo khóa?

List là nguồn gây nhiều nhầm lẫn vì có ít nhất ba cách hợp nhất:

### Replace toàn bộ

Giá trị mới thay danh sách cũ:

~~~yaml
plugins:
  - metrics
  - audit
~~~

Override:

~~~yaml
plugins:
  - tracing
~~~

Kết quả replace:

~~~yaml
plugins:
  - tracing
~~~

Đây thường là lựa chọn an toàn khi danh sách biểu diễn một cấu hình hoàn chỉnh.

### Append

Danh sách mới được nối vào cuối danh sách cũ:

~~~yaml
plugins:
  - metrics
  - audit
  - tracing
~~~

Append hữu ích khi mỗi lớp chỉ đóng góp thêm thành phần. Nhưng nếu cùng plugin xuất hiện hai lần, hệ thống cần quy định có cho phép duplicate hay không và có giữ thứ tự không.

### Merge theo định danh

Nếu mỗi phần tử có một key ổn định, có thể merge theo key:

~~~yaml
workers:
  - name: api
    replicas: 2
    image: api:v1
  - name: scheduler
    replicas: 1
    image: scheduler:v1
~~~

Override:

~~~yaml
workers:
  - name: api
    replicas: 4
~~~

Kết quả merge theo name:

~~~yaml
workers:
  - name: api
    replicas: 4
    image: api:v1
  - name: scheduler
    replicas: 1
    image: scheduler:v1
~~~

Merge theo key cần định nghĩa:

- Key nào định danh phần tử?
- Nếu phần tử trùng key xuất hiện trong cùng một nguồn thì xử lý thế nào?
- Phần tử mới được thêm ở vị trí nào?
- Cách xóa phần tử cũ là gì?
- Thứ tự danh sách có mang ý nghĩa không?

Nếu không có key ổn định, merge theo vị trí index thường dễ gây lỗi vì việc chèn một phần tử có thể làm thay đổi ý nghĩa các index phía sau.

## 8. Null, missing và delete không giống nhau

Trong cấu hình phân tầng, cần phân biệt:

- **Missing:** nguồn hiện tại không cung cấp đường dẫn đó; thường có nghĩa giữ giá trị từ lớp trước.
- **Null:** nguồn cung cấp rõ giá trị null; ý nghĩa phụ thuộc hợp đồng.
- **Delete/tombstone:** nguồn yêu cầu loại bỏ giá trị đã được khai báo ở lớp trước.
- **Default:** giá trị dự phòng được dùng khi không có nguồn nào cung cấp.

Ví dụ:

~~~json
{
  "feature": {
    "banner": "Welcome"
  }
}
~~~

Override:

~~~json
{
  "feature": {
    "banner": null
  }
}
~~~

Nếu null có nghĩa "xóa banner", kết quả không còn banner. Nếu null có nghĩa "không biết giá trị", resolver có thể giữ giá trị cũ hoặc bỏ qua override. Nếu null là một giá trị hợp lệ, kết quả phải giữ null. Không có cách hiểu phổ quát.

Một số định dạng patch dùng null như lệnh xóa. JSON Merge Patch (RFC 7396) dùng null để biểu thị xóa member trong object; điều này có nghĩa khó biểu diễn một giá trị null tường minh như dữ liệu cuối trong chính patch đó. JSON Patch (RFC 6902) có thao tác remove riêng, nên semantics khác.

Khi cần biểu diễn đủ ba trạng thái "không thay đổi", "đặt null" và "xóa", có thể dùng một kiểu operation tường minh:

~~~json
{
  "op": "remove",
  "path": "/feature/banner"
}
~~~

Hoặc định nghĩa cấu trúc patch riêng với các trạng thái SET, CLEAR và UNCHANGED. Không nên dùng một null mơ hồ cho nhiều ý nghĩa.

## 9. Precedence theo nguồn và precedence theo từng thuộc tính

Có hai mô hình phổ biến:

### Precedence toàn nguồn

Nguồn có độ ưu tiên cao hơn được áp dụng sau nguồn thấp hơn. Nó có thể thay thế hoặc merge với kết quả hiện tại tùy chiến lược:

~~~text
result = defaults
result = merge(result, commonConfig)
result = merge(result, productionConfig)
result = merge(result, environmentVariables)
result = merge(result, commandLine)
~~~

### Precedence theo path

Mỗi thuộc tính có thể có quy tắc riêng:

~~~text
database.host:
    production > common > default

security.allowedOrigins:
    policy layer only

logging.level:
    command line > environment > file > default
~~~

Precedence theo path hữu ích khi một số thuộc tính nhạy cảm không được mọi nguồn ghi đè. Ví dụ, tham số dòng lệnh có thể override log level nhưng không được thay public key hoặc security policy do tổ chức quản lý.

Hệ thống có thể kết hợp cả hai mô hình: precedence toàn nguồn là mặc định, còn path nhạy cảm có allow-list/deny-list hoặc policy riêng.

## 10. Ví dụ resolver cấu hình theo từng lớp

Giả sử hệ thống có các nguồn:

| Nguồn | Vai trò | Mức ưu tiên minh họa |
|---|---|---:|
| Defaults | Giá trị dự phòng | 10 |
| Common file | Cấu hình chung | 20 |
| Environment file | Cấu hình môi trường | 30 |
| Environment variables | Override triển khai | 40 |
| Command line | Override khi chạy | 50 |

Một resolver có thể sắp xếp nguồn tăng dần theo priority rồi áp dụng lần lượt:

~~~java
record ConfigSource(
    int priority,
    String name,
    Map<String, Object> values
) {}

Map<String, Object> resolve(List<ConfigSource> sources) {
    Map<String, Object> result = new LinkedHashMap<>();

    sources.stream()
        .sorted(Comparator.comparingInt(ConfigSource::priority))
        .forEach(source -> deepMerge(result, source.values()));

    return result;
}
~~~

Đây là pseudo-code: deepMerge cần được định nghĩa rõ về object, list, null, delete và kiểu không tương thích. Nếu hai nguồn có cùng priority và cùng path, resolver không nên âm thầm phụ thuộc thứ tự iteration không ổn định.

### Quy tắc xung đột cùng priority

Có thể chọn một trong các cách:

- Từ chối cấu hình và báo conflict.
- Yêu cầu nguồn khai báo thứ tự phụ rõ ràng.
- Dùng một tie-breaker ổn định đã được tài liệu hóa.
- Cho phép merge nếu hai giá trị tương thích theo semantics.

Với security policy, từ chối conflict thường an toàn hơn việc chọn ngẫu nhiên một giá trị.

## 11. Deep merge cần xử lý kiểu không tương thích

Giả sử lớp mặc định khai báo:

~~~yaml
retry:
  maxAttempts: 3
  delay:
    initialMs: 100
    maxMs: 2000
~~~

Lớp override:

~~~yaml
retry:
  delay: 500
~~~

Ở path retry.delay, một bên là object, bên kia là number. Resolver phải chọn chính sách:

- Replace object bằng number.
- Từ chối vì kiểu không tương thích.
- Dùng một quy tắc coercion được định nghĩa rõ.

Không nên tự động chuyển number thành object hoặc bỏ các field con mà không báo. Với cấu hình quan trọng, fail-fast giúp phát hiện lỗi ngay khi khởi động.

Một merge algorithm tốt nên phân biệt:

1. Hai object: merge theo key đệ quy nếu path cho phép.
2. Hai scalar cùng kiểu: replace theo precedence.
3. Khác kiểu: reject hoặc replace theo policy path.
4. Array: dùng semantics được khai báo riêng.
5. Null/tombstone: áp dụng quy tắc xóa hoặc giá trị null.

## 12. Hợp thành policy: allow và deny

Policy thường không thể giải quyết bằng deep merge đơn giản. Giả sử một lớp cho phép:

~~~yaml
permissions:
  - read
  - export
~~~

Một lớp khác từ chối:

~~~yaml
permissions:
  - export
~~~

Nếu chỉ append hai danh sách, export vừa được allow vừa bị deny. Cần quy tắc policy rõ ràng:

- Deny-overrides: deny thắng allow.
- Permit-overrides: allow thắng deny.
- First-applicable: quy tắc đầu tiên phù hợp quyết định.
- Only-one-applicable: yêu cầu đúng một quy tắc áp dụng; nhiều quy tắc cùng áp dụng là conflict.
- Ordered policy: đánh giá theo thứ tự có chủ đích.

Ví dụ deny-overrides:

~~~text
if any applicable rule says DENY:
    result = DENY
else if any applicable rule says ALLOW:
    result = ALLOW
else:
    result = NOT_APPLICABLE / default policy
~~~

Phải phân biệt NOT_APPLICABLE với PERMIT. Nếu không có rule nào khớp, hệ thống có thể từ chối theo mặc định (default deny). Điều này khác với việc không có cấu hình nghĩa là cho phép.

## 13. Ví dụ precedence trong CSS cascade

CSS là ví dụ quen thuộc về đặc tả được hợp thành từ nhiều nguồn. Một element có thể khớp nhiều rule:

~~~css
p {
  color: black;
}

.warning {
  color: orange;
}

#summary {
  color: red;
}
~~~

Nếu một paragraph vừa có class warning vừa có id summary, các declaration cùng đặt color cạnh tranh nhau. CSS cascade không chỉ dựa trên thứ tự xuất hiện; nó xét origin/importance, cascade layer, specificity, scoping proximity trong trường hợp liên quan và source order theo quy tắc cascade.

Đây là precedence, không phải deep merge. Hai declaration color không được pha trộn; một giá trị thắng theo thuật toán cascade. Các thuộc tính CSS khác nhau vẫn có thể đến từ các rule khác nhau, nên kết quả cuối là tập declaration được giải quyết theo từng property.

Ví dụ:

~~~css
.card {
  color: #222;
  padding: 16px;
}

.warning {
  color: #a30;
}
~~~

Một element có cả hai class có thể nhận color từ .warning nhưng vẫn nhận padding từ .card. Việc hợp thành diễn ra theo property.

Inheritance trong CSS là cơ chế khác: một số property được truyền từ parent xuống child khi child không có giá trị được cascade quyết định. Không nên đồng nhất inheritance với precedence giữa các rule.

## 14. Ví dụ cấu hình theo môi trường và Spring Boot

Ứng dụng thường có cấu hình chung và cấu hình riêng cho từng môi trường:

~~~text
application.yaml
application-development.yaml
application-production.yaml
~~~

Ví dụ:

~~~yaml
# application.yaml
app:
  timeout: 5s
  feature:
    audit: true
    reports: false
~~~

~~~yaml
# application-production.yaml
app:
  timeout: 2s
  feature:
    reports: true
~~~

Khi profile production hoạt động, cấu hình theo profile bổ sung/ghi đè giá trị theo quy tắc Config Data của phiên bản Spring Boot đang dùng. Biến môi trường và command-line properties có thể tiếp tục cung cấp giá trị có precedence cao hơn theo thứ tự property source của Spring Boot.

Không nên học thuộc một thứ tự rút gọn rồi áp dụng cho mọi loại nguồn. Spring Boot có danh sách property source cụ thể và thay đổi theo loại ứng dụng/phiên bản; khi cần chẩn đoán, hãy xem Environment và tài liệu đúng phiên bản.

Một điểm cần phân biệt: @Profile quyết định cấu hình hoặc bean có được áp dụng; property precedence quyết định giá trị cuối của property đã được nạp. Chúng giải quyết hai vấn đề khác nhau.

## 15. Ví dụ overlay desired state

Các hệ thống desired-state thường cho phép một cấu hình cơ sở và các overlay theo môi trường:

~~~text
base/
  deployment.yaml
  service.yaml

overlays/
  staging/
    kustomization.yaml
    deployment-patch.yaml
  production/
    kustomization.yaml
    deployment-patch.yaml
~~~

Base mô tả trạng thái chung; overlay production thay một số thuộc tính như replica, image hoặc resource limit. Công cụ build manifest hợp thành cấu hình cuối trước khi gửi tới cluster.

~~~yaml
# base deployment
spec:
  replicas: 2
  template:
    spec:
      containers:
        - name: api
          image: example/api:v1
~~~

~~~yaml
# production patch (minh họa)
spec:
  replicas: 5
  template:
    spec:
      containers:
        - name: api
          image: example/api:v2
~~~

Không phải mọi công cụ đều merge list theo cùng cách. Kustomize và Kubernetes có các kiểu patch khác nhau; Strategic Merge Patch có thể dựa vào merge key/patch strategy do schema API định nghĩa, trong khi JSON Merge Patch có semantics riêng và array thường được thay thế như một giá trị. Cần xác định loại patch đang dùng trước khi dự đoán kết quả.

Hợp thành manifest chỉ tạo ra desired configuration. Controller trong cluster vẫn phải quan sát trạng thái thực tế và reconcile để đưa hệ thống về trạng thái mong muốn. Merge/override cấu hình và reconcile runtime là hai giai đoạn khác nhau.

## 16. Thứ tự hợp thành có thể không giao hoán

Hai phép hợp thành A và B có thể cho kết quả khác nhau khi đổi thứ tự:

\[
A \oplus B \ne B \oplus A
\]

Ví dụ:

~~~text
base:     timeout = 10
staging:  timeout = 20
hotfix:   timeout = 5
~~~

Nếu hotfix được áp dụng sau staging, kết quả là 5. Nếu staging được áp dụng sau hotfix, kết quả là 20. Thứ tự là một phần của semantics.

Một số phép hợp nhất có tính giao hoán hoặc kết hợp trong điều kiện nhất định, ví dụ union của set:

\[
A \cup B = B \cup A
\]

Nhưng append list không giao hoán:

\[
[a] + [b] \ne [b] + [a]
\]

Nếu muốn hợp thành không phụ thuộc thứ tự, cần chọn phép toán có tính chất phù hợp hoặc thiết kế conflict resolution riêng. Không nên giả định deep merge luôn giao hoán, kết hợp hoặc idempotent.

### Các tính chất cần xem xét

| Tính chất | Ý nghĩa | Vì sao quan trọng |
|---|---|---|
| Deterministic | Cùng đầu vào và thứ tự tạo cùng kết quả. | Build và deploy có thể tái lập. |
| Associative | (A ⊕ B) ⊕ C bằng A ⊕ (B ⊕ C). | Có thể nhóm hoặc phân đoạn quá trình merge. |
| Commutative | A ⊕ B bằng B ⊕ A. | Có thể đổi thứ tự nguồn mà không đổi kết quả. |
| Idempotent | A ⊕ A bằng A. | Áp dụng lặp cùng lớp không tạo thay đổi mới. |
| Monotonic | Kết quả chỉ mở rộng theo một hướng được định nghĩa. | Hữu ích với tập quyền, facts hoặc desired-state constraints. |

Một phép merge object theo precedence thường không giao hoán. Một phép union set có thể giao hoán, kết hợp và idempotent. Hãy chọn tính chất dựa trên cách hệ thống cần vận hành.

## 17. Xung đột và cách giải quyết

Xung đột xảy ra khi hai đặc tả cùng cấp đưa ra yêu cầu không thể đồng thời thỏa:

~~~yaml
# source A
server:
  port: 8080
~~~

~~~yaml
# source B
server:
  port: 9090
~~~

Nếu hai nguồn có precedence khác nhau, nguồn cao hơn có thể thắng theo quy tắc. Nếu hai nguồn cùng priority, cần policy rõ ràng:

- **Fail on conflict:** dừng và báo lỗi.
- **Explicit priority:** yêu cầu priority duy nhất.
- **Deterministic tie-break:** dùng thứ tự hoặc ID ổn định được tài liệu hóa.
- **Merge:** chỉ khi hai yêu cầu có thể kết hợp hợp lệ.

Không nên dùng "file đọc sau thắng" nếu thứ tự file có thể thay đổi do glob, filesystem hoặc môi trường. Nếu source order là semantics, hãy biểu diễn nó trong cấu hình thay vì phụ thuộc vào thứ tự ngầm.

## 18. Provenance: biết giá trị cuối đến từ đâu

Khi cấu hình đã được hợp thành, chỉ nhìn giá trị cuối có thể không đủ để chẩn đoán. Cần biết:

- Giá trị nào đã thắng?
- Nó đến từ file, biến môi trường hay command line?
- Nguồn nào đã bị override?
- Có rule merge nào đã chạy?
- Giá trị bị xóa bởi tombstone nào?
- Có conflict nào đã được giải quyết không?

Một resolver có thể lưu metadata provenance cho mỗi path:

~~~text
database.host = db-prod.internal
  source: production.yaml
  priority: 30
  replaced: defaults.yaml

database.port = 5432
  source: defaults.yaml
  priority: 10
  no higher-priority value supplied
~~~

Provenance giúp tạo lệnh explain-config hoặc diagnostic an toàn. Không nên hiển thị secret hoặc giá trị nhạy cảm trong report; có thể chỉ hiển thị source, path và trạng thái đã được che.

## 19. Bảo mật và quyền override

Không phải nguồn nào cũng nên có quyền override mọi thuộc tính. Ví dụ:

- Developer có thể thay log level trong môi trường local.
- Operator có thể thay replica count trong giới hạn policy.
- Tenant có thể tùy chỉnh theme nhưng không thay secret hoặc quyền hệ thống.
- Request client có thể chọn page size nhưng không được ghi isAdmin.

Có thể mô tả quyền theo path:

| Path | Nguồn được phép override |
|---|---|
| logging.level | File, environment, command line |
| deployment.replicas | Deployment pipeline hoặc operator |
| security.trustedKeys | Security policy source |
| tenant.theme | Tenant configuration |
| user.isAdmin | Không nhận override từ request payload thông thường |

Precedence không thay thế authorization. Một nguồn có precedence cao hơn chỉ nên thắng nếu nó được phép ghi path đó. Resolver có thể kiểm tra quyền trước khi merge và từ chối nguồn không có thẩm quyền.

Nếu dữ liệu cấu hình đến từ nhiều tenant hoặc plugin, cần cách ly namespace và tránh để extension ghi đè path lõi.

## 20. Immutable composition và tránh thay đổi nguồn gốc

Một resolver không nên sửa trực tiếp object nguồn khi hợp thành:

~~~java
Map<String, Object> resolved = deepMerge(defaults, production);
~~~

Nếu deepMerge sửa defaults hoặc production tại chỗ, lần resolve tiếp theo có thể nhận đầu vào đã bị thay đổi. Điều này gây lỗi phụ thuộc thứ tự và khó kiểm thử.

Nên tạo kết quả mới hoặc dùng cấu trúc immutable:

~~~java
Map<String, Object> resolved =
    deepMerge(copyOf(defaults), production);
~~~

Đây vẫn là pseudo-code; copy phải deep-copy các cấu trúc lồng nhau nếu merge có thể thay đổi chúng. Một implementation có thể dùng immutable map, persistent data structure hoặc builder riêng.

Immutable composition giúp:

- Nguồn cấu hình có thể được tái sử dụng.
- Cùng đầu vào cho cùng kết quả.
- Dễ so sánh cấu hình trước/sau.
- Dễ cache kết quả theo fingerprint.
- Tránh side effect khó thấy trong quá trình resolve.

## 21. Kiểm thử precedence và merge semantics

Không nên chỉ kiểm tra một file cấu hình đơn lẻ. Cần kiểm thử các tổ hợp nguồn và ranh giới merge:

### Kiểm thử precedence

- Giá trị chỉ có ở defaults.
- Giá trị được khai báo ở defaults và environment.
- Giá trị bị override bởi environment variable.
- Giá trị tiếp tục bị override bởi command line.
- Hai nguồn cùng priority đưa ra giá trị khác nhau.
- Nguồn ưu tiên cao không có path đó.

### Kiểm thử merge

- Hai object có khóa khác nhau.
- Hai object có cùng leaf path.
- Object và scalar xung đột kiểu.
- List được replace, append hoặc merge theo key.
- Phần tử list trùng key.
- Null, missing và delete.
- Object lồng nhau có policy đóng/mở khác nhau.

### Kiểm thử tính chất

- Determinism: chạy resolver nhiều lần cho cùng đầu vào.
- Idempotence: áp dụng cùng overlay hai lần có tạo thay đổi không?
- Associativity: nhóm các nguồn có làm thay đổi kết quả không?
- Commutativity: đổi thứ tự có làm thay đổi kết quả không?
- Immutability: nguồn ban đầu có bị sửa không?

Không phải mọi phép merge cần có tất cả các tính chất trên. Điều quan trọng là biết tính chất nào được kỳ vọng và viết test chứng minh nó.

### Snapshot và explain tests

Có thể kiểm tra toàn bộ cấu hình đã resolve bằng snapshot hoặc golden file. Khi snapshot thay đổi, reviewer cần thấy path nào đổi, nguồn nào thắng và tại sao. Với hệ thống có provenance, test explain-config giúp bảo đảm diagnostic phản ánh đúng quá trình hợp thành.

## 22. Quy trình thiết kế quy tắc hợp thành

1. **Xác định nguồn:** liệt kê defaults, file, profile, environment, tenant, command line và policy.
2. **Định nghĩa precedence:** xác định thứ tự nguồn và xử lý nguồn cùng cấp.
3. **Định nghĩa merge theo kiểu:** scalar, object, list, set, rule và secret.
4. **Định nghĩa path nhạy cảm:** nguồn nào được phép override từng path.
5. **Phân biệt missing/null/delete:** chọn semantics tường minh.
6. **Xử lý kiểu không tương thích:** replace, reject hay coercion có kiểm soát.
7. **Xử lý conflict:** fail, priority hoặc merge khi có thể.
8. **Giữ deterministic:** không phụ thuộc thứ tự iteration hoặc trạng thái ngoài không khai báo.
9. **Giữ immutable và provenance:** không sửa nguồn, lưu nguồn gốc giá trị.
10. **Kiểm thử:** precedence, merge, conflict, tính chất đại số và security boundary.
11. **Quan sát:** cung cấp cách giải thích giá trị cuối mà không lộ secret.
12. **Tài liệu hóa:** ghi rõ semantics để mọi consumer hiểu cùng một kết quả.

## Ghi nhớ

Precedence xác định nguồn nào có quyền thắng; override thay giá trị ở một phạm vi; merge kết hợp nhiều phần đặc tả theo quy tắc. Muốn kết quả dự đoán được, phải định nghĩa riêng semantics cho scalar, object, list, null, delete và conflict. Thứ tự nguồn có thể làm phép hợp thành không giao hoán; cùng một lớp có thể không idempotent nếu append hoặc phát sinh tác dụng phụ. Hãy giữ resolver deterministic, kiểm soát quyền override theo path, lưu provenance và kiểm thử các tính chất mà hệ thống kỳ vọng. Khi đó nhiều lớp cấu hình có thể hợp thành một đặc tả hiệu lực rõ ràng để engine thực thi.
