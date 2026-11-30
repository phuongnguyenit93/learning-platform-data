# Xác định phạm vi chủ thể chịu ảnh hưởng

> **Chương:** Chủ thể và phạm vi dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong suốt vòng đời dữ liệu cá nhân: xác định mục đích, thu thập tối thiểu, thông báo minh bạch, quyền của chủ thể, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Tình huống xuyên suốt:** Một nền tảng thương mại điện tử tích hợp dịch vụ giao hàng, chăm sóc khách hàng và phân tích hành vi.  
> **Đầu ra:** Một bảng xác định nhóm chủ thể chịu ảnh hưởng, ranh giới xử lý dữ liệu, nguy cơ, biện pháp và các điểm cần xác minh.

## 1. Vì sao phải xác định phạm vi chủ thể chịu ảnh hưởng?

Khi bắt đầu một dự án xử lý dữ liệu cá nhân, câu hỏi “Ứng dụng có bao nhiêu người dùng?” thường **không đủ**. Dữ liệu có thể liên quan đến người mua hàng, người nhận hàng do người khác nhập hộ, khách truy cập chưa đăng nhập, nhân viên hỗ trợ, người xuất hiện trong ảnh, người được nhắc đến trong nội dung tự do và cả người mà hệ thống tạo ra nhận định hoặc điểm số về họ.

**Xác định phạm vi chủ thể chịu ảnh hưởng** là công việc nhận diện, mô tả và kiểm tra **những nhóm cá nhân có dữ liệu được xử lý hoặc có thể chịu tác động từ một hoạt động xử lý**, cùng những điểm trong vòng đời dữ liệu khiến tác động phát sinh. Đây là bước nền của kiểm kê dữ liệu, phân tích rủi ro, thiết kế thông báo, thực thi quyền của chủ thể và đánh giá tác động quyền riêng tư (PIA/DPIA) khi cần.

Ví dụ, một tính năng “gửi quà cho bạn” chỉ có một người đăng nhập nhưng thu hai địa chỉ: email người mua và địa chỉ người nhận. Nếu chỉ kiểm kê tài khoản đăng nhập, dự án bỏ sót người nhận. Nếu ứng dụng tiếp tục chia sẻ thông tin người nhận với đơn vị vận chuyển, lưu trên file xuất và dùng để đề xuất quảng cáo, phạm vi ảnh hưởng còn vượt ra ngoài màn hình đặt hàng.

Một phạm vi được xác định tốt phải trả lời được:

1. **Ai?** Những cá nhân hoặc nhóm cá nhân nào có dữ liệu liên quan?
2. **Vì sao?** Dữ liệu được xử lý cho mục đích cụ thể nào; ai quyết định mục đích đó?
3. **Ở đâu?** Dữ liệu vào và ra khỏi những hệ thống, kênh, đơn vị, quốc gia hoặc môi trường nào?
4. **Khi nào?** Tác động bắt đầu từ bước nào, kéo dài bao lâu, khi nào việc xử lý kết thúc?
5. **Như thế nào?** Các cá nhân có thể được nhận diện, theo dõi, suy luận, chia sẻ, đánh giá hoặc ra quyết định ảnh hưởng đến họ theo cách nào?
6. **Kiểm soát ra sao?** Có thể giảm dữ liệu, minh bạch, hỗ trợ quyền chủ thể, giới hạn truy cập/chia sẻ và kiểm chứng xóa bằng cách nào?

### Mục tiêu sau bài học

Bạn có thể lập một bản kiểm kê nhóm chủ thể gắn với từng luồng dữ liệu; tìm các nhóm **trực tiếp, gián tiếp và bị bỏ sót**; xác định tác động dự kiến và ngoài dự kiến; mô tả những gì đã xác minh hoặc còn chưa chắc chắn; và chuyển kết quả thành yêu cầu Privacy by Design, kiểm thử và đầu vào đánh giá tác động.

## 2. Phân biệt “chủ thể dữ liệu” với “người bị ảnh hưởng”

**Chủ thể dữ liệu (data subject)** là cá nhân đã được xác định hoặc có thể được xác định mà dữ liệu cá nhân liên quan đến, theo khung pháp lý áp dụng. **Người bị ảnh hưởng** là cách diễn đạt hữu ích để nhìn rộng hơn vào hậu quả của hoạt động xử lý: có thể bao gồm chủ thể dữ liệu và trong một số tình huống cả những người chịu hệ quả gián tiếp.

Hai tập hợp không nhất thiết trùng nhau. Một quyết định dựa trên dữ liệu của người A có thể làm thay đổi quyền lợi hoặc hoàn cảnh của người thân B. Tuy nhiên, **chỉ vì B chịu tác động không tự động có nghĩa B là chủ thể dữ liệu của mọi tập dữ liệu đã dùng**. Để xác định quyền và nghĩa vụ pháp lý đối với B, phải xét dữ liệu có liên quan đến B hay không, hoạt động xử lý thực tế và quy định tương ứng. Trong bản đánh giá tác động, nên ghi nhận cả ảnh hưởng rộng hơn mà không đánh đồng các vai trò.

| Nhóm cần xem xét | Ví dụ | Cách ghi vào phạm vi |
| --- | --- | --- |
| **Chủ thể trực tiếp** | Người đăng ký tài khoản cung cấp email | Ghi dữ liệu được thu trực tiếp, mục đích, quyền và kênh thông báo. |
| **Chủ thể được người khác cung cấp thông tin** | Người nhận quà có số điện thoại do người mua nhập | Ghi nguồn gián tiếp, nơi dữ liệu được sử dụng, cách minh bạch và hỗ trợ quyền phù hợp. |
| **Chủ thể xuất hiện ngẫu nhiên trong dữ liệu** | Người qua đường trong ảnh, người được nhắc tên trong ticket | Ghi nơi dữ liệu phi cấu trúc được lưu, khả năng nhận diện và kiểm soát truy cập. |
| **Chủ thể do hệ thống quan sát hoặc suy luận** | Khách truy cập có ID theo dõi; người bị gắn nhãn “nguy cơ rời bỏ” | Xem cả dữ liệu hành vi, mã định danh, nhãn dự đoán, khả năng liên kết. |
| **Người có thể chịu hệ quả gián tiếp** | Thành viên gia đình chịu hệ quả từ điểm đánh giá một người | Ghi ở phần tác động đến bên liên quan; xác minh riêng liệu có xử lý dữ liệu cá nhân về họ không. |
| **Nhóm chưa xác định được danh tính cụ thể** | Người trong bản ghi camera chưa được gắn tên | Nhận diện bằng nhóm và ngữ cảnh; không loại khỏi phạm vi chỉ vì chưa biết họ tên. |

Không cần thu thêm thông tin định danh để “chứng minh” mọi nhóm bị ảnh hưởng. Nhiều khi chỉ cần biết **nhóm, mối liên hệ với luồng xử lý, mục đích và nguy cơ**. Việc cố tạo danh sách đầy đủ tên người từ trước có thể mâu thuẫn với nguyên tắc giảm thiểu dữ liệu.

