# Chia sẻ volume giữa nhiều container và giới hạn ghi đồng thời

Một ứng dụng có thể được tách thành nhiều container: container nhận request, worker xử lý nền, tiến trình nhập dữ liệu và tiến trình đọc báo cáo. Đôi khi các container cần cùng truy cập một tập file. Docker volume cho phép gắn cùng một vùng lưu trữ vào nhiều container, nhưng việc cùng nhìn thấy file không tự bảo đảm các thao tác ghi an toàn. Nếu nhiều tiến trình cập nhật cùng một file hoặc cùng một bản ghi mà không phối hợp, dữ liệu có thể bị ghi đè, mất cập nhật hoặc ở trạng thái không nhất quán.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu writable layer, named volume, bind mount và tmpfs. Bài học này tập trung vào cách chia sẻ named volume giữa các container, phân biệt quyền đọc/ghi của từng mount và lựa chọn cơ chế kiểm soát truy cập đồng thời phù hợp với loại dữ liệu.

## 1. Một volume có thể được nhiều container cùng sử dụng

Named volume là vùng lưu trữ được Docker quản lý độc lập với vòng đời của một container. Nhiều container trên cùng Docker Engine có thể mount cùng named volume vào các đường dẫn khác nhau:

~~~text
                 Docker Engine
             ┌───────────────────┐
             │  named volume     │
             │  shared-data      │
             └─────────┬─────────┘
                       │
             ┌─────────┴─────────┐
             │                   │
       ┌─────▼─────┐       ┌─────▼─────┐
       │ Container │       │ Container │
       │ writer    │       │ reader    │
       │ /data RW  │       │ /data RO  │
       └───────────┘       └───────────┘
~~~

Ví dụ tạo volume:

~~~bash
docker volume create shared-data
~~~

Gắn volume vào container thứ nhất ở chế độ đọc/ghi:

~~~bash
docker run -d --name producer \
  --mount type=volume,source=shared-data,target=/data \
  alpine sh -c 'i=0; while [ "$i" -lt 10 ]; do date -Iseconds >> /data/events.log; i=$((i+1)); sleep 2; done'
~~~

Container thứ hai gắn cùng volume ở chế độ chỉ đọc:

~~~bash
docker run --rm --name report-reader \
  --mount type=volume,source=shared-data,target=/data,readonly \
  alpine sh -c 'while [ ! -s /data/events.log ]; do sleep 1; done; cat /data/events.log'
~~~

Reader nhìn thấy file do producer tạo trong cùng volume. Hai container không cần chia sẻ writable layer; dữ liệu được chia sẻ thông qua mount của volume.

Có thể mount cùng volume vào một đường dẫn khác trong container. Ví dụ một ứng dụng đọc ở /var/lib/app, còn công cụ báo cáo đọc ở /reports. Đường dẫn trong container là lựa chọn của từng workload; vùng dữ liệu nguồn vẫn là cùng một volume.

## 2. Phạm vi chia sẻ phụ thuộc volume driver

Khả năng chia sẻ không giống nhau với mọi loại volume:

| Loại lưu trữ | Phạm vi thường gặp | Nhiều container truy cập |
|---|---|---|
| Named volume với local driver | Docker Engine/host nơi volume được tạo | Có thể mount vào nhiều container trên cùng Engine |
| Bind mount | Đường dẫn trên host | Có thể mount cùng đường dẫn vào nhiều container trên host |
| Volume dùng NFS hoặc storage plugin | Phụ thuộc server và driver | Có thể chia sẻ giữa nhiều host nếu backend hỗ trợ |
| tmpfs mount | Mount bộ nhớ tạm gắn cho container | Riêng theo mount/container, không phải named volume dùng chung hoặc dữ liệu bền vững |

Named volume dùng local driver thông thường chỉ tồn tại trên host của Docker Engine. Nếu hai container chạy trên hai host khác nhau, tạo volume cùng tên trên mỗi host không có nghĩa chúng cùng nhìn thấy một vùng dữ liệu. Muốn chia sẻ qua nhiều node, cần storage backend hoặc volume driver hỗ trợ truy cập chung, đồng thời xác nhận backend có semantics về locking, cache và consistency đáp ứng ứng dụng.

