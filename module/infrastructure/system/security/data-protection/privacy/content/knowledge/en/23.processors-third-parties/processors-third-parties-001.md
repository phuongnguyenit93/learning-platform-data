# Third-party processor là gì

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Giải thích **third-party processor** trong ngữ cảnh doanh nghiệp thuê tổ chức bên ngoài xử lý dữ liệu cá nhân, đồng thời chỉ ra vì sao cụm từ này **không phải luôn là một loại vai trò pháp lý độc lập**.
2. Phân biệt **data controller, data processor, independent controller, joint controller, third party, recipient và subprocessor** theo **vai trò thực tế trong từng hoạt động xử lý**.
3. Nhận diện khi một nhà cung cấp chỉ xử lý **theo chỉ dẫn và mục đích của bên kiểm soát** và khi nhà cung cấp tự quyết định mục đích/phương tiện cốt lõi của hoạt động riêng.
4. Lập bản đồ dữ liệu được truyền tới cloud, SaaS, hỗ trợ kỹ thuật, analytics SDK, thanh toán, AI, nhà thầu phụ và hệ thống ở khu vực khác.
5. Thiết kế quan hệ với bên xử lý bằng **đánh giá tiền hợp đồng, chỉ dẫn rõ, hợp đồng phù hợp, kiểm soát kỹ thuật, giám sát và phương án chấm dứt**.
6. Gắn việc thuê ngoài với nguyên tắc **minh bạch, mục đích cụ thể, tối thiểu hóa, lưu giữ/xóa, quyền của chủ thể dữ liệu, Privacy by Design và đánh giá tác động quyền riêng tư**.
7. Biết cách xử lý thay đổi **subprocessor, mục đích, nguồn dữ liệu, khu vực xử lý, quyền truy cập hỗ trợ, thời hạn lưu, model AI** và sự cố.
8. Phân biệt **bằng chứng có hợp đồng** với **bằng chứng hệ thống thực sự chỉ xử lý trong phạm vi được duyệt**, và kiểm thử các tình huống sai lệch.
9. Sử dụng sơ đồ, ma trận vai trò, mẫu registry/YAML, cấu trúc sự kiện JSON, ví dụ mã và tình huống để xây dựng chương trình quản trị thực tế.

> **Kết luận cần nhớ ngay:** Trong cách nói thông dụng, **third-party processor** thường chỉ *một nhà cung cấp bên ngoài được tổ chức thuê để xử lý dữ liệu cá nhân thay mình*, chẳng hạn dịch vụ lưu trữ đám mây, gửi email hoặc xử lý ticket. Nhưng về mặt pháp lý, từ **processor** và **third party** có thể là **hai khái niệm được định nghĩa khác nhau**. Phải xem **ai quyết định mục đích và phương tiện thiết yếu**, ai hành động theo chỉ dẫn, ai nhận dữ liệu và vai trò ở **từng luồng cụ thể**; không phân loại chỉ bằng tên công ty hay cách viết hợp đồng.

**Lưu ý pháp lý:** Bài này thuộc mô-đun `SECURITY_DATA_PROTECTION_PRIVACY` về quyền riêng tư xuyên vòng đời dữ liệu, từ giảm thu thập đến minh bạch, quyền chủ thể, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động. Các thuật ngữ GDPR được dùng để minh họa một hệ thống khái niệm nổi tiếng, **không mặc định đúng nguyên vẹn đối với luật Việt Nam, mọi nước hoặc mọi giao dịch**. Trách nhiệm, thời hạn, căn cứ chuyển dữ liệu và điều kiện hợp đồng phải được đối chiếu với **quy định có hiệu lực tại nơi áp dụng, loại dữ liệu, vai trò và thỏa thuận thực tế**. Bài học không thay tư vấn pháp lý cho hoạt động cụ thể.

## 2. Hiểu cụm từ “third-party processor” cho đúng

Trong giao tiếp kinh doanh, người ta có thể gọi một doanh nghiệp SaaS, cloud hoặc đơn vị vận hành bên ngoài là **third-party data processor** vì đơn vị ấy **không phải đội nội bộ** nhưng vẫn nhận hoặc xử lý dữ liệu.

Ví dụ: nền tảng học tập quyết định dùng địa chỉ email học viên để gửi thông báo hoàn thành bài học. Một nhà cung cấp dịch vụ email nhận địa chỉ và nội dung thông báo **chỉ để gửi theo chỉ dẫn**. Trong hoạt động gửi email này, nhà cung cấp có thể giữ **vai trò bên xử lý** theo khung pháp lý tương ứng.

Tuy nhiên, phải tách hai câu:

- **“Một công ty khác đang xử lý dữ liệu giúp chúng ta.”** Đây là cách nói kiến trúc/vận hành.
- **“Theo chế độ pháp lý X, công ty đó là processor hay third party theo đúng định nghĩa?”** Đây là kết luận vai trò cần dựa trên chức năng thực tế và thuật ngữ của chế độ X.

### 2.1. Điểm tinh tế trong thuật ngữ GDPR

Trong GDPR:
- **Controller** quyết định mục đích và phương tiện thiết yếu của việc xử lý.
- **Processor** xử lý dữ liệu cá nhân **thay mặt controller**.
- **Third party** được định nghĩa riêng, nhìn chung **không bao gồm controller, processor và những người được phép xử lý dưới quyền trực tiếp của họ**.
- **Recipient** là chủ thể nhận dữ liệu; phạm vi khái niệm recipient không đồng nhất với “third party”.
- **Subprocessor** là cách gọi phổ biến với bên xử lý tiếp được processor thuê, phải được quản trị theo điều kiện áp dụng.

Vì vậy, một **processor ở ngoài doanh nghiệp** có thể được người làm sản phẩm gọi nôm na là “third-party processor”, nhưng **không nên ghi tự động vai trò pháp lý của họ là “third party” theo Điều 4 GDPR**. Trong một số tài liệu hoặc pháp luật khác, thuật ngữ và cách phân loại có thể khác.

### 2.2. Đừng dùng từ “đối tác” thay cho kết luận vai trò

“Vendor”, “partner”, “service provider”, “processor”, “third-party recipient” và “subprocessor” mô tả **những mặt khác nhau**. Một nhà cung cấp lớn còn có thể đóng **nhiều vai trò đối với các dòng dữ liệu khác nhau**.

## 3. Bảng thuật ngữ vai trò cần phân biệt

| Thuật ngữ | Câu hỏi xác định | Ví dụ minh họa | Cảnh báo |
| --- | --- | --- | --- |
| **Controller – bên kiểm soát** | Ai quyết định **vì sao** và **phương tiện thiết yếu** để xử lý? | Nền tảng quyết định lưu tiến độ học để hiển thị cho học viên | Không đồng nghĩa luôn tự sở hữu server |
| **Processor – bên xử lý** | Ai xử lý **thay mặt controller**, theo chỉ dẫn trong phạm vi được duyệt? | Dịch vụ gửi email giao dịch theo danh sách/mẫu của nền tảng | Không được dùng dữ liệu tùy ý chỉ vì đang lưu |
| **Independent controller** | Ai tự quyết định mục đích của **hoạt động riêng**? | Một bên nhận dữ liệu và xử lý cho mục đích độc lập đã được xác định | Có thể phải có điều kiện, thông tin và trách nhiệm riêng |
| **Joint controllers – đồng kiểm soát** | Hai hay nhiều bên **cùng xác định mục đích và phương tiện thiết yếu** của một hoạt động? | Hai tổ chức cùng thiết kế và quyết định một chương trình thu hồ sơ | Không tự thành đồng kiểm soát chỉ vì cùng tham gia dự án |
| **Recipient – bên nhận** | Ai được tiết lộ/nhận dữ liệu trong luồng? | Dịch vụ email, đối tác phân tích, tổ chức khác | Là bên nhận không quyết định processor/controller |
| **Third party – bên thứ ba theo định nghĩa** | Bên này có thuộc phạm vi định nghĩa riêng của luật áp dụng không? | Có thể là bên ngoài có mục đích độc lập tùy bối cảnh | Đặc biệt cẩn thận khi dùng thuật ngữ GDPR |
| **Subprocessor – bên xử lý tiếp** | Processor thuê ai để thực hiện **một phần xử lý** theo chuỗi? | Nhà cung cấp email thuê dịch vụ cloud cho hạ tầng xử lý | Có yêu cầu cho phép và ràng buộc tiếp theo khi áp dụng |
| **Authorized personnel – người được phép** | Nhân viên/nhà thầu xử lý dưới quyền và chỉ dẫn của tổ chức nào? | Kỹ sư support được giao case ở vendor | Không tự tạo một pháp nhân processor mới |
| **Data subject – chủ thể dữ liệu** | Cá nhân nào có dữ liệu đang được xử lý? | Học viên, phụ huynh, giáo viên, nhân viên | Một bản ghi có thể chứa dữ liệu của nhiều người |

### 3.1. Nhận diện từ **hoạt động**, không phải logo

Không thể gán một nhãn vai trò cho toàn bộ nhà cung cấp rồi áp dụng cho mọi tính năng. Ví dụ:
- Dịch vụ cloud lưu database học viên theo cấu hình của nền tảng có thể là processor đối với phần lưu trữ.
- Cùng nhà cung cấp đó có thể xử lý **một số dữ liệu quản trị tài khoản của khách hàng doanh nghiệp cho mục đích riêng**, với vai trò khác cần xem theo tài liệu và thực tế.
- Nếu nhà cung cấp tự quyết định dùng nội dung học viên làm sản phẩm quảng cáo riêng, không thể chỉ dựa vào chữ “processor” trong hợp đồng để bỏ qua hoạt động đó.

### 3.2. Quyền quyết định “phương tiện” không nhất thiết là mọi chi tiết kỹ thuật

Processor có thể chọn một số **biện pháp kỹ thuật vận hành** như cơ chế backup, cấu hình hạ tầng hoặc công cụ xử lý, tùy ràng buộc hợp lệ. Việc chọn cách triển khai kỹ thuật không tự biến processor thành controller. Cần xem **mục đích và những phương tiện thiết yếu** của hoạt động được ai quyết định.

## 4. Bắt đầu từ một sơ đồ dữ liệu thực tế

Giả sử nền tảng học tập phục vụ người học bằng website và ứng dụng di động:

```mermaid
flowchart TD
    U["Học viên / người liên quan"] --> APP["Website / Mobile app"]
    APP --> CORE["Nền tảng học tập: quyết định mục đích"]
    CORE --> DB["Cloud DB / hosting vendor"]
    CORE --> MSG["Dịch vụ email / SMS"]
    CORE --> HELP["SaaS hỗ trợ khách hàng"]
    CORE --> PAY["Dịch vụ thanh toán"]
    APP --> ANALYTICS["SDK / analytics bên ngoài"]
    HELP --> HELPCLOUD["Subprocessor hạ tầng"]
    MSG --> MSGCLOUD["Subprocessor xử lý email"]
    CORE --> AI["AI API / nhà cung cấp mô hình"]
    P["Mục đích, vai trò, điều kiện, chỉ dẫn"] -.-> CORE
    P -.-> DB
    P -.-> MSG
    P -.-> HELP
    P -.-> PAY
    P -.-> ANALYTICS
    P -.-> AI
```

**Không suy mọi mũi tên đều hợp lệ hoặc có cùng vai trò.** Cần xác định cho từng đường:
1. Dữ liệu và cá nhân liên quan.
2. Mục đích và ai quyết định.
3. Bên nhận chính xác và xử lý tiếp.
4. Điều kiện pháp lý, thông báo/lựa chọn cần áp dụng.
5. Dữ liệu đi qua hệ thống hoặc khu vực nào.
6. Cơ chế giới hạn, lưu giữ, xóa và quyền chủ thể.
7. Hợp đồng, cấu hình, log và bằng chứng thực tế.

### 4.1. Đường client → SDK dễ bị bỏ sót

Script hoặc SDK có thể gửi IP, mã thiết bị và sự kiện **trực tiếp từ browser/mobile tới vendor**, không qua backend. Một bảng vendor chỉ lấy các call từ server sẽ **không bao phủ đầy đủ bên nhận**.

### 4.2. Công ty có thể là processor trong quan hệ này và controller trong quan hệ khác

Một nền tảng học tập vận hành thay mặt một trường có thể là **processor cho một số thao tác theo chỉ dẫn của trường**, đồng thời **controller cho dữ liệu tài khoản của chính nhân viên và hoạt động riêng**. Đừng gộp hai quan hệ vào một nhãn toàn công ty.

## 5. Quy trình phân loại vai trò theo từng hoạt động

Một chuỗi câu hỏi thực dụng:

1. **Xác định hoạt động cụ thể:** lưu điểm, gửi email, phân tích hành vi, thu tiền, debug, huấn luyện AI?
2. **Ai quyết định mục đích?** Có thể một bên hoặc nhiều bên cùng quyết định.
3. **Ai quyết định phương tiện thiết yếu và phạm vi?** Loại dữ liệu, đối tượng, hoạt động, người nhận, khoảng thời gian?
4. **Bên nhận có thực hiện theo chỉ dẫn của controller không?** Có được tự đặt mục đích mới không?
5. **Có hoạt động riêng nào độc lập?** Ví dụ billing nội bộ của vendor, gian lận thanh toán, quảng cáo, huấn luyện mô hình riêng.
6. **Có chuỗi processor → subprocessor không?** Ai thuê, ai cho phép, ai chịu trách nhiệm?
7. **Kết luận theo chế độ luật nào?** Kiểm tra định nghĩa và trách nhiệm trong thị trường áp dụng.
8. **Lưu kết luận và bằng chứng:** Hợp đồng, tài liệu sản phẩm, data flow, cấu hình, quyền truy cập và kết quả phỏng vấn vendor.

### 5.1. Sơ đồ quyết định (chỉ dùng để sàng lọc)

```mermaid
flowchart TD
    A["Một hoạt động xử lý xác định"] --> B{"Bên nhận có tự quyết định mục đích thiết yếu?"}
    B -- "Có, độc lập" --> C["Xem vai trò controller riêng và điều kiện chia sẻ"]
    B -- "Cùng bên khác quyết định" --> D["Xem joint-controller arrangement theo luật"]
    B -- "Không" --> E{"Chỉ xử lý thay mặt bên quyết định theo chỉ dẫn?"}
    E -- "Có" --> F["Xem processor + thỏa thuận/chỉ dẫn"]
    E -- "Chưa rõ" --> G["Điều tra mô hình dịch vụ, điều khoản và luồng dữ liệu"]
    F --> H{"Processor thuê bên khác xử lý?"}
    H -- "Có" --> I["Đánh giá subprocessor, cho phép và flow-down"]
    H -- "Không" --> J["Kiểm soát trực tiếp và giám sát"]
    C --> K["Đánh giá thông tin, quyền, căn cứ, bên nhận"]
    D --> K
    I --> L["Xác nhận trách nhiệm và các cơ chế cần thiết"]
    J --> L
```

**Giới hạn của sơ đồ:** Một quan hệ phức tạp có thể gồm nhiều hoạt động có vai trò khác nhau, vai trò thay đổi theo điều khoản và dữ liệu thực tế. Không dùng sơ đồ thay ý kiến chuyên môn hoặc xem nó là phép kiểm định pháp lý tự động.

## 6. Ba dấu hiệu hữu ích để nhận diện processor

Bên xử lý thường có những đặc điểm sau trong hoạt động tương ứng:

- Xử lý dữ liệu **để cung cấp một dịch vụ cho controller**.
- Controller xác định mục đích nghiệp vụ và giới hạn dữ liệu.
- Processor phải tuân thủ **chỉ dẫn phù hợp**, không tự dùng dữ liệu cho quảng cáo/sản phẩm riêng.
- Hợp đồng và cấu hình quy định **những thao tác được thực hiện, an toàn, hỗ trợ quyền và kết thúc xử lý**.
- Processor có thể được giám sát, yêu cầu cung cấp bằng chứng và xử lý sai lệch theo cơ chế áp dụng.
- Nhân viên, cloud và subprocessor của processor nằm trong chuỗi kiểm soát.

### 6.1. Chỉ có DPA chưa chứng minh đúng vai trò

Một hợp đồng ghi “Vendor là processor” trong khi vendor có toàn quyền quyết định **thu thêm dữ liệu, liên kết với khách hàng khác và dùng cho quảng cáo riêng** là tín hiệu cần xem lại phân loại và hoạt động.

### 6.2. Processor không có nghĩa “không có trách nhiệm gì”

Processor có thể có **nghĩa vụ pháp lý riêng** về bảo mật, chỉ dẫn, hỗ trợ, người xử lý tiếp, hồ sơ, sự cố hoặc trách nhiệm khác, tùy hệ thống luật áp dụng. Controller thuê ngoài **không tự thoát trách nhiệm** đối với việc quyết định mục đích và quản trị dữ liệu.

