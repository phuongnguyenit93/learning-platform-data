# Trách nhiệm của pháp chế và compliance

Một nền tảng học tập muốn bổ sung tính năng gợi ý khóa học bằng AI. Nhóm kỹ thuật dự kiến dùng lịch sử xem bài, thời gian đăng nhập, kết quả kiểm tra và thông tin đơn vị công tác. Nhóm sản phẩm nói: **“Nhờ pháp chế duyệt chính sách quyền riêng tư, còn lại chúng tôi triển khai.”** Pháp chế trả lời rằng cần xác định mục đích, căn cứ xử lý, vai trò nhà cung cấp AI và tác động đối với người học. Compliance hỏi thêm ai sẽ kiểm tra hệ thống có thực thi đúng các điều kiện đã duyệt sau khi ra mắt.

Tình huống này cho thấy: **pháp chế và compliance không chỉ là nơi ký xác nhận một văn bản trước khi phát hành**. Họ có trách nhiệm khác nhau nhưng phối hợp chặt chẽ để chuyển các yêu cầu quyền riêng tư thành quy tắc quản trị, quyết định có căn cứ, bằng chứng thực thi và cơ chế giám sát trong toàn bộ vòng đời dữ liệu.

Bài thuộc chương **Vai trò và trách nhiệm** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trong phạm vi học về bảo vệ quyền riêng tư từ xác định mục đích, giảm thu thập, thông báo minh bạch, quyền chủ thể, *Privacy by Design*, chia sẻ, lưu giữ, xóa và đánh giá tác động, bài làm rõ **pháp chế làm gì, compliance làm gì, phối hợp với ai, đầu ra nào cần có và khi nào phải chuyển cấp quyết định**.

> **Giới hạn pháp lý:** Cơ cấu pháp chế, compliance, DPO/cán bộ bảo vệ dữ liệu, quyền quyết định và nghĩa vụ tuân thủ thay đổi theo pháp luật áp dụng, ngành, quy mô và vai trò của tổ chức. Không có một sơ đồ tổ chức hoặc điều luật chung cho mọi quốc gia. Các ví dụ, hạn xử lý và mẫu hồ sơ dưới đây mang tính hướng dẫn; quyết định thật phải dựa trên quy định hiện hành, bối cảnh xử lý và thẩm quyền được xác định.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chức năng **pháp chế (Legal)** và **tuân thủ (Compliance)** trong một chương trình bảo vệ dữ liệu cá nhân.
2. Giải thích vai trò riêng của **DPO/đầu mối quyền riêng tư**, người quyết định mục đích xử lý, nhà cung cấp, bảo mật và các nhóm triển khai.
3. Xác định trách nhiệm pháp chế/compliance tại mỗi giai đoạn: đề xuất tính năng, xác định căn cứ, thiết kế, triển khai, vận hành, xử lý yêu cầu quyền, lưu giữ và xóa.
4. Thiết kế quy trình đánh giá thay đổi sản phẩm có **đầu vào, điểm quyết định, điều kiện phát hành, người phụ trách và bằng chứng**.
5. Lập ma trận RACI, hồ sơ mục đích–căn cứ, sổ nghĩa vụ, sổ rủi ro, báo cáo sai lệch và kế hoạch khắc phục.
6. Phân biệt việc **đánh giá pháp lý**, **kiểm tra tuân thủ vận hành**, **giám sát độc lập** và **quyết định chấp nhận rủi ro**.
7. Phân tích tình huống nền tảng học tập chia sẻ dữ liệu cho AI, xuất điểm tham gia cho HR và xử lý yêu cầu xóa.

## 2. Vì sao phải tách rõ pháp chế và compliance?

### 2.1. Pháp chế tập trung vào diễn giải và áp dụng quy định

Nhóm **pháp chế** thường hỗ trợ xác định:

- Những bộ luật, quy định, nghĩa vụ hợp đồng và hướng dẫn pháp lý nào thực sự áp dụng.
- Vai trò của tổ chức và các bên trong từng hoạt động xử lý.
- Mục đích và **cơ sở xử lý** nào có thể phù hợp, với điều kiện, giới hạn và bằng chứng gì.
- Nghĩa vụ thông báo, lựa chọn, thực hiện quyền chủ thể, lưu giữ, xóa, chia sẻ và chuyển dữ liệu.
- Cần đánh giá tác động, tham vấn hoặc thông báo đến cơ quan có thẩm quyền khi nào, theo quy định áp dụng.
- Điều khoản với nhà cung cấp, khách hàng, đối tác và các trách nhiệm khi xảy ra tranh chấp hoặc sự cố.
- Những điểm chưa chắc chắn cần nghiên cứu, lấy ý kiến chuyên môn hoặc chuyển người có thẩm quyền.

**Đầu ra của pháp chế** không chỉ là một chữ “OK” mà là phân tích có phạm vi, điều kiện, ngoại lệ, rủi ro pháp lý và phương án cần triển khai.

### 2.2. Compliance tập trung vào làm cho nghĩa vụ được thực hiện và kiểm chứng

Nhóm **compliance** thường thiết kế hoặc điều phối:

- Sổ đăng ký nghĩa vụ, chính sách, tiêu chuẩn và kiểm soát nội bộ.
- Quy trình tiếp nhận thay đổi, rà soát trước phát hành và kiểm tra sau phát hành.
- Danh mục bằng chứng: ai duyệt, ai triển khai, kiểm tra gì, kết quả ra sao.
- Đào tạo, truyền thông nội bộ và xác định người chịu trách nhiệm.
- Theo dõi kiểm soát, kiểm tra mẫu, phát hiện sai lệch, mở hành động khắc phục.
- Chỉ số tuân thủ, hạn hành động, báo cáo quản trị và leo thang.
- Chuẩn bị cho hoạt động kiểm tra, đánh giá nội bộ hoặc bên ngoài.

**Đầu ra của compliance** là khả năng trả lời: “Quy định đã được chuyển thành kiểm soát nào, có hoạt động không, ai chịu trách nhiệm và bằng chứng ở đâu?”

### 2.3. Hai bên không thể thay nhau hoàn toàn

| Câu hỏi | Pháp chế dẫn dắt phần nào? | Compliance dẫn dắt phần nào? |
| --- | --- | --- |
| Có quy định nào áp dụng? | Phân tích luật, vai trò và phạm vi. | Đưa nghĩa vụ đã xác định vào register và cơ chế theo dõi. |
| Một tính năng được phép xử lý dữ liệu nào? | Đánh giá căn cứ, giới hạn và điều kiện. | Kiểm tra các điều kiện đã được triển khai và thử nghiệm. |
| Thông báo quyền riêng tư cần ghi gì? | Kiểm tra nghĩa vụ và độ chính xác pháp lý. | Quản lý phiên bản, phê duyệt, thời điểm hiển thị, bằng chứng. |
| Hợp đồng với nhà cung cấp cần điều khoản nào? | Soạn/rà soát trách nhiệm và điều kiện pháp lý. | Theo dõi yêu cầu đánh giá, tái kiểm tra và bằng chứng thực thi. |
| Yêu cầu xóa có ngoại lệ không? | Đánh giá quyền và nghĩa vụ giữ dữ liệu. | Theo dõi quy trình, tác vụ xóa, xác minh, phản hồi và hạn. |
| Một kiểm soát vận hành lỗi? | Đánh giá nghĩa vụ/hệ quả pháp lý phát sinh. | Ghi phát hiện, giao chủ sở hữu, theo dõi khắc phục và kiểm thử lại. |

Tên nhóm có thể khác nhau; ở tổ chức nhỏ một người có thể kiêm nhiệm. **Kiêm nhiệm không có nghĩa được bỏ qua việc phân biệt nhiệm vụ, thẩm quyền phê duyệt và kiểm tra độc lập khi cần.**

## 3. Vai trò pháp lý của tổ chức khác với tên phòng ban

Một tổ chức có phòng “Legal” không tự động là bên kiểm soát mọi dữ liệu mà họ nhận. Phải xác định **vai trò thực tế của các pháp nhân và bên xử lý** theo khung luật áp dụng.

### 3.1. Bên quyết định mục đích và phương tiện xử lý

Trong một số hệ thống pháp luật, có cách phân biệt tương tự **controller** và **processor**. Ví dụ, bên quyết định mục đích và phương tiện thiết yếu của xử lý có trách nhiệm khác bên xử lý theo chỉ dẫn. Có thể tồn tại trường hợp nhiều bên cùng quyết định hoặc một nhà cung cấp xử lý cho mục đích riêng.

Pháp chế cần cùng nghiệp vụ/kỹ thuật xác định:

1. Ai quyết định **vì sao** dữ liệu được dùng?
2. Ai quyết định các **phương tiện thiết yếu**?
3. Ai chỉ thực hiện xử lý theo chỉ dẫn và trong phạm vi nào?
4. Những bên nào tự đặt mục đích mới?
5. Ai có trách nhiệm thông báo, nhận yêu cầu quyền, quản lý bên nhận và kiểm tra điều kiện chuyển dữ liệu?

**Không suy vai trò chỉ từ câu chữ hợp đồng** nếu hành vi thực tế khác. Cũng không tự dùng thuật ngữ controller/processor của một khung pháp luật làm nhãn bắt buộc cho mọi nơi.

### 3.2. Pháp chế không “sở hữu” toàn bộ dữ liệu

Chủ sản phẩm quyết định tính năng trong phạm vi thẩm quyền; data owner chịu trách nhiệm nguồn dữ liệu; kỹ thuật vận hành hạ tầng; bảo mật quản lý nhiều kiểm soát; lãnh đạo chịu trách nhiệm các quyết định đã được phân cấp.

Pháp chế giúp định nghĩa **ranh giới pháp lý**, nhưng họ thường không có quyền hoặc năng lực xác thực từng payload API. Compliance theo dõi kiểm soát, nhưng họ không tự sửa logic backend nếu không được giao và kiểm tra phù hợp.

### 3.3. DPO hoặc đầu mối bảo vệ dữ liệu là vai trò cần xem riêng

Một số quy định yêu cầu hoặc khuyến khích bổ nhiệm **DPO (Data Protection Officer)** hay vị trí tương đương với nhiệm vụ và yêu cầu độc lập cụ thể. DPO không mặc nhiên đồng nghĩa trưởng phòng pháp chế, compliance hoặc CISO.

