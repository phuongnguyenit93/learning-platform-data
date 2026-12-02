# Xác định nhóm người dùng và các công việc họ cần hoàn thành

## 1. Vì sao phải bắt đầu từ người dùng của Internal Developer Platform?

**Internal Developer Platform (IDP)** là một sản phẩm phục vụ người dùng trong tổ chức kỹ thuật. Nó có thể cung cấp service catalog, mẫu khởi tạo dịch vụ, API tự phục vụ, quy trình triển khai, môi trường chạy và chính sách bảo vệ. Tuy nhiên, danh sách tính năng không trả lời được câu hỏi quan trọng nhất: **ai cần nền tảng, trong hoàn cảnh nào và họ đang cố hoàn thành công việc gì?**

Ví dụ, một đội platform triển khai thành công cổng dành cho nhà phát triển và bổ sung nút “Tạo Kubernetes namespace”. Nếu công việc thực tế của lập trình viên là “tạo một dịch vụ có thể nhận request, được giám sát và triển khai an toàn”, nút đó chỉ giải quyết một bước kỹ thuật. Lập trình viên vẫn phải tìm template, cấu hình pipeline, xin quyền, đăng ký DNS và hỏi một người khác cách bật cảnh báo. Tính năng tồn tại nhưng *công việc đầu cuối* chưa hoàn thành.

Đối với IDP, tư duy sản phẩm dẫn đến ba câu hỏi liên kết với nhau:

1. **Người dùng là ai?** Nhóm nào trực tiếp thao tác với nền tảng, nhóm nào chịu trách nhiệm vận hành hoặc phê duyệt, và nhóm nào chịu ảnh hưởng từ kết quả?
2. **Họ cần làm xong việc gì?** Sự kiện nào kích hoạt công việc, kết quả mong đợi là gì, những rào cản hiện tại ở đâu?
3. **Làm thế nào biết họ đã thành công?** Người dùng hoàn thành tác vụ với mức tự chủ, thời gian, độ tin cậy và mức an toàn nào?

Sau bài này, người học có thể lập bản đồ nhóm người dùng IDP, viết phát biểu *Jobs-to-be-Done* (JTBD), khảo sát hành trình hiện tại, ưu tiên nhu cầu và nối chúng với các năng lực nền tảng có tiêu chí nghiệm thu đo được.

## 2. Phân biệt người dùng, khách hàng nội bộ và bên liên quan

Một người dùng IDP không nhất thiết chỉ là lập trình viên viết mã ứng dụng. Mỗi nhóm tương tác với những phần khác nhau của vòng đời dịch vụ và có định nghĩa “thành công” khác nhau.

| Nhóm | Mục tiêu điển hình | Công việc cần hoàn thành | Trở ngại thường gặp |
| --- | --- | --- | --- |
| **Lập trình viên sở hữu dịch vụ** | Đưa thay đổi có giá trị đến môi trường chạy | Tạo dịch vụ, chạy thử, cấp phụ thuộc, triển khai, xem log và xử lý lỗi | Phải ghép nhiều hệ thống, phụ thuộc ticket và kiến thức truyền miệng |
| **Thành viên mới trong đội** | Đóng góp được thay đổi đầu tiên | Tìm đúng repository, tài liệu, môi trường, quyền và lộ trình triển khai | Không biết bắt đầu ở đâu, tài liệu lệch với thực tế |
| **Tech lead / chủ sở hữu hệ thống** | Giữ dịch vụ nhất quán, dễ bảo trì | Chọn cấu trúc chuẩn, xác định owner, kiểm soát thay đổi và nâng cấp | Khó phát hiện cấu hình lệch chuẩn giữa nhiều dịch vụ |
| **SRE / người trực vận hành** | Phát hiện và phục hồi sự cố nhanh | Tìm owner, dashboard, runbook, thay đổi gần nhất và thao tác khắc phục | Thiếu metadata, cảnh báo và đường dẫn điều tra liên thông |
| **Platform engineer** | Cung cấp năng lực hạ tầng có thể dùng lại | Xây và duy trì template, API, pipeline, policy, theo dõi lỗi self-service | Yêu cầu đặc thù lặp lại, hỗ trợ thủ công nhiều, khó biết ai dùng gì |
| **Security / compliance** | Giảm rủi ro một cách nhất quán | Định nghĩa kiểm soát, xem bằng chứng, xử lý ngoại lệ và truy vết | Kiểm tra muộn, cấu hình phân tán, không nhìn thấy vòng đời ngoại lệ |
| **Engineering manager / lãnh đạo kỹ thuật** | Nâng hiệu quả giao hàng và tối ưu chi phí | Nhìn thấy điểm nghẽn, mức sử dụng nền tảng và kết quả cải thiện | Có số lượng công cụ nhưng thiếu chỉ số về kết quả người dùng |

Đây là các **nhóm giả định để bắt đầu khám phá**, không phải danh sách cố định cho mọi tổ chức. Một công ty có thể cần thêm data engineer, ML engineer, QA, mobile engineer hoặc đối tác triển khai tùy loại sản phẩm và tổ chức vận hành.

### 2.1. Ba vai trò cần tách bạch