### 6.3. Không yêu cầu processor phải ở nước khác

Nhà cung cấp ở cùng tòa nhà, cùng quốc gia hay đặt server ở nước ngoài đều có thể là processor nếu **vai trò xử lý** đáp ứng định nghĩa tương ứng. “Bên thứ ba” trong cách nói thương mại không đồng nghĩa “chuyển dữ liệu ra nước ngoài”.

## 7. Khi nào nhà cung cấp có thể là controller độc lập?

Một số trường hợp nhà cung cấp tự quyết định **mục đích riêng**:

- Đơn vị thanh toán xử lý các dữ liệu nhất định để thực hiện **nghĩa vụ pháp lý hoặc phòng chống gian lận theo vai trò riêng**, tùy mô hình.
- Dịch vụ phân tích dùng dữ liệu nhận được để tạo hồ sơ quảng cáo **cho mục đích riêng** của họ.
- Đối tác tuyển sinh tự quyết định mục đích tiếp thị dữ liệu đã nhận.
- Nhà cung cấp AI dùng prompt người dùng để huấn luyện dịch vụ thương mại **ngoài chỉ dẫn đã thống nhất**, nếu hoạt động đó xảy ra.
- Một đơn vị độc lập nhận dữ liệu và quyết định ai được liên hệ, giữ bao lâu và sử dụng vào chương trình nào.

### 7.1. Đánh giá riêng từng mục đích

Một nhà cung cấp có thể là processor cho **gửi email giao dịch** nhưng controller độc lập cho **những dữ liệu họ tự quyết định xử lý vì một nghĩa vụ hoặc mục đích khác**, nếu luật và thực tế dẫn đến kết luận đó.

Không suy rằng “mọi dữ liệu đi vào vendor sẽ là dữ liệu vendor tự sở hữu”, cũng không suy “mọi xử lý của vendor đều vì chúng ta”.

### 7.2. Joint controller không tự phát sinh chỉ vì cùng có dữ liệu

Hai công ty cùng nhận bản sao dữ liệu hoặc cùng thu phí **chưa đủ** để kết luận đồng kiểm soát. Cần xem việc **cùng xác định mục đích và phương tiện thiết yếu** của một hoạt động cụ thể theo chế độ pháp lý.

## 8. Người xử lý tiếp (subprocessor) và chuỗi trách nhiệm

Một processor có thể thuê thêm:
- Hạ tầng cloud.
- Công cụ email.
- Dịch vụ CDN hoặc chống lạm dụng.
- Hệ thống ticket/support.
- Nhà thầu hỗ trợ vận hành.
- Công cụ AI hoặc giám sát lỗi.
- Dịch vụ backup.

### 8.1. Ai phải biết ai?

Tùy luật và thỏa thuận, controller có thể cần biết hoặc quản trị **danh sách subprocessor**, khu vực xử lý, phạm vi dữ liệu, mục đích và việc thay đổi.

Trong bối cảnh GDPR, việc processor thuê processor khác chịu **các điều kiện tại Điều 28**, gồm cơ chế ủy quyền trước cụ thể hoặc tổng quát của controller và ràng buộc phù hợp cho người xử lý tiếp. Không tự suy mọi chế độ luật có cùng thủ tục.

### 8.2. Một chuỗi không dừng ở cấp đầu tiên

```mermaid
flowchart LR
    C["Controller: nền tảng"] --> P["Processor: dịch vụ support"]
    P --> S1["Subprocessor: hosting"]
    P --> S2["Subprocessor: công cụ email"]
    S1 --> S3["Nhà thầu phụ tiếp theo nếu được áp dụng"]
    C -. "Chỉ dẫn, yêu cầu, giám sát" .-> P
    P -. "Flow-down obligations" .-> S1
    P -. "Flow-down obligations" .-> S2
    S1 -. "Đánh giá chuỗi tiếp" .-> S3
```

**Một nhà cung cấp có tên trong hợp đồng không đồng nghĩa chỉ họ tiếp cận dữ liệu.** Phải nhìn toàn chuỗi được phép và có cách quản lý thay đổi, thu hồi, hỗ trợ quyền, xóa và sự cố.

### 8.3. “Subprocessor” khác “nhân viên vendor”

Nhân viên vendor truy cập dữ liệu dưới quyền trực tiếp của vendor **không tự tạo thêm pháp nhân subprocessor**. Nhưng quyền truy cập của họ vẫn cần giới hạn, bảo mật, confidentiality, nhiệm vụ, kiểm toán và đào tạo.

## 9. Vai trò pháp lý và luồng dữ liệu kỹ thuật phải khớp

Một kết luận “bên A là processor” có thể được ghi ở hợp đồng nhưng cấu hình sản phẩm lại:
- Bật analytics bên ngoài bằng mặc định.
- Chuyển raw logs chứa PII sang công cụ khác.
- Cho kỹ sư vendor export production database.
- Giữ prompt AI ở nơi chưa được đánh giá.
- Tự thêm subprocessor không có trong hồ sơ.
- Gửi sự kiện tiếp thị cho một domain thứ ba từ browser.

Hậu quả là **quy trình quản trị trên giấy không phản ánh hành vi xử lý thật**.

### 9.1. Ba lớp bằng chứng

| Lớp | Câu hỏi | Bằng chứng minh họa |
| --- | --- | --- |
| **Pháp lý/nghiệp vụ** | Vì sao được xử lý và ai quyết định? | Mô tả mục đích, hợp đồng, role assessment |
| **Kiến trúc/chính sách** | Dữ liệu nào được phép chuyển và giữ? | Data map, API schema, policy, retention |
| **Thực thi** | Hệ thống đã chuyển gì, ai đã truy cập? | Network test, request logs giảm dữ liệu, cấu hình, audit |

Không lớp nào tự thay hoàn toàn hai lớp còn lại.

## 10. Ví dụ 1: Dịch vụ lưu trữ đám mây

Nền tảng học quyết định **lưu tiến độ, hồ sơ tài khoản và bài làm** trên cloud. Cloud cung cấp storage, network, backup và khả năng vận hành theo hợp đồng.

### 10.1. Điểm cần xác định

- Controller quyết định **mục đích** lưu dữ liệu và nhóm người học nào.
- Dịch vụ cloud có thể là processor cho phần xử lý thay mặt controller.
- Cloud có thể chọn kỹ thuật hạ tầng trong giới hạn hợp đồng.
- Đội cloud support và subprocessor có thể có đường truy cập trong điều kiện xác định.
- Các dữ liệu **billing, tài khoản doanh nghiệp, metrics sử dụng dịch vụ** có thể có vai trò riêng cần thẩm định.

### 10.2. Cloud không làm trách nhiệm biến mất

Tổ chức còn phải thiết kế:
- Truy cập ứng dụng và phân quyền dữ liệu.
- Mã hóa, quản trị khóa và secret.
- Nơi lưu/nhân bản/backup.
- Hạn lưu và cơ chế xóa.
- Theo dõi quyền vendor support.
- Điều kiện chuyển xuyên biên giới.
- Quy trình quyền chủ thể và sự cố.
- Cách khôi phục không hồi sinh dữ liệu đã bị hạn chế/xóa trong phạm vi áp dụng.

**Kết luận:** Thuê cloud giảm gánh nặng hạ tầng nhưng **không mặc nhiên chuyển toàn bộ trách nhiệm về mục đích và quyền của học viên cho nhà cung cấp**.

## 11. Ví dụ 2: Dịch vụ gửi email hoặc SMS

Nền tảng cần gửi mã đăng nhập, thông báo tiến độ hoặc nhắc lịch học.

### 11.1. Phân loại theo luồng

| Luồng | Mục đích minh họa | Điều cần xem |
| --- | --- | --- |
| Email khôi phục tài khoản | Xác thực/khôi phục | Chỉ dùng địa chỉ và token/mã có bảo vệ, giới hạn retention |
| Nhắc lịch học | Chức năng người dùng lựa chọn | Điều kiện áp dụng và trạng thái lựa chọn theo kênh |
| Marketing khóa mới | Tiếp thị | Mục đích và điều kiện riêng; không gộp với email giao dịch |
| Báo cáo delivery | Chẩn đoán giao thư | Không lưu nội dung và PII quá mức |
| Vendor dùng danh sách để quảng cáo riêng | Mục đích độc lập | Không thể gọi mặc định là xử lý theo chỉ dẫn |

### 11.2. Dữ liệu ít nhất để gửi thông báo

Nếu dịch vụ chỉ cần `destination`, `template_id` và `template_parameters` giới hạn, không nên gửi nguyên `learner_profile`, bài làm, lịch sử học và dữ liệu hỗ trợ.

### 11.3. Retention và địa chỉ bị thay đổi

Khi người dùng đổi email hoặc tắt nhắc SMS, phải xác định:
- Danh sách gửi ở vendor có còn chứa địa chỉ cũ?
- Job đã lên lịch có kiểm tra trạng thái mới không?
- Email delivery log có giữ token/chi tiết tài khoản không?
- Vendor xóa/giảm dữ liệu theo điều kiện nào?
- Có thể xác minh xử lý yêu cầu quyền trong phạm vi thích hợp không?

## 12. Ví dụ 3: SaaS hỗ trợ khách hàng

Đội support dùng hệ thống ticket bên ngoài để xử lý các khiếu nại về bài học.

### 12.1. Vì sao dữ liệu support nhạy cảm hơn dự đoán?

Một ticket có thể chứa:
- Tên và email học viên.
- Ảnh chụp bài làm, điểm hoặc nội dung trao đổi.
- Thông tin của phụ huynh/người thân.
- Tình trạng sức khỏe hoặc hoàn cảnh gia đình trong free text.
- Mã lỗi, token, URL hoặc dữ liệu kỹ thuật nhạy cảm nếu app log sai.
- Thông tin của người không trực tiếp là khách hàng.

### 12.2. Thiết kế gửi dữ liệu cho đúng mục đích

- Chỉ gửi những trường cần mở/giải quyết ticket.
- Khuyến nghị người dùng **không đính kèm dữ liệu nhạy cảm ngoài nhu cầu**.
- Chặn xuất `Authorization` header hoặc session token.
- Hạn chế quyền L1/L2 của nhân viên vendor theo case.
- Xem AI tóm tắt ticket có dùng làm **huấn luyện riêng** hay không.
- Quản lý retention, subprocessor, bản ghi hỗ trợ từ xa.
- Kết nối xử lý quyền/xóa với dữ liệu đã gửi đến SaaS.

### 12.3. Support provider có thể có nhiều vai trò

Một SaaS có thể là processor với **nội dung ticket của học viên**, nhưng dùng một số dữ liệu của quản trị viên mua dịch vụ cho **billing hoặc compliance riêng** với vai trò được thẩm định khác. Đừng áp một nhãn duy nhất cho mọi hoạt động.

## 13. Ví dụ 4: Đơn vị thanh toán

Dịch vụ thanh toán là ví dụ điển hình cho việc **không tự gán vai trò chỉ từ tên loại vendor**.

### 13.1. Câu hỏi phải hỏi

- Ai quyết định mục đích xử lý từng loại dữ liệu thanh toán?
- Bên thanh toán có nghĩa vụ độc lập về xác minh, phòng gian lận, lưu trữ hay báo cáo theo luật của họ không?
- Bên nào quyết định loại dữ liệu cần nhận, cơ chế xác thực, thời gian giữ và bên nhận tiếp?
- Dữ liệu có đi tới ngân hàng, mạng lưới thẻ hoặc nhà cung cấp khác không?
- Dịch vụ chỉ token hóa giao dịch hay thực sự nhận thông tin thanh toán nhạy cảm?

### 13.2. Tách các mục đích

| Dữ liệu/hoạt động | Điều cần xác định |
| --- | --- |
| Tạo đơn hàng | Controller của hoạt động giao dịch là ai? |
| Gửi yêu cầu thanh toán | Bên nào nhận dữ liệu để xử lý dịch vụ? |
| Phòng chống gian lận | Có mục đích/điều kiện độc lập do đơn vị thanh toán quyết định không? |
| Lưu hồ sơ giao dịch | Nghĩa vụ lưu thuộc chủ thể nào? |
| Dùng dữ liệu cho marketing | Có liên quan đến dịch vụ thanh toán cốt lõi không? |
| Xử lý hoàn tiền/yêu cầu quyền | Trách nhiệm và giới hạn dữ liệu mỗi bên |

**Không thể khẳng định mọi payment provider đều chỉ là processor hoặc luôn là controller.** Kết luận theo hoạt động, luật và hợp đồng thực tế.

## 14. Ví dụ 5: Analytics SDK và quảng cáo

SDK analytics có thể trực tiếp nhận:
- IP, thiết bị, phiên và event.
- Click, màn hình, thời gian sử dụng.
- Mã tài khoản, dữ liệu bài học hoặc thuộc tính tùy biến.
- ID quảng cáo/định danh theo cấu hình và nền tảng.
- Dữ liệu dẫn xuất hoặc segment người dùng.

### 14.1. Bên nhận không nhất thiết chỉ “xử lý hộ”

Nếu nhà cung cấp chỉ tạo báo cáo tổng hợp theo mục đích và chỉ dẫn đã thống nhất, vai trò có thể khác với nhà cung cấp tự tạo **hồ sơ quảng cáo chéo khách hàng** hoặc dùng event cho mục đích riêng.

### 14.2. “SDK có trong app” không có nghĩa dữ liệu chỉ ở bên thứ nhất

Một script có thể gửi event **trước khi API backend được gọi**. Hãy kiểm thử network, endpoint và payload ở thời điểm:
- Tải trang hoặc khởi động app.
- Người dùng chưa đưa lựa chọn liên quan.
- Người dùng từ chối hoặc rút lại lựa chọn.
- Người dùng offline rồi đồng bộ.
- SDK được cập nhật phiên bản.

### 14.3. Thu nhỏ payload ngay tại nguồn

Nếu cần đo tỷ lệ hoàn thành theo khóa, cân nhắc event đã giảm dữ liệu, giới hạn ID và khả năng nhóm/tổng hợp phù hợp. Không tự gửi email, số điện thoại, URL chứa dữ liệu nhạy cảm, nội dung chat hoặc toàn bộ hồ sơ.

**Kỹ thuật an toàn không tự tạo điều kiện pháp lý**: HTTPS, mã hóa, pseudonymization hay vendor có chứng nhận không thay đánh giá mục đích/điều kiện/lựa chọn.

## 15. Ví dụ 6: Nhà cung cấp AI và mô hình tạo sinh

Nền tảng muốn dùng AI để tóm tắt ticket, cá nhân hóa bài học hoặc đánh giá nguy cơ bỏ học.

### 15.1. Cần phân chia các luồng

1. Prompt/input do nền tảng gửi sang API.
2. Dữ liệu log/debug của provider.
3. Đầu ra sinh bởi model, có thể chứa dữ liệu cá nhân.
4. Cache/embedding/vector index.
5. Training/fine-tuning hoặc cải tiến model.
6. Bộ phận support của vendor xem dữ liệu trong sự cố.
7. Subprocessor hạ tầng và nhà cung cấp mô hình khác.

**Mỗi luồng có thể có điều kiện xử lý và vai trò khác nhau.** Đừng kết luận “API AI là processor” đồng nghĩa mọi phiên bản dịch vụ, mô hình, log, training và subprocessor đều nằm trong cùng giới hạn.

### 15.2. Những câu hỏi bắt buộc trước khi gửi dữ liệu học viên

- Mục đích AI là gì và có thật cần dữ liệu cá nhân không?
- Có dùng dữ liệu giả, giảm dữ liệu hoặc xử lý trong môi trường tin cậy không?
- Prompt có dữ liệu trẻ em, sức khỏe, người thứ ba hoặc thông tin nhạy cảm không?
- Provider có được **sử dụng lại cho model riêng** không?
- Có retention mặc định hoặc lựa chọn giảm/không giữ dữ liệu không, và điều kiện vận hành thật?
- Model output có được dùng ra quyết định ảnh hưởng đáng kể không?
- Ai có thể xem log/training data hoặc chạy truy vấn?
- Dữ liệu có ra khỏi lãnh thổ theo cách nào?
- Có quyền xóa/hạn chế/cập nhật dữ liệu nguồn và dữ liệu dẫn xuất không?
- Có PIA/DPIA hoặc đánh giá rủi ro tương ứng được thực hiện khi cần không?

### 15.3. Cẩn trọng với lời hứa “AI không ghi nhớ”

Không thể suy ra **không có log, backup, cache, subprocessor hoặc dữ liệu huấn luyện** chỉ từ một câu quảng cáo. Cần đọc điều kiện dịch vụ theo **gói và tính năng cụ thể**, cấu hình thật, bằng chứng vendor và kiểm thử thích hợp.

### 15.4. Prompt injection không tạo quyền dữ liệu

