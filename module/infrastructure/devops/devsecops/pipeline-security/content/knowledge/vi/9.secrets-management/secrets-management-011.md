# Quy trình xử lý bí mật đã lộ trước khi làm sạch bản sao và lịch sử

Khi một secret xuất hiện trong Git, log, image runner hoặc artifact, việc đầu tiên là ngăn credential đó tiếp tục được sử dụng. Xóa file khỏi nhánh hiện tại hoặc viết lại lịch sử Git không thu hồi quyền mà secret đang đại diện. Trong thời gian bản sao còn tồn tại, người có được bản sao vẫn có thể thử sử dụng credential nếu nó còn hiệu lực. Vì vậy, quy trình ứng phó phải ưu tiên thu hồi hoặc xoay vòng secret, giới hạn tác động của pipeline và hệ thống đích, sau đó mới làm sạch các bản sao và lịch sử.

Secret có thể là mật khẩu, access key, token, private key ký artifact, khóa SSH, chứng thư máy khách hoặc connection string. Mỗi loại có cơ chế thu hồi khác nhau. Một token có thể bị vô hiệu hóa ngay tại dịch vụ cấp; một private key ký có thể cần thay cặp khóa, cập nhật trust store và đánh giá lại chữ ký đã phát hành; một mật khẩu dùng chung có thể yêu cầu đổi ở hệ thống đích và cập nhật mọi consumer. Không có một thao tác xóa duy nhất nào giải quyết được mọi trường hợp.

Bài học này trình bày cách xử lý sự cố theo thứ tự ưu tiên: xác định loại secret và phạm vi, thu hồi hoặc thay thế credential, cô lập pipeline và tài nguyên liên quan, kiểm tra dấu hiệu lạm dụng, làm sạch Git/image/artifact/log/backup, xác minh sau xử lý và ngăn tái diễn. Mục tiêu là giảm nhanh khả năng sử dụng credential bị lộ, đồng thời bảo toàn bằng chứng đủ để điều tra.

## 1. Hiểu sự cố secret exposure

Secret exposure xảy ra khi một giá trị có thể cấp quyền hoặc tiết lộ dữ liệu nhạy cảm bị đưa đến nơi không được phép truy cập. Sự cố có thể do commit nhầm, log debug, image layer, artifact đóng gói quá rộng, cache dùng chung, file tạm còn sót hoặc quyền đọc quá rộng. Không cần có bằng chứng kẻ tấn công đã sử dụng credential mới được coi là sự cố: việc secret nằm trong một bản sao ngoài phạm vi kiểm soát đã đủ để bắt đầu đánh giá và giảm thiểu.

Phân biệt ba trạng thái giúp điều phối xử lý:

| Trạng thái | Mô tả | Hành động ưu tiên |
|---|---|---|
| Nghi ngờ lộ | Có dấu hiệu secret xuất hiện nhưng chưa xác nhận giá trị là credential thật hoặc chưa biết phạm vi | Bảo toàn bằng chứng, xác minh loại dữ liệu an toàn và chuẩn bị thu hồi |
| Đã xác nhận lộ | Credential thật xuất hiện ở vị trí không được phép hoặc người không phù hợp có thể truy cập | Thu hồi/xoay vòng, giới hạn quyền và cô lập bản sao |
| Có dấu hiệu bị lạm dụng | Log hoặc hệ thống đích cho thấy credential được dùng ngoài dự kiến | Xử lý như sự cố truy cập trái phép; mở rộng điều tra và ứng phó hệ thống đích |

Không trì hoãn thu hồi chỉ để hoàn tất phân tích mọi bản sao. Có thể điều tra song song, nhưng credential có quyền cao, thời hạn dài hoặc phạm vi truy cập rộng cần được vô hiệu hóa sớm. Nếu việc thu hồi ngay có nguy cơ làm gián đoạn hệ thống quan trọng, chủ sở hữu dịch vụ cần chọn phương án thay thế có kiểm soát: tạo credential mới, chuyển consumer sang credential mới rồi thu hồi credential cũ trong thời gian ngắn đã định. Ngoại lệ phải có người chịu trách nhiệm và thời điểm kết thúc.

## 2. Thứ tự xử lý: credential trước, bản sao sau

Một file bị xóa khỏi repository vẫn có thể nằm trong commit cũ, fork, clone, mirror, backup hoặc cache. Một image mới không chứa secret vẫn không loại bỏ layer cũ đã được đẩy lên registry. Một artifact bị xóa khỏi trang tải xuống có thể còn trong object storage, bản tải của người dùng hoặc bản sao backup. Do đó, làm sạch dữ liệu là bước cần thiết nhưng không làm credential cũ mất hiệu lực.