- **Người sử dụng trực tiếp (direct user):** thực hiện hành động trên portal, CLI, API, pipeline hoặc catalog. Ví dụ: lập trình viên tự tạo dịch vụ.
- **Người phối hợp hoặc kiểm soát (contributor / gatekeeper):** cung cấp năng lực, duyệt ngoại lệ hoặc áp dụng chính sách. Ví dụ: SRE xác định tiêu chuẩn quan sát; security xác định giới hạn của quyền truy cập.
- **Người nhận giá trị hoặc quyết định đầu tư (beneficiary / sponsor):** quan tâm đến hiệu quả chung, chi phí và rủi ro. Ví dụ: quản lý kỹ thuật quyết định đầu tư cho golden path.

Một người có thể giữ nhiều vai trò. Platform engineer vừa là người xây sản phẩm vừa là người dùng API cấp tài nguyên của chính nền tảng. Khi phỏng vấn, phải xác định **người đó đang phát biểu từ vai trò nào**.

### 2.2. Phân nhóm theo bối cảnh công việc, không chỉ theo chức danh

Chức danh “backend developer” không đủ để giải thích nhu cầu. Hai lập trình viên cùng chức danh có thể trải nghiệm rất khác nhau nếu một người vừa gia nhập đội, còn người kia đang trực vận hành một dịch vụ có dữ liệu nhạy cảm. Những trục phân nhóm hữu ích là:

| Trục phân nhóm | Câu hỏi khám phá | Ảnh hưởng lên trải nghiệm nền tảng |
| --- | --- | --- |
| Mức độ quen thuộc | Người dùng mới thực hiện tác vụ này lần đầu hay làm hằng ngày? | Hướng dẫn theo bước hay CLI/API tốc độ cao; thông báo lỗi có tính giải thích |
| Giai đoạn vòng đời | Đang khởi tạo, phát triển, vận hành, di chuyển hay ngừng dịch vụ? | Điểm vào, công cụ và dữ liệu cần truy cập khác nhau |
| Loại workload | HTTP API, tác vụ nền, event consumer, batch hay dữ liệu/ML? | Template, hợp đồng vận hành, yêu cầu scaling khác nhau |
| Mức độ rủi ro | Dịch vụ thử nghiệm hay hệ thống có yêu cầu tuân thủ nghiêm ngặt? | Mặc định an toàn, policy, phê duyệt và audit khác nhau |
| Mức tự chủ của đội | Đội tự quản hạ tầng hay phải nhờ đội nền tảng hỗ trợ? | Độ sâu self-service, ranh giới trách nhiệm và đường dẫn hỗ trợ |
| Tần suất tác vụ | Làm mỗi ngày hay vài lần mỗi năm? | Nên tối ưu thao tác nhanh hay khả năng khám phá và tránh sai sót |

Khi phân nhóm, chỉ giữ những trục **làm thay đổi nhu cầu hoặc quyết định thiết kế**. Nếu hai nhóm có cùng điều kiện, cùng rào cản và cùng tiêu chí thành công, có thể gom lại để tránh tạo quá nhiều persona mà không giúp ích cho việc ưu tiên.

## 3. Tìm “công việc cần hoàn thành” bằng Jobs-to-be-Done

**Jobs-to-be-Done (JTBD)** mô tả tiến bộ mà người dùng muốn đạt được trong một hoàn cảnh cụ thể. Nó giúp đội platform hiểu mục tiêu nằm sau yêu cầu tính năng.

Phân biệt ba mức:

| Mức | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Yêu cầu giải pháp | “Tôi cần nút tạo database trong portal.” | Một cách người dùng hình dung giải pháp |
| Tác vụ kỹ thuật | “Cấp một PostgreSQL instance và thông tin kết nối.” | Một bước cần thực hiện |
| Công việc đầu cuối | “Khi bắt đầu tính năng có lưu trạng thái, tôi muốn có nơi lưu dữ liệu an toàn, được kết nối và giám sát, để có thể thử nghiệm rồi triển khai mà không phải chờ cấp phát thủ công.” | Kết quả mà người dùng thực sự muốn đạt |

Một phát biểu JTBD rõ ràng có cấu trúc:

> **Khi** [tình huống/kích hoạt], **tôi muốn** [tiến bộ cần đạt], **để** [kết quả có giá trị].

Ví dụ phù hợp với IDP:

- **Khởi tạo dịch vụ:** “Khi đội bắt đầu một API mới, tôi muốn có một dịch vụ theo chuẩn tổ chức, chạy được ở môi trường thử nghiệm, để có thể tập trung viết chức năng nghiệp vụ ngay.”
- **Cấp tài nguyên:** “Khi service cần hàng đợi sự kiện, tôi muốn yêu cầu tài nguyên với giới hạn, quyền và cấu hình kết nối phù hợp, để thử nghiệm tích hợp mà không phải chuyển qua nhiều lượt ticket.”
- **Triển khai:** “Khi thay đổi đã qua kiểm tra, tôi muốn triển khai và theo dõi kết quả bằng một quy trình có thể truy vết, để phát hành an toàn và có đường quay lui rõ ràng.”
- **Xử lý sự cố:** “Khi nhận cảnh báo vào ca trực, tôi muốn nhanh chóng thấy owner, các thay đổi gần đây và tín hiệu vận hành, để khoanh vùng nguyên nhân và phục hồi dịch vụ.”
- **Kiểm toán:** “Khi cần chứng minh một workload tuân thủ chính sách, tôi muốn truy xuất cấu hình và lịch sử thay đổi có nguồn gốc rõ ràng, để kiểm tra mà không phải thu thập bằng tay từ nhiều hệ thống.”

### 3.1. Ba chiều của một công việc

Khi tìm hiểu sâu hơn, hãy xét cả:

1. **Chức năng:** người dùng cần làm xong điều gì, với đầu vào và đầu ra nào?
2. **Cảm xúc:** người dùng cần bớt bất an, ít bị gián đoạn hoặc tự tin hơn ở bước nào?
3. **Quan hệ xã hội/cộng tác:** ai phải biết, phối hợp, tin tưởng hoặc chấp nhận kết quả?

Chẳng hạn “triển khai an toàn” bao gồm chạy pipeline thành công (chức năng), tin rằng có thể quay lui (cảm xúc), và có bằng chứng cho người trực vận hành lẫn người phê duyệt (cộng tác).

**Lưu ý:** JTBD không đồng nghĩa với một user story giao diện. User story như “Là developer, tôi muốn xem nút Deploy” có thể hữu ích trong triển khai tính năng, nhưng nếu chỉ dừng ở đó, đội platform dễ tối ưu một màn hình trong khi kết quả “đưa thay đổi vào môi trường mục tiêu an toàn” vẫn chưa đạt.

### 3.2. Công việc chính, bước hỗ trợ và ranh giới trách nhiệm

Một công việc lớn thường có nhiều bước: khám phá cách làm, chuẩn bị quyền, cấu hình, thực hiện, kiểm tra kết quả, theo dõi, xử lý ngoại lệ. Ví dụ, “tạo và đưa dịch vụ mới lên môi trường thử nghiệm” có thể tách thành:

```mermaid
flowchart TD
    A[Chọn loại dịch vụ và chuẩn phù hợp] --> B[Khởi tạo mã nguồn và owner]
    B --> C[Cấp môi trường, secrets và phụ thuộc]
    C --> D[Kiểm tra build, test và policy]
    D --> E[Triển khai]
    E --> F[Kiểm tra endpoint, log và cảnh báo]
    F --> G{Đạt tiêu chí sẵn sàng?}
    G -->|Có| H[Bàn giao cho đội sở hữu]
    G -->|Chưa| I[Chẩn đoán, sửa hoặc quay lui]
    I --> D
```

IDP có thể tự động hóa một số bước, chuẩn hóa một số bước và cung cấp đường dẫn hướng dẫn cho phần còn lại. Mục tiêu là **trải nghiệm công việc liền mạch**, không nhất thiết phải giấu mọi hệ thống phía sau một giao diện.

## 4. Khám phá nhu cầu thực tế thay vì đoán từ góc nhìn đội platform

Một chương trình discovery tốt kết hợp **bằng chứng định tính** (động cơ, rào cản, ngữ cảnh) và **bằng chứng định lượng** (tần suất, thời gian, lỗi, điểm bỏ dở). Các cuộc trao đổi “bạn muốn tính năng gì?” đơn lẻ dễ dẫn đến danh sách yêu cầu rời rạc.

### 4.1. Chuẩn bị một giả thuyết rõ ràng

Ví dụ: “Các đội tạo dịch vụ mới bị chậm chủ yếu vì phải trao đổi với nhiều nhóm để có môi trường và quyền truy cập.”

Từ giả thuyết này, lập kế hoạch chọn người tham gia đủ đa dạng: người vừa tạo dịch vụ, người thường xuyên làm, người mới, người từng thất bại, người phụ trách duyệt/cấp tài nguyên và người đang trực vận hành. Số buổi phỏng vấn phụ thuộc vào độ đa dạng và dữ liệu thu được; không có một con số cố định bảo đảm đại diện.

### 4.2. Quan sát một công việc đã diễn ra gần đây

Hỏi theo **sự kiện thực**, không chỉ theo cảm nhận:

1. Lần gần nhất bạn tạo hoặc triển khai một dịch vụ là khi nào? Vì sao công việc phát sinh?
2. Bạn bắt đầu ở đâu? Mở những trang, công cụ hoặc tài liệu nào?
3. Bước nào bạn phải dừng để hỏi người khác, xin quyền hoặc chờ ticket?
4. Có bước nào bạn bỏ qua, làm bằng tay hoặc dùng một script riêng không? Vì sao?
5. Khi nào bạn coi công việc là hoàn tất? Bạn kiểm chứng điều đó bằng cách nào?
6. Có lỗi hoặc ngoại lệ nào khiến bạn phải đổi lộ trình? Ai giúp xử lý?
7. Nếu lần sau làm lại, điều gì phải dễ hơn, nhanh hơn hoặc đáng tin hơn?

Người phỏng vấn nên yêu cầu đi qua pull request, ticket, pipeline log, tài liệu hoặc màn hình thao tác **khi được phép**, đồng thời loại bỏ dữ liệu nhạy cảm. Không yêu cầu người tham gia cung cấp secrets, token hoặc dữ liệu sản xuất. Tài liệu hóa sự kiện và số lần chuyển giao giữa các đội thay vì chỉ ghi các nhận định như “pipeline khó dùng”.

### 4.3. Tam giác hóa bằng nhiều nguồn bằng chứng

| Nguồn | Cho biết điều gì | Giới hạn cần lưu ý |
| --- | --- | --- |
| Phỏng vấn theo sự kiện | Mục tiêu, lý do chọn cách làm, trở ngại ít thấy | Có thể nhớ sai thời gian và thứ tự |
| Quan sát thao tác / shadowing | Bước thực, nơi chuyển ngữ cảnh, workaround | Hành vi có thể thay đổi khi được quan sát |
| Ticket và kênh hỗ trợ | Loại yêu cầu lặp lại, thời gian chờ, điểm escalation | Không thấy những người tự bỏ cuộc hoặc tự giải quyết |
| Telemetry portal/API/pipeline | Phễu thao tác, tỷ lệ thành công, thời lượng, lỗi phổ biến | Không tự nói lên động cơ hay mức hài lòng |
| Repository, catalog và inventory | Quy mô dịch vụ, độ phủ owner/template/policy | Metadata thiếu hoặc cũ có thể gây lệch kết luận |
| Khảo sát ngắn sau tác vụ | Mức dễ dùng và trở ngại ngay khi trải nghiệm còn mới | Dễ thiên lệch về người phản hồi |

