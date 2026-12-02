# Production boundary: xác định và bảo vệ ranh giới môi trường sản xuất

**Production boundary** là tập hợp các ranh giới kỹ thuật, danh tính, dữ liệu và vận hành dùng để bảo vệ môi trường sản xuất (*production*) khỏi truy cập, thay đổi hoặc luồng dữ liệu không được phép. Môi trường sản xuất vận hành dịch vụ thật, xử lý dữ liệu thật và có thể ảnh hưởng trực tiếp đến khách hàng hoặc hoạt động kinh doanh. Vì vậy, một đường kết nối hoặc một quyền truy cập từ môi trường khác sang production có thể trở thành điểm tác động quan trọng trong bề mặt tấn công.

Production boundary không phải chỉ là một tường lửa hay một subnet. Nó bao gồm cách tổ chức tách tài khoản cloud, mạng, workload, danh tính, dữ liệu, secret, pipeline triển khai, công cụ quản trị và quy trình thay đổi. Ranh giới chỉ có hiệu lực khi các thành phần này phối hợp với nhau: một mạng riêng vẫn có thể bị truy cập trái phép nếu danh tính có quyền quá rộng; một pipeline được bảo vệ tốt vẫn có thể triển khai mã không an toàn nếu nguồn artifact không được xác minh.

Trong thiết kế bảo mật, mục tiêu là xác định rõ điều gì thuộc production, ai được phép đi qua ranh giới, dữ liệu nào được phép di chuyển, thay đổi nào được phép đưa vào hệ thống và cách phát hiện khi ranh giới bị vượt qua. Việc xác định phạm vi rõ ràng cũng giúp kiểm thử bảo mật có giới hạn, có chủ sở hữu và tránh ảnh hưởng nhầm đến dịch vụ thật.

## 1. Production boundary bảo vệ điều gì?

Môi trường production thường chứa hoặc cung cấp quyền truy cập đến:

- Dịch vụ và API đang phục vụ người dùng thật.
- Dữ liệu khách hàng, giao dịch, hồ sơ, thông tin xác thực hoặc dữ liệu vận hành quan trọng.
- Danh tính và khóa có quyền quản trị, đọc dữ liệu hoặc triển khai phần mềm.
- Hạ tầng cloud, mạng, hệ thống lưu trữ, hàng đợi và cơ sở dữ liệu đang hoạt động.
- Pipeline, công cụ phát hành, cấu hình và artifact có thể thay đổi hành vi production.
- Hệ thống giám sát, sao lưu, khôi phục và ứng phó sự cố.

Một production boundary được thiết kế tốt giúp hạn chế bốn loại tác động:

1. **Truy cập trái phép:** người dùng, workload hoặc nhà cung cấp không được phép truy cập giao diện, dữ liệu hay chức năng production.
2. **Thay đổi trái phép:** mã, cấu hình, quyền, secret hoặc hạ tầng bị sửa ngoài quy trình được kiểm soát.
3. **Di chuyển dữ liệu không phù hợp:** dữ liệu production bị sao chép sang môi trường ít được bảo vệ hơn hoặc bị gửi đến đích không được phê duyệt.
4. **Lan rộng sự cố:** sự cố ở development, test, tài khoản dùng chung hoặc một workload bị chiếm quyền lan sang production.

Ranh giới không loại bỏ mọi rủi ro. Nó tạo ra các điểm kiểm soát để giảm xác suất truy cập sai, giới hạn phạm vi ảnh hưởng và cung cấp bằng chứng phục vụ phát hiện, điều tra và khôi phục.

## 2. Phân biệt các môi trường và phạm vi tin cậy

Các tổ chức thường có nhiều môi trường với mục đích và mức độ tin cậy khác nhau:

| Môi trường | Mục đích điển hình | Dữ liệu và quyền nên dùng | Quan hệ với production |
|---|---|---|---|
| Development | Phát triển tính năng, thử nghiệm của lập trình viên | Dữ liệu giả lập hoặc đã khử định danh; quyền giới hạn | Không có quyền truy cập production mặc định |
| Test / QA | Kiểm thử chức năng, tích hợp và hồi quy | Dữ liệu tổng hợp hoặc đã được phê duyệt; tài khoản kiểm thử | Dùng cấu hình gần production nhưng tách biệt |
| Staging / Pre-production | Xác minh ứng viên phát hành trong điều kiện gần thực tế | Dữ liệu kiểm thử được kiểm soát; quyền triển khai có giới hạn | Là bước xác minh trước khi promotion sang production |
| Production | Phục vụ người dùng và nghiệp vụ thật | Dữ liệu thật; quyền tối thiểu và kiểm soát chặt | Môi trường có mức bảo vệ và giám sát cao nhất |
| Sandbox / Lab | Thử nghiệm công nghệ hoặc cấu hình | Dữ liệu không nhạy cảm; tài nguyên và hạn mức riêng | Không được tự động tin cậy hoặc kết nối sang production |

Không phải tổ chức nào cũng dùng đủ các môi trường trên. Điều quan trọng là xác định rõ mục đích, chủ sở hữu, loại dữ liệu, danh tính được phép và các kết nối của từng môi trường. Tên gọi “staging” hoặc “internal” không tự động làm một môi trường trở nên an toàn. Nếu môi trường đó có dữ liệu thật, quyền triển khai hoặc token production, nó cần được xem xét như một phần của ranh giới production.

### 2.1. Tách biệt theo tài khoản và dự án cloud

Khi nền tảng hỗ trợ, nên tách production và non-production bằng cloud account, subscription hoặc project riêng. Cách tách này giúp giới hạn phạm vi ảnh hưởng của quyền quản trị, chính sách tổ chức, hạn mức, nhật ký và cấu hình mạng. Tên tài khoản và nhãn môi trường cần nhất quán để người vận hành nhận biết rõ họ đang thao tác ở đâu.

Nếu vì lý do kỹ thuật hoặc chi phí mà nhiều môi trường dùng chung tài khoản, cần có các biện pháp bù trừ rõ ràng: phân tách mạng, quyền IAM, khóa mã hóa, secret, chính sách lưu trữ, nhật ký và quy trình phê duyệt. Không nên dựa vào một tag `environment=production` làm cơ chế bảo vệ duy nhất.

### 2.2. Tách biệt theo mạng và luồng kết nối

Xác định vùng mạng production, vùng quản trị, vùng dữ liệu, vùng ingress và các vùng non-production. Chỉ mở luồng kết nối theo nhu cầu cụ thể, với nguồn, đích, giao thức, cổng và chủ sở hữu được xác định. Xem xét cả kết nối đi vào và đi ra; một workload production có thể bị ảnh hưởng qua kết nối egress đến dịch vụ ngoài hoặc qua đường quản trị dùng chung.

Các điểm cần xem xét gồm:

- Đường truy cập công khai qua CDN, load balancer, API gateway hoặc cổng biên.
- Kết nối từ VPN, mạng văn phòng, mạng đối tác và hệ thống hỗ trợ.
- Giao tiếp giữa các workload, dịch vụ dữ liệu và control plane.
- Kết nối từ CI/CD, hệ thống quản trị cấu hình và công cụ giám sát.
- Luồng egress đến package registry, API bên thứ ba, dịch vụ cập nhật và kho artifact.

Quy tắc mạng nên cụ thể, có chủ sở hữu, lý do nghiệp vụ và thời điểm rà soát. Quy tắc tạm thời cần có ngày hết hạn hoặc cơ chế xác nhận lại để tránh trở thành quyền truy cập vĩnh viễn.

## 3. Các ranh giới cần xác định trong production

### 3.1. Ranh giới danh tính và quyền

Danh tính là một trong những đường vượt ranh giới phổ biến nhất. Người dùng, quản trị viên, tài khoản dịch vụ, workload identity và nhà cung cấp có thể truy cập production bằng các cơ chế khác nhau. Cần xác định rõ danh tính nào được phép đăng nhập, gọi API, đọc dữ liệu, thay đổi cấu hình, cấp quyền hoặc triển khai.

Các nguyên tắc thiết kế gồm:

- Cấp quyền tối thiểu theo nhiệm vụ, tài sản và khoảng thời gian cần thiết.
- Tách quyền phát triển mã, phê duyệt phát hành, triển khai và quản trị production khi phù hợp.
- Dùng danh tính riêng cho workload production; không tái sử dụng tài khoản hoặc secret giữa môi trường.
- Ưu tiên thông tin xác thực ngắn hạn và liên kết danh tính có kiểm soát thay cho khóa dài hạn.
- Yêu cầu xác thực đa yếu tố cho truy cập quản trị và truy cập nhạy cảm phù hợp.
- Rà soát quyền kế thừa, quyền liên tài khoản và khả năng tự nâng quyền.
- Thu hồi nhanh quyền của nhân sự, nhà cung cấp hoặc workload không còn nhu cầu.

Quyền quản trị production nên được cấp theo yêu cầu cụ thể, có ghi nhận người yêu cầu, người phê duyệt, thời hạn và hành động đã thực hiện. Tài khoản khẩn cấp (*break-glass*) cần được bảo vệ riêng, giới hạn người giữ quyền, giám sát mọi lần sử dụng và kiểm tra định kỳ khả năng truy cập.

### 3.2. Ranh giới dữ liệu

Production thường xử lý dữ liệu có giá trị hoặc nhạy cảm. Hãy phân loại dữ liệu, xác định nơi lưu trữ, luồng sao chép, người được truy cập và thời hạn lưu giữ. Một trong những đường rủi ro phổ biến là sao chép cơ sở dữ liệu production sang môi trường phát triển để tiện gỡ lỗi.

Ưu tiên dữ liệu tổng hợp hoặc dữ liệu giả lập trong non-production. Nếu cần dùng dữ liệu có nguồn gốc production, phải có căn cứ và phê duyệt phù hợp, giảm thiểu trường dữ liệu, khử định danh hoặc che dữ liệu khi khả thi, giới hạn người truy cập và đặt thời hạn xóa. Việc khử định danh cần được đánh giá theo nguy cơ tái nhận diện trong bối cảnh dữ liệu được kết hợp.

Ranh giới dữ liệu cũng bao gồm bản sao lưu, bản xuất, log, dữ liệu phân tích, hàng đợi, cache và dữ liệu gửi cho nhà cung cấp. Không nên chỉ bảo vệ cơ sở dữ liệu chính mà bỏ qua bản sao hoặc bản xuất có mức nhạy cảm tương đương.

### 3.3. Ranh giới secret và khóa mã hóa

Secret production như mật khẩu, API key, token, chứng thư và khóa mã hóa cần được lưu trong hệ thống quản lý bí mật phù hợp. Phân tách secret theo môi trường và theo workload; chỉ cấp cho thành phần cần sử dụng; tránh đưa secret vào mã nguồn, image, log, ticket hoặc artifact. Quy trình xoay vòng và thu hồi cần được kiểm thử để có thể thực hiện khi xảy ra sự cố.

Khóa mã hóa production cần có chính sách quản lý vòng đời, quyền sử dụng và quyền quản trị riêng. Việc có quyền triển khai ứng dụng không nhất thiết đồng nghĩa với quyền đọc hoặc xuất khóa. Cần ghi nhận thao tác nhạy cảm đối với secret và khóa, đồng thời bảo vệ nhật ký để hỗ trợ điều tra.

### 3.4. Ranh giới triển khai và chuỗi cung ứng

Pipeline CI/CD thường là đường có quyền thay đổi production. Cần xác định ai có thể sửa mã, pipeline, cấu hình môi trường, quy tắc phê duyệt, artifact và danh tính triển khai. Một pipeline có quyền quá rộng hoặc dùng chung runner với workload không đáng tin cậy có thể trở thành cầu nối từ non-production sang production.

Mô hình triển khai nên xây dựng artifact trong môi trường build được kiểm soát, kiểm tra và lưu artifact, sau đó promotion cùng artifact đã xác minh qua các môi trường. Tránh build lại một phiên bản khác ngay trong production vì điều đó làm giảm khả năng chứng minh mã được triển khai chính là mã đã kiểm thử.