Thứ tự ưu tiên thường là:

1. Xác định secret, hệ thống đích, chủ sở hữu và quyền có thể bị ảnh hưởng.
2. Thu hồi hoặc xoay vòng credential, hoặc triển khai credential thay thế có phạm vi hẹp rồi thu hồi bản cũ.
3. Dừng hoặc giới hạn job có thể tiếp tục phát tán secret; ngăn artifact bị ảnh hưởng được phát hành hay triển khai.
4. Kiểm tra log truy cập và hoạt động bất thường ở hệ thống đích.
5. Lập danh sách tất cả bản sao và nơi lưu, sau đó làm sạch theo thứ tự rủi ro.
6. Xác minh bản sao đã được xử lý, credential cũ không còn dùng được và pipeline đã hoạt động bằng credential mới.
7. Rà soát nguyên nhân gốc và bổ sung kiểm soát để tránh tái diễn.

```mermaid
flowchart TD
    A[Phát hiện secret có thể bị lộ] --> B[Xác định loại secret và hệ thống đích]
    B --> C{Credential có thể bị sử dụng?}
    C -- Có hoặc chưa rõ --> D[Thu hồi hoặc xoay vòng ngay]
    C -- Không --> E[Xác minh bằng chứng và phạm vi]
    E --> D
    D --> F[Cô lập pipeline và artifact liên quan]
    F --> G[Kiểm tra log và dấu hiệu lạm dụng]
    G --> H[Lập danh sách bản sao]
    H --> I[Làm sạch Git, image, artifact, cache và log]
    I --> J[Xác minh credential cũ vô hiệu và bản sao đã xử lý]
    J --> K[Khôi phục pipeline và cải tiến kiểm soát]
```

Sơ đồ là luồng tổng quát. Với khóa ký, chứng thư hoặc credential có phụ thuộc rộng, cần thêm bước đánh giá chữ ký, chuỗi tin cậy và consumer trước khi công bố artifact mới. Với sự cố có dấu hiệu bị lạm dụng, mở rộng nhánh điều tra hệ thống đích ngay sau bước thu hồi.

## 3. Xác định loại secret và phạm vi ảnh hưởng

Trước khi thay đổi hệ thống, hãy ghi nhận đủ thông tin để chọn đúng thao tác thu hồi. Không sao chép giá trị secret vào ticket, chat, log điều tra hoặc báo cáo. Dùng tên secret, ID credential, fingerprint, key ID, phần nhận diện đã che hoặc vị trí xuất hiện.

Thông tin tối thiểu cần thu thập:

- Loại credential: token, password, API key, private key, chứng thư, cookie hay connection string.
- Hệ thống phát hành và hệ thống đích chấp nhận credential.
- Chủ sở hữu kỹ thuật và nhóm chịu trách nhiệm thu hồi.
- Quyền của credential: đọc, ghi, ký, triển khai, quản trị hay truy cập dữ liệu.
- Thời điểm có thể bắt đầu lộ, thời điểm phát hiện và thời hạn credential.
- Repository, commit, branch, tag, workflow, run ID hoặc job liên quan.
- Vị trí phát hiện: Git history, log, image, artifact, cache, file tạm hay backup.
- Các bản phát hành, môi trường hoặc dịch vụ có thể đã sử dụng credential.

Phạm vi cần được đánh giá theo cả quyền và khả năng truy cập. Một token chỉ đọc một package có thể ít tác động hơn key có quyền quản trị cloud, nhưng vẫn có thể làm lộ mã nguồn hoặc package riêng tư. Một khóa ký có thể không đọc được dữ liệu nhưng có thể tạo chữ ký khiến artifact giả được tin cậy. Không đánh giá mức độ nghiêm trọng chỉ dựa trên tên hoặc thời hạn token.

Nếu chưa biết credential thuộc hệ thống nào, tìm bằng metadata an toàn: tên biến, đường dẫn file, issuer, key ID, hostname hoặc tên secret manager. Tránh gửi giá trị lên dịch vụ kiểm tra bên ngoài. Nếu cần xác minh một giá trị, dùng công cụ hoặc quy trình nội bộ được phê duyệt để không tạo thêm bản sao.

## 4. Ưu tiên thu hồi hoặc xoay vòng theo loại credential

Mỗi loại secret có quy trình thu hồi riêng. Bảng sau là hướng dẫn tổng quát; thao tác cụ thể cần theo hệ thống phát hành credential.

