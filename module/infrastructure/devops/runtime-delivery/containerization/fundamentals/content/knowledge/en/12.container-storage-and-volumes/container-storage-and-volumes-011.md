# Dùng tmpfs cho dữ liệu tạm và cân nhắc việc dùng bộ nhớ hoặc swap

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, tmpfs là một kiểu mount phù hợp để lưu dữ liệu tạm trong bộ nhớ của hệ thống Linux. Nó cho phép ứng dụng đọc và ghi file qua giao diện filesystem quen thuộc, nhưng dữ liệu không được giữ như named volume hoặc bind mount sau khi container dừng. Khi sử dụng tmpfs, cần đồng thời tính đến dung lượng mount, giới hạn memory của container và chính sách swap của host.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, việc chọn đúng nơi lưu dữ liệu giúp container có thể được thay thế mà không làm mất dữ liệu nghiệp vụ, đồng thời kiểm soát tài nguyên và bề mặt lưu trữ. tmpfs phù hợp với cache ngắn hạn, file trung gian, socket hoặc dữ liệu chỉ cần trong một phiên chạy. Tuy nhiên, tmpfs vẫn tiêu thụ bộ nhớ và trên Linux, các trang dữ liệu của nó có thể được chuyển sang swap nếu hệ thống cho phép. Vì vậy, không nên đồng nhất “tmpfs” với “dữ liệu chắc chắn chỉ nằm trong RAM vật lý”.

## 1. tmpfs là gì?

tmpfs là một filesystem tạm thời được Linux cung cấp và lưu nội dung trong bộ nhớ ảo của hệ thống. Ứng dụng thao tác với file trong tmpfs gần giống như với filesystem thông thường: tạo thư mục, ghi file, đọc nội dung, đổi tên hoặc xóa file.

Trong Docker, tmpfs được gắn vào một đường dẫn bên trong container. Ví dụ:

~~~bash
docker run --rm \
  --mount type=tmpfs,dst=/run/app-tmp \
  alpine:3.20 \
  sh -c 'echo temporary > /run/app-tmp/state.txt; cat /run/app-tmp/state.txt'
~~~

Đường dẫn /run/app-tmp là một mount riêng. File được tạo trong đó thuộc tmpfs, không nằm trong writable layer của container hoặc một named volume.

Các đặc điểm chính:

- Nội dung được lưu trong bộ nhớ của môi trường Linux đang chạy container.
- Dữ liệu tồn tại trong thời gian mount còn hoạt động.
- Khi container dừng, tmpfs mount được tháo và nội dung của nó mất.
- tmpfs không phải nơi lưu dữ liệu bền vững hoặc bản backup.
- Dung lượng mount có thể được giới hạn.
- Dữ liệu tmpfs tiêu thụ tài nguyên memory của hệ thống và container.
- Trên Linux, các trang tmpfs có thể được swap ra thiết bị swap nếu chính sách hệ thống cho phép.

Docker hỗ trợ tmpfs mount cho Linux container. Với Docker Desktop trên Windows hoặc macOS, Linux container chạy trong môi trường Linux do Docker Desktop quản lý; tmpfs sử dụng bộ nhớ của môi trường đó. Windows container không sử dụng tmpfs Linux theo cùng cơ chế.

## 2. tmpfs khác writable layer, volume và bind mount như thế nào?

Các loại lưu trữ có vòng đời và cách tiêu thụ tài nguyên khác nhau.

| Loại lưu trữ | Nơi chứa dữ liệu | Khi container dừng | Khi xóa container | Phù hợp với |
|---|---|---|---|---|
| Writable layer | Layer ghi riêng của container | Giữ lại nếu chỉ stop | Bị xóa | Thay đổi runtime có thể tạo lại |
| Named volume | Volume do Docker quản lý | Giữ lại | Vẫn còn nếu không xóa volume | Database, dữ liệu ứng dụng bền vững |
| Anonymous volume | Volume do Docker tạo với tên tự sinh | Giữ lại | Có thể còn hoặc bị xóa tùy thao tác | Dữ liệu cần tách khỏi writable layer nhưng ít thuận tiện quản lý |
| Bind mount | Đường dẫn trên host | Giữ nguyên | Giữ nguyên trên host | Source, cấu hình hoặc dữ liệu do host quản lý |
| tmpfs | Bộ nhớ của Linux environment | Mất khi container dừng | Mất | File tạm, cache ngắn hạn, dữ liệu trung gian |

Ví dụ, ứng dụng có thể dùng:

- Named volume cho database.
- Bind mount chỉ đọc cho file cấu hình do host quản lý.
- tmpfs cho file tạm khi xử lý request.
- Writable layer cho các file runtime có thể tạo lại.

Không nên dùng tmpfs cho file upload, database hoặc dữ liệu cần giữ qua lần restart. Nếu dữ liệu cần tồn tại sau khi container dừng, hãy lưu nó vào named volume, bind mount hoặc một hệ thống lưu trữ bên ngoài có chính sách backup.

## 3. Vòng đời dữ liệu trong tmpfs

tmpfs tồn tại cùng vòng đời của mount. Khi container đang chạy, ứng dụng có thể ghi và đọc dữ liệu. Khi container dừng, mount tmpfs bị tháo và nội dung tạm thời mất.

