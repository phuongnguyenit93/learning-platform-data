# Rolling update, điều kiện dừng và khả năng rollback service

## Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

- Mô tả cách **Docker Swarm manager** duy trì trạng thái mong muốn của service bằng những **tasks** và vì sao thay đổi image/config có thể làm tasks bị thay thế.
- Thiết kế rolling update với `update-parallelism`, `update-delay`, `update-order`, `update-monitor`, `update-max-failure-ratio` và `update-failure-action`.
- Phân biệt **dừng cập nhật (pause)**, **tiếp tục bất chấp lỗi (continue)** và **tự động quay về cấu hình trước (rollback)**.
- Đọc và cấu hình **rollback policy riêng**: `rollback-parallelism`, `rollback-delay`, `rollback-order`, `rollback-monitor`, `rollback-max-failure-ratio` và `rollback-failure-action`.
- Sử dụng `docker service inspect`, `docker service ps --no-trunc`, `docker service ls`, `docker service logs` và `docker service rollback` để chẩn đoán tiến trình thay phiên bản.
- Hiểu vì sao task ở trạng thái `RUNNING` hoặc health check thành công **không tự bảo đảm ứng dụng đã sẵn sàng tiếp nhận request**.
- Lựa chọn `start-first`/`stop-first` theo concurrency, tài nguyên, port, stateful workloads và graceful shutdown.
- Cấu hình `deploy.update_config` / `deploy.rollback_config` cho stack chạy trên Swarm và phân biệt `docker stack deploy` với `docker compose up`.
- Thực hành cập nhật thành công, cố tình tạo **một task thất bại có kiểm soát**, quan sát auto-rollback và hoàn nguyên môi trường lab.
- Nêu được giới hạn của rollback: Swarm quay lại **service specification trước đó**, không tự phục hồi database, schema, file trong volume hoặc secrets đã bị ghi/đổi bên ngoài.
- Lập runbook rollout/rollback có quan sát, ngưỡng dừng, khả năng tương thích dữ liệu và phê duyệt cho môi trường production.

## 1. Tình huống: phát hành phiên bản mới nhưng không muốn thay tất cả cùng lúc

Một service web có 6 replicas. Nhóm cần triển khai image phiên bản mới, nhưng một lỗi cấu hình có thể khiến container khởi động rồi thoát ngay. Nếu cùng lúc thay cả 6 replicas, hệ thống có nguy cơ mất khả năng phục vụ.

**Rolling update** là quá trình thay các task của service theo từng đợt (batch), có thể kèm delay và chính sách phản ứng khi phát hiện task lỗi.

~~~text
Trước update:
  Service api: V1 V1 V1 V1 V1 V1

Batch 1 (parallelism = 2):
  Service api: V2 V2 V1 V1 V1 V1

Batch 2:
  Service api: V2 V2 V2 V2 V1 V1

Batch 3:
  Service api: V2 V2 V2 V2 V2 V2
~~~

Đây là sơ đồ logic, không cho biết thứ tự phân bổ từng node. Khi có sự cố ở một batch, Swarm quyết định **pause/continue/rollback** theo policy; trạng thái thực tại từng thời điểm có thể là **trộn phiên bản cũ và mới**.

**Rolling update giảm phạm vi sự cố; không tự tạo zero-downtime, không tự chạy migration an toàn và không tự đánh giá SLO của ứng dụng.**

## 2. Service, task, container: ba cấp cần phân biệt

~~~mermaid
flowchart TD
    M["Swarm manager<br/>Desired state: service replicas=3"] --> S["Service spec<br/>image, env, mounts, update policy"]
    S --> T1["Task slot 1"]
    S --> T2["Task slot 2"]
    S --> T3["Task slot 3"]
    T1 --> C1["Container A trên Node X"]
    T2 --> C2["Container B trên Node Y"]
    T3 --> C3["Container C trên Node Z"]
    S --> U["Update/rollback controller<br/>reconcile desired spec"]
    U -.-> T1
    U -.-> T2
    U -.-> T3
~~~

**Service** mô tả trạng thái mong muốn: image, command, env, replicas, networking, resource constraints, mounts và các policy.

**Task** là một đơn vị công việc do Swarm lên lịch cho service. Task đã đạt trạng thái terminal không được “hồi sinh” bằng cách đổi image trong container cũ; Swarm tạo **task mới** theo desired state.

**Container** là process runtime cụ thể triển khai một task trên một node. Một service update có thể khiến cùng một replica slot được đại diện bởi nhiều task IDs **ở những thời điểm khác nhau**.

Vì vậy không nên gọi thao tác update là “Docker thay file bên trong container đang chạy”. Nó thường là **thay thế container/task** bằng instance theo service specification mới.

## 3. Rolling update khác `docker run` và `docker compose up`

| Công cụ | Đối tượng quản lý | Update/rollback policy của Swarm? |
| --- | --- | --- |
| `docker run` | Một container trên daemon. | Không; người vận hành tự lên phương án recreate/rollback. |
| `docker compose up` | Ứng dụng Compose trên Docker Engine tương ứng. | Không phải Swarm scheduler; `deploy.update_config` không có cùng ý nghĩa thực thi Swarm khi dùng Compose local. |
| `docker service update` | Một Swarm service. | Có; Swarm manager thực thi `UpdateConfig` và `RollbackConfig`. |
| `docker stack deploy` | Nhiều Swarm services/stacks. | Có theo service specs do Swarm nhận, trong phạm vi định dạng được hỗ trợ. |

**Bẫy phổ biến:** Đặt `deploy.update_config.parallelism: 1` trong file Compose rồi chạy `docker compose up -d` **không có nghĩa** bạn đã dùng Swarm rolling update. Cần biết **đang điều phối bằng công cụ nào**, xem service task state ở đâu.

## 4. Update bắt đầu khi nào?

Một thay đổi service specification **ảnh hưởng container tasks**, như image, command, environment, mounts hay secrets/config references, thường khiến Swarm thay tasks theo update policy.

Ví dụ:

~~~bash
docker service update \
  --image registry.example.org/team/api:2.0 \
  my_api
~~~

Hostname và image name trên chỉ là **placeholder**; không chạy nguyên xi. Trong production cần dùng image/digest đã build/push và xác minh các nodes có thể pull.

Các thao tác có thể **không tự thay tasks**:

- Chỉ đổi `--update-parallelism` hoặc policy metadata.
- Chỉ cập nhật một số service settings không ảnh hưởng task template.

Khi muốn **rolling restart dù task template không đổi**:

~~~bash
docker service update \
  --force \
  --update-parallelism 1 \
  --update-delay 10s \
  my_api
~~~

**Cảnh báo:** `--force` thực sự thay tasks và có thể làm gián đoạn ứng dụng. Không dùng để “thử xem có tác dụng không” trên production.

## 5. `stop-first` và `start-first`: thay thế theo thứ tự nào?

Một update của replica slot gồm **task cũ** và **task mới**. Chính sách `order` quyết định chúng chồng lấn hay không.

### `stop-first`

~~~text
slot N:  [V1 running] ─ stop ─ [gap / scheduling] ─ [V2 starting] ─ [V2 running]
~~~

Swarm dừng task cũ trước rồi mới start task mới. Đây là default thường gặp trong Docker service update.

**Ưu điểm:** Không phải chạy đồng thời hai instance trong cùng slot; phù hợp khi dùng resource/port độc quyền hoặc workload không được phép có hai writers.

**Đánh đổi:** Có thể giảm số replicas đang phục vụ trong quá trình cập nhật; service một replica có thể bị gián đoạn.

### `start-first`

~~~text
slot N:  [V1 running ────────────── stop]
                  [V2 starting ─ V2 running ─────]
~~~

Swarm khởi động task mới **trước khi dừng task cũ**. Có thể giảm khoảng trống phục vụ khi startup nhanh và platform đủ resources.

**Không bảo đảm zero downtime**, vì:

- Process `RUNNING` có thể chưa mở cổng hoặc chưa sẵn sàng nghiệp vụ.
- Hai bản có thể đồng thời xử lý request/event.
- Host-mode published port cố định, thiết bị GPU, local lock, volume writer hoặc placement constraint có thể khiến overlap **không khả thi**.
- Swarm/ingress/load balancer có thể vẫn gửi traffic tới task vừa chuẩn bị dừng hoặc task chưa sẵn sàng nếu routing/healthcheck không được thiết kế đúng.

### Nguyên tắc lựa chọn

| Workload | Hướng ưu tiên | Điều kiện |
| --- | --- | --- |
| Stateless HTTP với nhiều replicas | Có thể dùng `start-first`. | Có headroom, readiness/health design, graceful drain. |
| Single replica HTTP | `start-first` có thể giảm downtime. | Không tranh chấp host port và có đủ tài nguyên. |
| Worker lấy message từ queue | Tùy queue/ack/idempotency. | Hai phiên bản có thể chạy đồng thời; không duplicate side effects. |
| Scheduler/cron singleton | Thường `stop-first` hoặc có leader election. | Tránh hai jobs chạy cùng lúc. |
| Database có writer độc quyền | Không coi Swarm `start-first` là DB failover strategy. | Dùng cơ chế HA/migration/backup chuyên biệt. |

## 6. `update-parallelism`: một đợt thay bao nhiêu task?

~~~bash
docker service update --update-parallelism 2 my_api
~~~

Với service replicated 10 tasks, parallelism 2 tương ứng **tối đa 2 tasks được cập nhật đồng thời** theo update controller. Khi đủ điều kiện, controller tiếp tục batch sau.

| Giá trị | Ý nghĩa thực tế | Rủi ro |
| --- | --- | --- |
| `1` | Thay từng task. | Chậm hơn nhưng phạm vi thay đổi mỗi đợt nhỏ. |
| `2`/`3` | Thay một nhóm nhỏ. | Cần lượng headroom phù hợp. |
| `0` | Cập nhật tất cả tasks cùng lúc. | Có thể mất toàn bộ khả năng phục vụ nếu bản mới lỗi. |

**Không suy luận rằng 10 replicas × parallelism 2 luôn hoàn thành trong đúng 5 lần thời gian startup**. Scheduler có thể chờ tasks, node resources, image pulls, update monitoring và network constraints.

### Bài toán capacity

Nếu service có 8 replicas, update `start-first`, parallelism 2, cluster có thể cần năng lực chạy khoảng **10 instances trong một thời điểm**, tùy cơ chế overlap. Đặt reservation CPU/memory phải tính thêm phần này.

### `global` và `replicated`

Service `replicated` đặt số replicas cụ thể; `global` thường chạy task trên mỗi node đủ điều kiện. Update policy vẫn là service-level behavior, nhưng số tasks thay đổi theo nodes/placement. `replicated-job`/`global-job` là **job mode khác**, không hỗ trợ update/rollback theo rolling policy như service liên tục.

## 7. `update-delay`: khoảng cách giữa các nhóm tasks

~~~bash
docker service update \
  --update-parallelism 2 \
  --update-delay 10s \
  my_api
~~~

Delay giúp:

- Giảm áp lực pull image và node/container restarts.
- Cho metrics và logs có thời gian phản ánh lỗi sau batch.
- Hạn chế tỷ lệ lưu lượng lập tức đi qua phiên bản mới.

Nhưng `delay` **không phải** một readiness gate và không tự kiểm tra business SLO. Nếu ứng dụng lỗi sau 3 phút mà delay chỉ 10 giây, một update có thể đã thay nhiều tasks trước khi canary monitor bên ngoài phát hiện.

**Ưu tiên:** kết hợp delay với `update-monitor`, healthchecks, synthetic traffic/SLO monitoring và quyết định rollout của đội vận hành.

## 8. `update-monitor`: cửa sổ phát hiện task lỗi

~~~bash
docker service update \
  --update-monitor 30s \
  my_api
~~~

Swarm dùng monitor duration sau mỗi task update để đánh giá sự cố theo update policy. Một task **không khởi động được** hoặc **dừng bất thường trong cửa sổ giám sát** có thể được tính là update failure.

### Ví dụ

~~~text
T0:         V2 task được tạo
T0 + 2s:    process RUNNING
T0 + 5s:    process exit 1
monitor:    30s
Result:     task failure được ghi nhận trong update window
~~~

Nếu process gặp lỗi **sau** monitor window, Swarm có thể tiếp tục restart/reschedule theo restart policy, nhưng lỗi đó không nhất thiết kích hoạt **update failure action** đã đặt cho rollout trước đó.

### Lưu ý về các giá trị mặc định

Docker Docs có trang/định dạng tài liệu ghi **default monitor khác nhau** theo tham chiếu CLI và diễn giải. Không xây bài tập/SLO dựa trên một default “nghe nói là 5 giây hay 30 giây”. **Trong release thực, đặt `--update-monitor` rõ ràng và kiểm tra `docker service inspect .Spec.UpdateConfig.Monitor`** trên Engine/version đích.

**Giới hạn:** Monitor không phải phép thử HTTP readiness; hãy thiết kế healthcheck và thử traffic ở cấp application.

## 9. `update-max-failure-ratio`: ngưỡng lỗi được chấp nhận

Giá trị nằm trong **[0, 1]** và biểu diễn tỉ lệ failures cho update.

~~~bash
docker service update \
  --update-max-failure-ratio 0 \
  my_api
~~~

| Giá trị | Ý nghĩa thực tiễn |
| --- | --- |
| `0` | Không chấp nhận update task failure theo cách controller tính. |
| `0.1` | Một mức sai hỏng khoảng 10% trong thống kê update; không đồng nghĩa “đúng một task” cho mọi batch. |
| `1` | Rất khoan dung với failures, thường không phù hợp deployment cần tự dừng khi lỗi. |

### Ví dụ lý thuyết

Với service 10 replicas, một policy có failure ratio 0.1 có thể cho phép một mức lỗi nhất định trước khi toàn update bị đánh dấu failed. Nhưng cách tính gắn với **tasks được update và trạng thái thực**, không nên tự suy ngưỡng theo mỗi batch chỉ bằng phép chia số replicas.

**Policy gợi ý cho workload nhạy cảm:** bắt đầu với `0` và parallelism nhỏ, sau đó điều chỉnh khi có bằng chứng từ canary, metrics và capacity test.

## 10. `update-failure-action`: tiếp tục, tạm dừng hay rollback?

~~~bash
docker service update \
  --update-failure-action rollback \
  my_api
~~~

| Giá trị | Hành vi khi update failure vượt ngưỡng | Ứng dụng thực tế |
| --- | --- | --- |
| `pause` | Tạm dừng rollout, giữ service ở trạng thái có thể trộn bản cũ/mới. | Muốn SRE đánh giá trước khi đổi thêm. |
| `continue` | Vẫn tiếp tục update các tasks còn lại. | Chỉ dùng khi có lý do chấp nhận từng task lỗi; rất rủi ro cho availability. |
| `rollback` | Tự động bắt đầu rollback về **previous service specification** theo rollback policy. | Giảm thời gian có bản lỗi khi tín hiệu failure đáng tin. |

### Pause không phải “hệ thống tự quay về bản cũ”

Khi update bị pause, các tasks đã update thành công **có thể vẫn chạy bản mới**. Những task chưa update có thể vẫn chạy bản cũ. Muốn khôi phục trạng thái đồng nhất, phải quyết định **resume update** hoặc **rollback** theo runbook.

### Continue không phải retry vô hạn

`continue` cho phép update controller tiếp tục dù đã ghi nhận failures; restart policy của task là cơ chế riêng. Nếu service lỗi toàn bộ, tiếp tục rollout có thể làm ảnh hưởng lớn hơn.

### Auto-rollback cũng có thể thất bại

Nếu image cũ không pull được, secrets bị xóa, node hết resources hoặc schema DB đã thay không tương thích, bản cũ **không thể phục hồi chỉ bằng rollback spec**.

## 11. Cấu hình update toàn diện qua CLI

Một chính sách mẫu dành cho service replicated:

~~~bash
docker service update \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-order start-first \
  --update-monitor 45s \
  --update-max-failure-ratio 0 \
  --update-failure-action rollback \
  my_api
~~~

**Lệnh ví dụ**, không chạy trên production: `my_api` là placeholder, `start-first` cần kiểm tra resource/port/stateful conflicts, và đặt nhiều flag này có thể không thay tasks ngay nếu chỉ thay policy.

Một bước cập nhật image có thể tách riêng sau khi policy được review:

~~~bash
docker service update \
  --image registry.example.org/team/api@sha256:ACTUAL_DIGEST \
  my_api
~~~

`ACTUAL_DIGEST` phải là digest thực đã verify, không chạy placeholder. Nếu muốn đảm bảo cấu hình rollout được chốt trước image deployment, **kiểm tra `docker service inspect` ngay trước khi đổi image**.

## 12. Rollback policy là cấu hình riêng với update policy

Sau khi service bị yêu cầu trở lại spec cũ, Swarm dùng **rollback config**, không đơn giản “chạy lại update policy đảo chiều”.

~~~bash
docker service update \
  --rollback-parallelism 1 \
  --rollback-delay 5s \
  --rollback-order stop-first \
  --rollback-monitor 30s \
  --rollback-max-failure-ratio 0 \
  --rollback-failure-action pause \
  my_api
~~~

| Tham số | Ý nghĩa |
| --- | --- |
| `rollback-parallelism` | Số tasks rolled back tối đa cùng lúc; `0` có thể đổi tất cả cùng lúc. |
| `rollback-delay` | Khoảng cách giữa các nhóm rollback. |
| `rollback-order` | `stop-first` hoặc `start-first` khi quay lại spec cũ. |
| `rollback-monitor` | Cửa sổ quan sát lỗi sau mỗi task rollback. |
| `rollback-max-failure-ratio` | Tỉ lệ lỗi được chấp nhận trong rollback. |
| `rollback-failure-action` | `pause` hoặc `continue` khi rollback vượt ngưỡng; **không có giá trị rollback lồng nhau**. |

**Không mặc định rollback phải nhanh nhất:** Nếu rollback bản cũ gây va chạm state hoặc thiếu capacity, `parallelism=0` có thể làm tình hình tệ hơn. Cần đánh giá rủi ro hồi phục tương tự rollout.

## 13. Rollback thủ công: lệnh nào được hỗ trợ?

Hai cách được Docker CLI mô tả:

~~~bash
# Cú pháp rõ ràng:
docker service rollback my_api

# Cú pháp khác:
docker service update --rollback my_api
~~~

Cả hai đều yêu cầu gọi từ **Swarm manager node** và quay về cấu hình dịch vụ trước lần update phù hợp.

### Không trộn rollback với tùy chọn sửa service trong cùng một lệnh

Tài liệu có một số ví dụ cũ kết hợp `--rollback` với flags update. Tài liệu Swarm services cũng cảnh báo `--rollback` không được dùng cùng các cờ khác trong các CLI/version mới. **Cách ít mơ hồ là dùng `docker service rollback SERVICE` hoặc `docker service update --rollback SERVICE` đứng riêng**, còn rollback policy đã được cấu hình trước đó.

### Rollback không phải “revert bất kỳ commit nào”

Swarm lưu service spec trước đó để rollback, không thay cho hệ thống release history nhiều phiên bản. Nếu cần rollback đến release cách đây nhiều lần, dùng **artifact digest/config cụ thể đã lưu** và thực hiện một deployment có kiểm chứng.

## 14. UpdateStatus, desired state và dấu hiệu quyết định

~~~bash
docker service inspect --pretty my_api
docker service inspect --format '{{json .UpdateStatus}}' my_api
docker service inspect --format '{{json .Spec.UpdateConfig}}' my_api
docker service inspect --format '{{json .Spec.RollbackConfig}}' my_api
~~~

Một output có thể mang thông tin:

~~~json
{
  "State": "paused",
  "StartedAt": "2026-11-30T01:00:00Z",
  "Message": "update paused due to failure or early termination of task ..."
}
~~~

Đây là JSON **minh họa**; timestamp/message thực phụ thuộc Engine và lần update. Một số trạng thái thường gặp: `updating`, `paused`, `completed`, `rollback_started`, `rollback_paused`, `rollback_completed`.

**Cần xem đồng thời:**

- `.Spec`: desired service configuration hiện tại.
- `.PreviousSpec` (nếu có): previous service config dùng cho rollback.
- `.UpdateStatus`: trạng thái/phản hồi gần nhất của update/rollback.
- `docker service ps`: **tasks thực sự** đang RUNNING/FAILED/REJECTED ở các nodes.
- `docker service ls`: replicas đang chạy/được yêu cầu, ví dụ `2/3`.

Không kết luận “rollback đã phục hồi” chỉ vì `UpdateStatus=rollback_completed`. Cần cả health/traffic/business metrics và xác minh đồng nhất image/command/env trên replicas mới.

## 15. `docker service ps --no-trunc`: quan sát task history

~~~bash
docker service ps my_api
docker service ps --no-trunc my_api
~~~

Kết quả có thể cho một slot:

~~~text
api.1          my-image:v2   nodeA   Running    Running 12s
 \_ api.1      my-image:v1   nodeA   Shutdown   Shutdown 20s
~~~

Trong một update lỗi:

~~~text
api.2          my-image:v1   nodeB   Running    Running 40s
 \_ api.2      my-image:v2   nodeB   Shutdown   Failed 15s  "task: non-zero exit ..."
~~~

Các output này **mang tính minh họa**, không bắt buộc trùng trình tự/format. `--no-trunc` giúp xem task IDs, image digest resolved (nếu có) và error messages đầy đủ.

### Task history có giới hạn

Swarm manager lưu số lượng task histories theo cấu hình `task-history-limit`. Tasks quá cũ có thể không còn trong `docker service ps`. Vì vậy:

- Lưu release events, deployment ID và task/error logs ở hệ thống quan sát tập trung.
- Đừng xem task cũ không còn xuất hiện là bằng chứng “chưa từng lỗi”.
- Không tự thay retention/history limit trên production chỉ để có thêm một dòng lịch sử nếu chưa tính tài nguyên manager.

