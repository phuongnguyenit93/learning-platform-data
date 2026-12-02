# Thu thập thông tin phiên bản, yêu cầu lỗi và nhật ký để tái hiện

Khi Nexus Repository gặp lỗi, một thông báo như `401`, `502`, `Connection reset` hoặc `Blob not found` chưa đủ để xác định nguyên nhân. Cùng một biểu hiện có thể xuất phát từ cấu hình repository, quyền truy cập, client, proxy mạng, cơ sở dữ liệu hoặc trạng thái của node Nexus. Muốn xử lý có căn cứ, cần ghi lại phiên bản và môi trường đang chạy, mô tả chính xác yêu cầu gây lỗi, rồi đối chiếu nhật ký của các thành phần trong cùng một khoảng thời gian.

Bài này hướng dẫn tạo một bộ thông tin sự cố đủ để một kỹ sư khác hiểu bối cảnh và thử tái hiện lỗi. Phạm vi áp dụng là vận hành Sonatype Nexus Repository để lưu trữ, proxy và phân phối artifact trong chuỗi build, kiểm thử và phát hành.

## Mục tiêu thu thập

Một báo cáo có thể tái hiện lỗi cần trả lời được năm câu hỏi:

1. **Hệ thống nào đang gặp lỗi?** Phiên bản Nexus, cách triển khai, runtime, hệ điều hành, cấu trúc node và các thành phần trung gian.
2. **Yêu cầu nào thất bại?** Client nào gửi yêu cầu, thao tác gì, tới repository nào, với artifact hoặc đường dẫn nào.
3. **Lỗi xảy ra khi nào và ở phạm vi nào?** Thời điểm có múi giờ, tần suất, số repository, số người dùng hoặc pipeline bị ảnh hưởng.
4. **Hệ thống ghi nhận điều gì?** Mã HTTP, thời gian xử lý, request log, application log và log của proxy hoặc client liên quan.
5. **Có thể lặp lại lỗi bằng những bước nào?** Điều kiện ban đầu, câu lệnh hoặc thao tác, kết quả mong đợi và kết quả thực tế.

Thu thập thông tin theo nguyên tắc đủ dùng, có mốc thời gian thống nhất và bảo vệ bí mật. Không gửi mật khẩu, token, cookie, private key, nội dung file cấu hình chứa thông tin xác thực hoặc artifact nội bộ ra kênh không được phép.

## 1. Ghi nhận bối cảnh và phạm vi ảnh hưởng

Trước khi đọc log, hãy tạo một bản ghi sự cố ngắn. Dùng thời gian ISO 8601 kèm múi giờ, tốt nhất quy đổi thêm sang UTC để đối chiếu giữa Nexus, client và các máy chủ khác.

| Trường | Nội dung cần ghi |
|---|---|
| Mã sự cố | Mã ticket hoặc mã tham chiếu nội bộ |
| Môi trường | Development, staging, production hoặc môi trường tương ứng |
| Thời điểm | Lần đầu thấy lỗi, lần gần nhất và khoảng thời gian tái diễn; ghi rõ múi giờ |
| Phạm vi | Một người dùng, một client, một repository, một định dạng hay toàn hệ thống |
| Ảnh hưởng | Upload, download, resolve dependency, Docker pull/push, tác vụ nền hoặc phát hành bị gián đoạn |
| Mức độ lặp lại | Luôn xảy ra, thỉnh thoảng, theo tải hoặc chỉ sau một thay đổi |
| Thay đổi gần đây | Nâng cấp Nexus, đổi quyền, đổi chứng thư, cập nhật proxy, thay đổi DNS, storage hoặc pipeline |

Mô tả triệu chứng bằng dữ kiện quan sát được. Ví dụ: “Pipeline `release-api` nhận HTTP 502 khi tải `com.example:api:2.4.1` từ Maven group repository; lỗi bắt đầu lúc 09:15 UTC sau khi thay đổi cấu hình reverse proxy.” Cách mô tả này hữu ích hơn câu “Nexus bị chậm” vì nó xác định được thao tác, đối tượng và mốc thời gian.