Các điểm cần xem theo luật áp dụng:

- Có bắt buộc chỉ định hay không; ai có thể đảm nhận?
- Nhiệm vụ tư vấn, giám sát, đào tạo và phối hợp cơ quan/chủ thể dữ liệu.
- Cách bảo đảm độc lập chuyên môn, không xung đột lợi ích, có nguồn lực.
- Có được tham gia sớm trong những quyết định liên quan đến dữ liệu hay không.
- Vai trò giám sát/tư vấn khác với **trách nhiệm của tổ chức trong việc xử lý hợp lệ**.

**Không dùng DPO làm “người ký miễn trách nhiệm”** để tổ chức triển khai hoạt động chưa đáp ứng điều kiện.

## 4. Ba tuyến trách nhiệm cần phân biệt

Một mô hình điều hành hữu ích có thể phân biệt:

1. **Người sở hữu hoạt động và thực thi kiểm soát:** product owner, bộ phận nghiệp vụ, kỹ thuật, data owner, nhà cung cấp theo vai trò.
2. **Nhóm thiết lập yêu cầu và giám sát tuân thủ:** pháp chế, compliance, privacy office hoặc DPO trong phạm vi nhiệm vụ.
3. **Đánh giá độc lập:** kiểm toán nội bộ hoặc chức năng được giao kiểm tra độc lập khi phù hợp.

Đây là mô hình tổ chức tham khảo, **không áp đặt một sơ đồ “ba tuyến” bắt buộc**. Trách nhiệm và mức độc lập thực tế phải được xác định bởi tổ chức và yêu cầu pháp luật áp dụng.

### 4.1. Tại sao không để người tự triển khai tự xác nhận mọi thứ?

Một nhóm phát triển có thể viết code xử lý rút lại sự đồng ý rồi tự kết luận “hoàn toàn tuân thủ” mà không thử queue, đối tác hoặc trường hợp restore. Rủi ro thiên lệch và bỏ sót lớn hơn nếu **không có người rà soát khác nhìn vào bằng chứng và mục đích thực tế**.

### 4.2. Ai quyết định chấp nhận rủi ro còn lại?

Pháp chế nêu điều kiện pháp lý; privacy/compliance đánh giá hiệu quả kiểm soát; chủ sản phẩm nêu nhu cầu; người có thẩm quyền quản trị quyết định theo quy định và phân cấp. **Không ai được “chấp nhận” việc không đáp ứng một nghĩa vụ bắt buộc chỉ vì có áp lực tiến độ.**

Nếu chưa xác định đủ căn cứ hoặc rủi ro không nằm trong ngưỡng được phép, có thể phải **dừng, thu hẹp hoặc hoãn triển khai** và chuyển đánh giá tiếp.

## 5. Công việc theo toàn bộ vòng đời dữ liệu

| Giai đoạn | Trách nhiệm pháp chế | Trách nhiệm compliance | Bên thực thi chủ yếu |
| --- | --- | --- | --- |
| Xác định mục đích | Phân tích điều kiện/mục đích và căn cứ. | Bảo đảm có hồ sơ mục đích và điểm phê duyệt. | Product, nghiệp vụ, data owner. |
| Thiết kế thu thập | Đánh giá thông tin bắt buộc, điều kiện, dữ liệu nhạy cảm. | Theo dõi kiểm soát tối thiểu hóa/schema. | UX, frontend, backend. |
| Thông báo/lựa chọn | Kiểm tra nghĩa vụ thông báo, consent khi áp dụng. | Kiểm tra phiên bản, hiển thị, bằng chứng và trạng thái lựa chọn. | UX/content, kỹ thuật. |
| Sử dụng và phân tích | Xem có mục đích mới, suy luận, quyết định tự động không. | Theo dõi thay đổi, policy gate và testing. | Product, analytics, AI team. |
| Chia sẻ/đối tác | Rà vai trò, thỏa thuận, chuyển dữ liệu, dùng tiếp. | Quản lý vendor lifecycle, bằng chứng và phát hiện lệch. | Procurement, vendor manager, kỹ thuật. |
| Thực hiện quyền | Diễn giải quyền/ngoại lệ, cách tính hạn theo luật. | Vận hành SLA, theo dõi trạng thái và kiểm chứng. | DSAR team, hỗ trợ, kỹ thuật. |
| Lưu giữ/xóa | Đánh giá thời hạn, legal hold, quyền xóa. | Theo dõi retention register, job, restore test và ngoại lệ. | Data, SRE, vận hành. |
| Rủi ro/sự cố | Đánh giá nghĩa vụ và thông báo pháp lý. | Theo dõi sự cố, khắc phục, báo cáo và bài học. | Security/incident response, nghiệp vụ. |
| Rà soát định kỳ | Xem thay đổi luật và ý nghĩa pháp lý mới. | Kiểm tra kiểm soát, bằng chứng, KPI, audit. | Các chủ sở hữu kiểm soát. |

Không phải lúc nào pháp chế cũng phải xử lý trực tiếp từng giao dịch thông thường. Mục tiêu là **định nghĩa các quy tắc ổn định**, các tình huống cần chuyển chuyên trách và việc giám sát đủ đáng tin cậy.

## 6. Xây dựng sổ nghĩa vụ và bản đồ luật áp dụng

### 6.1. Khởi đầu từ hoạt động cụ thể

Trước khi viết “chúng tôi tuân thủ mọi luật về dữ liệu cá nhân”, cần xác định:

- Tổ chức đang cung cấp loại dịch vụ nào, cho nhóm người nào?
- Dữ liệu được thu tại đâu, từ ai và chuyển đến những nơi nào?
- Tổ chức quyết định mục đích hay xử lý theo chỉ dẫn của một bên khác?
- Có dữ liệu trẻ em, người lao động, sức khỏe hoặc loại dữ liệu cần bảo vệ tăng cường không?
- Có nhà cung cấp, bên liên kết hoặc chuyển dữ liệu giữa những khu vực pháp lý không?
- Hành vi nào có thể tạo quyết định ảnh hưởng đáng kể tới cá nhân?
- Các nghĩa vụ về thông báo, lựa chọn, chứng minh, thời hạn và quyền chủ thể được kích hoạt như thế nào?

**Luật áp dụng không nên được suy ra chỉ từ nơi đặt server**, vì vai trò, chủ thể, thị trường, quan hệ và nhiều yếu tố pháp lý khác có thể liên quan.

### 6.2. Sổ đăng ký nghĩa vụ (obligation register)

| Trường | Ý nghĩa |
| --- | --- |
| Mã nghĩa vụ | Tham chiếu ổn định cho yêu cầu đã được xác định. |
| Nguồn quy định và phiên bản | Văn bản/căn cứ có hiệu lực, cùng lịch sử cập nhật. |
| Phạm vi áp dụng | Pháp nhân, khu vực, hoạt động, loại chủ thể, dữ liệu. |
| Nội dung phải làm | Nghĩa vụ được diễn giải thành yêu cầu hành động cụ thể. |
| Điều kiện/ngoại lệ | Trường hợp kích hoạt, ngoại lệ, tiêu chí cần đánh giá. |
| Chủ sở hữu pháp lý | Người chịu trách nhiệm duy trì cách hiểu. |
| Chủ kiểm soát | Nhóm thực thi hoạt động tương ứng. |
| Bằng chứng | Artifact, log, kiểm thử, quyết định, phản hồi hoặc hồ sơ phù hợp. |
| Tần suất xem lại | Định kỳ hoặc khi luật/tính năng/bên nhận thay đổi. |
| Trạng thái | Đã đánh giá, chờ triển khai, đang hoạt động, sai lệch, cần xem lại. |

### 6.3. Đừng nhầm số điều khoản với kiểm soát đang hoạt động

Sổ nghĩa vụ nói “phải thông báo phù hợp” chỉ là bước đầu. Compliance cần truy vết đến **vị trí thông báo trong sản phẩm, phiên bản nội dung, kết quả kiểm tra mạng và quyền truy cập thực tế của người dùng**.

Một “tick xanh” trong bảng nghĩa vụ mà không gắn bằng chứng thực thi có thể tạo **cảm giác tuân thủ giả**.

### 6.4. Quản lý thay đổi pháp luật

Pháp chế cần có cách tiếp nhận và đánh giá khi luật, văn bản hướng dẫn, hợp đồng mẫu hoặc cách diễn giải liên quan thay đổi. Compliance cần xác định **quy tắc nào, hệ thống nào và owner nào** phải cập nhật, đặt hạn nội bộ, kiểm chứng triển khai và ghi lý do khi chưa áp dụng.

Không tự dùng ngày sửa chính sách website làm bằng chứng mọi hệ thống đã được cập nhật.

## 7. Thẩm định mục đích, cơ sở xử lý và tính cần thiết

### 7.1. Một hoạt động không thể có căn cứ “toàn công ty”

Ví dụ cùng email người học có thể phục vụ:

- Xác thực tài khoản.
- Gửi thông báo khóa học cần thiết.
- Gửi bản tin giới thiệu khóa mới.
- Tạo nhóm quảng cáo.
- Kết nối lịch sử học với điểm tham gia lao động.

Đây là những **mục đích có thể có điều kiện và căn cứ khác nhau**. Pháp chế cần xác định cách đánh giá từng hoạt động; compliance bảo đảm bản ghi không bị thay bằng một cờ chung kiểu `consented=true`.

### 7.2. Cần ghi những câu hỏi nào?

1. Mục đích đủ cụ thể hay mới chỉ là “cải thiện trải nghiệm”?
2. Dữ liệu nào thật sự cần cho kết quả dự kiến?
3. Căn cứ xử lý nào có thể áp dụng và những điều kiện nào phải đáp ứng?
4. Nếu dựa trên sự đồng ý, lựa chọn có thực chất, cụ thể, dễ rút lại và được chứng minh phù hợp không?
5. Nếu dùng căn cứ khác, nghĩa vụ và quyền liên quan được đánh giá thế nào?
6. Có dữ liệu nhạy cảm, trẻ em, nhân viên hoặc chênh lệch quyền lực không?
7. Có nguồn dữ liệu gián tiếp hoặc người thứ ba trong tài liệu gửi lên không?
8. Việc dùng lại dữ liệu có tạo mục đích mới ngoài phạm vi ban đầu không?
9. Có phương án **không thu hoặc thu ít hơn** mà vẫn đạt mục tiêu không?
10. Ai chịu trách nhiệm rà soát lại khi sản phẩm đổi mục đích?

