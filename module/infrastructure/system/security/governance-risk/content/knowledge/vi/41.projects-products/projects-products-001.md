# Project risk governance

Project risk governance (quản trị rủi ro dự án) là hệ thống vai trò, thẩm quyền, nguyên tắc, quy trình và cơ chế giám sát giúp tổ chức nhận diện, đánh giá, xử lý và theo dõi rủi ro trong suốt vòng đời dự án. Với sản phẩm số, phạm vi quản trị còn kéo dài qua các giai đoạn hình thành ý tưởng, thiết kế, phát triển, phát hành, vận hành, thay đổi và ngừng cung cấp sản phẩm.

Quản trị rủi ro dự án bảo đảm các quyết định về phạm vi, ngân sách, tiến độ, kiến trúc, dữ liệu, nhà cung cấp và phát hành được xem xét cùng với tác động đến an toàn thông tin, quyền riêng tư, tuân thủ, tính liên tục và mục tiêu kinh doanh. Rủi ro không chỉ thuộc về nhóm dự án hoặc nhóm an toàn thông tin. Người bảo trợ, chủ sở hữu sản phẩm, quản lý dự án, chủ sở hữu rủi ro, kiến trúc sư, đội phát triển, vận hành, GRC và nhà cung cấp đều có trách nhiệm phù hợp.

Trong module **SECURITY_GOVERNANCE_RISK**, project risk governance kết nối quản trị doanh nghiệp với công việc triển khai cụ thể. Tổ chức cần chuyển khẩu vị rủi ro thành tiêu chí quyết định, gắn từng rủi ro với chủ sở hữu và biện pháp xử lý, lưu bằng chứng, theo dõi rủi ro còn lại và bảo đảm các quyết định chấp nhận rủi ro được phê duyệt đúng thẩm quyền. Cách tiếp cận này giúp dự án tạo ra sản phẩm đáp ứng mục tiêu kinh doanh mà vẫn quản lý được rủi ro về dữ liệu, hệ thống, mạng, con người, nhà cung cấp và hoạt động.

## 1. Project risk governance là gì?

Project risk governance là cách tổ chức giám sát và ra quyết định đối với rủi ro có thể ảnh hưởng đến mục tiêu dự án hoặc sản phẩm. Nó xác định:

- ai chịu trách nhiệm quản lý dự án và sản phẩm;
- ai sở hữu từng rủi ro và kiểm soát;
- ai có thẩm quyền quyết định ngân sách, phạm vi, phát hành và chấp nhận rủi ro;
- tiêu chí nào được dùng để đánh giá mức độ rủi ro;
- rủi ro nào phải được báo cáo hoặc escalated;
- khi nào dự án được phép đi qua một cổng quyết định;
- bằng chứng nào cần lưu để chứng minh quyết định và kiểm soát;
- cách theo dõi hành động, ngoại lệ và rủi ro còn lại.

Governance trả lời câu hỏi “ai quyết định, theo nguyên tắc nào và chịu trách nhiệm đến đâu?”. Risk management trả lời “điều gì có thể xảy ra, mức độ ra sao và cần xử lý thế nào?”. Hai hoạt động phải kết hợp. Nếu chỉ có quy trình đánh giá rủi ro mà không có thẩm quyền và cơ chế giám sát, các hành động có thể bị trì hoãn hoặc không được thực hiện. Nếu chỉ có hội đồng phê duyệt mà thiếu thông tin rủi ro đáng tin cậy, quyết định sẽ thiếu căn cứ.

### 1.1. Phân biệt rủi ro dự án và rủi ro sản phẩm

| Góc nhìn | Project risk | Product risk |
|---|---|---|
| Đối tượng | Nỗ lực có thời hạn để tạo ra kết quả cụ thể | Sản phẩm/dịch vụ trong toàn bộ vòng đời |
| Mục tiêu | Đạt phạm vi, tiến độ, ngân sách, chất lượng và lợi ích | Duy trì giá trị, an toàn, tuân thủ, trải nghiệm và khả năng vận hành |
| Thời gian | Thường tập trung từ khởi động đến bàn giao/đóng dự án | Bắt đầu từ ý tưởng và tiếp tục trong vận hành, thay đổi, ngừng sản phẩm |
| Rủi ro điển hình | Trễ tiến độ, vượt ngân sách, thiếu nguồn lực, thay đổi phạm vi, tích hợp thất bại | Lộ dữ liệu, lỗ hổng, gian lận, gián đoạn dịch vụ, lỗi sản phẩm, phụ thuộc nhà cung cấp |
| Người chịu trách nhiệm | Sponsor, project manager, workstream owner, risk owner | Product owner, service owner, business owner, risk owner |
| Kết quả quản trị | Quyết định tiếp tục, điều chỉnh, tạm dừng hoặc đóng dự án | Quyết định phát hành, thay đổi, hạn chế, duy trì hoặc ngừng sản phẩm |

Một dự án có thể kết thúc khi sản phẩm được bàn giao, nhưng rủi ro sản phẩm vẫn tồn tại. Vì vậy, phải chuyển giao risk register, kiểm soát, ngoại lệ, nghĩa vụ và kế hoạch xử lý sang chủ sở hữu vận hành/sản phẩm.

### 1.2. Phạm vi rủi ro

Quản trị dự án trong module này xem xét rủi ro liên quan đến:

- mục tiêu kinh doanh, chiến lược và lợi ích kỳ vọng;
- phạm vi, tiến độ, chi phí, nguồn lực và chất lượng;
- kiến trúc, công nghệ, tích hợp và dữ liệu;
- an toàn thông tin và quyền riêng tư;
- nghĩa vụ pháp lý, quy định, giấy phép và hợp đồng;
- nhà cung cấp, nhà thầu phụ và chuỗi cung ứng;
- triển khai, vận hành, tính liên tục và phục hồi;
- con người, năng lực, thay đổi tổ chức và truyền thông;
- phụ thuộc, rủi ro tập trung và tác động dây chuyền.

## 2. Nguyên tắc quản trị rủi ro dự án

Một mô hình hiệu quả cần áp dụng các nguyên tắc sau:

1. **Gắn với mục tiêu:** đánh giá rủi ro theo ảnh hưởng đến kết quả kinh doanh và mục tiêu dự án, không chỉ theo danh sách kỹ thuật.
2. **Sớm và liên tục:** xem xét rủi ro từ lúc hình thành ý tưởng, cập nhật khi có thay đổi và duy trì sau khi bàn giao.
3. **Có chủ sở hữu:** mỗi rủi ro, hành động và quyết định cần có người chịu trách nhiệm.
4. **Tương xứng:** mức độ kiểm soát và giám sát tương ứng với mức trọng yếu, dữ liệu, dịch vụ và mức độ phơi nhiễm.
5. **Tích hợp vào quyết định:** rủi ro phải ảnh hưởng thực chất đến lựa chọn kiến trúc, ưu tiên, ngân sách, phát hành và vận hành.
6. **Dựa trên bằng chứng:** đánh giá và kết luận cần có dữ liệu, giả định và nguồn có thể truy vết.
7. **Minh bạch:** ghi nhận bất định, ngoại lệ, bất đồng và giới hạn.
8. **Có khả năng thích ứng:** phương pháp cần phù hợp với cách triển khai tuần tự, linh hoạt hoặc kết hợp.
9. **Không chuyển giao trách nhiệm bằng hợp đồng:** thuê ngoài hoạt động không đồng nghĩa tổ chức hết trách nhiệm quản lý rủi ro của mình.
10. **Học từ thực tế:** sự cố, near miss, kiểm thử, kiểm toán và phản hồi khách hàng phải cập nhật đánh giá rủi ro.

## 3. Cấu trúc quản trị và vai trò

Quản trị rủi ro dự án cần có các cấp ra quyết định rõ ràng. Cơ cấu có thể khác nhau giữa tổ chức nhỏ, chương trình lớn và doanh nghiệp có danh mục sản phẩm, nhưng trách nhiệm phải được phân định.