Ghi rõ số lượng đối tượng bị ảnh hưởng. Nếu chỉ một repository gặp lỗi, nêu tên và loại repository. Nếu nhiều repository cùng lỗi, xác định chúng có dùng chung blob store, proxy remote, group repository, node hoặc đường mạng hay không.

## 2. Thu thập phiên bản và cấu hình môi trường

Phiên bản là dữ kiện bắt buộc vì hành vi, giao diện, REST API, plugin và cách lưu log có thể thay đổi giữa các bản Nexus Repository. Không chỉ ghi “Nexus 3”; hãy lấy số phiên bản và build chính xác.

| Nhóm | Thông tin cần ghi | Cách xác minh gợi ý |
|---|---|---|
| Nexus Repository | Phiên bản đầy đủ, build, edition hoặc loại giấy phép nếu liên quan | Trang System Information/Support trong giao diện quản trị nếu phiên bản cung cấp; đối chiếu banner khởi động hoặc thông tin gói triển khai |
| Cách triển khai | Cài trực tiếp, package, container, Kubernetes hoặc nền tảng khác | Ghi manifest/deployment đã triển khai, image tag và image digest; che thông tin bí mật |
| Java runtime | Nhà cung cấp, phiên bản Java và các tham số JVM liên quan | Xác minh runtime thực tế của tiến trình Nexus; `java -version` trên shell chỉ có giá trị nếu đó là Java mà tiến trình đang dùng |
| Hệ điều hành | Bản phân phối, phiên bản, kernel hoặc phiên bản Windows | Lấy từ máy/container host theo kiến trúc triển khai |
| Cơ sở dữ liệu | Loại, phiên bản, trạng thái kết nối và dấu hiệu lỗi nếu dùng dịch vụ DB riêng | Dựa trên cấu hình triển khai và log của thành phần DB; không suy đoán loại DB chỉ từ phiên bản Nexus |
| Cấu trúc hệ thống | Standalone hay nhiều node, số node, load balancer, reverse proxy, ingress | Ghi sơ đồ luồng yêu cầu và node thực sự xử lý request lỗi |
| Plugin | Tên và phiên bản plugin có liên quan | Ghi danh sách từ giao diện hoặc cơ chế quản trị phù hợp với phiên bản |
| Storage | Loại blob store, dung lượng còn trống, trạng thái mount và nơi lưu dữ liệu | Kiểm tra ở mức vận hành; không sao chép dữ liệu blob hoặc cấu hình bí mật vào báo cáo |

Với container, ghi image tag và digest đang chạy thay vì chỉ ghi tag trong file cấu hình. Với Kubernetes, ghi namespace, deployment/stateful workload, pod hoặc node liên quan và thời điểm pod được tạo lại. Với hệ thống nhiều node, ghi phiên bản và định danh từng node; một node cũ còn nằm sau load balancer có thể khiến lỗi chỉ xuất hiện theo từng request.

Ngoài phiên bản nền tảng, cần ghi cấu hình liên quan trực tiếp đến đường đi của request:

- Repository name, format và loại hosted, proxy hay group; trạng thái online/offline.
- Blob store được repository sử dụng và tình trạng dung lượng.
- Với proxy repository: hostname của remote, trạng thái kết nối, chính sách cache và thời điểm kiểm tra gần nhất. Không ghi username, password hoặc token.
- Với group repository: thứ tự thành viên và repository nào được client truy cập.
- Cơ chế xác thực và phân quyền liên quan: anonymous access, role, privilege hoặc content selector. Chỉ ghi tên vai trò/quyền và danh tính đã được ẩn danh; không ghi thông tin đăng nhập.
- Chính sách routing, cleanup, retention hoặc task nền nếu chúng có liên quan đến thời điểm xảy ra lỗi.
- Thông tin TLS cần thiết để chẩn đoán như subject, issuer, SAN, thời hạn và fingerprint chứng thư công khai. Không gửi private key.

