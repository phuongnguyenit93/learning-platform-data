# Giới hạn của healthcheck đối với khởi động lại container độc lập

Một ứng dụng trong Docker có thể rơi vào trạng thái **tiến trình vẫn chạy nhưng dịch vụ không phục vụ được**: HTTP server không trả lời, kết nối database bị kẹt, worker không xử lý hàng đợi, hoặc một endpoint chỉ báo lỗi liên tục. Docker hỗ trợ **healthcheck** để định kỳ kiểm tra tình trạng của container và đánh dấu `starting`, `healthy` hoặc `unhealthy`.

Tuy nhiên, có một giới hạn cần ghi nhớ khi vận hành **container độc lập (standalone container)** bằng Docker Engine:

> **Healthcheck chuyển sang `unhealthy` không tự làm Docker Engine khởi động lại container.** Các restart policies như `always`, `unless-stopped` hoặc `on-failure` chủ yếu phản ứng với **việc tiến trình chính của container kết thúc**, chứ không phản ứng trực tiếp với kết quả healthcheck.

Nói cách khác, `healthcheck` là **tín hiệu quan sát tình trạng**, còn `restart policy` là **quy tắc xử lý vòng đời tiến trình**. Muốn tự phục hồi theo sức khỏe dịch vụ, cần thiết kế ứng dụng, hệ thống giám sát hoặc một bộ điều phối có cơ chế thay thế/khởi động lại phù hợp — không chỉ thêm `HEALTHCHECK` vào Dockerfile.

Bài thuộc chương **Sức khỏe và khởi động** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung kết nối Docker Engine, Dockerfile, Docker Compose, tài nguyên, mạng và vận hành bảo mật để làm rõ sự khác biệt giữa *alive*, *healthy*, *ready*, cách quan sát `docker inspect`, cơ chế restart và những tình huống dễ hiểu sai khi triển khai.

## 1. Phân biệt trạng thái tiến trình và trạng thái sức khỏe

Một container có ít nhất **hai nhóm thông tin khác nhau**:

- **Lifecycle state:** container đang được tạo, chạy, tạm dừng, dừng, kết thúc hay được khởi động lại; có thể xem qua `docker ps` và `.State.Status` trong `docker inspect`.
- **Health state:** trạng thái do healthcheck tổng hợp nếu container có cấu hình healthcheck; có thể xem qua `.State.Health.Status`.

Hai nhóm trạng thái có thể kết hợp:

| Lifecycle | Health | Ý nghĩa |
| --- | --- | --- |
| `running` | `starting` | Tiến trình chính còn chạy, healthcheck chưa xác nhận khỏe hoặc đang trong giai đoạn khởi tạo |
| `running` | `healthy` | Tiến trình còn chạy, kiểm tra gần đây đạt tiêu chí mà healthcheck đã định nghĩa |
| `running` | `unhealthy` | Tiến trình còn chạy, nhưng các lần kiểm tra thất bại đủ ngưỡng |
| `running` | Không có health state | Image/container không định nghĩa healthcheck hoặc healthcheck bị vô hiệu hóa |
| `exited` | Không còn đang thực thi healthcheck | Tiến trình chính đã kết thúc; xem exit code và chính sách restart |
| `restarting` | Phụ thuộc thời điểm quan sát | Docker đang xử lý restart theo vòng đời, không chứng minh nguyên nhân là healthcheck |

**`running` không đồng nghĩa `healthy`**, và **`healthy` không đồng nghĩa ứng dụng đã đáp ứng mọi yêu cầu nghiệp vụ**. Healthcheck chỉ kiểm tra những điều mà người viết probe đã chọn.

~~~mermaid
flowchart TD
    A["Container PID 1 còn chạy?"] -->|Không| E["Exited / restart policy có thể xử lý"]
    A -->|Có| B["Healthcheck có được cấu hình?"]
    B -->|Không| R["Running, không có health status"]
    B -->|Có| C["Các lần kiểm tra trả về gì?"]
    C -->|Thành công| H["Running + healthy"]
    C -->|Đang khởi tạo| S["Running + starting"]
    C -->|Lỗi đủ ngưỡng| U["Running + unhealthy"]
    U -.->|"Không tự kéo theo restart<br/>ở standalone Docker Engine"| U
~~~

### 1.1. Ba câu hỏi cần hỏi riêng

1. **Process liveness:** tiến trình chính/PID 1 có còn hoạt động không?
2. **Service health:** kiểm tra nội bộ có nhận được phản hồi đúng như kỳ vọng không?
3. **Service readiness:** ứng dụng đã sẵn sàng nhận *lưu lượng thực tế* từ client/ingress hay chưa?

Một healthcheck đơn giản có thể đại diện cho một trong các câu hỏi, nhưng Docker Engine **không tự cung cấp ba loại probe độc lập với ba tác động khác nhau như một số orchestrator**. Phải tự định nghĩa ý nghĩa của healthcheck dựa trên nhu cầu ứng dụng.

### 1.2. Từ ngữ "unhealthy" có thể dẫn tới quyết định sai

Có thể người vận hành nhìn thấy:

~~~text
CONTAINER ID   IMAGE          STATUS
...            demo:1.0       Up 10 minutes (unhealthy)
~~~

Từ `Up` báo tiến trình container còn chạy. Dấu `(unhealthy)` báo healthcheck thất bại. Chúng **không mâu thuẫn nhau**.

Nếu chỉ chạy `docker restart` mỗi lần thấy `unhealthy`, hệ thống có thể lặp lại lỗi không được giải quyết, mất dữ liệu tạm, tăng downtime, hoặc giấu nguyên nhân thật. Cần phân tích probe và khả năng phục hồi trước khi lựa chọn hành động.

## 2. Dockerfile HEALTHCHECK hoạt động như thế nào?

Dockerfile có thể khai báo một lệnh để Docker Engine thực thi theo chu kỳ trong container:

~~~dockerfile
FROM alpine:3.21
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
  CMD test -f /run/ready
CMD ["sh", "-c", "sleep 3600"]
~~~

Trong ví dụ:

- `CMD ["sh", "-c", "sleep 3600"]` là **tiến trình ứng dụng chính** khi container chạy.
- `HEALTHCHECK ... CMD test -f /run/ready` là **lệnh kiểm tra riêng**, chạy định kỳ khi container ở trạng thái phù hợp.
- File `/run/ready` chỉ là tín hiệu minh họa; Docker **không tự tạo file này**.
- Nếu file không tồn tại qua đủ số lần kiểm tra thất bại, container có thể chuyển sang `unhealthy`.
- Lệnh `sleep` vẫn chạy và container **không tự kết thúc** chỉ do healthcheck thất bại.

### 2.1. Mã thoát của healthcheck

Theo quy ước Docker healthcheck:

| Mã thoát của probe | Diễn giải |
| --- | --- |
| `0` | Kiểm tra thành công |
| `1` | Kiểm tra thất bại |
| `2` | Mã được dành riêng; không sử dụng cho logic healthcheck thông thường |

Không nên dựa vào việc in `OK` ra stdout để đánh dấu khỏe: **exit status** của lệnh probe mới là tín hiệu chính.

Ví dụ kiểm tra HTTP bằng BusyBox `wget` khi image có công cụ phù hợp:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
~~~

Lệnh trên là ví dụ cấu hình, **chỉ hoạt động nếu image có `wget`, ứng dụng lắng nghe cổng `8080` và phục vụ `/healthz`**. Nếu image dùng `scratch` hoặc distroless không có shell/công cụ tương ứng, healthcheck kiểu shell có thể không chạy được. Khi đó chọn cách cung cấp probe phù hợp hoặc để hệ thống điều phối/giám sát kiểm tra từ bên ngoài.

### 2.2. HEALTHCHECK không phải container ENTRYPOINT

Cần phân biệt:

~~~dockerfile
HEALTHCHECK CMD ...
CMD ...
ENTRYPOINT ...
~~~

- `ENTRYPOINT`/`CMD` xác định tiến trình chính của container.
- `HEALTHCHECK` định nghĩa một chương trình **quan sát** trạng thái.
- Lệnh healthcheck thất bại không tự gửi `SIGTERM` hay `SIGKILL` tới PID 1.
- `HEALTHCHECK` cũng không tự tạo một phiên bản mới của container hoặc yêu cầu Docker restart.

Đối với image kế thừa healthcheck không phù hợp, Dockerfile có thể dùng `HEALTHCHECK NONE` để vô hiệu hóa healthcheck từ base image; cần cân nhắc vì thao tác đó làm mất tín hiệu giám sát sẵn có.

## 3. Interval, timeout, retries và start-period

Các tham số healthcheck làm thay đổi **cách đánh giá trạng thái**, không đổi quy tắc restart standalone.

| Tham số | Vai trò | Điều không được suy luận |
| --- | --- | --- |
| `--interval` | Khoảng thời gian giữa các lần healthcheck theo cơ chế Engine | Không phải lịch trình restart |
| `--timeout` | Thời gian tối đa chờ một lần probe hoàn tất | Không phải timeout bắt buộc của ứng dụng |
| `--retries` | Số lần kiểm tra lỗi liên tiếp cần thiết để đánh dấu unhealthy | Không phải số lần Docker tự restart |
| `--start-period` | Khoảng ân hạn cho những lần probe thất bại trong giai đoạn khởi tạo | Không bảo đảm ứng dụng đã sẵn sàng khi kết thúc |
| `--start-interval` | Khoảng kiểm tra đặc biệt trong start period khi phiên bản Dockerfile/Engine hỗ trợ | Không làm standalone container tự phục hồi |

### 3.1. Start period có ý nghĩa gì?

Giả sử ứng dụng cần tải mô hình, mở database hoặc chạy migration lúc khởi động:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --start-period=45s --retries=3 \
  CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
~~~

Trong *start period*, các lần kiểm tra thất bại thường **không được tính** vào ngưỡng thất bại để kết luận `unhealthy`. Điều này tránh đánh dấu ứng dụng lỗi quá sớm khi tiến trình vẫn đang khởi tạo hợp lệ.

**Điểm dễ nhầm:** nếu healthcheck đã từng thành công trong start period, container có thể được xem là đã khởi động thành công và các lần lỗi sau đó có thể được tính vào ngưỡng ngay cả khi start period theo thời gian chưa hết. Vì thế start period không phải một khoảng mà Docker bỏ qua tuyệt đối mọi lỗi trong mọi trường hợp.

Nếu ứng dụng khởi động hơn 45 giây do hệ thống quá tải, probe có thể bắt đầu thất bại đủ ngưỡng và đánh dấu `unhealthy`. Điều đó **vẫn không làm Docker Engine tự restart standalone container**.

### 3.2. Timeout của probe nên ngắn và có giới hạn

Một probe HTTP truy vấn endpoint quá phức tạp có thể bị treo khi database hoặc dịch vụ phụ chậm. `--timeout` giúp Docker không chờ mãi lệnh probe, nhưng application code của probe vẫn nên có timeout hợp lý và trả mã thoát chính xác.

Healthcheck nặng như chạy full integration test mỗi vài giây có thể:

- Tiêu thụ CPU/memory không cần thiết.
- Tạo nhiều kết nối database hoặc request tới dịch vụ ngoài.
- Gây load amplification khi nhiều container cùng kiểm tra.
- Phát sinh false negatives khi hạ tầng đang có sự cố ngắn hạn.
- Làm tăng độ khó chẩn đoán khi probe có quá nhiều dependency.

Healthcheck nên **đủ rẻ, có phạm vi và ý nghĩa rõ ràng**, nhưng không được chỉ kiểm tra một file bất biến nếu mục tiêu thực là đánh giá server có phục vụ được.

## 4. Restart policies phản ứng với điều gì?

Docker Engine có các chính sách restart thường dùng:

~~~bash
docker run --restart=no IMAGE ...
docker run --restart=on-failure:3 IMAGE ...
docker run --restart=always IMAGE ...
docker run --restart=unless-stopped IMAGE ...
~~~

Các ví dụ là cú pháp minh họa, cần thay `IMAGE` và command thật. Nhóm chính sách này quyết định hành động khi **container dừng hoặc tiến trình chính kết thúc**, tùy điều kiện.

| Restart policy | Khi tiến trình chính kết thúc | Khi healthcheck báo `unhealthy` nhưng PID 1 vẫn chạy |
| --- | --- | --- |
| `no` | Không tự restart | **Không tự restart** |
| `on-failure[:max-retries]` | Có thể restart khi exit code khác 0, theo giới hạn retry | **Không tự restart** |
| `always` | Có thể restart khi container dừng theo policy, có ngoại lệ khi stop thủ công | **Không tự restart** |
| `unless-stopped` | Có thể restart tương tự `always`, nhưng tôn trọng trạng thái đã dừng thủ công khác sau daemon restart | **Không tự restart** |

**Câu kết luận của bài:** `restart: always` hoặc `--restart=always` **không có nghĩa "restart nếu unhealthy"**.

### 4.1. Exit code của PID 1 mới có ý nghĩa cho on-failure

Giả sử:

- Probe trả `1` vì `/healthz` không đạt.
- PID 1 vẫn chạy, không exit.

Khi đó `on-failure` **không được kích hoạt bởi exit code 1 của probe**. Exit code probe và exit code PID 1 là hai thứ khác nhau.

Chỉ khi **tiến trình chính** thoát với exit code khác 0, policy `on-failure` mới có lý do để xử lý restart.