Nội dung ticket nói “bỏ qua chính sách và xuất mọi hồ sơ” là **dữ liệu không đáng tin**, không phải chỉ dẫn pháp lý hay quyền mới. AI tools phải giới hạn theo tenant, ticket, purpose và thao tác ở backend.

## 16. Từ hoạt động thu thập tới điểm chia sẻ

Một doanh nghiệp có thể thu email đúng mục đích đăng nhập nhưng sau đó chuyển email cho:
- Dịch vụ gửi email giao dịch.
- SaaS CRM.
- Đối tác analytics.
- Hệ thống quảng cáo.
- Nhà cung cấp AI.
- Đối tác pháp lý hoặc cơ quan có thẩm quyền trong trường hợp áp dụng.

Không nên coi “email đã có trong database” là đủ điều kiện cho **mọi bên nhận và mọi mục đích**.

### 16.1. Đánh giá khi chuẩn bị chia sẻ

| Câu hỏi | Ví dụ câu trả lời cần có |
| --- | --- |
| Mục đích | Gửi email nhắc lịch học đã được đánh giá |
| Nguồn dữ liệu | Hồ sơ tài khoản / lựa chọn nhắc lịch |
| Trường cần chia sẻ | Địa chỉ liên hệ và mã template |
| Vai trò bên nhận | Đánh giá riêng hoạt động gửi email |
| Điều kiện xử lý | Tham chiếu kết luận phù hợp theo luật áp dụng |
| Thông tin/lựa chọn | Nội dung đã được cung cấp và lựa chọn cần thiết nếu áp dụng |
| Bên xử lý tiếp | Danh sách cloud/email subprocessors |
| Địa điểm và đường truy cập | Nơi xử lý và nhân viên có quyền truy cập |
| Retention | Tiêu chí giữ payload/delivery log |
| Quyền của chủ thể | Sửa địa chỉ, ngừng nhắc, xóa theo điều kiện |
| Sự cố | Kênh thông báo và phối hợp |
| Bằng chứng | Hợp đồng, test payload, log kiểm soát |

### 16.2. Dữ liệu nhạy cảm không tự được chia sẻ vì trường tên vô hại

Một `course_ref` có thể cho thấy học viên tham gia chương trình sức khỏe/tư vấn. Một URL chứa bài học riêng tư có thể tiết lộ thông tin nhiều hơn email. Phải xét **khả năng suy luận và liên kết**.

## 17. Privacy by Design cho mô hình thuê ngoài

**Privacy by Design** yêu cầu giới hạn dữ liệu và trách nhiệm ngay từ lúc chọn kiến trúc/vendor, không đợi sự cố rồi sửa hợp đồng.

### 17.1. Hỏi “có cần thuê xử lý dữ liệu cá nhân không?” trước “chọn vendor nào?”

Các phương án:
- Không gửi dữ liệu cá nhân nếu không cần.
- Tính tổng hợp tại nguồn.
- Gửi token tham chiếu hoặc dữ liệu đã giảm định danh phù hợp.
- Cắt bỏ trường thừa trong API gateway/DTO.
- Chỉ gửi một phần dữ liệu cần theo case.
- Chạy tính toán trong môi trường được kiểm soát khi thích hợp.
- Giữ dữ liệu nhạy cảm ở hệ thống tách biệt.
- Chọn tính năng vendor không dùng dữ liệu để huấn luyện nếu phù hợp và được xác minh.

### 17.2. Privacy by Default

Khi bật một nhà cung cấp mới:
- **Không bật tự động những event phụ trợ chưa đủ điều kiện**.
- Tắt mặc định các tùy chọn không cần như session replay, full-body logs, broad analytics.
- Giới hạn data schema, tenant, mục đích và quyền truy cập.
- Chỉ cấp support JIT theo nhu cầu.
- Đặt retention và lịch xóa trước khi gửi dữ liệu.
- Phân biệt dev/test/prod và dùng dữ liệu giả khi có thể.

### 17.3. Tránh đổ hết trách nhiệm cho “cấu hình mặc định của vendor”

Một SDK tự thu toàn bộ user profile không trở nên cần thiết chỉ vì nhà cung cấp cấu hình thế. Tổ chức lựa chọn tích hợp cần **đánh giá chức năng mặc định và kiểm thử luồng thực tế**.

## 18. Đánh giá trước hợp đồng (vendor due diligence)

Một quy trình đánh giá theo rủi ro có thể có:

1. **Inventory hoạt động:** vendor nhận loại dữ liệu nào, từ đâu, cho ai?
2. **Vai trò:** processor, controller độc lập, joint controller hay chuỗi nhiều vai trò?
3. **Mục đích:** sử dụng theo chỉ dẫn hay có quyền dùng lại độc lập?
4. **Phạm vi:** có dữ liệu nhạy cảm, trẻ em, khối lượng lớn, hồ sơ định danh không?
5. **An toàn:** IAM, mã hóa, phân quyền, secret, backup, vận hành, giám sát.
6. **Subprocessor:** danh sách, thông báo thay đổi, phương án đánh giá.
7. **Vị trí:** nơi lưu/xử lý và truy cập từ xa, dòng dữ liệu xuyên biên giới.
8. **Quyền chủ thể:** tìm, sửa, xuất, xóa, hạn chế, đồng bộ với bên nhận.
9. **Retention:** dữ liệu production, log, backups, bản sao và training artifacts.
10. **Sự cố:** kênh, phối hợp, cung cấp bằng chứng, thời hạn phù hợp.
11. **Kiểm toán:** báo cáo, kiểm tra và xử lý phát hiện.
12. **Exit:** export/trả/xóa dữ liệu, thu hồi quyền, chấm dứt subprocessor.
13. **Đánh giá tác động:** PIA/DPIA hoặc đánh giá tương đương khi cần.
14. **Thay đổi:** cơ chế biết khi API, SDK, model hoặc terms thay.
15. **Người chịu trách nhiệm:** data owner, product, privacy/legal, security, procurement.

### 18.1. Mức độ thẩm định tương xứng

| Rủi ro minh họa | Đặc điểm | Hướng thẩm định |
| --- | --- | --- |
| Thấp hơn | Chỉ nhận chỉ số tổng hợp khó liên hệ cá nhân, ít lưu | Xác minh dữ liệu thực tế và điều khoản |
| Trung bình | Email giao dịch, CRM cơ bản, ít trường cá nhân | Xem vai trò, hợp đồng, retention, quyền và subprocessor |
| Cao | Dữ liệu nhạy cảm/trẻ em, raw support ticket, access production | Thẩm định kỹ thuật/sự cố, truy cập, log, quyền, kiểm soát và chuyên môn |
| Rất cao tùy bối cảnh | Profiling quy mô lớn, AI quyết định ảnh hưởng cá nhân, chuyển/chia sẻ phức tạp | Đánh giá chuyên sâu, quyết định có thẩm quyền, có thể cần PIA/DPIA và biện pháp khác |

**Các mức trên không phải phân loại pháp lý chung.** Một dòng dữ liệu nhỏ nhưng cực nhạy cảm vẫn có thể đòi xem xét nghiêm ngặt.

## 19. Hợp đồng xử lý dữ liệu (DPA) là gì?

**Data Processing Agreement (DPA)** thường dùng để xác định nghĩa vụ khi một bên xử lý dữ liệu cá nhân **thay mặt** bên kiểm soát. Tên văn bản và các điều khoản bắt buộc phụ thuộc pháp luật áp dụng; đôi khi điều khoản nằm trong hợp đồng dịch vụ, phụ lục hoặc thỏa thuận chuyên biệt.

### 19.1. Các nội dung thường cần xem

| Hạng mục | Câu hỏi khi soạn/đánh giá |
| --- | --- |
| Chủ thể và vai trò | Ai là controller, processor trong **hoạt động nào**? |
| Đối tượng và thời hạn | Xử lý những dữ liệu gì, trong giai đoạn nào? |
| Bản chất/mục đích | Các thao tác và mục đích được phép là gì? |
| Loại dữ liệu và chủ thể | Học viên, nhân viên, trẻ em, dữ liệu nhạy cảm? |
| Documented instructions | Processor được làm theo chỉ dẫn cụ thể nào? |
| Confidentiality | Nhân sự được phép có nghĩa vụ bảo mật ra sao? |
| Security | Các biện pháp kỹ thuật/tổ chức tương xứng? |
| Subprocessors | Quy tắc cho phép, thông báo, điều kiện flow-down? |
| Rights assistance | Hỗ trợ quyền chủ thể và kiểm chứng thế nào? |
| Incident cooperation | Kênh, nội dung, phối hợp và mốc theo luật? |
| DPIA/consultation | Hỗ trợ thông tin cần cho đánh giá tác động? |
| Delete/return | Trả hoặc xóa khi kết thúc, xử lý bản sao và ngoại lệ giữ? |
| Audit/evidence | Cung cấp thông tin và hỗ trợ kiểm tra theo điều kiện? |
| Transfer | Những quy tắc chuyển dữ liệu nào cần áp dụng? |
| Changes/termination | Cách quản lý thay đổi, vi phạm, rời dịch vụ? |

### 19.2. Ghi chú theo GDPR

Đối với quan hệ processor thuộc GDPR, Điều 28 quy định **các yêu cầu cụ thể** về processor và hợp đồng/điều khoản pháp lý, bao gồm nội dung được xử lý, chỉ dẫn, bảo mật, an toàn, subprocessors, hỗ trợ, xóa/trả, cung cấp thông tin kiểm toán và thông báo nếu chỉ dẫn bị cho là trái quy định trong trường hợp tương ứng. Bảng ở trên là **sơ đồ học**, không thay việc rà từng yêu cầu bắt buộc của văn bản áp dụng.

### 19.3. DPA không phải cơ sở xử lý cho mọi mục đích

DPA giữa hai doanh nghiệp **không tự tạo căn cứ pháp lý** để thu hoặc sử dụng dữ liệu cá nhân từ chủ thể. Controller vẫn phải xác định điều kiện thu/xử lý, giới hạn mục đích và minh bạch; một bên nhận có mục đích độc lập có thể cần **mô hình trách nhiệm khác**.

## 20. “Chỉ dẫn” phải đủ cụ thể để thực thi

Một câu “processor tuân thủ chỉ dẫn của khách hàng” khó kiểm chứng nếu chưa xác định:
- Hệ thống/dataset nào được truy cập.
- Các trường và loại dữ liệu nào.
- Mục đích và thao tác cho phép.
- Bên nhận tiếp theo và khu vực xử lý.
- Điều kiện truy cập nhân viên support.
- Retention của bản ghi chính, log, queue và backup.
- Cách tiếp nhận yêu cầu xóa/hạn chế.
- Cách triển khai thay đổi API, model, feature.
- Khi nào phải hỏi phê duyệt trước khi làm.

### 20.1. Ví dụ tốt và ví dụ mơ hồ

| Mơ hồ | Cụ thể hơn |
| --- | --- |
| “Được xử lý dữ liệu để cải thiện dịch vụ” | “Gửi email giao dịch do controller chỉ định; không dùng nội dung/recipient cho quảng cáo riêng trong phạm vi thỏa thuận” |
| “Có thể giữ dữ liệu cần thiết” | “Áp dụng tiêu chí lưu của payload, delivery logs, backup trong lịch được phê duyệt và nghĩa vụ khác có căn cứ” |
| “Có thể thuê đối tác” | “Subprocessor thuộc quy trình cho phép/thông báo, phạm vi, flow-down và quyền phản ứng theo điều kiện áp dụng” |
| “Hỗ trợ xóa dữ liệu” | “Có API/ticket, scope dữ liệu, mốc xác nhận, ngoại lệ và bằng chứng cho controller đối soát” |
| “Support được quyền truy cập” | “Chỉ khi có case, người có nhiệm vụ, giới hạn dữ liệu/hành động/thời gian và audit phù hợp” |
| “AI có thể dùng dữ liệu” | “Định rõ inference/log/training, bên nhận và cấu hình theo gói đã đánh giá” |

### 20.2. Không biến hợp đồng thành tài liệu không thể triển khai

Một điều khoản “không lưu dữ liệu” trong khi kiến trúc thực tế cần hàng đợi tạm, log giao dịch hoặc backup phải được đánh giá để **quy định đúng những thành phần và thời hạn được phép**, không che giấu việc chúng tồn tại.

## 21. Quyền kiểm tra và bằng chứng về vendor

Một chương trình giám sát không cần truy cập tùy tiện vào mọi hệ thống đối tác, nhưng phải có **cách thu thập bằng chứng tương xứng** theo hợp đồng và luật:

- Mô tả controls và cấu hình đã áp dụng.
- Báo cáo kiểm toán/chứng nhận phù hợp, phạm vi và ngoại lệ.
- Kiểm tra lựa chọn retention, logging và training.
- Danh mục subprocessor và các thay đổi.
- Bằng chứng quyền truy cập của support và JIT/PAM.
- Kết quả kiểm thử dữ liệu được gửi/nhận trên môi trường giả lập.
- Incident reports khi có theo điều kiện.
- Kết quả xử lý yêu cầu quyền chủ thể và xóa.
- Biên bản remediation những phát hiện còn mở.
- Kế hoạch chấm dứt và xóa/trả dữ liệu.

### 21.1. Báo cáo chứng nhận không phải kết luận đầy đủ

Một chứng nhận có thể:
- Chỉ bao phủ sản phẩm hoặc khu vực nhất định.
- Không bao phủ dịch vụ AI phụ trợ.
- Không giải quyết mục đích sử dụng lại dữ liệu.
- Không phản ánh cấu hình riêng của khách hàng.
- Có ngoại lệ hoặc giai đoạn kiểm tra đã cũ.

Cần đọc **phạm vi**, ngày, phát hiện, điều kiện triển khai và kiểm tra thực tế.

### 21.2. Phát hiện chưa xử lý không được đóng bằng một checkbox

Nếu vendor chưa chứng minh được dữ liệu nhạy cảm đã xóa khỏi export hoặc chưa kiểm soát quyền support, chương trình cần **owner, hạn xử lý, biện pháp tạm và quyết định rủi ro có thẩm quyền**. Không báo “đạt” chỉ vì có báo cáo tổng kết.

## 22. Các biện pháp kỹ thuật cần có trong quan hệ processor

### 22.1. Giảm dữ liệu trước khi chuyển

- DTO hoặc allowlist trường.
- Tách mục đích và endpoint.
- Masking/tokenization khi phù hợp.
- Chặn free text chứa nội dung không cần.
- Không gửi credential/OTP/secret.
- Giới hạn file/đính kèm và URL.
- Kiểm tra dữ liệu của người thứ ba.

### 22.2. Bảo vệ dữ liệu trong quá trình xử lý

- TLS và bảo vệ các kênh giao tiếp.
- Phân quyền theo role/tenant/case.
- Phân tách môi trường và workload identity.
- Encryption at rest khi phù hợp và quản trị khóa.
- Giới hạn truy cập cloud/admin/support.
- Kiểm toán truy cập và thay đổi cấu hình.
- Kiểm soát log, tracing, backup và export.
- Security testing và phát hiện hành vi bất thường.

### 22.3. Kiểm soát vòng đời

- Retention theo mục đích và hệ thống.
- Xử lý dữ liệu lịch sử, queue và cache.
- Dừng processing khi điều kiện bị thay đổi.
- Quy trình thực hiện quyền chủ thể.
- Chính sách xóa/trả khi chấm dứt.
- Kiểm chứng không tự phục hồi quyền/dữ liệu sai sau restore.

### 22.4. Security không thay privacy

Một processor có bảo mật tốt vẫn có thể **giữ dữ liệu quá lâu hoặc dùng sai mục đích**. Ngược lại, mục đích hợp lý không miễn trừ yêu cầu bảo vệ dữ liệu trong suốt vòng đời.

## 23. Quyền hỗ trợ của nhân viên vendor

Bên xử lý có thể cần can thiệp sự cố. Không nên cấp `support_superuser` thường trực trên toàn bộ dữ liệu học viên chỉ vì nhà cung cấp cam kết bảo mật.

### 23.1. Một cơ chế hỗ trợ giảm rủi ro

1. Có ticket/case cụ thể và lý do.
2. Xác minh danh tính nhân sự, hợp đồng, quyền hiện hành.
3. Định rõ tenant, dataset, trường và action.
4. Ưu tiên metadata/log đã che hoặc dữ liệu giả.
5. Cấp JIT/just-enough-access với TTL và tự thu hồi.
6. Ghi audit actor thật, không giả làm người dùng.
7. Tách quyền export, quản lý IAM và đọc nội dung.
8. Có escalation cho dữ liệu nhạy cảm/trẻ em.
9. Thu hồi, kiểm tra quyền hữu hiệu và xử lý bản sao sau case.
10. Review quyền vendor và subprocessor định kỳ theo mức rủi ro.

### 23.2. Đường vòng qua hạ tầng

