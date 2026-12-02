# Luân chuyển bí mật trong khi nhiều phiên bản cùng chạy

## 1. Vì sao cần luân chuyển bí mật khi ứng dụng đang hoạt động?

Bí mật (secret) là thông tin nhạy cảm được ứng dụng hoặc hệ thống dùng để xác thực, cấp quyền hay bảo vệ dữ liệu. Ví dụ gồm mật khẩu database, API token, khóa truy cập dịch vụ, private key, chứng thư TLS và khóa mã hóa. Luân chuyển bí mật (secret rotation) là quá trình thay thế một bí mật đang được sử dụng bằng bí mật mới, cập nhật các thành phần phụ thuộc và thu hồi giá trị cũ theo một trình tự có kiểm soát.

Bí mật có thể cần được luân chuyển theo lịch, khi nhân sự hoặc quyền truy cập thay đổi, khi token sắp hết hạn, khi nhà cung cấp yêu cầu hoặc khi nghi ngờ bí mật đã bị lộ. Nếu thay giá trị ngay lập tức trong lúc ứng dụng vẫn có nhiều phiên bản đang chạy, các phiên bản chưa nhận bí mật mới có thể mất kết nối. Điều này thường xảy ra trong các đợt rollout: phiên bản cũ và mới cùng tồn tại trong một khoảng thời gian, mỗi phiên bản có thể giữ cấu hình hoặc kết nối được tạo từ những thời điểm khác nhau.

Ví dụ, dịch vụ orders-api có ba bản sao phiên bản 2.4.1 và đang rollout phiên bản 2.5.0. Cả hai phiên bản đều kết nối đến database bằng một credential. Nếu credential cũ bị thu hồi trước khi mọi bản sao 2.4.1 ngừng sử dụng nó, các yêu cầu đang xử lý hoặc các kết nối mới từ phiên bản cũ có thể thất bại. Quy trình an toàn cần tạo khoảng thời gian tương thích để hai credential cùng hợp lệ, chuyển dần người dùng sang credential mới, xác minh rồi mới thu hồi credential cũ.

Mục tiêu của một lần rotation là:

- Mọi phiên bản còn phục vụ đều có thể xác thực trong giai đoạn chuyển tiếp.
- Bí mật mới được cấp và phân phối qua kênh được bảo vệ.
- Hệ thống xác minh các consumer đã thực sự chuyển sang bí mật mới.
- Bí mật cũ được thu hồi sau khi không còn phụ thuộc hợp lệ.
- Có kế hoạch dừng hoặc phục hồi nếu bước chuyển đổi gặp lỗi.
- Có bằng chứng kiểm toán về phiên bản bí mật, thời điểm và kết quả, nhưng không lưu giá trị bí mật vào log.

## 2. Thành phần tham gia và trạng thái bí mật

Một quy trình rotation thường có bốn vai trò:

| Thành phần | Vai trò |
|---|---|
| Secret issuer/provider | Tạo hoặc cấp bí mật mới, đặt thời hạn và quyền sử dụng |
| Secret manager/distributor | Lưu, kiểm soát truy cập, phân phối và ghi nhận phiên bản bí mật |
| Application consumers | Các phiên bản ứng dụng, worker, job hoặc agent đang sử dụng bí mật |
| Resource/provider được bảo vệ | Database, API, broker hoặc dịch vụ xác minh bí mật khi kết nối |

Không phải mọi secret đều có thể cùng tồn tại hai giá trị. Điều này phụ thuộc vào hệ thống xác thực đích. Một database có thể cho phép hai user riêng biệt cùng có quyền tương đương trong giai đoạn chuyển tiếp; một API provider có thể hỗ trợ nhiều active token; một chứng thư mới có thể được tin cậy song song với chứng thư cũ. Ngược lại, một số dịch vụ chỉ cho phép một key hoạt động tại một thời điểm. Với loại này, cần dùng cơ chế phát hành key phụ, tài khoản thay thế, trust overlap hoặc một lần chuyển đổi có gián đoạn được lập kế hoạch.

Có thể mô hình hóa vòng đời bí mật như sau:

1. **ACTIVE:** bí mật hiện tại đang được consumer sử dụng.
2. **PREPARED:** bí mật mới đã được tạo và lưu an toàn nhưng chưa chuyển toàn bộ consumer sang dùng.
3. **OVERLAP:** bí mật cũ và mới cùng hợp lệ để hỗ trợ các phiên bản đang chạy.
4. **NEW_ACTIVE:** consumer đã chuyển sang bí mật mới; hệ thống đang theo dõi và chờ điều kiện thu hồi.
5. **REVOKED:** bí mật cũ đã bị vô hiệu hóa.
6. **DESTROYED/EXPIRED:** bí mật cũ được xóa hoặc hết hạn theo chính sách lưu giữ.

Trạng thái thực tế có thể khác nhau theo nền tảng. Điểm quan trọng là phân biệt việc tạo bí mật mới, phân phối nó, xác nhận sử dụng và thu hồi bí mật cũ. Chỉ cập nhật một giá trị trong secret manager không chứng minh rằng mọi tiến trình đã nhận hoặc đang dùng giá trị đó.

## 3. Mô hình overlap: giữ hai credential hợp lệ trong thời gian chuyển tiếp

Mô hình overlap cho phép bí mật cũ và mới cùng được chấp nhận trong một khoảng thời gian có giới hạn. Trong thời gian này, từng consumer được chuyển đổi độc lập. Khi mọi consumer hợp lệ đã dùng bí mật mới và không còn kết nối hoặc tác vụ cần bí mật cũ, nhóm vận hành mới thu hồi giá trị cũ.

~~~mermaid
flowchart TD
    A[Credential cũ đang hoạt động] --> B[Tạo credential mới]
    B --> C[Kích hoạt credential mới tại dịch vụ đích]
    C --> D[Phân phối secret mới cho các consumer]
    D --> E[Rollout hoặc reload từng consumer]
    E --> F[Xác minh mọi phiên bản dùng secret mới]
    F --> G{Còn consumer hoặc kết nối dùng secret cũ?}
    G -->|Có| E
    G -->|Không| H[Thu hồi credential cũ]
    H --> I[Theo dõi sau thu hồi và đóng rotation]
~~~

Ví dụ với database hỗ trợ nhiều user:

- User orders_app_v1 đang được các phiên bản hiện tại sử dụng.
- Nhóm tạo user orders_app_v2 với quyền tương đương nhưng giới hạn đúng schema và thao tác cần thiết.
- Secret manager lưu credential của orders_app_v2 thành một version mới.
- Các phiên bản ứng dụng được rollout dần để mở kết nối mới bằng user mới.
- Nhóm xác nhận không còn kết nối hoặc job nào sử dụng orders_app_v1.
- User cũ bị disable hoặc thu hồi quyền; sau thời gian xác minh, credential cũ được xóa theo chính sách.

Cách này giúp tránh phải đổi mật khẩu của một tài khoản dùng chung ngay lập tức. Nó cũng tạo một đường lui trong thời gian overlap: nếu phiên bản mới không kết nối được, consumer chưa chuyển có thể tiếp tục dùng credential cũ trong khi nhóm sửa lỗi. Tuy nhiên, overlap cần có thời hạn và người chịu trách nhiệm. Nếu để hai credential cùng hoạt động vô thời hạn, bề mặt tấn công tăng lên và việc xác định credential nào còn cần thiết trở nên khó khăn.

## 4. Quy trình rotation theo từng giai đoạn

### Giai đoạn 1: Lập danh sách consumer và phụ thuộc

Trước khi tạo bí mật mới, cần biết tất cả nơi đang sử dụng giá trị cũ. Consumer có thể bao gồm:

- Các replica của nhiều phiên bản ứng dụng.
- Background worker, scheduler và cron job.
- Tác vụ migration hoặc batch chạy theo lịch.
- Deployment agent, monitoring agent và hệ thống tích hợp.
- Kết nối lâu dài, connection pool hoặc phiên xác thực được cache.
- Hệ thống khôi phục, tác vụ vận hành hoặc môi trường dự phòng.