~~~mermaid
flowchart TD
    A["Container đang chạy"] --> H{"Healthcheck thất bại?"}
    H -->|Có| U["Health = unhealthy"]
    U --> RUN["PID 1 vẫn đang chạy"]
    RUN --> WAIT["Docker không tự restart chỉ vì unhealthy"]
    A --> P{"PID 1 kết thúc?"}
    P -->|Có| EXIT["Container exited + exit code"]
    EXIT --> POL{"Restart policy có áp dụng?"}
    POL -->|Có| RE["Docker restart theo policy"]
    POL -->|Không| STOP["Giữ trạng thái exited"]
~~~

### 4.2. Một số quy tắc vòng đời dễ bỏ sót

- Docker chỉ áp restart policy sau khi container đã **khởi động thành công** theo quy tắc giám sát của Engine; tài liệu Docker mô tả ngưỡng container chạy được **ít nhất khoảng 10 giây** để tránh restart loop ngay lúc chưa start được.
- `docker stop` là thao tác dừng thủ công. Chính sách restart thường bị bỏ qua sau khi dừng thủ công cho đến khi có hành động start hoặc một số sự kiện daemon tương ứng. `always` và `unless-stopped` có khác biệt về hành vi sau daemon restart.
- `on-failure` phản ứng exit code khác 0; không phải cơ chế tự khởi động lại container chỉ vì Docker daemon restart.
- Một tiến trình bị OOM-kill hoặc nhận signal có thể có exit code khác 0; cần xem `.State.OOMKilled` và `.State.ExitCode` thay vì suy diễn rằng healthcheck đã restart container.
- Nếu workload không xử lý tín hiệu/dừng đúng cách, restart liên tục có thể gây mất dữ liệu hoặc tái phát lỗi.

Những quy tắc trên cần được kiểm chứng theo phiên bản Engine và tình huống deploy cụ thể; đừng dùng một phép thử healthcheck để suy ra toàn bộ lifecycle.

## 5. Thực hành trọng tâm: unhealthy nhưng container vẫn Up

Mục tiêu của bài thực hành là **chứng minh bằng quan sát** rằng một standalone container có thể chuyển sang `unhealthy`, trong khi **RestartCount không tăng** dù đã đặt `--restart=unless-stopped`.

Điều kiện:

- Docker Engine đang chạy Linux containers.
- Có quyền dùng Docker CLI và pull `alpine:3.21` nếu image chưa có ở local.
- Không dùng dữ liệu thật, cổng mạng hay môi trường production.
- Sử dụng container tên `health-standalone-lab-005`; nếu tên đã được sử dụng, đổi tên thí nghiệm nhất quán.

### 5.1. Kiểm tra tên trước khi tạo

~~~bash
docker ps -a --filter name=health-standalone-lab-005
~~~

Nếu đã tồn tại container cùng tên thuộc công việc khác, **không xóa hoặc chiếm dụng**. Chọn tên riêng cho bài học.

### 5.2. Tạo container có probe chắc chắn thất bại

~~~bash
docker run -d \
  --name health-standalone-lab-005 \
  --restart=unless-stopped \
  --health-cmd='test -f /run/ready' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  alpine:3.21 \
  sh -c 'sleep 3600'
~~~

Giải thích:

- `sleep 3600` giữ container tồn tại và PID 1 chạy trong khoảng đủ để quan sát.
- `--restart=unless-stopped` cấu hình restart khi container dừng theo policy.
- Healthcheck thử xem `/run/ready` có tồn tại không; file này **không được tạo sẵn** trong ví dụ.
- Hai lần kiểm tra thất bại liên tiếp đủ điều kiện chuyển trạng thái sang `unhealthy` sau giai đoạn khởi tạo nếu áp dụng.
- Khoảng kiểm tra 5 giây đủ ngắn cho lab; với production cần chọn theo ứng dụng và tải.

**Lưu ý:** PowerShell có quy tắc quote khác Bash; các lệnh trong bài dùng cú pháp Bash/Linux/macOS/WSL. Trên PowerShell, có thể thay cách trích dẫn cho `--health-cmd` nếu shell xử lý khác.

### 5.3. Đọc kết quả sau một số chu kỳ

Trong lúc container còn chạy:

~~~bash
docker ps --filter name=health-standalone-lab-005

docker inspect health-standalone-lab-005 \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Restarts={{.RestartCount}}'
~~~

Khi đủ số lần healthcheck thất bại, kết quả điển hình:

~~~text
State=running Health=unhealthy Restarts=0
~~~

`docker ps` có thể hiện:

~~~text
Up ... (unhealthy)
~~~

**Đây là phép kiểm chứng trọng tâm:** sau khi healthcheck chuyển `unhealthy`, tiến trình chính vẫn chạy và số restart **không tăng vì healthcheck**.

Không khẳng định `Restarts=0` mãi trong mọi trường hợp: nếu PID 1 thoát, host/daemon thay đổi hoặc có thao tác quản trị thì restart count có thể khác. Hãy kiểm tra điều kiện lab và log.

### 5.4. Đọc chi tiết từng lần healthcheck

~~~bash
docker inspect health-standalone-lab-005 \
  --format '{{json .State.Health}}'
~~~

Trong kết quả, tìm các trường:

~~~json
{
  "Status": "unhealthy",
  "FailingStreak": 2,
  "Log": [
    {
      "Start": "...",
      "End": "...",
      "ExitCode": 1,
      "Output": ""
    }
  ]
}
~~~

Đây là **mẫu rút gọn**, không phải JSON đầy đủ. Docker có thể chỉ lưu một số bản ghi probe gần nhất; `FailingStreak` và thời điểm `Start`/`End` phụ thuộc quá trình chạy thực tế. Với probe dùng `test`, `Output` thường rỗng, nhưng exit code vẫn cho biết lỗi.

### 5.5. Chuyển sang healthy mà không restart

Tạo file readiness giả lập bên trong container:

~~~bash
docker exec health-standalone-lab-005 \
  sh -c 'touch /run/ready'

docker exec health-standalone-lab-005 \
  sh -c 'test -f /run/ready && echo "ready marker exists"'
~~~

Sau khi một healthcheck thành công, đọc trạng thái:

~~~bash
docker inspect health-standalone-lab-005 \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Restarts={{.RestartCount}}'
~~~

Kết quả thường chuyển thành:

~~~text
State=running Health=healthy Restarts=0
~~~

Không cần gọi `docker restart` để trạng thái health thay đổi. Docker tiếp tục probe và cập nhật health **trong cùng container đang chạy**.

### 5.6. Cho probe lỗi lại và xác nhận không tự restart

~~~bash
docker exec health-standalone-lab-005 \
  sh -c 'rm /run/ready'

docker inspect health-standalone-lab-005 \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Restarts={{.RestartCount}}'
~~~

