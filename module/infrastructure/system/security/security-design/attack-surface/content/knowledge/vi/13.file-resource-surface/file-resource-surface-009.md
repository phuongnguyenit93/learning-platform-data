# Static file server

Static file server phục vụ các tài nguyên đã được tạo sẵn như HTML, CSS, JavaScript, ảnh, font, tài liệu, tệp tải xuống và các artifact tĩnh khác. Thành phần này thường nằm ở web server, reverse proxy, object storage hoặc CDN. Vì được thiết kế để trả nội dung trực tiếp và nhanh, static file server đôi khi được cấu hình đơn giản hơn ứng dụng nghiệp vụ. Tuy nhiên, một đường dẫn sai, thư mục gốc quá rộng, quyền truy cập công khai hoặc cache policy không phù hợp có thể làm lộ tệp cấu hình, dữ liệu riêng tư, bản sao lưu hoặc nội dung chưa được phát hành.

**Static file server** là thành phần ánh xạ một URL hoặc object request tới tệp tĩnh và trả nội dung cho client mà không cần chạy logic nghiệp vụ cho từng nội dung. Bề mặt tấn công của nó gồm URL routing, document root, alias/mount, quyền filesystem hoặc object storage, MIME type, cache, CDN, HTTP method, range request, directory listing, symlink, TLS và quy trình triển khai nội dung.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê static file server giúp xác định tệp nào được công khai, tệp nào cần xác thực, đường dẫn nào được ánh xạ tới storage nào, ai có thể thay đổi nội dung, cache giữ bản sao bao lâu và những thành phần nào có thể truy cập origin. Mục tiêu là chỉ phục vụ đúng tài nguyên được phép, giới hạn quyền đọc/ghi, tránh lộ dữ liệu ngoài dự kiến và theo dõi thay đổi của nội dung tĩnh.

## 1. Static file server nằm ở đâu trong kiến trúc?

Static content có thể được phục vụ theo nhiều cách:

- Web server như Nginx, Apache hoặc web server tích hợp trong ứng dụng.
- Reverse proxy phục vụ file trực tiếp từ filesystem.
- Object storage với bucket/container và object key.
- CDN lấy nội dung từ origin và cache tại edge.
- Static site hosting cho website hoặc tài liệu.
- Application server cung cấp endpoint download cho tệp cần kiểm tra quyền.
- Artifact repository hoặc package registry phục vụ package, image và file phát hành.

Mỗi mô hình có ranh giới tin cậy khác nhau. Với filesystem, cần kiểm soát document root, đường dẫn và quyền hệ điều hành. Với object storage, cần kiểm soát bucket policy, object ACL, key và signed URL. Với CDN, cần kiểm soát cache key, origin access, purge và cách xử lý nội dung riêng tư.

### Phân biệt static serving và file download nghiệp vụ

| Đặc điểm | Static file serving | File download nghiệp vụ |
|---|---|---|
| Nội dung | Tài nguyên công khai hoặc cùng policy cho một nhóm rộng | Tệp gắn với user, tenant, hồ sơ hoặc giao dịch |
| Xử lý | Ánh xạ URL tới file/object | Kiểm tra danh tính, quyền và trạng thái object |
| Cache | Có thể cache dài hạn nếu versioned/public | Thường cần cache riêng tư hoặc không lưu |
| Ví dụ | CSS, JS, logo, ảnh public, font | Hóa đơn, hợp đồng, hồ sơ cá nhân, export |
| Rủi ro chính | Lộ file ngoài document root, cache sai, nội dung chủ động | IDOR, tenant leakage, link bị chia sẻ |

Không nên đưa tệp riêng tư vào document root chỉ vì muốn tải nhanh. Tệp gắn với quyền truy cập cần được phục vụ qua cơ chế kiểm tra quyền hoặc signed URL có scope và thời hạn phù hợp.

## 2. Lập bản đồ đường dẫn URL tới tài nguyên

Static file server nhận một request và ánh xạ path hoặc object key tới nội dung. Việc ánh xạ có thể phụ thuộc hostname, prefix, rewrite rule, alias, document root, symlink hoặc cấu hình bucket.

Ví dụ luồng khái niệm:

~~~~mermaid
flowchart LR
    C["Browser / client"] --> E["CDN / edge"]
    E --> P["Reverse proxy / web server"]
    P --> R["URL routing và path mapping"]
    R --> F["Document root / object storage"]
    F --> P
    P --> E
    E --> C
    A["Admin / deployment pipeline"] --> F
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class C external
    class E,P,R,F,A internal
~~~~

Khi kiểm kê, ghi nhận:

- Hostname và URL prefix được phục vụ.
- Document root, filesystem mount hoặc bucket/container.
- Rewrite, alias, location mapping và default index.
- Các thư mục được phép truy cập và các thư mục bị chặn.
- Symlink hoặc mount point có thể dẫn ra ngoài root.
- Nguồn triển khai nội dung và danh tính có quyền ghi.
- CDN, proxy và cache layer đứng trước origin.
- Tài nguyên công khai, tài nguyên riêng tư và nội dung chỉ dành cho quản trị.

Một URL có vẻ nằm dưới /assets/ không chứng minh rằng tệp vật lý cũng nằm trong thư mục an toàn. Cần xác minh mapping thực tế ở web server, container, filesystem và storage.

## 3. Document root và nguyên tắc giới hạn thư mục

Document root là thư mục gốc mà web server được cấu hình để phục vụ. Nếu root trỏ tới thư mục quá rộng, server có thể vô tình phục vụ mã nguồn, file cấu hình, log, backup hoặc dữ liệu runtime.

### Thiết kế document root

- Chỉ đặt nội dung thực sự cần public trong document root.
- Tách thư mục public assets khỏi source code, secrets, cấu hình và dữ liệu ứng dụng.
- Không đặt .env, file cấu hình, log, dump database, backup hoặc file tạm trong vùng public.
- Dùng tài khoản hệ điều hành riêng cho web server với quyền đọc tối thiểu.
- Tách quyền deploy/write khỏi quyền runtime/read.
- Không cho web server ghi vào document root nếu chỉ cần phục vụ file.
- Giới hạn mount và volume trong container theo nhu cầu.
- Cấu hình deny rule cho dotfiles và file metadata không dành cho client.

### Ví dụ cấu trúc thư mục

~~~~text
/srv/site/
  public/
    index.html
    assets/
      app.4f2a1.js
      site.8b31.css
      logo.svg
  private/
    uploads/
  config/
  logs/
  backups/
~~~~

Trong ví dụ, chỉ public/ được dùng làm document root. Các thư mục private/, config/, logs/ và backups/ nằm ngoài phạm vi phục vụ tĩnh. Đường dẫn thật cần tuân theo kiến trúc triển khai và quyền hệ điều hành của tổ chức.

## 4. Path traversal và chuẩn hóa đường dẫn

Path traversal xảy ra khi dữ liệu đường dẫn được xử lý không an toàn và cho phép truy cập tệp ngoài phạm vi dự kiến. Với static file server, rủi ro có thể đến từ URL path, rewrite rule, alias, tên file hoặc logic ghép đường dẫn.

Các nguyên nhân thường gặp:

- Ghép URL path trực tiếp vào filesystem path.
- Kiểm tra chuỗi trước khi giải mã percent-encoding.
- Chuẩn hóa khác nhau giữa CDN, proxy và backend.
- Xử lý dấu phân cách slash và backslash không nhất quán.
- Cho phép đường dẫn tuyệt đối hoặc thành phần parent-directory.
- Kiểm tra prefix bằng so sánh chuỗi đơn giản.
- Không xử lý Unicode normalization và ký tự tương đương.
- Dùng symlink hoặc mount point trỏ ra ngoài document root.

### Quy tắc phòng ngừa

- Ưu tiên ánh xạ URL tới ID hoặc key đã được server quản lý thay vì ghép trực tiếp path do client gửi.
- Chuẩn hóa và giải mã theo một quy trình xác định trước khi kiểm tra quyền.
- Dùng API path của nền tảng, không tự xử lý chuỗi đường dẫn bằng phép nối tùy ý.
- Sau khi resolve canonical path, xác minh kết quả vẫn nằm trong root cho phép.
- Kiểm tra ranh giới thư mục theo thành phần path, tránh so sánh prefix chuỗi đơn giản.
- Từ chối path tuyệt đối, segment không hợp lệ và ký tự điều khiển theo policy.
- Xác định rõ cách xử lý symbolic link và junction.
- Đảm bảo proxy và origin dùng cùng quy tắc canonicalization.

Không nên chỉ xóa chuỗi parent-directory khỏi đường dẫn. Cách lọc từng chuỗi có thể bỏ sót dạng mã hóa hoặc biến thể separator, đồng thời làm thay đổi một tên hợp lệ. Hãy dùng API resolve path an toàn và kiểm tra kết quả cuối cùng.

## 5. Symlink, junction và mount point

Một file nằm dưới document root có thể là symbolic link tới vị trí khác. Nếu server theo symlink mà không có policy phù hợp, nội dung bên ngoài root có thể bị phục vụ.

Các điểm cần rà soát:

- Symlink trong thư mục public hoặc thư mục upload.
- Junction hoặc reparse point trên Windows.
- Bind mount hoặc volume mount trong container.
- Shared folder được gắn vào web root.
- Quy trình deploy tạo symlink current tới release directory.
- Nội dung mà pipeline hoặc user có thể thay đổi link.

Biện pháp:

- Không cho người dùng upload tạo symlink hoặc entry đặc biệt nếu không cần.
- Kiểm tra target sau khi resolve và xác minh target nằm trong vùng được phép.
- Dùng tùy chọn web server hạn chế symlink khi phù hợp.
- Không cho runtime user thay đổi link hoặc thư mục cha.
- Rà soát mount và volume để tránh gắn secrets hoặc host filesystem vào vùng public.
- Khi dùng release symlink, bảo đảm mọi release target chỉ chứa nội dung đã được duyệt.

## 6. Directory listing và default index

Directory listing có thể cho phép client xem danh sách tệp trong một thư mục khi không có index file. Điều này có thể tiết lộ tên tài liệu, phiên bản, backup, artifact hoặc cấu trúc nội bộ.

Kiểm soát:

- Tắt autoindex/directory browsing nếu không có nhu cầu rõ ràng.
- Đặt index file cho các thư mục public cần truy cập.
- Không coi việc ẩn link trên giao diện là kiểm soát truy cập.
- Không đặt file riêng tư trong thư mục public dù directory listing đã tắt.
- Xác minh hành vi khi request tới thư mục không có index.
- Kiểm tra cả origin, CDN và static hosting provider vì mỗi lớp có thể có default khác nhau.

Directory listing bị tắt không làm cho file trong thư mục trở nên bí mật. Nếu biết hoặc đoán được URL, client vẫn có thể truy cập trực tiếp trừ khi có authorization.

## 7. Dotfiles, file backup và nội dung ngoài dự kiến

Các file bắt đầu bằng dấu chấm hoặc có hậu tố backup thường chứa thông tin không dành cho public. Ví dụ có thể là file cấu hình, bản sao cũ, file editor, log hoặc metadata quản lý mã nguồn.

Nhóm cần rà soát:

- Dotfiles như .env, .git, .svn và file cấu hình công cụ.
- Backup hoặc bản cũ như .bak, .old, .orig, .save.
- File tạm, swap, dump, archive và log.
- Source map hoặc debug artifact chứa source code và đường dẫn nội bộ.
- File cấu hình build/deploy và manifest có thể tiết lộ thông tin hạ tầng.
- File test, fixture, sample data hoặc tài liệu nội bộ.

Biện pháp:

- Chỉ publish danh sách artifact được duyệt thay vì copy toàn bộ workspace.
- Dùng build output riêng và allowlist nội dung được phát hành.
- Chặn truy cập dotfiles và file nhạy cảm ở web server/CDN.
- Kiểm tra artifact trước release để phát hiện backup, secret và file debug.
- Không dựa riêng vào pattern tên file vì file nhạy cảm có thể có tên bình thường.
- Có bước rà soát nội dung và metadata trong pipeline phát hành.

Source map có thể hữu ích cho debug, nhưng cần quyết định rõ có công khai hay không. Nếu công khai, xác minh chúng không chứa secret, dữ liệu nội bộ hoặc source không dự định phát hành.

## 8. MIME type, content sniffing và trình duyệt

Static server thường trả Content-Type để trình duyệt biết nội dung là HTML, JavaScript, CSS, ảnh, PDF hay loại khác. Nếu MIME type sai hoặc client có thể kiểm soát, trình duyệt có thể diễn giải nội dung theo cách không dự kiến.

### Kiểm soát

- Gán Content-Type theo loại nội dung đã xác định trong build manifest hoặc metadata đáng tin cậy.
- Không phản chiếu Content-Type do client cung cấp cho file upload.
- Dùng X-Content-Type-Options: nosniff cho các phản hồi phù hợp.
- Phục vụ nội dung chủ động do người dùng upload từ origin tách biệt khi cần.
- Dùng Content-Disposition: attachment cho loại tệp không nên render inline.
- Cấu hình CSP cho website và trang preview theo nhu cầu.
- Không render HTML/SVG không tin cậy trong origin có cookie phiên nhạy cảm nếu chưa có cách ly phù hợp.

nosniff là một kiểm soát hữu ích nhưng không thay thế xác minh nội dung và authorization. Một file HTML được phục vụ với MIME đúng vẫn có thể thực thi script trong origin của nó. Origin và cookie scope cần được thiết kế để giới hạn tác động.

## 9. Static content và rủi ro XSS