| Vai trò | Trách nhiệm chính |
|---|---|
| Board/Executive sponsor | Bảo đảm dự án phù hợp chiến lược, cấp nguồn lực, giám sát rủi ro trọng yếu và quyết định trong phạm vi thẩm quyền |
| Steering committee | Xem xét tiến độ, lợi ích, phụ thuộc, rủi ro, vấn đề và các quyết định vượt thẩm quyền dự án |
| Project manager | Điều phối kế hoạch, phụ thuộc, risk register, hành động, báo cáo và cổng quyết định |
| Product owner | Chịu trách nhiệm ưu tiên giá trị sản phẩm, yêu cầu và trade-off trong phạm vi được giao |
| Business owner | Sở hữu kết quả kinh doanh, quy trình nghiệp vụ và rủi ro nghiệp vụ |
| Risk owner | Đánh giá, quyết định xử lý và theo dõi một rủi ro cụ thể trong thẩm quyền |
| Control owner | Thiết kế/vận hành kiểm soát và cung cấp bằng chứng |
| CISO/security architect | Đưa ra yêu cầu, kiến trúc và đánh giá an toàn thông tin |
| Privacy/legal/compliance | Xác định nghĩa vụ, tư vấn áp dụng và giám sát tuân thủ |
| Solution/data architect | Xác định kiến trúc, luồng dữ liệu, phụ thuộc và rủi ro thiết kế |
| Engineering/QA/DevOps | Xây dựng, kiểm thử, triển khai và vận hành kiểm soát kỹ thuật |
| Operations/service owner | Tiếp nhận dịch vụ, quản lý vận hành, sự cố, phục hồi và rủi ro sau bàn giao |
| Procurement/vendor manager | Thẩm định, hợp đồng, giám sát và quản lý thay đổi nhà cung cấp |
| PMO/GRC | Cung cấp phương pháp, tổng hợp danh mục, tiêu chí, báo cáo và hỗ trợ giám sát |
| Internal audit | Đánh giá độc lập cách tổ chức quản trị dự án, rủi ro và kiểm soát |

### 3.1. Risk owner và project manager không phải một vai trò

Project manager điều phối công việc và bảo đảm rủi ro được ghi nhận, thảo luận và theo dõi. Risk owner chịu trách nhiệm đối với nội dung rủi ro, lựa chọn xử lý trong thẩm quyền và chấp nhận rủi ro còn lại nếu được phép. Một project manager có thể đồng thời là risk owner cho một số rủi ro, nhưng không nên mặc định họ sở hữu mọi rủi ro của dự án.

### 3.2. Mô hình Three Lines

Mô hình Three Lines giúp phân biệt quản lý trực tiếp với giám sát chuyên môn và bảo đảm độc lập:

- **First line:** đội dự án, product owner, business owner, kỹ thuật và vận hành trực tiếp sở hữu hoạt động, rủi ro và kiểm soát.
- **Second line:** GRC, risk management, CISO, privacy và compliance thiết lập phương pháp, tư vấn, giám sát và thách thức.
- **Third line:** internal audit đánh giá độc lập về quản trị, quản lý rủi ro và kiểm soát.

~~~mermaid
flowchart TB
    G[Hội đồng quản trị / Ban điều hành]
    S[Steering committee / Sponsor]
    F1[First line: Project, Product, Engineering, Operations]
    F2[Second line: GRC, CISO, Privacy, Compliance]
    F3[Third line: Internal audit]
    G --> S
    S --> F1
    F1 <-->|Tư vấn, giám sát, thách thức| F2
    F3 -.->|Bảo đảm độc lập| G
    F3 -.->|Đánh giá độc lập| F1
    F3 -.->|Đánh giá độc lập| F2
~~~

Internal audit không nên vận hành risk register, phê duyệt thiết kế hoặc nhận trách nhiệm quản lý kiểm soát rồi tự kiểm toán công việc đó.

### 3.3. RACI tham khảo

| Hoạt động | Sponsor/SteerCo | Project manager | Product/business owner | CISO/GRC/Legal | Control owner | Internal audit |
|---|---|---|---|---|---|---|
| Phê duyệt charter và mục tiêu | A | R | C | C | I | I |
| Xác định tiêu chí rủi ro | I | R | C | A | C | I |
| Nhận diện và ghi rủi ro | I | A/R | R | C | R | I |
| Thiết kế kiểm soát | I | C | A | C | R | I |
| Vận hành kiểm soát | I | C | A | C | R | I |
| Quyết định go/no-go | A | R | C | C | I | I |
| Chấp nhận residual risk | A theo thẩm quyền | C | R theo vai trò | C | C | I |
| Đánh giá độc lập | I | I | I | I | I | A/R |

RACI phải được điều chỉnh theo cơ cấu và ma trận thẩm quyền. Không dùng RACI để thay thế các nghĩa vụ pháp lý hoặc quyền phê duyệt chính thức.

## 4. Khung quản trị rủi ro dự án

Tổ chức nên có một bộ quy tắc chung, sau đó điều chỉnh theo quy mô và mức trọng yếu của từng dự án.

### 4.1. Project risk governance charter

Charter hoặc tài liệu quản trị dự án nên xác định:

- mục tiêu và kết quả kỳ vọng;
- phạm vi, ranh giới và giả định;
- sponsor, steering committee và người ra quyết định;
- project manager, product owner và các workstream owner;
- vai trò risk owner và control owner;
- tiêu chí đánh giá likelihood, impact và mức ưu tiên;
- risk appetite, tolerance và ngưỡng escalation;
- nhịp họp và báo cáo;
- cổng quyết định và điều kiện go/no-go;
- quy trình exception và risk acceptance;
- yêu cầu bằng chứng và lưu hồ sơ;
- cách chuyển giao rủi ro sang vận hành.

### 4.2. Chính sách và phương pháp

Phương pháp dự án cần nhất quán với ERM và chính sách an toàn thông tin của doanh nghiệp. Các yếu tố nên được chuẩn hóa:

- định nghĩa risk, issue, assumption, dependency và decision;
- cấu trúc câu mô tả rủi ro;
- thang likelihood và impact;
- cách xác định inherent và residual risk;
- cách đánh giá hiệu lực kiểm soát;
- tiêu chí ưu tiên và escalation;
- quyền chấp nhận và thời hạn;
- cách đóng rủi ro hoặc chuyển sang hoạt động vận hành.

### 4.3. Tiêu chí rủi ro và khẩu vị

Risk appetite là mức rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu. Tolerance là giới hạn biến động có thể chấp nhận quanh mục tiêu hoặc mức rủi ro. Project risk criteria cần chuyển các khái niệm này thành ngưỡng cụ thể.

Ví dụ:

- không chấp nhận phát hành khi còn lỗ hổng nghiêm trọng chưa có xử lý được phê duyệt;
- không đưa dữ liệu thật vào môi trường kiểm thử nếu chưa có căn cứ và kiểm soát phù hợp;
- không chấp nhận thiếu nghĩa vụ bắt buộc hoặc điều kiện giấy phép;
- mọi truy cập đặc quyền của nhà cung cấp phải có chủ sở hữu và cơ chế giám sát;
- dịch vụ trọng yếu phải chứng minh khả năng phục hồi theo mục tiêu được phê duyệt.

Đây là ví dụ về tiêu chí nội bộ. Tổ chức cần định nghĩa ngưỡng thực tế theo chính sách, nghĩa vụ và bối cảnh; không tự coi các ví dụ này là yêu cầu pháp luật phổ quát.

## 5. Nhận diện rủi ro trong dự án và sản phẩm

Rủi ro nên được nhận diện từ nhiều nguồn, không chỉ từ buổi workshop đầu dự án.

### 5.1. Nguồn nhận diện

- business case, mục tiêu và giả định;
- yêu cầu nghiệp vụ và backlog sản phẩm;
- kiến trúc, data flow và mô hình đe dọa;
- danh mục tài sản và phân loại dữ liệu;
- thiết kế tích hợp, API và giao diện;
- kế hoạch nguồn lực và năng lực;
- nhà cung cấp, hợp đồng và nhà thầu phụ;
- yêu cầu pháp lý, quy định và cam kết khách hàng;
- kết quả kiểm thử, quét lỗ hổng và review code;
- sự cố, near miss và bài học dự án trước;
- đánh giá tác động kinh doanh và kế hoạch phục hồi;
- thay đổi thị trường, công nghệ và mối đe dọa.

### 5.2. Cấu trúc câu rủi ro

Một mô tả rõ thường gồm:

**Do [nguyên nhân/điều kiện], có thể xảy ra [sự kiện], dẫn đến [hậu quả đối với mục tiêu].**

Ví dụ:

“Do dữ liệu khách hàng được đồng bộ sang môi trường kiểm thử mà chưa có quy trình che dữ liệu, thông tin cá nhân có thể bị truy cập bởi nhóm phát triển không thuộc phạm vi cần thiết, dẫn đến vi phạm nghĩa vụ bảo vệ dữ liệu và mất niềm tin khách hàng.”

Cấu trúc này giúp phân biệt nguyên nhân, sự kiện và hậu quả. Tránh mô tả như “rủi ro bảo mật” hoặc “có thể trễ tiến độ” mà không nêu vì sao, sự kiện nào và mục tiêu nào bị ảnh hưởng.

### 5.3. Nhóm rủi ro thường gặp

| Nhóm | Ví dụ |
|---|---|
| Strategic/business | Dự án không còn phù hợp chiến lược hoặc lợi ích không đạt |
| Scope/requirements | Yêu cầu không rõ, thay đổi liên tục hoặc bỏ sót yêu cầu trọng yếu |
| Schedule/dependency | Phụ thuộc bên ngoài trễ làm lỡ mốc phát hành |
| Cost/resources | Chi phí vượt ngân sách, thiếu kỹ năng hoặc nhân sự chủ chốt |
| Architecture/technology | Kiến trúc không đáp ứng tải, tích hợp lỗi hoặc công nghệ hết hỗ trợ |
| Cybersecurity | Lỗ hổng, truy cập trái phép, mã độc, cấu hình sai hoặc lộ bí mật |
| Privacy/data | Xử lý dữ liệu sai mục đích, thiếu cơ sở, lưu quá lâu hoặc chuyển dữ liệu không phù hợp |
| Compliance/legal | Không đáp ứng quy định, giấy phép, hợp đồng hoặc nghĩa vụ thông báo |
| Third-party | Nhà cung cấp không đáp ứng kiểm soát, mất khả năng hoạt động hoặc thay đổi nhà thầu phụ |
| Operational/resilience | Không có runbook, backup không phục hồi được hoặc giám sát thiếu |
| People/change | Người dùng không chấp nhận, thiếu đào tạo hoặc trách nhiệm không rõ |
| Fraud/abuse | Gian lận, lạm dụng chức năng, thao túng giao dịch hoặc tài khoản |
| Reputation/customer | Trải nghiệm kém, khiếu nại, mất niềm tin hoặc truyền thông tiêu cực |

### 5.4. Risk, issue, assumption và dependency

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk | Sự kiện bất định có thể ảnh hưởng mục tiêu | Nhà cung cấp có thể trễ cung cấp API |
| Issue | Vấn đề đã xảy ra và cần xử lý | API hiện tại đã trễ hai tuần |
| Assumption | Giả định đang được dùng để lập kế hoạch | Nhà cung cấp sẽ hỗ trợ kiểm thử từ ngày đã thống nhất |
| Dependency | Kết quả phụ thuộc vào một hoạt động hoặc bên khác | Kiểm thử tích hợp cần môi trường của đối tác |
| Decision | Quyết định đã được đưa ra | Dời phát hành để hoàn tất kiểm thử bảo mật |

Một risk có thể trở thành issue khi sự kiện xảy ra. Giữ các khái niệm riêng giúp báo cáo không nhầm lẫn giữa điều chưa chắc chắn và sự kiện đã hiện hữu.

## 6. Đánh giá và ưu tiên rủi ro

Đánh giá rủi ro cần kết hợp khả năng xảy ra, tác động, mức phơi nhiễm, hiệu lực kiểm soát và thời gian.

### 6.1. Inherent và residual risk

- **Inherent risk:** mức rủi ro trước khi tính đến kiểm soát.
- **Current risk:** mức rủi ro trong bối cảnh hiện tại, có xét các kiểm soát đang tồn tại và hoạt động.
- **Residual risk:** phần rủi ro còn lại sau khi áp dụng kiểm soát hoặc biện pháp xử lý.
- **Target risk:** mức rủi ro dự kiến sau khi hoàn thành các hành động đã lên kế hoạch.

Không nên coi việc có một kế hoạch khắc phục là bằng chứng residual risk đã giảm. Chỉ đánh giá lại khi kiểm soát được triển khai và có bằng chứng hiệu lực.

### 6.2. Likelihood và impact

Likelihood có thể xem xét:

- tần suất hoặc dữ liệu lịch sử;
- khả năng khai thác và mức độ phơi nhiễm;
- độ phức tạp và điều kiện cần;
- mức độ phụ thuộc vào bên thứ ba;
- thay đổi công nghệ và mối đe dọa;
- khả năng phát hiện và ngăn chặn.

Impact có thể xem xét:

- tài chính và chi phí khắc phục;
- khách hàng và trải nghiệm;
- bí mật, toàn vẹn và sẵn sàng của dữ liệu;
- vận hành và thời gian gián đoạn;
- pháp lý, quy định và hợp đồng;
- an toàn con người nếu liên quan;
- danh tiếng và mục tiêu chiến lược.

### 6.3. Ma trận định tính minh họa

| Likelihood \ Impact | Thấp | Trung bình | Cao | Rất cao |
|---|---|---|---|---|
| Rất thấp | Thấp | Thấp | Trung bình | Cao |
| Thấp | Thấp | Trung bình | Cao | Cao |
| Cao | Trung bình | Cao | Cao | Rất cao |
| Rất cao | Trung bình | Cao | Rất cao | Rất cao |

Ma trận chỉ là ví dụ. Tổ chức cần định nghĩa mô tả từng mức, ngưỡng, cách tổng hợp và hành động tương ứng. Với nghĩa vụ bắt buộc, mức ưu tiên xử lý không thể chỉ phụ thuộc vào điểm likelihood-impact.

### 6.4. Rủi ro tập trung và lan truyền

Một dự án có thể tạo thêm phụ thuộc vào nền tảng, nhà cung cấp, tài khoản, vùng hạ tầng hoặc dịch vụ dùng chung. Cần đánh giá:

- có bao nhiêu thành phần phụ thuộc vào cùng một điểm;
- nếu điểm đó lỗi, những dịch vụ nào bị ảnh hưởng;
- có đường lan truyền qua quyền, dữ liệu hoặc mạng không;
- dự phòng có độc lập với nguyên nhân lỗi chung không;
- có phương án thay thế và thời gian chuyển đổi không.

Rủi ro tập trung có thể không nổi bật khi đánh giá từng thành phần riêng lẻ, nhưng có thể trở nên trọng yếu khi tổng hợp ở cấp danh mục.

## 7. Quản lý risk register của dự án

Risk register là hồ sơ trung tâm để ghi nhận và theo dõi rủi ro. Nó phải hỗ trợ quyết định và hành động, không chỉ là bảng liệt kê.

### 7.1. Các trường dữ liệu nên có

| Trường | Nội dung |
|---|---|
| Risk ID | Mã định danh duy nhất |
| Risk statement | Nguyên nhân, sự kiện và hậu quả |
| Category | Nhóm rủi ro |
| Project/product | Dự án, sản phẩm hoặc dịch vụ liên quan |
| Asset/data/service | Tài sản, dữ liệu và dịch vụ bị ảnh hưởng |
| Risk owner | Người chịu trách nhiệm rủi ro |
| Control owner | Người chịu trách nhiệm kiểm soát |
| Inherent rating | Mức rủi ro vốn có |
| Existing controls | Kiểm soát hiện có |
| Control effectiveness | Đánh giá hiệu lực kiểm soát |
| Current/residual rating | Mức rủi ro hiện tại/còn lại |
| Appetite/tolerance | Ngưỡng chấp nhận áp dụng |
| Treatment | Avoid, reduce, transfer/share hoặc accept |
| Action/owner/due date | Hành động, người phụ trách và hạn |
| Trigger/KRI | Điều kiện hoặc chỉ số cần theo dõi |
| Dependency | Phụ thuộc nội bộ/bên ngoài |
| Evidence | Bằng chứng và vị trí lưu |
| Status | Trạng thái và ngày rà soát |
| Decision/reference | Quyết định, người phê duyệt và liên kết biên bản |

