# Ngân sách dung lượng, inode và tốc độ I/O của đĩa

## Mục tiêu

Đĩa có thể hết tài nguyên theo nhiều cách khác nhau. Một filesystem có thể còn nhiều byte trống nhưng đã hết inode; volume có thể còn dung lượng nhưng I/O bị giới hạn bởi IOPS, băng thông hoặc độ trễ; container có thể chạm quota ephemeral storage dù máy host vẫn còn chỗ. Vì vậy, quản lý đĩa cần một ngân sách riêng cho dung lượng, số file và tốc độ đọc/ghi.

Ngân sách tốt giúp hệ thống biết mình có thể ghi thêm bao nhiêu dữ liệu, giữ bao nhiêu file đồng thời, chịu được burst trong bao lâu và phải cảnh báo trước khi dịch vụ không thể tạo file, ghi log hoặc hoàn tất transaction.

Sau bài học, người học có thể:

- Phân biệt dung lượng byte, inode, quota và năng lực I/O.
- Tính headroom và thời gian dự kiến chạm ngưỡng đầy.
- Ước lượng số inode cần cho file dữ liệu, log và file tạm.
- Lập ngân sách IOPS, throughput, latency và queue depth.
- Hiểu tác động của log retention, temp files, sparse files và memory mapping.
- Đặt giới hạn cho workload trong container và trên volume dùng chung.
- Theo dõi metric và điều tra tình trạng disk full hoặc disk contention.

Các ví dụ lệnh dùng Linux trừ khi ghi rõ Windows. Các ngưỡng phần trăm trong ví dụ là chính sách minh họa; phải thay bằng số đo, SLA và giới hạn thực tế của filesystem, volume hoặc nền tảng triển khai.

## 1. Bốn giới hạn đĩa cần quản lý

Không nên gộp mọi vấn đề đĩa thành một metric “disk usage”. Một workload có thể bị giới hạn bởi một trong các yếu tố sau:

| Tài nguyên | Đơn vị thường dùng | Khi cạn hoặc quá tải |
| --- | --- | --- |
| Dung lượng lưu trữ | byte, KiB, MiB, GiB | Không thể tạo hoặc mở rộng file; ghi dữ liệu thất bại |
| Inode | số inode còn trống | Không thể tạo thêm file hoặc thư mục dù vẫn còn byte |
| IOPS | operations/second | Nhiều thao tác đọc/ghi nhỏ bị chậm hoặc xếp hàng |
| Throughput | byte/second | Truyền file lớn hoặc ghi tuần tự bị giới hạn |

Latency và queue depth là các chỉ số vận hành quan trọng để hiểu I/O:

- **Latency** là thời gian một thao tác I/O hoàn tất.
- **Queue depth** là số thao tác đang chờ hoặc đang được thiết bị xử lý.
- **Utilization** phản ánh mức bận của thiết bị theo cách đo của nền tảng; không phải lúc nào 100% cũng có cùng ý nghĩa trên HDD, SSD, NVMe hoặc storage network.

Ngoài ra, quota theo user, project, container hoặc volume có thể giới hạn một workload trước khi filesystem hoặc thiết bị vật lý hết tài nguyên.

## 2. Dung lượng vật lý và dung lượng thực sự được phép dùng

Một volume có thể quảng cáo tổng dung lượng lớn hơn phần ứng dụng được phép sử dụng. Cần phân biệt:

- **Capacity**: dung lượng tổng mà filesystem hoặc volume báo cáo.
- **Used**: dung lượng đã được cấp phát.
- **Available**: dung lượng hiện có thể cấp cho user hoặc workload đang xét.
- **Reserved space**: phần dành cho filesystem, quản trị hoặc workload đặc quyền.
- **Quota**: giới hạn áp dụng cho một user, project, directory hoặc container.

Trên Linux, xem dung lượng và inode:

~~~bash
df -hT /data
df -B1 /data
df -i /data
~~~

df -hT hiển thị loại filesystem cùng dung lượng dễ đọc; df -B1 hiển thị theo byte; df -i hiển thị tình trạng inode. Dùng đúng mount point mà ứng dụng thực sự ghi dữ liệu.

Không lấy tổng capacity làm ngân sách của ứng dụng. Nếu df cho thấy Available là 80 GiB, đó mới là phần còn lại để phân bổ cho workload thông thường tại thời điểm đo, trước khi tính headroom vận hành mà ta muốn giữ lại.

### Reserved blocks

Một số filesystem, chẳng hạn ext-family, có thể dành một phần block cho mục đích quản trị hoặc user đặc quyền. Vì vậy, Available mà user thường thấy có thể nhỏ hơn phần chưa dùng tính từ Capacity và Used.

Khi lập ngân sách, sử dụng Available của workload thực tế và xác định rõ quota/reserve áp dụng. Không trừ cùng một phần reserved space hai lần.

