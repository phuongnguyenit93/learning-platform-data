# Đo tác động của giới hạn CPU, bộ nhớ và I/O trong môi trường cách ly

Khi triển khai một dịch vụ trong container, ta có thể giới hạn số CPU mà tiến trình được dùng, lượng bộ nhớ tối đa và tốc độ đọc/ghi đĩa. Các giới hạn này giúp nhiều workload cùng chia sẻ một máy chủ mà không để một workload chiếm hết tài nguyên. Tuy nhiên, đặt giới hạn mới chỉ là bước cấu hình. Muốn biết giới hạn ảnh hưởng đến thông lượng, độ trễ và độ ổn định ra sao, ta cần đo trong những điều kiện có thể so sánh.

Bài thực hành này xây dựng một thí nghiệm có đối chứng: chạy cùng một workload ở cấu hình cơ sở, lần lượt áp giới hạn CPU, bộ nhớ và I/O, sau đó kết hợp các giới hạn để quan sát sự thay đổi của nút thắt cổ chai. Nội dung nằm trong phạm vi thực hành tích hợp của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, kết nối cơ chế CPU, phân cấp bộ nhớ, thiết bị lưu trữ, hệ điều hành và môi trường cách ly.

Sau bài học, người học có thể:

- Giải thích cách giới hạn CPU, bộ nhớ và I/O tác động đến tiến trình trong container.
- Thiết kế phép đo có cấu hình cơ sở và chỉ thay đổi một yếu tố mỗi lần.
- Thu thập thông lượng, độ trễ, mức sử dụng tài nguyên và các bộ đếm throttling/OOM.
- Đọc kết quả để xác định tài nguyên đang giới hạn workload và đề xuất cấu hình phù hợp.

## 1. Môi trường cách ly và giới hạn tài nguyên

Container thường dùng các namespace để tạo góc nhìn riêng về tiến trình, mạng, mount và một số tài nguyên hệ thống. Việc giới hạn và kế toán tài nguyên trên Linux thường dựa vào **cgroups**. Các container vẫn dùng chung kernel của máy chủ; vì vậy, container không phải một máy tính có CPU, RAM hay thiết bị vật lý riêng.

Ba nhóm giới hạn trong bài có cách tác động khác nhau:

| Tài nguyên | Cơ chế thường gặp | Tác động cần quan sát |
|---|---|---|
| CPU | Quota/period, chẳng hạn Docker `--cpus`; cgroup v2 biểu diễn bằng `cpu.max` | Tiến trình có thể bị throttling khi dùng hết quota trong một chu kỳ. Thông lượng giảm hoặc độ trễ tăng khi workload cần nhiều CPU hơn mức được cấp. |
| Bộ nhớ | Giới hạn cứng, chẳng hạn Docker `--memory`; cgroup v2 dùng `memory.max` | Kernel có thể thu hồi cache, gây áp lực cấp phát hoặc kích hoạt OOM killer khi vượt giới hạn. Tiến trình có thể chậm, thất bại hoặc bị kết thúc. |
| I/O khối | Giới hạn băng thông/IOPS theo thiết bị, chẳng hạn Docker `--device-read-bps` và `--device-write-bps`; cgroup v2 dùng `io.max` | Yêu cầu đọc/ghi phải chờ lâu hơn khi chạm trần. Thông lượng có thể bị giới hạn và độ trễ I/O tăng. |

Không phải mọi tùy chọn đều đặt ra một mức trần tuyệt đối. Ví dụ, `--cpu-shares` và `--blkio-weight` là trọng số chia sẻ tương đối khi có cạnh tranh; chúng không tương đương với quota CPU hoặc giới hạn băng thông I/O cố định. Khi thiết kế thí nghiệm, cần ghi rõ đang kiểm tra loại giới hạn nào.

## 2. Chọn chỉ số đo

Một con số đơn lẻ hiếm khi mô tả đầy đủ hiệu năng. Hãy chọn chỉ số phù hợp với mục tiêu của workload và ghi nhận cả kết quả ứng dụng lẫn trạng thái tài nguyên.

