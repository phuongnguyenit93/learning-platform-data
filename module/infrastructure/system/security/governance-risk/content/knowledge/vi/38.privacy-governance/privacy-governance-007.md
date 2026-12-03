# Consent và lawful basis

Consent (sự đồng ý) và lawful basis (cơ sở pháp lý/cơ sở hợp pháp cho việc xử lý) là hai khái niệm quan trọng trong privacy governance. Chúng giúp tổ chức xác định vì sao được phép xử lý dữ liệu cá nhân, thông tin nào cần cung cấp cho chủ thể dữ liệu, cách ghi nhận quyết định và cách xử lý khi mục đích hoặc lựa chọn của cá nhân thay đổi. Chọn đúng cơ sở xử lý là điều kiện để thiết kế quy trình thu thập, sử dụng, chia sẻ, lưu giữ và xóa dữ liệu có trách nhiệm.

Consent chỉ là một trong những cơ sở có thể cho phép xử lý dữ liệu theo một số khung pháp luật. Một tổ chức không nên yêu cầu sự đồng ý cho mọi hoạt động xử lý, cũng không nên chọn consent chỉ vì dễ tạo một hộp kiểm trên giao diện. Cơ sở xử lý phải được xác định theo mục đích cụ thể, quan hệ với cá nhân, bản chất dữ liệu, bối cảnh và luật áp dụng. Nếu tổ chức dựa vào consent, sự đồng ý phải đáp ứng điều kiện pháp lý, được chứng minh và có thể được rút lại theo quy định.

Trong chương trình SECURITY_GOVERNANCE_RISK, privacy governance kết nối việc lựa chọn cơ sở xử lý với risk assessment, phân loại dữ liệu, vai trò controller/processor, kiểm soát truy cập, lưu giữ, nhà cung cấp, bằng chứng và trách nhiệm giải trình. Quyết định về consent và lawful basis cần được ghi nhận trong hồ sơ xử lý dữ liệu, có owner và được rà soát khi mục đích, công nghệ, đối tượng hoặc nghĩa vụ thay đổi.

## 1. Consent và lawful basis là gì?

**Lawful basis** là căn cứ mà tổ chức dựa vào để xử lý dữ liệu cá nhân theo luật áp dụng. Tên gọi, danh sách và điều kiện của các căn cứ có thể khác nhau giữa các quốc gia, khu vực và loại dữ liệu. Trong một số khung pháp lý, có nhiều cơ sở xử lý và consent chỉ là một lựa chọn trong số đó.

**Consent** là sự đồng ý của cá nhân cho một hoặc nhiều mục đích xử lý dữ liệu cụ thể, được đưa ra theo cách đáp ứng điều kiện của luật áp dụng. Trong các khung pháp lý yêu cầu consent phải rõ ràng, tổ chức thường cần chứng minh cá nhân đã được thông tin, có lựa chọn thực chất và thực hiện hành động khẳng định.

Hai khái niệm trả lời hai câu hỏi khác nhau:

- Lawful basis: tổ chức dựa vào căn cứ nào để thực hiện hoạt động xử lý này?
- Consent: cá nhân có đưa ra sự đồng ý hợp lệ cho mục đích cụ thể hay không?

Nếu tổ chức dựa vào hợp đồng hoặc nghĩa vụ pháp lý, không nhất thiết phải lấy consent cho chính hoạt động đó. Ngược lại, nếu consent là căn cứ được chọn, tổ chức phải quản lý bằng chứng đồng ý và cơ chế rút lại. Một hộp kiểm, chữ ký hoặc nút “Đồng ý” không tự động tạo ra căn cứ hợp lệ nếu các điều kiện nền tảng không được đáp ứng.

### 1.1. Phân biệt consent với notice, acknowledgement và preference

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Privacy notice | Thông báo cho cá nhân biết hoạt động xử lý và quyền liên quan | Thông báo mục đích, loại dữ liệu, bên nhận và thời hạn lưu |
| Acknowledgement | Xác nhận cá nhân đã nhận hoặc đọc một thông tin | Nhân viên xác nhận đã đọc chính sách sử dụng thiết bị |
| Preference | Lựa chọn về cách nhận dịch vụ hoặc giao tiếp | Chọn nhận email thay vì SMS |
| Consent | Sự đồng ý làm căn cứ cho một mục đích xử lý khi luật áp dụng cho phép | Tự nguyện đăng ký nhận email tiếp thị |

Việc xác nhận đã đọc thông báo không nhất thiết là consent. Lựa chọn ngôn ngữ hoặc kênh liên lạc cũng không tự động là căn cứ pháp lý để xử lý dữ liệu cho mọi mục đích. Hệ thống cần ghi đúng loại quyết định, tránh dùng một trường “consent=true” cho mọi lựa chọn.

### 1.2. Không phải mọi xử lý dữ liệu đều cần consent

Một số hoạt động có thể cần thiết để thực hiện hợp đồng, tuân thủ nghĩa vụ pháp lý hoặc thực hiện nhiệm vụ được luật giao. Nếu tổ chức yêu cầu consent cho những hoạt động mà cá nhân không có lựa chọn thực chất, hoặc dùng consent để che đi một căn cứ khác phù hợp hơn, tính hợp lệ và tính minh bạch có thể bị ảnh hưởng.

Ngược lại, nếu tổ chức dựa vào consent cho một mục đích tùy chọn, không được tiếp tục xử lý mục đích đó sau khi consent bị rút lại, trừ khi có một căn cứ độc lập khác được xác định hợp lệ và cá nhân được thông tin phù hợp theo luật. Không nên đổi căn cứ một cách hồi tố chỉ để duy trì hoạt động sau khi consent bị rút.

## 2. Xác định cơ sở xử lý theo từng mục đích

Một tổ chức có thể xử lý dữ liệu của cùng một cá nhân cho nhiều mục đích khác nhau. Mỗi mục đích có thể cần căn cứ, dữ liệu, thời hạn lưu và quyền truy cập khác nhau. Vì vậy, không nên chọn một lawful basis chung cho toàn bộ quan hệ khách hàng hoặc toàn bộ hệ thống.

Ví dụ, một nền tảng thương mại điện tử có thể:

- Xử lý địa chỉ giao hàng để thực hiện đơn hàng.
- Lưu hóa đơn theo nghĩa vụ kế toán hoặc thuế.
- Dùng thông tin liên hệ để gửi quảng cáo tùy chọn dựa trên consent khi luật yêu cầu.
- Phân tích hành vi để cải thiện dịch vụ dựa trên một căn cứ phù hợp, sau khi đánh giá yêu cầu minh bạch, quyền phản đối và các điều kiện liên quan.
- Xử lý dữ liệu để bảo vệ hệ thống hoặc điều tra gian lận theo căn cứ mà luật áp dụng cho phép.