Inventory nên ghi loại secret, chủ sở hữu, resource đích, consumer, môi trường, cách reload, thời hạn và quyền liên quan. Không lưu giá trị secret vào inventory. Nếu không xác định được consumer, việc thu hồi có thể làm hỏng một tác vụ ít chạy hoặc một môi trường dự phòng mà nhóm chưa kiểm tra.

Cần phân biệt consumer đang chạy với consumer có thể khởi động lại sau này. Một job chỉ chạy mỗi tuần có thể không xuất hiện trong quan sát của vài phút rollout nhưng vẫn dùng credential cũ khi đến lịch. Vì vậy, cửa sổ quan sát phải bao phủ chu kỳ của các tác vụ quan trọng hoặc phải cập nhật và xác minh chúng theo cách riêng.

### Giai đoạn 2: Tạo bí mật mới và kích hoạt ở resource đích

Tạo giá trị mới bằng cơ chế bảo mật phù hợp: secret manager, hệ thống cấp token, database hoặc PKI. Cấp đúng quyền và thời hạn cần thiết. Với credential truy cập database, user mới chỉ nên có quyền tương đương với các thao tác thực sự cần thiết. Không sao chép quyền quản trị rộng hơn chỉ để tránh lỗi trong quá trình chuyển đổi.

Trước khi phân phối, xác minh credential mới hoạt động bằng một consumer thử nghiệm hoặc một phép kiểm tra kết nối giới hạn. Kiểm tra quyền đọc/ghi cần thiết, database/schema đúng, endpoint và chứng thư phù hợp. Không đưa secret vào command line, log hoặc tài liệu chia sẻ. Việc tạo secret mới chưa đồng nghĩa đã sẵn sàng thu hồi secret cũ.

### Giai đoạn 3: Phân phối secret mới và triển khai consumer tương thích

Lưu bí mật mới dưới version hoặc identifier riêng trong secret manager. Consumer cần có cơ chế xác định version được sử dụng, ví dụ cấu hình tham chiếu tới một secret version cụ thể hoặc một alias có thể chuyển đổi. Việc cập nhật alias có thể giúp chuyển đồng loạt, nhưng chỉ an toàn khi consumer có thể nhận thay đổi và ứng dụng thực sự reload hoặc tạo lại kết nối.

Khi rollout phiên bản mới, cần bảo đảm cả phiên bản cũ còn phục vụ cũng có thể dùng bí mật mới nếu chúng sẽ tồn tại trong overlap. Có hai cách phổ biến:

- Cập nhật secret và reload cấu hình cho các tiến trình đang chạy, nếu ứng dụng và nền tảng hỗ trợ reload an toàn.
- Rollout tiến trình mới với secret mới, chờ readiness rồi thay thế dần tiến trình cũ.

Không nên giả định mọi ứng dụng tự nhận thay đổi secret. Biến môi trường thường được gắn vào tiến trình lúc khởi chạy; thay đổi giá trị trong secret manager hoặc object cấu hình không tự động sửa môi trường của tiến trình đang chạy. File secret được mount có thể được cập nhật theo cơ chế nền tảng, nhưng ứng dụng vẫn cần đọc lại file. Connection pool có thể tiếp tục giữ kết nối đã xác thực bằng credential cũ cho tới khi pool được tạo lại.

### Giai đoạn 4: Chuyển traffic và xác minh

Rollout consumer theo từng nhóm hoặc từng phiên bản. Mỗi nhóm cần đạt readiness và thực hiện được thao tác cần thiết trước khi tiếp tục. Theo dõi:

- Số kết nối thành công bằng credential mới.
- Lỗi xác thực, lỗi phân quyền và số lần retry.
- Số kết nối còn dùng credential cũ.
- Trạng thái connection pool, worker và job định kỳ.
- Tỷ lệ lỗi, độ trễ và chỉ số nghiệp vụ sau khi chuyển traffic.
- Các môi trường phụ, site dự phòng và công cụ vận hành.

