# Compartmentalization là gì?

## 1. Một sự cố ở dịch vụ phụ có thể lan xa đến đâu?

Một nền tảng học tập cho học viên tải bài tập lên và dùng worker để chuyển đổi tệp, chấm điểm, tạo báo cáo. Để triển khai nhanh, nhóm cho tất cả worker dùng chung tài khoản cơ sở dữ liệu có quyền đọc và sửa bảng điểm của mọi trường; API, worker, công cụ hỗ trợ và hệ thống xuất báo cáo cùng chạy trong một môi trường mạng có thể truy cập lẫn nhau.

Một ngày, worker xử lý tệp gặp lỗ hổng trong thư viện phân tích tài liệu. Nếu kẻ tấn công chiếm được tiến trình này, họ không chỉ tác động đến bài tập đang xử lý mà còn có thể:

- Sử dụng thông tin xác thực của worker để truy vấn bảng điểm các lớp khác.
- Đọc dữ liệu tenant khác dù chỉ kiểm soát một bài nộp.
- Gọi các dịch vụ nội bộ mà worker không cần cho công việc.
- Tìm hoặc dùng bí mật chung của hệ thống nếu chúng được chia sẻ quá rộng.
- Làm cạn tài nguyên dùng chung khiến chức năng chấm và xuất báo cáo cùng gián đoạn.

Lỗ hổng ban đầu xuất hiện ở **bộ xử lý tệp**, nhưng hậu quả có thể lan tới **dữ liệu điểm, danh tính, các dịch vụ khác và toàn hệ thống**. Vấn đề không chỉ là thiếu kiểm tra đầu vào; kiến trúc đã cho một thành phần quá nhiều đường đi và đặc quyền.

**Compartmentalization (phân khoang, cô lập thành các miền kiểm soát)** là nguyên tắc chia hệ thống thành những phần có **ranh giới bảo mật rõ ràng**, giới hạn quyền và khả năng tương tác giữa chúng, để sự cố hoặc việc chiếm quyền ở một phần **không dễ dàng lan sang phần khác**.

Hình ảnh gần gũi là các khoang kín nước trên một con tàu: nếu một khoang bị thủng, vách ngăn giúp nước không tràn ngay vào mọi khoang. Trong phần mềm, “vách ngăn” có thể là **danh tính, phân quyền, mạng, tiến trình, vùng dữ liệu, bí mật riêng và giới hạn tài nguyên**.

Bài này thuộc chương **Compartmentalization**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nội dung gắn với mục tiêu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước khi triển khai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa compartmentalization và giải thích mối liên hệ với **blast radius** và chuyển động ngang (*lateral movement*).
2. Xác định phần nào cần cách ly: dữ liệu, danh tính, mạng, quyền thực thi, bí mật, tác vụ nền và tài nguyên.
3. Phân biệt **phân khoang** với **phân đoạn mạng**, **đặc quyền tối thiểu** và **phòng vệ chiều sâu**.
4. Thiết kế luồng trao đổi qua ranh giới khoang mà vẫn có xác thực, phân quyền và xử lý lỗi an toàn.
5. So sánh các cách cách ly tenant, worker và môi trường vận hành theo chi phí, hiệu năng và rủi ro.
6. Xây ca kiểm thử chứng minh một khoang bị lỗi hoặc bị chiếm quyền không dễ vượt sang khoang khác.

## 2. Định nghĩa: khoang, ranh giới và vùng ảnh hưởng

Một **compartment** là tập hợp tài nguyên và năng lực được nhóm theo một mục đích hoặc cấp độ tin cậy, có ranh giới đủ rõ để kiểm soát việc truy cập từ bên ngoài khoang.

Ví dụ:

- Khoang xử lý tệp chưa tin cậy: nhận dữ liệu đầu vào, chạy parser trong môi trường giới hạn.
- Khoang nghiệp vụ điểm: thực hiện những thao tác được cấp trên bảng điểm.
- Khoang xuất báo cáo: đọc dữ liệu cần thiết, tạo tệp riêng tư, không sửa điểm.
- Khoang quản trị: giữ năng lực thay đổi cấu hình, cấp quyền, xử lý sự cố.
- Khoang của từng tenant: dữ liệu và quyền thuộc một trường hoặc tổ chức riêng.

Một khoang có ý nghĩa bảo mật khi nó đáp ứng các yêu cầu cơ bản:

| Thành phần của ranh giới | Câu hỏi cần trả lời |
| --- | --- |
| **Tài sản** | Khoang bảo vệ dữ liệu, khóa, chức năng hoặc hạ tầng nào? |
| **Danh tính** | Tác nhân nào có thể hoạt động trong khoang? Danh tính có dùng chung với khoang khác không? |
| **Quyền** | Có thể đọc, ghi, xóa, quản trị những tài nguyên nào? |
| **Kết nối** | Khoang được gọi tới đâu, từ đâu được phép gọi vào? |
| **Dữ liệu vào/ra** | Dữ liệu vượt ranh giới có được xác minh, giới hạn và ghi nhận không? |
| **Giới hạn tác động** | Nếu khoang gặp lỗi hoặc bị chiếm, những tài sản ngoài khoang nào còn có thể bị ảnh hưởng? |
| **Vòng đời** | Ai triển khai, thay cấu hình, cấp/thu hồi quyền và phục hồi khoang? |

### Blast radius là gì?

**Blast radius (phạm vi tác động)** là tập hợp các đối tượng, chức năng hoặc dữ liệu có thể bị ảnh hưởng bởi một sự cố hoặc điểm xâm nhập nhất định. Phân khoang nhằm **giảm blast radius**, không tuyên bố triệt tiêu mọi rủi ro.

```text
Không phân khoang:
  Worker bị chiếm
    ├─ Đọc/sửa dữ liệu mọi tenant
    ├─ Sử dụng khóa của dịch vụ khác
    ├─ Gọi API quản trị nội bộ
    └─ Gây quá tải nhiều dịch vụ dùng chung

Có phân khoang đúng:
  Worker bị chiếm
    ├─ Chỉ truy cập tệp và job đã được phân công
    ├─ Không có khóa quản trị hay quyền sửa điểm
    ├─ Không có đường mạng tới dịch vụ ngoài nhu cầu
    └─ Bị giới hạn CPU, bộ nhớ, số job và thời gian xử lý
```

