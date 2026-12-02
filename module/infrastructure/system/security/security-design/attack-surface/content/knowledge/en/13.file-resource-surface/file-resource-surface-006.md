# Archive extraction: giải nén an toàn và kiểm soát tài nguyên

Ứng dụng thường nhận hoặc xử lý tệp nén để người dùng tải nhiều tệp cùng lúc, nhập dữ liệu, trao đổi bản sao lưu, triển khai phần mềm hoặc chuyển tài liệu giữa các hệ thống. Các định dạng như ZIP, TAR, GZIP, 7z và RAR giúp giảm dung lượng và gom nhiều tệp vào một gói. Tuy nhiên, một archive không chỉ chứa nội dung tệp: nó còn có tên đường dẫn, metadata, kiểu entry, thuộc tính, cấu trúc lồng nhau và thông tin nén. Nếu ứng dụng tin các thông tin này hoặc giải nén trực tiếp vào thư mục nhạy cảm, một archive độc hại có thể ghi tệp ra ngoài thư mục đích, ghi đè dữ liệu, tạo liên kết nguy hiểm hoặc làm cạn tài nguyên.

**Archive extraction** là quá trình đọc các entry trong một gói lưu trữ và tạo lại tệp/thư mục trên hệ thống. Đây là một phần của file và resource attack surface vì quá trình này biến dữ liệu bên ngoài thành tài nguyên trên filesystem. Rủi ro thường gặp gồm path traversal (Zip Slip), symbolic link/hard link abuse, archive bomb, quá nhiều entry, tên file gây xung đột, parser lỗi thời và quyền truy cập quá rộng.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, cần kiểm kê mọi nơi nhận, lưu, giải nén, quét và phân phối archive. Cần biết archive đến từ ai, được xử lý bởi thành phần nào, thư mục đích nằm ở đâu, tiến trình có quyền gì, giới hạn tài nguyên nào được áp dụng và các tệp sau giải nén có thể được sử dụng bởi hệ thống nào. Mục tiêu là giữ toàn bộ thao tác trong vùng được phép, giới hạn chi phí xử lý và ngăn dữ liệu không tin cậy trở thành đường ghi hoặc thực thi trong môi trường nhạy cảm.

## 1. Archive và quá trình giải nén

Archive là một container lưu trữ một hoặc nhiều entry. Mỗi entry có thể chứa tên, đường dẫn tương đối, metadata, kích thước, kiểu dữ liệu, thuộc tính và nội dung nén hoặc không nén. Một số định dạng hỗ trợ thư mục, liên kết tượng trưng, hard link, quyền Unix, chủ sở hữu, extended attributes hoặc nhiều volume.

| Định dạng | Đặc điểm thường gặp | Điểm cần chú ý khi xử lý |
|---|---|---|
| ZIP | Lưu nhiều entry, hỗ trợ nén và metadata theo từng entry | Path traversal, duplicate entry, symlink metadata, compression bomb và phương thức nén không hỗ trợ |
| TAR | Gom nhiều entry; thường kết hợp GZIP, BZIP2 hoặc XZ | Symlink, hard link, device node, owner/mode, path dài và extended header |
| GZIP | Thường nén một luồng dữ liệu hoặc một tệp | Kích thước giải nén lớn, stream không giới hạn và dữ liệu nối tiếp tùy định dạng |
| 7z | Có thể hỗ trợ nén mạnh, thư mục và nhiều phương thức | Tỷ lệ nén cao, tài nguyên CPU/RAM và parser bên thứ ba |
| RAR | Định dạng archive có đặc điểm và phiên bản riêng | Cần thư viện tương thích, xử lý volume, mật khẩu và giới hạn giải nén |

Không nên giả định mọi archive chỉ chứa tệp thường. Với TAR, một entry có thể là symlink, hard link, FIFO hoặc device node. ZIP cũng có thể lưu metadata biểu thị symlink hoặc các loại entry khác tùy cách tạo. Một thư viện có thể bỏ qua, diễn giải hoặc khôi phục các metadata này theo cách khác thư viện khác.

Giải nén thường có các bước: nhận tệp, xác định định dạng, đọc directory/metadata, chọn entry, tạo thư mục, ghi dữ liệu và khôi phục thuộc tính. Mỗi bước có thể tạo rủi ro. Ví dụ, kiểm tra đường dẫn nhưng sau đó theo symlink có sẵn trong thư mục đích vẫn có thể ghi ra ngoài vùng dự kiến.

## 2. Xác định archive extraction surface

Archive có thể được giải nén trong nhiều thành phần:

- API upload nhận file ZIP/TAR từ người dùng.
- Worker xử lý tài liệu, ảnh, video hoặc dữ liệu nhập hàng loạt.
- Pipeline CI/CD giải nén artifact hoặc package.
- Hệ thống backup/restore và công cụ migration.
- Dịch vụ email hoặc collaboration trích xuất file đính kèm.
- Nền tảng quản lý nội dung tạo preview hoặc thumbnail từ archive.
- Công cụ hỗ trợ khách hàng tải và phân tích gói chẩn đoán.
- Agent cài đặt phần mềm, plugin hoặc extension.

Không chỉ kiểm kê endpoint upload. Một archive được tải lên có thể được lưu ở object storage, chuyển qua queue, được worker giải nén, rồi các tệp con được đưa vào antivirus, parser, indexing service hoặc web server. Mỗi thành phần cần được thể hiện trong luồng dữ liệu.

### 2.1. Các trường inventory cần có

