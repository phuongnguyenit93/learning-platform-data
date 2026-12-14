# Kiểm tra nguồn webhook, chữ ký, thời hạn và chống gửi lại khi phù hợp

## Vì sao webhook là đầu vào có quyền tác động đến pipeline

Pipeline CI/CD không chỉ bắt đầu từ thao tác push mã nguồn. Nó có thể được kích hoạt bởi pull request, tag phát hành, sự kiện từ hệ thống quản lý mã nguồn, webhook từ registry, lịch chạy, lệnh thủ công, API nội bộ hoặc thông báo từ một nền tảng triển khai. Mỗi trigger đưa dữ liệu vào hệ thống điều phối và có thể khiến runner thực thi mã, đọc secret, tạo artifact hoặc thay đổi môi trường.

Webhook thường mang theo thông tin về repository, người gửi, loại sự kiện, commit SHA, nhánh, tag, pull request, trạng thái release hoặc kết quả từ một dịch vụ khác. Nếu endpoint chỉ nhận JSON rồi tin nội dung đó, một bên ngoài có thể giả mạo sự kiện, gửi lại payload cũ, thay đổi dữ liệu hoặc khiến pipeline chạy trong ngữ cảnh có quyền cao. Một webhook hợp lệ về mặt chữ ký cũng không có nghĩa mọi trường trong payload đều đáng tin để đưa vào lệnh shell hay dùng làm quyền truy cập.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, bảo vệ đầu vào và trigger có nghĩa là xác định nguồn gửi, xác thực tính toàn vẹn của thông điệp, kiểm tra độ mới khi giao thức hỗ trợ, chống xử lý lặp, xác minh đúng repository và danh tính ứng dụng, rồi mới quyết định có tạo pipeline run hay không. Các kiểm soát này bảo vệ ranh giới giữa hệ thống bên ngoài và control plane của CI/CD.

Sau bài học này, người đọc có thể:

- Phân loại các nguồn trigger và xác định mức tin cậy của từng nguồn.
- Giải thích chữ ký webhook, HMAC, chứng thư và danh tính ứng dụng chứng minh điều gì.
- Xác minh chữ ký trên đúng byte của request body và bảo vệ secret xác thực.
- Phân biệt xác thực chữ ký với kiểm tra timestamp, delivery ID và chống replay.
- Thiết kế xử lý idempotent, chống sự kiện trùng và sự kiện đến sai thứ tự.
- Kiểm tra repository, installation, event type, action, ref và commit SHA trước khi tạo pipeline run.
- Tách xử lý metadata tin cậy khỏi việc thực thi mã hoặc dữ liệu do contributor kiểm soát.
- Xây dựng audit trail và quy trình ứng phó khi webhook hoặc trigger bị lạm dụng.

## 1. Bản đồ các nguồn kích hoạt CI/CD

Mỗi trigger có nguồn gốc, dữ liệu và khả năng gây tác động khác nhau. Cần lập danh mục trước khi quyết định endpoint nào được phép tạo pipeline run.

| Nguồn trigger | Dữ liệu thường nhận | Rủi ro chính |
|---|---|---|
| Webhook từ Git hosting | Repository, sender, event, branch, tag, commit SHA, pull request | Giả mạo payload, replay, event sai repository, chạy mã từ fork |
| Webhook từ package/container registry | Package, version, digest, tag, trạng thái publish hoặc scan | Package giả, event sai digest, thông báo phát hành bị gửi lại |
| Webhook từ hệ thống build hoặc scan | Run ID, artifact, kết quả kiểm tra, report URL | Kết quả scan giả, kết quả gắn nhầm artifact, giả danh builder |
| Webhook từ nền tảng triển khai | Deployment, environment, rollout state, actor | Tạo hoặc thay đổi deployment trái phép |
| API hoặc lệnh thủ công | Branch, tag, ref, tham số, environment | Người gọi chọn ref nguy hiểm hoặc truyền tham số ngoài policy |
| Lịch chạy | Thời điểm, workflow, cấu hình định kỳ | Chạy với quyền hiện tại dù nguồn mã đã thay đổi hoặc secret đã hết hạn |
| Merge queue | Merge group, head/base SHA, ứng viên tích hợp | Check chạy trên sai SHA hoặc bỏ qua sự kiện merge group |
| Trigger từ workflow khác | Workflow run, artifact, kết quả job, repository | Tin output không đúng nguồn hoặc truyền quyền qua workflow không tin cậy |

Không nên gom mọi trigger vào cùng một mức tin cậy. Một push lên nhánh phát hành được bảo vệ khác với pull request từ fork; webhook của registry đã xác thực khác với callback từ một URL công khai; lệnh thủ công của release manager khác với tham số do một pull request cung cấp.

Với mỗi nguồn, hãy ghi lại:

- Chủ sở hữu dịch vụ gửi sự kiện và nhóm chịu trách nhiệm endpoint nhận.
- Cơ chế xác thực và cách xoay vòng credential.
- Repository, project, tenant hoặc installation được phép gửi.
- Loại event và action được chấp nhận.
- Dữ liệu nào chỉ dùng để hiển thị, dữ liệu nào có thể tác động đến pipeline.
- Quyền tối đa mà trigger có thể khiến pipeline sử dụng.
- Cách xử lý duplicate, retry, out-of-order và sự cố xác minh.
- Log, metric và người nhận cảnh báo khi có bất thường.

## 2. Xác định ranh giới tin cậy của webhook