### 7.2. Trạng thái rủi ro

Có thể dùng các trạng thái:

- Identified: mới nhận diện;
- Assessed: đã đánh giá;
- Treatment planned: đã có kế hoạch;
- In progress: đang xử lý;
- Monitoring: đang theo dõi;
- Accepted: được chấp nhận theo thẩm quyền và điều kiện;
- Escalated: đã chuyển cấp quyết định;
- Closed: đã loại bỏ hoặc không còn áp dụng, có căn cứ;
- Transferred to operations: đã chuyển giao chủ sở hữu vận hành.

Không nên đóng rủi ro chỉ vì dự án kết thúc. Nếu rủi ro tiếp tục tồn tại trong sản phẩm, cần chuyển giao và xác nhận người tiếp nhận.

### 7.3. Liên kết với issue, decision và change log

Risk register nên liên kết với:

- issue log để theo dõi vấn đề đã xảy ra;
- decision log để lưu quyết định và căn cứ;
- change log để theo dõi thay đổi phạm vi, thiết kế và lịch;
- dependency register để theo dõi phụ thuộc;
- control/evidence register để chứng minh kiểm soát;
- project plan/backlog để gắn hành động vào công việc thực tế.

## 8. Tích hợp rủi ro vào vòng đời dự án và sản phẩm

Quản trị rủi ro cần được đưa vào từng giai đoạn và cổng quyết định. Nếu chỉ đánh giá trước ngày phát hành, nhiều vấn đề về kiến trúc, dữ liệu và nhà cung cấp có thể đã trở nên tốn kém để sửa.

~~~mermaid
flowchart LR
    A[Ý tưởng / Business case] --> B[Khởi động và lập kế hoạch]
    B --> C[Thiết kế / Architecture]
    C --> D[Phát triển / Tích hợp]
    D --> E[Kiểm thử / Security validation]
    E --> F[Go-live / Release]
    F --> G[Vận hành / Monitoring]
    G --> H[Thay đổi / Nâng cấp]
    H --> G
    G --> I[Ngừng sản phẩm / Exit]
~~~

### 8.1. Ý tưởng và business case

Ở giai đoạn đầu, cần xác định:

- mục tiêu, lợi ích và tiêu chí thành công;
- dữ liệu và nhóm người dùng dự kiến;
- dịch vụ, hệ thống và bên thứ ba cần sử dụng;
- nghĩa vụ pháp lý, hợp đồng và điều kiện giấy phép;
- tác động nếu sản phẩm bị lộ dữ liệu hoặc gián đoạn;
- mức độ trọng yếu và khẩu vị rủi ro;
- giả định và phụ thuộc quan trọng.

**Cổng quyết định:** có đủ cơ sở để đầu tư tiếp không? Rủi ro trọng yếu có người sở hữu và kế hoạch đánh giá không?

### 8.2. Khởi động và lập kế hoạch

Thiết lập charter, vai trò, risk criteria, kế hoạch bảo mật, kế hoạch dữ liệu, quản trị nhà cung cấp và nhịp báo cáo. Xác định nguồn lực cho kiểm thử, đánh giá độc lập, xử lý lỗ hổng và phục hồi.

**Cổng quyết định:** phạm vi, nguồn lực, thẩm quyền và trách nhiệm đã rõ chưa? Những phụ thuộc có thể ảnh hưởng đường găng đã được nhận diện chưa?

### 8.3. Thiết kế và kiến trúc

Thực hiện threat modeling, privacy impact screening, data-flow mapping, security architecture review và đánh giá phụ thuộc. Xác định ranh giới tin cậy, quyền truy cập, mã hóa, logging, phân đoạn và khả năng phục hồi.

**Cổng quyết định:** kiến trúc có đáp ứng yêu cầu bảo mật, dữ liệu và vận hành không? Rủi ro thiết kế còn lại có nằm trong giới hạn hoặc đã được đưa lên đúng cấp?

### 8.4. Phát triển và tích hợp

Tích hợp secure coding, review mã, quản lý bí mật, kiểm tra thư viện phụ thuộc, CI/CD, kiểm soát thay đổi và quyền truy cập môi trường. Theo dõi rủi ro do tích hợp API, dữ liệu, tài khoản dịch vụ và nhà cung cấp.

**Cổng quyết định:** các kiểm soát cần thiết đã được triển khai? Rủi ro từ thành phần bên ngoài và dữ liệu thử nghiệm đã được xử lý?

### 8.5. Kiểm thử và xác nhận

Thực hiện kiểm thử chức năng, hiệu năng, bảo mật, quyền riêng tư, khôi phục và nghiệm thu vận hành. Theo dõi lỗi, lỗ hổng, sai lệch và ngoại lệ; xác minh bằng chứng sửa lỗi.

**Cổng quyết định:** tiêu chí chấp nhận đã đạt? Có phát hiện nghiêm trọng chưa xử lý? Rủi ro còn lại có quyết định hợp lệ?

### 8.6. Go-live và phát hành

Kiểm tra readiness, quyền truy cập, logging, giám sát, runbook, backup, rollback, thông báo khách hàng và hỗ trợ. Đảm bảo người trực, đầu mối sự cố và nhà cung cấp sẵn sàng.

**Cổng quyết định:** có đủ bằng chứng để phát hành? Điều kiện go/no-go được đáp ứng? Người có thẩm quyền đã phê duyệt các ngoại lệ?

### 8.7. Vận hành và cải tiến

Theo dõi chỉ số, sự cố, thay đổi, lỗ hổng, năng lực nhà cung cấp, khiếu nại và rủi ro mới. Cập nhật risk register và đánh giá lại khi có trigger.

**Cổng quyết định:** sản phẩm tiếp tục hoạt động trong mức rủi ro cho phép? Có cần hạn chế chức năng, thay đổi kiến trúc hoặc tăng kiểm soát?

### 8.8. Ngừng sản phẩm và chuyển đổi

Lập kế hoạch hoàn trả/xóa dữ liệu, thu hồi quyền, kết thúc hợp đồng, chuyển giao dịch vụ, lưu hồ sơ bắt buộc và xử lý phụ thuộc. Xác minh các bản sao dữ liệu và quyền truy cập được xử lý đúng.

**Cổng quyết định:** đã hoàn tất nghĩa vụ với khách hàng, nhà cung cấp và cơ quan quản lý? Rủi ro còn lại sau khi ngừng dịch vụ có chủ sở hữu?

## 9. Stage gate và quyết định go/no-go

Stage gate là điểm kiểm tra chính thức trước khi dự án chuyển sang giai đoạn tiếp theo. Gate cần dựa trên tiêu chí được định nghĩa trước, không chỉ dựa vào cảm nhận rằng dự án đã gần hoàn thành.

### 9.1. Các nội dung cần xem xét

- mục tiêu và tiêu chí đầu ra của giai đoạn;
- rủi ro trọng yếu còn mở;
- kiểm soát bắt buộc đã triển khai;
- kết quả kiểm thử và phát hiện;
- nghĩa vụ pháp lý, hợp đồng và dữ liệu;
- phụ thuộc và sẵn sàng của nhà cung cấp;
- năng lực vận hành, giám sát và ứng cứu;
- kế hoạch rollback và phục hồi;
- quyết định ngoại lệ/risk acceptance;
- bằng chứng và người phê duyệt.

### 9.2. Kết quả gate

| Quyết định | Khi sử dụng | Hành động |
|---|---|---|
| Go | Tiêu chí đạt và rủi ro trong giới hạn | Chuyển giai đoạn |
| Conditional go | Còn điều kiện có thể kiểm soát và được phép | Ghi điều kiện, owner, deadline và trigger |
| Hold | Thiếu bằng chứng hoặc rủi ro cần xử lý trước | Tạm dừng chuyển giai đoạn |
| Rework | Thiết kế/kết quả chưa đáp ứng | Quay lại sửa và kiểm tra lại |
| No-go | Rủi ro hoặc điều kiện không thể chấp nhận | Không phát hành/không tiếp tục theo phương án hiện tại |
| Escalate | Vấn đề vượt thẩm quyền của hội đồng hiện tại | Chuyển cấp có thẩm quyền quyết định |

