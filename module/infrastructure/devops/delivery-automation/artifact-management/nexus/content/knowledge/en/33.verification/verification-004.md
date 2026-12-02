# Kiểm tra proxy khi cache trống, cache có dữ liệu và upstream mất kết nối

## Mục tiêu

Proxy repository trong Sonatype Nexus Repository nhận yêu cầu từ client, lấy component từ kho upstream khi cần và lưu nội dung đã tải để phục vụ những yêu cầu tiếp theo. Một proxy chỉ hoạt động đúng khi xử lý được cả lần tải đầu tiên, lần đọc lại dữ liệu đã cache và tình huống upstream tạm thời không truy cập được.

Sau bài này, người vận hành có thể:

- Tạo một phép thử có kiểm soát cho cache trống và xác nhận Nexus lấy được artifact từ upstream.
- Xác nhận artifact đã cache vẫn được phục vụ khi upstream mất kết nối và dữ liệu còn trong thời hạn cache.
- Phân biệt lỗi do cache miss, upstream outage, quyền truy cập, metadata và negative cache.
- Thu thập bằng chứng đủ để kết luận proxy hoạt động đúng và khôi phục môi trường sau thử nghiệm.

## Mô hình cần kiểm chứng

Trong luồng thông thường, client chỉ truy cập URL của proxy repository trên Nexus. Nexus mới là thành phần kết nối tới upstream. Vì vậy, khi thử nghiệm upstream mất kết nối, cần chặn kết nối từ máy chủ Nexus tới upstream; nếu chặn từ client tới Nexus thì phép thử đang đo lỗi đường truyền client, không đo khả năng phục vụ cache.

```mermaid
flowchart LR
    C[Client / curl / Maven] -->|GET artifact| N[Nexus proxy repository]
    N -->|Cache hit| B[(Blob và metadata đã cache)]
    N -->|Cache miss hoặc cần làm mới| U[Upstream repository]
    U -->|Artifact / metadata| N
    N -->|Lưu nội dung thành công| B
    N -->|Response| C
```

Ba trạng thái chính cần tách biệt:

| Trạng thái | Cache trong Nexus | Upstream | Điều cần xác nhận |
|---|---|---|---|
| Cache trống (cold cache) | Chưa có artifact đang thử | Có thể truy cập | Nexus tải artifact từ upstream và lưu vào cache |
| Cache có dữ liệu (warm cache) | Đã có đúng artifact | Có thể truy cập hoặc tạm mất kết nối | Nexus trả lại nội dung đã cache khi nội dung còn hợp lệ theo chính sách cache |
| Cache miss khi upstream lỗi | Chưa có artifact đang thử | Không thể truy cập | Nexus báo lỗi lấy nội dung mới; không tạo ra một artifact giả hoặc trả nhầm dữ liệu |

Cache của proxy repository nằm ở phía Nexus. Cache cục bộ của Maven, Gradle, Docker hoặc trình duyệt là một lớp khác. Nếu client lấy được artifact từ cache riêng, yêu cầu có thể không tới Nexus và kết quả sẽ không phản ánh trạng thái proxy. Dùng `curl` tải trực tiếp qua URL repository giúp phép thử đơn giản hơn; nếu dùng Maven, hãy dùng một local repository riêng cho mỗi lần chạy.

## Các loại cache ảnh hưởng đến kết quả

**Component content cache** chứa nội dung component đã tải từ upstream, chẳng hạn file POM, JAR hoặc checksum. Đây là dữ liệu chính cần kiểm tra trong phép thử artifact.

**Metadata cache** chứa thông tin mô tả phiên bản hoặc danh sách phiên bản. Với Maven, `maven-metadata.xml` có thể được làm mới theo chính sách metadata riêng. Vì vậy, một artifact JAR đã có trong cache không đồng nghĩa mọi yêu cầu metadata đều có thể hoàn tất khi upstream ngừng hoạt động. Bài kiểm tra nội dung nên gọi trực tiếp đường dẫn của một phiên bản cụ thể; bài kiểm tra metadata nên được ghi thành một ca riêng.

**Negative cache** ghi nhớ kết quả không tìm thấy từ upstream, thường là phản hồi 404. Nếu một artifact vừa được publish nhưng Nexus vẫn giữ kết quả không tìm thấy trước đó, yêu cầu có thể tiếp tục nhận 404 cho tới khi negative cache hết hạn hoặc được làm mới theo cơ chế quản trị của repository. Không dùng một đường dẫn từng trả 404 để đại diện cho ca upstream mất kết nối.