Webhook là thông điệp được một hệ thống gửi đến endpoint HTTP của hệ thống khác. Việc endpoint có thể truy cập từ Internet không làm cho payload trở thành dữ liệu đáng tin. Kẻ tấn công có thể gửi request trực tiếp, phát lại request đã quan sát, lợi dụng secret bị lộ hoặc kiểm soát tài khoản ở phía nhà cung cấp.

Một luồng xử lý có thể chia thành các miền:

```mermaid
flowchart LR
    A[Git hosting, registry hoặc dịch vụ ngoài] --> B[Webhook endpoint]
    B --> C[Xác minh transport và chữ ký]
    C --> D[Kiểm tra nguồn, event và độ mới]
    D --> E[Deduplication và lưu event]
    E --> F[Queue xử lý]
    F --> G[Policy và xác định trigger]
    G --> H[CI control plane]
    H --> I[Runner cô lập]
    I --> J[Artifact và audit]
    K[Secret manager] --> C
    K --> H
```

Các ranh giới quan trọng:

1. **Nhà cung cấp → endpoint:** bảo vệ kênh truyền và xác minh request thực sự được ký bởi secret hoặc danh tính của nhà cung cấp.
2. **Endpoint → bộ xử lý event:** chỉ chuyển tiếp request đã qua xác minh cấu trúc, nguồn, loại event và chính sách.
3. **Event → pipeline run:** kiểm tra repository, ref, SHA, actor, installation, environment và quyền được phép.
4. **Control plane → runner:** tạo run với quyền tối thiểu, runner phù hợp mức tin cậy và không cấp secret tùy tiện.
5. **Pipeline → artifact/deployment:** liên kết trigger với commit, workflow, run ID và artifact digest để có thể truy vết.

Một request hợp lệ ở ranh giới đầu tiên chỉ chứng minh thông điệp được tạo bởi bên có secret hoặc danh tính tương ứng và nội dung không bị sửa sau khi ký. Nó không chứng minh sender account không bị chiếm, repository được phép kích hoạt mọi workflow, hay dữ liệu do người dùng kiểm soát trong payload là an toàn.

## 3. Xác thực nguồn gửi bằng chữ ký

### HMAC và shared secret

Nhiều nền tảng webhook dùng HMAC để xác thực body. HMAC kết hợp một secret chỉ bên gửi và bên nhận biết với một hàm băm mật mã, ví dụ SHA-256. Bên gửi tính chữ ký trên request body; bên nhận tính lại chữ ký từ đúng body nhận được và so sánh.

Với GitHub webhook, header X-Hub-Signature-256 chứa chữ ký HMAC-SHA256 ở dạng hex. Endpoint cần dùng webhook secret đã cấu hình cho webhook đó để tính chữ ký trên raw request body. Không được parse JSON rồi serialize lại trước khi xác minh, vì khoảng trắng, thứ tự thuộc tính, encoding hoặc escape có thể thay đổi byte và làm chữ ký không còn khớp.

Quy trình xác minh khái quát:

1. Nhận raw body dưới giới hạn kích thước cho phép.
2. Lấy chữ ký từ header theo đúng định dạng của nhà cung cấp.
3. Tính HMAC bằng secret tương ứng trên raw body.
4. So sánh chữ ký theo cách constant-time để tránh rò rỉ thông tin qua thời gian phản hồi.
5. Chỉ sau khi chữ ký hợp lệ mới parse payload và áp dụng kiểm tra schema, nguồn và policy.
6. Không ghi secret, token hoặc toàn bộ payload nhạy cảm vào log.

Ví dụ mã giả:

```text
raw_body = read_request_bytes_with_size_limit()
provided_signature = request.header("X-Hub-Signature-256")

expected_signature = HMAC_SHA256(webhook_secret, raw_body)

if not constant_time_equal(provided_signature, expected_signature):
    reject_request()

event = parse_json(raw_body)
validate_event_schema(event)
validate_repository_and_event_policy(event)
```

Đây là mô tả luồng, không phải đoạn mã hoàn chỉnh để sao chép vào production. Cần dùng thư viện HMAC được duy trì, xử lý định dạng chữ ký chính xác, kiểm tra header bị thiếu hoặc sai định dạng, và đảm bảo framework không tiêu thụ hoặc biến đổi body trước bước xác minh.

### Chữ ký chứng minh điều gì?

Nếu HMAC hợp lệ, bên nhận có bằng chứng rằng request được tạo bởi một bên biết shared secret và body không bị thay đổi sau khi chữ ký được tính. Tuy nhiên:

- HMAC không xác định cá nhân nào đã gửi request; mọi bên giữ cùng secret đều có thể tạo chữ ký hợp lệ.
- HMAC không bảo đảm tài khoản phía nhà cung cấp chưa bị chiếm.
- HMAC không tự chứng minh event thuộc repository hoặc project mà endpoint được phép xử lý.
- HMAC không ngăn replay nếu request cũ vẫn có chữ ký hợp lệ.
- HMAC không biến các trường như branch name, pull request title hoặc script path thành dữ liệu an toàn để thực thi.

Vì vậy, chữ ký là một bước xác thực tính toàn vẹn và nguồn có secret, không phải toàn bộ quyết định cấp quyền.

### Bảo vệ và xoay vòng webhook secret