Các mục đích này không nên được gộp vào một câu “đồng ý với mọi hoạt động xử lý”. Cần phân tách để cá nhân hiểu lựa chọn nào là bắt buộc cho dịch vụ, lựa chọn nào là tùy chọn và tổ chức dựa vào căn cứ nào.

### 2.1. Quy trình xác định lawful basis

1. Xác định mục đích cụ thể và lợi ích mà hoạt động xử lý phục vụ.
2. Xác định loại dữ liệu, chủ thể dữ liệu, nguồn thu thập và bên nhận.
3. Mô tả hoạt động xử lý: thu thập, ghi nhận, phân tích, chia sẻ, lưu giữ, xóa hoặc chuyển dữ liệu.
4. Xác định luật, quy định chuyên ngành, hợp đồng và bối cảnh áp dụng.
5. Đối chiếu các căn cứ được luật áp dụng công nhận và điều kiện của từng căn cứ.
6. Đánh giá tính cần thiết, tính tương xứng, quyền và kỳ vọng hợp lý của cá nhân.
7. Ghi nhận căn cứ được chọn, lý do, giới hạn và người phê duyệt.
8. Thiết kế thông báo, kiểm soát, hồ sơ và quy trình đáp ứng quyền tương ứng.
9. Rà soát lại khi mục đích, dữ liệu, công nghệ, bên nhận hoặc luật thay đổi.

Không nên chọn căn cứ sau khi đã triển khai chỉ để hợp thức hóa một hoạt động. Căn cứ cần được xác định trước khi bắt đầu xử lý và được phản ánh trong thiết kế hệ thống, thông báo quyền riêng tư và hồ sơ quản trị.

## 3. Các lawful basis thường gặp trong một số khung pháp lý

Một ví dụ thường được tham chiếu là mô hình các căn cứ xử lý trong GDPR của Liên minh châu Âu. Bảng dưới đây giúp hiểu các nhóm căn cứ, nhưng không phải danh sách phổ quát và không thay thế việc kiểm tra luật tại từng quốc gia. Luật áp dụng có thể quy định tên gọi, điều kiện, thủ tục và quyền khác nhau.

| Căn cứ thường gặp trong mô hình GDPR | Ý nghĩa khái quát | Ví dụ minh họa | Điểm cần thận trọng |
|---|---|---|---|
| Consent – Sự đồng ý | Cá nhân đồng ý cho mục đích cụ thể theo điều kiện luật định | Đăng ký nhận bản tin tiếp thị tùy chọn | Phải tự nguyện, cụ thể, được thông tin, rõ ràng và có thể chứng minh; quyền rút lại cần được tôn trọng |
| Contract – Thực hiện hợp đồng hoặc bước trước hợp đồng | Xử lý cần thiết để thực hiện hợp đồng với cá nhân hoặc theo yêu cầu trước khi ký | Dùng địa chỉ để giao hàng đã đặt | Không mở rộng thành mọi hoạt động có lợi cho doanh nghiệp; phải thực sự cần thiết cho hợp đồng |
| Legal obligation – Nghĩa vụ pháp lý | Xử lý cần thiết để tuân thủ nghĩa vụ pháp lý áp dụng cho controller | Lưu hồ sơ giao dịch theo yêu cầu kế toán hoặc thuế | Cần xác định nghĩa vụ cụ thể và phạm vi dữ liệu cần thiết |
| Vital interests – Lợi ích thiết yếu | Xử lý cần thiết để bảo vệ lợi ích sống còn của cá nhân hoặc người khác trong trường hợp luật cho phép | Cung cấp thông tin cần thiết khi cấp cứu | Thường là căn cứ hẹp, không dùng thay cho căn cứ thông thường khi có lựa chọn phù hợp hơn |
| Public task – Nhiệm vụ vì lợi ích công hoặc quyền lực công | Xử lý cần thiết để thực hiện nhiệm vụ được giao theo luật | Cơ quan công quyền xử lý hồ sơ theo nhiệm vụ pháp định | Cần có nền tảng pháp lý và thẩm quyền phù hợp |
| Legitimate interests – Lợi ích chính đáng | Xử lý cần thiết cho lợi ích hợp pháp của tổ chức hoặc bên thứ ba, sau khi cân bằng với quyền và lợi ích của cá nhân theo điều kiện luật định | Một số hoạt động chống gian lận hoặc bảo mật hệ thống | Cần đánh giá lợi ích, tính cần thiết, tác động và kỳ vọng; quyền phản đối có thể áp dụng |

### 3.1. Căn cứ hợp đồng phải thực sự cần thiết

Không phải hoạt động nào được đưa vào điều khoản dịch vụ cũng trở thành “cần thiết để thực hiện hợp đồng”. Tổ chức cần hỏi liệu hợp đồng có thể được thực hiện nếu không xử lý dữ liệu đó hay không, và liệu có phương án ít xâm phạm hơn. Việc thêm điều khoản quảng cáo hoặc phân tích tùy chọn vào hợp đồng không tự động biến các hoạt động đó thành xử lý cần thiết.

### 3.2. Nghĩa vụ pháp lý phải xác định được

Nếu dựa vào legal obligation, hồ sơ cần nêu nghĩa vụ cụ thể, nguồn pháp luật hoặc quy định có liên quan, loại dữ liệu cần thiết, thời hạn và phạm vi xử lý. Không nên ghi chung “theo yêu cầu pháp luật” mà không xác định căn cứ có thể kiểm chứng.

### 3.3. Legitimate interests cần có đánh giá cân bằng

Trong khung pháp lý công nhận căn cứ này, tổ chức thường cần xem xét ba yếu tố: lợi ích được theo đuổi có hợp pháp không; xử lý có cần thiết để đạt lợi ích đó không; và quyền, lợi ích, kỳ vọng của cá nhân có bị lấn át hay không. Kết quả cần được ghi nhận, cùng biện pháp giảm thiểu, thông tin cung cấp và cách xử lý quyền phản đối nếu áp dụng.

Không phải mọi quốc gia đều công nhận căn cứ legitimate interests theo cùng cách. Chỉ sử dụng khi luật áp dụng cho phép và sau khi được chức năng pháp chế/privacy xác nhận.

### 3.4. Căn cứ cho dữ liệu nhạy cảm hoặc nhóm dữ liệu đặc biệt

Một số luật đặt điều kiện bổ sung khi xử lý dữ liệu nhạy cảm, dữ liệu sức khỏe, sinh trắc học, dữ liệu trẻ em hoặc các nhóm dữ liệu đặc biệt. Trong một số khung, ngoài lawful basis chung còn cần một điều kiện riêng cho nhóm dữ liệu đó. Việc chọn một căn cứ chung không tự động đáp ứng điều kiện bổ sung.