Các cấu hình cần ghi lại trước khi thử:

- Remote Storage URL và trạng thái truy cập của proxy repository.
- Maximum Component Age: thời gian Nexus xem component đã cache là còn mới trước khi cần kiểm tra lại upstream.
- Metadata Max Age: thời gian áp dụng cho metadata của repository.
- Negative Cache Enabled và thời gian lưu kết quả không tìm thấy, nếu được bật.
- Các tùy chọn kết nối như timeout, retry và tự động chặn remote khi upstream gặp lỗi, nếu phiên bản Nexus đang dùng cung cấp.

Chính sách và nhãn giao diện có thể khác theo phiên bản Nexus Repository và loại định dạng repository. Hãy ghi lại giá trị thực tế của repository được kiểm thử. Không mặc định rằng Nexus luôn phục vụ dữ liệu stale sau khi thời hạn cache hết; hành vi khi cache hết hạn và upstream lỗi phải được kiểm chứng theo cấu hình đang chạy.

## Chuẩn bị môi trường kiểm thử

Thực hiện trong môi trường kiểm thử hoặc trên một proxy repository riêng. Không xóa blob store hay làm sạch cache dùng chung của môi trường production để tạo trạng thái cold cache.

Chuẩn bị các điều kiện sau:

1. Một proxy repository đã cấu hình đúng Remote Storage URL và có quyền đọc upstream.
2. Một artifact đã biết chắc tồn tại ở upstream, dùng phiên bản cố định và đường dẫn trực tiếp. Ví dụ dưới đây dùng một POM Maven:

   `org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom`

3. Một artifact thứ hai cũng biết chắc tồn tại ở upstream nhưng chưa từng được yêu cầu qua proxy. Artifact thứ hai dùng cho ca cache miss khi upstream mất kết nối.
4. Khả năng quan sát log phía Nexus và, nếu có thể, log truy cập phía upstream hoặc log firewall để xác nhận kết nối thực sự.
5. Quyền kiểm soát đường kết nối từ Nexus tới upstream trong khoảng thời gian thử nghiệm. Chỉ áp dụng việc chặn kết nối trong môi trường được phép và có cách khôi phục rõ ràng.

Ghi lại URL, tên repository, tọa độ artifact, thời điểm thử và các giá trị cache policy. Xác nhận artifact thử nghiệm không nằm trong local cache của công cụ client. Với `curl`, không dùng proxy URL của một CDN hoặc mirror khác; URL phải trỏ thẳng tới proxy repository cần kiểm chứng.

### Gửi yêu cầu trực tiếp tới Nexus

Thay hostname và tên repository bằng giá trị của môi trường. Lệnh mẫu dùng GET và lưu response vào file để có thể kiểm tra checksum. Nếu repository yêu cầu xác thực, cung cấp thông tin qua biến môi trường hoặc cơ chế bảo mật phù hợp; không ghi mật khẩu thật vào tài liệu, script dùng chung hoặc lịch sử lệnh.

```bash
NEXUS_REPO_URL="https://nexus.example.com/repository/maven-central"
ARTIFACT_PATH="org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
ARTIFACT_URL="${NEXUS_REPO_URL}/${ARTIFACT_PATH}"

curl -sS -D response-headers.txt \
  -o artifact.pom \
  -w 'HTTP %{http_code}\n' \
  "$ARTIFACT_URL"

sha256sum artifact.pom
```

Đọc mã HTTP trước khi dùng file tải xuống để tính checksum. Nếu response là trang lỗi hoặc nội dung lỗi, file đó không phải artifact hợp lệ. Có thể dùng `Get-FileHash artifact.pom -Algorithm SHA256` trên PowerShell để tính SHA-256 trong môi trường Windows.

## Ca 1: Cache trống, upstream hoạt động

Mục đích của ca này là chứng minh Nexus có thể lấy một artifact chưa cache từ upstream và lưu lại để dùng cho yêu cầu sau.

**Thiết lập trạng thái cold cache:**

- Chọn một artifact tồn tại ở upstream nhưng chưa được tải qua proxy đang thử.
- Nếu không thể xác nhận lịch sử yêu cầu, tạo proxy repository kiểm thử mới hoặc chọn một phiên bản cố định chưa từng được truy cập qua proxy đó.
- Không chỉ xóa file trong local repository của Maven rồi kết luận cache Nexus đã trống. Hai cache này độc lập.
- Xác nhận Nexus có thể kết nối upstream từ chính máy chủ Nexus. Kiểm tra DNS, TLS certificate, firewall và thông tin xác thực remote nếu cần.

