# Tags ở host, container, pod, integration và ứng dụng

Một dịch vụ chạy trong pod, pod chạy trên node, Agent thu thập metrics từ node và integration kết nối tới một cơ sở dữ liệu. Khi nhìn vào Datadog, bạn có thể thấy tag ở nhiều nơi nhưng không phải tag nào cũng mô tả cùng một đối tượng hoặc tự xuất hiện trên mọi tín hiệu.

Một tag `team:platform` gắn ở host có thể nói về nhóm quản lý máy. Trong khi đó, dịch vụ trên máy thuộc nhóm thương mại điện tử. Nếu dùng chung ý nghĩa không rõ ràng hoặc mặc định mọi tag đều được kế thừa, dashboard có thể phân nhóm sai, logs khó nối với traces và chi phí metrics tăng ngoài dự kiến.

Bài học giải thích nguồn, phạm vi và cách kiểm chứng tag ở năm lớp: host, container, pod, integration và ứng dụng. Mục tiêu là tạo ngữ cảnh nhất quán cho metrics, logs và APM traces mà vẫn giữ đúng ý nghĩa của từng lớp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đối tượng được tag với thành phần cung cấp tag.
- Chọn vị trí khai báo phù hợp cho từng loại thông tin.
- Giải thích vì sao tag ở host, container hoặc pod chưa chắc tự xuất hiện trên mọi telemetry.
- Cấu hình ngữ cảnh `env`, `service`, `version` tại những thành phần cần thiết.
- Nhận diện xung đột tag và tránh giả định một thứ tự ghi đè chung.
- Kiểm tra tag trên dữ liệu thực tế thay vì chỉ nhìn cấu hình.
- Đánh giá tác động của nhãn động và cardinality.

Bạn nên hiểu host, container, pod và integration check ở mức cơ bản. Những đoạn YAML trong bài là ví dụ cấu hình có phạm vi, không phải bộ triển khai hoàn chỉnh.

## 2. Hai câu hỏi phải trả lời cho mỗi tag

Với một tag `key:value`, hãy hỏi:

1. Tag này mô tả đối tượng nào?
2. Thành phần nào có trách nhiệm gắn nó vào dữ liệu?

Ví dụ:

```text
host_owner:platform
→ Mô tả nhóm quản lý host.
→ Có thể được khai báo trong cấu hình thu thập hạ tầng.

service:checkout-api
→ Mô tả dịch vụ ứng dụng.
→ Cần được cấu hình ở nguồn hoặc cơ chế xác định dịch vụ phù hợp.

version:2.4.0
→ Mô tả phiên bản của một dịch vụ cụ thể.
→ Thường đến từ quy trình build và triển khai ứng dụng.
```

Tag có cùng tên nhưng khác ý nghĩa là một nguồn lỗi lớn. Nếu `team` ở host nghĩa là nhóm quản lý máy, còn `team` ở ứng dụng nghĩa là nhóm chịu trách nhiệm dịch vụ, cần thống nhất quy ước hoặc tách thành những key rõ nghĩa.

### Tag không phải cơ chế định tuyến tài khoản

Tag `env:production` mô tả môi trường dữ liệu. Nó không chọn organization, không đổi site và không tự cấp quyền xem dữ liệu. Site, thông tin xác thực và cơ chế phân quyền phải được cấu hình riêng.

Cũng không nên coi một tag là hàng rào bảo vệ dữ liệu chỉ vì dashboard thường dùng nó để lọc. Quyền truy cập cần được quản trị theo khả năng và chính sách của sản phẩm.

## 3. Năm lớp tag và phạm vi điển hình