| Nhóm | Chỉ số ứng dụng | Chỉ số hệ thống hỗ trợ giải thích |
|---|---|---|
| CPU | Số tác vụ/giây, số phép tính hoàn tất, thời gian xử lý và độ trễ p95 | CPU usage, số chu kỳ bị throttling và thời gian bị throttling |
| Bộ nhớ | Thời gian xử lý, số tác vụ thất bại, độ trễ khi tải tăng | Bộ nhớ hiện tại/đỉnh, page fault, sự kiện `high`, `max`, `oom`, `oom_kill` |
| I/O | MB/s, IOPS, thời gian hoàn tất và độ trễ p50/p95/p99 | Byte đọc/ghi, số thao tác đọc/ghi, hàng đợi và mức bận của thiết bị |

Hai phép so sánh hữu ích là:

- **Mức giảm thông lượng** = `(1 - thông_lượng_có_giới_hạn / thông_lượng_cơ_sở) × 100%`.
- **Hệ số tăng độ trễ** = `độ_trễ_có_giới_hạn / độ_trễ_cơ_sở`, với cùng phân vị, chẳng hạn p95.

Ví dụ, nếu thông lượng giảm từ 400 xuống 300 yêu cầu/giây thì mức giảm là 25%. Nếu độ trễ p95 tăng từ 40 ms lên 60 ms thì hệ số tăng là 1,5 lần. Luôn so sánh cùng workload, cùng kích thước dữ liệu và cùng cách tính chỉ số.

## 3. Thiết kế thí nghiệm có đối chứng

Trước khi chạy, hãy xác định câu hỏi cụ thể. Chẳng hạn: “Khi giới hạn container ở một CPU, thông lượng của workload tính toán giảm bao nhiêu?” hoặc “Giới hạn ghi đĩa ở 10 MB/s làm độ trễ p95 tăng thế nào?”. Một câu hỏi rõ giúp chọn đúng chỉ số và tránh thu thập dữ liệu không liên quan.

Thực hiện theo thứ tự sau:

1. **Cấu hình cơ sở:** chạy workload khi chưa đặt giới hạn đang được khảo sát. Ghi lại cấu hình máy chủ, phiên bản công cụ, dữ liệu đầu vào và kết quả.
2. **Thay đổi một yếu tố:** chỉ đặt giới hạn CPU, bộ nhớ hoặc I/O; giữ các điều kiện còn lại như cấu hình cơ sở.
3. **Lặp lại:** chạy mỗi cấu hình ít nhất ba lần sau một lượt làm nóng nếu workload có cache hoặc thời gian khởi động. Dùng trung vị để giảm ảnh hưởng của dao động ngẫu nhiên; giữ lại các lần chạy bất thường để điều tra.
4. **Kết hợp giới hạn:** sau khi hiểu từng yếu tố riêng lẻ, chạy cấu hình kết hợp để quan sát tương tác giữa CPU, bộ nhớ và I/O.
5. **Kiểm tra máy chủ:** ghi nhận tải của máy chủ trong suốt phép đo. Nếu workload khác cùng cạnh tranh tài nguyên, kết quả có thể phản ánh tải nền thay vì giới hạn đang thử nghiệm.

Giữ nguyên số luồng, kích thước dữ liệu, thuật toán, thời gian chạy và phiên bản chương trình giữa các lần đo. Nếu có thể, đổi thứ tự các cấu hình giữa các lượt thử để giảm ảnh hưởng của nhiệt độ CPU, cache hoặc tải nền tăng dần. Không chạy bài kiểm tra ghi đĩa trên dữ liệu quan trọng; hãy dùng thư mục thử nghiệm riêng.

## 4. Thực hành với container

Ví dụ dưới đây dùng Docker trên máy chủ Linux và một image phòng thí nghiệm đã cài `stress-ng`, `fio` cùng các tiện ích quan sát. Thay `my-lab-image` bằng image thực tế có các công cụ đó. Các lệnh dùng cú pháp Bash; trên Docker Desktop hoặc môi trường khác, đường dẫn bind mount và thiết bị lưu trữ có thể khác.