## 16. Log ở cấp service và log driver

~~~bash
docker service logs --tail 50 --timestamps my_api
docker service logs --tail 30 --follow my_api
~~~

Theo Docker Docs, `docker service logs` hoạt động với services dùng **`json-file` hoặc `journald`**. Không tự kỳ vọng lệnh này có đầy đủ log nếu service dùng `local` hoặc remote logging driver khác.

Nếu log command không được hỗ trợ:

1. Kiểm tra logging driver của service/containers.
2. Đọc log collector tương ứng hoặc node-level logs theo quyền của bạn.
3. Dùng `docker service ps --no-trunc` để lấy reason/exit states.
4. Kiểm tra container logs ở **node chứa task** nếu vẫn tồn tại và driver hỗ trợ.

**Không in toàn bộ secrets vào logs** hoặc dùng `docker service inspect` trên màn hình/log CI công khai; service spec có thể chứa env/labels và những thông tin vận hành không nên tiết lộ.

## 17. Healthcheck và readiness: Swarm thực sự thấy gì?

Image `HEALTHCHECK` hoặc service `--health-cmd` kiểm tra một tín hiệu sức khỏe process/container:

~~~dockerfile
HEALTHCHECK --interval=10s --timeout=2s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/health || exit 1
~~~

Đây là **đoạn ví dụ**, image phải có `wget` hoặc binary tương đương; endpoint `/health` phải được ứng dụng cung cấp.

### Ba trạng thái khác nhau

| Lớp | Câu hỏi | Hạn chế |
| --- | --- | --- |
| Process/task `RUNNING` | Container process đã chạy chưa? | Có thể chưa init cache, schema hoặc listener. |
| Container healthcheck | Một điều kiện kiểm tra cục bộ có đạt không? | Có thể chỉ là liveness, chưa chắc xử lý request thật. |
| Readiness/SLO bên ngoài | Request business qua ingress/auth/DB có thành công không? | Cần đo từ client/load balancer/monitor, Swarm không tự phân tích mọi SLO. |

Task chết hoặc bị đánh dấu unhealthy có thể dẫn tới thay task theo cơ chế Swarm/runtime; cách sự cố được ghi vào update window phụ thuộc cấu hình healthcheck/restart/update monitor. **Đừng mặc định healthcheck “healthy” là điều kiện Swarm bắt buộc phải chờ để gửi mọi traffic tới task mới**, như một Kubernetes readiness probe riêng biệt.

### Đề xuất

- Tách `/live` (process còn sống) và `/ready` (đủ điều kiện phục vụ) khi có thể.
- Healthcheck không thực hiện destructive DB migration hay thao tác ghi phức tạp.
- Phải thử **request thật qua ingress** và business latency/errors trong canary/rolling rollout.
- Đặt `update-monitor` đủ thời gian để startup/crash sớm lộ ra, nhưng không coi nó là giải pháp thay thế canary observability.

## 18. Graceful shutdown và stop grace period

Khi Swarm dừng task cũ, Docker gửi stop signal (thường `SIGTERM` theo image/runtime config) và cho process thời gian kết thúc trước khi force-kill theo timeout.

~~~bash
docker service update \
  --stop-grace-period 30s \
  my_api
~~~

Để giảm request bị cắt:

1. Process chính nhận stop signal, không nuốt tín hiệu ở shell wrapper.
2. Ngừng nhận request mới hoặc trở nên unavailable theo cơ chế load balancing phù hợp.
3. Cho request đang xử lý hoàn tất trong timeout.
4. Đảm bảo worker ACK/requeue job đúng và có idempotency.
5. Đóng tài nguyên/network connections rồi exit.

**Không coi `start-first` là đủ để zero-downtime** nếu app xử lý SIGTERM sai hoặc load balancer tiếp tục route tới task sắp dừng.

## 19. Cập nhật image: tag, digest và node consistency

Một tag:

~~~text
registry.example.org/team/api:2.0
~~~

có thể được trỏ lại tới artifact khác theo chính sách registry. Swarm manager thường cố resolve tag thành digest lúc tạo/cập nhật service để các worker dùng cùng nội dung khi pull, nhưng **việc resolve có thể thất bại** do network/auth/registry.

### Rủi ro khi không pin artifact

- Node A có image cache khác Node B.
- Registry tag bị thay đổi giữa các lần rollout.
- Một node không có quyền pull image hoặc thiếu platform tương thích.
- Rollback về spec cũ không thành công nếu image cũ đã bị xóa khỏi registry/cache.

**Thực hành:** Ghi image digest/image index/platform phù hợp và nguồn tin cậy của artifact, retention bản cũ cho rollback, registry credentials theo least privilege và test khả năng pull trên các nodes.

~~~bash
# Inspect image reference mà service đang muốn chạy.
docker service inspect \
  --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' \
  my_api
~~~

Không nhầm image tag trong release notes với **digest thực được service pin/đang chạy**. Nếu dùng `--no-resolve-image`, hành vi resolve digest cũng thay đổi; cần đánh giá nhất quán nội dung trên từng node.

## 20. Registry credentials và quyền truy cập image khi rollback

Với private registry, manager/worker nodes cần khả năng lấy đúng image artifact:

~~~bash
# Minh họa: gửi thông tin xác thực registry hiện có tới Swarm agents khi cần.
docker service update \
  --with-registry-auth \
  --image REGISTRY_HOST/team/app@sha256:ACTUAL_DIGEST \
  my_api
~~~

Chỉ chạy khi bạn được phép phân phối credentials theo quy trình tổ chức. `REGISTRY_HOST` và `ACTUAL_DIGEST` là placeholders. `--with-registry-auth` không bảo đảm:

- Image cũ còn tồn tại trong registry ở thời điểm rollback.
- Token không hết hạn hoặc bị thu hồi.
- Registry đáp ứng đủ nhanh/được các nodes kết nối tới.
- Artifact support đúng OS/CPU architecture của node.

**Không đưa registry password trực tiếp vào `docker service update --env-add`**, image label hay log công khai. Dùng credential management/secret scope phù hợp với hạ tầng.

### Một điều kiện rollback thường bị bỏ sót

Nếu deploy V2 và xóa ngay V1 để tiết kiệm registry storage, Swarm có thể biết **spec V1** nhưng worker không thể pull V1 khi rollback. Artifact retention là một phần của **rollback readiness**, không chỉ cleanup policy.

## 21. Placement, node availability và tài nguyên ảnh hưởng rollout

Task mới cần có node hợp lệ để scheduler chạy:

| Điều kiện | Triệu chứng khi update | Phương án phân tích |
| --- | --- | --- |
| Placement constraints quá chặt | Task ở `Pending` hoặc `Rejected`. | `docker service inspect`, `docker node ls/inspect`. |
| CPU/memory reservations vượt capacity | Không schedule được task mới. | Kiểm resource reservations và available nodes. |
| `start-first` cần chạy overlap | Task V2 không có chỗ khi V1 còn running. | Headroom/scheduler placement, cân nhắc `stop-first`. |
| Node ở trạng thái `Drain`/`Down` | Tasks di chuyển, update bị trễ. | Xác minh node availability, network và agent health. |
| Image pull fail | `Rejected`/`Failed` với image error. | Registry auth, image/platform, DNS/TLS. |
| Host-mode published port đã bị chiếm | Container mới không bind được port. | Port publishing mode, start order, placement. |
| Volume local chỉ tồn tại ở node cũ | Task mới không có đúng data. | Storage driver/shared volume/placement constraints. |

### Kiểm tra read-only

~~~bash
docker node ls
docker service inspect --pretty my_api
docker service ps --no-trunc my_api
~~~

`docker node ls` chỉ chạy với quyền Swarm manager phù hợp. **Không drain hay thay placement của production node để “tạo lại update”** trước khi hiểu các service đang chạy trên node đó.

## 22. Networking và độ sẵn sàng trong lúc overlap

Docker Swarm có thể cung cấp service discovery, VIP và ingress routing mesh. Điều đó giúp clients kết nối tới service với tên/port ổn định, nhưng **không loại bỏ nhu cầu kiểm tra phiên bản ứng dụng mới**.

### Ba lớp ảnh hưởng kết nối

1. **Ứng dụng:** listener đã bind chưa, có xử lý request và dependency readiness không?
2. **Swarm service/endpoint:** task nào đang running, endpoint_mode `vip` hay `dnsrr`, overlay/ingress có hoạt động không?
3. **External LB/proxy:** health checks, drain, sticky sessions, connection lifetime và retry behavior.

Với `start-first` có thể có giai đoạn **nhiều process hơn số replicas mong muốn**, và cả V1/V2 phục vụ song song.

### Trường hợp nguy hiểm

- API V2 bắt đầu ghi một schema mới trong khi V1 vẫn đọc schema cũ.
- Client có sticky session tới task V1 đang dừng.
- Websocket/long-poll chưa được drain.
- Scheduler V1 và V2 cùng phát một event hai lần.
- Tất cả host port chỉ chấp nhận một process trên một node.

Do đó cần external/synthetic traffic test theo release criteria, không chỉ chờ Swarm báo cập nhật hoàn tất.

## 23. Database và persistent volumes: rollback service spec không rollback dữ liệu

Một chuỗi phát hành:

~~~text
T0: Service V1 + database schema S1
T1: Migration S1 -> S2 (data changed)
T2: Deploy service V2 (writes data using S2)
T3: V2 thất bại, Swarm rollback service -> V1

Vấn đề: V1 có thể không tương thích schema S2.
~~~

**Swarm rollback chỉ quay lại phiên bản service specification**, không:

- Hoàn tác database migrations.
- Khôi phục rows đã được cập nhật/xóa.
- Chuyển volume local qua một node khác.
- Phục hồi file đã bị container mới ghi đè.
- Hủy API side effects gửi tới queue, email hoặc hệ thống thanh toán.
- Hoàn tác secrets/config objects ngoài phạm vi service references.

### Mẫu migration có thể đảo ngược về mặt tương thích

- **Expand:** thêm cột/index/format mới tương thích ngược, V1 vẫn chạy được.
- **Deploy:** V2 sử dụng cả format cũ và mới nếu cần, dùng feature flag.
- **Observe:** canary/rolling rollout, theo dõi errors/latency/data integrity.
- **Contract:** chỉ xóa legacy schema sau khi chắc chắn không rollback sang V1 nữa.

**Không áp dụng bừa** một lệnh down-migration lên production vì service tự rollback. DB rollback/restore có thể phá dữ liệu mới; chỉ quyết định theo database-native runbook, backup nhất quán và business owner.

## 24. Stateful services và local volume trên nhiều nodes

Trong Swarm, named volume với default `local` driver thường gắn với **host node cụ thể**. Service task chuyển node không có nghĩa dữ liệu được tự di chuyển theo.

~~~text
Node A: local volume orders-data (dataset A)
Node B: local volume orders-data (dataset B, có thể rỗng)

Task bị reschedule sang Node B
  -> tên volume giống nhưng dữ liệu khác