Chẳng hạn dữ liệu cho thấy một template được dùng rất ít. Cần phỏng vấn để xác định do template không đáp ứng workload, khó tìm thấy, thiếu quyền hay người dùng chưa có nhu cầu. **Ít lượt nhấp không tự động đồng nghĩa với ít giá trị.**

### 4.4. Ghi nhận các giả định và độ tin cậy

Mỗi phát hiện nên có: nhóm người dùng, tình huống, phát biểu nhu cầu, bằng chứng (ví dụ buổi phỏng vấn hoặc nhóm ticket), tần suất quan sát, mức ảnh hưởng và điều chưa biết. Phân biệt:

- **Quan sát:** “Trong các lần được theo dõi, người tham gia mở ba hệ thống để xác định quyền của database.”
- **Diễn giải:** “Người dùng thiếu một đường dẫn rõ ràng để yêu cầu và theo dõi quyền.”
- **Giả thuyết giải pháp:** “API self-service kèm thông báo tiến trình có thể giảm số lần chuyển ngữ cảnh.”

Việc tách ba lớp này giúp tránh biến lựa chọn kỹ thuật thành “nhu cầu đã được xác nhận”.

## 5. Lập bản đồ hành trình người dùng và điểm nghẽn

Hành trình người dùng (*user journey*) mô tả chuỗi bước thực tế để hoàn thành một JTBD, kể cả công cụ ngoài IDP, hành động thủ công và người hỗ trợ. Không nên chỉ vẽ màn hình của portal: người dùng quan tâm kết quả của cả hành trình.

Ví dụ với JTBD “tạo và triển khai API mới vào môi trường thử nghiệm”:

| Giai đoạn | Hành động của người dùng | Điểm nghẽn có thể gặp | Kết quả mong đợi từ IDP |
| --- | --- | --- | --- |
| Khám phá | Tìm mẫu phù hợp, yêu cầu vận hành và owner | Không biết chuẩn nào còn được hỗ trợ | Service catalog và hướng dẫn theo loại workload |
| Khởi tạo | Tạo repository, mã nền, CI | Copy cấu hình từ dịch vụ cũ, thiếu metadata | Template có phiên bản, đăng ký owner và cấu hình mặc định |
| Cấp phụ thuộc | Xin namespace, database, secrets, quyền | Ticket qua nhiều đội, không biết tiến độ | Self-service API có kiểm soát và trạng thái yêu cầu rõ ràng |
| Kiểm tra | Chạy build/test/security checks | Phản hồi muộn, thông báo lỗi khó hiểu | Kiểm tra nhất quán, lỗi hướng tới hành động sửa |
| Triển khai | Đẩy bản build lên môi trường | Các pipeline khác nhau, khó xác định bước fail | Golden path triển khai có truy vết và khả năng quay lui |
| Xác nhận | Kiểm tra endpoint, metrics, log, alert | Không có dashboard hoặc chưa cấu hình cảnh báo | Liên kết sẵn tới tín hiệu vận hành và tiêu chí sẵn sàng |

Ở mỗi bước, ghi ít nhất sáu thuộc tính: **người thực hiện, đầu vào, hành động, hệ thống hoặc người phụ thuộc, thời gian/chướng ngại, bằng chứng hoàn tất**. Ghi rõ điểm chuyển quyền sở hữu: hệ thống nào chịu trách nhiệm khi yêu cầu cấp tài nguyên bị từ chối hoặc pipeline chạy lỗi?

### 5.1. Đừng bỏ quên hành trình sau khi triển khai

Nhiều IDP được thiết kế tốt ở bước khởi tạo nhưng kém giá trị trong vận hành hằng ngày. Cần khảo sát thêm các hành trình:

- **Thay đổi cấu hình:** cập nhật cấu hình an toàn, biết ảnh hưởng và khôi phục nếu lỗi.
- **Sự cố:** từ cảnh báo đến owner, runbook, dashboard, lịch sử triển khai và phương án khắc phục.
- **Nâng cấp:** chuyển phiên bản runtime/template/policy và phát hiện tương thích.
- **Bàn giao:** thay đổi người sở hữu khi đội hoặc dịch vụ đổi trách nhiệm.
- **Ngừng dịch vụ:** vô hiệu hóa deploy, thu hồi quyền/tài nguyên, cập nhật catalog và lưu chứng cứ phù hợp.

Kết quả khám phá không nhất thiết dẫn đến một portal mới. Có trường hợp CLI hiện có làm việc hiệu quả, vấn đề thực là quyền truy cập, thiếu hướng dẫn hoặc cơ chế theo dõi trạng thái.

## 6. Từ nhóm người dùng đến các JTBD có thể hành động

Một bản đồ nhu cầu hữu ích nối **nhóm + tình huống + kết quả + bằng chứng + khả năng của nền tảng**. Ví dụ minh họa:

| Nhóm và tình huống | JTBD cần ưu tiên khảo sát | Dấu hiệu thành công | Năng lực IDP có thể hỗ trợ |
| --- | --- | --- | --- |
| Developer bắt đầu API mới | Có dịch vụ đạt chuẩn chạy được ở môi trường thử nghiệm | Hoàn tất quy trình; cấu hình owner, kiểm tra và dashboard đầy đủ | Software template, service catalog, pipeline chuẩn |
| Developer thêm phụ thuộc dữ liệu | Có tài nguyên và kết nối an toàn đúng nhu cầu | Thời gian từ yêu cầu đến sử dụng; ít yêu cầu hỗ trợ | Resource API, policy, secret integration, quota |
| Tech lead quản lý nhiều service | Biết service nào đang lệch chuẩn và cần nâng cấp | Tỷ lệ service có owner và metadata chính xác; khả năng tìm và xử lý lệch chuẩn | Catalog, scorecard, bản cập nhật template |
| SRE xử lý cảnh báo | Xác định phạm vi lỗi và người chịu trách nhiệm nhanh | Thời gian điều tra; số lần thiếu owner/runbook | Catalog liên kết telemetry, changelog, runbook |
| Security đánh giá tuân thủ | Có bằng chứng chính sách và lịch sử ngoại lệ đáng tin | Tỷ lệ cấu hình được kiểm tra, độ đầy đủ của audit trail | Policy as code, quyền theo vai trò, báo cáo ngoại lệ |

**Phân biệt năng lực và công cụ:** “cấp database có kiểm soát” là một năng lực; nó có thể được hiện thực qua portal, CLI, API hoặc kết hợp. Chọn giao diện dựa trên bối cảnh sử dụng: người mới cần khám phá và hướng dẫn, người làm hàng loạt cần khả năng tự động hóa.

### 6.1. Ví dụ một hồ sơ JTBD hoàn chỉnh

Đội platform có thể lưu một hồ sơ nhu cầu dưới dạng văn bản có cấu trúc. Mẫu sau là **tài liệu discovery minh họa**, không phải schema bắt buộc của một sản phẩm IDP:

```yaml
job_id: provision-managed-database
user_segment: "Developer sở hữu dịch vụ cần lưu trữ dữ liệu"
trigger: "Service mới cần cơ sở dữ liệu ở môi trường thử nghiệm"
desired_outcome: >
  Có database hoạt động, giới hạn tài nguyên phù hợp,
  kết nối an toàn và biết cách theo dõi trạng thái.
current_workaround:
  - "Tạo ticket yêu cầu cấp database"
  - "Nhắn riêng để hỏi tiến độ và thông tin kết nối"
success_criteria:
  - "Người dùng biết yêu cầu đang ở bước nào"
  - "Tài nguyên và quyền kết nối được xác nhận hoạt động"
  - "Có owner, giới hạn sử dụng và hướng dẫn xử lý sự cố"
guardrails:
  - "Kiểm tra quyền theo danh tính workload"
  - "Áp dụng quota và chính sách bảo mật mặc định"
  - "Lưu dấu vết cấp phát, thay đổi và thu hồi"
evidence_to_collect:
  - "Thời gian hoàn thành của tác vụ hiện tại"
  - "Tần suất yêu cầu bị trả lại hoặc phải hỗ trợ thủ công"
unknowns:
  - "Tỷ lệ trường hợp cần cấu hình đặc thù"
```

Khi phân tích trường `unknowns`, có thể phát hiện hai nhu cầu khác nhau: phần lớn muốn cấu hình tiêu chuẩn tức thời; số ít cần cấu hình đặc biệt và phê duyệt. Hai nhu cầu nên có **lộ trình chuẩn** và **lộ trình ngoại lệ rõ ràng**, thay vì buộc tất cả phải chờ như trường hợp phức tạp nhất.

## 7. Chọn nhóm ưu tiên và xác định lộ trình chuẩn (*golden path*)

IDP hiếm khi giải quyết mọi nhu cầu ngay từ đầu. Cần ưu tiên những công việc vừa phổ biến, vừa gây đau đớn và có thể cải thiện bằng năng lực dùng lại. Không nên coi “nhóm nào yêu cầu lớn tiếng nhất” là nhóm có giá trị cao nhất.

### 7.1. Một phương pháp ưu tiên thực tế

Đánh giá mỗi JTBD theo các tiêu chí sau:

| Tiêu chí | Câu hỏi kiểm tra |
| --- | --- |
| **Tần suất / độ phủ** | Bao nhiêu đội gặp công việc này, bao lâu một lần? |
| **Mức cản trở** | Nó gây chờ đợi, lỗi, chuyển ngữ cảnh, chi phí hay rủi ro đến mức nào? |
| **Giá trị khi giải quyết** | Nó có giúp đội đưa thay đổi ra môi trường, giảm sự cố hoặc thực hiện nghĩa vụ quan trọng không? |
| **Khả năng chuẩn hóa** | Có thể tạo đường đi an toàn dùng lại cho nhiều đội hay mỗi trường hợp đều rất đặc thù? |
| **Khả năng thực hiện** | Phụ thuộc nào, chi phí vận hành và kỹ năng nào cần có? |

Có thể dùng thang định tính thấp/vừa/cao hoặc chấm điểm từ 1–5 rồi thảo luận; điểm số chỉ giúp minh bạch quyết định. **Yêu cầu an toàn, bảo mật hoặc pháp lý bắt buộc** phải được xem là ràng buộc, không bị bỏ qua chỉ vì có tần suất thấp.