Đoạn thứ hai thể hiện **mục tiêu thiết kế**, không phải cam kết tuyệt đối. Nếu parser chạy trong container có lỗi thoát cách ly, hoặc tài nguyên chia sẻ cấu hình sai, tác động vẫn có thể vượt khoang. Phải chọn cơ chế cô lập theo mô hình đe dọa và kiểm chứng thực tế.

## 3. Compartmentalization khác gì các nguyên tắc liên quan?

| Nguyên tắc | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Compartmentalization** | Chia hệ thống thành miền nào và kiểm soát giao tiếp giữa các miền ra sao? | Cô lập worker xử lý tệp với hệ thống chấm điểm |
| **Least privilege** | Trong một miền, danh tính được quyền thực hiện gì và trên tài nguyên nào? | Worker chỉ có quyền đọc job và ghi tệp tạm |
| **Defense in depth** | Nếu một lớp lỗi, lớp nào còn có thể ngăn thiệt hại? | Xác thực dịch vụ + network policy + quyền DB hẹp |
| **Attack surface reduction** | Có thể loại bỏ hoặc thu hẹp điểm vào, quyền và khả năng không cần thiết nào? | Không công khai cổng debug của worker |
| **Secure defaults** | Khi mới tạo, khoang có được mở truy cập rộng không? | Mặc định không cho kết nối xuyên khoang |
| **Fail secure** | Khi điểm thực thi hoặc phụ thuộc lỗi, ranh giới còn giữ không? | Policy service timeout không biến thành quyền truy cập chéo tenant |
| **Complete mediation** | Mọi lần qua ranh giới cần bảo vệ có kiểm tra phù hợp không? | API tạo job, worker và API tải đều kiểm tra phạm vi |

**Phân đoạn mạng (network segmentation)** chỉ là **một** cách hiện thực compartmentalization. Hai dịch vụ ở hai subnet nhưng dùng chung tài khoản quản trị, chung bí mật và cùng quyền DB có thể vẫn gây tác động qua lại rất lớn.

Ngược lại, hai dịch vụ có thể nằm trong cùng cụm hạ tầng nhưng sử dụng danh tính riêng, quyền dữ liệu hạn chế và chính sách kết nối chặt. Mức cách ly đạt được phụ thuộc cơ chế thực tế, không chỉ số lượng server hoặc sơ đồ mạng.

## 4. Chọn ranh giới theo tài sản và miền tin cậy

Không nên chia khoang chỉ theo tên nhóm phát triển hay vì “microservice nào cũng cần một khoang”. Hãy phân tích:

1. **Tài sản nhạy cảm:** bảng điểm, dữ liệu cá nhân, bài nộp, mã nguồn, token và khóa.
2. **Nguồn đầu vào:** người dùng Internet, webhook đối tác, tệp chưa tin cậy, thông điệp queue, nhân sự vận hành.
3. **Khả năng nguy hiểm:** sửa điểm, cấp quyền, đọc hàng loạt, tải mã thực thi, quản trị hạ tầng.
4. **Khả năng bị chiếm:** parser tệp, dịch vụ công khai, job xử lý mã, tích hợp bên ngoài.
5. **Phụ thuộc chung:** CSDL, cache, hàng đợi, identity provider, quản lý khóa, DNS, mạng và hạ tầng điều phối.
6. **Yêu cầu nghiệp vụ:** thành phần cần chia sẻ dữ liệu gì, với độ trễ, thông lượng và độ sẵn sàng nào?

### Minh họa xác định khoang

```mermaid
flowchart LR
    U["Người dùng Internet"] --> EDGE["API công khai / PEP"]
    PARTNER["Đối tác"] --> WH["Webhook gateway"]
    EDGE --> AUTH["Khoang xác thực & chính sách"]
    EDGE --> IN["Khoang tiếp nhận bài"]
    WH --> SCORE["Khoang kiểm tra kết quả"]
    IN --> QUAR[("Kho tệp cách ly")]
    QUAR --> PARSE["Khoang parser hạn chế"]
    PARSE --> Q[("Queue kết quả đã xác minh")]
    Q --> SCORE
    SCORE --> GRADES[("Dữ liệu điểm có kiểm soát tenant")]
    EDGE --> EXPORT["Khoang xuất báo cáo"]
    EXPORT --> GRADES
    EXPORT --> REPORT[("Kho báo cáo private")]
    OPS["Quản trị được ủy quyền"] --> ADMIN["Khoang vận hành riêng"]
```

Sơ đồ minh họa **miền tin cậy dự kiến**, không chứng minh tự động có cô lập. Để các khoang thực sự hiệu lực, phải kiểm tra kết nối, danh tính, quyền dữ liệu và xử lý đầu vào tại từng mũi tên.

### Các ranh giới quan trọng trong ví dụ

| Luồng | Điều kiện tối thiểu khi vượt ranh giới |
| --- | --- |
| Client → API | Xác thực theo nhu cầu, kiểm tra quyền trên đối tượng, giới hạn dữ liệu và lưu lượng |
| API → kho tệp cách ly | Chỉ ghi vào nơi riêng tư, gắn thông tin nguồn, trạng thái chưa xử lý |
| Kho tệp → parser | Cung cấp đúng tệp của job; parser chạy quyền hẹp, không tự điều khiển tài nguyên khác |
| Parser → queue kết quả | Dữ liệu có schema và phạm vi rõ; không tin đầu ra parser như quyền thay đổi điểm |
| Queue → dịch vụ điểm | Xác minh job, tenant, trạng thái và quyền nghiệp vụ trước khi ghi |
| Export → CSDL | Đọc dữ liệu cần thiết theo job, không có quyền sửa hoặc quản trị DB |
| Quản trị → hạ tầng | Danh tính mạnh, quyền tạm thời khi cần, kênh quản trị riêng và kiểm toán |

## 5. Các chiều phân khoang cần thiết

### 5.1. Phân khoang danh tính và đặc quyền

Mỗi workload nên có danh tính riêng theo nhiệm vụ. Không để notification worker, export worker và service chấm điểm cùng sử dụng một tài khoản DB có toàn quyền. Nếu một token của worker bị lộ, nó không nên dùng được để điều hành khoang khác.

