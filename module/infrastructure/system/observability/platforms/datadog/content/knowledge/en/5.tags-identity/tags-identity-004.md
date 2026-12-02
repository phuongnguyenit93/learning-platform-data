# Ánh xạ Kubernetes labels và Docker labels sang tags

Kubernetes và Docker đã có metadata để nhận diện ứng dụng, nhóm phụ trách và phiên bản triển khai. Nếu phải khai báo lại mọi thông tin này ở từng nguồn metrics, logs và traces, cấu hình dễ lệch nhau. Ánh xạ labels sang tags giúp tái sử dụng metadata của nền tảng làm ngữ cảnh quan sát trong Datadog.

Tuy nhiên, một label có trên Deployment không nhất thiết đã có trên Pod, và một tag xuất hiện trên dữ liệu container không tự bảo đảm thư viện tracing đã dùng cùng tên service. Muốn ánh xạ đúng, cần hiểu label nằm ở đâu, Agent lấy metadata thế nào và tín hiệu nào có thể gắn với workload đó.

Bài học sử dụng môi trường `lab`, service `learning-checkout-api` và một nhãn nhóm phụ trách. Những đoạn cấu hình có placeholder phải được thay bằng thông số thực tế trước khi triển khai.

## 1. Ba lớp thông tin cần phân biệt

```mermaid
flowchart LR
    L[Labels trên tài nguyên] --> A[Agent đọc metadata và áp dụng mapping]
    A --> T[Tags trên dữ liệu có liên hệ với tài nguyên]
    E[Cấu hình instrumentation trong ứng dụng] --> R[Ngữ cảnh của logs và traces]
    T --> Q[Lọc, phân nhóm và tương quan trong Datadog]
    R --> Q
```

### 1.1. Label của nền tảng

Label là một cặp khóa–giá trị gắn lên đối tượng của Kubernetes hoặc Docker. Ví dụ:

```text
Kubernetes:
  app.kubernetes.io/name=learning-checkout-api
  example.com/team=learning

Docker:
  com.example.team=learning
```

Label có thể phục vụ chọn tài nguyên, tổ chức triển khai hoặc làm metadata. Ý nghĩa cụ thể do nền tảng và quy ước của tổ chức quyết định.

### 1.2. Tag trong Datadog

Tag là ngữ cảnh dùng để lọc và phân nhóm dữ liệu, ví dụ:

```text
service:learning-checkout-api
env:lab
team:learning
```

Label và tag có thể biểu diễn cùng một thông tin nhưng không cần có cùng tên khóa. Mapping định nghĩa khóa nguồn nào trở thành khóa tag nào.

### 1.3. Ngữ cảnh của instrumentation

Thư viện tracing hoặc logging chạy trong ứng dụng có thể cần cấu hình service, môi trường và phiên bản riêng. Agent đọc metadata container không có nghĩa mọi thư viện trong tiến trình đã nhận các giá trị đó.

Thiết kế tốt có một nguồn cấu hình chuẩn rồi truyền ngữ cảnh đến cả labels và instrumentation theo phương thức được hỗ trợ. Kiểm chứng trên dữ liệu cuối cùng để phát hiện khác biệt.

## 2. Labels chuẩn cho service, env và version

Datadog dùng cách gắn tag thống nhất với ba chiều `service`, `env` và `version`. Trong các triển khai được hỗ trợ, có những quy ước label phục vụ ngữ cảnh này.

| Ngữ cảnh | Kubernetes label | Docker label |
| --- | --- | --- |
| Môi trường | `tags.datadoghq.com/env` | `com.datadoghq.tags.env` |
| Service | `tags.datadoghq.com/service` | `com.datadoghq.tags.service` |
| Phiên bản | `tags.datadoghq.com/version` | `com.datadoghq.tags.version` |

Đây là các khóa có mục đích cụ thể. Một label tùy chỉnh như `my-service=checkout` không tự được hiểu là `service:checkout` chỉ vì tên có chứa từ service.

Các labels chuẩn giúp Agent gắn ngữ cảnh cho dữ liệu liên quan đến tài nguyên theo khả năng tích hợp. Với traces, logs do thư viện phát hoặc đường thu thập khác, cần xác nhận cách truyền ngữ cảnh của từng tuyến.

### 2.1. Giữ giá trị ổn định và có nghĩa

Ví dụ:

```text
env = lab
service = learning-checkout-api
version = lab-v1
```

`service` nhận diện ứng dụng logic; `env` phân biệt mục đích chạy; `version` nhận diện bản triển khai. Không dùng Pod UID hoặc container ID làm tên service.

