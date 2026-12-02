# Theo dõi kết quả bằng docker wait và mã thoát

Một container có thể chạy xong, dừng lại và để lại **mã thoát (exit code)** cho biết tiến trình chính kết thúc theo cách nào. Lệnh `docker wait` là công cụ đơn giản để **chờ container dừng rồi nhận mã thoát đó**. Nó đặc biệt hữu ích với job xử lý dữ liệu, tác vụ định kỳ, script CI/CD hoặc bất kỳ thao tác nào cần biết container đã hoàn thành trước khi bước tiếp theo bắt đầu.

Điểm dễ nhầm nhất: **giá trị mà `docker wait` in ra là mã thoát của container**, trong khi **mã thoát của chính tiến trình Docker CLI** cho biết lệnh gọi Docker API thành công hay thất bại. Một job có thể kết thúc với mã `7`, lệnh `docker wait` in `7`, nhưng chính lệnh `docker wait` vẫn trả mã `0` cho shell vì đã lấy được kết quả thành công.

Bài học thuộc chương **Vòng đời container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu cách quan sát kết quả giúp kết nối kiến thức Docker Engine, image, container, Dockerfile, Compose, giới hạn tài nguyên và vận hành thực tế: xây dựng pipeline tin cậy, phát hiện lỗi của job và chẩn đoán tình huống container dừng bất ngờ.

## 1. Container kết thúc như thế nào?

Khi Docker khởi tạo container từ image, Docker Engine cấu hình filesystem, network, mount, giới hạn tài nguyên và chạy **tiến trình chính (PID 1 trong PID namespace của container)**. Container thường chuyển từ trạng thái `created` sang `running`; khi tiến trình chính kết thúc, container chuyển sang `exited` và lưu thông tin kết quả.

```mermaid
flowchart TD
    A["Image + cấu hình docker run"] --> B["created"]
    B -->|"docker start / docker run"| C["running"]
    C -->|"tiến trình chính kết thúc"| D["exited"]
    C -->|"docker stop: yêu cầu dừng"| E["tiến trình nhận stop signal"]
    E -->|"kết thúc trong thời hạn"| D
    E -->|"không kết thúc: bị kill"| D
    D -->|"docker start lại cùng container"| C
    D -->|"docker rm"| F["removed"]
    C -->|"docker pause"| P["paused"]
    P -->|"docker unpause"| C
```

Sơ đồ trên là mô hình khái quát. Trạng thái thực tế có thể bao gồm `restarting`, `dead` và các trạng thái trung gian tùy daemon, restart policy và thao tác quản lý.

Một số lệnh quan sát liên quan:

| Lệnh | Ý nghĩa |
| --- | --- |
| `docker ps` | Liệt kê container đang chạy theo mặc định |
| `docker ps -a` | Liệt kê cả container đã dừng hoặc đã được tạo nhưng chưa chạy |
| `docker logs <container>` | Đọc output của tiến trình container được logging driver hỗ trợ |
| `docker inspect <container>` | Xem trạng thái, mã thoát, thời điểm và cấu hình container |
| `docker wait <container>` | **Chờ container dừng, rồi in mã thoát của container** |
| `docker events` | Theo dõi sự kiện lifecycle như create, start, die, destroy |
| `docker stop <container>` | Yêu cầu container dừng theo cơ chế tín hiệu và thời hạn |
| `docker kill <container>` | Gửi tín hiệu cho tiến trình chính; mặc định là `SIGKILL` trên Linux |

Mã thoát thường nằm trong `State.ExitCode` của thông tin container. `docker wait` cung cấp cách chờ và lấy kết quả mà không cần liên tục hỏi `docker ps` trong vòng lặp.

## 2. `docker wait` hoạt động ra sao?

Cú pháp:

```bash
docker wait CONTAINER [CONTAINER...]
# Cùng chức năng:
docker container wait CONTAINER [CONTAINER...]
```

Trong đó `CONTAINER` là tên hoặc ID container.

**Hành vi quan trọng:**

1. Nếu container còn chạy, `docker wait` thường **giữ lệnh ở trạng thái chờ** cho tới khi container dừng.
2. Khi container dừng, lệnh **in mã thoát của container ra stdout**.
3. Nếu container đã dừng nhưng chưa bị xóa, `docker wait` có thể **trả ngay mã thoát được lưu**.
4. `docker wait` **không tự dừng, không khởi động, không xóa** container và không kiểm tra sức khỏe ứng dụng.
5. Có thể truyền nhiều container; Docker in mã thoát của từng container, nhưng nếu cần ghép mã với từng tên trong script thì nên chờ từng container riêng hoặc quản lý ánh xạ rõ ràng.