**Thực hiện:**

1. Gửi GET tới đúng đường dẫn artifact qua URL proxy repository.
2. Ghi lại mã HTTP, thời gian phản hồi, response headers và SHA-256 của file tải về.
3. Xác nhận component xuất hiện trong nội dung repository qua giao diện Browse hoặc API phù hợp với phiên bản Nexus.
4. Nếu có quyền quan sát upstream, kiểm tra log để xác nhận yêu cầu lấy artifact đã tới upstream.
5. Gửi lại GET cùng URL và tính lại SHA-256.

**Kết quả mong đợi:** yêu cầu đầu tiên trả về thành công, thường là HTTP 200; nội dung tải về là artifact hợp lệ và được cache. Yêu cầu lặp lại cũng trả về nội dung hợp lệ với SHA-256 giống lần đầu. Log phía upstream giúp xác nhận lần tải đầu đã đi qua remote. Không chỉ dựa vào thời gian phản hồi để kết luận cache hit, vì tốc độ mạng và trạng thái upstream có thể thay đổi.

Nếu lần đầu nhận 404, xác minh tọa độ và đường dẫn artifact trực tiếp ở upstream, sau đó kiểm tra negative cache. Nếu nhận 401 hoặc 403, kiểm tra quyền đọc của client và thông tin xác thực mà Nexus dùng để truy cập remote. Nếu gặp lỗi TLS, DNS hoặc timeout, kiểm tra kết nối từ máy chủ Nexus; việc client truy cập được URL Nexus không chứng minh Nexus truy cập được upstream.

## Ca 2: Cache có dữ liệu, upstream vẫn hoạt động

Ca này tạo mốc chuẩn cho một artifact đã được cache. Nó cũng giúp loại trừ trường hợp artifact ban đầu chưa được lưu thành công.

**Thực hiện:**

1. Dùng chính artifact đã tải thành công ở Ca 1.
2. Gửi lại GET qua cùng URL proxy repository.
3. Lưu response headers, mã HTTP, thời gian phản hồi và SHA-256.
4. So sánh checksum với kết quả ở Ca 1; kiểm tra log Nexus và log upstream nếu có.

**Kết quả mong đợi:** Nexus trả về nội dung hợp lệ và checksum không đổi. Khi component vẫn nằm trong thời hạn cache, yêu cầu có thể được phục vụ từ dữ liệu đã lưu mà không cần tải lại nội dung từ upstream. Nếu log cho thấy Nexus vẫn liên hệ upstream, kiểm tra Maximum Component Age, metadata được yêu cầu kèm theo và loại request đang thực hiện trước khi kết luận cache không hoạt động.

Không dùng việc một request nhanh hơn làm bằng chứng duy nhất cho cache hit. Bằng chứng tốt hơn là artifact đã xuất hiện trong repository, checksum giống nhau và log upstream không ghi nhận lần tải nội dung mới trong khoảng thử nghiệm.

## Ca 3: Cache có dữ liệu, upstream mất kết nối

Đây là phép thử quan trọng để xác nhận proxy có thể tiếp tục phục vụ artifact đã cache trong điều kiện remote tạm thời không sẵn sàng.

**Thiết lập:**

- Chọn artifact đã tải thành công và xác nhận đang có trong cache Nexus.
- Đảm bảo thời hạn cache của artifact chưa hết. Ghi lại Maximum Component Age và thời điểm tải thành công.
- Tạm thời chặn kết nối từ máy chủ Nexus tới upstream bằng firewall hoặc cơ chế cô lập được phê duyệt trong môi trường kiểm thử. Giữ nguyên đường truyền từ client tới Nexus.
- Nếu proxy có cơ chế tự động chặn remote sau lỗi kết nối, ghi lại trạng thái đó và hành vi phục hồi theo cấu hình.

**Thực hiện:**

1. Xác nhận client vẫn gọi được URL proxy repository trên Nexus.
2. Xác nhận Nexus không thể kết nối upstream bằng một phép kiểm tra kết nối độc lập hoặc bằng log lỗi kết nối. Không suy ra upstream đã mất kết nối chỉ từ một response của client.
3. Gửi GET đúng artifact đã cache.
4. Ghi lại mã HTTP, response headers và SHA-256.
5. So sánh checksum với kết quả trước khi chặn upstream.