Một service có thể chạy trên nhiều Pod hoặc container được thay thế liên tục. Danh tính logic ổn định giúp quan sát xuyên qua vòng đời tài nguyên.

### 2.2. Labels chuẩn và nhãn ứng dụng có thể cùng tồn tại

`app.kubernetes.io/name` là một nhãn mô tả ứng dụng trong quy ước Kubernetes. Nó có thể trùng giá trị service, nhưng không nên giả định hai khái niệm luôn tương đương.

Một ứng dụng có thể có nhiều thành phần với các service khác nhau. Cần chọn giá trị `service` theo ranh giới instrumentation và trách nhiệm vận hành, rồi đặt mapping có chủ đích.

## 3. Kubernetes: đặt labels ở đúng đối tượng

### 3.1. Deployment metadata và Pod template khác nhau

Với Deployment, labels trong `metadata.labels` gắn lên đối tượng Deployment. Labels trong `spec.template.metadata.labels` gắn lên các Pod được tạo từ template.

```text
Deployment
├─ metadata.labels                  → labels của Deployment
└─ spec.template.metadata.labels    → labels của Pod được tạo
```

Nếu mục tiêu là làm giàu dữ liệu của Pod/container, chỉ gắn label ở cấp Deployment có thể chưa cung cấp ngữ cảnh mong muốn cho Pod.

### 3.2. Ví dụ manifest có labels chuẩn

Ví dụ sau minh họa cấu trúc, dùng image placeholder:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-checkout-api
  labels:
    app.kubernetes.io/name: learning-checkout-api
    tags.datadoghq.com/env: lab
    tags.datadoghq.com/service: learning-checkout-api
    tags.datadoghq.com/version: lab-v1
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: learning-checkout-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: learning-checkout-api
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: learning-checkout-api
        tags.datadoghq.com/version: lab-v1
        example.com/team: learning
    spec:
      containers:
        - name: app
          image: "<APP_IMAGE_DA_CHON>"
```

Không triển khai nguyên placeholder. Phần selector trong ví dụ dùng danh tính ứng dụng ổn định, không đưa version thay đổi mỗi đợt vào selector chỉ để phục vụ tagging.

Khi sửa labels trong Pod template, việc áp dụng thường liên quan đến vòng đời rollout của workload. Cần kiểm tra các Pod thực tế đã được tạo hoặc cập nhật theo thay đổi, không chỉ manifest nguồn.

### 3.3. Đưa cùng ngữ cảnh vào ứng dụng bằng Downward API

Nếu instrumentation hỗ trợ các biến môi trường Datadog tương ứng, có thể lấy giá trị từ labels của Pod:

```yaml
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

Phần `env` này nằm trong cấu hình container tương ứng. Nó giúp giảm việc nhập lại giá trị ở hai nơi, nhưng ứng dụng vẫn cần thư viện và cách khởi tạo instrumentation phù hợp. Các biến không tự tạo ra tracing khi chưa có tracer hoạt động.

Biến môi trường được cấp cho tiến trình theo vòng đời khởi chạy container. Không mặc định rằng thay label sau đó sẽ tự thay giá trị biến môi trường trong tiến trình đang chạy.

### 3.4. Pod nhiều container cần phân biệt service

Một Pod có thể gồm ứng dụng và sidecar, hoặc nhiều thành phần có vai trò khác nhau. Không gán mọi container thành cùng một service chỉ để chúng xuất hiện cùng tên nếu điều đó làm sai danh tính.

Datadog có những cơ chế gắn ngữ cảnh ở mức container trong các triển khai được hỗ trợ. Cần chọn cơ chế phù hợp và kiểm chứng từng container, thay vì coi labels ở cấp Pod là câu trả lời cho mọi trường hợp.

Nếu ứng dụng và sidecar cùng nằm trong Pod, thông tin chung như `env` hoặc nhóm sở hữu có thể hợp lý ở cấp Pod; service cụ thể cần phản ánh ranh giới thực tế của từng nguồn dữ liệu.

## 4. Ánh xạ Kubernetes labels tùy chỉnh sang tags

Giả sử Pod có label:

```yaml
example.com/team: learning
```

Với Agent hỗ trợ tùy chọn tương ứng, một phần `datadog.yaml` có thể khai báo:

```yaml
kubernetes_pod_labels_as_tags:
  "example.com/team": "team"
  "app.kubernetes.io/name": "kube_application"
```