### 7.3. Không chuyển mọi vấn đề sang xin sự đồng ý

Một checkbox không thay cho việc đánh giá tính cần thiết, độ chính xác, quyền, thời hạn và tác động. Mặt khác, không phải hoạt động nào cũng phải dựa trên sự đồng ý. Pháp chế và compliance cần giúp sản phẩm **sử dụng căn cứ thực chất**, không chọn căn cứ thuận tiện chỉ để triển khai nhanh.

### 7.4. Hồ sơ đánh giá phải gắn với dữ liệu thật

Có thể lưu:

- Mã hoạt động và phiên bản.
- Căn cứ/điều kiện được rà soát.
- Trường dữ liệu và nguồn thực tế.
- Luồng xử lý, bên nhận, hệ quả.
- Điều kiện thông báo, quyền và lựa chọn.
- Quy tắc lưu giữ/xóa.
- Cơ sở nhận định, người tham gia và những điểm chưa rõ.

Hồ sơ phải được cập nhật khi thay **API, SDK, nguồn dữ liệu, đối tác hoặc mục đích**, không chỉ khi nội dung pháp lý được biên tập lại.

## 8. Thông báo minh bạch và quản lý sự đồng ý

### 8.1. Pháp chế xác định điều kiện thông tin

Pháp chế rà soát nội dung nào phải được công bố, lúc nào, ở đâu và cho ai theo quy định. Nội dung có thể liên quan đến chủ thể xử lý, mục đích, loại dữ liệu, căn cứ, bên nhận, thời hạn/tiêu chí lưu, quyền và kênh liên hệ.

Không chỉ rà một trang chính sách chung; **thời điểm thu có thể nằm ở form, SDK, API, thiết bị và luồng thu gián tiếp**.

### 8.2. Compliance kiểm tra tính nhất quán và thực thi

Những bằng chứng hữu ích:

- Phiên bản thông báo và mốc hiệu lực.
- Vị trí thông báo trong luồng đăng ký, tải tệp, bật tính năng.
- Kiểm thử khả năng tiếp cận/hiểu và các ngôn ngữ áp dụng.
- Đối chiếu nội dung với payload, nhà cung cấp, SDK và metadata.
- Cách quản lý lựa chọn, bằng chứng và rút lại khi cần sự đồng ý.
- Cơ chế đánh giá lại khi mục đích mới hoặc bên nhận mới xuất hiện.

### 8.3. Không để thuật ngữ pháp lý che sự thật

Câu “chúng tôi xử lý theo những lợi ích thích hợp nhằm tối ưu vận hành” không giúp người học biết liệu lịch sử xem video có được dùng cho chấm điểm lao động hay không.

Pháp chế cần bảo đảm **câu chữ chính xác**, nhưng cũng cần cùng UX/content tạo **ngôn ngữ dễ hiểu và đúng thực tế**. Compliance kiểm thử việc người dùng nhìn thấy và hiểu được thông tin ở bối cảnh liên quan.

### 8.4. Trẻ em và người đại diện

Nếu dịch vụ liên quan đến trẻ em, phải xem điều kiện theo tuổi/năng lực, ai có thẩm quyền đại diện, phạm vi đồng ý, quyền của trẻ và cách xác minh tương xứng. **Không tự dùng một ngưỡng tuổi cho mọi quốc gia hoặc coi người tự khai “phụ huynh” luôn có toàn quyền**.

## 9. Quyền của chủ thể dữ liệu: từ diễn giải đến thực thi

### 9.1. Vai trò của pháp chế

Pháp chế xác định quyền nào có thể áp dụng cho yêu cầu, điều kiện, ngoại lệ, hạn, cách tính hạn và nội dung giải thích cần thiết. Đặc biệt chú ý:

- Yêu cầu truy cập có thông tin của người khác.
- Sửa dữ liệu suy luận hoặc hồ sơ ảnh hưởng quyết định.
- Xóa khi một phần dữ liệu có nghĩa vụ giữ.
- Phản đối hoạt động tiếp thị hoặc hoạt động khác theo từng căn cứ.
- Rút lại sự đồng ý khi hoạt động thực sự dựa vào căn cứ đó.
- Yêu cầu từ người đại diện, trẻ em hoặc người không có tài khoản.
- Nhiều yêu cầu trong một thông điệp hoặc tranh chấp quyền.

### 9.2. Vai trò của compliance

Compliance tổ chức hoặc giám sát workflow:

1. Nhận diện yêu cầu từ các kênh phù hợp.
2. Ghi thời điểm **thực sự nhận**, không chỉ ngày tạo ticket.
3. Xác minh tương xứng, tránh thu giấy tờ nhạy cảm mặc định.
4. Phân loại quyền và phạm vi theo mục đích/dữ liệu.
5. Tính hạn từ quy tắc pháp lý đã được đánh giá.
6. Phân công tìm nguồn, thực thi và phối hợp bên nhận.
7. Theo dõi trạng thái, phụ thuộc và cảnh báo trước hạn.
8. Kiểm chứng thay đổi tại hệ thống và chuẩn bị phản hồi đúng thực tế.
9. Lưu bằng chứng tối thiểu, hạn chế quyền truy cập và có lịch hết hạn.

**Trạng thái “đang xác minh” hoặc “chờ nhà cung cấp” không tự động dừng đồng hồ pháp lý.** Ảnh hưởng của từng sự kiện đến thời hạn phải được xác định theo quy định áp dụng.

### 9.3. Không chỉ đóng ticket

Một yêu cầu xóa có thể cần nhiều tác vụ tại database, cache, search index, warehouse, queue và đối tác. Nếu hệ thống trả `HTTP 202 Accepted`, đó có thể chỉ là **đã nhận tác vụ**, không phải đã xóa.

Compliance cần bằng chứng **đã thực hiện và kiểm chứng trong phạm vi quyết định**, không chỉ trạng thái UI.

### 9.4. Mẫu phân chia trách nhiệm

| Bước | Nhóm chính | Pháp chế/compliance tham gia như thế nào? |
| --- | --- | --- |
| Tiếp nhận | DSR/support | Compliance đặt yêu cầu ghi mốc, điều phối và hạn. |
| Xác minh | Support/security | Pháp chế xem quyền đại diện/ngoại lệ khi cần; compliance kiểm tra mức dữ liệu thu. |
| Đánh giá quyền | Privacy/legal | Pháp chế định điều kiện, ngoại lệ và quyết định theo thẩm quyền. |
| Tìm dữ liệu | Data owner/engineering | Compliance kiểm tra danh mục và bằng chứng đầy đủ. |
| Thực thi | Engineering/vendor | Compliance theo dõi tác vụ, legal xem trường hợp khó. |
| Kiểm chứng | QA/DSR/privacy | Compliance kiểm tra phạm vi; pháp chế rà câu chữ phản hồi phức tạp. |
| Phản hồi | DSR/support | Pháp chế kiểm tra nội dung phải nêu; compliance kiểm tra thời hạn và dấu vết. |

## 10. Hợp đồng, nhà cung cấp và chuyển dữ liệu

### 10.1. Tại sao vendor management là trách nhiệm chung?

Một nhà cung cấp SaaS có thể nhận email, lịch sử học, bài tập, token, log và dữ liệu suy luận. **Hợp đồng đúng nhưng API gửi thừa trường** vẫn tạo rủi ro. Ngược lại, kỹ thuật dùng TLS và phân quyền tốt không tự giải quyết mục đích sử dụng và vai trò pháp lý của bên nhận.

### 10.2. Pháp chế cần làm rõ

- Bên nhận thực sự xử lý theo chỉ dẫn hay quyết định mục đích riêng?
- Loại dữ liệu, mục đích, hoạt động, thời hạn và vị trí xử lý nào được cho phép?
- Nghĩa vụ bảo mật, hỗ trợ thực hiện quyền, lưu/xóa, kết thúc hợp đồng.
- Bên phụ hoặc bên nhận tiếp theo có được dùng hay không, điều kiện thế nào?
- Có chuyển dữ liệu giữa các khu vực pháp lý, yêu cầu cơ chế/điều kiện nào?
- Cách thông báo, phối hợp và trách nhiệm khi xảy ra sự cố.
- Quyền kiểm tra hoặc bằng chứng nào cần thiết cho hoạt động thực tế.

Không tự gán “DPA đã ký” = mọi luồng đã phù hợp. Điều khoản phải **khớp với dịch vụ, vai trò, dữ liệu và nghĩa vụ áp dụng**.

### 10.3. Compliance cần theo dõi

- Danh sách nhà cung cấp, chủ sở hữu hợp đồng, dịch vụ và dữ liệu nhận.
- Trạng thái thẩm định trước kết nối và những điều kiện phải hoàn tất.
- Những nguồn, endpoint hoặc SKU được cấp quyền gửi dữ liệu.
- Kết quả kiểm tra định kỳ, thay đổi chính sách bên nhận, bên phụ.
- Quy trình nhận yêu cầu quyền, dừng xử lý hoặc xóa/trả dữ liệu.
- Xác nhận hoàn tất theo phạm vi, không chỉ xác nhận “đã tiếp nhận yêu cầu”.
- Hạn hợp đồng, thời điểm gia hạn hoặc kết thúc, các công việc còn lại.

### 10.4. Chuyển dữ liệu xuyên biên giới

Không kết luận một hoạt động hợp lệ hay không hợp lệ chỉ từ tên nhà cung cấp hoặc nơi đặt server. Pháp chế cần đánh giá **pháp luật áp dụng, loại chuyển giao, vai trò các bên và điều kiện chuyển**, còn compliance phải kiểm tra các điều kiện được triển khai và còn hiệu lực.

Khi nhà cung cấp thêm khu vực xử lý hoặc bên phụ mới, phải có **trigger rà soát** phù hợp, không đợi đến kỳ kiểm toán hàng năm nếu ảnh hưởng đáng kể.