**Cần kiểm chứng:** principal nào sở hữu token, token truy cập tài nguyên nào, có thể đóng vai role mạnh hơn hay đọc bí mật của thành phần khác không?

### 5.2. Phân khoang dữ liệu

Tách hoặc giới hạn dữ liệu theo tenant, mức nhạy cảm, mục đích sử dụng và vòng đời. Có thể dùng CSDL riêng, schema riêng, chính sách theo hàng hoặc kết hợp; điều quan trọng là **không dựa vào tham số tenant do client tự khai**.

**Cần kiểm chứng:** một truy vấn, báo cáo, cache key, bản sao lưu hay object có thể trả dữ liệu ngoài phạm vi không?

### 5.3. Phân khoang mạng

Giới hạn nguồn được kết nối tới API, cơ sở dữ liệu, dịch vụ khóa và quản trị; giảm khả năng gọi ngang giữa những thành phần không có quan hệ nghiệp vụ.

**Cần kiểm chứng:** cả ingress và egress; chỉ chặn kết nối vào mà vẫn cho tiến trình bị chiếm gọi mọi đích không đồng nghĩa cách ly đầy đủ.

### 5.4. Phân khoang thực thi

Parser, tác vụ chuyển đổi tệp, công cụ xử lý nội dung hoặc mã không tin cậy cần chạy với quyền hệ điều hành hẹp, không dùng chung secret không cần thiết và giới hạn tài nguyên. Tùy mức tin cậy và rủi ro, có thể cân nhắc tiến trình riêng, container, sandbox hoặc máy ảo.

**Cần kiểm chứng:** cơ chế có ngăn truy cập filesystem, tiến trình, network, metadata service và bí mật của workload khác không? Container chỉ là một lớp cô lập, không được mặc định coi ngang bằng với ranh giới bảo mật mạnh nhất.

### 5.5. Phân khoang môi trường và vận hành

Staging và production không nên dùng chung tài khoản triển khai quyền cao, secret, dữ liệu cá nhân hoặc kết nối quản trị. Một bản build hoặc workflow thử nghiệm không được tự có đường tới production.

**Cần kiểm chứng:** pipeline staging có thể thay đổi IAM, secret hoặc tài nguyên production hay không?

### 5.6. Phân khoang tài nguyên và lỗi

Một tenant hoặc job không được chiếm hết bộ nhớ, worker, queue, kết nối CSDL hoặc dung lượng lưu trữ của phần còn lại. Quota, giới hạn đồng thời, timeout, backpressure và hạn mức tài nguyên giúp giảm sự cố lan truyền.

**Cần kiểm chứng:** một workload quá tải có khiến tất cả khoang khác mất khả năng phục vụ không? Các dependency chia sẻ vẫn có thể là điểm lỗi chung.

## 6. Thiết kế luồng giao tiếp xuyên khoang

Một hệ thống vẫn phải trao đổi dữ liệu để làm việc. Phân khoang không phải cấm mọi giao tiếp, mà là **thiết kế đường qua ranh giới có kiểm soát**.

Một giao tiếp đáng tin cần:

- **Danh tính nguồn:** biết thành phần hoặc người gọi thực sự là ai, không chỉ tin header dễ giả mạo.
- **Hành động được phép:** gọi API nào, ghi thông điệp loại nào, dùng quyền gì?
- **Đối tượng và phạm vi:** dữ liệu lớp nào, tenant nào, job nào, môi trường nào?
- **Đầu vào giới hạn:** schema, kiểu dữ liệu, kích thước, số lượng và trạng thái được chấp nhận.
- **Toàn vẹn và chống phát lại:** yêu cầu đặc biệt với webhook và thông điệp bất đồng bộ.
- **Hành vi lỗi:** nếu không xác minh được quyền hoặc nguồn thông điệp thì không tự mở đường truy cập.
- **Quan sát:** ghi nhận thay đổi trạng thái và lỗi mà không làm lộ bí mật.

### Quy tắc về trust boundary

Không được coi dữ liệu “nội bộ” là chắc chắn tin cậy chỉ vì đến từ queue hay subnet riêng. Một job có thể chứa dữ liệu do client gửi, bị sửa, lặp hoặc cũ. Worker phải xác minh job theo nguồn có thẩm quyền và chỉ thực thi trong phạm vi hợp lệ.

### Phân biệt tính xác thực nguồn với quyền nghiệp vụ

Một webhook có chữ ký đúng chứng minh thông điệp liên quan đến bên có khóa ký theo giao thức. Nó **không** tự chứng minh `submissionId` thuộc tenant đúng, kết quả được phép ghi hay job còn hiệu lực. Khoang xử lý kết quả phải kiểm tra quyền và trạng thái trước khi ghi điểm.

## 7. Phân khoang trong hệ thống đa tenant

Một nền tảng có nhiều trường học là ví dụ rõ về compartmentalization: dữ liệu trường A không được lộ sang trường B ngay cả khi dùng chung phần mềm.

### Ba mô hình điển hình

| Mô hình | Ý tưởng | Ưu điểm | Giới hạn hoặc rủi ro |
| --- | --- | --- | --- |
| **Pooled** | Nhiều tenant dùng chung ứng dụng và dữ liệu, phân biệt bằng trường/chính sách tenant | Hiệu quả tài nguyên, vận hành đơn giản hơn | Sai sót truy vấn, policy, cache hoặc worker có thể tạo rủi ro chéo tenant |
| **Bridge/hybrid** | Dùng chung một số lớp, tách riêng một số dữ liệu hoặc tài nguyên | Có thể cân bằng chi phí và mức cô lập | Phải chỉ rõ ranh giới nào được chia sẻ và cơ chế nào tách biệt |
| **Silo** | Tách nhiều thành phần, có thể gồm cơ sở dữ liệu hoặc workload riêng theo tenant | Giới hạn một số kiểu tác động xuyên tenant | Chi phí và độ phức tạp vận hành cao hơn; control plane/secret có thể vẫn dùng chung |

Không có mô hình đúng tuyệt đối. Cần phân loại dữ liệu và yêu cầu khách hàng, yêu cầu pháp lý nếu có, khả năng phục hồi, chi phí và mức ảnh hưởng chấp nhận được.

### Tenant isolation không chỉ là `WHERE tenant_id = ?`