Ý nghĩa:

```text
Label example.com/team=learning
  → tag team:learning

Label app.kubernetes.io/name=learning-checkout-api
  → tag kube_application:learning-checkout-api
```

Trong mapping, giá trị bên phải là tên khóa tag đích, không phải một giá trị cố định cho mọi Pod. Giá trị label thực tế được lấy làm phần value của tag theo cơ chế được hỗ trợ.

### 4.1. Dạng biến môi trường

Trong một cách triển khai Agent bằng biến môi trường, cấu hình có thể được biểu diễn bằng JSON:

```yaml
env:
  - name: DD_KUBERNETES_POD_LABELS_AS_TAGS
    value: '{"example.com/team":"team","app.kubernetes.io/name":"kube_application"}'
```

Đây là biến của Agent, không phải biến để ứng dụng tự biến label thành tag. Cách đặt nó phụ thuộc chart, manifest, operator hoặc công cụ quản lý Agent đang dùng.

Cần giữ JSON hợp lệ bên trong YAML. Dấu nháy và thụt lề phải đúng ở cả hai lớp.

### 4.2. Chọn một nguồn cấu hình chuẩn

Nếu dùng Helm hoặc công cụ quản lý Agent, hãy khai báo mapping qua giá trị và cơ chế mà công cụ đó hỗ trợ. Tránh sửa trực tiếp cấu hình sinh ra trong một Pod rồi để lần reconcile sau ghi đè.

Không đặt cùng mapping ở nhiều lớp với các giá trị mâu thuẫn. Sau áp dụng, kiểm tra cấu hình hiệu lực và dữ liệu mới.

### 4.3. Pod labels khác node và namespace labels

Label trên node hoặc namespace không tự trở thành Pod label. Nếu muốn khai thác metadata của những phạm vi đó, cần cơ chế thu thập và mapping tương ứng được triển khai hỗ trợ.

Ví dụ, nhóm quản lý node có thể khác nhóm sở hữu ứng dụng. Ánh xạ cả hai thành `team` mà không định nghĩa nguồn chuẩn có thể tạo giá trị mâu thuẫn. Có thể dùng các khóa đích khác nhau khi hai thông tin thực sự có ý nghĩa riêng.

## 5. Docker: gắn labels lên đúng container

### 5.1. Ví dụ với Compose

Một service ứng dụng có thể khai báo:

```yaml
services:
  checkout-api:
    image: "<APP_IMAGE_DA_CHON>"
    labels:
      com.datadoghq.tags.env: lab
      com.datadoghq.tags.service: learning-checkout-api
      com.datadoghq.tags.version: lab-v1
      com.example.team: learning
    environment:
      DD_ENV: lab
      DD_SERVICE: learning-checkout-api
      DD_VERSION: lab-v1
```

Image là placeholder cần thay. Ví dụ chỉ mô tả container ứng dụng; cấu hình Agent, kết nối mạng và nguồn thu logs phải được chuẩn bị theo môi trường.

Labels cung cấp metadata container. Các biến môi trường cấp ngữ cảnh cho instrumentation hỗ trợ chúng trong ứng dụng. Việc lặp cùng giá trị cần được quản lý từ nguồn chuẩn của quy trình triển khai để tránh lệch.

### 5.2. Phạm vi labels trong công cụ triển khai

Công cụ điều phối có thể có labels ở cấp container, service hoặc tài nguyên triển khai khác. Không mặc định mọi mục tên `labels` đều xuất hiện ở container mà Agent đang đọc.

Sau khi tạo container, kiểm tra metadata thực tế của container đó. Nếu label chỉ có ở một đối tượng điều phối nhưng không có trên tài nguyên nguồn mà Agent liên kết, mapping có thể không cho kết quả mong muốn.

### 5.3. Labels thay đổi qua vòng đời triển khai

Sửa file Compose hoặc template không tự thay metadata của mọi container đang chạy. Cần áp dụng thay đổi theo cách công cụ hỗ trợ và xác nhận container mới hoặc đã được cập nhật thực sự có labels.

Khi rollout còn chồng lấn hai phiên bản, dữ liệu có cả `version:lab-v1` và `version:lab-v2` có thể là trạng thái bình thường. Cần đối chiếu danh sách container thực tế trước khi coi đó là xung đột.

## 6. Ánh xạ Docker labels tùy chỉnh

Với label nguồn:

```text
com.example.team=learning
```

Cấu hình Agent có thể dùng:

```yaml
docker_labels_as_tags:
  "com.example.team": "team"
```