Webhook secret cần được tạo bằng bộ sinh số ngẫu nhiên mật mã, đủ dài và riêng cho từng integration hoặc endpoint. Không dùng chung một secret cho tất cả repository hoặc dịch vụ, vì một nơi bị lộ sẽ làm tăng phạm vi ảnh hưởng.

Lưu secret trong secret manager hoặc kho bí mật có kiểm soát truy cập. Chỉ tiến trình xác minh webhook được đọc secret; không truyền secret vào job chạy mã pull request, không commit vào repository, không ghi vào log hoặc error trace. Giới hạn quyền đọc, theo dõi việc truy cập và có thể thu hồi nhanh.

Khi xoay vòng:

1. Tạo secret mới và lưu an toàn.
2. Cấu hình bên nhận chấp nhận secret cũ và mới trong một khoảng chuyển tiếp ngắn nếu nhà cung cấp cho phép.
3. Cập nhật cấu hình webhook ở phía gửi.
4. Xác minh request mới được ký bằng secret mới.
5. Ngừng chấp nhận secret cũ sau khi chuyển đổi hoàn tất.
6. Ghi thời điểm, người thực hiện và webhook/integration bị ảnh hưởng.

Không để giai đoạn chấp nhận hai secret kéo dài vô hạn. Nếu nghi secret cũ đã lộ, ưu tiên thu hồi ngay và xử lý các event đang chờ theo quy trình xác minh lại.

## 4. Xác minh đúng body, header và giao thức

Chữ ký chỉ có ý nghĩa khi bên nhận xác minh đúng dữ liệu mà bên gửi đã ký. Một số lỗi triển khai thường gặp:

- Framework parse JSON trước khi middleware xác minh chữ ký, làm mất raw body.
- Endpoint xác minh một trường payload thay vì toàn bộ body.
- Lấy chữ ký từ query string hoặc trường JSON do client tự cung cấp thay vì header được quy định.
- Chấp nhận thiếu header chữ ký, chữ ký sai định dạng hoặc nhiều header mâu thuẫn.
- Dùng phép so sánh chuỗi thông thường thay vì constant-time compare.
- Cho phép request body quá lớn khiến endpoint cạn bộ nhớ hoặc CPU.
- Chấp nhận content type, encoding hoặc method không nằm trong giao thức.
- Ghi raw request chứa thông tin cá nhân, token hoặc secret vào log khi xác minh thất bại.

Nên thiết lập giới hạn kích thước body, timeout đọc request, giới hạn tốc độ theo endpoint và kiểm tra method/content type. Tránh để một request không hợp lệ tiêu thụ nhiều tài nguyên trước khi bị từ chối.

Dùng HTTPS để bảo vệ dữ liệu trên đường truyền và xác thực máy chủ nhận. Nếu hệ thống hỗ trợ mTLS, có thể bổ sung xác thực client certificate cho kết nối giữa các dịch vụ được quản lý. TLS/mTLS bổ sung cho chữ ký ứng dụng; chúng không thay thế kiểm tra event, repository và quyền. Một reverse proxy hoặc API gateway ở phía trước endpoint cần được cấu hình để không làm mất raw body, không sửa header chữ ký và chỉ chuyển tiếp request theo đường được kiểm soát.

## 5. Kiểm tra thời hạn và độ mới của thông điệp

### Không phải giao thức nào cũng ký timestamp

Một số nhà cung cấp đưa timestamp vào header và ký timestamp cùng body. Khi đó, bên nhận có thể kiểm tra chữ ký và giới hạn độ lệch thời gian, ví dụ chỉ chấp nhận request trong cửa sổ vài phút theo chính sách. Slack là một ví dụ về giao thức dùng timestamp trong quy trình xác minh request. Cách tính chữ ký và tên header phải tuân theo tài liệu của từng nhà cung cấp.

GitHub webhook sử dụng X-Hub-Signature-256 để ký body và X-GitHub-Delivery làm định danh delivery; không nên giả định có timestamp được ký trong mọi GitHub webhook. Nếu giao thức không cung cấp timestamp có chữ ký, bên nhận không thể tự suy ra độ mới chỉ từ HMAC. Khi đó, dùng delivery ID để chống xử lý trùng, lưu dấu thời gian nhận ở phía server và áp dụng chính sách về event cũ dựa trên dữ liệu tin cậy khác khi có thể.

### Cửa sổ thời gian

Khi nhà cung cấp ký timestamp, kiểm tra:

- Timestamp có tồn tại và đúng định dạng.
- Timestamp thuộc cửa sổ thời gian cho phép so với đồng hồ server đã đồng bộ.
- Timestamp thực sự được bao phủ bởi chữ ký theo giao thức.
- Request có vượt quá độ lệch tối đa hay không.
- Đồng hồ server có đồng bộ NTP và có cảnh báo khi lệch đáng kể hay không.

Cửa sổ quá rộng tạo cơ hội replay; cửa sổ quá hẹp có thể làm rơi event do mạng chậm, retry hoặc sai lệch đồng hồ. Chọn giới hạn theo SLA của nhà cung cấp và độ trễ thực tế. Nếu request bị từ chối do timestamp cũ, cần có quy trình retry hoặc yêu cầu nhà cung cấp gửi delivery mới, thay vì nới cửa sổ một cách tùy tiện.

### Thời hạn nghiệp vụ khác với timestamp

