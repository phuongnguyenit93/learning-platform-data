# Kiểm tra tác vụ thất bại mà không tự sửa dữ liệu lưu trữ trực tiếp

Bài học thuộc chương **Xử lý lỗi** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`. Module hướng dẫn vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành, bao gồm hosted, proxy và group repository, các định dạng Maven, npm, Docker, chính sách lưu giữ, quyền truy cập, tích hợp CI/CD, sao lưu và xử lý sự cố.

Khi một tác vụ Nexus thất bại, mục tiêu đầu tiên là xác định tác vụ nào đã chạy, nó dừng ở đâu và thành phần nào phát sinh lỗi. Nexus quản lý metadata của component và dữ liệu trong blob store theo các cơ chế nội bộ. Tự xóa, đổi tên hoặc sửa file trong vùng lưu trữ hay cơ sở dữ liệu có thể làm hai phần này mất đồng bộ, khiến artifact không tải được hoặc tạo ra dữ liệu mồ côi. Vì vậy, quá trình kiểm tra cần dựa trên trạng thái, log, cấu hình và chỉ số hạ tầng; mọi thao tác sửa chữa phải đi qua quy trình được Nexus hỗ trợ.

## Kết quả cần đạt

Sau bài học, người vận hành có thể:

- Xác định đúng tác vụ, loại tác vụ, lần chạy và phạm vi repository hoặc blob store liên quan.
- Thu thập trạng thái và log đủ để tìm nguyên nhân mà không làm thay đổi dữ liệu artifact.
- Phân biệt lỗi cấu hình, quyền truy cập, dung lượng, kết nối backend và lỗi nội bộ của Nexus.
- Nhận biết khi nào cần dừng kiểm tra và chuyển sự cố cho quản trị viên Nexus hoặc đội vận hành lưu trữ.
- Chuẩn bị bằng chứng để quyết định bước khắc phục qua giao diện, API hoặc quy trình hỗ trợ chính thức.

## Hiểu đúng về tác vụ và dữ liệu lưu trữ

Nexus Repository có các tác vụ nền để thực hiện công việc định kỳ hoặc theo yêu cầu, chẳng hạn áp dụng cleanup policy, dọn dữ liệu không còn được tham chiếu, compact blob store, cập nhật chỉ mục tìm kiếm hoặc thực hiện một số thao tác bảo trì. Tên và tham số cụ thể phụ thuộc phiên bản Nexus, loại repository và cấu hình triển khai.

Một tác vụ có thể đọc metadata, ghi metadata, thay đổi nội dung blob store hoặc tác động đến chỉ mục. Một số tác vụ có tên gợi ý việc kiểm tra hay sửa chữa vẫn có thể ghi dữ liệu. Do đó, không thể suy ra tác vụ an toàn chỉ từ tên của nó.

Trong quá trình lưu trữ, cần phân biệt hai phần:

- **Component metadata:** thông tin Nexus dùng để quản lý component, asset, phiên bản, quan hệ và khả năng tra cứu.
- **Blob store:** nơi lưu nội dung artifact thực tế và các blob liên quan.

Nexus duy trì quan hệ giữa metadata và blob thông qua các cơ chế của ứng dụng. Nếu tự xóa blob, sửa file cơ sở dữ liệu, đổi tên thư mục hoặc chép file trực tiếp vào vùng lưu trữ, metadata có thể trỏ tới nội dung không còn tồn tại hoặc blob không có metadata tương ứng. Việc sửa trực tiếp cũng có thể bỏ qua kiểm tra toàn vẹn, quyền truy cập và quy tắc vòng đời của Nexus.

## Quy trình kiểm tra an toàn

### 1. Ghi nhận đúng lần chạy bị lỗi

Mở khu vực quản trị **Administration → System → Tasks** trong giao diện Nexus Repository. Chọn tác vụ cần kiểm tra và ghi lại các thông tin đang hiển thị. Nhãn trường có thể khác nhau giữa các phiên bản.

| Thông tin | Cần ghi nhận | Lý do |
|---|---|---|
| Tên và loại tác vụ | Tên hiển thị, task type | Xác định hành vi và tài liệu tương ứng của tác vụ |
| Trạng thái | Trạng thái hiện tại và kết quả lần chạy gần nhất | Phân biệt chưa chạy, đang chạy, hoàn tất hay thất bại |
| Thời điểm | Thời gian bắt đầu, kết thúc, múi giờ và thời lượng | Đối chiếu log Nexus và sự kiện hạ tầng |
| Lịch chạy | Tác vụ bật hay tắt, lịch định kỳ, lần chạy tiếp theo | Phát hiện lịch sai hoặc tác vụ không được lập lịch |
| Phạm vi | Repository, blob store, cleanup policy hoặc tham số liên quan | Khoanh vùng tài nguyên chịu ảnh hưởng |
| Thực thể chạy | Instance hoặc node thực thi, nếu triển khai có nhiều node | Tìm đúng log của tiến trình đã chạy tác vụ |

Chụp lại trang chi tiết hoặc ghi chép thông tin trước khi rời giao diện. Không bấm **Run**, **Run now**, nút xóa hay nút thay đổi cấu hình trong giai đoạn thu thập bằng chứng. Chạy lại một tác vụ có thể lặp lại thao tác xóa, compact hoặc cập nhật dữ liệu.

### 2. Đọc log của lần chạy

Nếu giao diện cung cấp log hoặc kết quả chi tiết cho tác vụ, hãy mở phần đó và tìm lỗi đầu tiên có liên quan trực tiếp đến lần chạy. Ghi lại:

- Thông báo lỗi đầy đủ và exception đầu tiên trong chuỗi nguyên nhân.
- Tên repository, blob store, component hoặc endpoint xuất hiện trong log.
- Thời điểm lỗi và các bước ngay trước khi tác vụ dừng.
- Mã lỗi từ hệ thống tệp, cơ sở dữ liệu, dịch vụ lưu trữ hoặc dịch vụ mạng nếu có.

Không chỉ đọc dòng cuối cùng có chữ `ERROR`. Các dòng trước đó thường cho biết thao tác nào đang diễn ra và nguyên nhân gốc nằm ở đâu. Nếu log có nhiều exception lồng nhau, ưu tiên tìm exception đầu tiên có ý nghĩa thay vì chỉ xử lý thông báo tổng quát như task failed.

Khi cần đối chiếu log máy chủ, vị trí thường gặp của log Nexus Repository 3 là thư mục `log` bên trong data directory, với file chính thường là `nexus.log`. Đường dẫn thực tế phụ thuộc cấu hình triển khai. Với cài đặt container, data directory thường được gắn vào volume; ví dụ phổ biến là `/nexus-data`, nhưng cần kiểm tra cấu hình của môi trường trước khi dùng đường dẫn này. Với Kubernetes, log có thể được thu từ container runtime hoặc hệ thống tập trung log của cụm.

Đọc log trong khoảng thời gian bao quanh lần chạy, tính cả vài phút trước khi lỗi xuất hiện. Nếu log đã được rotate, kiểm tra các file log lưu trữ tương ứng. Trong môi trường nhiều node, xác định node thực thi tác vụ rồi thu log từ đúng node đó. Có thể đối chiếu request log hoặc audit log khi cần xác định một yêu cầu hay thay đổi quản trị đã kích hoạt sự kiện; các log này bổ sung ngữ cảnh và không thay thế log ứng dụng.

### 3. Kiểm tra cấu hình có liên quan

Đối chiếu cấu hình tác vụ với phạm vi hoạt động dự kiến:

- Repository hoặc blob store được chọn có đúng với mục tiêu vận hành không?
- Cleanup policy, điều kiện lọc, định dạng package hoặc tham số có phù hợp với repository không?
- Tác vụ có tham chiếu tới tài nguyên đã bị đổi tên, xóa hoặc cấu hình lại không?
- Lịch chạy có trùng với thời điểm backup, bảo trì, đồng bộ hoặc một tác vụ nặng khác không?
- Tác vụ có bị vô hiệu hóa hoặc đang chờ do một lần chạy trước chưa kết thúc không?

Chỉ xem cấu hình trong giao diện hoặc nguồn cấu hình được quản trị viên cho phép. Ghi nhận giá trị đáng ngờ và thời điểm thay đổi nếu biết; không chỉnh cấu hình để thử trong lúc chưa xác định nguyên nhân.

### 4. Đối chiếu tình trạng hạ tầng theo chế độ chỉ đọc

Một tác vụ có thể thất bại dù cấu hình Nexus đúng, vì tiến trình không ghi được vào data directory hoặc không truy cập được backend. Kiểm tra các chỉ số có sẵn từ hệ thống giám sát và nền tảng triển khai:

- Dung lượng trống của filesystem và số inode còn lại.
- Tình trạng mount, quyền sở hữu và quyền truy cập của đường dẫn data directory.
- Độ trễ và lỗi I/O của volume, filesystem hoặc dịch vụ lưu trữ từ xa.
- Khả năng kết nối tới database, object storage, proxy upstream hoặc dịch vụ phụ thuộc.
- Bộ nhớ JVM, garbage collection, CPU và tình trạng khởi động lại container hoặc tiến trình.
- Cảnh báo về giới hạn quota, throttling, timeout hoặc lỗi xác thực từ backend.

Trên máy Linux, nếu được cấp quyền kiểm tra máy chủ và đã xác định đúng đường dẫn data directory, các lệnh sau chỉ đọc thông tin hệ thống:

```bash
# Thay /nexus-data bằng đường dẫn data directory thực tế.
df -h /nexus-data
df -i /nexus-data
findmnt -T /nexus-data
stat -c '%A %U:%G %n' /nexus-data
```

`df -h` cho biết dung lượng theo byte; `df -i` cho biết tình trạng inode. `findmnt` hiển thị filesystem đang chứa đường dẫn, còn `stat` hiển thị quyền và chủ sở hữu của chính đường dẫn đó. Kết quả `stat` ở thư mục gốc không chứng minh mọi thư mục con đều có quyền phù hợp; nếu cần kiểm tra sâu hơn, nhờ quản trị viên hệ điều hành thực hiện theo quyền được cấp.

Với container, có thể kiểm tra trạng thái container và log runtime bằng công cụ quản lý nền tảng. Với Kubernetes, có thể xem log của đúng pod và container trong khoảng thời gian xảy ra lỗi. Các thao tác này cần giữ ở chế độ đọc; không chạy lệnh xóa, sửa quyền, remount hoặc thay đổi volume trong bước chẩn đoán.

### 5. Phân loại dấu hiệu và khoanh vùng nguyên nhân

| Dấu hiệu | Khả năng cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| Tác vụ không bắt đầu hoặc liên tục ở trạng thái chờ | Lịch chạy, trạng thái bật/tắt, lần chạy trước, scheduler hoặc node | Chi tiết task, thời điểm chạy dự kiến và log của node |
| Thất bại ngay khi bắt đầu | Tham số không hợp lệ, repository/blob store không khả dụng, quyền hoặc cấu hình tham chiếu | Exception đầu tiên và cấu hình tác vụ |
| Lỗi `Permission denied` hoặc không ghi được | Quyền của tiến trình Nexus, mount read-only, chính sách bảo mật của container hoặc quyền backend | Log ứng dụng, `findmnt`, thông tin quyền do quản trị viên cung cấp |
| Lỗi hết dung lượng hoặc không tạo được file | Filesystem đầy, hết inode, quota hoặc giới hạn của volume | `df -h`, `df -i`, metric dung lượng và log lưu trữ |
| Lỗi timeout, kết nối hoặc xác thực | Mạng, DNS, chứng thư, thông tin xác thực, endpoint hoặc dịch vụ backend | Log theo timestamp và trạng thái backend từ đội phụ trách |
| Tác vụ chạy lâu rồi thất bại | I/O chậm, backend gián đoạn, tài nguyên JVM, dữ liệu lớn hoặc xung đột thời điểm | Thời lượng, metric tài nguyên và chuỗi log trước khi timeout |
| Log báo lỗi database hoặc không nhất quán metadata/blob | Sự cố ở lớp metadata hoặc blob store | Log Nexus, trạng thái datastore và bằng chứng từ backup/giám sát |
| Tác vụ báo hoàn tất nhưng kết quả mong đợi không xuất hiện | Sai phạm vi, điều kiện policy, cache/chỉ mục hoặc cách hiểu kết quả tác vụ | Tham số, repository đích, log hoàn tất và quy tắc tác vụ |

Một thông báo lỗi đơn lẻ chưa đủ để kết luận nguyên nhân. Ví dụ, `Permission denied` có thể liên quan tới quyền filesystem, mount hoặc chính sách bảo mật của container; không nên tự động sửa bằng cách cấp quyền rộng hơn. Tương tự, lỗi timeout không chứng minh dữ liệu bị hỏng: cần kiểm tra thời điểm gián đoạn và tình trạng backend trước.

### 6. Lập hồ sơ sự cố và chuyển bước xử lý

Tập hợp bằng chứng theo một mẫu thống nhất để người tiếp nhận có thể tái hiện diễn biến:

```text
Nexus version / deployment:
Instance or node:
Task name and type:
Repository / blob store in scope:
Task status:
Start time / end time / timezone:
First relevant error:
Related log excerpt:
Storage and backend observations:
Recent configuration or infrastructure changes:
Actions already performed (read-only):
```

Đính kèm log theo khoảng thời gian cần thiết và che thông tin xác thực, token, mật khẩu, header nhạy cảm hoặc URL có chứa bí mật trước khi chia sẻ. Giữ lại timestamp, tên thành phần và mã lỗi để người xử lý vẫn đối chiếu được sự kiện.

Nếu bằng chứng chỉ ra lỗi ở filesystem, volume, object storage hoặc database, chuyển hồ sơ cho đội sở hữu thành phần đó cùng quản trị viên Nexus. Nếu lỗi liên quan tới hành vi nội bộ của task hoặc tính nhất quán dữ liệu, cung cấp log và phiên bản Nexus cho người có thẩm quyền đánh giá quy trình khắc phục được Sonatype hỗ trợ.

Chỉ xem xét chạy lại tác vụ sau khi nguyên nhân đã được xử lý và người vận hành xác nhận tác động của task type. Cần kiểm tra liệu lần chạy mới có lặp thao tác xóa, compact, cleanup hoặc ghi metadata hay không; đồng thời xác nhận backup, cửa sổ bảo trì và kế hoạch theo dõi. Không dùng thao tác chạy lại như một phép thử chẩn đoán.

## Những thao tác cần tránh

Trong giai đoạn kiểm tra, không thực hiện các hành động sau trên data directory, blob store hoặc database của Nexus:

- Xóa, đổi tên, di chuyển hoặc ghi đè file blob để giải phóng dung lượng hay làm task chạy lại.
- Sửa file database, chạy SQL trực tiếp hoặc chỉnh metadata nội bộ để loại bỏ bản ghi lỗi.
- Chép artifact trực tiếp vào thư mục blob store hoặc tự tạo cấu trúc thư mục theo phỏng đoán.
- Xóa index, cache hoặc file lock để thử khởi động lại tác vụ.
- Thay đổi owner, permission, mount option hoặc quyền truy cập object storage khi chưa có kế hoạch được phê duyệt.
- Chạy lặp task cleanup, compact, repair hoặc reconcile chỉ để xem lỗi có biến mất không.

Những thao tác này có thể làm Nexus mất khả năng liên kết metadata với nội dung artifact, gây lỗi tải xuống, mất dấu vết kiểm toán hoặc làm sự cố khó khôi phục hơn. Nếu cần sửa dữ liệu, phải dùng chức năng hoặc quy trình được hỗ trợ cho phiên bản đang vận hành, có đánh giá ảnh hưởng và backup phù hợp.

## Ví dụ thực tế

Một tác vụ cleanup định kỳ của repository Maven chuyển sang trạng thái thất bại vào 02:15. Người vận hành ghi nhận task type, repository đích, lần chạy gần nhất và thời điểm lỗi. Log của tác vụ cho thấy tiến trình không thể ghi một file tạm trong data directory; `nexus.log` tại cùng timestamp có thông báo filesystem không còn chỗ trống.

Người vận hành đối chiếu metric volume và kết quả `df -h`, `df -i` trên đúng mount. Dung lượng đã chạm ngưỡng, trong khi inode vẫn còn. Bằng chứng này khoanh vùng vấn đề ở dung lượng filesystem, chưa cho thấy cần sửa metadata hoặc blob. Hồ sơ được chuyển cho đội vận hành lưu trữ để đánh giá capacity và kế hoạch mở rộng hoặc giải phóng dung lượng theo quy trình đã duyệt. Sau khi hạ tầng được xử lý, quản trị viên Nexus đánh giá lại tác động của cleanup task, xác nhận backup và quyết định thời điểm chạy lại.

Trong toàn bộ quá trình, người kiểm tra không xóa blob, không sửa database và không chạy lại cleanup để thử. Nhờ vậy, dữ liệu artifact được giữ nguyên trong lúc nguyên nhân hạ tầng được xác minh.

## Tự kiểm tra

1. **Vì sao không nên xóa trực tiếp một blob khi task báo lỗi?** Vì metadata có thể vẫn tham chiếu tới blob đó; xóa trực tiếp có thể làm Nexus mất đồng bộ và khiến artifact không thể truy xuất.
2. **Khi task thất bại, nên đọc thông tin nào trước?** Xác định task type, phạm vi, lần chạy và timestamp; sau đó đọc log quanh thời điểm lỗi để tìm exception đầu tiên.
3. **`df -h` và `df -i` giúp phân biệt điều gì?** `df -h` kiểm tra dung lượng filesystem, còn `df -i` kiểm tra số inode còn lại.
4. **Có nên bấm Run now để xác nhận lỗi đã hết không?** Không trong giai đoạn chẩn đoán. Task có thể thay đổi hoặc xóa dữ liệu; chỉ chạy lại sau khi hiểu tác động, xử lý nguyên nhân và có quyết định vận hành phù hợp.
5. **Khi log đề cập database hoặc blob store không nhất quán, cần làm gì?** Lưu bằng chứng, xác định phiên bản và phạm vi ảnh hưởng, rồi chuyển cho quản trị viên Nexus hoặc đội lưu trữ để chọn quy trình khắc phục được hỗ trợ.

## Ghi nhớ khi vận hành

Một lần chạy thất bại là tín hiệu để điều tra trạng thái của task và các thành phần phụ thuộc. Hãy bắt đầu từ task detail, log và chỉ số hạ tầng; giữ nguyên dữ liệu trong lúc thu thập bằng chứng; chỉ thực hiện khắc phục sau khi đã xác định nguyên nhân, đánh giá tác động và chọn đúng quy trình được hỗ trợ cho phiên bản Nexus đang sử dụng.