Không dùng conditional go để trì hoãn nghĩa vụ bắt buộc hoặc hợp thức hóa rủi ro vượt giới hạn. Điều kiện phải cụ thể, có người chịu trách nhiệm và có cách xác minh.

### 9.3. Ví dụ tiêu chí go-live

- kiểm soát định danh và quyền đặc quyền đã được kiểm tra;
- dữ liệu sản xuất và dữ liệu kiểm thử được tách biệt;
- lỗ hổng nghiêm trọng được xử lý hoặc có quyết định theo cơ chế hợp lệ;
- logging và cảnh báo trọng yếu đã hoạt động;
- backup và restore đã được kiểm thử;
- runbook và đầu mối ứng cứu đã được xác nhận;
- nhà cung cấp trọng yếu đáp ứng điều kiện hỗ trợ;
- nghĩa vụ thông báo và bảo vệ dữ liệu đã được xem xét;
- residual risk được ghi nhận và phê duyệt đúng thẩm quyền.

## 10. Tích hợp an toàn thông tin vào delivery lifecycle

Security không nên chỉ là một bước kiểm tra cuối dự án. Cần tích hợp kiểm soát vào quy trình thiết kế, phát triển, kiểm thử, triển khai và vận hành.

### 10.1. Security by design

Đưa yêu cầu bảo mật vào từ giai đoạn thiết kế:

- phân loại dữ liệu và xác định luồng dữ liệu;
- xác định threat model và trust boundary;
- thiết kế xác thực, phân quyền và quản lý đặc quyền;
- bảo vệ dữ liệu khi truyền và lưu;
- quản lý khóa, bí mật và chứng thư;
- phân đoạn mạng và giới hạn giao tiếp;
- thiết kế logging, monitoring và audit trail;
- xác định yêu cầu backup, restore và resilience;
- xem xét nhà cung cấp và thành phần phần mềm.

### 10.2. Secure SDLC và DevSecOps

Các hoạt động có thể tích hợp:

- kiểm tra mã nguồn tĩnh (SAST);
- kiểm tra thư viện và thành phần (SCA);
- kiểm tra cấu hình hạ tầng dưới dạng mã;
- kiểm tra bí mật trong repository;
- kiểm thử bảo mật ứng dụng (DAST);
- kiểm thử thủ công và penetration testing có ủy quyền;
- kiểm soát quyền trong CI/CD;
- ký và xác minh artifact;
- quản lý thay đổi, phê duyệt và rollback;
- theo dõi lỗ hổng sau phát hành.

Việc dùng công cụ không tự chứng minh sản phẩm an toàn. Cần xác định phạm vi, cấu hình, chất lượng kết quả, xử lý false positive, chủ sở hữu và thời hạn khắc phục.

### 10.3. Quản trị dữ liệu và quyền riêng tư

Với sản phẩm xử lý dữ liệu cá nhân hoặc dữ liệu nhạy cảm, cần:

- xác định mục đích và vai trò xử lý;
- giảm thiểu dữ liệu thu thập;
- xác định cơ sở và nghĩa vụ áp dụng;
- giới hạn quyền truy cập;
- kiểm soát chia sẻ và chuyển dữ liệu;
- xác định thời hạn lưu và xóa;
- đánh giá tác động khi cần;
- quản lý yêu cầu của chủ thể dữ liệu;
- bảo toàn bằng chứng và xử lý sự cố.

### 10.4. Kiểm soát môi trường

Môi trường development, test, staging và production cần có ranh giới, quyền và dữ liệu phù hợp. Dữ liệu thật không nên được sao chép sang môi trường ít kiểm soát nếu chưa có căn cứ và biện pháp bảo vệ thích hợp.

## 11. Quản lý thay đổi và quyết định trong dự án

Thay đổi phạm vi, kiến trúc, lịch, dữ liệu hoặc nhà cung cấp có thể làm thay đổi rủi ro. Quy trình change management cần yêu cầu đánh giá tác động trước khi phê duyệt.

### 11.1. Các loại thay đổi cần đánh giá

- thêm chức năng hoặc tích hợp mới;
- thay đổi luồng dữ liệu hoặc mục đích xử lý;
- thay đổi quyền, vai trò hoặc tài khoản;
- đổi nhà cung cấp hoặc nhà thầu phụ;
- chuyển vùng lưu trữ hoặc địa điểm xử lý;
- thay đổi kiến trúc, công nghệ hoặc nền tảng;
- thay đổi thời gian phát hành;
- giảm phạm vi kiểm thử hoặc bỏ một kiểm soát;
- thay đổi điều kiện hợp đồng hoặc SLA;
- thay đổi mục tiêu kinh doanh hoặc nhóm khách hàng.

### 11.2. Quy trình đánh giá thay đổi

~~~mermaid
flowchart TD
    A[Yêu cầu thay đổi] --> B[Phân loại và xác định phạm vi]
    B --> C[Đánh giá tác động kinh doanh, bảo mật, privacy, compliance]
    C --> D[Cập nhật risk register và dependency]
    D --> E[Xác định kiểm soát và kế hoạch kiểm thử]
    E --> F[Phê duyệt theo thẩm quyền]
    F --> G[Triển khai và ghi bằng chứng]
    G --> H[Kiểm tra sau thay đổi]
    H --> I[Cập nhật tài liệu và risk owner]
~~~

### 11.3. Decision log

Với quyết định trọng yếu, cần ghi:

- Decision ID và ngày;
- bối cảnh, vấn đề và lựa chọn;
- thông tin rủi ro và giả định;
- phương án được chọn và lý do;
- phương án bị loại và trade-off;
- người đề xuất, người phê duyệt;
- điều kiện, thời hạn và trigger rà soát;
- liên kết tới risk register và bằng chứng.

Decision log giúp tổ chức giải thích vì sao một phương án được chọn, ai có thẩm quyền và những rủi ro nào đã được cân nhắc.

## 12. Risk treatment và risk acceptance trong dự án

Sau khi đánh giá, risk owner cần lựa chọn cách xử lý phù hợp:

- **Avoid:** thay đổi hoặc dừng hoạt động để tránh rủi ro;
- **Reduce:** giảm likelihood hoặc impact bằng kiểm soát;
- **Transfer/share:** phân chia một phần rủi ro qua hợp đồng, bảo hiểm hoặc cơ chế khác, nhưng không loại bỏ toàn bộ trách nhiệm;
- **Accept:** chấp nhận residual risk theo đúng thẩm quyền và điều kiện.

### 12.1. Kế hoạch treatment

Mỗi hành động nên có:

- rủi ro và mục tiêu cần đạt;
- biện pháp cụ thể;
- control owner và người thực hiện;
- ngân sách, nguồn lực và phụ thuộc;
- ngày bắt đầu và hạn hoàn thành;
- tiêu chí thành công;
- bằng chứng cần thu thập;
- residual risk dự kiến;
- cách theo dõi và escalation.

### 12.2. Điều kiện risk acceptance

Một quyết định acceptance nên thể hiện:

- kịch bản rủi ro và phạm vi;
- mức inherent/current/residual risk;
- lý do chấp nhận và phương án đã cân nhắc;
- tác động đến appetite và tolerance;
- nghĩa vụ pháp lý, hợp đồng và giấy phép;
- kiểm soát bù đắp;
- risk owner và người phê duyệt;
- thời hạn, trigger và ngày rà soát;
- chỉ số giám sát;
- kế hoạch nếu rủi ro tăng hoặc điều kiện thay đổi.

### 12.3. Giới hạn của risk acceptance

Risk acceptance không phải công cụ để bỏ qua nghĩa vụ bắt buộc, che giấu thiếu sót hoặc thay thế hành động khắc phục cần thiết. Nếu rủi ro vượt appetite, người phê duyệt phải có thẩm quyền phù hợp hoặc chuyển cấp. Dự án không được tự quyết định vượt qua điều kiện pháp lý hoặc cổng bắt buộc.

### 12.4. Rủi ro tạm thời trong thời gian triển khai

Khi biện pháp lâu dài chưa hoàn thành, có thể cần kiểm soát tạm thời như giới hạn chức năng, tăng giám sát, giảm quyền, yêu cầu phê duyệt kép hoặc giới hạn nhóm người dùng. Biện pháp tạm thời phải có owner, ngày hết hạn và điều kiện thu hồi.