Trong môi trường Docker Swarm hoặc hệ thống điều phối, volume local có thể được tạo riêng trên từng node. Khi task được chuyển sang node khác, dữ liệu ở volume local cũ không tự di chuyển theo. Cần dùng storage có khả năng attach/mount ở node đích hoặc thiết kế ứng dụng sao cho dữ liệu được lưu ở dịch vụ bên ngoài.

## 3. Quyền đọc/ghi được đặt trên từng mount

Volume thường được mount ở chế độ đọc/ghi nếu không chỉ định khác. Có thể giới hạn một container chỉ đọc:

~~~bash
docker run --rm \
  --mount type=volume,source=shared-data,target=/data,readonly \
  alpine cat /data/events.log
~~~

Với cú pháp ngắn:

~~~bash
docker run --rm -v shared-data:/data:ro alpine ls -la /data
~~~

Trong Docker Compose, có thể dùng long syntax:

~~~yaml
services:
  report-reader:
    image: alpine
    command: ["sh", "-c", "cat /data/events.log"]
    volumes:
      - type: volume
        source: shared-data
        target: /data
        read_only: true

volumes:
  shared-data:
~~~

Chế độ read-only áp dụng cho mount của container đó. Nó không biến volume thành read-only toàn cục. Một container khác vẫn có thể mount cùng volume ở chế độ read/write và thay đổi dữ liệu; reader có thể nhìn thấy nội dung mới theo semantics của filesystem/backend.

Điều này hữu ích khi phân chia vai trò:

- Writer hoặc service quản lý dữ liệu được cấp quyền ghi.
- API hoặc job chỉ đọc được mount read-only.
- Container phục vụ báo cáo không thể vô tình sửa file nguồn.

Read-only mount giảm nguy cơ ghi ngoài ý muốn, nhưng không kiểm soát xung đột giữa các writer. Nếu hai container cùng mount RW, ứng dụng vẫn phải phối hợp thao tác ghi.

## 4. Kiểm tra mount thực tế của từng container

Dùng inspect để xác nhận container nào đang dùng volume nào và quyền mount:

~~~bash
docker inspect producer
docker inspect report-reader
~~~

Lấy riêng thông tin mount:

~~~bash
docker inspect --format '{{json .Mounts}}' producer
docker inspect --format '{{json .Mounts}}' report-reader
~~~

Trong kết quả, chú ý:

- Type: loại mount, chẳng hạn volume hoặc bind.
- Name: tên volume.
- Source: đường dẫn lưu trữ phía host/backend.
- Destination: đường dẫn mount trong container.
- RW: mount có cho phép ghi hay không.

Kiểm tra metadata volume:

~~~bash
docker volume inspect shared-data
~~~

Thông tin driver và mountpoint giúp xác nhận volume thuộc driver nào và được quản lý ở đâu. Với volume plugin hoặc remote storage, đường dẫn hiển thị có thể không phải thư mục dữ liệu trực tiếp mà ứng dụng nên thao tác trên host.

## 5. Vì sao nhiều writer có thể làm hỏng dữ liệu logic?

Filesystem cung cấp các thao tác đọc/ghi file, nhưng không tự hiểu ý nghĩa nghiệp vụ của dữ liệu. Hai container có thể cùng nhìn thấy một file và cùng ghi mà không biết thao tác của nhau.

Ví dụ một file chứa bộ đếm:

~~~text
counter.txt = 10
~~~

Hai writer cùng thực hiện logic đọc rồi tăng một đơn vị:

~~~text
Writer A: đọc 10
Writer B: đọc 10
Writer A: ghi 11
Writer B: ghi 11
~~~

Kết quả cuối cùng là 11, trong khi hai lần tăng đã xảy ra và kết quả đúng phải là 12. Đây là lost update, một dạng race condition.

Các rủi ro phổ biến:

- **Lost update:** writer sau ghi đè thay đổi của writer trước.
- **Partial write:** reader đọc file khi writer đang ghi dở và nhận nội dung chưa hoàn chỉnh.
- **Interleaved output:** nhiều tiến trình cùng append khiến bản ghi dài hoặc nhiều thao tác ghi bị xen kẽ.
- **Duplicate work:** hai worker cùng xử lý một file hoặc một công việc vì không có cơ chế claim/lock.
- **Inconsistent pair:** hai file liên quan được cập nhật ở hai thời điểm khác nhau, khiến reader thấy một tổ hợp dữ liệu không tương thích.
- **Stale read:** cache hoặc semantics của remote filesystem khiến một client chưa quan sát ngay thay đổi của client khác.

Việc cả hai container đều mount được volume chỉ chứng minh chúng có đường truy cập tới vùng lưu trữ. Nó không cung cấp transaction hoặc khóa nghiệp vụ tự động.

## 6. Chọn mô hình truy cập trước khi cho nhiều container ghi

Trước khi triển khai, hãy quyết định workload thuộc mô hình nào:

| Mô hình | Cách tổ chức | Khi phù hợp |
|---|---|---|
| Một writer, nhiều reader | Một service duy nhất cập nhật dữ liệu; các container còn lại mount RO | Dữ liệu file có một đầu mối cập nhật |
| Nhiều writer, file riêng | Mỗi worker ghi file hoặc thư mục riêng | Công việc độc lập, có thể tổng hợp sau |
| Nhiều writer, có khóa | Các writer dùng chung giao thức lock | Cần cập nhật cùng tài nguyên file và backend hỗ trợ lock |
| Hàng đợi và worker | Writer đưa công việc vào queue; worker nhận quyền xử lý theo cơ chế queue | Tác vụ nền có thể phân phối và retry |
| Database giao dịch | Các container truy cập cùng database qua transaction | Dữ liệu có cấu trúc, cần tính nhất quán và nhiều thao tác cập nhật |
| Storage phân tán có coordination | Backend cung cấp consistency/locking theo hợp đồng | Nhiều host cần truy cập cùng dữ liệu |

Đừng mặc định rằng tăng số lượng container đồng nghĩa phải tăng số writer. Một kiến trúc single-writer có thể đơn giản và an toàn hơn: nhiều reader phục vụ tải đọc, còn một service chịu trách nhiệm cập nhật.

## 7. Giới hạn ghi bằng quyền mount và phân vai

Một cách đơn giản để hạn chế ghi đồng thời là chỉ cấp quyền ghi cho một container hoặc một service. Ví dụ producer ghi vào volume, consumer chỉ đọc:

~~~yaml
services:
  producer:
    image: alpine
    command: ["sh", "-c", "while true; do date -Iseconds >> /data/events.log; sleep 5; done"]
    volumes:
      - shared-data:/data

  consumer:
    image: alpine
    command: ["sh", "-c", "while [ ! -f /data/events.log ]; do sleep 1; done; tail -f /data/events.log"]
    volumes:
      - type: volume
        source: shared-data
        target: /data
        read_only: true

volumes:
  shared-data:
~~~

Producer là writer duy nhất; consumer đọc log. Cấu hình này giảm nguy cơ consumer sửa nhầm file. Nó không ngăn một container producer thứ hai được triển khai ngoài Compose cùng mount RW, nên cần quản lý số replica và quyền triển khai ở cấp hệ thống.

Nếu có nhiều instance của cùng service writer, hãy kiểm soát số replica hoặc chuyển sang một cơ chế điều phối ghi. Không dùng read-only mount như một khóa toàn cục.

## 8. File locking: khóa khi cập nhật vùng dữ liệu dùng chung

Nếu nhiều tiến trình cần cập nhật cùng một file, có thể dùng file lock trên hệ điều hành. Trên Linux, các cơ chế thường gặp gồm flock và fcntl record locks. Đây thường là advisory lock: tiến trình chỉ được bảo vệ nếu các writer cùng tuân thủ giao thức khóa.

Một ví dụ Python dùng flock:

~~~python
from pathlib import Path
import fcntl
import os

data_dir = Path("/data")
counter_file = data_dir / "counter.txt"
lock_file = data_dir / "counter.lock"
data_dir.mkdir(parents=True, exist_ok=True)