Tổ chức cần xác định chính xác phân loại dữ liệu, mục đích, điều kiện bổ sung, giới hạn truy cập, biện pháp bảo vệ và nghĩa vụ đánh giá tác động hoặc thông báo nếu có. Không suy luận rằng “đã có consent” thì mọi hoạt động xử lý dữ liệu nhạy cảm đều được phép.

## 4. Tiêu chí của consent hợp lệ

Điều kiện chi tiết tùy luật áp dụng. Trong nhiều khung pháp lý hiện đại, consent hợp lệ cần có các đặc điểm như tự nguyện, cụ thể, được thông tin, rõ ràng và có thể chứng minh. Một số hoạt động hoặc nhóm dữ liệu có thể yêu cầu hình thức thể hiện rõ ràng hơn.

### 4.1. Freely given – Được đưa ra tự nguyện

Cá nhân phải có lựa chọn thực chất. Không nên gây áp lực, phạt, làm khó hoặc gắn việc cung cấp dịch vụ không cần thiết với việc đồng ý một mục đích tùy chọn. Nếu từ chối consent khiến cá nhân mất quyền sử dụng một chức năng không liên quan đến mục đích đó, tính tự nguyện có thể bị nghi ngờ.

Sự mất cân bằng quyền lực cũng cần được xem xét. Trong quan hệ lao động, tổ chức có thể ở vị thế mạnh hơn người lao động; do đó consent không phải lúc nào cũng là căn cứ phù hợp cho xử lý dữ liệu nhân sự. Cần đánh giá liệu nhân viên có thể từ chối mà không chịu bất lợi hay không và có căn cứ khác phù hợp hơn không.

### 4.2. Specific – Cụ thể theo mục đích

Consent phải gắn với mục đích đủ rõ. Không nên dùng một lựa chọn chung cho các mục đích khác nhau như tiếp thị, chia sẻ cho đối tác, cá nhân hóa và nghiên cứu nếu cá nhân cần có khả năng lựa chọn riêng. Mục đích mới hoặc thay đổi đáng kể có thể cần đánh giá lại căn cứ và thông tin, hoặc xin consent mới nếu consent là căn cứ được sử dụng.

### 4.3. Informed – Được cung cấp thông tin

Trước khi đồng ý, cá nhân cần nhận thông tin phù hợp để hiểu ai xử lý dữ liệu, mục đích, loại dữ liệu, bên nhận hoặc nhóm bên nhận, thời hạn hoặc tiêu chí lưu giữ, quyền của họ và cách rút consent khi áp dụng. Thông tin phải dễ tìm, dễ hiểu, không che giấu trong văn bản dài hoặc dùng ngôn ngữ gây nhầm lẫn.

### 4.4. Unambiguous – Rõ ràng và thể hiện bằng hành động khẳng định

Consent thường cần một hành động thể hiện lựa chọn rõ ràng, chẳng hạn chủ động bật một lựa chọn hoặc đánh dấu ô chưa được chọn sẵn. Im lặng, không hoạt động, tiếp tục duyệt trang hoặc ô được chọn mặc định không nên được coi là consent khi luật yêu cầu hành động khẳng định.

### 4.5. Explicit consent khi luật yêu cầu

Một số hoạt động hoặc nhóm dữ liệu có thể yêu cầu consent rõ ràng theo hình thức chặt chẽ hơn. Tổ chức cần xác định yêu cầu cụ thể của luật áp dụng, lưu nội dung tuyên bố hoặc hành động xác nhận phù hợp và không mặc định mọi lần nhấn nút đều đáp ứng.

### 4.6. Có thể rút lại dễ dàng

Nếu consent là căn cứ xử lý, cá nhân cần có cách rút lại thuận tiện theo luật. Việc rút lại không nên khó hơn đáng kể so với việc đưa ra consent. Tổ chức phải xác định kênh tiếp nhận, thời điểm hiệu lực, hệ thống cần cập nhật và các bên nhận dữ liệu cần được thông báo khi có nghĩa vụ.

## 5. Thiết kế giao diện và quy trình lấy consent

Giao diện lấy consent là điểm thực thi governance. Cách trình bày có thể ảnh hưởng đến việc cá nhân hiểu lựa chọn và có thể đưa ra quyết định tự do hay không.

### 5.1. Trình bày mục đích tách biệt

Nếu có nhiều mục đích tùy chọn, hãy cung cấp lựa chọn riêng khi cần. Ví dụ, nhận thông báo dịch vụ và nhận quảng cáo không nhất thiết là cùng một mục đích. Tổ chức nên tránh một nút “Đồng ý tất cả” duy nhất nếu nó khiến cá nhân không thể lựa chọn riêng các mục đích.

### 5.2. Không dùng lựa chọn mặc định gây hiểu nhầm

Không đánh dấu sẵn consent, không làm nút từ chối khó thấy hơn nút đồng ý và không dùng màu sắc, bố cục hoặc chuỗi bước gây áp lực. Cơ chế từ chối cần rõ ràng và không tạo bất lợi không liên quan đến dịch vụ cốt lõi.

### 5.3. Cung cấp thông tin đúng thời điểm

Thông báo cần xuất hiện trước khi cá nhân đưa ra lựa chọn. Có thể dùng lớp thông tin ngắn, liên kết đến thông tin chi tiết và ngôn ngữ phù hợp với người dùng. Nội dung cần nêu rõ tổ chức, mục đích, loại dữ liệu và quyền liên quan.

### 5.4. Cho phép lựa chọn theo mục đích và kênh

Khi phù hợp, cho phép cá nhân chọn riêng mục đích, loại thông tin, kênh liên lạc hoặc nhóm đối tác. Không nên yêu cầu cá nhân đồng ý cho tất cả mục đích chỉ để nhận một dịch vụ không cần các mục đích đó.

### 5.5. Lưu phiên bản nội dung

Tổ chức cần lưu phiên bản privacy notice, consent wording, giao diện và cấu hình được hiển thị tại thời điểm cá nhân đồng ý. Nếu nội dung thay đổi, cần xác định có cần thông báo lại hoặc xin consent mới không.

## 6. Quản lý vòng đời consent

Consent cần được quản lý từ lúc yêu cầu đến khi hết hiệu lực, được rút lại hoặc không còn phù hợp với mục đích.

