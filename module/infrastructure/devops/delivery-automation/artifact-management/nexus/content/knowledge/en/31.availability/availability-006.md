# Xử lý mất upstream mà không giả định mọi artifact đã được cache

Trong chuỗi build và phát hành, Sonatype Nexus Repository thường đứng giữa công cụ build và các kho artifact bên ngoài. Với proxy repository, Nexus lưu lại những nội dung đã được yêu cầu và tải thành công từ upstream. Cơ chế này giúp giảm tải cho upstream và giữ cho một phần phụ thuộc vẫn dùng được khi upstream gặp sự cố. Tuy nhiên, cache của proxy chỉ phản ánh những gì đã được truy cập và lưu thành công. Một artifact chưa từng được tải, một file phụ trợ còn thiếu hoặc metadata cần làm mới vẫn có thể khiến build thất bại.

Vì vậy, khi upstream mất kết nối, đội vận hành cần xác định chính xác phần nào đã có trong Nexus, phần nào chỉ có trong cache của máy build và phần nào vẫn phụ thuộc vào upstream. Mục tiêu là khôi phục hoặc duy trì các luồng build quan trọng bằng nguồn artifact đã được phê duyệt, đồng thời giữ nguyên tính toàn vẹn và khả năng truy vết của artifact.

## 1. Hiểu đúng ranh giới của proxy cache

Một luồng tải artifact thường đi qua các thành phần sau:

```mermaid
flowchart LR
    A[Máy build hoặc runtime] --> B[Nexus group repository]
    B --> C[Hosted repository]
    B --> D[Proxy repository]
    D --> E[Proxy cache trong Nexus]
    D -. cache miss hoặc cần làm mới .-> F[Upstream bên ngoài]
```

Hosted repository chứa artifact được tổ chức phát hành và quản lý trực tiếp. Proxy repository đại diện cho một nguồn từ xa, chẳng hạn Maven Central, npm registry hoặc Docker registry. Group repository cung cấp một URL chung để client truy cập nhiều repository thành viên theo cấu hình. Group giúp đơn giản hóa cấu hình client, nhưng bản thân group không biến các nguồn upstream thành một hệ thống dự phòng tự động. Thứ tự thành viên, quy tắc định tuyến và cách xử lý lỗi cần được kiểm tra trên phiên bản Nexus đang vận hành.

Khi client yêu cầu một đường dẫn qua proxy repository, Nexus có thể trả nội dung đã lưu trong cache. Nếu nội dung chưa có, Nexus cần truy cập upstream để lấy nội dung đó. Do vậy, việc một package, image hoặc component từng được sử dụng không chứng minh rằng toàn bộ dữ liệu cần cho một build khác đã sẵn sàng.

Một yêu cầu thực tế có thể cần nhiều phần độc lập:

- Maven cần POM, artifact chính, dependency bắc cầu, parent POM, plugin, extension và metadata liên quan.
- npm cần thông tin package và các tarball tương ứng với dependency trong lockfile. Metadata có trong cache không đồng nghĩa mọi tarball đã có.
- Docker cần manifest phù hợp với nền tảng, các manifest con nếu có và tất cả layer blob cần thiết. Có manifest không có nghĩa là mọi layer đều đã được tải.

Cache cũng có thể không đồng nhất giữa các phiên bản hoặc loại dữ liệu. Một số metadata có thời hạn làm mới riêng; proxy có thể phải kiểm tra upstream khi metadata hết hạn. Cấu hình tuổi tối đa của component, tuổi tối đa của metadata và negative cache ảnh hưởng đến cách Nexus làm mới hoặc ghi nhớ kết quả truy vấn. Các giá trị này cần được đánh giá theo mục tiêu cập nhật và khả năng chịu lỗi của từng repository.

## 2. Phân biệt ba lớp cache

Khi điều tra sự cố, hãy xác định artifact đang tồn tại ở lớp nào. Ba lớp sau độc lập với nhau và không thể thay thế cho nhau.

