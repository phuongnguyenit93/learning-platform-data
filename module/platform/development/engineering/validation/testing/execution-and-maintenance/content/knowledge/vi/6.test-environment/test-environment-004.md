# Phát hiện configuration drift giữa các môi trường

Cùng một ứng dụng có thể hoạt động khác nhau ở development, testing, staging và production vì mỗi môi trường có mục đích, tài nguyên và chính sách riêng. Một số khác biệt là có chủ đích, chẳng hạn endpoint dịch vụ, số lượng instance hoặc giới hạn tài nguyên. Vấn đề xuất hiện khi cấu hình thực tế lệch khỏi cấu hình đã được phê duyệt, hoặc một môi trường không còn tuân thủ các quy tắc chung mà nhóm dựa vào để kiểm thử và phát hành.

Hiện tượng đó được gọi là **configuration drift** (sai lệch cấu hình). Drift có thể làm cho lỗi chỉ xuất hiện ở một môi trường, khiến kết quả kiểm thử không thể tái lập, tạo ra rủi ro bảo mật hoặc làm quá trình triển khai thất bại. Nếu chỉ so sánh các file cấu hình trong repository, nhóm có thể bỏ sót những thay đổi được áp dụng trực tiếp trên máy chủ, nền tảng điều phối, dịch vụ cấu hình động hoặc hệ thống feature flag.

Bài học này trình bày cách phát hiện drift giữa các môi trường bằng cách xác định nguồn chuẩn, thu thập trạng thái hiệu lực, chuẩn hóa và so sánh dữ liệu, phân loại khác biệt theo chính sách, tích hợp kiểm tra vào CI/CD và khắc phục có kiểm soát. Mục tiêu là nhận diện đúng sai lệch ngoài dự kiến mà vẫn giữ được những khác biệt môi trường hợp lệ.

Sau bài học, người học có thể:

- Giải thích configuration drift và phân biệt drift với khác biệt cấu hình có chủ đích.
- Xác định nguồn chuẩn và các lớp cấu hình cần quan sát ở mỗi môi trường.
- Xây dựng baseline, environment contract và quy tắc cho phép khác biệt.
- Thu thập trạng thái mong muốn và trạng thái hiệu lực để so sánh.
- Chuẩn hóa dữ liệu, phát hiện sai lệch và phân loại mức độ ảnh hưởng.
- Tích hợp phát hiện drift vào pipeline, kiểm thử và hoạt động giám sát định kỳ.
- Khắc phục drift an toàn, giữ lại dấu vết và tránh ghi đè thay đổi hợp lệ.
- Lưu bằng chứng để tái hiện và điều tra lỗi liên môi trường.

## 1. Hiểu đúng configuration drift

### 1.1. Configuration drift là gì?

Configuration drift xảy ra khi cấu hình thực tế của một hệ thống hoặc môi trường khác với trạng thái mong muốn đã được định nghĩa và phê duyệt. Trạng thái thực tế có thể khác ở một khóa đơn lẻ, một tập cấu hình, phiên bản dịch vụ, tham số triển khai hoặc quy tắc feature flag.

Ví dụ, nhóm đã chuẩn hóa môi trường staging sử dụng timeout API là 3.000 ms. Một lần chỉnh sửa thủ công đặt timeout trên một instance thành 8.000 ms. File cấu hình trong repository vẫn ghi 3.000 ms, nhưng ứng dụng đang chạy với 8.000 ms. Đây là drift vì trạng thái hiệu lực không còn khớp với baseline đã duyệt.

Drift có thể xuất hiện ở nhiều lớp:

- Cấu hình ứng dụng: timeout, giới hạn, locale, múi giờ hoặc feature flag.
- Cấu hình nền tảng: biến môi trường, manifest triển khai, tài nguyên container hoặc chính sách mạng.
- Dịch vụ phụ thuộc: endpoint, phiên bản API, connection pool hoặc cấu hình broker.
- Dữ liệu và schema: phiên bản migration, trạng thái seed hoặc cấu trúc dữ liệu cần thiết cho kiểm thử.
- Quyền và bảo mật: role, policy, scope hoặc cấu hình TLS.
- Cấu hình động: giá trị được thay đổi từ control plane trong khi ứng dụng đang chạy.

Không phải mọi khác biệt giữa hai môi trường đều là drift. Drift chỉ được xác định khi có một trạng thái mong muốn hoặc một quy tắc được phê duyệt để làm chuẩn so sánh.

### 1.2. Khác biệt có chủ đích và sai lệch ngoài dự kiến

Development, staging và production thường cần cấu hình khác nhau. Nếu so sánh trực tiếp mọi giá trị và yêu cầu chúng giống hệt nhau, hệ thống phát hiện sẽ tạo nhiều cảnh báo sai.

Ví dụ:

| Thuộc tính | Development | Staging | Production | Đánh giá |
|---|---|---|---|---|
| Payment endpoint | Mock | Sandbox | Nhà cung cấp thật | Khác biệt có chủ đích |
| Log level | DEBUG | INFO | WARN | Khác biệt có chủ đích |
| TLS bắt buộc | Có | Có | Có | Quy tắc chung |
| Kiểm tra authorization API | Bật | Bật | Bật | Quy tắc chung |
| Timeout API | 5 giây | 3 giây | 3 giây | Cần so với baseline từng môi trường |
| Tắt xác thực API | Có thể trong mock cô lập | Không | Không | Chỉ hợp lệ trong phạm vi được cho phép |

Để phân loại chính xác, hãy chia cấu hình thành ba nhóm:

1. **Invariant (quy tắc bất biến):** phải đúng ở mọi môi trường, ví dụ không ghi secret vào log hoặc API nhạy cảm phải xác minh quyền.
2. **Environment-specific (theo môi trường):** được phép khác nhau nhưng phải khớp baseline riêng, ví dụ endpoint, số replica, giới hạn tài nguyên.
3. **Runtime-dynamic (thay đổi trong lúc chạy):** được phép thay đổi theo thời điểm hoặc ngữ cảnh, nhưng cần có nguồn, phạm vi, thời hạn và lịch sử thay đổi rõ ràng.

Một giá trị chỉ được xem là khác biệt có chủ đích khi có quy tắc hoặc phê duyệt tương ứng. Không nên mặc định chấp nhận khác biệt chỉ vì nó xuất hiện lâu ngày.

### 1.3. Phân biệt drift với các loại thay đổi khác

| Hiện tượng | Ý nghĩa | Cách xử lý |
|---|---|---|
| Configuration drift | Runtime khác baseline hoặc policy đã duyệt | Xác định nguồn thay đổi, mức độ ảnh hưởng và khắc phục |
| Thay đổi cấu hình được phê duyệt | Giá trị thay đổi qua quy trình có review | Cập nhật baseline và phiên bản |
| Data drift | Phân phối hoặc nội dung dữ liệu thay đổi theo thời gian | Kiểm tra dữ liệu, schema và tính đại diện |
| Version skew | Các thành phần chạy phiên bản không tương thích hoặc không đồng bộ | Đối chiếu release manifest và dependency |
| Secret rotation | Secret được thay phiên bản theo chính sách | Xác minh tham chiếu, thời hạn và khả năng kết nối |
| Runtime scaling | Tài nguyên thay đổi tự động theo tải | So với policy autoscaling, không so sánh số lượng tức thời như cấu hình tĩnh |

Một số thay đổi có thể tạo ra drift nếu chúng vượt khỏi chính sách. Ví dụ, autoscaling từ 3 lên 5 instance là bình thường nếu nằm trong giới hạn đã định nghĩa; tăng lên 20 instance ngoài giới hạn có thể là sai lệch cần điều tra.

## 2. Xác định nguồn chuẩn và phạm vi so sánh

Phát hiện drift bắt đầu bằng câu hỏi: **trạng thái nào được xem là đúng?** Nếu mỗi nhóm dùng một file hoặc một bảng khác nhau làm chuẩn, công cụ so sánh không thể đưa ra kết luận đáng tin cậy.

### 2.1. Xác định nguồn chuẩn (source of truth)

Nguồn chuẩn có thể là:

- Cấu hình được quản lý trong repository và có review.
- Infrastructure as Code (IaC) mô tả tài nguyên hạ tầng mong muốn.
- Manifest hoặc chart dùng để triển khai ứng dụng.
- Hệ thống quản lý cấu hình tập trung.
- Dịch vụ quản lý feature flag với phiên bản hoặc lịch sử thay đổi.
- Policy được nhóm vận hành và bảo mật phê duyệt.
- Release manifest ghi phiên bản ứng dụng và dịch vụ phụ thuộc.

Không nhất thiết mọi giá trị đều nằm trong một nguồn duy nhất. Có thể có một nguồn chuẩn cho hạ tầng, một nguồn cho cấu hình ứng dụng và một nguồn cho feature flag. Khi đó cần lập bản đồ quyền sở hữu và quy tắc hợp nhất.

Với mỗi nhóm cấu hình, ghi rõ:

- Nguồn chuẩn nào quản lý giá trị mong muốn.
- Ai sở hữu và có quyền thay đổi.
- Quy trình review và phê duyệt.
- Cách phiên bản hóa và khôi phục.
- Cách lấy trạng thái hiệu lực.
- Những khác biệt nào được phép theo môi trường.

Không lấy trạng thái runtime hiện tại làm baseline mới chỉ vì nó đang chạy. Làm như vậy có thể biến một sai lệch chưa điều tra thành trạng thái được chấp nhận.

### 2.2. Phân loại các lớp cấu hình

Một danh mục cấu hình giúp nhóm xác định phạm vi kiểm tra:

| Lớp | Ví dụ thuộc tính | Bằng chứng có thể dùng |
|---|---|---|
| Ứng dụng | Timeout, retry, locale, giới hạn nghiệp vụ | Runtime config snapshot |
| Triển khai | Image tag, command, environment variable, replica policy | Deployment manifest và trạng thái nền tảng |
| Mạng | DNS, route, ingress, TLS, firewall policy | Network policy và kết quả kiểm tra endpoint |
| Dữ liệu | Schema version, migration, seed version | Migration report và data setup manifest |
| Phụ thuộc | API endpoint, broker, cache, database version | Service registry và health/readiness result |
| Bảo mật | Role, permission, policy, secret reference | Policy report và metadata secret |
| Feature flag | Default, targeting, rule version, rollout state | Flag snapshot và evaluation event |
| Quan sát hệ thống | Log level, trace sampling, metric configuration | Observability configuration snapshot |

Không phải lớp nào cũng cần so sánh mọi phút. Cấu hình tĩnh có thể kiểm tra sau deploy và theo lịch; cấu hình động cần theo dõi sự kiện thay đổi; chính sách bảo mật có thể cần kiểm tra thường xuyên hơn theo mức rủi ro.

### 2.3. Xây dựng environment contract

Environment contract mô tả điều kiện một môi trường phải đáp ứng. Nó bao gồm cả giá trị được phép khác nhau và quy tắc phải giống nhau.

Ví dụ, contract cho staging có thể nêu:

- Dùng build và commit được chỉ định cho đợt kiểm thử.
- Payment provider phải ở chế độ sandbox.
- TLS phải được bật cho endpoint được công bố.
- Authorization phải được kiểm tra ở API.
- Feature flag coupon_v2 chỉ bật cho tenant QA.
- Timeout API nằm trong khoảng 2.000–4.000 ms.
- Database schema phải tương thích với phiên bản ứng dụng.
- Secret được nạp từ kho quản lý bí mật, không xuất hiện trong log.

Contract nên có owner, phiên bản, phạm vi áp dụng và ngày review. Khi yêu cầu thay đổi, cập nhật contract thông qua review thay vì thêm ngoại lệ thủ công vào công cụ phát hiện.

### 2.4. So sánh ngang và so sánh với baseline

Có hai cách so sánh bổ sung cho nhau:

- **So sánh với baseline của từng môi trường:** kiểm tra staging với cấu hình staging đã duyệt, production với cấu hình production đã duyệt.
- **So sánh ngang giữa các môi trường:** kiểm tra các invariant hoặc quan hệ tương thích phải được duy trì, ví dụ tất cả môi trường đều bật TLS hoặc dùng cùng major version của schema.

Không nên yêu cầu hai môi trường có cùng toàn bộ cấu hình. Cần xác định thuộc tính nào phải giống, thuộc tính nào được phép khác và thuộc tính nào có ngưỡng hoặc quan hệ thay vì giá trị cố định.

## 3. Thu thập trạng thái mong muốn và trạng thái thực tế

Một phép so sánh chỉ tốt khi hai phía phản ánh cùng phạm vi và cùng thời điểm hợp lý.

### 3.1. Desired state và actual state

- **Desired state:** trạng thái được định nghĩa trong nguồn chuẩn, baseline hoặc environment contract.
- **Actual state:** trạng thái được triển khai hoặc đang có hiệu lực trong môi trường.
- **Effective state:** giá trị cuối cùng ứng dụng thực sự sử dụng sau khi hợp nhất default, file, biến môi trường, cấu hình động và context.

Ba trạng thái này có thể khác nhau. Ví dụ, desired state khai báo timeout 3.000 ms; manifest triển khai cũng có 3.000 ms; nhưng một biến môi trường được cấp cho container ghi đè thành 8.000 ms. Nếu chỉ so sánh repository với manifest, drift runtime sẽ bị bỏ sót.

Vì vậy, với các khóa có ảnh hưởng tới hành vi, nên thu thập cả cấu hình triển khai và cấu hình hiệu lực của ứng dụng. Cách lấy effective state cần được thiết kế an toàn, giới hạn quyền và không làm lộ secret.

### 3.2. Thu thập theo cùng một thời điểm

Nếu lấy baseline lúc 09:00 và trạng thái runtime lúc 11:30, một thay đổi được phê duyệt trong khoảng thời gian đó có thể bị nhận nhầm là drift.

Một snapshot nên ghi:

- Môi trường và phạm vi thành phần.
- Thời điểm bắt đầu và kết thúc thu thập.
- Build, commit và phiên bản dịch vụ.
- Phiên bản baseline/config set.
- Nguồn dữ liệu và trạng thái thu thập.
- Mã lần chạy hoặc correlation ID.
- Các thành phần không thể đọc được và lý do.

Với hệ thống phân tán, không phải mọi thành phần đều có thể được chụp tại cùng một mili giây. Hãy ghi rõ khoảng thời gian snapshot và xác định cách xử lý nếu cấu hình thay đổi trong lúc thu thập.

### 3.3. Thu thập an toàn

Không nên tạo một endpoint công khai trả về toàn bộ cấu hình runtime. Thay vào đó:

- Dùng API quản trị nội bộ có xác thực và phân quyền.
- Chỉ xuất những khóa cần so sánh.
- Loại bỏ hoặc che giá trị secret, token và dữ liệu cá nhân.
- Lưu tham chiếu và phiên bản secret thay vì giá trị.
- Ghi lại trạng thái secret đã được nạp và còn hiệu lực theo cơ chế an toàn.
- Giới hạn thời gian lưu và quyền truy cập snapshot.

Không nên hash secret rồi công khai hash như một cách che giấu phổ quát. Với secret có miền giá trị nhỏ hoặc dễ đoán, hash có thể bị dò ngược. Hãy so sánh tham chiếu, version metadata hoặc trạng thái xác minh từ secret manager.

### 3.4. Kiểm tra tính đầy đủ của snapshot

Snapshot không đầy đủ có thể tạo kết luận sai. Ví dụ, collector đọc được cấu hình từ hai trong ba instance rồi báo toàn bộ môi trường khớp baseline.

Trước khi so sánh, xác nhận:

- Đã thu thập đủ thành phần thuộc phạm vi.
- Không có lỗi quyền truy cập hoặc timeout bị bỏ qua.
- Schema của snapshot đúng phiên bản.
- Các khóa bắt buộc đều có mặt.
- Giá trị không bị cắt hoặc chuyển kiểu sai.
- Mọi instance hoặc shard cần thiết đều được đại diện.
- Snapshot có timestamp và mã môi trường rõ ràng.

Nếu thiếu dữ liệu, kết quả phải là **INCOMPLETE** hoặc **UNKNOWN**, không phải PASS.

## 4. Chuẩn hóa dữ liệu trước khi so sánh

Hai bản ghi có thể khác cách trình bày nhưng có cùng ý nghĩa. Ngược lại, hai chuỗi trông gần giống có thể tạo ra hành vi khác. Chuẩn hóa giúp phép so sánh tập trung vào ý nghĩa cấu hình.

### 4.1. Chuẩn hóa có kiểm soát

Một số thao tác có thể cần thiết:

- Sắp xếp khóa trong object/map để thứ tự serialization không tạo diff giả.
- Chuẩn hóa kiểu số, đơn vị và biểu diễn boolean.
- Chuẩn hóa đường dẫn hoặc hostname theo quy tắc của hệ thống.
- Chuẩn hóa khoảng trắng nếu giá trị không mang ý nghĩa khoảng trắng.
- Loại bỏ timestamp hoặc ID sinh tự động khỏi phép so sánh nếu chúng không thuộc policy.
- Chuẩn hóa phiên bản theo quy tắc tương thích đã thống nhất.

Không xóa trường chỉ vì nó thường thay đổi. Nếu một timestamp phản ánh thời điểm cập nhật cấu hình hoặc một version ID quyết định hành vi, nó có thể là bằng chứng quan trọng và phải được giữ lại.

Với mảng, không được tự động sắp xếp nếu thứ tự phần tử có ý nghĩa. Ví dụ, thứ tự rule trong một danh sách policy có thể quyết định rule nào được áp dụng trước.

### 4.2. So sánh theo ngữ nghĩa

Có thể chia khóa thành các loại so sánh:

| Kiểu thuộc tính | Phương pháp so sánh | Ví dụ |
|---|---|---|
| Giá trị chính xác | Equality | payment_provider phải là sandbox |
| Tập giá trị | Membership | log level thuộc INFO/WARN/ERROR |
| Khoảng giá trị | Range | timeout từ 2.000 đến 4.000 ms |
| Phiên bản | Compatibility rule | schema version phải tương thích với ứng dụng |
| Quan hệ liên trường | Cross-field validation | retry và timeout phải nằm trong ngân sách request |
| Quy tắc bảo mật | Policy assertion | endpoint nhạy cảm phải yêu cầu TLS và authorization |
| Tham chiếu | Reference/version match | secret reference trỏ tới phiên bản được cấp |

Không nên dùng một phép so sánh chuỗi chung cho mọi loại cấu hình. Policy cần mô tả ý nghĩa và điều kiện chấp nhận của từng thuộc tính.

### 4.3. Hash và fingerprint cấu hình

Fingerprint là mã tóm tắt được tính từ dữ liệu đã chuẩn hóa. Nó giúp nhận biết một tập cấu hình có thay đổi hay không mà không cần hiển thị toàn bộ dữ liệu trong dashboard.

Quy trình điển hình:

1. Chọn các trường được phép đưa vào fingerprint.
2. Chuẩn hóa theo schema.
3. Loại bỏ trường biến động không có ý nghĩa đối với so sánh.
4. Tuần tự hóa theo định dạng ổn định.
5. Tính hash từ dữ liệu đã lọc.
6. Lưu fingerprint cùng phiên bản schema, baseline và timestamp.

Fingerprint chỉ cho biết nội dung trong phạm vi được chọn có thay đổi. Nó không giải thích thay đổi ở đâu và không thay thế diff chi tiết. Cần lưu báo cáo khác biệt để điều tra.

Không đưa secret hoặc giá trị nhạy cảm vào fingerprint công khai. Có thể dùng ID phiên bản secret hoặc trạng thái tham chiếu được phép so sánh.

## 5. Phân loại và đánh giá drift

Không phải mọi sai lệch đều có cùng mức độ ảnh hưởng. Phân loại giúp quyết định chặn pipeline, cảnh báo, tạo defect hoặc chấp nhận ngoại lệ có thời hạn.

### 5.1. Các loại drift thường gặp

| Loại drift | Ví dụ | Tác động có thể có |
|---|---|---|
| Thiếu cấu hình | Một instance thiếu biến môi trường bắt buộc | Khởi động lỗi hoặc dùng default ngoài dự kiến |
| Sai giá trị | Timeout hoặc retry khác baseline | Hành vi không nhất quán, test flaky |
| Sai phiên bản | Một dịch vụ dùng image tag cũ | Không tương thích API hoặc schema |
| Sai nguồn | Runtime bị override bằng giá trị thủ công | Khó tái lập và khó truy nguyên |
| Sai targeting | Flag bật cho tenant ngoài phạm vi | Lộ tính năng hoặc hành vi sai |
| Drift bảo mật | TLS, role hoặc policy bị nới lỏng | Tăng nguy cơ truy cập trái phép |
| Drift tài nguyên | CPU/memory limit hoặc replica policy lệch | Thiếu tài nguyên hoặc chi phí tăng |
| Drift dữ liệu/schema | Migration chưa đồng bộ | Lỗi truy vấn hoặc dữ liệu không nhất quán |

### 5.2. Mức độ nghiêm trọng

Có thể dùng một thang phân loại thống nhất:

- **Critical:** vi phạm bảo mật, dữ liệu, quyền truy cập hoặc có nguy cơ tác động production nghiêm trọng.
- **High:** làm sai hành vi nghiệp vụ quan trọng, phá vỡ tương thích hoặc khiến môi trường không thể kiểm thử đáng tin cậy.
- **Medium:** sai lệch ảnh hưởng một phần chức năng hoặc làm kết quả giữa các môi trường khó so sánh.
- **Low:** khác biệt nhỏ, đã hiểu tác động và không ảnh hưởng mục tiêu kiểm thử hiện tại.
- **Informational:** thay đổi đã được phê duyệt hoặc chỉ cần ghi nhận để truy vết.

Mức độ phải dựa trên policy và tác động thực tế. Một timeout lệch nhỏ có thể là Medium ở staging nhưng High nếu ảnh hưởng SLA của production. Không nên phân loại chỉ dựa trên số lượng khóa khác nhau.

### 5.3. Policy cho phép khác biệt

Một policy drift nên xác định:

- Khóa hoặc nhóm tài nguyên cần kiểm tra.
- Môi trường và phạm vi áp dụng.
- Giá trị chính xác, tập giá trị, khoảng hoặc quan hệ hợp lệ.
- Ngoại lệ được phép và lý do.
- Mức độ nghiêm trọng khi vi phạm.
- Hành động: fail, block, warn hoặc chỉ ghi nhận.
- Owner và thời hạn review ngoại lệ.

Ví dụ:

    policy_id: STG-CONFIG-BASELINE-04
    environment: staging
    rules:
      - key: payment_provider
        expected: sandbox
        severity: critical
        action: block
      - key: request_timeout_ms
        allowed_range: [2000, 4000]
        severity: medium
        action: warn
      - key: authorization_required
        expected: true
        severity: critical
        action: block
    exceptions:
      - key: replica_count
        allowed_range: [2, 5]
        reason: autoscaling policy
        owner: platform-team

Đây là cấu trúc minh họa. Cú pháp và cách biểu diễn policy cần theo công cụ thực tế. Ngoại lệ phải có thời hạn và owner, không nên tạo wildcard rộng để bỏ qua cả một nhóm cấu hình.

### 5.4. Phân biệt cảnh báo và lỗi chặn

Một sai lệch nên chặn pipeline nếu nó vi phạm điều kiện bắt buộc hoặc làm cho kết quả kiểm thử không còn đáng tin cậy. Có thể chỉ cảnh báo khi khác biệt đã được cho phép hoặc có mức ảnh hưởng thấp và người chịu trách nhiệm đã chấp nhận.

Nếu collector không đọc được cấu hình, đó là trạng thái chưa xác minh. Không được tự động xem là không có drift. Cần tách các kết quả:

- **PASS:** snapshot đầy đủ và tất cả policy bắt buộc đạt.
- **DRIFT:** có khác biệt ngoài policy.
- **INCOMPLETE:** không thu thập đủ dữ liệu để kết luận.
- **EXEMPTED:** khác biệt được ngoại lệ có hiệu lực cho phép.
- **ERROR:** công cụ phát hiện hoặc nguồn dữ liệu gặp lỗi.

## 6. Quy trình phát hiện drift giữa các môi trường

Một quy trình nhất quán giúp nhóm phát hiện sai lệch sớm và biết phải điều tra ở đâu.

~~~mermaid
flowchart TD
    A[Chọn môi trường và phạm vi] --> B[Đọc baseline và policy đã duyệt]
    B --> C[Thu thập cấu hình triển khai và runtime]
    C --> D{Snapshot đầy đủ?}
    D -->|Không| E[Đánh dấu INCOMPLETE và điều tra collector]
    D -->|Có| F[Chuẩn hóa dữ liệu]
    F --> G[So sánh theo policy]
    G --> H{Có drift ngoài policy?}
    H -->|Không| I[PASS hoặc EXEMPTED]
    H -->|Có| J[Phân loại mức độ và phạm vi]
    J --> K[Block, cảnh báo hoặc tạo defect]
    K --> L[Xác định nguồn thay đổi]
    L --> M[Khắc phục có kiểm soát]
    M --> N[Thu thập lại và xác minh]
~~~

### Bước 1: Chọn phạm vi

Xác định môi trường, dịch vụ, instance, namespace hoặc nhóm tài nguyên cần so sánh. Không trộn snapshot từ các môi trường hoặc thời điểm khác nhau trong cùng một phép so sánh.

### Bước 2: Nạp baseline và policy

Lấy phiên bản baseline đã được phê duyệt. Xác nhận baseline áp dụng cho đúng môi trường, build hoặc release. Kiểm tra policy và ngoại lệ còn hiệu lực.

### Bước 3: Thu thập trạng thái thực tế

Thu thập từ nền tảng triển khai và từ ứng dụng khi cần. Nếu một môi trường có nhiều instance, kiểm tra đủ instance hoặc dùng cơ chế tổng hợp có thể chứng minh phạm vi bao phủ.

### Bước 4: Xác minh tính đầy đủ

Nếu thiếu instance, khóa bắt buộc hoặc nguồn cấu hình, đánh dấu INCOMPLETE. Không tiếp tục so sánh như thể snapshot đầy đủ.

### Bước 5: Chuẩn hóa và so sánh

Chuẩn hóa theo schema và so sánh từng khóa theo policy. Báo cáo phải chỉ ra giá trị mong muốn, giá trị thực tế đã lọc an toàn, nguồn và mức độ nghiêm trọng.

### Bước 6: Phân loại và hành động

Xác định drift có ảnh hưởng tới bảo mật, tính đúng đắn, khả năng kiểm thử, hiệu năng hay khả năng vận hành. Chọn fail, block, warn hoặc exemption theo policy.

### Bước 7: Khắc phục và xác minh lại

Tìm nguồn thay đổi, sửa ở nguồn chuẩn hoặc khôi phục theo quy trình. Sau khi khắc phục, thu thập snapshot mới và xác nhận policy đạt. Không chỉ đóng cảnh báo vì giá trị đã được chỉnh ở một instance nếu các instance khác vẫn lệch.

## 7. Tích hợp phát hiện drift vào CI/CD

Phát hiện drift có thể được chạy tại nhiều thời điểm. Tần suất phụ thuộc mức độ biến động và rủi ro của cấu hình.

### 7.1. Trước khi triển khai

Trước deploy, kiểm tra thay đổi cấu hình trong pull request:

- Schema và trường bắt buộc.
- Giá trị theo môi trường.
- Tham chiếu secret và policy bảo mật.
- Quan hệ giữa phiên bản ứng dụng, schema và dịch vụ phụ thuộc.
- Khác biệt so với baseline đã duyệt.
- Ngoại lệ có owner và thời hạn.