## 13. Quản lý nhà cung cấp và phụ thuộc dự án

Dự án và sản phẩm thường phụ thuộc vào nhà cung cấp phần mềm, cloud, dịch vụ định danh, API, dữ liệu, tư vấn, kiểm thử hoặc vận hành. Rủi ro nhà cung cấp cần được đánh giá trước khi lựa chọn và tiếp tục giám sát trong vòng đời.

### 13.1. Thẩm định trước khi sử dụng

Đánh giá có thể xem xét:

- mức trọng yếu của dịch vụ;
- dữ liệu và quyền truy cập;
- năng lực tài chính và vận hành;
- kiểm soát an toàn thông tin và quyền riêng tư;
- báo cáo assurance/chứng nhận;
- vị trí xử lý dữ liệu;
- nhà thầu phụ và phụ thuộc;
- SLA, hỗ trợ và thông báo sự cố;
- khả năng phục hồi và phương án thoát;
- quyền kiểm toán và quyền nhận bằng chứng.

### 13.2. Hợp đồng và trách nhiệm

Hợp đồng cần làm rõ:

- dịch vụ và phạm vi;
- nghĩa vụ bảo mật, dữ liệu và quyền truy cập;
- kiểm soát an toàn thông tin;
- thông báo và phối hợp sự cố;
- quyền kiểm toán và cung cấp bằng chứng;
- nhà thầu phụ và thay đổi;
- SLA, hỗ trợ và khôi phục;
- hoàn trả/xóa dữ liệu;
- trách nhiệm khi vi phạm;
- chuyển đổi và chấm dứt.

### 13.3. Theo dõi phụ thuộc

Project manager và product owner cần biết phụ thuộc nào nằm trên đường găng, ai cung cấp, có phương án thay thế không và điều kiện nào khiến phụ thuộc trở thành rủi ro. Một dịch vụ bên ngoài có thể ảnh hưởng đồng thời nhiều workstream hoặc nhiều sản phẩm.

## 14. Quản lý rủi ro theo phương pháp triển khai

Phương pháp tuần tự (waterfall), linh hoạt (agile) hoặc kết hợp đều cần quản trị rủi ro. Cách ghi nhận và nhịp xem xét có thể khác nhau.

### 14.1. Waterfall

Trong mô hình tuần tự, rủi ro có thể được xem xét tại các phase gate như yêu cầu, thiết kế, xây dựng, kiểm thử và phát hành. Cần tránh giả định rằng phê duyệt một giai đoạn sẽ giữ nguyên hiệu lực khi yêu cầu hoặc kiến trúc thay đổi.

### 14.2. Agile

Trong agile, rủi ro có thể được tích hợp vào:

- refinement và acceptance criteria;
- sprint planning;
- daily coordination khi có blocker;
- sprint review;
- retrospective;
- backlog và release planning;
- security/privacy review theo thay đổi.

Các rủi ro lớn vẫn cần được theo dõi ở cấp chương trình hoặc sản phẩm, không nên biến mất trong các task nhỏ của sprint.

### 14.3. DevSecOps và delivery liên tục

Với triển khai thường xuyên, cần dùng kiểm soát tự động, policy-as-code, pipeline gate, telemetry và cơ chế rollback. Các thay đổi vượt ngưỡng hoặc tác động đến dữ liệu/kiến trúc trọng yếu vẫn cần đánh giá và phê duyệt thích hợp.

### 14.4. Không đồng nhất tốc độ với chấp nhận rủi ro

Tổ chức có thể tối ưu quy trình để phát hành nhanh nhưng vẫn phải xác định kiểm soát tối thiểu, ngưỡng dừng, bằng chứng và trách nhiệm. Một gate tự động chỉ có giá trị nếu quy tắc đúng, nguồn dữ liệu đáng tin và kết quả được giám sát.

## 15. Chỉ số và báo cáo quản trị dự án

Chỉ số cần giúp người ra quyết định thấy được rủi ro, xu hướng và hành động. Không nên chỉ báo cáo số lượng rủi ro mở.

| Nhóm | Chỉ số ví dụ | Cách sử dụng |
|---|---|---|
| Exposure | Số rủi ro cao/rất cao còn mở | Theo dõi mức phơi nhiễm |
| Treatment | Tỷ lệ hành động đúng hạn | Đánh giá tiến độ xử lý |
| Residual risk | Số rủi ro còn lại vượt appetite | Escalation và quyết định |
| Security | Lỗ hổng theo mức độ và tuổi tồn tại | Ưu tiên khắc phục |
| Delivery | Số blocker và phụ thuộc trễ | Đánh giá tác động tiến độ |
| Change | Số thay đổi trọng yếu chưa đánh giá rủi ro | Kiểm soát change governance |
| Supplier | Tỷ lệ nhà cung cấp trọng yếu được thẩm định | Theo dõi coverage |
| Evidence | Tỷ lệ gate có bằng chứng đầy đủ | Đánh giá readiness |
| Resilience | Tỷ lệ kiểm thử restore/rollback đạt | Đánh giá khả năng phục hồi |
| Acceptance | Số quyết định acceptance sắp hết hạn/quá hạn | Rà soát thẩm quyền và điều kiện |
| Quality | Số phát hiện lặp lại hoặc lỗi sau phát hành | Đo hiệu quả kiểm soát |

### 15.1. Dashboard cho steering committee

Một báo cáo định kỳ có thể gồm:

- trạng thái mục tiêu, ngân sách, tiến độ và lợi ích;
- top risks và thay đổi so với kỳ trước;
- issue và blocker ảnh hưởng đường găng;
- rủi ro vượt appetite hoặc cần quyết định;
- hành động quá hạn và owner;
- trạng thái gate và bằng chứng còn thiếu;
- phụ thuộc nhà cung cấp;
- lỗ hổng/phát hiện trọng yếu;
- thay đổi phạm vi và quyết định gần đây;
- quyết định hoặc nguồn lực cần steering committee hỗ trợ.

### 15.2. Cảnh báo sớm

KRI nên gắn với trigger và hành động. Ví dụ:

- số lỗ hổng nghiêm trọng quá hạn tăng;
- tỷ lệ ticket quyền truy cập thiếu phê duyệt vượt ngưỡng;
- nhà cung cấp không cung cấp báo cáo đúng hạn;
- số thay đổi production ngoài quy trình tăng;
- tỷ lệ kiểm thử phục hồi thất bại;
- dự án phụ thuộc vào một chuyên gia duy nhất;
- chi phí dự báo vượt tolerance;
- tỷ lệ lỗi sau phát hành tăng nhanh.

Một chỉ số không có owner, ngưỡng và hành động chỉ là số liệu, chưa phải cơ chế cảnh báo.

## 16. Bằng chứng và hồ sơ quản trị

Quyết định dự án cần có bằng chứng để có thể kiểm tra sau này. Hồ sơ có thể gồm:

- project charter và business case;
- governance charter và ma trận thẩm quyền;
- risk register và issue/dependency log;
- biên bản workshop và đánh giá rủi ro;
- threat model, privacy assessment và architecture review;
- yêu cầu kiểm soát và acceptance criteria;
- báo cáo kiểm thử, quét lỗ hổng và kết quả khắc phục;
- hợp đồng, thẩm định và báo cáo nhà cung cấp;
- biên bản stage gate và quyết định go/no-go;
- hồ sơ risk acceptance và exception;
- decision log và change log;
- bằng chứng vận hành, giám sát, backup và restore;
- kế hoạch bàn giao và xác nhận owner tiếp nhận.

### 16.1. Chất lượng bằng chứng

Bằng chứng cần liên quan đến mục tiêu, có nguồn rõ, đúng phạm vi và kỳ, đầy đủ, chính xác, kịp thời và có thể truy vết. Một slide ghi “đã hoàn tất security review” không thay thế báo cáo đánh giá, danh sách phát hiện và bằng chứng xử lý.

### 16.2. Quản lý phiên bản

Tài liệu kiến trúc, risk register, quyết định và bằng chứng cần có phiên bản, người cập nhật, ngày hiệu lực và lịch sử thay đổi. Khi một quyết định được sửa, cần giữ dấu vết phiên bản trước và lý do thay đổi.

### 16.3. Bảo mật hồ sơ