Một truy vấn có `WHERE tenant_id = ?` lấy từ body client vẫn có thể bị lợi dụng. Hệ thống cần ràng buộc tenant với **danh tính đã xác thực**, tài nguyên đã xác minh, chính sách quyền và các đường đọc dữ liệu.

Các đường dễ bị quên:

1. Cache có key thiếu tenant.
2. API tìm kiếm hoặc export trả dữ liệu từ nhiều lớp.
3. Job nền mang `tenantId` tự khai.
4. URL tải tệp hoặc CDN không kiểm tra quyền.
5. Backup, log hoặc hệ thống phân tích chứa dữ liệu của nhiều tenant.
6. Tài khoản vận hành có quyền rộng trên mọi khách hàng.

Sự cô lập phải được kiểm tra **từ đầu đến cuối**, không chỉ dựa trên một truy vấn mẫu.

## 8. Ví dụ phân khoang cho worker xử lý tệp

### Thiết kế ban đầu: mọi năng lực dùng chung

```text
Uploader → API → Queue → GeneralWorker
                              │
                              ├─ Parser tệp bất kỳ
                              ├─ Đọc và sửa mọi điểm
                              ├─ Đọc mọi secret
                              └─ Ghi vào bucket công khai
```

Nếu parser gặp lỗi thực thi mã, quyền của `GeneralWorker` quá rộng. Cách tiếp cận phân khoang tách các trách nhiệm:

```text
Uploader → API có quyền → Kho tệp cách ly
                              │
                              ▼
                       ParserWorker
                       - Không có quyền sửa điểm
                       - Không có secret quản trị
                       - Chỉ đọc đúng input
                       - Giới hạn mạng và tài nguyên
                              │
                              ▼
                       Kết quả trung gian
                              │
                              ▼
                       GradingService
                       - Xác minh job/tenant
                       - Áp quy tắc nghiệp vụ
                       - Quyền ghi điểm có kiểm soát
```

### Vì sao hai tiến trình khác nhau chưa chắc đủ?

Nếu parser và grading service:

- dùng cùng IAM role toàn quyền;
- mount chung mọi secret;
- truy cập trực tiếp cùng dữ liệu nhạy cảm;
- nằm trên môi trường không giới hạn quyền tiến trình; hoặc
- có giao diện điều khiển không được xác thực;

thì chia thành hai container hoặc hai repository chỉ làm **chia cấu trúc phần mềm**, không tạo được khoang cô lập có hiệu lực.

### Các yêu cầu tối thiểu của khoang parser

| Tài nguyên/năng lực | Parser cần | Parser không nên có |
| --- | --- | --- |
| Tệp đầu vào | Đọc tệp của job cụ thể | Liệt kê toàn bộ kho tệp người dùng |
| Tệp đầu ra | Ghi kết quả trung gian vào nơi riêng tư | Xuất trực tiếp điểm hoặc phát hành dữ liệu công khai |
| CSDL bảng điểm | Không cần truy cập trực tiếp | Quyền `SELECT/UPDATE/DELETE` điểm mọi tenant |
| Danh tính | Workload identity riêng và ngắn hạn khi phù hợp | Khóa root, token quản trị, secret của dịch vụ khác |
| Kết nối mạng | Chỉ đích cần cho xử lý và trả kết quả | Tự gọi tới console quản trị, metadata hoặc dịch vụ ngoài không cần |
| Tài nguyên | CPU/RAM/thời gian tối đa, số job đồng thời | Khả năng chiếm toàn bộ tài nguyên chung |

## 9. Ví dụ API: xác minh phạm vi trước khi đưa job qua khoang

Đoạn mã dưới là **pseudocode TypeScript** nhằm minh họa điểm thực thi bảo mật, không phải ứng dụng có thể chạy trực tiếp.

```ts
type TrustedPrincipal = {
  id: string;
  tenantId: string;
};

type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

async function requestSubmissionParse(
  actor: TrustedPrincipal,
  assignmentIdFromClient: string,
  storedFileIdFromClient: string
): Promise<{ status: number; jobId?: string }> {
  // Tài nguyên tra cứu trong tenant của danh tính đã xác thực.
  const assignment = await assignments.findWithinTenant(
    assignmentIdFromClient,
    actor.tenantId
  );
  if (!assignment) return { status: 404 };

  const file = await uploads.findAuthorizedFile({
    fileId: storedFileIdFromClient,
    tenantId: actor.tenantId,
    uploadedBy: actor.id,
    assignmentId: assignment.id
  });
  if (!file) return { status: 404 };

  const decision: Decision = await policy.evaluate({
    subject: actor.id,
    action: "submission.parse",
    resourceId: assignment.id,
    tenantId: actor.tenantId
  });
  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Chỉ tạo job có phạm vi từ dữ liệu máy chủ đã xác minh.
  const job = await jobs.create({
    requestedBy: actor.id,
    tenantId: actor.tenantId,
    assignmentId: assignment.id,
    storedFileId: file.id,
    jobType: "PARSE_SUBMISSION"
  });

  return { status: 202, jobId: job.id };
}
```

**Cách đoạn mã hỗ trợ phân khoang:**

1. Client chỉ cung cấp mã định danh, không tự cấp tenant hoặc quyền.
2. Đối tượng tệp được ràng buộc với người tải và bài tập phù hợp.
3. Quyết định được hỏi theo action/resource/tenant trước khi tạo job.
4. Job chứa phạm vi đã xác minh để worker có thể kiểm tra tiếp, không phải một lệnh tổng quát.
5. Khi không có quyết định `ALLOW` hợp lệ, không có đường tạo job nhạy cảm.

Trong ứng dụng thực cần xử lý lỗi repository, xác thực file upload, kiểm tra trạng thái bài tập, quota, idempotency và lưu job/queue bền vững. Worker phải đọc job từ nguồn đáng tin, xác minh trạng thái và giới hạn tệp có thể truy cập; **không được dùng việc API đã kiểm tra như lý do để bỏ hết kiểm soát tại worker**.

## 10. Chính sách mạng và workload: giới hạn đường đi thực tế

Một cách thể hiện intent ở Kubernetes là NetworkPolicy. Ví dụ dưới là **minh họa giới hạn ingress/egress cho pod parser**, không phải manifest hoàn chỉnh có thể áp dụng nguyên xi cho mọi cluster:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: parser-restricted
  namespace: grading