### Quota có thể là giới hạn sớm nhất

Một thư mục nằm trên volume còn nhiều chỗ nhưng user sở hữu thư mục đã chạm quota thì thao tác ghi vẫn có thể thất bại. Tương tự, container có thể bị giới hạn ephemeral storage riêng.

Kiểm tra cả:

- Filesystem và mount point.
- User/project quota nếu được bật.
- Giới hạn volume của nền tảng cloud.
- Giới hạn ephemeral storage của container hoặc pod.
- Giới hạn riêng cho thư mục dữ liệu, log hoặc temp.

## 3. Xây dựng ngân sách byte

Ngân sách dung lượng bắt đầu bằng việc chia dung lượng cho các nhóm dữ liệu có vòng đời khác nhau:

| Nhóm | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| Dữ liệu chính | record, blob, index | Growth budget, retention, quota |
| Log | application log, audit log | Rotation, retention, compression |
| File tạm | upload staging, export, sort spill | Giới hạn đồng thời, TTL, cleanup |
| Dữ liệu phục hồi | checkpoint, journal, snapshot | Chính sách giữ bản gần nhất |
| File ánh xạ | file database hoặc index được mmap | Theo dõi kích thước file và page cache |
| Dữ liệu vận hành | dump, trace, diagnostic bundle | Giới hạn kích thước và thời gian lưu |

Một ngân sách nên có:

1. Phần dung lượng đã sử dụng bởi dữ liệu hiện tại.
2. Phần tăng trưởng dự kiến trong chu kỳ kế hoạch.
3. Đỉnh phát sinh file tạm, compaction, export hoặc backup.
4. Dung lượng dành cho log và dữ liệu phục hồi.
5. Headroom không được sử dụng trong điều kiện bình thường.

Không để mọi nhóm dùng chung một con số “còn trống”. Khi temp files hoặc log tăng bất thường, cần biết nhóm nào đang tiêu thụ ngân sách và ai chịu trách nhiệm giảm tải.

### Ví dụ ngân sách cho một volume

Giả sử volume có 200 GiB Available tại thời điểm lập kế hoạch. Nhóm vận hành muốn giữ lại 30 GiB làm headroom. Phần còn lại có thể phân bổ:

| Hạng mục | Ngân sách minh họa |
| --- | ---: |
| Tăng trưởng dữ liệu chính | 90 GiB |
| Log trong retention window | 25 GiB |
| Temp/export peak | 20 GiB |
| Checkpoint và file phục hồi | 15 GiB |
| Headroom vận hành | 30 GiB |
| Phần chưa phân bổ | 20 GiB |

Đây là một kế hoạch phân bổ, không phải cách tính lại df. Khi một nhóm tăng vượt ngân sách, cần giảm retention, giới hạn tốc độ ghi, mở rộng volume hoặc chuyển dữ liệu theo chính sách.

## 4. Headroom và thời gian dự kiến chạm ngưỡng đầy

Một filesystem không nên được vận hành sát 100% dung lượng. Cần headroom để hấp thụ burst, log đột biến, file tạm, compaction, cập nhật metadata và hoạt động phục hồi.

Định nghĩa:

- A: Available hiện tại theo góc nhìn của workload.
- R: dung lượng tối thiểu muốn giữ làm reserve/headroom.
- G: tốc độ tăng ròng của dung lượng sử dụng, tính theo byte mỗi đơn vị thời gian.

Thời gian dự kiến chạm ngưỡng reserve:

\[
T_{\text{reserve}} = \frac{A - R}{G}
\]

Công thức chỉ có ý nghĩa khi A lớn hơn R và G dương. Đây là dự báo tuyến tính; nó không dự đoán burst, retention thay đổi, compaction hoặc tăng trưởng phi tuyến.

### Ví dụ

Volume đang có 120 GiB Available, chính sách yêu cầu giữ 30 GiB. Mức tăng ròng quan sát được là 3 GiB/ngày:

\[
T_{\text{reserve}} = \frac{120 - 30}{3} = 30 \text{ ngày}
\]

Nếu chu kỳ mua thêm dung lượng hoặc dọn dữ liệu cần 14 ngày, 30 ngày có thể là thời gian đủ nhưng phải tính thêm độ bất định và burst. Cảnh báo nên kích hoạt trước khi còn ít thời gian hơn lead time xử lý.

### Dùng tốc độ tăng ròng, không chỉ lấy một mẫu

Đo dung lượng định kỳ và tính xu hướng theo nhiều cửa sổ:

- Ngắn hạn để phát hiện burst.
- Trung hạn để dự báo retention và tăng trưởng bình thường.
- Dài hạn để lập kế hoạch capacity.

Nếu dữ liệu tăng theo chu kỳ, ví dụ batch cuối ngày hoặc cuối tháng, cần so sánh các thời điểm tương ứng. Một phép đo ngay sau cleanup có thể đánh giá thấp peak cần chịu trong kỳ tiếp theo.

