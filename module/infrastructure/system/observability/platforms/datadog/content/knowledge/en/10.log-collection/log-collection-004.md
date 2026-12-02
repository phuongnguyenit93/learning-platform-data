# Thu thập stdout, stderr và log từ container

Trong môi trường container, ứng dụng thường ghi logs ra stdout và stderr thay vì quản lý file riêng. Container runtime nhận các luồng này, xử lý theo logging driver hoặc cơ chế của nền tảng, rồi thành phần thu thập đọc và gửi đến Datadog.

Cách làm này giúp log đi cùng vòng đời workload và có thể được bổ sung metadata container. Tuy nhiên, in một dòng ra stdout chưa có nghĩa dòng đó đã được lưu bền vững hoặc chuyển đến Datadog. Cần hiểu runtime lưu gì, Agent đọc ở đâu và dữ liệu còn tồn tại bao lâu khi container thay thế.

Bài học trình bày đường đi, cấu hình nguồn và cách kiểm chứng với Docker/Kubernetes trong môi trường được phép. Các snippet chỉ minh họa phần liên quan, không phải bộ cài Agent đầy đủ cho mọi nền tảng.

## 1. Stdout và stderr là gì trong container?

Mỗi tiến trình có các luồng chuẩn. Hai luồng đầu ra quan trọng là:

| Luồng | Vai trò thông thường | Điều cần nhớ |
| --- | --- | --- |
| Stdout | Đầu ra chính, thường dùng cho logs hoạt động | Không tự bảo đảm mọi dòng có mức INFO |
| Stderr | Đầu ra lỗi/chẩn đoán | Không tự bảo đảm mọi dòng là lỗi ứng dụng cần cảnh báo |

Một thư viện có thể đưa mọi logs ra stderr, còn một ứng dụng có thể in thông báo lỗi ra stdout. Phân loại mức độ cần dựa trên hợp đồng logging và cách pipeline nhận diện trường mức độ.

Ví dụ Node.js phát dữ liệu tổng hợp:

```javascript
console.log(JSON.stringify({
  timestamp: new Date().toISOString(),
  level: 'INFO',
  event_name: 'container_log_test',
  sequence: 1,
  message: 'Synthetic stdout record'
}));

console.error(JSON.stringify({
  timestamp: new Date().toISOString(),
  level: 'ERROR',
  event_name: 'container_log_test',
  sequence: 2,
  message: 'Synthetic stderr record'
}));
```

Hai bản ghi có mức độ được khai báo rõ. Pipeline vẫn cần parse và nhận diện các trường theo cấu hình. Không phát dữ liệu thật của khách hàng hoặc khóa ứng dụng để thử đường logs.

## 2. Đường đi từ ứng dụng đến Datadog

```mermaid
flowchart LR
    A[Ứng dụng trong container] --> O[Stdout]
    A --> E[Stderr]
    O --> R[Container runtime và cơ chế logs]
    E --> R
    R --> C[Agent hoặc bộ thu container logs]
    C --> M[Bổ sung metadata và xử lý nguồn]
    M --> D[Datadog]
```

Có thể có thêm lớp chuyển tiếp của nền tảng. Để chẩn đoán, vẽ đúng đường thực tế thay vì giả định mọi container đều dùng cùng file hoặc logging driver.

### 2.1. Runtime có thể thêm lớp bao bản ghi

Dữ liệu runtime có thể chứa timestamp, tên stream và phần nội dung ứng dụng. Định dạng khác nhau theo Docker logging driver hoặc chuẩn runtime được dùng trong Kubernetes.

Một collector hiểu định dạng container có thể xử lý lớp bao trước khi phân tích nội dung. Nếu tự tail một file runtime như văn bản thông thường, có thể giữ nhầm JSON lớp ngoài hoặc tách dòng sai.

### 2.2. File bên trong container là một tuyến khác

Nếu ứng dụng chỉ ghi `/app/logs/app.log` mà không đưa nội dung ra stdout/stderr, collector container stdout không tự đọc file đó.