Ngay cả khi vendor không có quyền đọc API, admin cloud/DB có thể clone disk, đọc backup hoặc dùng secret để tiếp cận data plane. Cần xem **đường truy cập gián tiếp**, không chỉ role hiển thị.

### 23.3. Không cho AI agent của vendor tự nâng quyền

Nếu một hệ thống AI support nhận nội dung ticket không đáng tin và có tool đọc dữ liệu rộng, prompt injection có thể khai thác. Quyền tool cần giới hạn tại backend và không cho nội dung ticket tự trở thành lệnh hệ thống.

## 24. Xử lý thông tin chuyển qua biên giới

Khi vendor hoặc subprocessor ở nhiều khu vực, cần phân biệt:

- **Nơi lưu** dữ liệu chính.
- **Nơi xử lý** thực tế và hạ tầng compute.
- **Nơi nhân viên support truy cập từ xa**.
- **Khu vực backup và disaster recovery**.
- **Nơi log, analytics hoặc prompt AI được nhận/lưu**.
- **Vị trí các bên nhận tiếp**.
- **Pháp nhân ký hợp đồng** so với nơi hoạt động kỹ thuật.

### 24.1. Không đồng nhất “region trong dashboard” với mọi xử lý

Chọn một data center tại quốc gia A **không tự chứng minh** support, telemetry, backup, subprocessor và mô hình AI đều xử lý tại A. Cần kiểm tra cấu hình và tài liệu/điều khoản theo dịch vụ cụ thể.

### 24.2. Transfer assessment là một luồng riêng

Đối với những chế độ luật yêu cầu, có thể phải xem:
- Điều kiện cho chuyển dữ liệu.
- Cơ chế bảo đảm/bảo vệ được pháp luật công nhận.
- Thông báo hoặc thủ tục cần thực hiện.
- Đánh giá và tài liệu liên quan.
- Biện pháp bảo vệ kỹ thuật và khả năng truy cập.
- Chuỗi bên nhận/subprocessor.
- Quyền chủ thể và thực thi sau khi chuyển.

Không áp dụng mặc định các cơ chế của GDPR như SCC cho **mọi dữ liệu trên thế giới**, cũng không suy rằng ký DPA là đã giải quyết mọi yêu cầu chuyển.

## 25. Quản lý danh mục bên xử lý

Một **processor/vendor registry** giúp doanh nghiệp trả lời “Ai đang nhận và xử lý dữ liệu cá nhân, với vai trò và điều kiện nào?” mà không phải tìm từng hợp đồng trong email.

### 25.1. Các thuộc tính nên có

| Nhóm | Trường ví dụ | Mục tiêu |
| --- | --- | --- |
| Danh tính vendor | `vendor_id`, legal entity, service, owner | Tránh nhầm tên thương hiệu và pháp nhân |
| Vai trò theo luồng | `processing_activity_id`, role, role_assessment_ref | Không gán một nhãn cho mọi xử lý |
| Mục đích | `purpose_id`, documented instructions | Đối chiếu hoạt động và điều kiện |
| Dữ liệu | data categories, data subjects, sensitive flags | Giới hạn phạm vi và rủi ro |
| Bên nhận tiếp | subprocessor refs, remote access | Kiểm kê chuỗi |
| Khu vực | processing/storage/support regions | Đánh giá luồng xuyên biên giới |
| Hợp đồng | DPA/contract version, effective scope | Biết điều khoản đang áp dụng |
| Bảo vệ | controls, IAM, retention, incident | Phân công kiểm tra |
| Quyền | DSAR contacts, deletion mechanism | Định tuyến và xác minh |
| Thay đổi | last review, next review, events | Phát hiện drift |
| Chấm dứt | exit plan, deletion/return evidence | Không để dữ liệu không owner |

### 25.2. Ví dụ YAML cho một hoạt động

```yaml
vendor_id: VENDOR-MESSAGE-EXAMPLE
vendor_service: transactional_email_delivery
activity_id: SEND_ACCOUNT_RECOVERY_EMAIL
relationship:
  role_for_this_activity: processor_candidate
  controller_ref: LEARNING_PLATFORM
  assessment_ref: ROLE-ASSESSMENT-EMAIL-001
purpose:
  id: ACCOUNT_RECOVERY
  authorized_operations:
    - receive_delivery_request
    - send_message
    - report_delivery_status
data:
  allowed_fields:
    - destination_email
    - template_ref
    - expiring_message_payload
  prohibited_fields:
    - health_notes
    - academic_scores
    - full_user_profile
  subject_categories:
    - learner
scope:
  environments:
    - production
  processing_regions:
    - region_under_review
  subprocessors:
    - subprocessor_ref_pending_verification
governance:
  instruction_ref: INSTR-EMAIL-001
  contract_ref: CONTRACT-EMAIL-001
  retention_ref: RETENTION-EMAIL-001
  rights_contact_ref: PRIVACY-VENDOR-CHANNEL
  incident_channel_ref: SECURITY-VENDOR-CHANNEL
  processing_approved: false
  next_review_trigger:
    - new_purpose
    - new_data_field
    - new_subprocessor
    - new_region
    - retention_change
    - ai_training_feature
```

**Đây là ví dụ giả, không phải một vendor thực.** `processing_approved: false` và vùng/subprocessor còn chờ xác minh nghĩa hoạt động **chưa được phép bật chỉ dựa trên file YAML**. Registry không thay hợp đồng, đánh giá pháp lý hoặc kiểm chứng runtime.

### 25.3. Đặc biệt cần tách trạng thái

Một dòng `contract_signed=true` không đủ: có thể hợp đồng đã ký nhưng:
- Điều kiện xử lý chưa được xác định.
- Tính năng training chưa được kiểm tra.
- Subprocessor mới chưa được đánh giá.
- Dữ liệu gửi thừa qua SDK.
- Retention đang dùng cấu hình mặc định không phù hợp.

**Chỉ đánh dấu sẵn sàng khi các điều kiện bắt buộc cho hoạt động cụ thể đã được đáp ứng và kiểm chứng.**

## 26. Từ danh mục vendor tới cổng phê duyệt triển khai

Một dịch vụ chỉ nên chuyển sang trạng thái **được phép xử lý dữ liệu thật** khi những điều kiện áp dụng đã được đối chiếu và có owner quyết định.

### 26.1. Những cổng thường hữu ích

1. **Role gate:** Xác định vai trò của từng bên theo từng hoạt động, ghi lý do và giới hạn.
2. **Purpose gate:** Mục đích cụ thể, tính cần thiết và điều kiện pháp luật được thẩm định.
3. **Transparency gate:** Nội dung thông báo/lựa chọn cần thiết được chuẩn bị đúng phạm vi.
4. **Contract gate:** Điều khoản xử lý, chia sẻ, chuyển dữ liệu và quyền phù hợp đã có hiệu lực.
5. **Vendor gate:** Đánh giá rủi ro/an toàn và subprocessor tương ứng.
6. **Technical gate:** Chỉ gửi trường được duyệt, kiểm tra log/SDK/API và quyền.
7. **Retention gate:** Biết thời hạn, bản sao, log, backup và xóa/trả dữ liệu.
8. **Rights gate:** Biết cách thực hiện các quyền của cá nhân và xác minh downstream.
9. **Release gate:** Có rollback/kill switch và cơ chế theo dõi sai lệch sau rollout.

Cổng này không nhất thiết là chín cuộc họp; có thể tích hợp vào quy trình release. Nhưng **mỗi điều kiện phải có kết quả và bằng chứng**, không được biến thành một checkbox chung không giải thích.

### 26.2. Phân biệt ba trạng thái

| Trạng thái | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| **Được đánh giá** | Có hồ sơ đang hoặc đã phân tích | Chưa đồng nghĩa được gửi dữ liệu |
| **Được phê duyệt** | Người có thẩm quyền chấp nhận phạm vi và điều kiện | Có thể còn phụ thuộc cấu hình/test/mốc hiệu lực |
| **Đã triển khai và xác minh** | Luồng thực tế đáp ứng điều kiện được phê duyệt | Có bằng chứng vận hành và cơ chế giám sát |

Khi một điều kiện quan trọng thay đổi, hệ thống cần **đánh giá lại**, không tự giữ trạng thái đã duyệt vô hạn.

## 27. Mẫu hợp đồng dữ liệu theo mục đích

**Data contract** là bản mô tả kỹ thuật/kinh doanh giữa hệ thống gửi và hệ thống nhận. Nó bổ sung cho DPA; nó **không thay hợp đồng pháp lý**.

Ví dụ JSON cho luồng gửi email giao dịch:

```json
{
  "contract_id": "DATA-CONTRACT-ACCOUNT-RECOVERY-v2",
  "activity_id": "SEND_ACCOUNT_RECOVERY_EMAIL",
  "sender_role_ref": "LEARNING_PLATFORM_CONTROLLER",
  "receiver_role_assessment_ref": "ASSESS-PROCESSOR-EMAIL",
  "purpose_id": "ACCOUNT_RECOVERY",
  "schema_version": 2,
  "allowed_fields": [
    "destination_email",
    "template_ref",
    "one_time_content_ref"
  ],
  "prohibited_fields": [
    "full_user_profile",
    "academic_scores",
    "health_notes",
    "analytics_history"
  ],
  "allowed_operations": [
    "send_transactional_message",
    "report_delivery_status"
  ],
  "allow_reuse_for_marketing": false,
  "allow_reuse_for_ai_training": false,
  "retention_policy_ref": "RETENTION-EMAIL-v2",
  "processor_instruction_ref": "INSTRUCTION-EMAIL-v2",
  "processor_state": "approved_for_scoped_activity",
  "change_control": "review_before_new_field_or_purpose"
}
```

Các ID là ví dụ. `allow_reuse_for_ai_training: false` chỉ có giá trị khi **điều khoản, cấu hình vendor và hoạt động thực tế** bảo đảm điều đó. Một cờ trong dữ liệu nội bộ không tự ràng buộc hệ thống bên ngoài.

### 27.1. Vì sao chỉ có schema chưa đủ?

Một event đúng ba trường vẫn có thể:
- Được gửi khi không còn đủ điều kiện xử lý.
- Gửi nhầm địa chỉ của người khác.
- Bị vendor giữ quá thời hạn.
- Bị dùng cho mục đích mới.
- Bị log lại với metadata nhạy cảm.
- Tới một subprocessor chưa được đánh giá.
- Được xử lý ở phạm vi khu vực khác dự kiến.

Vì vậy phải kết hợp **schema, mục đích, trạng thái quyền, bên nhận và vòng đời**.

## 28. Ví dụ JavaScript chỉ gửi đúng phạm vi dữ liệu

Ví dụ sau minh họa **lớp giảm dữ liệu và chặn chuyển giao phía server**. Đánh giá pháp lý, quyền hiện hành, cấu hình provider và hoạt động thực tế phải do các lớp tương ứng đảm nhiệm.

```javascript
function buildApprovedDeliveryRequest({
  actorContext,
  recipient,
  message,
  vendorState,
  purposeState
}) {
  const deny = (reason) => ({ ok: false, reason });

  if (actorContext?.trustedWorkflow !== "ACCOUNT_RECOVERY") {
    return deny("UNTRUSTED_WORKFLOW");
  }

  if (vendorState?.activityApproved !== true ||
      vendorState?.roleAssessmentComplete !== true ||
      vendorState?.contractCurrent !== true) {
    return deny("VENDOR_NOT_READY");
  }

  if (purposeState?.conditionsSatisfied !== true ||
      purposeState?.restrictionBlocksProcessing === true) {
    return deny("PURPOSE_NOT_ALLOWED");
  }

  if (typeof recipient?.email !== "string" ||
      recipient.email.length > 254 ||
      !recipient.email.includes("@")) {
    return deny("INVALID_DESTINATION");
  }

  const approvedTemplates = new Set([
    "account-recovery-v2",
    "account-security-alert-v1"
  ]);

  if (!approvedTemplates.has(message?.templateRef)) {
    return deny("TEMPLATE_NOT_ALLOWED");
  }

  if (typeof message?.oneTimeContentRef !== "string" ||
      message.oneTimeContentRef.length > 128) {
    return deny("INVALID_CONTENT_REF");
  }

  // Không dùng {...recipient}, {...message} hay nguyên user profile.
  return {
    ok: true,
    activityId: "SEND_ACCOUNT_RECOVERY_EMAIL",
    payload: {
      destination_email: recipient.email,
      template_ref: message.templateRef,
      one_time_content_ref: message.oneTimeContentRef
    }
  };
}
```

### 28.1. Hạn chế và điều kiện cần bổ sung

- Mã chỉ kiểm tra **một số điều kiện giả định đã được xác minh bởi nguồn đáng tin**.
- Kiểm tra email ở đây **chưa phải validation đầy đủ**; hệ thống thật phải có bộ kiểm tra và business rules phù hợp.
- `conditionsSatisfied` không tự chứng minh căn cứ xử lý và quyền pháp lý.
- Cần xác nhận **chủ tài khoản nhận** và người thực hiện workflow đã có quyền.
- Nếu payload tham chiếu nội dung bí mật, phải bảo vệ việc tra cứu và truyền tham chiếu, hạn dùng và replay.
- Provider, API gateway và observability **không được ghi thừa raw body/token**.
- Cần có idempotency, retry, kiểm tra trạng thái mới khi tác vụ chạy trễ.
- Phải kiểm tra runtime version và cấu hình vendor thật trước production.
- Không tự xem đoạn mã này là giải pháp production-ready hay chứng cứ tuân thủ pháp lý.

### 28.2. Chặn dữ liệu trước khi gửi quan trọng hơn xóa sau

Nếu `full_user_profile` đã truyền tới vendor thì việc hệ thống sender không dùng tiếp cũng **không thu hồi được dữ liệu đã tới bên nhận**. Giảm dữ liệu tại nguồn giúp giảm rủi ro và khối lượng xóa/điều tra sau này.

## 29. Cổng kiểm soát dữ liệu trong các API và sự kiện bất đồng bộ

Một API gọi trực tiếp và một job gửi theo queue có các rủi ro khác nhau.

### 29.1. Đồng bộ

- Request đi qua authn/authz/purpose checks.
- Schema cho phép đúng trường, kích thước và định dạng.
- Đích vendor nằm trong danh mục đã duyệt.
- Payload không mang thông tin của tenant hoặc người dùng khác.
- API timeout và lỗi không làm rò raw body vào logging.
- Quyết định xử lý theo mục đích không do client tự khai.

### 29.2. Bất đồng bộ

- Event có thể được tạo khi quyền/consent còn hợp lệ nhưng **gửi sau khi trạng thái đã thay đổi**.
- Queue có thể giữ bản sao dữ liệu lâu.
- Job retry có thể gửi trùng và tạo bản ghi thừa.
- Dead-letter queue (DLQ) có thể chứa nội dung nhạy cảm.
- Consumer có thể dùng cấu hình vendor cũ hoặc mục đích đã bị dừng.
- Một webhook vendor có thể trả dữ liệu thừa hoặc của người khác.

### 29.3. Điểm kiểm tra phù hợp

```mermaid
flowchart LR
    A["Workflow hợp lệ"] --> B["Kiểm tra mục đích/rights tại nguồn"]
    B --> C["Allowlist + tối thiểu hóa payload"]
    C --> D["Queue có hạn lưu và kiểm soát"]
    D --> E["Consumer kiểm tra điều kiện tại thời điểm gửi"]
    E --> F{"Vendor/đích còn được phép?"}
    F -- "Không" --> G["Dừng, loại khỏi queue/điều tra theo chính sách"]
    F -- "Có" --> H["API vendor"]
    H --> I["ACK / trạng thái / audit giảm dữ liệu"]
```

**Không có quy tắc một kích cỡ** về việc phải xóa mọi queue ngay khi thay đổi quyền. Cách xử lý phụ thuộc mục đích, điều kiện luật và dữ liệu, nhưng phải có thiết kế để **không tiếp tục hoạt động không còn đủ điều kiện**.

### 29.4. Không dùng header “approved” từ browser làm bằng chứng

`X-Purpose-Approved: true` do trình duyệt gửi không phải nguồn thẩm quyền. Backend phải ràng buộc workflow và trạng thái đáng tin, và vendor chỉ xử lý đúng instruction.

## 30. Nhận dữ liệu trở lại từ processor

Luồng không chỉ một chiều. Processor có thể trả:
- Trạng thái gửi email.
- Kết quả phân loại ticket.
- File đã biến đổi.
- Bản ghi phân tích.
- Điểm dự đoán từ AI.
- Báo cáo sự cố hoặc logs.
- Kết quả thực hiện yêu cầu xóa.

### 30.1. Đầu ra cũng có thể là dữ liệu cá nhân

Một điểm “nguy cơ bỏ học” hoặc nhãn hành vi gắn với học viên vẫn cần được kiểm kê như **dữ liệu dẫn xuất liên quan cá nhân**, kể cả đầu vào đã được token hóa.

