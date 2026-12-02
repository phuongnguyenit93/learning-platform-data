# Chạy container và quản lý vòng đời tiến trình

## Chính sách restart và những điều kiện không tự khởi động lại

Restart policy là cấu hình để Docker daemon tự khởi động lại container khi tiến trình chính kết thúc theo những điều kiện đã chọn. Chính sách này giúp dịch vụ phục hồi sau một số lỗi tiến trình hoặc sau khi daemon khởi động lại. Tuy nhiên, restart policy chỉ phản ứng với vòng đời container mà daemon quản lý; nó không tự sửa lỗi ứng dụng, không bảo đảm dịch vụ đã sẵn sàng và không xử lý mọi tình huống khiến container không thể khởi chạy.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói ứng dụng qua image và layers, cách runtime tạo tiến trình trong môi trường cô lập bằng namespaces và cgroups, đồng thời thực hành chạy image, quản lý tài nguyên, mạng, lưu trữ, bảo mật và vòng đời triển khai. Hiểu restart policy giúp thiết kế dịch vụ có khả năng phục hồi, phân biệt lỗi tiến trình với lỗi health check hoặc lỗi khởi tạo hạ tầng, và tránh tạo vòng lặp restart che khuất nguyên nhân sự cố.

### 1. Restart policy hoạt động ở đâu trong vòng đời container?

Docker daemon theo dõi tiến trình chính của container. Khi tiến trình chính kết thúc, daemon ghi nhận exit code và đánh giá restart policy đã cấu hình. Nếu điều kiện chính sách được thỏa mãn, daemon bắt đầu lại container; nếu không, container giữ trạng thái đã dừng.

```mermaid
flowchart TD
    A[Container được tạo với restart policy] --> B[Daemon khởi chạy tiến trình chính]
    B --> C{Tiến trình chính còn chạy?}
    C -->|Có| D[Container running]
    D --> C
    C -->|Không| E[Daemon ghi exit code và trạng thái]
    E --> F{Policy có cho phép restart?}
    F -->|Có| G[Chờ backoff rồi thử khởi chạy lại]
    G --> B
    F -->|Không| H[Container exited]
```

Restart policy không tạo ra một tiến trình giám sát bên trong container. Docker daemon quản lý việc khởi chạy lại từ bên ngoài. Tiến trình chính vẫn phải được thiết kế để chạy foreground, xử lý tín hiệu và trả exit code có ý nghĩa. Nếu ứng dụng gặp lỗi logic nhưng vẫn chạy, daemon không thể biết chỉ từ trạng thái tiến trình rằng dịch vụ đã ngừng phục vụ.

### 2. Bốn restart policy của Docker

Docker Engine cung cấp bốn lựa chọn phổ biến:

| Policy | Điều kiện khởi động lại | Hành vi cần nhớ |
|---|---|---|
| `no` | Không tự khởi động lại | Là mặc định nếu không cấu hình policy |
| `on-failure` | Tiến trình chính kết thúc với exit code khác `0` | Có thể giới hạn số lần thử bằng `:max-retries`; không tự restart chỉ vì daemon được khởi động lại |
| `always` | Container kết thúc vì bất kỳ lý do nào | Tự khởi động lại; nếu bị dừng thủ công, việc restart bị hoãn cho tới khi daemon khởi động lại hoặc container được khởi động thủ công |
| `unless-stopped` | Container kết thúc vì bất kỳ lý do nào, trừ khi đã được dừng thủ công và trạng thái dừng đó vẫn được giữ | Gần giống `always`, nhưng container đã được dừng thủ công sẽ tiếp tục ở trạng thái dừng sau khi daemon khởi động lại |

Có thể khai báo policy khi tạo container:

```bash
# Mặc định: không tự restart
docker run -d --name api-default my-company/api:1.0

# Restart khi tiến trình kết thúc khác 0
docker run -d --name api-retry \
  --restart on-failure:5 \
  my-company/api:1.0

# Luôn khởi động lại khi container kết thúc
docker run -d --name api-always \
  --restart always \
  my-company/api:1.0

# Giữ trạng thái dừng nếu người vận hành đã stop container
docker run -d --name api-managed \
  --restart unless-stopped \
  my-company/api:1.0
```