Có thể mô tả:

~~~text
Tạo container
     |
     v
Gắn tmpfs vào /run/app-tmp
     |
     v
Ứng dụng ghi file tạm
     |
     v
Đọc / sửa / xóa file trong lúc chạy
     |
     v
Container dừng
     |
     v
tmpfs mount bị tháo, dữ liệu mất
     |
     v
Khởi động lại container
     |
     v
tmpfs mount mới, ban đầu rỗng
~~~

Khác với writable layer, tmpfs không giữ nội dung sau khi container stop rồi start lại. Một container có thể vẫn tồn tại ở trạng thái exited, nhưng nội dung tmpfs của lần chạy trước không được khôi phục.

Ví dụ:

~~~bash
docker run -d \
  --name tmpfs-lifecycle \
  --mount type=tmpfs,dst=/run/cache,tmpfs-size=16m \
  alpine:3.20 \
  sh -c 'echo session-data > /run/cache/state.txt; sleep 3600'
~~~

Kiểm tra file:

~~~bash
docker exec tmpfs-lifecycle cat /run/cache/state.txt
~~~

Dừng và khởi động lại cùng container:

~~~bash
docker stop tmpfs-lifecycle
docker start tmpfs-lifecycle
~~~

Lần khởi chạy mới tạo lại tmpfs mount. File state.txt không còn. Có thể xác minh:

~~~bash
docker exec tmpfs-lifecycle ls -la /run/cache
~~~

Dọn container:

~~~bash
docker rm -f tmpfs-lifecycle
~~~

Không cần xóa volume riêng vì tmpfs không tạo named volume tồn tại độc lập.

## 4. Khi nào nên dùng tmpfs?

tmpfs phù hợp khi dữ liệu có vòng đời ngắn, cần thao tác như file và không cần giữ sau khi container dừng.

### 4.1. File tạm trong quá trình xử lý

Ứng dụng có thể cần giải nén, chuyển đổi định dạng hoặc tạo file trung gian trước khi trả kết quả. Nếu file chỉ cần trong thời gian xử lý, tmpfs giúp tránh ghi chúng vào writable layer hoặc volume bền vững.

Ví dụ:

~~~bash
docker run --rm \
  --mount type=tmpfs,dst=/work,tmpfs-size=128m \
  example/image-processor:1.0
~~~

Ứng dụng ghi file trung gian vào /work, sau đó xóa hoặc để dữ liệu mất khi container dừng. Nếu kết quả cần được giữ lại, ứng dụng phải ghi kết quả cuối sang volume, bind mount hoặc object storage.

### 4.2. Cache ngắn hạn có thể tạo lại

Một service có thể lưu cache tạm trong /run/cache hoặc /tmp/cache. Khi container được thay thế, cache có thể được tạo lại từ nguồn chính.

Không dùng tmpfs nếu cache quá lớn hoặc phải tồn tại lâu qua nhiều lần thay thế. Dữ liệu cache vẫn chiếm memory, có thể đẩy ứng dụng tới giới hạn cgroup và gây OOM.

### 4.3. Socket và file runtime

Một số ứng dụng tạo PID file, Unix domain socket hoặc file trạng thái tạm trong /run. Nếu dữ liệu chỉ cần trong thời gian tiến trình hoạt động, tmpfs là lựa chọn phù hợp.

Cần bảo đảm ứng dụng tạo lại thư mục và socket khi khởi động. Không để thành phần khác phụ thuộc vào file runtime cũ sau khi container được tạo lại.

### 4.4. Dữ liệu trung gian nhạy cảm

tmpfs có thể giảm khả năng để lại file tạm trên filesystem bền vững, ví dụ file giải mã trung gian hoặc nội dung tạm trong quá trình xử lý. Tuy nhiên, tmpfs không tự bảo đảm bí mật tuyệt đối: dữ liệu vẫn tồn tại trong memory khi được sử dụng và có thể được swap nếu host cho phép.

Nếu dữ liệu nhạy cảm, cần xem xét thêm:

- Quyền truy cập file và user trong container.
- Mount option noexec, nosuid và nodev khi phù hợp.
- Chính sách swap và mã hóa swap của host.
- Log, core dump và cơ chế debug.
- Quyền truy cập của người có quyền inspect hoặc truy cập host.
- Cách ứng dụng xóa dữ liệu sau khi hoàn thành.

Không dùng tmpfs như một giải pháp thay thế secret manager hoặc cơ chế cấp phát secret an toàn.

## 5. Khi nào không nên dùng tmpfs?

tmpfs không phù hợp với dữ liệu cần lưu lâu dài hoặc có dung lượng khó dự đoán.

Không nên dùng làm nơi lưu:

- Database data directory.
- File upload cần tồn tại qua lần triển khai.
- Log cần được giữ để điều tra.
- Backup hoặc archive.
- Artifact build cần chuyển sang stage khác hoặc lưu trong registry.
- File người dùng cần tải lại sau khi container restart.
- Cache lớn có thể được lưu bằng volume hoặc cache service riêng.