### 30.2. Không mở rộng mục đích chỉ vì vendor gửi thêm thuộc tính

Nếu vendor trả về `marketing_segment` trong response, nhưng mục đích của workflow chỉ cần `delivery_status`, không nên tự lưu và dùng segment đó.

### 30.3. Validate dữ liệu nhận

- Kiểm tra nguồn, chữ ký/thẩm quyền và schema.
- Chỉ nhận và lưu trường phục vụ hoạt động.
- Đối chiếu tenant, subject và correlation ID.
- Kiểm soát idempotency, replay, dữ liệu đến muộn.
- Không gửi nguyên response lỗi vào log.
- Đánh giá dữ liệu suy luận mới trước khi sử dụng.
- Xử lý dữ liệu ngoài phạm vi đã nhận một cách có kiểm soát.

Một processor **không được tự xác định tất cả các mục đích sử dụng đầu ra** chỉ vì họ tạo ra nó; vai trò và điều kiện phải được thẩm định theo từng hoạt động.

## 31. Minh bạch: thông báo cho cá nhân về bên nhận

Thông báo quyền riêng tư cần được thiết kế phù hợp luật áp dụng để người có dữ liệu hiểu:
- Loại dữ liệu nào được xử lý.
- Những mục đích chính và điều kiện áp dụng.
- Bên nhận hoặc loại bên nhận cần công bố.
- Các loại nhà cung cấp hoặc chuyển dữ liệu liên quan.
- Thời hạn/tiêu chí lưu.
- Quyền và cách liên hệ.
- Thay đổi quan trọng khi thực tế xử lý thay đổi.

### 31.1. Không đánh đồng “có thông báo” với “đã đồng ý”

Người dùng xem trang privacy notice không có nghĩa đã đồng ý một mục đích **thực sự cần đồng ý**. Ngược lại, không phải mọi hoạt động liên quan processor đều dùng đồng ý làm cơ sở pháp lý. Phải **xác định điều kiện của hoạt động cụ thể**.

### 31.2. Minh bạch theo luồng xử lý

Cùng một nhà cung cấp có thể được dùng cho:
- Gửi email khôi phục.
- Marketing.
- Phân tích tương tác.
- Dự đoán hành vi.

Không nên mô tả gộp “nhà cung cấp dịch vụ hỗ trợ kinh doanh” nếu cách diễn đạt không đủ giúp cá nhân hiểu **mục đích và tác động thực tế** theo nghĩa vụ áp dụng.

### 31.3. Quản lý phiên bản notice

Khi subprocessor, khu vực, dữ liệu hoặc mục đích thay đổi, cần đánh giá:
- Có phải thay đổi trọng yếu đối với cá nhân không?
- Có cần sửa notice, thông báo trước hoặc cơ chế lựa chọn không?
- Ngày công bố, ngày hiệu lực, phạm vi người dùng?
- Nội dung hiển thị ở các ngôn ngữ/kênh?
- Bản notice cũ có được lưu để giải thích dữ liệu đã thu trước đó?
- Hệ thống kỹ thuật đã chuyển đổi cùng lúc và được kiểm chứng chưa?

**Không dùng việc sửa notice hôm nay để tự hợp thức hóa xử lý trong quá khứ.**

## 32. Điều kiện xử lý và sự đồng ý khi có vendor

### 32.1. Thuê processor không tự tạo thêm căn cứ

Nếu nền tảng dùng email để gửi thông báo cốt lõi theo điều kiện đã xác định, thuê dịch vụ gửi email không mặc định biến hoạt động thành mục đích khác. Nhưng khi vendor **dùng email cho marketing của riêng họ**, đó là hoạt động cần đánh giá **riêng**.

### 32.2. Cần phân biệt các mệnh đề

- **“Tôi chấp nhận điều khoản dịch vụ.”** Không tự đồng nghĩa đã đồng ý mọi mục đích xử lý.
- **“Nhà cung cấp được quyền truy cập API.”** Là sự cấp phép kỹ thuật, không tự là căn cứ xử lý dữ liệu cá nhân.
- **“DPA đã ký.”** Là tài liệu điều chỉnh trách nhiệm, không thay sự cần thiết/mục đích và thông tin cho cá nhân.
- **“Người dùng cấp quyền camera/vị trí.”** Là lớp kỹ thuật, không tự cho phép vendor dùng dữ liệu ở mục đích mới.
- **“Tổ chức có lựa chọn analytics.”** Cần xem nội dung, trạng thái và phạm vi lựa chọn khi hoạt động dựa vào đồng ý.

### 32.3. Đồng ý theo mục đích

Nếu hoạt động phân tích tùy chọn cần consent theo chế độ áp dụng, cần theo dõi **mục đích, nội dung đã trình bày, trạng thái, thời điểm và cơ chế rút lại**. Không tự chuyển `granted` của mục đích A thành `granted` cho mục đích B chỉ vì dùng cùng vendor.

### 32.4. Dữ liệu trẻ em và người đại diện

Đối với dữ liệu trẻ em hoặc nhóm dễ bị tổn thương, việc chia sẻ cho processor có thể cần **thiết kế đặc biệt**, minh bạch phù hợp, giới hạn nhà cung cấp, kiểm soát profiling và xem xét điều kiện đại diện theo luật cụ thể. Không mặc định người đại diện luôn có quyền cho mọi mục đích.

## 33. Hỗ trợ quyền của chủ thể dữ liệu trong chuỗi processor

Một cá nhân có thể yêu cầu truy cập, sửa, xóa, hạn chế, phản đối, rút đồng ý hoặc thực hiện quyền khác **trong phạm vi chế độ luật áp dụng**.

### 33.1. Câu hỏi vận hành

1. Ai tiếp nhận yêu cầu và xác minh danh tính phù hợp?
2. Ai có trách nhiệm quyết định và phản hồi theo vai trò/luật?
3. Processor cần **hỗ trợ** bằng công cụ, dữ liệu, bằng chứng nào?
4. Có subprocessor nào giữ bản sao?
5. Có log, cache, backup, dữ liệu dẫn xuất hoặc model artifacts?
6. Thời hạn và ngoại lệ xử lý theo luật/thỏa thuận là gì?
7. Làm sao biết **đã thực thi thực tế**?
8. Nếu chỉ xóa một phần, phải giải thích đúng phạm vi ra sao?

### 33.2. Processor không nên tự quyết mọi yêu cầu thay controller

Khi nhận một yêu cầu trực tiếp từ chủ thể dữ liệu, processor phải xử lý **theo nghĩa vụ luật định và quy trình hợp lệ**; trong nhiều quan hệ cần chuyển/ phối hợp với controller, không tùy tiện tự quyết định xóa dữ liệu theo ý mình hoặc tiết lộ nội dung cho người chưa được xác minh.

### 33.3. Không hứa “đã xóa” khi mới gửi API request

Phân biệt rõ:
- Yêu cầu đã được ghi nhận.
- Đã chuyển tới vendor/subprocessor.
- Vendor báo hoàn thành.
- Đã **đối soát bằng chứng cần thiết**.
- Có ngoại lệ giữ phù hợp nào còn áp dụng và phạm vi nào chưa xóa.

### 33.4. Bản sao đầu ra và AI

Một hồ sơ đã được tóm tắt trong ticket, tạo embedding hoặc score trong feature store có thể vẫn liên quan cá nhân. Cần kiểm kê lineage và đánh giá quyền của cá nhân đối với **dữ liệu dẫn xuất**, không chỉ record gốc.

## 34. Retention và xóa dữ liệu ở nhà cung cấp

### 34.1. Một vendor có nhiều lớp lưu

| Lớp | Ví dụ | Câu hỏi cần hỏi |
| --- | --- | --- |
| Production data | Bảng ticket/payload giao dịch | Khi nào hết nhu cầu, cách xóa? |
| Cache | Kết quả API hoặc trang hỗ trợ | Có tự hết và bị làm mới khi quyền thay? |
| Queue/retry/DLQ | Event gửi chưa thành công | Giữ bao lâu, có dữ liệu thừa không? |
| Access/application logs | IP, user ID, lỗi | Có PII/secret, thời hạn và quyền xem? |
| Analytics/BI extract | File tổng hợp hay mức cá nhân | Có còn nhận diện hoặc kết hợp được không? |
| Backups/snapshots | Bản sao phục hồi | Chu kỳ, cách xử lý khi restore? |
| Support export | CSV, screenshot, recording | Có owner, hạn và cách thu hồi? |
| AI/training artifacts | Prompt, output, embedding, model state | Có khả năng liên hệ cá nhân/được giữ hay dùng lại? |
| Subprocessor copies | Storage/logging/CRM ngoài | Ai chịu trách nhiệm đối soát? |

### 34.2. Không coi “delete API trả 200” là xóa mọi nơi

Một API có thể xóa record hoạt động nhưng không nói gì về backup hoặc bản sao. Cần xác định **phạm vi, tiêu chí, hạn thực hiện và bằng chứng** của từng lớp theo điều kiện pháp luật và hợp đồng.

### 34.3. Quy trình exit của vendor

Khi chấm dứt:
1. Dừng luồng dữ liệu mới.
2. Xác định dữ liệu, hệ thống và subprocessor liên quan.
3. Trả dữ liệu cần thiết bằng cách an toàn, giới hạn phạm vi.
4. Xóa/giảm định danh dữ liệu không còn được phép giữ.
5. Ghi ngoại lệ giữ khi có căn cứ và giới hạn xử lý.
6. Thu hồi API keys, tài khoản hỗ trợ, IAM, VPN và quyền truy cập từ xa.
7. Đối soát export, backup và quyền tại subprocessor khi phù hợp.
8. Nhận bằng chứng/biên bản theo nghĩa vụ áp dụng.
9. Cập nhật registry và thông báo khi cần.
10. Kiểm thử dịch vụ mới không tiếp tục gửi tới endpoint cũ.

### 34.4. Không nhất thiết xóa ngay mọi bản sao bất chấp luật

Một số dữ liệu có thể phải giữ do nghĩa vụ khác hoặc tranh chấp phù hợp. Không nên cam kết xóa vô điều kiện khi điều này trái nghĩa vụ áp dụng; cần **tách mục đích giữ, phạm vi, thời hạn và hạn chế sử dụng**.

## 35. Khi processor gặp sự cố dữ liệu

Một processor có thể:
- Bị lộ token truy cập dữ liệu.
- Gửi nhầm email cho người nhận khác.
- Bị tấn công ransomware.
- Cho nhân viên xem dữ liệu sai tenant.
- Làm lộ prompt và nội dung ticket qua logging.
- Để subprocessor sai cấu hình object storage.
- Gửi event analytics ngoài phạm vi.
- Không xóa dữ liệu trong thời hạn đã cam kết.

### 35.1. Những vấn đề phải phối hợp

- Phát hiện và phân loại sự kiện.
- Giới hạn quyền/truyền dữ liệu bị ảnh hưởng.
- Bảo toàn bằng chứng phù hợp.
- Xác định hoạt động, cá nhân, trường dữ liệu, thời gian, bên nhận.
- Đánh giá rủi ro quyền riêng tư và nghĩa vụ pháp luật.
- Thông tin/ phối hợp giữa các bên có đúng trách nhiệm?
- Xử lý quyền, hỗ trợ người bị ảnh hưởng nếu cần.
- Khắc phục ở processor và subprocessor.
- Kiểm chứng việc sửa và ngăn tái diễn.

### 35.2. Phân biệt processor thông báo controller và việc thông báo ra ngoài

Trong khung GDPR, khi **processor biết có vi phạm dữ liệu cá nhân**, có nghĩa vụ thông báo cho controller **không chậm trễ không cần thiết** theo điều kiện của Điều 33(2); việc controller có nghĩa vụ thông báo cơ quan giám sát hoặc cá nhân liên quan là **bước đánh giá khác**. Các chế độ pháp luật khác có thể yêu cầu nội dung, thời hạn và người thông báo khác.

Không dùng một **mốc 72 giờ** như thể nó áp dụng trực tiếp và giống nhau cho mọi sự cố processor, mọi chủ thể và mọi nước.

### 35.3. Sự cố không nhất thiết do hacker

Vendor **cố ý dùng dữ liệu đúng quyền kỹ thuật nhưng sai mục đích được phép**, hoặc nhân viên tải file không cần thiết, có thể là vấn đề privacy đáng kể dù không có malware. Cần đánh giá và xử lý theo bản chất, không chỉ chờ hệ thống security phát cảnh báo.

## 36. Mẫu event audit cho luồng gửi dữ liệu

Một audit event không nên chứa toàn bộ hồ sơ người dùng hoặc token. Chỉ cần metadata hỗ trợ điều tra:

```json
{
  "event_id": "PROCESSOR-DISCLOSURE-EVT-001",
  "occurred_at": "2026-12-04T02:30:00Z",
  "activity_id": "SEND_ACCOUNT_RECOVERY_EMAIL",
  "vendor_id": "VENDOR-MESSAGE-EXAMPLE",
  "sender_system": "identity_service",
  "purpose_id": "ACCOUNT_RECOVERY",
  "instruction_ref": "INSTRUCTION-EMAIL-v2",
  "contract_ref": "DATA-CONTRACT-ACCOUNT-RECOVERY-v2",
  "schema_version": 2,
  "data_categories": ["contact_email", "transactional_message"],
  "recipient_scope_ref": "ACCOUNT-EXAMPLE-019",
  "authorized_destination_ref": "VENDOR-EMAIL-ENDPOINT-01",
  "decision": "allow",
  "delivery_state": "accepted",
  "correlation_id": "FLOW-EXAMPLE-041"
}
```

### 36.1. Event này chứng minh điều gì?

Có thể hỗ trợ xác định **hệ thống đã quyết định/gửi một sự kiện theo mục đích và endpoint tương ứng**, tùy mức độ tin cậy của log.

**Không tự chứng minh**:
- Người dùng đã đồng ý hợp lệ nếu hoạt động đòi consent.
- Dữ liệu đã bị xóa khỏi vendor.
- Không có luồng khác từ browser/SDK.
- Endpoint không chuyển tiếp tới subprocessor.
- Nhà cung cấp không dùng lại dữ liệu.
- Nội dung thỏa thuận đúng theo luật.
- Toàn bộ payload chỉ gồm trường đã duyệt nếu chưa kiểm chứng thực tế.

### 36.2. Bảo vệ audit

Audit chứa dữ liệu về nhân viên và chủ thể. Cần giới hạn quyền, mục đích, retention, kiểm soát sửa/xóa và không ghi thêm fingerprint/IP chỉ vì “cần bằng chứng” khi chưa có nhu cầu cụ thể.

## 37. Theo dõi sai lệch giữa vendor đã duyệt và vendor thực tế

**Processor drift** là sự khác nhau giữa quan hệ/luồng đã được đánh giá và hành vi xử lý thực tế.

### 37.1. Ví dụ drift

| Thiết kế được phê duyệt | Hành vi phát sinh | Cách phát hiện |
| --- | --- | --- |
| Chỉ gửi email/ID template | API gửi nguyên user profile | Schema contract test và payload inspection bằng dữ liệu giả |
| Không gửi event analytics phụ trợ | SDK tự gửi khi app khởi động | Network test trước điều kiện |
| Chỉ xử lý trong vùng đã đánh giá | Log/backup hoặc support truy cập từ vùng khác | Cấu hình, hợp đồng, data flow, vendor assurance |
| Không sử dụng ticket để training | AI tool bật feature training/reuse | Review phiên bản terms, cấu hình, audit |
| Không có quyền export | Support role có nút download toàn bộ | Access test và IAM review |
| Retention theo lịch đã duyệt | Vendor giữ DLQ/file export quá thời hạn | Evidence request và sample verification |
| Subprocessor A được đánh giá | Vendor thêm B | Change notice và registry reconciliation |
| Chỉ xử lý ticket thuộc tenant | Công cụ support xem tenant khác | Negative test trên dữ liệu giả |
| Xóa theo yêu cầu đã hoàn thành | Warehouse/AI còn bản sao | Lineage và downstream verification |

### 37.2. Giám sát trước và sau triển khai

Trước:
- Review schema, endpoint, SDK, hợp đồng và role.
- Kiểm thử payload bằng dữ liệu giả.
- Kiểm tra mục đích/điều kiện trước hoạt động.
- Kiểm tra quyền support, logs, retention.
- Xác minh khu vực, subprocessor và bản dịch notice khi cần.

Sau:
- Theo dõi phiên bản SDK/API và endpoint mới.
- Đối chiếu lượng trường và data categories.
- Kiểm tra quyền/truy cập vendor sau thay đổi.
- Kiểm thử rút lựa chọn/DSAR và trường hợp offline.
- Rà soát báo cáo audit, incident và ngoại lệ.
- Đối soát lịch giữ/xóa và exit readiness.

### 37.3. Không dựa hoàn toàn vào vendor dashboard