| Loại secret | Hành động ưu tiên | Kiểm tra sau thu hồi |
|---|---|---|
| API token hoặc access token | Revoke token/session; nếu không hỗ trợ, vô hiệu hóa client/key hoặc giảm quyền rồi thay thế | Yêu cầu cũ bị từ chối; token mới chỉ có scope/resource cần thiết |
| Cloud access key | Vô hiệu hóa key cũ; chuyển workload sang role hoặc key mới ngắn hạn | Không còn hoạt động dùng key cũ; role mới có quyền hẹp |
| Password hoặc database credential | Đổi mật khẩu, cập nhật secret manager và connection pool/consumer | Đăng nhập bằng mật khẩu cũ thất bại; consumer hợp lệ kết nối bằng giá trị mới |
| SSH private key | Gỡ public key tương ứng khỏi `authorized_keys` hoặc hệ thống tin cậy; tạo cặp khóa mới | Key cũ không xác thực được ở mọi host liên quan |
| TLS/client certificate | Thu hồi chứng thư hoặc thay cặp khóa/chứng thư; cập nhật trust và consumer | Chứng thư cũ bị từ chối theo chính sách và chứng thư mới hoạt động |
| Private signing key | Ngừng sử dụng khóa, thay khóa trong KMS/HSM, cập nhật verifier/trust policy và đánh giá artifact đã ký | Chỉ signer mới được chấp nhận; artifact cũ được phân loại rõ |
| Cookie/session token | Vô hiệu hóa session hoặc signing key theo khả năng của dịch vụ; buộc đăng nhập lại khi cần | Session cũ không còn được chấp nhận |
| Package registry token | Revoke token, tạo token đọc/ghi riêng theo repository | Token cũ bị từ chối; pipeline chỉ truy cập namespace được phép |

Nếu hệ thống không hỗ trợ thu hồi riêng lẻ, có thể cần vô hiệu hóa client, đổi khóa ký hoặc thay đổi policy chấp nhận. Đánh giá tác động đến consumer hợp lệ và thực hiện chuyển đổi có kiểm soát, nhưng đặt thời hạn ngắn cho khoảng chuyển tiếp. Không để credential cũ và mới cùng có quyền rộng vô thời hạn.

## 5. Xử lý ngay trong pipeline đang chạy

Sau khi xác nhận secret có thể bị lộ, cần ngăn các job tiếp tục sử dụng hoặc phát tán nó. Tùy tình huống, hành động có thể gồm tạm dừng workflow phát hành, vô hiệu hóa secret mapping, khóa quyền ghi registry, hủy run đang chờ, dừng runner hoặc cách ly artifact.

Các điểm cần kiểm tra:

- Job đang chạy có đang giữ secret trong biến môi trường, file tạm hoặc process không?
- Job khác có thể nhận secret qua output, cache, workspace hoặc artifact không?
- Workflow nào có quyền truy cập secret đó, kể cả workflow dùng chung hoặc scheduled job?
- Có bản build hoặc deploy nào đang chờ sử dụng artifact bị ảnh hưởng không?
- Runner nào được tạo từ image chứa secret hoặc đã chạy job có thể làm lộ secret?
- Registry có cho phép ghi đè tag hoặc tải artifact bị ảnh hưởng không?

Hủy job có thể ngăn một số thao tác tiếp theo nhưng không bảo đảm credential đã biến mất khỏi process, log hoặc filesystem. Vì vậy, cần thu hồi credential ở hệ thống đích và kiểm tra các bản sao. Với runner tự quản lý, có thể cần cô lập máy hoặc hủy runner để ngăn truy cập tiếp, đồng thời bảo toàn log và metadata cần điều tra.

Không xóa ngay mọi workspace hoặc runner trước khi xác định bằng chứng cần giữ. Nếu nghi ngờ máy bị xâm nhập, ưu tiên cô lập khỏi mạng, ghi nhận ID máy, image, run và thời điểm; việc thu thập pháp chứng nên theo quy trình của tổ chức. Bảo toàn bằng chứng không được làm chậm việc thu hồi credential có thể bị sử dụng.

## 6. Kiểm tra dấu hiệu credential đã bị sử dụng

Việc secret xuất hiện ở nơi không được phép không chứng minh chắc chắn đã có truy cập trái phép, nhưng cũng không thể giả định chưa bị sử dụng. Sau khi thu hồi hoặc trong lúc chuyển đổi credential, kiểm tra log của hệ thống đích trong khoảng thời gian từ lúc có thể lộ đến lúc credential bị vô hiệu.

Tìm các dấu hiệu:

- Đăng nhập từ địa chỉ IP, vùng địa lý, thiết bị hoặc user agent bất thường.
- API call ngoài khung giờ, repository, namespace hoặc môi trường thông thường.
- Tạo token mới, thay đổi quyền, thêm key, thay đổi policy hoặc tạo principal khác.
- Đọc hàng loạt package, artifact, object hoặc dữ liệu không liên quan đến nhiệm vụ.
- Ghi đè tag, xóa package, publish artifact lạ hoặc thay đổi cấu hình release.
- Triển khai ngoài lịch, thay đổi manifest hoặc cập nhật tài nguyên không có phê duyệt.
- Sử dụng credential cũ sau khi job được cho là đã kết thúc.

Liên kết log hệ thống đích với run ID, workflow, actor, subject, principal, session ID và artifact digest. Không chỉ lọc theo tên người dùng; credential có thể được dùng bởi automation và log có thể hiển thị service principal. Nếu phát hiện hành vi bất thường, mở rộng sự cố sang hệ thống dữ liệu hoặc môi trường bị tác động, thu hồi các credential liên quan và đánh giá tính toàn vẹn của artifact.

## 7. Làm sạch secret trong Git và lịch sử repository

Sau khi credential cũ đã bị vô hiệu hóa, xử lý repository để giảm nguy cơ người khác vô tình lấy lại secret từ lịch sử. Xóa secret khỏi file hiện tại, thay bằng tham chiếu đến secret manager hoặc placeholder. Sau đó đánh giá có cần viết lại lịch sử Git hay không.

Các bước tổng quát:

1. Xác định repository, branch, tag, commit và pull request có chứa secret.
2. Thu hồi credential trước khi rewrite history.
3. Thay nội dung file bằng cấu hình không nhạy cảm hoặc tham chiếu secret logic.
4. Dùng công cụ rewrite lịch sử được tổ chức phê duyệt để loại bỏ dữ liệu khỏi các commit liên quan.
5. Force-push các ref đã được phép cập nhật theo kế hoạch phối hợp.
6. Thông báo cho contributor, automation, mirror và consumer cần đồng bộ lại repository.
7. Yêu cầu clone mới hoặc làm sạch clone cũ theo hướng dẫn; tránh merge nhánh cũ có thể đưa commit chứa secret trở lại.
8. Kiểm tra lại branch, tag và lịch sử từ nguồn repository đã cập nhật.

Viết lại lịch sử là thao tác có ảnh hưởng đến commit SHA và các tham chiếu. Cần phối hợp với nhóm sử dụng repository, kiểm soát quyền force-push và xác định các nhánh cần bảo vệ. Không rewrite history một cách tùy tiện trong khi credential vẫn còn hiệu lực: bản clone cũ, fork hoặc mirror vẫn có thể giữ giá trị secret.

Ví dụ quy trình sử dụng công cụ rewrite lịch sử như `git filter-repo` cần được chuẩn bị trên bản clone làm việc riêng, với mẫu thay thế không chứa secret thật. Không đưa giá trị secret vào command line, script chia sẻ hoặc log. Sau khi rewrite, xác minh bằng secret scanner nội bộ và kiểm tra refs cần thiết. Nếu repository có fork hoặc bản clone ngoài quyền kiểm soát, ghi nhận rõ rằng không thể đảm bảo xóa hết bản sao; việc thu hồi credential là biện pháp quyết định để vô hiệu hóa chúng.

## 8. Làm sạch fork, clone, mirror và bản sao Git khác

Repository trung tâm không phải nơi duy nhất lưu lịch sử. Contributor có thể đã clone repository; fork có thể thuộc tổ chức khác; mirror và backup có thể đồng bộ commit cũ. Sau khi rewrite history, các bản sao này không tự biến mất.

Lập danh sách các nơi có thể giữ commit chứa secret:

- Fork trong cùng tổ chức và fork bên ngoài.
- Clone trên máy phát triển, runner, máy build và máy quản trị.
- Mirror Git, repository archive và dịch vụ quản lý mã phụ.
- Pull request refs, merge refs, patch, bundle và file export.
- Backup, snapshot và bản lưu tuân thủ thời hạn giữ dữ liệu.
- Cache hoặc workspace được tạo từ commit cũ.

Với bản sao thuộc tổ chức, yêu cầu xóa hoặc đồng bộ lại theo quy trình. Với fork bên ngoài hoặc clone cá nhân, có thể không có quyền xóa; thông báo cho chủ sở hữu và dựa vào việc thu hồi credential để giảm rủi ro. Với backup bất biến, không chỉnh sửa ngoài chính sách lưu trữ; đánh dấu phạm vi bị ảnh hưởng, giới hạn truy cập và bảo đảm secret cũ đã mất hiệu lực. Ghi rõ những bản sao nào đã được xử lý, những bản sao nào không thể xác minh và thời hạn lưu dự kiến.