with lock_file.open("a+") as lock:
    for _ in range(100):
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            try:
                current = int(counter_file.read_text())
            except FileNotFoundError:
                current = 0

            temporary = data_dir / f".counter-{os.getpid()}.tmp"
            with temporary.open("w") as output:
                output.write(f"{current + 1}\n")
                output.flush()
                os.fsync(output.fileno())

            os.replace(temporary, counter_file)
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
~~~

Mọi writer phải khóa cùng file /data/counter.lock trước khi đọc và cập nhật counter. Khi một tiến trình giữ exclusive lock, writer khác tuân thủ cùng giao thức phải chờ đến khi khóa được nhả. Việc ghi file tạm rồi dùng os.replace trên cùng filesystem giúp reader mở file thấy phiên bản cũ hoặc phiên bản mới hoàn chỉnh, giảm khả năng đọc nội dung bị ghi dở.

Các lưu ý quan trọng:

- Khóa là advisory; một chương trình không dùng cùng lock vẫn có thể ghi file.
- Tất cả writer phải dùng cùng đường dẫn lock và cùng giao thức.
- File lock phải nằm trên vùng lưu trữ được chia sẻ thật sự giữa các writer.
- Semantics của flock/fcntl phụ thuộc filesystem, kernel, mount option và volume driver. NFS, SMB, FUSE hoặc plugin storage có thể có hành vi khác; cần kiểm tra tài liệu backend và thử trên môi trường thực tế.
- Atomic rename chỉ có ý nghĩa khi file tạm và file đích nằm trên cùng filesystem. Nó không thay thế lock khi nhiều writer cùng thực hiện read-modify-write.
- Nếu cần độ bền khi mất điện hoặc host crash, cần xem xét fsync file và thư mục sau rename cùng chính sách durability của storage backend.

Với dữ liệu quan trọng, file lock tự triển khai có thể không đủ. Database hoặc storage có transaction thường cung cấp cơ chế kiểm soát đồng thời và phục hồi tốt hơn.

## 9. Phân biệt khóa file, atomic write và transaction

Ba cơ chế này giải quyết những vấn đề khác nhau:

| Cơ chế | Giải quyết | Không tự giải quyết |
|---|---|---|
| File lock | Điều phối các tiến trình cùng tuân thủ giao thức truy cập tài nguyên | Writer không tuân thủ, lock backend không đáng tin cậy, transaction nhiều file |
| Atomic rename/replace | Tránh để reader thấy file đích ở trạng thái ghi dở khi thay thế trên cùng filesystem | Lost update nếu nhiều writer đọc cùng phiên bản rồi thay thế không có lock |
| Database transaction | Gom các thao tác dữ liệu thành đơn vị có tính nhất quán theo isolation level | Tác động ngoài database hoặc thao tác file không nằm trong transaction |
| Queue/claim mechanism | Phân phối công việc để một worker nhận xử lý theo semantics của queue | Cập nhật file ngoài queue nếu worker không phối hợp idempotency/locking |

Ví dụ, ghi file tạm rồi rename giúp reader không đọc file bị truncate giữa chừng. Nhưng nếu hai writer đều đọc giá trị 10, tính ra 11 rồi lần lượt rename file của mình, kết quả vẫn là 11. Muốn tránh lost update, cần khóa quanh cả chu trình đọc-tính-ghi hoặc dùng một kho dữ liệu có thao tác cập nhật nguyên tử.

## 10. Khi nào nên dùng database hoặc message queue?

Nếu dữ liệu là bản ghi có cấu trúc và nhiều container cần cập nhật đồng thời, database thường phù hợp hơn việc cùng sửa file trong volume:

- Transaction gom nhiều thay đổi thành một đơn vị.
- Isolation level xác định mức độ các transaction nhìn thấy thay đổi của nhau.
- Unique constraint và row-level locking giúp bảo vệ invariant.
- Atomic update như tăng counter trong một câu SQL tránh mẫu read-modify-write ở ứng dụng.
- Backup, replication và recovery có công cụ chuyên dụng.

Ví dụ tăng bộ đếm trong database:

~~~sql
UPDATE counters
SET value = value + 1
WHERE name = 'processed_jobs';
~~~

Database thực hiện thao tác cập nhật trong cơ chế concurrency control của nó. Ứng dụng vẫn cần xử lý transaction, retry và lỗi theo database đang dùng.