`on-failure:5` cho phép Docker thử restart tối đa năm lần theo chính sách đó sau khi tiến trình kết thúc với mã khác `0`. Giới hạn này không phải số lần chạy tổng cộng trong suốt đời container; khi ứng dụng đã chạy ổn định theo ngưỡng của Docker, chu kỳ theo dõi restart được làm mới.

### 3. Exit code quyết định `on-failure`

`on-failure` chỉ restart khi tiến trình chính kết thúc với exit code khác `0`. Nếu command chạy xong thành công với mã `0`, container sẽ dừng và policy này không khởi động lại container.

Ví dụ một container chạy tác vụ một lần:

```bash
# Kết thúc thành công với exit code 0
docker run --name report-once \
  --restart on-failure:3 \
  alpine:3.20 sh -c 'echo report generated; exit 0'

# Container sẽ ở trạng thái exited sau khi lệnh hoàn thành
docker ps -a --filter name=report-once
```

Một tác vụ batch hoàn thành thành công thường nên kết thúc và giữ kết quả để hệ thống bên ngoài đọc. Nếu đặt `always`, một tác vụ thành công cũng có thể được chạy lại liên tục, tạo vòng lặp không mong muốn.

Ngược lại, nếu ứng dụng trả mã lỗi:

```bash
docker run --name report-retry \
  --restart on-failure:3 \
  alpine:3.20 sh -c 'echo failed >&2; exit 2'
```

Docker có thể thử khởi chạy lại theo policy. Khi đạt giới hạn retry, container ngừng được tự khởi động lại và cần người vận hành hoặc hệ thống điều phối kiểm tra nguyên nhân.

Một số mã thường gặp:

| Exit code | Diễn giải thường gặp | Cách xác minh |
|---|---|---|
| `0` | Tiến trình kết thúc thành công | Xác định workload có phải tác vụ chạy một lần hay không |
| `1` hoặc mã khác `0` | Ứng dụng báo lỗi theo quy ước riêng | Đọc log và tài liệu ứng dụng |
| `137` | Thường tương ứng với `SIGKILL` (128 + 9) | Kiểm tra `.State.OOMKilled`, sự kiện `oom`, log kernel và thao tác kill thủ công |
| `143` | Thường tương ứng với `SIGTERM` (128 + 15) | Kiểm tra ai gửi tín hiệu và ứng dụng kết thúc theo cách nào |

Exit code không tự cho biết nguyên nhân gốc. Ví dụ `137` có thể do OOM kill, nhưng cũng có thể do người vận hành gửi `SIGKILL` hoặc một thành phần khác kết thúc tiến trình. Cần kết hợp trạng thái, log và sự kiện trước khi kết luận.

### 4. Thời gian khởi chạy thành công và backoff

Docker chỉ áp dụng restart policy sau khi container khởi chạy thành công và đã chạy ít nhất khoảng 10 giây. Ngưỡng này giúp tránh coi một lần khởi chạy chưa hoàn tất là một workload đã ổn định để đưa vào chu kỳ restart thông thường.

Khi container liên tục thoát, Docker sử dụng thời gian chờ tăng dần giữa các lần thử (exponential backoff). Thời gian chờ bắt đầu ngắn, tăng sau mỗi lần restart thất bại và có giới hạn tối đa; khi container chạy ổn định đủ lâu, bộ đếm backoff được đặt lại. Cơ chế này giảm áp lực khi ứng dụng crash liên tục và tránh daemon khởi chạy lại quá dồn dập.

Điều này tạo ra một số hệ quả vận hành:

- Container thoát rất nhanh ngay từ lần đầu có thể không đi vào chu kỳ restart như người vận hành mong đợi vì chưa đạt ngưỡng chạy thành công.
- Khi restart liên tục, khoảng thời gian giữa các lần thử tăng lên; việc chỉ quan sát `docker ps` ở một thời điểm có thể bỏ lỡ các lần chuyển trạng thái.
- Một lần chạy ổn định đủ lâu có thể làm bộ đếm backoff được làm mới; sau đó lỗi mới sẽ bắt đầu chu kỳ retry mới.
- Backoff không thay thế giới hạn retry của `on-failure`; hai cơ chế giải quyết các khía cạnh khác nhau.

### 5. Khi nào container không tự khởi động lại?

Có nhiều tình huống container không được restart, dù người vận hành kỳ vọng dịch vụ sẽ tự phục hồi.

#### 5.1. Policy không cho phép restart theo exit code

Với `no`, Docker không tự restart khi tiến trình chính kết thúc. Với `on-failure`, exit code `0` được xem là kết thúc thành công nên container không được restart. Nếu workload cần chạy lặp lại ngay cả sau khi hoàn thành thành công, phải chọn mô hình chạy phù hợp như service liên tục hoặc scheduler cho batch job.

#### 5.2. Container bị dừng thủ công

Khi người vận hành dùng `docker stop`, Docker dừng container theo yêu cầu. Restart policy bị tạm vô hiệu hóa cho container đó cho tới khi daemon khởi động lại hoặc container được khởi động thủ công. Đây là hành vi chủ ý để daemon không lập tức khởi động lại một container mà người vận hành vừa yêu cầu dừng.

`always` và `unless-stopped` khác nhau khi daemon khởi động lại:

- Với `always`, container đã bị dừng thủ công có thể được khởi động lại khi Docker daemon khởi động lại.
- Với `unless-stopped`, Docker giữ trạng thái dừng thủ công qua lần daemon khởi động lại.

Ví dụ:

```bash
# Dừng container theo yêu cầu vận hành
docker stop api-managed

# Xem trạng thái
docker ps -a --filter name=api-managed

# Khởi động thủ công để tiếp tục áp dụng policy
docker start api-managed
```

`docker kill` khác với `docker stop`: nó gửi tín hiệu trực tiếp tới tiến trình. Nếu tiến trình kết thúc, restart policy đánh giá exit code và trạng thái theo policy; không nên xem mọi cách kết thúc thủ công là cùng một hành vi.

#### 5.3. `on-failure` không restart chỉ vì daemon khởi động lại

`on-failure` tập trung vào việc tiến trình kết thúc với exit code khác `0`. Nó không có nghĩa container sẽ tự chạy lại mỗi khi Docker daemon hoặc máy chủ khởi động lại. Nếu yêu cầu là container cần được khởi động lại cùng daemon, hãy xem xét `always` hoặc `unless-stopped` và chính sách vận hành mong muốn.

#### 5.4. Tiến trình vẫn chạy nhưng ứng dụng không còn hoạt động đúng

Restart policy quan sát việc tiến trình chính kết thúc. Nếu server bị deadlock, ngừng xử lý request, mất kết nối database nhưng vẫn giữ PID 1, container vẫn có thể ở trạng thái `running`; Docker không tự restart chỉ vì ứng dụng không còn đáp ứng nghiệp vụ.

Trong tình huống này cần health check, readiness/liveness probe hoặc cơ chế giám sát ở lớp điều phối. Docker Engine ghi nhận health status, nhưng health check trả `unhealthy` không tự động kích hoạt restart policy của Docker standalone.

#### 5.5. Lỗi xảy ra trước khi tiến trình chính chạy

Restart policy không phải cơ chế sửa mọi lỗi tạo hoặc khởi chạy container. Các lỗi như image không tải được, cấu hình mount không hợp lệ, thiếu network, lỗi runtime tạo namespace, daemon không hoạt động hoặc cấu hình bảo mật từ chối có thể khiến container không bắt đầu được tiến trình chính. Khi không có một lần chạy tiến trình để theo dõi, restart policy không thể thay thế việc sửa cấu hình hoặc khôi phục hạ tầng.