| Lớp | Đối tượng chính | Nguồn khai báo thường gặp | Ví dụ phù hợp |
| --- | --- | --- | --- |
| Host | Máy hoặc thực thể hạ tầng mà Agent nhận diện | Cấu hình Agent, metadata hoặc integration hạ tầng | `host_owner:platform`, `host_role:worker` |
| Container | Container và workload tương ứng | Container labels, metadata và cấu hình thu thập | `service:checkout-api`, `version:2.4.0` |
| Pod | Pod cùng các thuộc tính workload Kubernetes | Pod labels và cơ chế ánh xạ metadata | `env:staging`, `team:commerce` |
| Integration | Nguồn mà một check đang đọc | Cấu hình integration và từng instance | `component:cache`, `cache_role:session` |
| Ứng dụng | Dịch vụ và thao tác ứng dụng | Biến môi trường, SDK, tracer, log hoặc mã phát metric | `env:production`, `service:checkout-api`, `version:2.4.0` |

Đây là cách phân loại để thiết kế, không phải quy tắc rằng một tag chỉ được xuất hiện ở đúng một lớp. Một thông tin có thể cần khai báo ở nhiều thành phần để các tín hiệu có cùng ngữ cảnh.

Điều cần tránh là để những bản sao đó lệch nhau hoặc áp dụng vào dữ liệu không thuộc phạm vi của thông tin.

## 4. Tag ở host: mô tả hạ tầng dùng chung

Tag host hữu ích cho những thuộc tính ổn định của máy hoặc nhóm máy: vai trò hạ tầng, nhóm quản lý, vùng hoặc dự án theo thiết kế.

Ví dụ một phần cấu hình Agent:

```yaml
tags:
  - host_owner:platform
  - host_role:application-worker
  - cost_center:shared-platform
```

Hoặc biểu diễn bằng biến môi trường theo định dạng hỗ trợ:

```text
DD_TAGS=host_owner:platform host_role:application-worker cost_center:shared-platform
```

Cần chọn nguồn cấu hình chính và kiểm tra cách biến môi trường ảnh hưởng cấu hình file. Không quản lý nhiều bản sao mâu thuẫn mà không có quy ước.

### Khi nào không nên đặt tên dịch vụ ở phạm vi host?

Nếu một host chạy nhiều ứng dụng, `service:checkout-api` ở cấp chung có thể mô tả sai dữ liệu của những ứng dụng còn lại. Tương tự, một host chứa workload của cả staging và production không nên được diễn giải đơn giản là thuộc một môi trường duy nhất cho mọi dữ liệu.

Ở trường hợp dùng chung, đặt thuộc tính mô tả host tại host; thuộc tính môi trường và dịch vụ đặt tại workload hoặc nguồn dữ liệu phù hợp.

### Tag host không mặc nhiên là tag của mọi span

Một giao diện có thể hiển thị quan hệ giữa host và dịch vụ, nhưng điều đó không chứng minh mọi span có đầy đủ tag host như các chiều truy vấn hoặc phân nhóm. Việc gắn và hiển thị phụ thuộc loại dữ liệu cùng cơ chế enrichment.

Muốn dùng một tag để lọc traces, hãy kiểm tra nó trên dữ liệu tracing thực tế. Đừng chỉ nhìn tag trong trang host rồi suy ra mọi tín hiệu đều có tag đó.

## 5. Tag ở container: metadata cần có đường tới Agent

Container có thể mang labels. Labels là metadata của nền tảng container; chúng không tự trở thành mọi tag Datadog nếu chưa có cơ chế thu thập hoặc ánh xạ phù hợp.

Ví dụ các Docker labels dùng cho ngữ cảnh dịch vụ:

```yaml
labels:
  com.datadoghq.tags.env: staging
  com.datadoghq.tags.service: checkout-api
  com.datadoghq.tags.version: "2.4.0"
  com.example.team: commerce
```

Các labels chuẩn liên quan `env`, `service`, `version` có vai trò trong unified service tagging theo cơ chế triển khai được hỗ trợ. Label tùy ý như `com.example.team` cần được ánh xạ nếu muốn sử dụng như tag theo cách đó.

Một ví dụ cấu hình ánh xạ label Docker:

```text
DD_DOCKER_LABELS_AS_TAGS={"com.example.team":"team"}
```

Đây là minh họa giá trị cấu hình. Cách biểu diễn chuỗi JSON trong shell, Compose hoặc công cụ triển khai cần đúng cú pháp của nơi chứa nó.

