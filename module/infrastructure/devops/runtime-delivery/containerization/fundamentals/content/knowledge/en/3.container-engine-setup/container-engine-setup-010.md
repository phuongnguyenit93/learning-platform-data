# Kiểm tra kết nối registry bằng một image tối giản

Trước khi triển khai ứng dụng, cần xác nhận container engine có thể truy cập registry, tải image và khởi chạy container. Một lỗi pull image có thể xuất phát từ nhiều lớp khác nhau: engine chưa chạy, DNS không phân giải được, kết nối HTTPS bị chặn, chứng chỉ TLS không hợp lệ, xác thực thất bại, tài khoản thiếu quyền hoặc registry không có image được yêu cầu. Kiểm tra bằng một image nhỏ và quen thuộc giúp khoanh vùng vấn đề trước khi đưa ứng dụng thật vào quy trình triển khai.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào thao tác kiểm tra đường đi từ container engine đến registry bằng image tối giản **hello-world**. Qua đó, người học phân biệt được lỗi kết nối registry với lỗi tạo container và biết cách kiểm tra xác thực, quyền truy cập, kiến trúc image cùng các thông báo lỗi thường gặp.

## 1. Phép kiểm tra cần xác nhận điều gì?

Một lệnh pull thành công cần nhiều thành phần phối hợp:

1. **Container engine hoạt động:** Docker CLI phải giao tiếp được với Docker Engine; với Podman, lệnh CLI phải có thể sử dụng môi trường container tương ứng.
2. **Tên registry được phân giải:** DNS phải tìm được địa chỉ IP của registry và các host liên quan mà registry sử dụng.
3. **Kết nối mạng và TLS hoạt động:** máy chạy engine cần truy cập được cổng HTTPS, thường là 443, và xác minh được chứng chỉ máy chủ.
4. **API registry phản hồi:** endpoint registry có thể trả về phản hồi HTTP hợp lệ.
5. **Xác thực và phân quyền phù hợp:** registry chấp nhận danh tính hoặc quyền truy cập công khai cho repository cần tải.
6. **Image phù hợp với môi trường:** repository, tag hoặc digest tồn tại và image hỗ trợ kiến trúc của máy đích.
7. **Máy có đủ tài nguyên:** engine có thể lưu các layer và tạo container.

Lệnh pull kiểm tra phần giao tiếp giữa engine và registry. Lệnh run tiếp tục xác nhận engine có thể tạo và khởi chạy container từ image đã tải. Hai kết quả này giúp phân biệt lỗi phân phối image với lỗi ở bước chạy container.

## 2. Chọn image tối giản để kiểm tra

Image **hello-world** trên Docker Hub phù hợp cho phép kiểm tra đầu tiên vì image nhỏ, có mục đích rõ ràng và không cần cấu hình ứng dụng. Khi chạy, container in một thông báo xác nhận engine đã khởi chạy image rồi kết thúc.

Tên image đầy đủ là:

~~~text
docker.io/library/hello-world:latest
~~~

Trong đó:

- **docker.io** là hostname registry Docker Hub.
- **library** là namespace dành cho các official image phổ biến.
- **hello-world** là repository của image.
- **latest** là tag được yêu cầu. Tag này có thể được cập nhật theo thời gian.

Với một bài kiểm tra kết nối, tag **latest** tiện lợi vì dễ sử dụng. Trong quy trình build và phát hành cần tái lập, nên ghi nhận digest cụ thể thay vì dựa vào tag có thể thay đổi.

## 3. Kiểm tra container engine trước khi truy cập registry

Trước hết, xác nhận CLI có thể giao tiếp với engine.

Với Docker:

~~~bash
docker version
docker info
docker context show
~~~

Lệnh **docker version** hiển thị thông tin client và server. Nếu chỉ thấy phần client hoặc gặp lỗi không kết nối được server, hãy kiểm tra Docker Engine hoặc Docker Desktop đã khởi động chưa, người dùng có quyền truy cập engine không và Docker context có trỏ đến đúng endpoint không.