```mermaid
flowchart TD
    A[Xác định mục đích và lawful basis] --> B[Thiết kế thông báo và lựa chọn consent]
    B --> C[Cá nhân đưa ra lựa chọn]
    C --> D{Consent hợp lệ và cần thiết?}
    D -->|Có| E[Ghi nhận bằng chứng và áp dụng lựa chọn]
    D -->|Không| F[Không dựa vào consent; đánh giá căn cứ hoặc dừng xử lý]
    E --> G[Thực hiện xử lý trong phạm vi đã thông báo]
    G --> H[Theo dõi thay đổi, quyền và thời hạn]
    H --> I{Có rút lại hoặc thay đổi mục đích?}
    I -->|Rút lại| J[Ngừng xử lý dựa trên consent và lan truyền trạng thái]
    I -->|Thay đổi mục đích| K[Đánh giá lại căn cứ và thông tin]
    K --> B
    J --> L[Xử lý dữ liệu còn lại theo luật và retention]
    L --> M[Lưu hồ sơ và audit trail]
```

### 6.1. Trước khi lấy consent

- Xác định controller và các bên tham gia xử lý.
- Mô tả mục đích và dữ liệu tối thiểu cần thiết.
- Xác định lawful basis cho từng mục đích.
- Kiểm tra có cần consent hay có căn cứ phù hợp khác.
- Xác định yêu cầu riêng cho dữ liệu nhạy cảm, trẻ em hoặc bối cảnh đặc biệt.
- Thiết kế thông báo, lựa chọn, cách rút lại và lưu bằng chứng.
- Kiểm thử giao diện để tránh lựa chọn mặc định hoặc gây áp lực.

### 6.2. Khi lấy consent

Ghi nhận cá nhân đã được cung cấp thông tin nào, lựa chọn cho mục đích nào, vào thời điểm nào, bằng kênh nào và thông qua hành động gì. Nếu consent được lấy qua đại diện hoặc người giám hộ, cần xác minh thẩm quyền và yêu cầu theo luật áp dụng.

### 6.3. Trong thời gian xử lý

Chỉ sử dụng dữ liệu cho mục đích và phạm vi được phép. Bảo đảm hệ thống downstream nhận đúng trạng thái consent, người dùng có thể truy cập cơ chế quản lý lựa chọn và thay đổi được ghi nhận. Rà soát khi mục đích, loại dữ liệu, bên nhận hoặc công nghệ thay đổi.

### 6.4. Khi consent bị rút lại

Tiếp nhận yêu cầu qua kênh đã công bố, xác minh phù hợp mà không tạo thêm rào cản không cần thiết, cập nhật trạng thái, dừng xử lý dựa trên consent và thông báo đến hệ thống hoặc bên nhận liên quan khi cần. Sau đó đánh giá dữ liệu còn lại theo nghĩa vụ lưu giữ, căn cứ độc lập khác và quy định xóa hoặc hạn chế xử lý.

### 6.5. Khi consent hết phù hợp

Consent có thể không còn phù hợp khi mục đích thay đổi, thông báo được cập nhật đáng kể, quan hệ với cá nhân thay đổi hoặc thời gian dài khiến bối cảnh ban đầu không còn đúng. Tổ chức cần xác định khi nào phải thông báo lại, xin consent mới hoặc chuyển sang căn cứ khác nếu luật cho phép và có cơ sở độc lập.

## 7. Quản lý rút lại consent

Rút lại consent là một phần của quyền kiểm soát dữ liệu cá nhân. Tổ chức cần thiết kế quy trình sao cho yêu cầu được tiếp nhận, xác minh, thực hiện và ghi nhận đầy đủ.

### 7.1. Các bước xử lý

1. Tiếp nhận yêu cầu từ kênh được công bố.
2. Xác định cá nhân, mục đích và phạm vi consent cần rút.
3. Xác minh danh tính ở mức tương xứng, tránh thu thập thêm dữ liệu quá mức.
4. Ghi thời điểm nhận yêu cầu và thời điểm rút có hiệu lực theo luật.
5. Cập nhật consent ledger hoặc preference service.
6. Ngừng hoạt động xử lý dựa trên consent trong phạm vi liên quan.
7. Gửi trạng thái đến ứng dụng, nhà cung cấp và bên nhận dữ liệu khi cần.
8. Xử lý dữ liệu đã thu thập theo nghĩa vụ lưu giữ, căn cứ còn lại và yêu cầu xóa/hạn chế.
9. Thông báo kết quả cho cá nhân trong thời hạn áp dụng.
10. Lưu bằng chứng hoàn tất và các ngoại lệ có căn cứ.

### 7.2. Rút consent không đồng nghĩa mọi dữ liệu phải bị xóa ngay

Rút consent chấm dứt việc dựa vào consent cho hoạt động liên quan theo điều kiện luật áp dụng. Việc có phải xóa dữ liệu hay không còn phụ thuộc nghĩa vụ lưu giữ, căn cứ xử lý độc lập khác, quyền của cá nhân và quy định về hạn chế xử lý. Tổ chức cần phân biệt:

- Dừng xử lý cho mục đích dựa trên consent.
- Xóa dữ liệu khi có nghĩa vụ hoặc yêu cầu hợp lệ.
- Giữ dữ liệu tối thiểu để đáp ứng nghĩa vụ pháp lý hoặc bảo vệ quyền khi luật cho phép.
- Hạn chế truy cập hoặc sử dụng trong khi chờ giải quyết.
- Giữ bản ghi tối thiểu về việc rút consent để chứng minh và ngăn gửi lại thông tin không mong muốn, nếu luật cho phép.

Không nên dùng việc phải giữ một số hồ sơ bắt buộc làm lý do tiếp tục tiếp thị hoặc phân tích tùy chọn.

### 7.3. Rút lại qua nhiều kênh

Nếu cá nhân rút consent trên website, ứng dụng, email hoặc qua bộ phận hỗ trợ, các kênh cần đồng bộ. Tổ chức nên có một nguồn trạng thái chuẩn hoặc cơ chế đồng bộ có kiểm soát. Nếu hệ thống chậm đồng bộ, cần xác định SLA và cơ chế chặn tạm thời để không tiếp tục gửi thông tin trong thời gian chờ.

## 8. Hồ sơ chứng minh consent

Khi dựa vào consent, tổ chức cần có khả năng chứng minh sự đồng ý đã được đưa ra theo điều kiện áp dụng và gắn với đúng mục đích.

