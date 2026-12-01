# Quản lý exit code của tiến trình, service và lệnh Docker Compose

## Mục tiêu học tập

Trong một stack Docker Compose, lệnh chạy thành công chưa chắc đồng nghĩa với **mọi ứng dụng đều hoạt động đúng**. Chẳng hạn, `docker compose up -d` có thể trả mã thoát `0` vì Compose đã yêu cầu Docker tạo và khởi động container thành công, nhưng vài giây sau tiến trình trong container lại kết thúc với mã `23`. Ngược lại, một job migration kết thúc bằng `0` là hoàn toàn bình thường dù `docker compose ps -a` hiển thị `Exited (0)`.

Bài thuộc chương **Vòng đời và lệnh CLI**, tập trung vào cách đọc và quản lý **exit code (mã kết thúc)** trong Docker Compose khi dựng ứng dụng nhiều container, chạy job một lần, xử lý phụ thuộc, kiểm thử tích hợp và dọn dẹp sau khi chạy.

Sau bài này, bạn có thể:

- Phân biệt mã thoát của **tiến trình chính**, trạng thái của **container/service** và mã thoát của **lệnh `docker compose ...`** mà shell nhận được.
- Quan sát mã kết thúc qua `docker compose run`, `exec`, `ps -a` và `docker inspect`, đồng thời đọc `logs` để tìm nguyên nhân.
- Hiểu đúng kết quả `up -d`, `up --wait`, `up --exit-code-from`, `--abort-on-container-exit` và `--abort-on-container-failure`.
- Truyền kết quả kiểm thử tích hợp/migration về CI mà không vô tình che mất mã lỗi.
- Nhận diện tác động của healthcheck, tín hiệu dừng, phụ thuộc service, secret và dữ liệu bền vững đến việc xác định một stack thực sự thành công.

> Ví dụ dùng Docker Compose v2 (`docker compose`), Docker Engine đang chạy và khả năng tải các image công khai. Các lệnh thao tác trong thư mục chứa `compose.yaml`. Mã thoát không có một ý nghĩa nghiệp vụ chung cho mọi chương trình: chỉ các mã do chương trình hoặc công cụ **quy định** mới có thể được giải thích chính xác.

## 1. Ba lớp kết quả cần phân biệt

### 1.1. Mã thoát của tiến trình

Khi tiến trình chính trong container kết thúc, nó có một **exit code**. Theo quy ước phổ biến trên Unix/Linux:

- `0` thường có nghĩa chương trình tự báo hoàn tất thành công.
- Mã **khác 0** thường báo lỗi hoặc một tình huống kết thúc có ý nghĩa riêng với chương trình. Ví dụ một script cố ý `exit 23` để biểu thị bài kiểm thử thất bại.
- Với tiến trình bị kết thúc do tín hiệu, shell hoặc công cụ có thể biểu diễn mã theo quy ước `128 + số tín hiệu`; chẳng hạn `137` thường liên quan SIGKILL và `143` thường liên quan SIGTERM. Đây là **đầu mối điều tra**, không đủ để kết luận lý do thực tế; đặc biệt `137` không tự chứng minh đã hết RAM.

Mã này thuộc về **tiến trình đã chạy**. Một job ngắn có thể cố ý kết thúc bằng `0`; còn web server chạy dài hạn thông thường chưa nên thoát trong khi đang phục vụ.

### 1.2. Trạng thái container/service

Docker Engine theo dõi container ở các trạng thái như `created`, `running` và `exited`. Lệnh `docker compose ps -a` hiển thị tình trạng của **các container thuộc project**, có thể kèm `Exited (mã)` và thông tin healthcheck.

Một **service** trong Compose là một khai báo để tạo và quản lý container theo vai trò (ví dụ `web`, `db`, `worker`). Service **không có một exit code tổng hợp cố định** nếu có nhiều replica hoặc container từng được tạo lại. Muốn điều tra mã thoát, cần xác định đúng **container instance** và lần chạy tương ứng.

`running` không chứng minh ứng dụng sẵn sàng; `healthy` chỉ chứng minh **healthcheck được khai báo** đã thành công, chưa chứng minh giao dịch đầu cuối qua mọi phụ thuộc.

### 1.3. Mã thoát của lệnh Compose CLI

Mỗi lần gọi `docker compose ...` là một **lệnh trên host**, có exit code riêng. Tùy subcommand, mã này có thể phản ánh:

- Việc phân tích cấu hình hoặc gọi Docker Engine thành công/thất bại.
- Mã trả về của một lệnh bên trong container (`run` hoặc `exec` khi lệnh đó thực sự chạy).
- Mã của service được chọn ở chế độ `up --exit-code-from SERVICE`.

Đừng giả định mọi lệnh Compose đều tự động lấy mã thoát của mọi container rồi trả về cho shell.

~~~mermaid
flowchart TD
    Host["Shell hoặc CI gọi<br/>docker compose ..."] --> CLI["Lệnh Compose CLI<br/>có exit code riêng"]
    CLI --> Engine["Docker Engine quản lý container"]
    Engine --> C1["Container web<br/>tiến trình còn chạy"]
    Engine --> C2["Container job<br/>tiến trình exit 23"]
    C1 --> H["Healthcheck / request thật"]
    C2 --> I["docker inspect / ps -a<br/>cho thấy exit 23"]
    CLI --> R["Shell nhận mã kết thúc<br/>tùy subcommand và tùy chọn"]
~~~

**Ví dụ dễ nhớ:** `docker compose ps` có thể trả `0` vì truy vấn trạng thái thành công, **ngay cả khi** một container trong bảng đang ở `Exited (23)`. Điều này hoàn toàn không mâu thuẫn.

## 2. Chuẩn bị một stack để quan sát các loại exit code

Tạo thư mục thực hành chứa một file `compose.yaml` như sau:

~~~yaml
name: exit-code-lab

services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - appnet
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  job-ok:
    image: alpine:3.20
    profiles: ["jobs"]
    command: ["/bin/sh", "-c", "echo 'job-ok complete'; exit 0"]

  job-fail:
    image: alpine:3.20
    profiles: ["jobs"]
    command: ["/bin/sh", "-c", "echo 'job-fail: simulated error' >&2; exit 23"]

  smoke-test:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        echo "Checking HTTP inside Compose network"
        wget -q -O /dev/null http://web:80/
        echo "Smoke test PASS"

networks:
  appnet:
~~~

**Ý nghĩa của từng service:**

| Service | Loại tiến trình | Kết quả dự kiến |
|---|---|---|
| `web` | Nginx chạy dài hạn; có healthcheck HTTP | Tiếp tục `running` và có thể đạt `healthy`. |
| `job-ok` | Lệnh một lần, chủ động `exit 0` | Container kết thúc thành công. |
| `job-fail` | Lệnh một lần, chủ động `exit 23` | Container kết thúc với mã `23`, mô phỏng tác vụ hỏng. |
| `smoke-test` | Truy cập `web` qua DNS nội bộ và kết thúc | Thành công khi HTTP request tới Nginx trả đúng, thất bại khi `wget` không thành công. |

Hai service `job-*` thuộc profile `jobs`; `smoke-test` thuộc profile `tests`. Nhờ đó, `docker compose up -d` mặc định chỉ khởi động `web`. Khi cần, ta gọi từng job trực tiếp hoặc bật profile ở phép kiểm thử.

**Các tính chất khác:** `web` publish cổng cho máy host, còn `smoke-test` dùng mạng `appnet` để gọi `http://web:80/`. Không cần publish thêm cổng cho smoke-test. File này không yêu cầu secret hay volume vì đang minh họa vòng đời; khi bổ sung database và dữ liệu bền vững, các quy tắc về exit code vẫn giữ nguyên.

Kiểm tra cấu hình trước khi chạy:

~~~bash
docker compose config -q
docker compose config --services
~~~

`config -q` trả về `0` nếu Compose chấp nhận cấu hình, nhưng **không tạo container, không thử tải image và không bảo đảm ứng dụng chạy được**.

## 3. `docker compose run`: lấy mã thoát của job ngắn

`docker compose run SERVICE` tạo một **container chạy một lần** với cấu hình của service, có thể dùng cho migration, seed dữ liệu, kiểm thử, tác vụ batch hoặc kiểm tra CLI.

Thử service thành công:

~~~bash
docker compose run --rm -T job-ok
~~~

Output dự kiến:

~~~text
job-ok complete
~~~

Thử service thất bại:

~~~bash
docker compose run --rm -T job-fail
~~~

Output dự kiến:

~~~text
job-fail: simulated error
~~~

Lệnh thứ hai thường trả **exit code 23**, là mã của chương trình đã thực thi trong container. `--rm` xóa container vừa chạy sau khi kết thúc; `-T` tắt cấp pseudo-TTY, phù hợp với script/CI không tương tác.