Nếu tmpfs đầy, thao tác ghi file có thể thất bại dù host vẫn còn dung lượng lưu trữ. Nếu container vượt giới hạn memory do tmpfs và các hoạt động khác, kernel có thể kích hoạt OOM handling và kết thúc tiến trình trong container.

Đối với dữ liệu lớn hoặc cần chia sẻ giữa nhiều replica, nên chọn volume, object storage, database hoặc cache service phù hợp thay vì tăng tmpfs đến mức chiếm phần lớn ngân sách memory.

## 6. Cấu hình tmpfs bằng Docker CLI

Docker cung cấp hai cách thường dùng để khai báo tmpfs mount: tùy chọn --tmpfs và cú pháp --mount type=tmpfs.

### 6.1. Dùng --mount

Ví dụ:

~~~bash
docker run -d \
  --name api-tmp \
  --mount type=tmpfs,dst=/run/app-tmp,tmpfs-size=67108864,tmpfs-mode=1770 \
  example/api:1.0
~~~

Trong đó:

- type=tmpfs chọn loại mount.
- dst=/run/app-tmp là đường dẫn bên trong container.
- tmpfs-size=67108864 đặt giới hạn dung lượng 64 MiB.
- tmpfs-mode=1770 đặt permission mode của mount.

tmpfs-size được tính bằng byte. tmpfs-mode là mode dạng số bát phân. Việc đặt mode phải phù hợp với user và group mà ứng dụng sử dụng.

### 6.2. Dùng --tmpfs

Cú pháp ngắn:

~~~bash
docker run -d \
  --name api-tmp \
  --tmpfs /run/app-tmp:rw,noexec,nosuid,nodev,size=64m,mode=1770 \
  example/api:1.0
~~~

Cách này cho phép truyền các mount option theo định dạng tmpfs của Linux. Ví dụ:

- rw: cho phép đọc và ghi.
- noexec: không cho thực thi file từ mount.
- nosuid: bỏ qua hiệu lực set-user-ID và set-group-ID trên file.
- nodev: không cho dùng device node trên mount.
- size=64m: giới hạn dung lượng.
- mode=1770: đặt quyền truy cập thư mục gốc của mount.

Chỉ bật các option phù hợp với ứng dụng. Ví dụ noexec có thể làm ứng dụng thất bại nếu nó cần chạy script hoặc binary được tạo trong thư mục đó.

### 6.3. Chọn kích thước mount

Không nên để tmpfs có dung lượng không giới hạn theo nhu cầu ứng dụng. Hãy đặt size dựa trên kích thước dữ liệu tạm tối đa dự kiến và ngân sách memory của container.

Ví dụ:

~~~bash
docker run --rm \
  --memory=512m \
  --mount type=tmpfs,dst=/run/work,tmpfs-size=67108864 \
  example/worker:1.0
~~~

Mount có giới hạn 64 MiB, còn container có giới hạn memory 512 MiB. Đây là hai giới hạn khác nhau:

- tmpfs-size giới hạn dung lượng filesystem tạm.
- --memory giới hạn memory của container theo cơ chế cgroup.

Đặt tmpfs-size 256 MiB không có nghĩa Docker dành sẵn 256 MiB RAM cho mount. Dung lượng được sử dụng khi ứng dụng ghi dữ liệu. Ngược lại, container có thể chạm giới hạn memory trước khi tmpfs đạt hết dung lượng nếu tiến trình ứng dụng đã dùng phần lớn ngân sách.

### 6.4. Kiểm tra cấu hình mount

Dùng inspect để xem mount:

~~~bash
docker inspect --format '{{json .Mounts}}' api-tmp
~~~

Bên trong container, có thể xem dung lượng và mức sử dụng:

~~~bash
df -h /run/app-tmp
du -sh /run/app-tmp
~~~

df cho biết dung lượng filesystem và phần đã sử dụng; du ước lượng dung lượng file. Không phải image tối giản nào cũng có đầy đủ công cụ này. Có thể dùng container chẩn đoán tạm trong cùng môi trường hoặc công cụ tương đương.

## 7. tmpfs và bộ nhớ của container

tmpfs sử dụng memory của môi trường Linux. Khi ứng dụng ghi dữ liệu vào tmpfs, các trang dữ liệu đó được tính vào mức sử dụng memory của hệ thống và thường được tính vào memory cgroup của container đã tạo mount.

Do đó, tmpfs cạnh tranh memory với:

- Heap của runtime như JVM hoặc Node.js.
- Stack của thread.
- Native memory.
- Buffer và cache của ứng dụng.
- Page cache và các vùng memory khác được tính vào cgroup.
- Các tiến trình phụ trong cùng container.

Một container có thể gặp OOM dù tmpfs chưa đầy, vì tổng memory usage đã chạm giới hạn cgroup.

### 7.1. Phân biệt ba loại giới hạn

Cần phân biệt:

1. **Dung lượng tmpfs:** giới hạn filesystem tạm có thể chứa bao nhiêu dữ liệu.
2. **Memory limit của container:** giới hạn memory mà các tiến trình và phần memory được tính vào cgroup có thể sử dụng.
3. **Swap limit:** giới hạn phần bộ nhớ có thể được chuyển sang swap theo cấu hình cgroup và host.

Ví dụ:

~~~text
Container memory limit: 512 MiB
tmpfs maximum size:     128 MiB
Application memory:     biến động theo tải
Swap allowance:         phụ thuộc memory-swap và host
~~~

128 MiB là trần dung lượng của tmpfs, không phải lượng memory đã được cấp phát ngay khi container khởi động. Ứng dụng chỉ tiêu thụ memory cho tmpfs khi có dữ liệu được ghi vào.

### 7.2. Lập ngân sách memory

Khi chọn giới hạn tmpfs, cần dự trù tổng memory của workload ở mức tải cao:

~~~text
Memory limit >= Application peak
              + tmpfs peak
              + other memory
              + safety headroom
~~~

Đây là công thức ước lượng để lập ngân sách, không phải mô hình kế toán chính xác cho mọi kernel. Các loại memory được cgroup tính toán có thể gồm page cache, kernel memory và các khoản khác tùy phiên bản kernel.

Ví dụ một service có memory limit 512 MiB:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Ứng dụng và runtime ở tải đỉnh | 280 MiB |
| tmpfs sử dụng ở mức đỉnh | 48 MiB |
| Các khoản memory khác | 64 MiB |
| Headroom dự phòng | 120 MiB |
| Tổng | 512 MiB |

Nếu tmpfs tăng từ 48 MiB lên 120 MiB mà các thành phần khác không giảm, container có thể chạm giới hạn. Vì vậy, phải đo ở tải thực tế và đặt giới hạn tmpfs đủ nhỏ để bảo vệ phần memory dành cho ứng dụng.

### 7.3. Dung lượng tmpfs và ENOSPC

Nếu ứng dụng ghi vượt quá size đã cấu hình, thao tác ghi có thể thất bại với lỗi hết dung lượng filesystem, thường biểu hiện là No space left on device.

Điều này có thể xảy ra ngay cả khi host vẫn còn RAM hoặc swap. Ngược lại, tmpfs chưa đầy nhưng container vẫn có thể bị OOM do memory limit.

Hai tình huống cần xử lý khác nhau:

- **tmpfs đầy:** kiểm tra kích thước file, vòng đời file tạm, cleanup và tmpfs-size.
- **Container OOM:** kiểm tra memory tổng, heap, native memory, tmpfs usage và cgroup limit.

Không nên giải quyết mọi lỗi bằng cách tăng tmpfs-size. Tăng giới hạn filesystem mà không tăng ngân sách memory có thể khiến ứng dụng chiếm nhiều memory hơn và làm OOM xảy ra sớm hơn.

## 8. Swap là gì và liên quan thế nào tới tmpfs?

Swap là vùng lưu trữ mà hệ điều hành có thể dùng để chuyển một số trang memory ra khỏi RAM vật lý nhằm giải phóng RAM cho hoạt động khác. Trên Linux, swap có thể là partition hoặc file trên thiết bị lưu trữ.

tmpfs là filesystem dựa trên memory ảo. Các trang dữ liệu của tmpfs có thể được swap ra nếu kernel và chính sách memory cho phép. Vì vậy:

- tmpfs không giống bind mount hoặc named volume.
- tmpfs không chủ động ghi file vào filesystem bền vững theo cách thông thường.
- Nhưng dữ liệu tmpfs có thể được chuyển sang swap khi hệ thống chịu áp lực memory.
- Nếu swap nằm trên thiết bị lưu trữ không được mã hóa, dữ liệu nhạy cảm có thể xuất hiện trên thiết bị đó.

Do đó, nếu mục tiêu chỉ là tránh tạo file tạm trong writable layer hoặc volume, tmpfs có thể phù hợp. Nếu yêu cầu là dữ liệu tuyệt đối không được ghi xuống thiết bị lưu trữ, cần đánh giá cả swap, dump, snapshot và chính sách bảo mật của host.

### 8.1. Không nhầm tmpfs với ramfs

Linux cũng có filesystem tên ramfs. Cả ramfs và tmpfs đều lưu nội dung trong memory, nhưng cách quản lý dung lượng khác nhau.

tmpfs có thể giới hạn size và có thể sử dụng swap. ramfs không có cơ chế giới hạn dung lượng theo cách tmpfs cung cấp, vì vậy ghi dữ liệu không kiểm soát có thể tiêu thụ memory của hệ thống. Với mục đích mount tạm trong container, tmpfs thường dễ quản lý hơn nhờ giới hạn dung lượng.

### 8.2. Swap có thể giúp gì?

Swap có thể cung cấp vùng đệm khi memory vật lý bị áp lực. Một số trang ít được truy cập có thể được chuyển ra swap, giúp hệ thống giữ các trang đang hoạt động trong RAM.

Tuy nhiên, swap chậm hơn RAM đáng kể. Nếu workload liên tục đọc/ghi các trang đã bị swap, độ trễ có thể tăng mạnh. Một container xử lý file tạm lớn trên tmpfs trong khi host thiếu RAM có thể gặp hiệu năng không ổn định.

Không nên dùng swap như một cách thay thế cho việc đặt memory limit và sizing đúng. Swap không làm cho workload cần 1 GiB RAM trở thành workload phù hợp với giới hạn memory 256 MiB.

### 8.3. Khi nào cần quan tâm swap?