| Trường thông tin | Nội dung |
|---|---|
| Consent ID | Mã định danh sự kiện hoặc bản ghi consent |
| Data subject reference | Định danh cá nhân hoặc tham chiếu phù hợp, được bảo vệ |
| Controller | Tổ chức chịu trách nhiệm xử lý |
| Purpose ID | Mục đích cụ thể được đồng ý |
| Data categories | Nhóm dữ liệu liên quan |
| Notice version | Phiên bản thông báo đã cung cấp |
| Consent wording / UI version | Nội dung hoặc phiên bản giao diện tại thời điểm lựa chọn |
| Choice | Đồng ý, từ chối, thay đổi hoặc rút lại |
| Affirmative action | Hành động thể hiện lựa chọn |
| Timestamp / channel | Thời điểm và kênh ghi nhận |
| Collection context | Bối cảnh, thiết bị hoặc quy trình khi cần và được phép |
| Legal basis reference | Căn cứ xử lý được ghi nhận cho mục đích |
| Withdrawal timestamp | Thời điểm rút consent nếu có |
| Downstream propagation | Hệ thống/bên nhận đã nhận trạng thái thay đổi |
| Evidence reference | Artifact hoặc audit log hỗ trợ |

### 8.1. Bằng chứng cần đủ nhưng không thu thập quá mức

Không nên thu thập dữ liệu thiết bị hoặc thông tin hành vi không cần thiết chỉ để chứng minh consent. Cần xác định mức metadata tối thiểu đủ để chứng minh lựa chọn, bảo vệ bản ghi và xử lý tranh chấp. Nếu dùng định danh giả hoặc token, cần có cơ chế truy xuất được kiểm soát.

### 8.2. Lưu phiên bản thông báo

Hồ sơ consent cần liên kết đến đúng nội dung đã được hiển thị. Nếu tổ chức chỉ lưu một bản privacy notice hiện tại nhưng không giữ phiên bản cũ, có thể không chứng minh được cá nhân đã được thông báo gì tại thời điểm đồng ý.

### 8.3. Audit trail

Thay đổi trạng thái consent, mục đích, người xử lý, ngày hiệu lực và kết quả đồng bộ cần có lịch sử. Không ghi đè trạng thái cũ mà làm mất bằng chứng đã đồng ý, đã từ chối hoặc đã rút lại. Quyền truy cập và thời hạn lưu consent record cần được quản lý theo chính sách và luật áp dụng.

## 9. Consent và dữ liệu nhạy cảm, trẻ em, người dễ bị tổn thương

Một số nhóm dữ liệu hoặc chủ thể có thể cần điều kiện bảo vệ bổ sung. Không nên suy luận rằng quy trình consent thông thường tự động đáp ứng mọi yêu cầu.

### 9.1. Dữ liệu nhạy cảm

Xác định liệu dữ liệu có thuộc nhóm nhạy cảm hoặc nhóm đặc biệt theo luật áp dụng hay không. Kiểm tra điều kiện xử lý bổ sung, mục đích được phép, giới hạn truy cập, mã hóa, lưu giữ, chia sẻ và nghĩa vụ đánh giá tác động. Nếu consent rõ ràng là một trong các điều kiện có thể sử dụng, vẫn cần kiểm tra tính tự nguyện và yêu cầu cụ thể.

### 9.2. Trẻ em

Luật có thể đặt ngưỡng tuổi, yêu cầu xác minh độ tuổi, sự đồng ý hoặc cho phép của cha mẹ/người giám hộ và cách trình bày thông tin phù hợp với độ tuổi. Tổ chức cần xác định quy định theo nơi cung cấp dịch vụ và nơi chủ thể dữ liệu cư trú, đồng thời tránh thu thập quá nhiều dữ liệu để xác minh.

### 9.3. Quan hệ có mất cân bằng quyền lực

Trong môi trường lao động, giáo dục, chăm sóc hoặc dịch vụ thiết yếu, cá nhân có thể cảm thấy khó từ chối. Tổ chức cần xem xét liệu consent có thật sự tự nguyện và có lựa chọn thay thế hay không. Nếu không, cần đánh giá căn cứ xử lý khác theo luật, minh bạch và giới hạn xử lý phù hợp.

## 10. Lawful basis register và hồ sơ hoạt động xử lý

Tổ chức nên duy trì hồ sơ cho biết mỗi hoạt động xử lý dùng căn cứ nào và vì sao. Có thể tích hợp thông tin vào record of processing activities, data inventory hoặc privacy register.

| Trường | Nội dung |
|---|---|
| Processing activity ID | Mã hoạt động xử lý |
| Business process / system | Quy trình và hệ thống thực hiện |
| Controller / joint controller | Vai trò và tổ chức chịu trách nhiệm |
| Purpose | Mục đích cụ thể |
| Data subject categories | Nhóm chủ thể dữ liệu |
| Personal data categories | Nhóm dữ liệu cá nhân |
| Sensitive data flag | Có dữ liệu nhạy cảm hoặc nhóm đặc biệt hay không |
| Lawful basis | Căn cứ được chọn theo luật áp dụng |
| Rationale | Lý do và đánh giá cần thiết/tương xứng nếu có |
| Consent details | Phạm vi, nội dung và bằng chứng nếu dựa vào consent |
| Recipients / processors | Bên nhận, processor và nhà cung cấp |
| Retention | Thời hạn hoặc tiêu chí lưu giữ |
| Data subject rights | Quyền liên quan và quy trình đáp ứng |
| Security controls | Kiểm soát bảo vệ dữ liệu |
| Cross-border transfer | Chuyển dữ liệu xuyên biên giới và cơ chế áp dụng nếu có |
| Owner / review date | Người chịu trách nhiệm và ngày rà soát |

### 10.1. Mỗi mục đích cần có căn cứ rõ

Nếu một hệ thống hỗ trợ nhiều mục đích, có thể có nhiều record hoặc mapping theo purpose. Không nên gắn một lawful basis chung vào hệ thống rồi mặc định áp dụng cho mọi chức năng.

### 10.2. Lưu rationale và giới hạn

Chỉ ghi tên căn cứ có thể chưa đủ. Cần lưu vì sao căn cứ đó phù hợp, điều kiện nào phải đáp ứng, giới hạn xử lý và ai đã xem xét. Với legitimate interests trong khung pháp lý công nhận, lưu kết quả đánh giá cân bằng. Với contract, lưu phần hợp đồng và lý do cần thiết. Với legal obligation, lưu nghĩa vụ liên quan.

### 10.3. Rà soát khi thay đổi

Rà soát khi thêm mục đích, mở rộng loại dữ liệu, thay đổi nhóm chủ thể, dùng dữ liệu cho AI/analytics, thêm nhà cung cấp, chuyển dữ liệu xuyên biên giới, thay đổi hợp đồng hoặc xuất hiện luật mới. Không nên giả định căn cứ ban đầu vẫn phù hợp sau khi bối cảnh thay đổi.

## 11. Quan hệ giữa controller, processor và consent