Một event có thể được ký và mới về mặt giao thức nhưng vẫn không còn phù hợp với nghiệp vụ. Ví dụ, tag phát hành đã bị thu hồi, pull request đã đóng, environment approval đã hết hiệu lực hoặc commit không còn là ứng viên merge. Do đó, ngoài timestamp, cần kiểm tra trạng thái hiện tại của tài nguyên bằng API tin cậy khi hành động có tác động lớn.

Không dùng timestamp do client tự truyền trong payload làm cơ sở duy nhất để quyết định độ mới. Thời gian từ payload chỉ là dữ liệu được xác thực theo chữ ký nếu giao thức thực sự ký nó; còn thời điểm nhận phải do hệ thống của bạn ghi nhận.

## 6. Chống replay, duplicate và xử lý idempotent

### Replay là gì?

Replay xảy ra khi một request hợp lệ đã được gửi trước đó được gửi lại. Vì chữ ký trên body cũ vẫn hợp lệ, chỉ kiểm tra HMAC không ngăn được request lặp. Replay có thể khiến pipeline chạy lại, phát hành artifact nhiều lần, tạo deployment trùng, gửi thông báo lặp hoặc tiêu thụ tài nguyên.

Duplicate delivery có thể xảy ra vô tình do nhà cung cấp retry khi endpoint timeout hoặc phản hồi lỗi. Không phải mọi request lặp đều là tấn công. Hệ thống cần xử lý an toàn cả retry hợp lệ lẫn replay có chủ đích.

### Delivery ID và idempotency key

Nếu nhà cung cấp cấp một delivery ID duy nhất, lưu ID đó cùng nguồn, event type, repository và thời điểm nhận. Với GitHub, X-GitHub-Delivery là UUID định danh lần gửi webhook. Có thể dùng ID này để nhận diện cùng một delivery được gửi lại.

Một quy trình đơn giản:

1. Xác minh chữ ký trước.
2. Kiểm tra delivery ID có tồn tại và đúng định dạng.
3. Tạo bản ghi event với trạng thái received/processing/completed.
4. Đặt ràng buộc unique trên nhà cung cấp và delivery ID để tránh hai request đồng thời cùng được nhận là mới.
5. Nếu delivery ID đã hoàn tất, trả phản hồi idempotent và không tạo pipeline run mới.
6. Nếu đang xử lý, không khởi chạy thêm worker cho cùng event; cho phép worker hiện tại tiếp tục.
7. Nếu lần xử lý trước thất bại, retry theo chính sách với trạng thái và số lần thử được ghi nhận.

Nếu nhà cung cấp không có delivery ID, có thể tạo idempotency key từ các định danh nghiệp vụ ổn định như provider, repository ID, event type, action, object ID, commit SHA và sequence/version nếu có. Không dùng hash của payload tùy tiện làm khóa duy nhất nếu cùng một nội dung hợp lệ có thể xuất hiện ở các lần gửi độc lập. Cần xác định rõ điều gì được coi là cùng một hành động.

### Xử lý đồng thời và transaction

Deduplication chỉ an toàn nếu thao tác kiểm tra và ghi nhận event là nguyên tử. Mẫu “đọc xem ID đã có chưa, rồi mới insert” có thể gặp race condition khi hai request đến đồng thời. Dùng unique constraint hoặc thao tác insert-if-absent trong database. Chỉ worker sở hữu bản ghi event mới được tiến hành hành động.

Không nên giữ request HTTP mở trong suốt quá trình build. Sau khi xác minh và lưu event bền vững, endpoint có thể trả phản hồi chấp nhận; worker xử lý queue theo trạng thái. Nếu queue không ghi thành công, không trả success giả khiến nhà cung cấp ngừng retry trong khi event đã bị mất.

### Idempotency ở hành động cuối

Dedup delivery không đủ nếu cùng một ý định có thể được gửi với delivery ID khác nhau. Ví dụ, hai event khác nhau có thể cùng yêu cầu triển khai một digest vào một environment. Hành động triển khai cần idempotency riêng theo khóa nghiệp vụ như application, environment, artifact digest và release intent ID.

Trước khi chạy hành động, kiểm tra trạng thái hiện tại và xác định hành động đã được thực hiện chưa. Ghi nhận run ID, artifact digest, environment và kết quả. Một thao tác retry nên tiếp tục hoặc xác minh kết quả cũ, không vô tình tạo release khác.

## 7. Chống sự kiện đến sai thứ tự

Webhook thường được retry hoặc xử lý bất đồng bộ, nên thứ tự nhận không nhất thiết là thứ tự xảy ra. Một event cập nhật cũ có thể đến sau event mới. Nếu pipeline áp dụng event cũ như trạng thái mới nhất, nó có thể khôi phục trạng thái đã hết hiệu lực hoặc chạy lại quy trình không còn phù hợp.

Ví dụ: registry gửi event package version được publish, sau đó gửi event version bị thu hồi. Do mạng chậm, event thu hồi đến trước rồi event publish cũ đến sau. Nếu consumer chỉ dựa vào thứ tự nhận, nó có thể đánh dấu version đã thu hồi thành có sẵn.

Biện pháp:

- Dùng sequence number, resource version hoặc timestamp có chữ ký nếu nhà cung cấp cung cấp và định nghĩa ý nghĩa của chúng.
- Lưu trạng thái hiện tại của đối tượng cùng version/sequence đã áp dụng.
- Chỉ áp dụng event nếu nó mới hơn theo quy tắc đáng tin cậy của nhà cung cấp.
- Với event không có thứ tự hoặc không thể xác định độ mới, truy vấn trạng thái hiện tại từ API của nhà cung cấp trước hành động nhạy cảm.
- Xử lý event như tín hiệu “có thay đổi cần kiểm tra” thay vì luôn xem payload là trạng thái cuối cùng.
- Ghi nhận event đến muộn, bỏ qua hoặc được xử lý lại và lý do quyết định.