Hồ sơ dự án có thể chứa dữ liệu nhạy cảm, lỗ hổng, thông tin xác thực hoặc kiến trúc. Cần phân quyền, mã hóa khi phù hợp, tối thiểu hóa dữ liệu và áp dụng thời hạn lưu theo chính sách.

## 17. Chuyển giao từ dự án sang sản phẩm/vận hành

Một dự án không nên được đóng chỉ vì các hạng mục phát triển đã hoàn tất. Cần xác nhận đơn vị tiếp nhận có đủ năng lực và thông tin để quản lý rủi ro sau bàn giao.

### 17.1. Nội dung bàn giao

- danh mục tài sản, dữ liệu, dịch vụ và tích hợp;
- risk register còn mở và chủ sở hữu mới;
- kiểm soát, cấu hình và bằng chứng vận hành;
- lỗ hổng, ngoại lệ và risk acceptance còn hiệu lực;
- hợp đồng, nhà cung cấp và đầu mối hỗ trợ;
- runbook, monitoring và incident response;
- backup, restore, DR và BCP;
- nghĩa vụ pháp lý, hợp đồng và thời hạn;
- kế hoạch thay đổi, vá lỗi và bảo trì;
- kiến thức, đào tạo và lịch rà soát.

### 17.2. Tiêu chí bàn giao

Người tiếp nhận cần xác nhận:

- đã hiểu rủi ro và kiểm soát;
- có quyền truy cập và công cụ cần thiết;
- có nguồn lực vận hành;
- đã nhận hồ sơ và bằng chứng;
- biết các ngoại lệ, điều kiện và ngày hết hạn;
- có quy trình giám sát và escalation;
- đồng ý tiếp nhận trách nhiệm.

### 17.3. Không chuyển giao rủi ro bằng cách đổi trạng thái

Việc chuyển một risk record từ “Project” sang “Operations” không tự tạo ra chủ sở hữu. Cần xác nhận bằng người nhận, phạm vi trách nhiệm và hồ sơ bàn giao. Rủi ro chưa có người tiếp nhận phải được escalated trước khi đóng dự án.

## 18. Ví dụ: dự án triển khai nền tảng thanh toán trực tuyến

Một doanh nghiệp triển khai nền tảng thanh toán trực tuyến mới, tích hợp với ngân hàng, nhà cung cấp định danh và dịch vụ cloud. Sản phẩm xử lý dữ liệu khách hàng và giao dịch.

### 18.1. Mục tiêu và phạm vi

Mục tiêu là phát hành nền tảng trong thời hạn và ngân sách đã duyệt, hỗ trợ giao dịch an toàn, đáp ứng nghĩa vụ áp dụng và duy trì khả năng phục hồi. Phạm vi gồm ứng dụng web/mobile, API, hệ thống định danh, nền tảng cloud, tích hợp ngân hàng và vận hành hỗ trợ.

### 18.2. Rủi ro chính

| Risk ID | Mô tả rủi ro | Owner | Biện pháp chính |
|---|---|---|---|
| PR-01 | Do API đối tác thay đổi sát ngày phát hành, tích hợp có thể lỗi và làm gián đoạn giao dịch | Integration lead | Contract test, sandbox, version pinning, fallback |
| PR-02 | Do quyền đặc quyền chưa được rà soát, tài khoản không cần thiết có thể truy cập môi trường production | IAM owner | PAM, approval, periodic review, session logging |
| PR-03 | Do dữ liệu giao dịch được sao chép sang test, dữ liệu nhạy cảm có thể bị truy cập sai mục đích | Data owner | Data masking, synthetic data, access restriction |
| PR-04 | Do nhà cung cấp định danh là điểm phụ thuộc chung, sự cố của họ có thể ảnh hưởng đăng nhập và ứng cứu | Service owner | Dependency mapping, fallback, break-glass access |
| PR-05 | Do kiểm thử phục hồi chưa hoàn tất, dịch vụ có thể không đạt mục tiêu phục hồi | Operations owner | Restore test, DR exercise, recovery evidence |

### 18.3. Cổng quyết định

Trước go-live, steering committee yêu cầu:

- xác nhận kiểm thử tích hợp và bảo mật;
- giải quyết lỗ hổng trọng yếu;
- kiểm tra quyền đặc quyền và tài khoản nhà cung cấp;
- xác minh dữ liệu test đã được xử lý phù hợp;
- hoàn thành kiểm thử restore;
- xác nhận đầu mối ứng cứu và hỗ trợ;
- phê duyệt residual risk còn lại đúng thẩm quyền.

Nếu kiểm thử restore chưa hoàn thành, quyết định phát hành phải xem xét mức độ trọng yếu, nghĩa vụ, biện pháp tạm thời và quyền chấp nhận. Không được ghi “đạt” chỉ vì lịch phát hành đã được cam kết.

### 18.4. Sau phát hành

Product owner tiếp nhận risk register, theo dõi chỉ số, sự cố và nhà cung cấp. Các rủi ro còn mở được chuyển sang service owner với hạn xử lý, trigger và bằng chứng. Dự án chỉ đóng sau khi việc bàn giao được xác nhận.

## 19. Ví dụ: dự án di chuyển hệ thống lên cloud

Một tổ chức di chuyển hệ thống nghiệp vụ từ trung tâm dữ liệu nội bộ lên cloud. Dự án có rủi ro về vị trí dữ liệu, cấu hình tenant, quyền quản trị, phụ thuộc nhà cung cấp, downtime và khả năng quay lui.

Các bước quản trị:

1. lập danh mục hệ thống, dữ liệu, owner và mức trọng yếu;
2. xác định nghĩa vụ theo pháp nhân, khách hàng, hợp đồng và địa điểm;
3. lập bản đồ phụ thuộc và shared responsibility;
4. đánh giá kiến trúc, phân đoạn, định danh và mã hóa;
5. thẩm định nhà cung cấp và nhà thầu phụ;
6. xây kế hoạch migration, backup và rollback;
7. kiểm thử hiệu năng, bảo mật và phục hồi;
8. xác định tiêu chí cutover và điều kiện dừng;
9. phê duyệt rủi ro còn lại và kế hoạch giám sát;
10. bàn giao cho vận hành và xác minh xóa dữ liệu cũ khi đủ điều kiện.

Một quyết định cutover cần xem xét cả dữ liệu, dịch vụ, bảo mật và khả năng phục hồi. Thành công của quá trình sao chép dữ liệu không tự chứng minh ứng dụng đã vận hành an toàn hoặc có thể quay lui.

## 20. Quản trị dự án nhiều workstream và chương trình

Một chương trình có thể gồm nhiều dự án phụ thuộc nhau. Rủi ro ở cấp workstream có thể lan sang tiến độ, chi phí hoặc kiểm soát của toàn chương trình.

### 20.1. Phân cấp rủi ro

- **Workstream risk:** ảnh hưởng một nhóm công việc hoặc thành phần.
- **Project risk:** ảnh hưởng mục tiêu chung của dự án.
- **Program risk:** ảnh hưởng kết quả của nhiều dự án liên kết.
- **Portfolio risk:** ảnh hưởng danh mục đầu tư, năng lực hoặc mục tiêu chiến lược.
- **Product/service risk:** tiếp tục tồn tại trong vận hành và vòng đời sản phẩm.

### 20.2. Tổng hợp mà không đếm trùng

Nếu nhiều workstream cùng phụ thuộc một nhà cung cấp, cần thể hiện một nguyên nhân chung và các hậu quả ở từng nhánh. Không nên coi mọi bản ghi phụ thuộc là các sự kiện độc lập nếu chúng cùng phát sinh từ một kịch bản.

### 20.3. Quản lý phụ thuộc

Dependency register có thể ghi:

- bên cung cấp và bên nhận;
- đầu ra cần bàn giao;
- ngày cần có;
- tiêu chí chấp nhận;
- owner hai phía;
- rủi ro nếu trễ hoặc không đạt;
- phương án thay thế;
- trạng thái và bằng chứng.

## 21. Quản lý sự cố và rủi ro mới trong khi dự án triển khai

Khi xảy ra sự cố, dự án cần phối hợp với quy trình incident response của tổ chức. Project manager không thay incident commander hoặc đội ứng cứu quyết định biện pháp kỹ thuật.