| Trường | Nội dung cần ghi |
|---|---|
| Surface ID | Định danh chức năng upload/import/extraction |
| Application/owner | Ứng dụng và nhóm chịu trách nhiệm |
| Source | Người dùng, đối tác, pipeline, backup hoặc hệ thống nội bộ |
| Archive formats | Định dạng và phiên bản được hỗ trợ |
| Parser/library | Thư viện, phiên bản và cấu hình giải nén |
| Extraction destination | Thư mục staging, volume, bucket hoặc vùng lưu trữ đích |
| Execution identity | User/service account và quyền filesystem của worker |
| Path policy | Quy tắc xử lý absolute path, `..`, separator, link và collision |
| Resource limits | Số entry, kích thước nén/giải nén, tỷ lệ, depth, CPU, RAM và thời gian |
| Nested archive policy | Có cho phép archive lồng nhau và giới hạn đệ quy |
| File handling | Kiểm tra loại tệp, scan, conversion, preview và phân phối |
| Network access | Egress và dịch vụ worker có thể truy cập |
| Retention/cleanup | Thời hạn lưu archive, staging và kết quả |
| Evidence | Cấu hình, test result, log đã redacted và ngày xác minh |

Inventory không cần lưu nội dung archive hoặc dữ liệu nhạy cảm. Dùng object ID, hash, metadata đã giảm định danh và tham chiếu secret manager khi cần.

## 3. Path traversal và Zip Slip

Một archive có thể chứa tên entry như `reports/summary.txt`, nhưng cũng có thể chứa đường dẫn tuyệt đối hoặc đường dẫn tương đối đi ngược thư mục. Nếu ứng dụng nối trực tiếp tên entry vào destination, entry có thể ghi ra ngoài thư mục giải nén.

Ví dụ tên entry nguy hiểm về mặt cấu trúc:

```text
../../../../app/config/settings.yml
```

Nếu thư mục đích là `/srv/app/uploads/extracted`, phép nối chuỗi đơn giản có thể tạo đường dẫn cuối cùng nằm ngoài vùng đó sau khi hệ thống chuẩn hóa `..`. Kiểu khai thác này thường được gọi là **Zip Slip**, dù vấn đề không chỉ giới hạn ở ZIP; mọi định dạng archive có entry path đều cần xử lý tương tự.

Các dạng đường dẫn cần xem xét:

- Đường dẫn chứa `..` ở bất kỳ segment nào.
- Đường dẫn bắt đầu bằng `/` hoặc `\`.
- Đường dẫn Windows có drive prefix như `C:\...` hoặc `C:/...`.
- UNC path như `\\server\share\...`.
- Separator hỗn hợp `/` và `\` khiến các lớp diễn giải khác nhau.
- NUL byte hoặc ký tự điều khiển trong tên.
- Tên có colon, alternate data stream hoặc ký tự đặc biệt theo filesystem đích.
- Unicode normalization và ký tự nhìn giống nhau tạo tên khó phân biệt.
- Tên có dấu chấm/khoảng trắng cuối cùng hoặc tên reserved trên Windows.

### 3.1. Kiểm tra đường dẫn sau chuẩn hóa

Không chỉ tìm chuỗi con `../`. Cần phân tích đường dẫn theo quy tắc định dạng archive, chuẩn hóa separator, từ chối đường dẫn tuyệt đối và xác minh đường dẫn đích sau khi resolve vẫn nằm bên trong thư mục gốc đã chọn.

Một quy tắc khái niệm:

1. Đọc tên entry theo chuẩn của archive.
2. Từ chối NUL, đường dẫn tuyệt đối, drive prefix, UNC path và separator không được hỗ trợ.
3. Tách thành path segment; từ chối segment `..` và các tên không hợp lệ theo policy.
4. Nối các segment với thư mục staging đã được tạo riêng.
5. Chuẩn hóa/resolve đường dẫn đích và kiểm tra nó là descendant của staging root.
6. Kiểm tra link và file hiện có trước khi ghi.
7. Ghi file bằng thao tác không ghi đè và trong staging không có writer không tin cậy khác.

Kiểm tra phải dựa trên đường dẫn filesystem thực sau khi chuẩn hóa, không dựa trên so sánh chuỗi đơn giản. Trên Windows, so sánh cần tính đến case-insensitive path, drive, UNC và separator. Trên Unix, cần tính đến symlink và các filesystem mount.

### 3.2. Không giải nén trực tiếp vào thư mục ứng dụng

Không giải nén archive không tin cậy vào webroot, thư mục cấu hình, thư mục thực thi, thư mục home của service account hoặc nơi chứa dữ liệu production. Dùng staging directory riêng, có quyền hạn chế, nằm trên filesystem hoặc volume được kiểm soát. Sau khi kiểm tra hoàn tất, chỉ chuyển các tệp đã được chấp nhận sang vị trí cuối cùng theo quy trình có kiểm soát.

## 4. Symbolic link, hard link và special file

Một số định dạng archive lưu liên kết thay vì nội dung tệp thông thường. Nếu extractor tạo link rồi tiếp tục ghi các entry khác thông qua link đó, dữ liệu có thể thoát khỏi staging root dù tên entry riêng lẻ trông hợp lệ.

### 4.1. Symbolic link

Symlink là một filesystem entry trỏ đến đường dẫn khác. Archive có thể chứa symlink trỏ ra ngoài thư mục giải nén hoặc trỏ đến một entry khác. Nguy cơ có thể xuất hiện khi extractor tạo symlink trước, sau đó ghi một entry con qua đường dẫn đã bị chuyển hướng.

Đối với archive từ nguồn không tin cậy, mặc định nên từ chối symlink. Chỉ hỗ trợ nếu nghiệp vụ thật sự cần, có policy riêng và extractor bảo đảm link không thể trỏ ra ngoài vùng được phép. Không tin target do archive cung cấp.

### 4.2. Hard link

Hard link là một tên khác tham chiếu đến cùng inode trên filesystem. TAR có thể chứa hard link entry. Việc tạo hard link có thể khiến dữ liệu được ghi vào một đối tượng khác với tên đường dẫn hiển thị. Với archive không tin cậy, nên từ chối hard link trừ khi có yêu cầu rõ ràng và quy trình an toàn đã được kiểm chứng.

### 4.3. Special file

TAR có thể chứa FIFO, socket, character device hoặc block device. Một ứng dụng web thông thường không có lý do tạo các loại entry này. Hãy chỉ cho phép thư mục và regular file; từ chối device node, FIFO, socket và loại không nhận diện.

### 4.4. Không khôi phục quyền và owner từ archive

Không khôi phục nguyên trạng user/group owner, setuid/setgid, sticky bit, ACL hoặc extended attribute từ archive không tin cậy. Tệp giải nén nên nhận owner và quyền do ứng dụng đặt, ví dụ thư mục chỉ worker truy cập và file chỉ đọc/ghi theo nhu cầu. Đặc biệt không cho archive quyết định tệp có được thực thi hay không.

## 5. Archive bomb và giới hạn tài nguyên

Archive bomb là gói có kích thước nén nhỏ nhưng khi giải nén tạo ra lượng dữ liệu hoặc công việc rất lớn. Một số trường hợp sử dụng tỷ lệ nén cực cao; trường hợp khác có hàng nghìn/hàng triệu entry, nhiều tầng archive lồng nhau hoặc dữ liệu khiến parser tiêu tốn CPU/RAM bất thường.

Các dạng cần lưu ý:

- **Decompression bomb:** một hoặc vài entry giải nén thành dữ liệu rất lớn.
- **Entry-count bomb:** archive chứa số lượng entry quá lớn, làm tăng metadata, inode và chi phí quét.
- **Nested archive bomb:** archive chứa archive con, tiếp tục lồng nhiều tầng.
- **CPU-intensive archive:** phương thức nén hoặc dữ liệu được tạo để tốn nhiều CPU khi giải nén.
- **Disk exhaustion:** tổng dung lượng sau giải nén vượt dung lượng staging hoặc quota.
- **Memory exhaustion:** parser đọc toàn bộ entry hoặc metadata vào RAM thay vì streaming.

Không chỉ tin kích thước mà archive khai báo. Metadata có thể sai hoặc được tạo để đánh lừa. Cần giới hạn kích thước thực tế khi đọc stream và dừng ngay khi vượt ngưỡng.

### 5.1. Các giới hạn nên áp dụng

| Giới hạn | Mục đích |
|---|---|
| Kích thước archive nén tối đa | Giới hạn dung lượng upload và lưu trữ đầu vào |
| Tổng byte giải nén thực tế | Ngăn disk exhaustion |
| Kích thước tối đa mỗi entry | Ngăn một file đơn lẻ quá lớn |
| Số entry tối đa | Giới hạn metadata, inode và số thao tác filesystem |
| Tỷ lệ nén tối đa | Phát hiện archive có tỷ lệ bất thường để review/từ chối |
| Độ sâu archive lồng nhau | Ngăn đệ quy không giới hạn |
| CPU/time budget | Ngăn parser hoặc decompressor chạy quá lâu |
| Memory limit | Bảo vệ worker và node |
| Số worker/concurrency | Tránh nhiều archive nặng chạy đồng thời |
| Disk quota | Cô lập chi phí lưu trữ theo job/tenant |

Tỷ lệ nén chỉ là một tín hiệu, không phải bằng chứng chắc chắn. Một file hợp lệ có thể nén rất tốt; một archive nguy hiểm có thể có tỷ lệ không quá cao nhưng vẫn vượt tổng dung lượng hoặc số entry. Luôn kết hợp giới hạn byte thực tế, entry count, thời gian và quota.

### 5.2. Đọc stream thay vì nạp toàn bộ vào bộ nhớ

Khi có thể, đọc nội dung entry theo chunk và đếm số byte thực tế. Không gọi API đọc toàn bộ archive hoặc toàn bộ entry vào RAM khi kích thước không được tin cậy. Đặt timeout, giới hạn số worker và hủy job khi vượt ngân sách. Cần tính cả dữ liệu tạm, bản copy, file đã scan và output sau chuyển đổi vào quota tổng.

## 6. Tên entry, collision và tính nhất quán giữa filesystem

Hai entry có thể có tên khác nhau trong archive nhưng trỏ đến cùng vị trí sau khi chuẩn hóa trên filesystem đích. Ví dụ, hệ thống phân biệt hoa/thường có thể coi `Report.txt` và `report.txt` là hai tên khác nhau, trong khi Windows hoặc một số filesystem mặc định có thể coi chúng là một. Unicode normalization cũng có thể tạo tên trùng sau khi lưu.

Các trường hợp cần kiểm soát:

- Duplicate entry có cùng tên.
- Khác biệt chữ hoa/thường.
- Unicode NFC/NFD hoặc ký tự tương đương.
- Tên Windows reserved như `CON`, `NUL`, `AUX`, `COM1` hoặc `LPT1`.
- Tên kết thúc bằng dấu chấm hoặc khoảng trắng trên Windows.
- Colon và alternate data stream trên NTFS.
- Path separator khác nhau giữa archive và hệ điều hành.
- Tên quá dài hoặc segment vượt giới hạn filesystem.

Chọn policy rõ ràng: từ chối archive có collision sau canonicalization, không ghi đè entry trước bằng entry sau và không dựa vào thứ tự entry để quyết định nội dung cuối cùng. Có thể tạo tên lưu trữ do server sinh và lưu tên gốc như metadata đã được kiểm soát nếu sản phẩm cần hiển thị.

## 7. Kiểm tra định dạng và parser

Không xác định archive chỉ bằng phần mở rộng `.zip`, `.tar.gz` hoặc `7z`. Phần mở rộng có thể bị đổi. `Content-Type` upload cũng do client gửi và không chứng minh định dạng thực tế.

Nên kết hợp:

- Allowlist định dạng được hỗ trợ theo nhu cầu nghiệp vụ.
- Nhận diện chữ ký định dạng và parse bằng thư viện phù hợp.
- Giới hạn phiên bản, phương thức nén và tính năng không cần thiết.
- Cập nhật parser/decompressor theo security advisory của nhà cung cấp.
- Từ chối định dạng hỏng, entry không hỗ trợ, header mâu thuẫn hoặc cấu trúc vượt giới hạn.
- Không tự fallback sang nhiều parser tùy ý cho đến khi một parser chấp nhận dữ liệu.
- Chạy parser trong worker cô lập, không có quyền hệ thống rộng.

Một file có thể chứa nhiều định dạng hoặc dữ liệu polyglot. Magic bytes là bước nhận diện ban đầu, không phải xác minh hoàn chỉnh. Parser cũng có thể có lỗ hổng riêng; vì vậy cần cập nhật thư viện, sandbox hóa và giới hạn tài nguyên ngay cả khi archive hợp lệ.

### 7.1. Archive được mã hóa hoặc chia volume

Archive có mật khẩu hoặc chia thành nhiều volume có thể tạo thêm tình huống khó kiểm soát: worker không đọc được nội dung để scan, thiếu volume, retry không đầy đủ hoặc xử lý mật khẩu không an toàn. Hãy xác định có hỗ trợ hay không. Nếu hỗ trợ, dùng cơ chế truyền mật khẩu riêng, không ghi mật khẩu vào log, giới hạn số lần thử và yêu cầu đủ volume trước khi xử lý. Không tự động chấp nhận archive mã hóa nếu bước kiểm tra malware hoặc nội dung bắt buộc không thể thực hiện.

## 8. Quy trình giải nén an toàn

Một quy trình phòng thủ nên chia thành các giai đoạn rõ ràng:

1. **Nhận archive:** xác thực caller, kiểm tra quyền upload, giới hạn byte và ghi file đầu vào vào vùng riêng.
2. **Nhận diện định dạng:** kiểm tra chữ ký, định dạng và phương thức nén được hỗ trợ.
3. **Đọc metadata có giới hạn:** giới hạn số entry, độ dài tên, depth và tổng metadata.
4. **Kiểm tra từng entry:** từ chối absolute path, traversal, symlink, hard link, special file, tên bất hợp lệ và collision.
5. **Chuẩn bị staging:** tạo thư mục mới, riêng cho job, quyền truy cập tối thiểu và không có nội dung do caller khác kiểm soát.
6. **Giải nén có quota:** stream theo chunk, đếm byte thực tế, giới hạn file/total/time/CPU/RAM và dừng khi vượt ngưỡng.
7. **Kiểm tra nội dung:** scan malware, xác minh định dạng con, parse hoặc chuyển đổi trong sandbox nếu cần.
8. **Công bố kết quả:** chỉ chuyển tệp được chấp nhận sang vùng cuối cùng bằng thao tác có kiểm soát; giữ metadata owner/quyền do server đặt.
9. **Dọn dẹp:** xóa staging, archive tạm và file không được chấp nhận theo policy; ghi trạng thái job.
10. **Giám sát:** lưu số entry, byte, thời gian, kết quả scan, lỗi và lý do từ chối ở dạng an toàn.

```mermaid
flowchart TD
    Upload["Archive upload / import"] --> Auth["Authentication + authorization"]
    Auth --> Limit["Compressed size + format limits"]
    Limit --> Inspect["Inspect metadata and entries"]
    Inspect --> Safe{ "Paths, types and quotas valid?" }
    Safe -->|No| Reject["Reject and record reason"]
    Safe -->|Yes| Stage["Private staging directory"]
    Stage --> Extract["Streaming extraction with quotas"]
    Extract --> Scan["Content scan / format validation"]
    Scan --> Accept{ "All policy checks pass?" }
    Accept -->|No| Cleanup["Quarantine or delete staging"]
    Accept -->|Yes| Publish["Publish approved files"]
    Publish --> Audit["Inventory, audit and monitoring"]
    Cleanup --> Audit
    Reject --> Audit
