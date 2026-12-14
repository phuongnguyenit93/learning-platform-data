# Phân biệt người đề xuất, người phê duyệt và danh tính thực thi

Trong pipeline CI/CD, câu hỏi “ai đã chạy bản dựng này?” thường có nhiều câu trả lời. Một người có thể gửi yêu cầu thay đổi, một người khác có thể phê duyệt việc đưa thay đổi vào môi trường production, còn một tài khoản dịch vụ hoặc workload identity mới là danh tính thực sự dùng để gọi API, đọc secret, ghi artifact hay triển khai ứng dụng.

Ba vai trò này cần được nhận diện và kiểm soát riêng. Nếu nhật ký chỉ ghi tên người bấm nút Run, nhóm vận hành sẽ không biết job đã dùng quyền nào. Nếu một lần phê duyệt không gắn với commit và artifact cụ thể, quyết định đó có thể bị tái sử dụng cho một bản dựng khác. Nếu job dùng chung token quản trị, việc xác định ai đã thực hiện hành động và giới hạn thiệt hại khi runner bị xâm nhập sẽ rất khó.

Trong phạm vi bảo vệ toàn bộ pipeline — từ mã nguồn và định nghĩa workflow đến runner, dependency, secret và artifact phát hành — cần phân biệt rõ **người đề xuất**, **người phê duyệt** và **danh tính thực thi**. Mỗi vai trò đại diện cho một loại trách nhiệm và một ranh giới tin cậy khác nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định ai khởi tạo một thay đổi hoặc yêu cầu chạy pipeline, ai cho phép thay đổi đi qua một cổng kiểm soát và principal nào thực sự thực hiện các lệnh trong job.
- Phân biệt danh tính người dùng trên hệ thống quản lý mã nguồn với danh tính của runner, job, tài khoản dịch vụ hoặc workload identity.
- Thiết kế phê duyệt gắn với đúng commit, artifact và môi trường đích.
- Cấp quyền tối thiểu cho từng job, kiểm chứng nguồn gốc artifact và lưu bằng chứng kiểm toán đủ để truy vết một lần triển khai.

## 1. Ba vai trò có ba câu hỏi khác nhau

### Người đề xuất: ai yêu cầu thay đổi hoặc khởi chạy quy trình?

Người đề xuất là principal khởi tạo một yêu cầu mà pipeline cần xử lý. Tùy luồng làm việc, đó có thể là:

- Người tạo pull request hoặc yêu cầu hợp nhất mã.
- Người yêu cầu phát hành một phiên bản hoặc triển khai đến một môi trường.
- Người khởi chạy pipeline thủ công và cung cấp tham số đầu vào.
- Bot cập nhật dependency, bot tạo release hoặc một hệ thống tự động gửi yêu cầu.

Người đề xuất cho biết **yêu cầu bắt nguồn từ đâu**. Vai trò này không tự động chứng minh mã nguồn an toàn, workflow đáng tin cậy hay yêu cầu được phép triển khai. Một người có quyền gửi pull request vẫn có thể đề xuất mã độc, sửa workflow để lấy secret hoặc truyền tham số gây ảnh hưởng đến môi trường triển khai. Bot cũng cần được xác thực và giới hạn quyền như một principal riêng.

Không nên gộp các trường sau thành một khái niệm “tác giả” duy nhất:

- **Tác giả commit** là giá trị metadata trong commit. Tên và email trong commit có thể do người tạo commit tự khai báo; chỉ riêng các trường này không chứng minh danh tính đã được xác thực.
- **Người gửi thay đổi** là tài khoản đã tạo pull request hoặc yêu cầu tương ứng trên nền tảng quản lý mã nguồn.
- **Người kích hoạt run** là tài khoản hoặc automation đã tạo lần chạy pipeline. Người này có thể khác người gửi thay đổi, chẳng hạn một lịch chạy hoặc bot khởi chạy lại quy trình.
- **Người yêu cầu phát hành** là principal yêu cầu đưa một phiên bản cụ thể sang giai đoạn phát hành.

Khi ghi nhận người đề xuất, hãy lưu principal đã được nền tảng xác thực, loại sự kiện kích hoạt, repository, nhánh hoặc tag, mã commit bất biến và mã yêu cầu liên quan. Không dùng một chuỗi tên hiển thị hoặc email commit làm bằng chứng duy nhất.