**Kết quả mong đợi:** nếu artifact đã được cache đầy đủ và vẫn hợp lệ theo cache policy, Nexus trả về nội dung thành công với checksum không đổi dù upstream không truy cập được. Điều này chứng minh proxy đang phục vụ nội dung đã lưu. Kết quả có thể khác nếu cache đã hết hạn, request yêu cầu metadata cần làm mới, artifact chưa được cache đầy đủ hoặc chính sách repository yêu cầu kiểm tra remote. Không kết luận Nexus hỗ trợ stale-if-error cho mọi trường hợp chỉ từ một lần thử.

Nếu yêu cầu thất bại, kiểm tra theo thứ tự:

1. Đường dẫn có đúng artifact đã tải thành công ở Ca 1 hay không.
2. Artifact và các file cần thiết đã thực sự được cache hay chưa.
3. Maximum Component Age và Metadata Max Age có hết hạn hay không.
4. Client có đang yêu cầu metadata, checksum hoặc một phiên bản khác ngoài artifact đã cache hay không.
5. Proxy có đang ở trạng thái blocked hoặc có lỗi kết nối kéo dài theo cơ chế tự động chặn remote hay không.
6. Log Nexus cho biết lỗi đến từ upstream, quyền truy cập hay chính sách repository nào.

Khi ca này hoàn tất, khôi phục đường kết nối từ Nexus tới upstream ngay và xác nhận trạng thái remote trở lại bình thường.

## Ca 4: Cache miss, upstream mất kết nối

Ca này xác nhận Nexus không thể cung cấp một artifact mới khi cả cache lẫn upstream đều không có dữ liệu sẵn sàng.

**Thiết lập:**

- Chọn artifact thứ hai đã xác minh tồn tại ở upstream.
- Xác nhận artifact chưa từng được tải qua proxy đang thử. Tránh dùng một đường dẫn đã từng trả 404 vì negative cache có thể làm sai lệch kết quả.
- Giữ kết nối client tới Nexus, sau đó chặn kết nối từ Nexus tới upstream như Ca 3.

**Thực hiện:**

1. Gửi GET tới đường dẫn artifact thứ hai qua proxy.
2. Ghi lại mã HTTP, nội dung response và thời gian chờ.
3. Đối chiếu log Nexus để tìm lỗi DNS, timeout, TLS, kết nối bị từ chối hoặc remote bị đánh dấu blocked.
4. Kiểm tra log upstream hoặc firewall để xác nhận request không thể hoàn tất.

**Kết quả mong đợi:** yêu cầu không trả về artifact hợp lệ vì Nexus không có nội dung trong cache và không thể lấy nội dung từ upstream. Mã lỗi cụ thể phụ thuộc phiên bản, giao thức, loại lỗi và tầng phát sinh; có thể là một phản hồi 5xx hoặc lỗi kết nối/timeout ở client. Không coi một mã HTTP duy nhất là tiêu chí bắt buộc cho mọi môi trường.

Nếu nhận 404, trước hết xác minh artifact thật sự tồn tại ở upstream và đường dẫn chính xác. Một 404 có thể biểu thị artifact không tồn tại hoặc negative cache đang lưu kết quả cũ; nó không tự chứng minh upstream outage. Nếu nhận 401 hoặc 403, kiểm tra quyền và credential. Nếu nhận 5xx, dùng log để xác định lỗi có thực sự do remote không truy cập được hay do một thành phần khác.

## Ca 5: Khôi phục upstream và kiểm tra lại

Sau khi hoàn thành các ca lỗi, khôi phục firewall hoặc tuyến mạng về cấu hình ban đầu. Xác nhận Nexus có thể kết nối upstream, proxy repository không còn trạng thái blocked ngoài dự kiến và các credential/TLS setting vẫn hợp lệ.

Gửi lại yêu cầu cho artifact dùng ở Ca 4. Kết quả mong đợi là Nexus lấy được artifact từ upstream, trả về nội dung hợp lệ và lưu nó vào cache. Gửi thêm một GET để xác nhận nội dung tiếp tục được phục vụ. So sánh SHA-256 giữa các lần tải và ghi lại thời điểm phục hồi.

Nếu remote vẫn bị chặn sau khi mạng đã khôi phục, thực hiện thao tác unblock hoặc kiểm tra trạng thái remote theo hướng dẫn quản trị tương ứng với phiên bản Nexus đang chạy. Chỉ thực hiện sau khi đã xác nhận nguyên nhân kết nối được khắc phục; tránh lặp thao tác unblock trong khi upstream vẫn lỗi.