## 9. Làm sạch container image và layer

Nếu secret từng được đưa vào container image, xóa file trong Dockerfile rồi build lại không làm image cũ sạch. Layer cũ vẫn có thể được truy cập qua digest, tag, cache, registry mirror hoặc bản tải xuống. Cần xử lý mọi image và layer có thể chứa secret.

Quy trình tham khảo:

1. Xác định image repository, tag, digest, build run và Dockerfile revision bị ảnh hưởng.
2. Thu hồi credential trước; nếu private signing key bị lộ, ngừng tin cậy signer cũ và đánh giá chữ ký liên quan.
3. Chặn pipeline và deployment khỏi dùng digest hoặc tag bị ảnh hưởng.
4. Xóa hoặc quarantine tag và manifest theo khả năng registry; kiểm tra retention, replication và cache.
5. Xây dựng lại image từ commit sạch, build context đã kiểm tra và secret mount phù hợp.
6. Quét image mới, các layer, history, config và metadata để xác nhận không chứa secret.
7. Publish digest mới, ký bằng danh tính/khóa hợp lệ và cập nhật deployment tham chiếu digest mới.
8. Ghi nhận image cũ, digest mới, kết quả quét và nơi lưu còn tồn tại.

Xóa tag không nhất thiết xóa blob layer ngay lập tức. Registry có thể giữ blob vì manifest khác tham chiếu, replication hoặc retention policy. Bản tải cục bộ cũng có thể còn. Phải xác minh khả năng xóa thực tế với nhà cung cấp registry và kiểm soát truy cập vào image cũ trong thời gian chờ dọn dẹp.

## 10. Làm sạch artifact, package và registry

Artifact có thể tồn tại ở artifact store của CI, package registry, object storage, CDN, cache và máy của người tải. Một package có thể được sao chép sang môi trường staging, production hoặc đối tác. Vì vậy, cần xác định theo digest hoặc ID thay vì chỉ theo tên file.

Hành động cần xem xét:

- Đánh dấu artifact bị ảnh hưởng là revoked/quarantined nếu registry hỗ trợ.
- Xóa hoặc hạn chế truy cập artifact theo chính sách; tránh xóa mù quáng các bản phát hành cần giữ để điều tra.
- Vô hiệu hóa link tải hoặc token truy cập có thể tiếp tục phát tán artifact.
- Xác định bản artifact đã được tải xuống, cache hoặc triển khai ở đâu.
- Tạo lại artifact từ commit đã xác minh, với quy trình build không đưa secret vào gói.
- Quét file tree, archive lồng nhau, manifest, SBOM và metadata trước khi publish lại.
- Ký lại artifact mới và cập nhật release manifest hoặc deployment reference.

Nếu artifact đã triển khai chứa secret runtime, chỉ xóa artifact khỏi registry không loại bỏ secret khỏi máy đang chạy. Cần thu hồi credential và cập nhật workload để nó nhận secret mới từ runtime secret manager. Nếu artifact có private signing key hoặc token build, cần xác định liệu những giá trị đó có thể được trích xuất và sử dụng ở hệ thống khác hay không.

## 11. Làm sạch cache, workspace và file tạm

Cache và workspace thường bị bỏ qua vì được xem là dữ liệu tạm. Trên runner tự quản lý hoặc runner dùng lại, file credential có thể tồn tại sau job. Cache có thể được chia sẻ giữa nhánh hoặc repository, khiến secret đi vào một miền tin cậy khác.

Kiểm tra các vị trí:

- Workspace của job và thư mục checkout.
- Home directory của tài khoản runner.
- Cache của package manager, compiler, Docker/BuildKit và công cụ CI.
- Temporary directory, file socket, credential helper và file cấu hình sinh động.
- Volume gắn vào runner, container build hoặc service container.
- Snapshot, disk image hoặc VM template được tạo từ máy có secret.

Với runner tạm thời, hủy máy hoặc container theo vòng đời sau khi bảo toàn metadata cần thiết. Với runner lâu dài, cô lập, kiểm tra và tái tạo từ image sạch nếu có nghi ngờ. Xóa cache bị ảnh hưởng hoặc thay cache key để ngăn phục hồi dữ liệu cũ; đồng thời phân vùng quyền đọc/ghi để job không tin cậy không thể đầu độc cache của job phát hành.

Không chỉ chạy lệnh xóa file dựa trên đường dẫn lấy từ payload. Dọn dẹp phải neo vào workspace hoặc cache root được xác định bởi hệ thống. Tránh wildcard rộng có thể xóa dữ liệu ngoài phạm vi hoặc xóa bằng chứng cần thiết.