Ví dụ minh họa, chưa dựa trên số liệu của tổ chức:

| JTBD | Độ phủ | Độ đau | Khả năng chuẩn hóa | Lựa chọn khám phá tiếp |
| --- | --- | --- | --- | --- |
| Tạo HTTP API mới | Cao | Cao | Cao | Thử nghiệm golden path đầu tiên |
| Cấp môi trường thử nghiệm | Cao | Cao | Vừa–cao | Khảo sát ranh giới tự động hóa và quyền |
| Cấu hình workload GPU đặc biệt | Thấp | Cao | Thấp | Thiết kế lối yêu cầu ngoại lệ rõ ràng |
| Tìm owner khi có sự cố | Vừa–cao | Cao | Cao | Cải thiện metadata catalog và liên kết quan sát |

### 7.2. Golden path phải giải quyết một công việc hoàn chỉnh

**Golden path** là lộ trình được hỗ trợ, thuận tiện và có các mặc định an toàn để làm xong một lớp công việc thường gặp. Ví dụ với HTTP API: chọn template → đăng ký owner → tạo repository → chạy kiểm tra → cấp môi trường thử nghiệm → triển khai → xem dashboard. Một golden path tốt cần:

- **Điểm vào rõ ràng:** biết khi nào đường đi phù hợp và phạm vi nó hỗ trợ.
- **Mặc định hợp lý:** CI, logging, metrics, quyền tối thiểu và metadata owner được cấu hình sẵn khi phù hợp.
- **Phản hồi dễ hành động:** báo bước lỗi, nguyên nhân có thể và nơi nhận hỗ trợ.
- **Có đường mở rộng:** người dùng có thể cấu hình hợp lệ hoặc gửi ngoại lệ có minh bạch về trạng thái.
- **Có người chịu trách nhiệm:** platform team sở hữu hợp đồng của golden path; service team sở hữu mã và vận hành dịch vụ theo thỏa thuận.

Không nên biến golden path thành điều kiện cứng cho mọi workload. Nếu nó không đáp ứng nhu cầu đã xác nhận, hãy ghi nhận trường hợp đó để cải tiến hoặc cung cấp đường thay thế có kiểm soát. Một lộ trình “chuẩn” gây nhiều thao tác thủ công sẽ khiến đội phát triển tìm lối đi ngoài hệ thống.

## 8. Biến JTBD thành yêu cầu sản phẩm có thể kiểm chứng

Sau khi chọn nhu cầu, cần chuyển từ câu nói “cần self-service” sang **hợp đồng trải nghiệm**: ai được yêu cầu, với đầu vào nào, chính sách kiểm tra gì, kết quả nhận được là gì, và lỗi được xử lý ra sao.

Ví dụ với công việc “cấp database thử nghiệm”, bản mô tả năng lực có thể gồm:

| Thành phần | Câu trả lời cần có |
| --- | --- |
| Điều kiện bắt đầu | Người dùng sở hữu một service được đăng ký và có quyền tạo tài nguyên trong môi trường tương ứng |
| Đầu vào | Service, môi trường, loại database, mức tài nguyên cho phép, thời hạn hoặc chính sách lưu giữ |
| Xử lý tự động | Kiểm tra quyền, quota, policy; cấp phát; ghi owner và kết quả; cung cấp cách tham chiếu secret an toàn |
| Đầu ra | Mã yêu cầu, trạng thái, tài nguyên đã tạo, cách kiểm thử kết nối, liên kết giám sát và tài liệu hỗ trợ |
| Khi thất bại | Thông báo lỗi có ngữ cảnh; có thể thử lại an toàn; không để tài nguyên mồ côi mà không thể truy vết |
| Ngoại lệ | Quy trình yêu cầu có lý do, owner phê duyệt và trạng thái quyết định |
| Trách nhiệm | Platform team chịu trách nhiệm khả năng cấp phát; service team chịu trách nhiệm cách sử dụng theo chính sách |

Một API bất đồng bộ có thể trả về `request_id` để người dùng theo dõi tiến trình; portal, CLI và automation đều có thể dùng cùng hợp đồng. Không cần buộc mọi thao tác vào giao diện đồ họa.

### 8.1. Viết tiêu chí nghiệm thu theo kết quả

Tránh tiêu chí như “có form tạo database” hoặc “có tài liệu hướng dẫn” khi chúng chưa chứng minh JTBD đã được giải quyết. Thay vào đó, kiểm tra:

- Người thuộc nhóm mục tiêu có tự hoàn thành nhiệm vụ trong điều kiện quyền và dữ liệu thử nghiệm thực tế không?
- Có biết khi nào yêu cầu hoàn tất, không thành công, hay phải xin phê duyệt không?
- Kết quả có đầy đủ metadata owner, policy và đường truy cập quan sát cần thiết không?
- Tình huống lỗi, cấp trùng, tạo lại và thu hồi có hành vi rõ ràng không?
- Người dùng có thể nhận hỗ trợ theo ngữ cảnh, không phải tự đoán nhóm chịu trách nhiệm không?

Những câu hỏi này kết nối trải nghiệm người dùng với độ tin cậy vận hành. Tự phục vụ chỉ có giá trị bền vững khi giảm cả thời gian của developer lẫn gánh nặng hỗ trợ và rủi ro cho đội platform.

## 9. Đo kết quả theo công việc và theo nhóm người dùng

Đo số lượng service catalog entry, số click portal hay số template tạo ra sẽ cho biết *hoạt động* của nền tảng, nhưng chưa đủ để xác nhận giá trị. Nên kết hợp chỉ số tác vụ, trải nghiệm, sử dụng và an toàn.