Message queue phù hợp khi nhiều worker cần nhận các tác vụ độc lập. Queue có thể cấp phát message, visibility timeout hoặc acknowledgement để điều phối xử lý. Worker vẫn nên thiết kế idempotent vì retry hoặc giao nhận lặp có thể xảy ra tùy hệ thống.

Volume vẫn hữu ích để chia sẻ file lớn, artifact, dữ liệu tĩnh hoặc output theo lô. Nhưng nếu file đang được dùng như một database tự chế với nhiều writer, hãy cân nhắc chuyển phần trạng thái có cấu trúc sang database.

## 11. Quyền sở hữu file và UID/GID giữa các container

Ngay cả khi nhiều container mount cùng volume, quyền truy cập còn phụ thuộc UID, GID, mode và ACL của file trên filesystem. Container A chạy bằng UID 10001 có thể tạo file mà container B chạy bằng UID 20002 không ghi được.

Ví dụ tạo group dùng chung với GID 2000 và thư mục có setgid bit:

~~~bash
docker run --rm \
  --mount type=volume,source=shared-data,target=/data \
  alpine sh -c 'chgrp 2000 /data && chmod 2770 /data'
~~~

Sau đó, workload có thể chạy với UID riêng nhưng cùng group:

~~~bash
docker run -d --name writer-a \
  --user 10001:2000 \
  --mount type=volume,source=shared-data,target=/data \
  alpine sh -c 'umask 0007; echo writer-a >> /data/shared.log; sleep 3600'
~~~

Container khác cần cùng GID hoặc được cấp quyền qua ACL phù hợp. Setgid trên thư mục giúp file/thư mục con kế thừa group của thư mục cha trên filesystem hỗ trợ semantics POSIX tương ứng. Umask quyết định các quyền bị loại khi tạo file; nó không cấp thêm quyền mà process không có.

Tránh dùng chmod 777 như giải pháp mặc định. Quyền quá rộng có thể cho tiến trình không liên quan sửa hoặc xóa dữ liệu. Hãy thống nhất UID/GID, group, quyền thư mục và user chạy trong từng image.

Rootless Docker và user namespace remapping có thể ánh xạ UID/GID trong container sang ID khác trên host. Khi đó, con số UID/GID nhìn thấy trong container không nhất thiết giống ID sở hữu file ở host. Kiểm tra mapping và quyền thực tế trên môi trường triển khai.

## 12. Chia sẻ volume bằng Docker Compose

Trong một Compose project, khai báo named volume ở cấp top-level rồi gắn vào nhiều service:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - shared-data:/var/lib/app

  worker:
    image: example/worker:1.0
    volumes:
      - shared-data:/work

  report:
    image: example/report:1.0
    volumes:
      - type: volume
        source: shared-data
        target: /input
        read_only: true

volumes:
  shared-data:
~~~

Ba service dùng cùng named volume. API và worker có quyền đọc/ghi theo cấu hình mặc định; report chỉ đọc. Cần xác định rõ API và worker có thể cùng ghi vào vùng dữ liệu nào và có cần lock hay phân chia thư mục riêng hay không.

Compose thường thêm project name vào tên volume được tạo. Hai project khác nhau có thể tạo hai volume khác nhau dù cùng khai báo key shared-data. Nếu muốn nhiều project cùng sử dụng một volume, có thể khai báo tên volume cố định hoặc dùng volume external:

~~~yaml
volumes:
  shared-data:
    external: true
    name: organization-shared-data
~~~

Khi dùng external volume, Compose yêu cầu volume đó đã tồn tại và không quản lý vòng đời tạo/xóa nó như volume thông thường của project. Việc nhiều project cùng ghi vào một volume cần có quy ước quyền, thư mục, khóa và backup rõ ràng.

## 13. Chia sẻ volume giữa các host

Không thể chia sẻ named volume local giữa hai Docker host chỉ bằng cách đặt cùng tên. Mỗi Engine có vùng lưu trữ và metadata riêng. Để nhiều host cùng truy cập dữ liệu, cần một backend hỗ trợ multi-host, chẳng hạn NFS hoặc storage plugin tương thích.