## 5. Ngân sách inode

Inode là cấu trúc metadata filesystem đại diện cho file hoặc thư mục. Inode không phải số byte của file. Một file rất nhỏ thường vẫn cần một inode; vì vậy workload tạo hàng triệu file nhỏ có thể hết inode trước khi hết dung lượng.

Kiểm tra:

~~~bash
df -i /data
~~~

Theo dõi cả inode đã dùng, inode còn trống và tốc độ tăng inode. Đừng suy luận inode từ tổng dung lượng byte.

### Ước lượng nhu cầu inode

Có thể chia inode theo nhóm:

- File dữ liệu hiện hành.
- File log theo rotation.
- File tạm đang hoạt động.
- File tạm bị bỏ sót sau crash.
- Thư mục con và metadata do ứng dụng tạo.
- File staging, multipart upload hoặc cache.

Ước lượng peak:

\[
I_{\text{peak}} =
I_{\text{persistent}} +
I_{\text{logs}} +
I_{\text{temp peak}} +
I_{\text{directories}} +
I_{\text{reserve}}
\]

Với temp files, có thể ước lượng số file đồng thời theo Little's Law:

\[
N_{\text{temp}} \approx \lambda \times W
\]

Trong đó λ là tốc độ tạo file (file/giây) và W là thời gian tồn tại trung bình (giây). Cần cộng thêm burst, file tạo theo batch và file còn sót sau lỗi.

### Ví dụ

Một dịch vụ tạo trung bình 8 file tạm mỗi giây; mỗi file tồn tại trung bình 40 giây:

\[
N_{\text{temp}} \approx 8 \times 40 = 320 \text{ file}
\]

Nếu một batch lớn có thể tạo thêm 2.000 file cùng lúc, ngân sách temp phải tính theo peak đó thay vì chỉ dùng trung bình 320.

### Những điểm cần nhớ

- Một file thường tiêu thụ một inode, bất kể file có kích thước nhỏ hay lớn.
- Hard link tạo thêm directory entry nhưng vẫn tham chiếu cùng inode.
- Một thư mục cũng cần inode và có thể cần block để lưu các directory entry.
- Filesystem khác nhau có chính sách cấp phát inode khác nhau; một số filesystem cấp phát inode động.
- Quota có thể giới hạn số inode riêng cho user hoặc project.

Đừng giả định mọi filesystem có cùng tỷ lệ inode/byte. Kiểm tra df -i, loại filesystem và quota thực tế.

## 6. Phát hiện inode pressure và file nhỏ bất thường

Khi inode usage tăng nhanh, cần xác định loại file và thư mục tạo ra chúng:

~~~bash
find /data -xdev -type f | wc -l
find /data -xdev -type f -printf '%h\n' | sort | uniq -c | sort -nr | head
~~~

Các lệnh này đếm file và xếp hạng thư mục theo số entry trong cây được phép truy cập. Với cây rất lớn, chúng có thể tạo thêm I/O metadata và mất thời gian; chạy có kiểm soát, tránh lặp liên tục trên production.

Một số nguyên nhân phổ biến:

- Mỗi request tạo một file cache riêng và không có eviction.
- Log rotation tạo nhiều file nhỏ nhưng retention không xóa.
- Multipart upload hoặc staging tạo nhiều fragment.
- Retry tạo file mới mà không dọn file của lần trước.
- Job crash trước khi xóa file tạm.
- Thư mục chứa một lượng lớn file một entry-per-record.

Giải pháp thường là gộp dữ liệu nhỏ, giới hạn số file, dùng retention/TTL, dọn file tạm theo owner và đặt quota. Xóa file không còn cần phải có kiểm tra ownership để tránh xóa dữ liệu của process khác.

## 7. Dung lượng được cấp phát và dung lượng logic của file

Kích thước logic của file có thể khác dung lượng block thực tế được cấp phát.

Các trường hợp thường gặp:

- Sparse file có vùng chưa được cấp phát block dù offset logic lớn.
- File nén hoặc deduplicated có mức tiêu thụ vật lý khác kích thước logic.
- Hard link có nhiều tên nhưng dữ liệu chỉ được cấp phát một lần.
- Filesystem snapshot hoặc copy-on-write có thể giữ block cũ sau khi file bị thay đổi/xóa.
- Metadata, journal và reserved space cũng tiêu thụ dung lượng.

Trên Linux:

~~~bash
du -sh /data
du -sh --apparent-size /data
df -h /data
~~~

du thường tổng hợp block được cấp phát cho các file mà nó có thể truy cập; --apparent-size tổng hợp kích thước logic. df báo mức sử dụng của filesystem. Các con số có thể khác nhau do sparse files, file đã xóa nhưng còn mở, hard link, snapshot, quyền truy cập hoặc mount point lồng nhau.