Các kiểm soát thường cần có:

- Bảo vệ nhánh mã và cấu hình pipeline quan trọng.
- Rà soát thay đổi có ảnh hưởng đến production.
- Xác minh nguồn gốc và tính toàn vẹn của dependency, image và artifact.
- Giới hạn quyền của runner và danh tính triển khai theo từng công việc.
- Tách secret của build, staging và production.
- Lưu dấu vết phiên bản, người phê duyệt, artifact digest và kết quả triển khai.
- Có quy trình rollback hoặc khôi phục đã được kiểm tra.

### 3.5. Ranh giới quản trị và vận hành

Các công cụ quản trị như bastion, remote management, hệ thống cấu hình, console cloud, nền tảng container, công cụ giám sát và hệ thống hỗ trợ đều có thể tác động đến production. Cần kiểm soát ai có thể truy cập các công cụ này, thiết bị và phiên làm việc được bảo vệ ra sao, hành động nào được ghi lại và cách thu hồi phiên khi không còn cần thiết.

Tài khoản vận hành dùng chung làm giảm khả năng quy trách nhiệm. Ưu tiên danh tính cá nhân hoặc danh tính công việc có thể truy vết, phân quyền theo vai trò và lưu nhật ký bảo vệ khỏi sửa đổi trái phép. Truy cập từ xa nên đi qua kênh quản trị được kiểm soát, có xác thực phù hợp và giới hạn thời gian.

## 4. Minh họa production boundary

Sơ đồ dưới đây mô tả một kiến trúc tham khảo. Ranh giới production được tạo bởi nhiều lớp kiểm soát và các luồng vào có chủ đích. Từng tổ chức cần điều chỉnh sơ đồ theo kiến trúc, nền tảng và yêu cầu nghiệp vụ thực tế.

```mermaid
flowchart TB
    subgraph NONPROD[Non-production]
        DEV[Development và QA]
        BUILD[CI build runner]
        ART[Kho artifact đã xác minh]
        DEV --> BUILD --> ART
    end

    subgraph PROD[Production boundary]
        subgraph ACCESS[Đường vào được kiểm soát]
            EDGE[CDN / WAF / API Gateway]
            ADMIN[Bastion / quyền quản trị tạm thời]
            DEPLOY[Danh tính triển khai có giới hạn]
        end
        subgraph WORKLOAD[Production workloads]
            APP[Dịch vụ ứng dụng]
            DATA[(Cơ sở dữ liệu production)]
            SECRET[Secret và khóa được quản lý]
            APP --> DATA
            APP --> SECRET
        end
        LOG[Log và giám sát tập trung]
        EDGE --> APP
        ADMIN --> WORKLOAD
        DEPLOY --> WORKLOAD
        APP --> LOG
        DATA --> LOG
    end

    ART -->|Promotion có xác minh và phê duyệt| DEPLOY
    THIRD[Nhà cung cấp / dịch vụ bên ngoài] -->|Tích hợp được cho phép| EDGE
```

Sơ đồ thể hiện một số nguyên tắc quan trọng:

- Non-production không có đường truy cập tùy ý vào production.
- Artifact đi qua bước xác minh và phê duyệt trước khi được triển khai.
- Danh tính triển khai được giới hạn theo mục đích và tài nguyên.
- Người quản trị dùng đường truy cập riêng có kiểm soát.
- Workload truy cập dữ liệu và secret theo quyền cần thiết.
- Hoạt động quan trọng được gửi đến hệ thống log và giám sát tập trung.

Log tập trung cần được bảo vệ bằng quyền ghi và đọc phù hợp. Việc gửi log từ production ra ngoài cũng là một luồng dữ liệu cần được xác định: log có thể chứa định danh người dùng, dữ liệu nghiệp vụ hoặc thông tin nhạy cảm nếu ứng dụng ghi quá mức.

## 5. Những đường vượt ranh giới thường gặp

Khi rà soát production boundary, hãy tìm các đường đi có thể làm suy yếu sự tách biệt giữa môi trường hoặc miền tin cậy:

| Đường vượt ranh giới | Rủi ro | Kiểm soát cần xem xét |
|---|---|---|
| Tài khoản non-production có quyền IAM trên production | Người dùng hoặc workload ở môi trường ít tin cậy có thể thay đổi tài nguyên thật | Tách tài khoản, giới hạn trust policy, rà soát quyền liên tài khoản |
| Secret production được lưu trong CI runner dùng chung | Job hoặc người có quyền sửa pipeline có thể lấy secret | Runner cô lập, secret ngắn hạn, phân quyền theo job và kiểm soát log |
| Sao chép dữ liệu production sang development | Dữ liệu thật bị truy cập bởi nhiều người hoặc công cụ hơn dự kiến | Dữ liệu tổng hợp, khử định danh, phê duyệt, giới hạn và xóa đúng hạn |
| Mạng staging kết nối trực tiếp đến cơ sở dữ liệu production | Lỗi hoặc workload bị chiếm quyền ở staging có thể ảnh hưởng dữ liệu thật | Chặn kết nối mặc định, proxy có kiểm soát, tài khoản đọc giới hạn nếu có lý do |
| Tài khoản nhà cung cấp có quyền quản trị kéo dài | Bên thứ ba trở thành đường truy cập liên tục vào production | Danh tính riêng, quyền theo phạm vi, thời hạn, giám sát và thu hồi |
| Pipeline cho phép bỏ qua bước phê duyệt | Mã hoặc cấu hình chưa được kiểm tra có thể được phát hành | Quy tắc bảo vệ, phân tách nhiệm vụ, lưu dấu vết phê duyệt |
| Log hoặc bản sao lưu được lưu ở vùng ít bảo vệ | Dữ liệu nhạy cảm có thể bị lộ qua bản sao | Phân loại, mã hóa, quyền tối thiểu và thời hạn lưu giữ |
| Công cụ quản trị dùng chung với môi trường thử nghiệm | Chiếm quyền công cụ có thể ảnh hưởng nhiều môi trường | Tách quyền quản trị, xác thực mạnh và ghi nhận phiên |

Không nên chỉ tìm những kết nối được vẽ trong sơ đồ chính thức. Hãy đối chiếu với cấu hình cloud, quyền IAM, route mạng, secret, pipeline và log để phát hiện các đường kết nối phát sinh ngoài thiết kế.

## 6. Quy trình đưa thay đổi vào production

Mỗi thay đổi có khả năng ảnh hưởng production cần có phạm vi, chủ sở hữu, bằng chứng và phương án xử lý khi xảy ra lỗi. Mức kiểm soát có thể khác nhau tùy mức độ rủi ro, nhưng quy trình nên trả lời được các câu hỏi sau:

1. **Thay đổi là gì?** Xác định mã, cấu hình, hạ tầng, quyền, secret hoặc dữ liệu sẽ thay đổi.
2. **Tác động ở đâu?** Liệt kê dịch vụ, tài khoản, vùng mạng, dữ liệu và người dùng có thể bị ảnh hưởng.
3. **Ai chịu trách nhiệm?** Xác định người thực hiện, người phê duyệt và nhóm vận hành tiếp nhận.
4. **Bằng chứng kiểm tra nào cần có?** Ví dụ kết quả test, rà soát bảo mật, xác minh artifact, kiểm tra cấu hình hoặc đánh giá phụ thuộc.
5. **Triển khai bằng danh tính nào?** Xác minh danh tính có quyền đúng phạm vi và có thể truy vết.
6. **Làm sao phát hiện sự cố?** Xác định log, metric, cảnh báo và dấu hiệu cần theo dõi sau triển khai.
7. **Có thể khôi phục thế nào?** Chuẩn bị rollback, backup hoặc kế hoạch phục hồi phù hợp với loại thay đổi.

Đối với thay đổi khẩn cấp, có thể dùng quy trình rút gọn đã được tổ chức phê duyệt. Sau khi xử lý, cần ghi lại lý do, người thực hiện, phạm vi, bằng chứng và bước rà soát sau thay đổi. “Khẩn cấp” không nên trở thành lý do để bỏ qua việc truy vết hoặc để lại quyền tạm thời vô thời hạn.

