# Đánh dấu deployment theo service, version và environment

Khi tỷ lệ lỗi tăng sau một thay đổi, câu hỏi đầu tiên thường là: service nào vừa thay đổi, ở môi trường nào và phiên bản nào thực sự đang xử lý request? Một tên pipeline hoặc dòng ghi chú “đã deploy” chưa đủ để nối thay đổi đó với metrics, logs và traces của ứng dụng.

Trong Datadog, bộ ba `service`, `env`, `version` là nền tảng để xác định ngữ cảnh của phần mềm đang chạy. APM dùng version để phân tích hành vi giữa các bản phát hành; bản ghi từ pipeline bổ sung thông tin về lần triển khai và thời điểm thực hiện. Hai lớp dữ liệu cần nhất quán để việc đối chiếu có ý nghĩa.

Bài này dùng service minh họa `checkout-api`, môi trường `prod` và hai phiên bản `2026.11.29-1`, `2026.11.29-2`. Metric, image, URL và dữ liệu triển khai đều là ví dụ; chúng không đại diện tài nguyên đã tồn tại trong một tài khoản Datadog.

## 1. Dùng ba chiều định danh cho đúng mục đích

| Chiều | Câu hỏi được trả lời | Giá trị minh họa |
|---|---|---|
| `service` | Thành phần phần mềm nào đang phát dữ liệu? | `checkout-api` |
| `env` | Thành phần đó đang chạy trong môi trường nào? | `prod` |
| `version` | Bản phần mềm nào đang xử lý công việc? | `2026.11.29-2` |

Datadog gọi cách dùng nhất quán ba tag này là Unified Service Tagging. Nó hỗ trợ điều hướng và so sánh telemetry theo ứng dụng, môi trường và phiên bản. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Một bộ giá trị cần được dùng xuyên suốt đường triển khai:

```text
service = checkout-api
env     = prod
version = 2026.11.29-2
```

Đừng đưa môi trường và version vào tên service chỉ để phân biệt lần triển khai, chẳng hạn tạo `prod-checkout-api-2026-11-29-2` cho mỗi release. Service có cùng trách nhiệm nên giữ định danh ổn định, còn môi trường và phiên bản được tách thành các chiều riêng. Tài liệu APM troubleshooting cũng khuyến nghị tránh đưa environment vào service name để không làm số service tăng ngoài ý muốn. [APM Troubleshooting](https://docs.datadoghq.com/tracing/troubleshooting/)

### Môi trường là `env`, không phải một nhãn tự đặt thay thế

`environment:production` có thể là tag tùy biến của tổ chức, nhưng nó không tự thay vai trò của reserved tag `env`. Nếu quy ước chuẩn là `env:prod`, các nguồn phải dùng nhất quán giá trị đó. `prod` và `production` là hai giá trị cần được thống nhất trước khi so sánh deployment.

Tên cụm hoặc vùng như `cluster:commerce-a`, `region:ap-southeast-1` là ngữ cảnh bổ sung. Chúng không cần được nhét vào version nếu cùng một artifact được triển khai ở nhiều vùng. Khi cần đánh giá khác biệt giữa các vùng, giữ region như một chiều riêng và xác minh nó có trong loại dữ liệu đang truy vấn.

### Tên Catalog phải nối được về service đang chạy

Catalog cung cấp owner, tài liệu và quan hệ của service. Định nghĩa cho `checkout-api` cần khớp định danh service trong telemetry để nối ngữ cảnh đúng; đổi tên hiển thị không tự đổi tag mà ứng dụng phát. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/)

Thêm metadata Catalog hoặc link tới một trang CI không khiến request có version. Cần cấu hình version tại nguồn phát telemetry và kiểm tra dữ liệu mới sau khi triển khai.

## 2. Phân biệt version của artifact với lần triển khai

Một artifact có thể được triển khai vào staging, rồi được đưa nguyên vẹn vào production. Nó cũng có thể được triển khai lại nhiều lần hoặc được đưa trở lại sau rollback. Vì vậy, cần phân biệt:

| Thông tin | Ý nghĩa | Ví dụ |
|---|---|---|
| Version | Định danh bản phần mềm dùng để nhóm hành vi runtime | `2026.11.29-2` |
| Commit SHA | Revision mã nguồn dùng để tạo artifact | SHA đầy đủ của source revision |
| Artifact digest | Nội dung artifact bất biến trong registry | Digest của image thực sự được triển khai |
| Deployment ID | Định danh một lần thực hiện triển khai | ID do hệ thống triển khai quản lý |
| Pipeline/run ID | Lần chạy automation, có thể có nhiều bước | Run của pipeline build/deploy |
| Thời gian triển khai | Mốc hoặc khoảng thay đổi môi trường đích | Bắt đầu, hoàn tất theo chính sách đo |

Đây là phân tách khái niệm để thiết kế dữ liệu; không phải danh sách field tự động có trong mọi loại event Datadog. Khi gửi vào một API cụ thể, dùng đúng schema mà API đó hỗ trợ.

### Chọn version có thể truy ngược về artifact

Một quy ước hữu ích cần bảo đảm:

- Hai bản code khác nhau không bị gán cùng một version trong phạm vi cần phân biệt.
- Người trực truy từ version đến artifact, commit và pipeline liên quan được.
- Chuỗi version thực tế được gửi vào runtime giống chuỗi mà bản ghi triển khai công bố.
- Giá trị phù hợp các ràng buộc của nơi chứa nó, như label Kubernetes hoặc tag trong đường thu thập.

Có thể dùng release identifier hoặc một định danh build ổn định. Không dùng `latest`, `current`, tên branch luôn thay đổi hoặc ngày không đủ chi tiết nếu chúng có thể chỉ nhiều artifact khác nhau. Nếu tái dùng `2026.11.29-2` cho hai image khác nội dung, các đồ thị theo version có thể trộn hành vi của hai bản.

Ngược lại, không tạo version theo request ID, pod UID hoặc timestamp mỗi lần phát log. Những giá trị đó mô tả lần thực thi hoặc hạ tầng, không còn giúp nhóm dữ liệu của một bản phần mềm.

Khi build cùng commit nhưng thay dependency, compiler hoặc cấu hình được đóng gói vào artifact, cần xem artifact có còn tương đương theo quy ước version của tổ chức không. Commit SHA là bằng chứng quan trọng nhưng không luôn là định danh đầy đủ của nội dung chạy.

## 3. Đưa định danh vào tiến trình ứng dụng

Với Datadog SDK tương thích, cấu hình ở runtime có thể chứa:

```text
DD_SERVICE=checkout-api
DD_ENV=prod
DD_VERSION=2026.11.29-2
```

Các biến phải đến đúng tiến trình ứng dụng phát trace, không chỉ đến job CI hoặc container Agent. Cách nạp SDK, khởi động tracing và truyền biến phụ thuộc ngôn ngữ, nền tảng triển khai. Có ba lớp cần đọc riêng:

1. Pipeline đã tạo ra giá trị nào.
2. Tiến trình mới thực sự nhận được giá trị nào khi khởi động.
3. Dữ liệu trong Datadog đang có service, env và version nào.

Đọc thành công một manifest chỉ chứng minh ý định cấu hình. Muốn xác minh đánh dấu deployment, phải đọc telemetry của tiến trình sau khi thay đổi.

### Không gán version ứng dụng toàn cục cho một host dùng chung

Một host có thể chạy nhiều service, mỗi service có version khác nhau. Nếu gắn version ứng dụng như một host tag chung, nguồn dữ liệu của các tiến trình có thể bị gán sai ngữ cảnh. Tương tự, khi rollout đang có bản cũ và bản mới, một giá trị toàn cục không thể mô tả chính xác mọi tiến trình.

Đặt định danh ở phạm vi workload hoặc process phù hợp. Với metric hạ tầng dùng chung, chỉ giữ những chiều thực sự quy thuộc được; không hứa mọi metric CPU hoặc disk của host đều có thể tách chính xác theo version ứng dụng chỉ bằng một tag.

### Nếu dùng OpenTelemetry

Với OTel, cấu hình resource tương ứng là:

```text
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=prod,service.version=2026.11.29-2
```