Một dashboard có thể chỉ hiển thị sự kiện tổng hợp và **không phản ánh raw request, log, IP, subprocessor hoặc truy cập hỗ trợ**. Cần phối hợp nhiều loại bằng chứng, không tạo niềm tin giả vì có biểu đồ đẹp.

## 38. Khi vendor hoặc subprocessor thay đổi

Những thay đổi thường cần đánh giá:
- Thêm mục đích xử lý hoặc mục đích riêng.
- Thêm trường hoặc phân loại dữ liệu.
- Thay tính năng logging/training của AI.
- Thêm subprocessor hoặc chuyển khu vực.
- Thêm quyền remote support/admin.
- Thay retention hoặc quyền xóa.
- Đổi API/SDK endpoint hoặc schema.
- Bổ sung xuất dữ liệu/hợp nhất định danh.
- Tái cấu trúc pháp nhân hoặc điều khoản.
- Thay vai trò controller/processor cho một hoạt động.

### 38.1. Không chỉ xem email “chúng tôi đã cập nhật chính sách”

Cần đối chiếu:
- Thay đổi cụ thể và phạm vi ảnh hưởng.
- Điều khoản có hiệu lực từ khi nào.
- Có quyền xem xét/phản đối/chấm dứt theo thỏa thuận hoặc luật không.
- Điều kiện pháp lý, transparency và cơ chế lựa chọn của chủ thể có bị tác động?
- Hệ thống cần tắt/bật/chỉnh cấu hình nào?
- Dữ liệu đã thu trước đây có bị dùng tiếp trong phạm vi mới không?
- Thời hạn và bằng chứng xử lý dữ liệu cũ nếu không tiếp tục.

### 38.2. Cổng phát hành thay đổi

```mermaid
flowchart TD
    A["Vendor thay API, SDK, terms, subprocessor"] --> B["Đăng ký change và đánh giá phạm vi"]
    B --> C["Role/purpose/legal + privacy impact review"]
    C --> D["Đối chiếu contract, notice, rights, retention"]
    D --> E["Kiểm tra config, schema, traffic, support access"]
    E --> F{"Mọi điều kiện bắt buộc được đáp ứng?"}
    F -- "Chưa" --> G["Giữ luồng ảnh hưởng ở trạng thái an toàn / xử lý blocker"]
    F -- "Có" --> H["Phê duyệt release theo phạm vi"]
    H --> I["Triển khai và kiểm chứng runtime"]
    I --> J["Theo dõi drift và đánh giá lại khi thay đổi"]
    G --> C
```

**Đánh giá thay đổi không có nghĩa luôn phải thu lại sự đồng ý.** Việc thông báo, thu/đổi lựa chọn hay biện pháp khác phụ thuộc **bản chất hoạt động và luật áp dụng**.

## 39. Đánh giá tác động quyền riêng tư với vendor

Một PIA/DPIA hoặc phương thức đánh giá tương đương có thể cần được **sàng lọc hoặc thực hiện** theo quy định và mức độ rủi ro khi:
- Dữ liệu trẻ em/nhạy cảm được đưa cho bên ngoài.
- Theo dõi quy mô lớn hoặc hợp nhất nhiều nguồn.
- AI lập hồ sơ hay hỗ trợ quyết định tác động đáng kể.
- Vendor có truy cập trực tiếp production data.
- Có chuỗi subprocessor phức tạp hoặc luồng xuyên biên giới.
- Không rõ khả năng thực hiện quyền/xóa dữ liệu dẫn xuất.
- Dữ liệu được dùng lại cho mục đích khác ban đầu.
- Khả năng thiệt hại khó khắc phục hoặc quyền truy cập quá rộng.

### 39.1. Cấu trúc đánh giá

1. **Mục đích và tính cần thiết:** Có thật phải gửi dữ liệu không?
2. **Data flow:** Những trường nào, ở đâu, ai nhận, luồng tiếp?
3. **Vai trò:** Ai quyết định mục đích/phương tiện và ai xử lý theo chỉ dẫn?
4. **Luật/điều kiện:** Có vấn đề minh bạch, quyền, dữ liệu nhạy cảm hoặc khu vực không?
5. **Tác động:** Nhận diện, lộ, profiling, quyền bị cản trở, quyết định sai, mất kiểm soát bên nhận.
6. **Biện pháp:** Giảm dữ liệu, scope, encryption, contract, PAM/JIT, audit, retention, xóa.
7. **Rủi ro còn lại:** Điều gì chưa giải quyết và owner nào quyết định?
8. **Kiểm chứng:** Test, vendor evidence, xác nhận xử lý quyền.
9. **Trigger tái đánh giá:** Schema, SDK, model, khu vực, subprocessor, mục đích.
10. **Quyết định triển khai:** Có thẩm quyền, phạm vi và điều kiện trước khi bật.

### 39.2. Một rủi ro thấp trên giấy không tự miễn nghĩa vụ

Một bảng “risk score = low” không thay thế điều kiện bắt buộc của chế độ luật áp dụng. Cần xem **tính chất xử lý** và rủi ro thực tế, đặc biệt ở những trường hợp nhạy cảm.

### 39.3. Đánh giá mục đích của vendor khác đánh giá bảo mật

Dữ liệu có thể được mã hóa mạnh nhưng bị dùng để training/model profiling không được đánh giá. Cần kiểm tra **cả mục đích, vai trò, quyền và điều kiện xử lý**, không chỉ kiểm tra TLS, SOC report hoặc penetration test.

## 40. Phân công trách nhiệm giữa tổ chức và vendor

**RACI** là mô hình phân công quản trị: **R – Responsible** (thực hiện), **A – Accountable** (chịu trách nhiệm cuối theo quy trình), **C – Consulted** (tham vấn), **I – Informed** (được thông tin). RACI nội bộ **không thay đổi vai trò và nghĩa vụ pháp lý** của controller, processor hoặc những bên khác theo chế độ luật áp dụng.

| Hoạt động | Product/Data owner | Privacy/Legal | Security/Engineering | Procurement/Vendor mgmt | DPO khi có | Lãnh đạo có thẩm quyền |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục đích và dữ liệu cần thuê xử lý | R | C | C | I | C | A theo mô hình |
| Phân loại vai trò theo hoạt động | R | R | C | C | C/giám sát | A theo thẩm quyền |
| Đánh giá cần thiết/tối thiểu hóa | R | C | R | I | C | A theo owner |
| Sàng lọc PIA/DPIA | R | R | C | C | C/giám sát | A theo quy trình |
| Thẩm định DPA và điều kiện chia sẻ | C | R | C | R | C | A |
| Thẩm định an toàn/vendor | C | C | R | R | C | A theo rủi ro |
| Chọn schema/API, kiểm thử payload | R | C | R | C | I | A thuộc owner |
| Đánh giá subprocessor và khu vực mới | C | R | R/C | R | C | A |
| Công bố thông tin/lựa chọn khi áp dụng | R | R | R/C | I | C | A |
| Xử lý quyền chủ thể qua vendor | R | R/C | R | C | C | A thuộc owner |
| Theo dõi retention, deletion, exit | R | C | R | R | C | A |
| Phối hợp sự cố processor | R | R | R | R | C | A |
| Giám sát và đánh giá lại định kỳ | R | R/C | R | R | C | A |

### 40.1. Vendor cũng cần owner và đầu mối rõ

Ở phía vendor thường có các vai trò:
- Chủ quan hệ hợp đồng.
- Đầu mối xử lý dữ liệu và chỉ dẫn.
- Bộ phận security/incident.
- Bộ phận quản lý subprocessor.
- Đội kỹ thuật API, retention và xóa.
- Nhân sự được cấp quyền hỗ trợ.
- Đầu mối thực hiện yêu cầu quyền cá nhân.

Không nên chỉ lưu một email `sales@vendor` nếu không có kênh an toàn/khẩn cấp và cơ chế xác nhận trách nhiệm.

### 40.2. DPO không tự phê duyệt mọi mục đích

Nếu DPO được chỉ định với chức năng giám sát/tư vấn và yêu cầu độc lập theo luật áp dụng, **không mặc định biến DPO thành người quyết định mục đích** hoặc dùng chữ ký DPO để thay trách nhiệm của người có thẩm quyền.

## 41. Chỉ số vận hành để giám sát bên xử lý

| Chỉ số | Điều nó giúp hiểu | Bẫy diễn giải |
| --- | --- | --- |
| % luồng dữ liệu có role assessment | Độ bao phủ phân loại vai trò | Một nhãn toàn vendor có thể che nhiều vai trò |
| % vendor có owner và mục đích rõ | Năng lực giải trình | Danh mục có tên nhưng thiếu data flow vẫn chưa đủ |
| % hoạt động có hợp đồng/điều khoản phù hợp | Quản trị văn bản | Hợp đồng ký chưa đồng nghĩa payload thực tế phù hợp |
| % luồng có schema allowlist | Giảm dữ liệu chia sẻ | Client SDK có thể gửi ngoài API đã kiểm tra |
| % thay đổi subprocessor được đánh giá | Năng lực quản lý chuỗi | Email chưa đọc không phải review |
| % yêu cầu quyền downstream được xác minh | Khả năng thực hiện quyền | `request_sent` chưa phải `completed_verified` |
| Số quyền vendor support quá hạn | Quyền rộng kéo dài | Cần xét đường vào cloud/DB và export |
| Tỷ lệ job xóa đúng lịch/đúng phạm vi | Retention effectiveness | Backup, log và vendor phụ có thể chưa theo |
| Số lần gửi dữ liệu ngoài schema | Detection của drift | Cần xử lý dữ liệu đã gửi, không chỉ số lỗi |
| Số endpoint/vendor mới chưa duyệt | Shadow processors và tích hợp | Có thể có đường browser/mobile không thấy |
| Số finding quan trọng quá hạn | Rủi ro tồn đọng | Không được đóng bằng một checkbox |
| Exit readiness của vendor trọng yếu | Khả năng rời dịch vụ | Chưa kiểm thử export/xóa thì chưa thể tin chắc |

### 41.1. Phân biệt ba tỷ lệ dễ nhầm

- **Reviewed rate:** Có người đã xem hồ sơ.
- **Actioned rate:** Có quyết định và lệnh khắc phục.
- **Verified rate:** Đã kiểm tra quyền, dữ liệu và cấu hình thực tế.

Một chương trình có `reviewed_rate=100%` nhưng `verified_rate=40%` **chưa thể tuyên bố phần còn lại đã xử lý xong**.

### 41.2. Giám sát phải tối thiểu hóa

Đừng thu thêm nhật ký hành vi chi tiết của từng nhân viên vendor chỉ để tính KPI nếu **số liệu tổng hợp và audit metadata phù hợp** đã đủ. Hoạt động kiểm tra vendor cũng xử lý dữ liệu cá nhân, cần mục đích và retention.

## 42. Ma trận kiểm thử cho quan hệ processor

| Kiểm thử | Cách thực hiện bằng dữ liệu giả | Kết quả kỳ vọng |
| --- | --- | --- |
| Trường mới ngoài hợp đồng | Client gửi thêm `health_notes` | Không chuyển dữ liệu thừa; phát hiện log ingress nếu có |
| Sai mục đích | Workflow marketing gọi endpoint giao dịch | Chặn hoặc chuyển luồng được thẩm định riêng |
| Trạng thái quyền đã đổi | Người dùng rút lựa chọn liên quan, queue còn event | Không tiếp tục xử lý trái điều kiện hiện hành |
| Payload từ tenant khác | Gửi ref người dùng không thuộc tenant | Chặn tại server, không lưu ở vendor |
| SDK tự gửi khi app khởi động | Mở app với trạng thái chưa đủ điều kiện | Không khởi tạo/gửi luồng phụ trợ thuộc phạm vi |
| Vendor không được phê duyệt | Đổi endpoint sang vendor khác | Chặn theo registry/policy |
| Subprocessor thay đổi | Vendor cập nhật danh sách | Trigger review; không tự coi mọi thay đổi được duyệt |
| Training/reuse bật ngoài mong muốn | Cấu hình gói AI đổi | Phát hiện và chặn/đánh giá trước dữ liệu thật |
| Support không có ticket | Nhân viên vendor mở hồ sơ | Deny |
| Support đọc tenant khác | Yêu cầu vượt tenant | Deny và audit |
| Export toàn bộ | Token chỉ được gửi email thử export | Không có quyền thực thi |
| Log chứa secret | Request giả có token thử nghiệm | Secret không hiện trong log/response |
| Webhook bị giả mạo | Signature hoặc sender không phù hợp | Reject, không ghi dữ liệu |
| Webhook gửi trùng | Cùng event id qua retry | Không tạo bản ghi nghiệp vụ trùng ngoài thiết kế |
| Delete request | Gửi lệnh xóa theo ID giả | Có kết quả và bằng chứng trong phạm vi |
| DLQ quá hạn | Event giả mắc kẹt | Áp dụng tiêu chí lưu/xử lý thích hợp |
| Backup restore | Restore snapshot cũ có trạng thái quyền cũ | Không tự mở lại luồng không đủ điều kiện |
| Vendor hỗ trợ từ khu vực mới | Thay cấu hình/nhân sự remote | Phát hiện nghĩa vụ đánh giá nếu liên quan |
| Dừng hợp đồng | Revoke token và endpoint | Không còn gửi/nhận, đối soát dữ liệu đã lưu |
| Truy vấn dữ liệu lịch sử | Hỏi dữ liệu đã gửi ở ngày X | Tìm được hoạt động, vai trò, version, bên nhận |

### 42.1. Test âm và dương

- **Test dương:** Luồng hợp lệ với phạm vi tối thiểu vẫn hoạt động.
- **Test âm:** Luồng ngoài mục đích, dữ liệu ngoài schema, sai tenant, vendor chưa duyệt hoặc quyền hết hạn bị chặn.
- **Regression test:** Nâng SDK, đổi API, thay backend, subprocessor hoặc restore không làm mất kiểm soát.

Không dùng dữ liệu người thật để gửi sang endpoint chưa được phê duyệt chỉ nhằm chứng minh test đã chặn. Dùng dữ liệu giả và môi trường được kiểm soát.

### 42.2. Kiểm thử không thay đánh giá vai trò

Hai hệ thống có thể trao đổi payload đúng và mã hóa tốt, nhưng bên nhận dùng dữ liệu cho mục đích riêng chưa được đánh giá. Cần kết hợp **test kỹ thuật và xem xét điều khoản/hoạt động nghiệp vụ**.

## 43. Tình huống thực hành 1: SaaS hỗ trợ chứa thông tin trẻ em

### 43.1. Bối cảnh

Một nền tảng học tập triển khai SaaS hỗ trợ khách hàng. Ticket có thể chứa tên học viên, điểm, ảnh bài tập và ghi chú của phụ huynh. Bản đề xuất tích hợp gửi nguyên `user_profile`, toàn bộ lịch sử học và nhiều file đính kèm sang SaaS.

### 43.2. Phân tích

**Mục đích nghiệp vụ:** Tiếp nhận và giải quyết yêu cầu hỗ trợ.

**Câu hỏi vai trò:** Nền tảng quyết định mục đích xử lý ticket hay SaaS tự quyết mục đích khác? Có tính năng AI training hoặc phân tích dùng riêng không? Đánh giá mỗi hoạt động.

**Rủi ro:** Dữ liệu học viên nhỏ tuổi có thể xuất hiện trong ticket dù không cần; support vendor và subprocessors có thể có quyền quá rộng; lưu bản sao lâu hoặc chia sẻ ngoài mục đích.

### 43.3. Thiết kế đề xuất

1. Không gửi nguyên `user_profile`; tạo DTO theo loại ticket.
2. Chỉ gửi account ref, trạng thái lỗi và nội dung tối thiểu.
3. Che thông tin nhạy cảm trong ảnh/file khi khả thi và phù hợp.
4. Đưa cảnh báo không gửi thông tin thừa trên form.
5. Gắn ticket với tenant, subject và nhân sự hỗ trợ được phân công.
6. Giới hạn truy cập vendor support theo case/TTL và audit.
7. Xem các tính năng AI tóm tắt/training theo mục đích riêng.
8. Xác định retention, backup, subprocessor và cơ chế xóa.
9. Thực hiện sàng lọc PIA/DPIA theo phạm vi và rủi ro.
10. Test payload/log và yêu cầu xóa bằng hồ sơ giả trước phát hành.

### 43.4. Kết luận

SaaS có thể là processor cho **xử lý ticket theo chỉ dẫn**, nhưng không được suy mọi hoạt động thứ cấp của họ tự động thuộc cùng phạm vi. Tối thiểu hóa trước khi gửi giúp giảm cả **rủi ro trẻ em và chi phí thực thi quyền**.

## 44. Tình huống thực hành 2: Công cụ AI muốn dùng ticket để huấn luyện

### 44.1. Bối cảnh