## 12. Làm sạch log, trace và báo cáo

Log có thể được lưu trong nhiều hệ thống và được nhân bản sang kho phân tích. Secret có thể xuất hiện trong command line, biến môi trường, HTTP header, stack trace, URL, output của package manager hoặc debug dump. Masking sau khi ghi không bảo đảm giá trị đã biến đổi được che hết.

Khi phát hiện secret trong log:

1. Thu hồi hoặc xoay vòng credential.
2. Xác định log stream, run ID, khoảng thời gian, index, bản export và nơi chuyển tiếp.
3. Hạn chế quyền truy cập hoặc quarantine bản ghi theo khả năng nền tảng.
4. Làm sạch hoặc xóa dữ liệu theo chính sách lưu trữ và yêu cầu điều tra.
5. Kiểm tra dashboard, alert, ticket, trace và report có trích dẫn log đó.
6. Sửa lệnh/script/logger để không tạo lại nội dung nhạy cảm.

Một số log có yêu cầu lưu giữ hoặc tính bất biến. Không sửa log audit ngoài quy trình quản trị; hãy giới hạn truy cập, gắn nhãn sự cố và xử lý theo chính sách. Nếu log được sao chép sang SIEM hoặc data lake, cần xác định pipeline ingest và retention để biết nơi nào còn bản sao. Không đưa giá trị secret vào truy vấn tìm kiếm nếu hệ thống sẽ lưu lịch sử truy vấn.

## 13. Đánh giá secret bị lộ trong SBOM, provenance và chữ ký

Metadata phát hành có thể chứa thông tin nhạy cảm nếu build script đưa token vào URL, tham số hoặc annotation. SBOM và provenance không nên chứa giá trị secret, nhưng khi phát hiện sự cố cần kiểm tra cả các file metadata và attestation được lưu cùng artifact.

Nếu private signing key bị lộ, mức độ ảnh hưởng khác với token truy cập thông thường. Người có khóa có thể ký artifact giả để verifier chấp nhận nếu trust policy vẫn tin khóa đó. Cần:

- Ngừng dùng khóa ký bị ảnh hưởng và cập nhật KMS/HSM hoặc signer identity.
- Cập nhật trust store, certificate chain hoặc policy để từ chối signer cũ khi phù hợp.
- Xác định khoảng thời gian khóa có thể bị lộ và artifact đã ký trong khoảng đó.
- Phân loại artifact theo digest, thời gian ký, builder và provenance; không mặc định mọi chữ ký cũ đều độc hại.
- Tái ký artifact được xác minh bằng khóa mới và phát hành thông tin thu hồi hoặc trạng thái tin cậy phù hợp.
- Kiểm tra các verifier, registry và hệ thống deploy có thực thi chính sách mới không.

Nếu chỉ một token đọc package bị lộ, việc thay khóa ký có thể không cần thiết. Chọn biện pháp theo loại secret và quyền thực tế, tránh thay đổi trust root rộng hơn mức cần thiết nếu không có căn cứ.

## 14. Khôi phục pipeline bằng credential mới

Sau khi credential cũ bị thu hồi và các điểm phát tán đã được kiểm soát, pipeline cần được khôi phục bằng credential mới. Credential mới nên có quyền hẹp hơn nếu có thể, được gắn với đúng workflow và môi trường, và có chủ sở hữu cùng lịch xoay vòng.

Trước khi bật lại workflow:

- Xác minh secret manager chứa giá trị mới và policy chỉ cấp cho job cần dùng.
- Cập nhật consumer, runner hoặc ứng dụng theo thứ tự tránh downtime không cần thiết.
- Kiểm tra token/credential cũ bị từ chối tại hệ thống đích.
- Chạy thử job không phát hành để xác nhận xác thực và quyền tối thiểu.
- Tạo lại artifact từ commit đã xác minh; quét secret và xác minh digest/provenance.
- Chỉ mở lại publish/deploy sau khi gate và phê duyệt đạt.
- Theo dõi log sau khôi phục để phát hiện job vẫn dùng credential cũ hoặc hành vi bất thường.

Không đưa credential mới vào Git, image hoặc artifact để khắc phục nhanh. Nếu ứng dụng yêu cầu file cấu hình, tạo file tạm khi chạy với quyền truy cập hạn chế và bảo đảm nó không bị đóng gói hoặc cache.

## 15. Bảo toàn bằng chứng và ghi nhận quyết định

Ứng phó secret exposure cần đủ bằng chứng để biết điều gì xảy ra và chứng minh credential đã được xử lý. Bằng chứng phải được thu thập mà không tạo thêm bản sao secret. Không paste token thật vào incident ticket hoặc gửi qua kênh chat thông thường.

