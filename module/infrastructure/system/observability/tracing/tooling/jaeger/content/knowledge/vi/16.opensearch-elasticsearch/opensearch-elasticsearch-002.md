# Đặt tên, tiền tố chỉ mục và cách ly dữ liệu giữa các môi trường

Khi Jaeger lưu trace vào Elasticsearch hoặc OpenSearch, dữ liệu được ghi vào các index do storage backend quản lý. Quy ước tên index và tiền tố (prefix) giúp phân biệt dữ liệu Jaeger với dữ liệu của ứng dụng khác, tách production khỏi staging/development, áp dụng template và retention đúng phạm vi, đồng thời giới hạn quyền đọc/ghi cho từng workload.

Một prefix rõ ràng giúp vận hành dễ hơn, nhưng bản thân tên index không phải cơ chế bảo mật. Nếu Jaeger Query Service có credential đọc tất cả index, người dùng vẫn có thể truy vấn dữ liệu của môi trường khác qua API hoặc UI. Cách ly thực sự cần phối hợp giữa cấu hình storage, quyền backend, endpoint Query Service và lớp xác thực/phân quyền của nền tảng.

Trong Jaeger v2, dữ liệu thường đi từ OpenTelemetry/OTLP vào traces pipeline rồi qua storage exporter đến backend. Query Service đọc backend để trả trace cho Jaeger UI. Tên component, schema cấu hình, index family và tính năng alias/rollover phụ thuộc Jaeger v2 distribution cùng storage extension được đóng gói. Hãy xác minh cấu hình theo image/version đang chạy; ví dụ trong bài dùng để giải thích nguyên tắc và không thay thế schema chính thức của bản triển khai.

## 1. Index là gì trong Elasticsearch và OpenSearch?

Index là đơn vị logic để lưu và tìm kiếm document. Mỗi index có mapping mô tả cấu trúc field, settings điều khiển shard/replica và dữ liệu document. Với trace, storage backend có thể lưu span và metadata phục vụ tra cứu trong một hoặc nhiều index family.

Trong các cấu hình Jaeger Elasticsearch truyền thống, thường gặp các nhóm tên tương tự:

- jaeger-span-*: dữ liệu span.
- jaeger-service-*: metadata phục vụ danh sách service.
- jaeger-dependencies-*: dữ liệu quan hệ phụ thuộc service nếu tính năng tạo dependency được bật.

Tên thực tế, cách phân chia và suffix phụ thuộc phiên bản storage implementation. Một số backend có thể dùng index theo ngày, alias hoặc cơ chế rollover. Không nên giả định mọi Jaeger v2 build đều tạo đúng ba họ index này; hãy kiểm tra index thực tế sau khi ghi một trace thử nghiệm.

### Index name và index prefix

Prefix là phần tên ổn định đứng trước phần phân loại hoặc thời gian. Ví dụ minh họa:

~~~text
obs-jaeger-prod-span-2026.12.08
obs-jaeger-prod-service-2026.12.08
obs-jaeger-staging-span-2026.12.08
obs-jaeger-staging-service-2026.12.08
~~~

Trong ví dụ, obs-jaeger-prod và obs-jaeger-staging là prefix theo môi trường; span và service biểu thị nhóm dữ liệu; phần cuối là ngày. Đây là quy ước minh họa, không phải tên index bắt buộc của Jaeger.

Prefix nên ổn định trong suốt vòng đời của một môi trường. Không thêm trace ID, request ID, pod UID hoặc ngày hiện tại vào prefix cấu hình. Backend/Jaeger có thể tự quản lý suffix theo loại dữ liệu, ngày hoặc rollover policy.

## 2. Thiết kế quy ước đặt tên

Một quy ước tốt phải dễ đọc, có thể lọc bằng wildcard, phù hợp giới hạn tên index và không phụ thuộc vào thông tin thay đổi theo từng request.

Mẫu đặt tên có thể dùng:

~~~text
<organization>-<product>-<environment>-<data-family>-<date-or-generation>
~~~

Ví dụ:

| Môi trường | Prefix đề xuất | Index family minh họa |
|---|---|---|
| Production | acme-jaeger-prod | acme-jaeger-prod-span-* |
| Staging | acme-jaeger-stg | acme-jaeger-stg-span-* |
| Development | acme-jaeger-dev | acme-jaeger-dev-span-* |
| QA | acme-jaeger-qa | acme-jaeger-qa-span-* |

Nếu tổ chức có nhiều cluster hoặc region, có thể thêm định danh ổn định:

~~~text
acme-jaeger-prod-ap-southeast-1
acme-jaeger-prod-eu-west-1
~~~

Chỉ thêm region/cluster khi cần tách quyền, lifecycle, dung lượng hoặc vận hành. Nếu mỗi cluster đã có storage độc lập, lặp lại thông tin cluster trong mọi index name có thể không đem lại lợi ích.

### Quy tắc tên index

Nên dùng chữ thường, chữ số và dấu gạch ngang. Tên index của Elasticsearch/OpenSearch có các giới hạn ký tự và quy tắc riêng; thông thường cần tránh chữ hoa, dấu cách và các ký tự đặc biệt như backslash, slash, asterisk, question mark, quotation mark, dấu ngoặc nhọn, pipe, comma, hash và colon. Không bắt đầu tên bằng dấu gạch ngang, gạch dưới hoặc dấu cộng, và không dùng tên dấu chấm hoặc hai dấu chấm.

Hãy kiểm tra quy tắc của phiên bản backend đang triển khai trước khi đưa prefix vào production. Prefix ngắn, dễ đọc sẽ giúp wildcard, role mapping, lifecycle policy và dashboard ít phức tạp hơn.

### Không đưa thông tin request vào prefix

Prefix mô tả phạm vi lưu trữ, không mô tả từng request. Tránh các kiểu:

- jaeger-user-12345
- jaeger-order-987654
- jaeger-pod-7c9d8f6b8d-abcde
- jaeger-2026-12-08 được thay đổi mỗi ngày trong cấu hình writer mà không có kế hoạch rollover.

Những giá trị biến đổi làm tăng số index, phức tạp hóa quyền và lifecycle, đồng thời có thể làm Jaeger writer/query không còn trỏ đến cùng dữ liệu.

## 3. Tách tên index khỏi tên service trong trace

Tên service trong trace và prefix của index phục vụ hai mục đích khác nhau:

| Thành phần | Ví dụ | Mục đích |
|---|---|---|
| Index prefix | acme-jaeger-prod | Chọn phạm vi lưu trữ của một Jaeger deployment |
| service.name | order-service | Nhận diện logical service tạo telemetry |
| service.namespace | commerce | Nhóm service theo miền logic |
| service.version | 2.4.1 | Phiên bản ứng dụng |
| deployment.environment.name | production | Môi trường triển khai |
| k8s.namespace.name | commerce-prod | Namespace Kubernetes thực tế |

Không nên đổi service.name thành order-service-prod chỉ để phân biệt index nếu hệ thống đã dùng deployment.environment.name cho mục đích đó. Tên service ổn định giúp so sánh giữa môi trường và phiên bản. Environment có thể được đặt thành resource attribute từ SDK hoặc bổ sung bởi Collector theo nguồn tin cậy.

Nếu các môi trường ghi chung một backend, environment attribute có ích cho truy vấn và phân tích. Nhưng attribute này chỉ là metadata; nó không tự tách index, không tự giới hạn quyền và không ngăn người dùng truy cập dữ liệu của môi trường khác.

## 4. Các mức cách ly dữ liệu giữa môi trường

Có nhiều cách tách dữ liệu. Chọn mức cách ly theo độ nhạy dữ liệu, yêu cầu tuân thủ, blast radius và năng lực vận hành.

### Cách ly bằng cluster riêng