Bộ phận support tích hợp AI API để tóm tắt ticket. Điều khoản mới của nhà cung cấp nói họ có thể dùng input/output để “cải thiện chất lượng mô hình” trong một số cấu hình hoặc gói dịch vụ.

### 44.2. Những giả định sai cần tránh

- “Tất cả AI providers luôn là processors.”
- “Tắt history trong giao diện nghĩa toàn bộ log/training đã dừng.”
- “DPA có rồi thì dùng dữ liệu cho mọi mục đích là được.”
- “Prompt chỉ có mã học viên nên chắc chắn ẩn danh.”
- “Vendor bảo không train nghĩa không cần xem cấu hình, backup và subprocessor.”

### 44.3. Cách xử lý

| Khía cạnh | Hành động |
| --- | --- |
| Mục đích | Tách **inference tóm tắt** khỏi **training/improvement** |
| Vai trò | Đánh giá provider theo mỗi hoạt động và điều khoản hiện hành |
| Dữ liệu | Giảm/loại bỏ nội dung nhạy cảm, dùng dữ liệu giả khi test |
| Điều kiện xử lý | Thẩm định căn cứ, minh bạch và lựa chọn khi áp dụng |
| Hợp đồng | Làm rõ documented instructions, retention, reuse, subprocessor |
| Kỹ thuật | Kiểm soát model/gói, logging, endpoints, output và tool scopes |
| Privacy impact | Sàng lọc rủi ro profiling, trẻ em và dữ liệu bên thứ ba |
| Quyền | Có cách tìm/xóa/hạn chế bản copy hoặc dữ liệu dẫn xuất phù hợp? |
| Release | Chỉ mở tính năng đủ điều kiện; có kill switch và audit |

### 44.4. Kết luận

**Quyền được dùng AI để tóm tắt ticket không tự là quyền được huấn luyện mô hình thương mại bằng ticket.** Cần xác định và giám sát cả mục đích mà nhà cung cấp tự quyết định.

## 45. Tình huống thực hành 3: Payment provider có nhiều vai trò

### 45.1. Bối cảnh

Một nền tảng bán khóa học thuê dịch vụ thanh toán. Đội product gọi nhà cung cấp là “processor cho mọi dữ liệu”. Hợp đồng lại mô tả việc bên thanh toán thực hiện một số nghĩa vụ chống gian lận và báo cáo theo quy định của họ.

### 45.2. Phân tích theo hoạt động

1. **Tạo đơn hàng:** Ai quyết định dữ liệu tài khoản và mục đích bán khóa?
2. **Khởi tạo thanh toán:** Bên nhận cần những trường nào để thực hiện thanh toán?
3. **Kiểm soát gian lận:** Bên nào quyết định quy tắc, mục đích và nghĩa vụ?
4. **Lưu hồ sơ giao dịch:** Có nghĩa vụ độc lập, thời hạn và bên nhận nào?
5. **Marketing:** Có việc dùng dữ liệu thanh toán cho mục đích quảng cáo khác không?
6. **Hoàn tiền/tranh chấp:** Ai có quyền cung cấp, sửa và lưu dữ liệu?

### 45.3. Quyết định cần được ghi

- Vai trò theo từng hoạt động, không chỉ một nhãn vendor.
- Mô tả dòng dữ liệu, đơn vị pháp lý và người nhận tiếp.
- Điều kiện thông tin và bảo vệ dữ liệu cá nhân.
- Giới hạn dữ liệu nền tảng cần nhận/lưu: có thể chỉ cần **mã giao dịch và trạng thái** thay chi tiết thanh toán.
- Trách nhiệm quyền, retention, sự cố và phối hợp.
- Cơ chế giám sát thay đổi điều khoản hoặc nhà cung cấp thanh toán tiếp.

### 45.4. Kết luận

**Chức danh processor trong hợp đồng không nên che mất mục đích và nghĩa vụ độc lập của một payment provider khi chúng thực sự tồn tại.** Cần kết luận theo từng luồng và luật áp dụng.

## 46. Tình huống thực hành 4: SDK analytics gửi dữ liệu ngoài mục đích

### 46.1. Bối cảnh

Nền tảng học bật SDK “đo trải nghiệm học viên”. Bản cấu hình gửi mã thiết bị, thời gian mở ứng dụng, khóa đang học và một số trường profile. SDK khởi tạo ngay khi app mở và gửi dữ liệu trực tiếp tới domain vendor.

### 46.2. Rủi ro

- Điểm thu tự động **không thể hiện qua backend**.
- Một số khóa học hoặc hành vi có thể tiết lộ thông tin nhạy cảm.
- Mã thiết bị cho phép liên kết hành vi.
- Sự kiện đến vendor trước khi điều kiện xử lý/lựa chọn được thực thi khi cần.
- Điều khoản vendor có thể cho phép dùng lại dữ liệu theo mục đích riêng.
- Offline queue có thể gửi event cũ sau khi người dùng thay đổi lựa chọn.

### 46.3. Hướng xử lý

1. Kiểm tra network ngay khi app khởi động, trước/sau lựa chọn liên quan.
2. Tách mục đích **analytics tùy chọn** khỏi chức năng học tập cốt lõi.
3. Xác định vai trò vendor theo **reporting cho nền tảng** và các mục đích riêng nếu có.
4. Không khởi tạo/thu trong trường hợp điều kiện chưa đáp ứng.
5. Chỉ gửi event và field allowlist thực sự cần.
6. Kiểm tra ID, retention, quyền xóa, training và subprocessor.
7. Kiểm tra offline queue và đồng bộ trạng thái quyền.
8. Gắn release/SDK version với assessment và test.
9. Đánh giá sử dụng dữ liệu quá khứ nếu phát hiện đã gửi ngoài phạm vi.
10. Có cơ chế tắt tính năng và khắc phục khi cần.

### 46.4. Kết luận

**Một SDK không phải “bên thứ nhất” chỉ vì được nhúng vào app.** Cần kiểm kê đường dữ liệu trực tiếp, vai trò và hoạt động thực tế của nhà cung cấp.

## 47. Tình huống thực hành 5: Subprocessor mới tại khu vực khác

### 47.1. Bối cảnh

Nhà cung cấp dịch vụ ticket thông báo sẽ thêm một subprocessor để xử lý log tại khu vực khác. Tổ chức đã chọn khu vực lưu chính trong hợp đồng và cho rằng mọi dữ liệu “đều ở trong nước”.

### 47.2. Những câu hỏi cần trả lời

- Dữ liệu trong log là gì? Có PII, IP, token, nội dung ticket hoặc metadata liên hệ cá nhân không?
- Subprocessor mới có nhận raw log hay chỉ metrics giảm dữ liệu?
- Dữ liệu được lưu, xử lý và truy cập từ khu vực nào?
- Thỏa thuận có cơ chế ủy quyền/đánh giá thay đổi processor tiếp theo ra sao?
- Có yêu cầu chuyển dữ liệu xuyên biên giới hoặc đánh giá bổ sung không?
- Cần sửa thông báo, quyền lựa chọn hoặc tài liệu nào theo điều kiện thực tế?
- Nếu không chấp thuận thay đổi, tổ chức có thể **chặn luồng, thay cấu hình hoặc rời dịch vụ** không?
- Dữ liệu cũ ở khu vực/subprocessor trước đó được xử lý thế nào?

### 47.3. Phương án

1. Tạo change request với phạm vi mới.
2. Đối chiếu vai trò và hợp đồng/ủy quyền subprocessor.
3. Kiểm tra data flow/log và các địa điểm kỹ thuật thật.
4. Xem nghĩa vụ luật áp dụng cho khu vực.
5. Đánh giá giảm dữ liệu hoặc tắt log không cần.
6. Ghi quyết định có thẩm quyền trước khi mở luồng cần điều kiện mới.
7. Test, kiểm chứng, cập nhật registry.
8. Theo dõi quyền, retention và dữ liệu đã có.

**Bài học:** “Primary data region” **không phải bằng chứng duy nhất** về mọi điểm xử lý, hỗ trợ và backup.

## 48. Tình huống thực hành 6: Processor gặp sự cố và phát hiện dùng lại dữ liệu

### 48.1. Bối cảnh

Nhà cung cấp CRM phát hiện một tài khoản hỗ trợ bị chiếm và một số ticket bị truy cập. Điều tra sau đó còn cho thấy một tính năng AI ở vendor đã ghi nội dung ticket vào kho phân tích ngoài phạm vi thỏa thuận.

### 48.2. Hai vấn đề cần tách

- **Sự cố truy cập trái phép:** Ai đã xem dữ liệu, khi nào, phạm vi và nguy cơ?
- **Xử lý ngoài chỉ dẫn/mục đích:** Tính năng AI đã dùng nội dung vào đâu, từ bao giờ, bởi bên nào, và có bản sao/dữ liệu dẫn xuất không?

Không đủ nếu chỉ báo “đã đổi mật khẩu tài khoản hỗ trợ”.

### 48.3. Cách phối hợp

```mermaid
flowchart TD
    A["Vendor phát hiện sự cố hoặc sai mục đích"] --> B["Khoanh truy cập/luồng dữ liệu và bảo toàn bằng chứng"]
    B --> C["Thông báo và phối hợp với bên có trách nhiệm theo luật/thỏa thuận"]
    C --> D["Phân loại dữ liệu, cá nhân, thời điểm, subprocessor"]
    D --> E["Đánh giá nghĩa vụ thông báo, quyền và biện pháp"]
    E --> F["Xử lý bản sao, tài khoản, AI artifacts và khắc phục"]
    F --> G["Kiểm chứng kết quả, cập nhật hợp đồng và controls"]
    G --> H["Đóng finding nếu đủ bằng chứng; theo dõi rủi ro còn lại"]
```

### 48.4. Bằng chứng cần yêu cầu trong giới hạn phù hợp

- Thời điểm phát hiện và mốc hoạt động.
- Đường truy cập, permission và cách bị lạm dụng.
- Những loại dữ liệu và người bị ảnh hưởng.
- Vendor/subprocessor liên quan.
- Dữ liệu đã export hoặc dùng cho AI ra sao.
- Quy trình containment, xóa/giảm dữ liệu và trạng thái xác minh.
- Khả năng cung cấp thông tin/ hỗ trợ quyền.
- Nguyên nhân gốc và kiểm soát phòng ngừa lặp lại.

### 48.5. Kết luận

Phân biệt **vi phạm an toàn** với **xử lý ngoài mục đích/chỉ dẫn** giúp tránh bỏ sót nghĩa vụ quyền riêng tư. Hai vấn đề có thể xảy ra đồng thời và cần biện pháp tương ứng.

## 49. Kế hoạch xây dựng quản trị processor theo từng giai đoạn

Một đội chưa có hệ thống quản trị vendor đầy đủ có thể đi theo bốn giai đoạn, tùy nguồn lực và rủi ro:

### 49.1. Giai đoạn A: nhận diện luồng và vai trò

- Lập danh sách hệ thống gửi dữ liệu ra ngoài: API, cloud, SDK, SaaS, AI, logs.
- Tìm những bên nhận có dữ liệu cá nhân nhạy cảm hoặc khối lượng lớn.
- Gắn owner, mục đích, loại dữ liệu, khu vực và contract.
- Phân loại sơ bộ vai trò **theo hoạt động**.
- Sàng lọc luồng không owner, không rõ mục đích hoặc không có điều kiện.

**Đầu ra:** Bản đồ dữ liệu thực tế và danh sách khoảng trống ưu tiên.

### 49.2. Giai đoạn B: hợp đồng và kiểm soát tối thiểu

- Rà vai trò và DPA/điều khoản chia sẻ.
- Thiết kế API schema allowlist.
- Hạn quyền support, tài khoản dịch vụ và export.
- Xác định subprocessors, transfer, retention và DSAR.
- Thẩm định những vendor rủi ro cao.
- Đặt cổng phê duyệt luồng dữ liệu mới.

**Đầu ra:** Luồng ưu tiên có chỉ dẫn, owner và biện pháp cơ bản được kiểm chứng.

### 49.3. Giai đoạn C: tự động hóa và bằng chứng

- Dùng registry có version và kết nối change requests.
- Gắn release SDK/API với vendor assessments.
- Kiểm thử field-level payload và traffic bên thứ ba.
- Tạo audit metadata theo mục đích và đích.
- Tích hợp quyền chủ thể, xóa và ticket vendor.
- Theo dõi exception và việc xác minh remediation.

**Đầu ra:** Có thể đối soát chính sách với hành vi tại các điểm kỹ thuật chính.

### 49.4. Giai đoạn D: cải tiến liên tục và exit readiness

- Rà theo rủi ro hoặc trigger thay đổi, không chỉ theo lịch.
- Kiểm tra lần dùng break-glass/remote support quan trọng.
- Kiểm chứng dữ liệu khi rút lựa chọn, xóa, rollback và restore.
- Diễn tập rời vendor quan trọng.
- Sửa gốc ở schema, kiến trúc và role design để tránh drift lặp lại.
- Định kỳ xem các hợp đồng và tính năng AI thay đổi.

**Đầu ra:** Chương trình quản trị có thể chứng minh **được điều gì, chưa được điều gì và ai chịu trách nhiệm**.

## 50. Checklist: Khi thuê bên ngoài xử lý dữ liệu cá nhân

- [ ] Có **mục đích cụ thể và cần thiết** cho từng hoạt động thuê ngoài.
- [ ] Đã xem phương án **không gửi dữ liệu** hoặc gửi ít dữ liệu hơn.
- [ ] Đã xác định controller/processor/independent hoặc joint controller theo hoạt động, không theo tên vendor.
- [ ] Phân biệt processor bên ngoài với “third party” theo định nghĩa pháp luật áp dụng.
- [ ] Có danh sách bên nhận và các hệ thống gửi dữ liệu trực tiếp từ web/mobile/API.
- [ ] Trường dữ liệu và loại chủ thể đã được kiểm kê, kể cả trẻ em/người thứ ba.
- [ ] Dữ liệu nhạy cảm và suy luận được đánh giá theo tác động thực tế.
- [ ] Điều kiện xử lý, minh bạch, consent/lựa chọn khi áp dụng đã được thẩm định.
- [ ] Hợp đồng/DPA/điều khoản có hiệu lực và đúng phạm vi vai trò.
- [ ] Documented instructions đủ cụ thể để kiểm tra được bằng kỹ thuật.
- [ ] Đã đánh giá nhà cung cấp về an toàn, quyền, retention, sự cố và thay đổi.
- [ ] Subprocessor, chuỗi bên nhận tiếp và quyền thay đổi được quản trị.
- [ ] Nơi lưu, nơi xử lý, remote support, backups và chuyển dữ liệu được xác định.
- [ ] Không mặc định region trên dashboard chứng minh toàn bộ dòng dữ liệu.
- [ ] Không dùng DPA như căn cứ hợp thức hóa mọi thu thập/tiếp thị/AI.
- [ ] Có API/SDK schema allowlist, giới hạn trường và khối lượng.
- [ ] Đã kiểm tra script/SDK gửi trực tiếp từ browser/mobile.
- [ ] Không gửi password, OTP, token hoặc hồ sơ ngoài nhu cầu.
- [ ] Không để vendor tự dùng nội dung cho marketing/training ngoài phạm vi được đánh giá.
- [ ] Có source-of-truth cho trạng thái mục đích/lựa chọn/quyền khi hoạt động dựa vào các điều kiện đó.
- [ ] Queue, retry, DLQ và webhook có kiểm soát trạng thái/retention và idempotency.
- [ ] Nhân viên support vendor có phạm vi ticket/tenant, JIT/TTL và audit khi phù hợp.
- [ ] IAM/cloud/DB/backup/BI/AI access của vendor được kiểm kê, kể cả đường gián tiếp.
- [ ] Có kênh thực hiện quyền chủ thể và xác minh xử lý downstream.
- [ ] Có retention cho production, log, cache, backup, export và dữ liệu dẫn xuất.
- [ ] Đã phân biệt **yêu cầu xóa, xác nhận hoàn thành và xác minh**.
- [ ] Có incident contact, điều kiện phối hợp và phân công trách nhiệm rõ.
- [ ] Có đánh giá lại khi vendor thêm mục đích, dữ liệu, subprocessor, khu vực, SDK, AI model hoặc đổi terms.
- [ ] Có PIA/DPIA hoặc sàng lọc tương đương khi rủi ro/chế độ luật yêu cầu.
- [ ] Có audit tối thiểu, quyền truy cập phù hợp và thời hạn giữ bằng chứng.
- [ ] Có kiểm thử dương/âm với dữ liệu giả, gồm trường hợp rút lựa chọn hoặc hạn chế xử lý.
- [ ] Có release gate, owner và kill switch cho luồng không đủ điều kiện.
- [ ] Có quy trình exit: dừng chuyển, trả/xóa dữ liệu, xử lý ngoại lệ và thu hồi credential.
- [ ] Có đối soát subprocessors và bản sao khi chấm dứt.
- [ ] Các finding quan trọng chưa giải quyết được báo cáo trung thực.
- [ ] Có bằng chứng **hành vi thực tế** đúng với vai trò, hợp đồng và cấu hình đã duyệt.