Không thể dùng thời gian nhận ở server để suy ra chắc chắn thứ tự nghiệp vụ nếu nhà cung cấp gửi event trễ. Cần xác định semantics của từng event type và nguồn dữ liệu có thẩm quyền cho trạng thái hiện tại.

## 8. Xác minh nguồn, repository và danh tính ứng dụng

Sau khi chữ ký hợp lệ, kiểm tra request có thuộc integration được phép kích hoạt pipeline hay không. Một secret hợp lệ có thể được dùng cho nhiều repository hoặc nhiều loại event; nếu endpoint dùng chung, cần kiểm tra phạm vi cụ thể.

Các trường cần xác minh tùy nhà cung cấp:

- Provider hoặc issuer được mong đợi.
- Repository ID/project ID/tenant ID và tổ chức sở hữu.
- App ID, installation ID, client ID hoặc workload identity.
- Event type và action được phép.
- Sender/actor ID và quyền của actor nếu hành động phụ thuộc người dùng.
- Ref type, branch/tag, commit SHA và trạng thái pull request.
- Environment hoặc target deployment được phép.
- Artifact digest, package name/version và registry nguồn.
- Workflow ID, run ID, conclusion và danh tính builder khi event đến từ CI khác.

Ưu tiên ID bất biến của nhà cung cấp hơn tên hiển thị. Repository có thể đổi tên hoặc chuyển owner; tên có thể bị tái sử dụng. Nếu chính sách dùng tên, cần kiểm tra kèm ID và trạng thái sở hữu hiện tại.

### GitHub App và installation

Khi tích hợp với GitHub App, kiểm tra installation có quyền truy cập repository được yêu cầu và App ID đúng với integration đã đăng ký. Token installation nên được tạo khi cần, có thời hạn và chỉ dùng trong phạm vi quyền cần thiết. Không tin payload chỉ vì nó chứa tên App hoặc repository mong đợi; xác minh danh tính qua chữ ký webhook, cấu hình App và API của GitHub khi cần.

Nếu một App được cài vào nhiều repository, webhook cần được kiểm tra để bảo đảm event thuộc installation/repository được phép cho workflow cụ thể. Tránh dùng một webhook endpoint duy nhất với quyền rộng rồi dựa vào tên repository do payload cung cấp mà không xác minh.

### Sự kiện từ dịch vụ bên ngoài

Với registry, scanner hoặc nền tảng triển khai, xác minh issuer, tenant/project, resource ID và danh tính service account. Nếu dịch vụ hỗ trợ signed JWT hoặc certificate-based identity, xác minh issuer, audience, subject, expiration và chữ ký theo metadata/khóa công khai được tin cậy. Kiểm tra audience ngăn token phát cho một dịch vụ bị dùng lại ở endpoint khác.

Không tự phát minh quy tắc xác minh JWT. Phải theo đúng thuật toán được nhà cung cấp cho phép, kiểm tra key ID, issuer, audience, thời hạn, not-before và rotation của khóa. Từ chối thuật toán không được phép, key không xác định hoặc token hết hạn. Không chấp nhận khóa công khai hoặc issuer URL do request tự cung cấp nếu chúng chưa nằm trong cấu hình tin cậy.

## 9. Kiểm tra schema và nội dung payload

Chữ ký hợp lệ bảo vệ tính toàn vẹn của body, nhưng payload vẫn có thể chứa dữ liệu do người dùng cuối kiểm soát. Ví dụ, webhook pull request có thể chứa tiêu đề, mô tả, tên nhánh, tên file, comment và nội dung commit do contributor tạo. Một người có thể tạo chữ ký hợp lệ cho payload chứa chuỗi độc hại nếu họ có quyền tạo event thông qua tài khoản của mình.

Vì vậy, sau xác minh chữ ký cần:

- Parse theo schema được định nghĩa; từ chối trường bắt buộc bị thiếu, kiểu dữ liệu sai hoặc cấu trúc bất thường.
- Kiểm tra event type và action trong allowlist; không dùng một handler tổng quát cho mọi event.
- Giới hạn độ dài chuỗi, số phần tử mảng, độ sâu JSON và kích thước body.
- Chuẩn hóa định dạng ref, SHA, ID và digest trước khi so sánh.
- Không dùng tiêu đề, branch name, tên package hoặc comment làm câu lệnh shell, SQL, đường dẫn file hay biểu thức workflow.
- Escape hoặc truyền dữ liệu như input đã được kiểm tra; không nối trực tiếp chuỗi payload vào command.
- Không tải URL do payload cung cấp nếu chưa có allowlist, xác minh host, kiểm soát redirect và chống SSRF.
- Không tin URL report hoặc artifact chỉ vì webhook có chữ ký; xác minh nguồn lưu trữ và digest trước khi tải.

Nếu payload có trường lạ, có thể lưu bản ghi đã lọc để điều tra nhưng không tự động mở rộng quyền hoặc hành động dựa trên trường không được hỗ trợ. Version schema nên được quản lý; khi nhà cung cấp thêm trường, hệ thống cần xử lý tương thích mà không bỏ qua kiểm tra an ninh.

