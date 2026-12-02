# Autodiscovery qua Docker labels

Trong môi trường Docker, container có thể được tạo lại với ID hoặc IP khác. Nếu cấu hình check của Datadog Agent giữ một IP cũ, việc thu metrics sẽ hỏng dù service mới vẫn chạy. Autodiscovery giải quyết phần ghép cấu hình theo container: Agent phát hiện container, đọc template và thay các biến bằng thông tin phù hợp trước khi lên lịch check.

Bài này sử dụng Docker labels để cấu hình Redis check trong một lab Linux. Ta theo dõi đầy đủ từ label ở container tới cấu hình được resolve, kết quả check và metric trong Datadog. Phần cuối phân biệt labels dành cho checks, logs và service tags, cùng cách quản lý credentials và vòng đời cấu hình.

## 1. Autodiscovery làm gì và không tự làm gì?

Một template mô tả cách Agent quan sát một service, chẳng hạn Redis ở cổng 6379. Container cung cấp thông tin động như IP; Agent kết hợp chúng thành một instance cụ thể.

```mermaid
flowchart LR
    A[Container được Docker tạo] --> B[Agent phát hiện container]
    L[Docker labels chứa template] --> C[Đọc và resolve cấu hình]
    B --> C
    C --> D[Agent chạy integration check]
    D --> E[Metrics và service checks]
    E --> F[Datadog nhận dữ liệu]
```

Tách rõ các giai đoạn:

| Giai đoạn | Bằng chứng | Chưa chứng minh |
| --- | --- | --- |
| Container được nhìn thấy | Agent/runtime thấy metadata container | Label hợp lệ |
| Template được đọc | Có cấu hình tương ứng trong diagnostics | Biến đã resolve đúng |
| Cấu hình được resolve | Endpoint và tham số cụ thể đã có | Agent kết nối được service |
| Check chạy thành công | Status/check có kết quả phù hợp | Backend đã nhận dữ liệu mới |
| Metric xuất hiện | Query đúng scope có điểm mới | Logs và traces cũng đã được bật |

Autodiscovery không cài Redis, không tự cấp credential và không vượt qua Docker network. Nó cũng không biến mọi phần mềm trong container thành một integration được hỗ trợ.