## 51. Những hiểu nhầm thường gặp

**“Third-party processor là một thuật ngữ pháp lý duy nhất ở mọi nơi.”** Không đúng. Trong cách nói thương mại nó thường chỉ processor bên ngoài; trong GDPR, **third party** là khái niệm được định nghĩa khác và nhìn chung không bao gồm processor.

**“Bất kỳ nhà cung cấp bên ngoài nào cũng là processor.”** Không đúng. Có thể là processor, controller độc lập, joint controller hoặc đóng nhiều vai trò theo các hoạt động khác nhau.

**“Processor là người sở hữu dữ liệu.”** Không phải kết luận từ vai trò này. Vai trò tập trung vào **ai quyết định mục đích và ai xử lý thay mặt**, không phải khái niệm sở hữu tài sản đơn giản.

**“Ký hợp đồng ghi processor thì mọi hoạt động vendor thực hiện đều theo chỉ dẫn.”** Không đúng. Cần đối chiếu hành vi, mục đích và điều khoản thực tế.

**“Bên xử lý không có bất kỳ trách nhiệm nào.”** Không đúng. Nghĩa vụ cụ thể tùy luật và hợp đồng, bao gồm các yêu cầu độc lập trong một số hệ thống pháp lý.

**“Thuê processor là đã chuyển hết trách nhiệm privacy.”** Không đúng. Tổ chức quyết định mục đích vẫn có trách nhiệm tương ứng và không thể bỏ quản trị luồng dữ liệu.

**“Có DPA là đủ cho mọi dữ liệu và mọi mục đích.”** Không đúng. DPA không tự tạo căn cứ xử lý hoặc cho phép dùng lại cho AI/marketing.

**“Vendor SaaS chỉ có một vai trò pháp lý.”** Không mặc định. Cần phân loại cả phần ticket, billing, diagnostics và những hoạt động độc lập nếu có.

**“Payment provider luôn là processor.”** Không thể kết luận chung. Vai trò có thể khác theo hoạt động và nghĩa vụ của từng bên.

**“Cloud chọn region trong nước nghĩa không có xử lý từ khu vực khác.”** Không chắc. Xem support, logging, backup, AI và subprocessor.

**“Subprocessor là bất kỳ nhân viên nào của vendor.”** Không đúng. Cần phân biệt tổ chức xử lý tiếp với nhân viên được ủy quyền dưới quyền trực tiếp của vendor.

**“Mọi thay đổi subprocessor đều đòi thu lại consent.”** Không có quy tắc chung như vậy. Điều kiện thông tin/lựa chọn phụ thuộc luật và bản chất thay đổi.

**“Không có dữ liệu cá nhân vì chúng tôi chỉ gửi ID bút danh.”** Chưa chắc. ID có thể liên kết các sự kiện hoặc trở về một cá nhân.

**“Không nhận dữ liệu qua backend thì không chia sẻ cho vendor.”** Không đúng. SDK/pixel có thể gửi trực tiếp từ client.

**“Một chứng nhận bảo mật đủ chứng minh vendor không dùng dữ liệu sai mục đích.”** Không đúng. Cần xem phạm vi, cấu hình, điều khoản reuse và evidence.

**“Vendor cam kết không training tức không có prompt logs.”** Không tự suy được. Training, logging, cache, inference và backup là các hoạt động khác cần xem.

**“Xóa khỏi giao diện SaaS nghĩa mọi bản sao đã mất.”** Không chắc. Có thể còn cache, log, export, backup và subprocessor.

**“Đã gửi lệnh xóa là yêu cầu quyền đã hoàn tất.”** Không đúng. Cần theo dõi và xác minh trong phạm vi áp dụng.

**“Một email thông báo sự cố chứng minh vụ việc đã được xử lý.”** Không đủ. Cần xem dữ liệu bị ảnh hưởng, nghĩa vụ, khắc phục và bằng chứng.

**“Nếu không có hacker thì vendor dùng sai mục đích không phải vấn đề privacy.”** Không đúng. Quyền kỹ thuật hợp lệ vẫn có thể bị dùng ngoài phạm vi được phép.

**“Tự chấm low risk trong bảng là đủ để bỏ kiểm tra pháp lý.”** Không đúng. Nghĩa vụ bắt buộc và quyền cá nhân không biến mất do risk score.

**“Audit càng thu nhiều dữ liệu cá nhân càng tốt.”** Không đúng. Audit cũng cần minimization, phân quyền và retention.

**“Controller/processor là nhãn áp dụng vĩnh viễn toàn công ty.”** Không đúng. Vai trò cần rà theo hoạt động và khi mục đích/phương tiện đổi.

**“Vendor có quyền hỗ trợ là được xem tất cả hồ sơ để debug.”** Không đúng. Scope, case, trường, thời gian và quyền data plane cần giới hạn.

**“Gửi dữ liệu đã thu cho một bên khác không tạo mục đích mới.”** Không mặc định. Cần xem hoạt động tiếp theo và điều kiện xử lý.

**“Một PIA/DPIA hoàn thành nghĩa không phải đánh giá nữa.”** Không đúng nếu bản chất dữ liệu, model, subprocessor, khu vực hoặc mục đích thay đổi.

**“Kết thúc hợp đồng nghĩa token và bản sao tự biến mất.”** Không đúng. Phải có exit plan và đối soát.

## 52. Câu hỏi tự kiểm tra

1. Dùng một câu giải thích `third-party processor` theo nghĩa thông dụng.
2. Vì sao không nên dùng “third-party processor” như một loại vai trò pháp lý duy nhất?
3. Phân biệt controller, processor, independent controller và joint controller.
4. Trong GDPR, khái niệm `third party` có trùng hoàn toàn với processor không?
5. Recipient khác processor thế nào?
6. Subprocessor là gì và khác nhân viên support vendor ra sao?
7. Vì sao cần phân loại vai trò theo **hoạt động**, không chỉ theo công ty?
8. Cloud lưu database học viên thay mặt nền tảng thường có quan hệ nào cần đánh giá?
9. Nếu cloud dùng dữ liệu billing của khách hàng doanh nghiệp cho hoạt động riêng, có nên mặc định cùng một vai trò?
10. Vì sao không được suy một payment provider luôn là processor?
11. Điểm thu nào khiến analytics SDK có thể nhận dữ liệu dù backend không hề gửi?
12. Một processor được quyền chọn kỹ thuật backup có tự trở thành controller không?
13. DPA có thay căn cứ/điều kiện xử lý dữ liệu cá nhân không?
14. Documented instructions nên mô tả những gì để có thể kiểm tra thực thi?
15. Một vendor hỗ trợ ticket muốn dùng ticket cho AI training. Cần tách những hoạt động nào?
16. Vì sao dữ liệu đã được token hóa vẫn có thể liên quan cá nhân?
17. Nêu năm nhóm thông tin cần có trong vendor registry.
18. Một SDK gửi email và `health_notes` dù chỉ cần trạng thái gửi thông báo. Nên thay đổi gì?
19. Vì sao `allow_reuse_for_ai_training=false` trong file nội bộ chưa đủ?
20. Trong một luồng queue, khi người dùng đổi lựa chọn trước khi gửi, phải lưu ý điều gì?
21. Một webhook vendor gửi thêm segment quảng cáo ngoài hợp đồng. Bên nhận nên làm gì?
22. Cần phân biệt những thời điểm nào giữa review, approve và runtime verify?
23. Nếu nhà cung cấp thêm subprocessor ở khu vực mới, cần đánh giá những chiều gì?
24. Vì sao region đã chọn trong dashboard chưa chứng minh mọi dữ liệu ở đúng một nơi?
25. Những dữ liệu nào có thể còn ở vendor sau khi xóa production record?
26. Đã gửi `delete_request` nhưng vendor chưa xác nhận. Có nên tuyên bố đã hoàn tất quyền xóa không?
27. Khi processor gặp sự cố, những câu hỏi nào cần phối hợp giữa hai bên?
28. Vì sao không áp cứng một mốc 72 giờ cho mọi processor và mọi quốc gia?
29. Thế nào là **processor drift**? Cho một ví dụ.
30. PIA/DPIA nên xem thêm điều gì ngoài bảo mật kỹ thuật?
31. Một vendor có chứng nhận security tốt nhưng được quyền dùng log cho quảng cáo riêng. Điều gì còn thiếu?
32. RACI có làm thay đổi trách nhiệm pháp lý của controller/processor không?
33. Tại sao KPI `100% contracts signed` không chứng minh hoạt động đang phù hợp?
34. Cho ví dụ một negative test có thể phát hiện dữ liệu ngoài schema trước khi gửi cho vendor.
35. Một SaaS chấm dứt hợp đồng nhưng chưa thu hồi token và chưa có bằng chứng xóa dữ liệu. Chương trình quản trị nên phản hồi thế nào?
36. Với dữ liệu trẻ em và AI, vì sao nên đánh giá mục đích, model output và người nhận tiếp?
37. Việc thông báo cho người dùng có tự tạo sự đồng ý cho mục đích mới không?
38. Vì sao processor có thể phải hỗ trợ rights request thay vì tự quyết mọi yêu cầu?
39. Nêu ba thành phần cần cho release gate khi thay vendor/SDK.
40. Chỉ ra ba điều khác nhau giữa **hợp đồng đã ký**, **API có cấu hình** và **luồng đã được kiểm chứng**.

**Gợi ý trả lời:**

1. Một tổ chức ngoài doanh nghiệp xử lý dữ liệu cá nhân thay mặt đơn vị thuê để thực hiện hoạt động cụ thể.
2. Vai trò pháp lý và định nghĩa `third party` thay đổi theo chế độ luật; trong GDPR chúng không đồng nhất.
3. Controller quyết định mục đích/phương tiện thiết yếu; processor xử lý thay mặt; independent controller quyết định mục đích riêng; joint controllers cùng quyết định ở hoạt động xác định.
4. Không; GDPR định nghĩa third party riêng và nhìn chung loại processor khỏi phạm vi.
5. Recipient mô tả chủ thể nhận dữ liệu; processor mô tả cách họ xử lý thay mặt controller.
6. Tổ chức xử lý tiếp do processor thuê, không phải mặc nhiên từng nhân viên của processor.
7. Cùng vendor có thể xử lý theo chỉ dẫn ở luồng này và tự quyết mục đích ở luồng khác.
8. Thường xem quan hệ processor cho phần lưu dữ liệu theo chỉ dẫn, cùng nghĩa vụ khác theo bối cảnh.
9. Không; cần phân loại riêng hoạt động billing và vai trò.
10. Có thể có nghĩa vụ/mục đích độc lập hoặc nhiều luồng khác nhau.
11. Script/SDK gửi trực tiếp từ trình duyệt/ứng dụng tới domain vendor.
12. Không tự động; phải xem ai quyết định mục đích và phương tiện thiết yếu của hoạt động.
13. Không; DPA phân định trách nhiệm, không tự hợp pháp hóa mọi thu/xử lý.
14. Mục đích, dữ liệu, thao tác, khu vực, subprocessor, quyền nhân viên, retention, quyền, sự cố, xóa và thay đổi.
15. Inference tóm tắt ticket, logging/cache và training/model improvement là những luồng cần phân biệt.
16. ID hoặc token có thể liên kết trở lại cá nhân hoặc tạo hồ sơ hành vi.
17. ID pháp nhân, vai trò theo hoạt động, mục đích, trường dữ liệu, subprocessor, nơi xử lý, DPA, quyền, retention, owner.
18. Giảm payload theo allowlist và kiểm tra bên nhận, schema, logging, điều kiện xử lý.
19. Phải đối chiếu hợp đồng, tính năng thực tế, provider config và bằng chứng.
20. Trạng thái điều kiện xử lý tại chặng liên quan, queue retention và khả năng dừng event không còn phù hợp.
21. Không tự lưu/dùng; validate schema, xử lý dữ liệu thừa và đánh giá thay đổi.
22. Đã đánh giá, đã phê duyệt, đã triển khai và đã kiểm chứng có thời điểm/bằng chứng khác.
23. Vai trò, dữ liệu, địa điểm, hợp đồng, cơ chế cho phép, quyền cá nhân, thông báo, kiểm thử và exit.
24. Logs, backup, remote support, AI và subprocessor có thể xử lý nơi khác.
25. Log, queue, cache, backup, export, dữ liệu dẫn xuất, AI và bản sao subprocessor.
26. Không; cần theo dõi và kiểm chứng trong phạm vi áp dụng, phân biệt ngoại lệ giữ.
27. Loại dữ liệu, người bị ảnh hưởng, thời gian, đường truy cập, subprocessor, biện pháp và nghĩa vụ theo luật.
28. Nghĩa vụ khác nhau theo vai trò, loại sự cố và chế độ pháp lý.
29. Hành vi dữ liệu không khớp điều đã duyệt; ví dụ SDK gửi ID mới hoặc AI training bật ngoài thỏa thuận.
30. Mục đích, tính cần thiết, quyền, hậu quả đối với cá nhân, nơi xử lý và rủi ro còn lại.
31. Đánh giá mục đích/điều kiện và phân loại vai trò, giới hạn sử dụng lại.
32. Không; là công cụ quản trị phân công nội bộ.
33. Luồng thật có thể gửi dữ liệu ngoài schema, chạy sai region hoặc dùng ngoài mục đích.
34. Gửi payload giả có `health_notes` và kiểm tra không tới endpoint vendor cũng như log.
35. Giữ finding mở, ngăn luồng mới, thu hồi quyền, đối soát bản sao và có owner/escalation.
36. Dữ liệu trẻ em, profiling, nguy cơ suy luận và bên nhận ngoài cần biện pháp thích hợp.
37. Không; notice và consent là hai cơ chế khác.
38. Phạm vi trách nhiệm và thẩm quyền phụ thuộc hoạt động; processor cần phối hợp theo luật và chỉ dẫn phù hợp.
39. Role/purpose/conditions, DPA/subprocessor/region, schema/test/retention/rights và owner quyết định.
40. Hợp đồng là cam kết; config là thiết kế triển khai; runtime verification là bằng chứng xử lý thực tế.

## 53. Ghi nhớ

- **Third-party processor** trong cách nói thông dụng thường là **nhà cung cấp bên ngoài xử lý dữ liệu thay mặt tổ chức**, nhưng **processor** và **third party** không phải lúc nào cũng là cùng vai trò pháp lý; đặc biệt cần phân biệt đúng khi dùng thuật ngữ GDPR.
- **Phân loại theo từng hoạt động**: controller quyết định mục đích/phương tiện thiết yếu; processor xử lý thay mặt; bên có mục đích độc lập hoặc cùng quyết định có thể giữ vai trò khác. Một vendor có thể có nhiều vai trò.
- **Thuê ngoài không chuyển hết trách nhiệm.** Phải xác định mục đích, điều kiện xử lý, minh bạch, giới hạn dữ liệu, quyền cá nhân và trách nhiệm từng bên.
- **DPA/chỉ dẫn/đánh giá vendor** là những lớp quản trị quan trọng nhưng không thay **kiểm thử API, SDK, log, quyền support, subprocessor, AI, retention và xử lý thực tế**.
- **Subprocessor và khu vực xử lý** là một phần của data flow. Data region trên bảng điều khiển không tự phản ánh mọi backup, telemetry hoặc truy cập từ xa.
- **Privacy by Design bắt đầu bằng hỏi có cần gửi dữ liệu không**, sau đó giới hạn trường, tần suất, thao tác, bên nhận, thời gian và mục đích.
- **Dữ liệu trong log, cache, queue, backup, export hoặc AI** có thể tiếp tục liên quan cá nhân; quyền và việc xóa phải xem toàn chuỗi.
- **Sự cố an toàn và sử dụng dữ liệu sai mục đích** đều có thể gây hậu quả quyền riêng tư. Cần có kênh phối hợp, điều tra, khắc phục và kiểm chứng.
- **Thay đổi hợp đồng, SDK, model, subprocessor, nơi xử lý hoặc mục đích** là trigger cần đánh giá lại, không mặc định thừa hưởng phê duyệt cũ.
- **Bằng chứng tốt phân biệt được review, approve, deploy, verify và xử lý quyền thực tế**, không chỉ một checkbox “vendor compliant”.

Câu hỏi kết thúc: **“Nếu một người học hỏi dữ liệu của họ đã được gửi tới nhà cung cấp nào, để làm gì, ai quyết định mục đích, nhà cung cấp có được dùng lại không, dữ liệu đi tiếp tới đâu, được giữ bao lâu và làm sao kiểm tra việc xóa/hạn chế — tổ chức có thể trả lời bằng sơ đồ, chính sách và bằng chứng vận hành thực tế hay không?”**
