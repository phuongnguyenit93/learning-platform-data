# Bảo vệ tệp tạm, checkpoint và dữ liệu đã cách ly

## Mục tiêu học tập

Sau khi học bài này, người học có thể:

1. Nhận diện dữ liệu nhạy cảm vẫn tồn tại trong **tệp tạm (*temporary file*)**, **checkpoint** và **khu vực cách ly (*quarantine*)** dù pipeline đã xử lý xong một bản ghi.
2. Xây dựng mô hình đe dọa và xác định quyền truy cập, độ nhạy, vòng đời, thời hạn giữ và trách nhiệm sở hữu cho từng loại dữ liệu trung gian.
3. Áp dụng nguyên tắc đặc quyền tối thiểu, thư mục riêng, quyền tệp, mã hóa khi lưu và truyền, quản lý khóa, kiểm tra tính toàn vẹn và ghi tệp an toàn.
4. Thiết kế checkpoint có khả năng phục hồi, xác định đúng ranh giới commit và chống làm sai lệch offset, state hoặc phiên bản hợp đồng.
5. Thiết kế luồng cách ly giữ được bằng chứng xử lý lỗi và lineage nhưng không để payload nhạy cảm lộ qua log, dashboard hay dữ liệu xuất bản.
6. Sử dụng Java NIO để thực hành ghi tệp riêng tư theo quy trình staging → ghi hoàn tất → công bố, phân biệt bảo đảm cục bộ với bảo đảm ở mức hệ thống.
7. Kiểm thử tình huống phân quyền sai, mất điện, đầy đĩa, tệp bị sửa, retry, dữ liệu độc hại, sai checkpoint, phục hồi và hết hạn lưu trữ trong batch, streaming và hệ thống phân tán.

## 1. Vì sao dữ liệu trung gian là một bề mặt tấn công?

Trong module **DATA_PROCESSING**, dữ liệu đi qua nhiều công đoạn: đọc, chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp, khử trùng, quản lý trạng thái và công bố. Java Collections và Stream API thường được dùng để triển khai các phép biến đổi trong bộ nhớ, nhưng dữ liệu có thể **ra khỏi bộ nhớ** bất kỳ lúc nào:

- Bộ đọc ghi xuống đĩa một phần file đang tải hoặc file đã giải nén.
- Công đoạn sắp xếp hoặc gom nhóm ghi spill file vì vượt giới hạn heap.
- Task snapshot trạng thái dedup, offset, cửa sổ thời gian hoặc kết quả tổng hợp vào checkpoint.
- Bản ghi không hợp lệ được chuyển đến thư mục, bảng hoặc topic cách ly để điều tra.
- Job ghi kết quả vào tệp tạm rồi đổi tên sang tệp công bố.
- Hệ thống sao lưu, snapshot volume, lưu log hoặc tạo core/heap dump chứa bản sao ngoài dự kiến.

Một bảng dữ liệu cuối cùng có thể chỉ chứa tổng doanh thu theo vùng, trong khi tệp tạm vẫn giữ **đơn hàng gốc, mã khách hàng, thông tin cá nhân và khóa liên kết**. Vì vậy, chỉ bảo vệ bảng đích không đủ.

### 1.1. Bốn thuộc tính cần bảo vệ

| Thuộc tính | Câu hỏi bảo mật | Ví dụ thất bại |
| --- | --- | --- |
| **Bí mật (confidentiality)** | Ai có thể đọc nội dung và metadata? | Tệp CSV tạm được tạo trong thư mục dùng chung với quyền đọc rộng. |
| **Toàn vẹn (integrity)** | Ai được thay đổi nội dung, offset hoặc trạng thái? | Checkpoint bị sửa từ offset 180 thành 240, làm bỏ qua 60 sự kiện. |
| **Sẵn sàng (availability)** | Dữ liệu có còn để phục hồi, tái xử lý đúng thời hạn? | Script dọn dẹp xóa checkpoint đang được job sử dụng. |
| **Khả năng giải trình (auditability)** | Có biết nguồn gốc, phiên bản, ai truy cập và lý do xử lý không? | Không tìm được người đã tải toàn bộ dữ liệu cách ly. |

Những thuộc tính này liên quan tới tính đúng đắn của pipeline: checkpoint bị sửa có thể dẫn tới **mất dữ liệu hoặc xử lý lặp**; tệp cách ly bị mất có thể ngăn việc sửa và tái xử lý bản ghi lỗi.

## 2. Ba loại dữ liệu có mục đích và vòng đời khác nhau

| Loại | Mục đích | Có thể chứa gì? | Khi nào được xóa? |
| --- | --- | --- | --- |
| **Tệp tạm / staging / spill** | Hỗ trợ công đoạn đang chạy, ghi kết quả chưa công bố, giảm tải bộ nhớ. | Bản ghi thô, bản ghi đã chuẩn hóa, dữ liệu join, chunk chưa hoàn tất. | Khi công đoạn hoàn thành và không cần cho retry/rollback; có chính sách xử lý tệp mồ côi. |
| **Checkpoint / savepoint / state snapshot** | Đánh dấu tiến độ và trạng thái nhất quán để phục hồi. | Offset, version, hash/key, bảng dedup, cửa sổ, accumulator, snapshot state. | Khi có checkpoint mới được xác nhận an toàn và vượt thời hạn giữ/rollback theo chính sách. |
| **Quarantine / dead-letter data** | Giữ dữ liệu không qua hợp đồng hoặc không thể xử lý để điều tra/tái chạy. | Payload gốc hoặc tham chiếu đến nó, mã lỗi, nguồn, offset, contract version. | Theo thời hạn lưu, yêu cầu nghiệp vụ và quy định dữ liệu; sau khi xử lý/đã hết hạn. |

**Quarantine không phải thư mục rác không kiểm soát.** Bản ghi sai vẫn là dữ liệu thật và đôi khi còn nhạy cảm hơn dữ liệu đã được chuẩn hóa. Một payload có thể sai vì chứa nhiều trường bất thường, ký tự điều khiển, thẻ HTML hoặc dữ liệu chưa được che.

Checkpoint cũng không chỉ là một con số. Trong pipeline streaming có stateful join, window và dedup, snapshot có thể chứa **khóa nhận diện cá nhân, dữ liệu tham chiếu hoặc cả giá trị nghiệp vụ**, cần kiểm soát như dữ liệu sản xuất.

### 2.1. Sơ đồ dòng dữ liệu

```text
                SOURCE / broker / file
                         |
                  [READ / VERIFY]
                         |
            +------------+-------------+
            |                          |
        bản ghi đọc được          lỗi giải mã/schema
            |                          |
    [NORMALIZE / FILTER]               v
            |                    [QUARANTINE]
            +-- dữ liệu sai ----------> |
            |                           +--> metadata lỗi / quyền truy cập
    [JOIN / AGGREGATE]                  +--> payload gốc bảo vệ riêng
            |
            +---- spill/staging ----> [TEMP PRIVATE]
            |
        [CHECKPOINT] --------> [STATE + OFFSET + VERSION]
            |
         [PUBLISH] ----------> [SINK]
            |
     xác nhận commit + checkpoint hợp lệ
            |
     [RETENTION / CLEANUP / AUDIT]
```

Dòng từ checkpoint đến cleanup chỉ có ý nghĩa khi ranh giới commit, phục hồi và các tác vụ liên quan được thiết kế đầy đủ. Việc ghi file checkpoint thành công **không tự bảo đảm exactly-once** cho sink.

## 3. Lập mô hình đe dọa trước khi chọn biện pháp

Để chọn kiểm soát phù hợp, hãy mô tả **dữ liệu**, **đường lưu**, **người hoặc tiến trình có quyền** và **hậu quả** nếu bị đọc, sửa, phát lại hoặc xóa.