### 3.1. Đọc mã thoát ngay trong Bash

~~~bash
docker compose run --rm -T job-fail
job_code=$?
printf 'job exit code = %s\n' "$job_code"

if [ "$job_code" -ne 0 ]; then
  echo "Job failed"
fi
~~~

Trong Bash, `$?` chứa trạng thái của **lệnh vừa hoàn tất**. Phải lưu ngay trước khi gọi `echo`, `printf` hoặc bất kỳ lệnh khác vì chúng sẽ ghi đè `$?`.

### 3.2. Đọc mã thoát trong Windows PowerShell

~~~powershell
docker compose run --rm -T job-fail
$jobCode = $LASTEXITCODE
Write-Host "job exit code = $jobCode"

if ($jobCode -ne 0) {
    Write-Host "Job failed"
}
~~~

Với chương trình native như `docker.exe`, `$LASTEXITCODE` là mã thoát của chương trình. Biến `$?` của PowerShell thể hiện trạng thái thành công/thất bại theo quy tắc PowerShell và **không phải** số mã thoát cần lưu ở ví dụ này.

> Nếu Compose không thể tạo container (chẳng hạn Docker Engine chưa chạy, image không tồn tại, cấu hình sai), lệnh `run` vẫn thất bại nhưng mã thoát lúc đó có thể là mã lỗi của Compose/Docker **chứ không phải** mã do job phát ra. Đọc stderr và logs để phân biệt.

### 3.3. Muốn giữ container để điều tra sau khi job kết thúc

Bỏ `--rm`:

~~~bash
docker compose run -T job-fail
docker compose ps -a
~~~

Container một lần sẽ còn tồn tại ở trạng thái `Exited (23)` để kiểm tra, trừ khi bạn đã có cấu hình hoặc thao tác dọn dẹp khác. Lấy tên/ID container được tạo từ `docker compose ps -a` hoặc `docker ps -a`, rồi chạy:

~~~bash
docker inspect <CONTAINER_ID> --format '{{.State.ExitCode}}'
docker inspect <CONTAINER_ID> --format '{{.State.OOMKilled}}'
~~~

Hãy **thay `<CONTAINER_ID>` bằng ID thật** khi chạy; đây là placeholder trong tài liệu, không phải cú pháp nguyên văn của shell. Kết quả `State.ExitCode` là mã kết thúc được Docker ghi cho **container đó**; `State.OOMKilled` giúp kiểm tra liệu cgroup/Docker ghi nhận container bị OOM kill hay không.

Khi thử nghiệm xong, dọn các container một lần đã dừng bằng `docker compose rm -f job-fail` nếu chúng thuộc service `job-fail`. Với môi trường có dữ liệu, chỉ dọn đúng tài nguyên lab bạn muốn xóa.

## 4. `docker compose exec`: chạy lệnh trong container đang hoạt động

`exec` khác `run`: nó chạy **một tiến trình phụ bên trong container đang chạy**, không tạo container mới và không thay đổi lệnh chính của service.

Khởi động Nginx:

~~~bash
docker compose up -d web
docker compose ps -a
~~~

Dùng lệnh phụ trả `0`:

~~~bash
docker compose exec -T web sh -c "echo inside-web; exit 0"
~~~

Dùng lệnh phụ trả `17`:

~~~bash
docker compose exec -T web sh -c "echo simulated-check-failed; exit 17"
~~~

Nếu `exec` thực thi được, exit code mà shell host nhận có thể phản ánh mã của **lệnh phụ** (ví dụ 17), trong khi tiến trình Nginx chính vẫn đang chạy. `docker compose ps` có thể tiếp tục hiển thị `web Up (healthy)`.

Vì vậy:

- Mã lỗi của `exec` **không đồng nghĩa** tiến trình chính của service đã thoát.
- Việc `exec` báo lỗi có thể là do service chưa chạy, không tìm thấy executable, thiếu quyền hoặc lệnh bên trong trả khác 0. Cần đọc thông báo cụ thể.
- `docker compose exec` mặc định có thể cấp TTY; dùng `-T` trong CI để lệnh không đòi terminal tương tác.

Tình huống thực tế: chạy `docker compose exec -T db sh -c "..."` để kiểm tra một truy vấn, trong khi daemon database vẫn hoạt động. Mã thoát của truy vấn là **kết quả phép kiểm tra**, không phải exit code của daemon.

## 5. `up -d`: CLI thành công nhưng container có thể hỏng sau đó