Agent có cơ chế phát hiện các runtime/API có thể tiếp cận và dùng templates để cấu hình dịch vụ động. Nếu không hoạt động, cần kiểm tra feature detection và cấu hình của bản Agent đang chạy. [Tài liệu Basic Agent Autodiscovery](https://docs.datadoghq.com/getting_started/containers/autodiscovery/).

## 2. Label nằm trên container được giám sát

Với Docker labels, template được gắn vào container ứng dụng hoặc service cần thu, ví dụ container Redis. Agent đọc label đó qua runtime API. Gắn Redis label vào container Agent chỉ để “Agent thấy dễ hơn” sẽ làm sai đối tượng mang cấu hình.

Trong Docker Compose thông thường:

```yaml
services:
  redis:
    image: redis:7
    labels:
      com.datadoghq.ad.checks: >-
        {"redisdb":{"init_config":{},"instances":[{"host":"%%host%%","port":6379}]}}
```

`labels` ở đây nằm trực tiếp dưới service `redis`, để trở thành container labels. Docker phân biệt nó với `deploy.labels`, vốn mô tả service của nền tảng triển khai và không tự đặt các labels đó lên container. [Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/), [Docker Compose Deploy labels](https://docs.docker.com/reference/compose-file/deploy/#labels).

Kiểm tra container thực tế sau triển khai, không chỉ nhìn file nguồn. Một file đúng có thể chưa được áp dụng, một override Compose khác có thể đổi labels, hoặc bạn đang xem container thuộc project khác.

Với Docker Swarm, Kubernetes hoặc ECS, vị trí cấu hình có quy tắc riêng. Bài này dùng Docker Compose trên một host, không dùng cấu hình service của Swarm hay pod annotations để thay thế Docker container labels.

## 3. Label v2: một JSON object cho checks

Với Agent 7.36 trở lên, tài liệu Datadog mô tả label `com.datadoghq.ad.checks` theo cấu trúc v2. Key bên trong là integration name; mỗi integration có cấu hình và danh sách instances. [Tài liệu Docker and Integrations](https://docs.datadoghq.com/containers/docker/integrations/).

Ví dụ tách dòng để đọc:

```json
{
  "redisdb": {
    "init_config": {},
    "instances": [
      {
        "host": "%%host%%",
        "port": 6379,
        "tags": ["autodiscovery_lab:labels_v2"]
      }
    ]
  }
}
```

Đọc cấu trúc:

| Thành phần | Ý nghĩa |
| --- | --- |
| `redisdb` | Tên integration/check của Agent |
| `init_config` | Cấu hình chung của integration; ví dụ này để rỗng |
| `instances` | Các instance check cần tạo theo template |
| `host` | Endpoint sẽ được Agent thay bằng thông tin container |
| `port` | Cổng service trong container, ở đây là Redis 6379 |
| `tags` | Tags bổ sung cho dữ liệu instance để tìm lab |

Đừng thay `redisdb` bằng service name như `orders-cache` chỉ vì đó là tên bạn muốn hiển thị. Integration name cho Agent biết check nào phải chạy; tên service dùng để nhận diện telemetry có vai trò khác.

Label chứa JSON dưới dạng chuỗi. Trong Compose, YAML hợp lệ chưa đảm bảo chuỗi JSON hợp lệ. Cần đúng dấu ngoặc, dấu phẩy, dấu nháy kép của JSON và kiểu dữ liệu theo integration.

## 4. Template variables được resolve bởi Agent

Một số biến quan trọng:

| Biến | Mục đích trong bài |
| --- | --- |
| `%%host%%` | Lấy IP mạng của container được ghép với template |
| `%%port%%` | Lấy cổng được chọn theo quy tắc của Autodiscovery |
| `%%env_<ENV_VAR>%%` | Đọc biến môi trường như Agent process nhìn thấy |

Đây không phải nội suy `${VAR}` của Compose hoặc mở rộng `$VAR` của shell. Agent xử lý chúng khi template được gắn với service. Tài liệu cũng có biến theo network/port cụ thể; support phụ thuộc nền tảng. [Tham chiếu Autodiscovery Template Variables](https://docs.datadoghq.com/containers/guide/template_variables/).

Trong lab, ta dùng `%%host%%` nhưng ghi cố định port 6379 vì đó là port Redis đã chọn. Với container mở nhiều cổng, không giả định `%%port%%` luôn lấy cổng application bạn muốn. Kiểm tra quy tắc và cấu hình đã resolve trước khi dùng.

Một kết quả mong đợi về mặt hình thức:

```text
Template: host: %%host%%, port: 6379
Resolved: host: <IP container Redis>, port: 6379
```

Không hardcode IP ví dụ vào file triển khai. IP có thể thay sau khi recreate; chính việc resolve theo container giúp tránh phụ thuộc địa chỉ cũ.

Với nhiều network, IP được chọn phải nằm trên một đường Agent có thể tiếp cận. Phát hiện metadata không tự tạo network route. Nếu dùng biến theo network, hãy xác nhận network name thật và hành vi fallback theo tài liệu của bản Agent đang dùng.

## 5. Điều kiện trước khi chạy lab

Lab cần:

- Docker Engine Linux và Compose plugin hỗ trợ cấu hình mẫu.
- Quyền dùng Docker trên host thử.
- Một Datadog organization/site và API key cho đường gửi dữ liệu.
- Agent image có Redis integration và hỗ trợ label v2.
- Quyền Agent đọc runtime metadata qua Docker socket.
- Network giữa Agent và Redis, cùng đường outbound từ Agent tới Datadog.

Redis check được đóng gói trong Agent theo tài liệu integration; credentials và quyền bên Redis cần được cấu hình khi service yêu cầu. [Tài liệu Redis integration](https://docs.datadoghq.com/integrations/redisdb/).

Kiểm tra daemon đích và container đang có:

```bash
docker context show
docker version
docker compose version
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

Nếu host đã có Agent đảm nhiệm cùng vai trò, dùng Agent đó và kết nối lab đúng cách hoặc chọn một VM riêng. Không tạo thêm Agent cùng thu toàn bộ host chỉ để thử label.

Trong bài, Redis là dữ liệu thử ngắn hạn, không chứa dữ liệu thật, không publish port ra host. Cấu hình không xác thực chỉ phục vụ lab mạng được kiểm soát. Với Redis thực tế, giữ cơ chế authentication/ACL/TLS của môi trường và cấu hình check phù hợp.

## 6. Bộ cấu hình Compose cho lab

Chuẩn bị `datadog-agent.env` ngoài Git và hạn chế người đọc. Ví dụ:

```dotenv
DD_API_KEY=REPLACE_WITH_DATADOG_API_KEY
DD_SITE=datadoghq.com
DD_ENV=lab
DD_TAGS=team:platform purpose:autodiscovery-lab
DD_APM_ENABLED=false
DD_LOGS_ENABLED=false
```

Thay key và site thật trước khi chạy. Tệp env chứa secret dạng văn bản; không đưa vào output hướng dẫn hoặc bản chụp dùng chung.

Tạo `compose.yaml` cho một project lab riêng:

```yaml
services:
  datadog-agent:
    image: registry.datadoghq.com/agent:7
    restart: unless-stopped
    pid: host
    cgroup: host
    env_file:
      - ./datadog-agent.env
    environment:
      DD_IGNORE_AUTOCONF: redisdb
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /proc:/host/proc:ro
      - /sys/fs/cgroup:/host/sys/fs/cgroup:ro
    networks:
      - lab

  redis:
    image: redis:7
    command:
      - redis-server
      - --save
      - ""
      - --appendonly
      - "no"
      - --protected-mode
      - "no"
    labels:
      com.datadoghq.ad.checks: >-
        {"redisdb":{"init_config":{},"instances":[{"host":"%%host%%","port":6379,"tags":["autodiscovery_lab:labels_v2"]}]}}
      com.datadoghq.tags.env: lab
      com.datadoghq.tags.service: orders-cache-lab
      com.datadoghq.tags.version: "7-lab"
    networks:
      - lab

networks:
  lab:
    driver: bridge
```

Các host mounts và namespace của Agent là cấu hình Linux thông thường; đối chiếu hướng dẫn riêng nếu dùng môi trường khác. Docker socket vẫn là quyền truy cập daemon đáng kể dù mount có `:ro`. [Tài liệu Docker Agent](https://docs.datadoghq.com/containers/docker/).

Hai container cùng network `lab`. Agent dùng container IP và port 6379 bên trong network; không cần publish 6379 ra host để check đi theo đường này. Network mặc định/được khai báo trong Compose cung cấp liên lạc giữa các service tham gia cùng network. [Tài liệu Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/).

Image major tags trong mẫu có thể thay đổi theo thời gian. Ghi Agent version/image đã chạy; pin phiên bản hoặc digest khi cần tái lập một triển khai cụ thể.

## 7. Vì sao lab tắt Redis auto-configuration?

Redis thuộc nhóm integration có auto-configuration. Vì vậy, thấy Redis metrics sau khi chạy container chưa đủ chứng minh label do bạn viết đang được dùng.

Trong lab, `DD_IGNORE_AUTOCONF: redisdb` tắt auto-configuration của integration này để dễ quan sát cấu hình chủ động từ label. Nó không có nghĩa Redis check bị gỡ khỏi image hoặc mọi cấu hình Redis đều bị vô hiệu hóa. [Tài liệu Autodiscovery Auto-Configuration](https://docs.datadoghq.com/containers/guide/auto_conf/).

Khi vận hành thật:

| Nguồn cấu hình | Câu hỏi cần trả lời |
| --- | --- |
| Default auto-configuration | Có phù hợp endpoint/credential thực tế không? |
| Docker labels | Template nào nằm trên container hiện tại? |
| File cấu hình Agent | Có instance tĩnh hoặc template cùng integration không? |
| Nguồn cấu hình khác | Có đang tạo thêm instance cho cùng endpoint không? |

Không áp dụng quy tắc “có nhiều file nghĩa chắc chắn bị đếm đôi”. Cần đọc cấu hình resolved, nguồn provider, integration và endpoint thực sự được schedule. Cơ chế ưu tiên/dedup còn phụ thuộc loại cấu hình và Agent version.

Mục tiêu của lab là một nguồn chủ động, một Redis endpoint và một tập instance giải thích được. Sau khi hiểu, bạn có thể chọn giữ auto-configuration hoặc quản lý template riêng theo nhu cầu.

## 8. Khởi động và kiểm tra container labels thực tế

Trong đúng project lab:

```bash
docker compose -p dd-ad-lab config --quiet
docker compose -p dd-ad-lab up -d
docker compose -p dd-ad-lab ps
```

Kiểm tra Redis sẵn sàng:

```bash
docker compose -p dd-ad-lab exec -T redis redis-cli PING
```

Kết quả `PONG` cho biết Redis trả lời từ bên trong container Redis. Nó chưa chứng minh Agent ở container khác kết nối được.

Lấy label của container Redis thực tế:

```bash
docker inspect \
  --format '{{index .Config.Labels "com.datadoghq.ad.checks"}}' \
  "$(docker compose -p dd-ad-lab ps -q redis)"
```

Đây là lệnh Bash, dùng command substitution để lấy đúng container ID của service. Nếu service chưa chạy hoặc có nhiều replica, xác định từng ID trước khi inspect thay vì gộp output thành một tên container.

Đọc chuỗi JSON nhận được và so sánh với template dự định. Tránh dump toàn bộ container inspect/environment để chia sẻ, vì các phần khác có thể chứa secret.

Ba trường hợp dễ phân biệt:

```text
Không có label: lỗi vị trí/triển khai/đối tượng container
Có label nhưng nội dung sai: lỗi cấu hình hoặc override
Có label đúng: chuyển sang kiểm tra Agent đọc và resolve
```

`compose config --quiet` không xác nhận mọi JSON bên trong labels hợp lệ với Agent. Docker có thể lưu một label chuỗi lỗi hoàn toàn bình thường; Agent mới là nơi phải hiểu nội dung template.

## 9. Kiểm tra cấu hình đã resolve trong Agent

Chạy:

```bash
docker compose -p dd-ad-lab exec -T datadog-agent agent version
docker compose -p dd-ad-lab exec -T datadog-agent agent configcheck -v
```

`configcheck -v` giúp xem cả templates chưa resolve và nguồn cấu hình. Tài liệu troubleshooting đưa ví dụ cấu hình đến từ Docker container labels cùng các cảnh báo unresolved. [Tài liệu Autodiscovery Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/autodiscovery/).

Tìm bằng chứng tương ứng:

| Điều cần tìm | Kỳ vọng của lab |
| --- | --- |
| Integration | `redisdb` |
| Provider/source | Có thể xác định template đến từ labels container |
| Host sau resolve | IP của container Redis trên đường Agent tiếp cận được |
| Port | 6379 |
| Tag lab | `autodiscovery_lab:labels_v2` |
| Warnings | Không có lỗi parse/resolve liên quan template này |

Output thay đổi theo version; không yêu cầu tên heading giống từng ký tự. Điều quan trọng là giải thích được cấu hình nào được tạo cho container nào.

Nếu vẫn thấy `%%host%%` ở phần unresolved, đừng chạy query backend rồi kết luận Datadog chưa ingest. Trước tiên kiểm tra container/runtime listener, điều kiện matching và biến không resolve được.

Một template đã resolve nhưng trỏ IP sai network cũng chưa đạt yêu cầu. Cấu hình cụ thể là bằng chứng để chẩn đoán kết nối, không phải bằng chứng kết nối thành công.

## 10. Kiểm tra check chạy và dữ liệu gửi đi

Chạy:

```bash
docker compose -p dd-ad-lab exec -T datadog-agent agent status
```

Trong thông tin checks, tìm `redisdb` và đọc instance, lần chạy, warnings/errors cùng số mẫu nếu có. Cần phân biệt:

- Không có check: template chưa được schedule hoặc integration chưa có.
- Có check nhưng lỗi: đã đi qua discovery, cần xử lý endpoint/auth/permission/schema.
- Check thành công: kiểm tra đường gửi và dữ liệu ở backend.

Một lỗi `connection refused` thường đưa việc điều tra về endpoint/listener/service readiness. Lỗi authentication đưa về credential/ACL. Không sửa JSON ngẫu nhiên khi bằng chứng đang cho thấy một lỗi mạng cụ thể.

Có thể phát thao tác thử nhỏ trên Redis lab:

```bash
docker compose -p dd-ad-lab exec -T redis redis-cli SET ad_lab_marker 1
docker compose -p dd-ad-lab exec -T redis redis-cli GET ad_lab_marker
```

Đây là thao tác trên Redis thử của bài học, không chạy trên Redis production. Các lệnh này giúp tạo một khoảng hoạt động biết trước; chúng không bảo đảm một metric trong UI phải bằng đúng số lệnh vừa gõ, vì Agent và các client khác cũng có thể gửi commands.

Ở Datadog, tìm một metric của Redis như `redis.net.clients`, lọc tag lab và xem dữ liệu mới:

```text
avg:redis.net.clients{autodiscovery_lab:labels_v2} by {host}
```

Metric này mô tả clients, không phải số request HTTP của `orders-api`. Nếu không thấy, kiểm tra tên metric và metadata thật, cửa sổ thời gian, organization/site và trạng thái submission. Có host/container CPU trong UI không thay thế bằng chứng Redis check đã gửi metric riêng.

## 11. Thử lỗi endpoint có kiểm soát

Một bài kiểm tra hữu ích là cho template sai đúng một yếu tố rồi quan sát lỗi thuộc giai đoạn nào. Trong project lab, đổi port trong label từ 6379 sang một cổng không có Redis listener, ví dụ 6380.

Áp lại container Redis mang label:

```bash
docker compose -p dd-ad-lab up -d --force-recreate redis
```

Sau khoảng thời gian discovery/collection cần thiết, kiểm tra:

```bash
docker compose -p dd-ad-lab exec -T datadog-agent agent configcheck -v
docker compose -p dd-ad-lab exec -T datadog-agent agent status
```

Kỳ vọng về mặt suy luận:

```text
Label vẫn là JSON hợp lệ
Template có thể resolve được
Endpoint resolved có port 6380
Check kết nối Redis không thành công
```

Không yêu cầu một thông điệp lỗi cố định vì runtime và thời điểm kết nối có thể khác. Mục tiêu là thấy “resolve được” không đồng nghĩa “check thành công”.

Khôi phục port 6379 trong label, recreate đúng service Redis rồi xác nhận check phục hồi và có điểm dữ liệu mới. Đừng chỉ mở lại graph còn giữ dữ liệu cũ và gọi đó là thành công sau sửa.

Bài thử này recreate Redis lab và có thể làm mất dữ liệu thử. Không áp dụng như một thao tác chẩn đoán tùy tiện cho service có trạng thái thực.

## 12. Label thay đổi phải được áp lên container mới

Sửa file Compose chỉ sửa nguồn khai báo. Container đang tồn tại vẫn có cấu hình/labels được gắn lúc tạo, cho tới khi được thay thế theo cơ chế triển khai.

Phân biệt:

| Thao tác | Điều xảy ra |
| --- | --- |
| Sửa JSON trong editor | File thay đổi, runtime chưa nhất thiết đổi |
| `docker restart` container cũ | Chạy lại cùng container với cấu hình labels cũ |
| Compose cập nhật/recreate service | Container mới nhận cấu hình khai báo hiện tại |
| Rebuild image có Dockerfile LABEL mới | Image mới có metadata mới; container cũ vẫn cần được thay |

Khi container mới thay thế container cũ, ID sẽ khác; IP có thể thay đổi. Autodiscovery phải gắn template vào container hiện tại và tạo endpoint phù hợp. Không dùng điều kiện “IP nhất định phải khác” làm tiêu chí test vì runtime có thể cấp lại địa chỉ.

Lưu bằng chứng trước/sau:

```text
Container ID
Label thực tế
Resolved endpoint
Nguồn cấu hình
Kết quả check
Metric mới và timestamp
```

Nếu muốn đổi label gắn từ Dockerfile, cần phân biệt build image và rollout container. Nếu gắn label ở Compose khi deploy, không nhất thiết phải rebuild application image chỉ để thay giá trị môi trường/tag.

## 13. Logs label là một cấu hình khác

Để chọn logs cho một container, có thể dùng label riêng:

```yaml
labels:
  com.datadoghq.ad.logs: >-
    [{"source":"redis","service":"orders-cache-lab"}]
```

Với stdout/stderr theo Docker log collection, đây là chỉ dẫn nguồn logs; nó không phải Redis metric check. Agent cần bật log collection và có đường đọc logs phù hợp log driver/mounts của môi trường. [Tài liệu Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

Lab cơ sở đang đặt `DD_LOGS_ENABLED=false`. Thêm logs label mà giữ Logs Agent tắt sẽ không tự sinh logs trong backend. Để mở rộng, làm theo cấu hình Docker log collection cho phiên bản/runtime đang dùng, áp lại Agent và chọn đúng nguồn thử.

Phân biệt ba đường file:

| Đường | Câu hỏi |
| --- | --- |
| stdout/stderr của container | Docker log driver lưu/đưa dữ liệu ở đâu? |
| File bên trong application container | Agent có mount đọc được file đó không? |
| Path trong logs config | Path nhìn từ Agent có đúng không? |

Không đặt `/var/log/app.log` vào label rồi mặc định Agent có thể đọc filesystem riêng của mọi container. Với file logs, cần chia sẻ đường dẫn phù hợp và gắn cấu hình đúng lifecycle.

Dùng một marker thử đã biết để xác minh logs, rồi xem source/service/timestamp và duplicate. Có label đúng cùng check metrics thành công chưa chứng minh logs đang được đọc.

## 14. Service tags không phải check templates

Các label sau phục vụ Unified Service Tagging:

```yaml
labels:
  com.datadoghq.tags.env: lab
  com.datadoghq.tags.service: orders-cache-lab
  com.datadoghq.tags.version: "7-lab"
```

Chúng giúp gắn metadata nhất quán cho telemetry được hỗ trợ. Với phần mềm bên thứ ba không dùng SDK Datadog, các Docker labels này có thể được dùng cho phần tagging liên quan. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

So sánh:

| Label family | Mục đích |
| --- | --- |
| `com.datadoghq.ad.checks` | Khai báo integration/check instances |
| `com.datadoghq.ad.logs` | Khai báo log collection cho container |
| `com.datadoghq.tags.*` | Nhận diện environment/service/version |
| Label nghiệp vụ tùy ý | Metadata Docker; việc đưa thành tag cần cơ chế phù hợp |

Một label tự đặt `team:platform` không mặc nhiên trở thành mọi loại Datadog tag ở mọi tín hiệu. Xác minh extraction và metadata thực tế trước khi viết query phụ thuộc nó.

Cũng không dùng Redis integration name `redisdb` làm tên service của mọi ứng dụng đang gọi Redis. Service tag cần thể hiện phạm vi bạn muốn quan sát, còn integration name chỉ định logic check.

Traces vẫn cần instrumentation và đường gửi APM riêng. Gắn service labels không tự tạo span hoặc tự theo dõi mọi request.

## 15. Credential trong template phải được quản lý riêng

Không ghi mật khẩu thật vào labels. Người có quyền inspect container hoặc đọc cấu hình triển khai có thể thấy metadata đó.

Ví dụ hình thức thêm credential vào instance:

```json
{
  "host": "%%host%%",
  "port": 6379,
  "password": "%%env_REDIS_PASSWORD%%"
}
```

Điểm dễ nhầm: biến `REDIS_PASSWORD` ở đây phải có trong môi trường mà Agent process nhìn thấy. Đặt một biến chỉ trên Redis container không tự truyền nó sang Agent. Cơ chế authentication của Redis cũng phải được cấu hình đúng riêng; label không thay mật khẩu của Redis server.

Env template giảm việc hardcode secret trong label, nhưng env vẫn là dữ liệu nhạy cảm có thể đọc bởi người có quyền phù hợp. Không coi nó là một ranh giới bảo mật đối với quản trị Docker.

Khi dùng secret backend, Datadog có cơ chế secrets management và tham chiếu theo backend/phiên bản hỗ trợ. Chọn cách được triển khai trong tổ chức, cấp quyền lấy secret và kiểm tra việc resolve; không sao chép một chuỗi tham chiếu mà chưa cấu hình backend. [Tài liệu Agent Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/).

Khi rotate credential, xác định tầng nào cập nhật giá trị và cần reload/recreate gì. Tiếp tục kiểm tra check authentication thành công, tránh chỉ xác nhận file secret đã đổi.

## 16. Tương thích label v1 và nhiều check

Các Agent cũ có bộ label v1 như:

```yaml
labels:
  com.datadoghq.ad.check_names: '["redisdb"]'
  com.datadoghq.ad.init_configs: '[{}]'
  com.datadoghq.ad.instances: '[{"host":"%%host%%","port":6379}]'
```

Đây là cú pháp khác với object v2 trong bài. Nếu phải duy trì bản cũ, dùng template đúng version và kiểm tra cách liên kết cấu hình khi có nhiều checks/instances. Không đổi một label đơn lẻ trong bộ v1 rồi coi đó là migration hoàn chỉnh.

Không gắn đồng thời cả bộ v1 và v2 cho cùng mục đích chỉ để hy vọng một bộ được đọc. Chọn một định dạng phù hợp Agent đang chạy và dùng diagnostics để chứng minh nguồn cấu hình có hiệu lực.

V2 có thể chứa nhiều integration keys hoặc nhiều instances khi cần. Chỉ làm vậy nếu container thực sự cung cấp các endpoint tương ứng và bạn giải thích được mỗi check đo gì. Hai instance cùng trỏ một Redis không tự trở thành hai replica; nó có thể chỉ là hai cách thu cùng nguồn.

Đừng dùng label để thay việc cài integration còn thiếu. Với integration không có trong image, cần image/installation phù hợp; với check cần filesystem/process access đặc thù, phải xem hướng dẫn hỗ trợ riêng.

## 17. Giới hạn phạm vi và tránh cấu hình trùng

Một Agent nhìn thấy nhiều container không có nghĩa phải tạo check cho tất cả. Quy tắc include/exclude của container discovery, nguồn templates và nhãn thực tế đều ảnh hưởng phạm vi thu.

Khi thiếu check, xem filters hiện hữu trước khi bổ sung template khác. Khi có nhiều dữ liệu hơn dự kiến, xem số resolved instances và nguồn provider trước khi giảm query bằng một phép trung bình có thể che duplicate.

Một bảng kiểm phạm vi hữu ích:

| Câu hỏi | Lý do |
| --- | --- |
| Có bao nhiêu Agent thu cùng host/service? | Xác định chủ sở hữu đường thu |
| Có bao nhiêu instance check cho endpoint này? | Phát hiện cấu hình lặp hoặc nhiều mục đích |
| Có default/file/label cùng integration? | Hiểu nguồn nào đang được schedule |
| Filter nào áp dụng cho container? | Giải thích container bị bỏ qua |
| Tag nào được tạo theo mỗi instance? | Viết query và quản lý series đúng |
| Template có được gắn sang môi trường khác? | Tránh credential/endpoint sai khi rollout |

Giữ tag lab ổn định như `autodiscovery_lab:labels_v2`. Không đặt timestamp, request ID hoặc user ID vào instance tags để tìm lần thử; các giá trị thay đổi liên tục có thể làm số series tăng mà không giúp quan sát dài hạn.

Với nhiều replica, cần biết mỗi endpoint được thu một lần theo thiết kế nào. Autodiscovery hỗ trợ tài nguyên động; nó không miễn yêu cầu thiết kế semantics và quyền sở hữu dữ liệu.

## 18. Lỗi thường gặp và bài thực hành hoàn chỉnh

| Triệu chứng | Hướng chẩn đoán |
| --- | --- |
| Không thấy labels trong inspect | Đúng container/project, vị trí `labels`, đã recreate chưa? |
| Docker có label nhưng Agent không có template | Runtime access, provider, filter và version |
| Có parse error | JSON bên trong chuỗi YAML và tên key |
| Template unresolved | Container matching, biến được hỗ trợ, metadata nguồn |
| Resolved nhưng connection refused | IP/port/listener/readiness/network |
| Authentication failed | Credential nhìn từ Agent, Redis auth/ACL |
| Có Redis metrics dù label sai | Default auto-configuration hoặc nguồn cấu hình khác |
| Metrics trùng hoặc khó giải thích | Agent/instance/provider/endpoint và tag |
| Có metrics nhưng không có logs | Logs Agent, nguồn, driver, mounts và logs label |
| Có service tag nhưng không có traces | Instrumentation/APM là đường cấu hình riêng |
| Sửa file nhưng vẫn dùng port cũ | Label runtime cũ, chưa recreate đúng service |
| Recreate xong query trống | Discovery delay, IP/identity mới, timeframe và submission |

Bài thực hành gồm bốn mốc:

1. Dùng Compose lab, kiểm tra label thực tế và cấu hình resolved đến từ labels.
2. Chứng minh Redis check chạy thành công và có metric mới mang tag lab.
3. Đổi sai port trong label, phân biệt lỗi check với lỗi parse/resolve, sau đó khôi phục.
4. Recreate Redis, đối chiếu container ID/endpoint và xác nhận dữ liệu tiếp tục đến mà không hardcode IP.

Dọn đúng project lab khi kết thúc. Nếu project chỉ chứa tài nguyên do bài này tạo, có thể dùng:

```bash
docker compose -p dd-ad-lab down
```

Không thêm tùy chọn xóa volumes hay dùng cleanup toàn Docker host nếu không có mục tiêu riêng. Trên project dùng chung, dừng/xóa đúng service thử thay vì áp lệnh dọn cả project.

Kết quả cần ghi lại là Agent version, container ID, label template, endpoint resolved, nguồn provider, kết quả check và một metric mới cùng thời gian. Không ghi credentials. Khi có đủ các bằng chứng đó, bạn có thể giải thích vì sao một container được giám sát và xác định đúng giai đoạn gặp lỗi khi dữ liệu biến mất.