Ví dụ:

```text
$ docker wait batch-job
0
```

Dòng `0` là **kết quả của tiến trình chính trong `batch-job`**; nó không phải tên container, thời gian chạy hay số lượng container.

Một lệnh `docker wait` có thể kết thúc bằng lỗi của chính Docker CLI nếu container không tồn tại, socket/daemon không truy cập được, kết nối bị gián đoạn hoặc API trả lỗi. Khi đó không nên coi dòng lỗi là một mã thoát hợp lệ của job.

### 2.1. Phân biệt mã thoát của container và mã thoát của Docker CLI

Giả sử tiến trình trong container kết thúc với `exit 7`. Khi đó:

```bash
docker wait batch-job
# stdout: 7

echo "$?"
# Thông thường: 0, nếu docker wait gọi API thành công
```

Hai giá trị có ý nghĩa khác nhau:

| Giá trị | Đại diện cho | Trong ví dụ |
| --- | --- | --- |
| **Dòng stdout của `docker wait`** | Exit code của **tiến trình chính trong container** | `7`: job thất bại theo quy ước của ứng dụng |
| **`$?` ngay sau `docker wait`** | Exit status của **Docker CLI** trong shell POSIX | `0`: CLI lấy được kết quả thành công |
| **`docker inspect ... State.ExitCode`** | Mã thoát lưu trong trạng thái container | `7` sau khi container kết thúc |

Vì thế, đoạn script chỉ kiểm tra `$?` của `docker wait` sẽ dễ **báo pipeline thành công giả** khi job trong container đã thất bại. Muốn trả kết quả của job cho bước tiếp theo, cần **đọc stdout của `docker wait`, kiểm tra API thành công, rồi đánh giá mã nhận được**.

> **Quy tắc:** `docker wait` thành công chỉ chứng minh bạn **nhận được mã thoát**; mã đó mới là một trong các tín hiệu để xác định job **hoàn thành thành công hay thất bại**.

## 3. Thực hành: job thành công, job lỗi và kết quả của `docker wait`

Các ví dụ dưới đây dùng Docker Engine đang hoạt động và image `alpine:3.21`. Lệnh giả định terminal Bash hoặc shell POSIX trên Linux/macOS/WSL. Trong Windows PowerShell, cú pháp `$?`, `$(...)` và cách trích dẫn có khác biệt; nên dùng WSL hoặc chuyển đoạn script theo cú pháp PowerShell.

### 3.1. Tạo hai container làm tác vụ ngắn hạn

```bash
docker run -d --name wait-ok --restart=no alpine:3.21 \
  sh -c 'echo "Bat dau job thanh cong"; sleep 2; exit 0'

docker run -d --name wait-fail --restart=no alpine:3.21 \
  sh -c 'echo "Gia lap loi nghiep vu" >&2; sleep 2; exit 7'
```

Giải thích:

- `-d`: Docker CLI trả về container ID khi đã yêu cầu chạy ở chế độ nền; lệnh gọi không chờ job hoàn thành.
- `--name`: đặt tên dễ theo dõi.
- `--restart=no`: tránh chính sách tự khởi động lại làm khó dự đoán vòng đời trong bài thực hành (đây cũng là chính sách mặc định nếu không chỉ định).
- `sh -c '...'`: cho shell trong container chạy chuỗi lệnh; lệnh `exit` cuối quyết định mã thoát của tiến trình chính trong hai ví dụ này.
- `sleep 2`: tạo khoảng trễ ngắn để có thể thấy tác dụng của `docker wait`; nếu bạn chạy chậm hơn, container có thể đã dừng khi bắt đầu chờ.

Xem nhanh trạng thái:

```bash
docker ps -a --filter "name=wait-"
```

Nếu container đã hoàn thành, cột STATUS có thể hiển thị thông tin như `Exited (0)` hoặc `Exited (7)`. Thông tin hiển thị này chỉ mang tính minh họa vì thời điểm thực thi ảnh hưởng đến trạng thái bạn nhìn thấy.

### 3.2. Chờ và đọc mã thoát

```bash
docker wait wait-ok
# Kết quả trên stdout: 0

docker wait wait-fail
# Kết quả trên stdout: 7
```