### Người phê duyệt: ai cho phép một hành động cụ thể diễn ra?

Người phê duyệt là principal đưa ra quyết định cho phép một thay đổi hoặc hành động vượt qua một cổng kiểm soát. Quyết định có thể đến từ:

- Người review mã và chấp thuận hợp nhất theo chính sách của repository.
- Chủ sở hữu môi trường hoặc người có thẩm quyền cho phép triển khai production.
- Nhóm vận hành hoặc bảo mật xác nhận một ngoại lệ có thời hạn.
- Bộ máy chính sách tự động đánh giá bằng chứng và trả về quyết định cho phép hoặc từ chối.

Phê duyệt cần có **phạm vi rõ ràng**. Một lần review mã không mặc nhiên đồng nghĩa với việc cho phép triển khai production. Một người phê duyệt phát hành cần biết mình đang cho phép artifact nào, được tạo từ commit nào, triển khai đến môi trường nào và đã vượt qua những kiểm tra nào.

Một bản ghi phê duyệt có thể kiểm toán nên chứa principal phê duyệt, quyết định, thời điểm, lý do hoặc chính sách áp dụng, đối tượng được phê duyệt và môi trường đích. Đối tượng nên được định danh bằng commit SHA hoặc digest của artifact thay vì tên nhánh hay tag có thể thay đổi. Nếu mã nguồn, workflow, tham số quan trọng hoặc digest artifact thay đổi sau khi phê duyệt, hệ thống cần đánh giá lại và yêu cầu phê duyệt mới theo chính sách.

Người phê duyệt nên độc lập với người đề xuất đối với các thay đổi có rủi ro cao. Có thể áp dụng review bắt buộc từ CODEOWNERS, quy tắc không tự phê duyệt, yêu cầu hai người cho production hoặc phê duyệt theo nhóm chịu trách nhiệm. Mức phân tách cần phù hợp với mức độ ảnh hưởng của hệ thống, nhưng ngoại lệ phải có lý do, người chịu trách nhiệm và dấu vết kiểm toán.

Nếu quyết định được đưa ra tự động, hãy ghi nhận **danh tính của bộ máy chính sách**, phiên bản chính sách, đầu vào đã đánh giá và kết quả. Không ghi một quyết định tự động như thể một con người đã xem xét và phê duyệt.

### Danh tính thực thi: principal nào đang dùng quyền để làm việc?

Danh tính thực thi là principal mà job hoặc tiến trình CI/CD sử dụng khi truy cập tài nguyên. Đây là danh tính xuất hiện trong yêu cầu xác thực đến registry, cloud API, hệ thống quản lý secret, máy chủ triển khai hoặc dịch vụ nội bộ.

Danh tính này thường là tài khoản dịch vụ, service principal, role được liên kết qua workload identity hoặc token ngắn hạn do nhà cung cấp danh tính cấp. Nó không nhất thiết trùng với người đã nhấn nút chạy pipeline. Khi một người khởi chạy workflow, runner không nên mặc nhiên nhận toàn bộ quyền của người đó; job phải được cấp danh tính máy riêng với quyền được xác định theo công việc.

Cũng cần phân biệt **danh tính của máy runner** với **danh tính workload của job**. Máy runner có thể cần quyền đăng ký hoặc nhận việc từ hệ thống CI, trong khi job build chỉ cần đọc mã nguồn và đẩy artifact vào một repository cụ thể. Job deploy có thể cần quyền triển khai một dịch vụ vào một môi trường nhất định. Nếu cả hai dùng chung một tài khoản quản trị, một script bị xâm nhập trong bước build có thể chiếm luôn quyền triển khai.

Nguyên tắc thiết kế danh tính thực thi:

- Cấp danh tính riêng cho từng loại công việc và môi trường; tách tối thiểu build, kiểm thử, ký artifact và deploy khi ranh giới rủi ro yêu cầu.
- Dùng token ngắn hạn hoặc workload identity federation khi nền tảng hỗ trợ. Giới hạn issuer, audience, repository, ref, workflow, environment và các claim cần thiết trước khi cấp quyền.
- Cấp đúng quyền và đúng tài nguyên mà job cần. Ví dụ, job build có thể ghi vào một vùng artifact riêng nhưng không có quyền sửa cấu hình production; job deploy chỉ triển khai artifact đã được xác minh vào dịch vụ được giao.
- Chỉ bật quyền lấy token hoặc truy cập secret ở job cần dùng. Không truyền credential qua biến môi trường toàn cục hoặc cho mọi bước nếu chỉ một bước cần nó.
- Ưu tiên runner tạm thời, được cô lập và hủy sau mỗi job. Hạn chế runner dùng chung giữa mã không tin cậy và workload có quyền cao; kiểm soát cache, workspace và artifact trung gian để tránh rò rỉ hoặc đầu độc dữ liệu.
- Theo dõi principal thực tế trong log của hệ thống đích. Tên job hoặc tên runner không thay thế được danh tính mà API đã xác thực.

## 2. Đặt ba vai trò vào đúng vị trí trong luồng CI/CD

Một luồng phát hành điển hình có thể được biểu diễn như sau:

```mermaid
flowchart LR
    P[Người đề xuất] --> S[Thay đổi hoặc yêu cầu phát hành]
    S --> B[Job build và kiểm thử]
    IB[Danh tính thực thi build] --> B
    B --> A[Artifact và provenance]
    A --> G[Cổng phê duyệt phát hành]
    AP[Người phê duyệt] --> G
    G --> D[Job triển khai]
    ID[Danh tính thực thi deploy] --> D
    D --> E[Môi trường đích]
```

Sơ đồ cho thấy ba vai trò không thay thế cho nhau. Người đề xuất tạo ra đầu vào của quy trình. Người phê duyệt cho phép một chuyển đổi cụ thể sau khi xem bằng chứng. Danh tính thực thi dùng quyền kỹ thuật để tạo artifact hoặc thay đổi môi trường. Trong thực tế có thể có nhiều người đề xuất, nhiều cổng phê duyệt và nhiều job với các danh tính khác nhau.

| Giai đoạn | Người đề xuất hoặc bên khởi tạo | Người phê duyệt | Danh tính thực thi | Bằng chứng cần giữ |
|---|---|---|---|---|
| Gửi thay đổi | Người tạo pull request hoặc bot | Reviewer theo quy tắc repository | Tài khoản của nền tảng nhận và xử lý sự kiện | Principal đã xác thực, commit SHA, yêu cầu thay đổi, review và trạng thái bảo vệ nhánh |
| Build và kiểm thử | Sự kiện hợp nhất hoặc run được kích hoạt | Cổng chính sách kiểm tra điều kiện build; không phải mọi build đều cần người duyệt | Workload identity của job build | Workflow revision, runner image, dependency, log kiểm thử, digest artifact và provenance |
| Phát hành | Người hoặc automation yêu cầu phát hành digest cụ thể | Người có thẩm quyền hoặc policy engine | Danh tính của dịch vụ kiểm tra/phê duyệt nếu có | Digest, kết quả kiểm chứng provenance, kết quả security gate, môi trường và quyết định phê duyệt |
| Triển khai | Yêu cầu đã được phép phát hành | Cổng môi trường xác nhận phê duyệt còn hiệu lực | Workload identity của job deploy | Principal deploy, digest đã triển khai, môi trường, thời điểm, kết quả và mã lần chạy |

Không phải mọi hàng trong bảng đều cần một người phê duyệt thủ công. Điều cần thiết là xác định cổng nào cần quyết định, ai hoặc thành phần nào có quyền đưa ra quyết định đó, và bằng chứng nào chứng minh điều kiện đã được đáp ứng.

## 3. Các ranh giới tin cậy cần bảo vệ

### Từ người đóng góp đến mã nguồn và workflow

Mã nguồn và file workflow đều có thể ảnh hưởng đến hành vi pipeline. Một pull request có thể thay đổi script build, action được gọi, quyền token, bước tải dependency hoặc cách xử lý secret. Vì vậy, không được coi mọi workflow được kích hoạt từ một nhánh chưa tin cậy là đã được kiểm soát chỉ vì nó chạy trong repository chính.

Với thay đổi từ fork hoặc nguồn chưa được tin cậy, hãy giới hạn token ở quyền đọc cần thiết, không cấp secret nhạy cảm và không cho phép job lấy quyền deploy. Tách luồng kiểm tra mã chưa tin cậy khỏi luồng phát hành. Các tham số do người đề xuất nhập vào cũng phải được kiểm tra như dữ liệu không tin cậy; không ghép trực tiếp chúng vào lệnh shell, đường dẫn hoặc truy vấn có quyền cao.