## 3. Xác định ranh giới đánh giá bằng sáu chiều

Phạm vi không nên chỉ được mô tả bằng “tất cả khách hàng”. Với mỗi tính năng hoặc hoạt động xử lý, hãy đặt ranh giới qua sáu chiều sau:

| Chiều phạm vi | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Hoạt động / mục đích** | Hoạt động nào đang được đánh giá? Có mục đích phụ không? | Đặt hàng, giao hàng, gửi hóa đơn, phân tích hành vi, tiếp thị. |
| **Nhóm cá nhân** | Ai cung cấp, được nhắc đến, bị quan sát, được suy luận hoặc chịu tác động? | Người mua, người nhận, nhân viên, khách không đăng nhập. |
| **Loại và nguồn dữ liệu** | Dữ liệu được nhập trực tiếp, bên khác gửi, cảm biến ghi lại hay hệ thống suy luận? | Form, API đối tác, camera, nhật ký, mô hình dự đoán. |
| **Luồng và bên tham gia** | Dữ liệu đi đến ai, ở đâu, theo cơ chế nào? | API giao hàng, CRM, nhà cung cấp thông báo, kho phân tích. |
| **Thời gian và trạng thái** | Thu lúc nào, lưu bao lâu, kết thúc ra sao, còn bản sao ở đâu? | Sau hoàn tất đơn hàng, hồ sơ đóng, backup luân chuyển. |
| **Bối cảnh và mức tác động** | Nhóm nào dễ chịu bất lợi hoặc thiếu khả năng kiểm soát? | Trẻ em, người lao động, người không có tài khoản, người bị lập hồ sơ. |

Tài liệu phạm vi cần phân biệt rõ **trong phạm vi**, **ngoài phạm vi kèm lý do** và **chưa xác minh**. Không nên ghi một nhóm là “ngoài phạm vi” chỉ vì dữ liệu của họ khó tìm hoặc vì họ không thể đăng nhập để gửi yêu cầu.

### Ba kiểu phạm vi thường bị bỏ quên

**Phạm vi ngoài giao diện:** dữ liệu xuất hiện trong log, bộ nhớ đệm, hàng đợi, bản sao lưu, tệp CSV, môi trường thử nghiệm, kho phân tích hoặc hệ thống hỗ trợ. Người trong các bản ghi ấy vẫn cần được xem xét.

**Phạm vi ngoài tổ chức:** dữ liệu gửi cho đơn vị giao hàng, thanh toán, gửi email, phân tích, lưu trữ hoặc nhà cung cấp phụ. Cần xác định vai trò, mục đích, phạm vi nhận, nơi xử lý và cơ chế kết thúc vòng đời; không mặc định nhà cung cấp chỉ dùng đúng những gì hợp đồng quảng cáo mô tả.

**Phạm vi ngoài mục đích ban đầu:** dữ liệu thu để hoàn tất giao dịch sau này có thể được tái dùng cho đo lường, quảng cáo, đào tạo mô hình hoặc phân tích rủi ro. Mỗi mục đích bổ sung có thể làm thay đổi nhóm bị ảnh hưởng, mức rủi ro, thông báo và điều kiện xử lý.

## 4. Quy trình bảy bước để xác định phạm vi

Quy trình này áp dụng cho thiết kế mới, rà soát hệ thống đang chạy và thay đổi tính năng. Dùng một **phiếu phạm vi chung** có người sở hữu; mỗi bước có đầu ra kiểm chứng.

### Bước 1 — Viết mục đích và mô tả hoạt động xử lý

Bắt đầu bằng các động từ cụ thể: “nhận địa chỉ giao hàng”, “gửi vận đơn”, “dự đoán thời điểm giao”, “lưu lịch sử hỗ trợ”, thay cho câu quá rộng như “nâng cao trải nghiệm”. Phân biệt mục đích bắt buộc để cung cấp chức năng và mục đích bổ sung.

**Đầu ra:** danh sách hoạt động, mục đích, chủ sở hữu, dữ liệu dự kiến và giả định; ghi rõ quyết định nào cần Legal/Privacy xác nhận theo luật áp dụng.

### Bước 2 — Vẽ luồng dữ liệu thực, không chỉ luồng trên màn hình

Lần theo: **nguồn → thu thập → truyền → xử lý → lưu → truy cập → chia sẻ → lưu giữ → xóa**. Hỏi Engineering và Operations về SDK, API, hàng đợi, log, cache, bản sao, dữ liệu xuất thủ công và các bên phụ trợ. Đối chiếu bản thiết kế với payload mẫu và cấu hình hiện có.

**Đầu ra:** sơ đồ luồng dữ liệu với từng hệ thống, tập dữ liệu, người phụ trách và bên nhận; điểm chưa rõ phải được đánh dấu.

### Bước 3 — Với mỗi tập dữ liệu, hỏi “dữ liệu liên quan đến ai?”

Không suy đoán chủ thể bằng tên bảng. Hãy xét quan hệ trong bản ghi: ai là người tạo, người sử dụng, người được nhắc, người nhận, người bị chụp hình, người bị phân loại hoặc người có thể được nhận diện khi liên kết mã định danh.

Một bản ghi có thể liên quan đến **nhiều chủ thể**. Ví dụ, ticket “Khách An phản ánh người giao hàng Bình liên hệ muộn” liên quan đến cả An và Bình; người nhập ticket không nhất thiết là chủ thể duy nhất.

**Đầu ra:** danh sách nhóm chủ thể gắn với từng tập dữ liệu và quan hệ cụ thể (người mua, người nhận, nhân viên, người được nhắc tên...). Đánh dấu quan hệ nhiều–nhiều, nguồn gián tiếp và dữ liệu phi cấu trúc.

### Bước 4 — Tìm chủ thể bị quan sát, suy luận hoặc gián tiếp liên quan

Kiểm tra dữ liệu được tạo **sau khi thu thập**: điểm đánh giá, hồ sơ sở thích, phân nhóm, dự đoán, nhật ký chống gian lận, dữ liệu vị trí, ID thiết bị. Đánh giá khả năng nhận diện gián tiếp khi ghép nhiều nguồn, kể cả khi không có tên/email trong tập dữ liệu.

Tách riêng nhóm chịu ảnh hưởng rộng hơn nhưng chưa chứng minh được dữ liệu cá nhân liên quan đến họ; ghi nhận để đánh giá rủi ro thay vì tự khẳng định quyền pháp lý.

**Đầu ra:** các nhóm bổ sung, dạng dữ liệu suy luận, hệ quả có thể xảy ra và mức chắc chắn của kết luận.

### Bước 5 — Xem hoàn cảnh, sự bất cân xứng và hậu quả đối với cá nhân