| Mối đe dọa | Cửa ngõ hoặc lỗi thiết kế | Hậu quả | Kiểm soát chính |
| --- | --- | --- | --- |
| Người dùng cục bộ đọc tệp tạm | Quyền đọc thư mục/tệp quá rộng | Lộ dữ liệu khách hàng | Thư mục riêng, ACL/POSIX mode, identity tách biệt. |
| Job khác ghi đè checkpoint | Shared directory, tên tệp dự đoán được | Bỏ qua hoặc chạy lại dữ liệu | Namespace riêng, write atomic, kiểm soát quyền, version/generation. |
| Path traversal từ ID bản ghi | Ghép trực tiếp ID vào tên file | Ghi ra ngoài vùng cho phép | Sinh tên tệp phía server, chuẩn hóa/kiểm tra path, không tin tên do nguồn gửi. |
| Symlink hoặc thao tác thay tệp (*TOCTOU*) | Tạo tệp trong thư mục mà bên khác sửa được | Ghi/đọc nhầm tệp | Thư mục không cho bên khác ghi, tạo tệp độc quyền, kiểm tra link, API filesystem phù hợp. |
| Rò rỉ từ log hoặc metric | Log raw payload hoặc ID nhạy cảm | Dữ liệu lan sang hệ thống quan sát | Redact, allowlist metadata, cấm payload thô trong log. |
| Kẻ tấn công đọc snapshot volume | Đĩa/snapshot/backup không mã hóa | Lộ checkpoint và tệp lỗi | Encryption at rest, quyền backup, KMS và lifecycle. |
| Payload sai được mở bởi người vận hành | CSV formula, HTML/script hoặc dữ liệu không tin cậy | Lừa người điều tra, thực thi công thức trong ứng dụng hiển thị | Hiển thị dưới dạng dữ liệu thuần, escape theo định dạng, không mở tự động bằng công cụ có quyền cao. |
| Mất điện hoặc crash trong lúc ghi | Tệp checkpoint mới ghi một nửa | Phục hồi từ trạng thái hỏng | Ghi tệp mới, flush/force, atomic publish và kiểm chứng phiên bản/toàn vẹn. |
| Dọn dẹp quá sớm | TTL không gắn với state và tiến độ | Không còn dữ liệu để replay | Retention có owner, checkpoint reference, grace period và audit. |
| Storage bị lấp đầy | Temp/quarantine tăng không giới hạn | Job treo, lỗi commit, downtime | Quota, cảnh báo, backpressure, admission và cleanup có kiểm soát. |

Mức độ rủi ro còn phụ thuộc nơi chạy: laptop phát triển, container, pod Kubernetes, máy ảo có nhiều service, volume dùng chung hay object store. Không phải biện pháp nào cũng áp dụng ở cùng một tầng.

## 4. Phân loại dữ liệu và quyền truy cập theo mục đích

Trước khi tạo tệp, xác định **loại dữ liệu**, **thời gian tồn tại**, **ai được dùng** và **đường ra**.

Ví dụ chính sách minh họa:

| Tài nguyên | Principal được phép | Hành động | Quy tắc |
| --- | --- | --- | --- |
| `stage/<run-id>/` | Identity worker của run | Tạo, đọc, sửa, xóa tệp đang xử lý | Không dùng chung tài khoản hệ thống với các service không liên quan. |
| `checkpoints/<job-id>/` | Job owner, recovery controller | Ghi thế hệ mới, đọc phiên bản hợp lệ, xóa có điều kiện | Không cho dashboard/consumer trực tiếp đọc payload snapshot. |
| `quarantine/raw/` | Dịch vụ ingest/cách ly; vai trò điều tra đặc quyền | Tạo và truy cập hạn chế | Payload gốc phải được bảo vệ ở mức độ nhạy phù hợp. |
| `quarantine/metadata/` | Dịch vụ giám sát, nhóm xử lý lỗi có thẩm quyền | Đọc mã lỗi và metadata tối thiểu | Hạn chế ID/PII và không cho tải raw trực tiếp qua dashboard. |
| `published/` | Bên nhận theo hợp đồng | Đọc kết quả đã commit | Không trộn staging/chưa xác thực vào đường công bố. |
| `backups/` | Backup service, recovery role | Sao lưu và phục hồi có kiểm soát | Kiểm soát bản sao, khóa, thời hạn lưu, truy cập và audit. |

Áp dụng **least privilege**: job xử lý không cần quyền xóa mọi checkpoint của tất cả job; dịch vụ đọc kết quả không cần quyền đọc bản ghi cách ly. Với môi trường đa tenant, phải tách identity và namespace cả trong file system, bucket, database, broker và key management.

### 4.1. Ranh giới tin cậy cần rõ

1. **Nguồn ngoài → parser:** payload là dữ liệu không tin cậy, kể cả nội dung được ghi trong error message.
2. **Parser → vùng staging:** có thể đã giải mã nhưng chưa chắc hợp lệ về nghiệp vụ.
3. **Stage → checkpoint:** state phải tương ứng với version, offset và ranh giới hoàn tất.
4. **Quarantine → công cụ điều tra:** người xem có thể thấy dữ liệu thô; cần quyền được cấp theo vai trò và theo vụ việc.
5. **Staging/checkpoint → object storage/backup:** bản sao có thể nằm ngoài host và tồn tại lâu hơn tệp gốc.

## 5. Tạo và bảo vệ thư mục/tệp tạm ở máy chủ

### 5.1. Không dựa vào tên tệp và thư mục dùng chung

Tên tệp có hậu tố ngẫu nhiên giúp tránh đụng tên và làm khó đoán, nhưng **không thay thế phân quyền**. Chẳng hạn, tạo một file mang tên khó đoán trong thư mục mà mọi người đều có quyền liệt kê/đọc vẫn có nguy cơ lộ dữ liệu.

Trong Java, tránh việc tự ghép `"/tmp/job-" + customerId + ".csv"` hoặc lấy `eventId` chưa kiểm tra làm tên tệp. Thay vào đó:

- Chọn **trusted base directory** do ứng dụng hoặc người quản trị chuẩn bị trước.
- Mỗi run/task tạo **thư mục riêng** với quyền tối thiểu.
- Dùng `Files.createTempDirectory` hoặc `Files.createTempFile` để cấp phát tên duy nhất, và truyền trực tiếp `dir` an toàn.
- Kiểm tra và thiết lập quyền ngay khi tạo; không cho phép bên khác sửa thư mục chứa tệp.
- Hạn chế path động: dùng mã định danh nội bộ đã chuẩn hóa hoặc tên sinh từ UUID; không sử dụng nội dung gốc làm đường dẫn.
- Đóng stream/file channel và dọn tài nguyên khi job thất bại; không xóa bừa bãi dữ liệu đang cần phục hồi.

Một file đang mở không tự trở nên riêng tư vì nó là “temporary”. Ngay cả khi tệp được xóa khỏi namespace, dữ liệu có thể còn trong cache, snapshot, backup hay trên thiết bị lưu trữ.

### 5.2. Quyền POSIX, Windows ACL và môi trường container

| Môi trường | Hướng kiểm soát | Lưu ý |
| --- | --- | --- |
| Linux/POSIX | Thư mục mode `0700`, tệp mode `0600` cho tài khoản service; kiểm tra owner/group/umask. | Quyền có thể bị ảnh hưởng bởi ACL mở rộng, mount/volume hoặc nhiều container dùng cùng UID. |
| Windows | DACL/ACL chỉ cấp quyền cần thiết cho tài khoản service và quản trị được chỉ định. | `chmod 600` không thay thế Windows ACL; cần kiểm chứng ACE kế thừa và quyền thực. |
| Container | Volume mount có chính sách quyền, UID/GID phù hợp, workload identity riêng. | Container khác trên cùng volume hoặc cùng UID có thể nhìn thấy dữ liệu. |
| Kubernetes | Namespace/ServiceAccount, volume, fsGroup/UID và policy của storage. | Secret trong volume không có nghĩa mọi file dữ liệu phát sinh đều được mã hóa. |
| Object storage | Bucket/prefix/IAM/KMS chính xác theo run hoặc tenant. | Tên prefix không phải ranh giới truy cập nếu IAM cho phép đọc cả bucket. |

Mode `0700`/`0600` bảo vệ trước các tiến trình có UID khác trong mô hình POSIX thông thường; tiến trình dùng cùng UID, tài khoản có quyền quản trị hoặc bên kiểm soát host vẫn có thể truy cập. Vì vậy cần identity riêng, ổ đĩa/snapshot mã hóa và hardening của môi trường chạy.

### 5.3. Đối phó symlink, hardlink và kiểm tra rồi sử dụng

Không chỉ gọi `normalize()` hoặc `startsWith()` rồi cho rằng đã an toàn. Trong thư mục mà kẻ khác có quyền ghi, đường dẫn có thể bị thay đổi **sau khi kiểm tra nhưng trước khi mở** (TOCTOU). `NOFOLLOW_LINKS` giúp hạn chế một phần rủi ro liên quan đến symbolic link nhưng không thay thế được việc giữ quyền đối với thư mục cha và toàn bộ thành phần đường dẫn.

Các nguyên tắc thiết kế:

- Không cho principal không tin cậy ghi vào thư mục đang dùng để staging/checkpoint.
- Tạo tệp mới theo cơ chế cấp phát an toàn, tránh “kiểm tra không tồn tại → tự mở tên cố định” khi có nhiều tiến trình cạnh tranh.
- Với yêu cầu chống thay đường dẫn mạnh, cân nhắc thao tác dựa trên directory handle và các API như `SecureDirectoryStream` nếu filesystem provider hỗ trợ.
- Không theo symlink từ payload đầu vào để đọc/chuyển dữ liệu; khi xóa, chỉ xóa các tệp chắc chắn thuộc namespace mà job sở hữu.
- Xác định cơ chế khóa/fencing khi nhiều worker có thể phục hồi cùng một job.