Bạn có thể chạy `docker wait` trước khi container kết thúc và quan sát lệnh chặn shell; hoặc chạy sau khi nó đã kết thúc và nhận kết quả gần như ngay lập tức. Lệnh không tự in log ứng dụng, nên hãy đọc log riêng:

```bash
docker logs wait-ok
docker logs wait-fail
```

Log là thông tin giúp hiểu **nguyên nhân** và **bối cảnh**; exit code cho biết **kết quả được báo về**. Một ứng dụng có thể ghi dòng chứa từ “error” nhưng vẫn thoát `0`, hoặc thoát khác `0` mà không ghi log, tùy thiết kế ứng dụng.

### 3.3. Kiểm chứng thông tin được lưu sau khi job dừng

```bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' wait-ok
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' wait-fail
```

Khi đã kết thúc, kết quả mong đợi tương tự:

```text
exited 0
exited 7
```

Xem thêm dấu thời gian và cờ bị OOM:

```bash
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} FinishedAt={{.State.FinishedAt}}' wait-fail
```

Nếu `State.Status` vẫn là `running`, **chưa được suy diễn `ExitCode` là kết quả cuối**. Hãy chờ container dừng trước khi dùng exit code để quyết định thành/bại.

### 3.4. Dọn container sau khi đã đọc kết quả

```bash
docker rm wait-ok wait-fail
```

Hai container chỉ có thể bị xóa bằng `docker rm` thông thường sau khi đã dừng. Nếu bạn thực hành lại và thấy lỗi tên container đã tồn tại, kiểm tra `docker ps -a` trước khi tạo mới.

Không dùng `--rm` ở lệnh `docker run` nếu mục tiêu là gọi `docker wait` **sau khi job hoàn thành**, bởi Docker có thể tự xóa container ngay khi nó dừng, gây tình huống đối tượng không còn tồn tại. Với job nền cần thu thập mã thoát và log, nên giữ container đủ lâu để đọc kết quả rồi chủ động dọn.

## 4. Đọc mã thoát của tiến trình chính đúng cách

### 4.1. Exit code có ý nghĩa gì?

Trên Linux và các hệ thống dùng quy ước Unix, các tiến trình thường trả về giá trị trạng thái cho tiến trình cha:

- `0`: theo quy ước là hoàn thành thành công.
- **Khác `0`**: theo quy ước là lỗi, điều kiện bất thường hoặc một kết quả do ứng dụng tự định nghĩa.
- Một số giá trị nhất định có ý nghĩa quen thuộc trong shell/container tooling; tuy nhiên **ứng dụng có thể tự chọn mã lỗi**. Phải tham chiếu tài liệu ứng dụng để giải thích chính xác.

Với shell POSIX, mã trạng thái quan sát được thường nằm trong khoảng `0..255`; không nên thiết kế quy ước lỗi ứng dụng dựa trên các giá trị tùy ý vượt quá phạm vi đó. Exit code là tín hiệu hữu ích nhưng **không thay thế** log, số liệu và trạng thái dữ liệu đầu ra.

### 4.2. Những mã thường gặp trong Docker

| Mã thoát | Cách hiểu thực tế | Điều cần xác minh |
| --- | --- | --- |
| `0` | Tiến trình chính kết thúc bình thường theo quy ước | Dữ liệu đầu ra, kiểm thử nghiệp vụ nếu thành công cần đảm bảo chính xác |
| `1` | Nhiều ứng dụng dùng cho lỗi chung | Log ứng dụng, tham số và cấu hình |
| `2` và các mã do ứng dụng chọn | Thường là lỗi điều kiện/tham số theo quy ước của ứng dụng | Tài liệu và log của tiến trình chính |
| `125` | Đặc biệt được Docker CLI dùng khi **`docker run` tự thất bại** | Có phải CLI/daemon không tạo hoặc không chạy được container? Không tự gán cách hiểu đó cho mọi `State.ExitCode=125` |
| `126` | Khi dùng `docker run`, thường báo command được chỉ định không thể được gọi | Quyền thực thi, định dạng tệp, entrypoint, OS/architecture |
| `127` | Khi dùng `docker run`, thường báo command được chỉ định không tồn tại | Đường dẫn, PATH, tên executable và image |
| `137` | Thường liên quan `SIGKILL` (128 + 9 theo quy ước shell) | Có bị OOM không, có `docker kill` hoặc stop timeout không? |
| `143` | Thường liên quan `SIGTERM` (128 + 15) | Ai yêu cầu dừng? Tiến trình xử lý tín hiệu ra sao? |