Static file server có thể phục vụ HTML, JavaScript, SVG hoặc tài liệu chứa nội dung chủ động. Nếu attacker có thể đưa nội dung vào vùng public hoặc thay thế artifact, trình duyệt có thể chạy nội dung đó dưới origin đáng tin.

Các tình huống:

- Upload HTML hoặc SVG được phục vụ inline từ cùng origin ứng dụng.
- Tệp JavaScript bị thay thế trong bucket hoặc CDN.
- Build artifact bị sửa trước khi deploy.
- Một thư mục public cho phép user ghi nội dung.
- Preview tài liệu dùng origin có session cookie.
- Static site chứa dữ liệu do người dùng nhập nhưng không được encode khi build.

Biện pháp:

- Tách nội dung do người dùng kiểm soát khỏi origin ứng dụng chính.
- Không cho user hoặc worker không tin cậy ghi vào thư mục chứa script của ứng dụng.
- Dùng CSP phù hợp và hạn chế inline script.
- Dùng content hashing hoặc immutable asset versioning cho static bundle.
- Bảo vệ pipeline, artifact registry và deployment credentials.
- Cấu hình cookie với prefix và phạm vi hẹp khi phù hợp để giảm việc cookie bị gửi tới subdomain không tin cậy.
- Kiểm soát CORS và không cho phép origin không tin cậy đọc nội dung riêng tư.

## 10. Cache, CDN và cache poisoning

CDN giúp giảm độ trễ và tải origin bằng cách cache nội dung tại edge. Tuy nhiên, nếu cache key, header hoặc quyền origin không được cấu hình đúng, nội dung có thể bị phục vụ sai người dùng hoặc tồn tại sau khi quyền đã thay đổi.

### Nội dung public và immutable

Tài nguyên công khai có version trong tên file hoặc hash nội dung có thể cache lâu:

~~~~http
Cache-Control: public, max-age=31536000, immutable
~~~~

Chỉ áp dụng kiểu policy dài hạn khi URL thay đổi theo nội dung hoặc phiên bản và không chứa dữ liệu riêng tư. Nếu nội dung thay đổi mà URL không đổi, cache có thể tiếp tục phục vụ bản cũ.

### Nội dung nhạy cảm

Tệp cá nhân hoặc dữ liệu theo tenant cần cache policy chặt. Có thể dùng private hoặc no-store theo yêu cầu, đồng thời kiểm tra CDN không cache response vượt qua authorization.

### Cache key và header

- Xác định Host, path, query và header nào ảnh hưởng nội dung.
- Tránh cache theo header do client kiểm soát nếu không cần.
- Cấu hình Vary khi response thực sự khác theo request header.
- Không bỏ qua query parameter có ý nghĩa bảo mật hoặc phiên bản.
- Không cache response lỗi authorization như thể là nội dung public.
- Kiểm tra cache key giữa CDN và origin có cùng cách chuẩn hóa URL không.
- Có quy trình purge/invalidation khi nội dung bị thu hồi hoặc thay thế.

Cache poisoning không chỉ là một header sai. Cần xác định cache lưu response nào, cache key được tính ra sao và response có thể được phục vụ cho request khác hay không.

## 11. Origin access và bảo vệ CDN

Nếu CDN là lớp public duy nhất, origin không nên cho phép mọi client truy cập trực tiếp và bỏ qua policy ở edge.

Biện pháp:

- Hạn chế origin chỉ nhận kết nối từ CDN hoặc proxy được xác định khi nền tảng hỗ trợ.
- Dùng origin access identity/control hoặc cơ chế xác thực giữa CDN và origin.
- Không công khai bucket/object storage nếu CDN được kỳ vọng là đường truy cập duy nhất.
- Bảo vệ origin hostname và quản trị cấu hình CDN.
- Đồng bộ TLS, host routing và cache policy giữa edge và origin.
- Kiểm tra đường truy cập IPv4/IPv6 và endpoint thay thế.
- Có quy trình thu hồi origin credential và signed URL khi nghi ngờ bị lộ.

Không nên xem IP range của CDN là cơ chế xác thực duy nhất nếu nền tảng hỗ trợ origin authentication mạnh hơn. Danh sách IP có thể thay đổi và cần được cập nhật theo quy trình của nhà cung cấp.

## 12. Public và private object

Object storage có thể phục vụ static content trực tiếp hoặc qua CDN. Quyền truy cập có thể đến từ bucket policy, object ACL, identity policy, signed URL hoặc origin access.

### Public object

Chỉ dùng cho nội dung đã được duyệt công khai. Kiểm tra:

- Bucket/container có public listing không?
- Có prefix nào chứa file không được phát hành không?
- Object mới upload có tự động public không?
- Version cũ hoặc object bị xóa có còn truy cập qua URL khác không?
- CDN có cache nội dung đã thu hồi không?