`ATOMIC_MOVE` giúp quá trình **công bố tên tệp** diễn ra nguyên tử trên filesystem hỗ trợ; nó không tự bảo đảm nguồn đọc/đích ghi được bảo vệ trước mọi kiểu race hoặc bảo đảm dữ liệu đã được flush bền vững.

## 6. Mã hóa dữ liệu khi lưu và khi truyền

Kiểm soát quyền tệp là tuyến phòng vệ đầu tiên. Khi dữ liệu nằm trên volume, trong backup, object storage hay đi qua mạng, cần thêm bảo vệ phù hợp.

### 6.1. Mã hóa khi lưu (*encryption at rest*)

Các lựa chọn thường gặp:

- **Mã hóa toàn bộ volume/ổ đĩa** cho tệp staging và checkpoint; phù hợp để bảo vệ snapshot hoặc thiết bị lưu trữ bị truy cập trái phép ở tầng vật lý.
- **Server-side encryption của object store** với khóa do nhà cung cấp hoặc KMS quản lý; cần kiểm soát principal được phép giải mã, không chỉ quyền đọc object.
- **Application-level encryption** trước khi ghi tệp/quarantine, hữu ích khi phải giữ bí mật ngay cả với một số tầng storage hoặc khi chuyển dữ liệu qua nhiều vùng tin cậy.

Mã hóa không thay thế ACL: ứng dụng có quyền giải mã vẫn có thể rò rỉ dữ liệu qua log, HTTP hoặc bản sao khác. Đồng thời, mã hóa toàn volume có thể bảo vệ dữ liệu khi thiết bị ở trạng thái tắt, nhưng hệ điều hành đang chạy và đã mount volume vẫn có thể đọc plaintext theo quyền truy cập.

### 6.2. Mã hóa xác thực và quản lý khóa

Khi tự mã hóa payload tại tầng ứng dụng, dùng một **cơ chế mã hóa xác thực** được hỗ trợ và kiểm thử, chẳng hạn AES-GCM qua thư viện/API phù hợp. Các yêu cầu thiết kế bao gồm:

- Khóa dữ liệu có nguồn từ KMS/HSM hoặc quy trình quản lý khóa được tổ chức phê duyệt; không hardcode khóa hoặc lưu cùng quyền với ciphertext.
- Dùng nonce/IV đúng kích thước và **không bao giờ tái sử dụng nonce với cùng khóa** trong AES-GCM. Nonce ngẫu nhiên 96 bit là một lựa chọn thường dùng khi sinh bằng nguồn ngẫu nhiên mật mã và quản lý số lần sử dụng khóa thích hợp.
- Dùng authenticated additional data (AAD) cho metadata cần ràng buộc như `contractVersion`, `jobId` hay loại payload; AAD cũng cần hạn chế thông tin nhạy cảm.
- Lưu đủ thông tin cho giải mã và xoay khóa: format version, key identifier, nonce, tag và ciphertext; không lưu key plaintext.
- Phải xác thực tag **trước khi sử dụng** plaintext. Thất bại xác thực cần được coi là lỗi toàn vẹn, không tự bỏ qua.
- Quy trình backup, restore, retention và key rotation phải xét khả năng giải mã checkpoint cũ. Xóa khóa có thể khiến cả bản sao dữ liệu hợp lệ không thể phục hồi.

Không nên phát minh thuật toán mã hóa, tự sử dụng `Base64` như biện pháp bảo mật, hoặc xem checksum SHA-256 đơn thuần là bằng chứng chống sửa dữ liệu do kẻ tấn công chủ động. Checksum phát hiện hỏng ngẫu nhiên; **MAC/chữ ký hoặc mã hóa xác thực** mới có tác dụng xác thực nguồn/tính toàn vẹn theo mô hình quản lý khóa thích hợp.

### 6.3. Mã hóa trên đường truyền

Khi copy checkpoint giữa node, gửi bản ghi vào dead-letter topic, tải file staging lên object store hoặc truy vấn dịch vụ tham chiếu, áp dụng TLS và xác thực principal/endpoint phù hợp. Thư mục cục bộ `0700` không giúp gì cho payload truyền qua HTTP không bảo vệ.

Không ghi khóa, access token, URL có chữ ký hoặc secret vào `exception.getMessage()`, tên tệp và log. URL tải dữ liệu cách ly nếu phải cung cấp nên có thời hạn ngắn, quyền hẹp, ghi audit và không công khai trong metric.

## 7. Ghi tệp an toàn: staging, kiểm tra, công bố

Một lỗi phổ biến là ghi thẳng vào file “đã hoàn tất”. Nếu tiến trình crash giữa chừng, consumer có thể nhìn thấy dữ liệu không đầy đủ.

### 7.1. Quy trình được khuyến nghị

```text
[Chuẩn bị namespace riêng, kiểm tra quyền]
                     |
                     v
[Tạo file mới, tên tạm, quyền hạn chế]
                     |
                     v
[Ghi nội dung + metadata phiên bản]
                     |
                     v
[Flush / force dữ liệu nếu durability yêu cầu]
                     |
                     v
[Đóng file, kiểm tra kích thước/hash/format]
                     |
                     v
[Atomic rename / commit manifest khi hỗ trợ]
                     |
                     v
[Consumer chỉ nhận file/generation đã công bố]
                     |
                     v
[Đối soát, retention và dọn file mồ côi]
```

Cần phân biệt ba ý nghĩa:

1. **Atomic visibility:** consumer nhìn thấy file cũ hoặc file mới, không nhìn thấy tệp đang ghi dở, khi thao tác rename nguyên tử được filesystem hỗ trợ.
2. **Crash durability:** dữ liệu và metadata vẫn tồn tại sau mất điện. Có thể cần `FileChannel.force(true)` và cơ chế đồng bộ metadata thư mục, tùy hệ điều hành/filesystem; `ATOMIC_MOVE` **không bảo đảm tuyệt đối crash durability**.
3. **End-to-end exactly-once:** bản ghi được công bố đúng một lần ở sink theo giao thức commit/checkpoint. Ghi file atomic trên một node **không tự tạo được bảo đảm này**.

Không tự fallback sang copy thường khi `ATOMIC_MOVE` không được hỗ trợ nếu hợp đồng công bố đòi tính nguyên tử. Có thể thiết kế một giao thức khác bằng immutable object + manifest có điều kiện, hoặc yêu cầu filesystem hỗ trợ rồi fail có kiểm soát.

### 7.2. Ghi nhiều tệp thuộc cùng một batch

Một batch chứa 50 chunk file có thể được ghi riêng từng chunk; rename từng file không tạo ra **một giao dịch nguyên tử trên toàn bộ 50 file**. Consumer cần một **manifest/commit marker** chỉ xuất hiện khi các chunk đã được ghi và xác nhận đầy đủ.

Manifest nên ghi số lượng chunk, phiên bản, checksum/size theo nhu cầu, phiên bản hợp đồng và ID của run. Consumer đọc manifest và chỉ xử lý bộ file đã commit. Với object store, không giả định `rename` là nguyên tử; nhiều hệ thống thực chất làm copy rồi delete.

## 8. Bảo vệ checkpoint để phục hồi đúng

### 8.1. Checkpoint phải mô tả một trạng thái nhất quán

Với pipeline chỉ đọc và ghi đơn giản, checkpoint có thể lưu offset đã xử lý. Nhưng khi có phép join có trạng thái, dedup hoặc cửa sổ thời gian, checkpoint thường cần:

- Job/task identity, source partition và offset/sequence tương ứng.
- Phiên bản format, schema và code/contract cần để giải mã state.
- State của khóa, tập ID đã xử lý, accumulator, window và timer/watermark khi có.
- Mốc kết quả được xác nhận tại sink hoặc tham chiếu tới transaction/commit.
- Checksum/MAC/AEAD tag để phát hiện hỏng hoặc sửa trái phép theo mô hình bảo mật.
- Generation, checkpoint ID và metadata phục hồi; giới hạn quyền của actor tạo/đọc/xóa.

**Offset không thể đứng độc lập với state.** Ví dụ state đã chứa `eventId=E100` nhưng offset được ghi trước khi việc cập nhật state hoàn tất có thể khiến replay và dedup sai. Cần tạo snapshot nhất quán với cơ chế barrier/checkpoint của framework hoặc giao thức transaction được thiết kế cụ thể.

### 8.2. Snapshot, công bố checkpoint và commit của sink

Trong mô hình khái quát:

```text
Đọc record R từ source
        |
  Biến đổi + cập nhật state
        |
  Chuẩn bị ghi output
        |
  Sink ACK/commit theo giao thức
        |
  Checkpoint ghi thế hệ nhất quán
        |
  Xác nhận checkpoint có thể phục hồi
```

