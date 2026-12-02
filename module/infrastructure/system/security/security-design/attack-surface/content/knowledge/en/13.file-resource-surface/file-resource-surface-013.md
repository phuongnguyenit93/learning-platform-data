# File ownership

File ownership là tập hợp quy tắc xác định ai sở hữu một tệp hoặc tài nguyên, ai được đọc, ghi, thực thi, chia sẻ, chuyển giao và xóa tài nguyên đó. Trong hệ điều hành, ownership thường được biểu diễn bằng user ID, group ID, owner và access control list (ACL). Trong ứng dụng, ownership còn là quan hệ nghiệp vụ giữa một người dùng, tenant, nhóm hoặc dịch vụ với một file record hay object lưu trữ.

Hai lớp ownership này liên quan nhưng không đồng nhất. Một file có thể thuộc về user hệ điều hành của tiến trình ứng dụng nhưng về nghiệp vụ lại thuộc về một khách hàng cụ thể. Ngược lại, một bản ghi database có thể ghi owner_id là người dùng A trong khi object trên cloud storage được cấp quyền công khai hoặc nằm trong bucket mà nhiều workload có thể đọc. Kiểm soát đúng một lớp không tự bảo đảm lớp còn lại an toàn.

Trong quản lý attack surface, file ownership cần được kiểm kê xuyên suốt từ lúc file được tạo, upload, xử lý, lưu trữ, chia sẻ, tải xuống, chuyển giao đến khi xóa hoặc hết thời hạn lưu. Các điểm yếu thường xuất hiện khi ứng dụng tin owner_id do client gửi, dùng quyền filesystem quá rộng, đặt file vào thư mục dùng chung, tạo đường dẫn từ input, hoặc không đồng bộ ownership giữa database và object storage.

Bài học này hướng dẫn cách phân biệt ownership ở hệ điều hành và ứng dụng, thiết kế quyền tối thiểu, bảo vệ file upload/download, quản lý object storage và shared volume, xử lý symlink cùng race condition, kiểm soát chia sẻ và chuyển giao, quản lý vòng đời, audit và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt file owner ở hệ điều hành với resource owner trong nghiệp vụ.
- Giải thích UID, GID, mode bits, ACL và quyền sở hữu trên Windows.
- Thiết kế ownership cho file upload, tài liệu, object storage và tài nguyên đa tenant.
- Kiểm tra quyền ở server cho mọi thao tác đọc, ghi, chia sẻ và xóa.
- Tránh IDOR và lỗi tin owner_id hoặc path do client cung cấp.
- Áp dụng least privilege cho process, service account, container và shared volume.
- Nhận diện rủi ro symlink, hardlink, path traversal và TOCTOU.
- Thiết kế quy trình ownership transfer, collaboration, retention và deletion.
- Kiểm thử ownership boundary, permission drift và truy cập chéo tenant.
- Duy trì inventory có owner, ACL, storage location và bằng chứng rà soát.

## 1. Hai lớp ownership cần quản lý

Từ “owner” có thể chỉ một danh tính ở tầng hệ điều hành hoặc chủ sở hữu nghiệp vụ của tài nguyên. Khi thiết kế hệ thống, cần ghi rõ đang nói tới lớp nào.

### 1.1. Filesystem ownership

Hệ điều hành gắn file và directory với một user hoặc group. Trên hệ thống Unix-like, metadata thường gồm UID, GID và mode bits; ACL có thể bổ sung quyền cho các user hoặc group cụ thể. Trên Windows, NTFS security descriptor chứa owner, group, DACL và có thể có SACL phục vụ audit.

Filesystem ownership quyết định tiến trình nào có thể truy cập file dựa trên danh tính và quyền của tiến trình. Ví dụ, tiến trình web chạy dưới service account webapp có thể đọc thư mục upload được cấp quyền, nhưng không nên có quyền ghi vào thư mục cấu hình hoặc thư mục chứa secret.

### 1.2. Application/resource ownership

Ứng dụng cần biết file nghiệp vụ thuộc về ai hoặc tổ chức nào. Quan hệ này thường được lưu trong database hoặc metadata service, ví dụ:

- File được tạo bởi user A.
- Tài liệu thuộc tenant T.
- Nhóm Legal được quyền đọc nhưng không được sửa.
- Một service account được phép xử lý file trong workflow.
- Người dùng B được chia sẻ quyền tải xuống đến một thời điểm nhất định.

Application ownership là cơ sở để quyết định quyền theo nghiệp vụ. Nó cần được xác minh ở server trên từng thao tác. Giá trị owner_id trong request, URL, JSON, form hoặc metadata file không phải bằng chứng rằng người gửi có quyền sở hữu.

### 1.3. Bảng phân biệt

| Khía cạnh | Filesystem ownership | Application ownership |
|---|---|---|
| Danh tính | UID/GID, Windows SID, service account | User ID, tenant ID, group, service principal |
| Nơi quản lý | Filesystem metadata, ACL, security descriptor | Database, authorization service, policy engine |
| Quyết định | Process nào đọc/ghi/thực thi file | Principal nào xem, sửa, chia sẻ hoặc xóa tài nguyên |
| Phạm vi | Host, volume, directory, object store policy | Tenant, project, workspace, business object |
| Rủi ro | Quyền quá rộng, file bị thay thế, process compromise | IDOR, cross-tenant access, owner spoofing |
| Bằng chứng | stat, ACL inspection, storage policy | Record ownership, membership, authorization decision |

Một ứng dụng an toàn phải kiểm tra cả hai lớp: process có đủ quyền hệ điều hành để thực hiện công việc, và người dùng hiện tại có quyền nghiệp vụ trên file đang yêu cầu hay không.

## 2. Mô hình ownership trong vòng đời file

Ownership không chỉ là một field được gán lúc tạo file. Nó thay đổi theo quy trình và có thể có nhiều vai trò: creator, owner, custodian, editor, reader, approver và administrator.

Luồng tham chiếu:

~~~mermaid
flowchart TD
    A[User hoặc service yêu cầu tạo file] --> B[Authentication và authorization]
    B --> C[Allocate internal file ID]
    C --> D[Create temporary object]
    D --> E[Validate content và metadata]
    E --> F[Store trong vùng cách ly]
    F --> G[Commit metadata và ownership]
    G --> H[Apply storage ACL/policy]
    H --> I[File available theo quyền]
    I --> J[Share, transfer hoặc update]
    J --> K[Revalidate owner và permissions]
    I --> L[Retention hoặc deletion]
    L --> M[Revoke access và cleanup]
~~~

Ở mỗi bước, hệ thống cần xác định:

- Ai khởi tạo hành động?
- Ai là owner nghiệp vụ?
- Process hoặc service account nào tạo object vật lý?
- File được lưu ở đâu?
- Quyền mặc định nào được áp dụng?
- Khi có lỗi giữa các bước, metadata và object có thể lệch nhau không?
- Ai có thể chuyển ownership hoặc thay đổi ACL?
- Sự kiện nào khiến quyền bị thu hồi?

Không để trạng thái trung gian trở thành file có thể truy cập công khai. File upload nên đi qua vùng quarantine hoặc trạng thái pending trước khi được công bố cho người dùng khác.

## 3. UID, GID và mode bits trên Unix-like systems

Trên Linux và các hệ Unix-like, mỗi file có owner user ID và group ID. Mode bits xác định quyền đọc, ghi và thực thi cho owner, group và others.

Ví dụ:

~~~text
-rw-r----- 1 appuser document-readers 2048 Nov 28 10:00 report.pdf
~~~

Trong ví dụ, appuser là owner; document-readers là group. Owner có quyền đọc/ghi, group có quyền đọc, others không có quyền. Thư mục có thêm ý nghĩa đặc biệt: quyền execute thường cho phép traverse/search directory; quyền read cho phép liệt kê tên entry; quyền write kết hợp execute cho phép tạo, xóa hoặc đổi tên entry theo điều kiện filesystem.

### 3.1. Ba nhóm quyền

| Nhóm | Quyền đọc | Quyền ghi | Quyền thực thi |
|---|---|---|---|
| Owner | Đọc nội dung file; với directory là liệt kê entry | Sửa file; với directory là tạo/xóa/đổi tên entry khi có execute | Chạy file; với directory là traverse/search |
| Group | Tương tự owner nhưng áp dụng cho group | Tương tự owner | Tương tự owner |
| Others | Áp dụng cho mọi principal còn lại | Có thể sửa nếu được cấp | Có thể chạy/traverse nếu được cấp |

Quyền trên directory và file khác nhau. Một file có mode read-only vẫn có thể bị xóa nếu người dùng có quyền write và execute trên directory cha. Vì vậy, kiểm tra file mode riêng lẻ chưa đủ; phải rà soát cả directory chain, ACL, mount options và quyền của process.

### 3.2. Umask và quyền mặc định

Umask loại bỏ một số quyền khỏi mode dự kiến khi process tạo file hoặc directory. Ứng dụng không nên giả định mọi file mới tự động có quyền an toàn; cần xác minh umask của service, container và môi trường chạy.

Ví dụ, một service tạo file upload với mode dự kiến 0666 nhưng umask khác nhau có thể tạo quyền cuối cùng khác nhau. Cấu hình quyền rõ ràng khi tạo file và kiểm tra sau khi lưu. Không dùng quyền rộng như 0777 để giải quyết lỗi truy cập.

### 3.3. Quyền directory và sticky bit

Thư mục tạm dùng chung như vùng staging có thể cần sticky bit để hạn chế việc người dùng xóa hoặc đổi tên file của người khác trong directory có quyền ghi chung. Sticky bit không thay thế ACL, ownership hoặc cách ly tenant. Với dữ liệu nhạy cảm, ưu tiên thư mục riêng theo workload hoặc theo principal thay vì dựa vào một thư mục dùng chung.

### 3.4. ACL

POSIX ACL cho phép cấp quyền bổ sung cho user/group cụ thể ngoài owner/group/others. ACL có thể hữu ích khi cần chia sẻ tài liệu giữa nhóm mà không đổi group owner, nhưng làm chính sách phức tạp hơn.

Cần kiểm tra:

- ACL thực tế, không chỉ mode bits.
- Default ACL trên directory ảnh hưởng file mới.
- Mask giới hạn quyền hiệu lực của named user/group.
- ACL có được giữ khi copy, archive, backup hoặc restore không.
- Công cụ triển khai có vô tình thay đổi owner hoặc ACL không.

## 4. Ownership và ACL trên Windows

Trên Windows, NTFS sử dụng security descriptor để mô tả owner, group, Discretionary Access Control List (DACL) và tùy chọn System Access Control List (SACL).

- Owner là SID được ghi trong security descriptor.
- DACL quyết định principal nào được allow hoặc deny quyền.
- SACL có thể quy định sự kiện truy cập cần audit.
- Inheritance cho phép quyền từ directory cha truyền xuống file con.
- ACE xác định principal, loại quyền và cờ inheritance.

Không nên suy luận quyền thực tế chỉ từ giao diện Properties. Cần kiểm tra effective access theo user/group token, inheritance, explicit deny và quyền được cấp qua group membership.

### 4.1. Những điểm cần rà soát

- Thư mục upload có kế thừa quyền từ parent quá rộng không?
- Người dùng có quyền Modify/Delete trên thư mục của tenant khác không?
- Service account có Full Control trên cả ổ đĩa hoặc share không?
- File mới có giữ ACL mong muốn sau khi copy hoặc move không?
- Owner có thể thay đổi DACL để tự cấp thêm quyền không?
- Audit có ghi nhận thao tác đọc, xóa hoặc thay đổi ACL trên tài liệu quan trọng không?

Quyền owner trên Windows không đồng nghĩa với quyền truy cập toàn bộ nội dung theo mọi policy; DACL và quyền đặc biệt vẫn cần được đánh giá. Không dùng tài khoản Administrator cho tiến trình ứng dụng thông thường.

