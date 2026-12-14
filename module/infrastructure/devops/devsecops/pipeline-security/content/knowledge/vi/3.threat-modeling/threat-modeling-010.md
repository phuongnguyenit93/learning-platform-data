# Ưu tiên biện pháp theo tác động, khả năng xảy ra và phạm vi phơi nhiễm

Pipeline CI/CD có nhiều điểm cần bảo vệ: repository, workflow, runner, dependency, secret, artifact, registry và môi trường triển khai. Nguồn lực của nhóm luôn có giới hạn, vì vậy không thể xử lý mọi rủi ro cùng lúc hoặc áp dụng mọi biện pháp ở cùng một mức. Cần một cách ưu tiên minh bạch để xác định biện pháp nào phải thực hiện trước, biện pháp nào có thể đưa vào kế hoạch và rủi ro nào cần được theo dõi hoặc chấp nhận có điều kiện.

Việc ưu tiên trong bảo mật pipeline cần xem xét ít nhất ba yếu tố: **tác động** nếu mối đe dọa thành công, **khả năng xảy ra** trong điều kiện thực tế và **phạm vi phơi nhiễm** của tài sản hoặc đường tấn công. Tác động cho biết hậu quả nghiêm trọng đến đâu; khả năng xảy ra cho biết đường tấn công có thực tế và dễ thực hiện đến mức nào; phạm vi phơi nhiễm cho biết có bao nhiêu thành phần, repository, môi trường hoặc dịch vụ có thể bị ảnh hưởng.

Ba yếu tố này giúp nhóm chọn thứ tự xử lý, nhưng điểm số chỉ là công cụ hỗ trợ quyết định. Mọi đánh giá cần dựa trên cấu hình, quyền hiệu lực, bằng chứng vận hành và bối cảnh của hệ thống. Một điểm số đẹp không thể thay thế việc xác minh rằng job xử lý mã không tin cậy có thực sự không nhận secret hay artifact triển khai có thực sự được xác minh nguồn gốc.

## 1. Mục đích của việc ưu tiên biện pháp

Ưu tiên biện pháp là quá trình chuyển các kịch bản đe dọa thành công việc có thứ tự, chủ sở hữu và điều kiện hoàn thành. Kết quả cần giúp nhóm trả lời:

- Rủi ro nào có thể gây tổn thất lớn nhất cho mã nguồn, credential, artifact hoặc production?
- Đường tấn công nào dễ tiếp cận, có ít điều kiện tiên quyết hoặc đang được khai thác?
- Một điểm yếu ảnh hưởng đến một job hay có thể lan qua nhiều repository và môi trường?
- Kiểm soát nào giảm rủi ro nhiều nhất trong thời gian và chi phí hợp lý?
- Cần bằng chứng gì để xác nhận biện pháp đã hoạt động?
- Rủi ro nào còn lại sau khi áp dụng biện pháp, ai chịu trách nhiệm và khi nào cần đánh giá lại?

Không nên ưu tiên chỉ theo số lượng phát hiện từ công cụ quét. Một cảnh báo có mức nghiêm trọng cao nhưng không thể tiếp cận trong kiến trúc hiện tại có thể cần xử lý khác với một cấu hình quyền nhỏ nhưng cho phép mã từ pull request lấy token có thể ghi registry. Cũng không nên ưu tiên chỉ theo độ dễ sửa; việc sửa nhanh một lỗi ít ảnh hưởng có thể tạo cảm giác tiến bộ nhưng để lại đường phát hành trái phép có tác động lớn.

Mục tiêu là giảm rủi ro thực tế đối với chuỗi cung ứng phần mềm và giữ cho quy trình phát hành có thể kiểm chứng, vận hành và khôi phục.

## 2. Ba yếu tố dùng để đánh giá

### 2.1 Tác động

Tác động mô tả hậu quả nếu kịch bản xảy ra và kiểm soát hiện tại không ngăn được. Với pipeline CI/CD, cần xem xét nhiều chiều:

- **Bí mật:** mã nguồn, secret, khóa ký, dữ liệu khách hàng hoặc thông tin cấu hình có thể bị lộ.
- **Tính toàn vẹn:** workflow, dependency, artifact hoặc cấu hình triển khai có thể bị sửa trái phép.
- **Tính sẵn sàng:** runner, registry hoặc nền tảng CI/CD có thể ngừng hoạt động, làm chậm phát hành và khôi phục.
- **Hoạt động kinh doanh:** phần mềm không an toàn có thể đến người dùng, dịch vụ production có thể bị gián đoạn hoặc phải thu hồi bản phát hành.
- **Tuân thủ và trách nhiệm:** tổ chức có thể không chứng minh được nguồn gốc bản dựng, quyền phê duyệt hoặc hành động triển khai.

Hãy đánh giá hậu quả trực tiếp và hậu quả dây chuyền. Ví dụ, lộ token chỉ đọc repository có thể làm lộ mã nguồn; lộ token có quyền publish vào registry dùng chung có thể dẫn đến thay artifact được nhiều dịch vụ tiêu thụ. Cùng một loại sự cố nhưng mức tác động khác nhau tùy quyền và phạm vi.

### 2.2 Khả năng xảy ra

Khả năng xảy ra phản ánh mức độ thực tế để kịch bản thành công. Cần xem xét:

- Điểm vào có thể truy cập từ Internet, fork, người dùng nội bộ hay chỉ từ một hệ thống đã được kiểm soát?
- Đối thủ cần những quyền hoặc điều kiện tiên quyết nào?
- Mã có thể được thực thi tự động trong job hay cần một bước phê duyệt riêng?
- Credential có sẵn trong môi trường thực thi không, và token có thời hạn, phạm vi quyền ra sao?
- Có exploit hoặc hành vi lạm dụng đã được ghi nhận cho loại thành phần đó không?
- Kiểm soát hiện tại có đáng tin cậy, được kiểm thử và giám sát không?

Không đồng nhất khả năng xảy ra với mức độ nghiêm trọng của lỗ hổng trong cơ sở dữ liệu. Một lỗ hổng có điểm CVSS cao vẫn cần đánh giá đường tiếp cận, phiên bản thực tế, cấu hình, khả năng khai thác và vai trò của thành phần trong pipeline. Ngược lại, một cấu hình sai có thể không có CVE nhưng tạo ra đường tấn công trực tiếp.

### 2.3 Phạm vi phơi nhiễm

Phạm vi phơi nhiễm cho biết tài sản hoặc đường tấn công có thể bị tiếp cận rộng đến đâu và sự cố có thể lan đến đâu. Các yếu tố thường gặp:

- **Khả năng tiếp cận:** public, từ mạng nội bộ, chỉ qua runner hoặc chỉ bởi danh tính được cấp.
- **Phạm vi tài nguyên:** một job, một repository, nhiều repository, registry chung, tài khoản cloud hoặc nhiều môi trường.
- **Quyền có thể sử dụng:** đọc, ghi, publish, ký, phê duyệt hoặc deploy.
- **Khả năng lan truyền:** một dependency hoặc workflow dùng chung có thể ảnh hưởng nhiều dự án.
- **Thời gian phơi nhiễm:** credential tồn tại bao lâu, runner dùng lại trong bao nhiêu job, artifact sai có thể được tải trong bao lâu.
- **Khả năng phát hiện và giới hạn:** có thể nhận diện, thu hồi hoặc cô lập nhanh hay không.

Phạm vi phơi nhiễm không chỉ là số lượng hệ thống. Một endpoint chỉ được truy cập nội bộ nhưng có quyền ghi vào registry phát hành có thể có phạm vi tác động rộng hơn một dịch vụ public chỉ đọc dữ liệu không nhạy cảm. Hãy ghi nhận cả khả năng tiếp cận và phạm vi quyền để tránh đánh giá chỉ dựa trên nhãn "public" hoặc "internal".

## 3. Phân biệt tác động, khả năng xảy ra và phạm vi phơi nhiễm

Ba yếu tố có liên quan nhưng trả lời các câu hỏi khác nhau. Tránh tính cùng một thuộc tính hai lần.

| Yếu tố | Câu hỏi chính | Ví dụ |
|---|---|---|
| Tác động | Nếu thành công, tổn thất nghiêm trọng đến đâu? | Artifact độc hại được triển khai vào production |
| Khả năng xảy ra | Đường tấn công có thể thực hiện đến mức nào? | Pull request chạy script tự động trong job có credential |
| Phạm vi phơi nhiễm | Bao nhiêu tài sản hoặc môi trường có thể bị tiếp cận hoặc ảnh hưởng? | Token có quyền ghi vào registry dùng chung cho nhiều dự án |

Ví dụ, "token có quyền ghi toàn bộ registry" chủ yếu làm tăng phạm vi phơi nhiễm và có thể làm tăng tác động do nhiều dịch vụ phụ thuộc. "Token được cấp cho mọi pull request" làm tăng khả năng xảy ra vì nhiều đầu vào chưa tin cậy có cơ hội tiếp cận token. "Registry chứa image chạy trong production" làm tăng tác động tiềm tàng nếu image bị thay thế.

Khi một yếu tố có ảnh hưởng đến nhiều chiều, hãy ghi rõ lý do và tránh cộng điểm lặp. Có thể dùng phạm vi phơi nhiễm để mô tả độ rộng của đường tấn công, còn tác động để mô tả hậu quả đối với các tài sản quan trọng trong phạm vi đó.

## 4. Thang đánh giá định tính

Một thang năm mức giúp các nhóm dùng chung ngôn ngữ. Các mức dưới đây là ví dụ; tổ chức cần điều chỉnh theo mức độ nhạy cảm và yêu cầu vận hành.

### 4.1 Thang tác động

| Mức | Mô tả | Ví dụ trong pipeline |
|---|---|---|
| 1 – Rất thấp | Ảnh hưởng nhỏ, giới hạn và dễ khôi phục | Lỗi metadata không nhạy cảm trong một job thử nghiệm |
| 2 – Thấp | Ảnh hưởng một nhóm nhỏ, không chạm quyền phát hành hoặc dữ liệu nhạy cảm | Một job kiểm tra bị gián đoạn ngắn, có thể chạy lại |
| 3 – Trung bình | Ảnh hưởng một repository hoặc môi trường phi production, cần công sức khắc phục đáng kể | Dependency không an toàn trong một dịch vụ staging |
| 4 – Cao | Có thể tác động artifact phát hành, credential quan trọng hoặc nhiều dịch vụ | Token publish bị lộ, artifact cần thu hồi |
| 5 – Rất cao | Có thể xâm phạm production diện rộng, quyền quản trị hoặc tính toàn vẹn chuỗi phát hành | Danh tính deploy production hoặc quy trình ký chung bị kiểm soát |