Lệnh **docker info** cung cấp thông tin daemon, hệ điều hành, kiến trúc, cấu hình proxy, storage driver và một số giới hạn. **docker context show** cho biết context đang được chọn. Nếu CLI kết nối tới một Docker Engine từ xa, các kiểm tra mạng tiếp theo cần được thực hiện trong môi trường của engine từ xa; kiểm tra từ máy đang mở terminal chưa chắc phản ánh cùng đường mạng.

Với Podman, có thể kiểm tra:

~~~bash
podman version
podman info
~~~

Podman thường chạy theo mô hình không cần daemon trung tâm. Tuy vậy, lệnh pull vẫn cần môi trường chạy của Podman có thể phân giải DNS, kết nối registry và lưu image.

## 4. Kiểm tra DNS, HTTPS và endpoint registry

Trước khi pull image, có thể kiểm tra endpoint registry từ máy hoặc môi trường đang chạy engine. Với Docker Hub:

~~~bash
curl -i https://registry-1.docker.io/v2/
~~~

Một registry có thể trả về **200 OK** nếu endpoint cho phép truy cập trực tiếp, hoặc **401 Unauthorized** kèm header **WWW-Authenticate** nếu cần xác thực. Với endpoint Docker Hub, phản hồi 401 là tình huống bình thường: nó cho thấy kết nối HTTPS tới API registry đã tới được dịch vụ và registry đang yêu cầu client lấy thông tin xác thực phù hợp.

Với registry riêng, thay hostname bằng địa chỉ thực tế:

~~~bash
curl -i https://registry.example.com/v2/
~~~

Đọc cả mã trạng thái lẫn header phản hồi. Một số tín hiệu hữu ích:

- **200 hoặc 401:** endpoint đã phản hồi qua HTTP. Với 401, cần tiếp tục xử lý challenge xác thực.
- **Could not resolve host:** DNS không phân giải được hostname.
- **Connection timed out hoặc connection refused:** đường mạng, firewall, proxy hoặc dịch vụ registry có thể không truy cập được.
- **Certificate verify failed hoặc x509 error:** client không xác minh được chứng chỉ TLS, có thể do chứng chỉ hết hạn, hostname không khớp hoặc thiếu CA tin cậy.
- **407 Proxy Authentication Required:** proxy yêu cầu xác thực riêng.
- **404:** đường dẫn hoặc cấu hình reverse proxy có thể không chuyển tiếp đúng API registry.
- **5xx:** registry, reverse proxy hoặc dịch vụ lưu trữ phía sau đang gặp lỗi.

Trên Windows PowerShell, có thể kiểm tra DNS và cổng TCP:

~~~powershell
Resolve-DnsName registry.example.com
Test-NetConnection registry.example.com -Port 443
~~~

Những phép kiểm tra trên xác nhận đường đi từ môi trường thực hiện lệnh. Nếu Docker Engine nằm trong VM, WSL hoặc một máy từ xa, cần kiểm tra proxy, DNS và firewall ở chính môi trường engine. Một lệnh curl chạy được trên máy host không bảo đảm daemon cũng có cùng cấu hình mạng.

## 5. Pull image tối giản từ registry

Khi engine đã hoạt động và endpoint registry có thể truy cập, yêu cầu tải image:

~~~bash
docker pull docker.io/library/hello-world:latest
~~~

Kết quả thành công thường hiển thị các layer đã tải hoặc đã có sẵn, sau đó báo image đã được tải hoặc đã cập nhật. Lệnh pull cần truy vấn registry để phân giải tag thành manifest. Nếu layer đã có trong cache cục bộ, engine có thể không tải lại bytes của layer đó.

Để buộc thao tác chạy yêu cầu kiểm tra image từ registry trước khi tạo container, có thể dùng:

~~~bash
docker run --pull=always --rm docker.io/library/hello-world:latest
~~~