## 5. Application ownership và authorization

Ứng dụng thường có file record chứa internal ID, owner ID, tenant ID, storage key, classification và trạng thái. Khi user yêu cầu file, server phải tải record từ nguồn dữ liệu tin cậy rồi kiểm tra quyền.

### 5.1. Không tin owner_id từ client

Một request có thể gửi:

~~~json
{
  "file_id": "file-2048",
  "owner_id": "user-1001",
  "action": "download"
}
~~~

Server không được chấp nhận owner_id chỉ vì request có trường đó. Thay vào đó:

1. Xác thực principal từ session hoặc access token.
2. Tải file record bằng file_id.
3. Lấy owner và tenant từ record phía server.
4. Kiểm tra membership, ACL và trạng thái file.
5. Kiểm tra quyền download trên đúng file.
6. Tạo response hoặc signed URL có phạm vi phù hợp.
7. Ghi audit event.

Nếu client gửi owner_id để chọn tài nguyên, server phải so sánh với record và từ chối khi không khớp. Tốt hơn là không nhận owner_id như một tham số có thẩm quyền.

### 5.2. IDOR và insecure direct object reference

IDOR xảy ra khi người dùng thay ID trong URL hoặc request để truy cập object của người khác mà server không kiểm tra quyền. ID khó đoán hoặc UUID không phải biện pháp authorization. Kẻ tấn công có thể lấy ID từ link chia sẻ, log, browser history, API response hoặc nguồn khác.

Mọi thao tác phải kiểm tra quyền theo object:

- Read/download.
- Preview.
- Update/replace.
- Rename/move.
- Share/unshare.
- Change owner.
- Delete/restore.
- Export hoặc tạo bản sao.
- Xem metadata, version và audit history.

Kiểm tra quyền ở API layer và ở service xử lý tài nguyên; tránh chỉ ẩn nút trên giao diện.

### 5.3. Owner và collaborator

Một file có thể có owner chính cùng nhiều collaborator. Nên tách rõ vai trò:

| Vai trò | Quyền tham chiếu |
|---|---|
| Owner | Quản lý file, chia sẻ, chuyển giao và xóa theo policy |
| Editor | Sửa nội dung hoặc metadata được phép |
| Commenter | Thêm nhận xét nhưng không sửa nội dung |
| Viewer | Xem hoặc tải xuống theo policy |
| Custodian | Quản lý lưu trữ, retention hoặc legal hold |
| Administrator | Quản trị hệ thống theo nhiệm vụ và audit |

Không mặc định collaborator có thể chuyển ownership hoặc cấp quyền tiếp. Quyền delegation cần được mô tả riêng.

## 6. Tenant ownership và ranh giới dữ liệu

Trong hệ thống multi-tenant, owner có thể là user hoặc tenant. Cần xác định quan hệ này rõ ràng để tránh file của tenant A được truy cập bởi user thuộc tenant B.

Các nguyên tắc:

- Gắn file record với tenant được xác định từ identity và context phía server.
- Kiểm tra user còn là thành viên tenant tại thời điểm truy cập.
- Kiểm tra quyền trên file và object cha như project/workspace.
- Không dùng tenant ID do client tự gửi làm nguồn thẩm quyền.
- Partition object key hoặc storage namespace theo tenant khi phù hợp.
- Không để cache, search index hoặc export job bỏ qua tenant filter.
- Kiểm tra background worker dùng service identity có phạm vi tenant đúng.
- Audit mọi lần chuyển file giữa tenant.

Nếu một file được chia sẻ xuyên tenant, cần có quan hệ share rõ ràng, thời hạn, người cấp quyền, quyền được cấp và cơ chế thu hồi. Không thay owner tenant chỉ để cho phép truy cập tạm thời.

## 7. File upload và ownership lúc tạo

Upload là thời điểm ownership được khởi tạo. Ứng dụng cần xác định người upload, owner nghiệp vụ, tenant, loại file, storage location và trạng thái kiểm duyệt.

### 7.1. Không để client tự gán owner

Client có thể gửi file name, folder ID, tenant ID hoặc owner ID. Server cần:

- Xác định principal từ phiên đã xác thực.
- Xác minh quyền tạo file trong workspace/folder đích.
- Xác định tenant từ context phía server.
- Gán creator và owner theo quy tắc nghiệp vụ.
- Sinh internal file ID và storage key riêng.
- Ghi metadata vào database theo transaction hoặc workflow nhất quán.
- Không dùng tên file gốc làm đường dẫn lưu trữ trực tiếp.

Nếu nghiệp vụ cho phép upload thay mặt người khác, cần quyền delegation riêng và audit ai thực hiện hành động thay mặt ai.

### 7.2. Staging và quarantine

File mới nên được lưu ở vùng cách ly có quyền truy cập hạn chế. Chỉ sau khi kiểm tra kích thước, định dạng, malware, nội dung và policy, file mới được chuyển sang vùng sẵn sàng.

Luồng tham chiếu:

1. Xác thực người upload và quyền tạo file.
2. Cấp upload ID và storage key ngẫu nhiên.
3. Lưu bytes vào staging riêng.
4. Kiểm tra file signature, MIME, kích thước, archive và malware theo policy.
5. Chuẩn hóa metadata và tạo hash nội dung nếu cần.
6. Commit file record với owner, tenant và classification.
7. Chuyển object sang vùng lưu chính với ACL phù hợp.
8. Đánh dấu trạng thái available sau khi mọi bước hoàn tất.

Nếu xử lý thất bại, file phải ở trạng thái quarantine hoặc được dọn theo policy. Không để object chưa có record ownership trở thành tài nguyên công khai.

### 7.3. Tên file và storage key

Tên file gốc là metadata hiển thị, không nên là storage key hoặc đường dẫn filesystem. Tên file có thể chứa separator, ký tự điều khiển, Unicode khó nhìn, tên trùng hoặc chuỗi gây lỗi ở hệ thống downstream.

Dùng internal ID hoặc random key để lưu vật lý. Lưu original filename riêng, chuẩn hóa để hiển thị và encode theo ngữ cảnh HTML, header download hoặc log.

