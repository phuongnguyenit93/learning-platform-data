# Phát hành cấu hình theo phiên bản và lưu dấu vết thay đổi

Cấu hình Nginx là một phần của hệ thống đang chạy: một thay đổi nhỏ ở **server_name**, **location**, **proxy_pass**, TLS hoặc cache có thể ảnh hưởng tới nhiều website và backend. Nếu chỉnh sửa trực tiếp trên máy chủ mà không lưu lại phiên bản, đội vận hành khó xác định cấu hình nào đã tạo ra lỗi, ai thay đổi, thay đổi được duyệt ra sao và cần quay về bản nào khi phát hành gặp sự cố.

Cách làm có thể kiểm soát là quản lý cấu hình như mã nguồn: lưu trong Git, review diff, đóng gói một bản phát hành bất biến, kiểm tra bằng đúng binary Nginx của môi trường đích, triển khai có kiểm soát và lưu bằng chứng của từng lần phát hành. Khi xảy ra lỗi, đội vận hành có thể liên kết request và log với một mã phát hành cụ thể rồi khôi phục bản đã biết là hoạt động tốt.

Bài học này hướng dẫn quy trình versioning cấu hình, cấu trúc repository, metadata của release, kiểm tra trước phát hành, chuyển cấu hình nguyên tử, reload graceful, xác minh sau triển khai và rollback có dấu vết.

## 1. Vì sao cần version hóa cấu hình Nginx?

Một cấu hình Nginx có thể chứa nhiều thành phần liên quan chặt chẽ:

- Virtual host và hostname được phục vụ.
- Quy tắc **location**, rewrite và đường dẫn file.
- Upstream, cân bằng tải, timeout và retry.
- TLS certificate, protocol và security headers.
- Proxy cache, WebSocket, gRPC và TCP/UDP stream.
- Access control, rate limit và các chính sách bảo vệ.
- Access log, error log và endpoint monitoring.
- Đường dẫn include, module và file phụ thuộc.

Một thay đổi ở một file include có thể tác động tới nhiều server block. Vì vậy, lưu riêng một bản sao nginx.conf chưa chắc tái hiện được cấu hình thực tế. Cần version hóa toàn bộ tập file thuộc một lần phát hành, ghi lại các phụ thuộc bên ngoài và biết chính xác bản nào đang hoạt động trên từng môi trường.

Version hóa giúp trả lời các câu hỏi:

| Câu hỏi vận hành | Bằng chứng cần lưu |
|---|---|
| Cấu hình hiện tại đến từ đâu? | Git commit, release tag hoặc artifact digest |
| Thay đổi nào đã được đưa vào? | Diff, commit message và change record |
| Ai tạo và ai duyệt thay đổi? | Author, reviewer và thông tin phê duyệt |
| Cấu hình được kiểm tra bằng phiên bản nào? | Nginx version, build flags và kết quả nginx -t |
| Bản nào đang chạy ở staging/production? | Environment, release ID, deploy run ID và timestamp |
| Có thể quay lại bản trước không? | Previous release ID và artifact đã lưu |
| Phát hành thành công dựa trên điều gì? | Smoke test, metrics, log và kết quả rollout |

Nếu không có các dữ kiện này, việc điều tra thường phải dựa vào lịch sử shell, trí nhớ người vận hành hoặc các file backup không rõ nguồn gốc.

## 2. Quản lý cấu hình như mã nguồn

### 2.1. Đặt cấu hình trong Git

Một repository cấu hình có thể được tổ chức như sau:

~~~text
nginx-config/
├── nginx.conf
├── mime.types
├── conf.d/
│   ├── upstreams.conf
│   ├── logging.conf
│   └── monitoring.conf
├── sites/
│   ├── app.example.com.conf
│   └── files.example.com.conf
├── snippets/
│   ├── tls-params.conf
│   ├── proxy-headers.conf
│   └── security-headers.conf
├── environments/
│   ├── staging/
│   └── production/
├── tests/
│   └── smoke-checks.md
└── README.md
~~~

Đây là cấu trúc minh họa; repository thực tế có thể khác theo cách tổ chức include. Điều quan trọng là xác định file nào thuộc release và bảo đảm mọi file được include đều nằm trong artifact đã version hóa hoặc được ghi rõ là dependency bên ngoài.