Datadog ánh xạ các resource attribute tương ứng về `service`, `env`, `version`. Các biến `DD_SERVICE`, `DD_ENV`, `DD_VERSION` không được cấu hình OTel thông thường sử dụng sẵn nếu chưa có cơ chế hỗ trợ. Cần dùng resource attribute và phiên bản Agent/exporter phù hợp. [Correlate OpenTelemetry Data](https://docs.datadoghq.com/opentelemetry/correlate/)

Không để một processor dùng hằng số version chung ghi đè lên dữ liệu đến từ nhiều workload. Nếu Collector thu cả bản cũ và bản mới nhưng ép tất cả thành `2026.11.29-2`, phép so sánh deployment sẽ mất ranh giới quan trọng ngay tại đường thu thập.

## 4. Ví dụ Kubernetes: cùng giá trị cho workload, Pod và SDK

Với Kubernetes, cần giữ đồng nhất nhãn Datadog của workload và Pod template, rồi truyền giá trị vào SDK trong container ứng dụng. Ví dụ sau minh họa cấu trúc của một Deployment; image dùng miền ví dụ và chưa bao gồm probes, tài nguyên hay cấu hình chạy ứng dụng production.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  labels:
    app: checkout-api
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/env: prod
    tags.datadoghq.com/version: "2026.11.29-2"
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/env: prod
        tags.datadoghq.com/version: "2026.11.29-2"
    spec:
      containers:
        - name: checkout-api
          image: registry.example.com/commerce/checkout-api:2026.11.29-2
          env:
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
```

Ở đây, Downward API lấy thông tin của Pod để cung cấp biến cho container. Nó giúp ba biến runtime cùng xuất phát từ bộ label của Pod thay vì nhập ba giá trị độc lập có thể lệch nhau. [Expose Pod Information to Containers Through Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/)

Nhãn `app` phục vụ selector ổn định trong ví dụ. Version không nằm trong selector cần thay mỗi release; nó nằm trong template và metadata phù hợp để mô tả bản phát hành. Không chỉnh selector của workload đang tồn tại như một cách thông thường để đánh dấu version mới.

Kubernetes tạo rollout khi Pod template thay đổi, chẳng hạn thay image hoặc label của template. Chỉ sửa metadata ở cấp Deployment không tạo cùng thay đổi cho tiến trình trong các Pod đang chạy. [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

Khi rollout, Pod bản cũ phải tiếp tục mang version cũ và Pod mới mang version mới. Không cập nhật hàng loạt label của mọi Pod cũ thành version mới chỉ để biểu đồ nhìn thống nhất: code trong tiến trình cũ chưa đổi nhưng telemetry có thể bị gán nhầm.

Nếu dùng Admission Controller để inject các biến chuẩn, kiểm tra Pod mới sau mutation có đúng giá trị và không có cấu hình khác xung đột. Không cần đồng thời duy trì nhiều cơ chế truyền version nếu chúng không có thứ tự ưu tiên rõ ràng.

Với nhiều container ứng dụng trong cùng Pod, một bộ label cấp Pod có thể chưa đủ nếu các container có service hoặc version khác nhau. Thiết kế tagging theo container và nguồn telemetry thực tế, thay vì gán tất cả thành version của container chính.

## 5. Đồng bộ build, runtime và bản ghi triển khai

Một cách tổ chức đáng tin cậy là pipeline tạo một bộ thông tin release rồi đưa cùng giá trị sang những đích cần dùng:

```mermaid
flowchart LR
    A[Build tạo artifact và thông tin release] --> B[Registry và nguồn truy vết artifact]
    A --> C[Template triển khai]
    C --> D[Tiến trình phát service env version]
    A --> E[Bản ghi lần triển khai]
    D --> F[Metrics logs traces trong Datadog]
    E --> G[Ngữ cảnh thời gian và pipeline]
    F --> H[So sánh và điều tra]
    G --> H
```

Bộ thông tin release nội bộ có thể gồm:

```yaml
service: checkout-api
version: "2026.11.29-2"
artifact: registry.example.com/commerce/checkout-api:2026.11.29-2
source_revision: revision_ma_nguon_dung_de_build
```

Environment được chọn ở bước triển khai. Khi đưa cùng artifact từ staging sang prod, version giữ nguyên nếu nội dung phần mềm không đổi; env thay theo nơi chạy. Deployment ID và thời gian triển khai mới được ghi cho lần thực hiện ở production.

Khối trên là tài liệu dữ liệu nội bộ minh họa, không phải schema sự kiện của Datadog. Automation cần ánh xạ từng field vào hợp đồng của công cụ triển khai và API đã chọn.

### Lấy revision của artifact, không lấy nhầm revision job

Một job deploy có thể checkout repository cấu hình ở revision mới hơn revision dùng để build image. Nếu lấy Git SHA hiện tại của job đó để gán cho artifact cũ, đường đi từ trace về source code sẽ sai.

Giữ revision và repository của artifact tại thời điểm build hoặc lấy từ metadata bất biến đi cùng artifact. Khi có nhiều repository trong một pipeline, xác định repository nào tạo phần mềm của service. Pipeline quản lý manifest và repository chứa ứng dụng có thể là hai nơi khác nhau.

Datadog hỗ trợ đưa `git.commit.sha` và `git.repository_url` lên APM spans thông qua thông tin Git của build, gồm cách dùng `DD_GIT_COMMIT_SHA` và `DD_GIT_REPOSITORY_URL` ở môi trường được hỗ trợ. Hai giá trị này bổ sung khả năng truy vết source; chúng không thay ý nghĩa của `service`, `env`, `version`. [Embed Git Information in Build Artifacts](https://docs.datadoghq.com/source_code/service-mapping/other/)

### Đánh dấu các thời điểm có ý nghĩa khác nhau

Một deployment có thể có nhiều mốc:

| Mốc | Ý nghĩa |
|---|---|
| Pipeline bắt đầu | Automation bắt đầu thực hiện thay đổi theo quy trình |
| Workload được cập nhật | Bộ điều khiển nhận cấu hình mong muốn mới |
| Instance mới sẵn sàng | Instance đạt điều kiện readiness theo cấu hình |
| Request đầu tiên của version mới | Telemetry quan sát được hoạt động của bản mới |
| Hoàn tất rollout | Hệ thống triển khai xác nhận điều kiện hoàn thành đã đặt |
| Hết request của bản cũ | Dữ liệu quan sát không còn hoạt động bản cũ trong phạm vi đang xem |

Không ép mọi mốc thành một timestamp “deployed at”. Một service ít traffic có thể đợi lâu mới có request; một rollout kéo dài có thể có version mới phục vụ trước lúc pipeline hoàn tất. Ghi rõ timestamp đến từ hệ thống triển khai hay từ quan sát runtime.

## 6. Khi cần gửi deployment event từ pipeline

APM Deployment Tracking và bản ghi CI/CD có thể phục vụ các câu hỏi khác nhau. APM quan sát version đang hoạt động và hành vi của nó; một sự kiện từ pipeline ghi lại lần triển khai cùng thời gian và metadata được công bố. Gửi một event không tự thêm `version` vào traces; cấu hình runtime vẫn cần đúng.

Nếu tổ chức dùng DORA Metrics, Datadog hỗ trợ nguồn deployment từ APM Deployment Tracking hoặc từ API/CLI sau khi cấu hình nguồn dữ liệu trong DORA settings. Không nên coi bất kỳ Events API payload có tag deployment nào cũng tự là một DORA deployment. [Set up DORA Metrics](https://docs.datadoghq.com/delivery_performance/dora_metrics/setup/)

Ví dụ body cho deployment event của DORA API:

```json
{
  "data": {
    "attributes": {
      "service": "checkout-api",
      "env": "prod",
      "version": "2026.11.29-2",
      "id": "checkout-prod-deploy-000042",
      "started_at": 1735689600,
      "finished_at": 1735689720
    }
  }
}
```

Các timestamp trong ví dụ là số giây Unix cố định để minh họa cấu trúc; khi gửi thật phải dùng thời gian thực của lần triển khai cần ghi nhận. `id` mô tả một lần triển khai, không phải tag để áp lên mọi request như version.

Endpoint DORA deployment là `POST /api/v2/dora/deployment` trên API host của đúng Datadog site. Schema có các field service, thời gian bắt đầu/kết thúc và những field bổ sung như env, version, Git metadata; field `version` phục vụ tương quan với APM Deployment Tracking. [Send a deployment event](https://docs.datadoghq.com/api/latest/delivery-performance/send-a-deployment-event/)

Khi tích hợp thực tế, dùng cơ chế xác thực và quyền của pipeline theo API, lưu khóa trong nơi quản lý secret của CI. Đọc response và kiểm tra dữ liệu đã tới đúng nguồn sản phẩm. Một body đúng cấu trúc nhưng gửi nhầm site hoặc bị từ chối chưa tạo dấu mốc deployment có thể sử dụng.

Pipeline cũng cần chính sách gửi sự kiện khi retry, khi rollout không hoàn tất và khi triển khai lại cùng artifact. Không coi HTTP retry như một lần triển khai mới chỉ vì job gửi event chạy lại. Đồng thời không giả định field `id` có hành vi chống trùng nào ngoài những gì API hoặc quy trình của tổ chức bảo đảm.

Nếu chỉ cần ghi một loại thay đổi tùy biến cho Change Tracking, sử dụng cơ chế change event mà sản phẩm hỗ trợ và schema tương ứng. Change Tracking thu thập nhiều loại thay đổi từ các nguồn khác nhau; backend code deployment có thể tới từ APM khi service có version tag. [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/)

## 7. Đọc dấu mốc triển khai trong APM

Trên service page, chọn đúng `service`, `env` và khoảng thời gian có rollout. Dùng biểu đồ request và error được chia theo version để xem bản mới thực sự nhận bao nhiêu công việc, thay vì chỉ xác nhận một version đã xuất hiện.

APM Deployment Tracking hiển thị các version hoạt động trong khoảng chọn, cùng thời điểm trace của từng version được thấy đầu/cuối và các thống kê hiệu năng. Tài liệu hiện nêu phần so sánh version xuất hiện khi có hơn một version báo dữ liệu trong khoảng đang chọn. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/)

Quy trình đọc có thể theo thứ tự:

1. Mở service page của `checkout-api`, chọn `env:prod`.
2. Chọn time range bao gồm cả bản cũ và bản mới.
3. Xem lưu lượng theo version để biết bản mới đã nhận request chưa và tỷ trọng có đúng dự kiến không.
4. Đọc error rate cùng số request và số lỗi của mỗi version.
5. So sánh latency trên cùng resource hoặc endpoint có ý nghĩa.
6. Mở trace hoặc log của đúng version trong thời điểm suy giảm.

Nếu bảng chỉ có một version, đừng tạo deployment event giả để cố làm bảng xuất hiện. Kiểm tra time range, cấu hình version ở các tiến trình, traffic của bản mới và phiên bản cũ có còn nằm trong khoảng quan sát không.

### First seen không phải đồng hồ của pipeline

Thời điểm APM thấy trace đầu tiên phụ thuộc việc service phát và gửi trace. Một deployment hoàn tất lúc 10:00 nhưng đến 10:07 mới có request không đồng nghĩa pipeline mất bảy phút để triển khai. Ngược lại, request đầu của bản mới có thể đến lúc 09:58 trong khi rollout hoàn tất lúc 10:00.

Khi viết timeline điều tra, ghi rõ nguồn của mỗi mốc: “pipeline hoàn tất” hay “trace đầu tiên của version mới”. Với redeploy cùng version, dữ liệu theo version vẫn có thể thuộc cùng nhóm hành vi; muốn phân biệt lần thực hiện cần deployment record hoặc ngữ cảnh khác phù hợp.

### Version trên telemetry phải là của thành phần phát dữ liệu

Một trace phân tán có thể chứa span của nhiều service. Version của `checkout-api` không mô tả code đang chạy ở `payments-api`. Khi đi từ span lỗi tới deployment, kiểm tra service và version của chính span hoặc thành phần đang được đánh giá.

Log cũng cần được thu thập và parse đúng để các trường định danh có tác dụng. Datadog hỗ trợ nối logs/traces qua định danh service, env, version và các ID tương quan; việc cấu hình correlation không bảo đảm mọi trace tương ứng đều được giữ lại vì logs và traces có chính sách sampling riêng. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Vì vậy, log có version đúng nhưng không mở được một trace cụ thể chưa đủ để kết luận đánh dấu deployment hỏng. Kiểm tra đường correlation và chính sách thu thập bên cạnh các tag.

## 8. So sánh canary bằng cả tỷ lệ và mẫu số

Giả sử cùng một khoảng quan sát production có:

| Version | Request đủ điều kiện | Request lỗi | Error rate |
|---|---:|---:|---:|
| `2026.11.29-1` | 90.000 | 90 | 0,1% |
| `2026.11.29-2` | 10.000 | 200 | 2% |
| Toàn service | 100.000 | 290 | 0,29% |

Version mới chỉ nhận 10% traffic nhưng có error rate 2%. Nếu chỉ xem 0,29% toàn service, mức lỗi của canary sẽ bị pha loãng bởi traffic bản cũ. Nếu chỉ xem số lỗi 200, lại thiếu thông tin về số request mà bản mới xử lý.

Phép tính trên mô tả tập dữ liệu minh họa, chưa chứng minh version mới là nguyên nhân. Tiếp tục kiểm tra:

- Hai version có đang xử lý cùng loại endpoint và loại người dùng không?
- Canary có được đưa riêng vào một vùng, một tập khách hàng hoặc một luồng có rủi ro cao hơn không?
- Có thay đổi dependency, feature flag, dữ liệu hoặc cấu hình cùng lúc không?
- Số mẫu có đủ để đọc sự khác biệt và lỗi mới có lặp lại không?
- Các request timeout hoặc thiếu telemetry có bị rơi khỏi tập đo không?

Với latency, so sánh cùng endpoint và phạm vi dữ liệu trước khi đọc mức chênh lệch. Bản mới nhận thêm một endpoint xuất báo cáo chậm có thể có p95 tổng cao hơn dù endpoint checkout không thay đổi. Ngược lại, toàn service có thể trông ổn trong khi một endpoint quan trọng của bản mới suy giảm.

Đừng lấy trung bình p95 của nhiều nhóm rồi gọi đó là p95 chung của mọi request. Dùng thống kê được tính cho đúng tập quan sát; giữ số lượng và phạm vi trong phần mô tả để người đọc hiểu cách so sánh.

### Các kiểu rollout cần giữ được hai version song song

| Kiểu triển khai | Điều cần quan sát qua service/env/version |
|---|---|
| Rolling update | Bản cũ và mới cùng hoạt động trong giai đoạn thay thế; traffic bản cũ giảm theo tiến độ thực tế |
| Canary | Bản mới có tỷ trọng traffic giới hạn; so sánh chất lượng cùng mẫu số và nhóm người dùng |
| Blue/green | Version ở từng tập phục vụ có đúng với traffic được chuyển không |
| Rollback | Bản cũ quay lại nhận traffic; xác nhận image và version đã cùng trở lại |
| Redeploy cùng artifact | Có thể là lần triển khai mới nhưng không phải nội dung code mới |

Trong rollback, gán `DD_VERSION` của bản mới cho image bản cũ sẽ làm dữ liệu phục hồi bị ghi vào sai nhóm. Cần đưa cả artifact và metadata runtime về một bộ thông tin nhất quán. Không xóa dấu mốc của bản lỗi chỉ vì đã rollback; lịch sử đó là bằng chứng để đánh giá ảnh hưởng và cải thiện quy trình.

Nếu dùng shadow traffic, tách ý nghĩa quan sát của nó với request phục vụ người dùng. Những chiều bổ sung để nhận biết traffic shadow phải được thu thập và hỗ trợ ở truy vấn thực tế; một custom span attribute không tự xuất hiện thành dimension trên mọi metric APM.

## 9. Dùng Change Tracking để đặt thay đổi vào cùng timeline

Change Tracking hiển thị thay đổi của service và dependency trên các trang liên quan như service page, monitor status và dashboard. Có thể đối chiếu timeline thay đổi với biểu đồ để chọn hướng điều tra. [Change Tracking](https://docs.datadoghq.com/change_tracking/)

Khi xem một đợt lỗi sau deployment:

1. Xác nhận thay đổi gắn với `checkout-api` và đúng môi trường cần điều tra.
2. Mở chi tiết để biết nguồn thay đổi, version hoặc thời điểm mà nguồn đó cung cấp.
3. Đối chiếu traffic thực của version mới trong APM.
4. Xem cả thay đổi dependency có thể liên quan, không chỉ deployment của caller.
5. Giữ bằng chứng từ log, trace, dữ liệu lỗi và mốc hành động trong timeline xử lý.

Một change marker gần thời điểm lỗi là tương quan theo thời gian. Cần thêm bằng chứng để khẳng định quan hệ nhân quả. Nếu lỗi đã tăng trước khi version mới nhận traffic, deployment mới có thể không giải thích toàn bộ sự cố. Nếu cả bản cũ và mới cùng bị lỗi ngay sau một thay đổi downstream, cần điều tra dependency hoặc cấu hình chung.

Automatic Faulty Deployment Detection của Datadog có thể đưa ra phát hiện nghi ngờ deployment có vấn đề trên cơ sở so sánh hiệu năng và lỗi giữa các version. Nó là nguồn hỗ trợ điều tra; tiếp tục kiểm tra dữ liệu và phạm vi ảnh hưởng trước khi hành động theo runbook. [Automatic Faulty Deployment Detection](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/)

Tương tự, một error type chưa thấy ở version trước không tự chứng minh code mới tạo ra lỗi đó. Nó có thể hiếm, chưa được quan sát hoặc xuất hiện do khác biệt traffic. Đọc trace và ngữ cảnh thực thi trước khi ghi thành nguyên nhân đã xác định.

## 10. Kiểm tra đánh dấu deployment qua ba lớp

Một quy trình đối chiếu nên lấy một release cụ thể và theo dấu cùng bộ định danh từ pipeline tới dữ liệu thực.

### Lớp artifact và pipeline

Ghi lại service, version, revision nguồn và artifact thực sự được chọn. Khi đưa artifact đã build vào production, không build lại âm thầm rồi giữ nguyên version nếu nội dung đã khác. Kiểm tra environment của sự kiện là nơi triển khai đích, không phải môi trường của runner CI.

Thống nhất mốc bắt đầu/kết thúc deployment và điều kiện được coi là hoàn tất. Nếu job chỉ gửi lệnh cho một bộ điều khiển rồi thoát, timestamp job kết thúc chưa nhất thiết là lúc rollout hoàn tất. Ghi cách đo đó trong quy trình thay vì để người điều tra tự đoán.

### Lớp workload và process

Đối chiếu image hoặc artifact với version truyền vào tiến trình. Trong rollout hỗn hợp, kiểm tra một instance bản cũ và một instance bản mới; không chỉ đọc template mong muốn.

Với Kubernetes, xem cả label trên workload, label của Pod mới và cấu hình biến runtime trong container ứng dụng. Nếu ứng dụng còn có cấu hình version trong code hoặc cấu hình tracing riêng, xác định nguồn nào có hiệu lực. Một giá trị đúng ở deployment template có thể bị giá trị khác trong runtime thay thế.

### Lớp dữ liệu đã đến Datadog

Tạo hoạt động đại diện trong môi trường được phép hoặc dùng traffic hiện có, rồi đọc telemetry theo đúng service và env. Kiểm tra version trên dữ liệu mới, lưu lượng theo version, timestamp và những trường Git cần dùng.

Với các loại tín hiệu khác nhau, dùng facet hoặc query builder tương ứng để chọn các điều kiện:

```text
service bằng checkout-api
env bằng prod
version bằng 2026.11.29-2
```

Khối này mô tả giá trị cần lọc; không phải một cú pháp tìm kiếm duy nhất dùng nguyên vẹn cho mọi sản phẩm. Đừng chuyển query của một màn hình sang màn hình khác mà bỏ qua cách parser xử lý tag và attribute.

Sau đó đối chiếu bản ghi triển khai: service, env và version có trùng bộ runtime không, thời điểm có hợp lý theo nguồn của nó không, liên kết về pipeline hoặc artifact có đọc được không? Chỉ một marker xuất hiện trên timeline chưa chứng minh cả metrics, logs và traces đều đã mang định danh đúng.

## 11. Tìm nguyên nhân khi version thiếu hoặc bị gán sai

| Hiện tượng | Điều cần kiểm tra | Cách xử lý theo nguyên nhân |
|---|---|---|
| Có deployment event nhưng trace không có version | Biến/resource attribute đến tiến trình, SDK và đường export | Sửa cấu hình runtime hoặc pipeline telemetry; event không sửa được spans |
| Pod có version label nhưng APM không có version | SDK có nhận biến hoặc có cơ chế đọc label không | Kiểm tra Downward API hoặc injection và Pod mới thực tế |
| APM đúng, log mang tên service hoặc version khác | Log injection, cấu hình thu thập và parsing | Nối cấu hình log với định danh ứng dụng đúng |
| Cả bản cũ và mới hiện cùng version | Version bị tái sử dụng, gán hằng số hoặc bị ghi đè | Sửa nguồn release metadata và loại bỏ ghi đè sai phạm vi |
| Production không thấy deployment mong đợi | Giá trị env, Datadog site, time range và dữ liệu request | Đối chiếu từng phạm vi và mốc telemetry thực |
| Bản mới chưa có request nhưng pipeline đã hoàn tất | Traffic routing, readiness và tải thực tế | Kiểm tra hệ thống triển khai; không sửa timestamp APM cho giống pipeline |
| So sánh canary dao động mạnh | Số request, endpoint mix và thời gian quan sát | Đọc thêm mẫu số và nhóm tương đương trước khi kết luận |
| Rollback trông như vẫn ở version lỗi | Artifact cũ có nhận đúng version cũ không | Khôi phục cùng bộ artifact/runtime metadata và xác minh dữ liệu mới |
| Bản ghi deploy dùng Git SHA không khớp artifact | Revision CI hiện tại khác revision dùng để build | Lấy Git metadata đi cùng artifact đúng |

Nếu hệ thống dùng cơ chế suy ra version tự động, hãy xem chuỗi version thực tế mà dữ liệu mang và điều kiện hỗ trợ của cơ chế đó. Không mặc định chuỗi image tag, Git SHA và release identifier sẽ giống nhau. Khi cần nối event pipeline với APM, chính giá trị thực tế trong hai nguồn mới là điểm đối chiếu.

Giữ việc đọc cấu hình kỹ thuật tách khỏi việc khẳng định chất lượng bản phát hành. Version tag đúng giúp chia nhóm dữ liệu; nó không chứng minh version đó không có lỗi. Không có lỗi trong một tập ít request cũng chưa chứng minh bản mới đáp ứng mọi chức năng cần bảo vệ.

## 12. Bàn giao thông tin để người trực truy được lần thay đổi

Với mỗi service quan trọng, người nhận bàn giao cần biết quy ước định danh và nguồn quản lý của nó:

| Nội dung | Cần chỉ ra |
|---|---|
| Service và environment | Tên chuẩn dùng trong Catalog, telemetry và deployment record |
| Version | Nơi tạo giá trị, quy tắc duy nhất và cách truyền vào runtime |
| Artifact và source | Đường truy từ version về artifact, digest và revision |
| Các thời điểm | Nguồn của started/finished và first/last observed |
| Nơi xem | Service page, phiên bản, Change Tracking và bản ghi CI/CD liên quan |
| Hành động khi suy giảm | Runbook, owner và bằng chứng cần kiểm tra trước khi rollback |

Giữ nguyên ý nghĩa của `service` và `env` qua các lần phát hành. Khi thay chính sách version hoặc cách ghi deployment event, ghi rõ thời điểm thay đổi và kiểm tra một release thực theo cả ba lớp. Điều này giúp người trực biết một khác biệt trên biểu đồ là thay đổi phần mềm hay thay đổi cách gán định danh.

Một deployment được đánh dấu có ích khi từ một điểm lỗi, người vận hành xác định được bản nào đang nhận traffic, đối chiếu được thời điểm thay đổi và truy về đúng artifact. Bộ ba service, version và environment chỉ hoàn thành vai trò khi nó nhất quán trong dữ liệu chạy thật và trong hồ sơ lần triển khai.