Hãy xem thông báo lỗi từ Docker CLI, `.State.Error`, log daemon và sự kiện runtime. Nếu lỗi do image/tag sai hoặc secret/volume không tồn tại, cần sửa đầu vào triển khai trước khi thử lại.

#### 5.6. Đã đạt giới hạn retry

Với `on-failure:max-retries`, khi số lần restart theo giới hạn đã hết, Docker dừng thử tự động. Container thường giữ trạng thái đã dừng và cần điều tra log, exit code, dependency và cấu hình. Tăng retry limit mà không xử lý nguyên nhân có thể kéo dài thời gian sự cố và làm khó phát hiện lỗi dai dẳng.

### 6. Restart policy và health check không giống nhau

Health check chạy một lệnh kiểm tra để đánh giá ứng dụng. Restart policy phản ứng với việc tiến trình chính kết thúc. Hai cơ chế trả lời hai câu hỏi khác nhau:

| Tình huống | Container state | Health status | Docker restart policy có tự restart không? |
|---|---|---|---|
| Ứng dụng chạy và health check thành công | `running` | `healthy` | Không cần restart |
| Ứng dụng chạy nhưng health check thất bại | `running` | `unhealthy` | Không, chỉ vì health check thất bại |
| Tiến trình chính kết thúc với mã `0`, policy `on-failure` | `exited` | Có thể không còn được cập nhật | Không |
| Tiến trình chính kết thúc với mã khác `0`, policy `on-failure` | `restarting` rồi có thể `running` hoặc `exited` | Phụ thuộc lần khởi chạy mới | Có, nếu còn retry và điều kiện policy thỏa mãn |
| Tiến trình chính kết thúc, policy `always` | `restarting` rồi có thể `running` | Phụ thuộc lần khởi chạy mới | Có, trừ trường hợp trạng thái dừng thủ công đang được áp dụng |

Ví dụ health check:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1
```

Nếu probe thất bại ba lần, Docker đánh dấu container `unhealthy`; tiến trình chính vẫn có thể tiếp tục chạy. Với Docker standalone, cần có hệ thống bên ngoài quan sát health status và quyết định có restart, rollback, chuyển lưu lượng hay cảnh báo. Nền tảng điều phối như Kubernetes có các cơ chế probe và controller riêng; không nên đồng nhất chúng với Docker restart policy.

### 7. Cấu hình hoặc thay đổi restart policy

Khi tạo container:

```bash
docker run -d \
  --name inventory-api \
  --restart unless-stopped \
  my-company/inventory-api:3.1
```

Với container đã tồn tại, có thể cập nhật policy bằng `docker update`:

```bash
# Chuyển sang restart khi lỗi, tối đa 4 lần
docker update --restart=on-failure:4 inventory-api

# Chuyển sang always
docker update --restart=always inventory-api

# Tắt restart tự động
docker update --restart=no inventory-api
```

Kiểm tra policy:

```bash
docker inspect \
  --format '{{json .HostConfig.RestartPolicy}}' \
  inventory-api
```

Kết quả thường chứa tên policy và số lần thử tối đa. Việc thay policy không tự sửa command, environment, volume, network hoặc image của container. Nếu thay đổi cấu hình ứng dụng, cần cập nhật cấu hình triển khai và tạo lại container theo quy trình release.

Trong Docker Compose, có thể khai báo thuộc tính `restart` ở service:

```yaml
services:
  inventory-api:
    image: my-company/inventory-api:3.1
    restart: unless-stopped
```

Giá trị `restart` của Compose tương ứng với restart policy của container. Trong môi trường Swarm, `deploy.restart_policy` là cấu hình của dịch vụ điều phối và có ngữ nghĩa ở lớp service; cần phân biệt với thuộc tính `restart` của container đơn lẻ.

### 8. Quan sát số lần restart và tìm nguyên nhân

Các trường hữu ích trong `docker inspect`:

- `.State.Status`: trạng thái hiện tại như `running`, `restarting` hoặc `exited`.
- `.State.ExitCode`: exit code của lần tiến trình kết thúc gần nhất.
- `.State.OOMKilled`: cho biết engine ghi nhận container bị OOM kill hay không.
- `.State.Error`: thông tin lỗi liên quan tới trạng thái container nếu có.
- `.RestartCount`: số lần container đã được restart theo thông tin engine.
- `.HostConfig.RestartPolicy`: policy và giới hạn retry được cấu hình.

Ví dụ:

```bash
# Xem trạng thái, exit code và cờ OOM
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}} restarts={{.RestartCount}}' \
  inventory-api