~~~

Với database hoặc stateful workload:

- Cần shared/persistent storage được thiết kế phù hợp hoặc placement affinity và HA/backup.
- Không start hai instances cùng ghi vào một data directory nếu DB không hỗ trợ.
- Thử node failure/rollback trên staging có dữ liệu giả và metrics nhất quán.
- Một update policy đúng vẫn có thể làm service **nhìn thấy dữ liệu khác** nếu storage/placement sai.

**Bài rolling update chủ yếu áp dụng ví dụ stateless service.** Đừng biến nó thành hướng dẫn HA DB bằng cách đặt replicas=3 rồi share một volume.

## 25. Worker queues, cron và các side effects khó rollback

Khi hai phiên bản worker chạy overlap (`start-first`), mỗi worker có thể cùng consume jobs từ queue. Nếu xử lý không idempotent:

- Job retry có thể bị thực hiện lại.
- Các bản V1/V2 có thể serialize message khác nhau.
- Scheduler tạo hai lần cùng một tác vụ theo lịch.
- Task bị dừng lúc đang thực hiện side effect chưa ACK có thể được queue redeliver.

### Thiết kế an toàn hơn

| Rủi ro | Biện pháp |
| --- | --- |
| Duplicate job | Idempotency key, transactional outbox/inbox, dedup theo nghiệp vụ. |
| Job quá dài | Graceful shutdown, job lease/timeout, checkpoint và retry. |
| V1/V2 không tương thích message | Versioned message schema, backward-compatible consumers. |
| Singleton scheduler overlap | Leader election/locking hoặc `stop-first` với plan rõ. |
| Side effect đã thực hiện | Compensation workflow, không trông chờ Swarm rollback. |

**Rolling update chỉ điều phối container lifecycle; không cung cấp exactly-once business semantics.**

## 26. Secrets/configs và các phụ thuộc khi quay lui

Swarm service spec có thể tham chiếu:

- Docker secrets/configs theo ID/name.
- Environment variables.
- Network aliases/endpoints.
- Volumes, mounts và read-only settings.
- Service labels, user, command và image.

Trước khi deploy, hãy xác minh cả **V1 và V2** có thể chạy với các secrets/config objects/DB schema vẫn đang được giữ. Nếu V2 cần secret mới, đừng xóa secret cũ ngay khi rollout bắt đầu.

### Bẫy versioning

Secrets và configs thường được tạo như objects độc lập rồi gắn vào service; thay đổi tên/reference có thể đòi recreate tasks. Rollback spec cũ có thể phụ thuộc object cũ còn khả dụng.

**Bảo vệ dữ liệu nhạy cảm:** Không in giá trị secrets vào `docker service inspect`, CI logs, health endpoint hoặc bug report. Chỉ kiểm tra metadata/references và khả năng mở secret theo cơ chế được phép.

## 27. Compose Deploy Specification: diễn đạt policy bằng YAML

Với stack deploy trên Docker Swarm, một mô hình tham khảo:

~~~yaml
version: "3.8"

services:
  api:
    image: registry.example.org/team/api:2.0
    deploy:
      mode: replicated
      replicas: 4
      update_config:
        parallelism: 1
        delay: 10s
        failure_action: rollback
        monitor: 45s
        max_failure_ratio: 0
        order: start-first
      rollback_config:
        parallelism: 1
        delay: 5s
        failure_action: pause
        monitor: 30s
        max_failure_ratio: 0
        order: stop-first
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1:8080/health"]
      interval: 10s
      timeout: 2s
      retries: 3
~~~

**Đây là cấu hình minh họa, không thể chạy trực tiếp** nếu image không tồn tại, không có `wget`, không có endpoint health, registry không truy cập được hoặc nguồn dữ liệu chưa phù hợp.

### Giải thích quan trọng

- `deploy.update_config` và `deploy.rollback_config` là **Swarm deployment policy**, không phải command-line options cho Dockerfile.
- `parallelism` và `delay` giới hạn tốc độ thay tasks.
- `failure_action: rollback` tự yêu cầu quay lại service spec trước đó khi update failure vượt ngưỡng.
- `rollback_config.failure_action` chỉ nhận `pause` hoặc `continue`.
- `healthcheck` là process-level signal; cần kiểm chứng integration với workload/traffic.

Docker Compose Specification là định dạng nhiều mục đích; `deploy` có tính tùy chọn tùy orchestrator. **Đừng dùng `docker compose up` để diễn tập Swarm rolling update**.

## 28. `docker stack deploy` khác `docker compose up` như thế nào?

~~~bash
# Chỉ chạy trên swarm manager được phép.
docker stack deploy -c stack.yml demo
docker stack services demo
docker stack ps --no-trunc demo
~~~

Docker Docs nêu `docker stack deploy` còn dùng **legacy Compose file version 3 format** và **không tương thích đầy đủ** với Compose Specification mới hiện nay. Vì vậy:

- Không giả định mọi Compose property (`build`, `depends_on`, `profiles`, `develop`...) đều được stack deploy thực thi giống local Compose.
- Với Swarm, cần image đã **build/push** tới registry các nodes có thể pull; `docker stack deploy` không thay cho `docker compose build`.
- Kiểm tra parser hỗ trợ fields nào; các properties không hỗ trợ có thể bị bỏ qua hoặc tạo cảnh báo.
- Khi dùng `deploy.update_config`, xác minh service `Spec.UpdateConfig` sau stack deploy.
- Stack deploy có thể **cập nhật service spec** trong khi automation khác cũng chạy `docker service update`: nguy cơ config drift.

**Không dùng đồng thời** một pipeline stack deploy và một pipeline `docker service update` trên cùng service mà không có thiết kế source-of-truth/idempotency. Stack apply lại có thể ghi đè các hotfix đã làm ở CLI.

## 29. Rollout từ declarative stack: giữ một nguồn cấu hình thống nhất

Một phương án CI/CD:

~~~text
Source commit + tested image digest
       |
       v
Stack manifest (policy + digest + configs)
       |
       v
docker stack deploy -c stack.yml PROD_STACK
       |
       v
docker stack services / ps --no-trunc
       |
       v
service inspect UpdateStatus + external canary metrics
       |
       v
approve/hold/rollback theo runbook
~~~

Trong trường hợp auto-rollback xảy ra, stack manifest trên repository **có thể vẫn mô tả V2**, trong khi Swarm đã phục hồi V1. Nếu CI tự `docker stack deploy` lại file V2 ngay sau đó, nó có thể **tái triển khai bản lỗi**.

### Cần làm khi rollback

1. Ghi sự kiện rollback và release ID.
2. Đóng băng automation tự deploy lại artifact lỗi.
3. Cập nhật source-of-truth/commit/feature flags theo quy trình.
4. Phân tích nguyên nhân thay vì chạy lại cùng spec vô hạn.
5. Chỉ cho phép retry khi đã có fix, validation hoặc exception được phê duyệt.

**Rollback ở runtime và Git revert là hai thao tác khác nhau.** Một thao tác không tự đồng bộ thao tác kia.

## 30. Điều kiện dừng: lỗi task là một loại tín hiệu, không phải toàn bộ SLO

Ba tập tín hiệu nên phân biệt:

| Tín hiệu | Có thể Swarm dùng tự động trong update? | Ai chịu trách nhiệm? |
| --- | --- | --- |
| Task không start được/exit bất thường trong monitor window | Có, theo update controller. | Swarm manager/runtime. |
| Healthcheck báo unhealthy dẫn tới task failure theo Engine/runtime | Có thể ảnh hưởng lifecycle và update detection; cần kiểm chứng version/config. | App healthcheck + Docker Engine. |
| HTTP 5xx, p95 latency, business conversion, external dependency, dữ liệu sai | Không được Swarm hiểu hoàn toàn chỉ qua `update-monitor`. | SRE/observability/canary gates. |
| Regression chức năng chỉ xuất hiện sau một giờ | Có thể nằm ngoài update monitor. | Continuous monitoring và manual rollback/hotfix policy. |

### Một release gate có thể gồm

- Ít nhất số replicas mong muốn đang RUNNING.
- Không có unexpected failed/rejected tasks trong `docker service ps`.
- Synthetic requests qua VIP/ingress thành công.
- Error rate/latency không vượt ngưỡng SLO đã đặt.
- Dependency health (DB/queue/storage) được kiểm tra an toàn.
- Trạng thái data/schema có thể rollback sang V1 nếu cần.
- Có approver hoặc automation đáng tin để dừng rollout khi metrics xấu.

**Ngưỡng SLO không do Docker Swarm tự suy ra.** Nếu muốn rollout dừng do 5xx, cần external controller/automation hoặc người vận hành quyết định `docker service rollback`.

## 31. Phân biệt failure action và restart policy

**Update policy** trả lời: khi thay tasks sang spec mới gặp lỗi, **quá trình rollout** sẽ dừng/tiếp tục/quay lại?

**Restart policy** trả lời: khi **một task/container** thất bại hoặc hoàn thành, scheduler có nên tạo task thay thế không và theo giới hạn nào?

~~~yaml
services:
  api:
    image: example/api:2.0
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
        window: 60s
      update_config:
        parallelism: 1
        monitor: 30s
        failure_action: rollback
        max_failure_ratio: 0
~~~

Đây là đoạn minh họa các policy trong Compose Deploy Specification; image giả định chưa tồn tại.

### Hai lớp có thể tương tác

Một process exit sớm có thể làm task bị restart. Nếu nó liên tục thất bại trong update monitor window, Swarm có thể đánh dấu update failure. Nhưng **restart policy và update policy vẫn là hai cơ chế khác nhau**; bạn phải kiểm chứng bằng `docker service ps --no-trunc` và `UpdateStatus`.

### Không “chữa” lỗi rollout bằng retry vô hạn

Nếu V2 crash do missing config, restart nhiều lần không làm config xuất hiện. Nó có thể tạo thêm tải, log spam và làm khó chẩn đoán. Tốt hơn là chặn bản lỗi, giữ logs/error và rollback/sửa config có kiểm soát.

## 32. Cửa sổ quan sát so với startup time

Giả sử image V2 có:

~~~text
Pull image:          20 s
Init runtime:        10 s
Warm cache:          35 s
Business readiness: +10 s
~~~

Nếu `update-monitor=5s`, lỗi chỉ xuất hiện lúc warm cache có thể bị bỏ lỡ trong update window. Nhưng đặt `monitor=5m` cũng không tự giúp nếu bạn chỉ kiểm tra **process alive** mà không có app readiness/SLO signal.

### Thiết kế theo thời gian thực tế

1. Đo startup distributions trên staging/production-like nodes.
2. Phân biệt pull/scheduling time với app initialization.
3. Đặt healthcheck start period/interval/retries hợp lý để tránh false positives.
4. Đặt `update-monitor` đủ để các failure modes **có thể quan sát qua task lifecycle** xảy ra.
5. Chạy external canary/synthetic probe cho nghiệp vụ, timeout/latency/5xx.
6. Không tăng `max-failure-ratio` như một cách che startup lỗi đã biết.