### Private object

Với tài liệu riêng tư:

- Không bật public access mặc định.
- Kiểm tra danh tính và quyền trước khi cấp link.
- Dùng signed URL có thời hạn và object scope hẹp nếu cần.
- Không ghi URL đầy đủ vào log hoặc ticket.
- Thu hồi quyền và invalidation khi tài liệu bị xóa hoặc thay đổi classification.
- Kiểm tra thumbnail, preview và derivative object có cùng mức bảo vệ.

Object key khó đoán không thay thế authorization. Một link được chia sẻ có thể trở thành bearer credential trong thời hạn hiệu lực.

## 13. HTTP method, range request và giới hạn tài nguyên

Static server thường cần GET và HEAD. Các method khác nên được bật khi có yêu cầu cụ thể và có kiểm soát.

### Method policy

- Chỉ cho phép method cần thiết cho nội dung được phục vụ.
- Không bật PUT, POST hoặc DELETE trên static root nếu không có chức năng upload/quản trị riêng.
- Từ chối method không hỗ trợ bằng response nhất quán.
- Xác minh proxy và origin không áp dụng method policy khác nhau.
- Không để WebDAV hoặc tính năng quản lý file mở ngoài phạm vi.

### Range request

Range request cho phép client tải một phần nội dung, hữu ích với media và file lớn. Cần xem xét:

- Số lượng range được phép trong một request.
- Tổng byte được trả và kích thước mỗi phần.
- Hành vi với range chồng lấn hoặc không hợp lệ.
- CPU và memory khi tạo multipart response.
- Cache behavior cho response 206.
- Rate limit và concurrency đối với file lớn.

Không nhất thiết phải tắt Range cho mọi server. Hãy giới hạn và kiểm thử theo loại nội dung, năng lực origin và yêu cầu client.

### Compression

Nén nội dung có thể giảm băng thông nhưng cần cấu hình theo loại file. Tránh nén lại nội dung đã nén như JPEG hoặc ZIP nếu không có lợi. Với response chứa dữ liệu bí mật và dữ liệu do attacker kiểm soát, đánh giá nguy cơ side-channel liên quan compression theo ngữ cảnh ứng dụng.

## 14. TLS, security header và thông tin server

Static file server vẫn cần bảo vệ kênh truyền và response header.

Các kiểm soát:

- Chỉ phục vụ nội dung nhạy cảm qua HTTPS.
- Dùng TLS configuration và certificate lifecycle được quản lý.
- Chuyển hướng HTTP sang HTTPS theo policy, tránh tạo redirect từ Host không tin cậy.
- Cấu hình HSTS khi phù hợp với toàn bộ domain/subdomain scope.
- Dùng X-Content-Type-Options: nosniff cho response thích hợp.
- Dùng CSP, Referrer-Policy và Permissions-Policy theo chức năng website.
- Tránh tiết lộ version server hoặc framework không cần thiết.
- Cấu hình error page không để lộ filesystem path hoặc cấu hình nội bộ.

Security header cần được đặt nhất quán ở lớp có thẩm quyền. Nếu CDN và origin cùng ghi một header, xác định rõ lớp nào chịu trách nhiệm và tránh giá trị xung đột.

## 15. Quyền filesystem và quy trình deploy

Static server chỉ cần đọc file để phục vụ. Nếu process runtime có quyền ghi, một lỗ hổng khác trong web server hoặc ứng dụng có thể biến thành khả năng thay đổi nội dung public.

Nguyên tắc:

- Runtime user chỉ có quyền đọc vùng static cần thiết.
- Deployment identity có quyền ghi đúng release directory hoặc bucket prefix.
- Không dùng chung credential deploy và credential phục vụ nội dung.
- Không cho web process sửa executable/script asset.
- Dùng release artifact bất biến hoặc versioned deployment khi phù hợp.
- Kiểm tra owner/group/mode và ACL sau deploy.
- Không để upload user ghi vào asset directory.
- Tách build workspace khỏi document root.
- Ghi audit cho thay đổi file và policy.

### Release directory bất biến

Một mô hình phổ biến là build artifact trong pipeline, kiểm tra nội dung rồi triển khai vào thư mục release riêng. Web server chỉ đọc release đã được phê duyệt. Chuyển phiên bản có thể thông qua symlink hoặc cấu hình routing, nhưng target phải nằm trong tập release hợp lệ và không thể bị user không tin cậy thay đổi.

## 16. Dotfiles, artifact và secret scanning trước phát hành

Pipeline phát hành nên kiểm tra nội dung sẽ được phục vụ công khai, không chỉ kiểm tra mã nguồn.