| Lớp | Nội dung được giữ | Khi upstream mất kết nối | Cách kiểm tra |
|---|---|---|---|
| Proxy cache trong Nexus | Nội dung đã được proxy tải và lưu thành công | Có thể phục vụ các nội dung đã có; yêu cầu cache miss vẫn cần upstream hoặc nguồn thay thế | Gửi yêu cầu qua URL proxy/group và đối chiếu log của Nexus |
| Cache của công cụ build | Dependency hoặc package đã tải về máy build, ví dụ local Maven repository hay npm cache | Có thể hỗ trợ build offline nếu cache phía client chứa đủ dependency và metadata cần thiết | Chạy build offline trên đúng máy hoặc worker đó |
| Image store của runtime | Image manifest và layer đã có trên máy hoặc node chạy container | Có thể khởi chạy image đã có; node mới hoặc image thiếu layer vẫn cần registry | Kiểm tra image trên từng node và thử chạy với chính sách không pull |

Ví dụ, một worker CI đã build thành công hôm qua có thể giữ đầy đủ dependency trong thư mục local Maven. Worker mới được tạo hôm nay không có cache đó và phải hỏi Nexus. Nếu Nexus proxy cũng chưa từng tải một plugin Maven cần thiết, build trên worker mới sẽ thất bại khi upstream ngừng hoạt động. Kết quả build thành công trên worker cũ vì thế không chứng minh hệ thống có thể tạo build sạch trong thời gian mất upstream.

Tương tự, Docker image có thể đang chạy trên một node nhưng chưa tồn tại trên node vừa được mở rộng. Image store của node cũ không phải là cache dùng chung của Nexus hay của toàn bộ cluster.

## 3. Nhận diện loại lỗi trước khi xử lý

Một lỗi tải artifact không tự động có nghĩa là upstream đang ngừng hoạt động. Cần phân biệt lỗi tại Nexus, lỗi kết nối upstream, lỗi quyền truy cập và trường hợp artifact thực sự không tồn tại.

| Dấu hiệu | Khả năng cần kiểm tra | Hướng xác minh |
|---|---|---|
| Không truy cập được URL Nexus, nhiều repository cùng lỗi | Nexus, reverse proxy, DNS nội bộ, mạng hoặc xác thực client | Kiểm tra health của dịch vụ, log truy cập và một hosted repository đã biết |
| Artifact đã cache tải được nhưng artifact khác thất bại | Cache miss, thiếu metadata hoặc dependency chưa từng được tải | Ghi lại tọa độ/path chính xác và kiểm tra log của proxy repository tương ứng |
| Timeout, lỗi kết nối, TLS hoặc DNS khi proxy truy cập nguồn từ xa | Upstream hoặc đường mạng từ máy Nexus đến upstream | Kiểm tra DNS, chứng thư, firewall, proxy mạng, rate limit và trạng thái nhà cung cấp |
| HTTP 401 hoặc 403 | Credential, token, quyền truy cập hoặc chính sách upstream/Nexus | Xác định lớp phát sinh phản hồi và kiểm tra cấu hình tài khoản, quyền đọc |
| HTTP 404 | Artifact không tồn tại, sai path/version hoặc kết quả không tìm thấy đã được negative cache | Đối chiếu tọa độ và nguồn chính thức; kiểm tra negative cache của proxy |
| HTTP 5xx | Nexus, gateway hoặc upstream trả lỗi máy chủ | Đối chiếu response, thời điểm và log ở từng lớp |

Không kết luận chỉ từ mã HTTP phía client. Một response 404 có thể là artifact không tồn tại hoặc kết quả cũ được ghi nhớ; một response 5xx có thể phát sinh ở Nexus, gateway hay upstream. Log của Nexus và phép thử trực tiếp đến upstream từ môi trường mạng của máy chủ Nexus giúp xác định vị trí lỗi.