Khi cần điều tra, không kết luận disk leak chỉ từ một phép so sánh du và df; hãy kiểm tra các nguyên nhân trên và đúng filesystem.

### File đã xóa nhưng vẫn đang mở

Process có thể tiếp tục giữ block của một file sau khi tên file đã bị xóa, nếu vẫn còn file descriptor mở. du không còn thấy đường dẫn đó nhưng df vẫn tính dung lượng đã cấp phát.

Trên Linux, có thể tìm file đã unlink nhưng còn mở:

~~~bash
lsof +L1
~~~

Đóng hoặc restart đúng owner process theo quy trình vận hành để giải phóng block. Không xóa thêm file ngẫu nhiên để xử lý tình trạng này.

## 8. Ngân sách cho log và retention

Log có thể tăng nhanh hơn dữ liệu nghiệp vụ, nhất là khi bật debug hoặc ghi stack trace lặp lại.

Ước lượng dung lượng log:

\[
S_{\text{logs}} \approx
R_{\text{bytes/sec}} \times T_{\text{retention}}
\]

Nếu log ghi trung bình 200 KiB/giây và giữ 7 ngày:

\[
200 \times 1024 \times 60 \times 60 \times 24 \times 7
\approx 115.3 \text{ GiB}
\]

Đây là ước lượng chưa tính compression, rotation overhead và burst. Nên đo byte log thực tế theo ngày và đặt giới hạn theo từng loại log.

Chính sách log cần nêu rõ:

- Rotation theo kích thước hay theo thời gian.
- Số bản log được giữ.
- Có nén file cũ không.
- Có giới hạn tổng dung lượng không.
- Khi volume gần đầy, loại log nào có thể giảm mức chi tiết.
- Audit log có yêu cầu retention riêng hay không.

Không xóa audit hoặc dữ liệu phục vụ điều tra chỉ để giải phóng đĩa nếu chính sách lưu trữ yêu cầu giữ chúng. Cần phân biệt log có thể tái tạo với dữ liệu phải bảo tồn.

## 9. Temp files và ngân sách peak

File tạm thường được tạo trong upload, export, sort, nén, giải nén, staging hoặc ghi file an toàn trước khi rename. Chúng có thể chiếm nhiều dung lượng hơn dữ liệu cuối cùng trong một khoảng thời gian.

Ví dụ, một job export tạo file mới 15 GiB trong khi file cũ 15 GiB vẫn còn phục vụ người dùng. Trong lúc chuyển đổi, nhu cầu peak có thể là 30 GiB cộng thêm log và metadata.

Ngân sách temp cần tính:

- Kích thước tối đa của một file tạm.
- Số job có thể chạy đồng thời.
- Số file tạm mỗi job tạo ra.
- Thời gian trung bình và tối đa file tồn tại.
- Phần dữ liệu còn lại sau crash hoặc cancellation.
- Dung lượng cần để hoàn tất cleanup và rename.

Một công thức đơn giản:

\[
S_{\text{temp peak}} \approx
N_{\text{concurrent jobs}} \times
S_{\text{temp per job}}
\]

Nếu job có nhiều giai đoạn và các file cũ/chưa dọn cùng tồn tại, phải cộng chúng vào peak.

### Tạo và xóa temp file trong Java

~~~java
Path temp = Files.createTempFile(
    tempDirectory,
    "export-",
    ".part"
);

try {
    writeExport(temp);
    publishExport(temp, destination);
} finally {
    Files.deleteIfExists(temp);
}
~~~

createTempFile() tạo tên file duy nhất theo cơ chế của provider và trả về Path. finally giúp dọn file khi có lỗi thông thường. Nếu publish thành công bằng cách move file, temp path có thể không còn tồn tại; deleteIfExists() vẫn an toàn cho trường hợp đó.

Nếu ứng dụng cần file tạm sống qua nhiều bước hoặc qua nhiều worker, owner phải lưu metadata và có quy trình cleanup khi task timeout, bị cancel hoặc process khởi động lại.

### Vì sao deleteOnExit không đủ?

File.deleteOnExit() chỉ yêu cầu JVM thử xóa file khi JVM kết thúc bình thường. Nó không dọn ngay sau mỗi task, không xử lý crash hoặc kill -9, và đăng ký nhiều file có thể giữ thêm metadata trong heap suốt vòng đời process.

Với server chạy dài hạn, ưu tiên cleanup rõ ràng bằng try/finally, try-with-resources và một job dọn file mồ côi có giới hạn tuổi, giới hạn thư mục và kiểm tra ownership.

### Atomic move và filesystem

Nếu cần ghi file mới rồi công bố thay thế file cũ, thường tạo temp file trên cùng filesystem với destination rồi move sau khi ghi xong:

~~~java
Files.move(
    temp,
    destination,
    StandardCopyOption.ATOMIC_MOVE
);
~~~

ATOMIC_MOVE có thể không được filesystem/provider hỗ trợ và có thể thất bại. Khi tùy chọn này được dùng, các tùy chọn move khác bị bỏ qua; nếu destination đã tồn tại, hành vi thay thế hay thất bại phụ thuộc implementation. Move qua filesystem khác thường không thể bảo đảm atomic; cần fallback có chủ đích và xử lý trường hợp copy dở dang. Temp file cùng filesystem cũng làm rõ volume nào phải có đủ peak capacity.

## 10. Thư mục temp trong container và tmpfs

Không phải mọi thư mục tạm đều nằm trên persistent disk. Một số container hoặc hệ thống gắn /tmp bằng tmpfs; dữ liệu tmpfs dùng bộ nhớ và có thể bị tính vào memory limit hoặc giới hạn riêng của mount.

Kiểm tra:

~~~bash
findmnt -T /tmp
df -hT /tmp
df -i /tmp
~~~

Trong Java, java.io.tmpdir xác định thư mục temp mặc định cho một số API. Đừng giả định nó luôn là một volume persistent hoặc có cùng quota với thư mục dữ liệu chính. Xác minh cấu hình runtime và mount thực tế.

Với container:

- Ephemeral storage có thể gồm writable layer, log và emptyDir volume tùy nền tảng.
- Giới hạn ephemeral storage của pod/container có thể khác capacity của node.
- EmptyDir có thể nằm trên disk hoặc memory tùy cấu hình.
- tmpfs/emptyDir memory cần được tính trong ngân sách RAM.
- File tạm bị bỏ lại có thể tồn tại đến khi pod hoặc volume bị xóa, tùy lifecycle.

Nên mount temp vào vùng có quota và chính sách cleanup rõ ràng. Tránh để file tạm lớn bất ngờ lấp đầy writable layer của container.

## 11. Ngân sách tốc độ I/O: IOPS và throughput

Hai workload có cùng dung lượng byte có thể tạo áp lực I/O rất khác nhau:

- Nhiều thao tác đọc/ghi 4 KiB ngẫu nhiên tiêu thụ IOPS.
- Một luồng ghi tuần tự file lớn tiêu thụ throughput.
- Gọi fsync thường xuyên có thể làm tăng latency và số lần flush.
- Metadata-heavy traversal tạo nhiều thao tác nhỏ ngay cả khi tổng byte đọc thấp.

### IOPS

IOPS là số thao tác I/O mỗi giây. Nó đặc biệt quan trọng với workload nhiều thao tác nhỏ hoặc random I/O.

### Throughput

Throughput là lượng dữ liệu truyền mỗi giây. Nó thường được đo bằng MiB/s hoặc GiB/s. Workload tuần tự với block lớn có thể chạm giới hạn throughput trước giới hạn IOPS.

### Latency

Latency là thời gian một thao tác I/O hoàn tất. Theo dõi trung bình cùng p95 và p99; mức trung bình có thể che giấu một nhóm request bị chậm nghiêm trọng.

### Queue depth

Queue depth tăng khi các thao tác chờ thiết bị xử lý. Queue lớn có thể tăng throughput tới một điểm, nhưng khi thiết bị đã bão hòa, nó thường làm latency tăng mà không cải thiện tốc độ hoàn tất.

Không dùng một ngưỡng queue depth chung cho mọi loại thiết bị. Cần benchmark workload thực tế và so sánh với baseline.

## 12. Tính ngân sách I/O cho workload

Đầu tiên, xác định năng lực đo được hoặc được cam kết của volume:

- IOPS đọc và ghi.
- Throughput đọc và ghi.
- Latency mục tiêu.
- Giới hạn burst và thời gian duy trì burst.
- Mức chia sẻ với workload khác.
- Quota hoặc throttle ở cgroup/container/cloud volume.

Sau đó, chia phần năng lực cho từng nhóm công việc:

| Workload | Ngân sách cần xác định |
| --- | --- |
| Request đọc/ghi chính | IOPS, throughput và p99 latency |
| Background compaction | Giới hạn băng thông và concurrency |
| Log writer | Throughput và mức burst |
| Backup/restore | Cửa sổ chạy và băng thông tối đa |
| Temp/export/sort | Peak throughput và thời gian hoàn tất |
| Memory-mapped file | Page fault và writeback load |

Không vận hành liên tục ở giới hạn tối đa danh nghĩa. Dành headroom cho burst, hoạt động nền, noisy neighbor và suy giảm hiệu năng khi thiết bị gần bão hòa.

### Ví dụ minh họa

Giả sử volume benchmark được 4.000 IOPS ổn định với workload gần giống production. Nhóm vận hành đặt mục tiêu chỉ phân bổ 70% cho tải bình thường:

\[
IOPS_{\text{budget}} = 4000 \times 0.70 = 2800
\]

Phần 1.200 IOPS còn lại là headroom cho burst và biến động. Nếu có ba nhóm workload, có thể phân bổ ngân sách 1.600, 800 và 400 IOPS. Các con số phải được xác nhận bằng đo đạc; 70% không phải quy tắc cố định.

### Đọc/ghi hỗn hợp

Volume có thể có giới hạn đọc và ghi riêng, hoặc giới hạn tổng kết hợp. Phải kiểm tra mô hình của storage provider. Nếu backup chiếm hết throughput ghi, request nghiệp vụ có thể tăng latency dù IOPS đọc vẫn thấp.

Đo riêng read/write IOPS và bandwidth nếu nền tảng cung cấp. Khi chỉ có metric tổng, dùng benchmark và tracing để xác định nhóm workload tạo tải.

## 13. Queue depth, latency và Little's Law

Trong một hệ thống ổn định, Little's Law mô tả:

\[
L = \lambda \times W
\]

Trong đó:

- L là số thao tác trung bình đang ở trong hệ thống.
- λ là tốc độ hoàn tất trung bình (operations/second).
- W là thời gian trung bình trong hệ thống (second).

Ví dụ, nếu thiết bị hoàn tất 2.000 IOPS với latency trung bình 5 ms:

\[
L \approx 2000 \times 0.005 = 10
\]

Tức khoảng 10 thao tác trung bình đang được xử lý hoặc chờ trong hệ thống theo phạm vi đo. Đây là quan hệ quan sát, không phải lệnh cấu hình queue depth tối ưu. Tăng queue depth có thể giúp thiết bị song song hóa, nhưng cũng có thể làm latency xấu đi nếu thiết bị đã bão hòa.

Khi throughput không tăng mà latency và queue depth tăng liên tục, cần giảm tải, giới hạn concurrency hoặc tách workload.

## 14. Giới hạn I/O trong container và môi trường dùng chung

Container có thể bị throttle I/O dù host còn năng lực. Cần kiểm tra cả host, device và cgroup.

Trên Linux cgroup v2, các file như io.max và io.stat có thể thể hiện giới hạn hoặc thống kê I/O theo device và cgroup. Tên, quyền truy cập và khả năng quan sát phụ thuộc phiên bản kernel và cấu hình runtime.

Các điểm cần kiểm tra:

- Container đang ghi vào volume nào.
- Volume có phải shared host device hay network storage không.
- Có quota IOPS hoặc throughput ở volume không.
- Có io.max hoặc cơ chế throttle tương đương không.
- Nhiều container có tranh chấp cùng device không.
- Log của container được ghi vào writable layer hay hệ thống logging bên ngoài.

Nếu nhiều dịch vụ cùng dùng một volume, lập ngân sách tổng theo volume và phân bổ theo service. Tổng các quota con không được vượt quá năng lực bền vững của thiết bị.

## 15. Memory mapping và tác động lên ngân sách đĩa

Memory mapping ánh xạ nội dung file vào không gian địa chỉ của process. Nó có thể giảm thao tác copy qua buffer ứng dụng, nhưng dữ liệu vẫn gắn với file và filesystem.

Các tác động cần tính:

- File được map vẫn tiêu thụ dung lượng filesystem theo các block được cấp phát.
- Truy cập trang chưa có trong page cache có thể gây page fault và đọc từ storage.
- Ghi vào vùng mapping có thể làm dirty page; hệ điều hành ghi dữ liệu xuống storage sau đó.
- MappedByteBuffer.force() yêu cầu ghi các thay đổi của vùng mapping xuống storage; không nên hiểu nó là cam kết giống nhau trên mọi thiết bị về độ bền vật lý cuối cùng.
- Nhiều process map cùng file có thể chia sẻ page cache, nhưng vẫn tạo áp lực memory và I/O.

Không xem mmap là cách loại bỏ chi phí I/O. Theo dõi page fault, dirty pages, writeback và latency của volume cùng với kích thước file.

### Map file không làm mất nhu cầu capacity planning

Một file index 80 GiB vẫn cần ngân sách dung lượng tương ứng dù process chỉ map một phần vùng đó tại một thời điểm. Nếu ứng dụng tạo file mới để rebuild index trong khi file cũ vẫn được map, peak capacity có thể gần bằng tổng kích thước cả hai file cộng phần tạm khác.

Khi thay thế file đang được map, cần xác định hành vi của filesystem và lifecycle của mapping. Xóa tên file không nhất thiết giải phóng block ngay nếu process vẫn giữ mapping hoặc file handle.

## 16. Những workload gây burst I/O

Một số thao tác bình thường có thể tạo đỉnh I/O:

- Compaction hoặc merge nhiều segment.
- Backup, snapshot hoặc restore.
- Export dữ liệu lớn.
- Giải nén archive.
- Reindex hoặc rebuild cache.
- Xóa hàng loạt file nhỏ.
- Flush log sau một khoảng buffer.
- Ghi đồng bộ thường xuyên bằng fsync.

Lập lịch background job ngoài giờ cao điểm nếu nghiệp vụ cho phép. Giới hạn số job đồng thời, batch size, tốc độ đọc/ghi và thời gian chạy. Nếu workload background cần hoàn thành trong một cửa sổ cụ thể, dành một ngân sách I/O riêng thay vì để nó cạnh tranh không giới hạn với request chính.

## 17. Giám sát dung lượng, inode và I/O

Một dashboard nên hiển thị cả trạng thái hiện tại và xu hướng:

| Nhóm | Metric |
| --- | --- |
| Dung lượng | Used bytes, available bytes, percent used |
| Dự báo | Net growth rate, time-to-reserve, peak usage |
| Inode | Inodes used/free, inode growth rate |
| IOPS | Read IOPS, write IOPS, total IOPS |
| Throughput | Read bytes/sec, write bytes/sec |
| Latency | Read/write average, p95, p99 |
| Queue | Average queue depth, in-flight operations |
| Container | Ephemeral storage usage, quota, throttle |
| Ứng dụng | Temp file count/bytes, log bytes, traversal count |

### Lệnh Linux thường dùng

~~~bash
df -hT
df -i
du -xhd1 /data
iostat -xz 1
pidstat -d 1
lsof +L1
~~~

- df cho biết mức dùng của filesystem.
- du giúp tìm thư mục tiêu thụ block.
- iostat -xz hiển thị hoạt động và độ trễ thiết bị theo chu kỳ.
- pidstat -d giúp quan sát I/O theo process nếu công cụ hỗ trợ.
- lsof +L1 tìm file đã unlink nhưng còn mở.

Các công cụ có thể không được cài trong container tối giản. Có thể cần quan sát từ node hoặc hệ thống monitoring của nền tảng.

### Windows

Trên Windows, Performance Monitor có các counter như:

- LogicalDisk hoặc PhysicalDisk: Disk Bytes/sec.
- Disk Reads/sec và Disk Writes/sec.
- Avg. Disk sec/Read và Avg. Disk sec/Write.
- Current Disk Queue Length.
- Free Megabytes hoặc phần trăm dung lượng còn trống của volume.

Đối chiếu logical volume với physical disk bên dưới vì nhiều volume có thể chia sẻ cùng thiết bị.

## 18. Cảnh báo theo ngưỡng và theo tốc độ tăng

Không nên chỉ cảnh báo khi disk usage vượt 90%. Một volume tăng nhanh có thể chạm full trước lần kiểm tra tiếp theo dù hiện tại mới 65%.

Nên kết hợp:

- Ngưỡng dung lượng còn trống tuyệt đối.
- Phần trăm dung lượng đã dùng.
- Thời gian dự kiến chạm reserve.
- Inode free và thời gian dự kiến hết inode.
- IOPS/throughput so với ngân sách.
- p95/p99 latency vượt SLA.
- Queue depth tăng trong khi throughput không tăng.
- Số file tạm hoặc log tăng bất thường.

Ví dụ chính sách cảnh báo:

| Mức | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Warning | Available dưới 25% hoặc time-to-reserve dưới 14 ngày | Kiểm tra growth, retention và forecast |
| Critical | Available dưới 10%, inode free dưới 5% hoặc time-to-reserve dưới 3 ngày | Kích hoạt capacity/cleanup runbook |
| I/O degraded | p99 latency vượt SLA liên tục và queue tăng | Giảm background load, kiểm tra throttle và noisy neighbor |

Các ngưỡng này phải được điều chỉnh theo volume, filesystem, tốc độ tăng và thời gian cần để mở rộng. Một volume nhỏ có thể cần cảnh báo theo GiB tuyệt đối; volume lớn có thể cần tỷ lệ phần trăm và time-to-full.

## 19. Runbook khi gần hết dung lượng hoặc inode

Khi nhận cảnh báo, thực hiện theo thứ tự:

1. Xác định đúng mount point và filesystem mà ứng dụng đang ghi.
2. Kiểm tra df -hT và df -i.
3. Xác định quota user/project/container hoặc giới hạn volume.
4. Dùng du để tìm thư mục tăng nhanh; kiểm tra sparse files và mount lồng nhau.
5. Kiểm tra file đã xóa nhưng còn mở bằng công cụ phù hợp.
6. Phân biệt dữ liệu nghiệp vụ, log, temp, backup và file có thể tái tạo.
7. Dọn theo retention và ownership đã phê duyệt; không xóa file đang được sử dụng tùy tiện.
8. Giới hạn job tạo file mới hoặc giảm tốc độ ghi nếu cần.
9. Mở rộng volume hoặc chuyển dữ liệu theo quy trình.
10. Xác nhận dung lượng và inode thực sự được giải phóng; cập nhật forecast.