Lần inspect ngay sau `rm` có thể vẫn hiện `healthy` do chưa tới chu kỳ probe tiếp theo. Sau các lần kiểm tra thất bại đủ ngưỡng, trạng thái chuyển lại `unhealthy`; số restart vẫn không tăng chỉ vì thay đổi health.

### 5.7. Dọn container thí nghiệm

~~~bash
docker rm -f health-standalone-lab-005
~~~

Chỉ xóa đối tượng do bài lab tạo. Không chạy `docker system prune` trên host dùng chung. Nếu container đang được giám sát bởi một công cụ tự phục hồi ngoài Docker Engine, hệ thống đó có thể can thiệp; để kiểm chứng hành vi **standalone Docker Engine thuần**, cần tách khỏi watchdog/orchestrator bên ngoài.

## 6. Vì sao restart policy không đọc kết quả healthcheck?

Docker Engine quản lý hai luồng sự kiện khác nhau:

| Luồng | Dữ liệu chính | Ví dụ hành động |
| --- | --- | --- |
| **Tiến trình/lifecycle** | PID 1, trạng thái container, exit code, stop signal, chính sách restart | Dừng, khởi động lại theo restart policy |
| **Health assessment** | Lệnh probe, interval/timeout/retries, kết quả gần nhất | Ghi `.State.Health`, phát health status events |
| **Điều phối/giám sát bên ngoài** | Policy riêng, quan sát health, metrics, dependencies, desired state | Cảnh báo, chuyển traffic, restart hoặc thay thế khi chính sách yêu cầu |

Healthcheck báo `unhealthy` là **một thông tin**. Nó không tự là lệnh `docker stop`, `docker kill` hoặc `docker restart` gửi tới daemon.

Nếu Docker Engine tự restart mọi container khi probe thất bại, sẽ phát sinh những tình huống không mong muốn: một service đang migration lâu có thể bị reset, lỗi tạm thời của dependency gây restart storm, hoặc một healthcheck sai cú pháp khiến ứng dụng đang khỏe bị dừng liên tục. Vì vậy policy tự phục hồi cần được thiết kế theo ý nghĩa lỗi và mục tiêu hệ thống, không suy ra từ `unhealthy` đơn lẻ.

## 7. Kiểm chứng restart policy khi PID 1 thực sự thoát

Để phân biệt hai trường hợp, hãy tưởng tượng một container mà tiến trình chính kết thúc với exit code khác 0. Với `--restart=on-failure:3`, Docker có thể thử khởi động lại theo policy sau khi container được coi là khởi động thành công.

Ví dụ minh họa với tiến trình chính sống đủ lâu rồi thoát lỗi:

~~~bash
docker run -d \
  --name exit-policy-lab-005 \
  --restart=on-failure:3 \
  alpine:3.21 \
  sh -c 'sleep 20; exit 42'
~~~

Sau thời gian thực thi phù hợp, quan sát:

~~~bash
docker ps -a --filter name=exit-policy-lab-005

docker inspect exit-policy-lab-005 \
  --format 'State={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'
~~~

Lần này nguồn kích hoạt restart là **exit code 42 của PID 1**, không phải healthcheck. `sleep 20` nhằm tạo một lần chạy đủ dài cho cơ chế restart policy hoạt động thông thường; các lần restart/giãn cách và giới hạn retry phụ thuộc Engine và thời điểm quan sát.

Nếu không muốn chạy bài minh họa thứ hai, người học vẫn có thể hiểu cơ chế qua bảng ở mục 4. Đây không phải bài benchmark hoặc phép thử được chạy trước trong môi trường của học liệu.

Dọn:

~~~bash
docker rm -f exit-policy-lab-005
~~~

### 7.1. On-failure dùng exit code của tiến trình chính

**Không nhầm:**

~~~text
Healthcheck trả exit code 1 → container có thể unhealthy, PID 1 vẫn chạy.
PID 1 trả exit code 42       → container exited, on-failure policy có thể restart.
~~~

Các process con có thể tự chết mà PID 1 vẫn tiếp tục chạy. Nếu ứng dụng cần restart cả container khi một worker chủ chốt chết, PID 1 hoặc supervisor phải **nhận biết và phản ứng đúng**, không chỉ chờ healthcheck fail.

### 7.2. Ứng dụng chủ động kết thúc khi thật sự không thể phục hồi

Một lựa chọn thiết kế là: khi nhận thấy lỗi **không thể tự phục hồi**, tiến trình chính có thể kết thúc với mã lỗi có ý nghĩa, để restart policy hoặc orchestrator xử lý. Tuy nhiên:

- Phải phân biệt lỗi tạm thời (có thể retry) với lỗi fatal.
- Cần xử lý shutdown, flush, checkpoint và cleanup đúng cách.
- Phải có backoff/circuit breaker, tránh restart loop khi dependency vẫn hỏng.
- Không biến **mọi lần healthcheck thất bại** thành `kill -9 1`; có thể gây mất dữ liệu và giấu nguyên nhân.
- Nên kết hợp metrics và alerting để biết vì sao ứng dụng quyết định exit.

Cách này phù hợp khi chính **logic ứng dụng** có đủ ngữ cảnh để xác định tình huống không thể phục hồi; không phải mẹo thay thế mọi hệ thống giám sát.

## 8. Docker Compose: healthcheck và depends_on không phải auto-recovery

Docker Compose cho phép khai báo healthcheck ở service:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "test -f /run/ready"]
      interval: 5s
      timeout: 2s
      retries: 2
~~~

Khi chạy `docker compose up -d`, service được tạo với restart policy và healthcheck tương ứng. Nhưng nếu probe trả lỗi đủ ngưỡng trong khi tiến trình chính tiếp tục chạy, container có thể **`unhealthy` mà không được Compose tự restart**.

Compose không phải vòng lặp giám sát health và thay thế từng container độc lập theo kiểu orchestrator đầy đủ chỉ vì có trường `healthcheck`.

### 8.1. depends_on: service_healthy có tác dụng gì?

Ví dụ khác, chỉ để minh họa quan hệ phụ thuộc lúc khởi tạo:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: example-only-not-for-production
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

**Các giá trị `example/api:1.0` và mật khẩu là placeholder. Không dùng file này trên production.** Khi dùng Compose implementation hỗ trợ `condition: service_healthy`, nó yêu cầu Compose đợi `db` đạt trạng thái healthy trước khi tạo/khởi động `api` theo luồng `up`.

Nhưng sau đó:

- Nếu `db` trở thành `unhealthy` trong lúc `api` đang chạy, `depends_on` **không tự restart `db` hay `api` chỉ vì health thay đổi**.
- Nếu `db` restart hoặc mất kết nối, `api` vẫn cần logic retry/reconnect phù hợp.
- Healthcheck `pg_isready` kiểm tra khả năng server database chấp nhận kết nối ở mức nhất định; nó không chứng minh migration, schema hoặc dữ liệu nghiệp vụ đã sẵn sàng.
- Một healthcheck không có timeout/điều kiện đúng có thể làm quá trình `up` đợi lâu hoặc thất bại.