Cùng một trường dữ liệu có thể tạo rủi ro khác nhau đối với các nhóm. Lịch sử truy cập của nhân viên có thể liên quan đến giám sát nơi làm việc; dữ liệu học tập của trẻ em có thể đòi hỏi cân nhắc đặc biệt; vị trí liên tục có thể bộc lộ sinh hoạt; nhãn rủi ro tự động có thể ảnh hưởng tới cơ hội tiếp cận dịch vụ.

Hỏi: ai có ít khả năng biết hoặc phản đối xử lý; ai không trực tiếp dùng dịch vụ; ai có thể chịu thiệt hại đáng kể nếu thông tin bị tiết lộ, suy luận hoặc áp dụng sai?

**Đầu ra:** mô tả tác động đối với từng nhóm, nguy cơ, mức ưu tiên và biện pháp cần xem xét. Không suy ra yêu cầu pháp lý cụ thể chỉ từ tên nhóm; kiểm tra quy định áp dụng.

### Bước 6 — Xác định cách tiếp cận, minh bạch và thực hiện quyền

Đối với từng nhóm chủ thể, xác định liệu họ có được thông báo phù hợp không, có kênh liên hệ không, làm sao xác minh yêu cầu, xác định bản ghi liên quan, kiểm tra người đại diện và tránh lộ dữ liệu của chủ thể khác. Nhóm không có tài khoản cần phương án khác với nút “Xóa tài khoản”.

Đồng thời kiểm tra bên thứ ba và nơi lưu thứ cấp để bảo đảm yêu cầu hợp lệ có thể được xử lý nhất quán, có theo dõi lỗi và phản hồi. Quyền, ngoại lệ và thời hạn phụ thuộc bối cảnh pháp lý thực tế.

**Đầu ra:** ma trận nhóm chủ thể – kênh thông tin – quyền liên quan – cách xác minh – chủ sở hữu – hệ thống thực hiện.

### Bước 7 — Chốt phạm vi, ghi điểm mở và tạo cơ chế cập nhật

Tổ chức một buổi xác minh với Product, Engineering/Data, Security, Legal/Privacy và Operations/Support khi cần. Ghi rõ phạm vi được xác minh, giả định, nhóm chưa rõ, rủi ro còn lại, biện pháp, người phụ trách và điều kiện kích hoạt đánh giá lại: đổi mục đích, thêm trường, thêm SDK, nhà cung cấp, nhóm người hoặc thời hạn lưu.

**Đầu ra:** phiên bản phạm vi được review kèm bằng chứng, mốc rà soát và các quyết định có thẩm quyền. Tài liệu “đã hoàn thành” không có nghĩa tất cả rủi ro đã biến mất.

### Sơ đồ công việc

~~~mermaid
flowchart TD
    A["Mục đích và hoạt động xử lý"] --> B["Bản đồ nguồn, luồng và nơi lưu"]
    B --> C["Nhóm chủ thể trong từng tập dữ liệu"]
    C --> D["Nhóm gián tiếp, dữ liệu suy luận,<br/>người ngoài tài khoản"]
    D --> E["Tác động, mức dễ tổn thương<br/>và rủi ro"]
    E --> F["Thông báo, quyền, chia sẻ,<br/>retention và xóa"]
    F --> G["Phạm vi có bằng chứng,<br/>điểm mở và người phụ trách"]
    G --> H{"Thay đổi mục đích,<br/>dữ liệu hoặc bên nhận?"}
    H -->|"Có"| A
    H -->|"Không"| I["Giám sát và rà soát định kỳ"]
~~~

## 5. Kỹ thuật tìm các nhóm chủ thể bị bỏ sót

### 5.1. Đọc quan hệ thay vì chỉ đọc bảng người dùng

Một bảng đơn hàng có thể có khóa người mua, người nhận, người bán, nhân viên tạo phiếu và người giao hàng. Phải xét mối liên hệ **bản ghi – vai trò – cá nhân**, kể cả khi một vai trò không có trường ID riêng. Tên ở ô ghi chú hoặc số điện thoại giao hàng vẫn có thể liên quan đến một cá nhân.

Hãy lập một bảng quan hệ tối thiểu:

| Tập dữ liệu | Quan hệ với cá nhân | Nguồn | Có tài khoản bắt buộc? |
| --- | --- | --- | --- |
| Đơn hàng | Người mua, người nhận, người giao | Người mua và đối tác giao hàng | Không với người nhận/người giao |
| Ticket hỗ trợ | Người yêu cầu, người bị nhắc, nhân viên hỗ trợ | Người gửi, nhân viên ghi chú | Không phải mọi người được nhắc đều có tài khoản |
| Sự kiện phân tích | Người có thiết bị/phiên liên quan | SDK, trình duyệt, máy chủ | Không |
| Hồ sơ tuyển dụng | Ứng viên, người giới thiệu, người đánh giá | CV, người tuyển dụng, công cụ sàng lọc | Không |
| Ảnh và bản ghi âm | Người được nhận diện trong nội dung | Camera, tải lên, ghi âm | Không |

### 5.2. Truy vết dữ liệu phi cấu trúc

Ảnh, video, PDF, email, chat, lịch sử thay đổi và ghi chú tự do thường chứa thông tin nhiều người. Không cần đọc toàn bộ dữ liệu thật để tự động “phát hiện tên” nếu chưa có mục đích và biện pháp phù hợp; trước tiên hãy kiểm tra **kiểu nội dung, nơi lưu, mức truy cập và khả năng có dữ liệu của bên thứ ba**. Dùng dữ liệu mô phỏng để thiết kế kiểm thử.

### 5.3. Kiểm tra khả năng nhận diện gián tiếp

Mã khách truy cập, địa chỉ IP, ID thiết bị, vị trí, chuỗi sự kiện và dữ liệu theo thời gian có thể nhận diện hoặc liên kết một người khi kết hợp với nguồn khác. **Bút danh không đồng nghĩa ẩn danh.** Nếu còn bảng ánh xạ hoặc phương tiện hợp lý để liên hệ bản ghi với cá nhân, phải đánh giá như dữ liệu có khả năng liên quan đến chủ thể.

Với dữ liệu tổng hợp, kiểm tra nhóm quá nhỏ, dữ liệu ngoại lệ hoặc khả năng đối chiếu dữ liệu ngoài hệ thống. Không tự kết luận “không có cá nhân” chỉ vì báo cáo không hiển thị tên.

### 5.4. Đi theo những quyết định được tạo ra từ dữ liệu

Không chỉ hỏi ai có dữ liệu đầu vào; hãy hỏi **hệ thống quyết định, xếp hạng, định giá, gợi ý hoặc từ chối điều gì về ai**. Một điểm gian lận gắn với tài khoản có thể tác động tới chủ tài khoản. Nếu điểm đó làm thay đổi điều kiện giao hàng hoặc quyền lợi của người nhận, nên ghi nhận hệ quả đối với người nhận và xác minh có xử lý dữ liệu của họ không.