Đây **không phải thứ tự bắt buộc** cho mọi engine. Một số hệ thống snapshot state trước khi hoàn tất transaction sink rồi commit dựa trên callback/2-phase protocol; framework chịu trách nhiệm phối hợp. Phải tuân thủ cam kết của engine và sink thay vì tự xây một chuỗi thao tác suy đoán.

Hãy nêu rõ dạng bảo đảm của pipeline: at-most-once, at-least-once, hoặc exactly-once **trong phạm vi nào** (state, output, bảng đích, topic...). Retry nhiều lần không đồng nghĩa ghi trùng nếu sink có idempotency key hoặc transaction phù hợp; ngược lại, checkpoint thành công vẫn có thể ghi trùng khi sink không hỗ trợ cơ chế cần thiết.

### 8.3. Chống rollback và sửa offset

Chỉ mã hóa và xác thực từng file checkpoint chưa ngăn được kẻ có quyền chọn **checkpoint cũ nhưng vẫn hợp lệ**. Nếu lùi offset có thể gây phát lại, còn nhảy đến checkpoint sai làm bỏ sót dữ liệu. Để chống rollback trái phép, có thể dùng:

- Thế hệ tăng đơn điệu (`generation`) được quản lý bằng catalog đáng tin cậy.
- Conditional update/CAS, ETag hoặc transaction khi đổi con trỏ checkpoint hiện hành.
- Fencing token cho leader/worker, ngăn worker cũ ghi trạng thái sau khi bị thay thế.
- Audit các lần chọn generation và vai trò phục hồi, quy trình phê duyệt rollback có chủ đích.
- Không xóa thế hệ cuối cùng đã xác nhận chỉ vì thấy tệp mới được tạo.

Bản snapshot hoàn chỉnh cần được kiểm tra cả schema, checksum/AEAD, kích thước, số lượng partition và ranh giới trạng thái trước khi phục hồi.

### 8.4. Retention theo chuỗi phụ thuộc

Giữ tối thiểu một tập thế hệ checkpoint **đủ để phục hồi theo chính sách**, kể cả metadata và key giải mã còn hiệu lực. Khi xóa một thế hệ, xác minh không còn job/task, savepoint, legal hold hoặc quy trình rollback nào tham chiếu nó. Số thế hệ và thời gian lưu là quyết định nghiệp vụ/vận hành, không có một giá trị đúng cho mọi hệ thống.

## 9. Thiết kế khu vực cách ly (quarantine)

Quarantine là **kết quả nghiệp vụ có kiểm soát** cho bản ghi không thể xử lý, không đơn thuần là nơi đẩy mọi exception.

### 9.1. Tách metadata lỗi với payload gốc

Nên phân chia:

- **Metadata:** mã lỗi ổn định, tên stage, `contractVersion`, `pipelineRunId`, source partition/offset hoặc file/line, thời điểm phát hiện, số lần retry hợp lệ, trạng thái xử lý.
- **Raw payload:** dữ liệu nhạy cảm hoặc không đáng tin cậy; lưu ở vùng được mã hóa, với quyền truy cập hạn chế hơn và thời hạn lưu riêng.
- **Liên kết:** một ID nội bộ đủ để tham chiếu từ metadata tới raw payload khi điều tra được phép.

Ví dụ một bản ghi metadata minh họa:

```yaml
caseId: q-9c2f
sourceRef: orders/partition-2/offset-12840
stage: normalize-amount
contractVersion: order-v3
reasonCode: INVALID_AMOUNT
firstSeenAt: 2026-01-02T10:00:00Z
disposition: PENDING_REVIEW
rawPayloadRef: encrypted-quarantine-object-id
```

Không coi YAML này là định dạng chuẩn phải dùng trong mọi hệ thống. `sourceRef`, `caseId` và tên file cũng có thể là dữ liệu nhạy cảm khi kết hợp với hệ thống khác, nên phải kiểm soát quyền đọc metadata.

### 9.2. Không tin dữ liệu vừa bị từ chối

Một payload được cách ly có thể chứa:

- Chuỗi rất dài, chuỗi Unicode bất thường, byte điều khiển hoặc mã hóa sai.
- CSV formula bắt đầu bằng ký tự mà phần mềm bảng tính có thể xử lý như công thức.
- HTML/JavaScript nếu được đưa vào giao diện xem dữ liệu mà không escape.
- JSON/XML/ZIP nén sâu hoặc nhiều tầng làm tốn CPU/RAM khi mở.
- URL, đường dẫn file hoặc mã định danh đánh lừa người vận hành.
- Giá trị khiến parser/công cụ điều tra bị treo hay hết bộ nhớ.

Khi xem dữ liệu cách ly, trình bày dưới dạng **text thuần đã escape theo ngữ cảnh** và giới hạn kích thước/tốc độ. Nếu xuất CSV cho người điều tra, phải có chính sách chống thực thi công thức và hướng dẫn mở an toàn. Không cho payload tự quyết định path, command, template hoặc điểm đến retry.

### 9.3. Phân biệt lỗi dữ liệu với lỗi hạ tầng

| Trường hợp | Hành động thường phù hợp |
| --- | --- |
| Số tiền không phân tích được hoặc vi phạm hợp đồng | Cách ly hoặc reject theo mã lỗi nghiệp vụ. |
| Schema mới không tương thích | Dừng hoặc định tuyến tới vùng kiểm tra schema có kiểm soát. |
| Thiếu dữ liệu tham chiếu nhưng dự kiến sẽ xuất hiện sau | Retry/defer có giới hạn theo hợp đồng hoặc cách ly tạm. |
| DB timeout, mạng gián đoạn, service trả 503 | Retry có backoff/jitter và hạn chế tải; không đổ mọi attempt thành bản ghi raw mới. |
| Payload trùng chính xác đã xử lý | Dedup theo chính sách; không xem là “lỗi dữ liệu” nếu replay bình thường. |
| Cùng khóa/phiên bản nhưng payload mâu thuẫn | Quarantine hoặc chặn công bố theo quy tắc conflict. |

Quarantine cũng cần chống trùng case khi sự kiện được phát lại. Một record lỗi có thể qua validation nhiều lần; phân biệt `attempts`, `uniqueRejected` và số case đang mở.

### 9.4. Truy cập và tái xử lý có kiểm soát

Quy trình điển hình:

1. Nhận case có mã lỗi và tham chiếu nguồn, không tải raw mặc định lên dashboard.
2. Kiểm tra quyền theo vai trò và lý do truy cập; ghi audit khi đọc payload.
3. Xác định lỗi nguồn hay lỗi quy tắc xử lý, phiên bản hợp đồng và phạm vi ảnh hưởng.
4. Sửa nguồn hoặc cập nhật quy tắc qua thay đổi có kiểm thử; không sửa tùy tiện raw payload đã cách ly làm mất bằng chứng.
5. Tái xử lý trong một run mới với idempotency key, version và điểm đầu rõ ràng.
6. Đối soát kết quả, đánh dấu case `RESOLVED`/`REJECTED_FINAL`; áp dụng retention.
7. Nếu cần sửa dữ liệu, giữ metadata liên kết giữa bản gốc và phiên bản đã chỉnh theo chính sách audit.

Không coi việc “đã retry” là “đã khắc phục”; chỉ xác nhận khi kết quả mới vượt hợp đồng và được commit.

## 10. Retention, dọn dẹp và xóa dữ liệu

### 10.1. Dọn tệp mồ côi khác với xóa dữ liệu còn giá trị

- **Tệp staging mồ côi:** file chưa công bố và không còn owner chạy; chỉ xóa sau khi xác minh lease/run đã kết thúc và không còn phục hồi đang diễn ra.
- **Checkpoint cũ:** chỉ xóa khi generation mới đã được xác nhận sử dụng được và các thế hệ cần cho rollback đều được giữ.
- **Payload cách ly:** giữ theo yêu cầu nghiệp vụ, thời hạn điều tra, nghĩa vụ lưu và quyền xóa của chủ thể dữ liệu (khi áp dụng).
- **Bản sao lưu/snapshot/version object:** phải được tính vào vòng đời; xóa file gốc có thể không xóa bản sao.
- **Khóa mã hóa:** không hủy key trước khi tất cả bản sao cần phục hồi đã hết thời hạn lưu hoặc được mã hóa lại.

Quy trình dọn dẹp nên có **owner**, kiểm tra quyền, cửa sổ an toàn, giới hạn tốc độ, audit và metric số byte/bản ghi xóa. Không chạy lệnh xóa đệ quy từ biến path do payload cung cấp.

### 10.2. Không hứa “xóa sạch vật lý” chỉ bằng API xóa file

`Files.delete(...)` thường xóa liên kết tên tệp khỏi filesystem; không bảo đảm không khôi phục được các block vật lý trên SSD, snapshot, replica, backup hoặc storage có copy-on-write. Nếu yêu cầu xóa mạnh, cần chính sách của nền tảng lưu trữ, lifecycle/version purge và đôi khi **cryptographic erasure** bằng hủy khóa theo đúng phạm vi. Hủy khóa cũng có thể làm mất khả năng phục hồi dữ liệu hợp lệ, nên cần xác nhận quan hệ phụ thuộc.