## 11. Thời hạn lưu giữ, xóa và ngoại lệ giữ lại

### 11.1. Pháp chế xác định lý do và giới hạn giữ dữ liệu

Câu hỏi nền tảng:

1. Dữ liệu được giữ để phục vụ mục đích nào?
2. Thời hạn hoặc tiêu chí kết thúc xác định theo nghĩa vụ nào?
3. Khởi tính hạn từ khi thu, hoàn thành khóa, kết thúc hợp đồng hay sự kiện nào?
4. Có nghĩa vụ bảo quản chứng cứ hoặc ngoại lệ hợp lệ nào?
5. Dữ liệu nào có thể được xóa hoặc ẩn danh khi mục đích kết thúc?
6. Quyền xóa của cá nhân có áp dụng và có ngoại lệ nào không?
7. Khi ngoại lệ hết hiệu lực, ai rà soát và xử lý?

Không tự đưa ra một số ngày chung cho mọi loại dữ liệu. **Dữ liệu phục vụ nhiều mục đích phải được giới hạn cách dùng theo từng mục đích**, không giữ lâu vì một mục đích rồi tự tiếp tục dùng cho mọi mục đích khác.

### 11.2. Compliance gắn quy tắc với kiểm soát

Ví dụ kiểm soát:

- Retention registry theo loại dữ liệu/mục đích.
- Có `retention_rule_id` hoặc tham chiếu chính sách trong hệ thống khi phù hợp.
- Job hết hạn, hành động xóa/ẩn danh hoặc giữ hạn chế có trạng thái riêng.
- Kiểm thử database, file, cache, log, queue, search index, warehouse.
- Chính sách backup và restore tránh làm dữ liệu bị xóa hợp lệ xuất hiện lại.
- Theo dõi ngoại lệ/legal hold có chủ sở hữu và hạn rà soát.
- Bằng chứng tác vụ đã xử lý và kiểm chứng, không giữ nội dung đã xóa vô hạn chỉ để làm chứng cứ.

### 11.3. Legal hold phải có phạm vi

Nếu có căn cứ giữ chứng cứ theo pháp luật áp dụng, không nên gắn nhãn “giữ vĩnh viễn”. Hồ sơ cần **dữ liệu nào, mục đích giữ, người duyệt, quyền truy cập, sự kiện kết thúc, lịch rà soát và phương án sau khi hết điều kiện**.

Một bản ghi đang legal hold không được tự động tiếp tục được dùng cho marketing hoặc xây mô hình gợi ý chỉ vì nó vẫn còn lưu.

## 12. Đánh giá rủi ro và tác động quyền riêng tư

### 12.1. Vai trò của pháp chế trong PIA/DPIA

Tùy pháp luật áp dụng, nhóm pháp chế hoặc DPO/privacy office hỗ trợ xác định:

- Khi nào phải thực hiện PIA/DPIA hoặc đánh giá tương đương.
- Đầu vào bắt buộc và người cần tham gia.
- Hoạt động có căn cứ, mục đích và tính cần thiết/tương xứng không.
- Loại quyền và nghĩa vụ minh bạch, thông báo, hạn, chia sẻ nào liên quan.
- Trường hợp nào cần tham vấn, quyết định bổ sung hoặc chưa được triển khai.
- Tiêu chí phê duyệt và việc rà soát khi mục đích hoặc công nghệ thay đổi.

### 12.2. Vai trò compliance

Compliance đảm bảo đánh giá:

- Được khởi tạo **đủ sớm**, không sau khi hệ thống đã thu dữ liệu.
- Có bản đồ dữ liệu và bên nhận, không chỉ mô tả ý tưởng chung.
- Nêu tác động đối với con người, không chỉ tiền phạt hay doanh thu.
- Có rủi ro vốn có, kiểm soát hiện tại, biện pháp đề xuất và **rủi ro còn lại**.
- Có nhiệm vụ giảm thiểu, người thực hiện, hạn và bằng chứng kiểm thử.
- Có quyết định/điều kiện phát hành đúng thẩm quyền.
- Được đánh giá lại khi thêm SDK, AI, kết hợp dữ liệu hoặc thay bên nhận.

### 12.3. Không dùng điểm rủi ro thay nghĩa vụ bắt buộc

Một bài chấm Likelihood × Impact = 4 **không chứng minh được phép xử lý** nếu hoạt động thiếu căn cứ hoặc chưa đáp ứng yêu cầu bắt buộc. Ngược lại, một hoạt động có vẻ hợp pháp vẫn có thể cần **biện pháp giảm rủi ro đáng kể**.

### 12.4. Giám sát tính độc lập khi có DPO

Nếu pháp luật quy định DPO có vai trò tư vấn/giám sát độc lập, cần tôn trọng cơ chế đó trong quy trình DPIA. Không yêu cầu DPO tự xác nhận **mọi quyết định triển khai đã phù hợp** để xóa trách nhiệm của người quyết định xử lý.

## 13. Sự cố liên quan đến dữ liệu cá nhân

### 13.1. Security incident không tự đồng nhất với mọi privacy violation

Một sự cố có thể liên quan truy cập trái phép, mất tính toàn vẹn hoặc tính sẵn sàng, nhưng cũng có tình huống sử dụng dữ liệu **ngoài mục đích** hoặc gửi sang bên nhận sai dù không có tấn công.

Cần phân loại sự kiện, dữ liệu, người bị ảnh hưởng và nghĩa vụ tương ứng, tránh vội gắn hoặc loại bỏ nhãn “vi phạm dữ liệu” chỉ từ một cảnh báo kỹ thuật.

### 13.2. Trách nhiệm của pháp chế

- Xác định khái niệm sự cố/vi phạm theo luật áp dụng.
- Đánh giá nghĩa vụ, điều kiện và mốc thông báo tới cơ quan hoặc cá nhân khi cần.
- Xem phạm vi dữ liệu, nhóm chủ thể, mức rủi ro và nguồn thông tin cần kiểm chứng.
- Rà nội dung thông báo, hợp đồng và yêu cầu liên quan bên nhận.
- Tư vấn về lưu giữ chứng cứ, bảo toàn hồ sơ và nghĩa vụ trong tranh chấp.
- Xác định tình huống cần tham vấn cơ quan chuyên môn hoặc lãnh đạo.

**Không tự gán một thời hạn 24, 48 hay 72 giờ cho mọi nơi.** Cách tính, nghĩa vụ và điều kiện phải dựa trên luật áp dụng.

### 13.3. Trách nhiệm compliance

- Đảm bảo kênh báo cáo sự cố và người điều phối được xác định.
- Theo dõi thời điểm phát hiện, mốc đánh giá, quyết định và thông báo đã thực hiện.
- Giữ bằng chứng tối thiểu, đúng phân quyền, tránh công khai hồ sơ nhạy cảm.
- Ghi những hành động chặn luồng, khắc phục, thông tin người bị ảnh hưởng và rà soát sau sự cố.
- Theo dõi nguyên nhân hệ thống và bài học để cải thiện kiểm soát.

### 13.4. Điều phối cùng security và incident response

Đội bảo mật chịu trách nhiệm kỹ thuật như cô lập, phân tích nguyên nhân và khắc phục. Pháp chế/compliance cần nhận **thông tin đủ tin cậy, cập nhật liên tục** mà không cản trở xử lý khẩn cấp. Không đợi có tất cả kết quả điều tra mới mở hồ sơ các nghĩa vụ thời hạn có thể phát sinh.

## 14. Chính sách, tiêu chuẩn và quy trình nội bộ

### 14.1. Ba cấp tài liệu không nên lẫn nhau

| Cấp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Chính sách (policy)** | Tổ chức cam kết và yêu cầu gì ở mức nguyên tắc? | Chỉ dùng dữ liệu theo mục đích và căn cứ được xác định. |
| **Tiêu chuẩn/kiểm soát (standard/control)** | Tiêu chí cụ thể nào phải đáp ứng? | Endpoint không được nhận trường ngoài schema được duyệt. |
| **Quy trình/hướng dẫn (procedure/runbook)** | Ai làm gì, khi nào, bằng công cụ nào và bằng chứng nào? | Quy trình rà soát SDK mới, yêu cầu xóa, xử lý sự cố. |

Pháp chế cần rà soát nội dung mang nghĩa vụ pháp lý; compliance thường quản lý **vòng đời tài liệu, điều kiện áp dụng, phiên bản, chủ sở hữu, thời điểm và kiểm tra tuân thủ**.

### 14.2. Tài liệu phải bám vào kiến trúc

Một chính sách nói “xóa khi mục đích kết thúc” chưa đủ nếu backend không có retention trigger hoặc không biết bản sao ở đâu. Chính sách nên có **đường truy vết** đến tiêu chuẩn, công việc kỹ thuật và kết quả kiểm thử.

### 14.3. Quản lý ngoại lệ chính sách

Nếu một đội không thể đáp ứng một kiểm soát nội bộ vào một thời điểm, cần ghi:

- Kiểm soát nào chưa đáp ứng và phạm vi dữ liệu ảnh hưởng.
- Vì sao, trong bao lâu và thay thế bằng biện pháp nào.
- Nghĩa vụ pháp lý bắt buộc có bị ảnh hưởng không.
- Người có quyền phê duyệt theo chính sách.
- Ngày hết hiệu lực, kiểm tra lại và điều kiện thu hồi ngoại lệ.
- Người bị ảnh hưởng có cần được thông tin hoặc xử lý quyền theo luật không.

**Không dùng “exception approved” để hợp thức hóa việc vi phạm nghĩa vụ bắt buộc.**

## 15. Đào tạo và xây dựng văn hóa tuân thủ

### 15.1. Đào tạo theo hành vi công việc

Một bài đào tạo chung “phải bảo mật dữ liệu” không đủ cho kỹ sư API, người quản lý hợp đồng, nhân viên hỗ trợ và nhà phân tích AI. Mỗi vai trò cần biết **quyết định nào họ được phép làm, tình huống nào phải hỏi pháp chế/compliance và cách ghi bằng chứng**.