Danh sách kiểm tra có thể gồm:

- Không có .env, private key, token, credential hoặc file cấu hình nội bộ.
- Không có backup, log, database dump, file tạm hoặc source control metadata.
- Không có test fixture chứa dữ liệu thật.
- Không có source map hoặc debug artifact ngoài policy.
- Không có thư mục private hoặc upload bị copy vào public root.
- Không có symlink ngoài release root.
- Không có file executable hoặc script không được duyệt.
- Không có metadata nhạy cảm trong ảnh, PDF hoặc tài liệu public.
- Manifest phát hành chỉ chứa file đã được duyệt.

Secret scanning có thể phát hiện một số credential nhưng không thay thế review artifact. Một file chứa dữ liệu nhạy cảm có thể không có chuỗi giống secret và vẫn cần được giữ private.

## 17. Logging, monitoring và phát hiện thay đổi

Static server nên ghi nhận request và thay đổi cấu hình đủ để điều tra, nhưng tránh log dữ liệu nhạy cảm hoặc signed URL.

Các trường log hữu ích:

- Timestamp, request ID và edge/origin identifier.
- Host, method, path đã chuẩn hóa và status code.
- Object/file ID nội bộ nếu có.
- Cache status, age, upstream status và byte count.
- Source identity hoặc access decision nếu endpoint có xác thực.
- User agent và nguồn mạng theo policy.
- TLS/protocol version khi cần cho điều tra.
- Release/version hoặc deployment ID.
- Thay đổi document root, bucket policy, CDN config và file permissions.

Không ghi token, cookie, signed URL đầy đủ hoặc query chứa bí mật. Có thể che query và chỉ giữ những tham số cần thiết cho vận hành.

### Cảnh báo

- Truy cập tăng đột biến vào dotfiles, backup hoặc đường dẫn không tồn tại.
- Nhiều request bị từ chối do path normalization hoặc method policy.
- Thay đổi file trong document root ngoài deployment window.
- Object public mới được tạo hoặc bucket policy bị nới lỏng.
- Origin nhận request trực tiếp ngoài CDN path dự kiến.
- Tỷ lệ 403/404/5xx hoặc byte transfer tăng bất thường.
- Cache phục vụ nội dung đã bị thu hồi.
- File checksum thay đổi ngoài release đã phê duyệt.
- Directory listing được bật ngoài policy.

## 18. Inventory cho static file server

Mỗi static serving surface nên có bản ghi mô tả cả đường dẫn, nguồn nội dung và policy.

| Trường | Nội dung cần ghi |
|---|---|
| Surface ID | Mã định danh |
| Service/host | Ứng dụng, hostname và môi trường |
| URL prefix | Path hoặc route được phục vụ |
| Server/CDN | Web server, proxy, static host hoặc CDN |
| Origin mapping | Document root, mount, bucket và object prefix |
| Content class | Public asset, document, media, package hoặc private file |
| Access policy | Public, authenticated, signed URL hoặc role-based |
| Methods | GET, HEAD và method được cho phép |
| MIME policy | Content-Type, nosniff và disposition |
| Cache policy | Cache-Control, Vary, key, TTL và purge |
| Path controls | Canonicalization, symlink, directory listing và deny rules |
| Runtime permissions | OS user, filesystem ACL và storage IAM |
| Deployment source | Pipeline, artifact registry và deploy identity |
| TLS/security headers | Certificate, HSTS, CSP và response policy |
| Monitoring | Access log, change log, checksum và alert |
| Owner/evidence | Nhóm sở hữu, cấu hình và thời điểm xác minh |

### Nguồn khám phá

- Web server và reverse proxy configuration.
- CDN distribution, origin và cache policy.
- Object storage bucket/container policy.
- Container image, volume mount và runtime user.
- Deployment pipeline và release manifest.
- Filesystem permission, ACL và symlink inventory.
- DNS, certificate và hostname catalog.
- Access log, flow log và storage audit event.

Kết hợp cấu hình khai báo với quan sát runtime. Một route có thể được cấu hình nhưng không hoạt động; một bucket có thể đang public dù catalog ghi private; một file có thể tồn tại trong document root nhưng không nằm trong release manifest.

## 19. Kiểm thử static file server có kiểm soát

Kiểm thử chỉ thực hiện trên hostname, origin, bucket, môi trường và tài khoản đã được phê duyệt. Ưu tiên kiểm tra cấu hình và staging; không thử truy cập tệp riêng tư hoặc tạo tải lớn trên dịch vụ production ngoài phạm vi.

Các bước xác minh:

1. Đối chiếu hostname, URL prefix và document root/origin mapping với inventory.
2. Xác minh chỉ thư mục hoặc object prefix được duyệt mới được phục vụ.
3. Kiểm tra directory listing và default index theo policy.
4. Kiểm tra dotfiles, backup, log và artifact không được phát hành không thể truy cập.
5. Xác minh path normalization nhất quán ở CDN, proxy và origin.
6. Kiểm tra symlink, junction và mount không dẫn ra ngoài root cho phép.
7. Xác minh method policy và Range request limits.
8. Kiểm tra Content-Type, nosniff, Content-Disposition và origin isolation.
9. Xác minh cache key, TTL, Vary và purge cho public/private content.
10. Kiểm tra origin không thể bị truy cập trực tiếp ngoài policy CDN.
11. Đối chiếu quyền runtime chỉ đọc và quyền deploy tách biệt.
12. Kiểm tra log, alert, checksum và quy trình rollback.

### Tiêu chí hoàn tất

- Mỗi host/prefix có owner và content classification.
- Document root chỉ chứa nội dung được duyệt.
- Path mapping và canonicalization được xác minh.
- Directory listing và file nhạy cảm bị chặn theo policy.
- Symlink/mount không mở rộng phạm vi đọc ngoài ý muốn.
- Public/private content có authorization và cache policy phù hợp.
- Runtime chỉ có quyền đọc; deploy có quyền ghi giới hạn.
- CDN và origin có access policy nhất quán.
- Thay đổi nội dung và cấu hình có audit trail.

## 20. Lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Document root trỏ vào toàn bộ project | Lộ config, source, log hoặc backup | Tách thư mục public chuyên biệt |
| Directory listing bật mặc định | Lộ tên và cấu trúc file | Tắt listing và chỉ publish artifact cần thiết |
| Path mapping kiểm tra bằng prefix chuỗi | Có thể resolve ra ngoài root | Canonical path resolution và kiểm tra boundary |
| Theo symlink không giới hạn | Phục vụ file ngoài document root | Kiểm tra target và giới hạn symlink |
| User upload vào asset directory | Nội dung chủ động có thể chạy cùng origin | Tách storage/origin và quyền ghi |
| Public bucket chứa cả tệp riêng tư | Rò rỉ dữ liệu | Tách bucket/prefix và access policy |
| CDN cache response riêng tư | Dữ liệu có thể phục vụ sai người dùng | Cache policy private/no-store và key đúng |
| Origin truy cập trực tiếp được | Bỏ qua CDN policy và logging | Origin access control |
| MIME type lấy từ client | Trình duyệt diễn giải sai nội dung | MIME dựa trên nội dung đáng tin và nosniff |
| Web server runtime có quyền ghi | Lỗi runtime có thể sửa nội dung public | Tách read-only runtime và deploy identity |
| Release chứa file backup hoặc secret | Lộ thông tin nội bộ | Artifact allowlist và secret/content scan |
| Không purge cache khi thu hồi | Nội dung cũ vẫn tồn tại ở edge | Invalidation và kiểm tra cache expiry |

## 21. Ưu tiên giảm rủi ro

Ưu tiên theo độ nhạy cảm của nội dung, khả năng truy cập, quyền ghi, vị trí origin và phạm vi cache.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Document root chứa cấu hình hoặc backup | Lộ secret, source hoặc dữ liệu vận hành | Cao |
| Bucket public có object riêng tư | Rò rỉ dữ liệu hàng loạt | Cao |
| Upload user được phục vụ cùng origin với ứng dụng | Stored XSS hoặc nội dung chủ động | Cao |
| Origin có thể truy cập trực tiếp và bỏ qua CDN | Bỏ qua access policy và giám sát | Cao |
| Runtime web server có quyền ghi asset | Thay đổi nội dung public khi bị xâm nhập | Cao |
| Cache dùng chung cho nội dung theo user | Rò rỉ giữa người dùng/tenant | Cao |
| Directory listing bật ở thư mục chứa artifact | Lộ cấu trúc và file không dự kiến | Trung bình đến cao |
| Cache dài cho asset có version/hash | Có thể phù hợp nếu nội dung public và immutable | Theo dõi |

Không xếp hạng chỉ theo việc file server có public hay không. Một static server công khai có thể được thiết kế an toàn nếu chỉ phục vụ artifact đã duyệt; một endpoint nội bộ có thể rủi ro cao nếu phục vụ dữ liệu nhạy cảm mà thiếu authorization.

## 22. Quản lý vòng đời và thay đổi

Static file server thay đổi khi thêm hostname, chuyển CDN, đổi document root, cập nhật web server, thay bucket policy hoặc triển khai release mới.