Dạng biến môi trường tương ứng trong cách triển khai hỗ trợ:

```yaml
environment:
  DD_DOCKER_LABELS_AS_TAGS: '{"com.example.team":"team"}'
```

Phần này thuộc Agent. Gắn biến chỉ trên container ứng dụng không làm Agent tự nhận cấu hình mapping đó.

Cần xác nhận Agent có thể đọc metadata Docker theo cách cài đặt. Khả năng truy cập runtime và metadata có yêu cầu quyền riêng; sử dụng cấu hình được thiết kế cho môi trường, không mở quyền rộng ngoài nhu cầu chỉ để thử mapping.

### 6.1. Kết quả mong đợi

Với tuyến dữ liệu liên kết đúng container, kỳ vọng thấy:

```text
service:learning-checkout-api
env:lab
version:lab-v1
team:learning
```

Những tag nào xuất hiện trên loại tín hiệu nào còn phụ thuộc nguồn, khả năng làm giàu metadata và cấu hình. Cần kiểm chứng bằng một metric, một nguồn log hoặc một span cụ thể; không kết luận từ một trang metadata chung.

### 6.2. Không dùng mapping tùy chỉnh để tạo xung đột

Nếu labels chuẩn đã xác định service, không nên đồng thời ánh xạ một label khác có giá trị khác vào cùng khóa `service` mà không có quy tắc rõ.

Ví dụ, label chuẩn nói `learning-checkout-api`, nhưng mapping từ `app` lại tạo `checkout`. Người điều tra có thể thấy dữ liệu bị chia nhóm hoặc ngữ cảnh mâu thuẫn.

Giữ một nguồn chuẩn cho mỗi danh tính quan trọng. Chỉ tạo nhiều khóa đích khi chúng có ý nghĩa khác nhau thực sự.

## 7. Vì sao mapping chưa bảo đảm mọi tín hiệu đều có tag?

### 7.1. Agent phải liên hệ dữ liệu với tài nguyên

Một metric container có thể gắn được với container nguồn. Một file log hoặc gói DogStatsD gửi từ một địa chỉ khác có thể không có đủ thông tin để Agent nhận diện cùng container, tùy tuyến thu thập và cấu hình.

Đặc biệt, gói UDP chỉ chứa tên metric và giá trị không tự mang đầy đủ metadata Kubernetes. Khả năng origin detection hoặc cách cung cấp ngữ cảnh cần được thiết lập phù hợp nếu muốn làm giàu theo workload.

Mapping định nghĩa cách lấy label khi metadata nguồn đã được xác định; nó không tự giải quyết mọi vấn đề nhận diện nguồn.

### 7.2. Traces còn phụ thuộc tracer

Thư viện tracing thường cần service/env/version theo phương thức nó hỗ trợ. Labels ở nền tảng và biến môi trường trong ứng dụng cần thống nhất.

Nếu tracer gửi `service:checkout` còn Agent metadata nói `learning-checkout-api`, chỉ thêm mapping labels có thể chưa sửa đúng tên service trong spans. Cần kiểm tra nguồn cấu hình tracer.

### 7.3. Logs có thể có nhiều lớp gán ngữ cảnh

Logs có thể được gắn service từ cấu hình thu thập, metadata container hoặc nội dung log và pipeline. Những nguồn này cần được thiết kế nhất quán.

Một trường JSON `service` không tự chứng minh nguồn log đã dùng đúng service cuối cùng. Mở log nhận được trong Datadog để kiểm tra các trường và ngữ cảnh thực tế.

### 7.4. Phạm vi metadata và cardinality có thể khác nhau

Những tag được thêm vào một loại dữ liệu có thể chịu cấu hình về phạm vi metadata hoặc cardinality. Không suy ra rằng thấy tag ở container view thì mọi custom metric hoặc span đều phải có cùng tập tag.

Khi thiếu một tag, kiểm tra cả mapping, quan hệ nguồn, cấu hình làm giàu và khả năng sản phẩm thay vì chỉ thêm lại label ở nhiều nơi.

## 8. Quy trình kiểm chứng từ label đến tag

### Bước 1: kiểm tra tài nguyên thực tế

Xác định Pod hoặc container đang chạy và đọc labels của nó bằng công cụ nền tảng được phép. Ghi lại tài nguyên, thời điểm cùng giá trị env/service/version/team.

Với Kubernetes, kiểm tra Pod sau rollout, không chỉ Deployment nguồn. Với Docker, kiểm tra container thực tế, không chỉ file Compose.