Chạy:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=50 web
curl -i http://127.0.0.1:8080/
~~~

`up -d` yêu cầu tạo/khởi động các service được chọn rồi trở về terminal. Một mã thoát `0` có nghĩa thao tác Compose đã hoàn tất thành công theo hợp đồng của lệnh, **không phải** cam kết lâu dài rằng Nginx vẫn sống, mọi healthcheck đều healthy hoặc HTTP luôn trả nội dung mong đợi.

Ví dụ giả định:

~~~text
$ docker compose up -d
[+] Running ...
$ echo $?
0

$ docker compose ps -a
NAME                 SERVICE   STATUS
exit-code-lab-web-1  web       Exited (1)
~~~

Đây chỉ là tình huống minh họa: tiến trình web có thể khởi động rồi chết ngay sau khi `up -d` trả về. Mã CLI của `up -d` và mã kết thúc của Nginx là **hai kết quả khác nhau**.

### Thế `docker compose up -d --wait` thì sao?

Compose v2 có chế độ `--wait` để chờ các service đạt trạng thái **running** hoặc **healthy** (nếu có healthcheck), với timeout cấu hình bằng `--wait-timeout`. Ví dụ:

~~~bash
docker compose up -d --wait --wait-timeout 60 web
~~~

Lệnh này mạnh hơn `up -d` ở chỗ chờ tín hiệu trạng thái trước khi báo hoàn tất. Nếu service không đạt điều kiện trong thời gian chờ, CLI có thể trả mã khác `0`. Tuy vậy, điều kiện `healthy` chỉ tốt bằng healthcheck được thiết kế. Một endpoint chỉ trả `200` ở Nginx không chứng minh database, queue hay luồng nghiệp vụ đã đúng.

**Quy trình hợp lý cho web/API:** `config -q` → `up -d --wait` → HTTP request thực tế → đọc `ps` và `logs` nếu request lỗi.

### Những lệnh chỉ quan sát trạng thái

~~~bash
docker compose ps -a
docker compose logs --tail=100 web
docker compose port web 80
~~~

Khi các lệnh này trả `0`, có thể hiểu việc **truy vấn/thao tác CLI** thành công. Ví dụ `logs` chứa dòng `ERROR` nhưng lệnh `docker compose logs` vẫn có thể trả `0` vì nó chỉ hiển thị log. Muốn CI fail dựa trên lỗi ứng dụng, hãy kiểm tra response hoặc chạy test có exit code rõ ràng thay vì tìm một dòng log rồi suy luận kết quả.

## 6. `docker compose up --exit-code-from` trong kiểm thử tích hợp

Khi muốn một **lệnh** khởi động stack, chạy test rồi trả kết quả test về CI, cách phù hợp là chọn service test làm nguồn mã thoát.

Trong lab đã tạo, service `smoke-test` gọi Nginx qua mạng Compose và trả `0` nếu thành công; lệnh `wget` khác `0` sẽ khiến `sh -e` kết thúc khác `0`, nên dòng `Smoke test PASS` không được in.

Thực hiện:

~~~bash
docker compose --profile tests up --exit-code-from smoke-test
~~~

Với cách gọi này, Compose khởi chạy `web` và `smoke-test`, chờ dependency `web` đạt `healthy` theo `depends_on` của smoke-test, rồi đợi test kết thúc. `--exit-code-from smoke-test` **lấy mã thoát của service được chỉ định** làm kết quả của lệnh `up` và ngầm bật hành vi `--abort-on-container-exit`: khi một container kết thúc, Compose dừng các container còn lại trong nhóm chạy đó.

Điều cần đọc đúng:

- Nếu `smoke-test` chạy xong và trả `0`, lệnh thường kết thúc với `0`.
- Nếu `smoke-test` thất bại với mã khác `0`, CLI có thể trả mã đó để CI đánh dấu thất bại.
- Nếu một container khác kết thúc trước test, hoặc xảy ra lỗi khởi tạo/không đạt healthcheck, cần đọc thông báo CLI và logs. **Không tự đồng nhất** mã kết thúc trong những trường hợp này với kết quả bài kiểm thử đã thực hiện đầy đủ.
- Lệnh này nhằm vòng đời **test hữu hạn**. Không dùng với suy nghĩ “khởi động web chạy mãi”; vì khi test xong, Compose sẽ dừng các container liên quan.

### Phân biệt ba tùy chọn kiểm thử