Trước khi chọn backend, xác minh:

- Driver có hỗ trợ mount đồng thời trên nhiều host hay không.
- Hệ thống hỗ trợ read/write từ nhiều client hay chỉ một node được mount RW.
- Locking có hoạt động xuyên host không và dùng giao thức nào.
- Cache, close-to-open consistency và metadata visibility được bảo đảm ra sao.
- Khi mất kết nối mạng, client được phép tiếp tục ghi hay phải fail closed.
- Cách xử lý split-brain, stale writer và phục hồi sau reconnect.
- Backup, snapshot, restore và giới hạn hiệu năng.

NFS hoặc SMB không tự biến mọi thao tác file thành transaction. Một ứng dụng giả định filesystem local có thể gặp vấn đề khi chạy trên network filesystem, đặc biệt với locking, mmap, fsync và cache. Hãy kiểm thử workload thật trên đúng phiên bản server/client và mount option.

Với ứng dụng phân tán cần nhiều writer ở nhiều node, database hoặc object storage cùng API điều phối thường dễ quản lý hơn một volume filesystem dùng chung.

## 14. Kiểm thử chia sẻ và ghi đồng thời

Có thể kiểm tra một named volume bằng quy trình sau.

### Bước 1: Tạo volume

~~~bash
docker volume create shared-lab
~~~

### Bước 2: Ghi từ container thứ nhất

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data \
  alpine sh -c 'echo created-by-a > /data/from-a.txt'
~~~

### Bước 3: Đọc từ container thứ hai

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data,readonly \
  alpine cat /data/from-a.txt
~~~

Kết quả phải hiển thị nội dung do container thứ nhất tạo. Điều này xác nhận hai container trên cùng Engine truy cập cùng named volume.

### Bước 4: Kiểm tra giới hạn read-only

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data,readonly \
  alpine sh -c 'echo forbidden > /data/should-fail.txt'
~~~

Lệnh ghi phải thất bại do mount chỉ đọc. Sau đó xác nhận container có quyền RW vẫn có thể tạo file:

~~~bash
docker run --rm \
  --mount type=volume,source=shared-lab,target=/data \
  alpine sh -c 'echo writer-can-write > /data/from-writer.txt'
~~~

Điều này minh họa read-only áp dụng cho mount cụ thể, không phải volume toàn cục.

### Bước 5: Kiểm tra mount và dọn lab

~~~bash
docker volume inspect shared-lab
docker run --rm --mount type=volume,source=shared-lab,target=/data,readonly alpine ls -la /data
docker volume rm shared-lab
~~~

Chỉ xóa volume sau khi chắc chắn không còn container cần dữ liệu. Named volume thường tồn tại sau khi container bị xóa; xóa volume sẽ xóa dữ liệu được quản lý bởi volume đó.

## 15. Vận hành và sao lưu dữ liệu dùng chung

Khi nhiều container cùng truy cập volume, cần quản lý vòng đời dữ liệu rõ ràng:

- Xác định service sở hữu quyền ghi và service chỉ đọc.
- Ghi lại schema file, format và giao thức cập nhật.
- Dùng lock hoặc transaction nếu nhiều writer cập nhật cùng tài nguyên.
- Có backup nhất quán; với dữ liệu đang thay đổi, phối hợp snapshot hoặc cơ chế backup của ứng dụng.
- Kiểm tra restore định kỳ, không chỉ kiểm tra rằng file backup tồn tại.
- Theo dõi dung lượng, inode, latency và lỗi I/O.
- Không xóa volume khi container khác còn phụ thuộc.
- Khi thay thế container, mount lại đúng volume và xác nhận quyền sở hữu file.