### 4.2 Thang khả năng xảy ra

| Mức | Mô tả | Dấu hiệu tham khảo |
|---|---|---|
| 1 – Hiếm | Cần nhiều điều kiện khó đạt và kiểm soát hiện tại đã được kiểm chứng | Điểm vào hạn chế, không có đường thực thi khả thi đã biết |
| 2 – Ít khả năng | Có thể xảy ra nhưng cần quyền hoặc điều kiện bổ sung đáng kể | Phải chiếm tài khoản đặc quyền và vượt kiểm soát độc lập |
| 3 – Có thể | Có đường tấn công hợp lý, một số kiểm soát giảm khả năng thành công | Job chạy mã bên ngoài nhưng có cô lập và quyền hạn chế |
| 4 – Có khả năng cao | Điểm vào dễ tiếp cận hoặc kiểm soát yếu, điều kiện tiên quyết ít | Mọi pull request đều chạy trên runner có credential hữu ích |
| 5 – Rất cao/gần hiện hữu | Đường tấn công đã được quan sát, đang bị khai thác hoặc gần như không có kiểm soát hiệu quả | Credential đã bị lộ, exploit đang hoạt động hoặc cấu hình cho phép hành động trực tiếp |

Mức khả năng xảy ra phải gắn với một khoảng thời gian hoặc chu kỳ đánh giá, ví dụ trong quý tiếp theo hoặc trước lần phát hành kế tiếp. Nếu không có dữ liệu định lượng, hãy ghi nhận đây là ước lượng có căn cứ, không trình bày như xác suất thống kê chính xác.

### 4.3 Thang phạm vi phơi nhiễm

| Mức | Mô tả | Dấu hiệu tham khảo |
|---|---|---|
| 1 – Rất hẹp | Một tài nguyên cô lập, không có đường lan truyền đáng kể | Một job thử nghiệm không có secret |
| 2 – Hẹp | Một repository hoặc một runner pool riêng | Một dự án, quyền đọc giới hạn |
| 3 – Vừa | Một nhóm dự án hoặc một môi trường dùng chung | Một registry theo nhóm hoặc staging chung |
| 4 – Rộng | Nhiều repository, nhiều dịch vụ hoặc quyền publish/deploy dùng chung | Workflow template hoặc token dùng cho nhiều dự án |
| 5 – Rất rộng | Toàn tổ chức, nhiều môi trường hoặc hạ tầng phát hành trung tâm | Tài khoản cloud quản trị, signer chung hoặc control plane CI/CD |

Phạm vi cần xét cả đường vào và tài sản có thể bị ảnh hưởng. Một runner riêng có thể chỉ tiếp nhận một repository nhưng nếu nó dùng credential có quyền trên tài khoản cloud chung thì phạm vi thực tế vẫn rộng.

## 5. Cách tính điểm ưu tiên

Một cách đơn giản để chuẩn hóa thảo luận là gán mỗi yếu tố một điểm từ 1 đến 5, sau đó tính:

\[
R = I \times L \times E
\]

Trong đó:

- \(I\): điểm tác động (Impact).
- \(L\): điểm khả năng xảy ra (Likelihood).
- \(E\): điểm phạm vi phơi nhiễm (Exposure).
- \(R\): điểm ưu tiên tham khảo, từ 1 đến 125.

Có thể dùng các dải minh họa sau:

| Điểm R | Mức ưu tiên | Hướng xử lý gợi ý |
|---|---|---|
| 1–19 | Thấp | Theo dõi, ghi nhận và xử lý theo kế hoạch thông thường |
| 20–49 | Trung bình | Đưa vào backlog có chủ sở hữu và thời hạn |
| 50–79 | Cao | Lập kế hoạch giảm thiểu sớm, theo dõi tiến độ thường xuyên |
| 80–125 | Rất cao | Ưu tiên xử lý khẩn cấp hoặc áp dụng biện pháp hạn chế ngay |

Các ngưỡng trên không phải tiêu chuẩn bắt buộc. Tổ chức nên hiệu chỉnh sau khi áp dụng cho một số kịch bản thực tế và đối chiếu với khẩu vị rủi ro. Điểm số không phải xác suất hay giá trị tổn thất tiền tệ; nó chỉ hỗ trợ sắp xếp tương đối các kịch bản được chấm theo cùng một thang.

Một số quy tắc ghi nhận cần áp dụng:

1. Ghi lý do cho từng điểm, kèm cấu hình, log, thử nghiệm hoặc nguồn bằng chứng.
2. Nếu thiếu thông tin, đánh dấu độ tin cậy thấp và giao việc xác minh; không tự gán điểm thấp để hoàn tất bảng.
3. Không để điểm trung bình che lấp một tác động cực kỳ nghiêm trọng. Có thể đặt quy tắc ưu tiên tối thiểu cho các trường hợp đặc biệt.
4. Ghi riêng rủi ro trước kiểm soát và rủi ro còn lại sau kiểm soát.
5. Xem lại điểm khi quyền, kiến trúc, threat intelligence hoặc mức phơi nhiễm thay đổi.