## 4. Quy trình xử lý khi upstream ngừng hoạt động

### Bước 1: Xác nhận phạm vi sự cố

Ghi nhận thời điểm bắt đầu, upstream bị ảnh hưởng, repository proxy liên quan, định dạng artifact và các pipeline đang lỗi. Xác minh Nexus vẫn phục vụ được bằng cách gọi một hosted repository hoặc một artifact đã biết chắc có trong proxy cache. Nếu cả hosted repository cũng không truy cập được, hãy xử lý sự cố dịch vụ Nexus hoặc đường truy cập nội bộ trước.

Kiểm tra từ chính máy chủ Nexus hoặc môi trường mạng tương đương. Một phép thử DNS hay HTTPS từ máy trạm quản trị không chứng minh máy chủ Nexus có cùng đường mạng, chứng thư và quyền truy cập. Khi kiểm tra endpoint artifact, nên dùng một đường dẫn GET nhỏ đã biết; một số upstream không xử lý HEAD giống GET.

### Bước 2: Thu thập artifact cụ thể đang thiếu

Lấy thông tin từ log build hoặc request log:

- Maven: groupId, artifactId, version, classifier, extension và URL repository.
- npm: tên package, phiên bản, URL tarball được lockfile tham chiếu và integrity nếu có.
- Docker: registry, repository, tag hoặc digest, kiến trúc/nền tảng của node và lỗi manifest hay blob.

Mở rộng danh sách ra toàn bộ dependency cần thiết để hoàn thành công việc. Đừng chỉ kiểm tra artifact đầu tiên xuất hiện trong log. Một build có thể tải được dependency trực tiếp nhưng thất bại ở parent POM, plugin, dependency bắc cầu hoặc một layer image.

### Bước 3: Kiểm tra cache qua đúng repository URL

Thử truy cập artifact qua URL group mà client đang sử dụng. Nếu cần khoanh vùng, thử trực tiếp URL của proxy repository tương ứng bằng quyền đọc đã được cấp. Ghi nhận kết quả, thời gian phản hồi và request ID hoặc thông tin tương quan trong log nếu có.

So sánh một artifact đã biết có trong cache với artifact đang thất bại. Nếu artifact đã biết vẫn được trả về trong khi yêu cầu mới không thành công, đây là dấu hiệu của cache miss hoặc thiếu một thành phần phụ trợ. Nếu cả hai cùng thất bại, quay lại kiểm tra dịch vụ Nexus, group membership, quyền truy cập và đường đi nội bộ.

Không xóa toàn bộ proxy cache trong lúc điều tra. Xóa cache có thể làm mất những nội dung vẫn đang phục vụ được và khiến nhiều request chuyển thành cache miss cùng lúc.

### Bước 4: Chọn nguồn thay thế đã được phê duyệt

Ưu tiên theo thứ tự phù hợp với chính sách của tổ chức:

1. Artifact đã được lưu trong hosted repository nội bộ và có thể xác minh checksum hoặc digest.
2. Một repository nội bộ dự phòng đã được cấu hình, đồng bộ và kiểm thử trước sự cố.
3. Một nguồn upstream dự phòng thông qua endpoint HA hoặc cơ chế chuyển hướng mạng đã được vận hành và kiểm soát.
4. Trì hoãn build hoặc phát hành nếu không có nguồn đáng tin cậy cho artifact bắt buộc.

Không tự ý đổi build sang tải trực tiếp từ một registry công cộng khác hoặc bỏ qua Nexus. Việc đó có thể bỏ qua kiểm soát quyền, quét bảo mật, lưu vết và chính sách nguồn artifact. Nếu phải thay đổi remote URL hoặc cấu hình group, hãy ghi lại thay đổi, phạm vi ảnh hưởng và cách hoàn tác.

### Bước 5: Giới hạn tác động lên pipeline