### Điều kiện để enrichment hoạt động

- Agent hoặc thành phần liên quan có thể nhận diện container nguồn.
- Metadata cần thiết có thể được truy cập qua cơ chế được hỗ trợ.
- Label hoặc mapping đã được cấu hình đúng.
- Loại telemetry đang dùng có hỗ trợ cơ chế gắn ngữ cảnh tương ứng.

Không cấp quyền truy cập metadata rộng hơn cần thiết chỉ để mọi tag xuất hiện. Hãy dùng mô hình triển khai phù hợp và đánh giá phạm vi truy cập.

### Container labels không tự sửa môi trường của ứng dụng

Tracer Java bên trong container có thể cần `DD_ENV`, `DD_SERVICE`, `DD_VERSION` trong môi trường tiến trình hoặc cơ chế cấu hình tương ứng. Việc container có labels không có nghĩa mọi thư viện tự đọc labels đó.

Nếu dùng cơ chế tự động đưa cấu hình vào ứng dụng, cần xác nhận nó thực sự được bật và áp dụng cho workload. Với cấu hình tường minh, có thể cung cấp cùng giá trị cho labels và biến ứng dụng từ một nguồn triển khai chung.

## 6. Tag ở pod: labels phải nằm trên pod thực tế

Kubernetes labels có thể được khai báo ở đối tượng controller và ở pod template. Hai nơi không đồng nghĩa.

Nếu muốn pod được tạo ra mang một label, cần đặt label vào phần metadata của pod template theo cấu trúc workload. Chỉ gắn label ở metadata cấp ngoài của Deployment không tự làm label đó xuất hiện trên từng pod.

Fragment minh họa:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout-api
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: "2.4.0"
        team: commerce
    spec:
      containers:
        - name: api
          # image và các cấu hình khác được khai báo theo triển khai thực tế.
          env:
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
```

Fragment trên thể hiện cách lấy cùng giá trị label pod cho biến của container ứng dụng qua Downward API. Nó không phải manifest Deployment hoàn chỉnh.

### Nhãn tùy ý cần mapping phù hợp

Nếu muốn label `team` trở thành tag qua cơ chế ánh xạ pod labels, một ví dụ cấu hình Agent là:

```text
DD_KUBERNETES_POD_LABELS_AS_TAGS={"team":"team"}
```

Không ánh xạ toàn bộ nhãn tùy ý theo thói quen. Nhiều label phục vụ triển khai có giá trị thay đổi nhanh hoặc không hữu ích cho điều tra.

### Pod có nhiều container

Một pod có thể chứa ứng dụng và sidecar. Các container không nhất thiết cùng service hoặc version ứng dụng. Khi thiết kế tag, xác định thuộc tính nào chung cho pod và thuộc tính nào riêng cho container hoặc tiến trình.

Không lấy tên dịch vụ của ứng dụng chính rồi mặc nhiên gán cho mọi sidecar. Việc sử dụng cơ chế tag ở mức container cần theo cấu hình được hỗ trợ cho mô hình triển khai.

### Thay label không tự đổi mọi tiến trình đang chạy

Biến môi trường được cung cấp khi tiến trình được tạo không tự cập nhật chỉ vì metadata thay đổi. Nếu dùng label làm nguồn cho biến, cần hiểu quy trình rollout hoặc khởi tạo lại để phiên bản mới của ứng dụng nhận đúng cấu hình.

Sau triển khai, kiểm tra pod và tiến trình thực tế, không chỉ file manifest trong repository.

## 7. Tag ở integration: mô tả nguồn mà check đang đọc

Một Agent có thể chạy nhiều instance của cùng integration. Tag tại instance giúp phân biệt từng nguồn.

Ví dụ một phần cấu hình integration Redis:

```yaml
init_config: {}

instances:
  - host: cache-staging.internal
    port: 6379
    tags:
      - env:staging
      - component:cache
      - cache_role:session