Ghi lại:

- Incident ID, người điều phối, thời điểm phát hiện và nguồn cảnh báo.
- Loại secret, ID/fingerprint đã che và chủ sở hữu; không ghi giá trị.
- Hệ thống phát hành, hệ thống đích, quyền và thời hạn credential.
- Vị trí, commit, image digest, artifact ID hoặc log stream bị ảnh hưởng.
- Thời điểm thu hồi/xoay vòng, người thực hiện và kết quả xác minh.
- Log truy cập đã xem, khoảng thời gian và dấu hiệu lạm dụng.
- Bản sao đã xử lý, bản sao không thể xóa và lý do.
- Artifact mới, digest, provenance, kết quả scan và lần triển khai lại.
- Ngoại lệ, quyết định rủi ro, approver và thời hạn kết thúc.

Lưu bằng chứng trong hệ thống incident có kiểm soát quyền và retention. Nếu cần giữ một bản artifact hoặc log để điều tra, quarantine bản đó, mã hóa và giới hạn người truy cập; không để bản chứa secret tiếp tục được dùng trong build hoặc deploy.

## 16. Ví dụ runbook xử lý token registry bị commit

Giả sử một token có quyền ghi package registry xuất hiện trong file cấu hình và đã được commit lên repository. Token có thể đã được nhân bản qua clone và fork. Một quy trình ứng phó tham khảo:

1. Tạo incident, xác định token thuộc registry nào, owner, quyền ghi, repository và commit đầu tiên chứa token.
2. Tạm dừng publish workflow nếu nó tiếp tục dùng token; không chờ rewrite history.
3. Revoke token cũ tại registry và tạo token mới chỉ ghi được namespace package cần thiết, hoặc chuyển sang OIDC federation.
4. Kiểm tra audit log registry từ thời điểm commit đầu tiên đến lúc revoke: upload, delete, thay tag, tạo token hoặc thay đổi quyền.
5. Thay file cấu hình bằng tham chiếu secret manager; kiểm tra workflow không in token vào log.
6. Rewrite lịch sử Git bằng công cụ đã được phê duyệt; phối hợp force-push và yêu cầu clone/fork nội bộ đồng bộ lại.
7. Kiểm tra mirror, CI cache, artifact, backup và pull request refs; ghi nhận nơi không thể xác minh hoặc xóa.
8. Chạy secret scanning trên repository sau làm sạch và xác minh token cũ bị từ chối.
9. Chạy publish thử bằng credential mới, kiểm tra quyền chỉ trong namespace dự kiến và lưu audit evidence.
10. Mở lại workflow sau khi chủ sở hữu và nhóm bảo mật xác nhận gate.

Nếu audit log cho thấy token đã upload package lạ hoặc thay tag, cần cách ly package, xác định consumer đã tải, kiểm tra digest và đánh giá các bản phát hành bị ảnh hưởng. Việc rewrite Git không xử lý package đã được publish.

## 17. Ví dụ runbook xử lý secret trong image runner

Giả sử image runner được build với file credential để truy cập dependency riêng tư. Image đã được đẩy lên registry nội bộ và được dùng để tạo nhiều runner.

1. Xác định image digest và các runner được tạo từ digest đó.
2. Thu hồi credential tại hệ thống dependency; tạo phương thức xác thực mới qua federation hoặc secret manager.
3. Tạm ngừng tạo runner từ image bị ảnh hưởng và đánh dấu image cũ không được sử dụng.
4. Kiểm tra Dockerfile, build context, layer, history và cache để xác định secret xuất hiện ở đâu.
5. Kiểm tra registry, mirror, snapshot và runner đang hoạt động; cô lập hoặc hủy runner theo quy trình bằng chứng.
6. Build image mới từ nguồn sạch, không chứa credential; nếu cần secret build-time, dùng secret mount tạm thời.
7. Quét image mới và toàn bộ layer; kiểm tra config, labels, environment, history và build metadata.
8. Publish image mới theo digest, cập nhật runner pool và xác minh runner mới không có secret.
9. Dọn image cũ theo retention và registry policy; xác định blob hoặc snapshot còn tồn tại.
10. Kiểm tra audit log của hệ thống mà credential cũ truy cập và ghi nhận kết quả.

Không chỉ xóa file khỏi image hiện tại. Layer cũ có thể vẫn được tải nếu image cũ hoặc digest còn trong registry. Credential cũ phải bị thu hồi trước khi image cũ được xử lý hoàn tất.

## 18. Xác minh hoàn tất và tiêu chí đóng sự cố