Phân loại pipeline theo mức độ quan trọng và tập dependency. Cho phép các pipeline chỉ cần artifact đã có tiếp tục chạy nếu đã kiểm chứng; tạm dừng pipeline phụ thuộc vào artifact chưa có nguồn thay thế. Với worker CI mới, không giả định cache cục bộ được chia sẻ với worker cũ.

Nếu dùng chế độ offline của công cụ build, hãy áp dụng trên worker có cache đầy đủ và lưu lại kết quả. Chế độ offline của client chỉ ngăn client truy cập mạng; nó không yêu cầu Nexus phục vụ từ cache và cũng không làm đầy cache Nexus. Đây là hai thao tác khác nhau.

### Bước 6: Khôi phục và xác minh sau sự cố

Sau khi upstream hoạt động trở lại, kiểm tra DNS, TLS, xác thực và tải một artifact đã biết qua proxy. Nếu trước đó có kết quả 404 được negative cache, xem xét làm mới cache âm có mục tiêu theo hướng dẫn của phiên bản Nexus đang dùng. Chỉ thực hiện sau khi đã xác minh artifact tồn tại ở upstream.

Chạy lại pipeline lỗi trên worker sạch hoặc môi trường thử nghiệm có cache client rỗng, nhưng vẫn truy cập Nexus. Cách thử này cho biết proxy cache có đủ dữ liệu cho luồng build hay không. So sánh checksum hoặc digest với lockfile, metadata phát hành hoặc nguồn artifact đã được phê duyệt. Cuối cùng, ghi nhận artifact còn thiếu, nguyên nhân và hành động phòng ngừa.

## 5. Những điểm cần kiểm tra theo định dạng repository

### Maven

Maven có thể cần nhiều thành phần hơn file JAR chính. Parent POM, dependency bắc cầu, BOM, Maven plugin, build extension và metadata đều có thể là yêu cầu riêng. Một POM đã cache nhưng một dependency hoặc plugin chưa cache vẫn khiến build thất bại.

Với release, ưu tiên phiên bản bất biến và tọa độ rõ ràng. Với snapshot, metadata có thể thay đổi theo thời gian và cần được cập nhật; do đó snapshot khó dự đoán hơn trong thời gian upstream mất kết nối. Khi thiết kế quy trình phát hành quan trọng, nên hạn chế phụ thuộc vào snapshot bên ngoài.

Lệnh sau chỉ yêu cầu Maven sử dụng local repository trên máy đang chạy:

```bash
mvn -o -f pom.xml verify
```

Lệnh này không kiểm tra proxy cache của Nexus. Nếu local repository thiếu plugin, POM hoặc dependency, build vẫn thất bại. Ngược lại, khi cần kiểm chứng Nexus, hãy dùng một local repository Maven mới trong môi trường thử nghiệm và cấu hình Maven truy cập group URL nội bộ. Khi upstream bị cô lập có kiểm soát, build thành công cho thấy các yêu cầu của lần build đó đã được đáp ứng từ Nexus hoặc hosted repository.

### npm

Lockfile giúp cố định phiên bản và thường ghi lại thông tin cần thiết để lấy package, nhưng không tự mang nội dung tarball vào máy build. Metadata package và tarball là những nội dung riêng; cache được metadata không chứng minh tarball đã có trong Nexus.

Lệnh `npm ci --offline` dùng cache của npm trên máy chạy lệnh. Nó không yêu cầu Nexus proxy trả artifact từ cache. Một worker CI mới với npm cache rỗng có thể thất bại dù worker trước đó đã cài package thành công.

Để kiểm chứng khả năng phục vụ của Nexus, chạy `npm ci` trên worker sạch với registry được cấu hình về Nexus group. Kiểm tra log request để xác nhận tarball được lấy từ Nexus. Dùng lockfile được quản lý trong mã nguồn và kiểm tra integrity; không thay package hoặc phiên bản trong lúc ứng phó sự cố nếu chưa có quy trình phê duyệt.

### Docker registry