Không nên chỉ dựa vào trạng thái deployment đã hoàn tất. Một Pod có thể đã nhận secret mới nhưng vẫn dùng connection pool cũ; một worker cũ có thể chưa khởi động lại; một job định kỳ có thể chưa chạy. Bằng chứng tốt hơn là log sự kiện không chứa giá trị bí mật, metrics theo credential identity hoặc phiên bản, audit log của resource đích và kiểm tra thực tế trên từng consumer.

### Giai đoạn 5: Thu hồi và đóng rotation

Chỉ thu hồi secret cũ khi các điều kiện đã được đáp ứng:

- Mọi consumer đang hoạt động đã chuyển sang secret mới.
- Không còn kết nối, token hoặc phiên xác thực hợp lệ cần secret cũ.
- Worker, job định kỳ, môi trường dự phòng và công cụ vận hành đã được xử lý.
- Thời gian quan sát đủ bao phủ các consumer ít hoạt động.
- Phiên bản mới hoạt động ổn định và có phương án xử lý nếu phát sinh lỗi sau thu hồi.

Thu hồi có thể là disable user, revoke token, xóa key khỏi danh sách active, thu hồi chứng thư hoặc chặn credential tại resource đích. Sau đó, theo dõi lỗi xác thực và thử các luồng quan trọng. Nếu không có lỗi, đánh dấu rotation hoàn tất và xóa giá trị cũ khỏi các vị trí tạm theo chính sách. Không lưu lại plaintext cũ trong ticket, log, chat hoặc biến pipeline để tiện tham khảo.

## 5. Điều phối rotation khi phiên bản cũ và mới cùng chạy

Trong rolling deployment, phiên bản cũ và mới thường cùng tồn tại trong một khoảng thời gian. Mỗi phiên bản có thể khác nhau về cách đọc cấu hình, tên secret, thuật toán xác thực hoặc thời gian giữ kết nối. Thiết kế rotation cần bảo đảm tương thích trong toàn bộ khoảng overlap.

| Phiên bản hoặc consumer | Secret cũ | Secret mới | Điều kiện vận hành |
|---|---|---|---|
| Phiên bản cũ | Được phép trong overlap | Chỉ khi hỗ trợ reload hoặc cấu hình mới | Tiếp tục phục vụ trong lúc rollout |
| Phiên bản mới | Có thể cần trong giai đoạn chuyển tiếp | Được hỗ trợ | Nên ưu tiên secret mới và có kiểm tra rõ ràng |
| Worker cũ | Có thể vẫn sử dụng | Phải được cập nhật theo lịch | Không bỏ sót tác vụ chạy nền |
| Worker mới | Theo contract tương thích | Được hỗ trợ | Xác minh trước khi nhận job |
| Công cụ vận hành | Có thể còn credential lưu riêng | Cần chuyển theo inventory | Không để credential cũ tồn tại ngoài luồng ứng dụng |

Nếu phiên bản cũ không thể đọc secret mới, vẫn có thể triển khai overlap ở resource đích bằng cách duy trì cả hai credential. Phiên bản cũ tiếp tục dùng secret cũ, phiên bản mới dùng secret mới; sau khi phiên bản cũ và mọi consumer cũ được thay thế, credential cũ mới bị thu hồi. Đây thường là cách đơn giản và an toàn hơn so với cố gắng thay đổi cấu hình của một tiến trình không hỗ trợ reload.

Nếu resource đích chỉ cho phép một credential, cần một thiết kế chuyển tiếp khác. Có thể tạo một tài khoản hoặc token phụ nếu nền tảng hỗ trợ, thêm lớp proxy xác thực, hoặc lên kế hoạch chuyển đổi có thời gian gián đoạn. Không nên giả định rằng thay mật khẩu một tài khoản sẽ giữ các kết nối hiện hữu hay cho phép phiên bản cũ tạo kết nối mới. Hành vi phụ thuộc vào database, API provider và chính sách phiên.

### Ví dụ lịch chuyển đổi trong một rollout

Giả sử có hai replica phiên bản 2.4.1 và hai replica phiên bản 2.5.0. Credential mới đã được tạo và cả hai phiên bản có thể xác thực bằng credential tương ứng.