Không cần chép toàn bộ cấu hình Nexus vào ticket. Chỉ trích xuất phần liên quan, loại bỏ secret và ghi rõ nguồn cũng như thời điểm lấy dữ liệu.

## 3. Mô tả yêu cầu gây lỗi

Một request cần được mô tả đủ cụ thể để tái tạo đúng đường xử lý. Hãy ghi các trường sau nếu có:

| Trường | Ví dụ hoặc hướng dẫn |
|---|---|
| Thời điểm | `2026-11-30T03:15:22Z` |
| Client | Maven, npm, Docker, curl, CI runner hoặc công cụ khác |
| Phiên bản client | Ví dụ kết quả `mvn -version`, `npm --version` hoặc `docker version` |
| Thao tác | Resolve, download, upload/deploy, Docker pull/push, xóa hoặc chạy task |
| Repository | Tên repository và loại hosted/proxy/group |
| Artifact | Maven coordinates, package name/version, image name/tag hoặc đường dẫn tương ứng |
| HTTP | Method, status code, thời gian phản hồi và request/correlation ID nếu có |
| Kết quả | Thông báo lỗi nguyên văn sau khi đã loại bỏ thông tin bí mật |
| Phạm vi client | Một máy, một runner, một mạng hay mọi client |

Với Maven, ghi command đã chạy, phiên bản Maven và JDK, `pom.xml` hoặc phần cấu hình repository có liên quan đã được làm sạch secret. Nếu dùng debug output như `mvn -X`, chỉ thu thập cho lần tái hiện có kiểm soát và rà soát trước khi chia sẻ vì output có thể chứa URL nội bộ, đường dẫn hoặc dữ liệu nhạy cảm.

Với npm, ghi phiên bản Node.js/npm, lệnh thực hiện và registry URL đã bỏ thông tin xác thực. Không đính kèm nguyên file `.npmrc`; file này có thể chứa token. Với Docker, ghi phiên bản client, image name/tag, registry hostname và thao tác pull/push; không đính kèm cấu hình đăng nhập của Docker.

Nếu cần ghi lại HTTP request, chỉ lưu các header phục vụ chẩn đoán đã được cho phép, chẳng hạn `User-Agent`, `Content-Type`, `Accept` hoặc request ID. Luôn loại bỏ `Authorization`, `Cookie`, token, API key và các header nội bộ có thể chứa bí mật. Với URL, loại bỏ userinfo, query parameter nhạy cảm và signed URL trước khi đưa vào báo cáo.

Ghi riêng **kết quả mong đợi** và **kết quả thực tế**. Ví dụ: “Mong đợi: client tải được artifact `2.4.1` với HTTP 200. Thực tế: nhận HTTP 401 trong 1,2 giây; cùng client tải artifact công khai từ repository khác thành công.” Sự so sánh này giúp khoanh vùng xác thực, phân quyền hoặc cấu hình repository.

## 4. Thu thập log phía Nexus và các thành phần liên quan

Đối với Nexus Repository 3, thư mục log thường nằm dưới thư mục dữ liệu Nexus, tại `$data-dir/log`. Trong triển khai container, thư mục dữ liệu thường được mount vào `/nexus-data`, nhưng cần xác minh volume thực tế của môi trường. Vị trí và tên log có thể khác theo phiên bản hoặc cách triển khai.

Hai file thường cần kiểm tra là:

| Log | Vai trò khi điều tra |
|---|---|
| `nexus.log` | Sự kiện và lỗi ở phía ứng dụng, exception, stack trace, hoạt động nền và thông tin vận hành được ghi bởi Nexus |
| `request.log` | Dấu vết request HTTP như đường dẫn, method, mã phản hồi và thông tin request theo cấu hình log của phiên bản |

Hãy xác minh file nào thực sự tồn tại trong môi trường. Không giả định mọi phiên bản đều có cùng tập log hoặc cùng định dạng. Một số thông tin có thể được ghi ra standard output hoặc được hệ thống triển khai chuyển tiếp sang nền tảng tập trung.