| Nhóm | Tình huống đào tạo nên có |
| --- | --- |
| Product manager | Mục đích mới, lựa chọn tính năng, đánh giá tác động trước phát hành. |
| Backend/frontend | Thu thập tối thiểu, thông báo đúng thời điểm, purpose gate, log và SDK. |
| Data/AI engineer | Ghép dữ liệu, suy luận, nhà cung cấp, dữ liệu dẫn xuất, xóa và đánh giá ảnh hưởng. |
| Marketing | Mục đích tiếp thị, lựa chọn, phản đối và danh sách không liên hệ. |
| Support/DSR | Nhận diện yêu cầu quyền từ ngôn ngữ đời thường, xác minh tương xứng, hạn. |
| Procurement/vendor manager | Bên nhận, vai trò, hợp đồng, kiểm tra và kết thúc dịch vụ. |
| Security/SRE | Sự cố, log, backup/restore và bảo vệ workflow xóa. |
| Lãnh đạo | Rủi ro còn lại, thẩm quyền quyết định, nguồn lực và trách nhiệm giải trình. |

### 15.2. Compliance theo dõi hiệu quả, không chỉ tỷ lệ hoàn thành

Một khóa học có 100% nhân viên bấm “hoàn thành” không chứng minh mọi người biết xử lý đúng. Nên dùng **tình huống sát công việc, kiểm thử quy trình, phát hiện sai lệch và đánh giá lại**.

### 15.3. Pháp chế giúp diễn giải để người thực thi hiểu

Một quy định dài có thể được chuyển thành câu hỏi kiểm soát:

> “Trước khi đưa dữ liệu người học sang AI, mục đích và căn cứ nào áp dụng, trường nào thực sự cần, nhà cung cấp có dùng tiếp không, người học biết và thực hiện quyền ra sao?”

Nhưng bản hướng dẫn ngắn phải **giữ những điều kiện quan trọng**, không đơn giản hóa bằng cách xóa ngoại lệ pháp lý hoặc đưa ra lời hứa tuyệt đối.

## 16. RACI: ai chịu trách nhiệm trong từng quyết định?

**RACI** là công cụ mô tả trách nhiệm công việc, không phải phân bổ trách nhiệm pháp lý tự động.

- **R – Responsible:** thực hiện công việc.
- **A – Accountable:** chịu trách nhiệm cuối cùng cho quyết định/kết quả trong phạm vi được giao.
- **C – Consulted:** cần tham vấn, góp ý chuyên môn.
- **I – Informed:** cần được thông tin.

Thực hành tốt là có **một A rõ ràng cho mỗi công việc**, nhưng RACI cụ thể phải phản ánh quyền hạn, vai trò pháp lý, mô hình tổ chức và quy định áp dụng.

### 16.1. Ma trận RACI minh họa

| Hoạt động | Product/data owner | Legal | Compliance/privacy office | Engineering/security | Lãnh đạo có thẩm quyền |
| --- | --- | --- | --- | --- | --- |
| Định nghĩa nhu cầu và mục đích | **A/R** | C | C | C | I |
| Phân tích luật/căn cứ và điều kiện | C | **A/R** trong việc đưa ý kiến pháp lý | C | C | I |
| Thiết kế thông báo và luồng người dùng | **A** | C | C | **R** (phối hợp UX) | I |
| Triển khai purpose gate, schema và log | **A** đối với yêu cầu | C | C | **R** | I |
| Quản lý obligation register và kiểm soát | C | C | **A/R** | R tại những kiểm soát được giao | I |
| Vận hành yêu cầu quyền | R nghiệp vụ | C khi cần | **A** cho điều phối theo mô hình minh họa | **R** kỹ thuật | I |
| Thẩm định vendor trước tích hợp | **A** với bên mua/dùng | **R/C** pháp lý | **R/C** kiểm tra tuân thủ | C | I |
| Đánh giá PIA/DPIA | **A** với hoạt động được đề xuất | C | **R** điều phối | R cung cấp bằng chứng | I hoặc A theo phân cấp đặc biệt |
| Phê duyệt rủi ro còn lại | C | C | C | C | **A** |
| Khắc phục phát hiện audit | **A** tại control owner | C | **R** theo dõi | R triển khai | I |

**Lưu ý:** Bảng này chỉ là ví dụ về *phân công nội bộ*, không tự định nghĩa bên chịu trách nhiệm pháp lý theo luật, và có thể khác khi có DPO độc lập hoặc mô hình quản trị riêng. Không để chữ A ở “Legal” làm hiểu nhầm rằng pháp chế chịu trách nhiệm vận hành mọi hệ thống; cũng không để lãnh đạo ký thay những đánh giá pháp lý bắt buộc.

### 16.2. Ví dụ xung đột trách nhiệm

Nhóm product tuyên bố “pháp chế đã duyệt, chúng tôi không cần test”. Pháp chế thực tế chỉ xác nhận điều kiện nếu dữ liệu được giữ tối đa trong phạm vi chính sách và không chia sẻ cho mục đích riêng.

**Cách giải quyết:** hồ sơ duyệt phải ghi **điều kiện**, engineering chịu trách nhiệm triển khai, compliance kiểm tra bằng chứng, product chịu trách nhiệm không bật tính năng khi chưa đủ điều kiện.

### 16.3. RACI không thay thế escalation

Khi legal và product có nhận định khác về một điều kiện quan trọng, không nên để một người sửa dòng bảng RACI rồi tự coi là xong. Cần có kênh đưa vấn đề tới **người có thẩm quyền**, giữ hồ sơ luận cứ, lựa chọn ít rủi ro hơn và quyết định có căn cứ theo quy định.

## 17. Quy trình rà soát quyền riêng tư trước khi phát hành

### 17.1. Privacy review như một cổng quyết định

~~~mermaid
flowchart TD
    A["Ý tưởng tính năng / thay đổi dữ liệu"] --> B["Product mô tả mục đích và giá trị"]
    B --> C["Data/Engineering lập bản đồ thu, dùng, chia sẻ, lưu"]
    C --> D["Legal đánh giá luật, vai trò, căn cứ và nghĩa vụ"]
    D --> E["Privacy/Compliance sàng lọc rủi ro và kiểm soát"]
    E --> F{"Có điều kiện chưa đáp ứng?"}
    F -- "Có" --> G["Giao khắc phục, giới hạn phạm vi hoặc đánh giá sâu"]
    G --> C
    F -- "Không" --> H["Engineering/UX triển khai theo điều kiện"]
    H --> I["QA kiểm tra luồng và bằng chứng"]
    I --> J{"Điều kiện phát hành được xác nhận?"}
    J -- "Chưa" --> G
    J -- "Có" --> K["Người có thẩm quyền quyết định release"]
    K --> L["Compliance giám sát sau release và thay đổi"]
    L --> A
~~~

Quy trình minh họa cho thấy pháp chế và compliance **không thay đội kỹ thuật kiểm thử** hoặc lãnh đạo ra quyết định. Trong tình huống có nghĩa vụ cụ thể chưa đáp ứng, việc “đủ điều kiện” phải được đánh giá từ thực tế, không chỉ dựa trên trạng thái ticket.

### 17.2. Đầu vào tối thiểu của một review

- Chủ tính năng, mô tả nghiệp vụ và nhóm người dùng.
- Mục đích xử lý hiện tại và mục đích được đề xuất.
- Loại dữ liệu, nguồn, mức chi tiết và khả năng liên kết/suy luận.
- Sơ đồ API, SDK, log, queue, warehouse, AI và nơi dữ liệu được gửi.
- Vai trò và bên nhận, bao gồm bên phụ hoặc nhà cung cấp có mục đích riêng.
- Dự kiến căn cứ, thông báo, lựa chọn, quyền và hạn lưu/xóa.
- Rủi ro tác động đến cá nhân, đặc biệt trẻ em/người lao động.
- Thay đổi hệ thống nào cần kiểm thử, ai chịu trách nhiệm và kế hoạch rollout.

### 17.3. Ba loại kết quả review

| Kết quả | Ý nghĩa |
| --- | --- |
| **Đủ điều kiện theo phạm vi đã đánh giá** | Những điều kiện cần thiết đã có bằng chứng; vẫn phải giám sát thay đổi. |
| **Chấp thuận có điều kiện** | Chỉ được bật khi các điều kiện cụ thể đã hoàn tất và được xác minh trước thời điểm được phép. |
| **Chưa đủ điều kiện/không triển khai** | Có khoảng trống pháp lý, rủi ro hoặc kiểm soát chưa giải quyết; cần điều chỉnh và đánh giá lại. |

Không đồng nhất **“Legal reviewed”** với **“Engineering controls verified”**. Cần ghi rõ trạng thái từng phần thay vì một checkbox chung.

## 18. Mẫu hồ sơ đánh giá pháp lý và kiểm soát

### 18.1. YAML minh họa

~~~yaml
review_id: PRIV-LEGAL-COMP-006
feature_ref: ai-course-recommendation-v1
owner: learning-product-team
processing:
  purpose_id: recommend-learning-content
  data_subject_groups:
    - learners
  data_categories:
    - lesson_progress
    - selected_topics
  data_sources:
    - learning-platform
  possible_recipients:
    - reviewed_ai_service
legal_assessment:
  applicable_law_ref: pending_context_review
  processing_role_ref: pending_context_review
  lawful_basis_ref: pending_context_review
  notice_requirements_ref: pending_context_review
  consent_or_choice_analysis_ref: pending_context_review
  rights_and_retention_ref: pending_context_review
  international_transfer_review_ref: pending_if_applicable
privacy_risk:
  screening_status: pending
  impact_assessment_ref: null
compliance_controls:
  - control: approved_field_allowlist
    owner: backend-team
    verification: pending
  - control: vendor_data_use_restrictions
    owner: vendor-manager
    verification: pending
  - control: rights_and_deletion_integration
    owner: data-platform
    verification: pending
release:
  status: blocked_until_conditions_met
  authorized_decision_ref: null
review_triggers:
  - new_data_field
  - new_purpose
  - changed_vendor_terms
  - new_ai_model_or_training_use
  - changed_retention
status: illustrative_not_approved
~~~

Đây là **mẫu học tập**, chưa phải bằng chứng một sản phẩm được phép triển khai. Các giá trị `pending` cần được điền bằng kết quả đánh giá thật, không để công cụ tự thay bằng “approved” khi có người nhấn một nút.