### Bước 2: kiểm tra cấu hình Agent

Xác nhận mapping nằm trên Agent hoặc thành phần được chỉ định, tại nguồn cấu hình đang được dùng. Kiểm tra việc triển khai đã áp dụng và Agent có đọc metadata tương ứng.

Nếu dùng biến môi trường, kiểm tra môi trường của workload Agent. Biến trong terminal hoặc container ứng dụng không tự trở thành cấu hình của Agent.

### Bước 3: tạo dữ liệu mới có thể nhận diện

Tạo một request hoặc bản ghi tổng hợp sau khi cấu hình đã có hiệu lực. Ghi thời gian bắt đầu/kết thúc và phiên bản workload.

Dữ liệu lịch sử có thể còn dùng tag cũ. Một mapping mới không nên được mặc định là sẽ viết lại toàn bộ dữ liệu đã lưu.

### Bước 4: truy vấn đúng loại tín hiệu

Ví dụ với một gauge ứng dụng đã phát và được gắn ngữ cảnh phù hợp:

```text
avg:learning.lab.queue_depth{env:lab,service:learning-checkout-api} by {team}
```

Tên metric là ví dụ; chỉ dùng khi nguồn thực sự phát metric đó và dữ liệu có các tag tương ứng.

Với logs, bộ lọc khởi đầu có thể là:

```text
service:learning-checkout-api env:lab team:learning
```

Cú pháp trên giả định các giá trị đã là tag/trường được nhận diện theo cách truy vấn hỗ trợ. Nếu thông tin là một thuộc tính tùy chỉnh thay vì tag, dùng cú pháp phù hợp với loại trường đó.

### Bước 5: đối chiếu từng tín hiệu

| Tín hiệu | Có service/env/version đúng? | Có tag team? | Có nhận diện đúng nguồn? |
| --- | --- | --- | --- |
| Metric được chọn | Ghi kết quả thực tế | Ghi kết quả thực tế | Host/container hoặc ngữ cảnh có sẵn |
| Log ứng dụng | Ghi kết quả thực tế | Ghi kết quả thực tế | Nguồn container/file tương ứng |
| Span nếu có APM | Ghi kết quả thực tế | Ghi kết quả thực tế | Service và thao tác được instrument |

Nếu không có một tín hiệu trong lab, ghi chưa cấu hình hoặc chưa xác nhận. Không dùng kết quả tốt của tuyến khác để điền thay.

## 9. Chọn labels để ánh xạ có chủ đích

Ánh xạ mọi label có thể làm dữ liệu nhiều nhóm hơn cần thiết. Một số labels như tên nhóm hoặc tier có tập giá trị nhỏ; những giá trị theo từng Pod, lần build hoặc tác vụ có thể thay đổi rất nhanh.

| Label/metadata | Lợi ích có thể có | Điều cần cân nhắc |
| --- | --- | --- |
| Nhóm phụ trách | Tìm người xử lý, nhóm dữ liệu | Định nghĩa rõ chủ sở hữu nào |
| Môi trường | Tách lab/test/prod | Một tập giá trị chuẩn và nguồn đáng tin cậy |
| Phiên bản ứng dụng | So sánh phát hành | Không gắn một version cho dữ liệu không thuộc ứng dụng đó |
| Tên ứng dụng/tier ổn định | Phân nhóm kiến trúc | Tránh trùng hoặc mâu thuẫn với service |
| Mã lần chạy, Pod UID, hash thay đổi liên tục | Điều tra tài nguyên cụ thể | Không cần đưa vào mọi metric; xem khả năng metadata và cardinality |
| Nội dung nhạy cảm hoặc bí mật | Hiếm khi cần cho phân nhóm | Không đặt trong labels/tags chỉ để tiện truy vấn |

Số chuỗi metric phụ thuộc các tổ hợp tag và nguồn thực sự xuất hiện. Thêm một chiều có nhiều giá trị có thể làm tăng cardinality, chi phí và độ phức tạp truy vấn. Cần theo dõi dữ liệu thực tế sau thay đổi mapping.