### Quy trình lấy log

1. Ghi lại thời điểm bắt đầu và kết thúc của lỗi, bao gồm múi giờ. Chuyển mốc thời gian sang UTC để đối chiếu giữa các hệ thống.
2. Xác định node Nexus xử lý request. Nếu có load balancer hoặc nhiều node, dùng request ID, thời điểm, đường dẫn và thông tin mạng được phép để tìm đúng node.
3. Lấy đoạn `request.log` quanh thời điểm lỗi để xác định request, status code và thời gian xử lý nếu log có trường này.
4. Tìm cùng khoảng thời gian trong `nexus.log` để xem exception hoặc lỗi nội bộ tương ứng. Giữ cả một khoảng trước và sau lỗi để thấy nguyên nhân dẫn đến sự kiện.
5. Nếu request đi qua reverse proxy, ingress, load balancer hoặc API gateway, lấy access/error log tương ứng. Đối chiếu status ở từng chặng để xác định thành phần nào tạo ra phản hồi lỗi.
6. Nếu lỗi liên quan đến proxy repository, kiểm tra thêm khả năng truy cập remote repository, DNS, TLS và log của proxy/network theo quyền truy cập.
7. Nếu lỗi liên quan đến storage hoặc database, thu thập log và chỉ số sức khỏe của thành phần đó trong cùng khoảng thời gian.
8. Ghi tên file, node nguồn, khoảng thời gian, múi giờ, thời điểm sao chép và người thu thập. Giữ bản gốc ở nơi được kiểm soát truy cập.

Ví dụ trên Linux để liệt kê log và tìm các dòng có dấu hiệu lỗi:

```bash
# Thay đường dẫn bằng data directory thực tế của Nexus.
NEXUS_DATA=/nexus-data

ls -lah "$NEXUS_DATA/log"
grep -n -E 'ERROR|WARN|Exception|Caused by' "$NEXUS_DATA/log/nexus.log"
```

Ví dụ lấy log từ container Docker trong một khoảng thời gian gần đây:

```bash
# Thay nexus bằng tên container thực tế.
docker logs --since 15m --timestamps nexus > nexus-container.log 2>&1
```

Trên PowerShell, có thể xem các file và một phần cuối của log như sau:

```powershell
$NexusData = 'D:\nexus-data'
Get-ChildItem (Join-Path $NexusData 'log')
Get-Content (Join-Path $NexusData 'log\nexus.log') -Tail 500
```

Các lệnh trên chỉ giúp tìm và thu thập dữ liệu ban đầu. Chúng không thay thế việc lọc theo đúng mốc thời gian, node và request cụ thể. Trước khi gửi log, rà soát để loại bỏ token, cookie, thông tin xác thực, dữ liệu người dùng và đường dẫn nhạy cảm theo chính sách của tổ chức. Không chỉnh sửa bản gốc; tạo một bản đã làm sạch riêng và ghi rõ việc làm sạch trong manifest.

### Khi log thông thường chưa đủ

Với lỗi treo, timeout hoặc hiệu năng bất thường, có thể cần thêm thread dump, số liệu CPU/RAM, thời gian GC, số lượng kết nối, dung lượng đĩa hoặc chỉ số của database. Chỉ lấy dump theo quy trình vận hành đã được phê duyệt vì thao tác chẩn đoán có thể tạo tải hoặc làm lộ dữ liệu trong bộ nhớ. Heap dump có thể rất lớn và chứa thông tin nhạy cảm; chỉ tạo khi có lý do cụ thể, lưu ở vị trí hạn chế truy cập và xử lý theo chính sách lưu giữ.

Không khởi động lại Nexus, xóa cache, chạy cleanup hoặc thay đổi quyền trước khi ghi nhận bằng chứng ban đầu, trừ khi cần hành động khẩn cấp để khôi phục dịch vụ. Nếu đã phải thực hiện, ghi chính xác thao tác và thời điểm vì chúng có thể làm thay đổi dấu vết của lỗi.