Mục tiêu là phát hiện sai cấu hình trước khi nó đi vào môi trường.

### 7.2. Sau khi triển khai

Sau deploy, xác minh:

- Đúng build và manifest đã được áp dụng.
- Runtime đã nạp đúng tập cấu hình.
- Không có instance nào giữ cấu hình cũ ngoài chính sách.
- Feature flag và targeting đúng trạng thái.
- Các phụ thuộc cần thiết tương thích.
- Snapshot hiệu lực khớp baseline và environment contract.

Đây là bước quan trọng vì triển khai thành công không bảo đảm cấu hình runtime đúng.

### 7.3. Trước khi bắt đầu đợt kiểm thử

Trước smoke test hoặc regression, chạy preflight drift check. Nếu drift ảnh hưởng tới hành vi đang kiểm tra, chặn các test phụ thuộc và đính kèm báo cáo drift vào test run.

Ví dụ, nếu đợt kiểm thử thanh toán yêu cầu sandbox nhưng runtime trỏ tới endpoint khác, không nên tiếp tục giao dịch thử. Báo cáo cần chỉ rõ khóa, nguồn sai lệch và môi trường bị ảnh hưởng.

### 7.4. Kiểm tra định kỳ và theo sự kiện

Một số thay đổi xảy ra ngoài pipeline, ví dụ chỉnh sửa thủ công hoặc thay đổi từ control plane. Vì vậy, nên kết hợp:

- Kiểm tra theo sự kiện khi có thay đổi cấu hình.
- Kiểm tra định kỳ để phát hiện drift chưa được thông báo.
- Kiểm tra sau thao tác vận hành hoặc khắc phục sự cố.
- Kiểm tra trước các đợt kiểm thử quan trọng và trước phát hành.

Không nên dùng polling quá dày cho mọi khóa. Chọn tần suất theo rủi ro, khả năng quan sát và giới hạn của nguồn cấu hình.

### 7.5. Cổng kiểm soát trong pipeline

Ví dụ pipeline:

1. Validate cấu hình trong pull request.
2. Review baseline và policy.
3. Deploy ứng dụng.
4. Thu thập runtime snapshot.
5. So sánh drift.
6. Chạy smoke test nếu drift gate đạt.
7. Chạy regression theo kế hoạch.
8. Lưu báo cáo và manifest.

Khi drift ở mức critical hoặc high, pipeline nên dừng các bước phụ thuộc. Với cảnh báo medium hoặc low, hành động phải theo policy đã thống nhất. Không nên cho phép pipeline tự động bỏ qua lỗi chỉ vì retry hoặc chạy lại thành công.

## 8. Khắc phục drift an toàn

Phát hiện drift mới là một nửa công việc. Khắc phục cần đưa hệ thống về trạng thái được quản lý mà không làm mất thay đổi hợp lệ hoặc bằng chứng điều tra.

### 8.1. Tìm nguyên nhân gốc

Trước khi sửa, xác định:

- Ai hoặc hệ thống nào tạo thay đổi.
- Thời điểm thay đổi và lần triển khai liên quan.
- Thay đổi được thực hiện qua pipeline, control plane hay thủ công.
- Giá trị nào bị ghi đè và nguồn nào có ưu tiên cao hơn.
- Có thay đổi nào được phê duyệt nhưng chưa cập nhật baseline không.
- Drift ảnh hưởng một instance, một dịch vụ hay toàn môi trường.

Đối chiếu audit log, deployment history, config revision và sự kiện feature flag. Không giả định rằng giá trị khác baseline luôn do thao tác thủ công.

### 8.2. Chọn cách khắc phục

Các phương án phổ biến:

| Phương án | Khi phù hợp | Lưu ý |
|---|---|---|
| Khôi phục baseline | Drift là thay đổi ngoài dự kiến và baseline vẫn đúng | Xác minh tác động trước khi áp dụng |
| Cập nhật baseline | Thay đổi mới đã được review và là trạng thái mong muốn | Tạo phiên bản mới, ghi lý do và phê duyệt |
| Sửa nguồn override | Runtime nhận giá trị sai từ biến môi trường hoặc nguồn ưu tiên cao | Kiểm tra lại toàn bộ chuỗi hợp nhất |
| Đồng bộ lại instance | Một số instance chưa nhận phiên bản mới | Xác nhận tất cả instance sau đồng bộ |
| Rollback release/config | Drift gắn với một lần deploy gây lỗi | Kiểm tra tương thích giữa ứng dụng và cấu hình |
| Tạo ngoại lệ có thời hạn | Cần giữ khác biệt tạm thời vì lý do vận hành | Ghi owner, phạm vi, lý do và ngày hết hạn |

Không nên chạy lệnh reconcile hoặc ghi đè hàng loạt trước khi biết nguồn chuẩn và tác động. Một thay đổi thủ công có thể là hotfix hợp lệ trong sự cố; cần ghi nhận, review và đưa vào nguồn chuẩn trước khi tự động đồng bộ lại.

### 8.3. Quy trình xử lý hotfix

Trong sự cố, nhóm có thể cần thay đổi cấu hình trực tiếp để khôi phục dịch vụ. Khi đó:

1. Ghi nhận người thực hiện, thời điểm, lý do và phạm vi thay đổi.
2. Lưu trạng thái trước/sau đã lọc dữ liệu nhạy cảm.
3. Xác định thời hạn và người chịu trách nhiệm review.
4. Cập nhật nguồn chuẩn hoặc tạo thay đổi có review.
5. Kiểm tra lại drift giữa desired state và runtime.
6. Đóng ngoại lệ khi baseline đã được đồng bộ.