Mỗi môi trường dùng một Elasticsearch/OpenSearch cluster riêng, ví dụ production có cluster và credential riêng, staging có cluster riêng.

Ưu điểm:

- Ranh giới dữ liệu và quyền rõ ràng.
- Lỗi, tải truy vấn hoặc index pressure ở staging ít ảnh hưởng production hơn.
- Có thể áp dụng retention, backup, upgrade và scaling khác nhau.
- Dễ giới hạn network path và credential theo môi trường.

Đổi lại, chi phí hạ tầng và công sức vận hành tăng. Cách này phù hợp khi production cần mức cách ly cao, có yêu cầu bảo mật hoặc workload khác biệt đáng kể.

### Cách ly bằng index prefix và role riêng

Các môi trường dùng chung cluster nhưng có prefix khác nhau. Writer production chỉ được ghi vào index pattern production; writer staging chỉ ghi vào pattern staging. Reader/query service cũng được cấp quyền theo phạm vi tương ứng.

Ví dụ:

~~~text
Production writer/reader:
  acme-jaeger-prod-*

Staging writer/reader:
  acme-jaeger-stg-*

Development writer/reader:
  acme-jaeger-dev-*
~~~

Đây là cách tiết kiệm tài nguyên hơn cluster riêng, nhưng các môi trường vẫn chia sẻ cluster capacity, control plane và failure domain. Cần role mapping chính xác và kiểm thử truy cập chéo.

### Cách ly theo tenant hoặc document field

Một số kiến trúc lưu dữ liệu nhiều tenant trong cùng index và gắn tenant/project attribute cho mỗi document. Khi đó, lớp query phải thực thi bộ lọc tenant một cách đáng tin cậy. Nếu người dùng có thể bỏ filter hoặc gọi trực tiếp Query API/backend, metadata tenant đơn thuần không tạo ra cách ly an toàn.

Chỉ dùng mô hình này khi storage, Jaeger query path hoặc gateway có hỗ trợ authorization theo tenant đã được kiểm chứng. Không tự thêm một field environment rồi xem đó là ranh giới bảo mật.

### Cách ly bằng Jaeger deployment riêng

Có thể chạy Jaeger v2 Query Service và ingest pipeline riêng cho từng môi trường, mỗi deployment dùng endpoint, prefix và credential riêng. Cách này làm rõ ownership và giảm nguy cơ cấu hình query nhầm backend.

Nếu vẫn dùng chung cluster storage, phải bảo đảm role của từng Jaeger deployment chỉ truy cập đúng prefix. Tách process mà dùng credential toàn quyền không tạo ra cách ly dữ liệu.

## 5. Mô hình đề xuất cho production và non-production

Với một hệ thống có production, staging và development, có thể bắt đầu bằng cấu trúc:

~~~text
OpenTelemetry apps - production
       |
       v
Jaeger v2 production pipeline
       |
       | writer credential: prod only
       v
acme-jaeger-prod-*  <---- production Query Service

OpenTelemetry apps - staging
       |
       v
Jaeger v2 staging pipeline
       |
       | writer credential: staging only
       v
acme-jaeger-stg-*   <---- staging Query Service

OpenTelemetry apps - development
       |
       v
Jaeger v2 development pipeline
       |
       | writer credential: dev only
       v
acme-jaeger-dev-*   <---- development Query Service
~~~

Trong mô hình này, mỗi pipeline có storage prefix và credential phù hợp. Query Service production chỉ đọc dữ liệu production. Nếu tổ chức cần một giao diện tổng hợp nhiều môi trường, hãy dùng lớp truy vấn có xác thực và authorization rõ ràng; không cấp credential đọc toàn bộ index cho mọi người chỉ để tiện tìm kiếm.

## 6. Cấu hình prefix trong Jaeger v2