Muốn thu file, cần một thiết kế riêng: Agent đọc được nguồn qua cách được hỗ trợ, volume phù hợp, sidecar hoặc cơ chế khác. Tránh bật thêm nhiều cách thu cùng nội dung mà không biết chúng chồng nhau.

## 3. Chọn phạm vi thu trước khi bật rộng

Có hai ý định chính:

- Thu các container phù hợp theo một phạm vi rộng đã được quản lý.
- Chỉ thu những nguồn được chọn bằng cấu hình hoặc Autodiscovery.

Bắt đầu với một service lab giúp xác nhận metadata, parsing và khối lượng trước khi mở rộng. Thu mọi container có thể đưa vào cả logs hệ thống, công việc thử và nguồn rất nhiều dữ liệu.

Phạm vi cần gắn với nhu cầu vận hành. Không loại logs hệ thống cần thiết chỉ để bảng sử dụng giảm, cũng không giữ mọi nguồn mãi mà không có chủ sở hữu.

## 4. Thu container logs với Datadog Agent

Agent cần được triển khai theo phương thức hỗ trợ cho Docker, Kubernetes hoặc nền tảng cụ thể. Cấu hình logs, quyền đọc nguồn và quyền lấy metadata là các phần riêng cần xác nhận.

Một phần cấu hình chung có thể là:

```yaml
logs_enabled: true

logs_config:
  container_collect_all: true
```

Đoạn này minh họa bật logs và ý định thu container rộng theo khả năng Agent tương ứng. Nó chưa cấp quyền đọc runtime, chưa cài Agent và chưa xác định mọi ngoại lệ nguồn.

Trong cách triển khai Agent bằng biến môi trường hỗ trợ các tùy chọn này, có thể có:

```yaml
environment:
  DD_LOGS_ENABLED: "true"
  DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "true"
```

Đây là cấu hình cho Agent, không phải chỉ đặt vào container ứng dụng là nguồn tự được thu.

### 4.1. Agent phải nhìn thấy đúng nguồn runtime

Tùy nền tảng, Agent có thể cần truy cập file logs, metadata hoặc giao diện runtime theo cách cài đặt. Dùng cấu hình triển khai được hỗ trợ và cấp đúng quyền cho mục tiêu.

Một Agent container đang chạy không chứng minh nó nhìn thấy dữ liệu của container khác. Một đường metrics khỏe cũng không chứng minh logs đã có nguồn và quyền đọc.

### 4.2. Giữ cấu hình ở nguồn quản lý chuẩn

Nếu dùng Compose, chart, operator hoặc manifest được công cụ khác quản lý, sửa tại nguồn đó. Thay đổi trực tiếp trong một Agent Pod/container có thể mất khi tài nguyên được tạo lại.

Sau áp dụng, kiểm tra cấu hình và workload Agent thực tế. Không chỉ xem bản YAML trong repository.

## 5. Docker: chọn nguồn và đặt metadata

### 5.1. Kiểm tra dữ liệu tại runtime

Với một container được phép quan sát:

```bash
docker logs --since 5m --tail 50 <APP_CONTAINER>
```

Thay `<APP_CONTAINER>` bằng tên hoặc ID thực tế. Khả năng đọc lại phụ thuộc logging driver, cấu hình và dữ liệu còn được giữ.

Nếu chưa thấy logs ở đây, cần kiểm tra ứng dụng đang ghi ra đâu và runtime có nhận không. Không bắt đầu bằng việc đổi pipeline Datadog khi nguồn chưa có dữ liệu như kỳ vọng.

### 5.2. Dùng labels cho Autodiscovery logs

Một đoạn Compose minh họa:

```yaml
services:
  checkout-api:
    image: "<APP_IMAGE_DA_CHON>"
    labels:
      com.datadoghq.tags.env: lab
      com.datadoghq.tags.service: learning-checkout-api
      com.datadoghq.tags.version: lab-v1
      com.datadoghq.ad.logs: '[{"source":"nodejs","service":"learning-checkout-api"}]'
```