### 18.2. Ghi điều kiện thành kiểm soát kiểm chứng được

**Điều kiện pháp lý:** “Không sử dụng bài tập cá nhân để huấn luyện mô hình khi chưa có căn cứ và điều kiện phù hợp.”

**Kiểm soát kỹ thuật:** cấu hình nhà cung cấp và luồng gửi dữ liệu để tính năng chỉ chuyển các trường đã được phê duyệt; kiểm soát mục đích dùng tiếp theo hợp đồng và kỹ thuật trong khả năng phù hợp.

**Bằng chứng kiểm tra:** danh mục payload, network trace, cấu hình vendor, kiểm tra quyền và thử tình huống không đủ điều kiện.

**Kiểm tra sau release:** phát hiện thay SDK/model, thay điều khoản nhà cung cấp hoặc thêm trường dữ liệu.

Một câu chung “AI dùng an toàn” **không phải tiêu chí kiểm soát đủ rõ**.

### 18.3. Mẫu decision log

~~~json
{
  "decision_id": "PRIV-DEC-DEMO-006",
  "review_ref": "PRIV-LEGAL-COMP-006",
  "decision_scope": "optional-ai-course-recommendation",
  "legal_review": {
    "status": "pending",
    "conditions_ref": null
  },
  "compliance_verification": {
    "status": "pending",
    "evidence_refs": []
  },
  "risk_assessment": {
    "status": "pending",
    "residual_risk_ref": null
  },
  "release_decision": {
    "status": "not_authorized",
    "authorized_by": null,
    "recorded_at": null
  },
  "example_only": true
}
~~~

Hồ sơ cố ý **không phê duyệt** một hoạt động chỉ từ lời mô tả. Các trường `legal_review`, `compliance_verification` và `release_decision` được tách để tránh nhầm nhiệm vụ.

## 19. Tình huống xuyên suốt: nền tảng học tập thêm AI và bảng xếp hạng

### 19.1. Bối cảnh

Nền tảng học tập hiện lưu mã người học, email, tiến độ và kết quả bài kiểm tra để cung cấp chức năng học. Đội sản phẩm đề xuất:

1. Dùng hành vi xem bài để tạo **điểm mức độ tham gia** từng nhân viên.
2. Xuất điểm sang dashboard nhân sự cho người quản lý.
3. Gửi lịch sử học và bài tập sang nhà cung cấp AI để dự đoán ai có nguy cơ không hoàn thành.
4. Giữ dữ liệu sự kiện chi tiết lâu hơn vì có thể có tác dụng cho các dự án tương lai.

Nhóm product muốn phát hành nhanh, cho rằng dữ liệu đã được thu hợp lệ trong tính năng học nên chỉ cần viết thêm vào chính sách quyền riêng tư.

### 19.2. Pháp chế phải hỏi gì?

| Chủ đề | Câu hỏi pháp chế |
| --- | --- |
| Mục đích | Gợi ý bài, chấm điểm lao động và huấn luyện AI có phải cùng mục đích ban đầu không? |
| Căn cứ | Với từng mục đích, căn cứ và điều kiện xử lý nào thật sự phù hợp? |
| Người bị ảnh hưởng | Dữ liệu của người lao động có tác động và chênh lệch quyền lực nào? |
| Minh bạch | Người học được biết việc chấm điểm, bên nhận, đầu vào và hệ quả ra sao? |
| Quyền | Có quyền phản đối, truy cập, sửa, xóa hoặc cơ chế đánh giá quyết định liên quan theo điều kiện áp dụng không? |
| Nhà cung cấp AI | Vai trò, điều khoản dùng tiếp, bên phụ, log, hạn lưu, huấn luyện và chuyển dữ liệu? |
| Thời hạn | Vì sao cần giữ sự kiện chi tiết lâu hơn, theo quy tắc nào và cách xóa? |
| Tác động | Có cần sàng lọc/PIA/DPIA hoặc phê duyệt/điều kiện chuyên môn khác không? |

Nếu chưa trả lời được, pháp chế không nên ghi “approved” chỉ vì đã đọc slide mô tả tính năng.

### 19.3. Compliance phải kiểm tra gì?

- Product có gửi yêu cầu review trước khi dữ liệu đi sang nguồn mới không?
- Data owner đã cung cấp sơ đồ luồng, danh mục trường và bên nhận thực tế chưa?
- Căn cứ/điều kiện đã có ý kiến pháp lý bằng văn bản và còn trong phạm vi không?
- Backend có kiểm tra purpose, quyền và giới hạn export không?
- Có bằng chứng trường ngoài allowlist bị từ chối không?
- Nhà cung cấp AI đã được đánh giá và có điều kiện dùng tiếp/xóa phù hợp chưa?
- Đã rà soát thông báo, lựa chọn và cách phản hồi yêu cầu quyền chưa?
- Rủi ro đối với người lao động và dữ liệu suy luận đã được đánh giá chưa?
- Có hạn lưu, quy tắc xóa và cơ chế không tái tạo bản sao không?
- Người có thẩm quyền phê duyệt điều kiện phát hành và rủi ro còn lại chưa?

### 19.4. Phương án giảm rủi ro trước khi bàn chuyện chấp thuận

Nhóm liên chức năng có thể cân nhắc:

**Phương án A — Không chấm điểm cá nhân:** chỉ dùng thống kê nhóm phù hợp để cải thiện chương trình. Vẫn cần kiểm tra nhóm nhỏ và khả năng tái nhận diện.

**Phương án B — Gợi ý bài học trong nền tảng:** chỉ dùng những trường thực sự cần cho gợi ý, không đưa dữ liệu nhân sự hoặc nội dung bài tập sang bên ngoài nếu không cần.

**Phương án C — Chỉ triển khai xử lý có tác động cao sau đánh giá:** nếu chấm điểm cá nhân thực sự cần và có cơ sở phù hợp, phải xác định người nhận, tác động, giới hạn, độ chính xác, cơ chế giải thích/quyền và kiểm soát thực tế trước triển khai.

**Phương án D — Tạm hoãn luồng AI bên ngoài:** cho đến khi bên nhận, mục đích dùng tiếp, điều kiện chuyển và khả năng thực thi quyền được làm rõ.

Điểm cần nhớ: **Pháp chế và compliance không nhất thiết “giúp viết cách làm cho mọi đề xuất được thông qua”**. Họ phải giúp tổ chức chọn phương án có căn cứ và giảm rủi ro, kể cả **không triển khai** một cách dùng dữ liệu.

### 19.5. Quyết định minh họa

~~~text
Review: PRIV-LEGAL-COMP-006
Scope: Điểm đánh giá cấp cá nhân và kết nối AI bên ngoài
Legal assessment: Chưa đủ thông tin để kết luận điều kiện áp dụng
Compliance verification: Chưa có bằng chứng kiểm soát đầy đủ
Action:
  - Chưa bật pipeline xuất điểm sang HR
  - Chưa gửi bài tập cá nhân sang bên nhận AI mới
  - Đánh giá phương án chỉ dùng thống kê nhóm
  - Làm rõ mục đích, căn cứ, quyền, đối tác và hạn lưu
Release: NOT AUTHORIZED for the new processing scope
~~~

Đây là **kết luận minh họa trong bài học**, không phải phán quyết pháp lý đối với một doanh nghiệp thực. Phạm vi tính năng học tập hiện tại cũng cần được quản trị theo chính sách của nó.

### 19.6. Nếu nhóm kỹ thuật đã bật pipeline trước review?

Đây là tình huống cần **ghi nhận sai lệch hoặc sự cố theo quy trình thích hợp**, xác định dữ liệu đã chuyển, bên nhận, mục đích, hậu quả và nghĩa vụ pháp lý có thể phát sinh. Cần kiểm soát luồng đang diễn ra, đánh giá khả năng khắc phục và ghi bằng chứng; **không chỉ sửa ngày approval về trước** để làm hồ sơ trông hợp lệ.

## 20. Xử lý bất đồng giữa nghiệp vụ, pháp chế và compliance

### 20.1. Không dùng chữ ký như một công cụ chuyển trách nhiệm

**Tình huống:** Product nói “Chỉ cần Legal chịu trách nhiệm”. Legal nói “Chúng tôi chưa thấy payload thật”. Engineering nói “Hợp đồng nhà cung cấp do Procurement giữ”. Compliance nói “Chưa đủ bằng chứng để đóng action”.

Nếu không có cơ chế điều phối, mỗi nhóm có thể nghĩ công việc thuộc về nhóm khác.

**Cách làm:** tách câu hỏi:

1. Vấn đề pháp lý nào chưa được xác định? — Pháp chế chủ trì phân tích.
2. Dữ liệu và luồng thật ra sao? — Chủ hệ thống cung cấp, QA kiểm chứng.
3. Điều kiện kiểm soát nào chưa có? — Compliance xác định và theo dõi với owner.
4. Phương án giảm phạm vi là gì? — Product và kỹ thuật đề xuất.
5. Ai có quyền quyết định khi điều kiện đã đáp ứng? — Theo phân cấp thực tế.
6. Nếu vẫn thiếu nghĩa vụ bắt buộc thì sao? — Không dùng phê duyệt rủi ro để bỏ qua luật.

### 20.2. Dấu hiệu cần chuyển cấp

- Không thống nhất được vai trò các bên hoặc phạm vi luật áp dụng.
- Chưa xác định căn cứ nhưng có yêu cầu phát hành gấp.
- Có dữ liệu nhạy cảm, trẻ em, nhân viên hoặc quyết định tác động đáng kể.
- Nhà cung cấp thay mục đích dùng tiếp hoặc chuyển dữ liệu ngoài phạm vi dự kiến.
- Không thể thực thi quyền xóa/phản đối theo hệ thống đã thiết kế.
- Có khả năng cần thông báo sự cố hoặc phản hồi cơ quan có thẩm quyền.
- Một yêu cầu quyền gần hạn nhưng chưa giải quyết ngoại lệ.
- Control owner đề nghị chấp nhận ngoại lệ ảnh hưởng tới nghĩa vụ bắt buộc.

Cần **ghi nội dung, người chịu trách nhiệm, hạn và quyết định**, tránh tranh luận miệng kéo dài mà sản phẩm vẫn âm thầm chạy.