## 10. Từ event đến quyết định chạy pipeline

Không phải event hợp lệ nào cũng phải tạo pipeline run. Cần có policy engine hoặc lớp điều phối xác định hành động được phép.

Ví dụ các điều kiện:

| Điều kiện | Hành động có thể cho phép | Hành động cần hạn chế |
|---|---|---|
| Pull request từ fork | Chạy test cô lập với quyền đọc | Đọc secret, ghi registry, deploy |
| Push lên nhánh được bảo vệ | Chạy build/scan theo policy | Dùng quyền production trước khi qua gate |
| Tag phát hành hợp lệ | Tạo release candidate từ commit được xác minh | Tin tag có thể bị di chuyển mà không kiểm tra SHA |
| Merge queue event | Chạy check trên merge group SHA | Báo trạng thái cho head SHA khác |
| Registry publish event | Xác minh package/version/digest và chạy scan | Tự động promote package vào production chỉ dựa trên event |
| Lệnh thủ công | Chạy workflow được phép sau khi xác minh actor và input | Cho người gọi chọn tùy ý environment hoặc credential |

Lớp quyết định nên tạo một trigger record có các trường: provider, repository/project ID, event ID, event type, action, actor ID, ref, commit SHA, installation ID, thời điểm nhận, kết quả xác minh, policy version và quyết định cuối. Trigger record giúp kiểm toán vì sao pipeline được tạo.

Các tham số do người dùng cung cấp phải được xác thực theo allowlist. Ví dụ, một lệnh thủ công có thể cho phép chọn môi trường staging hoặc production, nhưng quyền chọn production cần được kiểm tra riêng theo actor, approval và release policy. Không dùng một chuỗi environment do người gọi gửi để chọn trực tiếp secret hoặc credential.

## 11. Tách metadata event khỏi việc chạy mã không tin cậy

Webhook pull request thường cần pipeline kiểm tra mã của contributor. Mã đó có thể thay đổi script build, test, dependency hoặc workflow. Chữ ký webhook chỉ xác nhận event đến từ nền tảng; nó không làm cho nội dung pull request đáng tin.

Một kiến trúc an toàn nên tách:

- **Webhook receiver:** xác minh chữ ký, event, repository, installation, delivery ID và lưu trigger record.
- **Policy dispatcher:** quyết định event có được chạy, workflow nào được phép và mức quyền tương ứng.
- **Untrusted execution job:** chạy test trên runner tạm thời, quyền đọc tối thiểu, không có secret hoặc credential phát hành.
- **Trusted release job:** chỉ chạy sau khi mã đã qua review/merge và dùng cấu hình phát hành đáng tin cậy.
- **Deployment job:** xác minh artifact digest, provenance, approval và danh tính triển khai riêng.

Không truyền nguyên payload webhook vào shell hoặc runner như một script. Chỉ chuyển các trường đã xác minh và chuẩn hóa cần thiết. Với job chạy mã không tin cậy, không cung cấp token của webhook receiver, installation token, signing key hoặc credential deploy. Nếu cần chia sẻ kết quả giữa các job, dùng artifact hoặc dữ liệu có định danh và kiểm tra nguồn gốc.

Đặc biệt cẩn trọng với trigger có thể chạy workflow từ nhánh đích trong khi thao tác trên mã pull request. Trong GitHub Actions, pull_request_target chạy trong ngữ cảnh base repository; nếu workflow checkout hoặc thực thi mã từ pull request trong job có secret hoặc quyền ghi, nó có thể tạo đường nâng quyền. Hãy dùng sự kiện pull_request cho kiểm thử mã không tin cậy hoặc tách xử lý metadata tin cậy khỏi thực thi mã ứng viên. Chỉ dùng pull_request_target cho thao tác metadata an toàn, không checkout/chạy mã pull request.

## 12. Kiểm soát trigger thủ công, lịch và workflow-to-workflow

Webhook không phải nguồn duy nhất cần xác thực. Trigger thủ công, lịch và workflow gọi lẫn nhau cũng có thể mở đường tới quyền cao.

### Trigger thủ công

- Xác thực người gọi bằng danh tính nền tảng, không tin tên người dùng trong input.
- Phân quyền theo workflow, repository và environment.
- Validate ref/tag/commit SHA; không cho input tự do chọn nhánh hoặc URL không được phép.
- Với production, yêu cầu approval hoặc protected environment và ghi nhận actor/phê duyệt.
- Giới hạn ai được cung cấp input nhạy cảm và không in input chứa secret vào log.

### Trigger theo lịch

- Workflow theo lịch cần chạy trên cấu hình đã review và nhánh được bảo vệ.
- Kiểm tra secret, token và quyền hiện tại; lịch chạy không nên kế thừa credential đã bị thu hồi.
- Theo dõi thay đổi schedule và workflow file.
- Tránh dùng lịch chạy để tự động deploy artifact chỉ vì có phiên bản mới mà không qua gate.

### Workflow gọi workflow khác

- Kiểm tra repository nguồn, workflow identity, run ID, commit SHA và artifact digest.
- Giới hạn quyền của caller và callee; không truyền token rộng qua input hoặc output.
- Không tin kết quả success từ workflow khác nếu không xác minh nguồn và các job bắt buộc.
- Pin reusable workflow theo revision bất biến khi có thể.
- Xử lý trường hợp workflow được gọi từ fork hoặc repository không cùng mức tin cậy.