Image là placeholder. Agent vẫn cần được triển khai với khả năng đọc labels và logs theo cách hỗ trợ.

Labels chuẩn cung cấp danh tính môi trường/service/version. Label Autodiscovery logs mô tả nguồn và service theo cấu hình tương ứng.

### 5.3. Xác nhận label ở container thực

Một công cụ điều phối có thể có labels ở nhiều cấp đối tượng. Điều cần kiểm tra là container Agent liên hệ được có metadata như mong muốn.

Sửa file Compose chưa chắc đã cập nhật mọi container đang chạy. Áp dụng thay đổi theo vòng đời triển khai, rồi kiểm tra tài nguyên thực tế và dữ liệu mới.

### 5.4. Logging driver quyết định khả năng đọc

Các logging driver có cách lưu/chuyển khác nhau. Không giả định mọi driver đều tạo cùng một file cục bộ hoặc cho phép collector dùng cùng phương thức.

Khi chọn driver hoặc đổi tuyến chuyển tiếp, kiểm tra tương thích với cách thu Datadog đang dùng. Nếu logs đã được gửi qua một driver/forwarder khác, bật thêm Agent đọc cùng nội dung có thể tạo bản ghi lặp.

## 6. Kubernetes: đọc đúng Pod và container

Trong Kubernetes, stdout/stderr được container runtime trên node xử lý. Kubelet và các thành phần liên quan cung cấp cơ chế truy cập logs; Agent cần đường thu phù hợp với runtime và cách triển khai.

### 6.1. Kiểm tra bằng kubectl

```bash
kubectl logs -n <NAMESPACE> <POD_NAME> -c app --since=5m --tail=50
```

Tên `app` phải khớp container trong Pod. Nếu Pod có nhiều container, chọn rõ container để không nhầm logs của sidecar với ứng dụng.

Với một container đã khởi động lại và dữ liệu còn khả dụng, có thể kiểm tra lần chạy trước:

```bash
kubectl logs -n <NAMESPACE> <POD_NAME> -c app --previous --tail=50
```

`--previous` không phải kho lưu lịch sử vô hạn. Khả năng đọc phụ thuộc vòng đời container và logs còn được nền tảng giữ. Thu tập trung giúp giữ dữ liệu theo chính sách khác với file cục bộ của Pod/node.

### 6.2. Đặt annotation trong Pod template

Với workload như Deployment, annotation logs cần ở đối tượng mà cơ chế discovery đọc. Ví dụ phần Pod template:

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: learning-checkout-api
        tags.datadoghq.com/version: lab-v1
      annotations:
        ad.datadoghq.com/app.logs: '[{"source":"nodejs","service":"learning-checkout-api"}]'
    spec:
      containers:
        - name: app
          image: "<APP_IMAGE_DA_CHON>"
```

Đây chỉ là phần cấu trúc liên quan, không phải manifest Deployment hoàn chỉnh.

`app` trong tên annotation phải tương ứng tên container cần cấu hình. Nó không tự là tên Deployment, tên service Kubernetes hoặc tên image.

### 6.3. Annotation cấp Deployment chưa chắc là annotation của Pod

Metadata trên Deployment và metadata trong Pod template có phạm vi khác nhau. Nếu chỉ sửa metadata đối tượng bên ngoài, Pod đang chạy có thể không có annotation cần cho discovery.

Kiểm tra Pod thực tế sau rollout. Dữ liệu của Pod cũ và mới có thể cùng xuất hiện trong một cửa sổ, cần đọc theo version cùng thời gian.

### 6.4. Cấu hình Agent bằng chart

Với chart hỗ trợ các giá trị tương ứng, ý định có thể được mô tả như:

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: false
```

Ví dụ chọn bật logs nhưng chưa thu mọi container, để dùng nguồn được chọn theo thiết kế. Tên giá trị và cách phối hợp discovery phải được xác nhận với phiên bản chart triển khai.

Không trộn nguyên khóa `datadog.yaml` vào chart values nếu chart không hỗ trợ cùng cấu trúc. File nguồn của công cụ triển khai và file Agent cuối cùng là hai lớp khác nhau.