Docker pull có thể cần manifest, manifest theo kiến trúc và nhiều layer blob. Một image tag đã được truy cập trước đây chưa chắc đã có đủ dữ liệu cho kiến trúc khác hoặc digest khác. Một node có image local cũng không chứng minh các node còn lại có image đó.

Nên pin image phát hành bằng digest khi yêu cầu khả năng tái lập. Trước khi mở rộng node hoặc triển khai workload quan trọng, kiểm tra image có trên từng node hoặc kiểm tra khả năng pull qua Docker proxy của Nexus. Khi cần chạy tạm bằng image đã có, hãy xác minh đúng repository và digest trên node đó; không dựa vào tag có thể trỏ sang nội dung khác sau này.

## 6. Thiết kế để chịu được cache miss

### Lập danh mục dependency thiết yếu

Xác định các luồng build, phát hành và runtime quan trọng, sau đó lập danh sách đầy đủ dependency của chúng. Danh sách nên bao gồm plugin và công cụ build, package bắc cầu, image nền, image theo kiến trúc, file metadata và artifact do nội bộ phát hành. Lưu lockfile, tọa độ, phiên bản và digest ở nơi có kiểm soát phiên bản.

Danh mục này giúp đội vận hành biết cần chuẩn bị những gì trước một đợt bảo trì upstream hoặc một sự cố diện rộng. Chỉ ghi tên dependency trực tiếp sẽ bỏ sót các thành phần được tải gián tiếp trong quá trình build.

### Làm nóng cache bằng luồng build đại diện

Tạo job định kỳ truy cập các dependency thiết yếu thông qua Nexus group URL. Job cần chạy những luồng build đại diện và các nền tảng Docker thực sự được sử dụng. Một script chỉ tải một vài artifact phổ biến không đủ để chứng minh cache đã hoàn chỉnh.

Định kỳ kiểm chứng trên worker sạch, có cache client rỗng. Trong môi trường thử nghiệm, chặn có kiểm soát đường truy cập từ Nexus đến upstream nhưng vẫn cho phép client truy cập Nexus. Nếu build thất bại, bổ sung dependency còn thiếu và chạy lại bài kiểm chứng. Không thực hiện thử nghiệm chặn mạng này trên môi trường sản xuất đang phục vụ người dùng.

### Lưu trữ artifact nội bộ quan trọng

Với artifact do tổ chức tạo ra hoặc cần cho phát hành khẩn cấp, hãy lưu phiên bản đã được phê duyệt trong hosted repository. Xác minh checksum hoặc digest và duy trì bản sao lưu theo chính sách. Proxy cache giúp tăng khả năng sẵn sàng cho nội dung bên ngoài đã được truy cập; nó không thay thế kho lưu trữ có chủ đích cho artifact quan trọng.

Đối với dependency bên ngoài không thể tái tạo hoặc có yêu cầu pháp lý, bảo mật hay vận hành đặc biệt, cân nhắc lưu một bản đã được phê duyệt trong kho nội bộ. Quy trình nhập phải giữ lại nguồn, phiên bản, checksum/digest và kết quả kiểm tra bảo mật.

### Chuẩn bị dự phòng upstream có kiểm soát

Nếu upstream là điểm lỗi đơn, đánh giá endpoint dự phòng, mirror chính thức hoặc lớp load balancer có health check. Xác minh rằng endpoint thay thế cung cấp cùng nội dung, metadata, quyền truy cập và chính sách TLS. Kiểm tra cách Nexus xử lý timeout, lỗi kết nối và chuyển đổi endpoint trên đúng phiên bản đang chạy.

Không coi việc thêm hai proxy repository vào một group là bằng chứng tự động có failover. Group giải quyết việc hợp nhất repository; hành vi khi một thành viên lỗi còn phụ thuộc cấu hình và cách Nexus xử lý request. Hãy thử tình huống lỗi thật trong môi trường staging trước khi dựa vào cấu hình đó trong production.

