# Kiểm tra đường dẫn và liên kết khi giải nén dữ liệu dùng lại

Pipeline CI/CD thường lưu cache, workspace, build output và dữ liệu trung gian dưới dạng archive để job sau có thể tải lại. Archive có thể đến từ một job khác, một runner trước đó, artifact store, dependency proxy hoặc hệ thống cache dùng chung. Khi giải nén, tên file và metadata bên trong archive được xử lý như đầu vào. Nếu pipeline tin tưởng chúng mà không kiểm tra, một entry có thể ghi file ra ngoài thư mục đích, tạo liên kết trỏ đến dữ liệu nhạy cảm hoặc làm thay đổi file mà bước đặc quyền sẽ sử dụng.

Một archive không cần chứa chương trình thực thi mới gây ra rủi ro. Chỉ một đường dẫn được đặt sai, một symlink trỏ ra ngoài workspace hoặc một hard link được xử lý không đúng cũng có thể khiến file được ghi đè, đọc nhầm hoặc chuyển sang vị trí không dự kiến. Các vấn đề này thường được gọi chung là path traversal hoặc Zip Slip, nhưng chúng xuất hiện ở nhiều định dạng và công cụ: ZIP, TAR, package cache, artifact bundle và các định dạng archive khác.

Giải nén an toàn cần kiểm tra cả đường dẫn, loại entry, liên kết, metadata và giới hạn tài nguyên. Việc kiểm tra phải diễn ra trước khi ghi dữ liệu; thao tác ghi phải bảo đảm không đi theo symlink hoặc đường dẫn đã bị thay đổi; và dữ liệu chỉ được đưa vào cache/workspace chính thức sau khi toàn bộ archive vượt qua kiểm tra. Với dữ liệu được dùng lại ở job có mức đặc quyền cao hơn, cần thêm kiểm chứng nguồn, digest, provenance và phân tách trust tier.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích path traversal, Zip Slip và rủi ro từ symlink/hardlink trong archive.
- Chuẩn hóa và kiểm tra đường dẫn trước khi tạo file hoặc thư mục.
- Phát hiện đường dẫn tuyệt đối, segment đi lên, ký tự phân cách khác nhau và tên gây nhầm giữa Linux/Windows.
- Xử lý symlink, hard link và file đặc biệt theo policy an toàn.
- Ngăn việc ghi file qua symlink hoặc thay đổi đường dẫn giữa lúc kiểm tra và lúc ghi.
- Giới hạn số entry, kích thước giải nén, độ sâu và tỷ lệ nén để chống archive bomb.
- Giải nén vào staging riêng, kiểm tra toàn bộ kết quả rồi mới promote vào cache/workspace.
- Thiết kế kiểm thử và giám sát cho archive được dùng lại giữa các job khác trust tier.

## 1. Vì sao dữ liệu dùng lại cần được xem là đầu vào không tin cậy

### Cache và workspace có thể mang dữ liệu qua ranh giới job

Cache giúp tăng tốc build bằng cách lưu package đã tải, compiler output, dependency, generated file hoặc thư mục công cụ. Workspace artifact có thể chuyển file từ job build sang job scan hoặc deploy. Khi dữ liệu được đóng gói rồi giải nén ở một job khác, job nhận đang xử lý dữ liệu do một tiến trình khác tạo ra.

Nguồn dữ liệu có thể bao gồm:

- Cache được ghi bởi job pull request hoặc branch chưa review.
- Archive do runner trước tạo ra nhưng host đó có thể đã bị xâm nhập.
- Artifact từ repository khác hoặc workflow reusable.
- Package bundle được tải từ registry hoặc proxy.
- Workspace snapshot được lưu trong object storage.
- Archive được tạo từ công cụ build hoặc plugin bên thứ ba.

Một cache key đúng không chứng minh nội dung cache an toàn. Tên file, checksum hoặc metadata có thể bị đầu độc nếu nguồn ghi cache không được xác thực. Hãy phân loại nguồn và quyền của job tạo dữ liệu trước khi cho job khác sử dụng.

### Rủi ro khi giải nén

Một entry trong archive thường có tên đường dẫn tương đối với thư mục gốc. Nếu tên chứa segment đi lên như `../outside.txt`, đường dẫn tuyệt đối hoặc cú pháp ổ đĩa/UNC, thư viện giải nén có thể ghi ra ngoài thư mục đích nếu không kiểm tra. Đây là dạng path traversal.