Ví dụ nginx.conf có thể include các file trong release:

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    include       mime.types;
    default_type  application/octet-stream;

    include conf.d/*.conf;
    include sites/*.conf;
}
~~~

Đường dẫn tương đối được phân giải theo prefix của Nginx. Khi kiểm tra một release nằm trong thư mục riêng, cần đặt prefix phù hợp để các include được đọc từ đúng thư mục release. Ví dụ trên include mime.types, vì vậy file này cũng phải có trong artifact hoặc được khai báo rõ là dependency ngoài release. Nếu cấu hình dùng đường dẫn tuyệt đối, phải ghi nhận và kiểm tra những file bên ngoài đó như chứng chỉ, secret, log path hoặc socket.

Không tạo một file cấu hình mới trên production rồi quên đưa thay đổi đó về repository. Nếu có hotfix khẩn cấp, hãy ghi lại diff, đưa thay đổi vào Git ngay sau khi ổn định và xác định rõ commit nào phản ánh trạng thái đang chạy.

### 2.2. Một thay đổi logic nên là một commit rõ ràng

Mỗi commit nên mô tả một mục đích có thể review, ví dụ:

~~~text
nginx: route /api/v2 to api backend pool
nginx: enable TLS policy for public virtual host
nginx: reduce cache TTL for mutable catalog responses
nginx: add request ID to upstream headers
~~~

Commit message nên cho biết:

- Vấn đề hoặc yêu cầu nào dẫn tới thay đổi.
- Thành phần Nginx nào bị ảnh hưởng.
- Mã ticket/change request nếu tổ chức có quy trình quản lý thay đổi.
- Rủi ro hoặc điều kiện triển khai quan trọng nếu cần.

Tránh gom nhiều thay đổi không liên quan vào một commit lớn. Khi review hoặc rollback, một commit nhỏ giúp xác định phạm vi tác động nhanh hơn.

Các lệnh Git cơ bản:

~~~bash
git status --short
git diff --check
git diff -- conf.d/ sites/ snippets/
git log --oneline --decorate -10
git rev-parse HEAD
~~~

git diff --check phát hiện một số lỗi whitespace; nó không kiểm tra cú pháp Nginx. Cần chạy thêm nginx -t bằng binary và môi trường phù hợp.

### 2.3. Review trước khi merge

Một quy trình review có thể gồm:

1. Người thay đổi tạo branch và commit cấu hình.
2. Pull request hiển thị diff của toàn bộ file được tác động.
3. Reviewer kiểm tra virtual host, location matching, upstream, TLS, cache, access control và log liên quan.
4. Pipeline kiểm tra format, include path, secret scanning và cú pháp Nginx.
5. Người có quyền phê duyệt xác nhận phạm vi, thời điểm và kế hoạch rollback.
6. Commit được merge vào nhánh phát hành theo chính sách repository.

Review cần nhìn cả file được sửa và những file include liên quan. Một dòng proxy_pass có thể thay đổi đường dẫn URI gửi tới backend; một thay đổi cache key có thể làm thay đổi dữ liệu được chia sẻ; một thay đổi allow/deny có thể khóa người dùng hợp lệ.

Không đưa private key, password, bearer token hoặc credential vào Git. Dùng secret manager, file được mount từ hệ thống quản lý bí mật hoặc cơ chế cấp phát phù hợp. Repository chỉ nên giữ đường dẫn tham chiếu và metadata không nhạy cảm cần thiết.

## 3. Phân biệt version cấu hình, version Nginx và release ID

Ba khái niệm thường bị trộn lẫn:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Nginx binary version | nginx/1.x.y | Phiên bản chương trình Nginx đang chạy |
| Configuration version | Git commit SHA hoặc tag | Nội dung cấu hình đã được version hóa |
| Deployment release ID | nginx-config-2026.12.06.1 | Một lần phát hành cấu hình tới một môi trường |

Nginx có thể giữ nguyên binary nhưng được phát hành cấu hình nhiều lần. Ngược lại, một lần nâng cấp binary có thể cần kiểm tra tương thích với các directive và module trong cấu hình.

Không dùng riêng số phiên bản Nginx để nhận diện cấu hình. Hai máy cùng chạy một binary version vẫn có thể có virtual host, upstream và chính sách bảo mật khác nhau.

### 3.1. Kiểm tra tương thích directive và module

Một số directive chỉ có ở phiên bản nhất định hoặc cần module được build riêng. Trước khi phát hành:

- Ghi lại output nginx -v và nginx -V.
- Xác nhận module tĩnh hoặc dynamic module cần thiết có mặt.
- Kiểm tra directive mới có được phiên bản Nginx ở môi trường đích hỗ trợ không.
- Kiểm tra dynamic module tương thích với binary đang chạy.
- Kiểm tra các tính năng Plus chỉ dùng được trên NGINX Plus.
- Không giả định cấu hình hợp lệ trên staging có thể nạp trên production nếu hai môi trường khác version hoặc build flags.

Nếu staging và production chạy các phiên bản khác nhau, pipeline cần kiểm tra cấu hình với đúng binary của từng môi trường hoặc duy trì một ma trận tương thích đã được kiểm chứng.

### 3.2. Gắn release với artifact bất biến

Một release nên trỏ tới một commit hoặc artifact cụ thể. Ví dụ:

~~~text
release_id: nginx-config-2026.12.06.1
git_commit: 8a41c2d...
artifact_sha256: 9f7b...
nginx_version: nginx/1.x.y
environment: staging
~~~

Các giá trị trên chỉ là ví dụ. Khi artifact đã được phát hành, không chỉnh sửa nội dung bên trong rồi tiếp tục dùng cùng release ID. Nếu cần sửa, tạo commit hoặc artifact mới với ID mới.

Có thể dùng Git tag để đánh dấu release:

~~~bash
git tag -a nginx-config-2026.12.06.1 \
  -m "Nginx configuration release 2026-12-06.1"

git show --stat nginx-config-2026.12.06.1
~~~

Tổ chức có yêu cầu xác minh danh tính có thể dùng signed commit hoặc signed tag. Việc ký không thay thế review và kiểm tra nội dung, nhưng giúp xác minh nguồn phát hành theo chính sách khóa của tổ chức.

## 4. Tạo change record và lưu dấu vết

Git history cho biết nội dung thay đổi, nhưng bản thân commit chưa mô tả đầy đủ một lần phát hành tới môi trường. Nên lưu một change record hoặc deployment manifest liên kết commit với lần rollout.

### 4.1. Trường thông tin cần có

| Trường | Mục đích |
|---|---|
| release_id | Mã duy nhất của lần phát hành |
| environment | Môi trường nhận cấu hình |
| git_commit | Commit chứa nội dung được phát hành |
| artifact_digest | Hash xác minh artifact không bị thay đổi |
| nginx_version | Binary version được dùng để kiểm tra và chạy |
| build_flags | Module/build options liên quan |
| change_id | Ticket hoặc yêu cầu thay đổi |
| author | Người chuẩn bị thay đổi |
| reviewer / approved_by | Người review hoặc phê duyệt |
| created_at | Thời điểm tạo release |
| deployed_at | Thời điểm bắt đầu hoặc hoàn tất rollout |
| previous_release | Release trước đó để rollback |
| validation_result | Kết quả kiểm tra cấu hình và smoke test |
| deployment_run_id | Mã pipeline hoặc công việc triển khai |
| result | Thành công, thất bại, rollback hoặc một phần |

Ví dụ manifest:

~~~yaml
release_id: nginx-config-2026.12.06.1
environment: staging
git_commit: 8a41c2d
artifact_sha256: 9f7b-example-digest
nginx:
  version: nginx/1.x.y
  build_profile: nginx-oss-with-http_ssl_module
change:
  id: CHG-2048
  summary: Route the v2 API to the new upstream pool
  author: dev-team
  reviewer: platform-ops
created_at: "2026-12-06T09:00:00Z"
deployment:
  run_id: deploy-8472
  previous_release: nginx-config-2026.12.01.2
  validation: passed
  smoke_test: passed
  result: succeeded
~~~

Manifest là ví dụ về schema nội bộ, không phải file bắt buộc của Nginx. Dùng định dạng và hệ thống lưu trữ đã được tổ chức chuẩn hóa. Không đưa secret hoặc private key vào change record.

### 4.2. Lưu bằng chứng kiểm tra

Một release nên lưu được bằng chứng:

- Git commit và diff đã review.
- Hash của artifact triển khai.
- Nginx version và build flags.
- Kết quả nginx -t.
- Kết quả smoke test theo hostname và endpoint.
- Kết quả kiểm tra TLS nếu có thay đổi TLS.
- Metrics và error log trong cửa sổ quan sát sau rollout.
- Người phê duyệt, người thực hiện và thời điểm.
- Release trước đó và kết quả rollback nếu xảy ra.

Nếu log kiểm tra có chứa toàn bộ cấu hình, chứng chỉ hoặc thông tin nhạy cảm, cần bảo vệ quyền đọc và chỉ lưu bản đã che dữ liệu cần thiết. nginx -T có thể in toàn bộ cấu hình đã nạp; không đẩy output chưa rà soát vào ticket hoặc pipeline log công khai.

### 4.3. Bảo vệ tính toàn vẹn của audit trail

Audit trail cần có khả năng trả lời ai làm gì và khi nào. Có thể tăng độ tin cậy bằng:

- Protected branch và yêu cầu review.
- Phân quyền merge và deploy tách biệt khi phù hợp.
- Signed commit/tag theo chính sách.
- Pipeline log không cho người triển khai sửa lại lịch sử.
- Artifact registry có version và digest.
- Lưu deployment manifest ở hệ thống có retention và audit access.
- Đồng bộ thời gian giữa Git host, CI/CD, Nginx host và hệ thống log.

Không dựa duy nhất vào shell history hoặc file backup được đặt tên thủ công. Chúng không đảm bảo nội dung có nguồn gốc, được review và gắn với release đang chạy.

## 5. Chuẩn bị artifact phát hành

### 5.1. Đóng gói toàn bộ cấu hình phụ thuộc

Một artifact cấu hình cần bao gồm:

- File chính nginx.conf.
- Các file được include.
- Snippet dùng chung.
- Cấu hình virtual host và upstream.
- File map, MIME hoặc cấu hình bổ sung nếu thuộc release.
- Manifest chứa release ID và commit SHA.

Những phụ thuộc không nằm trong artifact phải được khai báo rõ, ví dụ:

- Certificate và private key được cấp phát từ secret manager.
- DNS record và địa chỉ backend do hạ tầng quản lý.
- Module dynamic được cài từ package đã pin.
- Thư mục cache, log, PID và runtime socket.
- File cấu hình do agent hoặc nền tảng khác quản lý.

Một artifact không tự tái lập được nếu nó tham chiếu tới file bên ngoài đã thay đổi mà không có version hoặc record tương ứng.

### 5.2. Tách cấu hình theo môi trường

Staging và production thường khác hostname, địa chỉ upstream, certificate path hoặc resource limit. Có thể dùng overlay rõ ràng theo môi trường, nhưng cần kiểm soát cách ghép cấu hình.

Một số nguyên tắc:

- Không chỉnh tay trực tiếp trên máy chủ sau khi artifact được tạo.
- Giá trị môi trường phải được cung cấp qua file overlay hoặc template có version.
- Mọi giá trị được render phải có thể truy ngược về commit và input triển khai.
- Không đưa secret vào template hoặc manifest ở dạng plaintext.
- Kiểm tra artifact cuối cùng sau khi render, không chỉ kiểm tra template ban đầu.

Nếu cùng một artifact được promotion từ staging lên production, các giá trị môi trường cần được truyền bằng cơ chế có kiểm soát và ghi lại. Nếu mỗi môi trường tạo artifact khác nhau, mỗi artifact cần có digest và release ID riêng.

### 5.3. Không thay đổi artifact sau khi kiểm tra

Trình tự đúng là:

1. Tạo artifact từ commit đã review.
2. Tính hash và lưu digest.
3. Kiểm tra chính artifact đó bằng binary Nginx phù hợp.
4. Phát hành đúng artifact đã kiểm tra.
5. Xác minh hash trên máy đích trước khi activate.

Nếu pipeline render lại template sau bước kiểm tra, artifact cuối có thể khác nội dung đã được test. Khi đó phải chạy validation lại trên output cuối.

## 6. Kiểm tra cấu hình trước khi phát hành

### 6.1. Kiểm tra Git và nội dung diff

Trước khi gọi Nginx:

~~~bash
git status --short
git diff --check
git diff --stat
git diff
~~~

Đọc diff để tìm:

- server_name hoặc listen thay đổi ngoài dự kiến.
- Location có thể che khuất location khác.
- proxy_pass làm thay đổi URI gửi tới backend.
- Upstream peer, DNS resolver, timeout và retry thay đổi.
- Cache key hoặc cache bypass thay đổi.
- Quyền truy cập, rate limit và TLS policy bị nới lỏng.
- Log format vô tình thêm token, cookie hoặc query string nhạy cảm.
- Include hoặc file path không tồn tại trong artifact.

Diff phải được review ở trạng thái cuối cùng, sau khi render mọi template và overlay.

### 6.2. Chạy nginx -t bằng đúng binary và cấu hình

Lệnh kiểm tra cơ bản:

~~~bash
sudo nginx -t
~~~

Lệnh này kiểm tra cú pháp và một số điều kiện nạp cấu hình như mở file được tham chiếu. Nó không chứng minh mọi backend đều reachable, TLS handshake thành công hoặc ứng dụng trả response đúng.

Khi kiểm tra một release nằm trong thư mục riêng, có thể chỉ rõ prefix và file cấu hình:

~~~bash
RELEASE_DIR="/etc/nginx/releases/nginx-config-2026.12.06.1"

sudo nginx -t -p "$RELEASE_DIR/" -c nginx.conf
~~~

Ví dụ này giả định cấu hình dùng include path tương đối với prefix và artifact chứa đủ các file include cần thiết. Nếu cấu hình dùng absolute path, certificate hoặc module bên ngoài, kiểm tra các dependency đó trong đúng môi trường. Dùng cùng Nginx binary và build profile với máy đích.

Trước khi dùng systemctl reload, xác nhận service đang chạy với đúng config path và prefix. Một lệnh nginx -t kiểm tra file khác với file master process sẽ nạp không đủ để chứng minh release có thể được reload.

### 6.3. Kiểm tra cấu hình hiệu lực

Có thể xem toàn bộ cấu hình sau khi include:

~~~bash
sudo nginx -T
~~~

Lệnh này hữu ích để xác nhận file include và thứ tự cấu hình. Output có thể chứa hostname nội bộ, đường dẫn certificate, thông tin xác thực hoặc giá trị nhạy cảm. Hãy kiểm soát quyền truy cập, chỉ trích phần cần thiết và che dữ liệu bí mật trước khi đính kèm vào change record.

Không dùng việc nginx -t thành công thay cho review logic. Nginx có thể chấp nhận một cấu hình hợp lệ về cú pháp nhưng request vẫn đi vào sai virtual host, sai location hoặc backend không đúng.

### 6.4. Kiểm tra chức năng trong staging

Tạo smoke test theo thay đổi:

| Thành phần thay đổi | Kiểm tra cần thực hiện |
|---|---|
| Virtual host | Gửi request với đúng Host/SNI và xác nhận server block |
| Location/rewrite | Kiểm tra URI, query và method được chuyển đúng |
| Reverse proxy/upstream | Kiểm tra status, header, body và backend được chọn |
| TLS | Kiểm tra certificate chain, hostname, protocol và handshake |
| WebSocket | Xác nhận handshake upgrade và kết nối giữ được |
| gRPC | Gọi RPC thử và kiểm tra status gRPC ở trailer |
| Cache | Kiểm tra MISS lần đầu, HIT lần sau và nội dung không bị chia sẻ sai |
| Rate limit/access control | Kiểm tra cả request được phép và request bị từ chối |
| Logging/monitoring | Xác nhận request ID, access log và metric vẫn hoạt động |

Chọn test đúng với các tính năng bị ảnh hưởng. Một request GET trả 200 không đủ xác nhận WebSocket, gRPC, upload lớn hoặc TLS policy hoạt động đúng.

## 7. Phát hành bằng release directory và chuyển symlink

Một cách triển khai trên Linux là giữ mỗi phiên bản cấu hình trong một thư mục riêng và dùng symlink current trỏ tới bản đang hoạt động.

Ví dụ cấu trúc trên máy chủ:

~~~text
/etc/nginx/
├── releases/
│   ├── nginx-config-2026.12.01.2/
│   │   ├── nginx.conf
│   │   ├── conf.d/
│   │   └── sites/
│   └── nginx-config-2026.12.06.1/
│       ├── nginx.conf
│       ├── conf.d/
│       └── sites/
└── current -> releases/nginx-config-2026.12.01.2
~~~

Nginx được cấu hình để dùng prefix /etc/nginx/current/ và file nginx.conf bên trong. Các include tương đối sẽ được phân giải từ prefix đang sử dụng. Cần xác nhận tham số khởi chạy của service phù hợp với cách tổ chức này.

### 7.1. Kiểm tra release trước khi chuyển

Giả sử artifact mới đã được giải nén vào:

~~~bash
RELEASE_ID="nginx-config-2026.12.06.1"
RELEASE_DIR="/etc/nginx/releases/$RELEASE_ID"

sudo nginx -t -p "$RELEASE_DIR/" -c nginx.conf
~~~

Chỉ tiếp tục khi kiểm tra thành công. Kiểm tra thêm quyền đọc của worker, certificate path, dynamic modules và các file ngoài artifact.

Lưu lại release hiện tại trước khi thay đổi:

~~~bash
readlink -f /etc/nginx/current
~~~

Ghi kết quả vào deployment manifest để biết chính xác bản cần rollback.

### 7.2. Chuyển symlink nguyên tử

Trên Linux với GNU coreutils, có thể tạo symlink mới rồi đổi tên nó để thay thế symlink current:

~~~bash
RELEASE_ID="nginx-config-2026.12.06.1"
RELEASE_DIR="/etc/nginx/releases/$RELEASE_ID"

sudo ln -s "$RELEASE_DIR" /etc/nginx/current.next
sudo mv -Tf /etc/nginx/current.next /etc/nginx/current
~~~

Thao tác rename trong cùng filesystem giúp người đọc đường dẫn current thấy một đích symlink hoàn chỉnh. Không ghi đè file cấu hình từng phần khi Nginx hoặc automation khác có thể đang đọc nó.

mv -T là tùy chọn của GNU coreutils; hệ điều hành khác có thể cần cách rename tương đương. Đảm bảo thư mục tạm và symlink đích nằm trên cùng filesystem nếu dựa vào tính nguyên tử của rename.

Sau khi chuyển, kiểm tra lại đường dẫn:

~~~bash
readlink -f /etc/nginx/current
sudo nginx -t -p /etc/nginx/current/ -c nginx.conf
~~~

Nếu cấu hình đang hoạt động được khởi chạy bằng prefix hoặc config path khác, dùng đúng tham số của service thay vì sao chép nguyên ví dụ.

### 7.3. Reload graceful

Khi cấu hình hợp lệ, yêu cầu Nginx reload:

~~~bash
sudo systemctl reload nginx
~~~

Hoặc dùng cơ chế reload của Nginx nếu môi trường không dùng systemd:

~~~bash
sudo nginx -s reload
~~~

Reload gửi tín hiệu để master process nạp cấu hình mới và khởi tạo worker mới. Worker cũ ngừng nhận kết nối mới và có thể tiếp tục xử lý kết nối đang tồn tại trước khi thoát. Đây là cách triển khai phổ biến để hạn chế gián đoạn so với restart toàn bộ dịch vụ.

Reload không thay thế kiểm tra sau phát hành. Nếu cấu hình mới gây lỗi chức năng, cần rollback dù lệnh reload đã trả về thành công.

## 8. Rollout có kiểm soát và xác minh sau phát hành

### 8.1. Triển khai canary hoặc từng nhóm máy

Nếu có nhiều Nginx instance, không nhất thiết phát hành đồng loạt. Có thể:

1. Triển khai một instance hoặc một nhóm nhỏ.
2. Kiểm tra health check, request thực tế và upstream.
3. Quan sát error rate, latency, connection count và cache status.
4. Tiếp tục nhóm tiếp theo khi chỉ số ổn định.
5. Dừng rollout nếu có dấu hiệu lỗi vượt ngưỡng.

Canary giúp giới hạn phạm vi ảnh hưởng. Tuy nhiên, phải bảo đảm traffic thực sự được định tuyến tới instance canary và dữ liệu quan sát có thể phân biệt nó với các instance còn lại.

### 8.2. Smoke test sau reload

Một số lệnh kiểm tra cơ bản:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.com' \
  http://127.0.0.1/
~~~

Với HTTPS và hostname thử nghiệm, có thể kiểm tra TLS và Host/SNI bằng:

~~~bash
curl -sS -D - -o /dev/null \
  --resolve app.example.com:443:127.0.0.1 \
  https://app.example.com/
~~~

Lệnh --resolve giúp curl kết nối tới địa chỉ chỉ định trong khi vẫn dùng hostname để kiểm tra TLS và HTTP. Thay hostname, port và địa chỉ bằng môi trường thử nghiệm thật.

Nếu thay đổi upstream, gọi endpoint cần kiểm tra và xác nhận backend nhận request. Nếu thay đổi TLS, xác minh certificate chain, hostname và protocol. Nếu thay đổi WebSocket hoặc gRPC, dùng client tương ứng thay vì chỉ curl một request HTTP thông thường.

### 8.3. Quan sát sau triển khai

Theo dõi ít nhất một cửa sổ traffic đại diện:

- Tỷ lệ 4xx/5xx, đặc biệt 502, 503 và 504.
- Request rate và request time.
- Upstream connect/header/response time.
- Số kết nối active, reading, writing và waiting.
- Cache HIT/MISS/BYPASS nếu cache bị thay đổi.
- TLS handshake error nếu TLS bị tác động.
- Error log và restart/reload event.
- CPU, memory, network và file descriptor trên host.

So sánh với baseline trước phát hành và giữa canary với instance chưa nâng cấp. Một metric đơn lẻ có thể dao động tự nhiên; cần xem xu hướng và mức ảnh hưởng thực tế.

### 8.4. Ghi kết quả phát hành

Sau rollout, cập nhật change record:

- Release ID, commit SHA và artifact digest.
- Môi trường, nhóm instance và thời điểm triển khai.
- Nginx binary version/build profile.
- Người thực hiện và người phê duyệt.
- Kết quả nginx -t, smoke test và health check.
- Metrics/log trong cửa sổ quan sát.
- Trạng thái cuối: thành công, thất bại, rollback hoặc rollout một phần.

Nếu rollout một phần, ghi rõ instance nào đã nhận release mới và instance nào còn ở release cũ. Không đánh dấu thành công toàn hệ thống khi vẫn còn node chưa được cập nhật.

## 9. Rollback về cấu hình đã biết là hoạt động tốt

Rollback cần dùng artifact cũ đã lưu, không dựng lại cấu hình bằng cách copy thủ công từ một máy khác.

### 9.1. Điều kiện rollback

Có thể cần rollback khi:

- Nginx không nạp được cấu hình mới.
- Request vào sai virtual host hoặc location.
- Upstream error rate hoặc latency tăng rõ rệt.
- TLS handshake hoặc certificate validation thất bại.
- Cache trả nội dung sai hoặc làm tăng tải origin.
- Access control hoặc rate limit chặn traffic hợp lệ.
- Log/metrics bị mất khiến hệ thống không thể giám sát.

Định nghĩa ngưỡng dừng rollout trước khi phát hành, chẳng hạn tỷ lệ 5xx, p95 latency hoặc health check thất bại trong một khoảng thời gian đã thống nhất.

### 9.2. Khôi phục symlink

Giả sử manifest đã ghi release trước đó:

~~~bash
PREVIOUS_RELEASE="/etc/nginx/releases/nginx-config-2026.12.01.2"

sudo ln -s "$PREVIOUS_RELEASE" /etc/nginx/current.rollback
sudo mv -Tf /etc/nginx/current.rollback /etc/nginx/current

sudo nginx -t -p /etc/nginx/current/ -c nginx.conf
sudo systemctl reload nginx
~~~

Sau rollback, chạy lại smoke test và quan sát metrics/log để xác nhận hệ thống đã trở về trạng thái ổn định. Nếu service sử dụng prefix hoặc config path khác, dùng đúng tham số đã được chuẩn hóa.

Không xóa release vừa thất bại ngay lập tức. Giữ artifact, diff và log liên quan để điều tra nguyên nhân. Tạo một change record cho rollback, liên kết release thất bại với release được khôi phục.

### 9.3. Rollback cấu hình không luôn đảo ngược mọi thay đổi

Một thay đổi cấu hình có thể phụ thuộc vào backend, DNS, certificate hoặc dữ liệu đã thay đổi. Ví dụ:

- Cấu hình mới chuyển traffic sang API version mà backend đã thay đổi schema.
- Certificate cũ đã hết hạn hoặc bị thu hồi.
- DNS đã chuyển sang địa chỉ mới.
- Một backend mới đã ngừng hỗ trợ protocol cũ.
- Cache đã lưu response từ phiên bản nội dung không còn tương thích.

Vì vậy, kế hoạch rollback phải xét cả dependency và thứ tự thay đổi. Có thể cần giữ backend cũ trong thời gian rollout, duy trì tương thích ngược hoặc phối hợp rollback ở nhiều thành phần.

## 10. Những lỗi thường gặp khi phát hành cấu hình

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Sửa trực tiếp trên production | Không có lịch sử review và khó tái lập | Quản lý thay đổi qua Git và ghi nhận hotfix |
| Chỉ version hóa nginx.conf | Bỏ sót file include hoặc snippet | Đóng gói toàn bộ dependency của release |
| Test bằng binary khác production | Directive hoặc module không tương thích | Kiểm tra bằng đúng binary/build profile |
| Test template thay vì artifact đã render | Output triển khai khác nội dung được test | Kiểm tra artifact cuối và xác minh digest |
| Reload trước nginx -t | Cấu hình lỗi có thể làm rollout thất bại | Bắt buộc validation trước khi activate |
| Ghi đè file đang hoạt động từng phần | Nginx/automation có thể đọc trạng thái dở dang | Dùng release directory và chuyển symlink nguyên tử |
| Chỉ kiểm tra HTTP 200 | Bỏ sót lỗi TLS, WebSocket, gRPC hoặc backend khác | Smoke test theo tính năng bị tác động |
| Không lưu previous release | Khó rollback nhanh | Ghi previous_release vào manifest |
| Dùng cùng release ID cho nội dung đã sửa | Audit trail không còn đáng tin | Mỗi artifact mới có ID và digest mới |
| Lưu secret trong Git hoặc diff | Rò rỉ credential/private key | Dùng secret manager và rà soát log |
| Rollout toàn bộ instance cùng lúc | Phạm vi ảnh hưởng lớn | Canary hoặc rolling deployment |
| Không ghi kết quả sau triển khai | Không biết node nào đang chạy phiên bản nào | Cập nhật deployment manifest và inventory release đang chạy |

## 11. Bài thực hành: phát hành một thay đổi virtual host có rollback

**Tình huống:** Một Nginx reverse proxy có nhiều virtual host. Nhóm vận hành cần thêm route /api/v2/ tới upstream pool mới. Thay đổi phải được review, kiểm tra ở staging, phát hành theo phiên bản và có thể quay về cấu hình trước nếu smoke test thất bại.

**Thực hiện:**

1. Tạo branch trong repository cấu hình và chỉnh file virtual host được quản lý.
2. Thêm upstream pool mới và location /api/v2/; kiểm tra quy tắc location, URI forwarding và header cần thiết.
3. Chạy git diff --check, xem toàn bộ diff và xác nhận không có secret.
4. Mở pull request, ghi mục đích, phạm vi ảnh hưởng, test plan và rollback plan.
5. Sau khi được review, merge commit và tạo release tag hoặc artifact có digest.
6. Triển khai artifact vào thư mục release mới trên staging.
7. Chạy nginx -t với đúng binary và prefix của artifact.
8. Chuyển symlink current sang release mới, kiểm tra lại cấu hình active và reload graceful.
9. Gửi request với đúng Host tới /api/v2/; xác nhận status, response body, upstream address và access log.
10. Theo dõi 5xx, upstream latency và backend health trong cửa sổ thử nghiệm.
11. Nếu đạt tiêu chí, ghi release ID, commit, digest, môi trường, người duyệt và kết quả smoke test.
12. Nếu thất bại, chuyển symlink về previous release, kiểm tra cấu hình và reload; ghi lại lý do rollback cùng bằng chứng.
13. Sau staging ổn định, promotion cùng artifact đã kiểm tra tới production theo canary hoặc rolling rollout.
14. Xác minh từng nhóm instance và cập nhật inventory release đang chạy.

Ví dụ metadata release:

~~~yaml
release_id: nginx-config-2026.12.06.2
environment: staging
git_commit: 8a41c2d
artifact_sha256: 9f7b-example-digest
change_id: CHG-2048
previous_release: nginx-config-2026.12.01.2
nginx_version: nginx/1.x.y
validation:
  nginx_test: passed
  smoke_test: passed
deployment:
  strategy: canary
  result: succeeded
~~~

**Tiêu chí hoàn thành:**

- Mỗi thay đổi cấu hình có commit và diff review được.
- Release ID trỏ tới artifact bất biến có digest.
- Ghi nhận Nginx version, build profile và môi trường đích.
- Artifact cuối được kiểm tra bằng đúng binary Nginx.
- Cấu hình được activate theo cách có kiểm soát và reload graceful.
- Smoke test xác nhận đúng virtual host, location và upstream.
- Metrics/log được kiểm tra sau phát hành.
- Có thể xác định previous release và rollback bằng artifact đã lưu.
- Change record phản ánh kết quả thật của từng instance hoặc rollout.

## 12. Câu hỏi tự kiểm tra

1. Vì sao chỉ lưu file nginx.conf không đủ để tái lập một release?
2. Khác biệt giữa Nginx binary version, configuration version và deployment release ID là gì?
3. Một deployment manifest nên lưu những thông tin nào để điều tra sự cố?
4. Vì sao phải kiểm tra artifact sau khi render template?
5. nginx -t xác nhận được điều gì và không chứng minh được điều gì?
6. Vì sao cần dùng đúng binary và build flags của môi trường đích?
7. Chuyển symlink nguyên tử giúp tránh loại lỗi nào khi phát hành?
8. Reload graceful khác restart toàn bộ Nginx như thế nào?
9. Những metric và smoke test nào cần xem sau khi đổi upstream?
10. Vì sao rollback cấu hình có thể cần phối hợp với backend hoặc DNS?
11. Làm thế nào để biết chính xác mỗi Nginx instance đang chạy release nào?
12. Vì sao không được sửa artifact sau khi đã kiểm tra mà vẫn giữ nguyên release ID?

Phát hành cấu hình có thể kiểm soát khi mỗi thay đổi có nguồn gốc rõ ràng, mỗi release là một artifact bất biến và mỗi lần rollout đều có kết quả kiểm chứng. Hãy giữ Git history, diff review, Nginx version, artifact digest, deployment manifest và previous release liên kết với nhau. Khi triển khai, kiểm tra đúng artifact, reload graceful, quan sát traffic thực tế và ghi lại kết quả; khi có lỗi, rollback về bản đã biết là hoạt động tốt và lưu dấu vết của quyết định đó.