Cần đánh giá swap khi:

- Container chạy trên host có RAM hạn chế.
- tmpfs chứa lượng dữ liệu lớn hoặc nhạy cảm.
- Ứng dụng có memory spike.
- Nhiều container cùng dùng chung memory của host.
- Host sử dụng swap file hoặc swap partition.
- Docker Desktop chạy Linux container trong VM có giới hạn memory/swap riêng.

Nếu host không có swap hoặc cgroup swap bị giới hạn về 0, các trang tmpfs không thể dựa vào swap để giảm áp lực RAM. Khi memory cgroup chạm giới hạn, container có thể gặp OOM sớm hơn.

## 9. Cấu hình memory và swap cho container

Docker CLI cung cấp các tùy chọn để giới hạn memory và swap. Cần hiểu ý nghĩa của từng giá trị để tránh đặt nhầm ngân sách.

### 9.1. --memory

Ví dụ:

~~~bash
docker run -d \
  --name memory-lab \
  --memory=512m \
  example/worker:1.0
~~~

--memory đặt giới hạn memory cho container. Khi mức sử dụng chạm giới hạn, kernel có thể thu hồi memory có thể thu hồi hoặc kích hoạt OOM handling nếu không thể đáp ứng yêu cầu cấp phát.

Giới hạn này áp dụng cho container theo cơ chế cgroup, không chỉ riêng heap của ứng dụng. Vì vậy, hãy đo tổng memory thay vì chỉ nhìn heap hoặc RSS của một tiến trình.

### 9.2. --memory-swap là tổng memory và swap

Đây là điểm dễ nhầm nhất: --memory-swap biểu thị tổng giới hạn memory cộng swap, không phải riêng lượng swap.

Ví dụ:

~~~bash
docker run -d \
  --name memory-lab \
  --memory=512m \
  --memory-swap=768m \
  example/worker:1.0
~~~

Ý nghĩa:

- Memory limit: 512 MiB.
- Tổng memory và swap tối đa: 768 MiB.
- Phần chênh lệch có thể dùng cho swap: tối đa khoảng 256 MiB, nếu host và cgroup hỗ trợ.

Nếu đặt:

~~~bash
docker run -d \
  --memory=512m \
  --memory-swap=512m \
  example/worker:1.0
~~~

tổng memory và swap bằng giới hạn memory, do đó container không được cấp thêm swap theo cấu hình này.

Khả năng áp dụng thực tế còn phụ thuộc kernel, swap accounting, cgroup version và môi trường Docker. Trên Docker Desktop, giới hạn của Linux VM cũng ảnh hưởng tới khả năng sử dụng memory và swap.

### 9.3. Khi chỉ đặt --memory

Nếu đặt --memory mà không đặt --memory-swap, Docker có thể áp dụng mặc định tổng memory-swap bằng khoảng hai lần giới hạn memory khi host hỗ trợ swap. Hành vi cụ thể phụ thuộc nền tảng và cấu hình. Trong workload cần kiểm soát chặt, nên khai báo rõ cả hai giá trị và xác minh cấu hình thực tế.

### 9.4. Không xem swap allowance là RAM được cấp thêm

Swap là vùng lưu trữ chậm hơn RAM. Nếu container được phép dùng thêm 256 MiB swap, điều đó không có nghĩa ứng dụng có thêm 256 MiB RAM tốc độ cao. Khi các trang đang hoạt động bị swap liên tục, độ trễ có thể tăng và throughput giảm.

Với service yêu cầu latency thấp, có thể giới hạn hoặc không cho dùng swap để tránh tình trạng swap thrashing, nhưng cần sizing memory phù hợp và theo dõi OOM. Việc cấm swap không tự làm ứng dụng ổn định nếu memory limit vẫn quá thấp.

## 10. tmpfs và cgroup memory

Docker sử dụng cgroup để giới hạn và theo dõi tài nguyên của container. Trên Linux hiện đại, cgroup v2 cung cấp các file thống kê và giới hạn memory.

Một số file thường gặp:

| File cgroup v2 | Ý nghĩa |
|---|---|
| memory.current | Memory hiện đang được tính cho cgroup |
| memory.max | Giới hạn memory tối đa |
| memory.swap.current | Mức swap hiện đang được dùng |
| memory.swap.max | Giới hạn swap |
| memory.events | Bộ đếm sự kiện như high, max, oom và oom_kill |

Trong container có thể đọc một số thông tin nếu cgroup filesystem được mount và quyền cho phép:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.swap.max
cat /sys/fs/cgroup/memory.events
~~~

Không phải image nào cũng có cat, và đường dẫn hoặc khả năng nhìn thấy cgroup có thể thay đổi theo cấu hình namespace và runtime. Trên cgroup v1, các file có tên và vị trí khác, chẳng hạn memory.usage_in_bytes, memory.limit_in_bytes và các file memsw nếu được bật.

### 10.1. tmpfs được tính vào memory usage

Các trang dữ liệu tmpfs là memory được kernel quản lý. Khi ứng dụng ghi file, mức sử dụng memory của cgroup có thể tăng. Vì vậy, theo dõi memory của container cần bao gồm cả dữ liệu tạm trong tmpfs.