| Tùy chọn của `docker compose up` | Khi nào dừng nhóm container? | Mã thoát đại diện điều gì? |
|---|---|---|
| `--abort-on-container-exit` | Dừng khi **bất kỳ** container nào kết thúc (kể cả mã 0). | Hành vi dừng theo sự kiện; không tự chỉ định một service làm nguồn mã CI. |
| `--abort-on-container-failure` | Dừng nếu container kết thúc **khác 0**. | Chú trọng phát hiện container lỗi; vẫn cần quy ước test và đọc kết quả cụ thể. |
| `--exit-code-from smoke-test` | Ngầm dùng `--abort-on-container-exit`. | Lấy exit code của **smoke-test** làm mã thoát của lệnh `up` theo tùy chọn. |

`--abort-on-container-exit` và `--abort-on-container-failure` là các chế độ dừng khác nhau; không kết hợp chúng để mong nhận một hành vi mới. Khi dùng `--exit-code-from`, hãy xác định rõ test service nào chịu trách nhiệm đưa ra kết quả cuối.

### Vì sao không chỉ chạy `docker compose up -d smoke-test`?

Job test là tiến trình hữu hạn. `up -d` có thể báo hoàn tất ngay sau khi yêu cầu khởi động, còn job có thể trả `0` hoặc `23` ít lâu sau đó; shell/CI không nhất thiết nhận mã của job. Đối với job một lần, dùng `docker compose run --rm -T smoke-test` hoặc `up --exit-code-from smoke-test` tùy cách bạn muốn quản lý vòng đời các service phụ thuộc.

Nếu test cần đọc/ghi database hoặc cache, nên dùng cấu hình mạng, secret và dữ liệu test tách biệt với dữ liệu thật. `depends_on: condition: service_healthy` hỗ trợ thứ tự ban đầu nhưng test vẫn cần timeout/retry phù hợp khi dịch vụ trở nên không sẵn sàng sau đó.

## 7. Mã 0 khi nào vẫn chưa đủ?

Có những tình huống cả CLI và process đều trả `0` nhưng chất lượng kết quả chưa đạt:

1. Job thực hiện xong, nhưng script **không hề kiểm tra** nội dung dữ liệu đầu ra.
2. Endpoint health trả `200 OK`, nhưng API phụ thuộc database bị lỗi nên truy vấn thực tế thất bại.
3. Container test chỉ in `PASS` mà không thực sự gọi endpoint; tiến trình kết thúc `0` dù application đang lỗi.
4. Một pipeline có bước test hỏng, nhưng lệnh `echo "done"` hoặc `tee` ở cuối khiến CI chỉ thấy mã của lệnh sau cùng.

Vì vậy, exit code có giá trị khi **điều kiện thành công được xác định rõ trong chương trình test**. Ví dụ một smoke-test HTTP tốt cần kiểm tra cả mã phản hồi và dữ liệu mong đợi. Một migration tốt cần chỉ trả `0` sau khi transaction và bước xác nhận phù hợp thực sự hoàn tất.

### `depends_on` không phải cơ chế truyền exit code tổng hợp

Trong Compose, phụ thuộc có thể có điều kiện:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

Điều này chờ database đạt trạng thái healthy khi khởi tạo service phụ thuộc. Nó **không** đồng nghĩa một job chạy sau sẽ tự trả mã lỗi của mọi dependency.

Với tác vụ khởi tạo hữu hạn như migration, Compose còn có điều kiện `service_completed_successfully` khi phù hợp: service phụ thuộc chỉ tiếp tục sau khi job được chờ **kết thúc thành công**. Tuy nhiên, điều kiện đó hỗ trợ điều phối, không thay thế việc xác định mã thoát của **job tổng thể** mà pipeline cần theo dõi.

Một stack có volume database có thể sống qua nhiều lần `down`/`up`, nên kiểm thử dữ liệu bền vững cần thực hiện ghi → dừng/tạo lại → đọc lại; chỉ kiểm tra exit code của `up` không xác nhận dữ liệu thực sự được giữ. Chỉ sử dụng `down -v` khi chấp nhận xóa dữ liệu test trong named volume.

## 8. Tránh đánh rơi exit code trong shell và CI

### 8.1. Bash: lưu mã lỗi trước khi in thêm log

Ví dụ cần báo thất bại của test, đồng thời vẫn thu log và dọn stack:

~~~bash
#!/usr/bin/env bash

docker compose config -q || exit $?
docker compose up -d --wait --wait-timeout 60 web || exit $?

docker compose run --rm -T smoke-test
test_code=$?