**Cẩn thận với `125`, `126`, `127`:** bảng ý nghĩa đặc biệt thường áp dụng cho **kết quả gọi `docker run`** khi Docker không thể thực hiện yêu cầu hoặc command không chạy được. Chúng **không phải mã lỗi dành riêng cho Docker trong mọi ứng dụng**; một tiến trình tự gọi `exit 127` thì `docker wait` vẫn có thể in `127`. Phải xem CLI, sự kiện và log để xác định mã tới từ đâu.

Tương tự, `137` chỉ cho thấy tình huống phù hợp với `SIGKILL` trong nhiều trường hợp Linux; **không đủ để khẳng định chắc chắn thiếu RAM**. Kiểm tra `State.OOMKilled`, sự kiện Docker, thông tin host/cgroup và tác động của người vận hành trước khi kết luận.

### 4.3. Exit code thuộc về tiến trình nào?

Docker theo dõi **tiến trình chính** của container, tức chương trình khởi chạy được tạo từ `ENTRYPOINT` và `CMD` hoặc tham số lệnh thay thế khi chạy.

- Nếu tiến trình chính kết thúc, container thường dừng, dù nó từng tạo các tiến trình con.
- Nếu tiến trình con thất bại nhưng chương trình chính **bỏ qua lỗi** rồi kết thúc bằng `0`, `docker wait` vẫn nhận `0`.
- Nếu script wrapper bắt lỗi và trả đúng mã lỗi cuối, `docker wait` mới phản ánh lỗi đó.
- `docker exec` chạy thêm một tiến trình **bên trong container đang chạy** và có mã thoát riêng cho lần thực thi này; mã đó **không thay thế `State.ExitCode` của PID 1**.

Ví dụ dễ mắc lỗi:

```dockerfile
FROM alpine:3.21
CMD ["sh", "-c", "false; echo 'Da chay xong'"]
```

Shell vẫn chạy `echo` sau khi `false` thất bại. Khi `echo` thành công, shell có thể kết thúc với mã `0`, nên container được báo là thành công dù một bước trước đó hỏng.

Một phiên bản thích hợp cho job phải dừng khi bước quan trọng thất bại:

```dockerfile
FROM alpine:3.21
CMD ["sh", "-c", "false || exit $?; echo 'Chi in neu thanh cong'"]
```

Ở đây, shell kết thúc với mã của bước lỗi. Trong ứng dụng thực tế, nên thiết kế việc bắt exception, xử lý signal và mã thoát của PID 1 một cách rõ ràng. Với shell script phức tạp, dùng chính sách lỗi phù hợp và kiểm tra cả pipeline; `set -e` không phải giải pháp tự động đúng cho mọi biểu thức shell.

## 5. Viết script chờ job và truyền lỗi về CI/CD

Một trường hợp điển hình: pipeline cần tạo container để chạy phép kiểm thử, chờ xong, xem log, rồi **thất bại nếu job trả mã khác `0`**.

### 5.1. Bash: lấy stdout của `docker wait` thành biến

```bash
job_id=$(docker run -d --restart=no alpine:3.21 \
  sh -c 'echo "Chay test"; sleep 2; exit 7') || exit 1

if job_code=$(docker wait "$job_id"); then
  echo "Container da dung, ma thoat=$job_code"
else
  echo "Khong the lay ket qua container tu Docker Engine" >&2
  exit 1
fi

docker logs "$job_id"
docker rm "$job_id" >/dev/null

if [ "$job_code" -ne 0 ]; then
  echo "Job that bai (exit code $job_code)" >&2
  exit "$job_code"
fi

echo "Job thanh cong"
```

Luồng này có ba bước logic khác nhau:

1. `docker run -d` tạo/khởi động container và trả về ID; một request Docker thất bại sẽ khiến script dừng ở nhánh `|| exit 1`.
2. `job_code=$(docker wait "$job_id")` lưu **nội dung stdout** của Docker CLI (mã thoát ứng dụng). Nhánh `if` kiểm tra **lệnh Docker CLI có lấy kết quả thành công không**.
3. `if [ "$job_code" -ne 0 ]` kiểm tra **job có báo lỗi không**, sau đó truyền mã đó lên tiến trình cha/pipeline.