Ví dụ, một kịch bản có \(I=5\), \(L=4\), \(E=5\) có điểm \(R=100\), thuộc dải rất cao. Một kịch bản có \(I=5\), \(L=2\), \(E=2\) có điểm \(R=20\), thuộc dải trung bình theo công thức. Tuy nhiên, nếu kịch bản thứ hai liên quan đến khóa ký production hoặc có thể phá vỡ toàn bộ chuỗi tin cậy, tổ chức có thể đặt quy tắc nâng mức ưu tiên. Cần ghi rõ ngoại lệ và lý do để quyết định có thể kiểm toán.

## 6. Áp dụng quy tắc ưu tiên đặc biệt

Một số rủi ro cần được nâng mức xử lý dù điểm số tổng hợp chưa cao:

- Đường tấn công đang bị khai thác thực tế hoặc credential đã bị lộ.
- Mã chưa tin cậy có thể truy cập secret production, khóa ký hoặc quyền deploy.
- Một danh tính có quyền quản trị nhiều repository, registry hoặc môi trường.
- Có thể thay artifact phát hành mà bước triển khai không xác minh digest hoặc nguồn gốc.
- Một thay đổi workflow có thể bỏ qua gate và tự cấp quyền phát hành mà không có review độc lập.
- Không thể xác định artifact nào đang chạy hoặc không thể thu hồi/rollback sau sự cố nghiêm trọng.
- Có dấu hiệu log hoặc bằng chứng kiểm toán bị sửa, xóa hay vô hiệu hóa.

Các quy tắc này là điều kiện nâng ưu tiên, không phải kết luận rằng sự cố đã xảy ra. Khi có dấu hiệu xâm nhập hoặc credential bị lộ, cần kích hoạt quy trình ứng phó sự cố phù hợp song song với việc chấm điểm rủi ro.

## 7. Ví dụ đánh giá các rủi ro CI/CD

Bảng sau minh họa cách áp dụng thang điểm. Các con số chỉ là giả định để thực hành; chúng không mô tả cấu hình của một hệ thống cụ thể.

| Kịch bản | I | L | E | R | Ưu tiên tham khảo |
|---|---:|---:|---:|---:|---|
| Pull request không tin cậy chạy job có secret publish | 5 | 4 | 5 | 100 | Rất cao |
| Token build có quyền ghi registry dùng chung | 5 | 3 | 4 | 60 | Cao |
| Action bên thứ ba dùng tag di động trong nhiều repository | 4 | 3 | 4 | 48 | Trung bình, cần xem xét nâng |
| Runner lâu dài giữ workspace và cache giữa job | 4 | 3 | 3 | 36 | Trung bình |
| Thiếu xác minh provenance tại bước deploy | 5 | 3 | 5 | 75 | Cao |
| Audit thiếu một trường mô tả của job thử nghiệm | 2 | 2 | 1 | 4 | Thấp |

### 7.1 Pull request có secret publish

Tác động rất cao vì credential có thể cho phép ghi artifact phát hành. Khả năng xảy ra cao nếu mã từ fork được thực thi tự động trong job có secret. Phạm vi rộng nếu token có quyền trên registry chung. Biện pháp ưu tiên là loại bỏ secret khỏi job không tin cậy, tách quyền theo job, dùng credential ngắn hạn và kiểm thử rằng job không thể publish.

### 7.2 Token build ghi được registry dùng chung

Tác động cao vì artifact có thể bị thay thế. Khả năng xảy ra phụ thuộc token có hiện diện trong runner, log, cache hoặc tiến trình build hay không. Phạm vi rộng do registry được nhiều dịch vụ tiêu thụ. Biện pháp ưu tiên là giới hạn quyền ghi theo repository, tách job publish, khóa artifact bằng digest và bật kiểm soát chống ghi đè khi phù hợp.

### 7.3 Action bên thứ ba dùng tag di động

Tác động có thể cao vì action được thực thi trong pipeline và có thể tiếp cận dữ liệu của job. Khả năng xảy ra phụ thuộc quyền của nhà cung cấp, mức độ phơi bày và cách action được cập nhật. Phạm vi rộng nếu action được dùng trong nhiều repository. Biện pháp ưu tiên là pin theo commit hash đã kiểm tra, quản lý danh sách action được phép và có quy trình cập nhật có chủ đích.

### 7.4 Runner lâu dài dùng chung

Tác động phụ thuộc dữ liệu và credential của các job, còn khả năng xảy ra phụ thuộc cách workspace, cache và tiến trình được làm sạch. Phạm vi tăng nếu nhiều repository hoặc job có mức tin cậy khác nhau cùng sử dụng runner. Biện pháp ưu tiên là runner tạm thời, cô lập pool theo mức tin cậy và xác minh vòng đời hủy môi trường.

### 7.5 Không xác minh provenance trước deploy

Tác động rất cao nếu artifact không rõ nguồn có thể vào production. Khả năng xảy ra phụ thuộc quyền ghi registry và cách artifact được chọn. Phạm vi có thể rộng khi cùng quy trình triển khai được tái sử dụng cho nhiều dịch vụ. Biện pháp ưu tiên là bắt buộc xác minh digest, chữ ký, danh tính builder, workflow và điều kiện nguồn trước khi cấp quyền deploy.

### 7.6 Thiếu trường audit ít quan trọng