spec:
  podSelector:
    matchLabels:
      app: parser-worker
  policyTypes:
    - Ingress
    - Egress
  ingress: []   # Không nhận kết nối inbound theo policy này.
  egress: []    # Mặc định chặn egress, chỉ thêm đích thực sự cần.
```

**Giới hạn của ví dụ:** pod sẽ không tự liên lạc được với DNS, API, object storage hay các dịch vụ cần thiết nếu chưa định nghĩa egress tương ứng. Phải bổ sung các quy tắc cụ thể theo kiến trúc và kiểm thử, thay vì copy manifest rồi làm gián đoạn worker.

NetworkPolicy còn phụ thuộc vào **CNI/plugin triển khai chính sách** và các đặc tính mạng của môi trường. Nó không thay thế IAM, phân quyền nghiệp vụ hoặc hạn chế quyền chạy container. Cần thử kết nối được phép và kết nối bị từ chối từ **đúng danh tính workload**, trên đường mạng thực tế.

### Những lớp bảo vệ cần xét thêm

- **Workload identity:** không dùng chung service account có quyền cloud rộng.
- **Runtime:** tránh chạy đặc quyền, hạn chế capability, mount filesystem và secret không cần.
- **Storage:** chỉ cấp đọc/ghi trên object hoặc prefix cần thiết; giữ tệp riêng tư.
- **Egress:** giới hạn kết nối ra ngoài, bao gồm các đích có thể mang dữ liệu nhạy cảm.
- **Quotas:** giới hạn số job, CPU, bộ nhớ, thời gian và tài nguyên dùng chung.
- **Logging:** không đưa secret hoặc dữ liệu cá nhân vào log tập trung quá rộng.

## 11. Bí mật và quản lý khóa cũng phải phân khoang

Một ranh giới thường bị bỏ qua là **secret**. Nếu một khóa hoặc token dùng chung cho nhiều thành phần, một khoang bị chiếm có thể sử dụng năng lực của các khoang khác.

Ví dụ không nên thiết kế:

```text
MASTER_SECRET dùng chung:
  - Ký token phiên
  - Xác minh webhook
  - Mã hóa báo cáo
  - Truy cập CSDL mọi tenant
```

Nên phân tách theo **mục đích, môi trường và phạm vi cần thiết**. Workload nào cần gọi KMS cũng phải có quyền gọi thao tác cụ thể, vì ngay cả khóa không thể trích xuất vẫn có thể bị lạm dụng thông qua API ký/giải mã nếu IAM quá rộng.

Một secret manager không tự tạo phân khoang nếu mọi pod đều có quyền đọc mọi secret. Cần kiểm tra quyền truy cập thực tế, thời hạn credential, quy trình xoay vòng và hậu quả khi một secret bị lộ.

## 12. Compartmentalization và tính sẵn sàng

Phân khoang còn giúp giảm **sự cố lan truyền** dù nguyên nhân ban đầu không phải tấn công. Ví dụ một tenant nộp quá nhiều tệp hoặc một parser mắc vòng lặp vô hạn.

### Cô lập tài nguyên

| Cơ chế | Mục tiêu | Điều không được suy diễn quá mức |
| --- | --- | --- |
| **CPU/RAM limit** | Tránh một worker dùng hết tài nguyên | Không ngăn được mọi lỗi gây quá tải service chung |
| **Quota per tenant** | Giới hạn dung lượng và tốc độ dùng tài nguyên | Tenant có thể vẫn tạo nhiều yêu cầu nhỏ gây tải nền |
| **Bulkhead/worker pool riêng** | Một loại job quá tải không chiếm hết khả năng xử lý | Phụ thuộc DB/queue chung vẫn có thể nghẽn |
| **Timeout/cancellation** | Giới hạn thời gian giữ tài nguyên và xử lý treo | Timeout không tự dừng mọi tác vụ nền nếu thiếu cơ chế hủy |
| **Queue riêng hoặc phân vùng** | Giảm nhiễu giữa nhóm job/tenant | Cần kiểm soát quyền publish/consume và tránh lộ thông điệp |
| **Circuit breaker/backpressure** | Giảm lan truyền lỗi và bảo vệ phụ thuộc | Không được dùng fallback để bỏ qua kiểm soát bảo mật |

### Phân khoang bảo mật và phân khoang lỗi hỗ trợ nhau

Một pool riêng có thể giúp hệ thống tiếp tục phục vụ trang công khai khi parser quá tải, nhưng nếu pool dùng chung tài khoản DB toàn quyền thì về bảo mật vẫn chưa đạt. Ngược lại, hai worker có IAM hẹp nhưng cùng dùng một hàng đợi không giới hạn cũng có thể khiến nhau chết nghẽn.

Thiết kế phải xem **cả quyền truy cập và tiêu thụ tài nguyên** của từng khoang.

## 13. Nếu một khoang bị chiếm, chuyện gì xảy ra?

Khi review kiến trúc, hãy giả định một thành phần bị kiểm soát hoàn toàn ở phạm vi của nó. Sau đó trả lời:

1. Có thể đọc những secret nào?
2. Có thể kết nối tới những endpoint, service và CSDL nào?
3. Có thể đọc, sửa, xóa hoặc công khai dữ liệu tenant nào?
4. Có thể gửi thông điệp giả hoặc chèn job qua queue không?
5. Có thể tự nâng quyền, đóng vai workload khác hoặc sửa cấu hình không?
6. Có thể làm cạn tài nguyên của khoang khác không?
7. Ai phát hiện, cô lập, thu hồi credential và phục hồi phần bị ảnh hưởng?

### Ma trận tác động khi bị chiếm

| Khoang giả định bị chiếm | Tác động hợp lệ trong nhiệm vụ | Tác động cần bị ngăn |
| --- | --- | --- |
| Parser bài nộp | Xử lý tệp được giao, ghi kết quả trung gian | Sửa bảng điểm, đọc secret quản trị, gọi API quản trị |
| Notification worker | Đọc thông tin thông báo tối thiểu và gửi email | Đọc mọi điểm, thay phân công lớp, xuất toàn bộ dữ liệu |
| Export worker | Đọc dữ liệu trong phạm vi job, ghi báo cáo riêng tư | Sửa/xóa điểm, công khai bucket, quản lý IAM |
| Tenant A qua API | Thao tác trên tài nguyên được cấp trong tenant A | Truy cập tenant B bằng cách đổi ID |
| CI staging | Build và triển khai tài nguyên staging được chỉ định | Sửa production, đọc secret production, tự cấp role mạnh |
| Giao diện quản trị | Hoạt động được cấp theo danh tính có quyền | Cho người chưa xác thực hoặc người dùng thường truy cập |

Nếu một khoang có khả năng đọc tài sản nhạy cảm của nhiều tenant vì nhu cầu nghiệp vụ thực sự, phải ghi đó là **rủi ro còn lại** và áp dụng kiểm soát bổ sung như phê duyệt, giám sát, giới hạn xuất dữ liệu hoặc tách quá trình.

## 14. Case study: tách xử lý bài nộp khỏi dữ liệu điểm

### Bối cảnh

Nền tảng cho phép học viên nộp PDF. Parser lấy nội dung, dịch vụ chấm bài đánh giá bài nộp, giảng viên xác nhận điểm. Tất cả đang chạy chung deployment `grading-all-in-one`, dùng tài khoản DB có quyền `UPDATE grades` và quyền đọc mọi tệp ở bucket.

Một parser xử lý tệp không tin cậy có xác suất gặp lỗi cao hơn một dịch vụ chỉ đọc dữ liệu đã kiểm tra. Việc gộp quyền tạo điều kiện để lỗi ở parser lan thẳng sang bảng điểm.

### Quyết định thiết kế

| Thành phần | Trước | Sau phân khoang | Vì sao |
| --- | --- | --- | --- |
| Tiếp nhận tệp | Nhận tệp và chạy parser ngay dưới quyền API | API kiểm tra quyền; tệp lưu vào vùng cách ly | Giảm quyền xử lý đầu vào chưa tin cậy |
| Parser | Có quyền DB và secret chung | Workload riêng, không sửa điểm, giới hạn CPU/RAM/network | Hạn chế blast radius nếu parser bị chiếm |
| Kết quả parser | Ghi trực tiếp vào bảng điểm | Ghi kết quả trung gian theo schema và job có nguồn tin cậy | Tách dữ liệu phân tích khỏi quyền thay đổi nghiệp vụ |
| Grading service | Tin kết quả parser | Xác minh job, tenant, trạng thái và điều kiện nghiệp vụ | Không trao quyền sửa điểm cho parser |
| Kho tệp | Một bucket quyền rộng | Vùng đầu vào cách ly và đầu ra riêng tư với quyền khác nhau | Giảm đọc/ghi ngoài phạm vi |
| Pipeline | Quyền triển khai toàn hệ thống | Danh tính triển khai theo thành phần/môi trường | Hạn chế xâm nhập từ đường CI/CD |

### Luồng được đề xuất

```mermaid
sequenceDiagram
    participant H as Học viên
    participant A as API nộp bài
    participant S as Kho tệp cách ly
    participant P as Parser worker
    participant G as Dịch vụ chấm
    participant D as CSDL điểm
    H->>A: Nộp bài theo assignmentId
    A->>A: Xác minh danh tính và quyền nộp
    A->>S: Lưu tệp riêng tư, gắn job/tenant
    A-->>H: Trả mã bài nộp
    P->>S: Đọc đúng tệp trong job
    P->>G: Gửi kết quả trung gian có phạm vi
    G->>G: Xác minh job, trạng thái, tenant và quyền nghiệp vụ
    G->>D: Chỉ thực hiện cập nhật hợp lệ
    Note over P,D: Parser không trực tiếp có quyền sửa điểm