### 10.3. Giới hạn dung lượng và backpressure

Hãy theo dõi:

```text
stage_bytes_current
checkpoint_bytes_current
quarantine_bytes_current
quarantine_cases_open
oldest_quarantine_case_age
stale_temp_files_count
checkpoint_last_success_timestamp
checkpoint_restore_failures_total
cleanup_deleted_bytes_total
storage_write_failures_total
```

Khi storage gần đầy, chỉ tăng buffer có thể làm lỗi nặng thêm. Có thể giảm tốc nhận, giới hạn in-flight, tạm dừng job, mở rộng dung lượng theo quy trình hoặc dọn dữ liệu mồ côi đã xác minh. **Không tự xóa checkpoint hiện hành để lấy chỗ trống.**

## 11. Bảo vệ object storage, broker và hệ thống phân tán

### 11.1. Object store không hoạt động như filesystem cục bộ

Các API object store thường không có `rename` nguyên tử cho một tập object. Nên dùng **immutable objects + manifest/commit marker**, có conditional write hoặc generation control khi đổi con trỏ trạng thái. Kiểm soát rõ:

- Bucket/prefix theo môi trường, ứng dụng và tenant; chính sách IAM không cho wildcard rộng.
- Server-side encryption và quyền sử dụng KMS key.
- TLS cho upload/download; tránh URL tạm không giới hạn thời gian.
- Versioning, replication, lifecycle, legal hold/object lock nếu cần theo yêu cầu.
- Metadata tối thiểu; không đưa token, PII, raw payload nhạy cảm vào object key.
- Kiểm tra checksum/AEAD/manifest khi đọc, giới hạn kích thước object và số lần retry.
- Audit quyền đọc, ghi, xóa; phân tách quyền tạo snapshot với quyền hủy checkpoint.

Một object key như `jobs/acme/checkpoint/42` không phải bằng chứng rằng chỉ job `acme` được phép đọc. Quyền thực sự do IAM/policy và key management quyết định.

### 11.2. Message broker và dead-letter topic

Với streaming, bản ghi cách ly có thể được gửi vào topic riêng. Cần bảo vệ ở **cả broker lẫn consumer**:

- ACL publish/subscribe và mã hóa truyền tải.
- Retention, replication và quota của topic.
- Kiểm soát schema/size/metadata; không đưa bí mật vào header.
- Consumer có quyền đọc raw payload phải có mục đích rõ, audit và cơ chế ẩn giá trị nhạy cảm.
- Dedup/case ID để retry không nhân số lượng sự kiện lỗi một cách mù quáng.

Nếu cần giữ raw lâu hơn retention của topic, dùng vùng lưu phù hợp đã mã hóa; không nghĩ rằng dead-letter topic luôn là kho lưu trữ vĩnh viễn.

### 11.3. Xử lý song song, lease và fencing

Khi nhiều worker cùng thực hiện một job:

- Dùng run/job/partition namespace riêng để tránh ghi đè tệp nhau.
- Gắn generation/epoch cho checkpoint và con trỏ state.
- Worker hết lease không được tiếp tục công bố checkpoint cũ.
- Snapshot nhiều partition cần ranh giới nhất quán trước khi được công nhận có thể phục hồi.
- Kiểm tra checksum/state schema và mốc offset sau restore.
- Bảo vệ thông tin truy cập state backend; worker không được tự truy cập trạng thái tenant khác.

Một checkpoint tạo từ 9 partition ở epoch mới và 1 partition ở epoch cũ có thể không đại diện một lát cắt trạng thái hợp lệ; quy trình commit phải kiểm soát sự nhất quán theo engine.

## 12. Ví dụ Java 17: tạo vùng riêng và ghi checkpoint/quarantine metadata an toàn

Ví dụ dưới đây tập trung vào **quyền truy cập, nguyên tắc không ghi raw payload vào log, ghi qua tệp tạm và công bố atomic** trên filesystem POSIX. Ví dụ dùng metadata không nhạy cảm để dễ tự kiểm tra. Trong hệ thống thật, **payload cần mã hóa** và có thể phải dùng snapshot/commit protocol của framework.

**Điều kiện chạy:** thư mục cha được chuẩn bị bởi người quản trị/application, thuộc quyền service account và có mode `0700`; filesystem phải hỗ trợ POSIX permissions và `ATOMIC_MOVE` trong cùng filesystem. Ví dụ chủ động dừng trên Windows/ACL provider hoặc filesystem không hỗ trợ các yêu cầu này. Trên Windows, phải triển khai kiểm tra DACL riêng và xác minh quyền kế thừa; không giả sử có thể sử dụng `chmod` hoặc POSIX mode.