**Lưu ý:** Thời gian trong bảng chỉ là ví dụ; mỗi app khác nhau, và `monitor` không thay thế mọi bước canary gating.

## 33. Khi task ở `Pending`, `Rejected`, `Failed` hoặc `Shutdown`

| Trạng thái task | Cần đọc gì? | Điều không được suy |
| --- | --- | --- |
| `Pending` | Scheduling/node resources, constraints, image, capacity. | Không tự coi là lỗi code V2. |
| `Preparing`/`Starting` | Pull/setup/mount/startup progress. | Không tự coi là readiness thành công. |
| `Running` | Process đã chạy; kiểm tra health/app. | Không tự cho rằng SLO đạt. |
| `Rejected` | Lỗi node/daemon từ chối task, image/device/network. | Không mặc định chỉ cần tăng replicas. |
| `Failed` | Exit/errors, health failure, runtime issues. | Không bỏ qua nếu update policy đã pause. |
| `Shutdown` | Desired task bị stop trong update/scale/rollback. | Không coi mọi `Shutdown` là bất thường. |
| `Orphaned` | Manager không còn chắc task status/có vấn đề node. | Cần đánh giá node availability và reconciliation. |

### Bộ lệnh chẩn đoán cơ bản

~~~bash
docker service ls
docker service ps --no-trunc my_api
docker service inspect --pretty my_api
docker service inspect --format '{{json .UpdateStatus}}' my_api
docker node ls
~~~

**Không thử `docker service rm my_api` chỉ vì có failed tasks**. Xóa service là thao tác thay đổi hạ tầng, không phải cách khôi phục dữ liệu hoặc rollout.

## 34. Tiêu chí thành công cần xác minh sau update/rollback

| Phạm vi | Bằng chứng tối thiểu |
| --- | --- |
| Desired spec | `docker service inspect` cho đúng image/digest/env/policy. |
| Tasks | `docker service ps --no-trunc` có expected replicas Running, không còn unexpected failures. |
| Update controller | `.UpdateStatus.State` đã kết thúc/rollback đúng và message nhất quán. |
| Networking | Synthetic probe qua đúng published endpoint/ingress. |
| Application | Key business transaction và response schema đúng. |
| Data | DB schema tương thích, không có dữ liệu mất/hỏng do side effects. |
| Observability | Logs/metrics đủ cho điều tra, không lộ secrets. |
| Deployment record | CI/source-of-truth phản ánh artifact hiện thực, không tự deploy lại bản lỗi. |

**`docker service ls` hiển thị `3/3` là cần nhưng không đủ**. Nó chỉ chứng minh 3 replicas theo trạng thái task, không chứng minh business request 100% thành công.

## 35. Lab A — môi trường an toàn và điều kiện trước khi chạy

Mục tiêu: tạo **một replicated service vô trạng thái** trên **Swarm một node riêng để thực hành**, cập nhật một biến môi trường, cố tình làm task mới exit 42, quan sát update failure và **automatic rollback**.

### An toàn trước khi bắt đầu