```

## 9. Staging, atomic publish và quyền filesystem

Staging directory nên được tạo mới cho từng job bằng API tạo thư mục an toàn, với quyền chỉ worker sở hữu truy cập. Không dùng tên thư mục từ archive làm root. Không tái sử dụng thư mục staging còn dữ liệu từ job trước.

Các nguyên tắc:

- Tạo staging dưới một root riêng, có quota và không được phục vụ trực tiếp qua web.
- Dùng service account không có quyền ghi vào thư mục ứng dụng, cấu hình hoặc hệ thống.
- Không chạy extractor bằng root/Administrator nếu không cần.
- Không theo symlink trong quá trình tạo file; từ chối link từ archive.
- Tạo file mới bằng chế độ không ghi đè; collision phải khiến job thất bại hoặc entry bị từ chối theo policy.
- Không khôi phục owner, executable bit, ACL hoặc extended attributes do archive chỉ định.
- Chỉ publish sau khi toàn bộ archive đạt policy; dùng rename/move nguyên tử khi filesystem và kiến trúc hỗ trợ.
- Không để consumer khác đọc staging trong lúc extraction chưa hoàn tất.
- Dọn dẹp staging theo job ID và trạng thái; không xóa đường dẫn tùy ý lấy từ metadata archive.

### 9.1. TOCTOU và symlink race

TOCTOU (time-of-check to time-of-use) xảy ra khi đường dẫn được kiểm tra ở một thời điểm nhưng bị thay đổi trước khi ghi. Ví dụ, ứng dụng kiểm tra một thư mục con chưa phải symlink, sau đó một tiến trình khác thay nó bằng symlink trước khi file được tạo. Nếu extractor chạy trong thư mục có writer khác hoặc theo link có sẵn, kiểm tra containment ban đầu có thể không đủ.

Giảm rủi ro bằng cách dùng staging mới, không chia sẻ với tiến trình không tin cậy, từ chối link, không theo symlink và dùng API filesystem có khả năng mở file tương đối từ directory handle với cờ no-follow khi nền tảng hỗ trợ. Trên hệ thống nhạy cảm, cần thiết kế extraction dựa trên primitive filesystem an toàn của nền tảng thay vì chỉ kiểm tra chuỗi đường dẫn.

### 9.2. Không giải nén vào thư mục được phục vụ trực tiếp

Tệp sau giải nén có thể là HTML, SVG, script, cấu hình hoặc binary. Không đặt chúng vào webroot hay thư mục thực thi trước khi phân loại và kiểm tra. Nếu cần phân phối, dùng storage riêng, origin riêng, Content-Type chính xác và quyền truy cập phù hợp. Không cho phép một archive upload tạo ra file có thể được web server thực thi.

## 10. Ví dụ kiểm tra ZIP an toàn

Đoạn mã dưới đây minh họa các lớp kiểm tra cơ bản khi xử lý ZIP bằng Python. Đây là mẫu tham khảo cho một worker chạy trong staging mới, riêng tư, không có tiến trình không tin cậy khác ghi vào cùng thư mục. Nó từ chối đường dẫn bất thường và link/special entry, giới hạn số entry, kích thước mỗi file, tổng byte thực tế và tỷ lệ nén; nội dung được copy theo chunk.

```python
from pathlib import Path, PurePosixPath
import os
import stat
import unicodedata
import zipfile

MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_ENTRIES = 1000
MAX_FILE_BYTES = 100 * 1024 * 1024
MAX_TOTAL_BYTES = 500 * 1024 * 1024
MAX_RATIO = 100
CHUNK_SIZE = 1024 * 1024
WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def safe_zip_name(name: str) -> tuple[str, ...]:
    if not name or "\x00" in name or "\\" in name:
        raise ValueError("Tên entry không hợp lệ")

    raw_parts = name.rstrip("/").split("/")
    if any(part in ("", ".", "..") for part in raw_parts):
        raise ValueError("Path segment không hợp lệ")

    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts:
        raise ValueError("Không chấp nhận đường dẫn tuyệt đối")

    normalized_parts = tuple(unicodedata.normalize("NFC", part) for part in path.parts)
    for part in normalized_parts:
        if ":" in part or part.endswith((" ", ".")):
            raise ValueError("Tên không an toàn cho filesystem đích")
        if part.split(".", 1)[0].upper() in WINDOWS_RESERVED:
            raise ValueError("Tên thiết bị dành riêng trên Windows")
    return normalized_parts


def extract_zip_safely(archive_path: Path, staging_root: Path) -> None:
    if archive_path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("Archive vượt kích thước nén cho phép")

    root = staging_root.resolve(strict=True)
    if any(root.iterdir()):
        raise ValueError("Staging directory phải mới và rỗng")

    seen = set()
    total_written = 0

    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValueError("Archive có quá nhiều entry")

        for info in entries:
            parts = safe_zip_name(info.filename)
            mode = info.external_attr >> 16
            kind = stat.S_IFMT(mode)
            if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise ValueError("Không chấp nhận link hoặc special file")
            if info.flag_bits & 0x1:
                raise ValueError("Không hỗ trợ entry mã hóa")
            if info.file_size > MAX_FILE_BYTES:
                raise ValueError("Entry vượt kích thước cho phép")
            ratio = info.file_size / max(info.compress_size, 1)
            if ratio > MAX_RATIO:
                raise ValueError("Tỷ lệ nén vượt ngưỡng")

            target = root.joinpath(*parts).resolve(strict=False)
            if target != root and root not in target.parents:
                raise ValueError("Entry thoát khỏi staging directory")

            # Case-fold để từ chối collision trên cả filesystem phân biệt
            # và không phân biệt hoa/thường, giúp archive có tính portable.
            key = unicodedata.normalize("NFC", os.path.normcase(str(target))).casefold()
            if key in seen:
                raise ValueError("Tên entry bị trùng sau chuẩn hóa")
            seen.add(key)

            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with archive.open(info, "r") as source, target.open("xb") as output:
                while True:
                    chunk = source.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    written += len(chunk)
                    total_written += len(chunk)
                    if written > MAX_FILE_BYTES or total_written > MAX_TOTAL_BYTES:
                        raise ValueError("Vượt quota giải nén")
                    output.write(chunk)

            if written != info.file_size:
                raise ValueError("Kích thước thực tế không khớp metadata")