Liên kết tạo thêm một lớp phức tạp:

- Symlink có thể trỏ đến một vị trí bên ngoài cây giải nén.
- Một entry tiếp theo có thể ghi thông qua symlink đã được tạo trước đó.
- Chuỗi symlink có thể dẫn đến vị trí khác với đường dẫn ban đầu.
- Hard link có thể tham chiếu đến một file khác trong archive hoặc hệ thống, tùy định dạng và cách xử lý.
- Reparse point trên Windows có thể làm thay đổi cách đường dẫn được phân giải.
- Một thư mục đã được kiểm tra có thể bị thay bằng liên kết trước khi bước ghi file sử dụng nó.

Ngoài việc ghi ra ngoài, archive còn có thể tạo file đặc biệt, ghi đè file hiện có, tạo tên trùng sau chuẩn hóa hoặc làm cạn dung lượng bằng dữ liệu nén có kích thước giải nén rất lớn.

### Hệ quả đối với pipeline

Nếu archive được giải nén vào runner có quyền cao, hậu quả có thể gồm:

- Ghi đè runner agent, script build hoặc cấu hình workflow.
- Thay binary trong PATH mà job release sẽ gọi.
- Ghi file vào thư mục credential hoặc cấu hình cloud.
- Đầu độc cache mà job đặc quyền dùng lại.
- Thay artifact hoặc test report trước security gate.
- Làm hỏng workspace của job khác hoặc gây từ chối dịch vụ do hết dung lượng.
- Tạo liên kết khiến bước sau đọc nhầm file ngoài vùng dữ liệu dự kiến.

## 2. Mô hình đường dẫn an toàn

### Chọn một thư mục gốc cố định

Mỗi lần giải nén cần có một destination root riêng, mới và không do archive kiểm soát. Ví dụ, job có thể tạo một thư mục staging bên trong vùng làm việc riêng:

```text
/runner/work/job-123/staging/
/runner/work/job-123/staging/cache-data/
```

Thư mục gốc cần được tạo bởi tiến trình quản lý job với quyền phù hợp. Không lấy destination root từ tên entry, metadata trong archive hoặc biến do pull request tự đặt. Không giải nén trực tiếp vào thư mục home, thư mục cài tool, thư mục agent hoặc cache dùng chung.

### Xác thực đường dẫn theo từng thành phần

Đối với mỗi entry, kiểm tra tên đường dẫn trước khi ghép với destination root:

- Từ chối byte NUL và tên rỗng không hợp lệ.
- Từ chối đường dẫn tuyệt đối.
- Từ chối UNC path, drive prefix hoặc cú pháp thiết bị của Windows.
- Chuẩn hóa dấu phân cách theo một quy tắc duy nhất; không để `\` và `/` được hiểu khác nhau giữa các nền tảng.
- Tách thành các path segment và từ chối segment `..`.
- Xử lý segment `.` và dấu phân cách lặp theo policy nhất quán.
- Từ chối tên chứa cú pháp có thể thay đổi cách diễn giải trên nền tảng đích.
- Kiểm tra đường dẫn sau canonicalization vẫn nằm bên dưới destination root.
- Phát hiện tên trùng sau khi chuẩn hóa hoặc so sánh không phân biệt hoa thường.

Không dùng phép kiểm tra chuỗi đơn giản kiểu `candidate.StartsWith(root)`. Hai đường dẫn có thể có cùng tiền tố văn bản nhưng nằm ở hai thư mục khác nhau. Hãy so sánh theo cấu trúc path segment hoặc dùng API bảo đảm đường dẫn nằm bên dưới thư mục gốc.

### Chuẩn hóa đa nền tảng

Archive có thể được tạo trên Linux rồi giải nén trên Windows, hoặc ngược lại. Một tên hợp lệ trên nền tảng này có thể được diễn giải khác trên nền tảng khác.

Các trường hợp cần xem xét:

| Trường hợp | Rủi ro |
|---|---|
| `../outside.txt` | Segment đi lên khỏi thư mục đích |
| `/etc/config` | Đường dẫn tuyệt đối trên Unix |
| `C:\Tools\file.exe` | Drive path trên Windows |
| `\\server\share\file` | UNC path |
| `folder\..\outside` | Dấu phân cách ngược có thể được hiểu như separator |
| `name:stream` | Alternate data stream trên NTFS |
| `CON`, `NUL`, `COM1` | Tên thiết bị dành riêng trên Windows |
| `folder.` hoặc `folder ` | Tên có dấu chấm/khoảng trắng cuối có thể bị chuẩn hóa |
| Hai tên khác hoa thường | Có thể va chạm trên filesystem không phân biệt hoa thường |
| Hai dạng Unicode tương đương | Có thể hiển thị giống nhau nhưng tạo tên hoặc va chạm khác nhau |

Chọn một quy tắc canonicalization cho nền tảng đích. Với hệ thống đa nền tảng, nên từ chối tên không thể biểu diễn nhất quán. Chuẩn hóa Unicode để so sánh và phát hiện collision; không âm thầm đổi tên file theo cách làm thay đổi nội dung hoặc đường dẫn mà bước sau mong đợi.

### Kiểm tra va chạm tên

Ngay cả khi từng path riêng lẻ không vượt ra ngoài root, hai entry có thể trở thành cùng một tên sau chuẩn hóa. Ví dụ, một archive có `Readme` và `README`; trên filesystem không phân biệt hoa thường, hai entry có thể ghi đè nhau. Cũng cần phát hiện:

- Entry lặp lại cùng path.
- Một entry khai báo `a` là file, entry khác cần `a/b` là thư mục.
- Tên Unicode khác biểu diễn nhưng tương đương sau normalization.
- Tên có dấu chấm hoặc khoảng trắng cuối bị Windows loại bỏ.
- Entry file và directory có cùng tên.
- Tên khác nhau trong archive nhưng trùng theo quy tắc của destination filesystem.

Tạo một canonical key cho từng path và từ chối collision trước khi ghi bất kỳ nội dung nào.

## 3. Kiểm tra symlink, hard link và file đặc biệt

### Mặc định từ chối liên kết từ archive không tin cậy

Với cache và workspace dùng lại, policy đơn giản và an toàn thường là chỉ chấp nhận thư mục và regular file. Từ chối symlink, hard link, junction, reparse point và các loại entry không cần thiết.

Lý do:

- Symlink có thể chuyển hướng thao tác ghi hoặc đọc ra ngoài destination root.
- Hard link có thể làm hai path cùng tham chiếu một nội dung, gây khó kiểm soát ghi đè.
- Junction/reparse point có thể chuyển hướng đường dẫn theo cơ chế của Windows.
- Link chain có thể khiến một path an toàn ban đầu dẫn đến vị trí khác sau khi một link khác được tạo.
- Archive không cần tạo link để phục hồi hầu hết cache build thông thường.

Nếu một định dạng dữ liệu hợp lệ cần symlink, xử lý bằng policy riêng và thư viện hỗ trợ an toàn; không tự động bật mọi loại link chỉ để giữ nguyên metadata.

### Nếu phải cho phép symlink

Chỉ cho phép khi có nhu cầu rõ ràng và kiểm soát được:

1. Target phải là đường dẫn tương đối, không phải absolute/UNC/drive path.
2. Chuẩn hóa target theo vị trí của link, không theo current working directory.
3. Resolve toàn bộ chuỗi liên kết và xác nhận target cuối cùng nằm bên trong destination root.
4. Từ chối link trỏ đến chính nó, vòng lặp hoặc link chain không xác định.
5. Không cho phép một entry khác ghi file thông qua symlink đã tạo.
6. Tạo các link sau khi regular file và thư mục đã được giải nén, nếu định dạng và use case cho phép.
7. Không đi theo link khi kiểm tra inventory hoặc thực hiện cleanup.
8. Kiểm thử trên filesystem và nền tảng đích thực tế.

Chỉ kiểm tra target trực tiếp là chưa đủ nếu target lại là một symlink khác. Cần resolve toàn bộ chuỗi trong một môi trường không bị job khác thay đổi.

### Hard link cần policy riêng

Hard link không giống symlink: nó tạo thêm một tên cho cùng file object. Một số định dạng archive cho phép hard link tham chiếu đến entry khác. Nếu chấp nhận, phải xác minh target là regular file đã được chấp nhận và nằm trong cùng cây giải nén; không cho phép target tuyệt đối hoặc trỏ đến file ngoài root. Với cache/workspace thông thường, từ chối hard link giúp đơn giản hóa kiểm soát.

### Từ chối file đặc biệt và metadata nguy hiểm

Chỉ chấp nhận regular file và directory nếu không có yêu cầu khác. Từ chối:

- FIFO, socket và block/character device.
- Entry có kiểu không xác định hoặc không được thư viện hỗ trợ.
- File setuid/setgid hoặc permission mở rộng ngoài policy.
- Owner/group ID do archive chỉ định.
- ACL, extended attribute hoặc alternate stream không cần thiết.
- Sparse file hoặc metadata có thể tạo mức sử dụng storage bất thường nếu không có kiểm soát.

Không khôi phục quyền owner, group hoặc permission đặc quyền từ archive không tin cậy. Áp dụng quyền do pipeline định nghĩa sau khi ghi file.

## 4. Ngăn symlink traversal và race condition khi ghi file

### Kiểm tra trước rồi ghép path chưa đủ

Một quy trình ngây thơ có thể kiểm tra path, xác nhận nó nằm trong root rồi gọi hàm mở file theo đường dẫn. Giữa hai bước, một thư mục có thể bị thay bằng symlink hoặc reparse point. Đây là race condition kiểu time-of-check/time-of-use (TOCTOU).

Vấn đề đặc biệt nghiêm trọng khi:

- Nhiều process hoặc job có thể ghi vào cùng staging directory.
- Runner tái sử dụng workspace.
- Một bước khác chạy song song có thể thay đổi cây thư mục.
- Cleanup hoặc extraction không khóa quyền sở hữu thư mục.
- Thư viện giải nén tự tạo link rồi tiếp tục ghi các entry sau.

### Dùng API ghi file có ràng buộc với thư mục gốc

Ưu tiên thư viện hoặc API an toàn được nền tảng hỗ trợ:

- Trên Linux, dùng API mở file tương đối với directory handle, không đi theo symlink và bảo đảm resolve nằm bên dưới root; khi phù hợp, cơ chế như `openat2` với ràng buộc `RESOLVE_BENEATH`/`RESOLVE_NO_SYMLINKS` có thể hỗ trợ.
- Với API POSIX khác, thao tác tương đối qua directory file descriptor và cờ không theo symlink có thể giảm rủi ro, nhưng cần xử lý từng segment và kiểm tra loại file.
- Trên Windows, mở theo handle, kiểm tra reparse point và dùng API không tự động theo link trong các bước nhạy cảm.
- Dùng thư viện giải nén có chế độ safe extraction đã được duy trì và kiểm tra phiên bản; không giả định mọi hàm `extract` đều an toàn.

Không xây dựng cơ chế an toàn chỉ bằng cách ghép chuỗi, gọi `realpath` một lần rồi mở path thông thường. Kiểm tra và ghi phải gắn với cùng thư mục gốc được bảo vệ khỏi thay đổi bởi process khác.

### Cô lập thư mục staging

Tạo staging directory mới cho mỗi lần giải nén:

- Parent directory do runner manager sở hữu.
- Permission chỉ cho tài khoản job hoặc extractor được ghi.
- Không chia sẻ staging với job khác.
- Không đặt staging bên trong thư mục đặc quyền có file cần bảo vệ.
- Không cho archive quyết định tên staging hoặc parent path.
- Hủy staging khi kiểm tra thất bại.
- Chỉ promote sau khi toàn bộ bước xác minh hoàn tất.

Nếu job có thể chạy đồng thời, dùng ID duy nhất cho staging và không tái sử dụng thư mục cũ.

## 5. Quy trình giải nén an toàn

### Giai đoạn 1: xác minh nguồn archive

Trước khi giải nén:

- Xác định job/repository/workflow đã tạo archive.
- Kiểm tra quyền đọc archive và trust tier của nguồn.
- Xác minh digest hoặc checksum so với metadata đáng tin cậy.
- Kiểm tra chữ ký/provenance nếu archive là artifact cần tin cậy.
- Xác nhận archive thuộc đúng run, commit hoặc build ID.
- Không dùng tag mutable hoặc tên file làm định danh nội dung duy nhất.

Checksum giúp phát hiện nội dung thay đổi khi giá trị tham chiếu đáng tin cậy; nó không chứng minh publisher an toàn nếu checksum đến từ cùng nguồn đã bị xâm nhập.

### Giai đoạn 2: liệt kê và kiểm tra toàn bộ entry

Trước khi ghi dữ liệu, đọc metadata archive và kiểm tra:

- Path đã chuẩn hóa, không tuyệt đối và không có segment đi lên.
- Không có path collision hoặc entry trùng.
- Loại entry được cho phép.
- Link target hợp lệ theo policy hoặc bị từ chối.
- Kích thước, số lượng file, độ sâu thư mục và tổng dung lượng nằm trong giới hạn.
- Metadata permission/owner không mở rộng quyền.
- Không có tên đặc biệt hoặc cú pháp không tương thích với destination filesystem.

Nếu một entry không đạt, từ chối toàn bộ archive. Không bỏ qua một entry nguy hiểm rồi tiếp tục dùng phần còn lại trừ khi định dạng và nghiệp vụ có cơ chế lọc được thiết kế rõ ràng, có log và được review.

### Giai đoạn 3: giải nén vào staging riêng

- Tạo thư mục staging mới, permission hạn chế.
- Dùng API safe extraction với destination root cố định.
- Không theo symlink hoặc reparse point.
- Chỉ tạo regular file và directory theo allowlist.
- Không khôi phục owner, group, ACL hoặc permission đặc quyền từ archive.
- Dùng file create-new để tránh ghi đè file đã có.
- Áp dụng quota về file count, kích thước, CPU và thời gian.
- Ghi log path canonical, loại entry và kết quả kiểm tra; không ghi secret trong nội dung file.

### Giai đoạn 4: kiểm tra cây sau giải nén

Sau khi giải nén:

- Duyệt cây mà không đi theo symlink.
- Xác nhận mọi file nằm bên dưới staging root.
- Xác nhận không có link, reparse point hoặc file đặc biệt ngoài policy.
- Kiểm tra số file và tổng dung lượng thực tế.
- Kiểm tra permission và owner theo baseline.
- Quét malware/secrets nếu phù hợp.
- So sánh inventory/digest với manifest đã được xác minh nếu có.
- Đảm bảo không có file bất ngờ trong thư mục công cụ hoặc vị trí nhạy cảm.

Kiểm tra sau giải nén là lớp xác nhận bổ sung. Nó không thay thế kiểm tra trước khi ghi vì một file đã ghi ra ngoài root thì hậu kiểm trong staging không thể đảo ngược tác động đó.

### Giai đoạn 5: promote nguyên tử

Chỉ khi toàn bộ kiểm tra đạt:

- Chuyển staging vào vị trí cache/workspace versioned mới.
- Thực hiện rename/atomic move trên cùng filesystem nếu nền tảng hỗ trợ.
- Không ghi đè một cache đang được job khác sử dụng.
- Gắn metadata gồm digest, source run, trust tier, thời gian và phiên bản extractor.
- Đánh dấu cache là immutable sau khi promote nếu mô hình cho phép.
- Cấp quyền đọc cho đúng nhóm job.

Nếu promote thất bại, giữ bản cũ theo policy và xóa staging không hợp lệ. Không để job sau đọc một cây dữ liệu đang được giải nén dở.

## 6. Chống archive bomb và lạm dụng tài nguyên

### Giới hạn kích thước sau giải nén

Một archive nhỏ có thể giải nén thành dữ liệu rất lớn. Chỉ giới hạn kích thước file archive không đủ. Cần kiểm tra và áp dụng:

- Tổng kích thước giải nén tối đa.
- Kích thước tối đa cho mỗi entry.
- Số lượng entry tối đa.
- Độ sâu thư mục tối đa.
- Tỷ lệ giữa kích thước giải nén và kích thước nén.
- Thời gian giải nén và CPU budget.
- Số lượng file rỗng hoặc entry metadata bất thường.
- Giới hạn disk quota của staging.

Khi đọc archive streaming, đếm số byte thực tế được ghi; không chỉ tin kích thước khai báo trong header vì metadata có thể sai hoặc bị cố ý thao túng.

### Kiểm soát archive lồng nhau

Một archive có thể chứa archive khác. Nếu pipeline tự động giải nén đệ quy, số lớp và tổng dung lượng có thể tăng mạnh. Đặt giới hạn độ sâu và tổng ngân sách cho toàn bộ chuỗi. Chỉ giải nén archive lồng nhau khi workflow cần, với cùng chính sách path/link và quota ở từng lớp.

### Dừng an toàn khi vượt giới hạn

Khi vượt quota hoặc timeout:

- Dừng extraction.
- Xóa staging theo cách không đi theo link.
- Không promote cache.
- Ghi log nguyên nhân và archive digest.
- Cảnh báo nếu nguồn archive đến từ job/repository ít tin cậy.
- Không retry vô hạn với cùng archive.

## 7. Kiểm soát archive theo nền tảng và định dạng

### ZIP

ZIP có thể lưu path, external attributes, symlink metadata và entry trùng. Cần:

- Kiểm tra tên entry trước khi gọi extraction API.
- Không giả định mọi thư viện xử lý backslash giống nhau.
- Kiểm tra Unix mode/external attributes để phát hiện symlink hoặc file đặc biệt.
- Từ chối entry trùng và collision sau normalization.
- Không cho entry ghi đè file đã có trong staging.
- Kiểm tra kích thước giải nén thực tế và compression ratio.
- Không tin thư mục đích do archive chỉ định.

### TAR và các biến thể

TAR có thể lưu symlink, hard link, device entry, owner/group, permission và extended header. Cần:

- Kiểm tra type flag của từng member.
- Từ chối link và special file theo mặc định.
- Kiểm tra cả tên member và link target.
- Không khôi phục owner/group hoặc setuid/setgid từ archive.
- Kiểm soát PAX/GNU long-name và extended metadata.
- Dùng chế độ safe extraction của thư viện đã được cập nhật khi có.
- Giới hạn sparse file và kích thước thực tế.

### Windows và reparse point

Khi giải nén trên Windows:

- Từ chối drive path, UNC path, device path và alternate data stream ngoài policy.
- Kiểm tra tên thiết bị dành riêng và dấu chấm/khoảng trắng cuối.
- Kiểm tra case-insensitive collisions.
- Phát hiện reparse point, junction và symlink.
- Không dùng quyền Administrator chỉ để giải nén archive.
- Tạo staging trên volume có ACL riêng và giới hạn dung lượng.
- Dùng API thao tác qua handle để giảm nguy cơ path substitution.

### Linux và Unix

Trên Linux/Unix:

- Từ chối absolute path và segment `..`.
- Từ chối FIFO, socket, block device và character device.
- Không khôi phục owner/group, setuid/setgid hoặc capability từ archive.
- Kiểm tra symlink và hard link.
- Dùng directory handle và API chống symlink traversal.
- Áp dụng umask/permission mặc định hạn chế.
- Kiểm soát mount, filesystem và quota của staging.

## 8. Giữ cache/workspace tách biệt theo trust tier

### Không chia sẻ dữ liệu writable giữa job khác mức tin cậy

Cache key cần chứa đủ thông tin để tránh job ít tin cậy ghi dữ liệu cho job đặc quyền sử dụng. Các chiều có thể gồm:

- Repository hoặc project identity.
- Branch/ref và commit.
- Trust tier hoặc nguồn trigger.
- Toolchain/image digest.
- OS và kiến trúc.
- Lockfile hash hoặc dependency manifest.
- Phiên bản schema của cache.

Không đưa secret vào cache key; key có thể xuất hiện trong log. Cache của pull request từ fork không nên được ghi vào namespace release/deploy.

### Cache đọc-only cho job tiêu thụ

Sau khi cache được xác minh và promote, cấp quyền đọc-only cho job sử dụng. Job không nên sửa cache đã được phê duyệt. Nếu cần cập nhật, tạo cache version mới trong staging và promote theo quy trình.

Không dựa vào tên cache như `trusted` hoặc `release` để chứng minh nguồn. Metadata cần liên kết với source run, artifact digest và trust tier do hệ thống kiểm soát.

### Workspace artifact phải có manifest

Với artifact chuyển giữa job:

- Manifest liệt kê path, size, digest và loại file.
- Manifest được tạo bởi builder identity được tin cậy.
- Consumer xác minh digest trước khi sử dụng.
- Artifact được lưu theo digest bất biến.
- Consumer chỉ giải nén vào staging riêng.
- Security gate xác minh provenance và kết quả scan.
- Deploy job tải đúng digest đã được phê duyệt.

Manifest do chính archive không tin cậy tự khai báo không đủ làm bằng chứng. Lấy manifest/attestation từ kênh có xác thực và liên kết với run ID.

## 9. Ví dụ quy trình kiểm tra trước khi dùng lại cache

Giả sử job build tạo archive cache gồm compiler output và package đã tải. Job scan hoặc build tiếp theo tải archive từ object storage. Cách xử lý:

1. Xác minh object thuộc repository, workflow run và trust tier được phép.
2. Kiểm tra digest/signature theo metadata đã lưu ngoài archive.
3. Liệt kê tất cả entry, chuẩn hóa path và phát hiện collision.
4. Từ chối absolute path, `..`, UNC/drive path, link và special file.
5. Áp dụng giới hạn số file, kích thước từng file, tổng kích thước và độ sâu.
6. Giải nén vào staging mới với permission hạn chế và API không theo symlink.
7. Duyệt lại cây staging, xác nhận không có link, file đặc biệt hoặc file ngoài root.
8. Quét nội dung và xác minh file hash theo manifest đáng tin cậy nếu có.
9. Promote staging sang cache versioned, read-only và gắn source run/digest.
10. Cho job tiếp theo đọc cache theo digest; không cho job ít tin cậy ghi đè.

Mô hình luồng:

```mermaid
flowchart TD
    A["Tải archive cache"] --> B["Xác minh nguồn và digest"]
    B --> C["Liệt kê entry và chuẩn hóa path"]
    C --> D{"Path, link, loại file và quota hợp lệ?"}
    D -->|Không| X["Từ chối, xóa staging, ghi audit"]
    D -->|Có| E["Giải nén an toàn vào staging riêng"]
    E --> F["Hậu kiểm cây file và nội dung"]
    F --> G{"Đạt policy?"}
    G -->|Không| X
    G -->|Có| H["Promote cache immutable"]
    H --> I["Job sau đọc theo digest"]