- Chỉ dùng Docker Engine/VM/test daemon **mà bạn có toàn quyền quản trị và không chứa workload quan trọng**.
- Không chạy các lệnh thay đổi Swarm nếu Docker CLI đang trỏ đến production/shared cluster.
- Lab cần Swarm manager. Swarm mode service commands không hoạt động trên daemon chưa tham gia Swarm hoặc trên worker không có quyền manager.
- Image `alpine:3.21` phải pull được hoặc đã ở local image cache của node lab.
- Không dùng volumes, secrets, host bind mounts, published ports, Docker socket hoặc privileged containers.
- Không chạy `docker swarm leave --force` để “dọn lab” nếu Engine đã nằm trong Swarm trước khi bài bắt đầu.
- Tên `sw006-demo` phải chưa thuộc service khác; nếu đã có thì chọn tên khác và thay nhất quán.
- Các lệnh CLI Bash phía dưới dùng cú pháp **Bash/Zsh/WSL**. Trên PowerShell native, viết từng lệnh một dòng và điều chỉnh shell quoting; không chép nguyên dấu `\` của Bash.

### Preflight chỉ đọc

~~~bash
docker context show
docker version
docker info --format 'Engine={{.Name}} Swarm={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'
docker service ls
docker image ls alpine
~~~

Nếu `docker service ls` báo "not a swarm manager", **dừng lab thay đổi service**. Chỉ tiếp tục sau khi xác minh đây là Engine lab.

### Khởi tạo Swarm nếu Engine lab hoàn toàn mới

Trên một **Docker Engine lab riêng, chưa gia nhập Swarm**:

~~~bash
docker swarm init
docker node ls
~~~

`docker swarm init` thay đổi trạng thái hạ tầng, do đó chỉ chạy khi bạn **chủ động chuẩn bị VM/Engine thử nghiệm**. Nó có thể yêu cầu `--advertise-addr` nếu host nhiều NIC; dùng địa chỉ host lab **thực**, không bịa IP. Với Swarm đã có sẵn và được phép lab, bỏ qua init, nhưng phải có quyền manager và không có workload ngoài bài.

### Swarm một node và giới hạn diễn giải

Swarm manager có thể chạy các tasks ngay trên manager node nếu node ở trạng thái Active/eligible. Bạn vẫn quan sát được update/rollback lifecycle, nhưng **không mô phỏng** đầy đủ:

- Image pull phân tán qua nhiều nodes.
- Node failure, quorum của nhiều managers.
- Network partition hoặc overlay multi-host.
- Placement availability và HA của cluster thật.

Vì vậy lab là **bài thực hành về update controller**, không phải test đầy đủ Swarm HA.

## 36. Lab B — tạo service với update/rollback policy rõ ràng

Trong Bash/Zsh/WSL, sau preflight:

~~~bash
docker service create \
  --name sw006-demo \
  --replicas 3 \
  --restart-condition none \
  --update-parallelism 1 \
  --update-delay 2s \
  --update-order stop-first \
  --update-monitor 10s \
  --update-max-failure-ratio 0 \
  --update-failure-action rollback \
  --rollback-parallelism 1 \
  --rollback-delay 2s \
  --rollback-order stop-first \
  --rollback-monitor 10s \
  --rollback-max-failure-ratio 0 \
  --rollback-failure-action pause \
  --log-driver json-file \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  --env LAB_FAIL=0 \
  --env LAB_LABEL=v1 \
  alpine:3.21 \
  sh -c 'if [ "$LAB_FAIL" = "1" ]; then echo "intentional_failure"; exit 42; fi; echo "started:$LAB_LABEL"; exec sleep 3600'
~~~

### Service chạy gì?

~~~sh
if [ "$LAB_FAIL" = "1" ]; then
    echo "intentional_failure"
    exit 42
fi

echo "started:$LAB_LABEL"
exec sleep 3600
~~~

Đây là nội dung logic truyền cho `sh -c` trong service. Khi `LAB_FAIL=0`, task in một dòng khởi động và chạy `sleep`. Khi `LAB_FAIL=1`, task **thoát mã 42** trước khi chạy sleep. Không truy cập hệ thống ngoài hay ghi dữ liệu vào host.

### Vì sao chọn các policy trên?

- `3 replicas` đủ để thấy update thay từng task.
- `parallelism=1` giúp dễ đọc task history.
- `delay=2s` chỉ là khoảng cách lab; production cần sizing riêng.
- `monitor=10s` đủ cho lỗi start ngay của ví dụ.
- `max-failure-ratio=0` yêu cầu phát hiện thất bại ngay.
- `failure-action=rollback` yêu cầu tự quay về spec trước.
- `restart-condition=none` tránh retry loop làm nhiễu minh họa; **không phải khuyến nghị mặc định cho production service liên tục**.
- `json-file` giúp `docker service logs` hoạt động trong lab; `2m×2` giới hạn log local.
- Task có thể chạy đến 3600 giây nếu không dọn; sau lab cần `docker service rm sw006-demo`, không để lại process không cần.

## 37. Lab C — đọc policy và trạng thái đầu tiên

~~~bash
docker service ls
docker service inspect --pretty sw006-demo
docker service inspect --format '{{json .Spec.UpdateConfig}}' sw006-demo
docker service inspect --format '{{json .Spec.RollbackConfig}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
docker service logs --tail 20 sw006-demo
~~~

Kỳ vọng:

- Replicated service có `3/3` tasks đang Running **sau khi scheduling/startup hoàn tất**.
- `UpdateConfig` có `Parallelism=1`, `Delay` khoảng 2 giây, `FailureAction=rollback`, `MaxFailureRatio=0`.
- `RollbackConfig` có policy độc lập.
- `Env` chứa `LAB_FAIL=0` và `LAB_LABEL=v1`.
- Logs in `started:v1` cho những tasks đã khởi động.

**Không dựa vào output JSON tuyệt đối giống ví dụ**: duration trong Engine API thường là số nanoseconds và field ordering khác theo version. Một số fields có thể bị lược trong output nếu zero/default.

### Phân biệt service và task

~~~text
Service name: sw006-demo
Replicated slots: sw006-demo.1, sw006-demo.2, sw006-demo.3
Task IDs: các ID mới được tạo khi update
~~~

Để xem task IDs đầy đủ và error messages, dùng `docker service ps --no-trunc` thay vì đoán tên container rồi `docker exec` vào manager node.

## 38. Lab D — rolling update thành công với thay đổi nhỏ

Chỉ đổi biến nhãn, không thay image/command:

~~~bash
docker service update --env-add LAB_LABEL=v2 sw006-demo
~~~

**Lưu ý:** Swarm hỗ trợ `--env-add` để thêm hoặc cập nhật biến môi trường của service; thay `LAB_LABEL` làm **task template thay đổi**, nên các tasks được thay thế theo update policy đã cấu hình.

### Đọc kết quả

~~~bash
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
docker service logs --tail 30 sw006-demo
~~~

Khi rollout kết thúc, kỳ vọng:

- UpdateStatus tiến tới trạng thái hoàn tất.
- `LAB_LABEL=v2` xuất hiện trong service spec.
- Tasks mới in `started:v2`.
- Tasks V1 có thể xuất hiện là `Shutdown` trong task history.

**Vì sao thay env được xem là phiên bản mới?** Đây là thay đổi service spec mô phỏng deployment; trong production, một update thường thay image digest và có thể thay config/secrets. Dùng env giúp lab không phải build/push một image thứ hai.

## 39. Lab E — gây lỗi task có chủ đích để quan sát auto-rollback

Chỉ khi `LAB_FAIL=0` và `LAB_LABEL=v2` đã được xác nhận:

~~~bash
docker service update --env-add LAB_FAIL=1 sw006-demo
~~~

Lệnh yêu cầu Swarm tạo tasks mới với `LAB_FAIL=1`. Mỗi task mới sẽ:

1. Start shell script.
2. In `intentional_failure`.
3. `exit 42`.
4. Được update controller ghi nhận là failure theo policy đã cấu hình.

Vì `--update-max-failure-ratio=0` và `--update-failure-action=rollback`, Swarm được cấu hình **tự động quay lại service spec trước** khi phát hiện update failure. Ở đây previous spec là lần update thành công có `LAB_LABEL=v2` và `LAB_FAIL=0`.

### Điều cần quan sát, không đoán

~~~bash
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service ps --no-trunc sw006-demo
docker service ls
docker service logs --tail 40 sw006-demo
~~~

Bạn có thể thấy:

~~~text
UpdateStatus.State: rollback_started -> rollback_completed
Task mới lỗi:       Failed / non-zero exit code 42
Task sau rollback:  Running, service env LAB_FAIL=0
~~~

Đây là **kỳ vọng khi Engine thực thi đúng policy và lỗi task được ghi nhận**; không phải output thực đã chạy trong bài học. Swarm có thể hiển thị trạng thái trung gian khác hoặc task history bị giới hạn.

### Xác minh sau rollback

~~~bash
docker service inspect \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' \
  sw006-demo

docker service inspect \
  --format '{{json .UpdateStatus}}' \
  sw006-demo

docker service ps --no-trunc sw006-demo
~~~

Tiêu chí quan trọng:

- Desired env đã được đưa về `LAB_FAIL=0`.
- Các tasks tốt thay thế các tasks đã fail theo rollback.
- Service quay lại desired replica count; không còn task đang failed trong **desired running tasks**.

Các failed tasks cũ có thể vẫn hiện trong `docker service ps` dưới dạng **lịch sử**; không cần xóa thủ công task entries. Nếu `rollback_paused` hoặc replicas thiếu, **không báo lab PASS**; chuyển sang bảng troubleshooting.

## 40. Lab F — phân biệt auto-rollback với pause

*Phần này tùy chọn*, chỉ thử trên service lab `sw006-demo` sau khi bước auto-rollback đã ổn định. Trước hết đổi **policy**, không đổi image:

~~~bash
docker service update --update-failure-action pause sw006-demo
docker service inspect --format '{{json .Spec.UpdateConfig}}' sw006-demo
~~~

Khi policy đã được xác nhận, tạo lỗi lần nữa:

~~~bash
docker service update --env-add LAB_FAIL=1 sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service ps --no-trunc sw006-demo
~~~

Với `pause`, update controller có thể dừng rollout sau failure, **không tự trở lại spec an toàn**. Service có thể đang ở trạng thái **trộn tasks** hoặc thiếu replicas.

### Quyết định của người vận hành

Trong lab, mục tiêu là phục hồi về previous safe spec:

~~~bash
docker service rollback sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
~~~

Nếu rollback hoàn tất, `LAB_FAIL` trở về `0` theo spec trước đó. **Không chỉ chạy lại `docker service update sw006-demo` khi nguyên nhân crash chưa sửa**, vì thao tác đó có thể tiếp tục bản lỗi.

**Cẩn thận với previous spec:** Nếu bạn thực hiện nhiều update chính sách hoặc thay image giữa các bước, previous spec có thể khác chuỗi ví dụ. **Inspect `.PreviousSpec` và `.Spec` thật** trước khi rollback. Trên production, cần lưu release specs/digests theo CI artifact.

## 41. Lab G — manual rollback của một update đã thành công

Thực hành này minh họa rollback không nhất thiết đợi có task failure. Khi service lab **đang ổn định và `LAB_FAIL=0`**, hãy lấy baseline:

~~~bash
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
~~~

Thay nhãn sang giá trị mới:

~~~bash
docker service update --env-add LAB_LABEL=v3 sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
~~~

Sau khi update thành công và bạn xác nhận previous safe spec là version mình muốn quay lại, yêu cầu manual rollback:

~~~bash
docker service rollback sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
~~~

**Điều cần hiểu:**

- Rollback là một **lần chuyển service spec**, có thể thay tasks theo rollback config.
- Việc chọn version quay lại dựa trên **previous service specification thực tế**, không mặc định `LAB_LABEL=v2` nếu trước đó đã làm nhiều thao tác.
- Một update thành công vẫn có thể rollback khi canary/SLO ngoài Swarm phát hiện lỗi nghiệp vụ.

Nếu không chắc previous spec hoặc thấy task failures, bỏ qua bước tùy chọn; giữ nguyên service để chẩn đoán read-only thay vì lặp thao tác thay đổi.

## 42. Lab H — dọn đúng service và Swarm lab

### Chỉ xóa service lab do chính bạn tạo

~~~bash
docker service inspect sw006-demo
docker service rm sw006-demo
docker service ls
~~~

**Không** chạy `docker service rm` trên service khác, không xóa images/volumes của cluster và không dùng `docker system prune` như bước cleanup.

### Nếu bạn đã khởi tạo Swarm riêng cho lab

Một Swarm một node trên VM/Engine **dùng riêng, trống trước lab**, có thể được tắt/hủy theo chính sách môi trường học tập hoặc xóa VM test.

**Không chạy `docker swarm leave --force` trên một manager của cluster đang hoạt động** chỉ để “dọn”. Lệnh đó thay đổi membership/quorum/control plane và có thể ảnh hưởng tất cả services. Nếu lab sử dụng một manager được chia sẻ, chỉ xóa đúng service `sw006-demo` sau khi xác minh ownership; **giữ nguyên Swarm**.

### Khi dọn xong phải còn gì?

- Không còn service `sw006-demo` hoặc tasks mới của nó.
- Không có volume/bind mount/secret do lab tạo (lab không tạo những resource này).
- Image `alpine:3.21` có thể ở cache và được dùng bởi workload khác; **không tự xóa**.
- Docker Engine/Swarm membership của môi trường chia sẻ được giữ nguyên.

## 43. Lab stack tùy chọn — policy declarative tương đương

Nếu có một **Swarm test cluster/manager được cấp phép**, bạn có thể dùng một stack chỉ gồm service Alpine không có port/volume.

Tạo file `stack.yml` trong một thư mục lab riêng:

~~~yaml
version: "3.8"

services:
  watcher:
    image: alpine:3.21
    command: ["/bin/sh", "-c", "echo started; exec sleep 3600"]
    deploy:
      mode: replicated
      replicas: 3
      restart_policy:
        condition: none
      update_config:
        parallelism: 1
        delay: 2s
        order: stop-first
        monitor: 10s
        max_failure_ratio: 0
        failure_action: rollback
      rollback_config:
        parallelism: 1
        delay: 2s
        order: stop-first
        monitor: 10s
        max_failure_ratio: 0
        failure_action: pause
    logging:
      driver: json-file
      options:
        max-size: "2m"
        max-file: "2"
~~~

Đây là file **dành cho Docker stack deploy (legacy Compose v3 subset)**. Khi dùng `docker compose up`, đây không phải mô phỏng rolling update của Swarm.

### Triển khai và inspect

~~~bash
docker stack deploy -c stack.yml sw006lab
docker stack services sw006lab
docker stack ps --no-trunc sw006lab
docker service inspect --format '{{json .Spec.UpdateConfig}}' sw006lab_watcher
docker service inspect --format '{{json .Spec.RollbackConfig}}' sw006lab_watcher
~~~

### Cập nhật có kiểm soát

Thay `command` từ `echo started` thành `echo updated` trong **cùng file** rồi:

~~~bash
docker stack deploy -c stack.yml sw006lab
docker stack ps --no-trunc sw006lab
~~~

Một thay đổi command làm service task template đổi và Swarm rollout theo policy. **Không chuyển ngay sang image không tồn tại để thử rollback**: lỗi pull/registry/manifest có thể xảy ra trước khi update controller tạo một task lỗi theo cách bạn muốn quan sát.

### Cleanup riêng cho stack

~~~bash
docker stack rm sw006lab
~~~

Đây là thao tác xóa **stack lab** và các services/resources thuộc phạm vi stack đó; chỉ chạy khi bạn đã xác minh stack `sw006lab` do mình vừa tạo và không chứa workload/dữ liệu khác. Vì các thao tác Swarm asynchronous, kiểm tra `docker stack ls`/`docker stack services` sau đó. **Không xóa nhầm một stack production có tên tương tự**.

**Không chạy đồng thời** lab `sw006-demo` và stack `sw006lab` nếu đang ở máy yếu hoặc đang quan sát một trong hai, tránh lẫn task history/metrics.

## 44. Case study: rolling update bị pause nhưng service vẫn một phần chạy V2

### Bối cảnh

Service có 6 replicas, update `parallelism=2` và `failure_action=pause`. Batch đầu có một task V2 lên `RUNNING`, task còn lại crash trong monitor window. Controller dừng rollout.

~~~text
Một lát sau khi pause:
  V1 V1 V1 V1 V2 FAILED(V2)
                 ^ phiên bản mới đã có mặt một phần
~~~

**Điểm dễ hiểu sai:** “Update paused” không phải “Swarm tự phục hồi V1 cho mọi slot”.

### Hành động đúng

1. Inspect `UpdateStatus`, `docker service ps --no-trunc` và task error.
2. Xác định V2 có đang xử lý traffic/ghi DB/queue không.
3. Nếu lỗi là missing config/image và chưa có data side effects, cân nhắc `docker service rollback`.
4. Nếu V2 đã ghi dữ liệu format mới, đánh giá compatibility/backup trước rollback.
5. Nếu muốn fix-forward, sửa artifact/config rồi lên kế hoạch tiếp tục update có canary.

**Không dùng `docker service update SERVICE` để resume mù quáng** khi service có thể đã chứa một bản V2 gây lỗi. Resume hợp lý chỉ sau khi xác định nguyên nhân và fix.

## 45. Case study: auto-rollback báo hoàn tất nhưng web 5xx tăng

V2 có bug logic nghiệp vụ: process không crash, `/health` luôn 200 nhưng một phần API trả 500 cho dữ liệu thật. Swarm nhận tasks `RUNNING` và rollout xong; lỗi chỉ được dashboard SLO phát hiện sau đó.

**Vì sao policy không bắt lỗi?** Update failure monitor quan sát failures của tasks theo lifecycle; nó không tự phân tích toàn bộ HTTP/DB/business metrics.

### Biện pháp

- Dùng synthetic canary/request thử với dữ liệu đủ đại diện.
- Tăng dần traffic theo ingress/proxy nếu hạ tầng hỗ trợ.
- Phát cảnh báo 5xx/p95 và có người/automation có quyền thực hiện manual rollback.
- Giữ image V1 và schema tương thích để rollback thực sự phục hồi.
- Sau rollback, kiểm tra **HTTP requests**, không chỉ `UpdateStatus=rollback_completed`.

**Bài học:** Rolling update là **công cụ điều phối task**; canary release là **quy trình đánh giá chất lượng qua traffic thực**.

## 46. Case study: `start-first` khiến task mới không được schedule

Service có một replica, chiếm gần hết memory reservation khả dụng của node. Operator bật `start-first` để tránh downtime. Task mới cần memory reservation bổ sung nhưng node không còn capacity.

Kết quả:

- Task V1 vẫn running.
- Task V2 có thể ở Pending hoặc Rejected.
- Update không tiến triển như kỳ vọng, có thể bị lỗi theo tình huống.

### Chẩn đoán

~~~bash
docker service ps --no-trunc SERVICE_NAME
docker service inspect --pretty SERVICE_NAME
docker node ls
~~~

Xem resource reservations, constraints và khả năng schedule. Nếu service publish host-mode fixed port, còn phải kiểm tra tranh chấp port.

### Lựa chọn

1. Tăng capacity/headroom trước release.
2. Giảm resource requests nếu đã capacity-tested, không hy sinh ứng dụng để giảm con số.
3. Cân nhắc `stop-first` khi downtime được chấp nhận và có maintenance plan.
4. Thiết kế nhiều replicas/nodes và external LB nếu cần availability.

**Bài học:** `start-first` là một **điều kiện thực thi**, không phải một câu thần chú bảo đảm zero downtime.

## 47. Case study: rollback V1 fail vì migration đã thay schema

Trước release, team chạy migration **đổi tên/xóa một cột** mà V1 vẫn cần. Sau đó V2 deploy bị lỗi, Swarm tự rollback tasks về image V1.

V1 process vẫn có thể start nhưng database queries bắt đầu lỗi vì schema cũ không còn.

### Nguyên nhân gốc

- Rollback engine chỉ khôi phục service spec, không khôi phục DB schema và records.
- Auto-rollback trigger dựa vào task failures, không hiểu data compatibility.
- Migration không được thiết kế theo expand/contract, không có rollback window.

### Hướng thiết kế

- Thực hiện schema **expand** tương thích V1 trước rollout V2.
- Có feature flag/dual-write/dual-read khi thay data format cần chuyển tiếp.
- Chỉ contract schema sau khi version mới ổn định và đóng cửa sổ rollback V1.
- Dùng DB-native backups/restore/snapshot phù hợp và xác minh nhất quán.
- Có migration owner và quyết định cụ thể khi rollback không còn an toàn.

**Không tự chạy down-migration để “đưa DB về V1”** nếu nó làm mất những records mới đã được xử lý hợp lệ.

## 48. Case study: CI tự deploy lại V2 sau auto-rollback

Pipeline có:

~~~text
Step 1: docker stack deploy -c stack.yml prod
Step 2: thấy job kết thúc, ghi release success
Step 3: reconcile từ Git định kỳ -> deploy lại stack.yml (vẫn dùng V2)
~~~

Khi V2 crash, Swarm tự rollback service về V1. Nhưng `stack.yml` trong Git **vẫn tham chiếu V2**. Reconciler/CI deploy lại file và V2 tiếp tục lỗi.

### Giải pháp

1. Chỉ báo CI thành công sau khi kiểm tra service update status **và** application health/SLO.
2. Nếu rollback, đánh dấu release **failed/reverted**, ngăn automation phát lại artifact lỗi.
3. Cập nhật nguồn cấu hình declarative về digest an toàn hoặc sửa bản V2 theo quy trình.
4. Theo dõi event "rollback_completed" nhưng không coi đó là success của V2.
5. Hệ thống deploy phải có release IDs và kết nối service spec/digest/metrics.

**Bài học:** Một rollout thất bại cần được phản ánh trong cả **Swarm runtime state** và **pipeline/source-of-truth**, nếu không lỗi sẽ tự tái diễn.

## 49. Case study: update trên nhiều nodes thất bại vì image registry

Service V2 được build từ laptop, tag image tồn tại local trên manager nhưng chưa push lên registry mà workers đọc được. Một số tasks chạy trên manager thành công; workers khác bị `Rejected` hoặc pull failure.

### Vì sao

- Swarm không tự truyền toàn bộ local image từ manager tới mọi worker chỉ vì service name.
- Image reference cần resolve/pull ở những nodes được scheduler chọn.
- Registry auth, TLS, image platform và network connectivity là phụ thuộc của rollout/rollback.

### Khắc phục

- Build/push image vào registry có quyền truy cập từ các nodes.
- Pin digest/platform phù hợp, kiểm tra image availability/retention.
- Dùng `--with-registry-auth` có kiểm soát nếu auth distribution được phép.
- Đọc task errors đầy đủ từ `docker service ps --no-trunc`.
- Không dùng `--force` lặp lại chỉ để “may ra image xuất hiện”.

**Đừng kết luận code V2 hỏng** nếu task chưa khởi động vì registry/image pull.

## 50. Bảng troubleshooting: update/rollback không như kỳ vọng

| Triệu chứng | Giả thuyết | Kiểm tra/biện pháp |
| --- | --- | --- |
| `docker service update` báo not a swarm manager | CLI nhắm daemon chưa ở Swarm/worker. | `docker context show`, `docker info`, xác định manager được phép. |
| Service không thay tasks khi sửa parallelism | Chỉ đổi policy, không đổi task template. | Inspect spec; dùng `--force` chỉ khi thực sự muốn rolling restart. |
| Update thay tất cả tasks cùng lúc | `parallelism=0` hoặc policy khác kỳ vọng. | Inspect `.Spec.UpdateConfig`. |
| Update kéo dài hơn dự tính | Image pulls, monitor, delay, scheduling, resource limits. | Task states, node status, collector logs. |
| Task mới `Pending` khi `start-first` | Không đủ headroom/reservation/placement. | Node resources, constraints và overlap. |
| Task mới `Rejected` do bind port | Host-mode fixed port đang chiếm. | Published port mode, order/placement. |
| Task `Rejected` do image pull | Registry auth/network/image digest/platform. | `service ps --no-trunc`, node diagnostics. |
| UpdateStatus `paused` | Failure threshold bị vượt với action pause. | Task errors, chọn rollback/fix-forward; đừng resume mù. |
| Auto-rollback không chạy | `failure_action` không phải rollback, lỗi ngoài monitor hoặc controller chưa ghi nhận failure. | Inspect update policy/window, task states. |
| Auto-rollback bắt đầu nhưng không hoàn tất | V1 image/secret/storage không khả dụng hoặc rollback task fail. | `RollbackConfig`, `UpdateStatus`, `service ps`. |
| `rollback_paused` | Rollback vượt failure threshold. | Đọc lỗi task, artifact/secret/placement, incident response. |
| `continue` làm service mất nhiều replicas | Controller vẫn thay tasks dù thất bại. | Đánh giá lại policy; dừng rollout/phục hồi. |
| `service ls` là 3/3 nhưng API 5xx | RUNNING khác app readiness. | Synthetic probe, latency, application logs. |
| Healthcheck trả 200 nhưng DB lỗi | Probe không đủ sâu hoặc không bao phủ use case. | Thiết kế readiness/business probe riêng. |
| Không thấy log từ `docker service logs` | Dùng driver ngoài `json-file`/`journald`. | Xem log backend/node-level logs. |
| Task cũ không còn trong `service ps` | Task history limit/GC. | Dùng centralized logs/release events. |
| Rollback V1 chạy nhưng query lỗi | Schema/data side effects không tương thích. | DB runbook, expand/contract, backup validation. |
| V1 không pull được khi rollback | Artifact cũ đã bị xóa/credentials hết hạn. | Registry retention/auth check. |
| CI deploy lại V2 sau rollback | Stack manifest/source-of-truth chưa cập nhật. | Release gate và reconcile workflow. |
| Multi-node task khác nội dung dù cùng tag | Image resolution/caches/digest không nhất quán. | Pin digest và kiểm artifact trên nodes. |
| Local volume trống sau reschedule | Dataset gắn node khác. | Storage driver, placement, data recovery plan. |
| Scheduler chạy hai lần trong update | `start-first` overlap, không có leader lock. | Idempotency/leader election hoặc stop-first. |
| Thời gian dừng task quá ngắn | Grace period không đủ, process không xử lý SIGTERM. | App shutdown path và `--stop-grace-period`. |
| `docker compose up` không rollout theo update_config | Đó không phải Swarm service update controller. | Dùng `docker stack deploy`/`service update` trên Swarm. |
| Stack deploy bỏ qua `build` | Legacy stack deploy không build image. | Prebuild/push image, triển khai digest. |
| Manual rollback về spec không mong đợi | Previous spec đã đổi do nhiều updates. | Inspect current/previous spec; dùng versioned release artifacts. |
| Rollback không sửa được dữ liệu đã ghi | Rollback chỉ đổi service spec/tasks. | Data recovery/compensation runbook. |

### Một chuỗi điều tra thực dụng

1. **Ai?** Context, manager, service ID, deployment/release owner.
2. **Cái gì?** `Spec`, `PreviousSpec`, image digest, env/config/secrets.
3. **Trạng thái?** `UpdateStatus`, `service ps --no-trunc`, `service ls`.
4. **Nguyên nhân?** Task error, logs, image registry, node resource, application.
5. **Tác động?** SLO/traffic, DB/queue/external side effects, stateful storage.
6. **Quyết định?** Pause, rollback, fix-forward, maintenance/incident action.
7. **Xác minh?** Task convergence, synthetic traffic, data compatibility.
8. **Hậu kiểm?** CI/source-of-truth, artifact retention, rollback drills và alerts.

## 51. Runbook production: trước, trong và sau rolling update

### Trước khi triển khai

| Hoạt động | Câu hỏi kiểm tra |
| --- | --- |
| Xác định scope | Đúng Swarm/context/manager/service/stack nào? |
| Artifact | Image digest/platform đã test, đã push và giữ bản cũ? |
| Capacity | Có tài nguyên cho `start-first` và replicas update song song không? |
| Readiness | Healthcheck/synthetic transactions đủ phát hiện lỗi quan trọng không? |
| Failure threshold | Đặt `parallelism`, `delay`, `monitor`, `max_failure_ratio` theo SLO? |
| Rollback | Rollback policy rõ ràng, V1 pull được, secrets/configs còn tồn tại? |
| Database | Schema tương thích cả V1/V2, migration có backup và owner? |
| Observability | Task history, logs, metrics, error budget và alarms có sẵn? |
| Authorization | Ai được phép rollout, pause, rollback, và thao tác node? |

### Trong rollout

1. Ghi release ID, image digest và timestamp deploy.
2. Thực hiện một thay đổi service có chủ đích, tránh concurrent deployments.
3. Xem `service ps --no-trunc` và `UpdateStatus` theo từng batch.
4. Kiểm tra synthetic requests/metrics ở mức không gây tải bất thường.
5. Khi threshold vượt, **dừng tăng phạm vi rollout** và đánh giá rollback/fix-forward.
6. Nếu auto-rollback, **không liên tục deploy lại V2** từ CI.
7. Không xóa task logs/volume/rollback image ngay khi sự cố xảy ra.

### Sau rollout hoặc rollback

1. Xác minh desired image/spec và replicas.
2. Xác minh business transactions, dependency health, error rate và latency.
3. Kiểm tra DB/queue side effects và dữ liệu khi có thay đổi version.
4. Ghi lại kết quả của rollout, logs/digests/incident link.
5. Cập nhật deployment manifest/source-of-truth.
6. Dọn image/cache có chọn lọc theo retention/approval, **không xóa rollback artifact quá sớm**.

**Runbook này không tự thay thế quy trình change management của tổ chức.** Những lệnh thay đổi trên Swarm production phải có authorization, phạm vi và kế hoạch phục hồi.

## 52. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao rolling update của Swarm thường tạo task/container mới thay vì sửa nội dung container đang chạy?

*Gợi ý:* Service spec là desired state; tasks được thay để chạy task template mới.

**Câu 2.** `parallelism=0` nghĩa là an toàn nhất vì không thay task nào?

*Gợi ý:* Không; nó cho phép cập nhật tất cả cùng lúc.

**Câu 3.** `update-delay=10s` có tự chờ endpoint `/ready` thành công không?

*Gợi ý:* Không. Đó là delay giữa batches, không phải readiness check.

**Câu 4.** Khi `failure_action=pause` và một task V2 thất bại, Swarm có tự khôi phục mọi task V1 không?

*Gợi ý:* Không. Service có thể còn pha trộn V1/V2.

**Câu 5.** `failure_action=continue` có ý nghĩa gì?

*Gợi ý:* Tiếp tục cập nhật tasks còn lại bất chấp failure threshold; có thể tăng blast radius.

**Câu 6.** `failure_action=rollback` quay về đâu?

*Gợi ý:* Previous service specification theo cơ chế rollback, không phải bản code bất kỳ.

**Câu 7.** Các tham số rollback có hoàn toàn dùng lại `update_config` không?

*Gợi ý:* Không; có `RollbackConfig` riêng.

**Câu 8.** Tại sao `start-first` cần headroom?

*Gợi ý:* Task mới có thể chạy trong khi task cũ chưa dừng.

**Câu 9.** Khi published port là host-mode fixed port, `start-first` có luôn thành công?

*Gợi ý:* Không; có thể xung đột port trên node.

**Câu 10.** `Task RUNNING` có tương đương app trả HTTP đúng và DB sẵn sàng?

*Gợi ý:* Không; cần kiểm chứng readiness/traffic nghiệp vụ.

**Câu 11.** Vì sao error sau `update-monitor` có thể không gây auto-rollback?

*Gợi ý:* Nó có thể nằm ngoài thời gian controller đánh giá update task failure.

**Câu 12.** Lệnh CLI nào hiển thị error của task không bị cắt?

*Gợi ý:* `docker service ps --no-trunc SERVICE`.

**Câu 13.** `docker service logs` có làm việc với mọi logging driver không?

*Gợi ý:* Không; Docker Docs ghi hỗ trợ `json-file` và `journald`.

**Câu 14.** Làm sao biết service đang pause hoặc đã rollback?

*Gợi ý:* `docker service inspect .UpdateStatus` kết hợp task states.

**Câu 15.** `docker service rollback` có hoàn tác database migration không?

*Gợi ý:* Không. Nó không rollback database/files/side effects.

**Câu 16.** Vì sao cần giữ V1 image trong registry sau khi deploy V2?

*Gợi ý:* Rollback có thể cần pull V1 trên worker khác.

**Câu 17.** Một cluster có 3 replicas, `service ls` báo 3/3 nhưng metrics 5xx cao. Có thể coi release thành công không?

*Gợi ý:* Không; phải đánh giá SLO/business readiness.

**Câu 18.** Vì sao không nên dùng `docker compose up` để thử Swarm `update_config`?

*Gợi ý:* Đây là hai orchestrators khác nhau; Swarm dùng service/stack commands.

**Câu 19.** Khi rollback xảy ra nhưng Git stack manifest vẫn trỏ V2, có rủi ro gì?

*Gợi ý:* CI/reconciler có thể triển khai lại V2 lỗi.

**Câu 20.** Replicated-job có dùng rollback policy như replicated long-running service không?

*Gợi ý:* Không; job modes có giới hạn update/rollback riêng.

**Câu 21.** Lab đổi `LAB_FAIL=1` minh họa loại failure nào?

*Gợi ý:* Task exit nonzero ngay khi khởi động, được controller đánh giá trong update window.

**Câu 22.** Nếu service đã rollback nhưng image cũ không còn trong registry, điều gì có thể xảy ra?

*Gợi ý:* Tasks cũ không pull được; rollback có thể failed/paused.

**Câu 23.** `start-first` có phù hợp với một scheduler singleton không có leader election?

*Gợi ý:* Có thể tạo hai schedulers overlap, chạy job trùng; cần khóa/stop-first hoặc kiến trúc khác.

**Câu 24.** Vì sao ghi `max_failure_ratio` nên có giải thích theo workload thay vì luôn chọn 1?

*Gợi ý:* Nó quyết định mức lỗi được chấp nhận trước hành động pause/rollback, ảnh hưởng blast radius.

## 53. Checklist cho rollout/rollback service

- [ ] Đã xác nhận đúng Docker context/manager/service và phạm vi được phép.
- [ ] Đã phân biệt Swarm service/stack với local `docker run`/`docker compose up`.
- [ ] Replicated/global service mode đúng yêu cầu; không giả định job modes có rollback.
- [ ] Image digest/platform đã được lưu và có quyền pull từ tất cả nodes dự kiến.
- [ ] Giữ được image **cũ**/registry credentials để rollback.
- [ ] Có artifact provenance/CI release ID để xác định đúng version.
- [ ] Đã kiểm tra `update-parallelism` và tác động tới số task thay cùng lúc.
- [ ] `update-delay` phù hợp với quan sát workload, không coi là readiness gate.
- [ ] `update-monitor` được đặt rõ và kiểm tra trên service spec.
- [ ] `update-max-failure-ratio` có lý do và định nghĩa failure modes.
- [ ] `update-failure-action` là pause/continue/rollback theo risk appetite.
- [ ] `RollbackConfig` được xác định độc lập với `UpdateConfig`.
- [ ] Đã chọn `start-first`/`stop-first` theo resource, host port, storage và side effects.
- [ ] Có headroom cho overlapping tasks khi dùng `start-first`.
- [ ] App có graceful shutdown/stop-grace-period hợp lý.
- [ ] Healthcheck có binary/endpoint thật và tránh false positives.
- [ ] Có synthetic readiness/traffic/business SLO checks ngoài task RUNNING.
- [ ] Logging driver cho phép quan sát tasks hoặc có central collector phù hợp.
- [ ] DB/queue/schema có backward compatibility cho rollback window.
- [ ] Có backup/snapshot nhất quán cho dữ liệu stateful, không nhầm với service rollback.
- [ ] Không chuyển local volume sang node khác mà thiếu storage plan.
- [ ] Secrets/config references cũ còn tồn tại trong thời gian rollback.
- [ ] Placement constraints và resource reservations đã được kiểm tra.
- [ ] Không có concurrent deployments gây drift trên cùng service.
- [ ] Stack manifest/runtime spec được đồng bộ khi auto-rollback.
- [ ] Không dùng `docker stack deploy` như builder; image đã build/push trước.
- [ ] Cấu hình `deploy.update_config` trong file thực được Swarm nhận.
- [ ] Đã kiểm tra task history bằng `docker service ps --no-trunc`.
- [ ] Đã kiểm tra `.UpdateStatus` và replicas count sau mỗi thay đổi.
- [ ] Rollback manual đã thử trên staging và hiểu chỉ quay về previous spec.
- [ ] CI không tự deploy lại version đã rollback khi đang có incident.
- [ ] Có alert cho update paused/rollback paused/task errors/5xx/latency.
- [ ] Không dùng `--force`, `parallelism=0` hoặc `continue` tùy tiện trên production.
- [ ] Không sửa Swarm membership/quorum hay xóa service khác để dọn lab.
- [ ] Có runbook phục hồi nếu **rollback cũng thất bại**.
- [ ] Kết luận release chỉ khi test chức năng và dữ liệu đạt yêu cầu, không chỉ 3/3 tasks.

## 54. Tổng kết

**Docker Swarm rolling update là cơ chế thay tasks theo nhóm trong lúc manager tiếp tục duy trì desired state của service.** Hai trục quan trọng nhất là **tốc độ/thứ tự thay task** (`parallelism`, `delay`, `order`) và **cách nhận diện/phản ứng với lỗi update** (`monitor`, `max-failure-ratio`, `failure-action`).

Khi một update vượt ngưỡng lỗi, Swarm có thể **pause**, **continue** hoặc **tự động rollback**. Rollback có policy riêng về parallelism/delay/order/monitor và thường đưa service về **previous service specification**. `docker service rollback` cho phép người vận hành chủ động quay lại ngay cả khi controller đã hoàn tất update nhưng business metrics báo lỗi.

**Không có zero downtime hay data rollback tự động chỉ nhờ một cờ.** `start-first` cần tài nguyên và có thể gây overlap tác vụ; task `RUNNING` chưa đủ chứng minh readiness; DB migrations, queue side effects, persistent volumes và image registry availability nằm ngoài phạm vi Swarm service rollback.

Quy trình vận hành nên gồm: **pin artifact → kiểm resource/data compatibility → chọn policy rõ ràng → cập nhật từng batch → quan sát task + SLO → dừng/rollback khi cần → kiểm chứng dữ liệu/traffic → đồng bộ source-of-truth và hậu kiểm**. Lab với Alpine mô phỏng failure task để hiểu các bước đó trong phạm vi kiểm soát, không biến production thành nơi diễn tập.

## Tài liệu tham khảo chính thức

- [Docker Docs — Swarm mode](https://docs.docker.com/engine/swarm/): tổng quan service, multi-host networking, rolling updates và desired state.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): service, task, container và desired-state reconciliation.
- [Docker Docs — Apply rolling updates to a service](https://docs.docker.com/engine/swarm/swarm-tutorial/rolling-update/): update parallelism/delay, task states và pause on failure.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): update behavior, monitor/failure ratio, rollback configs và storage caveats.
- [Docker CLI — docker service create](https://docs.docker.com/reference/cli/docker/service/create/): flags `--update-*`, `--rollback-*`, restart/health options.
- [Docker CLI — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): update behavior, `--force`, `--env-add`, `--rollback` và job restrictions.
- [Docker CLI — docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): revert previous service configuration.
- [Docker CLI — docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/): `UpdateStatus`, `UpdateConfig`, `RollbackConfig` và current spec.
- [Docker CLI — docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task history, `--no-trunc`, state và errors.
- [Docker CLI — docker service logs](https://docs.docker.com/reference/cli/docker/service/logs/): logs cho Swarm services và logging-driver restriction.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): `deploy.update_config`, `deploy.rollback_config` và restart policies.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): `docker stack deploy`, legacy Compose v3 compatibility và prebuilt images.
- [Docker CLI — docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/): stack deployment và các tùy chọn.
- [Docker Docs — Administer and maintain a swarm](https://docs.docker.com/engine/swarm/admin_guide/): node maintenance, scheduling và tác động của `service update --force`.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): driver settings để đọc logs khi troubleshooting.
- [Docker Docs — Getting started with Swarm mode](https://docs.docker.com/engine/swarm/swarm-tutorial/): manager/worker, Swarm một node cho lab và các điều kiện multi-node.