Ví dụ một ứng dụng có heap 300 MiB và ghi 150 MiB vào tmpfs. Dù heap không tăng, tổng memory của container vẫn có thể tăng đáng kể. Nếu memory limit là 400 MiB, workload có thể chạm giới hạn và bị OOM.

Không nên chỉ nhìn process RSS rồi kết luận tmpfs không tiêu thụ memory. Dùng cgroup metrics và kiểm tra mount usage để hiểu tổng thể.

### 10.2. Theo dõi memory và swap

Một số lệnh hữu ích:

~~~bash
docker stats memory-lab
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}' memory-lab
~~~

docker stats cung cấp góc nhìn tổng quan về mức sử dụng tài nguyên của container. Để điều tra swap chi tiết, cần kiểm tra cgroup files trên host hoặc trong container nếu được phép.

Trên host Linux, có thể xem tổng quan:

~~~bash
free -h
swapon --show
~~~

Các lệnh này phản ánh trạng thái toàn host, không chỉ riêng container. Khi nhiều workload cùng chạy, cần kết hợp host metrics với cgroup metrics để xác định container nào tiêu thụ memory hoặc swap.

## 11. Quy hoạch tmpfs theo loại workload

Không có một kích thước tmpfs phù hợp cho mọi ứng dụng. Cần xác định dữ liệu tạm, số request đồng thời, kích thước mỗi file và thời gian giữ file.

### 11.1. API xử lý file

Giả sử API xử lý tối đa 10 request đồng thời, mỗi request có thể tạo file trung gian 8 MiB. Mức sử dụng tiềm năng là khoảng:

~~~text
10 x 8 MiB = 80 MiB
~~~

Nếu chọn tmpfs-size 96 MiB, cần còn headroom cho file phụ, metadata và request tăng đột biến. Nhưng cũng cần giới hạn kích thước upload và số request đồng thời, vì tmpfs chỉ giới hạn filesystem chứ không kiểm soát logic nghiệp vụ.

### 11.2. Worker xử lý theo batch

Worker có thể giải nén file vào tmpfs rồi xử lý. Cần đặt giới hạn batch size, số worker đồng thời và cleanup khi job thất bại. Nếu một job bị treo và file không được xóa, tmpfs có thể đầy.

### 11.3. Cache của service

Nếu cache có thể tạo lại từ database hoặc object storage, tmpfs có thể phù hợp khi cache nhỏ và vòng đời gắn với instance. Nếu cache cần được chia sẻ giữa replica hoặc quá lớn, dùng cache service như Redis hoặc một storage chuyên dụng.

### 11.4. Ứng dụng Java hoặc Node.js

Với runtime quản lý heap, cần tính cả heap, native memory, thread stack, direct buffer và tmpfs. Ví dụ JVM có thể được giới hạn heap bằng tùy chọn runtime, nhưng container memory limit còn bao gồm nhiều khoản ngoài heap.

Nếu tmpfs được dùng để chứa file upload tạm, giới hạn upload và concurrency cần được thiết kế cùng heap. Nếu không, một request lớn có thể vừa tăng heap vừa tạo file tmpfs, làm memory usage tăng nhanh.

## 12. tmpfs trong Docker Compose

Compose có thể khai báo tmpfs mount cho một service.

Ví dụ dùng short syntax:

~~~yaml
services:
  api:
    image: example/api:1.0
    tmpfs:
      - /run/app-tmp:rw,noexec,nosuid,nodev,size=64m,mode=1770
    mem_limit: 512m
    memswap_limit: 768m
~~~

Trong ví dụ, service có tmpfs tại /run/app-tmp, giới hạn filesystem 64 MiB, memory limit 512 MiB và tổng memory-swap limit 768 MiB. Các giới hạn memory/swap phải được hỗ trợ bởi Docker Engine và nền tảng đang chạy.

Có thể dùng long syntax trong khai báo volumes:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: tmpfs
        target: /run/app-tmp
        tmpfs:
          size: 67108864
          mode: 1770
~~~

Cú pháp và các thuộc tính hỗ trợ phụ thuộc phiên bản Compose. Hãy kiểm tra bằng:

~~~bash
docker compose config
~~~

Lệnh này giúp xác nhận Compose đã phân tích cấu hình. Nó không thay thế việc kiểm tra mount và giới hạn tài nguyên sau khi container được tạo.

## 13. Bảo mật dữ liệu trong tmpfs

tmpfs thường được chọn để giảm dữ liệu tạm tồn tại trên filesystem bền vững, nhưng cần áp dụng nhiều lớp kiểm soát.

### 13.1. Giới hạn quyền truy cập

Đặt permission phù hợp cho thư mục tmpfs. Chỉ user hoặc group cần thiết mới được đọc và ghi file. Không mặc định cấp quyền rộng như 1777 cho dữ liệu nhạy cảm nếu không cần.

Ví dụ:

~~~bash
docker run --rm \
  --tmpfs /run/private:rw,noexec,nosuid,nodev,size=32m,mode=0700 \
  example/app:1.0
~~~

Mode 0700 chỉ cho owner truy cập. Cần bảo đảm owner là user chạy ứng dụng hoặc entrypoint thiết lập quyền trước khi hạ privilege.