## 5. Lập các bước tái hiện có thể lặp lại

Một mô tả tái hiện tốt cho phép người khác chạy lại cùng thao tác trong môi trường kiểm soát và so sánh kết quả. Hãy viết theo trình tự:

1. **Điều kiện ban đầu:** môi trường, phiên bản Nexus/client, trạng thái repository, danh tính hoặc role thử nghiệm, artifact mẫu và điều kiện mạng.
2. **Điểm bắt đầu:** URL repository hoặc tên repository, thư mục làm việc và trạng thái cache nếu có liên quan.
3. **Thao tác:** ghi từng lệnh hoặc từng bước trên giao diện, bao gồm tham số có ảnh hưởng đến kết quả. Thay secret bằng placeholder như `<TOKEN_DA_AN>`; không đưa secret thật vào tài liệu.
4. **Kết quả mong đợi:** status code, artifact được tải/đẩy thành công, checksum hoặc trạng thái task mong muốn.
5. **Kết quả thực tế:** thông báo lỗi, status code, thời gian, request ID và phần log tương ứng.
6. **Tần suất:** số lần thử, số lần lỗi và điều kiện khiến lỗi xuất hiện hoặc biến mất.
7. **Đối chứng:** thử cùng thao tác với repository/client/mạng khác trong phạm vi được phép để xác định khác biệt.

Giữ mỗi lần thử chỉ thay đổi một yếu tố. Ví dụ, khi điều tra lỗi Maven deploy, trước hết xác nhận client đang gửi tới đúng hosted repository, sau đó kiểm tra role có quyền deploy vào repository đó. Nếu đổi đồng thời role, URL và cấu hình proxy, kết quả thử nghiệm sẽ khó xác định yếu tố gây ra khác biệt.

Ưu tiên tái hiện bằng artifact thử nghiệm không chứa dữ liệu nhạy cảm và trên staging hoặc repository kiểm thử. Không lặp lại upload/delete hoặc thay đổi cấu hình trên production nếu thao tác có thể gây tác động tới dữ liệu đang được sử dụng.

## 6. Ví dụ: Maven deploy nhận HTTP 401

Giả sử pipeline phát hành một thư viện lên Maven hosted repository nhưng nhận HTTP 401. Bộ thông tin cần thu thập gồm:

- Phiên bản Nexus chính xác, node xử lý request, cách triển khai và phiên bản Maven/JDK của runner.
- Tên hosted repository đích, Maven coordinates, URL đã làm sạch và thời điểm deploy.
- Lệnh deploy hoặc bước pipeline đã chạy, phần cấu hình repository trong `pom.xml` và cấu hình server tương ứng trong `settings.xml` sau khi loại bỏ password/token.
- HTTP method, status code, request ID nếu có và thông báo lỗi nguyên văn đã làm sạch.
- Dòng tương ứng trong `request.log`, sự kiện hoặc exception cùng thời điểm trong `nexus.log`, và access/error log của reverse proxy nếu có.
- Danh tính dịch vụ đã được ẩn danh, role/privilege liên quan và xác nhận quyền deploy vào đúng repository.
- Kết quả đối chứng: cùng danh tính có truy cập được endpoint khác không; một tài khoản kiểm thử được cấp đúng quyền có tái hiện lỗi không; thao tác đọc artifact có thành công trong khi deploy thất bại không.

HTTP 401 thường chỉ ra vấn đề xác thực; HTTP 403 thường cho thấy yêu cầu đã bị từ chối do quyền hoặc chính sách. Tuy nhiên, cần đối chiếu log và cấu hình thực tế vì reverse proxy hoặc thành phần trung gian cũng có thể tạo hay chuyển tiếp mã phản hồi. Không kết luận nguyên nhân chỉ từ status code.

## 7. Đóng gói bằng chứng và bảo vệ dữ liệu

Tạo một thư mục sự cố có cấu trúc rõ ràng, chẳng hạn:

```text
incident-2026-11-30/
  incident-summary.md
  environment.txt
  reproduction-steps.md
  logs/
    nexus-node-1-nexus.log.redacted
    nexus-node-1-request.log.redacted
    reverse-proxy-error.log.redacted
  client/
    maven-output.redacted.txt
  manifest.txt
```

`manifest.txt` nên ghi tên file, nguồn/node, khoảng thời gian, múi giờ, kích thước, thời điểm thu thập và trạng thái đã làm sạch hay chưa. Nếu cần xác minh tính toàn vẹn của file, tạo checksum cho bản lưu trữ:

```bash
sha256sum logs/* client/* > checksums.sha256
```

Trên Windows có thể dùng:

```powershell
Get-FileHash .\logs\nexus-node-1-nexus.log.redacted -Algorithm SHA256
```

Chỉ chia sẻ gói bằng chứng qua hệ thống được tổ chức cho phép, giới hạn người nhận và thời hạn lưu. Không đưa log production, cấu hình có secret, database dump, heap dump hoặc artifact nội bộ lên dịch vụ công cộng để nhờ phân tích. Khi cần hỗ trợ bên ngoài, tạo bản đã làm sạch và xác nhận quyền chia sẻ trước.

## 8. Mẫu báo cáo sự cố

Có thể dùng mẫu sau cho ticket hoặc bàn giao giữa các ca trực:

```text
Mã sự cố:
Môi trường:
Thời điểm bắt đầu/kết thúc (ISO 8601, múi giờ):
Phạm vi ảnh hưởng:
Thay đổi gần đây:

Nexus Repository version/build:
Edition/license (nếu liên quan):
Cách triển khai và image/package digest:
Java runtime / OS:
Topology và node xử lý:
Repository name / format / type:
Storage hoặc remote proxy liên quan:
Client và phiên bản:

Thao tác gây lỗi:
Artifact hoặc đường dẫn:
HTTP method / status / duration:
Request ID hoặc correlation ID:
Kết quả mong đợi:
Kết quả thực tế:
Tần suất và bước tái hiện:

Log đã thu thập (tên file, node, khoảng thời gian):
Thành phần trung gian đã đối chiếu:
Thông tin đã làm sạch:
Checksum và vị trí lưu bằng chứng:
Các thay đổi/biện pháp đã thực hiện sau khi thu thập:
```

Trước khi chuyển ticket, kiểm tra rằng người nhận có thể xác định đúng phiên bản và node, biết chính xác request nào thất bại, đối chiếu được request với log cùng thời điểm và chạy lại được các bước trong môi trường phù hợp. Nếu thiếu một trong các dữ kiện này, ghi rõ phần chưa thu thập và lý do để người xử lý tiếp theo biết giới hạn của kết luận.

## Checklist trước khi bàn giao

- [ ] Đã ghi phiên bản Nexus đầy đủ, build và cách triển khai.
- [ ] Đã ghi runtime, hệ điều hành, topology và node xử lý request.
- [ ] Đã xác định repository, format, loại repository và artifact liên quan.
- [ ] Đã ghi client, phiên bản, thao tác, thời điểm và múi giờ.
- [ ] Đã tách biệt kết quả mong đợi với kết quả thực tế.
- [ ] Đã thu thập `request.log`, `nexus.log` và log của thành phần trung gian phù hợp.
- [ ] Đã đối chiếu request với log trong cùng khoảng thời gian.
- [ ] Đã viết các bước tái hiện và ghi nhận kết quả thử nghiệm đối chứng.
- [ ] Đã làm sạch secret/dữ liệu nhạy cảm và giới hạn nơi lưu, người truy cập.
- [ ] Đã lập manifest; checksum được tạo khi cần xác minh tính toàn vẹn.

Thông tin phiên bản, request và log có giá trị nhất khi chúng mô tả cùng một lần xảy ra lỗi. Giữ mốc thời gian thống nhất, xác định đúng node và bảo vệ dữ liệu nhạy cảm sẽ giúp nhóm vận hành rút ngắn quá trình khoanh vùng, tái hiện và xử lý sự cố Nexus Repository.