### 6.5. Metadata nguồn cần được giữ đúng

Các chiều như container, Pod, namespace, cluster và node giúp xác định nơi phát log. Service/env/version nhận diện workload theo cấu hình và khả năng làm giàu.

Một namespace có nhiều ứng dụng không nên bị gán một service duy nhất cho mọi bản ghi. Một sidecar cũng không tự có cùng service logic với container ứng dụng chỉ vì cùng Pod.

## 7. Mức độ log không chỉ phụ thuộc stream

Một bản ghi có thể có trường `level` hoặc dạng mức độ khác. Pipeline cần diễn giải nó thành mức độ mà người dùng tìm kiếm và tạo cảnh báo.

### Những tình huống cần phân biệt

| Tình huống | Cách hiểu |
| --- | --- |
| Dòng stderr có `level:INFO` | Có thể là cách thư viện cấu hình output, cần đọc hợp đồng |
| Dòng stdout báo lỗi | Không tự biến thành INFO chỉ vì đi stdout |
| Stack trace nhiều dòng | Có thể cần gom thành một sự kiện |
| Runtime có lỗi khởi động | Có thể khác log nghiệp vụ của ứng dụng |
| Một request có nhiều dòng error do retry | Số dòng không tự bằng số request thất bại |

Nếu pipeline dùng stream làm một tín hiệu suy luận mức độ, xác nhận nó có phù hợp ứng dụng không. Không tạo monitor chỉ từ việc một dòng đi qua stderr khi chưa biết ý nghĩa.

## 8. JSON một dòng, stack trace và bản ghi bị chia

### 8.1. Ưu tiên ranh giới bản ghi rõ

Một JSON object trên một dòng giúp collector và parser xác định mỗi sự kiện. Nếu stack trace nằm trong một trường string với ký tự xuống dòng được escape đúng, ứng dụng vẫn có thể giữ một bản ghi logic.

Với văn bản nhiều dòng thật, cần quy tắc gom phù hợp với định dạng. Một regex quá rộng có thể gộp nhiều sự kiện; một quy tắc quá hẹp có thể chia một lỗi thành nhiều bản ghi.

### 8.2. Runtime có thể chia dòng dài

Dòng rất dài hoặc buffer của runtime/collector có giới hạn. Cần biết khả năng xử lý partial record, truncate hoặc ghép lại theo đường thu thực tế.

Không dùng log toàn bộ payload lớn chỉ để quan sát một thao tác. Chọn các trường đủ giải thích và giữ kích thước có kiểm soát.

### 8.3. Kiểm tra cả lớp ngoài và nội dung ứng dụng

Nếu kết quả Datadog có một trường chứa nguyên JSON dưới dạng chuỗi mà các trường bên trong chưa dùng được, cần kiểm tra lớp parse tương ứng. Dữ liệu đến nơi và dữ liệu được nhận diện đúng là hai kiểm chứng riêng.

## 9. Rotation, restart và mất dữ liệu

### 9.1. Logs cục bộ có vòng đời riêng

File hoặc vùng lưu runtime có thể được xoay vòng, giới hạn hoặc xóa khi tài nguyên kết thúc. Collector bị chậm quá lâu có thể không còn nguồn để đọc lại.

Cần hiểu giới hạn lưu cục bộ cùng tốc độ phát log. Không dựa vào khả năng `kubectl logs` hoặc `docker logs` tại một thời điểm để kết luận lịch sử luôn còn.

### 9.2. Ứng dụng có thể mất dữ liệu trước runtime

Thư viện logging bất đồng bộ có thể giữ logs trong bộ nhớ. Khi tiến trình bị dừng đột ngột, một số bản ghi có thể chưa được flush ra stdout/stderr.

Agent không thể thu thứ chưa từng ra nguồn mà nó đọc. Quy trình shutdown và thư viện logging cần được kiểm tra với vòng đời thực tế của ứng dụng.

### 9.3. Collector cũng có buffer và trạng thái