### 21.1. Nguyên tắc

- ưu tiên bảo vệ con người, dữ liệu và dịch vụ;
- kích hoạt quy trình ứng cứu và đầu mối được phê duyệt;
- bảo toàn bằng chứng và ghi timeline;
- đánh giá ảnh hưởng đến mục tiêu, tiến độ và phát hành;
- xác định nghĩa vụ thông báo;
- cập nhật risk register và decision log;
- đánh giá lại gate và điều kiện go-live;
- ghi nhận bài học và hành động phòng ngừa.

### 21.2. Sau sự cố

Sau khi ổn định, nhóm cần phân tích nguyên nhân, tác động, hiệu lực kiểm soát và rủi ro tái diễn. Nếu sự cố làm thay đổi giả định hoặc mức rủi ro, cập nhật kế hoạch, kiến trúc, backlog và tiêu chí chấp nhận.

## 22. Những sai lầm thường gặp

- **Chỉ lập risk register lúc khởi động:** rủi ro không được cập nhật theo thay đổi. Cần rà soát ở từng gate, sprint và trigger.
- **Project manager sở hữu mọi rủi ro:** thiếu trách nhiệm chuyên môn của business, security và operations. Cần chỉ định risk owner thực sự.
- **Security review ở cuối dự án:** phát hiện kiến trúc muộn, chi phí sửa cao. Cần tích hợp security/privacy từ thiết kế.
- **Chỉ đo tiến độ và ngân sách:** bỏ qua rủi ro dữ liệu, nhà cung cấp và phục hồi. Cần dashboard cân bằng.
- **Không có tiêu chí gate:** quyết định go-live theo áp lực lịch. Cần tiêu chí và bằng chứng trước khi bắt đầu.
- **Đánh đồng issue với risk:** vấn đề đã xảy ra bị che trong danh sách rủi ro. Cần tách issue log.
- **Mô tả rủi ro mơ hồ:** không xác định nguyên nhân, sự kiện và hậu quả. Cần dùng cấu trúc risk statement.
- **Chấm điểm không có căn cứ:** dùng ma trận nhưng không định nghĩa thang. Cần tiêu chí và nguồn dữ liệu.
- **Coi kế hoạch là kiểm soát:** residual risk bị đánh giá thấp trước khi hành động hoàn tất. Cần xác minh hiệu lực.
- **Chấp nhận rủi ro sai thẩm quyền:** dự án tự phê duyệt vượt appetite. Cần ma trận thẩm quyền và escalation.
- **Bỏ qua nhà thầu phụ:** chỉ đánh giá nhà cung cấp trực tiếp. Cần lập bản đồ chuỗi cung ứng.
- **Không xem xét rủi ro tập trung:** nhiều dịch vụ phụ thuộc cùng một nền tảng. Cần đánh giá nguyên nhân chung và phương án thay thế.
- **Không quản lý thay đổi:** thay đổi kiến trúc hoặc dữ liệu không cập nhật risk assessment. Cần change impact review.
- **Đóng dự án mà không bàn giao:** rủi ro còn mở không có người tiếp nhận. Cần xác nhận chuyển giao.
- **Đếm trùng rủi ro:** nhiều workstream ghi cùng một nguyên nhân như các sự kiện độc lập. Cần liên kết kịch bản và dependency.
- **Dùng số lượng phát hiện làm KPI:** khuyến khích ghi nhiều lỗi thay vì giảm rủi ro. Cần đo hiệu quả xử lý và mức phơi nhiễm.

## 23. Checklist quản trị rủi ro dự án

Trước khi khởi động:

- mục tiêu, lợi ích, phạm vi và giả định đã rõ;
- sponsor, steering committee, project manager và product owner đã được chỉ định;
- risk criteria, appetite, tolerance và escalation đã xác định;
- nghĩa vụ pháp lý, hợp đồng và dữ liệu đã được sàng lọc;
- nhà cung cấp và phụ thuộc trọng yếu đã được nhận diện.

Trong thiết kế và triển khai:

- risk register có owner và được cập nhật;
- threat model, privacy review và kiến trúc được đánh giá;
- kiểm soát được tích hợp vào backlog và delivery pipeline;
- thay đổi trọng yếu được đánh giá tác động;
- bằng chứng kiểm thử và khắc phục được lưu;
- rủi ro vượt ngưỡng được escalated.

Trước go-live:

- tiêu chí gate được đáp ứng và có bằng chứng;
- phát hiện trọng yếu được xử lý;
- quyền truy cập, logging và giám sát sẵn sàng;
- backup, restore, rollback và ứng cứu được kiểm thử;
- nghĩa vụ và nhà cung cấp đã được xác nhận;
- residual risk được phê duyệt đúng thẩm quyền;
- vận hành xác nhận khả năng tiếp nhận.

Khi đóng dự án:

- risk register và ngoại lệ còn mở được bàn giao;
- owner vận hành xác nhận tiếp nhận;
- tài sản, dữ liệu, hợp đồng và hồ sơ được cập nhật;
- kế hoạch giám sát, bảo trì và rà soát có lịch;
- bài học kinh nghiệm được ghi nhận.

## 24. Mẫu báo cáo rủi ro dự án

~~~text
Project/Product:
Reporting period:
Sponsor:
Project manager:
Product owner:
Overall status:
Top risks:
Risk ID:
Risk statement:
Risk owner:
Inherent rating:
Current/residual rating:
Appetite/tolerance status:
Existing controls:
Treatment/action:
Action owner:
Due date:
KRI/trigger:
Evidence/reference:
Decision required:
Approver:
Dependencies/issues:
Stage-gate readiness:
Open exceptions/acceptances:
Next review date:
~~~

Mẫu này cần được điều chỉnh theo phương pháp quản trị và yêu cầu báo cáo của tổ chức. Báo cáo nên tập trung vào quyết định cần đưa ra và thay đổi so với kỳ trước, không chỉ sao chép toàn bộ risk register.

## 25. Câu hỏi kiểm tra chất lượng project risk governance

1. Có xác định rõ rủi ro dự án và rủi ro sản phẩm không?
2. Vai trò sponsor, project manager, product owner, risk owner và control owner có rõ không?
3. Tiêu chí đánh giá và khẩu vị rủi ro có được chuyển thành ngưỡng quyết định không?
4. Rủi ro có được nhận diện từ business case đến vận hành không?
5. Risk statement có nêu nguyên nhân, sự kiện và hậu quả không?
6. Inherent, current, residual và target risk có được phân biệt không?
7. Hành động có owner, deadline, bằng chứng và trigger không?
8. Stage gate có tiêu chí go/no-go và thẩm quyền rõ không?
9. Security, privacy, compliance và third-party risk có được tích hợp vào delivery lifecycle không?
10. Thay đổi trọng yếu có được đánh giá tác động trước khi phê duyệt không?
11. Risk acceptance có đúng thẩm quyền, thời hạn và điều kiện không?
12. Phụ thuộc và rủi ro tập trung có được đánh giá không?
13. Chỉ số có owner, ngưỡng và hành động khi vượt ngưỡng không?
14. Bằng chứng và quyết định có thể truy vết không?
15. Rủi ro còn mở có chủ sở hữu tiếp nhận sau bàn giao không?

Nếu một câu hỏi trọng yếu chưa có câu trả lời hoặc bằng chứng, cần ghi nhận khoảng trống, người xử lý và hạn hoàn thành trước khi đưa ra kết luận về mức độ sẵn sàng.

## Kết luận

Project risk governance đưa quản trị rủi ro vào các quyết định xuyên suốt vòng đời dự án và sản phẩm. Mô hình hiệu quả xác định rõ vai trò và thẩm quyền, chuyển khẩu vị rủi ro thành tiêu chí, nhận diện và đánh giá rủi ro dựa trên bằng chứng, gắn hành động với owner, kiểm soát stage gate và theo dõi thay đổi. An toàn thông tin, quyền riêng tư, tuân thủ, nhà cung cấp và khả năng phục hồi cần được tích hợp từ ý tưởng đến vận hành. Khi dự án kết thúc, rủi ro còn lại phải được bàn giao có xác nhận cho chủ sở hữu sản phẩm hoặc dịch vụ để việc quản trị tiếp tục trong suốt vòng đời.