```

Đây là đoạn minh họa tag; quyền, xác thực và các tùy chọn khác cần được cấu hình theo nguồn thực tế.

Các tag này mô tả dữ liệu mà instance check tạo theo khả năng của integration. Chúng không tự được chèn vào mọi request của ứng dụng sử dụng Redis.

### Nguồn được quan sát có thể ở máy khác

Agent có thể đọc một dịch vụ từ xa. Khi đó, host chạy Agent và hệ thống được quan sát là hai thực thể cần phân biệt.

Tag `host_owner:platform` của nơi chạy Agent không nhất thiết nói về nhóm quản lý Redis từ xa. Sử dụng tag của nguồn và quy ước ownership phù hợp để tránh nhầm lẫn.

### Phụ thuộc dùng chung không luôn thuộc một service duy nhất

Một cache có thể được nhiều ứng dụng sử dụng. Gắn duy nhất `service:checkout-api` vào mọi metric của cache có thể tạo cảm giác cache chỉ phục vụ checkout.

Có thể dùng các chiều mô tả nguồn như `component`, vai trò hoặc tên phụ thuộc ổn định theo quy ước. Nếu cần phân biệt tài nguyên theo ứng dụng, phải có dữ liệu và mô hình sử dụng đủ rõ; không tạo quan hệ chỉ bằng một tag tùy ý.

## 8. Tag ở ứng dụng: nơi xác định ngữ cảnh dịch vụ

Ứng dụng biết tên dịch vụ, môi trường, phiên bản và thao tác nghiệp vụ của nó. Đây thường là nguồn đáng tin cậy cho ngữ cảnh ở cấp dịch vụ khi được quản lý cùng quá trình triển khai.

Ví dụ biến cho tiến trình có instrumentation hỗ trợ:

```text
DD_ENV=staging
DD_SERVICE=checkout-api
DD_VERSION=2.4.0
```

Những giá trị này phải được cung cấp cho đúng tiến trình. Đặt biến ở Agent không tự làm một JVM khác nhận chúng; đặt ở một terminal cũng không tự sửa container đang chạy.

### Metrics ứng dụng

Với metrics gửi qua DogStatsD hoặc API được hỗ trợ, tag có thể đến từ client và cơ chế nhận diện nguồn. Enrichment từ container phụ thuộc cấu hình origin detection và khả năng xác định container theo mô hình sử dụng.

Không mặc định metric tùy chỉnh luôn có mọi label của pod. Gửi một metric thử có tên và tag dễ kiểm tra, rồi xem tập tag thực tế.

### Logs ứng dụng

Logs có thể có `service`, `env`, `version` trong payload, trong cấu hình nguồn hoặc được enrichment từ metadata. Cần biết pipeline xử lý thế nào và trường nào được dùng làm ngữ cảnh truy vấn.

Một trường JSON tên `service` và service hiển thị theo pipeline có thể cần được đối chiếu. Không chỉ nhìn bản ghi gốc rồi suy ra mọi phép tìm kiếm đã sử dụng đúng trường mong muốn.

### Traces ứng dụng

Tracer hoặc instrumentation cần nhận cấu hình dịch vụ và môi trường phù hợp. Có cùng `env`, `service`, `version` giúp đối chiếu tín hiệu nhưng chưa tự tạo liên kết giữa một log và một trace cụ thể.

Liên kết theo từng request thường còn cần trace context hoặc các ID tương thích và dữ liệu thực sự được thu thập. Tag dịch vụ giúp khoanh vùng; ID giúp nhận diện lần xử lý.

## 9. Không có một quy tắc kế thừa và ghi đè chung cho mọi tín hiệu

Một tag có thể được khai báo ở host, container, integration và ứng dụng. Cách kết hợp phụ thuộc pipeline, loại dữ liệu, cơ chế metadata và cấu hình.

Đừng giả định:

```text
Tag ứng dụng luôn ghi đè host.
Tag host luôn được cộng vào mọi trace.
Mọi key trùng nhau chỉ còn một giá trị.
```

Trong một số ngữ cảnh, nhiều giá trị cùng key có thể cùng tồn tại; trong ngữ cảnh khác, một nguồn có ưu tiên riêng. Các key quan trọng còn có ngữ nghĩa sản phẩm cụ thể.

### Xử lý xung đột bằng thiết kế trước

Giả sử host có `env:production` nhưng workload có `env:staging`. Trước khi hỏi giá trị nào thắng, cần hỏi vì sao host dùng chung lại được gắn môi trường của một workload.

Một cách sửa bền vững là đưa thuộc tính về đúng phạm vi và thống nhất nguồn. Nếu cần một key cho nhóm quản lý máy và một key cho nhóm quản lý dịch vụ, đặt tên rõ ràng thay vì trông chờ cơ chế ghi đè giải quyết khác biệt ý nghĩa.

Với `env`, `service`, `version`, quy trình triển khai nên phát ra các giá trị nhất quán từ một nguồn dữ liệu được quản lý.

## 10. Bản đồ tag cho một hệ thống mẫu

Giả sử một node dùng chung chạy hai ứng dụng và một integration đọc cache từ xa.

| Đối tượng | Tag mô tả đúng phạm vi | Nguồn đề xuất |
| --- | --- | --- |
| Node dùng chung | `host_owner:platform`, `host_role:worker` | Cấu hình hạ tầng |
| Pod checkout staging | `env:staging`, `service:checkout-api`, `version:2.4.0` | Metadata workload và cấu hình ứng dụng |
| Pod catalog production | `env:production`, `service:catalog-api`, `version:5.1.0` | Metadata workload và cấu hình ứng dụng |
| Cache staging từ xa | `env:staging`, `component:cache`, `cache_role:session` | Instance integration |
| Traces checkout | Bộ ngữ cảnh của checkout staging | Tracer trong tiến trình checkout |
| Logs checkout | Bộ ngữ cảnh phù hợp với nguồn checkout | Ứng dụng, cấu hình nguồn và pipeline |

Node không bị mô tả đơn giản là production hoặc staging cho mọi dữ liệu. Mỗi workload vẫn có môi trường riêng.

Bảng là thiết kế mong muốn. Cần kiểm chứng xem từng loại dữ liệu thực tế đã có các tag nào và cơ chế nào gắn chúng.

## 11. Cardinality: nhãn động cần được chọn lọc

Tên pod, container ID, UID và một số nhãn triển khai có thể thay đổi thường xuyên. Chúng hữu ích khi điều tra một thực thể cụ thể nhưng không phải mọi metric đều cần mọi chiều đó.

Với metric, số tổ hợp tag có thể làm tăng số chuỗi dữ liệu và mức sử dụng liên quan. Mức tác động phụ thuộc dữ liệu thực tế, cách thu thập và sản phẩm; không tính hóa đơn bằng cách nhân mọi label trên manifest.

Các câu hỏi trước khi ánh xạ label:

- Có cần lọc hoặc phân nhóm theo chiều này không?
- Giá trị có giới hạn và ổn định không?
- Tag sẽ được gắn lên những loại dữ liệu nào?
- Có đang thêm định danh từng request hoặc người dùng vào metrics không?
- Có một nơi phù hợp hơn để lưu chi tiết, như log hoặc trace không?

Một số metadata hạ tầng có cơ chế và mức cardinality riêng theo pipeline. Đừng suy ra rằng vì một tag xuất hiện trên dữ liệu container nên thêm cùng tag vào mọi custom metric sẽ không có chi phí.

Tag cũng không được chứa API key, token, mật khẩu hoặc dữ liệu cá nhân không cần thiết. Metadata có thể lan rộng qua dashboard, truy vấn và thông báo.

## 12. Quy trình kiểm tra tag đầu cuối

### Bước 1: chọn một nguồn cụ thể

Chọn một workload hoặc một instance integration, ghi thời gian và xác định dữ liệu mong đợi. Không dùng dữ liệu tổng hợp nhiều nguồn để kiểm tra một tag đang xung đột.

### Bước 2: kiểm tra metadata thực tế

Kiểm tra host, container hoặc pod đang chạy có label và cấu hình đúng không. Với workload Kubernetes, kiểm tra pod đã được tạo từ template nào và có nhận biến cần thiết không.

Không in toàn bộ môi trường có secret. Chỉ xem các trường không bí mật cần thiết.

### Bước 3: tạo hoặc chọn một ít dữ liệu mới

Sử dụng một request lab, một bản ghi hoặc một lần check phù hợp. Giữ đúng phạm vi và tránh tạo tải không cần thiết.

### Bước 4: xem từng tín hiệu

| Tín hiệu | Cần đối chiếu |
| --- | --- |
| Metrics hạ tầng | Host hoặc container đúng, tag hạ tầng đúng |
| Metrics ứng dụng | Tên metric, tag dịch vụ và metadata nguồn thực sự có |
| Logs | Service, môi trường, phiên bản và thuộc tính đã xử lý |
| Traces | Service, môi trường, phiên bản và các thuộc tính liên quan |
| Integration | Instance nguồn đúng và các tag của instance |

### Bước 5: ghi khoảng trống và sửa đúng nguồn

Nếu traces thiếu version, kiểm tra cấu hình tracer và tiến trình trước khi sửa tag host. Nếu metric integration bị gắn nhầm môi trường, kiểm tra instance và các nguồn tag liên quan.

Sau sửa, dùng dữ liệu mới để xác nhận. Dữ liệu lịch sử có thể vẫn mang tag cũ; đổi cấu hình không tự viết lại mọi dữ liệu đã gửi.

## 13. Bài tập thực hành tư duy

Một node có tag `env:production` và `team:platform`. Trên node có pod `checkout-api` staging. Deployment chỉ có label version ở metadata cấp ngoài; pod template thiếu version. Java tracer trong ứng dụng chưa được cấp `DD_ENV` hoặc `DD_VERSION`. Một integration Redis từ xa cũng đang chạy trên Agent đó.

Hãy lập phương án:

1. Tag nào đang mô tả quá rộng hoặc có ý nghĩa mơ hồ?
2. Cần đặt môi trường và version của checkout ở đâu?
3. Vì sao label ở Deployment chưa đủ để xác nhận pod có version?
4. Làm sao cung cấp cùng ngữ cảnh cho tracer mà không giả định nó tự đọc mọi label?
5. Tag nào phù hợp để phân biệt Redis từ xa với host chạy Agent?
6. Bạn sẽ kiểm tra những tín hiệu nào sau khi sửa?
7. Những tag động nào cần cân nhắc trước khi thêm vào custom metrics?

Bài làm đạt yêu cầu khi tách host dùng chung khỏi môi trường workload, thống nhất nguồn dữ liệu triển khai và kiểm chứng tag trên từng loại telemetry.

## 14. Tự kiểm tra

1. Đối tượng được tag và thành phần cung cấp tag khác nhau như thế nào?
2. Khi nào tag host có thể mô tả sai dữ liệu của ứng dụng?
3. Vì sao Docker label hoặc Kubernetes label không mặc nhiên là tag trên mọi metric, log và span?
4. Nhãn ở controller khác nhãn trên pod template ra sao?
5. Vì sao pod nhiều container cần xem xét service và version riêng?
6. Tag của instance integration mô tả nguồn nào và không tự gắn vào dữ liệu nào?
7. Vì sao cần xác nhận cơ chế kết hợp tag thay vì giả định một thứ tự ghi đè chung?
8. Dữ liệu lịch sử có tự đổi tag khi cấu hình mới được triển khai không?
9. Những câu hỏi nào giúp kiểm soát cardinality khi ánh xạ labels thành tags?

Hãy trả lời bằng một nguồn dữ liệu cụ thể và đường đi của tag. Thiết kế đúng phạm vi giúp Datadog kết nối tín hiệu đáng tin cậy hơn và giúp người vận hành hiểu chính xác mỗi nhóm dữ liệu đang đại diện cho điều gì.