## 21. Kiểm soát và bằng chứng: từ giấy tờ sang hệ thống

### 21.1. Pháp chế không thể xác nhận tính hợp lệ của dữ liệu không nhìn thấy

Một văn bản có thể nói “Chỉ thu dữ liệu cần thiết”, trong khi API vẫn chấp nhận toàn bộ hồ sơ với số điện thoại, ảnh và thuộc tính không cần cho tính năng. Pháp chế cần điều kiện và mô tả kỹ thuật; compliance cần kiểm chứng rằng **hệ thống đã dùng allowlist/schema hoặc biện pháp tương ứng**.

### 21.2. Các bằng chứng cần cân đối

| Nghĩa vụ/kiểm soát | Bằng chứng có thể hữu ích | Điều chưa đủ |
| --- | --- | --- |
| Giới hạn mục đích | Purpose register, schema, kiểm tra data flow. | Một đoạn chính sách chung. |
| Thu tối thiểu | API contract, allowlist, test request thừa trường. | Câu “Chúng tôi tối thiểu hóa dữ liệu”. |
| Thông báo tại điểm thu | Mock được duyệt, phiên bản, test UX/network. | Chỉ có trang policy trên web. |
| Đồng ý khi áp dụng | Cấu hình lựa chọn, record theo mục đích, test rút lại. | Checkbox chung hoặc cờ `consent=true`. |
| Quyền chủ thể | Hồ sơ yêu cầu, hạn theo quy tắc, tác vụ và kết quả. | Ticket `closed` nhưng backend chưa xử lý. |
| Chia sẻ nhà cung cấp | Hợp đồng, data map, kiểm thử payload, bằng chứng xóa. | DPA được ký nhưng không biết trường được gửi. |
| Lưu giữ/xóa | Retention register, job log tối thiểu, restore test. | Cấu hình TTL ở một bảng. |
| Rủi ro/DPIA | Scenario, biện pháp, owner, kết quả kiểm thử và quyết định. | Một điểm “medium” không có lập luận. |
| Sự cố | Timeline, quyết định, bằng chứng khắc phục/thông báo khi cần. | Chỉ có ticket security “resolved”. |

### 21.3. Đừng tạo thêm dữ liệu nhạy cảm chỉ để chứng minh compliance

Ảnh giấy tờ, email người dùng, bản sao toàn bộ request, prompt AI và dữ liệu quyền riêng tư có thể lọt vào kho audit. Dùng **ID tham chiếu, kết quả kiểm tra, mẫu giả, bản đã che dữ liệu** khi đủ mục đích. Cần quy tắc giữ hồ sơ bằng chứng, quyền xem và biện pháp xóa tương ứng.

## 22. Chỉ số theo dõi tuân thủ và rủi ro

Một chương trình compliance cần đo cả **mức độ bao phủ, hiệu quả kiểm soát, tồn đọng và kết quả đối với người có dữ liệu**.

| Chỉ số | Dùng để phát hiện | Giới hạn |
| --- | --- | --- |
| Tỷ lệ hoạt động có purpose/basis record được rà soát | Khoảng trống hồ sơ xử lý. | Có bản ghi chưa chứng minh hành vi hệ thống phù hợp. |
| Số SDK/API mới chưa qua privacy review | Luồng dữ liệu mới ngoài quy trình. | Phải kiểm tra payload thật để biết mức rủi ro. |
| Tỷ lệ nhà cung cấp có đánh giá và data map | Bên nhận chưa được quản trị. | Hợp đồng có thể lệch với cấu hình thực tế. |
| Số yêu cầu quyền quá hạn | Vấn đề điều phối/hạn. | Cần tính hạn đúng luật và xét kết quả thực chất. |
| Tỷ lệ quyền đã thực thi có kiểm chứng | Chênh lệch ticket với hệ thống. | Còn những nguồn ngoài inventory có thể chưa được kiểm tra. |
| Số dữ liệu quá hạn lưu còn tồn | Việc xóa/hạn chế chưa hoạt động. | Cần có retention policy hợp lệ trước khi chấm. |
| Số ngoại lệ chính sách quá kỳ rà soát | Ngoại lệ trở thành trạng thái thường trực. | Phải xét mức rủi ro và nghĩa vụ thực tế. |
| Tỷ lệ action PIA/DPIA hoàn thành và kiểm thử | Rủi ro còn lại chưa được xử lý. | Đóng action không tự chứng minh hiệu quả. |
| Số sai lệch tái phát sau kiểm toán | Kiểm soát hoặc ownership yếu. | Một số phát hiện mới có thể cho thấy giám sát tốt hơn. |
| Số lần dữ liệu xuất hiện lại sau restore/replay | Khuyết điểm vòng đời/xóa. | Phải phân biệt với dữ liệu được giữ hợp lệ. |
| Tỷ lệ nhân viên giải quyết đúng tình huống đào tạo | Hiệu quả đào tạo thực tế. | Không chỉ đo số người xem hết video. |

### 22.1. Không tối ưu chỉ số theo cách làm mất quyền

Mục tiêu “100% ticket quyền được đóng trước hạn” có thể khuyến khích **từ chối vội, ẩn ticket hoặc ghi nhận xóa khi mới enqueue**. Thước đo tốt cần phân biệt **đã phản hồi đúng hạn, quyết định hợp lệ, thực thi đúng và khiếu nại/sai lệch được khắc phục**.

### 22.2. Báo cáo lãnh đạo cần điều gì?

Thay vì chỉ hiển thị một điểm xanh:

- Nghĩa vụ và kiểm soát nào đang có sai lệch quan trọng?
- Nhóm người dùng và dữ liệu nào có thể bị ảnh hưởng?
- Những rủi ro nào chưa có chủ sở hữu hoặc quá hạn hành động?
- Biện pháp nào đã triển khai, hiệu quả đã được kiểm chứng đến đâu?
- Có cần dừng/giới hạn tính năng hoặc cấp thêm nguồn lực không?
- Quyết định nào thuộc thẩm quyền lãnh đạo, và bằng chứng gì cần trước quyết định?

## 23. Kiểm toán, kiểm tra và xử lý phát hiện

### 23.1. Compliance chuẩn bị bằng chứng, không làm thay kiểm toán độc lập

Một kỳ kiểm tra có thể yêu cầu:

- Danh mục mục đích, căn cứ, bên nhận và quy tắc lưu giữ.
- Policy, procedure, version và người phê duyệt.
- Mẫu yêu cầu quyền và kết quả kiểm chứng.
- Mẫu review SDK, AI, nhà cung cấp hoặc sản phẩm mới.
- Log thay đổi kiểm soát, kiểm thử, sai lệch và khắc phục.
- Bằng chứng đào tạo và phân công ownership.

Compliance nên đảm bảo bằng chứng **tìm được, đầy đủ phạm vi, được bảo vệ và không bị sửa ngược lịch sử**. Không tạo tài liệu giả, backdate approval hoặc xóa phát hiện để có báo cáo đẹp.

### 23.2. Pháp chế có vai trò gì khi phát hiện sai lệch?

Pháp chế xem sai lệch có làm phát sinh nghĩa vụ/thủ tục pháp lý nào không; hỗ trợ đánh giá ảnh hưởng, bên nhận, phản hồi người có dữ liệu, điều kiện giữ chứng cứ và quyết định sửa chính sách/hợp đồng. Compliance điều phối hành động và theo dõi bằng chứng.

### 23.3. Root cause quan trọng hơn vá một ticket

Nếu liên tục phát hiện SDK thu trước thông báo, có thể nguyên nhân là **quy trình release không yêu cầu inventory và kiểm tra network** chứ không phải một kỹ sư quên cập nhật câu chữ. Kế hoạch khắc phục nên sửa **quy trình nguồn**, không chỉ sửa bản thông báo đang lỗi.

## 24. Hướng dẫn xử lý những trường hợp khó

### 24.1. Pháp chế thiếu thông tin kỹ thuật

**Không nên:** ký “đồng ý về mặt pháp lý” với mô tả chưa có trường dữ liệu, nguồn, bên nhận hoặc luồng.

**Nên:** chỉ rõ thông tin cần có, giả định và điều kiện; đề nghị owner cung cấp sơ đồ và kiểm thử. Ghi trạng thái **chưa đủ dữ liệu để kết luận**.

### 24.2. Compliance phát hiện trường dữ liệu mới sau release

**Không nên:** chỉ thêm một dòng vào checklist để hợp thức hóa.

**Nên:** đánh giá mục đích, căn cứ và tác động; xem cần chặn/giảm luồng; cập nhật mapping, notice, kiểm soát và bằng chứng; rà sự cố/nghĩa vụ khi cần.

### 24.3. Nhà cung cấp đổi chính sách dùng dữ liệu

**Không nên:** tự coi điều khoản cũ bao phủ mọi thay đổi.

**Nên:** đánh giá phạm vi dữ liệu, mục đích dùng tiếp, bên nhận phụ, chuyển dữ liệu, thời hạn, quyền và khả năng chấm dứt/đổi cấu hình. Gắn trigger review vào vendor lifecycle.

### 24.4. Dữ liệu người thứ ba trong ticket hỗ trợ

**Không nên:** cho rằng người gửi đã nhìn thấy thông báo thì mọi người trong ảnh/chat đều được thông báo hoặc đã đồng ý.

**Nên:** xác định nguồn thu gián tiếp, dữ liệu người khác, sự cần thiết, quyền truy cập, giảm/che dữ liệu và nghĩa vụ theo luật áp dụng.

### 24.5. Xung đột giữa nghĩa vụ giữ chứng cứ và yêu cầu xóa

**Không nên:** xóa toàn bộ ngay hoặc giữ toàn bộ hồ sơ vô hạn.

**Nên:** pháp chế xác định phần có căn cứ giữ và kỳ rà soát; kỹ thuật tách/lưu hạn chế; compliance theo dõi xóa phần khác và kết thúc ngoại lệ.

### 24.6. Chỉ số báo “đúng hạn” nhưng phản hồi sai nội dung

**Không nên:** coi việc đã gửi email trước hạn là bằng chứng hoàn tất nếu email nói sai phạm vi.