Lưu đoạn sau thành `SecureIntermediateFilesDemo.java` trên môi trường Java 17 hỗ trợ POSIX.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class SecureIntermediateFilesDemo {

    private static final Set<PosixFilePermission> PRIVATE_DIR =
            PosixFilePermissions.fromString("rwx------");
    private static final Set<PosixFilePermission> PRIVATE_FILE =
            PosixFilePermissions.fromString("rw-------");

    private static final FileAttribute<Set<PosixFilePermission>> DIR_ATTR =
            PosixFilePermissions.asFileAttribute(PRIVATE_DIR);
    private static final FileAttribute<Set<PosixFilePermission>> FILE_ATTR =
            PosixFilePermissions.asFileAttribute(PRIVATE_FILE);

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new SecurityException(message);
        }
    }

    // Chỉ chấp nhận thư mục cha đã được quản trị và bảo vệ sẵn.
    static void checkTrustedParent(Path parent) throws IOException {
        check(Files.isDirectory(parent, LinkOption.NOFOLLOW_LINKS),
                "trusted parent must be a real directory");
        check(Files.getFileStore(parent)
                        .supportsFileAttributeView(PosixFileAttributeView.class),
                "POSIX permissions required for this demonstration");
        check(Files.getPosixFilePermissions(
                        parent, LinkOption.NOFOLLOW_LINKS
                ).equals(PRIVATE_DIR),
                "trusted parent must have exactly 0700 permissions");
    }

    static Path newPrivateDir(Path parent, String name) throws IOException {
        Path directory = Files.createDirectory(parent.resolve(name), DIR_ATTR);
        check(Files.getPosixFilePermissions(
                        directory, LinkOption.NOFOLLOW_LINKS
                ).equals(PRIVATE_DIR), "directory permissions mismatch");
        return directory;
    }

    // Tên file nhận từ code có kiểm soát; không nhận đường dẫn từ payload.
    // Không fallback sang copy khi ATOMIC_MOVE không được hỗ trợ.
    static Path writePrivateAtomic(
            Path directory, String fixedName, byte[] bytes
    ) throws IOException {
        check(!fixedName.contains("/") && !fixedName.contains("\\")
                        && !fixedName.equals(".") && !fixedName.equals(".."),
                "invalid fixed filename");

        Path destination = directory.resolve(fixedName);
        check(!Files.exists(destination, LinkOption.NOFOLLOW_LINKS),
                "destination unexpectedly exists");

        Path temporary = Files.createTempFile(
                directory, ".pending-", ".tmp", FILE_ATTR
        );

        try {
            check(Files.getPosixFilePermissions(
                            temporary, LinkOption.NOFOLLOW_LINKS
                    ).equals(PRIVATE_FILE), "temporary file permissions mismatch");

            try (FileChannel channel = FileChannel.open(
                    temporary,
                    StandardOpenOption.WRITE,
                    LinkOption.NOFOLLOW_LINKS
            )) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            // Trong thư mục riêng mới tạo, không có tiến trình không tin cậy
            // được phép thay tên đích hoặc tệp tạm trong lúc publish.
            Files.move(
                    temporary, destination, StandardCopyOption.ATOMIC_MOVE
            );

            check(Files.isRegularFile(
                            destination, LinkOption.NOFOLLOW_LINKS
                    ), "published file must be regular");
            check(Files.getPosixFilePermissions(
                            destination, LinkOption.NOFOLLOW_LINKS
                    ).equals(PRIVATE_FILE), "published file permissions mismatch");

            return destination;
        } finally {
            // Nếu move thành công, đường dẫn tạm không còn.
            // Nếu lỗi, xóa tệp dang dở nhưng không can thiệp file đã publish.
            Files.deleteIfExists(temporary);
        }
    }

    public static void main(String[] args) throws IOException {
        check(args.length == 1, "provide one trusted parent directory");
        Path parent = Path.of(args[0]).toAbsolutePath().normalize();
        checkTrustedParent(parent);

        // Tên run là ngẫu nhiên, không dùng customerId hoặc payload.
        Path runDir = Files.createTempDirectory(parent, "dp-run-", DIR_ATTR);
        Path stagingDir = newPrivateDir(runDir, "staging");
        Path checkpointDir = newPrivateDir(runDir, "checkpoints");
        Path quarantineDir = newPrivateDir(runDir, "quarantine-metadata");

        Path staged = writePrivateAtomic(
                stagingDir,
                "normalized-v1.txt",
                "accepted=2\nrejected=1\n".getBytes(StandardCharsets.UTF_8)
        );

        // Offset chỉ là minh họa, chưa gắn với giao thức commit sink.
        String checkpoint = "format=1\n"
                + "source=orders-partition-0\n"
                + "offset=128\n"
                + "accepted=2\n";

        Path checkpointFile = writePrivateAtomic(
                checkpointDir,
                "checkpoint-v1.txt",
                checkpoint.getBytes(StandardCharsets.UTF_8)
        );

        // Metadata cách ly; KHÔNG đưa raw payload/PII vào file này.
        String quarantineMetadata = "sourceRef=orders/0/129\n"
                + "contractVersion=order-v2\n"
                + "reasonCode=INVALID_AMOUNT\n"
                + "rawPayloadStored=false\n";

        Path caseFile = writePrivateAtomic(
                quarantineDir,
                "case-v1.txt",
                quarantineMetadata.getBytes(StandardCharsets.UTF_8)
        );

        check(Files.readString(
                checkpointFile, StandardCharsets.UTF_8
        ).equals(checkpoint), "checkpoint readback failed");
        check(Files.readString(
                caseFile, StandardCharsets.UTF_8
        ).equals(quarantineMetadata), "quarantine metadata readback failed");
        check(Files.exists(staged), "staging file missing");

        System.out.println("private directories=3");
        System.out.println("staging/checkpoint/quarantine=written");
        System.out.println("checkpoint/quarantine readback=PASS");
        System.out.println("CHECKS=PASS");
        // Giữ tệp ví dụ để kiểm tra quyền; xóa theo chính sách của bài thực hành.
    }
}
```

Đầu ra dự kiến (trên hệ thống đáp ứng điều kiện):

```text
private directories=3
staging/checkpoint/quarantine=written
checkpoint/quarantine readback=PASS
CHECKS=PASS
```

### 12.1. Tại sao ví dụ làm như vậy?

1. **Thư mục cha đáng tin cậy:** không dùng thư mục tạm công cộng làm nơi bảo đảm an toàn. Thư mục cha và namespace của run phải được bảo vệ trước khi tạo file.
2. **Tạo với quyền hạn chế:** `FileAttribute` áp dụng quyền tại lúc tạo, giảm cửa sổ file tồn tại với quyền quá rộng. Sau khi tạo còn đọc lại quyền để phát hiện cấu hình không như mong đợi.
3. **Tên không dựa trên đầu vào:** tránh path traversal và lộ danh tính trong tên tệp.
4. **Tệp `.pending-*`:** consumer chỉ xử lý tên đích đã công bố, không đọc nội dung đang ghi.
5. **`FileChannel.force(true)`:** yêu cầu filesystem flush dữ liệu tệp; đây vẫn không phải cam kết durability xuyên mọi loại thiết bị hoặc metadata thư mục.
6. **`ATOMIC_MOVE`:** yêu cầu filesystem hỗ trợ rename nguyên tử. Trong ví dụ, thư mục run mới và riêng nên đích chưa tồn tại; bài thực tế cần giao thức generation/manifest khi có nhiều lần ghi.
7. **Quarantine metadata:** chỉ lưu mã lỗi và tham chiếu; nếu cần payload gốc, phải dùng vùng lưu khác có mã hóa và phân quyền tương ứng.
8. **Readback:** phát hiện ghi sai/trống trước khi xem kết quả là hoàn tất.

**Giới hạn bảo mật cần hiểu:** đoạn mã không kiểm tra toàn bộ symlink trong mọi thành phần đường dẫn cha, không chống tiến trình độc hại cùng UID/đặc quyền host, không triển khai mã hóa hay audit, và chưa đảm bảo crash-durable publication của toàn bộ job. Nó chỉ minh họa một số thao tác tệp an toàn trên POSIX với giả định thư mục cha đã được quản trị. Nếu cần bảo vệ trước tác nhân có thể thay thư mục cha, phải dùng cơ chế xác minh đường dẫn, chủ sở hữu và filesystem handle mạnh hơn.

### 12.2. Kết nối với Java Collections/Stream API

Trong pipeline thực, kết quả `stream().filter(...).collect(...)` hoặc snapshot state từ `Map` có thể được serialize xuống staging/checkpoint. Việc xử lý trong bộ nhớ bằng Stream API **không tự che dữ liệu khi serialize**. Với `groupingBy`, dedup state hoặc window accumulator, cần phân loại giá trị đang giữ; tránh đưa `Map.toString()` chứa toàn bộ bản ghi vào checkpoint log.

Nếu pipeline đọc/ghi file bằng `Files.lines(...)`, stream đó gắn với tài nguyên I/O và phải được đóng:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path approvedFile = Path.of("input-owned-by-pipeline.txt");

// approvedFile phải được xác minh quyền/nguồn trước khi dùng.
try (Stream<String> lines = Files.lines(
        approvedFile, StandardCharsets.UTF_8
)) {
    long count = lines.filter(line -> !line.isBlank()).count();
    System.out.println("nonEmptyLines=" + count);
}
```

Trong ví dụ ngắn này, tên tệp chỉ mang tính minh họa. Kiểm soát actual path, data classification và logging phải được thực hiện bởi ứng dụng sở hữu file.

## 13. Kiểm thử các thuộc tính bảo mật và khả năng phục hồi

Các bài kiểm thử phải xác minh **hành vi dự kiến khi có lỗi**, không chỉ kiểm tra quá trình thành công.