### 13.2. Hiểu giới hạn của noexec, nosuid và nodev

- noexec hạn chế thực thi file từ mount.
- nosuid vô hiệu hóa tác động setuid/setgid.
- nodev ngăn sử dụng device node trong mount.

Các option này giảm một số rủi ro nhưng không thay thế quyền filesystem, user namespace, seccomp, capability dropping hoặc kiểm soát ứng dụng.

### 13.3. Đánh giá swap khi lưu dữ liệu nhạy cảm

Nếu dữ liệu tmpfs có thể bị swap, nội dung có thể được ghi ra thiết bị swap. Hãy kiểm tra:

- Host có bật swap hay không.
- Swap file/partition có được mã hóa không.
- Chính sách cgroup cho phép container dùng bao nhiêu swap.
- Kernel và runtime có hỗ trợ mount option noswap hay không.
- Có core dump, hibernation, VM snapshot hoặc cơ chế debug nào có thể lưu memory không.

Một số phiên bản Linux kernel hỗ trợ mount option noswap cho tmpfs. Khả năng sử dụng qua Docker phụ thuộc kernel và cách runtime truyền mount option. Không nên giả định option này có sẵn ở mọi máy; cần xác minh phiên bản và kiểm tra mount thực tế.

Nếu yêu cầu bảo mật nghiêm ngặt, phối hợp với quản trị host để thiết lập swap encryption hoặc chính sách không dùng swap cho workload phù hợp. Không chỉ dựa vào tmpfs để khẳng định dữ liệu không thể xuất hiện trên storage.

### 13.4. Xóa dữ liệu và giới hạn truy cập host

Khi tmpfs mount bị tháo, nội dung không còn được truy cập qua mount đó. Tuy nhiên, không nên xem điều này là cam kết xóa mật mã hoặc bảo đảm forensic trên mọi thiết bị. Host có quyền quản trị vẫn có thể quan sát memory, swap hoặc snapshot theo cấu hình.

Không ghi nội dung file nhạy cảm vào log, stdout/stderr hoặc trace. Các dữ liệu này có thể được thu thập và lưu trữ ở nơi khác, làm mất mục tiêu giảm lưu trữ tạm của tmpfs.

## 14. Quan sát và xử lý sự cố

### 14.1. tmpfs đầy

Kiểm tra:

~~~bash
df -h /run/app-tmp
du -sh /run/app-tmp
~~~

Tìm file lớn hoặc file cũ chưa được cleanup. Xác định ứng dụng có giữ file sau khi request hoàn thành hay không.

Biện pháp:

- Giới hạn kích thước file đầu vào.
- Giới hạn concurrency.
- Xóa file ngay sau khi xử lý.
- Đặt tmpfs-size phù hợp với workload.
- Chuyển dữ liệu lớn sang volume hoặc object storage.

### 14.2. Container bị OOM

Kiểm tra:

~~~bash
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' api-tmp
docker stats api-tmp
~~~

Sau đó xem memory cgroup, mức sử dụng tmpfs và memory của runtime. Nếu tmpfs chiếm phần lớn memory, giảm kích thước file, số request đồng thời hoặc dung lượng mount. Nếu heap/native memory là nguyên nhân, điều chỉnh ứng dụng và giới hạn container.

Không chỉ tăng --memory mà không hiểu nguyên nhân. Tăng giới hạn có thể che giấu rò rỉ memory hoặc cleanup sai.

### 14.3. Hiệu năng giảm khi host dùng swap

Kiểm tra free -h, swapon --show, host metrics và cgroup swap usage. Nếu workload liên tục swap, latency có thể tăng. Cân nhắc giảm memory pressure, giới hạn tmpfs, giảm concurrency, tăng RAM host hoặc thay đổi chính sách swap theo yêu cầu vận hành.

### 14.4. File biến mất sau restart

Nếu file nằm trong tmpfs, việc mất sau stop/start là hành vi đúng. Nếu file cần tồn tại, chuyển nó sang named volume hoặc bind mount. Không cố phục hồi file tmpfs bằng cách giữ container object vì tmpfs mount được tạo lại khi container chạy lại.

### 14.5. Permission denied

Kiểm tra user trong container, mode của mount và quyền thư mục. Nếu ứng dụng chạy non-root, mode 0700 thuộc root có thể khiến ứng dụng không truy cập được. Thiết lập owner/group và mode phù hợp trước khi chạy ứng dụng.

## 15. Bài thực hành: đo tmpfs và quan sát memory

Bài thực hành dùng Alpine để tạo tmpfs, ghi dữ liệu và quan sát mount. Cần có Docker Engine hoặc Docker Desktop đang chạy.

### 15.1. Tạo container với giới hạn tài nguyên

~~~bash
docker run -d \
  --name tmpfs-lab \
  --memory=256m \
  --memory-swap=384m \
  --mount type=tmpfs,dst=/run/lab,tmpfs-size=67108864,tmpfs-mode=1770 \
  alpine:3.20 \
  sh -c 'sleep 3600'
~~~

Container có memory limit 256 MiB và tổng memory-swap limit 384 MiB. Nếu host hỗ trợ swap theo cấu hình cgroup, phần chênh lệch tối đa là 128 MiB. tmpfs có dung lượng tối đa 64 MiB.