### 5.5. Kiểm tra đối tác và hoạt động sau khi hoàn tất giao dịch

Đơn hàng hoàn tất nhưng dữ liệu có thể còn ở nền tảng giao vận, kho phân tích, file xuất kế toán, lịch sử chat hoặc backup. Chủ thể dữ liệu không biến mất chỉ vì trạng thái nghiệp vụ đã chuyển sang “Đã hoàn thành”. Đánh giá phạm vi theo **toàn bộ vòng đời**, kể cả các bản sao và việc xóa.

## 6. Ví dụ xuyên suốt: nền tảng thương mại điện tử giao quà

Giả sử tính năng cho phép **người mua đặt quà cho người khác**. Người mua nhập người nhận và địa chỉ giao hàng; hệ thống chuyển thông tin cần thiết cho nhà vận chuyển, lưu trạng thái giao và ticket hỗ trợ. Nhóm sản phẩm còn muốn đo tỷ lệ giao hàng thành công và đề xuất ưu đãi.

~~~mermaid
flowchart LR
    B["Người mua<br/>(chủ tài khoản)"] --> O["Đơn hàng"]
    R["Người nhận<br/>(có thể không có tài khoản)"] -.-> O
    O --> D["Đơn vị giao hàng"]
    O --> CRM["Hệ thống hỗ trợ"]
    D --> O
    CRM --> T["Ticket và ghi chú"]
    O --> AN["Kho số liệu"]
    T --> AN
    AN --> K["Báo cáo / phân tích"]
    V["Nhân viên vận hành"] --> CRM
~~~

**Dấu chấm nét đứt** ở người nhận biểu thị quan hệ dữ liệu đến từ người mua, không hàm ý người nhận đã tương tác trực tiếp với hệ thống.

### Bảng xác định phạm vi ban đầu

| Nhóm chủ thể | Dữ liệu / nguồn | Liên quan trực tiếp hay gián tiếp | Mục đích và điểm xử lý | Nguy cơ cần đánh giá |
| --- | --- | --- | --- | --- |
| **Người mua** | Email, tài khoản, lịch sử mua, thanh toán; do họ hoặc bên thanh toán cung cấp | Trực tiếp và dữ liệu phát sinh | Đặt hàng, hóa đơn, hỗ trợ, phân tích nếu có điều kiện | Tái dùng lịch sử cho quảng cáo, lộ giao dịch, giữ quá hạn |
| **Người nhận quà** | Tên, số điện thoại, địa chỉ; người mua nhập | Dữ liệu gián tiếp, có thể không có tài khoản | Giao hàng, liên hệ khi giao, xác minh đã nhận | Thiếu minh bạch, khó yêu cầu chỉnh sửa/xóa, chia sẻ quá rộng |
| **Nhân viên giao hàng** | Mã nhân viên, trạng thái, thời gian, tuyến và ghi chú giao | Đối tác gửi hoặc hệ thống tạo | Phối hợp giao, chất lượng dịch vụ | Theo dõi quá mức, đánh giá sai, lưu vị trí dài hạn |
| **Nhân viên hỗ trợ** | Tài khoản làm việc, nhật ký thao tác, ghi chú phản hồi | Dữ liệu vận hành phát sinh | Xử lý yêu cầu và kiểm tra trách nhiệm | Truy cập/giám sát vượt nhu cầu, lộ thông tin riêng |
| **Người khác được nhắc trong ticket** | Tên, điện thoại, tình huống do người gửi kể | Gián tiếp, không dự kiến trước | Nội dung hỗ trợ tự do | Bị lộ hoặc giữ mà không có lý do rõ |
| **Khách ghé website chưa đăng nhập** | IP/ID phiên/sự kiện nếu được thu | Hệ thống quan sát, có thể nhận diện gián tiếp | Vận hành, chống lạm dụng, analytics nếu có | Theo dõi ngoài dự kiến, liên kết hồ sơ chéo |

**Lưu ý:** Cột “trực tiếp/gián tiếp” ở đây mô tả cách dữ liệu đi vào hệ thống; nó **không chia chủ thể thành người có quyền và người không có quyền**. Quyền và nghĩa vụ phải xem xét theo quy định áp dụng, vai trò và hoạt động xử lý cụ thể.

### Phân tích một yêu cầu từ người không có tài khoản

Người nhận quà muốn sửa số điện thoại giao hàng. Họ biết mã đơn nhưng không sở hữu tài khoản đặt hàng. Product/Support cần có kênh tiếp nhận phù hợp; Security giúp thiết kế xác minh tương xứng; Engineering tìm bản ghi ở hệ thống đặt hàng và đơn vị giao vận; Legal/Privacy xác định phạm vi quyền và điều kiện áp dụng.

Không cung cấp lịch sử mua, chi tiết thanh toán hoặc địa chỉ khác của người mua chỉ vì người yêu cầu biết mã đơn. Đồng thời, không buộc người nhận tạo tài khoản và nộp thêm quá nhiều thông tin cá nhân nếu có cách xác minh ít dữ liệu mà đủ tin cậy. Nếu yêu cầu hợp lệ và đang còn có thể thay đổi luồng giao hàng, cần biết **cập nhật ở những hệ thống nào và bên nhận nào**, cách kiểm tra hoàn tất và cách phản hồi.

### Khi đổi mục đích sang tiếp thị

Email của người mua có thể đang được dùng để gửi hóa đơn. Việc dùng lịch sử đơn hàng để lập phân khúc quảng cáo là **một hoạt động cần xác định và đánh giá riêng**. Số điện thoại người nhận được thu để giao hàng không vì thế tự động trở thành dữ liệu có thể dùng cho quảng cáo. Thay đổi mục đích có thể đòi hỏi rà soát căn cứ, thông báo, quyền, chia sẻ, retention và đánh giá tác động theo bối cảnh. Khi đó bảng phạm vi phải được cập nhật, kể cả nhóm có dữ liệu được suy luận.

## 7. Đánh giá mức độ ảnh hưởng đối với từng nhóm

Một bản kiểm kê cho biết **ai có thể liên quan**. Đánh giá tác động tiếp tục hỏi **điều gì có thể xảy ra với họ**. Nên xem cả hệ quả từ việc xử lý đúng theo chức năng nhưng quá mức và từ việc sử dụng sai/lộ dữ liệu.