Jaeger v2 dùng cấu hình theo component/extension của OpenTelemetry Collector. Tên component, đường dẫn YAML và tên field cho Elasticsearch/OpenSearch có thể thay đổi theo distribution và phiên bản. Một số cấu hình Jaeger storage truyền thống dùng tùy chọn tương tự index_prefix; không được mặc định field đó tồn tại với đúng tên và vị trí trong mọi Jaeger v2 image.

Trước khi cấu hình:

1. Xác định image Jaeger v2 và tag/version chính xác.
2. Xác nhận storage extension/exporter cho Elasticsearch hoặc OpenSearch có trong image.
3. Đọc schema cấu hình của component từ đúng distribution.
4. Tìm field điều khiển prefix, alias, index date, template và rollover nếu được hỗ trợ.
5. Cấu hình writer và Query Service cùng prefix/backend.
6. Kiểm tra index thực tế được tạo sau khi gửi trace thử.

Ví dụ dưới đây là mô hình cấu hình minh họa, không phải YAML có thể sao chép nguyên trạng:

~~~yaml
# PSEUDOCONFIG: thay bằng schema của Jaeger v2 distribution đang dùng.
storage:
  backend: elasticsearch
  endpoint: https://search-prod.example.internal
  index_prefix: acme-jaeger-prod
  credentials:
    secret_ref: jaeger-prod-storage
~~~

Không đặt password, token hoặc private key trực tiếp trong file cấu hình được commit. Dùng Kubernetes Secret hoặc secret manager và cấp credential tối thiểu.

### Writer và Query Service phải thống nhất

Một lỗi cấu hình thường gặp là writer ghi vào prefix production trong khi Query Service đọc prefix staging, hoặc ngược lại. Khi đó:

- Collector có thể báo export thành công.
- Index mới vẫn xuất hiện trong cluster.
- Jaeger UI không tìm thấy trace vì Query Service đang đọc một index pattern khác.

Hãy xác minh cả hai đường cấu hình. Nếu Jaeger v2 deployment dùng một storage extension chung cho ingest và query, kiểm tra extension đó đang trỏ đúng backend và prefix. Nếu hai thành phần cấu hình riêng, so sánh endpoint, cluster, credential và index namespace.

## 7. Index template và mapping

Index template áp dụng settings và mappings cho index mới khớp một pattern. Với dữ liệu Jaeger, template cần tương thích schema mà storage implementation ghi ra. Một mapping không phù hợp có thể làm lỗi ghi, đổi kiểu field hoặc khiến truy vấn theo tag không hoạt động.

Những nội dung cần quản lý trong template:

- Number of shards và replicas.
- Mapping cho timestamp, duration và các trường định danh.
- Kiểu dữ liệu cho attributes được index.
- Dynamic mapping policy.
- Refresh interval phù hợp ingest/query.
- Compression và codec nếu backend hỗ trợ.
- Lifecycle/rollover policy.

Template nên được giới hạn bằng pattern theo môi trường, ví dụ acme-jaeger-prod-* và acme-jaeger-stg-*. Nếu tất cả môi trường dùng chung một template, hãy xác nhận settings và mapping thực sự giống nhau; nếu production cần retention/replica khác, dùng template riêng có thứ tự ưu tiên rõ ràng.

Không tự tạo mapping cho các document Jaeger dựa trên suy đoán. Hãy kiểm tra template do storage extension tạo hoặc cung cấp, mapping của index thực tế và tài liệu tương ứng. Khi nâng Jaeger hoặc storage backend, kiểm tra khả năng tương thích schema trước khi đổi template.

## 8. Alias, rollover và tên index theo thời gian

Index alias là tên logic trỏ đến một hoặc nhiều index vật lý. Alias có thể giúp ứng dụng đọc/ghi qua một tên ổn định trong khi backend rollover index theo thời gian hoặc dung lượng.

Ví dụ khái niệm:

~~~text
Alias ghi:
  acme-jaeger-prod-span-write
        |
        v
Index vật lý hiện tại:
  acme-jaeger-prod-span-000042