```

Các giới hạn trong ví dụ chỉ để minh họa và phải được điều chỉnh theo nghiệp vụ, dung lượng worker và quota thực tế. Đoạn mã không thay thế sandbox, timeout CPU/RAM, quota filesystem hoặc kiểm tra malware. Nó giả định staging root mới, rỗng, không có writer cạnh tranh và quyền filesystem đã được giới hạn. Với yêu cầu chống race nghiêm ngặt, cần dùng API mở file an toàn theo directory handle/no-follow của hệ điều hành.

Mẫu này cũng chủ động từ chối tên chứa backslash và archive mã hóa. Nếu sản phẩm cần hỗ trợ các trường hợp đó, hãy định nghĩa quy tắc riêng, kiểm thử đa nền tảng và không nới lỏng kiểm tra chỉ để chấp nhận mọi archive.

### 10.1. TAR và bộ lọc an toàn

TAR cần kiểm soát đặc biệt vì hỗ trợ symlink, hard link, device và metadata Unix. Một số phiên bản Python cung cấp extraction filter `data` để hạn chế các loại entry nguy hiểm khi giải nén TAR. Có thể dùng API filter này khi phiên bản runtime hỗ trợ và đã kiểm tra hành vi:

```python
import tarfile

with tarfile.open("input.tar.gz", "r:gz") as archive:
    archive.extractall(path="/srv/extract-staging/job-123", filter="data")