## 8. Quyền filesystem cho ứng dụng

Process chỉ cần quyền đọc/ghi đúng vùng lưu trữ phục vụ chức năng. Một lỗi phổ biến là chạy ứng dụng bằng root hoặc cấp quyền rộng cho toàn bộ thư mục dự án, host hoặc volume.

### 8.1. Least privilege cho process

- Chạy bằng service account riêng.
- Không chạy root nếu không cần.
- Chỉ cấp write vào upload/staging/work directory cần thiết.
- Chỉ cấp read vào cấu hình và dữ liệu mà workload cần.
- Không cấp write vào executable, thư viện, secret hoặc deployment artifact.
- Tách quyền cho job xử lý file khỏi web request handler nếu phù hợp.
- Không để một service account có quyền ghi/xóa toàn bộ tenant data nếu công việc chỉ cần một namespace.
- Xác minh quyền thực tế sau deploy và sau restore.

### 8.2. Tách vùng lưu trữ

Có thể tách:

- Public assets: nội dung công khai đã kiểm duyệt, chỉ đọc từ runtime.
- Private documents: file cần authorization từng request.
- Upload staging: file chưa được kiểm tra, chỉ worker xử lý truy cập.
- Processing workspace: thư mục tạm có quota và cleanup.
- Archive/retention: dữ liệu đã đóng băng, quyền ghi hạn chế.
- Secrets/configuration: vùng riêng không dùng chung với upload.

Không đặt file upload trong web root có thể được thực thi hoặc truy cập trực tiếp mà không qua authorization. Nếu cần public delivery, dùng storage/CDN path riêng với policy rõ ràng và không chứa tài liệu riêng tư.

### 8.3. Mount options và container

Với volume Linux, cân nhắc mount options như nodev, nosuid và noexec cho vùng upload hoặc staging khi phù hợp với chức năng. Các option này giảm một số cách sử dụng file, nhưng không thay thế kiểm tra nội dung hoặc quyền truy cập.

Container nên chạy non-root, dùng read-only root filesystem khi có thể, mount đúng volume và ánh xạ UID/GID rõ ràng. User namespace hoặc rootless container có thể thay đổi cách UID trong container được ánh xạ ra host. Cần kiểm tra quyền trên cả container và host volume.

## 9. Object storage ownership

Object storage thường tổ chức dữ liệu theo account/project, bucket/container và object key. Mỗi nhà cung cấp có mô hình ACL, IAM policy, bucket policy và ownership control riêng. Không nên giả định object owner hoặc ACL có cùng semantics giữa các nền tảng.

### 9.1. Các lớp quyền

- Cloud account/project owner.
- Bucket/container policy.
- Object-level ACL nếu nền tảng hỗ trợ.
- IAM role của workload.
- Access point hoặc endpoint policy.
- KMS key policy nếu object được mã hóa bằng customer-managed key.
- Signed URL hoặc delegated access token.

Application ownership vẫn cần nằm trong metadata hoặc database có thẩm quyền. Object key không nên tự quyết định quyền. Một object nằm trong bucket private vẫn có thể bị đọc nếu IAM role quá rộng; một file record có owner đúng vẫn không an toàn nếu object public.

### 9.2. Thiết kế an toàn

- Chặn public access mặc định ở account/bucket nếu nền tảng hỗ trợ.
- Ưu tiên IAM policy và bucket policy rõ ràng.
- Tách bucket hoặc prefix theo môi trường và loại dữ liệu.
- Cấp quyền workload theo prefix hoặc resource cần thiết.
- Không cấp quyền list toàn bucket nếu consumer chỉ cần get object cụ thể.
- Bảo vệ KMS key và phân tách quyền encrypt/decrypt khi phù hợp.
- Bật audit data access cho tài nguyên nhạy cảm.
- Kiểm tra ACL legacy và quyền public ngoài ý muốn.
- Quản lý signed URL ngắn hạn, method và object cụ thể.

### 9.3. Signed URL

Signed URL là capability tạm thời cho phép thực hiện một hành động trên object. Ai có URL có thể dùng nó trong thời hạn và quyền được ký. Vì vậy:

- Giới hạn thời gian hiệu lực.
- Giới hạn method, bucket, object và content constraints.
- Không ghi URL đầy đủ vào log, analytics hoặc ticket.
- Không đưa URL vào trang có third-party resource có thể nhận referrer nếu không kiểm soát.
- Có thể thu hồi bằng cách đổi policy/key hoặc xóa object tùy nền tảng.
- Không dùng signed URL làm bằng chứng ownership lâu dài.
- Trước khi cấp URL, server phải xác minh quyền của principal trên file record.

## 10. Symlink, hardlink và path traversal

Filesystem có nhiều cách tham chiếu tới cùng dữ liệu. Nếu ứng dụng kiểm tra đường dẫn theo chuỗi rồi mở file sau đó, một tiến trình khác có thể thay đổi liên kết giữa hai thao tác.

### 10.1. Symbolic link

Symlink trỏ tới một path khác. Nếu ứng dụng tin path nằm trong thư mục upload mà không kiểm tra link resolution, attacker có thể làm thao tác đọc/ghi đi tới file ngoài vùng cho phép.

Biện pháp:

- Dùng thư mục gốc cố định và API filesystem an toàn.
- Hạn chế quyền tạo symlink trong vùng xử lý.
- Kiểm tra đường dẫn đã resolve nằm trong root cho phép.
- Với thao tác nhạy cảm, dùng file descriptor và cơ chế open an toàn chống follow symlink khi nền tảng hỗ trợ.
- Không chỉ so sánh prefix chuỗi path vì canonicalization và separator có thể khác nhau.
- Kiểm tra directory cha không bị user không tin cậy thay đổi.

### 10.2. Hardlink

Hardlink tạo thêm tên cho cùng inode trên filesystem hỗ trợ. Nếu một file nhạy cảm có thể bị hardlink vào vùng mà ứng dụng xử lý hoặc xóa, có thể xảy ra tác động ngoài dự kiến. Kiểm soát quyền tạo link, vùng mount và quy trình xử lý file; không giả định mỗi path là một bản sao độc lập.