Ví dụ cố ý `exit 7`, nên pipeline sử dụng exit status cuối của script sẽ báo lỗi. Nếu thay thành `exit 0`, nhánh thành công sẽ được thực hiện. Trong hệ thống thực tế nên bổ sung cleanup nếu script bị ngắt, và bảo đảm `docker logs`/dọn container không che mất mã thoát của job.

### 5.2. Bản Bash có dọn dẹp kể cả khi gặp lỗi

Có thể viết gọn với `trap`, giúp giảm container rác nếu script chấm dứt sớm:

```bash
#!/usr/bin/env bash
set -u

cid=$(docker run -d --restart=no alpine:3.21 \
  sh -c 'echo "Xu ly batch"; exit 7') || exit 1

cleanup() {
  docker rm -f "$cid" >/dev/null 2>&1 || true
}
trap cleanup EXIT

if ! result=$(docker wait "$cid"); then
  echo "Docker API/CLI that bai khi cho container" >&2
  exit 1
fi

if ! docker logs "$cid"; then
  echo "Khong doc duoc log tu container" >&2
fi

case "$result" in
  0)
    echo "Job hoan thanh"
    ;;
  ''|*[!0-9]*)
    echo "Ma thoat khong hop le: $result" >&2
    exit 1
    ;;
  *)
    echo "Job that bai voi ma $result" >&2
    exit "$result"
    ;;
esac
```

Script kiểm tra giá trị dạng số trước khi dùng làm exit status của shell. Mã do tiến trình container trả theo quy ước Unix thường thuộc khoảng `0..255`; nếu xây dựng hệ thống sản xuất, cần ràng buộc phạm vi đầu vào và quy ước lỗi để phù hợp công cụ orchestration và CI đang dùng.

Trong ví dụ này, `docker logs` lỗi được ghi nhận nhưng không thay mã lỗi ứng dụng; chính sách của tổ chức có thể yêu cầu thất bại cả khi không đọc được log. `trap` chỉ chạy nếu shell có cơ hội xử lý `EXIT`; nó không bảo đảm cleanup khi tiến trình runner bị `SIGKILL` hoặc host gặp sự cố.

### 5.3. Những trường hợp cần chú ý khi tự động hóa

- **Không dùng `docker wait` vô thời hạn với job có thể bị treo.** Trang bị timeout từ runner/orchestrator hoặc cơ chế giám sát khác; timeout của công cụ chờ không tự đồng nghĩa container đã dừng. Sau timeout, cần chính sách dừng và dọn container rõ ràng.
- **Không để job bị xóa quá sớm.** Tránh `docker run --rm -d ...` nếu bạn định gọi `docker wait`/đọc log sau khi tiến trình đã kết thúc.
- **Không bỏ qua trạng thái Docker CLI.** Container không tồn tại hoặc daemon mất kết nối là lỗi *thu thập kết quả*, khác mã lỗi từ ứng dụng.
- **Không nhầm success của image build với success của runtime job.** `docker build` kiểm tra bước xây image; `docker wait` kiểm tra lần chạy container cụ thể.
- **Ghi nhận ID của container mới tạo.** Dùng ID do `docker run -d` trả về sẽ giảm nhầm lẫn khi trên host có nhiều container tên gần giống nhau.
- **Đọc log và kiểm tra output/artefact nghiệp vụ.** Mã `0` không chứng minh tệp xuất ra đúng, yêu cầu nghiệp vụ đã đạt hoặc dữ liệu đã ghi bền vững.

## 6. Phân biệt dừng chủ động, tín hiệu và OOM

### 6.1. Khi gọi `docker stop`

Trên Linux, `docker stop` yêu cầu tiến trình chính kết thúc bằng **stop signal** được cấu hình (mặc định thường là `SIGTERM`), sau đó chờ một khoảng thời gian. Nếu tiến trình không dừng đúng hạn, Docker có thể gửi `SIGKILL`.

```bash
docker stop my-job
docker wait my-job
```

Sau khi `docker stop` đã hoàn tất, `docker wait` có thể trả mã thoát lưu sẵn. Mã cụ thể phụ thuộc cách tiến trình xử lý signal:

- Nếu ứng dụng bắt `SIGTERM`, thực hiện cleanup và chủ động `exit 0`, mã có thể là `0`.
- Nếu tiến trình kết thúc do `SIGTERM`, trạng thái thường được biểu diễn thành `143` trên Linux theo quy ước 128 + 15.
- Nếu phải `SIGKILL` do quá thời gian chờ, thường gặp `137` theo quy ước 128 + 9.