## Ma trận kết quả và cách đọc lỗi

| Ca kiểm thử | Trạng thái cache | Trạng thái upstream | Kết quả mong đợi | Bằng chứng chính |
|---|---|---|---|---|
| 1. Tải lần đầu | Trống | Hoạt động | Tải thành công, nội dung được cache | HTTP thành công, checksum, component trong repository, log upstream |
| 2. Đọc lại | Có dữ liệu | Hoạt động | Tải thành công, checksum không đổi | Checksum và log request/remote |
| 3. Đọc cache khi remote lỗi | Có dữ liệu còn hợp lệ | Mất kết nối | Tải thành công từ cache | Checksum không đổi, log xác nhận remote lỗi |
| 4. Tải mới khi remote lỗi | Trống | Mất kết nối | Không lấy được artifact | Response lỗi và log kết nối remote |
| 5. Sau khôi phục | Ban đầu trống ở artifact thử | Hoạt động trở lại | Tải thành công và cache được nội dung | HTTP thành công, checksum, log upstream |

Một số dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| 404 | Sai tọa độ/path, artifact không tồn tại, hoặc negative cache đang lưu kết quả cũ |
| 401 / 403 | Quyền đọc của client, quyền truy cập upstream hoặc credential remote |
| 5xx / timeout | Upstream không sẵn sàng, DNS, TLS, firewall, timeout hoặc remote bị tự động chặn; cần đọc log để xác định tầng lỗi |
| Artifact cũ hoặc checksum khác | Cùng một tọa độ bị thay nội dung, metadata chưa được làm mới, hoặc client đang lấy từ một nguồn khác; kiểm tra checksum và chính sách repository |
| Artifact đã cache vẫn lỗi khi remote mất kết nối | Cache hết hạn, cache chưa đầy đủ, metadata cần làm mới hoặc request không trùng đường dẫn đã cache |
| Artifact mới vẫn trả 404 sau khi upstream phục hồi | Kiểm tra negative cache và thời gian lưu kết quả not-found |

## Tiêu chí nghiệm thu

Đánh dấu phép kiểm chứng đạt khi có đủ bằng chứng cho các điểm sau:

- Ca cache trống: artifact tồn tại ở upstream được tải thành công qua Nexus và có thể đọc lại.
- Ca cache có dữ liệu: nội dung đọc lại có checksum trùng với lần tải đầu.
- Ca upstream mất kết nối: artifact đã cache và còn hợp lệ vẫn được phục vụ với checksum không đổi.
- Ca cache miss khi upstream lỗi: Nexus không trả về nội dung artifact chưa có trong cache; log thể hiện nguyên nhân remote không truy cập được.
- Ca khôi phục: Nexus tải thành công artifact mới sau khi upstream hoạt động trở lại.
- Kết quả phân biệt rõ 404/negative cache, lỗi xác thực, lỗi TLS/DNS và timeout.
- Đường mạng, trạng thái remote và mọi cấu hình tạm thời đã được khôi phục.

Lưu bằng chứng tối thiểu gồm tên proxy repository, Remote Storage URL (che thông tin nhạy cảm), cache policy, đường dẫn artifact, thời điểm từng ca, mã HTTP, SHA-256, log liên quan và kết luận đạt/không đạt. Không lưu token, mật khẩu hoặc thông tin xác thực trong ảnh chụp, log đính kèm hay báo cáo.

## Ví dụ ghi nhận kết quả

| Trường | Giá trị minh họa |
|---|---|
| Proxy repository | `maven-central-proxy-test` |
| Artifact | `org.apache.commons:commons-lang3:3.14.0` |
| Remote | `https://repo1.maven.org/maven2/` |
| Cache policy | Ghi giá trị Maximum Component Age và Metadata Max Age thực tế |
| Ca 1 | HTTP 200; SHA-256 = `A`; component xuất hiện trong repository |
| Ca 3 | Upstream bị chặn; HTTP 200; SHA-256 vẫn bằng `A` |
| Ca 4 | Artifact khác chưa cache; request thất bại; log ghi nhận remote timeout |
| Ca 5 | Khôi phục upstream; request thành công và artifact được cache |
| Kết luận | Đạt khi các kết quả thực tế đáp ứng tiêu chí nghiệm thu ở trên |

Các giá trị `A` và kết quả HTTP trong bảng chỉ minh họa cách ghi nhận, không phải kết quả của một lần chạy thực tế. Báo cáo vận hành phải thay bằng dữ liệu thu được từ môi trường đang kiểm thử.