Agent có thể có trạng thái đọc và cơ chế gửi theo cấu hình. Không mặc định mọi dữ liệu đều được giữ bền vững qua mọi kiểu restart hoặc lỗi máy.

Khi xử lý sự cố, tránh xóa trạng thái đọc tùy ý. Việc đó có thể tạo đọc lại hoặc bỏ sót theo hành vi nguồn.

### 9.4. Logging có thể tạo áp lực tài nguyên

Nguồn phát quá nhiều logs có thể gây I/O, CPU, đĩa hoặc áp lực đường gửi. Hành vi chặn hay bỏ dữ liệu phụ thuộc driver, thư viện và cấu hình.

Theo dõi khối lượng, lỗi thu và dữ liệu bị bỏ khi có thông tin. Giảm log lặp hoặc mức chi tiết ngoài nhu cầu trước khi chỉ tăng buffer không giới hạn.

## 10. Tránh thu cùng nội dung nhiều lần

Các trường hợp thường gặp:

- Ứng dụng ghi cả file lẫn stdout và cả hai đều được thu.
- Sidecar đọc file rồi in stdout trong khi Agent cũng đọc file đó.
- Agent đọc container logs đồng thời một driver/forwarder gửi cùng nội dung.
- Nhiều thành phần thu trên cùng node cùng nhắm một nguồn.
- Cấu hình tĩnh và discovery chồng nhau ngoài ý muốn.

Một nội dung message giống nhau chưa đủ chứng minh là bản sao; hai thao tác có thể tạo thông báo giống nhau. Cần dùng nguồn, thời gian, sự kiện và định danh chi tiết phù hợp để điều tra.

Khi thiết kế, ghi một tuyến chính cho mỗi tập bản ghi. Nếu chạy chồng để thử chuyển đổi, giới hạn phạm vi/thời gian và biết dữ liệu có thể bị lặp.

## 11. Kiểm chứng đầu cuối bằng hai stream

### Bước 1: tạo dữ liệu tổng hợp

Phát hai bản ghi như ví dụ đầu bài, với sequence 1/2 và event_name ổn định. Ghi service, môi trường, container/Pod và mốc thời gian.

### Bước 2: xác nhận tại runtime

Dùng công cụ Docker/Kubernetes phù hợp để thấy nội dung. Nếu chỉ thấy một dòng, kiểm tra ứng dụng, vòng đời và nơi logging trước khi xét Datadog.

### Bước 3: xác nhận cấu hình Agent

Kiểm tra logs được bật, nguồn được phát hiện, labels/annotations đúng container và quyền truy cập runtime phù hợp.

Với Agent Linux thông dụng, có thể dùng trạng thái để tìm phần logs liên quan:

```bash
sudo datadog-agent status
```

Cách gọi khác với Windows/container. Chỉ chia sẻ đầu ra chẩn đoán trong phạm vi phù hợp, không công khai cấu hình hoặc thông tin nhạy cảm.

### Bước 4: tìm trong Datadog

Trong đúng organization/site và khoảng thời gian, tìm service/env rồi sự kiện nếu đã parse:

```text
service:learning-checkout-api env:lab @event_name:container_log_test
```

Cú pháp giả định `event_name` là thuộc tính tùy chỉnh được nhận diện. Nếu dữ liệu đang ở dạng message thô, cần kiểm tra pipeline/parse trước khi kết luận log không có.

### Bước 5: đối chiếu metadata

Xác nhận:

- Đúng hai bản ghi của lượt thử theo tập được thu/tìm kiếm.
- Service/env/version đúng khi các chiều đó áp dụng.
- Container/Pod/namespace và cluster phù hợp theo khả năng metadata.
- Timestamp không lệch ngoài cửa sổ.
- Mức độ được nhận diện đúng hợp đồng.
- Stream có thể xác định qua trường mà tuyến thực tế cung cấp, nếu thông tin này được giữ.

Tên trường stream có thể khác theo nguồn/pipeline. Không mặc định một thuộc tính có cùng tên ở mọi triển khai.

### Bước 6: thử restart trong lab