### 4.1. Đo tác động của giới hạn CPU

`--cpus=1.0` giới hạn container ở mức tương đương một CPU trong dài hạn. Workload bên dưới tạo bốn worker tính toán để có thể quan sát việc phân phối quota.

```bash
docker run --rm --name cpu-limited --cpus=1.0 --memory=1g --memory-swap=1g my-lab-image stress-ng --cpu 4 --timeout 60s --metrics-brief
```

Chạy lại cùng lệnh nhưng bỏ `--cpus=1.0` để tạo cấu hình cơ sở; giữ nguyên giới hạn bộ nhớ trong cả hai lần. So sánh số thao tác hoàn tất, thời gian chạy và thông tin throttling. Nếu bỏ mọi giới hạn cùng lúc, ta sẽ không biết thay đổi nào gây ra khác biệt.

Trong khi container còn chạy, mở terminal khác và dùng:

```bash
docker stats cpu-limited
docker exec cpu-limited sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
```

Trên hệ thống cgroup v2, `cpu.max` cho biết quota và chu kỳ; `cpu.stat` có các bộ đếm như `nr_periods`, `nr_throttled` và `throttled_usec`. Nếu `nr_throttled` tăng trong lúc workload bão hòa CPU, đó là dấu hiệu quota đang giới hạn thời gian chạy. Tên file và vị trí có thể khác trên cgroup v1 hoặc khi container không được mount đầy đủ các controller.

### 4.2. Đo tác động của giới hạn bộ nhớ

Giới hạn `--memory` đặt trần bộ nhớ của container. Có thể dùng workload cấp phát bộ nhớ với kích thước cố định để so sánh giữa hai mức trần. Ví dụ sau dùng trần 512 MiB và yêu cầu một worker cấp phát 384 MiB:

```bash
docker run --rm --name memory-limited --memory=512m --memory-swap=512m my-lab-image stress-ng --vm 1 --vm-bytes 384M --timeout 60s --metrics-brief
```

`--memory-swap` bằng `--memory` trong ví dụ này để không cấp thêm dung lượng swap cho container trên Docker Linux. Chạy lại với trần bộ nhớ cao hơn để so sánh. Khi muốn khảo sát tình huống vượt giới hạn, hãy giảm trần trong một container dùng riêng cho thí nghiệm và chấp nhận rằng tiến trình có thể bị OOM killer kết thúc. Không thực hiện phép thử gây OOM trên dịch vụ hoặc máy chủ đang phục vụ người dùng.

Quan sát trong lúc chạy:

```bash
docker stats memory-limited
docker exec memory-limited sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.peak; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.events'
```

`memory.current` là lượng bộ nhớ hiện dùng, `memory.peak` ghi nhận mức đỉnh nếu kernel cung cấp file này, và `memory.max` là trần cứng trên cgroup v2. Trong `memory.events`, bộ đếm `high`, `max`, `oom` và `oom_kill` giúp phân biệt áp lực bộ nhớ với việc tiến trình thực sự bị kết thúc. Số bộ nhớ hiển thị trong `docker stats` có thể tính cả cache theo cách riêng của nền tảng; hãy dùng cùng một nguồn đo khi so sánh.

### 4.3. Đo tác động của giới hạn I/O

Đo I/O cần một thư mục thử nghiệm nằm trên thiết bị khối mà ta muốn khảo sát. Trên máy chủ Linux, xác định thiết bị chứa thư mục đó bằng:

```bash
mkdir -p ./data
findmnt -no SOURCE --target ./data
lsblk -o NAME,TYPE,SIZE,MOUNTPOINTS
```

Trong lệnh Docker sau, thay `/dev/sdX` bằng thiết bị khối phù hợp trên máy chủ. `--device-write-bps` đặt giới hạn tốc độ ghi; workload `fio` ghi vào một file thử nghiệm trong thư mục bind mount:

```bash
docker run --rm --name io-limited --device-write-bps /dev/sdX:10mb --mount type=bind,src="$PWD/data",dst=/data my-lab-image fio --name=randwrite --filename=/data/fio-test.bin --size=512M --rw=randwrite --bs=4k --ioengine=libaio --iodepth=16 --direct=1 --time_based --runtime=60 --group_reporting
```

Chạy lại cùng workload nhưng bỏ `--device-write-bps` để lấy kết quả cơ sở. So sánh băng thông ghi, IOPS và độ trễ. Nếu cần khảo sát đọc, đổi workload sang `--rw=randread` và dùng `--device-read-bps`. Có thể đặt cả hai giới hạn khi mục tiêu là kiểm tra tải hỗn hợp.

Giới hạn theo thiết bị chỉ có ý nghĩa khi đường dẫn dữ liệu thực sự đi qua thiết bị được chỉ định và hệ thống lưu trữ hỗ trợ cơ chế điều khiển đó. Với overlay filesystem, mạng lưu trữ, Docker Desktop hoặc một số thiết bị ảo, kết quả có thể khác dự kiến. Hãy kiểm tra thiết bị backing của thư mục và xác nhận bộ đếm I/O thay đổi. File `fio-test.bin` là dữ liệu thử nghiệm; xóa file này sau khi hoàn tất nếu không cần giữ kết quả.

### 4.4. Quan sát cgroup và kết quả ứng dụng

Trong lúc mỗi container chạy, ghi lại số liệu từ `docker stats` và công cụ benchmark. Trên cgroup v2, các file thường hữu ích gồm:

| File | Ý nghĩa |
|---|---|
| `cpu.max`, `cpu.stat` | Quota CPU và số liệu throttling |
| `memory.current`, `memory.max`, `memory.events` | Mức dùng, giới hạn và sự kiện áp lực/OOM của bộ nhớ |
| `io.stat` | Byte và số thao tác đọc/ghi theo thiết bị |

Có thể đọc `io.stat` khi container đang chạy bằng `docker exec <ten-container> cat /sys/fs/cgroup/io.stat`. Đối chiếu số liệu cgroup với kết quả của workload: bộ đếm tài nguyên giải thích vì sao thông lượng hoặc độ trễ thay đổi, còn benchmark cho biết thay đổi đó ảnh hưởng đến công việc thực tế đến mức nào.

## 5. Diễn giải kết quả

**CPU:** nếu thông lượng giảm khi đặt quota và `nr_throttled` tăng, workload có khả năng bị giới hạn CPU. Nếu CPU usage thấp và không có throttling, nguyên nhân có thể nằm ở chờ I/O, khóa đồng bộ, dữ liệu đầu vào hoặc một tài nguyên khác. Không kết luận CPU là nút thắt chỉ dựa trên phần trăm sử dụng.

**Bộ nhớ:** nếu `memory.current` tiến sát `memory.max`, bộ đếm `high` hoặc `max` tăng, thời gian xử lý có thể tăng do kernel thu hồi bộ nhớ hoặc tiến trình phải chờ cấp phát. Nếu `oom` hay `oom_kill` tăng, cần kiểm tra tiến trình và workload đã bị kết thúc hay chưa. Một lần chạy bị OOM không có thông lượng hợp lệ để so sánh như một lần chạy hoàn tất bình thường.

**I/O:** khi băng thông ghi tiến gần mức giới hạn và độ trễ tăng, giới hạn I/O có thể đang chi phối workload. Nếu băng thông thấp hơn nhiều mức trần nhưng độ trễ vẫn cao, hãy kiểm tra hàng đợi, kích thước khối, độ sâu I/O, cache, filesystem và tải của thiết bị. Mức bận thiết bị cao cũng cần được xem cùng với IOPS và độ trễ; một chỉ số riêng lẻ chưa đủ để xác định nguyên nhân.

**Khi kết hợp:** giới hạn này có thể làm lộ ra giới hạn khác. Ví dụ, giảm bộ nhớ có thể làm tăng đọc dữ liệu từ đĩa do cache nhỏ hơn; giới hạn I/O sau đó làm độ trễ tăng mạnh. CPU có thể giảm mức sử dụng vì tiến trình phải chờ I/O. Vì vậy, hãy dùng phép đo từng yếu tố để giải thích kết quả kết hợp, rồi kiểm tra lại giả thuyết bằng một cấu hình thay đổi có chủ đích.