Controller (bên kiểm soát dữ liệu) quyết định mục đích và phương tiện xử lý trong phạm vi định nghĩa của luật áp dụng. Processor (bên xử lý dữ liệu) xử lý thay mặt controller theo chỉ dẫn và nghĩa vụ hợp đồng/pháp luật. Một số tình huống có joint controllers cùng quyết định một số yếu tố xử lý.

### 11.1. Trách nhiệm của controller

Controller thường chịu trách nhiệm xác định mục đích và lawful basis, cung cấp thông tin, thiết kế cơ chế consent khi cần, đáp ứng quyền cá nhân, quản lý processor và chứng minh tuân thủ. Phân công cho nhà cung cấp thực hiện giao diện hoặc lưu consent không tự động chuyển toàn bộ trách nhiệm của controller sang nhà cung cấp.

### 11.2. Trách nhiệm của processor

Processor cần xử lý theo chỉ dẫn hợp lệ, hỗ trợ controller thực hiện nghĩa vụ, bảo vệ dữ liệu, quản lý subprocessor và thông báo khi có sự cố hoặc yêu cầu theo hợp đồng và luật. Nếu processor thiết kế hệ thống consent, cần bảo đảm chức năng và bằng chứng đáp ứng yêu cầu đã được controller xác định.

### 11.3. Chia sẻ trạng thái consent

Khi dữ liệu được chia sẻ cho nhiều hệ thống hoặc nhà cung cấp, cần xác định ai nhận trạng thái consent, mục đích nào được phép và cách xử lý khi cá nhân rút lại. Không nên giả định một bản ghi trong CRM sẽ tự động cập nhật mọi hệ thống email, analytics, marketing automation hoặc bên nhận dữ liệu.

## 12. Ví dụ áp dụng consent và lawful basis

Các ví dụ sau minh họa cách phân tích. Căn cứ cuối cùng phải được xác nhận theo luật, hợp đồng, ngành và bối cảnh cụ thể.

### 12.1. Xử lý đơn hàng

Một khách hàng đặt hàng và cung cấp tên, địa chỉ giao hàng, số điện thoại. Tổ chức cần xử lý dữ liệu để nhận đơn, giao hàng và hỗ trợ giao dịch. Trong khung pháp lý có căn cứ contract, phần dữ liệu thực sự cần thiết có thể dựa vào căn cứ hợp đồng. Không cần gộp việc nhận quảng cáo vào cùng lựa chọn bắt buộc để hoàn tất đơn hàng.

### 12.2. Gửi bản tin tiếp thị tùy chọn

Khách hàng chọn đăng ký nhận bản tin. Nếu tổ chức dựa vào consent, cần hiển thị mục đích rõ, không đánh dấu sẵn, lưu thời điểm và phiên bản thông báo, cho phép rút lại dễ dàng và đồng bộ trạng thái đến hệ thống gửi email. Việc khách hàng mua hàng không tự động có nghĩa họ đã đồng ý nhận mọi nội dung tiếp thị.

### 12.3. Lưu hóa đơn

Tổ chức lưu hóa đơn để đáp ứng nghĩa vụ kế toán hoặc thuế nếu luật áp dụng yêu cầu. Việc lưu này có thể dựa vào legal obligation thay vì consent. Nếu khách hàng rút consent tiếp thị, nghĩa vụ lưu hồ sơ giao dịch vẫn cần được đánh giá độc lập theo luật.

### 12.4. Bảo mật và chống gian lận

Tổ chức phân tích một số tín hiệu để phát hiện giao dịch bất thường. Căn cứ có thể phụ thuộc luật áp dụng, loại dữ liệu, mục tiêu, mức cần thiết, quyền cá nhân và kỳ vọng hợp lý. Nếu dựa vào legitimate interests trong khung cho phép, cần có đánh giá cân bằng và biện pháp giảm thiểu; không được dùng tên “chống gian lận” như một lý do chung cho mọi hoạt động phân tích.

### 12.5. Dữ liệu nhân viên

Doanh nghiệp xử lý thông tin tài khoản, lương và phân công để quản lý quan hệ lao động và đáp ứng nghĩa vụ. Consent có thể không phù hợp cho hoạt động cốt lõi do mất cân bằng quyền lực và thiếu lựa chọn thực chất. Cần xác định căn cứ phù hợp theo luật lao động, dữ liệu cá nhân và nghĩa vụ liên quan; các mục đích tùy chọn cần được tách riêng.

## 13. Quản lý consent trong hệ thống và kiến trúc dữ liệu

Khi tổ chức dùng nhiều hệ thống, consent cần được quản lý như một trạng thái có cấu trúc và có thể lan truyền có kiểm soát.

### 13.1. Consent ledger hoặc preference service

Một nguồn ghi nhận tập trung có thể lưu:

- Chủ thể dữ liệu hoặc định danh tham chiếu.
- Purpose ID và phiên bản thông báo.
- Trạng thái hiện tại: granted, denied, withdrawn hoặc trạng thái phù hợp.
- Thời điểm, kênh và hành động ghi nhận.
- Phạm vi dữ liệu và bên nhận liên quan.
- Lịch sử thay đổi và bằng chứng.
- Nguồn phát sinh và trạng thái đồng bộ.

Ứng dụng sử dụng dữ liệu cần truy vấn trạng thái phù hợp trước khi thực hiện mục đích dựa trên consent. Không nên chỉ lưu một cờ boolean chung cho toàn bộ cá nhân.

### 13.2. Đồng bộ đến hệ thống downstream

Khi consent thay đổi, trạng thái cần được truyền đến các hệ thống có liên quan như CRM, email platform, analytics, data warehouse và nhà cung cấp. Cần có message ID, retry, xử lý lỗi, xác nhận tiếp nhận và đối soát để tránh một hệ thống tiếp tục xử lý sau khi trạng thái đã thay đổi.

### 13.3. Xử lý cache, bản sao và dữ liệu suy ra

Rút consent có thể cần xem xét dữ liệu trong cache, bản sao phân tích, audience list, dữ liệu xuất và các bản ghi dẫn xuất. Tổ chức cần xác định dữ liệu nào phải xóa, hạn chế hoặc ngừng sử dụng theo luật và chính sách; không nên giả định cập nhật nguồn chính là đủ.

### 13.4. Bảo vệ consent record

Consent record có thể chứa dữ liệu cá nhân và lịch sử lựa chọn. Cần phân quyền, mã hóa, audit trail, retention và quy tắc truy xuất. Người dùng hệ thống không nên có khả năng sửa trạng thái consent mà không để lại lịch sử.

## 14. Quản lý thay đổi mục đích và tái sử dụng dữ liệu

Khi tổ chức muốn dùng dữ liệu cho mục đích mới, cần đánh giá tương thích và căn cứ trước khi xử lý. Việc dữ liệu đã được thu thập hợp pháp cho mục đích A không tự động cho phép sử dụng cho mục đích B.