### 6.1. Ví dụ: promotion một bản phát hành

Giả sử nhóm phát triển hoàn tất phiên bản `v2.4.0` của dịch vụ đơn hàng. Một luồng promotion có kiểm soát có thể như sau:

- Mã nguồn được rà soát và build trong runner thuộc vùng non-production.
- Dependency và artifact được kiểm tra theo chính sách; artifact được gắn định danh hoặc digest để xác minh tính toàn vẹn.
- Phiên bản được triển khai vào staging và chạy kiểm thử phù hợp.
- Người có thẩm quyền phê duyệt promotion dựa trên kết quả kiểm thử và đánh giá tác động.
- Danh tính triển khai ngắn hạn lấy đúng artifact đã xác minh và đưa vào production.
- Hệ thống ghi nhận phiên bản, digest, người phê duyệt, danh tính triển khai và thời điểm.
- Nhóm vận hành theo dõi chỉ số sau triển khai và kích hoạt rollback nếu tiêu chí đã định trước bị vi phạm.

Trong luồng này, quyền sửa mã, quyền phê duyệt và quyền triển khai được xem xét riêng. Nếu một người hoặc một pipeline có thể tự sửa mã, tự phê duyệt và tự triển khai mà không có kiểm soát bổ sung, ranh giới production có thể bị vượt qua chỉ bằng một lần chiếm quyền.

## 7. Kiểm thử production boundary có phạm vi

Kiểm thử cần chứng minh các ranh giới được thiết kế có hiệu lực. Trước khi thực hiện, phải xác định tài sản và môi trường nằm trong phạm vi, người phê duyệt, thời gian, phương pháp, giới hạn tải, dữ liệu kiểm thử và đầu mối xử lý sự cố.

Các hoạt động xác minh thường phù hợp gồm:

- Rà soát quyền IAM và trust relationship giữa production với non-production.
- Kiểm tra cấu hình mạng để xác minh chỉ có luồng được phê duyệt.
- Xác minh pipeline không thể lấy secret hoặc triển khai ngoài phạm vi được cấp.
- Kiểm tra cơ chế phê duyệt, dấu vết promotion và tính toàn vẹn artifact.
- Kiểm tra quyền truy cập dữ liệu, bản sao lưu, log và secret.
- Xác minh cảnh báo khi có đăng nhập đặc quyền, thay đổi quyền hoặc thay đổi cấu hình nhạy cảm.
- Diễn tập quy trình thu hồi quyền, xoay vòng secret và rollback theo kế hoạch.

Kiểm thử chủ động trên production cần được phê duyệt cụ thể và thiết kế để tránh gây gián đoạn hoặc làm thay đổi dữ liệu thật ngoài dự kiến. Khi có thể, dùng tài khoản và dữ liệu kiểm thử được chuẩn bị riêng. Không tự mở rộng kiểm thử sang hệ thống của nhà cung cấp hoặc tài sản ngoài phạm vi đã thống nhất.

## 8. Theo dõi và duy trì ranh giới

Production boundary thay đổi khi tổ chức thêm dịch vụ, tài khoản cloud, kết nối, nhà cung cấp, pipeline hoặc vai trò vận hành. Vì vậy, ranh giới cần được cập nhật như một phần của quản lý thay đổi và quản lý tài sản.

Nên duy trì các thông tin sau:

| Thông tin | Nội dung cần quản lý |
|---|---|
| Danh mục tài sản production | Dịch vụ, tài khoản, workload, dữ liệu và chủ sở hữu |
| Danh mục luồng kết nối | Nguồn, đích, giao thức, lý do, chủ sở hữu và thời hạn rà soát |
| Ma trận quyền | Danh tính, vai trò, quyền, phạm vi và thời điểm rà soát |
| Danh mục secret và khóa | Chủ sở hữu, nơi lưu, workload sử dụng, quy trình xoay vòng |
| Danh mục pipeline và artifact | Nguồn mã, runner, bước kiểm tra, artifact digest, quyền triển khai |
| Danh mục tích hợp bên thứ ba | Dữ liệu chia sẻ, quyền tích hợp, đầu mối và cách thu hồi |
| Quy trình thay đổi và khẩn cấp | Người phê duyệt, bằng chứng, rollback và rà soát sau thay đổi |