Không đóng sự cố chỉ vì file đã biến mất khỏi một vị trí. Cần xác minh cả hiệu lực credential và các bản sao đã biết. Có thể dùng checklist sau:

- [ ] Credential cũ đã bị revoke, disabled, rotated hoặc bị policy từ chối.
- [ ] Credential thay thế đã được cấp theo phạm vi quyền tối thiểu và có owner.
- [ ] Pipeline không còn sử dụng secret cũ; job mới xác thực bằng cơ chế được phê duyệt.
- [ ] Artifact, image, Git refs và log bị ảnh hưởng đã được quarantine, làm sạch hoặc giới hạn truy cập theo chính sách.
- [ ] Fork, clone, mirror, cache, backup và bản tải xuống đã được đánh giá; giới hạn chưa thể xử lý được ghi nhận.
- [ ] Audit log hệ thống đích đã được kiểm tra trong khoảng thời gian phơi lộ.
- [ ] Artifact mới được build từ nguồn đã xác minh, quét secret và gắn digest/provenance mới.
- [ ] Deployment tham chiếu đúng artifact mới và đã qua phê duyệt cần thiết.
- [ ] Không có dấu hiệu credential cũ tiếp tục được sử dụng sau thu hồi.
- [ ] Nguyên nhân gốc và hành động phòng ngừa có owner cùng thời hạn.

Một số bản backup bất biến có thể vẫn chứa dữ liệu cũ cho đến khi hết retention. Nếu không thể xóa ngay, cần xác nhận credential đã mất hiệu lực, giới hạn quyền truy cập backup và ghi ngày hết hạn. Tiêu chí đóng sự cố phải phân biệt “credential đã vô hiệu” với “mọi bản sao vật lý đã biến mất”; hai điều này không phải lúc nào cũng đạt cùng thời điểm.

## 19. Phòng ngừa tái diễn

Sau sự cố, xác định vì sao secret được đưa vào nơi lưu trữ và vì sao kiểm soát hiện tại không phát hiện hoặc ngăn chặn. Không chỉ nhắc nhở người commit; cần sửa quy trình và thiết kế để lỗi tương tự khó xảy ra hơn.

Các cải tiến thường hữu ích:

- Chuyển credential dài hạn sang OIDC/workload identity hoặc secret manager.
- Giảm scope, thời hạn và quyền của credential; tách token theo repository, môi trường và nhiệm vụ.
- Bật secret scanning ở pre-commit, pull request, repository history, image và artifact.
- Dùng `.gitignore` và `.dockerignore` như lớp hỗ trợ, đồng thời kiểm tra build context và file đóng gói thực tế.
- Dùng BuildKit secret mount hoặc cơ chế tương đương; không dùng Docker `ARG`/`ENV` để truyền secret.
- Xây dựng image runner không chứa credential và tái tạo runner theo job.
- Đóng gói artifact theo allowlist, quét layer và metadata trước publish.
- Chặn artifact hoặc image bị thu hồi khỏi bước deploy bằng digest và policy.
- Giám sát truy cập secret manager, registry, KMS/HSM và cloud IAM.
- Diễn tập runbook thu hồi và làm sạch để đo thời gian phản ứng.

Đo lường thời gian từ phát hiện đến thu hồi credential, thời gian xác định bản sao, tỷ lệ repository/image/artifact được quét, số credential dài hạn còn tồn tại và tỷ lệ ngoại lệ quá hạn. Các chỉ số cần dùng để cải tiến, không phải để thay thế đánh giá phạm vi và mức độ rủi ro của từng sự cố.

## 20. Nguyên tắc áp dụng

Khi secret bị lộ, hãy xử lý credential trước khi làm sạch Git, image, artifact, cache hoặc log. Xác định loại secret, quyền, hệ thống đích và chủ sở hữu; thu hồi hoặc xoay vòng; ngăn pipeline tiếp tục phát tán; rồi kiểm tra dấu hiệu lạm dụng và lập danh sách mọi bản sao. Sau đó làm sạch theo từng hệ thống, tạo lại artifact từ nguồn sạch và xác minh credential cũ không còn được chấp nhận.

Xóa một file không làm credential mất hiệu lực; rewrite lịch sử không xóa fork, clone hoặc backup; xóa tag không nhất thiết xóa layer; xóa artifact khỏi registry không xóa bản đã tải hoặc đã triển khai. Đóng sự cố chỉ khi quyền của credential cũ đã bị vô hiệu, bản sao đã biết được xử lý hoặc giới hạn còn lại được ghi nhận, pipeline đã khôi phục bằng danh tính mới và hành động phòng ngừa có người chịu trách nhiệm.