```

### Risk → control → verification

| Risk ID | Kịch bản | Control | Kiểm chứng |
| --- | --- | --- | --- |
| **C-01** | Parser bị chiếm, thử sửa điểm | Danh tính parser không có quyền DB ghi điểm | Gửi truy vấn `UPDATE grades` từ danh tính parser phải bị từ chối |
| **C-02** | Parser cố đọc tệp lớp khác | Kho dữ liệu phân quyền theo job và tenant | Thử job/tệp khác phạm vi bị từ chối |
| **C-03** | Parser truy cập service quản trị | Network policy và authn/authz nội bộ | Thử kết nối/gọi API ngoài nhu cầu bị chặn |
| **C-04** | Đầu ra parser giả mạo job | Dịch vụ chấm xác minh nguồn và trạng thái | Job sai tenant, sai schema, bị phát lại không làm thay đổi điểm |
| **C-05** | Tệp độc hại gây quá tải | Giới hạn CPU/RAM/thời gian/quota | Fault injection chứng minh các khoang khác còn khả dụng theo mục tiêu |
| **C-06** | Kho tệp đầu vào bị cấu hình public | Mặc định private; quyền theo identity | Thử truy cập không xác thực không nhận được tệp |
| **C-07** | Policy service lỗi | Fail-secure; không bỏ qua kiểm tra | Không tạo/hoàn tất thao tác nhạy cảm khi thiếu quyết định quyền |

### Đánh đổi và rủi ro còn lại

Thiết kế mới có thêm queue/luồng trung gian, danh tính dịch vụ và nhu cầu quan sát. Độ trễ có thể tăng, vận hành phức tạp hơn, và lỗi cấu hình có thể khiến job bị treo. Tuy nhiên trách nhiệm rõ hơn và có thể giới hạn hậu quả của một điểm xâm nhập.

Rủi ro còn lại gồm: lỗ hổng cách ly runtime, quyền IAM bị cấp sai, dependency chia sẻ bị lỗi, dữ liệu kết quả bị lợi dụng ở phía dịch vụ chấm hoặc một người có quyền thật thực hiện hành vi sai. Vì vậy cần kiểm thử xuyên khoang và rà soát sau thay đổi.

## 15. Kiểm thử chứng minh ranh giới không chỉ tồn tại trên sơ đồ

### 15.1. Kiểm thử quyền bằng danh tính thực

Một comment “parser không được sửa điểm” không có giá trị nếu service account thực tế có quyền `UPDATE`. Hãy thử trên môi trường kiểm soát bằng **danh tính tương đương workload**.

| Ca thử | Hành động | Kết quả kỳ vọng |
| --- | --- | --- |
| T-01 | Parser đọc đúng tệp của job | Được phép theo chính sách |
| T-02 | Parser đọc tệp tenant khác | Bị từ chối |
| T-03 | Parser chạy `UPDATE` bảng điểm | Bị từ chối tại DB hoặc tầng tương ứng |
| T-04 | Parser đọc secret của grading/admin | Bị từ chối |
| T-05 | Parser gọi API quản trị qua mạng | Bị ngăn bởi kết nối và/hoặc phân quyền |
| T-06 | Grading service xử lý message sai schema/job | Không thay đổi điểm, không tạo side effect trái phép |
| T-07 | Notification worker đọc toàn bộ bảng điểm | Bị từ chối |
| T-08 | Pipeline staging triển khai production | Bị từ chối |
| T-09 | User tenant A đổi `courseId` sang tenant B | Không có dữ liệu tenant B |
| T-10 | Tệp đầu vào bị truy cập trực tiếp khi không có quyền | Không trả nội dung |

### 15.2. Kiểm thử lỗi và lan truyền

Mô phỏng parser treo, dùng nhiều bộ nhớ, service điểm timeout, queue chậm, cache mất kết nối hoặc một khoang không phản hồi. Kết quả mong đợi không chỉ là xử lý lỗi mà còn là **giữ các bất biến bảo mật**:

- Job chưa xác minh không tự được đánh dấu hoàn thành.
- Dữ liệu chưa quét/kiểm tra không được phát hành.
- Khi mất quyền truy cập nơi riêng tư, không chuyển sang bucket công khai.
- Khi policy service không khả dụng, không bỏ qua phân quyền.
- Khoang khác không được tự chạy dưới quyền quản trị để “cứu” một job lỗi.

### 15.3. Kiểm thử sự cố vượt khoang

Đặt giả định “parser bị chiếm” rồi kiểm tra từ vị trí parser có thể truy cập gì. Không cần khai thác lỗ hổng thật; có thể dùng probe, integration test, policy simulator hoặc danh tính test để kiểm tra kết nối và quyền trong phạm vi cho phép.

**Bằng chứng mạnh hơn sơ đồ:** kết quả thử quyền DB, network, object storage, IAM, KMS, log và CI/CD, kèm thời điểm, môi trường, principal và những điều chưa kiểm tra được.

## 16. Quy trình thiết kế compartmentalization trước triển khai

1. **Liệt kê tài sản và hành động:** dữ liệu nào cần bảo vệ, thành phần nào đọc/ghi, sự cố nào có hậu quả cao?
2. **Lập danh mục danh tính:** người dùng, API, worker, webhook, admin, CI/CD và nhà cung cấp bên ngoài.
3. **Vẽ luồng dữ liệu:** chỉ rõ mỗi nơi nhận đầu vào từ ai, gửi đi đâu, dùng quyền gì.
4. **Xác định miền tin cậy và khoang:** tách nơi xử lý dữ liệu không tin cậy với nơi giữ bí mật và quyền cao.
5. **Viết bất biến bảo mật:** ví dụ “parser không được sửa điểm”, “tenant A không được đọc tenant B”.
6. **Thiết kế PEP ở mọi ranh giới:** xác thực nguồn, kiểm tra hành động/tài nguyên/tenant, giới hạn payload.
7. **Thiết kế cô lập thực thi và tài nguyên:** danh tính, kết nối, vùng dữ liệu, secret, CPU/RAM/quota.
8. **Xác định đường lỗi:** timeout, unavailable, job cũ, queue lặp, thu hồi quyền và sự cố khoang chia sẻ.
9. **Ghi đánh đổi và rủi ro còn lại:** chi phí, latency, độ phức tạp, phụ thuộc chung, khả năng phục hồi.
10. **Chuẩn bị bằng chứng kiểm chứng:** negative test, fault injection và test quyền hiệu lực sau triển khai.

### Mẫu quyết định kiến trúc rút gọn

```text
Decision ID: COMP-01
Tài sản: Bài nộp của học viên và bảng điểm theo tenant.
Kịch bản: Parser xử lý tệp bị chiếm, cố đọc/sửa dữ liệu bên ngoài job.