Backup bằng cách copy file trong lúc ứng dụng đang ghi có thể tạo bản sao không nhất quán. Với database hoặc file format có journal, dùng cơ chế backup được ứng dụng/backend hỗ trợ hoặc tạm dừng/đóng băng ghi theo quy trình phù hợp.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Hai container cùng mount nhưng không thấy cùng dữ liệu | Dùng hai volume khác nhau hoặc hai host khác nhau với local driver | docker inspect Mounts, docker volume inspect |
| Reader không ghi được | Mount của reader là read-only hoặc UID/GID không đủ quyền | Kiểm tra RW, id, ls -ln và quyền thư mục |
| Writer báo permission denied | UID/GID, mode, ACL hoặc user namespace không khớp | Kiểm tra user chạy container và owner file |
| Bộ đếm bị mất lần tăng | Lost update do nhiều writer read-modify-write không khóa | Thêm lock chung hoặc dùng database transaction |
| File bị đọc thiếu nội dung | Reader mở file trong khi writer đang ghi dở | Ghi file tạm rồi rename; dùng lock nếu cần nhất quán logic |
| Lock hoạt động trên host A nhưng không trên host B | Network filesystem/driver có semantics locking khác | Kiểm tra backend, mount option và tài liệu driver |
| Container chuyển node thì dữ liệu biến mất | Dùng local volume trên node khác | Dùng storage multi-host hoặc pin workload vào node chứa dữ liệu |
| Volume đầy | Không có giới hạn/dọn dẹp hoặc log/cache tăng liên tục | Theo dõi dung lượng và đặt retention |
| Xóa container nhưng dữ liệu còn | Named volume có vòng đời độc lập | Quản lý volume riêng; chỉ xóa khi có chủ đích |

Khi chẩn đoán, hãy xác nhận đúng volume trước, sau đó kiểm tra mount mode, quyền file, host placement và giao thức đồng thời. Không xử lý lost update bằng cách chỉ thay đổi permission; quyền truy cập và tính nguyên tử là hai vấn đề khác nhau.

## 17. Nguyên tắc thiết kế an toàn

- Chia sẻ named volume chỉ khi các container thực sự cần cùng dữ liệu file.
- Cấp read-only cho consumer không cần ghi.
- Ưu tiên một writer hoặc phân chia vùng dữ liệu theo worker khi có thể.
- Nếu nhiều writer phải cập nhật cùng file, dùng giao thức lock được mọi writer tuân thủ và đã kiểm thử trên storage backend.
- Dùng atomic replace để tránh file đích ở trạng thái ghi dở; kết hợp lock để tránh lost update.
- Chuyển dữ liệu có cấu trúc và cập nhật đồng thời phức tạp sang database.
- Dùng queue để phân phối công việc và thiết kế worker idempotent.
- Thống nhất UID/GID và quyền thư mục; tránh chmod 777.
- Không giả định local volume tự chia sẻ giữa nhiều host.
- Kiểm tra backup, restore, dung lượng và hành vi khi backend mất kết nối.

## 18. Ghi nhớ

- Nhiều container trên cùng Docker Engine có thể mount cùng named volume và cùng nhìn thấy dữ liệu.
- Named volume với local driver thường chỉ thuộc một host; cùng tên trên hai host không có nghĩa là cùng vùng dữ liệu.
- Read-only là thuộc tính của mount cụ thể; container khác vẫn có thể mount cùng volume ở chế độ RW.
- Docker volume không tự cung cấp transaction hoặc khóa nghiệp vụ cho các writer.
- Nhiều writer có thể gây lost update, partial write, interleaved output và dữ liệu không nhất quán.
- Ưu tiên single-writer/multiple-reader hoặc chia vùng dữ liệu riêng trước khi chọn multi-writer.
- File lock kiểu flock/fcntl thường là advisory; mọi writer phải tuân thủ và storage backend phải hỗ trợ semantics tương ứng.
- Atomic rename giúp thay thế file hoàn chỉnh trên cùng filesystem nhưng không tự ngăn lost update.
- Database transaction và message queue phù hợp hơn khi dữ liệu có cấu trúc hoặc cần điều phối nhiều worker.
- Quyền UID/GID, mount mode, host placement, backup và restore đều cần được kiểm soát.

Chia sẻ volume hiệu quả đòi hỏi xác định rõ container nào đọc, container nào ghi và nhiều writer phối hợp ra sao. Khi phân vai quyền truy cập, chọn đúng cơ chế đồng thời và kiểm thử trên storage backend thực tế, các container có thể dùng chung dữ liệu mà vẫn giữ được tính nhất quán và khả năng phục hồi.
