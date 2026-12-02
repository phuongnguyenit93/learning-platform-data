# Đánh giá điều kiện sử dụng Compose cho dịch vụ trên một máy chủ

Docker Compose có thể giúp một nhóm triển khai ứng dụng nhiều container lên **một máy chủ** bằng một mô hình nhất quán: frontend, API, database, cache, queue, network, volume, biến môi trường, secrets và healthcheck đều được mô tả trong `compose.yaml`. Vận hành một stack nhỏ theo cách này có thể đơn giản hơn việc cài từng dịch vụ thủ công trên host: biết chính xác container nào thuộc ứng dụng, cách chúng kết nối và cách dựng lại khi cần.

Nhưng **“chạy được trên một máy chủ” không đồng nghĩa “đáp ứng mọi yêu cầu production”**. Nếu host mất điện, hỏng ổ đĩa hoặc bị cô lập khỏi mạng, toàn bộ container trên host đó có thể cùng ngừng phục vụ. Tăng `--scale api=3` trên cùng host không giải quyết được lỗi mất cả host. Healthcheck giúp phát hiện trạng thái service, nhưng một container bị `unhealthy` không tự được restart chỉ vì healthcheck thất bại. Named volume giúp dữ liệu tồn tại sau khi recreate container, nhưng không phải backup và không bảo vệ trước sự cố mất cả máy.

Bài học thuộc chương **Triển khai trên một host** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là đánh giá **khi nào Compose phù hợp**, khi nào cần bổ sung kiểm soát và khi nào nên chọn mô hình nhiều host hoặc dịch vụ được quản lý. Ta sẽ lập bảng quyết định dựa trên availability, RTO/RPO, tải, dữ liệu, bảo mật, giám sát, cập nhật và năng lực vận hành; sau đó thực hành một stack **Nginx + Python API + PostgreSQL** trên một Docker Engine, có hai network, secret file, named volume, healthcheck và smoke test.

> **Phạm vi:** các bước dưới đây là bài lab trên Docker host đơn lẻ. Cổng HTTP được bind vào `127.0.0.1`, không có TLS hay xác thực người dùng, vì vậy **không phải cấu hình production để công khai trực tiếp ra Internet**. Các chỉ số RTO/RPO và ngưỡng trong bảng ví dụ là tiêu chí minh họa để thảo luận với nhóm, không phải cam kết của Docker Compose.

## 1. Sau bài này, bạn làm được gì?

1. Phân biệt **Compose là công cụ mô hình hóa/điều phối trên Docker Engine** với một nền tảng tự động duy trì dịch vụ trên nhiều host.
2. Nêu điều kiện đủ để triển khai một dịch vụ **trên một host**: mức độ quan trọng, gián đoạn chấp nhận được, tài nguyên, dữ liệu, sao lưu, bảo mật, giám sát và trách nhiệm vận hành.
3. Giải thích các khái niệm **single point of failure (SPOF)**, **RTO**, **RPO**, tính khả dụng và miền sự cố.
4. Phân biệt restart container, recreate container, failover sang host khác và khôi phục dữ liệu từ backup.
5. Đánh giá các service nào có thể nằm cùng host và service nào nên dùng managed database/storage hoặc dịch vụ HA bên ngoài.
6. Thiết kế Compose với chỉ frontend công bố host port; API và database giao tiếp bằng **service DNS/cổng nội bộ** qua network phù hợp.
7. Dùng `depends_on: condition: service_healthy`, `restart: unless-stopped` và smoke test đúng mục đích mà không ngộ nhận chúng bảo đảm uptime.
8. Hiểu named volume, file-based Compose secrets, backup ngoài host, restore drill và giới hạn khi nâng phiên bản PostgreSQL.
9. Thiết kế triển khai có kiểm soát: preflight → kiểm tra image → backup → `up` → health/smoke → quan sát → rollback.
10. Lập **quyết định GO / GO có điều kiện / NO-GO** và ghi rõ bằng chứng, owner, rủi ro còn lại và phương án chuyển sang hệ thống phù hợp hơn.

## 2. Compose vận hành thế nào trên một host?

Một ứng dụng Compose là tập hợp các **service** và tài nguyên. Với:

```bash
docker compose -f compose.yaml up -d
```

Compose tạo hoặc cập nhật container, network và volume **trên Docker Engine mà CLI đang kết nối**. Thông thường, Docker Engine quản lý vòng đời container và thực thi chính sách restart; Compose CLI được dùng để áp dụng mô hình và thao tác vận hành.

```mermaid
flowchart TD
    O["Người vận hành / CI"] -->|"docker compose up -d"| E["Docker Engine trên Host A"]
    E --> F["frontend"]
    E --> A["api"]
    E --> D["database"]
    E --> V[("named volume")]
    H["Host A gặp sự cố"] -.-> F
    H -.-> A
    H -.-> D
```

**Điểm cần phân biệt:**

- Compose mô tả ứng dụng và điều khiển Docker Engine, nhưng **không tự biến một host thành nhiều host độc lập**.
- Service có thể có nhiều replica trên cùng Engine, nhưng **CPU, RAM, ổ đĩa, kernel và nguồn điện vẫn thuộc cùng host**.
- `docker compose up` không phải công cụ failover tự động sang một host mới khi host hiện tại chết.
- Named volume dùng driver `local` thông thường nằm trong phạm vi dữ liệu do Docker Engine/host quản lý. **Volume cùng tên trên một host khác không tự chứa cùng dữ liệu**.
- Compose network chỉ cung cấp kết nối và DNS phù hợp với mạng container; nó không phải firewall đầy đủ hay nền tảng zero-trust.
- Docker container restart policy xử lý một số lỗi tiến trình/daemon, **không phục hồi một máy chủ đã mất**.

### 2.1. Bốn mức sự cố không nên gộp làm một

| Mức sự cố | Ví dụ | Compose/Engine giúp được gì? | Cần thêm gì? |
| --- | --- | --- | --- |
| **Process** | API thoát exit code khác 0 | `restart: unless-stopped` có thể khởi chạy lại container theo chính sách | Log, alert, sửa lỗi, giới hạn vòng lặp restart |
| **Container/config** | Container lỗi sau update | `up` có thể recreate theo image/config, operator rollback reference | Smoke test, image đã duyệt, config/version control |
| **Dependency/data** | PostgreSQL hỏng dữ liệu hoặc mất volume | Compose có thể khởi động lại DB nhưng **không tạo lại dữ liệu đã mất** | Backup, restore, migration, kiểm tra toàn vẹn |
| **Host/zone** | Mất host, mất ổ đĩa, lỗi mạng rộng | Compose trên host đó không có nơi khác để chạy | Host dự phòng, dữ liệu/backup ngoài host, failover/orchestrator nếu cần |

Một câu trả lời “đã cấu hình `restart: always`” mới nói đến **một phần của sự cố tiến trình**, không giải quyết ba mức còn lại.

## 3. RTO, RPO và mức gián đoạn chấp nhận được

Trước khi chọn công cụ triển khai, cần hỏi **điều gì xảy ra nếu máy chủ không còn hoạt động**.

- **RTO (Recovery Time Objective):** thời gian tối đa mà tổ chức đặt mục tiêu khôi phục dịch vụ sau sự cố. Ví dụ, “có thể ngừng vài giờ” khác hoàn toàn “phải phục vụ lại trong vài phút”.
- **RPO (Recovery Point Objective):** lượng dữ liệu theo **thời gian** mà tổ chức chấp nhận có thể mất khi khôi phục. Ví dụ, backup mỗi ngày có thể không đáp ứng yêu cầu chỉ mất tối đa vài phút dữ liệu.
- **Availability/SLO:** mức độ dịch vụ được kỳ vọng có thể phục vụ yêu cầu theo giai đoạn đo; phải có monitoring và cách tính rõ.

**Quan trọng:** RTO/RPO là **mục tiêu cần được thiết kế và kiểm thử**, không phải thuộc tính được bảo đảm chỉ bằng cách đặt tên trong Compose YAML.

### 3.1. Vì sao một host vẫn có SPOF?

```mermaid
flowchart LR
    U["Người dùng"] --> H["Host A"]
    H --> F["frontend"]
    H --> A["api"]
    H --> D["db"]
    H --> V[("DB volume local")]
    X["Host A ngừng hoạt động"] -. "cả stack không phục vụ" .-> H
```

Nếu người dùng chỉ truy cập được Host A, khi Host A ngừng hoạt động thì ba replica API trên Host A **cùng mất khả năng phục vụ**. Nếu DB data volume cũng chỉ nằm trên Host A và không có backup ngoài host, mất host có thể đồng thời gây **downtime và mất dữ liệu**.

**Bài học:** nhiều container trên một host giúp tách tiến trình và nâng hiệu suất trong một số tình huống, nhưng không tạo **độc lập miền sự cố cấp host**.

### 3.2. Ví dụ suy luận RTO/RPO

Giả sử đội có một công cụ báo cáo nội bộ:

- Có thể chấp nhận dừng trong lúc bảo trì theo thông báo trước.
- Một host bị hỏng có thể được cấp lại rồi triển khai từ repository/registry.
- Dữ liệu quan trọng đã được sao lưu sang hệ thống độc lập.
- Đội đã kiểm tra thời gian restore và kết quả khớp RTO/RPO nội bộ.

Compose trên một host **có thể phù hợp** nếu các điều kiện khác cũng được đáp ứng.

Ngược lại, với hệ thống giao dịch liên tục:

- Không chấp nhận mất dịch vụ khi host hoặc ổ đĩa hỏng.
- Dữ liệu mới phải có mặt gần như tức thì tại nơi dự phòng.
- Cần failover tự động, triển khai không gián đoạn và khả năng chịu lỗi theo vùng.

**Một Compose project chỉ trên một host thường không đủ**. Có thể cần nền tảng đa host, managed database, replication và giải pháp ingress/failover được thiết kế cho yêu cầu đó. **Việc chuyển sang Kubernetes hay Swarm cũng không tự bảo đảm RTO/RPO** nếu data plane và storage vẫn có SPOF.

## 4. Bảng quyết định: GO, GO có điều kiện hay NO-GO?

Đánh giá từng khía cạnh theo **hậu quả khi mất cả host**, không dựa trên việc file Compose có khởi động được hay không.

| Tiêu chí | GO: thuận lợi cho một host | GO có điều kiện | NO-GO nếu không đổi kiến trúc |
| --- | --- | --- | --- |
| Mức độ quan trọng | Công cụ nội bộ, staging, dịch vụ nhỏ có thể ngừng khi bảo trì | Dịch vụ cho khách hàng nhưng chấp nhận downtime theo cửa sổ | Hệ thống cần chịu lỗi host tự động/không được ngừng |
| RTO | Thời gian khôi phục thủ công đã thử phù hợp mục tiêu | Chưa diễn tập nhưng có kế hoạch và nguồn lực | RTO ngắn hơn khả năng cấp host/restore thực tế |
| RPO | Dữ liệu có thể tái tạo hoặc backup ngoài host đủ thường xuyên | Backup có nhưng chưa kiểm tra restore | Mất host có thể làm mất dữ liệu không chấp nhận được |
| Tải và tăng trưởng | CPU/RAM/IOPS có dự phòng, dự báo được | Tải tăng theo mùa hoặc cần scale có kế hoạch | Cần phân tán nhiều host để đáp ứng throughput |
| Dữ liệu bền vững | Volume/DB có ownership, backup và quy trình nâng version | Dữ liệu nằm trong volume local, backup chưa chuẩn hóa | Không có backup/restore cho dữ liệu quan trọng |
| Triển khai/cập nhật | Chấp nhận restart ngắn và bảo trì có lịch | Cần kiểm soát downtime, có kế hoạch rollback | Yêu cầu zero-downtime/rolling deploy với nhiều failure domains |
| Bảo mật | Có firewall, TLS ingress, secrets/patching và phân quyền | Thiếu vài kiểm soát nhưng có owner/thời hạn sửa | Cần isolation hoặc tiêu chuẩn mà host hiện tại không đáp ứng |
| Giám sát/phản ứng | Có metrics, log, alert và người trực | Có log nhưng thiếu alert/diễn tập | Sự cố nghiêm trọng không có người/quy trình xử lý |
| Năng lực vận hành | Đội có thể quản lý Engine, OS, backup và restore | Phụ thuộc một người, tài liệu chưa đầy đủ | Không có owner cho host, dữ liệu và incident response |
| Phụ thuộc ngoài | Dịch vụ ngoài host có SLA và phương án khi lỗi | DNS/TLS/email/registry phụ thuộc thủ công | Một external dependency làm hỏng yêu cầu cốt lõi mà không có giảm thiểu |

### 4.1. Không tính “điểm trung bình” cho rủi ro nghiêm trọng

Nếu tải thấp và Compose dễ vận hành, nhưng **mất dữ liệu giao dịch là không chấp nhận được trong khi backup chưa tồn tại**, bài đánh giá vẫn phải **NO-GO** cho triển khai chứa dữ liệu đó. Một tiêu chí chặn nghiêm trọng không thể được bù bằng nhiều tiêu chí dễ.

Mẫu biên bản quyết định:

```text
Ứng dụng: [tên hệ thống]
Phạm vi: production / internal / staging / CI
Decision: GO / CONDITIONAL GO / NO-GO
RTO mục tiêu: [mục tiêu được chủ hệ thống phê duyệt]
RPO mục tiêu: [mục tiêu được chủ dữ liệu phê duyệt]
Single-host failure impact: [điều xảy ra khi Host A chết]
Backup location: [hệ thống độc lập với host]
Restore drill: [ngày, kết quả, thời gian thực tế]
Security controls: [TLS, firewall, secrets, access, patching]
Deploy/rollback: [ai vận hành, kiểm tra nào bắt buộc]
Owner: [đội chịu trách nhiệm]
Risks accepted: [rủi ro, người chấp thuận, hạn xem xét lại]
Exit criteria: [khi nào buộc chuyển kiến trúc]
```

**Lưu ý:** các trường trong ngoặc là chỗ điền thông tin của dự án, không phải dữ liệu đã được kiểm chứng.

## 5. Khi nào Compose trên một host là lựa chọn hợp lý?

Các trường hợp thường phù hợp:

1. **Môi trường phát triển và kiểm thử tích hợp:** cần stack tái tạo nhanh từ một repository, test chạy xong có thể xóa container; dữ liệu thử nghiệm được quản lý rõ.
2. **Staging hoặc demo nội bộ:** người dùng hạn chế, thời gian gián đoạn chấp nhận được, không có dữ liệu không thể thay thế.
3. **Ứng dụng nội bộ nhỏ:** ít service, một host có dự phòng tài nguyên, có backup ngoài host, người vận hành và kế hoạch khôi phục.
4. **Dịch vụ web nhỏ với giới hạn downtime được chấp nhận:** có HTTPS ingress, logging/metrics, image update, backup và quy trình rollback; chấp nhận host vẫn là SPOF.
5. **Edge hoặc on-premise tại một địa điểm:** bản chất hạ tầng chỉ có một máy; cần ghi rõ chính sách phục hồi và phương án đồng bộ dữ liệu ra vị trí khác khi có thể.

Một cấu hình Compose có thể phục vụ production trong phạm vi phù hợp, nhưng **độ tin cậy đến từ cả hệ thống vận hành**, không chỉ dòng `restart: unless-stopped`.

### 5.1. Những điều kiện phải hoàn thành trước khi GO

- Xác định rõ service nào cần chạy và chỉ publish cổng thật sự cần.
- Có phân tách cấu hình giữa dev/test và production, không commit secret vào Git.
- Image và dependencies từ nguồn được đánh giá, có quy trình scan/patch và rollback.
- Database và ứng dụng có named volumes/mounts đúng mục đích; backup ra **nơi khác host**.
- Đã thử **restore** và đo thời gian thực tế.
- Có healthcheck, smoke test, log rotation, metrics/alert và runbook xử lý khi host mất.
- Có quyền truy cập máy chủ an toàn, phương án cập nhật OS/Engine và biết Docker context đang sử dụng.
- Thống nhất ai chịu trách nhiệm duy trì máy, DNS, TLS certificate, firewall, dữ liệu và xử lý sự cố.

## 6. Những yêu cầu khiến một host không còn đủ

| Yêu cầu | Vì sao Compose trên một host chưa đáp ứng | Hướng đánh giá |
| --- | --- | --- |
| Tự động tiếp tục phục vụ khi host chết | Không có host thứ hai để chuyển workload | Multi-host orchestration, ingress failover và replicated data |
| Chịu lỗi cả zone/region | Tất cả service trên cùng failure domain | Triển khai đa vùng/đa khu vực theo RTO/RPO |
| Thực sự zero downtime khi thay image API | Recreate container đơn lẻ có thể gây gián đoạn | Nhiều replica và load balancer với chiến lược rollout phù hợp |
| Database HA | Named volume local không tự replication | Managed DB hoặc replication/failover đúng sản phẩm |
| Tự mở rộng tài nguyên qua nhiều host | `--scale` tăng container trên host hiện tại | Scheduler đa host/managed platform |
| Nhiều team không tin cậy dùng chung Docker Engine | Quyền truy cập daemon rất mạnh, project name không là security boundary | Runner/VM/host riêng và IAM |
| Dịch vụ đòi SLA nghiêm ngặt mà không có đội vận hành | Thiếu phản ứng khi sự cố host/datastore | Managed service hoặc đầu tư SRE/on-call |

Không cần lập tức chuyển toàn bộ hệ thống khi một yêu cầu xuất hiện. Có thể tách **database và backup** sang dịch vụ được quản lý trước, trong khi frontend/API vẫn chạy Compose trên một host nếu yêu cầu downtime cho frontend/API cho phép.

## 7. Thiết kế một host có kiểm soát: network, volume và secrets

Một cấu trúc phổ biến:

```mermaid
flowchart LR
    B["Trình duyệt hoặc reverse proxy ngoài"] -->|"HTTPS ở điểm vào thích hợp"| I["Ingress"]
    I -->|"HTTP nội bộ"| F["frontend / Nginx"]
    F -->|"app:8000 trên edge"| A["Python API"]
    A -->|"db:5432 trên backend"| D[("PostgreSQL")]
    D --> V[("named volume pg-data")]
    O["Backup job"] -. "snapshot/pg_dump theo quy trình" .-> D
    O --> R[("Kho backup ngoài host")]
```

Sơ đồ bao gồm **một thành phần ingress TLS** theo mục tiêu production, nhưng lab sẽ chỉ triển khai frontend bind vào **loopback** để giảm rủi ro. Với hệ thống công khai, ingress có thể là reverse proxy được cấu hình HTTPS trên chính host hoặc load balancer bên ngoài; phải thiết kế DNS, chứng chỉ, firewall và redirect HTTP/HTTPS riêng.

### 7.1. Hai Docker network có vai trò khác nhau

- **`edge`:** frontend và API cùng tham gia để Nginx proxy HTTP.
- **`backend`:** API và PostgreSQL cùng tham gia để gọi database; database không cần thuộc network `edge`.

API nối hai mạng, nhưng browser bên ngoài **không tự truy cập được** service DNS `app` hoặc `db`. Trình duyệt chỉ gọi host/ingress; Nginx mới gọi `http://app:8000`.

### 7.2. Chỉ frontend publish host port

```yaml
ports:
  - "127.0.0.1:8080:80"
```

Đây là host port **8080** trên loopback tới container port **80**, phù hợp lab. Nếu bạn dùng `"8080:80"` trên một số cấu hình, Docker có thể publish tới nhiều host interface hơn ý định. Muốn phục vụ người dùng ngoài host phải thiết kế **điểm vào TLS và firewall có chủ đích**, không chỉ đổi `127.0.0.1` thành `0.0.0.0` rồi coi là production-ready.

PostgreSQL trong lab **không khai `ports`**. API dùng `db:5432` trên network `backend` mà không cần cổng database mở ra host.

### 7.3. Named volume không phải bản sao dự phòng

```yaml
services:
  db:
    volumes:
      - pg-data:/var/lib/postgresql/data

volumes:
  pg-data:
```

Volume giúp dữ liệu PostgreSQL tồn tại sau việc **recreate container** hoặc `docker compose down` thông thường. Nhưng volume vẫn có thể mất do ổ đĩa/host hỏng, thao tác xóa nhầm, lỗi operator hoặc ransomware. Muốn giảm mất dữ liệu phải có **backup/replication đúng cách**, tốt nhất lưu ở hệ thống độc lập với host cùng quy trình restore đã thử.

### 7.4. Compose secret file có giới hạn

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Secret dạng file giúp tránh viết trực tiếp mật khẩu vào `environment` của ứng dụng. Với **local Docker Compose**, dữ liệu gốc vẫn nằm trong file host được Compose mount vào container; nó **không tự mã hóa toàn bộ secret trên disk**, không thay thế một secret manager, và không tự rotation credential trong PostgreSQL.

Nếu database đã khởi tạo volume với một mật khẩu, **chỉ sửa file secret không tự thay role password** trong database. Rotation cần thao tác tại database và cập nhật client theo quy trình, không xóa volume để “nạp lại mật khẩu”.

## 8. Lab đầy đủ: triển khai Nginx + Python API + PostgreSQL trên một host

Mục tiêu lab:

- Triển khai đúng **một project Compose** có frontend, API, database.
- Chỉ mở HTTP trên `127.0.0.1:8080`; database ở network backend nội bộ.
- Dùng file secret để cấp PostgreSQL password cho DB và API.
- Dùng healthcheck và `depends_on` để kiểm tra điều kiện khởi động.
- Tạo API có lệnh đọc và tăng bộ đếm được lưu vào PostgreSQL; dữ liệu phải còn khi `down` rồi `up` với **cùng project name**.
- Dùng container smoke test một lần, không nhầm `healthy` với end-to-end test.
- Thực hành xử lý DB tạm dừng, tái tạo API và quan sát hậu quả của single-host dependency.

**Lưu ý:** bài không mở dịch vụ ra Internet và không cung cấp phương án backup production tự động. Những bước đó cần quyết định riêng theo tổ chức.

### 8.1. Tạo cấu trúc thư mục

Trong một thư mục trống mang tên `single-host-lab`:

```text
single-host-lab/
├── compose.yaml
├── .gitignore
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── init.sql
├── nginx/
│   └── default.conf
├── site/
│   └── index.html
└── secrets/
    └── db_password.txt
```

Bài sử dụng các đường dẫn tương đối theo thư mục chứa `compose.yaml`. Không tạo thêm file trống tên `app.py` ở vị trí sai rồi thử bằng `down -v`; hãy kiểm tra cấu trúc trước khi chạy.

Tạo `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
__pycache__/
*.pyc
```

Tạo `secrets/db_password.txt` với **mật khẩu chỉ dành cho lab**:

```text
single-host-lab-password-not-real
```

Trên shell POSIX có thể dùng:

```bash
mkdir -p app db nginx site secrets
printf 'single-host-lab-password-not-real\n' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Trên Windows, tạo file bằng editor và quản lý quyền truy cập phù hợp. **Không commit file này**. `.gitignore` không thu hồi được secret nếu secret từng bị commit; phải xử lý Git history/rotation theo quy trình của tổ chức.

### 8.2. Khởi tạo bảng dữ liệu PostgreSQL

Tạo `db/init.sql`:

```sql
CREATE TABLE IF NOT EXISTS counters (
    name  TEXT PRIMARY KEY,
    value BIGINT NOT NULL DEFAULT 0
);

INSERT INTO counters (name, value)
VALUES ('visits', 0)
ON CONFLICT (name) DO NOTHING;
```

Bộ đếm được dùng để chứng minh dữ liệu lưu ở **PostgreSQL named volume**. Lệnh `UPDATE ... SET value=value+1` sau này dùng atomic update do DB quản lý, tránh ví dụ lost update kiểu đọc/ghi file text không khóa.

**Quan trọng:** file trong `/docker-entrypoint-initdb.d/` của image PostgreSQL chỉ chạy trong lần **khởi tạo cluster mới trên data directory trống**. Khi volume đã có dữ liệu, sửa `init.sql` không tự áp dụng migration. Với môi trường thật, dùng công cụ migration có phiên bản và kế hoạch backup/rollback.

### 8.3. Tạo ứng dụng Python API

Tạo `app/requirements.txt`:

```text
psycopg[binary]>=3.2,<4
```

Đây là version range phù hợp cho lab nhưng **không khóa dependency chính xác**. Với release cần tái tạo và bảo mật, dùng lock file/immutable artifact, quét CVE và cập nhật có kiểm soát.

Tạo `app/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py

RUN useradd --create-home --uid 10001 appuser
USER appuser

CMD ["python", "-u", "/app/app.py"]
```

Dockerfile tạo một user không phải root cho ứng dụng. Image vẫn cần được đánh giá nguồn, pin digest và quét phụ thuộc nếu triển khai nghiêm túc. Bài lab không tự cấp root/privileged cho API.

Tạo `app/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg


def open_db():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=Path("/run/secrets/db_password").read_text().strip(),
        connect_timeout=3,
    )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            if self.path == "/health":
                # Kiểm tra cả kết nối DB và bảng nghiệp vụ.
                with open_db() as db:
                    db.execute("SELECT value FROM counters WHERE name = 'visits'")
                self.send_json(200, {"status": "ready"})
                return

            if self.path == "/visits":
                with open_db() as db:
                    row = db.execute(
                        "SELECT value FROM counters WHERE name = 'visits'"
                    ).fetchone()
                if row is None:
                    self.send_json(503, {"error": "missing_counter"})
                    return
                self.send_json(200, {"visits": row[0]})
                return

            self.send_json(404, {"error": "not_found"})
        except Exception as error:
            print("get-failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def do_POST(self):
        if self.path != "/visits":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            # UPDATE là thao tác ghi được PostgreSQL điều phối.
            with open_db() as db:
                row = db.execute(
                    "UPDATE counters SET value = value + 1 "
                    "WHERE name = 'visits' RETURNING value"
                ).fetchone()
            if row is None:
                self.send_json(503, {"error": "missing_counter"})
                return
            self.send_json(200, {"visits": row[0]})
        except Exception as error:
            print("post-failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def log_message(self, fmt, *args):
        # Không in HTTP header, secret hoặc nội dung nhạy cảm.
        print("request-handled", flush=True)


print("api-listening-on-8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Đọc các endpoint:**

| Endpoint API | Phương thức | Ý nghĩa |
| --- | --- | --- |
| `/health` | GET | Kiểm tra kết nối DB và bảng `counters`, trả 200/503 |
| `/visits` | GET | Đọc giá trị hiện lưu trong PostgreSQL |
| `/visits` | POST | Tăng bộ đếm bằng một thao tác SQL atomic |
| Đường dẫn khác | GET/POST | Trả 404 |

**GET không làm thay đổi dữ liệu.** Ta dùng POST cho việc tăng bộ đếm để tránh mẫu API gây side effect ngoài ý muốn mỗi lần trình duyệt, crawler hoặc healthcheck đọc trang.

**Giới hạn an toàn:** endpoint POST không xác thực vì phục vụ lab loopback. Đừng chuyển trực tiếp ra mạng công khai. Với production cần auth, rate limit, giới hạn request, TLS và giám sát ứng dụng phù hợp.

### 8.4. Frontend Nginx làm reverse proxy

Tạo `nginx/default.conf`:

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://app:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Với `location /api/` và `proxy_pass http://app:8000/;`, Nginx chuyển request `/api/visits` thành `/visits` ở API. Browser gọi **cùng origin** `127.0.0.1:8080`, còn hostname Compose `app` chỉ được Nginx trong Docker network phân giải.

Tạo `site/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Single-host Compose lab</title>
</head>
<body>
  <h1>Single-host Compose lab</h1>
  <button id="read" type="button">Đọc bộ đếm</button>
  <button id="add" type="button">Tăng bộ đếm</button>
  <p id="result">Chưa đọc dữ liệu.</p>

  <script>
    const output = document.getElementById("result");

    async function call(method) {
      try {
        const response = await fetch("/api/visits", {method});
        if (!response.ok) throw new Error("HTTP " + response.status);
        const result = await response.json();
        output.textContent = "Giá trị: " + result.visits;
      } catch (error) {
        output.textContent = "Lỗi: " + error.message;
      }
    }

    document.getElementById("read").onclick = () => call("GET");
    document.getElementById("add").onclick = () => call("POST");
    call("GET");
  </script>
</body>
</html>
```

JavaScript dùng `textContent` thay vì chèn HTML từ response và không hard-code host IP của API. Ứng dụng thật còn cần content security policy, authentication và bảo vệ CSRF theo thiết kế session nếu có.

### 8.5. File compose.yaml hoàn chỉnh

Tạo `compose.yaml` tại thư mục gốc lab:

```yaml
name: single-host-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg-data:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/01-init.sql:ro
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: unless-stopped
    stop_grace_period: 30s
    mem_limit: 512m

  app:
    build:
      context: ./app
    image: single-host-lab-api:local
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
    secrets:
      - db_password
    networks:
      - edge
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 10s
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    restart: unless-stopped
    mem_limit: 256m
    pids_limit: 128

  frontend:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    networks:
      - edge
    depends_on:
      app:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 10
    restart: unless-stopped
    mem_limit: 128m

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    networks:
      - edge
    depends_on:
      frontend:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import Request, urlopen

        base = "http://frontend:80"

        def request(path, method="GET"):
            data = b"" if method == "POST" else None
            with urlopen(
                Request(base + path, data=data, method=method),
                timeout=5
            ) as response:
                assert response.status == 200
                return json.load(response)

        assert request("/api/health")["status"] == "ready"
        before = request("/api/visits")["visits"]
        after = request("/api/visits", "POST")["visits"]
        observed = request("/api/visits")["visits"]

        assert after == before + 1, (before, after)
        assert observed == after, (observed, after)
        print("single-host-smoke: PASS", flush=True)

networks:
  edge:
  backend:
    internal: true

volumes:
  pg-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 8.6. Cách các khai báo liên hệ với quyết định một host

| Cấu hình | Ý nghĩa | Điều nó không bảo đảm |
| --- | --- | --- |
| `name: single-host-lab` | Định danh nhóm tài nguyên Compose | Không tách quyền bảo mật giữa nhiều tenant |
| `frontend.ports` bind loopback | Chỉ mở HTTP lab tới host local | Không tự cấu hình HTTPS/ingress công khai |
| `edge` và `backend` | Hạn chế kết nối theo mạng Compose | Không thay authorization/TLS |
| `backend.internal: true` | Mạng backend hạn chế kết nối ngoại vi theo Docker | API vẫn kết nối `edge`; không có zero-trust |
| `pg-data:/var/lib/postgresql/data` | Giữ cluster DB sau recreate/down | Không bảo vệ khỏi hỏng host/volume |
| `secrets.db_password` | Cấp mật khẩu dạng file trong container | Không tự mã hóa host file hay rotation DB |
| `depends_on: service_healthy` | Chờ dependency tại startup | Không tự failover khi DB mất kết nối về sau |
| `restart: unless-stopped` | Chính sách restart container khi điều kiện phù hợp | Không chữa `unhealthy` khi PID 1 còn sống; không cứu host chết |
| `read_only` + `tmpfs` ở app | Hạn chế ghi root filesystem, cung cấp `/tmp` | Không thay scan image, auth hoặc dữ liệu DB |
| `mem_limit`, `pids_limit` | Giới hạn tài nguyên mỗi container theo khả năng Engine | Không thêm RAM/CPU cho host |
| `smoke` thuộc profile test | Chạy integration test theo yêu cầu | Không là hệ thống giám sát/alert 24/7 |

**Lưu ý:** `image: single-host-lab-api:local` là tag dễ dùng cho lab nhưng **không phải định danh release bất biến**. Trên máy chủ chạy nhiều project/CI, mutable tag có thể bị ghi đè. Với triển khai thực tế, publish image đã scan dưới digest/immutable reference được quản lý.

### 8.7. Kiểm tra cấu hình và Docker context

Trước khi tạo container:

```bash
docker version
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Kỳ vọng Docker Engine hoạt động và mô hình Compose hợp lệ.

**Kiểm tra Docker context rất quan trọng:** một terminal có thể đang trỏ tới Docker daemon **khác** (remote host hoặc Docker Desktop context khác). Chạy `down -v` hay `up` trên sai daemon có thể gây hậu quả đáng kể. Trên host thật, xác nhận **hostname/server**, project ID và credentials trước bước deploy.

Nếu `config --quiet` thất bại vì thiếu file secret hoặc mount, **tạo đúng file đầu vào**. Không đổi `volumes` hoặc xóa DB data để che lỗi.

### 8.8. Build và khởi động có chờ sức khỏe

```bash
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
```

- `--build` build API từ `app/Dockerfile`.
- `-d` chạy nền.
- `--wait` chờ trạng thái running/healthy theo cơ chế Compose.
- `--wait-timeout 180` là thời hạn chờ CLI, **không phải cam kết** startup tối đa 180 giây của mọi máy.

Nếu plugin Compose cũ chưa hỗ trợ `--wait`, có thể chạy `up -d --build` và quan sát `ps` cùng smoke test. Không dùng một khoảng `sleep` cố định để thay toàn bộ readiness.

Kỳ vọng:

```text
db          running (healthy)
app         running (healthy)
frontend    running (healthy)
```

Output thực tế có thể khác về format/tên/port. `smoke` không được khởi động mặc định do gắn profile `test`.

### 8.9. Kiểm tra HTTP từ host và service-to-service

Từ host:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS http://127.0.0.1:8080/api/visits
```

Với PowerShell, dùng `curl.exe` nếu `curl` là alias. Kết quả health mong đợi:

```json
{"status": "ready"}
```

Ban đầu bộ đếm thường là:

```json
{"visits": 0}
```

Tăng bộ đếm:

```bash
curl -fsS -X POST http://127.0.0.1:8080/api/visits
curl -fsS http://127.0.0.1:8080/api/visits
```

Kết quả minh họa:

```json
{"visits": 1}
```

Giá trị thực phụ thuộc bạn đã chạy POST bao nhiêu lần. Đây là bằng chứng đường đi **host → Nginx → app → PostgreSQL** hoạt động.

Để kiểm tra PostgreSQL nội bộ, không cần publish cổng 5432:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT name, value FROM counters;"
```

Trên PowerShell, đặt lệnh trên một dòng nếu không dùng cú pháp xuống dòng tương thích.

### 8.10. Chạy container smoke test độc lập

```bash
docker compose run --rm smoke
```

Kết quả mong đợi:

```text
single-host-smoke: PASS
```

Test gọi frontend bằng hostname Compose `frontend:80` trên network `edge`, sau đó kiểm tra API + database qua GET/POST. Container smoke được xóa sau khi chạy thành công. Nếu đang có người dùng khác tăng counter đồng thời, phép so sánh chính xác `observed == after` có thể bị ảnh hưởng; lab giả định môi trường **riêng, không có traffic cạnh tranh**.

**Phân biệt:**

- `frontend healthy` chỉ xác nhận Nginx phục vụ HTTP theo probe.
- `app healthy` kiểm tra app và DB theo endpoint của app.
- Smoke test kiểm tra **cả chuỗi chức năng** có dữ liệu ghi/đọc.
- Không một phép thử này chứng minh host sẽ tự chuyển sang máy khác khi mất điện.

### 8.11. Kiểm chứng dữ liệu bền vững qua down/up

Sau khi tăng bộ đếm, ghi lại giá trị:

```bash
docker compose exec db psql -U app -d appdb \
  -At -c "SELECT value FROM counters WHERE name = 'visits';"
```

Dọn container và network **nhưng giữ named volume**:

```bash
docker compose down
```

Dựng lại:

```bash
docker compose up -d --build --wait
docker compose exec db psql -U app -d appdb \
  -At -c "SELECT value FROM counters WHERE name = 'visits';"
```

**Kỳ vọng:** bộ đếm vẫn có giá trị trước khi `down`, miễn cùng project/Engine, volume còn tồn tại và database đã dừng/ghi dữ liệu bình thường.

Không dùng `docker compose down -v` để thực hiện phép thử này. `-v` có thể xóa named volume `pg-data`; đó là thao tác **reset dữ liệu**, không phải cập nhật container.

### 8.12. Kiểm tra thời điểm dependency lỗi

Chỉ trên **project lab disposable**:

```bash
docker compose stop db
docker compose ps -a
curl -i http://127.0.0.1:8080/api/health
```

Khi PostgreSQL bị dừng, API có thể trả **503** (hoặc request lỗi tùy trạng thái). Dù `frontend` container còn chạy, ứng dụng không còn hoạt động end-to-end.

Khởi động DB lại:

```bash
docker compose start db
docker compose ps
docker compose run --rm smoke
```

Nếu smoke fail ngay sau khi start, kiểm tra DB đã healthy và ứng dụng đã phục hồi kết nối chưa. Đây là phép thử cho **khả năng chịu lỗi dependency**, không phải HA cấp host. Đừng dùng phép thử này trên production khi chưa có cửa sổ bảo trì và chấp thuận.

### 8.13. Dọn lab đúng cách

Nếu cần giữ dữ liệu test để lần sau tiếp tục:

```bash
docker compose down
```

Chỉ khi **chắc chắn đây là volume lab không có dữ liệu cần giữ**:

```bash
# CẢNH BÁO: chỉ dùng khi chủ động muốn xóa database lab.
docker compose down -v
```

`down -v` có thể xóa `pg-data` cùng dữ liệu trong đó. Nó không phải phương án backup, rollback hay migration, và không nên đưa vào script dọn production mặc định.

## 9. Từ lab tới host thật: các điều kiện bắt buộc

Chạy lab thành công mới chứng minh **mô hình service hoạt động ở điều kiện bình thường**. Trên máy chủ phục vụ người dùng, cần chuẩn hóa thêm hạ tầng và quy trình.

### 9.1. Host và Docker Engine

- Hệ điều hành còn được hỗ trợ và có kế hoạch vá bảo mật.
- Docker Engine/Compose plugin được quản lý phiên bản; cập nhật có cửa sổ và kế hoạch rollback.
- Docker service khởi động theo OS khi phù hợp; biết ai quản lý restart sau reboot.
- Dung lượng ổ đĩa, inode, RAM/CPU, IOPS và network được theo dõi; có ngưỡng cảnh báo.
- Không để nhiều nhóm không tin cậy truy cập chung Docker socket/daemon.
- Hạn chế SSH, xác thực đa yếu tố theo khả năng tổ chức, quyền sudo, firewall và audit log.
- Thư mục deploy/config/secrets được đặt quyền và backup đúng phạm vi.

**Docker group và Docker socket mang quyền rất mạnh.** Không cấp quyền daemon cho một tài khoản chỉ vì cần “xem log” nếu có cách cấp quyền vận hành hạn chế hơn.

### 9.2. Ingress và TLS

Bài lab chỉ bind `127.0.0.1:8080`. Khi dịch vụ có người dùng ngoài host:

1. Xác định domain và DNS hướng về ingress thích hợp.
2. Cấp và gia hạn TLS certificate tự động/được giám sát.
3. Quyết định TLS kết thúc ở load balancer ngoài hay reverse proxy trên host.
4. Chỉ publish những cổng cần thiết như 443, xử lý 80/redirect theo chính sách.
5. Cấu hình firewall/allowlist/rate limits và xác thực ứng dụng.
6. Ghi nhận ai chịu trách nhiệm chứng chỉ và cách ứng phó khi chứng chỉ hết hạn.

**Không coi HTTP trả 200 trên loopback là bằng chứng endpoint Internet an toàn.** Một dịch vụ không auth như API trong lab chỉ được phép phục vụ trong môi trường kiểm soát.

### 9.3. Secrets và cấu hình môi trường

- Tách config không nhạy cảm khỏi secret; không commit mật khẩu vào Compose YAML hay `.env`.
- Với local Compose secrets dựa file, bảo vệ file gốc trên host và quyền truy cập Docker daemon.
- Dùng secret manager nếu tổ chức yêu cầu cấp phát, audit, rotation và thu hồi.
- Không in `docker compose config` đầy đủ vào CI log nếu có giá trị nhạy cảm đã nội suy.
- Không đưa private key vào image layer, Dockerfile `ARG` hay stdout.
- Việc đổi file secret có thể cần recreate container và **đổi credential tại authority**; restart container không thay mật khẩu trong database.

### 9.4. Image và build

- Sử dụng image từ publisher đã xác minh; cân nhắc digest pin, SBOM, quét CVE và chính sách cập nhật.
- Tách build khỏi deploy nếu cần reproducibility: CI build/scan/test rồi publish immutable artifact.
- Một host production không nhất thiết nên `docker compose up --build` từ source tùy ý; thường nên dùng image đã được kiểm tra.
- Giữ image/digest trước để có thể rollback; không chỉ dùng mutable `latest`.
- Theo dõi bảo trì PostgreSQL major/minor, extension và tương thích data directory trước khi nâng.

### 9.5. Dữ liệu và disk

- Named volume có đường dẫn ownership rõ và được kiểm kê.
- Có backup ngoài host, retention, bảo vệ quyền và mã hóa theo chính sách.
- Đã diễn tập restore, kiểm tra dữ liệu ở ứng dụng, không chỉ kiểm tra “có file backup”.
- Có kế hoạch khi host disk đầy, filesystem lỗi hoặc volume bị xóa nhầm.
- Không dùng `docker volume prune` hoặc `docker system prune` trong lịch dọn định kỳ mà không kiểm soát phạm vi.
- Với database, dùng cơ chế backup nhất quán của DB; **không đơn giản copy một thư mục đang có PostgreSQL ghi hoạt động** rồi mặc định đó là bản backup dùng được.

## 10. Thiết kế backup, restore và mục tiêu dữ liệu

### 10.1. Backup phải nằm ngoài miền sự cố của host

```mermaid
flowchart LR
    H["Host A"] --> D[("PostgreSQL + volume local")]
    D --> P["pg_dump / backup job"]
    P --> R[("Backup storage độc lập")]
    R --> N["Host B phục hồi"]
    N --> T["Restore test + application verification"]
```

**Sai lầm dễ gặp:** lưu `backup.sql` vào một thư mục khác **trên cùng ổ đĩa Host A** rồi gọi là đã có DR plan. Nếu Host A mất ổ đĩa, cả dữ liệu và file backup có thể mất cùng lúc.

Backup ngoài host cần có:
- Lịch phù hợp mục tiêu RPO.
- Kiểm soát quyền đọc/ghi/xóa, mã hóa và khóa.
- Retention/versioning, cảnh báo backup fail.
- Kiểm tra restore định kỳ trên **môi trường độc lập**.
- Tài liệu thời gian phục hồi thực tế so với RTO.
- Quy trình xác nhận ứng dụng sau restore (schema, row counts, chức năng quan trọng).

### 10.2. Ví dụ backup logic PostgreSQL cho lab

Trên **shell POSIX** tại thư mục lab, khi DB đang healthy:

```bash
mkdir -p backups
docker compose exec -T db pg_dump -U app -d appdb --format=custom \
  > backups/appdb-test.dump
```

`pg_dump` tạo một bản backup logic có định dạng custom. Lệnh dùng redirect **nhị phân** của shell POSIX; với **Windows PowerShell 5.1**, redirection có thể chuyển đổi encoding/byte, nên không sao chép lệnh này cho file nhị phân rồi mặc định nó không bị thay đổi. Trên Windows nên dùng công cụ xuất/ghi file binary an toàn được kiểm thử hoặc chạy trong shell phù hợp.

**Cảnh báo:**

- Đây mới là **ví dụ một lần**, không phải kế hoạch backup tự động, retention hay point-in-time recovery.
- `backups/appdb-test.dump` **vẫn đang ở trên host lab**. Với production phải chuyển qua backup storage độc lập an toàn.
- File backup có thể chứa dữ liệu nhạy cảm; không upload vào public CI artifact.
- Tải backup không có nghĩa đã đạt RPO/RTO. Cần **restore drill** bằng `pg_restore` trên **database/staging riêng**, không ghi đè production.
- Không dùng `docker compose down -v` rồi nghĩ có thể restore khi bản backup chưa được xác minh.

### 10.3. Restore drill: những câu hỏi bắt buộc

Một buổi diễn tập phải xác minh:

1. Có thể cấp Docker host hoặc managed DB đích mới không?
2. Có lấy được backup/credential giải mã khi host gốc không còn không?
3. Image, version PostgreSQL và extension có tương thích không?
4. Schema/tables/constraints và dữ liệu quan trọng có đúng không?
5. API kết nối và smoke test pass sau restore không?
6. DNS/certificate/firewall có thể chuyển người dùng về dịch vụ được khôi phục không?
7. Thời gian toàn bộ quy trình là bao nhiêu, mất dữ liệu tính đến mốc nào?
8. Kết quả có phù hợp RTO/RPO được owner phê duyệt không?

Một quy trình chỉ ghi “có thể chạy `up -d` trên máy mới” **chưa phải DR plan**, vì image có thể tái tạo nhưng **dữ liệu nghiệp vụ không tự xuất hiện**.

## 11. Restart, healthcheck, depends_on và giới hạn phục hồi

### 11.1. restart policy không thay healthcheck

```yaml
restart: unless-stopped
```

Docker Engine có thể restart container khi process chính thoát theo chính sách. Nhưng nếu process còn chạy và healthcheck trả exit code non-zero, container có thể ở trạng thái **unhealthy** mà không tự bị restart chỉ vì healthcheck.

Do đó cần:

- Log và alert nếu service unhealthy.
- Theo dõi process/restart count.
- Sửa nguyên nhân: dependency, deadlock, resource exhaustion, config, credential.
- Chọn cơ chế phục hồi được kiểm soát. Không dùng vòng lặp restart liên tục để che lỗi dữ liệu.

### 11.2. depends_on không tự hồi phục dependency mãi mãi

```yaml
depends_on:
  db:
    condition: service_healthy
```

Điều kiện này hữu ích khi Compose **khởi tạo** app sau khi DB đạt healthcheck. Nhưng nếu DB chết 30 phút sau, ứng dụng vẫn cần tự xử lý timeout/reconnect/retry, và có thể trả 503 trong thời gian phụ thuộc lỗi.

**Không dùng `depends_on` thay connection handling trong code.** Cũng không nhầm healthcheck DB `pg_isready` với phép thử quyền SQL/schema nghiệp vụ.

### 11.3. Reboot host và quản lý startup

Trên host được cấu hình phù hợp, Docker Engine có thể khởi động lại container theo restart policy khi daemon/OS khởi động lại. Tuy nhiên cần kiểm tra thực tế:

- Docker service đã được enable chưa?
- Các volume và đường dẫn bind/secrets đã sẵn sàng khi container khởi động lại chưa?
- Network/firewall/DNS/certificate đã sẵn sàng?
- Ứng dụng có retry cho DB ở startup?
- Chính sách `unless-stopped` có phù hợp với service từng bị người vận hành dừng chủ động?
- Sau reboot ai kiểm tra frontend/API/DB và nhận alert?

Nếu dùng systemd unit để gọi Compose, cần thiết kế trách nhiệm rõ giữa **systemd quản lý CLI/stack** và **Docker restart policy quản lý container**; không tạo hai vòng auto-restart cạnh tranh hoặc unit có `ExecStop` dọn container/volume ngoài ý muốn. Cấu hình unit phụ thuộc đường dẫn Docker/Compose/project của từng host nên không có một snippet copy-paste phù hợp cho mọi máy.

## 12. Triển khai bản cập nhật có kiểm soát

Một lần thay image không đơn thuần là “SSH lên máy và gõ `pull`”.

### 12.1. Runbook trước khi cập nhật

1. **Chốt owner và thời điểm:** dịch vụ nào bị ảnh hưởng, có cửa sổ bảo trì/cảnh báo người dùng không?
2. **Xác nhận target:** SSH/Docker context/project name, tránh thao tác trên host sai.
3. **Ghi nhận trạng thái:** `docker compose ps`, logs, image refs/digests, trạng thái volume.
4. **Xem thay đổi:** Compose diff/PR, image release notes, config, migration.
5. **Backup/restore:** backup dữ liệu phù hợp và xác minh khả năng khôi phục nếu cập nhật có nguy cơ ảnh hưởng DB.
6. **Quét/duyệt artifact:** dùng image từ nguồn tin cậy, scan, pin digest/immutable release.
7. **Kiểm tra model:** `docker compose config --quiet` với đúng file/profile/env.
8. **Xác nhận rollback path:** digest cũ, config cũ, DB migration tương thích hay cần restore.

### 12.2. Áp dụng và xác minh

Với image đã được phê duyệt, tùy cách project quản lý artifact:

```bash
docker compose config --quiet
docker compose pull frontend db
docker compose up -d --wait
docker compose ps
docker compose run --rm smoke
```

**Lệnh trên chỉ là cấu trúc quy trình**, không phải gợi ý luôn update cả database mỗi lần triển khai. Với stack có service `app` dùng `build:`, nếu image không được publish vào registry, lệnh `pull app` không thay thế việc build. Production thường nên dùng **artifact API đã build/scan trong CI** thay vì build tùy ý trên host.

Một thay đổi source/build local trong lab:

```bash
docker compose up -d --build app
docker compose ps
docker compose run --rm smoke
```

Đây là bước lab không bảo đảm zero downtime. Nginx có thể giữ địa chỉ upstream đã phân giải khi khởi động, nên nếu app bị recreate và đổi IP, cần theo dõi proxy; với cấu hình Nginx tối giản, có thể phải reload/recreate frontend. Hệ thống thật cần thiết kế DNS/routing/rollout phù hợp để giảm gián đoạn.

### 12.3. Rollback không phải “down -v”

Nếu API mới lỗi:

- Trỏ về **image digest/config đã phê duyệt trước đó**, recreate service và chạy smoke.
- Nếu migration DB đã thay schema không tương thích, đánh giá kế hoạch migration rollback/restore riêng.
- Giữ nguyên named volume nếu dữ liệu vẫn dùng được; **không xóa database** chỉ để chạy binary cũ.
- Ghi lại nguyên nhân, thời điểm, người quyết định và kết quả kiểm chứng.

Chuyển image có thể nhanh; **phục hồi dữ liệu** sau một migration không tương thích thường phức tạp hơn nhiều. Quyết định GO cho single-host cũng phải xét kỹ khả năng rollback DB.

### 12.4. Không giả định zero downtime với một instance

Nếu chỉ có **một** container API hoặc proxy, recreate có thể gây gián đoạn request trong khoảng ngắn. Thêm hai replica API trên **cùng host** có thể hỗ trợ cân bằng tải, nhưng:

- Không giải quyết mất cả host.
- Cần reverse proxy/load balancer và cơ chế routing/reload đáng tin.
- Không thể publish cùng một host port cố định trên mọi replica.
- State/session/filesystem phải dùng cơ chế chia sẻ phù hợp, tránh lost update.
- Quy trình rollout trong Compose vẫn cần được kiểm chứng, không tự có bảo đảm rolling deployment như một orchestrator chuyên dụng.

Nếu sản phẩm có yêu cầu zero downtime, đó là tín hiệu quan trọng phải đánh giá kiến trúc nhiều instance và các failure domains **thật sự độc lập**.

## 13. Quan sát và vận hành sau khi GO

Một host chạy ổn hôm nay vẫn có thể lỗi ngày mai. Bộ kiểm tra tối thiểu:

| Khía cạnh | Tín hiệu nên theo dõi | Vì sao |
| --- | --- | --- |
| Host | CPU, RAM, swap, disk, inode, I/O, network, nhiệt/nguồn nếu có | Host resource exhaustion ảnh hưởng mọi container |
| Docker daemon | Engine active, events, container restarts, disk image/volume | Một daemon lỗi ảnh hưởng toàn stack |
| Containers | `ps -a`, exit code, restart count, health state | Phân biệt crash và unhealthy |
| Frontend | HTTP status, latency, TLS certificate expiry | Người dùng phải truy cập được điểm vào |
| API | Error rate, request latency, dependency failures | Healthcheck HTTP 200 không đủ đo hiệu năng |
| Database | Disk usage, connections, locks, backup status, replication nếu có | Tránh phát hiện mất dữ liệu quá muộn |
| Logs | Lỗi có ngữ cảnh, retention, không lộ secrets | Hỗ trợ chẩn đoán và incident |
| Backup | Job result, bản mới nhất, restore drill | Không thể chỉ tin có backup file |
| Security | Image CVEs, OS patches, auth failures, access audit | Giảm exposure dài hạn |

Các lệnh chẩn đoán:

```bash
docker compose ps -a
docker compose logs --tail=100 frontend app db
docker stats --no-stream
docker compose config --quiet
docker volume ls
```

**Không in toàn bộ `docker compose config` hoặc `docker inspect` vào log công khai** nếu có environment/metadata nhạy cảm. Healthcheck cũng không được in token hoặc password ra output.

### 13.1. Log rotation

Docker logs có thể sử dụng đáng kể dung lượng host nếu để mặc định theo cấu hình driver. Một ví dụ giới hạn logs cho service:

```yaml
services:
  app:
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

Đây là **đoạn cấu hình minh họa**, không phải file Compose đầy đủ. Khi áp dụng, cần kiểm tra driver được Docker Engine hỗ trợ và việc thu thập log trung tâm. Đừng xóa log ngẫu nhiên lúc đang điều tra incident. Log rotation không thay thế alert và retention/audit policy của tổ chức.

### 13.2. Cảnh báo cần đi ra ngoài host

Nếu cả host ngừng hoạt động, một chương trình monitoring **chỉ chạy trên chính host đó** cũng có thể ngừng, khiến không ai nhận được cảnh báo. Nên có kiểm tra ngoài host, ví dụ HTTP probe từ nơi độc lập, cảnh báo cloud/VM monitoring hoặc hệ thống quan sát từ bên ngoài.

Điều kiện GO nên bao gồm: **ai nhận cảnh báo, ai có quyền xử lý, và đường tiếp cận khôi phục khi host gốc không dùng được**.

## 14. Ba phương án kiến trúc để so sánh

| Phương án | Điểm mạnh | Giới hạn và chi phí |
| --- | --- | --- |
| **Compose trên một host**, DB/volume local | Dễ hiểu, ít thành phần, triển khai/tái tạo thuận tiện | Host SPOF, backup/restore là trách nhiệm đội, cập nhật có thể gián đoạn |
| **Compose trên một host + managed DB/backup ngoài host** | Giảm rủi ro mất dữ liệu cùng host, DB HA có thể được nhà cung cấp quản lý | Frontend/API vẫn SPOF; phát sinh phí và phụ thuộc mạng/nhà cung cấp |
| **Orchestrator đa host + DB/storage HA** | Có thể phục hồi workload khi node mất, phân phối tải và rollout mạnh hơn | Phức tạp vận hành, networking/ingress/monitoring/storage/chi phí; HA không tự xuất hiện nếu cấu hình sai |
| **Managed app/PaaS + managed data** | Nhà cung cấp vận hành nhiều phần hạ tầng | Ít tùy biến hơn, chi phí, giới hạn dịch vụ, cần đánh giá lock-in/SLO |

**Không có lựa chọn thắng cho mọi ứng dụng.** Quyết định phải theo hậu quả downtime/mất dữ liệu và năng lực vận hành. Một ứng dụng nội bộ nhỏ có thể ưu tiên đơn giản; một hệ thống phải chịu lỗi cả host không thể chỉ thay `restart: unless-stopped` để đạt mục tiêu.

### 14.1. Mô hình chuyển tiếp hợp lý

Nếu bắt đầu bằng Compose một host, ngay từ đầu có thể:

1. Cho API **stateless** càng nhiều càng tốt; không ghi state quan trọng vào container filesystem.
2. Tách dữ liệu vào DB/service có API rõ, không để nhiều replica ghi chung file tùy tiện.
3. Không hard-code IP container hoặc địa chỉ ổ đĩa host trong source.
4. Dùng environment và secrets có quản lý.
5. Có healthcheck, graceful shutdown và retry có giới hạn.
6. Đưa image qua CI scan/test và có immutable references.
7. Lưu backup ngoài host và ghi tài liệu restore.
8. Theo dõi khi nào traffic, uptime hoặc compliance vượt khả năng của single-host.

Những nguyên tắc này giúp giảm chi phí chuyển lên managed service/orchestrator khi cần, không yêu cầu đổi kiến trúc quá sớm.

## 15. Xử lý sự cố trên một host: nhận diện đúng tầng lỗi

| Triệu chứng | Tầng có thể gặp lỗi | Hành động phù hợp |
| --- | --- | --- |
| SSH và mọi service đều không truy cập được | Host/network/VM | Kiểm tra provider/console/network, khởi động host dự phòng hoặc DR |
| Docker CLI báo không kết nối daemon | Docker Engine hoặc context/permission | Kiểm tra Docker service/context trước khi sửa Compose |
| Nginx 502 | API down, IP upstream thay, network sai | `ps`, `logs frontend app`, proxy DNS/routing |
| API trả 503 | DB down/secret sai/schema thiếu | `logs app db`, `pg_isready`, database probe |
| `db` healthy nhưng API 503 | `pg_isready` không chứng minh quyền/schema nghiệp vụ | Kiểm tra connection string, secret, bảng init/migration |
| API unhealthy nhưng process còn chạy | Probe fail, dependency lỗi hoặc deadlock | Điều tra healthcheck/log; restart policy không tự chạy vì unhealthy |
| Container liên tục restart | PID 1 crash, lỗi config, OOM | `ps -a`, logs, tài nguyên host, cấu hình |
| Host port 8080 bị chiếm | Xung đột published port trên host | Kiểm tra port và Compose model, đổi cổng lab có chủ đích |
| Data “mất” sau deploy | Đổi project name, mount source khác, volume bị xóa | Xem tên volume/project; **không `down -v`** |
| Đổi password secret nhưng DB không nhận | Role password không tự đổi theo host file | Rotation DB + client theo quy trình |
| `docker compose pull` xong nhưng app vẫn cũ | Chưa recreate container | `up -d` theo service, kiểm tra container image ID |
| Cập nhật làm frontend/API mất vài request | Single instance recreate | Thông báo maintenance hoặc nâng kiến trúc rollout |
| Host disk đầy | Logs, images, volumes, DB WAL/cache | Xác định nguồn tăng, xử lý theo ownership; không prune bừa |
| Backup có nhưng restore fail | Chưa thử restore, sai version/permission | Restore drill trên môi trường riêng và sửa quy trình |
| Host chết và toàn stack ngừng | SPOF cấp host | Sử dụng DR/failover; không kỳ vọng Compose điều phối sang host khác |

### 15.1. Lệnh quan sát ngắn

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 frontend app db
docker compose exec db pg_isready -U app -d appdb
docker stats --no-stream
```

Nếu service DB không chạy, `docker compose exec db ...` có thể thất bại; điều đó phản ánh container chưa sẵn sàng, không chứng minh schema sai. Hãy đọc trạng thái trước.

### 15.2. Khi host không còn hoạt động

Một runbook DR tối thiểu phải chỉ ra:

1. Ai xác nhận host đã hỏng và tuyên bố incident?
2. Cách cấp host mới/VM mới, network, DNS và firewall?
3. Image và Compose config lấy từ đâu khi Git/registry cũng có sự cố?
4. Credentials/secret backup được khôi phục và cấp quyền thế nào?
5. Bản backup ngoài host cuối cùng nằm ở đâu, có phù hợp RPO không?
6. Chạy restore database theo version nào, kiểm tra dữ liệu thế nào?
7. Làm sao kiểm tra smoke/API và chuyển traffic về host mới?
8. Ai kết thúc incident, đo RTO thực tế và ghi bài học sau sự cố?

Không có những câu trả lời này, **một host Compose có thể dễ deploy nhưng khó recover**.

## 16. Bài tập tình huống và lời giải

**Câu 1.** Một ứng dụng nội bộ có thể gián đoạn khi bảo trì, có backup DB ngoài host và đội đã thử restore đúng mục tiêu. Compose một host có phải luôn sai không?

**Đáp án:** Không. Nó có thể là lựa chọn hợp lý nếu mức quan trọng, tải, bảo mật, RTO/RPO và năng lực vận hành đều phù hợp. Phải ghi rõ SPOF còn tồn tại.

**Câu 2.** Một website cần tiếp tục phục vụ ngay cả khi máy chủ vật lý chết. Tăng `--scale api=3` trên cùng host có giải quyết không?

**Đáp án:** Không. Ba replica vẫn cùng failure domain của host; cần một nơi khác có thể phục vụ và đường chuyển traffic, cùng data plane đủ HA.

**Câu 3.** Vì sao `restart: unless-stopped` không phải là failover?

**Đáp án:** Nó có thể restart container khi tiến trình thoát trên Docker Engine đang hoạt động; không cấp host khác hoặc chuyển dữ liệu khi host chết.

**Câu 4.** Healthcheck trả unhealthy nhưng PID 1 vẫn chạy. Docker có chắc restart container không?

**Đáp án:** Không. Restart policy thông thường dựa trên vòng đời container/process, không tự restart vì trạng thái health unhealthy.

**Câu 5.** `depends_on: service_healthy` có bảo đảm database luôn sẵn sàng sau khi ứng dụng chạy một giờ không?

**Đáp án:** Không. Nó phục vụ điều phối khởi động. Ứng dụng phải xử lý timeout/reconnect/retry có giới hạn và báo lỗi phù hợp về sau.

**Câu 6.** PostgreSQL có named volume trên host; liệu đã có backup chưa?

**Đáp án:** Chưa. Volume giữ dữ liệu qua recreate, nhưng vẫn có thể mất cùng host/ổ đĩa. Cần backup ngoài host và restore drill.

**Câu 7.** Nếu bản backup lưu trên cùng ổ đĩa với database, điều gì xảy ra khi ổ đĩa hỏng?

**Đáp án:** Cả dữ liệu và backup có thể mất. Backup phải nằm ở miền sự cố độc lập theo RPO/risk policy.

**Câu 8.** Tại sao chỉ lưu file `pg_dump` chưa chứng minh đáp ứng RTO?

**Đáp án:** Cần chứng minh có thể cấp môi trường, lấy/giải mã backup, restore đúng version/schema, chạy smoke và chuyển traffic trong thời hạn thực tế.

**Câu 9.** `ports: ["127.0.0.1:8080:80"]` có nghĩa dịch vụ tự có HTTPS hoặc được người dùng Internet truy cập không?

**Đáp án:** Không. Đây là HTTP được bind lên loopback host. Muốn truy cập công khai cần TLS ingress, firewall, DNS, authentication và chính sách rõ ràng.

**Câu 10.** Tại sao API trong lab không publish `8000` ra host và DB không publish `5432`?

**Đáp án:** Frontend và API trao đổi qua network `edge` bằng service DNS; API và DB qua `backend`. Không publish giảm bề mặt truy cập ngoài ý muốn.

**Câu 11.** Nếu đổi file `secrets/db_password.txt` sau khi DB đã khởi tạo, role password có tự đổi không?

**Đáp án:** Không. File được cấp ở runtime/khởi tạo nhưng cluster đã tồn tại; cần thay credential tại PostgreSQL và cập nhật consumer theo quy trình rotation.

**Câu 12.** Vì sao `docker compose down -v` không được xem là cách “nâng cấp sạch” API?

**Đáp án:** Nó có thể xóa named volume chứa dữ liệu PostgreSQL. Image/config và dữ liệu có vòng đời khác nhau.

**Câu 13.** Tại sao một container `frontend` healthy không đồng nghĩa nghiệp vụ đã dùng được?

**Đáp án:** Probe Nginx có thể chỉ thấy static HTML trả 200, trong khi API/DB lỗi. Cần smoke test đi qua nhiều tầng.

**Câu 14.** Nếu người dùng yêu cầu zero downtime khi cập nhật API nhưng chỉ có một API instance, bạn nên kết luận gì?

**Đáp án:** Một instance recreate có thể gián đoạn; cần điều chỉnh yêu cầu/cửa sổ bảo trì hoặc thiết kế nhiều instance/routing/rollout phù hợp, cân nhắc đa host nếu yêu cầu chịu lỗi host.

**Câu 15.** Vì sao lệnh `docker compose pull` không đủ để triển khai bản vá image?

**Đáp án:** Pull chỉ tải image mới về Docker Engine. Container đang chạy vẫn có thể dùng image cũ cho đến khi `up`/recreate.

**Câu 16.** Nếu đổi tên project Compose, DB có thể trông như mất dữ liệu dù volume cũ vẫn còn không?

**Đáp án:** Có. Named volume mặc định thường gắn với project name, nên project mới có thể dùng volume khác. Phải điều tra volume thực tế trước khi xóa gì đó.

**Câu 17.** Chạy ba container PostgreSQL cùng gắn một named volume PGDATA có tạo HA không?

**Đáp án:** Không. Một database server không được scale thành nhiều server cùng ghi một data directory. Muốn HA dùng replication/failover và storage riêng đúng thiết kế PostgreSQL.

**Câu 18.** Host duy nhất có CPU/RAM còn nhiều nhưng disk I/O đã bão hòa. Có nên tăng worker replicas để “scale” không?

**Đáp án:** Chưa chắc. Tăng replica có thể làm I/O contention nặng hơn. Cần đo workload, quota, disk và điểm nghẽn rồi quyết định.

**Câu 19.** Khi hệ thống đã có managed database bên ngoài nhưng frontend/API chỉ trên một host, SPOF nào còn lại?

**Đáp án:** Frontend/API và ingress gắn host vẫn là SPOF. Dữ liệu có thể an toàn hơn nhưng availability ứng dụng chưa tự đáp ứng yêu cầu chịu lỗi host.

**Câu 20.** Quyết định GO có điều kiện cần ghi lại điều gì?

**Đáp án:** Những kiểm soát còn thiếu, rủi ro còn lại, owner, thời hạn xử lý, RTO/RPO mục tiêu, kết quả kiểm tra/diễn tập và điều kiện khiến phải đánh giá lại hoặc chuyển kiến trúc.

## 17. Checklist đánh giá triển khai một host

### Nhu cầu và rủi ro

- [ ] Ứng dụng được phân loại internal/staging/production với mức ảnh hưởng rõ.
- [ ] RTO và RPO được chủ hệ thống và chủ dữ liệu chấp thuận.
- [ ] Có bằng chứng host loss sẽ ảnh hưởng những dịch vụ nào và bao lâu.
- [ ] Nếu cần chịu lỗi host, đã có phương án host thứ hai/managed service thay vì chỉ thêm replica cùng host.
- [ ] Lưu lượng, CPU/RAM, IOPS, disk growth và headroom đã được ước lượng/đo.
- [ ] Zero-downtime/rolling deploy được đánh giá thực tế; không hứa quá khả năng một instance.

### Compose và image

- [ ] Docker Engine, Compose plugin và Docker context đích đúng, được quản lý phiên bản.
- [ ] Image từ nguồn đáng tin, có patching/scan và bản pin/rollback phù hợp.
- [ ] Mọi service được khai đúng network và cổng nội bộ, không hard-code container IP.
- [ ] Chỉ các endpoint thật sự cần thiết mới publish host port.
- [ ] Có healthcheck meaningful và smoke test end-to-end.
- [ ] `restart` và `depends_on` được hiểu đúng, không dùng thay failover/retry.
- [ ] Có resource limits/monitoring và không cố scale DB bằng cách chia cùng data directory.
- [ ] Có kế hoạch reboot/OS patch/Docker Engine restart và kiểm tra sau reboot.

### Dữ liệu, bí mật và bảo mật

- [ ] Dữ liệu nghiệp vụ nằm trong DB/volume đúng owner, không chỉ trong container writable layer.
- [ ] Backup được lưu ngoài host, có mã hóa/quyền/retention phù hợp.
- [ ] Đã diễn tập restore và đo thời gian thực tế so với RTO/RPO.
- [ ] Không dùng `down -v` như cleanup hay deploy mặc định trên dữ liệu cần giữ.
- [ ] Không commit secrets, không in mật khẩu vào log/config, có quy trình rotation.
- [ ] Host SSH/Docker socket/firewall, DNS và TLS được quản lý rõ.
- [ ] Có authentication/authorization và giới hạn truy cập khi dịch vụ mở ra ngoài host.

### Vận hành và quyết định

- [ ] Có alert ngoài host, không phụ thuộc duy nhất vào monitoring đặt trên host đó.
- [ ] Logs có rotation/retention và có đủ thông tin điều tra mà không lộ bí mật.
- [ ] Có runbook preflight/deploy/smoke/rollback/DR và tên người trực.
- [ ] Đã xác minh quyền sở hữu CI/project/volume để không dọn nhầm.
- [ ] Quyết định GO/GO có điều kiện/NO-GO có bằng chứng và người phê duyệt.
- [ ] Đã xác định ngưỡng mở rộng/chuyển sang nhiều host hoặc managed service.

## 18. Tổng kết

- **Docker Compose phù hợp với nhiều dịch vụ trên một host** khi tổ chức chấp nhận phạm vi sự cố của host và có năng lực vận hành tương ứng.
- **Một host là một failure domain.** Nhiều container/replica và restart policy không tự tạo HA cấp host.
- **GO/NO-GO phải dựa trên RTO, RPO, mức độ quan trọng, tải, dữ liệu, bảo mật và vận hành**, không chỉ dựa trên việc `docker compose up -d` chạy thành công.
- **Healthcheck, `depends_on` và restart policy có vai trò khác nhau**. Chúng giúp khởi động/quan sát/xử lý một số lỗi tiến trình, không tự sửa mọi lỗi hay chuyển workload sang host khác.
- **Named volume giữ dữ liệu qua recreate/down-up, không phải backup.** Backup phải có nơi lưu độc lập và restore drill.
- **Chỉ publish cổng cần thiết**; các service dữ liệu nên giao tiếp bằng service DNS trên mạng phù hợp, không mở DB ra host khi không cần.
- **Bảo vệ image, secrets, Docker daemon và TLS ingress** là phần bắt buộc của quyết định triển khai, không phải tối ưu tùy chọn sau cùng.
- **Cập nhật phải có preflight, artifact đã duyệt, health/smoke, log, backup và rollback**, đặc biệt khi ảnh hưởng schema/database.
- **Một ứng dụng có thể chuyển tiếp từng phần**: giữ Compose cho frontend/API trong khi chuyển dữ liệu/backup ra ngoài host; nhưng availability của phần còn trên host vẫn có SPOF.
- **Quyết định tốt nhất là quyết định có thể kiểm chứng**: đo và diễn tập trên workload thật, ghi owner/rủi ro, đánh giá lại khi yêu cầu kinh doanh thay đổi.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Use Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Docs — Container logging](https://docs.docker.com/engine/logging/configure/)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)
- [PostgreSQL — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html)

Lựa chọn Compose cho một máy chủ có thể rất hiệu quả nếu ta biết **mình đang chấp nhận rủi ro gì và đã chuẩn bị những gì khi sự cố xảy ra**. Đích đến không phải dựng nhiều container nhất, mà là vận hành dịch vụ đủ an toàn, đủ khả dụng và có thể khôi phục trong giới hạn mà người dùng và tổ chức đã chấp nhận.