### 15.2. Ghi dữ liệu tạm

~~~bash
docker exec tmpfs-lab sh -c 'dd if=/dev/zero of=/run/lab/sample.bin bs=1M count=16'
~~~

Kiểm tra dung lượng mount:

~~~bash
docker exec tmpfs-lab df -h /run/lab
docker exec tmpfs-lab du -sh /run/lab
~~~

Theo dõi container:

~~~bash
docker stats tmpfs-lab
~~~

Nếu cgroup v2 được hiển thị trong container, đọc thêm:

~~~bash
docker exec tmpfs-lab sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.max'
docker exec tmpfs-lab sh -c 'cat /sys/fs/cgroup/memory.swap.current; cat /sys/fs/cgroup/memory.swap.max'
~~~

Các file cgroup có thể không xuất hiện hoặc bị giới hạn quyền tùy cấu hình runtime. Khi đó, quan sát từ host bằng công cụ quản trị phù hợp.

### 15.3. Kiểm tra vòng đời tmpfs

Dừng và khởi động lại container:

~~~bash
docker stop tmpfs-lab
docker start tmpfs-lab
~~~

Kiểm tra:

~~~bash
docker exec tmpfs-lab ls -la /run/lab
~~~

File sample.bin không còn vì tmpfs mount đã được tạo lại rỗng.

### 15.4. Dọn tài nguyên

~~~bash
docker rm -f tmpfs-lab
~~~

Không có named volume cần xóa. Nếu bài thực hành dùng thêm volume để so sánh, hãy xóa volume riêng sau khi xác nhận dữ liệu không còn cần thiết.

## 16. Quy trình chọn tmpfs và swap

Khi thiết kế ứng dụng, thực hiện theo trình tự:

1. Xác định file nào thực sự tạm thời và có thể mất khi container dừng.
2. Xác định dung lượng tối đa, số file đồng thời và thời gian tồn tại.
3. Chọn đường dẫn mount, user/group và permission.
4. Đặt tmpfs-size rõ ràng, không dựa vào mặc định.
5. Ước lượng memory peak của ứng dụng, tmpfs và các thành phần khác.
6. Đặt memory limit đủ headroom cho tải đỉnh.
7. Xác định chính sách swap của host và cgroup.
8. Nếu dữ liệu nhạy cảm, đánh giá swap encryption hoặc khả năng dùng noswap.
9. Thử nghiệm tmpfs đầy, memory pressure, OOM và restart.
10. Theo dõi memory usage, swap usage và dung lượng mount trong vận hành.

Một quyết định đúng phải cân bằng tốc độ truy cập, độ bền dữ liệu, dung lượng memory, khả năng phục hồi và yêu cầu bảo mật.

## 17. Checklist sử dụng tmpfs

- [ ] Dữ liệu được chọn là dữ liệu tạm và có thể mất khi container dừng.
- [ ] Database, upload, log cần giữ và backup không nằm duy nhất trong tmpfs.
- [ ] Đã chọn đường dẫn mount và permission phù hợp với user ứng dụng.
- [ ] Đã đặt tmpfs-size tường minh.
- [ ] Đã hiểu tmpfs-size là giới hạn dung lượng mount, không phải RAM được cấp trước.
- [ ] Đã tính tmpfs usage vào memory budget của container.
- [ ] Đã đặt memory limit và swap limit theo khả năng của host/runtime.
- [ ] Đã hiểu --memory-swap là tổng memory cộng swap.
- [ ] Đã kiểm tra host swap và chính sách mã hóa nếu dữ liệu nhạy cảm.
- [ ] Đã cân nhắc noexec, nosuid, nodev khi phù hợp.
- [ ] Có cơ chế cleanup file tạm và giới hạn concurrency.
- [ ] Đã thử nghiệm mount đầy và tình huống container OOM.
- [ ] Đã xác nhận dữ liệu tmpfs mất sau stop/start như thiết kế.
- [ ] Có metric hoặc quy trình theo dõi memory, swap và tmpfs usage.

## 18. Kết luận

tmpfs cung cấp filesystem tạm trong bộ nhớ, phù hợp với file trung gian, cache ngắn hạn, socket và dữ liệu chỉ cần trong thời gian container hoạt động. Nội dung tmpfs mất khi container dừng, vì vậy dữ liệu cần tồn tại qua lần thay thế phải được chuyển sang named volume, bind mount hoặc storage bên ngoài.

Khi sử dụng tmpfs, cần phân biệt giới hạn dung lượng mount với memory limit và swap limit của container. Dữ liệu tmpfs tiêu thụ memory và có thể bị swap trên Linux nếu host cho phép. --memory-swap biểu thị tổng memory cộng swap, vì vậy phải đọc đúng ý nghĩa khi đặt ngân sách. Với dữ liệu nhạy cảm, đánh giá thêm swap encryption, mount option và quyền truy cập host. Đặt giới hạn rõ ràng, đo tải đỉnh và thử nghiệm OOM giúp tmpfs trở thành vùng lưu trữ tạm có kiểm soát thay vì nguồn gây cạn memory ngoài dự kiến.