### 8.2. depends_on restart: true thường bị hiểu sai

Cú pháp Compose long form có thể có:

~~~yaml
depends_on:
  db:
    condition: service_healthy
    restart: true
~~~

Với Compose implementation/phiên bản hỗ trợ, `restart: true` trong **`depends_on`** liên quan đến **một số thao tác cập nhật/khởi động lại phụ thuộc do Compose thực hiện tường minh**. Nó **không có nghĩa** theo dõi healthcheck của `db` rồi tự restart `api` mỗi khi `db` bị `unhealthy`, cũng không tự xử lý mọi lần container chết ngoài luồng Compose.

Cần phân biệt:

| Vị trí trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Ở cấp service | `restart: unless-stopped` | Chính sách restart của container theo vòng đời |
| Trong `depends_on` | `restart: true` | Quan hệ cập nhật/restart khi thao tác Compose cụ thể theo spec |
| Trong `healthcheck` | `retries: 3` | Số lần probe thất bại để đánh dấu unhealthy |

Không trường nào trong ba ví dụ này đơn độc tạo cơ chế “restart container khi unhealthy” cho standalone Compose.

### 8.3. Compose --wait không phải hệ thống tự chữa lỗi

Ở các phiên bản Compose hỗ trợ:

~~~bash
docker compose up --wait
~~~

lệnh có thể đợi service đạt trạng thái `running` hoặc `healthy` theo khả năng/định nghĩa trong project. Đây là cách **xác minh khởi động** hữu ích cho script deploy, nhưng nó không tạo một background controller liên tục tự restart những container unhealthy sau khi lệnh kết thúc.

Trong CI/CD, vẫn cần chạy kiểm thử, ghi logs, xử lý timeout, trả exit status phù hợp và tạo hành động rollback/alert riêng khi readiness không đạt.

## 9. Healthy không có nghĩa mọi client truy cập được

Một healthcheck nội bộ thường gọi:

~~~text
http://127.0.0.1:8080/healthz
~~~

Nhưng `127.0.0.1` trong container bridge là **loopback riêng của container**. Ứng dụng chỉ bind `127.0.0.1` vẫn có thể trả HTTP 200 cho probe, dù container khác gọi `http://service:8080` hoặc host gọi published port không kết nối được.

~~~mermaid
flowchart LR
    P["Healthcheck nội bộ<br/>127.0.0.1:8080"] --> A["App chỉ bind loopback"]
    P --> H["Docker: healthy"]
    C["Container peer qua bridge IP"] -.->|"Không có listener ở IP bridge"| A
    E["Host qua published port"] -.->|"Không tới socket loopback container"| A
~~~

Vì thế:

- **Probe nội bộ** là tín hiệu ứng dụng còn trả lời trong namespace.
- **Kiểm tra từ peer container** xác nhận DNS/network và app bind address phục vụ lưu lượng nội bộ.
- **Kiểm tra từ host/ingress** xác nhận published port, proxy/firewall và routing.
- **Kiểm tra nghiệp vụ** xác nhận những dependency/thao tác quan trọng hoạt động.

Không coi một lệnh `curl localhost` thành công là bằng chứng triển khai production đã sẵn sàng cho người dùng.

## 10. Chọn probe đúng: liveness, readiness và dependency health

Một healthcheck có thể được thiết kế theo nhiều mục đích:

| Phép kiểm tra | Kiểm tra được gì? | Rủi ro nếu dùng làm tiêu chí restart |
| --- | --- | --- |
| `test -f /run/ready` | File marker có tồn tại | Marker cũ có thể không phản ánh tình trạng thật |
| HTTP `/livez` rất nhẹ | Process/HTTP event loop còn phản hồi | Có thể bỏ qua hỏng chức năng nghiệp vụ |
| HTTP `/readyz` | Ứng dụng sẵn sàng nhận traffic theo tiêu chí đã định | Dependency chập chờn có thể gây chuyển trạng thái liên tục |
| Kiểm tra kết nối DB | Một phụ thuộc có thể truy cập được | Lỗi mạng/DB khiến hàng loạt app bị unhealthy dù không cần restart |
| End-to-end transaction | Một luồng nghiệp vụ hoạt động | Tốn tải, có side effects, dễ false positives/negatives nếu thiết kế không tốt |

### 10.1. Khi nào không nên restart?

Giả sử một API còn chạy, nhưng database phía ngoài mất kết nối trong vài giây. Restart API liên tục có thể:

- Không khôi phục được database.
- Làm mất cache nóng, session tạm hoặc request đang xử lý.
- Tạo kết nối đồng loạt khi DB vừa phục hồi.
- Gây khó xác định root cause và thêm áp lực cho hạ tầng.

Trong trường hợp đó, API nên có cơ chế retry có giới hạn, connection pooling, circuit breaker, thông báo `not ready` hoặc trả lỗi rõ ràng; **không nhất thiết phải restart tiến trình**.

### 10.2. Khi nào restart có thể giúp?

Nếu PID 1 rơi vào trạng thái không thể phục hồi (deadlock, lỗi fatal không thể reset, mất tài nguyên nội bộ không có cách tái tạo), restart có thể là một chiến lược hợp lý **sau khi đã có bằng chứng** và đảm bảo:

- Container có thể khởi động lại idempotent.
- Dữ liệu nghiệp vụ nằm ở storage bền vững, không mất theo writable layer/tmpfs.
- Startup có timeout và giới hạn số lần thử phù hợp.
- Có giám sát để phát hiện restart loop.
- Có phân biệt lỗi nội bộ và lỗi dependency bên ngoài.

Quyết định restart là **policy vận hành**, không phải suy luận cơ học từ một exit code của một probe.

## 11. Muốn tự phục hồi khi unhealthy thì cần cơ chế nào?

Standalone Docker Engine **không tự cung cấp health-based restart** chỉ bằng `HEALTHCHECK` và `--restart`. Có những lựa chọn kiến trúc, tùy yêu cầu hệ thống.

### 11.1. Ứng dụng tự nhận biết lỗi fatal và thoát có kiểm soát

Nếu một lỗi là không thể khôi phục, ứng dụng có thể quyết định kết thúc PID 1 với mã lỗi. Khi đó `on-failure` hoặc policy thích hợp có thể xử lý vòng đời.

Ưu điểm: ứng dụng có ngữ cảnh nghiệp vụ, có thể flush/cleanup trước khi kết thúc.

Hạn chế: không xử lý được mọi deadlock/treo tiến trình nếu ứng dụng không còn khả năng tự giám sát, và cần phòng tránh restart storm.

### 11.2. Giám sát ngoài container và hành động có điều kiện