**Không kết luận “143 là lỗi ứng dụng” hoặc “137 chắc chắn OOM” chỉ từ con số.** Việc dừng theo kế hoạch và lỗi tài nguyên cần được phân biệt bằng sự kiện, cấu hình và log.

### 6.2. Khi container bị OOM kill

Nếu cgroup/host thiếu bộ nhớ hoặc container vượt giới hạn memory liên quan, kernel có thể chấm dứt một tiến trình bằng `SIGKILL`. Nếu việc đó làm tiến trình chính kết thúc, container có thể dừng với mã `137`. Docker cung cấp cờ trạng thái để hỗ trợ điều tra:

```bash
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' my-job
```

Dự kiến cờ `OOMKilled=true` trong tình huống Docker ghi nhận container bị OOM kill. Tuy nhiên, điều tra thực tế còn cần xét log kernel, sự kiện của daemon, thống kê cgroup và giới hạn memory của container. Cờ này không đại diện cho mọi nguyên nhân gây thiếu RAM trên host, và mã `137` có thể xuất hiện bởi `docker kill` hoặc timeout của `docker stop` mà không phải OOM.

Các lệnh liên quan:

```bash
docker stats --no-stream
docker events --filter container=my-job
docker inspect --format '{{.HostConfig.Memory}}' my-job
```

`docker stats` chỉ phản ánh container còn hoạt động ở thời điểm lấy mẫu; dùng công cụ giám sát lưu lịch sử và sự kiện hệ thống để phân tích sự cố đã xảy ra. `HostConfig.Memory` biểu thị giới hạn cấu hình theo byte khi có áp dụng; giá trị `0` thường nghĩa là Docker chưa đặt hard limit cụ thể cho tùy chọn này.

### 6.3. Phân biệt `docker wait` với healthcheck

Image có thể khai báo `HEALTHCHECK`; Docker ghi nhận trạng thái như `starting`, `healthy` hoặc `unhealthy` tùy kết quả probe. Nhưng **`unhealthy` không tự làm PID 1 kết thúc** và `docker wait` **không tự trả về** chỉ vì healthcheck thất bại.

| Điều muốn biết | Cơ chế thích hợp |
| --- | --- |
| Tiến trình chính đã kết thúc chưa? | `docker wait`, `docker ps -a`, `docker inspect .State.Status` |
| Mã thoát của container là bao nhiêu? | `docker wait` sau khi dừng, `docker inspect .State.ExitCode` |
| Ứng dụng còn phục vụ request đúng không? | Healthcheck, readiness/liveness probe, kiểm thử HTTP/giao dịch |
| Đã xảy ra lỗi gì trước khi dừng? | Log, sự kiện, metric, trace, kiểm tra tài nguyên |

Vì vậy, với web server chạy liên tục, `docker wait` thường **không phải công cụ kiểm tra “server đã sẵn sàng”**: nó sẽ chờ server dừng. Ngược lại, với **one-shot job**, `docker wait` là cơ chế phù hợp để xác định thời điểm hoàn thành và lấy exit code.

## 7. Restart policy và những thay đổi trong cách quan sát kết quả

Docker có các restart policy như `no`, `on-failure`, `always`, `unless-stopped`. Chúng quyết định liệu daemon có cố gắng khởi động lại container sau khi tiến trình chính kết thúc hay không, theo quy tắc riêng của từng policy.

Ví dụ một service cấu hình `--restart=on-failure` có thể thất bại, được khởi động lại và sau đó chạy thành công. Điều này khiến câu hỏi “container đã xong chưa?” trở nên phức tạp hơn:

- Một container có thể trải qua nhiều **lần chạy tiến trình chính**, mỗi lần có mã thoát riêng.
- Trạng thái `restarting` cho thấy daemon có thể đang chuẩn bị chạy lại, nên quan sát một thời điểm chưa đủ để kết luận quá trình đã hoàn tất.
- `docker wait` dùng để chờ điều kiện dừng theo API Docker, **không phải công cụ tổng hợp mọi lần retry hay quyết định job cuối cùng đã thành công sau bao lần thử**.
- Đối với batch job cần mã thoát quyết định pipeline, ưu tiên tắt restart tự động cho lần chạy thử nghiệm hoặc thiết kế cơ chế orchestration/retry riêng có giới hạn và điều kiện hoàn thành rõ ràng.