### 10.3. Path traversal

Path traversal xảy ra khi input làm đường dẫn thoát khỏi thư mục gốc dự kiến, ví dụ thông qua ../, separator thay thế hoặc encoding khác nhau. Dùng internal object ID thay vì nhận path tùy ý. Nếu nghiệp vụ bắt buộc nhận relative path, chuẩn hóa theo một quy tắc duy nhất, resolve trên filesystem và xác minh kết quả vẫn nằm trong root được phép.

### 10.4. TOCTOU

Time-of-check to time-of-use xảy ra khi file hoặc quyền thay đổi giữa lúc kiểm tra và lúc sử dụng. Ví dụ, ứng dụng xác minh path an toàn rồi một tiến trình khác thay symlink trước khi open.

Giảm rủi ro bằng cách dùng thao tác filesystem nguyên tử, file descriptor đã mở, directory handle tin cậy, exclusive create và quyền thư mục hạn chế. Tránh chuỗi kiểm tra exists rồi mở path nếu môi trường có thể bị tiến trình không tin cậy sửa đổi.

## 11. Quyền chia sẻ và chuyển ownership

Chia sẻ file là thay đổi authorization graph. Chuyển ownership là thay đổi chủ thể chịu trách nhiệm và thường ảnh hưởng đến retention, audit, billing, legal hold hoặc quản lý dữ liệu.

### 11.1. Chia sẻ

Một share record nên xác định:

- File ID.
- Principal hoặc group được chia sẻ.
- Quyền được cấp.
- Người cấp quyền.
- Thời điểm bắt đầu và hết hạn.
- Có cho phép chia sẻ tiếp hay không.
- Trạng thái thu hồi.
- Phạm vi tenant/workspace.
- Điều kiện step-up hoặc approval nếu file nhạy cảm.

Không dùng link khó đoán như biện pháp duy nhất để bảo vệ file. Nếu link là capability, cần giới hạn quyền, thời hạn, khả năng thu hồi và audit.

### 11.2. Ownership transfer

Một quy trình chuyển owner có thể gồm:

1. Xác thực người yêu cầu.
2. Kiểm tra người yêu cầu có quyền transfer.
3. Kiểm tra owner mới là principal hợp lệ và có quyền nhận file.
4. Kiểm tra tenant boundary, retention, legal hold và trạng thái file.
5. Yêu cầu xác nhận hoặc phê duyệt bổ sung với dữ liệu nhạy cảm.
6. Cập nhật owner và ACL trong một workflow nhất quán.
7. Thu hồi quyền cũ không còn hợp lệ.
8. Ghi audit trước/sau, người thực hiện và lý do.
9. Thông báo các bên liên quan theo policy.

Nếu database update thành công nhưng storage ACL chưa cập nhật, file có thể có trạng thái quyền không nhất quán. Cần transaction, workflow có trạng thái pending hoặc cơ chế reconcile để tránh cửa sổ truy cập sai.

### 11.3. Không cho owner tự nâng quyền vô hạn

Owner có thể được phép chia sẻ hoặc mời collaborator, nhưng cần xác định có được cấp quyền cao hơn quyền của chính mình hay không. Quyền delegation không nên vượt quyền gốc và không được bỏ qua tenant policy hoặc classification.

## 12. Versioning, backup và bản sao

Một file có thể tồn tại ở nhiều version, bản preview, thumbnail, export, backup hoặc bản sao được gửi sang hệ thống khác. Ownership và ACL cần áp dụng nhất quán cho các bản sao này.

Cần xác định:

- Version kế thừa owner và ACL hay có policy riêng.
- Ai được khôi phục version cũ.
- Thumbnail/preview có chứa dữ liệu nhạy cảm không.
- Export job tạo file mới thuộc owner nào.
- Backup có giữ metadata owner, ACL và retention không.
- Restore có khôi phục quyền cũ đã bị thu hồi không.
- Bản sao sang bucket hoặc tenant khác có cần approval không.
- Khi xóa file, các bản dẫn xuất và index được xử lý thế nào.

Backup thường cần quyền truy cập rất hạn chế và audit riêng. Không cho ứng dụng người dùng truy cập trực tiếp kho backup. Khi restore, phải reconcile ownership và ACL với chính sách hiện hành; không mặc định khôi phục quyền cũ là đúng.

## 13. File metadata và dữ liệu nhúng

Metadata của file có thể chứa thông tin người tạo, tổ chức, đường dẫn, thiết bị, phần mềm, thời điểm hoặc dữ liệu cá nhân. Metadata do client gửi không được dùng làm nguồn ownership có thẩm quyền.

Ví dụ:

- EXIF trong ảnh.
- Author/Company trong tài liệu văn phòng.
- Owner/Creator field trong PDF.
- Extended attributes trên filesystem.
- Object metadata và custom tags trong cloud storage.
- Filename, path và archive entry names.

Ứng dụng nên tách metadata do client cung cấp khỏi metadata do server xác lập. Có thể lưu uploader, owner, tenant, storage key, hash và classification trong database có thẩm quyền. Nếu metadata được giữ để phục vụ nghiệp vụ, kiểm tra và encode khi hiển thị hoặc dùng trong truy vấn.

Trước khi chia sẻ file ra ngoài tổ chức, cân nhắc loại bỏ metadata không cần thiết như author name, local path hoặc GPS location theo chính sách dữ liệu.

## 14. File deletion và quyền xóa

Xóa file là hành động nhạy cảm. Cần phân biệt xóa khỏi giao diện, soft delete, xóa object chính, xóa version và xóa vật lý theo lifecycle storage.

Các nguyên tắc:

- Chỉ principal có quyền xóa mới thực hiện được.
- Kiểm tra ownership/ACL trên file và container cha.
- Kiểm tra retention, legal hold và quy định lưu trữ.
- Thu hồi share link và signed URL khi có thể.
- Xóa hoặc đánh dấu bản dẫn xuất, thumbnail, cache và search index theo policy.
- Ghi audit event và lý do xóa.
- Xử lý retry idempotent để không xóa nhầm object khác.
- Có quy trình restore nếu dùng soft delete/versioning.
- Xác định thời gian purge vật lý và trách nhiệm của backup.

Không dựa vào tên file hoặc path do client gửi để xóa object. Dùng internal file ID, tải record từ server, kiểm tra quyền và lấy storage key từ metadata tin cậy.

## 15. Quy trình xử lý file tạm và worker

File tạm thường xuất hiện trong upload, antivirus scan, OCR, thumbnail generation, export và chuyển đổi định dạng. Chúng dễ bị bỏ quên hoặc có quyền rộng vì được tạo tự động.

Cần:

- Tạo thư mục tạm riêng cho mỗi job hoặc worker.
- Dùng tên ngẫu nhiên và exclusive create.
- Áp dụng quyền tối thiểu ngay khi tạo.
- Không dùng chung file path có thể đoán giữa các job.
- Không để dữ liệu tenant này xuất hiện trong workspace tenant khác.
- Dọn file khi job hoàn tất hoặc thất bại.
- Đặt quota, thời hạn và giới hạn dung lượng.
- Không thực thi file upload hoặc file chuyển đổi.
- Bảo vệ output của converter như dữ liệu không tin cậy.
- Ghi job ID và file reference thay vì đường dẫn hoặc nội dung nhạy cảm vào log.

Worker nên dùng service identity riêng và chỉ truy cập file được giao. Nếu worker có thể đọc toàn bộ bucket hoặc volume, lỗi trong một job có thể làm lộ dữ liệu của nhiều tenant.

## 16. Ownership drift và đồng bộ metadata

Ownership drift xảy ra khi metadata ứng dụng, filesystem owner, storage ACL và policy cloud không còn khớp. Nguyên nhân có thể là deploy, copy, restore, migration, transfer hoặc thay đổi group membership.

Ví dụ:

- Database ghi owner là user A nhưng object ACL cho phép public read.
- File được chuyển sang volume mới nhưng UID/GID mapping thay đổi.
- Người dùng bị xóa khỏi tenant nhưng share ACL vẫn còn.
- Ownership transfer cập nhật database nhưng chưa cập nhật storage policy.
- Backup restore đưa ACL cũ trở lại.
- Object được copy sang bucket khác nhưng giữ metadata hoặc ACL không phù hợp.

Cần duy trì quy trình reconciliation định kỳ:

1. Lấy file record và owner/tenant từ nguồn metadata có thẩm quyền.
2. Đọc storage location, owner, ACL hoặc bucket policy thực tế.
3. So sánh với policy mong muốn.
4. Phát hiện public access, quyền dư thừa, object orphan và owner mismatch.
5. Xác định thay đổi hợp lệ qua audit/change record.
6. Sửa drift theo workflow có phê duyệt và ghi nhận kết quả.
7. Kiểm tra lại sau migration, restore và transfer.

Không tự động sửa mọi sai khác nếu chưa hiểu tác động. Một ACL có thể được cấp tạm cho workflow hợp lệ; cần đối chiếu policy, trạng thái job và owner trước khi thu hồi.

## 17. Logging và audit ownership

Audit cần cho biết ai đã làm gì với file, khi nào, theo quyền nào và kết quả ra sao. Không ghi nội dung file hoặc secret vào log chỉ để tăng khả năng điều tra.

Các sự kiện nên ghi:

- File created/uploaded.
- Owner hoặc tenant assigned.
- File viewed/downloaded.
- File updated/replaced/renamed/moved.
- Share created/changed/revoked.
- Ownership transferred.
- ACL hoặc storage policy changed.
- File deleted/restored/purged.
- Access denied.
- Signed URL issued hoặc revoked khi có thể.
- Ownership reconciliation mismatch.

Trường audit tham chiếu:

| Trường | Mục đích |
|---|---|
| Event ID | Định danh sự kiện |
| Actor principal | Người hoặc service thực hiện |
| Effective identity | Danh tính thay mặt nếu có delegation |
| File ID | Internal resource identifier |
| Tenant/workspace | Phạm vi nghiệp vụ |
| Action | Hành động |
| Authorization result | Allow/deny và policy reference |
| Previous/new owner | Thông tin transfer đã kiểm soát |
| Storage reference | Bucket/object hoặc volume reference an toàn |
| Timestamp | Thời điểm |
| Correlation/job ID | Liên kết luồng xử lý |
| Reason/change ticket | Lý do hoặc phê duyệt |

Không ghi signed URL đầy đủ, session token, cloud credential, nội dung tài liệu hoặc dữ liệu cá nhân dư thừa. Bảo vệ audit log khỏi sửa/xóa bởi cùng principal có quyền quản lý file.

## 18. Kiểm thử file ownership trong phạm vi được duyệt

Kiểm thử sử dụng tài khoản, tenant, file và storage namespace thử nghiệm. Không thay đổi quyền hoặc xóa file thật ngoài phạm vi được phê duyệt.

### 18.1. Application authorization

- User A tạo file và tải xuống thành công.
- User B thay file ID trong request và phải bị từ chối nếu không có share.
- User B sửa owner_id hoặc tenant_id trong payload và không được nhận thêm quyền.
- User đã bị xóa khỏi tenant không thể truy cập file riêng tư theo policy.
- Viewer không thể sửa, chia sẻ hoặc chuyển ownership.
- Collaborator không thể cấp quyền vượt quyền được delegation.
- API preview, thumbnail, export và version history đều kiểm tra quyền.

### 18.2. Filesystem permissions

- Xác minh service account chỉ ghi được vùng staging/work cần thiết.
- Xác minh file upload không có quyền execute không cần thiết.
- Kiểm tra directory cha, ACL và umask.
- Xác minh process không chạy với quyền root/Administrator nếu không cần.
- Kiểm tra container volume UID/GID mapping và mount options.
- Kiểm tra worker không đọc được namespace ngoài phạm vi.