**Nên:** kiểm tra tính chính xác của quyết định và bằng chứng thực thi; khi phát hiện sai lệch, mở quy trình khắc phục và nghĩa vụ phản hồi liên quan.

### 24.7. DPO và người quyết định sản phẩm có bất đồng

**Không nên:** thay đổi vai trò trong bảng RACI để bỏ ý kiến độc lập hoặc giao DPO chịu trách nhiệm cho rủi ro sản phẩm.

**Nên:** giữ ý kiến tư vấn/giám sát, làm rõ nghĩa vụ và người quyết định theo pháp luật và phân cấp, ghi quyết định, điều kiện, hạn khắc phục và escalation khi cần.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Legal đã xác định điều kiện phải hạn chế dữ liệu gửi cho nhà cung cấp AI. Ai phải thực thi điều kiện đó?

**Gợi ý:** Product và engineering/data owner triển khai theo phạm vi, QA kiểm chứng; compliance theo dõi bằng chứng, legal rà vấn đề pháp lý. Legal review không tự thay code.

**Câu 2.** Compliance có thể tự quyết định một mục đích hoàn toàn hợp pháp vì checklist đã có đủ dấu tích không?

**Gợi ý:** Không. Cần phân tích căn cứ/điều kiện pháp lý và hoạt động thực tế, quyết định đúng thẩm quyền. Checklist chỉ hỗ trợ giám sát.

**Câu 3.** Tại sao DPO không nên được mặc định là cùng một vai trò với pháp chế hoặc compliance?

**Gợi ý:** Một số luật quy định nhiệm vụ, độc lập và xung đột lợi ích của DPO riêng; cần xác định mô hình và điều kiện áp dụng thực tế.

**Câu 4.** Hợp đồng với nhà cung cấp đã ký. Có thể cho API gửi toàn bộ hồ sơ người học không?

**Gợi ý:** Không suy ra. Phải kiểm tra mục đích, trường cần thiết, vai trò bên nhận, điều kiện chia sẻ và payload thực tế.

**Câu 5.** Tại sao một ô `parent_consented=true` không đủ cho mọi cách dùng dữ liệu của trẻ?

**Gợi ý:** Cần xác định quyền đại diện, từng mục đích, điều kiện luật áp dụng, phiên bản thông báo, phạm vi lựa chọn và cách rút lại.

**Câu 6.** Yêu cầu quyền chủ thể gửi vào cuối tuần nhưng được tạo ticket vài ngày sau. Mốc nào cần ghi?

**Gợi ý:** Mốc thực sự tiếp nhận, và thời hạn được tính theo quy tắc luật áp dụng; không tự coi ngày tạo ticket là mốc pháp lý.

**Câu 7.** Một API xóa trả HTTP 202. Compliance có thể đóng yêu cầu là đã xóa không?

**Gợi ý:** HTTP 202 có thể chỉ là nhận tác vụ bất đồng bộ; cần theo dõi thực thi và bằng chứng kiểm chứng trong phạm vi cần thiết.

**Câu 8.** Có thể dùng đánh giá “rủi ro thấp” để bỏ qua một nghĩa vụ thông báo bắt buộc không?

**Gợi ý:** Không. Điểm rủi ro và nghĩa vụ bắt buộc là hai vấn đề khác nhau.

**Câu 9.** Khi product muốn dùng tiến độ học để xếp hạng nhân viên, legal/compliance phải làm gì trước?

**Gợi ý:** Xác định mục đích mới, căn cứ, tác động, minh bạch, người nhận, quyền, lưu giữ và khả năng phải đánh giá tác động; kiểm soát và quyết định phát hành có căn cứ.

**Câu 10.** Vì sao không thể coi hợp đồng xử lý dữ liệu là toàn bộ chương trình vendor compliance?

**Gợi ý:** Phải xem payload, bên phụ, thay đổi mục đích, trạng thái quyền và xóa, bằng chứng thực thi.

**Câu 11.** Một dữ liệu đang legal hold có được phép tự động tiếp tục dùng cho marketing không?

**Gợi ý:** Không. Lý do giữ chứng cứ không tự cho phép sử dụng cho mục đích khác; cần giới hạn truy cập/mục đích và rà soát ngoại lệ.

**Câu 12.** Trường hợp nào cần escalation thay vì để một nhóm tự nhấn “approved”?

**Gợi ý:** Chưa đủ căn cứ, có bất đồng quan trọng, rủi ro tác động lớn, nhà cung cấp đổi mục đích hoặc kiểm soát bắt buộc chưa có bằng chứng.

**Câu 13.** Tỷ lệ hoàn thành đào tạo 100% chứng minh chương trình compliance hiệu quả không?

**Gợi ý:** Không. Nên kiểm tra khả năng ra quyết định theo tình huống và sai lệch vận hành thực tế.

**Câu 14.** Tại sao sổ nghĩa vụ phải có liên kết tới control owner và bằng chứng?

**Gợi ý:** Để chuyển nghĩa vụ được giải thích thành hoạt động triển khai, giám sát và kiểm chứng thay vì chỉ là tài liệu.

## 26. Checklist trách nhiệm pháp chế và compliance

Trước khi phê duyệt hoặc tiếp tục một hoạt động xử lý dữ liệu cá nhân:

- [ ] Đã xác định phạm vi pháp luật, pháp nhân, vai trò và những bên quyết định mục đích thực tế.
- [ ] Đã phân biệt nhiệm vụ Legal, Compliance, DPO/privacy office, product, data owner, security và engineering.
- [ ] Có người chịu trách nhiệm pháp lý/chuyên môn cho cách hiểu quy định và người có thẩm quyền cho quyết định release.
- [ ] Sổ nghĩa vụ ghi nguồn, phiên bản, phạm vi, điều kiện, ngoại lệ, owner và cách kiểm chứng.
- [ ] Mỗi hoạt động có mục đích cụ thể, dữ liệu cần thiết, căn cứ và điều kiện đã được đánh giá.
- [ ] Đã đánh giá nguy cơ mở rộng mục đích, dữ liệu suy luận, người lao động, trẻ em và dữ liệu người thứ ba khi liên quan.
- [ ] Đã rà soát thông báo tại điểm thu, bản chi tiết và sự nhất quán với API/SDK thực tế.
- [ ] Cơ chế đồng ý/lựa chọn được phân biệt khỏi thông báo và căn cứ khác; có cách quản lý/rút lại khi áp dụng.
- [ ] Có quy trình quyền chủ thể với mốc nhận, tính hạn theo luật, xác minh tương xứng và thực thi đa hệ thống.
- [ ] Nhà cung cấp và bên nhận có vai trò, điều kiện chia sẻ, dùng tiếp, chuyển dữ liệu, giữ/xóa và bằng chứng phối hợp.
- [ ] Quy tắc thời hạn lưu, hết hạn, legal hold và xóa được gắn với hệ thống thực tế.
- [ ] Có sàng lọc PIA/DPIA và hồ sơ rủi ro còn lại khi cần.
- [ ] Điều kiện pháp lý được chuyển thành kiểm soát kỹ thuật/UX/quy trình rõ ràng với owner cụ thể.
- [ ] Có kiểm thử control tại API, queue, log, warehouse, AI, backup và bên nhận trong phạm vi liên quan.
- [ ] Chưa có control hoặc bằng chứng cần thiết thì không tự chuyển trạng thái “đã duyệt”.
- [ ] RACI chỉ rõ người làm, người chịu trách nhiệm, người tham vấn và người được thông tin; có escalation khi bất đồng.
- [ ] Các ngoại lệ chính sách có căn cứ, thời hạn, người duyệt và lịch rà soát; không dùng để bỏ qua luật.
- [ ] Có kênh báo cáo sự cố và cơ chế đánh giá nghĩa vụ thông báo theo đúng quy định áp dụng.
- [ ] Có chương trình đào tạo theo vai trò và kiểm tra hiệu quả qua tình huống thực tế.
- [ ] Có dashboard về nghĩa vụ, quyền, vendor, retention, phát hiện audit và kế hoạch khắc phục.
- [ ] Bằng chứng compliance được lưu tối thiểu, bảo vệ quyền truy cập và có thời hạn phù hợp.
- [ ] Có trigger review khi đổi mục đích, AI, SDK, dữ liệu, khu vực xử lý, bên nhận, thời hạn hoặc luật.
- [ ] Các quyết định phát hành, hoãn hoặc dừng được ghi rõ căn cứ, phạm vi và người có thẩm quyền.
- [ ] Những trường hợp chưa rõ được đánh dấu chờ đánh giá, không tự khẳng định đã hợp pháp hoặc không còn rủi ro.

Checklist là công cụ giúp tổ chức không bỏ sót trách nhiệm, **không phải bằng chứng tự thân rằng hoạt động đã tuân thủ mọi luật hoặc đã hoàn tất đánh giá pháp lý chuyên môn**.

## 27. Kết luận

**Trách nhiệm của pháp chế là giúp tổ chức hiểu đúng các nghĩa vụ pháp lý, điều kiện và giới hạn xử lý dữ liệu cá nhân. Trách nhiệm của compliance là biến những nghĩa vụ ấy thành cơ chế vận hành có chủ sở hữu, kiểm soát, bằng chứng, giám sát và khắc phục.** Cả hai cần phối hợp cùng chủ sản phẩm, kỹ thuật, bảo mật, data governance, hỗ trợ, quản lý nhà cung cấp và lãnh đạo; không thể chỉ ký một văn bản rồi coi quyền riêng tư đã được bảo đảm.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, bảo vệ quyền riêng tư xuyên suốt vòng đời đòi hỏi pháp chế và compliance cùng nhìn vào **mục đích, thu thập tối thiểu, căn cứ xử lý, minh bạch, quyền chủ thể, Privacy by Design, chia sẻ, lưu giữ, xóa và rủi ro còn lại**. Một quyết định tốt phải **đúng về pháp lý, triển khai được về kỹ thuật và kiểm chứng được khi vận hành**.

**Trước khi một sản phẩm được gắn nhãn “đã qua Legal & Compliance”, hãy hỏi: “Pháp chế đã xác định điều kiện pháp lý nào, ai triển khai các điều kiện đó, compliance kiểm chứng bằng chứng nào và ai chịu trách nhiệm khi thực tế khác với hồ sơ đã duyệt?”**