| Nguy cơ | Hậu quả có thể xảy ra với cá nhân | Ví dụ chỉ báo/kiểm soát |
| --- | --- | --- |
| **Thiếu minh bạch** | Không biết dữ liệu bị thu, suy luận hoặc chia sẻ; khó thực hiện quyền | Xem nguồn gián tiếp, kênh thông báo, nơi giải thích mục đích |
| **Thu thập vượt nhu cầu** | Bị theo dõi hoặc lộ thêm dữ liệu không phục vụ mục đích | Loại trường thừa, giảm chi tiết sự kiện, hạn chế tracking |
| **Liên kết và tái nhận dạng** | Hành vi được ghép giữa ngữ cảnh, có thể suy ra danh tính hoặc thông tin nhạy cảm | Hạn chế khóa liên kết, tách mục đích, kiểm soát truy cập |
| **Suy luận/đánh giá không chính xác** | Bị phân loại sai, mất cơ hội hoặc chịu đối xử bất lợi | Đánh giá chất lượng, kiểm tra tác động, cơ chế xem xét phù hợp |
| **Tiết lộ sai người** | Dữ liệu của người nhận, nhân viên hoặc người trong ticket bị người khác xem | Phân quyền theo quan hệ, che dữ liệu, xác minh khi trả bản sao |
| **Chia sẻ ngoài phạm vi** | Dữ liệu được bên nhận dùng cho mục đích ngoài mong đợi | Kiểm soát payload, hợp đồng và việc sử dụng của nhà cung cấp |
| **Lưu giữ quá lâu hoặc xóa thiếu** | Dấu vết cá nhân tồn tại và bị dùng ngoài thời gian cần thiết | Lịch lưu giữ, xóa ở kho phụ, giám sát job và backup |
| **Khó thực hiện quyền** | Người không có tài khoản không tìm được đường yêu cầu hoặc bị từ chối sai | Kênh yêu cầu riêng, kiểm tra điều kiện, quy trình theo dõi |

### Nhóm nào cần ưu tiên kiểm tra sâu?

Ngoài số lượng người, cân nhắc **khả năng cá nhân bị nhận diện, tính nhạy cảm của dữ liệu, sự bất cân xứng quyền lực, độ khó kiểm soát, quy mô theo dõi, mức tác động của quyết định và khả năng đảo ngược hậu quả**. Trẻ em, người có dữ liệu sức khỏe, người lao động bị giám sát, cá nhân được mô hình chấm điểm và người không có tài khoản có thể cần chú ý đặc biệt tùy ngữ cảnh.

Có thể dùng thang định tính:

- **Tác động thấp:** ảnh hưởng hạn chế, có thể khắc phục dễ dàng, ít dữ liệu, ít người nhận.
- **Tác động vừa:** gây phiền toái hoặc ảnh hưởng đáng kể tới lựa chọn, kỳ vọng, quyền riêng tư; cần biện pháp và theo dõi.
- **Tác động cao:** có thể gây bất lợi nghiêm trọng, khó khắc phục, tác động quyền lợi đáng kể hoặc tiết lộ thông tin rất nhạy cảm.

Mức tác động cần đánh giá **từ góc nhìn của người bị ảnh hưởng**, không chỉ từ mức thiệt hại vận hành của doanh nghiệp. Khả năng xảy ra, mức nghiêm trọng và độ chắc chắn của bằng chứng nên được ghi riêng. Một số ít người chịu hậu quả rất nặng vẫn có thể là rủi ro cần ưu tiên hơn một nhóm đông với ảnh hưởng nhỏ.

Đây là khung định hướng học tập; không thay thế phương pháp đánh giá rủi ro, PIA/DPIA bắt buộc hoặc các tiêu chí pháp lý thuộc tổ chức.

## 8. Từ phạm vi đến yêu cầu Privacy by Design

Khi đã xác định được các nhóm chủ thể, cần biến kết quả thành yêu cầu thiết kế và kiểm thử được:

### 8.1. Xác định mục đích và giảm thiểu

Với mỗi nhóm, tự hỏi liệu dữ liệu cá nhân có **thực sự cần** cho chức năng hay có thể dùng dữ liệu tổng hợp, biến giả danh ngắn hạn hoặc dữ liệu ít chi tiết hơn. Ví dụ, đánh giá tỷ lệ giao hàng thành công có thể thực hiện bằng tổng số đơn theo vùng và trạng thái mà không xuất toàn bộ địa chỉ người nhận cho nhóm phân tích.

### 8.2. Thông báo và kênh liên hệ

Nhóm trực tiếp tương tác có thể được thông tin trong biểu mẫu; nhóm được người khác nhập hộ có thể cần phương án khác theo điều kiện áp dụng. Mục tiêu là tránh tình trạng mọi cơ chế minh bạch và quyền chỉ tồn tại sau đăng nhập. Phải xác minh nghĩa vụ và ngoại lệ theo quy định, không mặc định cùng một hình thức cho tất cả trường hợp.

### 8.3. Quyền truy cập và tách dữ liệu nhiều người

Một người mua có thể xem tiến độ đơn của họ, nhưng không mặc nhiên được xem toàn bộ hồ sơ hoặc lịch sử giao hàng của người nhận. Nhân viên hỗ trợ chỉ cần trường phù hợp chức năng; ghi chú có thể được che hoặc hạn chế truy cập theo ngữ cảnh. Kiểm thử API theo **quan hệ giữa yêu cầu, bản ghi và từng chủ thể**, thay vì chỉ dựa vào quyền của chủ tài khoản.

### 8.4. Giới hạn chia sẻ

Mỗi bên nhận chỉ nên nhận dữ liệu cần thiết cho mục đích đã xác định, có vai trò và điều kiện rõ. Đơn vị vận chuyển có thể cần địa chỉ giao, nhưng nền tảng thống kê không đương nhiên cần địa chỉ chính xác hay số điện thoại. Kiểm tra trường thực tế trong payload, nhà cung cấp phụ và cách kết thúc quyền truy cập.

### 8.5. Retention, xóa và dữ liệu còn sót

Thiết kế thời hạn theo **mục đích và nhóm dữ liệu**, có thời điểm bắt đầu tính, ngoại lệ cần xác minh và hành động hết hạn. Đối với yêu cầu xóa hoặc sửa hợp lệ, hệ thống cần tìm được quan hệ đến cá nhân trong kho chính, công cụ phân tích, log, cache, file xuất và các bên xử lý liên quan. Với bản sao lưu không thể xóa chọn lọc ngay, cần chính sách vòng quay, hạn chế truy cập và ngăn tái kích hoạt dữ liệu không còn được phép xử lý sau khôi phục.

### 8.6. Đánh giá tác động

Khi nhóm chịu ảnh hưởng mở rộng, dữ liệu nhạy cảm hơn, hoạt động theo dõi dày đặc hơn hoặc có quyết định tự động ảnh hưởng đáng kể, đưa các thay đổi vào đánh giá rủi ro quyền riêng tư. Legal/Privacy cần xác định khi nào bắt buộc PIA/DPIA hoặc yêu cầu pháp lý khác. Phần phạm vi là đầu vào quan trọng: **không thể đánh giá đầy đủ tác động khi chưa biết ai có thể bị ảnh hưởng**.

## 9. Phân vai để xác nhận phạm vi