### Theo dõi cache và upstream

Theo dõi tỷ lệ request thành công/thất bại, độ trễ, timeout, lỗi xác thực, lỗi TLS và lỗi truy cập upstream. Kết hợp log Nexus với log CI để xác định artifact nào thường xuyên gây cache miss. Đặt cảnh báo cho upstream quan trọng và theo dõi dung lượng lưu trữ, tác vụ cleanup cũng như các thay đổi cấu hình repository.

Các thiết lập tuổi tối đa của component và metadata điều khiển thời điểm kiểm tra lại nội dung từ xa; chúng không phải cam kết rằng mọi artifact sẽ luôn được giữ trong cache. Xem xét riêng chính sách cleanup, retention và dung lượng đĩa. Không tăng thời gian cache một cách tùy tiện để che giấu sự cố cập nhật, vì metadata cũ có thể dẫn đến kết quả build không mong muốn.

## 7. Những thao tác dễ làm sự cố nặng hơn

- Xóa hoặc làm sạch toàn bộ proxy cache khi upstream đang lỗi, khiến các request tiếp theo trở thành cache miss.
- Cho rằng build thành công trên worker cũ chứng minh worker mới cũng build được.
- Chỉ kiểm tra artifact chính mà bỏ qua parent POM, plugin, tarball, metadata hoặc Docker layer.
- Dùng `--offline` hoặc chế độ offline của Maven/npm rồi kết luận Nexus đã có đủ cache.
- Chuyển sang registry công cộng không được phê duyệt hoặc thay đổi repository URL mà không lưu vết.
- Dùng tag Docker có thể thay đổi khi quy trình yêu cầu nội dung bất biến; bỏ qua digest và kiến trúc image.
- Xem việc thêm proxy member vào group như cơ chế dự phòng đã được xác minh.
- Tắt kiểm tra TLS, bỏ qua checksum hoặc chấp nhận artifact không rõ nguồn chỉ để làm build chạy lại.

## 8. Diễn tập và tiêu chí sẵn sàng

Một bài diễn tập phù hợp nên mô phỏng upstream ngừng truy cập trong môi trường staging, với một tập dependency đã biết gồm cả artifact có cache và artifact chưa cache. Chạy thử trên worker có cache cục bộ và worker sạch để quan sát khác biệt. Ghi lại artifact nào vẫn tải được, artifact nào thất bại, response của Nexus, log liên quan và thời gian cần để chuyển sang nguồn thay thế.

Hệ thống chỉ nên được xem là sẵn sàng cho kịch bản mất upstream khi đội vận hành có thể trả lời rõ các câu hỏi sau:

- Những pipeline và workload nào phải tiếp tục hoạt động trong thời gian upstream gián đoạn?
- Dependency đầy đủ của chúng đã được liệt kê và kiểm chứng trên worker sạch chưa?
- Artifact quan trọng nào đã được lưu trong hosted repository hoặc kho dự phòng?
- Có thể phân biệt cache hit, cache miss, lỗi quyền và lỗi kết nối từ log hay không?
- Nguồn thay thế có cùng nội dung và được kiểm soát bằng checksum hoặc digest không?
- Ai có quyền chuyển endpoint, thay đổi group hoặc làm mới negative cache, và cách hoàn tác là gì?
- Sau khi upstream phục hồi, quy trình xác minh và chạy lại pipeline được thực hiện như thế nào?

Diễn tập định kỳ giúp phát hiện khoảng trống trước khi xảy ra sự cố thật. Sau mỗi lần diễn tập hoặc gián đoạn thực tế, cập nhật danh mục dependency, job làm nóng cache, cấu hình repository và runbook theo những gì đã quan sát được. Khả năng chịu lỗi của Nexus phụ thuộc vào việc tổ chức biết chính xác artifact nào đã sẵn sàng, artifact nào còn phụ thuộc upstream và cách cung cấp nguồn thay thế có thể kiểm chứng.