| Thời điểm | Hành động | Trạng thái mong đợi |
|---|---|---|
| T0 | Tạo credential mới và kích hoạt ở database | Credential cũ và mới đều hợp lệ |
| T1 | Cập nhật secret cho phiên bản 2.5.0 | Replica mới kết nối bằng credential mới |
| T2 | Thay dần replica 2.4.1 hoặc cập nhật consumer cũ | Không còn replica phụ thuộc credential cũ |
| T3 | Kiểm tra worker, job và connection pool | Không còn consumer hoặc kết nối cũ |
| T4 | Thu hồi credential cũ | Tất cả yêu cầu mới dùng credential mới |
| T5 | Theo dõi sau thu hồi và đóng rotation | Không có lỗi xác thực phát sinh |

Lịch này chỉ là ví dụ. Khoảng thời gian giữa các bước cần dựa trên thời gian rollout, thời gian sống của token, thời gian giữ connection pool và chu kỳ chạy của tác vụ nền. Không đặt một khoảng chờ cố định thay cho việc xác minh consumer.

## 6. Những loại bí mật có cách rotation khác nhau

### Mật khẩu database và credential dịch vụ

Nếu database hỗ trợ nhiều user hoặc nhiều credential, tạo user mới với quyền tối thiểu, cập nhật consumer và thu hồi user cũ sau khi xác minh. Nếu chỉ có một user, kiểm tra khả năng đặt hai password, credential phụ hoặc cơ chế quản lý danh tính tích hợp. Connection pool cần được tạo lại để các kết nối mới xác thực bằng credential mới; kết nối cũ có thể vẫn sống cho tới khi đóng hoặc hết thời gian chờ.

### API token

Một API provider có thể cho phép nhiều token active cùng lúc. Tạo token mới với scope và audience giới hạn, cập nhật consumer, theo dõi request theo token identity rồi revoke token cũ. Nếu token có TTL ngắn và được cấp tự động, có thể dùng cơ chế cấp mới trước khi token cũ hết hạn (renewal) thay cho rotation thủ công theo lịch. Tuy nhiên, cần xử lý trường hợp cấp mới thất bại và tránh để ứng dụng rơi vào trạng thái không còn token hợp lệ.

### Chứng thư TLS và CA

Rotation chứng thư máy chủ thường cần bảo đảm client tin cậy chứng thư mới trước khi server chuyển sang dùng nó. Với thay đổi CA, có thể phân phối trust bundle chứa CA cũ và mới, cập nhật client để tin cả hai, thay chứng thư server, xác minh kết nối rồi mới gỡ CA cũ. Nếu thay chứng thư mà client chưa tin CA mới, kết nối TLS sẽ thất bại. Cần theo dõi thời hạn, SAN/hostname, chain, thuật toán và khả năng reload chứng thư của tiến trình.

### Khóa mã hóa dữ liệu

Rotation khóa mã hóa cần phân biệt khóa dùng để mã hóa dữ liệu mới với khóa cần để giải mã dữ liệu đã tồn tại. Một chiến lược thường gặp là tạo khóa mới để mã hóa bản ghi mới, đồng thời giữ khóa cũ ở trạng thái chỉ giải mã trong khi dữ liệu cũ được re-encrypt hoặc được đọc và ghi lại theo kế hoạch. Với envelope encryption, có thể dùng key-encryption-key mới để mã hóa lại data-encryption-key mà không cần giải mã và mã hóa lại toàn bộ dữ liệu lớn, tùy thiết kế. Không được xóa khóa cũ trước khi mọi dữ liệu, backup và bản sao cần thiết đã có thể giải mã bằng khóa được giữ lại.

## 7. Xử lý lỗi và rollback trong lúc rotation

Rotation có thể thất bại ở nhiều giai đoạn. Cách phản ứng phụ thuộc vào thời điểm phát hiện lỗi:

| Thời điểm lỗi | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Tạo secret mới | Provider từ chối hoặc cấp thiếu quyền | Giữ nguyên credential cũ, sửa quyền hoặc yêu cầu cấp lại |
| Kích hoạt credential mới | Không thể xác thực hoặc quyền không đủ | Không chuyển consumer; kiểm tra scope, endpoint và chính sách |
| Phân phối secret | Consumer không nhận được version mới | Dừng rollout nhóm tiếp theo, kiểm tra secret manager và quyền đọc |
| Reload hoặc khởi động lại | Readiness fail, lỗi kết nối hoặc cấu hình sai | Giữ consumer cũ nếu còn khỏe; sửa cấu hình hoặc quay lại phiên bản trước |
| Chuyển traffic | Tỷ lệ lỗi hoặc độ trễ tăng | Dừng rollout, giảm hoặc chuyển traffic về nhóm ổn định |
| Sau khi thu hồi | Consumer chưa phát hiện dùng credential cũ | Khôi phục khả năng xác thực theo quy trình khẩn cấp, cập nhật consumer bị bỏ sót và rotation lại có kiểm soát |

Trong giai đoạn overlap, rollback thường có nghĩa là dừng chuyển đổi và tiếp tục dùng credential cũ cho những consumer chưa chuyển, miễn là credential cũ vẫn an toàn và chưa bị thu hồi. Nếu secret mới bị nghi ngờ lộ, cần revoke secret mới và tạo giá trị khác. Nếu secret cũ đã bị lộ, không nên bật lại nó chỉ để rollback; cần sửa consumer hoặc chuyển traffic sang phiên bản tương thích với credential an toàn khác.

Sau khi credential cũ đã bị thu hồi, rollback không còn đơn giản là quay lại phiên bản ứng dụng cũ. Phiên bản cũ có thể chỉ biết secret cũ. Cần bảo đảm phiên bản cũ có thể nhận secret mới hoặc giữ một bản phát hành tương thích đã được kiểm thử. Nếu không, phải ưu tiên sửa hoặc rollout tiến về phía trước bằng một phiên bản có thể dùng credential hiện hành.

Quy trình incident nên xác định ai có quyền revoke, ai có quyền cấp credential mới, cách liên lạc với chủ sở hữu dịch vụ và cách xác minh mọi consumer đã chuyển. Không gửi giá trị secret qua ticket hoặc chat khi phối hợp xử lý.

## 8. Quan sát và bằng chứng xác minh

Rotation cần được quan sát giống một thay đổi production. Các tín hiệu hữu ích gồm:

- Số lượng request hoặc connection theo credential ID/version, không chứa giá trị secret.
- Tỷ lệ xác thực thành công và thất bại theo consumer, phiên bản và môi trường.
- Số kết nối còn mở bằng danh tính cũ.
- Lỗi reload secret, lỗi đọc secret manager hoặc lỗi refresh token.
- Thời điểm phát hành và thu hồi, cùng trạng thái từng consumer.
- Audit event của secret manager và resource đích.

Tránh ghi secret, token, private key, header Authorization hoặc connection string đầy đủ vào log. Nếu cần liên kết sự kiện, dùng một identifier không nhạy cảm như secret version ID, key ID hoặc tên service account. Log cần đủ để trả lời ai đã truy cập, consumer nào đã chuyển, lúc nào credential cũ bị thu hồi và kết quả ra sao.

Một rotation chỉ nên được đánh dấu hoàn tất khi có bằng chứng cho tất cả consumer trong phạm vi, gồm cả worker, job ít chạy, hệ thống dự phòng và công cụ vận hành. Nếu một consumer không thể xác minh, cần ghi rõ ngoại lệ và quyết định xử lý có chủ sở hữu; không coi việc không nhìn thấy lỗi là bằng chứng nó không còn sử dụng credential cũ.

## 9. Checklist lập kế hoạch và thực hiện rotation

**Trước khi bắt đầu:**