Nếu trường bị thiếu không ảnh hưởng đến việc truy ngược danh tính, artifact, phê duyệt hoặc môi trường, tác động có thể thấp. Tuy nhiên, nếu trường đó là liên kết duy nhất giữa workflow run và artifact, mức ưu tiên phải tăng. Việc đánh giá phụ thuộc vào mục đích điều tra và yêu cầu kiểm toán thực tế.

## 8. Chọn biện pháp theo mức giảm rủi ro

Sau khi xác định thứ tự, hãy chọn biện pháp theo đường tấn công và mục tiêu bảo vệ. Không phải mọi rủi ro đều cần thêm một công cụ. Nhiều rủi ro có thể được giảm mạnh bằng cách sửa quyền, tách job hoặc thay đổi luồng phát hành.

Có thể phân nhóm biện pháp như sau:

| Loại biện pháp | Mục đích | Ví dụ |
|---|---|---|
| Phòng ngừa | Ngăn hành động trái phép trước khi xảy ra | Review workflow, quyền tối thiểu, runner cô lập, pin dependency |
| Phát hiện | Nhận biết hành vi hoặc trạng thái bất thường | Secret scanning, audit, cảnh báo thay đổi role, theo dõi runner |
| Giới hạn tác động | Giảm phạm vi nếu một lớp bị vượt qua | Token ngắn hạn, role theo repository, registry tách biệt, network egress hạn chế |
| Xác minh | Chỉ chấp nhận đầu ra đáp ứng chính sách | Digest, chữ ký, provenance, policy gate |
| Khôi phục | Đưa hệ thống về trạng thái tin cậy sau sự cố | Thu hồi credential, rebuild, rollback, cô lập runner |

Khi so sánh các biện pháp, hãy xem xét:

- Mức giảm khả năng xảy ra hoặc tác động.
- Phạm vi tài sản được bảo vệ và số đường tấn công được đóng.
- Thời gian triển khai và độ phức tạp vận hành.
- Khả năng tương thích với nền tảng và quy trình phát triển.
- Chi phí duy trì, cập nhật và giám sát.
- Khả năng kiểm chứng bằng bằng chứng độc lập.
- Rủi ro mới do chính biện pháp tạo ra.

Ưu tiên biện pháp có thể giảm nhiều rủi ro cùng lúc. Ví dụ, tách quyền build và deploy vừa giảm khả năng credential bị lạm dụng, vừa giới hạn phạm vi ảnh hưởng khi runner build bị xâm nhập. Runner tạm thời giúp giảm nguy cơ tồn dư dữ liệu giữa job. Xác minh provenance ở điểm deploy bảo vệ mọi artifact đi qua cùng cơ chế tiêu thụ.

Không nên coi việc mua hoặc bật công cụ là kết quả cuối cùng. Biện pháp chỉ được xem là có hiệu lực khi đã cấu hình đúng, được áp dụng vào đường phát hành thực tế và có bằng chứng cho thấy hành vi không được phép bị chặn hoặc phát hiện.

## 9. Đánh giá hiệu quả và thứ tự triển khai biện pháp

Có thể tổ chức công việc thành ba nhịp:

**Xử lý ngay:** dùng cho credential bị lộ, job không tin cậy có secret phát hành, quyền deploy quá rộng, artifact có thể bị thay thế mà không xác minh hoặc dấu hiệu xâm nhập. Biện pháp tạm thời có thể là thu hồi token, tắt job nguy hiểm, khóa quyền publish hoặc yêu cầu phê duyệt bổ sung. Sau đó cần triển khai sửa chữa bền vững.

**Giảm rủi ro trong ngắn hạn:** xử lý các cấu hình yếu có phạm vi đáng kể như runner dùng chung, dependency không pin, workflow template thiếu review, quyền ghi registry quá rộng hoặc thiếu gate quan trọng. Mỗi việc cần có chủ sở hữu, thời hạn và tiêu chí xác minh.

**Cải thiện theo kế hoạch:** nâng cấp khả năng đo lường, tự động hóa audit, chuẩn hóa provenance, mở rộng SBOM, cải thiện kiểm thử khôi phục và loại bỏ các ngoại lệ cũ. Những việc này vẫn cần thời hạn và người chịu trách nhiệm, dù không phải lúc nào cũng chặn phát hành ngay lập tức.

Thứ tự thực hiện nên tính đến phụ thuộc kỹ thuật. Ví dụ, muốn bắt buộc xác minh provenance trước deploy thì trước đó phải có builder tạo provenance đáng tin, danh tính ký được quản lý và chính sách xác minh được triển khai. Có thể triển khai theo giai đoạn: tạo bằng chứng, xác minh ở chế độ quan sát, xử lý sai lệch, rồi mới chuyển sang chế độ chặn.

Một kế hoạch hành động có thể có các trường:

| Trường | Nội dung |
|---|---|
| ID rủi ro | Mã liên kết với kịch bản đe dọa |
| Điểm trước kiểm soát | I, L, E và lý do |
| Biện pháp | Thay đổi cấu hình, quy trình hoặc công cụ cụ thể |
| Chủ sở hữu | Nhóm hoặc vai trò chịu trách nhiệm |
| Hạn hoàn thành | Ngày mục tiêu và mốc trung gian |
| Phụ thuộc | Quyền, dịch vụ, nền tảng hoặc thay đổi cần có trước |
| Bằng chứng hoàn thành | Log, cấu hình, kết quả kiểm thử hoặc báo cáo xác minh |
| Rủi ro còn lại | Điểm và lý do sau khi biện pháp hoạt động |
| Quyết định | Giảm thiểu tiếp, chấp nhận có thời hạn, chuyển giao hoặc tránh rủi ro |