### Trigger từ registry hoặc scanner

- Xác minh service identity và resource ID.
- Đối chiếu package, artifact digest và report với lần build nội bộ.
- Không dùng một event “scan completed” làm bằng chứng pass nếu chưa đọc kết quả và policy.
- Nếu report được tải qua URL, kiểm tra host/identity, giới hạn kích thước và xác minh digest/chữ ký.

## 13. Ví dụ policy xử lý webhook

Ví dụ dưới đây là **mã giả mô tả chính sách**, không phải cấu hình có thể chạy trực tiếp trên một nền tảng cụ thể:

```yaml
webhook_endpoint:
  accepted_provider: source_control
  authentication:
    method: hmac_sha256
    verify_raw_body: true
    constant_time_compare: true
    secret_source: secret_manager
  request_limits:
    max_body_size: bounded
    timeout: bounded
  freshness:
    signed_timestamp_required_if_provider_supports: true
    max_clock_skew: provider_specific
  replay_protection:
    delivery_id_required_if_available: true
    unique_key: provider_and_delivery_id
    idempotent_processing: true

event_policy:
  allowed_repositories:
    - repository_id: approved_repository_id
      allowed_events:
        - pull_request
        - push
        - release
  pull_request:
    fork_trust: untrusted
    runner_pool: ephemeral_untrusted
    secrets: none
    permissions:
      repository_contents: read
      package_registry: none
      deployment: none
  release:
    require:
      - protected_tag
      - reviewed_commit
      - verified_artifact_digest
      - release_approval

audit:
  record:
    - provider
    - repository_id
    - installation_id
    - event_id
    - event_type
    - actor_id
    - commit_sha
    - received_at
    - verification_result
    - policy_version
    - decision
```

Mô hình này cho thấy xác minh chữ ký, freshness, deduplication, event policy và quyền runner là các bước khác nhau. Một endpoint có thể xác thực đúng HMAC nhưng vẫn từ chối event vì repository không được phép, event type không nằm trong allowlist hoặc actor không có quyền yêu cầu hành động.

## 14. Tình huống phân tích: webhook release bị phát lại

Giả sử một webhook hợp lệ thông báo tag phát hành đã được tạo. Endpoint xác minh chữ ký đúng và khởi chạy workflow đóng gói. Sau đó, cùng request được gửi lại nhiều lần do retry hoặc bị kẻ tấn công phát lại. Nếu hệ thống chỉ kiểm tra HMAC, mỗi lần nhận có thể tạo pipeline run mới, upload artifact lặp hoặc kích hoạt deployment nhiều lần.

**Tài sản bị đe dọa:** tính toàn vẹn của release, registry artifact, quyền deploy và audit trail.

**Đường tấn công:** request hợp lệ bị sao chép → endpoint xác minh HMAC vẫn thành công → không kiểm tra delivery ID hoặc idempotency → nhiều pipeline run được tạo → các job phát hành/deploy chạy lặp hoặc tạo trạng thái khó kiểm toán.

**Dấu hiệu cần tìm:** cùng delivery ID xuất hiện nhiều lần; nhiều run ID cùng repository/tag/commit trong thời gian ngắn; artifact digest hoặc release record được ghi lặp; event được nhận sau khi release đã bị thu hồi.

**Kiểm soát phòng ngừa:** xác minh chữ ký trên raw body; lưu delivery ID với unique constraint; dùng idempotency key cho release intent; kiểm tra tag/commit hiện tại; yêu cầu artifact digest và approval; không cho event cũ ghi đè trạng thái mới.

**Ứng phó nếu đã xảy ra:** ngăn các run trùng tiếp tục promote/deploy; xác định run nào đã hoàn tất và digest nào được tạo; kiểm tra môi trường có nhận nhiều lần thay đổi không; thu hồi credential nếu có dấu hiệu bị lộ; bảo toàn event/log; đánh giá trạng thái release hiện tại và chạy lại thao tác cần thiết theo quy trình idempotent.

Nếu provider không cung cấp timestamp có chữ ký, không thể khẳng định request cũ là mới chỉ bằng HMAC. Delivery ID, trạng thái nghiệp vụ hiện tại và idempotency key là các lớp kiểm soát cần thiết.

## 15. Giám sát và kiểm toán đầu vào

Mỗi lần webhook hoặc trigger được nhận cần có một bản ghi đủ để trả lời: ai gửi, qua provider nào, cho repository nào, event gì, payload có được xác minh không, event có mới không, đã được xử lý hay chưa, policy nào quyết định và pipeline run nào được tạo?

Một audit record nên liên kết:

provider → repository/project ID → App/installation → delivery/event ID → event type/action → actor → ref/commit SHA → received timestamp → signature/freshness result → dedup result → policy version → pipeline run ID → outcome

Theo dõi và cảnh báo các tình huống:

- Chữ ký thiếu, sai hoặc được tạo từ secret cũ sau khi xoay vòng.
- Request đến từ repository, installation, issuer hoặc audience không được phép.
- Delivery ID trùng, event cũ, timestamp ngoài cửa sổ hoặc event đến sai thứ tự.
- Số lượng webhook tăng bất thường, body quá lớn hoặc nhiều request thất bại.
- Event hợp lệ nhưng yêu cầu ref, tag, environment hoặc artifact không được phép.
- Một event tạo nhiều pipeline run hoặc một run không có trigger record tương ứng.
- Thay đổi webhook URL, secret, App installation, permission hoặc allowlist event.
- Pipeline được kích hoạt bởi actor hoặc integration mới.