Alias đọc:
  acme-jaeger-prod-span-read
        |
        +--> acme-jaeger-prod-span-000041
        +--> acme-jaeger-prod-span-000042
~~~

Tên alias và cách rollover phải khớp với cách Jaeger storage implementation truy vấn và ghi dữ liệu. Không tự tạo alias rồi giả định Jaeger tự động sử dụng alias đó. Kiểm tra tùy chọn alias/rollover được hỗ trợ, quyền quản lý alias và quy trình rollover trong phiên bản đang chạy.

Khi rollover, xác minh:

- Writer alias trỏ đến đúng write index.
- Query alias hoặc index pattern bao phủ dữ liệu cần đọc.
- Index mới nhận đúng template.
- Retention policy áp dụng cho index mới.
- Jaeger Query Service tiếp tục tìm trace cũ trong phạm vi retention.

## 9. Retention và lifecycle theo môi trường

Production, staging và development thường có nhu cầu lưu trữ khác nhau. Ví dụ, production có thể cần giữ trace bảy ngày để điều tra sự cố, staging chỉ cần hai ngày, còn development chỉ cần một ngày. Đây là ví dụ chính sách; giá trị thực tế cần dựa vào mục tiêu vận hành và chi phí.

| Môi trường | Retention minh họa | Lý do |
|---|---:|---|
| Production | 7–14 ngày | Điều tra incident và regression |
| Staging | 2–3 ngày | Xác minh release gần nhất |
| Development | 1 ngày | Debug ngắn hạn |
| Performance test | Theo đợt test | So sánh benchmark, sau đó archive hoặc xóa |

Áp dụng lifecycle policy theo index pattern riêng. Với Elasticsearch có thể dùng index lifecycle management theo phiên bản; OpenSearch có Index State Management hoặc cơ chế lifecycle tương ứng. Tên policy, API và tính năng phụ thuộc phiên bản.

Không gắn policy xóa chung acme-jaeger-* nếu production và non-production cần retention khác nhau. Kiểm tra thứ tự policy, pattern match và index rollover để tránh xóa nhầm dữ liệu production.

### Retention không thay thế sampling

Sampling quyết định trace nào được gửi/lưu. Retention quyết định dữ liệu đã lưu còn tồn tại bao lâu. Tách prefix theo môi trường không làm giảm trace rate; nó chỉ tổ chức nơi dữ liệu được ghi. Muốn giảm dung lượng, cần xem sampling, kích thước span, retention và index overhead cùng nhau.

## 10. Quyền truy cập theo index pattern

Mỗi môi trường nên có credential riêng cho writer và reader nếu backend hỗ trợ. Ví dụ nguyên tắc phân quyền:

| Principal | Quyền | Index pattern |
|---|---|---|
| Jaeger production writer | Create/write/index theo yêu cầu component | acme-jaeger-prod-* |
| Jaeger production reader | Read/search | acme-jaeger-prod-* |
| Jaeger staging writer | Create/write/index theo yêu cầu component | acme-jaeger-stg-* |
| Jaeger staging reader | Read/search | acme-jaeger-stg-* |
| Jaeger development writer/reader | Chỉ quyền cần cho dev | acme-jaeger-dev-* |

Quyền thực tế phải bao gồm các thao tác mà storage extension cần, chẳng hạn tạo index, ghi document, đọc mapping hoặc quản lý alias/template nếu component thực hiện các thao tác đó. Không cấp cluster-admin hoặc quyền quản trị toàn cluster cho Jaeger nếu chỉ cần ghi trace.

Tách writer và reader giúp giảm blast radius. Writer không nhất thiết cần đọc toàn bộ dữ liệu; Query Service không nhất thiết cần quyền quản lý template hoặc xóa index. Tuy nhiên, component có thể yêu cầu một số quyền quản lý trong giai đoạn khởi tạo; hãy xác minh từ tài liệu và log thực tế.

### Prefix không phải authorization