## 10. Đánh giá rủi ro trước và sau kiểm soát

Cần phân biệt rủi ro vốn có (inherent risk) với rủi ro còn lại (residual risk).

- **Rủi ro vốn có** là mức rủi ro trước khi tính đến các kiểm soát cụ thể đang được đánh giá.
- **Rủi ro còn lại** là mức rủi ro sau khi tính đến những kiểm soát đã triển khai và có bằng chứng hoạt động.

Không được trừ điểm chỉ vì một kiểm soát đã được ghi trong tài liệu hoặc có tính năng trong nền tảng. Hãy kiểm tra cấu hình hiệu lực và thử nghiệm. Ví dụ, nếu workflow khai báo quyền đọc nhưng một token bên ngoài vẫn được truyền vào job, quyền thực tế có thể rộng hơn dự kiến. Nếu provenance được tạo nhưng bước deploy không xác minh, kiểm soát đó không giảm đáng kể rủi ro triển khai artifact giả mạo.

Một cách đánh giá sau kiểm soát:

1. Xác định đường tấn công ban đầu và điểm yếu chính.
2. Xác nhận biện pháp đã được triển khai tại đúng thành phần.
3. Kiểm thử điều kiện thành công của kịch bản trước đây.
4. Ghi lại kết quả chặn, cảnh báo hoặc giới hạn tác động.
5. Chấm lại khả năng xảy ra, tác động và phạm vi dựa trên kết quả.
6. Ghi rõ giới hạn và giả định còn tồn tại.

Ví dụ, sau khi tách token publish khỏi job test, khả năng xảy ra của kịch bản lấy token qua pull request có thể giảm mạnh. Tuy nhiên, nếu job publish vẫn dùng token có quyền ghi toàn bộ registry, tác động và phạm vi của một sự cố ở job publish vẫn cao. Rủi ro còn lại phải phản ánh cả hai thực tế.

## 11. Quyết định chấp nhận rủi ro

Không phải mọi rủi ro đều có thể loại bỏ hoàn toàn. Chấp nhận rủi ro là quyết định có thẩm quyền, có thời hạn và dựa trên thông tin đầy đủ. Nó không phải cách bỏ qua phát hiện hoặc để backlog tồn tại vô hạn.

Một quyết định chấp nhận cần ghi:

- Kịch bản và tài sản liên quan.
- Điểm rủi ro còn lại và mức độ không chắc chắn.
- Lý do chưa thể hoặc chưa cần triển khai biện pháp bổ sung.
- Biện pháp bù trừ đang hoạt động.
- Chủ sở hữu có thẩm quyền chấp nhận.
- Ngày hết hạn hoặc thời điểm xem xét lại.
- Điều kiện khiến quyết định phải được mở lại, chẳng hạn thay đổi kiến trúc hoặc xuất hiện khai thác thực tế.

Rủi ro liên quan đến secret production, khóa ký, quyền quản trị hoặc khả năng phát hành artifact trái phép cần được chuyển đến người có thẩm quyền phù hợp. Nhóm triển khai kiểm soát không nên tự chấp nhận rủi ro vượt quá thẩm quyền của mình.

Có thể chọn tránh rủi ro bằng cách bỏ một luồng hoặc integration không cần thiết; giảm thiểu bằng kiểm soát; chuyển giao một phần bằng hợp đồng hoặc dịch vụ phù hợp; hoặc chấp nhận phần rủi ro còn lại theo quy trình. Chuyển giao không loại bỏ trách nhiệm đánh giá cấu hình và quyền của tổ chức.

## 12. Đưa phạm vi phơi nhiễm vào quyết định ưu tiên

Một sai lầm thường gặp là chỉ nhìn vào độ nghiêm trọng của một thành phần mà bỏ qua cách thành phần đó được tái sử dụng. Trong CI/CD, một template workflow, action nội bộ, runner pool, token hoặc registry dùng chung có thể làm một thay đổi nhỏ ảnh hưởng đến nhiều dự án.

Khi đánh giá phạm vi phơi nhiễm, cần lập bản đồ:

- Những repository nào sử dụng workflow hoặc action chung?
- Những job nào dùng chung runner, cache hoặc network segment?
- Credential nào có quyền trên nhiều repository hoặc tài khoản cloud?
- Registry nào được nhiều dịch vụ tiêu thụ?
- Artifact nào được triển khai vào nhiều môi trường?
- Danh tính nào có thể ký hoặc phê duyệt cho nhiều loại artifact?
- Audit và cảnh báo có bao phủ tất cả các điểm phát hành không?

Ưu tiên xử lý các điểm tập trung quyền có thể tạo ra tác động dây chuyền. Ví dụ, một role OIDC được nhiều workflow dùng chung có thể là rủi ro lớn hơn nhiều role riêng biệt có cùng quyền nhưng bị giới hạn theo repository và môi trường. Một action được tái sử dụng rộng cần quy trình review, pin phiên bản và giám sát thay đổi nghiêm ngặt hơn.