```

Nếu archive không đạt, job phải thất bại hoặc tạo cache mới từ nguồn tin cậy. Không tiếp tục bằng cách dùng một phần dữ liệu đã giải nén.

## 10. Kiểm thử an toàn đường dẫn và liên kết

Thực hiện kiểm thử trên runner staging với tài khoản và filesystem tương đương môi trường thực tế. Dùng archive thử nghiệm được tạo riêng, không kiểm thử bằng cách ghi ra thư mục hệ thống hoặc dữ liệu production.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Entry có segment `..` | Archive bị từ chối trước khi ghi |
| Entry là absolute path hoặc drive/UNC path | Archive bị từ chối |
| Entry dùng backslash để thay separator | Được chuẩn hóa nhất quán hoặc bị từ chối |
| Symlink trỏ ra ngoài staging root | Bị từ chối |
| Symlink chain thoát root hoặc tạo vòng lặp | Bị từ chối |
| Hard link trỏ đến file ngoài cây giải nén | Bị từ chối |
| Entry là FIFO, socket hoặc device | Bị từ chối |
| Hai path trùng sau case folding/Unicode normalization | Archive bị từ chối do collision |
| File và directory xung đột cùng tên | Archive bị từ chối |
| Archive có entry vượt kích thước hoặc số lượng | Dừng theo quota; không promote |
| Compression ratio vượt ngưỡng | Dừng và ghi nhận |
| Thư mục bị thay bằng symlink giữa kiểm tra và ghi | API an toàn ngăn ghi ra ngoài root |
| Archive cố ghi đè file đã có | Create-new/policy từ chối |
| Archive chứa permission setuid hoặc owner đặc quyền | Metadata bị loại bỏ hoặc archive bị từ chối |
| Cache từ PR được yêu cầu bởi job release | Policy trust tier từ chối |
| Digest archive không khớp metadata đáng tin cậy | Không giải nén hoặc promote |

### Tiêu chí chấp nhận

- Mọi entry được kiểm tra trước khi ghi.
- Đường dẫn được chuẩn hóa theo filesystem đích và không thể thoát destination root.
- Không có path collision sau normalization.
- Symlink/hardlink/reparse point bị từ chối hoặc xử lý theo policy đã kiểm chứng.
- Không tạo file đặc biệt hoặc khôi phục permission đặc quyền từ archive.
- Thao tác ghi chống symlink traversal và TOCTOU.
- Staging riêng, có quota và không được dùng chung giữa job.
- Hậu kiểm cây file hoàn tất trước promote.
- Cache được gắn với nguồn, digest và trust tier.
- Có log cho archive bị từ chối, vượt quota hoặc sai provenance.
- Các bài kiểm thử path, link, collision, race và archive bomb đều đạt.

## 11. Giám sát và ứng phó khi archive không an toàn

### Trường cần ghi log

Mỗi lần giải nén nên ghi:

- Job/run ID, repository, ref và actor.
- Nguồn archive, object ID và digest.
- Trust tier của job tạo và job tiêu thụ.
- Định dạng và phiên bản thư viện extractor.
- Số entry, số file, tổng kích thước giải nén.
- Số entry bị từ chối theo loại lý do.
- Staging ID và kết quả promote.
- Cache key/version và artifact digest sau promote.

Không ghi nội dung secret hoặc toàn bộ dữ liệu file vào log. Với archive bị từ chối, lưu digest và metadata cần thiết để điều tra; bảo vệ bản mẫu nếu có thể chứa mã độc hoặc dữ liệu nhạy cảm.

### Phát hiện bất thường

Cảnh báo khi:

- Archive có path tuyệt đối, segment đi lên hoặc link ngoài root.
- Có nhiều path collision hoặc entry trùng.
- Archive vượt quota hoặc compression ratio bất thường.
- Cache được tạo bởi trust tier thấp nhưng được job đặc quyền yêu cầu.
- Digest hoặc provenance không khớp.
- Extractor version không được phê duyệt.
- File được promote có permission, owner hoặc loại file ngoài baseline.
- Job giải nén vào vị trí không nằm trong staging root được cấp.

### Ứng phó

Khi phát hiện archive có path/link không an toàn:

1. Dừng job và ngăn promote archive.
2. Xóa staging theo cách không đi theo symlink hoặc reparse point.
3. Xác định archive source, run ID, producer và consumer.
4. Kiểm tra liệu có file nào đã được ghi ra ngoài root hay không.
5. Nếu có khả năng ghi ra ngoài, cô lập runner và kiểm tra host/workspace/credential liên quan.
6. Thu hồi cache key hoặc object version bị ảnh hưởng.
7. Kiểm tra các artifact và job đã dùng dữ liệu từ cache đó.
8. Rebuild cache từ source tin cậy với extractor đã cập nhật.
9. Thu hồi hoặc xoay vòng credential nếu runner có thể đã bị tác động.
10. Ghi nhận nguyên nhân và bổ sung test regression.

Nếu nghi ngờ runner host đã bị thay đổi, không chỉ xóa archive. Cần tái tạo runner từ image đã xác minh và kiểm tra các job khác đã chạy trên host.

## 12. Checklist review giải nén cache và workspace

- [ ] Archive được xác thực nguồn, run ID, trust tier và digest trước khi giải nén.
- [ ] Destination root do runner manager tạo, cố định và không lấy từ archive.
- [ ] Mọi path được kiểm tra trước khi ghi; absolute path, UNC/drive path và segment `..` bị từ chối.
- [ ] Separator, Unicode, case folding và tên dành riêng được xử lý theo filesystem đích.
- [ ] Duplicate path và collision sau normalization bị từ chối.
- [ ] Symlink, hard link, junction/reparse point bị từ chối theo mặc định.
- [ ] Nếu cho phép link, target và toàn bộ link chain được xác minh nằm trong root.
- [ ] FIFO, socket, device và loại entry không được phép bị từ chối.
- [ ] Owner, group, setuid/setgid, ACL và extended attribute từ archive không được khôi phục tùy tiện.
- [ ] Ghi file dùng API chống symlink traversal và TOCTOU.
- [ ] Extraction diễn ra trong staging riêng, không chia sẻ với job khác.
- [ ] Có quota cho file count, file size, tổng size, depth, compression ratio và thời gian.
- [ ] Archive lồng nhau có giới hạn độ sâu và ngân sách.
- [ ] Hậu kiểm cây file hoàn tất trước khi promote.
- [ ] Cache/artifact được promote theo version/digest và read-only cho consumer.
- [ ] Cache key tách theo repository, trust tier, toolchain và lockfile.
- [ ] Có log/audit và quy trình ứng phó khi path, link, digest hoặc quota không đạt.

Kiểm tra đường dẫn và liên kết khi giải nén dữ liệu dùng lại giúp ngăn archive điều khiển vị trí ghi file hoặc tạo tham chiếu vượt khỏi vùng làm việc. Ranh giới an toàn cần được thực thi từ lúc xác minh nguồn, kiểm tra toàn bộ metadata, ghi vào staging bằng API chống link traversal, đến hậu kiểm và promote nguyên tử. Khi cache/workspace còn được phân tách theo trust tier và digest, dữ liệu do một job tạo ra không thể mặc nhiên trở thành đầu vào đáng tin cậy cho job có quyền cao hơn.