Boundary:
- Parser riêng với grading service.
- Mỗi workload có danh tính/secret riêng.
- Kho tệp đầu vào cách ly với kho báo cáo.

Controls:
- Parser chỉ đọc input của job và ghi kết quả trung gian.
- Không có quyền sửa bảng điểm hoặc IAM.
- Chặn network ngoài những đích đã phê duyệt.
- Grading service xác minh job, tenant, trạng thái và quyền.
- Giới hạn CPU/RAM/thời gian và số job.

Verification:
- Test parser không UPDATE grades hoặc đọc secret admin.
- Test chéo tenant/job, message sai và phát lại.
- Test kết nối mạng và quyền kho tệp hiệu lực.
- Fault injection khi parser treo và policy service lỗi.

Trade-off:
- Tăng số workload, chính sách và bước giao tiếp.

Residual risk:
- Lỗi cấu hình, shared dependency và khả năng thoát sandbox.
Owner/review:
- Backend + Platform/Security; review khi thêm parser hoặc đích egress.
```

## 17. Những ngộ nhận và anti-pattern

**“Chia thành microservice là đã phân khoang.”** Nếu mọi service dùng cùng DB admin role, secret, mạng mở và được phép gọi nhau tùy ý, blast radius vẫn lớn.

**“Chỉ cần có nhiều namespace Kubernetes.”** Namespace hỗ trợ phân nhóm tài nguyên, nhưng mức cô lập phụ thuộc NetworkPolicy, RBAC, runtime, quyền workload và cách cấu hình cụm. Không coi namespace mặc định là ranh giới an toàn tuyệt đối.

**“Tách database theo tenant là không thể lộ chéo tenant.”** API hoặc admin principal vẫn có thể truy cập nhiều database; backup, kho tệp và hệ thống analytics có thể chia sẻ dữ liệu. Phải kiểm tra mọi đường.

**“Chỉ cần chặn inbound, không cần quản lý egress.”** Thành phần bị chiếm có thể dùng outbound để gọi dịch vụ nhạy cảm hoặc chuyển dữ liệu ra ngoài.

**“Service nội bộ có thể tin mọi payload từ queue.”** Message có thể sai, bị lặp, chứa giá trị client kiểm soát hoặc đến sau khi quyền thay đổi; cần xác minh tại nơi thực thi.

**“Một worker không có quyền DB nhưng có KMS admin là an toàn.”** Quyền sử dụng khóa, IAM và những tài nguyên phụ có thể gián tiếp cho năng lực rất rộng; cần xem quyền hiệu lực thực tế.

**“Cứ chia càng nhiều khoang càng tốt.”** Quá nhiều ranh giới không cần thiết làm tăng vận hành, lỗi cấu hình và luồng giao tiếp. Khoang phải phản ánh tài sản, mức tin cậy và rủi ro, không chỉ thỏa mãn một sơ đồ đẹp.

**“Khi một khoang lỗi, cấp quyền admin tạm cho mọi worker để phục hồi.”** Cách này xóa ranh giới trong lúc hệ thống dễ bị tấn công nhất. Cần cơ chế break-glass có kiểm soát nếu nghiệp vụ thực sự yêu cầu.

## 18. Bài tập thực hành: xác định khoang cho nền tảng học tập

Một hệ thống có các thành phần:

- `upload-api`: nhận bài nộp của nhiều trường.
- `document-parser`: mở và trích xuất nội dung PDF.
- `grade-service`: chấm và sửa điểm theo quy tắc nghiệp vụ.
- `report-export`: tạo CSV cho giảng viên.
- `notification-worker`: gửi email.
- `ops-console`: quản trị và xử lý sự cố.

Hiện tại tất cả cùng dùng một IAM role, một secret DB có quyền quản trị, một bucket công khai và một mạng không có chính sách kết nối nội bộ.

**Yêu cầu:** (1) đề xuất ít nhất bốn khoang; (2) vẽ ranh giới và luồng cần được cho phép; (3) xác định đặc quyền cần loại bỏ; (4) viết sáu ca kiểm thử từ chối; (5) nêu một shared dependency có thể khiến nhiều khoang cùng lỗi; (6) ghi hai đánh đổi khi triển khai.

### Gợi ý đối chiếu

**Khoang đề xuất:** tiếp nhận bài; parser tệp chưa tin cậy; nghiệp vụ điểm; xuất báo cáo; thông báo; vận hành. Các khoang có thể chia tài nguyên hợp lý nhưng phải giữ ranh giới danh tính, quyền và dữ liệu.

**Đặc quyền cần thu hẹp:** parser không có quyền sửa điểm; export chỉ đọc dữ liệu cần cho job; notification không được đọc bảng điểm toàn cục; ops không mặc định có credential truy cập mọi dữ liệu; bucket không public; staging không có quyền production.

**Sáu negative tests:** parser sửa điểm bị từ chối; parser đọc secret admin bị từ chối; giảng viên tenant A xuất báo cáo tenant B bị từ chối; notification đọc mọi điểm bị từ chối; truy cập tệp trực tiếp không xác thực bị từ chối; job sai tenant hoặc bị phát lại không làm đổi điểm.

**Shared dependency:** một CSDL, queue, hệ thống identity hoặc mạng điều phối chung có thể gây lỗi lan rộng nếu không giới hạn tài nguyên và dự phòng phù hợp.

**Đánh đổi:** thêm hạ tầng và cấu hình IAM/NetworkPolicy; tăng độ trễ giao tiếp và nhu cầu quan sát; bù lại có thể giới hạn hậu quả của lỗi parser và giảm quyền không cần thiết.

## 19. Checklist review thiết kế phân khoang

- [ ] Đã xác định tài sản, hành động nhạy cảm và mức tác động cần giới hạn?
- [ ] Có danh mục khoang theo mức tin cậy, nhiệm vụ và dữ liệu?
- [ ] Có sơ đồ các đường dữ liệu, điều khiển và ranh giới qua lại?
- [ ] Mỗi workload có danh tính và quyền đủ hẹp, không chia secret tùy tiện?
- [ ] Tenant, môi trường và tài nguyên nhạy cảm được ràng buộc bằng nguồn tin cậy?
- [ ] Có giới hạn cả ingress, egress và đường gọi nội bộ không cần thiết?
- [ ] Parser hoặc thành phần xử lý đầu vào không tin cậy có vùng thực thi hạn chế?
- [ ] Dữ liệu tạm, dữ liệu đã kiểm tra, báo cáo và backup có chính sách truy cập đúng mức?
- [ ] Job/queue/webhook qua ranh giới có xác thực, phân quyền, chống lặp và kiểm tra trạng thái?
- [ ] Thành phần bị chiếm có thể giả danh workload khác hoặc tự nâng quyền không?
- [ ] Có hạn mức CPU/RAM, số job, quota tenant và phương án chống lỗi lan truyền?
- [ ] Các dependency dùng chung đã được nhận diện và xử lý theo mục tiêu phục hồi?
- [ ] Lỗi policy, kho tệp hoặc hệ thống khóa có làm ranh giới bị mở ngoài ý muốn?
- [ ] Đã thử truy cập chéo tenant, vượt quyền worker, IAM/DB/network và tác dụng phụ?
- [ ] Đã xác minh cấu hình hiệu lực sau triển khai, không chỉ sơ đồ/IaC?
- [ ] Có kế hoạch cô lập sự cố, xoay vòng secret, thu hồi quyền và khôi phục từng khoang?
- [ ] Đánh đổi về hiệu năng, chi phí và rủi ro còn lại được ghi trong quyết định kiến trúc?

## 20. Điểm cần ghi nhớ

**Compartmentalization** là cách chia hệ thống thành các miền có **ranh giới tin cậy và kiểm soát rõ ràng** nhằm giới hạn việc một lỗi, một thành phần bị xâm nhập hoặc một sự cố tài nguyên lan sang nơi khác. Cô lập không chỉ là chia server, container, namespace hay subnet; cần phối hợp **danh tính riêng, đặc quyền tối thiểu, kiểm soát dữ liệu, quyền mạng, khả năng thực thi và giới hạn tài nguyên**. Mỗi lần qua ranh giới phải được xác minh theo hành động và phạm vi, kể cả trong job bất đồng bộ và trạng thái lỗi. Muốn biết khoang có thật sự bảo vệ hệ thống hay không, hãy kiểm thử với giả định **một khoang đã bị chiếm** và chứng minh nó không thể tự do đọc, sửa hoặc điều khiển những tài sản bên ngoài nhiệm vụ.