Log cần được bảo vệ khỏi sửa/xóa bởi identity của webhook receiver và pipeline run. Không lưu shared secret, token, chữ ký đầy đủ nếu không cần thiết hoặc payload chứa dữ liệu nhạy cảm. Có thể lưu digest của raw body cùng event ID để hỗ trợ đối chiếu mà không phải giữ toàn bộ nội dung vô thời hạn.

## 16. Ứng phó khi phát hiện webhook hoặc trigger bị lạm dụng

Khi nghi ngờ webhook bị giả mạo, replay hoặc credential bị lộ:

1. **Chặn hành động có tác động:** tạm dừng trigger hoặc workflow có rủi ro, ngăn promote/deploy từ event liên quan.
2. **Giữ bằng chứng:** lưu header cần thiết, delivery ID, body đã lọc, thời điểm nhận, kết quả xác minh, log queue và pipeline run ID.
3. **Xác định phạm vi:** tìm endpoint, provider, repository, installation, secret version, event type và khoảng thời gian bị ảnh hưởng.
4. **Thu hồi hoặc xoay vòng credential:** thay webhook secret, token App hoặc certificate; kiểm tra nơi credential có thể đã được đọc.
5. **Phân loại event:** phân biệt request giả mạo, replay, retry hợp lệ, event cũ và event hợp lệ nhưng yêu cầu hành động trái policy.
6. **Đánh giá tác động pipeline:** kiểm tra runner nào đã chạy, secret nào được cấp, artifact digest nào được tạo và environment nào đã thay đổi.
7. **Khôi phục:** chỉ xử lý lại event sau khi xác minh nguồn, trạng thái hiện tại và idempotency; tạo pipeline run mới từ commit/artifact đã xác minh nếu cần.
8. **Cập nhật kiểm soát:** thu hẹp allowlist, sửa dedup/freshness, bổ sung audit và diễn tập lại tình huống.

Không xóa event hoặc queue record trước khi bảo toàn bằng chứng. Nếu cần tắt endpoint khẩn cấp, ghi lại thời điểm và tác động đến các event hợp lệ đang chờ. Khi credential của một App bị lộ, đánh giá quyền trên mọi repository/installation mà App có thể truy cập.

## 17. Danh sách kiểm tra khi review webhook và trigger

- [ ] Đã liệt kê mọi nguồn trigger: webhook, API, manual, schedule, merge queue và workflow-to-workflow.
- [ ] Mỗi endpoint có owner, provider, repository/project scope và event allowlist.
- [ ] HTTPS được bật; mTLS được cân nhắc cho kết nối dịch vụ phù hợp.
- [ ] Chữ ký được xác minh theo đúng giao thức và trên raw request body.
- [ ] So sánh chữ ký dùng constant-time compare và từ chối header thiếu/sai định dạng.
- [ ] Secret riêng cho từng integration, lưu trong secret manager và có quy trình xoay vòng.
- [ ] Timestamp chỉ được dùng cho freshness khi nó được ký theo giao thức; đồng hồ server được đồng bộ.
- [ ] Delivery ID hoặc idempotency key được lưu bền vững với unique constraint.
- [ ] Xử lý duplicate, retry, concurrent delivery và event đến sai thứ tự.
- [ ] Repository ID, App/installation, event type, action, actor, ref và commit SHA được xác minh.
- [ ] Payload được kiểm tra schema, kích thước, kiểu dữ liệu và allowlist trước khi sử dụng.
- [ ] Dữ liệu do contributor kiểm soát không được nối trực tiếp vào shell, SQL, path hoặc workflow expression.
- [ ] URL trong payload được kiểm soát để tránh SSRF, redirect không tin cậy và tải artifact giả.
- [ ] Pull request từ fork chạy trên runner cô lập, không có secret hoặc quyền phát hành.
- [ ] Trigger production cần actor, approval, environment và artifact digest đáp ứng policy.
- [ ] Mỗi pipeline run liên kết được với trigger record và audit event.
- [ ] Có cảnh báo khi chữ ký sai, replay, event lạ, credential đổi hoặc số lượng trigger bất thường.
- [ ] Có quy trình thu hồi secret, cách ly event, dừng pipeline và xác định artifact/environment bị ảnh hưởng.

## Kết luận

Webhook và trigger là cửa vào của control plane CI/CD. Xác minh chữ ký giúp chứng minh request đến từ bên biết secret hoặc danh tính được tin cậy và body không bị sửa; kiểm tra nguồn, repository, event, action và SHA xác định request có thuộc phạm vi được phép; timestamp hoặc delivery ID hỗ trợ freshness và chống replay theo khả năng của giao thức; idempotency bảo đảm retry không tạo hành động lặp; schema validation và policy giữ dữ liệu không tin cậy trong giới hạn.

Không có một phép kiểm tra đơn lẻ nào đủ bảo vệ toàn bộ luồng. Một webhook có chữ ký hợp lệ vẫn cần kiểm tra quyền và nội dung; một event mới vẫn có thể đến sai thứ tự; một request được xác thực vẫn có thể chứa tên nhánh hoặc tiêu đề pull request do người dùng kiểm soát. Khi từng lớp xác minh được thực thi trước khi pipeline nhận quyền, trigger mới trở thành đầu vào có thể kiểm toán và kiểm soát.