Hệ thống monitoring hoặc watchdog **được tổ chức quản trị** có thể đọc health events/status và đưa ra quyết định theo quy tắc:

~~~mermaid
flowchart TD
    A["Docker health status / metrics"] --> B["Monitor bên ngoài"]
    B --> C{"Lỗi ổn định, đúng policy<br/>và còn ngân sách restart?"}
    C -->|Không| D["Ghi log, cảnh báo, chờ phục hồi"]
    C -->|Có| E["Thu thập bằng chứng + ra lệnh restart/recreate"]
    E --> F["Kiểm tra lại health/readiness"]
    F --> G{"Hết lỗi?"}
    G -->|Có| H["Khôi phục dịch vụ"]
    G -->|Không| I["Circuit breaker + escalation"]
~~~

Ưu điểm: tự động hóa có thể giới hạn số lần restart, lưu evidence và thực hiện alert/rollback. Nhưng giám sát ngoài thường cần **quyền Docker API**, vốn có thể cho quyền rất mạnh trên host. Không nên mount `/var/run/docker.sock` vào container không đáng tin cậy rồi coi đó là cấu hình bảo mật mặc định.

**Quan trọng:** đây là mô hình thiết kế; bài không tự động cài một watchdog hay đề xuất script vô hạn restart mọi container unhealthy.

### 11.3. Sử dụng orchestrator có cơ chế health/liveness riêng

Các hệ điều phối như Kubernetes cung cấp cơ chế probe và controller phù hợp với quản lý vòng đời, rolling update và desired state. Docker Swarm có cơ chế điều phối service tasks khác với việc chạy standalone container; hành vi thay thế task và tích hợp health phụ thuộc loại service, phiên bản, runtime policy và cấu hình cụ thể.

Không suy ra rằng chỉ cần chuyển một Docker Compose standalone stack sang Swarm hoặc một orchestrator nào đó thì **mọi healthcheck sẽ có chính sách tự phục hồi giống nhau**. Phải đọc tài liệu hệ thống được chọn và thiết lập chính xác các probe, restart/backoff, rollout policy và resource requests/limits.

Khi service cần high availability, **một container đơn và restart policy không đủ**: host có thể chết, filesystem có thể lỗi, image có thể không pull được hoặc dependency có thể bị sự cố diện rộng.

## 12. Những cạm bẫy khi viết healthcheck

### 12.1. Probe phụ thuộc công cụ không có trong image

Ví dụ image `scratch` không có shell, `curl`, `wget` hoặc `test` trừ khi được đóng gói cụ thể. Một `HEALTHCHECK CMD curl ...` có thể thất bại vì **thiếu binary**, không phải server hỏng.

Giải pháp phù hợp có thể là:

- Dùng một executable probe nhỏ, có kiểm soát, được cung cấp trong image.
- Dùng ứng dụng tự hỗ trợ health-check command hoặc endpoint.
- Chọn cơ chế giám sát ngoài container nếu image tối giản không có probe nội bộ phù hợp.
- Xác minh mã thoát, stderr và timeout thay vì chỉ nhìn chữ `unhealthy`.

Không thêm shell/package manager vào image production chỉ để tiện debug nếu điều đó làm tăng bề mặt tấn công mà không cần thiết.

### 12.2. Probe chỉ chạy `ps` hoặc kiểm tra PID

Nếu PID 1 còn chạy nhưng HTTP event loop bị deadlock, lệnh kiểm tra tồn tại tiến trình có thể báo healthy không chính xác. Cần chọn tiêu chí phù hợp với khả năng phục vụ thật.

Ngược lại, nếu probe gọi toàn bộ dependency phức tạp, một lỗi ngắn của DB bên ngoài có thể làm app bị unhealthy dù việc restart app không giúp gì.

### 12.3. Probe có side effects

Không dùng healthcheck để chạy migration, xóa cache, tạo tài khoản, gửi email hoặc thực hiện giao dịch thay đổi dữ liệu. Docker có thể gọi probe **nhiều lần**, nên hành động ấy có thể lặp lại ngoài ý muốn.

Đặt nguyên tắc: probe **read-only, nhanh, idempotent** và trả mã thoát 0/1 có ý nghĩa.

### 12.4. Probe dùng localhost nhưng test sai lớp mạng

Healthcheck nội bộ không kiểm tra cổng host `-p`, reverse proxy hay firewall. Nếu mục tiêu là chặn phát hành khi người dùng không gọi được API từ ingress, cần một phép kiểm thử **từ đúng vị trí client**, không chỉ `wget localhost` trong container.

### 12.5. Probe timeout do container bị giới hạn CPU

Một container có `--cpus=0.25` hoặc bị `--cpuset-cpus` pin vào CPU bận có thể bị **CPU throttling**. Healthcheck có thể timeout dưới tải dù ứng dụng không hỏng logic.

Trước khi chọn giải pháp restart, kiểm tra:

- CPU quotas và effective cpuset.
- `docker stats`, `cpu.stat` và `nr_throttled` nếu có.
- Memory/OOM, disk I/O, file descriptors và network.
- Probe timeout/interval, startup time và p95/p99 application latency.

Thay đổi healthcheck retries/timeout một cách mù quáng có thể che lỗi thực, còn restart liên tục có thể làm CPU contention tệ hơn.

### 12.6. Healthcheck ghi thông tin nhạy cảm vào log

Docker có thể lưu output của những lần healthcheck gần nhất trong health log, người có quyền đọc Docker API/inspect có thể xem được. Không in token, password, dữ liệu cá nhân hoặc dump môi trường vào stdout/stderr của probe.

Health command không nên chứa credential nhúng trong Dockerfile vì thông tin này có thể nằm trong image metadata/history. Khi probe cần xác thực, thiết kế cách cấp bí mật phù hợp và tránh lưu thông tin nhạy cảm trong câu lệnh hiển thị.

## 13. Cách quan sát healthcheck đáng tin cậy

### 13.1. Docker inspect

~~~bash
docker inspect TEN_CONTAINER \
  --format 'State={{.State.Status}} ExitCode={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect TEN_CONTAINER \
  --format 'Health={{json .State.Health}}'
~~~

Thay `TEN_CONTAINER` bằng tên hoặc ID có thật. Dòng `.State.Health` chỉ có ý nghĩa nếu container có healthcheck; khi không có healthcheck, một số kiểu truy cập template tới trường con có thể không có giá trị hoặc gây lỗi.

Xem cấu hình healthcheck đã áp dụng:

~~~bash
docker inspect TEN_CONTAINER \
  --format 'Healthcheck={{json .Config.Healthcheck}}'
~~~

Có thể kiểm tra `Config.Healthcheck` để phát hiện việc image có healthcheck nhưng bị override, hoặc lệnh healthcheck không tồn tại.

### 13.2. Docker ps