### 18.3. Path, symlink và race condition

- Thử relative path và separator khác nhau trong dữ liệu thử nghiệm.
- Xác minh đường dẫn sau resolve nằm trong root được phép.
- Kiểm tra symlink không dẫn tới file ngoài vùng.
- Kiểm tra thao tác mở file không có khoảng trống TOCTOU có thể bị khai thác.
- Kiểm tra archive extraction không tạo file ngoài thư mục đích.
- Kiểm tra file tạm được tạo độc lập và không ghi đè file của job khác.

### 18.4. Object storage và signed URL

- Xác minh bucket/object không public ngoài policy.
- Kiểm tra workload chỉ truy cập prefix cần thiết.
- Signed URL hết hạn hoặc sai method/object phải bị từ chối.
- User không có quyền không thể yêu cầu server cấp signed URL.
- Kiểm tra object ACL không mâu thuẫn với file record.
- Xác minh log không chứa signed URL hoặc credential.

### 18.5. Transfer, deletion và lifecycle

- Chuyển owner bằng principal được phép và kiểm tra ACL mới.
- Xác minh owner cũ mất quyền khi policy yêu cầu.
- Kiểm tra transfer bị từ chối khi tenant boundary hoặc legal hold không phù hợp.
- Xóa file và xác minh share, preview, cache và index được xử lý.
- Restore file và kiểm tra quyền được reconcile theo policy hiện hành.
- Kiểm tra orphan object và metadata mismatch được phát hiện.

### 18.6. Điều kiện dừng

Dừng kiểm thử nếu phát hiện file thật của tenant khác, thay đổi ACL ngoài scope, signed URL production, dữ liệu không được phép hoặc hành vi xóa/mất dữ liệu không dự kiến. Ghi file ID thử nghiệm, principal, thời điểm, storage namespace và kết quả; không đưa nội dung file hoặc credential vào báo cáo. Báo đầu mối theo Rules of Engagement.

## 19. Ví dụ: cổng quản lý tài liệu đa tenant

Một cổng tài liệu phục vụ nhiều doanh nghiệp. Nhân viên upload hợp đồng vào workspace của tenant; Legal team được quyền đọc, một số người được quyền sửa, và người quản trị tenant có thể chuyển ownership khi nhân viên rời tổ chức.

Thiết kế tham chiếu:

| Thành phần | Ownership/authority | Kiểm soát |
|---|---|---|
| File record | Tenant và owner user trong database | Server gán từ identity/context đã xác minh |
| Physical object | Workload identity hoặc service account | Không dùng client owner ID để tạo ACL |
| Bucket/prefix | Cloud account và storage policy | Private by default, workload least privilege |
| Upload staging | Upload service identity | Isolated prefix, quarantine và scan |
| Workspace ACL | Owner, editor, viewer, custodian | Policy theo file và tenant |
| Signed URL | Capability tạm thời | Cấp sau authorization, TTL ngắn và object cụ thể |
| Version | Cùng file ID hoặc version record | Kế thừa/đánh giá ACL theo policy |
| Audit | Security logging service | Append-only hoặc bảo vệ khỏi sửa đổi |
| Backup | Backup service identity | Quyền riêng, retention và restore review |

Khi nhân viên rời tenant:

1. Identity provider vô hiệu hóa tài khoản hoặc thu hồi membership.
2. Authorization service cập nhật quyền hiện hành.
3. Quy trình offboarding xác định file do nhân viên sở hữu và phân loại theo policy.
4. File cần tiếp tục sử dụng được chuyển cho custodian hoặc manager có thẩm quyền.
5. Share và signed URL cũ được thu hồi hoặc hết hiệu lực theo policy.
6. Database ownership và storage policy được cập nhật nhất quán.
7. Audit ghi actor, owner cũ, owner mới, lý do và approval reference.
8. Reconciliation xác minh không còn quyền truy cập cũ hoặc object public ngoài ý muốn.

Không chuyển ownership tự động cho một người bất kỳ chỉ vì họ là manager. Cần quy tắc xác định người nhận, approval và xử lý ngoại lệ như legal hold.

## 20. Mẫu hồ sơ kiểm soát file ownership

YAML sau minh họa một file record và policy liên quan. Tên field cần được điều chỉnh theo schema thực tế.

~~~yaml
file_resource:
  id: contract-document-v1
  application:
    owner: document_platform_team
    environment: production
  business_ownership:
    owner_type: user
    owner_id_source: server_identity_context
    tenant_id_source: verified_membership
    client_supplied_owner_authoritative: false
    collaborators:
      - role: editor
      - role: viewer
    transfer:
      allowed: true
      approval_required: policy_defined
      audit_required: true
  storage:
    type: object_storage
    bucket: private-documents
    key_source: server_generated_id
    public_access: forbidden
    encryption: required
    workload_identity: document-service
  filesystem:
    staging_root: isolated-upload-area
    process_user: document-worker
    run_as_root: false
    upload_execute_permission: false
    path_from_client: forbidden
    symlink_following: restricted
  authorization:
    check_on_every_operation: true
    tenant_boundary: enforced
    actions:
      - read
      - download
      - update
      - share
      - transfer
      - delete
  lifecycle:
    quarantine_before_available: true
    retention: policy_defined
    revoke_share_on_transfer: policy_defined
    reconcile_storage_acl: required
  audit:
    log_actor: true
    log_file_id: true
    log_owner_changes: true
    log_signed_url: false
    log_file_content: false
  review:
    last_verified: "2026-11-28"
    test_suite: file-ownership-security
~~~

Các giá trị policy_defined là điểm cần xác định theo phân loại tài liệu, yêu cầu lưu trữ, legal hold và mô hình cộng tác. Ví dụ không thay thế cho việc kiểm tra ACL, IAM policy và semantics của storage provider.

## 21. Chỉ số giám sát

Có thể theo dõi các chỉ số sau để phát hiện ownership drift và truy cập bất thường:

| Chỉ số | Điều cần quan sát |
|---|---|
| File ownership coverage | Tỷ lệ file record có owner và tenant hợp lệ |
| Owner/storage mismatch | Số file record không khớp storage ACL hoặc owner metadata |
| Cross-tenant access denials | Số request bị từ chối do tenant boundary |
| Public object findings | Object public hoặc bucket policy ngoài baseline |
| Excessive filesystem permissions | File/directory có quyền rộng hơn policy |
| Orphan object count | Object không có file record hoặc owner hợp lệ |
| Ownership transfer events | Số lần transfer và tỷ lệ có approval/audit |
| Share link exposure | Signed URL hoặc share capability bị phát hiện trong log |
| Stale collaborator access | Share còn hiệu lực sau khi membership bị thu hồi |
| Upload quarantine failures | File được công bố trước khi scan/validation hoàn tất |
| Delete/restore reconciliation | Sai lệch sau xóa, restore hoặc backup recovery |
| Service account privilege drift | Quyền filesystem/IAM tăng ngoài nhu cầu |

Xây dựng baseline theo tenant, ứng dụng, loại file và workload. Một đợt migration có thể tạo nhiều mismatch tạm thời; đối chiếu change record và trạng thái reconcile trước khi cảnh báo mức sự cố.

## 22. Sai lầm thường gặp

**Đồng nhất filesystem owner với owner nghiệp vụ.** Process sở hữu file vật lý không có nghĩa user đó là chủ tài liệu. Quản lý hai lớp riêng và kiểm tra cả hai.

**Tin owner_id do client gửi.** Người dùng có thể giả mạo owner hoặc tenant. Lấy ownership từ database và identity context phía server.

**Cho rằng UUID ngăn IDOR.** ID khó đoán không thay thế authorization. Kiểm tra quyền trên từng object và action.

**Chỉ kiểm tra quyền file mà bỏ qua directory cha.** Người có quyền ghi directory có thể xóa hoặc thay entry dù file mode hạn chế. Rà soát toàn bộ directory chain và ACL.

**Chạy ứng dụng bằng root hoặc Administrator.** Một lỗi trong ứng dụng có thể tác động toàn host. Dùng service account và quyền tối thiểu.

**Lưu file upload trong web root.** File có thể bị truy cập trực tiếp hoặc thực thi ngoài policy. Dùng private storage và download handler có authorization.

**Dùng filename làm storage path.** Tên file có thể chứa separator, trùng hoặc ký tự đặc biệt. Dùng internal ID/storage key do server tạo.

**Kiểm tra path bằng string prefix.** Symlink, separator và canonicalization có thể làm kiểm tra sai. Resolve path và dùng API filesystem an toàn.

**Không kiểm soát symlink hoặc TOCTOU.** Path có thể đổi sau bước kiểm tra. Hạn chế quyền directory và dùng thao tác nguyên tử/file descriptor.

**Cho signed URL tồn tại quá lâu.** URL là capability có thể bị chia sẻ. Giới hạn thời hạn, method, object và không log URL.

**Chỉ cập nhật owner trong database.** Storage ACL có thể vẫn cấp quyền cũ. Dùng workflow nhất quán và reconciliation.

**Quên bản sao, preview và backup.** File có thể còn trong cache hoặc version cũ. Quản lý toàn bộ bản dẫn xuất và lifecycle.

**Không thu hồi collaborator sau khi rời tenant.** Membership thay đổi nhưng share record còn hiệu lực. Reconcile quyền theo identity lifecycle.

**Redrive file hoặc job mà không kiểm tra owner.** Dữ liệu cũ có thể được xử lý dưới tenant hoặc principal mới. Xác minh provenance và authorization lại.

## 23. Quy trình rà soát file ownership

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê file service, upload endpoint, download/preview API, volume, bucket, share và backup.
2. Xác định owner nghiệp vụ, tenant, creator, custodian, process identity và storage owner cho từng loại file.
3. Vẽ luồng tạo, staging, validation, lưu, chia sẻ, xử lý, transfer, backup và xóa.
4. Kiểm tra database ownership có phải nguồn thẩm quyền và client có thể ghi đè owner/tenant hay không.
5. Rà soát authorization trên mọi thao tác object, bao gồm preview, version, export và signed URL.
6. Kiểm tra UID/GID, NTFS ACL, umask, directory permissions, container mapping và service account.
7. Rà soát object storage IAM, bucket policy, public access, KMS key và prefix scope.
8. Kiểm tra filename, storage key, path traversal, symlink, hardlink, archive extraction và TOCTOU.
9. Xác minh ownership transfer, share revocation, retention, legal hold, deletion và restore.
10. So sánh metadata ứng dụng với storage ACL để phát hiện ownership drift và orphan object.
11. Kiểm thử bằng file, principal và tenant thử nghiệm trong scope được duyệt.
12. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục; cập nhật attack surface inventory.

Mỗi file/resource surface cần có internal ID, owner, tenant, storage location, filesystem/service identity, ACL, classification, lifecycle, share policy, retention và bằng chứng kiểm thử. Khi các trường này được duy trì và đối chiếu định kỳ, tổ chức có thể kiểm soát ai thực sự sở hữu, ai được phép truy cập và file còn tồn tại ở những nơi nào.

## Kết luận

File ownership có hai lớp cần được kiểm soát đồng thời: quyền sở hữu và ACL ở hệ điều hành hoặc object storage, cùng quan hệ owner/tenant và authorization trong ứng dụng. Một file chỉ an toàn khi process có quyền tối thiểu, resource được gắn với owner có thẩm quyền, mọi thao tác kiểm tra quyền theo object, và storage policy không mở rộng quyền ngoài dự kiến. Cần quản lý upload staging, path và link an toàn, signed URL có thời hạn, transfer có audit, bản sao và backup theo lifecycle, đồng thời phát hiện ownership drift giữa database và storage. Khi inventory bao phủ toàn bộ vòng đời file, tổ chức có thể giảm IDOR, truy cập chéo tenant, lộ dữ liệu và thay đổi tài nguyên trái phép.