| Giai đoạn | Việc cần làm |
|---|---|
| Thiết kế | Phân loại nội dung, xác định host/prefix, origin và access policy |
| Review | Kiểm tra root, path mapping, MIME, cache, symlink và quyền |
| Phát hành | Build artifact allowlist, scan nội dung và deploy bằng identity giới hạn |
| Vận hành | Theo dõi request, cache, thay đổi file và storage policy |
| Thay đổi | Đánh giá route, hostname, header, origin và cache key |
| Thu hồi | Gỡ nội dung, purge cache, thu hồi URL và xác minh bản sao |

Mỗi ngoại lệ như bật directory listing, public object hoặc cho phép method bổ sung cần có owner, lý do, phạm vi và thời hạn. Không để cấu hình debug hoặc origin tạm tồn tại sau khi hoàn tất điều tra.

## 23. Ví dụ áp dụng: static asset và tài liệu public

Một cổng thông tin doanh nghiệp phục vụ JavaScript, CSS, logo và tài liệu hướng dẫn từ CDN. Origin là object storage; ứng dụng cũng lưu hợp đồng và hóa đơn của khách hàng trong cùng tài khoản cloud.

Rà soát ban đầu cho thấy public asset và tài liệu riêng tư dùng chung một bucket với prefix khác nhau. Bucket policy cho phép đọc rộng, CDN cache theo path nhưng một số response thay đổi theo header. Nhóm thiết kế lại:

| Thành phần | Thiết kế | Kiểm soát |
|---|---|---|
| Public asset | Bucket/prefix riêng chỉ chứa release artifact | Public read có giới hạn, versioned key và immutable cache |
| Private document | Storage riêng, không public | Authorization qua API hoặc signed URL ngắn hạn |
| CDN | Chỉ lấy public asset từ origin được phép | Origin access control và cache key rõ |
| Build pipeline | Tạo artifact từ release manifest | Secret scan, file allowlist và approval |
| Web runtime | Không ghi vào asset storage | Read-only access |
| Download API | Cấp quyền theo user/tenant | Object-level authorization và audit |

Nhóm tách document root khỏi source repository, tắt directory listing, loại bỏ file backup và source map ngoài policy. Họ cấu hình Content-Type theo manifest, thêm nosniff và phục vụ nội dung upload từ origin riêng. Với private document, CDN không cache response theo user; signed URL có thời hạn và scope object cụ thể.

Kiểm thử staging xác minh public asset vẫn tải được, tài liệu private không truy cập anonymous, origin không bỏ qua CDN policy, cache không chia sẻ response theo user và runtime không thể sửa release. Khi một asset bị thu hồi, pipeline purge cache và xác minh edge không còn phục vụ bản cũ ngoài thời hạn đã định.

Ví dụ cho thấy phân tách public/private nên được thực hiện ở storage, identity, origin và cache. Chỉ dùng hai URL prefix trong cùng một bucket public không tạo ra ranh giới bảo mật đáng tin cậy.

## 24. Danh sách tự kiểm tra

Trước khi coi static file server đã được quản lý, hãy kiểm tra:

1. Đã kiểm kê hostname, URL prefix, server, CDN và origin chưa?
2. Document root hoặc object prefix chỉ chứa nội dung được duyệt chưa?
3. Tệp riêng tư có được tách khỏi vùng public và kiểm tra quyền không?
4. Path normalization và canonicalization có nhất quán giữa edge và origin không?
5. Symlink, junction và mount point có bị giới hạn trong root cho phép không?
6. Directory listing và default index có đúng policy không?
7. Dotfiles, backup, log, dump, secret và debug artifact có bị loại khỏi release không?
8. MIME type có dựa trên metadata đáng tin cậy và có nosniff phù hợp không?
9. HTML/SVG/upload content có được cách ly origin hoặc phục vụ dưới dạng attachment khi cần không?
10. Cache key, Vary, TTL và purge có phân biệt public/private content không?
11. Origin có bị giới hạn truy cập để không bỏ qua CDN policy không?
12. HTTP method, Range request và compression có giới hạn phù hợp không?
13. Runtime user có quyền read-only và deployment identity có scope ghi hẹp không?
14. TLS, certificate, security header và error page có được quản lý không?
15. Log, alert, checksum và thay đổi file/config có thể truy nguyên không?

Nếu chưa thể trả lời, hãy ghi rõ host, URL prefix, root/origin, loại nội dung, quyền và người chịu trách nhiệm xác minh. Một static file server được quản lý tốt phải chứng minh chỉ nội dung được phép mới có thể được phục vụ, đường dẫn không thoát khỏi vùng đã định, cache không làm lộ dữ liệu và chỉ pipeline được phê duyệt mới có thể thay đổi artifact public.