| Vai trò | Thông tin đóng góp | Việc cần xác nhận |
| --- | --- | --- |
| **Product/Business** | Mục đích, quy trình người dùng, người không trực tiếp dùng dịch vụ, quyết định sản phẩm | Nhóm người hưởng lợi/bị ảnh hưởng, dữ liệu cần thiết, mục đích phụ |
| **Engineering/Data** | Kiến trúc, schema, API, ID liên kết, log, dữ liệu suy luận và nhà cung cấp | Sơ đồ luồng, nơi lưu, nơi nhận, khả năng tìm bản ghi theo người |
| **Legal/Privacy** | Vai trò xử lý, căn cứ, phạm vi quyền, minh bạch, ngoại lệ, đánh giá tác động | Nghĩa vụ cần xác minh cho từng nhóm và các điểm cần quyết định |
| **Security** | Phân quyền, điểm tin cậy, khả năng tái nhận dạng, truy cập trái quyền | Biện pháp bảo vệ và kịch bản rủi ro kỹ thuật đối với các nhóm |
| **Operations/Support/QA** | Quy trình yêu cầu, nhà cung cấp, bản sao, hành vi hệ thống thực | Cách vận hành, kiểm thử quyền, retention/xóa và phát hiện ngoại lệ |

Mỗi nhóm ghi bằng chứng phần mình biết và chuyển các điểm chưa chắc chắn cho người phụ trách; **không một đội đơn lẻ nên suy đoán toàn bộ phạm vi** chỉ từ giao diện hoặc schema. Ma trận trách nhiệm và quyền phê duyệt cụ thể phụ thuộc cơ cấu tổ chức.

## 10. Mẫu tài liệu xác định phạm vi

### 10.1. Phiếu thông tin đầu vào

Mẫu YAML sau mô tả **cấu trúc tài liệu học tập**, không phải chuẩn pháp lý hoặc biểu mẫu bắt buộc. Các giá trị là ví dụ và phải thay theo hệ thống được kiểm tra.

~~~yaml
feature: "Giao quà cho người nhận không có tài khoản"
purpose:
  - "Xử lý đơn hàng và chuyển quà"
  - "Hỗ trợ sự cố giao hàng"
owners:
  product: "<đầu mối>"
  engineering: "<đầu mối>"
  privacy: "<đầu mối>"
  security: "<đầu mối>"
scope:
  included_processes:
    - "checkout"
    - "fulfillment"
    - "customer_support"
    - "retention_and_deletion"
  excluded_processes:
    - name: "marketing_personalization"
      reason: "Mục đích khác, chưa được đưa vào thay đổi này"
      review_trigger: "Nếu sản phẩm muốn bổ sung cá nhân hóa"
  subject_groups:
    - group: "buyer"
      data_source: "direct"
      relationships: ["order", "account"]
      data: ["email", "order_history"]
    - group: "recipient"
      data_source: "provided_by_buyer"
      relationships: ["order", "delivery"]
      data: ["name", "phone", "delivery_address"]
    - group: "support_agent"
      data_source: "system_generated"
      relationships: ["support_ticket"]
      data: ["staff_id", "action_log"]
data_recipients: ["shipping_provider", "support_system"]
storage_locations: ["orders_database", "ticket_system", "backups"]
retention: "<mục đích, điều kiện hết hạn và ngoại lệ cần xác minh>"
notice_and_rights: "<kênh và cách xử lý theo nhóm chủ thể>"
risk_assessment: "<tác động và biện pháp theo từng nhóm>"
open_questions:
  - question: "Bên vận chuyển lưu số điện thoại sau giao hàng bao lâu?"
    owner: "<đầu mối nhà cung cấp>"
    status: "unverified"
review_triggers: ["new_data_field", "new_recipient", "new_purpose"]
~~~

Tài liệu này mô tả **nhóm và quan hệ**, không đòi thu danh tính thật của toàn bộ cá nhân. Khi hoàn thành, cần điền nguồn bằng chứng: tài liệu xử lý, khảo sát luồng, cấu hình, hợp đồng hoặc kết quả kiểm thử.

### 10.2. Ma trận chủ thể – hoạt động – tác động

Một hàng ứng với một **nhóm chủ thể trong một hoạt động xử lý**. Cùng một nhóm có thể có nhiều hàng nếu mục đích, bên nhận hoặc hậu quả khác nhau.

| Trường thông tin | Cách ghi |
| --- | --- |
| Nhóm chủ thể | Tên nhóm, mô tả và cách nhóm được đưa vào luồng |
| Hoạt động/mục đích | Động từ và kết quả xử lý cụ thể |
| Nguồn, dữ liệu và cách nhận diện | Thu trực tiếp/gián tiếp/quan sát/suy luận; khả năng liên kết |
| Quan hệ với các chủ thể khác | Ví dụ người mua–người nhận, học viên–giáo viên, ứng viên–người giới thiệu |
| Các hệ thống/bên nhận | Điểm vào, lưu, truyền, nhà cung cấp, bản sao |
| Minh bạch và quyền | Kênh, cách xác minh, trách nhiệm xử lý, vấn đề pháp lý cần kiểm tra |
| Rủi ro với cá nhân | Tình huống, mức tác động, khả năng, những gì chưa rõ |
| Kiểm soát | Giảm dữ liệu, phân quyền, giới hạn mục đích, chia sẻ, retention/xóa |
| Bằng chứng và người phụ trách | Liên kết tài liệu, test case, quyết định, mốc rà soát |

**Ví dụ một hàng hoàn chỉnh:**

| Nhóm | Hoạt động | Dữ liệu và nguồn | Tác động | Biện pháp/bằng chứng |
| --- | --- | --- | --- | --- |
| Người nhận không có tài khoản | Chuyển dữ liệu cho nhà vận chuyển để giao hàng | Tên, điện thoại, địa chỉ do người mua nhập | Tiếp cận thông tin hạn chế; khó yêu cầu sửa; có nguy cơ bị dùng ngoài giao hàng | Chỉ chia sẻ trường cần thiết; xác minh hợp đồng, thời hạn giữ; quy trình yêu cầu không cần tài khoản; kiểm thử payload và xóa |

### 10.3. Cách ghi phạm vi chưa xác minh

Không dùng kết luận “không có vấn đề” khi thiếu bằng chứng. Ghi theo công thức: **điều chưa rõ → rủi ro nếu giả định sai → người xác minh → nguồn bằng chứng dự kiến → thời điểm cần có kết luận**.

Ví dụ: “Chưa biết SDK phân tích có thu ID thiết bị ổn định hay không → có thể bổ sung nhóm khách chưa đăng nhập và tăng khả năng theo dõi → Engineering kiểm tra request thực tế, Privacy rà soát mục đích và thông báo → cần kết luận trước khi phát hành.”

## 11. Các trường hợp biên cần phân tích cẩn trọng

### 11.1. Người không dùng dịch vụ nhưng có dữ liệu trong hệ thống