Các lệnh tham khảo:

```bash
docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' my-job
docker inspect --format '{{.RestartCount}}' my-job
docker ps -a
```

`docker wait` là cơ chế đồng bộ hữu ích, nhưng nó không tự quản lý policy retry, timeout, backoff hay đưa job thành công theo nghĩa nghiệp vụ.

## 8. So sánh với `docker run`, `docker logs -f`, `docker exec` và Compose

| Công cụ | Chờ điều gì? | Kết quả chính |
| --- | --- | --- |
| `docker run IMAGE COMMAND` (không `-d`) | Tương tác/attach vào tiến trình container theo cách chạy được cấu hình | Thường truyền exit status của container qua CLI khi hoàn thành, nếu phiên attach không lỗi |
| `docker run -d IMAGE COMMAND` | Không chờ tiến trình kết thúc | Trả container ID sau khi Docker khởi tạo/chạy thành công |
| `docker wait CONTAINER` | Container dừng | **In container exit code ra stdout** |
| `docker logs -f CONTAINER` | Theo dõi dòng log cho đến khi kết thúc hoặc phiên theo dõi bị ngắt | Log; không phải giao diện lấy mã thoát để quyết định job |
| `docker exec CONTAINER COMMAND` | Tiến trình phụ được chạy trong container đang chạy | Mã thoát của **COMMAND đó**, không đồng nghĩa mã của PID 1 |
| `docker compose up --exit-code-from SERVICE` | Theo vòng đời nhóm service theo ngữ nghĩa Compose | Có thể truyền exit code của service được chọn và dừng stack theo hành vi tương ứng |

Với Docker Compose, tùy loại workload mà bạn chọn:

- **Ứng dụng chạy dài hạn**: dùng healthcheck, giám sát và restart policy cho service, không đợi tất cả container dừng để tuyên bố thành công.
- **Job/test cần kết quả**: có thể chạy một service đặc thù và dùng cơ chế Compose trả mã thoát, chẳng hạn `docker compose up --exit-code-from test` theo cấu hình stack; tùy phiên bản Compose và cách dựng dependency cần kiểm tra hành vi dừng các service khác.
- **Chỉ cần chờ một container đã tạo riêng**: `docker wait` rõ ràng, phù hợp cho script đơn giản và quản lý trực tiếp bằng Docker CLI.

BuildKit phụ trách quá trình build image, còn `docker wait` theo dõi lần chạy container **sau khi image đã có**. Quy trình CI/CD thường phải kiểm tra cả hai giai đoạn: build thành công mới có artifact hợp lệ; job trong container chạy thành công mới có kết quả kiểm thử hoặc dữ liệu cần thiết.

## 9. Lỗi thường gặp và quy trình chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `docker wait` không có output ngay | Container vẫn đang chạy, treo hoặc bị pause | Kiểm tra `docker ps -a`, `docker inspect .State`, log và timeout job |
| `docker wait` báo `No such container` | Tên/ID sai hoặc container đã bị xóa, có thể bởi `--rm` | Dùng ID do `docker run -d` trả về; giữ container đến lúc thu thập xong |
| `docker wait` in `7` nhưng script báo thành công | Script chỉ kiểm tra exit status của Docker CLI | Gán `result=$(docker wait "$cid")`, sau đó kiểm tra `result` |
| Container có mã `0` nhưng dữ liệu đầu ra sai | Ứng dụng/script bỏ qua lỗi hoặc trả `0` dù nghiệp vụ thất bại | Kiểm tra cách xử lý exception, pipeline shell, validation của artifact |
| Container dừng với `137` | Có thể bị `SIGKILL`, OOM hoặc stop timeout | Kiểm tra `OOMKilled`, events, giám sát memory và lệnh thao tác trước đó |
| Container dừng với `143` | Thường liên quan `SIGTERM` trên Linux | Tìm lịch sử `docker stop`, policy, orchestration và signal handler |
| Healthcheck `unhealthy` nhưng `docker wait` không trả | Process chính vẫn chạy | Dùng health status/readiness để kiểm tra trạng thái phục vụ |
| Exit code nhìn qua `inspect` thay đổi khó hiểu | Đang xem container còn chạy hoặc có restart policy | Kiểm tra `Status`, `RestartCount`, sự kiện `die/start` |
| Job hoàn thành rồi nhưng log mất | Container đã bị tự xóa, logging driver/retention khác nhau | Thu log trước khi dọn, cấu hình thu thập tập trung |
| `docker wait` thất bại do daemon | CLI không thể kết nối Docker API/endpoint | Kiểm tra context, socket, quyền truy cập và trạng thái daemon |

