# Quy trình chạy một tác vụ ngắn hạn và thu thập kết quả

Trong chương **Chạy container và quản lý vòng đời tiến trình**, bài học này hướng dẫn cách dùng container để thực hiện một công việc có điểm bắt đầu và kết thúc rõ ràng, chẳng hạn tạo báo cáo, chuyển đổi tệp, chạy migration, xử lý dữ liệu hoặc kiểm thử. Một tác vụ ngắn hạn thường chạy một lần hoặc theo lịch, thực hiện công việc rồi kết thúc. Người vận hành cần thiết kế cách nhận log, exit code và artifact đầu ra trước khi container được dọn dẹp.

Đây là năng lực thực hành trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**: người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành build, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Với tác vụ ngắn hạn, việc hiểu tiến trình chính, writable layer, volume và vòng đời container giúp bảo đảm kết quả được thu thập đầy đủ dù container đã kết thúc.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt container chạy dịch vụ lâu dài với container chạy một tác vụ có điểm kết thúc.
- Chọn cách chạy foreground hoặc detached tùy nhu cầu theo dõi và thu thập kết quả.
- Thu thập stdout, stderr, exit code và file artifact từ một tác vụ.
- Sử dụng --rm đúng thời điểm để tự dọn container mà không làm mất kết quả cần giữ.
- Dùng volume, bind mount hoặc docker cp để lấy file sinh ra bên trong container.
- Theo dõi tác vụ chạy nền bằng docker logs, docker wait và docker inspect.
- Thiết kế lệnh chạy có thể lặp lại, kiểm soát lỗi và tránh tạo tác dụng phụ trùng lặp.
- Dọn dẹp container và tài nguyên sau khi đã xác nhận kết quả.

## 1. Tác vụ ngắn hạn khác gì một service?

Một service thường chạy liên tục và chờ yêu cầu, ví dụ web server, API hoặc message broker. Container service thường ở trạng thái running trong thời gian dài. Ngược lại, một job hoặc batch task thực hiện một công việc hữu hạn rồi kết thúc.

Ví dụ tác vụ ngắn hạn:

- Sinh báo cáo CSV từ dữ liệu đầu vào.
- Chuyển đổi ảnh hoặc tài liệu theo lô.
- Chạy database migration trước khi phát hành phiên bản.
- Kiểm tra tính hợp lệ của cấu hình.
- Đồng bộ dữ liệu từ một nguồn sang nơi lưu trữ khác.
- Chạy bộ kiểm thử tích hợp hoặc smoke test.
- Dọn dữ liệu hết hạn theo lịch.

Với job, tiến trình chính của container thường đại diện cho toàn bộ công việc. Khi tiến trình đó kết thúc, container chuyển sang trạng thái exited. Exit code cho biết kết quả thực thi theo quy ước của chương trình: thường là 0 khi thành công và khác 0 khi có lỗi.

Một job hoàn thành không có nghĩa là mọi kết quả đã được lưu an toàn. Log có thể nằm trong stdout/stderr, còn artifact như báo cáo hoặc file đã chuyển đổi cần được ghi vào volume hoặc bind mount có thể truy cập sau khi container kết thúc.

## 2. Quy trình tổng thể để chạy và thu thập kết quả

Một quy trình vận hành đáng tin cậy có thể chia thành các bước:

1. Xác định image, phiên bản hoặc digest sẽ chạy.
2. Chuẩn bị input, cấu hình, secret và thư mục lưu output.
3. Chọn foreground nếu cần chờ kết quả trực tiếp; chọn detached nếu cần theo dõi job độc lập với terminal.
4. Khởi chạy container với tên, mount và giới hạn tài nguyên rõ ràng.
5. Thu thập stdout/stderr và exit code.
6. Lấy artifact từ volume, bind mount hoặc container filesystem.
7. Xác minh kết quả và ghi nhận trạng thái thành công/thất bại.
8. Xóa container và tài nguyên tạm sau khi đã thu thập đủ dữ liệu.