Người nhận hàng, người giới thiệu ứng viên, người xuất hiện trong ảnh hoặc người được nhắc trong tài liệu đều có thể là chủ thể dữ liệu. Phải kiểm tra nghĩa vụ thông báo và quyền theo bối cảnh; không mặc nhiên mọi người đều phải tạo tài khoản hay nhận cùng một loại thông báo.

### 11.2. Một bản ghi về nhiều người

Ảnh nhóm, đơn hàng mua hộ, cuộc trò chuyện và ticket hỗ trợ có thể liên quan đến nhiều cá nhân. Khi một người yêu cầu truy cập hoặc xóa, hệ thống phải đánh giá phạm vi quyền, nghĩa vụ lưu và quyền lợi của người khác. **Không đưa toàn bộ dữ liệu của bên thứ ba vào bản xuất** chỉ vì tất cả nằm trong cùng một record.

### 11.3. Tập dữ liệu tổng hợp và nhóm rất nhỏ

Báo cáo “doanh thu theo khu vực” có thể không xác định cá nhân nếu được tổng hợp phù hợp, nhưng báo cáo “một nhân viên duy nhất tại điểm bán A” có thể dễ suy ra người liên quan. Phải đánh giá điều kiện nhận diện và khả năng kết hợp với dữ liệu khác; không áp dụng một nhãn “ẩn danh” vĩnh viễn cho mọi bản tổng hợp.

### 11.4. Hồ sơ suy luận và quyết định tự động

Một điểm chấm rủi ro gắn với tài khoản có thể là dữ liệu liên quan đến cá nhân dù do mô hình tạo. Phạm vi bao gồm người được chấm điểm, loại dữ liệu đầu vào, cách điểm được dùng và hệ quả dự kiến. Khi chấm điểm hoặc hồ sơ ảnh hưởng đáng kể, cần cân nhắc sâu hơn về tính chính xác, công bằng, minh bạch và những quyền hay yêu cầu đặc biệt theo quy định áp dụng.

### 11.5. Dữ liệu nhân viên và quan hệ quyền lực không cân bằng

Nhật ký truy cập, vị trí, chấm công hay theo dõi năng suất có thể ảnh hưởng đáng kể tới nhân viên. Không dùng một checkbox đồng ý chung làm lý do mặc định cho mọi hoạt động xử lý. Cần đánh giá mục đích, căn cứ thích hợp, mức tương xứng, giới hạn quyền và cách giải thích cho người lao động theo pháp luật áp dụng.

### 11.6. Biên giới địa lý và nhà cung cấp

Người cư trú ở những nơi khác nhau có thể chịu những chế độ bảo vệ hoặc quyền khác nhau. Phạm vi nên ghi nhóm cá nhân, khu vực liên quan, nơi xử lý/lưu và bên nhận; xác minh yêu cầu pháp lý về chuyển giao hay thông báo trước khi quyết định. Địa chỉ IP hoặc nơi đặt máy chủ không tự mình xác định đầy đủ luật áp dụng.

### 11.7. Cá nhân đã rời hệ thống

Người dùng đã đóng tài khoản, nhân viên đã nghỉ việc, ứng viên không trúng tuyển, khách hàng không còn giao dịch vẫn có thể có dữ liệu ở kho lưu, backup hoặc nhà cung cấp. Họ không tự động ra khỏi phạm vi đánh giá; cần xem việc lưu giữ có còn mục đích, căn cứ, thời hạn và cơ chế xóa phù hợp không.

## 12. Bài thực hành có đáp án định hướng

### Tình huống A — Hệ thống tuyển dụng có công cụ xếp hạng CV

Một doanh nghiệp nhận CV ứng viên, nhập email người giới thiệu, ghi chú phỏng vấn và dùng công cụ tính điểm phù hợp với vị trí. Dữ liệu được chia sẻ với nhà cung cấp phần mềm tuyển dụng và lưu trong hệ thống nội bộ.

**Yêu cầu:**

1. Liệt kê các nhóm chủ thể trực tiếp, được nhắc đến, suy luận hoặc chịu hệ quả.
2. Nêu ít nhất bốn loại dữ liệu, nguồn và điểm xử lý.
3. Phân tích nguy cơ riêng với ứng viên, người giới thiệu và người phỏng vấn.
4. Đề xuất kiểm soát để hạn chế chia sẻ, bảo vệ ghi chú và định vị dữ liệu khi có yêu cầu hợp lệ.
5. Viết ba câu hỏi cần Legal/Privacy xác minh trước khi triển khai chấm điểm.

**Định hướng:** Ít nhất xét ứng viên, người giới thiệu, người phỏng vấn và nhân viên tuyển dụng. Điểm suy luận gắn với ứng viên có thể liên quan đến cá nhân và ảnh hưởng cơ hội nghề nghiệp. Cần kiểm tra tính cần thiết, mức độ giải thích, phân quyền, nhà cung cấp, thời hạn giữ và các quyền/điều kiện áp dụng. Không tự kết luận công cụ chấm điểm đã hợp lệ chỉ vì nhà cung cấp có chứng chỉ bảo mật.

### Tình huống B — Nền tảng học trực tuyến cho trẻ em

Học sinh dùng ứng dụng luyện tập; giáo viên nhận báo cáo, phụ huynh quản lý tài khoản và nền tảng có tùy chọn ghi lại âm thanh để luyện phát âm. Nhóm dữ liệu muốn dùng các bản ghi đó để cải thiện mô hình.

**Yêu cầu:**

1. Vẽ sơ đồ nhóm chủ thể và quan hệ dữ liệu: học sinh, phụ huynh/người giám hộ, giáo viên, nhân viên hỗ trợ.
2. Tách mục đích cung cấp chức năng luyện nói và mục đích cải thiện mô hình.
3. Chỉ ra các điểm mà thông tin của một người có thể chứa dữ liệu người khác.
4. Đề xuất hai phương án giảm dữ liệu trước khi quyết định lưu âm thanh thô lâu dài.
5. Ghi những điểm cần làm rõ về trẻ em, đại diện, thông báo, lưu giữ, xóa và đánh giá tác động.

**Định hướng:** Không mặc định tài khoản của phụ huynh cho phép mọi xử lý đối với trẻ; thẩm quyền và nghĩa vụ phải đối chiếu quy định áp dụng. Thu âm có thể ghi cả giọng người xung quanh. Xem xét xử lý cục bộ, chỉ lưu đặc trưng cần thiết hoặc xóa bản ghi sau khi hoàn tất mục đích nếu phù hợp; đánh giá riêng mục đích dùng dữ liệu cải thiện mô hình.

### Tình huống C — Dashboard “không có tên người”

Một dashboard lưu mã thiết bị, chuỗi sự kiện và địa điểm với độ chính xác cao. Nhóm phân tích cho rằng không có chủ thể dữ liệu vì tên/email đã được bỏ. Tuy nhiên, CRM nội bộ có thể liên kết mã thiết bị với tài khoản.

**Yêu cầu:** Xác định nhóm chủ thể, khả năng liên kết, tác động nếu dashboard bị truy cập sai hoặc chia sẻ ra ngoài, rồi nêu ba thay đổi thiết kế để giảm rủi ro.