```

Không dùng filter `fully_trusted` cho archive không tin cậy. Extraction filter là lớp bảo vệ hữu ích nhưng không thay thế quota dung lượng, số entry, CPU/RAM, timeout, staging riêng, quyền tối thiểu và kiểm tra nội dung. Nếu runtime không hỗ trợ filter an toàn cần thiết, hãy nâng cấp hoặc tự xử lý entry theo policy đã được kiểm chứng; không gọi `extractall` mặc định trên archive không tin cậy.

## 11. Archive lồng nhau và đệ quy

Một archive có thể chứa file ZIP/TAR khác. Nếu ứng dụng tự động giải nén đệ quy mọi archive con, tác nhân có thể tạo chuỗi nhiều tầng khiến số entry và dung lượng tăng theo cấp số nhân hoặc vượt ngân sách.

Chính sách nên quy định:

- Có cần giải nén archive con hay không; mặc định không tự động đệ quy nếu nghiệp vụ không yêu cầu.
- Độ sâu tối đa, tổng số archive con và tổng số entry qua mọi tầng.
- Tổng byte sau giải nén cộng dồn cho cả cây archive, không reset quota ở mỗi tầng.
- Tổng thời gian/CPU/RAM và số worker cho toàn job.
- Định dạng được phép ở từng cấp và cách xử lý archive mã hóa.
- Cách phát hiện vòng lặp hoặc cùng một archive được lồng/nhập lại nhiều lần.
- Cách lưu trạng thái, quarantine và cleanup khi một tầng thất bại.

Không chỉ kiểm tra depth. Một archive có độ sâu thấp vẫn có thể chứa hàng nghìn archive con cùng một cấp. Cần kết hợp depth, count, byte và thời gian tổng.

## 12. Quét malware và kiểm tra nội dung sau giải nén

Giải nén thành công chỉ có nghĩa parser đã tạo được các entry; nó không chứng minh tệp là an toàn. Tệp sau giải nén có thể chứa macro, script, executable, HTML/SVG chủ động, tài liệu khai thác parser hoặc dữ liệu gây lỗi cho hệ thống indexing/preview.

Tùy mục đích, có thể cần:

- Antivirus hoặc malware scanning cập nhật chữ ký.
- Content disarm and reconstruction (CDR) cho các định dạng tài liệu được hỗ trợ.
- Parse lại định dạng bằng thư viện chuyên dụng trong sandbox.
- Kiểm tra loại tệp, magic bytes, kích thước và cấu trúc nội bộ.
- Từ chối file thực thi hoặc script nếu nghiệp vụ không cần.
- Chuyển ảnh sang định dạng chuẩn và loại bỏ metadata không cần thiết.
- Quét từng entry sau giải nén, không chỉ quét file archive bên ngoài.
- Giữ file chưa được kiểm tra trong quarantine và không phân phối cho người dùng khác.

Antivirus không đảm bảo phát hiện mọi mã độc và không thay thế giới hạn parser hoặc quyền filesystem. Một file có thể không chứa malware đã biết nhưng vẫn gây SSRF, XSS, parser crash hoặc lạm dụng nghiệp vụ khi được mở/xử lý.

## 13. Cô lập worker giải nén

Vì parser xử lý dữ liệu phức tạp từ bên ngoài, nên chạy extraction trong môi trường có quyền tối thiểu và giới hạn tài nguyên.

Các kiểm soát:

- Chạy dưới user/service account riêng, không có quyền admin/root.
- Giới hạn filesystem chỉ vào input read-only, staging và vùng output cần thiết.
- Không mount thư mục cấu hình, secret, socket quản trị hoặc filesystem host không cần thiết.
- Tắt network egress hoặc chỉ cho phép endpoint cần thiết; parser thường không cần Internet.
- Giới hạn CPU, memory, process count, file descriptor, disk và thời gian chạy.
- Dùng container/VM/sandbox được cấu hình an toàn, cập nhật runtime và thư viện parser.
- Giới hạn concurrency và queue depth để tránh nhiều job nặng cùng lúc.
- Thu hồi worker hoặc hủy container sau mỗi job theo mô hình phù hợp.
- Không thực thi file vừa giải nén; việc cài đặt hoặc chạy package cần pipeline riêng có kiểm soát.

Container không tự động là ranh giới an toàn nếu chạy privileged, mount host rộng hoặc dùng credential có quyền cao. Cần review cấu hình runtime, network, volume, capability và service identity.

## 14. Theo dõi, log và cảnh báo

Log extraction cần giúp trả lời archive nào được xử lý, bởi ai, worker nào, bao nhiêu entry/byte và vì sao bị từ chối. Không ghi nội dung file hoặc mật khẩu archive vào log mặc định.

Metadata nên ghi:

- Job ID, archive ID/hash và nguồn gửi đã xác thực.
- Định dạng nhận diện, parser/library version và thời điểm.
- Số entry, tổng byte nén, byte giải nén, tỷ lệ nén và thời gian xử lý.
- Số entry bị bỏ qua/từ chối theo nhóm lý do.
- Số symlink/special entry phát hiện và chính sách xử lý.
- Kết quả scan/validation và trạng thái quarantine/publish.
- Worker identity, resource usage và lỗi parser đã chuẩn hóa.
- Trạng thái cleanup và thời gian lưu trữ.

Không ghi secret, mật khẩu archive, dữ liệu cá nhân hoặc nội dung tài liệu đầy đủ. Nếu cần lưu bằng chứng, dùng hash, entry name đã redacted hoặc metadata tối thiểu, có phân quyền và retention.

Các cảnh báo hữu ích:

- Tỷ lệ nén hoặc tổng byte giải nén vượt baseline.
- Số entry, độ sâu hoặc thời gian xử lý tăng bất thường.
- Nhiều path traversal, absolute path, symlink hoặc special entry bị từ chối.
- Worker dùng CPU/RAM/disk gần ngưỡng hoặc bị kill do quota.
- Archive lỗi parser lặp lại từ cùng nguồn hoặc cùng tenant.
- Tệp có loại nội dung không được phép hoặc scan phát hiện mã độc.
- Worker cố truy cập mạng hoặc filesystem ngoài phạm vi.
- Staging directory không được cleanup sau khi job kết thúc.

Một archive bị từ chối không nhất thiết là tấn công; có thể là file lỗi hoặc được tạo bởi công cụ khác. Kết hợp nguồn, tần suất, nội dung metadata và hành vi worker để phân loại.

## 15. Quy trình review archive extraction có kiểm soát

Một đợt review nên theo thứ tự từ nguồn đến nơi tệp được sử dụng:

1. **Chốt phạm vi:** xác định API, worker, pipeline, storage, định dạng và môi trường được phép kiểm tra.
2. **Thu thập luồng:** lập sơ đồ upload, lưu archive, queue, parser, staging, scan và publish.
3. **Kiểm tra thư viện:** xác định parser/version, security advisory, cách xử lý path, symlink, special file và metadata.
4. **Kiểm tra path policy:** thử tên tuyệt đối, `..`, separator hỗn hợp, drive/UNC, Unicode, reserved name và collision bằng archive thử nghiệm.
5. **Kiểm tra link/file type:** xác minh symlink, hard link, FIFO, device và executable bit bị từ chối hoặc xử lý đúng policy.
6. **Kiểm tra quota:** xác minh giới hạn compressed bytes, actual extracted bytes, entry count, file size, ratio, nested depth, CPU/RAM và timeout.
7. **Kiểm tra filesystem:** xác minh staging mới, quyền tối thiểu, không theo symlink, không ghi đè và cleanup.
8. **Kiểm tra nội dung:** xác minh scan, quarantine, file type validation và cách phân phối sau publish.
9. **Kiểm tra cô lập:** xác minh worker không có quyền host/admin, secret hoặc network không cần thiết.
10. **Kiểm tra telemetry:** xác minh log/alert có metadata cần thiết nhưng không lưu nội dung nhạy cảm.
11. **Khắc phục và xác minh:** sửa policy/parser, chạy lại test hợp lệ và không hợp lệ, cập nhật inventory.

Chỉ kiểm thử archive extraction trên tài sản thuộc phạm vi được phép. Dùng archive thử nghiệm vô hại và thư mục tạm. Không thử archive bomb thật, không tạo file khổng lồ hoặc gây cạn disk trên production. Có thể kiểm tra quota bằng dữ liệu mô phỏng nhỏ và cấu hình giới hạn thấp trong môi trường thử nghiệm.

## 16. Ví dụ: dịch vụ import tài liệu

Một nền tảng cho phép khách hàng tải lên ZIP chứa hóa đơn và tệp CSV. Worker nhận job từ queue, giải nén vào thư mục `uploads/{customerId}/`, sau đó đọc CSV và tạo bản ghi.

Review phát hiện ba điểm yếu: `customerId` lấy trực tiếp từ payload, tên entry được nối với đường dẫn đích và worker chạy bằng tài khoản có quyền ghi vào thư mục chia sẻ của ứng dụng. Ngoài ra, chưa có giới hạn tổng byte sau giải nén.

Thiết kế cải thiện:

- Lấy tenant/customer identity từ job đã xác thực và kiểm tra quyền trước khi xử lý.
- Lưu archive trong vùng input read-only với job ID do server tạo.
- Tạo staging mới cho từng job, quyền chỉ worker truy cập.
- Chỉ cho phép ZIP với regular file và directory; từ chối link/special entry.
- Kiểm tra canonical path, collision và reserved name trước khi tạo file.
- Giới hạn archive bytes, entry count, từng file, tổng byte thực tế, thời gian và concurrency.
- Đọc CSV bằng parser cập nhật trong sandbox, giới hạn số dòng/cột và xác thực schema.
- Scan và kiểm tra file trước khi publish vào storage riêng theo tenant.
- Không cho tệp upload được thực thi hoặc phục vụ dưới origin ứng dụng.
- Dọn staging theo job status và lưu audit metadata đã redacted.

Nếu một entry có đường dẫn thoát root, worker từ chối toàn archive hoặc entry theo policy đã công bố, ghi lý do và không publish dữ liệu một phần. Việc xử lý thất bại phải dọn staging và không để trạng thái import nửa chừng gây sai lệch nghiệp vụ.

## 17. Checklist kiểm thử

Thực hiện bằng archive mẫu trong môi trường thử nghiệm:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Archive hợp lệ trong allowlist | Được giải nén trong staging và qua các bước scan/validation |
| Entry có `../` hoặc absolute path | Bị từ chối; không tạo tệp ngoài staging |
| Entry có drive prefix hoặc UNC path | Bị từ chối theo policy đa nền tảng |
| Tên chứa separator hỗn hợp hoặc NUL | Bị từ chối hoặc xử lý theo quy tắc chuẩn hóa đã định nghĩa |
| Symlink/hard link trong archive | Bị từ chối nếu không có yêu cầu hỗ trợ rõ ràng |
| FIFO/device/socket entry | Bị từ chối |
| Duplicate hoặc tên collision sau canonicalization | Không ghi đè; job bị từ chối hoặc entry bị loại theo policy |
| Entry vượt file size limit | Dừng trước khi vượt quota |
| Tổng byte giải nén vượt giới hạn | Dừng stream, cleanup staging và ghi lý do |
| Entry count hoặc nested depth vượt ngưỡng | Bị từ chối trước khi tiêu thụ tài nguyên không giới hạn |
| Archive mã hóa/định dạng không hỗ trợ | Bị từ chối hoặc chuyển quy trình được phê duyệt |
| Parser gặp dữ liệu hỏng | Lỗi được cô lập; không publish kết quả một phần |
| Worker không có quyền ghi ra ngoài staging | Thử nghiệm xác nhận quyền bị giới hạn |
| Job hoàn tất hoặc thất bại | Staging và file tạm được cleanup theo policy |
| Log/telemetry | Không chứa mật khẩu archive hoặc nội dung nhạy cảm |

Lưu archive ID/hash, job ID, cấu hình quota, thời điểm và kết quả; không lưu archive chứa dữ liệu thật nếu không cần thiết. Kiểm tra cả đường thành công để bảo đảm giới hạn không làm hỏng tệp hợp lệ trong nhu cầu nghiệp vụ.

## 18. Sai lầm thường gặp

- **Nối tên entry vào destination bằng chuỗi:** tạo nguy cơ Zip Slip/path traversal.
- **Chỉ tìm chuỗi `../`:** bỏ sót absolute path, drive/UNC, separator khác và chuẩn hóa đa nền tảng.
- **Resolve path nhưng vẫn cho symlink:** entry có thể đi ra ngoài staging qua link.
- **Giải nén vào webroot hoặc thư mục ứng dụng:** tệp chủ động có thể được phục vụ hoặc thực thi trong ngữ cảnh có quyền.
- **Tin kích thước khai báo trong metadata:** decompressor có thể tạo nhiều byte hơn dự kiến hoặc metadata không đáng tin.
- **Chỉ giới hạn tỷ lệ nén:** bỏ sót archive có nhiều entry, CPU cao hoặc tổng dung lượng lớn.
- **Chỉ giới hạn byte mà không giới hạn entry count:** hàng loạt file rỗng vẫn tiêu tốn inode và metadata.
- **Cho phép nested archive không giới hạn:** tạo đệ quy và tổng chi phí không kiểm soát.
- **Khôi phục symlink, owner hoặc executable bit:** cho archive kiểm soát filesystem metadata.
- **Chạy extractor bằng quyền admin/root:** tăng tác động khi parser hoặc path policy có lỗi.
- **Dùng `extractall` mặc định cho dữ liệu không tin cậy:** bỏ qua kiểm soát entry/path/quota cần thiết.
- **Chỉ scan archive bên ngoài:** file con sau giải nén có thể chứa nội dung nguy hiểm.
- **Dựa vào antivirus như biện pháp duy nhất:** không ngăn path traversal, archive bomb hoặc parser exploit.
- **Không cleanup staging:** để lại dữ liệu, chiếm disk và tạo nguy cơ job sau đọc nhầm.
- **Không kiểm tra cache/origin sau publish:** tệp được chấp nhận có thể bị phân phối với quyền hoặc Content-Type sai.

## 19. Tự kiểm tra

1. Vì sao Zip Slip có thể xảy ra dù archive được giải nén vào một thư mục cụ thể?
2. Vì sao kiểm tra `..` bằng tìm kiếm chuỗi là chưa đủ để bảo vệ đường dẫn trên nhiều hệ điều hành?
3. Symlink và hard link có thể làm thay đổi kết quả ghi file như thế nào?
4. Archive bomb có những dạng nào ngoài tỷ lệ nén cao?
5. Vì sao phải giới hạn cả byte giải nén thực tế, entry count, CPU/time và nested depth?
6. Vì sao không nên khôi phục owner, permission hoặc special file từ archive không tin cậy?
7. Staging riêng, atomic publish và quyền tối thiểu giúp giảm rủi ro gì?
8. Vì sao quét archive bên ngoài không thay thế việc kiểm tra từng file sau giải nén?
9. Inventory cần ghi những gì để nối nguồn archive, parser, staging, worker identity và tài nguyên đầu ra?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê các đường giải nén, đánh giá path và metadata trong archive, ngăn ghi ra ngoài vùng được phép, giới hạn tài nguyên, cô lập parser và kiểm tra nội dung trước khi publish. Archive extraction an toàn cần kết hợp policy đường dẫn, xử lý link, quota thực tế, parser được cập nhật, quyền filesystem tối thiểu và giám sát xuyên suốt vòng đời của file/resource.