~~~mermaid
flowchart TD
    A[Chon image va tham so job] --> B[Chuan bi input va output mount]
    B --> C[Chay container]
    C --> D[Thu stdout va stderr]
    C --> E[Cho tien trinh ket thuc]
    E --> F[Lay exit code]
    D --> G[Thu thap artifact]
    F --> H{Exit code = 0?}
    G --> H
    H -->|Co| I[Xac minh va ghi nhan thanh cong]
    H -->|Khong| J[Thu log va phan loai loi]
    I --> K[Don dep container]
    J --> K
~~~

Thứ tự thu thập và dọn dẹp rất quan trọng. Nếu xóa container trước khi đọc log hoặc sao chép file đầu ra, dữ liệu chỉ nằm trong writable layer có thể không còn truy cập được.

## 3. Chuẩn bị image và input cho job

Job nên chạy từ một image đã được build và kiểm tra trước. Image cần chứa executable, thư viện và cấu hình mặc định cần thiết để thực hiện công việc. Nên tham chiếu image bằng tag có quy ước phiên bản hoặc digest nếu cần tái lập chính xác.

Ví dụ một image xử lý báo cáo có thể được chạy như sau:

~~~bash
docker run --rm report-worker:2.1 --date 2026-12-01 --format csv
~~~

Trong ví dụ, image có thể khai báo ENTRYPOINT là chương trình xử lý báo cáo; các đối số sau tên image được truyền cho chương trình. Nếu image không có ENTRYPOINT, cần chỉ rõ command cần chạy.

Input có thể được cung cấp theo một số cách:

- Environment variables cho tham số nhỏ, không nhạy cảm như môi trường chạy, định dạng output hoặc mã tác vụ.
- Bind mount để đọc tệp đầu vào từ một thư mục trên host.
- Named volume để chia sẻ dữ liệu đã lưu giữa các lần chạy hoặc giữa nhiều container.
- Cơ chế secret phù hợp để cấp credential; không nhúng mật khẩu vào image.
- Network để job truy cập API hoặc dịch vụ cần thiết.

Nên tách input, output và log theo thư mục hoặc tên file rõ ràng. Điều này giúp xác định file nào là đầu vào, file nào được tạo mới và file nào cần lưu sau khi job hoàn tất.

## 4. Chạy foreground để nhận kết quả trực tiếp

Với job ngắn, foreground thường là cách đơn giản nhất. Docker CLI chờ tiến trình chính và chuyển stdout/stderr của container về terminal.

~~~bash
docker run --name report-once --env REPORT_DATE=2026-12-01 report-worker:2.1 --date 2026-12-01 --format csv
~~~

Nếu tiến trình kết thúc, lệnh docker run kết thúc theo. Khi không dùng --rm, container thường được giữ ở trạng thái exited để kiểm tra log, exit code hoặc filesystem sau đó.

Để tự xóa container sau khi job kết thúc:

~~~bash
docker run --rm report-worker:2.1 --date 2026-12-01
~~~

--rm phù hợp khi:

- Tác vụ ngắn và kết quả cần thiết đã được ghi ra terminal hoặc nơi lưu trữ bên ngoài.
- Không cần kiểm tra container sau khi chạy.
- Không cần lấy thêm file từ writable layer sau khi container kết thúc.
- Muốn tránh tích tụ nhiều container exited sau các lần chạy lặp lại.

Không nên dùng --rm một cách máy móc. Nếu cần xem inspect, đọc log sau khi chạy hoặc sao chép file nằm trong filesystem container, hãy giữ container cho đến khi hoàn tất bước thu thập.

### Lưu stdout và stderr vào file trên host

Có thể chuyển output của lệnh Docker vào file trên máy host. Ví dụ với Bash:

~~~bash
mkdir -p out
if docker run --rm report-worker:2.1 --date 2026-12-01 >out/job.stdout.log 2>out/job.stderr.log; then
  task_exit_code=0
else
  task_exit_code=$?
fi
printf 'exit_code=%s\n' "$task_exit_code"
cat out/job.stdout.log
cat out/job.stderr.log
exit "$task_exit_code"
~~~