Một số tín hiệu nên được theo dõi gồm tài khoản non-production được cấp quyền production, thay đổi quy tắc mạng, secret được truy cập bất thường, role đặc quyền mới, thay đổi pipeline, artifact không rõ nguồn gốc, truy cập quản trị ngoài giờ hoặc thay đổi dữ liệu ngoài hành vi dự kiến. Cảnh báo cần có người tiếp nhận và quy trình xử lý rõ ràng.

Các chỉ số có thể dùng để đánh giá hiệu quả:

- Tỷ lệ tài sản production có chủ sở hữu và phân loại dữ liệu.
- Số luồng kết nối production chưa có lý do hoặc chủ sở hữu rõ ràng.
- Số danh tính non-production có quyền trên production.
- Tỷ lệ truy cập đặc quyền được ghi nhận và rà soát đúng chu kỳ.
- Tỷ lệ bản phát hành có thể truy vết từ mã nguồn đến artifact và lần triển khai.
- Thời gian thu hồi quyền hoặc secret khi có yêu cầu khẩn cấp.
- Số phát hiện tái diễn liên quan đến ranh giới môi trường.

Mỗi chỉ số cần có phạm vi, mẫu số và chu kỳ đo rõ ràng. Ví dụ, số lượng kết nối đã rà soát chỉ có ý nghĩa khi biết tổng số kết nối cần quản lý và cách xác định kết nối hợp lệ.

## 9. Checklist thiết kế production boundary

- [ ] Đã xác định tài sản, dịch vụ, tài khoản cloud và dữ liệu thuộc production.
- [ ] Mỗi môi trường có mục đích, chủ sở hữu và mức độ tin cậy rõ ràng.
- [ ] Production và non-production được tách biệt bằng tài khoản, mạng hoặc biện pháp bù trừ phù hợp.
- [ ] Không có quyền truy cập production mặc định từ development, test hoặc sandbox.
- [ ] Danh tính người dùng, workload, quản trị viên và nhà cung cấp được phân quyền tối thiểu.
- [ ] Quyền đặc quyền có thời hạn, xác thực phù hợp và nhật ký truy vết.
- [ ] Dữ liệu production không được sao chép tùy tiện sang môi trường ít được bảo vệ.
- [ ] Secret và khóa mã hóa được tách theo môi trường, giới hạn quyền và có quy trình thu hồi.
- [ ] Pipeline và artifact có nguồn gốc, tính toàn vẹn và lịch sử promotion có thể xác minh.
- [ ] Luồng mạng vào và ra production có chủ sở hữu, lý do và lịch rà soát.
- [ ] Truy cập của bên thứ ba có phạm vi, thời hạn và quy trình thu hồi.
- [ ] Log, cảnh báo, sao lưu và quy trình khôi phục bao phủ các thành phần quan trọng.
- [ ] Kiểm thử production boundary có phê duyệt, phạm vi và giới hạn rõ ràng.
- [ ] Thay đổi về tài sản, quyền, kết nối và pipeline được cập nhật vào bản đồ ranh giới.

## Kết luận

Production boundary là tập hợp các ranh giới bảo vệ môi trường đang phục vụ nghiệp vụ thật. Để ranh giới có hiệu lực, cần tách môi trường và tài khoản phù hợp, giới hạn danh tính và luồng mạng, bảo vệ dữ liệu cùng secret, kiểm soát đường triển khai và ghi nhận hoạt động quản trị. Việc kiểm thử có phạm vi và theo dõi thay đổi giúp phát hiện những kết nối hoặc quyền mới có thể làm suy yếu sự tách biệt. Khi mỗi đường đi vào production đều có mục đích, chủ sở hữu, kiểm soát và bằng chứng, tổ chức có thể giảm nguy cơ truy cập trái phép và giới hạn tác động khi một thành phần bị xâm phạm.