# Xem policy hiện tại
docker inspect --format '{{json .HostConfig.RestartPolicy}}' inventory-api

# Xem log gần đây
docker logs --since 10m --timestamps inventory-api

# Theo dõi sự kiện của container
docker events --filter container=inventory-api
```

Nếu container đang restart liên tục, cần kiểm tra:

1. Command thực tế và `ENTRYPOINT`/`CMD` có đúng không.
2. Ứng dụng có thiếu biến môi trường, file cấu hình, secret hoặc quyền filesystem không.
3. Dependency như database, DNS hoặc API bên ngoài có sẵn sàng không.
4. Exit code và log có chỉ ra lỗi ứng dụng, lỗi cấu hình hay bị gửi tín hiệu không.
5. `.State.OOMKilled`, memory limit và metric cgroup có cho thấy thiếu bộ nhớ không.
6. Restart policy có phù hợp với workload và có đạt giới hạn retry không.

Một ứng dụng có thể restart thành công về mặt tiến trình nhưng tiếp tục lỗi ngay sau khi chạy. Hãy theo dõi cả thời gian sống của mỗi lần chạy, health status và số lần restart, không chỉ trạng thái tại một thời điểm.

### 9. Chọn policy theo loại workload

| Loại workload | Lựa chọn thường phù hợp | Lý do và lưu ý |
|---|---|---|
| API hoặc worker chạy liên tục | `unless-stopped` hoặc `always` | Phục hồi sau khi tiến trình lỗi; chọn theo yêu cầu có khởi động lại sau daemon restart hay không |
| Tác vụ batch chạy một lần | `no` hoặc `on-failure` | Giữ kết quả thành công; chỉ thử lại khi lỗi nếu thao tác có thể chạy lại an toàn |
| Migration/schema update | Thường `no` và do pipeline điều phối | Tránh tự chạy migration lặp ngoài dự kiến; cần idempotency và kiểm soát thứ tự |
| Công cụ debug tạm thời | `no` | Không tự hồi sinh sau khi người vận hành đã kết thúc tác vụ |
| Dịch vụ cần người vận hành quyết định sau lỗi | `on-failure` có giới hạn hoặc `no` | Tránh restart vô hạn khi lỗi cấu hình hoặc dữ liệu cần can thiệp |
| Container phụ thuộc controller bên ngoài | Theo mô hình của nền tảng điều phối | Controller có thể quản lý desired state, health và rollout ở cấp workload |

Không có policy tốt nhất cho mọi container. Hãy cân nhắc liệu workload có thể chạy lại an toàn hay không. Ví dụ, một job ghi dữ liệu dở dang cần cơ chế idempotency, checkpoint hoặc transaction trước khi bật retry tự động. Nếu mỗi lần chạy tạo thêm tác dụng phụ không thể đảo ngược, restart có thể làm sự cố nặng hơn.

### 10. Ví dụ: phân biệt lỗi tiến trình với lỗi health check

Giả sử một API có hai tình huống:

**Tình huống A — tiến trình kết thúc với lỗi:** server phát hiện cấu hình không hợp lệ và thoát với mã `2`. Với `on-failure:5`, Docker thử khởi động lại theo giới hạn. Nếu cấu hình không đổi, server tiếp tục thoát và cuối cùng hết lượt retry. Cách xử lý đúng là xem log, sửa cấu hình hoặc secret, rồi triển khai lại.

**Tình huống B — tiến trình vẫn chạy nhưng không phục vụ request:** server bị deadlock và health check liên tục thất bại. Container vẫn có PID 1 và trạng thái `running`; Docker đánh dấu health `unhealthy` nhưng không tự restart chỉ vì health check. Cần hệ thống giám sát hoặc orchestrator phát hiện và quyết định hành động. Có thể cải thiện health probe, sửa lỗi ứng dụng hoặc dùng controller phù hợp.

Hai tình huống đều làm dịch vụ không sẵn sàng, nhưng chỉ tình huống A trực tiếp thỏa điều kiện exit của restart policy. Đây là lý do cần quan sát process state, exit code và health status cùng nhau.

### 11. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| `always` nghĩa là container không bao giờ dừng | Người vận hành vẫn có thể stop; policy có quy tắc riêng cho trạng thái dừng thủ công |
| `unless-stopped` giống hoàn toàn `always` | Khác biệt quan trọng xuất hiện khi daemon khởi động lại sau khi container đã bị dừng thủ công |
| `on-failure` restart mọi lần container thoát | Chỉ restart khi tiến trình chính kết thúc với exit code khác `0` và điều kiện retry còn hiệu lực |
| Health check `unhealthy` sẽ kích hoạt Docker restart policy | Docker standalone không tự restart chỉ vì health status unhealthy |
| Restart policy sửa được lỗi image hoặc mount | Lỗi tạo/khởi chạy trước khi tiến trình chạy cần sửa cấu hình hoặc hạ tầng |
| Exit code 137 luôn có nghĩa OOM | Có thể do `SIGKILL` từ nhiều nguyên nhân; cần kiểm tra `.State.OOMKilled` và log |
| Restart liên tục luôn giúp dịch vụ phục hồi | Nếu lỗi cấu hình hoặc dependency chưa được sửa, restart có thể tạo vòng lặp và tăng tải |
| Restart policy thay thế orchestration | Policy chỉ quản lý vòng đời container; desired state, rollout, placement và health remediation là phạm vi rộng hơn |

### 12. Quy trình thiết kế và vận hành an toàn

1. **Xác định loại workload:** dịch vụ chạy liên tục, batch job, migration hay tác vụ tạm thời.
2. **Chọn policy theo exit semantics:** quyết định khi nào exit code `0` hoặc khác `0` cần được chạy lại.
3. **Đánh giá khả năng chạy lặp:** bảo đảm thao tác có tính idempotent hoặc có transaction/checkpoint nếu retry có thể lặp tác dụng phụ.
4. **Thiết kế shutdown:** xử lý `SIGTERM`, đặt stop timeout phù hợp và tránh để PID 1 kết thúc trước khi ứng dụng dọn tài nguyên.
5. **Tách health khỏi process state:** dùng health check và hệ thống giám sát cho trường hợp tiến trình còn chạy nhưng ứng dụng không khỏe.
6. **Giới hạn retry:** chọn số lần thử hợp lý cho `on-failure`; không để lỗi dai dẳng tạo vòng lặp vô hạn mà không có cảnh báo.
7. **Quan sát và cảnh báo:** theo dõi `RestartCount`, exit code, OOMKilled, logs, events và thời gian sống mỗi lần chạy.
8. **Kiểm thử các tình huống dừng:** thử exit `0`, exit khác `0`, `docker stop`, daemon restart và health check thất bại trong môi trường staging.
9. **Chuẩn bị can thiệp:** ghi rõ khi nào cần dừng restart, sửa cấu hình, rollback image hoặc yêu cầu người vận hành xác nhận.

Restart policy là một phần của chiến lược phục hồi container. Nó giúp daemon tự khởi động lại tiến trình khi điều kiện phù hợp, nhưng chỉ hoạt động trong phạm vi vòng đời và exit status mà Docker theo dõi. Khi phân biệt rõ `no`, `on-failure`, `always`, `unless-stopped`, hiểu hành vi khi dừng thủ công hoặc daemon restart, và kết hợp process state với health monitoring, nhóm có thể chọn chính sách phù hợp cho từng dịch vụ mà không che khuất lỗi gốc hoặc tạo vòng lặp khởi động ngoài ý muốn.