Quy trình change assessment nên xem xét:

1. Mục đích mới có liên quan hoặc tương thích với mục đích ban đầu không?
2. Luật áp dụng có cho phép xử lý tiếp hoặc yêu cầu căn cứ riêng không?
3. Dữ liệu nào thực sự cần thiết cho mục đích mới?
4. Cá nhân đã được thông tin đầy đủ chưa?
5. Có cần consent mới hoặc căn cứ bổ sung không?
6. Dữ liệu nhạy cảm, trẻ em hoặc nhóm dễ bị tổn thương có liên quan không?
7. Có thay đổi bên nhận, processor, chuyển dữ liệu hoặc thời hạn lưu không?
8. Rủi ro về quyền riêng tư tăng đến mức cần đánh giá tác động không?
9. Ai phê duyệt và bằng chứng nào cần lưu?

Nếu căn cứ mới khác căn cứ ban đầu, cần ghi rõ thời điểm áp dụng và lý do. Không nên thay đổi lawful basis âm thầm trong hệ thống mà không cập nhật thông báo và hồ sơ.

## 15. Privacy risk và kiểm soát liên quan

Việc lựa chọn consent và lawful basis có thể tạo ra rủi ro quản trị nếu tổ chức hiểu sai mục đích, không ghi nhận bằng chứng hoặc không thực hiện lựa chọn của cá nhân.

| Risk scenario | Hậu quả có thể xảy ra | Control cần xem xét |
|---|---|---|
| Dùng consent chung cho nhiều mục đích | Cá nhân không hiểu lựa chọn; căn cứ có thể không hợp lệ | Purpose mapping, lựa chọn tách biệt và kiểm tra nội dung consent |
| Không lưu bằng chứng consent | Không chứng minh được sự đồng ý | Consent ledger, versioning và audit trail |
| Không xử lý withdrawal ở hệ thống downstream | Tiếp tục xử lý sau khi cá nhân rút lại | Central preference service, propagation, retry và reconciliation |
| Chọn contract cho hoạt động không cần thiết | Xử lý vượt phạm vi căn cứ | Legal basis review và kiểm tra necessity |
| Không đánh giá dữ liệu nhạy cảm | Vi phạm điều kiện bổ sung | Data classification và privacy impact assessment |
| Không cập nhật khi mục đích thay đổi | Tái sử dụng dữ liệu ngoài phạm vi đã thông báo | Change management và purpose compatibility review |
| Nhà cung cấp tiếp tục dùng dữ liệu sau withdrawal | Chia sẻ hoặc xử lý không phù hợp | DPA, processor instruction, downstream notification và assurance |
| Consent lấy trong quan hệ mất cân bằng | Tính tự nguyện bị nghi ngờ | Đánh giá lựa chọn thực chất và căn cứ thay thế |

Privacy risk cần được liên kết với risk register, control register và action register. Nếu phát hiện không có cơ chế rút consent, cần tạo action có owner, deadline, tiêu chí kiểm thử và bằng chứng đóng.

## 16. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Controller / Business owner | Xác định mục đích, phương tiện xử lý và chịu trách nhiệm về lawful basis trong phạm vi luật áp dụng |
| Privacy / Data Protection Officer (nếu có) | Tư vấn, giám sát tuân thủ, rà soát căn cứ, quyền và đánh giá tác động theo mandate |
| Legal / Compliance | Xác nhận luật áp dụng, nghĩa vụ, điều kiện xử lý và giới hạn pháp lý |
| Product / Process owner | Tích hợp lựa chọn, thông báo và yêu cầu privacy vào quy trình/dịch vụ |
| IT / Engineering | Triển khai consent management, access control, propagation, logging và bảo vệ dữ liệu |
| Marketing / Customer operations | Sử dụng dữ liệu đúng mục đích, quản lý preference và thực hiện suppression khi rút consent |
| Processor / Vendor | Xử lý theo chỉ dẫn, hỗ trợ thực hiện quyền và cập nhật trạng thái theo thỏa thuận |
| Risk / GRC | Liên kết privacy risk, control, action, bằng chứng và báo cáo governance |
| Internal Audit / Assurance | Đánh giá độc lập thiết kế và hiệu lực kiểm soát theo phạm vi được giao |

### 16.1. RACI tham khảo

| Hoạt động | Controller / Business | Privacy | Legal | Product / IT | Processor | GRC |
|---|---|---|---|---|---|---|
| Xác định mục đích xử lý | A/R | C | C | C | I | I |
| Chọn lawful basis | A | R/C | R/C | I | I | C |
| Thiết kế consent wording và notice | A | R | C | R/C | C | I |
| Triển khai consent ledger | A | C | I | R | R/C | C |
| Xử lý withdrawal | A | R/C | C | R | R theo chỉ dẫn | C |
| Rà soát thay đổi mục đích | A | R | C | R/C | C | C |
| Lưu bằng chứng và audit trail | A | C | I | R | R theo thỏa thuận | C |
| Assurance và báo cáo risk | C | C | C | C | I | A/R theo mandate |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Phân công thực tế phụ thuộc cơ cấu, luật áp dụng và hợp đồng. Không nên để processor tự quyết định mục đích thay controller nếu vai trò pháp lý của họ không cho phép.

## 17. Chỉ số theo dõi consent và lawful basis

Chỉ số cần phản ánh chất lượng quản trị và khả năng thực hiện quyền, không chỉ đo số lượng consent được thu thập.

| Chỉ số | Cách hiểu | Ý nghĩa quản trị |
|---|---|---|
| Processing activity basis coverage | Tỷ lệ hoạt động xử lý có lawful basis được ghi nhận và phê duyệt | Phát hiện hoạt động chưa có căn cứ rõ |
| Consent evidence completeness | Tỷ lệ consent record có purpose, timestamp, notice version và action | Đo khả năng chứng minh |
| Withdrawal completion time | Thời gian từ khi nhận withdrawal đến khi xử lý xong trong phạm vi | Theo dõi khả năng thực hiện quyền |
| Downstream propagation success | Tỷ lệ hệ thống/bên nhận xác nhận đã nhận trạng thái thay đổi | Phát hiện đồng bộ không đầy đủ |
| Purpose change review coverage | Tỷ lệ thay đổi mục đích đã qua privacy/legal review | Kiểm soát tái sử dụng dữ liệu |
| Expired/stale consent review | Số consent cần rà soát theo quy tắc nội bộ | Phát hiện bản ghi không còn phù hợp |
| Privacy request overdue rate | Tỷ lệ yêu cầu quyền riêng tư quá hạn | Theo dõi hiệu quả xử lý quyền |
| Processor instruction compliance | Tỷ lệ processor xác nhận và thực hiện yêu cầu liên quan | Theo dõi bên thứ ba |
| Lawful basis exception count | Số hoạt động có căn cứ chưa rõ hoặc đang có ngoại lệ | Tập trung xử lý khoảng trống governance |