| Câu hỏi | Chỉ số tham khảo | Cách diễn giải |
| --- | --- | --- |
| Người dùng làm xong việc không? | **Task completion rate** = số tác vụ hoàn tất / số tác vụ bắt đầu hợp lệ | Cần định nghĩa rõ “bắt đầu”, “hoàn tất” và loại trừ yêu cầu thử nghiệm không hợp lệ |
| Họ mất bao lâu? | **Time to first successful deploy** từ lúc bắt đầu khởi tạo đến deploy thành công có kiểm chứng | Theo dõi phân vị (ví dụ P50, P90) và phân nhóm theo loại workload |
| Họ bị chặn ở đâu? | Thời gian chờ phê duyệt/cấp tài nguyên; tỷ lệ task cần hỗ trợ thủ công | Phân biệt thời gian hệ thống xử lý và thời gian chờ con người |
| Người dùng có áp dụng lộ trình? | Tỷ lệ dịch vụ mới đi qua golden path đủ điều kiện | Xét cùng độ phủ của đường đi; không ép các ngoại lệ hợp lệ vào mẫu số |
| Họ có tin tưởng đường đi? | Đánh giá độ dễ dùng sau tác vụ, lý do bỏ dở, phỏng vấn theo mẫu | Kết hợp câu trả lời với hành vi, tránh diễn giải một điểm số đơn lẻ |
| Có tăng rủi ro vận hành không? | Tỷ lệ provisioning lỗi, cấu hình policy vi phạm, yêu cầu ngoại lệ tồn đọng | Đo cùng chỉ số tốc độ để phát hiện đánh đổi không mong muốn |
| Platform có giảm tải không? | Ticket lặp lại trên mỗi tác vụ, giờ hỗ trợ, lỗi do thao tác thủ công | Tránh che khuất gánh nặng đã chuyển từ platform sang team khác |

Ví dụ: nếu thời gian khởi tạo giảm nhưng tỷ lệ service thiếu owner hoặc thiếu cảnh báo tăng, cải thiện đó chưa bền vững. Ngược lại, tốc độ không tăng nhưng số lượt hỏi hỗ trợ giảm mạnh cũng có thể là tiến bộ đáng kể.

### 9.1. Thiết kế phép đo đáng tin

Để so sánh trước/sau, hãy mô tả rõ **điểm bắt đầu**, **điểm kết thúc**, **nhóm đủ điều kiện** và **nguồn dữ liệu**. Ghi baseline trước khi phát hành thay đổi nếu có thể, đồng thời lưu bối cảnh như số lượng dịch vụ, loại workload, độ khó và các thay đổi tổ chức xảy ra cùng thời điểm.

Theo dõi cả tỷ lệ thành công và trường hợp bỏ dở. Một pipeline chỉ đo người triển khai thành công có thể bỏ sót người chưa cấp được quyền để bắt đầu. Phân nhóm metrics theo người mới/người có kinh nghiệm, template và mức rủi ro giúp tránh việc số trung bình đẹp lên trong khi một nhóm bị bỏ lại phía sau.

Các chỉ số delivery như tần suất triển khai và lead time thay đổi cũng có thể cung cấp bối cảnh, nhưng chịu ảnh hưởng của kiến trúc, cách làm việc và yêu cầu nghiệp vụ. Không nên quy toàn bộ biến động của chúng cho IDP.

## 10. Ví dụ xuyên suốt: từ phát hiện nhu cầu đến phiên bản đầu tiên

Giả sử một tổ chức có nhiều đội ứng dụng, đang khảo sát việc tạo HTTP API mới. Đây là **tình huống giả định để thực hành**, không đại diện cho hệ thống cụ thể.

**Bước 1 — Quan sát.** Các developer mô tả việc copy một repository cũ, hỏi tài liệu CI/CD, gửi ticket cấp môi trường và tự kết nối dashboard. Những đội đã có script riêng làm nhanh hơn nhưng kết quả thiếu đồng nhất. Nhu cầu thật chưa được diễn đạt bằng một tính năng.

**Bước 2 — Xác định nhóm và JTBD.** Người dùng chính là developer tạo và sở hữu API; tech lead quan tâm chuẩn kiến trúc; SRE cần tín hiệu vận hành; security đặt các điều kiện bảo vệ. JTBD trọng tâm:

> Khi đội bắt đầu một HTTP API mới, tôi muốn có service có thể chạy và quan sát được trên môi trường thử nghiệm theo chuẩn của tổ chức, để bắt đầu phát triển nghiệp vụ mà không phải tự lắp ghép các bước nền tảng.

**Bước 3 — Đặt ranh giới MVP.** Golden path đầu tiên chỉ hỗ trợ một loại HTTP API, một môi trường thử nghiệm và một bộ phụ thuộc phổ biến. Các workload khác được hướng dẫn theo đường đang được hỗ trợ hoặc quy trình ngoại lệ. Phạm vi này cho phép kiểm tra giá trị đầu cuối trước khi mở rộng số lượng template.

**Bước 4 — Xác định đầu ra.** Một người dùng đủ quyền có thể tạo repository từ template, thấy service trong catalog với owner, chạy kiểm tra bắt buộc, deploy thành công và mở dashboard/log qua liên kết sẵn có. Nếu thất bại, hệ thống chỉ ra bước cần sửa hoặc đầu mối hỗ trợ.