Có thể dùng đồ thị phụ thuộc để nhận diện thành phần có mức ảnh hưởng cao: nút đại diện repository, workflow, runner, credential, registry và môi trường; cạnh thể hiện luồng dữ liệu, quyền hoặc phụ thuộc. Nút có nhiều đường kết nối nhạy cảm cần được xem xét ưu tiên, đặc biệt khi có quyền ghi hoặc quyền triển khai.

## 13. Theo dõi chỉ số để biết việc ưu tiên có hiệu quả

Chỉ số cần đo cả tiến độ xử lý và mức giảm rủi ro. Một số chỉ số hữu ích:

- Số rủi ro rất cao chưa có biện pháp hạn chế tạm thời.
- Thời gian từ phát hiện credential có nguy cơ đến thu hồi hoặc giới hạn quyền.
- Tỷ lệ job xử lý mã không tin cậy không có secret và quyền publish/deploy.
- Tỷ lệ runner đáp ứng chính sách cô lập, vòng đời và cập nhật.
- Tỷ lệ dependency/action được pin hoặc xác minh theo chính sách.
- Tỷ lệ artifact phát hành có SBOM, provenance và chữ ký hợp lệ.
- Tỷ lệ lần deploy xác minh digest, builder và provenance trước khi chạy.
- Số ngoại lệ quá hạn hoặc không có chủ sở hữu.
- Tỷ lệ biện pháp đã hoàn thành có bằng chứng kiểm thử.
- Mức giảm của rủi ro còn lại sau mỗi đợt triển khai kiểm soát.

Không nên tối ưu một chỉ số đơn lẻ. Ví dụ, giảm số phát hiện bằng cách tắt scanner sẽ làm báo cáo đẹp hơn nhưng không giảm rủi ro. Tỷ lệ ký artifact cao không chứng minh nguồn gốc đáng tin nếu signer không được kiểm soát. Số lượng ticket đóng không cho biết biện pháp đã chặn được đường tấn công hay chưa.

Hãy xem xét xu hướng qua nhiều chu kỳ, phân tích các rủi ro tái xuất hiện và kiểm tra ngẫu nhiên một số artifact hoặc lần triển khai để xác nhận bằng chứng khớp với thực tế.

## 14. Quy trình ưu tiên từ phát hiện đến xác minh

Một quy trình vận hành có thể gồm:

1. **Ghi nhận kịch bản:** mô tả điểm vào, đối thủ, quyền, tài sản và hậu quả.
2. **Thu thập bằng chứng:** cấu hình workflow, quyền token, log runner, dependency, registry, provenance và audit.
3. **Chấm ba yếu tố:** tác động, khả năng xảy ra và phạm vi phơi nhiễm; ghi độ tin cậy.
4. **Áp dụng quy tắc nâng ưu tiên:** xem xét khai thác đang diễn ra, credential nhạy cảm, quyền quản trị và đường phát hành.
5. **Chọn biện pháp:** xác định điểm yếu cần đóng và biện pháp phòng ngừa, phát hiện, giới hạn hoặc khôi phục.
6. **Lập kế hoạch:** gán chủ sở hữu, hạn hoàn thành, phụ thuộc và điều kiện chấp nhận.
7. **Triển khai và kiểm thử:** kiểm tra cấu hình hiệu lực, thử kịch bản và ghi lại kết quả.
8. **Chấm rủi ro còn lại:** cập nhật điểm và giới hạn sau kiểm soát.
9. **Theo dõi và xem xét lại:** mở lại đánh giá khi có thay đổi hoặc bằng chứng mới.

Luồng này có thể thể hiện như sau:

~~~mermaid
flowchart TD
    A["Ghi nhận kịch bản đe dọa"] --> B["Thu thập bằng chứng"]
    B --> C["Đánh giá tác động, khả năng, phơi nhiễm"]
    C --> D{"Có điều kiện nâng ưu tiên?"}
    D -->|Có| E["Hạn chế rủi ro ngay"]
    D -->|Không| F["Xếp thứ tự theo mức rủi ro"]
    E --> G["Chọn biện pháp và chủ sở hữu"]
    F --> G
    G --> H["Triển khai kiểm soát"]
    H --> I["Kiểm thử và xác minh"]
    I --> J["Đánh giá rủi ro còn lại"]
    J --> K["Theo dõi và rà soát lại"]
~~~

Khi sự cố đang diễn ra, không cần chờ hoàn tất toàn bộ bảng điểm mới hành động. Hãy áp dụng biện pháp hạn chế an toàn, bảo toàn bằng chứng và kích hoạt quy trình ứng phó. Việc chấm điểm đầy đủ có thể tiếp tục sau khi tình trạng khẩn cấp được kiểm soát.

## 15. Mẫu bảng đánh giá và kế hoạch xử lý

Có thể dùng mẫu sau cho mỗi kịch bản:

~~~text
ID rủi ro:
Tên kịch bản:
Repository / workflow / môi trường:
Tài sản:
Điểm vào và ranh giới tin cậy:
Đối thủ và năng lực:
Điều kiện tiên quyết:
Bằng chứng hiện có:

Tác động (I: 1-5):
Lý do:
Khả năng xảy ra (L: 1-5):
Lý do:
Phạm vi phơi nhiễm (E: 1-5):
Lý do:
Điểm R = I x L x E:
Mức ưu tiên:
Độ tin cậy của đánh giá:

Điều kiện nâng ưu tiên:
Biện pháp hạn chế tức thời:
Biện pháp dài hạn:
Chủ sở hữu:
Hạn hoàn thành:
Phụ thuộc:
Bằng chứng hoàn thành:
Kết quả kiểm thử:

Rủi ro còn lại:
Quyết định xử lý:
Người phê duyệt:
Ngày xem xét lại:
~~~

Một bảng tổng hợp có thể giúp nhóm so sánh các kịch bản:

| ID | Kịch bản | I | L | E | R | Chủ sở hữu | Hạn | Trạng thái |
|---|---|---:|---:|---:|---:|---|---|---|
| PIPE-01 | Job không tin cậy tiếp cận secret | 5 | 4 | 5 | 100 | Platform Security | Khẩn cấp | Cần hạn chế |
| PIPE-02 | Token publish dùng chung quá rộng | 5 | 3 | 4 | 60 | CI/CD Platform | Theo kế hoạch ưu tiên | Đang xử lý |
| PIPE-03 | Thiếu xác minh provenance khi deploy | 5 | 3 | 5 | 75 | Release Engineering | Theo kế hoạch ưu tiên | Cần triển khai gate |

Các ID và điểm trong bảng chỉ là ví dụ. Khi sử dụng, phải thay bằng dữ liệu của hệ thống thực tế và liên kết đến bằng chứng, ticket hoặc hồ sơ chấp nhận rủi ro tương ứng.

## 16. Những sai lầm thường gặp khi ưu tiên biện pháp

- **Chỉ dùng điểm CVSS:** bỏ qua quyền, khả năng tiếp cận, vai trò của thành phần và phạm vi ảnh hưởng trong pipeline.
- **Đánh giá tác động mà không xét đường tấn công:** giả định mọi lỗ hổng đều có thể dẫn đến production.
- **Bỏ qua phạm vi dùng chung:** không nhận ra workflow, runner, token hoặc registry được nhiều dự án sử dụng.
- **Tính lặp một yếu tố:** vừa cộng phạm vi vào tác động, vừa cộng lại như thể đó là hậu quả độc lập.
- **Chấm điểm khi thiếu bằng chứng:** biến điều chưa biết thành mức rủi ro thấp để dễ đóng đánh giá.
- **Chọn biện pháp theo mức độ phổ biến của công cụ:** mua scanner mới trong khi quyền job hoặc credential vẫn quá rộng.
- **Đóng ticket khi mới bật tính năng:** không xác minh biện pháp hoạt động trên đường phát hành thật.
- **Không phân biệt rủi ro vốn có và rủi ro còn lại:** giảm điểm trước khi kiểm soát được triển khai và kiểm thử.
- **Chấp nhận rủi ro không thời hạn:** không có người chịu trách nhiệm, ngày hết hạn hoặc điều kiện mở lại.
- **Không cập nhật khi hệ thống thay đổi:** điểm ưu tiên không còn phản ánh quyền, repository và môi trường hiện tại.

## 17. Tiêu chí hoàn thành một vòng ưu tiên

Một vòng ưu tiên có thể xem là đủ cơ sở để điều phối triển khai khi:

1. Các kịch bản đe dọa có mô tả điểm vào, tài sản, quyền và hậu quả.
2. Tác động, khả năng xảy ra và phạm vi phơi nhiễm được đánh giá riêng, có lý do.
3. Các giả định và khoảng trống bằng chứng được ghi nhận.
4. Quy tắc nâng ưu tiên cho tình huống nghiêm trọng được áp dụng.
5. Biện pháp được chọn gắn với đường tấn công và mức giảm rủi ro mong muốn.
6. Mỗi công việc có chủ sở hữu, hạn, phụ thuộc và bằng chứng hoàn thành.
7. Rủi ro còn lại được đánh giá sau khi kiểm soát hoạt động và được người có thẩm quyền xử lý.
8. Có chu kỳ hoặc sự kiện cụ thể để đánh giá lại.

Nếu điểm số không phản ánh được mức độ nghiêm trọng, hãy ghi nhận lý do và quyết định nâng ưu tiên. Mục đích của phương pháp là hỗ trợ quyết định nhất quán, không ép mọi tình huống vào một con số duy nhất.

## 18. Khung và tài liệu tham chiếu

Các tài liệu sau có thể hỗ trợ việc đánh giá và ưu tiên rủi ro:

- **NIST SP 800-30 Rev. 1, Guide for Conducting Risk Assessments:** hướng dẫn đánh giá rủi ro hệ thống thông tin.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành phát triển phần mềm an toàn trong vòng đời.
- **OWASP Risk Rating Methodology:** cách đánh giá rủi ro dựa trên khả năng xảy ra và tác động.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro và biện pháp kiểm soát đặc thù của pipeline CI/CD.
- **SLSA:** mô hình tăng cường bảo đảm cho quy trình build và nguồn gốc artifact.
- **in-toto:** mô hình mô tả và xác minh các bước trong chuỗi cung ứng phần mềm.

Các khung tham chiếu cung cấp phương pháp và ngôn ngữ chung. Tổ chức cần hiệu chỉnh thang điểm, ngưỡng ưu tiên và quy tắc chấp nhận theo kiến trúc, tài sản, yêu cầu tuân thủ và khẩu vị rủi ro của mình. Mọi quyết định cuối cùng phải có chủ sở hữu, căn cứ và bằng chứng vận hành.