Cách này giữ stdout và stderr tách riêng. Shell lưu exit code ngay sau lệnh docker run để tránh bị ghi đè bởi lệnh đọc log tiếp theo. Script có thể trả lại cùng exit code để CI/CD nhận biết job thất bại.

Nếu muốn gộp hai luồng vào một file trong Bash:

~~~bash
docker run --rm report-worker:2.1 --date 2026-12-01 >out/job.log 2>&1
task_exit_code=$?
printf 'exit_code=%s\n' "$task_exit_code"
~~~

Khi dùng pipeline như docker run ... | tee job.log, cần chú ý exit code mặc định của pipeline có thể là exit code của lệnh cuối cùng. Với Bash, bật pipefail hoặc dùng PIPESTATUS để giữ đúng trạng thái của lệnh Docker.

Trên PowerShell, có thể lưu riêng hai luồng và lấy mã thoát của chương trình native ngay sau khi gọi:

~~~powershell
New-Item -ItemType Directory -Force .\out | Out-Null
docker run --rm report-worker:2.1 --date 2026-12-01 1> .\out\job.stdout.log 2> .\out\job.stderr.log
$taskExitCode = $LASTEXITCODE
Get-Content .\out\job.stdout.log
Get-Content .\out\job.stderr.log
"exit_code=$taskExitCode"
~~~

Cách chuyển hướng cụ thể phụ thuộc shell. Điểm quan trọng là phải lưu exit code trước khi chạy lệnh khác.

## 5. Thu thập file artifact bằng bind mount

stdout/stderr phù hợp cho log và thông báo, nhưng không phải cách tốt để truyền một file báo cáo lớn hoặc kết quả nhị phân. Với artifact, nên mount một thư mục output từ host vào container.

Tạo thư mục output trước khi chạy:

~~~bash
mkdir -p ./out
~~~

Chạy job với bind mount:

~~~bash
docker run --rm --name report-job --mount type=bind,source="$PWD/out",target=/out report-worker:2.1 --date 2026-12-01 --output /out/report.csv
~~~

Ứng dụng ghi file vào /out/report.csv bên trong container. Vì /out được mount từ thư mục out trên host, file xuất hiện trên host sau khi job hoàn thành. Container có thể được xóa bằng --rm mà artifact vẫn còn.

Cần lưu ý:

- Thư mục nguồn trên host phải tồn tại và có quyền truy cập phù hợp.
- UID/GID của tiến trình trong container phải có quyền ghi vào thư mục mount.
- Bind mount được thực hiện trên host chạy Docker daemon. Nếu daemon ở xa, đường dẫn nguồn được diễn giải trên máy chủ đó, không tự động là thư mục trên máy đang mở terminal.
- Chỉ mount thư mục cần thiết; tránh mount toàn bộ filesystem host.
- Nếu output đã tồn tại, cần xác định job sẽ ghi đè, nối thêm hay tạo tên file mới.

Một cách đặt tên artifact là đưa mã job hoặc timestamp vào tên file để tránh các lần chạy ghi đè kết quả của nhau.

## 6. Dùng named volume khi output cần tồn tại độc lập

Named volume phù hợp khi nhiều container hoặc nhiều lần chạy cần truy cập dữ liệu qua vòng đời riêng. Tạo volume:

~~~bash
docker volume create job-results
~~~

Chạy job và ghi output vào volume:

~~~bash
docker run --rm --name report-job --mount type=volume,source=job-results,target=/out report-worker:2.1 --date 2026-12-01 --output /out/report.csv
~~~

Volume tồn tại sau khi container được xóa, miễn là không xóa volume. Có thể dùng một container hỗ trợ để sao chép dữ liệu từ volume ra host:

~~~bash
mkdir -p ./out
docker run --rm --mount type=volume,source=job-results,target=/data,readonly --mount type=bind,source="$PWD/out",target=/export alpine:3.20 sh -c 'cp -a /data/. /export/'
~~~

Sau khi xác minh file đã được sao chép, có thể xóa volume nếu dữ liệu không cần giữ:

~~~bash
docker volume rm job-results
~~~

Không xóa volume nếu đó là nơi lưu dữ liệu lâu dài hoặc còn container khác đang sử dụng. Việc dọn volume cần tuân theo chính sách lưu giữ và backup của hệ thống.

## 7. Giữ container để kiểm tra kết quả sau khi chạy

Khi cần kiểm tra trạng thái, exit code, log hoặc file nằm trong writable layer, không dùng --rm. Ví dụ:

~~~bash
docker run --name report-debug report-worker:2.1 --date 2026-12-01 --output /tmp/report.csv
~~~

Sau khi lệnh kết thúc, xem trạng thái:

~~~bash
docker ps -a --filter name=report-debug
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' report-debug
~~~

Xem log:

~~~bash
docker logs report-debug
docker logs --timestamps --tail 200 report-debug
~~~

Sao chép file từ container đã dừng:

~~~bash
mkdir -p ./out
docker cp report-debug:/tmp/report.csv ./out/report.csv
~~~

docker cp có thể lấy file từ container đang chạy hoặc đã dừng. Sau khi thu thập log và artifact, xóa container:

~~~bash
docker rm report-debug
~~~

Nếu output đã được ghi vào volume hoặc bind mount, không cần docker cp cho dữ liệu đó. Tuy nhiên, vẫn cần kiểm tra file có tồn tại, kích thước hợp lý và nội dung có thể đọc được.

## 8. Chạy detached khi cần theo dõi job độc lập với terminal

Detached phù hợp khi job chạy lâu hơn một phiên terminal, hoặc khi muốn khởi động rồi theo dõi bằng các lệnh riêng.

~~~bash
docker run -d --name nightly-report --label job.type=report --label job.date=2026-12-01 --mount type=bind,source="$PWD/out",target=/out report-worker:2.1 --date 2026-12-01 --output /out/report.csv
~~~

Lệnh trả về container ID. Theo dõi log trực tiếp:

~~~bash
docker logs -f nightly-report
~~~

Có thể chờ tiến trình kết thúc bằng:

~~~bash
docker wait nightly-report
~~~

docker wait chờ container dừng và in exit code của tiến trình chính. Sau đó có thể kiểm tra chi tiết:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.FinishedAt}}' nightly-report
~~~

Nếu cần log sau khi job kết thúc, dùng docker logs trước khi xóa container. Nếu cần file trong writable layer, dùng docker cp trước khi xóa. Khi đã thu thập đủ:

~~~bash
docker rm nightly-report
~~~

### Vì sao không nên kết hợp --rm khi cần inspect sau job detached?

Với docker run -d --rm, Docker tự xóa container khi tiến trình kết thúc. Điều này thuận tiện cho job không cần hậu kiểm, nhưng container có thể biến mất trước khi người vận hành chạy docker logs, docker inspect, docker wait hoặc docker cp. Nếu cần thu thập hậu kiểm, hãy giữ container, chờ kết thúc, lấy exit code/log/artifact rồi mới xóa.

Nếu muốn tự dọn container, hãy đảm bảo output đã được ghi ra bind mount hoặc volume, đồng thời thu thập stdout/stderr ngay trong phiên chạy. Với job detached, cách dễ kiểm soát hơn thường là không dùng --rm cho đến khi bước thu thập hoàn tất.

## 9. Dùng docker create khi cần chuẩn bị job trước khi chạy

docker create tạo container ở trạng thái created mà chưa chạy tiến trình. Cách này hữu ích khi cần kiểm tra cấu hình hoặc chuẩn bị một batch job trước thời điểm thực thi.

~~~bash
docker create --name import-job --env IMPORT_MODE=incremental --mount type=bind,source="$PWD/input",target=/input,readonly --mount type=bind,source="$PWD/out",target=/out --memory=1g --cpus=1.5 importer:1.4 --source /input/data.csv --output /out/result.json
~~~

Kiểm tra cấu hình đã lưu:

~~~bash
docker inspect import-job
~~~

Khởi động và gắn CLI vào luồng output:

~~~bash
docker start -a import-job
~~~

Sau khi tiến trình kết thúc, kiểm tra exit code, log và artifact. Nếu cần quan sát độc lập, có thể gọi docker start không kèm -a rồi dùng docker logs và docker wait.

docker create phù hợp khi cần tách rõ thời điểm chuẩn bị và thời điểm chạy. Nếu không có yêu cầu này, docker run thường đơn giản hơn.

## 10. Thu thập exit code đúng cách

Exit code là một phần quan trọng của kết quả job. Nó cho biết tiến trình chính báo thành công hay thất bại theo quy ước của chương trình.

Các cách lấy exit code:

| Cách chạy | Cách lấy kết quả |
|---|---|
| docker run foreground | Exit code của lệnh docker run phản ánh trạng thái tiến trình container nếu Docker thực hiện được yêu cầu |
| docker run -d | Lệnh ban đầu trả container ID; cần chờ bằng docker wait hoặc kiểm tra inspect sau khi hoàn tất |
| docker create rồi docker start -a | CLI gắn vào tiến trình; kiểm tra trạng thái sau khi start kết thúc |
| docker create rồi docker start | Dùng docker wait để chờ và lấy exit code |
| Container được giữ lại sau khi dừng | docker inspect đọc .State.ExitCode |

Ví dụ với foreground:

~~~bash
docker run --rm report-worker:2.1 --date 2026-12-01
task_exit_code=$?
if [ "$task_exit_code" -eq 0 ]; then
  echo "Job completed"
else
  echo "Job failed with exit code $task_exit_code"
fi
~~~

Ví dụ với detached:

~~~bash
docker run -d --name batch-001 report-worker:2.1 --date 2026-12-01
task_exit_code=$(docker wait batch-001)
echo "Job exit code: $task_exit_code"
docker inspect --format '{{.State.ExitCode}}' batch-001
~~~

docker wait in exit code ra stdout; script cần lưu giá trị đó để đưa vào báo cáo hoặc điều kiện xử lý tiếp theo. Nếu daemon không thể tạo hoặc truy cập container, lệnh Docker có thể thất bại trước khi tiến trình trong container chạy. Khi phân loại lỗi, cần phân biệt lỗi ở Docker CLI/daemon với exit code do ứng dụng trả về.

## 11. Phân biệt log và artifact

Log mô tả quá trình thực thi; artifact là dữ liệu đầu ra mà tác vụ tạo ra. Hai loại này có cách thu thập khác nhau.

| Loại kết quả | Ví dụ | Cách thu thập |
|---|---|---|
| stdout | Thông báo tiến độ, số bản ghi đã xử lý | Terminal, redirect, docker logs |
| stderr | Cảnh báo, thông báo lỗi | Redirect riêng, docker logs |
| Exit code | 0 hoặc mã lỗi của chương trình | Exit status của docker run, docker wait, docker inspect |
| File artifact | CSV, JSON, ảnh, gói build | Bind mount, named volume hoặc docker cp |
| Metadata thực thi | Image, command, thời điểm kết thúc, trạng thái | docker inspect |
| Metric tài nguyên | CPU, memory, I/O trong lúc chạy | docker stats hoặc hệ thống giám sát |

Không nên ghi toàn bộ dữ liệu lớn vào stdout chỉ để lấy kết quả. Với file CSV, JSON hoặc binary, hãy ghi vào mount được thiết kế cho output. Log nên chứa thông tin đủ để chẩn đoán như mã job, thời điểm, số lượng bản ghi và lỗi, nhưng tránh ghi secret hoặc dữ liệu cá nhân không cần thiết.

## 12. Kiểm tra tính đầy đủ của kết quả

Exit code 0 là tín hiệu tốt nhưng không tự chứng minh artifact hợp lệ. Sau khi job kết thúc, nên kiểm tra:

- File output có tồn tại ở vị trí mong đợi không?
- Kích thước file có lớn hơn 0 khi yêu cầu có dữ liệu không?
- Định dạng file có thể đọc hoặc parse được không?
- Số lượng bản ghi hoặc checksum có khớp với tiêu chí không?
- Log có cảnh báo hoặc lỗi nghiệp vụ dù tiến trình trả exit code 0 không?
- Output có được ghi vào volume hoặc thư mục host đúng môi trường không?
- Có file tạm hoặc dữ liệu nhạy cảm cần xóa theo chính sách không?

Ví dụ kiểm tra nhanh trên Linux:

~~~bash
test -s ./out/report.csv || { echo "Missing or empty report"; exit 1; }
wc -l ./out/report.csv
sha256sum ./out/report.csv
~~~

Với kết quả JSON, có thể dùng công cụ kiểm tra JSON phù hợp trong pipeline. Với file lớn, nên kiểm tra schema, checksum hoặc số lượng record thay vì in toàn bộ nội dung ra log.

## 13. Thiết kế job có thể chạy lại an toàn

Job có thể bị chạy lại do người vận hành retry, pipeline timeout, máy chủ khởi động lại hoặc hệ thống điều phối gửi yêu cầu nhiều lần. Vì vậy, cần cân nhắc tính idempotent: chạy cùng một tác vụ nhiều lần không tạo ra tác dụng phụ ngoài dự kiến.

Một số nguyên tắc:

1. Gắn mã định danh cho mỗi lần chạy, ví dụ JOB_ID hoặc execution ID.
2. Dùng tên container và thư mục output có quy tắc, tránh ghi đè kết quả của job khác.
3. Xác định rõ hành vi khi output đã tồn tại: ghi đè, tạo phiên bản mới hay dừng với lỗi.
4. Với thao tác cập nhật dữ liệu, dùng transaction, checkpoint hoặc khóa phù hợp.
5. Phân biệt retry do lỗi tạm thời với retry do dữ liệu đầu vào sai.
6. Giới hạn số lần retry và có khoảng chờ phù hợp; không lặp vô hạn một job lỗi.
7. Ghi nhận image digest, tham số, input version và exit code để có thể truy vết.

Docker restart policy thường phục vụ container service dài hạn. Với job một lần, không nên bật restart policy một cách mặc định nếu chưa xác định cách tránh xử lý trùng dữ liệu. Logic retry thường nên nằm ở scheduler, pipeline hoặc hệ thống quản lý job để có thể ghi nhận từng lần thử.

## 14. Giới hạn tài nguyên và thời gian chạy

Job ngắn hạn vẫn có thể tiêu thụ nhiều CPU, memory, process hoặc I/O. Nên đặt giới hạn phù hợp để tránh một tác vụ ảnh hưởng đến host và workload khác.

Ví dụ:

~~~bash
docker run --rm --name compress-job --memory=1g --cpus=2 --pids-limit=128 --network=none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m compressor:1.0 --input /data/input.tar --output /out/output.tar
~~~

Đây là ví dụ cấu hình minh họa; nếu job cần truy cập dữ liệu, phải mount input/output đúng cách. --network=none phù hợp khi job không cần mạng; không dùng nếu chương trình phải tải dữ liệu hoặc gọi API.

Giới hạn thời gian chạy thường được quản lý bởi shell, CI runner, scheduler hoặc nền tảng orchestration. Tùy chọn --stop-timeout quy định thời gian chờ graceful shutdown sau khi gửi signal dừng, không phải deadline tự động cho toàn bộ job. Nếu cần deadline, hãy dùng cơ chế timeout của môi trường điều phối và bảo đảm ứng dụng xử lý signal, ghi checkpoint hoặc kết thúc an toàn.

## 15. Bảo mật input, secret và output

Job thường xử lý dữ liệu thật hoặc credential truy cập hệ thống. Cần bảo vệ cả lúc truyền vào, trong lúc chạy và khi lưu kết quả:

- Không bake mật khẩu, token hoặc private key vào image.
- Tránh truyền secret trực tiếp trong command line nếu có thể bị ghi vào shell history hoặc log.
- Cấp quyền đọc secret ở mức tối thiểu và chỉ trong thời gian job cần.
- Mount input ở chế độ read-only nếu job không cần sửa nguồn.
- Chỉ mount thư mục output cần thiết; không mount toàn bộ host filesystem.
- Chạy dưới user không đặc quyền khi ứng dụng hỗ trợ.
- Giới hạn network và quyền truy cập dịch vụ đích.
- Đặt retention cho log và artifact; xóa dữ liệu tạm nhạy cảm sau khi hoàn tất.
- Dùng image đáng tin cậy và pin phiên bản/digest để bảo đảm job chạy đúng mã đã được kiểm tra.

Ví dụ mount input chỉ đọc và output có thể ghi:

~~~bash
docker run --rm --mount type=bind,source="$PWD/input",target=/input,readonly --mount type=bind,source="$PWD/out",target=/out --user 10001:10001 report-worker:2.1 --input /input/source.csv --output /out/report.csv
~~~

Quyền file trên host cần tương thích với UID/GID trong container. Nếu container không ghi được output, hãy kiểm tra ownership và permission của thư mục mount thay vì chạy container bằng root ngay lập tức.

## 16. Dọn dẹp sau khi thu thập kết quả

Dọn dẹp là bước cuối của vòng đời job, cần thực hiện sau khi đã lưu exit code, log và artifact cần giữ.

Với container được giữ lại:

~~~bash
docker rm batch-001
~~~

Với container đang chạy nhưng cần dừng:

~~~bash
docker stop --time 30 batch-001
docker rm batch-001
~~~

Nếu container có volume riêng, chỉ xóa volume khi chắc chắn dữ liệu không còn cần thiết:

~~~bash
docker volume inspect job-results
docker volume rm job-results
~~~

Tránh dùng docker system prune hoặc xóa hàng loạt tài nguyên như một bước dọn dẹp mặc định sau mỗi job. Các lệnh dọn dẹp rộng có thể xóa image cache, network hoặc tài nguyên không thuộc job hiện tại. Nên dọn đúng container, volume và thư mục tạm do job tạo ra.

## 17. Ví dụ quy trình hoàn chỉnh

Giả sử cần chạy một tác vụ tạo báo cáo CSV. Image đã có entrypoint phù hợp và ghi file vào đường dẫn được truyền qua tham số. Thư mục output trên host cần tồn tại trước khi chạy.

~~~bash
mkdir -p ./out
job_name="report-20261201"
if docker run --name "$job_name" --mount type=bind,source="$PWD/out",target=/out --memory=512m --cpus=1 report-worker:2.1 --date 2026-12-01 --output /out/report.csv >"./out/$job_name.stdout.log" 2>"./out/$job_name.stderr.log"; then
  task_exit_code=0
else
  task_exit_code=$?
fi
printf 'job=%s exit_code=%s\n' "$job_name" "$task_exit_code"
if [ -s ./out/report.csv ]; then
  sha256sum ./out/report.csv
else
  echo "Report file is missing or empty"
  task_exit_code=1
fi
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$job_name"
docker rm "$job_name"
exit "$task_exit_code"
~~~

Trong quy trình này:

- Container được giữ lại vì không dùng --rm, để script có thể inspect sau khi tiến trình kết thúc.
- stdout và stderr được lưu riêng trên host.
- File CSV được ghi vào bind mount nên tồn tại độc lập với writable layer.
- Exit code được lưu ngay sau docker run và được dùng làm trạng thái job.
- File được kiểm tra tồn tại và có nội dung trước khi đánh dấu thành công.
- Container được xóa sau khi đã thu thập kết quả.

Trong hệ thống sản xuất, nên bổ sung kiểm tra schema hoặc số lượng record, mã job duy nhất, quản lý secret, retry policy và lưu metadata thực thi vào hệ thống theo dõi job.

## 18. Những lỗi thường gặp khi chạy tác vụ ngắn hạn

### Container bị xóa trước khi lấy log hoặc file

Nguyên nhân thường là dùng --rm trong khi vẫn cần hậu kiểm, hoặc xóa container ngay sau khi start. Hãy thu thập log và artifact trước khi xóa; nếu dùng --rm, chuyển output ra mount và thu log trong lúc chạy.