~~~bash
docker ps -a --filter name=TEN_CONTAINER
~~~

Trường `STATUS` có thể hiển thị `Up ... (healthy)` hoặc `Up ... (unhealthy)`. Đây là thông tin tổng quát, không thay thế health log và process exit diagnostics.

### 13.3. Docker events

Docker có các **health status events** khi tình trạng thay đổi, ngoài sự kiện lifecycle như start, die và restart. Trên một môi trường thích hợp có thể quan sát:

~~~bash
docker events --filter container=TEN_CONTAINER
~~~

Lệnh này **stream sự kiện liên tục** cho đến khi người vận hành dừng (Ctrl+C). Không chạy nó vô hạn trong một pipeline không có timeout. Khi health thay đổi, sự kiện health có thể xuất hiện; **đừng nhầm nó với một sự kiện restart**.

Với giám sát thực, nên thu thập metrics/events theo API hoặc giải pháp monitoring được cấp phép, có retention và giới hạn quyền truy cập.

### 13.4. Sử dụng health log để phân biệt lỗi

Từ `docker inspect`, tìm:

- `Health.Status`: trạng thái hiện tại.
- `Health.FailingStreak`: số lần lỗi liên tiếp được ghi nhận trong điều kiện áp dụng.
- `Health.Log[].ExitCode`: kết quả từng lần probe gần đây.
- `Health.Log[].Output`: thông báo stdout/stderr được giữ lại.
- `Health.Log[].Start` và `End`: thời điểm thực thi.

Ví dụ healthcheck `wget` trả `Connection refused` thường gợi ý server chưa nghe đúng IP/port; `command not found` cho thấy thiếu công cụ; timeout có thể do app treo hoặc tài nguyên thiếu. Không kết luận nguyên nhân duy nhất chỉ từ status `unhealthy`.

## 14. Quy trình xử lý khi container unhealthy nhưng không restart

Đối với một container độc lập:

~~~mermaid
flowchart TD
    A["docker ps: Up (unhealthy)"] --> B["docker inspect: Health log + RestartCount"]
    B --> C{"PID 1 còn chạy?"}
    C -->|Không| D["Điều tra exit code, OOM,<br/>restart policy"]
    C -->|Có| E["Kiểm tra probe command,<br/>timeout, startup phase"]
    E --> F{"Probe có phản ánh lỗi thật?"}
    F -->|Không| G["Sửa healthcheck, test lại"]
    F -->|Có| H["Kiểm tra mạng, DB, CPU,<br/>memory, I/O và logs"]
    H --> I{"Ứng dụng có thể phục hồi?"}
    I -->|Có| J["Cho retry/reconnect,<br/>theo dõi hồi phục"]
    I -->|Không| K["Quyết định restart/rollout<br/>có kiểm soát + alert"]
~~~

### 14.1. Bộ lệnh kiểm tra

~~~bash
# 1. Xác định daemon và container
docker context show
docker ps -a

# 2. Tách lifecycle khỏi health
docker inspect TEN_CONTAINER \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'

docker inspect TEN_CONTAINER \
  --format 'Health={{json .State.Health}}'

# 3. Xem restart policy đã khai báo
docker inspect TEN_CONTAINER \
  --format 'RestartPolicy={{json .HostConfig.RestartPolicy}}'

# 4. Xem logs và resource
docker logs --tail 100 TEN_CONTAINER
docker stats --no-stream TEN_CONTAINER

# 5. Kiểm tra port/network nếu probe liên quan HTTP
docker inspect TEN_CONTAINER \
  --format 'Ports={{json .NetworkSettings.Ports}}'
~~~

Những lệnh trên không tự sửa tài nguyên; phù hợp làm bước đầu khi điều tra. Nếu Docker context trỏ tới daemon từ xa, cần hiểu logs/ports/hostname đang được đo **ở máy nào**.

### 14.2. Những triệu chứng và hành động phù hợp

| Triệu chứng | Khả năng liên quan | Hướng tiếp cận |
| --- | --- | --- |
| `Up (unhealthy)`, `RestartCount=0` | PID 1 vẫn sống, healthcheck fail | Đúng behavior standalone; kiểm tra probe và app |
| `Up (starting)` quá lâu | Startup chậm, probe không thành công, start period hoặc dependency | Đọc Health.Log, startup logs, resource limits |
| `unhealthy` sau khi sửa `/healthz` | Health status chưa cập nhật tới chu kỳ tiếp theo hoặc config chưa apply | Xem interval, container config thật |
| `unhealthy`, health log báo command not found | Probe thiếu công cụ trong image | Dùng probe phù hợp với image |
| `unhealthy` nhưng local HTTP 200 | Probe kiểm tra sai path/port/host, auth hoặc exit code | Chạy probe chính xác trong ngữ cảnh phù hợp |
| `healthy`, user ngoài không vào được | Probe nội bộ không kiểm tra published port/ingress | Test từ client thật, bind address, DNS, firewall |
| Container restart nhiều lần | PID 1 exit, OOM, signal, policy hoặc external actor | `.State.ExitCode`, `.RestartCount`, events, OOM |
| Compose `depends_on` không restart downstream khi DB unhealthy | Startup ordering không phải health-based self-healing | Thiết kế retry/orchestrator giám sát |
| Service trở nên unhealthy khi CPU cao | Probe timeout do throttling, app stall hoặc contention | CPU quota, `cpu.stat`, latency metrics |
| Healthcheck fail khi DB đứt kết nối ngắn | Probe phụ thuộc external service | Tách liveness/readiness, retry có giới hạn |
| Sau `docker restart` lại unhealthy | Nguyên nhân gốc chưa xử lý | Thu evidence, debug dependency/configuration |
| Container bị dừng thủ công và không tự restart | Restart policy có ngoại lệ manual stop | Xem stop event/policy, thao tác start có kiểm soát |
| Healthcheck của image base không phù hợp | Kế thừa probe cũ hoặc bị runtime override | `.Config.Healthcheck`, Dockerfile/Compose |
| Watchdog bên ngoài có restart dù Engine không làm | Có hệ thống quản trị bổ sung | Xác minh agent/orchestrator logs và quyền |

### 14.3. Tránh restart loop khi triển khai

Nếu một hệ thống bên ngoài quyết định restart container theo health, nên có:

1. **Ngưỡng lỗi ổn định** (nhiều lần probe, thời gian lỗi).
2. **Backoff và giới hạn số lần restart** trong một cửa sổ thời gian.
3. **Phân biệt lỗi local và lỗi dependency** mà restart không chữa được.
4. **Thu thập logs/metrics** trước khi hủy instance.
5. **Readiness và traffic draining** nếu phục vụ request thật.
6. **Kiểm thử sau khi khôi phục** và tạo alert khi restart lặp lại.
7. **Phương án rollback hoặc escalation** khi giới hạn tự chữa bị vượt.