if [ "$test_code" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --tail=150 web
fi

docker compose down

exit "$test_code"
~~~

Mục đích minh họa nguyên tắc **lưu mã test vào `test_code`** trước khi gọi `ps`, `logs` hay `down`. Với script vận hành thật, nên dùng `trap` hoặc cơ chế finally của CI để dọn dẹp cả khi `up` thất bại; đồng thời thiết kế quy tắc riêng nếu việc dọn dẹp cũng thất bại.

Nếu dùng `set -e`, cần hiểu Bash có các ngoại lệ khi lệnh xuất hiện trong `if`, `while`, `&&` hay pipeline. Một cú pháp gọn nhưng thiếu kiểm soát lỗi có thể khiến lệnh kiểm tra không chạy đến bước thu thập log.

### 8.2. Bash: pipeline `tee` có thể che mã lỗi

Ví dụ dễ sai:

~~~bash
docker compose run --rm -T job-fail | tee job.log
echo "$?"
~~~

Trong Bash không bật `pipefail`, `$?` ở dòng sau thường là mã của `tee`, có thể bằng `0` dù job vừa trả `23`.

Một cách xử lý:

~~~bash
set -o pipefail
docker compose run --rm -T job-fail 2>&1 | tee job.log
job_code=$?
printf 'job code=%s\n' "$job_code"
~~~

`pipefail` là tính năng của Bash và một số shell, **không phải** tùy chọn POSIX `/bin/sh` phổ quát. Với pipeline phức tạp cần đúng mã từ từng giai đoạn, Bash còn có mảng `PIPESTATUS`; phải đọc nó ngay vì các lệnh kế tiếp thay đổi giá trị. Giữ file log chứa bí mật ngoài artifact công khai.

### 8.3. PowerShell: kiểm tra `$LASTEXITCODE` và dùng finally

Ví dụ cơ bản:

~~~powershell
docker compose config -q
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

docker compose up -d --wait --wait-timeout 60 web
if ($LASTEXITCODE -ne 0) {
    docker compose logs --tail=100 web
    exit 1
}

docker compose run --rm -T smoke-test
$testCode = $LASTEXITCODE

if ($testCode -ne 0) {
    docker compose ps -a
    docker compose logs --tail=100 web
}

docker compose down
exit $testCode
~~~

Như ví dụ Bash, mã test phải được lưu **ngay sau khi chạy lệnh test**. Đối với CI thực tế, dùng khối `try/finally` hoặc post-step để bảo đảm có bước dọn dẹp và thu log trong mọi tình huống, kể cả lúc lệnh `up` thất bại. Cẩn trọng việc ghi log qua pipeline PowerShell nếu muốn giữ đúng số mã thoát của chương trình native.

### 8.4. Mã thoát nên phản ánh kết quả nào?

Không có đáp án chung cho mọi pipeline. Cần xác định rõ quy ước:

| Tình huống | Mã mà CI nên dùng |
|---|---|
| Kiểm tra cấu hình hỏng | Mã lỗi của `docker compose config -q` hoặc lỗi pipeline tương đương. |
| Không khởi động được stack | Lỗi setup/Compose; **không gán nhầm** thành lỗi test nghiệp vụ. |
| Stack sẵn sàng, smoke test thất bại | Mã của test service/job hoặc một mã fail quy ước. |
| Test thành công nhưng thu log hỏng | Tùy chính sách CI: không làm mất kết quả test; vẫn ghi lại lỗi thu log nếu quan trọng. |
| Test thành công nhưng dọn dẹp hỏng | Tùy chính sách CI: có thể cần fail pipeline vì tài nguyên còn sót, nhưng nên báo rõ đây là lỗi cleanup. |

Cách tổ chức tốt là phân biệt **setup**, **test** và **cleanup**, mỗi giai đoạn có bằng chứng lỗi riêng. Kết quả kiểm thử không nên phụ thuộc vào mã thoát của lệnh cuối cùng được chạy trong script nếu lệnh cuối chỉ là thao tác dọn dẹp.

## 9. Khi container bị stop, restart hoặc kill

Các lệnh Compose quản lý vòng đời có ý nghĩa riêng:

~~~bash
docker compose stop web
docker compose start web
docker compose restart web
docker compose ps -a
docker compose logs --tail=100 web
~~~

- `stop` yêu cầu tiến trình dừng, thường bằng SIGTERM và sau thời hạn chờ có thể dùng SIGKILL. Mã của **lệnh `docker compose stop`** cho biết thao tác điều khiển thành công hay không; nó không phải mã mà ứng dụng tự định nghĩa cho kết quả xử lý.
- `restart` dừng rồi khởi động lại container; exit code của lần dừng cũ và trạng thái của lần chạy mới không nên bị trộn thành một kết quả nghiệp vụ.
- `start` khởi động lại container đã tồn tại nếu phù hợp; nó không giống `up` trong việc tạo mới hoặc áp dụng đầy đủ thay đổi cấu hình.
- `kill` gửi tín hiệu để kết thúc tiến trình. Nó hữu ích cho thử nghiệm khắc phục sự cố, nhưng không dùng để biểu thị một bài kiểm thử đã thất bại theo nghiệp vụ.

Nếu thấy `Exited (137)`, hãy kiểm tra log, cấu hình `stop_grace_period`, thông tin OOM của Docker và lịch sử người vận hành đã `kill` hay không. Đừng chỉ nhìn mã rồi khẳng định “chắc chắn thiếu RAM”. Nếu service có `restart: always` hoặc `unless-stopped`, container có thể tự khởi động lại; hãy quan sát restart count, trạng thái hiện tại và log của các lần chạy.

**Lưu ý quan trọng:** Các mã `137`, `143` thường dùng quy ước Unix về tín hiệu, nhưng ứng dụng hoặc runtime có thể tự trả mã tương tự. Luôn điều tra ngữ cảnh thay vì suy đoán từ một con số.

## 10. Chẩn đoán lỗi theo dấu hiệu

| Quan sát | Điều có thể kết luận | Bước tiếp theo |
|---|---|---|
| `docker compose config -q` trả `0` | Compose chấp nhận mô hình cấu hình. | Chạy `up` và xác minh runtime. |
| `docker compose up -d` trả `0`, sau đó `web Exited (1)` | Thao tác khởi động ban đầu xong nhưng process web đã lỗi. | `docker compose logs web`, kiểm tra command/entrypoint, mount và biến môi trường. |
| `docker compose ps` trả `0` nhưng bảng có `Exited (23)` | Lệnh truy vấn thành công; có container từng kết thúc với mã 23. | Xác định container, đọc logs hoặc `inspect State.ExitCode`. |
| `docker compose exec -T web ...` trả `17` nhưng web vẫn healthy | Tiến trình phụ `exec` hỏng, chưa chứng minh tiến trình chính hỏng. | Kiểm tra lệnh phụ, đầu vào và HTTP test thực tế. |
| `docker compose logs web` trả `0` dù log có `ERROR` | Lệnh xem log hoàn tất; dòng `ERROR` không tự ảnh hưởng mã của `logs`. | Sửa nguyên nhân theo log và thêm phép kiểm tra có exit code. |
| Job `run --rm` trả `23` | Thường phản ánh tiến trình job đã chạy rồi kết thúc với 23. | Đọc output; xác minh không phải lỗi khởi tạo Compose. |
| Healthcheck `unhealthy` nhưng process vẫn `running` | Tiến trình chính còn chạy, tiêu chí healthcheck chưa đạt. | Kiểm tra lệnh healthcheck, dependency, log và request thật. |
| `up --exit-code-from smoke-test` khác `0` | Test được chỉ định hoặc vòng setup bị lỗi. | Phân biệt test đã chạy chưa; xem log service test và service phụ thuộc. |
| Mã `137` xuất hiện | Có thể liên quan SIGKILL/OOM hoặc mã do chương trình trả. | Kiểm tra `State.OOMKilled`, log, giới hạn bộ nhớ và thao tác stop/kill. |
| CI báo `0` dù job có lỗi | Mã có thể bị lệnh sau hoặc pipeline che mất. | Lưu `$?`/`$LASTEXITCODE` ngay, xem `pipefail` và quy tắc exit cuối. |

### Trình tự điều tra một lần kiểm thử thất bại

~~~mermaid
flowchart TD
    A["CI hoặc terminal nhận exit code khác 0"] --> B{"Compose có tạo và chạy được container test?"}
    B -->|Không| C["Kiểm tra config, Docker Engine,<br/>image, port, network, secret"]
    B -->|Có| D["Xem logs của test và dependency"]
    D --> E{"Test chạy xong và tự trả mã lỗi?"}
    E -->|Có| F["Kiểm tra assertion, đầu vào,<br/>HTTP/DB/queue và kết quả"]
    E -->|Không| G["Kiểm tra signal, OOM, timeout,<br/>healthcheck và điều kiện chờ"]
    C --> H["Sửa setup, chạy lại"]
    F --> H
    G --> H
~~~

Không dùng một phép kiểm tra để thay thế tất cả: `config` xác thực mô hình; `ps`/`inspect` cho biết vòng đời; `logs` cho dấu vết lỗi; còn request, truy vấn database hay kiểm thử nghiệp vụ mới xác nhận hệ thống thực hiện đúng công việc mong muốn.

## 11. Thực hành kiểm tra hiểu bài

### Bài A — Mã thoát của hai job

Chạy hai lệnh và lưu mã tương ứng trong shell:

~~~bash
docker compose run --rm -T job-ok
docker compose run --rm -T job-fail
~~~

**Tiêu chí đạt:** Phân biệt được `0` và `23`, đồng thời giải thích vì sao `--rm` giúp không để lại container job nhưng khiến bạn không còn container để `inspect` sau khi lệnh xong.

### Bài B — Tiến trình `exec` không làm web dừng

~~~bash
docker compose up -d web
docker compose exec -T web sh -c "exit 17"
docker compose ps -a
curl -i http://127.0.0.1:8080/
~~~

**Tiêu chí đạt:** Quan sát mã khác 0 của lệnh phụ nhưng `web` vẫn chạy và có thể phục vụ HTTP; lý giải được các lớp exit code khác nhau. Nếu dùng cổng host khác do `WEB_PORT`, hãy sửa URL kiểm tra tương ứng.

### Bài C — Chạy smoke test như một phiên CI

~~~bash
docker compose --profile tests up --exit-code-from smoke-test
~~~

**Tiêu chí đạt:** Trình bày service nào quyết định exit code của Compose, vì sao `web` được khởi động trước khi kiểm thử và điều gì xảy ra với stack khi smoke-test kết thúc. Sau đó sửa tạm URL thành `http://web:9999/` trong `smoke-test` để tạo lỗi truy cập, chạy lại và quan sát mã khác 0. Khôi phục file về URL đúng sau thực hành.

### Bài D — Phát hiện mã lỗi bị che mất

Trong Bash, chạy `docker compose run --rm -T job-fail | tee job.log`, xem `$?` rồi thử lại khi bật `set -o pipefail`. Giải thích lý do mã `0` của `tee` có thể che mã `23` của job. Trong PowerShell, ghi nhận số mã thoát bằng `$LASTEXITCODE` ngay sau khi gọi lệnh native.

### Bài E — Thiết kế kiểm thử với database

Giả sử thêm service `db` (MariaDB) cùng named volume, healthcheck và secret file. Hãy mô tả một job test thực hiện: chờ DB sẵn sàng → ghi một bản ghi thử → truy vấn xác nhận → trả `0` chỉ khi dữ liệu đúng. Nêu rõ mã lỗi nào phải làm CI fail và cách bảo toàn dữ liệu test khi chạy lại bằng volume. Nhớ rằng secret file không nên bị in ra log khi điều tra, và `docker compose down -v` sẽ xóa named volume do project quản lý.

### Câu hỏi ôn tập

1. Vì sao `docker compose ps` có thể trả exit code `0` khi vẫn hiển thị container `Exited (1)`?
2. Một job migration `Exited (0)` có phải lỗi không? Khác gì một web server bất ngờ `Exited (0)`?
3. `docker compose up -d` trả `0` đã bảo đảm toàn bộ dependency healthy chưa? `--wait` bổ sung kiểm tra gì và còn thiếu gì?
4. Lệnh `docker compose run --rm -T job-fail`, `docker compose exec -T web ...` và `docker compose up --exit-code-from smoke-test` khác nhau ở phạm vi mã thoát ra sao?
5. Vì sao `137` chưa đủ để khẳng định OOM? Cần kiểm tra thêm thông tin nào?
6. Nếu CI chỉ lấy mã thoát cuối cùng của `docker compose down`, nguy cơ là gì và nên sửa script như thế nào?

**Ghi nhớ:** Exit code luôn có **chủ thể và thời điểm**: tiến trình job, tiến trình chính của container, lệnh phụ `exec` hoặc chính lệnh Compose CLI. Với stack nhiều service, quản lý tốt mã thoát nghĩa là chọn đúng service chịu trách nhiệm kết quả, thu bằng chứng từ `ps`/`inspect`/`logs`, xác nhận hành vi thực tế và giữ nguyên mã thất bại khi chuyển kết quả tới pipeline.