Mỗi chỉ số cần định nghĩa tử số, mẫu số, phạm vi, nguồn dữ liệu, owner, chu kỳ và ngưỡng. Không nên dùng tỷ lệ consent cao làm KPI thành công mặc định; mục tiêu là căn cứ phù hợp, lựa chọn tự do, thông tin minh bạch và thực hiện đúng quyền.

## 18. Sai lầm thường gặp

- **Coi consent là căn cứ duy nhất:** yêu cầu đồng ý cho cả hoạt động cần thiết theo hợp đồng hoặc nghĩa vụ khác.
- **Gộp nhiều mục đích vào một lựa chọn:** cá nhân không thể hiểu hoặc lựa chọn riêng.
- **Đánh dấu sẵn ô đồng ý:** không thể hiện hành động khẳng định khi luật yêu cầu.
- **Buộc đồng ý để dùng dịch vụ không liên quan:** làm suy yếu tính tự nguyện.
- **Dùng contract quá rộng:** gọi mọi xử lý là cần thiết cho hợp đồng dù không thực sự cần.
- **Ghi legal obligation chung chung:** không xác định nghĩa vụ và phạm vi dữ liệu.
- **Dùng legitimate interests mà không cân bằng:** bỏ qua quyền, kỳ vọng và tác động đến cá nhân.
- **Cho rằng consent giải quyết mọi điều kiện dữ liệu nhạy cảm:** bỏ qua yêu cầu bổ sung.
- **Không lưu notice version:** không chứng minh cá nhân đã được thông báo gì.
- **Không đồng bộ withdrawal:** một hệ thống đã cập nhật nhưng hệ thống khác tiếp tục xử lý.
- **Xóa dữ liệu hoặc giữ dữ liệu máy móc:** không xem xét nghĩa vụ lưu giữ và căn cứ độc lập.
- **Đổi căn cứ hồi tố:** dùng căn cứ mới để hợp thức hóa xử lý đã diễn ra.
- **Dựa hoàn toàn vào nhà cung cấp:** không kiểm tra phạm vi, vai trò và việc thực hiện chỉ dẫn.
- **Không rà soát khi mục đích thay đổi:** dữ liệu được tái sử dụng ngoài phạm vi ban đầu.

## 19. Tự kiểm tra consent và lawful basis

Khi thiết kế hoặc rà soát một hoạt động xử lý, hãy tự hỏi:

- Mục đích xử lý có cụ thể, hợp pháp và được mô tả rõ không?
- Đã xác định loại dữ liệu, chủ thể, nguồn và bên nhận chưa?
- Lawful basis được chọn theo luật áp dụng và cho đúng mục đích chưa?
- Nếu dựa vào contract, dữ liệu có thực sự cần thiết để thực hiện hợp đồng không?
- Nếu dựa vào legal obligation, nghĩa vụ cụ thể và phạm vi có được ghi nhận không?
- Nếu dựa vào legitimate interests, đánh giá cân bằng và quyền phản đối đã được xem xét chưa?
- Nếu dựa vào consent, lựa chọn có tự nguyện, cụ thể, được thông tin và rõ ràng không?
- Consent có được tách theo mục đích khi cần không?
- Cá nhân có thể từ chối và rút lại thuận tiện không?
- Có lưu bằng chứng, timestamp, notice version và audit trail không?
- Dữ liệu nhạy cảm, trẻ em hoặc quan hệ mất cân bằng có yêu cầu bổ sung không?
- Trạng thái consent có được đồng bộ đến processor và hệ thống downstream không?
- Khi mục đích thay đổi, căn cứ và thông báo có được đánh giá lại không?
- Risk register, control register và hồ sơ xử lý dữ liệu có được cập nhật không?

## 20. Bài tập áp dụng

Một nền tảng dịch vụ trực tuyến thu thập tên, email, số điện thoại và lịch sử giao dịch. Khi đăng ký, người dùng phải chọn một ô “Tôi đồng ý với điều khoản và chính sách quyền riêng tư”. Sau đó, nền tảng dùng email để gửi xác nhận giao dịch, quảng cáo sản phẩm, phân tích hành vi và chia sẻ một số dữ liệu cho đối tác đo lường. Khi người dùng yêu cầu ngừng nhận quảng cáo, hệ thống marketing cập nhật nhưng data warehouse và một nhà cung cấp vẫn giữ audience list.

Hãy thực hiện:

1. Tách các mục đích xử lý và xác định dữ liệu cần thiết cho từng mục đích.
2. Phân biệt hoạt động có thể cần cho hợp đồng, nghĩa vụ pháp lý và hoạt động tùy chọn cần xem xét consent hoặc căn cứ khác.
3. Nêu thông tin cần có trong privacy notice và cách thiết kế lựa chọn riêng cho tiếp thị.
4. Xác định bằng chứng cần lưu nếu nền tảng dựa vào consent cho quảng cáo.
5. Phân tích rủi ro của ô đồng ý gộp và cách khắc phục giao diện.
6. Thiết kế quy trình withdrawal để cập nhật marketing, data warehouse và nhà cung cấp.
7. Xác định trách nhiệm controller, processor, Privacy, Legal, IT và GRC.
8. Đề xuất chỉ số để kiểm tra tính đầy đủ của lawful basis và thời gian hoàn tất withdrawal.
9. Nêu các vấn đề cần xem xét về retention, bản sao và dữ liệu đã chia sẻ sau khi rút consent.

Một phương án tốt cần tách mục đích và căn cứ, không mặc định mọi xử lý cần consent, lưu bằng chứng đúng phiên bản và chứng minh trạng thái rút lại đã được truyền đến các hệ thống liên quan. Cần nêu rõ những điểm phải được xác nhận theo luật áp dụng.

Consent và lawful basis là nền tảng để tổ chức xử lý dữ liệu cá nhân minh bạch và có trách nhiệm. Khi căn cứ được xác định theo từng mục đích, consent được lấy đúng điều kiện và có thể chứng minh, quyền rút lại được thực hiện xuyên suốt hệ thống, tổ chức có thể giảm rủi ro xử lý vượt phạm vi và nâng cao khả năng giải trình. Privacy governance cần được tích hợp vào thiết kế sản phẩm, quy trình, hợp đồng, hệ thống dữ liệu và quản trị rủi ro ngay từ đầu, đồng thời được rà soát khi bối cảnh hoặc luật áp dụng thay đổi.