Không để hotfix trở thành cấu hình không được quản lý tồn tại lâu dài.

### 8.4. Xác minh sau khắc phục

Sau khi sửa:

- Thu thập snapshot mới cho toàn bộ phạm vi bị ảnh hưởng.
- Chạy lại policy drift.
- Xác nhận các instance có cùng trạng thái mong muốn.
- Chạy smoke test cho chức năng chịu ảnh hưởng.
- Chạy regression phù hợp với rủi ro.
- Lưu liên kết giữa drift finding, thay đổi khắc phục và test run.
- Đóng defect hoặc cảnh báo khi có bằng chứng xác minh.

Nếu cấu hình đã khớp baseline nhưng ứng dụng vẫn lỗi, tiếp tục điều tra nguyên nhân phần mềm hoặc phụ thuộc. Không coi việc xóa drift là bằng chứng rằng chức năng đã hoạt động đúng.

## 9. Ví dụ thực tế: phát hiện drift ở staging

Giả sử nhóm chuẩn bị kiểm thử luồng thanh toán trên staging. Baseline đã duyệt quy định payment provider phải là sandbox, timeout là 3.000 ms và feature flag coupon_v2 chỉ bật cho tenant QA.

### 9.1. Baseline mong muốn

    environment: staging
    config_set_id: checkout-staging-v4
    application:
      request_timeout_ms: 3000
      payment_provider: sandbox
    feature_flags:
      coupon_v2:
        default: false
        qa_tenant: true
    security:
      tls_required: true
      authorization_required: true

### 9.2. Trạng thái thu thập được

    environment: staging
    config_set_id: checkout-staging-v4
    instances:
      - instance: checkout-1
        request_timeout_ms: 3000
        payment_provider: sandbox
        coupon_v2_for_qa: true
      - instance: checkout-2
        request_timeout_ms: 8000
        payment_provider: sandbox
        coupon_v2_for_qa: true
    security:
      tls_required: true
      authorization_required: true

Collector cho thấy instance checkout-2 có timeout khác baseline. Nếu load balancer phân phối request cho cả hai instance, cùng một test có thể có thời gian chờ khác nhau tùy instance nhận request. Đây là drift cần điều tra vì nó có thể tạo kết quả không ổn định.

### 9.3. Báo cáo phát hiện

| Finding ID | Phạm vi | Mong muốn | Thực tế | Mức độ |
|---|---|---:|---:|---|
| DRIFT-STG-001 | checkout-1 timeout | 3.000 ms | 3.000 ms | PASS |
| DRIFT-STG-002 | checkout-2 timeout | 3.000 ms | 8.000 ms | High |
| DRIFT-STG-003 | payment provider | sandbox | sandbox | PASS |
| DRIFT-STG-004 | coupon_v2 cho QA | Bật | Bật | PASS |
| DRIFT-STG-005 | TLS và authorization | Bật | Bật | PASS |

Kết quả chung là DRIFT vì một instance vi phạm baseline. Các test thanh toán phụ thuộc vào môi trường staging nên được chặn cho tới khi xác minh nguyên nhân và khắc phục.

### 9.4. Điều tra và khắc phục

Nhóm kiểm tra deployment manifest và lịch sử thay đổi, phát hiện checkout-2 được khởi động từ một biến môi trường cũ. Nguồn chuẩn vẫn đúng, nhưng instance chưa được cập nhật.

Nhóm sửa cấu hình triển khai theo quy trình review, triển khai lại instance, thu thập snapshot mới và xác nhận cả hai instance đều có timeout 3.000 ms. Sau đó chạy smoke test thanh toán và các regression liên quan.

Báo cáo cần giữ finding ban đầu, thay đổi khắc phục, snapshot sau sửa và kết quả test run. Không xóa lịch sử drift sau khi trạng thái đã được sửa.

## 10. Bằng chứng và khả năng truy vết

Mỗi lần phát hiện drift nên tạo một bản ghi có thể liên kết với môi trường, baseline, phiên bản phần mềm và hành động khắc phục.

Một drift report nên có:

| Nhóm | Thông tin cần lưu |
|---|---|
| Nhận diện | Finding ID, thời điểm, run ID, người hoặc job thực thi |
| Phạm vi | Environment, service, instance, namespace hoặc resource |
| Baseline | Baseline ID, policy version, config set version |
| Runtime | Snapshot ID, thời điểm thu thập, build và phiên bản dịch vụ |
| Khác biệt | Key, expected, actual đã lọc an toàn, nguồn và loại drift |
| Đánh giá | Severity, action, owner, trạng thái và ngoại lệ |
| Khắc phục | Change ID, commit, deployment ID hoặc ticket |
| Xác minh | Snapshot sau sửa, test run, kết quả và bằng chứng |

Giữ lịch sử cả trước và sau khắc phục. Điều này giúp xác định drift bắt đầu khi nào, kéo dài bao lâu và liệu nó có ảnh hưởng tới những lần kiểm thử trước đó hay không.

Bằng chứng cần bảo vệ:

- Không ghi secret, token, mật khẩu hoặc private key.
- Che thông tin cá nhân và dữ liệu tenant.
- Hạn chế quyền đọc snapshot runtime.
- Ghi nguồn và phiên bản mà không phơi bày giá trị nhạy cảm.
- Đặt thời hạn lưu theo chính sách.
- Dùng correlation ID để nối drift report với deployment và test report.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| So sánh mọi môi trường như nhau | Báo động giả do khác biệt hợp lệ | Dùng baseline và policy riêng cho từng môi trường |
| Chỉ so sánh file trong repository | Bỏ sót override và thay đổi runtime | Thu thập effective state từ ứng dụng hoặc nền tảng |
| Lấy runtime làm baseline tự động | Hợp thức hóa sai lệch chưa điều tra | Chỉ cập nhật baseline qua review |
| Bỏ qua instance không thu thập được | Báo PASS dù snapshot thiếu | Dùng trạng thái INCOMPLETE và chặn kết luận |
| Chuẩn hóa quá mạnh | Che mất khác biệt có ý nghĩa | Chỉ loại bỏ trường biến động đã được chứng minh là không ảnh hưởng |
| Hash cả secret | Có thể tạo rủi ro dò ngược hoặc lộ thông tin | So sánh reference/version metadata an toàn |
| Chỉ cảnh báo mà không có owner | Drift tồn tại lâu dài | Gán owner, severity và hạn xử lý |
| Tự động reconcile ngay khi thấy diff | Ghi đè hotfix hoặc thay đổi hợp lệ | Điều tra nguồn và phê duyệt trước khi sửa |
| Không xác minh sau sửa | Một instance khác vẫn có thể lệch | Thu thập lại toàn bộ phạm vi và chạy test liên quan |
| Không lưu lịch sử finding | Không biết drift ảnh hưởng run nào | Giữ finding, change và verification report |

## 12. Checklist phát hiện drift

Trước khi kết luận một môi trường không có drift, người phụ trách nên xác nhận:

- [ ] Baseline đúng môi trường và đúng phiên bản đã được phê duyệt.
- [ ] Policy nêu rõ invariant, giá trị theo môi trường và ngoại lệ hợp lệ.
- [ ] Đã xác định nguồn chuẩn và quy tắc ưu tiên cấu hình.
- [ ] Snapshot bao phủ đủ dịch vụ, instance và thành phần trong phạm vi.
- [ ] Snapshot có timestamp, build, config version và nguồn thu thập.
- [ ] Cấu hình hiệu lực đã được kiểm tra, không chỉ file khai báo.
- [ ] Schema và kiểu dữ liệu được xác thực trước khi so sánh.
- [ ] Chuẩn hóa không loại bỏ trường có ý nghĩa.
- [ ] Secret và dữ liệu nhạy cảm được loại khỏi report.
- [ ] Mỗi finding có expected, actual đã lọc, severity và owner.
- [ ] Trạng thái INCOMPLETE không bị coi là PASS.
- [ ] Ngoại lệ có lý do, người duyệt và thời hạn.
- [ ] Khắc phục được thực hiện qua nguồn chuẩn hoặc change đã review.
- [ ] Snapshot sau sửa bao phủ toàn bộ phạm vi.
- [ ] Smoke/regression liên quan đã chạy và được liên kết với finding.

## 13. Chỉ số giúp cải thiện quản lý drift

Chỉ số nên giúp nhóm nhận ra drift xuất hiện ở đâu, tồn tại bao lâu và gây tác động gì.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Số finding theo môi trường | Phạm vi drift được phát hiện | Tìm môi trường hoặc lớp cấu hình có vấn đề lặp lại |
| Thời gian từ phát hiện đến khắc phục | Tốc độ xử lý drift | Tách thời gian triage, phê duyệt và triển khai |
| Tuổi của ngoại lệ | Mức độ tồn đọng khác biệt tạm thời | Nhắc review hoặc đóng ngoại lệ quá hạn |
| Tỷ lệ snapshot đầy đủ | Độ tin cậy của hệ thống thu thập | Cải thiện quyền, coverage và độ ổn định collector |
| Tỷ lệ drift tái diễn | Hiệu quả xử lý nguyên nhân gốc | Tìm nguồn override hoặc quy trình gây thay đổi lặp |
| Tỷ lệ run có baseline/policy version | Khả năng tái lập và truy vết | Cải thiện run manifest |
| Số finding theo severity | Mức độ rủi ro của sai lệch | Ưu tiên xử lý critical/high trước |
| Tỷ lệ khắc phục được xác minh | Chất lượng đóng finding | Bảo đảm có snapshot và test sau sửa |

Không nên chỉ tối ưu số lượng finding giảm xuống. Số finding có thể giảm vì collector ngừng hoạt động hoặc policy bị nới lỏng. Hãy đọc số liệu cùng coverage, trạng thái thu thập và lịch sử thay đổi.

## 14. Nguyên tắc vận hành cần ghi nhớ

- Có baseline và policy rõ ràng trước khi tìm drift.
- Phân biệt khác biệt theo môi trường được phê duyệt với sai lệch ngoài dự kiến.
- So sánh desired state, deployment state và effective runtime state.
- Thu thập snapshot đầy đủ, có thời điểm và phiên bản.
- Chuẩn hóa theo ngữ nghĩa; không xóa khác biệt có ý nghĩa.
- Bảo vệ secret và dữ liệu nhạy cảm trong toàn bộ quy trình.
- Phân loại finding theo tác động và gán owner.
- Tích hợp drift check trước deploy, sau deploy, trước test và theo lịch.
- Điều tra nguồn thay đổi trước khi reconcile hoặc rollback.
- Xác minh lại toàn bộ phạm vi và chạy smoke/regression sau khắc phục.
- Giữ lịch sử finding, change và bằng chứng để truy vết.

Phát hiện configuration drift giúp nhóm biết môi trường thực sự đang chạy với điều kiện nào và liệu điều kiện đó có còn phù hợp với baseline đã duyệt hay không. Khi nguồn chuẩn, policy, snapshot runtime và quy trình khắc phục được quản lý nhất quán, kết quả kiểm thử giữa các môi trường sẽ đáng tin cậy hơn và những thay đổi ngoài dự kiến có thể được phát hiện, giải thích và xử lý trước khi gây ảnh hưởng rộng.