### Từ control plane đến runner

Control plane quyết định workflow, job, runner và credential nào được sử dụng. Cần bảo vệ quyền sửa workflow, cấu hình runner, reusable workflow và chính sách phân quyền. Ghim phiên bản action hoặc reusable workflow bằng tham chiếu bất biến khi có thể; giới hạn ai được sửa cấu hình nhạy cảm; yêu cầu review cho thay đổi làm tăng quyền hoặc thay đổi nguồn thực thi.

Runner là nơi mã và script thực sự chạy. Nếu runner tồn tại lâu dài hoặc dùng chung giữa workload có mức tin cậy khác nhau, một job độc hại có thể để lại tiến trình, file, credential hoặc dữ liệu trong cache cho job tiếp theo. Dùng runner tạm thời, cô lập workspace, quản lý cache theo ranh giới tin cậy và thu hồi credential sau job giúp giảm rủi ro này.

### Từ job đến secret và hệ thống bên ngoài

Mọi quyền truy cập secret, registry và cloud API đều phải gắn với danh tính thực thi cụ thể. Việc một người có quyền truy cập production không có nghĩa mọi workflow do người đó khởi chạy đều được phép sử dụng quyền production. Bộ cấp danh tính cần kiểm tra các thuộc tính của workload và chỉ cấp token cho đúng job, đúng repository, đúng ref hoặc environment đã được bảo vệ.

Không lưu credential dài hạn trong mã nguồn, log hoặc artifact. Nếu buộc phải dùng secret tĩnh do giới hạn nền tảng, hãy giới hạn phạm vi, thời hạn, khả năng xoay vòng và nơi secret được phép xuất hiện; chỉ cung cấp secret cho bước cần thiết. Che giấu giá trị trong log là biện pháp hỗ trợ, không thay thế việc ngăn job không đáng tin cậy nhận được secret.

### Từ artifact đến môi trường phát hành

Artifact cần có định danh bất biến, thường là digest nội dung. Tên tag như `latest`, `stable` hoặc `release` có thể được di chuyển và không đủ để chứng minh artifact đã được phê duyệt là artifact đang triển khai.

Provenance hoặc attestation nên liên kết digest artifact với mã nguồn, commit, builder, workflow revision, đầu vào và dependency quan trọng. Trước khi triển khai, cổng phát hành cần xác minh chữ ký hoặc nguồn phát hành tin cậy, kiểm tra provenance theo chính sách và xác nhận digest khớp với đối tượng đã được phê duyệt. Phê duyệt không thay thế kiểm chứng nguồn gốc; provenance hợp lệ cũng không thay thế quyết định cho phép triển khai vào môi trường nhạy cảm.

## 4. Thiết kế kiểm soát cho từng vai trò

| Vai trò | Kiểm soát cần có | Câu hỏi kiểm tra |
|---|---|---|
| Người đề xuất | Xác thực tài khoản hoặc bot; bảo vệ nhánh; review bắt buộc; kiểm soát nguồn kích hoạt và tham số; giới hạn quyền của workflow chạy từ mã chưa tin cậy | Ai gửi yêu cầu? Yêu cầu gắn với commit nào? Người đề xuất có thể sửa workflow hoặc truyền đầu vào nào? |
| Người phê duyệt | Phân tách nhiệm vụ theo rủi ro; phê duyệt theo phạm vi; ràng buộc với commit/digest và môi trường; yêu cầu phê duyệt lại khi đối tượng thay đổi; lưu quyết định và chính sách | Ai cho phép hành động? Họ đã xem bằng chứng nào? Quyết định có còn áp dụng cho đúng artifact và môi trường này không? |
| Danh tính thực thi | Danh tính riêng theo job; token ngắn hạn; quyền tối thiểu; ràng buộc claim; tách build/deploy; runner cô lập; log từ hệ thống đích | Job đang xác thực với principal nào? Token cho phép truy cập tài nguyên gì? Quyền đó có hết hiệu lực sau job không? |

Một số nguyên tắc áp dụng xuyên suốt:

1. **Tách quyền khởi tạo, quyền quyết định và quyền thực hiện.** Người gửi yêu cầu không tự có quyền triển khai chỉ vì họ có thể chạy pipeline. Job có quyền deploy không tự có quyền thay đổi chính sách phê duyệt.
2. **Gắn quyết định với đối tượng bất biến.** Phê duyệt nên tham chiếu commit SHA, digest artifact và môi trường đích. Tránh chỉ phê duyệt một nhánh hoặc tag có thể thay đổi sau đó.
3. **Cấp quyền theo từng job.** Job đọc mã nguồn, job tạo artifact, job ký artifact và job triển khai có thể cần quyền khác nhau. Chỉ cấp quyền ghi hoặc lấy token khi thật sự cần.
4. **Kiểm chứng trước khi tin cậy.** Kiểm tra nguồn gốc artifact, phiên bản workflow, dependency và kết quả security gate trước khi đưa artifact qua ranh giới phát hành.
5. **Ghi lại danh tính đã được hệ thống đích xác thực.** Nhật ký pipeline cần được liên kết với log của registry, cloud và môi trường triển khai để truy ra principal thực hiện hành động.

## 5. Ví dụ: một pull request được đưa lên production

Giả sử một kỹ sư gửi pull request thay đổi dịch vụ thanh toán. Một bot cũng có thể là người đề xuất trong trường hợp cập nhật dependency. Luồng kiểm soát nên diễn ra như sau:

1. **Ghi nhận yêu cầu.** Nền tảng quản lý mã nguồn xác thực tài khoản gửi pull request và lưu mã commit. Pipeline ghi lại người gửi, người kích hoạt run, repository, ref và commit SHA. Nội dung commit author được lưu như metadata riêng, không dùng thay cho principal đã xác thực.
2. **Review thay đổi.** Reviewer được chỉ định kiểm tra mã và các thay đổi workflow. Quy tắc bảo vệ nhánh yêu cầu review độc lập và các security gate cần thiết. Job kiểm tra pull request chạy với quyền tối thiểu, không nhận secret production và không có token triển khai.
3. **Build từ revision được chấp nhận.** Sau khi thay đổi được hợp nhất, job build sử dụng workload identity riêng. Identity này chỉ có quyền đọc nguồn cần thiết và ghi artifact vào repository được chỉ định. Runner tạo artifact, tính digest và phát hành provenance gắn với commit, workflow và builder.
4. **Xin phép phát hành.** Người yêu cầu phát hành chọn digest cụ thể. Cổng phát hành kiểm tra chữ ký, provenance, kết quả quét và các security gate. Người có thẩm quyền xem đúng digest, commit và môi trường production rồi đưa ra quyết định. Hệ thống lưu principal phê duyệt, thời điểm và phạm vi quyết định.
5. **Triển khai.** Chỉ sau khi cổng xác nhận quyết định còn hiệu lực, job deploy mới nhận workload identity có quyền triển khai dịch vụ thanh toán vào production. Job tải artifact theo digest đã được duyệt, kiểm tra lại digest và ghi kết quả triển khai.
6. **Đối chiếu kiểm toán.** Khi cần điều tra, nhóm bảo mật có thể lần theo người đề xuất, người phê duyệt, danh tính build, danh tính deploy, commit, workflow revision, digest artifact và môi trường đích. Nếu digest được yêu cầu khác digest đã duyệt, quy trình phải dừng và yêu cầu đánh giá lại.

Trong ví dụ này, một kỹ sư có thể vừa là tác giả commit vừa là người gửi pull request, nhưng vẫn không phải danh tính của job build hoặc deploy. Một reviewer có thể phê duyệt việc hợp nhất mà không có quyền phê duyệt production. Một policy engine có thể tự động cho phép bước kiểm tra, nhưng quyết định đó phải được ghi nhận dưới danh tính và phiên bản chính sách của nó.

## 6. Những cách triển khai dễ tạo ra lỗ hổng