**Bước 5 — Thử nghiệm có quan sát.** Mời đại diện người mới và người có kinh nghiệm thực hiện tác vụ thật trong môi trường thử nghiệm; ghi thời gian, số lần cần trợ giúp, lỗi, đoạn họ quay về script cũ, mức độ tin tưởng và mức đầy đủ của policy. So sánh với baseline có cùng định nghĩa tác vụ. Chỉ mở rộng khi thấy công việc đầu cuối thuận tiện và an toàn hơn.

Điểm mấu chốt: một template tạo repository trong vài giây chưa tự chứng minh thành công; toàn bộ hành trình đến **dịch vụ chạy được, có owner và quan sát được** mới là kết quả của JTBD.

## 11. Những sai lầm thường gặp khi xác định nhu cầu

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Gộp mọi người thành một persona “developer” | Trải nghiệm người mới, người trực vận hành và người tự động hóa bị trộn | Phân theo tình huống, tần suất, trách nhiệm và mức rủi ro |
| Hỏi “bạn muốn tính năng nào?” rồi lập backlog | Dễ ưu tiên các giải pháp được đề xuất lớn tiếng | Điều tra công việc gần nhất, lý do và kết quả trước khi chọn tính năng |
| Chỉ hỏi người dùng portal hiện tại | Bỏ sót người không tiếp cận được hoặc bỏ cuộc | Tìm cả người dùng CLI/API, người gửi ticket và nhóm chưa dùng nền tảng |
| Xem self-service là bỏ mọi phê duyệt | Tăng rủi ro và xung đột trách nhiệm | Tự động hóa trường hợp chuẩn; làm rõ policy, quota và quy trình ngoại lệ |
| Tối ưu ngày đầu tiên mà quên ngày thứ hai | Service tạo dễ nhưng khó vận hành, nâng cấp hoặc ngừng hoạt động | Khám phá cả vòng đời, đặc biệt sự cố và thay đổi |
| Đo lượt nhấp hoặc số template như giá trị cuối | Tính năng được mở nhưng công việc vẫn cần hỗ trợ | Đo task completion, thời gian, lỗi, mức tự chủ và an toàn |
| Coi kết quả phỏng vấn là bằng chứng tuyệt đối | Lựa chọn bị ảnh hưởng bởi mẫu nhỏ và ký ức không chính xác | Đối chiếu với hành vi, ticket, telemetry và nhóm người dùng khác |
| Coi mọi ngoại lệ là người dùng làm sai | Đội phát triển đi đường vòng, mất tín nhiệm với nền tảng | Phân loại ngoại lệ hợp lệ, theo dõi nguyên nhân và cải tiến golden path |

## 12. Bộ đầu ra tối thiểu sau một vòng khám phá

Trước khi thiết kế backlog của IDP, đội platform nên có một bộ tài liệu đủ để các bên cùng kiểm tra giả định:

1. **Bản đồ nhóm người dùng:** nhóm, hoàn cảnh sử dụng, quyền hạn, trách nhiệm và mức ảnh hưởng của từng nhóm.
2. **Danh sách JTBD có bằng chứng:** trigger, kết quả cần đạt, trở ngại, tần suất, nguồn quan sát và điều chưa biết.
3. **Hành trình hiện tại:** các bước, công cụ, chuyển giao, thời gian chờ, lỗi và phương án đi đường vòng.
4. **Danh sách cơ hội ưu tiên:** lý do chọn, phạm vi được hỗ trợ, điều kiện an toàn, phụ thuộc và ngoại lệ.
5. **Giả thuyết thử nghiệm:** lộ trình chuẩn tối thiểu, tiêu chí nghiệm thu, baseline, chỉ số kết quả và nhóm tham gia đánh giá.

### Câu hỏi tự kiểm tra

- Nếu bỏ tên công cụ cụ thể khỏi một yêu cầu, bạn còn diễn tả được công việc và kết quả mà người dùng muốn không?
- Một người dùng mới và một người vận hành giàu kinh nghiệm có đi cùng hành trình không? Khác biệt nào đáng thiết kế riêng?
- Phần nào của công việc phải tự động hóa, phần nào nên hướng dẫn, và trường hợp nào phải qua kiểm soát?
- Nếu tỷ lệ dùng portal tăng nhưng số ticket hỗ trợ không giảm, những giả thuyết nào cần kiểm chứng?
- Làm sao biết một golden path vừa giảm thời gian cho developer vừa giữ được chuẩn bảo mật và khả năng vận hành?

**Bài tập thực hành:** Chọn một công việc có thật trong tổ chức, chẳng hạn “tạo dịch vụ mới”, “thêm hàng đợi” hoặc “xác định owner khi có sự cố”. Chọn hai nhóm người dùng có bối cảnh khác nhau; viết mỗi nhóm một JTBD, vẽ hành trình hiện tại, ghi ba điểm nghẽn có bằng chứng và đề xuất một phép thử nhỏ cùng hai chỉ số kết quả và một chỉ số an toàn. Hoàn thành bài tập khi mỗi đề xuất đều truy ngược được về **người dùng, tình huống, công việc và bằng chứng**.

Đối với sản phẩm **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, bản đồ nhu cầu này là đầu vào để lựa chọn service catalog, software template, self-service API, policy và cách vận hành platform. Chất lượng của IDP được đánh giá qua mức độ những nhóm người dùng cụ thể hoàn thành công việc trọn vẹn, độc lập, đáng tin cậy và trong các giới hạn an toàn đã thống nhất.