Labels cũng có thể tham gia cấu hình vận hành hoặc chính sách khác. Không sửa hoặc xóa label của nền tảng chỉ để đổi một tên tag nếu chưa hiểu tác động lên selector và các thành phần phụ thuộc. Có thể đổi khóa tag đích bằng mapping khi đó là nhu cầu phù hợp.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Deployment có label nhưng metric Pod không có | Label chưa nằm trong Pod template hoặc Pod chưa theo bản mới | Kiểm tra labels trên Pod thực tế và rollout |
| Mapping đã viết nhưng không có tag | Đặt cấu hình nhầm ở ứng dụng hoặc nguồn Agent chưa cập nhật | Xác nhận cấu hình hiệu lực của Agent |
| Tag xuất hiện ở container nhưng không ở custom metric | Metric chưa liên hệ được với container nguồn | Kiểm tra origin detection và tuyến gửi |
| Logs có tên service khác APM | Cấu hình collector/pipeline khác tracer | Thống nhất nguồn danh tính và kiểm tra từng tuyến |
| Có nhiều giá trị env mâu thuẫn | Nhiều lớp cấp tag khác nhau | Tìm nguồn chuẩn và loại xung đột |
| Version cũ và mới cùng hiện | Có thể còn tài nguyên cũ hoặc dữ liệu lịch sử | Kiểm tra mốc thời gian và danh sách workload |
| Node team bị dùng thành app team | Mapping nhầm phạm vi metadata | Định nghĩa khóa đích và nguồn theo ý nghĩa |
| Sửa label nhưng biến môi trường ứng dụng chưa đổi | Tiến trình chưa được tạo với cấu hình mới | Áp dụng theo vòng đời triển khai phù hợp |
| Khối lượng nhóm tăng mạnh | Mapping labels quá chi tiết hoặc toàn bộ không chọn lọc | Giữ các chiều cần thiết, theo dõi cardinality |
| Cấu hình mất sau lần triển khai | Sửa ngoài nguồn quản lý chuẩn | Cập nhật chart/manifest/repository hoặc công cụ quản lý tương ứng |

## 11. Quản lý mapping như một hợp đồng dùng chung

Khi nhiều nhóm cùng dùng labels, nên có bảng ngắn mô tả:

```text
Nguồn: Pod label example.com/team
Tag đích: team
Ý nghĩa: nhóm chịu trách nhiệm cho workload
Giá trị: theo danh mục nhóm của tổ chức
Nguồn cấp: template triển khai ứng dụng
Người quản lý mapping Agent: nhóm nền tảng
Cách kiểm chứng: dữ liệu mới của service sau triển khai
```

Bảng này giúp ngăn việc cùng một tag được dùng cho những nghĩa khác nhau. Nó cũng làm rõ ai sửa label nguồn và ai sửa cấu hình Agent.

Khi đổi mapping hoặc tên service, kiểm tra dashboard, monitor, định tuyến thông báo và những chính sách dựa vào tag đó. Bộ lọc hiển thị không tự là ranh giới quyền; nếu tag tham gia một cơ chế truy cập được hỗ trợ, thay đổi phải được đánh giá cùng cơ chế thực thi đó.

Có thể triển khai mapping mới ở một phạm vi nhỏ, xác nhận dữ liệu và đối tượng phụ thuộc rồi mở rộng. Nếu cần giữ cả khóa cũ và mới trong giai đoạn chuyển đổi, đặt thời hạn và kế hoạch loại bỏ rõ ràng để tránh duy trì hai chuẩn mãi.

## 12. Bài thực hành ánh xạ labels

Chọn Docker hoặc Kubernetes trong môi trường được phép:

1. Đặt labels chuẩn cho `env`, `service`, `version` lên đúng tài nguyên workload.
2. Thêm một label tùy chỉnh cho nhóm phụ trách.
3. Khai báo mapping label đó thành tag `team` tại nguồn cấu hình Agent.
4. Nếu có instrumentation, đưa cùng danh tính vào ứng dụng bằng cơ chế được hỗ trợ.
5. Áp dụng thay đổi và kiểm tra Pod/container thực tế.
6. Tạo dữ liệu tổng hợp mới, ghi lại mốc thời gian.
7. Tìm một metric hoặc log có tag dự kiến, kiểm tra nhận diện nguồn.
8. Nếu có APM, đối chiếu service/env/version của span với labels và cấu hình tracer.
9. Giải thích một tình huống thiếu tag có nguyên nhân từ quan hệ nguồn, không phải từ mapping.
10. Đánh giá label nào có cardinality cao và không cần ánh xạ sang mọi metric.

Kết quả cần có label nguồn, cấu hình mapping, tài nguyên đang chạy và dữ liệu mới thể hiện tag đích. Khi truy được cả bốn phần, người học đã chứng minh được ngữ cảnh nền tảng đi vào Datadog theo cách có thể giải thích và duy trì khi workload được thay thế hoặc mở rộng.