| Cách làm | Rủi ro | Cách kiểm soát |
|---|---|---|
| Chỉ ghi “pipeline được chạy bởi tài khoản A” | Không biết job dùng credential nào hoặc principal nào gọi hệ thống đích | Ghi riêng initiator và workload principal; đối chiếu với log của hệ thống đích |
| Dùng một token quản trị cho mọi job | Một bước build hoặc dependency bị xâm nhập có thể lấy quyền triển khai và sửa tài nguyên nhạy cảm | Tách identity theo job và môi trường; giới hạn scope, thời hạn và audience của token |
| Phê duyệt nhánh `main` hoặc tag `release` mà không khóa digest | Nội dung được trỏ tới có thể thay đổi sau khi phê duyệt | Phê duyệt commit/digest cụ thể và kiểm tra lại trước khi deploy |
| Cho pull request chưa tin cậy truy cập secret | Mã do người ngoài đề xuất có thể gửi secret ra ngoài | Chạy kiểm tra trong sandbox, dùng token chỉ đọc và không cấp secret nhạy cảm |
| Coi người review mã là người duyệt mọi lần triển khai | Quyền review mã có thể rộng hơn thẩm quyền vận hành production | Tách approval cho merge, release và deploy theo môi trường |
| Dùng runner lâu dài cho cả job không tin cậy và job production | Dữ liệu, tiến trình hoặc credential có thể tồn tại và bị job sau khai thác | Dùng runner tạm thời, cô lập workload và phân vùng cache |
| Lưu approval nhưng không lưu bằng chứng đã xem | Không thể xác định quyết định áp dụng cho revision hoặc artifact nào | Gắn approval với commit, digest, security gate, môi trường và phiên bản chính sách |

## 7. Bằng chứng kiểm toán tối thiểu

Để tái dựng một lần phát hành, nên lưu và liên kết các nhóm thông tin sau:

- **Yêu cầu:** principal đã xác thực, loại trigger, repository, ref, commit SHA, mã pull request hoặc release request, thời điểm khởi tạo.
- **Phê duyệt:** principal hoặc policy engine, quyết định, thời điểm, phạm vi, môi trường đích, commit/digest được duyệt, phiên bản chính sách và bằng chứng được đánh giá.
- **Thực thi:** workload principal, issuer và audience của token khi phù hợp, job/run ID, workflow revision, runner image, quyền được cấp, thời gian bắt đầu và kết thúc.
- **Artifact:** digest, chữ ký, provenance/attestation, builder identity, nguồn mã, dependency quan trọng và kết quả xác minh.
- **Triển khai:** principal deploy, digest thực tế, môi trường, dịch vụ đích, thời điểm, kết quả, mã thay đổi và hành động rollback nếu có.

Nhật ký cần được bảo vệ khỏi sửa đổi bởi chính job đang được kiểm toán. Gửi log và sự kiện quan trọng đến hệ thống tập trung với quyền ghi riêng, kiểm soát truy cập và thời gian lưu phù hợp. Dùng run ID hoặc correlation ID để liên kết sự kiện từ nền tảng CI, identity provider, artifact registry và môi trường đích. Không ghi giá trị secret hoặc token thô vào log.

## 8. Tự kiểm tra trước khi cho phép phát hành

- [ ] Có thể xác định principal đã đề xuất hoặc kích hoạt thay đổi, và phân biệt nó với tác giả commit.
- [ ] Có thể xác định ai hoặc policy engine nào đã phê duyệt, phê duyệt điều gì và cho môi trường nào.
- [ ] Phê duyệt được ràng buộc với commit hoặc digest bất biến; thay đổi đối tượng sẽ kích hoạt đánh giá lại.
- [ ] Mỗi job dùng danh tính thực thi có phạm vi quyền tối thiểu; build và deploy không dùng chung credential quản trị.
- [ ] Job xử lý mã chưa tin cậy không thể đọc secret hoặc lấy quyền triển khai.
- [ ] Runner, cache và artifact trung gian được cô lập theo mức độ tin cậy.
- [ ] Artifact được xác định bằng digest và provenance được kiểm chứng trước khi phát hành.
- [ ] Log lưu đủ ba vai trò cùng bằng chứng build và triển khai, đồng thời có thể đối chiếu với hệ thống đích.

Một pipeline an toàn phải trả lời được ba câu hỏi độc lập: **ai đã yêu cầu**, **ai đã cho phép** và **principal nào đã thực hiện**. Khi ba câu trả lời được gắn với cùng một revision, artifact và môi trường, tổ chức có thể áp dụng đặc quyền tối thiểu, kiểm chứng nguồn gốc bản dựng, thực thi security gate và kiểm toán hoạt động triển khai một cách đáng tin cậy.