| ID | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| S01 | Base directory không tồn tại hoặc là symlink | Demo từ chối, không tạo file ngoài namespace cho phép. |
| S02 | Thư mục cha có mode cho nhóm/người khác đọc/ghi | Demo từ chối; không tiếp tục với dữ liệu nhạy cảm. |
| S03 | Tạo thư mục run và file POSIX | Quyền thư mục `0700`, tệp `0600`. |
| S04 | Tên file chứa `../`, `/`, `\` hoặc `..` | Từ chối, không thoát khỏi thư mục được cấp. |
| S05 | Đích file đã tồn tại | Từ chối ghi đè trong workflow ví dụ; sử dụng generation riêng. |
| S06 | Ghi tệp bị lỗi giữa chừng | Không công bố file hoàn chỉnh giả; tệp tạm được xử lý theo chính sách cleanup. |
| S07 | Filesystem không hỗ trợ atomic move | Báo lỗi có kiểm soát; không âm thầm dùng copy thường. |
| S08 | File checkpoint bị thay đổi nội dung | Phát hiện bằng checksum/MAC/AEAD và dừng restore nếu không hợp lệ. |
| S09 | Checkpoint có format/schema version sai | Từ chối hoặc chạy migration đã thiết kế rõ; không tự parse bừa. |
| S10 | Checkpoint cũ được chọn sau khi có thế hệ mới | Fencing/generation policy xử lý rollback trái phép; ghi audit. |
| S11 | Worker cũ tiếp tục ghi sau rebalance | Fencing từ chối commit của worker đã mất lease. |
| S12 | Bản ghi lỗi chứa PII và ký tự điều khiển | Không đưa raw vào log/metric; giao diện xem escape an toàn. |
| S13 | 100% bản ghi bị cách ly | Số rejected đúng, không công bố tổng sai và quota không bị vượt không kiểm soát. |
| S14 | Cùng bản ghi lỗi được retry 3 lần | Có chính sách một logical case với `attemptCount` phù hợp, không tạo ba case vô nghĩa. |
| S15 | Người không có vai trò mở payload cách ly | Bị từ chối và ghi audit truy cập theo chính sách. |
| S16 | Dữ liệu cách ly hết hạn | Xóa theo policy, kể cả object versions/replicas khi cần; kiểm tra giữ lại metadata audit tối thiểu. |
| S17 | Tệp tạm mồ côi sau crash | Dọn khi lease hết và không còn tham chiếu; không ảnh hưởng job đang chạy. |
| S18 | Quota/quarantine storage đầy | Backpressure/fail-safe có kiểm soát; không ghi file một phần như kết quả thành công. |
| S19 | Backup chứa checkpoint cũ cần restore | Key còn giải mã được, phiên bản tương thích, số liệu phục hồi đúng. |
| S20 | Sink commit thành công nhưng ACK bị mất | Retry theo giao thức idempotency/transaction, không nhân đôi output. |

S08–S20 là yêu cầu kiểm thử hệ thống khi đã triển khai các thành phần tương ứng; đoạn Java ở mục 12 chỉ kiểm tra một phần hành vi tệp cục bộ.

### 13.1. Đối soát dữ liệu khi phục hồi

Hãy kiểm tra trên cùng source range và state generation:

\[
N_{\text{read}} = N_{\text{accepted}} + N_{\text{filtered}} + N_{\text{rejected}}
\]

Phương trình này chỉ áp dụng khi mỗi bản ghi đọc được phân loại vào đúng một nhánh. Với join 1–n, fan-out hay retry, không dùng số dòng sau mỗi stage trực tiếp trong phương trình.

Kiểm tra thêm:

\[
\sum_{\text{accepted}} amount
=
\sum_{\text{groups}} total
\]

với điều kiện cùng đơn vị tiền tệ, không mất/nhân bản bản ghi và quy tắc làm tròn nhất quán. Sau restore từ checkpoint, cần xác minh không tạo thêm output đã commit hoặc bỏ qua offset chưa commit. Nếu state có window, còn phải so sánh watermark, timer, key và kết quả cập nhật muộn.

### 13.2. Kiểm thử lỗi theo chuỗi thời gian

Kịch bản hữu ích:

1. Nhận và kiểm tra lô `B1`.
2. Ghi staging và snapshot cục bộ nhưng chưa commit đích.
3. Giả lập crash trước công bố.
4. Khởi động lại từ checkpoint được xác nhận gần nhất.
5. Phát lại bản ghi cần thiết và kiểm tra dedup/idempotency.
6. Đối soát bản ghi đã commit, bản ghi bị cách ly, tổng tiền và số case lỗi.
7. Xác nhận tệp staging mồ côi được xử lý sau khi run hết lease.

Lặp lại điểm crash ở **trước/giữa/sau** commit sink và checkpoint. Không giả định thứ tự một lần ghi file trong demo thay cho giao thức transaction có thật.

## 14. Quan sát, audit và cảnh báo mà không rò rỉ dữ liệu

Cần phát hiện tình trạng bất thường mà vẫn không để log hoặc dashboard thành bản sao dữ liệu nhạy cảm.

### 14.1. Ghi log sự kiện thay vì dump payload

Một log hợp lý có thể chứa:

```text
event=CHECKPOINT_PUBLISHED
jobId=data-processing-01
generation=42
formatVersion=2
sizeBytes=184320
durationMs=87
result=SUCCESS
```

Với bản ghi lỗi:

```text
event=QUARANTINE_CASE_CREATED
stage=normalize-amount
reasonCode=INVALID_AMOUNT
contractVersion=order-v2
caseRef=internal-case-reference
result=SUCCESS
```

Các giá trị minh họa có thể vẫn phải chịu chính sách kiểm soát truy cập. Nếu `caseRef` hoặc `jobId` liên kết tới khách hàng, không công khai chúng trong metric có nhiều người truy cập. Tránh log `record.toString()`, full stack trace chứa URL token hoặc payload ngoại lệ do thư viện đưa vào message.

### 14.2. Metric hữu ích

| Chỉ số | Mục đích |
| --- | --- |
| `temporary_files_current`, `temporary_bytes_current` | Phát hiện spill/tệp mồ côi tăng. |
| `checkpoint_write_failures_total` | Phát hiện lỗi ghi/quyền/storage. |
| `checkpoint_duration_seconds` | Theo dõi thời gian snapshot có nguy cơ gây backpressure. |
| `checkpoint_age_seconds`, `checkpoint_generation` | Cảnh báo checkpoint bị kẹt. |
| `checkpoint_restore_failures_total` | Giám sát khả năng phục hồi. |
| `quarantine_cases_open`, `quarantine_bytes_current` | Quản lý quota và backlog điều tra. |
| `quarantine_age_seconds` | Phát hiện vụ việc tồn quá hạn. |
| `quarantine_read_denied_total`, `quarantine_access_audit_total` | Theo dõi quyền truy cập nhạy cảm. |
| `storage_quota_usage_ratio`, `cleanup_errors_total` | Cảnh báo trước khi đầy đĩa/dọn dẹp thất bại. |

Nhãn metric nên là `stage`, `outcome`, `reasonCode`, `contractVersion` hoặc namespace ít giá trị. **Không đưa `eventId`, số tài khoản, địa chỉ email hay raw payload thành metric label** vì cardinality và nguy cơ lộ thông tin.

### 14.3. Audit sự kiện truy cập

Audit record cần chỉ rõ principal, hành động, tài nguyên logic, thời điểm, kết quả, lý do hoặc request ID theo chính sách. Audit log phải được bảo vệ chống sửa/xóa trái phép và có retention riêng; log quá đầy đủ với raw payload có thể tự biến thành kho dữ liệu nhạy cảm.

## 15. Kịch bản vận hành: tệp tạm bị bỏ lại sau một lần crash

Giả sử job batch chuẩn hóa 200.000 dòng, ghi 12 file staging và crash trước khi công bố manifest. Khi khởi động lại, còn các file `pending-*` trong thư mục của run cũ.

Phương án vận hành:

1. Kiểm tra run/lease đã thật sự kết thúc; đối chiếu hệ thống điều phối và checkpoint generation.
2. Xác định manifest/commit marker có được công bố hay chưa. Không suy diễn từ việc tồn tại 12 file.
3. Nếu chưa công bố và không còn phục hồi dựa vào staging này, đánh dấu chúng là tệp mồ côi.
4. Dọn tệp trong **namespace riêng đã xác minh** theo chính sách; ghi số byte, số tệp và actor thực hiện.
5. Nếu một số file đã được consumer nhìn thấy, kiểm tra lại giao thức công bố để tránh đọc dữ liệu một phần.
6. Phát lại từ checkpoint hợp lệ và đối soát accepted/rejected/filtered cùng tổng.

Nếu chỉ xóa toàn bộ thư mục `temp/` ngay khi có exception, có thể xóa nhầm dữ liệu của job khác hoặc trạng thái phục hồi đang cần thiết.

## 16. Kịch bản vận hành: checkpoint bị sửa hoặc mất khóa giải mã

Pipeline streaming có dedup state, window aggregate và checkpoint mỗi khoảng thời gian. Khi restore, file checkpoint xuất hiện với generation hợp lệ nhưng tag AEAD không xác thực được.

Các bước cần thực hiện:

1. **Không cố xử lý dữ liệu như thể checkpoint hợp lệ**; phân loại lỗi toàn vẹn hoặc lỗi key.
2. Kiểm tra metadata về format version, key ID, generation, nguồn, dung lượng và thông báo xác thực.
3. Phân biệt tệp hỏng với key chưa có quyền truy cập, khóa đã bị thu hồi hoặc dùng sai AAD.
4. Giới hạn truy cập và giữ bằng chứng audit theo chính sách sự cố; không log plaintext hay key.
5. Chọn snapshot cũ **được phép phục hồi** theo generation catalog hoặc khởi tạo lại state từ nguồn nếu hợp đồng cho phép; tính đến khả năng phát lại.
6. Kiểm tra sink idempotency và tính đúng của offset, window, tổng và số bản ghi trước khi mở lại lưu lượng bình thường.
7. Khắc phục nguyên nhân: storage corruption, quyền KMS, key rotation, version migration hay truy cập trái phép.

Không tự bỏ qua tag xác thực hoặc “chữa” checkpoint bằng cách gán offset mới nhất từ broker rồi bỏ state. Hành động đó có thể tạo ra kết quả sai nhưng khó phát hiện.

## 17. Kịch bản vận hành: quarantine tăng đột biến

Sau khi thay contract parser, tỷ lệ bản ghi bị cách ly tăng từ 0,2% lên 40%; lưu lượng gốc không đổi. Nếu lưu toàn bộ raw ở dạng không giới hạn, vùng cách ly có thể đầy và dừng pipeline.

Phân tích đúng cần:

- Kiểm tra mã lỗi theo version, stage, schema và nguồn; xem thay đổi contract có tương thích không.
- Giới hạn tốc độ/quota, điều tiết nguồn và cảnh báo theo SLO, thay vì tự bỏ lỗi.
- Tách log/metric ngắn với payload raw mã hóa; áp dụng retention và audit.
- Xác nhận mỗi logical record không tạo vô hạn case do retry.
- Khi sửa parser, xác định case nào có thể tái xử lý từ nguồn, case nào bắt buộc giữ raw.
- Đối soát kết quả công bố trước/sau, không hợp thức hóa bản ghi sai chỉ để giảm tỷ lệ cách ly.

Trong pipeline có lỗi nhiều bất thường, phản ứng an toàn đôi khi là tạm dừng admission và giữ lại dữ liệu nguồn chưa ACK. Quyết định cần bám vào hợp đồng xử lý, retention của nguồn và SLA.

## 18. Những sai lầm thường gặp

1. **Chỉ mã hóa bảng đích:** staging/spill/checkpoint vẫn chứa dữ liệu thô.
2. **Dùng thư mục hệ thống chung cho mọi job:** namespace và quyền truy cập không được tách.
3. **Dùng tên tệp khó đoán thay cho ACL:** bên có quyền đọc thư mục vẫn có thể duyệt file.
4. **Dùng `tempFile.deleteOnExit()` làm cleanup duy nhất:** tiến trình bị kill/crash không bảo đảm hook chạy; tệp có thể sống rất lâu.
5. **Xóa ngay mọi tệp khi bắt exception:** có thể xóa dữ liệu cần retry hoặc checkpoint hợp lệ.
6. **Xem `ATOMIC_MOVE` là exactly-once:** rename cục bộ không giao dịch với broker, DB hoặc sink khác.
7. **Chỉ lưu offset, bỏ state/window/dedup:** restore có thể lệch với dữ liệu công bố.
8. **Không bảo vệ chống checkpoint rollback:** file cũ hợp lệ có thể được chọn sai hoặc bị kẻ khác cố ý phát lại.
9. **Để toàn bộ raw payload trong log/debug:** log aggregation thường có quyền truy cập và retention khác.
10. **Xem quarantine như một vùng tin cậy:** nội dung bị từ chối chưa chắc an toàn để hiển thị/mở.
11. **Dùng checksum công khai để xác thực dữ liệu trước kẻ tấn công:** checksum có thể được tính lại nếu kẻ đó sửa được file.
12. **Hardcode khóa AES hoặc dùng một nonce lặp lại:** làm hỏng mô hình bảo mật của ciphertext.
13. **Bỏ qua ACL của Windows/object store:** POSIX `0600` không tự áp dụng cho mọi backend.
14. **Dọn checkpoint theo tuổi file đơn thuần:** thế hệ cũ có thể vẫn là mốc phục hồi duy nhất.
15. **Đo số case quarantine theo số lần retry:** hệ thống có vẻ có nhiều dữ liệu sai hơn thực tế.
16. **Không kiểm tra quota:** dữ liệu tạm và quarantine không giới hạn có thể làm cạn tài nguyên và ảnh hưởng ứng dụng khác.
17. **Không kiểm thử quyền truy cập âm tính:** service vẫn chạy nên tưởng cấu hình đúng, nhưng một principal không được phép lại đọc được raw.
18. **Không tính bản sao trong snapshot/backup:** xóa tệp nguồn chưa chắc đã xóa toàn bộ dữ liệu.

## 19. Bài tập thực hành

### Bài tập 1: Phân loại ba vùng lưu

Với pipeline đọc đơn hàng, join danh mục khách hàng và tổng hợp doanh thu, liệt kê dữ liệu có thể xuất hiện ở staging, checkpoint và quarantine. Gán mức độ nhạy cho từng trường; thiết kế ACL/IAM tối thiểu và thời hạn lưu theo mục đích. Giải thích vì sao kết quả tổng hợp cuối không đại diện mức nhạy của dữ liệu ở checkpoint.

### Bài tập 2: Kiểm tra quyền tệp

Trên môi trường POSIX dành riêng cho bài thực hành, chuẩn bị một thư mục cha thuộc service user với mode `0700`. Chạy `SecureIntermediateFilesDemo` và dùng công cụ hệ điều hành để xác minh quyền thư mục/tệp. Thử đổi quyền thư mục cha thành `0755`; chương trình phải từ chối. Mô tả cách triển khai tương ứng bằng Windows DACL nếu môi trường sử dụng Windows.

### Bài tập 3: Giả lập crash khi ghi checkpoint

Mở rộng ví dụ để giả lập lỗi khi ghi nửa nội dung, trước bước move, và sau bước move. Dùng các tệp thế hệ khác nhau; xác minh consumer chỉ thấy checkpoint đã công bố, không đọc `.pending-*`. Thảo luận điều kiện nào còn cần để bảo đảm dữ liệu bền vững sau mất điện.

### Bài tập 4: Tách metadata và payload cách ly

Tạo dữ liệu lỗi chứa các trường cá nhân giả, ký tự điều khiển và chuỗi bắt đầu bằng `=`. Xây metadata với mã lỗi và tham chiếu raw; chứng minh log và metric không chứa raw payload. Thiết kế quyền xem payload chỉ cho vai trò điều tra, và quy tắc escape khi xuất CSV hoặc hiển thị HTML.

### Bài tập 5: Phục hồi nhiều partition

Mô phỏng hai partition, state dedup và offset theo generation. Tạo một snapshot bất nhất, một snapshot bị thay đổi, và một snapshot cũ hợp lệ. Xác định cách phát hiện, cách chọn generation và những kiểm tra phải thực hiện trước khi replay. Nêu vì sao tính toàn vẹn file không tự ngăn rollback.

### Bài tập 6: Quota và retention

Giả sử mỗi ngày nhận 5 triệu bản ghi, 2% bị cách ly, payload raw trung bình 2 KiB. Ước lượng dung lượng quarantine trong 7 ngày, cộng overhead metadata/replica theo giả định rõ ràng. Thiết kế cảnh báo 70%, 85%, 95% dung lượng và phản ứng khi vượt ngưỡng mà không vứt dữ liệu bắt buộc giữ. Xác định chính sách xóa tệp mồ côi và checkpoint thế hệ cũ.

### Bài tập 7: Tối ưu mà vẫn giữ bảo mật

Một pipeline dùng `List<RawOrder>` và `groupingBy` gây tăng heap, bạn chuyển sang chia chunk và spill ra disk. So sánh số file tạm, quyền truy cập, dung lượng, tần suất cleanup và khả năng lộ dữ liệu của hai cách. Kiểm thử tổng và dedup qua ranh giới chunk, đồng thời chứng minh tệp spill có quyền phù hợp.

## 20. Checklist trước khi triển khai

- [ ] Lập danh mục dữ liệu có thể xuất hiện trong tệp tạm, snapshot, quarantine, log và backup.
- [ ] Có owner, phân loại nhạy cảm, thời hạn lưu và cơ chế dọn rõ cho từng vùng.
- [ ] Tách namespace theo ứng dụng, môi trường, tenant, job/run và partition khi cần.
- [ ] Identity của worker có đúng quyền tối thiểu; principal không được phép bị từ chối truy cập.
- [ ] Quyền tệp/thư mục, POSIX mode hoặc Windows ACL/IAM được xác minh tại nơi chạy thật.
- [ ] Không tạo tên path từ payload/ID chưa kiểm tra; tránh symlink/TOCTOU trong vùng có tác nhân không tin cậy.
- [ ] Dữ liệu nhạy cảm được mã hóa khi lưu/truyền; khóa và nonce được quản lý đúng, không nằm trong log.
- [ ] Có kiểm tra tính toàn vẹn/xác thực của checkpoint và ràng buộc phiên bản/generation.
- [ ] Ghi staging → flush/force theo yêu cầu → công bố atomic/manifest, không cho consumer đọc bản ghi đang viết.
- [ ] Bảo đảm của sink, checkpoint và replay được nêu rõ; không tuyên bố exactly-once chỉ từ atomic rename.
- [ ] Quarantine tách metadata với raw payload; người điều tra xem payload qua quyền hẹp và giao diện escape an toàn.
- [ ] Retention xét cả backup, snapshot, object version, legal hold và nhu cầu phục hồi.
- [ ] Dọn tệp mồ côi có xác minh owner/lease và không xóa checkpoint hiện hành.
- [ ] Có quota, backpressure, cảnh báo dung lượng/quarantine/checkpoint và xử lý full disk.
- [ ] Log, trace, metric tránh thông tin định danh nhạy cảm; truy cập quarantine/checkpoint có audit.
- [ ] Có test mất điện/crash, ghi dở, sai quyền, sai key, sai generation, retry và reprocess.
- [ ] Sau phục hồi, đối soát số lượng, tổng theo nhóm, watermark, state dedup và số output đã commit.
- [ ] Quy trình xử lý sự cố và xoay khóa có owner, đường khôi phục và kiểm chứng kết quả.

## Kết luận

**Bảo vệ tệp tạm, checkpoint và dữ liệu đã cách ly** là bảo vệ các bản sao và trạng thái mà pipeline dữ liệu tạo ra trong quá trình vận hành. Với **DATA_PROCESSING**, việc chuẩn hóa, lọc, biến đổi, join và tổng hợp có thể làm dữ liệu đầu ra trông vô hại, nhưng staging, spill, checkpoint và quarantine vẫn chứa nội dung thô hoặc các khóa có thể liên kết ngược về nguồn. Cần kết hợp **quyền truy cập tối thiểu, thư mục/namespace riêng, mã hóa và quản lý khóa, ghi và phục hồi nhất quán, vòng đời lưu trữ, đối soát và audit**. Khi mở rộng từ Java Collections/Stream API sang batch, streaming và hệ thống phân tán, các kiểm soát này phải theo dữ liệu qua mọi ranh giới lưu trữ và commit.