Tùy phiên bản engine, cú pháp **--pull=always** có thể không được hỗ trợ. Khi đó, chạy riêng lệnh **docker pull** trước rồi mới chạy container.

Với Podman:

~~~bash
podman pull docker.io/library/hello-world:latest
podman run --rm docker.io/library/hello-world:latest
~~~

Nếu pull thành công, engine đã có thể liên lạc với registry, lấy manifest và nhận các blob cần thiết cho image. Nếu lệnh báo image đã tồn tại, hãy nhớ rằng cache có thể giúp bỏ qua tải layer; dùng lệnh pull tường minh hoặc chính sách pull luôn để kiểm tra lại registry.

## 6. Khởi chạy container và đọc kết quả

Sau khi tải image, khởi chạy:

~~~bash
docker run --rm docker.io/library/hello-world:latest
~~~

Container in thông báo chào mừng rồi kết thúc. Đây là hành vi được thiết kế của image **hello-world**, không phải dấu hiệu container bị lỗi. Tham số **--rm** yêu cầu engine xóa container sau khi tiến trình kết thúc; image vẫn được lưu cục bộ.

Có thể kiểm tra image và metadata bằng:

~~~bash
docker image ls hello-world
docker image inspect docker.io/library/hello-world:latest
~~~

Lệnh **docker image ls** cho biết image có trong kho cục bộ. **docker image inspect** hiển thị cấu hình, ID, kiến trúc, hệ điều hành và các RepoDigest mà engine ghi nhận. Nếu cần lưu bằng chứng cho một lần kiểm tra, hãy ghi lại thời điểm, registry, repository, tag hoặc digest, kiến trúc máy và kết quả pull/run.

Một lần chạy thành công xác nhận engine đã tạo và khởi chạy container từ image. Image **hello-world** không cần gọi API bên ngoài trong lúc chạy, vì vậy kết quả này không chứng minh mọi kết nối outbound từ mạng container đều hoạt động.

## 7. Kiểm tra registry riêng có xác thực

Với image công khai trên Docker Hub, có thể pull mà không cần đăng nhập trong nhiều trường hợp. Registry riêng thường yêu cầu client xác thực trước khi truy cập repository.

Đăng nhập bằng Docker:

~~~bash
docker login registry.example.com
~~~

CLI sẽ yêu cầu thông tin xác thực theo cách tương tác. Trong pipeline tự động, dùng token hoặc credential được cấp riêng và truyền mật khẩu qua standard input:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" | docker login "$REGISTRY" \
  --username "$REGISTRY_USER" --password-stdin
~~~

Các biến môi trường cần được lấy từ secret store của pipeline. Không đặt mật khẩu trực tiếp trong câu lệnh, Dockerfile, file cấu hình được commit hoặc log build. Tài khoản kiểm tra nên chỉ có quyền **pull** đối với repository cần xác minh.

Sau khi đăng nhập, pull image từ repository riêng:

~~~bash
docker pull registry.example.com/team/hello-world:1.0
~~~

Nếu đăng nhập thành công nhưng pull trả về **denied** hoặc **insufficient_scope**, tài khoản có thể đã được xác thực nhưng chưa được cấp quyền đọc repository. Cần kiểm tra scope và ACL của repository. Khi kết thúc bài kiểm tra trên máy dùng chung, có thể đăng xuất:

~~~bash
docker logout registry.example.com
~~~

Với Podman, các lệnh tương ứng là **podman login**, **podman pull** và **podman logout**.

## 8. Phân biệt các lớp kết nối khi chẩn đoán

Không phải mọi lỗi pull đều là lỗi mạng. Hãy xác định bước đầu tiên thất bại:

| Lớp kiểm tra | Dấu hiệu thành công | Ví dụ lỗi | Hướng xử lý |
|---|---|---|---|
| CLI và engine | **docker version** có cả client/server; **docker info** trả thông tin | Cannot connect to the Docker daemon | Khởi động engine, kiểm tra quyền và context |
| DNS | Hostname registry phân giải được | Could not resolve host | Kiểm tra DNS, VPN, search domain và cấu hình resolver |
| TCP và TLS | Kết nối HTTPS tới registry hoàn tất | Timeout, refused, x509 | Kiểm tra firewall, proxy, cổng 443, CA và chứng chỉ |
| Registry API | **/v2/** trả 200 hoặc challenge 401 | 404, 5xx hoặc phản hồi proxy | Kiểm tra URL, reverse proxy và trạng thái registry |
| Xác thực | Client lấy được token hợp lệ | unauthorized, token invalid | Kiểm tra credential, realm, thời hạn token và đồng hồ hệ thống |
| Phân quyền | Repository cho phép thao tác pull | denied, insufficient_scope | Cấp quyền pull đúng repository |
| Repository và reference | Manifest của tag/digest được tìm thấy | manifest unknown, name unknown | Kiểm tra tên registry, namespace, repository và tag |
| Kiến trúc | Manifest có nền tảng tương thích | no matching manifest | Chọn image hỗ trợ kiến trúc hoặc chỉ định nền tảng phù hợp |
| Lưu trữ cục bộ | Layer được ghi vào image store | no space left on device | Giải phóng dung lượng hoặc tăng dung lượng lưu trữ engine |

Một cách tiếp cận hiệu quả là xử lý từ lớp thấp lên lớp cao. Trước tiên kiểm tra engine, sau đó DNS/TLS, endpoint API, xác thực, quyền và cuối cùng là manifest, kiến trúc cùng lưu trữ. Cách làm này tránh thay đổi credential khi nguyên nhân thực tế là DNS hoặc chứng chỉ.

## 9. Các lỗi phổ biến và cách khắc phục

**Không kết nối được Docker Engine.** Lỗi này xuất hiện trước khi client gọi registry. Kiểm tra Docker Desktop hoặc dịch vụ Docker đã chạy, context đang chọn và quyền truy cập socket/pipe. Nếu dùng engine từ xa, kiểm tra kết nối đến endpoint từ xa.

**Không phân giải được hostname.** Kiểm tra hostname registry được viết đúng, DNS của môi trường engine, VPN và cấu hình proxy. Với registry nội bộ, có thể cần kết nối mạng công ty hoặc DNS nội bộ.

**Lỗi chứng chỉ TLS.** Kiểm tra ngày giờ hệ thống, thời hạn chứng chỉ, hostname trong SAN và chuỗi CA. Nếu tổ chức dùng CA nội bộ hoặc proxy kiểm tra TLS, cần cài CA tin cậy theo hướng dẫn của nền tảng. Không tắt xác minh TLS để né lỗi trong môi trường thật.

**401 Unauthorized.** Registry chưa nhận được thông tin xác thực phù hợp. Đọc header **WWW-Authenticate**, đăng nhập vào đúng hostname và để client yêu cầu token có scope cần thiết. Token có thể hết hạn hoặc được cấp cho một service khác.

**403 Forbidden hoặc denied.** Danh tính có thể đã được xác thực nhưng không có quyền pull repository. Kiểm tra namespace, quyền của service account và chính sách repository.

**429 Too Many Requests hoặc thông báo rate limit.** Registry giới hạn số request hoặc lượt pull. Dùng credential được cấp, giảm pull lặp lại, tận dụng cache phù hợp và retry theo thời gian chờ mà registry chỉ định.

**manifest unknown hoặc repository not found.** Xác nhận đường dẫn repository, namespace, tag và registry. Một số registry không tiết lộ repository riêng chưa được cấp quyền và có thể trả 404 thay cho thông báo quyền chi tiết.

**no matching manifest for the requested platform.** Kết nối registry có thể vẫn hoạt động; image không có manifest phù hợp với hệ điều hành hoặc kiến trúc engine đang chạy. Kiểm tra kiến trúc bằng **docker info** hoặc metadata image, rồi chọn bản build phù hợp.

**no space left on device.** Engine đã có thể tải dữ liệu nhưng không còn dung lượng lưu image hoặc layer tạm. Kiểm tra dung lượng filesystem và image không còn sử dụng trước khi dọn dẹp.

## 10. Những điểm dễ nhầm khi kiểm tra kết nối

**Pull image và mạng của container là hai phép kiểm tra khác nhau.** Khi pull, tiến trình engine truy cập registry để lấy image. Khi container chạy, nó sử dụng network namespace và cấu hình mạng của container. Pull thành công không chứng minh ứng dụng trong container gọi được database, DNS hoặc API bên ngoài.

**Đăng nhập thành công không chứng minh có quyền pull mọi repository.** Token có thể chỉ chứa một scope hoặc một nhóm repository. Hãy thực hiện pull trên đúng repository cần triển khai để xác minh quyền thực tế.

**Image đã có trong cache không có nghĩa registry hiện đang truy cập được.** Một container có thể chạy từ image cục bộ dù registry đang mất kết nối. Muốn kiểm tra registry, cần thực hiện pull tường minh hoặc yêu cầu engine luôn kiểm tra image trước khi chạy.

**Kiểm tra từ máy host có thể khác môi trường của engine.** Docker Desktop có thể chạy engine trong VM; Docker context có thể trỏ đến một host từ xa. DNS, proxy, CA và firewall phải được kiểm tra trong đúng môi trường thực hiện pull.

**Tag không phải định danh bất biến.** Tag như **latest** có thể trỏ đến nội dung khác theo thời gian. Khi cần đối chiếu kết quả kiểm thử hoặc triển khai, ghi lại digest mà engine nhận được.

## 11. Quy trình kiểm tra nhanh có thể lặp lại

Với Docker Engine đã được cài đặt, quy trình cơ bản gồm:

~~~bash
# 1. Kiểm tra client và engine
docker version
docker info

# 2. Kiểm tra endpoint registry
curl -i https://registry-1.docker.io/v2/

# 3. Pull image tối giản
docker pull docker.io/library/hello-world:latest

# 4. Chạy container và quan sát thông báo
docker run --rm docker.io/library/hello-world:latest

# 5. Ghi nhận metadata image
docker image inspect docker.io/library/hello-world:latest
~~~

Nếu registry yêu cầu đăng nhập, thêm bước **docker login** trước khi pull. Với registry riêng, thay endpoint và image reference bằng hostname, repository và tag được cấp. Lưu lại kết quả từng bước để biết chính xác lỗi xuất hiện ở lớp nào.

## 12. Checklist hoàn tất

Một lần kiểm tra registry có thể xem là đạt khi:

- CLI giao tiếp được với container engine đúng context.
- Môi trường chạy engine phân giải được hostname registry và kết nối HTTPS.
- Endpoint API trả phản hồi hợp lệ; challenge xác thực được hiểu đúng.
- Tài khoản có quyền pull image từ repository mục tiêu nếu repository yêu cầu xác thực.
- Image tối giản được pull thành công và digest/metadata có thể kiểm tra.
- Container từ image đó được tạo và chạy, sau đó kết thúc theo thiết kế.
- Kết quả được ghi nhận cùng hostname, repository, tag/digest, kiến trúc và thời điểm kiểm tra.

## Kết luận

Image tối giản **hello-world** cung cấp phép thử nhanh để xác nhận container engine có thể liên lạc với registry, tải manifest và layer, rồi khởi chạy container. Để tìm nguyên nhân khi thất bại, cần kiểm tra theo từng lớp: engine, DNS, HTTPS/TLS, API registry, xác thực, quyền repository, manifest, kiến trúc và dung lượng lưu trữ. Khi ghi nhận digest cùng kết quả pull/run và thực hiện kiểm tra trong đúng môi trường của engine, nhóm vận hành có thể xác định chính xác đường phân phối image đã sẵn sàng cho bước triển khai tiếp theo hay chưa.