**Định hướng:** Cần đánh giá khả năng nhận dạng gián tiếp và liên kết theo bối cảnh. Giảm chi tiết vị trí/sự kiện, hạn chế khóa ánh xạ, dùng báo cáo tổng hợp khi đủ mục đích, kiểm soát truy cập và thời hạn lưu. Bỏ tên nhưng giữ bảng ánh xạ không tự làm dữ liệu ẩn danh.

### Tình huống D — Kiểm tra xóa với nhóm không có tài khoản

Người nhận một gói hàng yêu cầu xóa số điện thoại sau khi giao thành công. Hệ thống có bản ghi đơn hàng, nền tảng giao vận, kho phân tích và log ứng dụng.

**Yêu cầu:** Xác định những nơi có thể chứa dữ liệu của người nhận; mô tả bước xác minh tương xứng; phân biệt dữ liệu có thể xóa và dữ liệu phải xét ngoại lệ lưu giữ; ghi chủ sở hữu và cách xác minh hoàn thành.

**Định hướng:** Không chỉ xóa trường ở bảng đơn hàng. Cần xem nhà vận chuyển, file xuất, kho phân tích, log, backup và các căn cứ lưu giữ còn hiệu lực; thực hiện/giải thích theo quyền và điều kiện áp dụng, đồng thời bảo vệ dữ liệu riêng của người mua.

## 13. Checklist kiểm tra phạm vi trước phát hành

- [ ] Mục đích nghiệp vụ và từng hoạt động xử lý được viết cụ thể, không gộp mục đích phụ.
- [ ] Đã lập danh mục nhóm chủ thể có dữ liệu liên quan, kể cả người không có tài khoản.
- [ ] Đã xét người do bên khác nhập hộ, người bị nhắc đến, người trong ảnh/âm thanh, nhân viên và người bị suy luận.
- [ ] Đã phân biệt nhóm chủ thể dữ liệu với người chịu hệ quả gián tiếp mà chưa chắc có dữ liệu liên quan.
- [ ] Dữ liệu trực tiếp, gián tiếp, quan sát, bút danh và suy luận đã được xem xét theo bối cảnh nhận diện.
- [ ] Đã rà soát luồng API, SDK, log, cache, data warehouse, file xuất, nhà cung cấp và bản sao lưu.
- [ ] Mỗi nhóm chủ thể gắn với mục đích, nơi lưu, bên nhận, thời điểm hết hạn và kênh quyền phù hợp.
- [ ] Có phương án xác minh và xử lý yêu cầu cho người không có tài khoản hoặc được đại diện hợp lệ.
- [ ] Đã xem xét rủi ro với trẻ em, người lao động, nhóm khó kiểm soát, dữ liệu nhạy cảm hoặc quyết định ảnh hưởng đáng kể.
- [ ] Đã đưa ra biện pháp giảm thu thập, bảo vệ mặc định, phân quyền, giới hạn chia sẻ và xóa.
- [ ] Điểm thiếu bằng chứng được gắn người chịu trách nhiệm, thời điểm xử lý và điều kiện ngăn phát hành nếu cần.
- [ ] Đã xác định khi nào phải mở lại đánh giá nếu đổi mục đích, nhóm người, trường dữ liệu hoặc nhà cung cấp.

### Thước đo hoàn thành

Một bản phạm vi **đủ dùng để review** khi người khác có thể chọn ngẫu nhiên một nhóm cá nhân rồi lần theo: **dữ liệu liên quan → nguồn → mục đích → luồng → bên nhận → tác động → thông báo/quyền → thời hạn và xóa → bằng chứng và người chịu trách nhiệm**. Nếu còn điểm không rõ, phải hiển thị trạng thái “chưa xác minh” cùng bước xử lý, thay vì ẩn trong nhận định chung.

## 14. Câu hỏi tự kiểm tra

1. Vì sao một bảng chỉ có tài khoản người mua vẫn chưa đủ xác định phạm vi chủ thể bị ảnh hưởng trong hoạt động giao hàng?
2. Người chịu hệ quả từ một quyết định dựa trên dữ liệu của người thân có tự động là chủ thể dữ liệu của tập dữ liệu đó không?
3. Bốn nguồn nào có thể làm xuất hiện dữ liệu cá nhân dù người đó không tự điền biểu mẫu?
4. Vì sao phải rà soát log, cache, kho phân tích và nhà cung cấp khi xác định phạm vi?
5. Khi một bản ghi có dữ liệu ba người, những vấn đề nào cần giải quyết trước khi cung cấp bản sao cho một người?
6. Điểm dự đoán do mô hình tạo ra có thể liên quan đến chủ thể nào và dẫn tới hệ quả gì?
7. Cần ghi nhận điều gì khi chưa biết SDK của nhà cung cấp có thu mã thiết bị hay không?
8. Trường hợp nào khiến phải cập nhật phạm vi trước khi phát hành tính năng đã được đánh giá trước đó?

**Gợi ý đối chiếu:** (1) Vì còn người nhận, người giao và người liên quan trong hỗ trợ; (2) Không tự động, cần xét dữ liệu có liên quan đến họ và ghi hệ quả riêng; (3) Người khác nhập hộ, cảm biến/camera, hệ thống tạo/suy luận, đối tác gửi hoặc nội dung tự do; (4) Đây vẫn là các điểm xử lý hoặc lưu bản sao; (5) Xác minh danh tính, quyền/đại diện, ngoại lệ và bảo vệ dữ liệu người khác; (6) Người được gắn nhãn và những người chịu tác động, cần đánh giá điều kiện nhận diện và hệ quả; (7) Ghi điểm mở, rủi ro, người kiểm tra payload và thời hạn; (8) Đổi mục đích, dữ liệu, nhóm người, luồng, bên nhận hoặc thời gian giữ.

## 15. Kết luận và bước áp dụng

Xác định phạm vi chủ thể chịu ảnh hưởng là hoạt động liên tục, **bắt đầu từ mục đích và luồng dữ liệu rồi đi đến con người**, thay vì chỉ đếm tài khoản. Nó giúp tìm được những cá nhân ít xuất hiện trong thiết kế ban đầu, như người nhận hàng, người được nhắc trong tài liệu, người bị quan sát qua SDK hoặc người có thông tin được mô hình suy luận.

Trong dự án tiếp theo, hãy chọn **một chức năng và một luồng dữ liệu thực tế**, điền bảng phạm vi với dữ liệu mô phỏng, đánh dấu điểm chưa xác minh và tổ chức review cùng Product, Engineering, Security và Legal/Privacy. Kết quả là căn cứ để giảm thu thập, thông báo minh bạch, thực hiện quyền, giới hạn chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư phù hợp. Đừng để một người bị bỏ khỏi phạm vi chỉ vì hệ thống chưa đặt tên cho họ.