Nếu được phép, khởi động lại workload thử theo quy trình nền tảng, phát log mới và tìm đúng container/Pod/version mới. Xem dữ liệu của lần chạy trước còn ở đâu và giới hạn nguồn cục bộ là gì.

Không cần gây dừng đột ngột trên môi trường chia sẻ để hoàn thành phép thử cơ bản. Những kiểm tra mất dữ liệu do lỗi cưỡng bức cần phạm vi riêng được phép.

## 12. Bảng chẩn đoán thường gặp

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Không có logs ở runtime | Ứng dụng ghi file khác, chưa phát log hoặc buffer chưa flush |
| Có runtime logs nhưng Agent không có nguồn | Bật logs, discovery, quyền đọc và phạm vi runtime |
| Annotation có mà không áp dụng | Đúng Pod template, đúng tên container, rollout và Agent hỗ trợ |
| Service thành tên không mong muốn | Labels, config nguồn và pipeline có gán mâu thuẫn không |
| Stderr bị coi mọi dòng là lỗi | Quy ước output và cách nhận diện mức độ |
| JSON nằm nguyên trong message | Chưa parse đúng lớp hoặc source/pipeline không phù hợp |
| Stack trace thành nhiều bản ghi | Ranh giới dòng và cấu hình nhiều dòng |
| Logs bị lặp | Nhiều tuyến thu cùng file/stdout/runtime |
| Mất logs khi Pod thay thế | Vòng đời nguồn, thời gian đọc, rotation và buffer |
| Không thấy log cũ bằng kubectl | Giới hạn lưu runtime, tài nguyên/lần chạy còn khả dụng |
| Có dữ liệu nhưng ngoài thời gian tìm | Timestamp, timezone, độ trễ hoặc pipeline parse |
| Khối lượng tăng đột ngột | Logging level, vòng lỗi lặp hoặc phạm vi collect-all |

## 13. Quản lý nguồn khi mở rộng

Có thể dùng một danh mục nhỏ:

| Nội dung | Cần ghi |
| --- | --- |
| Workload/container | Tên logic và phạm vi triển khai |
| Nguồn | Stdout/stderr hay file riêng |
| Cách chọn | Collect-all, labels/annotations hoặc cấu hình khác |
| Ngữ cảnh | Service/env/source/version và metadata nguồn |
| Chủ sở hữu | Nhóm ứng dụng và nhóm vận hành đường thu |
| Giới hạn | Rotation, kích thước dòng, vòng đời và chính sách dữ liệu |
| Cách kiểm chứng | Sự kiện thử và query dữ liệu mới |

Khi thay image, logging driver hoặc runtime, kiểm tra lại đường logs. Khi workload ngừng, cập nhật cấu hình chọn nguồn, monitor và tài liệu liên quan để không giữ lỗi thu vô ích.

## 14. Bài thực hành và tiêu chí hoàn thành

Trong môi trường được phép:

1. Xác định ứng dụng đang ghi stdout/stderr hay file.
2. Tạo hai log JSON tổng hợp với mức độ và sequence rõ.
3. Xác nhận nội dung tại container runtime.
4. Chọn phạm vi Agent thu và cấu hình metadata đúng container.
5. Áp dụng labels/annotations trong nguồn triển khai chuẩn.
6. Kiểm tra nguồn cùng tình trạng logs của Agent.
7. Tìm bản ghi mới trong Datadog, kiểm tra timestamp, mức độ và service.
8. Giải thích vì sao stderr không tự là số request lỗi.
9. Kiểm tra một nguy cơ thu trùng và cách tránh.
10. Mô tả giới hạn log rotation/restart cùng nơi tìm dữ liệu lần chạy trước.

Bài học hoàn tất khi người học lần theo được bản ghi từ luồng ứng dụng qua runtime đến Datadog và giải thích metadata đi kèm. Khi stdout/stderr được thu đúng phạm vi, có ranh giới bản ghi rõ và vòng đời được hiểu, logs container trở thành nguồn bằng chứng ổn định cho điều tra ứng dụng cùng hạ tầng.