Quy trình điều tra khi một job hoàn thành không như mong đợi:

1. **Xác định đúng container**: ghi lại ID lúc tạo, kiểm tra `docker ps -a`.
2. **Xác định trạng thái hiện tại**: kiểm tra `State.Status`, `State.ExitCode`, `State.OOMKilled`, `State.FinishedAt`.
3. **Đọc log** và kiểm tra xem tiến trình chính hoặc script wrapper có trả mã lỗi đúng hay không.
4. **So sánh với hành động vận hành**: có `docker stop`, `docker kill`, restart policy hoặc xóa container tự động không?
5. **Kiểm tra tài nguyên**: giới hạn bộ nhớ/CPU, metric cgroup, lỗi filesystem hoặc volume, tình trạng mạng nếu workload cần phụ thuộc bên ngoài.
6. **Tách kết quả ứng dụng khỏi kết quả Docker CLI**: lỗi gọi daemon không đồng nghĩa tiến trình trong container đã kết thúc bằng mã khác `0`.

Một câu lệnh kiểm tra tổng hợp sau khi container dừng:

```bash
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}}' \
  my-job
```

Với Docker context trỏ đến daemon ở máy khác, tất cả lệnh chờ/đọc log đều thao tác trên **daemon mà CLI thực sự kết nối**. Xác minh `docker context show` và quyền truy cập Docker socket/API khi kết quả không khớp mong đợi.

## 10. Bài tập tự kiểm tra

1. Một job chạy `exit 9`. `docker wait job` in `9`, nhưng `echo "$?"` sau đó in `0`. **Điều này có mâu thuẫn không?** Không. `9` là mã thoát của job; `0` là Docker CLI đã thu thập kết quả thành công.
2. Một container có healthcheck `unhealthy` nhưng tiến trình chính vẫn chạy. **`docker wait` có tự trả về không?** Không; lệnh chờ container dừng, không chờ thay đổi health status.
3. Một container trả mã `137`. **Có thể khẳng định bị OOM không?** Không; cần đối chiếu `OOMKilled`, events, host metrics và hoạt động `kill/stop`.
4. Script trong container chạy một bước quan trọng thất bại rồi `echo done` thành công và thoát `0`. **`docker wait` trả về gì?** Theo kết quả của tiến trình chính: `0`, nếu wrapper không truyền lỗi.
5. **Vì sao không nên dùng `docker run -d --rm` cho script chờ job rồi mới lấy log?** Container có thể bị xóa ngay sau khi dừng, dẫn tới race khi đọc kết quả/log.
6. **Cần lưu điều gì trong CI để báo đúng kết quả?** Lưu ID container, kiểm tra Docker CLI có lấy được kết quả hay không, đọc exit code từ stdout của `docker wait`, thu log/artefact và truyền mã thất bại lên pipeline.
7. **`docker exec job sh -c 'exit 5'` có khiến `docker wait job` trả `5` không?** Không mặc nhiên. `docker exec` có mã thoát riêng; `docker wait` theo dõi tiến trình chính của container.
8. **Đã build image thành công có chứng minh job chạy bằng image sẽ thành công không?** Không. Build và runtime là hai giai đoạn khác nhau; phải kiểm tra kết quả thực thi.

## Tài liệu tham khảo

- [Docker Docs – docker container wait](https://docs.docker.com/reference/cli/docker/container/wait/): cú pháp và hành vi chờ container dừng.
- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): kiểm tra trạng thái và metadata.
- [Docker Docs – Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn tạo/chạy container và quy ước mã thoát lệnh `docker run`.
- [Docker Docs – Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): chính sách restart.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): giới hạn tài nguyên, bộ nhớ và OOM.

**Mô hình ghi nhớ:** `docker run -d` tạo một container chạy nền; `docker wait` chờ nó dừng và **in mã thoát của tiến trình chính**; `docker inspect` cho phép xem trạng thái đã lưu; `docker logs`, healthcheck và metric giúp giải thích nguyên nhân, chất lượng của kết quả. Trong tự động hóa, hãy kiểm tra **cả lỗi của Docker CLI lẫn mã thoát của job**, giữ container đủ lâu để thu bằng chứng và có chính sách timeout, retry, dọn dẹp rõ ràng.