Nếu inode cạn nhưng byte còn nhiều, xóa file nhỏ không còn cần thiết hoặc giảm số lượng file qua batching/compaction. Nếu byte cạn nhưng inode còn nhiều, tìm nhóm file lớn, log, temp, snapshot hoặc file đã xóa nhưng còn mở.

## 20. Runbook khi I/O bị nghẽn

Khi latency tăng hoặc throughput giảm:

1. Xác định volume và thiết bị vật lý hoặc network storage bên dưới.
2. So sánh IOPS, throughput, latency và queue depth với baseline.
3. Tách read và write nếu metric hỗ trợ.
4. Xem process hoặc container nào tạo tải.
5. Kiểm tra backup, compaction, export, log flush hoặc reindex chạy cùng thời điểm.
6. Kiểm tra quota/throttle của volume, cgroup và storage provider.
7. Giảm concurrency hoặc tốc độ background job để bảo vệ request chính.
8. Kiểm tra filesystem, thiết bị, network storage và host có lỗi hay không.
9. Benchmark lại với workload đại diện sau khi điều chỉnh.

Không chỉ dựa vào %util hoặc queue depth đơn lẻ. Đọc chúng cùng throughput và latency; một thiết bị có thể bận cao nhưng vẫn đáp ứng SLA, hoặc latency có thể tăng do storage network dù host device utilization thấp.

## 21. Ví dụ thiết kế ngân sách cho một dịch vụ

Giả sử một dịch vụ Java có:

- 500 GiB dữ liệu chính.
- Log trung bình 1 GiB/ngày, retention 10 ngày.
- Tối đa 4 job export chạy đồng thời, mỗi job tạo tối đa 8 GiB temp.
- Checkpoint và file phục hồi tối đa 20 GiB.
- Headroom yêu cầu 15% capacity.

Ngân sách dung lượng tối thiểu trước khi tính tăng trưởng dữ liệu:

\[
S_{\text{known}} =
500 + (1 \times 10) + (4 \times 8) + 20
= 562 \text{ GiB}
\]

Nếu 562 GiB tương ứng 85% capacity theo chính sách headroom 15%:

\[
C_{\text{planned}} = \frac{562}{0.85}
\approx 661.2 \text{ GiB}
\]

Con số này chưa bao gồm tăng trưởng dữ liệu trong thời gian kế hoạch, filesystem metadata, snapshot, quota riêng hoặc burst khác. Cần cộng các phần đó trước khi chốt dung lượng volume.

Với inode, cần ước lượng số file chính, số log file theo rotation, số file temp peak và số thư mục. Với I/O, benchmark export đồng thời với request đọc/ghi để xác định liệu volume đáp ứng cả peak throughput lẫn p99 latency.

## 22. Checklist ngân sách đĩa

- [ ] Đã xác định đúng filesystem, mount point, volume và quota.
- [ ] Đã dùng Available thực tế thay vì Capacity tổng để lập ngân sách.
- [ ] Đã xác định reserved blocks và tránh trừ hai lần.
- [ ] Đã chia ngân sách byte cho dữ liệu, log, temp, backup và headroom.
- [ ] Đã đo tốc độ tăng ròng và tính time-to-reserve.
- [ ] Đã kiểm tra inode riêng với dung lượng byte.
- [ ] Đã ước lượng peak số file tạm và file nhỏ.
- [ ] Đã có rotation/retention cho log.
- [ ] Đã có cleanup cho temp file khi thành công, lỗi, timeout và restart.
- [ ] Đã xác định temp directory nằm trên disk, tmpfs hay ephemeral storage.
- [ ] Đã tính peak capacity khi thay thế file hoặc rebuild index.
- [ ] Đã lập ngân sách IOPS, throughput, latency và queue depth.
- [ ] Đã phân bổ I/O giữa request chính và background jobs.
- [ ] Đã kiểm tra quota/throttle ở container, cgroup và storage provider.
- [ ] Đã theo dõi file descriptor, inode, byte usage và xu hướng tăng.
- [ ] Đã có cảnh báo sớm và runbook cho disk full, inode exhaustion và I/O saturation.

Ngân sách đĩa phải quản lý độc lập dung lượng byte, inode và năng lực I/O. Dùng Available và quota thực tế để tính headroom, dự báo thời gian chạm reserve theo tốc độ tăng ròng, ước lượng peak file tạm và inode, rồi phân bổ IOPS/throughput theo SLA. Kết hợp retention, cleanup có ownership, giới hạn workload và giám sát latency giúp tránh tình trạng còn dung lượng nhưng không tạo được file, hoặc volume còn trống nhưng I/O đã trở thành nút thắt.