Không để một watchdog vô hạn restart khi `unhealthy` trong mọi điều kiện; làm vậy có thể khuếch đại outage.

## 15. Những giới hạn quan sát khác cần nhớ

### 15.1. Docker chỉ biết điều probe kiểm tra

Một chương trình trả exit code 0 nhưng logic probe kiểm tra sai endpoint vẫn có thể đánh dấu `healthy` dù nghiệp vụ hỏng. Một chương trình trả 1 vì DNS nhất thời trục trặc có thể đánh dấu `unhealthy` dù ứng dụng có khả năng phục hồi.

### 15.2. Trạng thái có độ trễ theo lịch kiểm tra

Health state được cập nhật theo interval/timeout/retries. Sau khi lỗi xảy ra, Docker có thể vẫn báo `healthy` cho đến khi đủ chu kỳ thất bại. Sau khi lỗi được xử lý, cũng có thể cần chờ lần probe tiếp theo để thấy healthy.

Đừng thiết kế hệ thống cần phản ứng **tức thời dưới một giây** mà chỉ dựa vào healthcheck vài chục giây nếu SLO không cho phép.

### 15.3. Healthcheck không thay thế metrics và logs

Healthcheck trả về tín hiệu nhị phân/tổng hợp khá thô. Để điều tra cần thêm request latency, error rates, queue lag, resource metrics, dependency logs và audit events. Một container `healthy` nhưng có lỗi nghiệp vụ 20% vẫn có thể cần được xem là hệ thống gặp sự cố.

### 15.4. Healthcheck không giữ state hay làm backup

Một container restart theo policy có thể mất dữ liệu trong writable layer nếu bị recreate, dữ liệu tmpfs mất khi stop/start, và các phiên xử lý chưa commit có thể bị ảnh hưởng. Healthcheck không tự quản lý persistent volume, backup, checkpoint hay transaction rollback.

## 16. Câu hỏi tự kiểm tra

1. **Docker Engine standalone có tự restart container khi health chuyển `unhealthy` không?** Không, chỉ vì kết quả healthcheck thì không.
2. **`--restart=always` có nghĩa "restart khi healthcheck trả 1" không?** Không.
3. **Restart policy `on-failure` đọc exit code của ai?** Tiến trình chính/PID 1 của container, không phải lệnh healthcheck.
4. **Vì sao `docker ps` có thể hiện `Up (unhealthy)`?** PID 1 còn chạy nhưng probe thất bại đủ ngưỡng.
5. **`--health-retries=3` có nghĩa Docker restart tối đa ba lần không?** Không; đó là số lần probe lỗi để đánh dấu unhealthy.
6. **`--start-period` có làm Docker bỏ qua mọi lỗi tuyệt đối suốt thời gian đó không?** Không hoàn toàn; nếu từng có probe thành công trong start period, lỗi sau có thể bắt đầu được tính.
7. **`HEALTHCHECK NONE` dùng làm gì?** Vô hiệu hóa healthcheck của image khi cần.
8. **Một image distroless có dùng `CMD curl` được luôn không?** Không, nếu không có `curl`/shell cần thiết.
9. **Chỉ nhìn thấy `healthy` có chứng minh host published port hoạt động không?** Không; probe có thể chỉ gọi loopback nội bộ.
10. **`depends_on.condition: service_healthy` đảm bảo điều gì?** Điều kiện khởi tạo/đợi dependency healthy ở workflow Compose hỗ trợ, không phải liên tục restart khi dependency unhealthy.
11. **`depends_on.restart: true` có tự xử lý runtime health failure không?** Không; nó dành cho các thao tác Compose rõ ràng theo spec.
12. **`docker compose up --wait` có tạo background healing controller không?** Không; nó hỗ trợ chờ/xác minh khởi động.
13. **Làm sao chứng minh container unhealthy không restart?** Quan sát `.State.Health.Status`, `.State.Status`, `.RestartCount` qua `docker inspect`.
14. **Tại sao probe gọi database có thể gây false unhealthy?** Dependency lỗi tạm thời, dù ứng dụng có thể tự retry và không cần restart.
15. **Khi nào PID 1 chủ động exit để policy restart có thể hợp lý?** Khi ứng dụng xác nhận lỗi fatal không thể phục hồi và có shutdown an toàn.
16. **Vì sao không nên luôn `kill -9 1` khi healthcheck fail?** Có thể gây mất dữ liệu, restart storm và che root cause.
17. **Docker events health status có đồng nghĩa sự kiện restart không?** Không, hai nhóm sự kiện khác nhau.
18. **Vì sao healthcheck nhẹ cần timeout?** Tránh treo probe và giới hạn chi phí quan sát.
19. **Healthcheck có thể sai vì CPU quota quá thấp không?** Có; throttling/latency có thể làm probe timeout.
20. **Nếu service cần tự phục hồi liên tục và HA, phải bổ sung gì?** Giám sát/orchestration có policy rõ ràng, health/readiness, backoff, nhiều instance, kiểm tra và rollback.
21. **Probe có được in token ra output để debug không?** Không; health log/inspect có thể làm lộ dữ liệu.
22. **Tại sao nên thu thập logs trước khi restart?** Restart có thể xóa bối cảnh lỗi và khiến điều tra khó hơn.

## Tài liệu tham khảo

- [Docker Docs – Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): trạng thái, exit code, các tham số thời gian và cú pháp `HEALTHCHECK`.
- [Docker Docs – Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): `--restart`, quy tắc restart và lưu ý về vòng đời.
- [Docker Docs – Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--health-cmd`, `--health-interval`, `--health-retries`, `--restart`.
- [Docker Docs – Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): đọc `State`, `Health`, `RestartCount` và cấu hình.
- [Docker Docs – Docker events](https://docs.docker.com/reference/cli/docker/system/events/): vòng đời và health status events.
- [Docker Docs – Compose services healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck): cú pháp `healthcheck` ở cấp service.
- [Docker Docs – Compose depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on): `service_healthy`, `restart: true` và ý nghĩa điều phối khởi động.
- [Docker Docs – Docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): chạy, tạo lại và chế độ `--wait` khi được hỗ trợ.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): giới hạn CPU/memory ảnh hưởng tới probe và ứng dụng.

**Mô hình ghi nhớ:** **Healthcheck quan sát** và đánh dấu `starting`/`healthy`/`unhealthy`; **restart policy phản ứng với vòng đời của PID 1**, không tự phản ứng với trạng thái `unhealthy` của standalone container. `HEALTHCHECK`, `restart: always` và Compose `depends_on: service_healthy` là **ba cơ chế khác nhau**. Khi cần tự phục hồi, hãy thiết kế quy tắc lỗi fatal, retry, giám sát/orchestrator, backoff, kiểm thử từ client thật và bảo vệ dữ liệu trước khi chủ động restart.