### Job trả exit code 0 nhưng không có file output

Ứng dụng có thể ghi sai đường dẫn, không có dữ liệu đầu vào hoặc coi một lỗi nghiệp vụ là thành công. Kiểm tra tham số, mount, log và nội dung artifact; không chỉ dựa vào exit code.

### File output tồn tại nhưng rỗng hoặc không hợp lệ

Kiểm tra tiến trình có bị ngắt giữa chừng, có ghi file tạm rồi rename hay không, và có đủ dung lượng/quyền ghi hay không. Chỉ công bố artifact sau khi xác minh định dạng và nội dung.

### Không lấy được exit code của job detached

Lệnh docker run -d chỉ trả container ID. Dùng docker wait hoặc inspect sau khi container kết thúc; lưu kết quả trước khi xóa container.

### Job bị chạy lặp và tạo dữ liệu trùng

Thiết kế idempotency key, mã job, transaction hoặc cơ chế deduplication. Không mặc định rằng Docker sẽ chỉ chạy một lần.

### Container kết thúc ngay dù chương trình cần chạy lâu hơn

Container chỉ sống theo tiến trình chính. Kiểm tra command, ENTRYPOINT, CMD và việc ứng dụng có tự daemonize hay không. Job nên chạy tiến trình foreground để runtime theo dõi đúng vòng đời.

### Container không ghi được output

Kiểm tra đường dẫn mount, quyền UID/GID, mount read-only và filesystem host. Cấp đúng quyền thư mục output thay vì mở rộng quyền toàn container.

## 19. Chọn cách chạy và thu thập kết quả

| Nhu cầu | Cách làm phù hợp |
|---|---|
| Job ngắn, chỉ cần log và exit code ngay trong terminal | docker run foreground |
| Job ngắn, không cần inspect sau khi hoàn tất | docker run --rm foreground |
| Cần giữ container để kiểm tra trạng thái hoặc log | Chạy không có --rm, thu thập rồi docker rm |
| Job chạy nền và cần chờ hoàn tất | docker run -d, docker wait, inspect |
| Cần file output tồn tại sau khi xóa container | Bind mount hoặc named volume |
| Cần lấy file tạm nằm trong writable layer | Giữ container, docker cp, sau đó xóa |
| Cần chuẩn bị cấu hình trước thời điểm chạy | docker create rồi docker start |
| Job cần chạy lại an toàn | Mã job duy nhất, output riêng và xử lý idempotent |

Không có một lệnh duy nhất phù hợp cho mọi tác vụ. Hãy chọn cách chạy dựa trên thời gian thực thi, cách nhận output, yêu cầu hậu kiểm và vòng đời dữ liệu.

## Tự kiểm tra

1. Vì sao job ngắn hạn thường phù hợp với foreground và tiến trình chính chạy đến khi hoàn tất?
2. docker run --rm có lợi ích gì và trong trường hợp nào có thể làm mất khả năng hậu kiểm?
3. stdout/stderr, exit code và file artifact khác nhau như thế nào?
4. Vì sao nên dùng bind mount hoặc named volume cho file kết quả cần giữ sau khi container bị xóa?
5. Với job detached, docker wait và docker logs cung cấp những thông tin nào?
6. Vì sao không nên kết hợp --rm khi cần inspect hoặc docker cp sau khi job kết thúc?
7. Idempotency giúp tránh rủi ro nào khi scheduler hoặc pipeline retry một job?
8. --stop-timeout khác deadline của tác vụ như thế nào?
9. Hãy thiết kế quy trình chạy một job chuyển đổi file: nhận input read-only, ghi output ra host, lưu log riêng, kiểm tra exit code và dọn container.

Khi có thể thu thập riêng log, exit code và artifact, xác minh kết quả trước khi dọn dẹp, người học đã xây dựng được quy trình chạy tác vụ ngắn hạn có thể theo dõi, lặp lại và vận hành an toàn bằng container.