## 6. Ghi nhận và báo cáo

Một bảng kết quả nên lưu cấu hình, số lần chạy và các chỉ số cùng đơn vị. Mẫu dưới đây có thể dùng trực tiếp trong báo cáo:

| Cấu hình | Giới hạn được thử | Thông lượng (tác vụ/s hoặc IOPS) | Độ trễ p95 (ms) | CPU throttling | Bộ nhớ đỉnh | OOM | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| Cơ sở | Không đặt giới hạn đang khảo sát |  |  |  |  |  |  |
| CPU | 1 CPU |  |  |  |  |  |  |
| Bộ nhớ | 512 MiB |  |  |  |  |  |  |
| I/O | Ghi 10 MB/s |  |  |  |  |  |  |
| Kết hợp | CPU, bộ nhớ và I/O |  |  |  |  |  |  |

Trong phần nhận xét, trả lời ba câu hỏi: giới hạn nào làm thay đổi kết quả nhiều nhất; bằng chứng hệ thống nào hỗ trợ kết luận; và cấu hình nào đáp ứng mục tiêu hiệu năng với mức tài nguyên chấp nhận được. Nếu một lần chạy bị lỗi, ghi rõ lỗi và không gộp nó vào trung bình của các lần chạy thành công.

## 7. Những sai lệch thường gặp

- **Thay nhiều tham số cùng lúc:** không thể quy kết nguyên nhân. Hãy đo từng giới hạn riêng trước khi kết hợp.
- **Nhầm trọng số với giới hạn cứng:** CPU shares hoặc I/O weight chỉ phân chia tương đối khi có cạnh tranh; quota và giới hạn băng thông mới đặt trần cụ thể.
- **Dùng sai thiết bị I/O:** đường dẫn bind mount có thể nằm trên thiết bị khác với thiết bị được giới hạn. Xác minh bằng `findmnt` và `lsblk`.
- **Bỏ qua cache:** cache filesystem và cache thiết bị có thể làm số liệu đọc/ghi khác với truy cập vật lý. Dùng cùng chế độ đo, ghi rõ có dùng direct I/O hay không.
- **Không theo dõi tải nền:** tiến trình khác, tác vụ sao lưu, cập nhật hoặc hoạt động của máy ảo có thể làm kết quả dao động.
- **Đọc một mẫu duy nhất:** kết quả tức thời dễ bị nhiễu. Hãy lặp lại, dùng cùng khoảng thời gian đo và báo cáo trung vị cùng độ phân tán khi cần.
- **Coi container là máy độc lập:** container vẫn chia sẻ kernel và thiết bị với máy chủ. Giới hạn cgroup không loại bỏ ảnh hưởng từ tải nền hoặc cấu hình phần cứng.

## 8. Câu hỏi tự kiểm tra

1. Vì sao cần chạy cấu hình cơ sở trước khi đặt giới hạn CPU, bộ nhớ hoặc I/O?
2. `--cpus=1.0` khác `--cpu-shares` ở điểm nào khi máy chủ có nhiều container cùng hoạt động?
3. Những bộ đếm nào trong `memory.events` cho biết container đã gặp OOM?
4. Vì sao giới hạn ghi I/O không tạo ra kết quả đáng tin cậy nếu file thử nghiệm nằm trên thiết bị khác?
5. Một workload có CPU usage thấp nhưng độ trễ cao. Em sẽ kiểm tra những chỉ số nào để xác định nó đang chờ bộ nhớ, I/O hay khóa đồng bộ?

Khi đánh giá một môi trường cách ly, hãy liên hệ giới hạn cấu hình với số liệu thực tế của ứng dụng. Một giới hạn phù hợp là giới hạn vẫn bảo đảm workload hoàn thành ổn định trong mục tiêu thông lượng và độ trễ đã đặt ra, đồng thời sử dụng tài nguyên của máy chủ một cách có kiểm soát.