Nếu một Query Service có role đọc acme-jaeger-*, người dùng truy cập qua service đó có thể tìm cả production, staging và development, trừ khi có lớp authorization giới hạn phạm vi. Việc UI mặc định chọn một environment không bảo vệ Query API khỏi request khác.

Kiểm thử bằng cách:

1. Dùng production reader gọi API với một trace ID staging đã biết.
2. Xác nhận request bị từ chối hoặc không thể đọc dữ liệu staging theo chính sách.
3. Dùng staging reader truy vấn trace production và xác nhận không có quyền.
4. Kiểm tra cả UI lẫn gọi Query API trực tiếp.
5. Kiểm tra không thể truy cập storage endpoint bằng credential của môi trường khác.

Nếu backend không hỗ trợ quyền index-level phù hợp, dùng cluster riêng hoặc một lớp gateway/query tách biệt đã được kiểm chứng.

## 11. Cách ly trong Kubernetes

Khi Jaeger v2 và OpenSearch/Elasticsearch chạy trong Kubernetes, có thể tổ chức deployment và secret theo namespace môi trường:

~~~text
Namespace observability-prod
  jaeger-prod
  Secret: jaeger-prod-storage
  NetworkPolicy -> search-prod endpoint

Namespace observability-stg
  jaeger-stg
  Secret: jaeger-stg-storage
  NetworkPolicy -> search shared endpoint (stg role)
~~~

Namespace tạo ranh giới quản lý Kubernetes nhưng không tự động tách index trong cùng cluster search. Cần kết hợp:

- ServiceAccount và Secret riêng.
- RBAC tối thiểu cho Kubernetes API nếu Jaeger cần đọc metadata.
- NetworkPolicy giới hạn egress đến đúng endpoint storage.
- Index role giới hạn prefix.
- Ingress/authentication riêng cho UI và Query API.
- Resource attributes environment đúng với workload.

Không mount chung một secret có quyền toàn cluster cho mọi Jaeger deployment. Không đặt endpoint storage production vào ConfigMap dùng chung nếu nhóm staging có thể sửa hoặc đọc cấu hình đó.

## 12. Kiểm tra index đang được tạo

Sau khi triển khai, gửi một trace thử từ từng môi trường và kiểm tra index trong OpenSearch/Elasticsearch. Các lệnh dưới đây là ví dụ quan sát, cần điều chỉnh endpoint, TLS và authentication:

~~~bash
# Liệt kê index production theo prefix
curl -sS 'https://search.example.internal/_cat/indices/acme-jaeger-prod-*?v'

# Liệt kê index staging
curl -sS 'https://search.example.internal/_cat/indices/acme-jaeger-stg-*?v'

# Xem alias
curl -sS 'https://search.example.internal/_cat/aliases/acme-jaeger-prod-*?v'

# Xem mapping của một index cụ thể
curl -sS 'https://search.example.internal/acme-jaeger-prod-span-2026.12.08/_mapping'
~~~

Các đường dẫn _cat, alias và mapping API tương tự trên Elasticsearch/OpenSearch nhưng response và quyền cần thiết phụ thuộc phiên bản. Không đưa password/token thật vào shell history; dùng cơ chế credential an toàn của môi trường.

Kiểm tra:

- Trace production chỉ làm tăng index thuộc prefix production.
- Trace staging chỉ làm tăng index thuộc prefix staging.
- Index mới có mapping và settings đúng template.
- Alias/rollover trỏ đúng index nếu được dùng.
- Query Service của từng môi trường tìm được trace vừa gửi.
- Credential môi trường này không đọc được index pattern của môi trường khác.

Nếu index không xuất hiện, xem log storage exporter, receiver và backend; không tự tạo index rỗng để che lỗi ghi.