- [ ] Xác định loại secret, resource đích, chủ sở hữu và lý do rotation.
- [ ] Lập inventory toàn bộ ứng dụng, replica, worker, job và công cụ dùng secret.
- [ ] Kiểm tra resource đích có hỗ trợ nhiều credential hoặc trust overlap không.
- [ ] Xác định cách consumer nhận secret mới: reload, restart, rollout hay refresh token.
- [ ] Xác định cửa sổ overlap dựa trên TTL, connection lifetime và lịch tác vụ.
- [ ] Chuẩn bị phương án rollback, quyền khẩn cấp và người chịu trách nhiệm.
- [ ] Xác nhận log và metrics không làm lộ giá trị bí mật.

**Trong khi chuyển đổi:**

- [ ] Tạo secret mới và cấp quyền tối thiểu.
- [ ] Kích hoạt secret mới tại resource đích.
- [ ] Lưu version mới trong secret manager và kiểm tra quyền phân phối.
- [ ] Chuyển từng nhóm consumer, theo dõi readiness và lỗi xác thực.
- [ ] Tạo lại connection pool hoặc refresh token khi cần.
- [ ] Xác minh các worker, job định kỳ, môi trường phụ và công cụ vận hành.
- [ ] Dừng rollout nếu có consumer không tương thích hoặc chỉ số lỗi vượt ngưỡng.

**Trước khi thu hồi secret cũ:**

- [ ] Không còn consumer hợp lệ nào phụ thuộc secret cũ.
- [ ] Không còn connection, token hoặc phiên xác thực cần secret cũ.
- [ ] Khoảng quan sát bao phủ các tác vụ ít chạy hoặc đã có xác minh riêng.
- [ ] Phiên bản ứng dụng có thể tiếp tục hoạt động bằng secret hiện hành.
- [ ] Có phương án xử lý nếu phát hiện consumer bị bỏ sót.

**Sau khi thu hồi:**

- [ ] Xác minh kết nối và luồng nghiệp vụ vẫn hoạt động.
- [ ] Theo dõi lỗi xác thực và audit log của resource đích.
- [ ] Xóa bản sao tạm của secret cũ theo chính sách.
- [ ] Ghi nhận version mới, thời điểm chuyển đổi, thời điểm thu hồi và người thực hiện.
- [ ] Cập nhật inventory, lịch rotation và hướng dẫn khôi phục.

## 10. Nguyên tắc thiết kế để rotation không làm gián đoạn phát hành

Ứng dụng nên được thiết kế để có thể thay secret mà không phải thay mã nguồn. Secret được tham chiếu qua secret manager hoặc cơ chế phân phối có kiểm soát; ứng dụng cần hỗ trợ reload an toàn hoặc có quy trình rollout tạo tiến trình mới. Các client cần quản lý connection pool, token refresh và thời gian sống của phiên xác thực một cách rõ ràng.

Resource đích nên hỗ trợ ít nhất một cơ chế chuyển tiếp: nhiều credential cùng hợp lệ, key phụ, trust bundle có nhiều CA hoặc một lớp trung gian cho phép chuyển đổi. Với hệ thống không hỗ trợ overlap, cần nhận diện giới hạn đó từ giai đoạn thiết kế và lập kế hoạch thời gian gián đoạn hoặc chuyển đổi có điều phối.

Quy trình rotation cần có trạng thái, thời hạn overlap, điều kiện thu hồi và bằng chứng hoàn tất. Mỗi secret cần có chủ sở hữu, lịch xem xét, chính sách TTL và cách xử lý khi bị lộ. Việc tự động hóa có thể tạo secret, cập nhật tham chiếu, rollout consumer và thu thập tín hiệu; bước thu hồi vẫn cần dựa trên điều kiện xác minh rõ ràng. Nếu một consumer chưa được xác minh, rotation cần giữ trạng thái chuyển tiếp và xử lý ngoại lệ trước khi đóng.

Khi nhiều phiên bản cùng chạy, bí mật mới phải được triển khai theo khả năng tương thích của từng consumer. Giữ credential cũ và mới hợp lệ trong một khoảng overlap có kiểm soát, chuyển và xác minh từng consumer, rồi mới thu hồi giá trị cũ là nền tảng để rotation diễn ra an toàn mà không làm gián đoạn dịch vụ.