## 13. Chẩn đoán khi Jaeger không tìm thấy trace

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Exporter ghi thành công nhưng UI rỗng | Query Service dùng prefix/backend khác | So sánh endpoint, storage name và prefix ở writer/query |
| Index xuất hiện dưới prefix sai | Environment config hoặc storage prefix bị đặt nhầm | Kiểm tra config đã nạp và rollout thực tế |
| Trace production lẫn trong staging | Writer dùng chung prefix/credential hoặc routing sai | Kiểm tra index name, resource environment và principal |
| Writer bị 403 | Role thiếu quyền create/write hoặc index pattern không khớp | Xem backend audit/security log và role mapping |
| Query trả 403 | Reader không có quyền search/read | Kiểm tra quyền index pattern của Query Service |
| Index mới không có template | Template pattern không khớp prefix hoặc priority sai | Kiểm tra index template match và mapping |
| Trace cũ biến mất | Lifecycle/retention xóa index hoặc alias không còn trỏ đến index | Kiểm tra policy, index state và retention |
| Alias trỏ sai index | Rollover hoặc bootstrap lỗi | Kiểm tra alias membership và write index |
| Một môi trường thấy dữ liệu môi trường khác | Reader role quá rộng hoặc query gateway thiếu authorization | Kiểm tra API trực tiếp và quyền backend |
| Service list thiếu sau đổi prefix | Query Service đọc namespace mới nhưng dữ liệu còn ở prefix cũ | Xác định phạm vi migration và truy vấn lịch sử |

### Trình tự điều tra

1. Ghi trace ID, environment và timestamp của request thử.
2. Xác nhận SDK đã export OTLP và Jaeger receiver chấp nhận span.
3. Kiểm tra storage exporter có ghi vào đúng cluster không.
4. Liệt kê index theo prefix môi trường dự kiến.
5. Xác minh document/trace tồn tại trong index tương ứng bằng công cụ backend được phép.
6. Kiểm tra Query Service đọc đúng cluster, prefix, alias và tenant.
7. Kiểm tra role, index pattern và response HTTP.
8. Kiểm tra template, mapping, rollover và lifecycle nếu index tồn tại nhưng truy vấn sai.

Không kết luận sampling làm mất trace nếu dữ liệu thực tế đã được ghi dưới prefix khác. Cũng không kết luận index bị xóa nếu Query Service đơn giản đang đọc sai alias hoặc endpoint.

## 14. Thay đổi prefix và di chuyển dữ liệu

Đổi prefix thường khiến writer tạo hoặc sử dụng index namespace mới. Dữ liệu lịch sử không tự động chuyển sang prefix mới. Sau khi đổi, UI có thể chỉ thấy trace mới trong namespace mới, trong khi trace cũ vẫn nằm ở index cũ.

Trước khi đổi prefix:

1. Xác định lý do thay đổi và phạm vi môi trường bị ảnh hưởng.
2. Ghi lại index pattern, alias, template, lifecycle policy và role hiện tại.
3. Xác định thời gian cần giữ dữ liệu cũ và liên kết trace từ ticket/log.
4. Chọn chiến lược: đọc song song hai prefix trong giai đoạn chuyển tiếp, reindex dữ liệu lịch sử, hoặc chấp nhận giới hạn lịch sử.
5. Kiểm tra mapping và template của index đích.
6. Thử chuyển một tập dữ liệu nhỏ và xác minh trace ID lookup cùng search theo service/time range.
7. Cập nhật writer, Query Service, role và lifecycle theo cùng một kế hoạch.
8. Theo dõi ingest và query sau cutover; chỉ xóa index cũ khi retention và yêu cầu điều tra cho phép.

Không đổi prefix trong lúc chưa xác định Query Service đọc pattern nào. Không xóa index cũ chỉ vì writer mới đã tạo index mới; dữ liệu lịch sử có thể vẫn cần thiết.

## 15. Quy ước cho nhiều team hoặc tenant

Nếu nhiều team dùng chung Jaeger, có thể phân biệt theo môi trường và team ở cấp deployment hoặc tenant. Ví dụ:

~~~text
acme-jaeger-prod-commerce-*
acme-jaeger-prod-payments-*
acme-jaeger-stg-commerce-*
acme-jaeger-stg-payments-*
~~~

Chỉ thêm team vào prefix nếu có nhu cầu cách ly storage, lifecycle hoặc quyền riêng. Nếu mục tiêu chỉ là lọc trace theo service owner, có thể dùng resource attributes như team.name hoặc metadata tương đương và giữ chung prefix môi trường. Nhưng attribute không thay thế authorization.

Tránh tạo một index prefix cho mỗi service nếu storage implementation vốn quản lý service trong index family chung. Cách chia quá nhỏ có thể tạo nhiều index/shard nhỏ, tăng overhead cluster và khiến Jaeger Query Service khó tổng hợp. Thiết kế phải phù hợp với cách storage extension tổ chức dữ liệu, không chỉ theo mong muốn phân nhóm.

Với tenant isolation thực sự, xác minh mọi đường đọc: Jaeger UI, Query API, API gateway, storage credential và endpoint quản trị backend. Kiểm thử truy cập chéo bằng principal riêng của từng tenant.

## 16. Checklist trước khi đưa naming convention vào production

- Prefix có tên ổn định, chữ thường và không chứa dữ liệu request.
- Có quy ước rõ cho environment, region/cluster và data family.
- service.name được giữ ổn định; environment được thể hiện bằng resource attribute riêng.
- Writer và Query Service dùng cùng endpoint, prefix/alias và phạm vi dữ liệu.
- Index template khớp pattern và schema của Jaeger storage implementation.
- Alias/rollover đã được kiểm thử nếu component sử dụng.
- Lifecycle/retention áp dụng đúng prefix, không xóa nhầm production.
- Writer và reader có credential riêng với quyền tối thiểu.
- Query API được bảo vệ, không chỉ UI.
- Kubernetes Secret, RBAC và NetworkPolicy được tách theo môi trường.
- Đã thử truy vấn trace chéo môi trường và xác nhận bị chặn.
- Đã thử gửi trace từ từng môi trường và xác nhận index được tạo đúng prefix.
- Có kế hoạch backup, restore, migration và rollback khi đổi prefix.
- Đã xác minh component và schema có trong Jaeger v2 image đang chạy.

## 17. Nguyên tắc cần nhớ

- Prefix tổ chức index; nó không tự tạo ranh giới bảo mật.
- Dùng prefix ổn định cho environment, tránh đưa trace ID, pod ID hoặc giá trị biến đổi vào tên index.
- Tách service.name khỏi index prefix; dùng resource attributes riêng để mô tả version và environment.
- Có thể cách ly bằng cluster riêng, prefix/role riêng, tenant-aware query hoặc Jaeger deployment riêng; chọn theo mức cô lập cần thiết.
- Writer và Query Service phải đọc/ghi cùng backend và namespace.
- Template, mapping, alias, rollover và lifecycle phải khớp index pattern thực tế.
- Cấp quyền theo index pattern cho từng môi trường và kiểm thử truy cập chéo qua cả UI lẫn API.
- Namespace Kubernetes và environment attribute không tự thay thế quyền backend.
- Đổi prefix không tự di chuyển dữ liệu lịch sử; cần kế hoạch đọc song song, reindex hoặc giới hạn lịch sử.
- Xác minh storage component và schema theo Jaeger v2 distribution đang triển khai.

Quy ước index naming tốt giúp dữ liệu Jaeger dễ quản lý, tìm kiếm và áp dụng retention theo môi trường. Cách ly đáng tin cậy cần thêm credential và quyền index phù hợp, Query Service được cấu hình đúng phạm vi, cùng kiểm thử truy cập chéo. Khi prefix, template, alias, lifecycle và quyền được quản lý nhất quán, production và non-production có thể dùng chung hạ tầng một cách có kiểm soát hoặc được tách thành các cluster riêng khi yêu cầu bảo mật và độ sẵn sàng đòi hỏi.
